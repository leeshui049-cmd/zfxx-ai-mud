# AI 多路线接入（R2 / R3 / R4）使用说明

- 状态：**已实现并通过本地测试**（2026-11-21，会话 `ai-routes`）；**AI-POLICY-1 白名单与预算已接入**（2026-11-22，见 §2.2.4）
- 前置：`ADR-0001`（运行时与协议）、`ADR-0002`（AI 路线适配器）、`kernel/zfxx_kernel/ai/` 现有 manager / controller / log / cli
- 代码位置：`zfxx_next/kernel/zfxx_kernel/ai/`
  - `routes.py` 注册表；`http_brain.py` R2；`mcp_server.py` R3；`external.py` R4
  - `attribution.py` 归因/脱敏/决策日志；`app.py` 服务共用装配；`stdio_channel.py` stdio 行通道
- 测试：`kernel/tests/test_ai_route_*.py`；证据：`kernel/evidence/ai_routes/`

三条路线的共同底线（不可让步）：

1. **单一裁决入口**：任何路线的动作都走 `AIManager.act → AIChannel.execute → Session.handle_line → Engine.execute`。适配器不持有 `World`/`Engine`/`Session` 写入口。
2. **凭据不外泄**：密钥只从环境变量或文件读取；日志、异常、证据、测试样例一律脱敏。
3. **管理面与游戏面分离**：`spawn/pause/resume/stop` 进管理日志，`act/say` 进行动日志，模型决策进决策日志——三个文件，不混流。

---

## 0. 一分钟上手

```bash
cd zfxx_next/kernel

# R2：不需要启动服务，选路线即可（下面三种入口任选）
#   a) MCP 客户端：ai_spawn(strategy="openai-compatible")
#   b) 外部 JSONL：{"op":"spawn","strategy":"openai-compatible"}
#   c) 代码：routes.create("openai-compatible", ...) + manager.spawn(strategy=...)

# R3：MCP 服务端（stdout 只走协议帧，就绪信息在 stderr）
py -3 -m zfxx_kernel.ai.mcp_server

# R4：外部 JSONL 通道
py -3 -m zfxx_kernel.ai.external
```

密钥（**两选一**，仓库里不得出现真实值）：

```bash
set ZFXX_LLM_API_KEY=<REDACTED>
# 或者指向「一行一个密钥」的文件
set ZFXX_LLM_KEY_FILE=<密钥文件路径>
```

`ZFXX_LLM_API_KEY` 优先于 `ZFXX_LLM_KEY_FILE`。密钥只在内存与 `Authorization` 头中出现，**不进任何日志**。

---

## 1. 路线注册表 API（`zfxx_kernel.ai.routes`）

```python
from zfxx_kernel.ai.routes import available, catalog, create, describe, register, unregister

available()                 # ['external-jsonl', 'mcp-stdio', 'openai-compatible', 'scripted']
available(kind="brain")     # ['openai-compatible', 'scripted']  ← 可插 spawn(strategy=...)
available(kind="service")   # ['external-jsonl', 'mcp-stdio']    ← 独立入口进程
create("scripted")          # ExploreStrategy()
create("openai-compatible", model="deepseek-flash", mode="auto")
describe("r2 的名字")        # {'name','kind','summary','factory'}
catalog()                   # 全部路线元信息
register("my-route", factory, kind="brain", summary="...")   # 默认拒绝覆盖；replace=True 才覆盖
unregister("my-route")
```

路线分两类，语义不同：

| kind | 含义 | `create()` 返回 | 例子 |
|---|---|---|---|
| `brain` | 可插 `AIManager.spawn(strategy=...)` 的决策体 | brain 对象（可调用，返回命令） | `scripted`（R1）、`openai-compatible`（R2） |
| `service` | 独立入口进程，不是策略 | `ServiceRoute`（入口命令/摘要） | `mcp-stdio`（R3）、`external-jsonl`（R4） |

把服务型路线误当 brain 传给 `spawn` 会报 `RouteError`（不会静默降级）。

---

## 2. R2 `openai-compatible`（HTTP）

### 2.1 配置

```python
from zfxx_kernel.ai.routes import create

brain = create(
    "openai-compatible",
    base_url="https://api.deepseek.com/chat/completions",  # 也接受 .../v1 或裸域名
    model="deepseek-flash",
    temperature=0.0,
    max_tokens=64,
    timeout=10.0,          # 秒；超时即回退 R1
    mode="auto",           # auto | text | tools
    # api_key / key_file 一般不用传，走环境变量
    # decisions_path=...   # 默认 evidence/ai_decisions.jsonl
)
```

| 参数 | 默认 | 说明 |
|---|---|---|
| `base_url` | `https://api.deepseek.com/chat/completions` | 自动补 `/chat/completions`（带 `/v1` 也兼容） |
| `model` | `deepseek-flash` | 请求里的 `model`；回应里的 `model` 记作 `model_reported` |
| `temperature` | `0.0` | 确定性优先 |
| `max_tokens` | `128` | 一行命令用不到多少 token，但工具模式要带 JSON 参数；工具模式下**硬下限 128**（小于此值构造时报 `ValueError`，避免参数被截断） |
| `timeout` | `10.0` | 秒；超时 → `fallback_reason="timeout"` |
| `mode` | `auto` | 见 §2.2 |
| `max_tool_rounds` | `2` | tools 模式的请求轮数上限 |

### 2.2 两种模式

- **纯文本 `text`**：system 提示要求「只输出一行游戏命令」；解析失败即回退。
- **工具调用 `tools`**：暴露 `observe` / `act` 两个工具；`observe` 会发第二轮请求（最多 `max_tool_rounds` 轮）。
- **`auto`（默认）**：先按 tools 请求；端点返回 400/404/422/501（或忽略 tools 只回 content）时退纯文本，决策记录里 `mode=text`、`mode_switch="tools->text"`。这**不算**回退 R1，仍是真实模型决策。

### 2.2.1 工具失败的「同轮 text 重试」（2026-11-21 加固）

实测 `max_tokens` 偏小（32）时，DeepSeek 会把 `tool_calls[0].function.arguments`
截断成半截 JSON。此时**不能**整轮降级到 scripted，否则端点明明可用却被判死。
`auto` / `tools` 模式遇到以下任一情况，会在**同一轮内**改用纯文本再试一次：

- `bad_tool_arguments`（参数截断/非法 JSON）；
- `empty_completion`（既无 `content` 也无 `tool_calls`）；
- 工具只调 `observe`、用完 `max_tool_rounds` 仍没给出 `act`；
- 端点不支持工具调用（HTTP 400/404/422/501）。

只有 text 重试**也失败**才回退 scripted 并记 `fallback_reason`。归因里
`retry_path="tools->text"`、`attempts` 列出每次尝试的 `mode/ok/error/http_status/finish_reason/command`。

### 2.2.2 `max_tokens` 下限

工具模式（`auto` / `tools`）要求 `max_tokens >= 128`，低于下限在构造
`OpenAICompatibleBrain` 时直接抛 `ValueError`（明确报配置错误，不自动抬值、更不
悄悄截断）。纯文本模式不受此限，可以用 64 等更小值。

模型输出先经过 `normalize_command` 规整：

1. 去代码块围栏、取第一个非空行、去「命令：/- /> 」等前缀与包裹引号；
2. 折叠空白，长度 ≤ 200；
3. 裸方向词（`north` / `北`）规整成 `go north`；
4. 用**与真人相同的** `cmdline.parse` 规整别名，再交给 `ai/policy.py` 的
   `classify_command` 分类，只放行 `policy.GAME_CATEGORIES`
   （`observe/move/say/quest/trade/combat`）；`admin`、`uncategorized` 与语法垃圾
   按 §2.2.4 拒绝。

### 2.2.4 命令类别白名单与预算（AI-POLICY-1，2026-11-22）

模型路线不再硬编码四个命令，而是与游戏通道共用
`kernel/zfxx_kernel/ai/policy.py` 的类别表（`COMMAND_CATEGORIES` /
`HEAD_CATEGORIES`，`policy.py:106-144`；`classify_command:146`）：

| 类别 | 命令 | 模型路线 | 拒绝原因 |
| --- | --- | --- | --- |
| `observe` | `look` `exits` `score` `hp` `inventory` `skills` `mycmds` `lookmore` `showitem`；首词 `scan` | 放行 | — |
| `move` | `go <方向>`；裸方向别名规整为 `go <方向>` | 放行 | — |
| `say` | `say` | 放行 | — |
| `quest` | `quest` | 放行 | — |
| `trade` | `buy` `sell` `sellob` `list` `give` | 放行 | — |
| `combat` | `kill` `taolu` `wield` `unwield`；首词 `fight` | 放行 | — |
| `admin` | `spawn` `pause` `resume` `stop` `takeover` `release` `shutdown` `manage`/`management`/`admin` | 拒绝 | `admin-not-on-game-channel` |
| `uncategorized` | 引擎认识但未批准（`help` `quit` `get` `drop` `wear` `eat` `study` `practice` 等） | 拒绝 | `category-not-allowed` |
| `unknown` | `cmdline.parse` 不认识的行 | 拒绝 | `unparseable_command` |

默认预算（`policy.py:51`/`:53`/`:55`）：

| 预算 | 模块常量 | 默认值 |
| --- | --- | --- |
| 单次决策 token 上限 | `DEFAULT_MAX_TOKENS_PER_DECISION` | **256** |
| 每角色每日行动次数 | `DEFAULT_MAX_CALLS_PER_DAY` | **500**（放行才 +1，跨本地自然日归零） |
| 单次行动输出字符 | `DEFAULT_MAX_OUTPUT_CHARS` | **2000** |

接线：`http_brain.py:600-613` 解析出命令后调
`policy.check_decision(actor, max_tokens)`；超预算返回
`ActionDecision(command="", ok=False, fallback_reason="token-budget-exceeded")`，
**不回退 R1 脚本命令**，因此不会出现「预算拒绝却执行 look」。
`controller.py:246-253` 不再把空命令替换成 `look`；空命令进 `AIChannel` 后以
`empty-command` 拒绝。被拒行动在 `AIChannel.execute` 返回 `stage="denied"`，
**不触达 `Engine.execute`**（`kernel/evidence/ai_policy/REPORT.md` §1、§4；
`kernel/evidence/ai_route_commands/REPORT.md` §3）。

验收：`tests/test_ai_route_commands.py` 36 个用例（19 组放行 / 7 组拒绝）；
`test_ai_route_commands.py + test_ai_route_openai.py + test_ai_policy.py`
→ **105 passed，exit 0**（`kernel/evidence/ai_route_commands/test_output.txt`）。

边界（同批证据）：预算裁决在**响应解析后**执行，`max_tokens > 256` 的路线配置会
先发一次请求再拒绝该决策（默认 128 不触发）；`admin`/未批准命令被拒后仍会回退
R1 脚本命令，回退命令本身会执行；每日 500 次由 `AIChannel` 的策略实例计数，与
`http_brain` 的实例不共享（`ai_route_commands/REPORT.md` §5；`ai_policy/REPORT.md` §8）。

### 2.3 失败 → 回退 R1（不静默）

工具路径的**可重试失败**先按 §2.2.1 同轮改走 text；下表中的 `fallback_reason`
是「text 重试后仍失败」或「本来就不适用重试」时的最终原因。

| 情况 | `fallback_reason` |
|---|---|
| 未配置密钥 | `missing_api_key` |
| `ZFXX_LLM_KEY_FILE` 指向的文件不存在 / 为空 / 不可读 | `key_file_missing` / `key_file_empty` / `key_file_unreadable` |
| 超时 | `timeout` |
| 连接失败 / DNS / TLS | `network_error` |
| HTTP 4xx / 5xx | `http_400` … `http_503`（同时记 `http_status`） |
| 响应不是合法 JSON / 缺 `choices` | `bad_response` |
| 空输出、无 tool_calls 且无 content | `empty_completion` |
| 输出无法规整成合法命令 | `unparseable_command` |
| tool call 参数不是合法 JSON | `bad_tool_arguments` |

回退命令来自 `ExploreStrategy`（R1），并写一条 `ok=false` 的决策日志；行动日志里同一 `request_id` 仍会记录这次行动，**不会静默失败**。

### 2.4 归因字段（决策日志 `ai_decisions.jsonl`）

| 字段 | 含义 |
|---|---|
| `request_id` | 12 位 id；**与行动日志同名字段相等**，用于关联 |
| `actor_id` | 角色 id |
| `route` | `openai-compatible` |
| `mode` | 最终模式：`text` / `tools` / `fallback` |
| `mode_switch` | `tools->text`（tools 路径改走纯文本时）；否则 `null` |
| `finish_reason` | 端点返回的 `finish_reason`（`stop` / `tool_calls` / `length` 等） |
| `retry_path` | 同轮重试路径，如 `tools->text`；没有重试为 `null` |
| `attempts` | 每次尝试的摘要：`mode` / `ok` / `error` / `http_status` / `finish_reason` / `command` |
| `model_requested` | 请求里的模型名 |
| `model_reported` | 响应里的 `model`（端点实际用的模型） |
| `latency_ms` | 本次决策总耗时（毫秒，含所有轮次） |
| `prompt_sha256` | prompt 的 SHA-256；**只存摘要，不存全文** |
| `prompt_chars` | prompt 字符数 |
| `completion_chars` | 回包字符数（content + tool_call arguments） |
| `fallback_reason` | 见 §2.3；成功时为 `null` |
| `http_status` | 最近一次 HTTP 状态码 |
| `timeout_s` | 本次请求配置的超时 |
| `endpoint` | `scheme://host[:port]/path`（无 query、无凭据） |
| `command` | 最终提交给引擎的命令（回退时是 R1 的命令） |
| `ok` | 模型决策是否成功（回退为 `false`） |
| `usage` | 端点返回的 token 用量（没有则空对象） |
| `ts` / `at` | epoch 秒 / 本地 ISO8601 |
| `redactions` | 命中脱敏次数（有命中才出现） |

**关联示例**：行动日志里 `request_id=d9b096a8ca56` 的条目，在 `ai_decisions.jsonl` 里能查到同 id 的决策；见 `evidence/ai_routes/r2_attribution_sample.json`。

### 2.5 接入已有 manager / controller

```python
brain = routes.create("openai-compatible", mode="auto")
actor = await manager.spawn("阿丙", "square", strategy=brain)  # 自主循环
# 或 autostart=False 后由 MCP/外部通道逐条驱动
```

`AIController.step()` 优先调用 brain 的 `adecide_action`（`asyncio.to_thread` 把 HTTP 移出事件循环），并把决策 `request_id` 透传给 `AIManager.act`。直接同步调用 `brain.decide()` 会阻塞调用线程，服务端不要这么用。

---

## 3. R3 `mcp-stdio`（MCP 服务端）

```bash
py -3 -m zfxx_kernel.ai.mcp_server \
  --world <世界 JSON> \
  --actions-log <行动日志> \
  --management-log <管理日志> \
  --decisions-log <决策日志> \
  --tick-ms 100 --interval 2.0
```

- 启动时向 **stderr** 打一行就绪信息（`zfxx-kernel-ai-mcp: ready protocol=... routes=...`）。
- **stdout 只走协议帧**（一行一个 JSON-RPC 2.0 对象，UTF-8 + LF），日志/错误只走 stderr。
- stdin 由后台线程读（Windows 匿名管道兼容），EOF 即优雅退出。

### 3.1 协议范围

`initialize` / `notifications/initialized` / `ping` / `tools/list` / `tools/call`。
通知（无 `id`）不产生响应；未知方法返回 `-32601`；坏 JSON 返回 `-32700` 且不退出。

### 3.2 工具（10 个）

| 工具 | 作用 | 关键参数 |
|---|---|---|
| `ai_spawn` | 生成角色 | `name`（必填）、`room`、`strategy`（`scripted`/`openai-compatible`）、`interval`、`autostart`（默认 **false**）、`client_id` |
| `ai_list` | 角色列表 | `state` |
| `ai_observe` | 结构化观察（只读） | `actor`、`mode`（`default`/`detail`） |
| `ai_act` | 执行一条命令 | `actor`、`command`、`client_id` |
| `ai_say` | 说话（= `say …`） | `actor`、`text`、`client_id` |
| `ai_pause` / `ai_resume` | 暂停 / 恢复自主行动 | `actor`、`client_id` |
| `ai_stop` | 停止并移出世界（终态） | `actor`、`client_id` |
| `ai_actions` | 查行动日志 | `actor`、`limit`（1..200） |
| `ai_release` | 释放驱动所有权（不改状态） | `actor`、`client_id` |

工具返回 `content=[{"type":"text","text":"<JSON>"}]` + `isError`；JSON 里是 `{"ok":true,...}` 或 `{"ok":false,"error":{"code","message",...}}`。

### 3.3 同一角色被两个客户端驱动（冲突规则）

- **读操作**（`ai_list` / `ai_observe` / `ai_actions`）不抢所有权。
- **驱动操作**（`ai_spawn` / `ai_act` / `ai_say` / `ai_pause` / `ai_resume` / `ai_stop`）登记 `actor_id → client_id` 所有权。
- 后来的**不同** `client_id` 驱动同一角色 → 工具错误 `{"code":"actor_busy","owner":"<先到者>","actor":"<id>"}`，**不改变任何状态**；先到者用 `ai_release` 显式释放，或 `ai_stop` 结束角色并自动释放。
- `client_id` 解析顺序：工具参数 `client_id` > `initialize.params.clientInfo.name` > `"stdio"`。
- **注意**：每个 MCP 进程都有自己的进程内世界（与 `ai/cli.py` 定位相同），跨进程「同一角色」不共享状态；上面的所有权是同一服务进程内的规则。

---

## 4. R4 `external-jsonl`（外部控制通道）

```bash
py -3 -m zfxx_kernel.ai.external \
  --world <世界 JSON> --actions-log <行动日志> \
  --management-log <管理日志> --decisions-log <决策日志> \
  --heartbeat-interval 0    # 0 = 只发就绪帧，按需 op=ping
```

### 4.1 为什么选 stdin/stdout（而不是本地 TCP）

- 语言无关：任何语言都能读写子进程管道，不需要 HTTP/WS 库；
- 没有额外授权面：不监听端口、不出现在 `netstat`，天然限定同机同用户；
- 生命周期绑定：父进程死掉管道即 EOF，不留孤儿进程。

代价是「一个进程一个通道」。需要多客户端并发驱动同一世界时用 R3（MCP 带 `client_id` 所有权）；两者共用同一套 `AIManager` 语义。

### 4.2 帧格式

就绪帧（启动后第一帧）：

```json
{"id":null,"op":"ready","ok":true,"event":"ready","protocol":"zfxx-external-jsonl",
 "version":1,"pid":1234,"ops":["observe","act",...],"routes":[...],"world":{"rooms":3,"start":"square"}}
```

请求 / 响应：

```json
{"id":1,"op":"observe","actor":"ai-1"}
{"id":1,"op":"observe","ok":true,"result":{"room":{"short":"中央广场"},...}}

{"id":2,"op":"bogus"}
{"id":2,"op":"bogus","ok":false,"error":{"code":"unknown_op","message":"未知 op：'bogus'","available":[...]}}
```

错误对象：`code`（稳定，机器读）、`message`（人读），可选 `field` / `available` / `owner`。
错误码：`bad_request` / `bad_json` / `missing_field` / `invalid_argument` / `unknown_op` / `manager_error` / `route_error` / `action_failed` / `internal_error`。
**未知 op、坏 JSON 都只回错误帧，不断开连接。**

### 4.3 ops

`observe` / `act` / `list` / `spawn` / `stop` / `pause` / `resume` / `takeover` / `release` / `say` / `ping`。

- `spawn`：`name`（必填）、`room`、`strategy`、`interval`、`autostart`（默认 false）。
- `act`：`actor` + `command`；暂停态会返回 `action_failed`（`error.action.stage="failed"`），需先 `takeover` 才能手动驱动。
- `ping`：按需心跳（`{"pong":true,"uptime_s":...}`）；`--heartbeat-interval N` 可开周期心跳帧（默认关，避免严格客户端被插帧干扰）。

---

## 5. 安全与脱敏

- 密钥来源优先级：构造参数 `api_key`（仅程序/测试注入）> `ZFXX_LLM_API_KEY` > `ZFXX_LLM_KEY_FILE` 文件第一行。
- 决策日志写入前统一脱敏：`sk-…`、`Bearer …`、`Authorization: …`、`api_key=…` 替换成 `<REDACTED>`；已知密钥明文再做一次精确替换。
- **不存 prompt 全文**：只存 `prompt_sha256` / `prompt_chars`；观察里的房间、在场者等内部状态不会以原文进日志。
- 异常信息只带「错误类型 / HTTP 状态 / 端点 host+path」，不带请求头。
- 证据目录 `kernel/evidence/ai_routes/` 已用 `grep -E 'sk-[A-Za-z0-9]|Bearer [A-Za-z0-9]'` 校验为**零命中**。

---

## 6. 测试与证据

```bash
cd zfxx_next/kernel
py -3 -m pytest -q tests/test_ai_route_registry.py tests/test_ai_route_openai.py \
    tests/test_ai_route_mcp.py tests/test_ai_route_external.py tests/test_ai_route_openai_live.py
```

- 默认**不联网**：R2 用 `tests/fake_openai.py` 起在 `127.0.0.1` 随机端口的假端点。
- 真实端点用例 `test_ai_route_openai_live.py` 默认 `skipif`；配好密钥后手动跑：

```bash
set ZFXX_LLM_API_KEY=<REDACTED>
py -3 -m pytest -q -s tests/test_ai_route_openai_live.py
```

- live 测试**允许最多 2 次调用**（网络抖动/偶发截断），并打印每次尝试的
  `ok / mode / model / http_status / finish_reason / retry_path / fallback_reason / latency_ms / command`；
  最终断言 `ok=true` 或存在明确的 `fallback_reason`，不会只给一个无信息的 assert。

证据（`kernel/evidence/ai_routes/`）：

| 文件 | 内容 |
|---|---|
| `pytest_route_tests.txt` | 路线专项测试输出（61 passed, 1 skipped） |
| `pytest_full.txt` | 全量测试输出（本次 166 passed, 1 skipped） |
| `pytest_live_real_endpoint.txt` | 真实端点 live 测试输出（含每次尝试的 status / finish_reason / 耗时 / command） |
| `r2_fake_roundtrip.json` | 假端点文本/工具/截断重试三个场景（请求形状 + 决策记录，均已脱敏） |
| `r2_attribution_sample.json` | 一次「模型决策 → 引擎执行」的 request_id 关联样例 |
| `r3_mcp_transcript.jsonl` | MCP 会话 JSON-RPC 请求/响应原文（含 actor_busy 演示） |
| `r4_external_transcript.jsonl` | 外部 JSONL 通道请求/响应原文（含 unknown_op / bad_json） |

复跑证据：

```bash
py -3 evidence/ai_routes/run_routes_evidence.py
```

---

## 7. 明确未做与风险

1. **真实端点已实测**（2026-11-21）：live 测试两次通过。其中第二次在真实端点**复现了本缺陷并验证修复**——第一次 tools 请求失败，同轮 text 重试成功：`mode=text`、HTTP 200、`finish_reason=stop`、`retry_path=tools->text`、2800ms、command `go north`（未降级 scripted）；第一次为 tools 直出（1139ms、`look`）。证据 `evidence/ai_routes/pytest_live_real_endpoint.txt`。真实端点仍可能波动，live 测试允许 2 次尝试并在失败时输出诊断。
2. **不流式**：只支持非流式 JSON 响应（`stream=false` 语义）；SSE 分片未接。
3. **预算/限流（2026-11-22 更新）**：单次决策 **256** / 每角色每日 **500** / 单次输出 **2000** 已由 `ai/policy.py` 实现并在 `AIChannel` 生效，模型路线也接入单次决策预算（§2.2.4）；`usage` 仍只记录不统计，重试退避与熔断未做，每日计数只在进程内（不持久化，两个策略实例不共享）。
4. **不做 MCP 高级能力**：resources / prompts / sampling / roots 均未实现，只做 tools。
5. **MCP / 外部通道都是进程内世界**：不连接已运行的 `py -3 -m zfxx_kernel`（16001/16004），退出即失去角色状态；跨进程控制面是后续里程碑。
6. **外部通道没有 client_id**：多监督进程应各起一个 R4 或改用 R3；不要在同一个 stdio 上并发写（行帧非事务）。
7. **工具轮次上限 2**：`observe` 只允许追问一次；更复杂的多轮规划未做。
8. **`AIController` 有增量改动**：新增 `_resolve_decision` 支持带归因/异步 brain，并透传 `request_id`；普通字符串策略行为不变。改动已由全量回归覆盖。
9. **注册表是进程级全局状态**：测试用 `routes.reset()` 恢复；宿主程序如需动态增删路线要注意并发/顺序。

---

## 8. AI 原生接入面（2026-11-22）

本节只说明「事件面 / 能力面 / 知识面」与模型路线的关系。架构决策与未完成项见 `docs/ADR-0004-ai-native-surfaces.md`；本节不改变 §1–§7 的任何路线契约。

### 8.1 三面是**内核能力**，不是某条路线

| 面 | 内核落点 | 证据报告 | 首版现状 |
| --- | --- | --- | --- |
| 事件 | `kernel/zfxx_kernel/events.py`（`EventBus`） | `kernel/evidence/events/REPORT.md` | 32 类型 / 27 实际 emit / 43 点；`observe.events` 未接 |
| 能力 | `kernel/zfxx_kernel/ai/affordances.py` + `observe().affordances` | `kernel/evidence/affordances/REPORT.md` | 10 类 / 37 命令入口 / **59 passed** |
| 知识 | `kernel/zfxx_kernel/guide.py` + `content/data/guide.json` | `kernel/evidence/guide/REPORT.md` | 46 条 / 8 类 / **20 passed** |

- 三者都在内核进程内、本地可判定：事件不依赖任何 LLM，能力面是房间级枚举（`observe(summary)` 约 3.59 ms/次，`evidence/affordances/REPORT.md:203-207`），知识面是只读数据 + 查询 API。
- 因此它们**不是 R2/R3/R4 的私有能力**：任何路线（含 R1 `scripted`）看到的观察面完全相同，换后端不改变 AI 能知道什么。

### 8.2 路线只是**使用者**，权限与裁决路径不变

1. 仍走 §1 的单一裁决入口：`AIManager.act → AIChannel.execute → Session.handle_line → Engine.execute`。三面不提供任何绕过引擎的写入口。
2. **不放宽 §2.2.4 白名单与预算**：能力面里「枚举出来」≠「模型可执行」。命令分类仍由 `ai/policy.py` 的类别表裁决，`admin` 与未批准命令照旧拒绝；affordances 的十类与 policy 的类别是两个口径，互不授权。
3. **不把未实现当事实**：能力面的 `needs-check`（广场/丙寅各 4 条，`evidence/affordances/REPORT.md:118-125`）与知识面的 `needs-runtime`（4 条，`evidence/guide/REPORT.md:47-58`）必须原样透传，路线不得改写成「可以」。
4. **只做加法**：`affordances` 是 `observe` 的新增键，加入后既有 38 项 AI 测试无回归（`evidence/affordances/REPORT.md:186-193`）；R2/R3/R4 的既有字段与语义不变。

### 8.3 下一轮接线（不影响本文其余章节）

1. `observe` 增只读键：`events`（`recent`/`replay`，`events.py:356`）与 `guide_hints`（≤5 个 id，`evidence/guide/AI_INTEGRATION.md:66-131`）。
2. `conditions`/`daub` 等状态字段待状态效果系统落地后再暴露（`docs/DEFECTS.md` C-16）；在此之前 guide 只能答「规则是什么」，答不了「我现在中的是什么毒」。
3. 长动作句柄/分阶段行动（ADR-0004 D4）未实现，路线侧暂不支持，`ExecutionResult` 契约本轮不动。

> 一句话：路线决定「谁来做决策」，三面决定「决策时能看到什么」。两者解耦——新增面只扩大观察，不改变权限、预算与裁决路径。


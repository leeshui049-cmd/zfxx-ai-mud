# AI/MCP 网关 fail-closed 只读复审

日期：2026-11-20（Asia/Shanghai）  
范围：最新的 `ai/mcp_server.py`、`ai/mud_client.py`、`ai/action_contract.py`、`ai/goal_loop.py`，以及 `ai/tests/`、`ai/README.md`、`docs/ai-gateway-protocol.md`。补充对照旧 LPC `TANGMEN/cmds/std/`、`TANGMEN/cmds/skill/` 的只读规则证据。未修改上述任何源文件、测试、README、协议文档或 TANGMEN 文件。

## 1. 结论

当前离“网关动作链可安全闭环”还有实质性缺口。离线现有测试的 fail-closed 分支大多通过，但有 5 个会影响动作权限/结果可信度的高优先级问题，以及若干协议 schema、连接生命周期和旧字段投影问题：

1. `diagnose()` 对 `sleep`、`kill`（同类还有 `eat`/`drink`/`practice`/`ask`）没有覆盖旧 LPC 的关键权限/房间/目标前置，却会返回 `safe_to_execute=true`；这是实际 fail-open。
2. `goal_loop` 在有未验证的 `submitted` 动作时，可能仅因目标谓词被外部变化满足就返回 `completed`，ledger 仍是 `submitted`。
3. `goal_loop` 的动作 verifier 返回 `True` 时优先于 `event_gap`，可在事件证据不完整时把动作写成 `completed` 并继续规划。
4. `action_contract.verify()` 在 `accepted=False` 但传入“已验证 authority”时，仍会走 `status=completed` 分支；当前 MCP v1 没有传入 authority，但公共契约本身不安全。
5. 事件缺少 `seq` 时被当作正常事件保存、返回并反复重放，`gap=false`；v1 文档规定每条消息有序号，这会污染游标和后置条件证据。

另有 schema 未拒绝、登录 EOF 假在线、登录字段注入、MCP 超时错误丢失机器可读状态、动态动作缺少安全投影等中优先级问题。因未连接正式服务、真实账号或角色，以下结果不声称真实 listener、3300/3310 端到端、durable exactly-once、真实 LPC 全量权限或全游戏自主能力通过。

## 2. 审计对象与原始哈希

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| `.\ai\mcp_server.py` | 76096 | `66BEDF747855E29A150C9CDAFEC6C892AF24C79F8C650221662B86521FB6CB52` |
| `.\ai\mud_client.py` | 35064 | `3F37DC4221B8F9D9021E742DA4D46F6BA6F8CA0273B0EEBF9C9EF4D90C31C522` |
| `.\ai\action_contract.py` | 48746 | `84172C0B2D74A52F2DF1E614802DBC1F9B72EC5A28D650F26D75595F7A086267` |
| `.\ai\goal_loop.py` | 34211 | `0F68BE7F87315777C0E6FB7499E870F1E5A7206A78251C1CEC12A2973BB88C11` |
| `.\ai\README.md` | 16185 | — |
| `.\docs\ai-gateway-protocol.md` | 14486 | — |

复审时文件时间分别为：`mcp_server.py` 11:24:37，`mud_client.py` 11:20:52，`action_contract.py` 11:07:57，`goal_loop.py` 11:06:39，README/协议 11:38:53。

证据标记：

- **OBSERVED**：本次隔离 Python 调用/现有测试的真实输出。
- **DERIVED**：由当前代码调用链或旧 LPC 分支逐行推导。
- **INFERRED**：合理的运行影响，但尚未由真实 listener/角色证明。
- **UNKNOWN**：本次未覆盖、不得当作通过。

## 3. 发现

### F-01 [HIGH] 动作安全门对旧 LPC 权限/房间前置覆盖不足（fail-open）

**证据级别：OBSERVED + DERIVED。**

**最小输入与真实调用链**：

```python
from action_contract import diagnose
# snapshot：state.busy=0、fighting=0、identity.in_input=0/in_edit=0，
# room.path=/d/city/kedian，合法 skills/inventory/level/vitals
sleep_result = diagnose(snapshot, {}, "sleep")
kill_result = diagnose(snapshot, {"objects":[{"id":"target","short":"target"}]}, "kill", "target")
```

本次隔离输出（`review_probe.py`，退出码 0）：

```text
ACTION_SLEEP_GATE {"available": true, "blocked_by": [], "safe_to_execute": true, "unknown": []}
ACTION_KILL_GATE {"available": true, "blocked_by": [], "safe_to_execute": true, "unknown": []}
```

**代码链**：

- `action_contract.py:602-609` 的 `_check_sleep()` 只看 activity/busy/fighting；`action_contract.py:983-1005` 将无 block/unknown 直接变为 `safe_to_execute=true`。
- `action_contract.py:544-559` 的 `_check_kill()` 只要求房间对象存在，并把 fighting 中的情况作为 warning；没有把旧命令的目标权限和战斗门禁纳入 unknown/block。
- `mcp_server.py:1083-1116` 只要 `safe_to_execute` 为真就调用 `mud_execute()`；`allow_uncertain` 不能补救一个被错误投影为“已知安全”的条件。

**旧 LPC 对照**：

- `TANGMEN/cmds/std/sleep.c:19-34` 要求门派/房间 `sleep_room`、排除 `no_sleep_room`、非 busy/fighting，酒店还要 `rent_paid`（行 32-34）。当前 contract 没有 room 权限/租金字段。
- `TANGMEN/cmds/std/kill.c:14-48` 检查目标存在、目标类型、主人/队友、自杀、PK 年龄/经验、`no_fight`、角色 qi；`kill.c:62-79` 还调用目标的 `accept_kill()` 并进入战斗。当前 contract 仅检查对象存在。
- 同类缺口：`eat.c:28-40,54-100,123-166` 有来源容器、数量、guard、busy、战斗、`food_remaining`、容量等检查；`drink.c:25-37,71-121,143-180` 有对应容器、guard、`can_drink`、liquid/remaining、战斗与容量检查；`practice.c:72-118` 有 `no_learn/no_fight`、mapped skill、基础/目标技能、`valid_learn`、can-improve；`ask.c` 有 `no_say`、jing、can_speak、living 等条件。

**影响**：`safe_to_execute=true` 的字段会被新客户端当作默认执行门槛，可能触发战斗、PK、消费/任务副作用，或把明显会被服务器拒绝的动作误报为可安全执行。服务器最终仍有 LPC 权限检查，但 MCP 安全投影已经失真。

**建议**：

1. 在 LPC/aistated 提供可信 `can_*`/authority precondition（含 room policy、目标关系、PK、资源、随机/延迟条件），MCP 只投影该结果；在此之前未知字段统一 `safe_to_execute=false`。
2. 至少为 `sleep` 加 `sleep_room/no_sleep_room/rent_paid/family` unknown/block；为 `kill` 加目标类型/主人/队友/PK/`no_fight`/qi/`accept_kill` unknown；同样补齐 eat/drink/practice/ask。
3. 增加旧源码 fixture 测试：每个已知拒绝分支必须得到 `safe_to_execute=false` 或明确 `unknown`，不能只有 `available=true`。

### F-02 [HIGH] 目标谓词可越过未验证动作，goal 返回 completed 而 ledger 仍 submitted

**证据级别：OBSERVED。**

**最小输入**：自定义离线 adapter：第一次观察 `done=false`，提交 `operation_key="op"` 返回 `{"status":"accepted"}`；第三次观察由另一个 actor 造成 `done=true`；动作自身没有 verifier。

输出：

```text
GOAL_EXTERNAL_COMPLETION {"ledger_status": "submitted", "reason": "goal_postcondition", "status": "completed", "submissions": ["op"]}
```

**代码链**：

- `goal_loop.py:638-661` 的 `step()` 在有 `_pending` 时仍先在 `652-655` 检查 `goal.is_complete(observation)`，然后才在 `657-658` 进入 `_wait_pending()`。
- `goal_loop.py:331-342` 的注释承认目标级谓词不一定证明 pending operation，但 `_finish(Phase.COMPLETED, ...)` 仍会清掉 `_pending`；`goal_loop.py:564-578` 的 `submitted` ledger 未转为 `completed`。

**影响**：目标完成会停止后续协调；外部变化可能恰好满足目标，但先前可能已产生副作用的动作仍是未核实状态。后续进程看到 `submitted` 会拒绝重发，而当前结果却已声称完成，形成“目标完成/操作未决”分裂。

**建议**：pending action 存在时先做 action-specific verifier/authority reconciliation；如果目标谓词先满足但动作未验证，应返回 `UNKNOWN`（或明确 `goal_reached_but_operation_unverified`），保持 ledger `submitted/unknown`，不得返回 `COMPLETED`。保留一个明确允许“目标由外部 actor 完成”的策略位，不要隐式采用。

### F-03 [HIGH] `event_gap` 在 verifier=True 时被绕过

**证据级别：OBSERVED。**

**最小输入**：动作第一次返回 accepted，第三次观察为 `{"done":false,"event_gap":true}`；动作 verifier 固定返回 `True`。

输出：

```text
GOAL_EVENT_GAP_VERIFIER {"ledger_status": "completed", "phase": "ready", "reason": "postcondition_verified", "transitions": ["plan_ready", "accepted_waiting", "postcondition_verified"]}
```

**代码链**：`goal_loop.py:580-599` 先执行 `_verify_pending()`；只有 verifier 不是 True 时才检查 `_event_gap(observation)`。`goal_loop.py:617-636` 对 wait mapping 也先验证再检查 gap。

**影响**：事件顺序/完整性已经不可信时，任意 adapter verifier 只要返回 True 就能将动作写入 `completed` ledger，并回到 READY 继续规划；这直接违反 README:98、协议文档 202-209 对 gap 的约束。

**建议**：先检查 gap，再允许普通 verifier；只有显式标记为与事件流无关、且 action-correlated 的 authority proof 才可绕过 gap。为“verifier=True + event_gap=True”添加回归测试，期望 `UNKNOWN/event_gap` 且 ledger 不得 completed。

### F-04 [MEDIUM/HIGH] `accepted=False` + authority 会被错误升级为 completed

**证据级别：OBSERVED。**

**最小输入**：执行前后 room.path 变化，`accepted=False`，authority 为 literal `verified=True`、`source=server`、有 request_id、动作匹配、postcondition=completed。

输出中的关键字段：

```text
ACTION_ACCEPTED_FALSE_AUTHORITY {"authority_verified": true, "postcondition_status": "completed", "result_state": "completed", "status": "completed", "transport_accepted": false}
```

**代码链**：`action_contract.py:1024-1037` 先把 authority 的 postcondition 写入 `status`；`action_contract.py:1040-1044` 对 `status == "completed"` 立即返回；检查 `not accepted` 的分支在 `1045-1054` 之后才执行。

当前 MCP `mud_action()`（`mcp_server.py:1176-1183`）不传 authority，故该分支尚未由 v1 wire 触发；但 `verify()` 是公开契约，goal/未来 adapter 可以调用。

**建议**：先严格要求 `type(accepted) is bool and accepted is True`，再接受 completion authority；authority 也必须与同一 operation/request correlation 绑定。`accepted=False` 只能是 `failed/rejected/uncertain`，不能被任何后置对象提升。

### F-05 [MEDIUM] 缺少 `seq` 的事件被当作正常事件，重复返回且不产生 gap

**证据级别：OBSERVED + DERIVED。**

**最小输入**：直接注入 `{"type":"text","text":"unsequenced"}`，随后两次隐式读取 `mud_events()`。

输出：

```text
MISSING_SEQ_REPLAY {"first_events": [{"text": "unsequenced", "type": "text"}], "first_gap": false, "first_latest": 0, "second_events": [{"text": "unsequenced", "type": "text"}], "second_gap": false, "second_latest": 0}
```

**代码链**：`mcp_server.py:428-432` 只拒绝“存在但类型不是 int”的 seq；缺失 seq 的 event 继续进入 `mcp_server.py:459-480` 的缓存。`mcp_server.py:482-495` 对没有 seq 的事件无条件认为满足 `events_since`，`mcp_server.py:1278-1291` 又不会推进 cursor/latest。协议文档 `ai-gateway-protocol.md:57-67` 明确每条消息有 `seq`，README:100-101 把 seq 当游标。

**影响**：未排序/未关联文本可能被重复当成新证据；`mud_execute`（`mcp_server.py:997-1033`）还会把此类事件放进动作结果而不设置 `event_gap`。同一动作的后置判断可能收到不完整或重复事件。

**建议**：v1 强制 `seq` 为非负整数、`type` 为非空字符串，缺失/负值/冲突重复均标记 `protocol_schema_error`/`gap`，不把该事件作为完成证据。若必须兼容旧无 seq peer，应单独返回 `stream_state=unknown`，禁止自动游标与动作验证，而不是静默保留。

### F-06 [MEDIUM] 网关/MCP 结构 schema 校验不足，错误 payload 可进入正常分支

**证据级别：OBSERVED + DERIVED。**

1. **hello**：`mud_client.py:579-585` 只按 `type` 取值；没有检查 `sid`、`server_boot`、`chars` 的类型/存在性。模拟响应 `{"type":"hello","chars":"abc"}` 后真实 `GatewayClient.connect()` 返回：

   ```text
   BAD_HELLO_SCHEMA {"chars": ["a", "b", "c"], "is_alive": true, "server_boot": null, "sid": "-"}
   ```

   后续请求会用 sid `-`，通常得到 no_session；连接对象仍报告 alive。

2. **actions**：`mcp_server.py:875-923` 使用 `reply.get("data") or []`，没有确认 data 是 list、每行是 object。模拟 `{"complete":true,"data":"not-a-list"}` 的输出为：

   ```text
   BAD_ACTIONS_SCHEMA {"complete": true, "data": "not-a-list"}
   ```

   `complete=true` 与非数组 data 同时出现，且无 `protocol_error`。

3. **events**：`mcp_server.py:1238-1244`/`1278-1315` 对 `events="not-a-list"` 逐字符喂给 `_ingest_event()`，字符被静默忽略；输出仍为 `stream_state=connected,gap=false`：

   ```text
   BAD_EVENTS_SCHEMA {"dropped": 0, "events": [], "gap": false, "gap_reasons": [], "gateway_boot": "boot-a", "latest": 0, "stream_state": "connected", "terminal": null}
   ```

**影响**：协议错误被伪装成“空数据/不完整枚举/已连接”，调用方无法区分 UNKNOWN 与真实空结果；动作/事件证据可能被丢失而不触发 reconcile。

**建议**：在 `GatewayClient` 统一校验 envelope（`v/seq/type/ok`）、hello/bound/events/action_result 的必需字段；在 Session 校验 `data/events/state_delta` 容器和行 schema，错误返回结构化 `protocol_schema_error` 并进入 gap/unknown。不要把 malformed list 当空列表，也不要让 `default=False` 掩盖缺失 `complete`。

### F-07 [MEDIUM] 登录 socket EOF 后仍报告 connected=true

**证据级别：OBSERVED。**

`mud_client.py:335-359` 的 `LoginClient.drain()` 收到 `recv()==b""` 或 OSError 时只 `break`，没有 `close()`；`connected`（`207-208`）只是 `sock is not None`。模拟 EOF 的输出：

```text
LOGIN_EOF_LIVENESS {"connected_after_eof": true}
```

**影响**：`mud_status.login` 可在 3300 已断开时仍为 true；`Session._ensure_gateway()`（`506-531`）可能继续用死登录连接重连/绑定，直到网关报 char_offline。调用方得到错误的会话状态，无法可靠决定 reconcile/重新登录。

**建议**：EOF/OSError 立即关闭并把连接标为 dead；为登录通道保留后台 liveness/心跳或在 status 前做受控探测；重连前确保旧 socket 已关闭。增加 EOF、半关闭、send-after-EOF 测试。

### F-08 [MEDIUM] 登录字段直接拼接，未拒绝分隔符/换行/不可编码输入

**证据级别：OBSERVED（字段组合）+ DERIVED（协议影响）。**

`mud_client.py:227-275` 将 account/password/email 以 `CRED_SEP` 拼接并追加换行，create_name/gender 也直接拼接。探针用合成字段（不含真实账号/密码）得到：

```text
LOGIN_FIELD_COMPOSITION {"contains_separator_fields": 4, "payload_repr": "'ACCOUNT\\u2551INJECT\\u2551PASSWORD_PLACEHOLDER\\u2551x\\u2551ACCOUNT\\n'"}
```

当前没有拒绝 `CRED_SEP`、CR/LF、NUL 或控制字符；`_send_raw()`/`send_command()` 的 `encode("gb18030")` 对不能编码的输入也可能在 socket 已打开后抛出 `UnicodeEncodeError`，留下未关闭的登录连接。

**影响**：字段边界可被输入改变，协议侧可能错误认证/建角；异常输入还可造成半初始化连接。该通道不是 shell，但仍应按旧登录协议做字段级校验。

**建议**：连接前拒绝分隔符、CR/LF、NUL 和非协议可编码字符；对 account/create_name/gender 使用旧协议允许字符集/长度白名单；编码失败时关闭 socket 并返回 schema error。保留密码不进入日志/报告。

### F-09 [MEDIUM] `mud_actions` 只投影出口，动态动作仍暴露 `available=true` 但没有安全门

**证据级别：OBSERVED。**

`mcp_server.py:897-915` 只对 `kind=="exit"` 且 id 以 `go ` 开头的行调用 `diagnose_action()`；其他动作行原样保留。模拟动态行：

```text
{"complete": true, "data": [{"id":"sleep","kind":"command","available":true,"blocked_by":[]}]}
```

实际输出：

```text
{"complete": true, "data": [{"available": true, "blocked_by": [], "id": "sleep", "kind": "command"}]}
```

没有 `safe_to_execute=false`、`precondition_state=unknown` 或 `result_state=uncertain`。README:92-94/130 要求自动化调用方以 `safe_to_execute=true` fail-closed，但旧客户端仍能把 `available=true` 误当许可；且输出没有明确告诉它该行不可诊断。

**建议**：所有无法经 action contract/authority 诊断的行都显式添加 `safe_to_execute=false`、`precondition_state=unknown`、`result_state=uncertain` 和 `unknown=[dynamic_action_unverified]`；`complete=false` 仍保留。旧客户端投影需在协议文档中明确“不可执行”，而不是只有新客户端靠缺失字段自律。

### F-10 [MEDIUM] 直接 `mud_execute` 的 transport unknown 变成纯 MCP 错误文本，丢失机器可读 retry 状态

**证据级别：OBSERVED + DERIVED。**

`mcp_server.py:960-989` 对 timeout/close 抛出带 `phase=unknown, reason_code=transport_uncertain` 的 `ToolError`；但 `_call_tool()` `1618-1636` 只返回 `{"content":[{"type":"text","text":...}],"isError":true}`，不带 `executed=true`、`result_state=uncertain`、`retry_policy=reconcile_before_retry`。

探针调用 `_call_tool({name:"mud_execute",...})` 的输出为：

```text
{"content": [{"text": "uncertain", "type": "text"}], "isError": true}
```

`mud_action()` 的异常分支 `1115-1139` 能构造结构化 unknown，但直接 `mud_execute` 的 README/协议使用者无法程序化读取相同状态。

**影响**：调用方可能只依据 MCP `isError` 重试；而该命令可能已经发出，盲目重试会产生重复副作用。当前文本虽提示不要重试，但契约层不一致。

**建议**：MCP tool error 增加结构化 `data`（至少 `phase/reason_code/executed/retry_policy`），或让 `mud_execute` 在 transport unknown 时返回统一结果对象并显式 `isError`；旧客户端保留文本，新客户端读取结构化字段。

### F-11 [MEDIUM] Session 重连创建新 GatewayClient，却不关闭旧 reader/socket

**证据级别：DERIVED；真实 listener 影响为 UNKNOWN。**

`mcp_server.py:506-531` 在旧 `self.gw` 存在但 `is_alive=false` 时直接创建新 `GatewayClient`，只递增 `_connection_generation`；没有先调用旧对象 `close(send_quit=False)`。旧 callback 会因 generation 被忽略，但旧 reader/socket 仍由对端 idle timeout 回收。

**影响（INFERRED）**：重复断线/重连会泄漏本地 reader/socket，并在服务器保留短暂 stale session；新 bind takeover 与旧关闭事件的顺序更难解释。generation 只防止状态污染，不负责资源释放。

**建议**：在替换旧 gw 前显式关闭旧连接（不发 quit），等待 reader 有界退出；保留事件缓存和 gap reason，再建立新会话。增加“断线→mud_bind→旧 reader late event”资源/顺序测试。

### F-12 [LOW/MEDIUM] JSON-RPC envelope/通知语义仍未做严格校验

**证据级别：DERIVED；未作为动作完成证据。**

`mcp_server.py:1544-1582` 没有校验 `jsonrpc == "2.0"`、id 类型、method 类型；除 `notifications/initialized` 外的无 id method 仍可能写 response，`method` 缺失则静默返回。这是 MCP 客户端兼容性/协议错误分支缺口，不是当前已观察到的权限升级。

**建议**：按 JSON-RPC 2.0/MCP 对 request/notification/response 做最小 schema 校验，非法 envelope 返回规范 error；保持批量数组当前明确拒绝行为。

## 4. 已实际验证的 fail-closed 分支

这些分支在本次现有离线测试中通过，表示“代码分支存在且 fixture 结果正确”，不等同于实时网关或全量 LPC 通过：

- `_parse_protocol_bool()` 只接受 JSON bool 或整数 0/1；`accepted="false"` 会得到 `protocol_schema_error`，`mud_action` 不调用 `verify`。
- 未知前置默认 `safe_to_execute=false`，`mud_action` 返回 `executed=false`，不发送命令；只有显式 `allow_uncertain=true` 才越过该门。
- 已知 hard blocker（无出口、busy、无物品、unknown action 等）不执行；动作执行前 snapshot/room 获取失败会把 action projection 标成 unknown/fail-closed。
- `mud_action` 对 `event_gap` 将一个原本 `completed` 的 verification 降级为 `unknown/event_gap`（但 F-03 说明 goal_loop 的普通 verifier 路径仍绕过）。
- `GatewayClient` request 通过 `_req_lock` 单飞；timeout 会 abort/关闭连接，避免迟到响应配错下一个 request；close 会等待 in-flight request 后再发 quit。
- bind 的角色 echo 不匹配会清掉 `bound_char`；takeover/unbound 与迟到旧 terminal 的若干顺序测试通过。
- Session 事件缓存对重复 seq、旧窗口、gateway/local truncation、断线、no_session、boot reset、角色切换有测试覆盖；`mud_events` 不会隐式重新 bind。
- `goal_loop` 的 atomic claim、send 前/后异常区分、ledger 写失败、wait timeout、普通 event gap、handoff/cancel 终态测试通过；但 F-02/F-03 为现有测试未覆盖的相邻分支。
- `clean_game_text` 的输出清洗、GB18030 源镜像测试、MCP initialize/tools/list/rules-search 离线测试通过。

## 5. 测试与命令证据

### 5.1 本次执行且成功

1. `py -3 -m unittest -v ai.tests.test_action_contract ai.tests.test_action_gateway_guard ai.tests.test_action_projection ai.tests.test_action_result_semantics ai.tests.test_action_tools ai.tests.test_event_reliability ai.tests.test_gateway_routing ai.tests.test_goal_loop ai.tests.test_mcp_protocol ai.tests.test_rebuild_regressions`
   - 结果：**exit 0**，`Ran 117 tests ... OK`。
   - 全部使用 mock/socketpair/离线 fixture；没有账号、密码、真实角色。
2. `py -3 ai\tests\test_mcp_protocol.py`
   - 结果：**exit 0**，`RESULT: PASS`（initialize、tools/list、rules_search、clean_game_text）。
3. `py -3 -m py_compile ai\mcp_server.py ai\mud_client.py ai\action_contract.py ai\goal_loop.py`
   - 结果：**exit 0**。
4. `py -3 <HOME>\AppData\Local\Temp\tangmen_gateway_review_20261120\review_probe.py`
   - 结果：**exit 0**；产生 F-01/F-02/F-03/F-04/F-05/F-06/F-07/F-08 的最小输出。
5. `py -3 <HOME>\AppData\Local\Temp\tangmen_gateway_review_20261120\dynamic_probe.py`
   - 结果：**exit 0**；产生 F-09 的动态动作投影输出。
6. `py -3 <HOME>\AppData\Local\Temp\tangmen_gateway_review_20261120\timeout_probe.py` 与 `mcp_error_probe.py`
   - 结果：均 **exit 0**；确认内部 unknown 元数据和 MCP 外层纯文本错误的差异。

### 5.2 执行但未通过/不构成实时验证

1. `rtk pytest -q ai/tests/test_action_contract.py ai/tests/test_action_gateway_guard.py ai/tests/test_action_projection.py ai/tests/test_action_result_semantics.py ai/tests/test_event_reliability.py ai/tests/test_gateway_routing.py ai/tests/test_goal_loop.py ai/tests/test_mcp_protocol.py ai/tests/test_action_tools.py`
   - 结果：**exit 1**，`Pytest: No tests collected`。当前这些文件是 `unittest` 风格；随后用上面的 `py -3 -m unittest` 正确执行。
2. `py -3 ai\tests\test_gbk_gateway.py`
   - 结果：**exit 1**，3300 `ConnectionRefusedError`。没有 listener/账号会话建立；不计为功能通过，也没有把正式服务结果写入本报告。

### 5.3 未执行边界

- 未执行 `test_e2e.py`、`test_birth.py`、`test_isolated_play.py`、`mcp_server.py --selftest`：它们需要真实/运行中的 3300/3310 或隔离 lab listener；本复审不连接正式服务、真实账号或角色。
- 未证明真实 FluffOS socket framing、真实 GB18030 端到端、真实 takeover/迟到事件、真实 500/2000 事件溢出、旧客户端自动执行行为、aistated 全动作列表、全量任务/战斗/经济/存档结果。
- `MemoryLedger` 只保证进程内 atomic claim；未有 durable ledger/crash recovery/跨进程 exactly-once 证据。

## 6. 与其他工作面的接口/裁决点

1. **LPC/状态面**：由 gateway/aistated 工作面决定是否增加 server-authoritative `can_*` 结果、目标 permission/room policy、action correlation/authority postcondition；在此之前本报告 F-01 必须按 unknown 处理，不能由 Python 猜测。
2. **事件/协议面**：冻结 v1 是否强制所有 event/response 都有非负 `seq`、`server_boot`、type/schema；若保留无 seq 老 peer，必须显式 `unknown/gap`，不能静默兼容。需要与 `aigatewayd.c` 的 envelope/evq/drop 约定一起裁决。
3. **MCP 兼容面**：旧 `available/blocked_by` 继续投影，但动态/不可诊断行是否统一附带 `safe_to_execute=false`；新客户端必须 literal-true gate，不能用字段缺失猜测。
4. **结果/协调面**：goal-level completion 与 action-level completion 的优先级；pending operation 在外部达成目标时是 `UNKNOWN`、`goal_reached_but_operation_unverified` 还是经 authority reconcile 完成。F-02/F-03 需要和 `goal_loop` ledger 语义一起修订。
5. **连接/会话面**：登录 EOF、gateway 重连、旧 reader late event、takeover/unbind 的资源释放和绑定 epoch；需要一个真实隔离 lab 的 socket/进程重启测试，但当前未执行。
6. **安全/输入面**：登录协议允许的 account/create_name/gender/password 字符集、长度和分隔符必须由旧 `logind.c`/客户端契约裁决；本报告不输出任何 token/密码值。

## 7. 隔离事务与回滚证据（未触碰审计源文件）

为满足可回滚验证，仅在系统临时目录建立合成 fixture；它不是项目实现，也不是对审计对象的修改。

- 改变的 branch/field：`branch`、`field`。
- `MODIFIED_FILE`：`<HOME>\AppData\Local\Temp\tangmen_gateway_review_20261120\MODIFIED_FILE.txt`
- `DIFF_FILE`：`<HOME>\AppData\Local\Temp\tangmen_gateway_review_20261120\DIFF_FILE.diff`
- `VERIFICATION.txt`：`<HOME>\AppData\Local\Temp\tangmen_gateway_review_20261120\VERIFICATION.txt`
- executable `ROLLBACK.sh`：`<HOME>\AppData\Local\Temp\tangmen_gateway_review_20261120\ROLLBACK.sh`

精确结果已写入 VERIFICATION.txt：

```text
BASELINE_COMMAND=py -3 -c "...BASELINE_FILE.txt... assert ['branch=baseline','field=unknown'] ..."
BASELINE_LITERAL_OUTPUT=BASELINE status=baseline field=unknown
BASELINE_RESULT=exit 0

MODIFIED_COMMAND=py -3 -c "...MODIFIED_FILE.txt... assert ['branch=modified','field=verified'] ..."
MODIFIED_LITERAL_OUTPUT=MODIFIED status=modified field=verified
MODIFIED_RESULT=exit 0

ROLLBACK_COMMAND=C:\Program Files\Git\bin\bash.exe ROLLBACK.sh ROLLBACK_TARGET.txt; py -3 -c "... assert ['branch=baseline','field=unknown'] ..."
ROLLBACK_LITERAL_OUTPUT=ROLLBACK_SCRIPT_EXIT=0; ROLLBACK status=restored field=unknown
ROLLBACK_RESULT=script exit 0; verification exit 0
```

`ROLLBACK_TARGET.txt` 已恢复到 BASELINE SHA-256 `7BF77FADE76C9D2514AB64574EB31F9E018A1C8CE489C058D01638208C6F2199`；`MODIFIED_FILE.txt` 仍保留 `branch=modified / field=verified`，符合“测试另一副本回滚、修改副本保持 changed”。

## 8. 修复后的最小验收门槛

1. 为 F-01 的每个旧 LPC 拒绝分支增加离线 fixture，并证明 `safe_to_execute` 不会为真；对真实隔离 lab 再验证 server refusal 与 projection 一致。
2. 为 F-02/F-03 增加 goal_loop regression：pending+外部 goal completion、verifier true+event_gap，均不得产生 completed ledger。
3. 为 F-04 增加 `accepted=False` + authority 的回归，期望 failed/uncertain。
4. 为 F-05/F-06 增加缺 seq、负 seq、重复冲突 seq、malformed hello/actions/events/action_result 的 schema/gap 测试。
5. 为 F-07/F-08 增加 LoginClient EOF、控制字符、GB18030 encode failure 后 socket 清理测试。
6. 为 F-09/F-10 增加动态 action 行和 MCP structured error schema 测试。
7. 完成上述离线门槛后，再在**新建、独立、空数据、独立端口**的隔离 FluffOS lab 运行 listener、重启、takeover、事件溢出和角色存档验证；在这些证据出现前保持项目状态为未完成/UNKNOWN。

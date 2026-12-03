# 从“快照 + 试探”到“动作契约”：TANGMEN AI 接入的第一性原理重建

- 日期：2026-11-19
- 范围：TANGMEN（FluffOS 3.0 LPC，GB18030）AI 接入层、命令层、游戏体验
- 结论：**不全面重写游戏，重建 AI 与游戏之间的“动作接口”**；先以 Python 动作契约为可运行第一刀，再把 `can_*` 下沉到 LPC
- 相关：[AI-MUD.md](../AI-MUD.md)、[ai-gateway-design.md](ai-gateway-design.md)、[ai-gateway-protocol.md](ai-gateway-protocol.md)、[verification-report.md](verification-report.md)、[final-verification.md](final-verification.md)

---

## 0. 一句话结论

现在的“快照 + 试命令 + 看文本/差分”不是错在快照，而是错在**缺少动作契约**：游戏没有告诉 AI “这个动作需要什么、为什么不能做、做完什么才算成功”。因此正确的重建不是把 20 年 mudlib 推倒重写，而是：

```text
观察层（保留） + 动作契约层（新增） + 现有命令执行层（适配器化，不重写）
```

第一刀已经在 Python 侧落地，并能在隔离服真实运行；第二刀应把契约下沉到 LPC 的 `can_* / do_* / verify_*`，让 `blocked_by` 来自游戏源码而不是桥接层猜测。

---

## 1. 第一性原理拆解

### 1.1 什么是必要的复杂度

| 现有机制 | 是否必要 | 判断 |
|---|---|---|
| 3300 登录通道保持 `interactive()` | 必要 | 大量玩家分支、输出、`net_dead`、重连依赖它；换掉会改动登录/存档核心 |
| 3310 结构化网关 | 必要 | 文本 bot 无法稳定拿到状态；这是观察与执行的唯一结构化通道 |
| `snapshot` 白名单投影 | 必要 | 状态分散在 dbase/对象/临时变量，必须投影；但投影不是契约 |
| `events` + 30s state diff | 必要 | 延迟效果、NPC 行为、战斗只能在事后观察 |
| `force_me` 执行 | 必要 | 保留 alias、`this_player()`、`notify_fail`、玩家分支 |
| 500 事件/8KB 文本/心跳 | 必要 | 资源上限与实时性 |

### 1.2 什么是偶然的复杂度

| 现象 | 根因 | 为什么是偶然复杂度 |
|---|---|---|
| AI 要“先试一下”才知道能不能做 | 命令前置条件只存在于 `main()` 内部 | 可以抽成可查询的 `can_*`，不需要试 |
| `accepted=true` 但没达成目标 | `notify_fail()` 后仍 `return 1`（learn/go 多处） | 返回值语义不统一；应由后置条件验证 |
| 失败只有一句中文，无法程序化处理 | 失败路径直接 `notify_fail`/`write` | 应增加稳定 `reason_code`，文本只做人类可读补充 |
| AI 要同时看 snapshot/room/actions/events | 没有“动作”这个聚合对象 | 动作契约可以把前置、风险、后置验证放在一起 |
| 战斗/守卫/忙碌时行为不确定 | 动态规则（随机 flee、`valid_leave`、owner_special） | 动态部分应返回 `unknown`，静态部分应可查询 |
| 事件队列被 HUD 文本挤占 | 所有 `tell_object` 都进 text 事件 | 可按 msgclass/来源过滤/降采样 |

### 1.3 三个必须承认的事实

1. **快照是观察，不是契约。** 快照能告诉你“我现在 0 潜能”，但不会告诉你“learn 会因此拒绝”。
2. **`accepted` 是 `force_me()` 的返回值，不是结果。** `learn.c` 至少 7 处“拒绝却 return 1”，`go.c` 守卫阻挡也可能 return 1。
3. **动态规则不可能全部静态化。** 随机逃跑、房间 `valid_leave`、NPC 临时状态只能返回 `unknown`；契约的价值是把“未知”显式化，而不是假装全知。

---

## 2. 三条路线对比

| 路线 | 做法 | 优点 | 缺点 | 结论 |
|---|---|---|---|---|
| A. 继续加观察/重试 | 更多快照字段、更多重试、更多文本解析 | 改动最小 | 复杂度线性增长；仍靠试；失败原因不可查询 | 不选 |
| B. 动作契约 + strangler | 新增 `action_contract`；先把 `go/halt/learn/...` 做成 `diagnose → execute → verify`；再把 `can_*` 下沉 LPC | 兼容存档/登录/战斗；可渐进；每步可回滚 | 需要维护一层适配器；短期有重复规则 | **选 B** |
| C. 全面重写 mudlib | 重写命令系统/战斗/存档 | 理论最干净 | 20 年规则、存档、玩家习惯、隐藏分支不可控；无法安全验证 | 不选 |

**边界**：登录、存档、心跳、战斗核心、`valid_socket`、现有玩家命令语义**不重写**；只重建它们对 AI 的接口。

---

## 3. 统一失败分类（blocked_by taxonomy）

所有动作失败先归入一个稳定 code，文本只做补充：

| code | 含义 | 当前来源 | 后续来源 |
|---|---|---|---|
| `busy` | busy/动作未完成 | snapshot `state.busy` | LPC `is_busy()` + busy kind |
| `busy_int` | 整数 busy 无法 halt | `feature/action.c` 语义 | LPC `query_busy()` |
| `gateway_busy_gate` | 网关在 busy 时拦截所有 exec | `aigatewayd.c:920` | 修网关后移除 |
| `no_exit` | 当前房间没有该出口 | `snapshot.room.exits` | `env->query("exits")` |
| `blocked_by_room` | `valid_leave`/守卫拒绝 | 文本分类 | LPC `valid_leave()` 返回值 |
| `encumbered` | 负荷过重/故障 | 文本分类 | LPC `over_encumbranced()` |
| `input_mode` | 输入/编辑模式 | snapshot identity | LPC `in_input()/in_edit()` |
| `not_enough_potential` | 潜能不足 | `level.potential_available` | LPC 学习检查 |
| `skill_unknown` | 快照没有该技能 | `skills` | LPC `query_skill()` |
| `skill_cap_possible` | 经验上限可能挡住 | `lvl^3/10<=combat_exp` | LPC `can_improve_skill()` |
| `cannot_learn` | 师父/门派/叛师等拒绝 | 文本分类 | LPC `recognize_apprentice()`/`valid_learn()` |
| `no_item` | 背包没有目标物品 | `snapshot.inventory` | LPC `present()` |
| `no_target` | 房间没有目标人物 | `room.objects` | LPC `present()` |
| `not_fighting` | 没有战斗却要 flee | `state.fighting` | LPC `is_fighting()` |
| `nothing_to_halt` | 不忙不战斗 | `state` | LPC `is_busy()/is_fighting()` |
| `accepted_false` | `force_me()` 返回失败 | gateway `accepted` | LPC 返回值 |
| `no_postcondition_evidence` | 执行了但状态没变化 | before/after snapshot | LPC `verify_*` |
| `transport_uncertain` | 超时/断线，结果未知 | 客户端异常 | 保持不变 |
| `unknown_action` | 未注册动作 | 契约注册表 | 契约注册表 |

原则：**能查询的不要试；能验证的不要信 accepted；不能确定的明确返回 unknown。**

---

## 4. 本轮已落地（Phase 1：Python 动作契约）

### 4.1 新模块

`ai/action_contract.py`：

- `ACTION_IDS`：`go/halt/look/score/hp/inventory/learn/practice/eat/drink/kill/say/ask/sleep/dazuo/tuna/flee`
- `diagnose(snapshot, room, action, args)` → `available/blocked_by/blockers/warnings/unknown/safety/expected_effect/verify_hint`
- `verify(before, after, action, args, accepted, text)` → `completed/rejected/unknown + reason_code + detail`
- `classify_text(text)` → 把已知中文拒绝映射为稳定 code（保守匹配，避免把成功误判为失败）
- `normalize()`：`north` 与 `go north` 统一

### 4.2 MCP 工具

新增 2 个工具（现共 14 个）：

| 工具 | 行为 |
|---|---|
| `mud_diagnose(action, args?)` | 只诊断，不执行；返回 `available/blocked_by/warnings/unknown` |
| `mud_action(action, args?, wait_ms?)` | 先诊断；不可行**不发命令**；可行则执行，前后快照对比，返回 `completed/rejected/unknown` |

同时增强：

- `mud_actions` 对 `kind=="exit"` 的条目附带 `available` 与 `blocked_by`；
- `mud_execute` 在 `text` 命中已知拒绝时附带 `failure_reason`，`accepted=false` 时给 `accepted_false`。

### 4.3 覆盖动作

| 动作 | 已实现的前置检查 | 后置验证 |
|---|---|---|
| `go <dir>` | busy、输入模式、出口存在、战斗 warning、负重/valid_leave 标 unknown | `room.path` 变化 |
| `halt` | 无事可停、int busy、gateway busy gate | busy/fighting 清零 |
| `learn <master> <skill> [n]` | busy、战斗、潜能、技能是否存在、经验上限 warning、门派 unknown | 潜能下降 + 技能 raw 提升 |
| `practice <skill>` | busy、战斗、技能存在 | 技能 raw 提升 |
| `eat/drink <item>` | 物品存在、food/water 已满 warning | food/water 上升 |
| `kill <target>` | 目标在房间、已战斗 warning、安全性 risky | fighting/enemy_count 变化 |
| `look/score/hp/inventory` | 只读；提示副作用/优先 snapshot | `executed`（无唯一后置） |
| `say/ask/sleep/dazuo/tuna/flee` | 参数/目标/战斗/忙碌 | 文本或 busy/资源变化（部分 unknown） |

### 4.4 验证结果

- `py -m unittest ai.tests.test_action_contract`：22 项 PASS
- `py -m unittest ai.tests.test_action_tools`：5 项 PASS
- `py ai/tests/test_mcp_protocol.py`：PASS，14 tools
- `py -m unittest ai.tests.test_rebuild_regressions`：8 项 PASS
- 隔离服 23300/23310 真实快照：

```text
ROOM /d/register/entry exits ['north','south','east','west']
DIAG go north -> available=true
DIAG go up    -> blocked_by=['no_exit']
DIAG halt     -> blocked_by=['nothing_to_halt']
EXEC go north -> accepted=true
VERIFY        -> completed: /d/register/entry -> /d/register/roomn
```

> 隔离服是 `tmp/isolated_lab_20261119` 的一次性测试角色，未触碰主服存档。

---

## 5. 严重影响体验的问题（按优先级）

### 5.1 命令层审计（已核实）

| 命令/机制 | 证据 | 问题 | 契约/修法 |
|---|---|---|---|
| `go` | `cmds/std/go.c:39-69` 负重/busy；`:121-166` flee；`:164/166` `return 1` | 守卫/逃跑失败仍可能返回 1；`valid_leave` 只有 0/1 | `go` 检查出口/busy；`verify` 看 `room.path`；Phase 2 抽 `query_go_block()` |
| `halt` | `cmds/std/halt.c:7-28` | 函数型 busy 可停；整数 busy 返回“停不下来”；网关 busy 时全拦 | `busy_int`/`gateway_busy_gate`；Phase 2 网关例外 |
| `learn` | `cmds/skill/learn.c:74-196`，尤其 `:120/130/137/146/176/185/196` | 拒绝却 `return 1`；潜能/师父/叛师/经验上限多条件 | 潜能/技能检查；`verify` 看潜能+raw；Phase 2 统一 `reason_code` |
| `quest` | `cmds/usr/quest.c:18-22` | 查询可能自动 `force_me("kill ...")` 开战 | 只读禁区；快照/quest 字段替代 |
| `look` | `cmds/std/look.c:191` | 遍历出口 `find_object` 失败后 `load_object`，触发 reset | 不作为快照；当前房间除外 |
| `score`/`hp`/`inventory` | 输出型命令 | 写屏、隐私、`hp` 潜能是可用量非总量 | 只读提示；优先 `snapshot` |
| 命令限流 | `clone/user/user.c:51` `MAX_COMMAND_ONE_SECTION 30` | 超过 30 条/秒后表现为静默无反应 | 桥接层限速 + 明确提示 |
| HUD 噪声 | `feature/message.c:122`；`hp1` 每拍输出 | 气血/潜能面板进入 `text` 事件，挤占队列 | 按 msgclass/来源过滤、降采样 |
| busy | `feature/action.c:50-57` | 每拍减 1，不是秒；整数 busy 不可 halt | 快照已给 `busy_kind`/`busy_ticks`；契约明确 tick≈2s |

### 5.2 P0

1. **网关在 busy 时拦截所有命令，包括 `halt`**  
   `aigatewayd.c:920`：`if (is_busy()) { accepted=false; }` 在 `cmd` 赋值之前，导致函数型 busy 本来可被 `halt` 中断却发不出去。  
   `halt.c:7-28`：函数型 busy 可中断，整数 busy 返回“停不下来”。  
   **修法**：`gw_exec` 对 `halt` 放行（仍需 `in_input` 检查），契约里的 `GATEWAY_BLOCKS_ALL_WHILE_BUSY` 翻转；加回归。

2. **`accepted=true` 但目标未达成**  
   - `learn.c:120/130/137/146/176/185/196` 等处 `return 1`，前面是 `write`/`notify_fail`；  
   - `go.c:164/166` 守卫/拦截时 `return 1`；  
   - `go.c:121-166` 的 flee 计算含随机数，结果不可静态预测。  
   **修法**：短期用 `mud_action` 的 before/after 验证；中期把这些分支改成 `notify_fail(...); return 0;` 或返回明确 code，并补 `verify_*`。

3. **失败只有中文文本，无法程序化处理**  
   已用 `classify_text` + `failure_reason` 缓解；但文本匹配不是长期方案。  
   **修法**：LPC 失败路径统一 `reason_code`，`action_result` 增加 `reason_code`/`outcome`。

### P1

4. **`quest` 查询可能自动开战**  
   `cmds/usr/quest.c:18-22`：`auto_kill_quest_npc` 且任务 NPC 在房间时直接 `force_me("kill ...")`。  
   **修法**：AI 只读查询禁用 `quest`；快照/quest 字段替代；或加 `quest status` 只读子命令。

5. **`look` 遍历出口会 `load_object` 并触发 reset**  
   `cmds/std/look.c:191`：`find_object` 失败后 `load_object`。  
   **修法**：AI 不用 `look` 做状态读取；快照 `room` 已足够；若必须看，限定当前房间。

6. **HUD/状态行刷屏挤占事件队列**  
   `feature/message.c:122` 对每个 `tell_object` 入 text 事件；`hp1` 每拍输出气血/潜能。  
   **修法**：按 `msgclass`/来源过滤，HUD 降采样；保留 `text` 给对话/任务/战斗关键行。

7. **每秒 30 条命令限流导致“无反应”**  
   `clone/user/user.c:51` `MAX_COMMAND_ONE_SECTION 30`；超过后 `process_input` 返回空串，AI 看到的是静默。  
   **修法**：桥接层限速 + 明确错误；不要把 30 条/秒当作可用预算。

8. **busy 语义不直观**  
   `feature/action.c:50-57`：int busy 每拍减 1；`halt` 不能中断 int busy；AI 容易把 `busy=1` 当 1 秒。  
   **修法**：快照已给 `busy_kind`/`busy_ticks`；文案与契约明确 tick=2s 近似；提供 `wait`/轮询建议。

9. **新手出生后缺少下一步引导**  
   出生流程已自动化，但“出生后做什么”仍靠玩家指南。  
   **修法**：`mud_connect`/`mud_birth` 返回 `next_actions`（look/score/师门/学习）。

### P2

10. **`score`/`hp`/`inventory` 是输出型而非结构化读取**  
    有写屏副作用，且 `hp` 的潜能是可用量不是总量。  
    **修法**：AI 优先 `snapshot`；这些命令只在用户要求时执行。

11. **`available_actions` 仍是静态枚举（complete:false）**  
    房间 `add_action`、NPC `ask` 话题、物品交互不能完整枚举。  
    **修法**：动作契约逐步接入；`complete:false` 保留诚实标记。

12. **`halt` 对整数 busy 无能为力是游戏设计，不是 bug**  
    `halt.c:25-26`：`return notify_fail("你现在停不下来。")`。  
    **修法**：契约明确 `busy_int`，不要反复重试。

---

## 6. Phase 1 的边界与缺口

Python 契约只使用 snapshot/room，因此以下仍标 `unknown`：

- `over_encumbranced()` / `query_encumbrance()`
- `env->valid_leave(me, dir)` 的返回值与副作用
- `me->query("doing")`
- 房间 `owner_special` / `price_build` / `killer` / 坐骑方向限制
- 师父的 `recognize_apprentice()`/`no_teach`/`valid_learn()`
- 随机 flee 的成功率

这不是失败，而是**诚实的边界**：Phase 2 必须把这些检查下沉到 LPC，让 `diagnose` 从 `can_*` 拿结果，而不是在 Python 里复制规则。

---

## 7. Phase 2：LPC 动作契约（下一步源码改造）

### 7.1 先抽 `go.c`

在 `cmds/std/go.c` 中新增：

```c
// 返回 0 表示可走；否则返回稳定的失败码 + 人类可读消息。
// 只放静态、无副作用、可重复调用的检查；随机 flee/valid_leave 仍在 main 内。
mapping query_go_block(object me, string arg)
```

把 `main()` 开头到“出口存在/owner_special/price_build/killer/riding”之前的检查移到该函数，`main()` 调用它并 `notify_fail`；行为、文案、顺序保持不变。这样 `actiond`/`aistated` 可以查询，而不是复制。

### 7.2 新增 `adm/daemons/actiond.c`

建议接口：

```c
mapping query_action(object me, string id, string args);
mapping diagnose(object me, string id, string args);
mapping execute(object me, string id, string args);
mapping verify(object me, string id, string args, mapping before, mapping after);
```

动作注册表项：

```c
([
  "id": "go",
  "command": "go",
  "safety": "reversible",
  "can": (: call_other(GO_CMD, "query_go_block", $1, $2) :),
  "run": (: call_other(COMMAND_D, "run_forced", $1, "go " + $2) :),
  "verify": (: ... :),
  "reason_codes": ({ "no_exit", "busy", "encumbered", "blocked_by_room" }),
])
```

约束：`run` 仍走 `force_me`/命令分发，不直接调 `main()`；`verify` 只读；`can` 不得有副作用。

### 7.3 `aistated.query_actions`

每个 exit/action 增加：

```json
{"id":"go north","kind":"exit","available":true,"blocked_by":[],
 "action_id":"go","args":"north","reason":"","safety":"reversible"}
```

`complete` 仍为 false，但 `available` 不再靠试。

### 7.4 网关 `action_result`

建议增量字段（v1.1，保持 v1 兼容）：

```json
{"type":"action_result","accepted":true,"outcome":"completed",
 "reason_code":"","verified":true,"command":"go north",
 "text":"...","state_delta":{...},"events":[]}
```

`outcome` 取值：`rejected | accepted | running | completed | unknown`。`accepted` 保留旧语义。

### 7.5 网关 `halt` 例外

`aigatewayd.c:920`：

```c
if (function_exists("is_busy", me) && me->is_busy() &&
    gw_trim(payload) != "halt")
{
    gw_exec_result(fd, 0, payload, "（角色正忙，命令未执行）", ([]));
    return;
}
```

只放行精确 `halt`；`in_input/in_edit` 仍拦截。修好后把 `action_contract.GATEWAY_BLOCKS_ALL_WHILE_BUSY` 设为 `False`。

---

## 8. 迁移顺序与验收

### 第一刀（已做）：Python 契约

- 验收：27 项单测 + 隔离服真实 go 验证。
- 回滚：删除 `ai/action_contract.py`、还原 `ai/mcp_server.py` 的两处工具注册即可；不影响游戏进程。

### 第二刀：`go` 的 LPC `query_go_block`

- 改动：`build/lpc/cmds/std/go.c`（先镜像） + `adm/daemons/actiond.c` + `aistated.query_actions`。
- 验收：
  - `build_lpc.py --check` 仅显示预期 diff；
  - 隔离服 `go north` 成功、`go up` 返回 `no_exit`、`valid_leave` 拒绝返回 `blocked_by_room`；
  - 真实玩家命令文本/行为与改前一致（回归脚本对比）；
  - 回滚：恢复两个 LPC 文件并重启隔离服。

### 第三刀：`halt`/`learn`/`eat`

- `halt`：网关 busy 例外 + `busy_kind` 检查。
- `learn`：把 `return 1` 的拒绝分支改为 `return 0` 或返回 `reason_code`；`verify` 看潜能+raw。
- `eat/drink`：物品/饱食度检查。

### 验收指标

- `blocked_by` 覆盖率：首批动作 ≥90% 的拒绝能给出稳定 code；
- `unknown` 率：首批动作 <10%；
- “试了才知道”的次数：同一动作连续失败重试 ≤1；
- `completed` 验证率：移动/学习/进食 ≥95% 有后置证据；
- 现有 `test_e2e`/`play_smoke`/`test_rebuild_regressions` 无回归。

---

## 9. 明确不重写的东西

| 模块 | 原因 |
|---|---|
| 登录 `logind.c` / 3300 协议 | 存档、角色恢复、interactive 语义强依赖 |
| 存档 `dbase`/autoload | 迁移成本与数据风险不可控 |
| 心跳/`feature/action.c` | 全游戏节奏依赖 |
| 战斗/伤害 `feature/damage.c` | 规则多、随机、死亡不可逆 |
| `valid_socket` | 设计文档明确要求不要削弱 |
| 现有玩家命令的文本/别名 | 玩家习惯与脚本依赖 |

**重建的是接口，不是世界。**

---

## 10. 复现与验证命令

```bash
# Phase 1 单测
py -m unittest ai.tests.test_action_contract ai.tests.test_action_tools

# MCP 协议（14 tools）
py ai/tests/test_mcp_protocol.py

# rebuild 回归
py -m unittest ai.tests.test_rebuild_regressions

# 隔离服实测（只读/一次性角色）
py tmp/verify/action_contract_live.py

# 编译
py -m py_compile ai/action_contract.py ai/mcp_server.py ai/tests/test_action_contract.py ai/tests/test_action_tools.py
```

---

## 11. 当前限制

- Python 契约是**投影**，不是游戏权威；`valid_leave`/负重/doing/owner_special 仍是 `unknown`。
- 未修改主服 LPC/未重启主服；`halt` 的网关例外仍是 Phase 2。
- 未覆盖战斗/死亡/任务/经济的完整动作契约；`kill` 只做最小目标/状态检查。
- 事件/状态契约仍以现有 `docs/ai-gateway-protocol.md` v1 为准；v1.1 增量字段尚未实现。

---

## 12. 一句话给下一任

先把“能不能做、为什么不能、做完是否真的生效”变成可查询的契约；能查询的不要试，能验证的不要信 `accepted`，不能确定的明确返回 `unknown`。全面重写 mudlib 不是第一性原理，**重建 AI 与游戏之间的接口**才是。

# AI/MCP Gateway fail-closed 与动作权威关联复核 v4

日期：2026-11-20（Asia/Shanghai）  
专项：B — AI/MCP gateway fail-closed / action authority  
范围：当前 Python MCP/client/contract/goal-loop，`build/lpc` UTF-8 overlay 中的 `aigatewayd.c` 与 `aistated.c`，旧 LPC `TANGMEN` 中的 gateway/state/action/halt 实现，相关协议/设计文档、测试及 `09_gateway_fail_closed_review.md`。本报告只新增，不改旧报告、源文件、测试、overlay 或正式 coverage index。

## 1. 结论

当前可以确认 Python fixture 层有多项 fail-closed 修正，但没有真实 3310 gateway / LPC 执行动作证据。关键结论：

1. **函数型 busy 时 `halt` 被网关不可达地拦截。** 旧 LPC `halt.c` 明确用 `interrupt_me()` 中断函数型 busy；当前 `aigatewayd.c` 在执行任何命令前无例外地检查 `is_busy()`，busy 即返回 `accepted=false`，尚未调用 `force_me()`。Python contract 因此将该状态设为硬阻塞。该路径 fail-closed，但 AI 不能停止睡眠/打坐等可中断动作。
2. **v1 没有 action/request/operation correlation、服务端幂等 ledger、动作状态查询或远端 cancel。** wire `seq` 是网关全局消息序号，不是请求 ID；`accepted` 只是 `force_me()` 同步返回；`action_result.pending` 在 LPC 中固定为 0。goal-loop 的 `action_id` / `operation_key` 只在 Python 抽象协调器和进程内 ledger 中存在，未传给 MCP/gateway。
3. **accepted 与 completed 的契约分层已补强，但协议文档与兼容字段仍有歧义。** 当前 Python 在无 authority 时把 canonical `result_state` 保持为 `uncertain`、`postcondition_status=unknown`，但为兼容将原始快照变化时的旧 `verification.status` 保留成 `completed`。`test_snapshot_delta_without_authority_is_not_completion` 明确锁定该双层值；协议文档却写成 `status="unknown"`。新调用方必须看 `result_state`，旧调用方仍可能误读旧字段。
4. **事件缺口检测有可复现的 schema 缺陷。** Python 接受完全没有 `seq` 的 event，`latest` 不推进、`gap=false`，同一事件可按相同 cursor 重复返回。另，LPC `drops[cid]` 是绑定期累计计数，事件查询将其原样返回；Python 见任何非零 `dropped` 即标 `gateway_truncation`，所以即便请求 cursor 已超过旧丢失区，也会继续报告 gap，直到绑定释放/重建。协议没有 `oldest_retained` / `first_missing` 等能按 cursor 判定缺失范围的字段。
5. **超时处理不会盲重发，属于正确的 fail-closed；但重连和错误投影仍缺口。** GatewayClient 单飞请求并在超时后关闭 socket，避免迟到的同类响应错配。Session 重连替换 dead GatewayClient 时没有显式 close/join 旧对象；断线 reader 本身只置 closed，资源清理因此依赖连接对象回收。MCP `mud_execute` 的错误包装会丢掉 `ToolError.phase/reason_code` 等机器字段；`mud_action` transport-unknown 分支也未带文档要求的 `result_state` / `retry_policy`。

### 结论边界

| 证据层 | 本轮结果 | 可支持的结论 |
|---|---|---|
| 静态源码 | 已检查当前 `ai/`、`build/lpc/` 与旧 LPC 指定路径 | 可说明代码路径及 wire schema；不等于 FluffOS 运行行为 |
| Python unit/fixture | 125 tests 通过；另有两个只读 synthetic probe | 仅证明 Python 分支/fixture，不证明 LPC authority 或实际 socket |
| 本机隔离 listener | 3300/3310 均无 LISTENING socket | 本轮没有在线 gateway/lab 可验证 |
| 正式运行 / 真实角色 | 未运行 | 状态为 **无法确认**；不宣称 gateway、真实权限、durable exactly-once 或整体重写完成 |

本轮不修改正式索引。对索引负责代理的建议是按独立字段记状态：Python 局部 accepted/goal-loop gap 分支可记“已有等价实现并验证（fixture 层）”；halt busy 特例、wire correlation/status/cancel/idempotency 与 event cursor loss contract 记“需要补写”；真实 LPC/live listener 结果记“无法确认”。fixture 状态不得升级成全量或正式运行验证。

## 2. 当前对象与哈希基线

本表为本轮复核期间读取到的实际文件哈希；`09` 原报告中 `action_contract.py` 和 `goal_loop.py` 的哈希/字节数已过期，不能将其当作现在的代码快照。复核时两文件在并行工作期间出现过版本变化；本表最后读取到的 current snapshot 为：

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| `.\ai\mcp_server.py` | 76096 | `66BEDF747855E29A150C9CDAFEC6C892AF24C79F8C650221662B86521FB6CB52` |
| `.\ai\mud_client.py` | 35064 | `3F37DC4221B8F9D9021E742DA4D46F6BA6F8CA0273B0EEBF9C9EF4D90C31C522` |
| `.\ai\action_contract.py` | 54187 | `8D412BE45C1CA050310B6DB8A0A4DB87145802FE12765938383E874E51C44A87` |
| `.\ai\goal_loop.py` | 37238 | `04908106C8A3328E0D91A1909D9EE83A66760111273488589F897DAF8C2B6374` |
| `.\docs\ai-gateway-protocol.md` | 14486 | `94D0BEAB4B524292EB104AA3F7A6485517A03DE17AEC268CFC94BD3F4ADE8E56` |
| `.\build\lpc\adm\daemons\aigatewayd.c` | 29887 | `FC5F66CCF6477A71CC43571C64932882C9878CCF2CE0CE65B9F40A5A7C85884B` |
| `.\build\lpc\adm\daemons\aistated.c` | 24834 | `7195D9C5DE61B33F0E3D5EBDA1ADF04CED540F52A150D2CF34523CEEB4A1CC2F` |
| `.\TANGMEN\adm\daemons\aigatewayd.c` | 29802 | `32DAEA14F14DA0939F64966FEB079F7472ABDDAFAE78D59DDD040235F9A8511A` |
| `.\TANGMEN\adm\daemons\aistated.c` | 24795 | `01BE37B99D36BB04B297E2B3160259F13D561A50F490D3D23379D3311D969D60` |

`build/lpc` 与 `TANGMEN` 的 gateway/state 文件哈希不同；本轮按工作区约定以 UTF-8 overlay `build/lpc` 为当前待集成源，同时只读核对旧 `TANGMEN/cmds/std/halt.c` 和 `TANGMEN/feature/action.c` 的游戏行为。没有由此推断 overlay 已部署到某个运行中的服务器。

## 3. 发现与证据

### G-01 [P1 功能阻断] gateway busy gate 将旧 LPC 可中断的 `halt` 拦在 `force_me()` 之前

- 旧行为：`TANGMEN/cmds/std/halt.c:7-10` 在 `is_busy()` 且 `query_busy()` 不是整数时调用 `interrupt_me(me)` 并成功返回；整数 busy 则不会按此路径中断。`TANGMEN/feature/action.c:47-48,72-106` 显示 `query_busy()` 可返回函数，`interrupt_me()` 会处理 busy 与 interrupt callback。
- 当前 gate：`build/lpc/adm/daemons/aigatewayd.c:915-925` 先拒绝 `in_input()` / `in_edit()`，之后对任意 `is_busy()` 一律 `gw_exec_result(..., 0, ...)`，再往后才检查/调用 `force_me()`（约 925、后续 950+）。没有按命令名区分 `halt` 的分支。
- Python 投影：`ai/action_contract.py:85,332-359` 把 `GATEWAY_BLOCKS_ALL_WHILE_BUSY=True` 固化为 `gateway_busy_gate` 硬阻塞；`mud_action()` 对 hard blocker 返回 `executed:false`（`ai/mcp_server.py:1083-1113`）。
- Fixture：`ai/tests/test_action_contract.py` 的 `test_halt_function_busy_is_gated_by_gateway` 通过，断言当前 diagnosis 阻塞该动作。这是与源码一致的 fixture，并非 `halt` 已可执行的证据。
- 结果：调用 `mud_action(halt)` 时，Python 在发送前阻止；调用原始 `mud_execute("halt")` 时，gateway 在 `force_me()` 前返回 `accepted=false`。正常 game-command permission 和 `halt.c` 逻辑未获得运行机会。此处属于“功能不可达”的 fail-closed，不是权限绕过。
- 建议验收：网关只在 `in_input/in_edit` 仍为 false、binding epoch 有效且当前 busy kind 为可中断函数时允许 `halt` 到达 `force_me()`；整数 busy 继续阻断/返回清楚原因；战斗中 halt 仍由原 LPC 规则裁决。需要独立 FluffOS lab 证明函数型 busy 确实能中断，不能用 Python fixture 替代。

### G-02 [P1 缺能力] 当前 wire 没有可闭环的请求/动作标识、幂等、状态查询或 cancel

- 请求头只有 `AIGW1 <op> <sid> <token> <len>` 与 payload（`docs/ai-gateway-protocol.md:42-55`）。响应 envelope 的 `seq` 是单调网关序号（协议 `:62-67`；LPC `gw_envelope` / `gw_reply`），不是 request ID，也没有客户端发来的 correlation 值。
- gateway `action_result` 只输出 `accepted/command/text/state_delta/pending`（`build/lpc/adm/daemons/aigatewayd.c:855-866`）；`pending` 固定为 0。无 `request_id/action_id/operation_id/idempotency_key`，无 `action_status`/`cancel` op。events 的 `action` 只含 `command/phase`，没有该命令对应的 correlation（协议 `:252-262`）。
- MCP catalog 有 `mud_status/mud_execute/mud_action/mud_events`，没有 `mud_cancel` 或 action-status tool（`ai/mcp_server.py:1369-1490,1594-1614`）。`mud_status()` 只投影本地 `login/gateway/bound/char/gateway_boot/last_seq`（`:824-834`），不是服务器的 action 查询。
- Python goal-loop 有 `PlannedAction.action_id/operation_key` 与 `MemoryLedger`，但 `ControlAdapter.submit()` 只接受抽象 `operation_key`，并无生产 MCP→gateway adapter 传输证据；`MemoryLedger` 只有进程内字典与锁，注释明确不是 crash-safe/cross-process ledger（`ai/goal_loop.py:74-91,120-195,573`）。这证明不了持久幂等或崩溃恢复。
- `GoalCoordinator.cancel()` 只在本地结束协调器、清掉其 pending 引用（`ai/goal_loop.py:339-350,437-438`），不会发送 LPC cancel/halt；已提交 ledger 项仍未决。这不是 remote cancellation。
- `action_contract._authority_postcondition()` 接受非空 correlation 字符串，并可检查声明 action（若有）（`ai/action_contract.py:898-922`），但该函数没有 expected request/action ID 参数可与当前正在验证的 gateway 操作比对。当前 `mud_action()` 实际调用 `verify_action()` 时不传 gateway authority；协议也确认 v1 没有 authority object（`docs/ai-gateway-protocol.md:197-200,329-335`）。因此 authority fixture 不能冒充当前网关真实动作关联。
- 建议：v2 追加 request_id/action_id/idempotency_key，server 收到后原子创建 durable action ledger；每个响应/事件回传 correlation；定义 accepted/running/completed/failed/unknown commit point；提供按 action id 查询和取消/中断的终态语义。新旧协议协商/无 ID peer 的兼容路径必须分开，旧 v1 不承诺 exactly-once。

### G-03 [P1/P2 契约不一致] `accepted` 不等于完成；legacy `status` 与 canonical `result_state` 可冲突

- LPC `gw_exec_result()` 将 `accepted` 设为 `force_me()` 同步返回值，且 `pending` 固定为 0（`build/lpc/adm/daemons/aigatewayd.c:855-866,952-985`）。协议也明确 accepted 不是目标完成证据（`docs/ai-gateway-protocol.md:115-123`）。延迟的 busy/任务副作用仍需要之后的 server authority 或状态核对。
- 当前 Python 对未关联的 snapshot delta 已将规范字段收紧：`verify()` 将无 authority 的 delta 转成 `status` 内部 unknown，并将 `result_state=uncertain/postcondition_status=unknown/retry_policy=reconcile_before_retry`。为兼容旧客户端，最终输出又将 legacy `status` 复原为 `completed`（`ai/action_contract.py:1083-1103,1147-1170`）。对应测试 `test_snapshot_delta_without_authority_is_not_completion` 断言 `status=completed` 同时 `result_state=uncertain`（`ai/tests/test_action_result_semantics.py:89-96`）。
- 文档 `docs/ai-gateway-protocol.md:173-200` 要求新客户端使用 `result_state`，这是正确的兼容边界；但第 200 行声称 raw delta 是 `status="unknown"`，与当前代码/测试实际值不符。文档中的“status unknown”应修正或解释旧字段兼容例外。
- `accepted=False` + authority 的旧 F-04 分支已被当前 Python 修正：`verify()` 先要求 strict bool，再在 `accepted is False` 时直接返回 rejected，不让 authority 升级；测试 `test_rejected_transport_cannot_be_upgraded_by_authority` 通过（`ai/action_contract.py:1119-1138`，对应测试 `:141-161`）。这仅验证 Python helper，不是服务器发出的 authority。
- 风险：使用旧 `verification.status` 的客户端仍可能把未关联快照变化当成完成；执行器应采用 `result_state`，并在 v2 让 authority 对应本次实际 request/action ID。

### G-04 [P1/P2] event `seq` 与 gap 识别仍存在可复现缺口

1. **缺 `seq` 的 event 被接受并重复返回。** `Session._ingest_event()` 只在 `seq` 字段“存在但非 int”时拒绝，缺字段通过并追加缓存；`_events_since()` 对无整数 seq 的 event 无条件返回，`latest/cursor` 只推进到整数 seq（`ai/mcp_server.py:428-495,1278-1291`）。协议 envelope 要求 `seq`（`docs/ai-gateway-protocol.md:62-67`）。离线 probe 两次读取同一 cursor 均得到该 event、`gap=false/latest=0`，详见 VERIFICATION。
2. **服务端 `dropped` 不是相对请求 cursor 的缺口范围。** `gw_push()` 增加 `drops[cid]` 累计计数（`build/lpc/adm/daemons/aigatewayd.c:529-547`）；`gw_events()` 不论 since 是否晚于被淘汰事件，仍返回该累计计数（`:830-852`）。MCP `mud_events()` 对任何非零值都加 `gateway_truncation`（`ai/mcp_server.py:1292-1312`）。离线 fake gateway probe 设 `since=999`、空 events、`dropped=1`，仍输出 `gap=true`；真实 LPC 的 `drops` 累计行为由静态源码确认，未做 server runtime 验证。当前缺 `oldest_retained/first_missing/dropped_before_since` 等字段，故无法知道 cursor 是否已越过历史缺口。
3. **malformed events 容器静默变成空/忽略。** MCP 遍历 `batch.get("events") or []`，没有先验证 list 与 event schema（`ai/mcp_server.py:1238-1244`）；`events="bad"` 会逐字符喂入 `_ingest_event()` 后忽略，未自动进入 protocol-schema gap。现有事件测试覆盖非整数 seq，但没有缺 seq 回归（`test_event_reliability.py:271-281`），也没有 malformed `events` 容器的 gap 回归。
4. **已有保护仍有效（fixture 层）。** MCP 对 gateway dropped、local buffer truncation、disconnect、boot reset、terminal/takeover 等维护 gap/state；`GoalCoordinator` 现在在普通 verifier 前检查 `event_gap`，并对 submit/wait 路径 fail-closed（`ai/goal_loop.py:613-626,630-688`）。

建议 v1 至少将缺 `seq`/错误 events schema 标成 `protocol_schema_error + gap/unknown`，不得当完成证据；v2 明确 `stream_id=(server_boot,char,epoch)`、event_seq、oldest/latest/next、相对 cursor 的 dropped 范围。对每个 operation 再用 action correlation，而非只靠“完整事件流”。

### G-05 [P2 生命周期/错误投影] 超时能 fail-closed，但显式重连与 MCP 错误结构需收口

- `GatewayClient.request()` 以 `_req_lock` 单飞，按响应 type 收敛；超时即 `_abort()` 关闭 socket 并抛 `GatewayTimeout`（`ai/mud_client.py:660-712`）。这是没有 request ID 时避免旧响应错配的保护，当前无盲重试。
- `_read_loop()` EOF/错误 finally 只设置 closed 并放入 `__closed__` 响应（`ai/mud_client.py:779-804`）。`Session._ensure_gateway()` 在旧 gateway 已 dead 时直接建立/替换对象，未先调用旧对象 `close(send_quit=False)` 或 join（`ai/mcp_server.py:506-531`）。源代码可确认缺显式清理；是否在具体 Python/FluffOS运行中形成持久 fd 泄漏没有实测，列为 DERIVED 风险，不写成已观察泄漏。
- `mud_events()` 不隐式 reconnect/bind，断线会返回 disconnected/gap；这是正确的显式恢复边界（`ai/mcp_server.py:1232-1276,1292-1315`）。新 boot 会清本地缓存并加 `gateway_boot_changed`（`:521-530`）。
- `mud_execute()` 在 timeout/close 时构造带 `phase="unknown"/reason_code="transport_uncertain"` 的 `ToolError`（`:959-989`），但 `_call_tool()` 捕获后只回 `{content:[text],isError:true}`（`:1618-1636`），外层 MCP 客户端拿不到结构化 retry 状态。`mud_action()` 对这类异常输出 `executed:true/verification.status=unknown`，分支缺 `result_state` 与 `retry_policy`（`:1115-1139`），与协议要求调用者 `reconcile_before_retry`（`:202-209,292-296`）不完全一致。
- 建议：dead client 替换前显式 close/join；标准化 ToolError 的机器可读结果字段；为 `mud_action` transport unknown 补齐 `result_state=uncertain`、`retry_policy=reconcile_before_retry`，但不返回未验证的 completed。

### G-06 [更新旧审查] `09_gateway_fail_closed_review.md` 的若干 finding 已过时，残余项仍有效

旧报告 2026-11-20 的静态/fixture 结论不能整体照搬到当前快照：

| 旧报告 finding | 当前复核 | 证据边界 |
|---|---|---|
| F-01：`sleep/kill/eat/drink/practice/ask` 的关键 LPC 前置缺失却可 `safe_to_execute=true` | 当前 `action_contract.py` 对这些动作补了 `lpc_*_preconditions_unverified` 等 unknown blockers；unknown 会令 `safe_to_execute=false`。旧 fail-open claim 对当前 Python 源不再成立 | 当前单测 `test_legacy_lpc_gates_are_unknown_and_not_safe`、`test_other_lpc_mutation_gates_do_not_fail_open` 通过；仍没有 LPC `can_*` 权威投影/live 权限验证 |
| F-02：pending action 仅因外部 goal predicate 满足就完成 | 默认现为 `goal_reached_but_operation_unverified` / UNKNOWN；只有显式 `allow_external_completion` 可结束 goal，ledger operation 仍 submitted | 当前 `test_goal_predicate_cannot_complete_unverified_pending_operation` 与 `test_explicit_external_completion_does_not_complete_operation_ledger` 通过 |
| F-03：普通 verifier 可越过 event gap | 已在 submit 与 wait 先查 gap，返回 UNKNOWN/event_gap | 当前 `test_event_gap_blocks_true_action_verifier`、`test_wait_mapping_event_gap_is_not_discarded` 通过 |
| F-04：`accepted=False` 仍被 authority 升成 completed | 已在拒绝 transport 分支前置阻断升级 | 当前 `test_rejected_transport_cannot_be_upgraded_by_authority` 通过 |
| F-05/F-06：缺 seq 与 schema 不严 | 仍未闭合，且本轮 probe 复现缺 seq 重放；malformed events 容器没有 fail-gap | 当前 mcp_server 相关路径与协议仍一致有差异 |
| F-10/F-11：MCP transport error 丢结构、重连不显式关闭旧 gateway | 仍可从当前 mcp_server/mud_client 路径确认 | Python/MCP fixture，不证明真实 socket fd 最终状态 |

因此旧报告中的 F-01 至 F-04 需按当前 hash 和本轮测试重标；不要把原始报告当本日状态。旧/当前文件 hash 差异也意味着旧报告测试不自动代表此快照。

## 4. 本轮测试与命令结果

### 4.1 Python targeted unittest

命令（baseline 与报告写入后的 modified 将以同一源树重跑，输出存于本报告事务目录）：

```text
py -3 -m unittest -v ai.tests.test_action_contract ai.tests.test_action_gateway_guard ai.tests.test_action_projection ai.tests.test_action_result_semantics ai.tests.test_action_tools ai.tests.test_event_reliability ai.tests.test_gateway_routing ai.tests.test_goal_loop ai.tests.test_mcp_protocol ai.tests.test_rebuild_regressions
```

本次基线输出末尾：

```text
Ran 125 tests in 0.161s

OK
EXIT_STATUS=0
```

覆盖 Python 的动作 gate/结果语义、accepted/schema、route/session、事件 gap、goal-loop ledger 与 MCP schema。以上全部是 unittest/mocked/socket fixture；不证明真实 LPC authority、账号/角色运行、跨进程 durable ledger、真实 listener 或 exactly-once。

### 4.2 只读 synthetic event probe

命令：

```text
PYTHONPATH=. py -3 .\tmp\gateway_fail_closed_review_transaction_20261120\fixture_probe.py
```

逐字输出：

```text
SEQLESS {"first_events": [{"text": "fixture-no-seq", "type": "text"}], "first_gap": false, "first_latest": 0, "second_events": [{"text": "fixture-no-seq", "type": "text"}], "second_gap": false, "second_latest": 0}
CUMULATIVE_DROP {"dropped": 1, "events": [], "gap": true, "gap_reasons": ["gateway_truncation"], "since": 999}
EXIT_STATUS=0
```

这是 Python Session + fake gateway fixture。`SEQLESS` 是当前 Python 行为的可复现结果；`CUMULATIVE_DROP` 证明 Session 对 fake gateway 的 dropped 字段处理。真实服务是否始终返回累计 drops，是由当前 LPC `gw_events()` 静态源码推导，未运行 LPC。

### 4.3 listener 状态

只读 `Get-NetTCPConnection -State Listen` 检查返回：`NO_LISTENERS_3300_3310`。本轮没有连接/操作实际账号、角色或生产服务；因此所有 runtime/action-authority 结论保持 **无法确认**。

## 5. 修复/验收顺序

1. 修正 busy gate：保留 `in_input/in_edit`、epoch 与 offline guard；仅为规范化 `halt` 增加 server-side busy 例外，并让 LPC 自身 `halt.c` 作最终决策。增加“函数型 busy 可 halt、整数 busy 不会误中断、其他 busy 动作仍拒绝”的 gateway fixture 与隔离 FluffOS 集成验收。
2. 冻结 wire correlation/status：给请求和所有响应/event 增加 request/action/operation correlation；定义 accepted/running/completed/failed/unknown 和 commit point。accepted=true 不得直接完成；没有 ID 的 v1 保持无自动重试。
3. 提供服务端 durable idempotency/状态查询/cancel；将 coordinator operation_key 映射到服务端 action id；明确 cancel 仅阻止后续工作还是可中断当前动作。进程内 `MemoryLedger` 不能作为持久 Exactly-once 证据。
4. 修正事件契约：拒绝缺失/非法 seq，events 容器/schema 错误变 gap/unknown；服务端返回相对 cursor 的 dropped range/oldest retained；回归“cursor 已越过旧丢失区”不应永久 gap；保证丢失范围内 action 不会误完成。
5. 校正文档的 legacy `status` 与 canonical `result_state` 示例/约束；补 `mud_action` transport-unknown 的结构字段与 MCP 外层错误 payload。
6. 完成离线门槛后，在新建、独立端口/空数据的隔离 FluffOS lab 实测 busy/halt、请求断线/超时/重连、event drop/cursor、takeover 与状态恢复。隔离运行证据与正式运行证据分别记录；不以 fixture 代替。

## 6. 本报告文件事务

交付目标在审计开始时不存在（初始探测为 `MISSING .\docs\parallel_agents\16_gateway_v4.md`）；本次只新增该专属报告。源码和 coverage index 未修改。报告正文如有后续修订，以旁侧 `VERIFICATION.txt` 的最终哈希与测试结果为准。


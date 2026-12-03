# AI/MCP Gateway fail-closed 独立代码复审（23）

日期：2026-11-20（Asia/Shanghai）  
范围：`.\ai` 当前 Python client/MCP/action/goal-loop 及其测试；只读核对 `build\lpc\adm\daemons\aigatewayd.c`、旧 `TANGMEN\cmds\std\halt.c`、协议文档。  
本复审不连接 3300/3310、不使用真实账号/角色、不触碰正式存档或经济状态。`.` 不是 Git 根，因此没有可用的 staged/working-tree diff；本报告按当前实际文件与既有 baseline 副本复核。

## 结论

本轮对 Python 适配层发现并修复了 8 类可复现的 fail-open/状态误报：登录 EOF liveness、登录字段 framing、hello 字段类型、缺失/非法 event seq、events/actions 容器 schema、动态动作安全投影、MCP 结构化 transport error、JSON-RPC envelope，以及替换断线网关前的旧 socket 释放。新增 9 个回归测试；完整离线套件由 baseline `125` 增至 modified `134`，均 exit `0`。

**仍不能批准整体重写或 AI 自主游玩闭环。** 下面的 P1 缺口涉及当前 wire/LPC 的能力，不是 Python fixture 能补出来的：busy 时 `halt` 到不了旧 LPC 的中断分支；请求/动作没有跨进程 correlation/idempotency/durable ledger；网关 `dropped` 只是累计计数，无法按请求 cursor 判定缺口。真实 gateway/LPC/listener、断线重连、事件溢出、authority postcondition、跨进程崩溃恢复仍未验证。

## P1 findings（合并前必须有明确修复或接受记录）

### G-01：网关 busy gate 使旧 LPC 可中断的 `halt` 功能不可达

**文件/行号**

- `.\build\lpc\adm\daemons\aigatewayd.c:915-924`：`in_input/in_edit` 后对任何 `is_busy()` 统一 `accepted=0` 返回，未按命令区分。
- `.\TANGMEN\cmds\std\halt.c:7-10`：函数型 busy（`!intp(query_busy())`）应调用 `interrupt_me(me)` 并返回成功。
- `.\ai\action_contract.py:81-85`：`GATEWAY_BLOCKS_ALL_WHILE_BUSY=True`，Python 也把该阻断固化为硬门。

**失败场景**：角色正在 `sleep/dazuo/tuna` 等函数型 busy，AI 发送 `halt`。网关在调用 `force_me()` 前返回 `accepted=false`，旧 `halt.c` 的 `interrupt_me()` 永远不会运行；AI 只能等待 busy 自然结束。该行为是 fail-closed（没有权限绕过），但直接丢失玩家可用的中断能力。

**证据边界**：静态源码证据；没有可用 FluffOS listener，函数型 busy 的 live 中断尚未运行验证。修复需要网关识别 `halt`、区分函数型/整数型 busy，并以独立隔离服务回归；不能只改 Python allowlist。

### G-02：v1 wire 没有请求/动作 correlation、幂等键、状态查询或远端 cancel

**文件/行号**

- `.\docs\ai-gateway-protocol.md:42-67`：请求头仅有 `op/sid/token/len`，响应 `seq` 是网关全局序号，不是请求 ID。
- `.\build\lpc\adm\daemons\aigatewayd.c:855-866`：`action_result` 只有 `accepted/command/text/state_delta/pending`，`pending` 固定为 `0`，没有 action/request/operation/idempotency 字段。
- `.\ai\goal_loop.py:121-133`：`PlannedAction.action_id/operation_key` 只存在协调器抽象层；`ControlAdapter.submit()` 的生产 MCP→gateway 传输没有把它写入 wire。
- `.\ai\goal_loop.py:169-188`：`MemoryLedger` 明确仅进程内、非 crash-safe、非跨进程 lease。
- `.\ai\goal_loop.py:341-352`：goal 结束时会清空 pending 引用，但不会向 LPC 发送 cancel，也不会把服务端提交变成可查询终态。

**失败场景**：exec 已发出后客户端超时/进程崩溃，重连只能重新读 snapshot/events，不能按同一个操作 ID 查询“已执行/执行中/完成/失败”；没有 durable reservation，无法证明重试不会重复副作用。当前 `operation_key` 不能冒充服务端幂等。

**建议**：v2 增加 `request_id/action_id/idempotency_key`，服务端原子 ledger、action-status 查询、cancel/interrupt 终态及事件 correlation；旧 v1 明确“不承诺 exactly-once”。

### G-03：gateway `dropped` 是累计计数，不能按 cursor 判断当前缺口

**文件/行号**

- `.\build\lpc\adm\daemons\aigatewayd.c:529-547`：evq 淘汰时递增 `drops[cid]`，只保存绑定期累计数。
- `.\build\lpc\adm\daemons\aigatewayd.c:817-852`：`events` 查询无论 `since` 多新都原样返回累计 `dropped`，没有 `oldest_retained/first_missing/dropped_before_since`。
- `.\ai\mcp_server.py:1366-1391`：Python 看到任意非零 gateway dropped 就标 `gateway_truncation`/`gap`。

**失败场景**：早期 cursor 曾发生溢出，之后调用方已从最新 retained event 开始读取，仍会因同一累计值永久得到 `gap=true`；反之若服务端在 cursor 之前丢失的区间无法由累计数界定，调用方也无法知道本次请求是否真的缺口。状态机会停在 unknown 或错误要求 reconcile。

**建议**：服务端返回与 `since` 相关的缺口范围（至少 `oldest_retained`、`first_missing` 或 `dropped_before_since`），客户端按区间判定 gap；绑定/重启时重置并带 boot/epoch。需隔离服务验证 500/2000 事件溢出。

## P2 findings（应在协议/整体重写契约中收口）

### G-04：legacy `status` 与 canonical `result_state` 可同时表达“完成”和“不确定”

`.\ai\action_contract.py:1103-1112,1161-1173` 对无 authority 的快照 delta 保留旧 `status="completed"`，同时给新字段 `result_state="uncertain"`、`postcondition_status="unknown"`；`.\docs\ai-gateway-protocol.md:194-200` 却把该情形写成 `status="unknown"`。旧客户端若只读 `verification.status` 仍可能把偶然房间变化当成完成。

当前测试 `test_snapshot_delta_without_authority_is_not_completion` 已锁定这组双层值，说明这是兼容取舍而非测试遗漏。应在协议中明确旧字段的兼容例外，并在新客户端强制使用 `result_state`；v2 应移除歧义。

### G-05：响应 envelope 的 `v/seq/type/ok` 仍未在 `GatewayClient` 统一强校验

协议要求每条消息带 `v/seq/type/ts/ok`（`docs\ai-gateway-protocol.md:57-67`），但 `.\ai\mud_client.py:845-873` 的 `_handle_line()` 只按 JSON object 和 `type` 路由，`seq` 缺失/负数、`v/ok` 缺失仍可进入 response queue。当前 Session 层已拒绝缺失/非法 event seq（本轮修复），但 hello/action_result/snapshot 等 response 仍可能在字段不完整时被当作正常 reply。

**建议**：在 reader 层统一验证 envelope；schema error 应进入明确的 fatal/error reply 或连接终止，不能把 malformed response 当空数据。需要兼容旧 peer 时显式协商，不要静默降级。

### G-06：`mud_execute` 对 `text/command/state_delta` 容器仍有静默兜底

`.\ai\mcp_server.py:1093-1107` 把非字符串 `text` 变成空字符串、把缺失/非 mapping 的 `state_delta` 变成 `{}`，只对 `accepted` 做严格 schema gate。恶意/损坏 reply 可因此失去失败文本或状态差异而继续走正常分支；`accepted=true` 仍不能证明目标完成，但结构错误至少应显式 `protocol_schema_error`/unknown。

**建议**：校验 `command`、`text`、`state_delta` 类型和 response `seq`; 任一不合法时保留 raw-safe 摘要并返回 `result_state=uncertain`，不把字段替换成“正常空值”。

## 本轮已修复并有回归证据

以下修复均只涉及 `.\ai` 与新增测试，未改 LPC/build/save/payment：

1. `LoginClient.drain()` 在 EOF/OSError 立即 `close()`，`connected` 不再残留 true。
2. `LoginClient.login()` 拒绝 `CRED_SEP`、CR/LF/NUL 与不能 GB18030 编码的 account/password/email/create_name/gender/avatar，避免固定字段 framing 被注入。
3. `GatewayClient.hello()` 不再把 `chars="abc"` 拆成字符列表；非法 sid/heartbeat/server_boot/chars 返回 `protocol_schema_error`。
4. Session 丢弃缺失/非法 event seq 并标 `protocol_schema_error`；畸形 terminal 同时撤销本地 bound authority，避免重复重放。
5. `mud_actions()` 对 `data` 容器做 schema gate；无法由 action contract 诊断的动态动作显式 `safe_to_execute=false/precondition_state=unknown/result_state=uncertain`。
6. `mud_events()`/`mud_execute()` 不再把畸形 events/dropped/gap_reasons 静默当空结果，进入 gap/protocol schema 证据。
7. Session 替换断线 GatewayClient 前先关闭旧 socket；MCP transport unknown 通过 `structuredContent.error{phase,reason_code}` 保留机器字段。
8. McpServer 严格拒绝缺少 `jsonrpc="2.0"`、非法 method 或无 method 的 request。

## 测试与事务工件

新增测试文件：`.\ai\tests\test_gateway_fail_closed_review.py`（9 个测试）。

### 实际命令与结果

```text
BASELINE_COMMAND=py -3 -m unittest discover -s .\ai_baseline_review_20261120\tests -p test_*.py -q
BASELINE_LITERAL_OUTPUT=Ran 125 tests in 0.140s / OK
BASELINE_EXIT_STATUS=0

MODIFIED_COMMAND=py -3 -m unittest discover -s .\ai\tests -p test_*.py -q
MODIFIED_LITERAL_OUTPUT=Ran 134 tests in 0.132s / OK
MODIFIED_EXIT_STATUS=0

MCP_PROTOCOL_COMMAND=py -3 .\ai\tests\test_mcp_protocol.py
MCP_PROTOCOL_LITERAL_OUTPUT=RESULT: PASS
MCP_PROTOCOL_EXIT_STATUS=0

COMPILE_COMMAND=py -3 -m py_compile .\ai\mud_client.py .\ai\mcp_server.py .\ai\tests\test_gateway_fail_closed_review.py
COMPILE_LITERAL_OUTPUT=(empty)
COMPILE_EXIT_STATUS=0
```

逐字节事务记录、hash、diff 和 rollback：

- `.\tmp\gateway_fail_closed_review_transaction_20261120\MODIFIED_FILE`
- `.\tmp\gateway_fail_closed_review_transaction_20261120\DIFF_FILE.diff`
- `.\tmp\gateway_fail_closed_review_transaction_20261120\VERIFICATION.txt`
- `.\tmp\gateway_fail_closed_review_transaction_20261120\ROLLBACK.sh`

回滚脚本在 `rollback_test_20261120` 副本实测：`ROLLBACK_SCRIPT_EXIT=0`、两份正式源码 baseline hash 均匹配、测试文件移除；`FORMAL_STILL_MODIFIED=True`。正式 `ai` 文件保持修改状态，没有部署到任何 listener。

当前 hash：

| 文件 | SHA-256 |
|---|---|
| `.\ai\mud_client.py` | `D07AA50694F1FE0D98AEB6AE547F86156DB4BE076A1F6861D348D0007144D23A` |
| `.\ai\mcp_server.py` | `94A304C76715C55B0AB47E0F1FE829E388CCDC32CB728267BE506E6EBC107F48` |
| `.\ai\tests\test_gateway_fail_closed_review.py` | `FC6CC2732A31F2D620C2C3F7CFE54CBF4EF49541081907C8B03FEBE4AC113935` |

## 未覆盖 / UNKNOWN

- 当前没有 3300/3310 listener，未证明真实登录、绑定、角色接管、断线重连、事件 overflow、真实 FluffOS schema 或 GB18030 socket 全链路。
- 未证明 LPC `can_*` 权威前置条件、动作 correlation、server-side postcondition、跨进程 durable ledger、崩溃恢复或 exactly-once。
- 未执行真实角色、支付、经济、战斗、任务、存档迁移；未把离线测试升级为全项目重写完成证据。

## Review Summary

| Severity | Count | Status |
|---|---:|---|
| CRITICAL | 0 | pass |
| HIGH/P1 | 3 | warn/block for overall delivery |
| MEDIUM/P2 | 3 | warn |
| LOW/P3 | 0 | pass |

Verdict: **WARNING — 3 个 P1 能力缺口必须在统一 gateway/LPC/协议重写中解决或经用户明确接受；本轮 Python 局部修复不能代表整体完成。**

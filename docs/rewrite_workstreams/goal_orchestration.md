# TANGMEN 目标编排状态机（离线可嵌入组件）

## 1. 边界和当前结论

`.\ai\goal_loop.py` 是一个不连接网络的、可注入的目标编排层。它负责把“观察—有限规划—提交一次动作—等待观察—后置条件核对—重规划/停止”串成可记录状态机；它**不是** LPC 规则引擎、MCP 传输层、存档系统，也不声称实现 exactly-once。真人和 AI 的权威规则仍必须由 FluffOS/LPC 或未来统一 authority adapter 执行。

当前组件已通过离线单元测试，但尚未接入 `ai/mcp_server.py`、真实服或任何角色存档。因此不能据此宣称自主游玩或全面重写完成。

## 2. 当前源码证据

| 证据 | 观察 | 对编排层的约束 |
|---|---|---|
| `.\ai\mcp_server.py:855-884` | `mud_execute()` 返回 `accepted`、文本、`state_delta`、事件；客户端/网关异常可能发生在发送后 | accepted 只进入 waiting，异常进入 unknown，不能自动重发 |
| `.\ai\mcp_server.py:887-954` | `mud_action()` 执行后取快照并调用 `verify_action()`，验证状态可为 completed/rejected/unknown | `PlannedAction.verify(before, after, response)` 对应动作专属后置条件 |
| `.\ai\mud_client.py:452-462,605-615` | v1 MCP 结果类型和 execute 路径保留旧协议 | adapter 可把旧 `accepted` 映射为 running，但组件不改变 MCP 契约 |
| `.\docs\rewrite_workstreams\actions_permissions.md:273-295` | accepted 不等于完成；超时、断线、事件缺口应为 unknown；非幂等动作不可盲目重放 | 每个动作必须有 operation key 和可观测后置条件 |
| `.\docs\rewrite_workstreams\architecture_evidence.md:337-366` | 统一状态为 rejected/accepted/executing/completed/failed/unknown，状态查询和对账优先 | 组件只推进可证明的状态，不伪造权威结果 |

上述是静态代码/文档证据，不是当前真实服的动态证明。

## 3. 最小 API

```python
from ai.goal_loop import GoalCoordinator, GoalSpec, PlannedAction

goal = GoalSpec(
    goal_id="reach-room-1",
    description="到达目标房间",
    is_complete=lambda obs: obs.get("room_path") == "/d/city/target",
    max_steps=32,
    max_replans=4,
    max_waits_per_action=3,
)

action = PlannedAction(
    action_id="move-north",
    command="go north",
    operation_key="reach-room-1:move-north:attempt-1",
    # True=观察到后置条件，False=权威确认失败，None=证据不足
    verify=lambda before, after, response: (
        True if after.get("room_path") == "/d/city/target" else None
    ),
    retryable=False,
)

runner = GoalCoordinator(goal, adapter, lambda _goal, _obs: [action])
result = runner.run()
```

`adapter` 仅需实现 `observe()`、`submit(command, operation_key=...)` 和
`wait(operation_key=..., timeout_steps=...)`。adapter 应把 MCP、原生客户端或
未来 authority service 的字段映射到同一接口；组件不直接打开 socket，不修改角色
字段，不读取/写入密码、令牌或存档。

`OperationLedger` 还必须提供原子 `claim(operation_key) -> bool`，在首次提交前
保留 `reserved`。缺少该方法、claim 失败或 claim 后无法读回保留项时，状态直接是
`unknown`，不会回退到有竞态的 `get -> submit -> put`。内置 `MemoryLedger` 使用进程内
锁，只能证明同一进程中的 claim 原子性；它不提供跨进程、崩溃恢复或 durable
exactly-once。

`GoalSpec.is_complete` 与 `PlannedAction.verify` 都应检查权威快照/事件/对象 ID，
而不是仅匹配本地化文本。验证器返回 `None` 表示信息不足；延迟动作在预算内等待，
超时或事件缺口保持 unknown。

## 4. 状态和恢复语义

### 4.1 一次执行

1. `observe()` 取当前快照并检查 `GoalSpec.is_complete`。
2. planner 返回有限 `PlannedAction` 列表。重复 operation key 被拒绝。
3. 若规划后 `revision` 变化，状态漂移触发 replan，动作尚未提交。
4. adapter `submit()` 返回 rejected/failed 时，只有动作显式 `retryable=True` 且 reason code 属于 `blocked/guard/precondition/resource/not_ready/busy/state_drift` 才重规划。
5. accepted/running 记录 ledger 为 submitted，等待新的观察；绝不因为 accepted 直接报告 completed。
6. completed 只有动作验证器返回布尔值 `True`（不是字符串 `"true"`、`"false"`、`1`、`0`）或 authority 明确提供布尔 `verified: true` 才接受；缺失、错误 schema 和任何其他 truthy 值都为 unknown。
7. 后置条件 True 后写入 completed ledger 并进入下一动作；False 是明确失败，不会自动复制命令。

### 4.2 unknown-stop 和 ledger

`OperationLedger` 是注入的持久化边界，接口为 `claim(key)`、`get(key)`、`put(entry)`。
默认 `MemoryLedger` 只适合单进程测试。submitted/running/reserved/unknown 的 key 再次出现时，
组件返回 `operation_already_sent`，不重复发送可能有副作用的动作。transport 超时、
断线、无效响应、事件 gap、等待超时和无法验证的 completed 都进入 unknown；后续应
由外部对账查询同一 key，而不是新建随机 key 重试。组件不宣称分布式 exactly-once；
实际 durable ledger、command_id 查询和 authority lease 仍是整体重写的集成项。

### 4.3 断线、事件缺口、真人接管

- adapter 的提交异常可显式带 `sent=False`（已证明未发出，状态为 `failed`）、
  `sent=True`（可能已发出，状态为 `unknown`）或不带标记（状态为
  `submit_exception_unknown`）。已包装的 `AdapterError`、未包装的 I/O/协议异常、
  ledger 读写/claim 异常都会写入有界、脱敏的审计 detail，不向调用者逃逸。
- 等待异常为 `wait_exception_unknown`；观察异常为 `observe_exception_unknown`。
- 快照带 `event_gap`、`events.gap`、`event_stream.complete=false` 或 `mud_events.gap` 时，待处理延迟动作停止为 `event_gap`。
- `adapter.wait()` 返回的 mapping 会立即按 event gap、动作 verifier、goal predicate 顺序检查；不会先丢弃再读取可能过期的 `observe()`。非 mapping 的非空等待结果是 `invalid_wait_observation`。
- `handoff()` 清除 AI 控制权；之后 `step()` 不提交任何动作。`completed/failed/cancelled/unknown` 是单调终止结果，不能被 handoff 或 `take_control()` 改活；只有非终止的 HANDOFF 状态才可显式 `take_control()`。需要对账时应查询同一 operation key 或创建新 goal，不复用已终止实例。
- 取消为 `cancelled`，是编排决定，不等于权威动作已回滚；仍需 authority 观察确认。

## 5. 规划器职责和不可越界项

规划器只选择动作和 operation key，不得直接写 room、技能、资源、任务或库存；它不
复制 LPC 的守卫、学习、战斗、经济规则。纯诊断/动态 action discovery 可在 adapter
中接入，但缺失字段应阻止或返回 unknown。对于守卫、资源不足、busy、前置条件不足，
规划器可根据新的观察给出不同动作；对于不确定副作用只能停止并请求对账。

持久化 ledger 记录至少应包含 operation key、状态、原始 authority 响应、reason/detail、
角色/控制器 epoch、before/after revision、事件序列和 postcondition evidence。当前
模块只保存最小字段；完整 envelope、schema 迁移、审计事件和 durable outbox 由账号/运维
工作面实现。

## 6. 已验证和未覆盖

### 已验证（离线）

`.\ai\tests\test_goal_loop.py` 覆盖：

- accepted 后观察到目标完成；
- authority 说 completed 但无后置证据 → unknown；
- 延迟效果等待且不重复提交；
- 等待超时、事件缺口、提交异常；
- 守卫拒绝后的显式 retryable 重规划；
- revision 状态漂移在提交前重规划；
- 已存在 in-flight ledger key 的重复保护；
- `MemoryLedger.claim()` 的进程内并发原子性；
- cancel、真人 handoff、显式 reacquire；
- 动作验证器确认非目标中间步骤；
- wait 返回完成快照、wait 返回 event gap、终止状态不可 revive；
- `verified` 错误类型、提交前失败、提交后异常和未包装异常的审计。

运行命令：

```text
py -m unittest ai.tests.test_goal_loop -v
Ran 21 tests ... OK
py -m unittest discover -s ai/tests -p 'test_*.py'
The current shared workspace's non-build modules pass 98 tests; the full
discovery result depends on the concurrent build worker's `build/build_lpc.py`
import regression and is recorded in the transaction verification file.
```

### 尚未覆盖

- 未把状态机接到现有 MCP tool、FluffOS AIGW 或真人 telnet；
- 未在隔离 FluffOS 上验证长时 call_out、战斗、交易、任务、奖励和重启恢复；
- 未实现 durable command ledger、event outbox、authority lease、持久化迁移或跨进程恢复；
- 未实现 authority correlation 查询（同一 command/operation key 的最终状态、事件序列和 revision 对账）；
- 未将 atomic claim 接到持久化数据库、MCP command status 或 LPC AIGW 的写权威；当前 `MemoryLedger` 只保护本进程；
- 未证明全量动态动作发现、所有地图/门禁/NPC/技能/任务/经济内容可达；
- 未运行真实服、未切换生产、未读取真实角色存档或秘密。

因此本文件是整体重写的一个可测试协调组件和证据边界，不是整体交付完成声明。

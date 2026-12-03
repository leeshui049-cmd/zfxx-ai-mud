# TANGMEN 动作结果契约（增量兼容层）

- 日期：2026-11-20
- 工作面：`.\ai\action_contract.py` 与离线结果语义测试
- 目的：在不把 Python 投影误当作 LPC 权威规则的前提下，给动作调用方一个可区分“前置拒绝、传输接受、仍在执行、完成、失败、不确定”的结果字段。
- 证据边界：本文件依据当前 Python 源码、离线 fixture 和旧 LPC 静态盘点；没有连接 3300/3310、登录角色、读取口令/token、写入存档或进行真实服切换。

## 1. 兼容策略

旧客户端已经消费 `status=completed|rejected|unknown`，因此没有改写旧字段。`verify()` 现在额外返回：

| 字段 | 语义 |
|---|---|
| `result_state` | 新状态机：`precondition_rejected`、`accepted`、`executing`、`completed`、`failed`、`uncertain` |
| `transport_accepted` | 仅表示 `force_me()`/网关返回接受；不证明世界状态已改变 |
| `postcondition_status` | 动作专属后置条件观察结果（含 `executed`、`executing`、`completed`、`unknown`） |
| `retry_policy` | `uncertain`/`executing` 时为 `reconcile_before_retry`，防止超时或延迟副作用下盲目重发 |

`diagnose()` 继续返回历史 `available`/`blocked_by`，并新增 `precondition_state`、`result_state`、`safe_to_execute`。`available=true` 仅表示没有已知硬阻塞；只要存在 `unknown` 前置项，`safe_to_execute=false`，调用方应先补充权威观察。

## 2. 状态转移规则

1. `diagnose()` 命中硬阻塞或未注册动作：`precondition_state=rejected`，`result_state=precondition_rejected`，不应发送命令。
2. `diagnose()` 无硬阻塞且所有所需字段存在：`result_state=accepted`；存在未暴露字段时为 `uncertain`，不把缺失字段当空列表、零值或“没有目标”。
3. `verify()` 只在存在服务器关联的权威后置条件时返回新 `result_state=completed|executing`。仅有 before/after 快照变化时，旧 `status` 为兼容保留的历史候选值，但 `postcondition_status=unknown`、`result_state=uncertain`，新调用方不得把它当完成。
4. 延迟动作已经进入 busy 但效果尚未结算时，只有权威关联证据才能报告 `executing`；否则仍为 `uncertain`，不能把 busy 起始当本动作结果。
5. 传输返回 false 或文本明确拒绝时，旧状态为 `rejected`，新状态为 `failed`。这表示本次结果已判定失败，不等同于可安全重试。
6. 传输返回 true 但没有唯一后置条件时，新状态为 `uncertain`；输出型动作（`say`、只读面板等）仅报告 `accepted`，不声称改变世界。

## 3. 缺失观察的处理

`_snapshot_state()` 现在保留字段存在性集合。`room.exits`、`inventory`、`skills`、`vitals.*`、`state.busy/fighting` 等未提供时，检查器产生 `severity=unknown` 的 blocker（例如 `inventory_unverified`），而不是把缺失值投影成空背包或 0。此处理只提高不确定性，不复制 LPC 规则。

移动仍会报告 `encumbrance_unverified`，因为旧源码的 `valid_leave()`、守卫、负重和特殊门禁可能在命令执行时改变世界；该字段未纳入当前快照，不能静态判定可达。

`identity.in_input` 与 `identity.in_edit` 是成对门禁字段；任一缺失或类型非法都会产生 `input_mode_unverified`。字符串 `"false"`、`"oops"`、`null`、非字符串出口和非映射背包项不会被投影为合法零值/空列表，而是进入 `unknown`。

## 4. 权威完成证据

`verify(..., authority=...)` 接受的最小证明形状为：

```json
{
  "verified": true,
  "source": "server",
  "request_id": "req-1",
  "action": "go",
  "args": "north",
  "postcondition": "completed"
}
```

`source` 必须是 `server`、`lpc` 或 `gateway_authority`；必须有 `request_id`、`action_id` 或 `operation_id` 之一，动作/参数（如提供）必须匹配，`postcondition` 只能是 `completed` 或 `executing`。没有该证明，任何 room、busy/fighting、资源、技能或物品变化都只能产生 `uncertain`，因为它可能来自旧动作、自然恢复、NPC/战斗心跳或并发修改。

## 5. 代码/测试证据

- 状态词汇与字段存在性：`ai/action_contract.py:36-45,167-241`
- 入口/移动前置与后置：`ai/action_contract.py:242-364`
- 读/说/问门禁与风险：`ai/action_contract.py:374-602`
- 延迟打坐/吐纳：`ai/action_contract.py:619-627`
- 权威关联与状态映射：`ai/action_contract.py:820-944`
- 诊断与验证输出：`ai/action_contract.py:945-1073`
- 新增离线测试：`ai/tests/test_action_result_semantics.py:41-222`
- 旧源码动作/门禁证据：`docs/rewrite_workstreams/actions_permissions.md:1-5,32-45`
- 网关当前 `accepted` 与事件/快照边界：`docs/rewrite_workstreams/gateway_contract_matrix.md:1-10`

## 6. 当前限制与接入要求

- 这是 AI/MCP 的投影契约，不是服务器权威完成证明；最终重写应让 LPC 规则层提供动作 ID、请求关联、幂等键、权威后置条件和持久事件。
- `mcp_server.Session.mud_action()` 的当前接入以 `safe_to_execute` 为默认执行门槛；诊断含未知前置时必须显式 `allow_uncertain` 才可继续，不能静默忽略 `unknown`。本工作面未修改该接入实现。
- v1 网关没有请求级 `request_id`/幂等键，超时后只能按 `retry_policy` 先对账；不得据此宣称 exactly-once。
- `sleep`、练习、任务、奖励、战斗等延迟/多阶段动作仍需要服务器事件和专属后置条件；本工作面没有伪造这些缺口，也没有宣称完整玩法覆盖。

## 7. 验证边界

本工作面已运行 Python 离线单元测试，覆盖硬前置拒绝、缺失字段不误判、传输接受但无后置条件、延迟执行中、完成、失败和输出动作。测试不证明 FluffOS 全量内容、真实服状态、存档迁移或所有动态脚本已经验证；这些项目保留在整体重写台账中。


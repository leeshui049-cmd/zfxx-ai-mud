# AI/MCP Gateway 近期改动独立代码复审（29）

日期：2026-11-20（Asia/Shanghai）  
范围：`.\ai\mud_client.py`、`.\ai\mcp_server.py`、`.\ai\tests\test_gateway_fail_closed_review.py` 当前文件；只读核对 `.\build\lpc\adm\daemons\aigatewayd.c`、`.\TANGMEN\cmds\std\halt.c`、`.\docs\ai-gateway-protocol.md` 与 `goal_loop.py`。不改上述源码/测试。本报告独立于 23 号复审，重点复核近期 fail-closed 变更的状态隔离、schema 与重连行为。

## 结论

当前 Python/MCP 测试和编译均通过，但代码复审发现一个由近期 event-schema fail-closed 分支暴露的 **P1** 状态隔离缺陷，以及三个 **P2** schema fail-open 缺陷。另有先前报告的三个跨进程/协议 P1 仍被当前源码确认，未因本轮 Python 测试而消除。没有可用 3300/3310 listener，本报告不把离线证据升级为真实 gateway/LPC 或自主游玩证明。

## Findings

### [P1] 旧连接代次的畸形 terminal event 绕过 generation guard，撤销新连接权威

**文件/行号**：`.\ai\mcp_server.py:428-449`；generation 检查在 `:452-453`，晚于畸形 `seq` 分支。

当前 `_ingest_event()` 对缺失/负数/非整数 `seq` 先进入 `:442-449`，把 `protocol_schema_error` 写入共享状态；若事件类型是 `logout`/`unbound`，还直接写 `_terminal_event`、清空 `self.char` 并清空 `self.gw.bound_char`。只有合法 `seq` 才在 `:452-453` 检查 `generation`。

**最小复现（不连服务）**：先令当前会话代次为 2、绑定 `new-char`，再以旧代次 1 注入缺失 `seq` 的 terminal event。实际输出：

```text
STALE_INVALID_TERMINAL {'char': None, 'gw_bound': None, 'terminal': {'type': 'logout', 'char': 'new-char', 'reason': 'stale'}, 'pending_gap': ['protocol_schema_error']}
```

`_ensure_gateway()` 在 `:571-573` 使用 `_connection_generation` 给每个 reader callback 绑定代次；旧 reader 在重连竞态中仍可能回调。由于 malformed branch 先改共享权威，旧网关的畸形 terminal/EOF 事件可以让新绑定突然变成 unbound，后续工具拒绝操作或要求重新绑定；这也违背了代码在合法 event 分支声明的“stale event 不撤销新 bind”意图。

**修复建议**：进入任何状态变更前先在同一锁内检查 `generation is not None and generation != self._connection_generation`；旧代次只记录隔离诊断，不可修改 `char/gw/_terminal_event`。增加“旧代次缺失/非法 seq terminal 不影响新代次绑定”的回归测试，并覆盖关闭旧 socket 与新 connect 的交错。

### [P2] `action_result` 的 text/command/state_delta 类型仍被静默接受/兜底

**文件/行号**：`.\ai\mcp_server.py:1093-1107`。

当前代码只严格解析 `accepted`；非字符串 `text` 被替换为空字符串，`command` 未验证，非 mapping 的 `state_delta` 直接原样返回（假值还被 `or {}` 替换）。协议文档 `.\docs\ai-gateway-protocol.md:113-118` 定义 `command/text/state_delta` 为结构化结果字段，畸形 reply 不应变成正常 action result。

**最小复现**：fake gateway 返回 `accepted=True`、`text={...}`、`command={...}`、`state_delta='bad-shape'`，实际输出：

```text
MALFORMED_ACTION_RESULT_COERCION {'text': '', 'command': {'bad': 'shape'}, 'state_delta': 'bad-shape', 'protocol_error': None}
```

这会让 `mud_execute()` 产生 `accepted=True` 且没有 schema error 的输出；下游若按 text/state_delta 做规划，会把一个畸形服务端响应当作可消费结果。`mud_action()` 的 `accepted` 检查不能修复 `mud_execute()` 直接调用者的类型错误，也不能恢复丢失的原始失败文本。

**修复建议**：对 `reply` 做完整 action-result schema gate：`command/text` 必须是字符串（可按兼容策略允许缺省 command 但要标 protocol warning），`state_delta` 必须是 mapping，`pending`/其他布尔字段必须是 literal bool；任一失败返回 `protocol_error=protocol_schema_error`、`verification.status=unknown/result_state=uncertain`，并禁止将畸形字段替换为成功空值。

### [P2] Gateway reader 对响应 envelope 缺少 `v/seq/ts/ok` 统一校验

**文件/行号**：`.\ai\mud_client.py:868-935`。

`_handle_line()` 仅保证 JSON 是 object，并按 `type`/`_expect` 将 response 放入 `_resp_q`；没有验证协议文档要求的 `v=1`、非负整数 `seq`、`ts`、literal bool `ok`。Session 侧的新校验只覆盖事件批次/推送事件，不能约束 hello/bind/snapshot/action_result/events 等 response。

**最小复现**：

```text
MISSING_RESPONSE_SEQ_ACCEPTED {'type': 'action_result', 'accepted': True, 'text': 'ok'}
INVALID_ENVELOPE_FIELDS_ACCEPTED {'seq': 1, 'type': 'action_result', 'accepted': True, 'text': 'ok', 'v': 'x', 'ok': 'yes'}
```

两条 malformed response 都在 `_resp_q` 中可被 `request()` 返回；不需要真实 listener 即可复现该 fail-open。缺少 seq 还会破坏事件/响应边界和日志关联，非法 v/ok 则可能让旧/错误 peer 被当成 v1 成功响应。

**修复建议**：在 reader 层按消息类型执行统一 envelope validator；字段缺失/类型非法进入显式 `protocol_schema_error` 并终止/隔离当前请求，不能只在 event path 检查 seq。若必须兼容旧 peer，采用显式协议协商，不要静默降级。

### [P2] `actions` 响应缺失 `data/complete` 时静默变成空动作列表

**文件/行号**：`.\ai\mcp_server.py:939-948`、`:997-1007`。

`raw_data = reply.get("data", [])` 和 `_parse_protocol_bool(reply.get("complete", False), ...)` 把缺少必需字段的 `{"type":"actions"}` 当成 `{complete:false,data:[]}`，不设置 `protocol_error`。当前新增 gate 只能发现字段存在但类型错误，不能发现字段缺失。

**最小复现**：

```text
MISSING_ACTION_FIELDS {'complete': False, 'data': []}
```

空列表会被调用方理解为“当前没有可用动作”，而不是服务端 schema 失配；对于动态动作发现，这会导致计划停滞或错误重规划，不会触发 reconcile。

**修复建议**：区分缺失和合法空数组；`data`、`complete` 缺失/类型错误时返回 `protocol_error=protocol_schema_error`，`complete` 不得用 `False` 代替未知。

## 既有三个 P1 架构缺口（本次独立复核确认，非上述 Python patch 新引入）

### G-01：busy gate 仍阻断旧 LPC `halt`

当前 `.\build\lpc\adm\daemons\aigatewayd.c:915-924` 在任何 `is_busy()` 时统一返回 `accepted=0`；旧 `.\TANGMEN\cmds\std\halt.c:7-10` 只有实际收到 `halt` 才能调用 `interrupt_me(me)`。因此函数型 busy 的中断能力仍不可达。动态函数型 busy 未在 listener 运行验证。

### G-02：v1 wire/协调器仍没有跨进程 correlation、幂等、durable ledger、状态查询或远端 cancel

`.\ai\mud_client.py:477-480` 明确记录 v1 无 request id；`.\ai\goal_loop.py:169-188` 的 `MemoryLedger` 只在进程内且非 crash-safe，`:341-352` 清理 pending 不发送服务端 cancel。`.\docs\ai-gateway-protocol.md:42-67,109-123` 也没有这些字段。超时/崩溃后不能证明重试不会重复副作用。

### G-03：gateway `dropped` 仍不能按请求 cursor 确定缺口

`.\build\lpc\adm\daemons\aigatewayd.c:529-547` 按绑定期累计 drops，`:817-852` 的 events reply 没有 `oldest_retained/first_missing/dropped_before_since`。`.\ai\mcp_server.py:1366-1390` 只能把非零累计值转成 `gateway_truncation`，无法判断某次 since 是否真正位于缺口前。隔离服务未运行 overflow 验证，当前结论为静态确认。

## 验证命令与原始输出

### 当前 AI 测试

```text
command=py -3 -m unittest discover -s .\ai\tests -p test_*.py -q
literal_output=
----------------------------------------------------------------------
diff           one.c
summary diff=1
same           one.c
summary same=1
missing        one.c
summary missing=1
Ran 134 tests in 0.155s

OK
exit_status=0
```

### MCP protocol

```text
command=py -3 .\ai\tests\test_mcp_protocol.py
literal_output=
PASS initialize - protocolVersion/capabilities/serverInfo
PASS tools/list - 14 tools incl. mud_birth
PASS tools/call mud_rules_search ��ʦ - first=family.apprentice score=10
PASS clean_game_text - '���\n ����\n\nβ'
RESULT: PASS
exit_status=0
```

### Python compile

```text
command=py -3 -m py_compile .\ai\mud_client.py .\ai\mcp_server.py .\ai\tests\test_gateway_fail_closed_review.py
literal_output=(empty)
exit_status=0
```

### Independent static probes

```text
command=inline py -3 probe (Session._ingest_event stale malformed terminal; Session.mud_execute malformed action_result; GatewayClient._handle_line malformed envelope; Session.mud_actions missing fields)
literal_output=
STALE_INVALID_TERMINAL {'char': None, 'gw_bound': None, 'terminal': {'type': 'logout', 'char': 'new-char', 'reason': 'stale'}, 'pending_gap': ['protocol_schema_error']}
MALFORMED_ACTION_RESULT_COERCION {'text': '', 'command': {'bad': 'shape'}, 'state_delta': 'bad-shape', 'protocol_error': None}
MISSING_RESPONSE_SEQ_ACCEPTED {'type': 'action_result', 'accepted': True, 'text': 'ok'}
INVALID_ENVELOPE_FIELDS_ACCEPTED {'seq': 1, 'type': 'action_result', 'accepted': True, 'text': 'ok', 'v': 'x', 'ok': 'yes'}
MISSING_ACTION_FIELDS {'complete': False, 'data': []}
exit_status=0
```

### 当前运行边界

现场检查没有 TANGMEN/FluffOS 进程，3300/3310/23300/23310 无 listener。未验证真实 login/bind/takeover、断线 reader race、事件 overflow、GB18030 socket 全链路、LPC authority postcondition、跨进程 durable ledger、崩溃恢复、exactly-once、战斗/任务/经济/存档迁移或真人/AI共同规则。离线 134 tests 仅证明 Python fixture 行为。

## Review Summary

| Severity | Count | Status |
|---|---:|---|
| CRITICAL | 0 | pass |
| HIGH/P1 | 1 new + 3 inherited | block overall delivery |
| MEDIUM/P2 | 3 new | warn |
| LOW/P3 | 0 | pass |

**Verdict: WARNING / BLOCK FOR OVERALL DELIVERY** — 新 Python fail-closed patch 不应按当前 findings 直接视为收口；先修 generation 隔离与 schema gates，并在统一 LPC/gateway 契约中解决 G-01/G-02/G-03。此报告不宣称 AI 端到端自主游玩或 TANGMEN 整体重写完成。

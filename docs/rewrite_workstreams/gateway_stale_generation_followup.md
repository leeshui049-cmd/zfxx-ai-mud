# Gateway stale-generation terminal event 修复

- 日期：2026-11-20（Asia/Shanghai）
- changed_branch: `gateway_stale_generation_terminal_fail_closed`
- changed_field: `Session._ingest_event.generation_guard_before_malformed_terminal_mutation`
- 正式源：`./ai/mcp_server.py`
- 正式测试：`./ai/tests/test_gateway_fail_closed_review.py`
- 当前源 SHA-256：`CB8A8ED69295396AF131B2F766B6F6DEB817CF9013BCFF2B7E80EAF292396533`
- 当前测试 SHA-256：`7232B88B90D89C4AB5AD80275D5B7AF5D76CBA60D3E92AFE27458FA1526DF58E`

## 发现

独立复审 `docs/parallel_agents/29_gateway_python_independent_review.md` 重现了旧 reader 的跨代污染：`Session._ingest_event()` 对缺失/非法 `seq` 的 `logout`/`unbound` 事件先清除 `self.char` 与 `gw.bound_char`，随后才在有序事件路径检查 `generation`。旧 generation 的畸形 terminal event 因此能够撤销 reconnect 后的新绑定。

## 修复

在两个早退分支中把 generation 检查放到与状态变更相同的 `_event_lock` 临界区内：

1. 非 dict 事件：旧 generation 只丢弃，不增加新 session 的 `protocol_schema_error` 缺口。
2. 缺失/非法 `seq`：旧 generation 只丢弃，不写 `_terminal_event`，不清除 `self.char` 或 `gw.bound_char`。
3. 当前 generation 的缺失/非法 `seq` terminal event 仍 fail-closed：记录 `protocol_schema_error`，写入 terminal 状态并清除当前绑定。
4. 有效序列事件原有 generation guard 保持不变；架构级 request/action correlation、幂等账本、远端 cancel 和按 cursor 的 durable event gap 仍未实现。

## 回归证据

### 基线

命令：

```text
py -3 -B ./tmp/gateway_stale_generation_fix_20261120/stale_generation_fixture.py ./tmp/gateway_stale_generation_fix_20261120/baseline_mcp_server.py
```

输入：旧 generation=1 的 malformed `logout` 作用于 generation=2 的 `new-char`，以及当前 generation=2 的 malformed `logout`。

字面输出：

```text
{"current": {"bound_char": null, "char": null, "gaps": ["protocol_schema_error"], "terminal_type": "logout"}, "stale": {"bound_char": null, "char": null, "gaps": ["protocol_schema_error"], "terminal": {"char": "new-char", "type": "logout"}}}
BASELINE_FIXTURE_EXIT=0
```

基线专用测试（9 项）：

```text
py -3 -B -m unittest test_gateway_fail_closed_review.py   # cwd=./tmp/gateway_stale_generation_fix_20261120/baseline_run2
Ran 9 tests ... OK
BASELINE_TEST_EXIT=0
```

### 修改后

命令：

```text
py -3 -B ./tmp/gateway_stale_generation_fix_20261120/stale_generation_fixture.py ./ai/mcp_server.py
```

字面输出：

```text
{"current": {"bound_char": null, "char": null, "gaps": ["protocol_schema_error"], "terminal_type": "logout"}, "stale": {"bound_char": "new-char", "char": "new-char", "gaps": [], "terminal": null}}
MODIFIED_FIXTURE_EXIT=0
```

针对性测试（11 项）：

```text
py -3 -B -m unittest ./ai/tests/test_gateway_fail_closed_review.py
Ran 11 tests ... OK
MODIFIED_TEST_EXIT=0
```

完整 AI 测试：

```text
py -3 -B -m unittest discover -s ./ai/tests -p test*.py
Ran 136 tests ... OK
AI_FULL_TEST_EXIT=0
```

MCP 协议 smoke：

```text
py -3 -B ./ai/tests/test_mcp_protocol.py
PASS initialize - protocolVersion/capabilities/serverInfo
PASS tools/list - 14 tools incl. mud_birth
PASS tools/call mud_rules_search 拜师 - first=family.apprentice score=10
PASS clean_game_text - '���\n ����\n\nβ'
RESULT: PASS
MCP_PROTOCOL_EXIT=0
```

编译：

```text
py -3 -m py_compile ./ai/mcp_server.py ./ai/tests/test_gateway_fail_closed_review.py
PY_COMPILE_EXIT=0
```

## 工件与回滚

- `MODIFIED_FILE`: `./tmp/gateway_stale_generation_fix_20261120/MODIFIED_FILE`
- `MODIFIED_TEST_FILE`: `./tmp/gateway_stale_generation_fix_20261120/MODIFIED_TEST_FILE`
- `DIFF_FILE`: `./tmp/gateway_stale_generation_fix_20261120/DIFF_FILE.diff`
- `VERIFICATION.txt`: `./tmp/gateway_stale_generation_fix_20261120/VERIFICATION.txt`
- `ROLLBACK.sh`: `./tmp/gateway_stale_generation_fix_20261120/ROLLBACK.sh`（mode 755）

基线 hash：

```text
mcp_server.py baseline=94A304C76715C55B0AB47E0F1FE829E388CCDC32CB728267BE506E6EBC107F48
test_gateway_fail_closed_review.py baseline=FC6CC2732A31F2D620C2C3F7CFE54CBF4EF49541081907C8B03FEBE4AC113935
```

修改后 hash：

```text
mcp_server.py modified=CB8A8ED69295396AF131B2F766B6F6DEB817CF9013BCFF2B7E80EAF292396533
test_gateway_fail_closed_review.py modified=7232B88B90D89C4AB5AD80275D5B7AF5D76CBA60D3E92AFE27458FA1526DF58E
```

回滚在独立副本完成：`ROLLBACK_TEST=PASS`、目标恢复为上述两个基线 hash、正式源和正式测试继续保持 modified，exit status 0。

## 未覆盖/UNKNOWN

- 未启动真实 FluffOS/TANGMEN listener；真实 gateway 断线/重连线程时序、LPC 端 generation 标记与 event replay 仍 UNKNOWN。
- 本修复仅覆盖 stale reader 在 Session Python 层的 generation guard；v1 wire 仍缺 request/action correlation、跨进程 durable ledger、幂等 key、状态查询和远程 cancel。
- 既有 P2：`action_result` 字段 schema、reader response envelope 统一校验、缺失 `actions.data/complete` 的 schema error 仍保留在独立复审报告，不在本窄修复中扩大。
- 无真实账号、令牌、支付或正式角色操作；不构成 AI 自主游玩闭环或 TANGMEN 全面重写完成证明。

## 2026-11-20 follow-up：旧 mud_bind 不得转用 replacement generation

- changed_branch：`gateway_stale_call_replacement_fail_closed`
- changed_field：`Session._ensure_gateway.stale_generation_or_gateway_identity_replacement`
- 正式源：`.\ai\mcp_server.py`（SHA-256 `A0A5C62955C3C77782864B6F54A2E18DF12BA9692C1F29B12C22091EB9181FD5`）
- 正式测试：`.\ai\tests\test_reconnect_followup_regressions.py`（SHA-256 `251B73DAA7B64A1BF1B5048675206F520D78804A7B41C08132FD112842793686`）

复审确认，`_ensure_gateway()` 只有 `mud_connect()` 和 `mud_bind()` 两类调用点。新请求进入时若已经看到 live gateway，入口快速返回不变；旧请求若在捕获旧网关/旧代次后等待 `close()`，期间 session 代次或网关对象改变，则现在 fail closed，返回 `gateway_generation_changed`，不会借用 replacement 发送旧角色绑定。

新增 `test_old_bind_does_not_reuse_replacement_after_blocked_gateway_close`：旧调用在旧 gateway close 阻塞；新代安装并成功绑定 `role-new`；释放旧 close 后断言旧调用失败，replacement 只收到 `role-new`，Session 和 gateway 均保持 `role-new`。基线测试按预期失败（旧调用未抛 ToolError），修改后测试通过；新回归重复 50 次全部通过。

验证记录（详见 `.\tmp\mcp_stale_bind_generation_guard_20261120\VERIFICATION.txt`）：
- 基线专用回归：失败，`AssertionError: None is not an instance of ToolError`，退出码 1（证明原行为）。
- 修改后专用回归：`Ran 1 test ... OK`，退出码 0。
- gateway fail-closed：32 tests OK；reconnect follow-up：5 tests OK；全 AI：179 tests OK；`py_compile` 退出码 0。
- 回滚脚本在一次性副本上恢复到 baseline SHA-256 `2E06FD491E33E268ECF38F77CC9D2347F0830AABCDABC92FEA18C8532B87F7F6`；正式文件仍为 modified hash。

验证边界：现场发现 `tangmen.exe` 正在监听 3310；未重启运行中的服务。真实 FluffOS/MCP 客户端重连与运行时加载版本仍未验证。

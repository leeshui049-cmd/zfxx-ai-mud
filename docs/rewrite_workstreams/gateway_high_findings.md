# 网关 HIGH findings 修复记录

日期：2026-11-20（Asia/Shanghai）  
范围：`.\ai` 离线 Python/MCP 适配层；本记录不代表 LPC 权威、live listener 或全游戏重写完成。

## 结论

独立复审报告 `.\docs\parallel_agents\09_gateway_fail_closed_review.md` 指出的四项 HIGH 结果误报/fail-open 分支已在本地适配层修复，并以离线回归测试覆盖。正式源码保持修改，另一个副本已实测回滚并恢复原 hash。

## 修改的四个正式路径

1. `.\ai\action_contract.py`
2. `.\ai\goal_loop.py`
3. `.\ai\tests\test_action_result_semantics.py`
4. `.\ai\tests\test_goal_loop.py`

未编辑 `mcp_server.py`、`mud_client.py`、客户端或旧 LPC。

## 逐项修复

### F-01：旧 LPC 前置缺失时误报 safe

旧源码证据已逐项核对：

- `.\TANGMEN\cmds\std\sleep.c`：family/sleep_room、no_sleep_room、busy/fighting、hotel rent_paid、qi/jing、condition 阈值及延迟 wakeup。
- `.\TANGMEN\cmds\std\kill.c`：目标 character/corpse、主人/自杀/队友、PK 年龄与经验、no_fight、wizard、qi、`accept_kill()`。
- `.\TANGMEN\cmds\std\eat.c`、`drink.c`：来源容器、数量/remaining、guard、effect/can_drink、战斗、容量等。
- `.\TANGMEN\cmds\skill\practice.c`：pigging/time、no_learn/no_fight、mapped/base 技能、`valid_learn`、`can_learn`、`can_improve_skill`。
- `.\TANGMEN\cmds\std\ask.c`：no_say、ban_say、目标类型/living、jing、can_speak/accept_ask 等。

当前 snapshot/room 没有同一请求关联的 LPC `can_*` 权威结果，因此 `diagnose()` 对这些动作保留历史 `available`/`blocked_by` 字段语义，同时追加明确的 `unknown` blocker，使 `precondition_state=result_state=uncertain`、`safe_to_execute=false`。不会把对象存在或资源数值拼成完整权限证明。

新增字段示例：`lpc_sleep_preconditions_unverified`、`lpc_kill_preconditions_unverified`、`lpc_eat_preconditions_unverified`、`lpc_drink_preconditions_unverified`、`lpc_practice_preconditions_unverified`、`lpc_ask_preconditions_unverified`。

### F-02：pending operation 被目标谓词越过

`GoalCoordinator.step()` 在有 pending action 时先进入 `_wait_pending()`。只有 action-specific verifier 返回 literal `True`，或未来接入同一 operation 的 authority reconciliation，才会写 ledger `completed`。如果目标 predicate 先变为真但操作仍未验证，默认结果是：

```text
status=unknown
reason_code=goal_reached_but_operation_unverified
ledger.status=submitted
```

为兼容确实允许外部 actor 完成目标的调用方，`GoalSpec.allow_external_completion` 必须是显式 literal-bool opt-in；它只结束 goal（`goal_postcondition_external`），不写 operation `completed`，不制造 exactly-once 或因果证明。

### F-03：event_gap 绕过 verifier

`_wait_pending()` 与 `_submit()` 的 completed-response 分支均先检查 `_event_gap()`，再调用普通 verifier。`event_gap=true` 时，即使 verifier 返回 `True`，仍停止在 `unknown/event_gap`，ledger 不会被写成 `completed`。wait 返回的 candidate observation 继续保留同一顺序完整性门。

### F-04：accepted=false 被 authority 升级

`verify()` 现在严格要求 `accepted` 为 literal JSON boolean，并在 completion 分支前处理传输结果。`accepted=false` 与任何后置 authority 同时出现时固定返回：

```text
status=rejected
result_state=failed
postcondition_status=rejected
transport_accepted=false
authority_verified=false
```

authority 对象仍可保留为审计上下文，但不会升级 status、result_state 或 `authority_verified`。

## 测试与结果

在修改前：

```text
py -m unittest discover -s ai/tests -p 'test_*.py' -v
```

literal result：`Ran 117 tests ... OK`，exit `0`。

修改后：

```text
py -m unittest discover -s ai/tests -p 'test_*.py' -v
py -m py_compile ai/action_contract.py ai/goal_loop.py ai/tests/test_action_result_semantics.py ai/tests/test_goal_loop.py
```

literal result：`Ran 125 tests ... OK`，两条 exit `0`。新增回归覆盖 F-01、F-02、F-03、F-04、非 boolean ack，以及显式外部完成策略。完整命令、输入、literal 输出、exit status、finding probe、baseline/modified compile 和 rollback-copy 记录见：

`.\tmp\gateway_high_findings_transaction_20261120\VERIFICATION.txt`

## 事务工件与 hash

- `.\tmp\gateway_high_findings_transaction_20261120\MODIFIED_FILE`
- `.\tmp\gateway_high_findings_transaction_20261120\DIFF_FILE`
- `.\tmp\gateway_high_findings_transaction_20261120\VERIFICATION.txt`
- `.\tmp\gateway_high_findings_transaction_20261120\ROLLBACK.sh`

原始 hash：

- `action_contract.py` `84172C0B2D74A52F2DF1E614802DBC1F9B72EC5A28D650F26D75595F7A086267`
- `goal_loop.py` `0F68BE7F87315777C0E6FB7499E870F1E5A7206A78251C1CEC12A2973BB88C11`
- `test_action_result_semantics.py` `18C622850C80FD5DDDA42988DF62B57950D9F11E94D2EEAD0479EC5E90852165`
- `test_goal_loop.py` `B3CDC719E9423329F1328102B5C4C9A2F46DD9F9894C8472A14D503956A6A1AE`

修改后 hash：

- `action_contract.py` `8D412BE45C1CA050310B6DB8A0A4DB87145802FE12765938383E874E51C44A87`
- `goal_loop.py` `04908106C8A3328E0D91A1909D9EE83A66760111273488589F897DAF8C2B6374`
- `test_action_result_semantics.py` `0B26973B8594CD40C99D2C7C5A4C492016E16ECED663B9D7FCDDC74089715C90`
- `test_goal_loop.py` `FBB1D2CA12BF76B9433A7EAF6382371D4A887C8EEA4AF726820981B8BF147DD7`

`ROLLBACK.sh` 已在 `.\tmp\gateway_high_findings_transaction_20261120\rollback_copy_final` 上恢复四个原始 hash；正式四个路径仍保持修改。

## 未覆盖与 cross-system dependencies

- 没有真实凭据、正式 listener 或角色存档；没有连接服务、发送角色命令、触碰经济。
- 离线测试证明的是适配层状态机和返回字段，不证明 live LPC authority、真实权限/房间结果、完整事件流、durable cross-process exactly-once、客户端兼容实机或全量内容兼容。
- F-01 的未知状态要等 LPC/aistated 提供 action-correlated `can_*`/authority precondition 后才能收敛；在此之前保持 `UNKNOWN/safe_to_execute=false`。
- 主代理将另行进行代码复审；本记录不声称整体项目完成。



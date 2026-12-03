# `go.c` 移动后置条件独立代码复审

- 日期：2026-11-20（Asia/Shanghai）
- 复审范围：`.\TANGMEN\cmds\std\go.c` 当前正式文件、其 baseline/modified/diff/verification fixture，以及直接调用的 `.\TANGMEN\feature\move.c` 语义
- 复审限制：不修改源码、fixture 或其他代理产物；`.` 不是 Git 仓库，因此 `git diff --staged`/`git diff` 不能提供提交差异；本报告以逐字节 baseline/diff 和当前文件为准
- 当前正式 `go.c` SHA-256：`4D7E4DC55AD2E0AFFE18F1908D88B6AAA020E7F5957B10148B34D3921533130D`

## 结论

发现 1 个由“移动结果修复”仍未收口的 **P1** 行为问题，另有 1 个 **P2** 的既有 `valid_leave()` 合同缺口。已有 fixture 全部通过，但它是源码模式匹配/三格模型，不是 FluffOS 执行验证；因此不能把绿灯解释为真实守卫、门禁、特殊房间或动态事件闭环。

## Findings

### [P1] 移动成功前就广播离开和到达，失败时仍制造两侧假事件

**文件/行号**：`.\TANGMEN\cmds\std\go.c:263-266`、`:275-278`、`:280-287`

**证据**：

```text
263 if (! wizardp(me) || ! my_env["invisible"])
265     message("vision", mout, environment(me), ({me}));
275 if (objectp(obj) && ! my_env["invisible"])
277     message("vision", min, dest, ({ me }));
280 move_result = me->move(dest);
283 if (! move_result || environment(me) != obj)
285     notify_fail("移动未完成：目标位置未改变。\\n");
```

`mout` 是“离开当前房间”的广播，`min` 是“来到目标房间”的广播；两条广播都发生在 `me->move(dest)` 之前。当前修复明确承认 `move_result=0` 或环境未改变是失败，但失败分支只阻止了玩家自己的到达 `tell_object()`（`:288-291`），没有撤销已经发出的两侧 `vision` 消息。

`.\TANGMEN\feature\move.c:190` 才实际执行 `move_object(ob)`，`:222-223` 才记录 AI gateway 的 `record_move()`；因此在 `move()` 失败/未改变环境时，房间观察者会先收到离开和到达，AI room event 又不会有对应真实移动记录，观察链出现矛盾。该问题也会在目标对象在调用前被销毁、目标解析失败或其他 `move()` 失败原因时触发；无需假设某一个具体守卫实现。

**影响**：真人房间消息、AI 观察和后续基于 room event 的规划可把未完成动作误判为完成/已到达；与本补丁宣称的“权威后置条件”不一致。

**建议修复**：先执行 `me->move(dest)` 并检查 `objectp(me) && move_result && environment(me) == obj`，只有通过后置条件后才向目标房间发送 `min`；离开消息也应延后到同一成功分支，或由 `feature/move.c` 在实际 `move_object()` 后统一产生。若必须保留尝试提示，应使用明确的“尝试离开/未完成”文本，不冒充真实离开/到达。修复后应增加失败路径消息断言，并在隔离 FluffOS 中验证 room event 顺序。

### [P2] `valid_leave()` 的特殊/旁路移动仍以 `return 1` 冒充普通成功

**文件/行号**：`.\TANGMEN\cmds\std\go.c:182-188`

```text
result = env->valid_leave(me, arg);
if (! objectp(me))
    return 1;
if (! result) return 0;
if (result < 0 || environment(me) != env)
    return 1;
```

许多房间脚本在 `valid_leave()` 内自行扣血、传送或阻挡后返回 `-1`。例如：

- `.\TANGMEN\d\huanghe\shamo.c:27-44` 在步数达阈值时自行 `me->move(...)` 后返回 `-1`；
- `.\TANGMEN\d\mingjiao\gebitan3.c:23-27` 直接随机 `me->move(dest)` 后返回 `-1`；
- `.\TANGMEN\d\xueshan\hubian1.c:19-22` 受阻时返回 `-1`，并不进入普通 `me->move(dest)`。

当前 `go.c` 对这些路径直接返回 `1`，没有检查目标出口对象，也没有区分“已被脚本传送到其他地点”“脚本阻挡但仍在原地”“动作已处理但目标未完成”。这不是本次三行后置条件改动引入的回归，但它使普通入口仍不能提供统一的拒绝/执行中/完成/失败结果；AI 或命令调用者若把 `1` 当目标完成，仍会误判。

**建议**：为 `valid_leave()` 返回值建立明确契约：脚本旁路传送需返回实际目标并由统一 verifier 检查，阻挡需返回拒绝；至少在 `result < 0 || environment(me) != env` 分支返回可解释的旁路结果/不确定状态，而不是普通成功 `1`。在没有完整跨文件契约前，此项保持为整体重写的未覆盖项，不应标记为已解决。

## 验证与证据质量

### 已复跑的 baseline/modified/formal fixture

命令：

```text
py -3 -B .\tmp\movement_outcome_20261120\test_movement_outcome.py .\tmp\movement_outcome_20261120\baseline\go.c baseline
py -3 -B .\tmp\movement_outcome_20261120\test_movement_outcome.py .\tmp\movement_outcome_20261120\modified\go.c modified
py -3 -B .\tmp\movement_outcome_20261120\test_movement_outcome.py .\TANGMEN\cmds\std\go.c modified
```

原始输出：

```text
BASELINE_MOVEMENT=unchecked_move:True,postcondition_guard:False,success_text_after_call:True,simulated_cases:accepted_with_success_text/accepted_with_success_text/accepted_with_success_text
GB18030=PASS,CRLF=359,SHA256=b6af0e46057225ec7a1a45d32a771a2c4bee4301478c9d876fed2654d42cb7c4
MODIFIED_MOVEMENT=matrix_match:3/3,success_requires_move_and_environment:True,simulated_cases:completed/failed_without_success/failed_without_success
GB18030=PASS,CRLF=367,SHA256=4d7e4dc55ad2e0affe18f1908d88b6aaa020e7f5957b10148b34d3921533130d
MODIFIED_MOVEMENT=matrix_match:3/3,success_requires_move_and_environment:True,simulated_cases:completed/failed_without_success/failed_without_success
GB18030=PASS,CRLF=367,SHA256=4d7e4dc55ad2e0affe18f1908d88b6aaa020e7f5957b10148b34d3921533130d
fixture_exit baseline=0 modified=0 formal=0
```

### 消息顺序复核

命令对当前正式源按 GB18030 解码并比较关键位置：

```text
MESSAGE_ORDER=destination_message_pos:6699,move_call_pos:6747,message_before_move:True,exit_status=0
```

该检查直接确认 P1 的静态顺序，而不是凭旧报告推断。

### Fixture 的实际覆盖边界

`.\tmp\movement_outcome_20261120\test_movement_outcome.py:14-21` 只根据源码中是否出现两个字符串来建模三种输入；`:43-52` 只断言文本位置和模型输出。它没有编译 LPC、启动 FluffOS、调用 `valid_leave()`/`feature/move.c`、观察 `environment(me)`，也没有验证 room `vision` 消息。因此测试结果应记作**静态/合成证据**，不能作为运行时证明。

### 运行环境

本轮现场检查：

```text
TANGMEN/FluffOS process=none
listeners 3300,3310,23300,23310=none
```

守卫、门、容量、特殊 `valid_leave()`、事件序列、断线恢复和真实客户端/MCP 行为均未动态验证，状态为 UNKNOWN。

## 未发现的问题

- `.\TANGMEN\feature\move.c:190` 的 `move_object(ob)` 与 `go.c` 成功分支的 `environment(me) == obj` 组合，在普通目标房间路径上是合理的同一对象身份核对；本次没有证据证明该检查本身错误。
- `objectp(me)` 检查位于 `me->move(dest)` 后（`:281-282`），能避免在移动副作用销毁角色后继续访问角色；未发现可确认的空对象解引用回归。
- 当前文件仍保持 GB18030、无 BOM、CRLF；baseline/modified hash 与事务记录一致。

## 审查摘要

| 严重度 | 数量 | 状态 |
|---|---:|---|
| P0 | 0 | pass |
| P1 | 1 | warn |
| P2 | 1 | warn |
| P3 | 0 | pass |

**Verdict: WARNING** — P1 的房间广播顺序应在宣称移动后置条件修复前收口；P2 的 `valid_leave()` 旁路结果及真实 FluffOS 验证仍未闭环。该复审不支持宣称全量移动系统或 TANGMEN 整体重写完成。

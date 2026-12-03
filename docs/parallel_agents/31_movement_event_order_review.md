# `go.c` 房间事件顺序补丁独立复审（2026-11-20）

## 复审范围与当前状态

- 复审对象：`.\TANGMEN\cmds\std\go.c` 当前正式文件、`feature/move.c` 直接调用链，以及 `tmp\movement_room_event_order_fix_20261120` 的 baseline/modified/diff/fixture/verification。
- 本复审只读，没有修改源码、fixture 或既有报告。`.` 不是 Git 根，故使用逐字节 hash、diff 和现场源码，而不是 git diff。
- 当前正式 `go.c` SHA-256：`D3460B3A48476412DB506C30513214C1670F1CBE27098EE16FB88B3CEDA91AE6`。
- 本轮现场没有 TANGMEN/FluffOS 进程，3300、3310、23300、23310 无监听；守卫、门禁、`valid_leave()`、真实事件流和客户端行为仍不是运行时证据。

## 审查结论

最新补丁已收口先前发现的 P1“失败移动仍广播离开/到达”的静态控制流问题。在本次检查范围内没有新的 P0/P1 代码缺陷。仍存在一个跨文件、未被该补丁处理的 P2：`valid_leave()` 的旁路/负返回值继续被普通命令成功码 `1` 表示，不能区分传送、阻挡和普通完成。该 P2 是旧契约缺口，不应标成已解决。

**Verdict: WARNING** —— `go.c` 的普通移动广播后置条件已通过静态/合成检查；`valid_leave()` 旁路契约及真实 FluffOS 动态验证仍未闭环。

## Findings

### [P2][未由本补丁解决] `valid_leave()` 旁路结果仍冒充普通成功

**文件与行号**

- `.\TANGMEN\cmds\std\go.c:182-188`
- `.\TANGMEN\d\huanghe\shamo.c:47-52`、`:57-60`
- `.\TANGMEN\d\mingjiao\gebitan3.c:32-35`
- `.\TANGMEN\d\xueshan\hubian1.c:24-29`

**调用链与失败场景**

`go.c` 先调用 `result = env->valid_leave(me, arg)`。随后只有 `!result` 才拒绝；当脚本返回负值，或脚本已经改变 `environment(me)`，代码在 `go.c:187-188` 直接 `return 1`，没有验证目标出口 `obj`，也没有产生统一的“旁路传送/已拒绝/不确定”结果。

源码中存在具体触发方式：

- `shamo.c:47-52` / `:57-60` 在步数达到阈值时自行 `me->move(...)` 后返回 `-1`；
- `gebitan3.c:32-35` 随机选择目标、调用 `me->move(dest)` 后返回 `-1`；
- `hubian1.c:24-29` 在随机阻挡时输出提示并返回 `-1`，角色仍在原房间。

因此同一命令返回值 `1` 可能对应“已被脚本传送到其他房间”“仍在原地被阻挡”或其他副作用。`feature/move.c` 会在实际 `move_object()` 后记录 AI `room` 事件（`:190`、`:222-223`），但 `go.c` 在旁路分支提前返回，不会为这些路径统一发送普通 vision 事件；真人命令结果、AI 事件和房间状态仍可能不一致。

**影响**

调用者若把 `1` 当作目标出口已完成，会错误结束规划、重复动作或遗漏恢复；这与整体重写要求的“accepted 不等于 completed、完成必须有权威后置条件”不一致。

**建议**

在跨文件契约中为 `valid_leave()` 定义显式结果（拒绝、旁路已完成且带实际目标、不确定），并在 `go.c` 对最终 `environment(me)`、目标对象和动作关联做统一后置条件验证。不要通过简单把所有负值改为 `0` 来破坏已有沙漠/明教/雪山脚本语义；应先建立脚本返回值与实际目标的映射，再同步 AI/MCP 观察契约。该项需要整体动作/内容接口设计，当前保持未解决。

## 已验证的普通移动控制流

当前 `go.c` 关键顺序为：

```text
271  move_result = me->move(dest);
272  if (! objectp(me)) return 1;
274  if (! move_result || environment(me) != obj) { notify_fail(...); return 0; }
280  if (! wizardp(me) || ! my_env["invisible"])
283      message("vision", mout, env, ({me}) );
285  if (objectp(obj) && ! my_env["invisible"])
287      message("vision", min, obj, ({ me }));
```

两条房间 `vision` 消息均位于 `move()` 调用和 `move_result && environment(me) == obj` 后置条件之后；失败或目标环境未改变会在 `:274-278` 返回，不进入广播分支。旧的 `message("vision", mout, environment(me), ...)` 和 `message("vision", min, dest, ...)` 形式在当前文件中均为 0 次。

### `feature/move.c` 重复/倒置检查

- `feature/move.c:190` 执行实际 `move_object(ob)`。
- `feature/move.c:202-220` 发送的是 `ZJOBOUT`/`ZJOBIN` 的 look 刷新命令，不是同一组 `vision` 文本广播。
- `feature/move.c:222-223` 调用 `AI_GATEWAY_D->record_move(me, env, environment(me))`。
- `aigatewayd.c:1426-1443` 的 `record_move()` 只构造 `room` 事件并进入 `gw_push()` 队列；现场静态读取未发现它再次移动角色、调用 `command()` 或发送 `vision`。

因此未发现该补丁导致同一 `vision` 广播重复。AI `room` 事件在 `feature/move.c:222-223` 先于 `go.c:280-287` 的真人房间 `vision`，这是两个通道的顺序差异；当前代码和报告没有定义跨通道顺序契约，不能把它当作已证明的实时一致性。真实 gateway listener、客户端接收顺序和 FluffOS 回调顺序仍为 UNKNOWN。

## 对象生命周期与副作用检查

- `go.c:272` 在访问 `environment(me)` 前检查 `objectp(me)`，避免移动副作用销毁角色后继续读取角色。
- `go.c:282` 对保存的源房间 `env` 做 `objectp` 检查；目标消息使用仍经后置条件确认的 `obj`。
- `feature/move.c` 的 `record_move()` 先检查 `objectp(ob)`，且 `objectp(from/to)` 后才读取房间字段。
- 未发现当前 diff 改变 `EXAMINE_D`、`remove_all_enemy(1)`、`pending` 清理、竞赛结算或跟随调用的相对顺序；它只把两条 vision 广播移动到后置条件后。
- `go.c:268-269` 在调用 `move()` 前仍会清理敌人和 `pending`。如果将来 `move()` 因可卸下装备失败或其他新失败路径返回 0，这些预移动清理的持久语义需单独审计；它不是本次广播顺序 diff 引入的回归，当前没有足够动态证据升级为本次补丁 finding。

## 验证命令与原始输出

### Baseline fixture

```text
command=py -3 -B .\tmp\movement_room_event_order_fix_20261120\test_room_event_order.py .\tmp\movement_room_event_order_fix_20261120\baseline\go.c baseline
literal_output=BASELINE_ROOM_EVENT=messages_before_move:True,failed_cases_broadcast:2/2,GB18030=PASS,CRLF=367,SHA256=4D7E4DC55AD2E0AFFE18F1908D88B6AAA020E7F5957B10148B34D3921533130D
exit_status=0
```

### Modified fixture and formal source

```text
command=py -3 -B .\tmp\movement_room_event_order_fix_20261120\test_room_event_order.py .\tmp\movement_room_event_order_fix_20261120\modified\go.c modified
literal_output=MODIFIED_ROOM_EVENT=matrix_match:3/3,events_after_postcondition:True,failed_cases_broadcast:0/2,GB18030=PASS,CRLF=368,SHA256=D3460B3A48476412DB506C30513214C1670F1CBE27098EE16FB88B3CEDA91AE6
exit_status=0

command=py -3 -B .\tmp\movement_room_event_order_fix_20261120\test_room_event_order.py .\TANGMEN\cmds\std\go.c modified
literal_output=MODIFIED_ROOM_EVENT=matrix_match:3/3,events_after_postcondition:True,failed_cases_broadcast:0/2,GB18030=PASS,CRLF=368,SHA256=D3460B3A48476412DB506C30513214C1670F1CBE27098EE16FB88B3CEDA91AE6
exit_status=0
```

### Static order checks

```text
command=py -3 [inline static order check over current go.c]
literal_output=ORDER_CHECK=source_after_guard:True,dest_after_guard:True,source_after_move:True,dest_after_move:True
LEGACY_BROADCAST_FORMS=0
DEST_LEGACY_BROADCAST_FORMS=0
GO_SHA256=D3460B3A48476412DB506C30513214C1670F1CBE27098EE16FB88B3CEDA91AE6
exit_status=0
```

### Fixture syntax

```text
command=py -3 -m py_compile .\tmp\movement_room_event_order_fix_20261120\test_room_event_order.py
literal_output=PY_COMPILE_EXIT=0
exit_status=0
```

## 证据边界

fixture 只读取 GB18030 源码并用三种合成状态（移动成功且到达目标、移动失败、返回成功但环境不是目标）验证文本顺序和模型输出。它没有编译 LPC、调用真实 `valid_leave()`、启动 FluffOS、执行门/守卫/跟随回调、读取 live room event 或验证断线/客户端顺序。因此普通移动后置条件的当前结论为 S/F（静态/合成），不是 I/R（隔离服务器/真实服务）证据。

其他移动命令（`cmds/chat/go.c`、`recall.c`、`fly.c`、`zdsm.c`）和动态出口不在本次所有权内，仍需同样的后置条件与事件审计。

## Review Summary

| Severity | Count | Status |
|---|---:|---|
| CRITICAL/P0 | 0 | pass |
| HIGH/P1 | 0 | pass |
| MEDIUM/P2 | 1 | warn (pre-existing cross-file contract gap) |
| LOW/P3 | 0 | pass |

**Verdict: WARNING — 普通 `go.c` vision 广播顺序的 P1 已修复并通过静态/合成复核；`valid_leave()` 旁路结果、其他移动入口及真实 FluffOS 事件顺序仍待整体契约和动态验证。**

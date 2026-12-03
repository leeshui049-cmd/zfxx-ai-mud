# 移动房间事件顺序修复（2026-11-20）

## 状态与范围

- `changed_branch=movement_room_event_order_authoritative_postcondition`
- `changed_field=go.c_room_vision_broadcast_after_move_postcondition`
- 正式修改：`.\TANGMEN\cmds\std\go.c`
- 只读依赖：`.\TANGMEN\feature\move.c`
- 本工作包没有修改 `feature/move.c`、地图、门禁、守卫脚本、AI gateway 或覆盖索引。
- 现场未发现 TANGMEN/FluffOS 进程，3300/3310/23300/23310 无监听；因此以下动态行为仍是 UNKNOWN，不把离线 fixture 当作真实服务器证明。

## 修复前证据

复审 `.\docs\parallel_agents\26_movement_postcondition_code_review.md` 与当前源码后确认：原 `go.c` 在 `me->move(dest)` 之前发送源房间 `mout` 和目标房间 `min` 的 `vision` 消息（原行 263-278），而 `feature/move.c:190` 才执行 `move_object(ob)`、`:222-223` 才记录 AI `record_move()`。当移动失败或环境不是目标对象时，真人房间观察者会先收到离开/到达假事件，AI 事件流又没有对应真实移动。

基线：

- `go.c` SHA-256：`4D7E4DC55AD2E0AFFE18F1908D88B6AAA020E7F5957B10148B34D3921533130D`
- `go.c`：9050 bytes，GB18030 可解码，无 BOM，367 CRLF，0 bare LF
- `feature/move.c` SHA-256：`62FD18096C85D9E9185F70FD79703DD131B9C0B2C7C85E4FC3B7CA82C403789D`

## 实际变更

在 `go.c` 中：

1. 保留 `EXAMINE_D->examine_player(me)`、`remove_all_enemy(1)` 和 `pending` 清理原顺序。
2. 先执行 `move_result = me->move(dest)`。
3. 先检查 `objectp(me)` 及 `move_result && environment(me) == obj`；失败时只设置“移动未完成：目标位置未改变”并返回 0，不发送真实离开/到达广播。
4. 只有通过该权威后置条件后，才向原房间 `env` 发送 `mout`，向已解析的目标对象 `obj` 发送 `min`。源消息额外要求 `objectp(env)`；目标消息仍受不可见条件保护。
5. 其余成功提示、竞赛结算、跟随逻辑以及 `valid_leave()` 旁路语义未改。

当前关键结构（GB18030 解码后的正式源行号）：

```text
271 move_result = me->move(dest);
272 if (! objectp(me)) return 1;
274 if (! move_result || environment(me) != obj)
280 if (! wizardp(me) || ! my_env["invisible"])
283     message("vision", mout, env, ({me}) );
285 if (objectp(obj) && ! my_env["invisible"])
287     message("vision", min, obj, ({ me }));
```

正式修改后 `go.c` SHA-256：`D3460B3A48476412DB506C30513214C1670F1CBE27098EE16FB88B3CEDA91AE6`；9059 bytes，GB18030 可解码，无 BOM，368 CRLF，0 bare LF。

## 离线验证

测试脚本：`.\tmp\movement_room_event_order_fix_20261120\test_room_event_order.py`

### BASELINE

```text
command=py -3 -B .\tmp\movement_room_event_order_fix_20261120\test_room_event_order.py .\tmp\movement_room_event_order_fix_20261120\baseline\go.c baseline
literal_output=BASELINE_ROOM_EVENT=messages_before_move:True,failed_cases_broadcast:2/2,GB18030=PASS,CRLF=367,SHA256=4D7E4DC55AD2E0AFFE18F1908D88B6AAA020E7F5957B10148B34D3921533130D
exit_status=0
```

### MODIFIED 副本与正式源

```text
command=py -3 -B .\tmp\movement_room_event_order_fix_20261120\test_room_event_order.py .\tmp\movement_room_event_order_fix_20261120\modified\go.c modified
literal_output=MODIFIED_ROOM_EVENT=matrix_match:3/3,events_after_postcondition:True,failed_cases_broadcast:0/2,GB18030=PASS,CRLF=368,SHA256=D3460B3A48476412DB506C30513214C1670F1CBE27098EE16FB88B3CEDA91AE6
exit_status=0

command=py -3 -B .\tmp\movement_room_event_order_fix_20261120\test_room_event_order.py .\TANGMEN\cmds\std\go.c modified
literal_output=MODIFIED_ROOM_EVENT=matrix_match:3/3,events_after_postcondition:True,failed_cases_broadcast:0/2,GB18030=PASS,CRLF=368,SHA256=D3460B3A48476412DB506C30513214C1670F1CBE27098EE16FB88B3CEDA91AE6
exit_status=0
```

The three simulated cases are `(move=true, environment=target)`, move failure, and move reporting success while ending in another environment. Only the first emits source/destination room vision events. The test is static/synthetic: it does not compile LPC, start FluffOS, run `valid_leave()`, or inspect a live room event stream.

### Python test syntax

```text
command=py -3 -m py_compile .\tmp\movement_room_event_order_fix_20261120\test_room_event_order.py
literal_output=PY_COMPILE_EXIT=0
exit_status=0
```

## Rollback transaction

Artifacts:

- `.\tmp\movement_room_event_order_fix_20261120\MODIFIED_FILE`
- `.\tmp\movement_room_event_order_fix_20261120\DIFF_FILE.diff`
- `.\tmp\movement_room_event_order_fix_20261120\VERIFICATION.txt`
- `.\tmp\movement_room_event_order_fix_20261120\ROLLBACK.sh` (Git Bash mode 755)

Rollback was exercised on a separate copy, not the formal source:

```text
command=C:\Program Files\Git\bin\bash.exe -lc "chmod +x .../ROLLBACK.sh; .../ROLLBACK.sh .../rollback_test/go.c .../baseline/go.c; cmp -s .../rollback_test/go.c .../baseline/go.c"
literal_output=ROLLBACK_MODE=755
ROLLBACK_RESTORED target=/e/MUD/tmp/movement_room_event_order_fix_20261120/rollback_test/go.c baseline=/e/MUD/tmp/movement_room_event_order_fix_20261120/baseline/go.c
ROLLBACK_COPY_MATCH=True
ROLLBACK_TEST=PASS rollback_sha256=4D7E4DC55AD2E0AFFE18F1908D88B6AAA020E7F5957B10148B34D3921533130D baseline_sha256=4D7E4DC55AD2E0AFFE18F1908D88B6AAA020E7F5957B10148B34D3921533130D formal_still_modified_sha256=D3460B3A48476412DB506C30513214C1670F1CBE27098EE16FB88B3CEDA91AE6
exit_status=0
```

`MODIFIED_FILE` remains changed; the formal `go.c` remains changed. The rollback copy alone was restored byte-for-byte to baseline.

## 未闭环事项

- `valid_leave()` returning negative/side-effect paths at `go.c:182-188` still collapse into `return 1`; scripts such as desert/Mingjiao/snow paths can teleport, block, or otherwise act before returning. This requires a cross-file action contract and is not changed here.
- `feature/move.c` emits the actual `move_object()` and AI `record_move()` path, but no live FluffOS run was available. Event ordering between AI gateway, room observers, delayed callbacks, doors, guards, riding/followers, and destructed rooms remains UNKNOWN.
- Other movement commands (`cmds/chat/go.c`, `recall.c`, `fly.c`, `zdsm.c`, and dynamic exits) are outside this narrow ownership and need the same postcondition/event audit.
- This patch does not prove map-wide reachability, human/AI same-rule play, save/restore, or overall TANGMEN rewrite completion.

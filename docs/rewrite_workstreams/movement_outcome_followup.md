# 移动结果后置条件复核与最小修复

- 日期：2026-11-20（Asia/Shanghai）
- 工作面：TANGMEN 移动命令、出口/门禁前置和 `move()` 后置条件
- 分支：`movement_outcome_authoritative_postcondition`
- 变更字段：`cmds/std/go.c move_result_and_environment_guard`
- 状态：已在正式工作树保留最小源码修复；运行时 FluffOS 证据仍为 UNKNOWN

## 1. 本轮现场边界

以当前工作区为准重新检查，而不是把旧报告当作运行证明：

```text
workspace=.
formal_source=.\TANGMEN\cmds\std\go.c
TANGMEN/FluffOS process=none
listeners 3300,3310,23300,23310=none
```

没有启动正式服务，没有连接真实角色，没有读写正式存档，也没有执行动态门、守卫或任务不可逆操作。因此以下静态/fixture 结果不能替代 FluffOS 运行验收。

## 2. 旧移动控制流（已由当前源码复核）

`cmds/std/go.c` 是真人方向输入和 AI `force_me()` 共用的普通移动入口。当前控制流为：

```text
输入/force_me
  -> alias/command
  -> cmds/std/go.c:main
  -> 当前 environment(me)->query("exits")
  -> 守卫/战斗前置
  -> env->valid_leave(me, arg)
  -> 目标 owner/price_build/killer/riding 条件
  -> me->move(dest)
```

关键事实：

1. `go.c:182` 调用 `env->valid_leave(me, arg)`；`valid_leave()` 不是纯函数，房间脚本可以触发攻击、改变临时状态或把角色移动到其他环境。
2. `go.c:186` 在 `result < 0 || environment(me) != env` 时直接返回 `1`。这保留了旧房间脚本的副作用语义，但这个 `1` 只能表示命令路径已结束，不能证明目标出口已到达。
3. 原 `go.c` 在调用 `me->move(dest)` 后忽略返回值，并在不检查 `environment(me)` 的情况下发送“到达”提示和返回 `1`。因此 `move()` 失败或位置未改变时，命令层仍可能看起来成功。
4. `feature/move.c` 的对象移动原语更新环境、负重、消息和 AI room event；其返回值与 `environment(me)` 是两个独立证据。room event 不是耐久权威位置。
5. `cmds/chat/go.c:61` 已检查 `me->move(ob)` 的假值，但其成功分支仍未比较 `environment(me)==ob`；本轮未改该远程/聊天入口，作为后续缺口记录。
6. `recall.c`、`fly.c`、`zdsm.c` 等特殊/传送路径也有直接 `move()` 调用，不能由普通 `go` 修复自动覆盖；本轮只收口普通移动入口。

## 3. 最小修复

正式文件：`.\TANGMEN\cmds\std\go.c`

- 第 46 行新增 `int move_result;`。
- 第 280 行将 `me->move(dest);` 改为保存返回值。
- 第 281--287 行新增对象存活、返回值和位置后置条件：

```c
move_result = me->move(dest);
if (! objectp(me))
    return 1;
if (! move_result || environment(me) != obj)
{
    notify_fail("移动未完成：目标位置未改变。\n");
    return 0;
}
```

到达提示只在该 guard 之后发送；出口 mapping、`valid_leave`、门、守卫、owner/killer 和骑乘规则均未改写。正常成功要求 `move_result` 为真且 `environment(me)==obj`；失败/位置未变化返回命令失败并不再发到达提示。这个变化只收紧结果语义，不改变地图规则或门禁判定。

## 4. 事务证据

| 项目 | 路径 | 结果 |
|---|---|---|
| 原始副本 | `.\tmp\movement_outcome_20261120\baseline\go.c` | SHA-256 `B6AF0E46057225EC7A1A45D32A771A2C4BEE4301478C9D876FED2654D42CB7C4`，8865 bytes，359 CRLF |
| 正式修改 | `.\TANGMEN\cmds\std\go.c` | SHA-256 `4D7E4DC55AD2E0AFFE18F1908D88B6AAA020E7F5957B10148B34D3921533130D`，9050 bytes，367 CRLF |
| 修改副本 | `.\tmp\movement_outcome_20261120\MODIFIED_FILE` | 与正式修改逐字节一致 |
| 差异 | `.\tmp\movement_outcome_20261120\DIFF_FILE` | 仅新增返回值/环境检查和失败提示 |
| 验证记录 | `.\tmp\movement_outcome_20261120\VERIFICATION.txt` | 含精确命令、原始输出、退出状态、恢复结果 |
| 回滚脚本 | `.\tmp\movement_outcome_20261120\ROLLBACK.sh` | Git Bash `chmod +x` 后权限 755；只恢复 `rollback_test` 副本 |

源文件仍为 GB18030（UTF-8 解码应失败），无 BOM，行尾全为 CRLF；没有把 UTF-8 overlay 覆盖回 LPC 源码。

## 5. 验证命令与结果

### 5.1 基线与修改 fixture

```text
py -3 .\tmp\movement_outcome_20261120\test_movement_outcome.py .\tmp\movement_outcome_20261120\baseline\go.c baseline
BASELINE_MOVEMENT=unchecked_move:True,postcondition_guard:False,success_text_after_call:True,simulated_cases:accepted_with_success_text/accepted_with_success_text/accepted_with_success_text
GB18030=PASS,CRLF=359,SHA256=b6af0e46057225ec7a1a45d32a771a2c4bee4301478c9d876fed2654d42cb7c4
EXIT_STATUS=0

py -3 .\tmp\movement_outcome_20261120\test_movement_outcome.py .\tmp\movement_outcome_20261120\modified\go.c modified
MODIFIED_MOVEMENT=matrix_match:3/3,success_requires_move_and_environment:True,simulated_cases:completed/failed_without_success/failed_without_success
GB18030=PASS,CRLF=367,SHA256=4d7e4dc55ad2e0affe18f1908d88b6aaa020e7f5957b10148b34d3921533130d
EXIT_STATUS=0

py -3 .\tmp\movement_outcome_20261120\test_movement_outcome.py .\TANGMEN\cmds\std\go.c modified
MODIFIED_MOVEMENT=matrix_match:3/3,success_requires_move_and_environment:True,simulated_cases:completed/failed_without_success/failed_without_success
GB18030=PASS,CRLF=367,SHA256=4d7e4dc55ad2e0affe18f1908d88b6aaa020e7f5957b10148b34d3921533130d
EXIT_STATUS=0
```

fixture 三格分别模拟：`move_result=1 + environment changed`、`move_result=0 + unchanged`、`move_result=1 + unchanged`。它验证分支顺序和消息门槛，不伪装成 driver 运行测试。

### 5.2 回滚副本

```text
C:\Program Files\Git\bin\bash.exe -lc '/e/MUD/tmp/movement_outcome_20261120/ROLLBACK.sh'
ROLLBACK_RESTORED target=/e/MUD/tmp/movement_outcome_20261120/rollback_test/go.c baseline=/e/MUD/tmp/movement_outcome_20261120/baseline/go.c
go.c restored_match=True
formal_still_modified=True
EXIT_STATUS=0
```

随后读回 `rollback_test/go.c`：SHA-256 与 baseline 同为 `b6af0e...42cb7c4`，8865 bytes，359 CRLF；正式源仍与 modified 副本匹配。

### 5.3 其他回归

```text
py -3 -m py_compile .\tmp\movement_outcome_20261120\test_movement_outcome.py
EXIT_STATUS=0

$env:PYTHONDONTWRITEBYTECODE='1'; py -3 -B -m unittest discover -s .\ai\tests -p test_*.py
Ran 125 tests in 0.154s; OK
EXIT_STATUS=0

py -3 .\build\build_lpc.py --check
same adm\daemons\aigatewayd.c
same adm\daemons\aistated.c
same include\aigateway.h
summary same=3
EXIT_STATUS=0
```

## 6. 未覆盖与后续查漏

- 当前没有 listener，不能证明真实 LPC `move()` 返回值、`valid_leave()` 的动态副作用、门双向同步、守卫随机判定、延迟出口关闭或 room event 顺序。
- `cmds/chat/go.c`、`recall.c`、`fly.c`、`zdsm.c` 及管理/脚本传送路径仍需逐项建立同样的权威后置条件；本轮不把它们标记为等价实现。
- 普通 `go` 的失败返回现在更接近动作契约，但 AI 网关仍需要跨请求 correlation、事件缺口 fail-closed 和 live snapshot 验证；本补丁不实现耐久动作账本。
- 真实客户端/MCP、断线重连、重启、存档恢复和动态内容可达性仍未验证。

结论：本轮已完成一个可复核的最小普通移动结果修复和离线证据闭环；它不是全量移动系统重写，也不支持宣称 TANGMEN 整体重写完成。

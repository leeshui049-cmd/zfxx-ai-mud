# `damage.c` 死亡房间补丁独立代码复审

- 日期：2026-11-20（Asia/Shanghai）
- 工作区：`.`
- 复审范围：当前 `.\TANGMEN\feature\damage.c`、本轮基线/修改副本与 fixture、`feature/move.c`、`d/death/gate.c`、死亡石像 `wgargoyle.c/bgargoyle.c` 及已有 `death_respawn_evidence.md`。
- 文件所有权：本复审只读源码和既有事务文件；没有修改 `damage.c`、fixture 或其他工作者产物。
- 总体状态：**WARNING，未形成战斗/死亡系统或全项目整体重写完成证据。**

## 1. 复审对象和当前变更

当前正式 `damage.c` SHA-256：

```text
6E63158CD5677ACCB3044F1383A37DD525E4878A16F1F1121B99D6BCC7377456
```

本轮事务记录的上一版基线 SHA-256：

```text
08A0AC528620761B1BEBB6F053EDB23A3DD889C94734850F9E96F87EBADD7C8D
```

唯一源码差异是将死亡分支的直接路径调用：

```c
me->move(DEATH_ROOM);
DEATH_ROOM->start_death(me);
```

改为：

```c
me->move(DEATH_ROOM);
death_room = find_object(DEATH_ROOM);
if (objectp(death_room) &&
    function_exists("start_death", death_room))
    death_room->start_death(me);
```

这确实避免了对当前 gate 上不存在的函数进行无条件调用。`function_exists(string, object)` 的调用形式与当前 mudlib 已有用法一致：`adm/daemons/aigatewayd.c:920,925`、`adm/daemons/aistated.c:135,148,161`、`cmds/wiz/ff.c:24`。这些源码证实 API 在该 mudlib 中被使用；本复审没有可用的实时 driver 来证明所有可见性、异常和动态加载语义。

当前 `TANGMEN/d/death/gate.c:5-27` 只继承 `ROOM`、设置出口/objects/`no_fight`/`no_sleep_room` 并调用 `setup()`，没有 `start_death` 定义。排除 `.bak-*` 后对 active `.c` 的扫描只有一处命中：

```text
.\TANGMEN\feature\damage.c:504:death_room->start_death(me);
START_DEATH_ACTIVE_HITS=1
```

因此当前实际 gate 路径会走 guard skip；死亡阶段是否由 gate reset 创建的 `wgargoyle:init()` 自动接管，只能由隔离 FluffOS 运行确认，不能由该静态补丁直接宣称。

## 2. Findings

### [P1] `function_exists` 只证明函数存在，回调异常/析构仍会截断死亡收尾

**位置：** `.\TANGMEN\feature\damage.c:501-504`；后续收尾在 `:507-515`。

```c
501 death_room = find_object(DEATH_ROOM);
502 if (objectp(death_room) &&
503     function_exists("start_death", death_room))
504     death_room->start_death(me);
507 if (objectp(ai_gw = find_object(AI_GATEWAY_DAEMON)))
508     ai_gw->record_death(me, killer, death_reason);
510 me->delete_temp("die_reason");
511 me->craze_of_die(...);
514 me->set("die_protect/last_dead", time());
```

如果 gate 在以后提供 `start_death`，但该函数因内部对象缺失、参数状态、房间脚本异常而抛错，当前代码没有 `catch()`，调用会在 `:504` 中止，后续 `record_death`、`delete_temp("die_reason")`、`craze_of_die` 和 `die_protect` 都不会执行。若回调先 `destruct(me)` 或造成对象失效，返回后同一组 `me->...` 也没有 `objectp(me)`/状态核对。`function_exists` 不是异常隔离，也不是事务提交确认。

这是一个具体的半提交死亡状态：`ghost = 1`、`qi/jing = 1` 和 `me->move(DEATH_ROOM)` 已发生（`:490-500`），而事件、临时字段和死亡保护位于回调之后。当前 gate 没有该方法，所以本版本通常走 skip；但“未来 gate 方法存在”正是修改分支保留的路径，且动态注入/driver 行为未验证。

**建议：** 将 death-stage callback 放进明确的 `catch`/错误结果边界；无论 callback 成功、缺失、抛错还是对象被销毁，都由统一的 finally/补偿路径提交 `record_death`、临时字段清理和保护状态，或者把 callback 改为返回可验证的阶段结果。不能以 `function_exists` 作为安全完成证明。

### [P2] 调用回调前没有验证 `move()` 的结果或实际环境

**位置：** `damage.c:500-504`；移动实现 `feature/move.c:66-93,102-112,190-225`。

`feature/move.c::move()` 明确返回整数：字符串目标先 `call_other(dest, "???")`/`find_object(dest)`，目标对象可能已被加载；随后装备、容量等检查仍可返回 `notify_fail(...)`，而实际 `move_object(ob)` 在 `:190` 才执行，成功返回 `1` 在 `:225`。死亡代码忽略了这个返回值，也没有检查 `environment(me) == death_room`：

```c
me->move(DEATH_ROOM);       // 返回值被丢弃
 death_room = find_object(DEATH_ROOM); // 仅证明对象已加载
 ... death_room->start_death(me);      // 未证明角色已在该房间
```

因此在一个可加载但移动失败的 gate（例如容量/装备或其它移动副作用导致 `move()` 返回 0）上，只要 gate 提供 `start_death`，回调仍会对不在 gate 的角色启动死亡阶段。当前 gate 没有该方法，故这是未来实现/动态脚本下的可达缺口，不是本次 fixture 已证明的实时行为。

**建议：** 保存 `move_result`，并要求 `objectp(me) && move_result && environment(me) == death_room` 后才调用阶段回调；否则记录明确的 `death_stage_uncertain`/补偿状态，并继续清理，不把 `find_object` 当作移动成功。

### [P2] `die()` 没有死亡进行中/幂等标记，重复入口可能重复奖励、尸体和事件

**位置：** `damage.c:338-531`，尤其 `:420-422`、`:467-478`、`:507-529`。

当前函数入口没有 `death_in_progress`/generation/idempotency guard。对仍存活的 user/player 第二次进入会重复走 `COMBAT_D->winner_reward`（直接死亡分支）、`COMBAT_D->killer_reward`、死亡次数累加、`CHAR_D->make_corpse` 和 `ai_gw->record_death`；ghost user 的入口还会先走 `revive(1)`（`:409-417`），再重新进入死亡共享段。NPC 分支在未被首次 destruct 的重入窗口中也没有标记。重复调用的具体 driver 时序、奖励是否在 daemon 内再次去重、gateway 是否丢弃重复事件，当前均未运行验证；源码没有本地幂等证据。

**建议：** 在权威死亡状态机中写入一次性 death transaction/generation，重复请求返回已有结果；至少在旧兼容层设置可清除、可恢复的 in-progress 标记，并对 reward/corpse/death-event 采用同一幂等键。验证应覆盖 heartbeat 重入、毒伤/`call_out`、手工 `die()`、断线和重启恢复。该 finding 是现有死亡路径缺口，非本轮两行 guard 单独引入。

## 3. 无 finding 的变更点

- `function_exists("start_death", death_room)` 的参数顺序/对象类型与同一工程其他调用一致；`objectp(death_room)` 先于 `function_exists`，不会把路径字符串直接当作对象。
- `death_reason = query_temp("die_reason")` 仍在 `COMBAT_D->killer_reward(killer, me)` 之前（`damage.c:467-469`），并由两个 `record_death` 分支使用局部快照；本次未发现该上一轮修复被回归。
- 当前 gate 物理文件存在，`move(DEATH_ROOM)` 会通过 `feature/move.c` 的字符串目标加载路径；但 path exists、move 成功、gate reset、石像 `init()` 和 callout 是不同检查点，不能合并成一个“死亡完成”事实。
- `wgargoyle.c:41-45` 的 `init()` 自己安排 `death_stage` callout，因而当前 guard skip 并不静态证明“绝对没有复起”；同样也不证明一定会执行。

## 4. Fixture/验证质量复核

### 4.1 已独立复跑的死亡 fixture

命令：

```powershell
$t='.\tmp\combat_delayed_effects_20261120\combat_delayed_effects_test.py'
$b='.\tmp\combat_delayed_effects_20261120\BASELINE_FILE'
$m='.\tmp\combat_delayed_effects_20261120\MODIFIED_FILE'
$g='.\TANGMEN\d\death\gate.c'
py -3 $t $b $m $g
```

字面输出：

```text
CASE player_reason modified_event='REASON_ORIGINAL' modified_exception=None baseline_exception='missing_start_death'
CASE no_reason modified_event='' modified_exception=None baseline_exception='missing_start_death'
CASE zero_killer modified_event='REASON_ORIGINAL' modified_exception=None baseline_exception='missing_start_death'
CASE kuilei_reason modified_event='REASON_ORIGINAL' modified_exception=None baseline_exception='missing_start_death'
CASE npc_reason modified_event='REASON_ORIGINAL' modified_exception=None baseline_exception='missing_start_death'
CASE out_room modified_event=None modified_exception=None baseline_exception=None
CASE player_escape modified_event=None modified_exception=None baseline_exception=None
CASE gate_method_present trace_preserved=True event='REASON_ORIGINAL'
CASE duplicate_die_guard runtime=UNKNOWN source_marker=absent
COMBAT_DELAYED_EFFECTS_FIXTURE PASS
FIXTURE_EXIT=0
```

fixture 的 `run()` 是 Python 状态模型；它通过源码字符串断言和人为的 `missing_start_death` 分支模拟异常，并没有编译 LPC、调用 `function_exists`、启动 FluffOS、加载 gate、执行 `move()`、触发 `wgargoyle.init()` 或注入一个真实会抛错的 `start_death`。因此这是 **S/F（静态/合成）证据**，不能升级为 I/R（隔离 driver/真实服务）证明。它对 `duplicate_die` 明确只报告 `runtime=UNKNOWN`，这一边界记录是正确的。

### 4.2 字节/编码和现有 API 复核

独立读取输出：

```text
BASELINE|bytes=15146|sha256=08A0AC528620761B1BEBB6F053EDB23A3DD889C94734850F9E96F87EBADD7C8D|GB18030=PASS|UTF8=FAIL|CRLF=648|bare_lf=0
MODIFIED|bytes=15290|sha256=6E63158CD5677ACCB3044F1383A37DD525E4878A16F1F1121B99D6BCC7377456|GB18030=PASS|UTF8=FAIL|CRLF=652|bare_lf=0
FORMAL|bytes=15290|sha256=6E63158CD5677ACCB3044F1383A37DD525E4878A16F1F1121B99D6BCC7377456|GB18030=PASS|UTF8=FAIL|CRLF=652|bare_lf=0
GATE|bytes=458|sha256=7EBDE9D13459A5E247CB7ECE0761853DF88C2B24C36351156A8AC56CECD182C1|GB18030=PASS|UTF8=FAIL|CRLF=0|bare_lf=27
```

fixture 语法检查：

```text
py -3 -m py_compile .\tmp\combat_delayed_effects_20261120\combat_delayed_effects_test.py
PY_COMPILE_EXIT=0
```

独立静态检查：

```text
DEATH_STATIC|move_return_assigned= False
DEATH_STATIC|move_return_checked= False
DEATH_STATIC|environment_guard_after_move= False
DEATH_STATIC|start_death_catch= False
DEATH_STATIC|downstream_record_death= True
DEATH_STATIC|downstream_delete_reason= True
DEATH_STATIC|death_in_progress_marker= False
```

### 4.3 当前运行边界

本复审没有启动正式或隔离 FluffOS listener，没有访问真实角色、正式存档、支付或生产服务。driver 对缺失方法的具体异常文本、`function_exists` 对访问级别的精确返回、gate 是否已加载及 `me->move()` 的运行时返回/环境、callback 异常后的保存/重连和 callout 阶段均保持 **UNKNOWN**。现有 `death_respawn_evidence.md` 的 I-01/I-05/I-07/I-08 设计可作为下一轮隔离验证入口，但历史文档不替代当前运行证据。

## 5. Review Summary

| Severity | Count | Status |
|---|---:|---|
| CRITICAL | 0 | pass |
| HIGH/P1 | 1 | warn |
| MEDIUM/P2 | 2 | warn |
| LOW/P3 | 0 | pass |

**Verdict: WARNING** — 本次 `function_exists` guard 对当前缺失 `start_death` 的静态路径是合理的窄修复；但 callback 异常、move 后置条件和重复 `die()` 幂等仍未闭环，fixture 不是 FluffOS 运行证明。该 review 不宣称战斗/死亡工作面或 TANGMEN 整体重写完成。

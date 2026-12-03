# 战斗、死亡与延迟效果工作面复核（combat_delayed_effects_followup）

日期：2026-11-20（Asia/Shanghai）  
工作区：`.`  
统一重写状态：未完成全量验收；本报告只记录战斗/死亡工作面的可复核事实、一个局部兼容修复及剩余未知项。

## 1. 本次变更

- `MODIFIED_BRANCH`: `combat_delayed_effects_death_room_guard`
- `changed_field`: `TANGMEN/feature/damage.c::die()` 的死亡房间回调 `DEATH_ROOM->start_death(me)` 防御性调用。
- 变更前 `DEATH_ROOM` 宏为 `/d/death/gate`（`include/login.h:24`），而当前 `d/death/gate.c` 仅继承 `ROOM`、设置出口/NPC/禁战属性，源码中没有 `start_death` 定义。旧代码在玩家死亡分支直接调用该方法，调用发生在 AI 死亡事件和清理之前（原 line 500 附近）。
- 变更后保留已有方法时的调用顺序，并在方法缺失时跳过调用：

```c
me->move(DEATH_ROOM);
death_room = find_object(DEATH_ROOM);
if (objectp(death_room) &&
    function_exists("start_death", death_room))
    death_room->start_death(me);
```

`function_exists` 是现有 mudlib 已使用的 FluffOS API（例如 `adm/daemons/aigatewayd.c`、`aistated.c`）；调用前先用 `find_object(DEATH_ROOM)` 获取真实 gate 对象并用 `objectp` 判断，避免把路径字符串误当作 object。没有引入新协议或新存档字段。玩家仍移动到 `DEATH_ROOM`；若未来 gate 提供 `start_death`，调用仍发生。

- 上一轮已存在的 `death_reason` 快照修复保留：`die()` 在 `COMBAT_D->killer_reward()` 前保存 `death_reason`（当前 line 466），两个 AI gateway 分支传入快照（当前 lines 508、528）。本工作包没有重写奖励规则、死亡消息、存档或 gateway 契约。

## 2. 当前源码证据与控制流

### 2.1 伤害、心跳与意识状态

- `feature/damage.c:27-56` `receive_damage()` 将 qi/jing 降到至少 `-1`，随后 `set_heart_beat(1)`；`58-93` 的 `receive_wound()` 同样设置心跳并更新 `eff_*`。
- `inherit/char/char.c:77-101` 的 heartbeat 在 qi/jing 小于 0 时：已非 living 调 `die()`，仍 living 调 `unconcious()`，随后立即返回；因此该心跳不会在同一 tick 继续执行条件更新/恢复。
- `char.c:186-190` 后续 tick 才调用 `update_condition()` 与 `heal_up()`。真实条件 daemon 若在 `feature/condition.c:128` 的无 `catch()` `call_other` 中抛错，心跳/延迟效果行为尚未通过运行时证据确认。

### 2.2 昏迷与延迟复活

- `feature/damage.c:190-296` `unconcious()` 记录 `last_damage_from`/`defeated_by`、清敌、清 qi/jing、禁用玩家并安排 `call_out("revive", random(100 - query("con")) + 30)`（当前 line 291）。
- `revive()`（当前 line 298）先 `remove_call_out("revive")`、移出嵌套环境、恢复 enable/prompt；`quiet==0` 时才清 `defeated_by` 并广播 revive，随后无条件清 `last_damage_from/last_damage_name`。
- `con >= 100` 时 `random(100 - query("con"))` 的参数域可能为 0/负数；当前源码没有 clamp。属性上限、异常旧档和所有增益叠加的运行事实未核对，故记录为 **UNKNOWN/HIGH follow-up**，本次不凭假设修改。现有洗点路径 `adm/npc/wizard.c:676-688` 单次输入上限为 39，但多种丹药路径会 `add("con", 1)`，跨物品总上限需动态核对。

### 2.3 死亡、奖励与事件

- `die()` 当前 line 338。开始先清 sleep 状态；`run_override("die")` 可提前 return（line 373），out-room 保护也在 reward/event 前 return（375-385），`COMBAT_D->player_escape()` 亦在事件前 return（452-455）。这些早退是旧规则，事件是否应补发需产品契约确认。
- 未 living 的玩家会先 `revive(1)`（409-417），其清理 `last_damage_from` 不影响已在 401-406 保存到局部 `killer` 的结果；`direct_die && killer` 随后执行 `winner_reward`（419-421）。
- 死因文本在 432-450 生成；当前 line 466 先快照，line 468 调 `killer_reward`。`combatd.c` 的三个玩家奖励/惩罚分支（约 lines 1777-1810、1834-1873、1899-1966）会读取并删除 `victim->die_reason`，快照因此保留了原有死因。
- 当前 line 479-482 清 `defeated_by`、killer 关系；玩家死亡路径将 qi/jing 设为 1，并在 lines 498-504 设 ghost、移动到 death gate、解析 gate object 后再（有 guard 地）调用 `start_death`；AI gateway 事件在 lines 507-508（玩家/傀儡）或 527-528（NPC）发送；随后才删除 `die_reason`、设置 `die_protect`（玩家）。如果 gateway 自身抛错，后续清理/保护仍依赖未捕获调用，动态行为 UNKNOWN。

### 2.4 Death gate 缺失方法（本次修复依据）

- `include/login.h:24`：`#define DEATH_ROOM "/d/death/gate"`。
- `d/death/gate.c:1-27`：完整文件只有 `create()`、`is_chat_room()` 和房间设置；全项目源码搜索只有 `damage.c` 中的 `start_death` 调用，没有定义/继承实现。
- 旧直接调用位于 AI 事件和 `die_reason` 清理之前；若 FluffOS 对缺失函数抛运行时错误，玩家死亡会停在半完成状态（ghost/位置已改，事件、temp 清理、保护和 NPC/玩家收尾可能未执行）。本次 guard 只在方法确实缺失时短路，若运行时实现通过其他方式注入则保留调用。
- 运行时 driver/socket 当前未启动，缺失方法在本版本 driver 上的确切错误形式仍标 **UNKNOWN**；离线 fixture 仅验证源码契约和分支顺序。

### 2.5 重复死亡、断线和延迟效果

- `die()` 没有持久或临时 `death_in_progress`/幂等标记；gateway 调用也没有 `catch()`。重复 `die()`、reward hook 重入、gateway 断线/队列失败、重启期间 call_out 恢复都没有端到端证据。
- `condition.c` 的条件值会随对象 heartbeat 运行并可保存，但死亡时由 `combatd.c` 玩家分支调用 `clear_condition()`；NPC、傀儡、特殊 NPC 覆盖的 `die()/unconcious()` 路径需要逐项动态核对。
- `combatd.c:2010-2210` 的毒药/延迟效果通过 `affect_by()`、对象 `start_call_out()` 和条件 daemon 驱动；没有在本工作包中改变，毒伤触发死亡、清理、断线重连和重启后的恢复仍为 **UNKNOWN**。

## 3. 离线验证

### 3.1 事务文件、字节和编码

- 基线（本工作包开始时的上一轮 `damage.c`）：15146 bytes，SHA-256 `08A0AC528620761B1BEBB6F053EDB23A3DD889C94734850F9E96F87EBADD7C8D`。
- 修改副本与正式文件：15290 bytes，SHA-256 `6E63158CD5677ACCB3044F1383A37DD525E4878A16F1F1121B99D6BCC7377456`。
- 基线/修改/正式文件均 `GB18030=PASS`、`UTF-8=FAIL`（符合原 LPC 编码）；CRLF 分别 `648/652`，裸 LF 均为 0。正式文件与 `MODIFIED_FILE` 逐字节一致。
- 完整差异：`.\tmp\combat_delayed_effects_20261120\DIFF_FILE`。

### 3.2 死亡路径 fixture

Fixture：`.\tmp\combat_delayed_effects_20261120\combat_delayed_effects_test.py`。它读取真实 `gate.c`、基线和修改副本，验证：

- 当前 gate 确实没有 `start_death`；修改分支新增 gate object lookup 与 `objectp`/`function_exists` guard；
- 有/无 `die_reason`、有/无 killer、傀儡/NPC、out-room、player_escape 早退；
- `death_reason` 快照仍在 reward 前，且方法存在时调用顺序不变；
- 缺失 gate 方法时，旧分支在 `start_death_missing` 处中止，修改分支继续到 `record_death`；
- 重复 `die()` 没有 source marker，重复事件/重入的运行结果保留 UNKNOWN。

**BASELINE/MODIFIED exact command（两次均运行同一矩阵，第二次为正式修改副本 read-back）：**

```powershell
$t='.\tmp\combat_delayed_effects_20261120\combat_delayed_effects_test.py'
$b='.\tmp\combat_delayed_effects_20261120\BASELINE_FILE'
$m='.\tmp\combat_delayed_effects_20261120\MODIFIED_FILE'
$g='.\TANGMEN\d\death\gate.c'
py -3 $t $b $m $g
```

字面输出（两次一致）：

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
```

Exit status：`BASELINE_EXIT=0`；`MODIFIED_EXIT=0`。

### 3.3 其他回归

```text
py -3 -m unittest discover -s ai/tests -q
Ran 134 tests in 0.169s
OK
AI_TEST_EXIT=0

py -3 -m unittest build.tests.test_build_lpc -q
Ran 24 tests in 1.577s
OK (skipped=1)
BUILD_EXIT=0

py build/build_lpc.py --check
same adm\daemons\aigatewayd.c
same adm\daemons\aistated.c
same include\aigateway.h
summary same=3
OVERLAY_EXIT=0
```

这些是离线源码/网关/构建测试，不是实时战斗验收。

## 4. 回滚验证

- `ROLLBACK.sh`：`.\tmp\combat_delayed_effects_20261120\ROLLBACK.sh`，Git Bash mode read-back `755`。
- 为避免触碰正式文件，先把 `MODIFIED_FILE` 复制到 `ROLLBACK_TEST_COPY`，再执行：

```powershell
$bash='C:\Program Files\Git\bin\bash.exe'
Copy-Item -LiteralPath '.\tmp\combat_delayed_effects_20261120\MODIFIED_FILE' -Destination '.\tmp\combat_delayed_effects_20261120\ROLLBACK_TEST_COPY' -Force
& $bash -lc '/e/MUD/tmp/combat_delayed_effects_20261120/ROLLBACK.sh /e/MUD/tmp/combat_delayed_effects_20261120/ROLLBACK_TEST_COPY /e/MUD/tmp/combat_delayed_effects_20261120/BASELINE_FILE'
```

字面结果：

```text
ROLLBACK_STATUS PASS
target=/e/MUD/tmp/combat_delayed_effects_20261120/ROLLBACK_TEST_COPY
target_sha256=08A0AC528620761B1BEBB6F053EDB23A3DD889C94734850F9E96F87EBADD7C8D
baseline_sha256=08A0AC528620761B1BEBB6F053EDB23A3DD889C94734850F9E96F87EBADD7C8D
ROLLBACK_EXIT=0
```

回滚后核对：`ROLLBACK_TEST_COPY == BASELINE_FILE`；正式 `TANGMEN/feature/damage.c` 和 `MODIFIED_FILE` 仍为 `6E63158C...` 修改状态，没有被回滚。

## 5. 未覆盖与下一步

1. 没有启动 FluffOS driver、真实隔离角色或真实存档；死亡奖励、毒伤/条件、call_out、DEATH_ROOM 行为、AI gateway 队列和断线重连均未做运行时证明。
2. 需要在隔离 mudlib 中加载 `/d/death/gate`，触发普通死亡、傀儡死亡、`killer_reward` 清理、`record_death` 失败/重连和重复 `die()`，采集 driver 错误与对象状态；真实角色/正式存档不应参与。
3. 将 `random(100 - con)` 的属性上限、旧档异常值和延迟复活语义纳入成长/存档联调；若证实 `con>=100` 可达，增加最小 clamp 并回归奖励/复活。
4. 将死亡事件、奖励、条件清理和延迟效果统一纳入新权威状态机；当前 patch 只是兼容层防御，不代表战斗/死亡系统整体重写完成。

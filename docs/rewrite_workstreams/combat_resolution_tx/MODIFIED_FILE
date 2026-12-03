# TANGMEN 原生战斗回合与攻击结算源码证据报告

> **勘探日期**：2026-11-20　|　**工作面**：`TANGMEN/adm/daemons/combatd.c`、`TANGMEN/feature/attack.c` 及其最小必要调用边界  
> **基线**：`combatd.c` SHA-256 `B479A897F2B4716EE36BA84EFE4DD87BFC71F029400A16C39801DE8251BC85DB`；`attack.c` SHA-256 `2AB57418E7443E10B68B7A6208CD93F606C55CB473D2D1D4D03E7AA2E05CD056`。  
> **证据边界**：本报告是源码静态追踪与离线验证需求清单，没有登录正式服、操作真实角色或档案、读取凭据、启动/停止服务、编译部署或声称完整重写已经完成。源码注释和部分运行输出存在编码问题；结论以函数、字段、调用和行号为准。

## Exploration: 原生战斗回合与攻击结算

### 0. 结论与范围

当前战斗不是单一的“攻击公式”，而是三层连续状态变化：

1. `feature/attack.c` 维护目标关系：`enemy` 是短期战斗链接，`killer`/`want_kills` 是杀意与 PK 意图；`fight_ob()` 和 `kill_ob()` 的受理条件不同。
2. `COMBAT_D->fight()` 负责一拍选择守势、普通攻击、快速攻击或双击；`COMBAT_D->do_attack()` 是以动作、AP/DP/PP、闪避、招架和 hook 为核心的普通回合结算。
3. `COMBAT_D->do_damage()` 和 `do_respond()` 是技能、远程、武器、反击等直接伤害入口；它们不等价于 `do_attack()`，也不建立敌对关系。

`receive_damage()`/`receive_wound()` 把结果写入角色资源并记录最后伤害来源；下一次心跳才把负气/负精转为昏迷或死亡。奖励、死亡惩罚、尸体、门派/联盟和物品奖励属于后置工作面，本报告只记录边界，不重写它们。

### Entry Points

| 入口 | 触发方式 | 当前职责 | 源码证据 |
|---|---|---|---|
| `CHAR.setup()` / `heart_beat()` | 角色创建、FluffOS 心跳 | 开启心跳；先处理资源下溢，再推进 busy 或攻击 | `TANGMEN/inherit/char/char.c:55-64,77-146` |
| `fight_ob(object)` | 普通战斗建立、技能/AI 触发 | 同房间、安全房、存活检查；双向加入 `enemy` | `TANGMEN/feature/attack.c:81-110` |
| `kill_ob(object)` | `kill`、自动仇恨、守卫援战 | 写 `killer`，触发守卫，最后进入 `fight_ob()` | `TANGMEN/feature/attack.c:112-219` |
| `attack()` | 非 busy 的 living 角色心跳 | 清理失效敌人，随机选择目标，调用 `COMBAT_D->fight()` | `TANGMEN/feature/attack.c:238-279,470-485` |
| `COMBAT_D->fight()` | 心跳攻击调度、技能直接调用 | 选择 `TYPE_QUICK/REGULAR/RIPOSTE` 路径、守势和双击 | `TANGMEN/adm/daemons/combatd.c:1187-1251` |
| `COMBAT_D->do_attack()` | 普通攻击、特殊招式、反击 | 动作/AP/DP/PP、hook、伤害/创伤、打断和脱战 | `TANGMEN/adm/daemons/combatd.c:321-879` |
| `COMBAT_D->do_damage()` | `WEAPON_ATTACK`、`UNARMED_ATTACK`、`REMOTE_ATTACK` 或物件攻击 | 调用方提供 raw damage/percent/final，执行直接伤害链 | `TANGMEN/adm/daemons/combatd.c:882-1132` |
| `COMBAT_D->do_respond()` | 反弹/回应型技能 | 只做直接 damage/wound、busy 打断和消息 | `TANGMEN/adm/daemons/combatd.c:1134-1183` |
| `receive_damage()` / `receive_wound()` | 结算末端或其他系统直接调用 | 修改 `qi/eff_qi` 等资源，记录来源，通知 AI 网关 | `TANGMEN/feature/damage.c:27-93` |
| `unconcious()` / `die()` | 下一次心跳检测到负 `qi/jing` | 清关系、奖励、复起、死亡惩罚和尸体等后置流程 | `TANGMEN/inherit/char/char.c:94-101`、`TANGMEN/feature/damage.c:190-524` |

### First-principles state machine

```text
IDLE
  -> HEARTBEAT_READY
  -> TARGET_SELECTED              attack.c:clean_up_enemy/select_opponent
  -> ENEMY_LINKED                 fight_ob:双向 enemy
  -> KILL_INTENT                  kill_ob:killer/want_kills/守卫援战（可选）
  -> ROUND_SELECTED               COMBAT_D->fight
       -> GUARDING                guarding=1，仅发送守势消息
       -> QUICK_ATTACK             目标 busy 或非 living
       -> REGULAR_ATTACK            力量随机比较成功
  -> PRECHECK_REJECTED             no_fight/离房/关系失效，移除 enemy
  -> DODGED | PARRIED | HIT        do_attack 的结果码 -1/-2/>0
  -> DAMAGE_APPLIED                receive_damage("qi")
       -> WOUND_APPLIED            有武器或 random(3)==1 时 receive_wound
       -> BUSY_INTERRUPTED          命中后的 interrupt_me
       -> CONTINUE_FIGHT
       -> AUTO_DISENGAGED           无 kill 关系且 qi/jing 不足三分之一
       -> RIPOSTE_OR_QUICK          regular 失败且目标 guarding
  -> HEARTBEAT_UNCONSCIOUS/DEAD    下次心跳处理，而非同一函数直接发奖励
  -> REVIVE | DEATH_POSTPROCESSING  damage.c / COMBAT_D 后置边界
```

`fight_ob()` 只代表“敌人链接”，不代表攻击者有 PK 杀意；`kill_ob()` 才写入 `killer`，并且 `want_kills` 只接受玩家目标。相反，`do_damage()` 能在没有 `enemy` 或 `killer` 的情况下直接扣资源，因此“造成伤害”和“进入战斗”必须在新模型中分成两个命令/事件。

## Execution Flow

### 1. 心跳到一拍攻击

1. `setup()` 开启心跳并把 `next_beat` 设为 `time()+9+random(3)`（`char.c:55-64`）。
2. `heart_beat()` 首先检查 `qi < 0 || jing < 0`；living 角色调用 `unconcious()`，非 living 角色调用 `die()`，之后不再继续本拍（`char.c:94-101`）。
3. 角色有 busy 时调用 `continue_action()`，本拍不进入普通 `attack()`；没有 busy 且 living 时先处理 wimpy/自动药物，再在非组合战斗房调用 `attack()`（`char.c:112-146`）。
4. `attack()` 先 `clean_up_enemy()`：敌人不存在、离房，或已非 living 且不在 `killer` 中的对象被清掉（`attack.c:238-253`）；然后在普通敌人或战斗队伍敌人集合中以 `random(which)` 选目标（`attack.c:257-279`）。
5. `COMBAT_D->fight()` 只接受 living 的攻击者。它先根据武器/准备技能确定 mapped skill，再用一次 `random(me->query_dex()) >= 8` 决定是否具备 double attack；目标 busy 或非 living 时强制 quick，否则以 `me->query_str() > random(victim->query_str()*3/4)` 进入 regular，失败则设置 guarding（`combatd.c:1197-1250`）。
6. quick/regular 首次攻击前会确保对方加入自身 `enemy`；double attack 只有在首次调用后双方仍互相 fighting 时才发生（`combatd.c:1213-1241`）。因此一拍可能是零次、一次或两次 `do_attack()`，而不是固定一次。

### 2. 战斗关系的建立、选择与清理

#### `fight_ob()`

- 拒绝空对象、自身、已在 `enemy` 的对象；要求同一 `environment()`，且房间 `no_fight` 时目标必须有 `killer` condition（`attack.c:82-94`）。
- 要求自身 living，开启 heart beat，把目标加入自身 `enemy`，必要时让 guarder 通过 `kill_enemy()` 援战，并递归调用对方 `fight_ob(this_object())`（`attack.c:96-110`）。
- 这条路径不会写 `killer`，所以比赛、普通反击和某些技能可以只有战斗关系而没有 PK 杀意。

#### `kill_ob()`

- 重复执行同一目标时不会重复写入 id；首次写入 `killer` 并通知目标（`attack.c:145-151`）。
- 会拒绝被守护对象攻击当前守卫、拒绝 owner 对象、拒绝异房或安全房攻击（`attack.c:121-143`）。
- 遍历 `guarded` 目标，跳过无效、非 living、已在杀当前对象的守卫；按 `random(8)` 选择援战消息，然后按目标是否 `want_kill` 或是否能从师父学习决定守卫是否 `want_kill()`，最终 `gob->kill_ob(me)`（`attack.c:153-217`）。
- 最后调用 `fight_ob(ob)`；所以“杀意关系”是“战斗链接”的前置/附加状态，不是替代品。

#### 清理语义

- `remove_enemy()` 只从本对象 `enemy` 删除；`remove_killer()` 对玩家目标同时删 `want_kills`，对 killer 目标删 `killer` 并删 enemy（`attack.c:281-302`）。
- `remove_all_enemy(force)` 会请求敌方删除自身；`force=0` 时保留仍在杀自己的对象，`force=1` 清空全部（`attack.c:304-330`）。
- `do_attack()` 的房间/安全房失败会双方 `remove_enemy()`（`combatd.c:347-360`）；低资源自动脱战也会双方删除 enemy，但只有没有 `fight_team`、双方没有 kill 关系、目标 living 且资源低于三分之一时触发（`combatd.c:846-862`）。
- `damage.c:268` 的 `unconcious()` 使用 `remove_all_enemy(0)`；`die()` 末端使用 `remove_all_killer()` 和房间内 `remove_killer(me)`（`damage.c:268,478-480`）。这些是后置清理，不应在普通回合里提前模拟死亡。

### 3. `do_attack()` 普通回合的精确顺序

下列顺序是源码写入顺序，包含短路条件和临时状态；hook 内部的随机调用另列为未知扩展流。

#### 3.1 受理与动作快照

1. 先检查安全房和同房间；失败时发送阻止消息、移除双方 enemy、返回 `0`（`combatd.c:347-360`）。
2. 读取攻击者与目标的完整 dbase/temp mapping（`combatd.c:362-369`）。
3. 用武器 `skill_type` 或 `skill_prepare` 选 `attack_skill`，把 `pin` 归一为 `sword`（`combatd.c:374-391`）。
4. 调用 `me->reset_action()`；若没有 action 再重试一次，仍不是 mapping 则写系统日志并返回 `0`（`combatd.c:392-409`）。
5. 根据 `action_flag` 拼接动作文本；按 action 的 `skill_name` 或 mapped skill 写入 `temp/attack_skill_name`（`combatd.c:411-419`）。

#### 3.2 肢体、AP/DP 与第一次防守判定

1. 读取目标 `limbs`，缺失时写入只有一个默认肢体的 mapping 字段，然后执行第一次 `random(sizeof(limbs))`（`combatd.c:421-430`）。
2. 对 living 攻击者把动作的 attack/dodge/parry 写入 `temp/fight`；调用 `skill_power()` 计算 AP、DP。目标 mapped dodge 可追加 `query_effect_dodge()`，目标 busy 时 DP 除 3，最后 AP/DP 至少为 1（`combatd.c:432-457`）。
3. 第一次 AP/DP 表达式按源码顺序调用 `random(ap)`、`random(dp)`；比较成功且目标 `qi != 0` 时进入 dodge，设置 `damage=-1` 并追加 dodge message（`combatd.c:462-498`）。
4. dodge 分支内，如果任一方是 user，再执行一次 AP/DP/int 随机训练判定；满足经验门槛时可能增加目标 `combat_exp`、dodge 熟练（`combatd.c:484-497`）。这不是纯展示副作用。

#### 3.3 招架与命中

未闪避时：

1. 先执行一次可选的 AP/DP/int 训练判定，可能给攻击者潜能、攻击技能熟练，并给目标 `temp/give_potential`（`combatd.c:499-521`）。
2. 根据双方有无武器把招架 `delta` 设为 `+10` 或 `-10`，再计算 PP；目标 busy 时 PP 除 3，mapped parry 追加 `query_effect_parry()`，PP 至少为 1（`combatd.c:522-539`）。
3. 第二次防守表达式按源码顺序调用 `random(ap)`、`random(pp)`；比较成功且目标 `qi != 0` 时进入 parry，追加 parry message，设置 `damage=-2`。用户条件下可能再执行 AP/PP/int 训练判定（`combatd.c:540-576`）。
4. 未招架才命中。基础伤害来自 `temp/apply/damage` 或 `temp/apply/unarmed_damage`，并先执行 `(damage + random(damage)/2)/2`，再应用 action damage 百分比（`combatd.c:577-591`）。
5. `str`、`jianu` 狂怒、mapped force 的 `force_hit_ob()`、action force 和 `random(damage_bonus)` 依次改变 damage。force hook 可返回 string/int/mapping；mapping 的 `msg` 进入 `damage_info`，`damage` 字段进入伤害增量（`combatd.c:592-635`）。
6. `while (damage > 0)` 内按固定顺序运行防守 force `valid_fdamage()`、dodge `valid_damage()`、parry `valid_damage()`、兽甲/甲/布甲 `valid_damage()`，再运行攻击 martial `hit_ob()` 和武器或攻击者 `hit_ob()`。每个 hook 都可返回 string/int/mapping，返回后立即按类型追加消息或改变 damage；damage 小于 1 会中断后续链（`combatd.c:636-774`）。

#### 3.4 damage/wound 结算与结果副作用

1. 命中特性可先把 damage 增加 20%；随后把原始 damage 同时复制到 wounded。damage/wound 各自使用 200/400 分段压缩；目标的特性还会压低 wounded（`combatd.c:779-800`）。
2. `calc_damage()` 和 `calc_wound()` 分别叠加攻击者 gain damage/break，扣目标 gain armor 与临时 armor；玩家对玩家最终套用 damage 70%、wound 60%，非 PVP 走另一条 armor 分支，结果至少为 1（`combatd.c:802,815`、`combatd.c:2221-2255`）。
3. 先 `victim->receive_damage("qi", damage, me)`，再在有武器或 `random(3)==1` 时执行 `receive_wound("qi", wounded, me)`（`combatd.c:812-816`）。所以普通命中可能同时改变当前气和有效气；徒手 wound 的随机判定发生在 damage 已提交之后。
4. `receive_damage()`/`receive_wound()` 更新最后伤害来源；负值写入 `-1`；大伤害可能提高目标 craze；若 AI 网关对象已加载，则各自记录 damage 事件，并强制保持心跳（`damage.c:27-93`）。
5. 命中后若目标仍 busy，执行 `interrupt_me(victim, 2 + random(2))`；随后按低资源且无 kill 关系条件自动脱战，必要时调用竞赛的 `win()/lost()`（`combatd.c:846-862`）。
6. 统一替换 `$l/$w`，调用 `message_combatd(result, me, victim, damage_info, damage, action["damage_type"])`，最后执行 action 的 `post_action`（`combatd.c:832-866`）。
7. 如果这是 `TYPE_REGULAR` 且 damage 小于 1、目标处于 guarding，会再按 `random(my["dex"]) < 8` 选择目标 quick 或 riposte；quick/riposte 的 `attack_type` 会阻止再次进入这个 regular-only 反击分支（`combatd.c:868-879`）。

### 4. `do_damage()` 直接伤害路径

`do_damage()` 的签名是 `varargs string do_damage(object me, object target, mixed type, int damage, int percent, mixed final)`（`combatd.c:882`）。它接受调用方给出的伤害和百分比，不执行 `do_attack()` 的初始 AP/DP/PP 判定。

| `type` | 初始 apply/武器 | 防守链 | 命中 hook | 内力 bonus |
|---|---|---|---|---|
| `UNARMED_ATTACK=0` | `apply/unarmed_damage`，无武器 | 40% 随机机会跳过；否则 parry → dodge → armor | `me->hit_ob()` | 非远程 `jiali*damage/500` |
| `WEAPON_ATTACK=1` | `apply/damage` 与 temp weapon | 同上 | `weapon->hit_ob()` | 非远程 `jiali*damage/500` |
| `REMOTE_ATTACK=2` | apply=0，无武器 | 不进入 `type==UNARMED/WEAPON` 的防守 while | 不调用 weapon/living/object hook；只走后面的通用力量/资源结算 | `jiali*damage/350` |
| object | apply=0，object 作为 `type` | 不进入常量类型 while | `type->hit_ob()` | 按非 remote 分支处理 |

具体顺序如下：

1. weapon/unarmed 初始 apply 加上 `me->query_gain_damage()/2`；`foo_after_hit` 清零（`combatd.c:902-924`）。
2. 仅 weapon/unarmed 进入防守 while；先调用一次 `random(100)`，结果小于 40 时直接跳过 parry/dodge/armor。否则按 parry → dodge → beast/armor/cloth 的顺序调用 hook，返回类型处理与 `do_attack()` 相同（`combatd.c:926-1006`）。
3. damage 大于零时先打断目标 busy，幅度为 `4 + random(4)`；然后调用 weapon、攻击者或 object 的 `hit_ob()`（`combatd.c:1008-1025`）。
4. 若 `jiali > 0` 且 `neili >= jiali`，此路径直接扣 `my["neili"] -= jiali`。remote 用 `/350`，其他类型用 `/500`；非 remote 还会调用目标 force 的 `valid_fdamage()`，失败时回退 `valid_damage()`（`combatd.c:1027-1053`）。这与普通 `do_attack()` 把内力扣除委托给 force hook 的语义不同。
5. 追加力量比例，执行 1200/2000 分段压缩，乘调用方 `percent`；先调用 `calc_damage()`/`receive_damage()`，再对 wounded 调 `calc_wound()`/`receive_wound()`（`combatd.c:1056-1079`）。
6. `final` 可以是 closure；求值后若是字符串，按 `message:limb` 解析。`?` limb 会再次从目标 limbs 中 `random()` 选择；最后返回带 damage/wound/status 的文字。函数末尾拼接 foo 前后消息并清除全局 scratch buffer（`combatd.c:1081-1131`）。

调用面不是少数几个技能：弓在 `bow.c:179-207` 先做自己的命中 random、调用 object 型 `do_damage()`、消耗箭、启动 busy 和扣精；`cuixin.c:56-76` 使用 remote 型；`baisheng-daofa/hengsao.c:60-74` 使用 weapon 型。大量 `kungfu/skill/*` 直接调用这些入口，不能只重写心跳攻击而保留旧直伤路径。

### 5. `do_respond()` 与资源原语边界

`do_respond()` 只对调用方给出的 damage 做 200/400 压缩、percent、`calc_damage`、`receive_damage`、wound 结算，并在目标 busy 时以 `4+random(4)` 打断；它不执行 AP/DP/PP、parry/dodge/armor hook，也不写 enemy/killer（`combatd.c:1134-1183`）。

`receive_damage()` 只保证 damage 非负、类型为 `jing/qi`，设置最后伤害来源，把资源降到 `-1` 而不是直接调用死亡；`receive_wound()` 降低 `eff_*`，并在当前资源高于新有效值时同步压低当前资源（`damage.c:27-93`）。这一层是资源写入原语，不应被新的 `CombatRoundResolved` 事件误当作完整战斗结算。

## Architecture Insights

### 1. 消息是结算输出的一部分

- `do_attack()` 在 `result` 中保存动作、闪避、招架和基础伤害文本，在 `damage_info` 中保存 hook 文本；`foo_before_hit` 会插入到 result，`foo_after_hit` 会追加到 damage_info，之后统一调用 `message_combatd()`（`combatd.c:609-610,819-844,827-844`）。
- `message_combatd()` 把 `damage==0/-1/-2/>0` 映射为 MISS/闪避/招架/HP 文本，并根据攻击者、目标和同房观察者的 `env/combatd` 选择完整、简略或隐藏输出（`TANGMEN/adm/simul_efun/message.c:141-185,196-261,263-315`）。因此客户端兼容不仅是数值，还包括结果码、消息顺序、状态百分比和观察者广播。
- `do_damage()` 返回字符串，由很多技能先 `msg +=`，再自行 `message_combatd()`；它与 `do_attack()` 的“内部发送、返回 int”接口不同。适配器必须保留两类调用契约，不能把所有结果强制成一种返回形状。

### 2. busy、heart beat 与回合边界

- `start_busy()` 允许整数或 closure；整数会受旧角色特性和已有 busy 覆盖规则影响，`continue_action()` 每拍递减，`interrupt_me()` 先清 busy，再按 interrupt 阈值、how 或 closure 决定剩余 busy（`TANGMEN/feature/action.c:19-107`）。
- `fight()` 把“目标 busy”解释为攻击者强制 quick，而 `do_attack()` 又把目标 busy 的 DP/PP 降为三分之一并在命中后打断；busy 既是回合选择输入又是回合副作用。
- 直接技能常常在调用 `do_damage()` 之前/之后自己扣 `neili`、`jing` 或 `start_busy()`；新服务必须把“调用方动作成本”和“结算器资源成本”分别记录，避免重复扣除。

### 3. hook 返回值不是单一类型

普通攻击和直伤链的 force、dodge、parry、armor、martial、weapon hook 都可能返回 string、int 或 mapping。当前编排把 string 当消息、int 当 damage delta、mapping 的 `msg`/`damage` 当两者；mapping 缺键、负 delta、hook 内部直接扣资源或递归伤害都没有统一 schema。新边界应规范为 `{message, delta_damage, delta_wound, side_effects}`，同时保留原始调用顺序和整数截断。

### 4. 临时与持久对象状态

- `feature/dbase.c` 明确把 `dbase` 与 static `tmp_dbase` 分开；`query_entire_dbase()` 返回持久 mapping，`query_entire_temp_dbase()` 返回临时 mapping（`dbase.c:7-10,99-102,104-162`）。
- `attack.c` 中 `enemy`、`killer`、`want_kills`、`next_action`、`competitor` 是对象级运行态；`combatd.c` 中 `fight`、`attack_skill_name`、`guarding`、action flags 和 hook guard flags 位于 temp。`qi/eff_qi/neili/combat_exp/potential/combat/*` 则直接写 dbase mapping。
- `save()` 以 `save_object(file)` 保存角色对象（`TANGMEN/feature/save.c:3-22`），所以本拍对 dbase 的写入可能在未来保存时持久化；不能把“函数返回”当作存档事务结束，也不能把 temp enemy/busy 序列化成持久战斗事实。

## 持久字段、奖励与经济边界

| 结算阶段 | 直接观察到的字段/副作用 | 持久性与影响 | 本工作面处理 |
|---|---|---|---|
| 普通命中 | `qi`、`eff_qi`、`neili`（路径相关）、`combat_exp`/potential 训练增量、技能熟练、`temp/fight` | dbase 字段可随 save 持久；temp 随对象消失 | 保留源码证据，不改数值或随机顺序 |
| 伤害来源 | `last_damage_from/name`、`defeated_by` 后续来源、AI 网关 `record_damage` | 来源字段主要是运行态；AI 事件可能被外部观察 | 只记录边界，不改 `damage.c` |
| 昏迷 | `winner_reward()`、`remove_all_enemy(0)`、`disable_player`、随机 revive callout | `combat/DPS*`、`combat/today` 等会写 dbase；复起异步 | 不在 `do_attack()` 中提前发奖励 |
| 死亡 | `killer_reward()`、PK/善恶/经验、死亡惩罚、尸体、死保 | 涉及角色存档、组织关系、装备和房间状态 | 不改 `feature/damage.c` 或奖励区 |
| 物品 | `killer_reward()` 可能委托当前 weapon/armor；物品记录 owner/combat | 物品可能有独立保存和经济价值 | 不改 `itemd.c`/内容文件 |

当前 `combatd.c` 的奖励区明确写入 `combat/DPS*`、`combat/today`、`combat/need_punish`，并在 `killer_reward()` 中改变 `combat_exp`、`experience`、`shen`，调用 `FAMILY_D`/`LEAGUE_D`，给物品 `killer_reward()` 机会（`combatd.c:1535-1608,1610-1768`）。制造装备还会维护独立的 PK/MK、善恶分类和 owner experience（`TANGMEN/adm/daemons/itemd.c:33-87`）。

在本次检查的战斗结算区没有发现直接 `balance`/金币扣加；这只能说明当前工作面没有直接货币写入，不能证明死亡掉落、任务头颅、物品 owner 或其他经济系统没有间接价值。奖励、死亡和经济必须作为独立后置事件消费者验收，不能借“攻击命中”一次性替代。

## 普通攻击与直接伤害的明确边界

| 维度 | 普通攻击 `do_attack()` | 直接伤害 `do_damage()` | 回应 `do_respond()` |
|---|---|---|---|
| 入口 | `attack()`/`fight()` 或技能显式调用 | 技能、弓、武器、远程/特殊招式 | 反弹或回应技能 |
| 命中判定 | 动作 → AP/DP 闪避 → AP/PP 招架 | 无初始 AP/DP/PP；weapon/unarmed 有 40% 跳过防守链 | 无闪避/招架/armor hook |
| 伤害来源 | apply、动作、力量、jiali、完整 hook 链 | 调用方 raw damage + percent + 类型，有限 hook 链 | 调用方 raw damage + percent |
| 伤害标记 | `-1` 闪避、`-2` 招架、`>0` 命中 | 通常 `0/>0`，最终字符串可含 damage/wound | 直接 damage/wound |
| 肢体 | 每次先随机选 limb | 仅 final 使用 `@?` 时随机选 limb | 无 limb 选择 |
| busy | 影响 quick、DP/PP，并命中后 `2+random(2)` 打断 | 命中前 `4+random(4)` 打断 | `4+random(4)` 打断 |
| enemy/killer | 由外层关系维护；低资源可脱战，regular 失败可反击 | 不建立、不清理 enemy/killer，不触发低资源脱战 | 不建立、不清理 |
| 返回/消息 | 返回 int；函数内部 `message_combatd()` | 返回 string；调用方通常自己广播 | 返回 string |

调用方还存在接口兼容疑点：当前 `do_attack` 声明只有四个形参（`combatd.c:321`），但 `doomsword/hunranyijian.c:30`、`doomstrike/hantian.c:30`、`doomsteps/feitiantui.c:29` 等源码调用传入了额外消息参数。是否由当前 FluffOS 的 varargs 调用约定接受并忽略这些参数，尚未有隔离编译/运行证据；重写前应先做 ABI harness，而不是猜测性修复。

## 随机数调用顺序与可重放要求

### 核心调用顺序

下表只列核心文件内可直接读到的 draw；分支未进入时不发生，hook/调用方内部的 draw 不包含在“已知核心序列”中。

| 阶段 | 顺序（源码位置） | 条件/说明 |
|---|---|---|
| 目标选择 | `random(which)`（`attack.c:276`） | 多目标时先选敌人，再进入 `fight()` |
| 双击资格 | `random(me->query_dex())`（`combatd.c:1210`） | 只有 mapped askill 且结果 `>=8` 才计算 double attack |
| regular/guard | `random(victim->query_str()*3/4)`（`:1229`） | 目标非 busy 且 living；失败再 `random(sizeof(guard_msg))`（`:1248`） |
| 肢体 | `random(sizeof(limbs))`（`:430`） | 每次 `do_attack()` 开头一次 |
| dodge | `random(ap)`、`random(dp)`（`:467`） | 即使目标 qi 为 0，表达式左侧随机比较先执行；qi 条件只决定分支 |
| dodge 训练 | `random(ap)`、`random(dp)`、`random(int)`（`:486-487`） | `userp(me)||userp(victim)` 且前置比较成功时才进入 |
| parry 训练 | `random(ap)`、`random(dp)`、`random(int)`（`:508-509`） | 未 dodge 时的可选攻击技能训练 |
| parry | `random(ap)`、`random(pp)`（`:541`） | qi 非零才算真正招架 |
| parry 训练 | `random(ap)`、`random(pp)`、`random(int)`（`:561-562`） | 仅用户条件且前置比较成功 |
| 原始 damage | `random(damage)`（`:588`） | 命中分支；damage 为 0 时的 VM 行为需 harness 验证 |
| 狂怒 | `random(jianu+200)`、可能 `random(2)`、`random(300)`（`:599-604`） | 仅 craze >1000 且前置随机成功 |
| force 增量 | `random(damage_bonus)`（`:634`） | damage_bonus>0；hook 自身另有随机 |
| 暴击 | `random(150)`（`:806`） | `gain/2ap - gain/2dp >0` 才执行 |
| wound | `random(3)`（`:813`） | 有武器时短路，不调用；徒手在 damage 已提交后决定 |
| 命中打断 | `random(2)`（`:849`） | 目标 busy 且 damage>0 |
| regular 反击 | `random(my["dex"])`（`:870`） | regular 且最终 damage<1 且目标 guarding |
| direct weapon/unarmed | `random(100)`（`:928`） | `<40` 跳过 parry/dodge/armor；否则按链调用 |
| direct busy | `random(4)`（`:1010`） | damage>0 且 target busy |
| direct final limb | `random(sizeof(limbs))`（`:1101`） | final 字符串带 `@?` 才执行 |
| response busy | `random(4)`（`:1151`） | target busy 且 damage>0 |

### 隔离 RNG 流程

1. 为每个 fixture 建立 `round_id` 和独立 `RngStream(round_id, purpose, draw_index)`；不要用进程级全局 seed 代替。
2. 兼容模式按旧源码顺序消费每一次 `random(n)`，把 `n`、分支名、调用行、结果和前后状态写入 trace。短路表达式要验证“随机比较先执行、qi 条件后执行”的顺序。
3. 在相同快照、相同 hook 返回值、相同输入 trace 下重复回合，要求结果 mapping、消息片段顺序、资源 delta、enemy/killer delta 完全一致。
4. hook 和直接调用方也要作为 trace producer；例如 `bow.c` 在进入 `do_damage()` 前已经随机，`force.c:51-52,82` 在 `force_hit_ob()` 内还会随机，不能只录 `combatd.c` 的 draw。
5. 每个 branch 测试使用最短明确序列：dodge、parry、hit、busy、wound、暴击、regular 反击各自单独覆盖；再用长 trace 覆盖 double attack 和两个连续 `do_attack()`。
6. 记录“结果未知”而不是把缺少 draw 当成 0。若当前 FluffOS 对 `random(0)`、额外 varargs、mapping 遍历或 callback 异常的行为未验证，fixture 必须标记 UNKNOWN。

## Architecture Insights for rewrite

### 推荐的统一边界

- 真人命令与 AI 都只提交同一 `CombatIntent`：`attacker_id`、`target_id`、`mode`（普通/快速/直伤/回应）、skill/weapon ref、调用方 raw damage/percent（仅 direct path）、client request id。
- 权威 `CombatService` 先做 room/living/no_fight/owner/die-protect/关系 validator，再产生 `RoundStarted`；AI 不复制 AP/DP、伤害、奖励或脱战规则。
- `ResolveRound` 锁定两方快照，依次执行 action、RNG、hook adapter、damage/wound、busy/enemy delta，产生一次且仅一次 `CombatRoundResolved`。死亡/奖励由后置 `EnterUnconscious`/`ResolveDeath` 消费。
- hook adapter 记录原始返回值与规范化 delta；对 string/int/mapping 做显式 schema，保留消息顺序和 LPC 整数截断。
- 关系更新使用稳定 id，明确双向写入/删除；`enemy`、`killer`、`want_kills`、busy 和 callout 不直接当作持久事件，持久字段以版本化 dbase mapping 迁移。
- 新运行时提供 `round_id`、`rng_trace`、`action_id`、`postcondition_status`；客户端只消费消息和快照，不参与命中、奖励、死保或成长判断。

### 不能在本工作面直接改动的项

- `feature/damage.c` 的昏迷、复起、死亡、逃脱和奖励调用。
- `cmds/skill/*`、具体 `kungfu/skill/*`、武器/护具 hook 以及 `ai/*` 的内容/行为。
- `PVP_DAMAGE_SCALE=70`、`PVP_WOUND_SCALE=60`、随机调用数量/顺序、200/400/1200/2000 分段和所有奖励常数。
- `auto_fight()` 的 owner 关系疑点：`combatd.c:1258` 使用 `obj->quety_temp("owner")`，拼写是否在目标对象上被兼容、是否只在特定调用路径触发，当前无运行证据。它应作为 UNKNOWN 留给隔离 harness，而非直接改成 `query_temp()`。

本次只创建证据报告，没有对上述 LPC 源文件进行 patch；原因是当前没有可靠隔离 FluffOS 运行环境，且改动任意随机、hook 顺序或状态后置都可能改变正式行为。先完成 harness 和回放，再决定 adapter 是纯新服务、兼容 wrapper，还是极小的旧源码修补。

## 隔离验收矩阵

| ID | Fixture | 断言 | 证据等级 |
|---|---|---|---|
| C-R01 | 两个同房间 living、无 hook | `fight_ob()` 双向 enemy；离房或 no_fight 时双方清 enemy；`kill_ob()` 另写 killer/want_kills | A + B |
| C-R02 | 单一目标、固定 limbs/AP/DP | 固定 RNG 重放后 limb、dodge/parry/hit 结果及消息相同；qi=0 仍验证随机表达式 draw | A + B |
| C-R03 | 普通命中 weapon/unarmed | damage 先于 wound；有 weapon 必 wound，unarmed 按 random(3)；资源/source/AI 事件 delta 一致 | A + B |
| C-R04 | busy target | `fight()` 选择 quick；DP/PP 除 3；命中后普通攻击打断幅度为 `2+random(2)`，直伤为 `4+random(4)` | A + B |
| C-R05 | regular miss + guarding | 最终 damage<1 时按 dex RNG 选择 quick/riposte；quick/riposte 不递归触发 regular-only fallback | A + B |
| C-R06 | direct type matrix | weapon/unarmed/remote/object 分别验证 apply、40% bypass、hit hook、jiali /350 或 /500、final limb | A + B |
| C-R07 | hook return matrix | string/int/mapping、负 delta、缺键、hook 直接副作用和异常都能在 trace 中区分 | A + B |
| C-R08 | low resource/no kill | 命中后 qi/jing≤1/3 时清 enemy；任一 killer 或 fight_team 时不清；竞赛 competitor 只在该分支调用 win/lost | A + B |
| C-R09 | heartbeat boundary | receive_damage 写 -1 后同一调用不奖励；下一 heartbeat 才进入 unconcious/die；重复 revive callout 不重复后置效果 | A + B |
| C-R10 | player/AI parity | 同一 snapshot、同一 intent、同一 RNG 与 hook，玩家和 AI 产生相同权威事件；差异只在消息呈现 | B + C |
| C-R11 | varargs ABI | 4 参数与现有额外消息参数调用分别在隔离 FluffOS 编译/运行；记录额外参数是否忽略、拒绝或改变结果 | B |
| C-R12 | save/reload boundary | dbase `qi/eff_qi/neili/combat/*` 按 save/restore 规则回读；enemy/killer/busy/fight/last damage temp 不伪装为持久关系 | A + B |

## UNKNOWN 与证据等级

### 已由源码直接证明（A）

1. `fight_ob()`、`kill_ob()`、`attack()`、`fight()`、`do_attack()`、`do_damage()`、`do_respond()` 的入口和主要分支。
2. `do_attack()` 的闪避先于招架、两次独立 AP/防守随机判定、命中后 damage 先于 wound。
3. `do_damage()` 的三类常量、40% 防守链 bypass、jiali 资源路径以及 final limb 解析。
4. busy 影响目标选择/防御并在命中后触发 interrupt；低资源脱战只在没有 kill 关系和特定条件下触发。
5. `receive_damage`/`receive_wound` 的资源写入、最后来源、AI 网关通知和心跳保持。
6. 奖励、死亡和物品 owner 记录位于普通回合之后的独立路径，且会写 dbase/组织/物品状态。

### 必须离线隔离证明（B）

1. FluffOS 对 `random(0)`、表达式求值顺序、mapping key 顺序和 varargs 额外参数的实际行为。
2. 具体 skill/force/armor/weapon hook 的返回 mapping 缺键、异常、重入和内部随机如何影响完整回合。
3. `receive_damage()` 后心跳、call_out、对象析构和 AI gateway 观察的时序；尤其是同一拍是否可能被外层再次调用。
4. `message_combatd()` 在不同 `env/combatd` 和观察者组合下的完整文本，以及直接技能自行广播时是否重复展示。
5. PVP/PVE、shadow、safe room、die-protect 与 direct `do_damage()` 组合入口的覆盖矩阵。

### 当前禁止或需正式迁移窗口补证（C）

1. 正式服真实角色、真实档案、跨重启存档和实际客户端文本契约。
2. 奖励、门派/联盟、尸体、任务头颅和经济闭环在真实部署中的最终价值。
3. 任何基于现有 bug（例如 `quety_temp`）的行为是否已经被历史客户端/内容依赖。

## Key Files

| 文件 | 角色 | 重要性 |
|---|---|---|
| `TANGMEN/feature/attack.c` | enemy/killer/want-kill、目标选择、动作入口 | 关系状态机 |
| `TANGMEN/adm/daemons/combatd.c` | AP/DP/PP、hook、伤害/wound、直接伤害、后置奖励 | 结算权威 |
| `TANGMEN/inherit/char/char.c` | heart beat、busy 与攻击调度 | 回合时钟 |
| `TANGMEN/feature/action.c` | busy、continue、interrupt | 动作边界 |
| `TANGMEN/feature/damage.c` | resource primitive、昏迷、复起、死亡 | 结算后的状态迁移 |
| `TANGMEN/adm/simul_efun/message.c` | combat text/status/observer routing | 客户端输出契约 |
| `TANGMEN/include/combat.h` | type/result 常量 | API 兼容 |
| `TANGMEN/adm/daemons/itemd.c` | 物品击杀与 owner 统计 | 经济/物品耦合 |

## Dependencies

- **运行时**：FluffOS/MudOS 的 heart beat、call_out、random、object/environment/living、LPC mapping、closure 和 varargs 调用语义。
- **内部模块**：`COMBAT_D`、角色 `F_ATTACK/F_ACTION/F_DAMAGE`、`SKILL_D`、武器/护具对象、`AI_GATEWAY_DAEMON`、`CHAR_D`、`FAMILY_D`、`LEAGUE_D`、消息 simul-efun。
- **外部契约**：客户端消费战斗文本和 HP 状态；保存系统消费 dbase mapping；物品、任务、组织系统消费击杀/尸体/owner 元数据。

## Recommendations for New Development

1. 先在离线 FluffOS harness 中实现只读 fixture、注入 RNG、hook spy、消息 sink 和 dbase/temp snapshot；通过 C-R01～C-R12 后再确定是否迁移 authority。
2. 用一个 `CombatIntent` 入口统一真人与 AI；不要在 AI 层复制 AP/DP、damage/wound、奖励、die-protect 或 auto-disengage。
3. 把 `StartCombat`、`ResolveRound`、`ApplyDamage`、`EnterUnconscious`、`ResolveDeath` 分成可重放事件；每个 round 只允许一次提交，并把 `action_id/round_id/rng_trace` 写入验证输出。
4. 保留旧 LPC wrapper 的两类返回契约：普通 `do_attack()` 的内部广播/int 结果和直伤 `do_damage()/do_respond()` 的 string 结果；新服务内部使用规范化结果，但在边界恢复旧消息和整数截断。
5. 不在本工作面修复 `quety_temp`、额外 varargs、奖励/经济或随机常数。先给 UNKNOWN 设计隔离断言，再通过版本化 adapter 或明确迁移策略处理。

## 当前状态

本报告完成的是原生战斗回合与攻击结算工作面的源码证据、调用边界、随机流清单和隔离验收设计；`combatd.c`、`attack.c`、`damage.c`、技能/AI、奖励、经济和正式运行时均未被本报告重写。它不代表 TANGMEN 全系统整体重写完成。

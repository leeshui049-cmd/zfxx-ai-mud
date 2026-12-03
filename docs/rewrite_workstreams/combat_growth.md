# TANGMEN 战斗与成长域重写勘探报告

> **勘探日期**：2026-11-20　|　**对象**：`.\TANGMEN`（FluffOS/LPC，旧源码按 GB18030 读取）  
> **证据边界**：本报告只做源码静态追踪，没有登录真实角色、输入游戏命令、读取账号/角色档案、启动或停止服务、编译部署，也没有把 `build/lpc` 镜像或旧报告当作当前行为证明。报告给出可落地的重写边界，但不把战斗/成长域的盘点宣称为全系统重写完成。

## Exploration: 战斗与成长域

### Entry Points

| 入口 | 触发方式 | 进入的权威路径 |
|---|---|---|
| `TANGMEN/inherit/char/char.c:55-64` | 角色 `setup()` | 开启心跳、`CHAR_D->setup_char()`，建立资源与动作初态 |
| `TANGMEN/inherit/char/char.c:77-146` | FluffOS `heart_beat()` | 先处理 `qi/jing` 下溢，再处理 HUD、自动命令、CD、逃跑、NPC scan、攻击 |
| `TANGMEN/feature/attack.c:81-110` | `fight_ob()` | 建立双向 `enemy`，同房间/安全房/存活门槛，递归让对手加入敌人 |
| `TANGMEN/feature/attack.c:112-219` | `kill_ob()` | 写入 `killer`/`want_kills`，拉入守卫援战，最终进入 `fight_ob()` |
| `TANGMEN/feature/attack.c:470-485` | 心跳 `attack()` | 清理敌人、随机选对手、调用 `COMBAT_D->fight()` |
| `TANGMEN/adm/daemons/combatd.c:1187-1251` | `COMBAT_D->fight()` | 选择 quick/regular、守势、随机双击，调用 `do_attack()` |
| `TANGMEN/adm/daemons/combatd.c:321-879` | `do_attack()` | 技能/动作/AP/DP、闪避、招架、特殊钩子、伤害与创伤、脱战 |
| `TANGMEN/adm/daemons/combatd.c:882-1132` | 远程或特殊伤害 | `do_damage()`，处理装备/内功/力量/百分比、伤害与创伤 |
| `TANGMEN/feature/damage.c:190-336` | `unconcious()`/`revive()` | 清敌人、记录最后伤害来源、资源归零、异步复起 |
| `TANGMEN/feature/damage.c:338-531` | `die()` | 傀儡替死、逃脱、奖励、死亡惩罚、尸体、鬼魂/重载/死保 |
| `TANGMEN/cmds/skill/learn.c:61-238` | `learn` | 师徒/门派/前置检查，潜能扣除，批量 `improve_skill()` |
| `TANGMEN/cmds/skill/practice.c:53-135` | `practice` | enable 基础技能，委托具体技能的 `practice_skill()` |
| `TANGMEN/cmds/skill/study.c:52-190` | `study` | 书籍配置、悟性与实战经验门槛、精消耗、异步续做 |
| `TANGMEN/cmds/skill/research.c:57-247` | `research` | 180 级以上非 knowledge 技能的关联技能研究 |
| `TANGMEN/cmds/skill/exercise.c:9-209` | `exercise/dazuo` | 四拍忙碌动作、消耗气、内力熟练与上限增长 |
| `TANGMEN/cmds/skill/respirate.c:44-160` | `respirate/tuna` | 精转精力、忙碌、精力上限增长 |
| `TANGMEN/feature/condition.c:80-178` | 每个长心跳 | 按 condition daemon 更新持续效果、CD/PCD、抑制恢复标志 |

### Execution Flow

#### 1. 心跳调度与资源恢复

1. `setup()` 把角色置为有心跳，`next_beat = time() + 9 + random(3)`；因此持续效果、恢复、保存的长拍不是固定 10 秒，而是约 9–11 秒（`TANGMEN/inherit/char/char.c:55-64,164-190`）。
2. 每个短拍先检查 `qi < 0 || jing < 0`：活着者进入 `unconcious()`，非 living 者进入 `die()`；`receive_damage()` 本身只把下溢资源置为 `-1`，死亡/昏迷转移由下一拍完成（`TANGMEN/inherit/char/char.c:77-101`、`TANGMEN/feature/damage.c:27-56`）。
3. 然后依次运行 HUD、`auto_cmd()`、`update_cd()`；忙碌者推进动作，否则 living 角色检查 wimpy、自动药物并攻击；NPC 还会 `scan()`（`TANGMEN/inherit/char/char.c:103-152`）。
4. 长拍在 `update_condition()` 之后才调用 `heal_up()`；condition 返回 `CND_NO_HEAL_UP` 时该拍跳过恢复（`TANGMEN/inherit/char/char.c:164-202`、`TANGMEN/feature/condition.c:80-141`）。玩家约每 5 分钟保存一次，饥饿 condition 在交互玩家食物或水耗尽且不在 chat room 时首次挂载（`TANGMEN/inherit/char/char.c:204-239`）。
5. `heal_up()` 对 living 角色 scale=1、昏迷玩家 scale=4、NPC scale=8；每次可扣 food/water，精恢复 `(con + max_jingli/10)/scale`，忙碌时不恢复气；气恢复 `(con*2 + max_neili/20)/scale`；有效气/精每拍最多 +1；精力、内力分别按 `con + force/6`、`con*2 + force/3` 恢复（`TANGMEN/feature/damage.c:537-645`）。玩家缺水/缺食会在不同阶段提前停止恢复，而 NPC 不受相同玩家资源门槛约束。

#### 2. 战斗建立与一轮攻击

状态机的当前语义可以压缩为：

```text
IDLE
  -> ENEMY_LINKED (fight_ob：同房间、非安全房或目标有 killer、双方 living)
  -> KILL_INTENT  (kill_ob：killer/want_kills、守卫援战)
  -> ROUND_READY  (心跳 attack -> COMBAT_D->fight)
  -> GUARDING | QUICK/REGULAR_ATTACK
  -> DODGED | PARRIED | HIT
  -> DAMAGE_AND_WOUND -> CONTINUE_FIGHT | DISENGAGED
  -> UNCONSCIOUS -> REVIVING -> ACTIVE
  -> DEAD -> REWARD/PENALTY -> GHOST/RESET/NPC_DESTRUCT
```

- `fight_ob()` 只负责双向敌人链；`kill_ob()` 另外写杀意并让守卫参与。`clean_up_enemy()` 删除离房、失效或不再需要的对象；组合战斗房会改用房间提供的队伍敌人（`TANGMEN/feature/attack.c:81-110,112-219,238-330`）。
- `reset_action()` 由武器类型或 `skill_prepare` 选攻击类型，再按 `skill_map` 选择具体动作 daemon；攻击时把动作的 attack/dodge/parry 写入临时 `fight` mapping（`TANGMEN/feature/attack.c:423-468`、`TANGMEN/adm/daemons/combatd.c:374-439`）。
- `COMBAT_D->fight()` 在目标忙碌/昏迷时强制 quick；否则用力量随机比较决定 regular attack 或进入 guarding。满足技能的 `double_attack()`、两手准备或 dex 随机门槛时可能同一拍再打一次（`TANGMEN/adm/daemons/combatd.c:1187-1251`）。
- `skill_power()` 将 raw/effective 技能、`apply`、映射技能、`fight` 修正、力量/身法与 `valid_power(combat_exp)` 合并；500 级以上立方计算分段不同，技能等级低于 1 时退化为实战经验与属性公式（`TANGMEN/adm/daemons/combatd.c:240-319`）。这部分是重写中必须保持整数截断顺序的纯规则函数。

#### 3. 闪避、招架、命中、伤害与特殊钩子

`do_attack()` 的一次同步计算顺序如下（随机调用次数与顺序本身是兼容性的一部分）：

1. 在目标 `limbs` 中随机选肢体；目标忙碌时 DP 先除以 3；映射 dodge 可追加技能 daemon 的效果（`TANGMEN/adm/daemons/combatd.c:421-457`）。
2. 第一次 `random(ap)+ap/2 < random(dp)+dp/3` 且目标 `qi != 0` 时判定闪避，伤害标记为 `-1`；玩家/NPC 交互在特定实战经验条件下会给防守方 combat_exp 与 dodge 熟练（`TANGMEN/adm/daemons/combatd.c:462-498`）。
3. 未闪避时再次用 AP 与 DP 比较，成功则可能给低经验攻击方潜能、攻击技能熟练，并给目标 `give_potential`；然后按武器有无对 parry 加减 10，目标忙碌时 PP 除以 3，映射 parry 再加技能效果（`TANGMEN/adm/daemons/combatd.c:499-539`）。
4. 第二次 AP/PP 判定成功时为招架，伤害标记 `-2`；部分玩家/NPC 条件下会给防守方 combat_exp 与招架熟练（`TANGMEN/adm/daemons/combatd.c:540-576`）。
5. 命中基础伤害从武器/徒手临时 `apply/damage` 或 `apply/unarmed_damage` 得到，加入随机项、动作 damage 百分比、力量、`jianu` 狂怒与 `jiali` 内功钩子；动作 force 再按百分比放大（`TANGMEN/adm/daemons/combatd.c:577-635`）。
6. 防守方 force、dodge、parry、兽甲/甲/布甲的 `valid_fdamage`/`valid_damage`，攻击方映射 martial 的 `hit_ob()`，最后武器或攻击者的 `hit_ob()` 可以返回文字、整数或 mapping，分别追加消息、改写伤害或两者兼有（`TANGMEN/adm/daemons/combatd.c:636-774`）。
7. 命中后角色特性先调伤害；damage/wound 各自做 200/400 分段压缩。`calc_damage()`/`calc_wound()` 加 attacker 的 gain damage/break，再减防守方 gain armor 与临时 armor；玩家对玩家最终分别乘 70%/60%，非 PVP 不同地处理护甲；两者至少为 1（`TANGMEN/adm/daemons/combatd.c:779-825,2221-2255`）。
8. 同一次命中先 `receive_damage("qi", damage, me)`，再在有武器或 `random(3)==1` 时 `receive_wound("qi", wounded, me)`；所以一轮可以同时削当前气与有效气。命中会打断目标忙碌，并且在双方没有 kill 关系、资源低于三分之一时自动脱战（`TANGMEN/adm/daemons/combatd.c:812-816,846-879`）。
9. `do_damage()` 是另一条直接伤害路径：先叠加装备/增益，按 40% 随机机会跳过一次防守链，再跑 parry/dodge/armor/weapon/force 钩子；`jiali` 消耗内力，非远程 bonus 比例为 `jiali * damage / 500`，最后按力量分段、百分比、`calc_damage` 与 `calc_wound` 结算（`TANGMEN/adm/daemons/combatd.c:882-1132`）。重写不能只复刻 `do_attack()` 而遗漏此入口。

#### 4. 条件、毒、饥饿与 CD

- `conditions` 是角色 feature 中的 mapping；`apply_condition()` 会覆盖同名条件、记录交互玩家的 id/name 并强制开启心跳，`update_condition()` 按 mapping key 逐个调用 daemon，返回值不含 `CND_CONTINUE` 就删除，`CND_NO_HEAL_UP` 会抑制恢复；源码注释明确说持续 condition 会被保存（`TANGMEN/feature/condition.c:6-10,49-178`）。条件计算顺序依赖 mapping keys，静态上没有显式优先级。
- 毒素基类把 payload 规范为 `level/remain/id/name/duration`，混毒取较高 level、合并 remain；每次根据 `jing_damage()`/`qi_damage()` 计算 damage，并在非 living 且 raw qi/jing 不足时直接 `die()`；正常 tick 同时扣 damage 与半量 wound，按免疫和 force 减少 remain（`TANGMEN/inherit/condition/poison.c:22-32,49-130,282-408`）。独立条件也可能绕过基类，例如 `snake_poison.c:46-68` 直接对 qi/jing 各做 damage/wound。
- `hunger.c` 在 duration≥2 尝试自动寻找食物/饮水；duration≥13 对 qi/eff_qi 各施 5 点 damage/wound 后结束；特定 VIP/低龄分支补满资源（`TANGMEN/kungfu/condition/hunger.c:8-99`）。`killer.c` 只递减 duration，到期公告后结束（`TANGMEN/kungfu/condition/killer.c:7-18`）。
- `skill_cd` 每长拍减一，归零删除；`skill_pcd/num` 先减到零再删（`TANGMEN/feature/condition.c:257-286`）。这些是持久 dbase 字段，不是短期 action busy。

#### 5. 昏迷、复起、死亡、奖励与尸体

1. `unconcious()` 先处理竞赛输赢、打断忙碌、`run_override()` 与安全出口房；从最后伤害来源或 condition applyer 推导 `defeated_by`，若资源下溢调用 `winner_reward()`，清敌人、禁用角色、清除 `sleeped`，把 qi/jing 设 0，并用 `call_out("revive", random(100-con)+30)` 异步复起（`TANGMEN/feature/damage.c:190-296`）。
2. `revive()` 迁移出角色容器环境、移除 `disable_type`、恢复可行动状态、清 `defeated_by`/last damage，并公告复起；它本身不自动清全部 conditions（`TANGMEN/feature/damage.c:298-336`）。
3. `die()` 会优先处理 immortal、安全出口和 `tishen kuilei`；直接死亡可先发 `winner_reward()`，随后 `player_escape()` 检查低经验 PK 逃脱；正常路径调用 `killer_reward()`，增加 `combat/dietimes`（傀儡不增加），创建尸体，玩家进入鬼魂/死亡房并设置 2 小时 `die_protect`，NPC 则按 `resetroom/load_time` 重载或析构（`TANGMEN/feature/damage.c:338-531`）。
4. `winner_reward()` 只对玩家且确实 `want_kill` 的昏迷者记录 DPS/善恶分类和当日 PK 次数，不直接给予 combat_exp；超过每日/对同一人的限制会写 `combat/need_punish`（`TANGMEN/adm/daemons/combatd.c:1535-1608`）。
5. `killer_reward()` 先解析傀儡 owner，给低 combat_exp 杀手最多 `win_exp=1`，满足门槛再 `improve_experience(1+random(5))`，并调整 `shen`；武器的 `killer_reward()` 还会累计物品 combat 记录。击杀玩家时更新 PKS/WPK、调用 `FAMILY_D->family_kill()`、`LEAGUE_D->league_kill()`，非自愿 PK 可挂 900 秒起的 `killer` condition（`TANGMEN/adm/daemons/combatd.c:1610-1768`）。
6. 玩家死亡分支会清 condition、清 vendetta，并按 combat_exp<800000、傀儡替死、普通死亡分支处理 `combat/last_die`；普通死亡还扣 shen 10%、combat_exp 2%、weiwang 10%、score 10%，执行技能死亡惩罚并让已装备制造装备损失 20 durability（`TANGMEN/adm/daemons/combatd.c:1770-2007`、`TANGMEN/feature/itemmake.c:601-612`）。
7. `CHAR_D->make_corpse()` 创建 `/clone/misc/corpse`；尸体保存 owner、是否玩家、defeated_by、killed_by、assist 等元数据，非玩家尸体把物品移入尸体并有 4% 缺物牌概率；尸体 120 秒后 decay 并析构（`TANGMEN/adm/daemons/chard.c:66-89`、`TANGMEN/clone/misc/corpse.c:104-128,150-248`）。
8. `die_protect()` 只在 user-vs-user、非 `in_pkd` 时检查，接受 hit/kill/ansuan/touxi 等入口；`last_dead + duration > time()+7200` 时阻止攻击，但攻击者在检查前会被删除 `die_protect`（`TANGMEN/clone/user/user.c:614-713`）。这是源码门槛，不代表所有 condition/特殊伤害入口已经运行验证。

#### 6. 成长与学习状态机

```text
RESOURCE_READY
  -> LEARN (teacher/master/precondition/potential)
  -> PRACTICE (enable + base skill > target)
  -> STUDY (book/literate/exp/prerequisite/jing)
  -> RESEARCH (skill >= 180, non-knowledge, potential)
  -> EXERCISE (force enabled, qi + jing threshold, four busy steps)
  -> RESPIRATE (age/force/qi/jing, jing -> jingli)
  -> HEARTBEAT_RECOVERY / SAVE
```

- **学习**：`learn.c` 的 teacher、门派、拜师、`no_teach`、master skill 和 betrayer 检查在 `:61-161`；times 为 1–30000、可用潜能为 `potential-learned_points`。当前 `jing_cost=0`，学生每次不扣精但每次 `learned_points+1`，最多即时 800 次，余量通过 `call_out` 续做（`:162-238`）。教师仍会按 `jing_cost/5+1` 受一次精伤，因此零成本并非双方都无副作用。
- **练习**：必须 enable 基础技能且基础等级高于目标，调用目标 skill daemon 的 `practice_skill()`；默认收益 `skill_basic/5+1`，practice room 与 `db_exp` 加倍率，无统一资源扣除（`practice.c:53-135`）。
- **读书**：书籍给 `skill/name/exp_required/jing_cost/difficulty/need/min_skill/max_skill`；精成本为 `max(10,(book jing_cost*20+difficulty-int)/20)`，每批最多 100 次，消耗精并按 `literate/10+1` `improve_skill()`，余量异步续做（`study.c:52-190`）。
- **研究**：非 knowledge 且等级至少 180，上限为 `400 + zhuanshi*50`；关联技能、悟性、难度、房间倍率、随机/特殊 id 分支共同决定 improve，当前 `jing_cost=0`，每次 `improve_skill((improve-1)/2)` 并 `learned_points+1`，最多 30000 次异步续做（`research.c:57-247`）。
- **打坐**：需 force 已 enable、qi 足够、jing≥60%、无战斗/禁打坐；四个 busy 步骤完成后内力收益 `force/5 + random(9) + exercise_cost`，force 熟练 `random(8)+8`，扣 qi；当前内力达到 `2*max_neili` 时，按 `query_neili_limit()` 或特定 linji 里程碑提高 max_neili（`exercise.c:9-64,100-209`）。
- **吐纳**：默认精成本 `max_jing*2/5` 最低 10，要求 qi≥70%；按 force 计算带随机的 jingli_gain，把精转精力；达到 `2*max_jingli` 后按当前上限提高 max_jingli，动作可被打断且有 auto call_out（`respirate.c:44-160`）。
- **技能核心**：`skills/learned/skill_map/skill_prepare/wprepare` 是非 static mapping，会随对象保存；effective 技能叠加 temp apply、映射技能、装备/经脉修正（`TANGMEN/feature/skill.c:1-22,148-186`）。combat/poison/martial 技能受 `lvl^3/10 <= combat_exp`，熟练按 `(level+1)^2` 阈值升级，死亡时 combat_exp≥337500 对每个技能扣 learned、可能降级并清 map/prepare（`:188-217,258-358`）。

### Architecture Insights

- **当前分层**：`inherit/char` 是心跳编排层；`feature/attack|damage|condition|skill|action` 是角色 mixin；`COMBAT_D/CHAR_D/ITEM_D/FAMILY_D/LEAGUE_D` 是跨对象策略/结算 daemon；`cmds/skill/*` 是命令适配层；具体武器、内功、技能、condition、NPC 类是插件钩子层。
- **权威规则分散**：同一“伤害”同时由 `do_attack()`、`do_damage()`、condition、技能 `valid_damage/valid_fdamage/hit_ob`、武器 `hit_ob`、角色 override 影响。重写应把纯计算与钩子编排分开，AI 和真人只提交同一 `CombatIntent`，不能另做一套 AI 伤害公式。
- **事件/忙碌边界**：`start_busy()` 可存整数或函数，`continue_action()` 每拍推进并在中断回调中清理（`TANGMEN/feature/action.c:19-118`）；学习/读书/研究/打坐/吐纳以及 `revive` 使用 `call_out`。规则事务必须显式带 `action_id`、`round_id`、`resume_at`，避免重复续做。
- **持久与临时双库**：`F_DBASE` 的 `dbase` 持久、`tmp_dbase` static 临时（`TANGMEN/feature/dbase.c:5-10,20-40,99-162`）。临时 owner、busy、fight、last damage、动作等不能直接当作跨重启事实；但 `conditions`、skill mappings、cooldown、装备 autoload 字段位于可保存对象状态中，不能按“战斗结束即清”处理。
- **插件返回类型不统一**：技能/装备钩子可返回 string/int/mapping；重写适配器应先规范为 `{message, delta_damage, delta_wound, flags}`，同时保留原始消息顺序与整数截断。
- **影子对象会改变权威入口**：`TANGMEN/shadow/telnet.c:47-105` 拒绝 fight/hit/kill/ansuan/touxi，吞掉 receive_damage/receive_wound、关闭心跳并吞掉 unconcious/die。任何重写若只看角色本体，会错误地把远程 telnet shadow 视为可战斗实体。
- **AI/玩家统一边界**：建议 AI 仅生成 `Intent`（攻击、守势、逃跑、学习、训练），由同一 `CombatService/GrowthService` 验证身份、资源、房间、冷却、接受攻击和奖励；不要在 `aistated.c` 或客户端层复制规则。

### Key Files

| 文件 | 角色 | 重要性 |
|---|---|---|
| `TANGMEN/inherit/char/char.c` | 心跳、自动战斗、长拍恢复、玩家保存 | 调度时序根 |
| `TANGMEN/feature/attack.c` | enemy/killer/want-kill、动作选择、攻击入口 | 战斗关系状态 |
| `TANGMEN/adm/daemons/combatd.c` | AP/DP/PP、damage/wound、奖励/惩罚、逃脱 | 主要权威规则 |
| `TANGMEN/feature/damage.c` | 资源扣除、昏迷、复起、死亡、恢复 | 生命与死亡状态机 |
| `TANGMEN/feature/condition.c` | condition、CD、PCD | 持续效果/定时器边界 |
| `TANGMEN/inherit/condition/poison.c` | 毒 payload、伤害、免疫、驱毒 | 特殊效果基类 |
| `TANGMEN/kungfu/condition/hunger.c`、`killer.c` | 饥饿与 PK 后续状态 | 资源/社会惩罚 |
| `TANGMEN/feature/skill.c` | 技能映射、熟练、死亡技能惩罚 | 成长核心 |
| `TANGMEN/cmds/skill/learn.c`、`practice.c`、`study.c`、`research.c` | 学、练、读、研 | 成长命令与异步续做 |
| `TANGMEN/cmds/skill/exercise.c`、`respirate.c` | 内力/精力成长 | 忙碌资源事务 |
| `TANGMEN/clone/user/user.c` | 玩家存档、上限、PVP 接受与死保 | 玩家边界 |
| `TANGMEN/inherit/char/npc.c` | NPC attitude/scan/自疗 | NPC 差异 |
| `TANGMEN/inherit/char/fighter.c` | 训练型 not_living fighter | 复制属性/技能、截断上限 |
| `TANGMEN/feature/itemmake.c`、`TANGMEN/adm/daemons/itemd.c` | 制造装备成长、击杀记录、耐久 | 物品耦合 |
| `TANGMEN/adm/daemons/chard.c`、`TANGMEN/clone/misc/corpse.c` | 尸体生成、掉落、衰败 | 死亡后世界状态 |
| `TANGMEN/adm/daemons/familyd.c`、`leagued.c` | 门派/联盟 fame/hatred | 社会经济后果 |
| `TANGMEN/feature/dbase.c`、`save.c`、`autoload.c` | 保存/恢复边界 | 兼容迁移基础 |
| `TANGMEN/shadow/telnet.c` | 远程影子拦截 | 特殊实体语义 |

### Dependencies

- **运行时**：FluffOS/MudOS 的 `heart_beat`、`call_out`、`random`、`save_object/restore_object`、object shadow、`living/environment` 与 LPC mapping/closure 语义。
- **内部 daemon**：`COMBAT_D`、`CHAR_D`、`ITEM_D`、`FAMILY_D`、`LEAGUE_D`、`UPDATE_D`、`CONDITION_D`、`SKILL_D`、`CHANNEL_D`、`TOP_D`、`AI_GATEWAY_D`、`DEATH_ROOM`。
- **外部行为契约**：客户端依赖战斗文本/HUD 状态消息；装备、任务和尸体依赖 `owner_id/defeated_by/killed_by/assist`；存档依赖 `DATA_DIR/user/<首字节>/<id>`（`TANGMEN/clone/user/user.c:112-121`），而不是仅依赖运行时对象。
- **物品/任务交叉点**：`itemmake.c:418-459,487-510` 保存/恢复制造装备的 combat/owner/magic/consistence 并把击杀奖励委托 `ITEM_D`；`TANGMEN/adm/daemons/questd.c:704-715` 要求交付物必须是 corpse/head 且 `owner_id` 与任务目标一致，`TANGMEN/clone/questob/letter.c:197-216` 会按 `head.owner_id == killed_id` 消耗头颅；尸体/头颅元数据不能在重写中删除而不做迁移。

## 持久字段、临时字段与经济后果

| 主题 | 关键字段/对象 | 生命周期与后果 | 证据 |
|---|---|---|---|
| 生命 | `qi/jing/eff_qi/eff_jing/max_qi/max_jing` | `receive_damage` 可能置 `-1`；wound 降 eff；heartbeat 触发昏迷/死亡；恢复和尸体/死保改变可行动状态 | `feature/damage.c:27-143`、`char.c:77-101` |
| 内力/精力 | `neili/max_neili/jingli/max_jingli` | jiali/技能/学习/打坐/吐纳消费；exercise/respirate 到 2 倍门槛后上限增长 | `user.c:387-511`、`exercise.c:146-198`、`respirate.c:93-146` |
| 成长 | `combat_exp/experience/learned_experience/potential/learned_points` | 学习用潜能余额；击杀给少量实战/经验；死亡清未用经验并按条件扣潜能 | `user.c:513-575`、`combatd.c:1653-1701,1908-1931` |
| 技能 | `skills/learned/skill_map/skill_prepare/wprepare` | 映射影响攻击与有效技能；死亡可能降级并清 map/prepare | `feature/skill.c:1-22,188-217` |
| 战斗统计 | `combat/DPS*`、`combat/PKS/WPK/MKS/WPK_*`、`combat/today`、`combat/need_punish`、`combat/last_die`、`combat/dietimes` | 影响排行榜、惩罚 daemon、score 展示、装备血统/魔器记录；`dietimes` 为死亡次数 | `combatd.c:1535-1608,1610-1768`、`damage.c:462-508` |
| 社会声望 | `shen/score/weiwang/vendetta/*`、family/league daemon mapping | 击杀、死亡、同门/同盟杀、hatred 会改变善恶与组织 fame；可能触发追杀/任务后果 | `combatd.c:1675-1701,1908-1921`、`familyd.c:340-468`、`leagued.c:149-291` |
| 持续效果 | `conditions`、`cond_applyer` | 可保存；按长拍更新；毒/疾病/饥饿可损资源、阻断恢复或直接死亡 | `feature/condition.c:6-10,74-178`、`inherit/condition/poison.c:322-408` |
| CD | `skill_cd`、`skill_pcd` | 长拍递减并持久写入，可能跨重载保留 | `feature/condition.c:257-286` |
| 死保 | `die_protect/last_dead/duration` | 死亡写入当前时间与 7200 秒；PVP 接受入口受保护，PK 场绕过 | `damage.c:500-509`、`user.c:684-713` |
| 物品 | autoload 数组、制造装备 `combat/owner/magic/consistence` | 保存时扫描背包并按文件重建；死亡普通装备耐久 -20，武器击杀记录与 owner map 会变化 | `feature/autoload.c:7-97`、`itemmake.c:418-459,601-612` |
| 短期状态 | `tmp_dbase` 中 owner、enemy、busy、fight、last_damage、pending、动作标志 | static，不应直接迁移为跨重启事实；但战斗/异步事务必须有可恢复标识 | `feature/dbase.c:7-8,104-162` |

### 旧报告与当前源码的差异

1. **死亡潜能不是“丢一半”**：`combatd.c:1923-1925` 的有效结果为 `potential = learned_points + 30% * (old_potential - learned_points)`，即未用潜能损失约 70%，且只在 `combat_exp > 800000` 且有未用潜能时发生。
2. **死亡经验不是“丢一半”**：`combatd.c:1927-1929` 把 `experience` 直接压回 `learned_experience`，未用实战经验全部清零。
3. **实战经验上限疑似实现缺陷已确认**：`user.c:527-550` 定义了 `query_experience_limit()`，但 `user.c:567-575` 的 `improve_experience()` 实际调用 `query_potential_limit()`；重写须先定义兼容策略，再决定是否修复。
4. **命中会同时生成 damage/wound**：`combatd.c:812-816` 与 `damage.c:27-92` 明确存在当前气和有效气的双重结算；旧报告“未覆盖公式”不能再作为缺口结论。
5. **PVP 缩放是源码事实**：`combatd.c:2221-2255` 明确为 damage 70%、wound 60%，但各种技能/装备 hook 的最终实际值仍需隔离运行验证。
6. **死保门槛已能静态解释**：`user.c:684-707` 覆盖主要接受攻击入口，但特殊 condition、shadow、直接 `do_damage()` 仍需矩阵验证，不能把静态门槛当全路径证明。
7. **统计字段存在命名不一致风险**：`winner_reward()` 写 `combat/today` mapping（`combatd.c:1571-1607`），`player_escape()` 却读取 `combat/which_day` 与顶层 `total_count`（`combatd.c:1384-1386`）；这应作为迁移前缺陷/兼容观察项，而非擅自统一。

## 可实施领域模型与规则交易建议

### 1. 聚合与状态

- **CharacterAggregate**：持久 `Vitals`、`Growth`、`Skills`、`Reputation`、`Conditions`、`Cooldowns`、`DeathProtection`、`InventoryRefs`；临时运行上下文只保留 session id、busy action、敌人引用和 last damage 引用。
- **CombatSessionAggregate**：参与者、房间/安全规则、敌人/杀意关系、round sequence、attack intent、选中技能/武器/肢体、RNG seed、结果与撤销原因。每轮只允许一个 `round_id` 提交。
- **ConditionAggregate**：`condition_id -> payload + applied_by + next_tick`；把毒/疾病/饥饿的特殊规则实现为策略，但用同一 tick 事务。
- **ItemAggregate**：制造装备 owner experience、combat counters、magic、consistence、autoload descriptor；不能把物品击杀记录当作角色统计的副本。
- **OrganizationLedger**：门派/联盟 fame、hatred、同门/同盟杀规则与公告；让 `family_kill/league_kill` 变成可审计事件消费者。
- **DeathEpisode**：defeated_by、killer、assist、reason、death branch（unconscious/kuilei/normal/escape）、corpse id、penalty version、protection expiry。

### 2. 规则交易（事务）

1. `StartCombat`：校验同房间、`no_fight`、living、owner/guard、PVP die-protect、shadow；写双向 `CombatLinkCreated`，禁止只写一侧。
2. `ResolveRound`：锁定两方快照；以注入的 RNG stream 按“选动作→AP/DP→闪避→AP/PP→hook 链→damage/wound”顺序计算；产生一组原子 delta 和 `CombatRoundResolved`。AI 与真人仅在此交易前提交 intent。
3. `TickCondition`：读取条件 payload 与 applyer，执行 damage/wound/状态标志，更新 remain/duration，返回 `CND_NO_HEAL_UP`，再由同一心跳事务决定是否恢复。
4. `EnterUnconscious` / `Revive`：保存 defeated_by、最后伤害、禁用状态、resume_at；复起幂等，重复 call_out 不能重复奖励。
5. `ResolveDeath`：按 direct/kuilei/player escape/normal 分支只选择一次；`RewardKiller`、`ApplyDeathPenalty`、`CreateCorpse`、`SetDeathProtection` 以 death episode id 去重。
6. `TrainSkill`：把 learn/practice/study/research/exercise/respirate 统一成带 `action_id` 的成长交易；显式记录资源消耗、熟练增量、上限检查、pending/resume。当前 `jing_cost=0` 的 learn/research 先以兼容配置表达，不能在迁移时隐式改成扣精。

### 3. 必须保持的兼容不变量

- `qi <= eff_qi <= max_qi + gain_qi`、`jing <= eff_jing <= max_jing`；`receive_damage` 下溢仍由 heartbeat 进入状态迁移，不能让新服务提前发奖励。
- 同一 round 只能结算一次；winner reward 只能在 `want_kill` 的昏迷/死亡语义触发；killer reward 只能在死亡 episode 正常提交后触发。
- 插件 hook 的字符串消息、整数 delta、mapping delta 要保持原顺序与整数截断；未知 hook 失败要有可观测 dead-letter，不得静默吞掉伤害。
- `dbase` 与 `tmp_dbase` 映射边界保留；可保存字段迁移必须逐字段双写/回读，临时对象引用要转成稳定 id。
- 所有随机性由 `RngStream(round_id, purpose, draw_index)` 托管，保留旧 random 调用数量/顺序的兼容模式，同时提供可重放日志。
- 所有 AI/真人输入经过相同 validator；客户端只消费消息/快照，不得决定命中、奖励、死保或成长结果。

## 隔离角色验收矩阵

> 使用全新、不可接触生产档案的隔离 fixture；只在离线 FluffOS harness 或规则纯函数测试中注入 RNG/时间，不登录真人角色。每项同时记录 before/after dbase、temp、事件日志和客户端消息。

| ID | 隔离场景 | 关键控制 | 预期验收断言 | 证据等级 |
|---|---|---|---|---|
| C-01 | 两个同房间 living 角色进入普通战斗 | 固定 AP/DP、无 hook | 双向 enemy；一拍只生成一个 round；离房后双方敌人清理 | A：源码 + 纯规则测试 |
| C-02 | 闪避、招架、命中三分支各 1000 次 | 注入 RNG 序列，分别覆盖两次判定 | dodge=-1、parry=-2、hit 才能生成 damage；随机调用顺序可重放 | B：需运行 harness |
| C-03 | 命中 damage/wound | weapon/no weapon、固定 calc_damage/wound | 有武器必 wound；徒手约 1/3 机会；damage 先于 wound | A/B |
| C-04 | PVP 与 PVE 对照 | 同一 raw damage/armor | PVP damage=70%、wound=60% 分支；PVE 不套 PVP 缩放 | A：公式 |
| C-05 | busy/guard/riposte | 目标 busy、攻击 regular | DP/PP 降至三分之一；regular 低伤害可触发 quick/riposte | A/B |
| C-06 | safe room 与 `killer` | 一组无 killer、一组有 killer | 无 killer 在 no_fight 阻断；目标带 killer 才可按现有例外进入 | A/B |
| C-07 | 低经验 PK 逃脱 | player fixture `<150000`、killer want_kill | 只在当天计数门槛允许时逃脱；清关系、挂 killer、移动到 `shiroom24`、qi/jing=0 | A/B |
| C-08 | 普通死亡 `<800000` | 固定 killer、无 kuilei | clear condition、last_die、corpse、dietimes、ghost/death room、die_protect 写入；不走高经验惩罚块 | A/B |
| C-09 | 高经验普通死亡 `>800000` | 有未用 potential/experience 与技能 | shen/exp/weiwang/score 扣减；potential 只剩 30% 未用；experience 回 learned_experience；skill death penalty | A：源码；B：运行 |
| C-10 | kuilei 替死 | 物品计数为 1 | 物品消耗、`kuilei_used` 标记、走 kuilei reward/消息，不增加 dietimes，不生成尸体，移动到 wumiao | A/B |
| C-11 | condition tick | poison/hunger/killer/illness payload | condition 更新、remain/duration、CND_NO_HEAL_UP、资源损失和到期清除与旧顺序一致 | A/B |
| C-12 | revive 重入 | 两个相同 call_out、昏迷期间再受伤 | 只复起一次；defeated_by/last_damage 清理一次；不会重复 winner reward | B：需运行 harness |
| G-01 | learn 0 精成本 | teacher/player、times=1/800/801 | 潜能余额每次 + learned_points；学生不扣精，教师扣 1；801 通过 call_out 续做 | A/B |
| G-02 | practice | base skill > target、练功房/db_exp 开关 | 收益基准、1.2 倍/2 倍倍率正确；skill daemon 返回 0 时停止 | A/B |
| G-03 | study | 书籍 cost/difficulty/prereq/min/max | 精成本公式、最多 100/异步续做、literate 增量和边界正确 | A/B |
| G-04 | research | level 179/180/400+zhuanshi*50 | 门槛与上限、关联技能排序、jing_cost=0、learned_points 增量正确 | A/B |
| G-05 | exercise | qi/jing 阈值、busy 中断、2×max_neili | 四步完成、qi 扣除、force 熟练、max_neili 上限与里程碑正确 | A/B |
| G-06 | respirate | age/force/qi 阈值、精不足、中断 | jing→jingli、到 2×max_jingli 时按 current limit 增长、resume 不重复扣精 | A/B |
| P-01 | save/restore | dbase 与 temp 各放同名测试字段 | `conditions/skills/cooldown/autoload` 按保存契约回读；owner/enemy/busy 等 temp 不伪装为持久关系 | A：源码；B：离线存档 harness |
| P-02 | item death coupling | 制造武器、owner map、consistence=20 | killer reward 更新 item combat/owner；普通死亡耐久 -20 并可 unequip；尸体/任务元数据不丢 | A/B |
| P-03 | shadow/telnet | 对本体与 telnet shadow 各发相同 intent | shadow 拒绝 fight/hit/kill、吞 damage/wound/die，不能绕过新的权威服务 | A：源码；B：运行 |
| P-04 | AI/player parity | 同一快照、同一 intent、同一 RNG | 两个入口事件与最终 dbase 完全相同；仅消息渲染可不同 | B/C：集成前置 |
| P-05 | 统计字段兼容 | `combat/today` 与 `combat/which_day/total_count` 同时造数 | 明确旧字段读写兼容，不擅自合并；PK 限制和逃脱结果可回放 | B：需迁移 harness |

**证据等级定义**：A=当前源码直接可证明；B=需离线隔离运行/回放才能证明时序、随机和 hook；C=依赖真实部署/客户端/历史档案，当前禁止执行，必须在灰度前补证。

## 关键事实与未知项清单

### 已确认事实（A）

1. 战斗有两个伤害入口：`do_attack()` 和 `do_damage()`，且双方都可调用技能/武器/防具 hook。
2. `do_attack()` 先闪避再招架，且两次 AP/防御随机判定不是一次复用结果。
3. 命中可同时扣 qi 与 eff_qi；`receive_damage` 与 `receive_wound` 的下限/封顶逻辑不同。
4. PVP damage/wound 常数为 70%/60%，并在 `calc_damage/calc_wound` 中处理 armor/gain。
5. 低 qi/jing 的自动脱战只在没有 kill 关系的路径生效。
6. `unconcious()` 通过随机 call_out 复起；`die()` 通过 `COMBAT_D->killer_reward()` 处理奖励/惩罚。
7. 玩家高经验死亡扣多个社会/成长字段，并会触发技能和制造装备耐久惩罚。
8. `conditions`、技能 mapping、CD 与 autoload 处于保存对象状态；`tmp_dbase` 是 static 临时映射。
9. NPC 可 scan、自疗、自动打坐；fighter 是 `not_living`，昏迷和死亡直接析构。
10. telnet shadow 明确吞掉战斗、伤害、心跳、昏迷和死亡入口。
11. 制造装备有独立 owner experience、击杀阵营统计和最多 12 个 owner 的保留逻辑（`itemd.c:33-87`）。
12. family/league kill 只对玩家-玩家生效，且同门/同盟和 hatred/fame 分支不同（`familyd.c:340-468`、`leagued.c:149-291`）。

### 未知或必须隔离验证项（B/C）

1. 具体 FluffOS 版本对 mapping key 遍历顺序、`save_object` 对 condition payload/closure 的序列化细节。
2. 所有技能/武器/防具 hook 的实际返回 mapping 是否包含负伤害、消息空值或再次触发伤害；静态代码只能确认接口形状。
3. `run_override("unconcious"/"die")` 的所有实现是否改变默认奖励/尸体路径。
4. 远程 `do_damage()`、condition 直接 `die()` 与 `die_protect` 接受入口是否完全一致。
5. `combat/today` 与 `combat/which_day/total_count` 的历史兼容数据到底由哪一版本写入。
6. `improve_experience()` 使用 potential limit 是故意兼容规则还是实现缺陷；直接修复会改变升级/奖励经济。
7. condition tick、heal、CD 的相同长拍内观测顺序在真实心跳上的消息与资源差异。
8. `random(100-con)+30` 在 con≥100 的边界行为及 revive call_out 被析构/重连时的取消语义。
9. 死亡时 autoload 装备、owner item 和尸体移动的具体 inventory 顺序；任务是否在尸体 decay 前完成读取。
10. AI gateway 记录死亡事件与新规则事务的去重键是否已有外部消费者（本报告未改 AI 文件）。
11. 客户端是否依赖特定损伤文本、HUD `ZJCHARHP` 或 `last_die` 字段的精确顺序。
12. `build/lpc` 与 `TANGMEN` 当前部署版本是否漂移；本轮没有把镜像当作权威，也没有编译/部署校验。
13. `die_protect()` 的条件是 `last_dead + duration > time()+7200`，而死亡写入的 `duration` 也是 7200 秒（`damage.c:506-508`、`user.c:700-705`）；在普通同刻写入下严格大于关系看起来不会成立，是否另有字段/时间来源使死保生效必须用隔离 fixture 验证。

## Recommendations for New Development

1. **先建兼容内核，再拆旧入口**：实现 `CharacterState`/`CombatSession`/`Condition`/`GrowthAction` 的纯规则层和旧 LPC adapter；旧命令、AI intent、客户端消息都调用同一 service。
2. **把每次结算变成可重放事务**：保存 `episode_id/round_id/action_id/rng_draws/rule_version`，对伤害、奖励、惩罚、条件 tick、成长批次写不可变事件，再投影回旧字段。
3. **采用双写而非字段重命名**：保留 `combat/today`、`combat/which_day`、`total_count` 等旧路径的读写兼容，先在 shadow projection 比对，确认历史档案后再收敛。
4. **显式区分持久与临时**：稳定 id 替代 object 引用；busy/call_out 在重启时转为可恢复 action 或安全取消；不把 `tmp_dbase` 中状态直接写入玩家存档。
5. **隔离插件随机与副作用**：将 `valid_damage`、`hit_ob`、condition daemon、family/league reward 包成 adapter；保留 string/int/mapping 返回顺序，并给异常 hook 发送 dead-letter/审计事件。
6. **先冻结规则缺陷清单**：至少单独评审 `improve_experience` 上限、`combat/today`/`combat/which_day` 统计分裂、零 `jing_cost` 学习/研究、condition 顺序、telnet shadow 语义，全部通过兼容开关迁移，不在一次重写中默默修正。
7. **先做离线回放，再做灰度**：由 C-01–C-12/G-01–G-06/P-01–P-05 生成固定 fixture、随机种子和 dbase 快照；先比较事件/字段，再比较客户端文本/HUD，最后才允许隔离服实测。
8. **验收指标**：核心场景事件序列 100% 一致；资源/奖励字段 delta 与旧实现逐字段一致；固定 RNG 下 round 可重放；save/restore 后持久字段 hash 一致；AI 与真人同 intent 的规则结果 100% 一致；未观测 hook/外部依赖必须列为 C 证据并阻止全量切换。
9. **失败恢复与回滚**：每个规则版本以 feature flag 选择旧/新投影；保留旧存档原始字节和事件 offset；任何 round/reward/death 事务失败时只回滚本事务，重放未提交事件；客户端继续收到旧消息协议。不要删除旧字段或旧路径，直至迁移审计完成。
10. **整体范围声明**：本报告只覆盖战斗/成长域与其直接任务、物品、尸体、组织、客户端状态耦合；它是统一整体重写的输入，不是对 `ai/mcp_server.py`、`ai/mud_client.py`、`aistated.c` 或全系统其他域的完成声明。

# TANGMEN 战斗—伤害—延迟效果—死亡奖励源码审计（只读）

> **审计日期**：2026-11-20（Asia/Shanghai）  
> **工作面**：`adm/daemons/combatd.c`、战斗命令/受击入口、`feature/attack.c` 的 fight 状态、busy/condition/call_out、昏迷/死亡/复活、尸体/掉落、经验与 PK 奖励、AI 观察和保存边界。  
> **交付状态**：本轮只读审计；没有改动 LPC、`build`、共享源码或其他报告。LPC 源码按 GB18030 读取，本文为 UTF-8。  
> **分支标识**：`MODIFIED_BRANCH: combat_delayed_effects_audit`；`changed field: command→relation→resolution→effect_timer→death_reward→observation`。

## 0. 证据等级与执行边界

- **OBSERVED**：文件字节、源码行、静态扫描结果或本轮命令原样结果直接可见。
- **DERIVED**：只由已观察到的顺序/字段推出的必然边界；仍不等同于运行结果。
- **INFERRED**：合理的运行时推测，必须用隔离 driver/角色复核。
- **UNKNOWN**：当前源码或本轮静态命令无法决定的行为；不把它当作“兼容”或“已完成”。

本轮先重新检查实际文件，随后只执行离线读取/扫描。当前没有运行中的 FluffOS/TANGMEN driver 进程；没有启动 `tangmen.exe`、没有登录角色、没有触碰正式服务/真实档案。因此 call_out、heart beat、driver 的异常、对象析构、save_object、AI socket 事件排序都保留 `UNKNOWN`。

### 0.1 本轮现场命令记录（只读）

| 命令 | literal result / exit |
|---|---|
| `Get-ChildItem -Force .` | 观察到 `TANGMEN`、`build`、`docs`、`ai`；exit `0` |
| `Get-Process \| Where-Object {$_.ProcessName -match '(?i)fluff\|mud\|driver\|tangmen'}` | 无匹配输出；exit `0`。这不是“服务器不可运行”证明，只表示本轮未观察到进程 |
| GB18030-aware active-source scanner（排除 `backup/bak/bad/dump/log/temp/fluffos64/UU` 及 `.bak-*`） | `active_c_files=8185`；`start_death=1`、`call_out=867`、`start_call_out=121`、`receive_damage=801`、`receive_wound=223`、`do_attack=172`、`do_damage=171`、`do_respond=5`、`killer_reward=6`、`winner_reward=3`、`affect_by=37`、`update_condition=38`；exit `0`。这些是 regex 命中，不是编译器调用图 |
| `py -m unittest build.tests.test_build_lpc -q` | `Ran 17 tests in 0.248s`；`OK (skipped=1)`；exit `0`。这是构建编码/部署单测，不是战斗运行验收；未以此宣称 combat 完成 |
| `Get-FileHash -Algorithm SHA256`（核心文件） | 见下表；exit `0` |

核心源文件基线 SHA-256（本轮未写回）：

| 文件 | SHA-256 |
|---|---|
| `TANGMEN/adm/daemons/combatd.c` | `B479A897B2F4716EE36BA84EFE4DD87BFC71F029400A16C39801DE8251BC85DB` |
| `TANGMEN/feature/attack.c` | `2AB57418E7443E10B68B7A6208CD93F606C55CB473D2D1D4D03E7AA2E05CD056` |
| `TANGMEN/feature/damage.c` | `394F245B63CD3DDA5B36235603C55F27E9838069B9900D2EF62848960887825B` |
| `TANGMEN/inherit/char/char.c` | `3754245B2F364C769062BB2BDEB427495F35E90B977E2F55400DD00200A085D2` |
| `TANGMEN/feature/action.c` | `603B25E416822AFB37C144F11837F0682F4BB08601D2214357F0ECAA5C0F001C` |
| `TANGMEN/feature/condition.c` | `50FACA081521F79E02A3AAEEF7CB9DB7A9CFF4A93683C1D11C6DA047C8369508` |
| `TANGMEN/inherit/condition/poison.c` | `E12FF5BDD52531BE6C1941B0CF7501D4E8E670A71D7B110B29122B8AF78C6AD0` |
| `TANGMEN/adm/daemons/aigatewayd.c` | `32DAEA14F14DA0939F64966FEB079F7472ABDDAFAE78D59DDD040235F9A8511A` |
| `TANGMEN/adm/daemons/aistated.c` | `01BE37B99D36BB04B297E2B3160259F13D561A50F490D3D23379D3311D969D60` |

静态扫描的关键 literal 结果：`start_death=['feature\\damage.c:497'] total=1`；活动源码中没有 `start_death` 定义命中（定义数 `0`）。这只证明源码面存在调用/缺定义，不证明 FluffOS 的运行时 method resolution 结果。

## 1. 权威数据流和事务边界

```text
玩家命令 / AI force_me
  -> present()/同房/accept_* 权限门
  -> enemy、killer、want_kills、fight_team 运行态
  -> heart_beat.attack() / COMBAT_D->fight()
  -> do_attack() 或 do_damage()/do_respond()
  -> calc_damage()/calc_wound()
  -> receive_damage()/receive_wound() 写 qi/jing/eff_*，记录来源、AI damage
  -> 下一次 heart_beat 检查负 qi/jing
       -> unconcious() -> winner_reward() + disable + revive call_out
       -> die() -> player_escape/kuilei/killer_reward/惩罚/尸体/ghost/NPC 重载
  -> AI death/room/snapshot、autosave、登录恢复
```

**DERIVED 事务边界**：`receive_damage()` 只是资源写入原语，不是 death 事务；`do_attack()`、`do_damage()`、condition tick、death reward 之间没有共同的稳定 round/death id。新的重写必须把“资源改变”“进入昏迷”“死亡提交”“奖励提交”“观察事件”分开，并允许旧消息契约继续投影。

### 1.1 入口和状态表

| 阶段 | OBSERVED 源位置 | 事实与边界 |
|---|---|---|
| 普通 `fight` | `cmds/std/fight.c:7-64` | 检查 `no_fight`、同房 `present`、`is_character`、owner、重复 fighting、living、攻击者 qi≥30%；可说话目标要 `accept_fight`，成功后双方 `fight_ob`；不会自动写 `killer` |
| `hit` | `cmds/std/hit.c:7-68` | 检查安全房、living、owner/self、用户年龄/实战经验、wizard；`accept_hit` 后攻击者先 `fight_ob`，可说话目标 `want_kill`+`fight_ob`，NPC 目标走 `kill_ob` |
| `kill` | `cmds/std/kill.c:7-81` | 检查角色/尸体、self/team、用户年龄/exp、safe room、wizard、低 qi；`accept_kill` 后用户对用户可写 `want_kill`，然后 `kill_ob`。**没有 living 目标检查**：非 living 角色会留下杀意但其 `fight_ob` 自身会拒绝，属于兼容缺口候选 |
| `touxi` | `cmds/std/touxi.c:6-82` | 检查安全房、目标、busy/年龄/wizard/competition；用户先 `want_kill`，写 `kill_ob`，按随机实战经验执行 1 或 3 次 `do_attack`，攻击者 busy(3)，最后目标 `kill_ob` |
| 远程 `ansuan` | `cmds/std/ansuan.c:71-238` | 先解析 exit/load 房间、校验两端 `no_fight/owner_build`、target/guard/busy/战斗/精力；`accept_ansuan` 后把攻击者移到目标房，直接 `do_attack`，目标可能反击或攻击者返回旧房；最后攻击者扣 jing 50。移动事件和命中事件不是一个事务 |
| 宠物 `attack` | `cmds/std/attack.c:7-45` | 训练门槛和 jing 成本后，只令 owned object `fight_ob`；宠物本身在 heart beat 结算 |
| 怒气/夫妻技能 | `cmds/skill/crattack.c:10-129,131-211`、`cmds/skill/spattack.c:18-210` | 先检查战斗、busy、资源，再连续调用 `do_attack`；`spattack` 可异房直接打（remote path）或同房交错打，调用者负责成本/busy，不由统一结算器扣 |
| 自动敌意 | `feature/attack.c:490-554`、`combatd.c:1253-1370` | `init()` 只在对象进入房间时尝试 `auto_fight`；`auto_fight` 将 `looking_for_trouble=1` 后用 0 秒 `call_out` 延迟 `start_hatred/aggressive/...`，回调期间对象/房间可变化 |

### 1.2 enemy、killer、want_kills 的实际分离

`feature/attack.c:9-17` 把 `killer`/`want_kills` 作为字符串数组，把 `enemy`、`next_action`、`competitor` 作为对象/运行态；`fight_ob():81-110` 要求同环境和 living 自身，双向递归建 enemy；`kill_ob():112-219` 先写 `killer` id、通知目标、处理 guarder，再调用 `fight_ob()`。因此：

1. **OBSERVED**：`fight_ob` 不等于杀意；`do_damage`/`do_respond` 甚至不建 enemy/killer。伤害与进入战斗必须是两个事件。
2. **OBSERVED**：`want_kill()` 只接受 `playerp(ob)`（`attack.c:221-236`）；NPC/AI 的 kill 关系可能只有 killer，没有 want_kills。
3. **OBSERVED**：`remove_enemy()` 只改单方；`remove_killer()` 对玩家额外删除 want_kills；`remove_all_enemy(0)` 保留仍在杀自己的关系（`attack.c:281-354`）。
4. **INFERRED**：对象断线、移动、ghost 或被 destruct 时，数组可能短时保留旧对象；`clean_up_enemy()`（`238-253`）只在攻击者下一次选择目标时清理，不能作为即时一致性提交点。
5. `auto_fight` 的 `start_berserk/hatred/vendetta/aggressive` 在 `!me/!obj/!living(me)` 时直接返回；这些返回发生在清除 `looking_for_trouble` 之前（`combatd.c:1267-1276,1301-1309,1331-1340,1352-1361`）。**DERIVED**：对象在 0 秒 callout 前死亡或目标析构时，`looking_for_trouble` 可能永久保持 1，后续自动敌意被卡住；需隔离复现。
6. `start_hatred` 的 owner 保护行是 `obj->quety_temp("owner")`（`combatd.c:1258` 同路径附近有同类 owner 判断）。这是源码拼写/ABI 行为，不能在重写中无证据归一化；`UNKNOWN`。

## 2. 普通回合、直接伤害和受击状态

### 2.1 `heart_beat` 是死亡边界而非即时结算

`inherit/char/char.c:77-101` 每拍先检查 `qi<0 || jing<0`，living 走 `unconcious()`，非 living 走 `die()`，处理后本拍返回；`char.c:112-146` 有 busy 就 `continue_action()`，无 busy 且 living 才 wimpy/自动药物/`attack()`；`char.c:164-202` 还按约 9–11 秒窗口处理 condition、heal、NPC 心跳停止；`char.c:208-218` 玩家 living 时约每 5 分钟 autosave。

`feature/damage.c:27-93` 的 `receive_damage`/`receive_wound`：

- 只接受 `jing/qi`，负 damage 直接 error；资源下溢写成 `-1`，不会在该函数内调用 `die`/`unconcious`；始终 `set_heart_beat(1)`。
- 更新 `last_damage_from/name`（静态对象/字符串指针），大伤害会 `improve_craze`；如果 gateway 已加载，`record_damage` 入队。
- wound 先减 `eff_*`，若当前资源高于新有效值再把当前值压到有效值；所以一击可能先改当前 qi、再改 eff_qi，或 condition tick 同拍连写多次。

**DERIVED**：同一“命中”可能在下一个心跳前被多个 direct/hook/condition 再次写资源；没有 `round_id` 或 compare-and-set 保护。两个同拍攻击的先后由 driver 调度而非源码事务锁决定，**UNKNOWN**。

### 2.2 `COMBAT_D->fight` / `do_attack` 精确顺序

- `fight():1187-1251` 只先检查攻击者 living；从 weapon/prepare 选择 skill，用 `random(dex)>=8` 决定 double attack；目标 busy 或非 living 强制 `TYPE_QUICK`，否则以 `str > random(victim_str*3/4)` 进入 `TYPE_REGULAR`，失败进入 guarding。双击要求两边仍互相 fighting。
- `do_attack():321-360` 先安全房/同房门；随后快照双方完整 dbase/temp（`362-369`），重置 action（`392-419`），选 limb（`424-430`），设置临时 fight action（`432-439`）。
- AP/DP/dodge：`441-498`；busy 将 DP 除 3；短路比较消费 `random(ap)`/`random(dp)`；目标 qi 非零才接受 dodge；dodge/parry 分支有用户条件下的 combat_exp、potential、skill 熟练副作用。
- PP/parry：`499-576`；武器差值、busy、mapped skill effect 影响 PP；命中结果码为 `-1` dodge、`-2` parry。
- 命中：`577-635` 从 `apply/damage` 或 `apply/unarmed_damage` 算 raw damage，随机压缩、action 百分比、str/jianu/jiali/force hook；`636-774` 依次执行 victim force/dodge/parry/兽甲/armor/cloth，再攻击 martial/weapon/living hook。hook 返回可以是 string/int/mapping，链按顺序立即改变 damage 或消息。
- 资源提交：`779-817` 做 200/400 分段、character 特殊加成、`calc_damage`、`receive_damage`，随后按 weapon 或 `random(3)==1` 决定 wound；消息和 `post_action` 在 `832-866`。
- 命中后低资源脱战：`846-862` 读取的是早先快照 `your` 的 qi/jing/max 值，不是刚 `receive_damage` 后重新 query 的值。**DERIVED**：本次命中把目标打到三分之一以下时，自动 `remove_enemy` 可能延后一拍或不发生；需 fixture 对比快照值与 live query。
- `TYPE_REGULAR` 未命中且目标 guarding 时，`868-879` 递归 quick/riposte；递归没有独立事务 id，且会嵌套广播/副作用。

### 2.3 direct 与 respond 不是普通攻击的子集

| 入口 | 源位置 | 关键事实 |
|---|---|---|
| `do_damage` | `combatd.c:882-1132` | 调用方给 `type/raw damage/percent/final`；weapon/unarmed 有 40% `random(100)<40` 跳过 parry/dodge/armor，remote/object 不进同一防守链；busy 以 `4+random(4)` 打断；jiali 直接扣 `neili`（remote `/350`，其余 `/500`）；最后 `calc_damage`/damage/wound |
| `do_respond` | `combatd.c:1134-1183` | 只做传入 damage 的压缩、percent、calc、resource、wound 和 busy 打断；不做 AP/DP/PP、hook、防守链、enemy/killer |
| 多数技能 | `clone/weapon/bow.c:179-207`、`kungfu/skill/*` | 当前活动源码有大量 `do_damage`（scanner 命中 171 次，含定义/调用），不能只重写 heartbeat 普通拳脚；弓、远程、object hook 还各自有随机/成本/消耗 |

**OBSERVED/UNKNOWN ABI 缺口**：`do_attack` 声明为 4 个形参（`combatd.c:321`），但 `kungfu/skill/doomsteps/feitiantui.c:29`、`doomstrike/hantian.c:30`、`doomsword/hunranyijian.c:30` 等调用带额外消息参数；`kungfu/skill/kuihua-shengong.c:370` 传入 `attack_type=3`。当前没有隔离 FluffOS 编译/运行证据，不能假定额外参数被忽略或 `3` 等价某模式。

### 2.4 直接资源写入的可观察后果

`receive_damage`/`receive_wound` 通过 gateway 只在角色已绑定时 `record_damage`（`aigatewayd.c:1395-1409`）；未绑定、断线或 daemon 未加载时没有同一队列事件。`receive_heal`/`receive_curing` 也复用 damage 事件，客户端不能仅靠 `damage` 名称判断伤害/治疗。

## 3. 延迟效果、busy、condition 和 callback 审计

### 3.1 busy 不是单纯“冷却秒数”

`feature/action.c:19-45`：整数 busy 在已有整数 busy 时覆盖规则不同（更小的新值会被忽略，`add_busy` 则累加），function busy 与整数 busy 冲突会 error；`continue_action():50-70` 每心跳递减/执行 closure；`interrupt_me():72-107` 先清 busy，再依据 interrupt 阈值和 `how` 恢复减后的 busy；`start_call_out():109-118` 把 closure 交给 `call_out("eval_function")`，普通对象还会再次 bind 到 owner。

**DERIVED**：busy 同时是回合输入、命中副作用、命令权限门、closure 状态机和中断状态；若新服务只保存 `busy_ticks` 而不保存 `busy_kind/interrupt/generation`，会把“忙碌未完成”误判为“冷却结束”。busy、callout 不在普通 dbase schema 中，重启/换对象的保留性为 `UNKNOWN`。

### 3.2 condition 的真实计时模型

`feature/condition.c:74-142` 在心跳的较慢窗口调用 condition daemon 的 `update_condition`；缺失 daemon 会记录 `condition.err` 并清掉 condition，daemon 自己抛错没有 catch；`apply_condition():144-178` 同名 key 直接覆盖，申请者只在 user `this_player()` 时记录 id/name；`affect_by():240-254` 立即交给 daemon；`update_cd():257-285` 另以每拍递减 `skill_cd/skill_pcd`。

`inherit/condition/poison.c:117-131,322-409`：poison 以 `{level, remain, id, name, duration}` 进入/合并 condition；tick 同时对 jing/qi 做 damage+wound，`remain` 逐拍递减，必要时 `set_temp("die_reason")` 后调用 `die()`；否则 re-apply condition 并返回 `CND_NO_HEAL_UP|CND_CONTINUE`。这不是一次 CombatRound，而是后续独立的 `EffectTick`。

### 3.3 combatd/weapon/skill callback 清单

| ID | 源位置 / delay | OBSERVED 行为 | 需验证的丢失/重复边界 |
|---|---|---|---|
| `T-01` 自动敌意 | `combatd.c:1261-1264`，0 秒 `call_out` | 先写 `looking_for_trouble=1` 再异步 `start_*`；回调检查 object/living/env | 回调前死亡、目标断线、移动或析构时 flag 是否卡死；同一事件是否重复排队，当前 UNKNOWN |
| `T-02` 武器追击 | `adm/daemons/itemd.c:878-962`，0 秒 `start_call_out` | `weapon_hit_ob` 可能安排 `continue_attack`; 回调仅检查对象、victim living、`me->is_fighting(victim)`，循环最多 `times` 次 `do_attack` | 没有 environment 相等检查；敌人数组未及时清理时可能跨房继续；weapon/target/destruct 时 driver callback 行为 UNKNOWN |
| `T-03` 中毒防守提示 | `combatd.c:2010-2210`，15 秒 `start_call_out` | `has_announce/defense1..3` marker 防同类重复提示；第一个 callback `clear_announce()`（`2213-2219`）删除整个 mapping | 同一 15 秒内多个毒源共享 marker，首个 callback 会清掉全部提示状态；断线/析构/重载是否移除 callback UNKNOWN |
| `T-04` 昏迷复起 | `damage.c:268-296`，`random(100-con)+30`；`revive():298-336` 先 `remove_call_out("revive")` | 先清 enemy、disable、qi/jing=0，再随机挂 revive；revive 移到顶层环境、清 disable/busy block、清 defeated_by/last_damage（quiet 分支不同） | `con>100`、重复挂 callout、driver 的 remove 语义、复起期间再次受击/死亡、重启丢 callback 均 UNKNOWN |
| `T-05` 死亡石像阶段 | `d/death/npc/wgargoyle.c:41-69`、`bgargoyle.c:43-70`，首次 10 秒、后续 5 秒 | 每次 `init` 都可排 `death_stage`; ghost 才讲阶段，末段 `reincarnate()`、move wumiao、写 startroom | 无 callout handle/generation；多次进入会多排；白石像 `init` 未限制 `previous_object` 必须 user；ghost 在中途断线/换房/重启时为 UNKNOWN |
| `T-06` 统一增益 | `cmds/skill/burning.c:16-42` | temp marker `burning` + apply/attack 增量，延时回调减回；无 remove_call_out/handle | logout/destruct/death/reload 后回调是否丢失，重入和旧增量是否泄漏 UNKNOWN |
| `T-07` 目标 debuff | `kungfu/skill/damo-jian/qingxin.c:38-86`、`pixie-jian/kuihua.c:167-183` | 直接修改目标 temp apply，再由目标/攻击者对象安排 callback；marker 只在部分技能防重入 | callback owner 与 target 可不同；攻击者退出后目标 debuff 可能无回滚，需隔离对象生命周期测试 |
| `T-08` 吸功状态 | `kungfu/skill/xixing-dafa/suck.c:72-111`，20 秒 callback | `sucked` marker 仅防再次施放；成功/失败都排 `del_sucked` | 回调丢失会永久锁定；对象重载后 marker 与 callback 是否一致 UNKNOWN |
| `T-09` poison tick | `condition.c:80-139`、`poison.c:322-409` | 非 call_out，依赖 heart beat；条件 mapping 会 re-apply，自身可能把 `die_reason` 写入再 `die()` | 服务器重启、存档条件回读、daemon 缺失/异常、死亡与同拍 tick 顺序 UNKNOWN |

**关键静态缺口**：这些 callback 都没有统一 `timer_id`、`effect_instance_id`、角色状态代数、预期 owner/target 稳定 id 或提交状态；“重启丢失/重复/过期回调”不能靠旧 temp marker 可靠判定。

## 4. 昏迷、死亡、复活、奖励、尸体和掉落

### 4.1 `unconcious()`

`feature/damage.c:190-296` 顺序如下：

1. 非 living 直接返回；immortal 保护直接返回；competition 先判输赢；打断 busy；`run_override("unconcious")` 可完全接管。
2. `out_room` 用户分支把 qi/jing/eff_* 保底为 1，调用 room `no_die`，移动到 `out_room` 后直接返回；它发生在 `remove_all_enemy`、disable、revive callout 之前。
3. 否则从 `last_damage_from` 或 condition applyer 推导 `defeated_by`，owner/owner_id 会换算到 owner；若 qi/jing 下溢，调用 `COMBAT_D->winner_reward`；玩家 want_kill 时记录 defeat/hatred。
4. `remove_all_enemy(0)`、清 prompt、disable、清 sleep/riding、qi/jing=0；挂随机 revive callout；`announce("unconcious")`；通知 `UPDATE_D`。

**DERIVED**：winner reward 发生在 disable 前；正常受伤下“同一函数未死亡”是事实，下一心跳才转死亡。`out_room` 分支不执行普通脱战/复起路径，玩家移动后是否还保留旧敌人由 room/后续心跳决定，需隔离。

### 4.2 `revive()`

`damage.c:298-336` 先 `remove_call_out("revive")`，把角色移至最外层环境，删除 `disable_type`、清 `block_msg/all`、enable、写 prompt、从 defeated_by 的 defeat list 移除；非 quiet 才清 defeated_by、公告并清 last_damage。它没有统一 `revive_id` 或“已提交”标记。

### 4.3 `die()` 主路径和缺失方法

`feature/damage.c:338-524`：

- 先清 sleep/competition/busy；immortal 和 `run_override("die")` 可退出；`out_room` 保底并 return。
- 若有 `tishen kuilei`，先扣物品并写 temp `kuilei_used=1`/持久计数；再推导 killer、记录 defeater；非 living 角色会 `revive(1)`，living 的 direct die 立即 `winner_reward`。
- 生成 die reason 后先 `player_escape(killer, me)`（`combatd.c:1372-1506`）；成功则清条件/关系、移 `shiroom24`、revive、资源复位、挂 killer 900 秒并 return，后面的 killer reward/尸体/ghost 均不执行。
- 正常路径公告 dead/kuilei，写 temp my_killer，调用 `COMBAT_D->killer_reward(killer, me)`（`combatd.c:1610-1768`）；然后通知 update/destruct，傀儡以外 `combat/dietimes +=1`，傀儡以外创建 corpse；清 defeated_by、killer/enemy、dismiss team。
- 用户/玩家资源设为 1；傀儡移动 `/d/city/wumiao` 并清 marker；普通死亡写 `ghost=1`，move `DEATH_ROOM`，随后调用 `DEATH_ROOM->start_death(me)`（`damage.c:495-498`）；再 `record_death`、craze、die_protect 字段、删除 die_reason。
- NPC 分支按 resetroom/load_time（默认 900）重载，AI death 后 destruct（`damage.c:511-523`）。

**OBSERVED**：活动 `.c` 中 `start_death` 唯一命中是 `damage.c:497`，`d/death/gate.c:1-27` 只继承 ROOM、没有定义；`virtuald.c` 等待 driver 动态解析的行为本轮没有启动验证。若此调用抛异常，后面的 AI death、die_protect、delete reason、用户 wrapper `save()` 是否执行均为 `UNKNOWN`。

**DERIVED 新缺口**：`killer_reward()` 的三个玩家分支在 `combatd.c:1810`、`:1873`、`:1966` 删除 `victim->query_temp("die_reason")`；而 `damage.c:501` 随后以同一 temp 值调用 `record_death`。因此正常玩家死亡的 AI death reason 静态上很可能为空，除非中间 override/driver 改写；需 bound/unbound fixture 逐字观察。

### 4.4 reward/penalty/经济边界

| 结果 | 源位置 | 持久/经济副作用 |
|---|---|---|
| 昏迷奖励 | `combatd.c:1535-1608` | `defeated_enemy`；只有 player 且 want_kill 才写 `combat/DPS*`、`combat/today`；victim killer condition、combat_exp<150 等会 return；每日/单目标超限写 `combat/need_punish` |
| 击杀奖励 | `combatd.c:1610-1768` | killer owner 解析；低 combat_exp 可能 `combat_exp +=1`；满足门槛 `improve_experience(1+random(5))`；按 victim shen 改 killer shen；武器/手部 `killer_reward`；用户击杀写 PKS/WPK、调用 `FAMILY_D`/`LEAGUE_D`、追加 killer condition 900 秒起 |
| 低经验死 | `combatd.c:1770-1833` | 清条件、last_die、start_busy(15)，无普通经验/潜能扣除；玩家 killer log/关系清理 |
| 傀儡替死 | `combatd.c:1834-1898` | 清条件、last_die、无 `dietimes`/corpse；killer reward 仍在之前执行；后续 wumiao 路径 |
| 普通玩家死 | `combatd.c:1899-2007` | shen/weiwang/score 各减约 10%，combat_exp 减 2%，未用 potential/experience 按源码公式处理，`skill_death_penalty`，已装备制造物 `owner_death_penalty`；`combat/last_die`、killrecord、couple sadly |
| 尸体 | `adm/daemons/chard.c:66-89`、`clone/misc/corpse.c:104-128,150-247` | clone 尸体 120 秒 `decay`；记录 owner/defeated/killed/assist；user body 不走非 user inventory 转移分支，NPC/非 user 物品转移并可能生成缺片；对象指针不等于稳定奖励关系 |
| 显式 `drop` | `cmds/std/drop.c:11-163` | 只处理玩家主动把物品移到环境；no_drop/equipped/room 上限等门禁；不等同死亡尸体转移 |

**兼容警报**：`winner_reward` 写 `combat/today` mapping（`1571-1607`），但 `player_escape` 读取 `combat/which_day` 与顶层 `total_count`（`1384-1386`）；这是源码字段不一致，不能在重写中无证据统一。`killer_reward` 没有 death episode 去重标记，重入/异常后重复奖励的实际 driver 行为为 `UNKNOWN`。

### 4.5 保存与登录恢复

- `feature/save.c:3-23` 以 `query_save_file()` + `save_object/restore_object` 保存对象；没有显式 schema/version/migration envelope。
- `char.c:208-218` 只在 living 用户自动保存且间隔约 5 分钟；`clone/user/user.c:937-950` 的 prison wrapper 在 `::die(killer)` 返回后才 `save()`，所以 `start_death`/reward 异常时 wrapper save 是否触达为 UNKNOWN。
- `damage.c` 写入的 `combat/dietimes`、`combat/last_die`、`die_protect/*`、`startroom` 候选是 dbase；`enemy/killer/want_kills`、busy、last_damage object、callout/closure 是运行态；`conditions`、`ghost/prison/time_to_leave` 是否以旧 driver 序列化需 round-trip，不能把“变量不是 dbase”直接等同于必丢。
- `adm/daemons/logind.c:377-398` 登录时：未注册/未出生 ghost 先 `reincarnate` 并去 register/born；在 prison 优先 prison；否则 ghost 去 `DEATH_ROOM`；startroom 缺失/文件不存在回退 START_ROOM。这是与 gargoyle callback 并列的第二个复活入口。

## 5. AI/MCP 观察链

| 事件/状态 | 源位置 | OBSERVED 语义 | 缺口 |
|---|---|---|---|
| damage/wound/heal | `damage.c:50-51,87-90,110-126` → `aigatewayd.c:1395-1409` | 只有 `is_bound_id(cid)` 才入 `damage` 队列，payload 为 stat/amount/who | 未绑定/断线/daemon 未加载直接无事件；damage 名称也承载 heal 的负 amount |
| room | `feature/move.c:222-223` → `aigatewayd.c:1426-1443` | move 后记录 from/to/short/exits | death 先 move death room 后才尝试 record_death；缺失 start_death 时顺序可能停在 room |
| death | `damage.c:500-521` → `aigatewayd.c:1411-1424` | killer/reason；只对绑定角色入队 | reason 可能已被 killer_reward 删除；未绑定不留队列 |
| command | `aigatewayd.c:1445-1458` 只有定义 | active `.c` 扫描没有其他 `record_command(` 调用；AI `force_me` 结果走 `action_result`/state diff，不是统一 command event | 不能以此函数存在推断命令历史已完整采集 |
| snapshot | `aistated.c:487-507,1120-1175` | busy/busy_kind/ticks、fighting/enemy_count/living/ghost、conditions、killer/want、vitals、level/money/quest | snapshot 是投影，不是 reward/death ledger；没有 round/death/effect generation |
| queue/drop | `aigatewayd.c:529-547,798-852` | 每角色队列超过 `AI_MAX_EVENTS` 丢最旧并累计 dropped；events 返回 latest/dropped | 事件排序/重放只限内存队列，进程重启后不成 durable ledger；本轮未开 socket 验证 |

## 6. 重写必须先固定的不变量和稳定 ID

1. **Round 单次提交**：一个 `round_id` 只允许一个 `CombatRoundResolved`；hook 重入/普通攻击递归/weapon follow-up 要么成为明确 child round，要么被拒绝，不能重复扣资源。
2. **权限与伤害分离**：`TargetAccepted`（同房/no_fight/accept/die-protect/owner/team）与 `DamageApplied` 分开；direct remote/object 伤害必须显式标记 `relation_policy`，不能隐式建 enemy。
3. **心跳死亡边界**：`DamageApplied` 只写资源；`UnconsciousEntered`/`DeathCommitted` 只能由状态代数（或显式 direct-death 命令）一次性提交；同拍多次负值不得重复 winner/killer reward。
4. **效果实例幂等**：每个 effect 有 `effect_instance_id`、`source_id`、`target_id`、`expires_at/tick_index`、`owner_generation`、`cancel_reason`；callback/tick 先验证角色 generation、房间/战斗契约和 effect 仍 active，再提交一次。
5. **Timer 不丢不重**：内存 callback 只是执行媒介，持久效果使用 deadline/tick ledger；重启时恢复或明确标记 `timer_lost`，不静默假设已完成。重复 callback 用 instance+tick 去重，禁止按名字全局 `remove_call_out`。
6. **Terminal death 互斥**：`player_escape`、`kuilei`、normal death 三者同一 death episode 只能选择一个；选择结果写入后才能发 reward/penalty/corpse/ghost/AI。
7. **奖励一次**：winner、killer、weapon、family、league、item owner、DPS/PK counters 由 `death_episode_id` 去重；异常恢复按未提交步骤重试，不从对象指针推断已提交。
8. **来源稳定化**：`last_damage_from`、`defeated_by`、corpse assist/killed_by 运行态对象仅作即时引用；事件和存档使用 stable role id/name snapshot，object destruct 后仍可回放。
9. **AI 顺序可重放**：damage → room/death → reward/status 等事件统一 `event_seq`，未绑定/队列丢弃/重启写显式 `unknown/dropped`；death reason 在清 temp 前复制到事件。
10. **旧 RNG/消息契约**：保留 `TYPE_*`、`RESULT_*`、UNARMED/WEAPON/REMOTE、200/400/1200/2000 分段、PVP 70/60、random 调用顺序、`do_attack` int/内部广播与 `do_damage/do_respond` string 返回两套外形，直到兼容回放通过。

## 7. 统一接口建议（不改旧源码）

建议把所有真人命令和 AI 请求归一为：

```text
CombatIntent {
  request_id, attacker_id, target_id, mode,
  permission_context, relation_policy, skill_id, weapon_id,
  raw_damage, percent, final_message_contract,
  expected_environment, actor_generation, rng_seed_or_replay_trace
}
```

结算器输出：

```text
CombatRoundResolved {
  round_id, parent_round_id, attacker_id, target_id,
  outcome(dodge|parry|hit|reject), qi_delta, eff_qi_delta,
  jing_delta, eff_jing_delta, busy_delta, enemy_delta,
  hook_messages, client_message, rng_trace, post_action_status
}
EffectApplied/EffectTick/EffectExpired {
  effect_instance_id, source_id, target_id, condition_id,
  tick_index, amount, resource_delta, deadline, generation, status
}
DeathCommitted/RewardCommitted/CorpseCreated/CorpseDecayed {
  death_episode_id, killer_id, defeated_by_id, branch,
  penalty/reward/item/quest deltas, reason_snapshot, event_seq
}
```

旧 LPC adapter 需要保留：普通 `do_attack()` 的“内部广播 + int/结果码”形状、`do_damage()/do_respond()` 的 string 形状、`message_combatd` 观察者投影和 `receive_damage` source 记录；新服务内部不让客户端决定命中、奖励、死保或成长。

## 8. 故障注入/隔离验收矩阵

以下 fixture 必须使用复制 mudlib、隔离 FluffOS、合成角色/物品/存档；本轮未启动 driver，所有动态结果标为 `UNKNOWN`，不把静态命中当成通过。

| ID | 注入 | 必查状态/输出 | 不变量/通过条件 | 本轮 |
|---|---|---|---|---|
| `F-01` | `fight/hit/kill` 的 target 同房/异房、no_fight、owner、self、team、wizard、年龄/exp、accept 返回 `0/-1/1` | command result、enemy/killer/want 数组、消息 | 仅 TargetAccepted 后建关系；reject 不留半个 killer；`kill` 非 living target 行为记录而不猜 | UNKNOWN |
| `F-02` | 两角色同 tick 互相 `do_attack`；一个在命中后 qi=-1，另一个立即攻击 | RNG trace、before/after qi/eff_qi、round/reward count | 资源每 round 一次；下一 heartbeat 才 unconscious/death；双方不会重复 winner/killer | UNKNOWN |
| `F-03` | `do_damage` 三类 + object type，目标无 enemy/killer、remote 异房/断线 | relation、damage/wound、busy、AI events | direct damage 是否按旧分支结算；不隐式进入战斗；REMOTE 的 /350、其他 /500 | UNKNOWN |
| `F-04` | int busy、closure busy、interrupt threshold/how；命中与 `continue_action` 同拍 | busy_kind/ticks、interrupt closure、命令是否拒绝 | 中断不重入 closure；busy/callout 的 owner/generation 可重放 | UNKNOWN |
| `F-05` | `auto_fight` 0 秒回调前杀 me/析构 obj/移动房间 | `looking_for_trouble`、enemy、callout | 无效回调必须清 flag；不能永久卡住自动敌意；过期 target 不打 | UNKNOWN |
| `F-06` | weapon `continue_attack` 回调前 victim move/ghost/death、weapon destruct | room/environment、is_fighting、extra rounds | 跨房/过期对象不追加命中；每个 follow-up 有 parent round | UNKNOWN |
| `F-07` | poison 同源/异源快速重复，15 秒 marker callback 重复/丢失；condition daemon 缺失/抛错 | condition mapping、remain、announce marker、qi/jing、die_reason | 同一 effect instance tick 不重复；清提示不清其他实例；异常写 dead-letter | UNKNOWN |
| `F-08` | burning/qingxin/pixie/suck 的 owner 或 target logout/destruct/reload | temp apply、marker、callback、重连 snapshot | 增益/debuff 不永久泄漏；过期 callback 不恢复旧角色；restart 有 deadline policy | UNKNOWN |
| `F-09` | receive_damage 把 qi/jing 设 -1 后立即读状态，随后 heartbeat；重复 revive callout | living/disable/qi/eff/callout/revive count | receive 不直接 death；heartbeat 单次进入；revive 单次清理 defeated/last_damage | UNKNOWN |
| `F-10` | normal death、direct die、out_room、kuilei、player_escape、NPC resetroom；对 `start_death` 注入缺失/异常 | branch、dietimes、corpse、ghost、startroom、AI/save 顺序 | 三分支互斥；异常不产生半奖励/半鬼魂；缺方法错误被记录并可恢复 | UNKNOWN |
| `F-11` | killer_reward/winner_reward 重入、family/league/weapon hook 抛错、同一 corpse decay 两次 | PKS/WPK/MKS/DPS、经验/shen、item owner、corpse fields | death_episode 去重；hook 失败可重试；不重复扣/发奖励 | UNKNOWN |
| `F-12` | user/NPC corpse inventory、assist/killed_by 对象析构、120 秒 decay；主动 `drop` no_drop/equipped | corpse contents/owner/assist/decay、环境掉落 | 旧内容/任务所需字段有 stable id；user/NPC 分支不混；decay 后读取得到显式 expired | UNKNOWN |
| `F-13` | bound/unbound/net_dead/reconnect，队列超过 `AI_MAX_EVENTS`，death reason 在 reward 前后 | event_seq、damage/room/death/reward、dropped/latest、snapshot | 绑定缺口和丢弃显式化；death reason 在删除 temp 前快照；不能将 snapshot 当 ledger | UNKNOWN |
| `F-14` | save/restore/restart：dbase、conditions、temp、busy、callout、ghost/prison/startroom | 原始字节、字段 presence/zero/empty、恢复事件 | 旧档缺失/零值差异保留；callout 丢失有 policy；对象指针不直接持久化 | UNKNOWN |
| `F-15` | RNG `random(0)`、damage=0、额外 do_attack varargs、mapping key 顺序 | driver 错误/结果/trace | 记录 error/result，不把未验证行为默认成 0 或忽略 | UNKNOWN |

## 9. 对成长域（learn.c 工作面）的接口依赖

本报告不修改 `learn.c` 或成长源码；战斗重写只消费并记录接口：

- 输入：`combat_exp`、`experience`、`potential`、`learned_experience`、`learned_points`、`query_skill/query_skill_mapped`、`query_gain_damage/break/armor`、属性 str/dex/int、jiali/neili。
- 战斗内副作用：`do_attack` 的 dodge/parry 训练（`combatd.c:484-497,504-521,559-574`）、`winner_reward` 的 DPS/PK 日计数、`killer_reward` 的少量 combat_exp/experience/shen、死亡 `skill_death_penalty` 与制造物 `owner_death_penalty`。
- 新接口契约：成长服务返回版本化整数截断/上限/随机 trace，不直接改变 enemy/effect/death 状态；战斗提交 `GrowthDelta`，死亡提交 `DeathPenaltyDelta`，两者按 round/death episode 去重。
- 依赖缺口：`improve_skill`、`improve_experience`、`skill_death_penalty` 的内部保存/异常行为未在本轮运行；标记 `UNKNOWN`，不能把静态调用当成成长域完成。

## 10. 兼容优先级和实施顺序（仍只给落点，不改源码）

1. 先建立旧输入/旧输出回放 fixture：命令接受/拒绝、消息、int/string 返回、RNG draw、资源/忙碌/敌人变化。
2. 再以 `CombatIntent` adapter 包住旧 `do_attack/do_damage/do_respond`；不先修 typo、额外 varargs 或随机常数。
3. 把 effect callback 迁为可恢复的 effect ledger，保留旧 condition 名称、poison `{level,remain,id,name,duration}`、skill_cd 和客户端提示。
4. 把 death 迁为 `death_episode_id` 互斥状态机：`UNCONSCIOUS`、`PLAYER_ESCAPE`、`KUILEI`、`NORMAL_DEATH`、`GHOST_PENDING`、`REINCARNATED`；在 `start_death` 缺口得到隔离证据前不要宣称完成。
5. 奖励/惩罚/尸体/家族联盟/物品 owner 各自产生 delta 事件，统一去重；保留旧 dbase keys、旧房间路径和旧存档 round-trip。
6. AI/MCP 只消费稳定事件和投影；保留 `action_result`，补 command/death reason/drop markers，明确 unbound/drop/restart 状态。

## 11. 当前结论

- **OBSERVED**：战斗至少有普通 heartbeat、direct damage、respond、技能连续调用、condition tick、weapon follow-up 六类结算入口；fight 与 kill 状态分离；伤害后下一心跳才进入 unconscious/death；reward/penalty/corpse/ghost/AI/save 分散在不同函数/daemon。
- **DERIVED**：没有稳定 round/effect/death transaction id 时，忙碌中断、双击/递归、延迟 callback、同拍负资源、奖励和 AI 队列无法保证一次性或顺序；`killer_reward` 清理 die_reason 后再 record_death 是当前最直接的可观察缺口之一。
- **INFERRED**：对象断线/析构、服务器重启、异步回调或 hook 异常会产生 stale pointer、timer 丢失或半提交状态；必须用矩阵 F-01~F-15 的隔离 driver 复核。
- **UNKNOWN**：本轮没有动态 FluffOS/临时角色/隔离存档测试，不能确认 call_out 的执行顺序、缺失 `start_death` 的错误/后续 save、save_object 对继承成员的持久化、额外 varargs、random(0)、AI socket 重放或正式服行为。

本文件是战斗/伤害/延迟效果/死亡奖励工作面的源码证据与可验证缺口，不代表 TANGMEN 全量重写、成长域、内容域、正式服务器或所有玩法已完成。

<!-- MODIFIED_BRANCH: combat_delayed_effects_audit / changed_field: command->relation->resolution->effect_timer->death_reward->observation -->

# TANGMEN 事件插桩侦察报告（只读）

**范围校正**：库内没有 `feature/combat.c`，战斗由 `feature/attack.c`（关系/动作）+ `feature/damage.c`（伤害/死亡）+ `adm/daemons/combatd.c`（结算循环）三者分担；`adm/etc/quest/deliver.c` 不存在，实际是 `adm/daemons/quest/deliver.c`（`adm/etc/quest` 是 227 字节的配置文本）。下文均按真实路径。

**总原则**：所有插桩点只做 O(1) 的「追加到内存队列」，绝不调用外部对象/AI 代码；派发只在心跳边界发生。理由见第 4 节：`receive_damage` 在 `do_attack` 的循环里被调用两次（`combatd.c:812`、`:816`），`die()` 内部还会同步 `revive(1)`（`damage.c:394`），`die()` 本身还会在 `update_condition()` 循环中途被 condition daemon 触发。

---

## 1) 事件清单

| # | 事件类型 | 触发函数 / file:line | 可拿字段 | 是否逻辑中途 | 建议 |
|---|---|---|---|---|---|
| E1 | `tick.heartbeat` | `inherit/char/char.c:77 heart_beat()` | 全部 dbase、busy、enemy、env | 否（边界） | **同步记录**，作为唯一的批量 flush 时钟 |
| E2 | `damage.receive` | `feature/damage.c:26 receive_damage()`（`set_heart_beat(1)` 在 :48） | type, damage, who, 结算后 qi/jing | **是**（`combatd.c:812` 在 do_attack 循环内，双次攻击会连调） | 同步记录，**不可**回调 |
| E3 | `damage.wound` | `feature/damage.c:53 receive_wound()` | type, damage, who, eff_* | 是（`combatd.c:816`/`:1078`） | 同上 |
| E4 | `hp.heal` | `feature/damage.c:86 receive_heal()`、`:103 receive_curing()` | type, heal, 上限截断后值 | 是（技能 daemon 内） | 同步记录 |
| E5 | `state.unconcious` | `feature/damage.c:173 unconcious()`；调用点 `char.c:97`、`logind.c:471` | 昏死者、defeated_by、位置 | **是**（心跳第 94-101 行内） | 同步记录；终态用快照补齐 |
| E6 | `state.die` | `feature/damage.c:321 die()` | killer、die_reason、ghost、位置、corpse | **是**（`kungfu/condition/ill_dongshang.c:20`、`ill_fashao.c:21`、`flower_poison.c:35` 在 condition 里直接 `me->die()`） | 同步记录**在函数尾部**（玩家 `:487` 之后；NPC 必须在 `:498 destruct(me)` 之前） |
| E7 | `state.revive` | `feature/damage.c:281 revive()`；`call_out` 在 `:274`；同步调用在 `:358`、`:394` | 是否 quiet、位置 | 半延迟（call_out）+ **同步嵌在 die() 内** | 只在 `:319` 尾部记录最终态 |
| E8 | `state.reincarnate` | `feature/damage.c:502 reincarnate()` | ghost=0、eff_* 重置 | 边界 | 同步记录 |
| E9 | `move.character` | `feature/move.c:65 move()`，落点 `:188 move_object()`，成功返回 `:220` | from env、to env、raw、magic_move、is_char | 是（指令/技能内部） | **同步记录在 `:220` 之前**（失败路径在 :80/:89/:91/:108 已 return，安全） |
| E10 | `combat.fight_start` | `feature/attack.c:82 fight_ob()`、`:113 kill_ob()` | 双方、killer/want_kills 列表 | 是（会递归 `ob->fight_ob`，:109） | 同步记录 + 深度计数 |
| E11 | `combat.enemy_removed` | `attack.c:282 remove_enemy()`、`:289 remove_killer()`、`:307 remove_all_enemy()`、`:339 remove_all_killer()` | 被移除者、force | 是（`damage.c:251`、`:460` 在死亡流程中调） | 同步记录 |
| E12 | `combat.attack_round` | `adm/daemons/combatd.c:321 do_attack()`、`:882 do_damage()`、`:1187 fight()` | 攻/防、伤害、命中类型 | **是（最热路径）** | P2，默认关闭；只做采样 |
| E13 | `combat.auto_attack` | `attack.c:471 attack()`（由 `char.c:145` 心跳调用） | opponent | 否（心跳内固定点） | 同步记录 |
| E14 | `command.begin/end` | `feature/command.c:25 command_hook()`；`force_me` 在 `:103` | verb、arg、成功/失败 | **是（递归入口）** | 域内用深度计数，只在最外层发 begin/end |
| E15 | `busy.start/tick/end` | `feature/action.c:19 start_busy()`、`:50 continue_action()`、`:72 interrupt_me()` | busy 值、interrupt | 是（被 `char.c:112-115` 每拍推进） | 只在 busy→0 的跃迁发一次 |
| E16 | `skill.cd_tick` | `feature/condition.c:258 update_cd()`（递减 `:269`，删除 `:272`） | skill_cd/num、剩余拍数 | 否（心跳 `char.c:105` 调用） | 只在冷却归零时记录 |
| E17 | `skill.use` | `cmds/skill/exert.c:37 exert_function()`；busy 检查 `:24` | 技能名、目标、结果 | 是 | P1，按需 |
| E18 | `quest.accept` | `adm/daemons/questd.c:373 ask_quest()`，写 `quest/*` 在 `:452-:613` | master_id、type、id、limit、level | 是（指令内） | 同步记录在 `:613` 之后 |
| E19 | `quest.complete` | `questd.c:874 who->delete("quest")`；入口 `:623 accept_object()`（由 `cmds/std/give.c:201` 调） | 任务 mapping `q`、bonus、timeover | 是（give 指令内，但状态已一致） | **同步记录在 `:874` 之后** |
| E20 | `quest.reward` | `questd.c:218 bonus()`，调用点 `:904` | exp/pot/mar/weiwang/score | 边界 | 同步记录 |
| E21 | `quest.cancel` | `questd.c:1112 cancel_quest()` | 任务、原因 | 是 | 同步记录 |
| E22 | `reward.daysign` | `cmds/usr/daysign.c:33-:38`（set/add），发物品 `:46-:48` | times、pot、物品 | 是（指令内） | 优先用指令快照差分，见 §2 |
| E23 | `reward.online` | `cmds/usr/getreward.c:35-:38`；`:40-:87` 是 daysign 的**复制粘贴副本** | onlinetime、pot、balance | 是 | 同上 |
| E24 | `net.login` | `adm/daemons/logind.c:70 logon()`；`:474 reconnect()` → `clone/user/user.c:366` | user、ip、silent | 边界 | 同步记录 |
| E25 | `net.dead` | `clone/user/user.c:330 net_dead()`；标志 `:350`；**`:337 set_heart_beat(0)`**；`:356 remove_all_enemy(1)` | 断线者、位置、doing | 边界 | **必须先记录**（:337 之后本对象心跳已停） |
| E26 | `net.reconnect` | `clone/user/user.c:366 reconnect()`（`:368 set_heart_beat(1)`、`:369 net_dead=0`） | 断线时长 | 边界 | 同步记录 |
| E27 | `room.enter/leave` | 无显式钩子；由 E9 推导；驱动侧 `attack.c:490 init()` 在移入时被调 | 房间 file_name、短名 | 否 | 用 E9 的 to/from 推导，别新增钩子 |
| E28 | `quest.spawn` | `adm/daemons/quest/deliver.c:26 start_quest()`、`:45 heart_beat()`、`:65 set_heart_beat(50+random(20))` | 任务物件、数量 | 否 | P2 |
| E29 | `npc.purge` | `feature/damage.c:498 destruct(me)`（NPC 死亡） | 无（对象已毁） | 边界 | **死亡事件必须在 :498 之前落库** |

补充事实：`char.c:104 me->auto_cmd()` 在库内**找不到定义**（已遍历 TANGMEN 所有一级子目录），说明存在跨层/动态派发，**不要把它当作可靠的派发点**。

---

## 2) 绕过统一函数的状态变化，以及快照校准

`set()`/`add()`（`feature/dbase.c:20`、`:83`）确实是主漏斗，`dbase.c:99 query_entire_dbase()` **按引用返回 mapping**，所以下面这些路径完全不经 `set()`：

1. **自然恢复**：`feature/damage.c:513 heal_up()` 直接 `my["jing"] += ...`（`:575`）、`my["qi"] += ...`（`:587`）、`my["eff_jing"]++`（`:581`）、`my["eff_qi"]++`（`:594`）、`my["jingli"]`（`:604`）、`my["neili"]`（`:612`）；饥渴扣减在 `:541-542`。这是最大盲区。
2. **死亡/复活/昏死直写**：`damage.c:270-271`（昏死清零 `set("qi",0)`）、`:359-362` 与 `:202-205`（out_room 场景强制拉到 1）、`:468-469`（死后 1/1）、`:504-506`（reincarnate 拉满）。
3. **影子对象整体旁路**：`shadow/telnet.c:72 receive_damage()`、`:77 receive_wound()`、`:82 heart_beat()→set_heart_beat(0)`、`:97 unconcious()`、`:102 die()` 全是空实现。被 shadow 的角色**不会产生任何 E2/E5/E6/E1 事件**。
4. **condition daemon 直接杀人**：`kungfu/condition/ill_dongshang.c:20`、`ill_fashao.c:21`、`flower_poison.c:35` 在 `update_condition()` 里 `me->die()`，发生在 `char.c:186` 的循环中途，战斗流程根本没参与。
5. **任务状态多写点**：`questd.c:452-453/558/598-613/855-856` 直接 `who->set("quest/...")`；`remote_assign_quest` 在 `:1814`；`remote_bonus` 在 `:910`。只挂 `:874` 覆盖不到「远程派发/远程奖励」。
6. **NPC 死亡即销毁**：`damage.c:498 destruct(me)`，之后没有任何代码可跑。
7. **登录恢复**：`logind.c:430-448` 从存档 restore 出 `dbase`，状态「凭空出现」，无事件。
8. **物品/传送导致的位移**：`move.c:293 move_or_destruct()` → `:298 move(VOID_OB)`；销毁时由 `remove()`（`move.c:223`）处理，均非玩家主动移动。
9. **快照本身要避坑**：`dbase` 里可能存函数指针（`dbase.c:59 evaluate`），**不能对整表做比较/序列化**。

**快照校准方案**：每 N 拍（建议 30 拍≈1 分钟）在心跳里做一次「白名单标量快照」：
`[qi, eff_qi, max_qi, jing, eff_jing, max_jing, neili, jingli, food, water, shen, combat_exp, potential, balance, online_time, quest_count]` + `environment` 的 `file_name` + `query("quest")` 的键集合 + `sizeof(skill_cd)` + `busy`。
与上一份快照逐项 diff，差异合成 `state.delta` 事件，`type_src="snapshot"`、`confidence="reconciled"`。这样即使 heal_up、shadow、condition 杀人全部漏掉，最迟 1 分钟也能把消费端的角色面板校准回来；再用 E2/E6 等实时事件提供亚分钟精度。

---

## 3) 推荐事件 JSON schema

```json
{
  "schema": 1,
  "seq": 184223,
  "server_boot_id": "20261119T200633+0800-7f3a91",
  "ts": 1763553993,
  "type": "damage.receive",
  "actor_id": "bywxxlc",
  "actor_oid": "/clone/user/user#4412",
  "actor_kind": "player",
  "data": {
    "stat": "qi",
    "amount": 137,
    "by_id": "npc_smith",
    "by_oid": "/d/city/npc/smith#77",
    "after": { "qi": 812, "eff_qi": 940, "max_qi": 1200 },
    "mid_logic": true
  },
  "src": { "file": "/adm/daemons/combatd.c", "line": 812 },
  "snapshot_gen": 57
}
```

- `actor_id`：玩家用 `query("id")`；NPC 无稳定 id，用 `sprintf("%s#%d", base_name(ob), unique_id)`，并把 `file_name(ob)` 放 `actor_oid`。
- `server_boot_id`：`EVENT_D->create()` 时生成 `sprintf("%s-%d", ctime(time()), random(1<<30))`，全进程唯一。
- `seq`：**每 boot 从 1 单调递增**，由写入方在 append 时赋值，不在各插桩点各自计数（否则并发心跳会乱序）。
- `snapshot_gen`：每完成一次整表快照 +1，供消费端判定「哪份快照覆盖到哪个 seq」。

**去重**：主键 `(server_boot_id, seq)`。消费端持久化 `last_seq`，`seq <= last_seq` 直接丢弃（幂等重放）。
**补偿**：消费端发现 `seq` 跳号（`seq > last_seq+1`）时置 `dirty=1` 并等待同 `snapshot_gen` 的 `state.snapshot`；收到后用快照覆盖本地态，再把 `last_seq` 推到快照里的 `upto_seq`。服务端快照事件形如：
```json
{"schema":1,"seq":0,"server_boot_id":"...","type":"state.snapshot","actor_id":"bywxxlc",
 "snapshot_gen":57,"upto_seq":184199,"data":{"qi":812,"eff_qi":940,"quest":{"id":"...","type":"kill"},"env":"/d/city/street", "busy":1,"skill_cd":["force|heal"]}}
```

---

## 4) 心跳 2000ms 与事件驱动的关系

心跳是唯一可靠的节拍：`char.c:59 set_heart_beat(1)`，驱动每拍约 2000ms；`deliver.c:65 set_heart_beat(50+random(20))`、`questd.c:60 set_heart_beat(900)` 都以「拍」为单位，印证了这一粒度。**但心跳有 7 个提前返回点**：`char.c:90`、`:100`、`:151`、`:164`（`next_beat` 9~11 秒闸门）、`:187`、`:204`、`:222`。把 flush 放在 `:164` 之后会大量漏掉。

**推荐结构（关键点：flush 放在心跳最顶部，即 `char.c:90` 之前）**：

```lpc
// char.c heart_beat() 开头，me = this_object() 之后
EVENT_D->flush_pending(me);          // 只写盘/入队，绝不调用 AI
```

理由：本拍记录的事件在下一拍（≤2s）写出，延迟可接受；且此时**没有任何战斗/移动逻辑正在执行**，天然避免重入。若把 flush 放尾部，遇到 `:100`（已死/昏迷）和 `:164`（节流返回）就永远不 flush。

**批量落盘 + 防重入**（EVENT_D 内）：

```lpc
static int flushing = 0;
static mixed *pending = ({});        // 每个元素一个 event mapping

void record(mapping ev) { pending += ({ ev }); }   // O(1)，插桩点只调这个

void flush_pending(object who) {
    if (flushing) return;             // 重入保护
    if (!sizeof(pending)) return;
    flushing = 1;
    // 1) 合并：同一 actor+type 在一个窗口内聚合（如 damage.receive 累加）
    // 2) 上限：一次最多 200 条，超出的留到下一拍，避免 evaluation cost 超标
    // 3) 一次 write_file 追加整批 JSON 行，而不是每条一次
    flushing = 0;
    // 4) 本拍之后才允许派发 AI intent
    if (!who->is_busy() && living(who) && !who->is_net_dead())
        AI_D->dispatch_next(who);     // 严格在 flush 之后、且不在 record 路径上
}
```

- `busy` 是「心跳计时器」：`start_busy`（`action.c:19`）只登记，`continue_action`（`:50`）每拍减 1，`is_busy()`（`:48`）为真时 `char.c:112-115` 会跳过 `attack()`。所以派发条件应写 `!is_busy()`，且**派发必须排在 `continue_action()` 之后**——放在 `char.c:146` 之后（`if (! (is_player = playerp(me)))` 之前）作为「动作派发点」，与 flush 点分开。
- 绝不要把 `AI_D->dispatch()` 放进 `receive_damage`、`die`、`move`、`start_busy` 里：这些函数在 `do_attack` 的循环（`combatd.c:790-825`）和 `update_condition` 的循环（`condition.c:96-139`）中被反复调用，回调会破坏循环不变量。

---

## 5) 断线 / 重启后的事件恢复

1. **seq 跨重启**：`seq` 每 boot 归零，靠 `server_boot_id` 区分；把「最后 boot_id + 最后 seq」写入 `data/event/meta.o`（`save()`），重启后读取仅用于**日志对账**，不用于续号。消费端看到 boot_id 变化即判定旧连接作废。
2. **断线**：`user.c:337 set_heart_beat(0)` 会让该玩家心跳停摆，**不能依赖个人心跳 flush**。对策：EVENT_D 自己 `set_heart_beat(2)` 做全局兜底扫描，只扫「有待发队列的角色」注册表（弱引用数组，角色 destruct 时在 `move.c:223 remove()` 里摘除）；`user.c:330 net_dead()` 里在 `:337` **之前**先 `record(net.dead)`，`:366 reconnect()` 里 `record(net.reconnect)` 并立即 `flush_pending`。
3. **重启**：内存中的战斗关系（`attack.c:13 enemy`）、busy（`action.c:3`）、`skill_cd` 全部丢失。启动时 `EVENT_D->create()` 生成新 boot_id，并对所有在线角色（`users()`，见 `adm/simul_efun/user.c:19`）各发一条 `state.snapshot`（`seq=0`、`snapshot_gen=1`），让消费端以「重启后无战斗、busy=0」为准重建。
4. **落盘格式**：`log/event/YYYYMMDD.log`，每行一条 JSON，`write_file(path, line, 1)` 追加；每 30 拍写一次 checkpoint（最后 seq + 已 flush 偏移），崩溃后从 checkpoint 之后重放。
5. **NPC 的坑**：`damage.c:498 destruct(me)` 后对象消失，其事件必须在 `:498` 之前已经进入 `pending` 且已 flush；建议对 NPC 的 `state.die` 采用**同步直写**（不做批量），因为下一次心跳时对象可能已不存在。

---

## 6) 建议插桩清单（按优先级）

### P0（低风险、边界清晰、先做）
| 位置 | 事件 | 改动 | 风险 |
|---|---|---|---|
| `char.c:77` 心跳最顶部 | `tick.heartbeat` + flush 调用 | 1 行调用 + 1 个 `static` bool | 心跳是最高频路径，必须 O(1)；放在 `:164` 节流闸门**之前** |
| `feature/command.c:25` | `command.begin/end` | 入口取 `query_verb()`（`:42`），`:84` 与 `:92` 两处 return 前收尾 | `force_me`（`:103`）会递归进入，必须用深度计数只在最外层发事件 |
| `clone/user/user.c:330` 与 `:366` | `net.dead` / `net.reconnect` | 各 1 行 record | 必须写在 `:337 set_heart_beat(0)` 之前；否则后续 flush 不触发 |
| `feature/damage.c:874` 后（即 `questd.c:874`） | `quest.complete` | 在 `delete("quest")` 之后、`bonus()` 之前 | `q` 已局部保存，安全；不要在 `:758 destruct(ob)` 之前插 |
| `adm/daemons/logind.c:70` / `:474` | `net.login` / `net.reconnect` | 各 1 行 | 登录期玩家对象可能未完全 setup，只记录 id/ip |

### P1（价值高、需谨慎的中间态）
| 位置 | 事件 | 改动 | 风险 |
|---|---|---|---|
| `feature/damage.c:26/53/86` | 伤害/创伤/治疗 | 3 行 record（只 append） | 在 `do_attack` 循环内（`combatd.c:812/816/1070/1161`），**禁止**格式化长字符串、禁止调用外部对象；建议只记数字 |
| `feature/damage.c:173/281/321` | 昏死/复活/死亡 | 尾部记录（`:279`、`:319`、`:487`；NPC 在 `:498` 前） | `die()` 在 `:394` 同步调 `revive(1)`，在入口记录会拿到中间态；必须在尾部 |
| `feature/move.c:220` 前 | `move.character` | 1 行 record（在 `move_object(:188)` 成功之后） | 所有物品移动也走这里，必须 `if (is_char)` 过滤，否则日志爆炸 |
| `feature/attack.c:82/113/282/289` | 战斗关系 | 4 行 record | `fight_ob` 会递归（`:109 ob->fight_ob`），需深度计数 |
| `feature/action.c:50` | `busy.end` | 仅在 `busy` 归零时记录 | `continue_action` 每拍每忙碌角色都跑，**只在跃迁**发事件 |
| `feature/condition.c:272` | `skill.cd_ready` | 1 行 | `:274` 的 `cds[i]->query_name()` 对字符串调用，本身可疑；不要在其前后加逻辑 |
| `cmds/usr/daysign.c:33-38`、`cmds/usr/getreward.c:35-38` | 奖励到账 | 优先不插桩，用「指令前后快照差分」 | 两处是复制粘贴，`getreward.c:40-87` 与 daysign 完全重复；逐点插会双记 |

### P2（高噪声/低收益，默认关闭）
| 位置 | 事件 | 风险 |
|---|---|---|
| `combatd.c:321 do_attack` / `:882 do_damage` | 每击明细 | 2256 行最热 daemon，每次攻击 2 次调用；只允许采样 |
| `cmds/skill/exert.c:37` 及各 `cmds/skill/*.c` | `skill.use` | 入口分散、无统一漏斗，覆盖率天然不全 |
| `adm/daemons/quest/deliver.c:26` | `quest.spawn` | 价值低，且它有自己的心跳（`:45`） |
| `shadow/telnet.c:72/97/102` | `immune.mode` 标记 | 不能插事件（函数是空实现）；建议改为记录「角色已进入 shadow 免疫态」，让消费端知道该角色不会有战斗事件 |
| `attack.c:471` / `combatd.c:1187` | 自动攻击/回合 | 与 E2 重叠，重复计数 |

### 明确禁止同步插入 AI 动作的位置
- `combatd.c:790-829`（`do_attack` 的伤害结算循环，含 `:812`、`:816`）；
- `damage.c:390-398`（`die()` 内同步 `revive(1)`）；
- `condition.c:96-139`（`update_condition` 循环，condition 可在此 `die()`）；
- `char.c:112-146`（busy 推进 + `attack()` 区域，回调会与当拍攻击嵌套）；
- `move.c:162-188`（可见性/负重/`move_object` 之间，回调会读到半更新的环境）；
- 任何 `receive_damage` / `receive_wound` / `start_busy` 内部。

### 一句话结论
把「记录」和「派发」彻底分离：记录用同步 O(1) 追加（P0/P1 的所有点都只做这一件事），派发只在 `char.c:77` 心跳的固定边界、且 `!is_busy()` 时执行；再用每 30 拍的标量快照去兜住 `heal_up`（`damage.c:575-616`）、shadow（`shadow/telnet.c`）、condition 杀人（`ill_dongshang.c:20`）这三类绕过统一函数的盲区。

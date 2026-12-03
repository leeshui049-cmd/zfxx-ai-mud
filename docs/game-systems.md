# TANGMEN 游戏系统索引（九块）

Date: 2026-11-19
Status: static-only（未登录实测）
Source root: `./TANGMEN`，以下 `file:line` 均相对该目录。
Related: [rules.json](../ai/knowledge/rules.json)（20 条已核验规则）、[ai-player-guide.md](ai-player-guide.md)、[recon-state.md](recon-state.md)、[recon-action.md](recon-action.md)、[recon-events.md](recon-events.md)

本文件是给开发者和 AI 用的**索引**，不是教程：每块只给定位、关键阈值与规则 id，细节回查 `rules.json` 条目或源码。规则条目均标 `"verified":"static-only"`，数值以代码为准、未实测；标「规则库未覆盖」的块只做了源码直读，不得当作行为保证。自动生成的 `commands.json`/`skills.json`/`families.json` 只表示静态存在，不代表运行时全部可用。

## 1 资源（气血 / 内力 / 精力 / 潜能 / 体会 / 饥渴）

- 气血四值：`qi` 当前、`eff_qi` 伤口上限、`max_qi` 基础上限、`max_qi + query_gain_qi()` 有效上限；`qi`/`eff_qi` 可为 `-1`（超杀哨兵），昏迷时被置 0（`feature/damage.c:45-48`、`:76-83`、`:287-288`；`clone/user/user.c:428`）。
- 内力与精力：`neili`/`max_neili` 与 `query_current_neili_limit()`，`jingli`/`max_jingli` 与 `query_current_jingli_limit()`，有效上限由内功/经脉/breakup 决定（`clone/user/user.c:460-503`；`cmds/usr/hp1.c:24-26`）。
- 潜能三段：`potential` 总量、`learned_points` 已用、可用 = 两者之差；上限 = `learned_points + int*25000`（宗师 30000）（`clone/user/user.c:505-516`；`cmds/usr/hp1.c:31`）。
- 实战体会：`experience` 总量、`learned_experience` 已用；上限 = `learned_experience + p`，`p` 按阅历 `score` 分档且封顶 8000（宗师 10000）；`improve_experience` 用 `query_potential_limit()` 作比较，是既有不一致（`clone/user/user.c:518-541`、`:562`）。
- 饥渴：`food`/`water` 每拍递减，`<=0` 触发饥渴 condition；上限 = `str*10+100`（`feature/damage.c:509-511`、`:541-542`）。
- 怒气：`craze`/`max_craze` 受击与攻击增长，快照只读（`feature/damage.c:41`、`:68`；`cmds/usr/hp1.c:27`）。
- 相关规则：`skill.dazuo`（`cmds/skill/exercise.c:146`、`:161`）、`skill.tuna`（`cmds/skill/respirate.c:96`、`:129`）、`level.uplv`（`feature/level.c:49`）。
- 快照字段契约：`vitals` 组给 `qi`/`eff_qi`/`max_qi`/`qi_max_eff`/`jing`/`eff_jing`/`neili`/`jingli` 等，`level` 组给 `combat_exp` 与 `potential_*`/`experience_*`（`adm/daemons/aistated.c:263-348`；规则 `snapshot.fields`）。

## 2 成长（等级 / 技能 / 学习四通道）

- 角色等级只看 `combat_exp` 是否达到 `level_max_exp(level)`；升级不消耗 `combat_exp`（`feature/level.c:7-38`、`:51-69`；`level.uplv`）。
- 技能硬上限：`lvl^3/10 <= combat_exp`，martial/poison 类通用（`feature/skill.c:277-283`）。
- 技能升级阈值：累计 `learned > (lvl+1)^2` 才 +1 级，升级后 `learned` 清零（`feature/skill.c:331-339`）。
- `learn`：单次 `up = 5 + random((int + raw/4)/2)`，可学上限 `master_skill - betrayer/times*2 - 1`，精力消耗实际为 0，可用潜能每成功 1 次扣 1（`cmds/skill/learn.c:153`、`:162-170`、`:218-224`；`skill.learn`）。
- `practice`：需已 enable 特殊技能且基本技能 > 特殊技能；`tmpi = 基本/5+1`，练习室 ×1.2、db_exp ×2（`cmds/skill/practice.c:83-126`；`skill.practice`）。
- `study`：读书每行 `literate/10+1`，精耗 `max(10, ...)`，受书 `exp_required`/`max_skill`/`min_skill` 约束（`cmds/skill/study.c:107-114`、`:176`；`skill.study`）。
- `research`：等级区间 `[180, 400 + zhuanshi*50)`，`improve` 由相关技能加权、悟性、等级共同决定，精力消耗 0，潜能每成功 1 次扣 1（`cmds/skill/research.c:105-109`、`:120-121`、`:170`、`:234`；`skill.research`）。
- `dazuo`/`tuna` 只是别名：`dazuo → exercise`、`tuna → respirate`（`cmds/skill/dazuo.alias:1`、`cmds/skill/tuna.alias:1`；`skill.dazuo`、`skill.tuna`）。
- 升级附带：每级 `max_neili+5`、`max_jingli+3`；每 3 级 +1 技能点、每 10 级 +1 天赋点（`feature/level.c:49-63`；`level.uplv`）。
- 技能索引与快照：`skills.json` 只给 id/file；raw/eff/learned 由快照 `skills` 组给出（`adm/daemons/aistated.c:536-580`；规则 `snapshot.fields`）。

## 3 任务（师门 / 送货 / 其他）

- 玩家 `quest/*` 字段只由 `questd` 写入 `kill`/`letter` 两类；`capture/deliver/explore/judge/search/shen/supply` 是独立任务对象，不写 `quest/*`（`adm/daemons/questd.c:452-453`、`:558-613`；`cmds/usr/quest.c:73-84`）。
- 师门任务前置：本门弟子、无未完成任务、未协助他人、`qi` 与 `eff_qi` 均不低于 `max_qi` 一半（`adm/daemons/questd.c:387-430`）。
- 经验断点：`<30000` 只接送信；`30000–49999` 直接拒绝；`>=50000` 才派击杀任务（`adm/daemons/questd.c:432-458`）。
- 50k 之后的门槛：已历练 `out_family`、`score>=2000`（阅历）、`weiwang>=20`（威望）、正邪与掌门不冲突（`adm/daemons/questd.c:461-490`）。
- 奖励出口：`bonus()` 固定给 1555 经验、1555 潜能，传入的 `b["exp"]`/`b["pot"]` 基本不生效；`percent` 只影响 pot/score/weiwang（`adm/daemons/questd.c:243-283`、`:904-905`）。
- 周期与次数：`shimen/today < 3500`，跨周清零；`quest_count` 每 50 次触发 `special_bonus`，每 1000 次额外 `dan_jiuzhuan`（`adm/daemons/questd.c:492-504`、`:837-848`）。
- 送货：`score>=1000` 才发货、需负重、任务 30 分钟、每次只交 1 件、AMOUNT 5-10；`combat_exp>200000` 奖励减半、`>400000` 再减半（`clone/quest/deliver.c:164-196`、`:312-353`；`quest.deliver`）。
- 超时：`MAX_QUEST_LEVEL=3`，超时惩罚 exp/2、pot/3、weiwang/4、score/4（`adm/daemons/questd.c:65`、`:883-889`）。

## 4 经济（现金 / 银行 / 元宝）

- 现金是独立 `clone/money/*` 对象，不在 dbase；同样面额单位不同：金 10000、银 100、铜 1、千两银票 100000、千两金票 10000000（`clone/money/gold.c:14`、`silver.c:14`、`coin.c:14`、`cash.c:14`、`thousand-gold.c:16`）。
- 银行存款是 dbase 字段 `balance`，单位铜，上限 1e9（`feature/banker.c:156`）。
- 元宝与元宝票：`yuanbao` 不并入 `balance`；任务奖励给 100 元宝 + 300 元宝票（`yuanbao_2`），快照 `money` 组只有 `yuanbao`（`cmds/usr/score.c:126-127`；`adm/daemons/questd.c:295-296`；`adm/daemons/aistated.c:710-711`）。
- `MONEY_D->player_carry()` 返回「两黄金」近似值，含银行 `balance/10000`、忽略千两金票；精确对账要遍历 `present` 的 money 对象（`adm/daemons/moneyd.c:168-185`）。
- `banker check` 在 `balance<=0` 时会 `set("balance",0)`，是读命令里的写操作（`feature/banker.c:6-13`）。
- 规则：`economy.currency`（`adm/daemons/moneyd.c:90-186`、`feature/banker.c:6-18`、`:156`）；商店定价与实际汇率未覆盖。

## 5 战斗（关系 / 伤害 / 结算）

- 关系层：`fight_ob()`/`kill_ob()` 建立战斗，`query_enemy()`/`query_killer()`/`query_want()` 返回内部数组引用（`feature/attack.c:21-23`、`:82`、`:113`）。
- 伤害层：`receive_damage()` 扣 `qi` 或 `jing`、`receive_wound()` 扣 `eff_qi`/`eff_jing`、`receive_heal()` 以 `eff_*` 封顶，均以 `-1` 为超杀哨兵（`feature/damage.c:27-48`、`:58-92`、`:95-108`）。
- 结算层：`combatd do_attack()` 每轮先 `receive_damage` 再按条件 `receive_wound`，一轮内可同时扣气血与伤口（`adm/daemons/combatd.c:321`、`:812`、`:816`）。
- 自动攻击：角色心跳在非 busy 时调用 `attack()`；busy 分支只做 `continue_action()`（`inherit/char/char.c:112-145`）。
- 死亡：`die()` 尾部对 NPC 直接 `destruct(me)`，任何死亡记录必须在此之前完成；condition daemon 可绕过战斗直接 `die()`（`feature/damage.c:338`、`:496-522`；`kungfu/condition/ill_dongshang.c:20`）。
- 旁路：`shadow/telnet.c` 把伤害/死亡调用做成空实现，被 shadow 时没有 `damage`/`death` 事件（`shadow/telnet.c:72-105`）。
- 规则：`combat.basics`（`feature/damage.c:27-92`、`:190-522`、`adm/daemons/combatd.c:812-816`）；命中/招架/伤害系数公式与怪物强度曲线仍未覆盖，不要从 `score` 面板反推（`docs/recon-events.md`）。

## 6 探索（绘图 / 搜索 / 房间）

- 绘图前置：户外且非 clone 房间、未获 `map_all`、该 `short` 未记录、`MAP_D->been_known()` 为真、`jing>=50`、`drawing>=30`、非 busy（`cmds/std/map.c:49-111`；`explore.map`）。
- 绘图注意：先扣精（`20+random(30)`）再判 `drawing>=30`，drawing 不足也会被扣（`cmds/std/map.c:104`、`:106`）。
- 绘图收益：`exp=100+random(lvl)`、`pot=20+random((lvl-20)/5)`、`score=1+random(3)`，潜能受上限截断（`cmds/std/map.c:128-135`）。
- 搜索前置：非 busy/fighting、`no_search!="all"`、每次 `qi>=30` 且 `jing>=30`；每次 `qi-=25`、`jing-=25`，最多 6 次（`cmds/std/search.c:202-220`；`explore.search`）。
- 搜索命中：`sum=(score>>7)` 上限 30，减去 `been/searched`，`random(sum+100)<93` 判失败；成功一次 `been/searched+15`（`cmds/std/search.c:133-157`、`:187`）。
- 房间规则：`no_fight`/`outdoors`/`chat_room` 等只读自快照；`chat_room` 会强制 `no_fight`（`docs/recon-state.md`，未逐行复核）。
- 只读副作用：`look` 遍历出口时 `find_object/load_object`，会加载房间并触发 `reset()` 刷 NPC（`cmds/std/look.c:189-194`）；查询房间状态不要用 `look`。

## 7 转世（华山之巅 jieti）

- 门槛（`zhuanshi=0`）：`combat_exp >= 400^3/10 = 6,400,000`；四门宗师技能至少一门 `>=400`；`max_neili >= 10000`；`martial-cognize >= 300`（`d/huashan/shandian.c:85-111`；`reincarnate.shandian`）。
- 四门宗师技能：`jiuyin-shengong` / `bluesea-force` / `never-defeated` / `kuihua-mogong`（`d/huashan/shandian.c:100-105`）。
- 消耗：删除上述四门技能与 `martial-cognize`、`mud_age` 重置为 18 岁、约 20 拍 busy 过场（`d/huashan/shandian.c:117`、`:134-155`）。
- 收益：`zhuanshi+1`、`max_qi+1000`、`damage/attack/defense+50`、`max_neili/max_jingli+500`、`str/int/dex/con+1`（`d/huashan/shandian.c:156-166`）。
- 已知提示/判定不一致：提示写「内力 1000+nl」，实际判定 `10000+nl`（`d/huashan/shandian.c:107-108`）。
- 可逆性：`no`——转世不可撤销，转世数会影响后续所有门槛（`reincarnate.shandian`）。

## 8 副本（两套并行）

- 两套实现：A 套 `FUBEN_D`（`heifeng`/`wolong`，藏宝图物品触发）；B 套 `fuben_huangling` / `fuben_jinbing` / `fuben_poyuan` / `fuben_wuguan`（场景 NPC `ask_job` 触发）（`adm/daemons/fubend.c:8-19`；`fuben.entry`）。
- A 套进入：只有 owner 本人、队伍人数 `<= team`、队长带队、同 IP 禁止、killer 禁止、经验差 `min/(max/100)<50` 或 `max-min>2000000` 拒绝（`cmds/usr/fuben.c:55-105`）。
- A 套强化：进入时把全队 `baozang/{sk,qi,jing,neili,exp}_lv` 设为队伍最高值，怪物按此强化；1800 秒（`cmds/usr/fuben.c:107-136`；`adm/daemons/fubend.c:11`）。
- B 套进入：不支持组队、须非 killer、`eff_qi==max_qi`、`eff_jing==max_jing`；`fb_time=1600` 秒（`d/beijing/huangling.c:83-99`；`adm/daemons/fuben_huangling.c:4`）。
- B 套次数：荒岭 `cs=0` 实际只允许 1 次/天，其余三处 `cs=2`（`d/beijing/huangling.c:55`、`:115`；`d/city/wuguan/qianting.c:12`、`:150`）。
- 已知缺陷：`fubend.c` 心跳写成 `(time()-time)` 恒为 0，超时清理由进入/离开路径触发而非心跳（`adm/daemons/fubend.c:47`）。
- 可逆性：`yes`——副本次数可按天重置，已得奖励不可退（`fuben.entry`）。

## 9 挂机（AFK）

- `AFK_D` 实现了文本配置解析（`#NAME/#TYPE/#ROUND/#ROOM/#NEED/#MAX/#NPC/#DATA/#OBJ`）与 study/research/derive/practice 分支（`adm/daemons/afkd.c:121-205`）。
- 启动入口在巫师命令：`cmds/adm/afk.c` 要求 `SECURITY_D->valid_grant(me,"(admin)")`，普通玩家不可用（`cmds/adm/afk.c:10-11`）。
- **未接通**：`AFK_D->check_user()` 在全库只有定义、没有任何调用点；命令只写 `afk/file` 与 `afk/room`，不启动循环（`adm/daemons/afkd.c:620`；`cmds/adm/afk.c:38-41`）。
- 因此不要把挂机当作 AI 可用能力；`afk.system` 的可逆性标为 `unknown`。
- 若未来接通，读书按 `cost` 扣 `jing`，研究/感悟累计 `learned_points`/`learned_experience`（`adm/daemons/afkd.c:311-345`、`:431`、`:468`）。
- 相关规则：`afk.system`；状态与判定全部为 `static-only`，未实测。

---

交叉引用：规则对象字段说明见 `ai/knowledge/README.md`；JSON 结构校验见 `ai/knowledge/schema.json`；命令/技能/门派清单见同目录三个索引文件。

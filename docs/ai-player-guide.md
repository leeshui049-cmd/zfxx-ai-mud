# TANGMEN AI 玩家指南（三层结构）

Date: 2026-11-19
Status: static-only（源码静态阅读，未登录实测）
适用对象: LLM / MCP 客户端 / 任何外部 AI 控制器
依据: [rules.json](../ai/knowledge/rules.json) 的 20 条已核验规则、[recon-state.md](recon-state.md)、[recon-action.md](recon-action.md)、[recon-events.md](recon-events.md)、[ai-gateway-design.md](ai-gateway-design.md)、[ai-gateway-protocol.md](ai-gateway-protocol.md)

> 本指南中的所有数值、阈值、分支都来自 `./TANGMEN` 源码，`file:line` 可逐条复核。但 `rules.json` 顶层与每条 entry 都标 `"verified":"static-only"`：**没有登录游戏实测**。运行时若与源码不一致（热更新、配置、存档），以运行时快照为准。凡标「未验证」的条目，不得在关键决策中当作保证。

---

## 0 三层结构与使用顺序

| 层 | 何时用 | 输入 | 产出 |
|---|---|---|---|
| 第一层 基础手册 | 接入后先读一次，之后作为常量表 | 本文件 §1 | 正确的数值观、17 条成长路径、3 条系统规则、只读禁区 |
| 第二层 按需系统查询 | 需要某条命令、某个系统、某个 id 时 | `commands.json` / `skills.json` / `families.json` / `rules.json` / [game-systems.md](game-systems.md) | 定位与前置条件，不依赖当前角色状态 |
| 第三层 角色相关实时判断 | **每一次动作前后** | 网关快照 + 事件 + 动作回显 | 能否做、做完是否生效、下一步做什么 |

三条铁律，贯穿全篇：

1. **先快照，再动作，后差分。** 命令返回值不是成功信号（`learn.c` 有 7 处「拒绝却 return 1」，`go.c:164/166` 被守卫挡住也返回 1）。
2. **只读查询走快照，不走 `quest` / `look` / `score`。** 这三个命令都有副作用或隐私输出（§1.9）。
3. **不可逆动作前必须人工确认。** 叛师、转世、删除技能、清空门派名望没有回滚路径。

---

# 第一层 基础手册

## 1.1 两套经验：`combat_exp` 与 `experience`

- `combat_exp`（实战经验）是主货币：驱动角色等级（`feature/level.c:7-44`）、技能等级硬上限（`feature/skill.c:281`）、师门/转世/副本门槛（`adm/daemons/questd.c:432-458`、`d/huashan/shandian.c:85-111`）。
- `experience`（实战体会）是另一套数值：由 `derive` 消耗（`derive.c:34`、`:112-127`），与 `combat_exp` 完全无关；可用量 = `experience - learned_experience`（`clone/user/user.c:518-541`）。
- 常见误用：拿 `experience` 判断能否学技能/升级；拿 `combat_exp` 判断能否 `derive`/感悟。
- 面板陷阱：`score` 与 `hp` 都不完整，`hp` 展示的「潜能」是可用量而非总量（`cmds/usr/hp1.c:31`）；不要从面板反推存档字段。
- 出处：`recon-state.md` distinctions 第 1 条。

## 1.2 潜能：总量 / 已用 / 可用

- 三个数必须分开：`potential` 是**累计获得**，`learned_points` 是**已消耗**，可用 = `potential - learned_points`（`cmds/usr/hp1.c:31`）。
- 上限 `query_potential_limit()` = `learned_points + int*25000`（宗师 30000），所以「还能涨多少」= 上限 − `potential`（`clone/user/user.c:505-516`）。
- 学习类命令扣的是**可用量**：`learn` 要求 `potential - learned_points >= times`（`cmds/skill/learn.c:169-170`），`research` 同理（`cmds/skill/research.c:120-121`）。
- 打坐、吐纳**不产生潜能**；签到、在线奖励、绘图、搜索、任务、送货才产生。
- 数值边界：`potential_limit` 依赖 `query_int()`，装备/技能加成会改变它；静态只能确认公式，运行时取值未验证。

## 1.3 气血四值：能打多久看 `eff_qi`

- 四值是：`qi`（当前气血）、`eff_qi`（伤口上限）、`max_qi`（基础上限）、`max_qi + query_gain_qi()`（有效上限）（`feature/damage.c:45-48`、`:76-83`；`clone/user/user.c:428`）。
- `qi` 与 `eff_qi` 都可能为 `-1`（超杀哨兵），不要当 0；昏迷时气血被置 0（`feature/damage.c:287-288`）。
- `hp` 的显示顺序是 `qi / eff_qi / max_qi+gain`（`cmds/usr/hp1.c:23`），因此**看 `eff_qi/max_qi` 比看 `qi/max_qi` 更能判断剩余耐久**。
- 治疗以 `eff_qi` 封顶；`max_qi` **不随等级提升**（升级只加 `max_neili+5`、`max_jingli+3`，`feature/level.c:48-50`），转世才 +1000（`d/huashan/shandian.c:157`）。
- 精神三值同构：`jing` / `eff_jing` / `max_jing`，但 `eff_jing` 不受 `gain_qi` 加成（`recon-state.md` vital 组）。

## 1.4 技能 raw 与 eff：学的是 raw，打的是 eff

- `raw = query_skill(name, 1)` 是技能原始等级；`eff = query_skill(name)` 叠加了 `apply`、套装、经脉、已激发（mapped）技能（`feature/skill.c:148-171`）。
- `eff` 不是「等级」：同一 raw 在不同装备/激发下 eff 不同；`num/2` 的运算优先级只作用于套装加成项（`feature/skill.c:162`）。
- 学习、练习、研究判定用 raw（`cmds/skill/learn.c:149-154`、`practice.c:86-98`、`research.c:105-109`）；战斗结算用 eff。
- 升级阈值：累计 `learned > (lvl+1)^2` 才 +1 级，升级后 `learned` 清零而非扣减（`feature/skill.c:331-339`）。
- 硬上限：`lvl^3/10 <= combat_exp`，martial/poison 通用（`feature/skill.c:277-283`）。这条决定「经验不够时练到某级就练不动了」。

## 1.5 `busy` 是心跳计数，不是秒

- `busy` 是 `static mixed`，可能是 int 倒计时，也可能是闭包（`feature/action.c:3`、`:19-45`）；不能直接读字段。
- 每拍 `continue_action()` 把 int `busy` 减 1（`feature/action.c:51-58`），由角色心跳调用（`inherit/char/char.c:112-114`）。
- 驱动心跳约 2000 ms/拍（`ai-gateway-design.md` §1，未实测），因此 `busy=1` 约等于 2 秒，`busy=5` 约等于 10 秒——**这是按 2 s/拍推算，不是代码里的秒数**。
- 对外只取 `is_busy()` 布尔；需要原始值时用 `query_busy()` 并先 `intp()` 判断，闭包不可外泄（`feature/action.c:47-48`）。
- 不要用「睡 N 秒」来等 busy；用 tick 预算 + 快照复查。

## 1.6 金钱 / 银行 / 元宝是三套账

- **现金**是 `clone/money/*` 独立对象，不在 dbase；面额单位不同：金 10000、银 100、铜 1、千两银票 100000、千两金票 10000000（`clone/money/gold.c:14`、`silver.c:14`、`coin.c:14`、`cash.c:14`、`thousand-gold.c:16`）。
- **银行存款**是 dbase 字段 `balance`，单位铜，上限 1e9（`feature/banker.c:156`）。
- **元宝**是独立字段 `yuanbao`，不并入 `balance`（`cmds/usr/score.c:126-127`）。
- `MONEY_D->player_carry()` 返回「两黄金」近似值，且**忽略千两金票**；精确对账必须遍历 `present` 的 money 对象（`adm/daemons/moneyd.c:168-185`）。
- 任何「总资产」计算都要注明口径：现金折铜、银行存款、元宝三者相加没有游戏内含义，只是报表口径。交易细节与 `player_pay`/`player_carry` 的差异见 §1.11 与 `economy.currency`。

## 1.7 `quest` 字段只覆盖部分任务

- 玩家 `quest/*` 主要由 `questd` 写入 `kill` / `letter` 两类（`adm/daemons/questd.c:452-453`、`:558-613`）。
- `capture`/`deliver`/`explore`/`judge`/`search`/`shen`/`supply` 是**独立任务对象**，不写玩家 `quest/*`；`quest` 命令也只渲染 kill/letter（`cmds/usr/quest.c:73-84`）。
- 因此：`quest` 为空 **不等于** 没有任务；`quest` 非空 **也不等于** 只有这一类。
- 送货任务的真实判定对象是 `/clone/quest/deliver`；`adm/daemons/quest/deliver.c` 只是任务工厂（`rules.json` `quest.deliver`）。
- 未验证：独立任务对象是否有玩家可见的统一进度字段。

## 1.8 命令执行的三条工程约束

- **返回值不可信**：`learn.c` 有 7 处「明确拒绝却 return 1」（`recon-action.md` §6.1）；`go.c:164/166` 被守卫挡住也返回 1。成功与否只能靠状态差分（技能 raw、位置、资源、背包）。
- **限流**：每角色每秒最多 30 条命令，超过后 `process_input` 返回空串，表现为「无任何反应」（`clone/user/user.c:50`、`recon-action.md` §2）。AI 应控制在 ≤20 条/秒。
- **先查 busy / fighting**：`learn`、`practice`、`study`、`research`、`map`、`search`、`go` 等都会先判 `is_busy()`；busy 时插队只会得到拒绝。
- 执行入口只允许 `me->force_me(cmd)`（保留 alias 与 `this_player()`），**永远不要直接调 `main()`**（`recon-action.md` §2）。

## 1.9 不要做的只读误用

| 写法 | 你以为 | 实际会发生 | 证据 |
|---|---|---|---|
| `quest` | 查看当前任务 | 若 `auto_kill_quest_npc` 为真且任务 NPC 同房间，直接 `force_me("kill ...")` 开战 | `cmds/usr/quest.c:18-22` |
| `quest <npc>` | 询问任务 | 调 `ask_quest()` / `cancel_quest()`，改变任务状态 | `cmds/usr/quest.c:53-54` |
| `look` | 查看房间 | 遍历出口时 `find_object/load_object`，加载房间触发 `create/reset()` 刷 NPC | `cmds/std/look.c:189-194` |
| `look <人物>` | 查看他人 | 向被看者与房间其他人发 message，产生社交可见副作用 | `recon-state.md` side_effects |
| `hp` / `hp1` | 读取气血 | `tell_object` 写屏；且心跳每拍已调用 `hp1`，再调只是重复刷屏 | `cmds/usr/hp1.c:33`；`inherit/char/char.c:103` |
| `score` | 读取面板 | 内部 `query_entire_dbase()`、`seteuid`；非巫师看他人被拒，输出含大量字段 | `cmds/usr/score.c:39-53` |
| `banker check` | 查存款 | `balance<=0` 时 `set("balance",0)`，读命令里有写操作 | `feature/banker.c:6-13` |
| `query(<外部key>)` | 通用读取 | dbase 的 `query()` 会 evaluate 函数值属性，并回退 `default_ob` | `recon-state.md` security |

**结论**：状态读取只用网关快照（`aistated.c` 的固定白名单）与索引文件；不要用游戏命令做「探测」。战斗/死亡类副作用与死亡风险见 §1.12。

## 1.10 成长路径 17 条（按规则库组织）

说明：每条给「前置 / 消耗 / 失败原因 / 不可逆点」四项，并标注 `rules.json` 的规则 id 与主要证据行。数值细节回查 `rules.json` 对应 entry 的 `formulas_or_thresholds`。规则库共 20 条：本节 17 条是成长路径，另 3 条系统规则（经济/战斗/快照）见 §1.11–§1.13 与 §3.6。

### 1.10.1 拜师 / 门派 — `family.apprentice`

- 前置：目标在当前房间、清醒、`is_character`、带 `family` 映射；不能拜玩家；同门不能拜平辈/晚辈（对象 `generation >=` 自己时拒绝）；改投他人须连输两次 `apprentice` 确认叛师；正式成礼须对方 `pending/recruit` 指向自己（`cmds/skill/apprentice.c:31-104`）。
- 消耗：叛师清零 `weiwang`、`betrayer/times+1`、按旧门派记 `betrayer/<门名>`、删除 `quest` 与临时 `quest`（`cmds/skill/apprentice.c:93-98`）；被开除走 `skill_expell_penalty()`、删 `family`、改称号、强制昏迷（`cmds/skill/expell.c:42-47`）。
- 失败原因：对象无门派或是玩家、同门以下犯上、未 `recruit` 就拜、`expell` 对象不是自己弟子（`apprentice.c:47-58`、`expell.c:25-26`）。
- 不可逆点：**叛师是部分不可逆**——`weiwang` 直接归零，所有 martial 且 `valid_enable` 为 parry/dodge/throwing/force 的技能被 `delete`，其余 martial 若 ≥100 级被压到 100（`feature/skill.c:220-256`）；此后 `learn` 上限永久下降为 `master_skill - betrayer/times*2 - 1`（`cmds/skill/learn.c:153-154`）。
- 出师另算：玩家导师制出师需 `combat_exp >= 500000`、有 `p_master`、未 `out_master`，给 `masterbox` 并置 `zjvip/out_master`（`d/city/shengxiantang.c:368-389`）；徒弟 `combat_exp > 1000000` 后不再受教（`cmds/skill/learnto.c:26-27`）。按静态源码，「50k 出师」没有依据——50k 只是师门任务派发门槛（见 1.10.13），出师门槛是 500k。

### 1.10.2 请教 — `skill.learn`（learn / xue）

- 前置：不在 busy/fighting、房间非 `pigging`、同秒不能重复学；指定次数 1..30000；师傅在场、清醒、会该技能且 `master_skill>0`；非师徒须过 `recognize_apprentice`；`my_skill < master_skill` 且 `< master_skill - betrayer/times*2`；`valid_learn`、`can_learn` 通过（`cmds/skill/learn.c:73-160`）。
- 消耗：可用潜能每成功 1 次扣 1（`learn.c:169-170`、`:224`）；精力消耗实际为 0（`jing_cost` 初始化为 0，之后只 `*=2`，`learn.c:162-167`）；每次命令最多跑 800 次，其余 `call_out` 续（`learn.c:202`、`:234-237`）。
- 失败原因：同秒重复、次数越界、师傅不在/昏迷、`no_teach` 封锁、师傅技能不高于你、叛师导致上限下降、潜能不足（`learn.c:79-170`）。
- 收益：每次 `improve_skill(skill, 5+random((int+my_skill/4)/2))`（`learn.c:218-222`）；升级判定在 `improve_skill` 内。
- 不可逆点：`learned_points` 只增不减，潜能花掉不退回；技能等级只升不降（除非叛师被删/压级）。

### 1.10.3 练习 — `skill.practice`（practice / lian）

- 前置：不在 busy/fighting/pigging、环境无 `no_learn`/`no_fight`；必须已 `enable` 出特殊技能，且基本技能 > 特殊技能；`valid_learn`、`can_learn`、`can_improve_skill` 通过；次数 1..9999（`cmds/skill/practice.c:61-108`）。
- 消耗：无直接 `qi`/`jing` 扣除，由 `SKILL_D(skill)->practice_skill(me)` 自定；占用 busy 时间（`practice.c:123-125`）。
- 收益：每趟 `tmpi = 基本技能/5 + 1`；练习室 ×1.2，`db_exp` 状态 ×2（`practice.c:112-126`）。
- 失败原因：未 enable、基本技能不足、基本未超过特殊、次数越界、`can_improve_skill` 失败（`practice.c:83-108`）。
- 不可逆点：技能等级与熟练只增；无资源返还。

### 1.10.4 读书 — `skill.study`（study / du）

- 前置：不在 busy/fighting/pigging、环境无 `no_learn`/`no_study`；书在本人 inventory 且带 `skill` 映射；`literate>=1`；`combat_exp >= book->skill/exp_required`；书要求的前置技能达标；当前技能在 `[min_skill, max_skill]` 区间；`valid_learn`、`can_learn`、`can_improve_skill` 通过；次数 1..30000（`cmds/skill/study.c:68-156`）。
- 消耗：每行精耗 `max(10, (jing_cost*20 + difficulty - int)/20)`（`study.c:113-114`）；精不足会尝试 `force`/`regenerate`，失败则置 `jing=1` 并中断（`study.c:162-174`）。
- 收益：每行 `improve_skill(sname, literate/10 + 1)`（`study.c:176`）。
- 失败原因：没书、无 `skill` 映射、文盲、实战经验不足、前置技能不足、超出书的上/下限、精不足（`study.c:97-174`）。
- 不可逆点：精力与时间消耗；技能只增。

### 1.10.5 研究 — `skill.research`（research / yanjiu）

- 前置：不在 busy/fighting/pigging、环境无 `no_learn`/`no_fight`；技能已学且不是 `knowledge` 类；等级 ≥180 且 `< 400 + zhuanshi*50`；`valid_learn` 与 `valid_research` 同时通过；`can_learn`、`can_improve_skill` 通过；可用潜能 `>= times`；次数 1..30000（`cmds/skill/research.c:72-121`、`:196-200`）。
- 消耗：精力消耗为 0（`research.c:187-194`）；可用潜能每成功 1 次扣 1（`research.c:120-121`、`:235`）。
- 收益：每次 `improve_skill(skill, (improve-1)/2)`；`improve` 由相关技能加权、悟性、当前等级、房间 `research_improve` 共同决定（`research.c:164-186`、`:234`）。
- 失败原因：等级越界、潜能不足、无 `valid_research` 权限、精不足且不能 regen 时中断（`research.c:105-121`、`:205-219`）。
- 不可逆点：潜能与熟练只增不减；等级超过 `400+zhuanshi*50` 必须转世才能继续。

### 1.10.6 打坐 — `skill.dazuo`（dazuo / exercise）

- 前置：**`dazuo` 是别名，实际执行 `exercise`**（`cmds/skill/dazuo.alias:1`，不要引用不存在的 `dazuo.c`）；基本 `force>=10` 且已 `enable` 内功、该内功 `>=10`；不在 busy/fighting/pigging、环境无 `no_dazuo`；`qi >= exercise_cost` 且 `exercise_cost>=10`；`jing*100/max_jing >= 60`（`cmds/skill/exercise.c:18-55`）。
- 消耗：`qi -= exercise_cost`；无参数时 `exercise_cost = max_neili/3`，再以 `qi/2` 为上限，最低 10（`exercise.c:43-49`、`:152`）。
- 收益：`neili += 内功等级/5 + random(9) + exercise_cost`，内功技能 +`random(8)+8`；当 `neili >= 2*max_neili` 时 `max_neili+1`，硬顶 `query_neili_limit()`（`exercise.c:146-199`）。
- 失败原因：force 不足/未 enable 内功、qi 不足、jing 低于 60%、环境 `no_dazuo`（`exercise.c:18-55`）。
- 不可逆点：`max_neili` 提升**不可回退**（`rules.json` `reversible:"no"`）；qi 消耗不可退。

### 1.10.7 吐纳 — `skill.tuna`（tuna / respirate）

- 前置：**`tuna` 是别名，实际执行 `respirate`**（`cmds/skill/tuna.alias:1`）；`age>=14`；`force>=10`；不在 busy/fighting/pigging、环境无 `no_dazuo`；`jing >= respirate_cost`（默认 `max_jing*2/5`，最低 10）；`qi*100/max_qi >= 70`（`cmds/skill/respirate.c:48-81`）。
- 消耗：按每次 `jingli_gain` 扣 `jing`（`respirate.c:116-117`）。
- 收益：`jingli += gain`，`gain = 1 + (force/10)/2 + random(force/10)`，不超过本次 `respirate_cost`；`jingli >= 2*max_jingli` 且未超当前上限时 `max_jingli+1`（`respirate.c:96-145`）。
- 失败原因：年龄 <14、force <10、jing 不足、qi 低于 70%、环境 `no_dazuo`（`respirate.c:48-81`）。
- 不可逆点：`max_jingli` 提升不可回退（`reversible:"no"`）。

### 1.10.8 升级 / 点数 — `level.uplv`

- 前置：角色升级要求 `combat_exp >= level_max_exp(level)`；技能升级须有 `skill_point` 且目标技能 `lvl^3/10 < combat_exp`；天赋须有 `tianfu_point`（`feature/level.c:7-44`、`:125-149`）。
- 消耗：角色升级**不消耗** `combat_exp`（`level.c:51-69` 中 `set("combat_exp",0)` 的分支不可达）；技能点/天赋点各消耗 1（`level.c:105`、`:139`）。
- 收益：每升 1 级 `max_neili+5`、`max_jingli+3`；`level%3==0` 得技能点 +1，`level%10==0` 得天赋点 +1；天赋按 `random(400)` 分档给 str/int/con/dex（`level.c:49-104`）。
- 失败原因：`combat_exp` 未达阈值、无点数、经验不足以支持技能提升（`level.c:72-149`）。
- 不可逆点：等级、天赋分配不可回退（`reversible:"no"`）；天赋随机结果无法选择，只能接受。

### 1.10.9 每日签到 — `daily.daysign`

- 前置：`time()/86400 != last_day_sign/86400`，同一自然日只能一次（`cmds/usr/daysign.c:18-19`）。
- 消耗：每日一次，无其他消耗。
- 收益：`potential` 与 `combat_exp` 各加 `random(1000)+1000+times*500`；按概率得 `book_tianfu` 或 `putao`（`daysign.c:36-50`）。
- 失败原因：当日已签到（`daysign.c:18-19`）。
- 注意：`times>=6` 先置 6 再加 1，实际稳定为 7，潜能上限 `1000+999+7*500=5499`；断签（间隔 >1 天）`times` 归零（`daysign.c:21-36`）。
- 不可逆点：错过当天无法补签（`reversible:"no"`）。

### 1.10.10 在线奖励 — `daily.getreward`

- 前置：仅 `-online` 有门槛：`online_time >= 60*30` 秒，即 30 分钟（`cmds/usr/getreward.c:25-26`）。
- 消耗：领取后 `online_time` 清零（`getreward.c:38`）。
- 收益：`combat_exp += onlinetime`、`potential += onlinetime/2`、`balance += onlinetime`（铜钱）；超过 12 小时按 12 小时计（`getreward.c:30-37`）。
- 失败原因：在线不足 30 分钟（`getreward.c:25-26`）。
- 不可逆点：清零后超出 12 小时的部分不保留（`getreward.c:30`、`:38`）。
- 注意：`getreward -daysign` 与 `daysign` 逻辑完全相同，是重复入口（`getreward.c:40-87`）。

### 1.10.11 绘制地图 — `explore.map`（map here）

- 前置：在户外且非 clone 房间；未获 `map_all`，且该 `short` 未记录；`MAP_D->been_known(here)` 为真、环境无 `no_map`；`jing>=50`；`drawing>=30`；不在 busy（`cmds/std/map.c:49-111`）。
- 消耗：`jing -= 20+random(30)`；**注意先扣精再判 `drawing>=30`，drawing 不足也会被扣**（`map.c:104` vs `:106`）。
- 收益：记录 `map/<outdoors>`；`combat_exp += 100+random(lvl)`、`potential += 20+random((lvl-20)/5)`、`score += 1+random(3)`，潜能受上限截断（`map.c:116-148`）。
- 失败原因：非户外/神秘房间、已画过或已有全集、无 `MAP_D` 记录、`no_map`、`jing<50`、`drawing<30`（`map.c:49-111`）。
- 不可逆点：已画过的房间不会重复给收益（`reversible:"no"`）；绘图的 `lvl` 随 drawing 等级分段折算（`map.c:122-126`）。

### 1.10.12 搜索 — `explore.search`（search）

- 前置：不在 busy/fighting；环境 `no_search` 不能是 `"all"`；每次尝试要求 `qi>=30` 且 `jing>=30`（`cmds/std/search.c:24-31`、`:210-217`）。
- 消耗：每次 `qi-=25`、`jing-=25`；最多 6 次尝试，超过放弃（`search.c:202-220`）。
- 收益：成功获得物品（数量 `random(5)+1`），`score+1`；失败仅消耗气精并继续（`search.c:225-242`）。
- 失败原因：qi/jing<30、6 次未果、房间 `no_search="all"`（`search.c:202-217`、`:30-31`）。
- 命中率：`sum=(score>>7)` 上限 30，减去 `been/searched`，`random(sum+100)<93` 判失败；成功一次后 `been/searched+15`，同一房间后续收益递减（`search.c:133-157`、`:187`）。
- 不可逆点：`been/searched` 累积不可清零（`reversible:"partial"`）。

### 1.10.13 师门任务 — `quest.shimen`（quest）

- 前置：须为本门弟子（`who->family/family_name == 掌门门派`）；当前无未完成任务且未协助他人；`qi` 与 `eff_qi` 均不低于 `max_qi` 一半；`combat_exp>=50000` 后还须已历练 `out_family`、`score>=2000`、`weiwang>=20`、正邪与掌门不冲突；本周 `shimen/today < 3500`（`adm/daemons/questd.c:387-430`、`:461-504`）。
- **经验断点**：`combat_exp<30000` 只接送信任务；**`30000–49999` 直接拒绝**（提示「等实战经验达到五万再说」）；`>=50000` 才派击杀任务（`questd.c:432-458`）。
- 消耗：任务限时 `q/limit`；超时交付奖励减半/四分之一；放弃需回掌门处 `quest cancel`（`questd.c:682-695`、`:883-889`；`cmds/usr/quest.c:29-34`）。
- 收益：完成调用 `bonus(who,b,1)`，**固定给 1555 `combat_exp`、1555 `potential`、100 元宝、300 元宝票、`gongxian+1`、`shimen/today+1`**；`bonus()` 的 1555 与传入 `b["exp"]`/`b["pot"]` 无关（`questd.c:275-315`、`:904-905`）。`quest_count` 每 50 次触发 `special_bonus`，每 1000 次额外 `dan_jiuzhuan` 并 `quest_circle+1`（`questd.c:837-848`、`:897-901`）。
- 失败原因：非本门、已有任务、协助他人、气血不足、30k–49999 经验段、50k 后缺 `out_family`/`score`/`weiwang`/正邪不符、本周次数达 3500（`questd.c:387-504`）。
- 不可逆点：`shimen/today`、`quest_count`、`gongxian` 只增；叛师会删除 `quest`（`reversible:"partial"`）。
- 口径提醒：按任务面板经验推算收益会失真——面板显示的任务经验不等于 `bonus()` 实发（后者固定 1555）。

### 1.10.14 世界送货 — `quest.deliver`（deliver）

- 前置：向发货 NPC 索取货物需 `score>=1000`；负重校验 `当前负重 + 单件重量 < 最大负重`；任务 30 分钟存活；需多次往返，每次只交 1 件，`AMOUNT` 5-10（`clone/quest/deliver.c:120-121`、`:164-196`；`adm/daemons/quest/deliver.c:36-37`）。
- 消耗：每件货占负重；30 分钟限时；往返时间。
- 收益：每交 1 件给少量银两并累计 exp/pot/score；`combat_exp>200000` 奖励减半，`>400000` 再减半；奖励延迟结算，全部交完 `do_finish` 等 `bonus` 清空再销毁任务（`clone/quest/deliver.c:312-413`）。
- 失败原因：`score<1000`、负重不足、交的不是任务物品或任务已取消（`clone/quest/deliver.c:164-196`、`:295-307`）。
- 不可逆点：任务次数与已发奖励不可退；`bonus()` 固定 1555 仍覆盖传入值，`percent=100` 经 `×15/6` 后 pot/score 实际 ×2.5（`questd.c:232-248`、`clone/quest/deliver.c:413`）。

### 1.10.15 转世 — `reincarnate.shandian`（华山之巅 jieti）

- 前置：`combat_exp >= (400+zhuanshi*50)^3/10`（zhuanshi=0 时为 6,400,000）；四门宗师技能 `jiuyin-shengong`/`bluesea-force`/`never-defeated`/`kuihua-mogong` 至少一门 `>=400+zhuanshi*50`；`max_neili >= 10000+zhuanshi*5000`；`martial-cognize >= 300+zhuanshi*20`；不在 busy（`d/huashan/shandian.c:85-111`）。
- 消耗：删除上述四门宗师技能与 `martial-cognize`；`mud_age` 重置为 1036800（18 岁）；约 20 busy 过场（`shandian.c:117`、`:134-155`）。
- 收益：`zhuanshi+1`；`max_qi+1000`、`damage+50`、`attack+50`、`defense+50`；`max_neili+500`、`max_jingli+500`；`str/int/dex/con` 各 +1（`shandian.c:156-166`）。
- 失败原因：经验不足、宗师技能不足、内力不足、武学修为不足（`shandian.c:97-111`）。
- 不可逆点：**完全不可逆**（`reversible:"no"`），且转世数抬高后续所有门槛；执行前必须人工确认。
- 已知提示/判定不一致：提示「内力 1000+nl」，实际判定 `10000+nl`（`shandian.c:107-108`），别按提示准备。

### 1.10.16 副本 — `fuben.entry`（两套并行）

- 两套实现：A 套 `FUBEN_D` 注册 `heifeng`(team=5,1800s) 与 `wolong`(team=1,1800s)，由藏宝图物品触发；B 套 `fuben_huangling`/`fuben_jinbing`/`fuben_poyuan`/`fuben_wuguan` 由场景 NPC `ask_job` 创建（`adm/daemons/fubend.c:8-19`；`d/beijing/huangling.c:83-99`）。
- A 套前置：只有副本 owner 本人、队伍人数 ≤ team（最多 5）、队长带队、同 IP 禁止、killer 状态禁止、经验差 `min/(max/100)<50` 或 `max-min>2000000` 拒绝；每个 `enter` 只能进一次（`cmds/usr/fuben.c:55-105`、`:128`）。
- B 套前置：不支持组队（队里有玩家则拒绝）、须非 killer、`eff_qi==max_qi`、`eff_jing==max_jing`；每处每日次数 `cs`，荒岭实际只允许 1 次/天，其余 2 次/天（`d/beijing/huangling.c:55`、`:115`；`d/city/wuguan/qianting.c:12`、`:150`）。
- 消耗：A 套 1800 秒后清场；B 套 `fb_time=1600` 秒；B 套每次进入 `mun+1`，按天重置（`fubend.c:11-18`；`adm/daemons/fuben_huangling.c:4`、`:129-132`）。
- 失败原因：非 owner、人数超限、非队长、同 IP、经验差过大、killer、已进过一次；B 套受伤/带 killer/组队；次数用尽（`cmds/usr/fuben.c:55-105`；`d/beijing/huangling.c:55-99`）。
- 不可逆点：`reversible:"yes"`——次数按天重置；已得奖励不可退。
- 注意：A 套进入时把全队 `baozang` 等级设为队伍最高值，怪物按此强化（`cmds/usr/fuben.c:107-136`）；`fubend` 心跳 `(time()-time)` 恒为 0，超时清理由进入/离开路径触发（`fubend.c:47`）。

### 1.10.17 挂机 — `afk.system`（AFK）

- 前置（设计上）：文本配置驱动（`#NAME/#TYPE/#ROUND/#ROOM/#NEED/#MAX/#NPC/#DATA/#OBJ`），支持 study/research/derive/practice 分支（`adm/daemons/afkd.c:121-205`）。
- 消耗（设计上）：读书按 `cost` 扣 `jing`；研究 `learned_points += 1+research_cost`；感悟 `learned_experience += 100+research_cost*10`（`afkd.c:311-345`、`:431`、`:468`）。
- 失败原因：离开房间、失去书、潜能不足、条件不满足即 `me->delete("afk")`；非 admin 无法执行 `afk` 命令（`afkd.c:229-240`；`cmds/adm/afk.c:10-11`）。
- **关键结论：挂机未接通。** `AFK_D->check_user()` 在全库只有定义、没有任何调用点；启动命令只写 `afk/file` 与 `afk/room`，未启动循环（`afkd.c:620`；`cmds/adm/afk.c:38-41`）。启动入口还要求 `(admin)` 权限，普通玩家/AI 不可用。
- 不可逆点：`rules.json` 标 `unknown`——静态无法确认；**不要把挂机列为 AI 可用能力**，也不要按挂机收益做规划。

## 1.11 经济与交易（现金 / 银行 / 元宝 / 元宝票）

- 先分清四类资产：现金对象（`gold_money`/`silver_money`/`coin_money`/`cash_money`/`thousand-gold`）、银行 `balance`、`yuanbao`、`yuanbao_2`（元宝票）（`adm/daemons/moneyd.c:98-116`；`adm/daemons/questd.c:295-296`）。
- 面额：金 10000、银 100、铜 1、千两银票 100000、千两金票 10000000（`clone/money/gold.c:14`、`silver.c:14`、`coin.c:14`、`cash.c:14`、`thousand-gold.c:16`）。
- 银行上限 1e9；存款先 `start_busy(1)`，到顶直接拒绝（`feature/banker.c:154-157`）。
- 付款口径：`player_pay()` 只认四类现金，**不认千两金票**；不足返回 0（`adm/daemons/moneyd.c:98-121`）。
- 对账口径：`player_carry()` = `balance/10000 + gold + silver/100 + coin/10000 + cash*10`，含银行存款但忽略千两金票（`moneyd.c:168-186`）；快照 `money.carried_copper` 反而含 `thousand_gold`（`adm/daemons/aistated.c:700-709`）。三个口径不同，报表必须注明。
- 元宝与元宝票：任务 `bonus()` 给 `yuanbao+100`、`yuanbao_2+300`，都不并入 `balance`（`questd.c:295-296`）；快照 `money` 组只有 `yuanbao`，**没有 `yuanbao_2`**（`aistated.c:710-711`）。
- 交易前检查：①要付的钱是否在 `player_pay` 认可的四类里（千两金票要先兑换）；②`balance` 是否接近 1e9；③不要用 `banker check` 查余额（`balance<=0` 会写 0，`feature/banker.c:6-13`）。
- 不可逆点：存取/兑换/付款即时生效、无回滚；错误操作只能靠再次交易弥补。
- 规则：`economy.currency`。商店定价与实际汇率未实测。

## 1.12 战斗与死亡风险

- 伤害两段：`receive_damage(type, damage)` 扣 `qi` 或 `jing`，下溢写 `-1`；`receive_wound(type, damage)` 扣 `eff_qi`/`eff_jing`，同样下溢写 `-1`（`feature/damage.c:27-48`、`:58-92`）。治疗 `receive_heal` 以 `eff_*` 封顶（`damage.c:95-108`）。
- 一轮可双扣：`combatd do_attack()` 先 `receive_damage`，再按 `wounded` 判定 `receive_wound`（`adm/daemons/combatd.c:812`、`:816`）。看血要看 `eff_qi`，不是只看 `qi`。
- 昏迷：`unconcious()` 把 `qi/jing` 置 0、`disable_player`，`call_out("revive", random(100-con)+30)` 拍后复活（`damage.c:190-296`）。
- 死亡：玩家先 `revive(1)` 再走死亡流程，`qi/jing/eff` 各置 1、`ghost=1`、`move DEATH_ROOM`；NPC 在 `load_npc` 后 `destruct`（`damage.c:408-416`、`:486-497`、`:512-522`）。死亡会 `combat/dietimes+1`、留下尸体、清敌人（`damage.c:470-481`）。
- 死亡保护：玩家死亡写 `die_protect/last_dead` 与 `duration=2*60*60`（`damage.c:506-508`）；是否生效、如何消费需运行时验证（未验证）。
- 两个绕过战斗的死亡源：①condition daemon 在 `update_condition()` 里直接 `me->die()`（`kungfu/condition/ill_dongshang.c:20`、`ill_fashao.c:21`、`flower_poison.c:35` 等）；②`shadow/telnet.c` 把 `receive_damage`/`receive_wound`/`fight_ob`/`kill_ob`/`unconcious`/`die` 全部空实现（`shadow/telnet.c:72-105`），被 shadow 时没有伤害与死亡事件。
- 返回值不可信：`do_attack` 只在前置失败 `return 0`，主路径无返回值（`combatd.c:352`、`:359`、`:407`、`:880`）；`fight_ob`/`kill_ob` 是 `void`（`feature/attack.c:82`、`:113`）。命中/击杀只能靠 `damage`/`death` 事件或快照差分判断。
- 决策阈值：进战斗前看 `eff_qi/max_qi`、`eff_jing`、`enemy_count`、`no_fight`；`eff_qi` 低于 30% 停止非恢复动作；目标 `qi*3<=max_qi` 或 `jing*3<=max_jing` 且非 kill 关系会自动脱战（`combatd.c:850-862`），不要误判为「打不过逃了」。
- 规则：`combat.basics`。命中/招架/伤害系数公式仍未覆盖。

## 1.13 新角色出生流程（静态）

- 入口判定：登录时若未注册或没有 `character`，`startroom` 设为 `REGISTER_ROOM`（`/d/register/entry`，世外桃源）；若已有 `character` 但没有 `born`，直接进 `BORN_ROOM`（`/d/register/yanluodian`，阎罗殿）（`adm/daemons/logind.c:377-388`；`include/login.h:21-22`）。
- 推荐顺序（静态可走通）：世外桃源 → `north` → 方向房「心狠手辣」→ `out` → 阎罗殿 → `washto 30 13 24 13` → `pianshu msx` → `born 扬州人氏(新手推荐)`。
- 方向决定性格：`entry.c` 的 east/south/west/north 分别通往 光明磊落/狡黠多变/阴险奸诈/心狠手辣；离开方向房时由 NPC `check_leave` 写入 `character`（`d/register/entry.c:19-24`；`d/register/npc/li.c:44-49`）。`north` 对应「心狠手辣」。
- `washto`：参数依次为 臂力/悟性/根骨/身法，每个 13–30 且四数之和必须 80；写入四维并随机 `kar/per`，可反复执行直到满意（`d/register/yanluodian.c:207-262`）。臂力流示例 `30 13 24 13`（同文件 `:56`）。
- `pianshu msx`：调用 `UPDATE_D->born_player()` 随机 `special_skill` 天赋技能（不是四维），并置 `temp/tianfu`（`d/register/yanluodian.c:129-144`；`adm/daemons/updated.c:437-491`）。
- `born <地名>`：要求 `temp/washed` 与 `temp/tianfu` 都为真；`born 扬州人氏(新手推荐)` 目标 `/d/city/kedian`；会丢弃非护甲物品、设 `startroom/born/born_family`、`mud_age=0`、`age=14`、`newbie=1` 并 `save()`（`d/register/yanluodian.c:265-379`）。
- 不可逆点：`born` 落盘后静态源码未见回退入口；性格、四维与天赋技能一旦出生即定型（是否可用道具重置未验证）。
- 未验证：整条注册/出生链路未实测；`shuisheng` 的提示文案把三个方向都写成「往东」，以 `entry.c` 的 exits 为准。

---

# 第二层 按需系统查询

这一层不依赖当前角色状态，回答「这个东西是什么、在哪、有什么前置」。

## 2.1 三个索引文件

| 文件 | 条目数 | 字段 | 用途 |
|---|---|---|---|
| `ai/knowledge/commands.json` | 356 | `verb`、`file`、`category`、`admin_only`、`has_main`、`alias_of` | 查命令是否存在、是否巫师命令、是否别名、是否有 `int main(` |
| `ai/knowledge/skills.json` | 425 | `id`、`file`、`family_hint` | 查技能 id 与文件位置；**只表示静态存在，不表示可学** |
| `ai/knowledge/families.json` | 19 | `name`、`fame`、`source_line` | 查门派名望初值（`adm/daemons/familyd.c` 的 `family_fame`） |

索引由 `ai/tools/extract_index.py` 生成，纯 stdlib、可重复运行、UTF-8 无 BOM。字段语义与边界见 §2.5。

## 2.2 规则库 `rules.json`

- 20 条 entry，每条固定字段：`id`、`name`、`entry_files`、`preconditions`、`costs`、`effects`、`failure_reasons`、`formulas_or_thresholds`、`reversible`、`verified`、`citations`。
- 查法：先用 `id` 定位（如 `skill.learn`），再读 `preconditions` 与 `formulas_or_thresholds`；`citations` 里是 `file:line`，可回源码复核。
- `reversible` 语义：`yes` 可重复/可重置；`partial` 收益不可撤销但状态可再获取；`no` 永久；`unknown` 静态无法确认。
- 覆盖已扩展到 20 条：`economy.currency`（经济）、`combat.basics`（战斗/死亡）、`snapshot.fields`（快照字段契约）。仍未覆盖：命中/招架/伤害系数公式、房间系统、商店定价——这些只能用 `game-systems.md` 的源码直读结论，不得当作已核验规则。

## 2.3 系统路由表（九块）

| 块 | 规则 id | 主要 file:line | 本文档章节 |
|---|---|---|---|
| 资源 | `skill.dazuo` / `skill.tuna` / `level.uplv` | `feature/damage.c:45-48`、`clone/user/user.c:505-541` | §1.1–1.3 |
| 成长 | `skill.learn` / `skill.practice` / `skill.study` / `skill.research` | `feature/skill.c:281`、`:331-339` | §1.4、§1.10 |
| 任务 | `quest.shimen` / `quest.deliver` | `adm/daemons/questd.c:432-504`、`clone/quest/deliver.c:164-353` | §1.10.13–14 |
| 经济 | `economy.currency` | `adm/daemons/moneyd.c:90-186`、`feature/banker.c:6-18`、`:156` | §1.6、§1.11 |
| 战斗 | `combat.basics` | `feature/damage.c:27-92`、`:190-522`、`combatd.c:812-816` | §1.3、§1.9、§1.12 |
| 探索 | `explore.map` / `explore.search` | `cmds/std/map.c:104-148`、`cmds/std/search.c:133-220` | §1.10.11–12 |
| 转世 | `reincarnate.shandian` | `d/huashan/shandian.c:85-166` | §1.10.15 |
| 副本 | `fuben.entry` | `cmds/usr/fuben.c:55-136`、`fubend.c:8-19` | §1.10.16 |
| 挂机 | `afk.system` | `adm/daemons/afkd.c:620`、`cmds/adm/afk.c:10-11` | §1.10.17 |

## 2.4 三个典型查询流程

1. **「我能不能学某技能？」** → `skills.json` 确认 id 存在 → `rules.json` `skill.learn` 读前置 → 取快照 `potential`、`learned_points`、`combat_exp`、该技能 raw、师傅 `master_skill` → 逐条比对（§3.3.2）。注意 `learn` 需要师傅在场且 `master_skill > raw`。
2. **「这条命令安全吗？」** → `commands.json` 查 `category`/`admin_only`/`has_main`/`alias_of` → 若 verb 是 `quest`/`look`/`score`/`hp` 直接按 §1.9 判为「不可用于只读探测」→ 别名命令按 `alias_of` 找真实实现（如 `dazuo → exercise`）。
3. **「门派名望多少？」** → `families.json` 查 `name`/`fame`/`source_line`；名望是**初值**，运行时可增减，单门派上限 10 亿（`adm/daemons/familyd.c:12`、`:315-337`），要实时值必须走快照/官方查询，不能用索引。

## 2.5 索引边界（必须读）

- 索引只做**静态提取**：`has_main` 只判断文本是否含 `int main(`；`admin_only` 只按路径含 `adm/arch/wiz/imm`；`alias_of` 只存 `.alias` 文件原文。它们都不做运行时权限判定（真实权限还有 `wizardp`、`valid_grant`、`SECURITY_D`）。
- `has_main=false` 的 4 个文件（`cmds/std/vote/chblk.c`、`cmds/std/vote/unchblk.c`、`cmds/usr/tops.c`、`cmds/usr/who.c`）是辅助/被调用文件，不是可执行命令入口。
- `skills.json` 只有 425 个顶层 `.c`；子目录下 426 个 `.c` 是绝招实现（如 `bahuang-gong/powerup.c`），不是技能本体；`family_hint` 因此恒为 `null`（顶层无父目录可归组）。
- `commands.json` 不含房间 `add_action`、隐藏动作、emote/channel 兜底；网关的 `available_actions` 也标 `complete:false`——**「索引里没有」不等于「游戏里没有」，但「索引里有」也不等于「运行时可用」**。
- 索引中的中文全部来自源文件（GB18030 回退解码），未做语义校正；别名内容保留原文（可能带换行）。

---

# 第三层 角色相关实时判断

这一层每次都不同，必须结合快照与事件。所有判断字段都来自 §3.6 的字段契约，先读 §3.6 再读场景清单。

## 3.1 一次动作的闭环

```
快照 before ──► 门禁检查 ──► force_me(cmd) ──► 同步文本
     ▲                                          │
     └──── 快照 after / 事件 / delta ◄──────────┘
```

1. **before**：取白名单标量快照（位置、`qi/eff_qi/max_qi`、`jing`、`neili`、`potential`、`learned_points`、`combat_exp`、`busy`、`enemy_count`、`quest` 键集合、技能 raw）。
2. **门禁**：`is_busy()`、`is_fighting()`、`living()`、`in_input()`/`in_edit()`、`food/water`、目标是否存在。
3. **执行**：只走 `me->force_me(cmd)`，外面 `catch()`；限速 ≤20 条/秒。
4. **after**：比较位置、技能 raw、资源、背包、`quest` 键；不要用返回值判定。
5. **事件**：`damage`/`wound`/`heal`/`death`/`move`/`command`/`net_dead`/`reconnect` 以及 30 秒快照差分会补齐延迟效果。

## 3.2 动作前必查门禁

| 字段 | 条件 | 不满足时 |
|---|---|---|
| `busy` | `is_busy()==0` | 等待，不插队（`learn.c:76`、`go.c:68`） |
| `fighting` | 非战斗，除非本次就是战斗动作 | 先脱离或结束战斗 |
| `living` / `is_ghost` / `disable_type` | 活着且非昏迷 | 停止一切主动动作，走复活/恢复流程 |
| `qi` / `eff_qi` | 打坐要 `qi>=cost`；师门任务要两者 ≥ `max_qi/2` | 先恢复或降低消耗 |
| `jing` | 打坐 `jing*100/max_jing>=60`；吐纳 `qi*100/max_qi>=70` 且 `jing>=cost` | 先 `exert regenerate`/休息 |
| `food` / `water` | `>0` | 先吃喝，否则饥渴 condition 会持续掉血 |
| `in_input` / `in_edit` | 均为 0 | 绝不强插命令（会污染输入） |
| `killer` | 副本/部分任务要求为空 | 先消 killer 或改计划 |
| 房间 `no_fight` / `chat_room` | 允许战斗 | 换房间或改计划 |
| `net_dead` / `interactive` | 已绑定且未断线 | 解绑/重登，不继续执行 |

## 3.3 分场景判断清单

### 3.3.1 战斗

- 入场前看 `eff_qi/max_qi`（不是 `qi/max_qi`）、`eff_jing`、`enemy_count`、房间 `no_fight`；`qi` 可能为 `-1`，不要当 0。
- 战斗中消费 `damage`（伤害与治疗共用）与 `death` 事件；死亡事件在 NPC `destruct` 前发出（`feature/damage.c:500-501`、`:520-522`），但**condition daemon 可能直接 `die()`**（`kungfu/condition/ill_dongshang.c:20` 等），所以收到 `death` 后仍要快照确认。
- 逃跑/脱战：`remove_all_enemy()` 等由动作触发；不要直接改 `enemy` 数组。
- 低血阈值由策略决定，但 `eff_qi` 低于 30% 时建议停止一切非恢复动作。

### 3.3.2 学艺（learn/practice/study/research）

- 先算三件事：可用潜能 `potential-learned_points` 是否 ≥ 次数；目标技能 raw 是否满足 `lvl^3/10 <= combat_exp`；是否有叛师惩罚 `betrayer/times`。
- `learn` 还要师傅在场、清醒、`master_skill > raw`；`no_teach` 可能按技能封锁（`learn.c:127-138`）。
- 成功判定：技能 raw 增加或 `learned` 增加 + `learned_points` 增加；**不要看返回值**。
- 一次命令可能因 800 次上限 `call_out` 续做（`learn.c:202`），期间不要重复发同类命令。

### 3.3.3 打坐 / 吐纳

- 打坐消耗 `qi`、吐纳消耗 `jing`；两者都要求 `force>=10` 且已 enable 内功（`exercise.c:18-34`、`respirate.c:51-52`）。
- `max_neili` 只在 `neili >= 2*max_neili` 时 +1，且硬顶 `query_neili_limit()`；`max_jingli` 同理（`exercise.c:161-199`、`respirate.c:129-145`）。
- 不要用「打坐 N 秒」估算收益：每次心跳推进，收益含随机项。

### 3.3.4 任务

- 先读 `quest/*` 的键；**空不代表没任务**（§1.7）。
- 30k–49999 经验段不要尝试师门任务，会直接被拒（`questd.c:455-458`）。
- 50k 后先确认 `out_family`、`score>=2000`、`weiwang>=20`、正邪关系（`questd.c:461-490`）。
- 周次数 `shimen/today < 3500`；接近上限时切换其他收益路径。
- 收益预期用 `bonus()` 固定 1555，不要用任务面板数字（§1.10.13）。

### 3.3.5 交易 / 资产

- 三套账分开取：现金（遍历 `present` 的 money 对象）、`balance`、`yuanbao`；不要用 `player_carry()` 做精确对账（§1.6）。
- 存款上限 1e9；接近上限时先消费/转移，否则存款动作会被拒（`feature/banker.c:156`）。
- 不用 `banker check` 查余额（会写 0）；用快照 `balance`。

### 3.3.6 副本

- 先判断是 A 套还是 B 套：A 套藏宝图 + owner + 队伍；B 套 NPC `ask_job` + 单人。
- A 套查 owner、队伍人数、队长、同 IP、killer、经验差；B 套查 `eff_qi==max_qi`、`eff_jing==max_jing`、killer、每日次数。
- A 套进入会按队伍最高 `baozang` 强化怪物，队伍强弱差距过大时先调整。

### 3.3.7 转世

- 不可逆，执行前必须：四项门槛全查、确认要删的四门宗师技能与 `martial-cognize`、确认 `zhuanshi` 目标、人工确认。
- 注意提示与判定不一致（§1.10.15），按源码判定准备 `max_neili`。

### 3.3.8 挂机

- 结论：不可用（§1.10.17）。任何「挂机收益」规划都应改为在线循环 + 显式动作。

## 3.4 事件与快照差分

- 事件：网关实际推送 `text`、`damage`（伤害与治疗共用）、`death`、`room`、`command`（`adm/daemons/aigatewayd.c:1267-1334`）；协议层另有 `state`/`login`/`logout` 等（`ai-gateway-protocol.md` §4）。设计文档里的 `wound`/`heal`/`move` 是内部插桩名，已分别并入 `damage` 与 `room`。
- 快照差分是校准通道：`heal_up()` 直接写 `qi/jing`（`feature/damage.c:537`、`:575-612`）、`shadow/telnet.c` 整体旁路、condition daemon 直接 `die()`、登录 restore——这些都不产生事件（`recon-events.md` §2）。
- 因此：**事件负责亚分钟精度，快照负责最终一致**；每 30 秒对齐一次，序号跳号时置 `dirty` 并等快照。
- 任何 hook 都不执行 AI 动作；AI 只在心跳边界消费队列。

## 3.5 不确定性与停机条件

- 所有规则 `static-only`；运行时以快照为准。冲突时：快照 > 事件 > 文本 > 返回值。
- 标「未验证」的条目（`relay_message`/`catch_tell` 缺失、AFK、`look` 触发的 reset 具体表现、心跳精确毫秒）不得作为关键决策依据。
- 立即停机并上报：死亡/昏迷风险、连续 3 次动作无状态变化、资源低于策略阈值、快照与事件矛盾、`interactive(me)` 变真（玩家接管）、`net_dead`。
- 不可逆动作（叛师、转世、删除技能、清空名望）一律需要人工二次确认。

## 3.6 如何读快照（字段契约）

- 唯一来源：`/adm/daemons/aistated.c` 的 `query_snapshot()`，固定白名单，只给标量/字符串/临时 sid，不返回对象或 mapping 引用（`adm/daemons/aistated.c:737-771`）。
- 12 个分组：identity、demographics、level、attributes、vitals、state、room、skills、inventory、equipment、money、quest（`aistated.c:756-769`）。
- level：`combat_exp`、`next_exp`、`potential_total/spent/available/limit/room`、`experience_total/spent/available/limit`、`skill_point`、`tianfu_point`（`aistated.c:263-290`）。
- vitals：`qi`、`eff_qi`、`max_qi`、`qi_max_eff`、`jing`、`eff_jing`、`max_jing`、`neili`、`max_neili`、`neili_limit`、`jingli`、`max_jingli`、`jingli_limit`、`craze`、`food`、`water`（`aistated.c:317-348`）。
- state：`busy`、`busy_kind(none/int/function)`、`busy_ticks`、`fighting`、`enemy_count`、`living`、`ghost`、`conditions`、`killer_ids`、`want_ids`（`aistated.c:350-487`）。
- skills：`name`、`raw`、`eff`、`learned`、`mapped`、`prepared`（`aistated.c:536-580`）。
- money：`carried{gold,silver,coin,cash,thousand_gold}`、`carried_copper`、`bank`、`yuanbao`；**没有 `yuanbao_2`**（`aistated.c:662-713`）。
- quest：`present`、`type`、`id`、`name`、`place`、`time`、`limit`、`level`、`info`、`quest_count`；只覆盖 kill/letter（`aistated.c:715-733`；`questd.c:452-453`；`cmds/usr/quest.c:73-84`）。
- 七组必须分清的语义：`combat_exp`≠`experience`；`potential_total`≠`spent`≠`available`；`qi`≤`eff_qi`≤`max_qi`≤`qi_max_eff`；技能 `raw`≠`eff`；`busy` 是拍不是秒；`money` 是现金/银行/元宝三账加元宝票；`quest.present=0` 不代表没任务。
- 读法顺序：`state`（门禁）→ `vitals`/`level`（资源）→ `quest`/`skills`（目标）→ `room`（位置与出口）。
- 边界：`available_actions` 标 `complete:false`；`skills`/`conditions`/`inventory` 有上限截断；`identity` 的 sid 只在单次快照内有效；快照不返回 `query_entire_dbase()`/`query_skills()`/`query_condition()`。
- 事件与快照：hook 事件为 `text`/`damage`/`death`/`room`/`command`（`adm/daemons/aigatewayd.c:1267-1334`）；协议层另有 `state`/`login`/`logout` 等（`docs/ai-gateway-protocol.md` §4）。事件负责亚分钟精度，`state` 差分的最终校准仍以快照为准。
- 规则：`snapshot.fields`。字段截断上限与 `meta` 内容未逐项实测。

---

# 附录 A：20 条规则速查

| # | 规则 id | 一句话 | 可逆性 |
|---|---|---|---|
| 1 | `family.apprentice` | 拜师/叛师/开除/出师；叛师清零威望并删技能 | partial |
| 2 | `skill.learn` | 请教；潜能 1/次，上限受师傅与叛师次数限制 | partial |
| 3 | `skill.practice` | 练习；基本技能驱动收益，需已 enable | partial |
| 4 | `skill.study` | 读书；精耗换技能，受书与 literacy 限制 | partial |
| 5 | `skill.research` | 研究；180 级起，潜能 1/次，400+转世×50 封顶 | partial |
| 6 | `skill.dazuo` | 打坐=exercise；qi 换 neili/max_neili | no |
| 7 | `skill.tuna` | 吐纳=respirate；jing 换 jingli/max_jingli | no |
| 8 | `level.uplv` | 升级不扣经验；3 级技能点、10 级天赋点 | no |
| 9 | `daily.daysign` | 每日签到；pot/exp 随连签，稳定 7 天 | no |
| 10 | `daily.getreward` | 在线奖励；30 分钟门槛，12 小时封顶 | no |
| 11 | `explore.map` | 绘图；jing+drawing 换 exp/pot/score | no |
| 12 | `explore.search` | 搜索；每次气精 25，最多 6 次 | partial |
| 13 | `quest.shimen` | 师门；30k 断点、50k 门槛、bonus 固定 1555 | partial |
| 14 | `quest.deliver` | 送货；score≥1000、负重、30 分钟 | partial |
| 15 | `reincarnate.shandian` | 转世；四项门槛，删技能重置年龄 | no |
| 16 | `fuben.entry` | 副本两套；A 套队伍/IP，B 套单人/每日 | yes |
| 17 | `afk.system` | 挂机设计存在但未接通 | unknown |
| 18 | `economy.currency` | 现金/银行/元宝/元宝票；player_pay 不认千两金票 | partial |
| 19 | `combat.basics` | 伤害/昏迷/死亡/复活；condition 与 shadow 可绕过 | partial |
| 20 | `snapshot.fields` | 快照 12 组字段契约；raw/eff、四值、三账分离 | yes |

# 附录 B：已知提示/判定不一致

| 项 | 提示/表面 | 实际判定 | 证据 |
|---|---|---|---|
| 转世内力 | 「内力没有达到 1000+nl」 | `10000+zhuanshi*5000` | `d/huashan/shandian.c:107-108` |
| 荒岭副本次数 | 「2 次/天」 | `mun<=cs(0)` 实际 1 次/天 | `d/beijing/huangling.c:55`、`:115` |
| 签到连签 | 上限 6 天 | `times>=6` 先置 6 再 +1，稳定 7 | `cmds/usr/daysign.c:21-36` |
| 师门任务收益 | 任务面板经验 | `bonus()` 固定 1555 | `adm/daemons/questd.c:275-283` |
| 升级消耗 | 可能扣 `combat_exp` | `set("combat_exp",0)` 不可达，升级不扣 | `feature/level.c:51-69` |
| 体会上限 | 用潜能上限比较 | `improve_experience` 用 `potential_limit` | `clone/user/user.c:562` |

# 附录 C：未验证清单

- `relay_message` 全库无定义、`catch_tell` 无实现：非 interactive 角色的输出捕获行为未实测（`recon-action.md` §3.2）。
- AFK 是否真的从不运行：静态确认 `check_user()` 无调用点，但运行时是否有其他路径启动未验证。
- `look` 触发 `load_object` 后 `reset()` 的具体表现（刷多少 NPC、是否影响任务）未实测。
- 驱动心跳是否严格 2000 ms、`busy` 每拍是否恒定减 1：静态只确认代码顺序，实际节拍未实测。
- `questd.c:1137` 的 `delete_temp("quest/next_level",)` 尾逗号是否能编译：未验证，不应依赖。
- 所有门派的实际名望增减、首席奖励领取条件在运行时的表现：静态规则已核验，运行时未实测。
- 索引文件只反映静态文件存在；动态加载/热更新新增的命令与技能未覆盖。
- 新角色注册/出生链路（`/d/register/entry` → `roomn` → `yanluodian` → `washto`/`pianshu`/`born`）只做了静态走查，未实测；入口选择与 `logind.c` 的实际跳转以运行时为准。
- 死亡保护 `die_protect` 的实际生效范围、`shadow/telnet.c` 在真实会话中触发条件、货币存取的实际到账：均未实测。

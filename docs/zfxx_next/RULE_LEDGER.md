# 源码规则台账（RULE_LEDGER）

> **生成产物，请勿手改。** 生成方式：`cd zfxx_next && py -3 verify/build_rule_ledger.py`。
> 更新时间：2026-11-28T14:46:15+08:00（与 `content/data/rule_ledger.json` 的 `generated_at` 一致）。
> 源码根：`mudlib`（只读）；HEAD：`119de2a7`；门禁基线：5163 passed, 8 skipped, 2 xfailed, exit 0。

## 口径限制

- 规则族是台账单位，不是单条招式；总数、抽取数、生效数分列。
- `wired` 只表示「数据存在且能找到运行时消费者」，不代表 100% 生效；生效率 = `wired / total`。
- 源码统计是静态文本扫描，不执行 LPC、不展开 inherit 链；`new_calls` 含全部对象创建，不等同于动态 NPC。
- 原服只读；本台账不改 `mudlib`。

## 汇总（共 13 个规则族；扫描 13035 个 .c 文件）

<!-- LEDGER_FAMILIES_START -->
| 规则族 | 源码范围 | 源码文件 | 规则总量 | 已抽取 | 已生效 | 显式延后 | 缺失 | 状态 | 生效率 |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| perform | 招式（perform / exert） | 692 | 692 | 692 | 25 | 0 | 0 | wired | 3.6% |
| damage_hook | 伤害钩子（hit_ob / valid_damage / force_hit_ob） | 222 | 229 | 229 | 160 | 0 | 0 | wired | 69.9% |
| npc_behavior | NPC 静态行为（npc_behavior_full） | 1345 | 1490 | 1490 | 1490 | 0 | 0 | wired | 100.0% |
| city_npc_combat | 城市 NPC 战斗（city_npc_combat） | 87 | 116 | 116 | 116 | 0 | 0 | wired | 100.0% |
| economy | 经济（economy_full） | 127 | 196 | 196 | 196 | 0 | 0 | wired | 100.0% |
| social | 社交（social_full） | 38 | 924 | 924 | 924 | 0 | 0 | wired | 100.0% |
| virtual_room | 虚拟坐标房间（virtual_rooms） | 2 | 2 | 2 | 2 | 0 | 0 | wired | 100.0% |
| entry_point | 非 exits 入口（entry_points） | 47 | 40 | 40 | 31 | 9 | 0 | wired | 77.5% |
| world | 世界（world_full） | 5203 | 4774 | 4774 | 4774 | 0 | 0 | wired | 100.0% |
| room_action | 房间动作（room_actions） | 182 | 61 | 61 | 12 | 0 | 0 | wired | 19.7% |
| quest | 任务接收点（quest_supply / explore / search / deliver） | 16 | 144 | 144 | 144 | 0 | 0 | wired | 100.0% |
| quest_mirror | 宝镜任务（quest_mirror） | 7 | 26 | 26 | 26 | 0 | 0 | wired | 100.0% |
| quest_shen | 师门/追杀任务（quest_shen） | 10 | 13 | 13 | 13 | 0 | 0 | wired | 100.0% |
<!-- LEDGER_FAMILIES_END -->

状态说明：`wired`=有运行时消费者（部分生效看生效率）；`in_data`=已抽取未接线；`deferred`=显式延后；`missing`=无数据。

## 各族明细与证据

### `perform` — 招式（perform / exert）

- 状态：**wired**（wired 25/692，生效率 3.6%）
- 抽取：total=692，in_data=692，wired=25，deferred=0，missing=0
- 源码范围：`kungfu/skill/**/*.c 的 perform/exert 函数定义`；本次 scope 内 1944 个文件，相关命中 692 个文件
- 源码统计：perform 定义=528，exert 定义=164
- 证据：
  - `content/data/perform_rules.json:stats.total=692（528 perform + 164 exert）`
  - `content/data/perform_effects.json:effects=29、executable=25`
  - `kungfu/skill/enmeiryu/shiden.c:45（target busy 样本）`
  - `kungfu/skill/xiyang-jian/lian.c:38（perform 内 query_skill_mapped 门）`
- 备注：
  - 源码扫描 perform_defs + exert_defs 应与 692 完全一致；不一致会进 unresolved。
  - wired=25 只表示 25 条有可执行效果表；其余 667 条已抽取但无执行器。

### `damage_hook` — 伤害钩子（hit_ob / valid_damage / force_hit_ob）

- 状态：**wired**（wired 160/229，生效率 69.9%）
- 抽取：total=229，in_data=229，wired=160，deferred=0，missing=0
- 源码范围：`kungfu/skill/**/*.c 的 hook 函数定义（排除 prototype/继承基类）`；本次 scope 内 1944 个文件，相关命中 222 个文件
- 源码统计：hook 定义=231
- 证据：
  - `content/data/damage_hook_policy.json:counts total=229（34+192+3）`
  - `content/data/damage_hooks_static.json:counts.total=160`
  - `kungfu/skill/feitian-yujianliu.c:293（hit_ob 样本）`
- 备注：
  - 策略表排除的 2 条定义由脚本自动算出并写入 unresolved（当前为 jiechen-dao.c:121、qufannao-zhi.c:147）。
  - wired=160 为静态表已接执行路径的钩子；其余 69 条已抽取未接线。

### `npc_behavior` — NPC 静态行为（npc_behavior_full）

- 状态：**wired**（wired 1490/1490，生效率 100.0%）
- 抽取：total=1490，in_data=1490，wired=1490，deferred=0，missing=0
- 源码范围：`d/**/npc、clone/npc、adm/npc、fuben/**/npc 的 NPC 源文件`；本次 scope 内 7885 个文件，相关命中 1345 个文件
- 源码统计：inherit NPC=1345
- 证据：
  - `content/data/npc_behavior_full.json:stats.candidates=1489、dynamic_npcs=1`
  - `d/fuben_wutad/wuxita.c:30（create() 内 new() 动态 NPC 生成点）`
  - `d/fuben_wutad/npc/wmxke.c:30（lvl=sllv*10 公式）`
- 备注：
  - wired=1490：静态 1489 + 动态 1（wmxke）均已被运行时数据读取。
  - new_calls 是全部对象创建命中，不等同于动态 NPC 数；动态 NPC 以数据 sidecar 为准。

### `city_npc_combat` — 城市 NPC 战斗（city_npc_combat）

- 状态：**wired**（wired 116/116，生效率 100.0%）
- 抽取：total=116，in_data=116，wired=116，deferred=0，missing=0
- 源码范围：`d/city/** 的 NPC 候选（含 1 个动态 wmxke 引用）`；本次 scope 内 473 个文件，相关命中 87 个文件
- 源码统计：inherit NPC=87
- 证据：
  - `content/data/city_npc_combat.json:stats.candidates=115、dynamic_npcs=1`
  - `content/data/city_npc_combat.json:stats.no_fight_rooms=108`
- 备注：
  - wired=116：静态 115 + 动态 1；no_fight 房 108 条。

### `economy` — 经济（economy_full）

- 状态：**wired**（wired 196/196，生效率 100.0%）
- 抽取：total=196，in_data=196，wired=196，deferred=0，missing=0
- 源码范围：`拍卖/银行/寄售/典当/修理/兑换/配方/货币的源码证据点`；本次 scope 内 432 个文件，相关命中 127 个文件
- 源码统计：add_action=80，new() 调用=176
- add_action 命令：total=80，unique=47，示例 `do_check`, `do_locate`, `do_task`, `do_give`, `do_give`
- 证据：
  - `content/data/economy_full.json:stats.citations=196`
  - `adm/daemons/saled.c:132（寄售托管费样本）`
  - `adm/daemons/auctiond.c:91（拍卖扣款样本）`
- 备注：
  - total 取 citations（196 条源码证据），不是「玩法规则」条数；operational 计数见 stats。

### `social` — 社交（social_full）

- 状态：**wired**（wired 924/924，生效率 100.0%）
- 抽取：total=924，in_data=924，wired=924，deferred=0，missing=0
- 源码范围：`频道/表情/帮会/队伍/关系/排行榜源码`；本次 scope 内 431 个文件，相关命中 38 个文件
- 源码统计：add_action=29，place_npc=13
- add_action 命令：total=29，unique=4，示例 `do_check`, `do_locate`, `do_task`, `do_give`, `do_give`
- 证据：
  - `content/data/social_full.json:counts.channels=16、emotes=908`
  - `content/data/social_full.json:counts.provenance_refs=1387`
- 备注：
  - total = 16 频道 + 908 表情；帮会/队伍等按其 counts 另列。

### `virtual_room` — 虚拟坐标房间（virtual_rooms）

- 状态：**wired**（wired 2/2，生效率 100.0%）
- 抽取：total=2，in_data=2，wired=2，deferred=0，missing=0
- 源码范围：`langhuan7 / wuxita 两族 varargs create(int x,int y,int z)`；本次 scope 内 5 个文件，相关命中 2 个文件
- 源码统计：set("exits")=2，set("action_list")=1
- 证据：
  - `content/data/virtual_rooms.json:families=2`
  - `d/fuben_langhuan/langhuan7.c:4（varargs create）`
  - `d/fuben_wutad/wuxita.c:7（varargs create）`
- 备注：
  - provider 已接 world.py；D-41 走廊无描述由内核兜底。

### `entry_point` — 非 exits 入口（entry_points）

- 状态：**wired**（wired 31/40，生效率 77.5%）
- 抽取：total=40，in_data=40，wired=31，deferred=9，missing=0
- 源码范围：`马车 goto / 副本报名等非出口入口`；本次 scope 内 7636 个文件，相关命中 47 个文件
- 源码统计：入口 add_action=48
- 证据：
  - `content/data/entry_points.json:stats.entries_total=40、deferred_rooms=9`
  - `d/gaibang/undertre.c:20（马车 goto 入口样本）`
- 备注：
  - 已入世界可达性模型（reachability_full.json）；deferred 9 = 帮会 7 + 卧龙 2。

### `world` — 世界（world_full）

- 状态：**wired**（wired 4774/4774，生效率 100.0%）
- 抽取：total=4774，in_data=4774，wired=4774，deferred=0，missing=0
- 源码范围：`所有房间源文件（inherit ROOM / set("exits")）`；本次 scope 内 8044 个文件，相关命中 5203 个文件
- 源码统计：inherit ROOM=5121，set("exits")=5106
- 证据：
  - `content/data/world_full.json:stats.rooms=4774、exits_resolved=10764`
  - `content/data/world_full.json:stats.exits_unresolved=7（坐标变量）`
  - `content/data/reachability_full.json（可达 3947=82.677%）`
- 备注：
  - wired=4774 表示全部房间已入数据；可达 3947（82.677%）是另一维指标。

### `room_action` — 房间动作（room_actions）

- 状态：**wired**（wired 12/61，生效率 19.7%）
- 抽取：total=61，in_data=61，wired=12，deferred=0，missing=0
- 源码范围：`房间 set("action_list") / add_action 命中`；本次 scope 内 8044 个文件，相关命中 182 个文件
- 源码统计：set("action_list")=183
- 证据：
  - `content/data/room_actions.json:stats.entries=61、implemented=12`
  - `content/data/room_actions.json:stats.unimplemented=49`
  - `d/baituo/storeroom.c:27（add_action do_open 样本）`
- 备注：
  - wired=12 为已实现动作；49 条 unimplemented 尚未接线（非显式 deferred）。

### `quest` — 任务接收点（quest_supply / explore / search / deliver）

- 状态：**wired**（wired 144/144，生效率 100.0%）
- 抽取：total=144，in_data=144，wired=144，deferred=0，missing=0
- 源码范围：`adm/daemons/quest/*.c + npcd place 池 + clone/quest/*`；本次 scope 内 18 个文件，相关命中 16 个文件
- 源码统计：new() 调用=35，place_npc=13
- 证据：
  - `kernel/zfxx_kernel/data/quest_supply.json:counts.registered=24`
  - `kernel/zfxx_kernel/data/quest_explore.json:counts.registered=18`
  - `kernel/zfxx_kernel/data/quest_search.json:counts.registered_total=60`
  - `kernel/zfxx_kernel/data/quest_deliver.json:counts.receiver_pool=41`
- 备注：
  - 144 个静态接收点 = 24+18+60+42；connected 可玩 23、full 129。
  - search/deliver 的运行时随机 NPC 原服为动态生成，内核用固定真实 NPC 近似。

### `quest_mirror` — 宝镜任务（quest_mirror）

- 状态：**wired**（wired 26/26，生效率 100.0%）
- 抽取：total=26，in_data=26，wired=26，deferred=0，missing=0
- 源码范围：`clone/quest/mirror.c + questd 状态机`；本次 scope 内 9 个文件，相关命中 7 个文件
- 源码统计：new() 调用=23
- 证据：
  - `kernel/zfxx_kernel/data/quest_mirror.json:deferred=10`
  - `kernel/zfxx_kernel/data/quest_mirror.json:items=16`
- 备注：
  - deferred=10 为默认 955 世界不可达（C-05 等）；任务运行时未完整接入。

### `quest_shen` — 师门/追杀任务（quest_shen）

- 状态：**wired**（wired 13/13，生效率 100.0%）
- 抽取：total=13，in_data=13，wired=13，deferred=0，missing=0
- 源码范围：`13 门派 shennpc + 2 分支（飞贼/反贼）+ 21 place`；本次 scope 内 18 个文件，相关命中 10 个文件
- 源码统计：new() 调用=9，set_skill=351，map_skill=175
- 证据：
  - `kernel/zfxx_kernel/data/quest_shen.json:families=13`
  - `kernel/zfxx_kernel/data/quest_shen.json:branches=2`
  - `kernel/zfxx_kernel/data/quest_shen.json:places=21`
- 备注：
  - ShenQuest 类已接；动态目标 NPC 由引擎生成。

## 未解析/缺口汇总

| 规则族 | 数量 | 来源 | 示例 | 说明 |
|---|---:|---|---|---|
| damage_hook | 2 | `kungfu/skill/**/*.c 定义 vs content/data/damage_hook_policy.json records` | kungfu/skill/jiechen-dao.c:121, kungfu/skill/qufannao-zhi.c:147 | 策略表排除的定义（prototype/继承基类/重复定义），不计入 229。 |
| perform | 166 | `content/data/perform_rules.json:unresolved` | damage_bonus, neili_cost, level_req, neili_req, weapon_req |  |
| npc_behavior | 85 | `content/data/npc_behavior_full.json:unresolved` | set("age", ...) 的值不是静态字面量, set("age", ...) 的值不是静态字面量, set("age", ...) 的值不是静态字面量, set("age", ...) 的值不是静态字面量, set("age", ...) 的值不是静态字面量 |  |
| city_npc_combat | 5 | `content/data/city_npc_combat.json:unresolved` | 未能静态识别武器/防具数值, 装备源文件不存在, 未能静态识别武器/防具数值, 未能静态识别武器/防具数值, 未能静态识别武器/防具数值 |  |
| economy | 15 | `content/data/economy_full.json:unresolved` | unresolved.suit_point.grant, unresolved.huishou.registration, unresolved.consign.fees_unused, unresolved.make.nofight_condition, unresolved.command.registration |  |
| social | 18 | `content/data/social_full.json:unresolved` | channel_intermud_registration, channel_runtime_enabled, channel_tune_biaoqing, emote_runtime_load, emote_time_zero |  |
| quest | 2 | `kernel/zfxx_kernel/data/quest_supply.json:unresolved` | d-dali-bingying-missing-in-full, runtime-dynamic-npc |  |
| quest | 10 | `kernel/zfxx_kernel/data/quest_explore.json:unresolved` | daemon-heartbeat, dynamic-killer, generic-loot, room-temp-restore, npc-startroom |  |
| quest | 11 | `kernel/zfxx_kernel/data/quest_search.json:unresolved` | dynamic-npcs, two-distinct-places, kill-and-loot, whisper-to, ask-command-side-effects |  |
| quest | 7 | `kernel/zfxx_kernel/data/quest_deliver.json:unresolved` | NPC_D->random_place(({"西域"}))、CLASS_D("generate")+"/questnpc"、NPC_D->place_npc 都是运行时 daemon 行为，静态仓库不含实际地点表/生成名；内核没有对应服务。, 源码由 adm/daemons/quest/deliver.c 心跳每 100+random(100) 秒调用 start_quest 最多 3 次，并受 children>6 限制；本内核没有 C daemon 调度线程，engine.py 也未接生成器。, 源码 do_bonus 延迟 2+random(2) 秒、do_finish 延迟 4 秒并用 status=stopping 等待 bonus 清空；内核没有 call_out。, 内核 ItemInstance 没有 item_make 标记，源码该分支只在玩家自制物品上命中。, register_information / can_rumor_by(random(10)<2) 依赖 QUEST_D->information 与 knower 系统，本内核未建模（与 supply/mirror 相同）。 |  |
| quest_shen | 6 | `kernel/zfxx_kernel/data/quest_shen.json:unresolved` | daemon-heartbeat, random-move-heartbeat, delay-bonus, party-attribution, world-reachability |  |
| world | 7 | `content/data/world_full.json:stats.exits_unresolved` | fuben_langhuan / fuben_wutad 坐标变量 | 需运行时坐标状态；非数据缺口。 |

## 如何更新

1. 改动 `content/data/` 或 `kernel/zfxx_kernel/data/` 后，运行 `py -3 verify/build_rule_ledger.py`。
2. 提交前运行 `py -3 verify/build_rule_ledger.py --check`，确认 JSON 与本文档均未漂移。
3. 只看各族计数用 `py -3 verify/build_rule_ledger.py --stats`。
4. **不要手改本文件**；脚本会覆盖。状态规则与不变式见 JSON 的 `notes`。

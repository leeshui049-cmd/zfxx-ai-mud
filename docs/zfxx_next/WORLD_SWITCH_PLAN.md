# 全量世界切换方案（基于真实可达性数据）

- 日期：2026-11-25（**第九批 2026-11-26 同步：动态出口建模、可达性 v3.1、C 层重跑，HEAD `91174110`**；**第十批 2026-11-26 同步：坐标虚拟房间 oracle 采样（langhuan7/wuxita 16 点），7 条 unresolved 解释为虚拟坐标房间，HEAD `527bb822`**；**第十一批 2026-11-26 同步：虚拟坐标房间 provider 已接（6 条坐标出口运行期解析），剩 1 条 `fuben_huanjing` 非坐标 unresolved，HEAD `c4758ad7`**；**第十二批 2026-11-26 同步：入口模型 v4（E 层）已接（马车 15 + 副本 7 共 22 条入口），可达 82.3000%，HEAD `f8475e56`**；**第十三批 2026-11-26 同步：入口模型 v4.1 第二切片（PK 12 + 挑战 6 接入，共 40 条入口），E 86→104、C 845→827，可达 82.677%，HEAD `017dff6e`**；**第十四批 2026-11-26 同步：D-45/D-46 已修（毒 tick 按 `char.c:183 next_beat` 修正为 10 秒）、S14 管理面 observe/act/ai-budget 落地；世界数字与 v4.1 不变（E=104 / C=827 / 可达 3947=82.677%、默认 955 859 可达/96 不可达、静态 10418/7/118），HEAD `c8dddda3`**；**第十五批 2026-11-26 同步：D-47 已修（enmeiryu/shiden 目标 busy 5 次 roll + 每段命中打断）、S14 第五批 admin withdraw/pending_notifications、S09 武塔 choisefloor 接入；世界数字与 v4.1 不变（E=104 / C=827 / 可达 3947=82.677%、默认 955 859 可达/96 不可达、静态 10418/7/118），HEAD `5e86dd23`**；**第十六批 2026-11-26 同步：S03 全局命中打断已接（`apply_hit_interrupt`，`damage>0 && busy` → `2+random(2)`，只可能 2/3）、S12 帮会公告/解散状态机已落（测试 51→59、命令面 `txt/jiesan/jiesanyes` 待接）、S09 D-48 武塔 `wmxke` 动态 NPC 漏抽（B 类待修）；世界数字与 v4.1 不变（E=104 / C=827 / 可达 3947=82.677%、默认 955 859 可达/96 不可达、静态 10418/7/118），HEAD `eb739860`**；**第十七批 2026-11-26 同步：S12 帮会命令面已接（`txt`/`jiesan`/`jiesanyes`，guild 63 passed）、S09 D-48 抽取器已扩（`dynamic_npcs`/`dynamic_unresolved`，实例化未接）、S03 NPC busy/`busy_end` 已接（176 passed + 3 skipped）；世界数字与 v4.1 不变（E=104 / C=827 / 可达 3947=82.677%、默认 955 859 可达/96 不可达、静态 10418/7/118），HEAD `b0b0bd4e`**；**第十八批 2026-11-26 同步：S09 D-48 虚拟房 `wmxke` 实例化已接（首次进入生成、不重复/不补刷、z=0 不生成，`family_random` 13 门派与 `death_settlement` 数据入 `dynamic_npcs`）、S03 `auto_fight`/busy 阈值已接（测试 47 passed，新 D-49）；世界数字与 v4.1 不变（E=104 / C=827 / 可达 3947=82.677%、默认 955 859 可达/96 不可达、静态 10418/7/118），HEAD `4aafb02b`**；**第十九批 2026-11-26 同步：S03/E6 9 条 `hit_ob` 已建模待接线（`EXTENDED_HOOKS`，43/229，测试 179）、S08 静态接收点扩到 144（connected 23 / full 129，测试 122）、S09 D-48 运行期收尾完成（测试 40，残 5 项）；世界数字与 v4.1 不变（E=104 / C=827 / 可达 3947=82.677%、默认 955 859 可达/96 不可达、静态 10418/7/118），HEAD `72c94c0a`**；**第二十批 2026-11-26 同步：E6 9 条 `hit_ob` 已并入静态 JSON（43/229 已生效、测试 214）、S12 宣战切片已接（`banghui attack`，guild 75 passed，D-50）、S09 D-48 残余收尾（`no_killer`/加力内力/无源码尸体，测试 43）；世界数字与 v4.1 不变（E=104 / C=827 / 可达 3947=82.677%、默认 955 859 可达/96 不可达、静态 10418/7/118），HEAD `ae35ba4f`**；**第二十一批 2026-11-26 同步：规则台账 / 原服缺陷台账 / 帮会设计稿与事实源交付（`docs/RULE_LEDGER.md` 13 族、`docs/ORIGINAL_DEFECTS_LEDGER.md` 18 行、`docs/GUILD_DESIGN.md` 744 行、`docs/facts.json` 70 锚点）与帮会事实纠正（5 职位 / 19 子命令 / 扩建令 / D-51）；世界数字与 v4.1 不变（E=104 / C=827 / 可达 3947=82.677%、默认 955 859 可达/96 不可达、静态 10418/7/118），HEAD `f8f0d0c0`**；**第二十二批 2026-11-26 同步：D-51 已修（AI 帮会命令改用规范名 `join/gx/lvup/renming`、引擎保留英文别名，13 新测试 + 回归 114 passed）、`lpc_rules` 源码事实层只读接入（41 文件/372KB、自身 45 tests、`check` 自检 0.6s、六族映射见 `docs/LPC_RULES_ADOPTION.md`）、帮会 PvP 定稿（夺旗积分：宣战→排期→3 目标点→积分→结算→72h 冷却；战场死亡不掉装/经验、反刷分、AI 同权；M3）；世界数字与 v4.1 不变（E=104 / C=827 / 可达 3947=82.677%、默认 955 859 可达/96 不可达、静态 10418/7/118），HEAD `c5efe244`**；**第二十三批 2026-11-27 同步：ESC003 出口颜色对齐原服字节、D-52/D-54 已修、D-53 待真机；世界数字与 v4.1 不变，HEAD 起点 `57c453f8`（提交 `f440f376`）**；**第二十四批 2026-11-27 同步：D-53 已修（真机裸方向/路径 look，内核 `_room_has_exit` 类型错；E6 82/229、房间动作 30/61、帮会仓库 M1 数据层、gate 台账自重建）；世界数字与 v4.1 不变（E=104 / C=827 / 可达 3947=82.677%、默认 955 859 可达/96 不可达、静态 10418/7/118），HEAD `c62c0879`**；**第二十五批 2026-11-27 同步：ESC 五组模块独立成包、NPC 面板接线、E6 94/229、师门送信/宝镜 19/7、帮会仓库命令面、PvP 数据层、物品双手/副手、AI 仓库能力面；世界数字与 v4.1 不变（E=104 / C=827 / 可达 3947=82.677%、默认 955 859 可达/96 不可达、静态 10418/7/118），HEAD `8205874a`**）；依据：`kernel/evidence/world_reach/REPORT.md`（model v3.1，产物生成于 HEAD `91174110`；574 出口三分类于 `579c8a3a` 前的批次完成；**221 条并入见 `kernel/evidence/world_full_221/REPORT.md`，HEAD `ed30de88`**；**105 房扩图见 `kernel/evidence/world_full_9rooms/REPORT.md`，HEAD `cfd0382c`**；**Phase 2 双数据集迁移（31 文件）与 C 层入口建模见 `kernel/evidence/phase2_dataset_migration/REPORT.md`、`kernel/evidence/world_reach/REPORT.md` §10，HEAD `f328ba3a`**；**346 条动态出口建模见 `kernel/evidence/world_dynamic_exits/REPORT.md`，HEAD `91174110`**）
- 用户方向（2026-11-25 拍板）：**完整地图尽可能多**；可达性必须考虑飞行/神雕等跨区入口，不能只算步行。
- 性质：执行方案，不含代码改动；每一步给出验收与回滚。

## 0. 现状数字（务必引用最新产物，不要用旧 41.76% / v2 的 66.85% / 4669 房的 79.31% / v3 的 79.77%（C=966），后者仅作历史）

- **第十三批（2026-11-26，HEAD `017dff6e`）入口模型 v4.1（非 exits 入口第二切片，最新口径）**：`content/data/entry_points.json` **22→40 条**（新增 **PK 12 + 挑战 6**；帮会 7 + 卧龙 2 标 `deferred` 未接），入口边与 static exits 仍严格分离（`exits_resolved` **10418** / `exits_unresolved` **7** / 悬空目标 **118** 不变）。结果：**E=86→104 房**（马车 46 + 副本 40 + PK/挑战 18）、**C 845→827（−18，−2.13%）**、可达 **3947/4774 = 82.677%**；默认 955 可达 **853→859**、不可达 **102→96**；`A+B+E+C=4774` 自洽；确定性 sha `503b241f`（reachability）/`f2122fda`（isolated_analysis）/`232e8a71`（entry_points）。C 层同口径重算：子集 **740→722**、可建模 **27→9**（剩帮会 7 + 卧龙 2 `deferred`）、`unknown` **713** 不变；分类学 827→**821**、上游证据 827→**589**。证据 `kernel/evidence/world_entry_modeling/REPORT.md` §9、`world_reach/REPORT.md`。以下 v4 / v3.1 数字均已被本条取代，仅作对照。

- **第十二批（2026-11-26，HEAD `f8475e56`）入口模型 v4（非 exits 入口第一切片；已被第十三批 v4.1 取代，仅作对照）**：`verify/world_reach.py` 新增 E 层（A+B+**E**+C），`content/data/entry_points.json` **22 条**（马车 `goto` 15 条 `d/gaibang/undertree.c:20-34`、副本入口 7 条 `cmds/usr/fuben.c:131`/`fubend.c:9/14/19`/`fuben_d.c:59/101/117` 等，每条带 `文件:行号`，7 条条件入口标 `assumed_available`）；入口边与 static exits 严格分离（`exits_resolved` **10418** / `exits_unresolved` **7** 不变）。结果：**E=86 房**（马车 46 + 副本 40）、**C 931→845（−86，−9.24%）**、可达 **3929/4774 = 82.3000%**；默认 955 可达 **772→853**、不可达 **183→102**；`A+B+E+C=4774` 自洽；确定性 sha `00221631`（reachability）/`11c1ef83`（isolated_analysis）/`86afd198`（entry_points）。C 层同口径重算：子集 **822→740**、可建模 **109→27**（帮会 7 + PK 12 + 挑战 6 + 卧龙成员 2）、`unknown` **713** 不变；分类学 845→**821**、上游证据 845→**589**。证据 `kernel/evidence/world_entry_modeling/REPORT.md`、`world_reach/REPORT.md`。以下 v3.1 数字均已被本条取代，仅作对照。

- 全量：**4774 房** / 92 区 / **10764 解析出口** / **7 静态未解析出口**（解析率 **99.93%**，10764/10771；其中 6 条为虚拟坐标房间 `langhuan7`/`wuxita`，已由 provider 运行期解析；剩 1 条 `fuben_huanjing`（空方向、非坐标表达式）保持 unresolved，**不是数据缺口**）/ 118 悬空目标；**第九批动态出口建模后**：`dynamic_exits` **346**、`rooms_with_dynamic_exits` **77**、`rooms_with_unresolved` **3**。第五批把 `cmds/bz/` 5 个 ROOM + `fuben/jlj/` 100 个 ROOM 整目录并入（`cmds/bz/bangzhand.c` 继承 F_SAVE/F_DBASE，非房间，排除），**rooms 4669→4774（+105）**；105 房 208 条出口全部命中房间集合（`whitelist_outside_exits={"rooms":0,"exits":0}`），`world_border_shorts` outside_targets 66→64。第四批已把 221 条 `macro_define`（185 条 `__FILE__` 自环 + 36 条本文件 `#define OUTROOM`，目标全部真实存在）**并入**，新增边 **0 dangling**；`rooms_with_unresolved_exits` 184→**3**（第九批动态出口建模后）、`rooms_without_exits` 189→**149**；确定性：第五批 96 产物两次生成字节级一致、`--check` 通过（第四批 manifest `6267dc14…` / 90 分区摘要 `ca3fdadc…` 已过时）；抽取器 `content/tools/extract_world_full.py` 已改。**第九批（2026-11-26）动态出口建模**：346 条 `random()` 动态出口全部识别并作为 `Room.dynamic_exits` 入图（11 组模式，3238 个候选目标全部真实，`a0` 八方向全通），`world.py` seed 确定性解析（默认 seed 20261126，换 seed 换图）；`exits_resolved` 10418→**10764**、`exits_unresolved` 353→**7**（7 条坐标变量 `fuben_langhuan`/`fuben_wutad`，需运行时坐标状态）；`target_missing` 与 `outside_world` 均为 **0**，**不猜**。历史 353 条运行时表达式（function_call 346 / concat_variable 6 / other 1）口径**已过时**，仅作对照。历史 574 条 / 94.57% / 184 房口径**已过时**；并入前的三分类（221/346/6/1，`unresolved_exits_triage.json` sha256 前缀 `b022aa5a`）仅作来源对照。
- **v3.1 模型**（动态出口全部入图后，4774 房重跑，动态出口候选作为可达上界）：步行 A=**2950（61.79%）**、飞行解锁 B=**893**、孤立 C=**931**，**可达 3843 = 80.4985%**；自洽 2950+893+931=4774。`reachability_full.json` sha256 前缀 `264671cd`。默认 955 对照见下。历史 v3（A=2926/B=882/C=966、3808=79.7654%）**已过时**，仅作对照。
- 动态出口产物：`content/data/dynamic_exit_overlays.json` 共 **345 条**（bridge 6 + dynamic 343，历史层），在 4774 房图上生成 **223 条新图边**；其中 **4 条 dynamic 与 bridge 同键，以 bridge 为准被覆盖**。**第九批**新增 `Room.dynamic_exits`（`dynamic_exits` **346**、77 房，seed 确定性解析，默认 20261126），抽取/建模见 `kernel/evidence/world_dynamic_exits/REPORT.md`；`verify/world_reach.py`（model v3.1）。
- **历史口径**未解析动态出口 **1669 条**（动态出口建模后不再是出口缺口，仅作抽取诊断）：`room_unknown` 1163 / `target_dynamic` 354 / `target_not_room` 130 / `direction_dynamic` 15 / `whole_mapping_dynamic` 7。
- 默认 955 在 v3.1 下：**955 全部在全量（9 个默认独有房已随扩图补齐）、772 可达、183 不可达**（v3 曾为 749/206，**已过时**）。
- C=**931** 中：**有动态出口证据 109、无证据 822**；后者需非 exits 入口才能判定（副本 `sign/join`、`fly home/hell`、邀请传送、马车 `goto`、帮会/玩家房屋传送等），**C 仍是上界，不得说成死房间数**。**第九批重跑（2026-11-26）**：822 房按 8 类归类（`fuben_sign_join` 59 / `carriage_goto` 43 / `guild_house` 7 / `fly_home_hell`·`transfer_invite`·`player_house`·`no_map_no_fly` 各 0 / `unknown` **713**，其中 200 有上游证据 / 41 一跳未证 / 472 无证据），可建模 **109（直接入口 41）**；分类学 C 931→**821**，加上游证据最多 C→**589**，剩余上界无法估计；产物 `content/data/isolated_entry_analysis.json`（sha256 前缀 `0bd1ed72`），脚本已把旧硬编码 823 标签改为实时 `len(subset)`。历史第七批口径（C=966、823、714、C→856/623、sha `82660357`）**已过时**，仅作对照。
- 产物确定性：`content/data/reachability_full.json` 重算 sha256 前缀 `264671cd`、`content/data/isolated_entry_analysis.json` 前缀 `0bd1ed72`；`sects_full.json` 已按 4774 房重生成（静态 BFS 可达 **2055**）；数字以 `kernel/evidence/world_dynamic_exits/REPORT.md`、`kernel/evidence/world_full_9rooms/REPORT.md` 与 `world_reach/REPORT.md`（v3.1）为准。

## 1. 分阶段计划

### Phase 1：补齐「入口与数据」缺口（不切默认世界）

1. **动态出口全量抽取与建模**：**已完成（第五批抽取 + 第九批建模）**。扫描原服写 `add/set("exits/...` 的文件，产出 `content/data/dynamic_exit_overlays.json`（345 条历史层）；第九批识别 **346 条** `random()` 动态出口（11 组模式、3238 个候选目标全部真实），`world.py` 新增 `Room.dynamic_exits` 与 seed 确定性解析（默认 20261126），并入 `verify/world_reach.py` 的 model v3.1。结果：**A(步行)=2950、B(飞行解锁)=893、C(孤立上界)=931，可达 3843=80.4985%**；`exits_unresolved` 剩 **7** 条坐标变量；确定性产物 `reachability_full.json` sha256 前缀 `264671cd`。报告：`kernel/evidence/world_dynamic_exits/REPORT.md`、`kernel/evidence/world_reach/REPORT.md`。
2. **补 9 个默认世界独有房间**：`cmds/bz/{east,north,south,west,zhong}`、`fuben/jlj/{ljc,ljc1,ljc5,ljc9}` → **已完成（第五批）**：并整目录扩到 **105 房**（`cmds/bz` 5 + `fuben/jlj` 100，含 9 个默认独有房），105 房 208 条出口全部命中房间集合，见 `kernel/evidence/world_full_9rooms/REPORT.md`。
3. **处理未解析出口**：**221 条已并入（第四批）**、**346 条动态出口已建模（第九批）**——`exits_unresolved` 353→**7**、解析率 **99.93%**（10764/10771）、`rooms_with_unresolved_exits` 80→**3**，新增边 0 dangling；**静态仍剩 7 条坐标变量出口**（`fuben_langhuan`/`fuben_wutad`）；**第十一批 provider 已接**：`content/data/virtual_rooms.json` + `World.room()` 按需实例化并缓存 `family/x,y,z`，6 条坐标出口运行期解析并应用边界删除，`engine.py` 8 行 D-41 兜底；剩 **1 条 `fuben_huanjing` 非坐标表达式保持 unresolved**；objects/NPC（`npc/mob`/`obj/lhmd`/`npc/wmxke`）、`choisefloor`、`clean_up` 未接，**不是数据缺口，仅登记、不猜**。历史 574 条三分类（macro_define 221 / function_call 346 / concat_variable 6 / other 1，真缺失 0）**已过时**，仅作来源对照。
4. **其它入口建模**：**第一切片已接（第十二批，v4；第七批/第九批为历史口径）**——**C=931（历史）**，无动态证据子集 **822** 房按 8 类建模（`fuben_sign_join` 59 / `carriage_goto` 43 / `guild_house` 7 / `fly_home_hell`·`transfer_invite`·`player_house`·`no_map_no_fly` 各 0 / `unknown` **713**，其中 200 有上游证据、41 一跳未证、472 无证据），**可建模 109（直接入口 41）**；分类学闭包把 C 931→**821**，加上游证据最多 C→**589**，剩余上界无法估计。脚本 `verify/analyze_isolated_entries.py`、产物 `content/data/isolated_entry_analysis.json`（sha256 前缀 `0bd1ed72`）、详见 `world_reach/REPORT.md` §10 末段。`goto` 马车 15 条、汉水以外渡船、副本 `sign/join`、`fly home/hell`、玩家房屋/帮会驻地传送均在此口径内登记。**第十二批 v4 结果**：`content/data/entry_points.json` **22 条**非 exits 入口（马车 15 + 副本 7，7 条 `assumed_available`）已接，入口边与 static exits 严格分离（`exits_resolved` 10418 / `exits_unresolved` 7）；**E=86 房**（马车 46 + 副本 40）、**C 931→845（−9.24%）**、可达 **3929/4774=82.3000%**，默认 955 **853 可达 / 102 不可达**；C 层子集 **822→740**、可建模 **27**（帮会 7 / PK 12 / 挑战 6 / 卧龙 2）、`unknown` 713；**剩 27 可建模未接**（guild/PK/挑战/卧龙）；**第十三批 v4.1 第二切片已接 PK 12 + 挑战 6**（入口 **40 条**、E **86→104**、C **845→827**、可达 **3947/4774=82.677%**，默认 955 **859 可达/96 不可达**；C 层子集 **722**、可建模 **9**）；**剩帮会 7 + 卧龙 2 `deferred` 未接**。证据 `kernel/evidence/world_entry_modeling/REPORT.md` §9、`world_reach/REPORT.md`。

**验收**：`world_reach.py` 重跑，C 层显著下降；报告里写明「C 中 X 个已有入口证据、Y 个仍无证据」；不碰默认世界。

### Phase 2：双世界并存与断言迁移（不切默认）

1. 世界加载层支持「数据集开关」：**已可用（本批）**——`--dataset {connected,full}`（默认 connected = 955；`full` = `world_full.json` 92 区 4774 房），`--world PATH` 可显式覆盖；只读切换，不改玩家默认。**受影响测试文件的断言迁移已基本完成**：累计 **31 个文件**（上轮 9 + A 组 12 + B 组 10），全部精确断言、无放宽；余下不是「未迁移缺口」，而是显式 `default-dataset only` 行为用例（桥接路线/955 BFS/M14 投影等）与少量冻结哨兵。
2. **断言迁移已基本完成（31 个文件）**：上一轮 9 文件（213→267）+ 本轮 A 组 12 文件（295→341）+ B 组 10 文件（209→218），全部精确断言、无 `>=`、无删断言；`tests/world_datasets.py` 仍是两套数据集唯一期望值来源。**剩余不是「未迁移缺口」**，而是显式标记的 `default-dataset only (955)` 行为用例（桥接路线、955 BFS、M14 投影等，已在各文件注释与 `phase2_dataset_migration/REPORT.md` §5 登记）与少量冻结哨兵（如 full manifest sha256 `cec89b17…`，需内容重生成时同步）。
3. 新增一组「切换后冒烟」测试：出生点、飞行、门派、任务接收点、副本入口、开箱/商店在两种数据集下都能跑。

**验收**：两套数据集下定向测试全绿；全量模式下无回归（暂不作为默认）。

### Phase 3：切换默认世界

1. 把默认数据集切成 `world_full`；保留 955 数据集与开关作为回滚路径。
2. 玩家可见变化盘点：少林片区（+491 步行可达）、飞行解锁 37 个目的地新增房间、新增可进区域；把这些写进更新说明，避免玩家以为「地图变了」。
3. 独占跑 `gate.sh`，确认基线；提交单独成批（不与功能批次混）。

**回滚**：改回数据集开关 → 重启；955 数据与测试保持可用。

## 2. 风险与纪律

- 最大风险不是数据（可重算），而是**测试文件的写死断言**：已迁移 **31 个文件**（精确断言、无放宽）；剩余为显式 `default-dataset only` 行为用例（桥接路线/955 BFS/M14 投影等）与冻结哨兵，禁止为了变绿放宽断言。
- C=**827**（v4.1；v4 第十二批 845、第九批口径 931）是上界（第九批动态证据 **109** / 无证据 **822**；v4.1 子集 **722**、可建模 **9**（剩帮会 7 + 卧龙 2 `deferred`）、unknown **713**，分类学 C→**821**，含上游证据最多 **589**），Phase 1 剩余项完成前，不要用它宣布「只剩 827 个死房间」。
- 全量世界里 `strict_exits=false`、仅 **7** 条静态未解析出口（其中 6 条虚拟坐标房间已由 provider 运行期解析、1 条 `fuben_huanjing` 非坐标保持）+ **346** 条动态出口已按 seed 建模，意味着「走不通」可能是数据缺口而不是设计；105 房（`cmds/bz` + `fuben/jlj`）已并入，先修出口/入口，再谈孤立。
- 动态出口是原服运行期行为（渡船、敲门、门禁），抽取时必须带 `文件:行号` 证据，不猜。
- **随机出口已建模**：迷宫 `random(9)` 在房间 `create()` 求值一次、每个实例一张固定图（oracle 实测同实例轨迹稳定、`update` 后重掷）；第九批用 seed 确定性解析在运行期复现（`Room.dynamic_exits`，默认 seed 20261126，换 seed 换图），静态抽取仍只得到表达式、不枚举目标（D-37 已修校准）。

## 3. 与其它工作的边界

- 本方案只动「世界数据/加载开关/测试断言」，不动战斗/技能/经济等系统代码。
- 与 `DEFECTS_CLASSIFICATION.md` 的 B-02/B-03（默认 955、出口缺口）对应；切换完成即可关闭这两项。
- AI 原生层不受影响（事件/调度与世界数据集解耦）。

## 4. 命令

```bash
cd /e/MUD/zfxx_next
py -3 verify/world_reach.py     # 重算，产出 content/data/reachability_full.json
```


## 第二十五批合并记录（2026-11-27）

- 门禁：**4393 passed, 6 skipped, 2 xfailed, exit 0**（gated 之前 4390 + 三条修复；以实际运行汇总为准）。
- E6：静态钩子 **94/229 生效**（receive_wound 族 +39、start_busy +6、apply_condition +6）；分族文件 `content/data/e6_effect_families.json`；`apply_condition` 走 `effects` 旧毒表。
- 房间动作：**30/61**（武馆/菜园/柴房/木房/水房/马房 10 条）。
- 任务：师门送信链（35 掌门数据、`quest_shimen.json`）+ 宝镜 **19/7**（3 件 full-only）；师门杀人链/宝镜 7 件 deferred。
- 帮会：仓库 M1 数据层 + `banghui cangku/cun/qu` 命令面 + 面板行；PvP 战数据层（四态/窗口/72h 冷却/计分/幂等结算）。
- 物品/AI：双手/副手 API 与 `weapon_flags.json`；AI 帮会仓库观察面与能力面。
- ESC 通道：001-006、007-010、011-015、020-022/100 全部独立成 `kernel/zfxx_kernel/esc/` 模块并逐字节对拍 oracle；NPC 面板 007/008/009 + 022 已接 `_look_by_path`，面板动作数据 36 NPC/383 条已接线；面板命令 `skills /path`/`fight` 已接（kill 原有）。
- 工具：`gate.sh` regen 后自动重建 `rule_ledger`；`web/esc-adapter.js` 命令目录已重生成。
- 未接：ESC 模块尚未全部接线到 engine/session（现有发送点仍在用旧拼装）；022 节流未接发送点；`#N` 实例号运行时替换；师门杀人链/宝镜 7 件；PvP 战场房间/UI；物品命令层；房间动作剩 31。
- 方法论：ESC 通道按协议组独立成模块 + 逐字节对拍 oracle，稳定后再回切 engine/session 发送点；E6 继续按效果族批量接入（`start_busy` 余 43 / `apply_condition` 余 25 / `affect_by` 10 / `wound_and_direct` 9），一簇一批。
- 下一步：ESC 发送点接线（含 022 节流、`#N` 替换）→ 师门杀人链 → PvP 战场房间/UI → 房间动作剩 31；物品命令层随物品系统推进。
- 世界数据：本批**不改** `world_full.json`/`entry_points.json`/`reachability_full.json`，v4.1 数字保持（E=104 / C=827 / 可达 3947=82.677%、默认 955 859/96、静态 10418/7/118），Phase 3 切默认世界仍待用户拍板。


## 第二十六批合并记录（2026-11-27）

- E6：静态钩子 **102/229**（wound_and_direct +8；affect_by 因无 mapping 施加接口只登记）。
- 玩家状态栏：根因是目标 APK 只认旧协议 **ESC012（ZJHPTXT）**，内核此前从未发送；现已实现 012 非战斗/战斗帧（与 oracle 逐字节一致）并真机点亮；601/602 作为新协议开关保留（目标 APK 不认）。
- 技能面板“请教”类问题：按钮改用单 token 目标，engine 对 `/path`、`#N`、压平 id 统一归一，修掉“向谁求教”死路。
- 按钮面：751 条按钮命令自动审计（228 死路/19 错参/269 未实现/235 ok）；ZY 600/603/604/606/617/618 模块完成并接线登录首屏与开战。
- 客户端：源码工程可 Gradle 构建（debug 包启动成功，需 3 处运行时兼容修复）；`client_index` 索引 163 类/1214 方法/24 布局/51 通道；UI 现代化方案见 `docs/CLIENT_UI_PLAN.md`。
- 协议参考：`docs/reference/ZJMUD_CLIENT_PROTOCOL.md`；客户端/协议资料归档在 `./reference/zjmud/`。
- 未接：601/602 默认关；604 面板；603 槽位持久化；NPC 面板 147 条动词死路；按钮 228 死路按类修；源码客户端端点/签名/UI 改造。

- 第二十六批复核门禁：**4572 passed, 6 skipped, 2 xfailed, exit 0**。


## 第二十七批合并记录（2026-11-27）

- E6：静态钩子 **106/229**（receive_damage_direct +1、resource_add +3；temp_flag 只登记不执行）。
- 按钮面：审计死路 **228 → 54**（-76%），arm/follow/guard/send_siliao/chaski/halt/enforce/skill/special/liaotian 等已实现；`ok` 235→329，剩余 54 为未实现/uplv/help 子菜单。
- 真机：ESC012 状态栏显示并随战斗切双行、气血实时变化；房间格移动通过；技能请教进入“学习次数”输入框（不是“向谁求教”）。
- 输入框：`learn_prompt` 只发干净 ESC001，按钮标记不再被客户端拼进命令（真机证据）。
- ZY 6xx：目标 APK 不解析（原样显示文本），默认关闭；`ZFXX_ZY_BUTTONS=1` 为改造版客户端开启。
- 宝镜：19/7 → **23/3**（4 件 full 数据集转可玩，3 件 owner 未建模）。
- 客户端分支：3 处运行时兼容（FGS/明文/分区存储）+ 16 处端点集中配置化，离线 `assembleDebug` 14s、安装启动到登录界面；登录 E2E 待 PC IP 网关恢复。

- 第二十七批复核门禁：**4654 passed, 6 skipped, 2 xfailed, exit 0**。


## 第二十八批合并记录（2026-11-27）

- 引擎：全部 9 个系统的 handler 已抽入 `handlers/`（engine 9,563→4,866 行）；本轮 UI 死路、世界、E6、AI 均在分家后的文件里完成。
- 按钮：dead-end **54→0**，ok 329→383；新增 `fskill/syskill/beat/puyi/walk/cisha/zhanlin/saodang/searchs/nick/brothers/abandon exp` 等 54 条实现或可操作降级。
- E6：静态钩子 **106→160/229**（affect_by +8、resource_add +1；temp_flag 仍只登记）。
- 世界：`--extra-entries` 接入 24 条静态入口，可达 **3947→4019**（+72）；房间动作 30→32（剩 27，逐条给原因）。
- 验证：新增协议级回放工具 `tools/protocol_replay`，6 场景（登录/房间/NPC 面板/技能请教/012/战斗/移动）全绿，可替代大部分真机验证。
- AI：`ai/event_stream.py` 统一 11 类业务事件（战斗/技能/物品/任务/移动/对话/面板），AI observe 可读。
- 帮会：PvP 战场数据层（2 张战场、8 房/张、进出与占点计时）。
- 客户端：自建分支按 198.18.191.125 构建成功（sha d6c187…），设备当前不可达，E2E 待重试；网关仍下发旧 IP 198.18.0.142，恢复设备前需重启网关。

- 第二十八批复核门禁：**5163 passed, 8 skipped, 2 xfailed, exit 0**。


## 第二十九批合并记录（2026-11-28）

- 引擎 P2：渲染/视图层抽出，`engine.py` 4,866→4,335 行；`render/render.py` 22 个只读方法（房间视图/对象/面板/状态/地图/ZY 帧），Engine 组合 RenderHandlersMixin。
- 运行期恢复：服务端按当前 PC IP `198.18.0.142` 重启（4000 + 网关 8081）；新代码上协议回放 **6/6 场景通过**（登录/房间/移动/NPC 面板/技能请教/012 状态/战斗）。
- 修复：抽取后 `_help_corpus`/`_map_world_text` 数据路径层级差一层，改为 `parents[3]`；地图 3 条测试恢复。
- 验证：全量门禁 4799 passed / 6 skipped / 2 xfailed；引擎两轮抽取（handlers + render）运行期行为不变。
- 设备在线，下一步自建客户端按 .142 构建并做登录/状态栏真机验证。

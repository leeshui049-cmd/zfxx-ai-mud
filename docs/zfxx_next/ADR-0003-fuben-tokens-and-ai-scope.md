# ADR-0003 FUBEN_D 令牌来源、随身商店与 AI 权限边界

- 状态：**用户拍板 + 源码取证**（lead，2026-11-22，对话 `rewrite/bootstrap`）
- 前置：ADR-0001（运行时与协议）、`kernel/evidence/fuben_tokens/RESEARCH.md`（51 个源码文件哈希）
- 触发：用户指示「令牌来源服务器源码有记录优先查清楚原服是如何处理的」，并要求新增三路来源（任务发放 / 随身商店随时购买 / 掉落登记）；AI 行为权限放开到交易与战斗。

## 1. 源码事实（不是设计，是取证）

1. **FUBEN_D 不是副本名**，是宏 `include/globals.h:79 → /adm/daemons/fubend`；它管理 3 个副本：
   黑风寨 `heifeng`、卧龙堡 `wolong`、十三黄陵 `sshl`（`fubend.c:8-24`）。
   另有 4 个 `fuben_huangling/jinbing/poyuan/wuguan` 守护进程**全库无调用点**（未接线代码）。
2. **入口令牌 = 带 `fuben_type` 且 `do_effect()` 调 `FUBEN_D->create_fuben()` 的可使用物品**。全库 8 个调用点，5 个可达、3 个死代码。
3. **消耗发生在实例创建成功之后**：藏宝图类 `destruct`，叠加类 `add_amount(-1)`；位置/气血不符等失败路径不扣道具；进入实例不再扣令牌（`fubend.c`、各 `clone/*/ling_*.c`）。
4. **副本按次实例化**：`create_fuben` clone 房间并登记实例；心跳 30 秒，超时 1800 秒或从入口 `out` 离开即 `des_fuben()` 全量析构；实例仅归属人可进；命令层强制单人，但配置 `team:3`。
5. **随身商店真实存在**：玩家指令 `shangchang` 下挂 6 个分店（元宝/元宝票/师门贡献/武塔/答题积分/代币），**任意地点可开**（`cmds/usr/shangchang.c:9-19`）；`myshop*.c` 用 `list_dirs()` 动态枚举 `/clone/vip/`、`/clone/vip1..5/`，物品带 `yuanbao`/`gongxian`/`daibi` 字段即自动上架。**新增令牌放对目录并设价格字段即可，无需改商城代码**。
6. **`lingpai.c` 与 FUBEN_D 无关**：它是宝镜任务第 6 件「天地会令牌」，走 `give → set_task->do_return`；`gflp.c`（郭府令牌）同构。两者都没有 `fuben_type`/`do_effect`。

### 1.1 十三黄陵主入口的更正（2026-11-22 复核）

用户指出「十三黄陵进入不需要挑战令」，回源码逐行确认后**更正上一轮结论**：源码里两套并存。

| | 系统一：十三黄陵主入口（玩家日常） | 系统二：独立 `sshl` 实例 |
|---|---|---|
| 触发 | `d/beijing/huangling.c:17-19` 房间动作 `ask_job 1/2/3`，`init` 注册于 `:22-25` | `clone/shizhe/ling_sshl.c:54` 的 `do_effect` |
| 核心调用 | `new("/adm/daemons/fuben_huangling")` + `init(me)`（`huangling.c:125-127`） | `FUBEN_D->create_fuben(me,"sshl")` |
| 房间 | `/fuben/huangling/`（`fuben_huangling.c:79-93`） | `/d/fuben/sshl/` |
| 令牌 | **无任何校验** | 需要黄陵挑战令 |
| 每日次数 | **有**：`fuben/huangling/mun <= cs`（`cs=2`，`huangling.c:6,108-124`） | 无 |

- 主入口校验只有：参数、杀人标记、气血/精神、组队（同房间有其他玩家即拒，`:98-104`）、每日次数、等级（1000 万经验限制在 `:76-79` 被注释掉）。
- 每日次数实际允许 **3 次/日**（mun=0/1/2 通过、3 被拒），与代码意图 2 次差 1；跨自然日 00:00 重置（`localtime(...)[7]`）。这是原服缺陷，记录而非擅自修正。
- `ling_sshl` 是在皇陵房间**额外开一个独立实例**的消耗品；来源仅 `d/fuben/sshl/npc/{h,l}.c` 掉落且带缺陷，因此系统二实际不可达，但不影响主入口。


## 2. 令牌与获取途径（源码原文）

| 令牌 | 副本 | 获取途径（源码） |
|---|---|---|
| 黑风寨藏宝图 `cangbao tu` | heifeng | VIP 使者每周领取 `adm/npc/shizhe.c:292`；飞贼 80% 掉落 `clone/npc/feizei.c:102-105`；限时「神秘商人」10 代币限购 3（`adm/npc/shangren.c`） |
| 五福任务地图 `renwu ditu` | heifeng | 五福使者每日 `d/city/npc/baozang.c:32` |
| 藏宝图·商人版 `cangbao tu` | heifeng | 神秘商人 `myshops` 10 代币、限购 3 |
| 卧龙令 `wolong ling` | wolong | **随身·师门贡献商城 11111 贡献**（`cmds/usr/myshop2.c:100-106,144-163`；`clone/vip2/ling_wolong.c:22,28-31`） |
| 黄陵挑战令 `sshl` | sshl | **不是十三黄陵主入口门票**；是在皇陵房间额外开独立 `sshl` 实例的消耗品（`clone/shizhe/ling_sshl.c:20-61`）。源码来源仅副本内 NPC 掉落（`d/fuben/sshl/npc/h.c:73`、`l.c:71`），且掉落代码有缺陷，实际不可获得 |

非 FUBEN_D 对照：神兽令牌（元宝/代币/神秘商人，`d/fuben/shenshou/ruko.c:40-60` 校验并扣 1）、挑战令牌（签到奖励，`d/fuben/xixia/jiaochang.c:40-60` 校验并扣 1）。

## 3. 用户拍板

1. **FUBEN_D 令牌三路来源**（2026-11-22）：任务发放 + 随身商店购买（**随时可用**）+ 掉落登记，三路都要。
2. **AI 行为权限**（2026-11-22）：放开到交易与战斗；但必须先做白名单与预算引擎，作为独立立项，不与内容继承混做。

## 4. 由源码得出、需要顺带遵守的设计约束

- 继承「一令牌一副本」的原服结构，不做统一令牌系统。
- 随身商店走「目录即商品」的现成机制，零商城代码改动。
- 令牌消耗点放在实例创建成功之后；失败路径不扣道具。
- 实例生命周期（30s 心跳 / 1800s 超时 / 入口退出析构）按源码实现，不另造。

## 5. 已裁决的实现口径（用户拍板 + 源码证据，下一轮按此做）

1. **十三黄陵主入口**：按源码 `ask_job` 实现，**不挂令牌**；每日次数按源码实际行为（`mun <= 2` 即 3 次/日）实现，并把原服 off-by-one 缺陷记进 `DEFECTS.md`，不擅自「修正」。
2. **黄陵挑战令**：保留为独立 `sshl` 实例消耗品；来源按用户拍板「修旧掉落（1）+ 随身商店（3）」补齐，不再当作主入口门票。
3. **队伍人数**：按副本分层——十三黄陵主入口单人（同房间有其他玩家即拒，`huangling.c:98-104`）、FUBEN_D 实例仅归属人可进；配置 `team:3` 保留给声明多人的副本，按副本配置实现，默认单人。
4. **令牌消耗与返还**：创建即扣、退出/超时销毁（源码现状，用户已确认）。
5. **随身商店**：走「目录即商品」现成机制，零商城代码改动。
6. **AI 权限**：放开到交易与战斗，但先做白名单与预算引擎，独立立项，不与内容继承混做。

### 5.1 各项实现状态（2026-11-22 回填）

> 上面 6 条是当时的裁决原文，保留不改；本表只追加「实际做到哪一步」，不改写历史理由。

| §5 条目 | 状态 | 落点 / 边界 |
| --- | --- | --- |
| 1. 十三黄陵主入口不挂令牌、每日 3 次 | **已实现**（内容继承批次） | 按源码实际行为实现，off-by-one 只记录不擅改，见 `DEFECTS.md` C-04 |
| 2. 黄陵挑战令保留为独立 `sshl` 实例消耗品 | **令牌效果已实现，来源未迁移** | `fuben.json` 已登记 `clone/shizhe/ling_sshl`（`where /d/beijing/huangling`、`add_amount(-1)`）；掉落来源仍是缺陷代码，见 `DEFECTS.md` C-13 |
| 3. 队伍人数按副本配置（默认单人） | **已实现** | `fuben.json` 三副本 `team` 3/3/1；失败文案按配置填人数（`fuben.py:652-657`），见 `DEFECTS.md` C-12 |
| 4. 令牌创建即扣、退出/超时销毁 | **已实现** | `fuben.py:531`（`use_token`）成功后 `:576`（`_consume`）；`:705` 入口 `out`、`:363`/`:378` 心跳超时 |
| 5. 随身商店「目录即商品」 | **已实现** | 六分店 + `content/data/shop_items.json` 202 项；服务层 `shop.py:317`（`ShopService`） |
| 6. AI 权限放开到交易/战斗，先做白名单 + 预算 | **已实现（AI-POLICY-1）** | `ai/policy.py`；默认 256/500/2000；被拒行动不触达 `Engine.execute`（见 §7.4） |

## 6. 证据

- `kernel/evidence/fuben_tokens/RESEARCH.md`（342 行结论 + 令牌表 + 入口校验 + 生命周期）
- `kernel/evidence/fuben_tokens/raw_grep.txt`（12 组检索）
- `kernel/evidence/fuben_tokens/sources.sha256`（51/51 校验通过）
- 只读复跑：`kernel/evidence/fuben_tokens/grep_fuben_tokens.sh`

## 7. 实现状态（2026-11-22）

本节记录 §3 拍板、§5 口径落地后的实际代码状态。历史理由仍看 §1–§5，不在此重写。

### 7.1 FUBEN_D 最小模型（已落地）

- 代码：`kernel/zfxx_kernel/fuben.py`（769 行，`FubenService:314`）、`kernel/zfxx_kernel/engine.py`（FUBEN_D 自身 +68/−0）。
- 数据：`kernel/zfxx_kernel/data/fuben.json`（140 行）、`content/data/fuben_rooms.json`（1398 行，38 房）。
- 测试：`kernel/tests/test_fuben.py`（542 行，20 项）。

| 能力 | 实现 | 源码依据 |
| --- | --- | --- |
| 3 个副本（黑风寨 `heifeng` / 卧龙堡 `wolong` / 十三黄陵 `sshl`），1800 秒，`team` 3/3/1 | `fuben.json` 三副本定义 | `adm/daemons/fubend.c:8-24` |
| 38 房间模板（11/12/15），70 条静态出口、48 条对象引用、`unresolved` 0 | `content/data/fuben_rooms.json`；`content/tools/extract_fuben_rooms.py` | `d/fuben/**/*.c` |
| 令牌 `use`：地点/气血/精神校验，**创建成功后才扣** | `fuben.py:531`（`use_token`）、`:576`（`_consume`） | `d/fuben/obj/heifeng1.c:27-48`、`clone/vip2/ling_wolong.c:43-59` |
| 进入校验：归属人 / 人数上限 / 重复进入 / 队长 / 队员在场 / 队伍经验差 | `fuben.py:633`（`command`）、`:671-704`（队伍分支） | `cmds/usr/fuben.c:52-106` |
| 30 秒心跳、1800 秒超时销毁并回创建点 | `fuben.py:363`（`install`）、`:378`（`_heartbeat`） | `fubend.c:36,39-55` |
| 入口 `out` 立即销毁并把队伍送回创建点 | `fuben.py:705`（`exit_instance`）；`engine.py` 的 `_move` `out` 分支（报告记 `:1074`，审核快照 `:1081-1107`） | `d/fuben/*/enter.c:17-29` |
| 实例命名空间 `<sn>/<原房间id>`，销毁后摘除 | `fuben.py:395`（`create`）、`:464`（`destroy`）、`:488`（`_unregister_room`） | `fubend.c:125-146,160-193` |

验收：`tests/test_fuben.py` **20 passed in 0.91s，exit 0**（`kernel/evidence/fuben_core/pytest_fuben.txt`）；定向回归 **75 passed**（`pytest_regression.txt`）；审核全量 **1302 passed / 1 skipped in 114.18s，exit 0**（`kernel/evidence/review/pytest_full.txt`）。抽取器 `--check` 为 `OK ... rooms=38`，两次运行 sha256 同为 `782010a4e43f8507362f83a7e6eae3e78110a4ed8b35220db27e889b15613a61`（`fuben_core/idempotent.txt`、`review/extractor_sha256.txt`）。审核结论 **PASS**。

> 行号/计数口径：`review/REVIEW.md` 是 F1 修复前的快照（`fuben.py` 750 行、19 项测试）；F1 补齐后为 769 行、20 项（`fuben_core/REPORT.md` §1、§4.1）。F1（队伍经验差）已按 `cmds/usr/fuben.c:84-106` 实现：比例 `min/(max/100)<50` 或绝对差 `>2000000` 即拒绝，文案键 `fuben.json:136`；F6 已改为如实的 217 房夹具标注，两项都不再是缺口。

### 7.2 随身商店（已落地）

- 六个分店：`myshop`（元宝）/`myshop1`（元宝票）/`myshop2`（贡献）/`myshop3`（武学残章）/`myshop4`（答题积分）/`myshop5`（代币）。服务层 `kernel/zfxx_kernel/shop.py`（`SHOPS:132`、`ShopService:317`、`buy:538`）。
- 物品抽取：`content/data/shop_items.json` **202 项**、`unresolved` **0**；分布 `clone/vip` 64 / `vip1` 44 / `vip2` 19 / `vip3` 4 / `vip4` 7 / `vip5` 64（`content/tools/extract_shop_items.py`）。
- 卧龙令 `clone/vip2/ling_wolong` 在 `myshop2` 售价 **11111 贡献**（`clone/vip2/ling_wolong.c:22,28-31`；`cmds/usr/myshop2.c:100-106,144-163`）。
- 端到端已验证：贡献 11111 → 买入 → 背包 `query_amount()==1` → `use 卧龙令` → `FubenService.use_token()` 创建 `wolong` 实例（12 个实例房）→ 令牌消耗（`kernel/evidence/shop/e2e.log`）。

### 7.3 令牌获取途径：仍缺（诚实边界）

§2 的获取途径里**只有随身商店这一路已落地**，且只上架了卧龙令：

| 来源 | 状态 | 依据（仅取证） |
| --- | --- | --- |
| 随身·师门贡献商城（卧龙令 11111 贡献） | **已实现** | `kernel/evidence/shop/REPORT.md` §5 `e2e.log` |
| VIP 使者每周领取藏宝图 | 未迁移 | `adm/npc/shizhe.c:292` |
| 五福任务地图 | 未迁移 | `d/city/npc/baozang.c:32` |
| 飞贼 80% 掉落 / 皇陵 NPC 掉落 | 未迁移 | `clone/npc/feizei.c:102-105`、`d/fuben/sshl/npc/h.c:73`、`l.c:71` |
| 限时神秘商人（10 代币、限购 3） | 未迁移 | `adm/npc/shangren.c` |

结论：玩家目前**只能经随身商店买到卧龙令**，其余令牌只能靠测试/管理侧注入；`fuben.json` 的 5 个令牌定义 `available_to_players` 一律为 `false`。

必须一起知道的边界：买到卧龙令后，自然 `use` 仍受「`where` 带前导斜杠 + 世界未收录 `/d/beijing/road1`」影响，会被判「地点不符」；端到端证据用 `FubenService.set_token_where()` 复刻动态 `where` 语义，路径归一化待做（`kernel/evidence/shop/REPORT.md` §7.2；`tests/test_fuben.py:260-263`）。错地点不扣令牌的分支已单独覆盖。

### 7.4 AI 白名单与预算（已落地）

- `kernel/zfxx_kernel/ai/policy.py`：类别表 `observe/move/say/quest/trade/combat/admin`（`COMMAND_CATEGORIES`/`HEAD_CATEGORIES`，`:106-144`）。
- 默认预算（`:51`/`:53`/`:55`）：**256**（单次决策 token）/ **500**（每角色每日行动）/ **2000**（单次输出字符）。
- `admin` 只走 `channel="admin"`；游戏通道拒绝原因 `admin-not-on-game-channel`，未批准命令 `category-not-allowed`。
- 被拒行动在 `AIChannel.execute` 返回 `stage="denied"`，**不触达 `Engine.execute`**；放行动作仍走 `AIManager.act → AIChannel.execute → Session.handle_line → Engine.execute`（`kernel/evidence/ai_policy/REPORT.md` §1、§3、§4）。
- 模型路线（R2）已从硬编码 `look/go/say/exits` 改为按同一类别表推导，并接上单次决策 token 预算（`kernel/evidence/ai_route_commands/REPORT.md` §2、§3；`docs/AI_ROUTES.md` §2.2.4）。
- 仍未做：每日 500 次计数只在进程内（不持久化）、`http_brain` 与 `AIChannel` 两个策略实例不共享用量、管理面 API 未改走策略（`ai_policy/REPORT.md` §8）。

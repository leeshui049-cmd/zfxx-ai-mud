# ZFXX 缺口账本（2026-11-28）

> 定位：把 6 份 `kernel/evidence/gap_closure/0*.md` 的 **B 类（原 mudlib 真缺陷）** 合并成一份去重修复清单，并按写域拆成可并行批次。
> 路线前提：**A 路线** —— 官方现代 FluffOS `v2026.1101.0` 直接运行原 mudlib `mudlib`（0 编译错误，5 处方言补丁见 `zfxx_next/tools/fluffos_compat/apply.py`），Python 只做 AI 外壳。
> 默认修复：B 类不是「照抄继承目标」，而是**要修掉的缺陷**（玩家可感知的文案与规则不得退化）。A 类随驱动消解、C 类只能真机判定，均不在本清单。
> 本账本只写文件、不改代码：未修改任何 6 份证据 md、未改 `content/data`、未改任何 `.py`、未启动服务、未做 git。源码只读用于复核行号。
> 生成时间：2026-11-28（Asia/Shanghai）。

---

## 0. 统计口径

### 0.1 B 类总量（按来源文件）

| 来源 | 系统 | B 类 | 备注 |
|---|---|---:|---|
| `02_skills.md` | 技能 perform | 2 | 夕阳剑法 `ci`/`lian` 的 `valid_enable` 冲突 |
| `03_damage_hooks.md` | 伤害/状态钩子 | 9 | 7 缺失条件程序 + 1 接口错配 + 1 死代码 |
| `04_npc_behavior.md` | NPC 行为与对话 | 11 | 10 条 chat 缺陷（1 坏引用 + 9 死配置）+ 1 条附属数据坏路径 |
| `05_world.md` | 世界装配 | 76（官方）/ 77（逐行） | 物件 15 文件 / 16 处引用 + 出口 60 目标 / 113 边 + 入口 1 |
| `06_systems.md` | 社交/经济/任务/帮助 | 10 | 社交 5 + 经济 3 + 任务 1 + 帮助 1 |
| `01_actions.md` | 按钮/动作 | 0 | 逐条排查未发现坏引用 |
| **合计（缺陷行）** | | **109** | 本账本逐行口径（世界 16+60+1=77）；按 05 官方「15 个不同物件文件」口径则为 **108**（世界 76） |
| **合计（默认世界口径）** | | **94** | 05 只计 fengchan 1 处物件 + 出口 60 + 入口 1 = 62 |

口径差异说明（必须保留，避免再出现「数字横漂」）：

- 05 号文件「B 条目 = 60 + 1 + 1 = 62（默认世界）/ 60 + 1 + 15 = 76（全量）」。其 15 是 `objects_full.json:stats.missing_object_files` 的**不同目标文件数**；本账本按「可执行修改点」列 **16 处引用**，因为 `d/wudu/huxue1.c:16` 与 `d/wudu/huxue2.c:17` 共用同一个缺失文件 `clone/quarry/laohu`。两者不是矛盾，是「文件数 vs 引用数」。
- 04 号文件正文口径是「30 子面条目 / 去重 56 记录 = 10 chat + 45 假主题 + 1 解析残片」，**不含** `adm/npc/youxun`（§3.5 的附属数据单列）。本账本把 youxun 计入游戏缺陷（B-04-11），因它是源码坏路径、玩家可感知（巡捕无衣可穿）。
- 01 号文件 B=0，不需要任何修复条目。

### 0.2 清单质量缺陷（非游戏缺陷，单独计数）

| 类别 | 记录数 | 说明 |
|---|---:|---|
| `//` 注释假主题 | 35 | 抽取器未屏蔽 `//`，污染 `npc_behavior_full.json` |
| `/* */` 块注释假主题 | 10 | `adm/npc/luban.c:295-304` 被当成真实主题 |
| 块注释解析残片 | 1 | `/* "建房"` 与 `*/` 被当映射条目 |
| **小计（注释类）** | **46** | 对应 04 的「45 假主题 + 1 残片」；**不改 mudlib，改抽取器** |
| 其他清单质量问题 | 8 项 | 见 §6.2，含 stats 滞后、行号漂移、口径不可复现、跨文件误判 |

### 0.3 执行粒度

本账本有 **77 个工作单元**（技能 2 + 条件 9 + NPC 11 + 世界 45 + 系统 10），拆成 **14 个并行批次**；世界 15 个物件文件/16 处引用、60 个悬挂出口目标、1 个入口在账本中逐条列出，批次里按「写域簇」归并（同一文件的多条缺陷强制同批）。批次详见 §7。

---

## 1. 技能 perform（B-02，2 条）

> 证据文件：`kernel/evidence/gap_closure/02_skills.md` §5。判定：源码把「可激发类型」和「招式要求的类型」写矛盾，FluffOS 原样执行也放不出。

| 编号 | 系统 | 具体缺陷 | 文件:行号 | 玩家可感知性 | 修复建议 | 证据 |
|---|---|---|---|---|---|---|
| B-02-01 | 技能·perform | 夕阳剑法「刺剑」要求 `query_skill_mapped("sword")=="xiyang-jian"`，但技能 `valid_enable()` 只允许 `blade`/`parry` → 门槛恒失败，招式不可达 | `kungfu/skill/xiyang-jian/ci.c:39` + `kungfu/skill/xiyang-jian.c:80` | **高**：玩家无论如何激发都放不出「刺剑」 | `valid_enable()` 加 `"sword"`（一处修改同时解决 ci/lian） | 02 §5 |
| B-02-02 | 技能·perform | 夕阳剑法「连环剑」同一矛盾；这是 4 条 `executable=false` 中唯一被 `unsupported.reason="valid-enable-mismatch"` 标出的 | `kungfu/skill/xiyang-jian/lian.c:38` + `kungfu/skill/xiyang-jian.c:80` | **高**：绝招不可达 | 同 B-02-01，一次修改 | 02 §5 |

> 复核：`xiyang-jian.c:80` 实际为 `int valid_enable(string usage) { return usage == "blade" || usage == "parry"; }`；`ci.c:39`/`lian.c:38` 实际为 `query_skill_mapped("sword") != "xiyang-jian"`。已确认。

---

## 2. 伤害/状态钩子（B-03，9 条）

> 证据文件：`kernel/evidence/gap_closure/03_damage_hooks.md` §3。机制：`feature/condition.c:23-47 get_cnd_object()` 按 `CONDITION_D(x)="/kungfu/condition/"+x` 加载，失败只记 `condition.err` 并返回 0；`affect_by` 还会调 `do_effect`。

| 编号 | 系统 | 具体缺陷 | 文件:行号 | 玩家可感知性 | 修复建议 | 证据 |
|---|---|---|---|---|---|---|
| B-03-01 | 伤害/状态 | 施毒引用 `/kungfu/condition/qzhu_poison.c`，文件不存在 → `get_cnd_object` 必失败，整条分支空操作 | `kungfu/skill/qianzhu-wandushou.c:79`（缺 `kungfu/condition/qzhu_poison.c`） | **中**：千蛛万毒手的中毒效果完全不出 | 新建条件程序（参照同目录同类毒） | 03 B1 |
| B-03-02 | 伤害/状态 | `apply_condition("wudu_poison")` 无对应条件程序；心跳加载失败即 `clear_condition`，毒永不生效 | `kungfu/skill/wudu-zhang.c:101`（缺 `kungfu/condition/wudu_poison.c`） | **中高**：五毒掌毒效丢失 | 新建 `wudu_poison.c` | 03 B2 |
| B-03-03 | 伤害/状态 | `apply_condition("wuduz_poison")` 同类缺失 | `kungfu/skill/wudu-shenzhang.c:79`（缺 `kungfu/condition/wuduz_poison.c`） | **中** | 新建 `wuduz_poison.c` | 03 B3 |
| B-03-04 | 伤害/状态 | `zimu-zhen` 的 `du` 数组 24 个候选名中 `"zmqidu_poison"` 无对应条件程序；随机选中时该次施毒失败 | `kungfu/skill/zimu-zhen.c:7-30`（数组）、`:210`（`apply_condition(du[random(sizeof(du))],25)`） | **低中**：24 分支中 1 个随机失败 | 新建 `zmqidu_poison.c`（或从 `du` 数组删该名，但会改随机分布） | 03 B4 |
| B-03-05 | 伤害/状态 | `apply_condition("ninemoonpoison")` 无对应条件程序 | `kungfu/skill/nine-moon-force.c:37`（缺 `kungfu/condition/ninemoonpoison.c`） | **中**：九阴真经毒伤丢失 | 新建 `ninemoonpoison.c` | 03 B5 |
| B-03-06 | 伤害/状态 | 冰魄刀同分支 `apply_condition("x2_sandu",20)`，`x2_sandu.c` 全库不存在（同分支 `sanpoison.c` 存在） | `kungfu/skill/bingpo-blade.c:122` | **中**：分支执行到即失败 | 新建 `kungfu/condition/x2_sandu.c` | 03 B6 |
| B-03-07 | 伤害/状态 | 玄天指同一段复制代码，缺 `x2_sandu.c` | `kungfu/skill/xuantian-strike.c:157` | **中** | 与 B-03-06 共用同一个新文件 | 03 B7 |
| B-03-08 | 伤害/状态 | `xuanming_poison.c` 是旧式接口：只 `inherit F_CLEAN_UP`、无 `do_effect`；`update_condition(object me)` 单参而 `feature/condition.c:128` 固定传 2 实参 → `affect_by` 必失败（只能被 `apply_condition` 用） | `kungfu/condition/xuanming_poison.c:12`（文件存在，接口错） | **高**：玄冥掌毒通过 `affect_by` 完全不生效 | 改 `inherit POISON`（或补 `do_effect`），并把 `update_condition` 改为 `(object me, int duration)` 双参 | 03 B8 |
| B-03-09 | 伤害/状态 | 死代码：局部 `level2` 声明后从未赋值（=0），`random(0)>80` 恒假；且 `:167` 有 `if(userp(me)) return;` 只对 NPC 生效 | `kungfu/skill/qingmang-jian.c:162`（声明）、`:172`（判定） | **低**：原服即无此效果，玩家不会觉得「丢了东西」 | 明确意图后改用 `level`（疑似笔误）或删除该分支；不要静默保留恒假代码 | 03 B9 |

> 复核：6 个缺失条件文件 `qzhu_poison/wudu_poison/wuduz_poison/zmqidu_poison/ninemoonpoison/x2_sandu` 全部 `test -f` 失败；`xuanming_poison.c` 确认无 `do_effect`、`update_condition(object me)` 单参；`qingmang-jian.c:162/172` 与证据一致。

---

## 3. NPC 行为与对话（B-04，11 条）

> 证据文件：`kernel/evidence/gap_closure/04_npc_behavior.md` §3。注意：45 个注释假主题**不在此表**，见 §6.1（属清单质量缺陷，改抽取器而非 mudlib）。

| 编号 | 系统 | 具体缺陷 | 文件:行号 | 玩家可感知性 | 修复建议 | 证据 |
|---|---|---|---|---|---|---|
| B-04-01 | NPC·chat | `call_out("announce_success",4,me,who)` 与 `remove_call_out("announce_success")`，但全库 14k `.c`/`.h` 无 `announce_success` 定义 → 奖励播报永不发生 | `d/changan/npc/yuanwai.c:113-114` | **中**：交任务后应有播报却静默 | 补 `announce_success()` 实现（保持原有播报节奏） | 04 §3.1 |
| B-04-02 | NPC·chat | 设的是 `set("chat_msg_chance",5)`，键名错；`chat_chance` 从未设置 → `npc.c:365` 取 0，永不说话 | `d/guiyun/npc/seller.c:24` | **高**：卖货 NPC 一句台词都没有 | 改键名为 `chat_chance`（或补 `set("chat_chance",N)`） | 04 §3.2 |
| B-04-03 | NPC·chat | 同上 | `d/heimuya/npc/seller.c:26` | **高** | 同上 | 04 §3.2 |
| B-04-04 | NPC·chat | 同上 | `d/mingjiao/npc/seller.c:26` | **高** | 同上 | 04 §3.2 |
| B-04-05 | NPC·chat | 同上 | `d/songshan/npc/seller.c:25` | **高** | 同上 | 04 §3.2 |
| B-04-06 | NPC·chat | 同上 | `d/village/npc/seller.c:26` | **高** | 同上 | 04 §3.2 |
| B-04-07 | NPC·chat | 只 `set("chat_msg",...)`，全文件无 `chat_chance`（继承 `NPC`，基类无默认值） | `d/city/npc/guigong.c:15` | **高** | 补 `set("chat_chance", N)`，数值按台词数量取 5–20 | 04 §3.2 |
| B-04-08 | NPC·chat | 同上 | `d/emei/npc/frog.c:21` | **高** | 同上 | 04 §3.2 |
| B-04-09 | NPC·chat | 同上 | `d/guiyun/npc/haojie.c:22` | **高** | 同上 | 04 §3.2 |
| B-04-10 | NPC·chat | 同上 | `d/motianya/npc/dingdang.c:43` | **高** | 同上 | 04 §3.2 |
| B-04-11 | NPC·装备（附属数据） | `carry_object("d/city/obj/cloth")` 无前导 `/`，LPC 按当前对象目录相对解析为 `/adm/npc/d/city/obj/cloth`（不存在）；`carry_object` 在 `inherit/char/npc.c:13` 直接 `new(file)`，不补斜杠 → 巡捕没衣服 | `adm/npc/youxun.c:61` | **中**：NPC 裸装/外观异常 | 补前导 `/`：`carry_object("/d/city/obj/cloth")` | 04 §3.5 |

> 复核：`grep chat_chance` 在 9 个 NPC 文件中 0 命中；`announce_success` 全库仅 `yuanwai.c:113/114` 两处调用、无定义；`youxun.c:61` 原文确无前导 `/`。

---

## 4. 世界装配（B-05，76 条）

> 证据文件：`kernel/evidence/gap_closure/05_world.md` §3。分三类：物件引用 16 处（15 个不同缺失文件）、悬挂出口 60 目标/113 边、入口 1 条。
> `05` 的「默认世界 62 / 全量 76」口径见 §0.1；本节按**可执行修改点**逐条列。

### 4.1 物件引用目标缺失（16 处引用 / 15 个不同文件）

| 编号 | 系统 | 具体缺陷 | 文件:行号 | 玩家可感知性 | 修复建议 | 证据 |
|---|---|---|---|---|---|---|
| B-05-O01 | 世界·物件 | `set("objects")` 写 `"clone/npc/meng-zhu"`，相对解析为 `d/taishan/clone/npc/meng-zhu.c`（不存在）；根 `clone/npc/meng-zhu.c` 存在 → **默认世界唯一物件 B** | `d/taishan/fengchan.c:19` | **中**：封禅台守卫/相关 NPC 不刷 | 补前导 `/` | 05 §3.1 #1 |
| B-05-O02 | 世界·物件 | `clone/quarry/eyu` 相对解析不存在，根目录也不存在 | `d/jueqing/eyutan2.c:12` | **低**：该房缺鱼形怪 | 补物件文件，或删除该条目 | 05 §3.1 #2 |
| B-05-O03 | 世界·物件 | `clone/quarry/lang` 根也不存在 | `d/wudu/langwo.c:16` | **低** | 补文件或删条目 | 05 #3 |
| B-05-O04 | 世界·物件 | `clone/quarry/lang2` 根也不存在 | `d/wudu/langwo.c:17` | **低** | 补文件或删条目 | 05 #4 |
| B-05-O05 | 世界·物件 | `clone/quarry/laohu` 根也不存在（与 O06 共用同一缺失文件） | `d/wudu/huxue1.c:16` | **低** | 补文件或删条目 | 05 #5 |
| B-05-O06 | 世界·物件 | 同上，同一 `laohu` | `d/wudu/huxue2.c:17` | **低** | 与 O05 同一修复 | 05 #5 |
| B-05-O07 | 世界·物件 | `clone/quarry/tu` 根也不存在 | `d/wudu/xiaolu.c:16` | **低** | 补文件或删条目 | 05 #6 |
| B-05-O08 | 世界·物件 | `d/baiyun/d/guanwai/obj/junksword` 相对解析不存在；根 `d/guanwai/obj/junksword.c` 存在（漏写 `/`） | `d/baiyun/jianlin.c:25` | **中**：剑林缺剑 | 补前导 `/` | 05 #7 |
| B-05-O09 | 世界·物件 | `d/jfjwm/d/jfjwm/npc/chenzhen` 相对解析不存在；根 `d/jfjwm/npc/chenzhen.c` 存在（漏写 `/`） | `d/jfjwm/jinwumen.c:37` | **中** | 补前导 `/` | 05 #8 |
| B-05-O10 | 世界·物件 | `d/lingxiao/clone/food/jitui`；根 `clone/food/jitui.c` 存在（漏写 `/`） | `d/lingxiao/houyuan2.c:27` | **中**：厨房缺食物 | 补前导 `/` | 05 #9 |
| B-05-O11 | 世界·物件 | `d/lingxiao/clone/food/jiudai`；根 `clone/food/jiudai.c` 存在（漏写 `/`） | `d/lingxiao/houyuan2.c:28` | **中** | 补前导 `/` | 05 #10 |
| B-05-O12 | 世界·物件 | `d/meizhuang/obj/wall.c` 不存在，根也不存在 | `d/meizhuang/xiaowu.c:19` | **低** | 补文件或删条目 | 05 #11 |
| B-05-O13 | 世界·物件 | `d/xuantian/d/xuantian/npc/han`；根 `d/xuantian/npc/han.c` 存在（漏写 `/`） | `d/xuantian/door.c:18` | **中**：须弥天 NPC 不刷 | 补前导 `/` | 05 #12 |
| B-05-O14 | 世界·物件 | `d/xuantian/d/xuantian/npc/wuming`；根 `d/xuantian/npc/wuming.c` 存在（漏写 `/`） | `d/xuantian/lyj.c:18` | **中** | 补前导 `/` | 05 #13 |
| B-05-O15 | 世界·物件 | `obj/money/thousand-cash` 相对解析不存在，根也不存在 | `d/wanmei/outcave.c:19` | **低** | 补文件或删条目 | 05 #14 |
| B-05-O16 | 世界·物件 | `quest/skills2/wakuang/kuang/kuangmai` 根也不存在 | `d/lingxiao/wave1.c:21` | **低** | 补文件或删条目 | 05 #15 |

### 4.2 悬挂出口（60 目标 / 113 边，按源房间文件归为 28 个写域簇）

> 60 个目标的逐条明细见 **附录 A**；本节按「源房间文件簇」列，簇内目标数与边数见括注。修复动作：`漏写 /` 一律补前导 `/`；`文件不存在` 需按区域设计补建目标房或删除该出口，**不得保留悬空**。

| 编号 | 系统 | 具体缺陷 | 文件:行号 | 玩家可感知性 | 修复建议 | 证据 |
|---|---|---|---|---|---|---|
| B-05-E01 | 世界·出口 | 出口 `down` → `d/baiyun/falling`，目标文件不存在 | `d/baiyun/skyroom.c:16` | **中**：白云区下行死路 | 补建目标房或删出口 | 05 §3.2 #1 |
| B-05-E02 | 世界·出口 | 出口 `east` → `d/city/road1` 不存在 | `d/city/damo.c:16` | **高**：城区可达房，方向看得见走不通 | 补建 `road1`（与其他 road* 同族） | #2 |
| B-05-E03 | 世界·出口 | `west` → `d/city/road10` 不存在 | `d/city/quanzhou.c:14` | **中** | 补建或删出口 | #3 |
| B-05-E04 | 世界·出口 | `west` → `d/city/road7` 不存在 | `d/city/shenlong.c:15` | **中** | 补建或删出口 | #4 |
| B-05-E05 | 世界·出口 | `east` → `d/city/road2` 不存在 | `d/city/tianshan.c:16` | **中** | 补建或删出口 | #5 |
| B-05-E06 | 世界·出口 | `north` → `d/city/wuguan/damen` 不存在 | `d/city/wuguan.c:48` | **高**：武馆正门方向不可通 | 补建武馆大门或改指武馆内部 | #6 |
| B-05-E07 | 世界·出口 | `south` → 解析成 `d/city3/d/tangmen/chapu`；应为 `d/tangmen/chapu`（存在），漏写 `/` | `d/city3/tanggate.c:19` | **高**：唐门入口不可通 | 补前导 `/` | #7 |
| B-05-E08 | 世界·出口 | 2 条：`north`→`d/gaibang/d/gaibang/jingji/enter`、`out`→`d/gaibang/d/city/guangchang`，均漏写 `/`，真实目标存在 | `d/gaibang/inhole.c:15,16` | **中**：丐帮入口/回城两向都不通 | 补前导 `/` | #8,#9 |
| B-05-E09 | 世界·出口 | `out` → `d/gaibang/d/xuedao/hollow`，漏写 `/`，真实目标 `d/xuedao/hollow` 存在 | `d/gaibang/underxs.c:16` | **中** | 补前导 `/` | #10 |
| B-05-E10 | 世界·出口 | `west` → `d/gaibang/d/xingxiu/silk4`，漏写 `/` | `d/gaibang/underxx.c:16` | **中** | 补前导 `/` | #11 |
| B-05-E11 | 世界·出口 | 5 条（`west/north/south/east/down`）→ `d/hainan/obj/{desert1,desert3,desert7,desert8,quicksand4}` 全不存在 | `d/hainan/obj/liusha.c:16,17,18,19,20` | **高**：流沙房四面无路，玩家陷沙后可能困死 | 补建目标房（沙漠链）或改指现有沙漠房 | #12-#16 |
| B-05-E12 | 世界·出口 | `north` → `d/quanzhou/zhulin` 不存在 | `d/hainan/tohaitan.c:14` | **中** | 补建或删出口 | #17 |
| B-05-E13 | 世界·出口 | `south` → `d/city2/zhengmen` 不存在 | `d/huanggon/qihedian.c:12` | **低** | 补建或删出口 | #18 |
| B-05-E14 | 世界·出口 | `south` → `d/huanggon/taihedai` 不存在 | `d/huanggon/tinglang2.c:16` | **中**：故宫长廊断链 | 补建或删出口 | #19 |
| B-05-E15 | 世界·出口 | `east` → `include/net/kunning`，出口指向 include 目录（非房间） | `d/huanggon/tinglang3.c:16` | **中** | 删除该出口或改指真实房间 | #20 |
| B-05-E16 | 世界·出口 | `east` → `d/huashan/road1` 不存在 | `d/huashan/doctorroom.c:14` | **中** | 补建或删出口 | #21 |
| B-05-E17 | 世界·出口 | `southwest` → `d/shenfeng/kunlun7` 不存在 | `d/kunlun/klshanlu.c:14` | **低** | 补建或删出口 | #22 |
| B-05-E18 | 世界·出口 | `south` → `d/lingxiao/bingqiao` 不存在 | `d/lingxiao/yuan.c:18` | **中**：凌霄城冰桥缺失 | 补建或删出口 | #23 |
| B-05-E19 | 世界·出口 | `east` → `d/migong/d/xiangyang/caodi3`；应为 `d/xiangyang/caodi3`（存在），漏写 `/` | `d/migong/migong1.c:14` | **低** | 补前导 `/` | #24 |
| B-05-E20 | 世界·出口 | `out` → `d/lanzhou/guangchang` 不存在 | `d/mingjiao/didao2.c:13` | **中** | 补建或删出口 | #25 |
| B-05-E21 | 世界·出口 | 2 条：`north`→`d/quanzhou/laozhai`、`west`→`d/quanzhou/zahuopu` 均不存在 | `d/quanzhou/xijie.c:16,17` | **中**：泉州西街两向死路 | 补建或删出口 | #26,#27 |
| B-05-E22 | 世界·出口 | `east` → `d/tangmen/jizhuting` 不存在 | `d/tangmen/huayuan.c:18` | **中** | 补建或删出口 | #28 |
| B-05-E23 | 世界·出口 | `east` → `d/tiezhang/d/xiangyang/caodi6`；应为 `d/xiangyang/caodi6`（存在），漏写 `/` | `d/tiezhang/hunanroad1.c:14` | **低** | 补前导 `/` | #29 |
| B-05-E24 | 世界·出口 | `east` → `d/wudang/lameigt` 不存在（疑为 `langmei` 拼写错位） | `d/wudang/langmei.c:31` | **低** | 改为 `d/wudang/langmei` 自环/相邻房，或补建 | #30 |
| B-05-E25 | 世界·出口 | `westup` → `d/xingxiu/btshan1` 不存在 | `d/xingxiu/btshan.c:17` | **低** | 补建或删出口 | #31 |
| B-05-E26 | 世界·出口 | **须弥天簇**：22 个目标（`d/xuantian/d/xuantian/room1..room15`、`lyj/chi/shui/lian/pomiao/dadao/xiaolu`、`d/xuantian/d/city/work1`）全部漏写 `/`，真实文件均存在；涉及约 25 个源房间文件、覆盖 54 个源房间中的大半 | `d/xuantian/{lyj,pomiao,room1..room15,door,xiaolu,xiaojin,lian,work}.c`（详见附录 A #32-#53） | **中**：须弥天在默认世界步行不可达的主因之一，玩家被传送进去后大面积走不通 | 批量补前导 `/`（建议脚本化，但禁止正则误改注释） | #32-#53 |
| B-05-E27 | 世界·出口 | `west` → `d/yihua/d/xuantian/dadao`，漏写 `/`，真实 `d/xuantian/dadao` 存在 | `d/yihua/xiaojin.c:17` | **低** | 补前导 `/` | #54 |
| B-05-E28 | 世界·出口 | **镇魂簇**：6 个目标（`d/zhenhun/d/zhenhun/{chuji/chuji,zhongji/zhongji,gaoji/gaoji}` 与反向 `.../enter`）全部漏写 `/` | `d/zhenhun/enter.c:11,12,13`、`d/zhenhun/chuji/chuji.c:10`、`d/zhenhun/gaoji/gaoji.c:10`、`d/zhenhun/zhongji/zhongji.c:10` | **中**：镇魂副本三层入口全断 | 批量补前导 `/` | #55-#60 |

### 4.3 入口点（1 条）

| 编号 | 系统 | 具体缺陷 | 文件:行号 | 玩家可感知性 | 修复建议 | 证据 |
|---|---|---|---|---|---|---|
| B-05-EN1 | 世界·入口 | `fly` 登记 `"mu" : "/d/amu/main"`，但 `d/amu/` 是空目录、`/d/amu/main.c` 不存在；`transfer_points.json` 该条 `reason` 误写「源码存在」 | `cmds/usr/fly.c:63` | **中**：`fly mu` 落到不存在的房间（报错/失败） | 补建 `d/amu/main.c`，或删除该 fly 登记 | 05 §3.3 |

---

## 5. 系统（B-06，10 条）

> 证据文件：`kernel/evidence/gap_closure/06_systems.md` §3。

| 编号 | 系统 | 具体缺陷 | 文件:行号 | 玩家可感知性 | 修复建议 | 证据 |
|---|---|---|---|---|---|---|
| B-06-01 | 社交·频道 | `tune` 提供 `tune biaoqing` 菜单项，但 `channeld.c` 的 16 个频道键里没有 `biaoqing`；未知频道只回提示 → 死 UI 入口 | `cmds/std/tune.c:22` + `adm/daemons/channeld.c:25-141` | **高**：玩家点「动作频道」永远打不开 | 删除该菜单行（推荐），或新增 `biaoqing` 频道（属扩功能） | 06 §2.1 #2 |
| B-06-02 | 社交·表情 | `data/emoted.o` 908 条表情中 195 条首字段 `time=0`，`semote -r` 的「最近」排序失真 | `data/emoted.o` | **中**：玩家看「最近使用」顺序错乱 | 回填 195 条 time（脚本改存档；不改源码） | 06 #4 |
| B-06-03 | 社交·帮会 | 宣战只写 `attackby` 名单；全库检索 `"attackby"` 仅 3 处写入、无消费方 → 只有宣战没有帮会战结算 | `cmds/usr/banghui.c:140-143` | **高**：宣战后什么也不会发生 | 按已授权的产品方案实现结算，或先删宣战入口避免误导 | 06 #5 |
| B-06-04 | 社交·队伍 | `aliasd.c` 有 `"tt*": "team emote"`，但 `cmds/std/team/emote.c` 不存在（目录仅 cleader/dismiss/form/kill/swear/talk/with）→ `tt` 落到「你要发什么队伍命令？」 | `adm/daemons/aliasd.c:28` + `cmds/std/team.c:52` | **中**：`tt` 命令完全不可用 | 新建 `cmds/std/team/emote.c`，或删 `tt*` 别名 | 06 #14 |
| B-06-05 | 社交·队伍 | 原服没有组队经验/物品分配；`feature/team.c` 全文无分配，`combatd.c` 只给击杀者经验 | `feature/team.c`（全文）+ `adm/daemons/combatd.c:1905,1912` | **高**：组队毫无收益，与玩家预期不符 | 按产品决定实现分配（属新增系统，不是修 bug；需明示） | 06 #15 |
| B-06-06 | 经济·兑换点 | 兑换点只消费不获取：`who->add("suit_point",...)` 在 angelus `:72/:81`、jihaolan `:67/:76` 全被注释，但 `:73/:82`、`:68/:77` 的 `message_vision` 仍宣称「兑换点已经给你了」 | `d/city/npc/angelus.c:72,73,81,82`；`d/city/npc/jihaolan.c:67,68,76,77` | **高**：文案撒谎 + 兑换点断供，属经济链断裂 | 取消注释 `add`（保留原设计数值），使文案与实现一致 | 06 §3 #6 |
| B-06-07 | 经济·黑市 | 回收入口被注释：`//add_action("do_huishou","huishou")`（`:36`）、菜单项也注释（`:16`），但 `:79` `do_huishou` 实现完整 | `d/city/heishi.c:16,36` | **高**：黑市回收玩法不可达 | 取消两处注释（功能已完整） | #7 |
| B-06-08 | 经济·礼包码 | 上限判断 `if (me->query("duihuanma/libao") >= 16)` 因 `:21` 的 `//me->add(...)` 被注释而永假 → 礼包码 666 可重复领取 | `cmds/usr/duihuanma.c:14,21` | **高**：经济漏洞，可无限刷 | 取消 `:21` 自增注释 | #8 |
| B-06-09 | 任务·供给 | `quest/supply.c` 的接收点表引用 `/d/dali/bingying`，该房间文件不存在（全库只有 changan/suzhou/xiangyang 有 `bingying`） | `adm/daemons/quest/supply.c:36` | **中**：大理解锁类供给任务接不到 | 补建 `d/dali/bingying.c`，或把该条改指现存 `bingying` | #9 |
| B-06-10 | 帮助 | `help` 无参读 `help/tit/topics`，该文件不存在且全库无生成方 → 直接落到「没能找到帮助主题。」 | `cmds/usr/help.c:20`（缺 `help/tit/topics`） | **高**：新玩家 `help` 基本失效 | 生成 `help/tit/topics` 索引（按现有 help 文件），或在 `help.c` 加降级路径 | #10 |

> 复核：`duihuanma.c:14/:21`、`heishi.c:16/:36`、`angelus.c:72-73/:81-82`、`jihaolan.c:67-68/:76-77`、`help.c:20`、`supply.c:36`、`aliasd.c:28` 均与证据一致；`help/tit/topics`、`cmds/std/team/emote.c`、`d/dali/bingying.c`、`d/amu/main.c` 全部 `test -e` 失败。

---

## 6. 清单质量缺陷（不是游戏缺陷，单独计数）

> 这些不是原 mudlib 的内容缺失，而是**抽取器/清单**的问题。修复对象是提取脚本与数据，不是 LPC 源码；**不要混进 B 类修复批次**。

### 6.1 注释未屏蔽导致的假主题（46 记录）

**类别 A：`//` 注释假主题（35 条）** —— `content/data/npc_behavior_full.json` 的 `ask_topics` 未屏蔽 `//`；`npc_inquiry_answers.json` 已屏蔽，所以这 35 条不在 254/530 分母内，但 Python 对话层（读 `npc_behavior_full`）会多出这些主题。

| NPC | 主题 | 文件:行号 | kind |
|---|---|---|---|
| `adm/daemons/task/npc/zixu` | 心魔 | `adm/daemons/task/npc/zixu.c:43` | function |
| `adm/npc/shizhe` | 开服礼包 | `adm/npc/shizhe.c:43` | function |
| `adm/npc/shizhe` | 测试礼包 | `adm/npc/shizhe.c:42` | function |
| `adm/npc/shizhe` | 藏宝图 | `adm/npc/shizhe.c:40` | function |
| `adm/npc/wizard` | 弟子贡献 | `adm/npc/wizard.c:90` | function |
| `adm/npc/wizard` | 春节回馈 | `adm/npc/wizard.c:95` | function |
| `d/baiyun/npc/oldfox` | baiyundao | `d/baiyun/npc/oldfox.c:33` | text |
| `d/baiyun/npc/xiu1` | master ximen | `d/baiyun/npc/xiu1.c:20` | text |
| `d/baiyun/npc/xiu1` | master ye | `d/baiyun/npc/xiu1.c:18` | text |
| `d/baiyun/npc/xiu2` | master ximen | `d/baiyun/npc/xiu2.c:20` | text |
| `d/baiyun/npc/xiu2` | master ye | `d/baiyun/npc/xiu2.c:18` | text |
| `d/baiyun/npc/xiu3` | master ximen | `d/baiyun/npc/xiu3.c:20` | text |
| `d/baiyun/npc/xiu3` | master ye | `d/baiyun/npc/xiu3.c:18` | text |
| `d/baiyun/npc/xiu4` | hua manlou | `d/baiyun/npc/xiu4.c:22` | text |
| `d/baiyun/npc/xiu4` | master ximen | `d/baiyun/npc/xiu4.c:20` | text |
| `d/baiyun/npc/xiu4` | master ye | `d/baiyun/npc/xiu4.c:18` | text |
| `d/bangpai/farm/laonong` | 扩建 | `d/bangpai/farm/laonong.c:18` | function |
| `d/beijing/npc/wangym3` | #1-成就奖励 | `d/beijing/npc/wangym3.c:29` | function |
| `d/city/npc/shutong` | 抄书 | `d/city/npc/shutong.c:24` | function |
| `d/city/npc/xiaoer2` | 挖宝消息 | `d/city/npc/xiaoer2.c:19` | text |
| `d/city/npc/xiaoer2` | 送货消息 | `d/city/npc/xiaoer2.c:20` | text |
| `d/city/npc/zhu` | 抄书 | `d/city/npc/zhu.c:35` | function |
| `d/city/wuguan/npc/dizi8` | exp | `d/city/wuguan/npc/dizi8.c:28` | dynamic |
| `d/city/wuguan/npc/dizi8` | fight | `d/city/wuguan/npc/dizi8.c:48` | dynamic |
| `d/city/wuguan/npc/dizi8` | pot | `d/city/wuguan/npc/dizi8.c:37` | dynamic |
| `d/heimuya/npc/fansong` | #11-刀影重重 | `d/heimuya/npc/fansong.c:65` | function |
| `d/heimuya/npc/xiang` | #11-望断秋水 | `d/heimuya/npc/xiang.c:28` | function |
| `d/heimuya/npc/zhang1` | #11-天旋地转 | `d/heimuya/npc/zhang1.c:42` | function |
| `d/lingxiao/npc/wang-wanyi` | dodge | `d/lingxiao/npc/wang-wanyi.c:28` | text |
| `d/lingxiao/npc/zhang` | jiu | `d/lingxiao/npc/zhang.c:27` | function |
| `d/newtt/obj/wizard` | 新人注意说明 | `d/newtt/obj/wizard.c:89` | text |
| `d/wanmei/npc/master` | apprentice | `d/wanmei/npc/master.c:44` | dynamic |
| `kungfu/class/emei/li` | back | `kungfu/class/emei/li.c:54` | function |
| `kungfu/class/kunlun/hetaichong` | 绝招 | `kungfu/class/kunlun/hetaichong.c:81` | text |
| `kungfu/class/wudu/hetieshou` | 万毒窟 | `kungfu/class/wudu/hetieshou.c:126` | function |

修复：抽取器在解析 `set("inquiry",([...]))` 前先剥离 `//` 行注释与 `/* */` 块注释，然后重生成 `npc_behavior_full.json`；同时加「主题行必须以未被注释的引号开头」断言。

**类别 B：`/* */` 块注释假主题（10 条）+ 解析残片（1 条）** —— `adm/npc/luban.c:293` 的 `set("inquiry",([` 中 `:294` 是真主题「买房」，`:295-304` 整段被 `/* ... */` 注释，抽取器误当真实主题；`ask_*` 函数是 `private int`（`:800-1012`），又导致 `find_function_body` 找不到。

| NPC | 主题 | 文件:行号 |
|---|---|---|
| `adm/npc/luban` | 建房 | `adm/npc/luban.c:295` |
| `adm/npc/luban` | 图纸 | `adm/npc/luban.c:296` |
| `adm/npc/luban` | 拆房 | `adm/npc/luban.c:297` |
| `adm/npc/luban` | 重建 | `adm/npc/luban.c:298` |
| `adm/npc/luban` | 钥匙 | `adm/npc/luban.c:299` |
| `adm/npc/luban` | 新锁匙 | `adm/npc/luban.c:300` |
| `adm/npc/luban` | 描述 | `adm/npc/luban.c:301` |
| `adm/npc/luban` | 修改信息 | `adm/npc/luban.c:302` |
| `adm/npc/luban` | 绘画技巧 | `adm/npc/luban.c:303` |
| `adm/npc/luban` | 镶嵌技艺 | `adm/npc/luban.c:304` |
| `adm/npc/luban` | 残片 `*/` | `adm/npc/luban.c:305`（解析产物，非源码主题） |

修复：同一处——抽取器先剥块注释；`private` 前缀要纳入函数识别；修正后 `npc_inquiry_answers` 的 B=11 与 `inquiry_effects` 的 B=9 应双双归零（这些 B 全由假主题造成）。

### 6.2 其他清单质量问题（8 项）

| 编号 | 问题 | 位置 | 影响 |
|---|---|---|---|
| Q-01 | `city_objects.json` 自带 `stats` 写 90 房/144 条，与实际 records（118 房/154 条）不一致（stats 字段滞后） | `content/data/city_objects.json:stats` | 05 号复算口径漂移的直接来源 |
| Q-02 | `transfer_points.json` 的 `fly mu` 条目 `reason` 写「源码存在」，与文件系统不符（`d/amu/` 为空目录） | `content/data/transfer_points.json` | 会把 B 类误读成 A 类 |
| Q-03 | `social_full.json` 的 `rank_runtime_data` 自述 `data/topd.o` 是空映射 `([])`，实测含 24 条榜单记录 | `content/data/social_full.json` | 清单证据会过期，需 `measured_at`/`source_sha` |
| Q-04 | `economy_full.json` 的 `unresolved.suit_point.grant` 写 `jihaolan.c:71`，实际注释在 `:67` 和 `:76` | `content/data/economy_full.json` | 行号引用漂移 |
| Q-05 | `rule_ledger.json` 只聚合 `quest_supply/explore/search/deliver/shen` 共 36 条，漏 `quest_shimen` 6 条 | `content/data/rule_ledger.json` | 「规则账本」自身不完整 |
| Q-06 | 「32 份缺口清单」无法复现：实测 61 个文件带缺口字段、字段名至少 16 种、分母至少 12 种；`tmp/gap_numbers.py` 只聚合 8 份 | 全 `content/data` + `kernel/**/data` + evidence | 缺统一 coverage 表（设计见 06 §4.1） |
| Q-07 | `npc_behavior_full.json` 的 `ask_topics` 口径 1182 条，与 `npc_inquiry_answers` 的 1052 条不是同一批次（前者未屏蔽 `//`） | 两份数据文件 | 直接导致 §6.1 的 35 条假主题，清单一加总就错 |
| Q-08 | 06 §2.6 把 `adm/npc/youxun.c:61` 的 `carry_object("d/city/obj/cloth")` 判为 A（「抽取器误拼成 adm/npc/d/city/...」），与 04 §3.5 判 B 冲突 | `06_systems.md` §2.6 vs `04_npc_behavior.md` §3.5 | **以 04 为准**：`carry_object` 在 `inherit/char/npc.c:13` 直接 `new(file)`，不做补斜杠，运行期确实按当前对象目录解析；06 那句是抽取器视角的误判，必须改判为 B（本账本 B-04-11） |

---

## 7. 并行批次划分（14 批，写域互不重叠）

> 规则：每批 ≤8 个工作单元；**同一文件的多条缺陷强制同批**；跨批写域零重叠（所以不同子代理可安全并行）。世界 60 个出口目标按「源房间文件簇」归并，簇内文件集合在批次里完整写出，实施时须逐边枚举（附录 A 有全部 60 条）。
> 每个批次交付必须附：改动文件清单 + 玩家可见前后行为 + 一条可跑的验证（原服启动或定向脚本），不接受「只改不验」。

| 批次 | 条目 | 单元数 | 写域（文件） | 验收要点 |
|---|---|---:|---|---|
| **P01** | B-02-01、B-02-02 | 2 | `kungfu/skill/xiyang-jian.c`（`:80`） | `valid_enable` 含 `sword`；激发后 `ci`/`lian` 门槛可通过；重扫 `perform_effects.json` 后 `lian` 不再是 `valid-enable-mismatch` |
| **P02** | B-03-01 ~ B-03-05 | 5 | 新建 `kungfu/condition/{qzhu_poison,wudu_poison,wuduz_poison,zmqidu_poison,ninemoonpoison}.c` | 5 个技能施毒后 `query_condition` 非 0、心跳有发作文案；`condition.err` 无新增 |
| **P03** | B-03-06、B-03-07、B-03-08、B-03-09 | 4 | 新建 `kungfu/condition/x2_sandu.c`；`kungfu/condition/xuanming_poison.c`；`kungfu/skill/qingmang-jian.c` | 冰魄刀/玄天指毒分支生效；玄冥掌 `affect_by` 生效（`do_effect` 存在、`update_condition` 双参）；`qingmang` 死分支按确认的意图处理 |
| **P04** | B-04-01 ~ B-04-06 | 6 | `d/changan/npc/yuanwai.c`、`d/{guiyun,heimuya,mingjiao,songshan,village}/npc/seller.c` | 交任务有播报；5 个 seller 在 `chat_chance>0` 时会说话 |
| **P05** | B-04-07 ~ B-04-10 | 4 | `d/city/npc/guigong.c`、`d/emei/npc/frog.c`、`d/guiyun/npc/haojie.c`、`d/motianya/npc/dingdang.c` | 4 个 NPC 均补 `chat_chance`；台词按概率触发、不刷屏 |
| **P06** | B-06-06、B-06-07、B-06-08 | 3 | `d/city/npc/angelus.c`、`d/city/npc/jihaolan.c`、`d/city/heishi.c`、`cmds/usr/duihuanma.c` | 兑换点真的到账且文案一致；黑市回收命令可用；礼包码第 17 次领取被拒 |
| **P07** | B-06-01 ~ B-06-05、B-06-09、B-06-10 | 7 | `cmds/std/tune.c`；`data/emoted.o`；`cmds/usr/banghui.c`；`adm/daemons/aliasd.c` + 新建 `cmds/std/team/emote.c`；`feature/team.c` + `adm/daemons/combatd.c`；`adm/daemons/quest/supply.c`；`cmds/usr/help.c` + 新建 `help/tit/topics` | `tune` 不再给死入口；`semote -r` 排序正常；帮会战按产品方案有结算或入口移除；`tt` 可用；组队分配按决定落地；`fly`/供给任务接点可用；无参 `help` 列出主题 |
| **P08** | B-05-O01 ~ B-05-O06 | 6 | `d/taishan/fengchan.c`、`d/jueqing/eyutan2.c`、`d/wudu/langwo.c`（2 处）、`d/wudu/huxue1.c`、`d/wudu/huxue2.c` | 各房 `reset()` 后物件实际 clone；修复后 `objects_full.json` 重扫缺失数下降 |
| **P09** | B-05-O07 ~ B-05-O12、B-05-O15、B-05-O16 | 8 | `d/wudu/xiaolu.c`、`d/baiyun/jianlin.c`、`d/jfjwm/jinwumen.c`、`d/lingxiao/houyuan2.c`（2 处）、`d/meizhuang/xiaowu.c`、`d/wanmei/outcave.c`、`d/lingxiao/wave1.c` | 同 P08；漏 `/` 的条目按根路径命中 |
| **P10** | B-05-E01 ~ B-05-E06 | 6 | `d/baiyun/skyroom.c`、`d/city/{damo,quanzhou,shenlong,tianshan,wuguan}.c` | 6 个方向的 `go` 不再落到不存在目标；补建的目标房可进入 |
| **P11** | B-05-E07 ~ B-05-E14 | 8 | `d/city3/tanggate.c`、`d/gaibang/inhole.c`、`d/gaibang/underxs.c`、`d/gaibang/underxx.c`、`d/hainan/obj/liusha.c`（5 边）、`d/hainan/tohaitan.c`、`d/huanggon/qihedian.c`、`d/huanggon/tinglang2.c` | 漏 `/` 的两向互通；流沙房四面至少一条活路，不再困死 |
| **P12** | B-05-E15 ~ B-05-E22 | 8 | `d/huanggon/tinglang3.c`、`d/huashan/doctorroom.c`、`d/kunlun/klshanlu.c`、`d/lingxiao/yuan.c`、`d/migong/migong1.c`、`d/mingjiao/didao2.c`、`d/quanzhou/xijie.c`（2 边）、`d/tangmen/huayuan.c` | 出口不再指向 include 目录；各向可达或明确删除 |
| **P13** | B-05-E23 ~ B-05-E25、B-05-E27、B-05-E28、B-05-EN1、B-04-11 | 7 | `d/tiezhang/hunanroad1.c`、`d/wudang/langmei.c`、`d/xingxiu/btshan.c`、`d/yihua/xiaojin.c`、`d/zhenhun/{enter.c,chuji/chuji.c,gaoji/gaoji.c,zhongji/zhongji.c}`、`cmds/usr/fly.c`、`adm/npc/youxun.c` | 镇魂三层入口连通；`fly mu` 不落空；巡捕有布衣 |
| **P14** | B-05-E26、B-05-O13、B-05-O14 | 3 | `d/xuantian/` 下 `lyj.c`、`pomiao.c`、`room1..room15.c`、`door.c`、`xiaolu.c`、`xiaojin.c`、`lian.c`、`work.c`（约 25 文件；含 door/lyj 的物件引用） | 须弥天 22 个目标 + 2 个物件全部落地；批量改须逐文件核对，禁止正则改到注释 |

批次间写域核对（已逐项确认无交集）：P01 与 P02/P03 分属不同技能/条件文件；P04/P05 的 guiyun 目录下分别是 `npc/seller.c` 与 `npc/haojie.c`；P06 与 P07 仅共享 `cmds/usr/` 目录但文件不同（`duihuanma.c` vs `banghui.c`/`help.c`）；世界 P10–P13 均为单房或单簇文件，P14 独享 `d/xuantian/**`。

**建议并行度**：P01–P07 可 7 路并行；P08–P14 可同时进行（世界改动与系统改动零交集），即最高 14 路。若只开 5 路，按 P06→P01→P03→P14→P13 优先级（经济漏洞与玩家可感知最强者先修）。

---

## 8. 文档矛盾点（只点名，不改正文）

以下段落与已核实事实直接矛盾；本次只插入顶部横幅，正文一行未改。读取旧文档时应以本账本为准。

### 8.1 `docs/NEXT_AGENT_HANDOFF.md`

| 位置 | 原文主张 | 与事实的冲突 |
|---|---|---|
| L29 | 「替换旧驱动……旧 LPC 源码与原驱动只用于继承内容、理解规则、隔离对照，**不作为新版本正式运行时依赖**」 | 与路线 A 正相反：现代 FluffOS 直接运行原 mudlib，原 LPC 就是运行时本体 |
| L34 | 「新内核：`zfxx_next`，**Python 3.11+ asyncio 单进程世界**」 | 当前架构是 FluffOS 内核 + Python 外壳，玩法不由 Python 世界进程承载 |
| L36 | 统一门禁 `verify/gate.sh`，「基线 **2413 passed, 3 skipped**」 | 门禁口径已废；且与 `GAMEPLAY_UPGRADE_MATRIX.md:4` 的 2841 passed 互相矛盾（两份都过期） |
| L39 | `world_full` **4669 房 / 9989 出口 / 94.57%** | 05 号证据实测 **4774 房 / 10771 出口**；同句 `objects_full` 1731 对象 / 2890 引用仍与 `stats` 一致 |
| L51 | 「E6 真正动态求值（`valid_damage`/`hit_ob`/`force_hit_ob`）**仍无法执行**」 | 03 号证据：69 条中 57 条为 A，换驱动后由原 LPC 直接执行，不再需要 Python 求值层 |
| L52 | 「692 条规则……**只有 4 式真正可执行**」 | 02 号证据：692 个 perform/exert 实现全部有真实效果，25 条只是 Python 静态求值器能力上限 |
| L79 | 「对原服死代码/缺陷……**记录，不擅自「修好」而不说明**」 | 与当前规则「B 类默认修复（除非用户要求原样保留）」直接冲突；旧口径会把本账本 109 条缺陷行（官方口径 108）全部搁置 |
| L101 | 启动动作「先补**拍卖 engine** 接线」 | 路线 A 下拍卖/寄售由原 `auctiond.c`/`saled.c` 执行，Python engine 接线不再是最高优先；拍卖原子性只属 C（真机验证） |

### 8.2 `docs/GAMEPLAY_UPGRADE_MATRIX.md`

| 位置 | 原文主张 | 与事实的冲突 |
|---|---|---|
| L4 | 项目基线 `HEAD fa771f1b`，「`verify/gate.sh` 全量 **2841 passed**」 | 过期；且与 L36 的 2413 冲突 |
| L19（§0.1 问题 2） | 「**新内核现在真实做到哪一步**，哪些是「已实现 / 部分 / 未实现」」 | 整份文档的判定前提就是把玩法实现度算在 Python 内核上；路线 A 下玩法由原 mudlib 执行，判定应改为「原服缺陷 + 外壳能力」 |
| L94–L113（总表） | 以「新内核判定」列逐系统给 基本/部分，结论「**0 个系统达到全量升级**」 | 该结论度量的是 Python 重写进度，不是原服玩法完整性；按路线 A 重算后「未实现」多为 A 类结构性消解 |
| L98（S03 战斗行） | 「E6 静态 **94/229 已生效**」「未接 178 条动态钩子」 | 03 号证据：69 条 blocked 中 57 条 A、9 条 B（本节已收）、3 条 C；「178 条未接」是 Python 静态钩子政策的产物，不是游戏缺口 |
| L99（S04 技能行） | 「效果表 **29 条、25 条可执行**」 | 02 号证据：692 条全部有真实效果，29/25 是 Python 侧可执行率 |
| L300 | 「692 条规则已有通用决策层；效果表 29 条、**26 条端到端可执行**」 | 同上；`26` 与 L99 的 `25` 还自相矛盾 |
| L1193 | 「**692 条 perform 规则只有 4 式可执行**，通用执行器未接 engine」 | 最刺眼的过期结论：换驱动后 692 条全部由原 LPC 执行 |
| L252 / L1120（风险 R2） | 「FluffOS `random` 无种子，**新内核必须显式注入 RNG**」「原服不可复现」 | 路线 A 下 RNG 由驱动执行，不需要 Python 注入；「不可复现」只影响自动化对拍，不影响玩家玩法 |

### 8.3 关于「本机没有可复用执行层」这句

这句话**不在这两份文档里**。原文出现在：

- `docs/AUDIT_2026-11-28_THIRD_PARTY.md:155`：「本文『本机没有可复用执行层资产』的结论不变（本机仍只有二进制），但『补执行层』的成本已被实测压到很低」——该文件已自带 2026-11-28 实测补充（官方 Windows 预编译驱动 `v2026.1101.0` 成功启动，0 编译错误）。
- `docs/FEASIBILITY_2026-11-28_LPC_RUNTIME.md:32`：「本机『有能跑的执行层』，但『没有可复用的执行层资产』」。

两者都已被路线 A 的实现推翻（执行层不但存在，且规则上「原服技术上不合理的缺陷默认修复」）。**本次只点名，未修改这两份文件**；若后续要横幅，应另建任务，不要顺手改。

---

## 9. 复核记录（本轮只读核验）

| # | 核验项 | 方法 | 结果 |
|---|---|---|---|
| 1 | 6 个缺失条件程序 | `test -f kungfu/condition/<name>.c` | `qzhu_poison`/`wudu_poison`/`wuduz_poison`/`zmqidu_poison`/`ninemoonpoison`/`x2_sandu` 全部 MISS；`xuanming_poison.c` EXIST（接口错，见 #2） |
| 2 | `xuanming_poison` 接口 | 读全文 | 只 `inherit F_CLEAN_UP`，无 `do_effect`；`update_condition(object me)` 单参 → 与 `feature/condition.c:128` 双实参不符，确认 B-03-08 |
| 3 | `announce_success` | `grep -rn` 全库 | 仅 `d/changan/npc/yuanwai.c:113/114` 两处调用，无定义，确认 B-04-01 |
| 4 | 9 个 NPC 的 `chat_chance` | `grep -n chat_chance` 逐文件 | 9 个文件全部 0 命中，确认 B-04-02 ~ B-04-10 |
| 5 | `xiyang-jian` 冲突 | 读 `:80` 与 `ci.c:39`/`lian.c:38` | `valid_enable` 为 `blade/parry`；两招式均要求 `sword`，确认 B-02-01/02 |
| 6 | `qingmang-jian` 死代码 | `grep -n level2` | 声明 `:162`、使用 `:172`，无赋值，确认 B-03-09 |
| 7 | `youxun` 坏路径 | 读 `:61` | `carry_object("d/city/obj/cloth")` 无前导 `/`，确认 B-04-11 |
| 8 | 4 个缺失内容文件 | `test -e` | `d/dali/bingying.c`、`help/tit/topics`、`cmds/std/team/emote.c`、`d/amu/main.c` 全部 MISS，确认 B-06-09/10、B-05-EN1 |
| 9 | 经济条目 | `grep -n` | `duihuanma.c:14/:21`、`heishi.c:16/:36`、`angelus.c:72-73/:81-82`、`jihaolan.c:67-68/:76-77` 与证据一致 |
| 10 | 社交条目 | `grep -n` | `tune.c:22` 有 `biaoqing`、`channeld.c` 无该频道；`banghui` 的 `attackby` 全库仅 3 处写、无消费方；`aliasd.c:28` 有 `tt*` |
| 11 | 物件缺失计数 | 读 `objects_full.json:stats` | `missing_object_files=15`（不同文件）；`huxue1/huxue2` 共用 `laohu`，故引用 16 处；口径差异已在 §0.1 说明 |

---

## 附录 A：世界悬挂出口 60 目标明细（113 边）

> 来源：`05_world.md` §3.2。`漏/` = 目标漏写前导 `/`、真实文件存在；`无` = 目标 `.c` 完全不存在。

| # | 目标房间 id | 源房间（方向） | 形态 |
|---|---|---|---|
| 1 | `d/baiyun/falling` | `d/baiyun/skyroom.c:16`（down） | 无 |
| 2 | `d/city/road1` | `d/city/damo.c:16`（east） | 无 |
| 3 | `d/city/road10` | `d/city/quanzhou.c:14`（west） | 无 |
| 4 | `d/city/road7` | `d/city/shenlong.c:15`（west） | 无 |
| 5 | `d/city/road2` | `d/city/tianshan.c:16`（east） | 无 |
| 6 | `d/city/wuguan/damen` | `d/city/wuguan.c:48`（north） | 无 |
| 7 | `d/city3/d/tangmen/chapu` | `d/city3/tanggate.c:19`（south） | 漏/（真实 `d/tangmen/chapu`） |
| 8 | `d/gaibang/d/gaibang/jingji/enter` | `d/gaibang/inhole.c:15`（north） | 漏/（真实 `d/gaibang/jingji/enter`） |
| 9 | `d/gaibang/d/city/guangchang` | `d/gaibang/inhole.c:16`（out） | 漏/（真实 `d/city/guangchang`） |
| 10 | `d/gaibang/d/xuedao/hollow` | `d/gaibang/underxs.c:16`（out） | 漏/（真实 `d/xuedao/hollow`） |
| 11 | `d/gaibang/d/xingxiu/silk4` | `d/gaibang/underxx.c:16`（west） | 漏/ |
| 12 | `d/hainan/obj/quicksand4` | `d/hainan/obj/liusha.c:20`（down） | 无 |
| 13 | `d/hainan/obj/desert1` | `d/hainan/obj/liusha.c:16`（west） | 无 |
| 14 | `d/hainan/obj/desert3` | `d/hainan/obj/liusha.c:19`（east） | 无 |
| 15 | `d/hainan/obj/desert7` | `d/hainan/obj/liusha.c:17`（north） | 无 |
| 16 | `d/hainan/obj/desert8` | `d/hainan/obj/liusha.c:18`（south） | 无 |
| 17 | `d/quanzhou/zhulin` | `d/hainan/tohaitan.c:14`（north） | 无 |
| 18 | `d/city2/zhengmen` | `d/huanggon/qihedian.c:12`（south） | 无 |
| 19 | `d/huanggon/taihedai` | `d/huanggon/tinglang2.c:16`（south） | 无 |
| 20 | `include/net/kunning` | `d/huanggon/tinglang3.c:16`（east） | 无（指向 include 目录） |
| 21 | `d/huashan/road1` | `d/huashan/doctorroom.c:14`（east） | 无 |
| 22 | `d/shenfeng/kunlun7` | `d/kunlun/klshanlu.c:14`（southwest） | 无 |
| 23 | `d/lingxiao/bingqiao` | `d/lingxiao/yuan.c:18`（south） | 无 |
| 24 | `d/migong/d/xiangyang/caodi3` | `d/migong/migong1.c:14`（east） | 漏/（真实 `d/xiangyang/caodi3`） |
| 25 | `d/lanzhou/guangchang` | `d/mingjiao/didao2.c:13`（out） | 无 |
| 26 | `d/quanzhou/laozhai` | `d/quanzhou/xijie.c:16`（north） | 无 |
| 27 | `d/quanzhou/zahuopu` | `d/quanzhou/xijie.c:17`（west） | 无 |
| 28 | `d/tangmen/jizhuting` | `d/tangmen/huayuan.c:18`（east） | 无 |
| 29 | `d/tiezhang/d/xiangyang/caodi6` | `d/tiezhang/hunanroad1.c:14`（east） | 漏/（真实 `d/xiangyang/caodi6`） |
| 30 | `d/wudang/lameigt` | `d/wudang/langmei.c:31`（east） | 无 |
| 31 | `d/xingxiu/btshan1` | `d/xingxiu/btshan.c:17`（westup） | 无 |
| 32 | `d/xuantian/d/xuantian/room1` | `lyj.c:15`、`pomiao.c:14`、`room1.c:17` 等 6 处 | 漏/ |
| 33 | `d/xuantian/d/xuantian/room2` | `dadao.c:16`、`dong.c:16`、`room1.c:20` 等 13 处 | 漏/ |
| 34 | `d/xuantian/d/xuantian/room3` | `room1.c:19`、`room15.c:19`、`room2.c:19` 等 6 处 | 漏/ |
| 35 | `d/xuantian/d/xuantian/room4` | `dong.c:17`、`room3.c:18` | 漏/ |
| 36 | `d/xuantian/d/xuantian/room5` | `room4.c:17` | 漏/ |
| 37 | `d/xuantian/d/xuantian/room6` | `dong.c:15`、`room10.c:17`、`room11.c:17` 等 13 处 | 漏/ |
| 38 | `d/xuantian/d/xuantian/room7` | `room10.c:19`、`room11.c:16`、`room12.c:16` 等 12 处 | 漏/ |
| 39 | `d/xuantian/d/xuantian/room8` | `room14.c:19`、`room6.c:17`、`room7.c:18` 等 5 处 | 漏/ |
| 40 | `d/xuantian/d/xuantian/room9` | `room6.c:18` | 漏/ |
| 41 | `d/xuantian/d/xuantian/room11` | `room10.c:16` | 漏/ |
| 42 | `d/xuantian/d/xuantian/room12` | `room15.c:16` | 漏/ |
| 43 | `d/xuantian/d/xuantian/room13` | `room11.c:19` | 漏/ |
| 44 | `d/xuantian/d/xuantian/room14` | `room13.c:19` | 漏/ |
| 45 | `d/xuantian/d/xuantian/room15` | `room14.c:17` | 漏/ |
| 46 | `d/xuantian/d/xuantian/lyj` | `door.c:15`、`xiaolu.c:13` | 漏/ |
| 47 | `d/xuantian/d/xuantian/chi` | `room5.c:18`、`xiaolu.c:11` | 漏/ |
| 48 | `d/xuantian/d/xuantian/shui` | `room12.c:19` | 漏/ |
| 49 | `d/xuantian/d/xuantian/lian` | `xiaolu.c:12` | 漏/ |
| 50 | `d/xuantian/d/xuantian/pomiao` | `room1.c:16`、`xiaojin.c:14` | 漏/ |
| 51 | `d/xuantian/d/xuantian/dadao` | `xiaojin.c:13` | 漏/ |
| 52 | `d/xuantian/d/xuantian/xiaolu` | `lian.c:13` | 漏/ |
| 53 | `d/xuantian/d/city/work1` | `d/xuantian/work.c:18`（west） | 漏/（真实 `d/city/work1`） |
| 54 | `d/yihua/d/xuantian/dadao` | `d/yihua/xiaojin.c:17`（west） | 漏/ |
| 55 | `d/zhenhun/chuji/d/zhenhun/enter` | `d/zhenhun/chuji/chuji.c:10`（east） | 漏/ |
| 56 | `d/zhenhun/d/zhenhun/chuji/chuji` | `d/zhenhun/enter.c:12`（west） | 漏/ |
| 57 | `d/zhenhun/d/zhenhun/zhongji/zhongji` | `d/zhenhun/enter.c:13`（east） | 漏/ |
| 58 | `d/zhenhun/d/zhenhun/gaoji/gaoji` | `d/zhenhun/enter.c:11`（north） | 漏/ |
| 59 | `d/zhenhun/gaoji/d/zhenhun/enter` | `d/zhenhun/gaoji/gaoji.c:10`（south） | 漏/ |
| 60 | `d/zhenhun/zhongji/d/zhenhun/enter` | `d/zhenhun/zhongji/zhongji.c:10`（west） | 漏/ |

合计：24 个「文件完全不存在」+ 36 个「漏写前导 `/`」= 60 个目标 / 113 条出口边 / 54 个源房间（其中 18 个源房间同时是隔离房）。

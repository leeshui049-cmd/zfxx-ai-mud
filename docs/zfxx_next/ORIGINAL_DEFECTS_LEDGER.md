# 原服 bug / 半成品台账（ORIGINAL_DEFECTS_LEDGER）

> **用途**：把「原服源码里本意能工作但写错/写漏的 bug」与「链路本身缺失/悬空/死代码的半成品」逐条摆出来，供用户勾选。
>
> **硬规则（用户已定）**
> 1. **bug 必须由用户勾选「修 / 不修」**，代理不得擅自删 bug、不得擅自“修正”原服行为。
> 2. **half-finished 可完全不做**；由用户勾选「舍弃 / 自研」。
> 3. 本表只登记、不实现；任何修复都等用户勾选后再动。
>
> **勾选方式**：在最后一列 `Lead 复核` 写：bug 写 `修` 或 `不修`；half-finished 写 `舍弃` 或 `自研`；dead-code 写 `舍弃` 或 `恢复`；intentional 写 `保留` 或 `改造`。留空 = 未决。
>
> **证据口径**：所有 `文件:行号` 都已回只读原服 `mudlib` 核对；行号以当前源码为准。发现既有文档路径写错时在行内标注（例如 D-50 的 `adm/daemons/banghui.c` 实际不存在）。
>
> **分类定义**
> - `bug`：原服本意能工作，但写错/写漏，玩家可感知（丢钱丢物、功能不可用、数值错误）。
> - `half-finished`：链路本身缺失、悬空、单向或未完成，玩家走不到完整流程。
> - `dead-code`：代码存在但入口被注释/无调用者，实际不可达。
> - `intentional`：原服有意设计/运营便利，或已核实原服可正常工作；**不要当 bug 修**。
> - `unknown`：证据不足，标原因，不猜。
>
> **统计**：bug **9** 行、half-finished **4** 行、dead-code **2** 行、intentional **2** 行、unknown **1** 行，共 **18** 行。另：`L-xx` 是本台账局部编号，避免与 `DEFECTS.md` 的 D-xx / C-xx 冲突。

---

## 1. bug（必须由用户勾选「修 / 不修」）

| 编号 | 分类 | 一句话现象 | 源码证据（文件:行号） | 影响 | 现状 | 建议动作 | Lead 复核 |
|---|---|---|---|---|---|---|---|
| D-49 | bug | `query_temp` 误拼成 `quety_temp`，owner 判断分支运行期报错 | `adm/daemons/combatd.c:1282-1284`（`obj->quety_temp("owner")`） | `auto_fight` 的 owner 例外分支不可用；原服可能抛运行期错误 | 已登记；内核按 `query_temp` 的显式意图实现、不复刻崩溃 | 登记（不复刻）/ 修拼写；请勾选 |  |
| D-41 | bug | 琅嬛走廊坐标房（`abs(x)>=3` 且 `abs(y)<3`）没有 short/long，`look` 对空 long 抛错、移动前调用导致移动中止 | `d/fuben_langhuan/langhuan7.c:6-48`（该 else 分支无 `set("short"/"long")`）；`cmds/std/look.c:213`（`replace_string(env->long())`）；`feature/move.c:164`（移动前 `look_room`） | 普通玩家进不去走廊；brief 模式可绕过 | 已修（内核兜底：标题/长描述永不为空，走廊给「这里一片混沌。」并允许移动） | 保留兜底；请勾选是否接受该差异 |  |
| D-39 | bug | `xiyang-jian/lian` 要求 `sword` 映射，但 `xiyang-jian` 的 `valid_enable` 只允许 `blade/parry` → 招式永远不可释放 | `kungfu/skill/xiyang-jian/lian.c:8`（`pfm_type` = sword）、`:38`（`query_skill_mapped("sword")` 必须为 xiyang-jian）；`kungfu/skill/xiyang-jian.c:80`（`valid_enable` 仅 blade/parry） | 玩家无法释放「连环剑」；静态表曾误记 executable | 已登记（静态表判 `executable=false`）；原服仍不可释放 | 修（让该招可用）或登记不改；请勾选 |  |
| C-04 | bug | 十三皇陵每日次数 `mun <= cs`（`cs=2`）实际允许 3 次，提示按 2 次；元旦 `ok` 计算后未用于准入；面板显示 `/5`；`qqq` 无实现 | `d/beijing/huangling.c:6`（`int cs = 2`）、`:120`（`<= cs`）、`:51,57,59`（`ok` / `2+ok`）、`:112`（`ok = cs`）；`d/city/wumiao.c:138`（`/5`） | 每日多进 1 次；元旦加成不生效；面板次数与实际不一致 | 已按原服 3 次/日实现并记录，未擅改 | 登记（保留原服）或修（改 `< cs`、面板统一、补/删 `qqq`）；请勾选 |  |
| C-20 | bug | 旧抽取器只扫 NPC 自身文件、不展开 `inherit` 链，铁匠的 `list/buy` 被误记为 false | `d/city/npc/smith.c:3`（`inherit "/inherit/char/smith.c"`）；`inherit/char/smith.c:18-19`（`add_action("do_list","list")` / `("do_buy","buy")`）；`kernel/tools/extract_merchant.py:207`（修复后沿 inherit BFS） | 商人不可买卖，真实购买环节不可达 | 已修（20/20 商人 list/buy，mismatch=0，`--check` 幂等） | 保持；无需用户动作 |  |
| D-50 | bug | 宣战分支判断读宣战方 `short/attackby`，写入目标 `text/attackby`，读写对象错位 | `cmds/usr/banghui.c:140-143`；**注**：`DEFECTS.md` 记 `adm/daemons/banghui.c:143`，该文件不存在，实际命令在 `cmds/usr/banghui.c` | 用宣战方状态污染目标校验，可能错误拒绝/放行 | 已登记；内核按 `attackby` 字段本义写目标帮会、不抄错位 | 登记（按本义）/ 修（统一为 `text`）；请勾选 |  |
| L-01 | bug | 驻地 `zhudi` 字段只读不写：创建帮会只写 `zhudi_room`，导致面板「驻地：」不显示、宣战检查 `query_banghui(text+"/zhudi")` 恒假 | `cmds/usr/banghui.c:70-71,136,289-290`（只读 `zhudi`）；`:674-721`（创建流程，仅 `:708` 写 `zhudi_room`）；全库 grep 无 `zhudi` 写入点 | 城战宣战永远回「对方连驻地都没有」；驻地列表不显示 | 原服即如此；内核按本义实现但同样缺写入 | 修（创建/变更时写 `zhudi` 列表，或改判 `zhudi_room`）；请勾选 |  |
| L-02 | bug | 面板给出 `qqq huangling` 等按钮，但全库没有 `qqq` 命令实现 | `d/city/wumiao.c:135-138`（4 个 `qqq <副本>` 按钮）；全库无 `cmds/usr/qqq.c`，也无其它 `qqq` 实现 | 点击按钮无响应，副本入口不可用 | 未修 | 修（补命令）或删按钮；请勾选 |  |
| D-45/46/47 | bug | 静态表漏抽：shiden 顶层 busy 3、zhuihun 毒 60/毒心跳、shiden 目标 5 次 roll 与命中打断 | `kungfu/skill/enmeiryu/shiden.c:45,59`；`kungfu/skill/zhuihun-biao/lianhuan.c:48`；`kungfu/condition/tmzhuihun_poison.c:17-26` | 内核 busy/毒/打断与运行期不一致（原服源码本身正确，缺陷在抽取） | 已修（字段级 + 运行期复刻，oracle 5 批对照） | 保持（已修）；请复核是否认可“已修” |  |

## 2. half-finished（由用户勾选「舍弃 / 自研」）

| 编号 | 分类 | 一句话现象 | 源码证据（文件:行号） | 影响 | 现状 | 建议动作 | Lead 复核 |
|---|---|---|---|---|---|---|---|
| L-03 | half-finished | 城战只有宣战写入 `attackby`，没有应战/开战/结算/奖励/冷却；`attackby` 全库只有这 3 处引用 | `cmds/usr/banghui.c:128-144`（`attack %s` 分支）；`attackby` 仅 `:140-143` | 城战不可玩；宣战即使成功也无后续 | 未接（内核仅宣战切片） | 自研重做（用户已授权帮会子系统自研）/ 舍弃原服半成品；请勾选 |  |
| L-04 | half-finished | 卧龙堡 room3 的 east/west 出口被注释，room15/16 仍有回 room3 的单向边 → 两房无入边、不可达 | `d/fuben/wolong/room3.c:15-16`（`//"east" : room15`、`//"west" : room16`）；`room15.c:11`（`west -> room3`）；`room16.c:11`（`east -> room3`） | 两个偏房（各 4 名教头）的内容不可达；地图不对称 | 未修 | 舍弃（删房/删回边）或恢复（取消注释）；请勾选 |  |
| L-05 | half-finished | 武塔 NPC 死亡时调用 `swuta1` 与 `environment()->nextlv(3)`，两个符号在武塔/全库无定义 | `d/fuben_wutad/npc/wmxke.c:104`（`swuta1`）、`:106`（`nextlv(3)`）；grep `swuta1` 全库仅此 1 处；`nextlv` 定义只在 `qianchipu2.c:51`、`wanansi.c:17` 等其它副本 | 70 层后的升级/切层逻辑悬空，运行期报错或无效 | 内核只记录、不实现（避免臆造语义） | 舍弃悬空调用 / 自研补语义；请勾选 |  |
| L-06 | half-finished | 师门/宝镜任务链在新内核只接了部分：宝镜 26 件中 10 件默认世界不可达，任务运行时未完整接入；师门运行时未完整验证（原服源码完整） | `adm/etc/quest:4`（注册）、`adm/daemons/questd.c:1688-1694`（状态机）；`kernel/zfxx_kernel/data/quest_mirror.json`（items=16、deferred=10）；`kernel/zfxx_kernel/quests.py:44-49`（mirror 留到下一批） | 新内核玩家无法完整体验两链；原服可玩 | 部分接入（数据/规则层；非原服缺陷，属迁移缺口） | 自研/继续迁移（不主张舍弃）；请勾选 |  |

## 3. dead-code（由用户勾选「舍弃 / 恢复」）

| 编号 | 分类 | 一句话现象 | 源码证据（文件:行号） | 影响 | 现状 | 建议动作 | Lead 复核 |
|---|---|---|---|---|---|---|---|
| L-07 | dead-code | 少林八卦阵入口的 `add_action("do_open","open")` 被 `//` 注释，`do_open` 定义仍在；整簇零入边 | `d/shaolin/zhonglou1.c:39`（注释）、`:42-71`（`do_open` 定义）、`:59`（动态 `set("exits/down", andao3)`） | 八卦阵入口不可用；相关房间不可达 | 未改（内核钉死不可达，不伪造入口） | 舍弃（删死代码）或恢复（取消注释并验证整簇可达）；请勾选 |  |
| L-08 | dead-code | `int num = 2;` 声明后全文件无引用 | `adm/daemons/fuben_huangling.c:9`；`grep -n '\bnum\b'` 仅第 9 行 | 无玩家影响；代码噪音 | 未改 | 舍弃（删声明）；请勾选 |  |

## 4. intentional（已核实为原服有意设计/原服可正常工作，不要当 bug 修）

| 编号 | 分类 | 一句话现象 | 源码证据（文件:行号） | 影响 | 现状 | 建议动作 | Lead 复核 |
|---|---|---|---|---|---|---|---|
| L-09 | intentional | 「扩建令 `lvup` 不可达」的候选**不成立**：扩建令在随身元宝商城可购（500 元宝），`lvup` 原服可达 | `clone/vip/kuojian_ling.c:22-30`（`set("yuanbao", 500)`、无 `no_shop`）；`cmds/usr/myshop.c:3,26,49,52-58`（扫 `/clone/vip/` 自动上架）；`cmds/usr/banghui.c:394-403`（`lvup` 检查扩建令数量） | 原服可购买并升级；新内核 `expansion_tokens` 恒 0（迁移缺口） | 原服正常；内核未迁移物品流 | 保留原服设计；内核补迁移（不是 bug）；请勾选 |  |
| L-10 | intentional | 「任务运行时随机 NPC」是原服有意设计：deliver 用 `random_place` + `new(questnpc)` 动态生成两个 NPC/地点 | `clone/quest/deliver.c:62-68`（随机地点 + 两个 questnpc）、`:94-96`（`place_npc`）；`adm/daemons/npcd.c:102-154`（place 池） | 原服每次任务地点/NPC 不同；内核固定真实 NPC，可复现但不等价 | 内核固定 NPC 近似（已登记 deviation） | 保留差异（intentional）/ 自研动态 NPC；请勾选 |  |

## 5. unknown（证据不足，不猜）

| 编号 | 分类 | 一句话现象 | 源码证据（文件:行号） | 影响 | 现状 | 建议动作 | Lead 复核 |
|---|---|---|---|---|---|---|---|
| U-01 | unknown | 既有文档称 `questd.c:1688` 附近有源码类型错误；本轮逐行核对只看到状态机分支，未能闭合类型错误 | `adm/daemons/questd.c:1688-1694`（`t->query("finish_time") > QUEST_FINISH_PERIOD` 分支）；`QUEST_FINISH_PERIOD` 定义与 `finish_time` 存储类型未在本轮追踪 | 未知 | unknown（不猜、不列入 bug） | 需类型追踪/运行证据后再定；请复核是否保留此候选 |  |

---

## 6. 逐条核实记录（本轮实际回源码，>=10 条）

1. **D-49**：`combatd.c:1282-1284` 第三行确为 `obj->quety_temp("owner")`，与同段 `me->query_temp` 拼写不一致 → 坐实笔误。
2. **D-41**：`langhuan7.c` 的 `if`/`else if` 链覆盖入口、Ω/β/α 圈，但 `|x|>=3 && |y|<3` 无分支设置 short/long；`look.c:213` 直接 `replace_string(env->long())`；`move.c:164` 在移动前调用 `look_room` → 坐实移动中止链。
3. **D-39**：`lian.c:8` `pfm_type` 为 `sword`、`:38` 强制 `query_skill_mapped("sword")=="xiyang-jian"`；`xiyang-jian.c:80` `valid_enable` 只允许 `blade/parry` → 坐实不可释放。
4. **C-04**：`huangling.c:6` `cs=2`、`:120` 用 `<= cs`（0/1/2 共 3 次）；`:57` 提示用 `2+ok`、`:120` 未用 `ok`；`wumiao.c:138` 面板写 `/5` → 坐实 off-by-one + 死变量 + 面板不一致。
5. **C-20**：`d/city/npc/smith.c:3` 继承 `/inherit/char/smith.c`，后者 `:18-19` 注册 `list`/`buy`；旧抽取器只扫自身文件 → 坐实根因；当前已修。
6. **D-50**：`cmds/usr/banghui.c:140` 读 `short/attackby`、`:141/:143` 写 `text/attackby` → 坐实读写错位；并确认 `adm/daemons/banghui.c` 不存在，纠正文档路径。
7. **L-01**：`cmds/usr/banghui.c` 中 `zhudi` 出现 10 次，全部为读（`:70-71,93,136,289-290`）或创建时的局部变量；创建仅 `:708` 写 `zhudi_room`；全库无 `zhudi` 写入 → 坐实字段永远为空。
8. **L-02**：全库 `qqq` 只出现在 `d/city/wumiao.c:135-138` 的 4 个按钮；无 `cmds/usr/qqq.c`，无其它实现 → 坐实死按钮。
9. **L-03**：`cmds/usr/banghui.c:128-144` 只有 `attack %s` 的校验与 `attackby` 追加；全库 `attackby` 仅 `:140-143` 三处，无应战/结算消费者 → 坐实半成品。
10. **L-04**：`room3.c:15-16` 两条出口被 `//` 注释；`room15.c:11` 有 `west -> room3`、`room16.c:11` 有 `east -> room3`，但 room3 无对应边 → 坐实单向/无入边。
11. **L-05**：`wmxke.c:104` 调 `swuta1`、`:106` 调 `environment()->nextlv(3)`；全库 `swuta1` 仅此 1 处、武塔无 `nextlv` 定义 → 坐实悬空。
12. **L-06**：`adm/etc/quest:4` 注册 shen；`questd.c:1688-1694` 状态机；`quest_mirror.json` `items=16`、`deferred=10` → 坐实“原服有链、内核部分接入”。
13. **L-07**：`zhonglou1.c:39` 的 `add_action("do_open","open")` 确实被 `//` 注释；`:42-71` 仍有 `do_open` 完整定义；`:59` 动态设置 `exits/down` → 坐实死代码。
14. **L-08**：`fuben_huangling.c:9` `int num = 2;`；`grep -n '\bnum\b'` 仅此一行 → 坐实未使用。
15. **L-09**：`clone/vip/kuojian_ling.c:22-30` 有 `set("yuanbao", 500)` 且 `no_shop` 被注释；`myshop.c:3` 目录为 `/clone/vip/`、`:52-58` 按 `yuanbao` 定价 → 坐实原服可购，候选“不可达”不成立。
16. **L-10**：`deliver.c:62-68` 明确 `random_place` + `new(CLASS_D("generate")+"/questnpc")`；`:94-96` `place_npc` → 坐实原服有意随机，非 bug。
17. **U-01**：`questd.c:1688-1694` 只有 `QUEST_FINISH` 状态分支与 `finish_time > QUEST_FINISH_PERIOD` 比较；未能在本轮闭合类型错误 → 标 unknown，不猜。
18. **扩建令/驻地补充**：`cmds/usr/banghui.c:394-403` 的 `lvup` 先校验等级/贡献/扩建令数量，再按等级计算 `index`；`present("kuojian ling", me)` 与 `add_amount(-index)` 构成完整消耗链 → 与 L-09 结论一致。

## 7. 用户勾选后怎么落地（供 Lead 使用）

- 勾 `修` 的 bug：先补隔离测试复现原服行为，再按条目给出的源码行号修；修完在 `现状` 写「已修（提交/测试）」。
- 勾 `不修` 的 bug：在 `现状` 写「保留原服行为」并登记到 `DEFECTS.md`，不得静默改掉。
- 勾 `舍弃` 的 half-finished/dead-code：在 `现状` 写「舍弃」并记录删除范围；不得留下半截引用。
- 勾 `自研` 的 half-finished：另开实现任务，不复刻原服字段/命令名；原服证据只作行为参考。
- 本表不改 `docs/DEFECTS.md`；Lead 复核后由 Lead 统一并入 `DEFECTS.md` / `DEFECTS_CLASSIFICATION.md`。

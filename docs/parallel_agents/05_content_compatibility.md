# TANGMEN 旧内容全量查漏与兼容映射证据报告

> 审计日期：2026-11-20（Asia/Shanghai）。范围：旧内容、路径/出口、门禁、NPC/对话/商店、门派、任务/前置、活动/副本、随机/定时和动态加载。只读检查旧源与现有索引；没有启动旧服、登录、读取账号/角色存档或执行角色动作；没有改写旧源、构建 overlay、既有报告或矩阵。
>
> 证据标签：**OBSERVED**=本轮直接命令、当前文件/配置、直接读取源代码；**DERIVED**=本轮从当前源码或矩阵计算；**INFERRED**=仅建议的目标设计；**UNKNOWN**=当前没有运行时/迁移证据。已有静态索引不等于新游戏内容实现。

## 可交付给主代理的结论

- **OBSERVED：** 当前旧树为 FluffOS/LPC 内容库。`TANGMEN/config.hell:2,12-21,33-38` 声明 MudOS 0.9.20 配置、端口 3300、`/adm/single/master` 等入口；`TANGMEN/start-64.bat:5-11` 会轮询 `tangmen.exe` 并以该配置启动。现场查询未发现旧服进程或 3300/TCP 监听；因此本轮没有可验证的游戏运行实例。
- **DERIVED：** 重新执行只读内容扫描，当前清单仍为 8,663 个文本/内容源，51,117 条关系、3,570 个房间标记、7,786 个出口条目、1,892 个 NPC 源、151 个商店标记、116 个任务源、417 个活动源。与既有报告的汇总计数相同；这些是源码关系计数，不是客户端可达或玩法覆盖计数。
- **DERIVED：** 当前完整矩阵中，inherit 8,928 条、include 5,620 条、数据引用 3,435 条（静态 2,697、动态 738）；随机 3,784 条、call_out 957 条、heartbeat 149 条。关系图足以当审计底册，但尚无每项旧内容到可运行新实现的已验证目标映射。
- **OBSERVED：** 当前 `.\build\lpc` 只有 `adm/daemons/aigatewayd.c`、`adm/daemons/aistated.c`、`include/aigateway.h` 三个文件；关键字检索没有命中内容 registry、room/exit resolver、quest/event/shop 等内容实现。`py -3 -B .\build\build_lpc.py --check` 输出 3 个 `same`，退出码 0；这只表示三个 overlay 与其目的文件一致，不表示内容已迁移。
- **结论状态：** 除“静态关系清单”这个窄范围外，地图、门禁、NPC/对话/商店、门派、任务、活动和运行时加载整体均为 **无法确认** 或 **需要补写**；没有任何内容域可归类为“已重写并验证”。当前分工的交付可供统一契约和测试规划集成；全量动态可达、真实服务与存档迁移尚未闭环。

## 1. 本轮当前态与复核命令

### 1.1 文件、配置、进程和服务

**OBSERVED：** `Get-ChildItem .\TANGMEN -Recurse -File -Force | Measure-Object` 返回 `20891` 个物理文件。`TANGMEN/config.hell` 当前文本列出 `port number : 3300`（第 13 行）、相对 mudlib/binary 目录（第 15-19 行）、master/simul efun（第 34-38 行）、清理/重置周期（第 54-63 行）。`TANGMEN/fluffos64/tangmen.exe` 存在，文件长度 5,343,091 字节；`start-64.bat` 指向该 EXE。

**OBSERVED：** `Get-NetTCPConnection -LocalPort 3300 -State Listen` 无输出；`netstat -ano -p tcp | Select-String ':3300\s'` 无输出；CIM 进程按 `fluff|mud|tangmen` 名称及 `.\TANGMEN` executable path 检查，无旧服进程结果。该观察只说明本轮查询时未看到进程/监听，不说明服务永远不可用。

### 1.2 现有重写目标和构建状态

**OBSERVED：** 完整文件清单：`.\build\lpc\adm\daemons\aigatewayd.c`、`.\build\lpc\adm\daemons\aistated.c`、`.\build\lpc\include\aigateway.h`。未发现新实现的内容定义/运行时 resolver 文件。现有设计行见 `.\docs\rewrite_workstreams\project_coverage_gap_index.csv` 的 COV-007、018-022、043-044、052、063-064、075；目标列是契约建议，不是已存在文件。

```text
命令：py -3 -B .\build\build_lpc.py --check
输出：same           adm\daemons\aigatewayd.c
      same           adm\daemons\aistated.c
      same           include\aigateway.h
      summary same=3
退出码：0
```

### 1.3 当前全量静态扫描与索引一致性

**OBSERVED：** 扫描实现为 `<HOME>\.codex\visualizations\2026\11\19\01a1f445-e27d-7832-80ac-b3dbe5532175\content_scan.py`。原脚本输出路径是共享的 `.\docs\rewrite_workstreams`；本轮将输出重定向到独立临时目录 `.\tmp\agent05_content_scan_current`，没有覆盖原报告/矩阵。扫描脚本使用 GB18030 替换解码并过滤 `backup/bad/bak/dump/log/temp/tmp/UU/fluffos64`、二进制和 `data/user|login|home` 数据。当前扫描原样输出：

```text
{"report": ".\\tmp\\agent05_content_scan_current\\content_inventory.md", "csv": ".\\tmp\\agent05_content_scan_current\\content_matrix.csv", "paths": 8663, "rooms": 3570, "entries": 7786, "edge_status": {"static": 7621, "unknown": 27, "dynamic": 138}, "npcs": 1892, "shops": 151, "quests": 116, "activities": 417, "call_out": 957, "heart_beat": 149, "random": 3784, "rows": 51117, "bad_refs": 0, "start_reachable": 1894, "all_reachable": 1907, "manifest": "b59cdb76acb283b4bfab59eb290dcb7b7c8a64f109d84ebe49997ef7904c8a7a", "report_bytes": 17747, "csv_bytes": 9079149}
退出码：0
```

另以 Python 3 `csv`/`pathlib` 对当前 `.\docs\rewrite_workstreams\content_matrix.csv` 的每行 `source_path` 和 1-based `source_line` 重新检查，输入 51,117 行，实际当前文件 8,663 个，缺失源文件 0，越界行号 1，异常/脱敏路径 0，命令退出码 0。唯一越界行是 CSV 第 143 行的 `inventory,file` 记录 `adm/etc/banned_sites:1`：该文件当前存在但长度为 0 字节，因此没有物理第 1 行。扫描器的 `bad_refs=0` 是路径/关系引用检查，不发现这个“空文件仍记 line 1”的行范围问题；它不是 LPC 代码引用缺失。

**DERIVED：** 既有清单 `.\docs\rewrite_workstreams\content_inventory.md:19` 的路径/大小/mtime 指纹为 `9006f56311a679cbcc207efcf67f3900df2b636a1a7a7e7e8e7f3c82f56b4cf0`，本轮同筛选当前指纹为 `b59cdb76acb283b4bfab59eb290dcb7b7c8a64f109d84ebe49997ef7904c8a7a`。该指纹不是内容 hash；它证明文件清单/大小/mtime 快照不同，不单独证明每个文件内容变更。与清单时间相比，至少以下 6 个收录源文件的 mtime 更新在后：`cmds/skill/study.c`、`adm/daemons/afkd.c`、`feature/skill.c`、`cmds/skill/practice.c`、`cmds/skill/learn.c`、`adm/daemons/payd.c`。

新旧矩阵逐行签名比较：行总数仍为 51,117；65 行旧签名移除、65 行新签名加入；涉及 `adm/daemons/afkd.c`、`adm/daemons/event/emei.c`、`adm/daemons/payd.c`、`cmds/skill/learn.c`、`cmds/skill/practice.c`、`cmds/skill/study.c`、`feature/skill.c`。关系/状态分组数量仍为 30 组且各组计数未变。因此汇总数可复现，但旧矩阵的逐行关系不应再作为最新源快照；`adm/daemons/event/emei.c` 的行差异与其旧 mtime 的具体原因 **UNKNOWN**，需对照源行和扫描版本复核。

### 1.4 动态/未解析出口的当轮计数

**OBSERVED：** 当前 `content_matrix.csv` 的出口状态为 static 7,621、dynamic 138、unknown 27；当前 `dynamic_exit_gap_matrix.csv` 有 165 行，分类计数为：`candidate-set=132`、`resolved-static=28`、`candidate-relative-path=4`、`unknown-sensitive-runtime=1`；表达式分类为 random-range 132、local-macro 22、comment-only-dynamic 6、relative-literal 4、account-home-literal 1。后两类中“resolved-static”仍只表示源表达式/宏解析，非运行时加载与到达证明。敏感 home 类只按现有脱敏矩阵计数，不列身份或路径。

## 2. 旧内容与控制路径交叉审计

### 2.1 房间、出口、门禁、特殊转场

- **DERIVED：** 3,570 个房间标记源、7,786 个出口条目（静态 7,621、动态 138、未知 27）。静态 BFS 从 `START_ROOM=/d/city/kedian` 到达 1,894/3,570；从声明入口集合到达 1,907/3,570（`content_inventory.md:99-112`，当前扫描再现同数）。这是只沿可静态解析边的图算法，不能把未达房间视作死内容，也不能把静态可达视作权限可过。
- **DERIVED：** 门/闸/暗门/陷阱/锁控关键词行 334；房间、副本、竞赛转场行 753；副本入口标记行 158（既有 `content_inventory.md:208-212`，逐行关系由当前矩阵 `door-control`、`special-transition`、`fuben-entry` 保留）。门禁状态、钥匙/任务/门派、instance id 和目的对象需结合调用和状态迁移解释，计数不代表可访问。
- **OBSERVED：** `TANGMEN/inherit/room/room.c:189-221` 的 `create_door` 要求指定出口存在，并在目的房间已加载时调用对端 `check_door`；`room.c:231-239` 的通用 `valid_leave` 只在该方向 `doors` 映射存在且 `DOOR_CLOSED` 时拒绝。对象 `valid_leave` 覆盖、房间专属 `valid_leave` 和其它命令入口可改变实际规则；不能把一般出口表当完整权限表。
- **OBSERVED：** `TANGMEN/d/baituo/jingji/enter.c:12-16` 对外列出 `north: OUTROOM`，`enter.c:2-6` 引入 `jjenter.h`；报名限制不在出口 mapping 内，而在 `TANGMEN/include/jjenter.h:25-53`：离开时清除临时报名标记；报名函数另查活动时间、`family/family_name`、age 与 combat_exp 并设置临时状态、开启 heartbeat。这是静态出口与行为授权分离的样例。`include/huodong.h:3-12` 提供时间窗常量。运行时动作/结束条件仍未执行。
- **OBSERVED：** `TANGMEN/d/shaolin/shulin11.c:18-23` 的四方向出口在 create 时各自取 random 目标；`:30-58` 有随机触发/角色条件、改状态、20 秒 `call_out`；`:61-72` 的回调再检查角色仍存活且仍在源房间，随后移动并重写四向出口。目标解析、随机分布、回调取消/重启行为不是静态矩阵能证明。
- **OBSERVED：** `TANGMEN/d/fuben/canglong/room10.c:12-23` 在六个方向按 `random(10)+1` 选择房间并 include `/d/fuben/room_fb.h`；`room_fb.h:14-34` 在 init 注册搜索/机关动作并抽取奖励对象；`TANGMEN/adm/daemons/fubend.c:8-50,59-74` 维护副本配置、heartbeat 与 clone/new 动态房间。实例身份、入队、创建销毁、重启恢复、重复奖励和跨实例隔离均需运行测试。

### 2.2 NPC、话题、商店和数据驱动对象

- **DERIVED：** NPC 源 1,892、topic/dialogue 交互标记 1,927 行、shop 151 个。它们多由角色字段、继承、动作注册、对话关键词推导；`add_action` 行数 1,187 不证明客户端注册/可触发，也不等于 NPC 对话树条数。
- **OBSERVED：** `TANGMEN/feature/dealer.c:123-159` 从 `vendor_goods` 读取商品对象，使用 `call_other`/`find_object` 解析商品、单位、`yuanbao` 或对象 `value`；`:399-411` 创建商品并在 1-3 秒 call_out 后清 busy。内容、价格、库存和延迟交易横跨 NPC、物品、货币与 scheduler，必须同事务/回放测试。当前源代码存在，不是新实现等价证据。
- **DERIVED：** 既有缺口 COV-019 的状态是“需要补写”，且指明商店/话题中 116/151 个源标记尚未动态验收（`project_coverage_gap_index.csv` COV-019）。本轮没有逐个枚举 151 店的商品/价表/购买结果，也没有客户端 NPC 交互测试。

### 2.3 门派/关系、任务、定时和活动

- **DERIVED：** `kungfu/class` 有 29 个一级目录，其中 25 个 `school-class` 与 4 个系统类（generate/hell/misc/ultra）；新旧门派关系、家族/联盟和技能目录共享内容引用。计数见当前矩阵 relation=`school`。这不是 29 个都已验证可拜师/离门或技能一致。
- **OBSERVED：** `TANGMEN/adm/daemons/questd.c:598-613` 写入 `quest/family`、`quest/master_name/id`、name/id/level/place/time/limit 等状态和时限；`:623-680` 的交物分支会判断师门、信件 sender/recipient 与任务状态，并在不同分支返回/销毁物件。单纯接受 NPC 动作、某一条成功交付或存在任务字段不能证明前置、失败、重复完成和奖励幂等。
- **DERIVED：** 任务源 116、quest hook/state 行 631；活动源 417、activity hook/state 行 424；call_out 957、heartbeat 149、random 3,784。活动目录、事件 daemon、状态键和动态路径均在 `content_matrix.csv` 的 quest/activity/timer/random/inherit/data-ref 关系中；扫描不推断执行顺序、持续时间、日历时区、RNG 种子、重启后续跑、回调 exactly-once 或清场结果。
- **UNKNOWN：** NPC/商店/任务/门派/活动运行对象生成、继承顺序、daemon 时序、失败回滚、保存恢复和玩家/AI 两端共用同一规则都没有本轮运行证据。COV-020、021、022、064、075 目前仍标为“无法确认”。

## 3. 旧内容 → 新实现映射（当前证据状态）

> “目标”一列是应由统一重写实现的契约位置；除静态审计矩阵外，本轮没发现相应内容实现文件。不得把设计名当成已经落地的代码。

|旧内容/源位置|目标位置（当前实现状态）|分类|证据与玩法/存档影响|
|---|---|---|---|
|全内容源文件及引用索引：`TANGMEN/**/*`；`content_matrix.csv` 的 inventory/code/reference 关系|当前实现仅为 `docs/rewrite_workstreams/content_matrix.csv`；建议目标为可版本化 LegacyAlias/ContentRegistry|已有等价实现并验证（仅静态关系索引边界）|COV-043；当前扫描 8,663 源/51,117 行，引用检查 `bad_refs=0`；独立行范围检查发现空文件 sentinel 一条。不能替代内容映射、运行可达或迁移。|
|地图节点/静态出口/动态出口：`d/**`、`fuben/**`、`data/hell/**`、`content_matrix.csv#relation=room,exit`|建议 `RoomDefinition + ExitDefinition + ContentID registry + runtime resolver`；`build/lpc` 当前没有实现|无法确认|3,570 房间、7,786 出口；165 动态/未知经源级细分，但未运行。影响当前房间、`startroom`、门派/任务导航、私有房间和玩家路径。|
|门/门禁/竞技场/副本入口：`inherit/room/room.c:189-239`、`include/jjenter.h:25-53`、`d/fuben/**`|建议 `GateRule/TransitionRule`（条件、授权、状态读写、退出效果）及 `InstanceDefinition`|无法确认|门映射存在才检查 closed；竞赛报名限制在 `jjsign`，不是 exits；副本实例依赖动态 clone。玩法会受时间、门派、年龄、经验、钥匙/状态影响。|
|NPC/对话/话题：NPC `1,892` 源、dialogue `1,927` 行|建议 `ActorDefinition + DialogueGraph + InteractionRule`|无法确认|现有 target 无对应文件；NPC 生成、话题实参和权限未测。影响 NPC 行为/剧情和任务可接触性。|
|商店/库存/价格/购买：151 shop 源；`feature/dealer.c:123-159,399-411`|建议 `ShopDefinition + Stock/PriceRule + TradeTransaction`|需要补写|COV-019；vendor_goods 可运行期解析对象、价值可由物件决定，忙状态延迟清除；与物品经济/货币存档相联。|
|门派/家族/联盟/功法：`kungfu/class/**`、`adm/daemons/familyd.c`、`include/jjenter.h`|建议 `RelationshipState + SkillNamespaceMap`|无法确认|COV-021；25 门类树和系统类源已索引，未验证入门/退出/关系/技能映射与旧存档 round-trip。影响 `family/*`、`skills` 等字段。|
|任务/前置/进度/奖励：`adm/daemons/questd.c`、`clone/quest/**`、任务 hook|建议 `QuestDefinition + PrerequisiteEvaluator + QuestState + RewardLedger`|无法确认|COV-020；状态/信件交付和失败分支静态可见；死亡/副本/延迟/重复领取尚未验证。影响 `quest/*`、`shimen/*`、货币/物品和已完成进度。|
|活动/副本/定时器/random/call_out：`adm/daemons/event/**`、`adm/daemons/fubend.c`、matrix timer/activity/random|建议 `SchedulerJob + RNG stream + Instance lifecycle + idempotent cleanup`|无法确认|COV-022；现有 957/149/3,784 是静态出现次数；影响活动报名/赛程、动态出口、临时状态与奖励。不能承诺重启恢复或 exactly-once。|
|继承/include/运行时加载/数据引用：8,928 inherit、5,620 include、3,435 data-ref|建议 `LegacyReferenceGraph + typed resolver/alias + runtime load evidence`|无法确认|COV-044/064；738 动态 data-ref，且 LPC 宏/MRO、clone/new/find/call_other 不能靠文本引用完整解析。影响遗漏插件/房间/NPC/商品/奖励。|
|GB18030 内容搬迁/全字段引用对照|建议 `EncodingExceptionLedger + strict decode/round-trip + quarantine`|无法确认|当前扫描发现 19 个文件含 564 个替换字符；COV-063 仍待逐项处理。错误转码会破坏名字、物品、门派、命令与路径 ID；未执行转换或真实存档读取。|

既有索引 `.\docs\rewrite_workstreams\project_coverage_gap_index.csv` 当前有关行：COV-007、018、019、020、021、022、043、044、052、063、064、075。其状态定义见同目录 `project_coverage_gap_index.md:7-16,33-55`；该文明确“已有等价实现并验证”仅指静态索引/离线测试边界，不是完整内容域迁移。

## 4. 统一内容接口与数据契约建议（INFERRED）

1. **定义与运行实例分离。** `ContentId`（定义稳定 ID）不复用路径字符串；每项保存 `legacy_aliases[]`（原 LPC absolute path、宏/相对写法、源编码、版本/hash、source_ref）。`InstanceId` 独立表示副本/临时对象。保留旧 path→ID 查找层，不直接把改名后的路径写回角色字段。
2. **把出口建模为有条件的状态转换。** `TransitionDefinition` 至少含 `transition_id/source_room/direction/target_resolver/condition_refs/effects/random_spec/gate_state/timeout/result_code`。resolver 输出候选与最终目标分离，并留 `source_ref + resolver_version + world_revision + rng_draw` 证据。对动态/敏感目标保留 unresolved/quarantined，不能静默替换成最近的静态路径。
3. **共享规则服务而不是 AI 专用内容规则。** `resolve_content(actor, world_state, command)`、`evaluate_prerequisites(...)`、`execute_transition(...)` 均由真人与 AI 调同一权威服务；结果区分 `rejected/accepted/running/succeeded/failed/unknown`，只有权威状态后置条件证明才返回 succeeded。记录 condition trace、state revision 和错误码。
4. **对话/商店/任务使用显式状态机。** `DialogueGraph` 列输入话题、角色/关系前置、结果动作；`ShopTrade` 在一次事务里检查价格/库存/货币、发物/扣款和幂等 claim；`QuestDefinition` 显式列 accept/progress/complete/claim 前置、失败/过期、回调与奖励副作用。延迟回调使用可查询 job id，不以 LPC `call_out` 已排队表示完成。
5. **事件与随机可恢复、可审计。** `SchedulerJob` 保存 job id、owner/instance id、due time、callback key、payload schema、cancel state、durability；`RNG` 按系统/实例/事件域隔离，记录 seed/draw 和结果。明确原有 heartbeat/call_out 是角色在线时有效、房间 reset 触发还是跨重启持续；目前均须 UNKNOWN 直到实测。
6. **迁移容错。** 维护内容及保存字段别名，未知 key 原样保留/隔离报告；禁止以“静态图未达”或“无显式继承引用”删除内容。每次内容数据版本和迁移批次有可重放 manifest；对乱码例外逐源显式决定 strict decode、字节保留还是人工校订。

## 5. 兼容与存档影响

**OBSERVED：** 现有存档字段矩阵 `.\docs\rewrite_workstreams\save_field_matrix.csv` 记录 room/world、family、quest、skills 交叉引用；可读字段名包括 `startroom`、`family`、`family/family_name`、`quest`、`quest/type`、`quest/id`、`quest/place`、`quest/limit`、`quest/family`、`quest/finished`、`shimen/today/last`、`skills`、`learned`、`skill_map`、`skill_prepare`、`wprepare` 以及 `buildroom/exits`/`buildroom/private_room`。这些条目来源于静态字段检查，不代表已对角色存档做 restore。

- 新房间/出口 ID 必须映射 `startroom`、构筑房的 exits/private-room 引用和任务地点；若登录时目的房间被改名，可能触发 birth/register/death/default redirect。
- 家族/门派 ID 重命名会破坏 quest issuer、报名资格、师徒关系和技能命名空间；保留原字符串/别名并验证双向关系。
- 清理、自动重置任务字段、重新算任务完成、重发奖励、改随机目标或丢弃无法解析商品都可能不可逆改变角色进度/经济。旧角色数据没有在本轮打开，兼容性结论全为 **UNKNOWN**。
- 旧源采用 GB18030；当前统计 19 个被替换解码文件/564 个替换符。必须逐文件做源字节→UTF-8→目标编码 round-trip，对比符号、字符串字面量、路径宏、ID，并在 staging 只读报告中列出 before/after hashes 和未映射项。

## 6. 验证矩阵与当前执行状态

|层级|必须通过的用例|当前状态/证据|
|---|---|---|
|静态全量清单|冻结 source manifest；重扫全部纳入文件；逐行源路径/行号、inherit/include/data-ref、入口、内容 ID 和目标映射；重复/缺项报告|本轮扫描通过 `bad_refs=0`，独立物理行范围检查发现 `adm/etc/banned_sites` 空文件 sentinel；旧 matrix 行签名有 65 删除/65 新增，应更新基线。|
|地图与门禁规则|所有 3,570 房间及 7,786 边；普通门开/闭/未初始化；房间覆盖 valid_leave；动态 random 候选、相对路径、宏；所有入口 BFS 和条件分支|只有静态图；未运行 LPC/MRO，165 项无 runtime 可达结论。|
|NPC/对话/商店|每类 NPC spawn；话题缺参/未知 topic/权限失败；货源对象缺失；库存耗尽、价格、货币不足；购买重复/断线/延迟 busy callback/发物失败|未动态验证。基于 `dealer.c:123-159,399-411` 设计隔离场景。|
|门派/任务|门派注册/离门/师徒关系；任务每项 accept/progress/fail/expire/complete/claim，前置不足、错信件、错收件人、重复交付、死亡和副本分支|未动态验证；只读源码分支见 `jjenter.h`、`questd.c`。|
|活动/事件/定时/随机|计划时间边界、heartbeat、call_out cancel、实例并发、定时清场、随机 seed 重放、断线/进程重启/保存失败/重复奖励|未动态验证；旧服未运行，本轮禁止把静态定义当运行结果。|
|故障注入|商品对象缺失/加载失败、扣款/发物/保存失败、callback 重复或进程重启、随机房间目标缺失、实例超时清理中断；检查补偿、unknown 结果和可恢复状态|未执行；目标实现和隔离服务均未就绪。|`feature/dealer.c:130-135,399-411`、`room.c:194-209`、`adm/daemons/fubend.c:42-50` 只给出源级用例依据。|
|隔离 FluffOS|拷贝独立 mudlib/config/data，不复用生产用户/存档，换端口和数据目录；synthetic actor 对照旧/新状态变更和输出；保存/恢复/中止/rollback|**未执行**：本机没有观察到端口 3300 服务，未确认独立隔离配置；旧服启动脚本不是隔离夹具。|
|迁移与真人/AI集成|在 disposable staging character/save 上字段 round-trip/未知字段保留/ID 引用图；同一命令由真人客户端与 MCP 执行并核对状态 revision、拒绝/运行中/完成后置|**未执行**：未读真实存档、未登录、未连接客户端/MCP；无新内容实现可运行。|

## 7. 扫描盲区、风险及裁决点

- 正则扫描不执行 LPC preprocessor、inherit MRO 或编译器；多行宏、动态路径拼接、运行期 `new/clone/load/find_object/call_other`、save data、对象 inventory、反向出口、RPC/事件 callback 均可能形成矩阵外关系。
- 旧索引过滤 `backup/bad/bak/dump/log/temp/tmp/UU/fluffos64` 与账号运行时目录；过滤目录和二进制不是删除建议。可执行文件、`.o`、归档、乱码源都未被语义提取；运行服加载的数据也可能与文本源不同。
- 静态 BFS 以若干声明入口为种子并排除动态边、角色/房间门控、NPC 出生和事件瞬移；1,663 个静态未达记录不能据此分类为废弃内容。
- 内容 → 存档关系、MCP 和客户端输出差异需要在完整 rewrite target 中统一；新增 alias 表须保留 source hash 和旧 ID，不能以 AI action allowlist 代替所有 NPC/事件内容授权。
- **主代理裁决：** (1) canonical ID 用稳定 path-derived slug 还是独立 registry key，并如何保留 alias；(2) random room、周期/活动时间、已过期任务和奖励的复现策略；(3) 动态 LPC 内容采用 declarative data、受限脚本 DSL 还是保留解释执行；(4) `data-ref` 无目标/历史对象缺失和敏感 runtime path 的 quarantine/玩家回显；(5) 经玩家确认的内容变更如何标记“用户接受的调整”。本报告没有替用户做这些规则决策。

## 8. 下一步可执行动作

1. 在启动任何内容迁移前，冻结当时 `TANGMEN` source snapshot；在新快照上重跑 scanner/line-range validator，更新或并列保存 current matrix，不覆盖本轮之外 worker 的源文件。核对 7 个行变更源（尤以 `adm/daemons/event/emei.c` 为例）。
2. 用统一 ID/alias schema 为 `content_matrix.csv` 全部 51,117 条关系加入旧内容 canonical target、owner、status 和迁移影响；将 165 条出口逐项映射 runtime fixture，并保持敏感 runtime 行脱敏。
3. 从规则风险先后搭建独立 FluffOS staging（不同 mudlib/config/存档目录/端口），只用 synthetic character/object；先跑闭门与 jjsign，再测 NPC/商店/任务，最后活动/副本/计时器/随机恢复。
4. 用保存字段索引构造 disposable save fixture，验证 `startroom/family/quest/shimen/skills/buildroom` 别名映射和未知字段保留；不得用真实角色作为首轮验收。
5. 把每次运行中的 actor/intent/condition trace、source/target ID、world revision、回调 job ID、RNG draw、结果和实际后置条件写进可重放 evidence；只有覆盖整个内容矩阵与动态/权限/恢复矩阵后，才评审“已重写并验证”。

## 证据命令索引（本轮实际结果）

|命令/输入|实际结果|退出状态|
|---|---|---|
|`Get-ChildItem .\TANGMEN -Recurse -File -Force \| Measure-Object`|Count = 20,891|0|
|当前 `content_matrix.csv` 路径/行范围检查（Python 3 `csv`、`Path.read_bytes().splitlines()`；输入 CSV）|rows=51117; unique_sources=8663; missing_source_files=0; invalid_line_ranges=1; malformed_or_redacted_paths=0|0|
|当前 `dynamic_exit_gap_matrix.csv` 聚合（Python 3 `csv`；输入当前 CSV）|rows=165; candidate-relative-path=4; candidate-set=132; resolved-static=28; unknown-sensitive-runtime=1|0|
|当前扫描器（旧脚本，仅替换输出常量到隔离 tmp；扫描 `.\TANGMEN`）|输出 JSON 见 §1.3；8,663 paths、51,117 rows、bad_refs=0；不写源/旧报告|0|
|`netstat -ano -p tcp \| Select-String ':3300\s'` + CIM process query|无 3300/TCP 行；无旧服路径进程|命令成功、无匹配|
|`py -3 -B .\build\build_lpc.py --check`|三个 overlay 均 `same`，`summary same=3`|0|

## 可交付给主代理的结论

**允许集成：** 本报告的当前源证据、7 类旧内容到目标契约的映射分类、五态状态判断、动态/权限盲区和验证矩阵。**不要据此执行删除/替换或宣布内容迁移完成。** 当前阻塞在“没有可观察的隔离运行服、目标内容模块尚未出现、动态运行可达与存档迁移未测”；静态复核和接口设计可继续并行推进。

# TANGMEN 旧内容可达性与零散功能独立审计

> 审计时间：2026-11-20（+08:00）。对象：.\TANGMEN。本报告是全量重写过程中的独立静态/关系审计，不是整体重写完成声明。  
> 本轮只读游戏源码、内容和既有机器清单；没有启动正式/隔离 FluffOS、没有登录角色、没有读取账号/密码/token/正式存档，也没有修改游戏源码、AI、build、tools 或主 coverage index。

## 1. 结论与状态

### 1.1 当前可证实的结果

- 当前工作树存在 TANGMEN、ai、build、docs；本轮现场未观察到 tangmen/FluffOS 进程，3300、3310、23300、23310 无监听。运行事实只能以本轮命令为准，历史日志不升级为当前运行证据。
- 以 GB18030 读取、排除历史备份/运行时目录后的静态清单为 8,663 个文本文件（.c 8,185、.h 151、无扩展名 283）；既有清单还记录物理目录 20,891 文件。该扫描覆盖内容候选，不证明编译、加载或玩家可达。
- content_matrix.csv 当前 51,117 行：房间 3,570、出口 7,786（静态 7,621、dynamic 138、unknown 27）、NPC 1,892、商店 151、任务源 116、活动/副本/小游戏源 417、话题/对话 1,927、动作钩子 1,237、call_out 957、heartbeat 149、random() 3,784、数据驱动引用 3,435。
- dynamic_exit_gap_matrix.csv 当前 165 条未确定出口，源级细化为 candidate-set 132、resolved-static 28、candidate-relative-path 4、unknown-sensitive-runtime 1；这些标签只说明源码候选/解析，不证明对象已加载、门禁通过、反向出口、清场或客户端可达。
- 静态 BFS 以 /d/city/kedian 为种子到达 1,894/3,570；声明入口集合到达 1,907/3,570。未达节点不能直接视为废弃：副本、动态加载、门派/权限、随机路径和对象入口均可能不在静态 BFS 中。
- 29 个门派/功法 class 根（排除 generate/hell/misc/ultra 后 25 个门派/门类树）均有源文件；但师门 NPC 加载、技能分派、可达房间和存档往返未运行验证。

### 1.2 状态分类（本报告范围）

| 范围 | 状态 | 依据与边界 |
|---|---|---|
| 8,663 文件、51,117 行 source/relation matrix | 已有等价实现并验证 | 当前清单可复跑，源路径/行号和关系字段齐全；仅属静态层 |
| 29 个 alias 与其命令目标 | 已有等价实现并验证 | 29/29 alias 的目标 .c 存在；命令运行与权限路径仍未测 |
| /cmds/app/ 路径 | 需要补写 | 6 组权限路径宏引用，但当前 cmds 树没有 app 目录；是兼容/清单缺口，不能擅自删除或补造命令 |
| dynamic/unknown 出口、动态 NPC/商店/任务/副本、随机与定时 | 无法确认 | 需要隔离运行时 resolver、门禁、对象时序、奖励/清理和重启证据 |
| 空文件 adm/etc/banned_sites 的 source_line=1 约定 | 需要补写 | 当前逐行检查唯一报出的是零字节文件行 1 越界；不是游戏内容缺失，而是 checker 对空文本资产的约定需显式化 |
| 未列出的设计差异 | 用户接受的调整 | 本轮没有任何新增用户接受调整 |

结论：本轮没有把任何关键游戏域升级为“已重写并验证”，也不能以本报告、静态矩阵或单一路径声称整体完成。

## 2. 证据边界与复核输入

### 2.1 关键文件快照

| 文件 | bytes | SHA-256 | mtime |
|---|---:|---|---|
| TANGMEN/include/command.h | 1,750 | 8FEFC6B26D877B12518F45DCD9752A82E6E8E4DC03740D8772DFD01C7A6D6045 | 2016-02-02 16:47:40 |
| TANGMEN/adm/daemons/commandd.c | 1,431 | 32314EB66A35C08181AF0D1778A56CD19E585FF8CA3638D156D9062CAF1FD33F | 2016-02-02 16:49:18 |
| docs/rewrite_workstreams/content_inventory.md | 17,735 | 398310DB009B23C1A1F6FA293F5855809EE65B3D9444420C5F14B6F66CFFDED3 | 2026-11-20 09:59:32 |
| docs/rewrite_workstreams/content_matrix.csv | 9,079,165 | D2CD31F001A37901265D2458A4B52D725A32F4EAC2C40E8955DABAFCF9A31C68 | 2026-11-20 09:59:31 |
| docs/rewrite_workstreams/dynamic_exit_gap_matrix.csv | 254,640 | 3A0D4B454F7A9695E2F41CE27765375740755CBDE0E78D7E251D7944C1DAF6D0 | 2026-11-20 10:15:30 |
| docs/rewrite_workstreams/project_coverage_gap_index.csv | 62,690 | 81B4EEED4C8900F3F12BFED9D3706605B52AB5FC4F209B43C4E96BCF9B634D27 | 2026-11-20 12:51:20 |

### 2.2 既有报告的使用方式

- content_inventory.md 仅作为既有扫描方法、排除范围和数字的输入；本轮重新读取 CSV 并重跑关系/行号检查。
- dynamic_exit_gap_matrix.md/CSV 作为 165 条 dynamic/unknown 出口的逐项输入；本轮重新验证每条 source_line 与 observed_source_line 在当前文件范围内。
- project_coverage_gap_index.md/.csv 作为状态台账快照；不覆盖、不把其历史状态当作运行证明。当前 CSV 仍为 86 条数据行，状态分布为：已重写并验证 0、已有等价实现并验证 8、需要补写 46、无法确认 32、用户接受的调整 0。

## 3. 复核命令与原始结果

以下命令均在 . 只读运行；退出状态均为 0，除非特别说明。

### 3.1 当前运行基线

命令：
Get-Process | Where-Object { $_.ProcessName -match 'fluff|tangmen' }; Get-NetTCPConnection -State Listen | Where-Object { $_.LocalPort -in 3300,3310,23300,23310 }

字面结果：
(no process rows)
(no listener rows)

这只证明本轮查询时没有目标进程/监听；不证明源码不能启动，也不替代隔离服测试。

### 3.2 关系矩阵独立统计

输入：docs/rewrite_workstreams/content_matrix.csv（UTF-8 BOM，GB18030 源路径）。

字面结果摘要：

    rows 51117
    domain {'code': 14548, 'world': 11362, 'inventory': 8663, 'npc': 3819,
            'trigger': 3784, 'reference': 3435, 'transition': 1245,
            'interaction': 1187, 'timer': 1106, 'activity': 841,
            'quest': 747, 'compat': 200, 'economy': 151, 'sect': 29}
    relation {'inherit': 8928, 'file': 8663, 'exit': 7786, 'include': 5620,
              'random': 3784, 'data-ref': 3435, 'topic-dialogue': 1927,
              'room': 3570, 'action': 1237, 'call_out': 957,
              'special-transition': 753, 'quest-hook': 631,
              'activity-hook': 424, 'activity-source': 417,
              'door-control': 334, 'fuben-entry': 158,
              'heart-beat': 149, 'quest-source': 116, 'shop': 151,
              'school': 29, 'entrypoint': 6}
    exit status {'static': 7621, 'unknown': 27, 'dynamic': 138}
    dynamic_data_refs 738 source_files 311

### 3.3 source_ref 与动态出口行号校验

独立检查逐行读取 CSV 指向的源文件，并检查 source_line、observed_source_line 范围。

字面结果：

    content_matrix rows 51117
    source_ref_mismatch 0
    missing_source 0
    out_of_range 1
    out_of_range_detail adm/etc/banned_sites:1 (file bytes=0, lines=0)
    dynamic_rows 165
    dynamic_ref_errors 0
    exit status 0

解释：adm/etc/banned_sites 是当前零字节文本资产，矩阵将其记录为 line 1；这不是缺少源文件，也不是可达性证据。矩阵/validator 应明确“空文件允许逻辑行 1”或改为 0 行，避免报告间歇性不一致。

### 3.4 命令目录与 alias

独立检查：

    ALIASES 29 target_exists 29 missing []
    COMMAND_PATHS 54 unique 8

当前 TANGMEN/cmds 目录：adm, arch, chat, imm, skill, std, usr, wiz。
include/command.h:3-8 的 ADM_PATH/ARC_PATH/WIZ_PATH/APR_PATH/IMM_PATH/PLR_PATH 都包含 /cmds/app/，但当前 TANGMEN/cmds/app 不存在（6 个宏共 6 次逻辑引用）。UNR_PATH/NPC_PATH/PNE_PATH 不包含 app。

adm/daemons/commandd.c:20-51 的 rehash() 通过 get_dir() 枚举命令并读取 alias；:56-74 按 path 顺序查找命令。是否对不存在的 app path 安静跳过、记录错误或丢失历史 app 命令，需在隔离 FluffOS 运行确认。

### 3.5 类别/门派/任务输入

    kungfu/class roots = 29
    school/system roots = 25/4
    adm/etc/quest lines 2-8: supply, explore, search, judge, shen, capture are commented; deliver is enabled
    questd.c:1574-1606 reads CONFIG_DIR "quest", skips '#' and calls QUEST_DIR + name + ".c" startup
    quest source markers = 116

cmds/std/vote/chblk.c 与 unchblk.c 没有 main()，但 cmds/std/vote.c:48-55 按 act_name 构造路径并调用其 vote()；这是动态 helper，不是可删的孤立命令。

## 4. 静态内容/关系台账

| 工作面 | 当前静态证据 | 静态状态 | 运行时未知 |
|---|---:|---|---|
| 世界房间/出口 | 3,570 room、7,786 exit；static 7,621 | 已有等价实现并验证（静态） | 动态出口、门、权限、反向边、目标对象和 BFS 全量可达 |
| 动态出口 | 138 dynamic + 27 unknown = 165 | 无法确认 | RNG、__DIR__/相对路径、临时副本、个人实例、清理 |
| NPC/对话 | NPC 1,892；话题/对话 1,927；add_action 1,187 | 无法确认 | 动态生成、继承/MRO、房间存在、话题分支、客户端显示 |
| 商店/交易 | shop 151；vendor_goods 由对象路径驱动 | 无法确认 | 商品 load、价格/库存、货币结算、失败回滚 |
| 任务 | quest source 116、quest-hook 631；配置只启用 deliver | 无法确认 | 注释类型是否有其他入口，前置、完成、超时、奖励、断线/重启 |
| 门派/功法 | class root 29（25 门派/门类） | 无法确认 | 师门 NPC、技能 namespace、拜师/退门、存档和动态分派 |
| 活动/副本 | activity source 417、fuben-entry 158、special-transition 753 | 无法确认 | 实例创建、组队、冷却、钥匙、清场、奖励和退出 |
| 定时/随机 | call_out 957、heartbeat 149、random 3,784 | 无法确认 | driver tick、顺序、随机种子、重启恢复、重复奖励 |
| 命令/别名 | 327 个 .c 命令源；29 alias；6 权限宏含 app | alias 静态等价；app 路径需补写/核对 | 玩家/AI path、权限、命令结果和动态 helper |
| 动态数据引用 | data-ref 3,435，其中 dynamic 738/311 文件 | 无法确认 | find/load/new/call_other/read/save 目标、配置和运行时对象 |
| 编码 | 排除目录后 19 个 GB18030 替换例外（既有清单记录） | 无法确认 | 每个异常文件的真实字符语义、编译、迁移和 overlay 映射 |
| 存档/客户端 | 本报告只保留静态 source anchors | 无法确认 | save/restore、MCP/客户端动作、内容 ID 与存档引用一致性 |

## 5. 独立发现与风险记录

### R-01 /cmds/app/ 命令路径引用缺少本地目录（P1 兼容核对）

- 证据：TANGMEN/include/command.h:3-8 的六组权限路径均含 "/cmds/app/"；现场 cmds 子目录只有 adm, arch, chat, imm, skill, std, usr, wiz，没有 app。
- 相关控制流：feature/command.c:60-66,150-174 将 path 交给 COMMAND_D；adm/daemons/commandd.c:27-51 通过 get_dir/alias 建立缓存。
- 解释：可能是历史保留槽位，也可能是缺失的 app 命令树。不能仅凭目录缺失删除宏；需要在隔离 driver 中观察 get_dir("/cmds/app/")、权限切换和旧客户端命令回显。
- 状态：需要补写（清单/兼容决策）；运行语义无法确认。

### R-02 任务配置只启动 deliver，其余六类被注释

- 证据：TANGMEN/adm/etc/quest:2-8 中 supply/explore/search/judge/shen/capture 以 # 注释，只有 deliver 为活动行。
- 证据：TANGMEN/adm/daemons/questd.c:1574-1606 跳过注释、检查 .c 存在并调用 startup；静态矩阵仍收录 116 个任务源。
- 解释：注释可能是有意的 live 配置，也可能是旧内容未接入；不能把“源码存在”当作“玩家可达”，也不能把注释直接当作废弃。
- 状态：无法确认；需隔离逐类启用配置、执行 accept/progress/complete/cancel/timeout/restart，再决定“需要补写”还是用户接受调整。

### R-03 自动 NPC 的随机目录加载未取得运行证据

- 证据：TANGMEN/adm/daemons/autonpc.c:8-51 将 51 个区域映射到目录；:74-98 通过 get_dir、random(max)、find_object/load_object 选房间；:104-127 每 20 心跳调用随机放置。
- /binaries 不存在时函数回退到区域目录，说明候选可能来自 d/*；这仍不证明对象成功编译、房间有效或 NPC 清理可重复。
- 状态：无法确认；需要确定性 RNG/拦截 loader 的隔离测试，不读取正式账号数据。

### R-04 商店商品是动态对象路径，缺失商品会被跳过

- 证据：TANGMEN/feature/dealer.c:123-136 与 :482-495 从 vendor_goods 取得对象路径，call_other(gks[i],"???") 后 find_object；缺失商品写日志并 continue。
- 证据：:214-299 买入路径会动态 new(ob_file) 并以 call_out("destruct_it",0,ob) 清理临时对象。
- 影响：151 个商店源存在不等于商品、价格、库存和货币结算可达；缺失商品可能只在运行日志中出现，静态目录扫描无法发现配置值的全部来源。
- 状态：无法确认；需要合成 vendor、一个有效商品、一个缺失商品，核对 list/buy/sell、库存和失败后对象/货币状态。

### R-05 165 条动态/未知出口需逐条隔离验证

- 证据：dynamic_exit_gap_matrix.md:1-64 分类为 candidate-set 132、resolved-static 28、candidate-relative-path 4、unknown-sensitive-runtime 1；content_inventory.md:177-206 列出 random/shulin/wuxing、相对路径和敏感 home 路径样本。
- 关键行为：随机候选、松树林 20 秒重写出口、五行洞临时计数、个人副本和 OUTROOM 可能改变目标/门禁；源级目标存在不等于 load/reverse edge。
- 状态：无法确认；不能删除未达房间，也不能把源级解析升级为可达。

### R-06 静态 BFS 只覆盖约一半房间

- 证据：content_inventory.md:7-11,31 与本轮复读数字：声明入口 1,907/3,570；未达 1,663。静态矩阵将动态 loader、clone、门禁和随机目标保守排除。
- 解释：未达集合是补测输入，不是删除清单。优先按区域/入口稳定 ID 建隔离用例，并覆盖 NPC/副本/门派传送和死亡/复活入口。

### R-07 定时与随机只完成计数，未完成可回放链

- 证据：content_inventory.md:264-270 与矩阵关系：call_out=957、heartbeat=149、random=3,784、inherit=8,928、include=5,620、data-ref=3,435。
- 状态：无法确认；需在隔离 driver 固定时钟/RNG，记录 callback 顺序、对象析构、奖励 ledger、restart 和重复事件。

### R-08 师门映射存在路径形式差异，不能静态判错

- 证据：TANGMEN/adm/daemons/questd.c:30-54 的玄冥条目为 CLASS_D("xuanming") + "/bai"；TANGMEN/kungfu/class/xuanming/bai.c 实际存在。
- 解释：FluffOS 是否接受无 .c 对象名、加载后 query("id") 是否与 quest master 一致，未运行确认；该条应保留而非改成 .c 或删除。
- 状态：无法确认；隔离加载每个 mlist 条目并记录 object path/master id。

### R-09 编码例外需要单独台账

- 既有扫描记录 19 个排除历史目录后的 GB18030 replacement 文件（例：adm/daemons/afkd.c、AFK 文件、d/dali/dalimap、inherit/condition/damo.c）；本轮不覆盖、不转码。
- 状态：无法确认；逐文件保存原 bytes、人工确认字符语义、隔离编译，再决定 overlay/迁移映射。

### R-10 空文件 source_line 约定造成清单校验边界

- TANGMEN/adm/etc/banned_sites 当前 0 bytes；CSV 将其标记为 line 1。独立 checker 对空 splitlines() 报 1 个越界，其余 51,116 行无 missing source、无 source_ref mismatch，动态矩阵 165 行无行号错误。
- 状态：需要补写 checker/报告约定；不应把该条当内容缺失或运行时失败。

### R-11 动态 helper 不应被“缺少 main”扫描误删

- cmds/std/vote/chblk.c、unchblk.c 没有 main()，但 cmds/std/vote.c:48-55 按 act_name 动态构造并调用 vote()。
- 状态：已有等价实现并验证（静态调用关系）；运行时投票权限/频道状态仍未知。全量重写映射必须保留这类非 main 入口。

## 6. 全量映射分类规则

对 51,117 行关系和后续新增内容，采用以下规则，不把静态存在误报为完成：

1. 已重写并验证：必须有新实现、隔离或真实运行后置条件、回归和兼容记录；本审计没有条目达到。
2. 已有等价实现并验证：仅在静态/离线边界明确且不声称运行时闭环时使用（本轮为 matrix 结构、alias 静态目标、vote helper 调用关系）。
3. 需要补写：已有确定缺口或 checker/映射无法表达的状态（/cmds/app/、空文件行约定等）。
4. 无法确认：存在源码/候选/关系，但动态 loader、门禁、客户端、奖励、保存或重启未被证实。
5. 用户接受的调整：只有用户明确接受的规则差异才能使用；本轮为 0。

## 7. 下一轮最小化动态验证矩阵

所有测试使用 disposable FluffOS/临时角色/临时房间和可回滚配置；不使用真实角色珍贵资源，不连接正式服务。

| case | 输入与隔离 | 必须记录 | 通过标准 |
|---|---|---|---|
| CMD-APP | 以普通、immortal、wizard 三种临时权限设置 command path；显式调用 rehash("/cmds/app/") | raw output、path cache、错误/跳过语义 | app 缺失时不崩溃；若历史 app 命令存在则逐项映射，否则登记为接受/补写决策 |
| ALIAS-ALL | 29 alias 逐个命令调用 | alias→target、参数、权限和失败回显 | 29/29 解析且与原命令语义一致 |
| EXIT-165 | 165 条逐项 fixture，优先 JJENTER、RANDOM-RANGE、RELATIVE-PATH、LUNJIAN、STATIC-COMMENT、SANDBOX-HOME | input、source_ref、候选/实际 target、前后房间 ID、guard、event revision、cleanup | 每条取得 I 级结论；敏感 home 只使用 stub，不读取身份 |
| QUEST-7 | 逐个启用 supply/explore/search/shen/capture/judge/deliver | startup、accept、progress、complete/cancel/timeout、reward、存档和重启 | 每种类型有明确可达/禁用理由；judge 未闭环不得补假奖励 |
| NPC-RANDOM | 固定 RNG 或 stub get_dir/find/load，测试 autonpc 的区域目录 | chosen file、load result、room、spawn/cleanup | 失败候选可见、不会静默丢 NPC；心跳重复不重复奖励 |
| SHOP-LEDGER | 合成 vendor_goods：valid、missing、stacked goods | list/buy/sell、货币、库存、临时对象清理、日志 | 缺失商品可诊断；成功/失败均无货币/对象泄漏 |
| SECT-MASTER | 加载全部 mlist，重点 xuanming /bai | path、file_size、master id/name、quest start/cancel | 每个映射有加载/失败结论，保持旧 ID |
| TIMER-RNG | 固定 clock/RNG，覆盖 call_out/heartbeat/restart | callback order、seed/state、duplicate/cleanup | 延迟事件可回放，重启不重复发奖 |
| ENCODING-19 | 每个异常文件原 bytes→GB18030 decode→隔离 compile | hash、替换位置、编译、overlay 映射 | 每个例外有 owner/决定；不覆盖原 GB18030 |
| SAVE-CONTENT | 临时内容 ID/任务/NPC/关系写入 staging save | field graph、unknown field、restore、rollback | 新旧内容 ID、任务/关系和未知字段可 round-trip；原档不覆盖 |

## 8. 尚未覆盖与交付边界

- 本轮没有 FluffOS 编译/启动、玩家出生、地图移动、NPC 对话、商店交易、任务完成、随机/定时、死亡/奖励、save/restore、断线、客户端或 MCP 实时验证。
- 既有静态矩阵不包含完整 LPC 预处理器/MRO、运行时 clone/load/call_other 目标、随机种子、driver tick、门禁权限、事件保序或持久奖励账本。
- 不应把历史日志、旧隔离服、单个任务路径、矩阵行数、静态 target existence 或本报告的分类升级为“全面重写完成”。
- 正式切换、不可逆角色操作、真实支付和生产部署仍需单独授权；本任务未执行。

## 9. 交付文件与复读

本报告唯一业务交付路径：

.\docs\parallel_agents\25_content_reachability_independent_audit.md

本报告生成时读取的既有输入：

- .\docs\rewrite_workstreams\content_inventory.md
- .\docs\rewrite_workstreams\content_matrix.csv
- .\docs\rewrite_workstreams\dynamic_exit_gap_matrix.md
- .\docs\rewrite_workstreams\dynamic_exit_gap_matrix.csv
- .\docs\rewrite_workstreams\project_coverage_gap_index.md/.csv

生成后应复读文件并验证标题、状态分类、R-01…R-11、动态矩阵数字和“不宣称整体完成”标志均存在。

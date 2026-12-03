# TANGMEN 任务/NPC/动态内容审计

- **采集时间：** 2026-11-20（Asia/Shanghai）
- **对象：** `.\TANGMEN` 的 LPC/GB18030 源、任务配置、AI/MCP 投影、`.\build\lpc` overlay。
- **交付性质：** 只读静态审计 + 本机运行状态门禁；本报告不启动 FluffOS、不创建角色、不读写角色存档、不改源码/配置/旧报告。
- **证据标签：** `OBSERVED`=本轮文件/进程/命令直接观察；`DERIVED`=由观察到的源码关系推导；`INFERRED`=迁移建议或设计选择；`UNKNOWN`=当前没有足够运行证据。

## 1. 结论摘要

1. **`OBSERVED` 当前配置驱动的世界任务工厂只有 `deliver`。** `.\TANGMEN\adm\etc\quest:2-7` 的 `supply/explore/search/judge/shen/capture` 都是注释，只有第 8 行 `deliver` 未注释。`.\TANGMEN\adm\daemons\questd.c:1574-1605` 逐行读取该文件，去掉 `#`/空白后拼接 `QUEST_DIR + name + ".c"` 并 `call_other(name, "startup")`；因此源码存在不等于当前启动可达。
2. **`OBSERVED` 师门任务是另一条由门派掌门 NPC 触发的动态入口。** `cmds/usr/quest.c` → `feature/quester.c` → `QUEST_D->ask_quest()`，当前静态可见 23 个掌门映射；其中 22 个类文件继承 `F_QUESTER`，日月神教映射到 `.\TANGMEN\d\heimuya\npc\zhang1.c`，该文件只见 `inherit NPC`，没有 `F_QUESTER`。
3. **`OBSERVED` 源码覆盖面很大，但没有运行时可达/闭环证明。** 既有基线 `content_inventory.md` 记录全树 8,663 个文本源、任务标记源 116、NPC 源 1,892、话题/对话标记 1,927 行；这些数字是静态清单，不是实例、心跳、门禁、奖励或客户端可达数量。
4. **`OBSERVED` 本轮没有运行实例。** 进程查询没有 `tangmen/fluffos/mud` 进程，3300/3310/23300/23310 没有监听；`start-64.bat` 和 `fluffos64/tangmen.exe` 只证明启动材料存在。`tmp/isolated_lab_20261119` 虽存在且有历史数据文件，本轮没有使用它、没有登录角色或执行游戏命令。
5. **`DERIVED` 动态内容存在状态表达断层。** 师门任务状态主要在玩家 `quest/*`/`shimen/*`，世界任务主要在内存中的 `/clone/quest/*`、临时 `quest_ob`、绑定 NPC/物品与延迟 `call_out`；`aistated.c:736-753` 只投影玩家 `quest/*`，所以 `present=0` 不能证明没有 `deliver/explore/supply/...` 世界任务。
6. **`DERIVED` 迁移不能把旧对象名、中文名、动态对象地址当成稳定 ID。** 必须同时保留旧字段/命令/话题键和新增 `quest_definition_id`、`quest_instance_id`、`content_version`、绑定 NPC/物品 ID、奖励结算状态；默认配置应保持只有 `deliver`，其他类型逐项隔离启用。

## 2. 范围、样本与“全量”依据

### 2.1 全树静态基线

`OBSERVED` 参考 `.\docs\rewrite_workstreams\content_inventory.md:1-7,214-224,264-270` 与 `content_matrix.csv`：

| 静态指标 | 当前基线 | 解释 |
|---|---:|---|
| 递归文本清单 | 8,663 | 清单/索引口径，非运行对象数 |
| `.c` / `.h` / 无扩展名 | 8,185 / 151 / 283 | 只表示源文件分类 |
| NPC 源 | 1,892 | 继承/关键词索引，不证明已加载 |
| 任务标记源 | 116；标记行 631 | 包含 daemon、clone、命令、继承和引用 |
| 话题/对话标记行 | 1,927 | `inquiry`/聊天等静态标记 |
| `call_out` / heartbeat / random | 957 / 149 / 3,784 | 未区分玩法用途，也不证明执行 |
| `content_matrix.csv` 关系 | 51,117；出口 7,786 | 静态关系；dynamic/unknown 出口另列 165 |

`OBSERVED` 样本覆盖：

- 任务核心：`.\TANGMEN\adm\daemons\questd.c`、`.\TANGMEN\inherit\misc\quest.c`、`.\TANGMEN\feature\quester.c`、`.\TANGMEN\cmds\usr\quest.c`。
- 配置/工厂：`.\TANGMEN\adm\etc\quest`、`.\TANGMEN\adm\daemons\quest\*.c`（7 个工厂源）。
- 世界任务对象：`.\TANGMEN\clone\quest\{avoid,capture,deliver,explore,judge,search,shen,supply}.c`。
- 动态 NPC：`.\TANGMEN\kungfu\class\generate\{killed,cs,receiver,questnpc,capturenpc1,capturenpc2,capturenpc3,shennpc}.c`。
- 人/NPC 交互：`.\TANGMEN\inherit\char\knower.c`、`cmds/std/{ask,give,look}.c`。
- AI/MCP：`.\TANGMEN\adm\daemons\aistated.c`、`.\ai\action_contract.py`、`.\ai\knowledge/{README.md,rules.json}`。
- 门派入口：`.\TANGMEN\kungfu\class\*` 及 `.\TANGMEN\d\heimuya\npc\zhang1.c`。

旧 LPC 文件按严格 GB18030 读取；未执行 LPC 预处理、MRO、FluffOS 编译或对象加载。`.\build\lpc` 当前只有 `adm/daemons/aigatewayd.c`、`adm/daemons/aistated.c`、`include/aigateway.h` 三个 UTF-8 overlay 文件，**没有任务/NPC 内容模块**。

### 2.2 关键源指纹

`OBSERVED` 本轮记录的 SHA-256（只读，不修改这些文件）：

| 文件 | SHA-256 |
|---|---|
| `.\TANGMEN\adm\daemons\questd.c` | `AE80016BC8D99418C5D175CCC99449FDE6ECB8BA5FC6CF168C6D5C9B2BBA8969` |
| `.\TANGMEN\adm\etc\quest` | `5F58D888A0CA796928419A8A215B642FA96A60A3EC6D240300695E346169D0F6` |
| `.\TANGMEN\clone\quest\deliver.c` | `12F6D5CB44DB1790D3D7AFF9084239E5E425BA4AF5E18C6940CB41A0D47C21F1` |
| `.\TANGMEN\feature\quester.c` | `88DC7C6710D4990C8C22E1B15A8CE8743B3700AF51C982F1CA9553C36FD28D58` |

## 3. 本机运行状态与验证边界

### 3.1 当前运行态

| 检查 | literal 结果 | 证据级别 |
|---|---|---|
| `Get-Process | Where-Object { $_.ProcessName -match 'fluff\|driver\|mud\|tangmen\|lpc' }` | 无输出 | `OBSERVED` |
| `Get-NetTCPConnection -State Listen | Where-Object { $_.LocalPort -in 3300,23,5555,8000,9000 }` | 无输出 | `OBSERVED` |
| `.\TANGMEN\start-64.bat` | 相对路径启动 `fluffos64\tangmen.exe config.hell`；先检查 `tangmen.exe`，循环约 9 秒 | `OBSERVED` |
| `.\TANGMEN\config.hell:13` | `port number : 3300` | `OBSERVED` |
| `.\TANGMEN\fluffos64\tangmen.exe` | 存在，5,343,091 bytes | `OBSERVED` |
| `.\tmp\isolated_lab_20261119` | 目录存在，`data` 当前 29 个文件；23300/23310 无监听 | `OBSERVED` |

`.\TANGMEN\log\debug.log` 和 `aigateway.log` 有历史初始化/拒绝连接时间戳，但没有当前进程或 listener 证据；不能把历史日志升级为本轮运行验证。`UNKNOWN`：驱动是否能在当前环境成功编译/预加载、动态工厂是否心跳、随机地点是否有 NPC、旧角色是否能恢复。

### 3.2 不执行的运行操作

`OBSERVED` 本轮没有启动 `start-64.bat`/`tangmen.exe`，没有使用 `tmp/isolated_lab_20261119` 的角色数据，没有创建临时角色，没有执行 `quest`、`ask`、`give`、`kill`、`accept quest`，没有观察奖励、save/restore 或客户端/MCP action event。以下验证均保留为 `UNKNOWN`，而不是以源码存在代替运行结果。

## 4. 任务注册、启用范围与生命周期

### 4.1 QUEST_D 注册链

1. `OBSERVED` `.\TANGMEN\adm\etc\preload:24` 预加载 `/adm/daemons/questd`；`questd.c:56-62` 在 create 中设置 heartbeat 900，并 1 秒后调用 `collect_all_quest_information()`。
2. `OBSERVED` `questd.c:1547-1565` 扫描已存在的 `is_quest()` clone，向 `information` mapping 注册话题；`inherit/misc/quest.c:58-67` 的 `setup()` 把新任务对象登记到 `QUEST_D`。
3. `OBSERVED` `questd.c:1574-1605` 读取配置并调用每个工厂的 `startup()`；工厂自己的 `create()` 还要求 `find_object(QUEST_D)`。
4. `DERIVED` `information` mapping、任务对象、临时绑定和 call_out 都在内存中；未观察到跨进程恢复证明。

### 4.2 工厂矩阵

| 类型 | 配置状态 | 工厂 → 任务对象 | 源级行为 | 运行可达 |
|---|---|---|---|---|
| `deliver` | **启用** | `adm/daemons/quest/deliver.c` → `/clone/quest/deliver` | `children` 上限 20；货物池 9 种；数量 5–10；心跳表达式 `50+random(20)`；任务存活 1800 秒（`adm/.../deliver.c:32-65`; `clone/.../deliver.c:34-121`） | `UNKNOWN`（当前无 server） |
| `supply` | 注释 | `adm/daemons/quest/supply.c` → `/clone/quest/supply` | 固定接收 NPC 表；物品数量 3–8；每件付款；存活 900 秒；心跳 `110+random(20)`（`adm/.../supply.c:80-137`; `clone/.../supply.c:30-79`） | `UNKNOWN`；当前配置不可启动 |
| `explore` | 注释 | `adm/daemons/quest/explore.c` → `/clone/quest/explore` | 18 个接收地点映射；随机房间/隐藏物品；`search` 触发 10% 战斗干扰；存活 1800 秒；心跳每次尝试 3 个（`adm/.../explore.c:30-49,72-121,124-147`; `clone/.../explore.c:31-117,175-217`） | `UNKNOWN`；当前配置不可启动 |
| `search` | 注释 | `adm/daemons/quest/search.c` → `/clone/quest/search` | 随机物品、两个 NPC、存活 1800 秒；`special_skill/trick` 可改变取物分支；心跳每次尝试 3 个（`adm/.../search.c:42-83`; `clone/.../search.c:32-123,145-185`） | `UNKNOWN`；当前配置不可启动 |
| `judge` | 注释 | `adm/daemons/quest/judge.c` → `/clone/quest/judge` | 两个同地点 NPC、对话/随机文本、存活 900 秒；未发现完整的交付/击杀奖励入口（`adm/.../judge.c:14-52`; `clone/.../judge.c:29-89,111-243`） | `UNKNOWN`；闭环 `UNKNOWN` |
| `shen` | 注释 | `adm/daemons/quest/shen.c` → `/clone/quest/shen` | 随机正/邪目标；存活 1800 秒；NPC 死亡时 `shennpc.c` 调 `QUEST_D->delay_bonus()`（`adm/.../shen.c:14-52`; `clone/.../shen.c:26-81`; `shennpc.c:98-129`） | `UNKNOWN`；当前配置不可启动 |
| `capture` | 注释 | `adm/daemons/quest/capture.c` → `/clone/quest/capture` | 三段目标、最多 20 个对象，工厂每次 heartbeat 尝试 10 个；NPC1→NPC2→NPC3；存活 3000 秒（`adm/.../capture.c:18-59`; `clone/.../capture.c:45-119`） | `UNKNOWN`；当前配置不可启动 |
| `avoid` | 无工厂项 | `/clone/quest/avoid` | 继承 `QUEST_OB` 并可 `setup()`，但当前配置/7 个工厂中没有创建它的入口（`clone/quest/avoid.c:4-15,28-67`） | `UNKNOWN` |

**启用判断只到“配置/调用链可达”。** 即使把某一行从注释改为启用，也还需要验证 `QUEST_D` preload、房间/NPC 映射、动态对象加载和奖励闭环；本轮没有写入配置。

### 4.3 继承状态机与静态风险

`OBSERVED` `.\TANGMEN\inherit\misc\quest.c:58-67,73-100,102-120` 定义 `created → ready → finish/error` 的内存状态；`cancel_quest()` 写 `finish_time`、清理 `QUEST_D` 信息并销毁对象，`change_status(QUEST_FINISH)` 直接析构。

`DERIVED`/`UNKNOWN` 风险：

- `questd.c:1610-1620` heartbeat 每次重新调用 `start_all_quest()`；`questd.c:1649-1653` 在 `QUEST_FINISH` 分支使用 `t->query("finish_time")`，但 `t` 在 `:1615,1626` 是整数时间戳。该类型冲突是静态运行/编译风险，未在 FluffOS 中验证。
- `questd.c:64` 定义 `ONE_DAY = 86400 / 365`，约 236 秒；限时计算使用它（`:688-695,1239-1245,607-614`），不能在迁移中直接解释成自然日。
- `.\ai\knowledge\README.md:71` 写“`adm/etc/quest/` 为空”，但实际存在的是无扩展名文件 `.\TANGMEN\adm\etc\quest` 且第 8 行启用 `deliver`。该知识库基线已过时/路径种类冲突；`rules.json` 的 `quest.shimen`/`quest.deliver` 条目只能当静态提示。

## 5. 师门任务：入口、权限、状态真源与后置条件

### 5.1 真人入口与前置门禁

`OBSERVED` `.\TANGMEN\cmds\usr\quest.c:25-55` 解析 `quest <NPC>`/`quest cancel`，校验 NPC 在当前房间、活着、双方不忙/不战斗，然后调用 `ob->ask_quest(me)` 或 `ob->cancel_quest(me)`。`.\TANGMEN\feature\quester.c:3-27` 将 `is_quester/ask_quest/accept_ask/accept_object/cancel_quest` 全部转发 `QUEST_D`。

`OBSERVED` `.\TANGMEN\adm\daemons\questd.c:373-512` 的门禁顺序：

| 顺序 | 条件 | 结果 |
|---:|---|---|
| 1 | 掌门 `family/family_name` 与角色相同（`:387-392`） | 不同门派拒绝 |
| 2 | 已有 `quest` mapping（`:394-415`） | 按 `kill/letter` 提示，不能重复接 |
| 3 | `eff_qi` 和 `qi` 都至少为 `max_qi/2`（`:417-421`） | 气血不足拒绝 |
| 4 | 存在 `quest/assist` 临时协助对象（`:426-430`） | 协助中拒绝 |
| 5 | `combat_exp < 30000`（`:432-453`） | 直接生成送信 NPC `receiver.c`、letter，并给角色 |
| 6 | `30000 <= combat_exp < 50000`（`:455-458`） | 明确拒绝 |
| 7 | `combat_exp >= 50000`（`:461-490`） | 还需 `out_family`、`score>=2000`、`weiwang>=20`，且正邪不能与掌门冲突 |
| 8 | `shimen/today < 3500`；跨周由 `same_week` 清零（`:492-504`） | 达到 3500 拒绝 |
| 9 | `quest/next_level` 越界归零，合法范围 0–3（`:506-512`） | 选择 `cs.c` 或 `killed.c` |

`DERIVED` 身份权限不是“有 NPC 文件即可”：还依赖角色 `family/*`、`out_family`、资源状态、周计数、正邪函数和当前房间；这些没有隔离角色证据。

### 5.2 门派掌门映射

`OBSERVED` `questd.c:30-54` 共 23 项，所有目标文件在当前磁盘存在。22 个 `kungfu/class/*` 目标静态包含 `F_QUESTER`；日月神教目标存在但不含该继承。

| family key | master source | `F_QUESTER` |
|---|---|---|
| 丐帮 | `.\TANGMEN\kungfu\class\gaibang\hong.c` | 是 |
| 全真教 | `.\TANGMEN\kungfu\class\quanzhen\ma.c` | 是 |
| 峨嵋派 | `.\TANGMEN\kungfu\class\emei\miejue.c` | 是 |
| 古墓派 | `.\TANGMEN\kungfu\class\gumu\longnv.c` | 是 |
| 华山派 | `.\TANGMEN\kungfu\class\huashan\yue-buqun.c` | 是 |
| 灵鹫宫 | `.\TANGMEN\kungfu\class\lingjiu\xuzhu.c` | 是 |
| 少林派 | `.\TANGMEN\kungfu\class\shaolin\xuan-ci.c` | 是 |
| 神龙教 | `.\TANGMEN\kungfu\class\shenlong\hong.c` | 是 |
| 桃花岛 | `.\TANGMEN\kungfu\class\taohua\huang.c` | 是 |
| 武当派 | `.\TANGMEN\kungfu\class\wudang\zhang.c` | 是 |
| 逍遥派 | `.\TANGMEN\kungfu\class\xiaoyao\suxingh.c` | 是 |
| 星宿派 | `.\TANGMEN\kungfu\class\xingxiu\ding.c` | 是 |
| 血刀门 | `.\TANGMEN\kungfu\class\xuedao\laozu.c` | 是 |
| 雪山寺 | `.\TANGMEN\kungfu\class\xueshan\jiumozhi.c` | 是 |
| 云龙门 | `.\TANGMEN\kungfu\class\yunlong\chen.c` | 是 |
| 段氏皇族 | `.\TANGMEN\kungfu\class\duan\duanzc.c` | 是 |
| 慕容世家 | `.\TANGMEN\kungfu\class\murong\murongbo.c` | 是 |
| 欧阳世家 | `.\TANGMEN\kungfu\class\ouyang\ouyangfeng.c` | 是 |
| 关外胡家 | `.\TANGMEN\kungfu\class\hu\hufei.c` | 是 |
| 华山剑宗 | `.\TANGMEN\kungfu\class\huashan\feng-buping.c` | 是 |
| 明教 | `.\TANGMEN\kungfu\class\mingjiao\zhangwuji.c` | 是 |
| 玄冥谷 | `.\TANGMEN\kungfu\class\xuanming\bai.c`（映射字面量为 `/bai`，无 `.c`） | 是；路径解析 `UNKNOWN` |
| 日月神教 | `.\TANGMEN\d\heimuya\npc\zhang1.c` | **否（只见 `inherit NPC`）** |

`DERIVED` 日月神教存在“`mlist` 可作为 master load 目标，但 `quest` 命令入口依赖 `F_QUESTER`”的不一致；需要隔离验证或明确迁移修复。`UNKNOWN` 所有掌门是否已被实际加载、位于可达房间、别名是否与 `present()`/菜单一致。

### 5.3 状态字段与生成

`OBSERVED` `questd.c:558-614`（击杀）及 `:434-453`（送信）/`prepare_quest():1200-1247` 写入或使用：

| 字段 | 作用 | 持久/临时口径 |
|---|---|---|
| `quest/family` | 任务所属门派 | `set()` 角色 dbase；是否成功序列化未运行验证 |
| `quest/master_name`, `quest/master_id` | 交付/取消目标 | 角色 `set()` |
| `quest/name`, `quest/id`, `quest/full_id` | 动态目标显示名、主 ID、别名数组 | 角色 `set()`；动态 NPC 对象另有内存身份 |
| `quest/level` | 0–3 任务等级 | 角色 `set()` |
| `quest/place` | 目标区域 | 角色 `set()` |
| `quest/time`, `quest/limit` | 起始/截止 | 角色 `set()` |
| `quest/type` | `letter` 或 `kill` | 角色 `set()` |
| `quest/info` | 送信任务 letter 对象 ID | `set()`；对象本身内存态 |
| `quest/finished` | 击杀后远程续接标记 | 动态结束时写入角色 |
| `shimen/last`, `shimen/today` | 周期与累计次数 | 角色 dbase |
| `quest_count`, `quest_circle` | 连续次数/千次圈数 | 角色 dbase |
| `quest/next_level`, `quest/help_count`, `quest/escape_times` | 递进、帮手、逃跑 | `set_temp`；跨重启语义 `UNKNOWN` |

`DERIVED` 动态对象绑定的实际真源还包括：`killed.c/cs.c` 的 `quester` 临时字段、任务对象 `query_entire_dbase()`、`deliver/explore/search/supply` 对象的 `quest_ob` 临时字段、`bonus/<player_id>` 待结算 mapping，以及 `QUEST_D->information`。这些不在 `quest/*` 角色投影中。

### 5.4 完成、超时、取消与远程续接

| 场景 | 完成后置条件（源级） | 状态/副作用 |
|---|---|---|
| 师门送信 | receipt 必须 `reply_to == master_id`、`q.type == letter`、`q.id == reply_by`；见 `questd.c:665-701` | 超时按 `quest.limit` 处理；销毁 receipt，删除 `quest`，调用 `bonus` |
| 师门击杀 | 交 `corpse/head`，且 `owner_id == q.id`；见 `questd.c:704-714` | 直接击杀/协助影响 `bonus`；处理逃跑/帮手；删除 `quest`；`bonus` 延迟或直接结算 |
| 杀人 NPC 后续 | `killed.c:583-600`/`cs.c` 要求任务对象与 owner 匹配后写 `quest/finished=1`、加 `yuanbao_2+3/yuanbao+2`、生成 remote quest；`questd.c:1814-1931` 3 秒后发信，30 秒自动取消 | `/clone/questob/letter.c:182-220` 的 `accept quest` 调 `QUEST_D->start_quest()`；拒绝/超时不接新任务 |
| `deliver` | 交付的物品 ID 等于任务 QOB、`AMOUNT` 降到 0；`clone/quest/deliver.c:286-329` | 每件即时银两，奖励放入 `bonus/<id>`，2–4 秒 `do_bonus`；全部交完还要等待 mapping 清空再 `cancel_quest`（`:355-413`） |
| `capture` | 先对目标 NPC 查询，使玩家得到 `capture/<npc_id>`，再由对应 NPC 死亡检查该临时键；见 `clone/quest/capture.c:189-301`、`capturenpc*.c:97-121` | 三段 NPC 各自直接增加经验/潜能/score/weiwang；NPC3 销毁回调取消任务。没有统一玩家 `quest` 完成 mapping |
| `explore` | 在指定 `ENV_OB` 搜索函数发现 QOB，或在 NPC 处交回同一 QOB；见 `clone/quest/explore.c:175-217,326-384` | 10% 战斗干扰；交付给金、延迟 `QUEST_D->delay_bonus`；清理环境临时搜索键 |
| `search` | 交回同一 QOB；`special_skill/trick` 可先从第二 NPC 取物；见 `clone/quest/search.c:145-185,273-314` | 两金、`QUEST_D->bonus`，2 秒后取消；当前配置未启动 |
| `supply` | 物品 `name()` 等于 `SOB_FILE->name()`，在接收 NPC 起始房间交足 `COUNT`；见 `clone/quest/supply.c:180-268` | 每件按物品价值付款，延迟 `QUEST_D->bonus`，全部交完恢复 NPC 并取消 |
| `shen` | 目标 `shennpc` 死亡；见 `shennpc.c:98-129` | `delay_bonus` 发正/邪、score、weiwang；任务对象的取消/清理仍需运行验证 |
| `judge` | 源码可见对话和 `live_time`，未见 `accept_object`、击杀回调或奖励函数；见 `clone/quest/judge.c:111-243` | **`UNKNOWN`/未闭合**，不能宣称完成可达 |

## 6. 奖励与经济兼容点

`OBSERVED` `.\TANGMEN\adm\daemons\questd.c:218-316` 的公共 `bonus()` 是迁移必须保留或显式版本化的经济出口：

- `b["exp"]`/`b["pot"]` 先在 `:243-248` 计算，但 `:275-280` 又把实际 `exps` 固定为 **1555**（`env/no_exp==1` 时经验为 0），`pots` 固定为 **1555**。因此任务对象传入的经验/潜能大多不决定最终 `combat_exp/potential`。
- `percent` 默认 100，随后乘 `15/6`；`shen/score/weiwang` 等仍按传入值生效（`:232-248,295-304`）。转世系数来自 `relife/zhuanshi`（`:239-241`）。
- 每次公共结算固定 `yuanbao += 100`、`yuanbao_2 += 300`、`gongxian += 1`，通常 `shimen/today += 1`（`:291-305`）；`TOP_D->add_shimen` 也被调用。
- 师门完成的连续计数在 10/100/200/500 次增加不同的 exp/pot/weiwang/score，1000 次清零并 `quest_circle += 1`、特殊物品 `/clone/vip/dan_jiuzhuan`（`:773-848,897-905`）。
- `killed.c` 的远程续接先直接加 `yuanbao_2+3` 和 `yuanbao+2`（`:594-600`），再经 3 秒信件流程；`remote_bonus()` 另有次数/等级/超时分支（`questd.c:909-1108`）。
- `deliver` 每件银两为 `amount + random(3)`，累计 exp/pot/score，并在 combat_exp >200000/>400000 两档减半（`clone/quest/deliver.c:312-353`）；最终公共 `bonus()` 仍会覆盖经验/潜能口径。
- `capture` 的三个 NPC 直接 `add()` 经验/潜能/score/weiwang（各自 `capturenpc*.c:97-121`），不是公共 `bonus()`；迁移不能把所有世界任务强行归一到同一奖励公式。

`DERIVED` 这些是实际玩法兼容约束，不是“平衡建议”。`INFERRED` 新实现应把奖励计算、待结算、发放、重复/超时和原子性记录成可审计事务；在未完成等价验证前，不要按 UI/注释中的“应得经验”重算。

## 7. 动态 NPC、对话、物品与真人/AI 契约

### 7.1 真人命令链

`OBSERVED`：

- `.\TANGMEN\cmds\std\ask.c:79-106` 先走 `INQUIRY_D->parse_inquiry`，再查 `inquiry/<topic>`，最后调 NPC `accept_ask()`；每次 ask 先扣 `jing` 10–19（`:95-96`）。
- `.\TANGMEN\cmds\std\give.c:186-215` 对非玩家先调用 `override/accept_object`，返回 0 才回退 `accept_object()`；动态任务通过这个临时函数接管物品。
- `.\TANGMEN\cmds\std\look.c:827-850,901-909` 把当前 `inquiry` keys 生成客户端 `ask <npc> about <topic>` 菜单，并对 `is_quester()` 添加 `quest`/`quest cancel`；动态 topic 通常是运行时 NPC 中文名和 ID。
- `.\TANGMEN\inherit\char\knower.c:6-14` 的普通信息 NPC 将 `accept_ask()` 转到 `QUEST_D->generate_information()`。

`DERIVED` 迁移只保留固定 topic 会丢失动态任务；需同时保留 `display_name`、legacy aliases、canonical NPC instance ID、quest instance binding 和菜单生成规则。

### 7.2 AI/MCP 观测边界

`OBSERVED` `.\TANGMEN\adm\daemons\aistated.c:736-753` 的 `ai_quest()` 仅输出：`present,type,id,name,place,time,limit,level,info,quest_count`。缺少 `family`、`master_id/master_name`、`finished/notice`、`shimen/today`、动态任务实例 ID、世界任务对象/NPC/物品绑定、累计奖励和待结算 mapping。

`DERIVED`：

- `present` 只由玩家 `quest/type` 或 `quest/id` 是否为字符串决定；世界 `deliver/explore/supply/capture/shen` 不写同一玩家映射时，`present=0` 仍可能存在活动。
- `aistated.c:1047-1056` 对每个可见 NPC 泛化生成 `ask <id> about quest`，普通 NPC 未必有相应 `inquiry`/`knower` 处理。
- `.\ai\action_contract.py:581-599` 明确 ask 可能消耗精神/改变 NPC 状态，且 NPC 回答没有唯一后置条件；`:830-897` 要求可信来源、相关 request/action ID 和明确 postcondition 才能把结果升级。`accepted` 只是传输/受理，不是任务完成。

### 7.3 共享状态真源表

| 状态 | 旧 LPC 真源 | AI 当前可见性 | 迁移要求 |
|---|---|---|---|
| 师门当前任务 | 角色 `quest/*`、`shimen/*`、目标对象 | 部分 | 保留 legacy 字段并增加定义/实例/版本 |
| 世界任务实例 | `/clone/quest/*` dbase、`QUEST_D->information` | 不在 `ai_quest` | 增加实例投影与绑定引用 |
| 动态 NPC | 对象内存、`quest_ob`、临时 override/inquiry | 房间中可能只见 name/id | 稳定 `npc_instance_id`，处理销毁/重生 |
| 动态物品 | QOB 对象、`quest_ob`、数量/owner | inventory 可能只见摘要 | 稳定 item instance、数量和任务绑定 |
| 待结算奖励 | `bonus/<id>`、call_out、delay_bonus | 未暴露 | ledger + idempotency + pending/settled |
| 完成证明 | receipt/head/QOB/目标死亡 + 删除/奖励 | 当前没有 authoritative proof | action-correlated postcondition + world revision |

## 8. 已发现的静态缺口与兼容风险

| 标签 | 位置 | 观察/推导 | 影响 |
|---|---|---|---|
| `DERIVED` | `adm/daemons/quest/explore.c:30-49`；`kungfu/class/shenlong/pang.c:11` | `/d/city/duchang` 接收 NPC 写成 `pang tongtuo`，实际别名是 `pang toutuo` | `present()` 可能找不到 NPC，explore 生成可能直接 return |
| `DERIVED` | `clone/quest/{supply,explore}.c:144,290`；`include/globals.h:112` | `NPC` 宏是字符串 `"/inherit/char/npc"`，不是动态 NPC 对象；`objectp(NPC)` 不是对象存在检查 | 介绍/延迟说话分支语义错误，需隔离编译/运行确认 |
| `DERIVED` | `clone/quest/judge.c:119-144` | `RANK_D->query_rude(NPC)` 传入同一字符串宏而非角色对象 | 类型/文本分支可能异常，judge 已有未闭合完成链 |
| `DERIVED` | `questd.c:1650` | 整数 `t` 被当对象调用 `query()` | finish 状态心跳可能运行/编译异常 |
| `DERIVED` | `questd.c:30-54` vs `d/heimuya/npc/zhang1.c:3-8` | 日月神教在 master map 中，但对象没有 `F_QUESTER` | `quest <NPC>` 菜单/入口与 master load 口径不一致 |
| `UNKNOWN` | `questd.c:52` | 玄冥谷映射写 `/bai`，文件为 `bai.c`；其他条目多带 `.c` | FluffOS 对该对象名的规范化行为未运行验证 |
| `DERIVED` | `ai/knowledge/README.md:71` vs 实际 `adm/etc/quest` | 知识库称配置目录为空，当前实际是启用 deliver 的无扩展名配置文件 | AI 静态知识可能漏掉世界送货任务 |
| `UNKNOWN` | `inherit/misc/quest.c`、动态任务与 `data/*.o` | call_out、内存任务、临时字段是否跨 driver restart 恢复未测 | 存档/重启后任务丢失或重复结算风险 |

## 9. 迁移映射与统一 ID 建议（未实现）

以下是 `INFERRED` 的目标模块/兼容层命名，当前只作可追踪设计，不修改 `.\build`：

| LPC 源路径 | 建议目标模块/兼容层 | 必须保留 |
|---|---|---|
| `adm/daemons/questd.c` + `include/quest.h` | `content.quest.authority` + `compat.legacy_quest_registry` | `QUEST_D` 注册/状态、信息广播、超时、公共奖励出口 |
| `inherit/misc/quest.c` | `content.quest.instance_lifecycle` | `created/ready/finish/error`、live_time、清理/取消幂等 |
| `feature/quester.c` + `cmds/usr/quest.c` | `compat.commands.quest` + `content.quest.shimen` | `quest`/`quest cancel`、门禁、旧回显/菜单 |
| `kungfu/class/*` 掌门 + `d/heimuya/npc/zhang1.c` | `content.npc.masters` + `compat.legacy_master_map` | family key、master ID/name、入口权限；日月神教特殊适配 |
| `adm/daemons/quest/deliver.c` + `clone/quest/deliver.c` | `content.quest.world.deliver` | factory enable flag、货物 pool、两 NPC、数量、score/encumbrance、延迟奖励 |
| `capture.c` + `capturenpc1..3.c` | `content.quest.world.capture` | 三段顺序、`capture/<npc_id>` 临时门禁、直接奖励、NPC3 cleanup |
| `explore.c` + `clone/quest/explore.c` | `content.quest.world.explore` | receiver map、room/object search、10% combat、环境恢复 |
| `search.c` + `clone/quest/search.c` | `content.quest.world.search` | two NPC、trick 分支、QOB identity、奖励 |
| `supply.c` + `clone/quest/supply.c` | `content.quest.world.supply` | receiver/weapon pool、COUNT、value payment、delayed bonus |
| `shen.c` + `shennpc.c` | `content.quest.world.shen` | 正邪随机、shen_type、延迟奖励 |
| `judge.c` + `clone/quest/judge.c` | `content.quest.world.judge` + `compat.legacy_gap` | 先保留对话；完成/奖励闭环先标 UNKNOWN，不能假补 |
| `aistated.c:736-753` | `projection.quest_snapshot` | 旧字段映射；新增世界任务/待结算/实例引用 |
| `cmds/std/{ask,give,look}.c` + `ai/action_contract.py` | `compat.interaction_adapter` | dynamic topics, override accept_object, action result semantics |

建议稳定标识：

- `quest_definition_id`：`shimen.letter.v1`、`shimen.kill.v1`、`world.deliver.v1`、`world.capture.v1`、`world.explore.v1`、`world.search.v1`、`world.supply.v1`、`world.shen.v1`、`world.judge.v1`。
- `quest_instance_id`：服务器生成的不可变 ID；禁止用 LPC clone 地址或中文显示名替代。
- `npc_id`/`item_id`：保留 legacy path/alias，同时生成稳定定义 ID + instance ID；动态对象的销毁/重生必须有新 instance。
- `content_version`：保存源文件/配置的内容指纹或显式规则版本；本报告没有宣称某个既有产品版本号。
- `reward_transaction_id`/`settlement_state`：至少 `pending/settled/rejected/uncertain`，支持延迟奖励、重复回调、重启恢复和核对。

兼容存档建议保留：`quest/*`、`shimen/*`、`family/*`、`quest_count`、`quest_circle`、`yuanbao`、`yuanbao_2`、`gongxian`、`score`、`weiwang`、`shen`、动态目标 legacy `id/name/place`。新增字段应放在明确命名空间（例如 `quest/meta/*`）而不是覆盖旧键。

## 10. 隔离验证矩阵

以下均为 `INFERRED` 验收设计；本轮结果统一 `UNKNOWN`，除非标明静态已观察。每项应在 disposable FluffOS/临时角色/临时 NPC 中运行，并记录 input、文本、前后快照、任务实例、奖励 ledger、cleanup。

| 用例 | 必测输入/分支 | 完成证据 |
|---|---|---|
| 启动注册 | preload questd；只启用 deliver；观察 factory heartbeat 和 `children()` 上限 | server boot、QUEST_D information、factory instance、无 duplicate |
| 师门门禁 | 非本门/已有 quest/气血不足/assist；exp `<30k`、`30k–49,999`、`>=50k` 缺 out_family/score/weiwang/正邪 | authoritative reject reason + no unintended state |
| 师门送信 | letter → receiver → receipt；错 master/reply/类型/ID；超时 | receipt predicates、quest delete、reward ledger/fields |
| 师门击杀 | direct/assist、错 owner、corpse/head、逃跑、超时 | owner proof、bonus division、quest delete、no duplicate |
| 远程续接 | killed NPC death、3 秒信件、accept/refuse/30 秒 timeout、已有 quest | `finished`/yuanbao delta、new quest mapping、letter cleanup |
| deliver | factory spawn、动态两 NPC、询问、score<1000、负重边界、逐件/全量交付、delay bonus、1800 秒过期 | QOB/NPC instance binding、AMOUNT=0、pending→settled、cleanup |
| capture | 逐段询问和 `capture/<id>`；错杀/协助/目标销毁；NPC1/2/3 death | per-stage direct reward、stage advance、NPC3 cleanup |
| explore/search | receiver alias、hidden object、search、10% combat、trick 分支、QOB identity | environment restore、object delivery、delayed reward |
| supply/shen/judge | COUNT 3–8、value payment、shen_type 正/邪、judge 两 NPC/销毁 | payment/reward ledger；judge 必须先证明完整完成链 |
| NPC 交互 | `ask` 名称和 ID 两种 topic；`give` override 返回 0/-1；look 菜单 | dynamic topic remains valid through NPC move/destruct |
| 存档/重启 | active quest、pending bonus、call_out、dynamic NPC/物品、driver restart/restore | explicit persisted vs volatile status；幂等结算 |
| AI/MCP | snapshot before/after、world task not in player quest、ask accepted/timeout、duplicate action | correlated authority postcondition；不能由 `accepted` 或单次文本判完成 |

## 11. 决策点与风险

1. **启用边界：** 是否继续只启用 `deliver`，还是发布其他六类工厂？默认建议保留旧配置口径，逐类 opt-in；静态对象存在不是发布许可。
2. **旧缺陷策略：** `pang tongtuo`、`NPC` 宏、`t` 类型错误和日月入口应选择“修复并记录内容版本”或“兼容复现并加 legacy flag”；不能无记录地改变玩家可见行为。
3. **时间语义：** `ONE_DAY` 的 236 秒旧 tick 是否是设计，必须由历史运行/产品决策确认；新引擎不能默换为 86,400 秒。
4. **经济语义：** `bonus()` 固定 1555/1555 与各世界任务传入值冲突；应由内容版本和迁移策略决定，不要按注释猜测。
5. **持久化边界：** 角色 `quest/*` 与 `shimen/*` 是否恢复、动态世界任务是否在重启后取消/重建、pending reward 是否可补发，均需保存/故障注入矩阵。
6. **身份/引用：** master/NPC/item 的 path、alias、中文名和动态对象引用不能作为唯一主键；先冻结 canonical ID 与旧存档映射。
7. **AI 完成契约：** 需要 action/request correlation、authority、postcondition、world revision；否则 AI 只能报告“已发送/已受理/未知”，不能宣称完成。

## 12. 最终状态

- `OBSERVED`：静态源、启用配置、师门门禁、动态对象链、奖励代码、NPC/AI 接口和缺口已形成可追踪审计。
- `DERIVED`：当前“可启动”集合是 `deliver` + 门派 `F_QUESTER` 师门入口（其中日月神教有静态不一致）；其他世界工厂是源码存在但配置关闭。
- `UNKNOWN`：没有隔离运行服/角色的本轮实际行为；动态心跳、加载、门禁、客户端菜单、奖励数值、存档恢复和完整 judge 闭环均未被本轮证明。
- 本报告**不宣称**全量内容已运行可达、任务已迁移、NPC 已整体重写或奖励已等价。

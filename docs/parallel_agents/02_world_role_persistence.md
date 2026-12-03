# TANGMEN 世界循环 / 房间 / 角色 / 持久化审计

- 审计时间：2026-11-20（客户端时区 Asia/Shanghai）
- 工作区：`.`
- 唯一范围：世界循环与时间、房间/路径、角色身份/出生/在线下线/死亡复活、属性与持久状态；只读检查源码/配置/文件元数据和离线翻译测试，没有改动旧源码、存档或游戏进程。
- 证据标记：**OBSERVED** = 当前文件/进程/命令直接观察；**DERIVED** = 从当前源码控制流推导；**INFERRED** = 重写设计建议；**UNKNOWN** = 当前无法从证据确定。

## 1. 当前现状证据

### 1.1 文件、配置、数据与进程

- **OBSERVED**：`.\TANGMEN`、`.\ai`、`.\build`、`.\docs` 当前存在。`.\TANGMEN\d` 下有 5,376 个 `.c` 文件，`fuben` 下 87 个 `.c` 文件；`.\build\lpc` 当前只有三个 UTF-8 overlay 源文件：`include\aigateway.h`、`adm\daemons\aistated.c`、`adm\daemons\aigatewayd.c`。world/role/room 核心源码仍在 GB18030 `TANGMEN` 树内，没有对应的完整新镜像。
- **OBSERVED**：旧服务端入口是 `.\TANGMEN\start-64.bat:4-11`，通过 `fluffos64\tangmen.exe config.hell` 启动并轮询。配置 `.\TANGMEN\config.hell:13,21,54,60,63` 当前声明监听 3300、心跳间隔 2,000ms、清理 900s、swap 关闭、对象 reset 周期 1,200s；`.\TANGMEN\adm\etc\config:8,20` 声明配置层最大用户数 1,000、编码 `GB`。`config.hell:126-127` 的 200 用户值被文件注释标成未使用。
- **OBSERVED**：检查 `Get-CimInstance Win32_Process`、`Get-Process -Name tangmen,fluffos64` 与端口 3300/4000 后，未发现从 `.\TANGMEN\fluffos64` 运行的服务端，也未发现原配置端口 3300 的监听。发现一个**隔离副本**进程：`.\tmp\isolated_lab_20261119\fluffos64\tangmen.exe config.hell`，PID 26796，启动时间 2026-11-20 11:49:35；它监听 23300/23310 等端口。未连接或控制该共享隔离进程，因而不能把其状态当作原目录的生产行为。
- **OBSERVED**：`.\TANGMEN\data\user` 当前有 6 个 `.o` 文件（共 9,073 bytes），`data\login` 有 6 个 `.o`（共 1,314 bytes），`data\room` 存在但 0 个文件；`data\player`、`data\vip` 不存在。只读取了目录与大小计数，没有读取、解码或输出存档内容/角色名。
- **OBSERVED**：`.\TANGMEN\include\globals.h:6,11,87,93` 定义 `nosave` 为 `static`、`DATA_DIR` 为 `/data/`，并定义登录对象 `/clone/user/login`、角色对象 `/clone/user/user`。`.\TANGMEN\feature\save.c:3-22` 调用 `save_object(file)` / `restore_object(file)`；存档目录由对象的 `query_save_file()` 决定，而物理目录当前确实存在 `.o` 文件。
- **OBSERVED**：`py -3 -B .\build\build_lpc.py --check`（退出 0）输出 `same adm\daemons\aigatewayd.c`、`same adm\daemons\aistated.c`、`same include\aigateway.h`、`summary same=3`。`py -3 -B -m unittest discover -s .\build\tests -v`（退出 0）运行 17 个测试，`OK (skipped=1)`；跳过原因是环境不支持目录 symlink。该套件使用 `TemporaryDirectory`（`build\tests\test_build_lpc.py:24-33`），验证的是 UTF-8 → GB18030 overlay 部署器，不验证角色存档迁移或游戏行为。
- **OBSERVED**：`.\build\build_lpc.py:1-16,162-165,480-509` 明确把 `build\lpc` 作为 UTF-8 overlay，严格按 GB18030 编码部署，并支持只读 `--check`；这不是 `.o` 玩家存档解码器或字段迁移工具。
- **OBSERVED**：没有运行 `.\ai\tests\test_birth.py`：其 `main()` 会创建 `Session` 并调用 `mud_connect(..., create_name=...)` 和 `mud_birth()`（第 14-28 行），这是实际角色写操作，不是离线测试。未启动原服务端、未登录真实角色、未调用任何游戏内命令。

### 1.2 身份、登录与出生

- **OBSERVED**：登录账户与角色目前共用字符串 `id`。`.\TANGMEN\adm\daemons\logind.c:122-150` 将输入 ID 小写化并写入登录对象；`clone\user\login.c:56-61` 把登录存档落到 `/data/login/<首字符>/<id>`；`clone\user\user.c:113-121` 把角色存档落到 `/data/user/<首字符>/<id>`；`adm\daemons\logind.c:292-300` 将同一个 id 复制到角色对象。登录名 4-20 字符的限制只适用于普通 player 身份（`logind.c:496-521`）。
- **DERIVED**：`id` 既承担凭据账户主键，又承担角色存档路径/运行时角色标识；现有源码未见独立 account_id / character_id，也未见可移植的全局 UUID。昵称由 `NAME_D` 维护索引（`logind.c:315-317`）；昵称/姓氏可改，不能作为稳定主键。
- **OBSERVED**：新角色入口在 `logind.c:229-276,303-320`：最初把 `str/dex/con/int/kar/per` 设为 10，gender/img 写入角色；新角色 `birthday=time()`、potential 99、food/water、channels、wimpy 等由 `init_new_player()` 补齐。`d\register\yanluodian.c:146-205,207-263` 的属性洗点将四项主属性随机分配到总和 80、每项 13-30，并随机 `kar/per`；出生要求 temp 的 washed/tianfu 标志（第 265-294 行）。出生选择写入 `startroom`、`born`、`born_family`，可能改姓/纯名，清理非护甲背包物并设 `mud_age=0, age=14, newbie=1`，最后 `save()`（第 299-378 行）。
- **OBSERVED**：登录恢复入口（`logind.c:164-227,322-428`）先找在线对象并在重复登录时替换旧 link（第 190-205 行）；恢复角色存档后 `setup()`、修复位置、执行存档。未注册或缺少 `character` 的角色被路由到 `REGISTER_ROOM`；有 `character` 但无 `born` 的角色去 `BORN_ROOM`（第 377-388 行）；监狱优先，ghost 去 `DEATH_ROOM`，其余用已存 `startroom`，非法/缺失路径 fallback 到 `START_ROOM`（第 390-425 行）。
- **DERIVED**：登录落点不是运行时精确房间恢复；源码把 `startroom` 当作可恢复检查点。登录时对 `startroom + ".c"` 做存在性检查（`logind.c:396-398`），而不是从已持久化的 `environment` 关系重建在线瞬时位置。

### 1.3 房间、路径与实例

- **OBSERVED**：静态房间以 LPC 文件路径作为内容模板，`exits` 是方向 → 文件路径的 mapping，例如 `d\register\entry.c:19-24`。`inherit\room\room.c:22-33` 为 NPC 设置 `startroom=base_name(room)`、`resetroom=room` 并将其移入房间。`room.c:46-113` 的 `reset()` 按 `objects` 重建/返还 NPC 和物品。
- **OBSERVED**：实际移动的公共实现 `feature\move.c:66-93,164-225` 接受对象或路径、必要时加载房间，调整环境/负重并在第 190 行直接 `move_object(ob)`；它在自身控制流内没有统一调用房间 `valid_leave()`。守卫/门等规则另在 room/命令层，如 `inherit\room\room.c:126-187,231-239` 的门状态与 `valid_leave()`。因此脚本直接 `move()` 与普通方向命令不是天然同一规则入口。
- **OBSERVED**：`room.c:10,12-16` 的 `doors`/缓存字段是 static；门状态由 `create_door()` 放入该 mapping（第 189-223 行）。双向同步只在相邻房间已 `find_object()` 时调用对侧（第 141-150、168-177、213-216 行）。
- **DERIVED**：`base_name(room)` 对静态模板可标识模板路径，但不能唯一标识动态实例。`adm\daemons\fubend.c:21-31,52-80,84-119` 使用内存 mapping 保存副本状态，以角色 id + `time()` 生成 `fuben_sn`，clone 房间路径使用 `file_name(room)`，并重写 clone exits；daemon `create()` 把 `fuben_open/fuben_where` 初始化为空。实例 ID、运行时 object name 与模板 ID 不能混用，也没有从当前代码证明重启后副本重建。
- **OBSERVED**：私人房继承 `F_OBSAVE` / `F_AUTOLOAD`，`inherit\room\privateroom.c:24-46,48-77` 按 owner id 推断目录/恢复；存储回调只列出 long、short、autoload、可选 room_key（第 79-112 行）。当前 `data\room` 为空是目录观察，不证明所有私人房均不存在或历史备份完备。
- **DERIVED**：相同模板下的门状态、临时对象、实例化副本、房内 NPC 位置和真实当前房间属于不同状态层；迁移时需分开建模，而非把 `/d/...` 路径当作所有状态的 ID。

### 1.4 世界时间、角色年龄与延迟

- **OBSERVED**：驱动配置心跳 2,000ms（`config.hell:21`）。`inherit\char\char.c:55-64` 为角色启用 heartbeat；第 107-110 行每个玩家 heartbeat 把 `online_time` 加 2；第 164-165 行用 `time()` 和 `random(3)` 安排约 9-11 秒的较慢角色 tick。角色主要循环含战斗/忙碌行动、condition、heal、自动保存及 idle 处理（第 77-240 行）。
- **OBSERVED**：`adm\daemons\natured.c:9-35` 定义 `GAME_TIME(t)=t-971000000`，把 `((t % 86400)*365)` 交给 `localtime()`，并把游戏年设为 `t/86400`；`query_hour/day/month/year` 均基于该转换。`natured.c:54-89` 按加速游戏小时安排下个日相，`adm\etc\nature\day_phase:20-72` 定义 0/3/6/9/12/15/18/21 时的日相；天气季节选择有 `random(3)`（natured.c:120-184）。
- **DERIVED**：旧世界存在并行时间语义：`time()`/`call_out()`/login timestamp/PK 保护/备份日程使用真实 epoch 秒；游戏日期另将一秒推进约 365 个模拟秒；角色年龄又走自己的在线累计 `mud_age`，不能用同一个“世界 tick”替换而不分域。
- **OBSERVED**：`clone\user\user.c:199-261` 的 `update_age()` 以 heartbeat 时间差累计 `mud_age`，delta 大于 100 秒时截顶；只有当“房间是 chat room 且 `env/halt_age` 为真”时才跳过年龄累计；`age=14+age_modify+mud_age/259200`，月龄由 21,600 秒分段；年龄改变时重新随机 `kar`（第 256-259 行）。`setup()` 每次重置 `last_age_set=0` 再更新（第 263-279 行）。
- **DERIVED**：重新登录/重启不按离线 wall time 补足 `mud_age`；setup 先以当前时间建立新的 delta 基线。暴露的默认项是稀疏、隐式的：`feature\dbase.c:7-10,20-60` 用任意 mapping 保存属性，未设置的值通常返回 0 或 default object 的查询值，而非版本化完整 schema。
- **OBSERVED**：角色保存节奏在 `char.c:204-220`：living player 的 `last_save` 超过 300 秒才自动 `save()`，随后才设置 `last_save=t`；登录 `logind.c:359-362` 也是先 `user->save()` 再更新 `last_save`；手动 `cmds\usr\save.c:12-27` 对 30 秒频率限流，成功后分别保存 login object 和角色 object，并在保存后更新 `last_save`。
- **DERIVED**：角色与登录对象各写一个文件，至少登录/手动保存不是跨文件原子提交；heartbeat 的 `last_save` 变更发生在 `save()` 返回之后，因而这次新值不一定在同一次存档里。需在兼容层显式处理，而不要宣称双记录一致性。
- **OBSERVED**：callout 直接用于非持久延迟：无意识恢复 `feature\damage.c:287-336`（`qi/jing` 清零后按 `random(100-con)+30` 秒安排 `revive`）；交通 `inherit\room\trans.c:174-214` 用两秒后到站 callback；死亡 NPC `d\death\npc\wgargoyle.c:41-68` 用 10 秒再每 5 秒推进叙事并复活。代码未在这些点写一个可恢复的 `due_at` 计时账本。
- **UNKNOWN**：driver 重启时 FluffOS 对这些 `call_out` 队列、静态 room reset、随机数种子、心跳 next tick 的实际恢复行为未做动态测试。不要把内存 callout 视作 durable timer。

### 1.5 在线、下线、死亡与恢复

- **OBSERVED**：登录对象超时 240 秒（`include\login.h:8`）；网络断开保留角色对象并设置 900 秒清理 callout，空闲 1,200 秒退出（`include\user.h:9-13`；`clone\user\user.c:331-381`）。断线时非 doing/非 close-room 角色停止 heartbeat；doing/close-room 分支不走相同停止与清理路径（`user.c:341-368`）。重连恢复 heartbeat、取消清理 callout，并通知 AI gateway（`user.c:370-380`）。
- **OBSERVED**：普通 `quit` 有战斗、忙碌、killer、竞技等拒绝条件；doing 或 close-room 时只保存并换 link 到登录对象，不销毁角色（`cmds\usr\quit.c:17-85`）；普通离开则先处理 `out_room`，再保存并 destruct（第 87-118 行）。
- **OBSERVED**：`F_DAMAGE` 用 `ghost` 标记死亡；HP 的 qi/jing 与 eff/max 分开。无意识 `unconcious()` 会设 qi/jing=0 并 schedule revive（`feature\damage.c:287-336`）；玩家 `die()` 设置 qi/eff 为 1，通常 `ghost=1`、move 到 DEATH_ROOM 并调用 `DEATH_ROOM->start_death(me)`，然后发 AI death hook、设置 die_protect 时间字段（第 481-509 行）。`clone\user\user.c:937-950` 包装死亡后执行 `save()`。
- **OBSERVED**：死亡 NPC `wgargoyle.c:41-68` 自身用 init callout 处理死亡房内玩家，若 ghost 则经过分段文本后 `reincarnate()` 并移到 `/d/city/wumiao`，并更新 `startroom`；`feature\damage.c:526-531` 的 `reincarnate()` 清 ghost 并恢复 eff 值。该 NPC 的复活末尾没有显式 `save()`。
- **OBSERVED**：当前 `TANGMEN` 源码中 `start_death` 搜索只找到 `feature\damage.c:497` 调用；`d\death\gate.c:9-26` 只配置房间描述、出口、NPC 和 setup，当前文本源没有该函数实现。备份的旧版本也只见同一调用。
- **UNKNOWN / 高风险**：`DEATH_ROOM->start_death(me)` 是否通过外部/动态注入提供、或在当前 runtime 会抛错，源码不能定论；若该动态调用异常，后续 AI death hook 与玩家 wrapper 的 save 顺序也可能被中断。必须在隔离副本中逐步验证死亡入口与复活链后再作为兼容规则。
- **DERIVED**：死亡、ghost、复活位置、统计奖励、尸体与 AI hook 分散在 damage feature、character、death NPC、CHAR_D/COMBAT_D、login daemon；这不是单一的 player `dead` 字段。断线状态也不是死亡状态，应分开建模。

### 1.6 AI 观察面与统一入口边界

- **OBSERVED**：`feature\move.c:222-223` 在实际 move 完成后调用 `record_move`；`feature\damage.c:500-502` 调用 `record_death`；`user.c:338-340,377-380` 转发 net-dead/reconnect。overlay `aigatewayd.c:1426-1443` 发送房间 `from/to` 的 `base_name`，`aistated.c:251-264,487-526,758-817` 提供角色 id、connection、ghost/living、room.path/exits、属性与 vitals 的只读 projection。
- **OBSERVED**：AI snapshot 区分原始属性与 `str_eff/int_eff/con_eff/dex_eff/per_eff`（`aistated.c:313-368`），并分开 qi/eff_qi/max_qi、jing/eff_jing/max_jing、neili、food/water。AI 房间实体的 sid 是按当前 inventory 顺序的 `e1/n1/o1`（第 873-919 行），不是稳定实体 ID。
- **DERIVED**：当前 AI observation 以角色 `id` 和房间模板 `base_name` 为主，缺少 durable character/room-instance ID 和 `worldRevision`；事件与 snapshot 可辅助观察，但现有 hooks 不覆盖所有 state mutation，也不是完整持久化日志。真人命令与 AI `force_me` 仍可能绕开不同的前置检查/移动途径。

## 2. 依赖与边界

| 面 | 当前依赖 | 重写不可丢失的行为 | 证据 |
|---|---|---|---|
| 角色账户/存档 | LOGIN_D、LOGIN_OB、NAME_D、F_DBASE、F_SAVE | ID 大小写兼容、登录与角色双记录、昵称索引、未知字段保留 | `logind.c:122-180,190-227,296-317`; `login.c:56-61`; `user.c:113-196` |
| 出生/初始属性 | register room/NPC、UPDATE_D、SPECIAL_D、NAME_D | 未注册/性格/洗点/天赋/出生地/姓氏/age 初值与随机天赋 | `yanluodian.c:15-33,146-205,265-378`; `updated.c:437-475` |
| 房间/路径 | exits、door mapping、move、ROOM.reset、fuben/private room | guard/door、房间模板和 instance 分离、NPC reset、特殊出入口 | `feature\move.c:66-225`; `inherit\room\room.c:46-113,126-239`; `fubend.c:52-119`; `privateroom.c:24-112` |
| 时间与状态更新 | driver heartbeat、call_out、NATURE_D、EVENT_D、BACKUP_D | 真实时钟、加速世界时钟、在线年龄、延迟效果、reset 与定时事件分域 | `config.hell:21,63`; `char.c:55-240`; `natured.c:9-89`; `eventd.c:13-33,100-137` |
| 战斗与生命状态 | F_DAMAGE、COMBAT_D、CHAR_D、death NPC、LOGIN_D | 无意识/死亡/鬼魂/复活/尸体/奖励与断线区分 | `feature\damage.c:287-336,338-524`; `wgargoyle.c:41-68`; `logind.c:377-428` |
| AI 客户端 | gateway v1、snapshot projection、event queue | 统一角色/房间 ID、revision、权威结果与同一真人规则 | `aigatewayd.c:935-987,989-1030,1395-1473`; `aistated.c:251-281,313-368,487-526,758-817` |

## 3. 统一权威状态模型与事务建议（INFERRED）

1. **主键不从名字/path 派生**：`accountId` 与 `characterId` 分离；把旧 LPC `id` 映射为 `legacyAccountId`，在导入表里固定唯一 `characterId`。`displayName`, `surname/purename`, `born`, `gender`, `img` 均为可变、编码明确的字段，不作为 PK。
2. **世界内容与实例拆分**：`roomTemplateId` 对应旧 LPC 文件路径别名；`roomInstanceId` 唯一标识 clone/fuben/private instance；`worldEntityId` 标识 room/NPC/item 的持久实例；`exitId` 指向目标 template/instance，并含 direction、door/link state 与可见/通行规则。所有旧 `/d/...`、`file_name()`、`base_name()` 只当 migration alias/observedPath。
3. **角色生命周期与连接分开**：持久的 `registrationState`、`birthState`、`lifeState`（alive/unconscious/ghost 等）与非持久 `connectionState`（connected/net_dead/closed）分别存储；当前 room instance、可恢复 checkpoint、监狱、战斗/忙碌/悬挂 action 各自有类型与版本。
4. **统计字段保留层次**：原始 base attribute、派生 effective attribute、当前/有效/最大 qi/jing、上限/修正、资源、年龄来源/累计、技能与装备修正不要压成单字段；snapshot 和真人 status 都从同一规则层导出。
5. **事务边界**：一个动作事务应原子提交角色修改、环境关系移动、物品/尸体/奖励、`stateRevision` 与 domain event/outbox；`valid_leave`/guard/door 等前置条件都由共享规则函数执行。分开写 login 与 character 当前两文件，不具备显式 cross-file commit。失败时明确 `rejected/accepted/running/completed/failed/unknown`；只有 revision/postcondition 证明后才 `completed`。
6. **持久计时账本**：每个 delayed effect/event 保存 `effectId`, dueAt, clockDomain（wall/monotonic/game/online-age）, remaining/offline policy, expected entity revision, status, retry count 与 handler version。重启后重建队列；不能从一次性 call_out 或 UI 文本推断完成。
7. **随机性**：每个随机动作绑定可审计 `randomStreamId/seed/drawIndex` 或结果记录；记录属性洗点、出生 special、天气、无意识时长等历史结果，迁移不重抽，重放可选 deterministic simulation。
8. **版本化 state API**：给真人与 AI 同一 `WorldSnapshot{schemaVersion, serverBootId, worldRevision, simulatedTick, wallTimeUtc, gameCalendar, character, roomInstance, activeEffects}`；动作请求使用 actor、expectedRevision、idempotencyKey、requestId。snapshot 中不存在字段与值为 0 必须可区分。

## 4. 兼容与迁移影响

- **OBSERVED**：现有代码将账户/角色存档分别放在 `/data/login/<首字符>/<id>` 和 `/data/user/<首字符>/<id>`；角色对象同时包含 dbase mapping、skills、autoload 物品及普通 LPC 变量。`user.c:9-11,135-158` 继承 `CHARACTER`, `F_AUTOLOAD`, `F_SAVE`；`save()` 在 setup 后会先收集 autoload，再写角色存档。
- **DERIVED**：不能假设 `.o` 是 JSON/固定字段列表；必须以兼容的旧 FluffOS restore reader 在只读副本上导出字段树、类型、未知值与 autoload，再按新 schema 映射。现有 `build_lpc.py` 只处理源代码 UTF-8/GB18030，不会迁移角色 `.o`。
- **建议的旧→新映射表**：`login.id -> legacyAccountId`; `user.id -> legacyAccountId + migration-map.characterId`; `query("name")/surname/purename -> display/name parts`; `str/int/con/dex/kar/per -> attributes.base`; `query_str()/... -> effective-derived, recompute rather than store as canonical`; `qi/eff_qi/max_qi`, `jing/eff_jing/max_jing`, `neili/max_neili`, `food/water` -> typed vitals/resources; `mud_age/age/age_modify/birthday/month -> age clocks & display`; `startroom -> checkpointRoomTemplateId`; live `environment` is not present as an explicit dbase path and must not be fabricated from checkpoint; `ghost/prison/time_to_leave` -> life/prison state after old-driver fixture confirms actual save semantics; `skills/autoload` -> typed skill/inventory migrations; unknown dbase keys -> versioned extension/raw-preserve bucket until owning systems map them.
- **OBSERVED**：旧 LPC 核心源码不能直接当 UTF-8；overlay 部署器有严格转换测试（`build_lpc.py:162-165`; `build/tests/test_build_lpc.py:35-41,54-60`）。但当前 overlay 只有三个 gateway 文件，且这三个 `--check` 均为 same；没有对全体 5,376 room/template 的完整转码/差异清单，也没有真实 `.o` 转码 round-trip。
- **要求的迁移不变量**：每个角色 `legacyAccountId` 唯一映射且重启不变；无效 room alias 映射到经过审批的 fallback 并有审计记录；不重抽随机属性/特殊技能；所有未知/自定义字段可还原；背包数量、位置/容器、货币、技能、资源、lifeState、checkpoint 在 legacy reader→new schema→reader 再导出后相等；UTF-8/GB18030 字符和长度按字节/字符分别验证；所有实际转换只在隔离副本。

## 5. 验证矩阵

| 层 | 需要执行的隔离用例 | 权威通过条件 | 当前状态 |
|---|---|---|---|
| 规则单测 | 新角色默认值/洗点边界/出生地/重命名；未注册/未出生/已有角色；base vs eff stats；死亡/ghost/无意识/复活；年龄阈值与在线累计 | 字段结果与冻结的旧行为 fixture 一致；缺字段、零、负值不混淆；所有随机 draws 可重放 | 未执行真实规则；源码静态审计 |
| 房间/移动集成 | 正常 exit、非法目标、closed/locked door、未加载对侧门、guard/valid_leave、直接 teleport、out_room、wumiao/death/block、private room、fuben clone、npc reset | 真人与 AI 走同一 precondition；拒绝不改位置/资源；接受后 location revision 与实体关系一致 | 未执行游戏内动作 |
| 保存/恢复 | 登录与角色双文件、手动/周期保存、心跳 `last_save`、断线重连、doing/close_room、正常 quit、非法/缺失 checkpoint、未知字段 | 无半提交或可恢复 journal；重启后 room/life/effects/skills/autoload 符合 checkpoint policy | 原 FluffOS 未运行；`.o` 未解码 |
| 时间与延迟 | 真实 wall/game calendar/online age 分开跨秒/日/月/年；服务器暂停；game event due；unconscious revive；transit；prison; random/tie | tick/phase/effect due 可审计，offline policy 断言明确；重启恢复 pending timer，不丢不重复 | 只读代码/配置；运行语义 UNKNOWN |
| 故障注入 | mutate-before-save、save-before-outbox、磁盘满/只写入一端、坏 `.o`、房间删除、回调异常、重复提交/事件、boot 中断 | 状态要么完整提交、要么恢复/显式 unknown；无静默吞错与伪 `completed` | 未执行 |
| AI + 真人 | 同账号双入口、AI/真人并发移动和保存、AI net_dead/reconnect、绑定被替换、snapshot 与真人 score/look、相同 actionId 重试 | 两种入口读同一 snapshot revision，执行同一规则；冲突/断线状态清晰且没有重复奖励/移动 | 未执行；AI birth 测试为真实写入型，未运行 |
| 内容/存档迁移 | 统计 room/template/clone/virtual/private 内容；按旧 schema fixture 与当前存档类别导出/导入；所有路径 alias 和字符集 round-trip | 每个旧记录有转换报告、回读一致、未知字段保留；无生产存档覆盖 | overlay converter 单测已通过；旧存档全量迁移未知 |

## 6. 风险、未决项与主代理裁决点

1. **高：Death room dispatch 未证实。** 当前源树只找到 `DEATH_ROOM->start_death(me)` 调用，没找到实现；要确定它是历史残留、动态方法还是源缺失，并隔离验证死亡后 hook/save 是否执行。
2. **高：存档一致性/版本。** login 与 user 是双文件；没有在当前 LPC 侧看到统一 schema version 或 cross-record transaction。需要决定新存储是否保留双文件兼容窗口、如何标识旧字段版本与无损回滚。
3. **高：检查点与真实位置含义。** `startroom` 只在特定有效房间/部分流程更新；登录按它重新放置。主代理要决定重写语义是“登录回 checkpoint”还是“恢复最近确切 room instance”，并对角色在 transit/private/fuben/死后等情况逐项选策略。
4. **高：死亡/延迟效果恢复。** 玩家 death wrapper 存一次，但 death NPC reincarnate 不显式 save；callouts / EVENT_D 的内存 event list 和 fuben state 的 restart policy 未证明。需以隔离故障测试规定重启时完成、取消、恢复还是重算。
5. **中：命名与路径不稳定。** 旧 ID 共用账户/角色；静态 room path 与 clone file_name 并存；AI 房内 sid 仅 e/n/o ordinal。需要明确 legacy ID alias、instance ID 生命周期、模板 path 重命名映射。
6. **中：随机与多时钟。** gameplay random、NPC/天气、game calendar、wall time、online age、prison time 混用；新规则必须先裁定哪些 offline advance、哪些 freeze、随机 draw 是否迁移锁定。
7. **中：规则入口不统一。** `move()` 本身没有强制调用 valid_leave；关门/守卫在 room/command 层；直接 move 与命令路径可能不同。必须把两种入口收敛到同一权威规则 API。
8. **UNKNOWN**：旧存档中各字段的实际类型/缺省值/`save_object()` 对普通全局/static/`nosave` 的精确行为；不同版本 `.o` 格式差异；真实线上 room reset/心跳节拍；`time()`、`localtime()` 时区/DST 和 engine RNG 种子；完整客户端命令/事件顺序；fuben 重启生命周期。
9. **主代理跨域裁决**：统一协议要否把角色 account 与角色实体拆分；checkpoint 是否忠实保留现有 startroom 行为；年龄/监狱/世界日历的离线推进策略；死亡终态与 ghost/复活状态机；副本/private-room实例的存档与 TTL；AI snapshot 和普通玩家 UI 是否共享 revision/read model；`.o` 迁移是否选原 FluffOS 临时 reader 作为唯一可信解码器。

## 7. 下一步可执行动作

1. 建只读克隆的 legacy-data fixture runner：复制而非移动 `.o`，在与旧 `tangmen.exe` 匹配的隔离 mudlib restore，输出字段路径/类型/值范围摘要与逐角色 schema 版本报告；敏感字段仅散列/脱敏，不输出凭据。
2. 为该克隆建立匿名化角色样本类别：新建未出生、已出生普通、带技能/装备/autoload、ghost、prison、net_dead checkpoint、私房/副本入口；原始生产数据只作只读来源。
3. 对 `start_death`、room `valid_leave`/直接 move、door 双向状态、reset/清理、callout 重启恢复分别加最小 LPC 隔离探针；记录 `pre/post` snapshot、日志、文件差异和 exit 状态，不把命令接受当完成。
4. 制定 room alias manifest、stable entity ID registry 与版本化 migration contract；先跑无写入的 diff/round-trip，再在临时目标目录做导入/恢复比对。
5. 以同一权威 `WorldAction/WorldSnapshot` 契约并行实现 human command adapter 与 AI gateway adapter；为重入/断线/duplicate request 加 revision 与 idempotency 测试。
6. 最后执行上述验证矩阵，并由主代理统一整合“规则已验证 / 兼容已验证 / 未覆盖 / 未知”覆盖报告；该报告不能替代全量查漏补缺。

## 可交付给主代理的结论

**OBSERVED**：当前真正的旧核心仍是 GB18030 LPC + `data/login` / `data/user` `.o` 双记录；配置展示了 2 秒驱动 heartbeat、20 分钟 room reset 和单独的加速游戏日期；角色年龄又是在线累计。当前原 `TANGMEN` 服务端没有运行，唯一活动 FluffOS 是 tmp 隔离副本；没有进行真实角色或游戏动作验证。现有 UTF-8 overlay converter 只覆盖 3 个 AI gateway 文件，部署检查 3/3 相同，converter 单测 17 个通过、1 个跳过。

**DERIVED**：稳定玩家 ID、精确 room-instance ID、版本化字段 schema、事务 revision、持久延迟任务在当前源中未形成统一契约；startroom 是恢复 checkpoint 而非 live current room；动态副本、房间门、角色/账户双写与 callback 恢复均需独立兼容设计。

**UNKNOWN**：原 `.o` 字段回读与迁移、原服务端实时规则、死亡 dispatch、随机数/计时器重启语义、所有 live gameplay 的真实表现。以上不是已实现或完成测试的结论。

**是否阻塞**：本分工报告已完成、未阻塞；真实规则/存档全量运行验证仍需主代理在隔离克隆中安排，不应在当前原始数据/服务端上操作。

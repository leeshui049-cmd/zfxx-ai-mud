# TANGMEN 架构证据与统一契约草案

- **分析对象**：.\TANGMEN
- **分析日期**：2026-11-20
- **文档状态**：静态源码与文件清单证据；统一契约草案；非运行时验收报告
- **推荐路线**：保留 FluffOS 作为兼容承载层，以统一领域契约与反腐层收敛边界，先旁路观察和迁移，不建立与 LPC 并行写入的第二权威。

## 0. 范围、证据等级与结论

本次只检查本地源码、配置、启动脚本和静态文件计数。没有启动、停止或重启游戏，没有登录真实角色，没有访问账号令牌，没有读取或修改正式服存档，没有修改源码、配置、账号数据或运行进程。本文件不把静态推断写成已验证的运行行为。

证据等级：

- **S1：静态计数**——目录下的文件数量，只说明当前工作区规模。
- **S2：静态源码证据**——带文件路径和行号的控制流、字段或协议常量。
- **I1：隔离验证待办**——应在隔离驱动、测试角色和复制存档上执行的编译/行为/压力验证，本次未执行。
- **R1：真实运行证据**——正式服、真实账号或真实客户端的观察，本次明确未执行。

### 0.1 结论

1. 现有系统是以 FluffOS 对象模型为中心的 LPC MUD：启动配置、master、preload、add_action、继承链、clone/new、heartbeat、call_out、GB18030 文本和 FluffOS save_object 共同构成实际兼容面。
2. 内容规模和隐式行为都不适合先做一次性运行时替换。当前最稳妥的架构是 **FluffOS 权威状态 + 统一契约适配层 + 旁路观察/迁移工具**。
3. user/login save_object、DBASE_D、autoload、物品文件和迁移脚本是不同持久化路径的组合，不存在可以直接假定的统一 schema、版本或事务边界。
4. AIGW v1 适合作为兼容控制和观察边界，不适合作为核心规则权威。当前 exec 通过 force_me() 同步执行，结果主要由返回值、文本和状态差异拼出，不能直接等同于持久化命令状态机。
5. 新契约必须先明确唯一写入权威、稳定 ID、事件序列、世界时钟、可注入 RNG、幂等键、租约 epoch、超时后的 unknown 和存档版本迁移；否则旁路服务、AIGW 和 LPC 同时写入会产生重复奖励、移动/战斗竞态与不可重放结果。
6. “全量重写完成”不是本次结论。本文件提供架构事实、风险、未知和依赖协调顺序，完整命令/内容/技能/任务/NPC/物品清单、存档 round-trip、运行时行为和压力证据仍是验收缺口。

TANGMEN 是 GB18030 LPC/FluffOS 源树，build/lpc/ 是 UTF-8 镜像/构建表示。静态路径存在不等于两棵树语义一致；重写契约必须记录源编码、生成/复制关系、文件 hash、行号映射和漂移检测结果，不能把镜像当作第三个独立权威。本次不修改任何镜像文件。

## 1. 当前架构证据

### 1.1 运行时承载与启动

| 主题 | 静态证据 | 影响 |
|---|---|---|
| 登录入口 | TANGMEN/config.hell:13-16：端口 3300，mudlib 为当前目录 | 客户端与路径语义依赖 FluffOS 配置 |
| 驱动节拍 | TANGMEN/config.hell:21：heartbeat interval 2000 ms | heartbeat、busy、战斗、daemon 周期都受驱动节拍影响 |
| 根对象 | TANGMEN/config.hell:33-47：master、simul_efun、swap、全局 include | 入口、权限、全局函数不是单个业务服务可替换的 |
| reset/swap | TANGMEN/config.hell:54-63：clean up 900、swap 0、reset 1200 | 对象生命周期和房间/NPC reset 不能只按数据库生命周期重构 |
| 守护进程预加载 | TANGMEN/adm/etc/preload:1-30：包含 logind、commandd、natured、eventd、questd、aigatewayd 等 | 许多服务在世界启动时进入同一 LPC 进程 |
| 进程自恢复 | TANGMEN/start-64.bat:4-11：检测 tangmen.exe，不存在时启动 fluffos64\tangmen.exe config.hell 并循环检查 | 实际部署至少包含驱动进程和外层守护脚本两个生命周期 |

### 1.2 静态规模（S1）

以下是当前工作区的静态文件计数；它们不是“已编译对象数”或“运行中对象数”。

| 目录 | 文件数 |
|---|---:|
| TANGMEN/d LPC 源文件 | 5,419 |
| TANGMEN/cmds 命令源文件 | 327 |
| TANGMEN/clone 源文件 | 731 |
| TANGMEN/kungfu/class | 346 |
| TANGMEN/kungfu/condition | 54 |
| TANGMEN/kungfu/skill | 851 |
| TANGMEN/kungfu/special | 9 |
| TANGMEN/fuben | 87 |
| TANGMEN/adm/daemons | 139 |
| TANGMEN/inherit | 71 |
| TANGMEN/feature/*.c | 43 |
| TANGMEN/include | 60 |

规模证据说明：目录计数说明内容和继承面很大，不能单凭计数预测运行时负载；需要后续完整命令、技能、任务、NPC、物品和动态 clone 清单。

### 1.3 命令、权限与动作状态

- TANGMEN/adm/daemons/commandd.c:12-52 扫描 /cmds/<role>/ 下的 .c 与 .alias，把目录内容建立成运行时命令表；:56-75 按角色路径顺序查找，缺失时按需 rehash。因此命令注册是目录和搜索顺序的组合，不是一个集中静态表。
- TANGMEN/include/command.h:3-11 定义 admin、arch、wizard、immortal、player、NPC、prison 等有序命令路径。搜索顺序本身属于兼容行为。
- TANGMEN/feature/command.c:25-93 的 command_hook 先处理房间出口和普通命令，再依次处理监狱限制、emote、channel、auto-say；:103-113 的 force_me() 经过 process_input() 后直接调用 command()，并可能写 prompt。
- TANGMEN/feature/command.c:118-175 按 wizhood、NPC、chatter 和 prison 状态选择路径。权限既影响可见命令，也影响命令解释。
- TANGMEN/feature/action.c:19-69 允许 busy 是整数或回调函数，并在 heartbeat 中递减或执行回调；:72-107 的中断可以减少剩余 busy 或执行回调。命令的“接受”不能只按 verb 是否存在判断。
- TANGMEN/feature/message.c:77-148 把玩家输出、输入/编辑状态、消息缓冲、prompt、日志和 AI 文本捕获放在同一消息路径；:161-177 还会刷新缓冲和 prompt。
- TANGMEN/feature/message.c:122-123 把文本交给 AIGW 捕获，:125-148 在输入或编辑期间缓冲消息；notify_fail 的暂存和清理由网关执行路径读取。因此纯文本不是可靠的领域结果。
- master 的 valid_socket 当前无条件返回 1（TANGMEN/adm/single/master.c:346-350）；文件读写权限委托 SECURITY_D（master.c:394-414），不能把 socket 或文件权限仅按角色名称推断。

### 1.4 账号、角色、登录与保存

- TANGMEN/adm/daemons/logind.c:70-101 先做客户端版本/挑战校验；:103-186 按分隔内容解析 ID、密码和邮箱，恢复保存对象，仍使用旧式 crypt 逻辑；:190-227 对在线角色重连，否则创建 body、恢复或进入新角色流程。
- TANGMEN/adm/daemons/logind.c:278-320 的 make_body 创建 USER_OB、导出 UID 并初始化属性、频道和出生时间；:322-428 的 enter_world 执行 setup、登录修正、保存、出生房间和限制检查。
- TANGMEN/clone/user/user.c:112-121 把用户保存路径放在 /data/user/<首字符>/<id>；TANGMEN/clone/user/login.c:55-61 把登录对象放在 /data/login/<首字符>/<id>。
- TANGMEN/feature/save.c:3-23 直接调用 FluffOS save_object/restore_object，没有显式 schema/version envelope。
- TANGMEN/clone/user/user.c:135-159 保存前写入 sec_id，但 user.c:169-189 的完整性校验代码被注释；这使“保存成功”与“数据完整性已验证”不能画等号。
- TANGMEN/clone/user/user.c:199-220 在 heartbeat 中累计在线时间和 VIP 等状态；TANGMEN/inherit/char/char.c:55-64 设置 heartbeat、启用命令并按 race 初始化；:204-220 定期自动保存，默认约超过 5 分钟才保存。
- TANGMEN/clone/user/user.c:329-380 处理断线、AI takeover、延迟退出和重连清除 netdead；TANGMEN/cmds/usr/save.c:3-29 的手动保存同时写 link object 和 body，带 30 秒节流；TANGMEN/cmds/usr/quit.c:17-118 退出前检查 busy、killer、战斗、竞技、DPS 等条件，再保存并销毁角色对象。
- TANGMEN/feature/dbase.c:7-40 用嵌套 mapping 保存通用 dbase（例如 quest/id、combat/today）；:104-163 另有不自动持久化的 tmp_dbase；:165-174 只有 root 可整体替换 dbase。
- TANGMEN/adm/daemons/dbased.c:39-46 恢复 /data/dbased 并以 heartbeat 自动保存；:69-139 通知保存对象；:154-205 以 base_name 为 key 存取对象数据，未见显式领域版本号。
- TANGMEN/feature/autoload.c:28-87 根据保存的 LPC 路径重新 clone 物品；路径缺失时丢弃并记录日志。TANGMEN/feature/itemmake.c:418-460 只选择部分 combat/owner/magic/consistence/user 字段保存。
- TANGMEN/adm/single/importer.c:291-344 按路径后缀重命名 item/ring 数据并写回 DBASE_D；:385-620 复制 login/user、重映射 ID、迁移戒指和物品、重写 autoload，并删除或重置部分 private room、brothers、league、party 数据。它是已有的有损迁移证据，不应被当作无损导入器。
- updated.c 在登录时主动修改数据（TANGMEN/adm/daemons/updated.c:36-148,150-220）；因此存档恢复不是纯读取，迁移必须记录 restore 后修复前后的差异。

### 1.5 房间、NPC、物品、任务与副本

- TANGMEN/inherit/room/room.c:22-113 用 objects mapping、make_inventory、reset 和 call_out 生成/复位 NPC；:116-239 分离维护门状态和 exits，并在移动前调用 valid_leave。
- TANGMEN/d/city/kedian.c:21-36 展示了内容脚本直接同时定义 NPC、objects、action_list 和 exits。TANGMEN/inherit/item/item.c:7-25 的物品依赖继承链、动态属性和对象移动。
- TANGMEN/feature/equip.c:41-84 写入 equipped、armor/<type> 和临时 apply；:87-176 由对象状态驱动武器双持、副手、技能类型和临时攻击属性。
- TANGMEN/adm/daemons/fubend.c:52-125 通过 new("/d/fuben/...") 动态克隆房间，使用 <玩家ID>_<time> 作为实例标识并重写 exits；:34-49 清理依赖 heartbeat，且存在局部 int time 与 time() 同名遮蔽，必须用实际编译/运行确认。
- TANGMEN/adm/daemons/questd.c 约 1,932 行；任务状态写入玩家 dbase 的 quest/*，目标、地点、奖励和随机分支分散在 daemon 与内容 NPC 中。完整任务图谱仍未建立。
- NPC、道具和房间的静态脚本并不覆盖运行中 clone、call_out、临时属性、尸体和副本实例；这是 I1/R1 缺口，不可从静态目录计数推断已全量覆盖。
- 物品经济的静态证据分散在 itemmake 的持久化字段、equip 的所有权/装备状态、角色 balance 字段和 combatd 的奖励副作用（TANGMEN/feature/itemmake.c:418-460、TANGMEN/feature/equip.c:41-176、TANGMEN/adm/daemons/updated.c:204-220、TANGMEN/adm/daemons/combatd.c:1535-1690）。当前没有完整的货币来源/消耗、交易、商店、掉落、回收、重复领取和并发扣款图谱，经济闭环是 I1/R1 验收缺口。

### 1.6 战斗、成长、世界时钟与随机数

- TANGMEN/adm/daemons/combatd.c:253-318 由技能等级、combat_exp、属性、临时 apply 和战斗状态计算能力；:321-467 选择攻击技能、计算 AP/DP 并使用全局 random；:632-817 经过防御技能、护甲、武器和 martial skill hook 后计算伤害、wound 和暴击。
- TANGMEN/adm/daemons/combatd.c:1187-1250 在 heartbeat 中处理 double attack、guarding 和普通/快速攻击；:1535-1690 写入胜者奖励、PK 日计数、DPS、击杀奖励、经验、宝箱、善恶和多项随机副作用；:2224-2255 对 PvP 伤害/wound 做 70%/60% 缩放并统一计算 armor。
- TANGMEN/feature/damage.c:27-143 的 damage/wound/heal/curing 会改变 dbase 并触发 AI damage 事件；:190-336 处理 unconscious/revive；:338-524 处理 death、killer、奖励、尸体、ghost、死亡房间和 AI death 事件。
- TANGMEN/feature/skill.c:24-170 以 mapping 保存技能、map 和 prepare，并按 LPC 文件存在性动态验证；:188-217 的死亡技能惩罚直接降低 skill/learned mapping。
- TANGMEN/adm/daemons/natured.c:20-89 通过固定 epoch 偏移计算游戏时间、用 call_out 推进日相；:91-185 按月份和 random 选择天气/季节事件。
- TANGMEN/adm/daemons/eventd.c:50-136 以 mapping 保存事件并按游戏时钟触发；:131-133 的参数传递看起来存在重复月份参数，需实际编译/运行核验。
- 静态代码没有显示可注入、可重放的领域 RNG 或统一事务时钟。因此重写契约必须显式携带 world_tick、event_sequence、RNG stream 和 draw index，并把当前缺口列为 I1/R1。

### 1.7 AI/MCP 交界与安全边界

- TANGMEN/include/aigateway.h:7-15 定义协议版本 1、端口 3310、最大 payload 65,536、事件队列上限 500。
- TANGMEN/adm/daemons/aigatewayd.c:1-23 规定 AIGW1 <op> <sid> <token> <len> 加 GB18030 payload，响应为逐行 JSON；:25-44 把连接、session、角色绑定、队列、epoch 和执行中的同步文本放在进程内 mapping。
- TANGMEN/adm/daemons/aigatewayd.c:75-153 从 token 文件读取并在 token 缺失时拒绝监听；:194-219 的响应 envelope 有 v/seq/type/ts/ok。
- TANGMEN/adm/daemons/aigatewayd.c:380-454 连接关闭时清除绑定、AI 临时状态和事件历史；:529-547 每角色最多保留 500 个事件，超出后丢弃并累计 drops。
- TANGMEN/adm/daemons/aigatewayd.c:666-770 的 hello 建立 session，bind 只接受在线 interactive 角色，每个角色有 epoch，旧 controller 被替换；:798-852 支持 since/limit/latest/dropped。
- TANGMEN/adm/daemons/aigatewayd.c:855-987 的 action result 只有 accepted、文本、state_delta 和 pending:0，实际执行调用 force_me()；执行前阻止 input/edit/busy，失败依赖 notify_fail 文本。因此 v1 的同步返回不是可追踪的命令状态机。
- TANGMEN/adm/daemons/aigatewayd.c:1057-1130 支持 hello、bind、unbind、snapshot、room、actions、exec、events、ping、quit；:1137-1263 检查 loopback、连接数、帧长、payload 与 token；:1268-1331 处理 idle timeout、断线 takeover、事件 flush 和状态 diff。
- TANGMEN/adm/daemons/aigatewayd.c:1335-1459 的公开 hook 只做 O(1) enqueue，不直接写角色字段、不调用 force_me；:1461-1483 的 net_dead/reconnect 会触发 takeover。事件队列是观察缓冲，不是耐久审计日志。
- 静态读取 TANGMEN/adm/etc/config:47-48 发现明文 SMTP 凭据风险；本文件不写出任何具体凭据值。凭据清理、轮换和权限回归仍未执行。

### 1.8 可靠性与运维证据

- master 在崩溃路径会备份在线用户并调用 save（TANGMEN/adm/single/master.c:64-90）；这提供了保存尝试，不等于每个聚合都有原子快照、事件日志或可验证 checksum。
- preload 把多个 daemon 放进同一驱动进程（TANGMEN/adm/etc/preload:1-30），任何 daemon 编译错误、异常 heartbeat 或阻塞调用都可能影响同一世界；运维契约必须区分驱动健康、daemon 健康、事件落盘和客户端可用。
- dbased 以 heartbeat 周期通知保存对象（TANGMEN/adm/daemons/dbased.c:39-46,69-139），角色自动保存另有时间条件（TANGMEN/inherit/char/char.c:204-220），因此保存延迟、崩溃窗口和恢复顺序需要按聚合测量，不可用“有 save()”代替 RPO/RTO 证据。
- AIGW 的 idle timeout、连接上限、事件 flush、drops 和 controller takeover（TANGMEN/adm/daemons/aigatewayd.c:529-547,1137-1331）是连接层恢复机制，不是世界状态恢复机制；drops、进程重启和 unknown 必须触发快照/事件对账。
- 运维最小观测集应包括 driver boot id、配置/源码 hash、heartbeat 延迟、daemon heartbeat 最近时间、save queue、DBASE_D save 结果、event sequence gap、AIGW drops、active controller epoch、unknown command 数、quarantine 数和磁盘空间。任何指标都要带 world_tick 或 wall-clock 时间源。
- 重启/恢复顺序应先停止外部写入和取得 authority lease，再落盘 outbox、flush 角色/DBASE_D 保存，恢复驱动与 daemon，校验 schema/alias/event sequence，最后恢复客户端和 AIGW bind；正式切换前必须用复制存档演练。

## 2. 架构路线比较与决策

### 2.1 候选路线

| 路线 | 优点 | 缺点/风险 | 决策 |
|---|---|---|---|
| A. FluffOS 兼容承载层 + 统一契约/反腐层 + 旁路观察与迁移 | 最大限度保留客户端、LPC path、继承链、add_action、clone、call_out、heartbeat、GB18030 和原存档；可先固定边界再降低隐式耦合 | 仍需长期维护 LPC 运行时和适配器；旧数据语义需要逐项映射；不能立即得到全新运行时的类型安全 | **采用**。FluffOS 继续是在线角色/物品规则的唯一权威，旁路组件初期只读或通过明确命令边界请求 |
| B. 在 FluffOS 内重写核心 daemon/feature | 保留对象模型和客户端，切换可以局部发生；容易复用既有内容 | LPC 动态行为、隐式 dbase、旧保存格式和全局 random 仍在；重写范围会被内容 hook 放大 | 作为后续内部整理手段，不作为当前总路线 |
| C. 旁路新规则服务并与 LPC 双写 | 新服务可水平扩展、类型化、使用事务日志；长期规则维护更清晰 | 双写会产生竞态、重复奖励、时序分歧和回滚歧义；旧内容仍依赖 LPC 对象 | 不采用双写。只有在定义单一权威、适配器、事件日志和切换/回滚后，才可迁移某个聚合 |
| D. 更换运行时并一次性导入旧内容 | 长期可获得统一类型系统、可测试性和独立部署 | 万级内容、继承链、动态对象、存档、客户端文本和隐式行为都要重建；当前证据不足以承诺等价性 | 暂不采用；先用契约和 round-trip 证据决定是否进入长期运行时替换 |

### 2.2 关键架构决策（ADR 摘要）

#### ADR-AUTH-001：在线规则的唯一权威

- **上下文**：USER_OB、物品对象、房间对象和 daemon 会在同一 LPC 进程内互相调用，AIGW hook 明确不直接写角色字段。
- **决定**：当前阶段 FluffOS/LPC 是在线 Character、Room、Item、NPC 和战斗/任务规则的唯一写入权威；统一契约层只通过受控 adapter 读快照、发命令、接收事件。
- **正面**：避免旁路服务和 LPC 双写；保留现有对象行为。
- **负面**：契约层暂时不能宣称新规则服务独立部署；旧运行时仍是瓶颈。
- **替代方案**：直接旁路权威或按聚合迁移；前提是先完成租约、日志、回滚和所有权切换。
- **源码依据**：TANGMEN/adm/daemons/aigatewayd.c:1-7,1335-1337；TANGMEN/feature/command.c:103-113。

#### ADR-ID-002：稳定 ID 与旧路径别名分离

- **上下文**：旧对象和保存记录依赖 base_name、/data/...、autoload 路径和角色字符串。
- **决定**：新契约使用不透明稳定 ID；另建 legacy_path_alias 表保存 LPC path、旧 save key、旧 character id、模板名和有效期。路径只作为别名/来源，不作为新主键。
- **正面**：可迁移、可重命名、可支持实例房间和物品转移；避免 path 变化导致引用断裂。
- **负面**：需要 alias registry 和一次性映射；调试时要同时展示 canonical ID 与 legacy alias。
- **替代方案**：直接把 LPC path 作为主键；实现快但无法处理实例、重命名和跨运行时迁移。

#### ADR-PERSIST-003：版本化存档与保留原始快照

- **上下文**：save_object 无显式 schema，DBASE_D 以 base_name 存记录，autoload 依赖可加载路径，importer 有删除/重置行为。
- **决定**：每个 canonical aggregate 使用带 schema_version、migration_history、checksum、updated_event_sequence 和 legacy_snapshot_hash 的 envelope；首次迁移保留不可变原始快照，不直接删除旧记录。
- **正面**：可做 round-trip、差异、回滚和未知字段保留。
- **负面**：占用额外存储，需要迁移工具和版本治理。
- **替代方案**：一次性转成新表并删除旧文件；速度快但无法证明无损或回滚。

#### ADR-TIME-RNG-004：显式世界时钟和 RNG 流

- **上下文**：战斗、天气、事件、副本清理和 heartbeat 使用全局 random、time()、call_out 和固定 heartbeat。
- **决定**：契约事件必须包含 world_tick、event_sequence 和 rng_stream；新规则只能通过可注入 RNG API 消耗随机数。旧路径先由 adapter 记录不可重放标志，直到完成 instrument。
- **正面**：可重放战斗/任务结果，可定位奖励差异。
- **负面**：需要改造旧随机调用，事件体积变大，跨旧/新路径的结果可能暂时不一致。
- **替代方案**：只记录墙上时钟和最终结果；改造小，但无法重放中间分支。

#### ADR-CMD-005：命令状态显式化

- **上下文**：AIGW v1 以同步 force_me、文本和 state_delta 返回，pending 固定为 0。
- **决定**：统一命令采用 rejected/accepted/executing/completed/failed/unknown 状态，使用 command_id 和幂等键查询最终状态；AIGW v1 由 adapter 做兼容映射，不改变 v1 envelope。
- **正面**：可区分未执行、执行中、已完成和“可能已执行但结果丢失”；支持断线和重试。
- **负面**：需要 command ledger 和额外查询；v1 客户端无法立即消费全部语义。
- **替代方案**：继续把返回文本当结果；兼容简单但无法证明 exactly-once。

## 3. 目标边界与集成拓扑

目标不是立即拆掉 LPC，而是在它周围建立可验证的契约边界：

~~~text
Telnet/既有客户端 ───────────────┐
                                ▼
                         FluffOS/LPC 兼容承载层
                         （在线规则唯一权威）
                                │
                  ┌─────────────┴─────────────┐
                  │                           │
           Contract adapter              AIGW v1 adapter
           快照/命令/事件/存档              hello/bind/exec/events
                  │                           │
                  └─────────────┬─────────────┘
                                ▼
                 统一领域契约、审计 outbox、迁移工具
                                │
                  旁路观察/回放/校验（初期不写权威状态）
~~~

边界不变量：

1. 一个在线聚合在一个时刻只能有一个写入权威；观察者、MCP 和迁移器不得绕过 adapter 写角色或物品字段。
2. 所有外部命令都有 command_id、idempotency_key、actor、expected_revision 和 causation_id。
3. 所有领域事件都有单调 sequence（至少在 aggregate 内）和明确的 world_tick；AIGW 的临时 seq 不能代替耐久事件序列。
4. 快照、事件和命令都带 schema version；未知字段必须保留或明确进入 dead-letter，而不是静默丢失。
5. 文本是展示层输出；权限、状态、奖励和后置条件以结构化字段和事件为准。
6. 旧路径、对象句柄、session id、controller epoch 都是边界元数据，不是跨运行时的稳定实体 ID。

## 4. 统一契约草案

### 4.1 通用 envelope

每一个 command、snapshot、event 和 migration record 都应至少包含：

| 字段 | 类型/约束 | 说明 |
|---|---|---|
| contract | 固定字符串 | 例如 tangmen.domain 或 tangmen.gateway |
| schema_version | 正整数 | 结构版本；语义改变必须升级 |
| message_id | 全局唯一 | 消息本身的去重键 |
| command_id | 命令必填 | 同一业务意图的稳定 ID |
| correlation_id | 可选但建议 | 一次外部请求链 |
| causation_id | 事件必填 | 触发本事件的 command/event |
| aggregate | {type,id,revision} | 聚合种类、稳定 ID、写前/写后版本 |
| actor | principal | 谁发起或哪个系统产生 |
| occurred_at | UTC 时间 | 审计时间，不代替世界时间 |
| world_tick | 单调逻辑值 | 游戏世界时钟 |
| payload | 版本化对象 | 领域内容 |
| provenance | 来源对象 | fluffos_lpc、aigw_v1、migration、replay 等 |
| extensions | 保留字段 | 兼容新增字段；不可覆盖核心语义 |

message_id 用于消息去重；command_id 用于命令状态查询；idempotency_key 用于同一意图的重试。三者不能混为一个随机 request id。

### 4.2 稳定实体 ID 与别名

- canonical ID 使用不透明、不可复用的 <kind>_<uuid-or-ulid>，如 char_…、room_…、item_…；不得由名字、LPC 路径或数组位置派生。
- legacy_path_alias 记录 {namespace,value,entity_id,valid_from,valid_to,source_hash}，可同时保存 /clone/...、/data/...、base_name、旧角色 id 和模板 path。
- alias registry 自身有 mapping_version 和冲突状态：active/ambiguous/retired。迁移遇到一个旧别名对应多个实体时必须停在 ambiguous，不能猜测。
- 实例房间、临时副本、尸体和堆叠物品也使用 canonical ID；<玩家ID>_<time> 只作为 legacy alias 或创建原因。
- 保存记录中的原始路径、原始字节 hash 和解析器版本必须保留，便于 round-trip 和回滚。

### 4.3 Character

| 字段 | 约束 |
|---|---|
| character_id | canonical ID；不可复用 |
| account_id | 账号 canonical ID；不在事件中放密码或 token |
| name、name_aliases | 显示名和历史名；唯一性由 name registry 管理 |
| location.room_id | Room canonical ID；移动必须产生事件 |
| vitals | jing/qi/neili、当前/上限、wound 等结构化状态 |
| attributes | race、gender、int、combat_exp 等版本化字段 |
| skills | skill_id -> {level,learned,prepared,revision} |
| inventory_refs、equipment_refs | Item ID 引用；所有权变更必须有事件 |
| quest_refs | Quest progress 引用或内嵌版本化状态 |
| session | interactive、net_dead、controller_epoch、lease_expires_at |
| save | schema_version、last_event_sequence、legacy_snapshot_hash |
| permissions | principal/capability 快照；不能由客户端自报 |

在线写权威为 FluffOS USER_OB 和相关对象；契约 adapter 负责把 /data/user/...、/data/login/...、dbase、autoload 和 link object 映射为版本化 snapshot。密码、SMTP 凭据、gateway token 和其他秘密永远不进入 Character domain event。

### 4.4 Room

字段：room_id、template_id、legacy_path_alias、zone_id、short/description、exits（目标 room ID、门状态、权限条件）、contents、instance_id、lifecycle、reset_policy、occupancy_revision。

- 静态房间、私人房间和副本实例要用同一模型的不同 lifecycle/instance_id 表示。
- exits 的目标不可只保留文本；移动前后的 from_room、to_room、门/权限检查结果都进入事件。
- room reset/NPC spawn 是规则行为，不应在迁移时当作普通持久化字段盲目复制。

### 4.5 Item

字段：item_id、template_id、legacy_path_alias、owner_ref、container_ref、room_ref、stack_count、durability/consistence、magic_state、equipped_slot、autoload_descriptor、persistent_record_ref、revision。

- template_id 表示可 clone 模板，item_id 表示具体实例；不能用模板 path 代替实例 ID。
- autoload 必须由 descriptor version、模板 alias 和参数组成；缺失模板时进入 quarantine 并记录事件，不静默删除。
- 穿戴、双持、副手和装备属性变更应写结构化事件，而不是只依赖临时 apply。

### 4.6 NPC

字段：npc_id、template_id、legacy_path_alias、location、stats、behavior_policy_version、spawn_source、lifecycle、controller、inventory_refs、revision。

- 内容脚本定义的 NPC、房间 reset 生成的 NPC 和副本内 clone 统一表示；spawn_source 记录 room reset、fuben、quest 或 system。
- AI 行为产生的 damage/move/death/reward 仍由在线权威生成，观察事件不应反向写 NPC。

### 4.7 Skill

字段：skill_id、legacy_path_alias、skill_type、level、learned、prepared、requirements、progression_version、source_file_hash、validity。

- skill_id 应是稳定 canonical key，旧的技能 LPC path 是 alias。
- 登录修复、死亡惩罚、技能文件缺失和合法性调整都记录为带原因的 skill.corrected 或 skill.penalized 事件，保留 before/after。
- 任何不再存在的技能进入 orphaned，先审计和人工/规则迁移，不在读取时静默丢弃。

### 4.8 Quest

字段：quest_id、quest_definition_version、character_id、state（available/active/succeeded/failed/abandoned）、objective_progress、location_refs、random_context、reward_claims、source_event_sequence、revision。

- 任务定义与角色进度分离；定义变更不得覆盖已开始进度的解释版本。
- 奖励领取使用独立 reward_claim_id 幂等；reward.granted 事件必须能证明一次且仅一次的 claim。
- questd 和内容 NPC 的随机分支先以 provenance 标记；没有 RNG draw 记录的旧结果标记 non_replayable。

### 4.9 World clock 与 RNG

**World clock**

- world_clock_id、world_tick、game_epoch、day_index、season、weather_revision、source。
- world_tick 是规则顺序；occurred_at 是墙上时间；两者都写入事件。
- heartbeat、call_out、natured 的日相和 eventd 的游戏时钟都要映射到同一 clock adapter；adapter 必须标出精度和漂移。
- 不能以机器时间直接决定奖励或 cooldown；若 legacy 仍这样做，事件标记 legacy_wall_clock=true。

**RNG**

- rng_stream_id、algorithm、seed_version、draw_index、purpose、input_digest、output_digest。
- 每个 command/事件可声明需要的 stream；同一 command_id 重试不得重新消费未确认的随机数。
- 新规则采用可注入 RNG，按固定顺序消费；事件记录 draw index 和结果摘要，回放时使用相同 seed/version。
- 当前全局 random 尚未被统一注入，不能声称已可重放；旧事件必须有 replayability=unknown/non_replayable 标志。

### 4.10 Permission principal

统一 principal：

principal_type: account|character|service|admin|system；principal_id；roles；capabilities；auth_context；policy_version。

- legacy wiz_status 映射为 capabilities；角色命令路径和 SECURITY_D 仍是兼容解析层。
- 每次命令记录 permission_decision={allow,policy_version,reason}；拒绝不只返回本地化文本。
- AIGW token 认证、character bind 和 controller epoch 是不同层次：token 证明网关连接，bind 证明在线角色，epoch 证明当前控制器，不能互相替代。
- admin/system 操作需要独立 principal 和审计原因；不得把客户端 sid 当作管理员身份。

### 4.11 Transaction、命令状态与后置条件

命令记录至少包含：

transaction_id、command_id、idempotency_key、aggregate_id、expected_revision、actor、lease_epoch、status、received_at、deadline、authority、postconditions、result、error、event_sequence_start/end。

标准状态：

rejected -> accepted -> executing -> completed | failed | unknown

- **rejected**：认证、权限、schema、前置条件或 lease 检查失败，确认没有领域副作用。
- **accepted**：权威已接受并登记命令，但尚未证明完成；可以排队或等待。
- **executing**：权威正在执行；状态可能已经产生中间事件。
- **completed**：后置条件、最终 revision 和事件序列都已观察到。
- **failed**：权威明确返回失败且已证明没有需要补偿的副作用，或补偿事件已完成。
- **unknown**：超时、断线、进程重启或响应丢失，无法证明是否产生副作用。不得盲目重放。

**后置条件**至少能表达：

- aggregate.revision == expected_after 或 revision 增长范围；
- location.room_id == target_room_id；
- vitals/inventory/equipment 的字段差异；
- event_sequence 包含指定事件类型；
- reward claim、余额或物品所有权的唯一 claim id；
- 无未处理的 quarantine 或 invariant violation。

**幂等、重试、接管和超时**

1. 重试必须复用同一 command_id 和 idempotency_key；服务先查询 ledger，不以新 request id 再次执行。
2. 非幂等攻击、移动、领取奖励、交易、装备和退出命令在结果为 unknown 时只允许查询/对账，不允许客户端直接复制重试。
3. lease_epoch 与角色控制器绑定；新 bind 或 reconnect 递增 epoch，旧 epoch 的命令拒绝。AIGW 现有替换旧 controller 的行为可作为兼容映射。
4. 客户端 deadline、adapter deadline 和 authority deadline 分开记录。超时后先置 unknown，再由状态查询、事件 outbox 或快照对账变成 completed/failed；只有明确取消且权威确认未执行时才能变为 failed。
5. 进程重启、连接关闭和事件队列丢弃不等于命令失败；必须保留 unknown 并触发 reconcile。
6. AIGW v1 当前 pending:0 只表示同步函数返回，不足以证明 completed。adapter 应用 state_delta、revision 和事件后置条件确认；无法确认时映射为 accepted 或 unknown。

### 4.12 Audit event

事件字段：

event_id、event_type、aggregate_type/id、aggregate_revision、sequence、world_tick、occurred_at、actor、command_id、causation_id、payload、before_hash、after_hash、rng_draws、schema_version、provenance、redaction_class。

建议事件类型包括：

- character.logged_in、character.reconnected、character.moved、character.saved、character.quit
- damage.applied、character.unconscious、character.revived、character.died
- item.created、item.moved、item.equipped、item.quarantined
- skill.corrected、skill.penalized
- quest.started、quest.progressed、quest.succeeded、reward.granted
- controller.bound、controller.replaced、command.unknown、migration.completed

AIGW 的 seq、500 事件内存队列和 drops 只作为传输/观察元数据；耐久审计必须在 authority adapter/outbox 中另行保存。事件内容要做 PII/secret redaction，并保存 schema 版本和未知字段策略。

### 4.13 存档 envelope、迁移与回滚

新的持久化 envelope：

aggregate、schema_version、source_format、data、unknown_fields、migration_history、checksum、last_event_sequence、legacy_snapshot_hash、saved_at、writer、rollback_snapshot_id。

协调顺序：

1. 只读盘点所有 login/user 文件、DBASE_D key、autoload、物品、房间和技能 alias；生成清单与 hash。
2. 为每个源记录保留原始字节快照和解析器版本；迁移前验证源 hash 未变。
3. 建立 canonical ID/legacy alias 映射，检测冲突、缺失模板、孤儿技能、循环所有权和重复物品。
4. 在离线/测试权威中转换到新 schema，记录每个字段的来源、默认值和丢失原因。
5. 做 invariants、checksum、owner/container/room 引用检查；任何未知或有损转换进入 quarantine。
6. 用测试角色执行 restore/save round-trip，与原始快照做结构差异和行为差异对账。
7. 只有当单一权威可写、事件序列和回滚快照就绪时，才切换该聚合；旧记录在首轮验证期保留。
8. 回滚依据 immutable snapshot 和 authority lease，而不是把旧快照再当普通新命令执行。

现有 importer.c 会改 ID、复制文件、重写 owner，并删除或重置 private room、brothers、league、party；因此它可作为迁移规则参考，不能作为“无损迁移已完成”的证据。

### 4.14 可靠性运维契约

运维状态也进入契约，而不是只依赖进程是否存在：

- driver_health：boot_id、config_hash、source_hash、heartbeat_lag_ms、last_tick、started_at。
- daemon_health：daemon_id、last_heartbeat、last_successful_save、queue_depth、error_count、degraded_reason。
- persistence_health：aggregate_save_queue、DBASE_D save revision、outbox durable sequence、snapshot checksum、last_backup_id。
- gateway_health：listen state、active_connections、bound_characters、controller_epoch、event_drops、idle_timeouts。
- recovery_state：normal、draining、reconciling、degraded、read_only、failed；进入 degraded/read_only 时拒绝新的非幂等写命令。
- health_event：每次启动、停止、降级、恢复、事件 gap、save failure、quarantine 和 unknown reconcile 都带 command/causation、world_tick、wall time、source hash 和 operator/system principal。

恢复规则：先停止新写入并取得 authority lease，完成 outbox 和保存队列 flush，记录未完成命令为 unknown，重启后按 snapshot checksum、legacy alias 和 event sequence 对账；只有 reconcile 完成且没有未处理 invariant violation 才恢复外部控制。驱动重启脚本的进程存活检查不能单独证明世界恢复成功。

## 5. AIGW v1 / MCP 兼容边界

| AIGW v1 现状 | 统一契约映射 |
|---|---|
| AIGW1、loopback 127.0.0.1:3310、GB18030 framing | adapter 保持原帧和编码；内部 envelope 使用明确 encoding/provenance |
| v/seq/type/ts/ok JSON envelope | 原字段保持；内部另加 message_id/command_id/world_tick，不得重解释 seq |
| hello 建 session | session_id 作为连接元数据，不是角色稳定 ID |
| bind 只绑定在线 interactive 角色 | 映射为 character lease；记录 controller_epoch |
| 旧 controller 被替换 | 生成 controller.replaced，旧 epoch 的命令拒绝 |
| exec 通过 force_me 同步调用 | 生成 contract command；结果需 revision/event/postcondition 对账 |
| action_result.accepted/text/state_delta/pending:0 | text 只做展示；accepted 不直接等于 completed；pending 固定 0 不改变内部状态机 |
| events since/limit/latest/dropped | 作为观察读取；dropped>0 触发 gap/reconcile，不伪装为完整日志 |
| 500 条 per-character 内存队列 | 仅传输缓存；不能作为耐久审计或 exactly-once 依据 |
| hook O(1)，不写角色字段 | 保持观察 hook 与写权威分离 |
| token 文件缺失拒绝监听 | 保留；token 轮换、最小权限和 secret redaction 另做安全审计 |

ai/ 下的 Python MCP 客户端/服务器与 LPC AIGW 不共享同一个已证明的事务日志；本次明确不读取或修改主工作者占用的 ai/mcp_server.py、ai/mud_client.py。因此 MCP 兼容契约只定义边界：MCP 请求必须转为上述 command envelope，MCP 响应必须携带 command_id/status/postconditions 或明确 unknown，不能把自然语言或旧文本当作领域提交结果。

v1 客户端的兼容边界是连接、绑定、观察和通过既有命令路径执行；统一契约的 command ledger、持久化状态、可重放 RNG、完整后置条件和 durable audit 不应被宣称为 v1 已具备。新增字段应使用增量/旁路能力，不能破坏旧客户端对 v、seq、type、ts、ok 的解析。

## 6. 兼容风险与存档风险清单

### 6.1 高风险兼容点

1. **对象语义**：LPC path、继承链、add_action、对象句柄、动态 new/clone、reset/call_out/heartbeat 共同决定行为；virtuald.c:13-18 的 compile_object() 当前始终返回 0，不能假定已有虚拟对象生成层。
2. **命令解释**：目录搜索顺序、权限角色、room exit、监狱、emote、channel、auto-say 和 busy 共同影响结果；同一文本不能脱离角色/房间/输入状态回放。
3. **文本与编码**：客户端和 AIGW v1 使用 GB18030/本地化文本；消息文本可能是 prompt、notify_fail、状态条或领域结果。
4. **副本与生命周期**：副本实例、NPC reset、私人房间和尸体对象具有动态生命周期；只迁移静态文件会遗漏运行时状态。
5. **时序与随机**：战斗、天气、事件和副本 cleanup 依赖 heartbeat、call_out、time()、random；在没有 world_tick/RNG instrument 前不能承诺行为等价。
6. **权限与文件**：SECURITY_D 同时处理 wiz status、trusted/exclude path 和 save/restore 特例；新服务若只复制角色等级会遗漏文件级边界。

### 6.2 存档风险

1. FluffOS save_object 不带显式 schema/version；dbase 同时承载属性、任务、战斗日状态和临时 hook 影响。
2. DBASE_D 以 base_name 为 key，模板重命名、对象消失和 path alias 变更都可能造成无法恢复或错误归属。
3. autoload 依赖可加载模板；缺失路径会丢弃物品并写日志，需要 quarantine 和人工对账。
4. importer 的 ID 重映射和删除/重置行为说明历史迁移可能是有损的；旧 .bak 只是文件操作痕迹，不等于可证明的 round-trip。
5. 登录修复会修改技能、combat/today、channel、vitals 和称号；“恢复后立即保存”可能把兼容修复写回源档。
6. 保存、退出、断线、重连、AI takeover 和 controller epoch 的交叉时序尚未通过测试；不能假设单一 save 就覆盖所有边界。

### 6.3 安全风险（仅记录风险，不写秘密）

- TANGMEN/adm/etc/config:47-48 存在明文 SMTP 凭据风险；值已省略，尚未清理或轮换。
- TANGMEN/adm/single/master.c:346-350 的 valid_socket 无条件返回 1；需要在真实驱动和网络边界上验证实际暴露面。
- AIGW token 文件、loopback 检查、连接上限和 frame 限制需要完整安全审计；本次不读取或输出 token。
- SECURITY_D 的角色和 path 规则需要权限回归；不能因为角色是 player/wizard 就推断所有文件操作等价。

## 7. 统一系统整合顺序（依赖协调，不是交付切片）

1. **证据基线**：锁定源码计数、路径/命令/技能/任务/NPC/物品清单、保存文件 hash 和 AIGW v1 观察语义；把未知行为登记为 I1/R1。
2. **契约与权威边界**：先批准 canonical ID、alias registry、schema/version、事件 envelope、command ledger、world clock/RNG 和唯一写入权威。
3. **适配器依赖**：实现 legacy path/保存格式解析、snapshot adapter、permission adapter、command adapter、event/outbox adapter；任何写操作都经过同一 authority。
4. **观察与对账**：在不改变 LPC 规则权威的前提下接入结构化快照、事件序列、revision、gap/dropped 和审计脱敏；先能发现差异再讨论切换。
5. **迁移验证**：用原始快照和测试角色完成 schema 转换、旧存档 restore/save round-trip、alias/owner/room/skill/quest invariants 和可回滚快照。
6. **时间与随机验证**：为新路径注入 world clock/RNG；对旧路径标记 replayability，验证战斗、任务、天气、副本和奖励的顺序/消耗。
7. **运行时验证**：在隔离环境执行实际 FluffOS 编译、启动、长 heartbeat、客户端登录、命令/权限/保存/重连/接管和 AIGW v1 测试。
8. **压力与切换门槛**：通过 combat、movement、death、economy、fuben、事件队列、断线、重复请求和进程重启压力测试后，才允许某个聚合切换 authority；切换必须带 lease、audit、rollback 和 v1 兼容验证。
9. **安全回归**：完成凭据清理/轮换、token 权限、socket 暴露、文件读写、角色权限、日志脱敏和恢复流程审计；未通过时不进入正式切换。

## 8. 风险—验证矩阵

| 风险/未知 | 静态依据 | 隔离验证 | 通过证据 |
|---|---|---|---|
| 命令搜索/权限顺序遗漏 | commandd.c:12-75、command.c:118-175、securityd.c:341-520 | 用每种 wizhood、NPC、prison、room exit 和输入状态执行命令表 | verb→path→权限→结构化结果表，含拒绝原因 |
| save_object/DBASE_D/autoload 不一致 | save.c:3-23、dbase.c:7-174、dbased.c:154-205、autoload.c:28-87 | 复制存档做 restore/save/重载和缺失模板实验 | 源 hash、目标 hash、字段 diff、丢失/quarantine 清单 |
| 登录修复造成数据变化 | logind.c:164-186、updated.c:36-148 | 测试角色登录前后 snapshot 对比 | before/after、修复事件、可回滚快照 |
| 战斗成长不可重放 | combatd.c:253-817,1187-1690、damage.c:27-524 | 固定 world clock/RNG，重复战斗和奖励 | event sequence、RNG draw、最终 revision 一致 |
| 天气/任务/副本时序 | natured.c:20-185、eventd.c:50-136、fubend.c:34-125、questd.c | 可控 heartbeat/call_out、长时钟和副本生命周期测试 | tick→event→cleanup 序列和资源泄漏报告 |
| AIGW v1 丢事件/旧控制器 | aigateway.h:7-15、aigatewayd.c:529-547,666-770,798-987 | 断线、reconnect、bind replacement、超过 500 事件、超时 | gap/dropped、epoch、command ledger 对账 |
| MCP 结果被文本误导 | AIGW exec 与消息路径 | 使用拒绝、busy、notify_fail、编码异常和未知结果的 contract adapter | status/postcondition/error code，不依赖本地化文本 |
| 重复请求/unknown | command 状态契约 | 同一 command_id 在响应丢失、重连和进程重启后查询/重试 | exactly-once claim 或明确 at-least-once+reconcile |
| 安全/权限/凭据 | config:47-48、master:346-350、securityd.c | 隔离网络、权限矩阵、日志脱敏、凭据轮换演练 | 审计报告、无明文秘密、最小权限与回滚证明 |
| 客户端兼容 | config.hell、AIGW framing、message.c | 实际 GB18030 客户端和 AIGW v1 golden frames | 登录、prompt、消息、命令、事件逐项兼容报告 |

本矩阵只是验证设计，所有“隔离验证”和“通过证据”均未在本次执行。

## 9. 验收缺口与所需证据

- [ ] 全量命令、内容、技能、任务、NPC、物品和动态副本清单；结果要能关联 canonical ID/legacy alias。
- [ ] 旧 login/user、DBASE_D、autoload、物品和房间存档的 round-trip；包括未知字段、缺失模板、重复归属和有损迁移报告。
- [ ] 事件顺序、world clock、RNG seed/stream/draw index 的可重放证据；旧全局 random 路径需明确 non-replayable 范围。
- [ ] 战斗、移动、死亡、经济、奖励、副本、天气/事件和长时间 heartbeat 压力测试；检查 revision、事件 gap、奖励重复和资源泄漏。
- [ ] 既有客户端以及 AIGW v1 的 hello/bind/exec/events/断线兼容；GB18030、prompt、notify_fail 和 status text 不得互相污染。
- [ ] 断线、重连、接管、旧 epoch、重复 command、超时、进程重启和 unknown 对账；证明不会重复攻击、移动或领取奖励。
- [ ] 全量安全审计、明文凭据清理/轮换、token 最小权限、socket 暴露、文件读写和角色权限回归。
- [ ] 实际 FluffOS 编译、启动、长时间 heartbeat、真实测试角色行为、日志、保存/恢复和关闭/恢复流程。
- [ ] 每一条验收证据都要保存命令、输入、文字/结构化输出、退出状态、源码/配置版本和可回滚快照，而不是只记录“通过”。

## 10. 精确源码证据索引

以下索引是本次静态检查使用的路径与行号；它不表示这些路径已经通过 FluffOS 编译或运行：

- 承载：TANGMEN/config.hell:13-16,21,33-47,54-63；TANGMEN/start-64.bat:4-11；TANGMEN/adm/etc/preload:1-30。
- 入口/权限：TANGMEN/adm/single/master.c:10-23,30-38,64-90,120-138,346-350,394-414；TANGMEN/adm/daemons/virtuald.c:13-18；TANGMEN/adm/daemons/securityd.c:341-389,411-520,529-555。
- 命令/动作/消息：TANGMEN/adm/daemons/commandd.c:12-75；TANGMEN/include/command.h:3-11；TANGMEN/feature/command.c:25-175；TANGMEN/feature/action.c:19-107；TANGMEN/feature/message.c:77-177。
- 登录/存档：TANGMEN/adm/daemons/logind.c:70-227,278-428；TANGMEN/clone/user/user.c:112-121,135-159,169-220,329-380；TANGMEN/clone/user/login.c:55-61；TANGMEN/feature/save.c:3-23。
- dbase/迁移：TANGMEN/feature/dbase.c:7-40,104-174；TANGMEN/adm/daemons/dbased.c:39-46,69-139,154-205；TANGMEN/feature/autoload.c:28-87；TANGMEN/feature/itemmake.c:418-460；TANGMEN/adm/single/importer.c:291-344,385-620；TANGMEN/adm/daemons/updated.c:36-148,150-220。
- 内容/副本：TANGMEN/inherit/room/room.c:22-239；TANGMEN/d/city/kedian.c:21-36；TANGMEN/inherit/item/item.c:7-25；TANGMEN/feature/equip.c:41-176；TANGMEN/adm/daemons/fubend.c:34-49,52-125；TANGMEN/adm/daemons/questd.c。
- 战斗/时钟：TANGMEN/adm/daemons/combatd.c:253-318,321-467,632-817,1187-1250,1535-1690,2224-2255；TANGMEN/feature/damage.c:27-143,190-336,338-524；TANGMEN/feature/skill.c:24-170,188-217；TANGMEN/adm/daemons/natured.c:20-185；TANGMEN/adm/daemons/eventd.c:50-136。
- AI/MCP：TANGMEN/include/aigateway.h:7-15；TANGMEN/adm/daemons/aigatewayd.c:1-44,75-153,194-219,380-454,529-547,666-770,798-852,855-987,1057-1130,1137-1331,1335-1483。
- 安全风险：TANGMEN/adm/etc/config:47-48（仅记录明文凭据风险，不记录值）。

## 11. 当前验证状态

**已完成（S1/S2）**

- 完成本地目录静态计数和关键源码路径/行号核对。
- 形成路线比较、唯一权威选择、统一实体/命令/事件/存档契约草案。
- 明确 AIGW v1/MCP 兼容边界、迁移风险、unknown 语义、风险—验证矩阵和验收缺口。
- 明确未读取或修改主工作者占用的 ai/mcp_server.py、ai/mud_client.py、build/lpc/adm/daemons/aistated.c、TANGMEN/adm/daemons/aistated.c 和 tmp/rewrite_transaction_20261119。

**尚未完成（I1/R1）**

- 未实际编译 FluffOS/LPC，未启动或重启游戏，未登录测试角色。
- 未进行真实客户端、战斗、移动、死亡、经济、副本、长 heartbeat、断线/重连/接管或重复请求测试。
- 未证明旧存档 round-trip、事件/RNG 回放、命令 exactly-once、AIGW v1 的真实编码/网络兼容。
- 未执行明文凭据清理/轮换或全量安全审计。

因此，本文件的推荐是基于静态证据的架构决策输入，不是“迁移已完成”或“运行时行为已验证”的声明。

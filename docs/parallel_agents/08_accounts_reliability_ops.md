# 08 — 认证、存档、可靠性与运维审计

**观察日期：** 2026-11-20（Asia/Shanghai）  
**工作面：** 认证/角色与世界存档、版本迁移、定时状态、备份恢复、一致性、脱敏、权限、故障恢复、性能/配置/监控/诊断。  
**执行边界：** 本分工没有改动旧 LPC/Python/配置/存档，没有运行登录、角色修改、恢复、备份、切换或故障注入；账号/存档名与密钥值没有写入报告。只创建本报告和 .\tmp\agent08_reliability_fixture_20261120\ 中的合成验证夹具。

## 结论摘要

- **OBSERVED：** 旧 .\TANGMEN 服务未见运行。11:49:35 曾观测到 .\tmp\isolated_lab_20261119 的隔离实例（PID 26796）监听 0.0.0.0:23300、:23310、:3301；截至 12:11:13 已无 tangmen/fluffos 进程或 3300/3301/23300/23310 监听。隔离实例 data/user 与 data/login 文件计数从 11:52 的各 10 个变为 11:55 的各 12 个；未读取文件内容，变化来源 UNKNOWN。
- **DERIVED：** 旧数据持久化基于 FluffOS save_object/restore_object，玩家登录与角色数据分成 login/user 两份，世界对象另由 dbased 保存；未见这些边界上的统一 schema envelope、事务/WAL、提交序号、每记录校验和或可恢复迁移日志。
- **OBSERVED/DERIVED：** 旧备份代码定时复制整个 /data/，旧恢复指令会先移除当前文件再复制备份；当前仓库备份文件时间只到 2019-02-16，隔离运行实例在观察时没有 backup 目录。文件存在/复制成功不证明对象可恢复。
- **OBSERVED：** 认证路径存在明文 TCP 传送口令的 Python 客户端、旧登录握手内硬编码兼容通道、已注释掉的附加校验分支；adm/etc/config 存在 SMTP 密码配置项（值未读取/未写出）。相关 ACL 显示旧数据/备份/日志/配置以及隔离实例的网关令牌文件继承 Authenticated Users: FullControl。
- **OBSERVED：** 当前存档字段矩阵校验为 182 行、42 个源码文件、0 个静态引用缺失；校验器明示仅静态一致性，runtime migration verified: false。状态分布为 static_proven=174、needs_isolated=7、unknown=1。这些是矩阵标签，不是对真实 .o 已迁移或行为已验证的证明。
- **结论：本分工报告可交付，不阻塞。** 真实存档恢复/转换、角色权限、备份恢复和整体切换仍未被当前证据验收；本分工未执行正式切换；整体目标尚未达到完成判定门槛。

## 证据标记

- **OBSERVED**：本轮对实际当前文件、ACL、进程/端口或命令结果直接观察。
- **DERIVED**：由本轮读取的源码/配置直接推导；不等同于运行时结果。
- **INFERRED**：可供统一重写采用的设计建议。
- **UNKNOWN**：本轮没有证据证明；应保留为未验证状态。

## 1. 当前文件、进程与配置证据

### 1.1 运行状态（OBSERVED）

执行 Get-CimInstance Win32_Process 并按 Name -eq 'tangmen.exe' 核对后：

- PID 26796，映像 .\tmp\isolated_lab_20261119\fluffos64\tangmen.exe，启动时间 2026-11-20 11:49:35，命令行为 config.hell。
- 该进程拥有监听 0.0.0.0:23300、0.0.0.0:23310、0.0.0.0:3301。隔离副本 config.hell:13 配置端口为 23300，副本 include\aigateway.h:8 为 23310。
- 旧目录 .\TANGMEN\config.hell:13 的默认登录端口为 3300；本轮没有找到该默认端口的监听。没有发现映像位于 .\TANGMEN 的服务进程。
- 隔离实例的 data/user 与 data/login 在 11:52:05/06 观察时各为 10 个文件；12:11:13 复查时各为 12 个文件，最新写入分别为 11:55:22、11:55:26。只统计路径/大小/时间，不读取存档内容；计数变化来源 UNKNOWN。隔离实例的 backup 目录当时不存在，此项仅反映观察时文件系统状态。
- 端口监听为 wildcard 地址；**外部网络可达性 UNKNOWN**（未检查防火墙/路由）。AI 网关源码拒绝显式非 loopback 对端，但对空/不可解析地址返回“loopback”分支，且未做跨接口运行测试（隔离副本 adm\daemons\aigatewayd.c:1134-1170）。

命令要点与输出：

Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'tangmen.exe' } | Select-Object ProcessId,ParentProcessId,ExecutablePath,CommandLine,CreationDate
Get-NetTCPConnection -State Listen | Where-Object { $_.OwningProcess -eq 26796 } | Select-Object LocalAddress,LocalPort,OwningProcess

输出：PID 26796，映像为上述隔离副本；监听 0.0.0.0:3301、0.0.0.0:23300、0.0.0.0:23310。12:11:13 复查命令 Get-CimInstance Win32_Process | Where-Object { $_.Name -match (?i)^(tangmen|fluffos).*\.exe$ } 返回 No tangmen/fluffos executable process matched；对 TCP 3300/3301/23300/23310 的监听查询返回 No LISTEN sockets。没有向该实例发送登录或修改请求。

### 1.2 文件级保存与备份现状（OBSERVED）

只看元数据，不读取角色/账号存档内容：

- .\TANGMEN\data：158 文件、17 子目录、约 365,826 字节；data\user 为 6 个 .o（最新 2026-11-19 22:33:19），data\login 为 6 个 .o（最新 2026-11-19 22:18:10）；data\home、data\item 当时为空。
- .\TANGMEN\backup：12,021 文件、829 子目录、约 16,645,257 字节；分日目录的范围止于 2019-02-16，最新文件时间为 2019-02-16。观察到 .o/.c/.rar 文件类型，没有看到校验清单文件。它们是**文件级备份材料**，未作哈希/完整性/旧驱动恢复测试。
- .\TANGMEN\dump 与 temp 当时为空；不代表没有别处备份。
- .\TANGMEN\log 有 132 个文件，合计约 12,891,161 字节；例如 loginip、logins 等文件存在，但本轮不读取其个人数据。
- . 不是 Git 工作树（.\.git 不存在）。没有以 Git diff 证明其他并行改动是否属于同一提交；本轮仅在分配路径新增报告及合成夹具。

### 1.3 配置与 ACL（OBSERVED）

- .\TANGMEN\config.hell:13,21,24,34,54,60,63,71-93,126-127：旧驱动配置端口 3300、心跳间隔 2000ms、日志目录 /log、master /adm/single/master；cleanup 900、swap 0、reset 1200、eval cost 990000000；maximum users 标注为 currently unused。
- .\TANGMEN\adm\etc\config:20 声明 GB 编码，:48 存在 smtp auth password 项；没有读取或记录该值。此配置文件时间为 2016；当前服务是否使用它未知。
- Windows ACL（只记录广义主体，不输出本机用户名）：.\TANGMEN\data、backup、log、adm\etc\config 都有继承的 NT AUTHORITY\Authenticated Users: Allow FullControl；BUILTIN\Users 另有 ReadAndExecute。隔离副本 data 与 log 相同；隔离副本 adm\etc\aigateway.token 也继承 Authenticated Users: FullControl。仓库原 token 文件（只查存在性和 ACL，未读值）有一个非继承的本地用户/组 Read ACE。该 ACL 观察不是 FluffOS euid 检查，二者应分开验收。
- 源码 include\config.h:6 启用 INSTALL_CRASH_SAVE；这只证明当前源码宏值，不证明运行中的二进制是否由该配置构建或崩溃路径已验证。
- TANGMEN\start-64.bat:4-11 按进程名循环启动 tangmen.exe config.hell，进程退出后等待约 9 秒再循环；未见健康就绪探针、崩溃原因分类、退避上限或写入屏障。fluffos64\tangmen.exe 文件存在（5,343,091 字节，2016-04-15），本轮未启动旧目录服务。

## 2. 认证、权限、会话与日志

### 2.1 认证兼容风险

- **OBSERVED/DERIVED** ai\mud_client.py:44-48,192-195,239-261 默认连 127.0.0.1:3300；用普通 socket.create_connection 建立 TCP 后，将 account 与 password 直接拼进 GB18030 凭据字段并 sendall。源码未见 TLS/wrap_socket。静态证据表明该客户端协议本身不加密；是否有未观察到的外部隧道 UNKNOWN；新接口应使用 TLS 或可信私有通道。
- **OBSERVED** TANGMEN\adm\daemons\logind.c:79-100 有旧客户端版本校验与兼容分支，其中包括硬编码可接受值；ai\mud_client.py:50-51 也包含兼容常量。报告不复述常量。主代理需明确裁决旧兼容路径的迁移或撤销；新认证应显式定义兼容映射与停用条件。
- **OBSERVED** logind.c:127-133 中额外 account/password 完整性校验处于注释块；登录仍在 :164-177 从 login 存档取密码校验，:182 以固定 salt 形式生成 crypt 值。真实账户验证器兼容性和升级策略未测试。
- **OBSERVED** logind.c:94 将未通过版本校验的用户输入和挑战串写入 logins；:345 写账号 ID 与 IP 至 loginip。clone\user\login.c:18-27 记录连接 IP。值未读取。adm\simul_efun\file.c:23 通用记录路径会记录角色名/ID 与文本；master.c:55-62 崩溃日志还会格式化对象上下文。没有一套全局、结构化、字段级的脱敏策略。
- **INFERRED** 新认证需区分 account 与 character 主体，客户端通过安全传输或短寿命凭据完成认证；授权绑定服务端 actor、角色、会话、权限集合与撤销版本。密码验证迁移必须在隔离旧驱动上用合成凭证验证，不导出/反解现有密码哈希。

### 2.2 权限边界

- **OBSERVED/DERIVED** TANGMEN\adm\single\master.c:338-414 将 euid、读写委托给 securityd；securityd.c:411-440,529-555,649-659,679-710 有读写规则、保存文件限制、seteuid 与 grant 检查；cmds\arch\restore.c:25-31 要求 (arch) grant；cmds\wiz\status.c:37-38 要求 (wizard) grant。
- **DERIVED** 如果 SECURITY_D 未加载，master 对写返回拒绝、读返回允许（master.c:396-414）；运行时是否加载/拒绝路径未知。
- **OBSERVED** securityd.c:427-436 对日志目录写入和玩家 save_object 做特别处理，存档路径按 query_save_file() 匹配；代码层规则与 Windows ACL 是两层控制，当前宽 ACL 仍允许本机已认证主体直接读写文件。
- **INFERRED** 统一 ACL 需要按 account/character/world/admin/service 和 read/write/restore/migrate 逐操作授权；管理恢复、跨角色查询、批量导出与密钥读取应分离，不让公共 actor 继承 root。OS ACL 应给专用服务账户最小必要读写，迁移/备份账户只读旧源并只写隔离目标。

### 2.3 会话与事件恢复

- **OBSERVED/DERIVED** ai\mcp_server.py:358-379,382-407,506-531,546-605 每个 MCP Session 在内存持有 login/gateway/account/char、事件列表和 cursor；close 或 gateway boot 变化会清缓冲/要求显式重绑。ai\mud_client.py:501-509 的连接/绑定锁是单进程内锁。
- **OBSERVED/DERIVED** build\lpc\adm\daemons\aigatewayd.c:25-44,114-153 的 session、绑定、事件队列、序号与 boot id 都是静态内存映射；启动时重新初始化。include\aigateway.h:13-15 定义事件上限 500。网关令牌从配置文件读取并逐请求比对（:75-83,1243-1247）。隔离副本源码 :1134-1170 明确拒绝显式非 loopback 连接，但运行中的 0.0.0.0 bind 与真实防火墙效果分开核实。
- **OBSERVED/DERIVED** ai\goal_loop.py:140-189,285-310 的默认 MemoryLedger 只提供进程内锁与内存 entry；文档明确非崩溃安全、非跨进程租约。操作协调器将未知/超时/事件缺口停在 unknown（:269-277,580-610），这是状态语义而非持久化账本。
- **INFERRED** 登录/控制 session、角色绑定、事件 journal、操作幂等账本和角色保存必须拆成不同接口；用持久 session_id + actor_id + character_id + epoch，服务器重启后按 event high-water mark 与角色 revision reconcile，旧缓存仅作提示，不驱动状态写入或重发。

## 3. 保存、时间、备份、恢复与版本迁移

### 3.1 当前保存层

- **OBSERVED/DERIVED** TANGMEN\clone\user\login.c:55-61 以账号首字符分片写 DATA_DIR/login/...；clone\user\user.c:112-121 以 euid 写 DATA_DIR/user/...。feature\save.c:3-22 最终调用 save_object(file)/restore_object(file)，存档扩展名为 .o。这说明账号身份和角色身份映射需拆开管理；路径只说明物理分区，账号是否多角色仍需规则与数据核验。
- **OBSERVED/DERIVED** user.c:135-158 在 save 前保存 autoload 与 sec_id 后调用 ::save()；:161-197 当前恢复后完整性校验块被注释，随后清除 user_cracked 并恢复 ID。:139-141 的 user_cracked 分支会跳过写入却返回 1；本轮没有验证其是否可达。dbased.c:17-46,69-98,132-140 维护世界/对象 save_dbase 并定期通知存盘对象保存。源码没有给该对象保存 envelope 中的 schema version/commit id。
- **UNKNOWN** FluffOS save_object 的写原子性、磁盘故障返回、文件锁、并发写排序、掉电 fsync、版本兼容以及 partial write 行为；本轮未加载旧服务或做崩溃注入。

### 3.2 定时与断线

- **OBSERVED/DERIVED** user.c:199-261 用 time() - last_age_set 更新 mud_age，delta 最大 100，并递减 time_to_leave；setup() 在 :263-279 重置 last_age_set 并恢复 autoload/doing。:329-368 的 net_dead 停止部分 heartbeat、保存 link 的 last_on/last_from、排定 user_dump；:370-381 reconnect 重启 heartbeat 并移除 dump callout。
- **OBSERVED** config.hell:21 心跳间隔为 2000ms。dbased.c:44-46,132-139 注释说“每 15 分钟”，实际调度参数是 100–129 heartbeat；在未核实驱动 set_heart_beat 语义与运行日志前，有效时间仍未知。昼夜/时区、离线期间年龄、callout 持久化/重放与断线时 pending 动作的恢复策略均 **UNKNOWN**。
- **INFERRED** 新世界时间应使用明确 game_tick/clock_epoch，定时状态持久为 event_id + due_game_tick + owner + expected_revision + retry_policy；触发、取消、重排、完成均为事务事件；重启时列出 overdue、已完成和无效任务，按唯一事件 ID 对账；wall clock 跳变与奖励/扣款次数分别核对，所有执行受唯一事件 ID 控制。

### 3.3 备份与恢复

- **OBSERVED/DERIVED** backupd.c:9,21-27,60-93,137-168,170-209,225-281 设计为 05:50/05:59/06:00 的准备与备份、保留约七日、调用 copy_dir(DATA_DIR,bkdir)；会删除同名备份目录后再复制；代码主要以文件计数/文件存在反馈，没有逐文件清单、哈希、完整性闭环或 restore smoke。实际近期自动备份是否跑过 UNKNOWN；当前旧备份内容止于 2019，代码计划与当前备份事实分开记录，实际最近备份运行状态 UNKNOWN。
- **OBSERVED/DERIVED** cmds\arch\restore.c:25-32,66-82,85-150,154-224 先校验权限/避开备份中状态，确认 login/user 两文件存在；若当前档案存在，会在 temp 为空时复制一份，再删除当前文件、复制选中备份，并只检查目标文件存在。在线玩家随后 ob->restore()、清理/重设对象；离线会尝试加载。失败可能发生在当前文件删除之后，且未证明两份文件构成原子提交。该指令能清除特定关系/余额字段（:278-286），属于需审计批准的业务操作。**本轮没有运行该命令。**
- **OBSERVED/DERIVED** include\config.h:6 开启 crash-save 宏；adm\single\master.c:43-92 崩溃路径在宏启用时将在线玩家当前 login/user 文件复制到 dump 后再 ob->save()。旧 dump 当前为空不证明历史执行情况；隔离副本是否按该宏构建也 UNKNOWN。
- **INFERRED** 新备份对象为一致性快照：snapshot_id/schema_version/world_revision/event_high_watermark/record_count/bytes/hash/created_at/retention 清单；每分区生成不可变版本、写完校验再原子发布。恢复先落到隔离目录，逐条校验签名/哈希/外键/字段覆盖，运行恢复后不变量，再切新副本。恢复演练必须在加入新进度后重做；验证从快照恢复并重放高水位之后的事件后，玩家新进度也保留，再执行回滚路径。若新数据到旧结构的转换仍未验证，回滚结果标记为未完成并保留新事件。

### 3.4 迁移与一致性

- **OBSERVED** tools\verify_save_field_matrix.py --check 返回 PASS：182 行、42 源文件、缺失/不可读 0、唯一 key 182、敏感模式命中 0、错误 0；并写明 static consistency only: true、runtime migration verified: false。源码路径校验会排除 data 等运行时存档目录（:418-445），而读取旧源码按 GB18030 严格解码（:486-506），因此该检查没有解码真实 .o。
- **OBSERVED** 当前矩阵状态计数：static_proven=174、needs_isolated=7、unknown=1；范围 account=8、character=174。user_accepted_rule_difference 当前记录 yes=165/no=17；这些 CSV 当前值不构成逐项用户批准或正式规则差异决定的证据。
- **INFERRED** 在只读副本上先生成 byte-level manifest（路径脱敏 ID、长度、mtime、SHA-256、源快照 id），由对应 FluffOS 旧驱动只读解码到中间记录，再作 UTF-8/新语言转换。每个字段记录 legacy_path/key/presence/type/value_hash/source_revision/mapping_rule/status/unknown_reason；unknown/malformed/duplicate/out-of-range 进入隔离报告，不默认、不丢弃、不回写源。双读比对身份、物品/技能/任务引用、资源、时间、session 外状态与关系约束；只在临时恢复目录做 round-trip。
- **INFERRED** 写入一致性以持久事务和后置条件对账为准，不以单次命令声称 exactly once；用原子 revision/CAS + durable event/idempotency ledger + 后置条件查询关联事务。ACK 仅表示受理；记录状态至少区分 rejected/accepted/running/completed/failed/unknown，completed 要经权威持久状态证明。

## 4. 运维诊断、日志与性能

- **OBSERVED/DERIVED** cmds\wiz\status.c:37-78 仅 wizard grant 可执行，输出 mud_status、heartbeat 对象数与可选对象详情；没有在本轮发现按 revision/延迟/队列深度/保存错误/备份校验统计的统一指标。start-64.bat:4-11 是进程名轮询 watchdog，不是健康探针。
- **OBSERVED** 旧配置的 maximum users : 200 明确标注 unused；运行时无性能基准、并发登录测量、磁盘错误/延迟指标或恢复时间测试。backupd 代码注释说备份时游戏会停滞，但当前影响范围与时长未知。
- **DERIVED** aigatewayd.c:48-70 日志函数仅删 CR/LF/边缘空格；当前调用有固定状态消息，也有 peer IP 和 bad-token 事件。goal_loop.py:269-277 对常见 token/password/secret/authorization=... 字样作长度限制和正则遮盖，是启发式，不足以证明其它日志路径无泄露。
- **INFERRED** 结构化日志采用 allowlist 字段（trace/request/op/status/reason/latency/revision）；默认以不可逆 actor tag 代替 account、IP、角色名与任意玩家文本；凭证、消息体、完整查询、存档内容一律禁止，必要诊断仅在脱敏隔离导出；分别定义留存、访问审计与删改权限。关键指标：login/reconnect 成败与耗时、保存/事务提交/冲突/unknown 数、事件 gap/drop、迁移差异、备份校验与 restore RTO/RPO、磁盘空间/写入错误、心跳延迟、线程/连接/队列上限。

## 5. 统一契约建议（INFERRED，可供整体重写集成）

1. **身份与授权**：AccountId、CharacterId、WorldEntityId 独立稳定；账号可绑定一或多角色的基数由主代理定；Principal{account_id,character_id,session_id,actor_kind,roles,permission_version} 每次命令由服务端验签/查权。
2. **存档 envelope**：schema_version/entity_type/entity_id/revision/world_revision/content_version/updated_game_tick/payload/unknown_fields/last_event_id/checksum；精确保留字段 presence、原始类型与 unknown 字段，不把 absent 合并为 default。
3. **事务与事件**：operation_id/idempotency_key/actor_id/expected_revision/action/status/authoritative_receipt/commit_revision/event_seq；角色/世界资源变更与领域事件在单个权威事务内提交。重发先查账本与后置条件；超时返回 unknown 并 reconcile，不重新扣费/移动/发奖。
4. **定时状态**：ScheduledEvent{event_id,owner_id,due_game_tick,expected_revision,kind,payload_version,status}；触发、取消、重排、完成均为事务事件；重启对账不重复执行。
5. **备份/迁移/恢复**：只读源 manifest、迁移批次与字段级差异报告不可覆盖；backup generation 不可变且逐文件校验；恢复先 staging、再核对 cross-reference 和 count，期间写屏障/最终高水位明确；回滚有 replay/compatibility bridge 保留新进度。
6. **日志/管理接口**：权限矩阵包含操作、主体、字段敏感级、批准/审计；读操作与恢复/迁移/回滚分离；所有敏感值默认不返回；诊断命令只读且报告 revision/time 与数据来源。

## 6. 验证矩阵（当前执行状态与整体门槛）

| 维度 | 隔离测试必须覆盖 | 当前证据 |
|---|---|---|
| 规则/存档 | presence/type/unknown/旧字段依赖、角色/账号关联、计数和约束、时间边界、资源守恒、授权拒绝 | 只跑静态矩阵工具及其合成测试；未读真实 .o、未运行旧规则 |
| 集成 | 登录→绑定角色→保存→重启→读取同 revision；真人与 AI 同规则、相同权限与结果 | 未做登录/角色操作；只观察本地进程与端口 |
| 真实服务（隔离） | 新建/已有账号、错误凭证、被禁角色、重连/接管、超时及命令后置条件 | 未执行账号尝试，避免触发创建/修改/锁定；角色行为结果未知 |
| 故障注入 | 写前/写后崩溃、磁盘满/只读、部分文件、事件缺口、重复请求、并发 revision 冲突、重连、时钟跳变、备份中断/损坏 | 未注入；作为必需验收项 |
| 迁移 | 旧驱动只读解码；所有字段统计；编码损坏、重复 ID、unknown、关系断裂隔离；迁移再次运行幂等且源文件哈希保持原样 | 只有 182 字段静态矩阵；校验器明确 runtime=false |
| 备份/恢复/回滚 | 完整快照 manifest 校验；用新进度更新快照；恢复后验证数据；切换前停写/提交水位；故障回滚保留新事件 | 未创建产品备份、未 restore、未切换；旧现存 backup 本轮未验真 |
| AI/真人/权限 | 同一权威事件、角色授权隔离、角色切换、越权管理、审计脱敏 | 仅 Python 单测覆盖客户端事件/路由，不涵盖全链路真实身份或服务端持久存档 |
| 性能/监控 | 并发写/登录、恢复耗时、队列/心跳上限、磁盘压力、报警和 runbook | 无实测；status 与配置静态检查不足以验收 |

### 本轮实际执行命令

解释器变量：$py='<HOME>\AppData\Local\hermes\tools\python-3.14.7+20260901-win32-x64\python.exe'。

1. & $py '.\tools\verify_save_field_matrix.py' --check; $matrixExit=$LASTEXITCODE  
   输出：PASS；182 rows / 42 source files / 0 missing-or-unreadable / 182 unique keys / 0 errors；static consistency only: true、runtime migration verified: false；退出码 0。
2. $env:PYTHONDONTWRITEBYTECODE='1'; Push-Location '.'; & $py -m pytest -q -p no:cacheprovider 'tools/tests/test_verify_save_field_matrix.py' 'ai/tests/test_event_reliability.py' 'ai/tests/test_gateway_routing.py' 'ai/tests/test_mcp_protocol.py'; $pytestExit=$LASTEXITCODE; Pop-Location  
   输出 No module named pytest，退出码 1。随后运行标准库测试：  
   & $py -m unittest -v tools.tests.test_verify_save_field_matrix ai.tests.test_event_reliability ai.tests.test_gateway_routing ai.tests.test_mcp_protocol; $unitExit=$LASTEXITCODE  
   输出 Ran 48 tests in 1.211s、OK (skipped=1)，退出码 0。skip 为本机不支持 symlink 创建。
3. 仅在合成 fixture 上执行 baseline/modified/rollback 夹具测试，逐项命令、literal 输出、SHA-256 与退出码见 .\tmp\agent08_reliability_fixture_20261120\VERIFICATION.txt；这不是旧游戏的迁移/恢复证据。

## 7. 风险、未知与需主代理裁决

### 风险排序（DERIVED/INFERRED）

- **高：** 旧登录口令通过未加密客户端 TCP 发送；旧握手兼容分支含硬编码值；敏感配置项与隔离网关 token 文件 ACL 过宽。
- **高：** 恢复先删除当前文件再覆盖，成功判据只有文件存在；没有原子快照/校验/字段级回滚保证。新服务恢复流程应独立实现并采用 staging 校验。
- **高：** 真实 .o 完整性/迁移未知；目前矩阵中 7 条需要隔离、1 条 unknown，165 个 yes 规则差异标签没有独立审批证明。
- **中：** 日志包含账号 ID、IP、失败输入或任意文本路径；无统一脱敏和留存/访问审计证据。
- **中：** 文件系统继承权限对 Authenticated Users 开放 FullControl；AI gateway wildcard bind 与 app-level loopback 规则、未知地址容忍、host firewall 需组合测试。
- **中：** save_object 返回和 crash/备份时序、跨对象原子性、超时后写入结果、定时事件 restart 语义未验证；MCP 默认账本是内存态。
- **中：** watchdog 只看进程名，无 readiness/backoff/write-fence；用户数上限配置标注 unused；性能和 restore RTO/RPO 无基准。

### UNKNOWN（本轮未证实）

1. 实际旧服务是否曾写出所有当前文件；旧目录中 6 个 user 档与 6 个 login 档是否来自一个一致快照；真实角色/世界字段、损坏率、引用完整率、账号/角色基数。
2. 实际运行 FluffOS/隔离实例是否加载安全 daemon、valid_read/write 和 grant 配置；AI loopback peer 识别、TLS/防火墙、所有网卡可达性。
3. save_object 崩溃一致性、原子性、磁盘满行为；备份 copy 的失败返回、时区/DST/时钟跳变、每次备份内容是否完整；restore 对两文件中途崩溃的后果。
4. INSTALL_CRASH_SAVE 是否进入当前运行二进制；dump 何时清理、异地备份/密钥轮换/留存周期与 RPO/RTO。
5. 口令 hash 兼容率、硬编码兼容路径的外部实际依赖、SMTP 凭据有效性；验证计划覆盖完整角色/授权矩阵。
6. timer/callout、离线时间、正在进行的任务、事件 drop/gap 后恢复与并发写的真实行为；MemoryLedger 仅静态接口/单测，不支持 crash-safe exactly-once。
7. 真实迁移读写、异常 quarantining、恢复验证以及包含新进度的回滚演练均未执行。

### 跨域裁决点（需主代理整合，不在本分工改动）

- 新 ID 与旧 id/euid、登录档案、玩家角色名映射如何保持兼容；账号多角色是否支持，哪个主体为权威。
- 对硬编码登录兼容路径、旧口令 verifier、GM/admin grant 与玩家 AI 权限，选择迁移策略与明确淘汰时间；兼容策略保持权限不增宽。
- 165 条 CSV 标记为 yes 的差异谁批准、差异是否仍有效；7+1 未定字段如何分类；任何默认/丢弃/余额清理都需可审计裁决。
- 离线时间是否推进、每日备份/周期任务的游戏时钟定义、断线/重连时 pending 动作与过期任务是否执行。
- 新存储的事务/事件 journal 是否同时包含账户、角色、房间、物品、NPC、任务、货币及延迟事件；旧备份如何与新事务高水位对接，确保回滚保留所有新进度。
- 服务账户与 operator 的 NTFS 权限、token/SMTP secret 轮换与托管、玩家日志/网络标识的留存、遮盖及管理员可见范围。

## 8. 下一步可执行动作（不等于已实施）

1. 由主代理先冻结只读证据快照并产出脱敏 manifest；核对 backup 文件树与 data 的时间边界/数量/hash，不读取/发布凭证值。
2. 在**独立副本**用旧 FluffOS 逐批只读恢复 account/login/user/world 数据，记录 field presence/type/unknown/ID/reference 差异；操作限定在新的独立副本，当前隔离进程与源存档保持不变。
3. 明确矩阵 needs_isolated=7、unknown=1 及 165 个规则差异标签的责任人与证据，不把矩阵状态当批准。
4. 统一身份、存档 envelope、expected_revision、event high-water mark、持久幂等 ledger、定时事件、restore manifest 与错误状态契约。
5. 在副本跑 规则/集成/权限/脱敏/写失败/并发/断线/重复/事件缺口/重启/恢复/回滚/容量全套矩阵；记录 literal 输出与 seed/快照哈希。
6. 按主代理统一停写流程先做最终一致快照并确认所有请求终结或已知状态，再切隔离新实例；不执行生产切换。本分工未触发切换。
7. 提升整体完成门槛：全字段/全实体有来源和目标归属；unknown=0 或有人工处理闭环；原始文件 hash 不变；迁移 count/关系/业务不变量无未解释差异；AI/真人同权限、同权威后置条件；所有关键故障注入可恢复；备份可恢复并保留新进度回滚；密钥/ACL/日志审计闭合；全量查漏与性能/容量目标通过。否则标记为部分完成，不声称全量或 exactly-once。

## 可交付给主代理的结论

**可交付：** 本轮已确认旧存档/API/备份设计和当前隔离进程的文件、ACL、监听端口边界；提供了可集成的身份/事务/迁移/备份/恢复/日志/监控建议与完整验证矩阵。**当前未覆盖：** 真实 .o 迁移、真实角色恢复、定时运行、AI+真人全链路、故障注入、备份验真、含新进度回滚均未执行。分工本身不阻塞；整体重写只有在上述全量门槛通过后才可验收。

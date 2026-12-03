# TANGMEN 统一权威系统契约与整体集成架构

- **对象**：.\TANGMEN（FluffOS/LPC，原始源码按 GB18030）
- **适配与构建**：.\ai（Python AI/MCP）、.\build（UTF-8 overlay 与构建脚本）
- **文档性质**：统一契约与集成设计输入；不是运行时验收、迁移完成或正式切换批准
- **日期**：2026-11-20（现场状态可能变化，实施前必须重新读取文件、配置、进程和监听器）
- **整体方向**：参考旧源码、内容和隔离行为，把世界/角色、动作权限、战斗成长、内容交互、物品经济、玩家/AI 控制、账号存档、可靠性运维和全量兼容作为一个整体并行重写、统一集成和交付。依赖顺序只用于协调，不构成分阶段产品路线。

> **当前结论**：本契约解决“由谁写、写什么、如何证明、如何恢复”的跨域边界，但不宣称任何关键域已经整体重写完成。当前证据仍以静态源码和离线 fixture 为主，动态 FluffOS、真实客户端、完整存档 round-trip、全量内容可达性和生产切换均未闭环。

## 0. 不可退让的设计原则

1. **唯一在线写入权威**：在完成可证明的 authority lease 切换前，在线 Character、Room、Item、NPC、战斗、任务和经济状态只能由一个规则运行时写入。当前兼容期由 FluffOS/LPC 承担该角色；旁路组件只能读、发出有契约的命令或接收事件。禁止 LPC 与旁路服务双写。
2. **真人与 AI 同规则**：玩家客户端、MCP、管理面板和 AI 都转换为同一种 command envelope，经过同一权限、前置、事务和后置条件；AI 不获得绕过游戏规则的第二套接口。
3. **接受不等于完成**：transport accepted 只说明请求进入权威边界；executing 表示已进入可关联的延迟流程；completed 必须有 action/command correlation、权威 revision 或事件和专属后置条件。响应丢失、超时、断线、进程重启或事件缺口一律先标 unknown/uncertain，不盲目重放非幂等命令。
4. **稳定身份与别名分离**：显示名、LPC 路径、文件名、网络 session 和控制器 epoch 都不是稳定实体 ID。旧路径通过版本化 alias registry 映射到 canonical ID，冲突、缺失和重映射进入 quarantine。
5. **时间和随机性显式化**：新路径命令、延迟效果和奖励必须带 world_tick、时钟版本和 RNG stream/draw index；旧的 heartbeat/call_out/time()/global random 路径在没有仪器化前标为 non-replayable。
6. **持久化可核对、可回滚**：原始字节快照永不覆盖；每个聚合带 schema/version、checksum、generation 和 migration history。回滚必须保留新进度并可重放/对账，不能仅把旧服务器切回而丢弃新写入。
7. **证据分层**：S（源码静态）、O（只读扫描）、F（离线 fixture/单元测试）、I（隔离 FluffOS/测试角色）、R（真实服务/客户端）分开记录。S/O/F 不能升级为 I/R。
8. **兼容优先但不复刻已证实缺陷**：保留旧内容、存档、客户端 framing、GB18030 和可达玩法；对已证明“命令返回成功但目标未发生”、奖励重复、事件丢失等缺陷按可追踪 ADR 改进，不凭猜测删除不理解的内容。
9. **最小权限和脱敏**：动作权限依据 authority principal、角色状态、房间/目标和文件策略共同决定；日志只记录可审计的 redacted identity，不记录密码、令牌或支付敏感值。
10. **统一交付而非小切片**：所有关键工作面同时展开并在同一版本集成；任何单一路径、局部单测或历史报告都不能替代整体验收。

## 1. 当前证据与边界（实施前需复核）

### 1.1 已核对的静态事实

| 主题 | 当前证据（源码/报告） | 契约影响 |
|---|---|---|
| FluffOS 承载 | TANGMEN/config.hell:13-16、21、33-63；start-64.bat:4-11 | 端口、heartbeat、master/preload、reset/swap 和外层守护都是兼容面 |
| 命令与权限 | adm/daemons/commandd.c:12-75、feature/command.c:25-175、feature/action.c:19-107 | 命令发现取决于目录搜索、room exit、busy、prison、NPC 和输入状态 |
| 保存 | feature/save.c:3-23、clone/user/user.c:112-220、feature/dbase.c:7-174、adm/daemons/dbased.c:39-205 | save_object、DBASE_D、autoload、物品和登录文件不是一个已证明的原子 schema |
| 内容对象 | inherit/room/room.c:22-239、feature/itemmake.c:418-460、adm/daemons/questd.c、adm/daemons/fubend.c:34-125 | reset、clone/new、call_out、动态副本和门禁需要 runtime 证据 |
| 战斗/成长/时钟 | adm/daemons/combatd.c:253-817、1187-1690；feature/damage.c:27-524；natured.c:20-185；eventd.c:50-136 | 全局 random、heartbeat 和延迟回调尚未成为可重放流 |
| AIGW | include/aigateway.h:7-15、adm/daemons/aigatewayd.c:1-44、529-547、666-987、1057-1483 | v1 有 GB18030 framing、session/epoch、500 条内存事件队列；不是 durable ledger |
| 安全/运维 | master.c:64-90、346-350、394-414；adm/etc/config:47-48 | socket/file 权限、崩溃保存和凭据风险需要独立回归 |

静态规模（来自 architecture_evidence.md）包括 d 源文件 5,419、cmds 327、clone 731、kungfu/skill 851、daemon 139；content_inventory.md 的只读扫描包括房间标记源 3,570、静态出口 7,621、动态/未知出口 165、NPC 1,892、call_out 957、heartbeat 149、random() 3,784。数量仅说明盘点范围，不说明运行时可达或重写完成。

### 1.2 当前动态边界

现场复核时无可用 TANGMEN/FluffOS 进程，3300/3310/23300/23310 无监听；因此本设计不把历史隔离服务运行记录当作当前服务证明。现有离线结果（AI 125 tests、build 22 tests/1 skipped、tools 22 tests/1 skipped、save matrix 182 行静态检查）只证明各自 fixture 范围，不能证明 LPC 权威、真实客户端、完整内容或存档迁移。

### 1.3 现有局部修复的定位

gateway fail-closed、growth cap、death-event reason、build recovery、payment callback/user_id validation 等变更属于窄补丁。它们可作为契约约束和回归输入，但不能升级为相应整域已完成；支付账本、LPC request/action correlation、durable event replay、动态内容、真实存档 round-trip 仍是缺口。

## 2. 目标拓扑与边界

### 2.1 逻辑组件

1. **Legacy Rule Runtime（当前 FluffOS/LPC）**：在 authority lease 持有期间执行规则、对象生命周期、命令、战斗、任务、经济和 save/restore。
2. **Canonical Contract Layer**：定义 ID、command、query、event、revision、schema、错误和后置条件；初期可以在 LPC adapter 和 Python adapter 两侧实现，不拥有第二份在线状态。
3. **Authority Adapter**：把 canonical command 转成受控 LPC action，保留 action_id/command_id、lease_epoch、deadline、precondition snapshot 和 correlation。Adapter 不直接修改角色字段。
4. **Read/Observation Projection**：输出带 revision/world_tick/source 的快照和动作发现；缺字段保留 unknown，不用空列表、0 或自然语言推断。
5. **Durable Outbox/Ledger**：权威写路径提交的命令记录和事件记录。AIGW v1 的 500 条内存队列只能是传输缓存，不能替代此组件。
6. **Persistence/Migration Service**：对 login/user、DBASE_D、autoload、物品和全局 daemon 做只读解析、canonical envelope、quarantine、checksum 和恢复；切换前保留原始字节。
7. **Human/AI/MCP/Client Adapters**：人类客户端、旧 AIGW v1、MCP、管理工具都投影为同一 command/query 契约；旧字段只做兼容映射。
8. **Operations/Audit**：健康状态、指标、redacted audit、recovery state、诊断和回滚编排；运维命令也经过 principal 和审计。

### 2.2 写路径（逻辑顺序）

1. Adapter 生成 command_id、idempotency_key、actor principal、subject canonical ID、lease_epoch 和 expected revision。
2. Authority 验证 schema、权限、前置条件和输入边界；拒绝返回 precondition_rejected，不产生副作用。
3. Ledger 以 (authority_id, subject_id, idempotency_key) 去重；同 key 只复用原状态，不以新 request_id 重放。
4. 规则运行时在单一事务边界内执行；跨对象副作用通过 outbox/补偿记录，不能假装分布式 exactly-once。
5. Authority 产生 accepted/executing/failed/completed/unknown 的状态变更、revision 和 audit event。
6. Adapter 先返回 transport/result envelope，再通过查询、事件或快照对账；缺事件或重启时保持 unknown 并触发 reconcile。
7. Projection 只读提交后的状态，不反向写规则状态；人工接管按新 lease_epoch 绑定。

### 2.3 读路径

所有 query 都声明 source、observed_at/world_tick、aggregate_revision、event_cursor、field_presence 和 stale_after。超过 freshness 窗口、存在 event gap、schema 不兼容或 source 非 authority 时，结果可展示但不得作为完成证明。

## 3. Canonical ID、实体与版本

### 3.1 ID 规则

canonical_id 采用不可变 opaque ID，推荐 tm:<entity_type>:<random/sequence> 形式；具体生成器由实现评审决定。entity_type 限定为 character、account、room、item、npc、skill、quest、economy_account、instance、command、event、snapshot。ID 不复用显示名、LPC 路径或时间戳。

alias_registry 每条记录至少包含：

- canonical_id、entity_type、legacy_key（路径/旧数字 ID/显示别名）
- registry_version、valid_from、valid_to、resolution_status
- source_path/source_hash、collision_group、owner/reference policy
- migration_batch、last_verified_at、evidence_level

冲突、重复、无法解析或动态生成 ID 不自动覆盖；进入 quarantine 并阻止写入受影响聚合。

### 3.2 聚合与引用图

Character 聚合拥有身份、在线/控制器 lease、位置、属性、技能、任务、货币引用和持久临时状态；Room 聚合拥有出口/门禁定义和实例生命周期；Item 聚合拥有模板、数量、所有权/容器/装备关系；NPC/Quest/Skill/Instance 分别拥有其规则状态。跨聚合引用只存 canonical_id + observed_revision，不能把对象指针或文件路径当永久引用。

每个聚合必须有 monotonic revision 和 invariant_status。revision 变化而无对应 command/event 进入 quarantine；owner/container/room 循环、重复所有权、负数量、非法货币和不存在模板都是 invariant violation。

### 3.3 通用 envelope

请求、响应和事件都带以下公共字段（不要求旧客户端一次性看到全部字段）：

- schema_version、message_id、type、encoding、source、created_at
- command_id、idempotency_key、causation_id、correlation_id
- actor（principal_type、principal_id、lease_epoch）、subject（entity_type、canonical_id）
- expected_revision、world_tick、deadline、result_state
- payload、errors、postconditions、redaction_class

字段新增采用只追加和版本协商；不重解释 AIGW v1 的 v/seq/type/ts/ok。

## 4. 各领域权威契约

下表中的 owned state 表示唯一写入责任；command 是允许的变更入口；query 是只读观察；event 是提交后事实。每项都必须在统一 envelope 中携带 command_id、subject、revision 和 world_tick。

### 4.1 世界与角色

- **Owned state**：account/character identity、birth/online/netdead/quit/death 状态、room/instance 位置、vitals、属性、控制器 lease、出生/复活策略、持久定时状态。
- **Commands**：register、authenticate、birth、enter_world、move、disconnect、reconnect、takeover、die、revive、quit、save。
- **Queries**：character snapshot、room/exit/door observation、controller lease、vitals、spawn/revive eligibility。
- **Events**：character.registered/authenticated/entered/moved/disconnected/reconnected/died/revived/saved/quit、controller.bound/replaced。
- **Invariants**：同一 character 至多一个有效 lease_epoch；online 角色必须有合法 room/instance；death/revive 状态与位置、战斗和资源一致；位置变更必须有唯一 command correlation；退出前 busy/killer/战斗等阻断不能被 adapter 绕过。
- **Retry**：move/quit/revive 结果 unknown 时只 query/reconcile；reconnect/takeover 使用新 epoch，不重发旧非幂等命令。

### 4.2 动作与权限

- **Owned state**：命令注册/alias、角色/房间/目标权限、busy/interruption、precondition evaluation、action ledger、input/edit mode。
- **Commands**：discover_actions、diagnose、execute、cancel、interrupt、reconcile。
- **Queries**：可见命令、前置检查（逐项含 known/blocked/unknown）、busy、目标能力、最近 action 状态。
- **Events**：action.accepted/executing/completed/failed/unknown、precondition.rejected、action.cancelled/interrupted、permission.denied。
- **Invariants**：缺少权威前置字段不默认为可执行；accepted 不得升级 completed；pending action 不得被无关联目标谓词越过；event gap 阻止完成；旧 epoch 命令拒绝。
- **Retry**：idempotent query/reconcile 可重试；攻击、移动、奖励领取、交易、装备、退出等 unknown 只允许相同 command_id 对账，禁止生成新 key。

### 4.3 战斗与成长

- **Owned state**：combat session、target/attacker relation、vitals/wound/unconscious/death、技能和 learned/experience/potential、resource recovery、delayed effects、reward claim。
- **Commands**：attack、defend、cast、practice、study、recover、apply_effect、resolve_tick、claim_reward。
- **Queries**：combat snapshot、skill cap/teacher/conditions、pending effects、reward ledger、death/revive eligibility。
- **Events**：combat.started/round_resolved/ended、damage.applied、effect.scheduled/applied/expired、character.unconscious/died/revived、skill.changed/capped/penalized、reward.granted.
- **Invariants**：伤害、资源、技能、奖励和死亡状态在同一权威顺序下结算；延迟效果带 schedule_id、due_tick 和 owner；一条 reward claim 只能发放一次；death reason 在奖励/事件清理前固定；cap 的非正上限语义在 study/AFK/教师/书籍入口一致。
- **Retry**：心跳/延迟事件按 schedule_id 去重；死亡或奖励 unknown 先读 ledger/event，再决定补偿，不重发攻击或奖励。

### 4.4 内容与交互

- **Owned state**：room graph、door/gate condition、NPC/dialogue/shop、quest graph、fuben instance、activity/timer/random trigger、content registry。
- **Commands**：talk/ask、accept/advance/complete quest、open/enter/leave gate、spawn/reset/cleanup instance（受运维 principal 限制）、shop buy/sell、trigger event。
- **Queries**：room/exit discover、NPC capability/dialogue topics、quest state/requirements、shop inventory/price、instance lifecycle。
- **Events**：room.loaded/reset、npc.spawned/despawned、door.opened/blocked、dialogue.progressed、quest.started/progressed/completed、instance.created/cleaned、activity.triggered。
- **Invariants**：动态出口、继承、clone/load/call_other、门禁和权限必须有可追踪 source/registry 记录；任务奖励与经济账本共享 claim id；实例退出和 cleanup 不遗留角色/物品引用。
- **Retry**：随机/动态目标 unknown 时不猜路径；gate/quest rejected 先补充缺失观察；timer 事件按 event_id/schedule_id 对账，不能重复触发奖励。

### 4.5 物品与经济

- **Owned state**：item template/instance、数量、owner/container/equipment、耐久、货币账户、库存、商店、交易/拍卖/寄售、掉落和支付账本。
- **Commands**：create/move/split/merge/destroy/equip/unequip、buy/sell/trade/claim_drop、credit/debit/refund、payment_callback。
- **Queries**：inventory/equipment、item ownership graph、balance、price/stock、order/payment status、pending compensation。
- **Events**：item.created/moved/equipped/destroyed/quarantined、balance.debited/credited/refunded、trade.accepted/completed/failed、order.received/credited/reconciled。
- **Invariants**：item 只能有一个 owner/container；数量、重量、耐久和货币非负且有界；扣款与交付必须在同一事务或可证明补偿状态；order_id/provider event/claim id 去重；支付回调结果码、金额、类型和 user_id 先通过 schema gate；订单账本、玩家到账、师父/活动奖励和 payrec 分录可逐项对账。
- **Retry**：buy/trade/credit unknown 查询订单/ledger；重复 callback 复用 claim id；provider contract 未证实前不假定签名、金额小数或 ACK 语义，保持 UNKNOWN。

### 4.6 账号与存档

- **Owned state**：account/login 文件、character save、DBASE_D、autoload/item blobs、global daemon snapshots、schema/generation/checksum、migration/quarantine history。
- **Commands**：stage_snapshot、migrate、validate、commit_generation、restore、backup、rollback、quarantine/release。
- **Queries**：field matrix、source hash、generation、migration diff、unknown fields、reference graph、save queue。
- **Events**：snapshot.staged/validated/committed、migration.started/completed/quarantined、save.failed、restore.completed、rollback.completed。
- **Invariants**：原档只读保留；跨 login/user/DBASE_D/物品引用一致；未知字段不静默丢失；commit 只发布通过 checksum/invariant 的 generation；登录修复产生显式 diff；rollback 不覆盖含新进度快照。
- **Retry**：读取/验证可重试；commit/restore 使用 generation + idempotency key；崩溃/超时保持 staging 或 unknown，重启后按 manifest 对账，不重复应用迁移。

### 4.7 玩家、AI 与 MCP 控制

- **Owned state**：session、controller lease/epoch、capabilities、observation cursor、MCP request correlation、接管和断线状态。
- **Commands**：hello、bind、unbind、snapshot、room、actions、exec、events、ping、takeover、handoff。
- **Queries**：capability matrix、action status、event cursor/gap/dropped、authority health。
- **Events**：session.opened/closed、controller.bound/replaced、event.gap、takeover.started/completed、mcp.requested/responded。
- **Invariants**：session_id 不等于 character ID；每次 bind 递增 epoch；旧 epoch 命令拒绝；dropped/gap 不伪装为完整事件；MCP 文本是展示，不是完成证据；真人接管与 AI 接管共享 lease。
- **Retry**：hello/ping/query 可重试；exec 超时按 command_id 对账；事件 gap 触发 since/latest 读取和 authority snapshot，无法修复则 unknown/quarantine。

### 4.8 可靠性与运维

- **Owned state**：driver/daemon health、save/outbox queue、event sequence、config/source hash、recovery state、operator audit。
- **Commands**：drain、pause_writes、flush、checkpoint、reconcile、restart、rotate_token、restore/rollback（需高权限与双重审计）。
- **Queries**：health、metrics、lease、queue depth、event gap、quarantine、disk/RPO/RTO。
- **Events**：boot、heartbeat_lag、save_failure、event_gap、degraded/read_only/recovered、quarantine、rollback。
- **Invariants**：degraded/read_only 时拒绝新的非幂等写；恢复前完成 lease、outbox、save queue 和 invariant 检查；操作日志脱敏并保留因果关联。
- **Retry**：重启/恢复按 runbook 执行；连接存活不代表世界恢复；失败的管理命令需要显式结果和补偿状态。

## 5. 动作状态、错误和后置条件

### 5.1 规范状态

- precondition_rejected：权威已判定前置不足/权限拒绝，未提交副作用。
- accepted：权威已接收并记录 command，但尚无可证明执行进度。
- executing：已进入延迟/多步流程，存在同一 command/action 的执行关联。
- completed：权威后置条件、最终 revision 和事件序列均已观察。
- failed：权威明确失败，且副作用为零或补偿已完成。
- uncertain：超时、断线、重启、事件缺口或异常导致无法判定副作用。

兼容字段 status 可以投影为 rejected/accepted/executing/completed/failed/unknown；不能用旧字段反向推断更强语义。

### 5.2 后置条件最小形状

每个可变更命令至少提供：

- authority source（server/lpc/gateway_authority）
- request_id/action_id/operation_id 与 command_id 的关联
- subject canonical_id、expected_revision/actual_revision
- 专属 predicate（例如 location.room_id、skill.level、balance、item owner、quest state）
- event_id/sequence 或 durable ledger claim
- observed_at/world_tick 和 freshness
- invariant_status、event_gap、quarantine 状态

目标谓词变真但 action 未验证时，保持 submitted/accepted/unknown；不能由外部 actor 的偶然变化把操作标为 completed。

### 5.3 幂等和取消

服务端 ledger 首先按 authority + subject + idempotency_key 查询：

- 已 completed：返回原 completed envelope，不重复副作用。
- 已 executing/accepted：返回原状态和查询入口。
- 已 failed：只有显式 retry policy 才能生成新 attempt；原 command 不变。
- unknown：默认 reconcile；只有权威明确未执行且允许的新 attempt 才可重试。
- cancel 只有在 authority 确认未执行或补偿完成时才可变为 failed/cancelled。

### 5.4 错误类别

错误必须是稳定 code + redacted detail，不依赖中文/GB18030 文本：

invalid_schema、unknown_id、stale_revision、permission_denied、precondition_unknown、precondition_failed、busy、conflict、duplicate_command、event_gap、timeout、authority_unavailable、persistence_failed、quarantined、migration_loss、invariant_violation、provider_contract_unknown。

## 6. 时间、随机和事件回放

1. world_clock 由 authority 维护：world_id、epoch、tick、tick_duration、paused/degraded 状态；wall-clock 只作为审计时间。
2. 每次 combat/quest/activity/payment/reward/delayed effect 使用命名 RNG stream（例如 combat:<aggregate>、loot:<command>），记录 seed/version、draw_index、draw count 和输入摘要。禁止用日志时间推断随机结果。
3. 事件按 aggregate sequence 与全局 event_sequence 双编号；提交事件后写 durable outbox，再投影到 AIGW。消费者带 cursor 和 ack，gap 触发 snapshot/replay。
4. 旧 heartbeat/call_out/random 先由 adapter 生成最小 correlation；无法关联的事件标记 non_replayable/legacy_provenance，不伪造 deterministic replay。
5. 事件至少保留 command_id、causation_id、before/after revision、world_tick、source、schema_version、redaction_class、rng_draws、migration batch；payload 中的秘密和口令永不写入。

## 7. 存档 envelope、迁移和回滚

### 7.1 Canonical envelope

aggregate_type/id、schema_version、source_format、source_path、source_hash、data、unknown_fields、migration_history、generation、checksum、last_event_sequence、legacy_snapshot_hash、saved_at、writer_principal、rollback_snapshot_id、quarantine_status。

### 7.2 只读迁移流程

1. 盘点 login/user、DBASE_D、autoload、物品、房间、技能、任务和全局对象，生成路径/字段/alias/hash 清单。
2. 保留原始字节副本，解析器和规则版本随结果记录；源 hash 变化即停写并重新 staging。
3. 生成 canonical IDs 和 alias，检测重复 ID、缺失模板、owner/container 循环、非法数量/货币、未知技能/任务。
4. 在隔离复制目录转换并验证 checksum/invariants；未知字段进入 unknown_fields，无法安全映射进入 quarantine。
5. 用测试角色执行 restore/save/restart/reconnect round-trip，保存 before/after/diff/事件；不修改正式原档。
6. 以 generation/lease 原子发布新快照；保留旧快照、转换日志和 forward snapshot。
7. 回滚先停止写入、取得 authority lease、保存新进度/未决命令，然后恢复目标 generation 并对账；不接受单纯“切回旧进程、丢新进度”。

### 7.3 迁移状态机

staged → parsed → validated → quarantined（如有问题）或 ready → committed → reconciled。任何 crashed/timeout 保持 staged/unknown，禁止把半写文件视为 committed。

## 8. 兼容边界与旧 LPC bridge

### 8.1 FluffOS/GB18030

- 原始 TANGMEN 源码保持 GB18030；build/lpc/ 是镜像而非第三个权威。任何 UTF-8 生成/回写必须记录 source hash、换行/BOM、编码转换结果和 line map。
- 旧 add_action、room exit、inherit、clone/new、heartbeat、call_out、reset、save_object、DBASE_D、autoload 和 SECURITY_D 都进入 registry/adapter；不以静态文件数替代动态行为。
- Bridge 只通过受控函数/消息取得快照和执行命令；禁止从 Python/MCP 直接写 LPC dbase 或存档文件。

### 8.2 AIGW v1/MCP

| v1 字段/行为 | 统一契约映射 |
|---|---|
| AIGW1、loopback 3310、GB18030 payload | 保留 framing/encoding；内部 envelope 增加 source 和 schema |
| v/seq/type/ts/ok | 原字段只追加，不改变含义；内部另带 message_id/command_id/world_tick |
| hello/bind/unbind | session + character lease；bind 递增 controller_epoch |
| exec/force_me | 生成 canonical command；accepted 不等于 completed |
| snapshot/room/actions | read projection，携带 revision/field_presence/freshness |
| events since/limit/latest/dropped | 传输 cursor；dropped/gap 触发 reconcile，不是完整审计 |
| token 文件/loopback 限制 | 保留并加最小权限/轮换/脱敏检查 |

MCP 工具必须把请求映射到 command envelope，把 response 映射到 status、postconditions、error code 和 retry_policy；自然语言、notify_fail 文本、单一 snapshot 差异都不能成为完成证明。当前 ai/ 适配层没有被本设计当作 durable authority。

### 8.3 客户端

真人客户端继续使用已支持的登录/输入/prompt/GB18030 语义；新增字段只追加或在协商版本内返回。命令解释、忙碌、门禁、死亡、保存和接管应与 MCP 共用 authority adapter。任何编码转换异常进入协议错误/quarantine，不静默替换字符。

## 9. 安全、权限和运维

### 9.1 Principal

principal_type：human、ai、system、operator、migration。principal_id、role、capabilities、source_session、controller_epoch、purpose、issued_at、expires_at、redaction_class。命令同时检查 actor、subject、room/target、role、busy/input mode 和 operation scope；文件级策略继续由 SECURITY_D/等价模块执行。

### 9.2 审计与脱敏

审计记录 command/event IDs、principal 类型与哈希化标识、source/config hash、result state、error code、revision、world_tick、causation chain、before/after hash、migration batch 和 operator reason。密码、token、完整支付回调、邮箱/地址和私密文本只记录 field presence/hash 或 redacted marker。

### 9.3 Recovery state

normal、draining、reconciling、degraded、read_only、failed。进入 degraded/read_only 时拒绝非幂等写；恢复前必须完成 outbox/save flush、unknown reconciliation、event gap repair、quarantine 盘点和 invariant 检查。健康指标至少包括 boot/config/source hash、heartbeat lag、daemon heartbeat、save queue、outbox sequence、event drops/gaps、controller epoch、unknown count、quarantine count 和磁盘/RPO/RTO。

## 10. ADR 摘要

### ADR-AUTH-001：一个在线写入权威

- **决定**：当前在线由 FluffOS/LPC 持有 authority；新规则服务只有在明确 lease、outbox、迁移和回滚后才可接管某个聚合。
- **优点**：避免双写和规则分歧，保留旧对象/客户端。
- **代价**：旧运行时仍是瓶颈，需建立 adapter 和仪器化。
- **替代**：旁路双写/一次性换运行时；当前证据不足且回滚风险高。
- **依据**：architecture_evidence.md:137-151、aigatewayd.c:1335-1337。

### ADR-ID-002：Canonical ID + legacy alias

- **决定**：所有实体使用稳定 opaque ID，旧路径/数字 ID 仅通过 versioned registry 映射。
- **优点**：允许重写和迁移，避免显示名和路径漂移。
- **代价**：需要全量清单、冲突 quarantine 和维护 alias。
- **依据**：content_inventory.md、account_storage.md、architecture_evidence.md:4.2-4.3。

### ADR-CMD-003：显式动作状态与 unknown-stop

- **决定**：accepted/executing/completed/failed/uncertain 与 authority postcondition 绑定；unknown 不盲重试。
- **优点**：修复“命令受理但未达成”、断线重发和目标谓词误判。
- **代价**：需要 LPC request/action correlation、durable ledger 和事件重放。
- **依据**：action_result_contract.md、gateway_contract_matrix.md、gateway_high_findings.md。

### ADR-TIME-004：world clock + injectable RNG

- **决定**：新路径记录 world_tick、stream、seed/version、draw index；旧 global random 标记不可重放。
- **优点**：延迟战斗/任务/奖励可回放和对账。
- **代价**：需要替换/包裹 heartbeat、call_out、random，并处理历史内容差异。
- **依据**：combat_growth.md、combat_resolution.md、architecture_evidence.md:102-108。

### ADR-PERSIST-005：版本化 envelope + 原档保留

- **决定**：迁移 staging、checksum、generation、quarantine、forward snapshot；原档不覆盖。
- **优点**：未知字段可见、故障可恢复、回滚不丢新进度。
- **代价**：双份存储、迁移工具和较长演练。
- **依据**：account_storage.md、save_matrix_validator.md、save_field_matrix.csv。

### ADR-EVENT-006：durable outbox 后投影

- **决定**：权威事件先落 durable outbox，再投影到 AIGW/MCP；内存队列只做传输缓存。
- **优点**：可重放、可检测 gap、隔离客户端掉线。
- **代价**：实现持久队列、cursor、保留策略和投影版本。
- **依据**：runtime_ops.md、gateway_contract_matrix.md。

### ADR-COMPAT-007：v1 只增量兼容

- **决定**：保留 v/seq/type/ts/ok、GB18030 framing、hello/bind/exec/events 行为；新增字段只追加。
- **优点**：旧真人客户端/MCP 可继续接入，迁移风险小。
- **代价**：旧语义和新语义并存，需明确 accepted/completed 差异。
- **依据**：player_client_compatibility.md、gateway_contract_matrix.md。

## 11. 并行工作面与接口依赖（协调顺序，不是交付阶段）

| 工作面 | 主要输出 | 必须共享的契约 | 依赖/互相联调 |
|---|---|---|---|
| 世界/角色 | location、online、death、lease | Character/Room ID、revision、world clock | 动作、存档、客户端 |
| 动作/权限 | command ledger、precondition、busy | envelope、principal、postcondition | 世界、内容、AI |
| 战斗/成长 | combat/effect/reward | RNG、schedule、claim、death event | 物品、存档、AI |
| 内容/NPC/任务 | registry、graph、gate、instance | Room/NPC/Quest ID、event | 世界、动作、全量审计 |
| 物品/经济 | owner graph、ledger、payment | Item/Economy ID、transaction | 战斗、任务、账号 |
| 玩家/AI/MCP | adapters、projection、reconcile | AIGW v1 mapping、epoch、cursor | 动作、事件、客户端 |
| 账号/存档 | schema/migration/quarantine | aggregate envelope、generation | 所有聚合、构建 |
| 可靠性/运维 | health、outbox、recovery | lease、event seq、audit | 所有面、部署 |
| 全量兼容审计 | source→target matrix | registry、evidence level | 所有面、最终收口 |

所有工作面在同一统一版本中并行实现；表中依赖仅说明接口先后和联调条件，不允许把未完成的关键域移到“下一阶段”。

## 12. 整体验收与证据矩阵

| 验收主题 | 最小场景 | 必要证据 | 失败处置 |
|---|---|---|---|
| 登录/出生/重连 | 新测试账号、旧角色、断线接管 | I/R 客户端 transcript、lease epoch、保存 diff、event seq | 保留 old/new snapshots，禁止切换 |
| 移动/守卫/门禁 | 普通出口、无出口、守卫、锁、动态出口 | command correlation、room revision、拒绝原因、实际位置 | unknown-stop + reconcile |
| 动作/权限 | busy、input/edit、权限、缺字段 | precondition matrix、accepted/executing/completed 分离 | 拒绝或 quarantine |
| 战斗/成长 | 伤害、延迟效果、死亡/复活、study/AFK cap | 固定 tick/RNG、effect schedule、death reason、reward claim | 停止奖励重试，人工对账 |
| 内容/任务/NPC | 对话、任务前置、活动、fuben cleanup | registry→runtime mapping、可达 transcript、事件顺序 | 标 dynamic/unknown，不删除 |
| 物品/经济/支付 | 生成/移动/交易/掉落/重复 callback/保存失败 | owner graph、余额 ledger、补偿、order claim、重启对账 | quarantine + refund/compensate |
| 存档/迁移 | login/user、DBASE_D、autoload、坏档、未知字段 | source hash、round-trip、generation、quarantine、含新进度 rollback | 原档不覆盖 |
| AIGW/MCP/真人客户端 | v1 golden frames、bind replacement、gap/dropped、接管 | GB18030 transcript、cursor、epoch、postcondition | 保留兼容层，禁止宣称完整 |
| 故障恢复 | 超时、重复、并发、崩溃、事件缺口、磁盘失败 | failure injection 原始输出、恢复顺序、RPO/RTO | read_only/reconcile |
| 构建/部署 | GB18030→UTF-8 overlay、锁、journal、启动 | source/overlay hash、manifest、rollback bundle、boot/port/preload | 不覆盖原码，停止发布 |
| 全量查漏 | 命令/别名/房间/NPC/商店/技能/任务/门派/活动/配置/协议/字段 | 逐条 source→target、owner、evidence、status 五值 | 需补写或保留 UNKNOWN |

**整体验收闸门**：所有关键 P0/P1 条目必须达到 I/R，或记录用户明确接受的调整；event gap、unknown、quarantine、未迁移字段、动态出口和未解析 provider 契约不得隐藏。没有全量内容矩阵、迁移 round-trip、回滚（含新进度）和真人/AI 同规则受阻恢复证据，不得写“整体重写完成”。

## 13. 未决问题与风险台账

- LPC 是否能为每个 action 提供稳定 request/action correlation、幂等键和权威 postcondition：**UNKNOWN**。
- 跨 login/user、DBASE_D、autoload、物品和全局 daemon 的原子提交、崩溃恢复及 RPO/RTO：**UNKNOWN**。
- 支付 provider 的签名、金额小数/上限、ACK/retry、trade_id/pay_time 必填约束：**UNKNOWN**；现有 callback/user_id 校验不能替代 durable payment ledger。
- 动态出口、loader、继承 MRO、随机目标、门禁、任务/NPC 奖励、fuben cleanup 的完整可达性：**UNKNOWN**。
- 旧 random/time/call_out 与新 world_tick/RNG 的行为差异：**UNKNOWN**，需记录用户接受的规则调整或兼容策略。
- 真实 GB18030 客户端、AIGW 3310、MCP 端到端和接管行为：**UNKNOWN**；当前无目标监听器。
- 配置中的明文 SMTP 风险（仅记录存在，不记录值）、master valid_socket 和 SECURITY_D 文件策略：需单独安全审计。
- build overlay 是否覆盖全树、成功发布 bundle 是否可恢复、FluffOS 实编/启动和 restart 证据：**UNKNOWN**。
- 当前 payment、gateway、growth、death、build 局部补丁的跨域一致性和回归：需统一版本集成测试。

## 14. 追踪来源与当前验证状态

### 14.1 设计与证据来源

- docs/full-game-rewrite-plan.md：整体范围、红线、并行工作面和验收门槛。
- docs/rewrite_workstreams/architecture_evidence.md：源码证据、路线比较、ID/命令/事件/存档草案。
- docs/rewrite_workstreams/action_result_contract.md、gateway_contract_matrix.md、gateway_high_findings.md：动作状态、AIGW v1 和 fail-closed 边界。
- docs/rewrite_workstreams/world_roles.md、movement_authority.md、content_inventory.md、dynamic_exit_gap_matrix.md：世界、移动、内容和动态出口。
- docs/rewrite_workstreams/combat_growth.md、combat_resolution.md、death_event_reason_fix.md、growth_transactions.md：战斗/成长/死亡与局部补丁。
- docs/rewrite_workstreams/items_economy.md、payment_result_audit.md、payment_callback_validation.md、payment_user_id_path_validation.md：物品经济和支付风险。
- docs/rewrite_workstreams/account_storage.md、save_matrix_validator.md、save_field_matrix.csv：存档/迁移边界。
- docs/rewrite_workstreams/runtime_ops.md、player_client_compatibility.md、build_deploy_recovery.md、project_coverage_gap_index.md：运维、客户端、构建和整体缺口。

### 14.2 当前验证声明

本文件自身是架构设计文档，不修改游戏源码、AI、build、存档或 coverage index。文中状态来自当前本地文件与已记录报告；实施前必须重新核对源文件和进程。现有单元/fixture PASS 仅限其命令和输入，不证明 I/R。当前没有任何关键域被本契约标记为“已整体重写并验证”，不得据此宣称完成。

### 14.3 版本与变更规则

契约版本由 schema_version 和文档 hash 共同标识；每次字段/状态/ID 语义变化需新增 ADR、更新 adapter golden fixtures、迁移矩阵和回滚说明。删除旧字段或重解释 v1 字段必须有兼容期限、客户端覆盖证据和用户接受记录。所有实施报告必须包含 source hash、输入、字面输出、退出状态、证据等级和未覆盖范围。

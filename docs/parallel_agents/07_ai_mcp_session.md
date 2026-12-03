# 07｜AI/MCP 会话与协议通道审计

检查基准：2026-11-20（本轮本机文件、进程、端口与离线测试观察）。  
本报告只写入：.\docs\parallel_agents\07_ai_mcp_session.md。未修改 TANGMEN、ai、build、既有文档或测试文件。未读取网关令牌文件正文；报告不记录密码、令牌值或账号值。

证据等级：OBSERVED = 本轮直接读文件、读取进程/监听器或执行测试；DERIVED = 由本轮可定位源码推导；INFERRED = 仅作为重写方案；UNKNOWN = 尚无可复现证据。

## 1. 当前运行态与材料基线

### 当前进程与监听器

- OBSERVED：本轮对 Win32_Process 扫描未发现 FluffOS/TANGMEN、MUD/LPC 或 ai/mcp_server.py 运行进程。命中项只有本轮检查的 PowerShell 进程自身。
- OBSERVED：Get-NetTCPConnection -State Listen 按端口 3300、3310、23300、23310 过滤为空；netstat -ano -p tcp 按上述端口与 LISTENING 匹配也为空。故本轮没有当前 3300 登录 listener 或 3310 gateway listener 的运行时证据。
- OBSERVED：.\TANGMEN\config.hell:13 配置 3300；.\TANGMEN\include\aigateway.h:7-15 定义 gateway wire version 1、3310 以及 payload/event/text 上限；.\TANGMEN\adm\etc\preload:30 列出 /adm/daemons/aigatewayd。它们证明静态配置与 daemon 源存在，不证明正在运行、实际 preload 成功或端口绑定成功。
- OBSERVED：.\TANGMEN\adm\daemons\aigatewayd.c、aistated.c、include\aigateway.h 与 .\build\lpc 对应 UTF-8 镜像均存在。使用严格 GB18030 解码 TANGMEN 文件、严格 UTF-8 解码 build 镜像，并在内存中逐行比较：aigatewayd.c 比较结果 1504/1504、差异行数 0；aistated.c 为 1177/1177、差异行数 0；aigateway.h 为 18/18、差异行数 0。分行计数包含末尾空行。源镜像配对为当前文本内容等价的转码副本，不代表已经编译或由运行中的 driver 加载。
- OBSERVED：.\docs\rewrite_workstreams\player_client_compatibility.md:23、25 记录的 Python 文件快照分别为 832 行、1649 行；本轮实际 .\ai\mud_client.py 为 903 行，.\ai\mcp_server.py 为 1796 行。因此那份报告中的 Python 行数/指纹只对应当时快照，不能直接替代当前源码检查。该报告:188-190 也把真实 listener、真人客户端、接管和重连列为尚未完成的验证面。

本轮动态观察命令与结果：

    Get-NetTCPConnection -State Listen | Where-Object { $_.LocalPort -in @(3300,3310,23300,23310) }
    输出：空

    netstat -ano -p tcp | Select-String -Pattern ':(3300|3310|23300|23310)\s+.*LISTENING'
    输出：空

### 一次 live fixture 探测的失败边界

- OBSERVED：命令 py -3.12 ai/tests/test_gbk_gateway.py 返回 exit 1。堆栈停在 .\ai\mud_client.py:240 的 socket.create_connection，错误是 ConnectionRefusedError: [WinError 10061]；未建立 TCP 连接、未到登录握手或发送凭据阶段。该文件不是离线 fixture，不能把此次失败算作 GB18030 登录协议通过。
- OBSERVED：本轮 py -3.12 -m pytest … 的运行器返回 “No module named pytest”；后续使用 Python 自带 unittest 运行了纯离线协议/状态测试，详情见第 7 节。

## 2. 现存会话与协议调用链

### 真人/游戏登录链路（3300）

- OBSERVED：.\ai\mud_client.py:1-17、178-190 把 3300 标注为游戏自定义客户端协议，而非 Telnet；正文采用 GB18030。.\ai\README.md:10、170 也明确区分自定义协议与 Telnet，不能据这些材料声称已完成标准 Telnet 协商兼容。
- OBSERVED：LoginClient.login 在 .\ai\mud_client.py:239-280 依次建立 socket、等待版本 banner、执行版本验证、发送四段账号字段、按 0007/0008 分支并可能处理建角；角色输入/协议步骤文本被保存在客户端对象中。.\ai\mud_client.py:314-359 以 GB18030 原字节发送命令并尽力 drain 文本。未把 banner、提示文本等同权威 world-ready 证明。
- OBSERVED：LoginClient.connected 在 .\ai\mud_client.py:206-208 只检查 sock 是否非 None。drain 在 :335-359 收到 EOF 或 OSError 后退出循环但不把 sock 置空；MCP mud_status 在 .\ai\mcp_server.py:824-834 直接以该 connected 属性报告 login 状态。DERIVED：远端关闭但尚未触发其它会关闭 socket 的路径时，MCP 的 login=true 可能只是本地 socket 引用仍存在，并非远端仍存活或角色仍处于 interactive。
- OBSERVED：LoginClient.login 在 .\ai\mud_client.py:281-282 将 char_id 设为 account 字符串；Session.mud_connect 在 .\ai\mcp_server.py:577-595 以 login.char_id 或 account 作为初次 bind target。它不是从登录响应显式解析 canonical character_id。DERIVED：对账号/角色一对多、历史存档别名或不同 id 规则不能假定绑定正确。
- UNKNOWN：当前没有服务 listener，未在隔离服确认登录成功、真实角色就绪提示、账号角色映射、建角中断、客户端 banner/编码边界或真人客户端行为。

### MCP 与 AI Gateway（stdio / 3310）

- OBSERVED：.\ai\mcp_server.py:1520-1534 单进程创建一个 Session，使用 UTF-8、逐行 JSON-RPC 2.0 写 stdout；:1692-1707 按 stdin 行读取 UTF-8 JSON，拒绝批量数组。工具 handler 在 :1594-1614 路由到同一 Session。离线 test_mcp_protocol.py 本轮返回 14 tools。
- OBSERVED：MCP mud_connect 先关闭旧 Session，再登录 3300、建立 3310 GatewayClient、bind 角色并取 snapshot（.\ai\mcp_server.py:561-650）。Session.close 在 :382-407 清理 gateway 与 login socket 和本地事件缓冲。DERIVED：当前桥接是一个 MCP 进程对应一个登录和一个 gateway 绑定上下文；退出/显式 mud_logout 会关掉登录连接，影响角色 interactive 生命周期，不是纯只读的后台订阅。
- OBSERVED：.\ai\mud_client.py:443-450 明确 Gateway v1 没有 request id，依赖预期 response type；:660-710 串行化为一个在途请求，timeout 会关闭连接以免迟到响应配给后续请求。帧头在 :713-727，payload 以 GB18030 编码并按字节计长；响应在 :779-873 按换行拆分 JSON 并以 GB18030 解码。MCP JSON-RPC 的 id 只关联 MCP 调用/回复，不会传到游戏动作执行作为 action_id。
- OBSERVED：.\build\lpc\include\aigateway.h:7-15 定义 wire v1、3310、64 KiB payload、每角色 500 项 event ring、8 KiB 文本；.\build\lpc\adm\daemons\aigatewayd.c:114-154 从 token 文件取认证材料并尝试监听，启动失败即停止 heartbeat。这里只确认代码路径与 token 文件路径存在，未读取该文件内容。
- OBSERVED：aigatewayd.c:1134-1175 说明 socket_bind 未指定地址，on_listen 对能识别且明确非 loopback 的 peer 拒绝；但 gw_is_loopback 在 :1141-1145 对空地址或解析失败返回允许。UNKNOWN：没有真实 driver 的 socket_address() 行为或外部网络连接测试，当前不能证明该 listener 的实际绑定/拒绝范围。

### 角色控制、真人接管与断线

- OBSERVED：.\TANGMEN\clone\user\user.c:331-342 的 net_dead 移除 interactive 后调用 gateway on_net_dead，然后停止角色 heartbeat；:371-378 reconnect 调用 gateway on_reconnect。.\TANGMEN\adm\daemons\aigatewayd.c:621-635 的 gw_takeover 发 logout 后 gw_release 并清理队列；:1461-1483 的两个 hook 分别以 net_dead、reconnect 原因调用 takeover。
- OBSERVED：gateway bind 在 .\TANGMEN\adm\daemons\aigatewayd.c:723-770 以单角色一控制器映射替换旧 AI 控制者、增加 body 临时 epoch、发送 login/bound。执行在 :902-913 校验 epoch，旧 epoch 不可继续执行。旧 AI controller 被替换时收到 unbound（:730-734）；真人 net_dead/reconnect 则触发 logout/release（:621-635）。
- DERIVED：真人断线和真人重连都会撤销 AI binding；AI 不会仅凭恢复 interactive 自动复得控制权。新控制者须显式 bind，并应先用新 snapshot 对账。当前没有网络断线 grace/离线 custody。
- OBSERVED：.\TANGMEN\feature\command.c:25-102 的玩家命令路径和 :103-132 的 force_me/process_input/command 路径属于旧命令路由；aigatewayd.c:935-987 在 bound interactive body 上调用 force_me。它们共享游戏命令入口，但不是完整“真人命令事件镜像”证据。
- OBSERVED：全树 rg 搜索 record_command( 只有 .\TANGMEN\adm\daemons\aigatewayd.c:1445 的 hook 定义；.\TANGMEN\feature\command.c 中没有调用点。message.c:123 的 capture_text、move.c:223 的 record_move、damage.c:51/88/111/126/501/521 的 record_damage/record_death 有实际调用点。DERIVED：真人输入可按旧命令规则执行，但当前真人逐条输入不进入 gateway command event；协议文档 ai-gateway-design.md:105 对“v1 未镜像”描述仍符合本轮源码。

## 3. 观察、事件和动作输出的现存限制

### Snapshot / room / action discovery

- OBSERVED：.\build\lpc\adm\daemons\aistated.c:758-817 构造白名单 snapshot，含 identity、vitals、state、room、skills、inventory、equipment、money、quest、summary；:800 的 meta 初始为空。.\build\lpc\adm\daemons\aigatewayd.c:989-1010 再向 snapshot 加时间和 server_boot。未见 snapshot_id、world_revision、consistent_at_seq 或 completeness/coverage token。
- OBSERVED：room projection 在 aistated.c:861-919 使用 self/eN/nN/oN 等当前房间枚举 sid；这些是快照内定位名，不是跨刷新实体主键。Room object 还受可见性、遍历顺序和上限影响（:855-923）。AI 状态 ID 辅助函数的具体映射不能替代跨快照稳定 entity ID 契约。
- OBSERVED：aistated.c:927-1101 初始化 actions.complete 为 0 并枚举注册命令、出口、可见实体、item_desc 与内建查看项，函数末尾没有设置 complete=true；动作数受限制。与 .\ai\README.md:271-272 和 docs/ai-gateway-design.md:137-138 的“不完整枚举”一致。
- DERIVED：快照可以作为当前状态投影，不是带 revision / upto_seq 的一致性快照；实体枚举别名不能用于可靠跨观察重放；actions 列表不应被解释为全量动作 schema。

### Event 顺序、缺口、重放

- OBSERVED：aigatewayd.c:207-218 每个 gateway envelope 使用单调 gw_seq；这个 envelope 同样用于 responses 与 events。事件队列在 :529-547 按 char 保存、超过 500 扔旧项并累计 drops；:798-852 按 since 返回 retained queue 与 dropped/latest；:838-846 明确 latest 是该角色保留队列的最后 seq，不等于 gw_seq。
- DERIVED：当前 seq 是 gateway 进程内的全局线性序号，但事件存储是按角色筛选；响应也消耗序号。因此观察到 seq 跳号不能单独证明漏事件，消费端也不能用 response seq 直接推进 event cursor。MCP 在 .\ai\mcp_server.py:1287-1290 已有对应注释。
- OBSERVED：gateway ring、bind/session、sent cursor 和 epoch 均在 daemon 静态内存映射中（aigatewayd.c:25-44）；gw_forget 在 :394-417 清理连接和事件队列，gw_release 在 :427-454 清理角色队列。gateway source 的 write_file 仅见日志写入 :67-70；未见 AI event journal、持久 checkpoint、replay log、snapshot_gen 或 upto_seq 实现。.\docs\recon-events.md:67-101、:146-151 中的持久事件 JSON、每 boot seq、落盘/checkpoint 与快照补偿是设计建议/历史材料，不是当前 gateway 实现。
- OBSERVED：Python Session 另有 2000 项内存缓存（.\ai\mcp_server.py:58、:361-378、:428-480），去重、排序、局部 dropped、terminal 与 pending gap；mud_events 在 :1202-1316 暴露 latest/dropped/gap/gap_reasons/stream_state/terminal/gateway_boot。daemon重启变化与事件读取失败会标 gap；no_session 时关掉 stale gateway socket，但不会在 mud_events 中隐式重连（:1245-1269）。
- OBSERVED：GatewayClient 读取非 expected reply 的 pushed event（.\ai\mud_client.py:805-873），Session._ingest_event 再将异角色或旧 generation 的事件过滤或标 terminal（.\ai\mcp_server.py:428-480）。相关 race/重播已有 socketpair/假 gateway 离线测试，但无实时连接验证。
- DERIVED：该回放仅在同一 daemon bind/session 仍保有内存 ring 且事件未淘汰时有效；断 gateway socket、daemon 清 session、unbind/takeover 或进程重启后无持久补发保证。MCP 新建 Session 也会清理本地 cursor/缓存。当前不支持 exactly-once，亦没有跨 gateway 重启的 durable consumer offset。
- OBSERVED：gw_events 的 dropped 在源码中累计，超过返回 limit 时额外计入当前响应；MCP _event_gap_metadata 在 .\ai\mcp_server.py:925-947 只要 gateway_dropped 非零就置 gateway_truncation。DERIVED：首次触发淘汰后，当前返回策略较保守；要确认何时能凭新快照恢复“完整性”需新的 stream epoch / cursor contract，不能只看后续没有新 drop。
- OBSERVED：当前活跃事件 hook 包括 message、move、damage、death、net_dead/reconnect、gateway bind/login、state heartbeat diff。当前玩家命令没有 hook caller；ai-gateway-protocol.md:253-277 还列出 action、combat、quest、reward、skill、level 等事件类型，但本轮相关 gateway source 未找到这些类型的对应 event emitter。事件类型表应按“文档目标”而非已实现能力理解。

### 命令回执与完成证据

- OBSERVED：aigatewayd.c:855-867 的 action_result 只有 accepted、command、text、即时 state_delta 与 pending；pending 写死为 0。:935-987 同步 force_me 后取 before/after watch diff，未生成 action_id、request_id、执行阶段日志或服务端 authority postcondition。
- OBSERVED：MCP mud_execute 在 .\ai\mcp_server.py:949-1051 保留 accepted/text/state_delta、读取事件并报告 gap；timeout/连接错误标为 transport_uncertain。mud_action 在 :1063-1200 先做本地前置诊断，再 execute、重新 snapshot、verify；:1176-1183 调 verify 时没有传 authority proof。
- OBSERVED：.\ai\action_contract.py:830-868 只接受可信来源 + 相关联 request/action/operation id + 匹配动作 + 明确 postcondition 的 authority；:1027-1037 将未关联 authority 的快照变化降级为 unknown。协议文档 ai-gateway-protocol.md:196-205、:329-335 也明示当前 Gateway v1 没有 action correlation/authority proof。
- DERIVED：现有 bridge 知道“前置拒绝”“transport accepted”“未验证/uncertain”等概念，且不会把 accepted 直接升级为完成；但当前 wire path无法产生 correlated authoritative completion。pending=0 也不能证明异步操作已结束。prompt 输出、命令接受、单次快照差异和事件文本都不足以证明任务目标完成。

## 4. 文档证据与当前实现的区别

- OBSERVED：.\docs\ai-gateway-protocol.md:3 标注“wire v1 frozen for implementation”，它是兼容基线，不是 listener 的运行证明；同文件:239 与 :277 写 per session，:326-328 又更准确地写 per character；源码 evq 按 cid 存放，应采用源码和后段实现注释的 per-character 语义。
- OBSERVED：同协议文档 :261 列 action event，当前相关 source 中无对应 emitter；:264-267 列 P1 类型，不代表已实现。
- OBSERVED：.\docs\recon-events.md:93-101、:146-151 提出的 server_boot_id/seq/snapshot_gen、durable log/checkpoint 和 snapshot replay 与现有 gateway 的内存 evq 不同。此文档不得作为已部署功能证据。
- OBSERVED：.\docs\rewrite_workstreams\player_client_compatibility.md:188-190 列出既往离线测试、镜像校验和当时无 listener，并把端到端、多个客户端 takeover、断线重连、重启回放列为未验证。当前本轮只重新验证了下文列出的 55 个相关离线 unittest，以及 MCP stdio fixture；未将该报告的计数或测试范围冒充为本轮运行态。

## 5. 依赖与边界

- 当前 AI 通道依赖 FluffOS socket/heartbeat 调度、LOGIN_D body lookup、interactive 状态、body 的 temp controller/epoch、force_me/command dispatch、AISTATE_D whitelist projector、消息/移动/伤害 hook、TANGMEN 角色存档和 3300 游戏交互通道。
- 外部依赖为 MCP host 的 stdio JSON-RPC、Python 单进程 Session、GB18030 登录/网关字节协议、127.0.0.1 默认地址、静态 tool catalog 和 AI rules/action projection。
- 兼容边界应分别看：真人 3300 客户端协议；AI 3300 登录保持在线；3310 AIGW1 私有控制/观察协议；MCP stdio 对主机的稳定工具接口；TANGMEN 内部角色、命令与存档语义。它们当前不是同一层协议，也不能用一个“login succeeded”状态覆盖“世界已 ready”“已绑定控制权”“动作已完成”。

## 6. 新会话与协议适配层建议（INFERRED）

### 会话状态机与权威身份

定义公共 SessionState：transport_disconnected → transport_connected → authenticated → character_selected → world_ready → controller_bound → revoking/revoked。每次跃迁携带 server_boot_id、login_session_id、gateway_session_id、stable character_id、controller_epoch、observed_at、reason_code。登录成功只代表认证阶段；角色上线、进入游戏、绑定控制权分别用可观测的权威后置条件证明。账号与 character_id 不作字符串同义推断。

真人输入与 AI 输入都适配至同一 command router；Human/AI 是 actor source，不是两套规则实现。真人重连先递增控制 epoch 并撤销旧 AI lease；AI 必须显式重新 bind，成功后先取新 snapshot 基线，不能沿用旧 epoch 的命令、事件 cursor 或未读状态。

### 统一结构化接口字段

- ObservationSnapshot：schema_version、server_boot_id、stream_id、snapshot_id、world_revision、upto_event_seq、character_id、captured_at、consistency、coverage/completeness、state、room、visible_entities、inventory/equipment、actions_capabilities。所有 entity 引用使用稳定实体 ID；分页/裁剪/权限过滤要显式标记。
- ActionRequest：request_id/action_id、character_id、controller_epoch、actor_source、action_id、typed_args、expected_world_revision、deadline、schema_version。客户端请求 idempotency key，服务端返回同 ID 状态查询；客户端重发前先 GET action result/reconcile，避免 timeout 后盲重试。
- ActionResult：request_id/action_id、phase、accepted、result_state、reason_code、started_at/finished_at、effects、postcondition、world_revision、authority_source、retry_policy。状态至少区分 precondition_rejected、accepted、executing、completed、failed、uncertain。completed 必须带服务端可信、与本 action 相关联的后置条件及对应 world_revision。
- WorldEvent：event_id、stream_id=(server_boot_id, character_id, controller_epoch)、per-stream seq、event_version、event_type、actor_id、subject_id、causal_action_id、world_revision、occurred_at、payload。command、text、room、damage、death、login/logout、reconnect 等都携带 actor/subject/correlation；事件投影只显示允许的信息。
- EventPage：events、after_seq、next_seq、oldest_retained_seq、has_more、gap、gap_reason、stream_state、snapshot_required、server_boot_id。Response correlation ID 与 event cursor 分离；只允许按 stream_id cursor 读/重放，stream 不匹配必须明确 reset/reconcile。
- Session API：connect/login、select-character、bind-control、renew/heartbeat、status、observe、submit-action、get-action-result、subscribe-events、resume-from-cursor、revoke/unbind、logout。MCP tools 是该内部 API 的兼容 adapter，不重复角色或规则逻辑。

### V1 和 MCP 向前兼容

保留现有 AIGW1 行为及 MCP 旧工具字段作为 adapter；新客户端通过 hello/capabilities 做 schema 协商，v2 新字段只追加、不复用旧字段含义。旧 accepted 映射为 transport acceptance，绝不自动映射 completed。v1 不支持 action correlation 的操作返回“可执行但完成证据能力缺失”，不能伪造 authority。3300 暂留 legacy adapter，明确其 GB18030/自定义客户端包边界；是否新增原生 JSON client login 应由主代理裁决。MCP stdio JSON-RPC 的 UTF-8 与内部 LPC GB18030 通过 adapter 显式转码，所有长度均按线协议规定字节计数。

## 7. 兼容/迁移验证矩阵

| 矩阵面 | 必测用例 | 通过证据 |
|---|---|---|
| 登录协议/编码 | 3300 banner 分片/合并、挑战步骤、0007/0008、重复提示、非法建角、GB18030 非 ASCII 名称按字节计数；明确不是 Telnet | 对旧客户端 golden transcript 做隔离回归；不得记录凭据；进入 world_ready 需服务端证据 |
| Session/身份 | 同账号多角色、账号到 canonical character_id 映射、同角色多客户端、AI rebind、真人 reconnect takeover、旧 epoch 命令 | 状态机事件序列；各 client 可见的 char_id/epoch 与权威 body 一致；旧 controller 命令被拒绝 |
| Frame/JSON-RPC | AIGW1 header/payload 每个边界处断开或合并、错误长度/超限/畸形帧、GB18030/UTF-8 转码、JSON 行截断、并发 MCP 请求、迟到回复 | codec golden tests；请求按 id 精确关联；协议错误显式返回，不错配、不 silent drop |
| 观察一致性 | snapshot 内实体引用可复用、房间对象变化/遮挡、上限截断、snapshot 与 event cursor 原子一致、coverage 标志 | 固定 world_revision 下 snapshot/event upto_seq 一致；不完整观测能显式识别，未知不变零/空值 |
| 动作/结果 | 前置拒绝、合法接受、长时间执行、成功、失败、部分生效、timeout 前后、重复 request_id、守卫/资源变化 | 服务端 action journal/result query；完成仅由同 action 后置条件证明；未知结果需 reconcile，不盲重试 |
| Event/replay | 同角色多个事件源、跨角色隔离、响应 seq 非事件、ring overflow、网关重启、MCP 重启、消费中断、迟到事件、重复回放 | per-stream cursor 单调；重放去重；缺口显式；snapshot 可恢复状态但不伪称完整事件历史；不宣传 exactly-once |
| 真人 + AI | 真人与 AI 先后输入同一命令、真人编辑/输入期间 AI action、真人重连/AI bind 冲突、文本/状态观测 | 同一 authority rules 和世界事务；角色接管 epoch 明确；玩家命令有 actor source event，但不泄露未授权文本 |
| 集成/真实隔离服务 | 新会话层与旧客户端、MCP、角色存档/命令路由及 preload 集成；断网、driver restart、gateway restart、Python MCP child restart | disposable test world 的日志、snapshot revisions、完整事件/结果关联及录像/trace；不触碰生产/真实角色 |

## 8. 风险、UNKNOWN 与主代理裁决点

### UNKNOWN

1. 当前 driver 实际是否按 TANGMEN config 启动、是否成功加载 preload 和监听 3310：无进程与 listener。
2. 真实 3300 banner/字符集、Telnet 协商、在线退出、掉线恢复、客户端输出/命令回显：无动态链路。
3. 账号与 character_id 是否一对多、旧存档如何映射、server 的 canonical ID 来源：当前 Python 初次 bind 传 account，需隔离数据核验。
4. gateway socket 的实际 bind 地址与 socket_address 返回格式；代码把空/不可解析地址视作可通过，需 driver 层集成测试。
5. 拥塞/网络断开/FluffOS 进程崩溃时 socket_write 的实际回调语义、事件是否曾已写到客户端，以及 action commit 与回复之间的精确窗口。
6. 真人命令和完整玩法事件覆盖、NPC/任务/奖励/技能等事件 hook 的实际覆盖率。
7. wire v1 兼容对象是否包含其他真人客户端、MCP host 配置或外部部署脚本；当前文件树没有证明所有下游消费者。
8. 当前事件历史跨 daemon 连接/重启无法由源码证明可复原；未验证任何真实 replay 或 exactly-once。

### 需要主代理统一的裁决

- canonical actor/character/entity ID 的来源与旧存档迁移映射：不能继续隐式令 account_id=character_id。
- 真人重连后的控制策略：建议立即撤销旧 AI epoch；短暂 net_dead grace 是否允许任何 AI 执行需由规则与客户端工作面共同定契约。
- v2 event seq 是否按 character/session epoch 独立，以及 server_boot 与 controller_epoch 的边界；建议 response id、event seq 和 world_revision 分开。
- durable event log、action journal、幂等去重键的保留时长/崩溃恢复语义；必须避免宣传 exactly-once，直到有可证伪的隔离故障注入结果。
- 客户端兼容：保留 3300 自定义协议与 MCP tool names 多久；是否新增传输、是否支持标准 Telnet，必须以真实消费者 inventory 为准。
- AI 是否允许在真人处于输入/编辑状态时提交命令，以及真人 takeover 是否只能通过显式人机交接或任何 login reconnect 自动夺权。

## 9. 本轮测试执行记录

下列均为当前源码下的 baseline；本工作面没有改源码，所以没有 modified-code 测试。测试没有登录真实账号；纯离线用例使用 mock/socketpair，MCP protocol fixture 只启动 stdio 子进程，不连接游戏。

    py -3.12 -m pytest -q ai/tests/test_mcp_protocol.py ai/tests/test_gateway_routing.py ai/tests/test_event_reliability.py ai/tests/test_action_result_semantics.py ai/tests/test_action_gateway_guard.py
    结果：exit 1；Python312 报 No module named pytest。改用 unittest 内建 runner。

    py -3.12 -m unittest discover -s ai/tests -p test_gateway_routing.py -v
    结果：Ran 8 tests in 0.081s；OK；exit 0。

    py -3.12 -m unittest discover -s ai/tests -p test_event_reliability.py -v
    结果：Ran 18 tests in 0.009s；OK；exit 0。

    py -3.12 -m unittest discover -s ai/tests -p test_action_result_semantics.py -v
    结果：Ran 16 tests in 0.004s；OK；exit 0。

    py -3.12 -m unittest discover -s ai/tests -p test_action_gateway_guard.py -v
    结果：Ran 13 tests in 0.006s；OK；exit 0。

    py -3.12 ai/tests/test_mcp_protocol.py
    结果：PASS initialize；PASS tools/list - 14 tools incl. mud_birth；PASS tools/call mud_rules_search，first=family.apprentice；PASS clean_game_text；RESULT: PASS；exit 0。

    py -3.12 ai/tests/test_gbk_gateway.py
    结果：exit 1；ConnectionRefusedError [WinError 10061] at socket.create_connection (mud_client.py:240)，未建立 socket，因此未执行登录握手/发送 credentials。此测试需要 listener，不是离线协议通过。

总计通过 55 项离线 unittest 与 MCP stdio fixture；它们证明 Python 层 mock/协议适配行为，不证明 TANGMEN driver、真实登录、真人 takeover、真实事件回放或全部游戏语义。

## 可交付给主代理的结论

OBSERVED：当前工作区有可用的 legacy 3300 自定义登录客户端、AIGW1/3310 gateway 实现、state projector、MCP stdio bridge 和不少隔离测试；GB18030 原 LPC 与 UTF-8 build 镜像在本轮严格转码比较后文本一致。静态 preload/端口配置仍在，但本机没有运行服、MCP bridge 或 3300/3310 listener。

DERIVED：会话控制是“两条 TCP + 一条 MCP stdio”模型；AI 登录 socket 维持 character interactive，gateway 绑定使用单 controller/epoch，真人 net_dead 或 reconnect 会撤销 AI binding。玩家和 AI 命令经过旧 command/force_me 路由，但真人逐条命令没有接入 event stream。事件 seq 全局共享 reply/event，事件队列按角色、仅内存且有 500 项上限；动作回执无 action correlation/authoritative postcondition，故 completed 不能由 accepted、text 或快照差异证明。既有 recon-events 的 durable journal/replay/snapshot_gen 是计划材料，不是当前实现。

本工作面未发现足以阻塞统一设计的源码缺失；阻塞的是没有隔离运行服，因此真实登录、重连/接管、listener 安全边界、故障回放与完整 authority postcondition 仍 UNKNOWN。建议主代理先裁决 canonical character ID、epoch/takeover、per-stream event cursor、action journal/idempotency 与 v1 adapter 兼容边界，再将结构化 Session/Observation/ActionResult/Event 契约作为所有关键工作面共享接口，并用 disposable test world 执行第 7 节故障矩阵。

# 03 — 命令、权限与动作生命周期审计

**日期：** 2026-11-20  
**工作区：** .  
**范围：** 命令解析/别名/动态动作发现、守卫与前置条件、忙碌/取消/中断、权限与副作用、动作生命周期/错误返回、AI/MCP 兼容、幂等与并发。  
**变更边界：** 本次未修改 TANGMEN、AI、构建源文件或既有报告；仅创建本报告。单测使用其自身临时 fixture，设置 PYTHONDONTWRITEBYTECODE=1 并使用 -B。

## 0. 结论摘要

1. **OBSERVED：当前 LPC 网关将 force_me() 返回值直接映射为 action_result.accepted，而不是游戏目标是否达到。** accepted=true 可以与“目标未达成”并存；当前源码有明确控制流反例（见 §3.2）。
2. **OBSERVED：已有 AI 合约明确禁止把 accepted 当完成；无关联权威后置条件时，成功快照差分也保持 uncertain。** 16 项结果语义、13 项网关防护、8 项响应路由和 21 项目标循环测试均通过（详见 §7）。这验证的是当前 Python 层和隔离假对象，不是正在运行的 FluffOS。
3. **OBSERVED：当前完整动作发现为 false。** AI_STATE_DAEMON->query_actions() 初始化 complete=0，枚举玩家命令、出口、房间对象的通用 look/部分 NPC ask 和描述键；不会遍历房间、NPC、物品的 add_action 注册表。MCP 也只对出口自动加动作诊断。动态命令面因此不完整。
4. **OBSERVED：网关 busy 门禁拦截所有 busy 状态的命令，包括 halt；而 LPC halt 正是中断 function-busy 的命令。** 因此通过当前 MCP 网关无法发送该中断动作。旧报告曾提出仅放行 halt，但完整重写更适合提供有明确操作 ID 的取消接口（待主代理裁决，见 §9）。
5. **OBSERVED：当前 wire 协议没有 action/request/operation ID、幂等键、状态查询或取消操作。** Python 客户端每连接串行化请求并在超时后关闭连接，但这不能阻止超时前已执行的命令在新连接上被重复发送。goal_loop 的 operation key 只在其注入的本地 ledger/adapter 接口中出现；默认 MemoryLedger 不跨进程持久化，且当前 GatewayClient.execute() 只收命令文本。
6. **OBSERVED：本次未发现当前运行中的 FluffOS/TANGMEN 服务。** .\tmp\isolated_lab_20261119 有历史启动日志及分离端口，但其中 aistated.c 与当前 TANGMEN 源 SHA-256 不同；本次未将该旧副本冒充当前服务实测。静态审计和 Python 单测足以交付本报告；当前版本的隔离服务端集成验证仍是开放项。

## 1. 证据标记与当前运行状态

- **OBSERVED**：本轮对当前工作区文件/进程/端口的直接读取或实际执行命令输出。
- **DERIVED**：由本轮读取的当前源码控制流直接推出；不是实时服务复现。
- **INFERRED**：实现建议或跨模块设计判断。
- **UNKNOWN**：本轮未由当前运行服务或足够源码证据证实。

### 当前状态（OBSERVED）

- . 存在，包含 TANGMEN\、ai\、build\、docs\、tmp\、tools\。本轮首次检查即读取了该实际项目对象；没有找到 . 子树内的 AGENTS.md。
- 执行 Get-CimInstance Win32_Process 按 fluffos|driver|tangmen 进程名及 .\TANGMEN/fluffos 命令行筛选，**没有返回 FluffOS/TANGMEN 进程**。
- 执行 Get-NetTCPConnection -State Listen -LocalPort 23300,23310 -ErrorAction SilentlyContinue，**没有返回记录**。因此当前没有证据表明本机隔离服端口在监听。
- .\tmp\isolated_lab_20261119 存在，config.hell 设有 23300，include\aigateway.h 设有 23310。旧 growth_runtime_stdout.log/stderr.log 记录 2026-11-20 10:27 曾完成初始化并监听 23300；这是历史日志，不能代替当前进程状态。
- 对当前源码与实验副本执行 SHA-256 比较：当前 TANGMEN\adm\daemons\aigatewayd.c 为 32DAEA14F14DA0939F64966FEB079F7472ABDDAFAE78D59DDD040235F9A8511A，实验副本同值；当前 TANGMEN\adm\daemons\aistated.c 为 01BE37B99D36BB04B297E2B3160259F13D561A50F490D3D23379D3311D969D60，实验副本为 C8DCC7DE2BB023AE722B88B547E4321C994FD6F144E66DB6E0DC4E8FB0C648B2，**不同**。因此不使用该 lab 的旧 action discovery/runtime 行为作为当前事实。
- 当前适配层文件可直接检查：ai\action_contract.py（1084 行）、ai\mcp_server.py（1796 行）、ai\mud_client.py（903 行）、ai\goal_loop.py（676 行）；源码与测试不是同一证据层，报告分别标注。

## 2. 当前命令路径、别名与动态命令面

### 2.1 解析调用链（OBSERVED）

1. feature/alias.c:24-50,98-117 的 process_input() 先处理输入控制前缀和个人 alias，再调用全局 alias：个人 alias 支持 $1…$n/$*；输入时若 is_attach_system() 为真则先调用 detach_system() 并提示“用户终止了当前执行的进程”。ALIAS_D->process_global_alias() 还把 '... 转为 say ...、. … 转为 skip …，并把 n/e/w/s/u/d 等缩写扩展为移动命令（adm/daemons/aliasd.c:6-51）。
2. feature/command.c:103-113 的 force_me(cmd) 调用 command(this_object()->process_input(cmd))，即 AI 使用的命令同样经过个人/全局 alias 与该输入前处理。
3. command_hook()（feature/command.c:25-93）按玩家当前命令路径查询 COMMAND_D，处理纯说话、出口方向快捷输入、文件命令、监狱门禁、emote/channel 和 auto-say。commandd.c:12-52,56-75 从命令目录收集 .c 命令及指向 .c 的 .alias 文件，并按传入 path 顺序返回首个匹配。普通玩家路径的优先级见 include/command.h:8：skill、std、usr、adm、arch、wiz、app、imm。
4. LPC 对象还能用 add_action() 注册环境/物品/NPC 专属动作。例如 inherit/room/privateroom.c:125-133 条件注册 knock/unlock/lock/open/close/break/kickout；inherit/room/pigroom.c:133-142 注册桌游动作；d/yanziwu/tingyu.c:25-27 注册 tan/play/break。

### 2.2 Alias 冲突风险（DERIVED；运行时优先级 UNKNOWN）

cmds/usr/alias.c:31-51 建立个人 alias 时，只用 COMMAND_D->find_command(verb, PLR_PATH) 阻止覆盖文件型命令；它没有查询当前房间/物品 add_action 名称。set_alias()（feature/alias.c:120-133）本身也不检查动态动作名。结合 process_input() 在 force_me() 交给 FluffOS 命令分发之前重写整条命令，动态动作可能遭个人 alias 改写/遮蔽；**是否每类 FluffOS 动态 action 都按相同顺序被遮蔽，本轮没有运行时验证**。全局缩写与命令名冲突也应进入统一契约表，而不能只审计 .c 文件名。

### 2.3 动态动作发现不完整（OBSERVED）

adm/daemons/aistated.c:927-1101：

- query_actions() 将 out 初始化为 (["complete":0,"actions":({})]) 并在函数末尾返回；本函数未将 complete 置 1。
- 发现玩家 query_commands()、房间 exits、房间里对象的通用 look <id>、非玩家 living 的两个通用 ask 候选、item_desc 细节及固定 look/score/inventory/hp；上限分别包括 200 条玩家命令、400 条房间对象候选、500 条细节候选。
- 函数没有读取房间、NPC、物品上 add_action 名称/绑定处理器的接口。MCP mud_actions() 目前只给 kind=="exit" 的条目接入诊断（ai/mcp_server.py:875-923），而 mud_action() 由静态 _SPECS 驱动（ai/action_contract.py:680-827）。故“动作列表里的命令”不等于“所有当前可执行动作”；低层 mud_execute 允许原样发送任意非空命令字符串（ai/mcp_server.py:949-1051）。

## 3. 守卫、返回值与动作生命周期

### 3.1 网关执行边界（OBSERVED）

adm/daemons/aigatewayd.c:855-987：

- gw_exec() 先要求已绑定角色仍 interactive、连接 epoch 与角色 temp epoch 相同；拒绝 input/edit 模式及任何 is_busy() 角色；同一 socket conn[fd]["exec"] 防止重入；校验 force_me 存在后捕获输入前标量 watch、清除旧 notify_fail、执行 me->force_me(cmd)、捕获同步文本并对比 watch。
- 拒绝忙碌/输入模式用 action_result.accepted=0 返回；不存在的会话/离线角色/epoch 不匹配使用 gateway error。异常在 force_me() 后被捕获时返回 internal 错误；源码没有证明这种异常前所有副作用都能回滚。
- gw_exec_result() 只写 accepted、原始命令、文本、标量 state_delta 和硬编码 pending:0（855-867）；accepted 取 intp(ret)&&ret（977、985）。它没有 action ID、request ID、operation ID、后置条件声明或服务端重放记录。
- gw_envelope() 的 seq 是全局响应/事件序号（aigatewayd.c:207-219），不是 action correlation ID。事件历史会丢弃旧条目并返回 dropped/gap；MCP 对 gap 做了 fail-closed。

### 3.2 accepted=true 但目标没有达成：当前源码反例（DERIVED）

TANGMEN/cmds/std/go.c:109-168 的守卫/逃脱分支：当守卫拦截移动且玩家力量未超过阈值时，代码先 start_busy(1)、发出“逃跑失败/被拦住去路”文本，再在 164/166 行 return 1。实际到达目标房间的路径在 189 行之后；该分支在此之前退出，角色未离开原房间。command_hook() 将 handler 的真返回值视为已处理（feature/command.c:60-84,92），force_me() 返回 command() 值（103-113），网关又将这个值当 accepted。**DERIVED：**该条件成立时，命令被接受/处理但移动目标未达成；本轮没有在当前 FluffOS 进程中随机复现此分支。

另一类副作用顺序也值得保留在契约：go.c:56-69 在检查参数、负重和 busy 前调用 dismiss_array()；若后续被拒绝，前置阵法解散已经发生。feature/alias.c:45-50 也会在真正命令执行前 detach 既有 attach_system。它们说明“handler 返回 false/前置失败”不能自动等价于“零副作用”。

### 3.3 notify_fail 与错误码（OBSERVED）

adm/simul_efun/message.c:362-375 会把 notify_fail() 保存到角色 temp；网关在 force_me() 后把它折叠进同步返回文本（aigatewayd.c:952-962），避免部分失败静默。Python mud_execute() 接受的 wire accepted 只限 bool/0/1，否则作为协议未知；它还用中文文本正则推测拒绝原因（ai/mcp_server.py:1020-1048、ai/action_contract.py:57-74,944-952）。文本分类是兼容提示，不是权限凭据、事务回滚或完成证明；新语料/同一句话的歧义仍需测试。

### 3.4 前置门禁与 halt 不可达（OBSERVED）

- 网关在调用 force_me() 前对 in_input/in_edit 和 is_busy() 全局拒绝（aigatewayd.c:915-924）。
- 游戏命令 cmds/std/halt.c:7-28：function 类型 busy 会调用 interrupt_me() 并返回 1；战斗可清除敌人/处理比武认输；integer busy 或非 busy 状态则返回失败文本。
- AI 侧明确记录 GATEWAY_BLOCKS_ALL_WHILE_BUSY=True 及此矛盾（ai/action_contract.py:81-85,332-359）。所以 mud_action("halt") 对 busy 角色会被网关门禁拒绝；仅仅把 Python 诊断标为“可以 halt”不能穿过 LPC 门禁。
- goal_loop.Runner.cancel()（ai/goal_loop.py:394-397）只结束本地 goal loop；没有对游戏发送取消动作，也没有证明服务端正在执行的 busy/callout 被停止。

### 3.5 生命周期与结果状态的缺口/重叠（OBSERVED）

当前 Python RESULT_STATES 已列出六态 precondition_rejected/accepted/executing/completed/failed/uncertain（ai/action_contract.py:33-43），但语义没有贯通成服务端状态机：

- diagnose() 对“没有已知硬阻塞”的动作直接返回 result_state="accepted"（983-1005），即使命令尚未发送；这与真正收到服务器接受回执的 accepted 混用。建议把诊断可执行性归入 precondition_state=satisfied / eligibility=ready，动作生命周期状态只对已提交请求赋值。
- _authority_postcondition() 需要 verified=true、来源标记、一个非空关联字符串和 completed/executing 值，但如果 authority 没有 action 字段则不比较动作/参数（830-868）。这是本地数据校验器，不是签名/身份认证；应要求操作 ID、规范 action ID、参数摘要、目标 ID、状态修订和可信服务器来源匹配。
- verify() 对没有相关 authority 的 snapshot delta 保留 legacy status，但把新 result_state 降为 uncertain（1008-1073）。这是正确的 fail-closed 方向；然而 Session.mud_action() 调用 verify_action() 时只传 before/after/action/args/accepted/text，不传 authority（mcp_server.py:1176-1183），而当前 action_result 也没有 authority。因此当前 MCP 正常路径不能从网关拿到 executing 或可证明的 completed。
- mud_action() 返回的 executed 表示走过/尝试过执行分支，不是目标已完成；请求/快照/事件之间没有修订比较或事务锁（mcp_server.py:1083-1200）。mud_execute() 的 wait_ms 只在执行返回后等待事件，不是服务端操作超时。
- 既有 docs/action-contract-rebuild.md:298-323 建议过 v1.1 outcome 与 halt 例外，但其示例用 running；统一新契约应选 executing，把旧 running 作为兼容映射，并补上操作 ID 与幂等规则。

## 4. 权限、控制权、副作用与并发

### 4.1 命令权限（OBSERVED / UNKNOWN）

- feature/command.c:25-93 的 command_hook() 按角色 path 分发，未看到统一的 authorize(action) 入口。具体命令在各自实现里检查 grant；例如 cmds/imm/goto.c:7-15 明确调用 SECURITY_D->valid_grant(me,"(immortal)")。因此不能从“动作已发现/网关可发送”推导该角色获授权；逐命令、动态对象权限需重新建模。
- force_me() 内过去的 is_root(previous_object()) 检查处于注释中（feature/command.c:103-113），当前通用保护边界主要由命令分发/handler 内部权限和网关绑定共同提供；没有独立 action-principal/权限范围字段。
- aigatewayd.c:75-83,114-153,694-770,1137-1169,1243-1250：网关使用一个 token 文件、拒绝可识别的非 loopback peer、只绑定 online interactive 角色；同一角色可被新 session takeover 并通知旧 session。**DERIVED：**这是本机 bearer-token + 单角色单控制器模型，不是每个 AI/真人调用者的独立身份/权限声明。没有验证 token 部署、轮换或文件 ACL，本报告不读取任何凭据。
- AI mud_execute 接受任意非空字符串，不做静态 action allow-list；mud_action 才经过静态 Python 诊断。两者最终都走同一玩家命令路径，但低层 raw command 不受 Python action contract 的完整性保证。

### 4.2 重复、超时与状态变化（OBSERVED / DERIVED）

- Gateway wire header 是 AIGW1 <op> <sid> <token> <len>（mud_client.py:8-14,713-727）；没有 request_id/operation_key。服务器只支持 hello/bind/unbind/snapshot/room/actions/exec/events/ping/quit（aigatewayd.c:1059-1129），没有按 operation 查询或 cancel。gw_exec_result 返回同步 ack，不登记 durable operation。
- Python GatewayClient.request() 用 _req_lock 串行化单连接请求；默认超时 10 秒，超时会 abort/关闭该连接后抛 GatewayTimeout（mud_client.py:56,660-710）。关 socket 防止旧响应错配，但不撤销服务端已运行命令。Session.mud_execute() 把发送后的 timeout/close/internal error 标成 unknown/transport_uncertain，要求先核对（mcp_server.py:949-989）。重连后同命令是新请求，服务端无 key 可识别为重放。
- ai/goal_loop.py:140-189 的 OperationLedger 说明它不承诺分布式 exactly-once；默认 MemoryLedger 仅进程内锁住 reservation，非 crash-safe/跨进程 lease。runner 先 claim 并避免相同本地 key 重发（496-578），但 GatewayClient.execute() 签名只有 command/timeout，没有 operation_key（mud_client.py:636-637）。这些单测证明本地 runner 约束，不证明网关或真人输入幂等。
- 对单 socket 请求有序不等于 action transaction 原子：mud_action() 的诊断、命令提交、前后 snapshot 是多次 RPC；玩家输入、NPC/心跳、另一客户端或系统任务可在其间改变状态。gw_exec 的 conn[fd]["exec"] 只是该连接的重入标记；本轮未见按角色 world revision/CAS 的提交条件。
- gw_watch/gw_diff 是扁平标量 watch 差分（aigatewayd.c:500-618）；可观察效果变化，但无 request/action correlation。record_command() 只写 verb/arg/result（1445-1459），本轮源码搜索只找到该定义；是否还有引擎外 hook 调用未知。

## 5. 统一接口与数据契约建议（设计推导，非已实现）

### 5.1 统一的核心动作请求

人类命令、AI/MCP 和系统脚本均走同一个权威 ActionService / LPC 分发适配层；不要让 Python 再实现一份游戏判定。保留旧字串入口作兼容 facade，先 alias normalize，再解析为 canonical action；权限、前置条件、资源变化和最终提交由同一实现拥有。

建议请求至少包括：

~~~json
{
  "protocol_version": 2,
  "request_id": "每次传输唯一",
  "operation_id": "跨重试保持不变的幂等键",
  "actor_id": "稳定角色ID",
  "controller_epoch": "当前控制权世代",
  "action_id": "稳定规范动作ID",
  "args": {},
  "target_ids": [],
  "expected_revision": 123,
  "caller": {"principal_id": "调用主体", "channel": "human|mcp|system"},
  "deadline": "可选的有界截止时间",
  "policy_version": "权限与规则版本"
}
~~~

- request_id 关联一次网络往返；operation_id 跨重试/重连保持不变；两者不得互换。请求摘要应包含 actor、canonical action、规范 args、目标和 policy version。
- 同 operation ID + 相同规范请求返回已有记录/当前状态；同 ID + 不同摘要返回 idempotency_conflict；拒绝、提交、执行、终态均写入权威 durable ledger。先 claim/reserve，再在角色级互斥或 revision-CAS 下重新检查前置条件并提交副作用。未知/超时仅查询/协调，不盲目重发。**只在耐久性、重启恢复和事件/outbox 原子性测试通过后声称重放保护，不声称全局 exactly-once。**
- 诊断是观察/解释，不是最终授权；提交时要对当前状态重新运行权威 guard，expected_revision 不匹配返回明确 state_drift/precondition_rejected，且证明未产生副作用。

### 5.2 六态结果状态与完成证明

新协议使用任务要求的规范枚举：

| result_state | 定义 |
|---|---|
| precondition_rejected | 权威层明确证明未接受/未开始，且没有领域副作用；携带稳定 reason_code 与拒绝 revision。 |
| accepted | 请求及幂等记录已持久化接收，尚未进入执行；可查询。 |
| executing | 操作已开始/延迟效果仍在运行，带 progress、busy owner、可取消性和版本。 |
| completed | 仅当服务器权威后置条件在已提交 revision 上满足，并与 action/args/target/operation ID 关联时返回。 |
| failed | 有权威终态失败；同时表达已发生部分副作用、回滚/补偿或失败原因，不能把“失败”假设成零变化。 |
| uncertain | 请求可能到达/副作用可能发生，但当前证据不足或连接/事件有 gap；禁止自动重试，支持按 operation ID reconcile。 |

建议 ActionResult 带 request_id/operation_id/action_id/actor_id/result_state/reason_code、规则版本、前后 revision、评估过的 blockers、进度、完整/部分 effects、可信 postcondition proof、事件 seq/correlation、retry_policy。客户端诊断可单独返回 precondition_state=satisfied|rejected|unknown；**不能把“可执行”叫 accepted**。

completed 证明要求：服务端签发/可信通道提供不可由请求方伪造的证据，明确 action ID、规范参数摘要、target IDs、operation ID、predicate、观察值、提交 revision 与时间；普通文本、force_me bool、单次 snapshot delta、无因果关联的 room event 都不能升级完成。事件缺口会使客户端状态退回 uncertain，除非按 operation ID 重新从权威 ledger 查询。

### 5.3 忙碌、取消/中断与动态动作

- 每个角色有当前 operation lease/owner；busy 不是一个不可解释布尔值，而是 {busy, operation_id, kind, started_at, interruptible, cancel_policy}。普通动作在忙碌时用 precondition_rejected(reason=busy)；取消采用单独 CancelRequest(cancel_of=operation_id, actor_id, expected_revision)，经过权限核验并返回其自身状态。只有服务端确认目标动作已停止、无后续 callout/延迟写入或已完成补偿后，才把被取消动作标为可证明终态；否则仍为 executing/uncertain。
- halt 是旧客户端兼容 adapter：若能唯一确定当前 interruptible operation，就转换为对应 cancel 请求；无 operation 时保留原 not_busy/nothing_to_halt 语义。不能继续使用“网关所有 busy 都先拒绝”这条全局门禁，否则取消永远无法执行。
- 动作注册表需能在对象/房间/NPC/物品装载/卸载时登记/撤销动态 ActionDefinition，记录稳定 action_id、alias、作用域对象 ID、权限 predicate、参数 schema、资源/effects、precondition、execute/progress/cancel/verify、可见性和版本。发现回复必须诚实地给 complete=false 或能列出所有动态绑定的 manifest/version。
- 别名/旧命令保持兼容 facade：保留 global shortcuts、用户 alias、.c alias、位置方向输入、' 和 . 特殊输入；alias 展开必须给出 canonical action ID 和原始输入审计信息。冲突检查要涵盖动态 action，不只检查 COMMAND_D 文件名。

## 6. 兼容与迁移影响

- **MCP v1 additive：**保留现有 mud_execute(command, wait_ms)、accepted、text、state_delta、events、mud_actions.complete/data/available/blocked_by；附加 request_id/operation_id/result_state/reason_code/revision/postcondition/retry_policy。accepted 永远是 legacy transport/handler ack，旧客户端不被静默改变语义。mud_action 的 executed 只能注明 attempted/submitted，不可暗示完成。
- **调用入口共规则：**真人命令输入、force_me 兼容 facade、MCP、NPC/脚本调用都在同一服务端 parse/authorize/precondition/commit pipeline 上运行。否则 AI 与真人仍可能出现不同守卫、忙碌、权限和副作用。
- **GB18030→UTF-8：**当前 LPC 文件和 AI 客户端边界使用 GB18030（mud_client.py:8-14,713-727），Python 文件 UTF-8。不要原位重编码旧 LPC/存档；在新 UTF-8 命令/别名目录做可审计转码映射，保存原字节/原命令用于追踪。逐项比较 global alias、.alias 目标、个人 alias 模板、旧消息和 parser golden tests；对不能往返表示的参数显式报错，不替换字节后继续执行。
- **存档/命令 ID：**alias/动词是兼容入口，不是新实体主键。动作 ID 从稳定的 action registry 来；旧存档自定义 alias 迁移成 {owner, alias, canonical_action, template, version} 并检测与动态 action/权限冲突；旧活动/忙碌状态不能仅迁移成 busy=true，要盘点其 callout 及 owner。

## 7. 验证矩阵

| 面向 | 必测用例与通过条件 | 当前证据/状态 |
|---|---|---|
| 命令解析/别名 | 普通命令路径优先级；.c alias；全局 n/e/...；个人 $1/$*/；'/ .；direct-command 前缀；大小写/空参数；别名冲突文件命令与 room add_action；GB18030 round-trip。断言相同 canonical action、参数及权限。 | 当前源码路径已核对；未运行当前 LPC 测试。 |
| 动态动作发现 | 每种当前房间/物品/NPC/玩家 action 注册、init/reset/移房后的添加/撤销；200/400/500 上限；隐藏动作的安全暴露；discover complete 与实际分发清单一致。 | 当前 query_actions() 留 complete=0；未覆盖全动作。 |
| Guard/前置 | no-exit、valid_leave 拒绝、守卫拦截、负重、owner/price/killer、学习/资源、input/edit、busy/角色死亡、缺字段/坏 schema；检查诊断与执行竞态。 | Python current tests 13 action gateway guard + 16 result tests PASS；服务端 can_* 尚未有本接口。 |
| 接受≠完成/副作用 | 复现被守卫阻止的 go：回执可能 accepted、room 未变、text 说明拦截、busy 有变化；参数无效前后 dismiss_array 是否已有副作用；attach_system 自动 detach；notify_fail 与 handler 返回值组合。 | go.c/feature/alias.c 源码反例 DERIVED；当前 LPC 未运行复现。 |
| 生命周期/取消 | synchronous 完成；accepted 后延迟执行；busy progress；halt function/integer busy；取消在排队/执行/提交后竞态；不可中断动作；取消与断线/重连。完成状态必须伴随 authority proof。 | 当前网关阻断 busy，MCP 无 cancel op；仅本地 goal cancellation 测试。 |
| 幂等/并发 | 同 operation ID 同请求的并发重放只影响一次且返回同状态；同 key 不同参数冲突；超时前后/服务重启重放；AI 与真人并发改同一 actor/resource；CAS 状态漂移；ledger/recovery/outbox。 | goal_loop 的 21 项 PASS，只测进程内 fake adapter/memory ledger；未测 wire/服务端 exactly-once。 |
| 协议/MCP | v1 客户端依旧得到原字段；v2 六态、reason、权限拒绝、gap/unknown、operation 查询、取消与 event correlation；恶意/错类型字段 fail-closed。 | 本轮 gateway routing 8 项、action guard 13 项 PASS；无 v2 server 实现。 |
| 权限/副作用 | 玩家/immortal/admin 和 NPC path 的 grant 正/负例；同 token 不同 principal；动态对象授权；raw mud_execute、mud_action、真人共用同判定；阻止未经授权 callout/resource/位置变更。 | 当前仅抽查 goto.c 权限示例与网关绑定路径；全命令授权矩阵 UNKNOWN。 |
| 故障注入/真实服务 | 在当前源码构建的新 disposable lab 中注入 send 前/后 timeout、连接丢失、异常发生于副作用前后、事件队列溢出、服务重启、ledger 写失败；每个结果有可复核 revision/operation lookup。另在受控 staging 对照真人和 AI 的相同行为/权限。 | 现无活动 FluffOS；现存 lab 的 aistated.c 哈希不匹配，本轮未运行。 |

### 本轮实际运行命令与结果（OBSERVED）

环境：<HOME>\AppData\Local\Programs\Python\Python312\python.exe；设置 PYTHONDONTWRITEBYTECODE=1，使用 -B。各命令退出码均为 0：

~~~text
python -B -m unittest discover -s ai/tests -p test_action_result_semantics.py -q
Ran 16 tests in 0.002s
OK
EXIT_STATUS=0

python -B -m unittest discover -s ai/tests -p test_action_gateway_guard.py -q
Ran 13 tests in 0.004s
OK
EXIT_STATUS=0

python -B -m unittest discover -s ai/tests -p test_gateway_routing.py -q
Ran 8 tests in 0.081s
OK
EXIT_STATUS=0

python -B -m unittest discover -s ai/tests -p test_goal_loop.py -q
Ran 21 tests in 0.003s
OK
EXIT_STATUS=0
~~~

关键测试断言见 ai/tests/test_action_result_semantics.py:73-112（accepted 无后置条件→uncertain、延迟 busy 不等于完成、delta 单独不证明因果、关联 authority 才可完成）、test_action_gateway_guard.py:80-199,256-270（wire bool 校验、事件 gap fail closed、未知前置不执行）、test_goal_loop.py:114-168,211-270（超时/发后异常 unknown、重复 key 不再提交、MemoryLedger 进程内原子 claim）。这些是 Python 单测，不是 LPC 运行时或跨进程重放测试。

## 8. UNKNOWN / 未证实

1. **UNKNOWN：当前真实玩家服务是否运行及其动态状态。** 本轮没有 FluffOS/TANGMEN 进程/实验端口监听；不能把历史 lab 日志当作现状。
2. **UNKNOWN：**当前完整 FluffOS 对 room/item add_action 与空 verb command_hook 的精确分派优先级、个人 alias 对每种动态注册的具体遮蔽效果；源码路径提示风险，仍需当前 lab 验证。
3. **UNKNOWN：**所有角色命令和所有 room/NPC/item dynamic handlers 的权限覆盖。抽查示例不代表全量审计；command_hook 没有统一 grant 入口，后续需静态清单 + role matrix。
4. **UNKNOWN：**所有 busy 类型、callout、action effect 和 interrupt_me() 的完成/回滚/重连语义；本轮只追踪 halt 的明确分支和输入时 detach_system。
5. **UNKNOWN：**真实网关超时之后服务端是否仍执行及某一具体副作用是否重复；代码说明缺少 operation dedupe/status 机制，实际重放尚未在服务端复现。
6. **UNKNOWN：**token 文件当前 ACL、轮换操作和可持有者范围；未读取 token/凭据，也未测试账户身份/外部调用授权。
7. **UNKNOWN：**record_command() 是否有 FluffOS 引擎外部绑定调用；本轮项目文本搜索只发现函数定义本身。
8. **UNKNOWN：**GB18030 所有中文动词、alias 和模板转码在新 parser 下的语义等价；未执行完整转码/双读比对。

## 9. 建议主代理决策与下一步

### 需主代理统一的跨域决策

1. **动作 authority owner：**建议由统一的新游戏规则/ActionService 持有 parser→authorize→precondition→commit→verify；AI、真人、NPC 都通过同一接口。请决定旧 force_me 是纯兼容 facade 还是保留受控同步 API，避免和并行重写的世界状态/权限团队各自实现一套判断。
2. **动作身份：**建议冻结 canonical action_id、稳定 target IDs 和 dynamic registration schema；旧中文/英文别名只做 versioned parser alias。命令负责人需与房间/NPC/技能负责人共同定冲突优先级、动态 action 注册生命周期和 complete 语义。
3. **协议兼容：**旧文档 docs/action-contract-rebuild.md 倡议的 running 应否统一映射到 executing；建议 v2 规范直接用六态并保留 v1 accepted/status 字段兼容，不沿用诊断阶段的 result_state=accepted。
4. **中断语义：**决定 halt 保持玩家命令兼容、仅为当前 operation 的 cancel facade，还是另外提供 MCP mud_cancel(operation_id)。建议明确 cancellation owner、可中断动作、部分副作用与最终 reconcile；不能只在 Python 放行 halt。
5. **权限主体：**决定单一网关 bearer token 如何映射到 AI/MCP principal、真人 principal、actor/control lease 和 per-action grants；不可把“连接绑定了角色”当作“请求主体已授权”。

### 下一步可执行动作

1. 在隔离目录新建与当前 TANGMEN **逐文件 hash/版本确认** 的 disposable lab，使用空白独立数据目录；不要复用当前 stale action-projection 副本作为当前实测。
2. 以 go.c 守卫失败、halt、一项条件 add_action 房间动作、个人 alias 改写和 timeout/reconnect 建立最小 LPC runtime fixture，记录原始输入/转译命令/handler return/文本/副作用/room+busy revision。
3. 由动作、状态、权限三个工作面共同定义 ActionRequest/Result 版本、actor revision、操作 ledger owner、权限 principal 与动态动作注册 API；再统一翻译旧 mud_execute/mud_action/mud_actions。
4. 编写同一 fixture 的真人入口和 AI/MCP 入口差分测试；把权限失败、业务前置拒绝、执行中、目标完成、部分失败、发送后未知、取消竞态分开断言。

## 可交付给主代理的结论

当前代码已经有保守的 Python 诊断和结果验证层，但它位于命令之后、不是服务端权威规则；网关层仍是同步 force_me + handler bool + 快照/事件观察。源码给出明确“被守卫拦截但 return 1”移动例子；动态 action 列表不完备；busy 门禁让 halt 无法通过；wire 没有 operation ID、幂等、状态查询或服务端取消。当前 Python 单测 58 项通过，支持 bridge 的 fail-closed 语义，不证明实时 LPC、跨进程幂等或全量权限覆盖。下一步优先冻结统一 ActionRequest/Result 与服务端 ledger/权限 owner，再在基于当前文件的新隔离服务上跑 command/alias/guard/busy/cancel/timeout/duplicate/真人+AI 矩阵。
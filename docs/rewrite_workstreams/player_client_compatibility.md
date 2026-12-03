# TANGMEN 真人玩家客户端、Telnet/交互与 MCP 兼容审计

- **审计时间**：2026-11-20（读取文件与离线验证均在本工作区完成）
- **审计对象**：`.\TANGMEN` 的 FluffOS/LPC（原始源码 GB18030）、`.\ai` 的 Python 登录/网关/MCP 客户端、`.\build` 的 UTF-8 镜像及现有协议材料。
- **独占工作面**：玩家客户端、3300 登录/交互、角色接管、断线/重连、文本/提示符、Telnet 语义和 MCP 外部兼容；网关逐操作契约不在本文件重复展开，参见 `docs/rewrite_workstreams/gateway_contract_matrix.md`。
- **结论**：本文件完成了当前源码和离线 fixture 的兼容盘点；没有把文件层证据写成真实玩家端到端证明，也没有宣称 TANGMEN 全面重写、全量内容迁移或正式服切换已经完成。

## 1. 兼容边界与证据分层

### 1.1 证据等级

| 标记 | 含义 | 本次使用方式 |
|---|---|---|
| `静态` | 当前文件、行号、配置或协议文本直接证明 | 证明字节格式、调用路径、字段和分支存在；不证明当前进程已加载 |
| `模拟/fixture` | Python 单测、socketpair、伪 Gateway 或离线投影 | 证明客户端状态机/编码处理在给定输入下的结果；不证明 FluffOS 运行时实现 |
| `隔离动态` | 独立 TANGMEN 副本、临时角色、独立端口和数据目录的真实交互 | 只证明该次隔离环境和角色；不外推到正式服或所有玩法 |
| `unknown` | 当前没有足够证据，或需要服务/客户端端到端观察 | 不得据此改写协议或宣称兼容 |

### 1.2 当前文件指纹（仅用于本次审计复现）

| 文件 | SHA-256 | 行数 | 角色 |
|---|---|---:|---|
| `ai/mud_client.py` | `BEFFA4EF10062DB95CE640386203C7DB542AC95C387D5305AC48841B98C1B676` | 832 | 3300 登录与 3310 客户端 |
| `ai/action_contract.py` | `84172C0B2D74A52F2DF1E614802DBC1F9B72EC5A28D650F26D75595F7A086267` | 1084 | 动作前置诊断、结果状态和后置验证投影 |
| `ai/mcp_server.py` | `8779D514E1684D0AD6011EDB4446DECBA541D8957A5AF95E5B5DEA8189936DD1` | 1649 | MCP 会话、工具和文本投影 |
| `TANGMEN/adm/daemons/logind.c` | `A5EF2B118091071AF548A86C4C5AF7F7A2BA724E92B3CDBC13879797DC639824` | 608 | 登录、建角、进入/重连 |
| `TANGMEN/clone/user/login.c` | `0397B98D5ED6DC0B5A319FCFE67406D5E7080C1959F4ADA8E9E6052D7F5AAE6D` | 81 | 登录临时对象 |
| `TANGMEN/clone/user/user.c` | `F4C1677C1E2491AF3BDB9C516E7BA7D98A07FC2A02FC50089BD880650E64E9AF` | 1222 | 玩家生命周期、限流、断线/重连 |
| `TANGMEN/feature/message.c` | `1383A5080084EFC09982F11CD71056085A254F48AD25FF71C1C374B659209574` | 182 | 消息、缓冲、提示符、AI 文本捕获 |
| `TANGMEN/feature/command.c` | `9F91AA4092F1626F8030FB1E9845A0ADF9FFAD07C0D712DEDA5D5DA5F1E6CAE2` | 191 | alias/命令 hook/`force_me` |
| `TANGMEN/adm/daemons/aigatewayd.c` | `32DAEA14F14DA0939F64966FEB079F7472ABDDAFAE78D59DDD040235F9A8511A` | 1503 | 3310 网关 |
| `TANGMEN/adm/daemons/aistated.c` | `01BE37B99D36BB04B297E2B3160259F13D561A50F490D3D23379D3311D969D60` | 1176 | 白名单快照/房间/动作 |
| `docs/ai-gateway-protocol.md` | `C1F1B30F8690475F67BDBA0FB814A9EB06000BFC04AB3D08540D17E244C77A09` | 190 | v1 线协议 |
| `ai/README.md` | `4250C457B2436BB850840725CC4D60CF3ED2BACD6D8BD9D17F087DC90330423A` | 198 | MCP 使用/兼容说明 |

指纹只描述读取时的文件版本；工作区可继续变化，使用前应重新计算。

## 2. 先厘清“Telnet”与实际登录通道

### 2.1 3300 是游戏自定义客户端协议，不是标准 Telnet

| 事实 | 证据 | 状态 | 兼容结论 |
|---|---|---|---|
| FluffOS 主端口为 3300 | `TANGMEN/config.hell:12-13` | 静态 | 真人客户端和 AI 连接 3300；不能假定 IAC 协商或标准 Telnet prompt。 |
| 登录对象先输出 `ver1.0,<challenge>`，随后等待版本验证 | `TANGMEN/adm/daemons/logind.c:70-101` | 静态 | 旧客户端必须保留 banner/验证顺序；不得把 banner 当 UTF-8 JSON。 |
| 账号字段用四段分隔串（账号、密码、cipher、email），成功标记为 `0007`，无角色为 `0008` | `logind.c:103-120`、`:188-227`；`ai/mud_client.py:181-190,250-291` | 静态 | `LoginClient` 发送 GB18030 字节并按 `0007/0008` 分支；新增字段只能追加或由兼容适配器转换。 |
| 新角色输入为性别、头像、显示名三段；非法名回到输入状态 | `logind.c:229-275` | 静态 | 创建流程必须允许重复提示/失败，不可把第一次写入当创建成功。 |
| 标准 Telnet 只出现在管理员 `telnet` 命令：创建 `/shadow/telnet` 后向外部地址发起连接 | `TANGMEN/cmds/adm/telnet.c:8-37`、`TANGMEN/shadow/telnet.c:116-209` | 静态 | 这是**出站远程 MUD 工具**，不是 3300 入站协议；“Telnet 兼容”需分别测试，不能用该 shadow 代替登录链路。 |
| 当前工作区无 3300/3310/23300/23310 监听进程 | 本次 `Get-Process`/`Get-NetTCPConnection` 检查 | 隔离动态（当前状态） | 没有当前运行服证据；不得把历史连接报告当现网证明。 |

### 2.2 角色对象与交互态

- 既有角色：`logind.c:188-205` 查找 body，若已有 link 会 `exec(old_link,user)`，写入登录成功标记后调用 `reconnect`；这会使旧客户端被踢出并复用同一 body。
- 新角色：`logind.c:207-226` 恢复存档；无存档返回 `0008`，随后 `get_char`；`logind.c:259-275` 初始化属性并延迟 `enter_world`。
- 进入世界：`logind.c:322-362` 建立 `link_ob/body_ob`，若 interactive 则 `exec(user,ob)`，调用 `setup()`、`save()` 和 `mycmds`；这不是只创建一个离线角色。
- 重连：`logind.c:474-494` 复用 body、`exec`、调用 `user->reconnect()` 并发送 `mycmds`/`look`；客户端必须把登录成功和“已经收到可交互世界输出”分开。
- 断线：`clone/user/user.c:329-368` 先 `remove_interactive()`，通知网关 `on_net_dead`，停止心跳或安排 dump；重连 `user.c:370-381` 恢复 interactive、调用网关 `on_reconnect`。因此登录 socket 是角色在线状态的一部分，MCP 进程退出会改变游戏状态。
- 当前 `LoginClient` 将 `char_id` 设为账号字符串（`ai/mud_client.py:281-282`），而 Gateway `bind` 仍以服务端返回的角色 id 为准（`ai/mud_client.py:577-589`）。账号和角色 id 在现有工程通常相同，但跨账号多角色/旧存档映射必须用隔离数据证明，当前为 `unknown`。

## 3. 玩家客户端兼容矩阵

状态列使用“证据状态/兼容处置”；`保持` 表示新实现必须继续提供旧语义，`适配` 表示可通过兼容层追加字段，`缺口` 表示不可用当前证据宣称兼容。

| ID | 兼容面 | 旧/权威行为与源位置 | 当前 AI/MCP 投影 | 证据状态 | 处置 |
|---|---|---|---|---|---|
| C01 | 建连与端口 | `config.hell:12-13` 为 3300；`ai/mud_client.py:192-205` 建 TCP 并保持 socket | `LoginClient.connected` 仅表示 socket 存在 | 静态+fixture | 保持端口可配置；不要把 connected 当“已进入世界”。 |
| C02 | banner/challenge | `logind.c:70-101` 输出版本 banner，验证失败断开 | `LoginClient.login:250-257` 等待 `ver1.0,` 和 GB18030 验证文本 | 静态+fixture | 保留字节顺序和超时；错误消息不回显完整敏感输入。 |
| C03 | 编码 | LPC/消息链按 GB18030；`logind.c:91-99`、`message.c:77-149` | `_decode`/`_send_raw`/`send_command` 使用 GB18030（`mud_client.py:103-109,254-261,314-359`） | 静态+fixture（`test_gbk_gateway.py`） | 保持按字节计长；所有新协议字段明确 UTF-8/GB18030 边界。 |
| C04 | 凭据分隔 | `logind.c:103-120` 用固定分隔符、严格四段 | `mud_client.py:53-54,259-261` 构造四段并加换行 | 静态 | 保持分隔符；不要在日志/报告中写密码。 |
| C05 | 登录成功/无角色 | `logind.c:201-226` 输出 `0007` 或 `0008`；`login.c:18-30` 启动 login daemon | `NeedCharacter` 与 `created` 分支（`mud_client.py:222-291`） | 静态+fixture | 兼容 0008 重试建角；任何未知标记保持失败/unknown，不伪装在线。 |
| C06 | 建角输入与出生 | `logind.c:229-275` 创建后 `call_out(enter_world,1,...)`；出生房间由内容决定 | `mcp_server.py:510-614,616-729` 检查登记区后执行 `mud_birth` | 静态+历史隔离动态 | 只在登记区发送出生命令；已有 born/startroom 时零命令；中间房间必须停止并人工核对。 |
| C07 | 既有角色踢线/重连 | `logind.c:190-205` `exec(old_link,user)`；`user.c:370-381` reconnect | `LoginClient.login` 只保持新 socket；`GatewayClient.bind` 有单控制者 epoch | 静态+fixture+历史隔离动态 | 保留“同一 body”语义；新控制者收到明确 `unbound/replaced`，旧控制器不得重取控制权。 |
| C08 | 交互可用性 | `logind.c:331-352` 设置 link/body、`exec`、`setup`；`feature/command.c:118-175` `enable_commands` 与路径选择 | 3300 socket 只 drain，3310 `force_me` 执行 | 静态 | 真人和 AI 共享 `command_hook`/alias；不得从 Python 复制第二套权威规则。 |
| C09 | alias/命令解析 | `feature/command.c:41-84` 先处理出口 alias、命令路径、监禁/频道；`:103-114` `force_me` 调 `process_input`/`command`/`write_prompt` | `GatewayClient.execute` 发送原始命令（`mud_client.py:605-606`） | 静态+fixture | 继续用 `force_me`；禁止直接调用 `main()`；命令字符串按玩家输入传递。 |
| C10 | 命令限流 | `clone/user/user.c:51-53,733-759` 每个偶数秒区间最多 30 条普通命令 | 现有 MCP 文档建议控制速率，`mud_execute` 不在客户端本地复制限流 | 静态 | 保留服务端限流；客户端遇到无回显不得盲重发，先读状态/事件。 |
| C11 | busy/input/edit | `aigatewayd.c:915-924` 明确拒绝 in_input/in_edit/busy；`message.c:125-148` 输入期间缓冲最多 500 条消息 | `mud_execute` 对网关前置错误和 transport unknown 分流（`mcp_server.py:821-884`） | 静态+fixture | `char_busy`/前置拒绝必须与命令已发送的 unknown 分开。 |
| C12 | 提示符/回显 | `feature/command.c:103-114` `force_me` 完成后写 prompt；`message.c:151-177` 维护 `written`、缓冲消息和 attach prompt | 登录客户端 `drain()` 原样收 GB18030；网关捕获同步 text | 静态 | 真人客户端可依赖 prompt；AI 不应以 prompt 作为完成证明；需隔离对比命令前后输出。 |
| C13 | ANSI/控制码 | `message.c:66-69` 日志去除少量 ANSI；普通交互消息保留控制码 | `clean_game_text`（`mcp_server.py:71-94`）去 CSI、自定义状态码、NUL/CR并压缩换行 | 静态+fixture | MCP 清洗只影响输出投影；`TANGMEN_RAW_TEXT=1` 才追加原文；结构化字段不清洗。 |
| C14 | 消息/推送 | `message.c:77-149` 非 interactive 走 relay；输入/编辑期进入 `msg_buffer`，否则 `receive` | `aigatewayd` 捕获 text；`Session` 缓存/去重事件 | 静态+fixture | 文本推送可能晚于 action response；以 seq/事件和快照对账，不能只看回显。 |
| C15 | 真人输入与 AI 输入同规则 | `feature/command.c:103-114` 两者最终都走 `process_input`→`command`；`ai-gateway-protocol.md:96-106` exec 使用 `force_me` | MCP `mud_execute` 传原命令；玩家输入走 3300 | 静态 | 规则一致性可由入口证明；当前没有把真人命令完整镜像到事件流（`docs/final-verification.md:75-76`），观测等价性为缺口。 |
| C16 | 断线/重连 | `user.c:329-381` `net_dead`/`reconnect`；`aigatewayd.c:1306-1310` 网关检测离线并 `gw_takeover` | `Session.mud_events` 返回 `disconnected/ended/gap`，不隐式重连 | 静态+fixture | 明确“登录重连”和“网关重新绑定”两步；旧 cursor 不跨 boot 复用。 |
| C17 | 角色接管/epoch | `aigatewayd.c:694-771` 同角色新 bind 替换旧 session、递增 epoch、发 `login`/`bound`；`aigatewayd.c:902-913` epoch 改变拒绝 exec | `GatewayClient._handle_line` 与 `Session._ingest_event` 处理 terminal/role race | fixture（`test_gateway_routing.py`、`test_event_reliability.py`） | 保持单角色单控制器；异角色 terminal 不应撤销当前绑定；切换后事件缓存隔离。 |
| C18 | 网关帧与字符计数 | `ai-gateway-protocol.md:31-60` `AIGW1 ... len`，len 是 GB18030 字节数；`aigatewayd.c:1197-1263` 按 len 消费 | `_send_frame` 编码后计 len，读线程逐行解 GB18030（`mud_client.py:682-690,736-769`） | 静态+fixture | 保留字节计数；增加跨版本 frame/partial read fixture。 |
| C19 | hello/bind/unbind | `ai-gateway-protocol.md:64-80`；服务端 `aigatewayd.c:694-796` | `GatewayClient.hello/bind/unbind`（`mud_client.py:569-594`） | 静态+fixture+历史隔离动态 | v1 原字段保持；新增 request/action correlation 只能追加。 |
| C20 | 事件顺序与回放 | `aigatewayd.c:798-852,1268-1331`；协议 `ai-gateway-protocol.md:108-145` | 网关 500/网桥 2000 缓存；`mud_events` 标 gap/boot/terminal（`mcp_server.py:958-1096`） | 静态+fixture | 旧客户端可继续按 `seq` 读取；新实现需要 stable `stream_id=(boot,char,epoch)`、oldest/next/gap。 |
| C21 | action response | `aigatewayd.c:869-987` 返回 `accepted/text/state_delta/pending`；`ai-gateway-protocol.md:96-106` 明确 accepted 非完成 | `mud_execute` 保留旧字段并加 `failure_reason`；`mud_action` 先诊断后验证；`action_contract.verify()` 追加 `result_state`、`transport_accepted`、`postcondition_status`、`retry_policy`、`authority_verified` 和 `authority` | 静态+fixture | 不改变旧字段语义；六态结果为 `precondition_rejected`/`accepted`/`executing`/`completed`/`failed`/`uncertain`；完成必须由与请求关联的权威后置状态或事件证明。无 correlation/authority 时，新调用方必须按 `result_state=uncertain` 停止；兼容旧客户端的 `verification.status` 可能仍保留历史 `completed`/`unknown` 投影，不能据此宣称完成。 |
| C22 | MCP JSON-RPC | `ai/mcp_server.py:1123-1240,1263-1410` 定义工具/参数/错误；`ai/tests/test_mcp_protocol.py` 验证 14 工具 | 当前 `tools/list`, `mud_connect`, `mud_bind`, `mud_birth`, `mud_snapshot`, `mud_room`, `mud_actions`, `mud_execute`, `mud_diagnose`, `mud_action`, `mud_events`, `mud_rules_*`, `mud_logout`；`mud_actions`/`mud_diagnose` 追加 `precondition_state`、`safe_to_execute`、`unknown`、`warnings`、`result_state`；`mud_action` 追加 `allow_uncertain`（默认 false） | 模拟/fixture | 保留 v1 工具名、必需输入和 `available`/`blocked_by` 兼容字段；旧客户端可忽略未知字段。`available=true` 只是“无硬阻塞”历史投影，`safe_to_execute=false` 时默认不发命令，只有显式 `allow_uncertain=true` 才解除未知前置安全门，且不等于成功或完成证明。当前 `ai/README.md:81-83` 尚未同步这些新增 schema 字段，属于文档兼容缺口。 |
| C23 | 状态新鲜度 | `Session.mud_status` 只读本地状态（`mcp_server.py:768-778`）；`GatewayClient.ping` 存在但未公开为 MCP 工具 | `mud_status` 不保证 gateway/player 仍在线 | 静态 | 新版加 `observed_at`, `server_boot`, `binding_epoch` 或公开 readiness；现状不能当实时健康证明。 |
| C24 | 角色切换后的事件 | `Session.mud_bind` 清缓存/游标（`mcp_server.py:730-766`）；旧 terminal/迟到事件由 fixture 覆盖 | 当前回归测试通过角色切换、迟到 terminal、重连不隐式恢复 | 模拟/fixture | 仍需隔离两角色、真实 takeover、重启后的动态验证；缓存项应带 char/epoch。 |
| C25 | 错误与重试 | `mud_client.py:629-680` 超时会关闭连接防响应错配；`mcp_server.py:833-850` transport/internal 以 unknown 提示不重试 | 前置错误（`no_session`/`not_bound`/`char_offline` 或未知前置默认门）返回 `executed=false`、`verification.status=rejected`；timeout/closed/internal 等可能已发送的错误返回 `executed=true`、`verification.status=unknown`；`allow_uncertain=true` 只表示调用方确认风险 | 静态+fixture | 所有副作用命令需要 request/action id 或 unknown-stop；不得按网络异常自动重发。前置拒绝与 transport unknown 必须分开，后者先 reconcile snapshot/events，再决定是否继续。 |
| C26 | 秘密与客户端配置 | `ai/mud_client.py:134-159` 从 token 文件读取并校验；`ai/README.md:170-177` 规定密码/token 不落盘/不输出 | MCP `mud_connect` 传参；`TANGMEN_RAW_TEXT` 只影响文本 | 静态 | 文档、日志、测试输出继续脱敏；正式切换前单独核查 ACL/轮换。 |

## 4. 具体兼容差异、缺口与未知项

### 4.1 已证实可保留的兼容项

1. **3300 登录字节链**：banner → 验证 → 四段凭据 → `0007/0008` →（必要时）三段建角，当前源码与 `LoginClient` 顺序一致；编码均按 GB18030 处理。
2. **命令统一入口**：真人输入和网关执行最终都依赖 `process_input`/`command_hook`，`force_me` 保留 alias、`this_player()`、`notify_fail` 和 prompt 路径。
3. **MCP v1 表面**：工具名、必需参数和旧 action response 字段已有离线测试；新增字段应采用追加兼容。
4. **控制权事件**：当前 fixture 已覆盖 takeover、未绑定拒绝、延迟 terminal、角色切换缓存隔离和断线不隐式重连。
5. **文本编码测试**：已有 GB18030 多字节 trail `0x5C` 回归，避免网关 JSON 转义误判。
6. **动作安全门的兼容投影**：旧 `available`/`blocked_by` 字段仍保留；新 `precondition_state`、`safe_to_execute`、`unknown`、`warnings`、`result_state` 只追加到动作诊断。未知前置默认 fail-closed，旧调用方不会被强制改变协议，但新调用方不能把 `available=true` 当作可执行或完成。
7. **显式不确定执行**：`allow_uncertain=true` 已加入 `mud_action` schema，只有调用方明确确认未知前置时才解除门槛；它不授予权威权限，也不把 transport accepted 或快照变化升级为完成。

### 4.2 必须保留的玩家可见语义

- 登录 banner 与错误阶段；`0007`/`0008`/非法角色名的重试状态。
- `0007` 之后的 MOTD、`mycmds`、`look`、prompt 与服务器主动消息；它们不等同于动作完成。
- `net_dead` 后的角色状态、重连提示、同角色踢线和“一个 body”语义。
- 原有命令别名、门派/房间 add_action、监禁/频道分支和命令限流；AI 只能复用，不得在 Python 另造权威规则。
- GB18030 字符、颜色/ANSI 和消息顺序；MCP 清洗只在输出层发生。

### 4.3 当前证据不足或需要兼容层的差异

| 缺口 | 证据边界 | 对玩法/存档/协议的影响 | 最小处理 |
|---|---|---|---|
| 账号 id 与角色 id 是否一一对应 | `LoginClient` 固定 `char_id=account`（`mud_client.py:281-282`），服务端 `find_body` 按 id 查找 | 多角色账号或旧存档可能 bind 错角色 | 登录成功后以 `hello.chars`/`bound.char` 为权威；不要把 account 当角色 id 写入存档 |
| 标准 Telnet 协商与现代客户端显示 | 3300 是自定义协议；`shadow/telnet.c` 是出站工具 | 直接用 telnet 客户端可能卡在 banner/编码/控制码 | 维持现有客户端适配器；新增独立 Telnet 兼容层前先隔离抓包 |
| 真人输入是否完整进入事件流 | `feature/command.c` 事件 hook 未实现（`final-verification.md:75-76`） | AI 看不到真人命令本身，只能看结果/文本/快照 | 加 command event 时保留旧流；先定义脱敏、顺序、回放和权限 |
| Prompt 与 capture 的边界 | `force_me` 之后调用 `write_prompt`；gateway capture/response 由 `aigatewayd` 组合 | prompt 可能被当成命令成功信号，或遗漏在异步文本 | 隔离测试记录 byte stream、action response、text event 三者，不用 prompt 作后置证明 |
| 未知/延迟效果 | `accepted` 非完成；`pending` 当前为 0 | 超时重试可能重复消费/移动/战斗 | action ledger + idempotency key；没有 ledger 时 unknown-stop |
| 动作可用性与未知前置 | `action_contract.diagnose()` 保留 `available` 作为“无硬阻塞”投影；无硬阻塞但存在 unknown 时仍可能 `available=true`、`precondition_state=uncertain`、`safe_to_execute=false` | 背包负重、技能/物品状态、`valid_leave`、随机逃跑等未被快照或权威规则确认时，直接执行可能重复消费或误判路径 | 新客户端以 `safe_to_execute` 为门槛；未知项记录 `unknown`/`warnings`，默认不发命令。若明确选择 `allow_uncertain=true`，仍必须按结果 `uncertain` 和 authority 证据收敛，不能当作完成 |
| 后置完成证明 | `verify()` 对无 authority correlation 的快照变化返回新 `result_state=uncertain`、`authority_verified=false`，同时保留旧 `status` 兼容投影 | 只看到房间/属性变化不能证明由本动作造成；随机、延迟或并发修改会造成假完成 | 建立 request/action correlation 与 LPC 权威 `can_*`/后置检查；在此之前 `postcondition_status` 不足时统一 unknown-stop |
| 跨网关重启续读 | `server_boot` 只在内存，事件 seq 重置 | 旧 cursor 不能安全接续 | 要求 `(server_boot,char,epoch)` stream id，暴露 oldest/next/gap |
| 状态/权限动态变化 | `aistated` 白名单快照、`actions.complete=false` | 房间 add_action、门禁、NPC 话题可能漏枚举 | 继续以服务端 `can_*`/后置验证为权威；静态 action 仅提示 |
| 端口监听策略 | 驱动层 `socket_bind` 仍可能是 `0.0.0.0`，accept 时过滤非回环 | 生产网络暴露面、旧客户端远程访问不确定 | 真实服启动后核对 listen/peer 过滤；不把文档/静态代码当 OS 证明 |
| 多客户端/角色切换 | 需要两个真实客户端和独立临时角色 | 迟到 logout、重连、旧事件可能污染新角色 | 隔离服执行 C17/C24 测试，失败即阻断发布 |

## 5. 最小隔离端到端验收用例

以下用例只能在独立复制的 `TANGMEN`、独立数据目录、临时账号/角色、非生产端口执行。密码只保存在进程内；报告只记录结果，不记录密码或 token。当前工作区没有 3300/3310 或 23300/23310 监听，故本节列为待执行，不能冒充本次已通过。

| 用例 | 操作 | 必须观察的玩家/AI 可见结果 | 失败处理 |
|---|---|---|---|
| P01 登录/建角/出生 | 启动隔离服；连接 3300；保存 banner、验证、`0008`、建角、`0007`、登记区和出生后房间 | 3300 文本与 `LoginClient` 同序；角色只有一个 body；出生后 `born/startroom` 与房间一致 | 任一阶段不一致则保留原档、停止动作，不重发未知命令 |
| P02 既有角色重连 | 临时角色断开再连；再用第二连接登录同 id | 原 body 恢复；旧连接提示被替换；新连接可输入命令 | 区分 link 踢线与 body 新建，禁止用静态 id 推断 |
| P03 编码/控制码 | 发送含中文、GB18030 trail `0x5C`、ANSI/自定义状态码的命令/消息 | 服务器收到原字节；MCP 清洗不破坏中文；`raw_text` 只在显式开关出现 | JSON/显示乱码即阻断镜像或协议变更 |
| P04 玩家/AI 同一命令 | 真人连接输入 alias、出口、忙碌命令；网关对临时角色发相同原文 | 两条路径进入同一 `command_hook`；结果差异可由身份/时序解释 | 不直接调用 `main()`；保留文本与快照差异 |
| P05 提示符与异步消息 | 在 `in_input`、编辑、busy、心跳和 `call_out` 延迟效果期间采集 raw byte stream、gateway events、snapshot | prompt、消息缓冲、action response、事件顺序可区分；后置状态能确认目标 | prompt 缺失/乱序/假完成时阻断客户端改版 |
| P06 接管/解绑 | 两个 GatewayClient 绑定同一临时角色，随后真人登录/断线/重连 | 旧 controller 收到 `unbound`，旧 exec 被拒；新 controller 明确 bind 后工作；不会隐式恢复 | 任何旧事件进入新角色流都阻断 |
| P07 断线/重连 | 网关连接断开、3300 登录 socket 暂停，再恢复；不自动重发最后 action | 返回 `disconnected/ended/gap`；重新 hello/bind 后用 snapshot+events 对账 | 不确定命令先停止，禁止盲重试 |
| P08 事件缺口/重启 | 让事件超过 500/2000 或重启隔离网关 | `dropped/gap/server_boot` 可见；旧 cursor 被标失效 | 缺 gap 证据则不能宣称可靠回放 |
| P09 MCP 旧客户端 | 运行 `initialize`、`tools/list`、旧字段请求、未知返回字段 | v1 工具和旧 response 字段保持；未知字段可忽略；错误分类稳定 | 破坏旧字段即需版本/适配层 |
| P10 端口策略 | 从 loopback 与非 loopback 地址连接 3310 | 仅 loopback 被接受，非 loopback 在 accept 阶段关闭 | 真实 OS 监听/过滤未验证前不得发布 |

## 6. 当前已运行的离线验证

本次没有连接正式服、读取真实角色、读取口令或 token，也没有启动/重启任何游戏进程。实际执行：

```text
py -m unittest discover -s ai/tests -p 'test_*.py' -v
=> Ran 106 tests in 0.091s; OK (exit 0)

py ai/tests/test_mcp_protocol.py
=> PASS initialize; PASS tools/list (14 tools); PASS rules search; PASS clean_game_text; RESULT: PASS (exit 0)

新增动作契约/网关安全门回归：
=> PASS unknown 前置投影；PASS `available=true` 但 `safe_to_execute=false`；PASS 默认 fail-closed；PASS `allow_uncertain=true` 显式确认后执行；PASS 无 authority 时快照变化不升级为完成；PASS 六种 `result_state` 与 `retry_policy`（均包含在上述 106 项中）

py -m py_compile ai/action_contract.py ai/mcp_server.py ai/mud_client.py
=> exit 0

py build/build_lpc.py --check
=> same adm\daemons\aigatewayd.c; same adm\daemons\aistated.c; same include\aigateway.h; exit 0

Get-NetTCPConnection -State Listen | filter {3300,3310,23300,23310}
=> no matching listeners observed
```

`docs/final-verification.md:13-28` 记录了 2026-11-19 一次旧的真实/隔离验证矩阵（登录、网关、出生、玩家冒烟、单控制器等）；它是历史证据，不替代本次运行服核查。`ai/tests/test_isolated_play.py:1-7,20-76` 明确要求独立 `23300/23310` 和独立数据目录；当前没有该 lab 监听，因此本次不把该脚本记为通过。

## 7. 兼容层与新契约建议

1. **版本与字节边界**：继续支持旧 3300 自定义登录；明确所有字段是 GB18030 字节还是 UTF-8 JSON。`len` 永远按编码后字节计，禁止字符数计长。
2. **角色身份**：`account`、`char_id`、`body_epoch` 三者分开；登录成功后以服务端 `bound.char` 为权威，旧客户端只收到兼容映射。
3. **控制权**：将 `(server_boot, char_id, binding_epoch)` 作为控制流身份；所有 `unbind/logout/reconnect` 带角色和 epoch，异角色/旧 epoch 事件不可撤销当前控制。
4. **动作结果**：保留 `accepted/command/text/state_delta/pending` 等 v1 字段；追加 `request_id/action_id/result_state/status/effect_state/postcondition/transport_accepted/postcondition_status/retry_policy/authority_verified`。统一使用 `precondition_rejected`、`accepted`、`executing`、`completed`、`failed`、`uncertain` 六态；没有请求关联的权威后置证明时，即使快照发生变化也只能是 `uncertain`/`unknown-stop`，不得隐式重发。`allow_uncertain` 只是一项显式调用方确认，不改变权威规则。
5. **事件恢复**：保留 `seq` 读取，追加 `stream_id/oldest/next/gap_reason/server_boot`；把 queue eviction、limit 截断、网关重启、角色终止分别编码。
6. **玩家接管**：真人输入继续经 `command_hook`；AI 解绑后不能自动恢复；接管必须显式 bind 并重新快照。若加入 command event，应定义脱敏和顺序，避免泄露密码/输入内容。
7. **文本层**：raw player stream、结构化 event text、MCP 清洗文本三层分离；任何 UI ANSI 清洗不得改变结构化字段或后置判定。
8. **状态新鲜度**：`mud_status` 追加观测时间和 readiness；`ping` 只证明网关 transport，不证明角色 interactive/动作完成。
9. **迁移与旧存档**：客户端兼容层不得修改角色存档字段；新字段应版本化、只读投影优先，迁移在独立副本核对后再切换。

## 8. 完成门槛与剩余风险

兼容工作面只有在 P01–P10 的关键路径在隔离服通过、旧 MCP 工具和真人客户端回归、事件/动作/控制权边界均有可重放证据，并与全量内容/存档/运维台账对齐后，才可标为“已重写并验证”。当前状态：

- **已验证**：静态协议和调用链；106 项离线 Python 测试（含 action gate、unknown 前置、authority correlation 与无 authority 快照变化测试）；MCP 协议 fixture；GB18030 编解码 fixture；LPC 镜像 `--check`；当前无运行服监听的事实。
- **历史但非当前**：2026-11-19 文档记载的独立/真实链路 PASS；不可直接视为今天的生产状态。
- **未验证**：本次玩家端到端、真实 3300/3310 listener、多个客户端 takeover、断线重连、重启事件回放、标准 Telnet 客户端协商、所有 ANSI/终端类型、账号多角色映射。
- **发布阻断**：任何未知 action 的重试、事件 gap 未标记、terminal/角色混流、命令回显被当完成、GB18030 字节错位、或真人输入与 AI 规则分叉。

该审计文档只覆盖客户端/协议兼容工作面；整体 TANGMEN 关键系统并行重写仍需与世界、动作、战斗、内容、物品经济、存档和运维工作面统一集成、回归和全量查漏后再作总验收。

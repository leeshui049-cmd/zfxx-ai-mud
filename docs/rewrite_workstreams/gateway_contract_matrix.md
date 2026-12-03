# TANGMEN 网关—MCP 契约矩阵（v1 实际基线）

- 日期：2026-11-20
- 范围：`TANGMEN/adm/daemons/aigatewayd.c`、`TANGMEN/include/aigateway.h`、`ai/mud_client.py`、`ai/mcp_server.py`、`ai/action_contract.py` 与两组离线 fixture。
- 目的：把每个 3310 网关操作的输入、响应、push、发送顺序、错误/回放、MCP 投影、兼容影响和验证入口放在同一张契约矩阵中，供后续重写逐项对齐。
- 与 `runtime_ops.md` 的关系：`runtime_ops.md` 是运行时/故障恢复盘点；本文只做**操作级端到端字段矩阵**和**兼容集成边界**，不把已有故障结论再次扩写成运维报告。
- 证据范围：本轮只读源码、既有 fixture 与本地静态检查；不连接 3300/3310，不读取 token/password/存档值，不操作真实角色。

## 0. 先给结论

1. v1 的实际线帧是 `AIGW1 <op> <sid> <token> <len>\n` 加上恰好 `len` 个 GB18030 字节；服务端所有 response 和 push 共用 `type`、全局进程内 `seq`、`ts`、`ok` envelope（`aigatewayd.c:207-219`、`:1197-1263`）。
2. v1 没有 `request_id`、`action_id` 或幂等键。Python 因此用预期 `type` 配对响应，并用 `_req_lock` 保证一次只有一个 in-flight request；超时会关闭连接以避免迟到响应串到下一次请求（`mud_client.py:443-465`、`:629-680`）。
3. `seq` 不是可靠的线序，也不是只属于事件的 cursor：响应和事件都会递增它；`mud_client.py` 只把收到的最大整数写入 `last_seq`，不检测缺口、乱序或跨 boot（`mud_client.py:771-773`）。MCP 层另行维护事件 cursor，并明确把 response seq 排除在 `mud_events.latest` 之外（`mcp_server.py:1019-1023`）。
4. `action_result.accepted` 只代表 `force_me()` 返回值；它不代表动作目标达成。服务端返回 `state_delta`，延迟结果依赖后续事件/快照；`mud_action` 的 `completed/rejected/unknown` 是 Python 侧前后快照验证，不是网关响应字段（`aigatewayd.c:855-987`、`mcp_server.py:821-884`、`action_contract.py:640-665`）。
5. 事件队列按角色在进程内保留，当前上限为 500；断开、接管、`quit`/`gw_release` 会清除绑定与队列。`EEWOULDBLOCK` 也被当作写成功，且 `on_write()` 为空，所以“已经入队/已调用 socket_write”不能写成“客户端已收到”（`aigatewayd.c:456-468`、`:529-582`、`:394-454`）。
6. 因而当前可承诺的是 **at-most-one in-flight + 超时后不盲重试 + snapshot/event 对账**，不能承诺请求级关联、exactly-once、动作幂等或断线后的 durable replay。后续协议应保留 v1 字段并只追加可选关联字段。

## 1. 共用线协议和状态词汇

### 1.1 帧与 envelope

| 层 | 当前字段/格式 | 当前语义 | 代码证据 |
|---|---|---|---|
| MCP → Python | JSON-RPC `tools/call`，工具参数在 `arguments` | MCP server 返回 `content[0].text` 中的 JSON；工具错误为 `isError=true` | `mcp_server.py:1263-1354` |
| Python → 3310 | `AIGW1 <op> <sid> <token> <len>\n` + raw payload | `len` 是编码后字节数；字符串按 GB18030；最大 65536 字节 | `mud_client.py:682-696`；`aigatewayd.c:1210-1229` |
| 3310 → Python | 每行一个 JSON 对象，按 GB18030 解码 | 必须是 object；坏 JSON 只记日志并丢弃，不生成协议错误 | `mud_client.py:736-770` |
| 共用 envelope | `v=1, seq, type, ts, ok`，另合并操作字段 | `seq` 从网关进程内 `gw_seq` 递增；response/event 不分 namespace | `aigatewayd.c:207-219` |
| 错误 | `type=error, ok=0, code, message, fatal` | `fatal` 目前只随 `gw_fatal()` 的坏帧/坏 token等路径表达；大多数游戏/绑定错误是非 fatal | `aigatewayd.c:470-485`、`:1215-1247` |

### 1.2 事件分流的实际判据

`GatewayClient._handle_line()` 当前按以下顺序分流（`mud_client.py:762-802`）：

1. `unbound`/`logout`：清除 `bound_char`；匹配 `unbound` 请求且 `reason` 为空或 `requested` 时才进入 response queue，否则作为 push event。
2. `error`：一律进入 response queue，由当前 request 抛出 `GatewayError`。
3. `room` 且没有 `data`：当作 room push；`room` 且有 `data`：当作 room response。
4. 其余 `RESULT_TYPES`（`hello/bound/unbound/snapshot/room/actions/action_result/events/pong`）：有 `_expect` 时进入 response queue，否则进入 event queue。
5. 其他 type：当作 push event。

这意味着 v1 把“response 还是 event”编码在 type/data/当前等待状态中，而不是在消息中声明 `kind=response|event`。新协议应追加 `kind`，旧客户端仍按 `type` 工作。

### 1.3 服务端发送顺序与 seq 规则

- `gw_reply()` 先调用 `gw_envelope()`，所以每个 response 都消耗一个全局 `seq`（`aigatewayd.c:470-479`）。`gw_push()` 同样先生成 envelope 再进入角色队列（`:529-547`）。
- `bind` 的源码顺序是先 `gw_push(login)`，再 `gw_reply(bound)`，最后 `gw_flush_one()`（`:751-770`）。因此 `login.seq < bound.seq`，但在线上通常先看到 `bound`、再看到被 flush 的 `login`；不能按 seq 把它们重排成请求完成顺序。
- `exec` 期间 capture hook 只入队；`action_result` 在 `force_me()` 返回后立即写出，事件通常在下一次 heartbeat flush（`:939-986`、`:1268-1333`）。所以事件可能在 response 之后到达，即使事件 seq 更小。
- `gw_flush_one()` 用 `sent[cid]` 抑制重复 live push，却保留同一 `evq` 给 `events?since=` replay（`:549-582`）。回放读取不会消耗 live cursor，但 disconnect/release 会删除两者。

### 1.4 实际 push event 集合

| type | 生成点/字段 | 当前可证明语义 | 备注 |
|---|---|---|---|
| `login` | `gw_bind()`，`char`；`aigatewayd.c:761-770` | bind 成功时入队 | 先入队、后发 `bound`，wire 顺序可能反过来 |
| `logout` | `gw_takeover()`，`char/reason`；`:621-636` | net_dead/reconnect/takeover 时直发并释放绑定 | 不是 `unbound` response；旧 session 失去控制 |
| `text` | `capture_text()`，`msgclass/text`；`:1353-1393` | 绑定角色收到非状态文本 | 单角色 3 秒同文去重，单条截断 `AI_MAX_TEXT` |
| `damage` | `record_damage()`，`stat/amount/who`；`:1395-1409` | 伤害记录 | 代码当前没有把它包装成统一 `action_id` 事件 |
| `death` | `record_death()`，`killer/reason`；`:1411-1424` | 死亡记录 | 只保留在当前进程队列窗口内 |
| `room` | `record_move()`，`from/to/short/exits`；`:1426-1443` | 移动后的房间 push | 与 room response 同 type，靠是否有 `data` 区分 |
| `command` | `record_command()`，`verb/arg/result`；`:1445-1459` | 代码显式调用 hook 时的命令记录 | 不等于 `exec` response，也没有 action correlation |
| `state` | heartbeat scalar diff，`changed`；`:1317-1325` | scalar watch 差分 | mapping/array 不比较（`:596-618`） |
| `heartbeat` | heartbeat，`ts/online`；`:1326-1331` | liveness/在线人数 | 不是 `ping` response |

`docs/ai-gateway-protocol.md` 中声明的 `combat/action/quest/reward/skill/level` 不能作为当前实现的稳定类型；本矩阵以源码中实际 `gw_push()` 调用为准。后续若新增类型，应同时给出 schema、source、delivery/gap 语义和 fixture。

## 2. 网关操作矩阵

每个小节都按同一组契约字段记录：**输入/帧、服务端响应 type、push 与发送顺序、错误/队列/replay、MCP 映射、兼容/重试风险、源码与 fixture、未决决策**。

### 2.1 `hello`

| 契约项 | 当前实现 |
|---|---|
| 输入/帧 | `op=hello`，`sid=-` 允许；payload `client=tangmen-mcp&protocol=1`。token 仍在帧头逐请求检查。 |
| 服务端响应 | `type=hello`：`sid/server_boot/protocol/heartbeat_ms/chars`；envelope 另含 `v/seq/ts/ok`。服务端为本连接创建新 sid，并清理本连接原绑定。 |
| push/发送顺序 | 正常只有 hello response。若同一 socket 重 hello，`gw_hello()` 释放旧绑定但不补发 logout；旧角色的进程内队列被清空。response 直接 `gw_reply()`。 |
| 错误/队列/replay | 坏 header/len/token 走 fatal error 或关闭；session 尚未成立时不做 sid 检查。hello 不提供旧 sid/cursor 恢复；`server_boot` 只在内存中生成。 |
| MCP 字段/状态 | `GatewayClient.hello()` 写入 `sid/server_boot/heartbeat_ms/chars`；`Session._ensure_gateway()` 保存 `gateway_boot`，发现 boot 变化时清空本地事件并标记 `gateway_boot_changed`。 |
| 兼容/断线/重试 | 旧客户端必须继续接受 `type=hello`；不能把 `chars` 当授权证明。socket close 后必须新 hello，旧 sid 不可复用；hello 超时关闭连接，不自动重用迟到响应。 |
| 源码/fixture | 服务端 `aigatewayd.c:666-692,1059-1077`；客户端 `mud_client.py:520-575`；MCP `mcp_server.py:466-495`。建议 socketpair fixture 注入 split hello、boot 变化、hello 后旧事件不可回放。 |
| 未决决策 | 新 envelope 是否追加 `kind=response/request_id/server_boot`；`chars` 的授权集合/数量语义；server readiness 与 boot id 是否需要独立 health 响应。 |

### 2.2 `bind`

| 契约项 | 当前实现 |
|---|---|
| 输入/帧 | payload `char=<id>`；服务端要求角色存在、`interactive()` 且有环境。 |
| 服务端响应 | 成功 `type=bound`：`char/name/sid`；当前代码未显式把 `seq` 放入 `extra`，但 envelope 的 response seq 存在。失败为 `error.code=char_offline`（缺参数也复用该 code）。 |
| push/发送顺序 | 先递增并入队 `login{char}`，再写 `bound` response，最后 `gw_flush_one()`。另一个 session 被替换时，旧 session 直发 `unbound{reason:replaced}`；旧队列/绑定随后清除。 |
| 错误/队列/replay | 同角色只保留一个 controller；绑定切换清理旧角色本地 watch/queue。旧 session 的 `unbound` 不是当前 bind response；没有 action/request correlation。 |
| MCP 字段/状态 | `GatewayClient.bind()` 用返回 char 或传入 char 设置 `bound_char`，用 `_binding_generation` 防止 takeover race；`Session.mud_bind()` 返回 `{bound:true,char}`，写 `_binding_seq` 并清除 pending bind。 |
| 兼容/断线/重试 | 新建角色时 `mud_connect()` 最多 12 次、每次 0.5 秒且只对 `char_offline` 重试；普通 bind 失败不自动重试。收到 takeover/logout 后必须显式重新 bind；不能因看到迟到 bound 而恢复旧权威。 |
| 源码/fixture | 服务端 `aigatewayd.c:694-771,723-735`；客户端 `mud_client.py:577-589,762-788`；MCP `mcp_server.py:730-766`；现有 `test_gateway_routing.py:94-115`、`test_event_reliability.py:171-204`。 |
| 未决决策 | bind response 是否明确带 `epoch/binding_seq/stream_id`；principal→account→char allowlist；旧 session 的终止事件是否需要 durable replay 与审计因果。 |

### 2.3 `unbind`

| 契约项 | 当前实现 |
|---|---|
| 输入/帧 | payload 为空；只要 sid 有效即可 dispatch，未绑定时也会返回 unbound。 |
| 服务端响应 | `type=unbound, reason=requested`；绑定存在时先释放 `binds`、清理角色 temp/watch/queue，再写 response。 |
| push/发送顺序 | 释放本身不产生独立 login/logout push；匹配 `_expect=unbound` 且 reason 为 requested 的消息进入 response queue。并发排队的下一个请求要等该 ack 后才读取。 |
| 错误/队列/replay | sid 不匹配先 `no_session`；释放会删除角色事件历史，因此 unbind 后不能用同一角色的旧 cursor 做网关 replay。 |
| MCP 字段/状态 | `GatewayClient.unbind()` 只请求 response；`_handle_line()` 在把 ack 放入 response queue 前清除 `bound_char`/递增 generation。MCP 没有公开 `mud_unbind` 工具；`mud_logout` 使用 quit。 |
| 兼容/断线/重试 | ack 超时后客户端关闭连接，不能重发 unbind 来推断旧释放状态；如果收到非 requested unbound，应视为 push/terminal。 |
| 源码/fixture | 服务端 `aigatewayd.c:773-783,427-454`；客户端 `mud_client.py:591-594,775-788`；现有 `test_gateway_routing.py:66-92`。 |
| 未决决策 | 是否单独暴露 `mud_unbind`；unbind 后是否保留只读 stream；是否给 release 一个明确的 terminal event 与 reason。 |

### 2.4 `snapshot`

| 契约项 | 当前实现 |
|---|---|
| 输入/帧 | payload 为空；要求当前 fd 仍绑定并通过角色 epoch 校验。 |
| 服务端响应 | `type=snapshot`，外层 `data` 为白名单投影；`data.meta` 含 `ts/server_boot`。快照包含 identity/demographics/level/attributes/vitals/state/room/skills/inventory/equipment/money/quest/summary 等投影。 |
| push/发送顺序 | 正常直接写 snapshot response，不主动 flush 事件；已有 heartbeat/push 可以与 response 交错。takeover 场景先有 logout push，再 snapshot 返回 not_bound error。 |
| 错误/队列/replay | 未绑定/epoch 失效为 `not_bound`；角色 offline 为 `char_offline`。快照不是事件 replay，不能证明某个 exec 已提交；`state_delta` 与完整 snapshot 仍可能只覆盖 scalar。 |
| MCP 字段/状态 | `GatewayClient.snapshot()` 解包 `.get("data")`；`Session.mud_snapshot()` 保存 `last_snapshot`。`mud_connect` 连接后尝试快照但快照失败仍返回连接结果；`mud_action` 用它做前后验证。 |
| 兼容/断线/重试 | snapshot 是恢复流程中的对账步骤，但断线时 `_require_bound()` 先阻止调用；应先新 session/bind，再 snapshot。超时关闭连接，不能把空快照当成功。 |
| 源码/fixture | 服务端 `aigatewayd.c:989-1010`；状态投影 `aistated.c:758-817`；客户端 `mud_client.py:596-598`；MCP `mcp_server.py:780-787`；现有 takeover fixture `test_gateway_routing.py:53-64`。 |
| 未决决策 | 增加 `snapshot_version/as_of_event_seq`；集合字段如何声明“未观测/未变化”；action ledger 与快照提交点如何关联。 |

### 2.5 `room`

| 契约项 | 当前实现 |
|---|---|
| 输入/帧 | payload 为空；要求绑定。 |
| 服务端响应 | `type=room,data={path,short,long,outdoors,no_fight,exits,objects}`；房间对象使用 per-snapshot `self/e1/n1/o1` 等 sid。 |
| push/发送顺序 | 移动 hook 生成同 type 的 `room` push，但字段是 `from/to/short/exits`，没有 `data`；response 与 push 只能靠 data 存在性区分。exec 产生的 room push通常在 action_result 后由 heartbeat flush。 |
| 错误/队列/replay | 未绑定为 `not_bound`；room push 进入角色队列并受 500 上限/断开清理影响；重放仍返回 event envelope，不会变成 room response。 |
| MCP 字段/状态 | `GatewayClient.room()` 解包 `.get("data")`；`Session.mud_room()` 原样返回；`mud_actions` 额外取 room 做出口诊断；`mud_action(go)` 用 snapshot.room.path 验证。 |
| 兼容/断线/重试 | 旧客户端必须保留 `room` 的双形态判据；新客户端应使用 `kind`。超时只表示 transport unknown，不应因“没收到 room event”判定移动失败。 |
| 源码/fixture | 服务端 `aigatewayd.c:1012-1031,1426-1443`；状态投影 `aistated.c:820-925`；客户端 `mud_client.py:599-600,792-795`；MCP `mcp_server.py:789-819`；`test_action_tools.py:48-64`。 |
| 未决决策 | response/event 是否拆成 `room_snapshot` 与 `room_changed` 或只追加 `kind`；对象 sid 是否需要 entity version；移动事件与 action_id 的因果关系。 |

### 2.6 `actions`

| 契约项 | 当前实现 |
|---|---|
| 输入/帧 | payload 为空；要求绑定。 |
| 服务端响应 | `type=actions`，`complete` 布尔值和 `data` 数组；每项常见字段 `id/kind/hint/source`。`aistated.query_actions()` 当前固定 `complete=0`，静态命令、出口、可见对象、item_desc、builtin 会被枚举到上限。 |
| push/发送顺序 | 正常只有 actions response；列举动作不执行命令、不产生动作事件。若另有 heartbeat/push，仍可能与 response 交错。 |
| 错误/队列/replay | 未绑定为 `not_bound`；查询不提供 replay cursor。`complete=false` 不是空动作，而是明确的枚举不完备。 |
| MCP 字段/状态 | `GatewayClient.actions()` 返回完整 response；`Session.mud_actions()` 取 `data` 后再读 snapshot/room，为出口项追加 Python `available` 与 `blocked_by`，保留 `complete`。 |
| 兼容/断线/重试 | `available/blocked_by` 是 MCP 增量字段，旧网关只需提供原始 action 项；不能把 Python 可用性诊断当作 LPC 权威守卫，真正执行仍可能被游戏拒绝。 |
| 源码/fixture | 服务端 `aigatewayd.c:1033-1055`；投影 `aistated.c:927-1101`；客户端 `mud_client.py:602-603`；MCP `mcp_server.py:796-819`；`test_action_tools.py:65-84`。 |
| 未决决策 | `complete` 的定义与分层枚举；将 `can_*`/`blocked_by` 下沉到 LPC；动作项是否需要 stable action id、版本和所需资源。 |

### 2.7 `exec`

| 契约项 | 当前实现 |
|---|---|
| 输入/帧 | payload 是玩家原样命令字符串，GB18030，不做 shell 转义；要求绑定、interactive、epoch 未变、没有 in_input/in_edit/busy，并且有 `force_me`。 |
| 服务端响应 | `type=action_result`：`accepted/command/text/state_delta/pending=0`。前置失败可能直接 `error`，游戏级拒绝则 `accepted=0` 加 text；`force_me` 抛异常为 `error.code=internal`。 |
| push/发送顺序 | `force_me()` 期间 text 被 capture 到临时 buffer，damage/room/state 等 hook 入 `evq`；返回后先写 action_result，事件通常待 heartbeat flush。`conn[fd]["exec"]` 防同连接重入，但没有 action id。 |
| 错误/队列/replay | `not_bound/char_offline/internal` 等错误无法说明命令是否在服务端产生效果；`in_input/busy` 是 `accepted=0`。`state_delta` 由 scalar watch 前后差分得到，mapping/array 不在其中。 |
| MCP 字段/状态 | `mud_execute` 输出 `accepted/command/text/state_delta/events`，文本可附 `failure_reason`；事件从 `_latest_seq` 起收集但不消费独立 `mud_events` cursor。transport timeout/closed 和非前置 gateway error 以 ToolError 返回“结果不确定”，不是统一结构化 status。 |
| 兼容/断线/重试 | **禁止基于 timeout/closed/internal 直接重发**；当前唯一可行恢复是新连接、显式 bind、snapshot+events 对账。v1 旧客户端应继续看到 `accepted/text/state_delta`；新字段只能追加 `action_id/status/effect_state`。 |
| 源码/fixture | 服务端 `aigatewayd.c:855-987,902-933`；客户端 `mud_client.py:605-606,629-680`；MCP `mcp_server.py:821-884`；动作验证 `action_contract.py:640-665`；`test_action_tools.py:86-100`、`test_event_reliability.py:218-230`。 |
| 未决决策 | 请求级 `request_id`、动作级 `action_id`、幂等键；`accepted/running/completed/failed/unknown` 状态机与 commit point；action status 查询/ledger 生命周期；超时后如何明确 rejected/not_received。 |

### 2.8 `events`

| 契约项 | 当前实现 |
|---|---|
| 输入/帧 | payload `since=<seq>`，可选 `limit=<n>`；服务端只接受整数，limit 非法或超上限回到 200。v1 wire 没有 `since_boot`。 |
| 服务端响应 | `type=events`：`events/latest/dropped`；`latest` 是该角色保留队列最后一个 event seq，不是全局 `gw_seq`。响应自身仍消耗一个全局 seq。 |
| push/发送顺序 | live push 和 replay 共享 `evq[cid]`；live 由 `sent[cid]` 去重，replay 不推进 sent。事件生成顺序与发送顺序可能不同；`gw_flush_one()` 在 heartbeat 才常规发送。 |
| 错误/队列/replay | 队列上限 500，早于保留窗口的 since 只能看到 `dropped`；`limit` 截断还会在查询时增加 drop，重复读取可能重复计数。没有 `oldest_retained/gap/first_missing/server_boot` wire 字段；断开/release/takeover 会删除 queue。 |
| MCP 字段/状态 | `Session.mud_events()` 输入 `since/timeout_ms/since_boot`；`since_boot` 只在本地与 `gateway_boot` 比较并加入 `gateway_boot_changed`。输出 `events/latest/dropped/gap/gap_reasons/stream_state/terminal/gateway_boot`。隐式 cursor 用 `_cursor`，显式 since 不改变它。 |
| 兼容/断线/重试 | `mud_events` 不自动重连、不自动 bind；断线返回本地缓冲并标 `disconnected`/`gap`，terminal 后标 `ended`。跨 boot 的旧 cursor 不能当连续流；调用方必须先核对状态，再显式 bind。 |
| 源码/fixture | 服务端 `aigatewayd.c:798-852,529-582`；客户端 `mud_client.py:608-612,762-812`；MCP `mcp_server.py:390-455,958-1048`；`test_event_reliability.py:66-215`。 |
| 未决决策 | `event_seq` 与 response seq 拆分；stream_id=`(server_boot,char,epoch)`；oldest/latest/next/dropped/gap reason 稳定字段；queue eviction、limit truncation、restart、terminal 的统一 loss contract。 |

### 2.9 `ping`

| 契约项 | 当前实现 |
|---|---|
| 输入/帧 | payload 为空；只要求 sid 有效，不要求绑定。 |
| 服务端响应 | `type=pong`，`ts` 和 `uptime`，另含 envelope。 |
| push/发送顺序 | 直接写 pong；heartbeat push 不是 ping 的隐式 response，不能互换。 |
| 错误/队列/replay | no_session、bad token/frame 等仍适用；ping 不读取/确认事件队列，也不证明角色或登录 channel 健康。 |
| MCP 字段/状态 | `GatewayClient.ping()` 有封装，但 MCP tool catalog 没有公开 `mud_ping`；`mud_status` 只读本地 login/gateway/bound/boot/last_seq，不主动 ping。 |
| 兼容/断线/重试 | ping timeout 只证明 gateway transport 未在 deadline 内响应；不应把它当 action retry 信号或角色在线证明。 |
| 源码/fixture | 服务端 `aigatewayd.c:1114-1117`；客户端 `mud_client.py:614-615`；建议 socketpair fixture 验证 unbound ping、pong 与 push 交错。 |
| 未决决策 | 是否公开 `mud_ping`/readiness；pong 是否附 server_boot、queue depth、write health；心跳与业务事件的最小可观测字段。 |

### 2.10 `quit`

| 契约项 | 当前实现 |
|---|---|
| 输入/帧 | payload 为空；只要 sid 有效即可 dispatch。 |
| 服务端响应 | 若已绑定，先写 `type=unbound, reason=quit`，随后 `gw_quit()` 关闭 socket；未绑定直接关闭。绑定角色继续由 3300 login channel 保持 interactive，直到登录 socket 关闭。 |
| push/发送顺序 | `unbound{quit}` 是关闭前的 response-like line，不是持久 terminal event；`on_close()` 随后 `gw_forget()` 清除 session/queue。 |
| 错误/队列/replay | send/close 竞态可能使客户端收不到 unbound；disconnect 后旧 sid、角色绑定和事件历史均不可复用。 |
| MCP 字段/状态 | `GatewayClient.close(send_quit=True)` 最多尝试发送 quit，随后本地 `_abort()` 清空连接；`Session.close()` 同时清空 login/gw、char、boot、cursor、事件和 terminal；`mud_logout()` 返回 `{ok:true}`。 |
| 兼容/断线/重试 | quit 是终止操作，不应把超时后的是否解绑当作已确认；再次连接必须重新 hello/bind。若 login channel 未关闭，角色仍可能在线。 |
| 源码/fixture | 服务端 `aigatewayd.c:785-796,1119-1123`；客户端 `mud_client.py:550-565`；MCP `mcp_server.py:357-386,1065-1067`；建议 socketpair fixture 注入 close 前 response 丢失。 |
| 未决决策 | quit/unbind 的 terminal acknowledgement 与关闭语义；MCP logout 是否提供 transport result；角色在线但无 gateway controller 的状态查询方式。 |

### 2.11 非法操作与通用错误

| 场景 | 服务端当前行为 | 客户端/MCP 行为 | 兼容缺口 |
|---|---|---|---|
| header malformed/空/len 越界/缓冲超限 | `gw_fatal()` 返回 `error` 并关闭；payload 按完整 len 消费 | reader 收到 close，当前 request 变 `GatewayClosed` | 没有统一 `fatal`/close reason 的恢复协议 |
| token 不匹配 | `bad_token`，记录 fd 后 fatal close；不写 token | `GatewayError(code=bad_token)`，随后连接关闭 | token 只在启动读取，未定义 rotation/readiness |
| sid 不存在/不匹配 | `no_session` 非 fatal | 抛 `GatewayError`；MCP 多数路径包装成 ToolError | 无 request_id，error 与迟到 response 无因果关联 |
| 未绑定调用 snapshot/room/actions/exec | `not_bound`；exec 还检查 epoch/offline | `mud_snapshot/room/actions` ToolError；`mud_execute` 前置拒绝 | `not_bound` 与“命令已进入执行但 response 丢失”必须继续区分 |
| unknown op | `unsupported` 非 fatal | `_HINTS` 提示协议版本 | 新 op 只能追加，旧客户端必须能忽略未知字段而不是未知 type |
| force_me 内部异常 | `internal`，可能附 text | `mud_execute/mud_birth` 对非前置 error 记结果不确定 | 需要 action ledger/status，不可仅凭 error code 判未执行 |

服务端 dispatch 与 parser 证据：`aigatewayd.c:1059-1129`、`:1197-1263`；Python error 映射：`mud_client.py:467-477,722-732`；MCP 前置/不确定分类：`mcp_server.py:59-62,833-850`。

## 3. MCP 工具投影矩阵

网关操作不是 MCP 工具的一一映射：`mud_connect`、`mud_birth`、`mud_action` 会编排多个请求；`mud_status`、`mud_diagnose` 和规则工具不直接产生 3310 wire 操作。

| MCP tool | 发送链/输入 | 正常输出字段 | 失败/状态字段 | 兼容与验证 |
|---|---|---|---|---|
| `mud_connect` | 3300 login；然后 hello→bind；再 snapshot；`account/password/create_name/gender` | `char_id/created/room/text/needs_birth/next_step`，快照失败仍可能返回连接结果 | 0008 无 `create_name` 为 NeedCharacter；新角色 bind 只重试 `char_offline`；登录成功但 bind 失败不伪装已绑定 | `mcp_server.py:510-614`、`mud_client.py:210-291`；无 action id，连接重建不等于业务恢复 |
| `mud_status` | 无 wire 请求 | `login/gateway/bound/char/gateway_boot/last_seq` | 纯本地 view，不是 ping/新鲜度证明 | `mcp_server.py:768-778`；应明确字段 as-of 时间或提供 ping/readiness |
| `mud_bind` | ensure gateway（必要时 hello）→bind | `{bound:true,char}` | pending/terminal race 会拒绝恢复；显式调用才重新获得控制 | `mcp_server.py:730-766`；现有 takeover/role-switch fixture |
| `mud_birth` | snapshot 前置 → `north/out`（必要时）→ `washto`→`pianshu msx`→`born`→final snapshot | `ok/char/start_room/room/room_path/born/startroom/needs_birth/steps` | timeout/closed/internal 为不确定并阻止盲重试；前置不在登记区/已出生不发命令；每步只存 `accepted/text` | `mcp_server.py:616-728`；现有 `test_birth.py` 是 live test，本轮不运行；需 fixture 模拟中间断线/部分出生 |
| `mud_snapshot` | snapshot | 完整投影 mapping | ToolError；不把错误返回当空快照 | `mcp_server.py:780-787`、`aistated.c:758-817` |
| `mud_room` | room | room data | ToolError；同 type 的 room push由 GatewayClient 在更底层分流 | `mcp_server.py:789-794`、`aistated.c:820-925` |
| `mud_actions` | actions→snapshot→room；只读诊断 | `{complete,data[]}`，出口 action 增加 `available/blocked_by` | 诊断缺快照/房间时保留原动作；不代表 LPC 最终可执行 | `mcp_server.py:796-819`、`test_action_tools.py:65-84` |
| `mud_execute` | exec(command)；可 wait_ms 等待事件再 events(since=mark) | `accepted/command/text/state_delta/events`，可能 `failure_reason`、可选 `raw_text` | timeout/closed/非前置 error 抛不确定 ToolError；`accepted=false` 才是同步拒绝，不是所有未完成 | `mcp_server.py:821-884`；`test_action_tools.py:86-100`、`test_event_reliability.py:218-230` |
| `mud_diagnose` | snapshot→room→Python `diagnose` | `action/args/command/available/blocked_by/blockers/warnings/unknown/safety/expected_effect/verify_hint/requires_room` | 只读；`unknown` 代表快照不足或动作未注册，不是游戏已拒绝 | `mcp_server.py:886-894`、`action_contract.py:599-637` |
| `mud_action` | diagnose；若 available 则 exec；成功后 snapshot；Python `verify` | blocked 时 `{executed:false,diagnosis}`；执行后含 `diagnosis/result/verification` | verification `completed/rejected/unknown`；transport uncertain 为 `verification.status=unknown` | `mcp_server.py:896-956`、`action_contract.py:640-665`、`test_action_tools.py:31-64` |
| `mud_events` | events(since,limit默认省略)；`since_boot` 只本地比较 | `events/latest/dropped/gap/gap_reasons/stream_state/terminal/gateway_boot` | disconnected/ended/unbound 不自动恢复；local/gateway truncation 与 boot change显式 gap | `mcp_server.py:958-1048`、`test_event_reliability.py:66-215` |
| `mud_logout` | gateway quit（尽力）→login close；清理 Session | `{ok:true}` | 本地清理不等于服务端已收到 quit；旧 cursor/boot 清零 | `mcp_server.py:1065-1067,357-386`、`mud_client.py:550-565` |

### 3.1 `mud_action` 与 gateway `accepted` 的边界

这是最容易在重写中误合并的两个状态层：

```text
gateway action_result.accepted
    = force_me() 同步返回值

MCP mud_execute
    = accepted + text + scalar state_delta + 收到的事件

MCP mud_action.verification.status
    = Python 根据 before/after snapshot、text 和 accepted 得到
      completed | rejected | unknown
```

因此：

- `accepted=true`、没有 postcondition 证据 → `unknown`，不是 completed。
- `accepted=false` 或明确拒绝文本 → `rejected`，但 timeout/closed/internal 仍是 transport/执行结果不确定。
- `mud_action` 的 `verification.reason_code`（例如 `no_postcondition_evidence`、`accepted_false`、`no_exit`）是 MCP 契约字段；服务端 v1 不认识它。
- 新 action contract 应让服务端返回可选 `action_id/status/effect_state`，但保留旧 `accepted/command/text/state_delta`，并让 Python 在新字段缺失时继续使用当前验证路径。

## 4. 状态、cursor 与兼容投影

| 状态/字段 | 生产者 | 当前用途 | 不能误读成 |
|---|---|---|---|
| `GatewayClient.sid` | hello/bind response | 当前 TCP gateway session | 可跨重启恢复的 identity |
| `GatewayClient.server_boot` | hello | 检测 gateway boot 变化 | durable stream id |
| `GatewayClient.last_seq` | 所有收到的 envelope | 只记录最大 wire seq | 连续事件 cursor、无缺口证明 |
| `Session._latest_seq` | `_ingest_event()` | 事件最大 seq；供 exec 后抓事件 | response 的最新 seq |
| `Session._cursor` | `mud_events()` 隐式读取 | 默认调用的事件 cursor | 网关 `latest` 或 ack |
| `Session._dropped` | 本地 buffer trim | 本地丢弃累计 | 服务端可靠 drop total |
| `Session._terminal_event` | unbound/logout | 结束/接管状态 | 可自动恢复的 session |
| `snapshot.meta.server_boot` | aistated→snapshot | 业务快照携带 boot | action commit marker |
| `action_result.state_delta` | aistated `query_watch` diff | scalar before/after hint | 全量状态变更或成功证明 |

### 4.1 必须保留的 v1 字段

旧客户端和现有 fixture 依赖以下字段/行为，重写不能静默删除或改义：

- 帧头 `AIGW1`、op/sid/token/len、GB18030 payload、64 KiB 上限。
- response `type`、envelope `seq/ts/ok/v`；错误 `code/message/fatal`。
- `hello.sid/server_boot/heartbeat_ms/chars`、`bound.char/name/sid`。
- `snapshot.data`、`room.data`、`actions.complete/data`。
- `action_result.accepted/command/text/state_delta/pending`。
- `events.events/latest/dropped` 与 MCP 的 `gap/gap_reasons/stream_state/terminal/gateway_boot`。
- MCP `mud_execute` 的 `accepted/text/state_delta/events` 和 `mud_action` 的 `verification.status`。

### 4.2 只追加的未来字段

建议先加可选字段，再逐步要求新客户端：

```json
{
  "kind": "response",
  "request_id": "...",
  "action_id": "...",
  "idempotency_key": "...",
  "server_boot": "...",
  "stream_id": "(boot,char,epoch)",
  "event_seq": 123,
  "status": "rejected|accepted|running|completed|failed|unknown",
  "effect_state": "..."
}
```

兼容规则：

1. v1 客户端忽略未知 JSON 字段，因此新增字段必须不改变旧 `type`/字段的含义。
2. 没有 `request_id` 的 legacy client 继续单请求串行，不提供自动重试幂等承诺；服务端应把它当作 legacy/no-idempotency。
3. 新客户端只有在看到 `kind`/`request_id`/`event_seq` 能力后，才启用并发或严格 correlation；否则沿用当前 `_req_lock`、timeout close、snapshot/event reconcile。
4. `status=completed` 不能仅由 `accepted=true` 推导；服务端必须定义提交点或明确返回 `unknown`。

## 5. 端到端未覆盖项与未决决策

### 5.1 P0：请求、动作与交付关联

- response/event 当前没有 request/action correlation；同 type 的 room response/push 还依赖 data 形态。
- `exec` 没有 action ledger、幂等键、action status 查询；driver restart 后无法区分未收到、执行中、已提交后 response 丢失。
- `gw_send()` 把 `EEWOULDBLOCK`/`EECALLBACK` 当成功并前进 `sent`，没有 outbound pending queue 或写完成确认。
- 决策：采用 request_id + action_id + idempotency_key 的可选 v2 扩展，还是另起操作 `action_status`；提交点由哪一层证明；ledger 保留到何时。

### 5.2 P0：事件流与恢复

- 事件与 response 共用 seq；当前客户端不检测乱序/缺口，MCP 只能用 boot/本地 trim/gateway dropped 推断 gap。
- queue/replay 是角色级进程内数据；disconnect/takeover/restart 后没有 durable history。
- server `events` 没有 `oldest_retained/latest_retained/next_seq/gap_reason/server_boot`；limit 截断会影响 dropped 计数。
- 决策：stream_id、event_seq、oldest/latest/next、稳定 dropped_total、gap reason 及 terminal 的字段命名和生命周期。

### 5.3 P1：动作和状态投影

- `query_watch()` 只比较 scalar，inventory/skills/quest 等集合变化不能靠 `state` diff 发现。
- `aistated.query_actions()` 固定 `complete=false`；Python 对出口的 `available/blocked_by` 是推断，不是游戏源码的最终守卫。
- `mud_birth` 是五步左右的多命令流程，当前没有中间步骤 action id、resume token 或状态对账 API；中间断线只能停下并要求人工核对。
- 决策：snapshot version/as-of-event；集合变更事件；LPC `can_* / do_* / verify_*` 下沉；birth 是否改为服务端事务/可查询 workflow。

### 5.4 P1：身份和能力

- `bind` 当前仅检查 online/interactive；`hello.chars` 是在线角色列表，不是授权证明。
- 公共 hook 只按角色 id 入队；没有 request principal/hook caller 的统一审计关联。
- 决策：principal→account→character allowlist、rebind epoch、`forbidden` 不泄露在线存在性，以及 hook 注入边界。

## 6. 仅 fixture/隔离实验的验证矩阵

真实 server/角色测试不属于本矩阵的通过条件。以下测试均可用 socketpair、假的 LPC mapping、mock `socket_write`、fake clock 和临时文件完成。

| ID | 操作/故障 | fixture 输入 | 必须观察的结果 | 现有入口/缺口 |
|---|---|---|---|---|
| G01 | hello split/粘包 | 分片 header、payload、两个 frame；boot 改变 | 每帧按 len 消费；新 boot 清除旧 cursor；无旧事件混入 | `test_gateway_routing.py:16-44` 覆盖 client reader 基础；需要 gateway parser fixture |
| G02 | bind/takeover race | bound 后立即 unbound/logout；旧/新 session交错 | 旧 controller 失权；新 bind 不被迟到 terminal 复活；login/bound wire 顺序按实际记录 | `test_gateway_routing.py:53-115`、`test_event_reliability.py:171-204` 已覆盖主要客户端/MCP race |
| G03 | snapshot/room 双 type | room response 带 data；room push 带 from/to；两者逆序 | 新客户端按 kind/correlation；legacy 按 data 判据不串线 | 当前无专门 room 双形态 fixture |
| G04 | actions 不完备 | complete=false、出口/未知动作、snapshot/room 失败 | 保留原 data；available/blocked_by 只作诊断；不执行命令 | `test_action_tools.py:65-84`；缺少诊断失败 fixture |
| G05 | exec response 丢失 | fake `force_me` 改变状态后丢 action_result/抛 timeout | MCP 状态为 unknown；不自动重发；后续 snapshot/events 能对账 | `test_event_reliability.py:218-230` 覆盖 internal；缺少“已改变后 timeout” |
| G06 | exec response/event 逆序 | action_result、room/state/text 交错且 seq 逆序/重复 | accepted 不升级成 completed；事件按 event_seq 去重；相关 action 可查询 | 当前无 request/action correlation fixture |
| G07 | events truncation | 501 events、limit=1 重复读、since 早于 oldest | gap/oldest/dropped_total 稳定；重复 query 不膨胀 | `test_event_reliability.py:87-106` 覆盖本地/gateway dropped；服务端 limit 语义缺 fixture |
| G08 | disconnect/boot | socket close、server_boot 改、old reader late event | `disconnected`/`gateway_boot_changed`/gap；不隐式 bind；旧 event 不撤销新 bind | `test_event_reliability.py:134-169,206-215` |
| G09 | birth 中间断线 | 第 N 个命令后 timeout/closed/internal，随后 snapshot 改变 | steps 保留；结果 unknown；不盲重试；能指出需核对的状态 | `test_birth.py:14-29` 是 live only；需纯 mock gateway flow |
| G10 | GB18030 边界 | payload 含多字节 trail byte `0x5c`、超 64 KiB | len 按字节；响应/text 不乱码或截断错位 | `test_gbk_gateway.py:1-40` 是 live only；需 socketpair 替代 |
| G11 | write backpressure | `socket_write` 返回 `EEWOULDBLOCK/EECALLBACK/error` | 未确认写出不推进 sent；错误保留/补发或明确 gap | `aigatewayd.c:456-468`；当前没有 LPC driver fixture |
| G12 | restart/ledger | driver restart 后新 boot；旧 action ledger 缺失 | old sid/cursor 拒绝；action 为 `unknown_after_restart` 而非 rejected | 当前协议无 action ledger/status |

## 7. 本轮可复现检查与边界

### 7.1 已运行（只读/离线）

```text
py build/build_lpc.py --check
same     adm\daemons\aigatewayd.c
same     adm\daemons\aistated.c
same     include\aigateway.h
exit status: 0
```

```text
py -m unittest ai.tests.test_action_contract ai.tests.test_action_tools ai.tests.test_event_reliability ai.tests.test_gateway_routing
Ran 43 tests ... OK
exit status: 0

py ai/tests/test_mcp_protocol.py
PASS initialize - protocolVersion/capabilities/serverInfo
PASS tools/list - 14 tools incl. mud_birth
PASS tools/call mud_rules_search - first=family.apprentice score=10
PASS clean_game_text - ...
RESULT: PASS
exit status: 0
```

### 7.2 未运行/不作为证据

- `ai/tests/test_birth.py` 与 `ai/tests/test_gbk_gateway.py` 需要真实登录/角色或真实 3310；本轮没有运行。
- 没有真实 socket/write callback、`EEWOULDBLOCK`、server restart、crash-save、restore、durable event replay 或 action ledger 证据。
- fixture 通过只能证明 Python 分流/状态机；不能把它升级成 LPC driver 的 delivery/exactly-once 证明。

## 8. 重写交付门槛（兼容优先）

1. 先保持 v1 framing、GB18030、旧 response fields 和 `type/seq`，再以可选字段增加 correlation；旧客户端在新字段缺失时仍走当前串行/不重试路径。
2. 先统一 `unknown/gap/boot_changed` 的可观察状态，再实现 action ledger/idempotency；没有 commit point 时必须返回 unknown。
3. 先把 live/replay 变成一个有写完成确认的 outbound stream，再扩展 event type；不得把 `EEWOULDBLOCK` 继续当作 delivered。
4. 先让 `mud_action` 与 gateway action status 对齐，再把 `blocked_by`/verify 下沉到 LPC；不能把 Python 诊断结果伪装成服务端拒绝理由。
5. 每次协议或镜像变更必须重跑本节离线命令、G01–G12 中受影响 fixture，并保留新的 boot/cursor/action 对账证据；真实服务证据仍需单独记录。


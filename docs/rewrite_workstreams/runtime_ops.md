# TANGMEN 运行时、网关可靠性与故障恢复盘点

> 盘点对象：`TANGMEN/adm/daemons/aigatewayd.c`、`TANGMEN/include/aigateway.h`、preload、驱动启动/配置、日志、保存/备份与现有协议/fixture 测试。
>
> 盘点边界：本次只读服务端源码、配置元数据、历史日志和离线 fixture；没有连接游戏端口、没有读取 token/credential 值、没有操作正在运行的 server/角色，也没有修改生产 LPC、配置或既有测试。
>
> 结论强度：以下“已证实”仅指源码/文件/离线 fixture 可观察到的行为；没有把源码推断当作真实服务端当前状态，也不宣称 exactly-once。

## 1. 执行摘要

| 严重度 | 发现 | 直接影响 |
|---|---|---|
| **P0** | `exec` 请求没有 request/correlation id，也没有 action idempotency key 或服务端结果账本；客户端只能按预期 `type` 串行配对。 | 超时发生在命令可能已产生效果之后时，重连/重试不能判断“未执行、已执行、执行中”；重复动作可能重复产生效果。当前只能声明 **at-least-once 风险/结果不确定**，不能声明 exactly-once。 |
| **P1** | `socket_write()` 返回 `EEWOULDBLOCK` 被当作成功；事件发送游标仍前移，且没有待发送缓冲/确认。 | 慢客户端或拥塞时响应/事件可静默丢失，客户端看到超时后可能误重试。 |
| **P1** | 事件队列是进程内、按角色绑定；断开、显式释放、接管/重连都会删除 `evq/drops/sent`。`logout` 是直发后再清队列，不能靠 replay 找回。 | 断线期间产生的事件、队列缺口和“已发生但未见到的动作结果”没有持久来源；恢复只能依靠快照/人工核对。 |
| **P1** | `seq` 是所有响应和事件共用的进程内全局号，且发送顺序可能违反序号顺序（`bind` 先入队 login，再发 bound 响应，再 flush login）。 | “按 seq 保序”不能作为当前线上的事实；响应和 push 事件无法靠 seq 做请求关联。 |
| **P1** | 监听先 `socket_bind(fd, 3310)`（驱动行为是通配地址），再以 `socket_address()` 做应用层拒绝；空/未知地址被 `gw_is_loopback()` 放行。`master.c:347-350` 的 `valid_socket()` 仍全局返回 1。 | 3310 的暴露面取决于驱动/防火墙和地址返回格式；源码没有 fail-closed 的绑定保证。历史 `aigateway.log` 已出现非回环连接被拒绝，但不是当前运行证明。 |
| **P1** | token 是共享秘密；`hello` 返回在线角色列表，`bind` 只验证角色在线且 interactive，没有角色/账号授权映射；网关公共 hook 没有 caller 白名单。 | 持有 token 的客户端可以尝试接管任一在线角色；事件注入/审计边界没有在网关层闭合。 |
| **P1** | 网关/会话/事件状态均在 `create()` 中清空，`server_boot` 只是随机启动标识；没有持久事件日志、动作状态查询或恢复账本。 | 驱动重启后 sid/seq/事件历史全部失效；MCP 只能感知 boot 变化，不能从网关恢复未决动作。 |
| **P1** | 保存路径使用 `assure_file()` + `save_object()` 直接写目标文件；crash dump 在 `ob->save()` 之前复制旧文件；备份只记录复制计数且不生成 manifest/checksum。 | 崩溃/断电/半写文件时缺少原子提交、版本和完整性验证，恢复结果不具备可证明性。 |
| **P2** | 实际 hook 只覆盖 text/damage/death/room/net_dead/reconnect；`record_command()` 没有生产调用，协议文档列出的 combat/action/quest/reward/skill/level 事件在网关代码中没有实现。 | 事件缺口必须显式返回并由 snapshot reconciliation 补齐，不能把“没有事件”解释成“没有变化”。 |
| **P2** | 3 秒相同文本去重、状态条过滤、8 KiB 截断均没有在事件中标记 `suppressed/truncated`。 | 重要但重复的提示可能被吞掉；消费者无法区分“无事件”和“策略丢弃”。 |
| **P2** | 没有帧级 deadline/rate limit；`seen` 在任意字节到达时更新，慢速 partial frame 可长期占用连接。 | slowloris/半包连接可占用 32 个连接名额并延迟运维判断。 |
| **P2** | 日志不记录 token，但也不记录结构化请求审计、动作耗时、队列丢弃原因、写阻塞和 driver boot/restart 关联。 | 故障诊断只能拼接 debug/aigateway/业务日志，无法回答“谁在何时对哪个角色发了什么请求、结果是否已提交”。 |

## 2. 已检查对象与可复现证据

### 2.1 网关/协议/部署对象

| 对象 | 证据 |
|---|---|
| 网关 daemon | `TANGMEN/adm/daemons/aigatewayd.c`（1503 行；socket、session、force_me、事件、heartbeat、hook）。 |
| 契约常量 | `TANGMEN/include/aigateway.h:7-15`：协议 v1、3310、payload 65536、events 500、text 8192。 |
| preload | `TANGMEN/adm/etc/preload:29-30` 同时 preload `aistated` 与 `aigatewayd`。 |
| 驱动登录/heartbeat | `TANGMEN/config.hell:12-24`：3300、2000 ms、`/log`；没有 3310 的 driver 配置项。 |
| 启动脚本 | `TANGMEN/start-64.bat:4-11` 只按进程名轮询并启动 `fluffos64/tangmen.exe config.hell`，没有端口/readiness/健康检查或失败退避。 |
| 共享 token 元数据 | 只检查了 `TANGMEN/adm/etc/aigateway.token` 的文件元数据和 ACL，未读取值；当前 ACL 观察为仅一个读取主体。应在部署时再次核对服务进程身份与该 ACL。 |
| 历史服务日志 | `TANGMEN/log/aigateway.log:1` 只有一条历史 `refused non-loopback connection`；`TANGMEN/log/debug.log:3-35` 记录过 preload 完成及 `0.0.0.0:3300` 接受连接。两者都不是 2026-11-19 当前 live health 证明。 |
| source/build 同步 | 运行 `py build/build_lpc.py --check`，实际输出：`same adm\\daemons\\aigatewayd.c`、`same adm\\daemons\\aistated.c`、`same include\\aigateway.h`。脚本只处理 `.c/.h`（`build/build_lpc.py:17-35`），不会校验 preload、config、token ACL 或运行中的已编译对象。 |

### 2.2 实际执行的只读/离线命令

```text
Get-Item TANGMEN/adm/daemons/aigatewayd.c,TANGMEN/include/aigateway.h,build/lpc/adm/daemons/aigatewayd.c,build/lpc/include/aigateway.h
Get-Acl TANGMEN/adm/etc/aigateway.token
py build/build_lpc.py --check
$env:PYTHONDONTWRITEBYTECODE='1'; py -m unittest ai.tests.test_event_reliability ai.tests.test_gateway_routing
```

离线 fixture 结果：`Ran 16 tests ... OK`。没有运行 `test_e2e.py`、`test_gbk_gateway.py`、`tmp/verify/*` 的 live 分支；没有连接 3300/3310。

## 3. 当前实际协议与状态机

### 3.1 帧、响应与 push 的实际区分

- 请求帧在 `aigatewayd.c:9-10` 注释中定义为 `AIGW1 <op> <sid> <token> <len>\\n` 加 `len` 字节 payload；解析和长度上限在 `aigatewayd.c:1197-1263`。
- `gw_envelope()` 在 `aigatewayd.c:207-219` 给**响应和事件**都放入 `v/seq/type/ts/ok`。因此当前线协议没有 `kind=response|event`，也没有 `request_id`/`causation_id`。
- dispatch 只接受 `hello/bind/unbind/snapshot/room/actions/exec/events/ping/quit`（`aigatewayd.c:1059-1129`）。`hello` 在 `:685-691` 返回 `server_boot`、heartbeat 和在线 `chars`；`bind` 在 `:694-770` 以角色 id 绑定 interactive body。
- MCP 客户端明确按预期 `type` 配对，并把“一次只能一个 in-flight 请求”和“超时关闭连接以免迟到响应错配”写在 `ai/mud_client.py:443-449`；请求核心在 `:629-680`。这解决了**本地线程错配**，没有解决 wire 上的请求身份或已执行动作的可查询性。

### 3.2 权限、session、epoch

- `gw_bind()` 只检查 `LOGIN_D->find_body(cid)`、`interactive(me)`、`environment(me)`（`aigatewayd.c:700-721`），再替换旧 controller（`:723-755`）；没有 token→account→character allowlist 或 role claim。
- 绑定时把 `ai/controller`、`ai/epoch`、`ai/bound_at` 写入 body temp（`:751-759`）。`gw_exec()` 检查 `interactive`、`is_net_dead`、`ai/epoch`、输入/编辑/忙状态（`:876-933`），这是当前有效的 stale-controller 防线。
- `aistated.c:25-34` 对 snapshot/room/actions/query_watch 只允许 ROOT_UID 或 `AI_GATEWAY_DAEMON`，这是良好的投影层权限隔离；但 `aigatewayd.c:1335-1483` 的 `capture_text/record_* /on_*` 是 public hook，没有同等的 `previous_object()` 白名单或审计字段。
- `master.c:346-350` 的 `valid_socket()` 无条件 `return 1`，说明 driver socket efun 本身没有进一步的调用者限制；3310 的实际防线仍是 token、peer 检查和网关 session。

### 3.3 action dispatch 与“已接受”语义

- `force_me` 是唯一执行入口：`feature/command.c:103-114` 调用 `process_input()` 后再 `command()`；历史 root 检查已注释（`:106-109`）。
- `gw_exec()` 在 `aigatewayd.c:935-987` 清理 `notify_fail`、执行 `force_me`、捕获同步 text、取前后 scalar watch 差分并返回 `action_result`。`accepted` 是 driver 的返回值，不能证明目标达成；延迟效果仍可能在返回后发生。
- 由于 `gw_exec()` 没有 action id，超时/断线后无法调用网关查询“该命令是否提交”；恢复流程不得因为重连盲目再次发送原命令。

### 3.4 事件、序号、回放与缺口

**现有生产 hook：**

| 事件 | 源码证据 | 现状 |
|---|---|---|
| text | `feature/message.c:119-148` 调 `capture_text`；`aigatewayd.c:1353-1393` | 只对绑定角色入队；状态条过滤、相同文本 3 秒去重、单条 8192 bytes 截断。 |
| damage/heal | `feature/damage.c:27-126`；gateway `:1395-1409` | 数值事件；没有 action/causation id。 |
| death | `feature/damage.c:500-522`；gateway `:1411-1424` | 玩家/ NPC 分支均调用，但 gateway 仅对当前绑定 id 入队。 |
| room/move | `feature/move.c:202-225`；gateway `:1426-1443` | 生产类型名是 `room`，不是协议表中的 `move`。 |
| net_dead/reconnect | `clone/user/user.c:329-380`；gateway `:1461-1483` | 直接 takeover/release，优先保证 stale session 不能继续 exec，但不保留离线期间事件。 |
| command | gateway 有 `record_command()`（`:1445-1459`），但 `feature/command.c:25-93` 没有调用它。 | 玩家实际输入/force_me 解析没有生产 command event。 |

协议文档列出的 `combat/action/quest/reward/skill/level`（`docs/ai-gateway-protocol.md:121-136`）在 `aigatewayd.c` 中没有对应 producer；这必须标为“未观测/未实现”，不能把缺失当作稳定的空状态。

**队列和发送的实际行为：**

1. `gw_push()` 为角色追加全局 `gw_seq` envelope，超过 500 就从头丢弃并递增 `drops[cid]`（`aigatewayd.c:529-547`）。数组切片/拼接不是注释所称的严格 O(1)。
2. `gw_flush_one()` 只以 `sent[cid]` 防止重复 live push（`:549-582`）。`gw_send()` 把 `EESUCCESS/EECALLBACK/EEWOULDBLOCK` 都视为“已发送”（`:456-467`）；因此 `EEWOULDBLOCK` 时事件可能未写出却仍推进 `sent`（`:567-579`）。`on_write()` 是空实现（`:1187-1190`），没有补发队列。
3. `events?since=` 从当前 `evq[cid]` 过滤（`:798-829`）。当 `limit` 截短返回结果时，`drop` 会在每次查询把 `sizeof(out)-limit` 加到 `drops[cid]`（`:830-836`），同一游标重复读取可能重复计数；响应没有 `earliest_retained`、`gap`、`first_missing` 或 per-stream boot 字段（`:838-852`）。
4. `gw_forget()` 和 `gw_release()` 都删除角色的 `evq/drops`（`:394-415`、`:427-454`）；`gw_takeover()` 先直发 logout，再 release 并再次删除 queue/cursors（`:621-636`）。socket close 走 `on_close()`→`gw_forget()`（`:1192-1195`）。因此断开/接管后没有可回放的 durable event history。
5. `gw_bind()` 先 `gw_push(login)`（`:761-763`），再 `gw_reply(bound)`（`:765-769`），最后 flush（`:770`）。因此 `login` 的 seq 小于 `bound`，但可能在网络上晚于 `bound`；`gw_exec()` 期间 damage/room 等会先入队，`action_result` 也可能先发。当前 `seq` 只能作为“生成时的单调标记”，不是线序或请求关联。
6. `heart_beat()` 每 2 秒 flush，并每 15 beats（30 秒）对 scalar watch 做 diff、push heartbeat（`aigatewayd.c:1268-1333`）。`gw_diff()` 明确跳过 mapping/array（`:596-618`），所以库存、技能数组、任务对象等不能由该 reconciliation 单独发现。

## 4. 故障、权限与运维盘点

### 4.1 监听暴露与生命周期

- `gw_open_socket()` 使用 `socket_bind(fd, AI_GATEWAY_PORT)`（`aigatewayd.c:85-111`）；没有地址参数。协议文档也承认该 driver 行为为 `0.0.0.0`（`docs/ai-gateway-protocol.md:165-175`）。
- `on_listen()` 接受连接后才检查 peer（`aigatewayd.c:1155-1185`）。`gw_is_loopback()` 对空/未知/解析失败地址返回 1（`:1137-1152`），属于 fail-open；应改为绑定回环或未知地址拒绝，不能只依赖 NAT/防火墙。
- 连接上限 32、未绑定 idle 120 秒、绑定 idle 3600 秒（`:1277-1289`）。`on_read()` 每收到任意 partial bytes 就更新 `seen`（`:1202-1208`），没有 header/payload 完成 deadline 或字节速率门槛。
- `create()` 从 token 文件读一次，空 token 时停 heartbeat 且拒绝监听；成功监听只写一条文本日志（`:114-153`）。token 轮换、driver restart、daemon reload 没有在线 readiness/rotation 状态。

### 4.2 日志和审计

- `gw_log()` 只移除 CR/LF 后追加到 `/log/aigateway.log`（`aigatewayd.c:48-71`）；当前 bad token 日志只写 fd，不写 token（`:1243-1247`），这是正确的脱敏基线。
- 但成功 bind、每次 exec、请求耗时、结果/异常、event queue drop、EWOULDBLOCK、session takeover、boot id 没有结构化审计。`force_me` 的内部错误会被直接放入 `error.message`（`:964-971`），应按错误类别和长度截断，不把命令/凭据原文写入普通日志。
- 建议审计字段：`ts, server_boot, sid_hash, char_id, principal/role, request_id, action_id, op, outcome, latency_ms, event_cursor, dropped_count, error_code`；命令正文默认不记，必要时只记受限 hash/分类。

### 4.3 驱动重启、进程守护与持久状态

- preload 只保证启动时加载两个 daemon；没有独立网关 health/readiness。`start-64.bat` 的 `tasklist` 循环（`:4-11`）不能发现“进程存在但 preload/socket 失败”，也没有启动日志重定向、退出码、退避或端口冲突处理。
- `aigatewayd.create()` 把 `conn/sessions/binds/evq/drops/sent/epochs` 等全部初始化为空，并把 `gw_seq/gw_sidx` 置零（`:114-134`）。`server_boot` 仅内存随机生成；driver restart 后必须视为新 stream，旧 sid 和 cursor 均不可继续使用。
- `on_net_dead()`/`on_reconnect()` 触发 takeover（`aigatewayd.c:1461-1483`），而 `user.c:329-380` 同时 remove_interactive、停止 heartbeat/计划 user_dump、重连后再恢复。该路径保证旧 controller 被撤销，但没有“未决动作查询、事件补发、角色托管”机制。

### 4.4 角色/账号存档、崩溃与备份

- 用户文件路径是 `DATA_DIR "user/%c/%s"`（`clone/user/user.c:112-121`）；保存直接走 `assure_file(file+__SAVE_EXTENSION__)` 后 `save_object(file)`（`feature/save.c:3-14`），恢复直接 `restore_object(file)`（`:16-23`）。源码未见临时文件、rename、fsync、generation 或 checksum。
- `user.save()` 先保存 autoload/安全字段再调用 `::save()`（`clone/user/user.c:135-158`）；`user.restore()` 的 `sec_id` 校验整段被注释（`:161-196`），只要底层 restore 成功就继续设置 id。登录失败只输出错误并回到输入流程（`adm/daemons/logind.c:164-170`、`:209-215`），没有 manifest/备份候选选择。
- `INSTALL_CRASH_SAVE` 当前为 1（`include/config.h:6-8`）。master crash handler 先把已有 login/user 文件复制到 dump（`adm/single/master.c:64-88`），然后才调用 `ob->save()`（`:89`）；dump 可能早于最新内存状态。它也只覆盖满足两个文件都存在的 user，不覆盖网关事件/动作账本。
- daily backup daemon 在固定时间状态机执行（`adm/daemons/backupd.c:60-94`、`:96-135`），把整个 `/data` copy 到按日期目录（`:137-168`），七天后删除旧目录（`:170-194`）；没有复制清单、hash、fsync、恢复演练或“部分 copy 禁止上线”标记。dbased 以约 15 分钟 heartbeat 调 `ob->save()`（`adm/daemons/dbased.c:39-46`、`:132-139`），同样没有事务批次号。

## 5. 必须与 MCP/状态投影共同确认的契约

以下是服务端侧建议，不能单方面假设已经存在；与 root 正在处理的 MCP 事件语义合并时应保留 v1 兼容字段：

### 5.1 response/action contract

1. **保持 v1 framing，新增可选字段**：`kind: "response"`, `request_id`, `server_boot`, `sid`, `type`。旧客户端仍按 `type` 读取；新客户端必须按 `request_id` 严格配对。
2. `exec` payload 改为 `{action_id, command, client_deadline, idempotency_key}` 的新版本；v1 纯字符串保留为 legacy/no-retry 模式。服务端返回 `accepted` 之外的 `state: rejected|accepted|running|succeeded|failed|unknown`、`effect_state` 和 `action_id`。
3. 服务端必须保存 action ledger（至少在一次 driver 进程生命周期内，最好落盘）：`received → executing → committed|rejected|unknown`。相同 `idempotency_key` 只返回既有记录；超时后客户端先 `action_status(action_id)`/snapshot+event reconciliation，**不要直接重发**。若 ledger 丢失或 driver 重启，必须返回 `unknown_after_restart`，而不是推断未执行。
4. 需要明确提交点：`force_me` 返回不等于提交；人物/物品/货币/任务写入和对应事件必须在同一 action 事务标识下可关联。没有可验证的提交点时，契约只能声明“结果不确定”。

### 5.2 event/replay contract

1. 把当前 envelope 的 `seq` 拆成 `event_seq` 与 `response` 自己的 `request_id`；事件带 `stream_id=(server_boot,char,epoch)`、`event_id`、`causation_id/action_id`、`entity_version`、`observed_at`、`source`。
2. replay 响应至少返回：`oldest_retained`, `latest_retained`, `next_seq`, `dropped_total`, `gap`, `gap_reason`, `server_boot`。`gap=true` 时必须明确是 queue eviction、session reset、server restart、权限变更还是消费者 limit 截断；不能用重复查询累加 `dropped`。
3. 建立单一 outbound queue；`EEWOULDBLOCK`/`EECALLBACK` 只代表需要继续发送，不代表已交付。只有写完成回调确认后才推进 live cursor；replay 与 live push 使用相同的事件序列但不互相覆盖。
4. event type 先固定最小可证明集合：`text`, `damage`, `death`, `room`, `state`, `login`, `logout`, `heartbeat`, `action_phase`, `gap`, `terminal`。未实现的 combat/quest/reward/skill/level 不得伪装成已支持；状态投影提供 `snapshot_version`/`as_of_event_seq`。
5. 过滤、截断、去重应携带 `suppressed_count`, `truncated`, `dedup_key` 或 `loss_reason`；critical event（货币、物品、死亡、奖励、任务提交）不得按文本相同去重。

### 5.3 identity/permission contract

- `hello.chars` 改为仅返回 capability/数量或经授权的角色集合；token 只证明调用者是网关 client，不证明其拥有某角色。
- `bind` 需要明确 principal→account→character 的 allowlist/role，并把授权结果写入 session；rebind/takeover 产生可审计 reason。
- `aistated` 既有 ROOT/gateway caller guard 保留；网关公共 hook 增加受限 caller/签名，拒绝任意 LPC 对事件注入。权限失败返回稳定 `forbidden`，不泄露在线角色存在性。

### 5.4 reconnect/recovery contract

- 客户端发现 `server_boot` 变化、socket close、`gap=true` 或 `action_state=unknown` 时，顺序必须是：停止发送新动作 → 建立新 session → bind（若仍获授权）→ replay 可用 cursor → snapshot → 对比 action ledger/业务状态 → 仅在明确 `rejected/not_received` 时重发。
- `net_dead`/reconnect 不得自动复用旧 sid/epoch；角色在线但 controller 已被撤销时必须返回 `not_bound`。
- 任何恢复流程都不得因为连接重建自动重复可能已经产生效果的 `exec`。

## 6. 仅 fixture 的故障注入/回归矩阵

以下矩阵不连接 3300/3310、不读真实 token、不操作角色；可用 socketpair、假的 LPC mapping、mock `socket_write`/clock/file system 实现。现有 offline tests 已覆盖 F01/F02/F03/F04 的一部分（见 `ai/tests/test_gateway_routing.py:1-118`、`ai/tests/test_event_reliability.py:1-232`），但服务端语义仍需补齐。

| ID | fixture 故障/场景 | 应验证的不变量 | 当前缺口/门槛 |
|---|---|---|---|
| F01 | header 分片、payload 分片、两个 frame 粘包 | 每帧恰好消费 `len`；响应 type/request_id 不串线 | 现有 `test_gateway_routing.py:28-44` 只验证 client reader；补 gateway parser fixture。 |
| F02 | 空 header、非数字/负 len、超过 64 KiB、无换行慢速输入 | `fatal` 错误、连接关闭；partial deadline 后释放 fd | 源码有长度检查 `aigatewayd.c:1210-1263`，没有慢速 deadline。 |
| F03 | 错 token、token 轮换、token 文件空/权限不匹配 | token 不出日志；旧 token 明确失效；服务 readiness 可诊断 | `create()` 只启动时读取 `:114-153`；不支持在线轮换。 |
| F04 | `socket_write=EEWOULDBLOCK/EECALLBACK/错误` | 未确认写出不能推进 cursor；错误保留/补发或标 gap | 当前 `:456-467` 把 EWOULDBLOCK 当成功，`on_write` 空。 |
| F05 | exec 已改变 fixture state 后丢 action_result/超时 | 客户端得到 `unknown`，不自动重试；可用 action_id 查询 | 当前无 request/action id，也无 ledger。 |
| F06 | 相同 idempotency key 重发；不同 key 相同命令 | 同 key 只产生一个提交；不同 key 由策略决定并可审计 | 当前协议只有裸 command 字符串。 |
| F07 | response seq 与 push event 交错、逆序、重复 | 新 client 按 request_id/event_seq 分流；检测 seq gap，不静默排序成成功 | `bind` 顺序问题见 `:761-770`。 |
| F08 | 501 个事件、limit=1 重复查询、since 早于 oldest | `gap/oldest_retained/dropped_total` 稳定，不因读取次数膨胀 | 当前 `:830-852` 会把 limit 截断计入 drop。 |
| F09 | 两个 session rebind/takeover | 旧 session 立即失去 exec；新 session 获得新 epoch；reason 可审计 | 旧 session `unbound` 直发，事件历史被清除（`:723-735`, `:621-636`）。 |
| F10 | login channel net_dead、快速 reconnect、gateway socket 先断 | 旧 controller 不复活；未决 action 标 unknown；恢复先 snapshot/reconcile | `user.c:329-380` 与 `gw_takeover` 没有 durable pending state。 |
| F11 | driver restart/daemon reload | 新 boot、旧 sid/cursor 拒绝；客户端得到 boot_changed/gap | `create()` 清空所有 map、seq 置零（`:114-134`），没有服务端持久流。 |
| F12 | save 在写目标文件中途断电/driver crash | 旧 committed generation 或新完整 generation 二选一，不出现半文件 | `feature/save.c:3-22` 未见 temp+rename/fsync。 |
| F13 | restore 截断、旧版本、checksum 不符 | fail-closed，选择上一份 verified backup，记录原因 | `user.restore()` 安全校验被注释（`user.c:161-196`）。 |
| F14 | backup copy 中途失败、恢复前校验 | 无 manifest/hash/complete marker 的备份不可上线 | `backupd.c:137-168` 仅 copy/count，需补演练。 |
| F15 | peer 非回环、`socket_address()` 空/畸形、IPv4-mapped IPv6 | 未知地址拒绝；driver bind 结果可证明 | `gw_is_loopback()` 对空/解析失败返回 1（`:1141-1145`）。 |
| F16 | token client 绑定未授权在线角色、hook 假 caller | `forbidden` 且不泄露 chars；hook 拒绝注入 | `gw_bind` 只检查 online/interactive（`:712-721`）；public hook 无 caller guard。 |
| F17 | producer 不发 event 但 snapshot scalar/collection 变化 | gap/periodic snapshot 明示 reconciliation；不能判定“无变化” | `gw_diff` 跳过 mapping/array（`:596-618`）；command producer 未接入。 |
| F18 | text status filter、重复文本、超长 GB18030、尾字节 0x5c | truncation/dedup 可观测；JSON/GB18030 不损坏 | 当前截断/去重见 `:1363-1392`，已有 GBK fixture 但非本次运行。 |
| F19 | preload 缺 daemon、port occupied、进程仍在但 socket 未 ready | 启动脚本返回非 ready，不进入“可服务”状态；有 boot/readiness 日志 | `start-64.bat:4-11` 只查进程名。 |
| F20 | 日志注入、命令/错误含换行或敏感字段 | 日志单行、token/credential 永不出现，审计可关联但不泄密 | `gw_trim` 防换行（`:48-71`），但没有结构化 redaction/audit schema。 |

## 7. 机制建议的落地顺序

1. **先修交付/关联语义（P0/P1）**：request_id + action_id/idempotency、单 outbound queue、写完成后推进 cursor、明确 unknown/gap；同步更新 MCP 的“超时不重试”状态机。
2. **再修事件可靠性**：按 `(server_boot,char,epoch)` 的 durable/可回放 stream；保留 oldest/latest/原因；把未实现事件显式标记为缺口；将 critical 业务变化绑定 action_id 和 snapshot version。
3. **再收紧边界**：driver 层回环 bind 或防火墙硬规则；未知 peer fail-closed；token 轮换/服务身份检查；bind allowlist；公共 hook caller guard。
4. **再做存档事务**：generation + checksum + temp/rename（或 driver 支持的等价原子提交）；restore 先校验当前、再选择上一份 verified backup；备份 manifest/hash/complete marker；每次 driver crash/restart 做恢复演练。
5. **最后补运维可见性**：readiness/health、boot/daemon/preload 状态、队列深度/丢弃/写阻塞/动作耗时指标；启动脚本只在 3300/3310 ready 后报告成功，并对失败退避。

## 8. 恢复与回滚方案

### 8.1 网关/协议变更回滚

- 变更前保存 `build/lpc` UTF-8 镜像与部署后 GB18030 文件的 hash，并执行 `py build/build_lpc.py --check`；不要用 UTF-8 工具直接覆盖 `TANGMEN` LPC。
- 进入 drain：停止新的 `exec`，允许现有 response/outbound queue 完成；记录 `server_boot`、每角色 `event_seq`、`action_id` 状态和最后一次 snapshot。未完成 action 一律标 `unknown`，不自动重发。
- 先在独立 fixture/lab 通过 F01–F20，再部署；部署后只把“新 boot + readiness + 一个无副作用 snapshot/ping”当作健康证据，不把进程存在当作健康。
- 若出现 response 错配、写阻塞、event gap 或权限回归：停止新请求，恢复上一份 `build/lpc`/GB18030 对应版本，重新 `--check`，重启 driver/daemon，验证新 `server_boot`，然后对每个角色执行 snapshot/reconcile。旧 sid、旧 cursor、旧 action 未经 ledger 判定不得复用。

### 8.2 存档/崩溃恢复

- 只从带 `complete marker + manifest + checksum` 的备份恢复；当前 `backupd` 目录没有这些保证，必须先做离线验证/拷贝到 staging。
- 恢复顺序：停止写入 → 复制原始数据到隔离目录 → 校验 login/user/dbased 及版本 → 用 staging 做 restore smoke → 切换数据目录 → 启动 driver → 检查 preload/readiness → 只读 snapshot 对账 → 再开放 exec。
- 若当前文件与备份均无法校验，状态必须为 `restore_blocked`，保留原件与 crash dump，禁止用“再次登录/再次执行命令”掩盖不确定性。
- 现有 `master.c` crash dump 是“复制旧文件后再 save”的历史快照（`master.c:64-90`），只能作为候选恢复源，不能声称包含 crash 前最后内存状态。

### 8.3 兼容性原则

- 保留 v1 帧头、GB18030 payload、旧 `type/seq/accepted/text/state_delta` 字段；新增字段必须可选。
- 旧 MCP 客户端没有 request id 时，不提供自动重试承诺；服务端将其标记为 legacy/no-idempotency，客户端按现有“超时关闭连接、先 reconcile”策略处理。
- 新事件协议与 `aistated` 的 snapshot schema 一起版本化；任何字段/事件删除先发 `deprecated`/`gap_reason`，不静默改变含义。

## 9. 尚无的真实服务证据

- 没有在本次盘点中连接 3300/3310、发送 frame、绑定角色或运行任何 live action；因此没有新的握手、socket_write、EWOULDBLOCK、断线、driver restart、crash-save、restore 或 backup 成功率证据。
- 历史日志只证明曾经加载过 preload/监听过 3300，并曾拒绝过一个非回环 3310 peer；不能证明当前 listener 地址、服务身份、token ACL、端口可达性或角色状态。
- `py build/build_lpc.py --check` 和 16 个 offline fixture tests 已执行并通过；它们不覆盖 LPC driver 的真实 socket/write callback、save_object 原子性、FluffOS 崩溃恢复或跨进程持久事件。

**盘点结论：** 当前 v1 能提供“共享 token + 单角色 session + force_me + best-effort event queue + scalar heartbeat diff”，但不能提供请求级关联、动作幂等、断线事件可靠回放、持久恢复或 exactly-once。重写双方应先把 `unknown/gap/boot_changed` 作为显式状态落入共同契约，再扩展游戏事件和运维能力。

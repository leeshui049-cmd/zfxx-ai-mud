# TANGMEN AI 网关独立验证报告

- 日期：2026-11-19
- 验证者：独立验证子代理（只读审计 + 运行测试）
- 范围：`TANGMEN/adm/daemons/aigatewayd.c`、`aistated.c`、四个事件钩子、`ai/mcp_server.py`、`ai/mud_client.py`、协议/设计文档
- 方法：文档逐项核对、官方测试、Python 原始 socket 对抗测试、静态代码审查
- 约束：未修改任何源码；临时脚本仅写入 `./tmp/verify/`；本报告为新增文件
- 环境：Windows，FluffOS TANGMEN，3300/3310 监听中（PID 20648）；账号 `aibot001`，角色“小唐”，宝昌客栈
- 说明：任务描述里的“3310”是网关端口，不是源码行数；`aigatewayd.c` 实际 1378 行

> **后续状态（2026-11-19 20:50）**：本报告的 3 个高危问题（GB18030 尾字节 0x5C、3310 非回环可达、32 空闲连接打满）已在重启后的版本修复并复测；零值 `null`、事件历史、diff 噪声、`notify_fail` 静默失败也已修。当前 PASS 矩阵见 [final-verification.md](final-verification.md)。以下原始结论只对 `server_boot=6afeebf703536ea9` 负责。
>
> **收尾声明（2026-11-19）**：服务器即将重启。本报告的全部运行时结论均来自**重启前**正在运行的网关版本（`server_boot=6afeebf703536ea9`）。重启后若网关代码/配置有增强（尤其是 3310 绑定、GB18030 转义、连接超时），**未覆盖**，需以重启后的复测为准；本报告只对上述 boot id 对应的运行实例负责。

---

## 0. 结论

**总体判定：FAIL（v1 不能视为完成）。**

核心 happy path 是通的：官方 E2E、play_smoke、MCP selftest、py_compile 全部 PASS；认证、帧解析、会话/绑定、快照、heartbeat 的对抗测试也基本 PASS。但存在 3 个高严重度问题，其中 1 个会直接破坏协议 JSON、1 个违反“仅回环监听”的安全基线、1 个可被 32 个空闲连接打满：

1. GB18030 双字节字符尾字节为 `0x5C` 时，网关 JSON 字符串被错误转义，输出非法 JSON；桥接端丢弃该行并超时断连。
2. 3310 实际监听 `0.0.0.0`，本机通过 `198.18.0.147` 和 `198.20.176.1` 均可连入；协议要求只监听 `127.0.0.1`。
3. 连接表上限 32 且无空闲超时；32 个不说话的 socket 即可让第 33 个带正确 token 的请求被静默断开。

此外有若干中低严重度的协议偏离和文档/钩子问题，见 §3、§4、§5。

---

## 1. PASS/FAIL 矩阵

| 维度 | 结论 | 关键证据 |
|---|---|---|
| 官方 E2E（`ai/tests/test_e2e.py`） | **PASS** | login/hello/bind/snapshot/exec/events 六步全 PASS；`combat_exp=0`、`potential=99`、`vitals_keys=19` |
| 脚本游玩（`ai/tests/play_smoke.py`） | **PASS** | 8 条命令均返回；actions `complete=false`；宝昌客栈↔客店茶房移动事件正常 |
| MCP selftest（`py ai/mcp_server.py --selftest`） | **PASS** | `{"ok": true}`；login/gateway/bound 均 true；snapshot/exec/events 正常 |
| Python 编译（`py -m py_compile`） | **PASS** | 4 个文件全部 exit 0 |
| 认证：错误密码 / 错误 token | **PASS** | 错误密码被 3300 拒绝；错误 token 返回 `bad_token` + `fatal:true` 并断开 |
| 未 hello 直接 bind / 离线角色 bind | **PASS** | 前者 `no_session`；后者 `char_offline`（`fatal:false`） |
| 帧：半包 / 粘包 / 超长 / 非法头 / len 溢出 | **PASS** | 半包 hello 成功；两帧一次写入得到两个 pong；>65536 `too_large`；负/非数字/空/超长头 `bad_frame`；`4294967296` 也被 `too_large` 拒绝 |
| 会话/绑定：rebind / unbind / quit / 登录断开 / 重连 | **PASS** | 旧会话收 `unbound:replaced` 且 exec 被拒；`quit` 后登录角色仍可玩；登录断开后 exec `not_bound`；二次登录触发 `logout:reconnect` 且 exec 被拒 |
| 快照：零值 / 类型 / 无 null | **PASS** | 递归扫描全快照无 `null`；零值均为 int 0；`skills/inventory/equipment/room.exits` 均为数组；`room` op 含 `long/objects` |
| 事件：`events(0)` 含 login / `since` 单调 | **PASS** | login 在历史中；`since` 返回 seq 严格递增、无重复 |
| heartbeat / 30s state diff | **PASS** | 33s 窗口内收到 `heartbeat`（含 `ts/online`）与 `state`（`changed` 为 map，实测 food/water） |
| 事件契约完整性 | **FAIL** | `room` 事件缺 `exits`；`logout` 不进历史；`combat/action` 缺失；额外 `damage/death/command` |
| charset（GB18030） | **FAIL** | 常规中文正确（小唐 `d0a1ccc6`，UTF-8 不存在）；但 126 个 BMP 字符因尾字节 `0x5C` 破坏 JSON |
| 安全：回环绑定 / token ACL / 连接 DoS | **FAIL** | 3310 为 `0.0.0.0`；token 对 Authenticated Users 可读写；32 空闲连接打满 |
| 钩子安全（无 force/递归） | **PASS（有性能风险）** | 钩子只入队，不调 `force_me`/`command`，无递归；但 500 上限数组 `+=` 不是严格 O(1) |
| 文档一致性 | **FAIL** | `snapshot.md` 缺失；设计行号漂移；command 钩子未实现；rules 数量 20 vs 文档 17 |

---

## 2. 协议与实现逐项核对

### 2.1 响应字段

| 操作 | 协议要求 | 实现 | 结论 |
|---|---|---|---|
| `hello` | `sid/server_boot/protocol/heartbeat_ms/chars` | 全部返回，`protocol=1`、`heartbeat_ms=2000` | PASS |
| `bind` | `char/name/sid` | 全部返回 | PASS |
| `unbind` | `reason` | `requested`；`quit` 时额外发 `reason:"quit"` | PASS（额外字段无害） |
| `snapshot` | `data` | `data`，并额外加 `meta.ts/meta.server_boot` | PASS（额外字段无害；但 `snapshot.md` 缺失） |
| `room` | `data` | `path/short/long/outdoors/no_fight/exits/objects` | PASS |
| `actions` | `complete:false` + `data` | `complete=false` + 8 条动作 | PASS |
| `exec` | `accepted/command/text/state_delta/pending` | 全部返回；`pending` 恒为 0 | PASS 字段，偏离见 §4 |
| `events` | `events/latest/dropped` | 全部返回；默认 `limit=200` | PASS 字段，偏离/风险见 §4 |
| `ping` | `ts/uptime` | 源码实现；粘包测试收到两个 pong | PASS |
| `error` | `code/message/fatal` + 通用字段 | 通用 `v/seq/ts/ok:false` 齐全 | PASS |
| 通用信封 | `v/seq/type/ts/ok` | 所有观测消息齐全 | PASS |

### 2.2 错误码

| code | 协议 | 实现触发 | 结论 |
|---|---|---|---|
| `bad_frame` | 有 | 空头、超长头、非数字 len、畸形头，`fatal:true` 并断开 | PASS |
| `bad_token` | 有 | 错误 token，`fatal:true` 并断开 | PASS |
| `no_session` | 有 | 未 hello 直接 bind、旧 sid 请求 | PASS |
| `not_bound` | 有 | 未 bind / unbind 后 / 登录断开后 exec | PASS |
| `char_offline` | 有 | 离线角色 bind；**缺 char 参数也返回此码** | PASS（语义偏弱） |
| `char_busy` | 有 | **从未发出**；同角色重绑定直接替换旧会话 | 偏离：协议定义了但实现未用 |
| `too_large` | 有 | len>65536、帧缓冲溢出，`fatal:true` | PASS |
| `unsupported` | 有 | 未知 op | PASS |
| `internal` | 有 | 源码中 force_me 异常、force_me 不存在；未在对抗中触发 | 源码实现，运行未覆盖 |

### 2.3 事件类型

| 类型 | 协议 §4 | 实现 | 结论 |
|---|---|---|---|
| `text` | 有 | 有（`capture_text`） | PASS |
| `state` | 有 | 有（30s watch diff） | PASS |
| `room` | 有，字段 `from/to/short/exits` | 有，但只有 `from/to/short` | **FAIL：缺 `exits`** |
| `combat` | 有（未标 P1） | **无** | **缺失** |
| `action` | 有（未标 P1） | **无**；`pending` 恒 0 | **缺失** |
| `login` | 有 | 有，且进历史（`events(0)` 可见） | PASS |
| `logout` | 有 | 只发一次性 `logout`，随后清空事件队列 | **FAIL：不进历史** |
| `quest/reward/skill/level` | 标 P1 | 无 | 符合 P1 预期 |
| `heartbeat` | 有，30s | 有，30s，含 `ts/online` | PASS |
| `damage/death/command` | **协议未列** | 实现会发 | **未文档化事件** |

补充：`record_command`（`aigatewayd.c:1320-1334`）存在，但 `feature/command.c` 没有调用点；设计文档声称的 command 钩子未安装，属于死代码。

### 2.4 帧与 charset

- 帧头 `AIGW1 <op> <sid> <token> <len>\n`，`len` 为字节数：半包/粘包测试 PASS；GB18030 请求 `say 乗` 的 payload 长度按字节计为 6，网关正确接收。
- 超长：`len=65537` → `too_large`；`len=4294967296` 与 99999999999999999999 也被拒绝，没有整数溢出绕过；`len=65536` 会等待完整 65536 字节（符合协议）。
- 头部：空行、>256 字节、非数字 len 均为 `bad_frame` 并断开。
- charset 正向：快照里的“小唐”在原始响应中是 `d0 a1 cc c6`（GB18030），不是 UTF-8；请求/响应都没有做额外转码。
- charset 反向：见 S1-1，尾字节 `0x5C` 会破坏 JSON。

### 2.5 会话/绑定语义

| 场景 | 观测 | 结论 |
|---|---|---|
| hello 两次 | 新 sid 生效；旧 sid 请求 `no_session` | PASS |
| 未 hello bind | `no_session` | PASS |
| 离线角色 bind | `char_offline` | PASS |
| 同角色第二个网关会话 bind | 旧会话收到 `unbound:replaced`；旧会话 exec `not_bound`；新会话正常 | PASS |
| `unbind` | 返回 `unbound:requested`；exec `not_bound`；可重新 bind | PASS |
| 网关 `quit` | 网关 socket 关闭；3300 登录角色仍可 `look`（实测收到 606 字节文本） | PASS |
| 登录连接断开/quit | 4.5s 内网关解绑，后续 exec `not_bound` | PASS |
| 同账号二次登录 | 网关收到 `logout:reconnect`，后续 exec `not_bound` | PASS（接管语义正确） |
| 一角色一控制者 | rebind 替换旧会话；epoch 检查生效（源码） | PASS |
| `char_busy` | 未使用；替换而非拒绝 | 与协议“rebind replaces”一致，但错误码表形同虚设 |

---

## 3. Bug（按严重度）

### S1-1（高）GB18030 尾字节 `0x5C` 破坏 JSON，导致 exec 超时/事件丢失

**位置**：`TANGMEN/adm/daemons/aigatewayd.c:268-294`，`gw_json_str()` 的 279-280 行。

`gw_json_str` 按字节遍历字符串，把每个 `0x5C` 都转义成 `\\`，但没有识别 GB18030 双字节字符的尾字节。GB18030/GBK 的第二字节范围包含 `0x5C`。例如：

- `乗` U+4E57 → `81 5C`
- `‐` U+2010 → `A9 5C`

网关把 `81 5C` 写成 `81 5C 5C`。桥接端先按 GB18030 解码：`81 5C` 还原成“乗”，多出的 `5C` 变成反斜杠；随后 `json.loads` 把 `\"` 当成转义引号，字符串不再终止。

**实测原始字节**（exec `say 乗`）：

```
{"command":"say 乗\\", ... }   # 原始为 81 5C 5C 5C 22
```

**实测结果**：

```
RAW_LINE_JSON_FAIL JSONDecodeError Expecting ',' delimiter: line 1 column 22 (char 21)
[tangmen.mud_client] 网关返回了非 JSON 行：b'{"command":"say \x81\\\\",...}'
EXEC_TIMEOUT 2.01 s
```

影响：

- 任何包含这类字符的 `text`、`command`、事件字段都会变成非法 JSON；
- `mud_client` 的 `_handle_line` 捕获 `ValueError` 后直接丢行，请求等待超时并关闭连接；
- 事件行被丢时，网关端 `sent[cid]` 仍会前进，事件对客户端**静默丢失**；
- 受影响字符不止生僻字：BMP 中实测 126 个，包含 `‐`（U+2010）等标点/符号类字符。

**修复建议**：让 `gw_json_str` 按 GB18030 字符宽度遍历（与 `gw_cut` 相同的 1/2/4 字节判定），多字节序列整段原样拷贝，只对独立的 ASCII 双引号/反斜杠/控制字符做 JSON 转义；或先把 LPC 字符串解码成 Unicode 码点，再输出 `\uXXXX`。必须加回归测试覆盖全部 126 个字符（至少 `乗`、`‐`）。

### S1-2（高）3310 监听 0.0.0.0，违反“仅回环”安全基线

**位置**：`aigatewayd.c:98`：

```c
if (socket_bind(fd, AI_GATEWAY_PORT) < 0)
```

FluffOS 的 `socket_bind(fd, port)` 绑定所有接口。实测：

```
TCP    0.0.0.0:3300   LISTENING
TCP    0.0.0.0:3310   LISTENING
```

从本机非回环地址连接 `3310` 成功：

```
lan_ips=['198.20.176.1', '198.18.0.147']
reachable_on_3310=['198.20.176.1', '198.18.0.147']
```

协议 §7 明确要求 “Gateway binds `127.0.0.1` only”。当前状态下，同一 LAN 的主机可直连 3310；token 在明文帧里传输，一旦被嗅探即可控制任意在线角色。

**修复建议**：使用 `socket_bind(fd, AI_GATEWAY_PORT, "127.0.0.1")`（确认当前 FluffOS 版本支持地址参数），或至少用主机防火墙限制 3310 仅回环；修复后用 `netstat` 验收为 `127.0.0.1:3310`。

### S1-3（高）32 个空闲连接即可打满网关，且无空闲超时

**位置**：`aigatewayd.c:15`（`AI_GW_MAX_CONN 32`）、`1080-1099`（`on_listen`）；全文没有 `call_out`/`set_alarm`/空闲超时。

`on_listen` 在 token 校验之前就把连接放进 `conn`；超过 32 个时直接 `socket_close(nfd)`，不返回任何错误。攻击者（尤其结合 S1-2 的 LAN 暴露）可以开 32 个 socket 不说话，占满表项。

实测：

```
33RD_ABORTED ConnectionAbortedError [WinError 10053]
33RD_BYTES b''
33RD_CLOSED_WITHOUT_REPLY True
RECOVERED hello   # 关闭 32 个空闲连接后恢复
```

**修复建议**：在 heartbeat 中为每个连接维护 `last_read`，超过 N 秒无完整帧则关闭；限制单 IP 连接数；连接表满时返回明确的 `internal`/`too_large` 错误而不是静默 abort。

### S2-1（中）token 文件 ACL 不受限

**位置**：`TANGMEN/adm/etc/aigateway.token`；读取于 `aigatewayd.c:73-81`。

```
icacls TANGMEN\adm\etc\aigateway.token
NT AUTHORITY\Authenticated Users:(I)(F)
NT AUTHORITY\SYSTEM:(I)(F)
BUILTIN\Administrators:(I)(F)
BUILTIN\Users:(I)(RX)
```

`Authenticated Users:(F)` 包含读写；同机任意已认证用户都能读取 token。协议 §7 要求 “token file mode is restricted”。

补充：token 为 48 字符且含下划线，而协议 §2 写“alphanumeric, no spaces”；实际 token 不是严格字母数字，文档需修正（或生成时限制字符集）。

**修复建议**：`icacls ... /inheritance:r /grant:r "SYSTEM:(F)" "Administrators:(F)"`，运行账号单独授权；Unix 下 `chmod 600`；轮换当前 token。

### S2-2（中）`room` 事件缺 `exits` 字段

**位置**：`aigatewayd.c:1304-1318`，`record_move()`。

协议 §4 要求 `room` 事件含 `from/to/short/exits`；实现只发 `from/to/short`。实测事件键：

```
['from','ok','seq','short','to','ts','type','v']
```

**修复建议**：在 `record_move` 中取 `to->query("exits")` 的键（`to` 已经加载，不要再 `load_object` 别的房间），按 `ai_strings` 同样规则输出数组；或在协议中明确 v1 不发 `exits` 并同步修改文档。

### S2-3（中）`logout` 只发一次、不进事件历史

**位置**：`aigatewayd.c:594-609`，`gw_takeover()`。

`gw_takeover` 先 `gw_reply(fd,"logout",...)`，然后 `gw_release` + `map_delete(evq/drops/sent)`。实测登录连接断开后：

- 客户端能收到一次性 `logout`（push 测试 PASS）；
- 但 `events(0)` 返回空数组，`logout` 不在历史中（`types=[]`）。

协议 §4 把 `logout` 列为事件类型；依赖轮询 `events(since)` 的客户端会漏掉它。**修复建议**：在清空队列前把 `logout` 事件 `gw_push` 进历史，或保留一个短 grace 队列；若坚持一次性语义，在协议中写清楚并让 `events` 文档声明 `logout` 不保证在历史中。

### S2-4（中）事件类型契约不一致

- 协议有、实现无：`combat`、`action`（两者都未标 P1）。
- 实现有、协议无：`damage`、`death`、`command`。
- `pending` 恒为 0，没有“delayed effect”对应的 `action` 事件。
- 设计文档 §5 说 damage/wound/heal 三类，实现把 heal 也发成 `damage` 且 `amount` 为负（`damage.c:110-111`、`125-126`），协议则完全没有 damage 事件。

**修复建议**：先冻结事件 schema：要么实现 `combat/action`，要么在协议中明确 v1 不提供并删除客户端的期待；把 `damage/death/command` 补进协议（字段、正负号、上限）；heal 使用独立类型和正数金额。

### S2-5（中）`events` 默认 limit=200 的截断不计入 `dropped`

**位置**：`aigatewayd.c:769-814`。

- 队列上限是 500，但 `events` 默认 `limit=200`（781-786）。
- 超出 limit 时保留**最新**的 limit 条（801-802），而不是最旧的；`dropped` 只在 `gw_push` 队列淘汰时累加（522），不统计因 limit 被丢掉的旧事件。
- `latest` 取返回批次的最后一条（805-806）；客户端若用 `since=latest` 继续轮询，会跳过本批被截断的旧事件，且 `dropped=0` 不会提示。

本次实测只积累到 66 个事件（移动被游戏 busy 限制），未触发 200 截断；这是源码级结论。**修复建议**：默认 `limit=AI_MAX_EVENTS`；或返回最旧 limit 条并给 `next_since`；或在 `dropped` 中累加被 limit 跳过的数量。

### S2-6（中）设计声称的 command 钩子未实现

- `aigatewayd.c:1320-1334` 有 `record_command()`；
- `TANGMEN/feature/command.c` 没有 `AI_GATEWAY_DAEMON`/`record_command` 调用（第 25 行是 `command_hook` 本身）；
- 设计文档 §5/§8 写 “`feature/command.c:25` command (P1)”，属于已过时/未实现。

**修复建议**：要么在 `command_hook` 的成功/失败分支加 O(1) 入队，要么从设计文档删除该行并删除死代码。

### S3 级问题

- **S3-1（低）钩子不是严格 O(1)**：`gw_push`（507-525）用 `arr += ({ev})`，到 500 上限时每次 append 复制 500 元素；`arr = arr[1..]` 再复制。message/damage 钩子在热路径上（`message.c:122`、`damage.c:50/87/110/125`），高文本/高战斗时会产生额外 CPU 与 GC 压力。建议环形缓冲/固定数组 + head 索引。
- **S3-2（低）json 兜底把未识别值变 null**：`gw_json_d` 350-352 行 `if (v == 0) return "null"`。当前 schema 全为 int/string/map/array，实测递归扫描无 null；但未来加入非 int 的零值/未定义值时会静默变 null。建议显式 `undefinedp`/`nullp` 分支并记录告警。
- **S3-3（低）连接满时无错误帧**：`on_listen` 1087-1091 直接关闭第 33 个连接；客户端看到的是 socket abort（WinError 10053），无法区分“token 错/服务忙/协议错”。建议发 `error internal` 再关。
- **S3-4（低）hello 不校验 payload**：`gw_hello` 639-665 忽略 `client`/`protocol`；只要 token 正确，任意 payload 都返回 hello。协议 §3 要求 `client=<name>&protocol=1`。建议校验 `protocol==1`，否则 `bad_frame`/`unsupported`。
- **S3-5（低）bind 缺参数返回 `char_offline`**：675-683；缺 `char=` 是请求错误，不是角色离线，建议用 `bad_frame`/`unsupported` 或新增 `bad_args`（需同步协议）。
- **S3-6（低）socket_write 的 EEWOULDBLOCK 被当成成功**：`gw_send` 434-446 对 `EEWOULDBLOCK` 直接 return，不重试/不排队；大 `events` 响应或高背压下可能丢行，而 `sent[cid]` 已前进。建议写队列 + on_write 重试，或至少记录错误并断开。
- **S3-7（低）aistated 公共入口无顶层 catch**：`query_watch` 中 `F_LEVEL->level_max_exp(me)`（`aistated.c:276`）和 `env->query("exits")`（502/805/940）没有 catch。当前实现很简单、实测无异常，但一旦 getter 抛错，`gw_snapshot`/`gw_exec` 不会回包，桥接端只能超时。建议三个 public 入口统一 `catch` 并返回 `{"error":"internal"}`。
- **S3-8（低）telnet 类消息绕过 text 事件**：`message.c:87-91` 在 `capture_text` 之前 `return receive(msg)`，所以 `msgclass=="telnet"` 的消息不会进 text 事件；协议写的是“any message routed”。建议明确例外或把 capture 移到 telnet 分支之前。
- **S3-9（低）HUD/状态行挤占事件队列**：`tell_object` 的气血/潜能面板每拍进入 `text` 事件（33s 观测到多条），会挤占 500 条队列并让 `state` 出现 food/water 噪声。建议按 `msgclass`/来源过滤或降采样。
- **S3-10（低）同会话换绑角色未清旧队列**：`gw_bind` 710-720 只清 `watch/sync_cap/sync_len`，未清 `evq/drops/sent`，旧角色事件可能残留在同一 session 的历史里（内存泄漏 + 语义混淆）。
- **S3-11（低）文档缺口**：协议 §3 引用 `snapshot.md` 但 `docs/` 下不存在；设计文档的事件/行号已漂移（message 122 vs 75、damage 50/87/110/125 vs 26/53/86、move 222 vs 220、user 338/377 vs 330/366）；玩家指南说 17 条 rules，`rules.json` 实际 20 条 entries。建议一次性校正。

---

## 4. 与协议/设计的偏离清单

1. **事件类型**：缺 `combat`、`action`；多 `damage`、`death`、`command`；`logout` 不在历史；`room` 缺 `exits`。
2. **错误码**：`char_busy` 定义但从不发出；`char_offline` 被用于“缺 char 参数”。
3. **事件数量语义**：默认 `limit=200` < 队列 500，截断不增加 `dropped`；`latest` 是批次最后一条而非全局最后一条。
4. **`exec`**：`pending` 恒 0，没有 delayed `action` 事件；`state_delta` 只来自 watch 白名单，不是完整快照 diff（协议说“before/after delta”，可接受但需明确范围）。
5. **`hello`**：不校验 `client/protocol`。
6. **安全**：3310 绑定 0.0.0.0；token 文件 ACL 不满足“restricted”；无空闲超时/连接认证前占槽。
7. **charset**：常规 GB18030 正确，但 `gw_json_str` 未按字符边界转义（S1-1）。
8. **文档**：`snapshot.md` 缺失；command 钩子未实现；行号/数量漂移；token 字符集描述与实际不符。

---

## 5. 钩子代码审查（具体行）

| 文件:行 | 调用 | 是否可能抛错/递归/重活 | 结论 |
|---|---|---|---|
| `feature/message.c:122-123` | `ai_gw->capture_text(this_object(), msgclass, msg)` | 在 `block_msg` 检查后、消息投递前调用；`capture_text` 内 `gw_id` 调 `query("id")`，`is_bound_id` 查映射，`gw_push` 到 500 上限时 O(n)。无 `catch`；无消息发送，无递归。 | 低风险；若抛错会阻断消息投递；HUD 噪声 + O(n) 是实际问题 |
| `feature/message.c:87-91` | `telnet` 分支提前 `return receive(msg)` | 不经过 `capture_text` | 低风险；text 事件覆盖不完整 |
| `feature/damage.c:50-51` | `record_damage(this_object(), type, damage, who)` | 在 `receive_damage` 战斗循环内，修改属性后、`set_heart_beat(1)` 前；`record_damage` 只做 id 查询/映射查/入队，无 force/递归；500 上限时 O(n)。 | 中低风险；若抛错会导致本次心跳未重启；事件量大时会挤队列 |
| `feature/damage.c:87-88` | `record_damage` | 同上，`receive_wound` | 同上 |
| `feature/damage.c:110-111` | `record_damage(..., -heal, 0)` | 在 `receive_heal` 中，heal 以负数记录成 `damage` | 语义偏离（应为 heal） |
| `feature/damage.c:125-126` | `record_damage(..., -heal, 0)` | 在 `receive_curing` 中，且在应用治疗前调用 | 同上；顺序上事件先于实际生效 |
| `feature/damage.c:500-501` | `record_death(me, killer, ...)` | 玩家死亡分支，`me` 仍有效 | 低风险 |
| `feature/damage.c:520-521` | `record_death(me, killer, ...)` | NPC 死亡分支，随后 `destruct(me)` | 低风险；id 查询在 destruct 前 |
| `feature/move.c:222-223` | `record_move(me, env, environment(me))` | 在 `move_object` 及所有房间通知之后；对 NPC 也会调用，但 `is_bound_id` 过滤；`base_name`/`query("short")` 轻量；无递归。 | 低风险；缺 `exits`；若抛错会导致 move 返回错误但对象已移动 |
| `clone/user/user.c:338-339` | `ai_gw->on_net_dead(this_object())` | 在 `remove_interactive()` 后、`set_heart_beat(0)` 前；`gw_takeover` 会 `socket_write` 并清事件队列；无递归。 | 低风险；符合设计“net_dead 先解绑” |
| `clone/user/user.c:377-378` | `ai_gw->on_reconnect(this_object())` | 在 `set_heart_beat(1)`/`net_dead=0` 后；`gw_takeover` 同前。 | 低风险；实测二次登录触发 `logout:reconnect` |
| `feature/command.c:25` | 无 | 设计声称的 command 钩子不存在；`record_command` 无调用方 | 文档/实现不一致 |

**总体钩子结论**：没有发现递归调用、没有在钩子里执行 `force_me`/`command`/直接写角色字段，方向正确。主要问题是热路径上的 O(n) 事件入队、缺少 `catch` 的防御性、以及 damage 事件语义/噪声。

---

## 6. 安全测试结果

| 项 | 结果 | 证据 |
|---|---|---|
| 3310 监听地址 | **FAIL** | `netstat`: `0.0.0.0:3310 LISTENING` |
| 非回环连接 | **FAIL（可连）** | 本机 `198.18.0.147:3310`、`198.20.176.1:3310` 均 connect 成功 |
| token 文件 ACL | **FAIL** | `Authenticated Users:(I)(F)`、`Users:(I)(RX)` |
| token 是否写入日志 | **PASS** | 扫描 `TANGMEN/log/*` 未发现 token；网关只记录 `bad token on fd N` |
| 仅 interactive 可 bind | **PASS** | 源码 `gw_bind` 检查 `interactive(me)`；离线角色返回 `char_offline` |
| exec 只走 force_me | **PASS** | `gw_exec` 仅 `me->force_me(cmd)`；未见直接 `set`/`move` |
| 一角色一控制者 | **PASS** | rebind 替换旧会话；旧会话 exec `not_bound` |
| 空闲连接 DoS | **FAIL** | 32 个空闲 socket → 第 33 个合法 hello 被 abort；无超时 |

**限制**：只从本机非回环 IP 验证了监听器接受非回环接口，没有从第二台物理机测试，也未审计 Windows 防火墙入站规则；因此“LAN 上任意主机可达”取决于防火墙，但“监听 0.0.0.0 + 本机非回环可连”已足以判定违反协议。

---

## 7. 未覆盖 / 未验证

> 服务器即将重启；以下项目**未覆盖**，不在本轮结论范围内。重启后的新网关增强需重新验证。

- **重启后的新网关增强**（若存在）：3310 绑定修复、GB18030 转义修复、连接超时/限流、事件 schema 调整等，均未覆盖。
- 重启后 `server_boot` 是否变化、旧 boot 的历史/会话是否失效（本轮未重启服务器）。
- 真正跨主机（第二台机器）访问 3310；本次只验证本机非回环地址。
- `events` 500 条上限/`dropped` 的真实压力测试（本次只到 66 条）。
- `internal` 错误码的运行时路径（源码存在，未构造出 force_me 抛错）。
- Windows 以外的 token 文件权限（只测了 Windows ACL）。
- `state` 事件在更多字段上的 diff 完整性（只观测到 food/water）。
- 长时间运行下的内存/事件队列稳定性。

---

## 8. 下一轮修补清单（按优先级，最多 10 项）

1. **修 GB18030 转义**（S1-1）：`gw_json_str` 按 1/2/4 字节边界拷贝多字节序列；用 `乗`、`‐` 及全部 126 个受影响字符做回归；确认 `action_result`、`text`、`events` 三类响应均可 `json.loads`。
2. **3310 只绑 127.0.0.1**（S1-2）：`socket_bind(fd, 3310, "127.0.0.1")` 或防火墙；验收 `netstat` 为 `127.0.0.1:3310`；同时评估 3300 的暴露面。
3. **连接生命周期防护**（S1-3）：增加空闲超时、单 IP 上限、满表错误帧；把 token 校验/认证提前到占槽之前或限制未认证连接数。
4. **收紧 token 文件权限并轮换**（S2-1）：去掉 `Authenticated Users` 继承，只留 SYSTEM/Administrators/运行账号；同步修正“alphanumeric”文档或生成规则。
5. **补齐 `room` 事件的 `exits`**（S2-2）：用已加载的目标房间 `query("exits")`，不触发新 `load_object`；加协议回归。
6. **保留 `logout` 历史或明确一次性语义**（S2-3）：在 `gw_takeover` 清队列前 `gw_push` 一条 `logout`，让 `events(0)`/`events(since)` 可回放；或修改协议说明。
7. **统一事件 schema**（S2-4）：实现 `combat/action` 或标注 v1 不提供；把 `damage/death/command` 写进协议；heal 用独立类型 + 正数。
8. **修 `events` limit 语义**（S2-5）：默认 500、最旧优先或返回 `next_since`；把 limit 截断计入 `dropped`，避免客户端静默丢事件。
9. **实现或删除 command 钩子，并校正文档**（S2-6/S3-11）：在 `command_hook` 加入 O(1) 记录，或删除 `record_command` 与设计中的该行；补 `snapshot.md`，修正行号与 17/20 条 rules 数量。
10. **钩子防御性与性能**（S3-1/S3-7）：`capture_text`/`record_*` 外包 `catch`，aistated 三个 public 入口统一兜底；事件队列改环形缓冲，避免 500 上限时 O(n) 复制；考虑过滤 HUD `tell_object` 噪声。

---

## 9. 复现命令（摘要）

```bash
# 官方测试（Windows MSYS bash）
TANGMEN_ACCOUNT=aibot001 TANGMEN_PASSWORD='<redacted>' py ai/tests/test_e2e.py
TANGMEN_ACCOUNT=aibot001 TANGMEN_PASSWORD='<redacted>' py ai/tests/play_smoke.py
TANGMEN_ACCOUNT=aibot001 TANGMEN_PASSWORD='<redacted>' py ai/mcp_server.py --selftest
py -m py_compile ai/mcp_server.py ai/mud_client.py ai/tests/test_e2e.py ai/tests/play_smoke.py

# 对抗/专项脚本（本次临时文件）
py tmp/verify/adv_test.py            # 13/15：room exits、logout history 失败
py tmp/verify/adv_test2.py           # 13/13
py tmp/verify/heartbeat_test.py      # 8/8
py tmp/verify/session_semantics.py   # 4/4
py tmp/verify/reconnect_test.py      # logout:reconnect + not_bound
py tmp/verify/encoding_test.py       # 复现 GB18030 0x5C JSON 破坏
py tmp/verify/encoding_impact.py     # 桥接超时；统计 126 个字符
py tmp/verify/idle_dos.py            # 32 空闲连接打满
```

> 临时脚本不属于交付物，可随时删除；本报告未修改任何 TANGMEN/ai/docs 现有文件。

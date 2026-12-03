# 局域网部署与自动发现（ZFXX）

PC 在内网跑 FluffOS/内核 + 网关，安卓客户端连进来。用户**不能改路由器**
（做不了 DHCP 保留），而 PC 的 IPv4 会因重启、重连 Wi-Fi 而变，所以客户端不能
写死 IP。本方案：**服务端周期广播自己，客户端启动时监听发现**。

服务端实现：`tools/lan_beacon/beacon.py`（纯标准库，单文件，独立进程）。
客户端侧由另一路实现，两边只靠本文的端口/包格式约定耦合。

## 1. 为什么不能靠 `.local`

`zfxx-pc.local` 这类 mDNS 名字在 macOS/iOS 上好用，但：

* **Android 的 `getaddrinfo()` 走 bionic，默认不做 mDNS 解析**。应用只能用
  `NsdManager`（需要额外写发现代码），或者自己实现 mDNS 客户端；
* 结果就是：即便服务端把 `.local` 注册得完美，安卓客户端拿 `.local` 去
  `getaddrinfo` 依然解析失败——错误很隐蔽（`EAI_NONAME`），排查成本高；
* Windows 也不可靠：装了 Bonjour 才有解析，系统版本/软件装没装不确定。

所以客户端只认 **IPv4 字面量**，由服务端把「我现在是哪个 IP」广播出去。

## 2. 方案对比

| 方案 | 用户是否要动路由器 | 依赖 | 跨子网 | 结论 |
| --- | --- | --- | --- | --- |
| 静态 IP / DHCP 保留 | 要（或手工配 IP，Wi-Fi 重连容易丢） | 无 | — | 用户做不了，排除 |
| **UDP 广播发现（本方案）** | 不用 | 纯标准库 | 不行 | 默认方案，成本最低 |
| 叠加网络（Tailscale / ZeroTier / WireGuard） | 不用 | 第三方客户端 + 账号 + 两端安装 | 可以 | 访客网络/跨网段时的兜底 |

默认用广播发现；客户端的 IP 是「每次启动重新发现」的，不做长期缓存（缓存可以，
但过期要比 PC 换 IP 的间隔短）。

## 3. 广播包

每 2 秒（`--interval`）向 **`255.255.255.255`** 与**子网定向广播**
（由本机 IP + 掩码算出，例如 `198.18.1.255`）各发一包 JSON，目的 UDP 端口
**45871**：

```json
{"schema":1,"name":"老王的家","host":"198.18.1.42",
 "services":{"game":5001,"ws":5004,"mobile":8080,"ai":15080},
 "version":"1.0","ts":1795927396}
```

| 字段 | 含义 |
| --- | --- |
| `schema` | 包格式版本，当前恒为 `1`；客户端遇到不认识的版本要忽略 |
| `name` | 服务显示名（`--name`，默认主机名） |
| `host` | **只有 IPv4 字面量**，不带 `http://`、不带端口、不带逗号 |
| `services.game` | telnet 游戏端口（5001） |
| `services.ws` | WebSocket 端口（5004） |
| `services.mobile` | 手机客户端连的网关端口（8080） |
| `services.ai` | AI 网关端口（15080） |
| `version` | 游戏/协议版本（`--version`，默认 `1.0`） |
| `ts` | 发送时刻的 Unix 时间戳（秒），客户端可据此丢弃过期包 |

**端口一致性（最容易踩的坑）**：目的端口 45871 是服务端发、客户端听的端口，
不是游戏端口。**服务端 `--dest-port` 改了，客户端监听端口必须同步改**，
反之亦然。游戏端口（5001 等）也一并写进包里，客户端不要自己猜。

`host` 字段**仅供参考**：客户端应优先取「收到包的这个包的源地址」。
服务端会枚举本机所有可用 IPv4 网卡，每张网卡往自己的子网定向广播各发一份，
同一个 JSON 会从不同网卡、以不同源地址发出去，而 `host` 只能写默认出口那一个
地址——多网卡时它可能不是客户端所在网段的那张。源地址不可用时才拿 `host` 兜底。

广播是**无状态**的：服务端不知道谁在听，客户端不需要（也不要）回应。

### 首屏探测（立刻回包）

只等周期广播的话，客户端首屏最多要等一个 `--interval`（默认 2s）。想快就在
启动时先发一个探测包（广播到 `255.255.255.255:45871` 或子网广播）：

```json
{"schema":1,"probe":"zfxx"}
```

服务端在 45871 上监听探测，识别规则宽松但校验 `schema==1` 且有 `probe` 键；
识别到后**立刻单播回一包完整广播包**（与周期广播走同一个序列化函数、字段完全
相同，不含 `probe` 键），回到探测包的源地址:源端口。垃圾包、`schema` 不对、
没有 `probe` 键的包一律不回，周期广播也不受影响。

探测监听端口绑定失败（被别的程序占了）时只警告一次，退化为「只能等周期广播」，
不影响正确性。`--once` 模式下不监听探测。

## 4. 启动

```bat
py -3 tools/lan_beacon/beacon.py --name "老王的家"
```

跟着游戏服务一起起（放进启动脚本/计划任务）。常用参数：

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `--name` | 主机名 | 广播里的 `name`，也是 mDNS 实例名 |
| `--game-port` | 5001 | telnet |
| `--ws-port` | 5004 | WebSocket |
| `--mobile-port` | 8080 | 手机网关（mDNS SRV 端口默认也用它） |
| `--ai-port` | 15080 | AI 网关 |
| `--version` | 1.0 | 写进包的版本号 |
| `--interval` | 2.0 | 广播间隔（秒） |
| `--dest-port` | 45871 | **广播目的端口，客户端监听同一个** |
| `--ip-recheck` | 30 | 重探本机 IP 的间隔（秒） |
| `--mdns-port` | = `--mobile-port` | mDNS SRV 端口 |
| `--mdns-host` | zfxx-beacon.local | mDNS A 记录名 |
| `--no-mdns` | 关 | 只做 UDP 广播 |
| `--dest IP:PORT` | — | 测试用：只往这个地址发（可重复），不碰广播 |
| `--once` | 关 | 发一轮就退出（验证用） |

启动日志会打印本机 IP、网卡、广播目标、包内容，例如：

```
[lan_beacon] 本机局域网 IP (初始) -> 198.18.1.42；网卡: 198.18.1.42/255.255.255.0, 198.20.176.1/255.255.240.0（host 字段取第一张）
[lan_beacon] 广播间隔 2.0s，目标 255.255.255.255:45871, 198.18.1.255:45871(源 198.18.1.42), 198.20.191.255:45871(源 198.20.176.1)，内容 {...}
[lan_beacon] 已监听探测端口 45871/UDP：收到 {"schema":1,"probe":...} 立即单播回包
```

### IP 探测与自动跟上

1. UDP `connect()` 到 `8.8.8.8:53`（**不发包**，只为让内核选路）后读
   `getsockname()` 得到默认出口 IP；拿不到（纯内网/无默认路由）就改用
   `getaddrinfo(主机名)` 枚举，挑一个非回环、非 `169.254` 的私有 IPv4；
2. 探测失败**直接报错退出**（exit 2），绝不会发 `host` 为空的包；
3. 运行中每 `--ip-recheck`（默认 30s）重探一次；IP 变了，下一包就是新 IP，
   同时刷新 mDNS 的 A 记录并重新通告。运行中偶发探测失败只警告一次，
   继续用旧 IP，广播不中断。
4. 同一时刻还会重新枚举网卡：每张可用 IPv4 网卡各发一份子网定向广播（发送
   socket 绑到该网卡地址，`SO_BINDTODEVICE` 在 Windows 上不可用）。这样即使
   WSL/VMware/Hyper-V 的虚拟网卡把默认路由抢走，真实局域网那张网卡也能发出包
   和收到包。某张网卡 `bind`/发送失败只记一次日志并跳过，不影响其他网卡。

## 5. mDNS（给 PC 端与标准工具用，可选）

把服务注册为 `_zfxx._tcp.local`，SRV 端口默认 = 手机网关端口，TXT 里带
`game_port` / `ws_port` / `mobile_port` / `ai_port`。两条实现路径：

1. **优先**：系统里有 `avahi-publish-service` 就调用它（Linux 装了 avahi）；
2. **否则**：启动内置的最小 mDNS 响应器（UDP 组播 `224.0.0.251:5353`，
   只回答 PTR / SRV / TXT / A 查询，不做缓存与重复抑制）。

任何一条都走不通时：stderr **只警告一次**，继续只做 UDP 广播——
安卓客户端本来就不用 mDNS，所以不影响核心发现流程。退出时发 TTL=0 的
goodbye 注销服务。

已知限制：5353 是公共端口，本机可能被 Spotify/Bonjour 等进程先占住；
Windows 上单播到 5353 的报文可能被先绑定者收走，但标准工具（avahi-browse、
dns-sd）走**组播查询**，不受影响。多网卡时 mDNS 出口网卡被钉在本机 IP 上，
不会从 WSL/VPN 虚拟网卡发出去。

## 6. 验证

**A. 本机自测（不需要网络）**

```bat
py -3 tools/lan_beacon/tests/test_beacon.py
```

8 项断言全过打印 `SELFTEST OK`、exit 0。它用 `--dest 127.0.0.1:PORT` 直发，
不依赖回环上的真广播；mDNS 不可用与 IP 探测失败都用环境变量模拟；探测响应用
临时端口、多接口目的地用假接口验逻辑再用本机真实接口核对日志。

**B. 另一台机器抓包（真实验证）**

在客户端那台机器上监听 45871：

```bat
py -3 -c "import socket;s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1);s.bind(('0.0.0.0',45871));print(s.recvfrom(4096))"
```

或在 Wireshark 里过滤 `udp.port == 45871`，应每 2 秒看到一包 JSON。
注意：**同一台机器**监听通常也能收到（Windows 会把广播回环给本机监听），
但不同机器/不同网卡下广播回环不可靠，**以另一台机器为准**。

**C. mDNS**

* Linux：`avahi-browse -r _zfxx._tcp`
* macOS：`dns-sd -B _zfxx._tcp`
* 也能用 `dns-sd -L "老王的家" _zfxx._tcp local` 看 SRV/A 是否指向正确 IP。

**D. 探测包即时回包**

在客户端那台机器上发一个探测包，应在几十毫秒内收到完整广播包：

```bat
py -3 -c "import socket,json;s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.setsockopt(socket.SOL_SOCKET,socket.SO_BROADCAST,1);s.settimeout(2);s.sendto(json.dumps({'schema':1,'probe':'zfxx'}).encode(),('255.255.255.255',45871));print(s.recvfrom(4096))"
```

返回的 JSON 里没有 `probe` 键（是标准广播包）。发 `b"garbage"` 或
`{"schema":2,...}` 应该收不到任何回包。

## 7. 防火墙

服务器（跑游戏的那台 PC）：

| 方向 | 协议/端口 | 说明 |
| --- | --- | --- |
| 出站 | UDP 45871 | 周期广播包（出站默认放行，若策略收紧要显式放行） |
| 入站 | UDP 45871 | 客户端探测包（首屏立刻回包用；不放行则只能等周期广播） |
| 入站 | TCP 5001 | telnet 游戏 |
| 入站 | TCP 5004 | WebSocket |
| 入站 | TCP 8080 | 手机网关 |
| 入站 | TCP 15080 | AI 网关 |
| 出站/入站 | UDP 5353 + 组播 224.0.0.251 | 仅用 mDNS 时需要 |

客户端（安卓手机/PC）：**入站 UDP 45871** 要放行（Windows 防火墙默认拦入站
UDP，安卓一般在同一 Wi-Fi 下不拦；若收不到包，先查这里），出站 UDP 45871
用于发探测包，出站 TCP 到上面各端口。

Windows 放行示例（管理员 PowerShell，按程序放行比按端口稳）：

```powershell
New-NetFirewallRule -DisplayName "ZFXX LAN beacon" -Direction Outbound -Protocol UDP -Program "C:\路径\python.exe" -Action Allow
New-NetFirewallRule -DisplayName "ZFXX beacon probe" -Direction Inbound -Protocol UDP -LocalPort 45871 -Program "C:\路径\python.exe" -Action Allow
New-NetFirewallRule -DisplayName "ZFXX game" -Direction Inbound -Protocol TCP -LocalPort 5001,5004,8080,15080 -Action Allow
```

## 8. 边界（写清楚，别指望它做更多）

* **广播只在本子网有效**：不跨路由器/VLAN。访客 Wi-Fi、开了 AP isolation
  （客户端隔离）的网络、不同网段，都收不到——这时只能上叠加网络方案；
* 只支持 **IPv4**，没有 IPv6/链路本地发现；
* **`host` 仅供参考，客户端以「收到包的源地址」为准**：多网卡时 JSON 里的
  `host` 只是默认出口那张网卡的地址，不保证是客户端可达的那张；
* 每张可用 IPv4 网卡都会发一份子网定向广播，**单网卡机器就只有「受限广播 +
  一个定向广播」两个目的地**，这是预期，不是故障；
* 同一台机器上如果还有别的进程也绑着 45871（例如 PC 端客户端先起），探测包的
  单播投递可能被先绑者收走（Windows `SO_REUSEADDR` 语义）；周期广播不受影响。
  正常部署里客户端在手机上，不会撞这个；
* PC 睡眠唤醒、网卡重连后最多 30 秒（`--ip-recheck`）才更新广播内容，
  客户端如果在这之前连过来会连到旧 IP 失败——客户端发现失败后重试即可；
* **未在真实安卓客户端上验证**；多网卡只在本机（WLAN + WSL 虚拟网卡两张）
  验证了「每张网卡各自发一份」；mDNS 与系统工具的兼容性只在开发机上按
  「组播查询 → PTR/SRV/TXT/A 应答、退出 goodbye」验证过，没有在装 avahi 的
  Linux、macOS 上实测。

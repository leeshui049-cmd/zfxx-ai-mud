# 局域网免 IP 访问：同类项目调研与结论

**调研日期**：2026-11-29  
**调研对象**：`zfxx_next` 客户端 P4（UDP 广播发现，端口 45871）+ 服务端 beacon 广播  
**方法**：`web_search` 检索 + `web_fetch` 读一手页面（官方文档、仓库源码、协议规范）；未 clone 仓库、未改任何代码。  
**证据分级**：✅ 一手（官方文档 / 仓库源码 / 协议规范）｜🟡 二手（镜像文档、社区问答、厂商博客）

**后续更新（2026-11-29）**：本文调研时客户端为原件 targetSdk 19；P5 现已把补丁产物抬到 **24**（Android 14/15 直接安装，24 < 28 仍保留明文 HTTP），文中「升到 23–36」的建议已落地为 24，其余结论不变。

---

## 1. 一页结论

1. **方案方向是对的，不要换架构。** 我们的「服务端周期 UDP 广播 JSON + 客户端内置发现、失败回落写死地址」，与 LocalSend（组播 + HTTP 注册）、Syncthing（广播 21027）、KDE Connect（广播 1716）是同一类做法；「主机名 + 端口」的体验由 App 内的发现层提供，**不需要系统解析 `.local`**。
2. **必须补一件事：客户端持有 `WifiManager.MulticastLock`。** 官方只承诺持锁后 WiFi 栈会把多播包上交；广播是否被过滤是厂商行为，社区结论是部分 ROM 默认过滤广播、需要持锁（🟡）。成本极低：一条普通权限 `CHANGE_WIFI_MULTICAST_STATE` + 两行代码，targetSdk 19 下不需要运行时弹窗。
3. **不需要同时支持 NsdManager。** mDNS/NsdManager 能解决的场景（同子网、放行组播）广播也能解决；NsdManager 不能解决的场景（AP 隔离、跨子网/访客网络）广播同样解决不了。KDE Connect 是「广播 + NsdManager」双通道，Moonlight 是「jmDNS + NsdManager」双通道——那是为了跨厂商兼容和代理环境，我们只有一个固定服务端，不值得。
4. **`.local` 建议彻底放弃，但理由不是「Android 不支持」。** AOSP 官方文档明确：Android 12（2021-11 模块更新）起 `getaddrinfo("xxx.local")` 会向 `224.0.0.251:5353` 发 one-shot mDNS 查询（✅）。但要用它，需要同时满足：主机侧有 mDNS 响应器（我们现在没有）、路由器放行 5353 组播、设备走 Wi-Fi（VPN/移动数据被排除）、系统 ≥ Android 12、Android 17 起还要本地网络权限。依赖链太长，只适合做将来的锦上添花。
5. **比发现方案更该修的高危项：targetSdk 19 在 Android 14+ 无法安装**（✅ 官方行为变更，`INSTALL_FAILED_DEPRECATED_SDK_VERSION`）。若要修，targetSdk 至少提到 23；**不要提到 37+**，否则按 Android 17 的本地网络权限新规，收发 UDP 广播/组播都要 `ACCESS_LOCAL_NETWORK` 运行时授权（✅）。建议区间 23–36。
6. **两个低成本体验改进**（比换方案划算）：
   - 客户端发现窗口从 2s 提到 ≥ 2 个广播周期（4–5s），消除「2s 窗口 vs 2s 周期」的边界竞态；
   - 客户端先发一个探测包、服务端收到后**立即单播回应**，首屏等待从「最多 2s」降到几十毫秒；或至少让客户端用**数据包源地址**覆盖 JSON 里的 `host`（多网卡 PC 上 `host` 可能是另一张网卡的 IP）。
7. **主机侧坑**：Windows 上 `255.255.255.255` 只从一张网卡出（VMware/VirtualBox/WSL/Hyper-V 虚拟网卡会抢路由），建议按物理网卡补发子网定向广播；Windows 防火墙要放行 UDP 45871 入站。这是环境问题，不是协议问题。

---

## 2. 问题 1：Android 上的 `.local`（mDNS 主机名）到底能不能用

### 2.1 系统 `getaddrinfo` 是否解析 `.local`（分版本）

**Android 12 及以上：能（有前提）。** AOSP《DNS Resolver》模块文档原文：自 **2021 年 11 月**起 Android 解析器支持 mDNS `.local` 解析，实现 RFC 6762 §5.1 的 "One-Shot multicast DNS Queries"，把标准 DNS 查询盲发到 `224.0.0.251:5353` 或 `[FF02::FB]:5353`；对 `*.local` 的 `getaddrinfo()` 透明生效；**VPN 与移动数据连接被排除**；代码在 `packages/modules/DnsResolver`。文档还用 `adb shell ping6 HOSTNAME.local` 作为验证方式。✅  
来源：[AOSP · DNS Resolver · mDNS .local resolution](https://source.android.com/docs/core/ota/modular-system/dns-resolver#mdns-local-resolution)（页面标注 Last updated 2026-10-09）

**Android 12 以下：不能。** 同一文档说明，不支持该能力的实现会把 `.local` 当普通域名发给 DNS 服务器，局域网内自然解析失败。✅

**一手与二手的冲突要留意**：网上大量中文文章（含 AI 生成的 SEO 文）称「Android 从 Android 12 起直接对 `.local` 返回 `EAI_NONAME`」「Android 根本不支持 `.local`」——与 AOSP 文档矛盾，属于过时/错误信息，不要当依据 🟡。  
但「支持」不等于「总能成功」：Stack Overflow 2023 年有 Android 14 用户实测「PC 上 `.local` 正常、手机上不行」的工单讨论 🟡，原因通常是 5353 组播被挡、主机侧无响应器、或解析路径不是 Wi-Fi。  
来源：[How to get mDNS on Android? (Stack Overflow)](https://stackoverflow.com/questions/77512210/how-to-get-mdns-on-android)

**结论**：`.local` 在 Android 12+ 是「系统能力可用」，但只在「主机侧主动广播 + 网络放行组播 + 仅 Wi-Fi」这套条件同时成立时可用。

### 2.2 用它需要同时满足的 5 个条件（缺一不可）

| # | 条件 | 我们现状 |
| --- | --- | --- |
| 1 | 主机侧跑 mDNS 响应器（登记 `_xxx._tcp.local`） | **没有**（[LAN_CLIENT_DISCOVERY.md](LAN_CLIENT_DISCOVERY.md) §3 明确「不依赖 NsdManager、mDNS、`.local`」） |
| 2 | 路由器放行 5353 组播（无 IGMP snooping 误杀、无 AP 隔离） | 不可控（不能改路由器） |
| 3 | 设备走 Wi-Fi（VPN/移动数据被系统排除） | 玩家可能开着 VPN/加速器 |
| 4 | 系统 ≥ Android 12 且 DnsResolver 模块已更新 | 玩家机型跨度未知，老机必然失败 |
| 5 | Android 17 起，targetSdk 37+ 还需 `ACCESS_LOCAL_NETWORK` 运行时权限 | 现在 targetSdk 19 不受限，但升 targetSdk 就会踩到 |

第 4、5 条来源：[Android · Local network permission](https://developer.android.com/privacy-and-security/local-network-permission)（明确写「解析带 `.local` 后缀的本地网络服务需要本地网络权限」）✅

### 2.3 App 层面有哪些办法

| 办法 | 是否解析 `.local` | 说明 | 一手证据 |
| --- | --- | --- | --- |
| `NsdManager`（系统 NSD） | 否，只做服务发现/解析，直接拿 IP | 由系统服务代发代收 mDNS，App 不用自己拿 MulticastLock；服务类型如 `_kdeconnect._udp` | ✅ [NsdManager 文档](https://developer.android.com/reference/android/net/nsd/NsdManager)、[KDE Connect `MdnsDiscovery.kt`](https://github.com/KDE/kdeconnect-android/blob/master/src/main/java/org/kde/kdeconnect/backends/lan/MdnsDiscovery.kt) |
| 第三方/自实现 mDNS（jmDNS 等） | 是（自带解析） | Moonlight 在 Android 14 之前用 jmDNS，14+ 换 NsdManager | ✅ [Moonlight `DiscoveryService.java`](https://github.com/moonlight-stream/moonlight-android/blob/master/app/src/main/java/com/limelight/discovery/DiscoveryService.java) |
| 自定义 UDP 广播/组播 + 自有包格式 | 不需要 | LocalSend / Syncthing / KDE Connect（广播通道）/ 我们 | ✅ 见 §3 |
| 系统 `getaddrinfo` 直接解析 `.local` | 是（Android 12+） | 依赖 §2.2 的 5 个条件 | ✅ AOSP 文档 |

Moonlight 的源码注释值得抄进我们的判断：它在 Android 14 之前坚持用 jmDNS，理由是「Android 14 之前 NsdManager 拿不到多地址、且 4.x 早期有可靠性 bug」，而 NsdManager 的优势是「在 ChromeOS/WSA/模拟器这类需要 mDNS 代理的环境下能工作」✅。这说明**同时维护两条通道是真实成本**，不是免费的兼容性。

**关于「知名 App 的 issue」**：本次未找到 KDE Connect / LocalSend 针对 `.local` 的官方 issue；找到的是 SO 工单与 AOSP 文档。按纪律记为「未找到官方 issue」。

---

## 3. 问题 2：同类开源项目怎么做局域网发现

### 3.1 LocalSend（Flutter，安卓端发现）

- **仓库**：[localsend/localsend](https://github.com/localsend/localsend)（Apache-2.0）
- **发现方式**：UDP **组播**，默认 `224.0.0.167:53317`；发 JSON 公告 `{alias, deviceModel, deviceType, fingerprint, announcement:true}`；收到公告的成员用 HTTP `POST /api/localsend/v1/register` **单播注册**回去，也允许用组播包回应（`announcement:false`）。✅
- **回落**：组播失败时用 HTTP 逐个扫本网段所有 IP：`GET /api/localsend/v1/info?fingerprint=...`。App 内的扫描是**分阶段**的：先组播公告 + 收藏设备探测，宽限期内没确认到设备才做子网扫描。✅
- **端口/地址选择的经验**：协议文档写明默认组播组用 `224.0.0.0/24`，「因为部分 Android 设备会拒绝其它组播组」。✅
- **多播锁/targetSdk**：Android 清单**没有** `CHANGE_WIFI_MULTICAST_STATE`（即不靠 MulticastLock），但已声明 `ACCESS_LOCAL_NETWORK`（注释：Android 17+ 无此运行时权限会阻断本地网络流量），并 `usesCleartextTraffic="true"`（HTTP 53317 需要）。✅
- **来源**：[LocalSend Protocol v1](https://github.com/localsend/protocol/blob/main/v1.md)、[AndroidManifest.xml](https://github.com/localsend/localsend/blob/main/app/android/app/src/main/AndroidManifest.xml)、[nearby_devices_provider.dart](https://github.com/localsend/localsend/blob/main/app/lib/provider/network/nearby_devices_provider.dart)、[LICENSE/Apache-2.0（GitHub API 标注）](https://github.com/localsend/localsend)

**对我们的启示**：LocalSend 的「组播 + 单播注册 + 扫网段兜底」三件套证明了：**发现层必须有多级回落**；但它不需要 MulticastLock 也不影响主流网络可用（它的兜底是 HTTP 扫描，我们没有这个兜底，所以更应该加锁）。

### 3.2 KDE Connect（Android）

- **仓库**：[KDE/kdeconnect-android](https://github.com/KDE/kdeconnect-android)（GPL-2.0-only OR GPL-3.0-only）
- **发现方式**：两条通道并用。
  1. **UDP 广播**：设备绑定 UDP 1716，向 `255.255.255.255:1716` 发 identity JSON 包，TCP 1716 建链 🟡（协议文档镜像，未在本次直接读到 Android 端广播实现）；
  2. **mDNS（NsdManager）**：`MdnsDiscovery.kt` 注册/发现 `_kdeconnect._udp`，服务属性带 `id/name/type/protocol`，发现窗口 **30 秒**，窗口结束自动停止发现并**释放 MulticastLock**；Resolve 用队列串行（注释：并发 resolve 会报 error 3 "already active"）。✅
- **多播锁**：清单声明 `CHANGE_WIFI_MULTICAST_STATE`，代码中 `wifiManager.createMulticastLock("kdeConnectMdnsMulticastLock")`，**仅在发现窗口内 acquire**。✅
- **新权限处理**：在 `SDK_INT >= CINNAMON_BUN`（Android 17）时先检查 `ACCESS_LOCAL_NETWORK`，没授权就跳过 mDNS 发现/宣告；同时只在「受信任网络」上发现。✅
- **来源**：[MdnsDiscovery.kt](https://github.com/KDE/kdeconnect-android/blob/master/src/main/java/org/kde/kdeconnect/backends/lan/MdnsDiscovery.kt)、[AndroidManifest.xml](https://github.com/KDE/kdeconnect-android/blob/master/src/main/AndroidManifest.xml)、协议文档镜像：[olafkfreund/cosmic-ext-connect-core · docs/Protocol.md](https://github.com/olafkfreund/cosmic-ext-connect-core/blob/44036f74c2038c56db41cc0d8ee639acd30b5971/docs/Protocol.md)（🟡 二手镜像）

**对我们的启示**：KDE Connect 的 mDNS 通道**也要 MulticastLock**——这直接证明「以为自己不用锁」是误解；而它把锁限制在 30s 发现窗口内，是省电的正确姿势（我们的 2s 窗口更轻，持锁时间可以更短）。

### 3.3 Syncthing（Android 是 Go 二进制 + 壳）

- **仓库**：[syncthing/syncthing](https://github.com/syncthing/syncthing)（MPL-2.0）；Android 壳 `syncthing/syncthing-android` 已归档，本调研不依赖它。
- **发现方式**：**Local Discovery Protocol v4**，纯广播、无请求-响应（只有 Announcement 一种消息）；IPv4 广播到链路特定广播地址或 `255.255.255.255:21027`，IPv6 组播到 `ff12::8384:21027`；magic `0x2EA7D90B` + protobuf（`id / addresses / instance_id`）；建议 **30–60s** 间隔；多网卡主机**每个接口都要发**。✅
- **来源**：[Syncthing · Local Discovery Protocol v4](https://docs.syncthing.net/specs/localdisco-v4.html)

**对我们的启示**：①「每接口发」是官方建议，正好对应我们 Windows 多网卡的风险；②它靠「周期长 + 上线立即发」而不是「客户端探测」来保证发现，但代价是首屏可能等 30s——我们 2s 周期不算激进；③它证明广播方案可以撑起一个成熟产品，不需要 mDNS。

### 3.4 PairDrop / Snapdrop

- **仓库**：[schlagmichdoch/PairDrop](https://github.com/schlagmichdoch/PairDrop)（GPL-3.0）、原版 [RobinLinus/snapdrop](https://github.com/RobinLinus/snapdrop)
- **发现方式**：**不是广播也不是 mDNS**。信令通过 PairDrop/Snapdrop **服务器**用安全 WebSocket 中转；同网络的两端拿到信令后用 WebRTC 直连，NAT 打不通才走 TURN。同网络设备「可见」是因为服务器按客户端 IP/配对密钥分组。✅
- **来源**：[PairDrop · technical-documentation.md](https://github.com/schlagmichdoch/PairDrop/blob/master/docs/technical-documentation.md)

**对我们的启示**：这是「服务器中介」路线，前提是玩家能访问一个可达的 Web 服务（公网或自建）。我们的场景恰恰是「不想/不能依赖公网、也不想让玩家配地址」，所以 **PairDrop 模式不适用**；但它说明「同 WiFi 自动可见」也可以完全不做 LAN 发现，只要有一个大家都能到达的 rendezvous——这正是我们**已经放弃**的路线（不能改路由器、也不能保证外网）。

### 3.5 Moonlight / Sunshine（游戏串流，最接近我们的领域）

- **仓库**：[moonlight-stream/moonlight-android](https://github.com/moonlight-stream/moonlight-android)（GPL-3.0）
- **发现方式**：mDNS/DNS-SD，服务类型 `_nvstream._tcp.local.` 🟡；Android 侧 `< Android 14` 用 jmDNS，`≥ Android 14` 用 NsdManager，切换原因见源码注释（多地址支持、4.x 早期可靠性 bug、代理环境兼容）。✅
- **来源**：[DiscoveryService.java](https://github.com/moonlight-stream/moonlight-android/blob/master/app/src/main/java/com/limelight/discovery/DiscoveryService.java)

**对我们的启示**：同为「PC 开服务、安卓连」的游戏场景，Moonlight 选了 mDNS 而不是广播——因为它的主机是 Windows/NVIDIA 服务，天然带 mDNS 广播（Sunshine/GFE），且客户端要发现**多台**主机。我们只有一台、且主机侧没有 mDNS 服务，所以**反过来选广播是对的**。

### 3.6 对比表

| 项目 | 方案 | 端口/地址 | 包格式 | 权限（Android 端） | 超时/回落 | 许可证 |
| --- | --- | --- | --- | --- | --- | --- |
| **我们（现状）** | UDP 广播 | `255.255.255.255:45871` | JSON `schema:1 + host + services` | `INTERNET`（缺 MulticastLock） | 2s 窗口，失败回落写死地址 | 自有 |
| LocalSend | UDP 组播 + HTTP 单播注册 | `224.0.0.167:53317`（组播）、TCP 53317 | JSON 公告 + `POST /register` | `INTERNET`、`ACCESS_LOCAL_NETWORK`（17+）；**无** multicast 锁 | 宽限期后扫全子网 `GET /info` | Apache-2.0 |
| KDE Connect | UDP 广播 + NsdManager mDNS 双通道 | `255.255.255.255:1716`、TCP 1716、`_kdeconnect._udp` | identity JSON；mDNS TXT `id/name/type/protocol` | `INTERNET`、`CHANGE_WIFI_MULTICAST_STATE`、`ACCESS_LOCAL_NETWORK` | mDNS 30s 窗口；失败回广播通道 | GPL-2.0/3.0 |
| Syncthing | UDP 广播（IPv6 组播） | `255.255.255.255:21027`、`ff12::8384` | magic `0x2EA7D90B` + protobuf | 由 Go 二进制直接收发（壳层权限另计） | 30–60s 周期 + 上线立即发；无探测 | MPL-2.0 |
| Moonlight | mDNS/DNS-SD | `_nvstream._tcp.local.` | DNS-SD TXT | `INTERNET`（jmDNS/NsdManager 各自处理） | 周期查询；失败可手动加 IP | GPL-3.0 |
| PairDrop | 服务器 WebSocket 信令 + WebRTC | 服务器 URL + TURN | 自有信令 | 浏览器权限 | 无 LAN 发现；依赖服务器可达 | GPL-3.0 |

**共同点（可直接抄的行业惯例）**：① 包一定带 schema/版本号；② 一定有多级回落（LocalSend 扫描、KDE 双通道、Moonlight 手动 IP）；③ 广播/组播都不是「发出去就完事」，都靠「周期 + 首启立即发」保证首屏；④ 新权限（Android 17）已经在两个活跃项目里出现，不是未来故事。

---

## 4. 问题 3：UDP 广播 vs mDNS 在安卓上的实际差异

### 4.1 谁更容易被网络挡

| 网络情况 | UDP 广播（我们的方案） | mDNS / NsdManager | 说明 |
| --- | --- | --- | --- |
| **AP 隔离 / 客户端隔离** | ❌ 不通 | ❌ 不通 | 隔离的是客户端之间的二层通信，**发现和业务一起死**；App 无解。🟡 [TP-Link：AP isolation](https://www.tp-link.com/us/blog/2586/what-is-ap-isolation-and-when-to-enable-it-/) |
| **访客网络** | ❌ 通常不通 | ❌ 通常不通 | 访客 SSID 常与主网隔离，甚至跨 AP/频段隔离。🟡 [Sophos 无线文档](https://docs.sophos.com/nsg/wifi/help/en-us/UserManual/WirelessSettings/5GHz/5GHzSecurity/index.html) |
| **同 SSID、2.4G+5G 双频** | ✅ 通常通 | ✅ 通常通 | 家用 AP 一般把两个频段桥到同一广播域；少数路由/企业网会按频段分 VLAN |
| **不同 SSID（非访客）** | ⚠️ 看路由器 | ⚠️ 看路由器 | 若两个 SSID 桥到同一子网则通；若分 VLAN/子网则都不通 |
| **路由器过滤受限广播** | ⚠️ 更易中招 | ⚠️ 也可能中招 | 部分 AP 禁 `255.255.255.255`，但放行子网定向广播；mDNS 走 224.0.0.251 组播，常被 IGMP snooping 误杀 |
| **设备省电/锁屏** | ⚠️ 包可能延迟 | ⚠️ 包可能延迟 | Doze/厂商省电会延迟甚至丢弃唤醒前的包；前台可见时最稳 |

**结论**：广播和 mDNS 的「被挡」风险**高度重叠**（都是同子网内、非隔离、非过滤才能通），所以「换成 mDNS 能绕过 AP 隔离/跨子网」是伪命题。广播唯一的额外风险是「受限广播被过滤」，而这个可以用**子网定向广播**补发来对冲。

### 4.2 需要哪些权限（含 targetSdk 19）

| 权限 | 用途 | 级别 | 我们是否需要 |
| --- | --- | --- | --- |
| `android.permission.INTERNET` | 建 UDP/TCP socket | 普通，安装即授予 | ✅ 必须有 |
| `android.permission.ACCESS_WIFI_STATE` | 拿 `WifiManager` 实例 | 普通 | ✅ 建议声明（保险） |
| `android.permission.CHANGE_WIFI_MULTICAST_STATE` | `createMulticastLock()` 的前提 | 普通 | ✅ **要加**（收广播/多播） |
| `android.permission.NEARBY_WIFI_DEVICES` | targetSdk 33+ 调 Wi-Fi 扫描/连接信息等 API | 运行时 | ❌ 不需要（我们只 createMulticastLock） |
| `android.permission.ACCESS_LOCAL_NETWORK` | Android 17、targetSdk 37+ 的本地网络访问 | 运行时 | ❌ 暂时不需要；**升 targetSdk 到 37+ 才需要** |

- `MulticastLock` 的作用（✅ 官方 API 文档）：让 WiFi 栈把发往多播地址的包上交；`acquire()`/`release()` 成对使用。⚠️ **官方文字只覆盖多播**；「广播是否被过滤」是厂商实现差异，社区经验是部分 ROM 默认过滤广播、需要持锁（🟡 [SO: UDP works on 2.3 but not 2.2](https://stackoverflow.com/questions/9820301/udp-works-on-android-2-3-but-not-on-android-2-2)）。
- targetSdk 19 的额外影响（✅）：
  - **Android 14+ 无法安装**（`INSTALL_FAILED_DEPRECATED_SDK_VERSION`），见 [Android 14 行为变更](https://developer.android.com/about/versions/14/behavior-changes-all#minimum-installable-target-api-level)；
  - targetSdk < 28 不触发明文 HTTP 拦截，所以现在 `http://<ip>:8080` 能跑；**升到 28+ 必须显式 `usesCleartextTraffic` 或 network-security-config**（LocalSend 就是 `usesCleartextTraffic="true"`）；
  - targetSdk 23+ 会启用运行时权限模型：`INTERNET`/`CHANGE_WIFI_MULTICAST_STATE` 仍是普通权限不用弹窗，但客户端若用到存储读写（原包的下载/上传功能很可能用了 `WRITE_EXTERNAL_STORAGE`），升 targetSdk 后需要补运行时申请，否则下载/上传会挂——**这是升 targetSdk 时真正的隐性风险，需要单独验证**。
- Android 17 本地网络权限（✅）：targetSdk 37+ 的 App，**收发 UDP 单播/组播/广播**、TCP 连接、`.local` 解析都需要 `ACCESS_LOCAL_NETWORK`；targetSdk < 37 的「遗留 App」只要有 `INTERNET` 就获得隐式授权（官方称临时）。也就是说：**保持 targetSdk < 37，广播方案不会被新权限打断**。

### 4.3 结论

- 用**广播 + MulticastLock + 子网定向广播补发 + 多级回落**，对安卓各版本最省事；
- 不要为了「绕过网络限制」换 mDNS——限制是网络层的，换协议没用；
- 真要加第二通道，加**扫码/手动 IP/上次成功 IP 缓存**比加 mDNS 便宜得多，且能覆盖 AP 隔离之外的所有失败。

---

## 5. 问题 4：可以抄的最小实现

> 只给形态，不写进仓库。我们的服务端已有 `tools/lan_beacon`，客户端已有 `LanDiscovery` 线程；下面是「补齐缺口」的最小改动形态。

### 5.1 主机端（Python，现有 beacon 的等价最小形态）

```python
# 广播 JSON；每 2s 一次；SO_BROADCAST 必须开
import json, socket, time

PORT = 45871
LAN_IP = "198.18.1.42"          # 实际应由服务端探测，不要写死
pkt = json.dumps({
    "schema": 1, "name": "ZFXX",
    "host": LAN_IP,
    "services": {"game": 5001, "ws": 5004, "mobile": 8080, "ai": 15080},
}, ensure_ascii=False).encode("utf-8")

s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
while True:
    s.sendto(pkt, ("255.255.255.255", PORT))   # 受限广播
    # ponytail: 多网卡/受限广播被过滤时，按物理网卡补发 "<subnet>.255" 定向广播
    time.sleep(2)
```

**必须补的两点**（不是代码量问题，是正确性）：
1. **每张物理网卡都发**：Windows 上 `255.255.255.255` 只走默认路由那一张；装了 VMware/VirtualBox/WSL/Hyper-V 时可能走错网卡。用 `psutil.net_if_addrs()` 或解析 `ipconfig` 拿每张网卡的广播地址，过滤掉虚拟网卡后逐个 `sendto`。
2. **`host` 字段从「实际发包的网卡」取**，不要用 `socket.gethostbyname(gethostname())`（多网卡时经常是错的）。

### 5.2 安卓端接收（Java；smali 等价，约 30 行）

```java
// AndroidManifest.xml
// <uses-permission android:name="android.permission.INTERNET"/>
// <uses-permission android:name="android.permission.ACCESS_WIFI_STATE"/>
// <uses-permission android:name="android.permission.CHANGE_WIFI_MULTICAST_STATE"/>
```

```java
// 接收线程（App 在前台时最稳）
WifiManager wm = (WifiManager) ctx.getSystemService(Context.WIFI_SERVICE);
WifiManager.MulticastLock lock = wm.createMulticastLock("zfxx-lan");
lock.setReferenceCounted(false);   // 避免重复 acquire 泄漏
lock.acquire();
DatagramSocket sock = null;
try {
    sock = new DatagramSocket(null);
    sock.setReuseAddress(true);
    sock.setBroadcast(true);
    sock.bind(new InetSocketAddress(45871));   // 0.0.0.0:45871
    sock.setSoTimeout(5000);
    byte[] buf = new byte[2048];
    DatagramPacket p = new DatagramPacket(buf, buf.length);
    sock.receive(p);
    String from = p.getAddress().getHostAddress();  // ★ 用源地址，别信 JSON 里的 host
    String json = new String(p.getData(), 0, p.getLength(), "UTF-8");
    // 解析 schema==1、services.mobile 合法 → base = "http://" + from + ":" + port
} finally {
    if (sock != null) sock.close();
    lock.release();
}
```

**注意**：`MulticastLock` 只在**接收**时需要；发送广播不需要锁。锁的持有时间越短越好（我们只在启动发现窗口持有，比 KDE Connect 的 30s 更轻）。

### 5.3 可选改进：探测/立即回应（把首屏等待从 ≤2s 降到几十毫秒）

```java
// 客户端：先发一个探测包（广而告之"我在找"）
sock.send(new DatagramPacket("{\"probe\":1}".getBytes("UTF-8"), 11,
        InetAddress.getByName("255.255.255.255"), 45871));
// 然后照常 receive；服务端收到 probe 立即单播回同一份 JSON
```

```python
# 服务端：在 beacon 循环之外开一个 45871 监听，收到 probe 就单播回应
rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
rx.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
rx.bind(("0.0.0.0", 45871))
while True:
    data, addr = rx.recvfrom(512)
    if b'"probe"' in data:
        rx.sendto(pkt, addr)   # 立即回应，不等 2s 周期
```

> 这不是过度设计：它同时消除了「2s 窗口 vs 2s 周期」的竞态，并让「PC 刚重连 WiFi、IP 刚变」时玩家点开 App 就能连上。

### 5.4 可以直接参考的开源文件（含许可证结论）

| 文件 | 用途 | 许可证 | 能不能抄 |
| --- | --- | --- | --- |
| [LocalSend Protocol v1](https://github.com/localsend/protocol/blob/main/v1.md) | 公告/注册/回落三件套的字段设计 | Apache-2.0 | ✅ 可参考字段与流程；若复制代码需保留版权/NOTICE |
| [LocalSend `nearby_devices_provider.dart`](https://github.com/localsend/localsend/blob/main/app/lib/provider/network/nearby_devices_provider.dart) | 分阶段扫描、去重、日志 | Apache-2.0 | ✅ 参考思路；Dart 代码不能直接用 |
| [KDE Connect `MdnsDiscovery.kt`](https://github.com/KDE/kdeconnect-android/blob/master/src/main/java/org/kde/kdeconnect/backends/lan/MdnsDiscovery.kt) | MulticastLock 生命周期、NsdManager 串行 resolve | GPL-2.0/3.0 | ⚠️ 只能读，别复制进闭源 APK（GPL 传染） |
| [Syncthing localdisco-v4](https://docs.syncthing.net/specs/localdisco-v4.html) | 广播包结构、多网卡每接口发 | MPL-2.0 | ✅ 协议规范可参考；抄代码需按文件级开源 |
| [Moonlight `DiscoveryService.java`](https://github.com/moonlight-stream/moonlight-android/blob/master/app/src/main/java/com/limelight/discovery/DiscoveryService.java) | jmDNS/NsdManager 双通道取舍 | GPL-3.0 | ⚠️ 只读 |
| [PairDrop 技术文档](https://github.com/schlagmichdoch/PairDrop/blob/master/docs/technical-documentation.md) | 服务器中介路线（反面参考） | GPL-3.0 | ⚠️ 只读 |

**许可结论**：我们的包格式是自研 JSON，不存在「必须抄谁」的问题；**参考思路/字段/协议流程风险低，直接复制 GPL 项目的代码有传染风险，不做**。LocalSend 是 Apache-2.0，是唯一「即使复制片段也基本安全」的参考对象（仍需保留声明）。

---

## 6. 与我们现实的差距

### 6.1 哪些结论和「同一 WiFi 不同频段」有关

- **同 SSID 的 2.4G/5G**：绝大多数家用路由器把两个频段桥接在同一广播域、同一子网，广播能到；少数路由器/企业 AP 会按频段分 VLAN。→ **不能只靠文档下结论，必须在目标路由器上 2.4G、5G 各测一次**（手机连 5G、PC 连 2.4G 的交叉组合也测）。
- **不同 SSID**：是否同子网取决于路由器桥接/VLAN 配置，无法从 App 侧判断；广播到不了时表现为「发现窗口超时」。
- **访客网络**：通常与主网隔离，且可能跨 AP/频段隔离（🟡 Sophos 文档）。这类场景**无解**，只能靠手动 IP/扫码。

### 6.2 哪些是 AP 隔离相关

- AP 隔离会同时杀死「发现」和「业务连接」：广播包根本到不了 PC，或到了但 TCP 被丢。
- **典型症状**：客户端能收到广播但连不上 HTTP → 更像 AP 隔离/防火墙；客户端完全收不到广播但能上网 → 更像广播被过滤/AP 隔离。
- 这两类都**不能靠换 mDNS 解决**，只能靠提示文案 + 手动地址兜底。

### 6.3 哪些必须真机才能确认（本次调研无法替代）

1. **targetSdk 19 APK 在 Android 14+ 的安装失败**：官方文档已确定会失败；但玩家实际机型分布（有没有人还在 Android 13 及以下）需要真机/用户数据确认。
2. **MulticastLock 是否真的必要**：不同厂商 ROM 差异大；建议做 A/B（带锁/不带锁各一版）在 2–3 台真机上对比，而不是只信文档。
3. **Windows 防火墙**：UDP 45871 入站、TCP 8080/15080 入站是否放行；Windows 首次运行会弹窗，玩家可能点「取消」。
4. **多网卡广播**：目标 PC 上是否装了 VMware/VirtualBox/WSL/Hyper-V；`255.255.255.255` 实际从哪张网卡出。
5. **锁屏/后台收包**：各家 ROM 的省电策略差异；我们的发现发生在启动瞬间（前台），风险低，但「启动即发现」在冷启动 + 弱网下仍可能超时。
6. **AP 隔离/访客网络/双频分段**：只能在具体路由器上实测（同 SSID 双频、不同 SSID、访客 SSID 三种拓扑）。

### 6.4 不依赖真机、现在就能定的

- 加 `CHANGE_WIFI_MULTICAST_STATE` + `MulticastLock`（普通权限，无弹窗）；
- 客户端窗口 ≥ 4s 或加探测/回应；
- 用数据包源地址覆盖 JSON `host`；
- 保留「上次成功 IP」缓存作为回落（比现在直接回落写死地址更合理）；
- **不要**引入 NsdManager/mDNS；
- **不要**把 targetSdk 升到 37+；若为 Android 14+ 安装问题升 targetSdk，选 23–36，并单独验证存储权限与明文 HTTP。

---

## 7. 未找到 / 存疑

- 未找到 KDE Connect、LocalSend 官方仓库中关于「Android 不解析 `.local`」的 issue；只找到 AOSP 文档与 SO 工单。
- KDE Connect 的 UDP 1716 广播细节（端口、包格式）本次只读到协议文档**镜像**，未读到 Android 端广播实现源码；若要 100% 确认，应读 [`LanLinkProvider.kt`](https://github.com/KDE/kdeconnect-android/blob/master/src/main/java/org/kde/kdeconnect/backends/lan/LanLinkProvider.kt)（30KB，本次未展开）。
- 「广播接收必须持锁」在 Android 官方文档中没有与多播同等明确的表述，属于厂商行为 + 社区经验，本报告按「低成本、加上更稳」处理。
- LocalSend 不持 MulticastLock 仍可用，说明「不持锁也能通」在很多机型上成立；但这不构成「不需要锁」的证据（它有 HTTP 扫描兜底，我们没有）。

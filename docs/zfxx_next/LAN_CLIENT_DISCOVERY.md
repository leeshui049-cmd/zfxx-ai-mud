# 安卓客户端局域网自动发现（UDP 广播）

**状态**：方案 1（smali 注入）已实现并构建通过；已补 MulticastLock、4 秒窗口、探测包、源地址优先。
**未做真机/多网卡/路由器过滤/AP 隔离验证**（见 §7）。
**产物**：`tmp/zfxx_client_lan.apk`（2026-11-29 收尾轮以 `--host 198.18.1.42:8080` 占位构建，md5 `c21cc0e963f3cae1254350e4395440c1`）。
**改动**：`tools/client_patch/patch_client.py`（+P4 调用）、`tools/client_patch/lan_discovery.py`（新）、
`tools/client_patch/tests/test_lan_discovery.py`（离线自检）。

## 结论速览

1. 12 处地址是**编译期 smali 常量**（`const-string`），各自内联**完整 URL（host+path 同一个字符串）**，
   **不共用同一个 authority 字符串**；12 处形态同构（前缀都是 `http://<host>/`），所以每处注入规则一致。
   资源 XML、assets、SharedPreferences 里都没有该地址。
2. 选**方案 1**：注入一个极小的 `LanDiscovery` 线程类 + 启动钩子 + 12 处 `url()` 调用。
3. 广播监听端口 **45871/UDP**（与服务端约定值；客户端硬编码在 `LanDiscovery.PORT`，smali 里是 `0xb32f`）。
4. 发现失败回落打包值；不打 P4 的 APK 行为不变；重复打补丁不会重复注入（含清单权限）。

## 1. 注入点在哪（关键）

- `AndroidManifest.xml`：`<application android:name="com.zwyouto.main.mudsocketd">` ——
  `mudsocketd` 就是 **Application 类**（`mudsocketd.smali` 头部 `.super Landroid/app/Application;`）。
- 注入位置：`mudsocketd.smali` 的 `onCreate()V`，插在 `invoke-super {p0}, Landroid/app/Application;->onCreate()V`
  **之后**一行：

  ```smali
  .method public onCreate()V
      .locals 0

      invoke-super {p0}, Landroid/app/Application;->onCreate()V

      invoke-static {p0}, Lcom/zwyouto/main/lan/LanDiscovery;->start(Landroid/content/Context;)V

      return-void
  .end method
  ```

- 为什么能拿到早期执行机会：`Application.onCreate` 在**进程启动时、任何 Activity（登录页 `logind`）之前**
  执行一次；此时 `Application.attachBaseContext` 已完成，`p0` 可当 `Context` 用，
  `getSystemService("wifi")` 可用。登录页首个请求 `logind$4.run()` 是另一个线程，`url()` 会用
  `join` 等发现窗口收束（见 §3），因此不会踩空。

## 2. 12 处地址的数据形态（证据）

原 APK（`<UPSTREAM_ROOT>/123/天宫仙武mud.apk.1`，只读）解包后 `grep -rn 'const-string v[0-9]*, "http://'`：

| 文件 | 行 | 寄存器 | 原值 | 消费方式 |
| --- | --- | --- | --- | --- |
| `smali/com/zwyouto/myactivex/ucenter$1$1.smali` | 72 | v5 | `http://124.221.94.86/mobistj/updateuser.php?id=` | `StringBuilder.append` |
| `smali/com/zwyouto/myactivex/ucenter$1$2$1.smali` | 72 | v5 | 同上 | `StringBuilder.append` |
| `smali/com/zwyouto/myactivex/ucenter$1$3$1.smali` | 72 | v5 | 同上 | `StringBuilder.append` |
| `smali/com/zwyouto/myactivex/ucenter$1$4$1.smali` | 72 | v5 | 同上 | `StringBuilder.append` |
| `smali/com/zwyouto/myactivex/ucenter$2.smali` | 72 | v5 | `http://124.221.94.86/mobistj/userinfo.php?id=` | `StringBuilder.append` |
| `smali/com/zwyouto/main/logind$2$1.smali` | 113 | v7 | `http://124.221.94.86/mobistj/loginto.php?id=` | `StringBuilder.append` |
| `smali/com/zwyouto/main/logind$2$2.smali` | 70 | v5 | `http://124.221.94.86/mobistj/reg.php?id=` | `StringBuilder.append` |
| `smali/com/zwyouto/main/logind$4.smali` | 66 | v4 | `http://124.221.94.86/mobistj/vers.php` | `new HttpGet(url)` |
| `smali/com/zwyouto/main/logind$5$9.smali` | 74 | v5 | `http://124.221.94.86/mobistj/check.php?ip=` | `StringBuilder.append` |
| `smali/com/zwyouto/main/mudmaind$4.smali` | 74 | v5 | `http://124.221.94.86/mobistj/check.php?ip=` | `StringBuilder.append` |
| `smali/com/zwyouto/main/mudmaind$FileDownloadTask.smali` | 107 | v0 | `http://124.221.94.86/mud/upload.php` | `iput urlServer` |
| `smali/com/zwyouto/main/mudmaind$FileUploadTask.smali` | 107 | v0 | `http://124.221.94.86/upload.php` | `iput urlServer` |

- **是否共用同一 authority：否。** 12 处是 12 个独立 `const-string`，host 与 path 拼在同一个字符串里；
  但它们都是 `http://<host>/...`，所以 P3 只需一条「前缀替换」规则、P4 只需一条同构注入规则。
- 12 处都是**方法体内的编译期常量**（不是集中配置字段/资源字符串/SharedPreferences 默认值）：
  `res/values*` 无业务 `http://` 地址，`res/layout*` 命中的只是 `xmlns:android` 命名空间，`assets/` 无地址。
- `grep -rho 'http://124\.221\.94\.86/' smali | wc -l` = **12**；12 个文件各 1 处。

## 3. 协议、端口与发现规则

- **端口**：UDP 45871（动态/私有端口段，避开 5001/5003/5004/8080/15080）。
  服务端广播目的端口与客户端 `LanDiscovery.PORT` 必须一致；改端口只需改这一个常量（以及服务端）。
- **包格式**（schema 1，与 `tools/lan_beacon` 约定）：

  ```json
  {"schema":1,"name":"...","host":"198.18.1.42",
   "services":{"game":5001,"ws":5004,"mobile":8080,"ai":15080},
   "version":"1.0","ts":1234567890}
  ```

  `host` 是裸 IPv4 字面量（无 scheme、无端口）。
- **客户端校验**（顺序等于 smali 里的分支顺序）：
  1. 能按 UTF-8 解析为 JSON（`org.json.JSONObject`，不是手写解析）；
  2. `schema == 1`；
  3. host 优先取**收到包的源地址** `packet.getAddress().getHostAddress()`（多网卡 PC 的 JSON
     `host` 可能是 WSL/VMware/Hyper-V 另一张网卡的不可达 IP）；源地址非法时才用 JSON 的 `host`；
     最终 host 必须是合法 IPv4（匹配 `[0-9]{1,3}(\.[0-9]{1,3}){3}` 且每段 ≤ 255，不接受 IPv6）；
  4. `services.mobile` 存在且 `1 ≤ port ≤ 65535`（缺失或 0 视为无效，不猜 8080）。
- **监听窗口 4 秒**：服务端默认每 2 秒一包，4 秒覆盖 2 个周期，避免「窗口刚好错过一包」的竞态。
  收到**第一条有效包**后立即结束监听（`sBase` 已写就停），所以成功时首屏几乎不等待；
  只有没收到包时才走满 4 秒再回落。
- **探测包（可选加速）**：启动时客户端向 `255.255.255.255:45871` 发一包
  `{"schema":1,"probe":"zfxx"}`；服务端若支持，收到后立即**单播**回一包完整广播，首屏等待从
  「最多 4 秒」降到几十毫秒。服务端未实现也不影响正确性（只是等广播）。
- **MulticastLock**：开始监听前 `WifiManager.createMulticastLock("zfxx")` +
  `setReferenceCounted(false)` + `acquire()`；窗口结束/线程退出（含异常）时 `release()`。
  官方只承诺「持锁后 WiFi 栈会上交多播包」，部分 ROM 不持锁收不到广播，所以持锁是必需的；
  清单需 `android.permission.CHANGE_WIFI_MULTICAST_STATE`（普通权限，targetSdk 19/24 都不弹窗）。
- **URL 改写**：`url(baked)` 把 `baked` 的 scheme+authority 换成发现到的 base，path 原样保留；
  未发现时**原样返回同一对象**（smali 是 `return-object p0`）。12 处 URL 的 path 不受影响。
- **日志 tag**：`ZFXX-LAN`（`adb logcat -s ZFXX-LAN`）。关键行：
  - 收到包：`beacon host=198.18.1.42:8080 name=天宫仙武 A`
  - 采用：`discovery OK base=http://198.18.1.42:8080`
  - 回落：`window closed, base=null`
  - 持锁失败：`multicast lock unavailable`（发现仍继续，只是没锁）
  - 线程启动失败：`discovery thread start failed`
  - 坏包：`bad beacon: <异常>` / `IGNORE` 类信息不打印，统一走 `bad beacon`
- **不依赖**：root、`NsdManager`、mDNS、`.local` 域名解析；只用 `java.net` + Android 框架内置 `org.json`。

## 4. 实现要点

| 文件 | 内容 |
| --- | --- |
| `tools/client_patch/lan_discovery.py`（新） | `SMALI_TEMPLATE`（LanDiscovery 类全文）+ P4 注入/审计/幂等 + 清单权限补丁 |
| `tools/client_patch/patch_client.py` | 新增 `import lan_discovery` 与 P4 调用、摘要输出；P0–P3 未改 |
| `tools/client_patch/tests/test_lan_discovery.py`（新） | 离线解析规则自检 + smali 模板/清单补丁静态回归 |
| APK 内新增 | `smali/com/zwyouto/main/lan/LanDiscovery.smali`（1 个类，`extends Thread`） |
| APK 内修改 | `mudsocketd.smali`：`onCreate()` +1 行 `start(Context)`；12 处 URL 常量后各 +2 行 `url()` 调用 |
| APK 内清单 | +1 行 `CHANGE_WIFI_MULTICAST_STATE` |

`LanDiscovery` 对外两个方法 + 内部方法：

```java
public static void start(Context ctx);   // 持 MulticastLock，起线程：发探测包 + 监听 4 秒
public static String url(String baked);  // 用发现的 base 换掉 baked 的 authority；没有则原样返回
```

幂等（同一解包目录重复执行不重复注入）：

- 清单已有权限 → 跳过；类文件内容与目标一致 → 跳过/不一致则覆盖；
- `mudsocketd.onCreate` 里已含 `start(Context)` → 跳过；
- 每处常量检查「下一非空行是否已是 `url()` 调用」→ 已是则跳过；
- 结束时审计：URL 常量必须 12 处、`url()` 调用必须 12 处，否则抛错，避免「构建成功但补丁没打全」。

回退：不打 P4 的旧流程与行为不变。打过 P4 但没收到广播时，12 处 URL 原样使用 `--host` 写入的值，
**不崩溃、不额外重试**；唯一代价是首个请求可能最多等 4 秒（窗口内 `url()` 会 join）。

## 5. 部署注意

- **回落地址要带端口**：出厂包 URL 无端口（`http://124.221.94.86/`）。若 `--host 198.18.1.42`
  且发现失败，回落是 `http://198.18.1.42/`（80 端口）。建议 `--host <ip:8080>` 让回落也指向真实网关。
- **发现端口取广播包里的 `services.mobile`**，与打包时的端口无关；服务端 beacon 的 mobile 必须等于真实网关端口。
- **服务端**：每 2 秒广播一包到 45871/UDP（`255.255.255.255` 或子网广播均可）；若支持探测，
  收到 `{"schema":1,"probe":"zfxx"}` 后立刻向源地址/源端口**单播**回完整广播包。客户端绑定 `0.0.0.0:45871`。
- **同 WiFi 不同频段（2.4G / 5G）通常也能收到广播**，因为同一 SSID 下两个频段通常是**同一子网**
  （同一 AP 桥接，广播会转发到两个频段）。真正会挡广播的是：**AP 隔离（client isolation）**、
  **访客网络/隔离 VLAN**、不同子网/不同路由器网段、以及部分 AP 的广播抑制/IGMP snooping 策略。
  不是「2.4G 收不到 5G 的包」这种频段问题。
- **MulticastLock 不会突破 AP 隔离**：它只影响本机 WiFi 栈是否上交多播/广播，不改变 AP 是否转发。

## 6. 发现失败时的表现

- 应用**不崩溃**、不报错弹窗；12 处请求全部走打包时写入的 `--host` 地址（回落）。
- 日志：`window closed, base=null`，**没有** `discovery OK base=...`。
- 首个请求可能最多等约 4 秒（`url()` join 发现线程）；之后线程已结束，不再等待。
- 若 `multicast lock unavailable`：锁没拿到（缺权限/无 WiFi 服务），发现仍继续但部分 ROM 可能收不到包。
- 若出现 `discovery thread start failed`：线程没起来（极罕见），等同于完全回落。

## 7. 已知边界 / 未验证项

- **未做真机安装验证**（按用户要求少做真机）。
- **未在真实多网卡环境验证**：手机同时连 WiFi/VPN/蜂窝时，`0.0.0.0` 绑定的 socket 通常能收到 WiFi 广播，
  但多网卡的路由/优先级未实测；源地址优先规则正是为此设计，但未在真机验证。
- **广播是否被部分路由器过滤未测**：AP client isolation / 访客网络 / 广播抑制会拦掉；本实现无法绕过。
- **探测包服务端支持未联调**（另一路在加）；客户端已发，服务端未实现时只是慢一点，不影响正确性。
- **MulticastLock 的 ROM 差异未实测**：已按官方建议持锁并加权限；个别 ROM 仍可能不交包。
- 只支持 IPv4；多台服务器同时应答时取**第一条有效包**（收到即提前结束窗口，后续不再记录）。
- 4 秒窗口 + 服务端 2 秒周期意味着最坏回落等待约 4 秒；若服务端广播周期变大，客户端窗口需同步调整。
- 未改 `tools/lan_beacon`（另一路在写）；本文档只定义客户端消费的协议契约。
- targetSdk 由另一路 P5 从 19 抬到 24（安装门槛），本路未动 `apktool.yml`。
- 未做 git 操作。

## 8. 装机后三步验证（未执行，留待有设备时）

1. **看客户端日志**：`adb logcat -s ZFXX-LAN`，启动应用后：
   - 成功：`beacon host=<PC IP>:8080 name=...` 且随后 `discovery OK base=http://<PC IP>:8080`；
   - 回落：只有 `window closed, base=null`（查路由器 AP 隔离/访客网络、PC 防火墙是否放行 UDP 45871、
     服务端是否在广播）；若同时看到 `multicast lock unavailable`，优先怀疑持锁/权限。
2. **验证真的用了发现地址**：用 `--host 198.19.255.1:8080`（不可达占位）打包安装；能登录 = 走发现地址；
   登录失败且日志为 `base=null` = 回落到占位地址（符合预期）。
3. **验证地址变化自动跟随**：PC 换 IP（重启网络/DHCP 变化）后不重装客户端，重启应用能继续登录；
   对比日志里的 `base` 是否等于新 IP。顺带确认 `probe` 生效时首屏等待明显小于 4 秒
   （看 `discovery OK` 与进程启动的时间差）。

## 9. 构建与测试命令

```bash
# 构建（产物 tmp/zfxx_client_lan.apk，PKCS#7 测试签名）
cd ./tools/client_patch
./build_patched_client.sh --host 198.18.1.42:8080 --out tmp/zfxx_client_lan.apk

# 离线解析/模板自检（打印 SELFTEST OK）
py -3 tests/test_lan_discovery.py
```

本轮实测输出与再解包证据见 `kernel/evidence/lan/CLIENT_DISCOVERY.md` 末尾新增的 §7。

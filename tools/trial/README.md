# ZFXX 试运行 · 一键启动

给局域网里的真玩家开一局：FluffOS 驱动 + AI 网关 + 局域网广播 + 手机登录站点，一条命令拉起。
纯标准库，Windows 上 `py -3`（Python 3.10+）即可，不需要装任何依赖。

## 三步上手

```bat
:: 1. 双击 start.bat（首次会弹一次 UAC，点“是”自动放行玩家端口，之后不再弹）
::    等价命令行：py -3 tools/trial/start.py
::    只补防火墙（已放行则立即通过）：双击 tools\trial\firewall.bat

:: 2. 让玩家连：把连接卡里的 198.18.x.x:5001 发给同一 WiFi 下的人
::    自己看状态：
py -3 tools/trial/status.py

:: 3. 停止（按 PID 文件精确停，端口兜底）
py -3 tools/trial/stop.py
```

双击 `start.bat` / `stop.bat` 等价于上面的命令（窗口会 pause，方便看输出）。
`start.bat` 会先调 `firewall.bat` 幂等放行 TCP 5001/5004/8080/15080 与 UDP
45871：规则齐全时立即通过，所以第二次双击不会再弹 UAC。

运行态全部在 `zfxx_next/trial_run/`（已加 `.gitignore`）：

| 路径 | 内容 |
| --- | --- |
| `trial_run/lib/` | 从原服复制并打好补丁的运行副本（可随时删，下次自动重建） |
| `trial_run/logs/driver.log` | 驱动控制台输出 |
| `trial_run/logs/gateway.log` | AI 网关日志 |
| `trial_run/logs/beacon.log` | 广播日志 |
| `trial_run/logs/mobile.log` | 手机登录站点请求日志（每请求一行） |
| `trial_run/pids.json` | 本次拉起的 PID，stop/status 依赖它 |
| `trial_run/CONNECTION_CARD.md` | 连接卡写盘版（每次 start 覆盖），可直接转发给玩家 |

原服 `mudlib` **只读**：启动器只复制、不写入。

## 服务与端口

### 玩家端口（本启动器实际使用）

| 服务 | 端口 | 协议 | 说明 |
| --- | --- | --- | --- |
| FluffOS telnet | **5001** | TCP | MUD 客户端直连，安卓客户端登录行也发到这里 |
| FluffOS WebSocket | **5004** | TCP | 网页/WS 客户端 |
| AI 网关 | **15080** | HTTP | `--host 0.0.0.0`，Bearer token 见 `tools/ai_bridge` 文档 |
| 局域网广播 | **45871** | UDP | 服务端每 2s 广播，客户端监听同端口 |
| 手机登录站点 | 8080 | HTTP | 安卓客户端登录引导（桩，只放行；见下） |

### 开发/隔离端口（本启动器从不占用）

| 端口 | 用途 |
| --- | --- |
| 15001 / 15004 | 其他代理的隔离实例（`verify/fluffos_boot.py` 默认 15101/15104） |

## 安卓客户端：桩站点已提供

**结论：启动器会起手机登录站点（`tools/trial/mobile_site.py`，8080），它只负责
「放行」，不校验账号；账号鉴权在 FluffOS 游戏端口（5001）。站点不是安全边界。**

客户端流程（`tools/client_patch` 在构建时把地址写成 `http://<HOST>:8080/mobistj/`）：

```
vers.php -> check.php -> loginto.php -> 拿服务器列表(ip:port) -> 连 5001
```

桩站点的返回逐字节照原服 `<UPSTREAM_ROOT>\WWW\mobi\*.php` 与旧内核
`kernel/zfxx_kernel/mobile_gateway.py`：

| 路径 | 返回 |
| --- | --- |
| `vers.php` | `1.0`（无换行） |
| `check.php` | `<FIXED_KEY>\n`（固定 key，不校验） |
| `loginto.php` | `$l#ZFXX 试运行&<host>&5001&5002&2021-11-11 1:11&byname666\|<id>@zfxx.local\n` |
| `reg.php` | `注册成功`（不落库） |
| `userinfo.php` | `$i#id\|pass\|\|\|null` |
| 其它 | 404 + 一行纯文本（不返回 HTML 错误页） |

`host` 优先回显请求的 `Host` 头（客户端填什么地址就回什么地址，多网卡不会选错），
拿不到再用本机局域网 IP；`--game-host` 可强制。

**为什么不校验账号**：真正的登录在游戏端口。客户端拿到列表后连 `IP:5001`，按
`ver1.0` 挑战 → 发 `vers` 行 → 发 `账号║密码║byname666║邮箱`；FluffOS 发现账号
不存在会自动进入建角色流程。桩站点上的「注册/登录成功」只代表客户端愿意继续走到
Socket，不代表这个账号存在——站点密码也不是游戏密码。

**站点不是安全边界**：它不存账号、不校验口令，对任何 id/pass 都回同一条服务器
列表。把它暴露在局域网里等于公开一个引导页，真正的账号保护在游戏端口的 LPC 存档。
账号桥（读写 LPC 存档、让站点账号与游戏账号同步）仍是后续工作；现在不需要它也能
进游戏。

**接入后的完整跑通记录**：`kernel/evidence/trial/LAUNCHER_INTEGRATION.md`（五件服务
全起、8080 四条协议回放、用站点返回的 `host:5001` 真 telnet 过 `ver1.0`、stop 后
端口全释放）。**仍未做真机验证**：桩站点只放行，客户端能否登录取决于它自己是否另有
账号判读，站点不替它兜底。

其他入口：

- **PC telnet**：连 `IP:5001`，按 `ver1.0` 挑战 → 发 `vers` 行 → 发
  `账号║密码║byname666║邮箱`，账号不存在时 FluffOS 自动进入建角色流程；
- **PC WebSocket**：连 `ws://IP:5004/`；
- **AI**：走 15080（或 `mcp_gateway.py` 接 MCP）。

客户端卡在哪一步，看 `trial_run/logs/mobile.log`：每个请求一行（方法、路径、
来源 IP、状态码、耗时）。

## 常见故障

| 现象 | 原因 / 处理 |
| --- | --- |
| `清理未完成，端口仍被占用` | 端口被**非本启动器**的进程占着（比如别的 driver.exe 实例）。输出里会打印 PID 与进程名；确认后手工结束，或换 `--game-port/--ws-port/--ai-port/--mobile-port` |
| 驱动起不来 / `telnet 端口` 超时 | 看 `trial_run/logs/driver.log` 尾部（启动器失败时已自动打印 20 行）。常见：驱动路径不对（`--driver`）、`config.fluffos` 生成失败、mudlib 编译错误 |
| 玩家连不上，本机 telnet 127.0.0.1:5001 正常 | **先看连接卡「局域网防火墙」行**（同内容在 `trial_run/CONNECTION_CARD.md`）：不是「已放行」就双击 `tools\trial\firewall.bat`（首次弹一次 UAC），它幂等补齐入站 8080/15080（TCP）、45871（UDP）与出站 45871（UDP），5001/5004 已由 `MUD_Game` 覆盖时直接复用、不改动它。仍提示「未完整放行」时手工兜底：管理员 PowerShell `New-NetFirewallRule -DisplayName "ZFXX game" -Direction Inbound -Protocol TCP -LocalPort 5001,5004,15080,8080 -Action Allow`；广播出站 UDP 45871 也要放行（客户端入站 45871） |
| 客户端发现不了服务器 | 手机与 PC 不在同一子网，或 AP 隔离；先换同一 WiFi、确认 UDP 45871 放行。客户端持续发现（每 2–3 秒一轮），服主换 IP 后通常几十秒内自动跟上，**不用重装**；发现始终失败才回落 APK 打包 IP，玩家无需填 IP。只有换网段 / AP 隔离 / 广播被抑制才需要重新打包 |
| 安卓客户端登录页卡住 | 看 `trial_run/logs/mobile.log`：没有请求说明 8080 不通（防火墙/不同网段）；有 `loginto.php` 却没连 5001，说明卡在客户端后续逻辑或游戏端口 |
| `手机站点起不来，8080 被占` | 清理阶段会打印占用 PID 与进程名；非白名单进程**拒绝强杀**，确认后手工结束。注意客户端把地址写死成 `:8080`（`tools/client_patch`），换 `--mobile-port` 只对 PC/回放有效，真机必须腾出 8080 |
| 客户端提示版本不对 / 卡在版本检查 | 桩的 `vers.php` 固定回 `1.0`（与原服同值）。若客户端要求更高版本号，同步 `mobile_site.py` 的 `VERSION` 并重启；先看 `mobile.log` 有没有 `vers.php` 请求，没有就是 8080 不通 |
| 服务器列表里的 IP 不是连接卡上的 IP | `host` 默认回显请求的 `Host` 头：用 `127.0.0.1:8080` 打开站点就会回 `127.0.0.1`，真机请用连接卡里的局域网 IP；多网卡/反代下用 `--game-host <IP>` 强制 |
| 安装时报 `INSTALL_FAILED_DEPRECATED_SDK_VERSION` | 玩家装的是旧包（targetSdk 19）。换服主提供的新包（`client_patch` 的 P5 已把安装下限提到 targetSdk 24） |
| 点客户端里的“更新”后闪退 | 已知限制：targetSdk 24 下内置更新走 `file://` 触发 `FileUriExposedException`，不可用。用服主给的 APK 直接覆盖安装，不要走客户端内更新 |
| `补丁状态不一致，自动重建` | 运行副本被改过或补丁集变了；启动器会删掉 `trial_run/lib` 重新复制 + 打补丁。想跳过重建用 `--rebuild` 强制，或直接删目录 |
| `--check` 通过但游戏行为不对 | `apply.py --check` 只对补丁清单负责，不验证运行期；看 `driver.log` 有没有编译/运行错误 |
| 启动失败，但端口探测明明正常，日志尾部是 `NameError` / `ImportError` | 某个被依赖的脚本（`beacon.py`、`gateway.py` 等）正在被并行编辑，磁盘上是中间态。等它落定后重跑；不要在这种情况下改启动器或手工补服务 |
| PID 文件丢了，`stop.py` 没停掉广播 | 新版 beacon 绑定 UDP 45871 收探测包，可按端口兜底；若仍残留，`stop.py` 会按命令行唯一匹配本仓库的 `lan_beacon/beacon.py`。多个匹配时只打印不杀，避免误伤别的部署 |

## 安全边界

- 只杀**自己拉起**的：优先用 `pids.json`；没有就按约定端口找 PID；进程名不在
  `driver.exe / python.exe / py.exe / pythonw.exe` 白名单时**拒绝强杀**并打印占用者。
- 不按镜像名整批杀（绝不 `taskkill /IM driver.exe`）。
- 所有探活都有超时（驱动默认 120s，网关 60s，广播 20s），任何一步失败会打印
  20 行日志并回滚已启动的服务，不留半套。
- **手机登录站点（8080）不是安全边界**：不存账号、不校验口令，对任何 id/pass 都回
  同一条服务器列表；真正的鉴权在 5001 的 LPC 存档。

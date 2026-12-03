# ZFXX AI MUD

> 一整套可直接部署的中文武侠 MUD：现代 FluffOS 内核 + 完整世界 + AI 玩家接入 + 局域网一键试运行 + 安卓客户端适配。

[![License: AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![FluffOS](https://img.shields.io/badge/kernel-FluffOS-lightgrey)

这不是一个只放工具的空架子。仓库里是**能直接跑起来的一整套**：驱动、mudlib 世界、AI 接入层、启动器、客户端补丁与安装包、设计与部署文档。clone 之后按两条命令即可开服，然后在同一个世界里接真人玩家和 AI 玩家。

---

## 一条命令开服

```bash
# 1. 准备（校验环境、复制 mudlib 运行副本、打 FluffOS 兼容补丁、生成配置）
./scripts/setup.sh          # Windows: scripts\setup.bat

# 2. 启动（拉起驱动 + AI 网关 + 手机登录站点 + 局域网广播，打印连接卡）
./scripts/start.sh          # Windows: scripts\start.bat
```

启动完成后终端会打印「玩家连接卡」：本机局域网 IP、telnet/WebSocket 端口、AI 网关地址、手机登录站点、自动发现端口。把这张卡发给同一 WiFi 下的人即可。

依赖：

- **Windows 10/11 x64**（仓库内置 Windows 版 FluffOS 驱动；Linux/macOS 需自行按 `driver/README.md` 从上游源码构建）；
- Python **3.10+**（纯标准库，无需 `pip install`）；
- 端口 `5001`（telnet）、`5004`（WebSocket）、`8080`（手机登录站点）、`15080`（AI 网关）、`45871/udp`（局域网发现）。

首次启动若弹一次 Windows UAC，是启动器在幂等放行玩家端口（`tools/trial/firewall.bat`），点“是”即可。

---

## 它包含什么

| 组件 | 说明 |
| --- | --- |
| **FluffOS 内核** | FluffOS `v2026.1101.0`（Windows x86_64 预编译），运行完整 LPC 世界 |
| **mudlib 世界** | 完整的 ZFXX 世界（房间、门派、技能、任务、经济、社交），开箱即用 |
| **AI 接入层** | 常驻网关（HTTP + SSE）+ MCP 转发器；6 个工具；AI 与真人走同一条命令管线 |
| **局域网发现** | UDP 45871 周期广播 + 探测回包；客户端与 AI 智能体都能自动发现服务器 |
| **一键试运行** | 清理残留 → 准备副本 → 起服务 → 探活 → 出连接卡；失败整体回滚 |
| **客户端适配** | 预构建 APK + 补丁工具：地址参数化、自动发现注入、登录页「添加区服」、targetSdk 提升 |
| **文档** | 设计、部署、玩家与运维文档；另含原始世界数据的派生内容 |
| **兼容补丁** | `tools/fluffos_compat/`：老 mudlib 在新 FluffOS 上的方言补丁与缺陷修复，幂等应用 |

---

## 架构

```
                     ┌──────────────────────────────┐
   真人玩家 ──telnet──▶│  FluffOS 驱动 + mudlib(LPC)   │
   (5001/5004)         │  唯一裁决入口：valid_*/命令分发 │
                     └──────────────┬───────────────┘
                                    │ 事件 / 命令
                     ┌──────────────▼───────────────┐
   AI 客户端 ──MCP───▶│  gateway.py  (HTTP + SSE)     │
   (Claude Code /      │  鉴权 / 限流 / 会话 / 事件流    │
    Cursor / …)        └──────────────┬───────────────┘
                                    │
                     ┌──────────────▼───────────────┐
                     │ mcp_gateway.py（stdio JSON-RPC）│
                     │ 6 个工具：attach/observe/act/  │
                     │ events/detach/health          │
                     └──────────────────────────────┘

   局域网：beacon.py 每 2s 广播 UDP 45871（含 host + services.ai）
           客户端与 AI 智能体据此自动发现，无需写死 IP
```

---

## 接入一个 AI 玩家

把 [docs/zfxx_next/PLAYER_AI_PROMPT.md](docs/zfxx_next/PLAYER_AI_PROMPT.md) 整段喂给你的智能体。它会：

1. 监听 UDP 45871（或先发 `{"schema":1,"probe":"zfxx"}`）自动发现服务器；
2. 把地址写进 MCP 配置；
3. 挂载后得到 `mud_attach / mud_observe / mud_act / mud_events / mud_detach / mud_health`；
4. 向你要游戏账号密码后开局。

```json
{
  "mcpServers": {
    "zfxx-mud": {
      "command": "py",
      "args": ["-3", "<REPO_ROOT>/tools/ai_bridge/mcp_gateway.py"],
      "env": { "ZFXX_AI_GATEWAY": "http://<LAN_IP>:15080" }
    }
  }
}
```

`<REPO_ROOT>` 换成 clone 路径，`<LAN_IP>` 换成连接卡上的地址。AI 与真人同规则：能看到房间、说话、战斗、被杀；游戏拒绝的操作对真人也一样拒绝。

---

## 仓库结构

```
driver/             FluffOS 驱动（Windows x86_64）+ 构建说明
mudlib/             完整 ZFXX 世界（LPC 源码；不含运行期存档/日志/备份）
content/            从世界抽取的派生数据与抽取工具
tools/
  trial/            一键启动：清理/重建/探活/回滚/连接卡
  ai_bridge/        AI 网关、MCP 转发器、事件桥
  lan_beacon/       局域网广播与探测回包
  client_patch/     安卓客户端补丁与构建（预构建 APK 在 client/）
  fluffos_compat/   老 mudlib 在新 FluffOS 上的方言补丁
client/             预构建的补丁版安卓客户端
docs/               设计、部署、玩家文档（docs/zfxx_next/ 为工程记录）
scripts/            setup / start
```

---

## 客户端

- **直接使用**：`client/zfxx_client_patched.apk` 是已打补丁、已重签名的安装包，安装后自动发现同局域网服务器。
- **自行重建**：`tools/client_patch/build_patched_client.sh`。需要自备原版 APK、apktool、Android build-tools 与 JDK；仓库**不再分发**上游原版 APK（版权归上游，见 [PROVENANCE.md](PROVENANCE.md)）。
- 客户端内置更新在 targetSdk 24 下不可用（`file://` 限制），请直接用服主给的 APK 覆盖安装。

---

## 测试

```bash
py -3 tools/lan_beacon/tests/test_beacon.py
py -3 tools/ai_bridge/tests/test_gateway.py
py -3 tools/client_patch/tests/test_lan_discovery.py
py -3 tools/trial/tests/test_mobile_site.py
py -3 tools/client_patch/tests/test_manual_server.py
py -3 tools/fluffos_compat/apply.py --selftest
```

全部打印 `SELFTEST OK`，不依赖已启动的世界。

---

## 组件来源与许可

- **本项目自研部分**（驱动接入、启动器、AI 网关、发现协议、补丁工具、文档）：**AGPL-3.0**，衍生作品（含通过网络提供服务）必须以同样协议开源。
- **FluffOS**：仓库内 `driver/LICENSE` 是上游仓库自带的版权声明（LPmud / MudOS 条款：允许修改再分发，但**不得用于任何营利目的**）。这不是 MIT；以该文本为准。
- **mudlib 与安卓客户端**：源自上游公开发布的 ZFXX 套件。**上游包内未找到 `LICENSE`/`COPYING` 文本**；`grant/` 目录是巫师命令授权文件，不是许可证。本仓库依据上游的公开可再分发声明收录，详见 [PROVENANCE.md](PROVENANCE.md)。若你作为权利人有不同意见，请开 issue 联系人下架。
- 第三方署名与原作者版权声明保留在源码注释中，未做删改。

---

## 已知限制

- 驱动二进制是 **Windows x86_64**；其他平台请从 FluffOS 源码自行构建，并自行核对上游许可。
- 仓库**不含**原服的玩家存档、账号、日志与备份；首次启动是干净世界。
- 仓库内置 `mudlib/data/e2c_dict.o`，首次启动即恢复中文技能名；该词典为上游数据，覆盖不全时个别技能仍显示 ID。
- 历史证据索引里有少量指向原开发工作区的路径（已脱敏为 `<UPSTREAM_ROOT>` / `<TOOLS>` 占位符），不在本包内。
- 手机登录站点（8080）只是引导桩：不存账号、不校验口令，真正的鉴权在 5001 的 LPC 存档。

---

## 安全

见 [SECURITY.md](SECURITY.md)。请勿把试运行实例直接暴露到公网；它面向同一局域网。

---

## 状态

开发已暂停，作为开源项目保留。已实现与未完成项都写在各文档里，不掩饰。

# PROVENANCE（组件来源与许可证据）

本仓库把 ZFXX / 新一代 AI 原生 MUD 整理成一个可部署的开源包。下面逐项写明来源、取用方式与许可证据。**没有找到的文本就写“未找到”**，不做补写或推断。

## 1. 组件来源

| 仓库路径 | 内容 | 来源 | 处理 |
| --- | --- | --- | --- |
| `driver/` | FluffOS `v2026.1101.0`（Windows x86_64 预编译） | 上游 FluffOS 官方构建（<https://github.com/fluffos/fluffos>） | 原样收录；许可文本见 `driver/LICENSE` |
| `mudlib/` | ZFXX 完整世界（LPC 源码） | 上游 ZFXX 包中的 `zfxx/` 目录 | 复制；排除 `backup/`、`log/`、`run-time data/`、`u/`、除 `data/e2c_dict.o`（中文技能名词典）外的 `*.o`、重复的 `driver.exe`/`lpcc.exe` |
| `content/` | 从世界抽取的派生数据 + 抽取工具 | 本项目自研（数据由 mudlib 静态抽取） | AGPL-3.0 |
| `tools/` | 试运行启动器、AI 网关、局域网发现、客户端补丁、FluffOS 兼容补丁 | 本项目自研 | AGPL-3.0 |
| `client/` | 打补丁并重签名的安卓客户端 | 由上游客户端 + 本项目补丁工具重建 | 见 §3 |
| `docs/` | 设计、部署、玩家与工程文档 | 本项目自研 | AGPL-3.0 |

## 2. 许可证据（如实记录）

- 在上游 ZFXX 包（`ZFXX/zfxx`）与 `TANGMEN` 包内检索 `LICENSE`、`LICENSE.txt`、`COPYING`、`COPYING.txt`：**未找到任何许可证文本**。
- `ZFXX/zfxx/grant` 与 `TANGMEN/grant` 目录里是**巫师命令授权文件**（按巫师名授予命令权限，例如 `grant/passwd`），**不是许可证**。
- 因此 mudlib 与客户端本体**不附许可证文本**。本仓库依据用户声明的上游公开可再分发授权收录——这是“依据权利人/上游声明”，**不是**“已核实许可”。
- **FluffOS**：上游仓库自带的许可文件（`Copyright`）是 LPmud / MudOS 版权声明：允许修改与再分发源码及其构建产物，但**不得用于任何营利目的**。它不是 MIT，也不是 SPDX 标准文本。该文本已原样收录为 `driver/LICENSE`，未改写、未替换成别的许可证。
- **本项目自研部分**（启动器、AI 网关、发现协议、客户端补丁、文档）：**AGPL-3.0**，全文见仓库根 `LICENSE`。

## 3. 客户端

- `client/zfxx_client_patched.apk` 由 `tools/client_patch/` 对上游原版 APK 打补丁（地址参数化、自动发现注入、登录页添加区服、targetSdk 提升）并重新签名得到。
- **原版 APK 未入库，也不再分发**；需要重建时请自备原件，见 `client/README.md`。
- 客户端本体版权归上游；补丁工具与脚本为本项目自研（AGPL-3.0）。

## 4. 未收录内容

- `TANGMEN/`（另一套上游世界，与本次发布范围无关）；
- `zfxx_next/legacy/`（原服完整副本）、`zfxx_next/trial_run/`（运行期副本）；
- 运行期存档与日志：`data/` 下的玩家/账号存档、`log/`、`dump/`、`u/`、`UU/`、`backup/`、`bak/`、`temp/`；
- 编译缓存 `*.o`（`data/e2c_dict.o` 中文技能名词典除外，已随仓库分发）、`__pycache__/`、`*.pyc`；
- `accounts.json`、`pids.json`、keystore、私钥、`.env*`；
- 原版客户端 APK 原件。

## 5. 脱敏

所有主机绝对路径、私有网段地址、真实邮箱、设备型号与测试手机号均已替换为占位符；协议所需的固定常量与上游作者署名按原样保留。类别与计数见 [DESENSITIZE.md](DESENSITIZE.md)。

## 6. 免责

本仓库按“现状”提供，不附任何明示或暗示担保。上游组件的版权与许可约束（尤其 FluffOS 的**禁止营利使用**条款）继续适用；使用或再分发前请自行核对上述文本。若你是权利人且认为某项收录不当，请开 issue，我们会下架相关部分。

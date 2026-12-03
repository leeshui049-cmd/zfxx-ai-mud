# driver/ —— FluffOS 驱动

- 版本：FluffOS `v2026.1101.0`（Windows x86_64 预编译，`driver.exe`，约 64 MiB）。
- 用途：运行 `mudlib/` 的完整 LPC 世界；`scripts/start.*` 会以 `driver.exe config.fluffos` 启动，工作目录为运行副本 `trial_run/lib/`。
- 覆盖：设置环境变量 `FLUFFOS_DRIVER=<path>` 可换成你自己的构建，启动器优先用它。

## 许可

上游 FluffOS 仓库自带的许可文件是 **LPmud / MudOS 版权声明**：允许修改与再分发，但**不得用于任何营利目的**。它不是 MIT。该文本已原样收录为 [`LICENSE`](LICENSE)，以它为准。

## 从源码构建其他平台

```bash
git clone https://github.com/fluffos/fluffos.git
cd fluffos
cmake -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j
# 产物：build/src/driver
```

构建前请阅读上游 LICENSE 并确认你的使用方式符合其“禁止营利使用”条款。仓库内的兼容补丁（`tools/fluffos_compat/`）面向较新的 FluffOS 版本。

## 注意

- 该二进制为 Windows 版；Linux/macOS 需要自行构建。
- 首次启动会由 `scripts/setup.*` 生成运行副本与 `config.fluffos`，不要把 `driver.exe` 直接放进 `mudlib/`。

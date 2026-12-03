# 贡献指南

欢迎 issue 与 PR。这个仓库的目标是**clone 下来两条命令就能开服**，任何改动都要守住这条。

## 开发环境

- Windows 10/11 x64，Python 3.10+（纯标准库，不引入第三方运行依赖）；
- 驱动：仓库内 `driver/driver.exe`，或用 `FLUFFOS_DRIVER` 指向自己的构建；
- 首次：`scripts/setup.bat`（Linux/macOS：`./scripts/setup.sh`）。

## 提交前自检

```bash
py -3 tools/lan_beacon/tests/test_beacon.py
py -3 tools/ai_bridge/tests/test_gateway.py
py -3 tools/client_patch/tests/test_lan_discovery.py
py -3 tools/trial/tests/test_mobile_site.py
py -3 tools/fluffos_compat/apply.py --selftest
```

全部应为 `SELFTEST OK`。另请确认：

- `git status` 里没有 `trial_run/`、`__pycache__/`、`*.o`、存档或日志；
- 没有新增主机绝对路径、私有网段 IP、真实邮箱、账号口令、设备序列号；
- 改 mudlib 时优先用 `tools/fluffos_compat/mudlib_fixes/` 的补丁形式，而不是直接改 `mudlib/`（保持上游可复现）。

## 代码风格

- Python：标准库优先，`from __future__ import annotations`，中文注释说明“为什么”；
- 补丁脚本必须幂等，重复执行不产生差异；
- 新增行为要有最小的可运行自检（`assert` 或 `test_*.py`），不引入测试框架；
- 不提交生成物（运行副本、编译缓存、构建产物），除非是明确要分发的二进制（`driver/`、`client/*.apk`）。

## 许可

你提交的代码默认按 **AGPL-3.0** 授权（见 `LICENSE`）。同时请确认你没有把上游受限内容（尤其 FluffOS 的禁止营利条款涉及的部分）以违反其条款的方式引入。

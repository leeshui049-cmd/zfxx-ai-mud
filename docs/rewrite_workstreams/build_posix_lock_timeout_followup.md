# 构建 POSIX 锁超时收口（2026-11-20）

## 范围与结论

本工作面只修改构建恢复实现和对应测试，不代表 TANGMEN 游戏整体重写完成，不代表正式部署、FluffOS 启动、玩家客户端/MCP、存档迁移或全量内容兼容已经验证。

- changed_branch=`build_lock_posix_nonblocking_deadline`
- changed_field=`cross_process_lock.posix_flock_and_shared_deadline`
- 正式源码：`.\build\build_lpc.py`
- 正式测试：`.\build\tests\test_build_lpc.py`
- 原始构建源码 baseline SHA-256：`083A8526B64B3102E1E4F3B6B9250BC0C5B1B30C96A0A0D2FD9EBF4808EAD228`
- 当前构建源码 SHA-256：`75CD33B1042714FB69229C4A86B279A790C918B1ACBCB17F89F89BA275DC4C1B`
- 原始测试 baseline SHA-256：`3003C85A0655F7D560563C6CE786B794B1E923E1C1AC00BBCB4AFA5D81C299F5`
- 当前测试 SHA-256：`8912669B7E49BEACDE1433733D545EC7CC2D1B4A1D6898D8B5362589B3F33699`

## 发现与修改

独立复审 `.\docs\parallel_agents\28_build_python_review.md` 复现了原实现的 HIGH：POSIX 分支直接调用阻塞式 `fcntl.flock(LOCK_EX)`，没有使用既有 30 秒 deadline；持锁进程存在时可无限等待。原实现还在 RLock 与 OS 锁之间分别重置等待预算。

本次修改：

1. `_file_lock()` 在进入本进程 RLock 前建立单一 `time.monotonic()` deadline，并把同一 deadline 传给 `_thread_lock()`；RLock 与 OS 锁总等待受同一预算约束。
2. `_thread_lock()` 按剩余时间调用 `RLock.acquire(timeout=remaining)`，过期立即返回 `DeploymentFailure(... wait timeout)`。
3. POSIX 分支改为 `fcntl.LOCK_EX | fcntl.LOCK_NB` 循环；将 `EACCES/EAGAIN/EWOULDBLOCK/EDEADLK/EINTR/EPERM` 和 `PermissionError` 视为竞争，调用同一 deadline 的 `wait_for_lock()`；其他错误继续立即失败。
4. 只在成功获得锁后，在 `finally` 使用 `LOCK_UN`；超时路径不误解锁、不继续进入提交临界区。
5. `--check` 本次没有改成持锁快照。其并发读取旧/新混合状态风险仍是未解决设计项，报告保持 UNKNOWN/待决定，不把一次 `same=3` 升级为原子快照证明。

## 验证记录

### BASELINE

命令（对独立 baseline 镜像运行原有测试）：

```text
py -3 -B -m unittest discover -s .\tmp\build_posix_timeout_fix_20261120\baseline_run\build\tests -v
```

输入：`baseline_run/build/build_lpc.py` 与 `baseline_run/build/tests/test_build_lpc.py` 为改动前字节副本。

字面关键输出：

```text
Ran 24 tests in 1.617s
OK (skipped=1)
```

退出状态：`0`。

### MODIFIED

命令：

```text
py -3 -B -m unittest discover -s .\build\tests -v
```

输入：正式当前 `build_lpc.py`/`test_build_lpc.py`。

字面关键输出：

```text
Ran 26 tests in 2.015s
OK (skipped=1)
```

退出状态：`0`。

新增 POSIX 锁回归专测：

```text
py -3 -B -m unittest test_build_lpc.BuildLpcTests.test_posix_lock_contention_uses_nonblocking_deadline test_build_lpc.BuildLpcTests.test_posix_lock_contention_enters_after_release
```

工作目录：`.\build\tests`

字面输出：

```text
..
----------------------------------------------------------------------
Ran 2 tests in 0.223s

OK
```

退出状态：`0`。

测试覆盖：

- 永久 `EAGAIN` 竞争在缩短 deadline 后退出 `DeploymentFailure`，没有线程悬挂；所有尝试都包含 `LOCK_NB`。
- 模拟持锁者释放后，非阻塞重试最终进入临界区，并在最后调用 `LOCK_UN`。
- 原有 Windows/进程/线程锁、journal、恢复、GB18030/BOM/CRLF 和失败回滚测试保持通过。

### 编译与 overlay 检查

命令：

```text
py -3 -B -m py_compile .\build\build_lpc.py .\build\tests\test_build_lpc.py
```

字面输出：`PY_COMPILE_EXIT=0`

退出状态：`0`。

命令：

```text
py -3 -B .\build\build_lpc.py --check
```

字面输出：

```text
same           adm\daemons\aigatewayd.c
same           adm\daemons\aistated.c
same           include\aigateway.h
summary same=3
OVERLAY_CHECK_EXIT=0
```

退出状态：`0`。这是只读 overlay 比较，不是正式部署或 FluffOS 运行证明。

### 编码/换行

当前两个 Python 文件均无 BOM，使用原始 LF 换行（CRLF=0；不存在混入的裸 CR；本项目 Python 文件的换行形状保持）。构建 overlay 的 GB18030/BOM/CRLF 行为由原有 26-test 全套中的 payload tests 覆盖；本次未修改 LPC overlay 内容。

## 事务工件

- `.\tmp\build_posix_timeout_fix_20261120\MODIFIED_FILE`
- `.\tmp\build_posix_timeout_fix_20261120\DIFF_FILE.diff`
- `.\tmp\build_posix_timeout_fix_20261120\VERIFICATION.txt`
- `.\tmp\build_posix_timeout_fix_20261120\ROLLBACK.sh`（Git Bash mode `755`）
- 修改文件副本：`MODIFIED_build__build_lpc.py`、`MODIFIED_build__tests__test_build_lpc.py`
- 基线副本：`baseline_build__build_lpc.py`、`baseline_build__tests__test_build_lpc.py`

回滚脚本接受 `TARGET_ROOT BASELINE_ROOT`，只恢复 `build/build_lpc.py` 与 `build/tests/test_build_lpc.py`。

回滚独立副本命令/结果：

```text
C:\Program Files\Git\bin\bash.exe -lc '/e/MUD/tmp/build_posix_timeout_fix_20261120/ROLLBACK.sh /e/MUD/tmp/build_posix_timeout_fix_20261120/rollback_test/target /e/MUD/tmp/build_posix_timeout_fix_20261120/rollback_test/baseline'
```

```text
ROLLBACK_RESTORED target_root=/e/MUD/tmp/build_posix_timeout_fix_20261120/rollback_test/target baseline_root=/e/MUD/tmp/build_posix_timeout_fix_20261120/rollback_test/baseline
ROLLBACK_TEST=PASS build_lpc_match=True test_match=True formal_still_modified=True formal_build_lpc=75CD33B1042714FB69229C4A86B279A790C918B1ACBCB17F89F89BA275DC4C1B formal_test=8912669B7E49BEACDE1433733D545EC7CC2D1B4A1D6898D8B5362589B3F33699
```

## 未解决边界

- 未在真实 POSIX/WSL 文件系统上启动两个独立构建进程做真实 `flock` 竞争；本次 POSIX 分支由 `fcntl` double 测试非阻塞、超时和释放后重试语义，真实跨平台行为仍需 CI/隔离机验证。
- `--check` 仍不持部署锁，可能在并发提交期间读取新旧混合状态；需要后续定义稳定快照契约后再改。
- Windows ACL/share-mode、杀毒软件占用、断电/NTFS 卷故障、成功发布后的长期回滚包、完整旧 LPC 树迁移、FluffOS 编译启动、真人客户端/MCP、存档和游戏运行兼容均未由本工作面证明。
- 本修复只解决锁等待边界，不声称构建部署整体完成，更不声称 TANGMEN 全面重写完成。

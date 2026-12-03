# Build POSIX deadline Python 独立复审

- 日期：2026-11-20（Asia/Shanghai）
- 复审性质：只读独立代码审查；本轮没有修改 `build/build_lpc.py` 或 `build/tests/test_build_lpc.py`。
- 统一重写背景：TANGMEN 的整体并行重写仍未完成。本报告只覆盖构建锁的 Python 实现，不证明 LPC/FluffOS、游戏规则、存档、客户端/MCP、正式部署或生产切换。
- 复审范围：当前正式 `.\build\build_lpc.py`、`.\build\tests\test_build_lpc.py`，以及 `.\tmp\build_posix_timeout_fix_20261120\` 的 baseline/diff/verification/report。

## 当前文件与基线

| 文件 | 当前 SHA-256 | 事务记录的修改前 SHA-256 |
|---|---|---|
| `.\build\build_lpc.py` | `75CD33B1042714FB69229C4A86B279A790C918B1ACBCB17F89F89BA275DC4C1B` | `083A8526B64B3102E1E4F3B6B9250BC0C5B1B30C96A0A0D2FD9EBF4808EAD228` |
| `.\build\tests\test_build_lpc.py` | `8912669B7E49BEACDE1433733D545EC7CC2D1B4A1D6898D8B5362589B3F33699` | `3003C85A0655F7D560563C6CE786B794B1E923E1C1AC00BBCB4AFA5D81C299F5` |

差异的主要内容与工作者报告一致：

- `_file_lock()` 先建立一个 `time.monotonic()` deadline，并将同一 deadline 传入 `_thread_lock()`；
- POSIX 分支从阻塞 `fcntl.flock(LOCK_EX)` 改为 `fcntl.flock(LOCK_EX | LOCK_NB)` 循环；
- `EACCES/EAGAIN/EWOULDBLOCK/EDEADLK/EINTR/EPERM` 或 `PermissionError` 会调用 `wait_for_lock()`；
- 只有成功拿到锁后才设置 `locked=True`，退出时才调用 `LOCK_UN`；
- 新增两个 fake-`fcntl` 测试。

## Findings

### [P1/HIGH] 将 `EDEADLK` 和 `EPERM` 当作可重试竞争，可能把终端错误伪装成 30 秒超时

**位置**：`.\build\build_lpc.py:781-790`。

```python
if isinstance(exc, PermissionError) or exc.errno in {
    errno.EACCES,
    errno.EAGAIN,
    getattr(errno, "EWOULDBLOCK", errno.EAGAIN),
    errno.EDEADLK,
    errno.EINTR,
    errno.EPERM,
}:
    wait_for_lock()
    continue
```

`EAGAIN/EWOULDBLOCK` 是 `LOCK_NB` 下的典型竞争结果；`EINTR` 可以短暂重试。`EDEADLK` 表示检测到死锁，`EPERM` 表示操作不被允许，二者并不由本实现证明为“另一进程会在短时间内释放”的竞争。将它们放进重试集合的结果是：调用者最多睡眠整个 deadline，最后收到 `DeploymentFailure(... wait timeout)`，而不是立即看到 deadlock/permission/unsupported 错误。这个行为不是推断：在当前 Windows 主机上用 fake `fcntl` 注入 `EPERM`，可复现如下：

```text
command=py -3 - <EPERM probe; patch os.name='posix', fcntl.flock raises OSError(errno.EPERM), timeout=0.03>
literal_output=EPERM_PROBE=result=DeploymentFailure:lock-failed <temp>\\.dst.build_lpc.lock: wait timeout calls=2 elapsed_seconds=0.032 exit_status=0
exit_status=0
```

同一实现对非重试的 `ENOLCK` 会立即传播，说明错误分类差异来自新增集合而非外层统一处理：

```text
command=py -3 - <ENOLCK probe; same fixture, fcntl.flock raises OSError(errno.ENOLCK)>
literal_output=ENOLCK_PROBE=result=DeploymentFailure:lock-failed <temp>\\.dst.build_lpc.lock: [Errno 39] no locks available calls=1 elapsed_seconds=0.016 exit_status=0
exit_status=0
```

**影响**：真实 POSIX/网络文件系统若以 `EDEADLK` 或 `EPERM` 表示不可恢复的锁操作失败，部署会额外等待并输出错误的 timeout；若 `EDEADLK` 来自同一进程/同一资源的锁顺序问题，还会隐藏死锁根因。建议只重试目标平台明确规定的 transient contention errno（通常 `EAGAIN/EWOULDBLOCK`，必要时 `EINTR`），把 `EDEADLK/EPERM` 作为终端错误，或为每个平台提供证据充分的错误映射和专门的 `lock-deadlock` / `lock-permission` 结果码。

**状态**：未修复；本报告只读。该 finding 是当前实现的高风险可靠性问题，但尚无本机真实 POSIX `flock` 返回 `EDEADLK/EPERM` 的运行证据，平台语义仍需 CI/隔离机确认。

### [P2/MEDIUM] POSIX 路径没有真实 `fcntl`/跨进程集成覆盖，新增测试是 fake 模块和 `os.name` patch

**位置**：`.\build\tests\test_build_lpc.py:330-394`。

两个新增测试：

- `patch.object(build_lpc.os, "name", "posix")`；
- `patch.dict(sys.modules, {"fcntl": FakeFcntl})`；
- Fake `flock` 只按预设次数抛出 `BlockingIOError(errno.EAGAIN)` 或成功。

它们确实验证了：新增代码使用 `LOCK_EX | LOCK_NB`、deadline 到期会退出、成功后会调用 `LOCK_UN`。但它们没有验证真实 POSIX 文件描述符、两个独立进程、真实 `flock` 锁持有/释放、挂载文件系统、信号中断和平台 errno。当前运行环境实际是：

```text
command=py -3 - <runtime probe>
literal_output=RUNTIME_OS_NAME=nt platform=win32
FCNTL_AVAILABLE=False:ModuleNotFoundError
exit_status=0
```

WSL inventory 只有已停止的 `docker-desktop`，没有可运行 Linux distribution；本机不能把 fake 测试升级成 POSIX 运行证明。现有 `test_deployment_lock_serializes_processes` 覆盖的是当前 Windows `msvcrt` 分支，不是 POSIX 分支。

**建议**：在 Linux/WSL CI 使用两个真实子进程抢同一个 lock file，分别验证 `EAGAIN` deadline、释放后成功、异常退出后锁自动释放和 `LOCK_UN`/fd 关闭；保留 fake 测试作为快速单元测试，但把它们的证据等级标为 F（模拟），不标 I/R。

### [P2/MEDIUM] `--check` 仍绕过部署锁，可能观察并发提交中的混合状态

**位置**：`.\build\build_lpc.py:1130-1152`。

`deploy(check=True)` 在 `_validate_roots()` 后直接检查 journal、读取 `_sources()` 并进入 `_check()`；只有非-check路径在 `1157` 才进入 `_deployment_lock()`。因此一个进程执行 `--check` 时，另一个进程可同时处于 stage/commit/replace，check 可能读取一部分旧文件和一部分新文件，或先看不到/后看到 journal。工作者报告已把该风险列为未解决设计项；本审查确认代码路径仍如此。

**状态**：这是当前已知的构建一致性缺口，不是本次 POSIX non-blocking patch 解决的内容。若产品契约要求 `--check` 是可用于发布门禁的稳定快照，应在锁内读取或定义内容快照/manifest；在此之前不能将 `summary same=3` 解读为原子一致性证明。

### [P3/LOW] deadline 检查与最后一次非阻塞尝试之间存在微小边界超时

**位置**：`.\build\build_lpc.py:691-695`、`:776-790`。

`wait_for_lock()` 在睡眠前检查 `remaining`，睡醒后循环直接调用 `flock()`，没有在调用前再次判断 deadline。如果睡眠返回时已越过 deadline，而锁恰好在该瞬间可用，调用仍可能成功并进入临界区，导致实际等待略超过配置预算。通常只多出一次 `LOCK_NB` 系统调用的耗时，不是数据损坏问题；但若“deadline”是严格运维 SLO，应在每轮尝试前重新检查 `time.monotonic() >= deadline`。

## 已确认的正向行为

以下行为由当前源读查和本机探针确认：

1. 成功 POSIX 模拟路径的调用顺序是先 `LOCK_EX | LOCK_NB`，后 `LOCK_UN`：

   ```text
   command=py -3 - <fake fcntl succeeds once>
   literal_output=POSIX_SUCCESS_PROBE=calls=[3, 8] unlock_after_success=True exit_status=0
   exit_status=0
   ```

2. 超时路径不会调用 `LOCK_UN`（因为 `locked` 仅在成功后设置）：

   ```text
   command=py -3 - <fake fcntl always EAGAIN; timeout=0.02>
   literal_output=POSIX_TIMEOUT_PROBE=unlock_present=False attempts=4 exit_status=0
   exit_status=0
   ```

3. `_thread_lock()` 与 OS lock 共享一个 deadline；当前 diff 的 deadline 传递位置是 `:686-689`，没有发现本轮“RLock 等待 + OS 等待各 30 秒”的累计预算回归。

4. 当前正式文件 hash 与 `build_posix_timeout_fix_20261120/VERIFICATION.txt` 的修改后 hash 一致；当前完整测试、targeted 测试和 `py_compile` 均通过。

## 验证记录

### 完整测试与 POSIX targeted

```text
command=py -3 -B -m unittest discover -s .\build\tests -p 'test*.py'
literal_output=Ran 26 tests in 2.752s; OK (skipped=1)
exit_status=0
```

```text
command=py -3 -B -m unittest .\build\tests\test_build_lpc.py -k posix
literal_output=Ran 2 tests in 0.239s; OK
exit_status=0
```

事务报告中独立 baseline 测试为：`Ran 24 tests in 1.617s; OK (skipped=1); exit_status=0`；当前工作树实际重新运行结果为 26 tests。

### 编译与 overlay

```text
command=py -3 -B -m py_compile .\build\build_lpc.py .\build\tests\test_build_lpc.py
literal_output=PY_COMPILE_EXIT=0
exit_status=0
```

```text
command=py -3 -B .\build\build_lpc.py --check
literal_output=same adm\\daemons\\aigatewayd.c; same adm\\daemons\\aistated.c; same include\\aigateway.h; summary same=3
exit_status=0
```

### Static analysis

可用的 `pylint` 对两个 Python 文件运行，退出码 `30`；输出包含大量项目既有风格/类型诊断（例如模块行数、旧式长行、Path/PurePath 推断、`fcntl` import-error、测试 protected-access），没有将本结果当作本次 POSIX patch 的独立通过证据。`ruff`、`mypy`、`black`、`bandit` 未在当前 PATH 发现。`git diff -- '*.py'` 也无法执行，因为 `.` 不是 Git 仓库；复审使用了事务 baseline/diff 与当前文件 hash。

## 结论

**Verdict: BLOCK / P1 remains.** POSIX non-blocking conversion fixes the original unbounded `flock(LOCK_EX)` wait in the intended contention case and the local test suite is green, but the retry classification still conflates deadlock/permission with transient contention, and the POSIX path has no real `fcntl` integration evidence on this Windows host. `--check` mixed-read risk remains explicitly unresolved. Do not treat this work package as proof of reliable cross-platform deployment, FluffOS startup, or TANGMEN overall rewrite completion.

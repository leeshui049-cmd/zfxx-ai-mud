# Build recovery Python 独立复审（2026-11-20）

## 范围与现场事实

- 复审范围：`.\build\build_lpc.py` 与 `.\build\tests\test_build_lpc.py` 的当前工作树内容；未修改这两个文件，也未修改其他代理产物。
- 当前 SHA-256：
  - `build/build_lpc.py`: `083A8526B64B3102E1E4F3B6B9250BC0C5B1B30C96A0A0D2FD9EBF4808EAD228`
  - `build/tests/test_build_lpc.py`: `3003C85A0655F7D560563C6CE786B794B1E923E1C1AC00BBCB4AFA5D81C299F5`
- 本轮改动相关路径：`_LOCK_WAIT_TIMEOUT_SECONDS=30.0`（`build_lpc.py:48`）、`_thread_lock()`（657-665）、`_file_lock()` deadline/wait loop（668-786），以及两个超时测试（`test_build_lpc.py:268-327`）。
- 目标背景：构建脚本把 UTF-8 overlay 转为 GB18030 并部署到 TANGMEN；锁、journal、备份和编码恢复均需要可证明地失败收敛。绿灯测试不证明正式部署、FluffOS 或全游戏重写完成。

## Findings

### [HIGH] POSIX `fcntl.flock(LOCK_EX)` 绕过 deadline，可无限阻塞

**位置**：`.\build\build_lpc.py:684-690, 748-770`

`deadline` 和 `wait_for_lock()` 只包住 Windows 的 `msvcrt.locking(..., LK_NBLCK, 1)` 重试（748-766）。非 Windows 分支直接调用阻塞式：

```text
fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
```

该调用没有 `LOCK_NB`，也没有基于同一 `deadline` 的剩余时间检查。因此在 Linux/macOS/WSL/CI 或任何启用 POSIX 分支的部署环境中，另一个进程持有锁时会无限等待，30 秒保障不成立。`_thread_lock()` 的 30 秒只限制同一 Python 进程的 RLock；它不能限制上述 OS 锁等待。

**独立复现（不改源文件）**：临时导入当前 `build_lpc.py`，将模块 `os.name` 设为 `posix`，注入只阻塞 `fcntl.flock(LOCK_EX)` 的测试 double，并把常数缩短到 0.05 秒。命令输出：

```text
POSIX_LOCK_THREAD_ALIVE_AFTER_0_2S=True
POSIX_RESULT=['entered']
POSIX_FLOCK_CALLS=[1, 2]
```

线程在已超过 0.05 秒预算的 0.2 秒处仍存活；只有显式释放 fake flock 后才返回。该复现证明代码路径没有 deadline，而非测试误报。

**建议**：POSIX 分支改用 `fcntl.LOCK_NB`，在 `EACCES/EAGAIN/EDEADLK/EPERM` 等竞争错误上调用现有 `wait_for_lock()`，对其他错误立即失败；继续在 `finally` 中只对已获锁执行 `LOCK_UN`。新增一个 POSIX fake/真实锁竞争测试，并在 POSIX CI 中运行。若项目明确只支持 Windows，也应在入口处显式拒绝 POSIX，而不是保留一个无限等待的半实现分支。

### [MEDIUM] 30 秒预算在 RLock 与 OS 锁之间重置，最坏总等待可达约 60 秒

**位置**：`build_lpc.py:657-665` 与 `684-690`

`_thread_lock()` 先等待 `_LOCK_WAIT_TIMEOUT_SECONDS`；只有成功拿到 RLock 后，`_file_lock()` 才在 684 行重新计算 `deadline`。因此 `_LOCK_WAIT_TIMEOUT_SECONDS` 是两个独立阶段的预算，而不是一次调用的总预算。若本进程 RLock 竞争先持续接近 30 秒，随后外部进程又持有 OS 锁，调用还能再等待约 30 秒。

这不构成当前 Windows 测试的失败（两个阶段分别有界），但与“锁等待 30 秒上限”的直观运维契约不一致，并使超时监控和调用方重试难以估计。建议在进入 `_thread_lock` 前计算单一 deadline，并将剩余时间传给 RLock（或采用非阻塞轮询）和 OS 锁；若有意采用分阶段预算，应把契约和错误字段写明。

### [MEDIUM] `--check` 不持部署锁，可能读到提交中的混合状态（既有设计缺口）

**位置**：`build_lpc.py:1108-1131`（`check=True` 早返回）对比 1133-1137（deploy 才进入 `_deployment_lock`）。

`--check` 只先检查 journal 一次，然后遍历源/目标文件；并发 `deploy` 可在检查期间逐个 `os.replace`，使检查看到部分旧文件、部分新文件并报告瞬时 `diff`/`missing`。它不会无限等待，但结果不是一个原子快照。现有报告也将“并发 `--check` 一致性”列为未证明项；本复审保留为集成风险，而不是声称已修复。

**建议**：明确 `--check` 的一致性契约。若要求稳定结果，使用与 deploy 相容的共享/排他锁或读取 journal/版本标记后重试；若有意保持完全无锁只读，应输出 `check-snapshot-unknown` 类状态并在调用方重试，而不能把一次混合读取当成确定的 same/diff 证据。

## Tests and static checks

### 当前工作树回归

命令：

```text
py -3 -B -m unittest discover -s .\build\tests -v
```

字面关键输出：

```text
Ran 24 tests in 1.568s
OK (skipped=1)
```

退出状态：`0`。两个新测试 `test_deployment_lock_times_out_on_persistent_permission_denial` 与 `test_deployment_lock_times_out_on_same_process_contention` 均通过。

命令：

```text
py -3 -B -m py_compile .\build\build_lpc.py .\build\tests\test_build_lpc.py
```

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
```

退出状态：`0`。这是只读 overlay 检查，不是正式部署或 FluffOS 运行证明。

### 工具可用性

- `ruff`、`mypy`、`black`、`bandit` 在当前 PATH 不可用。
- `py -3 -m pylint ...` 退出状态 `1`，当前 Python 3.12 环境没有 `pylint` 模块；PATH 中另有旧 Anaconda `pylint 1.8.4`，未用其代替现代 Python 3.12 检查。
- 首先按要求运行的 `git diff -- '*.py'` 返回“不是 git 仓库”；`.` 没有 Git 根，故本复审以当前文件、事务 diff 和实际测试为准。

## Scope limits / UNKNOWN

- 未做真实 POSIX 文件系统锁竞争；上述 HIGH 由可控 fake `fcntl` 复现和源码路径共同证明。
- 未做断电、NTFS/卷故障、ACL/杀毒软件 share-mode 组合、长时间成功发布后的恢复包演练。
- 未启动 FluffOS，未验证 TANGMEN 全量 LPC 树、玩家客户端/MCP、存档/游戏运行兼容。
- 未把 overlay `--check` 的 `same=3` 当作部署成功或整体重写完成。

## 结论

**BLOCK（1 个 HIGH）**：当前 Windows 分支的两个新增 timeout 测试和 24/1 测试绿灯证明了 Windows `open`/RLock 竞争会收敛，但不能批准跨平台构建恢复实现：POSIX `fcntl.flock(LOCK_EX)` 仍可无限阻塞。修复 POSIX deadline 或明确禁止该平台后再复审；另有总预算和无锁 `--check` 的中等级成风险。该复审不对 TANGMEN 整体重写完成作结论。

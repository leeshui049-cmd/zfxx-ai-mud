# 构建部署锁与崩溃恢复工作面

## 1. 结论边界

本工作面只修改 `.\build\build_lpc.py` 与 `.\build\tests\test_build_lpc.py`，目标是修复审查报告 `.\docs\parallel_agents\14_build_encoding_recovery_review.md` 实证的 BLD-01 Windows 跨进程锁竞争和 BLD-02 进程崩溃后无持久回滚点。它不是 TANGMEN 世界、战斗、内容、经济、AI/MCP、客户端、账号存档或全项目重写完成证明。

本轮没有正式 deploy，没有写入 `.\TANGMEN`、旧源、data、存档、配置或服务，也没有启动/重启 FluffOS。所有写入行为测试均使用 Python `TemporaryDirectory` 隔离根目录；`py build/build_lpc.py --check` 只读。

## 2. 基线证据

审查报告结论已复核：

- 原 `msvcrt.locking()` 前对共享锁文件 `write/flush`，第二 Windows 进程在进入锁调用前收到 `PermissionError`，已有测试只覆盖同进程线程。
- 原 `_TargetState.data` 仅在进程内存中保存，多文件 `os.replace()` 后强杀没有 journal、持久旧字节备份或新进程恢复点。
- 原 `Path.read_text(encoding="utf-8")` 使用 universal-newline，CRLF/CR 会归一；UTF-8 BOM 会作为 U+FEFF 转换，缺少明确字节保真策略。
- overlay 只有 3 个 `.c/.h` 成员；旧 `TANGMEN` 的额外文件是历史内容，不应由 overlay deploy 擅自删除。

本轮原始哈希：

| 文件 | SHA-256 |
|---|---|
| `build/build_lpc.py` | `6c15980be77a93f0a469937e0bb40b366f0e4e73b0a4f7eab807b8ee510d54f8` |
| `build/tests/test_build_lpc.py` | `dfc5c8aa5cc4e330237c76904ac18f296e4db40715a0d6ff30a3bdbb48fa946a` |

修改后哈希：

| 文件 | SHA-256 |
|---|---|
| `build/build_lpc.py` | `f6119b0a45d1eeef63ed01f2a206fe76d1d517eb207fcd3a75a0534737cb935f` |
| `build/tests/test_build_lpc.py` | `385e382735ab1247109fae401557a3a8549f9917ba1159d4bbc603fa40583471` |

## 3. 修改分支与字段

- `build_deploy_recovery / cross_process_lock`
- `build_deploy_recovery / durable_journal_and_backup`
- `build_deploy_recovery / transaction_state_and_commit_progress`
- `build_deploy_recovery / restart_restore_and_completed_cleanup`
- `build_deploy_recovery / reparse_containment_and_fail_closed_recovery`
- `build_deploy_recovery / byte_preserving_bom_crlf_cr_overlay`
- `build_deploy_recovery / explicit_non_destructive_overlay_allowlist`

### 3.1 跨进程锁

锁文件先通过 `O_CREAT|O_EXCL` 写入并 `fsync` 一个字节，再由 owner 在字节零上尝试 Windows `LK_NBLCK`。竞争者不再对已持有句柄写入；`LK_NBLCK` 的权限/争用错误以 50 ms 轮询等待，直到 owner 解锁。POSIX 保留 `flock(LOCK_EX)` 路径。同进程线程仍由 canonical lock path 的 `RLock` 串行化。

### 3.2 Durable journal / backup

部署在第一次目标 `os.replace` 前建立同级私有事务目录和原字节备份，并原子写入、flush、fsync journal。journal 字段包括：

- `version`、`state`（`prepared`、`committing`、`restoring`、`recovery-failed`、`complete`、`restored`）；
- destination `root`、`transaction_dir`、`stage_dir`；
- 每个目标的 `relative`、精确绝对 `target`、`old_exists`；
- 旧内容 `old_sha256`、旧权限 mode、精确 backup 相对路径；
- `new_sha256` 及逐文件 `status`（`pending` / `committed` / `restored`）。

每个提交完成后 journal 都更新 commit progress。进程在 replace 后、progress 写入前退出时，下一次 deploy 仍能从 `pending` 状态依据 old/new hash 判断并恢复。完成事务先持久化 `complete`，再清 stage、backup 目录和 journal；清理中断时保留 journal，下一次可以验证新 hash 后重试清理。

### 3.3 Restart recovery 与路径防护

下次 deploy 在同一锁内先检查未决 journal，再做 source enumeration/staging。恢复前拒绝：journal JSON 损坏、版本/state 无效、destination root 不一致、`..`/绝对路径、事务目录或 stage 越界、reparse/symlink/junction、缺失/哈希不符的 backup、目标内容既非记录的 old bytes 也非预期 new bytes。恢复只对可证明属于本事务的 new bytes 操作；外部改写目标保持原状并返回 `recovery-failed`，不覆盖任意文件。

正常目标失败会在当前进程走同一 durable recovery；强杀/掉电则由新进程走同一 recovery。正式部署前仍需真实生产停写和恢复演练，离线 harness 不等价于电源/NTFS/FluffOS 运行时证明。

### 3.4 BOM / 行尾

`_read_payload()` 改为 `read_bytes().decode("utf-8")` 后编码 GB18030，不再经 `Path.read_text()` 的 universal-newline。CRLF、CR、LF 保持；UTF-8 BOM 解码为 U+FEFF 并以其 GB18030 表示保留。现有 3 个 overlay 无 BOM 且为 LF，故真实 `--check` 仍为 `same=3`。

### 3.5 stale/extra 决策

没有把目标树当作 overlay 镜像，也没有自动删除 `TANGMEN` 中不在 `build/lpc` 的旧文件。当前 source enumeration 本身是明确的 `.c/.h` overlay allowlist；完整 stale/extra 检查需要由后续审阅确认的 manifest/managed-path 清单定义范围，再单独增加报告/删除语义。本轮选择 fail-closed/non-destructive，不静默清理旧内容。

## 4. 修改后的验证

完整证据（原始/修改测试、literal output、命令输入、退出状态、锁/崩溃 probe、BOM/行尾 probe、回滚结果）保存在：

`.\tmp\build_lock_crash_recovery_20261120\VERIFICATION.txt`

### 4.1 Build tests

```text
Command: py -m unittest discover -s build/tests -p 'test_*.py' -v
Result: Ran 22 tests in 1.346s; OK (skipped=1); exit 0
```

新增覆盖：

- 独立子进程持锁时第二进程等待，不返回 `PermissionError`；实际 probe `LOCK_WAIT_SECONDS=0.562`、owner exit 0。
- 子进程在第一文件 replace 后 `os._exit(77)`；新进程发现 journal，先把部分新文件恢复成旧 bytes，再清理 journal/backup/stage。
- 目标级 replace failure 由 durable backup 恢复既有和缺失目标；失败/partial commit 不留 stage、txn 或 journal。
- journal corruption、transaction path escape 在任何目标写入前 fail closed。
- UTF-8 BOM、CRLF、CR 的 target bytes 与 `raw.decode("utf-8").encode("gb18030")` 完全一致。
- 正常 deploy 完成后临时 stage、txn、journal 均清理。

### 4.2 真实 overlay 只读检查

```text
Command: py build/build_lpc.py --check
same           adm\daemons\aigatewayd.c
same           adm\daemons\aistated.c
same           include\aigateway.h
summary same=3
EXIT_CODE=0
```

该命令没有启动服务，也没有写目标。

### 4.3 Syntax / AI regression

```text
py -m py_compile build\build_lpc.py build\tests\test_build_lpc.py  -> 0
py -m unittest discover -s ai/tests -p 'test_*.py'                 -> 124 tests OK, 0
```

## 5. 事务材料与回滚

以下材料均已创建并重新打开/读回：

- `MODIFIED_FILE`：`.\tmp\build_lock_crash_recovery_20261120\MODIFIED_FILE`（同内容副本：`MODIFIED_FILE.py`）
- `DIFF_FILE`：`.\tmp\build_lock_crash_recovery_20261120\DIFF_FILE`（同内容副本：`DIFF_FILE.diff`）
- `VERIFICATION.txt`：`.\tmp\build_lock_crash_recovery_20261120\VERIFICATION.txt`
- 可执行 `ROLLBACK.sh`：`.\tmp\build_lock_crash_recovery_20261120\ROLLBACK.sh`（Git Bash mode 755）

附加：`MODIFIED_TEST_FILE.py` 与 `DIFF_TEST_FILE.diff` 保存测试增量。`ROLLBACK.sh` 在 `rollback_test` 独立复制目录执行，结果为：

```text
RESTORED build/build_lpc.py and build/tests/test_build_lpc.py from transaction originals
ROLLBACK_SCRIPT_EXIT=0
BUILD_MATCH True 6c15980be77a93f0a469937e0bb40b366f0e4e73b0a4f7eab807b8ee510d54f8
TEST_MATCH True dfc5c8aa5cc4e330237c76904ac18f296e4db40715a0d6ff30a3bdbb48fa946a
ROLLBACK_HASH_CHECK_EXIT=0
```

独立副本恢复状态正确；live `build/build_lpc.py` 与 `build/tests/test_build_lpc.py` 保持修改后分支。

## 6. 未覆盖范围

- 没有运行 `tangmen.exe`/FluffOS driver、编译 LPC、客户端协议、AI/MCP 服务、账号/存档、经济、战斗或正式 deploy。
- 本机拒绝创建目录 symlink，因此真实目录 symlink 用例为受控 skip；reparse guard、journal path attack 和 regular-file containment 测试已执行。
- journal 机制解决脚本事务的跨进程等待和进程重启恢复；不宣称全机断电、磁盘损坏、NTFS 元数据写序、生产停写窗口或服务端运行时兼容已验证。
- 不宣称 TANGMEN 全项目统一重写完成。


# 24 — Build/deploy recovery independent review (2026-11-20)

## Scope and evidence boundary

- Reviewed current `.\build\build_lpc.py` and `.\build\tests\test_build_lpc.py` after the recovery/journal/lock changes.
- Only `build/` implementation/tests were changed. No formal deployment was run and no `TANGMEN` source, save, account, or live service was touched.
- The current workspace has no TANGMEN/FluffOS process or 3300/3310/23300/23310 listener. This review therefore separates fixture evidence from runtime evidence.
- The prior 3-file overlay result remains a narrow check, not proof of full LPC migration or game compatibility.

## Finding fixed in this review

### HIGH (fixed): lock wait could hang forever on permanent access denial

**Before:** `build_lpc.py` `_file_lock()` retried `PermissionError` from `open(lock_path, "r+b")` every 50 ms with no deadline. The same-process `threading.RLock` acquisition also used an unbounded `with local:`. A persistent ACL/share-mode denial or a hung deployment in another thread could therefore leave the CLI waiting indefinitely instead of returning a recoverable failure.

**Reproduction:** in an isolated temporary destination, pre-create the one-byte lock file and patch `open(lock_path, "r+b")` to always raise `PermissionError("simulated ACL denial")`. Before the patch, a worker thread remained alive after 350 ms and produced no result. This is a deterministic fixture of the control-flow failure; it does not claim a particular production ACL state.

**Change:**

- `build/build_lpc.py:48` adds `_LOCK_WAIT_TIMEOUT_SECONDS = 30.0`.
- `build/build_lpc.py:657-666` adds `_thread_lock()`, which bounds in-process `RLock` acquisition and raises `DeploymentFailure("lock-failed ... wait timeout")` on expiry.
- `build/build_lpc.py:683-769` bounds the cross-process initialization/open and Windows `msvcrt.locking` retry loops with a monotonic deadline. The default remains long enough for normal contention; tests shorten it to 0.12 s.
- The failure remains fail-closed: no target write occurs when lock ownership cannot be established.

## Regression tests added

- `build/tests/test_build_lpc.py:268-295` — persistent `PermissionError` timeout.
- `build/tests/test_build_lpc.py:297-327` — same-process contention timeout.

Both tests assert the worker exits, returns `DeploymentFailure`, and includes `wait timeout`.

## Verification

The complete transaction record is:

`.\tmp\build_recovery_review_20261120\VERIFICATION.txt`

Artifacts:

- `.\tmp\build_recovery_review_20261120\MODIFIED_FILE`
- `.\tmp\build_recovery_review_20261120\MODIFIED_TEST_FILE`
- `.\tmp\build_recovery_review_20261120\DIFF_FILE.diff`
- `.\tmp\build_recovery_review_20261120\ROLLBACK.sh` (mode 755 under Git Bash)
- `.\tmp\build_recovery_review_20261120\VERIFICATION.txt`

### Baseline and modified tests

| Run | Command/result | Exit |
|---|---|---:|
| Baseline isolated copies | `py -3 -B -m unittest discover -s ...baseline_run...\build\tests -v` → `Ran 22 tests in 1.331s; OK (skipped=1)` | 0 |
| Modified isolated copies | `py -3 -B -m unittest discover -s ...modified_run...\build\tests -v` → `Ran 24 tests in 1.699s; OK (skipped=1)` | 0 |
| Formal overlay check (read-only) | `py -3 -B .\build\build_lpc.py --check` → `same adm\daemons\aigatewayd.c`, `same adm\daemons\aistated.c`, `same include\aigateway.h`, `summary same=3` | 0 |
| Python syntax | `py -3 -B -m py_compile build_lpc.py test_build_lpc.py` | 0 |

The modified files preserve UTF-8 LF (no BOM, no CRLF). Current SHA-256 values and the literal command/output/status records are in `VERIFICATION.txt`.

### Rollback

`ROLLBACK.sh` was executed against an additional `rollback_test_*` copy containing the modified files. It returned:

```text
ROLLBACK_RESTORED target=/e/MUD/tmp/build_recovery_review_20261120/rollback_test_20261120073317950
ROLLBACK_EXIT=0
ROLLBACK_BUILD_MATCH=True
ROLLBACK_TEST_MATCH=True
FORMAL_STILL_MODIFIED=True
```

The rollback restored both isolated files to their baseline hashes; formal modified files remained modified.

## Current build/recovery review status

### Verified locally

- Strict UTF-8-to-GB18030 byte conversion preserves the tested BOM/CRLF/CR shapes.
- Case-collision, source/target reparse guards, invalid UTF-8 rejection, read-only preflight, staged writes, durable journal creation, per-target commit status, partial-replace crash recovery, and journal path validation have dedicated fixtures in the current suite.
- Windows child-process and same-process lock serialization pass; lock waits now have a bounded failure path.
- The current default overlay `--check` reports all 3 overlay files `same`.

### Remaining gaps / UNKNOWN

- No machine-power-loss, NTFS volume failure, antivirus/share-mode matrix, or cross-volume replacement test was performed. Directory fsync is explicitly best-effort on Windows.
- The successful deployment path deletes its transaction backups and journal; there is no retained release snapshot/commit manifest or standalone post-release rollback bundle.
- `--check` remains read-only and does not acquire the deployment lock, so consistency against a concurrently committing deployment is not proven.
- The script only enumerates overlay `.c`/`.h`; it does not provide a full old-tree/content/runtime-data manifest. Non-overlay LPC files, configs, save data, FluffOS compile/start, client/MCP behavior, and gameplay compatibility remain UNKNOWN.
- This review does not claim the TANGMEN unified rewrite or formal deployment is complete.

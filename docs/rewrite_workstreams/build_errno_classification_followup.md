# Build POSIX lock errno classification follow-up

- Date: 2026-11-20 (Asia/Shanghai)
- changed_branch: `build_lock_posix_errno_classification`
- changed_field: `cross_process_lock.posix_terminal_errno_and_deadline_boundary`
- Scope: `.\build\build_lpc.py` and `.\build\tests\test_build_lpc.py` only.
- This is a narrow build-lock correction. It does not prove FluffOS, LPC, TANGMEN gameplay, save migration, client/MCP, production deployment, or the unified rewrite.

## Baseline and observed finding

Before this follow-up, the POSIX path used `LOCK_EX | LOCK_NB`, but retried `EACCES`, `EDEADLK`, and `EPERM` together with transient contention. A fake `fcntl` probe in `docs/parallel_agents/34_build_posix_deadline_python_review.md` reproduced `EPERM` being held until the wait deadline and reported as `wait timeout`, obscuring permission/deadlock causes. The POSIX branch also attempted a final `flock()` after a sleep without a fresh deadline check.

Baseline hashes captured before this follow-up:

```text
build/build_lpc.py = 75CD33B1042714FB69229C4A86B279A790C918B1ACBCB17F89F89BA275DC4C1B
build/tests/test_build_lpc.py = 8912669B7E49BEACDE1433733D545EC7CC2D1B4A1D6898D8B5362589B3F33699
```

## Change

`build/build_lpc.py:775-801` now:

1. Checks `time.monotonic() >= deadline` immediately before each POSIX `flock()` attempt, so a wake-up after the budget cannot acquire late.
2. Retries only `EAGAIN`, `EWOULDBLOCK`, and `EINTR` in the POSIX branch.
3. Immediately propagates `EACCES`, `EPERM`, `EDEADLK`, and all other errors. `_deployment_lock()` wraps the resulting `OSError` as a `DeploymentFailure` while preserving the errno text.
4. Leaves the Windows `msvcrt` contention handling unchanged; Windows `PermissionError` remains treated as a bounded share/ACL contention path there.

`build/tests/test_build_lpc.py:396-477` adds deterministic fake-fcntl tests for:

- EACCES/EPERM/EDEADLK: one nonblocking attempt, no retry sleep, no misleading timeout;
- a monotonic deadline already elapsed before the first POSIX syscall: no `flock()` call and a timeout;
- existing EAGAIN timeout and release-success behavior remain covered.

## Verification

### Baseline isolated copy

```text
command=py -3 -B -m unittest discover -s .\tmp\build_errno_classification_fix_20261120\baseline_run\build\tests -p 'test*.py'
input=baseline_run copied from the recorded baseline build_lpc.py/test_build_lpc.py and current build overlay
literal_output=Ran 26 tests in 1.830s; OK (skipped=1)
exit_status=0
```

### Modified isolated copy

```text
command=py -3 -B -m unittest discover -s .\tmp\build_errno_classification_fix_20261120\modified_run\build\tests -p 'test*.py'
input=modified_run copied from the current formal build tree
literal_output=Ran 28 tests in 1.819s; OK (skipped=1)
exit_status=0
```

### Targeted POSIX and terminal-error tests

```text
command=py -3 -B -m unittest discover -s .\build\tests -p 'test_build_lpc.py' -k posix
literal_output=Ran 4 tests in 0.249s; OK
exit_status=0
```

```text
command=py -3 -B -m unittest discover -s .\build\tests -p 'test_build_lpc.py' -k terminal_lock
literal_output=Ran 1 test in 0.012s; OK
exit_status=0
```

### Syntax and overlay checks

```text
command=py -3 -B -m py_compile .\build\build_lpc.py .\build\tests\test_build_lpc.py
literal_output=(no output)
exit_status=0
```

```text
command=py -3 -B .\build\build_lpc.py --check
literal_output=same adm\daemons\aigatewayd.c; same adm\daemons\aistated.c; same include\aigateway.h; summary same=3
exit_status=0
```

The exact captured outputs are retained in:

- `.\tmp\build_errno_classification_fix_20261120\baseline_tests_output.txt`
- `.\tmp\build_errno_classification_fix_20261120\modified_tests_output.txt`
- `.\tmp\build_errno_classification_fix_20261120\posix_targeted_output.txt`
- `.\tmp\build_errno_classification_fix_20261120\terminal_targeted_output.txt`
- `.\tmp\build_errno_classification_fix_20261120\py_compile_output.txt`
- `.\tmp\build_errno_classification_fix_20261120\overlay_check_output.txt`

## Encoding and transaction evidence

Both Python files are UTF-8, no BOM, LF-only (the pre-existing repository convention); no bytes outside the owned files were changed by this work package.

```text
current build_lpc.py SHA-256 = 04A64526AB6ADEF98A1CD69CC86E46D1A675B7464B9F70BCC0A7912EB0F3B9C7
current test_build_lpc.py SHA-256 = 231B4EEA59F33EA6B839CF9916CACCE372344DBC24622165CC706776B55585BD
```

Transaction artifacts:

- `.\tmp\build_errno_classification_fix_20261120\MODIFIED_FILE`
- `.\tmp\build_errno_classification_fix_20261120\MODIFIED_TEST_FILE`
- `.\tmp\build_errno_classification_fix_20261120\DIFF_FILE.diff`
- `.\tmp\build_errno_classification_fix_20261120\VERIFICATION.txt`
- `.\tmp\build_errno_classification_fix_20261120\ROLLBACK.sh` (mode 755)
- baseline copies under `...\baseline\`

Rollback was tested on a separate copy, leaving the formal files modified:

```text
command=C:\Program Files\Git\bin\bash.exe -lc '/e/MUD/tmp/build_errno_classification_fix_20261120/ROLLBACK.sh /e/MUD/tmp/build_errno_classification_fix_20261120/rollback_test2'
literal_output=ROLLBACK_RESTORED target=/e/MUD/tmp/build_errno_classification_fix_20261120/rollback_test2 baseline=/e/MUD/tmp/build_errno_classification_fix_20261120/baseline
ROLLBACK_TEST=PASS rollback_build_lpc_sha256=75CD33B1042714FB69229C4A86B279A790C918B1ACBCB17F89F89BA275DC4C1B rollback_test_sha256=8912669B7E49BEACDE1433733D545EC7CC2D1B4A1D6898D8B5362589B3F33699 formal_still_modified=True formal_sha256=04A64526AB6ADEF98A1CD69CC86E46D1A675B7464B9F70BCC0A7912EB0F3B9C7 exit_status=0
```

## Remaining risks / UNKNOWN

- The current Windows host has no real POSIX `fcntl`; fake-module tests do not prove Linux/WSL multi-process behavior, network filesystem errno, signal interruption, or crash release. A Linux/WSL CI run with two real processes remains required.
- `deploy(check=True)` still bypasses the deployment lock and can observe a mixed stage/commit snapshot; this follow-up intentionally did not change that separate contract.
- The transient errno mapping is conservative but must be checked on supported POSIX filesystems in CI.
- No production deployment or game service was started, and no real role/save/payment state was touched.

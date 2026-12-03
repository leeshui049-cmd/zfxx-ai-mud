# Goal loop completion proof follow-up

- Date: 2026-11-20 (Asia/Shanghai)
- changed_branch: `goal_loop_authority_correlation_fail_closed`
- changed_field: `GoalCoordinator._submit.completed_response.authority_proof_and_fresh_snapshot`
- Formal files: `.\ai\goal_loop.py`, `.\ai\tests\test_goal_loop.py`

## Change

A server reply `{status: completed, verified: true}` with no authority/correlation context previously advanced the operation ledger to `completed`. The coordinator now accepts adapter completion only when the structured authority proof carries a literal `verified: true`, trusted `source` (`server`, `lpc`, `gateway_authority`), an operation correlation matching the planned `operation_key`, the exact planned command, and `postcondition=completed` (or a structured `state/status=completed`). Bare verified flags, stale operation IDs, mismatched commands, and untrusted sources remain `unknown/completed_unverified`; their ledger entry stays `submitted`.

When completion instead relies on an action-specific verifier, the coordinator takes a fresh post-submit observation and passes it as the after-state; it no longer reuses the pre-action snapshot as both before and after. A post-submit event gap remains fail-closed. The existing delayed-action verifier path remains unchanged.

## Verification

- Baseline focused suite: `py -3 -B -m unittest discover -s .\tests -p 'test_goal_loop.py'` (cwd `.\tmp\goal_loop_completion_authority_fix_20261120\baseline\ai`) — 25 tests, OK, exit 0. Baseline regression test observed the uncorrelated `verified: true` transition.
- Modified focused suite: same command in `...\modified\ai` — 28 tests, OK, exit 0.
- Formal full AI suite: `py -3 -B -m unittest discover -s .\ai\tests -p 'test*.py'` — 139 tests, OK, exit 0.
- Formal compile: `py -3 -B -m py_compile .\ai\goal_loop.py .\ai\tests\test_goal_loop.py` — no output, exit 0.
- Separate-copy rollback: `ROLLBACK.sh` mode 755 restored both baseline hashes, then 25 baseline tests passed; formal files remained modified.
- No live FluffOS listener/client or production event stream was used; this is isolated coordinator evidence only.

Artifacts: `.\tmp\goal_loop_completion_authority_fix_20261120\MODIFIED_FILE`, `...\DIFF_FILE.diff`, `...\VERIFICATION.txt`, `...\ROLLBACK.sh`.
## 2026-11-20 main-agent integration update

- changed_branch: `goal_loop_completion_authority_fail_closed`
- changed_field: `GoalCoordinator._submit/_wait_pending.completed_response_authority_and_metadata_gate`
- integrated formal files: `.\ai\goal_loop.py`, `.\ai\tests\test_goal_loop.py`
- behavior: transport `accepted` is not completion; completed status requires literal `accepted=True`. Correlated authority proof checks source, operation/action/command and explicit completed postcondition. Action-specific verifier uses a fresh post-submit snapshot. A standalone metadata gate runs before immediate/delayed verifiers and before trusting a completed ledger entry; explicit errors, protocol errors, stale/quarantined/failed invariant, revision regression, malformed event data and state/result contradictions persist as `unknown` instead of being overridden. Exception detail is redacted.
- authority schema boundary: `action_result_contract.md` documents a minimal proof; `unified_authority_contract.md` describes richer revision/event/freshness/invariant/quarantine fields. This patch rejects contradictory values when those richer fields are present but does not make every richer field mandatory. Reconcile/version this schema before treating a future runtime authority producer as integrated. Current MCP wrapper does not provide live authority-proof evidence in this workstream.
- compatibility: top-level `status=complete/done` remains normalized; nested postcondition state/status accepts only literal `completed` and otherwise remains unverified (fail-closed).

### Verification (current source)

- Baseline focused: `py -3 -B -m unittest discover -s .\tests -p 'test_goal_loop.py'` (cwd `.\ai`, before integration): 28 tests, OK, exit 0.
- Baseline AI suite: `py -3 -B -m unittest discover -s .\tests -p 'test*.py'` (cwd `.\ai`, before integration): 139 tests, OK, exit 0.
- Modified focused: same focused command: 42 tests, OK, exit 0.
- Modified full AI suite: same full-suite command: 153 tests, OK, exit 0.
- Syntax: `py -3 -B -m py_compile .\goal_loop.py .\tests\test_goal_loop.py`: no output, exit 0.
- Package import: `py -3 -B -c "from ai.goal_loop import GoalCoordinator; print('imported:', GoalCoordinator.__name__)"` (cwd `.`): `imported: GoalCoordinator`, exit 0.
- Rollback test on a separate copy: `ROLLBACK.sh` restored exact baseline hashes; baseline focused suite then passed 28 tests, exit 0. Formal source remains changed.
- Review: Python reviewer and code reviewer found no remaining P0/P1. No FluffOS, real MCP session, player client, production save or live authority stream was used; this is F evidence only.

Artifacts: `.\tmp\goal_loop_completion_authority_fix_20261120\MODIFIED_FILE`, `...\DIFF_FILE.diff`, `...\VERIFICATION.txt`, `...\ROLLBACK.sh`.

The overall TANGMEN rewrite remains incomplete; movement/combat/death/objects/economy/save/reconnect/restart and human/AI end-to-end evidence remain open.

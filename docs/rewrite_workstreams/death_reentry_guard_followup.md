# Death transaction re-entry guard follow-up (2026-11-20)

## Change

- `TANGMEN/feature/damage.c`: `die()` now sets `death_tx/in_progress` before the transaction; nested/committed ghost deaths are suppressed before reward/corpse/event side effects. A caught transaction failure sets persistent `death_tx/failed`, clears the temporary in-progress lock before a caught `death/err` write, and remains quarantined until `reincarnate()`.
- `TANGMEN/cmds/imm/recover.c`: immortal/wizard permission checks precede quarantine reads; authorized self/target recovery calls `reincarnate()` only for ghost/quarantined characters. The new `death/recover` audit write is caught; the operator and interactive target are told when audit logging fails rather than being told it was recorded.
- `docs/rewrite_workstreams/save_field_matrix.csv`: added `character/death_tx/failed`, status `needs_isolated`; source line references match current code.

## Verification

- Synthetic baseline death fixture: duplicate rewards/corpses/death events and `death/err` logging failure leaving `in_progress=True` reproduced; exit 0.
- Synthetic modified fixture: second death suppressed, revive does not clear lockout, reincarnate permits a later death, and injected error-log failure leaves quarantine with `in_progress=False`; exit 0.
- Synthetic recovery baseline: self/other quarantine remains stuck; injected audit failure has no explicit result; exit 0.
- Synthetic modified recovery: self/other quarantine releases, normal live recovery and existing ghost recovery remain correct, operator notification is emitted on audit failure, and an interactive target is also notified; exit 0.
- `py -3 -B tools/verify_save_field_matrix.py --check`: PASS; 184 rows, 44 source files, 0 errors; static consistency only, runtime migration false.
- Exact inputs, command summaries, hashes and rollback evidence: `tmp/death_reentry_guard_fix_20261120/VERIFICATION.txt`.

## Verification boundary

No FluffOS death path or player save was executed; no real character was touched. Save/restore round-trip and runtime migration remain unverified. This patch does not complete the overall TANGMEN rewrite.

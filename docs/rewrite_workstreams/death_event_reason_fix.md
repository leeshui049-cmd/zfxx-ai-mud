# Death-event reason fix

## Status

- MODIFIED_BRANCH: death_event_reason_fix
- changed field: feature/damage.c::die() snapshots the existing die_reason into local death_reason before COMBAT_D->killer_reward() and passes that snapshot to the later AI gateway death event.
- scope: one source-file behavior change; no combatd.c, aigatewayd.c, build/overlay, save, role, archive, client, or formal-service changes.
- runtime status: byte/static/offline checks pass. Live FluffOS death dispatch and socket delivery remain UNKNOWN; no driver, shared lab, real role, or real archive was started or touched.

## Why this is the smallest compatible change

The observed gateway contract is:

~~~
void record_death(object ob, object killer, string reason)
"reason" : stringp(reason) ? reason : ""
~~~

damage.c::die() used to call killer_reward() and then read query_temp("die_reason"). The three player penalty/reward branches in combatd.c delete that temp field at lines 1810, 1873, and 1966. Therefore the player/kuilei death event could receive an empty reason even though the visible death/reward path had already had the original value.

The changed source now has:

~~~
string death_reason;
...
death_reason = query_temp("die_reason");

COMBAT_D->killer_reward(killer, me);
...
ai_gw->record_death(me, killer, death_reason);
~~~

The capture is at formal line 466, immediately before reward at line 468. The two gateway calls are at formal lines 504 and 524. Existing announcement, reward, update/destruct, dietimes, corpse, relation cleanup, movement/start_death, temp deletion, craze/protection, NPC reload/destruct, and event-call positions remain in their original order. No old save or protocol field is renamed or widened.

## Byte-preserving transaction

The original source was copied before patching:

| Artifact | Bytes | SHA-256 | Encoding / newlines |
|---|---:|---|---|
| BASELINE_FILE | 15102 | 394F245B63CD3DDA5B36235603C55F27E9838069B9900D2EF62848960887825B | GB18030 PASS, UTF-8 FAIL, CRLF/LF 645/645 |
| MODIFIED_FILE | 15146 | 08A0AC528620761B1BEBB6F053EDB23A3DD889C94734850F9E96F87EBADD7C8D | GB18030 PASS, UTF-8 FAIL, CRLF/LF 648/648 |
| formal feature/damage.c | 15146 | 08A0AC528620761B1BEBB6F053EDB23A3DD889C94734850F9E96F87EBADD7C8D | GB18030 PASS, UTF-8 FAIL, CRLF/LF 648/648 |

The formal file is byte-for-byte equal to MODIFIED_FILE. The complete unified diff is in DIFF_FILE.

## Verification artifacts

- Formal modified source: .\TANGMEN\feature\damage.c
- MODIFIED_FILE: .\tmp\death_event_reason_transaction_20261120\MODIFIED_FILE
- DIFF_FILE: .\tmp\death_event_reason_transaction_20261120\DIFF_FILE
- VERIFICATION.txt: .\tmp\death_event_reason_transaction_20261120\VERIFICATION.txt
- executable ROLLBACK.sh: .\tmp\death_event_reason_transaction_20261120\ROLLBACK.sh
- supporting baseline: .\tmp\death_event_reason_transaction_20261120\BASELINE_FILE
- rollback target: .\tmp\death_event_reason_transaction_20261120\ROLLBACK_TEST_COPY

VERIFICATION.txt contains the exact baseline/modified fixture commands and literal outputs, branch matrix, rollback command/output/exit status, encoding checks, formal read-back, and build check. Key results are reproduced below.

### Baseline and modified fixture results

~~~
BASELINE_FIXTURE player_reason_after_reward=''
BASELINE_FIXTURE STATUS PASS

MODIFIED_FIXTURE player_reason_after_reward='REASON_ORIGINAL'
MODIFIED_FIXTURE STATUS PASS
~~~

The matrix also passed for no reason, zero killer, out_room, player_escape, kuilei, and NPC. The matrix showed the baseline player/kuilei event reason as "", the modified value as "REASON_ORIGINAL", unchanged traces and killer identity, no event before the early returns, and unchanged NPC behavior.

### Rollback result

ROLLBACK.sh was run against ROLLBACK_TEST_COPY, not the formal file:

~~~
ROLLBACK_STATUS PASS
target=/e/MUD/tmp/death_event_reason_transaction_20261120/ROLLBACK_TEST_COPY
target_sha256=394F245B63CD3DDA5B36235603C55F27E9838069B9900D2EF62848960887825B
baseline_sha256=394F245B63CD3DDA5B36235603C55F27E9838069B9900D2EF62848960887825B
~~~

The rollback postcheck passed: ROLLBACK_TEST_COPY equals the baseline byte-for-byte, while MODIFIED_FILE and formal damage.c remain changed.

### Source/build checks

~~~
FORMAL_SOURCE bytes=15146 sha256=08A0AC528620761B1BEBB6F053EDB23A3DD889C94734850F9E96F87EBADD7C8D gb18030=PASS utf8=FAIL crlf=648 lf=648
FORMAL_SOURCE_READBACK STATUS PASS

Ran 22 tests in 1.318s
OK (skipped=1)
BUILD_EXIT=0
~~~

The build command was py -m unittest build.tests.test_build_lpc -q with output filtered only to its test summary. This is an encoding/deploy/source unit check, not a live combat acceptance test.

## Compatibility and remaining gaps

- Visible behavior: existing announce, reward, movement, corpse, cleanup, and temp deletion order is preserved.
- 存档: no persisted field or save/restore code changed; old archives are not rewritten.
- 协议/MCP: record_death signature and reason payload field are unchanged; only the value supplied to the existing field is repaired.
- No-reason/zero-killer: the existing gateway normalization still yields an empty reason when no string exists; the killer argument path is unchanged.
- Early-return branches: out_room and player_escape still return before reward/event; no new event is introduced there.
- NPC: NPC reload/destruct and AI call remain in the same order; no player-only temp deletion is added.
- UNKNOWN: live driver behavior, DEATH_ROOM->start_death, object lifecycle, reward hook exceptions/re-entry, AI queue binding/drop/restart, and actual runtime event delivery require a separately isolated FluffOS fixture. No runtime claim is made here.


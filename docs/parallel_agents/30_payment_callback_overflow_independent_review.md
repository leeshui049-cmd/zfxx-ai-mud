# Payment callback / overflow patch — independent code review

- Date: 2026-11-20 (Asia/Shanghai)
- Scope: read-only review of `.\TANGMEN\adm\daemons\payd.c`, the payment transaction fixtures and `.\docs\rewrite_workstreams\payment_atomicity_followup.md`.
- Review report: `.\docs\parallel_agents\30_payment_callback_overflow_independent_review.md`
- Current formal `payd.c` SHA-256: `FBF892CD9787B427419E05B0AEDA9C0E418D8E3FDD0BB3C425F234D7214D8087`
- Current formal `payd.c` size: 12,822 bytes; strict GB18030 decode passed; CRLF=539; bare LF=0.
- No source, fixture, transaction, account, role, provider, or server state was changed by this review.

## Verdict

**BLOCK / WARNING.** The parser and integer-overflow guard are locally present and their offline fixtures pass, but payment is not an exactly-once or durable credit system. One holiday branch calls two methods that have no definitions in the current `vipd.c`/`F_DBASE`/`F_SAVE` source (runtime dispatch remains UNKNOWN); the order marker is written before payrec and player/master persistence and its save result is ignored; raw `order_id` strings are compared without provider canonicalization. Do not treat this patch as payment/economy completion or as proof of the whole-game rewrite.

## Evidence and commands re-run

### Baseline/modified fixture

Command (baseline):

```text
py -3 -B .\tmp\payment_atomicity_20261120\payment_atomicity_test.py .\tmp\payment_atomicity_20261120\BASELINE_PAYD.c baseline
```

Literal output:

```text
baseline|parser|valid=accepted|bare_fragment=accepted|empty_trailing_fragment=accepted
baseline|amount|normal=10|bonus_overflow=985251636|near_int_limit=2147483639
baseline|duplicate|outcomes=committed,duplicate
baseline|retry_after_interrupt|outcomes=unknown_credit_interruption,duplicate|status=UNKNOWN
baseline|STATUS=PASS
```

Exit status: `0`.

Command (modified fixture copy):

```text
py -3 -B .\tmp\payment_atomicity_20261120\payment_atomicity_test.py .\tmp\payment_atomicity_20261120\MODIFIED_FILE modified
```

Literal output:

```text
modified|parser|valid=accepted|bare_fragment=rejected_malformed|empty_trailing_fragment=rejected_malformed
modified|amount|normal=10|bonus_overflow=rejected|near_int_limit=rejected
modified|duplicate|outcomes=committed,duplicate
modified|retry_after_interrupt|outcomes=unknown_credit_interruption,duplicate|status=UNKNOWN
modified|STATUS=PASS
```

Exit status: `0`.

The modified fixture is a Python model, not an LPC compile, FluffOS callback, provider connection, save failure, restart, or concurrency test. Its `retry_after_interrupt` result is deliberately `UNKNOWN`; the green status does not prove exactly-once.

### Source/encoding checks

Command:

```text
py -3 -B .\tmp\payment_atomicity_20261120\source_validation_check.py .\tmp\payment_atomicity_20261120\MODIFIED_FILE
```

Literal output:

```text
FILE=.\tmp\payment_atomicity_20261120\MODIFIED_FILE
GB18030_STRICT=True
UTF8_STRICT=False
BYTES=12822
CRLF_COUNT=539
BARE_LF_COUNT=0
STRICT_FRAGMENT_GUARD=True
BONUS_HELPER_PRESENT=True
BONUS_CALLS_PRESENT=True
DIRECT_UNCHECKED_BONUS_REMOVED=True
POST_BONUS_OVERFLOW_GATE=True
BONUS_BEFORE_ORDER=True
BONUS_BEFORE_PAYREC=True
STATIC_CHECK=PASS
```

Exit status: `0`. Fixture compilation also passed: `py -3 -B -m py_compile ...\payment_atomicity_test.py`, exit `0`.

### Method/signature scan

Command (current formal sources, strict GB18030 decode):

```text
VIP_METHOD_SCAN=set_defs:0 query_defs:0 set_calls:1 query_calls:1 signature_tokens:0 order_add_pos:10290 payrec_pos:10355 credit_pos:10800
```

Exit status: `0`.

An independent raw comparison also shows that encoded and unencoded order IDs remain distinct:

```text
ORDER_ID_CANONICALIZATION=raw_values_distinct:True,member_array_would_treat_duplicate_as:False,percent_decode_collision:True,source_decodes_percent=False
```

## Findings

### [P1/HIGH] Holiday payrec branch calls methods absent from the current VIP daemon source

**Files/lines:**

- `.\TANGMEN\adm\daemons\payd.c:452-458` calls `VIP_D->set_gift_payrec(...)` and `VIP_D->query_gift_payrec(...)` when the date selects a `payrec` holiday.
- `.\TANGMEN\adm\daemons\vipd.c:1-231` contains no definitions for either method; the scan found `set_defs:0 query_defs:0`.
- `.\TANGMEN\feature\dbase.c` and `F_SAVE` ancestors also contain no same-named methods in the current source tree.

**Failure scenario:** on a date matching `pay_fix` entries with `payrec` (for example the entries at `payd.c:56-70` and `:85-90`), a valid callback reaches line 454, marks the order, and then dispatches the missing VIP methods at lines 457-458. If the running program is rebuilt from the current source and FluffOS treats the call as an undefined-function error, credit execution aborts after the order marker and before the player/master saves. If a stale compiled object supplies those methods, behavior differs from the source and must be proved by an isolated compile/load test.

**Why this is not fixed by the current patch:** the patch only moves the holiday/payrec call after the overflow gate; it does not define, validate, or transactionally wrap the methods. `data\vipd.o` contains a persisted `gift_payrec` mapping, but that is save data, not evidence that the current source exports the methods.

**Required action:** resolve the source/compiled-object contract before payment release: add a versioned, durable payrec API or explicitly quarantine the holiday branch; verify the actual FluffOS dispatch, return status, and save behavior in an isolated server. Keep this finding as runtime `UNKNOWN` until then, but do not mark the branch verified.

### [P1/CRITICAL] Order marker is committed before all credit side effects, and persistence failures are ignored

**Files/lines:**

- `.\TANGMEN\adm\daemons\payd.c:452-458`: `VIP_D->query_vips("order")` check, then `VIP_D->add_order(order_id)`, then holiday payrec.
- `.\TANGMEN\adm\daemons\payd.c:460-528`: player/master restore, field updates, and separate `save()` calls happen after the order marker.
- `.\TANGMEN\adm\daemons\vipd.c:47-53`: `add_order()` appends to `vips["order"]`, calls `save()`, ignores its return value, and always returns `1`.

**Failure scenario:** `add_order()` succeeds in memory but its save fails, or a later payrec/restore/player/master save aborts. The callback has already made the order look consumed; a retry is then classified as duplicate while the account may have no yuanbao, all_pay, or master reward. The inverse (credit saved but order save lost across restart) can permit double credit. The fixture explicitly reports `unknown_credit_interruption,duplicate|status=UNKNOWN`, so this is not a green test result.

**Required action:** use a durable payment event/ledger with an explicit `RECEIVED -> VALIDATED -> PENDING_CREDIT -> COMMITTED` state, idempotency key bound to provider event/user/amount/currency, per-side-effect revisions, compensation/replay, and checked save outcomes. Do not claim exactly-once from the current string array.

### [P1/HIGH / contract UNKNOWN] Idempotency compares raw order strings without canonicalization or provider binding

**Files/lines:**

- `.\TANGMEN\adm\daemons\payd.c:347-374` stores query values verbatim and performs no percent decoding or canonicalization.
- `.\TANGMEN\adm\daemons\payd.c:452-454` checks only `member_array(datas["order_id"], VIP_D->query_vips("order"))`.
- No provider event, user, amount, currency, `trade_id`, or signature is bound into the deduplication record.

**Concrete difference:** `provider-42%2F2026` and `provider-42/2026` compare unequal in the current raw-string check even though a URL-decoding provider may define them as the same order. The independent command above reproduced this distinction. Conversely, the same raw order can be reused with conflicting user/amount/trade fields and is still treated solely as a duplicate string; no conflict/quarantine state exists.

**Impact/contract boundary:** if the provider can emit percent-encoded variants or a retry with changed signed fields, the system can double-credit or silently classify a conflict as duplicate. The provider's canonicalization/signature contract is not present in this repository, so the exact live exploitability remains UNKNOWN; release must not assume raw string equality is sufficient.

### [P2/MEDIUM / contract UNKNOWN] No callback signature/authentication or field-format contract is enforced in source

**Evidence:** `payd.c:281-313` accepts a GET from one of three hard-coded source IPs and immediately calls `do_get()` after parsing the request line; the current file has no signature/HMAC/hash token or validation. `payd.c:387-395` only requires nonempty fields; `trade_id` and `pay_time` are not format-checked or bound to the order, and `pay_time` is only `%20`-substituted for logging at line 531. The method uses a plain socket listener; no TLS or provider response/ACK path is implemented in this file.

**Impact:** an IP-allowlist is not equivalent to a signed event contract. If the provider requires a signature, this callback accepts no cryptographic proof; if the allowlist is the intended trust boundary, that design still needs a documented provider contract and isolated spoof/replay test. This is a contract finding rather than a proven live exploit because provider requirements and network controls are not available.

### [P2/MEDIUM] Current tests do not exercise the newly relevant parser/ledger boundary

`payment_atomicity_test.py:49-67` models only a valid query, a bare fragment, and a trailing empty fragment; `:138-143` models duplicate and interrupted credit in Python state. It does not test duplicate keys with encoded names, percent-invalid escapes, order/user/amount conflicts, signature absence, payrec holiday branch, `save()` false/exception, restore failure, restart, or concurrent callbacks. This is a verification gap, not evidence that the code is wrong; the missing scenarios remain UNKNOWN.

## What the patch does establish

- Every raw query fragment must be nonempty and contain exactly one `=` before insertion into `datas` (`payd.c:347-374`).
- `result_code` must be present and exactly `"0"` before order/payrec/credit side effects (`payd.c:376-385`).
- Required fields include `order_id`, `user_id`, `pay_type`, `amount`, `pay_time`, and `trade_id` (`payd.c:387-395`).
- `callback_amount_with_bonus()` rejects the tested positive 32-bit wrap cases and is called before `add_order()` and payrec (`payd.c:257-276`, `:421-450`).
- The source remains GB18030/CRLF and the formal source is byte-for-byte equal to the transaction `MODIFIED_FILE`.

These are local static/fixture facts only; they do not prove provider compatibility, FluffOS integer width, durable save, callback replay, or end-to-end credit.

## Evidence limits / UNKNOWN

- No FluffOS compile/load or live callback listener was available; current payment processes/listeners were not started.
- Provider signature, URL-encoding, amount unit/decimal, `trade_id`, `pay_time`, ACK/retry, and canonicalization contracts are not present in the source tree.
- No failure injection was performed against `F_SAVE`, `VIP_D`, player/master saves, or restart/replay.
- No real account, token, password, money, role, or production state was touched.
- The overall TANGMEN rewrite remains incomplete; this review is only a payment callback/overflow patch review.

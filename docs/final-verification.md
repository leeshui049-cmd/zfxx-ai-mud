# Post-fix verification

Date: 2026-11-19
Driver: FluffOS 3.0-alpha9.0 (Cygwin-32)
Mudlib: `.\TANGMEN` (GB18030, heartbeat 2000 ms)
Server boot used for the final run: see `mud_status` / `server_boot` in the last test output.

This report supersedes the pre-restart findings in
[verification-report.md](verification-report.md). That report was produced
against `server_boot=6afeebf703536ea9`, before the six gateway hardening
changes and the GB18030 fix were loaded.

## PASS matrix

| Check | Command | Result |
|---|---|---|
| Login + gateway + snapshot + exec + events | `py ai\tests\test_e2e.py` | PASS |
| GB18030 trail byte `0x5C` (`乗`, `‐`) | `py ai\tests\test_gbk_gateway.py` | PASS |
| MCP initialize / tools/list / tools/call | `py ai\tests\test_mcp_protocol.py` | PASS |
| New character creation + `mud_birth` | `py ai\tests\test_birth.py` | PASS (aibot004 → 宝昌客栈) |
| MCP session selftest | `py ai\mcp_server.py --selftest` | PASS |
| Player-style movement/score/inventory/say | `py ai\tests\play_smoke.py` | PASS |
| Rejected command reason (`go nowhere`, unknown verb) | `Session.mud_execute(...)` | PASS (`notify_fail` / generic fallback) |
| Non-loopback peer rejected | connect to `198.18.0.147:3310` / `198.20.176.1:3310` | connection aborted |
| Single-controller takeover | two GatewayClients bind `aibot001` | PASS (old gets `unbound replaced`, old snapshot `not_bound`, new session works) |
| Python compile | `py -m py_compile ai\*.py ...` | PASS |
| LPC build mirror equals deployed | `py build\build_lpc.py --check` | all `same` |
| Knowledge counts | `rules=20 commands=356 skills=425 families=19` | PASS |

## High-severity findings from the independent report — fixed

1. **GB18030 trail byte 0x5C produced invalid JSON.**
   `gw_json_str()` now copies a complete GB18030 character (2-byte, or 4-byte
   when the second byte is `0x30..0x39`) before applying JSON escapes, so a
   trail `0x5C` is never treated as a backslash. Regression:
   `ai/tests/test_gbk_gateway.py` (乗 `81 5c`, ‐ `a9 5c`, combined).
2. **32 idle sockets exhausted the connection table.**
   `conn[fd]["seen"]` is refreshed on every read; the heartbeat reaps
   unauthenticated sockets after 120 s and bound sessions after one hour.
   The existing 32-connection cap now rejects the 33rd accept.
3. **Listener is reachable on LAN addresses.**
   This FluffOS build's `socket_bind()` has no address argument, so the port
   still listens on `0.0.0.0`. `on_listen()` now calls `socket_address()` and
   closes any peer that is not `127.*`, `::1`, `localhost`, or
   `::ffff:127.*`; unknown/empty addresses are allowed to avoid breaking the
   driver. Tested from two non-loopback local addresses: connection aborted.
   Token file ACL was reduced to the server account only
   (`icacls ... /inheritance:r /grant:r 'qiushui:R'`).

## Other fixes in this round

* `undefinedp(0)` is true in FluffOS: JSON serialization had turned every
  integer zero into `null` (`combat_exp`, `neili`, `bank`, `level`, ...).
  `gw_json_d()` now checks `intp()` first.
* `gw_diff()` no longer uses `undefinedp(a[k])`; zero values no longer appear
  in every `state_delta`.
* Event history is retained (500 per character); live push uses a separate
  `sent[]` cursor, so `events?since=` can replay without duplicate pushes.
* `events` truncation by `limit` is now counted in `dropped`.
* `room` events now include `exits`.
* Text events filter the 2-second HP bar and suppress identical text within
  3 s.
* `notify_fail()` reasons are surfaced in `action_result.text` when
  `force_me()` rejects a command (previously a silent failure).
* `mud_connect` retries bind for newly created bodies, which enter the world
  through a one-heartbeat `call_out` (`logind.c`).
* Snapshot gained `summary` (combat_exp, potential_available, qi/eff/max,
  level, room, busy, fighting, conditions_count) and `demographics` gained
  `born/startroom/newbie/registered`.

## Remaining known limitations

* Listener is still `0.0.0.0` at the OS level; only the accept-time loopback
  filter protects it. Do not port-forward 3310.
* `feature/command.c` hooks are not implemented; player-typed commands are
  not mirrored into the event stream. Gateway `exec` results are captured.
* Combat detail events (`damage`/`death`) are emitted, but there is no
  structured `combat.*` event type or combat-state machine yet.
* `available_actions` is static (`complete:false`); room `add_action` verbs
  and `ask` topics remain incomplete.
* No offline custody: the MCP process must keep the 3300 login socket open.
  If it exits, the avatar goes `net_dead` and the gateway unbinds.
* New-character birth is automated only from the two registration rooms;
  characters stranded in intermediate rooms are rejected safely.

## Reproduction

```bat
cd /d .
set TANGMEN_ACCOUNT=<SET_ACCOUNT_LOCALLY>
set TANGMEN_PASSWORD=<SET_PASSWORD_LOCALLY>
py ai\tests\test_e2e.py
py ai\tests\test_gbk_gateway.py
py ai\tests\test_mcp_protocol.py
py ai\tests\play_smoke.py
py ai\mcp_server.py --selftest
```

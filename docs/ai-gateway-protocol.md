# AI Gateway Protocol v1

Status: **wire v1 frozen for implementation; MCP action projection additive** (2026-11-20)
Scope: the wire protocol between the in-game LPC gateway
(`/adm/daemons/aigatewayd.c`) and the external MCP bridge (`ai/mcp_server.py`).

This document separates the unchanged gateway wire fields from the additive
MCP-side action contract. The wire `accepted` field remains a transport/game
command acknowledgement; the MCP bridge adds precondition and postcondition
fields without removing the v1 fields used by older clients. The current
source of truth is `ai/mcp_server.py`'s `TOOLS` catalog plus
`ai/action_contract.py`.

## 1. Roles and channels

```
 MCP client (LLM)
      │  MCP / stdio JSON-RPC
      ▼
 ai/mcp_server.py ──────────────► game port 3300 (custom client login)
      │                            account + password, keeps the avatar
      │                            interactive and alive
      │  AI Gateway Protocol v1
      ▼
 127.0.0.1:3310  ◄──────────────  /adm/daemons/aigatewayd.c
                                  force_me(), snapshot, event queue
```

Two channels are deliberate:

* **Login channel (3300)** uses the game's existing client handshake and
  `logind.c`. It makes the avatar a real `interactive()` player so every
  legacy command path keeps working. The bridge only drains this channel.
* **Gateway channel (3310)** is a separate LPC socket owned by the gateway
  daemon. It carries structured requests and events. Binding it to an
  already-logged-in character never creates a second body.

## 2. Framing

All integers are decimal ASCII. `len` is a byte count.

Client → gateway, one request:

```
AIGW1 <op> <sid> <token> <len>\n
<payload: exactly len bytes>
```

* `op` — `hello|bind|unbind|snapshot|room|actions|exec|events|ping|quit`
* `sid` — session id from `hello`, or `-` before the session exists
* `token` — gateway token from `TANGMEN/adm/etc/aigateway.token`
  (alphanumeric, no spaces); checked on every request
* `payload` — raw bytes, charset **GB18030**, no escaping needed.
  `exec` payload is the game command verbatim; `events` payload is
  `since=<seq>` (optional `limit=<n>`).

Gateway → client: one JSON object per line, UTF-8 **structure** with
GB18030-encoded string bodies. The bridge decodes each line as GB18030
before `json.loads`. Every message has:

```json
{"v":1,"seq":42,"type":"snapshot","ts":1700000000,"ok":true}
```

`seq` is a monotonic per-gateway sequence (starts at boot, persisted only
in memory). `server_boot` is a random id created in `create()`; it lets the
bridge detect a driver restart.

## 3. Operations

### hello
* payload: `client=<name>&protocol=1`
* reply: `{"type":"hello","sid":"S1","server_boot":"...","protocol":1,
  "heartbeat_ms":2000,"chars":["aibot001"]}`

`chars` lists online characters the caller may bind (informational).

### bind
* payload: `char=<id>`
* conditions: the character must be online and `interactive()`, the token
  must match, and no other live session may own it. Rebinding replaces the
  old session; the old session receives `{"type":"unbound","reason":"replaced"}`.
* reply: `{"type":"bound","char":"aibot001","name":"小唐","sid":"S1"}`

### unbind
* payload: empty
* reply: `{"type":"unbound","reason":"requested"}`

### snapshot
* payload: empty
* reply: `{"type":"snapshot","data":{...}}` (see `snapshot.md`)

### room
* payload: empty
* reply: `{"type":"room","data":{...}}`

### actions
* payload: empty
* reply: `{"type":"actions","complete":false,"data":[{"id":"look",...}]}`
  `complete:false` is deliberate: room `add_action`s and hidden conditions
  can add actions that static inspection cannot see.
* The raw gateway response is still v1. When exposed through MCP
  `mud_actions`, the bridge retains each item's legacy `available` and
  `blocked_by` fields and may append `precondition_state`,
  `safe_to_execute`, `unknown`, `warnings`, and `result_state`. These
  appended fields are an observation/safety projection, not a second rules
  engine.

### exec
* payload: the command exactly as a player would type it
* execution: `me->force_me(cmd)` inside a capture bracket; the synchronous
  text produced by the command is returned in `text`.
* reply:
  ```json
  {"type":"action_result","accepted":true,"command":"go north",
   "text":"...","state_delta":{...},"pending":false}
  ```
  `accepted` is `force_me()`'s return, **not** proof that the goal happened.
  Delayed effects are reported later as `room`/`state`/`text` events.
  The MCP `mud_execute` wrapper retains these fields and appends
  `event_gap`, `dropped`, `gap_reasons`, and (when applicable)
  `failure_reason` or `protocol_error`. Those additions do not turn
  `accepted` into a completion result.

### MCP additive action contract

The following fields are bridge-side MCP fields; they are not required in the
frozen v1 `action_result` wire object.

#### `mud_diagnose` and `mud_actions`

`mud_diagnose(action, args?)` returns the visible-contract projection:

```json
{
  "action": "go",
  "args": "north",
  "command": "go north",
  "available": true,
  "blocked_by": [],
  "blockers": [],
  "warnings": [],
  "unknown": [{"code":"encumbrance_unverified","severity":"unknown"}],
  "safety": "normal",
  "expected_effect": "",
  "verify_hint": "",
  "requires_room": true,
  "precondition_state": "uncertain",
  "result_state": "uncertain",
  "safe_to_execute": false
}
```

`mud_actions` returns `{complete, data, protocol_error?}`. Its `data` rows
continue to carry `available` and `blocked_by` for v1 compatibility. A row
with `available:true` may still have `safe_to_execute:false` when a
precondition is unknown; clients must not use `available` alone as an
execution gate. If the bridge cannot obtain snapshot/room observation, it
marks the additive projection unknown and fail-closed rather than inventing
an empty state.

The stable additive `result_state` vocabulary is:

| state | meaning |
|---|---|
| `precondition_rejected` | a hard precondition is known to fail; no command is sent by `mud_action` |
| `accepted` | the command reached the game/was accepted, but world completion is not proved |
| `executing` | a delayed effect is still in progress |
| `completed` | the correlated postcondition is authoritative and satisfied |
| `failed` | the action or transport is known to have failed |
| `uncertain` | a required observation, correlation, event, or postcondition is missing |

The historical `available`, `blocked_by`, and `verification.status`
(`completed`/`rejected`/`unknown`) fields remain for old clients. New clients
must use `safe_to_execute` and `result_state` in addition to those fields.

#### `mud_action`

The MCP tool signature is:

```text
mud_action(action: string, args?: string, wait_ms?: integer = 300,
           allow_uncertain?: boolean = false)
```

It diagnoses first, sends through `force_me` only when the gate allows it, and
then takes a snapshot and reads related events. A hard blocker returns
`executed:false` without sending. An unknown precondition also returns
`executed:false` by default with `verification.status="rejected"` and
`reason_code="precondition_unknown"`. `allow_uncertain=true` is an explicit
caller confirmation that only removes this unknown-precondition gate; it does
not grant authority, bypass server rules, or prove completion.

When present, `verification` retains the legacy `status` and may include:
`result_state`, `reason_code`, `detail`, `text_reason`,
`transport_accepted`, `postcondition_status`, `retry_policy`,
`authority_verified`, and `authority`. `authority_verified` is true only for
an accepted, trusted, action-correlated authority postcondition. The current
MCP path does not receive such a gateway authority object, so a raw snapshot
delta alone remains `result_state="uncertain"`/`status="unknown"`.

If the command may have been sent but a timeout, close, protocol error, or
event read failure prevents reconciliation, `mud_action` returns
`executed:true` and an unknown/uncertain verification. A missing or gapped
event stream cannot be used as complete evidence. The required retry policy
is `reconcile_before_retry`: explicitly reconnect or bind as appropriate,
read a fresh snapshot and events, inspect `gap`/`gap_reasons`, and only then
decide whether a new command is justified. No automatic blind retry is
allowed for a possibly side-effecting command.

#### Legacy and new client examples

An old v1 client may display the compatibility fields and ignore unknown
JSON members, but it must not auto-execute merely because `available` is true:

```json
{"id":"go north","available":true,"blocked_by":[],
 "precondition_state":"uncertain","safe_to_execute":false,
 "result_state":"uncertain"}
```

A new client uses the explicit gate and can opt in to uncertainty only when
its policy permits:

```json
{"name":"mud_action","arguments":{"action":"go","args":"north",
  "allow_uncertain":true}}
```

After any such execution it must inspect the returned verification and call
`mud_snapshot`/`mud_events` as needed. `accepted`, prompt text, or an isolated
snapshot difference is not a world-completion proof. These examples document
the MCP/fixture contract only; they do not prove a live Telnet negotiation,
runtime listener, or real-server completion.

### events
* payload: `since=<seq>` (0 = from oldest retained)
* reply: `{"type":"events","events":[...],"latest":<seq>,"dropped":0}`
  The gateway retains the last 500 events per session. `dropped` counts
  events evicted before the requested `since`.
* The MCP `mud_events` projection adds `gap`, `gap_reasons`, `stream_state`,
  `terminal`, and `gateway_boot`. `gap=true` or a non-empty
  `gap_reasons` means the event history is not complete; it is not valid
  completion evidence for a prior action.

### ping
* reply: `{"type":"pong","ts":...,"uptime":...}`

### quit
* closes the session; bound character is unbound and keeps playing under the
  login channel until that socket closes.

## 4. Event types

| type | when | key fields |
|---|---|---|
| `text` | any message routed to the bound character | `msgclass`, `text` |
| `state` | heartbeat diff finds changed snapshot leaves | `changed` (path→value) |
| `room` | room path changed | `from`, `to`, `short`, `exits` |
| `combat` | fighting target/state changed | `fighting`, `target`, `target_id` |
| `action` | exec accepted but effect is delayed | `command`, `phase` |
| `login` | bind succeeded / character reconnected | `char` |
| `logout` | login channel closed (`net_dead`) | `char`, `reason` |
| `quest` | task state transition (P1) | `quest_id`, `state`, `detail` |
| `reward` | reward actually credited (P1) | `kind`, `amounts` |
| `skill` | skill level/enable changed (P1) | `skill`, `from`, `to` |
| `level` | level/points changed (P1) | `level`, `points` |
| `heartbeat` | liveness, every 30 s | `ts`, `online` |

Rules:

* Hooks only **enqueue**; a 2 s `heartbeat` flushes the queue and emits
  `state` deltas. No AI action is ever executed from inside combat,
  movement, or skill code.
* Direct mapping writes that bypass hooks are caught by the snapshot diff;
  `state` is therefore the reconciliation channel, not a duplicate of hooks.
* Text is capped at 8 KB per event and 500 events per session.

## 5. Errors

`{"type":"error","code":"...","message":"...","fatal":false}`

Codes: `bad_frame`, `bad_token`, `no_session`, `not_bound`, `char_offline`,
`char_busy`, `too_large`, `unsupported`, `internal`.

A malformed frame closes the connection (`fatal:true`). Auth failures close
the connection. Game-level failures (`notify_fail`) are **not** protocol
errors: they arrive as `action_result.accepted=false` plus `text`.

The MCP bridge keeps pre-execution rejection distinct from an uncertain
transport result. A known precondition or gateway rejection returns
`executed:false`/legacy `verification.status="rejected"`. A timeout, close,
post-send client error, malformed action-result field, or event read failure
may have occurred after the command was sent; the bridge returns
`executed:true` and `status="unknown"`/`result_state="uncertain"` instead.
Callers must follow `retry_policy="reconcile_before_retry"` and must not
blindly resend the command.

## 6. Charset

The mudlib is GB18030. Do not transcode LPC strings in the gateway.
Requests are GB18030 bytes; responses are GB18030 bytes inside an ASCII
JSON skeleton. The MCP bridge is the only place that converts to UTF-8 for
tool output.

## 7. Security baseline

* Gateway listener is bound to `0.0.0.0` by this driver (no address argument
  in `socket_bind()`), but `on_listen()` closes every non-loopback peer using
  `socket_address()`. Do not port-forward 3310.
* Token file mode is restricted; token is never logged.
* Only `interactive()` characters can be bound.
* `exec` runs through `force_me`, never through direct property/position
  writes, and never through `force_me` on a non-player object.
* One live control session per character; player input is not blocked, but
  the next `exec` loses control after a takeover (`unbound`).

## 8. Implementation notes (v1.1)

* `notify_fail()` reasons are delivered by the driver outside
  `receive_message`; the gateway reads `me->query_temp("notify_fail")` after
  `force_me()` and folds it into `action_result.text`, so a rejected command is
  not a silent failure.
* The 2-second HP status bar (`\x1b012...║气血.`) is filtered out of `text`
  events. Identical text from one character within 3 seconds is emitted once.
* `evq` retains the last 500 events per character; live push and
  `events?since=` read the same history. The live push cursor is separate, so a
  replay does not duplicate pushes.
* A command whose synchronous `force_me()` returns 1 may still have delayed
  effects; the authoritative signal is a later action-correlated authority
  postcondition or complete `room`/`state`/`text` event sequence plus the next
  snapshot, not `accepted`. The current gateway v1 reply has no action
  correlation/authority proof, so the MCP bridge must keep an uncorrelated
  snapshot delta at `result_state="uncertain"` rather than claiming
  completion.
* `allow_uncertain=true` belongs to the MCP `mud_action` wrapper, not to the
  frozen gateway frame. It is an explicit caller confirmation for unknown
  preconditions and never overrides LPC permission checks or supplies a
  postcondition proof.

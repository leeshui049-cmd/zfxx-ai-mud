# AI Gateway Design

Date: 2026-11-19
Status: implementation baseline
Related: [protocol](ai-gateway-protocol.md), [rules](../ai/knowledge/rules.json)

## 1. Problem

TANGMEN is a FluffOS 3.0 LPC mudlib (GB18030, heartbeat 2000 ms) built
around a proprietary client protocol. An LLM cannot play it well from raw
text alone: state is spread over `dbase` mappings, command return values
lie, and many systems only reveal themselves through side effects.

The goal is not a longer manual. It is a control plane:

```
rules + current state + allowed actions + action outcome + events
```

## 2. Architecture decision

```
LLM / MCP client
   │ stdio JSON-RPC (MCP)
   ▼
ai/mcp_server.py
   ├── login channel :3300  (existing client protocol, keeps avatar interactive)
   └── gateway channel :3310 (AI Gateway Protocol v1)
                                │
                     /adm/daemons/aigatewayd.c
                       ├── socket/session/auth/framing
                       ├── force_me() action execution + capture
                       ├── event queue + heartbeat diff
                       └── /adm/daemons/aistated.c
                             └── whitelisted snapshot/room/actions
```

Why two channels:

* The legacy command parser (`feature/command.c`) ultimately depends on
  `enable_commands()` + `add_action("command_hook","",1)`, not on
  `interactive()`. But `interactive()` still drives output, `write_prompt`,
  `net_dead`, reconnect, and many player-only branches. Logging in through
  port 3300 is the least invasive way to get all of that for free.
* The gateway socket is the only structured channel. It never creates a
  second body and never writes character fields directly.

Rejected alternatives:

* **External text bot only** — cannot produce a trustworthy structured
  snapshot and depends on ANSI parsing.
* **Headless clone + restore only** — possible (see `afkd.c`), but
  `relay_message`/`catch_tell` do not exist, so the avatar has no output
  sink, and many commands take the non-interactive branch. Kept as a
  future "offline custody" mode, not v1.
* **Direct `main()` calls** — loses aliases, `this_player()`, `notify_fail`,
  prison/emote/channel fallbacks. Forbidden.

## 3. Action path

`me->force_me(cmd)` is the only execution entry.

* `force_me` runs `process_input` (alias expansion + per-second command
  limit) and then `command()`, so `query_verb()` and `this_player()` are
  correct.
* The historical `is_root(previous_object())` check is commented out
  (`feature/command.c:106-109`). The gateway must therefore enforce
  authorization itself: token, bound session, `interactive(me)`, and a
  single controller per character.
* The return value is **not** a success signal. `learn.c` has seven
  "refuse and return 1" branches; `go.c` returns 1 when a guard blocks
  movement. The gateway returns `accepted` plus the synchronous text and
  a before/after delta, and emits later events for delayed effects.

## 4. Snapshot contract

`aistated.c` rebuilds a whitelisted mapping from scalar getters. It never
returns `query_entire_dbase()`, `query_skills()`, `query_condition()`,
`query_enemy()`, or any object/function reference. Objects become
per-snapshot string ids (`self`, `e1`, `o1`, `n1`).

Critical distinctions preserved in the schema:

* `combat_exp` vs `experience` (different currencies)
* `potential` total vs `learned_points` vs available
* `qi` / `eff_qi` / `max_qi` / `max_qi + gain_qi`
* skill raw vs effective level
* `busy` boolean vs `busy_kind` / `busy_ticks`
* carried cash objects vs bank balance vs yuanbao
* player `quest/*` covers only kill/letter; other task systems are
  separate objects

## 5. Event model

Hooks only append O(1) records:

| hook | event | notes |
|---|---|---|
| `feature/message.c:75` | `text` | every message routed to the avatar |
| `feature/damage.c:26/53/86` | `damage` / `wound` / `heal` | inside attack loop; numbers only |
| `feature/damage.c:321` tail | `death` | NPC is destructed right after |
| `feature/move.c:220` | `move` | characters only |
| `clone/user/user.c:330` | `net_dead` | before `set_heart_beat(0)` |
| `clone/user/user.c:366` | `reconnect` |  |
| `feature/command.c:25` | `command` | not implemented in v1; player-typed commands are not mirrored |

Dispatcher (`aigatewayd.c` heartbeat, every 2 s):

1. flush queued events to bound sessions (socket writes only);
2. every 15 beats (30 s) take a scalar watch snapshot per bound character
   and emit `state` for changed leaves.

The snapshot diff is the reconciliation channel. It catches paths that
bypass `set()`: `heal_up()` direct writes, `shadow/telnet.c` immunity,
condition daemons calling `die()` from inside `update_condition()`, and
login restore. No AI action is ever executed from a hook.

## 6. Control and identity

* One live gateway session per character. Rebind sends `unbound` to the
  previous session and increments an epoch on the body temp
  (`ai/epoch`, `ai/controller`).
* If `interactive(me)` becomes true after a reconnect, the gateway treats
  it as a player takeover: unbind, emit `logout`, refuse further `exec`.
* `net_dead` unbinds before the character heartbeat stops.
* The gateway token lives in `TANGMEN/adm/etc/aigateway.token`, is read at
  boot, and is never logged. The file ACL is restricted to the account that
  runs the server.
* `socket_bind()` has no address argument in this driver, so the listener is
  bound to `0.0.0.0`; `on_listen()` rejects every non-loopback peer via
  `socket_address()`. Do not expose 3310 through a NAT/port forward.
* `valid_socket` is currently `return 1`; the gateway does its own auth.
  Do not weaken or "fix" `master.c:347` as part of this work.

## 7. Deliberate limitations (v1)

* `available_actions` is marked `complete:false`; room `add_action`s and
  hidden conditions are not enumerable statically.
* No offline custody. The login channel must stay open.
* No automatic character birth; the MCP layer documents the sequence.
* Text capture is best-effort; structured events and snapshot diffs are
  authoritative.
* `quest` command is never used for inspection (it can force `kill`).
* `look` is not used by the snapshot (it can `load_object` rooms and
  trigger resets).

## 8. Files

```
TANGMEN/include/aigateway.h              constants + daemon paths
TANGMEN/adm/daemons/aigatewayd.c         socket, sessions, exec, events
TANGMEN/adm/daemons/aistated.c           snapshot/room/actions
TANGMEN/adm/etc/aigateway.token          shared secret (not committed publicly)
TANGMEN/adm/etc/preload                  + /adm/daemons/aigatewayd
TANGMEN/feature/message.c                text capture
TANGMEN/feature/damage.c                 damage/death records
TANGMEN/feature/move.c                   move records
TANGMEN/clone/user/user.c                net_dead/reconnect records
TANGMEN/feature/command.c                command records (P1)

ai/mcp_server.py                         MCP stdio server + bridge
ai/mud_client.py                         login + gateway clients
ai/knowledge/rules.json                  20 verified system entries
ai/knowledge/commands.json               generated command index
ai/knowledge/skills.json                 generated skill index
ai/tests/test_e2e.py                     end-to-end test
docs/ai-gateway-protocol.md              wire protocol
docs/ai-player-guide.md                  three-layer player guide
```

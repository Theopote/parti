# Transport protocol (frozen v1, increment 13)

Freezes what already exists in `parti/tools.py` (`envelope`) and
`parti/backend.py` (`Backend.handle`). No socket is opened by the
core today: localhost HTTP first, WebSocket for signalling later
(docs/agent-tools.md). This document is the contract a transport
wrapper must honour; `schemas/ws-envelope.schema.json` is the
machine-readable form, generated from Python, never hand-edited.

## Envelope

```json
{
  "msg_id": "caller-chosen id, echoed in RESPONSE",
  "type": "COMMAND | EVENT | STREAM | RESPONSE",
  "action": "see action table",
  "timestamp": "ISO-8601, required on COMMAND/EVENT/STREAM",
  "payload": {},
  "protocol_version": "1"
}
```

- `protocol_version` is required. A receiver that does not speak
  the version rejects by name (`unknown protocol_version ...`),
  never guesses. Absent version = pre-freeze caller; the backend
  still answers and stamps its own version.
- Backend `RESPONSE`s may omit `timestamp`; the transport wrapper
  stamps it. Everything else is always present.
- Images never ride the envelope: payloads carry file paths (or
  URLs), per the dual-channel capture contract
  (docs/visual-review.md). No base64.
- State sync is versioned snapshots + dirty-segment hashes, never
  a stream of geometry commands. JSON Patch (RFC 6902) is accepted
  only for whitelisted Style DNA paths, re-validated after
  patching (`parti/tools.py` PATCHABLE_PATHS).

## Actions (backend state machine)

| action | payload | response payload |
|---|---|---|
| `init_session` | `session_id` | `status`, `state_version`, `style_id` |
| `user_directive` | `session_id`, `tool_calls[]` (each `tool`/`args`/`reason`) | `status`, `receipts[]`, `style_patch` (RFC 6902 whitelist diff), `state_version`, `mock_agent` flag |
| `sync_rollback` | `session_id`, `state_version` | `status`, `state_version`, `style_id`; evicted versions named in `detail` |
| `critique_views_ready` | `session_id`, view paths | `status: capability_gap` until UE capture exists — never pretends views were reviewed |

Unknown action, unknown session, unknown tool/target: `status:
rejected` with a named `detail`. No implicit session creation, no
silent no-op committing an empty patch.

## Sessions, history, cancellation

- Sessions are isolated by `session_id`; registering a duplicate
  id is an error.
- Snapshot history is bounded (50); eviction is recorded and
  reported on rollback, not silent.
- Every applied tool call bumps `state_version` and lands in the
  design log with its mandatory `reason`.
- Async compile results carry a generation counter; stale results
  are discarded **and counted** in the compile receipt
  (`parti/compile.py` GenerationGuard). Task cancellation beyond
  that (mid-solve abort) does not exist yet and is not claimed.
- Reconnect/resync: the client re-`init_session`s and compares
  `state_version`; divergence is resolved by snapshot, not by
  replaying patches. Heartbeat/backoff live in the UE client
  contract draft (docs/ue-plugin-skeleton.md, thirteenth concept):
  bounded reconnect budget, exponential backoff, send receipts —
  UNVERIFIED until S0.

## Binding / auth boundary

The core opens no socket. A future server layer binds 127.0.0.1 by
default and must add auth before any non-local exposure; that
boundary is stated here, not assumed safe.

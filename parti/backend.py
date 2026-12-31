"""Backend session state machine v0 — transport-agnostic, stdlib only.

Adopted 2026-12-24 from an external FastAPI/WebSocket/Pydantic
scaffold concept, with deliberate divergences (docs/ue-plugin-
skeleton.md, twelfth concept):

- No new dependencies. FastAPI/uvicorn/Pydantic/jsonpatch would be
  three deps for what the core already does: envelope validation,
  strict tool boundaries (parti/tools.py) and a whitelisted style
  diff. If a real server is needed, it wraps this state machine in
  an isolated optional layer; the core stays stdlib.
- Sessions are isolated by id (the concept had one global manager:
  two editor windows would fight over one state). Unknown session /
  unknown action / unknown tool target are named errors, never
  silent no-ops committing empty patches.
- The keyword "agent" is a MOCK, labelled as such in every receipt
  it produces, and only runs when explicitly enabled. No fake
  thinking stream, no sleep theatre: receipts are real tool outcomes.
- History is bounded; eviction is reported, not silent.
- Binding/auth: this module opens no socket. A future server layer
  binds 127.0.0.1 by default and must add auth before any non-local
  exposure; that boundary is stated, not assumed safe.
"""
from __future__ import annotations

import copy
import threading
from dataclasses import dataclass, field
from functools import wraps

from .session_manager import SessionManager
from .tools import (PATCHABLE_PATHS, PROTOCOL_VERSION, ToolSession,
                    dna_to_dict, execute_tool)

HISTORY_LIMIT = 50


def style_patch_diff(before: dict, after: dict) -> list:
    """RFC 6902 replace ops for whitelisted Style DNA paths only.
    Non-whitelisted changes are not diffed here; they travel as a
    full snapshot (auditable), per the patch discipline."""
    ops = []
    for path in sorted(PATCHABLE_PATHS):
        key = path[1:]
        if before.get(key) != after.get(key):
            ops.append({"op": "replace", "path": path,
                        "value": after.get(key)})
    return ops


@dataclass
class _SessionState:
    tool_session: ToolSession
    snapshots: list = field(default_factory=list)  # (version, dna)
    evicted_versions: list = field(default_factory=list)


def _serialized_by_instance_lock(fn):
    """Increment 184: /v1/command handler threads share one
    Backend; serialize register/handle so session creation and
    tool-call state transitions cannot interleave. RLock because
    handle() may register a session internally."""
    @wraps(fn)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return fn(self, *args, **kwargs)
    return wrapper


class Backend:
    """Envelope-in, envelope-out state machine. Transport (HTTP
    first, WebSocket signalling later) is a wrapper, not the design."""

    def __init__(self, allow_mock_agent: bool = False):
        # Increment 197 (architecture queue P2-3): the session
        # table lifecycle (lock, duplicate rejection, named cap)
        # lives in SessionManager, shared with the HTTP layer's
        # architect sessions; this class keeps the tool-session
        # state and envelope semantics.
        self._session_manager: SessionManager[_SessionState] = \
            SessionManager(kind="backend tool session")
        self.allow_mock_agent = allow_mock_agent
        self._lock = threading.RLock()

    @property
    def sessions(self) -> dict:
        # Live backing dict, as before increment 197: readers
        # (tests, diagnostics) see registrations as they happen.
        return self._session_manager.table

    @_serialized_by_instance_lock
    def register_session(self, session_id: str,
                         tool_session: ToolSession) -> None:
        if not isinstance(session_id, str) or not session_id.strip():
            raise ValueError(
                f"session_id must be a non-empty string, "
                f"got {session_id!r}")
        state = _SessionState(tool_session=tool_session)
        state.snapshots.append((tool_session.state_version,
                                copy.deepcopy(tool_session.dna)))
        # Duplicate ids and a full table are rejected by name
        # inside the manager; wording unchanged.
        self._session_manager.register(session_id, state)

    # -- envelope handling -------------------------------------------
    # Frozen envelope fields (docs/ws-protocol.md) and per-action
    # payload fields. Anything else is named and rejected
    # (increment 41): an ignored field looks exactly like an
    # honoured one, and a non-object msg/payload used to crash
    # handle() with no RESPONSE at all.
    _ENVELOPE_FIELDS = {"msg_id", "type", "action", "timestamp",
                        "payload", "protocol_version"}
    _PAYLOAD_FIELDS = {
        "init_session": {"session_id"},
        "user_directive": {"session_id", "tool_calls", "text"},
        "sync_rollback": {"session_id", "state_version"},
        "critique_views_ready": {"session_id", "paths"},
    }

    @_serialized_by_instance_lock
    def handle(self, msg: dict) -> dict:
        if not isinstance(msg, dict):
            return {"msg_id": "", "type": "RESPONSE", "action": "",
                    "protocol_version": PROTOCOL_VERSION,
                    "payload": {
                        "status": "rejected",
                        "detail": f"envelope must be an object, "
                                  f"got {msg!r}"}}
        action = msg.get("action", "")
        base = {"msg_id": msg.get("msg_id", ""), "type": "RESPONSE",
                "action": action,
                "protocol_version": PROTOCOL_VERSION}

        def rejected(detail):
            return {**base, "payload": {"status": "rejected",
                                        "detail": detail}}

        unknown = sorted(set(msg) - self._ENVELOPE_FIELDS, key=repr)
        if unknown:
            return rejected(
                f"unknown envelope field(s) {unknown}; allowed: "
                f"{sorted(self._ENVELOPE_FIELDS)}")
        if "type" in msg and msg["type"] not in (
                "COMMAND", "EVENT", "STREAM", "RESPONSE"):
            return rejected(f"unknown envelope type "
                            f"{msg['type']!r}")
        # Unknown protocol_version is rejected by name, not guessed
        # at (docs/ws-protocol.md). Absent means pre-freeze caller;
        # the response still stamps the current version.
        version = msg.get("protocol_version")
        if version is not None and version != PROTOCOL_VERSION:
            return rejected(
                f"unknown protocol_version {version!r}; "
                f"this backend speaks {PROTOCOL_VERSION!r}")
        if action not in self._PAYLOAD_FIELDS:
            return rejected(f"unknown action {action!r}")
        payload = msg.get("payload")
        if not isinstance(payload, dict):
            return rejected(
                f"payload must be an object, got {payload!r}")
        unknown = sorted(set(payload)
                         - self._PAYLOAD_FIELDS[action], key=repr)
        if unknown:
            return rejected(
                f"unknown payload field(s) {unknown} for "
                f"{action}; allowed: "
                f"{sorted(self._PAYLOAD_FIELDS[action])}")
        session_id = payload.get("session_id", "")
        if not isinstance(session_id, str):
            return rejected(
                f"session_id must be a string, got {session_id!r}")
        state = self._session_manager.get(session_id)
        if state is None:
            return rejected(
                f"unknown session {session_id!r}; "
                "register/init first (no implicit session)")
        handler = getattr(self, f"_do_{action}")
        return {**base, "payload": handler(state, payload)}

    def _do_init_session(self, state, payload):
        ts = state.tool_session
        # init does not create or reset anything (registration is
        # host-side); say so instead of implying a fresh session.
        return {"status": "applied", "state_version": ts.state_version,
                "style_id": ts.dna.id,
                "detail": "session already registered; init "
                          "reports current state and resets nothing"}

    def _do_critique_views_ready(self, state, payload):
        # UE capture does not exist yet; say so instead of pretending
        # views were reviewed. Received paths are counted, not
        # silently swallowed.
        paths = payload.get("paths")
        received = (f"{len(paths)} view path(s) received; "
                    if isinstance(paths, list) else "")
        return {"status": "capability_gap",
                "detail": received
                          + "critique capture is UE-side and "
                            "unbuilt; no views were reviewed",
                "state_version": state.tool_session.state_version}

    def _do_sync_rollback(self, state, payload):
        target = payload.get("state_version")
        # bool/float targets used to match version 1 by equality.
        if not isinstance(target, int) \
                or isinstance(target, bool):
            return {"status": "rejected",
                    "detail": f"state_version must be an integer, "
                              f"got {target!r}"}
        for version, dna in state.snapshots:
            if version == target:
                ts = state.tool_session
                ts.dna = copy.deepcopy(dna)
                # Versions are monotonic and never reused
                # (increment 41): rewinding the counter made the
                # next applied tool reissue an existing version,
                # and a later rollback to it restored the stale
                # branch. The restored state gets a fresh version;
                # restored_from_version names where it came from.
                ts.state_version = max(
                    [v for v, _ in state.snapshots]
                    + [ts.state_version]) + 1
                evicted = self._snapshot(state)
                result = {"status": "applied",
                          "state_version": ts.state_version,
                          "restored_from_version": target,
                          "style_id": ts.dna.id,
                          "detail": f"restored snapshot {target} as "
                                    f"new state_version "
                                    f"{ts.state_version} (versions "
                                    "are never reused)"}
                if evicted:
                    result["evicted_versions"] = evicted
                return result
        return {"status": "rejected",
                "detail": f"state_version {target!r} not in history "
                          f"(evicted: {state.evicted_versions})"}

    def _do_user_directive(self, state, payload):
        ts = state.tool_session
        calls = payload.get("tool_calls")
        mock = False
        mock_matched = []
        if calls is None:
            if not self.allow_mock_agent:
                return {"status": "rejected",
                        "detail": "user_directive needs explicit "
                                  "tool_calls; keyword mock agent is "
                                  "disabled (enable explicitly for "
                                  "demos, receipts stay labelled)"}
            text = payload.get("text", "")
            if not isinstance(text, str):
                return {"status": "rejected", "mock_agent": True,
                        "detail": f"text must be a string, "
                                  f"got {text!r}"}
            calls, mock_matched = _mock_keyword_calls(text)
            mock = True
            if not calls:
                return {"status": "rejected", "mock_agent": True,
                        "detail": "mock agent matched no keyword; "
                                  "this is a demo stub, not an agent"}
        # Structural pre-check (increment 41): a malformed call
        # list used to crash handle() mid-directive, after earlier
        # calls had already applied. Structure is validated whole
        # before anything executes; tool-level rejections still
        # arrive as per-call receipts.
        structural = _validate_calls(calls)
        if structural:
            return {"status": "rejected", "mock_agent": mock,
                    "detail": structural, "receipts": [],
                    "state_version": ts.state_version}
        before = dna_to_dict(ts.dna)
        receipts = []
        evicted = []
        for call in calls:
            r = execute_tool(ts, call.get("tool", ""),
                             call.get("args") or {},
                             reason=call.get("reason", ""))
            receipts.append({"tool": r.tool, "status": r.status,
                             "detail": r.detail,
                             "state_version": r.state_version})
            if r.status == "applied":
                evicted += self._snapshot(state)
        after = dna_to_dict(ts.dna)
        applied = sum(r["status"] == "applied" for r in receipts)
        gaps = sum(r["status"] == "capability_gap" for r in receipts)
        rejected_n = len(receipts) - applied - gaps
        # Partial success is named partial (same vocabulary as
        # providers.execute_tool_batch), not hidden under applied.
        status = ("applied" if applied and not rejected_n
                  and not gaps else
                  "partial" if applied else
                  "capability_gap" if gaps and not rejected_n else
                  "rejected")
        result = {"status": status,
                  "detail": f"{applied} applied, {gaps} "
                            f"capability_gap, {rejected_n} rejected",
                  "mock_agent": mock,
                  "receipts": receipts,
                  "style_patch": style_patch_diff(before, after),
                  "style_id": ts.dna.id,
                  "state_version": ts.state_version}
        if mock:
            result["mock_matched"] = mock_matched
        # Non-whitelisted style changes cannot ride the patch; the
        # full snapshot travels instead, named — otherwise the
        # client silently diverges (switching preset changes id /
        # materials / wwr that no patch op carries).
        beyond = sorted(
            key for key in set(before) | set(after)
            if before.get(key) != after.get(key)
            and f"/{key}" not in PATCHABLE_PATHS)
        if beyond:
            result["style_snapshot"] = after
            result["style_snapshot_reason"] = (
                f"non-whitelisted field(s) {beyond} changed; "
                "full style snapshot attached (patch alone would "
                "leave the client diverged)")
        if evicted:
            result["evicted_versions"] = evicted
        return result

    def _snapshot(self, state) -> list:
        """Append a snapshot; return versions evicted by the bound
        so the caller can report them in the same response instead
        of the eviction surfacing only on a later rollback."""
        ts = state.tool_session
        state.snapshots.append((ts.state_version,
                                copy.deepcopy(ts.dna)))
        evicted = []
        while len(state.snapshots) > HISTORY_LIMIT:
            version, _ = state.snapshots.pop(0)
            state.evicted_versions.append(version)
            evicted.append(version)
        return evicted


def _validate_calls(calls) -> str:
    """Structural check of a tool_calls list. Returns a named
    detail string, or '' when the structure is sound."""
    if not isinstance(calls, list):
        return f"tool_calls must be a list, got {calls!r}"
    if not calls:
        return "tool_calls is empty; nothing was requested or applied"
    for i, call in enumerate(calls):
        if not isinstance(call, dict):
            return f"tool_calls[{i}] must be an object, got {call!r}"
        unknown = sorted(set(call) - {"tool", "args", "reason"},
                         key=repr)
        if unknown:
            return (f"tool_calls[{i}] unknown field(s) {unknown}; "
                    "allowed: ['args', 'reason', 'tool']")
        if not isinstance(call.get("tool"), str):
            return (f"tool_calls[{i}].tool must be a string, "
                    f"got {call.get('tool')!r}")
        if "args" in call and not isinstance(call["args"], dict):
            return (f"tool_calls[{i}].args must be an object, "
                    f"got {call['args']!r}")
        if "reason" in call \
                and not isinstance(call["reason"], str):
            return (f"tool_calls[{i}].reason must be a string, "
                    f"got {call['reason']!r}")
    return ""


def _mock_keyword_calls(text: str):
    """Demo stub ONLY. Keyword matching is not an agent; every
    receipt produced through here is labelled mock_agent. All
    matched keywords produce calls and are named in the response
    (increment 41: a second keyword used to be silently dropped).
    Returns (calls, matched_keyword_labels)."""
    lowered = text.lower()
    calls, matched = [], []
    if "极简" in text or "minimal" in lowered:
        matched.append("minimal")
        calls.append({"tool": "switch_style_preset",
                      "args": {"preset_id": "ando_concrete"},
                      "reason": "MOCK keyword match (demo stub)"})
    if "百叶" in text or "louver" in lowered:
        matched.append("louver")
        calls.append({"tool": "patch_style_dna",
                      "args": {"patch": [{"op": "replace",
                                          "path": "/wall_reveal_depth_m",
                                          "value": 0.35}]},
                      "reason": "MOCK keyword match (demo stub)"})
    return calls, matched

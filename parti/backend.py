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
from dataclasses import dataclass, field

from .tools import (PATCHABLE_PATHS, PROTOCOL_VERSION, ToolSession,
                    _dna_to_dict, execute_tool)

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


class Backend:
    """Envelope-in, envelope-out state machine. Transport (HTTP
    first, WebSocket signalling later) is a wrapper, not the design."""

    def __init__(self, allow_mock_agent: bool = False):
        self.sessions = {}
        self.allow_mock_agent = allow_mock_agent

    def register_session(self, session_id: str,
                         tool_session: ToolSession) -> None:
        if session_id in self.sessions:
            raise ValueError(f"session {session_id!r} already exists")
        state = _SessionState(tool_session=tool_session)
        state.snapshots.append((tool_session.state_version,
                                copy.deepcopy(tool_session.dna)))
        self.sessions[session_id] = state

    # -- envelope handling -------------------------------------------
    def handle(self, msg: dict) -> dict:
        action = msg.get("action", "")
        payload = msg.get("payload") or {}
        session_id = payload.get("session_id", "")
        # Unknown protocol_version is rejected by name, not guessed
        # at (docs/ws-protocol.md). Absent means pre-freeze caller;
        # the response still stamps the current version.
        version = msg.get("protocol_version")
        base = {"msg_id": msg.get("msg_id", ""), "type": "RESPONSE",
                "action": action,
                "protocol_version": PROTOCOL_VERSION}
        if version is not None and version != PROTOCOL_VERSION:
            return {**base, "payload": {
                "status": "rejected",
                "detail": f"unknown protocol_version {version!r}; "
                          f"this backend speaks "
                          f"{PROTOCOL_VERSION!r}"}}
        if action not in ("init_session", "user_directive",
                          "sync_rollback", "critique_views_ready"):
            return {**base, "payload": {
                "status": "rejected",
                "detail": f"unknown action {action!r}"}}
        state = self.sessions.get(session_id)
        if state is None:
            return {**base, "payload": {
                "status": "rejected",
                "detail": f"unknown session {session_id!r}; "
                          "register/init first (no implicit session)"}}
        handler = getattr(self, f"_do_{action}")
        return {**base, "payload": handler(state, payload)}

    def _do_init_session(self, state, payload):
        ts = state.tool_session
        return {"status": "applied", "state_version": ts.state_version,
                "style_id": ts.dna.id}

    def _do_critique_views_ready(self, state, payload):
        # UE capture does not exist yet; say so instead of pretending
        # views were reviewed.
        return {"status": "capability_gap",
                "detail": "critique capture is UE-side and unbuilt; "
                          "no views were reviewed",
                "state_version": state.tool_session.state_version}

    def _do_sync_rollback(self, state, payload):
        target = payload.get("state_version")
        for version, dna in state.snapshots:
            if version == target:
                ts = state.tool_session
                ts.dna = copy.deepcopy(dna)
                ts.state_version = version
                return {"status": "applied", "state_version": version,
                        "style_id": ts.dna.id}
        return {"status": "rejected",
                "detail": f"state_version {target!r} not in history "
                          f"(evicted: {state.evicted_versions})"}

    def _do_user_directive(self, state, payload):
        ts = state.tool_session
        calls = payload.get("tool_calls")
        mock = False
        if calls is None:
            if not self.allow_mock_agent:
                return {"status": "rejected",
                        "detail": "user_directive needs explicit "
                                  "tool_calls; keyword mock agent is "
                                  "disabled (enable explicitly for "
                                  "demos, receipts stay labelled)"}
            calls = _mock_keyword_calls(payload.get("text", ""))
            mock = True
            if not calls:
                return {"status": "rejected", "mock_agent": True,
                        "detail": "mock agent matched no keyword; "
                                  "this is a demo stub, not an agent"}
        before = _dna_to_dict(ts.dna)
        receipts = []
        for call in calls:
            r = execute_tool(ts, call.get("tool", ""),
                             call.get("args") or {},
                             reason=call.get("reason", ""))
            receipts.append({"tool": r.tool, "status": r.status,
                             "detail": r.detail,
                             "state_version": r.state_version})
            if r.status == "applied":
                self._snapshot(state)
        return {"status": "applied" if any(
                    r["status"] == "applied" for r in receipts)
                else "rejected",
                "mock_agent": mock,
                "receipts": receipts,
                "style_patch": style_patch_diff(before,
                                                _dna_to_dict(ts.dna)),
                "state_version": ts.state_version}

    def _snapshot(self, state):
        ts = state.tool_session
        state.snapshots.append((ts.state_version,
                                copy.deepcopy(ts.dna)))
        while len(state.snapshots) > HISTORY_LIMIT:
            evicted, _ = state.snapshots.pop(0)
            state.evicted_versions.append(evicted)


def _mock_keyword_calls(text: str) -> list:
    """Demo stub ONLY. Keyword matching is not an agent; every
    receipt produced through here is labelled mock_agent."""
    if "极简" in text or "minimal" in text.lower():
        return [{"tool": "switch_style_preset",
                 "args": {"preset_id": "ando_concrete"},
                 "reason": "MOCK keyword match (demo stub)"}]
    if "百叶" in text or "louver" in text.lower():
        return [{"tool": "patch_style_dna",
                 "args": {"patch": [{"op": "replace",
                                     "path": "/wall_reveal_depth_m",
                                     "value": 0.35}]},
                 "reason": "MOCK keyword match (demo stub)"}]
    return []

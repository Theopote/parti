"""Unified session-table lifecycle (architecture queue P2-3).

Increment 197, first step: ``Backend`` (tool sessions, explicit
registration, duplicate ids rejected by name) and the HTTP layer's
architect sessions (implicit get-or-create on first use) each kept
their own dict plus their own lock discipline, and neither table
had any bound on how many sessions could accumulate -- every new
``session_id`` a client invented lived for the life of the process,
snapshots and all. ``SessionManager`` is now the single owner of
the table mechanics both sides share: lookup/creation under one
lock, duplicate registration rejected by name, and a named cap on
table size.

Deliberate non-goals, stated so they are not read as done:

- The two session *kinds* are not merged. A backend tool session
  and an architect design session hold different state and keep
  different creation semantics (explicit register vs implicit
  get-or-create); this module unifies the lifecycle mechanics,
  not the state. Whether one ``session_id`` should denote one
  combined session is a product decision, not taken here.
- Hitting the cap rejects the *new* session by name; it never
  evicts a live session. Silent eviction would drop another
  panel's locks/history without a receipt, which is exactly the
  failure mode the per-session snapshot caps already refuse
  (evictions there are named in the design receipt).
- Per-session work still serializes on each session's own lock
  (increment 184); this lock guards only the table, so a design
  in one session never blocks another session or /health.
"""
from __future__ import annotations

import threading
from typing import Callable, Generic, Optional, TypeVar

T = TypeVar("T")

# Generous for a single-editor local backend (the panel uses one
# session id; tests use a handful) while still bounding a client
# that invents ids in a loop. Each architect session can hold up
# to MAX_SNAPSHOTS design snapshots, so an unbounded table is an
# unbounded memory claim.
MAX_SESSIONS = 256


class SessionManager(Generic[T]):
    """One session table: locked lookup/creation, named cap.

    ``table`` may be supplied to adopt an existing dict as the
    backing store (the HTTP layer's ``architect_sessions``
    parameter and ``Backend.sessions`` readers keep seeing the
    same live dict); otherwise a fresh dict is created.
    """

    def __init__(self, table: Optional[dict[str, T]] = None,
                 max_sessions: int = MAX_SESSIONS,
                 kind: str = "session"):
        if max_sessions < 1:
            raise ValueError(
                f"max_sessions must be >= 1, got {max_sessions!r}")
        self.table: dict[str, T] = table if table is not None else {}
        self.max_sessions = max_sessions
        self.kind = kind
        self._lock = threading.RLock()

    def _check_capacity_for_new(self, session_id: str) -> None:
        # Caller holds the lock and has established the id is new.
        if len(self.table) >= self.max_sessions:
            raise ValueError(
                f"{self.kind} table is full "
                f"({self.max_sessions} sessions); refusing new "
                f"session {session_id!r} by name instead of "
                f"evicting a live session silently")

    def get_or_create(self, session_id: str,
                      factory: Callable[[], T]) -> T:
        """Return the existing session or create it atomically.

        The factory runs under the table lock: construction must
        be cheap and must not call back into this manager (the
        lock is re-entrant, but a slow factory would stall every
        other session's first use). ArchitectSession construction
        is plain field initialization.
        """
        with self._lock:
            sess = self.table.get(session_id)
            if sess is None:
                self._check_capacity_for_new(session_id)
                sess = factory()
                self.table[session_id] = sess
            return sess

    def register(self, session_id: str, value: T) -> None:
        """Insert a pre-built session; duplicates rejected by name
        (wording preserved from Backend.register_session)."""
        with self._lock:
            if session_id in self.table:
                raise ValueError(
                    f"session {session_id!r} already exists")
            self._check_capacity_for_new(session_id)
            self.table[session_id] = value

    def restore(self, session_id: str, value: T, *,
                replace_existing: bool) -> str:
        """Insert a restored session atomically (increment 219).

        Returns ``"inserted"``, ``"replaced"`` or
        ``"exists_rejected"``. An existing live session is
        never overwritten unless the caller explicitly opted
        into replacement -- restoring a saved document over a
        session someone is still designing in would silently
        drop its locks and history. The check and the insert
        share the table lock, so two concurrent restores of
        the same id cannot both report ``"inserted"``.
        """
        with self._lock:
            exists = session_id in self.table
            if exists and not replace_existing:
                return "exists_rejected"
            if not exists:
                self._check_capacity_for_new(session_id)
            self.table[session_id] = value
            return "replaced" if exists else "inserted"

    def get(self, session_id: str) -> Optional[T]:
        with self._lock:
            return self.table.get(session_id)

    def __contains__(self, session_id: str) -> bool:
        with self._lock:
            return session_id in self.table

    def __len__(self) -> int:
        with self._lock:
            return len(self.table)

    def ids(self) -> list[str]:
        with self._lock:
            return list(self.table)

"""Increment 197 (architecture queue P2-3, first step): one
SessionManager owns both session tables' lifecycle.

Before this increment Backend (tool sessions) and the HTTP layer
(architect sessions) each kept their own dict and lock discipline,
and neither table was bounded: every invented session_id lived
for the life of the process with its snapshots. These tests pin
the shared mechanics -- atomic get-or-create, duplicate
registration rejected by name with the old wording, a named cap
that refuses new sessions instead of evicting live ones -- and
that both call sites actually route through the manager while
keeping their different creation semantics.
"""
import threading
import unittest

from parti.backend import Backend
from parti.examples import house
from parti.ir import BuildingPlan
from parti.session_manager import MAX_SESSIONS, SessionManager
from parti.solver import solve
from parti.tools import ToolSession


def _tool_session():
    prog = house()
    return ToolSession(plan=BuildingPlan(program=prog,
                                         plan=solve(prog)))


class TestSessionManagerMechanics(unittest.TestCase):
    def test_get_or_create_returns_same_object(self):
        mgr = SessionManager()
        made = []
        a = mgr.get_or_create("s1", lambda: made.append(1) or object())
        b = mgr.get_or_create("s1", lambda: made.append(2) or object())
        self.assertIs(a, b)
        self.assertEqual(made, [1])  # factory runs once
        self.assertEqual(mgr.ids(), ["s1"])
        self.assertIn("s1", mgr)
        self.assertIs(mgr.get("s1"), a)
        self.assertIsNone(mgr.get("nope"))

    def test_concurrent_get_or_create_one_object(self):
        mgr = SessionManager()
        n = 16
        barrier = threading.Barrier(n)
        results, errors = [], []

        def run():
            try:
                barrier.wait(timeout=30)
                results.append(mgr.get_or_create("race", object))
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)

        threads = [threading.Thread(target=run) for _ in range(n)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=60)
        self.assertEqual(errors, [])
        self.assertEqual(len({id(r) for r in results}), 1)
        self.assertEqual(len(mgr), 1)

    def test_register_duplicate_rejected_by_name_old_wording(self):
        mgr = SessionManager()
        mgr.register("s1", object())
        with self.assertRaises(ValueError) as ctx:
            mgr.register("s1", object())
        self.assertEqual(str(ctx.exception),
                         "session 's1' already exists")

    def test_cap_refuses_new_by_name_never_evicts(self):
        mgr = SessionManager(max_sessions=2, kind="architect session")
        a = mgr.get_or_create("a", object)
        mgr.get_or_create("b", object)
        with self.assertRaises(ValueError) as ctx:
            mgr.get_or_create("c", object)
        self.assertIn("architect session table is full",
                      str(ctx.exception))
        self.assertIn("'c'", str(ctx.exception))
        self.assertIn("instead of evicting", str(ctx.exception))
        # Live sessions untouched and still reachable at the cap;
        # re-using an existing id is not a new session.
        self.assertIs(mgr.get_or_create("a", object), a)
        self.assertEqual(mgr.ids(), ["a", "b"])
        with self.assertRaises(ValueError):
            mgr.register("c", object())

    def test_adopted_dict_is_live_backing_store(self):
        backing = {}
        mgr = SessionManager(backing)
        mgr.get_or_create("s1", object)
        self.assertEqual(list(backing), ["s1"])

    def test_invalid_cap_rejected(self):
        with self.assertRaises(ValueError):
            SessionManager(max_sessions=0)

    def test_default_cap_is_named_constant(self):
        self.assertEqual(SessionManager().max_sessions, MAX_SESSIONS)
        self.assertGreaterEqual(MAX_SESSIONS, 64)


class TestBothTablesRouteThroughManager(unittest.TestCase):
    def test_backend_sessions_property_is_live_table(self):
        backend = Backend()
        backend.register_session("s1", _tool_session())
        self.assertEqual(list(backend.sessions), ["s1"])
        self.assertIs(backend.sessions,
                      backend._session_manager.table)
        with self.assertRaises(ValueError) as ctx:
            backend.register_session("s1", _tool_session())
        self.assertEqual(str(ctx.exception),
                         "session 's1' already exists")

    def test_server_uses_session_manager_not_own_lock(self):
        # Source pin: the closure table+lock from increment 184
        # must not creep back beside the manager (two tables for
        # one kind of session is the P2-3 defect itself).
        import inspect

        from parti import server
        src = inspect.getsource(server.make_handler)
        self.assertIn("SessionManager(", src)
        self.assertIn("get_or_create", src)
        self.assertNotIn("sessions_lock", src)


if __name__ == "__main__":
    unittest.main()

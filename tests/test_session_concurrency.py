"""Increment 184 (architecture queue P1-1): concurrent handler
threads must not corrupt session state.

The local backend is a ThreadingHTTPServer. Before this
increment the session table creation raced (two threads could
each create a session for one id, one silently overwriting the
other's locks/history) and ArchitectSession version/snapshot/
lock mutation was unsynchronized. These tests pin: same-session
designs serialize with unique monotonic versions, first-use
creation yields exactly one session, different sessions do not
block each other, and Backend registration is exactly-once.
"""
import json
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

from parti.architect_agent import ArchitectSession, DesignBrief
from parti.backend import Backend
from parti.server import make_handler
from parti.examples import house
from parti.ir import BuildingPlan
from parti.solver import solve
from parti.tools import ToolSession


def _brief():
    return DesignBrief(prompt="24x20米两层新中式合院别墅",
                       use_llm=False)


class TestArchitectSessionConcurrency(unittest.TestCase):
    def test_concurrent_designs_same_session_unique_versions(self):
        sess = ArchitectSession("conc-design")
        n = 6
        barrier = threading.Barrier(n)
        versions, errors = [], []

        def run():
            try:
                barrier.wait(timeout=30)
                versions.append(sess.design(_brief()).version)
            except Exception as exc:  # noqa: BLE001 - reported below
                errors.append(exc)

        threads = [threading.Thread(target=run) for _ in range(n)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=180)
        self.assertEqual(errors, [])
        # Serialized: every design got its own version, none lost
        # or duplicated by interleaved version increments.
        self.assertEqual(sorted(versions), list(range(1, n + 1)))
        self.assertEqual(sess.version, n)
        self.assertEqual(
            sorted(s.version for s in sess.snapshots),
            list(range(1, n + 1)))

    def test_concurrent_lock_unlock_and_design(self):
        sess = ArchitectSession("conc-mix")
        sess.design(_brief())
        errors = []

        def locker(i):
            try:
                for _ in range(20):
                    sess.lock(f"el-{i}", "style", "classical")
                    sess.unlock(f"el-{i}")
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)

        def designer():
            try:
                sess.design(_brief())
                sess.rollback(1)
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)

        threads = ([threading.Thread(target=locker, args=(i,))
                    for i in range(4)]
                   + [threading.Thread(target=designer)])
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=180)
        self.assertEqual(errors, [])
        # design_log events are whole dicts, never torn writes.
        for event in sess.design_log:
            self.assertIn("event", event)

    def test_other_session_not_blocked_by_held_session(self):
        # Per-session lock, not a global one: holding session A's
        # lock must not stall session B (health/other panels).
        a = ArchitectSession("conc-a")
        b = ArchitectSession("conc-b")
        a._lock.acquire()
        try:
            done = []
            t = threading.Thread(
                target=lambda: done.append(b.design(_brief()).version))
            t.start()
            t.join(timeout=120)
            self.assertFalse(t.is_alive(),
                             "session B blocked behind session A")
            self.assertEqual(done, [1])
        finally:
            a._lock.release()


class TestSessionTableCreationRace(unittest.TestCase):
    def test_concurrent_first_use_creates_one_session(self):
        sessions = {}
        handler = make_handler(Backend(), architect_sessions=sessions)
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        port = httpd.server_address[1]
        serve = threading.Thread(target=httpd.serve_forever,
                                 daemon=True)
        serve.start()
        n = 8
        barrier = threading.Barrier(n)
        codes, errors = [], []

        def run(i):
            try:
                barrier.wait(timeout=30)
                body = json.dumps({
                    "session_id": "race-session",
                    "element_id": f"el-{i}",
                    "kind": "style",
                    "pinned_value": "classical",
                }).encode("utf-8")
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/v1/session/lock",
                    data=body,
                    headers={"Content-Type": "application/json"},
                    method="POST")
                with urllib.request.urlopen(req, timeout=30) as resp:
                    codes.append(resp.status)
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)

        try:
            threads = [threading.Thread(target=run, args=(i,))
                       for i in range(n)]
            for t in threads:
                t.start()
            for t in threads:
                t.join(timeout=60)
        finally:
            httpd.shutdown()
            httpd.server_close()
        self.assertEqual(errors, [])
        self.assertEqual(sorted(codes), [200] * n)
        # Exactly one session object, and no lock was lost to an
        # overwritten twin session.
        self.assertEqual(list(sessions), ["race-session"])
        self.assertEqual(sorted(sessions["race-session"].locks),
                         [f"el-{i}" for i in range(n)])


class TestBackendConcurrency(unittest.TestCase):
    def test_concurrent_register_same_id_exactly_once(self):
        backend = Backend()
        n = 8
        barrier = threading.Barrier(n)
        outcomes = []

        def run():
            barrier.wait(timeout=30)
            try:
                prog = house()
                backend.register_session(
                    "s1", ToolSession(plan=BuildingPlan(
                        program=prog, plan=solve(prog))))
                outcomes.append("registered")
            except ValueError:
                outcomes.append("rejected_named")

        threads = [threading.Thread(target=run) for _ in range(n)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=60)
        self.assertEqual(outcomes.count("registered"), 1)
        self.assertEqual(outcomes.count("rejected_named"), n - 1)
        self.assertEqual(list(backend.sessions), ["s1"])


if __name__ == "__main__":
    unittest.main()

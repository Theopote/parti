"""ArchitectSession state container extraction (increment 218).

Mlin's 2026-12-31 queue, third item: extract the state container
first, behaviour unchanged. All mutable session state now lives in
``ArchitectSessionState`` (``session.state``); ``ArchitectSession``
keeps the behaviour and delegates every state attribute, so reads
and writes through either surface hit the same container. The
instance RLock stays on the session -- it guards method execution,
it is not design state.
"""
import dataclasses
import unittest

from parti.architect_agent import (ArchitectSession,
                                   ArchitectSessionState, DesignBrief)


class SessionStateContainerTests(unittest.TestCase):
    def test_defaults_live_in_state_and_mirror_on_session(self):
        s = ArchitectSession("s1")
        self.assertIsInstance(s.state, ArchitectSessionState)
        self.assertEqual(s.state.session_id, "s1")
        self.assertEqual(s.session_id, "s1")
        self.assertEqual(s.state.version, 0)
        self.assertEqual(s.version, 0)
        self.assertEqual(s.locks, {})
        self.assertEqual(s.snapshots, [])
        self.assertEqual(s.design_log, [])
        self.assertEqual(s.evicted_versions, [])
        self.assertIsNone(s._last_proposal_context)
        self.assertIsNone(s._last_candidate_comparison)
        self.assertIsNone(s._last_candidate_source_version)

    def test_writes_through_either_surface_hit_one_container(self):
        s = ArchitectSession("s2")
        # Session surface (including the private carry fields tests
        # and pipeline stages seed directly).
        s.version = 7
        s._last_candidate_comparison = {"selected": "a"}
        s._last_candidate_source_version = 3
        s._last_proposal_context = {"ctx": 1}
        self.assertEqual(s.state.version, 7)
        self.assertEqual(s.state.last_candidate_comparison,
                         {"selected": "a"})
        self.assertEqual(s.state.last_candidate_source_version, 3)
        self.assertEqual(s.state.last_proposal_context, {"ctx": 1})
        # State surface reads back through the session.
        s.state.version = 8
        s.state.evicted_versions.append(2)
        self.assertEqual(s.version, 8)
        self.assertEqual(s.evicted_versions, [2])
        # Mutable containers are the same objects, not copies.
        self.assertIs(s.locks, s.state.locks)
        self.assertIs(s.snapshots, s.state.snapshots)
        self.assertIs(s.design_log, s.state.design_log)

    def test_mutable_defaults_are_not_shared_between_sessions(self):
        a = ArchitectSession("a")
        b = ArchitectSession("b")
        a.lock("style_id", "style", "classical")
        a.design_log.append({"event": "probe"})
        self.assertEqual(b.locks, {})
        self.assertEqual(b.design_log, [])
        self.assertIsNot(a.state, b.state)

    def test_design_and_lock_mutate_the_state_container(self):
        s = ArchitectSession("s3")
        s.lock("style_id", "style", "neo_chinese")
        result = s.design(DesignBrief(
            prompt="24x20米两层新中式合院别墅", use_llm=False))
        self.assertEqual(result.version, 1)
        self.assertEqual(s.state.version, 1)
        self.assertEqual(len(s.state.snapshots), 1)
        self.assertEqual(s.state.snapshots[0].version, 1)
        self.assertIn("style_id", s.state.locks)
        events = [e["event"] for e in s.state.design_log]
        self.assertEqual(events, ["lock", "design"])

    def test_state_fields_named_and_lock_stays_on_session(self):
        names = [f.name for f in dataclasses.fields(
            ArchitectSessionState)]
        self.assertEqual(names, [
            "session_id", "version", "locks", "snapshots",
            "design_log", "evicted_versions",
            "last_proposal_context", "last_candidate_comparison",
            "last_candidate_source_version",
        ])
        s = ArchitectSession("s4")
        self.assertFalse(hasattr(s.state, "_lock"))
        # The RLock still serializes session methods (increment 184).
        self.assertTrue(hasattr(s._lock, "acquire"))


if __name__ == "__main__":
    unittest.main()

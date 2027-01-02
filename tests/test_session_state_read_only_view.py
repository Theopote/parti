"""Read-only session state view (increment 251).

Mlin's residual from the state-container extraction (218/221):
the container has one named home, but outsiders could still
reach the live mutable fields through ``session.state`` and
mutate them bypassing the session lock and its design log.
``ArchitectSession.state_view()`` is the supported outside read
surface -- a frozen, detached snapshot taken under the lock --
and a source scan pins that no module outside the session's own
working surface touches ``.state`` at all.
"""
import dataclasses
import pathlib
import re
import unittest

from parti.architect_agent import (ArchitectSession,
                                   ArchitectSessionStateView,
                                   DesignBrief)


def _designed_session():
    s = ArchitectSession("view-1")
    s.lock("style_id", "style", "neo_chinese")
    s.design(DesignBrief(
        prompt="24x20米两层新中式合院别墅", use_llm=False))
    s._last_proposal_context = {"focus": ["roof"], "round": 1}
    return s


class ReadOnlyViewTests(unittest.TestCase):
    def test_view_mirrors_state_values(self):
        s = _designed_session()
        view = s.state_view()
        self.assertIsInstance(view, ArchitectSessionStateView)
        self.assertEqual(view.session_id, "view-1")
        self.assertEqual(view.version, 1)
        self.assertEqual(view.locks["style_id"].pinned_value,
                         "neo_chinese")
        self.assertEqual(len(view.snapshots), 1)
        self.assertEqual(view.snapshots[0].version, 1)
        self.assertEqual(
            [e["event"] for e in view.design_log],
            ["lock", "design"])
        self.assertEqual(view.evicted_versions, ())
        self.assertEqual(view.last_proposal_context["round"], 1)
        self.assertEqual(view.last_proposal_context["focus"],
                         ("roof",))

    def test_view_containers_reject_mutation(self):
        view = _designed_session().state_view()
        with self.assertRaises(dataclasses.FrozenInstanceError):
            view.version = 99
        with self.assertRaises(TypeError):
            view.locks["style_id"] = None
        with self.assertRaises(TypeError):
            view.design_log[0]["event"] = "forged"
        with self.assertRaises(TypeError):
            view.last_proposal_context["round"] = 2
        with self.assertRaises(AttributeError):
            view.snapshots.append(None)
        with self.assertRaises(AttributeError):
            view.evicted_versions.append(1)

    def test_mutating_view_copies_never_reaches_session(self):
        s = _designed_session()
        view = s.state_view()
        # Nested records are detached deep copies: editing them
        # edits only the view.
        view.locks["style_id"].pinned_value = "classical"
        view.snapshots[0].decision.style_id = "classical"
        view.snapshots[0].metrics_summary["forged"] = True
        fresh = s.state_view()
        self.assertEqual(fresh.locks["style_id"].pinned_value,
                         "neo_chinese")
        self.assertNotEqual(fresh.snapshots[0].decision.style_id,
                            "classical")
        self.assertNotIn("forged",
                         fresh.snapshots[0].metrics_summary)
        self.assertEqual(s.version, 1)

    def test_view_is_snapshot_not_live_window(self):
        s = _designed_session()
        view = s.state_view()
        # The seeded context is a shape probe, not a real
        # proposal context; clear it before designing again.
        s._last_proposal_context = None
        s.lock("typology", "typology", "house")
        s.design(DesignBrief(
            prompt="24x20米两层新中式合院别墅", use_llm=False))
        self.assertEqual(view.version, 1)
        self.assertNotIn("typology", view.locks)
        self.assertEqual(len(view.snapshots), 1)
        self.assertEqual(s.state_view().version, 2)

    def test_no_module_outside_session_touches_dot_state(self):
        # The view only helps if outsiders actually use it: pin
        # that no parti module other than the session's own
        # working surface (architect_agent) and the state module
        # itself reaches through ``.state``. (backend.py's
        # ``state`` is its own _SessionState, a different object;
        # the scan targets attribute access ``.state`` followed
        # by a field, which backend does not do.)
        root = pathlib.Path(__file__).resolve().parent.parent
        offenders = []
        for path in sorted((root / "parti").rglob("*.py")):
            if path.name in ("architect_agent.py",
                             "session_state.py"):
                continue
            text = path.read_text(encoding="utf-8")
            for match in re.finditer(r"\.state\.\w+", text):
                offenders.append(
                    f"{path.name}: {match.group(0)}")
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()

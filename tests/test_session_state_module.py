"""Session state submodule extraction (increment 221).

The state layer -- PartiDecision, LockedElement, DesignSnapshot,
ArchitectSessionState and its strict JSON export/restore -- moved
verbatim from parti.architect_agent to parti.session_state.
architect_agent re-exports the same classes, so existing imports
keep working; the dependency is one-way (session_state never
imports architect_agent), so the state document can be validated
without pulling in the design pipeline. Behaviour is unchanged:
schema tag, strict restore and the snapshot cap are the same.
"""
import ast
import pathlib
import unittest
from unittest import mock

import parti
import parti.architect_agent as agent
import parti.session_state as state_module
from parti.session_state import (MAX_SNAPSHOTS, SESSION_STATE_SCHEMA,
                                 ArchitectSessionState, DesignSnapshot,
                                 LockedElement, PartiDecision)

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _decision():
    return PartiDecision(
        source="rule_planner", rationale="test",
        example_program="house", typology="u_courtyard",
        style_id="neo_chinese", is_masterplan=False,
        masterplan_layout="courtyard_complex",
        site_width_m=24.0, site_depth_m=20.0, max_floors=2)


def _state_with_snapshot():
    decision = _decision()
    decision.add_capability_gap("gap_code", "named gap")
    return ArchitectSessionState(
        session_id="s221", version=1,
        locks={"style_id": LockedElement(
            element_id="style_id", kind="style",
            pinned_value="neo_chinese")},
        snapshots=[DesignSnapshot(
            version=1, prompt="合院别墅", decision=decision,
            metrics_summary={"floors": 2}, degradation_count=0)],
        design_log=[{"event": "lock", "element_id": "style_id"}])


class SessionStateModuleTests(unittest.TestCase):
    def test_reexports_are_the_same_classes(self):
        for name in ("PartiDecision", "LockedElement",
                     "DesignSnapshot", "ArchitectSessionState"):
            self.assertIs(getattr(agent, name),
                          getattr(state_module, name), name)
            self.assertIs(getattr(parti, name),
                          getattr(state_module, name), name)
        self.assertEqual(agent.SESSION_STATE_SCHEMA,
                         SESSION_STATE_SCHEMA)
        self.assertEqual(
            SESSION_STATE_SCHEMA,
            "parti-architect-session-state/v1")

    def test_session_state_does_not_import_architect_agent(self):
        tree = ast.parse(
            (ROOT / "parti" / "session_state.py").read_text(
                encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                imported.add(node.module or "")
            elif isinstance(node, ast.Import):
                imported.update(a.name for a in node.names)
        self.assertNotIn("architect_agent", imported)
        self.assertNotIn("parti.architect_agent", imported)

    def test_roundtrip_through_new_module(self):
        state = _state_with_snapshot()
        doc = state.to_dict()
        self.assertEqual(doc["schema"], SESSION_STATE_SCHEMA)
        restored = ArchitectSessionState.from_dict(doc)
        self.assertEqual(restored.session_id, "s221")
        self.assertEqual(
            restored.locks["style_id"].pinned_value,
            "neo_chinese")
        snap = restored.snapshots[0]
        self.assertEqual(snap.decision.style_id, "neo_chinese")
        self.assertEqual(snap.decision.capability_gaps,
                         ["named gap"])
        self.assertEqual(
            snap.decision.capability_gap_summary()
            ["total_count"], 1)

    def test_strict_restore_still_rejects_by_name(self):
        doc = _state_with_snapshot().to_dict()
        doc["api_key"] = "injected"
        with self.assertRaisesRegex(ValueError, "api_key"):
            ArchitectSessionState.from_dict(doc)
        doc = _state_with_snapshot().to_dict()
        doc["schema"] = "parti-architect-session-state/v999"
        with self.assertRaisesRegex(ValueError, "schema"):
            ArchitectSessionState.from_dict(doc)

    def test_snapshot_cap_single_source(self):
        self.assertEqual(MAX_SNAPSHOTS, 50)
        self.assertIs(agent.MAX_SNAPSHOTS, MAX_SNAPSHOTS)
        doc = _state_with_snapshot().to_dict()
        with mock.patch.object(state_module, "MAX_SNAPSHOTS", 0):
            with self.assertRaisesRegex(
                    ValueError, "store cap 0"):
                ArchitectSessionState.from_dict(doc)


if __name__ == "__main__":
    unittest.main()

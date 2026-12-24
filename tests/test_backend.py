import unittest

from parti.backend import Backend, style_patch_diff
from parti.examples import house
from parti.ir import BuildingPlan
from parti.solver import solve
from parti.tools import ToolSession


def make_backend(mock=False):
    prog = house()
    backend = Backend(allow_mock_agent=mock)
    backend.register_session(
        "s1", ToolSession(plan=BuildingPlan(program=prog,
                                            plan=solve(prog))))
    return backend


def msg(action, payload):
    return {"msg_id": "m1", "type": "COMMAND", "action": action,
            "payload": payload}


class TestBackend(unittest.TestCase):
    def test_unknown_session_and_action_named(self):
        b = make_backend()
        r = b.handle(msg("init_session", {"session_id": "nope"}))
        self.assertEqual(r["payload"]["status"], "rejected")
        self.assertIn("unknown session", r["payload"]["detail"])
        r = b.handle(msg("explode", {"session_id": "s1"}))
        self.assertIn("unknown action", r["payload"]["detail"])

    def test_directive_tool_calls_and_rollback(self):
        b = make_backend()
        r = b.handle(msg("user_directive", {
            "session_id": "s1",
            "tool_calls": [{"tool": "switch_style_preset",
                            "args": {"preset_id": "neo_chinese"},
                            "reason": "user asked"}]}))
        self.assertEqual(r["payload"]["status"], "applied")
        self.assertFalse(r["payload"]["mock_agent"])
        self.assertEqual(r["payload"]["state_version"], 1)
        r = b.handle(msg("sync_rollback",
                         {"session_id": "s1", "state_version": 0}))
        self.assertEqual(r["payload"]["status"], "applied")
        self.assertEqual(r["payload"]["style_id"], "plain")
        r = b.handle(msg("sync_rollback",
                         {"session_id": "s1", "state_version": 99}))
        self.assertEqual(r["payload"]["status"], "rejected")

    def test_mock_agent_off_by_default_and_labelled_when_on(self):
        b = make_backend(mock=False)
        r = b.handle(msg("user_directive",
                         {"session_id": "s1", "text": "极简一点"}))
        self.assertEqual(r["payload"]["status"], "rejected")
        b2 = make_backend(mock=True)
        r = b2.handle(msg("user_directive",
                          {"session_id": "s1", "text": "极简一点"}))
        self.assertTrue(r["payload"]["mock_agent"])
        self.assertEqual(r["payload"]["status"], "applied")

    def test_critique_gap_speaks(self):
        b = make_backend()
        r = b.handle(msg("critique_views_ready", {"session_id": "s1"}))
        self.assertEqual(r["payload"]["status"], "capability_gap")

    def test_style_patch_diff_whitelist_only(self):
        ops = style_patch_diff(
            {"window_ratio_target": 0.25, "id": "plain"},
            {"window_ratio_target": 0.4, "id": "neo_chinese"})
        self.assertEqual(ops, [{"op": "replace",
                                "path": "/window_ratio_target",
                                "value": 0.4}])


if __name__ == "__main__":
    unittest.main()

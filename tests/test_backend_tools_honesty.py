"""Increment 41: backend + tools boundary honesty.

Every case here was a live silent failure or an unhandled crash
with no receipt before this increment (probed 2026-12-25):
unknown args/fields ignored, wrong-typed numerics crashing,
bool-as-number, patch ops missing value / duplicated paths,
anchor ``applied`` but stored nowhere with any kind accepted,
non-object envelopes crashing handle(), empty tool_calls
rejected without a reason, partial success hidden under
``applied``, non-whitelisted style changes leaving the client
silently diverged, rollback reusing state versions so a later
rollback restored the stale branch, snapshot eviction surfacing
only on a later rollback, and the mock agent dropping a second
matched keyword.
"""
import math
import unittest

from parti.backend import Backend, HISTORY_LIMIT
from parti.examples import house
from parti.ir import BuildingPlan
from parti.skeleton import derive_skeleton
from parti.solver import solve
from parti.tools import ToolSession, execute_tool


def session():
    prog = house()
    return ToolSession(plan=BuildingPlan(program=prog,
                                         plan=solve(prog)))


def backend(mock=False):
    b = Backend(allow_mock_agent=mock)
    b.register_session("s1", session())
    return b


def msg(action, payload, **extra):
    return {"msg_id": "m1", "type": "COMMAND", "action": action,
            "payload": payload, **extra}


def directive(calls):
    return msg("user_directive",
               {"session_id": "s1", "tool_calls": calls})


SWITCH = {"tool": "switch_style_preset",
          "args": {"preset_id": "neo_chinese"}, "reason": "x"}


class TestToolBoundary(unittest.TestCase):
    def test_unknown_arg_named_not_ignored(self):
        r = execute_tool(session(), "query_site_context",
                         {"bogus": 1}, reason="x")
        self.assertEqual(r.status, "rejected")
        self.assertIn("unknown arg 'bogus'", r.detail)

    def test_wrong_typed_numerics_rejected_not_crash(self):
        s = session()
        seg = derive_skeleton(s.plan).envelope_segments[0]
        for name, args in (
                ("place_semantic_anchor",
                 {"segment_id": seg.id, "kind": "entrance",
                  "u_position": "mid"}),
                ("update_level_heights",
                 {"level": 1, "height_m": "tall"}),
                ("blend_style_dna",
                 {"preset_a": "plain", "preset_b": "neo_chinese",
                  "t": True}),
                ("blend_style_dna",
                 {"preset_a": "plain", "preset_b": "neo_chinese",
                  "t": math.nan}),
                ("switch_style_preset", {"preset_id": ["x"]}),
                ("modify_structural_grid",
                 {"axis": "x", "index": True, "position_m": 1.0})):
            r = execute_tool(s, name, args, reason="x")
            self.assertEqual(r.status, "rejected", (name, args))
        self.assertEqual(s.state_version, 0)

    def test_patch_op_exact_shape_and_no_duplicate_path(self):
        s = session()
        for patch in (
                [{"op": "replace", "path": "/eave_depth_m"}],
                [{"op": "replace", "path": "/eave_depth_m",
                  "value": None}],
                [{"op": "replace", "path": "/eave_depth_m",
                  "value": "deep"}],
                [{"op": "replace", "path": "/eave_depth_m",
                  "value": 0.5, "zzz": 1}],
                [{"op": "replace", "path": "/eave_depth_m",
                  "value": 0.5},
                 {"op": "replace", "path": "/eave_depth_m",
                  "value": 0.7}]):
            r = execute_tool(s, "patch_style_dna",
                             {"patch": patch}, reason="x")
            self.assertEqual(r.status, "rejected", patch)
        self.assertEqual(s.state_version, 0)

    def test_anchor_kind_whitelist_and_really_stored(self):
        s = session()
        seg = derive_skeleton(s.plan).envelope_segments[0]
        r = execute_tool(s, "place_semantic_anchor",
                         {"segment_id": seg.id, "kind": "banana",
                          "u_position": 0.5}, reason="x")
        self.assertEqual(r.status, "rejected")
        self.assertIn("unknown anchor kind", r.detail)
        r = execute_tool(s, "place_semantic_anchor",
                         {"segment_id": seg.id, "kind": "entrance",
                          "u_position": 0.5}, reason="x")
        self.assertEqual(r.status, "applied")
        self.assertEqual(s.anchors,
                         [{"segment_id": seg.id, "kind": "entrance",
                           "u_position": 0.5}])
        # Replacing names the previous anchor instead of stacking.
        r = execute_tool(s, "place_semantic_anchor",
                         {"segment_id": seg.id, "kind": "entrance",
                          "u_position": 0.25}, reason="move it")
        self.assertEqual(r.status, "applied")
        self.assertIn("replaced previous", r.detail)
        self.assertEqual(len(s.anchors), 1)
        self.assertEqual(s.anchors[0]["u_position"], 0.25)

    def test_blend_unknown_preset_named(self):
        r = execute_tool(session(), "blend_style_dna",
                         {"preset_a": "plain",
                          "preset_b": "baroque_max", "t": 0.5},
                         reason="x")
        self.assertEqual(r.status, "rejected")
        self.assertIn("preset_b='baroque_max'", r.detail)

    def test_non_string_name_and_reason_rejected(self):
        s = session()
        self.assertEqual(
            execute_tool(s, ["x"], {}, reason="x").status, "rejected")
        self.assertEqual(
            execute_tool(s, "query_site_context", {},
                         reason=42).status, "rejected")
        self.assertEqual(
            execute_tool(s, "query_site_context", 0,
                         reason="x").status, "rejected")


class TestBackendBoundary(unittest.TestCase):
    def test_non_object_envelope_and_payload_named(self):
        b = backend()
        for bad in ([], "hello", 42, None):
            r = b.handle(bad)
            self.assertEqual(r["payload"]["status"], "rejected")
            self.assertIn("envelope must be an object",
                          r["payload"]["detail"])
        r = b.handle(msg("init_session", []))
        self.assertIn("payload must be an object",
                      r["payload"]["detail"])

    def test_unknown_envelope_and_payload_fields_named(self):
        b = backend()
        r = b.handle(msg("init_session", {"session_id": "s1"},
                         surprise=1))
        self.assertIn("unknown envelope field",
                      r["payload"]["detail"])
        r = b.handle(msg("init_session",
                         {"session_id": "s1", "surprise": 1}))
        self.assertIn("unknown payload field",
                      r["payload"]["detail"])
        r = b.handle(msg("init_session", {"session_id": 7}))
        self.assertIn("session_id must be a string",
                      r["payload"]["detail"])

    def test_init_names_that_it_resets_nothing(self):
        r = backend().handle(msg("init_session",
                                 {"session_id": "s1"}))
        self.assertIn("resets nothing", r["payload"]["detail"])

    def test_malformed_tool_calls_rejected_before_any_apply(self):
        b = backend()
        for calls in ({"tool": "x"}, ["x"], [],
                      [SWITCH, {"tool": "x", "surprise": 1}],
                      [{"tool": 7, "reason": "x"}],
                      [{"tool": "query_site_context",
                        "args": [], "reason": "x"}]):
            r = b.handle(directive(calls))
            self.assertEqual(r["payload"]["status"], "rejected",
                             calls)
            self.assertTrue(r["payload"]["detail"])
        # The valid first call in a structurally bad list did not
        # apply behind the rejection.
        self.assertEqual(b.sessions["s1"].tool_session.dna.id,
                         "plain")
        self.assertEqual(
            b.sessions["s1"].tool_session.state_version, 0)

    def test_partial_success_named_partial(self):
        b = backend()
        r = b.handle(directive([
            SWITCH,
            {"tool": "switch_style_preset",
             "args": {"preset_id": "baroque_max"}, "reason": "x"}]))
        self.assertEqual(r["payload"]["status"], "partial")
        self.assertIn("1 applied", r["payload"]["detail"])
        self.assertIn("1 rejected", r["payload"]["detail"])

    def test_non_whitelisted_change_ships_snapshot(self):
        b = backend()
        r = b.handle(directive([SWITCH]))["payload"]
        self.assertEqual(r["status"], "applied")
        self.assertEqual(r["style_id"], "neo_chinese")
        self.assertIn("style_snapshot", r)
        self.assertEqual(r["style_snapshot"]["id"], "neo_chinese")
        self.assertIn("id", r["style_snapshot_reason"])
        # A whitelisted-only patch needs no snapshot.
        r = b.handle(directive([
            {"tool": "patch_style_dna",
             "args": {"patch": [{"op": "replace",
                                 "path": "/eave_depth_m",
                                 "value": 0.9}]},
             "reason": "x"}]))["payload"]
        self.assertNotIn("style_snapshot", r)
        self.assertEqual([o["path"] for o in r["style_patch"]],
                         ["/eave_depth_m"])

    def test_rollback_versions_monotonic_never_reused(self):
        b = backend()
        b.handle(directive([SWITCH]))                    # v1 neo
        r = b.handle(msg("sync_rollback",
                         {"session_id": "s1",
                          "state_version": True}))["payload"]
        self.assertEqual(r["status"], "rejected")        # bool != 1
        r = b.handle(msg("sync_rollback",
                         {"session_id": "s1",
                          "state_version": 0}))["payload"]
        self.assertEqual(r["status"], "applied")
        self.assertEqual(r["restored_from_version"], 0)
        self.assertGreater(r["state_version"], 1)
        self.assertEqual(r["style_id"], "plain")
        b.handle(directive([
            {"tool": "switch_style_preset",
             "args": {"preset_id": "ando_concrete"},
             "reason": "y"}]))
        # Version 1 still means the neo_chinese snapshot, uniquely.
        r = b.handle(msg("sync_rollback",
                         {"session_id": "s1",
                          "state_version": 1}))["payload"]
        self.assertEqual(r["style_id"], "neo_chinese")
        versions = [v for v, _ in b.sessions["s1"].snapshots]
        self.assertEqual(len(versions), len(set(versions)))

    def test_eviction_reported_in_directive_response(self):
        b = backend()
        last = None
        for i in range(HISTORY_LIMIT + 2):
            last = b.handle(directive([
                {"tool": "patch_style_dna",
                 "args": {"patch": [{"op": "replace",
                                     "path": "/eave_depth_m",
                                     "value": 0.3 + i * 0.001}]},
                 "reason": "x"}]))["payload"]
        self.assertIn("evicted_versions", last)
        self.assertTrue(last["evicted_versions"])

    def test_mock_all_keywords_named_and_text_typed(self):
        b = backend(mock=True)
        r = b.handle(msg("user_directive",
                         {"session_id": "s1",
                          "text": "极简一点，再加百叶"}))["payload"]
        self.assertTrue(r["mock_agent"])
        self.assertEqual(r["mock_matched"], ["minimal", "louver"])
        self.assertEqual(len(r["receipts"]), 2)
        r = b.handle(msg("user_directive",
                         {"session_id": "s1", "text": 42}))["payload"]
        self.assertEqual(r["status"], "rejected")
        self.assertIn("text must be a string", r["detail"])

    def test_critique_paths_counted_not_swallowed(self):
        r = backend().handle(msg(
            "critique_views_ready",
            {"session_id": "s1", "paths": ["/tmp/a.png"]}))["payload"]
        self.assertEqual(r["status"], "capability_gap")
        self.assertIn("1 view path(s) received", r["detail"])

    def test_register_session_id_validated(self):
        b = Backend()
        with self.assertRaises(ValueError):
            b.register_session("", session())
        with self.assertRaises(ValueError):
            b.register_session(7, session())


if __name__ == "__main__":
    unittest.main()

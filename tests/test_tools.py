import unittest

from parti.examples import house
from parti.ir import BuildingPlan
from parti.solver import solve
from parti.tools import TOOLS, ToolSession, envelope, execute_tool


def session():
    prog = house()
    return ToolSession(plan=BuildingPlan(program=prog,
                                         plan=solve(prog)))


class TestToolRegistry(unittest.TestCase):
    def test_twelve_tools_three_families(self):
        self.assertEqual(len(TOOLS), 12)
        families = {s.family for s in TOOLS.values()}
        self.assertEqual(families, {"skeleton", "style", "perception"})
        self.assertEqual(
            TOOLS["request_bespoke_genai_asset"].status, "rejected")

    def test_reason_required_and_unknown_tool(self):
        s = session()
        r = execute_tool(s, "query_site_context", {}, reason="")
        self.assertEqual(r.status, "rejected")
        self.assertIn("reason is required", r.detail)
        r = execute_tool(s, "make_it_pretty", {}, reason="vibes")
        self.assertEqual(r.status, "rejected")
        self.assertEqual(s.state_version, 0)

    def test_switch_style_applies_and_versions(self):
        s = session()
        r = execute_tool(s, "switch_style_preset",
                         {"preset_id": "neo_chinese"},
                         reason="user asked for Tang-inspired roof")
        self.assertEqual(r.status, "applied")
        self.assertEqual(s.state_version, 1)
        self.assertEqual(s.dna.id, "neo_chinese")
        self.assertTrue(r.degradations)  # gaps speak
        r = execute_tool(s, "switch_style_preset",
                         {"preset_id": "baroque_max"},
                         reason="try unknown")
        self.assertEqual(r.status, "rejected")
        self.assertEqual(s.state_version, 1)

    def test_patch_whitelist_and_revalidation(self):
        s = session()
        r = execute_tool(s, "patch_style_dna", {"patch": [
            {"op": "replace", "path": "/eave_depth_m", "value": 0.9}]},
            reason="deepen eave for south shading")
        self.assertEqual(r.status, "applied")
        self.assertEqual(s.dna.eave_depth_m, 0.9)
        # non-whitelisted path rejected before patching
        r = execute_tool(s, "patch_style_dna", {"patch": [
            {"op": "replace", "path": "/id", "value": "hacked"}]},
            reason="rename")
        self.assertEqual(r.status, "rejected")
        # whitelisted but out of range: re-validation catches it
        r = execute_tool(s, "patch_style_dna", {"patch": [
            {"op": "replace", "path": "/window_ratio_target",
             "value": 1.5}]}, reason="more glass")
        self.assertEqual(r.status, "rejected")
        self.assertIn("re-validation", r.detail)

    def test_blend_and_boundary(self):
        s = session()
        r = execute_tool(s, "blend_style_dna",
                         {"preset_a": "ando_concrete",
                          "preset_b": "neo_chinese", "t": 0.5},
                         reason="hybrid study")
        self.assertEqual(r.status, "applied")
        self.assertTrue(r.data["blend_notes"])
        r = execute_tool(s, "blend_style_dna",
                         {"preset_a": "ando_concrete",
                          "preset_b": "neo_chinese", "t": 2.0},
                         reason="bad t")
        self.assertEqual(r.status, "rejected")

    def test_genai_asset_rejected_consistently(self):
        s = session()
        r = execute_tool(s, "request_bespoke_genai_asset",
                         {"anchor": "column_capital"},
                         reason="dougong please")
        self.assertEqual(r.status, "rejected")
        self.assertIn("ornament_node", r.detail)

    def test_gap_tools_speak_not_fake(self):
        s = session()
        for name, args in (
                ("modify_structural_grid",
                 {"axis": "x", "index": 1, "position_m": 4.0}),
                ("sculpt_slab_massing",
                 {"operation": "carve_void"}),
                ("capture_critique_views", {})):
            r = execute_tool(s, name, args, reason="probe")
            self.assertEqual(r.status, "capability_gap", name)
            self.assertTrue(r.degradations)
        self.assertEqual(s.state_version, 0)

    def test_perception_tools_answer_from_layers(self):
        s = session()
        r = execute_tool(s, "query_site_context", {},
                         reason="check access")
        self.assertEqual(r.status, "applied")
        self.assertEqual(r.data["access_edge"], "south")
        self.assertIsNone(r.data["best_view_edge"])
        r = execute_tool(s, "run_physical_compliance_check", {},
                         reason="pre-delivery check")
        self.assertEqual(r.status, "applied")
        self.assertIn("not a code-compliance claim", r.detail)

    def test_envelope_contract(self):
        env = envelope("EVENT", "critique_views_ready",
                       {"paths": ["/tmp/view1.png"]},
                       msg_id="m1", timestamp="2026-12-24T00:00:00Z")
        self.assertEqual(env["type"], "EVENT")
        with self.assertRaises(ValueError):
            envelope("SHOUT", "x", {}, msg_id="m", timestamp="t")

    def test_optional_declaration_args_named_not_dropped(self):
        # Increment 239: the wire schema always promised level_id /
        # function / daylight_priority / privacy_level, but the
        # boundary rejected them as unknown args.
        s = session()
        r = execute_tool(
            s, "assign_spatial_zone",
            {"zone_id": "living", "function": "study",
             "daylight_priority": "diffused_only",
             "privacy_level": "private"},
            reason="reading room wants diffuse light")
        self.assertEqual(r.status, "capability_gap")
        self.assertIn("declared function='study' "
                      "(current 'living')", r.detail)
        self.assertIn("declared, not applied", r.detail)
        self.assertEqual(r.data["declared"]["privacy_level"],
                         "private")
        self.assertEqual(r.data["current"]["daylight_priority"],
                         "high")
        r = execute_tool(s, "assign_spatial_zone",
                         {"zone_id": "living"}, reason="probe")
        self.assertIn("no function/daylight/privacy declared",
                      r.detail)
        self.assertEqual(r.data["declared"], {})
        r = execute_tool(
            s, "sculpt_slab_massing",
            {"operation": "carve_void", "level_id": "L2"},
            reason="void over the entry")
        self.assertEqual(r.status, "capability_gap")
        self.assertIn("declared level 'L2'", r.detail)
        self.assertEqual(s.state_version, 0)

    def test_enum_and_level_type_boundary(self):
        # Increment 239: axis/operation enums lived only in the
        # schema; level was string-typed only there too.
        s = session()
        for name, args, needle in (
                ("modify_structural_grid",
                 {"axis": "z", "index": 1, "position_m": 4.0},
                 "unknown axis 'z'"),
                ("sculpt_slab_massing", {"operation": "explode"},
                 "unknown operation 'explode'"),
                ("update_level_heights",
                 {"level": ["L1"], "height_m": 3.0},
                 "arg 'level' must be a string"),
                ("assign_spatial_zone",
                 {"zone_id": "living",
                  "daylight_priority": "blinding"},
                 "unknown daylight_priority 'blinding'"),
                ("assign_spatial_zone",
                 {"zone_id": "living", "privacy_level": "secret"},
                 "unknown privacy_level 'secret'")):
            r = execute_tool(s, name, args, reason="probe")
            self.assertEqual(r.status, "rejected", name)
            self.assertIn(needle, r.detail)
        self.assertEqual(s.state_version, 0)

    def test_design_log_records_every_call(self):
        s = session()
        execute_tool(s, "query_site_context", {}, reason="a")
        execute_tool(s, "nope", {}, reason="b")
        self.assertEqual(len(s.log), 2)
        self.assertEqual([r.reason for r in s.log], ["a", "b"])


if __name__ == "__main__":
    unittest.main()

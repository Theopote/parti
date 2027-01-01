import math
import unittest

from parti.examples import house
from parti.ir import BuildingPlan
from parti.compiler.types import (HybridCompileMetrics,
                                  HybridCompiledScene, ShellFace,
                                  ShellMesh)
from parti.review import (RATING_ANCHORS, RATING_LEVELS,
                          RUBRIC_DIMENSIONS,
                          build_visual_review_prompt,
                          check_oscillation, estimate_review_cost,
                          parse_critique, plan_cameras,
                          validate_rating_anchors,
                          visual_review_gate)
from parti.style import StyleDNA
from parti.solver import solve


def doc():
    prog = house()
    return BuildingPlan(program=prog, plan=solve(prog))


class TestCameras(unittest.TestCase):
    def test_four_views_deterministic(self):
        a, b = plan_cameras(doc()), plan_cameras(doc())
        self.assertEqual([v.name for v in a.views],
                         ["entrance_eye", "aerial", "interior_out",
                          "facade_closeup"])
        self.assertEqual(a.views, b.views)
        eye = a.views[0]
        self.assertEqual(eye.position_m[2], 1.65)
        self.assertEqual(eye.focal_mm, 35.0)
        # south entrance: camera south of the building, offset in x
        self.assertLess(eye.position_m[1], 0)
        self.assertEqual(a.views[1].focal_mm, 50.0)
        self.assertEqual(a.views[3].focal_mm, 85.0)

    def test_marks_cover_segments_zones_columns(self):
        plan = plan_cameras(doc())
        self.assertIn("roof", plan.mark_targets)
        self.assertTrue(any(k == "wall_segment"
                            for k in plan.mark_targets.values()))
        self.assertTrue(any(k == "column"
                            for k in plan.mark_targets.values()))
        # best-view unknown fallback is stated, not invented
        self.assertTrue(any("best-view" in d.detail
                            for d in plan.degradations))

    def test_cost_stated_and_capped(self):
        cost = estimate_review_cost(views=4, images_per_view=2,
                                    rounds=3)
        self.assertEqual(cost["vision_calls"], 24)
        with self.assertRaises(ValueError):
            estimate_review_cost(rounds=4)


class TestCritiqueSchema(unittest.TestCase):
    def setUp(self):
        self.marks = plan_cameras(doc()).mark_targets
        self.seg = next(k for k, v in self.marks.items()
                        if v == "wall_segment")

    def test_valid_critique_proposals_not_executed(self):
        receipt = parse_critique({
            "dimension_scores": {"entrance_presence": 6.0,
                                 "facade_rhythm": 7.5},
            "critique_summary": "入口压抑，立面节奏尚可",
            "visual_annotations_3d": [
                {"target_id": self.seg, "severity": "medium",
                 "label": "雨棚缺乏仪式感"}],
            "proposed_tool_calls": [
                {"tool": "patch_style_dna",
                 "args": {"patch": [{"op": "replace",
                                     "path": "/eave_depth_m",
                                     "value": 1.2}]},
                 "reason": "deepen entrance canopy"}]},
            self.marks)
        self.assertEqual(receipt.dimension_scores["facade_rhythm"], 7.5)
        self.assertEqual(len(receipt.proposed_tool_calls), 1)

    def test_merged_grade_rejected_by_name(self):
        for banned in ("overall_score", "pass_threshold"):
            with self.assertRaises(ValueError) as ctx:
                parse_critique(
                    {"dimension_scores": {"proportion": 8.0},
                     banned: 8.5}, self.marks)
            self.assertIn("no merged grade", str(ctx.exception))

    def test_unanchored_annotation_and_bad_proposals(self):
        with self.assertRaises(ValueError):
            parse_critique(
                {"dimension_scores": {"proportion": 8.0},
                 "visual_annotations_3d": [
                     {"target_id": "that_wall_over_there",
                      "severity": "high", "label": "x"}]}, self.marks)
        with self.assertRaises(ValueError):
            parse_critique(
                {"dimension_scores": {"proportion": 8.0},
                 "proposed_tool_calls": [
                     {"tool": "request_bespoke_genai_asset",
                      "args": {}, "reason": "pretty"}]}, self.marks)
        with self.assertRaises(ValueError):
            parse_critique(
                {"dimension_scores": {"vibes": 9.0}}, self.marks)

    def test_unknown_fields_and_coercions_rejected_by_name(self):
        # Increment 238: the critique is an LLM surface; unknown
        # fields used to be silently dropped, True scored as 1,
        # a non-string summary was str()-coerced, and null read
        # as absent.
        base = {"dimension_scores": {"proportion": 7},
                "critique_summary": "ok"}
        for data, needle in (
                ({**base, "surprise_intent": "taller"},
                 "unknown critique field"),
                ({"dimension_scores": {"proportion": True}},
                 "not coerced"),
                ({"dimension_scores": {"proportion": float("nan")}},
                 "not coerced"),
                ({**base, "critique_summary": 123}, "not coerced"),
                ({**base, "visual_annotations_3d": None},
                 "null is not absent"),
                ({**base, "dimension_ratings": None},
                 "null is not absent"),
                ({**base, "proposed_tool_calls": None},
                 "null is not absent")):
            with self.assertRaises(ValueError, msg=str(data)) as ctx:
                parse_critique(data, self.marks)
            self.assertIn(needle, str(ctx.exception))

    def test_malformed_annotations_named_not_crash(self):
        # Increment 238: a string/dict annotation used to crash
        # with AttributeError instead of a named rejection, and
        # a label-less annotation was accepted.
        base = {"dimension_scores": {"proportion": 7}}
        for anns in (["seg1"], {"target_id": self.seg},
                     [{"target_id": self.seg, "severity": "low"}],
                     [{"target_id": self.seg, "severity": "low",
                       "label": "  "}],
                     [{"target_id": self.seg, "severity": "low",
                       "label": "x", "move_to": [1, 2]}]):
            with self.assertRaises(ValueError, msg=str(anns)):
                parse_critique(
                    {**base, "visual_annotations_3d": anns},
                    self.marks)

    def test_proposal_args_validated_at_parse(self):
        # Increment 238: proposal args were not validated until
        # confirm-time execution, so pending_confirmation could
        # present bogus args as validated.
        base = {"dimension_scores": {"proportion": 7}}
        for call in (
                {"tool": "switch_style_preset", "reason": "r"},
                {"tool": "switch_style_preset",
                 "args": {"preset_id": 123}, "reason": "r"},
                {"tool": "switch_style_preset",
                 "args": {"preset_id": "plain", "bogus": 1},
                 "reason": "r"},
                {"tool": "query_site_context", "args": {},
                 "reason": "r", "auto_execute": True},
                {"tool": "query_site_context", "args": {},
                 "reason": "  "},
                "switch_style_preset"):
            with self.assertRaises(ValueError, msg=str(call)):
                parse_critique(
                    {**base, "proposed_tool_calls": [call]},
                    self.marks)
        receipt = parse_critique(
            {**base, "proposed_tool_calls": [
                {"tool": "query_site_context", "args": {},
                 "reason": "check site"}]}, self.marks)
        self.assertEqual(len(receipt.proposed_tool_calls), 1)

    def test_oscillation_flagged(self):
        history = [{"tool": "patch_style_dna", "target": "eave",
                    "direction": 1}]
        flags = check_oscillation(history, [
            {"tool": "patch_style_dna", "target": "eave",
             "direction": -1}])
        self.assertEqual(len(flags), 1)
        self.assertEqual(flags[0].kind, "review_oscillation")
        self.assertEqual(check_oscillation(history, [
            {"tool": "patch_style_dna", "target": "eave",
             "direction": 1}]), [])


def _gate_scene():
    """One 20m south wall, no kits: run measures 20m, kit checks
    are named not-measurable (same shape as test_aesthetic_checks)."""
    pts = [(0, 1000, 0), (2000, 1000, 0), (2000, 1000, 600),
           (0, 1000, 600)]
    shell = ShellMesh(
        id="b:shell", building_id="b", style_id="plain",
        vertices_cm=[list(pt) for pt in pts],
        faces=[ShellFace("exterior_wall", "main:south:f0:pier_0",
                         1, [3, 2, 1, 0])])
    return HybridCompiledScene(
        schema_version="2", frame="ue_cm:x_east,y_south,z_up",
        units="cm", scene_name="t", shells=[shell], sweeps=[],
        instances=[], material_palettes={},
        metrics=HybridCompileMetrics(
            building_count=1, shell_count=1, vertex_count=4,
            face_count=1, sweep_count=0, instance_count=0,
            instance_counts_by_role={}, courtyard_count=0,
            styles_used=["plain"]))


class TestVisualReviewGate(unittest.TestCase):
    """Increment 130: deterministic checks before VLM spend."""

    def test_nothing_declared_measures_and_clears(self):
        gate = visual_review_gate(_gate_scene())
        self.assertEqual(gate["decision"], "clear_for_vlm")
        self.assertEqual(gate["vision_calls_planned"], 8)
        self.assertEqual(gate["vision_calls_saved_by_gate"], 0)
        self.assertEqual(gate["thresholds_applied"], {})
        self.assertEqual(gate["deterministic_warnings"], [])
        # Not-measurable is named, never a block.
        self.assertIn("uv_module_scale",
                      gate["not_measurable_named"])
        self.assertNotIn("overall_score", gate)

    def test_declared_breach_blocks_and_saves_calls(self):
        gate = visual_review_gate(
            _gate_scene(),
            thresholds={"max_homogeneous_run_m": 15.0})
        self.assertEqual(
            gate["decision"],
            "blocked_deterministic_warnings_named")
        self.assertEqual(gate["vision_calls_planned"], 0)
        self.assertEqual(gate["vision_calls_saved_by_gate"], 8)
        self.assertEqual(
            gate["threshold_provenance"]
            ["max_homogeneous_run_m"], "caller_declared")
        self.assertTrue(any("homogeneous_facade_run" in w
                            for w in
                            gate["deterministic_warnings"]))

    def test_override_is_named_not_silent(self):
        gate = visual_review_gate(
            _gate_scene(),
            thresholds={"max_homogeneous_run_m": 15.0},
            proceed_despite_warnings=True)
        self.assertEqual(gate["decision"],
                         "clear_with_named_override")
        self.assertTrue(gate["override"]["applied"])
        self.assertEqual(gate["vision_calls_planned"], 8)
        self.assertTrue(gate["deterministic_warnings"])

    def test_call_cap_blocks_without_trimming(self):
        gate = visual_review_gate(_gate_scene(),
                                  max_vision_calls=4)
        self.assertEqual(gate["decision"],
                         "blocked_vision_call_cap")
        self.assertEqual(gate["vision_calls_planned"], 0)
        self.assertEqual(
            gate["vision_cost_estimate"]["vision_calls"], 8)

    def test_both_blocks_named_warnings_first(self):
        gate = visual_review_gate(
            _gate_scene(),
            thresholds={"max_homogeneous_run_m": 15.0},
            max_vision_calls=4)
        self.assertEqual(
            gate["blocking_reasons"],
            ["deterministic_warnings_named",
             "vision_call_cap_exceeded"])
        self.assertEqual(
            gate["decision"],
            "blocked_deterministic_warnings_named")

    def test_style_declared_line_and_caller_override(self):
        dna = StyleDNA(id="plain", name="Plain", max_materials=2)
        gate = visual_review_gate(_gate_scene(), style_dna=dna)
        self.assertEqual(gate["thresholds_applied"],
                         {"max_materials": 2})
        self.assertEqual(
            gate["threshold_provenance"]["max_materials"],
            "style_declared:plain")
        self.assertEqual(gate["style_unset_named"],
                         ["preferred_entry_cue"])
        gate = visual_review_gate(
            _gate_scene(), style_dna=dna,
            thresholds={"max_materials": 5})
        self.assertEqual(gate["thresholds_applied"]
                         ["max_materials"], 5)
        self.assertEqual(
            gate["threshold_provenance"]["max_materials"],
            "caller_declared")

    def test_bad_inputs_named(self):
        scene = _gate_scene()
        for kwargs in ({"views": 0}, {"rounds": True},
                       {"max_vision_calls": 0},
                       {"proceed_despite_warnings": "yes"},
                       {"thresholds": [("x", 1)]},
                       {"rounds": 99}):
            with self.assertRaises(ValueError, msg=str(kwargs)):
                visual_review_gate(scene, **kwargs)


class TestRatingAnchors(unittest.TestCase):
    """Increment 131: per-dimension strong/acceptable/weak anchors
    for the BYOK vision prompt; no numeric bands, no merged grade."""

    def test_anchors_cover_rubric_exactly(self):
        self.assertEqual(validate_rating_anchors(), RATING_ANCHORS)
        self.assertEqual(set(RATING_ANCHORS), set(RUBRIC_DIMENSIONS))
        for levels in RATING_ANCHORS.values():
            self.assertEqual(set(levels), set(RATING_LEVELS))

    def test_missing_unknown_and_numeric_band_named(self):
        bad = {k: dict(v) for k, v in RATING_ANCHORS.items()}
        del bad["proportion"]
        with self.assertRaisesRegex(ValueError, "proportion"):
            validate_rating_anchors(bad)
        bad = {k: dict(v) for k, v in RATING_ANCHORS.items()}
        bad["vibes"] = dict(bad["proportion"])
        with self.assertRaisesRegex(ValueError, "vibes"):
            validate_rating_anchors(bad)
        bad = {k: dict(v) for k, v in RATING_ANCHORS.items()}
        bad["proportion"]["strong"] = "scores 90+ publication grade"
        with self.assertRaisesRegex(ValueError, "numeric"):
            validate_rating_anchors(bad)

    def test_repeated_description_rejected(self):
        bad = {k: dict(v) for k, v in RATING_ANCHORS.items()}
        bad["proportion"]["weak"] = bad["proportion"]["strong"]
        with self.assertRaisesRegex(ValueError, "repeats"):
            validate_rating_anchors(bad)

    def test_prompt_full_rubric_and_discipline(self):
        receipt = build_visual_review_prompt(
            style_intent="quiet courtyard house")
        self.assertEqual(receipt["dimensions_included"],
                         list(RUBRIC_DIMENSIONS))
        self.assertEqual(receipt["dimensions_omitted_named"], [])
        self.assertTrue(receipt["style_intent_declared"])
        prompt = receipt["prompt"]
        self.assertIn("quiet courtyard house", prompt)
        self.assertIn("No courtesy inflation", prompt)
        self.assertIn("never emit an overall_score", prompt)
        for dim in RUBRIC_DIMENSIONS:
            self.assertIn(RATING_ANCHORS[dim]["weak"], prompt)

    def test_prompt_no_intent_named_not_invented(self):
        receipt = build_visual_review_prompt()
        self.assertFalse(receipt["style_intent_declared"])
        self.assertIn("NONE supplied", receipt["prompt"])
        self.assertIn("do not invent a style", receipt["prompt"])

    def test_prompt_subset_omits_named_and_bad_named(self):
        receipt = build_visual_review_prompt(
            dimensions=["proportion", "entrance_presence"])
        # Rubric order kept, omissions named not dropped.
        self.assertEqual(receipt["dimensions_included"],
                         ["entrance_presence", "proportion"])
        self.assertEqual(len(receipt["dimensions_omitted_named"]), 4)
        self.assertNotIn("facade_rhythm", receipt["prompt"]
                         .split("Dimension:")[1])
        for kwargs in ({"dimensions": []},
                       {"dimensions": ["vibes"]},
                       {"dimensions": ["proportion", "proportion"]},
                       {"style_intent": "  "}):
            with self.assertRaises(ValueError, msg=str(kwargs)):
                build_visual_review_prompt(**kwargs)

    def test_parse_critique_ratings_roundtrip_and_rejects(self):
        marks = {"seg1": "wall_segment"}
        receipt = parse_critique({
            "dimension_scores": {"proportion": 7},
            "dimension_ratings": {"proportion": "acceptable"},
            "critique_summary": "ok"}, marks)
        self.assertEqual(receipt.dimension_ratings,
                         {"proportion": "acceptable"})
        # Absent ratings stay empty, never back-filled from score.
        receipt = parse_critique({
            "dimension_scores": {"proportion": 9},
            "critique_summary": "ok"}, marks)
        self.assertEqual(receipt.dimension_ratings, {})
        for ratings in ({"proportion": "great"},
                        {"vibes": "strong"},
                        ["proportion"]):
            with self.assertRaises(ValueError, msg=str(ratings)):
                parse_critique({
                    "dimension_scores": {"proportion": 7},
                    "dimension_ratings": ratings,
                    "critique_summary": "ok"}, marks)


if __name__ == "__main__":
    unittest.main()

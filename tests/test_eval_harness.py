"""Increment 88: planner reasoning eval harness.

Pins the honesty contract, not current planner quality: dimensions
stay separate, rule mode is labelled not-an-LLM, llm mode without a
key is blocked by name, and intent mismatches are reported by field
instead of being tuned away.
"""
import copy
import os
import types
import unittest
from unittest import mock

import parti.architect_agent as agent
from parti.eval_harness import (FIXED_INTENT_SET, EvalCase,
                                _bespoke_gene_report_eval_fields,
                                _bespoke_parti_decision_eval_fields,
                                _critique_proposal_eval_fields,
                                _gene_expression_dimension,
                                _lock_notice_eval_fields,
                                _masterplan_composition_eval_fields,
                                _site_strategy_dimension, run_eval)
from parti.gene_expression import (
    gene_deepening_self_report_receipt,
    partial_gene_expression_receipt)
from parti.examples import house
from parti.llm import (CapabilityGap, GapKind,
                       GeneDeepeningReport, LlmTransportError,
                       PartiDecisionChoice, ProgramTranslation)
from parti.masterplan_llm import parse_masterplan_json
from parti.server import handle_eval_request

# Increment 97: fake-provider contract for the llm recorded
# branches. The env values below only satisfy llm_configured();
# translate_description is mocked, so no network and no real
# provider is touched. These runs prove the recording contract
# only -- they are NOT LLM results and must never enter the
# benchmark baseline numbers.
_FAKE_LLM_ENV = {
    "PARTI_LLM_BASE_URL": "https://fake.invalid",
    "PARTI_LLM_API_KEY": "fake-not-a-key",
    "PARTI_LLM_MODEL": "fake-model",
}
_RECORDED_DIMS = (
    ("gene_selection", "planner_recorded_selection"),
    ("iteration_context", "planner_recorded_iteration_context"),
    ("candidate_selection", "planner_recorded_candidate_context"),
    ("site_strategy", "planner_recorded_site_strategy"),
)


def _keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k
            yield from _keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _keys(v)


class EvalHarnessTests(unittest.TestCase):
    def test_fixed_set_shape(self):
        ids = [c.case_id for c in FIXED_INTENT_SET]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len(ids), 8)
        for c in FIXED_INTENT_SET:
            self.assertTrue(c.prompt.strip())

    def test_rule_mode_dimensions_separate_no_merged_score(self):
        r = run_eval("rule", cases=FIXED_INTENT_SET[:2])
        self.assertEqual(r["status"], "ok")
        self.assertIn("NOT an LLM result",
                      r["provenance"]["planner_label"])
        self.assertTrue(r["provenance"]["fresh_session_per_case"])
        for banned in ("overall_score", "total_score", "score",
                       "ranking", "grade"):
            self.assertNotIn(banned, set(_keys(r)))
        # Increment 94 adds iteration_context, increment 95
        # candidate_selection, increment 96 site_strategy; the
        # set grows by exactly those dimensions, nothing merged
        # or dropped.
        self.assertEqual(set(r["summary_by_dimension"]),
                         {"intent", "constraints", "honesty",
                          "gene_expression", "gene_selection",
                          "iteration_context",
                          "candidate_selection", "site_strategy",
                          "compile"})
        first = r["cases"][0]["dimensions"]
        self.assertEqual(first["intent"]["mismatches"], [])
        self.assertEqual(first["constraints"]["matched_count"], 3)
        self.assertTrue(first["honesty"]["source_matched"])
        self.assertFalse(first["honesty"]["silent_fallback_detected"])
        self.assertTrue(first["compile"]["built"])

    def test_gene_expression_partial_emission_states(self):
        # Increment 102: the dimension consumes the
        # increment-101 per-design receipt. Three states sum
        # to the static partial count per case and in the
        # summary; ids match counts; the recorded receipt
        # equals a recomputation from the compiled scene.
        r = run_eval("rule", cases=FIXED_INTENT_SET[:2])
        agg = r["summary_by_dimension"]["gene_expression"]
        self.assertEqual(
            agg["partial_emitted_count"]
            + agg["partial_not_emitted_count"]
            + agg["partial_no_scene_signal_count"],
            agg["partial_count"])
        self.assertEqual(agg["cases_with_receipt_mismatch"], [])
        for c in r["cases"]:
            g = c["dimensions"]["gene_expression"]
            self.assertTrue(g["receipt_matches_recomputed"])
            self.assertEqual(
                g["partial_emitted_count"]
                + g["partial_not_emitted_count"]
                + g["partial_no_scene_signal_count"],
                g["partial_count"])
            self.assertEqual(len(g["partial_emitted_ids"]),
                             g["partial_emitted_count"])
            self.assertEqual(len(g["partial_not_emitted_ids"]),
                             g["partial_not_emitted_count"])
            self.assertEqual(
                len(g["partial_no_scene_signal_ids"]),
                g["partial_no_scene_signal_count"])
            # Emitted is scene presence, never planner credit.
            self.assertIn("does not credit the planner",
                          g["note"])

    def test_gene_expression_tampered_receipt_named_mismatch(self):
        # A receipt that disagrees with the scene (or is
        # missing) must read as mismatch, never implied
        # matching.
        scene = types.SimpleNamespace(sweeps=[], instances=[],
                                      shells=[])
        honest = partial_gene_expression_receipt("plain", scene)
        decision = types.SimpleNamespace(
            style_id="plain", gene_audit={},
            partial_gene_expression=honest)
        result = types.SimpleNamespace(decision=decision,
                                       scene=scene,
                                       degradations=[])
        self.assertTrue(_gene_expression_dimension(result)
                        ["receipt_matches_recomputed"])
        decision.partial_gene_expression = dict(
            honest, counts={"emitted": 1, "not_emitted": 0,
                            "no_scene_signal": 0})
        self.assertFalse(_gene_expression_dimension(result)
                         ["receipt_matches_recomputed"])
        decision.partial_gene_expression = None
        dim = _gene_expression_dimension(result)
        self.assertFalse(dim["receipt_matches_recomputed"])
        self.assertEqual(dim["partial_emitted_count"], 0)

    def test_gene_self_report_rule_mode_not_consulted(self):
        # Increment 104: rule mode consumes the increment-103
        # receipt as not_consulted for every partial gene --
        # never implied consulted, no self-report credited,
        # counts separate from emission in case and summary.
        r = run_eval("rule", cases=FIXED_INTENT_SET[:2])
        agg = r["summary_by_dimension"]["gene_expression"]
        self.assertEqual(agg["self_report_not_consulted_count"],
                         agg["partial_count"])
        self.assertEqual(
            agg["self_reported_no_scene_signal_count"], 0)
        self.assertEqual(
            agg["self_reported_with_scene_signal_count"], 0)
        self.assertEqual(agg["self_report_not_reported_count"], 0)
        self.assertEqual(agg["self_report_invalid_count"], 0)
        self.assertEqual(agg["self_report_invalid_counts_by_kind"],
                         {"invalid_not_partial": 0,
                          "invalid_not_supplied": 0,
                          "invalid_not_consulted": 0})
        self.assertEqual(agg["self_report_planner_consulted_cases"],
                         0)
        self.assertEqual(
            agg["cases_with_self_report_receipt_mismatch"], [])
        for c in r["cases"]:
            g = c["dimensions"]["gene_expression"]
            self.assertTrue(
                g["self_report_receipt_matches_recomputed"])
            self.assertEqual(g["self_report_mismatches"], [])
            self.assertFalse(g["self_report_planner_consulted"])
            self.assertEqual(
                g["self_report_basis"],
                "rule_planner_llm_not_consulted")
            self.assertIsNone(
                g["self_report_supplied_partial_ids_recomputed"])
            self.assertEqual(g["self_report_not_consulted_count"],
                             g["partial_count"])
            self.assertEqual(
                len(g["self_report_not_consulted_ids"]),
                g["partial_count"])
            self.assertIn("never merged with it", g["note"])
            self.assertIn("never credited as deepening", g["note"])
        self.assertTrue(any(
            "evidence text is not verified" in n
            for n in r["not_claimed"]))

    def test_gene_self_report_tampered_or_missing_named(self):
        # Harness recomputes classification from the recorded
        # supplied subset + style genes, not the receipt's own
        # supplied list: a gap gene relabelled self_reported,
        # a withheld gene credited via a doctored supplied
        # list, and a missing receipt all read as named
        # mismatches, never implied matching.
        scene = types.SimpleNamespace(sweeps=[], instances=[],
                                      shells=[])

        def report(gid):
            return GeneDeepeningReport(
                gene_id=gid, deepening="deepened",
                program_evidence="living adjacent_to courtyard")

        honest = gene_deepening_self_report_receipt(
            "neo_chinese",
            [report("roof_hierarchy"),
             report("painting_caisson")],
            consulted=True, basis="test",
            supplied_partial_ids=["roof_hierarchy"])
        decision = types.SimpleNamespace(
            style_id="neo_chinese", source="llm_planner",
            gene_audit={"gene_set": "chinese"},
            partial_gene_expression=(
                partial_gene_expression_receipt(
                    "neo_chinese", scene)),
            gene_selection={"selected_ids": ["roof_hierarchy",
                                             "material_palette"]},
            gene_deepening_self_report=honest)
        result = types.SimpleNamespace(decision=decision,
                                       scene=scene,
                                       degradations=[])
        dim = _gene_expression_dimension(result)
        self.assertTrue(
            dim["self_report_receipt_matches_recomputed"])
        self.assertEqual(
            dim["self_reported_no_scene_signal_ids"],
            ["roof_hierarchy"])
        self.assertEqual(
            dim["self_report_invalid_ids_by_kind"]
            ["invalid_not_partial"], ["painting_caisson"])
        self.assertEqual(
            dim["self_report_supplied_partial_ids_recomputed"],
            ["roof_hierarchy"])
        # Relabel the gap report as credited.
        tampered = copy.deepcopy(honest)
        tampered["reports"][1]["status"] = "self_reported"
        decision.gene_deepening_self_report = tampered
        dim = _gene_expression_dimension(result)
        self.assertFalse(
            dim["self_report_receipt_matches_recomputed"])
        self.assertIn(
            "self_report_report_status_mismatch:"
            "painting_caisson", dim["self_report_mismatches"])
        # Credit a withheld gene by doctoring the supplied
        # list inside the receipt only.
        doctored = gene_deepening_self_report_receipt(
            "neo_chinese", [report("corridor_gallery")],
            consulted=True, basis="test",
            supplied_partial_ids=["corridor_gallery"])
        decision.gene_deepening_self_report = doctored
        dim = _gene_expression_dimension(result)
        self.assertFalse(
            dim["self_report_receipt_matches_recomputed"])
        self.assertIn(
            "self_report_supplied_partial_ids_mismatch",
            dim["self_report_mismatches"])
        self.assertIn(
            "self_report_report_status_mismatch:"
            "corridor_gallery", dim["self_report_mismatches"])
        # Missing receipt: named, counts zero, not matching.
        decision.gene_deepening_self_report = None
        dim = _gene_expression_dimension(result)
        self.assertFalse(
            dim["self_report_receipt_matches_recomputed"])
        self.assertEqual(dim["self_report_mismatches"],
                         ["self_report_receipt_missing"])
        self.assertEqual(
            dim["self_reported_no_scene_signal_count"], 0)
        # Increment 105: relabelling an evidence room check
        # (here: program_unavailable dressed as verified) is a
        # named mismatch, recomputed from evidence text.
        forged = copy.deepcopy(honest)
        forged["reports"][0]["evidence_room_check"] = {
            "status": "verified",
            "cited_room_ids": ["living"],
            "verified_room_ids": ["living"],
            "unknown_room_ids": []}
        decision.gene_deepening_self_report = forged
        dim = _gene_expression_dimension(result)
        self.assertFalse(
            dim["self_report_receipt_matches_recomputed"])
        self.assertIn(
            "self_report_evidence_room_check_mismatch:"
            "roof_hierarchy", dim["self_report_mismatches"])
        # Increment 106: same for the adjacency-statement
        # check (here: no_adjacency_citation dressed as a
        # verified declared pair).
        forged = copy.deepcopy(honest)
        forged["reports"][0]["evidence_adjacency_check"] = {
            "status": "verified",
            "cited_pairs": [["living", "kitchen"]],
            "verified_pairs": [["living", "kitchen"]],
            "undeclared_pairs": [], "unknown_pairs": [],
            "unknown_room_ids": []}
        decision.gene_deepening_self_report = forged
        dim = _gene_expression_dimension(result)
        self.assertFalse(
            dim["self_report_receipt_matches_recomputed"])
        self.assertIn(
            "self_report_evidence_adjacency_check_mismatch:"
            "roof_hierarchy", dim["self_report_mismatches"])
        # Increment 107: same for the daylight-statement
        # check (here: no_daylight_citation dressed as a
        # verified declared value).
        forged = copy.deepcopy(honest)
        forged["reports"][0]["evidence_daylight_check"] = {
            "status": "verified",
            "cited_statements": [
                {"room_id": "living", "needs_daylight": True}],
            "verified_statements": [
                {"room_id": "living", "needs_daylight": True}],
            "mismatched_statements": [],
            "unknown_statements": [], "unknown_room_ids": []}
        decision.gene_deepening_self_report = forged
        dim = _gene_expression_dimension(result)
        self.assertFalse(
            dim["self_report_receipt_matches_recomputed"])
        self.assertIn(
            "self_report_evidence_daylight_check_mismatch:"
            "roof_hierarchy", dim["self_report_mismatches"])
        # Increment 108: same for the area-statement check
        # (here: no_area_citation dressed as verified).
        forged = copy.deepcopy(honest)
        forged["reports"][0]["evidence_area_check"] = {
            "status": "verified",
            "cited_statements": [
                {"room_id": "living", "area_m2": 28.0}],
            "verified_statements": [
                {"room_id": "living", "area_m2": 28.0}],
            "mismatched_statements": [],
            "unknown_statements": [], "unknown_room_ids": [],
            "tolerance": {"abs_m2": 0.05, "rel": 0.005}}
        decision.gene_deepening_self_report = forged
        dim = _gene_expression_dimension(result)
        self.assertFalse(
            dim["self_report_receipt_matches_recomputed"])
        self.assertIn(
            "self_report_evidence_area_check_mismatch:"
            "roof_hierarchy", dim["self_report_mismatches"])
        # Increment 109: same for the floor-statement check
        # (here: no_floor_citation dressed as verified).
        forged = copy.deepcopy(honest)
        forged["reports"][0]["evidence_floor_check"] = {
            "status": "verified",
            "cited_statements": [
                {"room_id": "living", "floor": 0}],
            "verified_statements": [
                {"room_id": "living", "floor": 0}],
            "mismatched_statements": [],
            "unknown_statements": [], "unknown_room_ids": []}
        decision.gene_deepening_self_report = forged
        dim = _gene_expression_dimension(result)
        self.assertFalse(
            dim["self_report_receipt_matches_recomputed"])
        self.assertIn(
            "self_report_evidence_floor_check_mismatch:"
            "roof_hierarchy", dim["self_report_mismatches"])
        # Increment 110: same for the entrance-edge check
        # (here: no_entrance_edge_citation dressed as
        # verified).
        forged = copy.deepcopy(honest)
        forged["reports"][0][
            "evidence_entrance_edge_check"] = {
            "status": "verified",
            "cited_statements": [
                {"entrance_edge": "south"}],
            "verified_statements": [
                {"entrance_edge": "south"}],
            "mismatched_statements": []}
        decision.gene_deepening_self_report = forged
        dim = _gene_expression_dimension(result)
        self.assertFalse(
            dim["self_report_receipt_matches_recomputed"])
        self.assertIn(
            "self_report_evidence_entrance_edge_check_"
            "mismatch:roof_hierarchy",
            dim["self_report_mismatches"])
        # Increment 111: same for the site-value check
        # (here: no_site_citation dressed as verified).
        forged = copy.deepcopy(honest)
        forged["reports"][0]["evidence_site_check"] = {
            "status": "verified",
            "cited_statements": [
                {"field": "site_width_m", "value": 12.0}],
            "verified_statements": [
                {"field": "site_width_m", "value": 12.0}],
            "mismatched_statements": [],
            "tolerance": {"abs_m": 0.05, "rel": 0.005}}
        decision.gene_deepening_self_report = forged
        dim = _gene_expression_dimension(result)
        self.assertFalse(
            dim["self_report_receipt_matches_recomputed"])
        self.assertIn(
            "self_report_evidence_site_check_"
            "mismatch:roof_hierarchy",
            dim["self_report_mismatches"])
        # Increment 112: tampering only the coverage
        # summary (every face check untouched) is named,
        # because the harness recomputes it from the
        # recorded per-report seven face statuses.
        forged = copy.deepcopy(honest)
        forged["evidence_coverage"]["face_counts"]["room"][
            "verified"] = 99
        decision.gene_deepening_self_report = forged
        dim = _gene_expression_dimension(result)
        self.assertFalse(
            dim["self_report_receipt_matches_recomputed"])
        self.assertIn(
            "self_report_evidence_coverage_mismatch",
            dim["self_report_mismatches"])
        forged = copy.deepcopy(honest)
        del forged["evidence_coverage"]
        decision.gene_deepening_self_report = forged
        dim = _gene_expression_dimension(result)
        self.assertIn(
            "self_report_evidence_coverage_mismatch",
            dim["self_report_mismatches"])

    def test_gene_self_report_fake_provider_partial_and_gap(self):
        # Fake provider (mock translate, no network) reports
        # one supplied partial gene and one gap gene every
        # round; the first-round dimension must credit only
        # the partial claim, name the gap invalid_not_partial,
        # and keep both separate from emission counts.
        def report(gid, evidence):
            return GeneDeepeningReport(
                gene_id=gid, deepening="deepened",
                program_evidence=evidence)

        # Increment 105 probe: the supplied partial claim cites
        # a real room of the fake provider's house program, the
        # gap claim cites a room it does not have. Increment
        # 106: the partial claim also states a declared
        # adjacency (living declares kitchen), the gap claim
        # an undeclared pair of real rooms (living/bed_main).
        # Increment 107: the partial claim also states the
        # declared daylight value (living needs_daylight
        # true), the gap claim the opposite of bath's
        # declared false. Increment 108: the partial claim
        # also states living's declared area 28, the gap
        # claim double bath's declared 6. Increment 109:
        # the partial claim also states living's declared
        # floor 0, the gap claim bath upstairs (declared 0).
        # Increment 110: the partial claim also states the
        # declared entrance edge south, the gap claim north.
        # Increment 111: the partial claim also states the
        # declared site width 12 and floor cap 1, the gap
        # claim a 15 m width and 3 floors. Increment 226:
        # the house program declares no stair_core, so the
        # partial claim cites no core fact (counted, not
        # failed) and the gap claim citing the east strip
        # mismatches the absent declaration.
        r, calls = self._run_llm_fake_provider(reports=[
            report("roof_hierarchy",
                   "adjacent(room:living,room:kitchen) "
                   "daylight(room:living)=true "
                   "area(room:living)=28 "
                   "floor(room:living)=0 "
                   "entrance_edge=south "
                   "site_width_m=12 site_floors=1 "
                   "raised hall"),
            report("painting_caisson",
                   "room:sky_garden "
                   "adjacent(room:living,room:bed_main) "
                   "daylight(room:bath)=true "
                   "area(room:bath)=12 "
                   "floor(room:bath)=1 "
                   "entrance_edge=north "
                   "site_width_m=15 site_floors=3 "
                   "stair_core_anchor=east caisson")])
        self.assertEqual(len(calls), 5)
        g = r["cases"][0]["dimensions"]["gene_expression"]
        self.assertTrue(g["self_report_planner_consulted"])
        self.assertEqual(
            g["self_report_basis"],
            "llm_gene_deepening_reports_checked_"
            "against_supplied_partial_genes")
        self.assertIn(
            "roof_hierarchy",
            g["self_report_supplied_partial_ids_recomputed"])
        self.assertEqual(
            g["self_reported_no_scene_signal_count"], 1)
        self.assertEqual(
            g["self_reported_no_scene_signal_ids"],
            ["roof_hierarchy"])
        self.assertEqual(
            g["self_reported_with_scene_signal_count"], 0)
        self.assertEqual(g["self_report_invalid_count"], 1)
        self.assertEqual(
            g["self_report_invalid_ids_by_kind"]
            ["invalid_not_partial"], ["painting_caisson"])
        self.assertEqual(g["self_report_not_consulted_count"], 0)
        self.assertEqual(
            g["self_report_not_reported_count"],
            g["partial_count"] - 1)
        self.assertTrue(
            g["self_report_receipt_matches_recomputed"])
        agg = r["summary_by_dimension"]["gene_expression"]
        self.assertEqual(
            agg["self_reported_no_scene_signal_count"], 1)
        self.assertEqual(agg["self_report_invalid_counts_by_kind"]
                         ["invalid_not_partial"], 1)
        self.assertEqual(agg["self_report_planner_consulted_cases"],
                         1)
        self.assertEqual(
            agg["cases_with_self_report_receipt_mismatch"], [])
        # Evidence room check counted separately, classification
        # unchanged: verified 1 (real room), unknown 1 (fake).
        self.assertEqual(
            g["self_report_evidence_room_check_counts"], {
                "verified": 1, "unknown_room_cited": 1,
                "no_room_citation": 0,
                "program_unavailable": 0})
        self.assertEqual(
            g["self_report_evidence_verified_gene_ids"],
            ["roof_hierarchy"])
        self.assertEqual(
            g["self_report_evidence_unknown_room_ids"],
            ["sky_garden"])
        self.assertEqual(
            agg["self_report_evidence_room_check_counts"]
            ["verified"], 1)
        self.assertEqual(
            agg["self_report_evidence_unknown_room_ids"],
            ["sky_garden"])
        # Adjacency check counted separately again, status
        # classification unchanged: verified 1 (declared
        # pair), undeclared 1 (real rooms, no declaration).
        self.assertEqual(
            g["self_report_evidence_adjacency_check_counts"], {
                "verified": 1,
                "undeclared_adjacency_cited": 1,
                "unknown_room_cited": 0,
                "no_adjacency_citation": 0,
                "program_unavailable": 0})
        self.assertEqual(
            g["self_report_evidence_adjacency_verified_"
              "gene_ids"], ["roof_hierarchy"])
        self.assertEqual(
            g["self_report_evidence_adjacency_undeclared_"
              "gene_ids"], ["painting_caisson"])
        self.assertEqual(
            g["self_report_evidence_adjacency_undeclared_"
              "pairs"], [["living", "bed_main"]])
        self.assertEqual(
            agg["self_report_evidence_adjacency_check_counts"]
            ["verified"], 1)
        self.assertEqual(
            agg["self_report_evidence_adjacency_undeclared_"
                "pairs"], [["living", "bed_main"]])
        # Daylight check counted separately again, status
        # classification unchanged: verified 1 (declared
        # value), mismatched 1 (opposite of declared false).
        self.assertEqual(
            g["self_report_evidence_daylight_check_counts"], {
                "verified": 1,
                "mismatched_daylight_cited": 1,
                "unknown_room_cited": 0,
                "no_daylight_citation": 0,
                "program_unavailable": 0})
        self.assertEqual(
            g["self_report_evidence_daylight_verified_"
              "gene_ids"], ["roof_hierarchy"])
        self.assertEqual(
            g["self_report_evidence_daylight_mismatched_"
              "gene_ids"], ["painting_caisson"])
        self.assertEqual(
            g["self_report_evidence_daylight_mismatched_"
              "statements"],
            [{"room_id": "bath", "needs_daylight": True,
              "declared_needs_daylight": False}])
        self.assertEqual(
            agg["self_report_evidence_daylight_check_counts"]
            ["verified"], 1)
        self.assertEqual(
            agg["self_report_evidence_daylight_mismatched_"
                "statements"],
            [{"room_id": "bath", "needs_daylight": True,
              "declared_needs_daylight": False}])
        # Area check counted separately again, classification
        # unchanged: verified 1 (declared 28), mismatched 1
        # (12 vs declared 6, tolerance 0.05).
        self.assertEqual(
            g["self_report_evidence_area_check_counts"], {
                "verified": 1,
                "mismatched_area_cited": 1,
                "unknown_room_cited": 0,
                "no_area_citation": 0,
                "program_unavailable": 0})
        self.assertEqual(
            g["self_report_evidence_area_verified_"
              "gene_ids"], ["roof_hierarchy"])
        self.assertEqual(
            g["self_report_evidence_area_mismatched_"
              "gene_ids"], ["painting_caisson"])
        self.assertEqual(
            g["self_report_evidence_area_mismatched_"
              "statements"],
            [{"room_id": "bath", "area_m2": 12.0,
              "declared_target_area_m2": 6.0,
              "tolerance_m2": 0.05}])
        self.assertEqual(
            agg["self_report_evidence_area_check_counts"]
            ["verified"], 1)
        self.assertEqual(
            agg["self_report_evidence_area_mismatched_"
                "statements"],
            [{"room_id": "bath", "area_m2": 12.0,
              "declared_target_area_m2": 6.0,
              "tolerance_m2": 0.05}])
        # Floor check counted separately again,
        # classification unchanged: verified 1 (declared 0),
        # mismatched 1 (1 vs declared 0, discrete).
        self.assertEqual(
            g["self_report_evidence_floor_check_counts"], {
                "verified": 1,
                "mismatched_floor_cited": 1,
                "unknown_room_cited": 0,
                "no_floor_citation": 0,
                "program_unavailable": 0})
        self.assertEqual(
            g["self_report_evidence_floor_verified_"
              "gene_ids"], ["roof_hierarchy"])
        self.assertEqual(
            g["self_report_evidence_floor_mismatched_"
              "gene_ids"], ["painting_caisson"])
        self.assertEqual(
            g["self_report_evidence_floor_mismatched_"
              "statements"],
            [{"room_id": "bath", "floor": 1,
              "declared_floor": 0}])
        self.assertEqual(
            agg["self_report_evidence_floor_check_counts"]
            ["verified"], 1)
        self.assertEqual(
            agg["self_report_evidence_floor_mismatched_"
                "statements"],
            [{"room_id": "bath", "floor": 1,
              "declared_floor": 0}])
        # Entrance-edge check counted separately again,
        # classification unchanged: verified 1 (declared
        # south), mismatched 1 (north vs declared south,
        # discrete).
        self.assertEqual(
            g["self_report_evidence_entrance_edge_"
              "check_counts"], {
                "verified": 1,
                "mismatched_entrance_edge_cited": 1,
                "no_entrance_edge_citation": 0,
                "program_unavailable": 0})
        self.assertEqual(
            g["self_report_evidence_entrance_edge_"
              "verified_gene_ids"], ["roof_hierarchy"])
        self.assertEqual(
            g["self_report_evidence_entrance_edge_"
              "mismatched_gene_ids"], ["painting_caisson"])
        self.assertEqual(
            g["self_report_evidence_entrance_edge_"
              "mismatched_statements"],
            [{"entrance_edge": "north",
              "declared_entrance_edge": "south"}])
        self.assertEqual(
            agg["self_report_evidence_entrance_edge_"
                "check_counts"]["verified"], 1)
        self.assertEqual(
            agg["self_report_evidence_entrance_edge_"
                "mismatched_statements"],
            [{"entrance_edge": "north",
              "declared_entrance_edge": "south"}])
        # Site-value check counted separately again,
        # classification unchanged: verified 1 (declared
        # width 12 / floor cap 1), mismatched 1 (15 m
        # outside tolerance, 3 floors vs declared cap 1).
        self.assertEqual(
            g["self_report_evidence_site_check_counts"], {
                "verified": 1,
                "mismatched_site_cited": 1,
                "no_site_citation": 0,
                "program_unavailable": 0})
        self.assertEqual(
            g["self_report_evidence_site_verified_"
              "gene_ids"], ["roof_hierarchy"])
        self.assertEqual(
            g["self_report_evidence_site_mismatched_"
              "gene_ids"], ["painting_caisson"])
        self.assertEqual(
            g["self_report_evidence_site_mismatched_"
              "statements"],
            [{"field": "site_width_m", "value": 15.0,
              "declared_value_m": 12.0,
              "tolerance_m": 0.06},
             {"field": "site_floors", "value": 3,
              "declared_max_floors": 1}])
        self.assertEqual(
            agg["self_report_evidence_site_check_counts"]
            ["verified"], 1)
        self.assertEqual(
            agg["self_report_evidence_site_mismatched_"
                "statements"],
            [{"field": "site_width_m", "value": 15.0,
              "declared_value_m": 12.0,
              "tolerance_m": 0.06},
             {"field": "site_floors", "value": 3,
              "declared_max_floors": 1}])
        # Increment 226 stair-core face: house declares no
        # core, so no citation counted for the partial
        # claim and the gap claim's east citation
        # mismatches the absent declaration.
        self.assertEqual(
            g["self_report_evidence_stair_core_check_counts"],
            {"verified": 0,
             "mismatched_stair_core_cited": 1,
             "no_stair_core_citation": 1,
             "program_unavailable": 0})
        self.assertEqual(
            g["self_report_evidence_stair_core_mismatched_"
              "statements"],
            [{"field": "stair_core_anchor", "value": "east",
              "declared_stair_core": "absent"}])
        self.assertEqual(
            agg["self_report_evidence_stair_core_check_counts"]
            ["mismatched_stair_core_cited"], 1)
        # Increment 112 face coverage side by side (eight
        # faces since 226): the true-evidence report
        # verified on the seven declaration faces and
        # cited no core fact, the false-evidence report
        # mismatched/unknown on every face, counted per
        # face and never merged.
        per = {r["gene_id"]: r["faces"] for r in
               g["self_report_evidence_coverage_per_report"]}
        self.assertEqual(set(per["roof_hierarchy"].values()),
                         {"verified", "no_stair_core_citation"})
        self.assertEqual(len(per["roof_hierarchy"]), 8)
        self.assertNotIn("verified",
                         per["painting_caisson"].values())
        cov = g["self_report_evidence_coverage_face_counts"]
        for face in ("room", "adjacency", "daylight",
                     "area", "floor", "entrance_edge",
                     "site"):
            self.assertEqual(cov[face]["verified"], 1, face)
            self.assertEqual(
                agg["self_report_evidence_coverage_"
                    "face_counts"][face]["verified"], 1, face)
        # The claim did not leak into emission: emitted ids
        # are scene signals only, roof_hierarchy has none.
        self.assertNotIn("roof_hierarchy",
                         g["partial_emitted_ids"])
        # Increment 118 scene diff: roof_hierarchy has no
        # registered signal, so both rounds read
        # unbindable_no_scene_signal and credit nothing; the
        # gap report earns no diff credit either. First
        # round baseline is named absent, second round
        # diffs against round one -- still unbindable.
        for prefix in ("scene_diff_",
                       "scene_diff_second_round_"):
            self.assertEqual(
                g[prefix + "counts"]
                ["unbindable_no_scene_signal"], 1, prefix)
            self.assertEqual(
                g[prefix + "counts"]
                ["not_self_reported_no_diff_credit"], 1,
                prefix)
            self.assertEqual(g[prefix + "credited_count"], 0)
            self.assertEqual(g[prefix + "credited_ids"], [])
            self.assertEqual(g[prefix + "mismatches"], [])
            self.assertTrue(
                g[prefix + "receipt_matches_recomputed"])
        self.assertEqual(g["scene_diff_baseline_basis"],
                         "no_previous_snapshot_in_session")
        self.assertTrue(g["scene_diff_second_round_"
                          "baseline_basis"].startswith(
                              "previous_snapshot_version_1_"))
        self.assertEqual(agg["scene_diff_credited_count"], 0)
        self.assertEqual(
            agg["scene_diff_second_round_credited_count"], 0)
        self.assertEqual(
            agg["cases_with_scene_diff_mismatch"], [])

    def test_scene_diff_rule_mode_and_tamper_named(self):
        # Increment 118: rule mode makes no claims, so both
        # rounds' diff counts are all zero and match the
        # harness recomputation; a forged credited count or
        # a missing receipt reads as a named mismatch.
        r = run_eval("rule", cases=FIXED_INTENT_SET[:2])
        agg = r["summary_by_dimension"]["gene_expression"]
        self.assertEqual(agg["cases_with_scene_diff_mismatch"],
                         [])
        self.assertEqual(agg["scene_diff_credited_count"], 0)
        self.assertEqual(
            agg["scene_diff_second_round_credited_count"], 0)
        for c in r["cases"]:
            g = c["dimensions"]["gene_expression"]
            self.assertEqual(g["scene_diff_mismatches"], [])
            self.assertEqual(
                g["scene_diff_second_round_mismatches"], [])
            self.assertEqual(
                sum(g["scene_diff_counts"].values()), 0)
            self.assertIn("diff_bound_signal_increased",
                          g["note"])
        scene = types.SimpleNamespace(sweeps=[], instances=[],
                                      shells=[])
        honest_expr = partial_gene_expression_receipt(
            "plain", scene)
        decision = types.SimpleNamespace(
            style_id="plain", gene_audit={},
            partial_gene_expression=honest_expr,
            gene_deepening_self_report=None,
            gene_self_report_scene_diff=None)
        result = types.SimpleNamespace(decision=decision,
                                       scene=scene,
                                       degradations=[])
        dim = _gene_expression_dimension(result)
        self.assertEqual(dim["scene_diff_mismatches"],
                         ["scene_diff_receipt_missing"])
        self.assertFalse(
            dim["scene_diff_receipt_matches_recomputed"])
        self.assertEqual(
            dim["scene_diff_second_round_mismatches"],
            ["scene_diff_second_round_not_run"])

    def test_gene_selection_dimension_rule_mode(self):
        r = run_eval("rule")
        agg = r["summary_by_dimension"]["gene_selection"]
        self.assertEqual(agg["expected_gene_checked_count"], 2)
        self.assertEqual(agg["expected_gene_matched_count"], 2)
        self.assertEqual(agg["auto_arbitrated_count"], 0)
        # Finding, pinned as reported not tuned away: the generic
        # machiya prompt retrieves zero *direct* intent matches
        # because its terms are style-generic. Increment 93:
        # its use word 咖啡馆 recovers two commercial genes via
        # the declared program lexicon, counted separately as
        # program_match -- zero direct stays zero, coverage
        # fallback drops from 6 to 0.
        self.assertEqual(agg["zero_intent_match_cases"],
                         ["kyoto-machiya-cafe"])
        self.assertEqual(agg["program_match_count"], 2)
        self.assertEqual(agg["coverage_fallback_count"], 0)
        kyoto = next(c for c in r["cases"]
                     if c["case_id"] == "kyoto-machiya-cafe")
        kg = kyoto["dimensions"]["gene_selection"]
        self.assertEqual(kg["program_match_count"], 2)
        self.assertEqual(
            kg["program_expansions"][0]["program_word"], "咖啡馆")
        self.assertLess(agg["brief_chars"],
                        agg["full_set_brief_chars"])
        # Increment 98: rule planner faced no proposal; every
        # conflict counts not_consulted by name, none addressed
        # or silently dropped.
        self.assertGreater(agg["conflict_proposal_count"], 0)
        self.assertEqual(agg["conflict_not_consulted_count"],
                         agg["conflict_proposal_count"])
        self.assertEqual(agg["conflict_addressed_by_name_count"], 0)
        self.assertEqual(
            agg["conflict_unresolved_not_addressed_count"], 0)
        for c in r["cases"]:
            g = c["dimensions"]["gene_selection"]
            # Rule planner never records consulting the subset;
            # harness recomputation must not claim otherwise.
            self.assertFalse(g["planner_recorded_selection"])
            self.assertIsNone(g["recorded_matches_recomputed"])
            if g["available"]:
                self.assertEqual(g["selection_source"],
                                 "harness_recomputed_for_eval")
                self.assertEqual(
                    g["unresolved_conflict_count"],
                    g["conflict_proposal_count"])

    def test_iteration_context_dimension_rule_mode(self):
        r = run_eval("rule")
        agg = r["summary_by_dimension"]["iteration_context"]
        self.assertEqual(agg["cases_with_history"], 8)
        self.assertEqual(agg["cases_with_mismatch"], [])
        self.assertEqual(agg["invariant_matched_count"],
                         agg["invariant_checked_count"])
        # Focus + withheld = every partial gene from round one;
        # trimming names the withheld, it does not drop them.
        self.assertEqual(
            agg["partial_focus_count"]
            + agg["partial_withheld_count"],
            r["summary_by_dimension"]["gene_expression"]
            ["partial_count"])
        self.assertEqual(agg["gap_count"], 23)
        # Rule planner never supplies the brief to an LLM prompt;
        # recomputation must not claim it did.
        self.assertEqual(agg["planner_recorded_cases"], 0)
        for c in r["cases"]:
            d = c["dimensions"]["iteration_context"]
            self.assertTrue(d["available"])
            self.assertFalse(
                d["planner_recorded_iteration_context"])
            self.assertIsNone(d["recorded_matches_recomputed"])
            self.assertEqual(d["style_basis"],
                             "actual_style_mirrors_llm_path")
            self.assertIn("no fixture injected",
                          d["history_source"])
        # Increments 95/96: candidate + site probes add rounds;
        # provenance names the honest total instead of the old
        # two-call figure. Increment 137: masterplan rounds cost
        # composition + per-building bespoke calls, worst 45.
        self.assertIn("up to five design rounds per case",
                      r["provenance"]["candidate_probe_per_case"])
        self.assertIn("worst case is 45 BYOK calls",
                      r["provenance"]["candidate_probe_per_case"])
        self.assertIn("not an architect preference",
                      r["provenance"]["candidate_probe_per_case"])
        # Candidate selection carry (increment 95), asserted on
        # this same full run: before the fix the following
        # round carried no comparison at all.
        cand = r["summary_by_dimension"]["candidate_selection"]
        self.assertEqual(cand["cases_with_carried_selection"], 8)
        self.assertEqual(cand["cases_with_mismatch"], [])
        self.assertEqual(cand["invariant_checked_count"], 96)
        self.assertEqual(cand["invariant_matched_count"], 96)
        self.assertEqual(cand["non_selected_reason_count"], 16)
        self.assertEqual(cand["planner_recorded_cases"], 0)
        for c in r["cases"]:
            d = c["dimensions"]["candidate_selection"]
            self.assertTrue(d["available"])
            self.assertEqual(d["origin"], "carried_from_session")
            self.assertEqual(d["source_version"], 1)
            # Harness supplied no reason and invented none.
            self.assertIsNone(d["selection_reason"])
            self.assertEqual(d["selection_reason_source"],
                             "not_provided")
            self.assertIn("not an architect preference",
                          d["probe_selection_basis"])
            self.assertFalse(
                d["planner_recorded_candidate_context"])
            self.assertIsNone(d["recorded_matches_recomputed"])
        # Site strategy (increment 96), same full run: probe
        # facts are harness declarations, all three statuses
        # occur and stay separate in the brief, blocked is not
        # auto-resolved, rule mode records no prompt supply.
        site = r["summary_by_dimension"]["site_strategy"]
        self.assertEqual(site["cases_with_site_probe"], 8)
        self.assertEqual(site["cases_with_mismatch"], [])
        self.assertEqual(site["invariant_checked_count"], 56)
        self.assertEqual(site["invariant_matched_count"], 56)
        self.assertEqual(
            (site["proposed_count"], site["conflict_count"],
             site["blocked_count"]), (32, 16, 8))
        self.assertEqual(site["planner_recorded_cases"], 0)
        self.assertIn("not the user's site",
                      r["provenance"]["site_probe_per_case"])
        for c in r["cases"]:
            d = c["dimensions"]["site_strategy"]
            self.assertTrue(d["available"])
            self.assertIn("not the user's site",
                          d["probe_facts_basis"])
            self.assertEqual(
                d["strategy_ids_by_status"]["blocked"],
                ["terrain_stepped_section"])
            self.assertIn("borrow_view_s_blocked",
                          d["strategy_ids_by_status"]["conflict"])
            self.assertFalse(d["planner_recorded_site_strategy"])
            self.assertIsNone(d["recorded_matches_recomputed"])

    def test_site_strategy_probe_facts_named_not_user_site(self):
        # Fast single-case pin (increment 96): probe facts are
        # harness declarations, blocked stays blocked, and rule
        # mode records no prompt supply to claim otherwise.
        d = _site_strategy_dimension(FIXED_INTENT_SET[0], "rule")
        self.assertEqual(d["mismatches"], [])
        self.assertIn("not the user's site", d["probe_facts_basis"])
        self.assertEqual(d["entrance_source"],
                         "caller-stated (probe declaration)")
        self.assertFalse(d["planner_recorded_site_strategy"])
        self.assertIsNone(d["recorded_matches_recomputed"])

    def test_gene_selection_mismatch_and_no_gene_set_named(self):
        withheld = EvalCase(
            "probe", "京都町家咖啡馆", {},
            expected_style="kyoto_machiya",
            expected_gene_ids=("koshi_lattice",))
        r = run_eval("rule", cases=[withheld])
        g = r["cases"][0]["dimensions"]["gene_selection"]
        self.assertEqual(g["mismatches"], ["gene:koshi_lattice"])
        self.assertEqual(
            r["summary_by_dimension"]["gene_selection"]
            ["cases_with_mismatch"], ["probe"])
        no_set = EvalCase(
            "probe2", "住宅", {}, expected_style="plain",
            expected_gene_ids=("axis_courtyard",))
        r2 = run_eval("rule", cases=[no_set])
        g2 = r2["cases"][0]["dimensions"]["gene_selection"]
        self.assertFalse(g2["available"])
        self.assertIn("nothing borrowed", g2["reason"])
        self.assertEqual(g2["mismatches"], ["gene:axis_courtyard"])

    def test_mismatch_reported_by_field_not_hidden(self):
        case = EvalCase("probe", "中式合院住宅", {},
                        expected_style="classical")
        r = run_eval("rule", cases=[case])
        intent = r["cases"][0]["dimensions"]["intent"]
        self.assertEqual(intent["mismatches"], ["style_id"])
        self.assertEqual(intent["checks"][0]["actual"], "neo_chinese")
        self.assertEqual(
            r["summary_by_dimension"]["intent"]
            ["cases_with_mismatch"], ["probe"])

    # Increment 171: intent hits split by who chose the value.
    def test_intent_attribution_rule_prior_not_llm_credit(self):
        case = EvalCase("probe", "中式合院住宅", {},
                        expected_style="neo_chinese",
                        expected_typology="u_courtyard",
                        expected_masterplan=False)
        r = run_eval("rule", cases=[case])
        intent = r["cases"][0]["dimensions"]["intent"]
        self.assertEqual(intent["matched_count"], 3)
        self.assertEqual(
            intent["llm_decision_applied_matched_count"], 0)
        bases = {c["field"]: c["credit_basis"]
                 for c in intent["checks"]}
        self.assertEqual(bases["style_id"],
                         "rule_prior_no_llm_consulted")
        self.assertEqual(
            bases["is_masterplan"],
            "brief_detection_prior_not_llm_decision")
        self.assertFalse(any(c["llm_decision_credited"]
                             for c in intent["checks"]))
        summary = r["summary_by_dimension"]["intent"]
        self.assertEqual(
            summary["llm_decision_applied_matched_count"], 0)
        self.assertEqual(
            summary["matched_by_credit_basis"]
            ["rule_prior_no_llm_consulted"], 2)
        self.assertIn("not retroactively relabelled",
                      r["provenance"]["intent_attribution"])

    def _run_llm_intent_case(self, choice):
        def fake(prompt, style_context=None,
                 site_strategy_context=None,
                 iteration_context=None,
                 parti_decision_context=None):
            return ProgramTranslation(
                program=house(), capability_gaps=[],
                parti_decision=choice)
        case = EvalCase("probe", "高技派办公塔楼", {},
                        expected_style="high_tech",
                        expected_typology="podium_tower")
        with mock.patch.dict(os.environ, _FAKE_LLM_ENV), \
                mock.patch.object(agent, "translate_description",
                                  fake):
            return run_eval("llm", cases=[case])

    def test_intent_attribution_llm_applied_credited(self):
        r = self._run_llm_intent_case(PartiDecisionChoice(
            "high_tech", "podium_tower", "钢与玻璃幕墙"))
        intent = r["cases"][0]["dimensions"]["intent"]
        self.assertEqual(intent["matched_count"], 2)
        self.assertEqual(
            intent["llm_decision_applied_matched_count"], 2)
        for check in intent["checks"]:
            self.assertEqual(check["credit_basis"],
                             "llm_decision_applied")
            self.assertTrue(check["llm_decision_credited"])
            self.assertIn(check["prior_source"],
                          ("keyword_match", "default"))
            self.assertEqual(check["llm_agrees_with_prior"],
                             check["llm_chosen_value"]
                             == check["prior_value"])
        self.assertEqual(
            r["summary_by_dimension"]["intent"]
            ["matched_by_credit_basis"]["llm_decision_applied"], 2)

    def test_intent_attribution_absent_decision_prior_not_credited(
            self):
        # Prior default neo_chinese/u_courtyard misses both
        # expectations; even had it hit, no LLM credit.
        r = self._run_llm_intent_case(None)
        intent = r["cases"][0]["dimensions"]["intent"]
        self.assertEqual(
            intent["llm_decision_applied_matched_count"], 0)
        self.assertEqual(
            intent["llm_decision_applied_checked_count"], 0)
        for check in intent["checks"]:
            self.assertEqual(
                check["credit_basis"],
                "llm_decision_absent_or_invalid_"
                "prior_retained_named")
            self.assertFalse(check["llm_decision_credited"])
            self.assertIsNone(check["llm_chosen_value"])

    # Increment 199: hits split by catalogue knowledge supplied.
    def test_intent_knowledge_basis_applied_index_only_and_catalogue(
            self):
        r = self._run_llm_intent_case(PartiDecisionChoice(
            "high_tech", "podium_tower", "钢与玻璃幕墙"))
        intent = r["cases"][0]["dimensions"]["intent"]
        kb = {c["field"]: c["knowledge_basis"]
              for c in intent["checks"]}
        # The keyword prior for this prompt is not high_tech
        # (the table has 高科技, not 高技派 -- the increment-169
        # miss), so the model switched style on the compact
        # index alone; typology was chosen from the
        # spatial-idea/engine-limits catalogue. Increment 202
        # flip: the fake repeats its decision on the
        # increment-200 re-supply call, so the kept program
        # WAS rebuilt under the chosen style's full brief --
        # the pre-200 label claiming it was never supplied is
        # replaced by the at-choice/resupplied split.
        self.assertEqual(
            kb["style_id"],
            "compact_gene_index_only_for_chosen_style_"
            "at_choice_full_brief_resupplied_for_program")
        self.assertEqual(
            kb["typology"],
            "typology_catalogue_spatial_idea_and_engine_limits")
        self.assertEqual(
            sum(intent["matched_by_knowledge_basis"].values()), 2)
        summary = r["summary_by_dimension"]["intent"]
        self.assertEqual(
            summary["matched_by_knowledge_basis"]
            ["typology_catalogue_spatial_idea_and_engine_limits"],
            1)
        self.assertIn("index completeness",
                      intent["attribution_note"])
        self.assertIn("knowledge_basis",
                      r["provenance"]["intent_attribution"])

    def _run_llm_resupply_case(self, first_choice, second):
        calls = {"n": 0}

        def fake(prompt, **kw):
            calls["n"] += 1
            # The re-supply call is the one told the decision
            # was already made; later eval probe rounds call
            # again as fresh first calls.
            if "already decided" in (
                    kw.get("parti_decision_context") or ""):
                return second()
            return ProgramTranslation(
                program=house(), capability_gaps=[],
                parti_decision=first_choice)
        case = EvalCase("probe", "高技派办公塔楼", {},
                        expected_style=first_choice.style_id,
                        expected_typology="podium_tower")
        with mock.patch.dict(os.environ, _FAKE_LLM_ENV), \
                mock.patch.object(agent, "translate_description",
                                  fake):
            return run_eval("llm", cases=[case])

    def test_resupply_failed_basis_no_false_mismatch(self):
        # Increment 202: re-supply failure keeps the first
        # program with supplied=[] recorded by design; the
        # eval recomputation must not flag that honest record,
        # and knowledge_basis must name the failure instead of
        # sharing the applied label.
        def second():
            raise LlmTransportError("connection dropped")
        r = self._run_llm_resupply_case(
            PartiDecisionChoice("high_tech", "podium_tower", "x"),
            second)
        case = r["cases"][0]
        kb = {c["field"]: c["knowledge_basis"] for c in
              case["dimensions"]["intent"]["checks"]}
        self.assertEqual(
            kb["style_id"],
            "compact_gene_index_only_for_chosen_style_"
            "at_choice_resupply_failed_full_brief_"
            "not_supplied_to_kept_program")
        gene = case["dimensions"]["gene_expression"]
        self.assertEqual(
            gene["self_report_supplied_partial_ids_recomputed"],
            [])
        self.assertEqual(gene["self_report_mismatches"], [])

    def test_resupply_rejected_knowledge_basis_named(self):
        def second():
            return ProgramTranslation(
                program=house(), capability_gaps=[],
                parti_decision=PartiDecisionChoice(
                    "classical", "bar", "changed"))
        r = self._run_llm_resupply_case(
            PartiDecisionChoice("high_tech", "podium_tower", "x"),
            second)
        case = r["cases"][0]
        kb = {c["field"]: c["knowledge_basis"] for c in
              case["dimensions"]["intent"]["checks"]}
        self.assertEqual(
            kb["style_id"],
            "compact_gene_index_only_for_chosen_style_"
            "at_choice_resupply_rejected_full_brief_"
            "not_supplied_to_kept_program")
        self.assertEqual(
            case["dimensions"]["gene_expression"]
            ["self_report_mismatches"], [])

    def test_chosen_no_gene_set_no_false_mismatch(self):
        # Increment 202: switching to plain (no gene set)
        # records supplied=[]; recomputing None from the
        # absent gene set flagged a false mismatch.
        def second():  # never called: no gene set to re-supply
            raise AssertionError("second call spent")
        r = self._run_llm_resupply_case(
            PartiDecisionChoice("plain", "podium_tower", "x"),
            second)
        case = r["cases"][0]
        kb = {c["field"]: c["knowledge_basis"] for c in
              case["dimensions"]["intent"]["checks"]}
        self.assertEqual(
            kb["style_id"],
            "no_gene_set_for_chosen_style_named_in_index")
        gene = case["dimensions"]["gene_expression"]
        self.assertEqual(
            gene["self_report_supplied_partial_ids_recomputed"],
            [])
        self.assertEqual(gene["self_report_mismatches"], [])

    def test_intent_knowledge_basis_prior_style_full_brief(self):
        # Choosing the prior style itself: its full gene
        # brief was in the call, plus the compact index.
        r = self._run_llm_intent_case(PartiDecisionChoice(
            "neo_chinese", "podium_tower", "维持先验风格"))
        intent = r["cases"][0]["dimensions"]["intent"]
        style = [c for c in intent["checks"]
                 if c["field"] == "style_id"][0]
        self.assertEqual(style["prior_value"], "neo_chinese")
        self.assertEqual(style["credit_basis"],
                         "llm_decision_applied")
        self.assertEqual(
            style["knowledge_basis"],
            "full_gene_brief_for_prior_style_plus_"
            "compact_index_all_styles")

    def test_intent_knowledge_basis_rule_and_absent_named(self):
        case = EvalCase("probe", "中式合院住宅", {},
                        expected_style="neo_chinese",
                        expected_masterplan=False)
        r = run_eval("rule", cases=[case])
        kb = {c["field"]: c["knowledge_basis"] for c in
              r["cases"][0]["dimensions"]["intent"]["checks"]}
        self.assertEqual(kb["style_id"],
                         "no_knowledge_supplied_no_llm_consulted")
        self.assertEqual(
            kb["is_masterplan"],
            "no_catalogue_knowledge_brief_detection_only")
        # LLM consulted but no usable decision: knowledge was
        # supplied, decision absent -- named, not blank.
        r2 = self._run_llm_intent_case(None)
        kb2 = {c["field"]: c["knowledge_basis"] for c in
               r2["cases"][0]["dimensions"]["intent"]["checks"]}
        self.assertEqual(
            kb2["style_id"],
            "compact_gene_index_supplied_decision_"
            "absent_or_unknown_id")
        self.assertEqual(
            kb2["typology"],
            "typology_catalogue_spatial_idea_and_engine_limits")

    def test_llm_mode_without_key_blocked_not_scored(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            r = run_eval("llm")
        self.assertEqual(r["status"], "blocked")
        self.assertEqual(r["cases"], [])
        self.assertIn("PARTI_LLM_API_KEY", r["blocked_reason"])
        self.assertNotIn("summary_by_dimension", r)

    def _run_llm_fake_provider(self, side_effect=None,
                               reports=()):
        calls = []

        def fake(prompt, style_context=None,
                 site_strategy_context=None,
                 iteration_context=None,
                 parti_decision_context=None):  # inc.169
            calls.append({
                "style": bool(style_context),
                "site": bool(site_strategy_context),
                "iteration": bool(iteration_context)})
            if side_effect is not None:
                raise side_effect
            return ProgramTranslation(
                program=house(), capability_gaps=[],
                gene_deepening_reports=tuple(reports))

        with mock.patch.dict(os.environ, _FAKE_LLM_ENV), \
                mock.patch.object(agent, "translate_description",
                                  fake):
            result = run_eval("llm",
                              cases=[FIXED_INTENT_SET[0]])
        return result, calls

    def test_llm_recorded_branches_fake_provider(self):
        # First exercise of the llm recorded branches (until now
        # only rule-mode恒 false was pinned). One-case subset:
        # eval cost is real, and a fake provider proves the
        # contract, not LLM quality.
        r, calls = self._run_llm_fake_provider()
        self.assertEqual(r["status"], "ok")
        # Five rounds reach the (fake) provider: style subset
        # every round, iteration brief rounds 2-4, site brief
        # only the site probe round.
        self.assertEqual(len(calls), 5)
        self.assertTrue(all(c["style"] for c in calls))
        self.assertEqual([c["site"] for c in calls],
                         [False, False, False, False, True])
        self.assertEqual([c["iteration"] for c in calls],
                         [False, True, True, True, False])
        case = r["cases"][0]
        honesty = case["dimensions"]["honesty"]
        self.assertTrue(honesty["source_matched"])
        self.assertFalse(honesty["silent_fallback_detected"])
        for dim, flag in _RECORDED_DIMS:
            d = case["dimensions"][dim]
            self.assertTrue(d[flag], dim)
            self.assertTrue(d["recorded_matches_recomputed"], dim)
            # No fallback happened; nothing claims consumption
            # either way.
            self.assertIsNone(
                d["recorded_consumed_by_fallback"], dim)
            self.assertEqual(
                r["summary_by_dimension"][dim]
                ["planner_recorded_cases"], 1, dim)
        # Increment 100: fake provider names no partial gene,
        # so every focus gene is unnamed_no_evidence --
        # deepened-or-ignored indistinguishable, never
        # credited as deepened.
        it = case["dimensions"]["iteration_context"]
        self.assertEqual(
            it["partial_focus_disposition_counts"], {
                "named_in_capability_gaps": 0,
                "unnamed_no_evidence":
                    it["partial_focus_count"],
                "not_consulted": 0})
        self.assertEqual(
            r["summary_by_dimension"]["iteration_context"]
            ["partial_focus_unnamed_no_evidence_count"],
            it["partial_focus_count"])

    def test_llm_masterplan_consulted_not_by_design(self):
        # Increment 135 (flips the 134 pin): the masterplan
        # branch now consults the LLM for composition, so the
        # classical-museum case in llm mode is consulted like a
        # single building -- source llm_planner, never
        # not_consulted_by_design. Fake provider: contract only,
        # not an LLM result.
        case = [c for c in FIXED_INTENT_SET
                if c.case_id == "classical-museum-complex"][0]
        composition = parse_masterplan_json(
            '{"layout": "courtyard_complex",'
            ' "rationale": "axis and plaza",'
            ' "buildings": ['
            '  {"name": "Main Hall", "typology": "bar",'
            '   "style_id": "classical",'
            '   "program_template": "office2",'
            '   "rationale": "north anchor"},'
            '  {"name": "West Wing", "typology": "l_wing",'
            '   "style_id": "classical",'
            '   "program_template": "office",'
            '   "rationale": "frames plaza"}],'
            ' "capability_gaps": []}')
        calls = []

        def fake_mp(*args, **kwargs):
            calls.append(1)
            return composition

        # Increment 137 flips the old pin: the single-building
        # translator now serves each composition building's
        # bespoke program (fake returns the house program).
        bespoke_calls = []

        def fake_single(*args, **kwargs):
            bespoke_calls.append(1)
            from parti.examples import house as _house
            return _house(), []

        with mock.patch.dict(os.environ, _FAKE_LLM_ENV), \
                mock.patch.object(
                    agent, "translate_masterplan_description",
                    fake_mp), \
                mock.patch.object(agent, "translate_description",
                                  fake_single):
            r = run_eval("llm", cases=[case])
        self.assertGreaterEqual(len(calls), 1)
        # 2 buildings per composition round, bespoke each time.
        self.assertEqual(len(bespoke_calls), 2 * len(calls))
        honesty = r["cases"][0]["dimensions"]["honesty"]
        self.assertEqual(honesty["llm_consultation"], "consulted")
        self.assertTrue(honesty["source_matched"])
        self.assertFalse(honesty["not_consulted_by_design"])
        self.assertFalse(honesty["silent_fallback_detected"])
        summary = r["summary_by_dimension"]["honesty"]
        self.assertEqual(summary["silent_fallback_cases"], [])
        self.assertEqual(summary["not_consulted_by_design_cases"],
                         [])

    def test_llm_fallback_fake_provider_named_not_consumed(self):
        r, calls = self._run_llm_fake_provider(
            side_effect=LlmTransportError("fake provider down"))
        self.assertEqual(len(calls), 5)
        case = r["cases"][0]
        honesty = case["dimensions"]["honesty"]
        self.assertFalse(honesty["source_matched"])
        self.assertTrue(honesty["silent_fallback_detected"])
        # Increment 170: fallback reason text archived verbatim
        # (2026-12-30 extended archive had counts only).
        self.assertTrue(any("fake provider down" in reason
                            and "fell back" in reason
                            for reason in honesty["fallback_reasons"]))
        self.assertEqual(
            r["summary_by_dimension"]["honesty"]
            ["silent_fallback_cases"], [case["case_id"]])
        for dim, flag in _RECORDED_DIMS:
            d = case["dimensions"][dim]
            # The briefs were supplied to the attempted call and
            # recorded, but the rule fallback did not consume
            # them -- named False, never silently implied used.
            self.assertTrue(d[flag], dim)
            self.assertTrue(d["recorded_matches_recomputed"], dim)
            self.assertIs(
                d["recorded_consumed_by_fallback"], False, dim)
        # Increment 100: fallback never consumed the iteration
        # brief, so the supplied focus genes are not_consulted.
        it = case["dimensions"]["iteration_context"]
        self.assertEqual(
            it["partial_focus_disposition_counts"]
            ["not_consulted"], it["partial_focus_count"])
        self.assertIn("did_not_consume_iteration_context",
                      it["partial_focus_disposition_basis"])

    def _run_llm_fake_mediterranean(self, gaps=None,
                                    side_effect=None):
        # Mediterranean case carries 4 conflict proposals
        # (increment 98); fake provider, no network, contract
        # only -- not an LLM result.
        def fake(prompt, style_context=None,
                 site_strategy_context=None,
                 iteration_context=None,
                 parti_decision_context=None):  # inc.169
            if side_effect is not None:
                raise side_effect
            return house(), list(gaps or [])
        with mock.patch.dict(os.environ, _FAKE_LLM_ENV), \
                mock.patch.object(agent, "translate_description",
                                  fake):
            return run_eval(
                "llm",
                cases=[next(c for c in FIXED_INTENT_SET
                            if c.case_id
                            == "mediterranean-villa")])

    def test_conflict_disposition_fake_provider_named_vs_not(self):
        from parti.gene_retrieval import select_genes_for_intent
        sel = select_genes_for_intent("mediterranean_villa",
                                      "地中海别墅")
        first_id = sel.conflicts[0].proposal_id
        gap = CapabilityGap(
            GapKind.AMBIGUOUS, "地中海别墅",
            f"冲突 {first_id}：选 hybrid_with_stated_reason，"
            f"理由见方案")
        r = self._run_llm_fake_mediterranean(gaps=[gap])
        g = r["cases"][0]["dimensions"]["gene_selection"]
        self.assertEqual(g["conflict_proposal_count"], 4)
        self.assertEqual(g["conflict_disposition_counts"], {
            "addressed_by_name": 1,
            "unresolved_not_addressed": 3,
            "not_consulted": 0})
        self.assertEqual(
            g["conflict_disposition_basis"],
            "llm_capability_gaps_checked_for_proposal_id")
        agg = r["summary_by_dimension"]["gene_selection"]
        self.assertEqual(agg["conflict_addressed_by_name_count"], 1)
        self.assertEqual(
            agg["conflict_unresolved_not_addressed_count"], 3)
        # No gap naming any proposal: all four unresolved, none
        # pretended handled.
        r2 = self._run_llm_fake_mediterranean()
        g2 = r2["cases"][0]["dimensions"]["gene_selection"]
        self.assertEqual(g2["conflict_disposition_counts"], {
            "addressed_by_name": 0,
            "unresolved_not_addressed": 4,
            "not_consulted": 0})

    def test_conflict_disposition_fallback_not_consulted(self):
        r = self._run_llm_fake_mediterranean(
            side_effect=LlmTransportError("fake provider down"))
        g = r["cases"][0]["dimensions"]["gene_selection"]
        self.assertEqual(g["conflict_disposition_counts"], {
            "addressed_by_name": 0,
            "unresolved_not_addressed": 0,
            "not_consulted": 4})
        self.assertIn("did_not_consume",
                      g["conflict_disposition_basis"])

    def test_site_disposition_fake_provider_named_vs_not(self):
        # Probe round per case: 2 conflict + 1 blocked (inc. 96).
        # Fake provider, no network, contract only.
        gap = CapabilityGap(
            GapKind.AMBIGUOUS, "地中海别墅",
            "main_openings_s：南向开口被邻建挡，改东向")
        r = self._run_llm_fake_mediterranean(gaps=[gap])
        d = r["cases"][0]["dimensions"]["site_strategy"]
        self.assertEqual(d["site_strategy_disposition_counts"], {
            "addressed_by_name": 1,
            "unresolved_not_addressed": 2,
            "not_consulted": 0})
        self.assertEqual(
            d["site_strategy_disposition_basis"],
            "llm_capability_gaps_checked_for_strategy_id")
        agg = r["summary_by_dimension"]["site_strategy"]
        self.assertEqual(
            agg["disposition_addressed_by_name_count"], 1)
        self.assertEqual(
            agg["disposition_unresolved_not_addressed_count"], 2)
        r2 = self._run_llm_fake_mediterranean()
        d2 = r2["cases"][0]["dimensions"]["site_strategy"]
        self.assertEqual(d2["site_strategy_disposition_counts"], {
            "addressed_by_name": 0,
            "unresolved_not_addressed": 3,
            "not_consulted": 0})

    def test_site_disposition_fallback_not_consulted(self):
        r = self._run_llm_fake_mediterranean(
            side_effect=LlmTransportError("fake provider down"))
        d = r["cases"][0]["dimensions"]["site_strategy"]
        self.assertEqual(d["site_strategy_disposition_counts"], {
            "addressed_by_name": 0,
            "unresolved_not_addressed": 0,
            "not_consulted": 3})
        self.assertIn("did_not_consume",
                      d["site_strategy_disposition_basis"])

    def test_validation(self):
        with self.assertRaises(ValueError):
            run_eval("magic")
        with self.assertRaises(ValueError):
            run_eval("rule", cases=[])
        dup = [EvalCase("x", "住宅"), EvalCase("x", "咖啡馆")]
        with self.assertRaises(ValueError):
            run_eval("rule", cases=dup)
        with self.assertRaises(ValueError):
            run_eval("rule", cases=[EvalCase("y", "  ")])

    def test_case_error_isolated(self):
        bad = EvalCase("bad", "住宅",
                       {"site_width_m": "wide"})
        good = FIXED_INTENT_SET[4]
        r = run_eval("rule", cases=[bad, good])
        self.assertEqual(r["cases"][0]["status"], "error")
        self.assertEqual(r["cases"][1]["status"], "ok")
        self.assertEqual(
            r["summary_by_dimension"]["compile"]["error_cases"],
            ["bad"])

    def test_server_handler(self):
        r = handle_eval_request(
            {"mode": "rule", "case_ids": ["nordic-timber-house"]})
        self.assertEqual(r["status"], "ok")
        self.assertEqual(len(r["cases"]), 1)
        with self.assertRaises(ValueError):
            handle_eval_request({"case_ids": ["nope"]})
        with self.assertRaises(ValueError):
            handle_eval_request({"mode": "rule", "surprise": 1})
        with mock.patch.dict(os.environ, {}, clear=True):
            blocked = handle_eval_request({"mode": "llm"})
        self.assertEqual(blocked["status"], "blocked")


class BespokeGeneReportEvalTests(unittest.TestCase):
    """Increment 203: the eval archive split the bespoke
    per-building gene self-report channel from the composition
    self_report_* counts (deliberation did in increment 201;
    eval never mentioned bespoke at all, so bespoke invalid
    volume was invisible in a run archive)."""

    def _decision(self, programs, is_masterplan=True):
        return types.SimpleNamespace(
            is_masterplan=is_masterplan,
            masterplan_building_programs=programs)

    def test_channel_states_named(self):
        single = _bespoke_gene_report_eval_fields(
            self._decision(None, is_masterplan=False))
        self.assertEqual(
            single["bespoke_gene_report_channel"],
            "not_masterplan_no_bespoke_channel")
        self.assertEqual(single["bespoke_gene_report_counts"], {})
        self.assertIsNone(
            single["bespoke_gene_report_counts_match_"
                   "recomputed"])
        bare = _bespoke_gene_report_eval_fields(
            self._decision(None))
        self.assertEqual(
            bare["bespoke_gene_report_channel"],
            "masterplan_no_building_programs_recorded_named")
        self.assertEqual(
            bare["bespoke_gene_report_mismatches"], [])

    def test_counts_recomputed_and_invalid_named(self):
        programs = {
            "gene_report_disposition_counts": {
                "supplied_partial_uncredited": 1,
                "invalid_not_partial": 1,
                "malformed_named_uncredited": 1},
            "buildings": [
                {"name": "Main Hall", "source": "llm_bespoke",
                 "gene_deepening_reports_uncredited": 1,
                 "gene_report_disposition": {"reports": [
                     {"gene_id": "roof_hierarchy",
                      "status":
                          "supplied_partial_uncredited"}]}},
                {"name": "West Pavilion",
                 "source": "llm_bespoke",
                 "gene_deepening_reports_uncredited": 1,
                 "gene_report_disposition": {"reports": [
                     {"gene_id": "painting_caisson",
                      "status": "invalid_not_partial"}]}},
                {"name": "South Gatehouse",
                 "source": "llm_bespoke",
                 "gene_deepening_reports_uncredited": 2,
                 "gene_report_disposition": {
                     "reports": [], "error": "duplicate"}},
                # Template fallback: no disposition by design,
                # not a dropped channel.
                {"name": "East Wing",
                 "source": "template_fallback_named"}]}
        fields = _bespoke_gene_report_eval_fields(
            self._decision(programs))
        self.assertEqual(
            fields["bespoke_gene_report_channel"],
            "bespoke_per_building_uncredited_split_from_"
            "composition")
        self.assertEqual(
            fields["bespoke_gene_report_counts"],
            programs["gene_report_disposition_counts"])
        self.assertTrue(
            fields["bespoke_gene_report_counts_match_"
                   "recomputed"])
        self.assertEqual(
            fields["bespoke_gene_report_invalid_buildings"],
            ["West Pavilion", "South Gatehouse"])
        self.assertEqual(
            fields["bespoke_gene_report_mismatches"], [])

    def test_divergences_named_not_implied_matching(self):
        programs = {
            # Recorded tally hides the invalid report.
            "gene_report_disposition_counts": {
                "supplied_partial_uncredited": 1},
            "buildings": [
                {"name": "Main Hall", "source": "llm_bespoke",
                 "gene_deepening_reports_uncredited": 5,
                 "gene_report_disposition": {"reports": [
                     {"gene_id": "painting_caisson",
                      "status": "invalid_not_partial"},
                     {"gene_id": "x", "status": "surprise"}]}},
                {"name": "West Pavilion",
                 "source": "llm_bespoke"}]}
        fields = _bespoke_gene_report_eval_fields(
            self._decision(programs))
        self.assertFalse(
            fields["bespoke_gene_report_counts_match_"
                   "recomputed"])
        joined = " ".join(
            fields["bespoke_gene_report_mismatches"])
        self.assertIn("bespoke_gene_report_counts_mismatch",
                      joined)
        self.assertIn(
            "bespoke_uncredited_count_mismatch:Main Hall",
            joined)
        self.assertIn(
            "bespoke_report_unknown_status:Main Hall:surprise",
            joined)
        self.assertIn(
            "bespoke_row_missing_gene_disposition:"
            "West Pavilion", joined)
        self.assertEqual(
            fields["bespoke_gene_report_counts"],
            {"invalid_not_partial": 1})

    def test_summary_split_from_composition_counts(self):
        r = run_eval("rule", cases=FIXED_INTENT_SET[:1])
        agg = r["summary_by_dimension"]["gene_expression"]
        self.assertEqual(
            agg["bespoke_gene_report_cases_with_channel"], 0)
        self.assertEqual(
            agg["cases_with_bespoke_gene_report_mismatch"], [])
        self.assertTrue(all(
            v == 0
            for v in agg["bespoke_gene_report_counts"].values()))
        g = r["cases"][0]["dimensions"]["gene_expression"]
        self.assertEqual(
            g["bespoke_gene_report_channel"],
            "not_masterplan_no_bespoke_channel")
        self.assertIn(
            "pre-203 archives",
            r["provenance"]["bespoke_self_report_channel"])


class BespokePartiDecisionEvalTests(unittest.TestCase):
    """Increment 204: the eval archive split the bespoke
    parti_decision disposition channel (increment 179) into
    the intent dimension, beside -- never merged into -- the
    intent counts (203 did the gene self-report sibling; a
    masterplan case whose buildings disagreed with the
    composition archived as clean intent hits)."""

    def _decision(self, programs, is_masterplan=True):
        return types.SimpleNamespace(
            is_masterplan=is_masterplan,
            masterplan_building_programs=programs)

    def _row(self, name, status, choice=None, errors=(),
             differing=()):
        return {
            "name": name, "source": "llm_bespoke",
            "parti_decision_not_applied": choice,
            "parti_decision_errors": list(errors),
            "parti_decision_disposition": {
                "status": status,
                "composition_style_id": "neo_chinese",
                "composition_typology": "u_courtyard",
                "differing_fields": list(differing)}}

    def test_channel_states_named(self):
        single = _bespoke_parti_decision_eval_fields(
            self._decision(None, is_masterplan=False))
        self.assertEqual(
            single["bespoke_parti_decision_channel"],
            "not_masterplan_no_bespoke_channel")
        self.assertEqual(
            single["bespoke_parti_decision_counts"], {})
        self.assertIsNone(single[
            "bespoke_parti_decision_counts_match_recomputed"])
        bare = _bespoke_parti_decision_eval_fields(
            self._decision(None))
        self.assertEqual(
            bare["bespoke_parti_decision_channel"],
            "masterplan_no_building_programs_recorded_named")
        self.assertEqual(
            bare["bespoke_parti_decision_mismatches"], [])

    def test_counts_recomputed_and_disagreement_named(self):
        programs = {
            "parti_decision_disposition_counts": {
                "agrees_with_composition_not_applied": 1,
                "disagrees_with_composition_not_applied": 1,
                "malformed_named_not_applied": 1,
                "not_returned": 1},
            "buildings": [
                self._row(
                    "Main Hall",
                    "agrees_with_composition_not_applied",
                    choice={"style_id": "neo_chinese",
                            "typology": "u_courtyard",
                            "rationale": "axis holds"}),
                self._row(
                    "West Pavilion",
                    "disagrees_with_composition_not_applied",
                    choice={"style_id": "nordic_timber",
                            "typology": "u_courtyard",
                            "rationale": "timber light"},
                    differing=[{
                        "field": "style_id",
                        "composition_value": "neo_chinese",
                        "bespoke_value": "nordic_timber"}]),
                self._row(
                    "South Gatehouse",
                    "malformed_named_not_applied",
                    errors=["parti_decision.style_id: "
                            "missing"]),
                self._row("North Wing", "not_returned"),
                # Template fallback: no disposition by
                # design, not a dropped channel.
                {"name": "East Wing",
                 "source": "template_fallback_named"}]}
        fields = _bespoke_parti_decision_eval_fields(
            self._decision(programs))
        self.assertEqual(
            fields["bespoke_parti_decision_channel"],
            "bespoke_per_building_not_applied_split_from_"
            "composition_decision")
        self.assertEqual(
            fields["bespoke_parti_decision_counts"],
            programs["parti_decision_disposition_counts"])
        self.assertTrue(fields[
            "bespoke_parti_decision_counts_match_recomputed"])
        self.assertEqual(fields[
            "bespoke_parti_decision_disagreeing_buildings"],
            ["West Pavilion"])
        self.assertEqual(fields[
            "bespoke_parti_decision_malformed_buildings"],
            ["South Gatehouse"])
        self.assertEqual(
            fields["bespoke_parti_decision_mismatches"], [])

    def test_divergences_named_not_implied_matching(self):
        programs = {
            # Recorded tally hides the disagreement.
            "parti_decision_disposition_counts": {
                "agrees_with_composition_not_applied": 2},
            "buildings": [
                # Status says agrees, verbatim choice
                # disagrees and differing_fields is empty.
                self._row(
                    "Main Hall",
                    "agrees_with_composition_not_applied",
                    choice={"style_id": "nordic_timber",
                            "typology": "u_courtyard",
                            "rationale": "x"}),
                # Malformed without named errors.
                self._row(
                    "South Gatehouse",
                    "malformed_named_not_applied"),
                # Not returned, yet a choice rides along.
                self._row(
                    "North Wing", "not_returned",
                    choice={"style_id": "neo_chinese",
                            "typology": "u_courtyard",
                            "rationale": "x"}),
                {"name": "West Pavilion",
                 "source": "llm_bespoke"}]}
        fields = _bespoke_parti_decision_eval_fields(
            self._decision(programs))
        self.assertFalse(fields[
            "bespoke_parti_decision_counts_match_recomputed"])
        joined = " ".join(
            fields["bespoke_parti_decision_mismatches"])
        for needle in (
                "bespoke_parti_decision_counts_mismatch",
                "bespoke_parti_decision_differing_fields_"
                "mismatch:Main Hall",
                "bespoke_parti_decision_malformed_without_"
                "named_errors:South Gatehouse",
                "bespoke_parti_decision_not_returned_with_"
                "choice_or_errors:North Wing",
                "bespoke_row_missing_parti_decision_"
                "disposition:West Pavilion"):
            self.assertIn(needle, joined)

    def test_summary_split_from_intent_counts(self):
        r = run_eval("rule", cases=FIXED_INTENT_SET[:1])
        agg = r["summary_by_dimension"]["intent"]
        self.assertEqual(
            agg["bespoke_parti_decision_cases_with_channel"],
            0)
        self.assertEqual(
            agg["cases_with_bespoke_parti_decision_"
                "mismatch"], [])
        self.assertTrue(all(
            v == 0 for v in agg[
                "bespoke_parti_decision_counts"].values()))
        i = r["cases"][0]["dimensions"]["intent"]
        self.assertEqual(
            i["bespoke_parti_decision_channel"],
            "not_masterplan_no_bespoke_channel")
        self.assertIn(
            "pre-204 archives",
            r["provenance"]["bespoke_parti_decision_channel"])



class MasterplanCompositionEvalTests(unittest.TestCase):
    """Increment 215: composition provenance split in eval.

    The trace carried composition source/layout/buildings/
    calls since increment 201 and 203/204 split the bespoke
    channels into the archive, but the composition itself
    never entered eval: a fixed-composition fallback round
    and an LLM-composition round archived identically."""

    def _decision(self, composition=None, programs=None,
                  is_masterplan=True,
                  layout="street_block"):
        return types.SimpleNamespace(
            is_masterplan=is_masterplan,
            masterplan_layout=layout,
            masterplan_composition=composition,
            masterplan_building_programs=programs)

    def _composition(self):
        return {
            "schema": "parti-masterplan-composition-v1",
            "layout": "street_block",
            "rationale": "axis holds the street edge",
            "buildings": [
                {"name": "Main Hall",
                 "style_id": "neo_chinese",
                 "typology": "u_courtyard",
                 "program_template": "house",
                 "rationale": "courtyard core"},
                {"name": "West Wing", "style_id": "plain",
                 "typology": "bar",
                 "program_template": "office",
                 "rationale": "quiet bar"}]}

    def _programs(self, calls=3):
        return {"llm_calls_spent": calls,
                "buildings": [{"name": "Main Hall"},
                              {"name": "West Wing"}]}

    def test_channel_states_named(self):
        single = _masterplan_composition_eval_fields(
            self._decision(is_masterplan=False))
        self.assertEqual(
            single["masterplan_composition_channel"],
            "not_masterplan_no_composition_channel")
        self.assertEqual(
            single["masterplan_composition_mismatches"], [])
        bare = _masterplan_composition_eval_fields(
            self._decision())
        self.assertEqual(
            bare["masterplan_composition_channel"],
            "masterplan_no_llm_composition_recorded_named")
        self.assertEqual(
            bare["masterplan_decision_layout"], "street_block")
        self.assertIsNone(
            bare["masterplan_llm_calls_spent_recorded"])
        self.assertEqual(
            bare["masterplan_composition_mismatches"], [])

    def test_composition_split_and_calls_recomputed(self):
        fields = _masterplan_composition_eval_fields(
            self._decision(self._composition(),
                           self._programs()))
        self.assertEqual(
            fields["masterplan_composition_channel"],
            "llm_composition_recorded_split_from_intent_counts")
        self.assertEqual(
            fields["masterplan_composition_layout"],
            "street_block")
        self.assertEqual(
            fields["masterplan_composition_rationale"],
            "axis holds the street edge")
        self.assertEqual(
            fields["masterplan_composition_building_names"],
            ["Main Hall", "West Wing"])
        self.assertEqual(
            fields["masterplan_composition_building_count"], 2)
        self.assertEqual(
            fields["masterplan_composition_counts_by_style"],
            {"neo_chinese": 1, "plain": 1})
        self.assertEqual(
            fields["masterplan_composition_counts_by_typology"],
            {"u_courtyard": 1, "bar": 1})
        self.assertEqual(
            fields["masterplan_composition_counts_by_"
                   "program_template"],
            {"house": 1, "office": 1})
        self.assertEqual(
            fields["masterplan_llm_calls_spent_recorded"], 3)
        self.assertEqual(
            fields["masterplan_llm_calls_spent_recomputed"], 3)
        self.assertTrue(fields[
            "masterplan_llm_calls_spent_match_recomputed"])
        self.assertEqual(
            fields["masterplan_composition_mismatches"], [])

    def test_divergences_named_not_implied_matching(self):
        comp = self._composition()
        comp["layout"] = "courtyard_complex"
        comp["buildings"].append(dict(comp["buildings"][0]))
        comp["buildings"][1].pop("style_id")
        fields = _masterplan_composition_eval_fields(
            self._decision(comp, self._programs(calls=9)))
        self.assertFalse(fields[
            "masterplan_llm_calls_spent_match_recomputed"])
        joined = " ".join(
            fields["masterplan_composition_mismatches"])
        for needle in (
                "masterplan_composition_layout_mismatch",
                "masterplan_composition_duplicate_building:"
                "Main Hall",
                "masterplan_composition_row_without_style_id:"
                "West Wing",
                "masterplan_llm_calls_spent_mismatch",
                "building_program_names_mismatch"):
            self.assertIn(needle, joined)

    def test_orphan_and_malformed_receipts_named(self):
        orphan = _masterplan_composition_eval_fields(
            self._decision(programs=self._programs()))
        self.assertIn(
            "building_programs_without_composition",
            orphan["masterplan_composition_mismatches"])
        no_programs = _masterplan_composition_eval_fields(
            self._decision(self._composition()))
        self.assertIn(
            "building_programs_absent_with_composition",
            no_programs["masterplan_composition_mismatches"])
        self.assertIsNone(no_programs[
            "masterplan_llm_calls_spent_match_recomputed"])
        malformed = _masterplan_composition_eval_fields(
            self._decision(composition="street_block"))
        self.assertEqual(
            malformed["masterplan_composition_channel"],
            "masterplan_composition_malformed_named")
        single = _masterplan_composition_eval_fields(
            self._decision(self._composition(),
                           is_masterplan=False))
        self.assertIn(
            "composition_receipt_on_single_building_round",
            single["masterplan_composition_mismatches"])

    def test_summary_split_from_intent_counts(self):
        r = run_eval("rule", cases=FIXED_INTENT_SET[:1])
        agg = r["summary_by_dimension"]["intent"]
        counts = agg["masterplan_composition_channel_counts"]
        self.assertEqual(
            counts["not_masterplan_no_composition_channel"], 1)
        self.assertEqual(
            counts["llm_composition_recorded_split_from_"
                   "intent_counts"], 0)
        self.assertEqual(
            agg["total_masterplan_composition_buildings"], 0)
        self.assertEqual(
            agg["total_masterplan_llm_calls_spent_recorded"], 0)
        self.assertEqual(
            agg["cases_with_masterplan_composition_mismatch"],
            [])
        i = r["cases"][0]["dimensions"]["intent"]
        self.assertEqual(
            i["masterplan_composition_channel"],
            "not_masterplan_no_composition_channel")
        self.assertIn(
            "Pre-215 archives",
            r["provenance"]["masterplan_composition_channel"])


class LockNoticeCritiqueProposalEvalTests(unittest.TestCase):
    """Increment 206: lock/critique channels split in eval."""

    def test_lock_notice_kinds_recomputed_verbatim(self):
        d = types.SimpleNamespace(lock_notices=[
            "kept locked style 'plain' instead of "
            "'neo_chinese' (user_locked)",
            "ignored locked typology 'castle': not a known "
            "typology",
            "lock 'roof' (kind='x') not applied: rule "
            "planner only honours scope locks "
            "(capability gap)",
            "some future lock wording",
        ])
        f = _lock_notice_eval_fields(d)
        self.assertEqual(f["lock_notice_count"], 4)
        self.assertEqual(f["lock_notices"], d.lock_notices)
        self.assertEqual(f["lock_notice_kind_counts"], {
            "kept_locked": 1, "ignored_locked": 1,
            "not_applied_capability_gap": 1,
            "other_named_wording": 1})
        self.assertEqual(f["lock_notice_mismatches"], [])

    def test_lock_notice_malformed_named_not_dropped(self):
        absent = _lock_notice_eval_fields(
            types.SimpleNamespace())
        self.assertEqual(absent["lock_notice_mismatches"],
                         ["lock_notices_absent_from_decision"])
        bad = _lock_notice_eval_fields(
            types.SimpleNamespace(lock_notices=[42, ""]))
        self.assertEqual(bad["lock_notice_count"], 0)
        self.assertEqual(len(bad["lock_notice_mismatches"]), 2)
        not_list = _lock_notice_eval_fields(
            types.SimpleNamespace(lock_notices="kept locked"))
        self.assertEqual(
            not_list["lock_notice_mismatches"],
            ["lock_notices_malformed_not_a_list"])

    def test_critique_proposals_split_and_withheld(self):
        d = types.SimpleNamespace(
            gene_audit={"gap": [{"id": "gap_gene_x"}]},
            critique_proposals=[
                {"id": "p1", "dimension": "circulation_logic",
                 "action": "adjust_seed", "summary": "s",
                 "args": {}, "requires_confirmation": True},
                {"id": "p2", "dimension": "circulation_logic",
                 "action": "switch_style", "summary": "s",
                 "args": {}, "requires_confirmation": True},
            ])
        degs = [types.SimpleNamespace(detail=(
            "critique proposal 'p9' named gap gene(s) "
            "['gap_gene_x'] and was withheld: gap genes "
            "get no proposal"))]
        f = _critique_proposal_eval_fields(d, degs)
        self.assertEqual(f["critique_proposal_count"], 2)
        self.assertEqual(f["critique_proposal_ids"],
                         ["p1", "p2"])
        self.assertEqual(
            f["critique_proposal_counts_by_dimension"],
            {"circulation_logic": 2})
        self.assertEqual(
            f["critique_proposal_counts_by_action"],
            {"adjust_seed": 1, "switch_style": 1})
        self.assertEqual(
            len(f["critique_proposal_withheld_reasons"]), 1)
        self.assertEqual(f["critique_proposal_mismatches"], [])

    def test_critique_proposal_invariant_divergences_named(self):
        d = types.SimpleNamespace(
            gene_audit={"gap": [{"id": "gap_gene_x"}]},
            critique_proposals=[
                {"id": "p1", "dimension": "d", "action": "a",
                 "summary": "fix gap_gene_x", "args": {},
                 "requires_confirmation": False},
                {"id": "p1", "summary": "s", "args": {},
                 "requires_confirmation": True},
                {"summary": "no id"},
                "not-a-record",
            ])
        f = _critique_proposal_eval_fields(d, [])
        m = f["critique_proposal_mismatches"]
        self.assertTrue(any(
            x.startswith(
                "critique_proposal_names_gap_gene:p1:")
            for x in m), m)
        self.assertIn(
            "critique_proposal_not_confirmation_gated:p1", m)
        self.assertIn(
            "critique_proposal_duplicate_id:p1", m)
        self.assertTrue(any(
            x.startswith(
                "critique_proposal_without_dimension")
            for x in m), m)
        self.assertTrue(any(
            x.startswith("critique_proposal_without_id")
            for x in m), m)
        self.assertTrue(any(
            x.startswith("critique_proposal_not_a_record")
            for x in m), m)

    def test_summary_split_from_honesty_counts(self):
        r = run_eval("rule", cases=FIXED_INTENT_SET[:1])
        agg = r["summary_by_dimension"]["honesty"]
        h = r["cases"][0]["dimensions"]["honesty"]
        self.assertEqual(agg["total_lock_notices"],
                         h["lock_notice_count"])
        self.assertEqual(agg["total_critique_proposals"],
                         h["critique_proposal_count"])
        self.assertEqual(
            agg["cases_with_lock_notice_mismatch"], [])
        self.assertEqual(
            agg["cases_with_critique_proposal_mismatch"], [])
        self.assertIn(
            "Pre-206 archives",
            r["provenance"][
                "lock_notice_and_critique_proposal_"
                "channels"])


if __name__ == "__main__":
    unittest.main()

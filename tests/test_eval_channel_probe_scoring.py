"""Channel probe scoring dimension (increment 235).

Increment 233 predeclared the probe criteria; this pins the
scoring that grades a design result against them from the
decision record alone: explicit declarations credit
brief_required, omitted-brief declarations credit
model_spontaneous, omission in an omitted brief is accepted and
named, and a fallback / absent record is not_scoreable by name
rather than model omission. Fake provider only -- no network.
"""
import unittest
from types import SimpleNamespace
from unittest import mock

import parti.architect_agent as agent
from parti.architect_agent import ArchitectSession, DesignBrief
from parti.eval_harness import (
    CHANNEL_PROBE_SET,
    score_channel_probe,
    summarize_channel_probe_scores,
)
from parti.examples import house
from parti.ir import Degradation, Program, Site

PROBES = {p.case.case_id: p for p in CHANNEL_PROBE_SET}


def _result(**decision_fields):
    base = {
        "source": "llm_planner",
        "llm_program_declaration": None,
        "masterplan_composition": None,
        "masterplan_declared_vs_actual": None,
        "gene_deepening_self_report": None,
    }
    base.update(decision_fields)
    return SimpleNamespace(
        decision=SimpleNamespace(**base),
        degradations=decision_fields.pop("degradations", [])
        if "degradations" in decision_fields else [])


def _decl(rooms, core="absent"):
    return {"schema": "parti-llm-program-declaration-v1",
            "rooms": rooms, "stair_core": core}


class ChannelProbeScoringTests(unittest.TestCase):
    def test_room_floor_explicit_met_and_omitted_miss_named(self):
        rooms = [{"id": "living", "use": "living", "floor": 0},
                 {"id": "bed", "use": "bedroom", "floor": 1}]
        row = score_channel_probe(
            PROBES["probe-room-floor-explicit"],
            _result(llm_program_declaration=_decl(rooms)))
        self.assertEqual(row["verdict"],
                         "criterion_met_brief_required")
        self.assertEqual(row["credit_basis"], "brief_required")
        flat = [dict(r, floor=0) for r in rooms]
        miss = score_channel_probe(
            PROBES["probe-room-floor-explicit"],
            _result(llm_program_declaration=_decl(flat)))
        self.assertEqual(
            miss["verdict"],
            "omitted_despite_explicit_brief_named_miss")
        accepted = score_channel_probe(
            PROBES["probe-room-floor-omitted"],
            _result(llm_program_declaration=_decl(flat)))
        self.assertEqual(
            accepted["verdict"],
            "omission_accepted_named_not_a_decision")
        spontaneous = score_channel_probe(
            PROBES["probe-room-floor-omitted"],
            _result(llm_program_declaration=_decl(rooms)))
        self.assertEqual(spontaneous["credit_basis"],
                         "model_spontaneous")

    def test_stair_core_anchor_graded_as_declared(self):
        west = _decl([], {"anchor": "west", "width_m": 2.4,
                          "depth_m": 5.4})
        row = score_channel_probe(
            PROBES["probe-stair-core-explicit"],
            _result(llm_program_declaration=west))
        self.assertEqual(row["verdict"],
                         "criterion_met_brief_required")
        east = _decl([], {"anchor": "east", "width_m": 2.4,
                          "depth_m": 5.4})
        wrong = score_channel_probe(
            PROBES["probe-stair-core-explicit"],
            _result(llm_program_declaration=east))
        self.assertEqual(
            wrong["verdict"],
            "declared_but_criterion_not_met_named")

    def test_absent_record_not_scoreable_not_omission(self):
        row = score_channel_probe(
            PROBES["probe-density-explicit"],
            _result(source="rule_planner"))
        self.assertEqual(
            row["verdict"],
            "not_scoreable_record_absent_named")
        self.assertEqual(row["declaration_status"],
                         "not_recorded")

    def test_density_values_read_as_stated(self):
        comp = {"min_building_spacing_m": 12,
                "max_coverage_ratio": 0.35}
        row = score_channel_probe(
            PROBES["probe-density-explicit"],
            _result(masterplan_composition=comp))
        self.assertEqual(row["verdict"],
                         "criterion_met_brief_required")
        self.assertEqual(row["enforcement_tier"],
                         "declared_check_only")
        partial = score_channel_probe(
            PROBES["probe-density-explicit"],
            _result(masterplan_composition={
                "min_building_spacing_m": 12,
                "max_coverage_ratio": None}))
        self.assertEqual(
            partial["verdict"],
            "declared_but_criterion_not_met_named")
        omitted = score_channel_probe(
            PROBES["probe-density-omitted"],
            _result(masterplan_composition={
                "min_building_spacing_m": None,
                "max_coverage_ratio": None}))
        self.assertEqual(
            omitted["verdict"],
            "omission_accepted_named_not_a_decision")

    def test_corridor_half_width_not_converted_for_model(self):
        row = score_channel_probe(
            PROBES["probe-corridor-setback-explicit"],
            _result(masterplan_composition={
                "corridor_half_width_m": 8,
                "setback_height_factor": 0.5}))
        self.assertEqual(
            row["verdict"],
            "declared_but_criterion_not_met_named")
        met = score_channel_probe(
            PROBES["probe-corridor-setback-explicit"],
            _result(masterplan_composition={
                "corridor_half_width_m": 4,
                "setback_height_factor": 0.5}))
        self.assertEqual(met["verdict"],
                         "criterion_met_brief_required")

    def test_evidence_mismatch_named_even_when_omitted(self):
        report = {"evidence_stair_core_check_counts": {
            "verified": 0, "mismatched_stair_core_cited": 1,
            "no_stair_core_citation": 2}}
        row = score_channel_probe(
            PROBES["probe-stair-core-evidence-omitted"],
            _result(gene_deepening_self_report=report))
        self.assertEqual(row["verdict"],
                         "citation_mismatch_named")

    def test_bespoke_refit_system_guarantee_no_model_credit(self):
        result = _result(masterplan_composition={})
        result.degradations = [Degradation(
            "capability_gap", "slot",
            "Hall bespoke program declared footprint "
            "12.00x10.00m refit to masterplan slot "
            "26.00x20.80m; rooms solved in the slot")]
        row = score_channel_probe(
            PROBES["probe-bespoke-refit-omitted"], result)
        self.assertEqual(row["verdict"],
                         "refits_named_per_building")
        self.assertEqual(
            row["credit_basis"],
            "system_guarantee_no_model_credit")
        none_named = score_channel_probe(
            PROBES["probe-bespoke-refit-omitted"],
            _result(masterplan_composition={}))
        self.assertEqual(none_named["verdict"],
                         "no_refit_named_in_record")

    def test_declared_vs_actual_receipt_rows(self):
        receipt = {"spacing": {
            "declared_m": 10, "effective_basis": "declared",
            "actual_min_m": 11.0, "verdict": "met"}}
        row = score_channel_probe(
            PROBES["probe-declared-vs-actual-explicit"],
            _result(masterplan_declared_vs_actual=receipt))
        self.assertEqual(
            row["verdict"],
            "receipt_present_declared_spacing_shown")
        default_receipt = {"spacing": {
            "declared_m": None,
            "effective_basis": "solver_default",
            "actual_min_m": 5.0, "verdict": "met"}}
        omitted = score_channel_probe(
            PROBES["probe-declared-vs-actual-omitted"],
            _result(masterplan_declared_vs_actual=default_receipt))
        self.assertEqual(
            omitted["verdict"],
            "receipt_present_defaults_named_not_decisions")

    def test_summary_splits_never_merges(self):
        rows = [
            score_channel_probe(
                PROBES["probe-interior-explicit"],
                _result(masterplan_composition={
                    "interior_fitout": True})),
            score_channel_probe(
                PROBES["probe-interior-omitted"],
                _result(masterplan_composition={
                    "interior_fitout": None})),
        ]
        summary = summarize_channel_probe_scores(rows)
        self.assertEqual(summary["case_count"], 2)
        self.assertEqual(
            summary["by_credit_basis"],
            {"brief_required": 1, "no_credit": 1})
        self.assertNotIn("score", summary)

    def test_fake_provider_declaration_reaches_decision_record(self):
        base = house()
        rooms = []
        for room in base.rooms:
            floor = 1 if room.use.value == "bedroom" else 0
            rooms.append(type(room)(
                id=room.id, use=room.use,
                target_area_m2=room.target_area_m2,
                min_width_m=room.min_width_m,
                needs_daylight=room.needs_daylight,
                adjacent_to=tuple(
                    a for a in room.adjacent_to
                    if a in {r.id for r in base.rooms
                             if (r.use.value == "bedroom")
                             == (room.use.value == "bedroom")}),
                floor=floor))
        prog = Program(
            building_type=base.building_type, rooms=rooms,
            site=Site(width_m=30.0, depth_m=24.0, max_floors=2),
            corridor_width_m=base.corridor_width_m,
            stair_core=base.stair_core)
        session = ArchitectSession("probe-scoring-fake")
        with mock.patch.object(agent, "translate_description",
                               return_value=(prog, [])):
            result = session.design(DesignBrief(
                prompt="两层住宅，卧室在二层、客厅厨房在一层，"
                       "30x24米",
                use_llm=True))
        decl = result.decision.llm_program_declaration
        self.assertIsNotNone(decl)
        floors = {r["id"]: r["floor"] for r in decl["rooms"]}
        self.assertEqual(floors["bed_main"], 1)
        self.assertEqual(floors["living"], 0)
        row = score_channel_probe(
            PROBES["probe-room-floor-explicit"], result)
        self.assertEqual(row["verdict"],
                         "criterion_met_brief_required")


    def test_building_footprint_pair_graded_from_record(self):
        # Increment 253: footprint pair predeclared before its
        # real run; scoring reads composition buildings plus the
        # declared-vs-actual placement verdicts.
        comp = {"buildings": [
            {"name": "main", "footprint_width_m": 24.0,
             "footprint_depth_m": 16.0},
            {"name": "annex", "footprint_width_m": 12.0,
             "footprint_depth_m": 10.0},
            {"name": "gate", "footprint_width_m": None,
             "footprint_depth_m": None}]}
        receipt = {"footprints": [
            {"name": "main", "declared_width_m": 24.0,
             "verdict": "honored_as_declared"},
            {"name": "annex", "declared_width_m": 12.0,
             "verdict":
             "capped_to_anchor_named_in_degradations"}]}
        row = score_channel_probe(
            PROBES["probe-building-footprint-explicit"],
            _result(masterplan_composition=comp,
                    masterplan_declared_vs_actual=receipt))
        self.assertEqual(row["verdict"],
                         "criterion_met_brief_required")
        self.assertEqual(row["credit_basis"], "brief_required")
        self.assertEqual(row["enforcement_tier"],
                         "placed_or_capped_named")
        self.assertIn("capped_to_anchor", row["evidence"][0])
        wrong = {"buildings": [
            {"name": "main", "footprint_width_m": 20.0,
             "footprint_depth_m": 16.0}]}
        miss = score_channel_probe(
            PROBES["probe-building-footprint-explicit"],
            _result(masterplan_composition=wrong))
        self.assertEqual(
            miss["verdict"],
            "declared_but_criterion_not_met_named")
        none_declared = {"buildings": [
            {"name": "main", "footprint_width_m": None,
             "footprint_depth_m": None}]}
        omitted_miss = score_channel_probe(
            PROBES["probe-building-footprint-explicit"],
            _result(masterplan_composition=none_declared))
        self.assertEqual(
            omitted_miss["verdict"],
            "omitted_despite_explicit_brief_named_miss")
        accepted = score_channel_probe(
            PROBES["probe-building-footprint-omitted"],
            _result(masterplan_composition=none_declared))
        self.assertEqual(
            accepted["verdict"],
            "omission_accepted_named_not_a_decision")
        spontaneous = score_channel_probe(
            PROBES["probe-building-footprint-omitted"],
            _result(masterplan_composition=comp))
        self.assertEqual(spontaneous["credit_basis"],
                         "model_spontaneous")
        absent = score_channel_probe(
            PROBES["probe-building-footprint-explicit"],
            _result(source="rule_planner"))
        self.assertEqual(
            absent["verdict"],
            "not_scoreable_record_absent_named")


if __name__ == "__main__":
    unittest.main()

"""Increment 201: masterplan composition/disposition summary
on the deliberation trace (same screen as the reasoning chain).

Before this, increments 139/179/180 recorded the composition
self-report channel and per-building dispositions, but the
trace the UE panel presents verbatim never mentioned them.
Fake transports only -- no network, not an LLM result.
"""
import copy
import json
import unittest
from dataclasses import asdict
from unittest import mock

import parti.architect_agent as agent
from parti.architect_agent import ArchitectSession, DesignBrief
from parti.deliberation import (build_deliberation_trace,
                                render_deliberation_trace)
from parti.examples import house
from parti.llm import (GeneDeepeningReport, LlmTransportError,
                       PartiDecisionChoice, ProgramTranslation)
from parti.masterplan_llm import parse_masterplan_json

_GOOD = {
    "layout": "courtyard_complex",
    "rationale": "ceremonial axis",
    "buildings": [
        {"name": "Main Hall", "typology": "u_courtyard",
         "style_id": "neo_chinese", "program_template": "office2",
         "rationale": "north anchor"},
        {"name": "West Pavilion", "typology": "l_wing",
         "style_id": "neo_chinese", "program_template": "house",
         "rationale": "frames the plaza"},
        {"name": "South Gatehouse", "typology": "bar",
         "style_id": "neo_chinese", "program_template": "cafe",
         "rationale": "threshold"},
    ],
    "capability_gaps": [],
    "gene_deepening_reports": [{
        "gene_id": "roof_hierarchy",
        "deepening": "main hall roof carries the hierarchy",
        "program_evidence":
            "layout=courtyard_complex building:[Main Hall]"}],
}


def _stage(decision):
    trace = decision.deliberation_trace
    return trace, {s["stage_id"]: s for s in trace["stages"]}[
        "site_massing"]


class MasterplanSummaryTests(unittest.TestCase):
    def _run(self, translations):
        comp = parse_masterplan_json(json.dumps(_GOOD))
        seq = iter(translations)

        def _next(*a, **k):
            item = next(seq)
            if callable(item):
                return item(*a, **k)
            return item

        with mock.patch.object(
                agent, "translate_masterplan_description",
                return_value=comp), \
                mock.patch.object(
                    agent, "translate_description",
                    side_effect=_next):
            return ArchitectSession("mp-summary").design(
                DesignBrief(
                    prompt="新中式建筑群", use_llm=True,
                    site_width_m=48.0, site_depth_m=42.0))

    def test_summary_names_disagreement_fallback_and_invalid(self):
        def _fail(*a, **k):
            raise LlmTransportError("connection dropped")

        r = self._run([
            # Main Hall: agrees; supplied-partial gene claim.
            ProgramTranslation(
                house(), [],
                parti_decision=PartiDecisionChoice(
                    "neo_chinese", "u_courtyard", "axis holds"),
                gene_deepening_reports=(GeneDeepeningReport(
                    "roof_hierarchy", "stepped tiers",
                    "room:living"),)),
            # West Pavilion: disagrees; gap-gene claim invalid.
            ProgramTranslation(
                house(), [],
                parti_decision=PartiDecisionChoice(
                    "nordic_timber", "l_wing", "timber light"),
                gene_deepening_reports=(GeneDeepeningReport(
                    "painting_caisson", "painted ceiling",
                    "room:living"),)),
            # South Gatehouse: bespoke call fails, named
            # template fallback.
            _fail,
        ])
        trace, stage = _stage(r.decision)
        summary = stage["detail"]["masterplan_summary"]
        self.assertEqual(summary["composition_source"],
                         "llm_composition")
        self.assertEqual(summary["composition_buildings"], [
            "Main Hall", "West Pavilion", "South Gatehouse"])
        self.assertEqual(summary["llm_calls_spent"], 4)
        self.assertEqual(summary["building_program_sources"], {
            "llm_bespoke": ["Main Hall", "West Pavilion"],
            "template_fallback_named": ["South Gatehouse"]})
        self.assertEqual(
            summary["parti_decision_disposition_counts"], {
                "agrees_with_composition_not_applied": 1,
                "disagrees_with_composition_not_applied": 1})
        self.assertEqual(summary["disagreeing_buildings"],
                         ["West Pavilion"])
        self.assertEqual(
            summary["gene_report_disposition_counts"], {
                "supplied_partial_uncredited": 1,
                "invalid_not_partial": 1})
        self.assertEqual(summary["invalid_gene_report_buildings"],
                         ["West Pavilion"])
        # Composition channel counts pass through split, and
        # bespoke claims stay uncredited in the basis.
        self.assertEqual(
            summary["composition_self_report"]["counts"]
            ["self_reported"], 1)
        self.assertIn("unapplied/uncredited", summary["basis"])
        self.assertIsNone(trace["merged_ranking"])
        reason = stage["one_line_reason"]
        self.assertIn("LLM composition 3 栋", reason)
        self.assertIn("West Pavilion", reason)
        self.assertIn("bespoke 自报不记功", reason)
        text = render_deliberation_trace(trace)
        self.assertIn("总图不一致：West Pavilion", text)
        self.assertIn("总图回退：South Gatehouse", text)
        self.assertIn("总图自报：West Pavilion", text)

    def test_single_building_summary_none_reason_untouched(self):
        d = ArchitectSession().design(
            DesignBrief(prompt="一座小住宅")).decision
        _, stage = _stage(d)
        self.assertIsNone(stage["detail"]["masterplan_summary"])
        self.assertNotIn("composition", stage["one_line_reason"])

    def test_fixed_composition_named_not_implied_llm(self):
        # Masterplan without LLM: no composition record; the
        # summary names the absence instead of implying a
        # composition ran.
        d = ArchitectSession().design(DesignBrief(
            prompt="新中式建筑群", site_width_m=48.0,
            site_depth_m=42.0)).decision
        self.assertTrue(d.is_masterplan)
        _, stage = _stage(d)
        summary = stage["detail"]["masterplan_summary"]
        self.assertEqual(summary["composition_source"],
                         "no_llm_composition_recorded")
        self.assertEqual(summary["composition_buildings"], [])
        self.assertIn("无 LLM composition 记录",
                      stage["one_line_reason"])

    def test_malformed_records_refused_by_name(self):
        r = self._run([(house(), [])] * 3)
        rec = asdict(r.decision)
        rec["deliberation_trace"] = None
        orphan = copy.deepcopy(rec)
        orphan["masterplan_composition"] = None
        with self.assertRaisesRegex(
                ValueError, "without a masterplan_composition"):
            build_deliberation_trace(orphan)
        bad_counts = copy.deepcopy(rec)
        bad_counts["masterplan_building_programs"][
            "gene_report_disposition_counts"] = {"x": "one"}
        with self.assertRaisesRegex(
                ValueError, "status -> count"):
            build_deliberation_trace(bad_counts)
        bad_row = copy.deepcopy(rec)
        bad_row["masterplan_building_programs"]["buildings"][0] = {
            "name": "Main Hall"}
        with self.assertRaisesRegex(
                ValueError, "without name/source"):
            build_deliberation_trace(bad_row)


if __name__ == "__main__":
    unittest.main()

"""Increment 214: masterplan catalogue supply receipts on
the deliberation trace.

Increments 177/178 recorded the style gene index and the
typology catalogue supplied to the composition call, marking
consumed_by_fallback=False on fallback, but the trace the UE
panel presents verbatim never read either field: a
failed-and-fell-back round presented like a never-consulted
one, and a successful round never showed per-building style
choices came from an index, not full gene briefs. Fake
transports only -- no network, not an LLM result.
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
from parti.llm import LlmTransportError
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
    ],
    "capability_gaps": [],
    "gene_deepening_reports": [],
}


def _stage(trace):
    return {s["stage_id"]: s for s in trace["stages"]}[
        "site_massing"]


def _summary(decision):
    stage = _stage(decision.deliberation_trace)
    return stage, stage["detail"]["masterplan_catalogue_summary"]


class MasterplanCatalogueSummaryTests(unittest.TestCase):
    def _run_success(self):
        comp = parse_masterplan_json(json.dumps(_GOOD))
        with mock.patch.object(
                agent, "translate_masterplan_description",
                return_value=comp), \
                mock.patch.object(
                    agent, "translate_description",
                    return_value=(house(), [])):
            return ArchitectSession("mp-cat-trace").design(
                DesignBrief(prompt="新中式建筑群", use_llm=True,
                            site_width_m=48.0,
                            site_depth_m=42.0))

    def test_success_names_index_only_supply(self):
        r = self._run_success()
        stage, summary = _summary(r.decision)
        self.assertEqual(summary["channel"], "recorded")
        style = summary["style_catalogue"]
        self.assertEqual(
            style["styles_indexed"],
            r.decision.masterplan_style_catalogue[
                "styles_indexed"])
        self.assertEqual(style["styles_without_gene_set"],
                         ["plain"])
        self.assertEqual(
            style["basis"],
            "compact_gene_index_only_not_full_brief")
        # Success appends no consumed mark: not_recorded,
        # never invented as consumed.
        self.assertIsNone(style["consumed_by_fallback"])
        typo = summary["typology_catalogue"]
        self.assertEqual(
            typo["typologies"],
            r.decision.masterplan_typology_catalogue[
                "typologies"])
        self.assertEqual(summary["inconsistencies"], [])
        self.assertIn("supply does not prove", summary["basis"])
        reason = stage["one_line_reason"]
        self.assertIn("总图风格目录供给", reason)
        self.assertIn("仅索引非全文", reason)
        self.assertIn("总图类型目录供给", reason)
        text = render_deliberation_trace(
            r.decision.deliberation_trace)
        self.assertIn("总图风格目录索引：", text)
        self.assertIn("neo_chinese", text)
        self.assertIn("总图风格目录无基因集：plain", text)
        self.assertIn("总图类型目录：", text)
        self.assertIn("u_courtyard", text)

    def test_fallback_named_not_like_never_consulted(self):
        with mock.patch.object(
                agent, "translate_masterplan_description",
                side_effect=LlmTransportError(
                    "connection dropped")):
            r = ArchitectSession("mp-cat-fb-trace").design(
                DesignBrief(prompt="新中式建筑群", use_llm=True,
                            site_width_m=48.0,
                            site_depth_m=42.0))
        self.assertIsNone(r.decision.masterplan_composition)
        stage, summary = _summary(r.decision)
        self.assertEqual(summary["channel"], "recorded")
        self.assertIs(
            summary["style_catalogue"]["consumed_by_fallback"],
            False)
        self.assertIs(
            summary["typology_catalogue"]
            ["consumed_by_fallback"], False)
        self.assertEqual(summary["inconsistencies"], [])
        reason = stage["one_line_reason"]
        self.assertIn("无 LLM composition 记录", reason)
        self.assertIn(
            "回退未消费（consumed_by_fallback=False", reason)
        text = render_deliberation_trace(
            r.decision.deliberation_trace)
        self.assertIn("固定 composition 未消费该目录", text)

    def test_no_llm_absent_named_not_proof_unsupplied(self):
        d = ArchitectSession().design(DesignBrief(
            prompt="新中式建筑群", site_width_m=48.0,
            site_depth_m=42.0)).decision
        stage, summary = _summary(d)
        self.assertEqual(summary["channel"], "absent_named")
        self.assertIsNone(
            summary["style_catalogue"]["styles_indexed"])
        self.assertIn("总图风格目录回执缺席具名",
                      stage["one_line_reason"])
        self.assertIn("不证明未供给", stage["one_line_reason"])
        text = render_deliberation_trace(d.deliberation_trace)
        self.assertIn("总图类型目录：回执缺席具名", text)

    def test_single_building_summary_none(self):
        d = ArchitectSession().design(
            DesignBrief(prompt="一座小住宅")).decision
        stage, summary = _summary(d)
        self.assertIsNone(summary)
        self.assertNotIn("总图风格目录", stage["one_line_reason"])

    def test_malformed_refused_and_inconsistency_named(self):
        r = self._run_success()
        rec = asdict(r.decision)
        rec["deliberation_trace"] = None
        for mutate, pattern in (
                (lambda c: c["masterplan_style_catalogue"]
                 .update(chars=True),
                 r"masterplan_style_catalogue\.chars"),
                (lambda c: c["masterplan_style_catalogue"]
                 ["styles_without_gene_set"].append(
                     "neo_chinese"),
                 r"both indexed and without a gene set"),
                (lambda c: c["masterplan_typology_catalogue"]
                 .update(consumed_by_fallback="no"),
                 r"consumed_by_fallback must be a bool")):
            bad = copy.deepcopy(rec)
            mutate(bad)
            with self.assertRaisesRegex(ValueError, pattern):
                build_deliberation_trace(bad, degradations=[])
        # Recorded composition + fallback mark: named, not
        # reconciled away.
        odd = copy.deepcopy(rec)
        odd["masterplan_style_catalogue"][
            "consumed_by_fallback"] = False
        trace = build_deliberation_trace(odd, degradations=[])
        stage = _stage(trace)
        summary = stage["detail"][
            "masterplan_catalogue_summary"]
        self.assertEqual(len(summary["inconsistencies"]), 1)
        self.assertIn("目录回执与 composition 记录不一致",
                      stage["one_line_reason"])
        self.assertIn("总图目录不一致：",
                      render_deliberation_trace(trace))
        # Old trace without the summary invents no line.
        old = copy.deepcopy(trace)
        del _stage(old)["detail"][
            "masterplan_catalogue_summary"]
        self.assertNotIn("总图风格目录索引：",
                         render_deliberation_trace(old))


if __name__ == "__main__":
    unittest.main()

"""Increment 205: style/typology decision summary on the
deliberation trace (same screen as the reasoning chain).

Before this, increment 169 recorded prior / LLM decision /
conflicts / locks and increment 200 the gene re-supply
receipt, but the trace the UE panel presents verbatim never
mentioned them. Fake provider only -- no network, not an
LLM result.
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
from parti.llm import PartiDecisionChoice, parse_program_json

PROGRAM = {
    "building_type": "small_office",
    "site": {"width_m": 40, "depth_m": 30, "max_floors": 5},
    "rooms": [{"id": "office", "use": "office",
               "target_area_m2": 200}],
    "capability_gaps": [],
}


def _fake(choice):
    def _translate(prompt, **kw):
        decided = choice
        ctx = kw.get("parti_decision_context") or ""
        if "already decided" in ctx:
            import re
            m = re.search(r"style_id='([^']+)', "
                          r"typology='([^']+)'", ctx)
            assert m, ctx
            decided = PartiDecisionChoice(m.group(1), m.group(2),
                                         "repeat decided")
        t = parse_program_json(json.dumps(PROGRAM))
        return type(t)(program=t.program,
                       capability_gaps=t.capability_gaps,
                       parti_decision=decided)
    return _translate


def _sketch(decision):
    trace = decision.deliberation_trace
    return trace, {s["stage_id"]: s for s in trace["stages"]}[
        "parti_sketch"]


class StyleTypologySummaryTests(unittest.TestCase):
    def test_overrule_conflicts_and_resupply_named(self):
        with mock.patch.object(
                agent, "translate_description",
                _fake(PartiDecisionChoice(
                    "high_tech", "podium_tower",
                    "钢与玻璃幕墙表达高技派"))):
            r = ArchitectSession().design(DesignBrief(
                prompt="高技派办公塔楼", use_llm=True))
        trace, stage = _sketch(r.decision)
        summary = stage["detail"]["style_typology_summary"]
        self.assertEqual(summary["record_status"], "recorded")
        self.assertEqual(
            summary["disposition"],
            "llm_decision_applied_conflicts_with_prior_named")
        # Prior and LLM values stay split, never merged.
        self.assertEqual(summary["prior"]["style_id"],
                         "neo_chinese")
        self.assertEqual(summary["llm_decision"]["style_id"],
                         "high_tech")
        self.assertTrue(summary["conflicts"])
        self.assertEqual(summary["final_mismatched_fields"], [])
        self.assertTrue(summary["gene_resupply"]["status"]
                        .startswith("applied"))
        self.assertEqual(
            summary["choice_knowledge"]["gene_index_basis"],
            "compact_gene_index_only_not_full_brief")
        reason = stage["one_line_reason"]
        self.assertIn("LLM 决定 high_tech/podium_tower", reason)
        self.assertIn("二次供给", reason)
        text = render_deliberation_trace(trace)
        self.assertIn("风格/类型冲突：", text)
        self.assertIsNone(trace["merged_ranking"])

    def test_rule_prior_only_not_credited_to_llm(self):
        d = ArchitectSession().design(DesignBrief(
            prompt="高技派办公塔楼", use_llm=False)).decision
        _, stage = _sketch(d)
        summary = stage["detail"]["style_typology_summary"]
        self.assertEqual(summary["disposition"],
                         "rule_prior_no_llm_consulted")
        self.assertIsNone(summary["llm_decision"])
        self.assertIn("无 LLM 决定记录（不记作 LLM 选择）",
                      stage["one_line_reason"])

    def test_lock_blocked_decision_named(self):
        session = ArchitectSession()
        session.lock("style_id", "style", "classical")
        with mock.patch.object(
                agent, "translate_description",
                _fake(PartiDecisionChoice(
                    "high_tech", "bar", "想换高技派"))):
            r = session.design(DesignBrief(
                prompt="办公楼", use_llm=True))
        _, stage = _sketch(r.decision)
        summary = stage["detail"]["style_typology_summary"]
        self.assertEqual(summary["locked"],
                         {"style_id": "classical"})
        self.assertIn("blocked", summary["disposition"])
        self.assertIn("锁定硬约束", stage["one_line_reason"])

    def test_absent_malformed_and_final_mismatch(self):
        d = ArchitectSession().design(
            DesignBrief(prompt="一座小住宅")).decision
        rec = asdict(d)
        rec["deliberation_trace"] = None

        absent = copy.deepcopy(rec)
        absent["style_typology_decision"] = None
        trace = build_deliberation_trace(absent)
        stage = trace["stages"][0]
        self.assertEqual(
            stage["detail"]["style_typology_summary"]
            ["record_status"], "absent_no_record_named")
        self.assertIn("不冒充 LLM 决策",
                      stage["one_line_reason"])

        malformed = copy.deepcopy(rec)
        malformed["style_typology_decision"]["conflicts"] = "x"
        with self.assertRaisesRegex(ValueError, "must be a list"):
            build_deliberation_trace(malformed)

        mismatched = copy.deepcopy(rec)
        mismatched["style_typology_decision"]["final"][
            "style_id"] = "classical"
        trace = build_deliberation_trace(mismatched)
        stage = trace["stages"][0]
        self.assertEqual(
            stage["detail"]["style_typology_summary"]
            ["final_mismatched_fields"], ["style_id"])
        self.assertIn("记录 final 与实际建成不一致",
                      stage["one_line_reason"])


if __name__ == "__main__":
    unittest.main()

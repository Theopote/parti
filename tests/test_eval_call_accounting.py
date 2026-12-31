"""Increment 217: actual-call accounting in eval archives.

Archives carried the declared worst-case cap but no actual total
across the five design rounds per case, and no gene_resupply
trigger / changed-decision rejection rate. These tests pin the
ledger contract: every round named, unknown never reads as zero,
rates carry numerator+denominator (None at denominator 0).
"""
import os
import types
import unittest
from unittest import mock

import parti.architect_agent as agent
from parti.eval_harness import (FIXED_INTENT_SET, EvalCase,
                                _call_accounting_fields,
                                _round_call_ledger, run_eval)
from parti.examples import house
from parti.llm import PartiDecisionChoice, ProgramTranslation

_FAKE_LLM_ENV = {
    "PARTI_LLM_BASE_URL": "https://fake.invalid",
    "PARTI_LLM_API_KEY": "fake-not-a-key",
    "PARTI_LLM_MODEL": "fake-model",
}
_ROUNDS = ["main", "second", "candidate_probe_selected",
           "candidate_probe_following", "site_probe"]


def _result(source="llm_planner", is_masterplan=False,
            resupply=None, programs=None, degradations=()):
    decision = types.SimpleNamespace(
        source=source, is_masterplan=is_masterplan,
        style_typology_decision=(
            {"gene_resupply": resupply} if resupply else None),
        masterplan_building_programs=programs)
    return types.SimpleNamespace(
        decision=decision,
        degradations=[types.SimpleNamespace(detail=d)
                      for d in degradations])


class CallAccountingTests(unittest.TestCase):
    def test_rule_mode_ledger_five_rounds_zero_calls(self):
        r = run_eval("rule", cases=FIXED_INTENT_SET[:1])
        h = r["cases"][0]["dimensions"]["honesty"]
        self.assertEqual(
            [e["round"] for e in h["llm_call_ledger"]], _ROUNDS)
        self.assertTrue(all(
            e["channel"] == "rule_mode_no_llm_calls"
            and e["actual_calls"] == 0
            for e in h["llm_call_ledger"]))
        self.assertEqual(h["llm_actual_calls_total"], 0)
        self.assertEqual(h["llm_extra_calls_total"], 0)
        # 0/0 is named None, never a 0% trigger rate.
        self.assertEqual(
            h["gene_resupply_trigger_rate"],
            {"numerator": 0, "denominator": 0, "rate": None})
        summary = r["summary_by_dimension"]["honesty"]
        self.assertEqual(summary["total_llm_actual_calls"], 0)
        self.assertTrue(summary["llm_actual_calls_complete"])
        self.assertIn("increment 217",
                      r["provenance"]["call_accounting"])
        self.assertIn("Pre-217 archives",
                      r["provenance"]["call_accounting"])

    def test_fake_llm_actual_total_matches_provider_calls(self):
        calls = []

        def fake(prompt, style_context=None,
                 site_strategy_context=None,
                 iteration_context=None,
                 parti_decision_context=None):
            calls.append(prompt)
            return ProgramTranslation(
                program=house(), capability_gaps=[],
                parti_decision=PartiDecisionChoice(
                    "high_tech", "podium_tower", "钢与玻璃幕墙"))

        case = EvalCase("probe", "高技派办公塔楼", {},
                        expected_style="high_tech",
                        expected_typology="podium_tower")
        with mock.patch.dict(os.environ, _FAKE_LLM_ENV), \
                mock.patch.object(agent, "translate_description",
                                  fake):
            r = run_eval("llm", cases=[case])
        h = r["cases"][0]["dimensions"]["honesty"]
        self.assertEqual(
            [e["round"] for e in h["llm_call_ledger"]], _ROUNDS)
        # The ledger total is the calls actually made, including
        # gene re-supply extras -- not the declared cap.
        self.assertEqual(h["llm_actual_calls_total"], len(calls))
        self.assertGreaterEqual(h["llm_extra_calls_total"], 1)
        trigger = h["gene_resupply_trigger_rate"]
        self.assertEqual(trigger["numerator"],
                         h["llm_extra_calls_total"])
        self.assertGreater(trigger["denominator"], 0)
        rejection = h[
            "gene_resupply_changed_decision_rejection_rate"]
        self.assertEqual(rejection["denominator"],
                         trigger["numerator"])
        summary = r["summary_by_dimension"]["honesty"]
        self.assertEqual(summary["total_llm_actual_calls"],
                         len(calls))
        self.assertEqual(summary["total_llm_extra_calls"],
                         h["llm_extra_calls_total"])
        self.assertEqual(
            summary["cases_with_call_accounting_mismatch"], [])

    def test_resupply_rates_from_status_counts(self):
        ledger = [
            _round_call_ledger("a", _result(resupply={
                "status": "not_needed_style_unchanged",
                "extra_calls": 0}), "llm"),
            _round_call_ledger("b", _result(resupply={
                "status":
                    "applied_second_program_under_chosen_"
                    "style_genes",
                "extra_calls": 1}), "llm"),
            _round_call_ledger("c", _result(resupply={
                "status":
                    "rejected_second_call_changed_decision_"
                    "first_program_kept_named",
                "extra_calls": 1}), "llm"),
            _round_call_ledger("d", _result(resupply={
                "status": "failed_first_program_kept_named",
                "extra_calls": 1}), "llm"),
        ]
        f = _call_accounting_fields(ledger)
        self.assertEqual(f["llm_actual_calls_total"], 7)
        self.assertEqual(f["llm_extra_calls_total"], 3)
        self.assertEqual(f["gene_resupply_trigger_rate"],
                         {"numerator": 3, "denominator": 4,
                          "rate": 0.75})
        self.assertEqual(f["gene_resupply_style_change_rate"],
                         {"numerator": 3, "denominator": 4,
                          "rate": 0.75})
        self.assertEqual(
            f["gene_resupply_changed_decision_rejection_rate"],
            {"numerator": 1, "denominator": 3, "rate": 1 / 3})
        self.assertEqual(f["gene_resupply_failure_rate"],
                         {"numerator": 1, "denominator": 3,
                          "rate": 1 / 3})

    def test_unknown_calls_named_never_zero(self):
        # Consulted single-building round without a resupply
        # receipt: total is None, known minimum beside it.
        ledger = [
            _round_call_ledger("main", _result(), "llm"),
            _round_call_ledger("second", _result(
                source="rule_planner",
                degradations=["LLM unavailable; fell back to "
                              "rule planner"]), "llm"),
        ]
        f = _call_accounting_fields(ledger)
        self.assertIsNone(f["llm_actual_calls_total"])
        self.assertEqual(f["llm_actual_calls_known_minimum"], 1)
        self.assertFalse(f["llm_actual_calls_complete"])
        self.assertTrue(any(
            "without_gene_resupply_receipt" in m
            for m in f["call_accounting_mismatches"]))
        self.assertEqual(ledger[1]["actual_calls"], 1)
        self.assertEqual(
            ledger[1]["channel"],
            "single_building_attempt_failed_rule_fallback")

    def test_masterplan_calls_cross_checked_and_fallback(self):
        ok = _round_call_ledger("main", _result(
            is_masterplan=True,
            programs={"llm_calls_spent": 4,
                      "buildings": [{}, {}, {}]}), "llm")
        self.assertEqual(ok["actual_calls"], 4)
        self.assertEqual(ok["mismatches"], [])
        bad = _round_call_ledger("main", _result(
            is_masterplan=True,
            programs={"llm_calls_spent": 9,
                      "buildings": [{}, {}]}), "llm")
        self.assertTrue(any(
            "llm_calls_spent_mismatch" in m
            for m in bad["mismatches"]))
        fb = _round_call_ledger("main", _result(
            source="rule_planner", is_masterplan=True,
            degradations=["LLM masterplan planning "
                          "unavailable; fell back to fixed "
                          "rule composition"]), "llm")
        self.assertEqual(fb["actual_calls"], 1)
        self.assertEqual(
            fb["channel"],
            "masterplan_composition_attempt_failed_"
            "fixed_fallback")
        unexplained = _round_call_ledger("main", _result(
            source="rule_planner", is_masterplan=True), "llm")
        self.assertIsNone(unexplained["actual_calls"])
        self.assertTrue(unexplained["mismatches"])


if __name__ == "__main__":
    unittest.main()

"""Increment 142: extended eval intent set v2 + coverage receipt.

Pins: v1 fixed set untouched (archives stay comparable), the
extended set is additive and opt-in, its intent-derived
expectations cover every gene style and typology v1 never
exercised, malformed sets are refused by name, and the BYOK cap
for the extended set is 230 worst-case calls since increment
200 (single case 10 with gene re-supply) -- a 115-call cap
(the v1 full-set cap) blocks by name instead of truncating.
No LLM has run the extended set; rule-mode checks here prove the
cases execute, not LLM quality.
"""
import io
import json
import unittest
from contextlib import redirect_stdout

from parti.byok_eval import plan_byok_eval, select_byok_cases
from parti.eval_harness import (EVAL_SET_VERSION,
                                EXTENDED_EVAL_SET_VERSION,
                                EXTENDED_INTENT_SET_V2, EvalCase,
                                FIXED_INTENT_SET,
                                intent_set_coverage, run_eval)


class ExtendedSetTests(unittest.TestCase):
    def test_fixed_set_untouched_and_extended_is_additive(self):
        self.assertEqual(EVAL_SET_VERSION, "intent-set-v1")
        self.assertEqual(len(FIXED_INTENT_SET), 8)
        self.assertEqual(EXTENDED_INTENT_SET_V2[:8],
                         FIXED_INTENT_SET)
        self.assertEqual(len(EXTENDED_INTENT_SET_V2), 16)
        ids = [c.case_id for c in EXTENDED_INTENT_SET_V2]
        self.assertEqual(len(ids), len(set(ids)))

    def test_fixed_coverage_names_the_gaps(self):
        cov = intent_set_coverage(FIXED_INTENT_SET,
                                  EVAL_SET_VERSION)
        self.assertEqual(cov["uncovered_gene_styles"], [
            "art_deco_tower", "brutalist_monolith", "gothic_stone",
            "islamic_courtyard", "southeast_asian_tropical"])
        self.assertEqual(cov["uncovered_typologies"], [
            "bar", "l_wing", "o_courtyard", "stepped_terrace"])
        self.assertEqual(cov["masterplan_case_count"], 1)
        self.assertIn("plain",
                      cov["excluded_from_gene_universe"])
        self.assertNotIn("plain", cov["uncovered_gene_styles"])

    def test_extended_coverage_complete(self):
        cov = intent_set_coverage(EXTENDED_INTENT_SET_V2,
                                  EXTENDED_EVAL_SET_VERSION)
        self.assertEqual(cov["set_version"],
                         "intent-set-v2-extended")
        self.assertEqual(cov["uncovered_gene_styles"], [])
        self.assertEqual(cov["uncovered_typologies"], [])
        self.assertEqual(cov["masterplan_case_ids"], [
            "classical-museum-complex",
            "neo-chinese-campus-masterplan"])
        # Expectations the intent does not determine stay absent
        # and are named, never back-filled.
        self.assertIn("gothic-stone-chapel",
                      cov["cases_without_typology_expectation"])
        self.assertIn("modern-office-5f",
                      cov["cases_without_style_expectation"])
        self.assertIn("not a planner score", cov["note"])

    def test_malformed_sets_refused_by_name(self):
        with self.assertRaisesRegex(ValueError, "empty"):
            intent_set_coverage([], "x")
        dup = [EvalCase("a", "住宅"), EvalCase("a", "办公")]
        with self.assertRaisesRegex(ValueError, "duplicate"):
            intent_set_coverage(dup, "x")
        bad_style = [EvalCase("a", "住宅",
                              expected_style="no_such_style")]
        with self.assertRaisesRegex(ValueError, "unknown style"):
            intent_set_coverage(bad_style, "x")
        bad_typ = [EvalCase("a", "住宅",
                            expected_typology="no_such_typology")]
        with self.assertRaisesRegex(ValueError, "unknown typology"):
            intent_set_coverage(bad_typ, "x")

    def test_extended_worst_case_cap_230(self):
        # Increment 200: 14 single x 10 + 2 masterplan x 45.
        plan115 = plan_byok_eval(16, max_calls=115,
                                 masterplan_case_count=2)
        self.assertEqual(plan115["worst_case_calls"], 230)
        self.assertEqual(plan115["status"], "blocked")
        self.assertIn("never truncated silently",
                      plan115["blocked_reasons"][0])
        plan230 = plan_byok_eval(16, max_calls=230,
                                 masterplan_case_count=2)
        self.assertEqual(plan230["status"], "ready")

    def test_selection_label_names_actual_set(self):
        _, receipt = select_byok_cases(
            EXTENDED_INTENT_SET_V2,
            set_label="extended_intent_set_v2")
        self.assertEqual(receipt["selection"],
                         "all_extended_intent_set_v2")
        _, receipt_v1 = select_byok_cases(FIXED_INTENT_SET)
        self.assertEqual(receipt_v1["selection"],
                         "all_fixed_intent_set")

    def test_new_cases_execute_in_rule_mode(self):
        new = EXTENDED_INTENT_SET_V2[8:10]
        result = run_eval("rule", cases=new)
        self.assertEqual(result["status"], "ok")
        for case in result["cases"]:
            intent = case["dimensions"]["intent"]
            self.assertEqual(intent["mismatches"], [],
                             case["case_id"])

    def test_cli_extended_plan_carries_coverage(self):
        from parti.__main__ import main
        buf = io.StringIO()
        with redirect_stdout(buf):
            main(["--byok-eval-plan", "--byok-eval-set",
                  "extended", "--byok-max-calls", "230"])
        payload = json.loads(buf.getvalue())
        self.assertEqual(payload["plan"]["worst_case_calls"], 230)
        self.assertEqual(payload["plan"]["status"], "ready")
        selection = payload["case_selection"]
        self.assertEqual(selection["case_set"], "extended")
        self.assertEqual(selection["eval_set_version"],
                         "intent-set-v2-extended")
        self.assertEqual(
            selection["intent_set_coverage"]
            ["uncovered_gene_styles"], [])


if __name__ == "__main__":
    unittest.main()

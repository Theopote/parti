"""Increment 88: planner reasoning eval harness.

Pins the honesty contract, not current planner quality: dimensions
stay separate, rule mode is labelled not-an-LLM, llm mode without a
key is blocked by name, and intent mismatches are reported by field
instead of being tuned away.
"""
import os
import unittest
from unittest import mock

from parti.eval_harness import FIXED_INTENT_SET, EvalCase, run_eval
from parti.server import handle_eval_request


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
        self.assertEqual(set(r["summary_by_dimension"]),
                         {"intent", "constraints", "honesty",
                          "gene_expression", "compile"})
        first = r["cases"][0]["dimensions"]
        self.assertEqual(first["intent"]["mismatches"], [])
        self.assertEqual(first["constraints"]["matched_count"], 3)
        self.assertTrue(first["honesty"]["source_matched"])
        self.assertFalse(first["honesty"]["silent_fallback_detected"])
        self.assertTrue(first["compile"]["built"])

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

    def test_llm_mode_without_key_blocked_not_scored(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            r = run_eval("llm")
        self.assertEqual(r["status"], "blocked")
        self.assertEqual(r["cases"], [])
        self.assertIn("PARTI_LLM_API_KEY", r["blocked_reason"])
        self.assertNotIn("summary_by_dimension", r)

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


if __name__ == "__main__":
    unittest.main()

"""Increment 143: second-provider comparison archive contract.

Fake archives only -- no network, no key. A comparison must lay
dimensions side by side without merging or declaring a winner,
and must name itself not_comparable when the arms did not run
the same race (set version / cases / cap / blocked arm).
"""
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout

from parti.__main__ import main
from parti.byok_eval import (ARCHIVE_SCHEMA, COMPARISON_SCHEMA,
                             build_blocked_byok_archive,
                             build_provider_comparison,
                             byok_readiness, plan_byok_eval)
from parti.eval_harness import (EVAL_SET_VERSION,
                                EXTENDED_EVAL_SET_VERSION,
                                EXTENDED_INTENT_SET_V2,
                                FIXED_INTENT_SET, run_eval)


def _archive(provider="openai_compatible", model="model-a",
             host="a.example.invalid", version=EVAL_SET_VERSION,
             case_ids=("c1", "c2"), worst=80, status="ok",
             intent_matched=3, provenance_version=None):
    return {
        "schema": ARCHIVE_SCHEMA,
        "eval_status": status,
        "recorded_at": None,
        "readiness": {"provider": provider, "model": model,
                      "base_url_host": host},
        "budget_plan": {"worst_case_calls": worst,
                        "masterplan_case_count": 1},
        "case_selection": {
            "eval_set_version": version,
            "selected_case_ids": list(case_ids)},
        "provenance": {
            "mode": "llm",
            "eval_set_version": (provenance_version
                                 if provenance_version is not None
                                 else version)},
        "failure_class_counts": {"connection": 0, "auth": 0,
                                 "parse": 1, "discipline": 0,
                                 "config": 0, "unknown": 0},
        "summary_by_dimension": {
            "intent": {"matched_count": intent_matched,
                       "checked_count": 4,
                       "cases_with_mismatch": []},
            "honesty": {"source_matched_cases": 2,
                        "silent_fallback_cases": [],
                        "total_degradations": 5}},
        "cases": [],
    }


class TestProviderComparison(unittest.TestCase):
    def test_same_race_comparable_side_by_side_no_winner(self):
        got = build_provider_comparison([
            _archive(),
            _archive(provider="anthropic", model="model-b",
                     host="b.example.invalid", intent_matched=4)])
        self.assertEqual(got["schema"], COMPARISON_SCHEMA)
        self.assertEqual(got["status"], "comparable")
        self.assertEqual(got["not_comparable_reasons"], [])
        self.assertIsNone(got["merged_score"])
        self.assertIsNone(got["winner"])
        intent = got["dimensions_side_by_side"]["intent"]
        self.assertEqual(
            intent["openai_compatible/model-a@a.example.invalid"]
            ["matched_count"], 3)
        self.assertEqual(
            intent["anthropic/model-b@b.example.invalid"]
            ["matched_count"], 4)
        self.assertIn("does not prove", got["boundary"])

    def test_different_set_version_not_comparable_named(self):
        got = build_provider_comparison([
            _archive(),
            _archive(model="model-b", host="b.example.invalid",
                     version=EXTENDED_EVAL_SET_VERSION)])
        self.assertEqual(got["status"], "not_comparable")
        self.assertTrue(any("versions differ" in r
                            for r in got["not_comparable_reasons"]))

    def test_different_cases_and_cap_named(self):
        got = build_provider_comparison([
            _archive(),
            _archive(model="model-b", host="b.example.invalid",
                     case_ids=("c1",), worst=40)])
        reasons = " ".join(got["not_comparable_reasons"])
        self.assertIn("selected case ids differ", reasons)
        self.assertIn("worst-case calls differ", reasons)

    def test_blocked_arm_contributes_no_score_not_zero(self):
        blocked = build_blocked_byok_archive(
            byok_readiness({}), plan_byok_eval(8, max_calls=80),
            selection={"eval_set_version": EVAL_SET_VERSION,
                       "selected_case_ids": ["c1", "c2"]})
        got = build_provider_comparison([_archive(), blocked])
        self.assertEqual(got["status"], "not_comparable")
        self.assertTrue(any("no case ran" in r
                            for r in got["not_comparable_reasons"]))
        intent = got["dimensions_side_by_side"]["intent"]
        self.assertIn(None, intent.values())

    def test_duplicate_provider_arm_refused(self):
        with self.assertRaises(ValueError) as ctx:
            build_provider_comparison([_archive(), _archive()])
        self.assertIn("not a second provider", str(ctx.exception))

    def test_single_or_unlabelled_archive_refused(self):
        with self.assertRaises(ValueError):
            build_provider_comparison([_archive()])
        with self.assertRaises(ValueError):
            build_provider_comparison([_archive(), {"schema": "x"}])

    def test_selection_provenance_version_conflict_named(self):
        got = build_provider_comparison([
            _archive(provenance_version=EXTENDED_EVAL_SET_VERSION),
            _archive(model="model-b", host="b.example.invalid")])
        self.assertEqual(got["status"], "not_comparable")
        self.assertTrue(any("conflict" in r
                            for r in got["not_comparable_reasons"]))

    def test_missing_fields_not_assumed_to_match(self):
        bare = _archive(model="model-b", host="b.example.invalid")
        bare["case_selection"] = None
        bare["provenance"] = {"mode": "llm"}
        bare["budget_plan"] = {}
        got = build_provider_comparison([_archive(), bare])
        reasons = " ".join(got["not_comparable_reasons"])
        self.assertIn("not assumed to match", reasons)
        self.assertIn("same-case-set unproven", reasons)
        self.assertIn("same-cap unproven", reasons)

    def test_cli_compares_archive_files_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for name, archive in (
                    ("a.json", _archive()),
                    ("b.json", _archive(
                        provider="gemini", model="model-b",
                        host="b.example.invalid"))):
                path = os.path.join(tmp, name)
                with open(path, "w", encoding="utf-8") as fh:
                    json.dump(archive, fh)
                paths.append(path)
            out = io.StringIO()
            with redirect_stdout(out):
                main(["--byok-compare-archives", ",".join(paths)])
            got = json.loads(out.getvalue())
            self.assertEqual(got["status"], "comparable")
            self.assertEqual(len(got["arms"]), 2)


class TestProvenanceSetVersion(unittest.TestCase):
    def test_extended_run_provenance_names_v2_not_v1(self):
        result = run_eval("rule", cases=EXTENDED_INTENT_SET_V2[:1],
                          set_version=EXTENDED_EVAL_SET_VERSION)
        self.assertEqual(result["provenance"]["eval_set_version"],
                         EXTENDED_EVAL_SET_VERSION)

    def test_undeclared_custom_cases_named_not_defaulted_v1(self):
        result = run_eval("rule", cases=FIXED_INTENT_SET[:1])
        self.assertEqual(
            result["provenance"]["eval_set_version"],
            "caller_supplied_cases_undeclared_set_version")

    def test_default_run_still_v1_by_construction(self):
        result = run_eval("rule")
        self.assertEqual(result["provenance"]["eval_set_version"],
                         EVAL_SET_VERSION)


if __name__ == "__main__":
    unittest.main()

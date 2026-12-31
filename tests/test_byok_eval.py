"""Increments 113-114: BYOK llm eval readiness / failure taxonomy /
budget plan / archive format / explicit case subset / blocked
archive. No network, no real key: fake env values only, and every
receipt is checked to carry no key material.
"""
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

from parti.byok_eval import (ARCHIVE_SCHEMA, MAX_CALLS_PER_CASE,
                             MAX_CALLS_PER_MASTERPLAN_CASE,
                             MAX_CALLS_PER_MASTERPLAN_DESIGN,
                             build_blocked_byok_archive,
                             build_byok_archive, byok_readiness,
                             classify_llm_failure, plan_byok_eval,
                             select_byok_cases)
from parti.eval_harness import FIXED_INTENT_SET
from parti.llm import LlmConfigError, LlmTransportError, \
    ProgramParseError

FAKE_KEY = "sk-fake-test-key-not-real"
READY_ENV = {
    "PARTI_LLM_BASE_URL": "https://example.invalid/v1",
    "PARTI_LLM_API_KEY": FAKE_KEY,
    "PARTI_LLM_MODEL": "fake-model",
}


class TestReadiness(unittest.TestCase):
    def test_no_env_blocked_names_missing_no_network(self):
        r = byok_readiness({})
        self.assertEqual(r["status"], "blocked")
        self.assertEqual(r["missing_env"],
                         ["PARTI_LLM_BASE_URL", "PARTI_LLM_API_KEY",
                          "PARTI_LLM_MODEL"])
        self.assertFalse(r["key_present"])
        self.assertFalse(r["network_called"])
        self.assertIn("PARTI_LLM_API_KEY", r["blocked_reason"])

    def test_ready_env_reports_no_key_material(self):
        r = byok_readiness(dict(READY_ENV))
        self.assertEqual(r["status"], "ready")
        self.assertTrue(r["key_present"])
        self.assertEqual(r["base_url_host"], "example.invalid")
        self.assertEqual(r["model"], "fake-model")
        blob = json.dumps(r)
        self.assertNotIn(FAKE_KEY, blob)
        self.assertNotIn(FAKE_KEY[:3] + "...", blob)

    def test_invalid_config_blocked_and_redacted(self):
        env = dict(READY_ENV, PARTI_LLM_BASE_URL="not a url")
        r = byok_readiness(env)
        self.assertEqual(r["status"], "blocked")
        self.assertIn("invalid", r["blocked_reason"])
        self.assertNotIn(FAKE_KEY, json.dumps(r))


class TestFailureTaxonomy(unittest.TestCase):
    def test_four_named_classes_plus_config_and_unknown(self):
        cases = [
            (LlmTransportError(
                "could not reach LLM endpoint https://x: refused"),
             "connection"),
            (LlmTransportError(
                "LLM endpoint https://x returned HTTP 401: bad key"),
             "auth"),
            (LlmTransportError(
                "LLM endpoint https://x returned HTTP 403: denied"),
             "auth"),
            (LlmTransportError(
                "LLM endpoint https://x returned HTTP 429: slow"),
             "connection"),
            (LlmTransportError(
                "LLM endpoint https://x returned HTTP 503: down"),
             "connection"),
            (ProgramParseError(["rooms missing"]), "parse"),
            (LlmTransportError(
                "LLM endpoint returned a non-JSON response body: <"),
             "parse"),
            ("silent_fallback_detected in honesty dimension",
             "discipline"),
            ("invalid_not_supplied self-report claim", "discipline"),
            (LlmConfigError("api_key is missing"), "config"),
            (LlmTransportError(
                "LLM endpoint https://x returned HTTP 404: no model"),
             "config"),
            (RuntimeError("something else entirely"), "unknown"),
        ]
        for error, expected in cases:
            with self.subTest(error=str(error)):
                got = classify_llm_failure(error)
                self.assertEqual(got["category"], expected)
                self.assertTrue(got["basis"])


class TestBudgetPlan(unittest.TestCase):
    def test_no_cap_declared_blocks(self):
        plan = plan_byok_eval(8)
        self.assertEqual(plan["status"], "blocked")
        self.assertEqual(plan["worst_case_calls"],
                         MAX_CALLS_PER_CASE * 8)
        self.assertIn("call cap not declared",
                      plan["blocked_reasons"][0])

    def test_cap_below_worst_case_blocks_no_truncation(self):
        plan = plan_byok_eval(8, max_calls=79)
        self.assertEqual(plan["status"], "blocked")
        self.assertIn("never", plan["blocked_reasons"][0])
        self.assertIn("truncated silently", plan["blocked_reasons"][0])

    def test_cap_covering_worst_case_ready(self):
        # Increment 200: single case worst is 5 rounds x
        # (1 + at most 1 gene re-supply) = 10, so 8 cases = 80.
        plan = plan_byok_eval(8, max_calls=80)
        self.assertEqual(plan["status"], "ready")
        self.assertEqual(plan["cost_status"], "not_declared")

    def test_cost_cap_without_pricing_unverifiable(self):
        plan = plan_byok_eval(8, max_calls=80, max_cost=5.0)
        self.assertEqual(plan["status"], "blocked")
        self.assertEqual(plan["cost_status"], "unverifiable")

    def test_cost_cap_with_declared_pricing(self):
        over = plan_byok_eval(8, max_calls=80, max_cost=1.0,
                              declared_cost_per_call=0.1,
                              currency="USD")
        self.assertEqual(over["status"], "blocked")
        self.assertAlmostEqual(over["worst_case_cost"], 8.0)
        under = plan_byok_eval(8, max_calls=80, max_cost=9.0,
                               declared_cost_per_call=0.1,
                               currency="USD")
        self.assertEqual(under["status"], "ready")

    def test_masterplan_case_costed_separately(self):
        # Increment 137: 5 rounds x (1 composition + up to 8
        # bespoke) = 45 for a masterplan case; increment 200
        # lifts a single case to 10, so the fixed set's one
        # masterplan case lifts the full-set worst to 115.
        from parti.masterplan_llm import (
            MAX_LLM_CALLS_PER_MASTERPLAN_DESIGN)
        self.assertEqual(MAX_CALLS_PER_MASTERPLAN_DESIGN,
                         MAX_LLM_CALLS_PER_MASTERPLAN_DESIGN)
        self.assertEqual(MAX_CALLS_PER_MASTERPLAN_CASE, 45)
        plan = plan_byok_eval(8, max_calls=114,
                              masterplan_case_count=1)
        self.assertEqual(plan["worst_case_calls"], 115)
        self.assertEqual(plan["status"], "blocked")
        ready = plan_byok_eval(8, max_calls=115,
                               masterplan_case_count=1)
        self.assertEqual(ready["status"], "ready")
        with self.assertRaises(ValueError):
            plan_byok_eval(8, masterplan_case_count=9)

    def test_bad_inputs_rejected(self):
        for kwargs in ({"case_count": 0}, {"case_count": True},
                       {"case_count": 8, "max_calls": 0},
                       {"case_count": 8, "max_calls": 40.5}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValueError):
                    plan_byok_eval(**kwargs)


class TestArchive(unittest.TestCase):
    def _result(self, mode="llm"):
        return {
            "status": "ok",
            "provenance": {"mode": mode,
                           "eval_set_version": "intent-set-v1"},
            "summary_by_dimension": {"intent": {"matched_count": 1}},
            "cases": [
                {"case_id": "a", "status": "error",
                 "error": "LlmTransportError: returned HTTP 401"},
                {"case_id": "b", "status": "ok",
                 "dimensions": {"honesty": {
                     "silent_fallback_detected": True}}},
                {"case_id": "c", "status": "ok",
                 "dimensions": {"honesty": {
                     "silent_fallback_detected": False,
                     "not_consulted_by_design": True}}},
            ],
        }

    def test_archive_counts_failure_classes_separately(self):
        archive = build_byok_archive(
            self._result(), byok_readiness(dict(READY_ENV)),
            plan_byok_eval(8, max_calls=40), env=dict(READY_ENV))
        self.assertEqual(archive["schema"], ARCHIVE_SCHEMA)
        self.assertEqual(archive["failure_class_counts"]["auth"], 1)
        self.assertEqual(
            archive["failure_class_counts"]["discipline"], 1)
        self.assertEqual(
            archive["discipline_silent_fallback_cases"], ["b"])
        # Increment 134: not-consulted-by-design listed
        # separately, never a discipline failure.
        self.assertEqual(
            archive["not_consulted_by_design_cases"], ["c"])
        self.assertNotIn(FAKE_KEY, json.dumps(archive))

    def test_rule_result_refused_under_llm_label(self):
        with self.assertRaises(ValueError):
            build_byok_archive(self._result(mode="rule"), {}, {},
                               env={})

    def test_key_in_payload_refused(self):
        result = self._result()
        result["cases"][0]["error"] = f"leaked {FAKE_KEY}"
        with self.assertRaises(ValueError):
            build_byok_archive(result, {}, {}, env=dict(READY_ENV))


class TestCliEntry(unittest.TestCase):
    def test_plan_and_run_blocked_without_key(self):
        from parti.__main__ import main
        for argv in (["--byok-eval-plan"],
                     ["--byok-eval-run", "--byok-max-calls", "40"]):
            with self.subTest(argv=argv):
                out = io.StringIO()
                with mock.patch.dict(os.environ, {}, clear=True):
                    with redirect_stdout(out):
                        main(argv)
                payload = json.loads(out.getvalue())
                readiness = payload["readiness"]
                self.assertEqual(readiness["status"], "blocked")
                self.assertIn("PARTI_LLM_API_KEY",
                              readiness["missing_env"])


class TestCaseSubset(unittest.TestCase):
    def test_subset_fixed_order_and_cap_recomputed(self):
        selected, receipt = select_byok_cases(
            FIXED_INTENT_SET,
            ["kyoto-machiya-cafe", "neo-chinese-courtyard-house"])
        self.assertEqual(receipt["selection"], "explicit_subset")
        self.assertEqual(receipt["selected_case_ids"],
                         ["neo-chinese-courtyard-house",
                          "kyoto-machiya-cafe"])
        plan = plan_byok_eval(
            len(selected), max_calls=20, max_cost=1.0,
            declared_cost_per_call=0.05, currency="USD",
            case_ids=receipt["selected_case_ids"])
        self.assertEqual(plan["status"], "ready")
        self.assertEqual(plan["worst_case_calls"], 20)
        self.assertAlmostEqual(plan["worst_case_cost"], 1.0)
        self.assertEqual(plan["case_ids"],
                         receipt["selected_case_ids"])

    def test_all_selection_named_not_silent(self):
        selected, receipt = select_byok_cases(FIXED_INTENT_SET)
        self.assertEqual(len(selected), len(FIXED_INTENT_SET))
        self.assertEqual(receipt["selection"],
                         "all_fixed_intent_set")

    def test_unknown_duplicate_empty_refused_by_name(self):
        for requested in (["no-such-case"], ["kyoto-machiya-cafe",
                                              "kyoto-machiya-cafe"],
                          [], [""]):
            with self.subTest(requested=requested):
                with self.assertRaises(ValueError):
                    select_byok_cases(FIXED_INTENT_SET, requested)
        with self.assertRaises(ValueError) as ctx:
            select_byok_cases(FIXED_INTENT_SET, ["no-such-case"])
        self.assertIn("no-such-case", str(ctx.exception))
        self.assertIn("kyoto-machiya-cafe", str(ctx.exception))

    def test_plan_case_ids_must_match_count(self):
        with self.assertRaises(ValueError):
            plan_byok_eval(2, max_calls=10, case_ids=["only-one"])


class TestBlockedArchive(unittest.TestCase):
    def test_blocked_archive_same_schema_no_cases_no_score(self):
        readiness = byok_readiness({})
        plan = plan_byok_eval(2, max_calls=10,
                              case_ids=["a-case", "b-case"])
        archive = build_blocked_byok_archive(readiness, plan,
                                             env={})
        self.assertEqual(archive["schema"], ARCHIVE_SCHEMA)
        self.assertEqual(archive["eval_status"], "blocked")
        self.assertEqual(archive["cases"], [])
        self.assertIsNone(archive["summary_by_dimension"])
        self.assertTrue(all(
            v == 0 for v in archive["failure_class_counts"].values()))
        self.assertIn("no case was run", archive["label"])
        self.assertTrue(archive["blocked_reasons"])

    def test_ready_state_refused_as_blocked_archive(self):
        with self.assertRaises(ValueError):
            build_blocked_byok_archive(
                byok_readiness(dict(READY_ENV)),
                plan_byok_eval(8, max_calls=80),
                env=dict(READY_ENV))


class TestCliSubsetAndArchiveOut(unittest.TestCase):
    def _run_cli(self, argv):
        from parti.__main__ import main
        out = io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=True):
            with redirect_stdout(out):
                main(argv)
        return json.loads(out.getvalue())

    def test_cli_subset_cost_params_in_plan(self):
        payload = self._run_cli([
            "--byok-eval-plan",
            "--byok-case-ids",
            "kyoto-machiya-cafe,neo-chinese-courtyard-house",
            "--byok-max-calls", "20", "--byok-max-cost", "1",
            "--byok-cost-per-call", "0.05",
            "--byok-currency", "USD"])
        self.assertEqual(payload["plan"]["status"], "ready")
        self.assertEqual(payload["plan"]["worst_case_calls"], 20)
        self.assertEqual(payload["case_selection"]["selection"],
                         "explicit_subset")
        self.assertEqual(payload["readiness"]["status"], "blocked")

    def test_cli_unknown_case_blocked_named(self):
        payload = self._run_cli([
            "--byok-eval-run", "--byok-case-ids", "no-such-case",
            "--byok-max-calls", "5"])
        self.assertEqual(payload["status"], "blocked")
        self.assertIn("no-such-case", payload["blocked_reason"])

    def test_cli_blocked_archive_written_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "blocked-archive.json")
            payload = self._run_cli([
                "--byok-eval-run", "--byok-max-calls", "40",
                "--byok-archive-out", path])
            self.assertEqual(payload["eval_status"], "blocked")
            self.assertEqual(payload["archive_written_to"], path)
            with open(path, encoding="utf-8") as fh:
                on_disk = json.load(fh)
            self.assertEqual(on_disk["schema"], ARCHIVE_SCHEMA)
            self.assertEqual(on_disk["cases"], [])
            again = self._run_cli([
                "--byok-eval-run", "--byok-max-calls", "40",
                "--byok-archive-out", path])
            self.assertEqual(again["status"], "blocked")
            self.assertTrue(again["archive_not_written"])
            self.assertIn("refusing to overwrite",
                          again["blocked_reason"])


if __name__ == "__main__":
    unittest.main()

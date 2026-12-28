"""Increment 113: BYOK llm eval readiness / failure taxonomy /
budget plan / archive format. No network, no real key: fake env
values only, and every receipt is checked to carry no key material.
"""
import io
import json
import os
import unittest
from contextlib import redirect_stdout
from unittest import mock

from parti.byok_eval import (ARCHIVE_SCHEMA, MAX_CALLS_PER_CASE,
                             build_byok_archive, byok_readiness,
                             classify_llm_failure, plan_byok_eval)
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
        plan = plan_byok_eval(8, max_calls=39)
        self.assertEqual(plan["status"], "blocked")
        self.assertIn("never", plan["blocked_reasons"][0])
        self.assertIn("truncated silently", plan["blocked_reasons"][0])

    def test_cap_covering_worst_case_ready(self):
        plan = plan_byok_eval(8, max_calls=40)
        self.assertEqual(plan["status"], "ready")
        self.assertEqual(plan["cost_status"], "not_declared")

    def test_cost_cap_without_pricing_unverifiable(self):
        plan = plan_byok_eval(8, max_calls=40, max_cost=5.0)
        self.assertEqual(plan["status"], "blocked")
        self.assertEqual(plan["cost_status"], "unverifiable")

    def test_cost_cap_with_declared_pricing(self):
        over = plan_byok_eval(8, max_calls=40, max_cost=1.0,
                              declared_cost_per_call=0.1,
                              currency="USD")
        self.assertEqual(over["status"], "blocked")
        self.assertAlmostEqual(over["worst_case_cost"], 4.0)
        under = plan_byok_eval(8, max_calls=40, max_cost=5.0,
                               declared_cost_per_call=0.1,
                               currency="USD")
        self.assertEqual(under["status"], "ready")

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


if __name__ == "__main__":
    unittest.main()

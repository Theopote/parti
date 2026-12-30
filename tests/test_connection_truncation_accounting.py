"""Increment 175: connection truncation rate accounting.

The 2026-12-29 extended run lost 15 of 16 cases to IncompleteRead
with no archive field carrying that rate. These tests pin the
per-attempted-case accounting: error-text evidence, fallback-reason
evidence (whose line also carries the discipline marker "fell back
to the rule planner" -- classify checks that first, so accounting
scans truncation markers directly), the not-consulted denominator
exclusion, null-not-zero rate with no attempts, the blocked archive
shape, and provider-comparison carry-through where a pre-175
archive's missing field stays None, never a zero rate.
"""
import unittest

from parti.byok_eval import (ARCHIVE_SCHEMA,
                             build_blocked_byok_archive,
                             build_byok_archive,
                             build_provider_comparison,
                             byok_readiness,
                             classify_llm_failure,
                             connection_truncation_accounting,
                             plan_byok_eval)

READY_ENV = {
    "PARTI_LLM_BASE_URL": "https://example.invalid/v1",
    "PARTI_LLM_API_KEY": "fake-key-for-tests",
    "PARTI_LLM_MODEL": "fake-model",
}

TRUNCATED_FALLBACK = (
    "LLM planner failed (connection dropped while reading LLM "
    "endpoint https://example.invalid/v1: IncompleteRead(0 bytes "
    "read)); fell back to the rule planner")


def _case(case_id, **kwargs):
    case = {"case_id": case_id, "status": "ok",
            "dimensions": {"honesty": {}}}
    case.update(kwargs)
    return case


class TestTruncationAccounting(unittest.TestCase):
    def test_error_and_fallback_evidence_both_counted(self):
        cases = [
            _case("err", status="error",
                  error="IncompleteRead: IncompleteRead(12 bytes "
                        "read)"),
            _case("fb", dimensions={"honesty": {
                "silent_fallback_detected": True,
                "fallback_reasons": [TRUNCATED_FALLBACK]}}),
            _case("clean"),
            _case("parse-fb", dimensions={"honesty": {
                "silent_fallback_detected": True,
                "fallback_reasons": [
                    "LLM planner failed (invalid program JSON); "
                    "fell back to the rule planner"]}}),
        ]
        acct = connection_truncation_accounting(cases)
        self.assertEqual(acct["truncated_case_count"], 2)
        self.assertEqual(
            acct["truncated_cases"],
            [{"case_id": "err", "evidence": "case_error"},
             {"case_id": "fb", "evidence": "fallback_reason"}])
        self.assertEqual(acct["cases_attempted_llm"], 4)
        self.assertEqual(
            acct["truncation_rate_per_attempted_case"], 0.5)
        self.assertIn("per-case, not per-call", acct["rate_basis"])

    def test_fallback_line_classifies_discipline_yet_counts(self):
        # The trap this increment exists for: the same line is a
        # discipline classification (fallback wording checked
        # first) and truncation evidence; both readings stand.
        self.assertEqual(
            classify_llm_failure(TRUNCATED_FALLBACK)["category"],
            "discipline")
        acct = connection_truncation_accounting([
            _case("fb", dimensions={"honesty": {
                "fallback_reasons": [TRUNCATED_FALLBACK]}})])
        self.assertEqual(acct["truncated_case_count"], 1)

    def test_not_consulted_excluded_from_denominator(self):
        cases = [
            _case("nc", dimensions={"honesty": {
                "not_consulted_by_design": True,
                "fallback_reasons": [TRUNCATED_FALLBACK]}}),
            _case("clean"),
        ]
        acct = connection_truncation_accounting(cases)
        self.assertEqual(acct["cases_attempted_llm"], 1)
        self.assertEqual(
            acct["not_consulted_by_design_excluded_count"], 1)
        self.assertEqual(acct["truncated_case_count"], 0)
        self.assertEqual(
            acct["truncation_rate_per_attempted_case"], 0.0)

    def test_no_attempts_rate_is_null_never_zero(self):
        acct = connection_truncation_accounting([])
        self.assertEqual(acct["cases_attempted_llm"], 0)
        self.assertIsNone(
            acct["truncation_rate_per_attempted_case"])
        self.assertIn("never zero", acct["rate_basis"])

    def test_archive_and_blocked_archive_carry_accounting(self):
        result = {
            "status": "ok",
            "provenance": {"mode": "llm",
                           "eval_set_version": "intent-set-v1"},
            "summary_by_dimension": {},
            "cases": [_case("err", status="error",
                            error="connection dropped while "
                                  "reading LLM endpoint")],
        }
        archive = build_byok_archive(
            result, byok_readiness(dict(READY_ENV)),
            plan_byok_eval(1, max_calls=5), env=dict(READY_ENV))
        self.assertEqual(
            archive["connection_truncation"]
            ["truncation_rate_per_attempted_case"], 1.0)
        blocked = build_blocked_byok_archive(
            byok_readiness({}), plan_byok_eval(1, max_calls=5),
            env={})
        self.assertIsNone(
            blocked["connection_truncation"]
            ["truncation_rate_per_attempted_case"])
        self.assertEqual(
            blocked["connection_truncation"]
            ["cases_attempted_llm"], 0)

    def test_comparison_pre175_archive_stays_none(self):
        def arm(provider, truncation):
            archive = {
                "schema": ARCHIVE_SCHEMA,
                "eval_status": "ok",
                "readiness": {"provider": provider,
                              "model": "m",
                              "base_url_host": "h.invalid"},
                "case_selection": {
                    "eval_set_version": "intent-set-v1",
                    "selected_case_ids": ["a"]},
                "provenance": {"eval_set_version": "intent-set-v1"},
                "budget_plan": {"worst_case_calls": 5},
                "failure_class_counts": {"connection": 0},
                "summary_by_dimension": {"intent": {}},
            }
            if truncation is not None:
                archive["connection_truncation"] = truncation
            return archive

        acct = connection_truncation_accounting([
            _case("err", status="error",
                  error="IncompleteRead(3 bytes read)")])
        comparison = build_provider_comparison(
            [arm("p1", acct), arm("p2", None)])
        side = comparison["connection_truncation_side_by_side"]
        values = list(side.values())
        self.assertIn(acct, values)
        self.assertIn(None, values)


if __name__ == "__main__":
    unittest.main()

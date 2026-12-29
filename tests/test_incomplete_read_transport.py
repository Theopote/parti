"""Increment 166: truncated LLM responses are named connection
failures, never bare http.client exceptions filed as unknown.

Evidence: the 2026-12-29 extended BYOK run (16 cases, DeepSeek)
lost 15 cases to ``IncompleteRead: IncompleteRead(N bytes read)``
and the archive classified all 15 as ``unknown``; a 15-case retry
lost all 15 the same way. ``http.client.IncompleteRead`` is an
``HTTPException``, not an ``OSError``/``URLError``, so it escaped
every transport wrapper. No silent retry is added to the llm.py
route: a retry is another billed call and would break the declared
BYOK call cap -- re-running stays a human decision. The providers
route already has a bounded, named retry loop; the fix there is
only to let it see the failure as retryable.
"""
import http.client
import unittest
from unittest import mock

from parti.byok_eval import classify_llm_failure
from parti.llm import (LlmConfig, LlmTransportError,
                       test_llm_connection, translate_description)
from parti.providers import ProviderTransportError, _urllib_post

CONFIG = LlmConfig(base_url="https://example.invalid/v1",
                   model="fake-model", api_key="sk-test-only")


class _TruncatedResponse:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        raise http.client.IncompleteRead(b'{"choices": [', 4096)


def _truncated_urlopen(request, timeout=None):
    return _TruncatedResponse()


class TestLlmTransportIncompleteRead(unittest.TestCase):
    def test_translate_wraps_incomplete_read_named(self):
        with mock.patch("parti.llm.urllib.request.urlopen",
                        _truncated_urlopen):
            with self.assertRaises(LlmTransportError) as ctx:
                translate_description("a house", config=CONFIG)
        text = str(ctx.exception)
        self.assertIn("connection dropped", text)
        self.assertIn("IncompleteRead", text)
        self.assertIn("no automatic retry", text)
        self.assertNotIn("sk-test-only", text)

    def test_probe_reports_connection_dropped_bilingual(self):
        with mock.patch("parti.llm.urllib.request.urlopen",
                        _truncated_urlopen):
            receipt = test_llm_connection(config=CONFIG)
        self.assertFalse(receipt["ok"])
        self.assertEqual(receipt["error_code"], "connection_dropped")
        self.assertIn("IncompleteRead", receipt["detail_en"])
        self.assertIn("连接中断", receipt["detail_zh"])
        self.assertNotIn("sk-test-only", str(receipt))


class TestProviderTransportIncompleteRead(unittest.TestCase):
    def test_urllib_post_retryable_named(self):
        with mock.patch("parti.providers.urllib.request.urlopen",
                        _truncated_urlopen):
            with self.assertRaises(ProviderTransportError) as ctx:
                _urllib_post("https://example.invalid/v1/chat",
                             {}, {}, 5.0)
        self.assertTrue(ctx.exception.retryable)
        self.assertIn("connection dropped", str(ctx.exception))
        self.assertIn("IncompleteRead", str(ctx.exception))


class TestClassifyIncompleteRead(unittest.TestCase):
    def test_legacy_archive_text_classifies_connection(self):
        # Verbatim shape from the 2026-12-29 extended archive.
        got = classify_llm_failure(
            "IncompleteRead: IncompleteRead(5498 bytes read)")
        self.assertEqual(got["category"], "connection")
        self.assertEqual(got["subcategory"], "incomplete_read")

    def test_wrapped_message_classifies_connection(self):
        got = classify_llm_failure(LlmTransportError(
            "connection dropped while reading LLM endpoint "
            "https://x response (IncompleteRead: "
            "IncompleteRead(4083 bytes read))"))
        self.assertEqual(got["category"], "connection")
        self.assertEqual(got["subcategory"], "incomplete_read")

    def test_unrelated_still_unknown(self):
        got = classify_llm_failure(RuntimeError("something else"))
        self.assertEqual(got["category"], "unknown")


if __name__ == "__main__":
    unittest.main()

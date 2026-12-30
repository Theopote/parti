"""Increment 181: local-server guards + key/endpoint binding.

External review adopted by Navi 2026-12-30: the backend bound
127.0.0.1 but checked no Origin/Host/Content-Type, so a web
page could POST to it; and changing base_url/provider kept the
stored key, so /test would send the old key to the new
endpoint. Both are now named rejections / named clearing.
"""
import json
import os
import unittest
import urllib.error
import urllib.request

from parti.architect_agent import configure_llm_settings
from parti.server import PartiLocalServer, request_guard_rejection

_ENV_KEYS = ("PARTI_LLM_API_KEY", "PARTI_LLM_BASE_URL",
             "PARTI_LLM_MODEL", "PARTI_LLM_PROVIDER")


class TestKeyEndpointBinding(unittest.TestCase):
    def setUp(self):
        self._saved = {k: os.environ.get(k) for k in _ENV_KEYS}
        for k in _ENV_KEYS:
            os.environ.pop(k, None)

    def tearDown(self):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def test_base_url_change_without_new_key_clears_old_key(self):
        configure_llm_settings(
            provider="openai_compatible",
            base_url="https://api.example.com/v1",
            model="m", api_key="sk-old-key-1234")
        stat = configure_llm_settings(
            provider="openai_compatible",
            base_url="https://other.example.com/v1", model="m")
        self.assertEqual(stat["api_key_masked"], "")
        self.assertFalse(stat["configured"])
        self.assertIn("cleared", stat["api_key_cleared_reason"])
        self.assertNotIn("sk-old-key-1234",
                         stat["api_key_cleared_reason"])

    def test_provider_change_without_new_key_clears_old_key(self):
        configure_llm_settings(provider="deepseek",
                               api_key="sk-old-key-1234")
        stat = configure_llm_settings(provider="qwen")
        self.assertEqual(stat["api_key_masked"], "")
        self.assertIn("cleared", stat["api_key_cleared_reason"])

    def test_model_only_change_keeps_key(self):
        configure_llm_settings(provider="deepseek",
                               api_key="sk-old-key-1234")
        stat = configure_llm_settings(provider="deepseek",
                                      model="deepseek-reasoner")
        self.assertNotEqual(stat["api_key_masked"], "")
        self.assertIsNone(stat["api_key_cleared_reason"])

    def test_new_key_with_new_endpoint_is_kept(self):
        configure_llm_settings(provider="deepseek",
                               api_key="sk-old-key-1234")
        stat = configure_llm_settings(provider="qwen",
                                      api_key="sk-new-key-5678")
        self.assertTrue(stat["configured"])
        self.assertIsNone(stat["api_key_cleared_reason"])


class TestRequestGuard(unittest.TestCase):
    def test_loopback_ue_style_request_passes(self):
        self.assertIsNone(request_guard_rejection("POST", {
            "Host": "127.0.0.1:18765",
            "Content-Type": "application/json"}))
        self.assertIsNone(request_guard_rejection("GET", {
            "Host": "localhost:18765"}))
        self.assertIsNone(request_guard_rejection("POST", {
            "Host": "[::1]:18765",
            "Origin": "http://127.0.0.1:18765",
            "Content-Type": "application/json; charset=utf-8"}))

    def test_external_origin_rejected(self):
        for origin in ("https://evil.example.com", "null",
                       "http://127.0.0.1.evil.example.com"):
            rejection = request_guard_rejection("POST", {
                "Host": "127.0.0.1:18765", "Origin": origin,
                "Content-Type": "application/json"})
            self.assertIsNotNone(rejection, origin)
            self.assertEqual(rejection[0], 403)
            self.assertIn("Origin", rejection[1])

    def test_non_loopback_or_missing_host_rejected(self):
        for host in ("evil.example.com", "192.168.1.5:18765", "", None):
            headers = {"Content-Type": "application/json"}
            if host is not None:
                headers["Host"] = host
            rejection = request_guard_rejection("POST", headers)
            self.assertIsNotNone(rejection, host)
            self.assertEqual(rejection[0], 403)
            self.assertIn("Host", rejection[1])

    def test_simple_request_content_types_rejected(self):
        for ctype in ("text/plain", "application/x-www-form-urlencoded",
                      "multipart/form-data; boundary=x", "", None):
            headers = {"Host": "127.0.0.1:18765"}
            if ctype is not None:
                headers["Content-Type"] = ctype
            rejection = request_guard_rejection("POST", headers)
            self.assertIsNotNone(rejection, ctype)
            self.assertEqual(rejection[0], 415)


class TestGuardOverHttp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = PartiLocalServer(host="127.0.0.1", port=0)
        cls.server.start_background()
        cls.base = f"http://127.0.0.1:{cls.server.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()

    def _post(self, headers):
        req = urllib.request.Request(
            self.base + "/v1/settings/llm",
            data=json.dumps({"clear": True}).encode("utf-8"),
            headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def test_cross_site_post_refused_before_dispatch(self):
        code, body = self._post({
            "Content-Type": "application/json",
            "Origin": "https://evil.example.com"})
        self.assertEqual(code, 403)
        self.assertIn("Origin", body["detail"])

    def test_text_plain_post_refused(self):
        code, body = self._post({"Content-Type": "text/plain"})
        self.assertEqual(code, 415)
        self.assertIn("application/json", body["detail"])

    def test_normal_post_still_works(self):
        code, body = self._post({"Content-Type": "application/json"})
        self.assertEqual(code, 200)
        self.assertEqual(body["status"], "ok")


if __name__ == "__main__":
    unittest.main()

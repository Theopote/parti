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


class TestBackendToken(unittest.TestCase):
    """Increment 182: per-launch token auth."""

    def test_token_rejection_unit(self):
        from parti.server import token_rejection
        self.assertIsNone(token_rejection({}, None))
        self.assertIsNone(token_rejection({}, ""))
        missing = token_rejection({}, "secret-token-xyz")
        self.assertEqual(missing[0], 401)
        self.assertIn("X-Parti-Token", missing[1])
        wrong = token_rejection(
            {"X-Parti-Token": "wrong"}, "secret-token-xyz")
        self.assertEqual(wrong[0], 401)
        self.assertNotIn("secret-token-xyz", wrong[1])
        self.assertNotIn("wrong", wrong[1])
        self.assertIsNone(token_rejection(
            {"X-Parti-Token": "secret-token-xyz"},
            "secret-token-xyz"))

    def _get_health(self, base, headers=None):
        req = urllib.request.Request(base + "/health",
                                     headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read().decode("utf-8"))

    def test_token_required_over_http(self):
        server = PartiLocalServer(host="127.0.0.1", port=0,
                                  auth_token="tok-182-test")
        server.start_background()
        try:
            base = f"http://127.0.0.1:{server.port}"
            code, body = self._get_health(base)
            self.assertEqual(code, 401)
            self.assertNotIn("tok-182-test", body["detail"])
            code, body = self._get_health(
                base, {"X-Parti-Token": "nope"})
            self.assertEqual(code, 401)
            code, body = self._get_health(
                base, {"X-Parti-Token": "tok-182-test"})
            self.assertEqual(code, 200)
            self.assertEqual(body["backend_auth"], "token_required")
            self.assertNotIn("tok-182-test", json.dumps(body))
        finally:
            server.stop()

    def test_no_token_named_not_silent(self):
        saved = os.environ.pop("PARTI_BACKEND_TOKEN", None)
        try:
            server = PartiLocalServer(host="127.0.0.1", port=0)
            server.start_background()
            try:
                self.assertFalse(server.auth_token_configured)
                code, body = self._get_health(
                    f"http://127.0.0.1:{server.port}")
                self.assertEqual(code, 200)
                self.assertEqual(body["backend_auth"],
                                 "not_configured_named")
            finally:
                server.stop()
        finally:
            if saved is not None:
                os.environ["PARTI_BACKEND_TOKEN"] = saved

    def test_env_token_picked_up(self):
        saved = os.environ.get("PARTI_BACKEND_TOKEN")
        os.environ["PARTI_BACKEND_TOKEN"] = "env-tok-182"
        try:
            server = PartiLocalServer(host="127.0.0.1", port=0)
            server.start_background()
            try:
                self.assertTrue(server.auth_token_configured)
                code, _ = self._get_health(
                    f"http://127.0.0.1:{server.port}")
                self.assertEqual(code, 401)
                code, _ = self._get_health(
                    f"http://127.0.0.1:{server.port}",
                    {"X-Parti-Token": "env-tok-182"})
                self.assertEqual(code, 200)
            finally:
                server.stop()
        finally:
            if saved is None:
                os.environ.pop("PARTI_BACKEND_TOKEN", None)
            else:
                os.environ["PARTI_BACKEND_TOKEN"] = saved

    def test_ue_client_and_panel_source_pins(self):
        import pathlib
        root = pathlib.Path(__file__).resolve().parent.parent
        client = (root / "ue-plugin/Parti/Source/PartiCore/"
                  "Private/Network/PartiBackendClient.cpp"
                  ).read_text(encoding="utf-8")
        # Token header only on loopback, single request factory.
        self.assertIn('SetHeader(TEXT("X-Parti-Token")', client)
        self.assertIn("if (bIsLoopback && HasBackendToken())",
                      client)
        self.assertEqual(client.count("Http.CreateRequest()"), 1)
        panel = (root / "ue-plugin/Parti/Source/PartiEditor/"
                 "Private/UI/SPartiArchitectPanel.cpp"
                 ).read_text(encoding="utf-8")
        self.assertIn("FGuid::NewGuid()", panel)
        self.assertIn('TEXT("PARTI_BACKEND_TOKEN")', panel)
        # Token never in the launch command line.
        self.assertIn('TEXT("-m parti --serve 18765")', panel)
        launch = panel[panel.index("FReply SPartiArchitectPanel::OnStartBackendClicked()"):]
        launch = launch[:launch.index("FReply SPartiArchitectPanel::OnNextVariantClicked()")]
        create_args = launch.split(
            "FPlatformProcess::CreateProc(")[1].split(");")[0]
        self.assertNotIn("BackendToken", create_args)


class TestHostWhitelistConfirmation(unittest.TestCase):
    """Increment 250: Host-whitelist confirmation (181/182 residual).

    The 181 parser took the text before the last colon / inside
    the first brackets, so malformed authorities passed as
    loopback; and PartiLocalServer(host=...) bound whatever it
    was given despite the "127.0.0.1 only" promise.
    """

    def test_malformed_host_authorities_rejected(self):
        for host in ("[::1]evil", "[::1] :18765", "[::1]:abc",
                     "[::1]:", "localhost:abc", "localhost:",
                     "localhost:0", "localhost:99999",
                     "localhost:-1", "localhost:+80",
                     "localhost: 18765", "::1:18765", "::1",
                     "localhost.:18765", "127.1:18765",
                     "0x7f000001:18765", "sub.localhost:18765",
                     "localhost@evil.com"):
            rejection = request_guard_rejection("GET", {"Host": host})
            self.assertIsNotNone(rejection, host)
            self.assertEqual(rejection[0], 403, host)
            self.assertIn("Host", rejection[1], host)

    def test_exact_loopback_authorities_pass(self):
        for host in ("127.0.0.1", "127.0.0.1:18765", "localhost",
                     "LOCALHOST:18765", "[::1]", "[::1]:18765"):
            self.assertIsNone(
                request_guard_rejection("GET", {"Host": host}), host)

    def test_origin_must_be_serialized_loopback_origin(self):
        for origin in ("http://localhost/path",
                       "http://localhost?x", "http://localhost#x",
                       "http://evil.com@localhost",
                       "http://local\thost", "http://localhost.",
                       "http://sub.localhost",
                       "http://localhost:abc"):
            rejection = request_guard_rejection("GET", {
                "Host": "127.0.0.1", "Origin": origin})
            self.assertIsNotNone(rejection, origin)
            self.assertEqual(rejection[0], 403, origin)
            self.assertIn("Origin", rejection[1], origin)
        for origin in ("http://localhost:18765", "http://[::1]",
                       "https://127.0.0.1:18765"):
            self.assertIsNone(request_guard_rejection("GET", {
                "Host": "127.0.0.1", "Origin": origin}), origin)

    def test_duplicate_guard_headers_and_non_loopback_bind(self):
        from email.message import Message
        headers = Message()
        headers["Host"] = "127.0.0.1"
        headers["Host"] = "evil.example.com"
        rejection = request_guard_rejection("GET", headers)
        self.assertIsNotNone(rejection)
        self.assertEqual(rejection[0], 403)
        self.assertIn("duplicate Host", rejection[1])
        for host in ("0.0.0.0", "192.168.1.5", "::1", ""):
            with self.assertRaises(ValueError, msg=host) as ctx:
                PartiLocalServer(host=host, port=0)
            self.assertIn("loopback", str(ctx.exception), host)

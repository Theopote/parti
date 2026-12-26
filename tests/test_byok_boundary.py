"""BYOK key boundary: the key never enters PartiCore (increment 53).

Until increment 52 the editor panel forwarded the API key through
PartiCore's FPartiBackendClient (Runtime), contradicting the
"keys never ship in Runtime" rule literally. The forwarder now lives
in PartiEditor (FPartiLlmSettingsClient), so a packaged Runtime build
cannot contain the path at all. These tests scan the actual module
trees so the boundary cannot silently drift back. They prove source
placement only -- UE compilation is still unverified until the
2026-12-26 real-machine acceptance.
"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE = ROOT / "ue-plugin/Parti/Source/PartiCore"
EDITOR = ROOT / "ue-plugin/Parti/Source/PartiEditor"


def _sources(tree):
    return [p for p in tree.rglob("*") if p.suffix in (".h", ".cpp", ".cs")]


class TestByokBoundary(unittest.TestCase):
    def test_particore_has_no_key_material(self):
        for path in _sources(CORE):
            text = path.read_text(encoding="utf-8")
            for token in ("ApiKey", "api_key", "RequestConfigureLlm",
                          "/v1/settings/llm"):
                self.assertNotIn(
                    token, text,
                    f"{token} found in Runtime source {path.relative_to(ROOT)}")

    def test_editor_owns_the_forwarder(self):
        header = (EDITOR / "Private/Network/PartiLlmSettingsClient.h")
        impl = (EDITOR / "Private/Network/PartiLlmSettingsClient.cpp")
        self.assertIn("class FPartiLlmSettingsClient",
                      header.read_text(encoding="utf-8"))
        body = impl.read_text(encoding="utf-8")
        self.assertIn('SetStringField(TEXT("api_key"), ApiKey)', body)
        self.assertIn("/v1/settings/llm", body)
        # Masked-key receipt is still surfaced, never the key itself.
        self.assertIn("api_key_masked", body)

    def test_panel_calls_editor_client_not_core(self):
        panel = (EDITOR / "Private/UI/SPartiArchitectPanel.cpp").read_text(
            encoding="utf-8")
        self.assertIn("FPartiLlmSettingsClient::RequestConfigureLlm(", panel)
        self.assertNotIn("FPartiBackendClient::RequestConfigureLlm(", panel)

    def test_editor_build_declares_http_and_json(self):
        build = (EDITOR / "PartiEditor.Build.cs").read_text(encoding="utf-8")
        self.assertIn('"HTTP"', build)
        self.assertIn('"Json"', build)


if __name__ == "__main__":
    unittest.main()

"""Increment 183: panel dropdown options from the backend.

External review adopted by Navi 2026-12-30: the UE panel
hardcoded six option lists (programs / typologies / styles /
layouts / form presets / roof forms) in C++, a second copy
that drifts from the backend registries it selects from.
/health now serves panel_options from those same registries;
the panel keeps only named single-value offline defaults
until a health check replaces them, preserves selections by
value, and names any reset or missing list.
"""
import json
import unittest
import urllib.request
from pathlib import Path

from parti.form_grammar import ROOF_FORMS
from parti.masterplan import MASTERPLAN_LAYOUTS
from parti.server import PartiLocalServer, panel_options
from parti.style import PRESETS
from parti.typology import TYPOLOGIES

ROOT = Path(__file__).resolve().parents[1]
PANEL_CPP = (ROOT / "ue-plugin/Parti/Source/PartiEditor/Private/UI"
             / "SPartiArchitectPanel.cpp")
CLIENT_CPP = (ROOT / "ue-plugin/Parti/Source/PartiCore/Private/Network"
              / "PartiBackendClient.cpp")
CLIENT_H = (ROOT / "ue-plugin/Parti/Source/PartiCore/Public/Network"
            / "PartiBackendClient.h")


class TestPanelOptionsSource(unittest.TestCase):
    def test_lists_come_from_the_validating_registries(self):
        opts = panel_options()
        self.assertEqual(opts["typologies"], list(TYPOLOGIES))
        self.assertEqual(opts["styles"], sorted(PRESETS))
        self.assertEqual(opts["layouts"], list(MASTERPLAN_LAYOUTS))
        self.assertEqual(
            opts["roof_forms"], ["preset_default", *ROOF_FORMS])
        self.assertEqual(
            set(opts["programs"]),
            {"house", "cafe", "office", "office2"})
        self.assertEqual(
            set(opts["form_presets"]),
            {"cantilever_view_villa", "twin_tower_skybridge",
             "neo_chinese_courtyard_hall"})

    def test_no_duplicates_or_empty_entries(self):
        for name, values in panel_options().items():
            self.assertTrue(values, name)
            self.assertEqual(len(values), len(set(values)), name)
            self.assertTrue(all(isinstance(v, str) and v
                                for v in values), name)

    def test_health_serves_panel_options(self):
        server = PartiLocalServer(host="127.0.0.1", port=0,
                                  auth_token="")
        server.start_background()
        try:
            with urllib.request.urlopen(
                    f"http://127.0.0.1:{server.port}/health",
                    timeout=30) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        finally:
            server.stop()
        self.assertEqual(body["panel_options"], panel_options())
        self.assertEqual(body["panel_options_source"],
                         "backend_single_source")
        # Legacy top-level lists stay for older clients.
        self.assertEqual(body["presets"], sorted(PRESETS))
        self.assertEqual(body["typologies"], list(TYPOLOGIES))
        self.assertEqual(body["layouts"], list(MASTERPLAN_LAYOUTS))


class TestPanelConsumesBackendOptions(unittest.TestCase):
    def test_cpp_hardcoded_lists_retired(self):
        src = PANEL_CPP.read_text(encoding="utf-8")
        # Values that only existed in the hardcoded lists;
        # the offline defaults are single named values.
        for retired in ("mediterranean_villa", "kyoto_machiya",
                        "podium_tower", "stepped_terrace",
                        "hillside_cluster", "single_plot",
                        "cantilever_view_villa", "barrel_vault",
                        "folded_plate", "office2"):
            self.assertNotIn(f'TEXT("{retired}")', src, retired)
        self.assertIn("offline default", src)
        self.assertIn("ApplyPanelOptions", src)
        self.assertIn("not offered by backend, reset to", src)

    def test_client_parses_and_names_missing_lists(self):
        src = CLIENT_CPP.read_text(encoding="utf-8")
        self.assertIn('TEXT("panel_options")', src)
        for field in ("programs", "typologies", "styles",
                      "layouts", "form_presets", "roof_forms"):
            self.assertIn(f'TEXT("{field}")', src, field)
        self.assertIn("Panel options not provided by backend", src)
        self.assertIn("offline defaults kept, named", src)
        header = CLIENT_H.read_text(encoding="utf-8")
        self.assertIn("FPartiPanelOptions", header)
        self.assertIn("FOnPartiHealthReceived", header)


if __name__ == "__main__":
    unittest.main()

"""Cross-end UE 5.8 plugin & GitHub CI contract verification tests.

Runs on every GitHub Actions Ubuntu/Windows runner (no UE install needed)
to guarantee:
1. ue-plugin/Parti/Parti.uplugin is valid JSON with PartiCore (Runtime),
   PartiEditor (Editor), and GeometryScripting enabled.
2. C++ FPartiHybridParser::ExpectedSchemaVersion stays locked to Python's
   HYBRID_SCHEMA_VERSION (zero cross-end schema drift).
3. Runtime module PartiCore never includes Editor-only headers
   (UnrealEd, LevelEditor, PartiEditor) — enforcing the Runtime/Editor split.
4. GitHub CI workflow and .gitattributes files exist and are well-formed.
"""
import json
import re
import unittest
from pathlib import Path

from parti.hybrid_compiler import HYBRID_SCHEMA_VERSION

ROOT = Path(__file__).resolve().parent.parent
UE_PLUGIN = ROOT / "ue-plugin" / "Parti"


class TestUEPluginContracts(unittest.TestCase):
    def test_uplugin_descriptor_valid_and_two_modules(self):
        data = json.loads((UE_PLUGIN / "Parti.uplugin").read_text(encoding="utf-8"))
        self.assertEqual(data["FileVersion"], 3)
        modules = {m["Name"]: m["Type"] for m in data["Modules"]}
        self.assertEqual(modules.get("PartiCore"), "Runtime")
        self.assertEqual(modules.get("PartiEditor"), "Editor")
        plugins = {p["Name"]: p["Enabled"] for p in data.get("Plugins", [])}
        self.assertTrue(plugins.get("GeometryScripting"))

    def test_cpp_parser_schema_version_matches_python(self):
        header = (UE_PLUGIN / "Source" / "PartiCore" / "Public" / "Data"
                  / "PartiHybridParser.h").read_text(encoding="utf-8")
        m = re.search(r'ExpectedSchemaVersion\s*=\s*TEXT\("([^"]+)"\)', header)
        self.assertIsNotNone(m, "ExpectedSchemaVersion not found in PartiHybridParser.h")
        self.assertEqual(m.group(1), HYBRID_SCHEMA_VERSION)

    def test_particore_runtime_has_no_editor_includes(self):
        core_dir = UE_PLUGIN / "Source" / "PartiCore"
        forbidden = ("UnrealEd", "LevelEditor", "PartiEditor", "ScopedTransaction", "Editor.h")
        forbidden_calls = ("->GetActorLabel(", "->SetActorLabel(")
        for path in list(core_dir.rglob("*.h")) + list(core_dir.rglob("*.cpp")):
            text = path.read_text(encoding="utf-8")
            for bad in forbidden:
                self.assertNotIn(
                    f'#include "{bad}', text,
                    f"Runtime module file {path.name} must not include Editor header {bad}",
                )
            for call in forbidden_calls:
                self.assertNotIn(
                    call, text,
                    f"Runtime module file {path.name} must not call Editor-only {call} "
                    f"(use GetActorNameOrLabel() in PartiCore)",
                )

    def test_github_ci_and_gitattributes_present(self):
        ci_text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("python-core-tests", ci_text)
        self.assertIn("schema-and-preset-drift-guard", ci_text)
        self.assertIn("ue-plugin-contract-check", ci_text)
        self.assertTrue((ROOT / ".github" / "workflows" / "ue-self-hosted-build.yml").exists())
        ga_text = (ROOT / ".gitattributes").read_text(encoding="utf-8")
        self.assertIn("eol=lf", ga_text)

    def test_cpp_sweep_tangent_material_and_translucent_glass_contracts(self):
        compiler_cpp = (
            UE_PLUGIN / "Source" / "PartiCore" / "Private" / "Compiler"
            / "PartiHybridCompiler.cpp"
        ).read_text(encoding="utf-8")
        self.assertIn("MakeFromXZ", compiler_cpp)
        self.assertNotIn("MakeFromZ(", compiler_cpp)
        self.assertIn("Sweep.MaterialSlot", compiler_cpp)
        self.assertIn("EnableMitering", compiler_cpp)
        self.assertIn("M_SimpleTranslucent", compiler_cpp)

    def test_cross_end_panel_form_subdivision_and_camera_wiring(self):
        panel_cpp = (
            UE_PLUGIN / "Source" / "PartiEditor" / "Private" / "UI"
            / "SPartiArchitectPanel.cpp"
        ).read_text(encoding="utf-8")
        client_cpp = (
            UE_PLUGIN / "Source" / "PartiCore" / "Private" / "Network"
            / "PartiBackendClient.cpp"
        ).read_text(encoding="utf-8")
        # Increment 183: layout options (incl. subdivision)
        # come from the backend panel_options, not a C++ list.
        self.assertIn("ApplyPanelOptions", panel_cpp)
        self.assertIn('TEXT("layouts")', client_cpp)
        self.assertIn("OnCompileFormRecipeClicked", panel_cpp)
        self.assertIn("OnCycleCameraViewClicked", panel_cpp)
        self.assertIn("OnToggleLanguageClicked", panel_cpp)
        self.assertIn("OnPlaceAnchorAtViewportClicked", panel_cpp)
        self.assertIn("OnTestLlmConnectionClicked", panel_cpp)
        self.assertIn("CreateLocalAwareRequest", client_cpp)
        self.assertIn('TEXT("/v1/form/compile")', client_cpp)
        self.assertIn('TEXT("/v1/cameras/plan")', client_cpp)

    def test_llm_diagnostics_bilingual_and_redacted(self):
        from parti.llm import _diagnose_http_error, test_llm_connection

        code, en, zh = _diagnose_http_error(401, "invalid key", "deepseek-chat")
        self.assertEqual(code, "invalid_api_key")
        self.assertIn("401", en)
        self.assertIn("401", zh)

        code2, _, zh2 = _diagnose_http_error(402, "insufficient balance", "deepseek-chat")
        self.assertEqual(code2, "insufficient_balance")
        self.assertIn("余额不足", zh2)

        # Unconfigured env returns structured failure without throwing
        res = test_llm_connection()
        if not res["ok"]:
            self.assertIn("detail_zh", res)
            self.assertIn("detail_en", res)

    def test_compiler_subpackage_and_subdivision_masterplan_route(self):
        import time
        from parti.examples import house, office_two_floor
        from parti.masterplan import masterplan_from_subdivision
        from parti.plot_polygon import PlotPolygon, solve_plot_subdivision
        from parti.server import handle_form_compile_request, handle_masterplan_request

        # 1. hybrid_compiler.py stays a thin facade over parti/compiler/
        facade_lines = (ROOT / "parti" / "hybrid_compiler.py").read_text(encoding="utf-8").splitlines()
        self.assertLess(len(facade_lines), 150)
        self.assertTrue((ROOT / "parti" / "compiler" / "roofs.py").exists())
        self.assertTrue((ROOT / "parti" / "compiler" / "facades.py").exists())

        # 2. skyline_gradient capping a 2-floor program onto a 1-floor secondary parcel never crashes
        sub = solve_plot_subdivision(PlotPolygon(
            vertices_m=((0, 0), (110, 0), (110, 76), (0, 76)),
            street_edge_indices=(0,),
        ))
        progs = [
            ("P0", office_two_floor(), "bar", "neo_chinese"),
            ("P1", office_two_floor(), "u_courtyard", "neo_chinese"),
            ("P2", house(), "bar", "neo_chinese"),
            ("P3", office_two_floor(), "bar", "neo_chinese"),
            ("P4", office_two_floor(), "o_courtyard", "neo_chinese"),
            ("P5", house(), "l_wing", "neo_chinese"),
        ]
        mp = masterplan_from_subdivision(sub, progs, skyline_gradient=True)
        self.assertEqual(mp.metrics.building_count, 6)

        # 3. /v1/masterplan layout="subdivision" builds 6 buildings in fast shell-only mode
        t0 = time.perf_counter()
        out = handle_masterplan_request({
            "layout": "subdivision",
            "style_family": "neo_chinese",
            "skyline_gradient": True,
        })
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["masterplan_metrics"]["building_count"], 6)
        self.assertLess(elapsed_ms, 800.0)

        # 4. /v1/form/compile accepts roof_form override
        dome_out = handle_form_compile_request({
            "preset": "neo_chinese_courtyard_hall",
            "style_id": "classical",
            "roof_form": "dome",
        })
        self.assertEqual(dome_out["status"], "ok")
        self.assertIn("dome", dome_out["form_evaluation"]["metrics"]["roof_forms_used"])


if __name__ == "__main__":
    unittest.main()

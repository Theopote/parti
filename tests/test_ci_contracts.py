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
        for path in list(core_dir.rglob("*.h")) + list(core_dir.rglob("*.cpp")):
            text = path.read_text(encoding="utf-8")
            for bad in forbidden:
                self.assertNotIn(
                    f'#include "{bad}', text,
                    f"Runtime module file {path.name} must not include Editor header {bad}",
                )

    def test_github_ci_and_gitattributes_present(self):
        ci_text = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("python-core-tests", ci_text)
        self.assertIn("schema-and-preset-drift-guard", ci_text)
        self.assertIn("ue-plugin-contract-check", ci_text)
        self.assertTrue((ROOT / ".github" / "workflows" / "ue-self-hosted-build.yml").exists())
        ga_text = (ROOT / ".gitattributes").read_text(encoding="utf-8")
        self.assertIn("eol=lf", ga_text)


if __name__ == "__main__":
    unittest.main()

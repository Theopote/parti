"""Pin docs/ue-acceptance-checklist.md to repo facts (increment 42).

The checklist is what Navi runs on a real UE machine; its golden-corpus
numbers, plugin version and honesty boundaries must not drift from the
manifest / uplugin / source it describes. If a number changes, this test
fails and the checklist gets updated in the same commit -- never silently.
"""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = (ROOT / "docs" / "ue-acceptance-checklist.md").read_text(encoding="utf-8")


class TestUeAcceptanceChecklist(unittest.TestCase):
    def test_four_sections_present(self):
        for heading in (
            "## 1. 构建日志",
            "## 2. UE 插件加载",
            "## 3. Nanite 烘焙与卸载验证",
            "## 4. CompiledGeometry 消费",
        ):
            self.assertIn(heading, DOC)
        # Each item carries steps / pass criteria / evidence / failure record.
        self.assertEqual(DOC.count("**操作步骤**"), 4)
        self.assertEqual(DOC.count("**通过判据**"), 4)
        self.assertEqual(DOC.count("**证据留存**"), 4)
        self.assertEqual(DOC.count("**失败时记录**"), 4)

    def test_golden_numbers_match_manifest(self):
        manifest = json.loads(
            (ROOT / "examples" / "compiled" / "manifest.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(
            set(manifest["documents"]), {"cafe", "house", "office", "office2"}
        )
        for name, doc in manifest["documents"].items():
            self.assertIn(doc["file"], DOC, name)
            self.assertIn(str(doc["face_count"]), DOC, name)
            self.assertIn(str(doc["consumer"]["triangle_count"]), DOC, name)
            self.assertIn(str(doc["consumer"]["total_area_m2"]), DOC, name)
            self.assertIn(doc["sha256"][:12], DOC, name)

    def test_plugin_version_matches_uplugin(self):
        uplugin = json.loads(
            (ROOT / "ue-plugin" / "Parti" / "Parti.uplugin").read_text(
                encoding="utf-8"
            )
        )
        self.assertIn(uplugin["VersionName"], DOC)
        self.assertIn(uplugin["FriendlyName"], DOC)
        for module in uplugin["Modules"]:
            self.assertIn(module["Name"], DOC)

    def test_honesty_boundaries_stated(self):
        # Bake covers the preview shell + native ISM groups (2026-12-27
        # verdict item 1); CompiledGeometry has no UE import entry yet.
        # Both must stay explicit so acceptance cannot pass on a
        # substitute success. Button label updated in Navi's bilingual
        # panel rework (fbac392 sync): old assertion pinned the previous
        # English-only label, behaviour unchanged.
        self.assertIn("预览壳 + 原生 ISM 组", DOC)
        self.assertIn("尚无 UE 导入入口", DOC)
        self.assertIn("不要用相近功能的成功", DOC)
        panel = (
            ROOT
            / "ue-plugin/Parti/Source/PartiEditor/Private/UI/SPartiArchitectPanel.cpp"
        ).read_text(encoding="utf-8")
        self.assertIn("Bake Native Nanite StaticMesh", panel)
        self.assertIn("烘焙为原生 Nanite 静态网格 (可卸插件)", panel)
        self.assertIn("Bake Native Nanite StaticMesh", DOC)


if __name__ == "__main__":
    unittest.main()

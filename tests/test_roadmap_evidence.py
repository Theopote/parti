"""Pin roadmap M1 claims to evidence (increment 44).

M1 was marked complete while UE-side claims had no in-repo evidence:
compile log not in repo, bake covers the preview shell only,
CompiledGeometry has no UE import entry, and the BYOK key transits
PartiCore (Runtime) despite the anti-pattern. Until the 2026-12-26
real-machine acceptance fills verdicts back in, docs must keep the
downgraded wording; counts must match the code they describe.
"""
import unittest
from pathlib import Path

from parti.style import PRESETS
from parti.typology import TYPOLOGIES

ROOT = Path(__file__).resolve().parent.parent
ROADMAP = (ROOT / "docs/roadmap-and-milestones.md").read_text(encoding="utf-8")
README = (ROOT / "README.md").read_text(encoding="utf-8")
ARCH = (ROOT / "docs/architecture-v2.md").read_text(encoding="utf-8")


class TestRoadmapEvidence(unittest.TestCase):
    def test_m1_not_claimed_complete_before_acceptance(self):
        self.assertNotIn("✅ **已完成**", ROADMAP)
        self.assertIn("待真机验收（2026-12-26）", ROADMAP)
        self.assertIn("待 2026-12-26 真机验收", ARCH)
        self.assertNotIn("M1（已完成", ARCH)
        self.assertIn("未验收项不算完成", README)

    def test_counts_match_code(self):
        self.assertEqual(len(TYPOLOGIES), 6)
        self.assertEqual(len(PRESETS), 8)
        self.assertIn("6 种体块原型", ROADMAP)
        self.assertIn("8 套全球风格", ROADMAP)
        preset_files = list((ROOT / "presets").glob("*.json"))
        self.assertEqual(len(preset_files), len(PRESETS))

    def test_evidence_levels_and_gaps_stated(self):
        for phrase in (
            "已验证",
            "源码存在",
            "只烘预览壳",
            "尚无导入入口",
            "构建日志未入仓",
            "与下方禁止事项 4",
            "M1 验收标准（Exit Criteria",
        ):
            self.assertIn(phrase, ROADMAP)

    def test_byok_transit_fact_still_true(self):
        # The downgrade rests on this source fact; if the client moves
        # out of PartiCore, this fails and the docs get upgraded in the
        # same commit instead of drifting.
        client = (
            ROOT
            / "ue-plugin/Parti/Source/PartiCore/Public/Network/PartiBackendClient.h"
        ).read_text(encoding="utf-8")
        self.assertIn("ApiKey", client)
        self.assertIn("PartiBackendClient", README)

    def test_bake_scope_not_overclaimed_in_readme(self):
        self.assertIn("当前烘焙仅覆盖预览壳", README)
        self.assertNotIn("一键烘焙为纯 UE 原生", README)


if __name__ == "__main__":
    unittest.main()

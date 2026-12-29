"""Pin roadmap M1 claims to evidence (increment 44, verdict backfill 55).

M1 was marked complete while UE-side claims had no in-repo evidence.
The 2026-12-26 real-machine verdict (acceptance-evidence/2026-12-26/)
passed build and plugin load, left Nanite bake/uninstall unexecuted,
and confirmed the CompiledGeometry import gap; increment 55 backfilled
those verdicts into the roadmap/README/architecture wording and flipped
the pins below to match. M1 must still not be claimed complete, and
counts must match the code they describe.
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
        # Increment 55 flip: verdict came back partial (build/load pass,
        # bake unexecuted, CompiledGeometry gap), so the pre-acceptance
        # wording is replaced by the partial-pass wording — still not
        # complete.
        # Increment 133 flip: the 2026-12-27 second verdict passed the
        # Nanite bake (roadmap section below already recorded it; the
        # M1 summary line and README still said unexecuted). Pins now
        # match the newer verdict; M1 still not complete.
        self.assertIn("UE 真机验收部分通过（2026-12-26", ROADMAP)
        self.assertIn("2026-12-27 二次复验 Nanite 烘焙成功", ROADMAP)
        self.assertNotIn("Nanite 烘焙未执行", ROADMAP)
        self.assertIn("构建/加载已于 2026-12-26 真机通过", ARCH)
        self.assertNotIn("M1（已完成", ARCH)
        self.assertIn("未验收项不算完成", README)

    def test_counts_match_code(self):
        self.assertEqual(len(TYPOLOGIES), 6)
        self.assertEqual(len(PRESETS), 13)  # inc.73 WP-8 brutalist_monolith (12 styled + plain)
        self.assertIn("6 种体块原型", ROADMAP)
        self.assertIn("13 套全球风格", ROADMAP)  # inc.73 count 12->13
        preset_files = list((ROOT / "presets").glob("*.json"))
        self.assertEqual(len(preset_files), len(PRESETS))

    def test_evidence_levels_and_gaps_stated(self):
        for phrase in (
            "已验证",
            "源码存在",
            # Increment 55 flips: bake scope widened at 57bc3db (ISM in,
            # lights out) but GUI bake still unexecuted; build log is
            # now in the repo as verdict evidence.
            "灯光仍不进烘焙",
            "尚无导入入口",
            "构建日志已入仓",
            "acceptance-evidence/2026-12-26/verdict.md",
            "转发已移入 PartiEditor",
            "M1 验收标准（Exit Criteria",
        ):
            self.assertIn(phrase, ROADMAP)

    def test_byok_transit_fact_now_fixed(self):
        # Increment 53 moved the key forwarder out of PartiCore; the
        # docs were upgraded in the same commit. If ApiKey ever returns
        # to the Runtime client header, this fails (full scan in
        # tests/test_byok_boundary.py).
        client = (
            ROOT
            / "ue-plugin/Parti/Source/PartiCore/Public/Network/PartiBackendClient.h"
        ).read_text(encoding="utf-8")
        self.assertNotIn("ApiKey", client)
        self.assertIn("FPartiLlmSettingsClient", README)

    def test_bake_scope_not_overclaimed_in_readme(self):
        # Increment 55 flip: ISM joined the bake at 57bc3db.
        # Increment 133 flip: 2026-12-27 verdict passed the Nanite
        # bake, so "GUI bake unexecuted" is stale; the pending
        # remove-plugin screenshot must stay named instead.
        self.assertIn("ISM 已纳入原生烘焙", README)
        self.assertIn("Nanite 烘焙成功", README)
        self.assertIn("拔插件重开截图待补", README)
        self.assertNotIn("GUI 烘焙与卸载重开实操未执行", README)
        self.assertNotIn("一键烘焙为纯 UE 原生", README)


if __name__ == "__main__":
    unittest.main()

"""README status claims stay aligned with verified evidence (increment 133).

Mlin's 2026-12-28 review named the README (stuck at 2026-12-26) as the
first thing to sync: it still said Nanite baking was unexecuted after the
2026-12-27 real-machine re-verification passed it, and still said 8 styles
after the preset set reached 13. These tests pin the synced claims and the
honest boundaries so the README cannot silently drift stale again; when a
claim legitimately changes, update README and this file together and say so.
"""

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")


class ReadmeStatusTests(unittest.TestCase):
    def test_status_date_and_increment_are_current(self):
        self.assertIn("当前状态（2026-12-29，增量 155）", README)  # inc.155
        self.assertNotIn("当前状态（2026-12-26）", README)

    def test_stale_claims_removed(self):
        # Superseded by the 2026-12-27 verdict / 13-preset set; re-adding
        # any of these means the README drifted behind verified evidence.
        for stale in (
            "Nanite 烘焙/卸载未执行",
            "GUI 烘焙与卸载重开实操未执行",
            "烘焙实操待验收",
            "8套风格",
        ):
            self.assertNotIn(stale, README)

    def test_verified_milestones_named(self):
        for claim in (
            "WP-1 → WP-12 已走完",
            "Nanite 烘焙成功",
            "CompiledGeometry 维持冻结走 Hybrid",
            "BYOK 真实 LLM 首跑已完成一次",
            "单体 7/7 无静默回退",
            "总图 1 例当时按设计未咨询 LLM",
        ):
            self.assertIn(claim, README)

    def test_honest_boundaries_named(self):
        # First run is pipeline evidence, not an architect verdict; the
        # uncompiled C++ and pending real-machine items stay named.
        for boundary in (
            "不构成「像建筑师」的结论",
            "C++ 尚未编译进真机",
            "拔插件重开截图",
            "M1 仍未完成",
            "不合成总分",
        ):
            self.assertIn(boundary, README)

    def test_document_links_exist(self):
        links = re.findall(r"\]\((docs/[^)]+)\)", README)
        self.assertGreaterEqual(len(links), 10)
        for link in links:
            self.assertTrue((ROOT / link).is_file(), link)

    def test_stated_test_count_matches_suite(self):
        stated = {int(n) for n in re.findall(r"(\d+) 测试", README)}
        self.assertEqual(len(stated), 1, stated)
        suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"))
        self.assertEqual(stated.pop(), suite.countTestCases())


if __name__ == "__main__":
    unittest.main()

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
        self.assertIn("当前状态（2027-01-02，增量 272）", README)  # inc.272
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

    def test_deepseek_rerun_closed_not_pending(self):
        # Increment 216: the 2026-12-31 DeepSeek extended-set rerun
        # closed the five-fallback question (16/16 consulted, silent
        # fallback 0); README must not drift back to asking for a
        # recharge/key for a rerun that already happened.
        self.assertIn("DeepSeek 同集重跑已于 2026-12-31 定论关闭", README)
        self.assertIn("silent_fallback 0", README)
        for stale in ("同集重跑待充值", "5 例回退待再验"):
            self.assertNotIn(stale, README)

    def test_channel_probe_rerun_recorded_not_pending(self):
        # Increment 249: formal probe (66/120) plus the 4-case campus
        # subset rerun (20/36) completed density/declared-vs-actual;
        # docs must not drift back to "probe not run yet".
        self.assertIn("九通道探针真跑补齐", README)
        self.assertIn("density/declared-vs-actual 已验", README)
        runbook = (ROOT / "docs" / "byok-llm-runbook.md").read_text(
            encoding="utf-8")
        self.assertNotIn("判据 233 预写、真跑未跑", runbook)
        self.assertIn("校园子集 2027-01-02 补跑 20/36", runbook)

    def test_footprint_pair_run_recorded_not_pending(self):
        # Increment 254: footprint pair ran 10/18 (explicit
        # brief_required, omitted model_spontaneous; 3/4 buildings
        # capped to anchor named in both cases); docs must not drift
        # back to "footprint pair not yet run".
        self.assertIn("footprint 探针判据预写并真跑 10/18", README)
        self.assertIn("超锚区钳制具名", README)
        runbook = (ROOT / "docs" / "byok-llm-runbook.md").read_text(
            encoding="utf-8")
        self.assertNotIn("building_footprint 配对判据预写、尚未真跑",
                         runbook)
        self.assertIn("254 配对真跑 10/18", runbook)

    def test_footprint_line_closeout_not_overclaimed(self):
        # Increment 267: footprint three-layout probe met criteria a
        # second consecutive run (13/27, courtyard spacing 3.0 m, no
        # bespoke cross-floor fallback); README records the close-out
        # as discussable, not as design quality or a closed line.
        self.assertIn("三布局连续第二跑全达成", README)
        self.assertIn("footprint 线可议收尾、不记设计质量", README)

    def test_footprint_closeout_brief_undecided(self):
        # Increment 271 briefed the options undecided; increment 272
        # lands Navi's 2027-01-02 decision for option A (close the
        # footprint line, completeness presentation-only, not
        # graded). Docs must keep the brief's options and the
        # no-retroactive-regrade rule, and must not drift back to
        # undecided or forward to graded.
        self.assertIn("272 Navi 选 A 定夺 footprint 收尾", README)
        self.assertIn("完整性只呈现不成 graded", README)
        self.assertNotIn("271 收尾/graded 定夺简报备选项、未定夺",
                         README)
        harness = (ROOT / "docs" / "eval-harness.md").read_text(
            encoding="utf-8")
        for marker in ("选项 A（建议）", "选项 B", "选项 C",
                       "不得事后改判", "增量 272：定夺已落",
                       "Navi 选 A", "只呈现、不成 graded",
                       "真实例时重开"):
            self.assertIn(marker, harness)

    def test_footprint_closeout_decision_recorded(self):
        # Increment 272: the decision, its reopen trigger and the
        # next directions are recorded in CHANGELOG so the closed
        # line is not silently reopened or read as graded.
        changelog = (ROOT / "CHANGELOG.md").read_text(
            encoding="utf-8")
        for marker in ("## 增量 272", "Navi 2027-01-02 22:38 选 A",
                       "Mlin 升级判据建议未采纳",
                       "bespoke 换风格二次供给与同一 session_id "
                       "会话合并待定夺"):
            self.assertIn(marker, changelog)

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

    def test_changelog_holds_increment_chronicle(self):
        # Increment 198 (architecture queue P3-1): the per-increment
        # chronicle moved verbatim to CHANGELOG.md; README keeps only the
        # current-status summary and links there, so the chronicle cannot
        # silently vanish or creep back into the status paragraph.
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        for marker in ("增量 148", "增量 169", "增量 197 起会话表生命周期统一"):
            self.assertIn(marker, changelog)
        self.assertIn("](CHANGELOG.md)", README)
        for chronicle in ("增量 148", "增量 197 起"):
            self.assertNotIn(chronicle, README)

    def test_pyproject_workflow_reference_exists(self):
        # P3-1: pyproject pointed at a nonexistent tests.yml; every
        # workflow path it names must be a real file in the checkout.
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        refs = re.findall(r"\.github/workflows/[\w.-]+\.yml", pyproject)
        self.assertTrue(refs)
        for ref in refs:
            self.assertTrue((ROOT / ref).is_file(), ref)

    def test_status_paragraph_stays_a_summary(self):
        # The status blockquote is a summary, not the chronicle: bound its
        # length so per-increment detail goes to CHANGELOG.md instead.
        status = [line for line in README.splitlines()
                  if line.startswith("> **当前状态")]
        self.assertEqual(len(status), 1)
        self.assertLess(len(status[0]), 1500)


if __name__ == "__main__":
    unittest.main()

"""Stale BYOK-pending claims swept from current surfaces (increment 223).

The extended-set rerun closed 2026-12-31 (16/16 consulted,
silent_fallback 0) and Gemini ran as second provider 2026-12-30,
yet the demo script's honesty line and two current docs still
said the extended set had never run / was waiting for a key --
the same stale-ask failure the README pin (increment 216) fixed
for the README alone. CHANGELOG history keeps its original
wording; only current surfaces are pinned here.
"""
import pathlib
import unittest

from parti.demo_script import build_demo_script

ROOT = pathlib.Path(__file__).resolve().parent.parent

STALE = ("等 key", "尚未有 LLM 真跑", "未做真实 LLM",
         "真跑等 Navi", "待 BYOK 真跑",
         "waiting on Navi's key",
         "awaits the BYOK true run")


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class StaleByokClaimsTests(unittest.TestCase):
    def test_demo_script_honesty_line_current(self):
        script = build_demo_script(
            "湖边住宅",
            selected_candidate_id="cand_a_brief_faithful")
        text = str(script)
        self.assertIn("2026-12-31 定论", text)
        self.assertIn("不构成推敲质量结论", text)
        for stale in STALE:
            self.assertNotIn(stale, text)

    def test_eval_harness_doc_current(self):
        doc = _read("docs/eval-harness.md")
        self.assertIn("扩展集已于 2026-12-31 完成 DeepSeek 同集真跑定论",
                      doc)
        self.assertIn("Gemini 第二 provider", doc)
        for stale in STALE:
            self.assertNotIn(stale, doc)

    def test_masterplan_llm_doc_current(self):
        doc = _read("docs/masterplan-llm.md")
        self.assertIn("真实 LLM 总图已随扩展集真跑", doc)
        for stale in STALE:
            self.assertNotIn(stale, doc)

    def test_no_stale_claims_in_current_code(self):
        for path in sorted((ROOT / "parti").rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            for stale in STALE:
                self.assertNotIn(
                    stale, text,
                    f"{path.relative_to(ROOT)}: {stale}")

    def test_changelog_history_not_rewritten(self):
        # Historical entries keep their at-the-time wording; the
        # sweep must not falsify the record to pass the pins.
        self.assertIn("真跑待 key", _read("CHANGELOG.md"))


if __name__ == "__main__":
    unittest.main()

"""UI v3 panel & backend unlock/scope/program lock contract tests."""
import json
import unittest
import urllib.request
from pathlib import Path

from parti.architect_agent import ArchitectSession, DesignBrief
from parti.server import PartiLocalServer

ROOT = Path(__file__).resolve().parents[1]
PANEL_CPP = (ROOT / "ue-plugin/Parti/Source/PartiEditor/Private/UI"
             / "SPartiArchitectPanel.cpp")
PANEL_H = (ROOT / "ue-plugin/Parti/Source/PartiEditor/Private/UI"
           / "SPartiArchitectPanel.h")
SPEC_MD = ROOT / "docs/ui-v3-spec.md"


class TestUiV3BackendLocksAndUnlock(unittest.TestCase):
    def test_scope_and_program_locks_honoured_in_planner(self):
        sess = ArchitectSession()
        sess.lock("scope", "scope", "masterplan", "user_locked")
        sess.lock("program", "program", "cafe", "user_locked")
        res = sess.design(DesignBrief(prompt="一座两层住宅"))
        self.assertTrue(res.decision.is_masterplan)
        self.assertEqual(res.decision.example_program, "cafe")
        sess.unlock("scope")
        res2 = sess.design(DesignBrief(prompt="一座两层住宅"))
        self.assertFalse(res2.decision.is_masterplan)
        self.assertEqual(res2.decision.example_program, "cafe")

    def test_session_unlock_http_endpoint(self):
        server = PartiLocalServer(host="127.0.0.1", port=0, auth_token="")
        server.start_background()
        try:
            def post(path, payload):
                req = urllib.request.Request(
                    f"http://127.0.0.1:{server.port}{path}",
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=15) as resp:
                    return resp.status, json.loads(resp.read().decode("utf-8"))

            code, locked = post("/v1/session/lock", {
                "session_id": "ui_v3_test",
                "element_id": "style_id",
                "kind": "style",
                "pinned_value": "neo_chinese",
            })
            self.assertEqual(code, 200)
            self.assertEqual(locked["status"], "ok")

            code, unlocked = post("/v1/session/unlock", {
                "session_id": "ui_v3_test",
                "element_id": "style_id",
            })
            self.assertEqual(code, 200)
            self.assertTrue(unlocked["removed"])

            code, unlocked_again = post("/v1/session/unlock", {
                "session_id": "ui_v3_test",
                "element_id": "style_id",
            })
            self.assertEqual(code, 200)
            self.assertFalse(unlocked_again["removed"])
        finally:
            server.stop()


class TestUiV3PanelStructure(unittest.TestCase):
    def test_spec_and_three_tab_architecture_present(self):
        self.assertTrue(SPEC_MD.exists())
        cpp = PANEL_CPP.read_text(encoding="utf-8")
        hdr = PANEL_H.read_text(encoding="utf-8")
        for symbol in (
            "BuildTopBar",
            "BuildTabBar",
            "BuildDesignTab",
            "BuildCompareTab",
            "BuildDeliveryTab",
            "BuildSettingsTab",
            "SPartiMassingPlanPreview",
            "OnToggleSculptModeClicked",
            "OnToggleLockClicked",
            "OnSkipCritiqueProposalClicked",
            "OnApplySelectedCandidateClicked",
            "RequestDesignCandidates",
            "RequestSelectCandidate",
            "RequestUnlockElement",
            "EM_PartiSculpt",
        ):
            self.assertIn(symbol, cpp, symbol)
        self.assertIn("SWidgetSwitcher", hdr)
        self.assertIn("SelectionReasonText", hdr)


if __name__ == "__main__":
    unittest.main()

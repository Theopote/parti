"""Increment 220: panel session save/restore wiring.

Increment 219 gave the backend /v1/session/export and
/v1/session/restore, but the panel had no way to persist a
session document: a backend restart still lost the co-design
session from the architect's seat. Now the Delivery tab has
Save/Restore Session buttons; the client names every failure
(empty id, malformed document, unknown session 404, live
conflict 409) and never retries a conflict itself -- the
panel parks the document and only a second explicit click
sends replace_existing=true. C++ is source-pinned per
function; it is not compiled here -- that waits for Navi's
UE machine (checklist item 10).
"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLIENT = (ROOT / "ue-plugin/Parti/Source/PartiCore/Private"
          "/Network/PartiBackendClient.cpp").read_text(
              encoding="utf-8")
CLIENT_H = (ROOT / "ue-plugin/Parti/Source/PartiCore/Public"
            "/Network/PartiBackendClient.h").read_text(
                encoding="utf-8")
PANEL = (ROOT / "ue-plugin/Parti/Source/PartiEditor/Private"
         "/UI/SPartiArchitectPanel.cpp").read_text(
             encoding="utf-8")
PANEL_H = (ROOT / "ue-plugin/Parti/Source/PartiEditor/Private"
           "/UI/SPartiArchitectPanel.h").read_text(
               encoding="utf-8")
BUILD = (ROOT / "ue-plugin/Parti/Source/PartiEditor"
         "/PartiEditor.Build.cs").read_text(encoding="utf-8")
CHECKLIST = (ROOT / "docs/ue-acceptance-checklist.md").read_text(
    encoding="utf-8")


def function_body(source, signature):
    start = source.index(signature)
    ends = []
    for marker in ("\nvoid FPartiBackendClient::",
                   "\nFReply SPartiArchitectPanel::"):
        nxt = source.find(marker, start + 1)
        if nxt != -1:
            ends.append(nxt)
    return source[start:min(ends) if ends else len(source)]


class TestSessionSaveRestorePanel(unittest.TestCase):
    def test_export_names_failures_never_empty_document(self):
        body = function_body(
            CLIENT, "void FPartiBackendClient::RequestSessionExport(")
        gate = body.index("if (SessionId.IsEmpty())")
        send = body.index("/v1/session/export")
        self.assertLess(gate, send)
        self.assertIn("nothing sent", body)
        self.assertIn('TEXT("state")', body)
        self.assertIn("no state document; nothing saved", body)
        # Backend detail (unknown session 404) rides verbatim.
        self.assertIn('TryGetStringField(TEXT("detail")', body)
        self.assertIn("FOnPartiSessionStateReceived", CLIENT_H)

    def test_restore_gate_and_conflict_surface(self):
        body = function_body(
            CLIENT, "void FPartiBackendClient::RequestSessionRestore(")
        gate = body.index("not a JSON object; nothing sent")
        send = body.index("/v1/session/restore")
        self.assertLess(gate, send)
        self.assertIn(
            'SetBoolField(TEXT("replace_existing"), bReplaceExisting)',
            body)
        # 409 is surfaced as a conflict, never auto-retried:
        # exactly one restore request is constructed.
        self.assertIn("GetResponseCode() == 409", body)
        self.assertEqual(body.count("/v1/session/restore"), 1)
        self.assertIn("live session untouched", body)
        self.assertIn("restore_note", body)

    def test_panel_save_dialog_cancel_writes_nothing(self):
        body = function_body(
            PANEL,
            "FReply SPartiArchitectPanel::OnSaveSessionClicked()")
        self.assertIn("RequestSessionExport", body)
        self.assertIn("SaveFileDialog", body)
        self.assertIn("已取消保存会话，未写入任何文件。", body)
        self.assertIn("SaveStringToFile", body)
        self.assertIn("no credentials in the document", body)
        self.assertIn('"DesktopPlatform"', BUILD)

    def test_panel_restore_two_step_replace_confirmation(self):
        body = function_body(
            PANEL,
            "FReply SPartiArchitectPanel::OnRestoreSessionClicked()")
        # First attempt never overwrites; replace only when armed.
        self.assertIn("/*bReplaceExisting=*/false", body)
        self.assertIn("/*bReplaceExisting=*/true", body)
        self.assertLess(body.index("bRestoreReplaceArmed"),
                        body.index("/*bReplaceExisting=*/true"))
        self.assertIn("PendingRestoreStateJson = StateJson", body)
        self.assertIn("再次点击「恢复会话」将显式替换当前活会话。",
                      body)
        self.assertIn("SessionVersion = RestoredVersion", body)
        self.assertIn("PendingRestoreStateJson", PANEL_H)
        # Buttons present on the Delivery tab, armed label swaps.
        self.assertIn("保存会话", PANEL)
        self.assertIn("替换活会话", PANEL)

    def test_checklist_item10_pins_panel_strings(self):
        self.assertIn("## 10. 会话保存/恢复", CHECKLIST)
        for needle in ("保存会话", "替换活会话",
                       "已取消保存会话，未写入任何文件。",
                       "再次点击「恢复会话」将显式替换当前活会话。",
                       "10-session-save-restore.md",
                       "parti-architect-session-state/v1"):
            self.assertIn(needle, CHECKLIST, needle)
        # Honesty: lock-toggle mirror is not re-synced.
        self.assertIn("锁定开关不从恢复文档重同步", CHECKLIST)


if __name__ == "__main__":
    unittest.main()

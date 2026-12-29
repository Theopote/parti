"""Increment 165: UE critique/apply client + confirm gate.

Increment 160 gave /v1/critique/apply the external-asset
mapping, but the UE side had no critique/apply client at
all, and RequestCritique silently dropped the report's
proposals and degradation_notes -- the confirm gate was
unreachable from the editor and proposals vanished at the
presentation boundary. Now the client presents proposals
(not applied), hands them verbatim to the panel, and
RequestCritiqueApply mirrors the confirmation gate
client-side: unconfirmed, unknown-action or malformed-args
calls fail by name and send nothing. The panel stores
proposals and applies exactly one per explicit confirm
click, advancing only on success. C++ is source-pinned per
function (159 lesson); it is not compiled here -- that
waits for Navi's UE 5.8.4 machine.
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


def function_body(source, signature):
    start = source.index(signature)
    nxt = source.find("\nvoid FPartiBackendClient::", start + 1)
    nxt_panel = source.find("\nFReply SPartiArchitectPanel::",
                            start + 1)
    ends = [e for e in (nxt, nxt_panel) if e != -1]
    return source[start:min(ends) if ends else len(source)]


class TestCritiqueApplyClient(unittest.TestCase):
    def test_critique_presents_proposals_not_dropped(self):
        body = function_body(
            CLIENT, "void FPartiBackendClient::RequestCritique(")
        self.assertIn('TEXT("proposals")', body)
        self.assertIn("requires_confirmation", body)
        self.assertIn("not applied", body)
        self.assertIn('TEXT("degradation_notes")', body)
        # Absent proposals field is named, not silent.
        self.assertIn("field absent in critique response", body)
        self.assertIn("none offered", body)

    def test_apply_gate_before_any_send(self):
        body = function_body(
            CLIENT,
            "void FPartiBackendClient::RequestCritiqueApply(")
        gate = body.index("if (!bConfirmedByArchitect)")
        send = body.index("/v1/critique/apply")
        self.assertLess(gate, send)
        self.assertIn("nothing sent", body)
        # confirmed=true is set only inside the gated body.
        self.assertIn('SetBoolField(TEXT("confirmed"), true)',
                      body)
        self.assertEqual(CLIENT.count(
            'SetBoolField(TEXT("confirmed"), true)'), 1)

    def test_apply_validates_action_args_and_mapping(self):
        body = function_body(
            CLIENT,
            "void FPartiBackendClient::RequestCritiqueApply(")
        for action in ("change_typology", "switch_style",
                       "adjust_seed"):
            self.assertIn(action, body)
        self.assertIn("args JSON malformed", body)
        self.assertIn("ParseMappingTextForRequest", body)
        self.assertIn('TEXT("external_asset_mapping")', body)

    def test_panel_stores_proposals_never_auto_applies(self):
        critique = function_body(
            PANEL,
            "FReply SPartiArchitectPanel::"
            "OnCaptureAndCritiqueClicked()")
        self.assertIn("PendingCritiqueProposalsJson", critique)
        self.assertNotIn("RequestCritiqueApply", critique)
        self.assertIn("OnApplyCritiqueProposalClicked", PANEL)
        self.assertIn("PendingCritiqueProposalsJson", PANEL_H)

    def test_panel_advances_only_on_success(self):
        body = function_body(
            PANEL,
            "FReply SPartiArchitectPanel::"
            "OnApplyCritiqueProposalClicked()")
        self.assertIn("bConfirmedByArchitect=*/true", body)
        self.assertIn("ValidateExternalAssetMappingText", body)
        self.assertIn("ExternalAssetMappingText", body)
        fail = body.index("NOT applied")
        advance = body.index(
            "NextCritiqueProposalIndex = AppliedIndex + 1")
        self.assertLess(fail, advance)
        # Applied state feeds the next proposal's base.
        self.assertIn("CritiqueBaseTypology = Value", body)
        self.assertIn("CritiqueBaseStyle = Value", body)
        self.assertIn("CurrentSeed +=", body)


if __name__ == "__main__":
    unittest.main()

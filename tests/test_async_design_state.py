"""Increment 190 (architecture queue P1-3): structured async state.

The panel used to guess async design completion from the actor's
``LastStatusMessage`` prefix (``Compiled``/``Error:``) in Tick, so
rewording a status line could strand the panel on "designing..."
or mirror a stale message, and the single/masterplan and
FormRecipe dispatches never mirrored completion at all. Now the
actor carries ``EPartiAsyncDesignState`` plus a generation
counter: each async request begins a generation, only that
generation's response may set the terminal verdict, synchronous
scene changes supersede by bumping the generation, and the panel
waits on enum + generation, naming supersession or a vanished
actor instead of hanging.

Source-placement pins only -- the C++ is not compiled here; panel
behaviour remains a real-machine verdict on Navi's UE 5.8.4.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE = ROOT / "ue-plugin/Parti/Source/PartiCore"
EDITOR = ROOT / "ue-plugin/Parti/Source/PartiEditor"

ACTOR_H = (CORE / "Public/Actors/PartiBuildingActor.h").read_text(
    encoding="utf-8")
ACTOR_CPP = (CORE / "Private/Actors/PartiBuildingActor.cpp").read_text(
    encoding="utf-8")
PANEL_H = (EDITOR / "Private/UI/SPartiArchitectPanel.h").read_text(
    encoding="utf-8")
PANEL_CPP = (EDITOR / "Private/UI/SPartiArchitectPanel.cpp").read_text(
    encoding="utf-8")


def function_body(source: str, signature: str) -> str:
    """Body of the first function whose definition starts with
    ``signature`` (brace-matched, so pins stay per-function)."""
    start = source.index(signature)
    brace = source.index("{", start)
    depth = 0
    for i in range(brace, len(source)):
        if source[i] == "{":
            depth += 1
        elif source[i] == "}":
            depth -= 1
            if depth == 0:
                return source[brace:i + 1]
    raise AssertionError(f"unbalanced braces after {signature!r}")


class AsyncDesignStateTests(unittest.TestCase):
    def test_enum_and_properties_declared(self):
        self.assertIn("enum class EPartiAsyncDesignState : uint8", ACTOR_H)
        for member in ("Idle", "InFlight", "Succeeded", "Failed"):
            self.assertRegex(ACTOR_H, rf"\b{member}\b")
        self.assertIn("EPartiAsyncDesignState LastAsyncDesignState", ACTOR_H)
        self.assertIn("int64 AsyncDesignGeneration = 0;", ACTOR_H)
        for helper in ("int64 BeginAsyncDesign();",
                       "void FinishAsyncDesign(int64 Generation, "
                       "bool bSucceeded);",
                       "void SupersedeAsyncDesign("):
            self.assertIn(helper, ACTOR_H)

    def test_finish_is_generation_guarded(self):
        begin = function_body(
            ACTOR_CPP, "int64 APartiBuildingActor::BeginAsyncDesign()")
        self.assertIn("++AsyncDesignGeneration;", begin)
        self.assertIn("EPartiAsyncDesignState::InFlight", begin)
        finish = function_body(
            ACTOR_CPP, "void APartiBuildingActor::FinishAsyncDesign(")
        self.assertIn("if (Generation != AsyncDesignGeneration)", finish)
        self.assertIn("EPartiAsyncDesignState::Succeeded", finish)
        self.assertIn("EPartiAsyncDesignState::Failed", finish)
        supersede = function_body(
            ACTOR_CPP, "void APartiBuildingActor::SupersedeAsyncDesign(")
        self.assertIn("++AsyncDesignGeneration;", supersede)

    def test_each_async_path_begins_and_finishes_its_generation(self):
        for signature in (
                "void APartiBuildingActor::GenerateFromBackend()",
                "void APartiBuildingActor::GenerateFormRecipeFromBackend()",
                "void APartiBuildingActor::DesignFromPrompt("):
            body = function_body(ACTOR_CPP, signature)
            self.assertIn(
                "const int64 Generation = BeginAsyncDesign();", body,
                signature)
            self.assertIn("Generation]", body, signature)  # captured
            # A stale response is discarded by name before it can
            # swap the scene or overwrite the current status.
            self.assertIn(
                "if (Generation != Self->AsyncDesignGeneration)", body,
                signature)
            self.assertIn("async response discarded", body, signature)
            self.assertLess(
                body.index("async response discarded"),
                body.index("ApplyHybridSceneInternal(Scene, true)"),
                signature)
            self.assertIn("FinishAsyncDesign(Generation, false)", body,
                          signature)
            self.assertIn("FinishAsyncDesign(Generation, true)", body,
                          signature)
            # Async handlers apply internally so they finish their
            # own generation instead of superseding themselves via
            # the public ApplyHybridScene.
            self.assertIn("ApplyHybridSceneInternal(Scene, true)", body,
                          signature)
            self.assertNotIn("Self->ApplyHybridScene(Scene)", body,
                             signature)
            # The public apply's coalesce reset is preserved.
            self.assertIn("Self->LastLiveCoalesceKey.Reset();", body,
                          signature)

    def test_synchronous_scene_changes_supersede(self):
        for signature, settled in (
                ("FPartiCompileReceipt "
                 "APartiBuildingActor::ApplyHybridScene(",
                 "EPartiAsyncDesignState::Succeeded"),
                ("FPartiCompileReceipt "
                 "APartiBuildingActor::ApplyLiveSculptScene(",
                 "EPartiAsyncDesignState::Succeeded"),
                ("bool APartiBuildingActor::UndoLastGeneration()",
                 "EPartiAsyncDesignState::Idle"),
                ("void APartiBuildingActor::ClearGenerated()",
                 "EPartiAsyncDesignState::Idle")):
            body = function_body(ACTOR_CPP, signature)
            self.assertIn(f"SupersedeAsyncDesign({settled})", body,
                          signature)

    def test_panel_waits_on_enum_and_generation_not_prefix(self):
        tick = function_body(
            PANEL_CPP, "void SPartiArchitectPanel::Tick(")
        self.assertNotIn('StartsWith(TEXT("Compiled"))', tick)
        self.assertNotIn('StartsWith(TEXT("Error:"))', tick)
        self.assertIn("EPartiAsyncDesignState::Succeeded", tick)
        self.assertIn("EPartiAsyncDesignState::Failed", tick)
        self.assertIn(
            "Actor->AsyncDesignGeneration != AwaitingAsyncGeneration",
            tick)
        # Supersession and a vanished actor are named, not silent.
        self.assertIn("superseded by a later operation", tick)
        self.assertIn("target actor no longer exists", tick)
        self.assertIn("StatusText = Actor->LastStatusMessage;", tick)
        # Old design-only wait names are gone everywhere.
        self.assertNotIn("bAwaitingDesignStatus", PANEL_CPP + PANEL_H)
        self.assertNotIn("DesignStatusActor", PANEL_CPP + PANEL_H)

    def test_all_three_dispatches_arm_the_wait_after_dispatch(self):
        for signature, dispatch in (
                ("FReply SPartiArchitectPanel::OnGenerateClicked(",
                 "Actor->GenerateFromBackend();"),
                ("FReply SPartiArchitectPanel::"
                 "OnCompileFormRecipeClicked(",
                 "Actor->GenerateFormRecipeFromBackend();"),
                ("FReply SPartiArchitectPanel::"
                 "OnDesignFromPromptClicked(",
                 "Actor->DesignFromPrompt(")):
            body = function_body(PANEL_CPP, signature)
            self.assertIn(dispatch, body, signature)
            self.assertIn("AwaitAsyncStatus(Actor);", body, signature)
            # Armed after dispatch, when BeginAsyncDesign has
            # already bumped the generation synchronously.
            self.assertLess(body.index(dispatch),
                            body.index("AwaitAsyncStatus(Actor);"),
                            signature)
        await_body = function_body(
            PANEL_CPP, "void SPartiArchitectPanel::AwaitAsyncStatus(")
        self.assertIn(
            "AwaitingAsyncGeneration = Actor ? "
            "Actor->AsyncDesignGeneration : 0;", await_body)
        self.assertIn("void AwaitAsyncStatus(APartiBuildingActor* Actor);",
                      PANEL_H)


if __name__ == "__main__":
    unittest.main()

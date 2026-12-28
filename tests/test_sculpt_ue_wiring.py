"""Increment 121: WP-6 UE wiring first step.

The Python sculpt contract (increment 63) had no UE consumer and,
worse, the form-compile response never returned the recipe, so the
viewport could not drag the mass it was looking at. Now compile and
sculpt responses carry the exact recipe plus a sculpt_handles
manifest (per node: bounds, locked flag, every handle with axis /
unit / current value / collapse floor), and the UE client/actor
round-trip one drag through POST /v1/form/sculpt. C++ is pinned by
source assertions only -- it is not compiled here, and the EdMode
viewport handles themselves remain the next WP-6 step.
"""
import unittest
from pathlib import Path

from parti.form_grammar import twin_tower_skybridge_recipe
from parti.sculpt import SCULPT_HANDLES, sculpt_handle_manifest
from parti.server import (handle_form_compile_request,
                          handle_form_sculpt_request)

ROOT = Path(__file__).resolve().parents[1]
CLIENT_H = (ROOT / "ue-plugin/Parti/Source/PartiCore/Public/Network"
            / "PartiBackendClient.h").read_text(encoding="utf-8")
CLIENT_CPP = (ROOT / "ue-plugin/Parti/Source/PartiCore/Private/Network"
              / "PartiBackendClient.cpp").read_text(encoding="utf-8")
ACTOR_H = (ROOT / "ue-plugin/Parti/Source/PartiCore/Public/Actors"
           / "PartiBuildingActor.h").read_text(encoding="utf-8")
ACTOR_CPP = (ROOT / "ue-plugin/Parti/Source/PartiCore/Private/Actors"
             / "PartiBuildingActor.cpp").read_text(encoding="utf-8")


class TestHandleManifest(unittest.TestCase):
    def test_every_node_every_handle_with_current_values(self):
        recipe = twin_tower_skybridge_recipe()
        manifest = sculpt_handle_manifest(recipe, ["west_tower"])
        self.assertEqual(manifest["schema"], "parti-sculpt-handles-v1")
        self.assertEqual(manifest["locked_node_ids"], ["west_tower"])
        self.assertEqual([n["node_id"] for n in manifest["nodes"]],
                         [n.id for n in recipe.nodes])
        west = next(n for n in manifest["nodes"]
                    if n["node_id"] == "west_tower")
        self.assertTrue(west["locked"])
        self.assertEqual([h["handle"] for h in west["handles"]],
                         list(SCULPT_HANDLES))
        top = west["handles"][0]
        self.assertEqual((top["axis"], top["unit"]), ("z", "m"))
        self.assertEqual(top["current_value"], west["bounds_m"]["h_m"])
        # Collapse floor is information, not a clamp.
        self.assertAlmostEqual(top["min_delta"],
                               0.3 - west["bounds_m"]["h_m"])
        rotate = west["handles"][-1]
        self.assertEqual(rotate["unit"], "deg")
        self.assertNotIn("min_delta", rotate)

    def test_unknown_locked_id_rejected_by_name(self):
        with self.assertRaises(ValueError) as ctx:
            sculpt_handle_manifest(twin_tower_skybridge_recipe(),
                                   ["no_such_node"])
        self.assertIn("no_such_node", str(ctx.exception))


class TestCompileResponseCarriesRecipe(unittest.TestCase):
    def test_recipe_round_trips_into_sculpt(self):
        compiled = handle_form_compile_request(
            {"preset": "neo_chinese_courtyard_hall"})
        self.assertIn("recipe", compiled)
        manifest = compiled["sculpt_handles"]
        self.assertEqual(manifest["recipe_name"],
                         compiled["recipe"]["name"])
        node = manifest["nodes"][0]
        before_h = node["bounds_m"]["h_m"]
        sculpted = handle_form_sculpt_request({
            "recipe": compiled["recipe"],
            "ops": [{"node_id": node["node_id"], "handle": "top",
                     "delta": 1.0}],
        })
        self.assertEqual(sculpted["status"], "applied")
        after = sculpted["sculpt_handles"]["nodes"][0]
        self.assertAlmostEqual(after["bounds_m"]["h_m"], before_h + 1.0)
        # The returned recipe is the new state, ready for the next drag.
        self.assertEqual(sculpted["recipe"]["nodes"][0]["h_m"],
                         before_h + 1.0)

    def test_rejected_drag_manifest_shows_untouched_recipe(self):
        compiled = handle_form_compile_request(
            {"preset": "neo_chinese_courtyard_hall"})
        node = compiled["sculpt_handles"]["nodes"][0]
        sculpted = handle_form_sculpt_request({
            "recipe": compiled["recipe"],
            "ops": [{"node_id": node["node_id"], "handle": "top",
                     "delta": -100.0}],
        })
        self.assertEqual(sculpted["status"], "rejected")
        self.assertIsNone(sculpted["scene"])
        after = sculpted["sculpt_handles"]["nodes"][0]
        self.assertEqual(after["bounds_m"]["h_m"],
                         node["bounds_m"]["h_m"])


class TestUeClientWiring(unittest.TestCase):
    def test_client_declares_sculpt_round_trip(self):
        self.assertIn("RequestFormSculpt", CLIENT_H)
        self.assertIn("FOnPartiSculptReceived", CLIENT_H)
        self.assertIn("/v1/form/sculpt", CLIENT_CPP)
        # Rejected/noop must not parse or apply a scene.
        self.assertIn('Status != TEXT("applied")', CLIENT_CPP)
        # Form compile now surfaces the recipe echo.
        self.assertIn("FOnPartiFormCompileReceived", CLIENT_H)
        self.assertIn('ExtractObjectFieldJson(Root, TEXT("recipe"))',
                      CLIENT_CPP)

    def test_actor_stores_recipe_and_names_unavailable(self):
        self.assertIn("LastFormRecipeJson", ACTOR_H)
        self.assertIn("SculptFormNode", ACTOR_H)
        self.assertIn("no FormRecipe compiled yet", ACTOR_CPP)
        self.assertIn("scene unchanged", ACTOR_CPP)
        self.assertIn("backend returned no recipe", ACTOR_CPP)


if __name__ == "__main__":
    unittest.main()

"""Increment 120: kit bindings travel with the scene; UE receipt.

WP-9 remainder: the Python TectonicKit contract (increment 78)
was never consumed by UE, which guessed colour/roughness from
semantic-name substrings. Now bindings ride the hybrid scene
payload and the UE compiler requests declared parameters,
naming per-slot source and every parameter still pending the
master-material .uasset. Requested is not applied: a MID
parameter the parent material does not expose no-ops silently
in UE, and only a real UE machine can settle that.
"""
import json
import unittest
from pathlib import Path

from parti.form_grammar import neo_chinese_courtyard_hall_recipe
from parti.hybrid_compiler import compile_form_recipe_hybrid
from dataclasses import replace

from parti.style import PRESETS
from parti.tectonic_kit import (
    kit_for_style_id, srgb_hex_to_linear, tectonic_kits_for_dnas,
    tectonic_kits_for_style_ids, ue_mid_application_receipt,
)

ROOT = Path(__file__).resolve().parents[1]


class TestSrgbConversion(unittest.TestCase):
    def test_endpoints_and_midpoint(self):
        self.assertEqual(srgb_hex_to_linear("#FFFFFF"),
                         (1.0, 1.0, 1.0))
        self.assertEqual(srgb_hex_to_linear("#000000"),
                         (0.0, 0.0, 0.0))
        # 0x80/255 sRGB -> ~0.2158 linear (standard sRGB EOTF).
        r, g, b = srgb_hex_to_linear("#808080")
        for v in (r, g, b):
            self.assertAlmostEqual(v, 0.215861, places=5)

    def test_malformed_colour_rejected_by_name(self):
        for bad in ("white", "#FFF", "#GGGGGG", ""):
            with self.assertRaises(ValueError):
                srgb_hex_to_linear(bad)


class TestUeMidReceipt(unittest.TestCase):
    def test_requested_vs_pending_split_named(self):
        receipt = ue_mid_application_receipt(
            kit_for_style_id("neo_chinese"))
        self.assertIn("unverified", receipt["status"])
        self.assertIn(".uasset", receipt["not_claimed"])
        self.assertEqual([s["slot"] for s in receipt["slots"]],
                         [0, 1, 2, 3, 4])
        for slot in receipt["slots"]:
            self.assertEqual(
                sorted(slot["requested"]),
                ["Color", "Metallic", "Roughness"])
            self.assertEqual(len(slot["requested"]["Color"]), 3)
            for pending in ("triplanar_tile_m", "normal_strength",
                            "weathering_susceptibility"):
                self.assertIn(
                    pending,
                    slot["pending_master_material_params"])
        glass = receipt["slots"][2]
        self.assertTrue(glass["transparent"])
        # No opacity value exists in the kit contract; it is
        # named pending, never invented.
        self.assertIn("opacity",
                      glass["pending_master_material_params"])
        self.assertIn("ior",
                      glass["pending_master_material_params"])
        wall = receipt["slots"][1]
        self.assertNotIn("opacity",
                         wall["pending_master_material_params"])

    def test_requested_values_match_kit_bindings(self):
        kit = kit_for_style_id("mediterranean_villa")
        receipt = ue_mid_application_receipt(kit)
        for binding, slot in zip(kit.bindings, receipt["slots"]):
            self.assertEqual(slot["semantic"], binding.semantic)
            self.assertEqual(slot["source"], binding.source)
            self.assertEqual(slot["requested"]["Roughness"],
                             binding.params.roughness)
            self.assertEqual(slot["requested"]["Metallic"],
                             binding.params.metallic)
            self.assertEqual(
                slot["requested"]["Color"],
                list(srgb_hex_to_linear(
                    binding.params.base_color_srgb)))


class TestKitsForStyleIds(unittest.TestCase):
    def test_unknown_style_named_no_silent_plain(self):
        kits, degs = tectonic_kits_for_style_ids(
            ["plain", "no_such_style", "plain"])
        self.assertEqual(list(kits), ["plain"])
        self.assertEqual(len(degs), 1)
        self.assertIn("no_such_style", degs[0].detail)
        self.assertIn("heuristic fallback", degs[0].detail)
        entry = kits["plain"]
        self.assertEqual(len(entry["bindings"]), 5)
        self.assertEqual(
            len(entry["ue_mid_application"]["slots"]), 5)
        json.dumps(entry)  # payload must serialise


class TestKitsForDnas(unittest.TestCase):
    def test_overridden_dna_not_preset_reaches_payload(self):
        dna = replace(PRESETS["plain"],
                      material_roughness=(("wall", 0.33),))
        kits, degs = tectonic_kits_for_dnas([dna])
        wall = kits["plain"]["ue_mid_application"]["slots"][1]
        self.assertEqual(wall["requested"]["Roughness"], 0.33)
        self.assertEqual(wall["source"],
                         "style_roughness_override")

    def test_conflicting_dnas_same_id_named_first_wins(self):
        a = PRESETS["plain"]
        b = replace(a, material_roughness=(("wall", 0.33),))
        kits, degs = tectonic_kits_for_dnas([a, b])
        self.assertEqual(len(kits), 1)
        self.assertTrue(any("two different StyleDNA" in d.detail
                            for d in degs))


class TestScenePayloadCarriesKits(unittest.TestCase):
    def test_form_scene_includes_kit_for_its_style(self):
        scene = compile_form_recipe_hybrid(
            neo_chinese_courtyard_hall_recipe())
        payload = json.loads(json.dumps(scene.to_dict()))
        self.assertEqual(set(payload["tectonic_kits"]),
                         set(payload["material_palettes"]))
        for style_id, entry in payload["tectonic_kits"].items():
            self.assertEqual(entry["style_id"], style_id)
            slots = entry["ue_mid_application"]["slots"]
            self.assertEqual([s["slot"] for s in slots],
                             [0, 1, 2, 3, 4])


class TestUeSideConsumesBindings(unittest.TestCase):
    """C++ is not compiled here; pin the contract textually."""

    def _read(self, rel):
        return (ROOT / rel).read_text(encoding="utf-8")

    def test_parser_reads_tectonic_kits(self):
        src = self._read(
            "ue-plugin/Parti/Source/PartiCore/Private/Data/"
            "PartiHybridParser.cpp")
        self.assertIn('TEXT("tectonic_kits")', src)
        self.assertIn('TEXT("ue_mid_application")', src)
        self.assertIn('TEXT("pending_master_material_params")',
                      src)

    def test_compiler_names_source_and_fallback(self):
        src = self._read(
            "ue-plugin/Parti/Source/PartiCore/Private/Compiler/"
            "PartiHybridCompiler.cpp")
        self.assertIn("kit Color/Roughness/Metallic requested",
                      src)
        self.assertIn("semantic-name heuristic fallback used",
                      src)
        self.assertIn("DataAsset override material used", src)
        self.assertIn("other styles' kits not applied", src)
        # Kit glass requests no invented opacity.
        self.assertIn("Spec.bHasOpacity = false", src)


if __name__ == "__main__":
    unittest.main()

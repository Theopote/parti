"""WP-9 v0 TectonicKit contract (increment 78)."""
import json
import unittest
from dataclasses import replace

from parti.compile import MATERIAL_SLOTS
from parti.ir import MaterialPalette
from parti.style import PRESETS
from parti.tectonic_kit import (
    DEMO_KIT_STYLE_IDS, SEMANTIC_MATERIALS, build_tectonic_kit,
    demo_kits, kit_for_style_id, validate_kit, validate_params,
)


class TestTectonicKit(unittest.TestCase):
    def test_every_preset_semantic_has_registry_params(self):
        # No preset may silently fall back: every palette
        # semantic name across all 13 presets resolves.
        for dna in PRESETS.values():
            for f in ("wall", "roof", "floor", "accent"):
                self.assertIn(getattr(dna.materials, f),
                              SEMANTIC_MATERIALS)
            kit = build_tectonic_kit(dna)
            self.assertEqual([b.slot for b in kit.bindings],
                             sorted(MATERIAL_SLOTS))
            self.assertEqual(validate_kit(kit), [])

    def test_demo_kits_are_roadmap_three_and_serialisable(self):
        kits = demo_kits()
        self.assertEqual([k.style_id for k in kits],
                         list(DEMO_KIT_STYLE_IDS))
        for kit in kits:
            d = json.loads(json.dumps(kit.to_dict()))
            glass = d["bindings"][2]
            self.assertEqual(glass["slot_name"], "glass")
            self.assertIs(glass["transparent"], True)
            self.assertEqual(glass["ior"], 1.52)
            self.assertEqual(glass["source"], "kit_glass")
            # Hints only: no invented Megascans/Fab paths.
            self.assertTrue(all(
                b["external_asset_path"] is None
                for b in d["bindings"]))
            self.assertTrue(all(b["external_asset_hint"]
                                for b in d["bindings"]))

    def test_roughness_override_wins_and_says_so(self):
        kit = kit_for_style_id("neo_chinese")
        wall = next(b for b in kit.bindings if b.slot == 1)
        self.assertEqual(wall.semantic, "white_lime_plaster")
        self.assertEqual(wall.params.roughness, 0.85)
        self.assertEqual(wall.source,
                         "style_roughness_override")
        floor = next(b for b in kit.bindings if b.slot == 0)
        self.assertEqual(floor.source, "preset_palette")

    def test_unknown_semantic_and_glass_wall_named(self):
        dna = replace(PRESETS["plain"],
                      materials=MaterialPalette(
                          wall="unobtainium_render",
                          roof="standing_seam_grey", floor="oak",
                          accent="blackened_steel"))
        kit = build_tectonic_kit(dna)
        wall = next(b for b in kit.bindings if b.slot == 1)
        self.assertEqual(wall.source,
                         "unknown_semantic_fallback")
        self.assertTrue(any("unobtainium_render" in d.detail
                            for d in kit.degradations))
        # high_tech's glass wall stays transparent, named.
        ht = kit_for_style_id("high_tech")
        ht_wall = next(b for b in ht.bindings if b.slot == 1)
        self.assertIs(ht_wall.params.transparent, True)
        self.assertTrue(any("glass_curtain" in d.detail
                            for d in ht.degradations))
        # Unknown style: error, never silent plain fallback.
        with self.assertRaisesRegex(ValueError,
                                    "unknown style_id"):
            kit_for_style_id("atlantis")

    def test_invalid_params_rejected_not_clamped(self):
        good = SEMANTIC_MATERIALS["limestone"]
        self.assertEqual(validate_params("limestone", good), [])
        self.assertTrue(validate_params(
            "x", replace(good, roughness=1.4)))
        self.assertTrue(validate_params(
            "x", replace(good, triplanar_tile_m=0)))
        self.assertTrue(validate_params(
            "x", replace(good, base_color_srgb="red")))
        self.assertTrue(validate_params(
            "x", replace(good, ior=1.52)))
        glass = SEMANTIC_MATERIALS["glass"]
        self.assertTrue(validate_params(
            "glass", replace(glass, ior=None)))


if __name__ == "__main__":
    unittest.main()

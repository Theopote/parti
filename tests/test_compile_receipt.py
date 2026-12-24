"""Compile receipt contract (increment 11, nineteenth concept)."""
import unittest
from pathlib import Path

from parti.compile import (MATERIAL_SLOTS, CompileReceipt,
                           GenerationGuard, resolve_data_source,
                           validate_compile_receipt)
from parti.style import PRESETS

ROOT = Path(__file__).resolve().parent.parent
HEADER = (ROOT / "ue-skeleton" / "Source" / "PartiCore" / "Public"
          / "Actors" / "PartiBuildingActor.h")


class TestMaterialSlots(unittest.TestCase):
    def test_slot_table_complete(self):
        self.assertEqual(MATERIAL_SLOTS, {
            0: "slab", 1: "primary_wall", 2: "glass",
            3: "roof_surface", 4: "trim"})

    def test_unbound_slots_named(self):
        receipt = CompileReceipt(generation=1,
                                 material_slots_bound=(1, 2),
                                 data_source="file")
        kinds = [d.element_id for d in
                 validate_compile_receipt(receipt)]
        self.assertEqual(kinds, ["material_slot:slab",
                                 "material_slot:roof_surface",
                                 "material_slot:trim"])

    def test_demo_source_named_even_when_bound(self):
        receipt = CompileReceipt(
            generation=1, material_slots_bound=tuple(MATERIAL_SLOTS),
            data_source="demo")
        degs = validate_compile_receipt(receipt)
        self.assertEqual(len(degs), 1)
        self.assertIn("demo", degs[0].detail)


class TestDataSource(unittest.TestCase):
    def test_missing_file_is_error_not_silent_demo(self):
        source, degs = resolve_data_source("gallery.json", False)
        self.assertEqual(source, "")
        self.assertEqual(len(degs), 1)

    def test_missing_file_demo_only_when_allowed_and_named(self):
        source, degs = resolve_data_source("gallery.json", False,
                                           allow_demo=True)
        self.assertEqual(source, "demo")
        self.assertEqual(len(degs), 2)

    def test_file_and_inline_quiet(self):
        self.assertEqual(resolve_data_source("g.json", True),
                         ("file", []))
        self.assertEqual(resolve_data_source(inline_json="{}"),
                         ("inline", []))


class TestGenerationGuard(unittest.TestCase):
    def test_stale_discarded_and_counted(self):
        guard = GenerationGuard()
        first, second = guard.next(), guard.next()
        self.assertFalse(guard.accept(first))
        self.assertTrue(guard.accept(second))
        degs = guard.receipt_degradations()
        self.assertEqual(len(degs), 1)
        self.assertIn("1 stale", degs[0].detail)


class TestPresetSingleSource(unittest.TestCase):
    def test_python_presets_are_the_source(self):
        # External Actor hardcodes ando/tang presets whose numbers
        # already drift (ando south WWR 0.35 there vs no per-edge
        # WWR and ratio 0.18 here). UE presets are exported from
        # these, never re-typed in C++.
        self.assertIn("ando_concrete", PRESETS)
        self.assertIn("neo_chinese", PRESETS)
        tang = PRESETS["neo_chinese"]
        self.assertEqual(tang.eave_depth_m, 1.8)
        self.assertEqual(tang.roof_curve_concavity, 0.18)
        self.assertEqual(dict(tang.wwr_by_orientation)["south"], 0.48)


class TestActorHeaderDraft(unittest.TestCase):
    def test_header_unverified_and_receipted(self):
        text = HEADER.read_text()
        self.assertIn("UNVERIFIED", text)
        self.assertNotIn("Tectonic", text)
        for field in ("FPartiCompileReceipt", "Degradations",
                      "Generation", "bAllowDemoFallback"):
            self.assertIn(field, text)


if __name__ == "__main__":
    unittest.main()

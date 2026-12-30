"""WP-9 external-asset consumption (increment 156).

Increment 154 validated a declared mapping; nothing consumed
it, so binding paths stayed None and UE had nothing to load.
Now valid declared paths travel in the payload, and every
unapplied slot keeps kit starting parameters named as fallback.
"""
import unittest
from pathlib import Path

from parti.tectonic_kit import (
    external_asset_application_receipt,
    external_asset_mapping_plan, kit_for_style_id,
    tectonic_kits_for_style_ids,
)

ROOT = Path(__file__).resolve().parent.parent


def full_mapping(style_id="neo_chinese"):
    plan = external_asset_mapping_plan((style_id,))
    return {s: f"/Game/PartiExternal/M_{s}"
            for s in plan["required_semantics"]}


class TestExternalAssetApplication(unittest.TestCase):
    def test_full_mapping_travels_in_payload(self):
        kits, degs = tectonic_kits_for_style_ids(
            ["neo_chinese"], full_mapping())
        entry = kits["neo_chinese"]
        receipt = entry["external_asset_application"]
        self.assertEqual(
            receipt["status"],
            "all_slots_external_declared_unverified")
        self.assertEqual(degs, [])
        for binding in entry["bindings"]:
            self.assertEqual(
                binding["external_asset_path"],
                f"/Game/PartiExternal/M_{binding['semantic']}")
        for slot in entry["ue_mid_application"]["slots"]:
            self.assertEqual(
                slot["material_source"],
                "external_asset_declared_unverified")
            self.assertTrue(slot["external_asset_path"])
        self.assertIn("unverified", receipt["not_claimed"])

    def test_no_mapping_payload_unchanged(self):
        kits, degs = tectonic_kits_for_style_ids(["neo_chinese"])
        entry = kits["neo_chinese"]
        self.assertNotIn("external_asset_application", entry)
        self.assertTrue(all(
            b["external_asset_path"] is None
            for b in entry["bindings"]))
        self.assertTrue(all(
            "external_asset_path" not in s
            for s in entry["ue_mid_application"]["slots"]))

    def test_partial_mapping_names_fallback_per_slot(self):
        kits, degs = tectonic_kits_for_style_ids(
            ["neo_chinese"],
            {"glass": "/Game/PartiExternal/M_glass"})
        entry = kits["neo_chinese"]
        receipt = entry["external_asset_application"]
        self.assertEqual(
            receipt["status"],
            "partial_external_declared_named_fallback")
        fallback = [s for s in receipt["slots"]
                    if s["material_source"].endswith(
                        "named_fallback")]
        self.assertEqual(len(fallback), 4)
        self.assertEqual(len(degs), 4)
        self.assertTrue(all(
            d.kind == "capability_gap" for d in degs))

    def test_bad_entries_named_and_not_applied(self):
        kit = kit_for_style_id("neo_chinese")
        declared = full_mapping()
        # Glass shares the wall path: variant conflict, neither
        # applied. Unknown and malformed named, not dropped.
        declared["glass"] = declared["white_lime_plaster"]
        declared["bogus_semantic"] = "/Game/X/M_bogus"
        declared["oak"] = "C:/assets/oak"
        receipt, degs = external_asset_application_receipt(
            kit, declared)
        self.assertNotIn("glass", receipt["applied_paths_declared_only"])
        self.assertNotIn("white_lime_plaster",
                         receipt["applied_paths_declared_only"])
        self.assertEqual(len(receipt["variant_conflicts"]), 1)
        self.assertEqual(
            [u["semantic"] for u in receipt["unknown_semantics"]],
            ["bogus_semantic"])
        self.assertEqual(
            [m["semantic"] for m in receipt["malformed_paths"]],
            ["oak"])
        self.assertTrue(degs)
        with self.assertRaisesRegex(ValueError, "must be a dict"):
            external_asset_application_receipt(kit, [("glass", 1)])

    def test_ue_wiring_reads_and_loads_declared_path(self):
        types = (ROOT / "ue-plugin/Parti/Source/PartiCore/Public"
                 "/Data/PartiHybridTypes.h").read_text()
        parser = (ROOT / "ue-plugin/Parti/Source/PartiCore/Private"
                  "/Data/PartiHybridParser.cpp").read_text()
        compiler = (ROOT / "ue-plugin/Parti/Source/PartiCore"
                    "/Private/Compiler/PartiHybridCompiler.cpp"
                    ).read_text()
        self.assertIn("FString ExternalAssetPath", types)
        self.assertIn('TEXT("external_asset_path")', parser)
        self.assertIn("Binding->ExternalAssetPath", compiler)
        self.assertIn("failed to load as a material", compiler)
        self.assertIn("declared external asset material loaded",
                      compiler)
        # Loaded external material must not fall through to the
        # heuristic branch.
        self.assertIn("else if (!Binding)", compiler)


if __name__ == "__main__":
    unittest.main()

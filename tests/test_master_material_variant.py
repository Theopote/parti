"""Increment 144: variant-aware master-material manifest check.

Increment 140's contract says an opaque master material need
not expose IOR/Opacity, but its checker required every contract
parameter, so a correct opaque-only master could never be
ready. The checker now takes a variant (default "both", the
old behaviour), and the opaque+transparent pair the WP-9
authoring step must produce is checked as a pair.
"""
import unittest

from parti.tectonic_kit import (
    MASTER_MATERIAL_PARAM_CONTRACT,
    validate_master_material_manifest,
    validate_master_material_pair,
)


def _declared(required_for):
    return [{"name": e["ue_name"], "type": e["type"]}
            for e in MASTER_MATERIAL_PARAM_CONTRACT
            if required_for is None
            or e["required_for"] == required_for]


class TestVariantManifest(unittest.TestCase):
    def test_opaque_master_without_ior_opacity_ready(self):
        result = validate_master_material_manifest(
            _declared("all"), variant="opaque")
        self.assertEqual(result["status"],
                         "ready_for_kit_values")
        self.assertEqual(result["variant"], "opaque")
        self.assertEqual(result["missing"], [])

    def test_same_manifest_still_incomplete_under_both(self):
        # Default keeps increment-140 behaviour: one material
        # checked against the whole contract.
        result = validate_master_material_manifest(
            _declared("all"))
        self.assertEqual(result["status"], "incomplete_named")
        self.assertEqual(
            {m["ue_name"] for m in result["missing"]},
            {"IOR", "Opacity"})

    def test_transparent_master_requires_everything(self):
        result = validate_master_material_manifest(
            _declared("all"), variant="transparent")
        self.assertEqual(result["status"], "incomplete_named")
        self.assertEqual(
            {m["ue_name"] for m in result["missing"]},
            {"IOR", "Opacity"})
        full = validate_master_material_manifest(
            _declared(None), variant="transparent")
        self.assertEqual(full["status"], "ready_for_kit_values")

    def test_opaque_present_transparent_params_listed_not_blocking(self):
        declared = _declared(None)
        for entry in declared:
            if entry["name"] == "IOR":
                entry["type"] = "vector"  # wrong, but not driven
        result = validate_master_material_manifest(
            declared, variant="opaque")
        self.assertEqual(result["status"],
                         "ready_for_kit_values")
        listed = {e["ue_name"]: e for e in
                  result["present_but_not_required_for_variant"]}
        self.assertEqual(set(listed), {"IOR", "Opacity"})
        self.assertEqual(listed["IOR"]["declared_type"], "vector")
        self.assertEqual(listed["IOR"]["contract_type"], "scalar")
        self.assertEqual(result["type_mismatches"], [])

    def test_unknown_variant_raises_named(self):
        with self.assertRaises(ValueError) as ctx:
            validate_master_material_manifest([], variant="glass")
        self.assertIn("glass", str(ctx.exception))


class TestPairManifest(unittest.TestCase):
    def test_complete_pair_ready(self):
        result = validate_master_material_pair(
            _declared("all"), _declared(None))
        self.assertEqual(result["status"],
                         "pair_ready_for_kit_values")
        self.assertEqual(result["incomplete_variants"], [])
        self.assertIn("does not prove either graph uses them",
                      result["not_claimed"])

    def test_incomplete_side_named_not_averaged(self):
        result = validate_master_material_pair(
            _declared("all"), _declared("all"))
        self.assertEqual(result["status"], "incomplete_named")
        self.assertEqual(result["incomplete_variants"],
                         ["transparent"])
        self.assertEqual(result["opaque"]["status"],
                         "ready_for_kit_values")

    def test_missing_side_named_missing_manifest(self):
        result = validate_master_material_pair(
            None, _declared(None))
        self.assertEqual(result["status"], "incomplete_named")
        self.assertEqual(result["incomplete_variants"],
                         ["opaque"])
        self.assertEqual(result["opaque"]["status"],
                         "missing_manifest")

    def test_both_sides_missing_both_named(self):
        result = validate_master_material_pair(None, None)
        self.assertEqual(result["incomplete_variants"],
                         ["opaque", "transparent"])


if __name__ == "__main__":
    unittest.main()

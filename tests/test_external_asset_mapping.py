"""WP-9 external-asset mapping contract (increment 154).

Paths come from the user's own Megascans/Fab library; Python
invents none. The plan names every demo-kit semantic as unmapped
until declared, and the validator names missing / unknown /
malformed / variant-conflicting entries instead of dropping them.
"""
import unittest

from parti.tectonic_kit import (
    DEMO_KIT_STYLE_IDS, external_asset_mapping_plan,
    validate_external_asset_mapping,
)


def full_mapping():
    plan = external_asset_mapping_plan()
    return {s: f"/Game/PartiExternal/M_{s}"
            for s in plan["required_semantics"]}


class TestExternalAssetMapping(unittest.TestCase):
    def test_plan_rows_unmapped_named_no_invented_paths(self):
        plan = external_asset_mapping_plan()
        self.assertEqual(plan["style_ids"],
                         list(DEMO_KIT_STYLE_IDS))
        self.assertEqual(len(plan["rows"]), 15)
        for row in plan["rows"]:
            self.assertIsNone(row["external_asset_path"])
            self.assertEqual(row["status"], "unmapped_named")
            self.assertTrue(row["external_asset_hint"])
            self.assertEqual(
                row["required_parent_variant"],
                "transparent" if row["transparent"] else "opaque")
        glass = [r for r in plan["rows"]
                 if r["semantic"] == "glass"]
        self.assertEqual(len(glass), 3)
        self.assertTrue(all(
            r["required_parent_variant"] == "transparent"
            for r in glass))
        # Unknown style raises, never silent plain substitution.
        with self.assertRaisesRegex(ValueError,
                                    "unknown style_id"):
            external_asset_mapping_plan(("atlantis",))

    def test_empty_mapping_names_every_required_semantic(self):
        out = validate_external_asset_mapping({})
        self.assertEqual(out["status"], "incomplete_named")
        self.assertEqual(
            out["unmapped_required_semantics"],
            external_asset_mapping_plan()["required_semantics"])
        self.assertEqual(out["mapped"], {})

    def test_full_mapping_ready_but_not_claimed_existing(self):
        out = validate_external_asset_mapping(full_mapping())
        self.assertEqual(out["status"], "mapping_ready_named")
        self.assertEqual(out["unmapped_required_semantics"], [])
        self.assertIn("does not prove the asset exists",
                      out["not_claimed"])

    def test_unknown_and_malformed_named_not_dropped(self):
        declared = full_mapping()
        declared["unobtainium"] = "/Game/M_X"
        declared["oak"] = "C:/assets/oak.uasset"
        declared["glass"] = "/Game/Has Space/M_Glass"
        out = validate_external_asset_mapping(declared)
        self.assertEqual(out["status"], "incomplete_named")
        self.assertEqual(
            [u["semantic"] for u in out["unknown_semantics"]],
            ["unobtainium"])
        self.assertEqual(
            sorted(m["semantic"]
                   for m in out["malformed_paths"]),
            ["glass", "oak"])
        # Malformed counts as unmapped, named in both lists.
        self.assertIn("oak",
                      out["unmapped_required_semantics"])
        self.assertIn("glass",
                      out["unmapped_required_semantics"])
        with self.assertRaisesRegex(ValueError, "must be a dict"):
            validate_external_asset_mapping(["oak"])

    def test_variant_conflict_blocks_same_variant_reuse_listed(self):
        declared = full_mapping()
        declared["glass"] = declared["oak"]  # transparent+opaque
        out = validate_external_asset_mapping(declared)
        self.assertEqual(out["status"], "incomplete_named")
        self.assertEqual(len(out["variant_conflicts"]), 1)
        self.assertEqual(
            out["variant_conflicts"][0]["semantics"],
            ["glass", "oak"])
        declared = full_mapping()
        declared["dark_timber"] = declared["oak"]  # both opaque
        out = validate_external_asset_mapping(declared)
        self.assertEqual(out["status"], "mapping_ready_named")
        self.assertEqual(len(out["shared_path_reuse"]), 1)
        # Extra known semantic: listed, not an error.
        declared["limestone"] = "/Game/PartiExternal/M_lime"
        out = validate_external_asset_mapping(declared)
        self.assertEqual(out["status"], "mapping_ready_named")
        self.assertEqual(
            out["extra_mapped_semantics_not_required"],
            ["limestone"])


if __name__ == "__main__":
    unittest.main()

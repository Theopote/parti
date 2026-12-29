"""WP-9 external-asset mapping plumbing (increment 157).

Increment 156 consumed a declared mapping inside
``tectonic_kits_for_dnas``, but no compile path or server
endpoint accepted one, so a user's mapping could never reach
a payload. Now the three compilers and the three compile
endpoints accept ``external_asset_mapping``; absent leaves
the payload exactly as before, a well-typed mapping travels
with per-slot named fallback, and a malformed mapping is
named and rejected at the request boundary.
"""
import unittest

from parti.server import (handle_compile_request,
                          handle_form_compile_request,
                          handle_masterplan_request)
from parti.tectonic_kit import external_asset_mapping_plan


def full_mapping(style_id="neo_chinese"):
    plan = external_asset_mapping_plan((style_id,))
    return {s: f"/Game/PartiExternal/M_{s}"
            for s in plan["required_semantics"]}


def kits_of(out):
    return out["scene"]["tectonic_kits"]


class TestExternalAssetPlumbing(unittest.TestCase):
    def test_compile_endpoint_mapping_travels(self):
        out = handle_compile_request(
            {"external_asset_mapping": full_mapping()})
        entry = kits_of(out)["neo_chinese"]
        self.assertEqual(
            entry["external_asset_application"]["status"],
            "all_slots_external_declared_unverified")
        for binding in entry["bindings"]:
            self.assertEqual(
                binding["external_asset_path"],
                f"/Game/PartiExternal/M_{binding['semantic']}")

    def test_compile_endpoint_absent_mapping_unchanged(self):
        out = handle_compile_request({})
        entry = kits_of(out)["neo_chinese"]
        self.assertNotIn("external_asset_application", entry)
        self.assertTrue(all(
            b["external_asset_path"] is None
            for b in entry["bindings"]))

    def test_form_compile_endpoint_partial_names_fallback(self):
        mapping = full_mapping()
        dropped = sorted(mapping)[0]
        del mapping[dropped]
        out = handle_form_compile_request(
            {"preset": "neo_chinese_courtyard_hall",
             "external_asset_mapping": mapping})
        entries = list(kits_of(out).values())
        self.assertEqual(len(entries), 1)
        receipt = entries[0]["external_asset_application"]
        self.assertNotEqual(
            receipt["status"],
            "all_slots_external_declared_unverified")
        self.assertTrue(any(
            dropped in str(d) for d in out["degradations"]))

    def test_masterplan_endpoint_empty_mapping_named(self):
        out = handle_masterplan_request(
            {"external_asset_mapping": {}})
        self.assertTrue(kits_of(out))
        for entry in kits_of(out).values():
            receipt = entry["external_asset_application"]
            self.assertEqual(receipt["applied_paths"], {})
            for slot in entry["ue_mid_application"]["slots"]:
                self.assertEqual(
                    slot["material_source"],
                    "kit_starting_parameters_named_fallback")

    def test_malformed_mapping_rejected_named(self):
        for bad in (["/Game/X"], {"/Game/X": 1},
                    {"wall": 3}, {"": "/Game/X"}):
            with self.assertRaises(ValueError) as ctx:
                handle_compile_request(
                    {"external_asset_mapping": bad})
            self.assertIn("external_asset_mapping",
                          str(ctx.exception))

    def test_unknown_semantic_named_not_rejected(self):
        mapping = full_mapping()
        mapping["no_such_semantic"] = "/Game/PartiExternal/M_X"
        out = handle_compile_request(
            {"external_asset_mapping": mapping})
        self.assertTrue(any(
            "no_such_semantic" in str(d)
            for d in out["degradations"]))


if __name__ == "__main__":
    unittest.main()

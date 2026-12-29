"""Increment 140: WP-9 master-material parameter contract.

The .uasset can only be authored/judged on a real UE machine.
What lands here: the exact parameter contract that asset must
expose, per-slot values for the previously pending parameters
travelling in the scene payload, a manifest checker that names
every gap in what a candidate parent material exposes, and UE
code that asks the parent material before setting a parameter
instead of silently no-oping on a missing one.
"""
import unittest
from pathlib import Path

from parti.tectonic_kit import (
    MASTER_MATERIAL_PARAM_CONTRACT, kit_for_style_id,
    master_material_contract, master_material_values,
    ue_mid_application_receipt,
    validate_master_material_manifest,
)

ROOT = Path(__file__).resolve().parents[1]


class TestContractShape(unittest.TestCase):
    def test_contract_covers_requested_and_pending(self):
        names = [e["ue_name"]
                 for e in MASTER_MATERIAL_PARAM_CONTRACT]
        self.assertEqual(names, [
            "Color", "Roughness", "Metallic", "TriplanarTileM",
            "NormalStrength", "WeatheringSusceptibility",
            "IOR", "Opacity"])
        by_name = {e["ue_name"]: e
                   for e in MASTER_MATERIAL_PARAM_CONTRACT}
        self.assertEqual(by_name["Color"]["type"], "vector")
        # Opacity is the one parameter with no kit value; the
        # contract says so instead of inventing a source.
        self.assertIsNone(by_name["Opacity"]["kit_field"])
        self.assertEqual(by_name["IOR"]["required_for"],
                         "transparent")
        contract = master_material_contract()
        self.assertIn("does not create the .uasset",
                      contract["authoring_boundary"])


class TestValuesTravelWithReceipt(unittest.TestCase):
    def test_opaque_slot_values_match_kit_params(self):
        kit = kit_for_style_id("neo_chinese")
        receipt = ue_mid_application_receipt(kit)
        wall = receipt["slots"][1]
        params = kit.bindings[1].params
        self.assertEqual(wall["master_material_values"], {
            "TriplanarTileM": params.triplanar_tile_m,
            "NormalStrength": params.normal_strength,
            "WeatheringSusceptibility":
                params.weathering_susceptibility})
        self.assertNotIn("IOR", wall["master_material_values"])

    def test_glass_slot_ior_value_opacity_explicitly_none(self):
        receipt = ue_mid_application_receipt(
            kit_for_style_id("plain"))
        glass = receipt["slots"][2]
        self.assertEqual(
            glass["master_material_values"]["IOR"], 1.52)
        self.assertIn("Opacity", glass["master_material_values"])
        self.assertIsNone(
            glass["master_material_values"]["Opacity"])

    def test_values_helper_never_invents_opacity(self):
        kit = kit_for_style_id("high_tech")
        for binding in kit.bindings:
            values = master_material_values(binding.params)
            if "Opacity" in values:
                self.assertIsNone(values["Opacity"])


class TestManifestChecker(unittest.TestCase):
    def _full(self):
        return [{"name": e["ue_name"], "type": e["type"]}
                for e in MASTER_MATERIAL_PARAM_CONTRACT]

    def test_full_manifest_ready_but_not_visual_proof(self):
        result = validate_master_material_manifest(self._full())
        self.assertEqual(result["status"], "ready_for_kit_values")
        self.assertEqual(result["missing"], [])
        self.assertIn("does not prove the graph uses them",
                      result["not_claimed"])

    def test_basic_shape_like_manifest_names_every_gap(self):
        # A parent exposing only the three requested params:
        # every pending parameter is named missing, with the
        # transparent-only ones marked as such.
        result = validate_master_material_manifest([
            {"name": "Color", "type": "vector"},
            {"name": "Roughness", "type": "scalar"},
            {"name": "Metallic", "type": "scalar"}])
        self.assertEqual(result["status"], "incomplete_named")
        missing = {m["ue_name"]: m["required_for"]
                   for m in result["missing"]}
        self.assertEqual(missing, {
            "TriplanarTileM": "all", "NormalStrength": "all",
            "WeatheringSusceptibility": "all",
            "IOR": "transparent", "Opacity": "transparent"})

    def test_type_mismatch_extra_and_malformed_named(self):
        declared = self._full()
        declared[0] = {"name": "Color", "type": "scalar"}
        declared.append({"name": "EmissiveBoost",
                         "type": "scalar"})
        declared.append({"name": "Roughness", "type": "scalar"})
        declared.append("not-a-dict")
        result = validate_master_material_manifest(declared)
        self.assertEqual(result["status"], "incomplete_named")
        self.assertEqual(result["type_mismatches"], [{
            "ue_name": "Color", "contract_type": "vector",
            "declared_type": "scalar"}])
        self.assertEqual(
            result["extra_parameters_not_driven_by_kit"],
            ["EmissiveBoost"])
        self.assertEqual(len(result["malformed_entries"]), 2)


class TestUeSideAsksBeforeSetting(unittest.TestCase):
    """C++ is not compiled here; pin the contract textually."""

    def _read(self, rel):
        return (ROOT / rel).read_text(encoding="utf-8")

    def test_parser_reads_master_material_values(self):
        src = self._read(
            "ue-plugin/Parti/Source/PartiCore/Private/Data/"
            "PartiHybridParser.cpp")
        self.assertIn('TEXT("master_material_values")', src)
        self.assertIn('TEXT("TriplanarTileM")', src)
        self.assertIn("bHasMasterMaterialValues", src)

    def test_compiler_checks_exposure_and_names_missing(self):
        src = self._read(
            "ue-plugin/Parti/Source/PartiCore/Private/Compiler/"
            "PartiHybridCompiler.cpp")
        self.assertIn("GetScalarParameterValue", src)
        self.assertIn("GetVectorParameterValue", src)
        self.assertIn("OutMissingParams", src)
        self.assertIn(
            "parameters the parent material does not expose",
            src)
        self.assertIn('TEXT("WeatheringSusceptibility")', src)


if __name__ == "__main__":
    unittest.main()

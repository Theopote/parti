"""Declared-only naming for external assets (increment 173).

Mlin's 2026-12-29 review: a mapping "applied" field only ever
means the user declared a path; existence, licence, load and
Lumen look are UE-machine facts. Any external-asset field or
status that says "applied" must therefore carry the
``declared_only`` suffix (or say ``not_applied``), so no reader
of a receipt can mistake declaration for verification.
"""
import ast
import unittest
from pathlib import Path

from parti.tectonic_kit import (
    external_asset_application_receipt,
    external_asset_mapping_plan, kit_for_style_id,
)

ROOT = Path(__file__).resolve().parent.parent


def honest(name):
    return ("applied" not in name
            or "declared_only" in name
            or "not_applied" in name)


class TestDeclaredOnlyNaming(unittest.TestCase):
    def test_receipt_field_and_schema_renamed(self):
        kit = kit_for_style_id("neo_chinese")
        plan = external_asset_mapping_plan(("neo_chinese",))
        declared = {s: f"/Game/PartiExternal/M_{s}"
                    for s in plan["required_semantics"]}
        receipt, degs = external_asset_application_receipt(
            kit, declared)
        self.assertEqual(degs, [])
        self.assertNotIn("applied_paths", receipt)
        self.assertEqual(
            sorted(receipt["applied_paths_declared_only"]),
            sorted(declared))
        self.assertEqual(
            receipt["schema"],
            "parti-external-asset-application-v2")
        self.assertIn("applied_paths_declared_only",
                      receipt["not_claimed"])

    def test_every_receipt_status_is_honest(self):
        kit = kit_for_style_id("neo_chinese")
        plan = external_asset_mapping_plan(("neo_chinese",))
        full = {s: f"/Game/PartiExternal/M_{s}"
                for s in plan["required_semantics"]}
        cases = [full, {"glass": "/Game/X/M_glass"}, {}]
        statuses = [
            external_asset_application_receipt(kit, c)[0]
            ["status"] for c in cases]
        self.assertEqual(statuses, [
            "all_slots_external_declared_unverified",
            "partial_external_declared_named_fallback",
            "no_external_path_declared_named_fallback"])
        for status in statuses:
            self.assertTrue(honest(status), status)

    def test_no_bare_applied_literal_in_external_surface(self):
        # Source scan: string literals naming the external-asset
        # application must not claim bare "applied". Prose that
        # says "not applied" stays honest and is allowed.
        banned = []
        for path in sorted((ROOT / "parti").glob("*.py")):
            tree = ast.parse(path.read_text())
            for node in ast.walk(tree):
                if not (isinstance(node, ast.Constant)
                        and isinstance(node.value, str)):
                    continue
                text = node.value
                if "applied_paths" in text and not honest(text):
                    banned.append((path.name, text))
                if "_applied_on_selection" in text and (
                        "declared_only" not in text):
                    banned.append((path.name, text))
        self.assertEqual(banned, [])

    def test_candidate_selection_statuses_carry_suffix(self):
        source = (ROOT / "parti/architect_agent.py").read_text()
        self.assertIn(
            "declared_applied_on_selection_declared_only",
            source)
        self.assertIn("declared_empty_applied_on_selection_",
                      source)
        self.assertNotIn(
            '"declared_applied_on_selection"', source)
        self.assertNotIn(
            '"declared_empty_applied_on_selection"', source)


if __name__ == "__main__":
    unittest.main()

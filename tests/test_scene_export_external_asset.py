"""Increment 164: OBJ/MTL export names declared external assets.

Before this, ``export_hybrid_scene_obj`` rebuilt the tectonic kit
from the style id, so a slot whose scene payload declared a WP-9
``external_asset_path`` exported kit starting parameters with the
declaration silently dropped at the file boundary, and
``/v1/export/obj`` refused the mapping field outright.
"""
import unittest

from parti.scene_export import export_hybrid_scene_obj
from parti.server import (handle_form_compile_request,
                          handle_scene_export_request)

PATH = "/Game/Megascans/Wall_A"


def _scene_with_mapping():
    result = handle_form_compile_request({
        "preset": "cantilever_view_villa",
        "external_asset_mapping": {"exposed_concrete": PATH},
    })
    return result["scene"]


class SceneExportExternalAssetTests(unittest.TestCase):
    def test_declared_path_named_in_record_mtl_and_gap(self):
        export = export_hybrid_scene_obj(_scene_with_mapping())
        declared = [m for m in export.materials
                    if m["external_asset_path"] is not None]
        self.assertTrue(declared)
        for record in declared:
            self.assertEqual(record["external_asset_path"], PATH)
            self.assertEqual(record["semantic"], "exposed_concrete")
        self.assertIn("declared external asset", export.mtl_text)
        self.assertIn(PATH, export.mtl_text)
        self.assertIn("kit starting values", export.mtl_text)
        gaps = [d for d in export.degradations
                if d.element_id.startswith(
                    "scene_export:external_asset:")]
        self.assertEqual(len(gaps), len(declared))
        for gap in gaps:
            self.assertEqual(gap.kind, "capability_gap")
            self.assertIn(PATH, gap.detail)
            self.assertIn("not", gap.detail)

    def test_absent_mapping_exports_no_declaration(self):
        result = handle_form_compile_request(
            {"preset": "cantilever_view_villa"})
        export = export_hybrid_scene_obj(result["scene"])
        self.assertTrue(all(
            m["external_asset_path"] is None
            for m in export.materials))
        self.assertNotIn("declared external asset",
                         export.mtl_text)
        self.assertFalse(any(
            d.element_id.startswith("scene_export:external_asset:")
            for d in export.degradations))

    def test_export_endpoint_accepts_mapping(self):
        out = handle_scene_export_request({
            "preset": "cantilever_view_villa",
            "external_asset_mapping": {"exposed_concrete": PATH},
        })
        declared = [m for m in out["export"]["materials"]
                    if m["external_asset_path"] is not None]
        self.assertTrue(declared)
        self.assertTrue(all(
            m["external_asset_path"] == PATH for m in declared))

    def test_export_endpoint_malformed_mapping_named(self):
        with self.assertRaises(ValueError) as ctx:
            handle_scene_export_request({
                "preset": "cantilever_view_villa",
                "external_asset_mapping": {"exposed_concrete": 1},
            })
        self.assertIn("external_asset_mapping", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()

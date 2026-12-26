"""WP-12 export v0: semantic-grouped OBJ + MTL (increment 82).

Pins the honesty rules: groups carry building/kind/style/slot,
materials come from the WP-9 kit (never invented), sweep profiles
and kit instances are named not faked as geometry, and a broken
scene is refused whole.
"""
import unittest

from parti.external_import import import_obj
from parti.scene_export import export_hybrid_scene_obj
from parti.server import handle_form_compile_request, \
    handle_scene_export_request
from parti.tectonic_kit import kit_for_style_id


def _scene(preset="cantilever_view_villa"):
    return handle_form_compile_request({"preset": preset})["scene"]


def _minimal_scene(**overrides):
    scene = {
        "scene_name": "tiny",
        "frame": "ue_cm:x_east,y_south,z_up",
        "shells": [{
            "id": "b1:shell", "building_id": "b1",
            "style_id": "plain",
            # 10 m x 8 m footprint, 3 m tall box (UE cm, y south)
            "vertices_cm": [
                [0, 0, 0], [1000, 0, 0], [1000, -800, 0],
                [0, -800, 0], [0, 0, 300], [1000, 0, 300],
                [1000, -800, 300], [0, -800, 300]],
            "faces": [
                {"kind": "exterior_wall", "semantic_id": "w:south",
                 "material_slot": 1, "vertices": [0, 1, 5, 4]},
                {"kind": "roof", "semantic_id": "r:top",
                 "material_slot": 3, "vertices": [4, 5, 6, 7]},
                {"kind": "exterior_wall", "semantic_id": "w:bad",
                 "material_slot": 1, "vertices": [0, 1]},
            ],
        }],
        "sweeps": [{
            "id": "b1:cornice", "building_id": "b1",
            "kind": "cornice", "semantic_id": "w:south",
            "material_slot": 4,
            "path_cm": [[0, 0, 300], [1000, 0, 300]],
            "profile_2d_cm": [[0, 0], [10, 0], [10, -10]],
            "closed_path": False}],
        "instances": [{
            "id": "b1:win", "building_id": "b1",
            "semantic_role": "window_assembly",
            "kit_tag": "window_standard", "style_id": "plain",
            "material_slot": 2, "location_cm": [500, 0, 150],
            "rotation_deg": [0, 0, 0],
            "target_bounds_cm": [120, 20, 150],
            "semantic_id": "w:south:opening_0"}],
        "degradations": [{"kind": "capability_gap",
                          "element_id": "x", "detail": "y"}],
    }
    scene.update(overrides)
    return scene


class TestGroupedExport(unittest.TestCase):
    def test_groups_materials_and_counts(self):
        export = export_hybrid_scene_obj(_scene())
        self.assertGreater(export.face_count, 0)
        # Every shell face exported exactly once across groups.
        self.assertEqual(
            sum(g["face_count"] for g in export.groups),
            export.face_count)
        self.assertEqual(
            sum(g["triangle_count"] for g in export.groups),
            export.triangle_count)
        for group in export.groups:
            self.assertIn(group["kind"], group["group"])
            self.assertTrue(group["material"].endswith(
                "__" + group["slot_name"]))
            self.assertIn(f"g {group['group']}", export.obj_text)
            self.assertIn(f"usemtl {group['material']}",
                          export.obj_text)
        # MTL parameters are the kit's, byte for byte on Kd.
        for material in export.materials:
            kit = kit_for_style_id(material["style_id"])
            binding = next(b for b in kit.bindings
                           if b.slot == material["slot"])
            self.assertEqual(material["semantic"],
                             binding.semantic)
            self.assertIn(f"newmtl {material['material']}",
                          export.mtl_text)
            self.assertIn(f"Pr {binding.params.roughness:.6f}",
                          export.mtl_text)

    def test_deterministic_bytes(self):
        scene = _scene()
        self.assertEqual(export_hybrid_scene_obj(scene).obj_text,
                         export_hybrid_scene_obj(scene).obj_text)
        self.assertEqual(export_hybrid_scene_obj(scene).mtl_text,
                         export_hybrid_scene_obj(scene).mtl_text)

    def test_sweeps_and_instances_named_not_faked(self):
        export = export_hybrid_scene_obj(_minimal_scene())
        self.assertEqual(export.sweep_line_count, 1)
        self.assertIn("\nl ", export.obj_text)
        self.assertEqual(export.instance_counts_by_role,
                         {"window_assembly": 1})
        element_ids = {d.element_id for d in export.degradations}
        self.assertIn("scene_export:sweep:cornice", element_ids)
        self.assertIn("scene_export:instance:window_assembly",
                      element_ids)
        # Malformed 2-vertex face skipped by name; scene compile
        # degradations carried, not dropped.
        self.assertIn("scene_export:face:w:bad", element_ids)
        self.assertEqual(export.face_count, 2)
        self.assertEqual(len(export.scene_degradations), 1)
        self.assertIn("scene compile degradations carried: 1",
                      export.obj_text)

    def test_frame_conversion_metres_y_up(self):
        export = export_hybrid_scene_obj(_minimal_scene())
        # UE cm (1000, -800, 300) -> obj m (10, 3, 8): east/up/north
        self.assertIn("v 10.000000 3.000000 8.000000",
                      export.obj_text)
        self.assertIn("mtllib parti_scene.mtl", export.obj_text)

    def test_roundtrip_through_obj_importer(self):
        # Our own WP-12 importer must read our export back with the
        # declared unit/frame and recover the building height.
        export = export_hybrid_scene_obj(_scene())
        receipt = import_obj(export.obj_text, unit="m",
                             source_frame="y_up_z_north")
        self.assertTrue(receipt.neighbors)
        self.assertGreater(
            max(n.height_m for n in receipt.neighbors), 1.0)


class TestRefusals(unittest.TestCase):
    def test_unknown_slot_refused_whole(self):
        scene = _minimal_scene()
        scene["shells"][0]["faces"][0]["material_slot"] = 9
        with self.assertRaises(ValueError):
            export_hybrid_scene_obj(scene)

    def test_out_of_range_index_refused_whole(self):
        scene = _minimal_scene()
        scene["shells"][0]["faces"][0]["vertices"] = [0, 1, 99]
        with self.assertRaises(ValueError):
            export_hybrid_scene_obj(scene)

    def test_wrong_frame_and_empty_scene_refused(self):
        with self.assertRaises(ValueError):
            export_hybrid_scene_obj(
                _minimal_scene(frame="somewhere_else"))
        with self.assertRaises(ValueError):
            export_hybrid_scene_obj(_minimal_scene(shells=[]))

    def test_unknown_style_material_named_not_invented(self):
        scene = _minimal_scene()
        scene["shells"][0]["style_id"] = "martian_baroque"
        export = export_hybrid_scene_obj(scene)
        self.assertIn("scene_export:style:martian_baroque",
                      {d.element_id for d in export.degradations})
        self.assertIn("no parameters: unknown style",
                      export.mtl_text)
        self.assertNotIn("Kd ", export.mtl_text)

    def test_bad_mtl_filename_refused(self):
        with self.assertRaises(ValueError):
            export_hybrid_scene_obj(_minimal_scene(),
                                    mtl_filename="../evil.mtl")


class TestServerEndpoint(unittest.TestCase):
    def test_export_endpoint(self):
        result = handle_scene_export_request(
            {"preset": "cantilever_view_villa",
             "mtl_filename": "villa.mtl"})
        export = result["export"]
        self.assertEqual(result["status"], "ok")
        self.assertIn("mtllib villa.mtl", export["obj_text"])
        self.assertGreater(export["triangle_count"], 0)
        self.assertTrue(export["degradations"])

    def test_unknown_field_rejected(self):
        with self.assertRaises(ValueError):
            handle_scene_export_request(
                {"preset": "cantilever_view_villa", "format": "ifc"})


if __name__ == "__main__":
    unittest.main()

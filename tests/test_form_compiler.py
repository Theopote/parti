"""WP-4 tests: FormRecipe -> HybridCompiledScene + /v1/form/compile."""
import math
import unittest

from parti.form_grammar import (FormNode, FormRecipe,
                                cantilever_view_villa_recipe,
                                neo_chinese_courtyard_hall_recipe,
                                twin_tower_skybridge_recipe)
from parti.hybrid_compiler import compile_form_recipe_hybrid
from parti.server import handle_form_compile_request


def _degs(scene, needle):
    return [d for d in scene.degradations if needle in d.detail]


class TestCanonicalBenchmarks(unittest.TestCase):
    def test_twin_tower_atrium_truly_carved(self):
        scene = compile_form_recipe_hybrid(twin_tower_skybridge_recipe())
        self.assertEqual(scene.metrics.courtyard_count, 1)
        doors = [i for i in scene.instances
                 if i.kit_tag == "door_entrance"]
        self.assertEqual(len(doors), 1)
        # No podium slab spans the atrium centre (21m, 12m) above
        # the atrium floor piece.
        for shell in scene.shells:
            if shell.id.endswith(":voids:shell"):
                continue
            for face in shell.faces:
                if face.kind != "slab":
                    continue
                pts = [shell.vertices_cm[i] for i in face.vertices]
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                zs = [p[2] for p in pts]
                spans = (min(xs) < 2100 < max(xs)
                         and min(ys) < -1200 < max(ys)
                         and max(zs) <= 800)
                self.assertFalse(spans, face.semantic_id)
        # Inner atrium facades carry windows; setback terraces and
        # the skybridge shell exist; bridge ends are supported.
        self.assertTrue(any(":court_" in i.semantic_id
                            for i in scene.instances))
        self.assertTrue(any(f.kind == "terrace_platform"
                            for sh in scene.shells for f in sh.faces))
        self.assertTrue(any(sh.id.endswith(":skybridge:shell")
                            and sh.faces for sh in scene.shells))
        self.assertEqual(_degs(scene, "bridge"), [])
        self.assertEqual(_degs(scene, "floats"), [])

    def test_rotated_cantilever_villa(self):
        scene = compile_form_recipe_hybrid(
            cantilever_view_villa_recipe())
        shell = next(sh for sh in scene.shells
                     if sh.id.endswith(":upper_cantilever:shell"))
        # Local corner (2, -2.8) rotated 15 deg CCW about the
        # footprint centre (9, 2.7), in UE cm (y south).
        cx, cy = 9.0, 2.7
        dx, dy = 2.0 - cx, -2.8 - cy
        rad = math.radians(15.0)
        ex = (cx + dx * math.cos(rad) - dy * math.sin(rad)) * 100
        ey = -(cy + dx * math.sin(rad) + dy * math.cos(rad)) * 100
        self.assertTrue(any(abs(p[0] - ex) < 0.01
                            and abs(p[1] - ey) < 0.01
                            for p in shell.vertices_cm))
        yaws = {i.rotation_deg[1] for i in scene.instances
                if "upper_cantilever" in i.id}
        self.assertEqual(yaws, {-15.0, 75.0, 165.0, 255.0})
        self.assertTrue(any("soffit" in f.semantic_id
                            for sh in scene.shells for f in sh.faces))
        self.assertEqual(
            len([i for i in scene.instances
                 if i.kit_tag == "door_entrance"]), 1)

    def test_neo_chinese_courtyard_hall(self):
        scene = compile_form_recipe_hybrid(
            neo_chinese_courtyard_hall_recipe())
        self.assertTrue(any(f.kind == "roof"
                            for sh in scene.shells for f in sh.faces))
        self.assertTrue(any(f.kind == "courtyard_paving"
                            for sh in scene.shells for f in sh.faces))
        # The court sits between wings and carves no solid: named,
        # not silently treated as a subtraction.
        self.assertTrue(_degs(scene, "carve intersects no solid"))
        self.assertEqual(
            len([i for i in scene.instances
                 if i.kit_tag == "door_entrance"]), 1)

    def test_plinth_box_normals_point_outward(self):
        scene = compile_form_recipe_hybrid(
            neo_chinese_courtyard_hall_recipe())
        shell = next(sh for sh in scene.shells
                     if sh.id.endswith(":plinth:shell"))
        verts = shell.vertices_cm
        centre = [(min(p[k] for p in verts)
                   + max(p[k] for p in verts)) / 2 for k in range(3)]

        def sub(a, b):
            return [a[i] - b[i] for i in range(3)]

        def cross(a, b):
            return [a[1] * b[2] - a[2] * b[1],
                    a[2] * b[0] - a[0] * b[2],
                    a[0] * b[1] - a[1] * b[0]]

        for face in shell.faces:
            pts = [verts[i] for i in face.vertices]
            fc = [sum(p[k] for p in pts) / len(pts) for k in range(3)]
            normal = cross(sub(pts[1], pts[0]), sub(pts[2], pts[1]))
            self.assertGreater(
                sum(normal[k] * (fc[k] - centre[k]) for k in range(3)),
                0, face.semantic_id)

    def test_deterministic(self):
        a = compile_form_recipe_hybrid(twin_tower_skybridge_recipe())
        b = compile_form_recipe_hybrid(twin_tower_skybridge_recipe())
        self.assertEqual(a.to_dict(), b.to_dict())


class TestHonestShortfalls(unittest.TestCase):
    def _recipe(self, nodes, style="plain"):
        return FormRecipe(name="t", style_id=style, nodes=nodes)

    def test_wp5_roof_built_not_flat_cap(self):
        # Increment 61 (WP-5): dome compiles as real geometry; the
        # old named-flat-cap expectation is retired with the gap.
        scene = compile_form_recipe_hybrid(self._recipe([
            FormNode("hall", "base_mass", "main", 0, 0, 0, 12, 10, 4,
                     roof_form="dome")]))
        self.assertEqual(_degs(scene, "WP-5"), [])
        self.assertTrue(any("roof_dome" in f.semantic_id
                            for sh in scene.shells for f in sh.faces))
        self.assertFalse(any("parapet" in f.semantic_id
                             for sh in scene.shells for f in sh.faces))

    def test_rotated_carve_not_subtracted_named(self):
        scene = compile_form_recipe_hybrid(self._recipe([
            FormNode("bar", "base_mass", "main", 0, 0, 0, 16, 10, 3.6,
                     rotation_deg=20.0),
            FormNode("court", "carve_court", "void", 6, 3, 0, 4, 4,
                     3.6, floors=0, is_void=True, parent_id="bar")]))
        self.assertTrue(_degs(scene, "carve not subtracted"))

    def test_partial_atrium_capped_named(self):
        scene = compile_form_recipe_hybrid(self._recipe([
            FormNode("podium", "base_mass", "podium", 0, 0, 0, 20, 16,
                     8, floors=2),
            FormNode("atrium", "carve_atrium", "void", 7, 5, 0, 6, 6,
                     4, floors=0, is_void=True, parent_id="podium")]))
        self.assertTrue(_degs(scene, "no skylight"))

    def test_interpenetration_and_floating_named(self):
        scene = compile_form_recipe_hybrid(self._recipe([
            FormNode("a", "base_mass", "main", 0, 0, 0, 10, 10, 3.6),
            FormNode("b", "add_wing", "wing", 5, 0, 0, 10, 10, 3.6),
            FormNode("c", "add_wing", "wing", 30, 30, 6, 8, 8, 3.6)]))
        self.assertTrue(_degs(scene, "interpenetrate"))
        self.assertTrue(_degs(scene, "floats"))

    def test_unsupported_bridge_end_named(self):
        scene = compile_form_recipe_hybrid(self._recipe([
            FormNode("a", "base_mass", "main", 0, 0, 0, 10, 10, 12,
                     floors=3),
            FormNode("bridge", "add_bridge", "bridge", 10, 3, 8, 12,
                     4, 3.6, parent_id="a")]))
        self.assertTrue(_degs(scene, "bridge east end"))

    def test_unknown_style_and_no_solid_rejected(self):
        with self.assertRaises(ValueError):
            compile_form_recipe_hybrid(self._recipe(
                [FormNode("a", "base_mass", "main", 0, 0, 0, 8, 8, 3)],
                style="no_such_style"))
        with self.assertRaises(ValueError):
            compile_form_recipe_hybrid(self._recipe([
                FormNode("v", "carve_court", "void", 0, 0, 0, 4, 4, 3,
                         floors=0, is_void=True)]))


class TestFormCompileRoute(unittest.TestCase):
    def test_preset(self):
        out = handle_form_compile_request(
            {"preset": "cantilever_view_villa"})
        self.assertEqual(out["status"], "ok")
        self.assertTrue(out["form_evaluation"]["metrics"]
                        ["has_non_orthogonal"])
        self.assertEqual(out["degradation_count"],
                         len(out["degradations"]))

    def test_recipe_round_trip(self):
        recipe = twin_tower_skybridge_recipe()
        out = handle_form_compile_request({"recipe": recipe.to_dict()})
        self.assertEqual(out["scene"]["scene_name"],
                         "twin_tower_skybridge")

    def test_exactly_one_of_preset_recipe(self):
        for body in ({}, {"preset": "twin_tower_skybridge",
                          "recipe": {}}):
            with self.assertRaises(ValueError):
                handle_form_compile_request(body)

    def test_unknown_fields_and_types_rejected(self):
        base = {"name": "x", "style_id": "plain", "nodes": [
            {"id": "a", "op": "base_mass", "role": "main", "x_m": 0,
             "y_m": 0, "z_m": 0, "w_m": 10, "d_m": 8, "h_m": 3}]}
        bad_node = {"recipe": {**base, "nodes": [
            {**base["nodes"][0], "bogus": 1}]}}
        with self.assertRaises(ValueError):
            handle_form_compile_request(bad_node)
        bad_type = {"recipe": {**base, "nodes": [
            {**base["nodes"][0], "is_void": "yes"}]}}
        with self.assertRaises(ValueError):
            handle_form_compile_request(bad_type)
        with self.assertRaises(ValueError):
            handle_form_compile_request(
                {"preset": "twin_tower_skybridge", "style_id": "nope"})


if __name__ == "__main__":
    unittest.main()

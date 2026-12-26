"""WP-5 tests: pyramid / dome+drum / barrel vault / folded plate."""
import math
import unittest

from parti.form_grammar import FormNode, FormRecipe
from parti.hybrid_compiler import compile_form_recipe_hybrid


def _scene(form, w=12.0, d=10.0, h=4.0, style="plain", **kw):
    return compile_form_recipe_hybrid(FormRecipe(
        name="t", style_id=style, nodes=[
            FormNode("hall", "base_mass", "main", 0, 0, 0, w, d, h,
                     roof_form=form, **kw)]))


def _faces(scene, needle):
    return [f for sh in scene.shells for f in sh.faces
            if needle in f.semantic_id]


def _max_z_m(scene):
    return max(p[2] for sh in scene.shells
               for p in sh.vertices_cm) / 100.0


def _normal(scene, face):
    shell = next(sh for sh in scene.shells if face in sh.faces)
    pts = [shell.vertices_cm[i] for i in face.vertices]
    u = [pts[1][k] - pts[0][k] for k in range(3)]
    v = [pts[2][k] - pts[1][k] for k in range(3)]
    return [u[1] * v[2] - u[2] * v[1],
            u[2] * v[0] - u[0] * v[2],
            u[0] * v[1] - u[1] * v[0]]


class TestPyramid(unittest.TestCase):
    def test_apex_height_and_four_facets(self):
        scene = _scene("pyramid")  # plain pitch 30, short span 10
        self.assertEqual(len(_faces(scene, "roof_pyramid")), 4)
        self.assertAlmostEqual(
            _max_z_m(scene), 4.0 + 5.0 * math.tan(math.radians(30)),
            places=3)
        self.assertEqual(scene.degradations, [])

    def test_concavity_subdivides_slope(self):
        scene = _scene("pyramid", style="neo_chinese")
        self.assertGreater(len(_faces(scene, "roof_pyramid")), 4)


class TestDome(unittest.TestCase):
    def test_drum_dome_windows_and_apex(self):
        scene = _scene("dome")  # r=5, drum 1.1, hemisphere rise 5
        self.assertEqual(len(_faces(scene, "dome_drum_")), 24)
        self.assertEqual(len(_faces(scene, "roof_dome")), 24 * 6)
        self.assertAlmostEqual(_max_z_m(scene), 4.0 + 1.1 + 5.0,
                               places=3)
        drum_wins = [i for i in scene.instances
                     if "drum_win" in i.id]
        self.assertEqual(len(drum_wins), 12)
        self.assertTrue(any(s.kind == "cornice"
                            and "dome_drum" in s.id
                            for s in scene.sweeps))

    def test_dome_normals_point_outward(self):
        scene = _scene("dome")
        for face in _faces(scene, "roof_dome") + \
                _faces(scene, "dome_drum_"):
            shell = scene.shells[0]
            pts = [shell.vertices_cm[i] for i in face.vertices]
            fc = [sum(p[k] for p in pts) / len(pts) for k in range(3)]
            n = _normal(scene, face)
            ref = [fc[0] - 600, fc[1] + 500, fc[2] - 400]
            self.assertGreater(
                sum(n[k] * ref[k] for k in range(3)), 0,
                face.semantic_id)


class TestBarrelVault(unittest.TestCase):
    def test_circular_segment_crown_and_end_walls(self):
        scene = _scene("barrel_vault")
        self.assertEqual(len(_faces(scene, "roof_barrel_vault")), 12)
        self.assertEqual(len(_faces(scene, "barrel_vault_end")), 24)
        # pitch 30 = springing tangent, rise = 5*tan(15)
        self.assertAlmostEqual(
            _max_z_m(scene), 4.0 + 5.0 * math.tan(math.radians(15)),
            places=3)

    def test_axis_follows_long_dimension(self):
        scene = _scene("barrel_vault", w=8.0, d=14.0)
        ends = _faces(scene, "barrel_vault_end")
        shell = scene.shells[0]
        ys = {round(shell.vertices_cm[i][1])
              for f in ends for i in f.vertices}
        self.assertEqual(ys, {0, -1400})


class TestFoldedPlate(unittest.TestCase):
    def test_zigzag_profile_and_end_walls(self):
        scene = _scene("folded_plate")
        facets = _faces(scene, "roof_folded_plate")
        self.assertEqual(len(facets) % 2, 0)
        self.assertGreaterEqual(len(facets), 4)
        self.assertTrue(_faces(scene, "folded_plate_end"))
        # Every facet faces up (ridge/valley zigzag, no underside).
        for face in facets:
            self.assertGreater(_normal(scene, face)[2], 0,
                               face.semantic_id)
        self.assertGreater(_max_z_m(scene), 4.3)


class TestWp5Honesty(unittest.TestCase):
    def test_all_four_forms_have_no_wp5_degradation(self):
        for form in ("pyramid", "dome", "barrel_vault",
                     "folded_plate"):
            scene = _scene(form)
            self.assertFalse(
                [d for d in scene.degradations if "WP-5" in d.detail],
                form)
            self.assertTrue(_faces(scene, f"roof_{form}")
                            or _faces(scene, "roof_dome"), form)

    def test_carved_dome_named_flat_cap(self):
        scene = compile_form_recipe_hybrid(FormRecipe(
            name="t", style_id="plain", nodes=[
                FormNode("hall", "base_mass", "main", 0, 0, 0, 16,
                         12, 4, roof_form="dome"),
                FormNode("court", "carve_court", "void", 6, 4, 0, 4,
                         4, 4, floors=0, is_void=True,
                         parent_id="hall")]))
        self.assertTrue([d for d in scene.degradations
                         if "over a carved solid" in d.detail])
        self.assertEqual(_faces(scene, "roof_dome"), [])

    def test_rotated_dome_still_emits(self):
        scene = _scene("dome", rotation_deg=20.0)
        self.assertTrue(_faces(scene, "roof_dome"))
        self.assertAlmostEqual(_max_z_m(scene), 10.1, places=3)

    def test_deterministic(self):
        self.assertEqual(_scene("dome").to_dict(),
                         _scene("dome").to_dict())


if __name__ == "__main__":
    unittest.main()

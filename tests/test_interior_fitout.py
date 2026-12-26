"""WP-11 v0: opt-in interior fit-out inside a FormRecipe envelope."""
import unittest

from parti.examples import house, office_two_floor
from parti.form_grammar import FormNode, FormRecipe
from parti.interior_fitout import fit_out_form_recipe
from parti.server import handle_interior_fitout_request


def _recipe(*nodes):
    return FormRecipe(name="fitout_test", style_id="plain",
                      nodes=list(nodes))


def _main(**kw):
    base = dict(id="main", op="base_mass", role="main", x_m=10.0,
                y_m=20.0, z_m=0.0, w_m=14.48, d_m=10.48, h_m=6.0,
                floors=2)
    base.update(kw)
    return FormNode(**base)


class TestInteriorFitOut(unittest.TestCase):
    def test_disabled_by_default_emits_no_interior(self):
        r = fit_out_form_recipe(_recipe(_main()))
        self.assertFalse(r.enabled)
        self.assertEqual(r.rooms, [])
        self.assertEqual(r.partition_walls, [])
        self.assertEqual(r.fitted_node_ids, [])
        self.assertTrue(any("disabled" in n and "opt-in" in n
                            for n in r.notes))

    def test_enabled_without_program_refuses_to_invent_one(self):
        with self.assertRaisesRegex(ValueError, "does not invent"):
            fit_out_form_recipe(_recipe(_main()), enabled=True)
        with self.assertRaisesRegex(ValueError, "unknown node"):
            fit_out_form_recipe(_recipe(_main()),
                                programs={"nope": house()},
                                enabled=True)

    def test_two_floor_office_fits_envelope(self):
        r = fit_out_form_recipe(
            _recipe(_main()),
            programs={"main": office_two_floor()}, enabled=True)
        self.assertEqual(r.fitted_node_ids, ["main"])
        self.assertEqual({room["floor"] for room in r.rooms}, {0, 1})
        for room in r.rooms:
            self.assertGreaterEqual(room["x_m"], 10.24 - 1e-6)
            self.assertLessEqual(room["x_m"] + room["w_m"],
                                 10.0 + 14.48 - 0.24 + 1e-6)
            self.assertGreaterEqual(room["y_m"], 20.24 - 1e-6)
            self.assertLessEqual(room["y_m"] + room["d_m"],
                                 20.0 + 10.48 - 0.24 + 1e-6)
            self.assertEqual(room["z_m"], room["floor"] * 3.0)
        self.assertTrue(r.partition_walls and r.doors)
        self.assertTrue(any(w["door_ids"]
                            for w in r.partition_walls))
        self.assertEqual(len(r.stair_flights), 1)
        self.assertTrue(r.stair_flights[0]["steps"])
        self.assertEqual(len(r.slab_openings), 1)
        self.assertEqual(r.slab_openings[0]["floor"], 1)
        self.assertTrue(r.furniture_anchors)

    def test_rotated_and_unassigned_named_not_fitted(self):
        wing = FormNode(id="wing", op="add_wing", role="wing",
                        x_m=30.0, y_m=20.0, z_m=0.0, w_m=12.0,
                        d_m=10.0, h_m=3.0, floors=1,
                        rotation_deg=30.0)
        annex = FormNode(id="annex", op="add_wing", role="wing",
                         x_m=50.0, y_m=20.0, z_m=0.0, w_m=12.0,
                         d_m=10.0, h_m=3.0, floors=1)
        r = fit_out_form_recipe(
            _recipe(_main(), wing, annex),
            programs={"main": office_two_floor(), "wing": house()},
            enabled=True)
        self.assertEqual(r.fitted_node_ids, ["main"])
        details = {d.element_id: d.detail for d in r.degradations}
        self.assertIn("rotated envelope", details["wing"])
        self.assertIn("no program assigned", details["annex"])

    def test_program_taller_than_envelope_skipped_by_name(self):
        r = fit_out_form_recipe(
            _recipe(_main(floors=1, h_m=3.0)),
            programs={"main": office_two_floor()}, enabled=True)
        self.assertEqual(r.fitted_node_ids, [])
        self.assertEqual(r.rooms, [])
        self.assertTrue(any("program occupies 2 floors" in d.detail
                            for d in r.degradations))

    def test_server_endpoint_defaults_off(self):
        recipe = {"name": "t", "style_id": "plain", "nodes": [{
            "id": "main", "op": "base_mass", "role": "main",
            "x_m": 0, "y_m": 0, "z_m": 0, "w_m": 14.48,
            "d_m": 10.48, "h_m": 6, "floors": 2}]}
        out = handle_interior_fitout_request({"recipe": recipe})
        self.assertFalse(out["interior_fitout"]["enabled"])
        self.assertEqual(out["interior_fitout"]["rooms"], [])
        out = handle_interior_fitout_request({
            "recipe": recipe, "enabled": True,
            "programs": {"main": {"example": "office2"}}})
        self.assertEqual(out["interior_fitout"]["fitted_node_ids"],
                         ["main"])
        with self.assertRaisesRegex(ValueError, "unknown"):
            handle_interior_fitout_request(
                {"recipe": recipe, "enable": True})


if __name__ == "__main__":
    unittest.main()

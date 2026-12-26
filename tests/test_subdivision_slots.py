"""WP-1 -> masterplan bridge: parcels become BuildingSlots (increment 57).

The subdivision partition must reach the masterplan/hybrid pipeline
without silent loss: every parcel is built, named unbuilt, or named
unplaceable; slot envelopes stay inside the setback buildable polygon;
plaza parcels are principal; public-space rectangles that overstate
their polygon say so.
"""
import math
import unittest
from dataclasses import replace

from parti.examples import house
from parti.hybrid_compiler import compile_masterplan_hybrid
from parti.ir import Site
from parti.masterplan import masterplan_from_subdivision
from parti.plot_polygon import (PlotPolygon, SubdivisionParams,
                                solve_plot_subdivision)

IRREGULAR_120x80 = PlotPolygon(
    vertices_m=((0, 0), (120, 0), (112, 80), (8, 80)),
    street_edge_indices=(0,))


def _programs(n, **site_kw):
    out = []
    for i in range(n):
        prog = house()
        if site_kw:
            prog = replace(prog, site=replace(prog.site, **site_kw))
        out.append((f"B{i}", prog, "bar", ""))
    return out


def _details(mp, needle):
    return [d for d in mp.degradations if needle in d.detail]


class TestSubdivisionSlots(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sub = solve_plot_subdivision(IRREGULAR_120x80)
        cls.mp = masterplan_from_subdivision(cls.sub, _programs(6))

    def test_one_slot_per_parcel_roles_by_frontage(self):
        self.assertEqual(self.mp.layout, "subdivision")
        self.assertEqual(self.mp.metrics.building_count, 6)
        self.assertEqual(self.mp.metrics.site_area_m2,
                         self.sub.plot_area_m2)
        for slot, parcel in zip(self.mp.buildings, self.sub.parcels):
            expected = "principal" if parcel.frontage_kind == "plaza" \
                else "secondary"
            self.assertEqual(slot.role, expected, parcel.id)
            self.assertEqual(slot.rotation_deg, 0.0)
            self.assertGreater(slot.eave_height_m, 0.0)

    def test_slots_inside_buildable_polygon_and_hug_frontage(self):
        for slot, parcel in zip(self.mp.buildings, self.sub.parcels):
            xs = [p[0] for p in parcel.buildable_polygon_m]
            ys = [p[1] for p in parcel.buildable_polygon_m]
            self.assertGreaterEqual(slot.x_m, min(xs) - 1e-6, parcel.id)
            self.assertLessEqual(slot.x_m + slot.w_m, max(xs) + 1e-6,
                                 parcel.id)
            self.assertGreaterEqual(slot.y_m, min(ys) - 1e-6, parcel.id)
            self.assertLessEqual(slot.y_m + slot.d_m, max(ys) + 1e-6,
                                 parcel.id)
            # Program footprint kept (12x10 house), not parcel-filling.
            self.assertEqual((slot.w_m, slot.d_m), (12.0, 10.0))
        # Left parcels face south onto the street: slot south edge sits
        # on the buildable envelope's south edge.
        left_start = self.mp.buildings[0]
        self.assertEqual(left_start.y_m, 49.0)
        right_start = self.mp.buildings[3]
        self.assertEqual(right_start.y_m + right_start.d_m, 31.0)

    def test_axis_public_spaces_and_bbox_overstatement_named(self):
        self.assertEqual(len(self.mp.axes), 1)
        self.assertEqual(self.mp.axes[0].role, "street")
        kinds = [p.kind for p in self.mp.public_spaces]
        self.assertEqual(kinds, ["street", "street", "plaza"])
        # Street pieces are trapezoids on this lot: bbox overstatement
        # must be named, plaza is a true rectangle and stays clean.
        over = _details(self.mp, "bounding box")
        self.assertEqual({d.element_id for d in over},
                         {"main_street_0", "main_street_1"})
        # Metrics use the true subdivision public area, not bbox sum.
        self.assertEqual(self.mp.metrics.public_space_area_m2,
                         self.sub.public_area_m2)

    def test_envelope_utilisation_loss_named(self):
        util = _details(self.mp, "axis-aligned slot envelope uses")
        # Four trapezoid flank parcels lose area; centre rectangles don't.
        self.assertEqual(len(util), 4)

    def test_result_compiles_through_hybrid(self):
        scene = compile_masterplan_hybrid(self.mp)
        self.assertEqual(scene.metrics.building_count, 6)
        self.assertGreater(scene.metrics.vertex_count, 0)

    def test_unbuilt_parcels_and_extra_programs_named(self):
        mp = masterplan_from_subdivision(self.sub, _programs(2))
        self.assertEqual(mp.metrics.building_count, 2)
        self.assertEqual(len(_details(mp, "left unbuilt")), 4)
        mp = masterplan_from_subdivision(self.sub, _programs(7))
        self.assertEqual(mp.metrics.building_count, 6)
        extra = _details(mp, "extra buildings skipped")
        self.assertEqual(len(extra), 1)
        self.assertIn("B6", extra[0].detail)

    def test_oversized_program_shrunk_and_named(self):
        big = _programs(1, width_m=80.0, depth_m=60.0)
        mp = masterplan_from_subdivision(self.sub, big)
        slot = mp.buildings[0]
        self.assertLess(slot.w_m, 80.0)
        self.assertLess(slot.d_m, 60.0)
        self.assertEqual(len(_details(mp, "slot shrunk")), 1)

    def test_collapsed_buildable_parcel_skipped_and_named(self):
        sub = solve_plot_subdivision(
            IRREGULAR_120x80,
            SubdivisionParams(parcel_setback_m=30.0))
        mp = masterplan_from_subdivision(sub, _programs(1))
        self.assertEqual(mp.metrics.building_count, 0)
        self.assertEqual(len(_details(mp, "not placed")), 1)
        # Subdivision's own degradations are carried, prefixed.
        carried = [d for d in mp.degradations
                   if d.element_id.startswith("subdivision:")]
        self.assertTrue(carried)

    def test_skyline_gradient_caps_secondary_floors(self):
        mp = masterplan_from_subdivision(
            self.sub, _programs(6, max_floors=3), skyline_gradient=True)
        principals = [s for s in mp.buildings if s.role == "principal"]
        secondaries = [s for s in mp.buildings if s.role != "principal"]
        self.assertTrue(all(s.max_floors == 3 for s in principals))
        self.assertTrue(all(s.max_floors == 2 for s in secondaries))
        self.assertTrue(_details(mp, "skyline gradient caps"))
        self.assertEqual(_details(mp, "hierarchy inverted"), [])

    def test_rotated_plot_slots_unrotated_and_named(self):
        rad = math.radians(30.0)
        base = [(0, 0), (120, 0), (120, 80), (0, 80)]
        rot = tuple((round(x * math.cos(rad) - y * math.sin(rad), 3),
                     round(x * math.sin(rad) + y * math.cos(rad), 3))
                    for x, y in base)
        sub = solve_plot_subdivision(
            PlotPolygon(vertices_m=rot, street_edge_indices=(0,)))
        mp = masterplan_from_subdivision(sub, _programs(1))
        self.assertEqual(mp.metrics.building_count, 1)
        self.assertEqual(mp.buildings[0].rotation_deg, 0.0)
        self.assertTrue(_details(mp, "not axis-aligned"))

    def test_invalid_inputs_raise(self):
        with self.assertRaises(ValueError):
            masterplan_from_subdivision(self.sub, [])
        with self.assertRaises(ValueError):
            masterplan_from_subdivision(
                self.sub, _programs(1), max_coverage_ratio=0.0)
        with self.assertRaises(ValueError):
            masterplan_from_subdivision(
                self.sub, _programs(1), min_building_spacing_m=-1.0)


if __name__ == "__main__":
    unittest.main()

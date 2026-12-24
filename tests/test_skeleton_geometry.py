import copy
import math
import unittest

from parti.examples import house, office_two_floor
from parti.geometry import (layout_wall_windows, miter_factor,
                            polygon_with_holes_area,
                            roof_curve_deflection, to_ue_cm,
                            validate_holes, weathering_vertex_color)
from parti.ir import BuildingPlan
from parti.skeleton import (SkeletonRequests, derive_skeleton,
                            diff_skeletons)
from parti.solver import solve


def solved(prog):
    return BuildingPlan(program=prog, plan=solve(prog))


class TestSkeleton(unittest.TestCase):
    def test_envelope_segments_labelled(self):
        sk = derive_skeleton(solved(house()))
        self.assertTrue(sk.envelope_segments)
        for seg in sk.envelope_segments:
            self.assertIn(seg.edge, ("north", "south", "east", "west"))
            self.assertIn(seg.facade_hierarchy,
                          ("primary", "secondary", "service"))
            self.assertTrue(seg.content_hash)
            self.assertGreater(seg.length_m, 0)
        # entrance anchor exists on a primary segment; daylight
        # segments carry window-zone anchors, solid zones do not
        anchors = [(s, a) for s in sk.envelope_segments
                   for a in s.anchors]
        self.assertTrue(any(a.kind == "entrance" for _s, a in anchors))
        for seg in sk.envelope_segments:
            if seg.daylight_priority == "none":
                self.assertFalse(any(a.kind == "window_zone"
                                     for a in seg.anchors), seg.id)

    def test_levels_grid_columns_cores(self):
        sk = derive_skeleton(solved(office_two_floor()))
        self.assertEqual([lv.elevation_m for lv in sk.levels],
                         [0.0, 3.0])
        self.assertEqual(len(sk.cores), 1)
        self.assertEqual(sk.cores[0].floors, (0, 1))
        corners = [c for c in sk.columns if c.is_corner]
        self.assertEqual(len(corners), 4)
        for col in sk.columns:
            self.assertRegex(col.grid_ref, r"^x\d+y\d+$")
        # site facts not invented
        self.assertIsNone(sk.site.best_view_edge)
        self.assertEqual(sk.site.access_edge, "south")

    def test_requests_become_named_gaps(self):
        sk = derive_skeleton(
            solved(house()),
            requests=SkeletonRequests(
                double_height_zones=("living",), atrium_voids=True,
                cantilever_edges=("south",), terrace_roof=True))
        details = " | ".join(d.detail for d in sk.degradations)
        for phrase in ("double-height", "atrium", "cantilever",
                       "terrace"):
            self.assertIn(phrase, details)

    def test_dirty_diff(self):
        doc = solved(house())
        before = derive_skeleton(doc)
        self.assertEqual(diff_skeletons(before, derive_skeleton(doc)),
                         [])
        moved = copy.deepcopy(doc)
        room = moved.plan.rooms[1]
        room.x += 0.5
        after = derive_skeleton(moved)
        dirty = diff_skeletons(before, after)
        self.assertTrue(dirty)
        self.assertTrue(all(isinstance(d, str) for d in dirty))


class TestGeometryContracts(unittest.TestCase):
    def test_coordinate_conversion_single_place(self):
        self.assertEqual(to_ue_cm(1.0, 2.0, 3.0), (100.0, -200.0, 300.0))

    def test_polygon_with_holes(self):
        outer = [(0, 0), (10, 0), (10, 3), (0, 3)]
        hole = [(1, 1), (2.5, 1), (2.5, 2.5), (1, 2.5)]
        self.assertAlmostEqual(
            polygon_with_holes_area(outer, [hole]), 30 - 2.25)
        self.assertEqual(validate_holes(outer, [hole]), [])
        escaping = [(9, 1), (11, 1), (11, 2), (9, 2)]
        self.assertTrue(validate_holes(outer, [escaping]))
        self.assertTrue(validate_holes(outer, [hole, hole]))

    def test_wall_layout_rhythm_and_wwr(self):
        layout = layout_wall_windows(12.0, 3.0, target_wwr=0.3,
                                     rhythm_pattern="A-B-A-B-A")
        self.assertTrue(layout.windows)
        classes = [w.rhythm_class for w in layout.windows]
        # sequence is repetitions of the pattern, in order
        pattern = ["A", "B", "A", "B", "A"]
        self.assertEqual(classes,
                         (pattern * 3)[:len(classes)])
        for a, b in zip(layout.windows, layout.windows[1:]):
            self.assertGreaterEqual(
                b.u_m - (a.u_m + a.width_m), 0.45 - 1e-9)
        self.assertAlmostEqual(
            layout.achieved_wwr,
            sum(w.area_m2 for w in layout.windows) / 36.0)

    def test_wall_layout_keep_outs(self):
        layout = layout_wall_windows(
            12.0, 3.0, target_wwr=0.25, rhythm_pattern="A-B-A",
            keep_outs=((5.0, 7.0),))
        for w in layout.windows:
            self.assertTrue(w.u_m + w.width_m <= 5.0 + 1e-9
                            or w.u_m >= 7.0 - 1e-9, w)

    def test_arch_hole_polygon(self):
        layout = layout_wall_windows(6.0, 3.0, target_wwr=0.2)
        win = layout.windows[0]
        rect = win.hole_polygon()
        arch = win.hole_polygon(arch_rise_ratio=0.5, arc_segments=8)
        self.assertEqual(len(rect), 4)
        self.assertGreater(len(arch), 4)
        crown = max(y for _x, y in arch)
        self.assertAlmostEqual(
            crown, win.sill_m + win.height_m, places=6)

    def test_miter_and_roof_curve(self):
        self.assertAlmostEqual(miter_factor(90), math.sqrt(2))
        self.assertAlmostEqual(miter_factor(180), 1.0)
        with self.assertRaises(ValueError):
            miter_factor(5)
        self.assertEqual(roof_curve_deflection(0, 0.18, 2.0), 0.0)
        self.assertEqual(roof_curve_deflection(1, 0.18, 2.0), 0.0)
        self.assertAlmostEqual(
            roof_curve_deflection(0.5, 0.18, 2.0), -0.36)

    def test_weathering_vertex_color_contract(self):
        r, g, b = weathering_vertex_color(
            height_m=0.0, under_drip=True, rain_streak=0.4,
            moss_height_m=0.6, edge_wear=0.25, sharp_edge=True)
        self.assertEqual((r, g, b), (0.4, 1.0, 0.25))
        r, g, b = weathering_vertex_color(
            height_m=3.0, under_drip=False, rain_streak=0.4,
            moss_height_m=0.6, edge_wear=0.25)
        self.assertEqual((r, g, b), (0.0, 0.0, 0.0))


if __name__ == "__main__":
    unittest.main()

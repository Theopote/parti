import unittest

from parti.examples import house
from parti.ir import BuildingPlan
from parti.selection import (SnapshotNode, SnapshotTimeline,
                             package_selection)
from parti.skeleton import derive_skeleton
from parti.solver import solve
from parti.style import PRESETS
from parti.weathering import (VertexSample, height_lerp_mask,
                              weathering_params, write_vertex_color)


class TestWeathering(unittest.TestCase):
    def test_height_lerp_mask_formula(self):
        # Saturate((VC*I - (1-Noise)) * Contrast)
        self.assertEqual(height_lerp_mask(0.0, 1.0, 0.0, 6.0), 0.0)
        self.assertEqual(height_lerp_mask(1.0, 1.0, 1.0, 6.0), 1.0)
        self.assertAlmostEqual(
            height_lerp_mask(0.5, 1.0, 0.75, 4.0), 1.0)
        self.assertAlmostEqual(
            height_lerp_mask(0.4, 0.5, 0.9, 2.0), 0.2)
        with self.assertRaises(ValueError):
            height_lerp_mask(0.5, 1.0, 1.5, 4.0)

    def test_params_mapping_and_off_means_off(self):
        params = weathering_params(PRESETS["neo_chinese"])
        self.assertEqual(params.rain_intensity, 0.4)
        self.assertEqual(params.moss_height_m, 0.6)
        self.assertEqual(params.roughness_by_slot["wall"], 0.85)
        off = weathering_params(PRESETS["neo_chinese"], enabled=False)
        self.assertTrue(off.is_near_zero)
        plain = weathering_params(PRESETS["plain"])
        self.assertTrue(plain.is_near_zero)

    def test_vertex_writing_rules(self):
        params = weathering_params(PRESETS["neo_chinese"])
        # rain only under drip lines
        r, _g, _b = write_vertex_color(
            VertexSample(height_m=2.0, under_drip=True), params)
        self.assertEqual(r, 0.4)
        r, _g, _b = write_vertex_color(
            VertexSample(height_m=2.0, under_drip=False), params)
        self.assertEqual(r, 0.0)
        # moss fades with height, crevices first
        _r, g_low, _b = write_vertex_color(
            VertexSample(height_m=0.0, crevice=1.0), params)
        _r, g_high, _b = write_vertex_color(
            VertexSample(height_m=0.6, crevice=1.0), params)
        self.assertGreater(g_low, g_high)
        self.assertEqual(g_high, 0.0)
        # wear only on sharp edges; plain style writes zeros
        _r, _g, b = write_vertex_color(
            VertexSample(height_m=1.0, sharp_edge=True), params)
        self.assertEqual(b, 0.25)
        self.assertEqual(
            write_vertex_color(
                VertexSample(height_m=0.0, under_drip=True,
                             sharp_edge=True, crevice=1.0),
                weathering_params(PRESETS["plain"])),
            (0.0, 0.0, 0.0))


class TestSelectionTimeline(unittest.TestCase):
    def setUp(self):
        prog = house()
        doc = BuildingPlan(program=prog, plan=solve(prog))
        self.skeleton = derive_skeleton(doc)

    def test_package_selection_labels_and_zones(self):
        seg = self.skeleton.envelope_segments[0]
        ctx = package_selection(self.skeleton, [seg.id],
                                "把这个转角掏空做茶室")
        self.assertEqual(ctx.zone_ids, (seg.adjacent_zone,))
        self.assertIn(f"@{seg.id}", ctx.labels[0])
        self.assertEqual(ctx.to_payload()["directive"],
                         "把这个转角掏空做茶室")

    def test_unknown_segment_rejected_by_name(self):
        with self.assertRaises(ValueError) as ctx:
            package_selection(self.skeleton, ["wall_404"], "改这里")
        self.assertIn("wall_404", str(ctx.exception))

    def test_timeline_itemised_no_merged_score(self):
        timeline = SnapshotTimeline()
        timeline.add(SnapshotNode(
            state_version=0, label="初稿",
            metrics={"wwr": 0.126, "degradations": 3}))
        timeline.add(SnapshotNode(
            state_version=1, label="R1",
            metrics={"wwr": 0.164, "degradations": 5},
            reason="switch neo_chinese"))
        delta = timeline.compare(0, 1)
        self.assertEqual(delta["wwr"], (0.126, 0.164))
        self.assertEqual(timeline.rollback_target(0).label, "初稿")
        with self.assertRaises(ValueError):
            SnapshotNode(state_version=2, label="bad",
                         metrics={"overall_score": 8.5})
        with self.assertRaises(ValueError):
            timeline.add(SnapshotNode(state_version=1, label="dup"))


if __name__ == "__main__":
    unittest.main()

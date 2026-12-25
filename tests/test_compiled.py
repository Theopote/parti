"""CompiledGeometry v0 (increment 17): absolute-geometry hand-off.

Pins: wall area conservation, roof area agreement with the massing
layer (one convention, two computations), outward face normals in
document coordinates, named skips for openings that do not fit,
partition union (shared wall compiles once), determinism, and the
receipt carrying every gap instead of hiding it.
"""
import json
import unittest

from parti.compile import MATERIAL_SLOTS, validate_compile_receipt
from parti.compiled import CompiledParams, compile_geometry
from parti.examples import house, office_two_floor
from parti.ir import BuildingPlan, FloorPlan
from parti.massing import MassingParams, derive_massing
from parti.openings import Opening, OpeningKind, WallEdge, \
    generate_openings
from parti.schemas import export_schemas
from parti.solver import solve


def _normal(vertices, face):
    p = [vertices[i] for i in face.vertices]
    a = [p[1][k] - p[0][k] for k in range(3)]
    b = [p[2][k] - p[0][k] for k in range(3)]
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


class TestCompiledHouse(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.program = house()
        cls.plan = solve(cls.program)
        cls.openings = generate_openings(cls.program, cls.plan)
        cls.cg = compile_geometry(cls.program, cls.plan,
                                  openings=cls.openings.openings)

    def test_document_states_frame_and_units(self):
        self.assertEqual(self.cg.frame, "ue_cm:x_east,y_south,z_up")
        self.assertEqual(self.cg.units, "cm")
        self.assertEqual(self.cg.schema_version, "1")

    def test_wall_area_conservation(self):
        m = self.cg.metrics
        self.assertAlmostEqual(
            m.exterior_wall_net_area_m2 + m.opening_cut_area_m2,
            m.exterior_wall_gross_area_m2, places=9)
        # Gross is perimeter x floor height, independently computed.
        site = self.program.site
        self.assertAlmostEqual(
            m.exterior_wall_gross_area_m2,
            2 * (site.width_m + site.depth_m) * site.floor_height_m)
        # Cut area is exactly the openings' area.
        self.assertAlmostEqual(
            m.opening_cut_area_m2,
            sum(o.width_m * o.height_m
                for o in self.openings.openings), places=9)

    def test_glazing_and_door_leaf_counts_match_openings(self):
        windows = [o for o in self.openings.openings
                   if o.kind is OpeningKind.WINDOW]
        doors = [o for o in self.openings.openings
                 if o.kind is OpeningKind.DOOR]
        self.assertGreater(len(windows), 0)
        self.assertGreater(len(doors), 0)
        # Each compiles to a 6-face box under its own semantic id.
        for kind, group in (("glazing", windows),
                            ("door_leaf", doors)):
            faces = [f for f in self.cg.faces if f.kind == kind]
            self.assertEqual(len(faces), 6 * len(group), kind)
            self.assertEqual({f.semantic_id for f in faces},
                             {o.id for o in group}, kind)

    def test_material_slots_come_from_the_one_table(self):
        for face in self.cg.faces:
            self.assertIn(face.material_slot, MATERIAL_SLOTS)
        glazing = [f for f in self.cg.faces if f.kind == "glazing"]
        self.assertTrue(all(MATERIAL_SLOTS[f.material_slot] == "glass"
                            for f in glazing))
        self.assertEqual(self.cg.metrics.material_slots_used,
                         tuple(sorted({f.material_slot
                                       for f in self.cg.faces})))

    def test_face_indices_in_range_and_vertices_deduped(self):
        n = len(self.cg.vertices_cm)
        self.assertEqual(self.cg.metrics.vertex_count, n)
        for face in self.cg.faces:
            self.assertGreaterEqual(len(face.vertices), 3)
            for idx in face.vertices:
                self.assertTrue(0 <= idx < n)
        keys = [tuple(v) for v in self.cg.vertices_cm]
        self.assertEqual(len(keys), len(set(keys)))

    def test_ue_conversion_north_wall_is_negative_y(self):
        # Parti y north -> UE y south: the building extends to
        # y = -(depth + half wall) cm, x to width + half wall.
        m = self.cg.metrics
        self.assertAlmostEqual(m.bbox_min_cm[1], -1010.0)
        self.assertAlmostEqual(m.bbox_max_cm[0], 1210.0)
        self.assertAlmostEqual(m.bbox_max_cm[2], 300.0)  # flat eaves
        self.assertAlmostEqual(m.bbox_min_cm[2], -20.0)  # slab below

    def test_slab_face_normals_point_outward(self):
        slab = [f for f in self.cg.faces if f.kind == "slab"]
        self.assertEqual(len(slab), 6)
        # Slab box centre in cm: x 600, y -500, z -10.
        centre = (600.0, -500.0, -10.0)
        for face in slab:
            pts = [self.cg.vertices_cm[i] for i in face.vertices]
            fc = [sum(p[k] for p in pts) / len(pts) for k in range(3)]
            n = _normal(self.cg.vertices_cm, face)
            dot = sum(n[k] * (fc[k] - centre[k]) for k in range(3))
            self.assertGreater(dot, 0, face.semantic_id)

    def test_deterministic_and_json_serialisable(self):
        again = compile_geometry(self.program, self.plan,
                                 openings=self.openings.openings)
        self.assertEqual(self.cg.to_dict(), again.to_dict())
        json.dumps(self.cg.to_dict())

    def test_gaps_named_in_result_and_receipt(self):
        ids = {d.element_id for d in self.cg.degradations}
        # Increment 19 landed interior doors: the old blanket gap
        # is gone, replaced by the narrower swing/clearance gap.
        self.assertNotIn("compiled:interior_doors", ids)
        self.assertIn("compiled:door_swing", ids)
        self.assertIn("compiled:finishes", ids)
        self.assertEqual(self.cg.receipt.data_source, "inline")
        self.assertEqual(
            {d.element_id for d in self.cg.receipt.degradations}, ids)
        # Every slot used is bound in the receipt; validation then
        # names only genuinely unused slots (none here: trim is the
        # door leaf, glass the glazing).
        findings = validate_compile_receipt(self.cg.receipt)
        self.assertEqual(findings, [])

    def test_partitions_exist_and_are_unioned(self):
        partitions = [f for f in self.cg.faces
                       if f.kind == "partition"]
        self.assertGreater(len(partitions), 0)
        self.assertEqual(len(partitions) % 6, 0)
        ids = [f.semantic_id for f in partitions]
        # No semantic id repeats beyond its own 6 box faces: a
        # shared wall compiled twice would double-count length.
        for semantic_id in set(ids):
            self.assertEqual(ids.count(semantic_id), 6, semantic_id)
        self.assertGreater(self.cg.metrics.partition_length_m, 0)


class TestCompiledRoofs(unittest.TestCase):
    def test_roof_area_agrees_with_massing_all_forms(self):
        for program in (house(), office_two_floor()):
            plan = solve(program)
            for roof in ("flat", "gable", "hip"):
                params = MassingParams(roof=roof)
                cg = compile_geometry(program, plan,
                                      massing_params=params)
                massing = derive_massing(program, plan, params)
                self.assertAlmostEqual(
                    cg.metrics.roof_area_m2,
                    massing.metrics.roof_area_m2, places=6,
                    msg=f"{program.building_type} {roof}")
                self.assertAlmostEqual(
                    cg.metrics.bbox_max_cm[2],
                    massing.metrics.ridge_height_m * 100.0, places=4,
                    msg=f"{program.building_type} {roof} ridge")

    def test_gable_has_two_facets_two_gable_triangles(self):
        program = house()
        cg = compile_geometry(program, solve(program),
                              massing_params=MassingParams(roof="gable"))
        self.assertEqual(cg.metrics.element_counts["roof"], 2)
        self.assertEqual(cg.metrics.element_counts["gable"], 2)
        gables = [f for f in cg.faces if f.kind == "gable"]
        self.assertTrue(all(len(f.vertices) == 3 for f in gables))

    def test_hip_square_footprint_is_pyramid(self):
        from parti.ir import Program, RoomProgram, RoomUse, Site
        program = Program(
            building_type="house",
            site=Site(width_m=10.0, depth_m=10.0),
            corridor_width_m=0.0,
            rooms=[RoomProgram("living", RoomUse.LIVING, 60)])
        cg = compile_geometry(program, solve(program),
                              massing_params=MassingParams(roof="hip"))
        self.assertEqual(cg.metrics.element_counts["roof"], 4)


class TestCompiledMultiFloorAndGaps(unittest.TestCase):
    def test_office2_slabs_cut_for_stair_well(self):
        # Increment 20: the flight is modelled, so the upper slab
        # is decomposed around the core (2 boxes) instead of one
        # solid box the stair would poke through: 6 + 12 faces.
        program = office_two_floor()
        cg = compile_geometry(program, solve(program))
        self.assertEqual(cg.metrics.element_counts["slab"], 18)
        self.assertEqual(cg.metrics.stair_flight_count, 1)
        self.assertAlmostEqual(cg.metrics.slab_opening_area_m2,
                               2.4 * 5.4)
        ids = {d.element_id for d in cg.degradations}
        self.assertIn("compiled:stair_detail", ids)
        self.assertNotIn("compiled:stair", ids)
        # Openings-layer findings are carried through, not dropped.
        self.assertTrue(any(not i.startswith("compiled:")
                            for i in ids))

    def test_out_of_bounds_opening_named_and_skipped(self):
        program = house()
        plan = solve(program)
        bad = Opening(id="bad_window", kind=OpeningKind.WINDOW,
                      edge=WallEdge.SOUTH, offset_m=11.5, width_m=1.5,
                      height_m=1.5, sill_m=0.9, room_id="living")
        cg = compile_geometry(program, plan, openings=[bad])
        self.assertIn("bad_window",
                      {d.element_id for d in cg.degradations})
        self.assertNotIn("glazing", cg.metrics.element_counts)
        # Wall compiled whole: net == gross, nothing cut.
        self.assertAlmostEqual(cg.metrics.exterior_wall_net_area_m2,
                               cg.metrics.exterior_wall_gross_area_m2)
        self.assertEqual(cg.metrics.opening_cut_area_m2, 0.0)

    def test_overlapping_openings_second_named_and_skipped(self):
        program = house()
        plan = solve(program)
        first = Opening(id="w1", kind=OpeningKind.WINDOW,
                        edge=WallEdge.SOUTH, offset_m=1.0, width_m=1.8,
                        height_m=1.5, sill_m=0.9, room_id="living")
        second = Opening(id="w2", kind=OpeningKind.WINDOW,
                         edge=WallEdge.SOUTH, offset_m=2.0, width_m=1.8,
                         height_m=1.5, sill_m=0.9, room_id="living")
        cg = compile_geometry(program, plan, openings=[first, second])
        self.assertIn("w2", {d.element_id for d in cg.degradations})
        glazing_ids = {f.semantic_id for f in cg.faces
                       if f.kind == "glazing"}
        self.assertEqual(glazing_ids, {"w1"})
        self.assertAlmostEqual(cg.metrics.opening_cut_area_m2,
                               1.8 * 1.5)

    def test_empty_plan_named_not_silent(self):
        program = house()
        plan = FloorPlan(rooms=[], site=program.site)
        cg = compile_geometry(program, plan, openings=[])
        self.assertIn("compiled",
                      {d.element_id for d in cg.degradations})
        self.assertNotIn("partition", cg.metrics.element_counts)

    def test_building_plan_entry_and_unsolved_rejected(self):
        program = house()
        doc = BuildingPlan(program=program, plan=solve(program))
        cg = compile_geometry(doc)
        self.assertGreater(cg.metrics.face_count, 0)
        with self.assertRaises(ValueError):
            compile_geometry(BuildingPlan(program=program))

    def test_params_validated(self):
        with self.assertRaises(ValueError):
            compile_geometry(house(), solve(house()),
                             params=CompiledParams(wall_thickness_m=0))

    def test_schema_exported_with_version(self):
        schema = export_schemas()["compiled-geometry.schema.json"]
        self.assertEqual(schema["schema_version"], "1")
        for field_name in ("vertices_cm", "faces", "metrics",
                           "degradations", "receipt", "frame"):
            self.assertIn(field_name, schema["properties"])


if __name__ == "__main__":
    unittest.main()

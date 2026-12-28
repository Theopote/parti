"""Increment 124: deterministic facade aesthetic checks.

External claims (15-20m homogeneous facade, >=3 depth planes,
70/20/10 material share, ground floor >=1.15x) are uncalibrated:
no default thresholds, named warnings only against declared
limits, no merged score, and a 13-preset distribution as
calibration data instead of an adopted line.
"""
import unittest

from parti.aesthetic_checks import (aesthetic_checks_receipt,
                                    preset_aesthetic_distribution,
                                    style_declared_thresholds)
from parti.compiler.types import (HybridCompileMetrics,
                                  HybridCompiledScene, KitInstance,
                                  ProfileSweep, ShellFace, ShellMesh)
from parti.style import (PRESETS, StyleDNA,
                         _capability_gaps, parse_style_dna)


def _face(kind, semantic, slot, pts):
    # Test points are listed CCW seen from inside the building;
    # the compiler emits outward-wound rings, so reverse here.
    return (kind, semantic, slot, list(reversed(pts)))


def _scene(face_specs, instances=(), sweeps=()):
    vertices = []
    index = {}
    faces = []
    for kind, semantic, slot, pts in face_specs:
        ids = []
        for pt in pts:
            key = tuple(pt)
            if key not in index:
                index[key] = len(vertices)
                vertices.append(list(pt))
            ids.append(index[key])
        faces.append(ShellFace(kind, semantic, slot, ids))
    shell = ShellMesh(id="b:shell", building_id="b",
                      style_id="plain", vertices_cm=vertices,
                      faces=faces)
    return HybridCompiledScene(
        schema_version="2", frame="ue_cm:x_east,y_south,z_up",
        units="cm", scene_name="t", shells=[shell],
        sweeps=list(sweeps), instances=list(instances),
        material_palettes={},
        metrics=HybridCompileMetrics(
            building_count=1, shell_count=1,
            vertex_count=len(vertices), face_count=len(faces),
            sweep_count=len(sweeps),
            instance_count=len(instances),
            instance_counts_by_role={}, courtyard_count=0,
            styles_used=["plain"]))


def _south_wall():
    """20m south wall (normal +y at y=1000cm) with a 4m-wide,
    3m-high recessed opening whose back plane sits at y=800cm,
    plus the wall-box back face at y=970cm that must own no
    visible cells."""
    return _scene([
        _face("exterior_wall", "main:south:f0:pier_0", 1,
              [(0, 1000, 0), (800, 1000, 0), (800, 1000, 600),
               (0, 1000, 600)]),
        _face("exterior_wall", "main:south:f0:pier_1", 1,
              [(1200, 1000, 0), (2000, 1000, 0),
               (2000, 1000, 600), (1200, 1000, 600)]),
        _face("exterior_wall", "main:south:f1:head_0", 1,
              [(800, 1000, 300), (1200, 1000, 300),
               (1200, 1000, 600), (800, 1000, 600)]),
        _face("exterior_wall", "main:south:f0:loggia_back", 1,
              [(800, 800, 0), (1200, 800, 0), (1200, 800, 300),
               (800, 800, 300)]),
        # Wall-box back face, normal -y, pointing into the
        # building: excluded as interior-facing.
        _face("exterior_wall", "main:south:f0:pier_0", 1,
              [(2000, 970, 0), (0, 970, 0), (0, 970, 600),
               (2000, 970, 600)]),
        # North wall, normal -y at y=0.
        _face("exterior_wall", "main:north:f0:pier_0", 1,
              [(2000, 0, 0), (0, 0, 0), (0, 0, 600),
               (2000, 0, 600)]),
    ])


class TestMeasurements(unittest.TestCase):
    def test_run_planes_and_covered_back_face(self):
        receipt = aesthetic_checks_receipt(_south_wall())
        checks = receipt["checks"]
        # Head cell covers the opening projection: run is the
        # full 20m front plane, openings do not break it.
        self.assertEqual(
            checks["homogeneous_facade_run_m"]["value"], 20.0)
        # Front plane + recessed loggia back; the covered
        # wall-box back face is not a depth plane.
        self.assertEqual(
            checks["facade_depth_planes"]["value"], 2)
        for name, row in checks.items():
            # Increments 128/129: the hand-built scene carries
            # no tectonic kits, so uv_module_scale and
            # facade_material_count are named not measurable
            # instead of measured-only.
            expected = ("not_measurable_named"
                        if name in ("uv_module_scale",
                                    "facade_material_count")
                        else
                        "measured_only_no_threshold_declared")
            self.assertEqual(row["status"], expected, name)
        self.assertEqual(receipt["warnings"], [])
        self.assertIn("uncalibrated",
                      receipt["calibration_status"])
        self.assertIn("overall score",
                      receipt["source"]["rejected"])

    def test_material_share_counts_instances_and_sweeps(self):
        scene = _south_wall()
        scene.instances.append(KitInstance(
            id="w0", building_id="b",
            semantic_role="window_assembly",
            kit_tag="window_standard", style_id="plain",
            material_slot=2, location_cm=[1000, 900, 150],
            rotation_deg=[0, 0, 0],
            target_bounds_cm=[400, 10, 300],
            semantic_id="main:south:f0:opening_0"))
        scene.instances.append(KitInstance(
            id="d0", building_id="b",
            semantic_role="door_assembly",
            kit_tag="door_entrance", style_id="plain",
            material_slot=4, location_cm=[100, 900, 100],
            rotation_deg=[0, 0, 0],
            target_bounds_cm=[95, 12, 215],
            semantic_id="wc:interior_door_n"))
        scene.sweeps.append(ProfileSweep(
            id="c0", building_id="b", kind="cornice",
            semantic_id="main:cornice", material_slot=4,
            path_cm=[[0, 1000, 600], [2000, 1000, 600]],
            profile_2d_cm=[[0, 0], [30, 0], [30, 30], [0, 30]]))
        receipt = aesthetic_checks_receipt(scene)
        share = receipt["checks"]["facade_material_share"]
        # Visible wall: south front+loggia back 120m2 plus
        # north wall 120m2; glass instance 12m2, cornice sweep
        # 20m x 0.3m = 6m2; interior door excluded.
        self.assertAlmostEqual(
            share["value"]["primary_wall"], 240 / 258, places=3)
        self.assertAlmostEqual(
            share["value"]["glass"], 12 / 258, places=3)
        self.assertAlmostEqual(
            share["value"]["trim"], 6 / 258, places=3)
        self.assertEqual(
            share["basis"]["interior_door_instances_excluded"], 1)

    def test_ground_ratio_from_floor_tokens(self):
        scene = _scene([
            _face("exterior_wall", "main:south:f0:pier", 1,
                  [(0, 1000, 0), (1000, 1000, 0),
                   (1000, 1000, 360), (0, 1000, 360)]),
            _face("exterior_wall", "main:south:f1:pier", 1,
                  [(0, 1000, 360), (1000, 1000, 360),
                   (1000, 1000, 660), (0, 1000, 660)]),
            _face("exterior_wall", "main:south:f2:pier", 1,
                  [(0, 1000, 660), (1000, 1000, 660),
                   (1000, 1000, 960), (0, 1000, 960)]),
        ])
        receipt = aesthetic_checks_receipt(scene)
        row = receipt["checks"]["ground_floor_height_ratio"]
        self.assertAlmostEqual(row["value"], 1.2)
        self.assertEqual(
            row["basis"]["source"],
            "exterior_wall_floor_semantic_tokens")

    def test_ground_ratio_declared_and_not_measurable(self):
        receipt = aesthetic_checks_receipt(
            _south_wall(), floor_heights_m=[3.6, 3.0, 3.0])
        self.assertAlmostEqual(
            receipt["checks"]["ground_floor_height_ratio"]
            ["value"], 1.2)
        # Form-compiler style semantics carry no floor tokens.
        scene = _scene([
            _face("exterior_wall", "hall:wall_south", 1,
                  [(0, 1000, 0), (1000, 1000, 0),
                   (1000, 1000, 300), (0, 1000, 300)])])
        row = aesthetic_checks_receipt(scene)["checks"][
            "ground_floor_height_ratio"]
        self.assertEqual(row["status"], "not_measurable_named")
        self.assertIsNone(row["value"])
        with self.assertRaises(ValueError):
            aesthetic_checks_receipt(
                _south_wall(), floor_heights_m=[3.0])


class TestDeclaredThresholds(unittest.TestCase):
    def test_warnings_are_named_never_gates(self):
        receipt = aesthetic_checks_receipt(
            _south_wall(),
            thresholds={
                "max_homogeneous_run_m": 15.0,
                "min_depth_planes": 3,
                "material_share_targets": {"primary_wall": 0.7},
                "material_share_tolerance": 0.05,
                "min_ground_floor_ratio": 1.15,
            },
            floor_heights_m=[3.0, 3.0])
        checks = receipt["checks"]
        self.assertEqual(
            checks["homogeneous_facade_run_m"]["status"],
            "named_warning_over_declared_threshold")
        self.assertEqual(
            checks["facade_depth_planes"]["status"],
            "named_warning_under_declared_threshold")
        self.assertEqual(
            checks["facade_material_share"]["status"],
            "named_warning_outside_declared_targets")
        self.assertEqual(
            checks["ground_floor_height_ratio"]["status"],
            "named_warning_under_declared_threshold")
        self.assertEqual(len(receipt["warnings"]), 4)
        for warning in receipt["warnings"]:
            self.assertIn("not a gate", warning)
            self.assertIn("uncalibrated", warning)

    def test_within_declared_thresholds(self):
        receipt = aesthetic_checks_receipt(
            _south_wall(),
            thresholds={"max_homogeneous_run_m": 25.0,
                        "min_depth_planes": 2,
                        "min_ground_floor_ratio": 1.0},
            floor_heights_m=[3.0, 3.0])
        for name, row in receipt["checks"].items():
            # Increments 128/129: uv_module_scale and
            # facade_material_count are named not measurable
            # on this kit-less hand-built scene.
            if name in ("uv_module_scale",
                        "facade_material_count"):
                self.assertEqual(row["status"],
                                 "not_measurable_named")
            elif row["status"] != \
                    "measured_only_no_threshold_declared":
                self.assertEqual(row["status"],
                                 "within_declared_threshold")
        self.assertEqual(receipt["warnings"], [])

    def test_bad_thresholds_refused_by_name(self):
        for bad in ({"max_run": 15.0},
                    {"max_homogeneous_run_m": -1},
                    {"min_depth_planes": 0},
                    {"material_share_targets":
                     {"primary_wall": 0.7}},
                    {"material_share_tolerance": 0.05},
                    {"material_share_targets": {"marble": 0.7},
                     "material_share_tolerance": 0.05}):
            with self.assertRaises(ValueError, msg=str(bad)):
                aesthetic_checks_receipt(_south_wall(),
                                         thresholds=bad)

    def test_no_score_or_pass_keys_anywhere(self):
        receipt = aesthetic_checks_receipt(_south_wall())

        def keys(node):
            if isinstance(node, dict):
                for key, value in node.items():
                    yield key
                    yield from keys(value)
            elif isinstance(node, list):
                for value in node:
                    yield from keys(value)

        banned = {"score", "overall_score", "passed", "pass",
                  "fail", "grade", "deduction"}
        self.assertFalse(banned & set(keys(receipt)))

    def test_malformed_scene_refused(self):
        with self.assertRaises(ValueError):
            aesthetic_checks_receipt(object())
        scene = _scene([])
        receipt = aesthetic_checks_receipt(scene)
        self.assertEqual(
            receipt["checks"]["homogeneous_facade_run_m"]
            ["status"], "not_measurable_named")


class TestPresetDistribution(unittest.TestCase):
    def test_thirteen_presets_measured_no_line_set(self):
        dist = preset_aesthetic_distribution()
        self.assertEqual(sorted(dist["presets"]), sorted(PRESETS))
        self.assertEqual(len(dist["presets"]), 13)
        summary = dist["summary"]
        # Observed on the declared baseline (14m bar, two 3.0m
        # floors): run saturates at facade length and the
        # ground-floor ratio is style-invariant; depth planes
        # and material share are the style-varying measures.
        self.assertEqual(
            summary["homogeneous_facade_run_m"]["median"], 14.0)
        self.assertEqual(
            summary["ground_floor_height_ratio"]["median"], 1.0)
        self.assertEqual(
            summary["facade_depth_planes"]["max"], 3)
        self.assertEqual(
            dist["presets"]["mediterranean_villa"]
            ["facade_depth_planes"], 3)
        wall = summary["facade_material_share_by_slot"][
            "primary_wall"]
        self.assertLess(wall["min"], 0.7)
        self.assertGreater(wall["max"], 0.7)
        findings = " ".join(dist["calibration_findings"])
        self.assertIn("saturates", findings)
        self.assertIn("cannot calibrate", findings)
        self.assertIn("no_line_set", dist["calibration_status"])


class TestFacadeClosure(unittest.TestCase):
    """Increment 126: coping/base existence (MISSING_CLOSURE)."""

    def _closure_scene(self, extra_faces=(), sweeps=()):
        return _scene([
            _face("exterior_wall", "main:south:f0:pier_0", 1,
                  [(0, 1000, 0), (2000, 1000, 0),
                   (2000, 1000, 600), (0, 1000, 600)]),
            _face("exterior_wall", "main:north:f0:pier_0", 1,
                  [(2000, 0, 0), (0, 0, 0), (0, 0, 600),
                   (2000, 0, 600)]),
            *extra_faces], sweeps=sweeps)

    def test_absent_named_without_requirement_no_warning(self):
        receipt = aesthetic_checks_receipt(self._closure_scene())
        row = receipt["checks"]["facade_closure"]
        self.assertEqual(
            row["status"],
            "measured_only_no_threshold_declared")
        self.assertEqual(row["value"], {
            "buildings_measured": 1, "with_top_closure": 0,
            "with_base_closure": 0})
        building = row["basis"]["buildings"][0]
        self.assertEqual(building["top_closure"], "absent_named")
        self.assertEqual(building["base_closure"], "absent_named")
        self.assertEqual(receipt["warnings"], [])
        self.assertEqual(row["penalty_code"], "MISSING_CLOSURE")
        self.assertEqual(row["layer"], "L2")

    def test_cornice_and_plinth_count_roof_does_not(self):
        scene = self._closure_scene(
            extra_faces=[
                _face("plinth", "main:plinth", 0,
                      [(0, 1010, 0), (2000, 1010, 0),
                       (2000, 1010, 60), (0, 1010, 60)]),
                _face("roof", "main:roof_s_0", 3,
                      [(0, 1000, 600), (2000, 1000, 600),
                       (2000, 500, 800), (0, 500, 800)]),
            ],
            sweeps=[ProfileSweep(
                id="b:main:eave_line", building_id="b",
                kind="cornice", semantic_id="main:eave_line",
                material_slot=4,
                path_cm=[[0, 1000, 600], [2000, 1000, 600]],
                profile_2d_cm=[[0, 0], [20, 0], [20, 30]],
                closed_path=False)])
        receipt = aesthetic_checks_receipt(scene, thresholds={
            "require_top_closure": True,
            "require_base_closure": True})
        row = receipt["checks"]["facade_closure"]
        self.assertEqual(row["status"],
                         "within_declared_threshold")
        self.assertEqual(row["value"]["with_top_closure"], 1)
        self.assertEqual(row["value"]["with_base_closure"], 1)
        building = row["basis"]["buildings"][0]
        self.assertTrue(
            building["roof_form_present_not_coping_evidence"])

    def test_roof_alone_is_not_top_closure_and_warns(self):
        scene = self._closure_scene(extra_faces=[
            _face("roof", "main:roof_s_0", 3,
                  [(0, 1000, 600), (2000, 1000, 600),
                   (2000, 500, 800), (0, 500, 800)])])
        receipt = aesthetic_checks_receipt(
            scene, thresholds={"require_top_closure": True})
        row = receipt["checks"]["facade_closure"]
        self.assertEqual(
            row["status"],
            "named_warning_missing_declared_closure")
        self.assertIn("top closure missing",
                      receipt["warnings"][0])

    def test_misplaced_cornice_named_not_counted(self):
        scene = self._closure_scene(sweeps=[ProfileSweep(
            id="b:main:low", building_id="b", kind="cornice",
            semantic_id="main:low", material_slot=4,
            path_cm=[[0, 1000, 50], [2000, 1000, 50]],
            profile_2d_cm=[[0, 0], [20, 0], [20, 30]],
            closed_path=False)])
        row = aesthetic_checks_receipt(
            scene)["checks"]["facade_closure"]
        self.assertEqual(row["value"]["with_top_closure"], 0)
        misplaced = row["basis"]["buildings"][0][
            "misplaced_evidence_not_counted"]
        self.assertEqual(misplaced[0]["kind"], "cornice")

    def test_requirement_must_be_true_when_declared(self):
        with self.assertRaises(ValueError):
            aesthetic_checks_receipt(
                self._closure_scene(),
                thresholds={"require_base_closure": False})

    def test_distribution_names_plinthless_presets(self):
        dist = preset_aesthetic_distribution()
        for sid in ("ando_concrete", "high_tech", "plain"):
            self.assertEqual(
                dist["presets"][sid]["facade_closure"]
                ["with_base_closure"], 0, sid)
        self.assertEqual(
            dist["presets"]["classical"]["facade_closure"]
            ["with_base_closure"], 1)
        for row in dist["presets"].values():
            self.assertEqual(
                row["facade_closure"]["with_top_closure"], 1)
        findings = " ".join(dist["calibration_findings"])
        self.assertIn("base closure present for 10/13", findings)

def _door(width_cm=120, loc=(1000, 990, 0), tag="door_entrance",
          semantic="main:south:f0:opening_2", role="door_assembly"):
    return KitInstance(
        id="b:door", building_id="b", semantic_role=role,
        kit_tag=tag, style_id="plain", material_slot=4,
        location_cm=list(loc), rotation_deg=[0, 0, 0],
        target_bounds_cm=[width_cm, 25, 220],
        semantic_id=semantic)


def _window(width_cm, x):
    return KitInstance(
        id=f"b:win{x}", building_id="b",
        semantic_role="window_assembly",
        kit_tag="window_standard", style_id="plain",
        material_slot=2, location_cm=[x, 990, 150],
        rotation_deg=[0, 0, 0],
        target_bounds_cm=[width_cm, 10, 180],
        semantic_id=f"main:south:f0:opening_{x}")


class TestEntryReadability(unittest.TestCase):
    """Increment 127: entry cue existence, WEAK_ENTRY."""

    def test_cueless_door_named_no_warning_without_requirement(
            self):
        scene = _south_wall()
        scene.instances += [_door(90), _window(120, 300),
                            _window(120, 1700)]
        row = aesthetic_checks_receipt(scene)["checks"][
            "entry_readability"]
        self.assertEqual(row["status"],
                         "measured_only_no_threshold_declared")
        self.assertEqual(row["value"]["entrances_measured"], 1)
        self.assertEqual(row["value"]["entrances_with_any_cue"],
                         0)
        self.assertEqual(row["layer"], "L4")
        self.assertEqual(row["penalty_code"], "WEAK_ENTRY")
        self.assertIn("not measured",
                      row["basis"]["not_seen_named"])

    def test_cues_measured_categories_listed_not_summed(self):
        scene = _south_wall()
        scene.instances += [
            _door(150, loc=(1000, 800, 0)),  # recessed loggia
            _window(90, 300), _window(90, 1700),
            KitInstance(
                id="b:light", building_id="b",
                semantic_role="accent_light",
                kit_tag="light_entrance", style_id="plain",
                material_slot=4, location_cm=[1000, 900, 260],
                rotation_deg=[0, 0, 0],
                target_bounds_cm=[20, 10, 20],
                semantic_id="main:light:entrance"),
        ]
        scene.sweeps.append(ProfileSweep(
            id="b:trim", building_id="b", kind="window_trim",
            semantic_id="main:south:f0:opening_2",
            material_slot=4,
            path_cm=[[930, 990, 230], [1070, 990, 230]],
            profile_2d_cm=[[0, 0], [10, 0], [10, 8], [0, 8]],
            closed_path=False))
        row = aesthetic_checks_receipt(scene)["checks"][
            "entry_readability"]
        cues = row["basis"]["entrances"][0][
            "cue_categories_present"]
        self.assertEqual(
            cues, ["door_surround_trim", "entrance_light",
                   "recessed_entry",
                   "wider_than_median_window"])
        self.assertEqual(row["value"]["entrances_with_any_cue"],
                         1)

    def test_interior_door_never_counts_as_entrance(self):
        scene = _south_wall()
        scene.instances.append(_door(
            150, tag="door_interior",
            semantic="reception:interior_door_n"))
        row = aesthetic_checks_receipt(scene)["checks"][
            "entry_readability"]
        self.assertEqual(row["value"]["entrances_measured"], 0)
        self.assertEqual(
            row["basis"][
                "buildings_without_entrance_door_named"], ["b"])

    def test_requirement_warns_by_name_and_must_be_true(self):
        scene = _south_wall()
        scene.instances += [_door(90), _window(120, 300)]
        receipt = aesthetic_checks_receipt(
            scene, thresholds={"require_entry_cue": True})
        row = receipt["checks"]["entry_readability"]
        self.assertEqual(
            row["status"],
            "named_warning_missing_declared_entry_cue")
        self.assertIn("b:door", row["warning"])
        self.assertIn("not a gate", row["warning"])
        with self.assertRaises(ValueError):
            aesthetic_checks_receipt(
                scene, thresholds={"require_entry_cue": False})

    def test_no_windows_names_width_cue_not_measurable(self):
        scene = _south_wall()
        scene.instances.append(_door(150))
        row = aesthetic_checks_receipt(scene)["checks"][
            "entry_readability"]
        notes = row["basis"]["entrances"][0]["notes"]
        self.assertIn("not_measurable_named",
                      notes["wider_than_median_window"])

    def test_distribution_names_cueless_presets(self):
        dist = preset_aesthetic_distribution()
        for sid in ("ando_concrete", "nordic_timber", "plain"):
            self.assertEqual(
                dist["presets"][sid]["entry_readability"]
                ["entrances_with_any_cue"], 0, sid)
        self.assertEqual(
            dist["presets"]["kyoto_machiya"]
            ["entry_readability"]["entrances_with_any_cue"], 1)
        findings = " ".join(dist["calibration_findings"])
        self.assertIn("no named cue", findings)
        self.assertIn("ando_concrete", findings)


def _kit(bindings):
    return {"kit_id": "tectonic_t", "style_id": "t",
            "bindings": bindings, "degradations": []}


def _binding(slot_name, semantic, tile, source="preset_palette",
             transparent=False):
    return {"slot_name": slot_name, "semantic": semantic,
            "triplanar_tile_m": tile, "source": source,
            "transparent": transparent}


class TestUvModuleScale(unittest.TestCase):
    """Increment 128: declared tile module check, UV_SCALE."""

    def test_no_kits_named_not_measurable(self):
        row = aesthetic_checks_receipt(_south_wall())["checks"][
            "uv_module_scale"]
        self.assertEqual(row["status"], "not_measurable_named")
        self.assertIsNone(row["value"])
        self.assertEqual(row["layer"], "L3")
        self.assertEqual(row["penalty_code"], "UV_SCALE")
        self.assertIn("no tectonic_kits", row["basis"]["reason"])

    def test_modules_measured_inconsistency_named(self):
        scene = _south_wall()
        scene.tectonic_kits = {
            "a": _kit([_binding("primary_wall", "limestone", 2.0),
                       _binding("trim", "limestone", 1.2),
                       _binding("glass", "glass", 3.0,
                                source="kit_glass",
                                transparent=True),
                       _binding("accent", "mystery", 2.0,
                                source="unknown_semantic_"
                                       "fallback")]),
        }
        row = aesthetic_checks_receipt(scene)["checks"][
            "uv_module_scale"]
        self.assertEqual(row["status"],
                         "measured_only_no_threshold_declared")
        value = row["value"]
        self.assertEqual(value["bindings_measured"], 2)
        self.assertEqual(value["tile_m_min"], 1.2)
        self.assertEqual(value["tile_m_max"], 2.0)
        self.assertEqual(value["inconsistent_semantics_named"],
                         ["limestone"])
        self.assertEqual(value["fallback_bindings_named"],
                         ["a:accent/mystery"])
        self.assertEqual(value["transparent_bindings_excluded"],
                         1)
        self.assertIn("not rendered texel density",
                      row["basis"]
                      ["declared_not_applied_named"])

    def test_declared_range_warns_by_name_only(self):
        scene = _south_wall()
        scene.tectonic_kits = {"a": _kit([
            _binding("primary_wall", "render_white", 3.0),
            _binding("trim", "oak", 1.8)])}
        receipt = aesthetic_checks_receipt(
            scene, thresholds={"uv_tile_range_m": [1.0, 2.0]})
        row = receipt["checks"]["uv_module_scale"]
        self.assertEqual(
            row["status"],
            "named_warning_outside_declared_uv_tile_range")
        self.assertIn("a:primary_wall/render_white 3.00m",
                      row["warning"])
        self.assertIn("not a gate", row["warning"])
        ok = aesthetic_checks_receipt(
            scene, thresholds={"uv_tile_range_m": [1.0, 3.0]})
        self.assertEqual(ok["checks"]["uv_module_scale"]
                         ["status"], "within_declared_threshold")

    def test_bad_range_and_bad_kit_named_errors(self):
        scene = _south_wall()
        for bad in ([2.0, 1.0], [0, 2.0], [1.0], "wide",
                    [1.0, float("inf")]):
            with self.assertRaises(ValueError, msg=repr(bad)):
                aesthetic_checks_receipt(
                    scene, thresholds={"uv_tile_range_m": bad})
        scene.tectonic_kits = {"a": _kit([
            _binding("primary_wall", "oak", -1.0)])}
        with self.assertRaises(ValueError) as ctx:
            aesthetic_checks_receipt(scene)
        self.assertIn("primary_wall/oak", str(ctx.exception))
        scene.tectonic_kits = {"a": {"bindings": "nope"}}
        with self.assertRaises(ValueError):
            aesthetic_checks_receipt(scene)

    def test_range_declared_but_unmeasurable_named(self):
        row = aesthetic_checks_receipt(
            _south_wall(),
            thresholds={"uv_tile_range_m": [1.0, 2.0]}
        )["checks"]["uv_module_scale"]
        self.assertEqual(row["status"], "not_measurable_named")
        self.assertIn("could not be applied",
                      row["basis"]
                      ["declared_range_not_applied_named"])

    def test_distribution_reports_declared_tiles(self):
        dist = preset_aesthetic_distribution()
        for sid, row in dist["presets"].items():
            uv = row["uv_module_scale"]
            self.assertIsNotNone(uv, sid)
            self.assertEqual(
                uv["inconsistent_semantics_named"], [], sid)
            self.assertGreaterEqual(uv["tile_m_min"], 0.9, sid)
            self.assertLessEqual(uv["tile_m_max"], 3.0, sid)
        self.assertEqual(
            dist["presets"]["islamic_courtyard"]
            ["uv_module_scale"]["tile_m_min"], 0.9)
        findings = " ".join(dist["calibration_findings"])
        self.assertIn("declared UV tile modules", findings)
        self.assertIn("no preset binds one semantic", findings)


class TestDeclaredStyleIntent(unittest.TestCase):
    """Increment 129: StyleDNA max_materials/preferred_entry_cue."""

    def _kit_scene(self):
        scene = _south_wall()
        scene.tectonic_kits = {"a": _kit([
            _binding("primary_wall", "limestone", 2.0),
            _binding("trim", "limestone", 2.0),
            _binding("glass", "glass", 3.0, source="kit_glass",
                     transparent=True),
            _binding("accent", "mystery", 2.0,
                     source="unknown_semantic_fallback")])}
        return scene

    def test_count_distinct_glass_counted_fallback_excluded(self):
        row = aesthetic_checks_receipt(self._kit_scene())[
            "checks"]["facade_material_count"]
        self.assertEqual(row["status"],
                         "measured_only_no_threshold_declared")
        self.assertEqual(row["layer"], "L3")
        self.assertEqual(row["penalty_code"], "MATERIAL_OVERLOAD")
        self.assertEqual(
            row["value"]["distinct_semantic_materials"], 2)
        self.assertEqual(row["value"]["semantics"],
                         ["glass", "limestone"])
        self.assertEqual(row["value"]["transparent_semantics"],
                         ["glass"])
        self.assertEqual(row["value"]["fallback_bindings_named"],
                         ["a:accent/mystery"])
        self.assertIn("not visible area",
                      row["basis"]["counted_not_seen_named"])

    def test_max_materials_warns_by_name_only(self):
        scene = self._kit_scene()
        row = aesthetic_checks_receipt(
            scene, thresholds={"max_materials": 1})["checks"][
                "facade_material_count"]
        self.assertEqual(
            row["status"],
            "named_warning_over_declared_max_materials")
        self.assertIn("not a gate", row["warning"])
        self.assertIn("does not prune", row["warning"])
        ok = aesthetic_checks_receipt(
            scene, thresholds={"max_materials": 2})["checks"][
                "facade_material_count"]
        self.assertEqual(ok["status"],
                         "within_declared_threshold")
        for bad in (0, -1, 1.5, True, "2"):
            with self.assertRaises(ValueError, msg=repr(bad)):
                aesthetic_checks_receipt(
                    scene, thresholds={"max_materials": bad})

    def test_declared_max_unmeasurable_named(self):
        row = aesthetic_checks_receipt(
            _south_wall(), thresholds={"max_materials": 3})[
                "checks"]["facade_material_count"]
        self.assertEqual(row["status"], "not_measurable_named")
        self.assertIn("could not be applied",
                      row["basis"]
                      ["declared_max_not_applied_named"])

    def test_preferred_entry_cue_absent_and_present(self):
        scene = _south_wall()
        scene.instances += [_door(90), _window(120, 300)]
        row = aesthetic_checks_receipt(
            scene, thresholds={
                "preferred_entry_cue": "canopy_or_porch"})[
                    "checks"]["entry_readability"]
        self.assertEqual(
            row["status"],
            "named_warning_missing_declared_entry_cue")
        self.assertIn("canopy_or_porch", row["warning"])
        self.assertIn("does not build", row["warning"])
        scene2 = _south_wall()
        scene2.instances += [_door(150), _window(90, 300)]
        ok = aesthetic_checks_receipt(
            scene2, thresholds={
                "preferred_entry_cue":
                    "wider_than_median_window"})["checks"][
                        "entry_readability"]
        self.assertEqual(ok["status"],
                         "within_declared_threshold")
        with self.assertRaises(ValueError):
            aesthetic_checks_receipt(
                scene, thresholds={
                    "preferred_entry_cue": "red_door"})

    def test_style_declaration_round_trip_and_gaps(self):
        dna = parse_style_dna({
            "id": "t", "name": "T", "max_materials": 4,
            "preferred_entry_cue": "recessed_entry"})
        declared = style_declared_thresholds(dna)
        self.assertEqual(declared["thresholds"], {
            "max_materials": 4,
            "preferred_entry_cue": "recessed_entry"})
        self.assertEqual(declared["unset_named"], [])
        gaps = " ".join(g.detail for g in
                        _capability_gaps(None, dna))
        self.assertIn("does not prune", gaps)
        self.assertIn("does not generate", gaps)
        nested = parse_style_dna({
            "style_id": "n", "meta": {"name": "N"},
            "5_material_and_weathering": {"max_materials": 3},
            "6_lighting_and_atmosphere": {
                "preferred_entry_cue": "entrance_light"}})
        self.assertEqual(nested.max_materials, 3)
        self.assertEqual(nested.preferred_entry_cue,
                         "entrance_light")
        unset = style_declared_thresholds(PRESETS["plain"])
        self.assertEqual(unset["thresholds"], {})
        self.assertEqual(unset["unset_named"],
                         ["max_materials",
                          "preferred_entry_cue"])
        for bad in ({"max_materials": 21},
                    {"max_materials": True},
                    {"preferred_entry_cue": "red_door"}):
            with self.assertRaises(ValueError, msg=repr(bad)):
                parse_style_dna({"id": "t", "name": "T", **bad})
        self.assertEqual(
            StyleDNA(id="t", name="T").max_materials, 0)

    def test_distribution_counts_and_unset_named_gap(self):
        dist = preset_aesthetic_distribution()
        counts = {}
        for sid, row in dist["presets"].items():
            count = row["facade_material_count"]
            self.assertIsNotNone(count, sid)
            counts[sid] = count["distinct_semantic_materials"]
            self.assertEqual(
                row["style_declarations"]["unset_named"],
                ["max_materials", "preferred_entry_cue"], sid)
        self.assertEqual(min(counts.values()), 4)
        self.assertEqual(max(counts.values()), 5)
        findings = " ".join(dist["calibration_findings"])
        self.assertIn("distinct semantic materials", findings)
        self.assertIn("unset (named gap", findings)
        self.assertIn("13/13", findings)



if __name__ == "__main__":
    unittest.main()

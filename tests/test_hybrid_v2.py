"""Tests for Parti v2 architecture: Typologies, Masterplan, 3-Channel
Hybrid Compiler, Global Styles, and Local HTTP Backend Server."""
import json
import math
import unittest
import urllib.error
import urllib.request
from dataclasses import replace

from parti.examples import cafe, house, office, office_two_floor
from parti.hybrid_compiler import (HYBRID_SCHEMA_VERSION,
                                   compile_masterplan_hybrid,
                                   compile_typology_hybrid)
from parti.ir import Degradation, FloorPlan, PlacedRoom, RoomUse
from parti.masterplan import (MASTERPLAN_LAYOUTS, BuildingSlot,
                              MasterplanMetrics, MasterplanResult,
                              MasterplanSpec, TerrainGrid, solve_masterplan)
from parti.server import PartiLocalServer
from parti.structure import StructureParams
from parti.style import PRESETS
from parti.typology import (TYPOLOGIES, MassingVolume, solve_typology,
                            typology_candidates)


class TestTypologies(unittest.TestCase):
    def test_all_typologies_solve_deterministically(self):
        prog = house()
        for typ in TYPOLOGIES:
            p1 = solve_typology(prog, typology=typ, seed=0)
            p2 = solve_typology(prog, typology=typ, seed=0)
            self.assertEqual(p1.metrics, p2.metrics, typ)
            self.assertGreater(p1.metrics.footprint_area_m2, 0.0)
            self.assertGreater(len(p1.floor_plan.rooms), 0)

    def test_o_courtyard_produces_polygon_with_hole(self):
        tp = solve_typology(office_two_floor(), typology="o_courtyard",
                            structure_params=StructureParams(target_bay_m=3.6))
        self.assertEqual(len(tp.volumes), 4)
        self.assertEqual(len(tp.courtyards), 1)
        self.assertEqual(len(tp.footprint.holes_m), 1)
        self.assertGreater(tp.metrics.courtyard_area_m2, 0.0)
        self.assertGreater(tp.metrics.grid_aligned_walls, 0)

    def test_typology_candidates_differ_structurally(self):
        cands = typology_candidates(house(), ("bar", "l_wing", "u_courtyard"))
        self.assertEqual([c.typology for c in cands],
                         ["bar", "l_wing", "u_courtyard"])
        self.assertEqual(cands[0].metrics.courtyard_count, 0)
        self.assertEqual(cands[1].metrics.courtyard_count, 1)
        self.assertEqual(cands[2].metrics.volume_count, 3)


class TestMasterplan(unittest.TestCase):
    def test_all_masterplan_layouts(self):
        for layout in MASTERPLAN_LAYOUTS:
            spec = MasterplanSpec(
                name=f"test_{layout}",
                layout=layout,
                site_width_m=48.0,
                site_depth_m=42.0,
                style_family="neo_chinese",
                building_programs=[
                    ("Main", office_two_floor(), "u_courtyard", "neo_chinese"),
                    ("West", house(), "l_wing", "neo_chinese"),
                    ("East", cafe(), "bar", "kyoto_machiya"),
                ],
            )
            mp = solve_masterplan(spec, seed=0)
            self.assertGreater(mp.metrics.building_count, 0)
            self.assertGreater(mp.metrics.public_space_area_m2, 0.0)
            self.assertGreater(mp.metrics.far, 0.0)

    def test_hillside_terrain_generates_auto_plinth_and_names_steep_drop(self):
        terrain = TerrainGrid(
            cell_size_m=20.0,
            heights_m=(
                (0.0, 0.0, 0.0),
                (3.0, 3.0, 3.0),
                (6.0, 6.0, 6.0),
            ),
        )
        spec = MasterplanSpec(
            name="hillside_test",
            layout="hillside_cluster",
            site_width_m=40.0,
            site_depth_m=40.0,
            terrain=terrain,
            building_programs=[
                ("Lower Villa", house(), "l_wing", "mediterranean_villa"),
                ("Upper Villa", house(), "stepped_terrace", "mediterranean_villa"),
            ],
        )
        mp = solve_masterplan(spec)
        self.assertGreater(mp.metrics.max_plinth_height_m, 0.5)
        self.assertGreater(mp.buildings[1].base_elevation_m,
                           mp.buildings[0].base_elevation_m)


class TestHybridCompilerAndGlobalStyles(unittest.TestCase):
    def test_four_distinct_global_styles_compile_tectonic_channels(self):
        tp = solve_typology(house(), typology="u_courtyard", seed=0)

        # 1. Neo-Chinese: curved roof, columns, dougong/chiwen ornaments, louvers, cornice, eave brackets, courtyard pool
        s_cn = compile_typology_hybrid(tp, PRESETS["neo_chinese"])
        self.assertEqual(s_cn.schema_version, HYBRID_SCHEMA_VERSION)
        self.assertGreater(s_cn.metrics.sweep_count, 0)
        self.assertIn("column", s_cn.metrics.instance_counts_by_role)
        self.assertIn("ornament_node", s_cn.metrics.instance_counts_by_role)
        # Increment 75: token louver instance replaced by real
        # lattice slat sweeps at the declared spacing.
        self.assertTrue(any(sw.kind == "lattice_screen"
                            for sw in s_cn.sweeps))
        # Increment 76: token eave-bracket instance replaced by
        # layered bracket member sweeps (abstracted dougong).
        self.assertTrue(any(sw.kind == "eave_bracket"
                            for sw in s_cn.sweeps))
        self.assertNotIn("eave_bracket",
                         s_cn.metrics.instance_counts_by_role)
        self.assertTrue(any(f.kind == "courtyard_water" for f in s_cn.shells[0].faces))
        self.assertTrue(any("xieshan_gable_" in f.semantic_id for f in s_cn.shells[0].faces))

        # Multi-storey Mediterranean emits recessed loggia
        # railings (increment 68: loggia_depth_m replaces the
        # protruding balcony for this preset, not stacked).
        tp2 = solve_typology(office_two_floor(), typology="u_courtyard", seed=0)
        s_2f = compile_typology_hybrid(tp2, PRESETS["mediterranean_villa"])
        self.assertIn("loggia_railing", s_2f.metrics.instance_counts_by_role)
        self.assertNotIn("balcony_railing", s_2f.metrics.instance_counts_by_role)

        # 2. Mediterranean: arched window trims + masonry arch spandrels, hip roof, loggia recess (inc.68, replaces gallery), plinth
        s_med = compile_typology_hybrid(tp, PRESETS["mediterranean_villa"])
        self.assertTrue(any(i.kit_tag == "window_arched" for i in s_med.instances))
        self.assertTrue(any(sw.kind == "window_trim" for sw in s_med.sweeps))
        self.assertTrue(any("arch_sp_" in f.semantic_id for f in s_med.shells[0].faces))
        self.assertTrue(any("loggia_floor" in f.semantic_id for f in s_med.shells[0].faces))
        self.assertFalse(any("gallery_deck" in f.semantic_id for f in s_med.shells[0].faces))

        # 3. Ando Concrete: flat roof parapets, ribbon windows, modular panel joint sweeps
        s_ando = compile_typology_hybrid(tp, PRESETS["ando_concrete"])
        self.assertTrue(any(f.kind == "parapet" for f in s_ando.shells[0].faces))
        self.assertTrue(any(i.kit_tag == "window_ribbon" for i in s_ando.instances))
        self.assertTrue(any(sw.kind == "panel_joint" for sw in s_ando.sweeps))

        # 4. Kyoto Machiya: square timber columns, vertical louvers, gable roof, engawa gallery
        s_jp = compile_typology_hybrid(tp, PRESETS["kyoto_machiya"])
        self.assertTrue(any(i.kit_tag == "column_square" for i in s_jp.instances))
        # Increment 75: koshi slats are sweeps, not a kit token.
        self.assertTrue(any(sw.kind == "lattice_screen"
                            for sw in s_jp.sweeps))
        self.assertTrue(any("gallery_deck" in f.semantic_id for f in s_jp.shells[0].faces))

    def test_masterplan_hybrid_compilation(self):
        spec = MasterplanSpec(
            name="campus_demo",
            layout="courtyard_complex",
            site_width_m=48.0,
            site_depth_m=42.0,
            style_family="neo_chinese",
            building_programs=[
                ("Main Hall", office_two_floor(), "u_courtyard", "neo_chinese"),
                ("Pavilion", house(), "l_wing", "kyoto_machiya"),
            ],
        )
        mp = solve_masterplan(spec)
        scene = compile_masterplan_hybrid(mp)
        self.assertEqual(scene.metrics.building_count, 2)
        self.assertEqual(scene.metrics.shell_count, 3)  # site plaza + 2 buildings
        self.assertEqual(scene.metrics.styles_used, ["kyoto_machiya", "neo_chinese"])


class TestLocalHttpServer(unittest.TestCase):
    def setUp(self):
        self.server = PartiLocalServer(host="127.0.0.1", port=0)
        self.server.start_background()
        self.base = f"http://127.0.0.1:{self.server.port}"

    def tearDown(self):
        self.server.stop()

    def _req(self, path: str, body=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            self.base + path,
            data=data,
            headers={"Content-Type": "application/json"} if data else {},
            method="POST" if data is not None else "GET",
        )
        # /v1/masterplan alone takes ~5s on a CPU-throttled VM;
        # the client timeout is infrastructure, not a perf assertion.
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_health_presets_compile_candidates_masterplan(self):
        code, health = self._req("/health")
        self.assertEqual(code, 200)
        self.assertEqual(health["status"], "ok")
        self.assertIn("neo_chinese", health["presets"])

        code, compiled = self._req("/v1/compile", {
            "example": "house", "typology": "u_courtyard", "style_id": "neo_chinese",
        })
        self.assertEqual(code, 200)
        self.assertEqual(compiled["scene"]["schema_version"], HYBRID_SCHEMA_VERSION)
        self.assertGreater(compiled["scene"]["metrics"]["instance_count"], 10)

        code, cands = self._req("/v1/candidates", {"example": "house"})
        self.assertEqual(code, 200)
        self.assertEqual(len(cands["candidates"]), 3)

        code, mp = self._req("/v1/masterplan", {
            "layout": "courtyard_complex", "style_family": "mediterranean_villa",
        })
        self.assertEqual(code, 200)
        self.assertEqual(mp["scene"]["metrics"]["building_count"], 4)

    def test_architect_design_brief_lock_and_rollback(self):
        # 1. Design from Chinese natural-language brief
        code, d1 = self._req("/v1/design", {
            "session_id": "s1",
            "prompt": "24x20米南向新中式两层合院别墅",
        })
        self.assertEqual(code, 200)
        self.assertEqual(d1["version"], 1)
        self.assertEqual(d1["decision"]["source"], "rule_planner")
        self.assertEqual(d1["decision"]["style_id"], "neo_chinese")
        self.assertEqual(d1["decision"]["typology"], "u_courtyard")
        self.assertEqual(d1["decision"]["max_floors"], 2)

        # 2. Lock style_id to neo_chinese, then ask for Mediterranean -> lock MUST win and report notice
        code, lk = self._req("/v1/session/lock", {
            "session_id": "s1",
            "element_id": "style_id",
            "kind": "style",
            "pinned_value": "neo_chinese",
            "reason": "architect pinned East Asian tectonic language",
        })
        self.assertEqual(code, 200)

        code, d2 = self._req("/v1/design", {
            "session_id": "s1",
            "prompt": "改成地中海四合院",
        })
        self.assertEqual(code, 200)
        self.assertEqual(d2["version"], 2)
        self.assertEqual(d2["decision"]["style_id"], "neo_chinese")
        self.assertEqual(d2["decision"]["typology"], "o_courtyard")
        self.assertTrue(len(d2["decision"]["lock_notices"]) >= 1)

        # 3. Rollback to version 1
        code, rb = self._req("/v1/session/rollback", {
            "session_id": "s1",
            "version": 1,
        })
        self.assertEqual(code, 200)
        self.assertEqual(rb["decision"]["typology"], "u_courtyard")

        # 4. 2D Architectural Plan SVG endpoint
        with urllib.request.urlopen(self.base + "/v1/plan.svg?example=house&typology=u_courtyard&style_id=neo_chinese", timeout=30) as resp:
            self.assertEqual(resp.status, 200)
            svg_text = resp.read().decode("utf-8")
            self.assertIn("<svg", svg_text)
            self.assertIn("u_courtyard", svg_text)
            self.assertIn("neo_chinese", svg_text)

    def test_llm_settings_masking_and_endpoint_binding(self):
        # Set OpenAI-compatible key -> never echoed back in full
        code, res = self._req("/v1/settings/llm", {
            "provider": "openai_compatible",
            "base_url": "https://api.example.com/v1",
            "model": "gpt-4o-mini",
            "api_key": "sk-secret-test-9876",
        })
        self.assertEqual(code, 200)
        self.assertTrue(res["llm"]["configured"])
        self.assertEqual(res["llm"]["api_key_masked"], "sk-...9876")
        self.assertNotIn("sk-secret-test-9876", json.dumps(res))

        # Named provider rejects custom third-party URL (422)
        try:
            self._req("/v1/settings/llm", {
                "provider": "gemini",
                "base_url": "https://evil.example.com/v1",
                "api_key": "AIza-fake",
            })
            self.fail("Expected HTTP 422 for named provider custom URL")
        except urllib.error.HTTPError as err:
            self.assertEqual(err.code, 422)

        # Auto-detect provider from key prefix (AIza -> gemini, sk-ant- -> anthropic)
        code, auto_g = self._req("/v1/settings/llm", {
            "provider": "auto",
            "api_key": "AIzaSyTestAutoDetect1234",
        })
        self.assertEqual(code, 200)
        self.assertEqual(auto_g["llm"]["provider"], "gemini")
        self.assertEqual(auto_g["llm"]["model"], "gemini-3.5-flash-lite")

        code, auto_ds = self._req("/v1/settings/llm", {
            "provider": "deepseek",
            "api_key": "sk-deepseek-test-5678",
        })
        self.assertEqual(code, 200)
        self.assertEqual(auto_ds["llm"]["provider"], "deepseek")
        self.assertEqual(auto_ds["llm"]["model"], "deepseek-chat")

        # Clear key cleanly
        code, cleared = self._req("/v1/settings/llm", {"clear": True})
        self.assertEqual(code, 200)
        self.assertFalse(cleared["llm"]["configured"])
        self.assertEqual(cleared["llm"]["api_key_masked"], "")

    def test_plot_polygon_and_visual_critique_gate(self):
        # 1. Trapezoid site with inward setbacks -> rotated buildable envelope
        code, env_res = self._req("/v1/site/polygon", {
            "vertices_m": [[0, 0], [26, 0], [22, 20], [2, 20]],
            "street_edge_indices": [0],
            "setbacks_m": [3.0, 2.0, 2.0, 2.0],
        })
        self.assertEqual(code, 200)
        env = env_res["envelope"]
        self.assertGreater(env["setback_area_m2"], 200.0)
        self.assertGreater(env["buildable_width_m"], 10.0)
        self.assertGreater(env["buildable_depth_m"], 10.0)

        # 2. Itemized 5-dimension critique (never a merged overall_score)
        code, crit_res = self._req("/v1/critique", {
            "session_id": "c1",
            "scene_name": "bar_plain",
            "typology": "bar",
            "style_id": "plain",
        })
        self.assertEqual(code, 200)
        crit = crit_res["critique"]
        self.assertEqual(len(crit["dimensions"]), 5)
        self.assertNotIn("overall_score", crit)
        self.assertGreaterEqual(len(crit["proposals"]), 2)

        # 3. Unconfirmed apply MUST be rejected (HTTP 400)
        try:
            self._req("/v1/critique/apply", {
                "session_id": "c1",
                "confirmed": False,
                "action": "change_typology",
                "args": {"typology": "u_courtyard"},
            })
            self.fail("Expected HTTP 400 when confirmed=False")
        except urllib.error.HTTPError as err:
            self.assertEqual(err.code, 400)

        # 4. Confirmed apply succeeds and returns updated hybrid scene
        code, applied = self._req("/v1/critique/apply", {
            "session_id": "c1",
            "confirmed": True,
            "action": "change_typology",
            "args": {"typology": "u_courtyard"},
            "style_id": "neo_chinese",
        })
        self.assertEqual(code, 200)
        self.assertEqual(applied["decision"]["typology"], "u_courtyard")


class TestHybridHonesty(unittest.TestCase):
    """Increment 38: hybrid compiler entry validation + receipt."""

    def setUp(self):
        self.tp = solve_typology(house(), typology="bar", seed=0)

    def test_invalid_dna_rejected_by_name(self):
        for dna, needle in (
            (replace(PRESETS["plain"], roof="mansard"), "roof"),
            (replace(PRESETS["plain"], window_widths_m=(-1.0,)),
             "window_widths_m"),
            (replace(PRESETS["plain"], eave_depth_m=math.nan),
             "eave_depth_m"),
            (replace(PRESETS["plain"], roof_pitch_deg=math.inf),
             "roof_pitch_deg"),
        ):
            with self.assertRaises(ValueError) as cm:
                compile_typology_hybrid(self.tp, dna)
            self.assertIn(needle, str(cm.exception))

    def test_wwr_zero_means_no_windows_but_door_remains(self):
        dna = replace(PRESETS["plain"], wwr_by_orientation=(
            ("south", 0.0), ("north", 0.0),
            ("east", 0.0), ("west", 0.0)))
        scene = compile_typology_hybrid(self.tp, dna)
        self.assertEqual(
            [i for i in scene.instances
             if i.semantic_role == "window_assembly"], [])
        self.assertTrue(any(i.kit_tag == "door_entrance"
                            for i in scene.instances))

    def test_unconsumed_style_traits_named(self):
        scene = compile_typology_hybrid(self.tp, PRESETS["ando_concrete"])
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("panel joints", details)
        self.assertIn("formwork tie-hole grid", details)
        scene = compile_typology_hybrid(self.tp, PRESETS["high_tech"])
        details = " ".join(d.detail for d in scene.degradations)
        # Increment 74: diagonal struts are emitted; the receipt
        # names their partial boundary instead of "not emitted".
        self.assertTrue(any(sw.kind == "diagonal_strut"
                            for sw in scene.sweeps))
        self.assertIn("diagonal_struts emitted", details)
        self.assertIn("exposed trusses / tie rods", details)
        dna = replace(PRESETS["plain"],
                      shading_type="perforated_screen")
        scene = compile_typology_hybrid(self.tp, dna)
        self.assertIn("perforated_screen",
                      " ".join(d.detail for d in scene.degradations))
        # Plain style on a clean plan stays clean.
        scene = compile_typology_hybrid(self.tp, PRESETS["plain"])
        self.assertEqual(scene.degradations, [])

    def test_narrow_two_storey_volume_names_missing_door_and_stair(self):
        vol = MassingVolume("main", "main", 0.0, 0.0, 2.0, 8.0,
                            0, 2, 3.0)
        tp = replace(self.tp, volumes=[vol], courtyards=[],
                     floor_plan=FloorPlan(rooms=[],
                                          site=self.tp.site))
        scene = compile_typology_hybrid(tp, PRESETS["plain"])
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("no entrance door", details)
        self.assertTrue(any(d.kind == "stair_missing"
                            for d in scene.degradations))

    def test_degenerate_volume_rejected(self):
        for vol in (
            MassingVolume("main", "main", 0.0, 0.0, 8.0, 8.0, 0, 0, 3.0),
            MassingVolume("main", "main", 0.0, 0.0, -8.0, 8.0, 0, 1, 3.0),
            MassingVolume("main", "main", 0.0, 0.0, 8.0, 8.0, 0, 1,
                          math.nan),
        ):
            tp = replace(self.tp, volumes=[vol])
            with self.assertRaises(ValueError):
                compile_typology_hybrid(tp, PRESETS["plain"])

    def test_partition_without_doorway_named(self):
        room = PlacedRoom("wc", RoomUse.WC, 0.0, 0.0, 1.2, 1.2)
        tp = replace(self.tp, floor_plan=FloorPlan(
            rooms=[room], site=self.tp.site))
        scene = compile_typology_hybrid(tp, PRESETS["plain"])
        self.assertTrue(any("partition has no doorway" in d.detail
                            for d in scene.degradations))

    def _masterplan(self, slots):
        return MasterplanResult(
            schema_version="1", name="t", layout="single_plot",
            site_width_m=40.0, site_depth_m=40.0, axes=[],
            public_spaces=[], buildings=slots,
            metrics=MasterplanMetrics(
                layout="single_plot", site_area_m2=1600.0,
                building_count=len(slots), total_footprint_m2=0.0,
                total_gfa_m2=0.0, coverage_ratio=0.0, far=0.0,
                public_space_area_m2=0.0, min_actual_spacing_m=0.0,
                max_plinth_height_m=0.0),
            degradations=[])

    def test_masterplan_fallbacks_named_and_count_is_compiled(self):
        tp = replace(self.tp, degradations=[
            Degradation("capability_gap", "x", "own plan gap")])
        slots = [
            BuildingSlot(id="a", name="A", x_m=0.0, y_m=0.0, w_m=10.0,
                         d_m=10.0, rotation_deg=90.0,
                         style_id="no_such_style", typology_plan=tp),
            BuildingSlot(id="b", name="B", x_m=20.0, y_m=0.0, w_m=10.0,
                         d_m=10.0, style_id="plain",
                         typology_plan=None),
        ]
        scene = compile_masterplan_hybrid(
            self._masterplan(slots),
            style_overrides={"ghost": PRESETS["plain"]})
        self.assertEqual(scene.metrics.building_count, 1)
        details = " ".join(d.detail for d in scene.degradations)
        self.assertIn("unknown style_id 'no_such_style'", details)
        self.assertIn("rotation_deg 90 not applied", details)
        self.assertIn("names no building slot", details)
        self.assertIn("own plan gap", details)
        self.assertIn("no solved typology_plan", details)


if __name__ == "__main__":
    unittest.main()

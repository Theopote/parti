"""Increment 86: site analysis -> design strategy reasoning.

Receipts (SiteContext facts + WP-3 neighbour assessment) become
strategy entries -- borrow view / avoid / step back / opening
orientation -- each citing its basis. Missing facts are named
gaps, no regulation or "south is good" default is invented, and
nothing is ranked or auto-applied.
"""
import json
import unittest

from parti.architect_agent import ArchitectSession, DesignBrief
from parti.server import handle_site_strategy_request
from parti.site import NeighborBuilding, Setbacks, SiteContext
from parti.site_strategy import derive_site_strategies

SOUTH_TOWER = NeighborBuilding("SouthTower", 5, -20, 15, -6, 30)


def _ids(result):
    return {s.id: s for s in result.strategies}


def _kinds(result):
    return [d.kind for d in result.degradations]


class TestStrategyDerivation(unittest.TestCase):
    def test_south_tower_conflicts_preferred_view_and_avoid(self):
        ctx = SiteContext(
            20, 16, setbacks=Setbacks(south=4, north=1, east=1,
                                      west=1),
            street_edges=("south",),
            preferred_main_orientation="S", max_coverage=0.5)
        r = derive_site_strategies(
            ctx, neighbors=[SOUTH_TOWER], entrance_edge="south",
            view_compass="S", terrain_drop_m=3.0,
            terrain_high_edge="north")
        by_id = _ids(r)
        self.assertEqual(
            by_id["main_openings_s"].status, "conflict")
        self.assertEqual(
            by_id["borrow_view_s_blocked"].status, "conflict")
        # Adjacent clear sectors are offered as the honest axis
        # alternative, from the scan -- not invented scenery.
        self.assertIn("SE", by_id["borrow_view_s_blocked"]
                      .target_compass)
        self.assertEqual(by_id["avoid_neighbor_SouthTower"]
                         .category, "avoid")
        self.assertEqual(by_id["setback_forecourt_south"]
                         .category, "step_back")
        self.assertEqual(by_id["terrain_stepped_section"]
                         .status, "proposed")
        self.assertIn("coverage_open_ground", by_id)
        # Every entry cites a receipt; no merged ranking exists.
        for entry in r.strategies:
            self.assertTrue(entry.basis, entry.id)
            self.assertTrue(entry.not_claimed, entry.id)
        self.assertNotIn("score", json.dumps(r.to_dict()))
        self.assertIn("neighbor_daylight_obstruction_risk",
                      _kinds(r))

    def test_unscanned_is_not_empty_and_view_blocked(self):
        ctx = SiteContext(20, 16)
        unscanned = derive_site_strategies(ctx, view_compass="E")
        self.assertIsNone(unscanned.neighbor_context)
        self.assertIn("site_strategy_neighbors_not_scanned",
                      _kinds(unscanned))
        self.assertEqual(_ids(unscanned)
                         ["borrow_view_e_unverified"].status,
                         "blocked")
        scanned = derive_site_strategies(ctx, neighbors=[],
                                         view_compass="E")
        self.assertEqual(
            scanned.neighbor_context["neighbor_count"], 0)
        entry = _ids(scanned)["borrow_view_e"]
        self.assertEqual(entry.status, "proposed")
        self.assertIn("scan radius", entry.action)
        # No view stated: no borrowed view invented from the
        # empty scan, and no preferred orientation assumed.
        no_view = derive_site_strategies(ctx, neighbors=[])
        self.assertFalse(any(s.category == "borrow_view"
                             for s in no_view.strategies))
        self.assertIn("site_strategy_view_not_stated",
                      _kinds(no_view))
        self.assertIn(
            "site_strategy_preferred_orientation_not_stated",
            _kinds(no_view))
        self.assertIn("site_strategy_terrain_not_supplied",
                      _kinds(no_view))
        self.assertIn("site_strategy_coverage_not_stated",
                      _kinds(no_view))

    def test_corner_plot_and_entrance_off_street(self):
        ctx = SiteContext(24, 16,
                          street_edges=("south", "east"))
        r = derive_site_strategies(ctx, neighbors=[],
                                   entrance_edge="north")
        by_id = _ids(r)
        self.assertIn("corner_dual_frontage", by_id)
        self.assertIn("south", by_id["corner_dual_frontage"]
                      .action)  # longest frontage named
        self.assertEqual(by_id["entrance_off_street"].status,
                         "conflict")
        self.assertIn("entrance_not_on_street", _kinds(r))

    def test_terrain_section_thresholds_and_direction(self):
        ctx = SiteContext(20, 16)
        flat = derive_site_strategies(
            ctx, neighbors=[], terrain_drop_m=0.3)
        self.assertIn("terrain_single_datum", _ids(flat))
        no_dir = derive_site_strategies(
            ctx, neighbors=[], terrain_drop_m=1.2)
        self.assertEqual(_ids(no_dir)["terrain_stepped_section"]
                         .status, "blocked")
        self.assertIn(
            "site_strategy_terrain_direction_not_stated",
            _kinds(no_dir))
        strong = derive_site_strategies(
            ctx, neighbors=[], terrain_drop_m=6.0,
            terrain_high_edge="west")
        entry = _ids(strong)["terrain_stepped_section"]
        self.assertEqual(entry.target_edges, ["west"])
        self.assertIn("retaining", entry.action)
        self.assertTrue(any("heuristics" in b["detail"]
                            for b in entry.basis))

    def test_empty_envelope_blocked_and_zero_setback_wall(self):
        empty = derive_site_strategies(
            SiteContext(10, 8, setbacks=Setbacks(east=6, west=6)),
            neighbors=[])
        self.assertEqual(_ids(empty)["resolve_empty_envelope"]
                         .status, "blocked")
        self.assertIn("buildable_envelope_empty", _kinds(empty))
        zero = derive_site_strategies(SiteContext(10, 8),
                                      neighbors=[])
        self.assertIn("build_to_line_street_wall", _ids(zero))

    def test_north_offset_and_diagonal_preferred(self):
        # Plot-north rotated 90 deg: the plot-south edge faces
        # true west, so a W preference lands on it.
        ctx = SiteContext(20, 16, north_offset_deg=90,
                          preferred_main_orientation="W")
        r = derive_site_strategies(ctx, neighbors=[])
        self.assertEqual(_ids(r)["main_openings_w"]
                         .target_edges, ["south"])
        # SE on an unrotated plot falls between two edges; both
        # are named instead of one being silently chosen.
        diag = derive_site_strategies(
            SiteContext(20, 16, preferred_main_orientation="SE"),
            neighbors=[])
        self.assertEqual(
            set(_ids(diag)["main_openings_se"].target_edges),
            {"south", "east"})

    def test_street_vs_preferred_split_and_overlap(self):
        ctx = SiteContext(20, 16, street_edges=("north",),
                          preferred_main_orientation="S")
        on_site = NeighborBuilding("Prop", 5, 5, 15, 15, 4)
        r = derive_site_strategies(ctx, neighbors=[on_site],
                                   entrance_edge="north")
        by_id = _ids(r)
        self.assertEqual(by_id["street_vs_preferred_split"]
                         .status, "conflict")
        self.assertEqual(by_id["resolve_overlap_Prop"].status,
                         "blocked")
        self.assertNotIn("avoid_neighbor_Prop", by_id)

    def test_invalid_inputs_rejected(self):
        ctx = SiteContext(20, 16)
        for kwargs in ({"view_compass": "south"},
                       {"entrance_edge": "up"},
                       {"terrain_drop_m": -1},
                       {"terrain_high_edge": "up"},
                       {"neighbors": [{"name": "x"}]}):
            with self.assertRaises(ValueError):
                derive_site_strategies(ctx, **kwargs)
        with self.assertRaises(ValueError):
            derive_site_strategies({"plot_width_m": 20})


class TestDesignIntegration(unittest.TestCase):
    def _brief(self, **kw):
        return DesignBrief(
            prompt="新中式合院住宅", use_llm=False,
            site_width_m=20, site_depth_m=16, **kw)

    def test_decision_record_log_and_rollback_carry(self):
        s = ArchitectSession()
        ctx = SiteContext(20, 16, street_edges=("south",),
                          preferred_main_orientation="S")
        r1 = s.design(self._brief(
            site_context=ctx, site_neighbors=[SOUTH_TOWER],
            view_compass="S"))
        receipt = r1.decision.site_strategies
        self.assertIsNotNone(receipt)
        self.assertIn("borrow_view",
                      receipt["categories"])
        self.assertTrue(any("site strategy:" in a and
                            "not auto-applied" in a
                            for a in r1.decision.assumptions))
        self.assertEqual(s.design_log[-1]["site_strategies"],
                         receipt)
        self.assertEqual(
            json.loads(json.dumps(r1.to_dict()))
            ["decision"]["site_strategies"]["strategy_count"],
            receipt["strategy_count"])
        s.design(self._brief())
        rolled = s.rollback(1)
        self.assertIsNotNone(rolled.decision.site_strategies)
        self.assertEqual(
            rolled.decision.site_strategies["strategy_count"],
            receipt["strategy_count"])

    def test_orphan_facts_and_plot_mismatch_named(self):
        s = ArchitectSession()
        orphan = s.design(self._brief(view_compass="E"))
        self.assertIsNone(orphan.decision.site_strategies)
        self.assertTrue(any("without a site_context" in a
                            for a in orphan.decision.assumptions))
        mismatch = s.design(self._brief(
            site_context=SiteContext(30, 24), site_neighbors=[]))
        self.assertTrue(any("neither was rescaled" in a
                            for a in
                            mismatch.decision.assumptions))
        plain = ArchitectSession().design(self._brief())
        self.assertIsNone(plain.decision.site_strategies)

    def test_candidates_share_site_receipt(self):
        s = ArchitectSession()
        out = s.design_candidates(self._brief(
            site_context=SiteContext(
                20, 16, preferred_main_orientation="S"),
            site_neighbors=[], view_compass="S"))
        receipt = out["comparison"]["site_strategies"]
        self.assertIsNotNone(receipt)
        self.assertIn("borrow_view_s",
                      [e["id"] for e in receipt["strategies"]])
        selected = s.design_candidates(
            self._brief(
                site_context=SiteContext(
                    20, 16, preferred_main_orientation="S"),
                site_neighbors=[], view_compass="S"),
            selected_candidate_id="cand_a_brief_faithful")
        self.assertIsNotNone(
            selected["result"].decision.site_strategies)


class TestServerWiring(unittest.TestCase):
    def test_strategy_endpoint_and_strict_fields(self):
        out = handle_site_strategy_request({
            "site_context": {
                "plot_width_m": 20, "plot_depth_m": 16,
                "setbacks": {"south": 4},
                "street_edges": ["south"],
                "preferred_main_orientation": "S"},
            "neighbors": [{
                "name": "SouthTower", "min_x_m": 5,
                "min_y_m": -20, "max_x_m": 15, "max_y_m": -6,
                "height_m": 30}],
            "view_compass": "S"})
        ids = [e["id"] for e in
               out["site_strategies"]["strategies"]]
        self.assertIn("borrow_view_s_blocked", ids)
        with self.assertRaises(ValueError):
            handle_site_strategy_request({"neighbors": []})
        with self.assertRaises(ValueError):
            handle_site_strategy_request({
                "site_context": {"plot_width_m": 20,
                                 "plot_depth_m": 16,
                                 "zoning": "R2"}})
        with self.assertRaises(ValueError):
            handle_site_strategy_request({
                "site_context": {"plot_width_m": 20,
                                 "plot_depth_m": 16},
                "neighbor_radius_m": 10})


if __name__ == "__main__":
    unittest.main()

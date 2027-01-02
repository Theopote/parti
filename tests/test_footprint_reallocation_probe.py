"""Footprint reallocation rerun criteria (increment 257).

Increments 255/256 let declared footprints reallocate the
formula anchors; before the rerun spends key, the new
criteria are fixed in code: one explicit case per layout,
cap rate among declared footprints is the graded signal,
27-call ceiling predeclared. The increment 253 pair and
its criterion (named cap does not fail the declaration)
stay untouched -- this set does not regrade increment
254's result, it only uses it as the courtyard baseline.
"""

import types
import unittest

from parti.eval_harness import (
    CHANNEL_PROBE_SET,
    FOOTPRINT_REALLOCATION_PROBE_SET,
    footprint_reallocation_coverage,
    recompute_footprint_completeness_from_archive,
    score_footprint_reallocation_probe,
    summarize_footprint_reallocation_scores,
)


def _result(layout, rows, source="llm_planner", spacing=None,
            buildings=None):
    decision = types.SimpleNamespace(
        source=source,
        masterplan_composition={
            "layout": layout,
            "buildings": buildings or [],
            "min_building_spacing_m": spacing},
        masterplan_declared_vs_actual={"footprints": rows})
    return types.SimpleNamespace(decision=decision)


def _row(name, w, d, verdict, aw=None, ad=None):
    return {"name": name, "declared_width_m": w,
            "declared_depth_m": d, "verdict": verdict,
            "actual_width_m": w if aw is None else aw,
            "actual_depth_m": d if ad is None else ad}


class FootprintReallocationProbeTests(unittest.TestCase):
    def test_coverage_three_layouts_cap_27(self):
        receipt = footprint_reallocation_coverage()
        self.assertEqual(receipt["case_count"], 3)
        self.assertEqual(
            receipt["layouts"],
            ["courtyard_complex", "street_block",
             "hillside_cluster"])
        self.assertEqual(
            receipt["worst_case_calls_one_round_per_case"],
            27)
        self.assertTrue(
            receipt["wired_into_byok_run_selection"])
        for probe in FOOTPRINT_REALLOCATION_PROBE_SET:
            self.assertIn(probe.brief_marker,
                          probe.case.prompt)
            self.assertTrue(probe.case.expected_masterplan)

    def test_increment_253_pair_criterion_untouched(self):
        # The rerun set is separate; the 253 explicit case
        # still grades a named cap as not failing the
        # declaration, and the channel set stays 20 cases.
        self.assertEqual(len(CHANNEL_PROBE_SET), 20)
        explicit = next(
            p for p in CHANNEL_PROBE_SET
            if p.case.case_id
            == "probe-building-footprint-explicit")
        self.assertIn("does not fail the declaration",
                      explicit.criterion)

    def test_score_met_when_all_declared_honored(self):
        probe = FOOTPRINT_REALLOCATION_PROBE_SET[0]
        row = score_footprint_reallocation_probe(probe, _result(
            "courtyard_complex", [
                _row("Main", 24, 16, "honored_as_declared"),
                _row("Wing", 12, 10, "honored_as_declared"),
                _row("Gate", None, None,
                     "not_declared_layout_slot_applies")]))
        self.assertEqual(row["verdict"],
                         "criterion_met_brief_required")
        self.assertEqual(row["declared_count"], 2)
        self.assertEqual(row["cap_rate"], 0.0)

    def test_score_capped_named_with_rate(self):
        probe = FOOTPRINT_REALLOCATION_PROBE_SET[1]
        row = score_footprint_reallocation_probe(probe, _result(
            "street_block", [
                _row("Main", 14, 24,
                     "capped_to_anchor_named_in_degradations"),
                _row("B", 10, 10, "honored_as_declared")]))
        self.assertEqual(
            row["verdict"], "capped_named_cap_rate_above_zero")
        self.assertEqual(row["cap_rate"], 0.5)

    def test_score_records_per_building_rows(self):
        # Increment 263: identical declared sizes scored
        # differently across runs; the archive must name
        # which building capped and to what actual size.
        probe = FOOTPRINT_REALLOCATION_PROBE_SET[0]
        row = score_footprint_reallocation_probe(probe, _result(
            "courtyard_complex", [
                _row("Main", 24, 16, "honored_as_declared"),
                _row("Wing", 12, 10,
                     "capped_to_anchor_named_in_degradations",
                     aw=9.5, ad=10)]))
        self.assertEqual(row["buildings"][1], {
            "name": "Wing", "declared_width_m": 12,
            "declared_depth_m": 10, "actual_width_m": 9.5,
            "actual_depth_m": 10,
            "verdict":
                "capped_to_anchor_named_in_degradations"})
        self.assertIn("Wing 12x10 -> 9.5x10",
                      row["evidence"][0])

    def test_score_records_declared_and_effective_spacing(self):
        # Increment 264: identical declared sizes honored in
        # inc262 but capped in inc263/264; the depth budget
        # only fits when spacing <= 3.75m, so the archive
        # must record declared vs effective spacing instead
        # of leaving the variance to inference.
        probe = FOOTPRINT_REALLOCATION_PROBE_SET[0]
        rows = [_row("Main", 24, 16, "honored_as_declared"),
                _row("Wing", 12, 10,
                     "capped_to_anchor_named_in_degradations",
                     ad=9.5)]
        omitted = score_footprint_reallocation_probe(
            probe, _result("courtyard_complex", rows))
        self.assertIsNone(omitted["declared_spacing_m"])
        self.assertEqual(omitted["effective_spacing_m"], 4.0)
        self.assertIn("solver default, omission recorded",
                      omitted["evidence"][0])
        declared = score_footprint_reallocation_probe(
            probe, _result("courtyard_complex", rows,
                           spacing=3.0))
        self.assertEqual(declared["declared_spacing_m"], 3.0)
        self.assertEqual(declared["effective_spacing_m"], 3.0)

    def test_two_building_courtyard_completeness_recorded(self):
        # Increment 268: inc267 declared main hall + one wing
        # (inc266 four buildings) and met the 257 criterion,
        # which does not pin count/roles. The verdict stays
        # met -- no retroactive regrade -- but the archive
        # now names the missing east wing / gatehouse anchors
        # (roles are positional) instead of hiding them.
        probe = FOOTPRINT_REALLOCATION_PROBE_SET[0]
        row = score_footprint_reallocation_probe(probe, _result(
            "courtyard_complex", [
                _row("Main Hall", 24, 16,
                     "honored_as_declared"),
                _row("West Wing", 12, 10,
                     "honored_as_declared")],
            buildings=[
                {"name": "Main Hall", "typology": "hall",
                 "footprint_width_m": 24,
                 "footprint_depth_m": 16},
                {"name": "West Wing", "typology": "wing",
                 "footprint_width_m": 12,
                 "footprint_depth_m": 10}]))
        self.assertEqual(row["verdict"],
                         "criterion_met_brief_required")
        self.assertEqual(row["composition_building_count"], 2)
        self.assertEqual(row["undeclared_count"], 0)
        self.assertEqual(row["missing_anchor_roles"],
                         ["east_wing", "south_gatehouse"])
        self.assertEqual(
            [b["anchor_role"]
             for b in row["composition_buildings"]],
            ["north_main_hall", "west_wing"])
        self.assertIn("missing anchor roles "
                      "['east_wing', 'south_gatehouse']",
                      row["evidence"][0])
        self.assertIn("not graded under the 257 criterion",
                      row["evidence"][0])

    def test_undeclared_building_counted_not_hidden(self):
        # Increment 268: declared_count counts declared
        # footprints only; a composition building that
        # declared nothing must still appear in the archive
        # counts, distinct from the declared total.
        probe = FOOTPRINT_REALLOCATION_PROBE_SET[0]
        row = score_footprint_reallocation_probe(probe, _result(
            "courtyard_complex", [
                _row("Main", 24, 16, "honored_as_declared"),
                _row("Wing", 12, 10, "honored_as_declared"),
                _row("Gate", None, None,
                     "not_declared_layout_slot_applies")],
            buildings=[
                {"name": "Main", "typology": "hall",
                 "footprint_width_m": 24,
                 "footprint_depth_m": 16},
                {"name": "Wing", "typology": "wing",
                 "footprint_width_m": 12,
                 "footprint_depth_m": 10},
                {"name": "Gate", "typology": "gatehouse",
                 "footprint_width_m": None,
                 "footprint_depth_m": None}]))
        self.assertEqual(row["declared_count"], 2)
        self.assertEqual(row["composition_building_count"], 3)
        self.assertEqual(row["undeclared_count"], 1)
        self.assertEqual(row["missing_anchor_roles"],
                         ["south_gatehouse"])
        summary = summarize_footprint_reallocation_scores([row])
        by_layout = summary["by_layout"]["courtyard_complex"]
        self.assertEqual(
            by_layout["composition_building_count"], 3)
        self.assertEqual(by_layout["undeclared_count"], 1)

    def test_hillside_requires_two_of_size(self):
        probe = FOOTPRINT_REALLOCATION_PROBE_SET[2]
        row = score_footprint_reallocation_probe(probe, _result(
            "hillside_cluster", [
                _row("A", 18, 12, "honored_as_declared")]))
        self.assertEqual(
            row["verdict"],
            "declared_but_brief_sizes_missing_named")

    def test_layout_mismatch_and_not_scoreable_named(self):
        probe = FOOTPRINT_REALLOCATION_PROBE_SET[0]
        row = score_footprint_reallocation_probe(probe, _result(
            "street_block", [
                _row("Main", 24, 16, "honored_as_declared"),
                _row("Wing", 12, 10, "honored_as_declared")]))
        self.assertEqual(row["verdict"],
                         "layout_mismatch_named")
        bare = types.SimpleNamespace(decision=types.SimpleNamespace(
            source="rule_fallback",
            masterplan_composition=None,
            masterplan_declared_vs_actual=None))
        row = score_footprint_reallocation_probe(probe, bare)
        self.assertEqual(row["verdict"], "not_scoreable")
        self.assertIsNone(row["cap_rate"])

    def test_summary_per_layout_no_merged_score(self):
        rows = [
            score_footprint_reallocation_probe(
                FOOTPRINT_REALLOCATION_PROBE_SET[0], _result(
                    "courtyard_complex", [
                        _row("Main", 24, 16,
                             "honored_as_declared"),
                        _row("Wing", 12, 10,
                             "honored_as_declared")])),
            score_footprint_reallocation_probe(
                FOOTPRINT_REALLOCATION_PROBE_SET[1], _result(
                    "street_block", [
                        _row("Main", 14, 24,
                             "capped_to_anchor_named_in_"
                             "degradations")]))]
        summary = summarize_footprint_reallocation_scores(rows)
        self.assertEqual(summary["declared_total"], 3)
        self.assertEqual(summary["capped_total"], 1)
        self.assertAlmostEqual(summary["cap_rate_total"],
                               1 / 3)
        self.assertEqual(
            summary["by_layout"]["courtyard_complex"]
            ["cap_rate"], 0.0)


def _archive_case(layout, composition_layout, declared,
                  actual_calls, verdict="criterion_met_brief_"
                  "required", buildings=None, mismatches=None):
    return {
        "case_id": f"probe-footprint-reallocation-{layout}",
        "layout": layout,
        "footprint_reallocation": {
            "verdict": verdict,
            "declared_count": declared,
            "buildings": buildings or [],
            "evidence": [
                f"composition layout='{composition_layout}' "
                f"(expected '{layout}'); declared footprints "
                f"[]"]},
        "dimensions": {"honesty": {"llm_call_ledger": [{
            "channel":
                "masterplan_llm_composition_and_bespoke",
            "actual_calls": actual_calls,
            "mismatches": mismatches or []}]}}}


class FootprintCompletenessArchiveRecomputeTests(
        unittest.TestCase):
    """Increment 269: pre-268 archives lack completeness
    fields; the count is recovered from the honesty ledger
    (actual_calls = 1 + composition buildings by
    construction), verdicts copied never regraded."""

    def test_two_building_courtyard_missing_tail_named(self):
        # The inc267 shape: declared 2, ledger 3 calls, so
        # composition was exactly 2 -- east wing and
        # gatehouse absent, undeclared 0, verdict stands.
        out = recompute_footprint_completeness_from_archive(
            {"cases": [_archive_case(
                "courtyard_complex", "courtyard_complex",
                declared=2, actual_calls=3,
                buildings=[{"name": "Main Hall"},
                           {"name": "West Wing"}])]})
        row = out["rows"][0]
        self.assertEqual(row["recompute_status"],
                         "recomputed_from_ledger")
        self.assertEqual(row["composition_building_count"], 2)
        self.assertEqual(row["undeclared_count"], 0)
        self.assertEqual(row["missing_anchor_roles"],
                         ["east_wing", "south_gatehouse"])
        self.assertEqual(
            [b["anchor_role"]
             for b in row["declared_buildings"]],
            ["north_main_hall", "west_wing"])
        self.assertEqual(row["verdict"],
                         "criterion_met_brief_required")
        self.assertFalse(row["regraded"])
        self.assertEqual(out["summary"]["undeclared_total"], 0)
        self.assertEqual(
            len(out["summary"]
                ["courtyard_cases_with_missing_anchor_roles"]),
            1)

    def test_undeclared_positions_unknown_not_guessed(self):
        # Declared 2 of a 4-building courtyard: missing tail
        # is empty by count, but which anchors the declared
        # buildings occupy is unknowable from the archive.
        out = recompute_footprint_completeness_from_archive(
            {"cases": [_archive_case(
                "courtyard_complex", "courtyard_complex",
                declared=2, actual_calls=5,
                buildings=[{"name": "Main Hall"},
                           {"name": "Gatehouse"}])]})
        row = out["rows"][0]
        self.assertEqual(row["composition_building_count"], 4)
        self.assertEqual(row["undeclared_count"], 2)
        self.assertEqual(row["missing_anchor_roles"], [])
        self.assertEqual(
            [b["anchor_role"]
             for b in row["declared_buildings"]],
            [None, None])
        self.assertEqual(
            out["summary"]["cases_with_undeclared"],
            ["probe-footprint-reallocation-courtyard_"
             "complex"])

    def test_unrecoverable_archive_named_not_zero(self):
        # Ledger mismatch and declared-above-composition are
        # named not_recomputable, never read as undeclared 0.
        out = recompute_footprint_completeness_from_archive(
            {"cases": [
                _archive_case(
                    "hillside_cluster", "hillside_cluster",
                    declared=4, actual_calls=5,
                    mismatches=["masterplan_llm_calls_spent_"
                                "mismatch:recorded=5"]),
                _archive_case(
                    "street_block", "street_block",
                    declared=4, actual_calls=3)]})
        self.assertEqual(
            [r["recompute_status"] for r in out["rows"]],
            ["not_recomputable_named"] * 2)
        self.assertEqual(
            out["summary"]["not_recomputable_count"], 2)
        self.assertEqual(out["summary"]["undeclared_total"], 0)
        for row in out["rows"]:
            self.assertIsNone(row["undeclared_count"])
            self.assertTrue(row["basis"])


if __name__ == "__main__":
    unittest.main()

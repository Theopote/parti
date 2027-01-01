"""Increment 103: partial-gene deepening self-report channel.

Increment 105 (candidate r) adds the evidence room-citation
cross-check: explicit ``room:<id>`` citations in
program_evidence checked against the output program's rooms,
counted separately, never rewriting the self-report status.
Increment 106 (candidate s) adds the evidence
adjacency-statement cross-check: explicit
``adjacent(room:<a>,room:<b>)`` statements checked against
the output program's declared ``adjacent_to`` map, counted
separately from the room check, never rewriting the status.
Increment 107 (candidate t) adds the evidence
daylight-statement cross-check: explicit
``daylight(room:<id>)=true/false`` statements checked
against the output program's declared ``needs_daylight``
map, counted separately again, never rewriting the status.
Increment 108 (candidate u) adds the evidence
area-statement cross-check: explicit
``area(room:<id>)=<m2>`` statements checked against the
output program's declared ``target_area_m2`` map within
the predeclared tolerance max(0.05 m2, 0.5% of declared),
counted separately again, never rewriting the status.
Increment 109 (candidate v) adds the evidence
floor-statement cross-check: explicit
``floor(room:<id>)=<int>`` statements checked exactly
(discrete, no tolerance) against the output program's
declared ``floor`` map, counted separately again, never
rewriting the status. Increment 110 (candidate w) adds
the evidence entrance-edge-statement cross-check:
explicit ``entrance_edge=<edge>`` statements checked
exactly (discrete, no tolerance) against the output
program's declared ``site.entrance_edge``, counted
separately again, never rewriting the status. Increment
111 (candidate x) adds the evidence site-value-statement
cross-check: explicit ``site_width_m`` / ``site_depth_m``
/ ``site_floors`` statements checked against the output
program's declared site width/depth (predeclared
tolerance max(0.05 m, 0.5% of declared)) and max_floors
(exactly), counted separately again, never rewriting
the status. Increment 112 (candidate y) adds the
seven-face ``evidence_coverage`` summary: per-report
face statuses side by side with per-face counts, never
merged into a score or ranking, never rewriting the
status and crediting no deepening. Increment 226 adds
the eighth face: explicit ``stair_core_anchor`` /
``stair_core_width_m`` / ``stair_core_depth_m``
statements checked against the output program's
declared ``stair_core`` (increment 225's channel); an
omitted core mismatches any citation, so the solver's
defaulted east strip never impersonates a declaration.

Candidate p of the AI-architect reasoning line. Increment 101
found 68 of 87 partial genes have no compiled-scene emission
signal (45 of 62 partial genes in the increment-102 eval run),
so only a dedicated planner self-report could evidence
deepening them. This lands that channel end to end: strict
``gene_deepening_reports`` parsing in the LLM contract, a
validation receipt that credits only supplied partial genes
(gap/expressed/unknown/withheld reports named invalid, never
credited), and the decision record. Self-report is a claim
with cited program evidence, not a measurement, and rewrites
neither capability, disposition nor emission states.
"""
import copy
import json
import unittest
from unittest import mock

import parti.architect_agent as agent
from parti.architect_agent import ArchitectSession, DesignBrief
from parti.examples import house
from parti.gene_expression import (
    evidence_coverage_summary,
    gene_deepening_self_report_receipt,
    program_evidence_adjacency_check,
    program_evidence_area_check,
    program_evidence_daylight_check,
    program_evidence_entrance_edge_check,
    program_evidence_site_check,
    program_evidence_stair_core_check,
    program_evidence_floor_check,
    program_evidence_room_check)
from parti.llm import (GeneDeepeningReport, ProgramParseError,
                       ProgramTranslation, parse_program_json)
from tests.test_llm import VALID

REPORT = {"gene_id": "roof_hierarchy",
          "deepening": "main hall raised over side wings",
          "program_evidence": "living 40m2 adjacent_to "
                              "courtyard; entrance south"}


def _report(gene_id):
    return GeneDeepeningReport(
        gene_id=gene_id, deepening="deepened",
        program_evidence="living adjacent_to courtyard")


class TestParseChannel(unittest.TestCase):
    def test_reports_parse_and_two_value_unpack_kept(self):
        data = copy.deepcopy(VALID)
        data["gene_deepening_reports"] = [REPORT]
        result = parse_program_json(json.dumps(data))
        program, gaps = result  # old shape still unpacks
        self.assertEqual(program.building_type, "house")
        self.assertEqual(len(gaps), 2)
        self.assertEqual(
            result.gene_deepening_reports,
            (GeneDeepeningReport(**REPORT),))

    def test_absent_field_claims_nothing(self):
        result = parse_program_json(json.dumps(VALID))
        self.assertEqual(result.gene_deepening_reports, ())

    def test_shape_violations_collected_by_name(self):
        for mutate in (
                lambda d: d.update(
                    gene_deepening_reports="roof_hierarchy"),
                lambda d: d.update(gene_deepening_reports=[
                    {**REPORT, "score": 9}]),
                lambda d: d.update(gene_deepening_reports=[
                    {**REPORT, "program_evidence": "  "}]),
                lambda d: d.update(gene_deepening_reports=[
                    REPORT, REPORT]),
                lambda d: d.update(gene_deepening_reports=[
                    {"gene_id": "roof_hierarchy"}])):
            data = copy.deepcopy(VALID)
            mutate(data)
            with self.assertRaises(ProgramParseError) as ctx:
                parse_program_json(json.dumps(data))
            self.assertTrue(any(
                "gene_deepening_reports" in e
                for e in ctx.exception.errors),
                ctx.exception.errors)


class TestReceiptValidation(unittest.TestCase):
    SUPPLIED = ["roof_hierarchy", "corridor_gallery"]

    def test_only_supplied_partial_genes_credited(self):
        receipt = gene_deepening_self_report_receipt(
            "neo_chinese",
            [_report("roof_hierarchy"),      # supplied, no signal
             _report("corridor_gallery"),    # supplied, signal
             _report("axis_courtyard"),      # partial, withheld
             _report("painting_caisson"),    # gap: never
             _report("material_palette"),    # expressed
             _report("no_such_gene")],
            consulted=True, basis="test",
            supplied_partial_ids=self.SUPPLIED)
        by_id = {r["gene_id"]: r["status"]
                 for r in receipt["reports"]}
        self.assertEqual(by_id, {
            "roof_hierarchy": "self_reported",
            "corridor_gallery": "self_reported",
            "axis_courtyard": "invalid_not_supplied",
            "painting_caisson": "invalid_not_partial",
            "material_palette": "invalid_not_partial",
            "no_such_gene": "invalid_not_partial"})
        self.assertEqual(receipt["counts"], {
            "partial_total": 9, "self_reported": 2,
            "not_reported": 7, "not_consulted": 0,
            "invalid_reports": 4,
            "self_reported_no_scene_signal": 1,
            "self_reported_with_scene_signal": 1})
        gap_row = [r for r in receipt["reports"]
                   if r["gene_id"] == "painting_caisson"][0]
        self.assertIn("'gap'", gap_row["reason"])
        self.assertIn("not a measurement", receipt["note"])

    def test_not_consulted_credits_nothing(self):
        receipt = gene_deepening_self_report_receipt(
            "neo_chinese", [_report("roof_hierarchy")],
            consulted=False, basis="rule_planner")
        self.assertEqual(receipt["reports"][0]["status"],
                         "invalid_not_consulted")
        self.assertEqual(receipt["counts"]["not_consulted"], 9)
        self.assertEqual(receipt["counts"]["self_reported"], 0)

    def test_duplicate_and_stale_supplied_refused(self):
        with self.assertRaises(ValueError):
            gene_deepening_self_report_receipt(
                "neo_chinese",
                [_report("roof_hierarchy"),
                 _report("roof_hierarchy")],
                consulted=True, basis="test")
        with self.assertRaises(ValueError):
            gene_deepening_self_report_receipt(
                "neo_chinese", [], consulted=True, basis="test",
                supplied_partial_ids=["painting_caisson"])


class TestDesignIntegration(unittest.TestCase):
    def test_llm_reports_validated_in_decision_and_log(self):
        session = ArchitectSession()
        translation = ProgramTranslation(
            program=house(), capability_gaps=[],
            gene_deepening_reports=(
                _report("roof_hierarchy"),
                _report("painting_caisson")))
        with mock.patch.object(
                agent, "translate_description",
                return_value=translation):
            result = session.design(DesignBrief(
                prompt="中式合院住宅", use_llm=True))
        receipt = result.decision.gene_deepening_self_report
        self.assertEqual(receipt["counts"]["self_reported"], 1)
        self.assertEqual(
            receipt["counts"]
            ["self_reported_no_scene_signal"], 1)
        self.assertEqual(receipt["counts"]["invalid_reports"], 1)
        self.assertIn("roof_hierarchy",
                      receipt["supplied_partial_ids"])
        # The fake gap-gene claim is a named degradation, and
        # the gene audit still lists it as gap -- no upgrade.
        self.assertTrue(any(
            "painting_caisson" in d.detail
            and "invalid_not_partial" in d.detail
            for d in result.degradations))
        self.assertIn(
            "painting_caisson",
            [g["id"] for g in
             result.decision.gene_audit["gap"]])
        self.assertTrue(any(
            "partial gene self-reports: 1 self_reported"
            in a for a in result.decision.assumptions))
        self.assertEqual(
            session.design_log[-1]
            ["gene_deepening_self_report"], receipt)

    def test_rule_round_not_consulted_named(self):
        result = ArchitectSession().design(DesignBrief(
            prompt="中式合院住宅", use_llm=False))
        receipt = result.decision.gene_deepening_self_report
        self.assertEqual(receipt["basis"],
                         "rule_planner_llm_not_consulted")
        self.assertEqual(receipt["counts"]["not_consulted"], 9)
        self.assertEqual(receipt["counts"]["self_reported"], 0)


class TestEvidenceRoomCheck(unittest.TestCase):
    def test_check_statuses_named(self):
        rooms = ["entry", "living", "kitchen"]
        self.assertEqual(
            program_evidence_room_check(
                "room:living adjacent_to room:kitchen", rooms),
            {"status": "verified",
             "cited_room_ids": ["living", "kitchen"],
             "verified_room_ids": ["living", "kitchen"],
             "unknown_room_ids": []})
        unknown = program_evidence_room_check(
            "room:living faces room:sky_garden", rooms)
        self.assertEqual(unknown["status"], "unknown_room_cited")
        self.assertEqual(unknown["verified_room_ids"], ["living"])
        self.assertEqual(unknown["unknown_room_ids"],
                         ["sky_garden"])
        # Free text without the citation syntax is unparseable
        # as room evidence -- named, not silently passed.
        self.assertEqual(
            program_evidence_room_check(
                "living adjacent_to courtyard", rooms)["status"],
            "no_room_citation")
        self.assertEqual(
            program_evidence_room_check(
                "room:living", None)["status"],
            "program_unavailable")

    def test_receipt_counts_check_separately_status_kept(self):
        def rep(gid, evidence):
            return GeneDeepeningReport(
                gene_id=gid, deepening="deepened",
                program_evidence=evidence)
        receipt = gene_deepening_self_report_receipt(
            "neo_chinese",
            [rep("roof_hierarchy", "room:living raised"),
             rep("corridor_gallery", "room:sky_garden gallery"),
             rep("axis_courtyard", "courtyard axis, no citation")],
            consulted=True, basis="test",
            supplied_partial_ids=["roof_hierarchy",
                                  "corridor_gallery",
                                  "axis_courtyard"],
            program_room_ids=["entry", "living"])
        # Classification unchanged by the evidence check: the
        # fake-room claim is still self_reported, named beside.
        self.assertEqual(
            {r["gene_id"]: r["status"]
             for r in receipt["reports"]},
            {"roof_hierarchy": "self_reported",
             "corridor_gallery": "self_reported",
             "axis_courtyard": "self_reported"})
        self.assertEqual(receipt["evidence_room_check_counts"], {
            "verified": 1, "unknown_room_cited": 1,
            "no_room_citation": 1, "program_unavailable": 0})
        self.assertEqual(receipt["program_room_ids"],
                         ["entry", "living"])
        gene_row = [r for r in receipt["genes"]
                    if r["gene_id"] == "corridor_gallery"][0]
        self.assertEqual(
            gene_row["evidence_room_check"]["unknown_room_ids"],
            ["sky_garden"])
        self.assertIn("crediting no deepening", receipt["note"])
        with self.assertRaises(ValueError):
            gene_deepening_self_report_receipt(
                "neo_chinese", [], consulted=True, basis="test",
                program_room_ids=["living", "living"])

    def test_fake_provider_real_and_fake_room_named(self):
        # Fake provider (mock translate, house program): one
        # credited claim citing a real room, one citing a room
        # the program does not have. The fake-room claim keeps
        # its self_reported status and gains a named
        # degradation; the verified one gains none.
        session = ArchitectSession()
        translation = ProgramTranslation(
            program=house(), capability_gaps=[],
            gene_deepening_reports=(
                GeneDeepeningReport(
                    gene_id="roof_hierarchy",
                    deepening="main hall raised",
                    program_evidence="room:living 40m2"),
                GeneDeepeningReport(
                    gene_id="corridor_gallery",
                    deepening="gallery around court",
                    program_evidence="room:sky_garden gallery")))
        with mock.patch.object(
                agent, "translate_description",
                return_value=translation):
            result = session.design(DesignBrief(
                prompt="中式合院住宅", use_llm=True))
        receipt = result.decision.gene_deepening_self_report
        self.assertIn("living", receipt["program_room_ids"])
        checks = {r["gene_id"]: r["evidence_room_check"]
                  for r in receipt["reports"]}
        self.assertEqual(checks["roof_hierarchy"]["status"],
                         "verified")
        # Both genes are in the supplied subset for this
        # prompt, so both claims are credited -- and the
        # fake-room one still gains its named degradation.
        self.assertEqual(receipt["counts"]["self_reported"], 2)
        self.assertEqual(checks["corridor_gallery"]["status"],
                         "unknown_room_cited")
        self.assertEqual(
            checks["corridor_gallery"]["unknown_room_ids"],
            ["sky_garden"])
        self.assertTrue(any(
            "corridor_gallery" in d.detail
            and "unknown_room_cited" in d.detail
            for d in result.degradations))
        self.assertTrue(any(
            "evidence room citations checked separately" in a
            for a in result.decision.assumptions))


class TestEvidenceAdjacencyCheck(unittest.TestCase):
    ADJ = {"entry": ["living"], "living": ["kitchen", "entry"],
           "kitchen": ["living"], "bed_main": []}
    ROOMS = ["entry", "living", "kitchen", "bed_main"]

    def test_check_statuses_named(self):
        # Declared in either direction verifies; the reversed
        # restatement of the same pair is one citation, not two.
        verified = program_evidence_adjacency_check(
            "adjacent(room:living,room:kitchen) and again "
            "adjacent(room:kitchen, room:living)",
            self.ADJ, self.ROOMS)
        self.assertEqual(verified["status"], "verified")
        self.assertEqual(verified["cited_pairs"],
                         [["living", "kitchen"]])
        self.assertEqual(verified["verified_pairs"],
                         [["living", "kitchen"]])
        # Both rooms real, pair never declared: named, with
        # the pair listed -- the claim increment 105 could
        # not catch.
        undeclared = program_evidence_adjacency_check(
            "adjacent(room:living,room:bed_main)",
            self.ADJ, self.ROOMS)
        self.assertEqual(undeclared["status"],
                         "undeclared_adjacency_cited")
        self.assertEqual(undeclared["undeclared_pairs"],
                         [["living", "bed_main"]])
        # Self-adjacency can never be declared, so it reads
        # undeclared, not verified.
        self.assertEqual(
            program_evidence_adjacency_check(
                "adjacent(room:living,room:living)",
                self.ADJ, self.ROOMS)["status"],
            "undeclared_adjacency_cited")
        unknown = program_evidence_adjacency_check(
            "adjacent(room:living,room:sky_garden)",
            self.ADJ, self.ROOMS)
        self.assertEqual(unknown["status"], "unknown_room_cited")
        self.assertEqual(unknown["unknown_room_ids"],
                         ["sky_garden"])
        self.assertEqual(unknown["unknown_pairs"],
                         [["living", "sky_garden"]])
        # No adjacency statement is counted, not failed:
        # evidence may rest on area/daylight instead. Free
        # text claiming adjacency without the syntax is the
        # same unparseable state, named as such.
        self.assertEqual(
            program_evidence_adjacency_check(
                "room:living 40m2 south daylight",
                self.ADJ, self.ROOMS)["status"],
            "no_adjacency_citation")
        self.assertEqual(
            program_evidence_adjacency_check(
                "living adjacent to kitchen",
                self.ADJ, self.ROOMS)["status"],
            "no_adjacency_citation")
        # Citations present but no program named: never
        # implied verified.
        self.assertEqual(
            program_evidence_adjacency_check(
                "adjacent(room:living,room:kitchen)",
                None, None)["status"],
            "program_unavailable")

    def test_receipt_counts_check_separately_status_kept(self):
        def rep(gid, evidence):
            return GeneDeepeningReport(
                gene_id=gid, deepening="deepened",
                program_evidence=evidence)
        receipt = gene_deepening_self_report_receipt(
            "neo_chinese",
            [rep("roof_hierarchy",
                 "adjacent(room:living,room:kitchen) hall"),
             rep("corridor_gallery",
                 "adjacent(room:living,room:bed_main) gallery"),
             rep("axis_courtyard", "room:living axis, no "
                                   "adjacency statement")],
            consulted=True, basis="test",
            supplied_partial_ids=["roof_hierarchy",
                                  "corridor_gallery",
                                  "axis_courtyard"],
            program_room_ids=self.ROOMS,
            program_adjacencies=self.ADJ)
        # Classification unchanged by the adjacency check:
        # the undeclared-pair claim is still self_reported,
        # named beside it, and the room check is its own
        # count (all three cite only real rooms).
        self.assertEqual(
            {r["gene_id"]: r["status"]
             for r in receipt["reports"]},
            {"roof_hierarchy": "self_reported",
             "corridor_gallery": "self_reported",
             "axis_courtyard": "self_reported"})
        self.assertEqual(
            receipt["evidence_adjacency_check_counts"], {
                "verified": 1,
                "undeclared_adjacency_cited": 1,
                "unknown_room_cited": 0,
                "no_adjacency_citation": 1,
                "program_unavailable": 0})
        self.assertEqual(receipt["evidence_room_check_counts"]
                         ["verified"], 3)
        self.assertEqual(receipt["program_adjacencies"],
                         self.ADJ)
        gene_row = [r for r in receipt["genes"]
                    if r["gene_id"] == "corridor_gallery"][0]
        self.assertEqual(
            gene_row["evidence_adjacency_check"]
            ["undeclared_pairs"], [["living", "bed_main"]])
        self.assertIn("adjacent_to declaration exists",
                      receipt["note"])
        # A malformed declared map is a caller bug, refused
        # by name rather than silently checked against.
        for bad in ({"living": ["living"]},
                    {"living": ["kitchen", "kitchen"]},
                    {"living": ["sky_garden"]},
                    {"sky_garden": ["living"]}):
            with self.assertRaises(ValueError):
                gene_deepening_self_report_receipt(
                    "neo_chinese", [], consulted=True,
                    basis="test", program_room_ids=self.ROOMS,
                    program_adjacencies=bad)

    def test_fake_provider_true_and_false_adjacency_named(self):
        # Fake provider (mock translate, house program:
        # living declares kitchen/entry, bed_main declares
        # nothing): one credited claim stating a declared
        # adjacency, one stating an undeclared pair of real
        # rooms. The false-adjacency claim keeps its
        # self_reported status and gains a named degradation;
        # the verified one gains none.
        session = ArchitectSession()
        translation = ProgramTranslation(
            program=house(), capability_gaps=[],
            gene_deepening_reports=(
                GeneDeepeningReport(
                    gene_id="roof_hierarchy",
                    deepening="main hall raised",
                    program_evidence=(
                        "adjacent(room:living,room:kitchen) "
                        "raised hall")),
                GeneDeepeningReport(
                    gene_id="corridor_gallery",
                    deepening="gallery around court",
                    program_evidence=(
                        "adjacent(room:living,room:bed_main) "
                        "gallery"))))
        with mock.patch.object(
                agent, "translate_description",
                return_value=translation):
            result = session.design(DesignBrief(
                prompt="中式合院住宅", use_llm=True))
        receipt = result.decision.gene_deepening_self_report
        self.assertEqual(
            receipt["program_adjacencies"]["living"],
            ["kitchen", "entry"])
        checks = {r["gene_id"]: r["evidence_adjacency_check"]
                  for r in receipt["reports"]}
        self.assertEqual(checks["roof_hierarchy"]["status"],
                         "verified")
        self.assertEqual(receipt["counts"]["self_reported"], 2)
        self.assertEqual(checks["corridor_gallery"]["status"],
                         "undeclared_adjacency_cited")
        self.assertEqual(
            checks["corridor_gallery"]["undeclared_pairs"],
            [["living", "bed_main"]])
        self.assertTrue(any(
            "corridor_gallery" in d.detail
            and "undeclared_adjacency_cited" in d.detail
            for d in result.degradations))
        self.assertFalse(any(
            "roof_hierarchy" in d.detail
            and "adjacency" in d.detail
            for d in result.degradations))
        self.assertTrue(any(
            "evidence adjacency statements checked separately"
            in a for a in result.decision.assumptions))


class TestEvidenceDaylightCheck(unittest.TestCase):
    DAY = {"entry": False, "living": True, "kitchen": True,
           "bed_main": True, "bath": False}
    ROOMS = ["entry", "living", "kitchen", "bed_main", "bath"]

    def test_check_statuses_named(self):
        # Declared value restated verifies; the same statement
        # repeated is one citation, not two.
        verified = program_evidence_daylight_check(
            "daylight(room:living)=true and again "
            "daylight(room:living) = true, "
            "daylight(room:bath)=false",
            self.DAY, self.ROOMS)
        self.assertEqual(verified["status"], "verified")
        self.assertEqual(verified["cited_statements"], [
            {"room_id": "living", "needs_daylight": True},
            {"room_id": "bath", "needs_daylight": False}])
        # Real room, opposite of its declaration: named, with
        # the declared value listed -- the claim increments
        # 105/106 could not catch.
        mismatched = program_evidence_daylight_check(
            "daylight(room:bath)=true", self.DAY, self.ROOMS)
        self.assertEqual(mismatched["status"],
                         "mismatched_daylight_cited")
        self.assertEqual(mismatched["mismatched_statements"], [
            {"room_id": "bath", "needs_daylight": True,
             "declared_needs_daylight": False}])
        # Citing the same room both ways must contradict the
        # declaration once: mismatched, never verified.
        self.assertEqual(
            program_evidence_daylight_check(
                "daylight(room:living)=true "
                "daylight(room:living)=false",
                self.DAY, self.ROOMS)["status"],
            "mismatched_daylight_cited")
        unknown = program_evidence_daylight_check(
            "daylight(room:sky_garden)=true",
            self.DAY, self.ROOMS)
        self.assertEqual(unknown["status"],
                         "unknown_room_cited")
        self.assertEqual(unknown["unknown_room_ids"],
                         ["sky_garden"])
        # No daylight statement is counted, not failed:
        # evidence may rest on area/adjacency instead. Free
        # text claiming daylight without the syntax is the
        # same unparseable state, named as such.
        self.assertEqual(
            program_evidence_daylight_check(
                "adjacent(room:living,room:kitchen) 40m2",
                self.DAY, self.ROOMS)["status"],
            "no_daylight_citation")
        self.assertEqual(
            program_evidence_daylight_check(
                "living needs daylight",
                self.DAY, self.ROOMS)["status"],
            "no_daylight_citation")
        # Statements present but no program named: never
        # implied verified.
        self.assertEqual(
            program_evidence_daylight_check(
                "daylight(room:living)=true",
                None, None)["status"],
            "program_unavailable")

    def test_receipt_counts_check_separately_status_kept(self):
        def rep(gid, evidence):
            return GeneDeepeningReport(
                gene_id=gid, deepening="deepened",
                program_evidence=evidence)
        receipt = gene_deepening_self_report_receipt(
            "neo_chinese",
            [rep("roof_hierarchy",
                 "daylight(room:living)=true hall"),
             rep("corridor_gallery",
                 "daylight(room:bath)=true gallery"),
             rep("axis_courtyard", "room:living axis, no "
                                   "daylight statement")],
            consulted=True, basis="test",
            supplied_partial_ids=["roof_hierarchy",
                                  "corridor_gallery",
                                  "axis_courtyard"],
            program_room_ids=self.ROOMS,
            program_daylight=self.DAY)
        # Classification unchanged by the daylight check:
        # the mismatched claim is still self_reported, named
        # beside it, and the room check is its own count
        # (all three cite only real rooms).
        self.assertEqual(
            {r["gene_id"]: r["status"]
             for r in receipt["reports"]},
            {"roof_hierarchy": "self_reported",
             "corridor_gallery": "self_reported",
             "axis_courtyard": "self_reported"})
        self.assertEqual(
            receipt["evidence_daylight_check_counts"], {
                "verified": 1,
                "mismatched_daylight_cited": 1,
                "unknown_room_cited": 0,
                "no_daylight_citation": 1,
                "program_unavailable": 0})
        self.assertEqual(receipt["evidence_room_check_counts"]
                         ["verified"], 3)
        self.assertEqual(receipt["program_daylight"], self.DAY)
        gene_row = [r for r in receipt["genes"]
                    if r["gene_id"] == "corridor_gallery"][0]
        self.assertEqual(
            gene_row["evidence_daylight_check"]
            ["mismatched_statements"],
            [{"room_id": "bath", "needs_daylight": True,
              "declared_needs_daylight": False}])
        self.assertIn("needs_daylight declaration matches",
                      receipt["note"])
        # A malformed declared map is a caller bug, refused
        # by name rather than silently checked against (an
        # int 0/1 is not the bool program contract).
        for bad in ({"living": 1}, {"living": "true"},
                    {"sky_garden": True}):
            with self.assertRaises(ValueError):
                gene_deepening_self_report_receipt(
                    "neo_chinese", [], consulted=True,
                    basis="test", program_room_ids=self.ROOMS,
                    program_daylight=bad)

    def test_fake_provider_true_and_false_daylight_named(self):
        # Fake provider (mock translate, house program:
        # living needs_daylight=True, bath False): one
        # credited claim stating the declared value, one
        # stating the opposite for a real room. The
        # false-daylight claim keeps its self_reported status
        # and gains a named degradation; the verified one
        # gains none.
        session = ArchitectSession()
        translation = ProgramTranslation(
            program=house(), capability_gaps=[],
            gene_deepening_reports=(
                GeneDeepeningReport(
                    gene_id="roof_hierarchy",
                    deepening="main hall raised",
                    program_evidence=(
                        "daylight(room:living)=true "
                        "raised hall")),
                GeneDeepeningReport(
                    gene_id="corridor_gallery",
                    deepening="gallery around court",
                    program_evidence=(
                        "daylight(room:bath)=true gallery"))))
        with mock.patch.object(
                agent, "translate_description",
                return_value=translation):
            result = session.design(DesignBrief(
                prompt="中式合院住宅", use_llm=True))
        receipt = result.decision.gene_deepening_self_report
        self.assertIs(receipt["program_daylight"]["living"],
                      True)
        self.assertIs(receipt["program_daylight"]["bath"],
                      False)
        checks = {r["gene_id"]: r["evidence_daylight_check"]
                  for r in receipt["reports"]}
        self.assertEqual(checks["roof_hierarchy"]["status"],
                         "verified")
        self.assertEqual(receipt["counts"]["self_reported"], 2)
        self.assertEqual(checks["corridor_gallery"]["status"],
                         "mismatched_daylight_cited")
        self.assertEqual(
            checks["corridor_gallery"]
            ["mismatched_statements"],
            [{"room_id": "bath", "needs_daylight": True,
              "declared_needs_daylight": False}])
        self.assertTrue(any(
            "corridor_gallery" in d.detail
            and "mismatched_daylight_cited" in d.detail
            for d in result.degradations))
        self.assertFalse(any(
            "roof_hierarchy" in d.detail
            and "daylight" in d.detail
            for d in result.degradations))
        self.assertTrue(any(
            "evidence daylight statements checked separately"
            in a for a in result.decision.assumptions))


class TestEvidenceAreaCheck(unittest.TestCase):
    AREAS = {"entry": 6, "living": 28, "kitchen": 12,
             "bed_main": 16, "bath": 6}
    ROOMS = ["entry", "living", "kitchen", "bed_main", "bath"]

    def test_check_statuses_and_tolerance_named(self):
        # Declared area restated verifies (m2 suffix optional);
        # the same statement repeated is one citation.
        verified = program_evidence_area_check(
            "area(room:living)=28m2 and again "
            "area(room:living) = 28, area(room:bath)=6.04",
            self.AREAS, self.ROOMS)
        self.assertEqual(verified["status"], "verified")
        self.assertEqual(verified["cited_statements"], [
            {"room_id": "living", "area_m2": 28.0},
            {"room_id": "bath", "area_m2": 6.04}])
        self.assertEqual(verified["tolerance"],
                         {"abs_m2": 0.05, "rel": 0.005})
        # Predeclared tolerance max(0.05, 0.5%): living 28 ->
        # 0.14, so 28.14 verifies and 28.2 does not; bath 6 ->
        # 0.05 floor, so 6.06 does not. Boundary is the
        # tolerance written before any LLM run, not fitted.
        self.assertEqual(
            program_evidence_area_check(
                "area(room:living)=28.14",
                self.AREAS, self.ROOMS)["status"], "verified")
        mismatched = program_evidence_area_check(
            "area(room:living)=40", self.AREAS, self.ROOMS)
        self.assertEqual(mismatched["status"],
                         "mismatched_area_cited")
        self.assertEqual(mismatched["mismatched_statements"], [
            {"room_id": "living", "area_m2": 40.0,
             "declared_target_area_m2": 28.0,
             "tolerance_m2": 0.14}])
        self.assertEqual(
            program_evidence_area_check(
                "area(room:bath)=6.06",
                self.AREAS, self.ROOMS)["status"],
            "mismatched_area_cited")
        # Citing the same room at two areas farther apart
        # than tolerance must mismatch once.
        self.assertEqual(
            program_evidence_area_check(
                "area(room:living)=28 area(room:living)=40",
                self.AREAS, self.ROOMS)["status"],
            "mismatched_area_cited")
        unknown = program_evidence_area_check(
            "area(room:sky_garden)=20", self.AREAS, self.ROOMS)
        self.assertEqual(unknown["status"],
                         "unknown_room_cited")
        self.assertEqual(unknown["unknown_room_ids"],
                         ["sky_garden"])
        # No area statement is counted, not failed: evidence
        # may rest on adjacency/daylight instead. Free text
        # claiming an area without the syntax is the same
        # unparseable state, named as such.
        self.assertEqual(
            program_evidence_area_check(
                "adjacent(room:living,room:kitchen) big hall",
                self.AREAS, self.ROOMS)["status"],
            "no_area_citation")
        self.assertEqual(
            program_evidence_area_check(
                "living 40m2", self.AREAS, self.ROOMS)["status"],
            "no_area_citation")
        self.assertEqual(
            program_evidence_area_check(
                "area(room:living)=28", None, None)["status"],
            "program_unavailable")

    def test_receipt_counts_check_separately_status_kept(self):
        def rep(gid, evidence):
            return GeneDeepeningReport(
                gene_id=gid, deepening="deepened",
                program_evidence=evidence)
        receipt = gene_deepening_self_report_receipt(
            "neo_chinese",
            [rep("roof_hierarchy",
                 "area(room:living)=28 hall"),
             rep("corridor_gallery",
                 "area(room:bath)=12 gallery"),
             rep("axis_courtyard", "room:living axis, no "
                                   "area statement")],
            consulted=True, basis="test",
            supplied_partial_ids=["roof_hierarchy",
                                  "corridor_gallery",
                                  "axis_courtyard"],
            program_room_ids=self.ROOMS,
            program_areas=self.AREAS)
        self.assertEqual(
            {r["gene_id"]: r["status"]
             for r in receipt["reports"]},
            {"roof_hierarchy": "self_reported",
             "corridor_gallery": "self_reported",
             "axis_courtyard": "self_reported"})
        self.assertEqual(
            receipt["evidence_area_check_counts"], {
                "verified": 1,
                "mismatched_area_cited": 1,
                "unknown_room_cited": 0,
                "no_area_citation": 1,
                "program_unavailable": 0})
        self.assertEqual(receipt["evidence_room_check_counts"]
                         ["verified"], 3)
        self.assertEqual(receipt["program_areas"],
                         {k: float(v)
                          for k, v in self.AREAS.items()})
        gene_row = [r for r in receipt["genes"]
                    if r["gene_id"] == "corridor_gallery"][0]
        self.assertEqual(
            gene_row["evidence_area_check"]
            ["mismatched_statements"],
            [{"room_id": "bath", "area_m2": 12.0,
              "declared_target_area_m2": 6.0,
              "tolerance_m2": 0.05}])
        self.assertIn("target_area_m2 declaration matches",
                      receipt["note"])
        # Malformed declared map refused by name (bool,
        # non-positive, non-finite, program-external room).
        for bad in ({"living": True}, {"living": 0},
                    {"living": -3}, {"living": float("inf")},
                    {"living": "28"}, {"sky_garden": 20}):
            with self.assertRaises(ValueError):
                gene_deepening_self_report_receipt(
                    "neo_chinese", [], consulted=True,
                    basis="test", program_room_ids=self.ROOMS,
                    program_areas=bad)

    def test_fake_provider_true_and_false_area_named(self):
        # Fake provider (house program: living 28, bath 6):
        # credited claim stating the declared area, one
        # stating double bath's. False-area claim keeps
        # self_reported and gains a named degradation.
        session = ArchitectSession()
        translation = ProgramTranslation(
            program=house(), capability_gaps=[],
            gene_deepening_reports=(
                GeneDeepeningReport(
                    gene_id="roof_hierarchy",
                    deepening="main hall raised",
                    program_evidence=(
                        "area(room:living)=28 raised hall")),
                GeneDeepeningReport(
                    gene_id="corridor_gallery",
                    deepening="gallery around court",
                    program_evidence=(
                        "area(room:bath)=12 gallery"))))
        with mock.patch.object(
                agent, "translate_description",
                return_value=translation):
            result = session.design(DesignBrief(
                prompt="中式合院住宅", use_llm=True))
        receipt = result.decision.gene_deepening_self_report
        self.assertEqual(receipt["program_areas"]["living"],
                         28.0)
        self.assertEqual(receipt["program_areas"]["bath"], 6.0)
        checks = {r["gene_id"]: r["evidence_area_check"]
                  for r in receipt["reports"]}
        self.assertEqual(checks["roof_hierarchy"]["status"],
                         "verified")
        self.assertEqual(receipt["counts"]["self_reported"], 2)
        self.assertEqual(checks["corridor_gallery"]["status"],
                         "mismatched_area_cited")
        self.assertEqual(
            checks["corridor_gallery"]
            ["mismatched_statements"],
            [{"room_id": "bath", "area_m2": 12.0,
              "declared_target_area_m2": 6.0,
              "tolerance_m2": 0.05}])
        self.assertTrue(any(
            "corridor_gallery" in d.detail
            and "mismatched_area_cited" in d.detail
            for d in result.degradations))
        self.assertFalse(any(
            "roof_hierarchy" in d.detail
            and "area" in d.detail
            for d in result.degradations))
        self.assertTrue(any(
            "evidence area statements checked separately"
            in a for a in result.decision.assumptions))



if __name__ == "__main__":
    unittest.main()


class TestEvidenceFloorCheck(unittest.TestCase):
    FLOORS = {"entry": 0, "living": 0, "kitchen": 0,
              "bed_main": 1, "bath": 1}
    ROOMS = ["entry", "living", "kitchen", "bed_main", "bath"]

    def test_check_statuses_named(self):
        # Declared floor restated verifies exactly; the same
        # statement repeated is one citation. Floor is
        # discrete: no tolerance, 0 is ground.
        verified = program_evidence_floor_check(
            "floor(room:living)=0 and again "
            "floor(room:living) = 0, floor(room:bed_main)=1",
            self.FLOORS, self.ROOMS)
        self.assertEqual(verified["status"], "verified")
        self.assertEqual(verified["cited_statements"], [
            {"room_id": "living", "floor": 0},
            {"room_id": "bed_main", "floor": 1}])
        mismatched = program_evidence_floor_check(
            "floor(room:bath)=0", self.FLOORS, self.ROOMS)
        self.assertEqual(mismatched["status"],
                         "mismatched_floor_cited")
        self.assertEqual(mismatched["mismatched_statements"], [
            {"room_id": "bath", "floor": 0,
             "declared_floor": 1}])
        # Citing the same room at two floors must mismatch
        # once; a negative cited floor never matches a
        # declared int >= 0.
        self.assertEqual(
            program_evidence_floor_check(
                "floor(room:living)=0 floor(room:living)=1",
                self.FLOORS, self.ROOMS)["status"],
            "mismatched_floor_cited")
        self.assertEqual(
            program_evidence_floor_check(
                "floor(room:living)=-1",
                self.FLOORS, self.ROOMS)["status"],
            "mismatched_floor_cited")
        unknown = program_evidence_floor_check(
            "floor(room:sky_garden)=2", self.FLOORS, self.ROOMS)
        self.assertEqual(unknown["status"],
                         "unknown_room_cited")
        self.assertEqual(unknown["unknown_room_ids"],
                         ["sky_garden"])
        # No floor statement is counted, not failed: evidence
        # may rest on adjacency/daylight/area instead, and a
        # single-storey program may never need the floor.
        # Free text claiming upstairs without the syntax is
        # the same unparseable state, named as such.
        self.assertEqual(
            program_evidence_floor_check(
                "area(room:living)=28 big hall",
                self.FLOORS, self.ROOMS)["status"],
            "no_floor_citation")
        self.assertEqual(
            program_evidence_floor_check(
                "bedrooms upstairs", self.FLOORS,
                self.ROOMS)["status"],
            "no_floor_citation")
        self.assertEqual(
            program_evidence_floor_check(
                "floor(room:living)=0", None, None)["status"],
            "program_unavailable")

    def test_receipt_counts_check_separately_status_kept(self):
        def rep(gid, evidence):
            return GeneDeepeningReport(
                gene_id=gid, deepening="deepened",
                program_evidence=evidence)
        receipt = gene_deepening_self_report_receipt(
            "neo_chinese",
            [rep("roof_hierarchy",
                 "floor(room:living)=0 hall"),
             rep("corridor_gallery",
                 "floor(room:bath)=0 gallery"),
             rep("axis_courtyard", "room:living axis, no "
                                   "floor statement")],
            consulted=True, basis="test",
            supplied_partial_ids=["roof_hierarchy",
                                  "corridor_gallery",
                                  "axis_courtyard"],
            program_room_ids=self.ROOMS,
            program_floors=self.FLOORS)
        self.assertEqual(
            {r["gene_id"]: r["status"]
             for r in receipt["reports"]},
            {"roof_hierarchy": "self_reported",
             "corridor_gallery": "self_reported",
             "axis_courtyard": "self_reported"})
        self.assertEqual(
            receipt["evidence_floor_check_counts"], {
                "verified": 1,
                "mismatched_floor_cited": 1,
                "unknown_room_cited": 0,
                "no_floor_citation": 1,
                "program_unavailable": 0})
        self.assertEqual(receipt["evidence_room_check_counts"]
                         ["verified"], 3)
        self.assertEqual(receipt["program_floors"],
                         self.FLOORS)
        gene_row = [r for r in receipt["genes"]
                    if r["gene_id"] == "corridor_gallery"][0]
        self.assertEqual(
            gene_row["evidence_floor_check"]
            ["mismatched_statements"],
            [{"room_id": "bath", "floor": 0,
              "declared_floor": 1}])
        self.assertIn("floor declaration matches exactly",
                      receipt["note"])
        # Malformed declared map refused by name (bool,
        # float, negative, program-external room).
        for bad in ({"living": True}, {"living": 0.0},
                    {"living": -1}, {"living": "0"},
                    {"sky_garden": 2}):
            with self.assertRaises(ValueError):
                gene_deepening_self_report_receipt(
                    "neo_chinese", [], consulted=True,
                    basis="test", program_room_ids=self.ROOMS,
                    program_floors=bad)

    def test_fake_provider_true_and_false_floor_named(self):
        # Fake provider (house program: every room floor 0):
        # credited claim stating the declared floor, one
        # stating bath upstairs. False-floor claim keeps
        # self_reported and gains a named degradation.
        session = ArchitectSession()
        translation = ProgramTranslation(
            program=house(), capability_gaps=[],
            gene_deepening_reports=(
                GeneDeepeningReport(
                    gene_id="roof_hierarchy",
                    deepening="main hall raised",
                    program_evidence=(
                        "floor(room:living)=0 raised hall")),
                GeneDeepeningReport(
                    gene_id="corridor_gallery",
                    deepening="gallery around court",
                    program_evidence=(
                        "floor(room:bath)=1 gallery"))))
        with mock.patch.object(
                agent, "translate_description",
                return_value=translation):
            result = session.design(DesignBrief(
                prompt="中式合院住宅", use_llm=True))
        receipt = result.decision.gene_deepening_self_report
        self.assertEqual(receipt["program_floors"]["living"], 0)
        self.assertEqual(receipt["program_floors"]["bath"], 0)
        checks = {r["gene_id"]: r["evidence_floor_check"]
                  for r in receipt["reports"]}
        self.assertEqual(checks["roof_hierarchy"]["status"],
                         "verified")
        self.assertEqual(receipt["counts"]["self_reported"], 2)
        self.assertEqual(checks["corridor_gallery"]["status"],
                         "mismatched_floor_cited")
        self.assertEqual(
            checks["corridor_gallery"]
            ["mismatched_statements"],
            [{"room_id": "bath", "floor": 1,
              "declared_floor": 0}])
        self.assertTrue(any(
            "corridor_gallery" in d.detail
            and "mismatched_floor_cited" in d.detail
            for d in result.degradations))
        self.assertFalse(any(
            "roof_hierarchy" in d.detail
            and "floor" in d.detail
            for d in result.degradations))
        self.assertTrue(any(
            "evidence floor statements checked separately"
            in a for a in result.decision.assumptions))


class TestEvidenceEntranceEdgeCheck(unittest.TestCase):
    def test_check_statuses_named(self):
        # Declared edge restated verifies exactly; the same
        # statement repeated is one citation. The edge is
        # discrete: no tolerance.
        verified = program_evidence_entrance_edge_check(
            "entrance_edge=south and again "
            "entrance_edge = south, court on the street",
            "south")
        self.assertEqual(verified["status"], "verified")
        self.assertEqual(verified["cited_statements"], [
            {"entrance_edge": "south"}])
        mismatched = program_evidence_entrance_edge_check(
            "entrance_edge=north", "south")
        self.assertEqual(mismatched["status"],
                         "mismatched_entrance_edge_cited")
        self.assertEqual(mismatched["mismatched_statements"], [
            {"entrance_edge": "north",
             "declared_entrance_edge": "south"}])
        # Citing two different edges must mismatch at least
        # once; against a third declared edge both are
        # listed.
        double = program_evidence_entrance_edge_check(
            "entrance_edge=south entrance_edge=north", "east")
        self.assertEqual(double["status"],
                         "mismatched_entrance_edge_cited")
        self.assertEqual(
            [s["entrance_edge"]
             for s in double["mismatched_statements"]],
            ["south", "north"])
        # No entrance-edge statement is counted, not failed:
        # evidence may rest on adjacency/daylight/area/floor
        # instead. Free text, an uppercase value and a
        # longer prefixed name are not statements and never
        # impersonate one.
        for evidence in ("floor(room:living)=0 big hall",
                         "entrance from the south street",
                         "entrance_edge=SOUTH",
                         "site_entrance_edge=south",
                         "entrance_edge=southern"):
            self.assertEqual(
                program_evidence_entrance_edge_check(
                    evidence, "south")["status"],
                "no_entrance_edge_citation", evidence)
        self.assertEqual(
            program_evidence_entrance_edge_check(
                "entrance_edge=south", None)["status"],
            "program_unavailable")

    def test_receipt_counts_check_separately_status_kept(self):
        def rep(gid, evidence):
            return GeneDeepeningReport(
                gene_id=gid, deepening="deepened",
                program_evidence=evidence)
        receipt = gene_deepening_self_report_receipt(
            "neo_chinese",
            [rep("roof_hierarchy",
                 "room:living entrance_edge=south hall"),
             rep("corridor_gallery",
                 "room:living entrance_edge=north gallery"),
             rep("axis_courtyard", "room:living axis, no "
                                   "entrance statement")],
            consulted=True, basis="test",
            supplied_partial_ids=["roof_hierarchy",
                                  "corridor_gallery",
                                  "axis_courtyard"],
            program_room_ids=["living"],
            program_entrance_edge="south")
        self.assertEqual(
            {r["gene_id"]: r["status"]
             for r in receipt["reports"]},
            {"roof_hierarchy": "self_reported",
             "corridor_gallery": "self_reported",
             "axis_courtyard": "self_reported"})
        self.assertEqual(
            receipt["evidence_entrance_edge_check_counts"], {
                "verified": 1,
                "mismatched_entrance_edge_cited": 1,
                "no_entrance_edge_citation": 1,
                "program_unavailable": 0})
        self.assertEqual(receipt["program_entrance_edge"],
                         "south")
        gene_row = [r for r in receipt["genes"]
                    if r["gene_id"] == "corridor_gallery"][0]
        self.assertEqual(
            gene_row["evidence_entrance_edge_check"]
            ["mismatched_statements"],
            [{"entrance_edge": "north",
              "declared_entrance_edge": "south"}])
        self.assertIn("entrance-edge statement proves",
                      receipt["note"])
        # Malformed declared value refused by name (unknown
        # string, uppercase, non-string types).
        for bad in ("up", "South", "", 3, True, ["south"]):
            with self.assertRaises(ValueError):
                gene_deepening_self_report_receipt(
                    "neo_chinese", [], consulted=True,
                    basis="test", program_entrance_edge=bad)

    def test_fake_provider_true_and_false_edge_named(self):
        # Fake provider (house program: entrance_edge south):
        # credited claim stating the declared edge, one
        # stating north. False-edge claim keeps
        # self_reported and gains a named degradation; the
        # no-citation state is not degraded (covered by the
        # counts test above).
        session = ArchitectSession()
        translation = ProgramTranslation(
            program=house(), capability_gaps=[],
            gene_deepening_reports=(
                GeneDeepeningReport(
                    gene_id="roof_hierarchy",
                    deepening="main hall raised",
                    program_evidence=(
                        "entrance_edge=south raised hall")),
                GeneDeepeningReport(
                    gene_id="corridor_gallery",
                    deepening="gallery around court",
                    program_evidence=(
                        "entrance_edge=north gallery"))))
        with mock.patch.object(
                agent, "translate_description",
                return_value=translation):
            result = session.design(DesignBrief(
                prompt="中式合院住宅", use_llm=True))
        receipt = result.decision.gene_deepening_self_report
        self.assertEqual(receipt["program_entrance_edge"],
                         "south")
        checks = {r["gene_id"]:
                  r["evidence_entrance_edge_check"]
                  for r in receipt["reports"]}
        self.assertEqual(checks["roof_hierarchy"]["status"],
                         "verified")
        self.assertEqual(receipt["counts"]["self_reported"], 2)
        self.assertEqual(checks["corridor_gallery"]["status"],
                         "mismatched_entrance_edge_cited")
        self.assertEqual(
            checks["corridor_gallery"]
            ["mismatched_statements"],
            [{"entrance_edge": "north",
              "declared_entrance_edge": "south"}])
        self.assertTrue(any(
            "corridor_gallery" in d.detail
            and "mismatched_entrance_edge_cited" in d.detail
            for d in result.degradations))
        self.assertFalse(any(
            "roof_hierarchy" in d.detail
            and "entrance" in d.detail
            for d in result.degradations))
        self.assertTrue(any(
            "evidence entrance edge statements checked "
            "separately" in a
            for a in result.decision.assumptions))


class TestEvidenceSiteCheck(unittest.TestCase):
    SITE = {"width_m": 12.0, "depth_m": 10.0,
            "max_floors": 1}

    def test_check_statuses_named(self):
        # Declared values restated verify: width/depth
        # within the predeclared tolerance max(0.05 m,
        # 0.5% of declared) -- 12.06 is exactly 0.5% over
        # 12.0, 10.04 within the 0.05 m floor; floors is
        # discrete, exact only. Same statement repeated is
        # one citation.
        verified = program_evidence_site_check(
            "site_width_m=12.06 site_depth_m=10.04 "
            "site_floors=1 and again site_width_m = 12.06",
            self.SITE)
        self.assertEqual(verified["status"], "verified")
        self.assertEqual(verified["cited_statements"], [
            {"field": "site_width_m", "value": 12.06},
            {"field": "site_depth_m", "value": 10.04},
            {"field": "site_floors", "value": 1}])
        mismatched = program_evidence_site_check(
            "site_width_m=15 site_floors=3", self.SITE)
        self.assertEqual(mismatched["status"],
                         "mismatched_site_cited")
        self.assertEqual(mismatched["mismatched_statements"],
                         [
            {"field": "site_width_m", "value": 15.0,
             "declared_value_m": 12.0, "tolerance_m": 0.06},
            {"field": "site_floors", "value": 3,
             "declared_max_floors": 1}])
        # Citing the same field at two values farther apart
        # than tolerance allows must mismatch at least once.
        double = program_evidence_site_check(
            "site_depth_m=10 site_depth_m=14", self.SITE)
        self.assertEqual(double["status"],
                         "mismatched_site_cited")
        self.assertEqual(
            [st["value"]
             for st in double["mismatched_statements"]],
            [14.0])
        # No site statement is counted, not failed:
        # evidence may rest on rooms/adjacency/daylight/
        # area/floor/entrance edge instead. Free text, a
        # longer prefixed name and a fractional floor count
        # are not statements and never impersonate one.
        for evidence in ("entrance_edge=south big hall",
                         "a 12 by 10 metre lot, one storey",
                         "lot_site_width_m=12",
                         "site_floors=1.5",
                         "site_width=12"):
            self.assertEqual(
                program_evidence_site_check(
                    evidence, self.SITE)["status"],
                "no_site_citation", evidence)
        self.assertEqual(
            program_evidence_site_check(
                "site_width_m=12", None)["status"],
            "program_unavailable")

    def test_receipt_counts_check_separately_status_kept(self):
        def rep(gid, evidence):
            return GeneDeepeningReport(
                gene_id=gid, deepening="deepened",
                program_evidence=evidence)
        receipt = gene_deepening_self_report_receipt(
            "neo_chinese",
            [rep("roof_hierarchy",
                 "room:living site_width_m=12 hall"),
             rep("corridor_gallery",
                 "room:living site_floors=3 gallery"),
             rep("axis_courtyard", "room:living axis, no "
                                   "site statement")],
            consulted=True, basis="test",
            supplied_partial_ids=["roof_hierarchy",
                                  "corridor_gallery",
                                  "axis_courtyard"],
            program_room_ids=["living"],
            program_site=self.SITE)
        self.assertEqual(
            {r["gene_id"]: r["status"]
             for r in receipt["reports"]},
            {"roof_hierarchy": "self_reported",
             "corridor_gallery": "self_reported",
             "axis_courtyard": "self_reported"})
        self.assertEqual(
            receipt["evidence_site_check_counts"], {
                "verified": 1,
                "mismatched_site_cited": 1,
                "no_site_citation": 1,
                "program_unavailable": 0})
        self.assertEqual(receipt["program_site"], self.SITE)
        gene_row = [r for r in receipt["genes"]
                    if r["gene_id"] == "corridor_gallery"][0]
        self.assertEqual(
            gene_row["evidence_site_check"]
            ["mismatched_statements"],
            [{"field": "site_floors", "value": 3,
              "declared_max_floors": 1}])
        self.assertIn("verified site statement proves",
                      receipt["note"])
        # Malformed declared values refused by name
        # (missing/extra key, bool/non-positive/non-finite
        # dimension, non-int or < 1 max_floors).
        for bad in ({"width_m": 12.0, "depth_m": 10.0},
                    {**self.SITE, "area_m2": 120.0},
                    {**self.SITE, "width_m": True},
                    {**self.SITE, "width_m": 0},
                    {**self.SITE, "depth_m": float("inf")},
                    {**self.SITE, "max_floors": 0},
                    {**self.SITE, "max_floors": 1.5},
                    "12x10"):
            with self.assertRaises(ValueError):
                gene_deepening_self_report_receipt(
                    "neo_chinese", [], consulted=True,
                    basis="test", program_site=bad)

    def test_fake_provider_true_and_false_site_named(self):
        # Fake provider (house program: site 12.0 x 10.0,
        # max_floors 1): credited claim stating the
        # declared width and floor cap, one stating a
        # 15 m width and 3 floors. False-site claim keeps
        # self_reported and gains a named degradation; the
        # no-citation state is not degraded (covered by
        # the counts test above).
        session = ArchitectSession()
        translation = ProgramTranslation(
            program=house(), capability_gaps=[],
            gene_deepening_reports=(
                GeneDeepeningReport(
                    gene_id="roof_hierarchy",
                    deepening="main hall raised",
                    program_evidence=(
                        "site_width_m=12 site_floors=1 "
                        "raised hall")),
                GeneDeepeningReport(
                    gene_id="corridor_gallery",
                    deepening="gallery around court",
                    program_evidence=(
                        "site_width_m=15 site_floors=3 "
                        "gallery"))))
        with mock.patch.object(
                agent, "translate_description",
                return_value=translation):
            result = session.design(DesignBrief(
                prompt="中式合院住宅", use_llm=True))
        receipt = result.decision.gene_deepening_self_report
        self.assertEqual(receipt["program_site"],
                         {"width_m": 12.0, "depth_m": 10.0,
                          "max_floors": 1})
        checks = {r["gene_id"]: r["evidence_site_check"]
                  for r in receipt["reports"]}
        self.assertEqual(checks["roof_hierarchy"]["status"],
                         "verified")
        self.assertEqual(receipt["counts"]["self_reported"], 2)
        self.assertEqual(checks["corridor_gallery"]["status"],
                         "mismatched_site_cited")
        self.assertEqual(
            checks["corridor_gallery"]
            ["mismatched_statements"],
            [{"field": "site_width_m", "value": 15.0,
              "declared_value_m": 12.0,
              "tolerance_m": 0.06},
             {"field": "site_floors", "value": 3,
              "declared_max_floors": 1}])
        self.assertTrue(any(
            "corridor_gallery" in d.detail
            and "mismatched_site_cited" in d.detail
            for d in result.degradations))
        self.assertFalse(any(
            "roof_hierarchy" in d.detail
            and "evidence site" in d.detail
            for d in result.degradations))
        self.assertTrue(any(
            "evidence site value statements checked "
            "separately" in a
            for a in result.decision.assumptions))


class TestEvidenceCoverageSummary(unittest.TestCase):
    # Increment 112 (candidate y): faces side by side;
    # increment 226 adds the eighth (stair_core).
    ROOMS = ["living", "kitchen", "bath"]
    TRUE_EVIDENCE = (
        "room:living adjacent(room:living,room:kitchen) "
        "daylight(room:living)=true area(room:living)=28 "
        "floor(room:living)=0 entrance_edge=south "
        "site_width_m=12 site_floors=1 "
        "stair_core_anchor=east stair_core_width_m=2.4 "
        "hall")
    FALSE_EVIDENCE = (
        "room:sky_garden adjacent(room:living,room:bath) "
        "daylight(room:bath)=true area(room:bath)=12 "
        "floor(room:bath)=1 entrance_edge=north "
        "site_width_m=15 site_floors=3 "
        "stair_core_anchor=west gallery")

    def _receipt(self):
        def rep(gid, evidence):
            return GeneDeepeningReport(
                gene_id=gid, deepening="deepened",
                program_evidence=evidence)
        return gene_deepening_self_report_receipt(
            "neo_chinese",
            [rep("roof_hierarchy", self.TRUE_EVIDENCE),
             rep("corridor_gallery", self.FALSE_EVIDENCE),
             rep("axis_courtyard", "axis, no statements")],
            consulted=True, basis="test",
            supplied_partial_ids=["roof_hierarchy",
                                  "corridor_gallery",
                                  "axis_courtyard"],
            program_room_ids=self.ROOMS,
            program_adjacencies={"living": ["kitchen"],
                                 "kitchen": ["living"],
                                 "bath": []},
            program_daylight={"living": True,
                              "kitchen": True,
                              "bath": False},
            program_areas={"living": 28.0, "kitchen": 10.0,
                           "bath": 6.0},
            program_floors={"living": 0, "kitchen": 0,
                            "bath": 0},
            program_entrance_edge="south",
            program_site={"width_m": 12.0, "depth_m": 10.0,
                          "max_floors": 1},
            program_stair_core={"anchor": "east",
                                "width_m": 2.4,
                                "depth_m": 5.4})

    def test_eight_faces_side_by_side_no_merged_score(self):
        receipt = self._receipt()
        coverage = receipt["evidence_coverage"]
        self.assertEqual(coverage["faces"], [
            "room", "adjacency", "daylight", "area",
            "floor", "entrance_edge", "site",
            "stair_core"])
        per = {r["gene_id"]: r
               for r in coverage["per_report"]}
        self.assertEqual(per["roof_hierarchy"]["faces"], {
            face: "verified" for face in coverage["faces"]})
        self.assertEqual(per["corridor_gallery"]["faces"], {
            "room": "unknown_room_cited",
            "adjacency": "undeclared_adjacency_cited",
            "daylight": "mismatched_daylight_cited",
            "area": "mismatched_area_cited",
            "floor": "mismatched_floor_cited",
            "entrance_edge":
                "mismatched_entrance_edge_cited",
            "site": "mismatched_site_cited",
            "stair_core": "mismatched_stair_core_cited"})
        self.assertEqual(per["axis_courtyard"]["faces"], {
            "room": "no_room_citation",
            "adjacency": "no_adjacency_citation",
            "daylight": "no_daylight_citation",
            "area": "no_area_citation",
            "floor": "no_floor_citation",
            "entrance_edge": "no_entrance_edge_citation",
            "site": "no_site_citation",
            "stair_core": "no_stair_core_citation"})
        # Per-face counts agree with the receipt's own
        # per-face counters, face by face.
        for face, key in (
                ("room", "evidence_room_check_counts"),
                ("adjacency",
                 "evidence_adjacency_check_counts"),
                ("daylight",
                 "evidence_daylight_check_counts"),
                ("area", "evidence_area_check_counts"),
                ("floor", "evidence_floor_check_counts"),
                ("entrance_edge",
                 "evidence_entrance_edge_check_counts"),
                ("site", "evidence_site_check_counts"),
                ("stair_core",
                 "evidence_stair_core_check_counts")):
            self.assertEqual(coverage["face_counts"][face],
                             receipt[key], face)
            self.assertEqual(
                coverage["face_counts"][face]["verified"], 1)
        # No merged score/ranking/pass-fail anywhere, and
        # the classification is untouched: false evidence
        # on every face still reads self_reported.
        self.assertEqual(
            set(coverage),
            {"faces", "per_report", "face_counts", "note"})
        self.assertIn("never merged", coverage["note"])
        self.assertEqual(
            {r["gene_id"]: r["status"]
             for r in receipt["reports"]},
            {"roof_hierarchy": "self_reported",
             "corridor_gallery": "self_reported",
             "axis_courtyard": "self_reported"})
        self.assertEqual(receipt["counts"]["self_reported"], 3)

    def test_malformed_rows_refused_by_name(self):
        receipt = self._receipt()
        rows = copy.deepcopy(receipt["reports"])
        # Summary recomputed from rows alone is identical.
        self.assertEqual(evidence_coverage_summary(rows),
                         receipt["evidence_coverage"])
        missing = copy.deepcopy(rows)
        del missing[0]["evidence_site_check"]
        with self.assertRaisesRegex(ValueError, "site"):
            evidence_coverage_summary(missing)
        bad_status = copy.deepcopy(rows)
        bad_status[0]["evidence_area_check"] = {
            "status": "passed"}
        with self.assertRaisesRegex(ValueError, "area"):
            evidence_coverage_summary(bad_status)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            evidence_coverage_summary(rows + rows[:1])
        with self.assertRaisesRegex(ValueError, "gene_id"):
            evidence_coverage_summary([{"status": "x"}])
        # Empty is a stated empty summary, not an error.
        empty = evidence_coverage_summary([])
        self.assertEqual(empty["per_report"], [])
        self.assertTrue(all(
            n == 0 for counts in
            empty["face_counts"].values()
            for n in counts.values()))


class TestEvidenceStairCoreCheck(unittest.TestCase):
    # Increment 226: eighth evidence face for the stair_core
    # channel increment 225 added to the LLM contract.
    CORE = {"anchor": "east", "width_m": 2.4, "depth_m": 5.4}

    def test_check_verified_mismatched_absent_unavailable(self):
        verified = program_evidence_stair_core_check(
            "stair_core_anchor=east stair_core_width_m=2.4 "
            "stair_core_depth_m=5.41 core by the hall",
            self.CORE)
        self.assertEqual(verified["status"], "verified")
        mismatched = program_evidence_stair_core_check(
            "stair_core_anchor=west stair_core_width_m=3.0",
            self.CORE)
        self.assertEqual(mismatched["status"],
                         "mismatched_stair_core_cited")
        self.assertEqual(mismatched["mismatched_statements"], [
            {"field": "stair_core_anchor", "value": "west",
             "declared_anchor": "east"},
            {"field": "stair_core_width_m", "value": 3.0,
             "declared_value_m": 2.4, "tolerance_m": 0.05}])
        # The honesty case: an omitted core defaults to the
        # east strip in the solver, but citing that strip
        # must mismatch -- it was never declared.
        absent = program_evidence_stair_core_check(
            "stair_core_anchor=east", "absent")
        self.assertEqual(absent["status"],
                         "mismatched_stair_core_cited")
        self.assertEqual(absent["mismatched_statements"], [
            {"field": "stair_core_anchor", "value": "east",
             "declared_stair_core": "absent"}])
        # No statement is counted, not failed; prefixed or
        # uppercase forms are not statements.
        for evidence in ("entrance_edge=south big hall",
                         "my_stair_core_anchor=east",
                         "stair_core_anchor=East",
                         "stair_core=east"):
            self.assertEqual(
                program_evidence_stair_core_check(
                    evidence, self.CORE)["status"],
                "no_stair_core_citation", evidence)
        self.assertEqual(
            program_evidence_stair_core_check(
                "stair_core_anchor=east", None)["status"],
            "program_unavailable")

    def test_receipt_counts_and_malformed_refused(self):
        def rep(gid, evidence):
            return GeneDeepeningReport(
                gene_id=gid, deepening="deepened",
                program_evidence=evidence)
        receipt = gene_deepening_self_report_receipt(
            "neo_chinese",
            [rep("roof_hierarchy",
                 "room:living stair_core_anchor=east hall"),
             rep("corridor_gallery",
                 "room:living stair_core_anchor=west "
                 "gallery"),
             rep("axis_courtyard", "room:living axis")],
            consulted=True, basis="test",
            supplied_partial_ids=["roof_hierarchy",
                                  "corridor_gallery",
                                  "axis_courtyard"],
            program_room_ids=["living"],
            program_stair_core=self.CORE)
        self.assertEqual(
            receipt["evidence_stair_core_check_counts"], {
                "verified": 1,
                "mismatched_stair_core_cited": 1,
                "no_stair_core_citation": 1,
                "program_unavailable": 0})
        self.assertEqual(receipt["program_stair_core"],
                         self.CORE)
        self.assertIn("verified stair-core statement proves",
                      receipt["note"])
        for bad in ({"anchor": "east", "width_m": 2.4},
                    {**self.CORE, "height_m": 3.0},
                    {**self.CORE, "anchor": "north"},
                    {**self.CORE, "width_m": True},
                    {**self.CORE, "depth_m": 0},
                    "east"):
            with self.assertRaises(ValueError):
                gene_deepening_self_report_receipt(
                    "neo_chinese", [], consulted=True,
                    basis="test", program_stair_core=bad)

    def test_fake_provider_absent_core_citation_named(self):
        # Fake provider (house program declares no
        # stair_core): a claim citing the east strip the
        # solver would default to keeps self_reported but
        # gains a named degradation; a claim citing no
        # core fact is not degraded on this face.
        session = ArchitectSession()
        translation = ProgramTranslation(
            program=house(), capability_gaps=[],
            gene_deepening_reports=(
                GeneDeepeningReport(
                    gene_id="roof_hierarchy",
                    deepening="core anchors the hall",
                    program_evidence=(
                        "stair_core_anchor=east hall")),
                GeneDeepeningReport(
                    gene_id="corridor_gallery",
                    deepening="gallery around court",
                    program_evidence="room:living gallery")))
        with mock.patch.object(
                agent, "translate_description",
                return_value=translation):
            result = session.design(DesignBrief(
                prompt="中式合院住宅", use_llm=True))
        receipt = result.decision.gene_deepening_self_report
        self.assertEqual(receipt["program_stair_core"],
                         "absent")
        checks = {r["gene_id"]:
                  r["evidence_stair_core_check"]
                  for r in receipt["reports"]}
        self.assertEqual(
            checks["roof_hierarchy"]["status"],
            "mismatched_stair_core_cited")
        self.assertEqual(
            checks["corridor_gallery"]["status"],
            "no_stair_core_citation")
        self.assertEqual(receipt["counts"]["self_reported"], 2)
        self.assertTrue(any(
            "roof_hierarchy" in d.detail
            and "mismatched_stair_core_cited" in d.detail
            for d in result.degradations))
        self.assertFalse(any(
            "corridor_gallery" in d.detail
            and "stair core" in d.detail
            for d in result.degradations))
        self.assertTrue(any(
            "evidence stair core statements checked "
            "separately" in a
            and "eight faces" in a
            for a in result.decision.assumptions))

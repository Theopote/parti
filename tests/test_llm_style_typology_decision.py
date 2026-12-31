"""Increment 169: single-building style/typology by LLM decision.

Fake provider only: proves the contract (catalogue supplied,
choice applied, prior conflicts named, locks/explicit hard,
absent/invalid named) -- not that a real model chooses well.
The two intent misses (modern-office-5f, high-tech-office-tower)
are the motivating cases; real-run verification waits for a key.
"""
import json
import unittest
from unittest import mock

from parti import architect_agent as agent
from parti.architect_agent import ArchitectSession, DesignBrief
from parti.llm import (LlmTransportError, PartiDecisionChoice,
                       ProgramParseError, build_messages,
                       parse_program_json)
from parti.style_genes import gene_index_line, genes_for_style

PROGRAM = {
    "building_type": "small_office",
    "site": {"width_m": 40, "depth_m": 30, "max_floors": 5},
    "rooms": [{"id": "office", "use": "office",
               "target_area_m2": 200}],
    "capability_gaps": [],
}


def fake(choice):
    def _translate(prompt, **kw):
        assert kw.get("parti_decision_context"), kw
        ctx = kw["parti_decision_context"]
        assert "high_tech" in ctx
        assert "podium_tower" in ctx or "bar" in ctx
        decided = choice
        if "already decided" in ctx:
            # Increment 200 re-supply call: a compliant model
            # repeats the decided values named in the context.
            import re
            m = re.search(r"style_id='([^']+)', "
                          r"typology='([^']+)'", ctx)
            assert m, ctx
            decided = PartiDecisionChoice(m.group(1), m.group(2),
                                         "repeat decided")
        t = parse_program_json(json.dumps(PROGRAM))
        t = type(t)(program=t.program,
                    capability_gaps=t.capability_gaps,
                    parti_decision=decided)
        return t
    return _translate


class LlmStyleTypologyDecisionTests(unittest.TestCase):
    def design(self, brief, choice, session=None):
        session = session or ArchitectSession()
        with mock.patch.object(agent, "translate_description",
                               fake(choice)):
            return session.design(brief)

    def test_high_tech_choice_overrides_default_prior_named(self):
        r = self.design(
            DesignBrief(prompt="高技派办公塔楼", use_llm=True),
            PartiDecisionChoice("high_tech", "podium_tower",
                                "高技派塔楼以钢与玻璃幕墙表达"))
        d = r.decision
        self.assertEqual(d.style_id, "high_tech")
        self.assertEqual(d.typology, "podium_tower")
        rec = d.style_typology_decision
        self.assertEqual(rec["prior"]["style_id"], "neo_chinese")
        self.assertEqual(rec["prior"]["style_source"], "default")
        self.assertEqual(rec["llm_decision"]["style_id"], "high_tech")
        self.assertEqual(rec["disposition"],
                         "llm_decision_applied_conflicts_with_prior_named")
        self.assertTrue(any("disagrees with keyword prior" in c
                            for c in rec["conflicts"]))
        # Increment 200 flips the increment-169 pin: the
        # chosen style's gene subset is re-supplied in one
        # extra call instead of only naming the gap.
        self.assertTrue(any("re-supplied in one extra call" in a
                            for a in d.assumptions))
        resupply = rec["gene_resupply"]
        self.assertEqual(resupply["extra_calls"], 1)
        self.assertTrue(resupply["status"].startswith("applied"))
        self.assertEqual(d.gene_selection["style_id"], "high_tech")

    def test_modern_office_typology_choice_applied(self):
        r = self.design(
            DesignBrief(prompt="现代办公楼，40x30米，5层",
                        use_llm=True),
            PartiDecisionChoice("neo_chinese", "podium_tower",
                                "五层办公以裙房塔楼组织"))
        self.assertEqual(r.decision.typology, "podium_tower")
        rec = r.decision.style_typology_decision
        self.assertEqual(rec["prior"]["typology"], "u_courtyard")
        self.assertEqual(rec["prior"]["typology_source"], "default")

    def test_lock_blocks_llm_value_named(self):
        session = ArchitectSession()
        session.lock("style_id", "style", "classical")
        r = self.design(
            DesignBrief(prompt="高技派办公塔楼", use_llm=True),
            PartiDecisionChoice("high_tech", "podium_tower", "理由"),
            session=session)
        self.assertEqual(r.decision.style_id, "classical")
        self.assertEqual(r.decision.typology, "podium_tower")
        rec = r.decision.style_typology_decision
        self.assertIn("blocked", rec["disposition"])
        self.assertTrue(any("hard constraint" in c
                            for c in rec["conflicts"]))

    def test_explicit_preferred_blocks_llm_value_named(self):
        r = self.design(
            DesignBrief(prompt="办公楼", use_llm=True,
                        preferred_typology="bar"),
            PartiDecisionChoice("high_tech", "podium_tower", "理由"))
        self.assertEqual(r.decision.typology, "bar")
        self.assertEqual(r.decision.style_id, "high_tech")

    def test_absent_decision_prior_retained_not_credited(self):
        r = self.design(
            DesignBrief(prompt="高技派办公塔楼", use_llm=True), None)
        self.assertEqual(r.decision.style_id, "neo_chinese")
        rec = r.decision.style_typology_decision
        self.assertIsNone(rec["llm_decision"])
        self.assertEqual(rec["disposition"],
                         "llm_decision_absent_prior_retained_named")
        self.assertTrue(any("NOT credited" in a
                            for a in r.decision.assumptions))

    def test_unknown_id_named_prior_retained(self):
        r = self.design(
            DesignBrief(prompt="办公楼", use_llm=True),
            PartiDecisionChoice("invented_style", "podium_tower",
                                "理由"))
        self.assertNotEqual(r.decision.style_id, "invented_style")
        rec = r.decision.style_typology_decision
        self.assertEqual(rec["disposition"],
                         "llm_decision_invalid_prior_retained_named")

    def test_rule_path_receipt_prior_only(self):
        r = ArchitectSession().design(
            DesignBrief(prompt="高技派办公塔楼", use_llm=False))
        rec = r.decision.style_typology_decision
        self.assertEqual(rec["disposition"],
                         "rule_prior_no_llm_consulted")
        self.assertIsNone(rec["llm_decision"])

    def test_parse_strict_and_prompt_contract(self):
        # Increment 170 flips the increment-169 pin: a malformed
        # parti_decision no longer sinks the whole program (the
        # 2026-12-30 extended real run fell back on 5/16 cases
        # with no reason text archived). The decision is withheld
        # whole, errors named, program kept.
        bad = dict(PROGRAM, parti_decision={
            "style_id": "high_tech", "typology": "bar",
            "rationale": "x", "extra": 1})
        t = parse_program_json(json.dumps(bad))
        self.assertIsNone(t.parti_decision)
        self.assertTrue(any("unknown field 'extra'" in e
                            for e in t.parti_decision_errors))
        self.assertEqual(t.program.building_type, "small_office")
        # Program errors still raise, decision errors joined.
        worse = dict(bad, rooms=[])
        with self.assertRaises(ProgramParseError) as cm:
            parse_program_json(json.dumps(worse))
        self.assertTrue(any("parti_decision" in e
                            for e in cm.exception.errors))
        msgs = build_messages("办公楼",
                              parti_decision_context="catalogue")
        self.assertIn("parti_decision", msgs[0]["content"])
        with self.assertRaises(ValueError):
            build_messages("办公楼", parti_decision_context="  ")


    def test_malformed_decision_keeps_llm_program_named(self):
        # Increment 170: session level -- source stays
        # llm_planner (no silent fallback), prior retained,
        # malformed errors in the receipt by name.
        def _translate(prompt, **kw):
            return parse_program_json(json.dumps(dict(
                PROGRAM, parti_decision={"style_id": "high_tech"})))
        with mock.patch.object(agent, "translate_description",
                               _translate):
            r = ArchitectSession().design(
                DesignBrief(prompt="高技派办公塔楼", use_llm=True))
        self.assertEqual(r.decision.source, "llm_planner")
        rec = r.decision.style_typology_decision
        self.assertEqual(rec["disposition"],
                         "llm_decision_invalid_prior_retained_named")
        self.assertTrue(rec["llm_decision_errors"])
        self.assertTrue(any("malformed" in a
                            for a in r.decision.assumptions))

    def test_gene_index_supplied_for_all_styles_named(self):
        # Increment 176: the chooser sees every style's compact
        # gene index (name/dimension/capability), not only the
        # prior style's full brief -- and the receipt names it
        # index-only, never the full brief.
        captured = {}

        def _translate(prompt, **kw):
            # First (deciding) call only; increment 200 adds a
            # re-supply call whose context is not the catalogue.
            captured.setdefault("ctx",
                                kw["parti_decision_context"])
            t = parse_program_json(json.dumps(PROGRAM))
            return type(t)(
                program=t.program,
                capability_gaps=t.capability_gaps,
                parti_decision=PartiDecisionChoice(
                    "high_tech", "podium_tower", "理由"))

        with mock.patch.object(agent, "translate_description",
                               _translate):
            r = ArchitectSession().design(
                DesignBrief(prompt="高技派办公塔楼", use_llm=True))
        ctx = captured["ctx"]
        for gene in genes_for_style("high_tech"):
            self.assertIn(
                f"{gene.name_zh}[{gene.dimension}/"
                f"{gene.capability}]", ctx)
        self.assertIn("index only, not the full gene brief", ctx)
        self.assertIn("- plain: no gene set yet", ctx)
        rec = r.decision.style_typology_decision
        index = rec["gene_index"]
        self.assertTrue(index["supplied_to_llm_prompt"])
        self.assertEqual(
            index["basis"],
            "compact_gene_index_only_not_full_brief")
        self.assertEqual(len(index["styles_indexed"]), 12)
        self.assertEqual(index["styles_without_gene_set"],
                         ["plain"])
        self.assertGreater(index["chars"], 0)
        # Increment 200 flips the increment-176 pin: style
        # changed, so the full subset is re-supplied in one
        # extra call and the program rebuilt under it.
        self.assertTrue(any(
            "compact gene index" in a
            and "re-supplied in one extra call" in a
            for a in r.decision.assumptions))

    def test_gene_index_line_none_without_gene_set(self):
        self.assertIsNone(gene_index_line("plain"))
        self.assertIsNone(gene_index_line("no_such_style"))
        line = gene_index_line("neo_chinese")
        self.assertEqual(line.count(";"), 11)

    def test_gene_index_receipt_not_consumed_by_fallback(self):
        def _translate(prompt, **kw):
            raise LlmTransportError("connection dropped")

        with mock.patch.object(agent, "translate_description",
                               _translate):
            r = ArchitectSession().design(
                DesignBrief(prompt="办公楼", use_llm=True))
        index = r.decision.style_typology_decision["gene_index"]
        self.assertFalse(index["consumed_by_fallback"])
        self.assertTrue(any(
            "style gene index: supplied to the attempted LLM "
            "call only" in a for a in r.decision.assumptions))

    def test_typology_catalogue_supplied_not_bare_ids(self):
        # Increment 178: the typology choice carried only bare
        # ids; now spatial idea + engine limits ride along, with
        # a named receipt, and a failed call marks it not
        # consumed by the fallback.
        captured = {}

        def _translate(prompt, **kw):
            captured.setdefault("ctx",
                                kw["parti_decision_context"])
            t = parse_program_json(json.dumps(PROGRAM))
            return type(t)(
                program=t.program,
                capability_gaps=t.capability_gaps,
                parti_decision=PartiDecisionChoice(
                    "high_tech", "podium_tower", "理由"))

        with mock.patch.object(agent, "translate_description",
                               _translate):
            r = ArchitectSession().design(
                DesignBrief(prompt="高技派办公塔楼", use_llm=True))
        ctx = captured["ctx"]
        self.assertIn("- o_courtyard: four wings around an "
                      "enclosed interior courtyard", ctx)
        self.assertIn("needs >= 2 storeys", ctx)
        self.assertIn("fixed solver fractions", ctx)
        self.assertNotIn("Typologies: bar,", ctx)
        cat = r.decision.style_typology_decision[
            "typology_catalogue"]
        self.assertEqual(
            cat["basis"],
            "spatial_idea_and_engine_limits_from_solver_code")
        self.assertEqual(len(cat["typologies"]), 6)
        self.assertNotIn("consumed_by_fallback", cat)
        with mock.patch.object(
                agent, "translate_description",
                side_effect=LlmTransportError("connection dropped")):
            r2 = ArchitectSession().design(
                DesignBrief(prompt="高技派办公塔楼", use_llm=True))
        cat2 = r2.decision.style_typology_decision[
            "typology_catalogue"]
        self.assertIs(cat2["consumed_by_fallback"], False)
        self.assertTrue(any(
            "typology catalogue: supplied to the attempted LLM "
            "call only" in a for a in r2.decision.assumptions))


class GeneResupplyTests(unittest.TestCase):
    """Increment 200: one bounded re-supply call on style change."""

    def _run(self, second):
        calls = []

        def _translate(prompt, **kw):
            calls.append(kw)
            if len(calls) == 1:
                t = parse_program_json(json.dumps(PROGRAM))
                return type(t)(
                    program=t.program,
                    capability_gaps=t.capability_gaps,
                    parti_decision=PartiDecisionChoice(
                        "high_tech", "podium_tower", "理由"))
            return second(prompt, **kw)

        with mock.patch.object(agent, "translate_description",
                               _translate):
            r = ArchitectSession().design(
                DesignBrief(prompt="高技派办公塔楼", use_llm=True))
        return r, calls

    def test_second_program_replaces_first_under_chosen_genes(self):
        second_program = dict(
            PROGRAM, rooms=[{"id": "lab", "use": "office",
                             "target_area_m2": 120}])

        def second(prompt, **kw):
            self.assertIn("already decided",
                          kw["parti_decision_context"])
            self.assertIn("high_tech", kw["style_context"])
            t = parse_program_json(json.dumps(second_program))
            return type(t)(
                program=t.program,
                capability_gaps=t.capability_gaps,
                parti_decision=PartiDecisionChoice(
                    "high_tech", "podium_tower", "repeat"))

        r, calls = self._run(second)
        self.assertEqual(len(calls), 2)
        rec = r.decision.style_typology_decision["gene_resupply"]
        self.assertEqual(rec["extra_calls"], 1)
        self.assertTrue(rec["status"].startswith("applied"))
        self.assertEqual(r.decision.gene_selection["style_id"],
                         "high_tech")
        self.assertFalse(any(
            g["code"] == "style_genes_not_supplied_for_"
            "llm_chosen_style"
            for g in r.decision.capability_gap_records))

    def test_resupply_failure_keeps_first_program_named(self):
        def second(prompt, **kw):
            raise LlmTransportError("connection dropped")

        r, calls = self._run(second)
        self.assertEqual(len(calls), 2)
        self.assertEqual(r.decision.source, "llm_planner")
        self.assertEqual(r.decision.style_id, "high_tech")
        rec = r.decision.style_typology_decision["gene_resupply"]
        self.assertEqual(
            rec["status"],
            "failed_first_program_kept_named")
        self.assertTrue(any(
            "re-supply call failed" in a
            and "not credited" in a
            for a in r.decision.assumptions))

    def test_second_call_changing_decision_rejected_whole(self):
        def second(prompt, **kw):
            t = parse_program_json(json.dumps(PROGRAM))
            return type(t)(
                program=t.program,
                capability_gaps=t.capability_gaps,
                parti_decision=PartiDecisionChoice(
                    "classical", "bar", "changed my mind"))

        r, calls = self._run(second)
        self.assertEqual(len(calls), 2)
        self.assertEqual(r.decision.style_id, "high_tech")
        rec = r.decision.style_typology_decision["gene_resupply"]
        self.assertTrue(rec["status"].startswith("rejected"))
        self.assertEqual(rec["second_decision"]["style_id"],
                         "classical")

    def test_no_gene_set_no_extra_call(self):
        calls = []

        def _translate(prompt, **kw):
            calls.append(kw)
            t = parse_program_json(json.dumps(PROGRAM))
            return type(t)(
                program=t.program,
                capability_gaps=t.capability_gaps,
                parti_decision=PartiDecisionChoice(
                    "plain", "bar", "plain"))

        with mock.patch.object(agent, "translate_description",
                               _translate):
            r = ArchitectSession().design(
                DesignBrief(prompt="办公楼", use_llm=True))
        self.assertEqual(len(calls), 1)
        rec = r.decision.style_typology_decision["gene_resupply"]
        self.assertEqual(
            rec["status"],
            "not_attempted_no_gene_set_for_chosen_style")
        self.assertEqual(rec["extra_calls"], 0)

    def test_style_unchanged_no_extra_call(self):
        calls = []

        def _translate(prompt, **kw):
            calls.append(kw)
            t = parse_program_json(json.dumps(PROGRAM))
            return type(t)(
                program=t.program,
                capability_gaps=t.capability_gaps,
                parti_decision=PartiDecisionChoice(
                    "neo_chinese", "u_courtyard", "agree"))

        with mock.patch.object(agent, "translate_description",
                               _translate):
            r = ArchitectSession().design(
                DesignBrief(prompt="中式庭院住宅", use_llm=True))
        self.assertEqual(len(calls), 1)
        rec = r.decision.style_typology_decision["gene_resupply"]
        self.assertEqual(rec["status"],
                         "not_needed_style_unchanged")
        self.assertEqual(rec["extra_calls"], 0)


if __name__ == "__main__":
    unittest.main()

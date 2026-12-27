"""Increment 101: per-design partial-gene expression signals.

Candidate n: inventory which partial genes have a deterministic
per-design signal and land one class -- compiled-scene emission
(sweep kind / kit tag or role / loggia face marker). 19 of 87
partial genes have such a signal; the other 68 are named
no_scene_signal (only a planner self-report channel could
evidence deepening them). Emission evidences presence in this
design, never planner deepening, and does not rewrite the
increment-100 unnamed_no_evidence disposition.
"""
import unittest
from types import SimpleNamespace
from unittest import mock

import parti.architect_agent as agent
from parti.architect_agent import ArchitectSession, DesignBrief
from parti.examples import house
from parti.gene_expression import (EMISSION_SIGNALS,
                                   inventory_partial_gene_signals,
                                   partial_gene_expression_receipt)
from parti.ir import Degradation
from parti.llm import CapabilityGap, GapKind


def _scene(sweeps=(), instances=(), shells=()):
    return SimpleNamespace(
        sweeps=[SimpleNamespace(kind=k) for k in sweeps],
        instances=[SimpleNamespace(kit_tag=t, semantic_role=r)
                   for t, r in instances],
        shells=[SimpleNamespace(faces=[
            SimpleNamespace(semantic_id=s) for s in ids])
            for ids in shells])


class TestInventory(unittest.TestCase):
    def test_every_partial_gene_classified_counts_pinned(self):
        rows = inventory_partial_gene_signals()
        self.assertEqual(len(rows), 87)
        by_class = {}
        for row in rows:
            by_class[row["signal_class"]] = (
                by_class.get(row["signal_class"], 0) + 1)
        self.assertEqual(by_class, {"scene_emission": 19,
                                    "no_scene_signal": 68})
        keys = [(r["gene_set"], r["gene_id"]) for r in rows]
        self.assertEqual(len(keys), len(set(keys)))

    def test_registry_only_names_partial_genes_with_scope(self):
        rows = {(r["gene_set"], r["gene_id"]): r
                for r in inventory_partial_gene_signals()}
        for key, spec in EMISSION_SIGNALS.items():
            self.assertIn(key, rows)
            self.assertEqual(rows[key]["signal_class"],
                             "scene_emission")
            self.assertTrue(spec["scope"].strip())
            self.assertIn(spec["channel"],
                          ("sweep_kind", "instance_kit_tag",
                           "instance_role",
                           "face_semantic_contains"))

    def test_generic_channels_are_not_signals(self):
        # Cornice/plinth/accent-light fire for nearly every
        # style; registering them would misattribute.
        matches = {spec["match"]
                   for spec in EMISSION_SIGNALS.values()}
        self.assertNotIn("cornice", matches)
        self.assertNotIn("plinth", matches)
        self.assertNotIn("accent_light", matches)
        rows = {(r["gene_set"], r["gene_id"]): r
                for r in inventory_partial_gene_signals()}
        for key in (("classical", "entablature_cornice"),
                    ("southeast_asian_tropical",
                     "stilt_raised_living"),
                    ("art_deco_tower", "night_lighting_crown"),
                    ("nordic_timber", "raised_stone_plinth")):
            self.assertEqual(rows[key]["signal_class"],
                             "no_scene_signal", key)

    def test_stale_registry_entry_refused_by_name(self):
        with mock.patch.dict(
                EMISSION_SIGNALS,
                {("chinese", "no_such_gene"): {
                    "channel": "sweep_kind", "match": "x",
                    "scope": "y", "degradation_keywords": ()}}):
            with self.assertRaisesRegex(ValueError,
                                        "no_such_gene"):
                inventory_partial_gene_signals()


class TestReceipt(unittest.TestCase):
    def test_emitted_not_emitted_and_no_signal_separate(self):
        scene = _scene(
            sweeps=["lattice_screen", "lattice_screen"],
            instances=[("window_arched", "window_assembly")])
        receipt = partial_gene_expression_receipt(
            "mediterranean_villa", scene,
            [Degradation("capability_gap", "facade",
                         "loggia suppressed: gallery conflict")])
        by_id = {g["gene_id"]: g for g in receipt["genes"]}
        self.assertEqual(by_id["arched_openings"]["status"],
                         "emitted")
        self.assertEqual(by_id["arched_openings"]["count"], 1)
        self.assertEqual(by_id["loggia_threshold"]["status"],
                         "not_emitted")
        self.assertEqual(by_id["loggia_threshold"]["count"], 0)
        self.assertEqual(
            len(by_id["loggia_threshold"]
                ["degradation_mentions"]), 1)
        self.assertEqual(by_id["courtyard_core"]["status"],
                         "no_scene_signal")
        self.assertIsNone(by_id["courtyard_core"]["count"])
        self.assertEqual(receipt["counts"],
                         {"emitted": 1, "not_emitted": 1,
                          "no_scene_signal": 6})
        self.assertIn("does not credit the planner",
                      receipt["note"])

    def test_loggia_face_marker_counts(self):
        scene = _scene(shells=[["b1:loggia_floor",
                                "b1:loggia_back_sill",
                                "b1:wall_s"]])
        receipt = partial_gene_expression_receipt(
            "mediterranean_villa", scene)
        by_id = {g["gene_id"]: g for g in receipt["genes"]}
        self.assertEqual(by_id["loggia_threshold"]["status"],
                         "emitted")
        self.assertEqual(by_id["loggia_threshold"]["count"], 2)

    def test_style_without_gene_set_named_not_implied(self):
        receipt = partial_gene_expression_receipt(
            "plain", _scene())
        self.assertIsNone(receipt["gene_set"])
        self.assertEqual(receipt["genes"], [])
        self.assertIn("no gene set", receipt["note"])

    def test_malformed_scene_refused_by_name(self):
        with self.assertRaisesRegex(ValueError, "scene.sweeps"):
            partial_gene_expression_receipt(
                "classical",
                SimpleNamespace(sweeps=None, instances=[],
                                shells=[]))


class TestDesignIntegration(unittest.TestCase):
    def test_design_carries_receipt_assumption_and_log(self):
        session = ArchitectSession()
        result = session.design(DesignBrief(
            prompt="中式合院住宅", use_llm=False))
        receipt = result.decision.partial_gene_expression
        self.assertEqual(receipt["gene_set"], "chinese")
        self.assertEqual(receipt["counts"],
                         {"emitted": 4, "not_emitted": 0,
                          "no_scene_signal": 5})
        by_id = {g["gene_id"]: g for g in receipt["genes"]}
        self.assertGreater(by_id["dougong_bracket"]["count"], 0)
        self.assertGreater(
            by_id["corridor_gallery"]["count"], 0)
        self.assertEqual(by_id["axis_courtyard"]["status"],
                         "no_scene_signal")
        self.assertTrue(any(
            "partial gene expression in this design: "
            "4 emitted / 0 not_emitted / 5 no_scene_signal" in a
            for a in result.decision.assumptions))
        self.assertEqual(
            session.design_log[-1]["partial_gene_expression"],
            receipt)

    def test_emission_does_not_rewrite_disposition(self):
        # Round 2 with a fake LLM that names nothing: focus
        # genes stay unnamed_no_evidence even though this
        # design emits their artefacts -- emission is preset
        # driven and credits nobody.
        session = ArchitectSession()
        session.design(DesignBrief(prompt="中式合院住宅",
                                   use_llm=False))
        with mock.patch.object(
                agent, "translate_description",
                return_value=(house(), [CapabilityGap(
                    GapKind.UNSUPPORTED_FEATURE,
                    "nothing named", "x")])):
            result = session.design(DesignBrief(
                prompt="中式合院住宅继续深化", use_llm=True))
        disp = result.decision.partial_focus_disposition
        self.assertGreater(
            disp["counts"]["unnamed_no_evidence"], 0)
        self.assertEqual(
            disp["counts"]["named_in_capability_gaps"], 0)
        self.assertEqual(
            result.decision.partial_gene_expression
            ["counts"]["emitted"], 4)


if __name__ == "__main__":
    unittest.main()

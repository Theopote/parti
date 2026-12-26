"""Critique pipeline honesty (increment 34).

The deterministic audit must never silently fall back or report
``strong`` for input it did not review: unknown style/typology,
malformed or unreviewed degradation kinds, and captures it never
inspected are all named in the report.
"""
import unittest

from parti.critique_pipeline import (CameraCaptureRef,
                                     run_architectural_critique)


def critique(**kw):
    base = dict(session_id="s1", scene_name="house",
                typology="u_courtyard", style_id="neo_chinese")
    base.update(kw)
    return run_architectural_critique(**base)


def dim(report, name):
    return next(d for d in report.dimensions if d.dimension == name)


def notes(report):
    return "\n".join(report.degradation_notes)


class TestCritiqueHonesty(unittest.TestCase):
    def test_valid_input_stays_strong_without_fallback_notes(self):
        r = critique()
        self.assertEqual(r.source, "deterministic_audit")
        self.assertEqual(dim(r, "massing_proportion").status, "strong")
        # Increment 54 flipped this by design: neo_chinese has
        # 2 gap / 8 partial genes, so the gene-aware audit reports
        # "acceptable", not the old preset-fields-only "strong".
        self.assertEqual(dim(r, "style_tectonic_fidelity").status,
                         "acceptable")
        self.assertNotIn("Unknown", notes(r))
        self.assertNotIn("unreviewed", notes(r).lower()
                         .replace("not reviewed", "unreviewed"))

    def test_unknown_style_named_not_silently_plain(self):
        r = critique(style_id="bauhaus_typo")
        self.assertIn("bauhaus_typo", notes(r))
        self.assertIn("plain", notes(r))
        d = dim(r, "style_tectonic_fidelity")
        self.assertEqual(d.status, "needs_attention")
        self.assertIn("bauhaus_typo", d.note)
        # No switch_style proposal until the unknown id is fixed.
        self.assertNotIn("prop_apply_neo_chinese",
                         [p.id for p in r.proposals])

    def test_intentional_plain_still_proposes_neo_chinese(self):
        r = critique(style_id="plain")
        self.assertIn("prop_apply_neo_chinese", [p.id for p in r.proposals])
        self.assertNotIn("Unknown style_id", notes(r))

    def test_unknown_typology_not_strong_multi_volume(self):
        r = critique(typology="castle_keep")
        d = dim(r, "massing_proportion")
        self.assertEqual(d.status, "needs_attention")
        self.assertIn("castle_keep", d.note)
        self.assertIn("u_courtyard", d.note)  # known list is shown

    def test_bar_still_acceptable_with_courtyard_proposal(self):
        r = critique(typology="bar")
        self.assertEqual(dim(r, "massing_proportion").status, "acceptable")
        self.assertIn("prop_courtyard_upgrade", [p.id for p in r.proposals])

    def test_captures_received_but_not_inspected_is_stated(self):
        r = critique(captures=[CameraCaptureRef("hero_south", "a.png"),
                               CameraCaptureRef("aerial_nw", "b.png")])
        self.assertEqual(r.captures_received, 2)
        self.assertIn("NOT inspected", notes(r))
        self.assertIn("hero_south", notes(r))

    def test_capture_missing_path_and_unknown_view_named(self):
        r = critique(captures=[CameraCaptureRef("viewport", "")])
        self.assertIn("without an image_path", notes(r))
        self.assertIn("viewport", notes(r))
        self.assertIn("Unrecognized capture view", notes(r))

    def test_no_daylight_degradation_hits_daylight_dimension(self):
        # neo_chinese WWR is fine; a reported dark room must still speak.
        r = critique(degradations=[{"kind": "no_daylight",
                                    "element_id": "bed2"}])
        d = dim(r, "daylight_fenestration")
        self.assertEqual(d.status, "needs_attention")
        self.assertIn("no_daylight", d.note)

    def test_stair_and_room_missing_hit_circulation(self):
        r = critique(degradations=[{"kind": "stair_unreachable"},
                                   {"kind": "room_missing"}])
        d = dim(r, "circulation_logic")
        self.assertEqual(d.status, "needs_attention")
        self.assertIn("stair_unreachable", d.note)
        self.assertIn("prop_next_seed", [p.id for p in r.proposals])

    def test_unreviewed_kinds_listed_not_dropped(self):
        r = critique(degradations=[{"kind": "area_shortfall"},
                                   {"kind": "area_shortfall"},
                                   {"kind": "capability_gap"}])
        self.assertIn("area_shortfall x2", notes(r))
        self.assertIn("capability_gap x1", notes(r))
        self.assertIn("not a clean bill", notes(r))
        # Site dimension only claims the kind it reviews.
        self.assertIn("only site kind",
                      dim(r, "site_integration").note)

    def test_malformed_degradations_counted(self):
        r = critique(degradations=[{"detail": "no kind"}, "junk",
                                   {"kind": "  "},
                                   {"kind": "site_overflow"}])
        self.assertIn("3 degradation entries were malformed", notes(r))
        self.assertEqual(dim(r, "site_integration").status,
                         "needs_attention")

    def test_dimensions_never_merged(self):
        r = critique()
        self.assertEqual(len(r.dimensions), 5)
        self.assertNotIn("overall_score", r.to_dict())


class TestGeneAwareCritique(unittest.TestCase):
    """Increment 54: style dimension audits culture genes, not just
    preset fields; gap genes are named, never 'strong', and get no
    fake proposal."""

    def test_neo_chinese_gene_audit_counts_and_gaps_named(self):
        r = critique()
        ga = r.gene_audit
        self.assertEqual(ga["style_id"], "neo_chinese")
        self.assertEqual(ga["gene_set"], "chinese")
        self.assertEqual(len(ga["expressed"]), 2)
        # Increment 77: corridor_gallery gap -> partial.
        self.assertEqual(len(ga["partial"]), 9)
        self.assertEqual([g["id"] for g in ga["gap"]],
                         ["painting_caisson"])
        for g in ga["gap"]:
            self.assertTrue(g["name_zh"])
            self.assertTrue(g["gap_note"])
        d = dim(r, "style_tectonic_fidelity")
        self.assertIn("2 expressed / 9 partial / 1 gap", d.note)
        self.assertIn("painting_caisson", d.note)
        self.assertIn("painting_caisson", notes(r))

    def test_gap_genes_get_no_fake_proposal(self):
        r = critique(style_id="high_tech")
        # Increment 74: exposed_trusses_tie_rods gap -> partial
        # (diagonal struts emitted), so 4 gap genes remain.
        self.assertEqual(len(r.gene_audit["gap"]), 4)
        self.assertEqual(dim(r, "style_tectonic_fidelity").status,
                         "acceptable")
        # No proposal claims to fix engine capability gaps.
        self.assertNotIn("switch_style",
                         [p.action for p in r.proposals])
        self.assertIn("no critique proposal is offered", notes(r))
        self.assertIn("environmental_skin", notes(r))

    def test_plain_gene_audit_says_no_gene_set(self):
        r = critique(style_id="plain")
        self.assertIsNone(r.gene_audit["gene_set"])
        self.assertEqual(r.gene_audit["gap"], [])
        self.assertIn("no culture-gene set",
                      dim(r, "style_tectonic_fidelity").note)

    def test_unknown_style_gene_audit_is_none(self):
        r = critique(style_id="bauhaus_typo")
        self.assertIsNone(r.gene_audit)

    def test_gene_audit_serializes_without_merged_score(self):
        d = critique().to_dict()
        self.assertEqual(d["gene_audit"]["gene_set"], "chinese")
        self.assertNotIn("overall_score", d)
        self.assertNotIn("score", d["gene_audit"])


if __name__ == "__main__":
    unittest.main()

"""Channel probe set predeclared criteria (increment 233).

The increment 224-232 declaration channels have only fake-provider
evidence. Before Navi spends a key on the merged real run, the
probe set and its grading criteria are fixed in code: one
brief-explicit and one brief-omitted case per channel, credit
split brief_required vs model_spontaneous, enforcement tiers per
the adopted three-tier wording. These tests pin the pairing so
the set cannot drift into something the run cannot interpret.
"""

import dataclasses
import unittest

from parti.eval_harness import (
    CHANNEL_PROBE_CHANNELS,
    CHANNEL_PROBE_SET,
    channel_probe_coverage,
)


class ChannelProbeSetTests(unittest.TestCase):
    def test_every_channel_paired_explicit_and_omitted(self):
        receipt = channel_probe_coverage()
        self.assertEqual(receipt["case_count"], 20)
        self.assertEqual(
            [row["channel"] for row in receipt["channels"]],
            list(CHANNEL_PROBE_CHANNELS))
        self.assertEqual(
            [row["increment"] for row in receipt["channels"]],
            list(range(224, 233)) + [252])
        # One design round per case: 6 single-building cases at
        # most 2 calls (gene re-supply), 14 masterplan at most 9
        # (increment 253 added the footprint pair; v1 was 120).
        self.assertEqual(
            receipt["worst_case_calls_one_round_per_case"], 138)
        # Increment 236 wired the set into BYOK selection.
        self.assertTrue(receipt["wired_into_byok_run_selection"])

    def test_enforcement_tiers_match_adopted_wording(self):
        tiers = {row["channel"]: row["enforcement_tier"]
                 for row in channel_probe_coverage()["channels"]}
        for channel in ("room_floor", "stair_core",
                        "interior_fitout"):
            self.assertEqual(tiers[channel], "placed_by_solver")
        for channel in ("density_spacing_coverage",
                        "skyline_hierarchy",
                        "corridor_setback_checks"):
            self.assertEqual(tiers[channel], "declared_check_only")
        self.assertEqual(tiers["bespoke_footprint_refit"],
                         "named_refit")
        self.assertEqual(tiers["declared_vs_actual_receipt"],
                         "receipt_consistency")
        self.assertEqual(tiers["stair_core_evidence"],
                         "evidence_citation")
        self.assertEqual(tiers["building_footprint"],
                         "placed_or_capped_named")

    def test_brief_markers_separate_the_pairs(self):
        for probe in CHANNEL_PROBE_SET:
            if probe.brief_requirement == "explicit":
                self.assertIn(probe.brief_marker, probe.case.prompt)
                self.assertEqual(probe.credit_basis_rule,
                                 "brief_required")
            else:
                self.assertNotIn(probe.brief_marker,
                                 probe.case.prompt)
                self.assertNotEqual(probe.credit_basis_rule,
                                    "brief_required")
            self.assertTrue(probe.criterion.strip())

    def test_unpaired_channel_refused_by_name(self):
        broken = tuple(c for c in CHANNEL_PROBE_SET
                       if c.case.case_id != "probe-skyline-omitted")
        with self.assertRaisesRegex(ValueError, "skyline_hierarchy"):
            channel_probe_coverage(broken)

    def test_explicit_case_cannot_claim_spontaneous_credit(self):
        first = CHANNEL_PROBE_SET[0]
        forged = dataclasses.replace(
            first,
            credit_basis_rule=(
                "model_spontaneous_if_declared_else_"
                "omission_no_credit"))
        with self.assertRaisesRegex(ValueError, "credit"):
            channel_probe_coverage((forged,) + CHANNEL_PROBE_SET[1:])

    def test_omitted_prompt_mentioning_channel_refused(self):
        omitted = next(c for c in CHANNEL_PROBE_SET
                       if c.brief_requirement == "omitted")
        forged = dataclasses.replace(
            omitted,
            case=dataclasses.replace(
                omitted.case,
                prompt=omitted.case.prompt + omitted.brief_marker))
        rest = tuple(c for c in CHANNEL_PROBE_SET if c is not omitted)
        with self.assertRaisesRegex(ValueError, "must not mention"):
            channel_probe_coverage((forged,) + rest)

    def test_unknown_channel_refused_by_name(self):
        forged = dataclasses.replace(CHANNEL_PROBE_SET[0],
                                     channel="teleport")
        with self.assertRaisesRegex(ValueError, "teleport"):
            channel_probe_coverage((forged,) + CHANNEL_PROBE_SET[1:])


if __name__ == "__main__":
    unittest.main()

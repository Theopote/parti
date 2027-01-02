"""Increment 259: building footprint dimensions in a brief
are not the site size.

The footprint-reallocation probe run (2027-01-02, cap 27,
13 calls) capped 8/10 declared footprints -- but every
brief's first dimension was the principal's footprint
("主楼占地24x16米"), and _extract_dimensions read it as
the site, shrinking each site to its principal building.
The caps measured that misparse, not the 255/256 anchor
reallocation. These tests pin the corrected reading.
"""

import unittest

from parti.architect_agent import _extract_dimensions


class SiteDimensionParsingTests(unittest.TestCase):
    def test_principal_footprint_is_not_the_site(self):
        w, d, _f, notes = _extract_dimensions(
            "合院建筑群总图，主楼占地24x16米、副楼占地12x10米")
        self.assertIsNone(w)
        self.assertIsNone(d)
        self.assertEqual(len(notes), 2)
        self.assertIn("24x16", notes[0])
        self.assertIn("not read as site", notes[0])

    def test_street_and_hillside_probe_briefs(self):
        for prompt in ("街区建筑群总图，主楼占地14x24米",
                       "山地建筑群总图，山顶两栋各占地18x12米"):
            w, d, _f, notes = _extract_dimensions(prompt)
            self.assertEqual((w, d), (None, None), prompt)
            self.assertTrue(notes, prompt)

    def test_site_dimension_after_footprint_still_wins(self):
        w, d, _f, notes = _extract_dimensions(
            "主楼占地24x16米，用地48x42米")
        self.assertEqual((w, d), (48.0, 42.0))
        self.assertEqual(len(notes), 1)

    def test_site_marker_before_dimension_keeps_site_reading(self):
        w, d, _f, notes = _extract_dimensions(
            "建筑群总图，用地48x42米，主楼占地24x16米")
        self.assertEqual((w, d), (48.0, 42.0))
        self.assertEqual(notes, [])

    def test_unmarked_dimension_keeps_legacy_site_reading(self):
        w, d, floors, notes = _extract_dimensions(
            "24x20米两层新中式合院别墅")
        self.assertEqual((w, d, floors), (24.0, 20.0, 2))
        self.assertEqual(notes, [])

    def test_english_footprint_not_site(self):
        w, d, _f, notes = _extract_dimensions(
            "masterplan, main hall footprint 24x16m, "
            "site 48x42m")
        self.assertEqual((w, d), (48.0, 42.0))
        self.assertEqual(len(notes), 1)


if __name__ == "__main__":
    unittest.main()

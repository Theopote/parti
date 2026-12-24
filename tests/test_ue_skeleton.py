"""Consistency checks for the UE plugin skeleton drafts (increment 7).

The drafts under ue-skeleton/ are UNVERIFIED (never compiled). These
tests do not claim they compile; they pin that the drafts, the
evaluation doc and the Python contracts agree with each other, and
that no external-concept naming (Tectonic*) leaks in.
"""
import json
import re
import unittest
from pathlib import Path

from parti.geometry import signed_area, to_ue_polygon_cm
from parti.skeleton import (EnvelopeSegment, outward_normal,
                            segment_endpoints_m)

ROOT = Path(__file__).resolve().parent.parent
SKEL = ROOT / "ue-skeleton"
DOC = (ROOT / "docs" / "ue-plugin-skeleton.md").read_text()


class TestWindingContract(unittest.TestCase):
    def test_y_flip_reverses_and_normalisation_restores_ccw(self):
        ccw_m = [(0.0, 0.0), (10.0, 0.0), (10.0, 5.0), (0.0, 5.0)]
        self.assertGreater(signed_area(ccw_m), 0)
        raw_flip = [(x * 100.0, -y * 100.0) for x, y in ccw_m]
        self.assertLess(signed_area(raw_flip), 0)  # flip really flips
        converted = to_ue_polygon_cm(ccw_m)
        self.assertGreater(signed_area(converted), 0)  # restored CCW
        self.assertEqual(sorted(converted), sorted(raw_flip))

    def test_clockwise_input_not_reversed_into_ccw_claim(self):
        cw_m = [(0.0, 0.0), (0.0, 5.0), (10.0, 5.0), (10.0, 0.0)]
        self.assertLess(signed_area(cw_m), 0)
        converted = to_ue_polygon_cm(cw_m)
        # Only the flip is undone; input orientation is preserved
        # as-is (CW in, CW out after flip+restore), not "fixed".
        self.assertLess(signed_area(converted), 0)


class TestSegmentDirectionContract(unittest.TestCase):
    def test_u_cross_v_points_outward_on_every_edge(self):
        # U = end-start (z=0), V = up (0,0,1); W = U x V = (Uy, -Ux, 0)
        for edge in ("south", "north", "west", "east"):
            seg = EnvelopeSegment(
                id="s", edge=edge, floor=0, start_m=2.0, end_m=5.0,
                height_m=3.0, adjacent_zone="r", adjacent_use="living",
                facade_hierarchy="primary", structural_bay_span_m=3.0,
                daylight_priority="high")
            (x1, y1), (x2, y2) = segment_endpoints_m(seg, 12.0, 10.0)
            ux, uy = x2 - x1, y2 - y1
            wx, wy = uy, -ux
            nx, ny = outward_normal(edge)
            self.assertGreater(wx * nx + wy * ny, 0,
                               f"{edge}: W must point outward")


class TestSkeletonDrafts(unittest.TestCase):
    def test_uplugin_modules_and_honesty(self):
        data = json.loads((SKEL / "Parti.uplugin").read_text())
        modules = {m["Name"]: m["Type"] for m in data["Modules"]}
        self.assertEqual(modules, {"PartiCore": "Runtime",
                                   "PartiEditor": "Editor"})
        # No Content assets exist; claiming them would be a lie.
        self.assertFalse(data["CanContainContent"])
        self.assertIn("draft-unverified", data["VersionName"])
        # No engine version lock: Fab target version is Navi's call.
        self.assertNotIn("EngineVersion", data)

    def test_no_external_concept_naming(self):
        for path in SKEL.rglob("*"):
            if path.is_file():
                self.assertNotIn("Tectonic", path.read_text(),
                                 f"{path} leaks external naming")
                self.assertNotIn("Tectonic", path.name)

    def test_build_cs_deps_all_documented(self):
        for build in SKEL.rglob("*.Build.cs"):
            text = build.read_text()
            self.assertIn("UNVERIFIED", text)
            deps = re.findall(r'"([A-Za-z]+)",?\s*(?://.*)?\n', text)
            for dep in deps:
                if dep in ("Default",):
                    continue
                self.assertIn(dep, DOC,
                              f"{dep} in {build.name} undocumented")

    def test_headers_carry_contract_fields(self):
        skeleton = (SKEL / "Source/PartiCore/Public/Data"
                    / "PartiSkeletonTypes.h").read_text()
        for field in ("FPartiSiteSemantics", "bDoubleHeight",
                      "PrivacyLevel", "CantileverEdges", "MaxRidgeHeightCm",
                      "DiffusedOnly", "ContentHash", "GridIndexX"):
            self.assertIn(field, skeleton)
        style = (SKEL / "Source/PartiCore/Public/Data"
                 / "PartiStyleDNATypes.h").read_text()
        for field in ("TripartiteRatio", "SymmetryBias", "RhythmPattern",
                      "Palette", "LightingWashTempK", "OrnamentNodes",
                      "UnsupportedTraits", "WwrSouth"):
            self.assertIn(field, style)
        # GenAI ornament prompt must not exist in the contract.
        self.assertNotIn("Prompt", style)

    def test_parser_contract_no_silent_fallback(self):
        parser = (SKEL / "Source/PartiCore/Public/Data"
                  / "PartiJsonParser.h").read_text()
        self.assertIn("COLLECTED", parser)
        self.assertIn("never", parser.lower())


if __name__ == "__main__":
    unittest.main()

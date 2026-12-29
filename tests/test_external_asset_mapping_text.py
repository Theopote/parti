"""Increment 158: UE panel external-asset mapping text.

Increment 157 accepted external_asset_mapping at the compile
endpoints, but the editor panel had nowhere to type one. The
panel text format is a contract: one ``semantic = /Game/...``
per line, blank/comment lines skipped and counted, empty text
absent (no field sent), and any malformed line, duplicate or
malformed path invalid_named with every problem by line so the
panel refuses to send instead of compiling with a partial
mapping. The C++ mirror header is dependency-free and
differential-tested against the Python parser on the same
texts; panel/actor/client wiring is source-pinned (the Slate
and HTTP code itself is not compiled here -- that waits for
Navi's UE 5.8.4 machine, and parsing proves nothing about
asset existence or licence).
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from parti.tectonic_kit import (
    external_asset_mapping_text_template,
    parse_external_asset_mapping_text,
)

ROOT = Path(__file__).resolve().parents[1]
HEADER = (ROOT / "ue-plugin/Parti/Source/PartiCore/Public"
          "/Data/PartiExternalAssetMappingText.h")
PANEL = (ROOT / "ue-plugin/Parti/Source/PartiEditor/Private"
         "/UI/SPartiArchitectPanel.cpp").read_text(
             encoding="utf-8")
CLIENT = (ROOT / "ue-plugin/Parti/Source/PartiCore/Private"
          "/Network/PartiBackendClient.cpp").read_text(
              encoding="utf-8")
ACTOR = (ROOT / "ue-plugin/Parti/Source/PartiCore/Private"
         "/Actors/PartiBuildingActor.cpp").read_text(
             encoding="utf-8")

CASES = [
    "",
    "# only a comment\n\n   \n",
    "brick_red = /Game/Materials/M_Brick\n"
    "glass=/Game/M_Glass\n",
    "  brick_red   =   /Game/M_Brick  \n# note\n",
    "brick_red /Game/M_Brick\n",
    "brick_red = relative/path\n",
    "brick_red = /Game\n",
    "brick red = /Game/M_Brick\n",
    "= /Game/M_Brick\n",
    "brick_red = /Game/A\nbrick_red = /Game/B\n",
    "unknown_semantic_xyz = /Game/M_X\n",
    "brick_red = /Game/M_Brick\nbad line\nglass = nope\n",
    "brick_red = /Game/M_Brick\r\nglass = /Game/M_Glass\r\n",
]

HARNESS = r"""
#include <cstdio>
#include <string>
#include <vector>
#include "PartiExternalAssetMappingText.h"
using namespace PartiExternalAssetMappingText;
int main() {
    std::vector<std::string> Cases = {__CASES__};
    for (const std::string& Text : Cases) {
        FMappingTextReceipt R = Parse(Text);
        std::printf("STATUS %s HAS %d SKIPPED %d\n",
            R.Status.c_str(), R.bHasMapping ? 1 : 0,
            R.SkippedBlankOrCommentLines);
        for (const auto& Pair : R.Mapping) {
            std::printf("MAP %s %s\n", Pair.first.c_str(),
                Pair.second.c_str());
        }
        for (const FMappingTextError& E : R.Errors) {
            std::printf("ERR %d %s\n", E.Line,
                E.Problem.c_str());
        }
    }
    return 0;
}
"""


def cpp_literal(text):
    out = []
    for ch in text:
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


class MappingTextContractTests(unittest.TestCase):
    def test_empty_and_comment_only_text_is_absent(self):
        for text in ("", "# c\n\n  \n"):
            receipt = parse_external_asset_mapping_text(text)
            self.assertEqual(receipt["status"],
                             "absent_empty_text")
            self.assertIsNone(receipt["mapping"])
            self.assertEqual(receipt["errors"], [])
        self.assertEqual(
            parse_external_asset_mapping_text(
                "# c\n\n")["skipped_blank_or_comment_lines"], 2)

    def test_well_formed_text_parses_named(self):
        receipt = parse_external_asset_mapping_text(
            "# mine\nbrick_red = /Game/Materials/M_Brick\n"
            "glass=/Game/M_Glass\n")
        self.assertEqual(receipt["status"], "parsed_named")
        self.assertEqual(receipt["mapping"], {
            "brick_red": "/Game/Materials/M_Brick",
            "glass": "/Game/M_Glass"})
        self.assertEqual(receipt["declared_semantics"],
                         ["brick_red", "glass"])

    def test_every_bad_line_named_and_nothing_declared(self):
        receipt = parse_external_asset_mapping_text(
            "brick_red /Game/X\n"
            "glass = relative\n"
            "brick_red = /Game/A\n"
            "brick_red = /Game/B\n")
        self.assertEqual(receipt["status"], "invalid_named")
        self.assertIsNone(receipt["mapping"])
        self.assertEqual([e["line"] for e in receipt["errors"]],
                         [1, 2, 4])
        self.assertIn("duplicate semantic 'brick_red'",
                      receipt["errors"][2]["problem"])
        self.assertIn("line 3", receipt["errors"][2]["problem"])

    def test_unknown_semantic_passes_through_for_receipt(self):
        # Named downstream per slot (increment 156), not
        # rejected at the text boundary -- same as endpoint.
        receipt = parse_external_asset_mapping_text(
            "unknown_semantic_xyz = /Game/M_X\n")
        self.assertEqual(receipt["status"], "parsed_named")
        self.assertEqual(receipt["mapping"],
                         {"unknown_semantic_xyz": "/Game/M_X"})

    def test_template_declares_nothing_and_lists_required(self):
        template = external_asset_mapping_text_template()
        receipt = parse_external_asset_mapping_text(template)
        self.assertEqual(receipt["status"], "absent_empty_text")
        self.assertIn("# glass = \n", template)
        for line in template.splitlines():
            self.assertTrue(line.startswith("#"), line)

    def test_non_string_text_rejected(self):
        with self.assertRaises(ValueError):
            parse_external_asset_mapping_text(None)


class MappingTextCppMirrorTests(unittest.TestCase):
    def test_cpp_mirror_matches_python_on_same_texts(self):
        compiler = shutil.which("g++") or shutil.which("c++")
        if not compiler:
            self.skipTest("no host C++ compiler (g++/c++) found; "
                          "mirror differential not run")
        harness = HARNESS.replace(
            "__CASES__",
            ", ".join(cpp_literal(c) for c in CASES))
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "harness.cpp"
            src.write_text(harness, encoding="utf-8")
            exe = Path(tmp) / "harness"
            build = subprocess.run(
                [compiler, "-std=c++17", "-Wall", "-Wextra",
                 "-Werror", "-I", str(HEADER.parent),
                 str(src), "-o", str(exe)],
                capture_output=True, text=True)
            self.assertEqual(build.returncode, 0, build.stderr)
            run = subprocess.run([str(exe)], capture_output=True,
                                 text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
        blocks, current = [], None
        for line in run.stdout.splitlines():
            if line.startswith("STATUS "):
                current = {"map": {}, "errors": []}
                parts = line.split()
                current["status"] = parts[1]
                current["has"] = parts[3] == "1"
                current["skipped"] = int(parts[5])
                blocks.append(current)
            elif line.startswith("MAP "):
                _, semantic, path = line.split(" ", 2)
                current["map"][semantic] = path
            elif line.startswith("ERR "):
                _, lineno, problem = line.split(" ", 2)
                current["errors"].append(
                    (int(lineno), problem))
        self.assertEqual(len(blocks), len(CASES))
        for text, block in zip(CASES, blocks):
            receipt = parse_external_asset_mapping_text(text)
            self.assertEqual(block["status"], receipt["status"],
                             text)
            self.assertEqual(
                block["has"], receipt["mapping"] is not None,
                text)
            self.assertEqual(
                block["skipped"],
                receipt["skipped_blank_or_comment_lines"], text)
            # On invalid text Python still lists what parsed
            # before the errors in declared_semantics; the
            # mapping itself is None in both.
            expected_map = receipt["mapping"] or {
                s: None for s in receipt["declared_semantics"]}
            self.assertEqual(sorted(block["map"]),
                             sorted(expected_map), text)
            if receipt["mapping"]:
                self.assertEqual(block["map"],
                                 receipt["mapping"], text)
            self.assertEqual(
                block["errors"],
                [(e["line"], e["problem"])
                 for e in receipt["errors"]], text)


class MappingTextWiringTests(unittest.TestCase):
    def test_panel_validates_before_dispatch(self):
        self.assertIn("SMultiLineEditableTextBox", PANEL)
        self.assertIn("ValidateExternalAssetMappingText", PANEL)
        self.assertIn("nothing sent", PANEL)
        self.assertIn(
            "Actor->ExternalAssetMappingText = "
            "ExternalAssetMappingText;", PANEL)
        # Increment 159 wired design-from-brief too; the label
        # says so instead of naming a gap that no longer exists.
        self.assertIn("and design-from-brief", PANEL)
        self.assertNotIn("not design-from-brief yet", PANEL)

    def test_client_attaches_mapping_to_four_endpoints(self):
        # Three SetObjectField sites (compile, form compile,
        # design) plus the masterplan Printf-appended field;
        # increment 161 added the sculpt recompile site (4 -> 5);
        # increment 165 added the critique/apply site (5 -> 6).
        self.assertEqual(
            CLIENT.count('TEXT("external_asset_mapping")')
            + CLIENT.count(r'\"external_asset_mapping\"'), 6)
        self.assertIn("ParseMappingTextForRequest", CLIENT)
        self.assertIn("nothing sent", CLIENT)
        # Increment 159 regression pin: increment 158's count
        # passed while the masterplan append sat in
        # RequestCameraPlan (Mapping undefined there, masterplan
        # silently dropping the mapping). Pin the field to the
        # function that parsed it, and out of the camera plan.
        masterplan = CLIENT.split(
            "FPartiBackendClient::RequestMasterplan", 1)[1].split(
            "FPartiBackendClient::RequestHealthCheck", 1)[0]
        self.assertIn("external_asset_mapping", masterplan)
        camera = CLIENT.split(
            "FPartiBackendClient::RequestCameraPlan", 1)[1].split(
            "FPartiBackendClient::RequestMasterplan", 1)[0]
        self.assertNotIn("external_asset_mapping", camera)
        design = CLIENT.split(
            "FPartiBackendClient::RequestDesignFromPrompt",
            1)[1].split(
            "FPartiBackendClient::RequestCandidatesSummary", 1)[0]
        self.assertIn("external_asset_mapping", design)
        self.assertIn("ParseMappingTextForRequest", design)

    def test_actor_passes_mapping_text_to_all_compiles(self):
        # Masterplan, single, form compile, design-from-brief;
        # increment 161 added sculpt one-shot + live (4 -> 6).
        self.assertEqual(
            ACTOR.count("ExternalAssetMappingText"), 6)


if __name__ == "__main__":
    unittest.main()

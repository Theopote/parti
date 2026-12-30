"""CLI external asset mapping file (increment 163).

The UE panel (158) and every scene endpoint (157/159/160/161)
accept a declared WP-9 mapping, but the CLI hybrid/masterplan
compiles had nowhere to declare one. ``--external-asset-mapping
PATH`` reads the exact panel text format through the same
parser: invalid text refuses the whole file by line, an
empty/comment-only file declares nothing and says so, a
mapping given to a mode that compiles no scene is refused by
name instead of silently ignored, and a parsed mapping prints
where it landed per kit (applied declared-unverified, unknown
semantics and unmapped slots named).
"""

import contextlib
import io
import pathlib
import tempfile
import unittest

from parti.__main__ import main


class CliExternalAssetMappingTests(unittest.TestCase):
    def _run(self, argv, mapping_text=None):
        tmp = None
        if mapping_text is not None:
            tmp = tempfile.NamedTemporaryFile(
                "w", suffix=".txt", delete=False,
                encoding="utf-8")
            tmp.write(mapping_text)
            tmp.close()
            argv = [*argv, "--external-asset-mapping", tmp.name]
        out, err = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stdout(out), \
                    contextlib.redirect_stderr(err):
                main(argv)
        finally:
            self._last_out, self._last_err = out.getvalue(), err.getvalue()
            if tmp is not None:
                pathlib.Path(tmp.name).unlink(missing_ok=True)
        return out.getvalue(), err.getvalue()

    def test_typology_hybrid_applies_and_names_unknown(self):
        out, _ = self._run(
            ["house", "--typology", "bar", "--style",
             "neo_chinese", "--hybrid"],
            "white_lime_plaster = /Game/Materials/M_Plaster\n"
            "bogus_sem = /Game/X\n")
        self.assertIn("partial_external_declared_named_fallback",
                      out)
        self.assertIn(
            "'white_lime_plaster': '/Game/Materials/M_Plaster'",
            out)
        # Increment 173: declared-only naming, not bare applied.
        self.assertIn("applied_paths_declared_only", out)
        self.assertIn("declared only, unverified", out)
        self.assertIn(
            "unknown semantics not applied ['bogus_sem']", out)
        self.assertIn("unmapped slots on named kit fallback", out)
        self.assertIn("'glass'", out)

    def test_masterplan_applies_mapping(self):
        out, _ = self._run(
            ["--masterplan", "courtyard_complex"],
            "white_lime_plaster = /Game/Materials/M_Plaster\n")
        self.assertIn("external asset mapping [neo_chinese]:",
                      out)
        self.assertIn("/Game/Materials/M_Plaster", out)

    def test_invalid_file_refused_whole_by_line(self):
        with self.assertRaises(SystemExit) as ctx:
            self._run(
                ["house", "--typology", "bar", "--hybrid"],
                "white_lime_plaster = /Game/Materials/M_Plaster\n"
                "not a declaration\n")
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("invalid_named", self._last_err)
        self.assertIn("line 2", self._last_err)
        self.assertNotIn("hybrid scene", self._last_out)

    def test_missing_file_named_not_compiled(self):
        out, err = io.StringIO(), io.StringIO()
        with self.assertRaises(SystemExit) as ctx:
            with contextlib.redirect_stdout(out), \
                    contextlib.redirect_stderr(err):
                main(["house", "--typology", "bar", "--hybrid",
                      "--external-asset-mapping",
                      "/nonexistent/parti-mapping.txt"])
        self.assertEqual(ctx.exception.code, 2)
        self.assertIn("could not be read", err.getvalue())
        self.assertNotIn("hybrid scene", out.getvalue())

    def test_mapping_without_scene_compile_refused_named(self):
        # Plain house and typology-without-hybrid compile no
        # scene; accepting the flag there would silently drop
        # a declared mapping.
        for argv in (["house"],
                     ["house", "--typology", "bar"]):
            with self.subTest(argv=argv):
                with self.assertRaises(SystemExit) as ctx:
                    self._run(
                        argv,
                        "glass = /Game/Materials/M_Glass\n")
                self.assertEqual(ctx.exception.code, 2)

    def test_empty_file_declares_nothing_named(self):
        out, _ = self._run(
            ["house", "--typology", "bar", "--hybrid"],
            "# worksheet only, nothing declared\n\n")
        self.assertIn("absent_empty_text", out)
        self.assertIn("compiled without a mapping", out)
        self.assertNotIn("applied {", out)


if __name__ == "__main__":
    unittest.main()

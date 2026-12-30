"""Architecture queue P2-1: cross-module private imports converge.

Increment 191 (first batch): every helper imported across modules
outside the ``parti.compiler`` subpackage got a public name
(``parti.tools.dna_to_dict`` / ``validate_tool_call``,
``parti.plot_polygon.is_simple_polygon`` / ``point_in_poly_inclusive``
/ ``segment_crosses_open_rect``, ``parti.llm.unknown_fields`` /
``parse_gaps`` / ``parse_gene_reports`` / ``string_field`` /
``urllib_transport``); the underscore names remain as aliases.

Increment 192 (second batch): the ten helpers sibling compiler
modules import from ``parti.compiler.types`` (``ShellBuilder`` /
``pt_ue`` / ``build_metrics`` / ``validate_dna`` / ``rotate_xy`` /
``window_kit_tag`` / ``EPS`` / ``SLOT`` / ``validate_volume`` /
``DOOR_ROLES``, 45 import sites) got public names the same way.

Increment 193 (third batch): the eleven helpers sibling compiler
modules and the facade import from ``parti.compiler.facades``
(the ``emit_*`` facade emitters, ``lattice_state`` /
``flush_lattice_state`` / ``trait_degradation`` /
``unconsumed_traits`` / ``LATTICE_KIND``, 31 import sites) got
public names the same way.

Increment 194 (fourth batch): the last five helpers (``WP5_ROOFS`` /
``compile_curved_or_pitched_roof`` / ``compile_wp5_roof`` from
``parti.compiler.roofs``, ``emit_site_works`` from
``parti.compiler.site_works``, ``compile_building_into`` from
``parti.compiler.typology_compiler``, 18 import sites) got public
names the same way, so no cross-module ``_private`` import remains
anywhere in the package.  This test pins that zero baseline so a new
cross-module private import fails loudly instead of quietly widening
the private surface again.
"""

import ast
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "parti"

# Baseline after increment 194: 105 total cross-module private imports
# before increment 191, 11 promoted there, 45 more (compiler.types)
# promoted in increment 192, 31 more (compiler.facades) promoted in
# increment 193, and the last 18 (roofs 12, site_works 3,
# typology_compiler 3) promoted in increment 194 -- none remaining.
REMAINING_PRIVATE_IMPORT_BASELINE = 0


def _module_name(path: pathlib.Path) -> str:
    parts = list(path.relative_to(ROOT).with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _resolve_import_from(importer: str, path: pathlib.Path,
                         node: ast.ImportFrom) -> str:
    if node.level == 0:
        return node.module or ""
    package = importer.split(".")
    if path.name != "__init__.py":
        package = package[:-1]
    keep = package[:len(package) - node.level + 1]
    return ".".join(keep + ([node.module] if node.module else []))


def cross_module_private_imports():
    found = []
    for path in sorted(PACKAGE.rglob("*.py")):
        importer = _module_name(path)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom):
                continue
            source = _resolve_import_from(importer, path, node)
            if not source or source == importer:
                continue
            for alias in node.names:
                if alias.name.startswith("_") and not \
                        alias.name.startswith("__"):
                    found.append((importer, source, alias.name))
    return found


def _is_compiler_internal(importer: str, source: str) -> bool:
    if source.startswith("parti.compiler"):
        return importer.startswith("parti.compiler") or \
            importer == "parti.hybrid_compiler"
    return False


class ModuleBoundaryTests(unittest.TestCase):
    def test_no_private_imports_outside_compiler_subpackage(self):
        offenders = [
            f"{importer} imports {name} from {source}"
            for importer, source, name in cross_module_private_imports()
            if not _is_compiler_internal(importer, source)
        ]
        self.assertEqual(offenders, [])

    def test_remaining_private_import_baseline_is_pinned(self):
        remaining = cross_module_private_imports()
        self.assertEqual(
            len(remaining), REMAINING_PRIVATE_IMPORT_BASELINE,
            "cross-module private import count moved; a P2-1 batch "
            "shrinking it updates the pin, anything else is a new "
            "private-surface widening to name")

    def test_types_helpers_are_public_with_underscore_aliases(self):
        from parti.compiler import types

        for public in ("ShellBuilder", "pt_ue", "build_metrics",
                       "validate_dna", "rotate_xy", "window_kit_tag",
                       "EPS", "SLOT", "validate_volume", "DOOR_ROLES"):
            self.assertIs(getattr(types, public),
                          getattr(types, "_" + public),
                          f"parti.compiler.types.{public}")

    def test_facades_helpers_are_public_with_underscore_aliases(self):
        from parti.compiler import facades

        for public in ("emit_diagonal_struts", "emit_eave_brackets",
                       "emit_lattice_screen", "emit_loggia_recess",
                       "emit_perimeter_gallery", "emit_volume_tectonics",
                       "flush_lattice_state", "lattice_state",
                       "trait_degradation", "unconsumed_traits",
                       "LATTICE_KIND"):
            self.assertIs(getattr(facades, public),
                          getattr(facades, "_" + public),
                          f"parti.compiler.facades.{public}")

    def test_last_helpers_are_public_with_underscore_aliases(self):
        from parti.compiler import roofs, site_works, typology_compiler

        pairs = [
            (roofs, "WP5_ROOFS"),
            (roofs, "compile_curved_or_pitched_roof"),
            (roofs, "compile_wp5_roof"),
            (site_works, "emit_site_works"),
            (typology_compiler, "compile_building_into"),
        ]
        for module, public in pairs:
            self.assertIs(getattr(module, public),
                          getattr(module, "_" + public),
                          f"{module.__name__}.{public}")

    def test_promoted_helpers_are_public_with_underscore_aliases(self):
        from parti import llm, plot_polygon, tools

        pairs = [
            (tools, "dna_to_dict", "_dna_to_dict"),
            (tools, "validate_tool_call", "_validate_call"),
            (plot_polygon, "is_simple_polygon", "_is_simple_polygon"),
            (plot_polygon, "point_in_poly_inclusive",
             "_point_in_poly_inclusive"),
            (plot_polygon, "segment_crosses_open_rect",
             "_segment_crosses_open_rect"),
            (llm, "unknown_fields", "_unknown_fields"),
            (llm, "parse_gaps", "_parse_gaps"),
            (llm, "parse_gene_reports", "_parse_gene_reports"),
            (llm, "string_field", "_string"),
            (llm, "urllib_transport", "_urllib_transport"),
        ]
        for module, public, private in pairs:
            self.assertIs(getattr(module, public),
                          getattr(module, private),
                          f"{module.__name__}.{public}")


if __name__ == "__main__":
    unittest.main()

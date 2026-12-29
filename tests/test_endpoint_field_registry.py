"""Increment 167: endpoint field registry completeness.

Mlin's 2026-12-29 review: increments 158-161 each found one
more entry point silently dropping external_asset_mapping,
because the field lists lived separately in every handler
and nobody could enumerate the entry points. The registry
in parti.server is now the single source for top-level
fields; these tests parse the dispatch and go red when a
route is dispatched but not registered, when a handler
keeps its own top-level field list, or when an endpoint's
external_asset_mapping disposition is missing or dishonest.
The audit also found /v1/export/drawings silently ignoring
a mapping declared in its nested masterplan body; that is
now named in the pack degradations.
"""
import ast
import json
import unittest
from pathlib import Path

from parti.backend import Backend
from parti.server import (ENDPOINT_FIELD_REGISTRY,
                          endpoint_field_registry,
                          handle_drawing_pack_request)

SERVER_SRC = (Path(__file__).resolve().parent.parent
              / "parti" / "server.py")


def _dispatch_routes():
    """(method, route) pairs actually dispatched, parsed
    from the handler source -- not from the registry."""
    tree = ast.parse(SERVER_SRC.read_text(encoding="utf-8"))
    routes = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.FunctionDef):
            continue
        if node.name not in ("_do_get", "do_POST"):
            continue
        method = "GET" if node.name == "_do_get" else "POST"
        for sub in ast.walk(node):
            if (isinstance(sub, ast.Compare)
                    and isinstance(sub.left, ast.Name)
                    and sub.left.id == "route"
                    and len(sub.comparators) == 1
                    and isinstance(sub.comparators[0],
                                   ast.Constant)):
                routes.add((method, sub.comparators[0].value))
    return routes


class EndpointFieldRegistryTests(unittest.TestCase):
    def test_every_dispatched_route_is_registered(self):
        dispatched = _dispatch_routes()
        self.assertTrue(dispatched)
        self.assertEqual(dispatched,
                         set(ENDPOINT_FIELD_REGISTRY))

    def test_no_handler_keeps_its_own_top_level_field_list(self):
        # Top-level body validation must go through the
        # registry; a literal _reject_unknown(body, {...})
        # anywhere else is a second source of truth.
        tree = ast.parse(
            SERVER_SRC.read_text(encoding="utf-8"))
        offenders = []
        registry_routes = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, "id", None)
            if name == "_reject_unknown" and node.args and \
                    isinstance(node.args[0], ast.Name) and \
                    node.args[0].id == "body":
                offenders.append(node.lineno)
            if name == "_reject_unknown_for":
                registry_routes.append(node.args[1].value)
        # The one _reject_unknown(body, ...) left is inside
        # _reject_unknown_for itself.
        self.assertEqual(len(offenders), 1)
        post_routes = {route for method, route
                       in ENDPOINT_FIELD_REGISTRY
                       if method == "POST"}
        # Every POST route validates through the registry
        # except /v1/command, whose envelope is enforced by
        # parti.backend (pinned below).
        self.assertEqual(set(registry_routes),
                         post_routes - {"/v1/command"})
        self.assertEqual(len(registry_routes),
                         len(set(registry_routes)))

    def test_command_envelope_fields_match_backend(self):
        entry = ENDPOINT_FIELD_REGISTRY[("POST", "/v1/command")]
        self.assertEqual(set(entry["fields"]),
                         set(Backend._ENVELOPE_FIELDS))

    def test_mapping_disposition_is_honest_for_every_route(self):
        for (method, route), entry in \
                ENDPOINT_FIELD_REGISTRY.items():
            with self.subTest(route=f"{method} {route}"):
                disposition = entry["external_asset_mapping"]
                self.assertIn(
                    disposition,
                    ("accepted", "not_applicable_named"))
                self.assertTrue(
                    entry["external_asset_mapping_reason"]
                    .strip())
                if disposition == "accepted":
                    self.assertIn("external_asset_mapping",
                                  entry["fields"])
                    self.assertTrue(entry["compiles_scene"])
                else:
                    self.assertNotIn(
                        "external_asset_mapping",
                        entry["fields"])

    def test_scene_compiling_exceptions_are_exactly_named(self):
        # A scene-compiling endpoint that does not accept
        # the mapping must be one of these two named
        # exceptions; a new one appearing here is the
        # 158-161 failure mode and must be decided, not
        # slipped in.
        exceptions = {
            route for (method, route), entry
            in ENDPOINT_FIELD_REGISTRY.items()
            if entry["compiles_scene"]
            and entry["external_asset_mapping"] != "accepted"
        }
        self.assertEqual(
            exceptions,
            {"/v1/export/drawings", "/v1/session/rollback"})

    def test_registry_copy_is_serializable_and_detached(self):
        copy = endpoint_field_registry()
        json.dumps(copy)
        self.assertEqual(len(copy),
                         len(ENDPOINT_FIELD_REGISTRY))
        copy["POST /v1/compile"]["fields"].append("bogus")
        self.assertNotIn(
            "bogus",
            ENDPOINT_FIELD_REGISTRY[("POST", "/v1/compile")]
            ["fields"])

    def test_drawings_nested_mapping_is_named_not_silent(self):
        out = handle_drawing_pack_request({
            "masterplan": {
                "layout": "courtyard_complex",
                "external_asset_mapping": {
                    "wall_brick": "/Game/Megascans/Wall_A"},
            },
        })
        named = [d for d in out["drawing_pack"]["degradations"]
                 if d["element_id"]
                 == "drawing_pack:external_asset_mapping"]
        self.assertEqual(len(named), 1)
        self.assertEqual(named[0]["kind"], "capability_gap")
        self.assertIn("wall_brick", named[0]["detail"])
        self.assertIn("does not affect the drawing pack",
                      named[0]["detail"])

    def test_drawings_without_mapping_names_nothing(self):
        out = handle_drawing_pack_request({
            "masterplan": {"layout": "courtyard_complex"},
        })
        self.assertFalse(any(
            d["element_id"]
            == "drawing_pack:external_asset_mapping"
            for d in out["drawing_pack"]["degradations"]))


if __name__ == "__main__":
    unittest.main()

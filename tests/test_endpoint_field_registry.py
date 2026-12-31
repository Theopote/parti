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
                          GET_ROUTES,
                          POST_BODY_ROUTES,
                          POST_CONTEXT_ROUTES,
                          NESTED_FIELD_REGISTRY,
                          PartiLocalServer,
                          endpoint_field_registry,
                          handle_drawing_pack_request,
                          nested_field_registry)

SERVER_SRC = (Path(__file__).resolve().parent.parent
              / "parti" / "server.py")
BACKEND_SRC = (Path(__file__).resolve().parent.parent
               / "parti" / "backend.py")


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
    # Increment 195 (P2-2 step 1): pure body-handler POST
    # routes dispatch through POST_BODY_ROUTES, not if/elif.
    # Increment 196 (P2-2 step 2): context POST routes and
    # GET routes dispatch through their tables the same way.
    routes.update(("POST", route) for route in POST_BODY_ROUTES)
    routes.update(("POST", route)
                  for route in POST_CONTEXT_ROUTES)
    routes.update(("GET", route) for route in GET_ROUTES)
    return routes


class EndpointFieldRegistryTests(unittest.TestCase):
    def test_every_dispatched_route_is_registered(self):
        dispatched = _dispatch_routes()
        self.assertTrue(dispatched)
        self.assertEqual(dispatched,
                         set(ENDPOINT_FIELD_REGISTRY))

    def test_post_body_route_table_agrees_with_registry(self):
        # Increment 195: table routes are registered POST
        # routes with callable handlers, and none is also
        # dispatched by an if/elif branch in do_POST (which
        # would make one of the two definitions dead).
        tree = ast.parse(SERVER_SRC.read_text(encoding="utf-8"))
        branch_routes = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) \
                    and node.name == "do_POST":
                for sub in ast.walk(node):
                    if (isinstance(sub, ast.Compare)
                            and isinstance(sub.left, ast.Name)
                            and sub.left.id == "route"
                            and len(sub.comparators) == 1
                            and isinstance(sub.comparators[0],
                                           ast.Constant)):
                        branch_routes.add(
                            sub.comparators[0].value)
        self.assertEqual(len(POST_BODY_ROUTES), 13)
        self.assertFalse(set(POST_BODY_ROUTES) & branch_routes)
        for route, handler in POST_BODY_ROUTES.items():
            with self.subTest(route=route):
                self.assertIn(("POST", route),
                              ENDPOINT_FIELD_REGISTRY)
                self.assertTrue(callable(handler))

    def test_all_route_tables_cover_registry_exactly(self):
        # Increment 196 (P2-2 step 2): context POST routes
        # (command/sessions/settings/critique/polygon) and
        # GET routes joined the declarative tables. The
        # three tables together are exactly the registry --
        # no route dispatched twice, none registered but
        # undispatched, and no route literal branch left in
        # _do_get/do_POST to drift from the tables.
        self.assertEqual(len(GET_ROUTES), 5)
        # 14 since increment 219 added /v1/session/export and
        # /v1/session/restore.
        self.assertEqual(len(POST_CONTEXT_ROUTES), 14)
        self.assertFalse(
            set(POST_BODY_ROUTES) & set(POST_CONTEXT_ROUTES))
        tabled = ({("GET", r) for r in GET_ROUTES}
                  | {("POST", r) for r in POST_BODY_ROUTES}
                  | {("POST", r)
                     for r in POST_CONTEXT_ROUTES})
        self.assertEqual(tabled, set(ENDPOINT_FIELD_REGISTRY))
        for table in (GET_ROUTES, POST_CONTEXT_ROUTES):
            for route, handler in table.items():
                with self.subTest(route=route):
                    self.assertTrue(callable(handler))
        tree = ast.parse(SERVER_SRC.read_text(encoding="utf-8"))
        branch_routes = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in (
                    "_do_get", "do_POST"):
                for sub in ast.walk(node):
                    if (isinstance(sub, ast.Compare)
                            and isinstance(sub.left, ast.Name)
                            and sub.left.id == "route"
                            and len(sub.comparators) == 1
                            and isinstance(sub.comparators[0],
                                           ast.Constant)):
                        branch_routes.add(
                            sub.comparators[0].value)
        self.assertEqual(branch_routes, set())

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



class NestedFieldRegistryTests(unittest.TestCase):
    """Increment 172: nested objects registered the same way
    as top-level fields (Mlin ordered this before
    declared_only)."""

    def test_every_fixed_nested_object_is_enforced(self):
        tree = ast.parse(SERVER_SRC.read_text(encoding="utf-8"))
        enforced = set()
        literal_lists = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, "id", None)
            if name == "_reject_unknown_nested":
                key = node.args[1]
                if isinstance(key, ast.Constant):
                    enforced.add(key.value)
                else:
                    # f"args:{action}" -- one key per action.
                    enforced.update(
                        k for k in NESTED_FIELD_REGISTRY
                        if k.startswith("args:"))
            if name == "_reject_unknown" and len(node.args) > 1 \
                    and isinstance(node.args[1],
                                   (ast.Set, ast.Dict)):
                literal_lists.append(node.lineno)
        # No parse site keeps its own literal field list.
        self.assertEqual(literal_lists, [])
        fixed = {k for k, e in NESTED_FIELD_REGISTRY.items()
                 if e["fields"] is not None}
        # command.* is enforced in parti.backend (pinned
        # below); everything else must be enforced here, and
        # nothing unregistered may be enforced.
        self.assertEqual(
            enforced,
            {k for k in fixed
             if not k.startswith("command.")})

    def test_command_payload_fields_match_backend(self):
        for action, fields in Backend._PAYLOAD_FIELDS.items():
            entry = NESTED_FIELD_REGISTRY[
                f"command.payload:{action}"]
            self.assertEqual(set(entry["fields"]), set(fields))
        registered = {k.split(":", 1)[1]
                      for k in NESTED_FIELD_REGISTRY
                      if k.startswith("command.payload:")}
        self.assertEqual(registered,
                         set(Backend._PAYLOAD_FIELDS))

    def test_tool_calls_fields_match_backend(self):
        # The literal set in backend._validate_calls.
        tree = ast.parse(BACKEND_SRC.read_text(encoding="utf-8"))
        found = None
        for node in ast.walk(tree):
            if isinstance(node, ast.Set) and {
                    e.value for e in node.elts
                    if isinstance(e, ast.Constant)} == {
                    "tool", "args", "reason"}:
                found = {"tool", "args", "reason"}
        self.assertIsNotNone(found)
        entry = NESTED_FIELD_REGISTRY[
            "command.payload.user_directive.tool_calls[]"]
        self.assertEqual(set(entry["fields"]), found)

    def test_plot_polygon_matches_site_polygon_route(self):
        self.assertEqual(
            set(NESTED_FIELD_REGISTRY["plot_polygon"]["fields"]),
            set(ENDPOINT_FIELD_REGISTRY[
                ("POST", "/v1/site/polygon")]["fields"]))

    def test_open_maps_name_why_they_are_open(self):
        for key, entry in NESTED_FIELD_REGISTRY.items():
            with self.subTest(key=key):
                self.assertTrue(entry["used_by"].strip())
                if entry["fields"] is None:
                    self.assertTrue(
                        entry["open_reason"].strip())
                else:
                    self.assertTrue(entry["fields"])
                    self.assertIsNone(entry["open_reason"])

    def test_nested_registry_copy_serializable_detached(self):
        copy = nested_field_registry()
        json.dumps(copy)
        self.assertEqual(len(copy), len(NESTED_FIELD_REGISTRY))
        copy["neighbors[]"]["fields"].append("bogus")
        self.assertNotIn(
            "bogus",
            NESTED_FIELD_REGISTRY["neighbors[]"]["fields"])
        self.assertIsNone(copy["geojson"]["fields"])

    def test_critique_args_inapplicable_field_named(self):
        # Before 172 the union list accepted seed_delta on
        # change_typology and silently ignored it.
        import urllib.error
        import urllib.request
        server = PartiLocalServer(port=0)
        server.start_background()
        try:
            for action, args in (
                    ("change_typology",
                     {"typology": "bar", "seed_delta": 1}),
                    ("switch_style",
                     {"style_id": "plain", "typology": "bar"}),
                    ("adjust_seed",
                     {"seed_delta": 1, "style_id": "plain"})):
                req = urllib.request.Request(
                    f"http://127.0.0.1:{server.port}"
                    "/v1/critique/apply",
                    data=json.dumps({
                        "confirmed": True, "action": action,
                        "args": args}).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST")
                with self.assertRaises(
                        urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req, timeout=10)
                self.assertEqual(ctx.exception.code, 422)
                detail = json.loads(
                    ctx.exception.read())["detail"]
                self.assertIn(f"args for {action}", detail)
        finally:
            server.stop()


if __name__ == "__main__":
    unittest.main()

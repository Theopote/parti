"""Local HTTP/JSON Backend Server for Unreal Engine (stdlib only).

Binds strictly to ``127.0.0.1`` by default (never exposes a public port
without explicit opt-in). Wraps Parti's deterministic Typology Solver,
Masterplan Solver, 3-Channel Hybrid Compiler, Style DNA presets, and
Backend state machine so the UE5 Editor plugin (``PartiCore`` /
``PartiEditor``) gets millisecond round-trip compilation with zero
logic duplication in C++.
"""
from __future__ import annotations

import hmac
import json
import math
import os
import threading
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Optional

from .architect_agent import (ArchitectSession, DesignBrief,
                              configure_llm_settings, get_llm_settings_status,
                              llm_configured)
from .llm import list_available_llm_models, test_llm_connection
from .backend import Backend
from .session_manager import SessionManager
from .camera_plan import plan_form_cameras
from .critique_pipeline import CameraCaptureRef, run_architectural_critique
from .examples import cafe, house, office, office_two_floor
from .form_grammar import (ROOF_FORMS, FormNode, FormRecipe,
                           cantilever_view_villa_recipe,
                           evaluate_form_recipe,
                           neo_chinese_courtyard_hall_recipe,
                           twin_tower_skybridge_recipe)
from .hybrid_compiler import (HYBRID_SCHEMA_VERSION,
                              compile_form_recipe_hybrid,
                              compile_masterplan_hybrid,
                              compile_typology_hybrid)
from .external_import import import_geojson, import_obj
from .interior_fitout import fit_out_form_recipe
from .ir import Degradation, Program, Site
from .masterplan import (MASTERPLAN_LAYOUTS, MasterplanSpec, TerrainGrid,
                         masterplan_from_subdivision, solve_masterplan)
from .plan_svg import render_typology_svg
from .site import (NeighborBuilding, Setbacks, SiteContext,
                   assess_neighbor_context)
from .site_strategy import derive_site_strategies
from .plot_polygon import PlotPolygon, solve_plot_polygon, solve_plot_subdivision
from .drawing_svg import export_drawing_pack
from .eval_harness import (EVAL_SET_VERSION, FIXED_INTENT_SET,
                           run_eval)
from .gene_retrieval import select_genes_for_intent
from .scene_export import export_hybrid_scene_obj
from .sculpt import SculptOp, sculpt_and_compile, sculpt_handle_manifest
from .style import PRESETS
from .tools import dna_to_dict
from .typology import (TYPOLOGIES, CourtyardVoid, MassingVolume,
                       solve_typology, typology_candidates)

_EXAMPLES = {
    "house": house,
    "cafe": cafe,
    "office": office,
    "office2": office_two_floor,
}

# Request-boundary honesty (increment 40): a field the handler does not
# consume is named and rejected instead of silently ignored (a typo'd
# "site_widt_m" must not quietly compile the default site), numbers are
# not silently coerced (bool/str/fractional seed or floor counts), and
# explicit empty collections do not fall back to defaults.
_MAX_BODY_BYTES = 16 * 1024 * 1024

# Local-server request guards (increment 181, external review
# adopted by Navi 2026-12-30): binding 127.0.0.1 alone does not
# stop a web page in the user's browser from POSTing to the
# backend (CSRF / DNS rebinding) -- e.g. rewriting the LLM
# settings so a stored key goes to an attacker endpoint. The UE
# plugin and CLI send no Origin, a loopback Host and
# application/json; anything else is named and rejected before
# dispatch. These guards do not authenticate a local process;
# that is the per-launch token below (increment 182).
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


def _loopback_authority_ok(authority: str) -> bool:
    """Exact loopback authority: one of _LOOPBACK_HOSTS (IPv6 in
    brackets) with an optional numeric port 1-65535, nothing else.

    Increment 250 (Host-whitelist confirmation, the 181/182
    residual): the previous parser took the text before the last
    colon / inside the first brackets, so malformed authorities
    passed as loopback -- "[::1]evil", "[::1] :18765",
    "localhost:abc", "localhost:", "localhost:99999" and the
    unbracketed "::1:18765" all passed. A browser sets Host from
    the URL authority and would not send those, but the guard is
    the named boundary and must not certify a malformed authority
    as loopback. Deliberately still rejected (named, not silent):
    "localhost." (trailing-dot FQDN), "127.1" and hex/octal IPv4
    spellings, "sub.localhost" -- only the three exact names the
    UE plugin and CLI actually send are loopback here.
    """
    if not authority or any(
            c.isspace() or ord(c) < 0x20 or ord(c) == 0x7F
            for c in authority):
        return False
    authority = authority.lower()
    if authority.startswith("["):
        end = authority.find("]")
        if end < 0:
            return False
        host, rest = authority[1:end], authority[end + 1:]
        if rest and not rest.startswith(":"):
            return False
        port = rest[1:] if rest else None
    else:
        if authority.count(":") > 1:
            return False
        host, sep, port = authority.partition(":")
        if not sep:
            port = None
    if host not in _LOOPBACK_HOSTS:
        return False
    if port is None:
        return True
    return port.isdigit() and 1 <= int(port) <= 65535


def _loopback_origin_ok(origin: str) -> bool:
    """Serialized loopback origin: http(s)://<loopback authority>.

    A real Origin header is exactly that -- no userinfo, path,
    query or fragment. The previous urlparse check accepted
    "http://localhost/path" and, because urlparse strips tabs,
    "http://local\thost"; both are now rejected by construction
    instead of by parser leniency.
    """
    origin = origin.strip(" \t")
    scheme, sep, authority = origin.partition("://")
    if not sep or scheme.lower() not in ("http", "https"):
        return False
    return _loopback_authority_ok(authority)


def request_guard_rejection(method: str, headers) -> tuple | None:
    """Return (status, detail) if the request must be rejected.

    ``headers`` is any mapping with .get (email.message.Message
    in the handler, a plain dict in tests).
    """
    # A duplicated guard header is ambiguous (the mapping .get
    # returns the first), so it is rejected by name rather than
    # judged on whichever copy happens to come first.
    get_all = getattr(headers, "get_all", None)
    if callable(get_all):
        for name in ("Host", "Origin", "Content-Type"):
            if len(get_all(name) or []) > 1:
                return (403, f"rejected: duplicate {name} headers; "
                             "the Parti backend only serves local "
                             "clients sending one of each")
    host = headers.get("Host")
    if (not isinstance(host, str)
            or not _loopback_authority_ok(host.strip(" \t"))):
        return (403, f"rejected: Host header {host!r} is not a "
                     "loopback host; the Parti backend only "
                     "serves local clients")
    origin = headers.get("Origin")
    if origin:
        if not isinstance(origin, str) or not _loopback_origin_ok(origin):
            return (403, f"rejected: Origin {origin!r} is not a "
                         "loopback origin; cross-site requests "
                         "to the local backend are refused")
    if method == "POST":
        content_type = (headers.get("Content-Type") or "")
        media_type = content_type.split(";", 1)[0].strip().lower()
        if media_type != "application/json":
            return (415, f"rejected: POST Content-Type "
                         f"{content_type!r} is not "
                         "application/json; simple-request "
                         "content types are refused")
    return None


# Per-launch backend token (increment 182, external review
# adopted by Navi 2026-12-30): the guards above stop a web page,
# but any local process could still POST to the backend and
# rewrite the LLM settings. When the UE panel launches the
# backend it generates a random token, passes it to the child
# through the environment (never the command line, never a
# log or receipt) and sends it on every request; the backend
# then requires it. A manually started backend without the
# env var stays unauthenticated -- named in the startup line
# and /health, never silent -- so the documented CLI flow
# keeps working, but it does not claim local-process auth.
BACKEND_TOKEN_ENV = "PARTI_BACKEND_TOKEN"
BACKEND_TOKEN_HEADER = "X-Parti-Token"


def backend_token_from_env() -> Optional[str]:
    token = (os.environ.get(BACKEND_TOKEN_ENV) or "").strip()
    return token or None


def token_rejection(headers, expected: Optional[str]) -> tuple | None:
    """(401, detail) when a token is configured and the request
    does not carry it. The token value is never echoed."""
    if not expected:
        return None
    supplied = headers.get(BACKEND_TOKEN_HEADER) or ""
    if not supplied:
        return (401, "rejected: backend token required "
                     f"({BACKEND_TOKEN_HEADER} header missing); "
                     "start the backend from the UE panel, "
                     "which generates a per-launch token")
    if not hmac.compare_digest(supplied, expected):
        return (401, "rejected: backend token mismatch; the "
                     "backend was launched with a different "
                     "per-launch token (restart it from the "
                     "UE panel)")
    return None


# Endpoint field registry (increment 167, Mlin 2026-12-29
# review): increments 158-161 each found one more entry point
# silently dropping external_asset_mapping because the field
# list lived separately in every handler and nobody could
# enumerate the entry points. This registry is now the single
# source for every route's top-level fields -- handlers reject
# unknown fields through _reject_unknown_for, and the test
# suite parses the dispatch below and goes red when a route
# is dispatched but not registered here, or when a registered
# field list and the handler drift apart. Every entry also
# records its external_asset_mapping disposition: "accepted"
# (the field is in the list and travels into the compiled
# scene) or "not_applicable_named" with the reason, so a new
# scene-compiling endpoint cannot quietly omit the mapping
# decision. Nested objects are registered the same way in
# NESTED_FIELD_REGISTRY below (increment 172).
def _endpoint(fields, *, compiles_scene, mapping, reason):
    return {
        "fields": frozenset(fields),
        "compiles_scene": compiles_scene,
        "external_asset_mapping": mapping,
        "external_asset_mapping_reason": reason,
    }


_ACCEPTED = "accepted"
_NOT_APPLICABLE = "not_applicable_named"

ENDPOINT_FIELD_REGISTRY = {
    ("GET", "/"): _endpoint(
        (), compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="service banner; compiles nothing"),
    ("GET", "/health"): _endpoint(
        (), compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="status report; compiles nothing"),
    ("GET", "/v1/settings/llm"): _endpoint(
        (), compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="reads LLM settings status; compiles nothing"),
    ("GET", "/v1/presets"): _endpoint(
        (), compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="lists style presets; compiles nothing"),
    ("GET", "/v1/plan.svg"): _endpoint(
        ("example", "typology", "style_id", "floor", "seed"),
        compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="renders a plan drawing; no kit material "
               "binding is presented"),
    ("POST", "/v1/compile"): _endpoint(
        ("example", "site_width_m", "site_depth_m",
         "max_floors", "floor_height_m", "typology",
         "style_id", "seed", "scene_name",
         "external_asset_mapping"),
        compiles_scene=True, mapping=_ACCEPTED,
        reason="declared mapping travels into the scene "
               "kit bindings (increment 157)"),
    ("POST", "/v1/candidates"): _endpoint(
        ("example", "site_width_m", "site_depth_m",
         "max_floors", "floor_height_m", "typologies",
         "seed"),
        compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="typology metrics only; no scene or material "
               "payload is returned"),
    ("POST", "/v1/masterplan"): _endpoint(
        ("layout", "style_family", "site_width_m",
         "site_depth_m", "seed", "name", "buildings",
         "terrain", "neighbors", "neighbor_radius_m",
         "neighbor_min_gap_m", "north_offset_deg",
         "plot_polygon", "skyline_gradient",
         "interior_fitout", "external_asset_mapping"),
        compiles_scene=True, mapping=_ACCEPTED,
        reason="one declared mapping applies to every kit "
               "in the masterplan scene (increment 157)"),
    ("POST", "/v1/form/compile"): _endpoint(
        ("preset", "recipe", "style_id", "roof_form",
         "external_asset_mapping"),
        compiles_scene=True, mapping=_ACCEPTED,
        reason="declared mapping travels into the scene "
               "kit bindings (increment 157)"),
    ("POST", "/v1/form/sculpt"): _endpoint(
        ("recipe", "ops", "locked_node_ids", "snap_m",
         "external_asset_mapping"),
        compiles_scene=True, mapping=_ACCEPTED,
        reason="mapping rides the drag recompile so a "
               "viewport drag cannot silently revert "
               "external materials (increment 161)"),
    ("POST", "/v1/form/interior-fitout"): _endpoint(
        ("preset", "recipe", "enabled", "programs"),
        compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="interior fit-out receipt only; no scene "
               "or kit binding is returned"),
    ("POST", "/v1/cameras/plan"): _endpoint(
        ("volumes", "neighbors", "street_edge",
         "courtyard", "entrance_xy"),
        compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="camera positions only; compiles nothing"),
    ("POST", "/v1/import/external"): _endpoint(
        ("format", "geojson", "origin_lon_lat",
         "floor_height_m", "obj_text", "unit",
         "source_frame"),
        compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="imports context geometry; binds no kit "
               "materials"),
    ("POST", "/v1/export/obj"): _endpoint(
        ("preset", "recipe", "style_id", "mtl_filename",
         "external_asset_mapping"),
        compiles_scene=True, mapping=_ACCEPTED,
        reason="declared paths are named per slot in the "
               "export instead of dropped at the file "
               "boundary (increment 164)"),
    ("POST", "/v1/export/drawings"): _endpoint(
        ("preset", "recipe", "style_id", "masterplan"),
        compiles_scene=True, mapping=_NOT_APPLICABLE,
        reason="drawing pack renders kit base colours and "
               "linework only; a UE asset path has no "
               "drawing representation, so the top-level "
               "field is refused by name and a mapping "
               "declared inside the nested masterplan body "
               "is named in the pack degradations instead "
               "of silently doing nothing"),
    ("POST", "/v1/command"): _endpoint(
        ("msg_id", "type", "action", "timestamp",
         "payload", "protocol_version"),
        compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="backend envelope protocol; returns style "
               "patches/receipts, no scene payload (payload "
               "fields are registered per action in "
               "parti.backend)"),
    ("POST", "/v1/eval/run"): _endpoint(
        ("mode", "case_ids"),
        compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="runs eval cases and returns scores; no "
               "scene payload is presented"),
    ("POST", "/v1/genes/select"): _endpoint(
        ("style_id", "intent", "max_genes", "max_chars",
         "declared_conflicts"),
        compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="selects style genes; compiles nothing"),
    ("POST", "/v1/site/strategy"): _endpoint(
        ("site_context", "neighbors", "entrance_edge",
         "view_compass", "neighbor_radius_m",
         "neighbor_min_gap_m", "terrain_drop_m",
         "terrain_high_edge"),
        compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="derives site strategies; compiles nothing"),
    ("POST", "/v1/design"): _endpoint(
        ("session_id", "prompt", "site_width_m",
         "site_depth_m", "max_floors", "style_id",
         "preferred_style", "typology",
         "preferred_typology", "is_masterplan",
         "masterplan_layout", "seed", "site_context",
         "neighbors", "entrance_edge", "view_compass",
         "terrain_drop_m", "terrain_high_edge",
         "external_asset_mapping"),
        compiles_scene=True, mapping=_ACCEPTED,
        reason="declared mapping travels through the "
               "design brief into the scene and snapshots "
               "(increment 159)"),
    ("POST", "/v1/design/candidates"): _endpoint(
        ("session_id", "prompt", "site_width_m",
         "site_depth_m", "max_floors", "style_id",
         "preferred_style", "typology",
         "preferred_typology", "is_masterplan",
         "masterplan_layout", "seed", "count",
         "selected_candidate_id", "selection_reason",
         "site_context", "neighbors", "entrance_edge",
         "view_compass", "terrain_drop_m",
         "terrain_high_edge", "external_asset_mapping"),
        compiles_scene=True, mapping=_ACCEPTED,
        reason="declared mapping is receipted in the "
               "comparison and applied on selection "
               "(increments 159-160)"),
    ("POST", "/v1/session/lock"): _endpoint(
        ("session_id", "element_id", "kind",
         "pinned_value", "reason"),
        compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="records a session lock; compiles nothing"),
    ("POST", "/v1/session/unlock"): _endpoint(
        ("session_id", "element_id"),
        compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="removes a session lock; compiles nothing"),
    ("POST", "/v1/session/rollback"): _endpoint(
        ("session_id", "version"),
        compiles_scene=True, mapping=_NOT_APPLICABLE,
        reason="restores a snapshot scene; the mapping "
               "declared at design time already travels "
               "inside the snapshot (increment 159), and "
               "rollback accepts no new declaration"),
    ("POST", "/v1/session/export"): _endpoint(
        ("session_id",),
        compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="exports the session state document (locks, "
               "snapshots, design log); snapshot-declared "
               "mappings ride inside the document verbatim, "
               "no new declaration is accepted here"),
    ("POST", "/v1/session/restore"): _endpoint(
        ("state", "replace_existing"),
        compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="restores an exported session state document; "
               "snapshot-declared mappings ride inside the "
               "document verbatim, no new declaration is "
               "accepted here"),
    ("POST", "/v1/settings/llm"): _endpoint(
        ("provider", "base_url", "model", "api_key",
         "clear"),
        compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="writes LLM settings; compiles nothing"),
    ("POST", "/v1/settings/llm/test"): _endpoint(
        ("timeout_s",),
        compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="tests the LLM connection; compiles "
               "nothing"),
    ("POST", "/v1/settings/llm/models"): _endpoint(
        ("timeout_s",),
        compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="lists live available models from the "
               "configured LLM provider; compiles nothing"),
    ("POST", "/v1/site/polygon"): _endpoint(
        ("vertices_m", "street_edge_indices",
         "setbacks_m", "north_offset_deg"),
        compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="solves a plot envelope; compiles nothing"),
    ("POST", "/v1/critique"): _endpoint(
        ("session_id", "scene_name", "typology",
         "style_id", "captures", "degradations"),
        compiles_scene=False, mapping=_NOT_APPLICABLE,
        reason="reviews captures; compiles nothing"),
    ("POST", "/v1/critique/apply"): _endpoint(
        ("confirmed", "session_id", "action", "args",
         "prompt", "typology", "style_id", "seed",
         "external_asset_mapping"),
        compiles_scene=True, mapping=_ACCEPTED,
        reason="confirmed redesign carries the declared "
               "mapping instead of reverting to kit "
               "starting parameters (increment 160)"),
}


def endpoint_field_registry() -> dict:
    """Serializable copy of ENDPOINT_FIELD_REGISTRY.

    Keys are "METHOD route"; field lists are sorted. The
    copy is detached: mutating it cannot rewrite the
    registry the handlers enforce.
    """
    return {
        f"{method} {route}": {
            "fields": sorted(entry["fields"]),
            "compiles_scene": entry["compiles_scene"],
            "external_asset_mapping":
                entry["external_asset_mapping"],
            "external_asset_mapping_reason":
                entry["external_asset_mapping_reason"],
        }
        for (method, route), entry
        in sorted(ENDPOINT_FIELD_REGISTRY.items())
    }


# Nested field registry (increment 172, Mlin 2026-12-29
# review, ordered before declared_only): increment 167 made
# top-level fields a single source, but every nested object
# still kept its own field list at its parse site -- the same
# enumeration failure one level down, and one list (critique
# args) was a union across actions, so a field that did not
# apply to the chosen action was silently ignored. Every
# nested object a handler parses is now registered here:
# handlers reject through _reject_unknown_nested, and the
# test suite goes red when a parse site keeps a literal list,
# when a registered key is never enforced, or when the
# backend command payload/tool_calls lists drift from here.
# Open maps (keys are user data, not a fixed field set) are
# registered with fields=None and the reason their keys
# cannot be enumerated, so "not in the registry" never has
# to be guessed at.
def _nested(fields, *, used_by):
    return {"fields": frozenset(fields), "used_by": used_by,
            "open_reason": None}


def _open_nested(reason, *, used_by):
    return {"fields": None, "used_by": used_by,
            "open_reason": reason}


_NEIGHBOR_FIELDS = ("name", "min_x_m", "min_y_m", "max_x_m",
                    "max_y_m", "height_m", "base_z_m")
_PLOT_POLYGON_FIELDS = ("vertices_m", "street_edge_indices",
                        "setbacks_m", "north_offset_deg")

NESTED_FIELD_REGISTRY = {
    "neighbors[]": _nested(
        _NEIGHBOR_FIELDS,
        used_by="/v1/masterplan, /v1/design, "
                "/v1/design/candidates, /v1/site/strategy "
                "(via _neighbors_from_request) and "
                "/v1/cameras/plan"),
    "site_context": _nested(
        ("plot_width_m", "plot_depth_m", "setbacks",
         "street_edges", "north_offset_deg",
         "preferred_main_orientation", "max_coverage"),
        used_by="/v1/design, /v1/design/candidates, "
                "/v1/site/strategy"),
    "site_context.setbacks": _nested(
        ("south", "north", "east", "west"),
        used_by="site_context.setbacks"),
    "declared_conflicts[]": _nested(
        ("gene_a", "gene_b", "detail"),
        used_by="/v1/genes/select"),
    "buildings[]": _nested(
        ("name", "example", "typology", "style_id"),
        used_by="/v1/masterplan (and the nested "
                "masterplan body of /v1/export/drawings)"),
    "terrain": _nested(
        ("origin_x_m", "origin_y_m", "cell_size_m",
         "heights_m"),
        used_by="/v1/masterplan"),
    "plot_polygon": _nested(
        _PLOT_POLYGON_FIELDS,
        used_by="/v1/masterplan layout='subdivision'; "
                "same field set as the /v1/site/polygon "
                "top level, pinned equal by test"),
    "recipe": _nested(
        ("name", "style_id", "nodes",
         "max_height_limit_m", "max_cantilever_ratio",
         "schema_version"),
        used_by="/v1/form/compile, /v1/form/sculpt, "
                "/v1/form/interior-fitout, /v1/export/obj, "
                "/v1/export/drawings"),
    "recipe.nodes[]": _nested(
        ("id", "op", "role", "x_m", "y_m", "z_m", "w_m",
         "d_m", "h_m", "floors", "rotation_deg",
         "roof_form", "is_void", "parent_id", "note"),
        used_by="recipe.nodes[]"),
    "programs[*]": _nested(
        ("example",),
        used_by="/v1/form/interior-fitout programs "
                "(keys are node ids, open by design)"),
    "ops[]": _nested(
        ("node_id", "handle", "delta"),
        used_by="/v1/form/sculpt"),
    "volumes[]": _nested(
        ("id", "role", "x_m", "y_m", "w_m", "d_m",
         "base_floor", "floors", "floor_height_m"),
        used_by="/v1/cameras/plan"),
    "courtyard": _nested(
        ("id", "kind", "x_m", "y_m", "w_m", "d_m",
         "elevation_m"),
        used_by="/v1/cameras/plan"),
    "captures[]": _nested(
        ("view_name", "image_path", "semantic_tags"),
        used_by="/v1/critique"),
    # Per action, not a union (increment 172): with the old
    # union list, change_typology carrying seed_delta (or
    # adjust_seed carrying typology) was accepted and the
    # inapplicable field silently did nothing.
    "args:change_typology": _nested(
        ("typology",), used_by="/v1/critique/apply"),
    "args:switch_style": _nested(
        ("style_id",), used_by="/v1/critique/apply"),
    "args:adjust_seed": _nested(
        ("seed_delta",), used_by="/v1/critique/apply"),
    # Enforced in parti.backend; registered here so the
    # command payload is enumerable from one place, with
    # tests pinning both sides equal.
    "command.payload:init_session": _nested(
        ("session_id",), used_by="/v1/command"),
    "command.payload:user_directive": _nested(
        ("session_id", "tool_calls", "text"),
        used_by="/v1/command"),
    "command.payload:sync_rollback": _nested(
        ("session_id", "state_version"),
        used_by="/v1/command"),
    "command.payload:critique_views_ready": _nested(
        ("session_id", "paths"), used_by="/v1/command"),
    "command.payload.user_directive.tool_calls[]": _nested(
        ("tool", "args", "reason"), used_by="/v1/command"),
    # Increment 219: the exported session-state document.
    # Top-level fields are fixed and enforced here; the deep
    # structure (locks/snapshots/decision records) is validated
    # field by field in ArchitectSessionState.from_dict, which
    # rejects unknown/missing fields at every level by name.
    "session_state": _nested(
        ("schema", "session_id", "version", "locks",
         "snapshots", "design_log", "evicted_versions",
         "last_proposal_context", "last_candidate_comparison",
         "last_candidate_source_version"),
        used_by="/v1/session/restore (state) and "
                "/v1/session/export (response)"),
    "external_asset_mapping": _open_nested(
        "keys are material semantic names, not a fixed "
        "field set; unknown or malformed semantics are "
        "named per slot in the application receipt "
        "(increment 156), never silently applied",
        used_by="every endpoint whose registry entry "
                "accepts external_asset_mapping"),
    "geojson": _open_nested(
        "a GeoJSON document; its structure is validated "
        "by parti.external_import, not by a field list",
        used_by="/v1/import/external format='geojson'"),
    "degradations[]": _open_nested(
        "scene degradation receipts forwarded for review; "
        "only 'kind' is read, entries without a non-empty "
        "kind are counted and named as malformed in the "
        "critique notes, unreviewed kinds are named",
        used_by="/v1/critique"),
    "command.payload.user_directive.tool_calls[].args":
        _open_nested(
            "fields are per tool; unknown args are named "
            "against TOOLS[name].required_args + optional_args in "
            "parti.tools.validate_tool_call",
            used_by="/v1/command"),
    "masterplan": _open_nested(
        "the nested /v1/masterplan body of "
        "/v1/export/drawings; its fields are the "
        "ENDPOINT_FIELD_REGISTRY entry for "
        "POST /v1/masterplan, enforced by "
        "_solve_masterplan_request",
        used_by="/v1/export/drawings"),
}


def nested_field_registry() -> dict:
    """Serializable detached copy of NESTED_FIELD_REGISTRY."""
    return {
        key: {
            "fields": (None if entry["fields"] is None
                       else sorted(entry["fields"])),
            "used_by": entry["used_by"],
            "open_reason": entry["open_reason"],
        }
        for key, entry in sorted(NESTED_FIELD_REGISTRY.items())
    }


def _reject_unknown(body: dict, allowed: set, route: str) -> None:
    unknown = sorted(set(body) - allowed)
    if unknown:
        raise ValueError(
            f"{route}: unknown field(s) {unknown}; "
            f"allowed fields: {sorted(allowed)}")


def _reject_unknown_for(body: dict, route: str) -> None:
    """Reject top-level fields the registry does not list
    for this POST route (increment 167)."""
    entry = ENDPOINT_FIELD_REGISTRY[("POST", route)]
    _reject_unknown(body, set(entry["fields"]), route)


def _reject_unknown_nested(obj: dict, key: str,
                           label: str) -> None:
    """Reject nested fields the registry does not list for
    this object (increment 172). ``label`` keeps the
    instance name (neighbors[2], recipe.nodes[0]) in the
    error; ``key`` is the NESTED_FIELD_REGISTRY entry."""
    entry = NESTED_FIELD_REGISTRY[key]
    if entry["fields"] is None:
        raise AssertionError(
            f"{key} is an open map ({entry['open_reason']}); "
            "it has no field list to enforce")
    _reject_unknown(obj, set(entry["fields"]), label)


def _int_field(value: Any, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer, got {value!r}")
    return value


def _seed(body: dict) -> int:
    return _int_field(body.get("seed", 0), "seed")


def _num_field(value: Any, name: str, *, positive: bool = False) -> float:
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or (positive and value <= 0)):
        bound = "a finite number > 0" if positive else "a finite number"
        raise ValueError(f"{name} must be {bound}, got {value!r}")
    return float(value)


def _str_field(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a string, got {value!r}")
    return value


def _optional_str_field(source: dict, name: str, default,
                        *, label: str = None,
                        non_empty: bool = False):
    """Optional string field, present-strict (increment 245).

    Absent returns ``default``; present must be a string --
    present null/false/0 used to read as omission through
    ``body.get(name) or default`` in the settings/critique
    handlers, silently substituting a default the caller never
    stated. ``non_empty`` fields (provider, scene/typology/
    style names) also reject "" (omit the field instead);
    fields whose empty string is a stated value (base_url/
    model/api_key clearing, prompt) keep it.
    """
    label = label or name
    if name not in source:
        return default
    value = _str_field(source[name], label)
    if non_empty and not value:
        raise ValueError(
            f"{label} must be a non-empty string when "
            "present; omit the field to state no value")
    return value


def _external_asset_mapping(body: dict):
    """WP-9 declared mapping (increment 157).

    Absent field -> None (no mapping declared, payload
    unchanged). Present must be an object of semantic ->
    UE asset path strings; anything else is named and
    rejected at the boundary, never coerced. Unknown or
    malformed semantics inside a well-typed object are not
    rejected here: the application receipt names them per
    slot and keeps kit starting parameters (increment 156).
    An explicit empty object is a declared empty mapping
    (every slot named fallback), not a silent default.
    """
    if "external_asset_mapping" not in body:
        return None
    raw = body["external_asset_mapping"]
    if not isinstance(raw, dict):
        raise ValueError(
            "external_asset_mapping must be an object of "
            f"semantic -> UE asset path strings, got {raw!r}")
    for semantic, path in raw.items():
        if not isinstance(semantic, str) or not semantic:
            raise ValueError(
                "external_asset_mapping keys must be non-empty "
                f"semantic names, got {semantic!r}")
        if not isinstance(path, str):
            raise ValueError(
                f"external_asset_mapping[{semantic!r}] must be "
                f"a UE asset path string, got {path!r}")
    return dict(raw)


def _session_id(body: dict) -> str:
    # Increment 244: absent session_id means the default session;
    # present-null/empty is not omission -- it used to merge the
    # caller silently into the default (or an unnamed empty-id)
    # session, sharing locks/snapshots with whoever else landed
    # there.
    if "session_id" not in body:
        return "default"
    sid = _str_field(body["session_id"], "session_id")
    if not sid:
        raise ValueError(
            "session_id must be a non-empty string when present; "
            "omit the field for the default session")
    return sid


def _aliased_preference(body: dict, primary: str, alias: str):
    """One preference stated under either of two field names
    (increment 244).

    ``style_id``/``preferred_style`` and ``typology``/
    ``preferred_typology`` are the same declaration; the old
    ``body.get(primary) or body.get(alias)`` silently dropped a
    conflicting alias, read present-null/falsy as unstated, and
    passed non-strings through to be named only as an unknown
    preference downstream. Present fields must be non-empty
    strings (omit the field to state no preference); both
    present must agree.
    """
    stated = {}
    for name in (primary, alias):
        if name in body:
            value = _str_field(body[name], name)
            if not value:
                raise ValueError(
                    f"{name} must be a non-empty string when "
                    "present; omit the field to state no "
                    "preference")
            stated[name] = value
    if len(set(stated.values())) > 1:
        raise ValueError(
            f"conflicting {primary}/{alias}: {stated}; state "
            "the preference once")
    return next(iter(stated.values()), None)


def _design_brief_from_request(body: dict, **overrides) -> DesignBrief:
    """Shared /v1/design + /v1/design/candidates brief parsing
    (increment 244).

    Present fields keep their stated type or are named and
    rejected: prompt null/false/0 used to read as an empty
    prompt, ``is_masterplan: "false"`` (truthy string) planned a
    masterplan, and non-string preferences/layout passed
    through unchecked. Absent prompt still means empty and
    absent is_masterplan still means infer from the prompt.
    Numeric fields are validated by _validate_explicit_brief in
    the planner (the shared backstop).
    """
    if "prompt" in body:
        prompt = _str_field(body["prompt"], "prompt")
    else:
        prompt = ""
    is_masterplan = body.get("is_masterplan")
    if is_masterplan is not None and not isinstance(
            is_masterplan, bool):
        raise ValueError(
            "is_masterplan must be a boolean when present, got "
            f"{is_masterplan!r}; omit the field to infer it "
            "from the prompt")
    masterplan_layout = None
    if "masterplan_layout" in body:
        masterplan_layout = _str_field(
            body["masterplan_layout"], "masterplan_layout")
        if not masterplan_layout:
            raise ValueError(
                "masterplan_layout must be a non-empty string "
                "when present; omit the field to state no "
                "preference")
    return DesignBrief(
        prompt=prompt,
        site_width_m=body.get("site_width_m"),
        site_depth_m=body.get("site_depth_m"),
        max_floors=body.get("max_floors"),
        preferred_style=_aliased_preference(
            body, "style_id", "preferred_style"),
        preferred_typology=_aliased_preference(
            body, "typology", "preferred_typology"),
        is_masterplan=is_masterplan,
        masterplan_layout=masterplan_layout,
        seed=_seed(body),
        external_asset_mapping=_external_asset_mapping(body),
        **_site_strategy_kwargs(body),
        **overrides,
    )


def _required(body: dict, name: str, route: str) -> Any:
    if name not in body:
        raise ValueError(f"{route}: missing required field {name!r}")
    return body[name]


def _plot_polygon_from_request(raw: dict, *,
                               label: str = "") -> PlotPolygon:
    """Shared plot-polygon parsing (increment 246).

    ``/v1/site/polygon`` and the masterplan subdivision
    ``plot_polygon`` object parsed the same fields two ways,
    and both read present-null as omission: street edges
    null became the default edge 0, setbacks null became no
    setbacks, and the nested copy crashed with TypeError on
    null (a 500, not a named rejection) and silently ignored
    a third vertex coordinate. Present fields now keep their
    stated type or are named and rejected at either entry;
    absent street_edge_indices still means edge 0 and absent
    setbacks_m still means none. An explicit empty street
    list is rejected by name -- it used to be documented as
    "no street edge" while the solver oriented on edge 0
    silently; the solver backstop enforces the same rule
    for direct PlotPolygon callers.
    """
    prefix = f"{label}." if label else ""
    raw_vertices = _required(raw, "vertices_m", label or "plot")
    if not isinstance(raw_vertices, list) or not all(
            isinstance(p, (list, tuple)) and len(p) == 2
            for p in raw_vertices):
        raise ValueError(
            f"{prefix}vertices_m must be a list of [x, y] "
            f"pairs, got {raw_vertices!r}")
    if "street_edge_indices" in raw:
        street = raw["street_edge_indices"]
        if not isinstance(street, list) or not street:
            raise ValueError(
                f"{prefix}street_edge_indices must be a "
                f"non-empty list of edge indices, got "
                f"{street!r}; omit the field for the default "
                "edge 0")
        street_indices = tuple(
            _int_field(i, f"{prefix}street_edge_indices entry")
            for i in street)
    else:
        street_indices = (0,)
    if "setbacks_m" in raw:
        setbacks = raw["setbacks_m"]
        if not isinstance(setbacks, list):
            raise ValueError(
                f"{prefix}setbacks_m must be a list, got "
                f"{setbacks!r}; omit the field for no "
                "setbacks")
        setback_values = tuple(
            _num_field(v, f"{prefix}setbacks_m entry")
            for v in setbacks)
    else:
        setback_values = ()
    return PlotPolygon(
        vertices_m=tuple(
            (_num_field(p[0], f"{prefix}vertices_m x"),
             _num_field(p[1], f"{prefix}vertices_m y"))
            for p in raw_vertices),
        street_edge_indices=street_indices,
        setbacks_m=setback_values,
        north_offset_deg=_num_field(
            raw.get("north_offset_deg", 0.0),
            f"{prefix}north_offset_deg"),
    )


def _program_from_request(body: dict) -> Program:
    name = _str_field(body.get("example", "house"), "example")
    if name not in _EXAMPLES:
        raise ValueError(f"unknown example {name!r}; choose from {sorted(_EXAMPLES)}")
    prog = _EXAMPLES[name]()
    # Optional site overrides from UE viewport
    w = body.get("site_width_m")
    d = body.get("site_depth_m")
    floors = body.get("max_floors")
    fh = body.get("floor_height_m")
    if floors is not None:
        floors = _int_field(floors, "max_floors")
        if floors < 1:
            raise ValueError(f"max_floors must be >= 1, got {floors}")
    if any(v is not None for v in (w, d, floors, fh)):
        new_site = Site(
            width_m=_num_field(w, "site_width_m", positive=True)
            if w is not None else prog.site.width_m,
            depth_m=_num_field(d, "site_depth_m", positive=True)
            if d is not None else prog.site.depth_m,
            entrance_edge=prog.site.entrance_edge,
            max_floors=floors if floors is not None else prog.site.max_floors,
            floor_height_m=_num_field(fh, "floor_height_m", positive=True)
            if fh is not None else prog.site.floor_height_m,
        )
        prog = Program(
            building_type=prog.building_type,
            rooms=list(prog.rooms),
            site=new_site,
            corridor_width_m=prog.corridor_width_m,
            stair_core=prog.stair_core,
        )
    return prog


def handle_compile_request(body: dict) -> dict:
    """Pure function backing POST /v1/compile (easy to unit-test)."""
    _reject_unknown_for(body, "/v1/compile")
    prog = _program_from_request(body)
    typology = _str_field(body.get("typology", "l_wing"), "typology")
    style_id = _str_field(body.get("style_id", "neo_chinese"), "style_id")
    seed = _seed(body)
    if style_id not in PRESETS:
        raise ValueError(f"unknown style_id {style_id!r}; choose from {sorted(PRESETS)}")
    tp = solve_typology(prog, typology=typology, seed=seed)
    scene = compile_typology_hybrid(
        tp, dna=PRESETS[style_id],
        external_asset_mapping=_external_asset_mapping(body),
        scene_name=_str_field(
            body.get("scene_name", f"{prog.building_type}_{typology}_{style_id}"),
            "scene_name"),
    )
    scene_dict = scene.to_dict()
    return {
        "status": "ok",
        "typology_metrics": asdict(tp.metrics),
        # Degradations also at top level (same list as
        # scene.degradations) so a client that only reads the
        # envelope cannot miss them inside the scene payload.
        "degradation_count": len(scene_dict["degradations"]),
        "degradations": scene_dict["degradations"],
        "scene": scene_dict,
    }


def handle_candidates_request(body: dict) -> dict:
    """Pure function backing POST /v1/candidates."""
    _reject_unknown_for(body, "/v1/candidates")
    prog = _program_from_request(body)
    raw_typs = body.get("typologies")
    if raw_typs is None:
        typs = ("bar", "l_wing", "u_courtyard")
    elif (not isinstance(raw_typs, (list, tuple)) or not raw_typs
          or not all(isinstance(t, str) for t in raw_typs)):
        raise ValueError(
            f"typologies must be a non-empty list of typology names, "
            f"got {raw_typs!r} (omit the field for the default three)")
    else:
        typs = tuple(raw_typs)
    seed = _seed(body)
    cands = typology_candidates(prog, typologies=typs, seed=seed)
    return {
        "status": "ok",
        "candidates": [
            {
                "typology": c.typology,
                "metrics": asdict(c.metrics),
                "courtyard_count": len(c.courtyards),
                "degradation_count": len(c.degradations),
                "degradations": [asdict(d) for d in c.degradations],
            }
            for c in cands
        ],
    }


def _neighbors_from_request(body: dict):
    """Parse the WP-3 neighbours list. Absent field = not scanned
    (None); explicit [] = scanned, none found. Never conflated."""
    if "neighbors" not in body:
        return None
    raw_neighbors = body["neighbors"]
    if not isinstance(raw_neighbors, list):
        raise ValueError(
            f"neighbors must be a list, got {raw_neighbors!r}")
    parsed = []
    for i, entry in enumerate(raw_neighbors):
        if not isinstance(entry, dict):
            raise ValueError(
                f"neighbors[{i}] must be an object, got {entry!r}")
        _reject_unknown_nested(entry, "neighbors[]",
                               f"neighbors[{i}]")
        parsed.append(NeighborBuilding(
            name=_str_field(_required(entry, "name",
                                      f"neighbors[{i}]"),
                            f"neighbors[{i}].name"),
            min_x_m=_num_field(_required(entry, "min_x_m",
                                         f"neighbors[{i}]"),
                               f"neighbors[{i}].min_x_m"),
            min_y_m=_num_field(_required(entry, "min_y_m",
                                         f"neighbors[{i}]"),
                               f"neighbors[{i}].min_y_m"),
            max_x_m=_num_field(_required(entry, "max_x_m",
                                         f"neighbors[{i}]"),
                               f"neighbors[{i}].max_x_m"),
            max_y_m=_num_field(_required(entry, "max_y_m",
                                         f"neighbors[{i}]"),
                               f"neighbors[{i}].max_y_m"),
            height_m=_num_field(_required(entry, "height_m",
                                          f"neighbors[{i}]"),
                                f"neighbors[{i}].height_m",
                                positive=True),
            base_z_m=_num_field(entry.get("base_z_m", 0.0),
                                f"neighbors[{i}].base_z_m"),
        ))
    return parsed


def _site_context_from_request(raw: Any) -> SiteContext:
    """Strict SiteContext parsing (increment 86): unknown fields
    rejected, no silent coercion, optional facts stay absent."""
    if not isinstance(raw, dict):
        raise ValueError(f"site_context must be an object, "
                         f"got {raw!r}")
    _reject_unknown_nested(raw, "site_context",
                           "site_context")
    setbacks = Setbacks()
    raw_sb = raw.get("setbacks")
    if raw_sb is not None:
        if not isinstance(raw_sb, dict):
            raise ValueError(f"site_context.setbacks must be an "
                             f"object, got {raw_sb!r}")
        _reject_unknown_nested(raw_sb, "site_context.setbacks",
                               "site_context.setbacks")
        setbacks = Setbacks(**{
            edge: _num_field(raw_sb.get(edge, 0.0),
                             f"site_context.setbacks.{edge}")
            for edge in ("south", "north", "east", "west")})
    street = raw.get("street_edges", ["south"])
    if (not isinstance(street, list) or not street
            or not all(isinstance(e, str) for e in street)):
        raise ValueError(f"site_context.street_edges must be a "
                         f"non-empty list of edge names, "
                         f"got {street!r}")
    preferred = raw.get("preferred_main_orientation")
    if preferred is not None:
        _str_field(preferred,
                   "site_context.preferred_main_orientation")
    coverage = raw.get("max_coverage")
    return SiteContext(
        plot_width_m=_num_field(
            _required(raw, "plot_width_m", "site_context"),
            "site_context.plot_width_m", positive=True),
        plot_depth_m=_num_field(
            _required(raw, "plot_depth_m", "site_context"),
            "site_context.plot_depth_m", positive=True),
        setbacks=setbacks,
        street_edges=tuple(street),
        north_offset_deg=_num_field(
            raw.get("north_offset_deg", 0.0),
            "site_context.north_offset_deg"),
        preferred_main_orientation=preferred,
        max_coverage=None if coverage is None else _num_field(
            coverage, "site_context.max_coverage", positive=True),
    )


def _site_strategy_kwargs(body: dict) -> dict:
    """Site-fact fields shared by /v1/design, /v1/design/candidates
    and /v1/site/strategy, as DesignBrief/derive kwargs."""
    def opt_str(name):
        value = body.get(name)
        return None if value is None else _str_field(value, name)
    terrain_drop = body.get("terrain_drop_m")
    return {
        "site_context": (_site_context_from_request(
            body["site_context"])
            if body.get("site_context") is not None else None),
        "site_neighbors": _neighbors_from_request(body),
        "entrance_edge": opt_str("entrance_edge"),
        "view_compass": opt_str("view_compass"),
        "terrain_drop_m": (None if terrain_drop is None
                           else _num_field(terrain_drop,
                                           "terrain_drop_m")),
        "terrain_high_edge": opt_str("terrain_high_edge"),
    }


def handle_site_strategy_request(body: dict) -> dict:
    """Pure function backing POST /v1/site/strategy (increment
    86): stated site receipts -> strategy entries with basis."""
    route = "/v1/site/strategy"
    _reject_unknown_for(body, "/v1/site/strategy")
    if body.get("site_context") is None:
        raise ValueError(f"{route}: missing required field "
                         "'site_context' (strategies argue from "
                         "stated plot/street/north facts; none "
                         "are defaulted here)")
    kwargs = _site_strategy_kwargs(body)
    if kwargs["site_neighbors"] is None and any(
            k in body for k in ("neighbor_radius_m",
                                "neighbor_min_gap_m")):
        raise ValueError(
            "neighbor_radius_m/neighbor_min_gap_m require a "
            "neighbors list (omit all three when the "
            "surroundings were not scanned)")
    min_gap = body.get("neighbor_min_gap_m")
    result = derive_site_strategies(
        kwargs.pop("site_context"),
        neighbors=kwargs.pop("site_neighbors"),
        neighbor_radius_m=_num_field(
            body.get("neighbor_radius_m", 30.0),
            "neighbor_radius_m", positive=True),
        neighbor_min_gap_m=None if min_gap is None else _num_field(
            min_gap, "neighbor_min_gap_m"),
        **kwargs)
    return {"status": "ok", "site_strategies": result.to_dict()}


def handle_eval_request(body: dict) -> dict:
    """Pure function backing POST /v1/eval/run (increment 88):
    fixed intent set -> per-dimension deterministic scores, never
    merged. mode='llm' without a BYOK key returns blocked, it does
    not score the rule planner under an LLM label."""
    route = "/v1/eval/run"
    _reject_unknown_for(body, "/v1/eval/run")
    mode = _str_field(body.get("mode", "rule"), "mode")
    case_ids = body.get("case_ids")
    cases = None
    if case_ids is not None:
        if (not isinstance(case_ids, list) or not case_ids
                or not all(isinstance(c, str) for c in case_ids)):
            raise ValueError("case_ids must be a non-empty list of "
                             "fixed intent-set case ids")
        by_id = {c.case_id: c for c in FIXED_INTENT_SET}
        unknown = [c for c in case_ids if c not in by_id]
        if unknown:
            raise ValueError(f"unknown eval case_ids {unknown}; "
                             f"known: {sorted(by_id)}")
        cases = [by_id[c] for c in case_ids]
    return run_eval(mode=mode, cases=cases,
                    set_version=EVAL_SET_VERSION)


def handle_gene_select_request(body: dict) -> dict:
    """Pure function backing POST /v1/genes/select (increment 89):
    style + intent -> intent-retrieved gene subset with matched
    terms, withheld genes named, and conflict proposals left
    unresolved. A style with no gene set returns selected=null
    with the reason named, never another style's genes."""
    route = "/v1/genes/select"
    _reject_unknown_for(body, "/v1/genes/select")
    if body.get("style_id") is None:
        raise ValueError(f"{route}: missing required field "
                         f"'style_id'")
    style_id = _str_field(body["style_id"], "style_id")
    if style_id not in PRESETS:
        raise ValueError(f"unknown style_id {style_id!r}; "
                         f"known: {sorted(PRESETS)}")
    intent = _str_field(body.get("intent", ""), "intent")
    max_genes = body.get("max_genes", 6)
    if not isinstance(max_genes, int) or isinstance(max_genes, bool):
        raise ValueError("max_genes must be an integer")
    max_chars = body.get("max_chars", 4000)
    if not isinstance(max_chars, int) or isinstance(max_chars, bool):
        raise ValueError("max_chars must be an integer")
    declared = body.get("declared_conflicts", [])
    if not isinstance(declared, list) or not all(
            isinstance(d, dict) for d in declared):
        raise ValueError(
            "declared_conflicts must be a list of "
            "{gene_a, gene_b, detail} objects")
    triples = []
    for d in declared:
        _reject_unknown_nested(d, "declared_conflicts[]",
                               route + " declared_conflicts[]")
        triples.append((_str_field(d.get("gene_a"), "gene_a"),
                        _str_field(d.get("gene_b"), "gene_b"),
                        _str_field(d.get("detail", ""), "detail")))
    selection = select_genes_for_intent(
        style_id, intent, max_genes=max_genes,
        max_chars=max_chars, declared_conflicts=triples)
    if selection is None:
        return {"status": "ok", "selection": None,
                "reason": f"style {style_id!r} has no gene set "
                          f"yet; no other style's genes borrowed"}
    return {"status": "ok", "selection": selection.to_dict()}


def _solve_masterplan_request(body: dict):
    """Shared masterplan solve+compile for /v1/masterplan and
    the drawing pack; returns (mp, scene_dict, degradations,
    neighbor_context) so callers that need the MasterplanResult
    itself (site-plan sheet) do not re-solve a second copy."""
    _reject_unknown_for(body, "/v1/masterplan")
    layout = _str_field(body.get("layout", "courtyard_complex"), "layout")
    style_family = _str_field(body.get("style_family", "neo_chinese"),
                              "style_family")
    if style_family not in PRESETS:
        raise ValueError(f"unknown style_family {style_family!r}")
    default_w = 110.0 if layout == "subdivision" else 48.0
    default_d = 76.0 if layout == "subdivision" else 42.0
    site_w = _num_field(body.get("site_width_m", default_w), "site_width_m",
                        positive=True)
    site_d = _num_field(body.get("site_depth_m", default_d), "site_depth_m",
                        positive=True)
    skyline_gradient = body.get("skyline_gradient", False)
    if not isinstance(skyline_gradient, bool):
        raise ValueError(
            f"skyline_gradient must be a boolean, got {skyline_gradient!r}")
    interior_fitout = body.get("interior_fitout", False)
    if not isinstance(interior_fitout, bool):
        raise ValueError(
            f"interior_fitout must be a boolean, got {interior_fitout!r}")
    seed = _seed(body)

    raw_bldgs = body.get("buildings")
    if raw_bldgs is not None and (not isinstance(raw_bldgs, list)
                                  or not raw_bldgs):
        raise ValueError(
            f"buildings must be a non-empty list, got {raw_bldgs!r} "
            f"(omit the field for the default building complex)")
    if raw_bldgs is None:
        if layout == "subdivision":
            raw_bldgs = [
                {"name": "NW Street Wing", "example": "house", "typology": "l_wing", "style_id": style_family},
                {"name": "North Plaza Hall", "example": "office2", "typology": "u_courtyard", "style_id": style_family},
                {"name": "NE Street Pavilion", "example": "cafe", "typology": "bar", "style_id": style_family},
                {"name": "SE Street Studio", "example": "office", "typology": "bar", "style_id": style_family},
                {"name": "South Plaza Hall", "example": "office2", "typology": "o_courtyard", "style_id": style_family},
                {"name": "SW Street Villa", "example": "house", "typology": "l_wing", "style_id": style_family},
            ]
        else:
            # Sensible 4-building default architectural complex
            raw_bldgs = [
                {"name": "Main Hall", "example": "office2", "typology": "u_courtyard", "style_id": style_family},
                {"name": "West Pavilion", "example": "house", "typology": "l_wing", "style_id": style_family},
                {"name": "East Tea House", "example": "cafe", "typology": "bar", "style_id": style_family},
                {"name": "South Gatehouse", "example": "office", "typology": "bar", "style_id": style_family},
            ]

    bldg_programs = []
    for i, entry in enumerate(raw_bldgs):
        if not isinstance(entry, dict):
            raise ValueError(f"buildings[{i}] must be an object, got {entry!r}")
        _reject_unknown_nested(entry, "buildings[]",
                               f"buildings[{i}]")
        ex_name = _str_field(entry.get("example", "house"),
                             f"buildings[{i}].example")
        if ex_name not in _EXAMPLES:
            raise ValueError(f"unknown example {ex_name!r}")
        bldg_programs.append((
            _str_field(entry.get("name", ex_name), f"buildings[{i}].name"),
            _EXAMPLES[ex_name](),
            _str_field(entry.get("typology", "bar"), f"buildings[{i}].typology"),
            _str_field(entry.get("style_id", style_family),
                       f"buildings[{i}].style_id"),
        ))

    terrain_data = body.get("terrain")
    terrain = TerrainGrid()
    if terrain_data is not None:
        if not isinstance(terrain_data, dict):
            raise ValueError(f"terrain must be an object, got {terrain_data!r}")
        _reject_unknown_nested(terrain_data, "terrain",
                               "terrain")
        heights = terrain_data.get("heights_m")
        if not heights:
            raise ValueError(
                "terrain.heights_m must be a non-empty grid when terrain "
                "is given (omit terrain entirely for flat ground)")
        try:
            height_rows = tuple(
                tuple(_num_field(z, "terrain.heights_m value") for z in row)
                for row in heights)
        except TypeError:
            raise ValueError(
                f"terrain.heights_m must be a list of rows of numbers, "
                f"got {heights!r}") from None
        terrain = TerrainGrid(
            origin_x_m=_num_field(terrain_data.get("origin_x_m", 0.0),
                                  "terrain.origin_x_m"),
            origin_y_m=_num_field(terrain_data.get("origin_y_m", 0.0),
                                  "terrain.origin_y_m"),
            cell_size_m=_num_field(terrain_data.get("cell_size_m", 10.0),
                                   "terrain.cell_size_m", positive=True),
            heights_m=height_rows,
        )

    # WP-3 neighbour context: absent field = not scanned (no claim);
    # explicit [] = scanned, none found. Never conflated.
    neighbor_context = None
    parsed_neighbors = _neighbors_from_request(body)
    if parsed_neighbors is not None:
        min_gap = body.get("neighbor_min_gap_m")
        neighbor_context = assess_neighbor_context(
            site_w, site_d, parsed_neighbors,
            north_offset_deg=_num_field(
                body.get("north_offset_deg", 0.0), "north_offset_deg"),
            radius_m=_num_field(body.get("neighbor_radius_m", 30.0),
                                "neighbor_radius_m", positive=True),
            min_gap_m=None if min_gap is None else _num_field(
                min_gap, "neighbor_min_gap_m"))
    elif any(k in body for k in ("neighbor_radius_m",
                                 "neighbor_min_gap_m",
                                 "north_offset_deg")):
        raise ValueError(
            "neighbor_radius_m/neighbor_min_gap_m/north_offset_deg "
            "require a neighbors list (omit all four when the "
            "surroundings were not scanned)")

    mp_name = _str_field(body.get("name", f"masterplan_{layout}"), "name")
    if layout == "subdivision":
        # Increment 246: present-null plot_polygon used to
        # read as absent and silently substitute the default
        # rectangle; only omission may mean that.
        if "plot_polygon" in body:
            raw_poly = body["plot_polygon"]
            if not isinstance(raw_poly, dict):
                raise ValueError(
                    f"plot_polygon must be an object, got {raw_poly!r}")
            _reject_unknown_nested(raw_poly, "plot_polygon",
                                   "plot_polygon")
            plot = _plot_polygon_from_request(
                raw_poly, label="plot_polygon")
        else:
            plot = PlotPolygon(
                vertices_m=((0.0, 0.0), (site_w, 0.0), (site_w, site_d), (0.0, site_d)),
                street_edge_indices=(0,),
            )
        sub = solve_plot_subdivision(plot)
        mp = masterplan_from_subdivision(
            sub,
            bldg_programs,
            name=mp_name,
            terrain=terrain,
            style_family=style_family,
            skyline_gradient=skyline_gradient,
            interior_fitout=interior_fitout,
            seed=seed,
        )
    else:
        if "plot_polygon" in body:
            raise ValueError(
                "plot_polygon applies only to layout='subdivision'")
        spec = MasterplanSpec(
            name=mp_name,
            layout=layout,
            site_width_m=site_w,
            site_depth_m=site_d,
            style_family=style_family,
            terrain=terrain,
            skyline_gradient=skyline_gradient,
            interior_fitout=interior_fitout,
            building_programs=bldg_programs,
        )
        mp = solve_masterplan(spec, seed=seed)
    scene = compile_masterplan_hybrid(
        mp,
        external_asset_mapping=_external_asset_mapping(body))
    scene_dict = scene.to_dict()
    degradations = list(scene_dict["degradations"])
    if neighbor_context is not None:
        degradations += neighbor_context.to_dict()["degradations"]
    return mp, scene_dict, degradations, neighbor_context


def handle_masterplan_request(body: dict) -> dict:
    """Pure function backing POST /v1/masterplan."""
    mp, scene_dict, degradations, neighbor_context = \
        _solve_masterplan_request(body)
    return {
        "status": "ok",
        "masterplan_metrics": asdict(mp.metrics),
        "neighbor_context": (None if neighbor_context is None
                             else neighbor_context.to_dict()),
        "degradation_count": len(degradations),
        "degradations": degradations,
        "scene": scene_dict,
    }


_FORM_PRESETS = {
    "cantilever_view_villa": cantilever_view_villa_recipe,
    "twin_tower_skybridge": twin_tower_skybridge_recipe,
    "neo_chinese_courtyard_hall": neo_chinese_courtyard_hall_recipe,
}


def panel_options() -> dict:
    """Single source for the UE panel's dropdown options.

    Increment 183 (external review, adopted 2026-12-30): the
    panel used to hardcode these six lists in C++, a second
    copy that drifts from the backend registries it selects
    from. /health now serves them from the same registries
    the handlers validate against, and the panel keeps only
    named single-value offline defaults until a health check
    replaces them. "preset_default" is the panel sentinel
    for "no roof override" (the client omits roof_form);
    it is named here so the sentinel has one definition.
    """
    return {
        "programs": list(_EXAMPLES),
        "typologies": list(TYPOLOGIES),
        "styles": sorted(PRESETS),
        "layouts": list(MASTERPLAN_LAYOUTS),
        "form_presets": sorted(_FORM_PRESETS),
        "roof_forms": ["preset_default", *ROOF_FORMS],
    }

# Derived from the registry (increment 172); kept as a name
# for readers of the recipe parser.
_FORM_NODE_FIELDS = set(
    NESTED_FIELD_REGISTRY["recipe.nodes[]"]["fields"])


def _form_recipe_from_request(raw: Any) -> FormRecipe:
    if not isinstance(raw, dict):
        raise ValueError(f"recipe must be an object, got {raw!r}")
    _reject_unknown_nested(raw, "recipe", "recipe")
    raw_nodes = _required(raw, "nodes", "recipe")
    if not isinstance(raw_nodes, list) or not raw_nodes:
        raise ValueError(
            f"recipe.nodes must be a non-empty list, got {raw_nodes!r}")
    nodes = []
    for i, entry in enumerate(raw_nodes):
        where = f"recipe.nodes[{i}]"
        if not isinstance(entry, dict):
            raise ValueError(f"{where} must be an object, got {entry!r}")
        _reject_unknown_nested(entry, "recipe.nodes[]", where)
        is_void = entry.get("is_void", False)
        if not isinstance(is_void, bool):
            raise ValueError(
                f"{where}.is_void must be a boolean, got {is_void!r}")
        nodes.append(FormNode(
            id=_str_field(_required(entry, "id", where), f"{where}.id"),
            op=_str_field(_required(entry, "op", where), f"{where}.op"),
            role=_str_field(_required(entry, "role", where),
                            f"{where}.role"),
            x_m=_num_field(_required(entry, "x_m", where), f"{where}.x_m"),
            y_m=_num_field(_required(entry, "y_m", where), f"{where}.y_m"),
            z_m=_num_field(_required(entry, "z_m", where), f"{where}.z_m"),
            w_m=_num_field(_required(entry, "w_m", where), f"{where}.w_m",
                           positive=True),
            d_m=_num_field(_required(entry, "d_m", where), f"{where}.d_m",
                           positive=True),
            h_m=_num_field(_required(entry, "h_m", where), f"{where}.h_m",
                           positive=True),
            floors=_int_field(entry.get("floors", 1), f"{where}.floors"),
            rotation_deg=_num_field(entry.get("rotation_deg", 0.0),
                                    f"{where}.rotation_deg"),
            roof_form=_str_field(entry.get("roof_form", "flat"),
                                 f"{where}.roof_form"),
            is_void=is_void,
            parent_id=_str_field(entry.get("parent_id", ""),
                                 f"{where}.parent_id"),
            note=_str_field(entry.get("note", ""), f"{where}.note"),
        ))
    recipe = FormRecipe(
        name=_str_field(_required(raw, "name", "recipe"), "recipe.name"),
        style_id=_str_field(_required(raw, "style_id", "recipe"),
                            "recipe.style_id"),
        nodes=nodes,
        max_height_limit_m=_num_field(
            raw.get("max_height_limit_m", 0.0),
            "recipe.max_height_limit_m"),
        max_cantilever_ratio=_num_field(
            raw.get("max_cantilever_ratio", 0.45),
            "recipe.max_cantilever_ratio"),
    )
    if "schema_version" in raw:
        given = _str_field(raw["schema_version"], "recipe.schema_version")
        if given != recipe.schema_version:
            raise ValueError(
                f"recipe.schema_version {given!r} is not supported "
                f"(this server speaks {recipe.schema_version!r})")
    return recipe


def handle_form_compile_request(body: dict) -> dict:
    """Pure function backing POST /v1/form/compile (WP-4).

    Exactly one of ``preset`` (a canonical benchmark recipe) or
    ``recipe`` (a full FormRecipe object) must be given; neither
    silently defaults to the other.
    """
    _reject_unknown_for(body, "/v1/form/compile")
    has_preset = "preset" in body
    has_recipe = "recipe" in body
    if has_preset == has_recipe:
        raise ValueError(
            "/v1/form/compile: give exactly one of 'preset' or "
            f"'recipe' (presets: {sorted(_FORM_PRESETS)})")
    if has_preset:
        preset = _str_field(body["preset"], "preset")
        if preset not in _FORM_PRESETS:
            raise ValueError(
                f"unknown preset {preset!r}; "
                f"choose from {sorted(_FORM_PRESETS)}")
        recipe = _FORM_PRESETS[preset]()
    else:
        recipe = _form_recipe_from_request(body["recipe"])
    dna = None
    if "style_id" in body:
        style_id = _str_field(body["style_id"], "style_id")
        if style_id not in PRESETS:
            raise ValueError(
                f"unknown style_id {style_id!r}; "
                f"choose from {sorted(PRESETS)}")
        dna = PRESETS[style_id]
    if "roof_form" in body and body["roof_form"] is not None:
        rf = _str_field(body["roof_form"], "roof_form")
        if rf not in ROOF_FORMS:
            raise ValueError(
                f"unknown roof_form {rf!r}; choose from {list(ROOF_FORMS)}")
        from dataclasses import replace as _dc_replace
        parents_with_upper = {
            n.parent_id
            for n in recipe.nodes
            if not n.is_void and n.op in ("setback", "cantilever") and n.parent_id
        }
        updated_nodes = [
            _dc_replace(n, roof_form=rf)
            if (not n.is_void
                and n.role not in ("plinth", "bridge")
                and n.id not in parents_with_upper)
            else n
            for n in recipe.nodes
        ]
        recipe = _dc_replace(recipe, nodes=updated_nodes)
    scene = compile_form_recipe_hybrid(
        recipe, dna=dna,
        external_asset_mapping=_external_asset_mapping(body))
    scene_dict = scene.to_dict()
    return {
        "status": "ok",
        "form_evaluation": evaluate_form_recipe(recipe).to_dict(),
        "degradation_count": len(scene_dict["degradations"]),
        "degradations": scene_dict["degradations"],
        "scene": scene_dict,
        # WP-6 (increment 121): return the exact recipe that was
        # compiled (preset resolved, roof override applied) plus its
        # sculpt handle manifest, so the UE viewport can drag the
        # mass it is looking at via POST /v1/form/sculpt instead of
        # re-deriving node ids. Older clients ignore both fields.
        "recipe": recipe.to_dict(),
        "sculpt_handles": sculpt_handle_manifest(recipe),
    }


def handle_interior_fitout_request(body: dict) -> dict:
    """Pure function backing POST /v1/form/interior-fitout (WP-11).

    Opt-in: ``enabled`` defaults to False and the receipt then
    contains no interior at all. Enabled requires ``programs``
    mapping node id -> {"example": name}; no program is invented.
    """
    route = "/v1/form/interior-fitout"
    _reject_unknown_for(body, "/v1/form/interior-fitout")
    has_preset = "preset" in body
    has_recipe = "recipe" in body
    if has_preset == has_recipe:
        raise ValueError(
            f"{route}: give exactly one of 'preset' or 'recipe' "
            f"(presets: {sorted(_FORM_PRESETS)})")
    if has_preset:
        preset = _str_field(body["preset"], "preset")
        if preset not in _FORM_PRESETS:
            raise ValueError(
                f"unknown preset {preset!r}; "
                f"choose from {sorted(_FORM_PRESETS)}")
        recipe = _FORM_PRESETS[preset]()
    else:
        recipe = _form_recipe_from_request(body["recipe"])
    enabled = body.get("enabled", False)
    if not isinstance(enabled, bool):
        raise ValueError(f"enabled must be a boolean, got {enabled!r}")
    programs = None
    if "programs" in body:
        raw = body["programs"]
        if not isinstance(raw, dict):
            raise ValueError(
                f"programs must be an object mapping node id to "
                f"{{'example': name}}, got {raw!r}")
        programs = {}
        for node_id, spec in raw.items():
            if not isinstance(spec, dict):
                raise ValueError(
                    f"programs[{node_id!r}] must be an object, "
                    f"got {spec!r}")
            _reject_unknown_nested(
                spec, "programs[*]",
                f"programs[{node_id!r}]")
            programs[node_id] = _program_from_request(spec)
    receipt = fit_out_form_recipe(recipe, programs=programs,
                                  enabled=enabled)
    return {"status": "ok", "interior_fitout": receipt.to_dict()}


def handle_form_sculpt_request(body: dict) -> dict:
    """Pure function backing POST /v1/form/sculpt (WP-6 v0).

    Stateless viewport round trip: recipe + drag ops + locked node ids
    in, new recipe + inverse ops (Ctrl+Z) + recompiled scene out.
    Locked/collapsing drags come back as a named rejected receipt with
    the recipe untouched, not an HTTP error and not a silent clamp.
    """
    _reject_unknown_for(body, "/v1/form/sculpt")
    recipe = _form_recipe_from_request(_required(body, "recipe",
                                                 "/v1/form/sculpt"))
    raw_ops = _required(body, "ops", "/v1/form/sculpt")
    if not isinstance(raw_ops, list):
        raise ValueError(f"ops must be a list, got {raw_ops!r}")
    ops = []
    for i, entry in enumerate(raw_ops):
        where = f"ops[{i}]"
        if not isinstance(entry, dict):
            raise ValueError(f"{where} must be an object, got {entry!r}")
        _reject_unknown_nested(entry, "ops[]", where)
        ops.append(SculptOp(
            node_id=_str_field(_required(entry, "node_id", where),
                               f"{where}.node_id"),
            handle=_str_field(_required(entry, "handle", where),
                              f"{where}.handle"),
            delta=_num_field(_required(entry, "delta", where),
                             f"{where}.delta"),
        ))
    locked_raw = body.get("locked_node_ids", [])
    if not isinstance(locked_raw, list) or not all(
            isinstance(x, str) for x in locked_raw):
        raise ValueError("locked_node_ids must be a list of strings, "
                         f"got {locked_raw!r}")
    snap_m = _num_field(body.get("snap_m", 0.0), "snap_m")
    # Receipt status (applied/rejected/noop) is the status; an outer
    # "ok" would dress a refused drag up as success.
    # Increment 161: the recompile must carry the declared WP-9
    # mapping, or the first drag silently reverts external
    # materials to kit starting parameters. Malformed mappings
    # are named at this boundary even for a rejected batch.
    return sculpt_and_compile(
        recipe, ops, locked_raw, snap_m,
        external_asset_mapping=_external_asset_mapping(body))


def handle_camera_plan_request(body: dict) -> dict:
    """Pure function backing POST /v1/cameras/plan (WP-10 v0).

    Volumes (+ optional WP-3 neighbour boxes, courtyard, street edge)
    in, the four named viewpoints out with occlusion adjustments and
    degradations named. Absent ``neighbors`` means not scanned: the
    plan then claims no occlusion clearance against neighbours and
    says so, distinct from an explicit empty scan.
    """
    route = "/v1/cameras/plan"
    _reject_unknown_for(body, "/v1/cameras/plan")
    raw_volumes = _required(body, "volumes", route)
    if not isinstance(raw_volumes, list) or not raw_volumes:
        raise ValueError(f"volumes must be a non-empty list, "
                         f"got {raw_volumes!r}")
    volumes = []
    for i, entry in enumerate(raw_volumes):
        where = f"volumes[{i}]"
        if not isinstance(entry, dict):
            raise ValueError(f"{where} must be an object, "
                             f"got {entry!r}")
        _reject_unknown_nested(entry, "volumes[]", where)
        volumes.append(MassingVolume(
            id=_str_field(entry.get("id", f"volume_{i}"),
                          f"{where}.id"),
            role=_str_field(entry.get("role", "main"), f"{where}.role"),
            x_m=_num_field(_required(entry, "x_m", where),
                           f"{where}.x_m"),
            y_m=_num_field(_required(entry, "y_m", where),
                           f"{where}.y_m"),
            w_m=_num_field(_required(entry, "w_m", where),
                           f"{where}.w_m", positive=True),
            d_m=_num_field(_required(entry, "d_m", where),
                           f"{where}.d_m", positive=True),
            base_floor=_int_field(entry.get("base_floor", 0),
                                  f"{where}.base_floor"),
            floors=_int_field(entry.get("floors", 1),
                              f"{where}.floors"),
            floor_height_m=_num_field(
                entry.get("floor_height_m", 3.0),
                f"{where}.floor_height_m", positive=True),
        ))
    neighbors = []
    scanned = "neighbors" in body
    if scanned:
        raw_neighbors = body["neighbors"]
        if not isinstance(raw_neighbors, list):
            raise ValueError(f"neighbors must be a list, "
                             f"got {raw_neighbors!r}")
        for i, entry in enumerate(raw_neighbors):
            where = f"neighbors[{i}]"
            if not isinstance(entry, dict):
                raise ValueError(f"{where} must be an object, "
                                 f"got {entry!r}")
            _reject_unknown_nested(entry, "neighbors[]",
                                   where)
            neighbors.append(NeighborBuilding(
                name=_str_field(_required(entry, "name", where),
                                f"{where}.name"),
                min_x_m=_num_field(_required(entry, "min_x_m", where),
                                   f"{where}.min_x_m"),
                min_y_m=_num_field(_required(entry, "min_y_m", where),
                                   f"{where}.min_y_m"),
                max_x_m=_num_field(_required(entry, "max_x_m", where),
                                   f"{where}.max_x_m"),
                max_y_m=_num_field(_required(entry, "max_y_m", where),
                                   f"{where}.max_y_m"),
                height_m=_num_field(_required(entry, "height_m", where),
                                    f"{where}.height_m", positive=True),
                base_z_m=_num_field(entry.get("base_z_m", 0.0),
                                    f"{where}.base_z_m"),
            ))
    courtyard = None
    if body.get("courtyard") is not None:
        entry = body["courtyard"]
        if not isinstance(entry, dict):
            raise ValueError(f"courtyard must be an object, "
                             f"got {entry!r}")
        _reject_unknown_nested(entry, "courtyard",
                               "courtyard")
        courtyard = CourtyardVoid(
            id=_str_field(entry.get("id", "courtyard"), "courtyard.id"),
            kind=_str_field(entry.get("kind", "interior_courtyard"),
                            "courtyard.kind"),
            x_m=_num_field(_required(entry, "x_m", "courtyard"),
                           "courtyard.x_m"),
            y_m=_num_field(_required(entry, "y_m", "courtyard"),
                           "courtyard.y_m"),
            w_m=_num_field(_required(entry, "w_m", "courtyard"),
                           "courtyard.w_m", positive=True),
            d_m=_num_field(_required(entry, "d_m", "courtyard"),
                           "courtyard.d_m", positive=True),
            elevation_m=_num_field(entry.get("elevation_m", 0.0),
                                   "courtyard.elevation_m"),
        )
    entrance_xy = None
    if body.get("entrance_xy") is not None:
        raw = body["entrance_xy"]
        if not isinstance(raw, list) or len(raw) != 2:
            raise ValueError(f"entrance_xy must be [x, y], got {raw!r}")
        entrance_xy = (_num_field(raw[0], "entrance_xy[0]"),
                       _num_field(raw[1], "entrance_xy[1]"))
    plan = plan_form_cameras(
        volumes, neighbors,
        street_edge=_str_field(body.get("street_edge", "south"),
                               "street_edge"),
        courtyard=courtyard, entrance_xy=entrance_xy)
    result = plan.to_dict()
    if not scanned:
        result["degradations"].append({
            "kind": "capability_gap", "element_id": "camera_neighbors",
            "detail": "neighbors not supplied (not scanned); "
                      "occlusion was checked only against own "
                      "volumes, no neighbour clearance is claimed"})
    result["neighbors_scanned"] = scanned
    return result


def handle_external_import_request(body: dict) -> dict:
    """Pure function backing POST /v1/import/external (WP-12 v0).

    GeoJSON red line + neighbour footprints (explicit projection
    origin required) or OBJ context massing (explicit unit + axis
    frame required). Declarations are never guessed; glTF/IFC are
    named unsupported by the importer.
    """
    route = "/v1/import/external"
    _reject_unknown_for(body, "/v1/import/external")
    fmt = _str_field(_required(body, "format", route), "format")
    if fmt == "geojson":
        if "obj_text" in body or "unit" in body \
                or "source_frame" in body:
            raise ValueError(
                f"{route}: obj_text/unit/source_frame do not apply "
                "to geojson; remove them rather than have them "
                "silently ignored")
        doc = _required(body, "geojson", route)
        if not isinstance(doc, dict):
            raise ValueError(f"geojson must be an object, "
                             f"got {doc!r}")
        receipt = import_geojson(
            doc,
            origin_lon_lat=body.get("origin_lon_lat"),
            floor_height_m=(_num_field(body["floor_height_m"],
                                       "floor_height_m",
                                       positive=True)
                            if "floor_height_m" in body else None))
    elif fmt == "obj":
        if "geojson" in body or "origin_lon_lat" in body \
                or "floor_height_m" in body:
            raise ValueError(
                f"{route}: geojson/origin_lon_lat/floor_height_m "
                "do not apply to obj; remove them rather than have "
                "them silently ignored")
        receipt = import_obj(
            _str_field(_required(body, "obj_text", route),
                       "obj_text"),
            unit=body.get("unit"),
            source_frame=body.get("source_frame"))
    else:
        raise ValueError(
            f"format {fmt!r} not supported in WP-12 v0 "
            "(supported: 'geojson', 'obj'); glTF/IFC import is a "
            "named capability gap -- export OBJ from SketchUp/"
            "Rhino or GeoJSON from GIS in the meantime")
    return {"status": "ok", "import": receipt.to_dict()}


def handle_scene_export_request(body: dict) -> dict:
    """Pure function backing POST /v1/export/obj (WP-12 export v0).

    Same preset/recipe/style_id selection as /v1/form/compile,
    compiled through that exact path, then written as grouped
    OBJ + MTL. The receipt names everything not exported as
    geometry (sweep profiles, kit instances); nothing is faked.
    """
    route = "/v1/export/obj"
    _reject_unknown_for(body, "/v1/export/obj")
    compile_body = {k: body[k] for k in
                    ("preset", "recipe", "style_id") if k in body}
    # Increment 164: a declared WP-9 mapping travels into the
    # compiled scene so the export can name it per slot instead
    # of the endpoint refusing the field outright.
    if "external_asset_mapping" in body:
        compile_body["external_asset_mapping"] = \
            _external_asset_mapping(body)
    compiled = handle_form_compile_request(compile_body)
    export = export_hybrid_scene_obj(
        compiled["scene"],
        mtl_filename=(_str_field(body["mtl_filename"],
                                 "mtl_filename")
                      if "mtl_filename" in body
                      else "parti_scene.mtl"))
    return {"status": "ok", "export": export.to_dict()}


def handle_drawing_pack_request(body: dict) -> dict:
    """Pure function backing POST /v1/export/drawings (WP-12).

    Exactly one selection: form (``preset``/``recipe`` +
    optional ``style_id``, same as /v1/form/compile) for a roof
    plan + four elevations, or ``masterplan`` (the
    /v1/masterplan body) for a site plan with red line plus
    the four elevations of its compiled scene. Mixing the two
    selections is rejected by name, never silently prioritised.
    """
    route = "/v1/export/drawings"
    _reject_unknown_for(body, "/v1/export/drawings")
    if "masterplan" in body:
        if any(k in body for k in ("preset", "recipe",
                                   "style_id")):
            raise ValueError(
                f"{route}: give either 'masterplan' or a form "
                "selection (preset/recipe/style_id), not both")
        mp_body = body["masterplan"]
        if not isinstance(mp_body, dict):
            raise ValueError(
                f"masterplan must be an object (the "
                f"/v1/masterplan body), got {mp_body!r}")
        mp, scene_dict, _degs, _neighbors = \
            _solve_masterplan_request(mp_body)
        pack = export_drawing_pack(scene_dict, masterplan=mp)
        if "external_asset_mapping" in mp_body:
            # Increment 167 (found by the endpoint registry
            # audit): the nested masterplan body may declare
            # a WP-9 mapping and it travels into the compiled
            # scene, but the drawing pack renders kit base
            # colours only -- name that instead of letting
            # the declaration silently do nothing here.
            declared = _external_asset_mapping(mp_body) or {}
            pack.degradations.append(Degradation(
                kind="capability_gap",
                element_id="drawing_pack:external_asset_mapping",
                detail=(
                    "external_asset_mapping declared in the "
                    "nested masterplan body "
                    f"({sorted(declared)} semantic(s)) does "
                    "not affect the drawing pack: sheets "
                    "render kit base colours and linework "
                    "only, and a UE asset path has no "
                    "drawing representation; the declaration "
                    "still applies to the compiled scene "
                    "itself via /v1/masterplan")))
    else:
        compile_body = {k: body[k] for k in
                        ("preset", "recipe", "style_id")
                        if k in body}
        compiled = handle_form_compile_request(compile_body)
        pack = export_drawing_pack(compiled["scene"])
    return {"status": "ok", "drawing_pack": pack.to_dict()}


# Declarative POST route table (increment 195, architecture
# queue P2-2 step 1): routes whose whole dispatch is
# "handler(body) -> JSON payload" live here, next to the
# field registry above, instead of as if/elif branches in
# do_POST -- adding such a route is now one table row plus
# one registry row, and the test suite pins that the two
# agree and that no route is dispatched both ways. Routes
# that need handler-instance state live in
# POST_CONTEXT_ROUTES below (increment 196).
POST_BODY_ROUTES = {
    "/v1/compile": handle_compile_request,
    "/v1/candidates": handle_candidates_request,
    "/v1/masterplan": handle_masterplan_request,
    "/v1/form/compile": handle_form_compile_request,
    "/v1/form/sculpt": handle_form_sculpt_request,
    "/v1/form/interior-fitout": handle_interior_fitout_request,
    "/v1/cameras/plan": handle_camera_plan_request,
    "/v1/import/external": handle_external_import_request,
    "/v1/export/obj": handle_scene_export_request,
    "/v1/export/drawings": handle_drawing_pack_request,
    "/v1/eval/run": handle_eval_request,
    "/v1/genes/select": handle_gene_select_request,
    "/v1/site/strategy": handle_site_strategy_request,
}


class _RouteContext:
    """Instance state route handlers may need (increment 196).

    Pure body handlers (POST_BODY_ROUTES) need none of this;
    session/settings/command routes and /health (auth mode)
    receive it explicitly instead of closing over make_handler
    locals, so every route can live in a declarative table.
    """

    # Increment 219: session_manager rides along so export /
    # restore can look a session up WITHOUT get-or-create --
    # exporting an unknown id must 404 by name, not fabricate
    # an empty session and export that.
    __slots__ = ("backend", "get_session", "auth_token",
                 "session_manager")

    def __init__(self, backend, get_session, auth_token,
                 session_manager=None):
        self.backend = backend
        self.get_session = get_session
        self.session_manager = session_manager
        self.auth_token = auth_token


def _get_root(ctx, query):
    return (200, "application/json", {
        "status": "ok",
        "service": "Parti Local Backend",
        "health": "/health",
        "hybrid_schema_version": HYBRID_SCHEMA_VERSION,
    })


def _get_health(ctx, query):
    llm_stat = get_llm_settings_status()
    return (200, "application/json", {
        "status": "ok",
        "hybrid_schema_version": HYBRID_SCHEMA_VERSION,
        "backend_auth": ("token_required" if ctx.auth_token
                         else "not_configured_named"),
        "llm_configured": llm_stat["configured"],
        "llm_provider": llm_stat["provider"],
        "llm_model": llm_stat["model"],
        "presets": sorted(PRESETS),
        "typologies": list(TYPOLOGIES),
        "layouts": list(MASTERPLAN_LAYOUTS),
        "panel_options": panel_options(),
        "panel_options_source": "backend_single_source",
    })


def _get_v1_settings_llm(ctx, query):
    return (200, "application/json", {"status": "ok", "llm": get_llm_settings_status()})


def _get_v1_presets(ctx, query):
    return (200, "application/json", {
        "status": "ok",
        "presets": {k: dna_to_dict(v) for k, v in sorted(PRESETS.items())},
    })


def _get_v1_plan_svg(ctx, query):
    from urllib.parse import parse_qs
    qs = parse_qs(query)
    unknown = sorted(
        set(qs) - ENDPOINT_FIELD_REGISTRY[
            ("GET", "/v1/plan.svg")]["fields"])
    if unknown:
        raise ValueError(
            f"/v1/plan.svg: unknown query parameter(s) {unknown}")
    ex = qs.get("example", ["house"])[0]
    typ = qs.get("typology", ["u_courtyard"])[0]
    sid = qs.get("style_id", ["neo_chinese"])[0]
    if sid not in PRESETS:
        raise ValueError(
            f"unknown style_id {sid!r}; choose from {sorted(PRESETS)}")
    try:
        fl = int(qs.get("floor", ["0"])[0])
        seed = int(qs.get("seed", ["0"])[0])
    except ValueError:
        raise ValueError(
            "floor and seed query parameters must be integers, "
            f"got floor={qs.get('floor')!r} seed={qs.get('seed')!r}"
        ) from None
    prog = _program_from_request({"example": ex})
    tp = solve_typology(prog, typology=typ, seed=seed)
    svg = render_typology_svg(tp, floor=fl, title=f"Parti Plan — {ex} ({typ})", style_id=sid)
    return (200, "image/svg+xml; charset=utf-8",
            svg.encode("utf-8"))


def _post_v1_command(body, ctx, route):
    return (200, ctx.backend.handle(body))


def _post_v1_design(body, ctx, route):
    _reject_unknown_for(body, "/v1/design")
    sess = ctx.get_session(_session_id(body))
    brief = _design_brief_from_request(body)
    res = sess.design(brief)
    return (200, {"status": "ok", **res.to_dict()})


def _post_v1_design_candidates(body, ctx, route):
    _reject_unknown_for(body, "/v1/design/candidates")
    sess = ctx.get_session(_session_id(body))
    brief = _design_brief_from_request(body, use_llm=False)
    selected = body.get("selected_candidate_id")
    if selected is not None:
        _str_field(selected, "selected_candidate_id")
    out = sess.design_candidates(
        brief,
        count=_int_field(body.get("count", 3), "count"),
        selected_candidate_id=selected,
        selection_reason=_str_field(
            body.get("selection_reason", ""),
            "selection_reason"))
    payload = {"status": out["status"],
               "comparison": out["comparison"]}
    if out["result"] is not None:
        payload.update(out["result"].to_dict())
    return (200, payload)


def _post_v1_session_lock(body, ctx, route):
    _reject_unknown_for(body, "/v1/session/lock")
    sess = ctx.get_session(_session_id(body))
    item = sess.lock(
        _str_field(_required(body, "element_id", route),
                   "element_id"),
        _str_field(body.get("kind", "typology"), "kind"),
        _str_field(_required(body, "pinned_value", route),
                   "pinned_value"),
        _str_field(body.get("reason", "user_locked"), "reason"),
    )
    return (200, {"status": "ok", "lock": asdict(item)})


def _post_v1_session_unlock(body, ctx, route):
    _reject_unknown_for(body, "/v1/session/unlock")
    sess = ctx.get_session(_session_id(body))
    eid = _str_field(_required(body, "element_id", route),
                     "element_id")
    removed = sess.unlock(eid)
    return (200, {
        "status": "ok",
        "element_id": eid,
        "removed": removed,
    })


def _post_v1_session_rollback(body, ctx, route):
    _reject_unknown_for(body, "/v1/session/rollback")
    sess = ctx.get_session(_session_id(body))
    version = _int_field(_required(body, "version", route),
                         "version")
    res = sess.rollback(version)
    if res is None:
        status = sess.version_status(version)
        detail = (f"version {version} was evicted "
                  f"(snapshot cap reached); rollback unavailable"
                  if status == "evicted" else
                  f"version {version} not found")
        return (404, {"status": "rejected", "detail": detail, "version_status": status})
    else:
        return (200, {"status": "ok", **res.to_dict()})


def _post_v1_session_export(body, ctx, route):
    # Increment 219: export the session state document so the
    # panel can persist it across a backend restart. Unknown id
    # is a named 404 -- get-or-create here would fabricate an
    # empty session and export it as if it were the saved one.
    _reject_unknown_for(body, "/v1/session/export")
    sid = _session_id(body)
    sess = ctx.session_manager.get(sid)
    if sess is None:
        return (404, {
            "status": "rejected",
            "detail": f"session {sid!r} not found; nothing "
                      "exported and no session created",
            "session_status": "unknown"})
    return (200, {"status": "ok", "session_id": sid,
                  "state": sess.export_state_dict()})


def _post_v1_session_restore(body, ctx, route):
    # Increment 219: restore an exported state document. A live
    # session with the same id is never overwritten unless the
    # caller explicitly sends replace_existing=true; the
    # conflict is a named 409 and the live session is untouched.
    _reject_unknown_for(body, "/v1/session/restore")
    state = _required(body, "state", route)
    if not isinstance(state, dict):
        raise ValueError(
            f"state must be a session state object, got {state!r}")
    _reject_unknown_nested(state, "session_state", "state")
    replace_existing = body.get("replace_existing", False)
    if not isinstance(replace_existing, bool):
        raise ValueError(
            "replace_existing must be a boolean, got "
            f"{replace_existing!r}")
    sess = ArchitectSession.from_state_dict(state)
    outcome = ctx.session_manager.restore(
        sess.session_id, sess,
        replace_existing=replace_existing)
    if outcome == "exists_rejected":
        return (409, {
            "status": "rejected",
            "detail": f"session {sess.session_id!r} already "
                      "exists; live session untouched -- send "
                      "replace_existing=true to overwrite it "
                      "explicitly",
            "session_status": "exists"})
    # Increment 251: summary counts come from the detached
    # read-only view, not the live mutable containers.
    view = sess.state_view()
    return (200, {
        "status": "ok",
        "session_id": view.session_id,
        "version": view.version,
        "snapshot_count": len(view.snapshots),
        "lock_count": len(view.locks),
        "replaced_existing": outcome == "replaced",
        "restore_note": (
            "decision records restored; LLM programs are not "
            "stored in snapshots, so rollback re-derives "
            "deterministically and names the gap for "
            "LLM-planned versions, exactly as in a live "
            "session"),
    })


def _post_v1_settings_llm(body, ctx, route):
    _reject_unknown_for(body, "/v1/settings/llm")
    clear = body.get("clear", False)
    if not isinstance(clear, bool):
        raise ValueError(
            f"clear must be a boolean, got {clear!r}")
    # Increment 245: present null/false/0 is not omission --
    # it used to become the default provider / empty endpoint
    # silently, and api_key null read as "not supplied" (the
    # keep-old-key path) instead of a stated value. Absent
    # api_key still means not supplied; "" is the panel's
    # stated empty key and still clears.
    stat = configure_llm_settings(
        provider=_optional_str_field(
            body, "provider", "openai_compatible",
            non_empty=True),
        base_url=_optional_str_field(body, "base_url", ""),
        model=_optional_str_field(body, "model", ""),
        api_key=_optional_str_field(body, "api_key", None),
        clear=clear,
    )
    return (200, {"status": "ok", "llm": stat})


def _post_v1_settings_llm_test(body, ctx, route):
    _reject_unknown_for(body, "/v1/settings/llm/test")
    timeout_s = _num_field(
        body.get("timeout_s", 15.0), "timeout_s", positive=True
    )
    res = test_llm_connection(timeout_s=timeout_s)
    return (
        200,
        {"status": "ok" if res["ok"] else "failed", "test": res},
    )


def _post_v1_settings_llm_models(body, ctx, route):
    _reject_unknown_for(body, "/v1/settings/llm/models")
    timeout_s = _num_field(
        body.get("timeout_s", 10.0), "timeout_s", positive=True
    )
    res = list_available_llm_models(timeout_s=timeout_s)
    return (
        200,
        {"status": "ok" if res["ok"] else "failed", **res},
    )


def _post_v1_site_polygon(body, ctx, route):
    _reject_unknown_for(body, "/v1/site/polygon")
    # Increment 246: shared present-strict parsing with the
    # masterplan plot_polygon object (see
    # _plot_polygon_from_request).
    plot = _plot_polygon_from_request(body)
    env = solve_plot_polygon(plot)
    return (200, {"status": "ok", "envelope": env.to_dict()})


def _post_v1_critique(body, ctx, route):
    _reject_unknown_for(body, "/v1/critique")
    # Increment 245: present-null captures/semantic_tags/
    # degradations read as absent/empty; only omission may
    # mean that now. Degradation *entries* stay open by
    # design (registry): malformed entries are counted and
    # named in the critique notes, not rejected here.
    if "captures" in body and not isinstance(
            body["captures"], list):
        raise ValueError(
            f"captures must be a list, got {body['captures']!r}")
    caps = []
    for i, c in enumerate(body.get("captures") or []):
        if not isinstance(c, dict):
            raise ValueError(
                f"captures[{i}] must be an object, got {c!r}")
        _reject_unknown_nested(
            c, "captures[]", f"captures[{i}]")
        tags = c.get("semantic_tags")
        if "semantic_tags" in c and (
                not isinstance(tags, list)
                or not all(isinstance(t, str) for t in tags)):
            raise ValueError(
                f"captures[{i}].semantic_tags must be a "
                f"list of strings, got {tags!r}")
        caps.append(CameraCaptureRef(
            view_name=_str_field(
                c.get("view_name", "viewport"), "view_name"),
            image_path=_str_field(
                c.get("image_path", ""), "image_path"),
            semantic_tags=tuple(tags or ()),
        ))
    if "degradations" in body and not isinstance(
            body["degradations"], list):
        raise ValueError(
            "degradations must be a list, got "
            f"{body['degradations']!r}")
    rep = run_architectural_critique(
        session_id=_session_id(body),
        scene_name=_optional_str_field(
            body, "scene_name", "parti_building",
            non_empty=True),
        typology=_optional_str_field(
            body, "typology", "bar", non_empty=True),
        style_id=_optional_str_field(
            body, "style_id", "plain", non_empty=True),
        captures=caps,
        degradations=body.get("degradations") or [],
    )
    return (200, {"status": "ok", "critique": rep.to_dict()})


def _post_v1_critique_apply(body, ctx, route):
    _reject_unknown_for(body, "/v1/critique/apply")
    # The confirmation gate is exact: a truthy string like
    # "false" must not count as the architect confirming.
    if body.get("confirmed") is not True:
        return (400, {
            "status": "rejected",
            "detail": "critique proposals require explicit confirmed=true from the architect",
        })
    sess = ctx.get_session(_session_id(body))
    # Increment 245: present null/false/0 action/prompt read
    # as "" (action then misreported as unknown ''), args
    # null read as {}, and typology/style_id from args or
    # body entered the brief untyped -- non-strings were only
    # named downstream as preferred_* by the design backstop
    # (sess.design -> plan_from_brief), present-null/"" read
    # as no preference. Present fields are named here, at
    # their stated source, even when the other source wins.
    action = _optional_str_field(body, "action", "")
    if action not in ("change_typology", "switch_style",
                      "adjust_seed"):
        raise ValueError(
            f"unknown critique action {action!r}; choose from "
            f"['adjust_seed', 'change_typology', 'switch_style']")
    args = body.get("args", {})
    if not isinstance(args, dict):
        raise ValueError(f"args must be an object, got {args!r}")
    # Per-action args (increment 172): a
    # field for another action is named and
    # rejected, not silently ignored.
    _reject_unknown_nested(
        args, f"args:{action}",
        f"args for {action}")
    body_typology = _optional_str_field(
        body, "typology", None, non_empty=True)
    body_style = _optional_str_field(
        body, "style_id", None, non_empty=True)
    args_typology = _optional_str_field(
        args, "typology", None, label="args.typology",
        non_empty=True)
    args_style = _optional_str_field(
        args, "style_id", None, label="args.style_id",
        non_empty=True)
    brief = DesignBrief(
        prompt=_optional_str_field(body, "prompt", ""),
        preferred_typology=(args_typology
                            if action == "change_typology"
                            else body_typology),
        preferred_style=(args_style
                         if action == "switch_style"
                         else body_style),
        seed=_seed(body) + (_int_field(args.get("seed_delta", 0), "args.seed_delta") if action == "adjust_seed" else 0),
        # Increment 160: critique-apply redesigns
        # through design(); a declared mapping
        # must travel, not silently revert to
        # kit starting parameters.
        external_asset_mapping=_external_asset_mapping(body),
    )
    res = sess.design(brief)
    return (200, {"status": "ok", **res.to_dict()})


# Declarative GET route table (increment 196, architecture
# queue P2-2 step 2): every GET route dispatches here;
# handlers return (code, content_type, payload) where a
# bytes payload is sent raw (plan.svg) and anything else
# as JSON. Unknown routes keep the named 404 in _do_get.
GET_ROUTES = {
    "/": _get_root,
    "/health": _get_health,
    "/v1/settings/llm": _get_v1_settings_llm,
    "/v1/presets": _get_v1_presets,
    "/v1/plan.svg": _get_v1_plan_svg,
}

# Declarative context POST route table (increment 196,
# P2-2 step 2): the routes increment 195 named as the
# remainder -- backend command, architect sessions, LLM
# settings, critique confirmation gate, plot polygon --
# now dispatch here with an explicit _RouteContext and
# return (code, payload); do_POST keeps only body parsing,
# guards and the named 404. Together with POST_BODY_ROUTES
# and GET_ROUTES this covers every registered route, which
# the test suite pins against ENDPOINT_FIELD_REGISTRY.
POST_CONTEXT_ROUTES = {
    "/v1/command": _post_v1_command,
    "/v1/design": _post_v1_design,
    "/v1/design/candidates": _post_v1_design_candidates,
    "/v1/session/lock": _post_v1_session_lock,
    "/v1/session/unlock": _post_v1_session_unlock,
    "/v1/session/rollback": _post_v1_session_rollback,
    "/v1/session/export": _post_v1_session_export,
    "/v1/session/restore": _post_v1_session_restore,
    "/v1/settings/llm": _post_v1_settings_llm,
    "/v1/settings/llm/test": _post_v1_settings_llm_test,
    "/v1/settings/llm/models": _post_v1_settings_llm_models,
    "/v1/site/polygon": _post_v1_site_polygon,
    "/v1/critique": _post_v1_critique,
    "/v1/critique/apply": _post_v1_critique_apply,
}


def make_handler(backend: Backend, architect_sessions: Optional[dict[str, ArchitectSession]] = None,
                 auth_token: Optional[str] = None):
    # Increment 197 (architecture queue P2-3): the architect
    # session table lifecycle lives in SessionManager, shared
    # with Backend's tool sessions. It preserves increment 184's
    # guarantee (handler threads racing on first use of a
    # session id create exactly one session; the table lock
    # guards only lookup/creation, session work serializes on
    # the session's own RLock, so /health and other sessions are
    # never blocked by a design) and adds a named cap: a client
    # inventing session ids in a loop is refused by name (422)
    # instead of growing the table without bound or evicting a
    # live session silently. A caller-supplied dict is adopted
    # as the backing store, as before.
    session_manager: SessionManager[ArchitectSession] = \
        SessionManager(architect_sessions, kind="architect session")

    def _get_session(sid: str) -> ArchitectSession:
        return session_manager.get_or_create(
            sid, lambda: ArchitectSession(session_id=sid))

    class PartiHandler(BaseHTTPRequestHandler):
        def _send_json(self, code: int, payload: Any) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return  # quiet by default; UE reads structured responses

        def do_GET(self) -> None:  # noqa: N802
            # Every GET failure is a structured JSON receipt — never a
            # dropped connection (previously a bad plan.svg parameter
            # raised out of the handler and the client saw a reset).
            rejection = (request_guard_rejection("GET", self.headers)
                         or token_rejection(self.headers, auth_token))
            if rejection is not None:
                self._send_json(rejection[0], {
                    "status": "rejected", "detail": rejection[1]})
                return
            try:
                self._do_get()
            except ValueError as exc:
                self._send_json(422, {"status": "rejected", "detail": str(exc)})
            except Exception as exc:  # pragma: no cover
                self._send_json(500, {"status": "error", "detail": str(exc)})

        def _do_get(self) -> None:
            from urllib.parse import urlparse
            parsed = urlparse(self.path)
            handler = GET_ROUTES.get(parsed.path)
            if handler is None:
                self._send_json(404, {"status": "error", "detail": f"unknown route {parsed.path!r}"})
                return
            ctx = _RouteContext(backend, _get_session, auth_token,
                                session_manager)
            code, content_type, payload = handler(ctx, parsed.query)
            if isinstance(payload, bytes):
                self.send_response(code)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            else:
                self._send_json(code, payload)

        def do_POST(self) -> None:  # noqa: N802
            rejection = (request_guard_rejection("POST", self.headers)
                         or token_rejection(self.headers, auth_token))
            if rejection is not None:
                # Drain small unread POST bodies before closing so Windows
                # TCP does not send RST (WinError 10053) before the client
                # reads our 401/403/415 JSON receipt.
                try:
                    cl = int(self.headers.get("Content-Length", "0") or "0")
                except ValueError:
                    cl = 0
                if 0 < cl <= 65536:
                    self.rfile.read(cl)
                self._send_json(rejection[0], {
                    "status": "rejected", "detail": rejection[1]})
                return
            try:
                length = int(self.headers.get("Content-Length", "0") or "0")
            except ValueError:
                self._send_json(400, {"status": "error",
                                      "detail": "invalid Content-Length header"})
                return
            if length < 0 or length > _MAX_BODY_BYTES:
                self._send_json(413, {
                    "status": "error",
                    "detail": f"request body must be 0..{_MAX_BODY_BYTES} "
                              f"bytes, got Content-Length {length}"})
                return
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
                if not isinstance(body, dict):
                    raise ValueError("JSON body must be an object")
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                self._send_json(400, {"status": "error", "detail": f"invalid JSON: {exc}"})
                return

            from urllib.parse import urlparse
            route = urlparse(self.path).path
            try:
                body_handler = POST_BODY_ROUTES.get(route)
                if body_handler is not None:
                    self._send_json(200, body_handler(body))
                elif route in POST_CONTEXT_ROUTES:
                    ctx = _RouteContext(backend, _get_session,
                                        auth_token,
                                        session_manager)
                    code, payload = POST_CONTEXT_ROUTES[route](
                        body, ctx, route)
                    self._send_json(code, payload)
                else:
                    self._send_json(404, {"status": "error", "detail": f"unknown route {route!r}"})
            except ValueError as exc:
                self._send_json(422, {"status": "rejected", "detail": str(exc)})
            except (KeyError, TypeError, AttributeError) as exc:
                # A malformed request shape is the client's error, named
                # as 422 — not a 500 that looks like a server bug.
                self._send_json(422, {
                    "status": "rejected",
                    "detail": f"invalid request field: {exc}"})
            except Exception as exc:  # pragma: no cover
                self._send_json(500, {"status": "error", "detail": str(exc)})

    return PartiHandler


class _PartiHTTPServer(ThreadingHTTPServer):
    """Loopback HTTP server that prevents silent multi-bind on Windows.

    Python's HTTPServer sets allow_reuse_address = True (SO_REUSEADDR),
    which on Windows lets multiple stale ``parti --serve 18765``
    processes bind the same port simultaneously with different
    per-launch tokens, causing random 401/Offline failures.
    """
    allow_reuse_address = (os.name != "nt")


class PartiLocalServer:
    """Managed localhost HTTP server (127.0.0.1 only)."""

    def __init__(self, host: str = "127.0.0.1", port: int = 18765,
                 backend: Optional[Backend] = None,
                 auth_token: Optional[str] = None):
        # Increment 250: the class promises "127.0.0.1 only" but
        # host was passed straight to the socket, so a caller
        # could silently bind 0.0.0.0 and expose the backend to
        # the LAN (where any client can send a loopback Host
        # header by hand). Non-loopback binds are refused by
        # name; there is no supported public-bind mode.
        if not isinstance(host, str) or host.lower() not in (
                "127.0.0.1", "localhost"):
            raise ValueError(
                f"PartiLocalServer host {host!r} is not a loopback "
                "bind address; only '127.0.0.1' or 'localhost' "
                "are supported (no public-bind mode)")
        self.host = host
        self.backend = backend or Backend()
        # Explicit token wins; otherwise the UE panel's
        # per-launch env token; otherwise unauthenticated
        # (named, see backend_auth in /health).
        self._auth_token = (auth_token.strip() if auth_token
                            else backend_token_from_env())
        self.auth_token_configured = bool(self._auth_token)
        self._httpd = _PartiHTTPServer(
            (host, port),
            make_handler(self.backend, auth_token=self._auth_token))
        self.port = self._httpd.server_address[1]
        self._thread: Optional[threading.Thread] = None

    def start_background(self) -> None:
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def serve_forever(self) -> None:
        self._httpd.serve_forever()

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()

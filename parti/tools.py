"""Atomic tool contract v0 — the agent-facing tool registry.

Adopted 2026-12-24 from an external UE/Python communication concept
(see docs/agent-tools.md): twelve atomic tools in three families
(skeleton / style / perception), every call carrying a mandatory
``reason`` that lands in the design log, arguments validated at a
strict boundary before anything executes, and every execution
returning a receipt (applied / capability_gap / rejected) instead of
mutating silently.

Deliberate divergences from the source concept, with reasons in
docs/agent-tools.md:

- No Pydantic: Parti core is standard-library only; the strict
  boundary is hand-rolled typed validation (same discipline as the
  LLM program parser). A dependency is not needed to reject
  ``wwr = 1.5``.
- ``request_bespoke_genai_asset`` is registered but *rejected* at
  execution, consistent with the standing 3D-GenAI refusal; the
  anchor interface (ornament_nodes) is the supported path.
- Transport is not implemented here. The contract is transport-
  agnostic JSON envelopes; localhost HTTP first, WebSocket JSON-RPC
  as the evolution path for *signalling* (thought stream, telemetry,
  capture-ready events) — never as a stream of geometry commands.
  State sync is versioned full-IR snapshots plus dirty-segment
  hashes; JSON Patch (RFC 6902) is accepted only for Style DNA
  fields on a path whitelist, re-validated after patching, because a
  patch stream against the whole IR is not auditable or replayable.
- Thought stream / visual annotation are receipts of real steps
  (tool name + reason + outcome), not performed reasoning.

Mock execution operates on a BuildingPlan in memory: style tools
really apply/translate/blend; skeleton tools that need solver or
massing capabilities Parti does not have yet return capability gaps;
perception tools answer from the skeleton/evaluation layers.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field

from .ir import BuildingPlan, Degradation
from .massing import derive_massing
from .openings import evaluate_openings, generate_openings
from .skeleton import (DAYLIGHT_PRIORITIES, PRIVACY_LEVELS,
                       derive_skeleton)
from .style import (PRESETS, StyleDNA, apply_style, blend_styles,
                    parse_style_dna, translate_style)

# Path whitelist for patch_style_dna: JSON-pointer-ish paths into the
# flat StyleDNA document. Anything else is rejected before patching.
PATCHABLE_PATHS = {
    "/window_ratio_target", "/window_sill_m", "/window_height_m",
    "/roof_pitch_deg", "/eave_depth_m", "/relief_depth_m",
    "/ornament_density", "/symmetry_bias", "/emphasis",
    "/base_plinth_height_m", "/wall_reveal_depth_m",
    "/arch_rise_ratio", "/molding_complexity",
    "/weathering_rain_streak", "/weathering_edge_wear",
    "/lighting_wash_temp_k",
}


@dataclass
class ToolSpec:
    name: str
    family: str              # skeleton | style | perception
    description: str
    required_args: tuple = ()
    status: str = "implemented"   # implemented | gap | rejected
    # Optional declaration args (increment 239): the exported wire
    # schema has long promised these, but validate_tool_call used to
    # reject them as unknown, so a model following the schema was
    # refused for declaring intent. They are accepted, validated,
    # and named in the receipt as declared-not-applied where the
    # tool itself is still a gap -- never silently dropped.
    optional_args: tuple = ()


TOOLS = {spec.name: spec for spec in [
    ToolSpec("modify_structural_grid", "skeleton",
             "Stretch/move structural grid axes (grid_ref columns "
             "follow)", ("axis", "index", "position_m"), "gap"),
    ToolSpec("update_level_heights", "skeleton",
             "Change storey heights (program decision, needs user "
             "confirmation)", ("level", "height_m"), "gap"),
    ToolSpec("sculpt_slab_massing", "skeleton",
             "expand_cantilever | setback_terrace | carve_void",
             ("operation",), "gap", ("level_id",)),
    ToolSpec("assign_spatial_zone", "skeleton",
             "Reassign a zone's function/daylight/privacy semantics",
             ("zone_id",), "implemented",
             ("function", "daylight_priority", "privacy_level")),
    ToolSpec("place_semantic_anchor", "skeleton",
             "Place an entrance/window-zone anchor on a segment",
             ("segment_id", "kind", "u_position"), "implemented"),
    ToolSpec("switch_style_preset", "style",
             "Re-tectonize under a named Style DNA preset",
             ("preset_id",), "implemented"),
    ToolSpec("patch_style_dna", "style",
             "RFC 6902 patch on whitelisted Style DNA paths, "
             "re-validated", ("patch",), "implemented"),
    ToolSpec("blend_style_dna", "style",
             "Blend two presets (numeric interpolate, discrete "
             "named)", ("preset_a", "preset_b", "t"), "implemented"),
    ToolSpec("request_bespoke_genai_asset", "style",
             "Generative ornament asset — rejected by standing "
             "decision", ("anchor",), "rejected"),
    ToolSpec("query_site_context", "perception",
             "Read typed site facts from the skeleton", (),
             "implemented"),
    ToolSpec("run_physical_compliance_check", "perception",
             "Massing/openings limit checks (height, coverage, "
             "efficiency, daylight) — checks, not code compliance",
             (), "implemented"),
    ToolSpec("capture_critique_views", "perception",
             "Request fixed-viewpoint captures for visual review "
             "(UE-side; mock receipt here)", (), "gap"),
]}


@dataclass
class ToolReceipt:
    tool: str
    reason: str
    status: str              # applied | capability_gap | rejected
    detail: str
    degradations: list = field(default_factory=list)
    data: dict = field(default_factory=dict)
    state_version: int = 0


@dataclass
class ToolSession:
    """In-memory session: one BuildingPlan, a version counter bumped
    on every applied mutation, and the design log (tool + reason +
    outcome — the honest form of a thought stream). Semantic anchors
    placed through the tool really persist here (increment 41: an
    ``applied`` receipt for state stored nowhere was a fake)."""
    plan: BuildingPlan
    dna: StyleDNA = None
    state_version: int = 0
    log: list = field(default_factory=list)
    anchors: list = field(default_factory=list)  # dicts, see tool

    def __post_init__(self):
        if self.dna is None:
            self.dna = PRESETS["plain"]


PROTOCOL_VERSION = "1"


def envelope(msg_type: str, action: str, payload: dict,
             msg_id: str, timestamp: str) -> dict:
    """Transport envelope contract (COMMAND|EVENT|STREAM|RESPONSE).
    Images never ride the envelope: payloads carry file paths or
    URLs, per the source concept's one unambiguously right call.
    Frozen in docs/ws-protocol.md (increment 13); consumers reject
    an unknown protocol_version by name, never guess."""
    if msg_type not in ("COMMAND", "EVENT", "STREAM", "RESPONSE"):
        raise ValueError(f"bad envelope type {msg_type!r}")
    return {"msg_id": msg_id, "type": msg_type, "action": action,
            "timestamp": timestamp, "payload": payload,
            "protocol_version": PROTOCOL_VERSION}


# Anchor kinds the skeleton layer knows (parti/skeleton.py
# SemanticAnchor). Anything else is named and rejected, never
# recorded as if the backend understood it.
ANCHOR_KINDS = ("entrance", "window_zone")

# Enum-typed args, single source for the validate boundary and the
# exported wire schema (providers.TOOL_ARG_SCHEMAS). Increment 239:
# axis/operation enums existed only in the schema, so axis="z" and
# operation="explode" passed validation and were echoed in gap
# receipts as if understood.
GRID_AXES = ("x", "y")
SCULPT_OPERATIONS = ("expand_cantilever", "setback_terrace",
                     "carve_void")

# String-typed args per tool: an unhashable/wrong-typed id used to
# crash execute_tool with no receipt at all (increment 41).
_STRING_ARGS = {
    "assign_spatial_zone": ("zone_id", "function",
                            "daylight_priority", "privacy_level"),
    "place_semantic_anchor": ("segment_id", "kind"),
    "switch_style_preset": ("preset_id",),
    "blend_style_dna": ("preset_a", "preset_b"),
    "request_bespoke_genai_asset": ("anchor",),
    "sculpt_slab_massing": ("operation", "level_id"),
    "modify_structural_grid": ("axis",),
    # level was string-typed only in the wire schema; a list/dict
    # level passed validation untouched (increment 239).
    "update_level_heights": ("level",),
}

# (tool, arg) -> allowed values. The wire schema exports the same
# enums; test_providers pins schema and boundary to each other.
_ENUM_ARGS = {
    ("modify_structural_grid", "axis"): GRID_AXES,
    ("sculpt_slab_massing", "operation"): SCULPT_OPERATIONS,
    ("place_semantic_anchor", "kind"): ANCHOR_KINDS,
    ("assign_spatial_zone", "daylight_priority"):
        DAYLIGHT_PRIORITIES,
    ("assign_spatial_zone", "privacy_level"): PRIVACY_LEVELS,
}


def _is_number(value) -> bool:
    # bool is an int subclass: t=True silently meant t=1.0.
    return isinstance(value, (int, float)) \
        and not isinstance(value, bool) \
        and math.isfinite(value)


def validate_tool_call(name: str, args: dict, reason: str) -> list:
    errs = []
    if not isinstance(name, str) or name not in TOOLS:
        errs.append(f"unknown tool {name!r}")
        return errs
    if not isinstance(reason, str) or not reason.strip():
        errs.append("reason is required (design log entry)")
    if not isinstance(args, dict):
        errs.append("args must be an object")
        return errs
    for req in TOOLS[name].required_args:
        if req not in args:
            errs.append(f"missing required arg {req!r}")
    # Unknown args are named, not silently ignored: a typo'd key
    # otherwise looks exactly like a successful call. Allowed is
    # required + optional declaration args (increment 239) -- the
    # same set the exported wire schema promises.
    allowed = TOOLS[name].required_args + TOOLS[name].optional_args
    for key in sorted(set(args) - set(allowed), key=repr):
        errs.append(f"unknown arg {key!r} for {name}; "
                    f"allowed: {list(allowed)}")
    for key in _STRING_ARGS.get(name, ()):
        if key in args and not isinstance(args[key], str):
            errs.append(f"arg {key!r} must be a string, "
                        f"got {args[key]!r}")
    # Strict boundary checks (the Pydantic role, stdlib edition).
    # Wrong-typed numerics are named errors, not TypeError crashes
    # with no receipt; bool/NaN/inf never pass as numbers.
    for key, lo, hi, note in (
            ("t", 0.0, 1.0, ""),
            ("u_position", 0.0, 1.0, ""),
            ("height_m", 2.4, 6.0,
             " (storey-height sanity bound)")):
        if key in TOOLS[name].required_args and key in args:
            if not _is_number(args[key]) \
                    or not lo <= args[key] <= hi:
                errs.append(f"{key} must be a number in "
                            f"[{lo}, {hi}]{note}, "
                            f"got {args[key]!r}")
    for (tool, key), values in sorted(_ENUM_ARGS.items()):
        if name == tool and isinstance(args.get(key), str) \
                and args[key] not in values:
            # kind keeps its pre-239 wording ("unknown anchor kind").
            label = "anchor kind" if key == "kind" else key
            errs.append(f"unknown {label} {args[key]!r} for {name}; "
                        f"known: {list(values)}")
    if name == "modify_structural_grid" and "index" in args:
        if not isinstance(args["index"], int) \
                or isinstance(args["index"], bool):
            errs.append(f"index must be an integer, "
                        f"got {args['index']!r}")
    if name == "modify_structural_grid" and "position_m" in args:
        if not _is_number(args["position_m"]):
            errs.append(f"position_m must be a finite number, "
                        f"got {args['position_m']!r}")
    if name == "patch_style_dna" and "patch" in args:
        patch = args["patch"]
        if not isinstance(patch, list) or not patch:
            errs.append("patch must be a non-empty RFC 6902 list")
        else:
            seen_paths = set()
            for op in patch:
                if not isinstance(op, dict) \
                        or set(op) != {"op", "path", "value"} \
                        or op.get("op") not in ("replace", "add") \
                        or op.get("path") not in PATCHABLE_PATHS:
                    errs.append(
                        f"patch op {op!r} not allowed: exactly "
                        "{op, path, value}, replace/add on "
                        "whitelisted Style DNA paths "
                        f"{sorted(PATCHABLE_PATHS)}")
                    continue
                if op["path"] in seen_paths:
                    errs.append(
                        f"patch path {op['path']!r} appears twice; "
                        "last-wins would silently discard the "
                        "earlier op — send one op per path")
                seen_paths.add(op["path"])
                if not _is_number(op["value"]):
                    errs.append(
                        f"patch value for {op['path']!r} must be a "
                        f"finite number, got {op['value']!r}")
    return errs


def dna_to_dict(dna: StyleDNA) -> dict:
    import dataclasses
    data = dataclasses.asdict(dna)
    data["materials"] = dataclasses.asdict(dna.materials)
    data["wwr_by_orientation"] = dict(dna.wwr_by_orientation)
    data["material_roughness"] = dict(dna.material_roughness)
    data["ornament_nodes"] = [dataclasses.asdict(n)
                              for n in dna.ornament_nodes]
    return data


def execute_tool(session: ToolSession, name: str, args: dict = None,
                 reason: str = "") -> ToolReceipt:
    """Validate then execute one atomic tool against the session.

    Rejected calls change nothing and say why. Gap tools change
    nothing and name the missing capability. Applied tools bump
    state_version. Every call lands in the design log."""
    if args is None:
        args = {}
    errs = validate_tool_call(name, args, reason)
    if errs:
        receipt = ToolReceipt(
            tool=name, reason=reason, status="rejected",
            detail="; ".join(errs), state_version=session.state_version)
        session.log.append(receipt)
        return receipt
    spec = TOOLS[name]
    plan = session.plan

    def finish(status, detail, degradations=None, data=None,
               applied=False):
        if applied:
            session.state_version += 1
        receipt = ToolReceipt(
            tool=name, reason=reason, status=status, detail=detail,
            degradations=degradations or [], data=data or {},
            state_version=session.state_version)
        session.log.append(receipt)
        return receipt

    if spec.status == "rejected":
        return finish(
            "rejected",
            "generative ornament assets are rejected by standing "
            "decision (topology/copyright/consistency/cost); declare "
            "an ornament_node anchor for the parametric backend "
            "instead")
    if name == "switch_style_preset":
        preset = PRESETS.get(args["preset_id"])
        if preset is None:
            return finish("rejected",
                          f"unknown preset {args['preset_id']!r}; "
                          f"known: {sorted(PRESETS)}")
        result = translate_style(plan, preset)
        session.dna = preset
        return finish(
            "applied",
            f"style switched to {preset.id}; WWR "
            f"{result.evaluation_before.building_window_wall_ratio:.3f}"
            f" -> "
            f"{result.evaluation_after.building_window_wall_ratio:.3f}",
            degradations=result.degradations, applied=True)
    if name == "patch_style_dna":
        data = dna_to_dict(session.dna)
        for op in args["patch"]:
            data[op["path"].lstrip("/")] = op.get("value")
        try:
            new_dna = parse_style_dna(data)
        except (ValueError, TypeError) as exc:
            return finish("rejected",
                          f"patch failed re-validation: {exc}")
        session.dna = new_dna
        result = apply_style(plan, new_dna)
        return finish("applied",
                      f"patched {[op['path'] for op in args['patch']]}"
                      " and re-validated",
                      degradations=result.degradations, applied=True)
    if name == "blend_style_dna":
        a, b = PRESETS.get(args["preset_a"]), PRESETS.get(args["preset_b"])
        if a is None or b is None:
            bad = [f"{key}={args[key]!r}" for key, preset in
                   (("preset_a", a), ("preset_b", b))
                   if preset is None]
            return finish(
                "rejected",
                f"unknown preset in blend: {', '.join(bad)}; "
                f"known: {sorted(PRESETS)}")
        blended, notes = blend_styles(a, b, float(args["t"]))
        session.dna = blended
        result = apply_style(plan, blended)
        return finish("applied",
                      f"blended {a.id} x {b.id} at t={args['t']}",
                      degradations=result.degradations,
                      data={"blend_notes": notes}, applied=True)
    if name == "assign_spatial_zone":
        skeleton = derive_skeleton(plan)
        zone = next((z for z in skeleton.zones
                     if z.id == args["zone_id"]), None)
        if zone is None:
            return finish("rejected",
                          f"unknown zone {args['zone_id']!r}")
        # Declared semantics (increment 239) are named beside the
        # derived current values, never applied and never dropped:
        # omission stays distinguishable from a declaration.
        declared = {key: args[key] for key in
                    ("function", "daylight_priority", "privacy_level")
                    if key in args}
        current = {"function": zone.use,
                   "daylight_priority": zone.daylight_priority,
                   "privacy_level": zone.privacy_level}
        declared_note = (
            "; declared " + ", ".join(
                f"{key}={value!r} (current {current[key]!r})"
                for key, value in declared.items())
            + " — declared, not applied" if declared else
            "; no function/daylight/privacy declared")
        return finish(
            "capability_gap",
            f"zone {zone.id} semantics are derived from program use "
            f"({zone.use}); reassigning function is a program edit "
            "(re-solve), not a skeleton patch — recorded, not applied"
            + declared_note,
            degradations=[Degradation(
                "capability_gap", zone.id,
                "zone reassignment needs program edit + re-solve")],
            data={"zone": zone.id, "declared": declared,
                  "current": current})
    if name == "place_semantic_anchor":
        skeleton = derive_skeleton(plan)
        seg = skeleton.segment(args["segment_id"])
        if seg is None:
            return finish("rejected",
                          f"unknown segment {args['segment_id']!r}")
        anchor = {"segment_id": seg.id, "kind": args["kind"],
                  "u_position": float(args["u_position"])}
        replaced = [a for a in session.anchors
                    if a["segment_id"] == seg.id
                    and a["kind"] == args["kind"]]
        session.anchors = [a for a in session.anchors
                           if a not in replaced] + [anchor]
        note = (f"; replaced previous {args['kind']} anchor at "
                f"u={replaced[0]['u_position']}" if replaced else "")
        return finish(
            "applied",
            f"anchor {args['kind']!r} recorded on segment {seg.id} "
            f"at u={args['u_position']} and stored in the session "
            f"({len(session.anchors)} anchor(s) held){note}; "
            "skeleton is derived, so the stored anchor is the "
            "keep-out record the backend honours",
            data={"segment": seg.id, "edge": seg.edge,
                  "anchors": [dict(a) for a in session.anchors]},
            applied=True)
    if name == "query_site_context":
        skeleton = derive_skeleton(plan)
        return finish("applied", "site facts from skeleton",
                      data={"access_edge": skeleton.site.access_edge,
                            "north_vector": skeleton.site.north_vector,
                            "best_view_edge":
                                skeleton.site.best_view_edge,
                            "noise_edge": skeleton.site.noise_edge,
                            "levels": len(skeleton.levels),
                            "segments": len(skeleton.envelope_segments)})
    if name == "run_physical_compliance_check":
        massing = derive_massing(plan)
        openings = generate_openings(plan)
        evaluation = evaluate_openings(plan, openings.openings)
        degs = massing.degradations + evaluation.degradations
        return finish(
            "applied",
            "limit checks run (not a code-compliance claim): "
            f"ridge {massing.metrics.ridge_height_m:.2f} m, "
            f"efficiency {massing.metrics.efficiency:.2f}, "
            f"WWR {evaluation.building_window_wall_ratio:.3f}",
            degradations=degs,
            data={"ridge_height_m": massing.metrics.ridge_height_m,
                  "efficiency": massing.metrics.efficiency})
    # Remaining gap tools: named, not faked.
    gap_details = {
        "modify_structural_grid":
            "grid is derived from room boundaries; stretching an "
            "axis needs solver re-layout (structure layer v0 queue)",
        "update_level_heights":
            "storey height is program; changing it needs user "
            "confirmation and re-derivation, never agent-silent",
        "sculpt_slab_massing":
            f"operation {args.get('operation')!r}"
            + (f" on declared level {args['level_id']!r}"
               if "level_id" in args else
               " (no level_id declared)")
            + ": multi-box "
            "massing v0 can state/measure cantilever/setback/void, "
            "but this tool does not yet reshape the plan/skeleton "
            "to the stack, so it stays a named gap",
        "capture_critique_views":
            "capture is UE-side (SceneCapture2D spike); contract is "
            "fixed viewpoints + file paths, no base64 in envelope",
    }
    return finish("capability_gap", gap_details[name],
                  degradations=[Degradation("capability_gap", name,
                                            gap_details[name])])


# Increment 191 (architecture queue P2-1, first batch): helpers other
# modules import are public API now; the underscore names stay as
# aliases so existing callers/tests keep working unchanged.
_validate_call = validate_tool_call
_dna_to_dict = dna_to_dict

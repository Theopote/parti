"""WP-6 v0: live massing sculpting contract (Python side).

Roadmap WP-6 wants UE5 viewport handles (drag a mass's height, setback
depth, cantilever direction) driving ``FormRecipe`` recompilation within
1s, locked elements never overwritten, every step Ctrl+Z-able. The C++
EdMode cannot be compile-verified here, so this module is the verifiable
half: the exact operation semantics the viewport will call, exercised
end to end through the real form compiler. It does not pretend the
viewport interaction exists.

Borrowed, critically assessed:
- SketchUp Push/Pull face semantics (adopted): dragging a face moves
  that face, the opposite face stays; here the recipe stays parametric
  (node fields change, no mesh is sculpted), so a drag is replayable
  and invertible -- mesh-level sculpting is rejected for that reason.
- UE editor gizmo/transaction model (adapted): each applied batch
  returns its exact inverse ops, so Ctrl+Z needs no server session;
  ``SculptSession`` additionally pins undo/redo stack semantics.
- Silent clamping to limits (rejected, Parti 不静默 rule): a drag that
  would collapse a dimension is rejected by name with the recipe
  untouched; a drag past a height/cantilever limit is applied and the
  evaluation degradation says so -- never quietly shortened.
"""
from __future__ import annotations

import copy
import math
import time
from dataclasses import asdict, dataclass, field, replace

from .form_grammar import FormNode, FormRecipe, evaluate_form_recipe
from .geometry import to_ue_cm
from .hybrid_compiler import compile_form_recipe_hybrid
from .ir import Degradation

# Face handles move one face (opposite face fixed); move_* translate the
# whole node; rotate turns it about its footprint centre (the compiler's
# rotation convention). Setback depth / cantilever reach are face drags
# on setback/cantilever nodes -- no separate op needed.
SCULPT_HANDLES = (
    "top", "east", "west", "north", "south",
    "move_x", "move_y", "move_z", "rotate",
)

MIN_DIM_M = 0.3          # below this a mass stops being a mass
RECOMPILE_BUDGET_MS = 1000.0   # roadmap WP-6 acceptance: < 1s

# Handle -> (axis the drag moves along in the node's local frame, the
# node field whose current value the viewport should display, unit).
# Face handles grow/shrink one dimension; move_* translate; rotate is
# degrees about the footprint centre. This table is the single source
# the UE EdMode/panel reads (via sculpt_handle_manifest) so the C++
# side never re-derives drag semantics on its own.
HANDLE_AXES = {
    "top": ("z", "h_m", "m"),
    "east": ("x", "w_m", "m"),
    "west": ("x", "w_m", "m"),
    "north": ("y", "d_m", "m"),
    "south": ("y", "d_m", "m"),
    "move_x": ("x", "x_m", "m"),
    "move_y": ("y", "y_m", "m"),
    "move_z": ("z", "z_m", "m"),
    "rotate": ("rotation", "rotation_deg", "deg"),
}

_FACE_DIM_FIELD = {"top": "h_m", "east": "w_m", "west": "w_m",
                   "north": "d_m", "south": "d_m"}

# Increment 122 (WP-6 EdMode, second step): where each handle sits and
# which way a positive drag moves, in recipe space (x east, y north,
# z up; node x_m/y_m is the unrotated min corner, rotation CCW about
# the footprint centre -- the compiler's convention). The viewport
# must not re-derive this: west/south positive deltas move the face
# outward along -x/-y (see _drag), face anchors rotate with the
# node, move_* anchors share the node centre and translate in recipe
# axes regardless of node rotation, and rotate is angular about the
# footprint centre, anchored at the east face centre so its radius
# is w_m/2. UE mirrors y (geometry.to_ue_cm), so the manifest also
# carries anchor_ue_cm / drag_direction_ue pre-converted; the C++
# side adds only the actor transform.
_LOCAL_ANCHOR = {  # handle -> (x, y, z) selector on the unrotated box
    "top": ("cx", "cy", "top"),
    "east": ("x1", "cy", "zm"),
    "west": ("x0", "cy", "zm"),
    "north": ("cx", "y1", "zm"),
    "south": ("cx", "y0", "zm"),
    "move_x": ("cx", "cy", "zm"),
    "move_y": ("cx", "cy", "zm"),
    "move_z": ("cx", "cy", "zm"),
    "rotate": ("x1", "cy", "top"),
}
_LOCAL_DIRECTION = {  # unit vector a positive delta moves along
    "top": (0.0, 0.0, 1.0),
    "east": (1.0, 0.0, 0.0),
    "west": (-1.0, 0.0, 0.0),
    "north": (0.0, 1.0, 0.0),
    "south": (0.0, -1.0, 0.0),
    "move_x": (1.0, 0.0, 0.0),
    "move_y": (0.0, 1.0, 0.0),
    "move_z": (0.0, 0.0, 1.0),
    # Tangent at the east anchor for a positive (CCW) rotation.
    "rotate": (0.0, 1.0, 0.0),
}
# Handles whose anchor/direction rotate with the node. move_* drags
# translate x_m/y_m/z_m in recipe axes, so they do not.
_ROTATES_WITH_NODE = ("top", "east", "west", "north", "south",
                      "rotate")


def _check_handle(handle: str) -> None:
    if handle not in SCULPT_HANDLES:
        raise ValueError(f"unknown sculpt handle {handle!r} "
                         f"(allowed: {SCULPT_HANDLES})")


def _rotate_xy(x: float, y: float, deg: float,
               pivot: tuple) -> tuple:
    if not deg:
        return x, y
    rad = math.radians(deg)
    cos_r, sin_r = math.cos(rad), math.sin(rad)
    dx, dy = x - pivot[0], y - pivot[1]
    return (pivot[0] + dx * cos_r - dy * sin_r,
            pivot[1] + dx * sin_r + dy * cos_r)


def handle_anchor_m(node: FormNode, handle: str) -> tuple:
    """Recipe-space point where the viewport draws this handle."""
    _check_handle(handle)
    cx, cy = node.x_m + node.w_m / 2.0, node.y_m + node.d_m / 2.0
    sel = {"x0": node.x_m, "x1": node.x_m + node.w_m, "cx": cx,
           "y0": node.y_m, "y1": node.y_m + node.d_m, "cy": cy,
           "zm": node.z_m + node.h_m / 2.0,
           "top": node.z_m + node.h_m}
    sx, sy, sz = _LOCAL_ANCHOR[handle]
    x, y = sel[sx], sel[sy]
    if handle in _ROTATES_WITH_NODE:
        x, y = _rotate_xy(x, y, node.rotation_deg, (cx, cy))
    return (round(x, 6), round(y, 6), round(sel[sz], 6))


def handle_drag_direction(node: FormNode, handle: str) -> tuple:
    """Unit recipe-space vector a positive delta moves along.

    For rotate this is the tangent at the anchor; the delta itself
    is angular (degrees), see drag_delta_from_points.
    """
    _check_handle(handle)
    dx, dy, dz = _LOCAL_DIRECTION[handle]
    if handle in _ROTATES_WITH_NODE and node.rotation_deg:
        dx, dy = _rotate_xy(dx, dy, node.rotation_deg, (0.0, 0.0))
    return (round(dx, 6), round(dy, 6), round(dz, 6))


def _check_point(name: str, point) -> tuple:
    try:
        vals = tuple(point)
    except TypeError:
        raise ValueError(f"{name} must be a 3-sequence, "
                         f"got {point!r}") from None
    if len(vals) != 3 or any(
            isinstance(v, bool) or not isinstance(v, (int, float))
            or not math.isfinite(v) for v in vals):
        raise ValueError(f"{name} must be 3 finite numbers, "
                         f"got {point!r}")
    return tuple(float(v) for v in vals)


def drag_delta_from_points(node: FormNode, handle: str,
                           start_m, current_m) -> float:
    """The delta a viewport drag from start to current means.

    Linear handles project the drag vector onto the handle's drag
    direction (sideways mouse motion does not leak into the delta);
    rotate returns the signed CCW angle about the footprint centre
    in degrees. A rotate drag starting or ending on the pivot has
    no defined angle and is refused by name, never read as zero.
    """
    _check_handle(handle)
    start = _check_point("start_m", start_m)
    current = _check_point("current_m", current_m)
    if handle == "rotate":
        pivot = (node.x_m + node.w_m / 2.0,
                 node.y_m + node.d_m / 2.0)
        a = (start[0] - pivot[0], start[1] - pivot[1])
        b = (current[0] - pivot[0], current[1] - pivot[1])
        if math.hypot(*a) < 1e-9 or math.hypot(*b) < 1e-9:
            raise ValueError(
                f"rotate drag on node {node.id!r} passes through "
                "the footprint centre; angle undefined, drag "
                "refused rather than read as zero")
        cross = a[0] * b[1] - a[1] * b[0]
        dot = a[0] * b[0] + a[1] * b[1]
        return round(math.degrees(math.atan2(cross, dot)), 6)
    direction = handle_drag_direction(node, handle)
    return round(sum((current[i] - start[i]) * direction[i]
                     for i in range(3)), 6)


def sculpt_handle_manifest(recipe: FormRecipe,
                           locked_node_ids=()) -> dict:
    """What the viewport may drag, per node, with current values.

    Increment 121 (WP-6 UE wiring, first step): the form-compile and
    sculpt responses carry this manifest plus the recipe itself, so
    the UE side can present handles for exactly the recipe it just
    compiled instead of guessing node ids. Locked nodes are listed
    with ``locked: true`` -- their handles are shown but a drag is
    refused by name in apply_sculpt_ops, never silently ignored.
    Void (carve) nodes are sculptable like solids (resizing a court
    void is a real design move) and flagged ``is_void`` so the
    viewport can draw them differently. ``min_delta`` on a face
    handle is the most negative drag before the dimension would
    collapse below MIN_DIM_M; it is information for the viewport,
    not a clamp -- apply_sculpt_ops still rejects by name.
    """
    errs = recipe.validate()
    if errs:
        raise ValueError("invalid FormRecipe: " + "; ".join(errs))
    locked = set(locked_node_ids)
    unknown_locked = sorted(locked - {n.id for n in recipe.nodes})
    if unknown_locked:
        raise ValueError(f"locked_node_ids not in recipe: "
                         f"{unknown_locked}")
    nodes = []
    for node in recipe.nodes:
        handles = []
        for handle in SCULPT_HANDLES:
            axis, field_name, unit = HANDLE_AXES[handle]
            anchor = handle_anchor_m(node, handle)
            direction = handle_drag_direction(node, handle)
            entry = {
                "handle": handle,
                "axis": axis,
                "unit": unit,
                "current_value": getattr(node, field_name),
                "frame": ("local" if node.rotation_deg and handle in
                          ("east", "west", "north", "south")
                          else "recipe"),
                # Increment 122: draw/drag geometry, pre-converted
                # for UE so the EdMode never re-derives sign or
                # mirror conventions. anchor is recipe metres;
                # anchor_ue_cm is the same point in UE cm before
                # the actor transform.
                "drag_kind": ("angular" if handle == "rotate"
                              else "linear"),
                "anchor_m": {"x_m": anchor[0], "y_m": anchor[1],
                             "z_m": anchor[2]},
                "anchor_ue_cm": list(to_ue_cm(*anchor)),
                "drag_direction": list(direction),
                "drag_direction_ue": [direction[0], -direction[1],
                                      direction[2]],
            }
            if handle == "rotate":
                entry["pivot_m"] = {
                    "x_m": round(node.x_m + node.w_m / 2.0, 6),
                    "y_m": round(node.y_m + node.d_m / 2.0, 6),
                }
                entry["radius_m"] = round(node.w_m / 2.0, 6)
            if handle in _FACE_DIM_FIELD:
                entry["min_delta"] = round(
                    MIN_DIM_M - getattr(node, _FACE_DIM_FIELD[handle]),
                    6)
            handles.append(entry)
        nodes.append({
            "node_id": node.id,
            "op": node.op,
            "role": node.role,
            "is_void": node.is_void,
            "locked": node.id in locked,
            "bounds_m": {
                "x_m": node.x_m, "y_m": node.y_m, "z_m": node.z_m,
                "w_m": node.w_m, "d_m": node.d_m, "h_m": node.h_m,
                "rotation_deg": node.rotation_deg,
            },
            "handles": handles,
        })
    return {
        "schema": "parti-sculpt-handles-v1",
        "recipe_name": recipe.name,
        "min_dim_m": MIN_DIM_M,
        "locked_node_ids": sorted(locked),
        "nodes": nodes,
        "notes": [
            "locked nodes are listed, not hidden: dragging one is "
            "refused by name and the recipe stays untouched",
            "min_delta is viewport information, not a clamp; a "
            "collapsing drag is rejected by name, never shortened",
            "anchor_m/drag_direction are recipe space (x east, "
            "y north, z up); anchor_ue_cm/drag_direction_ue are "
            "pre-mirrored for UE (y south, cm) before the actor "
            "transform -- the viewport must not convert again",
            "west/south positive deltas move the face outward "
            "along -x/-y; rotate is angular about pivot_m",
        ],
    }


@dataclass(frozen=True)
class SculptOp:
    node_id: str
    handle: str            # one of SCULPT_HANDLES
    delta: float           # metres, or degrees for "rotate"

    def validate(self) -> list[str]:
        errs = []
        if not self.node_id or not self.node_id.strip():
            errs.append("SculptOp.node_id must be non-empty")
        if self.handle not in SCULPT_HANDLES:
            errs.append(f"unknown sculpt handle {self.handle!r} "
                        f"(allowed: {SCULPT_HANDLES})")
        if (isinstance(self.delta, bool)
                or not isinstance(self.delta, (int, float))
                or not math.isfinite(self.delta)):
            errs.append(f"sculpt delta for {self.node_id!r} must be a "
                        "finite number")
        return errs

    def inverse(self) -> "SculptOp":
        return SculptOp(self.node_id, self.handle, -self.delta)


@dataclass
class SculptReceipt:
    status: str                    # "applied" | "rejected" | "noop"
    recipe: FormRecipe             # new recipe, or the untouched input
    applied_ops: list = field(default_factory=list)    # snapped ops
    inverse_ops: list = field(default_factory=list)    # for Ctrl+Z
    changed_node_ids: list = field(default_factory=list)
    locked_preserved: list = field(default_factory=list)
    degradations: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "recipe": self.recipe.to_dict(),
            "applied_ops": [asdict(o) for o in self.applied_ops],
            "inverse_ops": [asdict(o) for o in self.inverse_ops],
            "changed_node_ids": self.changed_node_ids,
            "locked_preserved": self.locked_preserved,
            "degradations": [asdict(d) for d in self.degradations],
            "notes": self.notes,
        }


def _drag(node: FormNode, op: SculptOp) -> FormNode:
    """Apply one face/move/rotate drag in the node's local frame.

    w_m/d_m are pre-rotation dimensions, so east/west/north/south are
    local faces even on a rotated node; the receipt notes that.
    """
    d = op.delta
    if op.handle == "top":
        return replace(node, h_m=node.h_m + d)
    if op.handle == "east":
        return replace(node, w_m=node.w_m + d)
    if op.handle == "west":
        return replace(node, x_m=node.x_m - d, w_m=node.w_m + d)
    if op.handle == "north":
        return replace(node, d_m=node.d_m + d)
    if op.handle == "south":
        return replace(node, y_m=node.y_m - d, d_m=node.d_m + d)
    if op.handle == "move_x":
        return replace(node, x_m=node.x_m + d)
    if op.handle == "move_y":
        return replace(node, y_m=node.y_m + d)
    if op.handle == "move_z":
        return replace(node, z_m=node.z_m + d)
    return replace(node, rotation_deg=node.rotation_deg + d)  # rotate


def apply_sculpt_ops(recipe: FormRecipe, ops: list,
                     locked_node_ids=(), snap_m: float = 0.0
                     ) -> SculptReceipt:
    """Apply a drag batch atomically; never mutate the input recipe.

    Rejection (locked node, unknown node, dimension collapse, invalid
    op) leaves the recipe untouched and names every offending op.
    ``snap_m`` > 0 snaps deltas to that grid (rotate snaps to degrees
    of the same value); a delta snapping to zero is a named noop, not
    a silent swallow.
    """
    errs = recipe.validate()
    if errs:
        raise ValueError("invalid FormRecipe: " + "; ".join(errs))
    if (isinstance(snap_m, bool) or not isinstance(snap_m, (int, float))
            or not math.isfinite(snap_m) or snap_m < 0):
        raise ValueError(f"snap_m must be a finite number >= 0, "
                         f"got {snap_m!r}")
    locked = set(locked_node_ids)
    by_id = {n.id: n for n in recipe.nodes}
    unknown_locked = sorted(locked - set(by_id))
    if unknown_locked:
        raise ValueError(f"locked_node_ids not in recipe: "
                         f"{unknown_locked}")
    if not ops:
        return SculptReceipt(
            status="noop", recipe=copy.deepcopy(recipe),
            locked_preserved=sorted(locked),
            notes=["empty sculpt batch: nothing applied"])

    degs: list[Degradation] = []
    notes: list[str] = []
    snapped: list[SculptOp] = []
    for op in ops:
        op_errs = op.validate()
        if op_errs:
            degs.append(Degradation("invalid_document", op.node_id,
                                    "; ".join(op_errs)))
            continue
        if op.node_id not in by_id:
            degs.append(Degradation(
                "invalid_document", op.node_id,
                f"sculpt target {op.node_id!r} is not a node in recipe "
                f"{recipe.name!r}"))
            continue
        if op.node_id in locked:
            degs.append(Degradation(
                "capability_gap", op.node_id,
                f"node {op.node_id!r} is locked; drag on handle "
                f"{op.handle!r} refused, locked element not overwritten"))
            continue
        delta = op.delta
        if snap_m > 0:
            delta = round(delta / snap_m) * snap_m
            if delta != op.delta:
                notes.append(
                    f"{op.node_id}.{op.handle}: delta {op.delta} "
                    f"snapped to {round(delta, 6)} (snap {snap_m})")
        if delta == 0:
            notes.append(f"{op.node_id}.{op.handle}: delta snapped/"
                         "given as zero; no change")
            continue
        snapped.append(SculptOp(op.node_id, op.handle, delta))

    # Simulate on copies so a collapsing drag rejects the whole batch.
    work = {n.id: n for n in recipe.nodes}
    for op in snapped:
        node = _drag(work[op.node_id], op)
        if min(node.w_m, node.d_m, node.h_m) < MIN_DIM_M:
            degs.append(Degradation(
                "invalid_document", op.node_id,
                f"drag {op.handle} {op.delta:+.3f} would collapse "
                f"node {op.node_id!r} to w={node.w_m:.3f} "
                f"d={node.d_m:.3f} h={node.h_m:.3f} m (min "
                f"{MIN_DIM_M} m); rejected, not clamped"))
        else:
            work[op.node_id] = node
            if node.rotation_deg and op.handle in (
                    "east", "west", "north", "south"):
                notes.append(
                    f"{op.node_id}.{op.handle}: face is in the node's "
                    f"local frame (rotation {node.rotation_deg} deg), "
                    "not world axes")

    if degs:
        return SculptReceipt(
            status="rejected", recipe=copy.deepcopy(recipe),
            locked_preserved=sorted(locked), degradations=degs,
            notes=notes)
    if not snapped:
        return SculptReceipt(
            status="noop", recipe=copy.deepcopy(recipe),
            locked_preserved=sorted(locked), notes=notes)

    new_recipe = replace(
        recipe, nodes=[work[n.id] for n in recipe.nodes])
    # Locked nodes must be bit-identical; verify, do not assume.
    preserved = [nid for nid in sorted(locked)
                 if work[nid] == by_id[nid]]
    if preserved != sorted(locked):  # pragma: no cover - drag guard
        raise AssertionError("locked node changed during sculpt")
    # Limit breaches surface via evaluation, never by clamping the drag.
    eval_degs = evaluate_form_recipe(new_recipe).degradations
    return SculptReceipt(
        status="applied", recipe=new_recipe, applied_ops=snapped,
        inverse_ops=[o.inverse() for o in reversed(snapped)],
        changed_node_ids=sorted({o.node_id for o in snapped}),
        locked_preserved=preserved, degradations=eval_degs,
        notes=notes)


def sculpt_and_compile(recipe: FormRecipe, ops: list,
                       locked_node_ids=(), snap_m: float = 0.0,
                       dna=None, external_asset_mapping=None) -> dict:
    """Drag batch + recompilation receipt (the WP-6 viewport round trip).

    A rejected/noop batch does not recompile and says so; an applied
    batch recompiles through the real form compiler and reports the
    measured time against the roadmap's 1s budget by name if exceeded.
    Increment 161: ``external_asset_mapping`` rides into the
    recompile -- before this, a scene compiled with a declared
    WP-9 mapping silently lost every external asset path on the
    first viewport drag, because the sculpt recompile never
    received the mapping. ``None`` (default) is unchanged.
    """
    receipt = apply_sculpt_ops(recipe, ops, locked_node_ids, snap_m)
    out = receipt.to_dict()
    # Handles for the recipe the caller now holds (new recipe when
    # applied, untouched input when rejected/noop) so the viewport
    # redraws handles from the same response it applies.
    out["sculpt_handles"] = sculpt_handle_manifest(
        receipt.recipe, locked_node_ids)
    if receipt.status != "applied":
        out["scene"] = None
        out["recompile_ms"] = None
        out["notes"] = receipt.notes + [
            f"batch {receipt.status}: scene not recompiled"]
        return out
    start = time.perf_counter()
    scene = compile_form_recipe_hybrid(
        receipt.recipe, dna=dna,
        external_asset_mapping=external_asset_mapping)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    scene_dict = scene.to_dict()
    out["scene"] = scene_dict
    out["recompile_ms"] = round(elapsed_ms, 2)
    out["degradations"] = out["degradations"] + scene_dict["degradations"]
    if elapsed_ms > RECOMPILE_BUDGET_MS:
        out["degradations"].append(asdict(Degradation(
            "capability_gap", recipe.name,
            f"recompile took {elapsed_ms:.0f} ms, over the WP-6 "
            f"{RECOMPILE_BUDGET_MS:.0f} ms viewport budget")))
    return out


# Increment 123 (WP-6 EdMode, third step): mouse drag input contract.
# Increment 122 drew the anchors; this is the interaction the mouse
# handler drives, kept in Python so it is verifiable without UE:
# pick the nearest anchor within an explicit threshold, project the
# mouse ray onto the drag plane, preview the snapped delta (with a
# collapse warning named before release, never a silent clamp), and
# commit exactly one SculptOp on release. Borrowed, critically
# assessed: UE transform-gizmo axis dragging (adopted: the drag plane
# contains the axis and faces the camera as much as the axis allows;
# looking straight down the axis makes the drag undefined and is
# refused by name, not read as zero movement). Live recompile on
# every mouse move is rejected for now: the backend round trip runs
# once on release, the preview is local arithmetic only -- stated,
# not hidden, in the receipt notes.

def _sub(a, b):
    return tuple(a[i] - b[i] for i in range(3))


def _dot(a, b):
    return sum(a[i] * b[i] for i in range(3))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def pick_sculpt_handle(recipe: FormRecipe, point_m,
                       max_distance_m: float,
                       locked_node_ids=()) -> dict:
    """Nearest handle anchor to a recipe-space point, or named none.

    The threshold is the caller's explicit pick radius (the viewport
    derives it from pixels); a point beyond it picks nothing and says
    how far the nearest anchor was -- it never grabs a far handle
    silently. Ties resolve deterministically (recipe node order, then
    SCULPT_HANDLES order) and are named in the receipt. Locked nodes
    are pickable so the refusal can name the lock (increment 121:
    listed, not hidden); ``locked`` rides the receipt.
    """
    errs = recipe.validate()
    if errs:
        raise ValueError("invalid FormRecipe: " + "; ".join(errs))
    point = _check_point("point_m", point_m)
    if (isinstance(max_distance_m, bool)
            or not isinstance(max_distance_m, (int, float))
            or not math.isfinite(max_distance_m)
            or max_distance_m <= 0):
        raise ValueError(f"max_distance_m must be a finite number "
                         f"> 0, got {max_distance_m!r}")
    locked = set(locked_node_ids)
    unknown_locked = sorted(locked - {n.id for n in recipe.nodes})
    if unknown_locked:
        raise ValueError(f"locked_node_ids not in recipe: "
                         f"{unknown_locked}")
    ranked = []
    for node in recipe.nodes:
        for handle in SCULPT_HANDLES:
            anchor = handle_anchor_m(node, handle)
            dist = math.sqrt(_dot(_sub(point, anchor),
                                  _sub(point, anchor)))
            ranked.append((dist, node.id, handle, anchor))
    ranked.sort(key=lambda r: r[0])  # stable: node/handle order ties
    dist, node_id, handle, anchor = ranked[0]
    tied = [f"{r[1]}.{r[2]}" for r in ranked[1:]
            if abs(r[0] - dist) < 1e-9]
    if dist > max_distance_m:
        return {"status": "no_handle_within_threshold",
                "nearest": f"{node_id}.{handle}",
                "nearest_distance_m": round(dist, 6),
                "max_distance_m": max_distance_m,
                "notes": ["nothing picked; nearest anchor named, "
                          "no far handle grabbed silently"]}
    return {"status": "picked", "node_id": node_id, "handle": handle,
            "anchor_m": anchor, "distance_m": round(dist, 6),
            "locked": node_id in locked,
            "tied_with": tied,
            "notes": (["tie broken by recipe node order then "
                       "SCULPT_HANDLES order"] if tied else [])}


# Increment 138 (WP-6 EdMode, fifth step): screen-space pick radius.
# Increment 123 named its own gap: the viewport picked within a fixed
# 60 cm world radius, so zoomed out a press grabbed handles from far
# away on screen and zoomed in it missed anchors under the cursor.
# Gizmo convention (UE transform gizmo, Blender, SketchUp inference)
# is a constant pixel tolerance; adopted critically: the tolerance is
# the caller's explicit pixel radius, converted per anchor at that
# anchor's depth -- 2*depth*tan(vertical_fov/2) is the frustum height
# there, divided by the viewport height in pixels. Perspective only:
# an orthographic viewport has no depth-scaled frustum, so callers
# there must use pick_sculpt_handle's explicit world radius instead
# of this conversion silently pretending. Anchors behind the camera
# are excluded and counted by name, never picked through the camera.

def _check_positive(name, value):
    if (isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value) or value <= 0):
        raise ValueError(f"{name} must be a finite number > 0, "
                         f"got {value!r}")
    return float(value)


def screen_pick_radius_m(pixel_radius, viewport_height_px,
                         vertical_fov_deg, depth_m) -> dict:
    """World radius (m) a pixel pick tolerance means at a depth.

    Receipt echoes every input and the formula; nothing is defaulted
    (no invented FOV or viewport size when the caller lacks them --
    a bad input is refused by name, not replaced with 60 cm).
    """
    px = _check_positive("pixel_radius", pixel_radius)
    if (isinstance(viewport_height_px, bool)
            or not isinstance(viewport_height_px, int)
            or viewport_height_px <= 0):
        raise ValueError("viewport_height_px must be an int > 0, "
                         f"got {viewport_height_px!r}")
    fov = _check_positive("vertical_fov_deg", vertical_fov_deg)
    if fov >= 180.0:
        raise ValueError("vertical_fov_deg must be < 180 for a "
                         f"perspective frustum, got {fov!r}")
    depth = _check_positive("depth_m", depth_m)
    metres_per_pixel = (2.0 * depth * math.tan(math.radians(fov) / 2.0)
                        / viewport_height_px)
    return {"schema": "parti-sculpt-pick-radius-v1",
            "radius_m": round(px * metres_per_pixel, 6),
            "metres_per_pixel": round(metres_per_pixel, 6),
            "pixel_radius": px,
            "viewport_height_px": viewport_height_px,
            "vertical_fov_deg": fov,
            "depth_m": depth,
            "formula": "pixel_radius * 2*depth_m*tan(fov/2) "
                       "/ viewport_height_px",
            "notes": ["perspective frustum at the anchor depth; "
                      "orthographic viewports must use the explicit "
                      "world radius of pick_sculpt_handle instead"]}


def pick_sculpt_handle_by_ray(recipe: FormRecipe, ray_origin_m,
                              ray_direction, pixel_radius,
                              viewport_height_px, vertical_fov_deg,
                              locked_node_ids=()) -> dict:
    """Nearest anchor to a mouse ray within a pixel tolerance.

    This is the pick the viewport actually performs (point-to-ray,
    increment 123 C++), with the radius now screen-space: each
    anchor's perpendicular distance is converted to pixels at its
    own depth, so a far anchor and a near anchor compete in screen
    distance, not world distance. Beyond the tolerance nothing is
    picked and the nearest anchor is named with its pixel distance;
    anchors behind the camera are excluded and counted. Ties break
    deterministically (node order, then SCULPT_HANDLES) and are
    named; locked nodes stay pickable and flagged.
    """
    errs = recipe.validate()
    if errs:
        raise ValueError("invalid FormRecipe: " + "; ".join(errs))
    origin = _check_point("ray_origin_m", ray_origin_m)
    ray = _check_point("ray_direction", ray_direction)
    ray_len = math.sqrt(_dot(ray, ray))
    if ray_len < 1e-12:
        raise ValueError("ray_direction must be non-zero")
    ray = tuple(v / ray_len for v in ray)
    # Validate the screen inputs once, before any anchor arithmetic.
    screen_pick_radius_m(pixel_radius, viewport_height_px,
                         vertical_fov_deg, 1.0)
    locked = set(locked_node_ids)
    unknown_locked = sorted(locked - {n.id for n in recipe.nodes})
    if unknown_locked:
        raise ValueError(f"locked_node_ids not in recipe: "
                         f"{unknown_locked}")
    ranked = []
    behind = 0
    for node in recipe.nodes:
        for handle in SCULPT_HANDLES:
            anchor = handle_anchor_m(node, handle)
            rel = _sub(anchor, origin)
            depth = _dot(rel, ray)
            if depth <= 0:
                behind += 1
                continue
            perp = _sub(rel, tuple(ray[i] * depth for i in range(3)))
            dist_m = math.sqrt(_dot(perp, perp))
            mpp = screen_pick_radius_m(
                1.0, viewport_height_px, vertical_fov_deg,
                depth)["metres_per_pixel"]
            ranked.append((dist_m / mpp, node.id, handle, anchor,
                           dist_m, depth))
    if not ranked:
        return {"status": "no_handle_in_front_of_camera",
                "anchors_behind_camera": behind,
                "pixel_radius": float(pixel_radius),
                "notes": ["every anchor is behind the camera; "
                          "nothing picked through it"]}
    ranked.sort(key=lambda r: r[0])  # stable: node/handle order
    dist_px, node_id, handle, anchor, dist_m, depth = ranked[0]
    tied = [f"{r[1]}.{r[2]}" for r in ranked[1:]
            if abs(r[0] - dist_px) < 1e-9]
    base = {"nearest": f"{node_id}.{handle}",
            "nearest_distance_px": round(dist_px, 6),
            "nearest_distance_m": round(dist_m, 6),
            "nearest_depth_m": round(depth, 6),
            "pixel_radius": float(pixel_radius),
            "anchors_behind_camera": behind}
    if dist_px > float(pixel_radius):
        return {"status": "no_handle_within_threshold", **base,
                "notes": ["nothing picked; nearest anchor named "
                          "with its screen distance, no far handle "
                          "grabbed silently"]}
    return {"status": "picked", "node_id": node_id, "handle": handle,
            "anchor_m": anchor, **base,
            "distance_px": round(dist_px, 6),
            "distance_m": round(dist_m, 6),
            "depth_m": round(depth, 6),
            "locked": node_id in locked,
            "tied_with": tied,
            "notes": (["tie broken by recipe node order then "
                       "SCULPT_HANDLES order"] if tied else [])}


def ray_drag_delta(node: FormNode, handle: str, grab_m,
                   ray_origin_m, ray_direction) -> float:
    """Delta a mouse ray means for this drag, via the drag plane.

    Linear handles: the plane through the grab point containing the
    drag axis, normal as camera-facing as the axis allows (UE gizmo
    convention). Rotate: the horizontal plane through the grab
    point. A ray parallel to its plane (looking straight down the
    axis, or level for rotate) has no defined intersection and is
    refused by name -- the caller keeps the last preview instead of
    the delta snapping to zero or infinity.
    """
    _check_handle(handle)
    grab = _check_point("grab_m", grab_m)
    origin = _check_point("ray_origin_m", ray_origin_m)
    ray = _check_point("ray_direction", ray_direction)
    ray_len = math.sqrt(_dot(ray, ray))
    if ray_len < 1e-12:
        raise ValueError("ray_direction must be non-zero")
    ray = tuple(v / ray_len for v in ray)
    if handle == "rotate":
        normal = (0.0, 0.0, 1.0)
    else:
        axis = handle_drag_direction(node, handle)
        side = _cross(ray, axis)
        if math.sqrt(_dot(side, side)) < 1e-9:
            raise ValueError(
                f"drag ray is parallel to the {handle!r} axis of "
                f"node {node.id!r}; delta undefined looking down "
                "the axis, refused rather than read as zero")
        normal = _cross(axis, side)
        n_len = math.sqrt(_dot(normal, normal))
        normal = tuple(v / n_len for v in normal)
    denom = _dot(ray, normal)
    if abs(denom) < 1e-9:
        raise ValueError(
            f"drag ray is parallel to the {handle!r} drag plane of "
            f"node {node.id!r}; no intersection, delta refused "
            "rather than read as zero")
    t = _dot(_sub(grab, origin), normal) / denom
    hit = tuple(origin[i] + ray[i] * t for i in range(3))
    return drag_delta_from_points(node, handle, grab, hit)


# Increment 132 (WP-6 EdMode, fourth step): drag-time ghost box.
# Increment 123 previews only a number; the architect dragging a
# face needs to see the mass move before release. The ghost is the
# dragged node's box after the exact _drag semantics (reused, never
# re-derived), as 8 corners pre-mirrored to UE cm so the viewport
# draws lines and nothing else. It is deliberately only the node
# box: roofs, facade grammar, openings and kit instances are NOT
# previewed and the receipt says so -- a ghost that looked like the
# recompiled scene would be a false success. No backend call is
# made; release still sends exactly one drag (increment 123).

_GHOST_FIELDS = ("x_m", "y_m", "z_m", "w_m", "d_m", "h_m",
                 "rotation_deg")


def _box_corners_ue_cm(node: FormNode) -> list:
    cx, cy = node.x_m + node.w_m / 2.0, node.y_m + node.d_m / 2.0
    corners = []
    for z in (node.z_m, node.z_m + node.h_m):
        for x, y in ((node.x_m, node.y_m),
                     (node.x_m + node.w_m, node.y_m),
                     (node.x_m + node.w_m, node.y_m + node.d_m),
                     (node.x_m, node.y_m + node.d_m)):
            rx, ry = _rotate_xy(x, y, node.rotation_deg, (cx, cy))
            corners.append([round(v, 6)
                            for v in to_ue_cm(rx, ry, z)])
    return corners


def sculpt_ghost_preview(node: FormNode, handle: str,
                         delta: float) -> dict:
    """Ghost box for a drag delta, without touching the recipe.

    ``status`` is ``ghost_preview``, ``unchanged_zero_delta``, or
    ``would_collapse_named``: a collapsing delta is not clamped and
    its inverted box is not drawn (``drawable`` false, ghost corners
    withheld, original corners still given so the viewport can mark
    the node red) -- release will be rejected by name exactly as
    apply_sculpt_ops already does.
    """
    _check_handle(handle)
    if (isinstance(delta, bool)
            or not isinstance(delta, (int, float))
            or not math.isfinite(delta)):
        raise ValueError(f"ghost delta for {node.id!r}.{handle} "
                         f"must be a finite number, got {delta!r}")
    ghost = _drag(node, SculptOp(node.id, handle, float(delta)))
    would_collapse = min(ghost.w_m, ghost.d_m, ghost.h_m) < MIN_DIM_M
    if would_collapse:
        status = "would_collapse_named"
    elif delta == 0:
        status = "unchanged_zero_delta"
    else:
        status = "ghost_preview"
    notes = [
        "ghost is the dragged node box only: roofs, facade "
        "grammar, openings and kit instances are not previewed, "
        "and no backend call was made",
        "release still sends exactly one drag; the recompiled "
        "scene may differ from the ghost where other nodes or "
        "grammar react",
    ]
    if would_collapse:
        notes.append(
            f"delta {delta:+.3f} would collapse {node.id!r} to "
            f"w={ghost.w_m:.3f} d={ghost.d_m:.3f} h={ghost.h_m:.3f} "
            f"m (min {MIN_DIM_M} m); ghost not drawn, not clamped")
    return {
        "schema": "parti-sculpt-ghost-v1",
        "status": status,
        "node_id": node.id,
        "handle": handle,
        "delta": round(float(delta), 6),
        "unit": HANDLE_AXES[handle][2],
        "is_void": node.is_void,
        "drawable": not would_collapse,
        "would_collapse": would_collapse,
        "changed_fields": [f for f in _GHOST_FIELDS
                           if getattr(ghost, f) != getattr(node, f)],
        "ghost_bounds_m": {f: round(getattr(ghost, f), 6)
                           for f in _GHOST_FIELDS},
        "original_corners_ue_cm": _box_corners_ue_cm(node),
        "ghost_corners_ue_cm": ([] if would_collapse
                                else _box_corners_ue_cm(ghost)),
        "notes": notes,
    }


# Increment 141 (WP-6): live-recompile throttle contract. Dragging
# currently recompiles once on release (ghost box only during the
# drag, increment 132). Recompiling on every mouse move would flood
# the backend round trip; never recompiling until release leaves the
# architect dragging a box, not a building. This throttle is the
# verifiable decision half: the caller offers each preview delta with
# its own monotonic timestamp (no clock is invented here) and gets a
# named due/suppressed receipt. Borrowed, critically assessed:
# leading+trailing throttle from UI event handling (adopted: first
# move due immediately, moves inside the interval suppressed by name,
# finish() always dues the final position so the last delta is never
# lost to throttling); debounce (rejected: it would show nothing
# until the hand stops, which is release-only with extra steps).
# The throttle sends nothing itself: a due receipt only says the
# caller may send one recompile for delta_since_last_due (the
# increment since the last due delta -- sending the absolute delta
# again would double-apply). A caller that sent live increments and
# then cancels must apply the named inverse; commit still returns
# the total op, with the already-due part named so it is not resent.
# UE wiring (async send + scene swap + undo coalescing) is not done
# here and is named as pending, not implied.


def _check_finite_number(name, value):
    if (isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)):
        raise ValueError(f"{name} must be a finite number, "
                         f"got {value!r}")
    return float(value)


class LiveRecompileThrottle:
    """Decide, by name, when a drag preview may recompile live."""

    def __init__(self, min_interval_ms, min_delta_change=0.0):
        self.min_interval_ms = _check_finite_number(
            "min_interval_ms", min_interval_ms)
        if self.min_interval_ms <= 0:
            raise ValueError("min_interval_ms must be > 0, got "
                             f"{min_interval_ms!r}; a zero interval "
                             "is unthrottled recompilation, say so "
                             "by not using a throttle")
        self.min_delta_change = _check_finite_number(
            "min_delta_change", min_delta_change)
        if self.min_delta_change < 0:
            raise ValueError("min_delta_change must be >= 0, got "
                             f"{min_delta_change!r}")
        self._last_now_ms = None
        self._last_due_at_ms = None
        self._last_due_delta = 0.0  # drag baseline: nothing sent
        self._finished = False
        self.offered = 0
        self.due_count = 0
        self.suppressed_count = 0

    def _check_now(self, now_ms):
        now = _check_finite_number("now_ms", now_ms)
        if self._last_now_ms is not None and now < self._last_now_ms:
            raise ValueError(
                f"now_ms went backwards ({now} < "
                f"{self._last_now_ms}); timestamps must be "
                "monotonic, a wall clock that jumps cannot drive "
                "the throttle")
        self._last_now_ms = now
        return now

    def _receipt(self, status, due, now, delta, notes,
                 next_due_at_ms=None):
        return {
            "schema": "parti-live-recompile-throttle-v1",
            "status": status,
            "due": due,
            "now_ms": now,
            "delta": round(delta, 6),
            "delta_since_last_due": round(
                delta - self._last_due_delta, 6),
            "last_due_delta": round(self._last_due_delta, 6),
            "min_interval_ms": self.min_interval_ms,
            "min_delta_change": self.min_delta_change,
            "next_due_at_ms": next_due_at_ms,
            "offered": self.offered,
            "due_count": self.due_count,
            "suppressed_count": self.suppressed_count,
            "notes": notes + [
                "throttle decision only: nothing was sent or "
                "recompiled by this receipt; a due caller sends "
                "delta_since_last_due, never the absolute delta "
                "again (that would double-apply)"],
        }

    def offer(self, now_ms, delta, would_collapse=False) -> dict:
        if self._finished:
            raise ValueError("cannot offer to a finished "
                             "LiveRecompileThrottle; one throttle "
                             "per drag")
        now = self._check_now(now_ms)
        delta = _check_finite_number("delta", delta)
        self.offered += 1
        if would_collapse:
            self.suppressed_count += 1
            return self._receipt(
                "suppressed_would_collapse", False, now, delta,
                ["delta would collapse the node; no live "
                 "recompile is due for a position release will "
                 "reject by name, not clamp"])
        if abs(delta - self._last_due_delta) <= \
                self.min_delta_change:
            self.suppressed_count += 1
            return self._receipt(
                "suppressed_unchanged_delta", False, now, delta,
                [f"delta {round(delta, 6)} is within "
                 f"min_delta_change {self.min_delta_change} of "
                 f"the last due delta "
                 f"{round(self._last_due_delta, 6)}; small moves "
                 "accumulate against the last due delta and "
                 "finish() still dues the final position"])
        if (self._last_due_at_ms is not None
                and now - self._last_due_at_ms
                < self.min_interval_ms):
            self.suppressed_count += 1
            return self._receipt(
                "suppressed_interval", False, now, delta,
                [f"last live recompile was due at "
                 f"{self._last_due_at_ms} ms; next due at "
                 f"{self._last_due_at_ms + self.min_interval_ms} "
                 "ms, the ghost box carries the drag meanwhile"],
                next_due_at_ms=(self._last_due_at_ms
                                + self.min_interval_ms))
        self._last_due_at_ms = now
        receipt = self._receipt(
            "due", True, now, delta,
            ["live recompile due for delta_since_last_due"])
        self._last_due_delta = delta
        self.due_count += 1
        receipt["due_count"] = self.due_count
        receipt["last_due_delta"] = round(delta, 6)
        return receipt

    def finish(self, now_ms, delta, would_collapse=False) -> dict:
        """Trailing edge: the final position is never throttled away."""
        if self._finished:
            raise ValueError("LiveRecompileThrottle already "
                             "finished; one throttle per drag")
        now = self._check_now(now_ms)
        delta = _check_finite_number("delta", delta)
        self._finished = True
        if would_collapse:
            self.suppressed_count += 1
            return self._receipt(
                "suppressed_would_collapse", False, now, delta,
                ["final delta would collapse the node; release "
                 "rejects by name, no final recompile due"])
        if delta == self._last_due_delta:
            return self._receipt(
                "not_needed_already_due", False, now, delta,
                ["final delta already went due live; nothing "
                 "left to send"])
        receipt = self._receipt(
            "due_final", True, now, delta,
            ["trailing edge: final position dues regardless of "
             "interval and min_delta_change, so throttling never "
             "loses the last delta"])
        self._last_due_delta = delta
        self._last_due_at_ms = now
        self.due_count += 1
        receipt["due_count"] = self.due_count
        receipt["last_due_delta"] = round(delta, 6)
        return receipt

    def cancel(self) -> dict:
        """Name the inverse a live-sending caller owes on cancel."""
        if self._finished:
            raise ValueError("LiveRecompileThrottle already "
                             "finished; one throttle per drag")
        self._finished = True
        inverse = round(-self._last_due_delta, 6)
        return {
            "schema": "parti-live-recompile-throttle-v1",
            "status": "cancelled",
            "due": False,
            "live_delta_already_due": round(self._last_due_delta, 6),
            "inverse_delta_needed": inverse,
            "offered": self.offered,
            "due_count": self.due_count,
            "suppressed_count": self.suppressed_count,
            "notes": [
                "the throttle sent nothing itself; a caller that "
                "actually sent the due live increments must apply "
                f"inverse_delta_needed {inverse} to restore the "
                "pre-drag recipe, a caller that sent nothing "
                "owes nothing"],
        }


class SculptDrag:
    """One viewport drag: grab -> preview(s) -> commit or cancel.

    A locked node refuses at grab time by name (status
    ``refused_locked``); previews never mutate the recipe and name a
    would-collapse delta before release; commit returns the single
    SculptOp for apply_sculpt_ops/sculpt_and_compile, or a named
    noop when the snapped delta is zero. Updating or committing a
    finished drag raises by name instead of reusing stale state.
    """

    def __init__(self, recipe: FormRecipe, node_id: str,
                 handle: str, grab_m, locked_node_ids=(),
                 snap_m: float = 0.0, live_throttle=None):
        errs = recipe.validate()
        if errs:
            raise ValueError("invalid FormRecipe: " + "; ".join(errs))
        _check_handle(handle)
        by_id = {n.id: n for n in recipe.nodes}
        if node_id not in by_id:
            raise ValueError(f"sculpt target {node_id!r} is not a "
                             f"node in recipe {recipe.name!r}")
        if (isinstance(snap_m, bool)
                or not isinstance(snap_m, (int, float))
                or not math.isfinite(snap_m) or snap_m < 0):
            raise ValueError(f"snap_m must be a finite number >= 0, "
                             f"got {snap_m!r}")
        self.node = by_id[node_id]
        self.handle = handle
        self.grab_m = _check_point("grab_m", grab_m)
        self.snap_m = float(snap_m)
        self.locked = node_id in set(locked_node_ids)
        self.status = "refused_locked" if self.locked else "dragging"
        self._raw_delta = 0.0
        self._finished = self.locked
        # Increment 141: optional LiveRecompileThrottle; None keeps
        # the release-only behaviour and its receipt wording.
        self.live_throttle = live_throttle

    def _require_active(self, verb: str) -> None:
        if self._finished:
            raise ValueError(
                f"cannot {verb} drag on {self.node.id!r}."
                f"{self.handle}: drag already finished "
                f"(status {self.status!r})")

    def _snapped(self, raw: float) -> float:
        if self.snap_m > 0:
            return round(round(raw / self.snap_m) * self.snap_m, 6)
        return round(raw, 6)

    def preview(self, ray_origin_m, ray_direction,
                now_ms=None) -> dict:
        """Preview dict for the current mouse ray; recipe untouched."""
        self._require_active("preview")
        self._raw_delta = ray_drag_delta(
            self.node, self.handle, self.grab_m,
            ray_origin_m, ray_direction)
        delta = self._snapped(self._raw_delta)
        if self.live_throttle is not None and now_ms is None:
            raise ValueError(
                "preview with a live_throttle needs now_ms (the "
                "caller's monotonic timestamp); the throttle "
                "invents no clock")
        notes = (["preview with live-recompile throttle: see "
                  "live_recompile receipt"]
                 if self.live_throttle is not None
                 else ["preview only: no recompile until release"])
        if delta != round(self._raw_delta, 6):
            notes.append(f"delta {round(self._raw_delta, 6)} "
                         f"snapped to {delta} (snap {self.snap_m})")
        would_collapse = False
        if self.handle in _FACE_DIM_FIELD:
            dim = getattr(self.node, _FACE_DIM_FIELD[self.handle])
            would_collapse = dim + delta < MIN_DIM_M
            if would_collapse:
                notes.append(
                    f"delta {delta:+.3f} would collapse "
                    f"{self.node.id!r} below {MIN_DIM_M} m; release "
                    "will be rejected by name, not clamped")
        return {"status": "dragging", "node_id": self.node.id,
                "handle": self.handle,
                "raw_delta": round(self._raw_delta, 6),
                "delta": delta,
                "unit": HANDLE_AXES[self.handle][2],
                "would_collapse": would_collapse,
                # Increment 132: the ghost box the viewport draws
                # locally during the drag (node box only, named).
                "ghost": sculpt_ghost_preview(
                    self.node, self.handle, delta),
                "live_recompile": (
                    self.live_throttle.offer(
                        now_ms, delta, would_collapse)
                    if self.live_throttle is not None else None),
                "notes": notes}

    def commit(self, now_ms=None) -> dict:
        """Finish the drag: one SculptOp, or a named noop."""
        self._require_active("commit")
        if self.live_throttle is not None and now_ms is None:
            raise ValueError(
                "commit with a live_throttle needs now_ms for "
                "the trailing-edge receipt")
        self._finished = True
        delta = self._snapped(self._raw_delta)
        live_final = (self.live_throttle.finish(
            now_ms, delta,
            would_collapse=(
                self.handle in _FACE_DIM_FIELD
                and getattr(self.node,
                            _FACE_DIM_FIELD[self.handle]) + delta
                < MIN_DIM_M))
            if self.live_throttle is not None else None)
        if delta == 0:
            self.status = "noop"
            return {"status": "noop", "op": None,
                    "live_recompile_final": live_final,
                    "notes": [f"{self.node.id}.{self.handle}: "
                              "drag ended at zero delta; nothing "
                              "sent to the backend"]}
        self.status = "committed"
        notes = ["one op for apply_sculpt_ops / "
                 "sculpt_and_compile; inverse comes back "
                 "in the sculpt receipt"]
        if live_final is not None:
            notes.append(
                "op delta is the drag total; a caller that sent "
                "live increments must send only "
                "live_recompile_final.delta_since_last_due, "
                "resending the total would double-apply")
        return {"status": "committed",
                "op": SculptOp(self.node.id, self.handle, delta),
                "live_recompile_final": live_final,
                "notes": notes}

    def cancel(self) -> dict:
        self._require_active("cancel")
        self._finished = True
        self.status = "cancelled"
        return {"status": "cancelled", "op": None,
                "live_recompile_cancel": (
                    self.live_throttle.cancel()
                    if self.live_throttle is not None else None),
                "notes": [f"drag on {self.node.id}.{self.handle} "
                          "cancelled; recipe untouched"]}


class SculptSession:
    """Undo/redo stack semantics for a sculpting session (Ctrl+Z/Y).

    Versions are monotonic and never reused; a fresh drag after undo
    clears the redo stack and the receipt notes that it did. Empty
    undo/redo are named noops, not exceptions and not silent.

    Increment 145 (the undo-coalescing half named as unbuilt in
    increment 141): live-recompile increments sent during one drag
    must not each become an undo step, or Ctrl+Z would walk through
    intermediate drag states. ``apply(..., coalesce_key=<drag id>)``
    merges consecutive applied batches carrying the same key into
    the undo step the first of them opened; the receipt names the
    merge. A different key, a keyless apply, undo, or redo breaks
    the chain by name in the next receipt; a rejected/noop batch
    does not (a would-collapse live increment mid-drag must not
    split the drag's undo step). Coalescing never merges across an
    undo boundary: reusing a key after undo opens a fresh step.
    """

    def __init__(self, recipe: FormRecipe, locked_node_ids=()):
        errs = recipe.validate()
        if errs:
            raise ValueError("invalid FormRecipe: " + "; ".join(errs))
        self.recipe = copy.deepcopy(recipe)
        self.locked_node_ids = tuple(locked_node_ids)
        self.version = 0
        self._undo: list[FormRecipe] = []
        self._redo: list[FormRecipe] = []
        self._coalesce_key = None

    @property
    def undo_depth(self) -> int:
        return len(self._undo)

    @property
    def redo_depth(self) -> int:
        return len(self._redo)

    def apply(self, ops: list, snap_m: float = 0.0,
              coalesce_key=None) -> SculptReceipt:
        if coalesce_key is not None and (
                not isinstance(coalesce_key, str)
                or not coalesce_key.strip()):
            raise ValueError(
                "coalesce_key must be a non-empty string naming "
                f"the drag, or None; got {coalesce_key!r}")
        receipt = apply_sculpt_ops(self.recipe, ops,
                                   self.locked_node_ids, snap_m)
        if receipt.status == "applied":
            if (coalesce_key is not None
                    and coalesce_key == self._coalesce_key):
                receipt.notes.append(
                    f"coalesced into the open undo step for drag "
                    f"{coalesce_key!r}: one Ctrl+Z returns to "
                    "before the drag, intermediate live states "
                    "are not separate undo steps")
            else:
                self._undo.append(self.recipe)
                if coalesce_key is not None:
                    receipt.notes.append(
                        f"opens a new undo step for drag "
                        f"{coalesce_key!r}; later live increments "
                        "with the same coalesce_key merge into it")
            self._coalesce_key = coalesce_key
            if self._redo:
                receipt.notes.append(
                    f"redo stack cleared ({len(self._redo)} step(s) "
                    "discarded by new drag)")
                self._redo = []
            self.recipe = receipt.recipe
            self.version += 1
        elif coalesce_key is not None:
            receipt.notes.append(
                f"{receipt.status} batch does not break the "
                f"coalescing chain for drag {coalesce_key!r}")
        return receipt

    def undo(self) -> dict:
        if not self._undo:
            return {"status": "noop", "version": self.version,
                    "recipe": self.recipe.to_dict(),
                    "notes": ["nothing to undo"]}
        self._redo.append(self.recipe)
        self._coalesce_key = None
        self.recipe = self._undo.pop()
        self.version += 1
        return {"status": "undone", "version": self.version,
                "recipe": self.recipe.to_dict(), "notes": []}

    def redo(self) -> dict:
        if not self._redo:
            return {"status": "noop", "version": self.version,
                    "recipe": self.recipe.to_dict(),
                    "notes": ["nothing to redo"]}
        self._undo.append(self.recipe)
        self._coalesce_key = None
        self.recipe = self._redo.pop()
        self.version += 1
        return {"status": "redone", "version": self.version,
                "recipe": self.recipe.to_dict(), "notes": []}


# Increment 146 (WP-6): async send + scene-swap contract, the last
# named remainder from increment 141 (throttle decides *when* a live
# increment may go; 145 merged its undo step; nothing yet said what
# happens when the recompile round trip is slower than the hand).
# Failure modes this pins by name, none of them silent:
# - a second due increment while one is in flight must not launch a
#   parallel request whose response could land after a newer scene
#   (stale scene overwriting fresh geometry); it queues as pending,
#   and pending increments *accumulate* -- replacing the pending
#   delta with the newest one would silently lose the middle of the
#   drag, because these are increments, not absolute positions.
# - a response that is not the in-flight sequence (duplicate, late,
#   or from a cancelled drag) never swaps the scene; it is named
#   discarded, with the reason.
# - a rejected/failed response keeps the current scene by name and
#   still promotes the pending increment, naming that the rejected
#   delta was not applied so the drag total diverges from the hand.
# - cancel does not pretend the in-flight request never happened:
#   the backend may already have applied it, so the inverse owed
#   grows by name when its response arrives applied.
# Borrowed, critically assessed: latest-wins request coalescing from
# UI search-as-you-type (adapted: single in flight + accumulated
# pending; rejected in its usual form, where pending replaces --
# correct for absolute queries, lossy for delta increments);
# sequence-number stale-response rejection from network protocols
# (adopted). The gate sends nothing and swaps nothing itself: a
# receipt says send_now / swap_scene, the UE caller does both, and
# that wiring plus real-machine feel stay named pending.


class LiveSceneSwapGate:
    """One in-flight live recompile; pending deltas accumulate."""

    def __init__(self, drag_id: str):
        if not isinstance(drag_id, str) or not drag_id.strip():
            raise ValueError(
                "drag_id must be a non-empty string naming the "
                f"drag (it is also the undo coalesce_key), got "
                f"{drag_id!r}")
        self.drag_id = drag_id
        self._next_seq = 1
        self._in_flight = None  # (seq, delta)
        self._pending_delta = 0.0
        self._pending_count = 0
        self._cancelled = False
        self._cancelled_seq = None
        self.applied_scene_seq = None
        self.applied_delta_total = 0.0
        self.inverse_owed = 0.0
        self.submitted = 0
        self.coalesced_pending = 0
        self.discarded_responses = 0

    def _receipt(self, status, notes, **extra):
        out = {
            "schema": "parti-live-scene-swap-v1",
            "status": status,
            "drag_id": self.drag_id,
            "in_flight_seq": (self._in_flight[0]
                              if self._in_flight else None),
            "pending_delta": round(self._pending_delta, 6),
            "pending_count": self._pending_count,
            "applied_scene_seq": self.applied_scene_seq,
            "applied_delta_total": round(
                self.applied_delta_total, 6),
            "inverse_owed": round(self.inverse_owed, 6),
            "submitted": self.submitted,
            "coalesced_pending": self.coalesced_pending,
            "discarded_responses": self.discarded_responses,
            "notes": notes + [
                "gate decision only: nothing was sent or swapped "
                "by this receipt; send_now/swap_scene are the UE "
                "caller's to perform, wiring not yet in the "
                "viewport"],
        }
        out.update(extra)
        return out

    def submit(self, delta) -> dict:
        """Offer one due live increment (delta_since_last_due)."""
        if self._cancelled:
            raise ValueError(
                f"cannot submit to cancelled gate for drag "
                f"{self.drag_id!r}; one gate per drag")
        delta = _check_finite_number("delta", delta)
        if delta == 0:
            return self._receipt(
                "noop_zero_delta_not_sent",
                ["zero increment is not sent and does not queue"],
                send_now=None)
        self.submitted += 1
        if self._in_flight is not None:
            self._pending_delta = round(
                self._pending_delta + delta, 6)
            self._pending_count += 1
            if self._pending_count > 1:
                self.coalesced_pending += 1
            return self._receipt(
                "queued_pending_accumulated",
                [f"seq {self._in_flight[0]} still in flight; "
                 "increment queued and accumulated into "
                 f"pending_delta {round(self._pending_delta, 6)} "
                 "(increments accumulate, never replace -- "
                 "replacing would lose the middle of the drag); "
                 "no parallel request is launched, so no stale "
                 "scene can land after a newer one"],
                send_now=None)
        seq = self._next_seq
        self._next_seq += 1
        self._in_flight = (seq, delta)
        return self._receipt(
            "send_now",
            [f"send increment {round(delta, 6)} as seq {seq} "
             f"with coalesce_key {self.drag_id!r}"],
            send_now={"seq": seq, "delta": round(delta, 6),
                      "coalesce_key": self.drag_id})

    def _promote_pending(self):
        """Return send_now for accumulated pending, or None."""
        if self._pending_count == 0 or self._pending_delta == 0:
            if self._pending_count:
                note = ("pending increments accumulated to zero; "
                        "nothing left to send, named not dropped "
                        "silently")
            else:
                note = None
            self._pending_delta = 0.0
            self._pending_count = 0
            return None, note
        seq = self._next_seq
        self._next_seq += 1
        delta = self._pending_delta
        count = self._pending_count
        self._in_flight = (seq, delta)
        self._pending_delta = 0.0
        self._pending_count = 0
        return ({"seq": seq, "delta": round(delta, 6),
                 "coalesce_key": self.drag_id},
                f"{count} pending increment(s) promoted as one "
                f"send, seq {seq}, accumulated delta "
                f"{round(delta, 6)}")

    def complete(self, seq, outcome: str) -> dict:
        """Record a backend response; only in-flight may swap."""
        if (isinstance(seq, bool) or not isinstance(seq, int)
                or seq < 1):
            raise ValueError(f"seq must be a positive int, got "
                             f"{seq!r}")
        if outcome not in ("applied", "rejected", "failed"):
            raise ValueError(
                "outcome must be applied/rejected/failed, got "
                f"{outcome!r}; an unclassified response cannot "
                "swap the scene")
        if seq == self._cancelled_seq:
            self.discarded_responses += 1
            notes = [f"response for cancelled seq {seq} "
                     "discarded by name; scene not swapped"]
            if outcome == "applied":
                delta = self._cancelled_delta
                self.inverse_owed = round(
                    self.inverse_owed - delta, 6)
                notes.append(
                    f"backend had already applied {round(delta, 6)}"
                    " before the cancel landed; discarding the "
                    "response does not undo it, inverse_owed "
                    f"grows to {round(self.inverse_owed, 6)}")
            self._cancelled_seq = None
            return self._receipt("discarded_cancelled_response",
                                 notes, swap_scene=False,
                                 send_now=None)
        if self._in_flight is None or seq != self._in_flight[0]:
            self.discarded_responses += 1
            return self._receipt(
                "discarded_stale_response",
                [f"response seq {seq} is not the in-flight seq "
                 f"({self._in_flight[0] if self._in_flight else None}"
                 "); duplicate/late responses never swap the "
                 "scene over newer geometry"],
                swap_scene=False, send_now=None)
        _, delta = self._in_flight
        self._in_flight = None
        notes = []
        if outcome == "applied":
            self.applied_scene_seq = seq
            self.applied_delta_total = round(
                self.applied_delta_total + delta, 6)
            status = "swap_scene"
            notes.append(
                f"seq {seq} applied; swap the viewport scene to "
                "this response (applied seqs strictly increase, "
                "a stale scene cannot overwrite it)")
        else:
            status = f"scene_kept_{outcome}"
            notes.append(
                f"seq {seq} {outcome}; current scene kept by "
                f"name, increment {round(delta, 6)} was not "
                "applied, so the applied total diverges from "
                "the hand by that amount until a later "
                "increment covers it")
        send_now, promote_note = self._promote_pending()
        if promote_note:
            notes.append(promote_note)
        return self._receipt(status, notes,
                             swap_scene=(outcome == "applied"),
                             send_now=send_now)

    def cancel(self) -> dict:
        """Cancel the drag; name what is still owed, honestly."""
        if self._cancelled:
            raise ValueError(
                f"gate for drag {self.drag_id!r} already "
                "cancelled; one gate per drag")
        self._cancelled = True
        notes = []
        if self._pending_count:
            notes.append(
                f"{self._pending_count} pending increment(s) "
                f"totalling {round(self._pending_delta, 6)} "
                "dropped unsent by name")
            self._pending_delta = 0.0
            self._pending_count = 0
        if self._in_flight is not None:
            self._cancelled_seq, self._cancelled_delta = \
                self._in_flight
            self._in_flight = None
            notes.append(
                f"seq {self._cancelled_seq} is still in flight; "
                "its outcome is unknown at cancel time -- if "
                "the backend applied it, complete() will grow "
                "inverse_owed by name when the response arrives")
        self.inverse_owed = round(-self.applied_delta_total, 6) \
            if self.applied_delta_total else self.inverse_owed
        if self.applied_delta_total:
            notes.append(
                f"already-swapped increments total "
                f"{round(self.applied_delta_total, 6)}; caller "
                f"owes inverse {round(self.inverse_owed, 6)} "
                "(or one undo of the coalesced step) to restore "
                "the pre-drag recipe")
        if not notes:
            notes.append("nothing sent, nothing owed")
        return self._receipt("cancelled", notes, swap_scene=False,
                             send_now=None)


# Increment 147: compose throttle (141) + scene-swap gate (146) into
# one live-drag pipeline, because separately they keep two ledgers
# that diverge exactly when it matters:
# - The throttle advances last_due_delta when an increment goes due;
#   if the backend then rejects/fails it, the gate keeps the scene
#   and names the divergence, but nothing re-covers the lost amount:
#   the next due increment is delta_since_last_due, so the hand's
#   final position is silently never reached. The pipeline derives
#   the lost amount from one invariant and, at finish, submits it as
#   a named divergence_correction so the absolute final position --
#   not just the surviving increments -- is what gets applied. If
#   the correction itself is rejected (e.g. it really would
#   collapse), the loss reappears by name; it is never absorbed.
# - On cancel both halves name an inverse: the throttle's is
#   due-based (an upper bound: due is not applied), the gate's is
#   applied-based (what actually swapped). Adding them would
#   double-count the same drag. The pipeline reports the gate's as
#   the single inverse_owed and the throttle's only as a named
#   upper bound not to add.
# - finish() is not "drag complete" while a response is still in
#   flight or pending: the receipt says awaiting_responses until
#   the gate drains, so a caller cannot tear down the drag (or
#   start the next one on a stale recipe) on a trailing-edge due.
# Borrowed, critically assessed: end-to-end reconciliation against
# an absolute target from accounting/ledger practice (adopted as
# the invariant below); retry-with-backoff for the failed case
# (rejected here: a rejected sculpt increment is a semantic refusal
# that retrying verbatim cannot fix, and a failed one is re-covered
# once, by name, at finish -- unbounded retry during a drag would
# fight the hand). The pipeline still sends and swaps nothing
# itself; UE wiring and real-machine feel stay named pending.


class LiveDragPipeline:
    """Throttle + gate with one reconciled ledger per drag.

    Invariant at every receipt:
        hand_delta == applied_delta_total + in_flight_delta
                      + pending_delta + uncommitted_delta
    where uncommitted splits into throttle remainder (hand minus
    last due, not yet offered to the gate) and lost_delta (due but
    rejected/failed, not yet re-covered). All three are reported,
    never merged into one unexplained gap.
    """

    def __init__(self, drag_id: str, min_interval_ms,
                 min_delta_change=0.0):
        self.throttle = LiveRecompileThrottle(
            min_interval_ms, min_delta_change)
        self.gate = LiveSceneSwapGate(drag_id)
        self.drag_id = self.gate.drag_id
        self._hand_delta = 0.0
        self._last_due_delta = 0.0
        self._sent = {}  # seq -> delta, for in-flight accounting
        self._finished = False
        self._cancelled = False
        self.corrections_submitted = 0

    def _ledger(self):
        in_flight = sum(self._sent.values())
        pending = self.gate._pending_delta
        applied = self.gate.applied_delta_total
        uncommitted = round(
            self._hand_delta - applied - in_flight - pending, 6)
        remainder = round(self._hand_delta
                          - self._last_due_delta, 6)
        lost = round(uncommitted - remainder, 6)
        return {
            "hand_delta": round(self._hand_delta, 6),
            "applied_delta_total": round(applied, 6),
            "in_flight_delta": round(in_flight, 6),
            "pending_delta": round(pending, 6),
            "uncommitted_delta": uncommitted,
            "throttle_remainder": remainder,
            "lost_delta": lost,
        }

    def _receipt(self, status, notes, throttle=None, gate=None,
                 send_now=None, **extra):
        out = {
            "schema": "parti-live-drag-pipeline-v1",
            "status": status,
            "drag_id": self.drag_id,
            "ledger": self._ledger(),
            "corrections_submitted": self.corrections_submitted,
            "send_now": send_now,
            "throttle": throttle,
            "gate": gate,
            "notes": notes + [
                "pipeline decision only: nothing was sent or "
                "swapped by this receipt; send_now/swap_scene "
                "are the UE caller's to perform, wiring not yet "
                "in the viewport"],
        }
        out.update(extra)
        return out

    def _submit(self, delta):
        """Gate-submit one due increment; track its seq delta."""
        receipt = self.gate.submit(delta)
        send_now = receipt["send_now"]
        if send_now is not None:
            self._sent[send_now["seq"]] = send_now["delta"]
        return receipt, send_now

    def offer(self, now_ms, delta, would_collapse=False) -> dict:
        if self._cancelled:
            raise ValueError(
                f"cannot offer to cancelled pipeline for drag "
                f"{self.drag_id!r}; one pipeline per drag")
        if self._finished:
            raise ValueError(
                f"cannot offer after finish for drag "
                f"{self.drag_id!r}; one pipeline per drag")
        t = self.throttle.offer(now_ms, delta, would_collapse)
        self._hand_delta = t["delta"]
        self._last_due_delta = t["last_due_delta"]
        if not t["due"]:
            return self._receipt(
                "suppressed_named",
                [f"throttle suppressed this offer "
                 f"({t['status']}); ghost box carries the drag, "
                 "nothing queued to the gate"],
                throttle=t)
        g, send_now = self._submit(t["delta_since_last_due"])
        return self._receipt(
            "due_submitted" if send_now else "due_queued_pending",
            [f"due increment {t['delta_since_last_due']} "
             f"submitted to the gate ({g['status']}) with "
             f"coalesce_key {self.drag_id!r}"],
            throttle=t, gate=g, send_now=send_now)

    def complete(self, seq, outcome: str) -> dict:
        g = self.gate.complete(seq, outcome)
        # The gate status is the authority: only a consumed
        # in-flight seq leaves the sent ledger. A discarded
        # duplicate/late response must not double-count a loss.
        if g["status"] in ("swap_scene", "scene_kept_rejected",
                           "scene_kept_failed"):
            self._sent.pop(seq, None)
        send_now = g["send_now"]
        if send_now is not None:
            self._sent[send_now["seq"]] = send_now["delta"]
        notes = [f"gate: {g['status']}"]
        ledger = self._ledger()
        if g["status"] in ("scene_kept_rejected",
                           "scene_kept_failed"):
            notes.append(
                f"lost_delta is now {ledger['lost_delta']}: due "
                "but not applied; finish() re-covers it as a "
                "named divergence_correction, it is not absorbed "
                "into the next due increment")
        drained = (not self._sent
                   and self.gate._pending_count == 0)
        if self._finished and drained:
            notes.append(
                "gate drained after finish; applied total "
                f"{ledger['applied_delta_total']} vs hand "
                f"{ledger['hand_delta']}"
                + (" -- final position reached"
                   if ledger["lost_delta"] == 0
                   else f" -- lost_delta {ledger['lost_delta']} "
                        "remains named, final position NOT "
                        "reached"))
        return self._receipt(
            g["status"], notes, gate=g, send_now=send_now,
            swap_scene=g["swap_scene"], drained=drained,
            inverse_owed=g["inverse_owed"])

    def finish(self, now_ms, delta, would_collapse=False) -> dict:
        if self._cancelled:
            raise ValueError(
                f"cannot finish cancelled pipeline for drag "
                f"{self.drag_id!r}")
        t = self.throttle.finish(now_ms, delta, would_collapse)
        self._finished = True
        self._hand_delta = t["delta"]
        self._last_due_delta = t["last_due_delta"]
        notes = []
        gate_receipts = []
        send_now = None
        if t["due"]:
            g, send_now = self._submit(
                t["delta_since_last_due"])
            gate_receipts.append(g)
            notes.append(
                f"trailing-edge increment "
                f"{t['delta_since_last_due']} submitted "
                f"({g['status']})")
        elif t["status"] == "suppressed_would_collapse":
            notes.append(
                "final position would collapse; release rejects "
                "by name and no divergence correction is "
                "submitted for a position that cannot exist")
        # Re-cover whatever due increments were rejected/failed:
        # the absolute final position is the contract, not the
        # sum of increments that happened to survive.
        lost = self._ledger()["lost_delta"]
        if lost != 0 and not would_collapse:
            g, correction_send = self._submit(lost)
            gate_receipts.append(g)
            self.corrections_submitted += 1
            if send_now is None:
                send_now = correction_send
            notes.append(
                f"divergence_correction {lost} submitted "
                f"({g['status']}): re-covers due increments the "
                "backend rejected/failed so the applied total "
                "can reach the hand's final position; if this "
                "correction is itself rejected the loss "
                "reappears by name")
        drained = (not self._sent
                   and self.gate._pending_count == 0)
        if not drained:
            notes.append(
                "awaiting_responses: finish is not drag "
                "complete while a response is in flight or "
                "pending; complete() receipts say when the "
                "gate drains")
        return self._receipt(
            "finished_awaiting_responses" if not drained
            else "finished_drained",
            notes, throttle=t, gate=gate_receipts or None,
            send_now=send_now, drained=drained)

    def cancel(self) -> dict:
        if self._finished:
            raise ValueError(
                f"cannot cancel finished pipeline for drag "
                f"{self.drag_id!r}; finish already committed "
                "the final position")
        t = self.throttle.cancel()
        g = self.gate.cancel()
        self._cancelled = True
        self._sent.clear()
        notes = [
            f"single inverse_owed {g['inverse_owed']} from the "
            "gate (applied-based: what actually swapped); the "
            f"throttle's due-based inverse "
            f"{t['inverse_delta_needed']} is an upper bound "
            "over the same drag and must NOT be added to it -- "
            "adding both double-counts",
        ]
        if any("still in flight" in n for n in g["notes"]):
            notes.append(
                "a cancelled in-flight response may still "
                "arrive; complete() will grow inverse_owed by "
                "name if the backend had applied it")
        return self._receipt(
            "cancelled", notes, throttle=t, gate=g,
            inverse_owed=g["inverse_owed"])

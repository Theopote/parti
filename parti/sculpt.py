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
            entry = {
                "handle": handle,
                "axis": axis,
                "unit": unit,
                "current_value": getattr(node, field_name),
                "frame": ("local" if node.rotation_deg and handle in
                          ("east", "west", "north", "south")
                          else "recipe"),
            }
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
                       dna=None) -> dict:
    """Drag batch + recompilation receipt (the WP-6 viewport round trip).

    A rejected/noop batch does not recompile and says so; an applied
    batch recompiles through the real form compiler and reports the
    measured time against the roadmap's 1s budget by name if exceeded.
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
    scene = compile_form_recipe_hybrid(receipt.recipe, dna=dna)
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


class SculptSession:
    """Undo/redo stack semantics for a sculpting session (Ctrl+Z/Y).

    Versions are monotonic and never reused; a fresh drag after undo
    clears the redo stack and the receipt notes that it did. Empty
    undo/redo are named noops, not exceptions and not silent.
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

    def apply(self, ops: list, snap_m: float = 0.0) -> SculptReceipt:
        receipt = apply_sculpt_ops(self.recipe, ops,
                                   self.locked_node_ids, snap_m)
        if receipt.status == "applied":
            self._undo.append(self.recipe)
            if self._redo:
                receipt.notes.append(
                    f"redo stack cleared ({len(self._redo)} step(s) "
                    "discarded by new drag)")
                self._redo = []
            self.recipe = receipt.recipe
            self.version += 1
        return receipt

    def undo(self) -> dict:
        if not self._undo:
            return {"status": "noop", "version": self.version,
                    "recipe": self.recipe.to_dict(),
                    "notes": ["nothing to undo"]}
        self._redo.append(self.recipe)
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
        self.recipe = self._redo.pop()
        self.version += 1
        return {"status": "redone", "version": self.version,
                "recipe": self.recipe.to_dict(), "notes": []}

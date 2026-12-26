"""WP-10 v0 — four-view camera plan for form / masterplan massing.

The roadmap's visual-review loop needs four named viewpoints over a
*form* (WP-4 recipe volumes, WP-1 masterplan slots), not only over a
solved floor plan: ``review.plan_cameras`` derives entrance / aerial /
interior / facade views from a ``BuildingPlan`` skeleton, which does
not exist yet at the SD/DD stage where the architect is judging
massing. This module plans the WP-10 set deterministically from
``MassingVolume`` boxes plus the WP-3 neighbour AABBs:

- ``south_eye`` — south eye-level (1.65 m), offset for two-point
  perspective, judging entrance presence and the south facade;
- ``courtyard_up`` — inside the courtyard void looking up, judging
  enclosure; with no courtyard declared it falls back to a south
  forecourt low angle and says so by name, never pretending a
  courtyard exists;
- ``northwest_aerial`` — NW bird's-eye at 32.5 degrees depression,
  judging massing / skyline / roof;
- ``street`` — along the declared street edge at eye level, judging
  street frontage rhythm.

Anti-occlusion is a segment-vs-AABB test against neighbour boxes
(and, for ground views, the project's own volumes). A blocked camera
tries deterministic plan rotations around its look-at point
(+/-15/30/45 degrees); a moved camera records the adjustment by name,
because a silently moved camera changes the evidence. If every
candidate is blocked the original view is kept and the blockers are
named in a ``camera_occluded`` degradation — the plan never claims a
clear view it did not verify.

Borrowed: architectural photography's standard set (eye-level,
courtyard仰视, aerial, street) and the Set-of-Mark / confirmation-gate
discipline already in ``review.py`` / ``critique_pipeline.py``
(adopted). Rejected: merged aesthetic scores, auto-iteration, and
claiming render-level occlusion (vegetation, glass, terrain) from a
bounding-box test. UE capture (``PartiViewportCapturer``) and the
real BYOK vision call are not in this increment.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .ir import Degradation
from .site import NeighborBuilding
from .typology import CourtyardVoid, MassingVolume

VIEW_NAMES = ("south_eye", "courtyard_up", "northwest_aerial", "street")
STREET_EDGES = ("south", "north", "east", "west")
_EYE_M = 1.65
_ROTATION_TRIES_DEG = (15.0, -15.0, 30.0, -30.0, 45.0, -45.0)


@dataclass(frozen=True)
class FormCameraView:
    name: str
    position_m: tuple        # (x, y, z) Parti metres, z up
    look_at_m: tuple
    focal_mm: float
    purpose: str
    adjustments: tuple = ()
    occluded_by: tuple = ()  # names still blocking after avoidance

    @property
    def clear(self) -> bool:
        return not self.occluded_by

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "position_m": [round(v, 3) for v in self.position_m],
            "look_at_m": [round(v, 3) for v in self.look_at_m],
            "focal_mm": self.focal_mm,
            "purpose": self.purpose,
            "adjustments": list(self.adjustments),
            "occluded_by": list(self.occluded_by),
            "clear": self.clear,
        }


@dataclass
class FormCameraPlan:
    views: list = field(default_factory=list)
    degradations: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "views": [v.to_dict() for v in self.views],
            "degradations": [
                {"kind": d.kind, "element_id": d.element_id,
                 "detail": d.detail} for d in self.degradations],
            "method": (
                "deterministic placement from volume bounds; occlusion "
                "is a segment-vs-AABB test against neighbour boxes "
                "(and own volumes for ground views), not a render: "
                "vegetation, glass and terrain occlusion are not "
                "modelled, and no image has been captured yet"),
        }


def _segment_hits_aabb(p, q, lo, hi) -> bool:
    """Slab test; hits strictly between the endpoints count, so a
    look-at point resting on a facade is not its own occlusion."""
    t_lo, t_hi = 0.02, 0.98
    for axis in range(3):
        d = q[axis] - p[axis]
        if abs(d) < 1e-12:
            if p[axis] < lo[axis] or p[axis] > hi[axis]:
                return False
            continue
        t1 = (lo[axis] - p[axis]) / d
        t2 = (hi[axis] - p[axis]) / d
        if t1 > t2:
            t1, t2 = t2, t1
        t_lo = max(t_lo, t1)
        t_hi = min(t_hi, t2)
        if t_lo > t_hi:
            return False
    return True


def _volume_box(v: MassingVolume):
    base = v.base_floor * v.floor_height_m
    return (v.id, (v.x_m, v.y_m, base),
            (v.x_m + v.w_m, v.y_m + v.d_m,
             base + v.floors * v.floor_height_m), True)


def _neighbor_box(n: NeighborBuilding):
    return (n.name, (n.min_x_m, n.min_y_m, n.base_z_m),
            (n.max_x_m, n.max_y_m, n.top_z_m), False)


def _blockers(position, look_at, boxes) -> tuple:
    # The volume containing the look-at point is the subject, not an
    # occluder: a street camera aimed at the building centre must
    # not be reported blocked by the building it is photographing.
    # Other own volumes (a wing in front) still count.
    return tuple(
        name for name, lo, hi, is_own in boxes
        if not (is_own and all(lo[a] <= look_at[a] <= hi[a]
                               for a in range(3)))
        and _segment_hits_aabb(position, look_at, lo, hi))


def _rotate_plan(position, centre, deg):
    rad = math.radians(deg)
    dx, dy = position[0] - centre[0], position[1] - centre[1]
    return (centre[0] + dx * math.cos(rad) - dy * math.sin(rad),
            centre[1] + dx * math.sin(rad) + dy * math.cos(rad),
            position[2])


def _place(name, position, look_at, focal, purpose, boxes,
           degradations, adjustments=()):
    blocked = _blockers(position, look_at, boxes)
    if blocked:
        for deg in _ROTATION_TRIES_DEG:
            cand = _rotate_plan(position, look_at, deg)
            if not _blockers(cand, look_at, boxes):
                adjustments = adjustments + (
                    f"occlusion_avoidance: rotated {deg:+.0f} deg "
                    f"around look_at to clear {list(blocked)}",)
                position, blocked = cand, ()
                break
    if blocked:
        degradations.append(Degradation(
            "camera_occluded", f"camera_{name}",
            f"view {name} is blocked by {list(blocked)} at every "
            f"tried rotation (+/-15/30/45 deg); kept at the standard "
            f"position and named, not silently moved further"))
    return FormCameraView(name, position, look_at, focal, purpose,
                          tuple(adjustments), tuple(blocked))


def plan_form_cameras(volumes, neighbors=(), street_edge="south",
                      courtyard=None, entrance_xy=None) -> FormCameraPlan:
    volumes = list(volumes)
    if not volumes:
        raise ValueError("plan_form_cameras needs at least one volume")
    if street_edge not in STREET_EDGES:
        raise ValueError(f"street_edge must be one of {STREET_EDGES}, "
                         f"got {street_edge!r}")
    for v in volumes:
        for f in ("x_m", "y_m", "w_m", "d_m", "floor_height_m"):
            if not math.isfinite(getattr(v, f)):
                raise ValueError(f"volume {v.id!r} {f} must be finite")
        if v.w_m <= 0 or v.d_m <= 0 or v.floors < 1 \
                or v.floor_height_m <= 0 or v.base_floor < 0:
            raise ValueError(
                f"volume {v.id!r} needs w_m/d_m/floor_height_m > 0, "
                f"floors >= 1, base_floor >= 0")
    if courtyard is not None and (courtyard.w_m <= 0
                                  or courtyard.d_m <= 0):
        raise ValueError("courtyard needs w_m/d_m > 0")

    min_x = min(v.x_m for v in volumes)
    min_y = min(v.y_m for v in volumes)
    max_x = max(v.x_m + v.w_m for v in volumes)
    max_y = max(v.y_m + v.d_m for v in volumes)
    height = max((v.base_floor + v.floors) * v.floor_height_m
                 for v in volumes)
    cx, cy = (min_x + max_x) / 2.0, (min_y + max_y) / 2.0
    width, depth = max_x - min_x, max_y - min_y
    radius = math.hypot(width, depth) / 2.0

    neighbor_boxes = [_neighbor_box(n) for n in neighbors]
    ground_boxes = neighbor_boxes + [_volume_box(v) for v in volumes]
    degradations: list = []
    views: list = []

    # South eye-level, 15-degree offset for two-point perspective.
    dist = max(12.0, height * 1.4)
    views.append(_place(
        "south_eye",
        (cx + dist * math.tan(math.radians(15.0)), min_y - dist,
         _EYE_M),
        (cx, min_y, height * 0.35), 35.0,
        "south eye-level: entrance presence and south facade",
        ground_boxes, degradations))

    # Courtyard looking up, or a named forecourt fallback.
    if courtyard is not None:
        pos = (courtyard.x_m + courtyard.w_m / 2.0,
               courtyard.y_m + min(1.5, courtyard.d_m / 4.0),
               courtyard.elevation_m + _EYE_M)
        views.append(_place(
            "courtyard_up", pos,
            (cx, cy, height * 0.8), 24.0,
            "courtyard looking up: enclosure and sky opening",
            neighbor_boxes, degradations))
    else:
        degradations.append(Degradation(
            "capability_gap", "camera_courtyard_up",
            "no courtyard void declared; courtyard_up falls back to "
            "a south forecourt low angle and does not judge "
            "courtyard enclosure"))
        views.append(_place(
            "courtyard_up",
            (cx, min_y - max(6.0, height * 0.5), _EYE_M),
            (cx, min_y, height * 0.8), 24.0,
            "south forecourt low angle (fallback: no courtyard)",
            ground_boxes, degradations,
            adjustments=("fallback_forecourt: no courtyard declared",)))

    # Northwest aerial, 32.5-degree depression.
    aerial_dist = max(30.0, radius * 2.4, height * 2.0)
    diag = aerial_dist / math.sqrt(2.0)
    views.append(_place(
        "northwest_aerial",
        (cx - diag, cy + diag,
         height * 0.3 + aerial_dist * math.tan(math.radians(32.5))),
        (cx, cy, height * 0.3), 50.0,
        "northwest aerial: massing, skyline and roof",
        neighbor_boxes, degradations))

    # Along the street edge at eye level.
    out = max(8.0, height * 0.8)
    along = max(width, depth) * 0.75
    look = (entrance_xy[0], entrance_xy[1], height * 0.25) \
        if entrance_xy is not None else (cx, cy, height * 0.25)
    street_pos = {
        "south": (cx - along, min_y - out, _EYE_M),
        "north": (cx + along, max_y + out, _EYE_M),
        "east": (max_x + out, cy - along, _EYE_M),
        "west": (min_x - out, cy + along, _EYE_M),
    }[street_edge]
    views.append(_place(
        "street", street_pos, look, 35.0,
        f"along the {street_edge} street edge: frontage rhythm",
        ground_boxes, degradations))

    return FormCameraPlan(views=views, degradations=degradations)


def validate_capture_manifest(plan: FormCameraPlan, captures) -> list:
    """Check UE capture receipts against the plan, by name.

    Each capture is a dict with ``view`` and ``image_ref`` (optional
    ``width_px`` / ``height_px``). Missing, duplicated, unknown or
    empty captures are named degradations; a critique round must not
    silently proceed on three views while claiming four.
    """
    degradations: list = []
    planned = [v.name for v in plan.views]
    seen: dict = {}
    for i, cap in enumerate(captures):
        if not isinstance(cap, dict):
            degradations.append(Degradation(
                "capability_gap", f"capture[{i}]",
                f"capture must be an object, got {cap!r}"))
            continue
        view = cap.get("view")
        if view not in planned:
            degradations.append(Degradation(
                "capability_gap", f"capture[{i}]",
                f"capture view {view!r} is not in the camera plan "
                f"{planned}"))
            continue
        if view in seen:
            degradations.append(Degradation(
                "capability_gap", f"camera_{view}",
                f"duplicate capture for view {view}; which image "
                f"the critique saw must be unambiguous"))
        seen[view] = cap
        ref = cap.get("image_ref")
        if not isinstance(ref, str) or not ref.strip():
            degradations.append(Degradation(
                "capability_gap", f"camera_{view}",
                f"capture for view {view} has no image_ref"))
        for f in ("width_px", "height_px"):
            if f in cap and (isinstance(cap[f], bool)
                             or not isinstance(cap[f], (int, float))
                             or cap[f] <= 0):
                degradations.append(Degradation(
                    "capability_gap", f"camera_{view}",
                    f"capture {f} must be > 0, got {cap[f]!r}"))
    for name in planned:
        if name not in seen:
            degradations.append(Degradation(
                "capability_gap", f"camera_{name}",
                f"planned view {name} has no capture; the critique "
                f"round is missing that evidence"))
    return degradations


def check_proposal_evidence(captures, proposals) -> list:
    """Every critique proposal must cite a captured view by name.

    ``proposals`` are dicts with ``id`` and ``view``. A proposal
    citing a view that was never captured is named, not executed —
    the confirmation gate in ``critique_pipeline`` stays the only
    path from proposal to mutation.
    """
    captured = {c.get("view") for c in captures
                if isinstance(c, dict)}
    degradations: list = []
    for prop in proposals:
        pid = prop.get("id", "<unnamed>") if isinstance(prop, dict) \
            else "<unnamed>"
        view = prop.get("view") if isinstance(prop, dict) else None
        if view not in captured:
            degradations.append(Degradation(
                "capability_gap", f"proposal_{pid}",
                f"proposal {pid} cites view {view!r} which has no "
                f"capture in this round; evidence must exist before "
                f"confirmation"))
    return degradations

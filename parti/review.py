"""Visual review contract v0 — cameras, marks, critique receipt.

Adopted 2026-12-24 from an external visual-review workflow concept
(see docs/visual-review.md). The genuinely good parts are adopted
because they are deterministic and testable: semantic auto-camera
placement derived from the skeleton, and Set-of-Mark anchoring
(clean image + ID-labelled image side by side, so critique points at
segment/zone ids instead of vague regions).

The scoring loop is *not* adopted as proposed. Parti's standing
discipline (docs/inspiration-ue-agent-studio.md): visual review is a
read-only second opinion — itemised rubric, no merged grade, no
auto-iteration by default. Concretely:

- ``overall_score`` / ``pass_threshold`` in a critique are rejected
  by the schema validator, by name. A vision model's aesthetic total
  has no ground truth and drifts across models/versions; iterating
  until it says 8.5 is expensive slot-machine, and Best-of-N rollback
  by that score lets the model's taste silently pick the design.
  Instead: dimension scores stay separate, every round's snapshot is
  retained, and the *user* picks the round.
- ``proposed_tool_calls`` are validated against the tool registry
  and returned as proposals. Nothing auto-executes; the caller
  confirms, then execute_tool runs them with reasons logged.
- Anti-oscillation history is adopted: a proposal that reverses the
  previous round's same-target adjustment is flagged, not executed.
- Cost is stated up front: viewpoints x images-per-view x rounds
  vision calls, estimated before any call is made. BYOK means the
  user's money; a review that hides its price is a silent cost.

Camera placement is pure geometry from the skeleton/plan, verified
here; rendering (SceneCapture2D, Lumen warm-up frames, LineTrace
occlusion avoidance) is UE-side spike work, unmeasured.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .ir import BuildingPlan, Degradation
from .skeleton import derive_skeleton
from .tools import TOOLS, validate_tool_call

RUBRIC_DIMENSIONS = (
    "entrance_presence",     # 主入口仪式感/压抑感
    "facade_rhythm",         # 立面韵律/琐碎度
    "massing_site_fit",      # 体块与场地衔接
    "daylight_feel",         # 室内采光感
    "proportion",            # 比例
    "material_coherence",    # 材质协调
)
MAX_ROUNDS = 3


@dataclass(frozen=True)
class CameraView:
    name: str                # entrance_eye | aerial | interior_out | facade_closeup
    position_m: tuple        # (x, y, z) Parti metres, z up
    look_at_m: tuple
    focal_mm: float
    purpose: str
    # Named deviations from the standard placement (occlusion yaw
    # search, terrain snap, fallback selection...). A moved camera
    # the reviewer does not know about is a silent change of the
    # evidence; every adjustment is recorded here and in the plan
    # degradations (increment 10, eighteenth concept).
    adjustments: tuple = ()


@dataclass
class CameraPlan:
    views: list = field(default_factory=list)
    degradations: list = field(default_factory=list)
    # Set-of-Mark targets: id -> kind, projected by the UE backend
    # onto the labelled twin image.
    mark_targets: dict = field(default_factory=dict)


def _edge_outward(edge: str) -> tuple:
    return {"south": (0.0, -1.0), "north": (0.0, 1.0),
            "east": (1.0, 0.0), "west": (-1.0, 0.0)}[edge]


def plan_cameras(doc: BuildingPlan) -> CameraPlan:
    """Derive the four critique viewpoints from the skeleton.

    Formulas adopted from the source concept, made deterministic:
    entrance eye-level at D=max(12, H*1.4) from the entrance anchor,
    offset 15 degrees for two-point perspective, height 1.65 m,
    looking at 0.35H, 35 mm; aerial from best-view edge (access edge
    when best view unknown — stated, not invented) offset 35
    degrees, depression 32.5 degrees, distance for ~70% frame fill,
    50 mm; interior-out from the largest daylight-high zone centroid,
    24 mm; facade closeup normal to the largest primary segment at
    8 m, 85 mm."""
    if doc.plan is None:
        raise ValueError("BuildingPlan has no floor plan yet; solve first")
    skeleton = derive_skeleton(doc)
    site = doc.program.site
    floors = max(skeleton.levels, key=lambda lv: lv.index).index + 1 \
        if skeleton.levels else 1
    height = floors * site.floor_height_m
    cx, cy = site.width_m / 2.0, site.depth_m / 2.0
    radius = math.hypot(site.width_m, site.depth_m) / 2.0
    degradations = []
    views = []

    # Entrance eye-level.
    entrance_seg = next(
        (s for s in skeleton.envelope_segments
         if any(a.kind == "entrance" for a in s.anchors)), None)
    if entrance_seg is None:
        degradations.append(Degradation(
            "capability_gap", "camera_entrance",
            "no entrance anchor in skeleton; entrance viewpoint "
            "falls back to access-edge centre"))
        edge = site.entrance_edge
        anchor_xy = (cx, 0.0) if edge == "south" else \
            (cx, site.depth_m) if edge == "north" else \
            (site.width_m, cy) if edge == "east" else (0.0, cy)
    else:
        edge = entrance_seg.edge
        mid = (entrance_seg.start_m + entrance_seg.end_m) / 2.0
        anchor_xy = (mid, 0.0) if edge == "south" else \
            (mid, site.depth_m) if edge == "north" else \
            (site.width_m, mid) if edge == "east" else (0.0, mid)
    ox, oy = _edge_outward(edge)
    dist = max(12.0, height * 1.4)
    # 15-degree offset for two-point perspective.
    ang = math.radians(15.0)
    dx = ox * math.cos(ang) - oy * math.sin(ang)
    dy = ox * math.sin(ang) + oy * math.cos(ang)
    views.append(CameraView(
        name="entrance_eye",
        position_m=(anchor_xy[0] + dx * dist,
                    anchor_xy[1] + dy * dist, 1.65),
        look_at_m=(anchor_xy[0], anchor_xy[1], 0.35 * height),
        focal_mm=35.0,
        purpose="main entrance presence at eye level"))

    # Aerial.
    view_edge = skeleton.site.best_view_edge or site.entrance_edge
    if skeleton.site.best_view_edge is None:
        degradations.append(Degradation(
            "capability_gap", "camera_aerial",
            "best-view edge unknown in site semantics; aerial uses "
            "access edge (stated fallback, not a site claim)"))
    ox, oy = _edge_outward(view_edge)
    ang = math.radians(35.0)
    dx = ox * math.cos(ang) - oy * math.sin(ang)
    dy = ox * math.sin(ang) + oy * math.cos(ang)
    fov_half = math.radians(24.0)     # ~50 mm vertical half-FOV proxy
    aerial_dist = radius / math.sin(fov_half) * 1.2
    depression = math.radians(32.5)
    horiz = aerial_dist * math.cos(depression)
    views.append(CameraView(
        name="aerial",
        position_m=(cx + dx * horiz, cy + dy * horiz,
                    height / 2.0 + aerial_dist * math.sin(depression)),
        look_at_m=(cx, cy, height / 2.0), focal_mm=50.0,
        purpose="massing/site fit, ~70% frame fill"))

    # Interior looking out, from largest daylight-high zone.
    zones = [z for z in skeleton.zones
             if z.daylight_priority == "high" and z.floor == 0]
    if zones:
        zone = max(zones, key=lambda z: (z.polygon[2][0] - z.polygon[0][0])
                   * (z.polygon[2][1] - z.polygon[0][1]))
        zx = (zone.polygon[0][0] + zone.polygon[2][0]) / 2.0
        zy = (zone.polygon[0][1] + zone.polygon[2][1]) / 2.0
        # Look toward the zone's exterior segment if it has one.
        seg = next((s for s in skeleton.envelope_segments
                    if s.adjacent_zone == zone.id), None)
        if seg is not None:
            ox, oy = _edge_outward(seg.edge)
            look = (zx + ox * 10.0, zy + oy * 10.0, 1.6)
        else:
            look = (zx, zy + 10.0, 1.6)
            degradations.append(Degradation(
                "capability_gap", "camera_interior",
                f"largest daylight zone {zone.id} touches no exterior "
                "wall; interior view direction is nominal"))
        views.append(CameraView(
            name="interior_out", position_m=(zx, zy, 1.6),
            look_at_m=look, focal_mm=24.0,
            purpose=f"daylight feel from {zone.id}"))
    else:
        degradations.append(Degradation(
            "capability_gap", "camera_interior",
            "no daylight-high ground zone; interior viewpoint skipped"))

    # Facade closeup on largest primary segment.
    primary = [s for s in skeleton.envelope_segments
               if s.facade_hierarchy == "primary"]
    if primary:
        seg = max(primary, key=lambda s: s.length_m)
        mid = (seg.start_m + seg.end_m) / 2.0
        base = (mid, 0.0) if seg.edge == "south" else \
            (mid, site.depth_m) if seg.edge == "north" else \
            (site.width_m, mid) if seg.edge == "east" else (0.0, mid)
        ox, oy = _edge_outward(seg.edge)
        views.append(CameraView(
            name="facade_closeup",
            position_m=(base[0] + ox * 8.0, base[1] + oy * 8.0,
                        height / 2.0),
            look_at_m=(base[0], base[1], height / 2.0),
            focal_mm=85.0,
            purpose=f"primary facade detail ({seg.id})"))
    else:
        degradations.append(Degradation(
            "capability_gap", "camera_facade",
            "no primary facade segment; closeup skipped"))

    marks = {s.id: "wall_segment" for s in skeleton.envelope_segments}
    marks.update({z.id: "zone" for z in skeleton.zones})
    marks.update({c.grid_ref: "column" for c in skeleton.columns})
    marks["roof"] = "roof"
    return CameraPlan(views=views, degradations=degradations,
                      mark_targets=marks)


def estimate_review_cost(views: int = 4, images_per_view: int = 2,
                         rounds: int = 1) -> dict:
    """Vision-call count stated before spending: clean+labelled twin
    images per viewpoint per round. Price per call is the caller's
    provider fact; Parti states the count, never invents a price."""
    if rounds > MAX_ROUNDS:
        raise ValueError(f"rounds capped at {MAX_ROUNDS} "
                         "(anti-oscillation bound)")
    return {"viewpoints": views, "images_per_view": images_per_view,
            "rounds": rounds,
            "vision_calls": views * images_per_view * rounds,
            "note": "BYOK: multiply by your provider's per-image "
                    "price; Parti does not invent one"}


@dataclass
class CritiqueReceipt:
    dimension_scores: dict           # rubric dimension -> 0..10
    critique_summary: str
    annotations: list                # [{target_id, severity, label}]
    proposed_tool_calls: list        # validated, NOT executed
    degradations: list = field(default_factory=list)
    # rubric dimension -> strong|acceptable|weak anchor level the
    # score was judged against (increment 131); empty when the
    # reviewer sent none, never back-filled from the score.
    dimension_ratings: dict = field(default_factory=dict)


CRITIQUE_FIELDS = ("dimension_scores", "dimension_ratings",
                   "critique_summary", "visual_annotations_3d",
                   "proposed_tool_calls")
ANNOTATION_FIELDS = ("target_id", "severity", "label")
PROPOSAL_FIELDS = ("tool", "args", "reason")


def parse_critique(data: dict, mark_targets: dict) -> CritiqueReceipt:
    """Strict critique schema (increment 238 audit).

    The critique is an LLM surface, so it follows the same
    unknown-field discipline as the program parser (parti/llm.py):
    an invented field may carry intent that ignoring it would
    silently drop, so unknown top-level / annotation / proposal
    fields are named errors, not quietly discarded. Also named,
    never coerced or crashed on: merged grades, unknown rubric
    dimensions, bool/non-finite scores (True is not a score of 1),
    null in place of an object/list (absent and null are different
    statements), a non-string summary (no str() coercion),
    annotations that are not objects / point at unknown marks /
    lack a label (a pointer with no critique text), and proposed
    calls whose args fail the same validate_tool_call boundary
    execution uses -- a pending-confirmation receipt must not
    present bogus args as validated. Proposals are returned for
    caller confirmation; this function executes nothing."""
    if not isinstance(data, dict):
        raise ValueError("critique must be a JSON object")
    errs = []
    banned = ("overall_score", "pass_threshold", "total_score",
              "grade")
    for field_name in banned:
        if field_name in data:
            errs.append(
                f"{field_name!r} rejected: Parti review is itemised, "
                "no merged grade / pass threshold (model taste is "
                "not a ground truth)")
    for key in sorted(set(data) - set(CRITIQUE_FIELDS) - set(banned),
                      key=repr):
        errs.append(
            f"unknown critique field {key!r}; known: "
            f"{list(CRITIQUE_FIELDS)} (unknown fields are rejected, "
            "never silently dropped)")
    scores = data.get("dimension_scores")
    if not isinstance(scores, dict) or not scores:
        errs.append("dimension_scores must be a non-empty object")
        scores = {}
    for dim, value in scores.items():
        if dim not in RUBRIC_DIMENSIONS:
            errs.append(f"unknown rubric dimension {dim!r}; "
                        f"known: {list(RUBRIC_DIMENSIONS)}")
        elif isinstance(value, bool) \
                or not isinstance(value, (int, float)) \
                or not math.isfinite(value) \
                or not 0.0 <= value <= 10.0:
            errs.append(f"dimension_scores[{dim!r}] must be a "
                        f"number in [0, 10], got {value!r}; "
                        "not coerced")
    ratings = data.get("dimension_ratings", {})
    if not isinstance(ratings, dict):
        errs.append("dimension_ratings must be an object, got "
                    f"{ratings!r}; absent means none sent, null "
                    "is not absent")
        ratings = {}
    for dim, level in ratings.items():
        if dim not in RUBRIC_DIMENSIONS:
            errs.append(f"unknown rubric dimension {dim!r} in "
                        "dimension_ratings")
        elif level not in RATING_LEVELS:
            errs.append(f"dimension_ratings[{dim!r}] must be one "
                        f"of {list(RATING_LEVELS)}, got {level!r}")
    summary = data.get("critique_summary", "")
    if not isinstance(summary, str):
        errs.append("critique_summary must be a string, got "
                    f"{summary!r}; not coerced")
        summary = ""
    annotations = data.get("visual_annotations_3d", [])
    if not isinstance(annotations, list):
        errs.append("visual_annotations_3d must be a list, got "
                    f"{annotations!r}; absent means none sent, "
                    "null is not absent")
        annotations = []
    for i, ann in enumerate(annotations):
        if not isinstance(ann, dict):
            errs.append(f"visual_annotations_3d[{i}] must be an "
                        f"object with {list(ANNOTATION_FIELDS)}, "
                        f"got {ann!r}")
            continue
        for key in sorted(set(ann) - set(ANNOTATION_FIELDS),
                          key=repr):
            errs.append(f"visual_annotations_3d[{i}]: unknown "
                        f"field {key!r}; known: "
                        f"{list(ANNOTATION_FIELDS)}")
        if ann.get("target_id") not in mark_targets:
            errs.append(
                f"annotation target {ann.get('target_id')!r} is "
                "not a skeleton mark id (Set-of-Mark anchoring "
                "required)")
        if ann.get("severity") not in ("low", "medium", "high"):
            errs.append("annotation severity must be "
                        "low|medium|high")
        if not isinstance(ann.get("label"), str) \
                or not ann["label"].strip():
            errs.append(f"visual_annotations_3d[{i}].label must "
                        "be non-empty text (a pointer with no "
                        "critique text names nothing)")
    proposals = data.get("proposed_tool_calls", [])
    if not isinstance(proposals, list):
        errs.append("proposed_tool_calls must be a list, got "
                    f"{proposals!r}; absent means none sent, "
                    "null is not absent")
        proposals = []
    for i, call in enumerate(proposals):
        if not isinstance(call, dict):
            errs.append(f"proposed_tool_calls[{i}] must be an "
                        f"object with {list(PROPOSAL_FIELDS)}, "
                        f"got {call!r}")
            continue
        for key in sorted(set(call) - set(PROPOSAL_FIELDS),
                          key=repr):
            errs.append(f"proposed_tool_calls[{i}]: unknown "
                        f"field {key!r}; known: "
                        f"{list(PROPOSAL_FIELDS)}")
        tool = call.get("tool")
        if tool not in TOOLS:
            errs.append(f"proposed tool {tool!r} unknown")
            continue
        if TOOLS[tool].status == "rejected":
            errs.append(f"proposed tool {tool!r} is rejected "
                        "by standing decision")
        if "args" not in call:
            errs.append(f"proposed_tool_calls[{i}] ({tool!r}) "
                        "lacks args; send args explicitly "
                        "(empty object when the tool takes none)")
            continue
        for err in validate_tool_call(tool, call["args"],
                                      call.get("reason", "")):
            errs.append(f"proposed_tool_calls[{i}] ({tool!r}): "
                        f"{err}")
    if errs:
        raise ValueError("invalid critique: " + "; ".join(errs))
    return CritiqueReceipt(
        dimension_scores=dict(scores),
        dimension_ratings=dict(ratings),
        critique_summary=summary,
        annotations=[dict(a) for a in annotations],
        proposed_tool_calls=[dict(c) for c in proposals])


def check_oscillation(history: list, proposals: list) -> list:
    """Flag proposals reversing the previous round's same-target
    adjustment. History entries: {tool, target, direction} with
    direction +1/-1 on a numeric law (e.g. eave deeper/shallower).
    Adopted from the source concept's anti-oscillation rule; flagged
    proposals need explicit caller confirmation, not silent drops."""
    flags = []
    if not history:
        return flags
    last = {(h["tool"], h.get("target")): h.get("direction")
            for h in history}
    for call in proposals:
        key = (call.get("tool"), call.get("target"))
        if key in last and call.get("direction") is not None \
                and last[key] is not None \
                and call["direction"] * last[key] < 0:
            flags.append(Degradation(
                "review_oscillation", str(key[1]),
                f"proposal reverses previous round's {key[0]} "
                f"adjustment on {key[1]}; confirm explicitly or "
                "drop — rounds must converge, not ping-pong"))
    return flags


# --- Capture / Set-of-Mark projection contract (increment 9) --------
# From the sixteenth external concept (UE SceneCapture2D warm-up +
# SoM overlay). The UE mechanics (bAlwaysPersistRenderingState,
# warm-up frames, canvas overlay) are spike work, unverified. What
# is contract here, and testable in Python: focal length -> FOV
# conversion must match plan_cameras, and every mark that is NOT
# drawn on the labelled twin must be named with a reason. A label
# silently dropped (behind camera, out of frame, safe-zone filter)
# makes the reviewer believe the element does not exist; a label
# drawn for an occluded element actively misleads it. Both are
# silent-failure forms Parti rejects.

SENSOR_WIDTH_MM = 36.0    # full-frame reference for focal_mm values
SENSOR_HEIGHT_MM = 24.0


def focal_to_hfov_deg(focal_mm: float) -> float:
    """Horizontal FOV for a focal length (UE FOVAngle is horizontal).

    plan_cameras speaks focal_mm (24/35/50/85); the UE capture
    request speaks FovDegrees. This is the single conversion point
    so the two never drift (a hardcoded 60 in the source concept
    matches none of the four planned views)."""
    if focal_mm <= 0:
        raise ValueError("focal_mm must be positive")
    return math.degrees(2.0 * math.atan(SENSOR_WIDTH_MM / 2.0
                                        / focal_mm))


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1],
            a[2] * b[0] - a[0] * b[2],
            a[0] * b[1] - a[1] * b[0])


def _norm(a):
    n = math.sqrt(sum(c * c for c in a))
    if n == 0:
        raise ValueError("zero-length camera basis vector")
    return tuple(c / n for c in a)


def project_marks(view: CameraView, mark_points_m: dict,
                  width_px: int = 1280, height_px: int = 720,
                  margin_px: float = 20.0,
                  occluded_ids=frozenset()) -> dict:
    """Project SoM mark centres into one view, naming every drop.

    mark_points_m: id -> (x, y, z) Parti metres. occluded_ids: ids
    the UE side found depth-occluded (LineTrace/depth test) — they
    are reported occluded, never drawn as if visible. Returns
    {labels: [{id, status, screen_px}], degradations: [...]} with
    status visible|behind|out_of_frame|edge_clipped|occluded.
    Only visible labels may be drawn; every other status produces
    a degradation naming the id, so the critique receipt can state
    which marks the reviewer could not see in this view."""
    forward = _norm(_sub(view.look_at_m, view.position_m))
    right = _norm(_cross(forward, (0.0, 0.0, 1.0)))
    up = _cross(right, forward)
    tan_h = math.tan(math.radians(focal_to_hfov_deg(view.focal_mm))
                     / 2.0)
    tan_v = tan_h * height_px / width_px
    labels, degradations = [], []
    for mark_id in sorted(mark_points_m):
        rel = _sub(mark_points_m[mark_id], view.position_m)
        depth = sum(rel[i] * forward[i] for i in range(3))
        if depth <= 0:
            status, screen = "behind", None
        else:
            ndc_x = sum(rel[i] * right[i] for i in range(3)) \
                / (depth * tan_h)
            ndc_y = sum(rel[i] * up[i] for i in range(3)) \
                / (depth * tan_v)
            screen = ((ndc_x + 1.0) / 2.0 * width_px,
                      (1.0 - ndc_y) / 2.0 * height_px)
            if not (-1.0 <= ndc_x <= 1.0 and -1.0 <= ndc_y <= 1.0):
                status = "out_of_frame"
            elif screen[0] < margin_px \
                    or screen[0] > width_px - margin_px \
                    or screen[1] < margin_px \
                    or screen[1] > height_px - margin_px:
                status = "edge_clipped"
            elif mark_id in occluded_ids:
                status = "occluded"
            else:
                status = "visible"
        labels.append({"id": mark_id, "status": status,
                       "screen_px": screen})
        if status != "visible":
            degradations.append(Degradation(
                "capability_gap", f"som_label:{mark_id}",
                f"mark {mark_id} not labelled in view {view.name} "
                f"({status}); reviewer must not infer it absent"))
    return {"labels": labels, "degradations": degradations}


def validate_capture_results(results: list, expected_views: list) -> list:
    """Receipt check for a UE capture batch.

    results: [{view, clean_path, som_path, clean_saved, som_saved,
    error}] as reported by the capturer. A path present in the
    result is not proof the file was written — the source concept
    ignored SaveRenderTargetToJpg's return value and reported the
    path anyway. Missing views, unsaved images and capturer errors
    are each named; an empty list means the batch is whole."""
    degradations = []
    by_view = {r.get("view"): r for r in results if isinstance(r, dict)}
    for name in expected_views:
        r = by_view.get(name)
        if r is None:
            degradations.append(Degradation(
                "capability_gap", f"capture:{name}",
                f"view {name} missing from capture batch results"))
            continue
        if r.get("error"):
            degradations.append(Degradation(
                "capability_gap", f"capture:{name}",
                f"view {name} capturer error: {r['error']}"))
        for kind in ("clean", "som"):
            if not r.get(f"{kind}_saved") or not r.get(f"{kind}_path"):
                degradations.append(Degradation(
                    "capability_gap", f"capture:{name}",
                    f"view {name} {kind} image not saved "
                    "(path alone is not proof of a written file)"))
    for name in sorted(set(by_view) - set(expected_views)):
        degradations.append(Degradation(
            "capability_gap", f"capture:{name}",
            f"unexpected view {name} in capture batch results"))
    return degradations


# --- Camera adjustment receipt (increment 10, eighteenth concept) ---
# The external CameraDirector resolves occlusion by trying yaw
# offsets, then degrading to the farthest unoccluded distance, and
# falls back through entrance-wall / interior-zone selection tiers
# — all silently. The search itself is adopted (deterministic
# candidate order, clearance buffer); the silence is not. Every
# deviation from the standard four-view placement is recorded on
# the view and named in the plan degradations, so the critique
# receipt states which evidence was gathered from a moved camera.

EXPECTED_VIEWS = ("entrance_eye", "aerial", "interior_out",
                  "facade_closeup")

# Interior-zone scoring weights from the source concept. These are
# conventions, not measurements: named here so a change is a
# visible decision, and the chosen zone + score go in the receipt.
INTERIOR_DAYLIGHT_WEIGHTS = {"high": 10, "diffused_only": 6,
                             "low": 2, "none": 0}
INTERIOR_SCENIC_WEIGHT = 8
INTERIOR_MAIN_ENTRANCE_WEIGHT = 4
INTERIOR_EXTERIOR_WALL_WEIGHT = 3


def adjust_camera(view: CameraView, reason: str,
                  position_m: tuple = None,
                  look_at_m: tuple = None):
    """Move a planned camera, recording why. Returns (view,
    degradation). Occlusion yaw search, terrain snap and distance
    degradation all go through here — never a silent edit."""
    if not reason.strip():
        raise ValueError("camera adjustment needs a stated reason")
    from dataclasses import replace
    moved = replace(
        view,
        position_m=position_m or view.position_m,
        look_at_m=look_at_m or view.look_at_m,
        adjustments=view.adjustments + (reason,))
    return moved, Degradation(
        "camera_adjusted", f"camera_{view.name}",
        f"view {view.name} deviates from standard placement: "
        f"{reason}")


def validate_camera_plan(plan: CameraPlan,
                         expected: tuple = EXPECTED_VIEWS) -> list:
    """Name missing/duplicate views. The source concept returned an
    empty array on invalid bounds with no receipt at all; an empty
    or partial plan must say so, view by view."""
    degradations = []
    names = [v.name for v in plan.views]
    for name in expected:
        if name not in names:
            degradations.append(Degradation(
                "capability_gap", f"camera_{name}",
                f"standard view {name} missing from camera plan; "
                "review evidence is incomplete"))
    for name in sorted(set(names)):
        if names.count(name) > 1:
            degradations.append(Degradation(
                "capability_gap", f"camera_{name}",
                f"view {name} appears {names.count(name)} times"))
    return degradations


def choose_interior_zone(candidates: list):
    """Pick the interior-out zone by stated scoring, naming any
    fallback. candidates: [{id, daylight_priority, area_m2,
    has_scenic_anchor, has_main_entrance, touches_exterior}].
    Returns (chosen_or_None, degradations). Ties break by area
    then id (deterministic). Choosing a non-high-daylight zone is
    a named fallback, not a silent substitution; no candidate at
    all is a named gap."""
    if not candidates:
        return None, [Degradation(
            "capability_gap", "camera_interior",
            "no interior zone candidates; interior viewpoint "
            "skipped")]
    def score(c):
        return (INTERIOR_DAYLIGHT_WEIGHTS.get(
                    c.get("daylight_priority"), 0)
                + (INTERIOR_SCENIC_WEIGHT
                   if c.get("has_scenic_anchor") else 0)
                + (INTERIOR_MAIN_ENTRANCE_WEIGHT
                   if c.get("has_main_entrance") else 0)
                + (INTERIOR_EXTERIOR_WALL_WEIGHT
                   if c.get("touches_exterior") else 0))
    ranked = sorted(candidates,
                    key=lambda c: (-score(c), -c.get("area_m2", 0.0),
                                   str(c.get("id"))))
    chosen = ranked[0]
    degradations = []
    if chosen.get("daylight_priority") != "high":
        degradations.append(Degradation(
            "camera_adjusted", "camera_interior",
            f"interior view falls back to zone {chosen.get('id')} "
            f"(daylight {chosen.get('daylight_priority')}, score "
            f"{score(chosen)}); no daylight-high zone available — "
            "daylight evidence from this view is weaker"))
    return chosen, degradations


# --- Deterministic-first visual review gate (increment 130) -------
# Adopted item 2 of the 2026-12-28 external aesthetic files
# evaluation: run the deterministic facade checks BEFORE spending
# BYOK vision calls, so a flaw a measurement already names does not
# burn VLM money to rediscover.  Adapted, not adopted as proposed:
# the source chain was L1 failure -> fast automatic patch -> VLM ->
# server-recomputed score -> iterate.  Parti rejects the automatic
# patch, the merged score and the uncalibrated hard gate (see
# parti.aesthetic_checks); what survives is only the ORDER and the
# spend decision, returned as a receipt for the caller.  Warnings
# exist solely against lines the caller or the StyleDNA declared --
# with nothing declared the gate measures and clears, it does not
# invent a line to block on.  A not-measurable check is named and
# does not block: absence of measurement is not a measured flaw.
# The caller may explicitly proceed despite warnings; the override
# is recorded by name, never silent.  This function calls no vision
# model and executes no patch.

VISUAL_REVIEW_GATE_SCHEMA = "parti-visual-review-gate-v1"


def visual_review_gate(scene, thresholds=None, style_dna=None,
                       views: int = 4, images_per_view: int = 2,
                       rounds: int = 1, max_vision_calls=None,
                       proceed_despite_warnings: bool = False,
                       floor_heights_m=None) -> dict:
    """Decide whether BYOK vision review may spend calls yet.

    Returns a receipt whose ``decision`` is one of
    ``clear_for_vlm``, ``clear_with_named_override``,
    ``blocked_deterministic_warnings_named`` or
    ``blocked_vision_call_cap``.  Blocked receipts state
    ``vision_calls_planned: 0`` and the calls saved; clear
    receipts carry the ``estimate_review_cost`` count.  No merged
    score, no pass/fail on the design: the gate orders spend, it
    does not grade architecture.
    """
    from .aesthetic_checks import (aesthetic_checks_receipt,
                                   style_declared_thresholds)
    for name, value in (("views", views),
                        ("images_per_view", images_per_view),
                        ("rounds", rounds)):
        if isinstance(value, bool) or not isinstance(value, int) \
                or value < 1:
            raise ValueError(f"{name} must be a positive int, "
                             f"got {value!r}")
    if max_vision_calls is not None and (
            isinstance(max_vision_calls, bool)
            or not isinstance(max_vision_calls, int)
            or max_vision_calls < 1):
        raise ValueError("max_vision_calls must be a positive int "
                         f"or None, got {max_vision_calls!r}")
    if not isinstance(proceed_despite_warnings, bool):
        raise ValueError("proceed_despite_warnings must be a bool, "
                         f"got {proceed_despite_warnings!r}")
    if thresholds is not None and not isinstance(thresholds, dict):
        raise ValueError("thresholds must be a dict or None")

    declared = {}
    provenance = {}
    style_unset_named = []
    if style_dna is not None:
        style = style_declared_thresholds(style_dna)
        for key, value in style["thresholds"].items():
            declared[key] = value
            provenance[key] = f"style_declared:{style['style_id']}"
        style_unset_named = style["unset_named"]
    for key, value in (thresholds or {}).items():
        declared[key] = value
        provenance[key] = "caller_declared"

    receipt = aesthetic_checks_receipt(
        scene, thresholds=declared or None,
        floor_heights_m=floor_heights_m)
    warnings = receipt["warnings"]
    not_measurable = sorted(
        name for name, row in receipt["checks"].items()
        if row["status"].startswith("not_measurable"))
    cost = estimate_review_cost(views=views,
                                images_per_view=images_per_view,
                                rounds=rounds)
    planned = cost["vision_calls"]

    blocking = []
    if warnings and not proceed_despite_warnings:
        blocking.append("deterministic_warnings_named")
    if max_vision_calls is not None and planned > max_vision_calls:
        blocking.append("vision_call_cap_exceeded")

    if "deterministic_warnings_named" in blocking:
        decision = "blocked_deterministic_warnings_named"
    elif blocking:
        decision = "blocked_vision_call_cap"
    elif warnings:
        decision = "clear_with_named_override"
    else:
        decision = "clear_for_vlm"
    blocked = decision.startswith("blocked")

    return {
        "schema": VISUAL_REVIEW_GATE_SCHEMA,
        "source": ("external aesthetic files forwarded by Navi "
                   "2026-12-28, adoption item 2 (deterministic "
                   "checks before VLM spend), adapted: order and "
                   "spend decision only; automatic patch, merged "
                   "score and uncalibrated hard gates rejected"),
        "decision": decision,
        "blocking_reasons": blocking,
        "thresholds_applied": declared,
        "threshold_provenance": provenance,
        "style_unset_named": style_unset_named,
        "deterministic_warnings": warnings,
        "not_measurable_named": not_measurable,
        "check_statuses": {
            name: row["status"]
            for name, row in receipt["checks"].items()},
        "override": {
            "proceed_despite_warnings":
                proceed_despite_warnings,
            "applied": decision == "clear_with_named_override",
        },
        "vision_cost_estimate": cost,
        "max_vision_calls": max_vision_calls,
        "vision_calls_planned": 0 if blocked else planned,
        "vision_calls_saved_by_gate": planned if blocked else 0,
        "next_step": (
            "fix the named deterministic warnings (or re-declare "
            "the line) and re-run the gate, or pass "
            "proceed_despite_warnings=True to spend anyway with "
            "the override recorded; no patch is auto-executed"
            if decision
            == "blocked_deterministic_warnings_named" else
            "raise max_vision_calls or reduce views/images/rounds; "
            "the gate does not silently trim the review plan"
            if decision == "blocked_vision_call_cap" else
            "caller may now spend the planned BYOK vision calls; "
            "critique stays itemised per dimension, proposals "
            "need caller confirmation"),
        "boundary": (
            "the gate orders spend only: warnings are against "
            "caller/style-declared lines, not aesthetic truth; "
            "nothing declared means measured-only and clear; "
            "not-measurable checks are named and never block; "
            "no vision model was called here and no design "
            "grade is issued"),
    }


# --- Per-dimension rating anchors (increment 131) ------------------
# Adopted item 6 of the 2026-12-28 external aesthetic files
# evaluation: the source vlm_critique_prompt anchored ONE merged
# score in four numeric bands (publication-grade / professional
# baseline / CG-looking / failing).  The architectural meaning per
# band is the good part; the merged number is not.  Adapted here as
# per-dimension qualitative anchors for the six rubric dimensions:
# each dimension gets strong / acceptable / weak descriptions of
# what the reviewer should SEE, so two models (or one model across
# rounds) rate against the same stated evidence instead of private
# taste.  Deliberately NO numeric bands are attached to the levels:
# a band boundary would be an uncalibrated threshold wearing an
# anchor's clothes, and the per-dimension 0..10 score stays a
# separate, itemised judgement that must never be averaged into a
# total.  Two source disciplines are kept verbatim in spirit: no
# courtesy inflation, and judge against the declared style intent
# (do not punish an organic building for lacking an orthogonal
# grid).  Anchors describe evidence, not truth: a weak rating names
# what was seen, it does not prove the design is bad, and a
# dimension the captures do not show must be named unseen, never
# rated from imagination.

RATING_LEVELS = ("strong", "acceptable", "weak")

RATING_ANCHORS = {
    "entrance_presence": {
        "strong": "the entrance is findable from the street without "
                  "searching: a legible threshold sequence (approach, "
                  "cover or recess, door) with scale and light that "
                  "mark arrival, neither shouting nor hiding",
        "acceptable": "the entrance can be found and reads as an "
                      "entrance, but the threshold is thin: little "
                      "cover, weak contrast with the wall, or an "
                      "approach that does not prepare arrival",
        "weak": "the door is indistinguishable from other openings "
                "or reads as a service hatch; a visitor would "
                "hesitate, and nothing in scale, cover or light "
                "says enter here",
    },
    "facade_rhythm": {
        "strong": "openings and solids follow a readable order with "
                  "deliberate variation: bays, floor lines or a "
                  "declared counter-rhythm organise the wall, and "
                  "exceptions look intended rather than accidental",
        "acceptable": "a basic order is present but monotonous or "
                      "slightly ragged: repetition without "
                      "hierarchy, or a few openings that break the "
                      "pattern without earning it",
        "weak": "openings look scattered or mechanically stamped: "
                "no bay structure, floor lines that fight the "
                "openings, or a long blank run that reads as "
                "unfinished rather than calm",
    },
    "massing_site_fit": {
        "strong": "the volumes answer the site: heights step or "
                  "hold for a stated reason, outdoor space is "
                  "shaped rather than leftover, and the building "
                  "meets ground and neighbours without awkward "
                  "remainders",
        "acceptable": "the massing sits plausibly on the site but "
                      "outdoor space is residual, or one volume "
                      "ignores the street, slope or neighbour it "
                      "faces",
        "weak": "the building looks dropped rather than placed: "
                "volumes collide or float, leftover slivers pass "
                "for outdoor space, and the ground contact reads "
                "unresolved",
    },
    "daylight_feel": {
        "strong": "main rooms visibly borrow real daylight: "
                  "openings are placed and sized for the rooms "
                  "behind them, depth is tempered by section or "
                  "courtyard, and glare-prone glass is shaded",
        "acceptable": "daylight reaches the main rooms but deep or "
                      "single-aspect areas remain, or shading is "
                      "absent where the glass plainly needs it",
        "weak": "interiors read as artificially lit boxes: small "
                "or misplaced openings, deep plan with no "
                "borrowed light, or unshaded glass that trades "
                "daylight for glare",
    },
    "proportion": {
        "strong": "parts relate calmly: floor heights, opening "
                  "shapes and roof or crown agree with the whole, "
                  "and no element looks stretched, squashed or "
                  "borrowed from another building",
        "acceptable": "proportions are workable with one strained "
                      "relationship, such as a crown too heavy for "
                      "the shaft or openings at odds with floor "
                      "height",
        "weak": "the building fights itself: squat or spindly "
                "volumes, openings whose shape contradicts the "
                "structure, or a roof that sits on rather than "
                "belongs to the walls",
    },
    "material_coherence": {
        "strong": "few materials, each with a job: wall, base, "
                  "crown and openings are distinguishable by "
                  "material logic, junctions look buildable, and "
                  "texture scale suits viewing distance",
        "acceptable": "materials are compatible but the hierarchy "
                      "is muddy: one material too many, or "
                      "junctions that would need apology details "
                      "to build",
        "weak": "materials compete or lie: cladding patterns at "
                "the wrong scale, stone or timber pretending to "
                "span, or surfaces whose meeting no builder "
                "could resolve as drawn",
    },
}

VISUAL_REVIEW_PROMPT_SCHEMA = "parti-visual-review-prompt-v1"

# Numeric bands and merged-grade vocabulary must never creep back
# into anchor text; validate_rating_anchors enforces this by name.
_ANCHOR_BANNED = ("overall_score", "pass_threshold", "total_score",
                  "average", "weighted")


def validate_rating_anchors(anchors=None) -> dict:
    """Check anchor coverage and discipline; return the anchors.

    Exactly the rubric dimensions, exactly the three levels each,
    non-empty distinct descriptions, and no numeric score bands or
    merged-grade vocabulary.  A missing dimension is named, never
    silently unanchored; an unknown one is rejected rather than
    rated against a rubric Parti does not have."""
    import re
    anchors = RATING_ANCHORS if anchors is None else anchors
    if not isinstance(anchors, dict):
        raise ValueError("rating anchors must be an object keyed "
                         "by rubric dimension")
    errs = []
    for dim in RUBRIC_DIMENSIONS:
        if dim not in anchors:
            errs.append(f"dimension {dim!r} has no rating anchors")
    for dim in sorted(set(anchors) - set(RUBRIC_DIMENSIONS)):
        errs.append(f"unknown rubric dimension {dim!r} in anchors")
    for dim, levels in anchors.items():
        if dim not in RUBRIC_DIMENSIONS:
            continue
        if not isinstance(levels, dict) \
                or set(levels) != set(RATING_LEVELS):
            errs.append(
                f"anchors[{dim!r}] must carry exactly "
                f"{list(RATING_LEVELS)}")
            continue
        seen = set()
        for level in RATING_LEVELS:
            text = levels[level]
            if not isinstance(text, str) or not text.strip():
                errs.append(f"anchors[{dim!r}][{level!r}] is empty")
                continue
            if text.strip() in seen:
                errs.append(
                    f"anchors[{dim!r}] repeats one description for "
                    "two levels; levels must describe different "
                    "evidence")
            seen.add(text.strip())
            if re.search(r"\d", text):
                errs.append(
                    f"anchors[{dim!r}][{level!r}] carries a number; "
                    "anchors are qualitative evidence, numeric "
                    "bands are uncalibrated thresholds")
            for banned in _ANCHOR_BANNED:
                if banned in text.lower():
                    errs.append(
                        f"anchors[{dim!r}][{level!r}] mentions "
                        f"{banned!r}; no merged grade vocabulary")
    if errs:
        raise ValueError("invalid rating anchors: "
                         + "; ".join(errs))
    return anchors


def build_visual_review_prompt(style_intent=None,
                               dimensions=None) -> dict:
    """Assemble the BYOK vision-review prompt from the anchors.

    Returns a receipt {schema, prompt, dimensions_included,
    dimensions_omitted_named, style_intent_declared, boundary}.
    ``style_intent`` is the caller's declared intent, carried
    verbatim; when absent the prompt says so and forbids inventing
    one.  ``dimensions`` may narrow the rubric explicitly; omitted
    dimensions are named in the receipt, unknown or duplicated
    ones rejected.  The prompt asks for itemised scores AND the
    anchor level each score was judged against, Set-of-Mark ids
    for every annotation, and proposals with reasons that execute
    nothing until the architect confirms."""
    anchors = validate_rating_anchors()
    if dimensions is None:
        included = list(RUBRIC_DIMENSIONS)
    else:
        if not isinstance(dimensions, (list, tuple)) \
                or not dimensions:
            raise ValueError("dimensions must be a non-empty list "
                             "or None for the full rubric")
        unknown = [d for d in dimensions
                   if d not in RUBRIC_DIMENSIONS]
        if unknown:
            raise ValueError(
                f"unknown rubric dimension(s) {unknown}; known: "
                f"{list(RUBRIC_DIMENSIONS)}")
        if len(set(dimensions)) != len(dimensions):
            raise ValueError("dimensions contains duplicates; "
                             "each dimension is rated once")
        included = [d for d in RUBRIC_DIMENSIONS
                    if d in dimensions]
    omitted = [d for d in RUBRIC_DIMENSIONS if d not in included]
    if style_intent is not None and (
            not isinstance(style_intent, str)
            or not style_intent.strip()):
        raise ValueError("style_intent must be non-empty text or "
                         "None when no intent is declared")

    lines = [
        "You are reviewing architectural design captures as a "
        "senior architect. Rate only what the captures show; a "
        "dimension the captures do not show must be named unseen "
        "in critique_summary, never rated from imagination.",
        "No courtesy inflation: a polite high rating for weak "
        "evidence is a false receipt. Judge against the declared "
        "style intent below, not against your own taste; do not "
        "punish a building for lacking features its declared "
        "intent never promised.",
    ]
    if style_intent is None:
        lines.append(
            "Declared style intent: NONE supplied. Judge against "
            "the intent visible in the design itself and name "
            "that assumption; do not invent a style for it.")
    else:
        lines.append(
            f"Declared style intent (caller's words, verbatim): "
            f"{style_intent.strip()}")
    lines.append(
        "For each dimension below, first choose the anchor level "
        "(strong / acceptable / weak) whose description matches "
        "the evidence, then give a separate per-dimension score. "
        "Scores stay itemised: never average them, never emit an "
        "overall_score, total_score, grade or pass_threshold; "
        "those keys are rejected by name.")
    for dim in included:
        lines.append(f"\nDimension: {dim}")
        for level in RATING_LEVELS:
            lines.append(f"  {level}: {anchors[dim][level]}")
    lines.append(
        "\nReply with one JSON object: dimension_scores "
        "(dimension -> score), dimension_ratings (dimension -> "
        "strong|acceptable|weak, the anchor you judged against), "
        "critique_summary, visual_annotations_3d (each with a "
        "Set-of-Mark target_id from the labelled image, severity "
        "low|medium|high and a non-empty label naming the "
        "finding), proposed_tool_calls (each with tool, args "
        "and a mandatory reason). Unknown fields anywhere are "
        "rejected by name, never silently dropped. Proposals are "
        "not executed; the architect confirms before anything "
        "changes.")
    return {
        "schema": VISUAL_REVIEW_PROMPT_SCHEMA,
        "source": ("external aesthetic files forwarded by Navi "
                   "2026-12-28, adoption item 6 (per-dimension "
                   "rating anchors), adapted: qualitative "
                   "strong/acceptable/weak evidence per rubric "
                   "dimension; the source's single numeric score "
                   "bands and merged overall grade rejected"),
        "prompt": "\n".join(lines),
        "dimensions_included": included,
        "dimensions_omitted_named": omitted,
        "style_intent_declared": style_intent is not None,
        "boundary": (
            "anchors describe evidence to look for, not aesthetic "
            "truth, and carry no numeric bands; ratings from "
            "different models remain opinions to compare item by "
            "item, never averaged into a total; this builder "
            "calls no vision model and spends no BYOK calls -- "
            "run visual_review_gate before spending"),
    }

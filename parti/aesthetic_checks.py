"""Deterministic facade aesthetic checks (increment 124).

Source: eight external aesthetic files forwarded by Navi on
2026-12-28, evaluated in
``proactivity/parti-aesthetic-files-eval-2026-12-28.md`` (outside
the repo) and reviewed by Mlin.  Adapted, not adopted wholesale:
the external chain centred on an overall score, a pass threshold
and automatic patch iteration, all of which Parti rejects by name
(increments 5/8).  What survives is four deterministic measurements
the existing evaluation did not have:

- homogeneous facade run (longest same-plane, same-material-slot
  visible exterior-wall run, metres);
- facade depth planes (visible wall planes per facade direction);
- facade material share by material slot (the external 70/20/10
  claim is a comparison target only when a caller declares it);
- ground-floor / standard-floor height ratio;
- facade closure existence (increment 126, third adoption item):
  coping/cornice or parapet evidence at the wall top and
  plinth/base evidence at the wall foot, per building.  This
  closes the MISSING_CLOSURE naming gap from increment 125 --
  existence only, never a quality judgement: a plinth-less
  concrete or high-tech facade is a style decision, so absence
  warns only when a caller declares require_top_closure /
  require_base_closure.
- UV module scale (increment 128, fifth adoption item): the
  declared triplanar tile module per tectonic-kit binding,
  checked for internal consistency (same semantic material,
  same tile) and, only when a caller declares uv_tile_range_m,
  against that range.  This closes the UV_SCALE naming gap
  from increment 125 -- Parti has no real-world module truth
  to compare against and invents none: the tile values are
  declared starting parameters (requested, not yet applied by
  a UE master material), so the check measures declared-module
  consistency, not rendered texel density.
- declared style intent (increment 129, sixth adoption item):
  StyleDNA ``max_materials`` / ``preferred_entry_cue`` (or the
  same names as caller thresholds) checked against the compiled
  scene -- distinct semantic materials bound by the tectonic
  kits, and presence of the one named entry cue.  Declaration
  only: generation does not prune materials or build the cue,
  the 13 presets leave both fields unset as a named gap rather
  than inventing values, and absence warns only against a
  declaration.

Calibration status is part of every receipt: the external numbers
(15-20 m homogeneous facade, >= 3 depth planes, 70/20/10 material
share, ground floor >= 1.15x) are uncalibrated claims, not Parti
thresholds.  Nothing here has a default threshold, nothing fails,
nothing is scored.  A caller may declare thresholds (opt-in, the
same discipline as massing limits); exceeding a declared threshold
produces a named warning, never a hard gate and never a deduction.
``preset_aesthetic_distribution`` measures all 13 style presets on
one declared baseline scene so a future line can be set from data
instead of from the external claim.
"""
from __future__ import annotations

import math
import re
from collections import defaultdict
from statistics import median

from .aesthetic_taxonomy import (AESTHETIC_CHECK_LAYERS,
                                 ENTRY_CUE_CATEGORIES, LAYERS)
from .compile import MATERIAL_SLOTS

AESTHETIC_CHECKS_SCHEMA = "parti-aesthetic-checks-v1"
AESTHETIC_DISTRIBUTION_SCHEMA = "parti-aesthetic-distribution-v1"

_SOURCE = {
    "origin": ("external aesthetic files forwarded by Navi "
               "2026-12-28 (AestheticStandard.md and companions), "
               "adapted after critical evaluation; Mlin reviewed "
               "the adoption list"),
    "adapted": ("four deterministic measurements only; named "
                "warnings against caller-declared thresholds"),
    "rejected": ("overall score, pass threshold, weighted "
                 "deduction arithmetic, automatic patch "
                 "iteration, uncalibrated thresholds as hard "
                 "gates, new dependencies, the uncompiled C++ "
                 "validator as-is"),
    "external_claims_uncalibrated": {
        "homogeneous_facade_run_m": "15-20",
        "facade_depth_planes_min": 3,
        "material_share": "70/20/10",
        "ground_floor_ratio_min": 1.15,
    },
}

# Measurement conventions (declared, not aesthetic thresholds):
# a visible wall plane counts as a depth plane only when it carries
# at least this much visible area and frontage, so reveal cheeks
# and arch-segment slivers do not inflate the count.
_MIN_PLANE_AREA_M2 = 2.0
_MIN_PLANE_FRONTAGE_M = 1.0
_PLANE_BUCKET_M = 0.02
_RUN_GAP_MERGE_M = 0.02
_MAX_GRID_CELLS = 4_000_000
_FACADE_FACE_KINDS = ("exterior_wall", "plinth", "parapet", "gable")
_FLOOR_TOKEN = re.compile(r":f(\d+):")

_THRESHOLD_KEYS = ("max_homogeneous_run_m", "min_depth_planes",
                   "material_share_targets",
                   "material_share_tolerance",
                   "min_ground_floor_ratio",
                   "require_top_closure", "require_base_closure",
                   "require_entry_cue", "uv_tile_range_m",
                   "max_materials", "preferred_entry_cue")


def _validate_scene(scene) -> None:
    for attr in ("shells", "sweeps", "instances"):
        if not isinstance(getattr(scene, attr, None), list):
            raise ValueError(
                f"scene.{attr} must be a list to run aesthetic "
                f"checks, got "
                f"{type(getattr(scene, attr, None)).__name__}")


def _validate_thresholds(thresholds) -> dict:
    if thresholds is None:
        return {}
    if not isinstance(thresholds, dict):
        raise ValueError(
            "thresholds must be a dict of declared limits or "
            f"None, got {type(thresholds).__name__}")
    unknown = sorted(set(thresholds) - set(_THRESHOLD_KEYS))
    if unknown:
        raise ValueError(
            f"unknown aesthetic threshold keys {unknown}; "
            f"declared keys are {list(_THRESHOLD_KEYS)}")
    out = {}
    for key in ("max_homogeneous_run_m", "min_ground_floor_ratio",
                "material_share_tolerance"):
        if key in thresholds:
            value = thresholds[key]
            if isinstance(value, bool) \
                    or not isinstance(value, (int, float)) \
                    or not math.isfinite(value) or value <= 0:
                raise ValueError(
                    f"threshold {key} must be a positive finite "
                    f"number, got {value!r}")
            out[key] = float(value)
    if "min_depth_planes" in thresholds:
        value = thresholds["min_depth_planes"]
        if isinstance(value, bool) or not isinstance(value, int) \
                or value < 1:
            raise ValueError(
                "threshold min_depth_planes must be an integer "
                f">= 1, got {value!r}")
        out["min_depth_planes"] = value
    if "material_share_targets" in thresholds:
        targets = thresholds["material_share_targets"]
        if not isinstance(targets, dict) or not targets:
            raise ValueError(
                "threshold material_share_targets must be a "
                "non-empty dict of slot name -> share")
        clean = {}
        for name, share in targets.items():
            if name not in MATERIAL_SLOTS.values():
                raise ValueError(
                    f"material_share_targets names unknown slot "
                    f"{name!r}; slots are "
                    f"{sorted(MATERIAL_SLOTS.values())}")
            if isinstance(share, bool) \
                    or not isinstance(share, (int, float)) \
                    or not math.isfinite(share) \
                    or not 0.0 < share < 1.0:
                raise ValueError(
                    f"material_share_targets[{name!r}] must be "
                    f"a share in (0, 1), got {share!r}")
            clean[name] = float(share)
        if "material_share_tolerance" not in out:
            raise ValueError(
                "material_share_targets requires a declared "
                "material_share_tolerance; Parti invents no "
                "default tolerance")
        out["material_share_targets"] = clean
    elif "material_share_tolerance" in out:
        raise ValueError(
            "material_share_tolerance without "
            "material_share_targets declares nothing")
    if "uv_tile_range_m" in thresholds:
        value = thresholds["uv_tile_range_m"]
        if not isinstance(value, (list, tuple)) \
                or len(value) != 2 or any(
                    isinstance(v, bool)
                    or not isinstance(v, (int, float))
                    or not math.isfinite(v) or v <= 0
                    for v in value) or value[0] > value[1]:
            raise ValueError(
                "threshold uv_tile_range_m must be "
                "[min_m, max_m] with 0 < min_m <= max_m, got "
                f"{value!r}; Parti invents no default tile "
                "range")
        out["uv_tile_range_m"] = [float(value[0]),
                                  float(value[1])]
    for key in ("require_top_closure", "require_base_closure",
                "require_entry_cue"):
        if key in thresholds:
            if thresholds[key] is not True:
                raise ValueError(
                    f"threshold {key} must be True when declared "
                    "(absence is a style decision until a "
                    "caller requires it); omit the key "
                    f"to not require it, got {thresholds[key]!r}")
            out[key] = True
    if "max_materials" in thresholds:
        value = thresholds["max_materials"]
        if isinstance(value, bool) \
                or not isinstance(value, int) or value < 1:
            raise ValueError(
                "threshold max_materials must be an integer "
                f">= 1 when declared, got {value!r}; omit the "
                "key to declare no material-count line")
        out["max_materials"] = value
    if "preferred_entry_cue" in thresholds:
        value = thresholds["preferred_entry_cue"]
        if value not in ENTRY_CUE_CATEGORIES:
            raise ValueError(
                "threshold preferred_entry_cue must name one "
                "measurable cue category "
                f"{list(ENTRY_CUE_CATEGORIES)}, got {value!r}; "
                "a cue the check cannot see must not be "
                "declared as if it could")
        out["preferred_entry_cue"] = value
    return out


def style_declared_thresholds(dna) -> dict:
    """StyleDNA declarations -> aesthetic thresholds (inc. 129).

    Only declared fields become thresholds; unset fields are
    named in ``unset_named`` instead of acquiring a default.
    The receipt states the boundary: these declarations are
    checked against a compiled scene, generation does not
    enforce them (see the capability gaps in parti.style).
    """
    errs = dna.validate()
    if errs:
        raise ValueError("invalid style DNA: " + "; ".join(errs))
    thresholds = {}
    unset = []
    if dna.max_materials:
        thresholds["max_materials"] = dna.max_materials
    else:
        unset.append("max_materials")
    if dna.preferred_entry_cue:
        thresholds["preferred_entry_cue"] = \
            dna.preferred_entry_cue
    else:
        unset.append("preferred_entry_cue")
    return {
        "style_id": dna.id,
        "thresholds": thresholds,
        "unset_named": unset,
        "basis": ("declaration only: max_materials counts "
                  "distinct semantic materials bound by the "
                  "tectonic kits and preferred_entry_cue names "
                  "one measurable entry cue; neither is "
                  "enforced at generation, and an unset field "
                  "declares no line"),
    }


def _vertical_facade_faces(scene) -> list:
    """Vertical facade shell faces with plane/tangent geometry.

    Coordinates are the scene frame (UE cm, x east, y south,
    z up); measurements are converted to metres.  A face's
    direction is its outward normal angle rounded to the nearest
    degree, its plane offset is the signed distance of its
    centroid along that normal, and its tangent interval is the
    projection of its vertices.  Non-rectangular faces (arch
    spandrels) enter by their bounding rectangle; that
    approximation is named in the receipt basis.

    Returns ``(faces, interior_facing_excluded)``: a wall box's
    back face points into the building, and in its own direction
    group nothing covers it, so faces whose normal points toward
    their building's bounding-box centre are excluded and
    counted.  Courtyard-facing walls point away from the centre
    of the whole building and stay.
    """
    centres = {}
    for shell in scene.shells:
        vertices = getattr(shell, "vertices_cm", None)
        if not isinstance(vertices, list) or not vertices:
            continue
        lo = [min(p[k] for p in vertices) / 100.0 for k in range(2)]
        hi = [max(p[k] for p in vertices) / 100.0 for k in range(2)]
        prev = centres.get(shell.building_id)
        if prev is None:
            centres[shell.building_id] = (lo, hi)
        else:
            centres[shell.building_id] = (
                [min(prev[0][k], lo[k]) for k in range(2)],
                [max(prev[1][k], hi[k]) for k in range(2)])
    centres = {building: ((lo[0] + hi[0]) / 2.0,
                          (lo[1] + hi[1]) / 2.0)
               for building, (lo, hi) in centres.items()}
    faces = []
    interior_facing_excluded = 0
    for shell in scene.shells:
        vertices = getattr(shell, "vertices_cm", None)
        shell_faces = getattr(shell, "faces", None)
        if not isinstance(vertices, list) \
                or not isinstance(shell_faces, list):
            raise ValueError(
                f"shell {getattr(shell, 'id', '?')!r} must carry "
                "vertices_cm and faces lists")
        for face in shell_faces:
            if face.kind not in _FACADE_FACE_KINDS:
                continue
            pts = [vertices[i] for i in face.vertices]
            nx = ny = nz = 0.0
            for a, b in zip(pts, pts[1:] + pts[:1]):
                nx += (a[1] - b[1]) * (a[2] + b[2])
                ny += (a[2] - b[2]) * (a[0] + b[0])
                nz += (a[0] - b[0]) * (a[1] + b[1])
            mag = math.sqrt(nx * nx + ny * ny + nz * nz)
            if mag <= 0:
                continue
            if abs(nz / mag) > 0.1:
                continue  # not vertical
            angle = round(math.degrees(math.atan2(ny, nx))) % 360
            rad = math.radians(angle)
            normal = (math.cos(rad), math.sin(rad))
            cx = sum(p[0] for p in pts) / len(pts) / 100.0
            cy = sum(p[1] for p in pts) / len(pts) / 100.0
            tangent = [(-normal[1] * p[0] / 100.0
                        + normal[0] * p[1] / 100.0) for p in pts]
            centre = centres.get(shell.building_id)
            if centre is not None and (
                    normal[0] * (cx - centre[0])
                    + normal[1] * (cy - centre[1])) < -0.01:
                interior_facing_excluded += 1
                continue
            faces.append({
                "building_id": shell.building_id,
                "kind": face.kind,
                "slot": face.material_slot,
                "angle_deg": angle,
                "offset_m": normal[0] * cx + normal[1] * cy,
                "t0": min(tangent), "t1": max(tangent),
                "z0": min(p[2] for p in pts) / 100.0,
                "z1": max(p[2] for p in pts) / 100.0,
                "semantic_id": face.semantic_id,
            })
    return faces, interior_facing_excluded


def _visible_cells(faces) -> list:
    """Visible facade cells per (building, direction).

    Shell walls are boxes: every pier/sill box carries a back face
    inside the wall, so raw face planes double-count.  For each
    direction the tangent/z breakpoint grid is decomposed and each
    cell is owned by the outermost face covering it (largest plane
    offset along the outward normal).  Recessed planes (loggia
    backs, entry reveals) stay visible through their openings;
    fully covered back faces own no cells.
    """
    groups = defaultdict(list)
    for face in faces:
        groups[(face["building_id"], face["angle_deg"])].append(face)
    cells = []
    for (building_id, angle), group in sorted(groups.items()):
        ts = sorted({round(f["t0"], 3) for f in group}
                    | {round(f["t1"], 3) for f in group})
        zs = sorted({round(f["z0"], 3) for f in group}
                    | {round(f["z1"], 3) for f in group})
        if (len(ts) - 1) * (len(zs) - 1) > _MAX_GRID_CELLS:
            raise ValueError(
                f"facade direction {angle}deg of building "
                f"{building_id!r} decomposes into more than "
                f"{_MAX_GRID_CELLS} cells; aesthetic checks "
                "refuse rather than approximate silently")
        for t0, t1 in zip(ts, ts[1:]):
            if t1 - t0 < 1e-9:
                continue
            tm = (t0 + t1) / 2.0
            column = [f for f in group
                      if f["t0"] - 1e-9 <= tm <= f["t1"] + 1e-9]
            if not column:
                continue
            for z0, z1 in zip(zs, zs[1:]):
                if z1 - z0 < 1e-9:
                    continue
                zm = (z0 + z1) / 2.0
                owners = [f for f in column
                          if f["z0"] - 1e-9 <= zm <= f["z1"] + 1e-9]
                if not owners:
                    continue
                owner = max(owners, key=lambda f: f["offset_m"])
                cells.append({
                    "building_id": building_id,
                    "angle_deg": angle,
                    "kind": owner["kind"],
                    "slot": owner["slot"],
                    "offset_m": round(owner["offset_m"]
                                      / _PLANE_BUCKET_M)
                    * _PLANE_BUCKET_M,
                    "t0": t0, "t1": t1, "z0": z0, "z1": z1,
                    "area_m2": (t1 - t0) * (z1 - z0),
                })
    return cells


def _union_length(intervals) -> float:
    total = 0.0
    current = None
    for start, end in sorted(intervals):
        if current is None:
            current = [start, end]
        elif start <= current[1] + _RUN_GAP_MERGE_M:
            current[1] = max(current[1], end)
        else:
            total += current[1] - current[0]
            current = [start, end]
    if current is not None:
        total += current[1] - current[0]
    return total


def _longest_run(intervals) -> float:
    best = 0.0
    current = None
    for start, end in sorted(intervals):
        if current is None:
            current = [start, end]
        elif start <= current[1] + _RUN_GAP_MERGE_M:
            current[1] = max(current[1], end)
        else:
            best = max(best, current[1] - current[0])
            current = [start, end]
    if current is not None:
        best = max(best, current[1] - current[0])
    return best


def _slot_name(slot) -> str:
    return MATERIAL_SLOTS.get(slot, f"unknown_slot_{slot}")


def _check(status, value, basis, threshold=None, warning=None):
    row = {"status": status, "value": value, "basis": basis}
    if threshold is not None:
        row["declared_threshold"] = threshold
    if warning is not None:
        row["warning"] = warning
    return row


def _ground_floor_ratio(scene, faces, floor_heights_m):
    """(ratio, basis) or (None, named reason)."""
    if floor_heights_m is not None:
        heights = list(floor_heights_m)
        if len(heights) < 2 or any(
                isinstance(h, bool)
                or not isinstance(h, (int, float))
                or not math.isfinite(h) or h <= 0
                for h in heights):
            raise ValueError(
                "floor_heights_m must declare at least two "
                "positive finite floor heights (ground first), "
                f"got {floor_heights_m!r}")
        ratio = heights[0] / median(heights[1:])
        return ratio, {
            "source": "caller_declared_floor_heights_m",
            "floor_heights_m": [float(h) for h in heights],
            "standard_floor_m": median(heights[1:]),
        }
    extents = {}
    for shell in scene.shells:
        for face in shell.faces:
            if face.kind != "exterior_wall":
                continue
            match = _FLOOR_TOKEN.search(face.semantic_id or "")
            if not match:
                continue
            pts = [shell.vertices_cm[i] for i in face.vertices]
            floor = int(match.group(1))
            lo, hi = extents.get(floor, (math.inf, -math.inf))
            extents[floor] = (
                min(lo, min(p[2] for p in pts) / 100.0),
                max(hi, max(p[2] for p in pts) / 100.0))
    heights = {floor: hi - lo
               for floor, (lo, hi) in sorted(extents.items())
               if hi > lo}
    if 0 not in heights or len(heights) < 2:
        return None, {
            "source": "not_measurable_named",
            "reason": ("scene carries no per-floor exterior-wall "
                       "semantic tokens with an upper floor to "
                       "compare against (form-compiler scenes "
                       "and single-storey scenes land here); "
                       "declare floor_heights_m to measure"),
            "floor_heights_found_m": heights,
        }
    upper = [h for floor, h in heights.items() if floor >= 1]
    ratio = heights[0] / median(upper)
    return ratio, {
        "source": "exterior_wall_floor_semantic_tokens",
        "floor_heights_m": heights,
        "standard_floor_m": median(upper),
        "note": ("floor height is the z extent of that floor's "
                 "exterior-wall faces; plinth below the ground "
                 "floor is not counted"),
    }



_TOP_CLOSURE_SWEEP_KINDS = ("cornice",)
_BASE_CLOSURE_SWEEP_KINDS = ("plinth_trim",)


def _facade_closure(scene):
    """(value, basis, missing_top, missing_base) or (None, ...).

    Existence of closure evidence per building: a cornice sweep
    or parapet face in the upper half of the exterior-wall z
    range counts as top closure; a plinth face or plinth_trim
    sweep in the lower half counts as base closure.  Evidence
    found in the wrong half is listed as misplaced and does not
    count -- a cornice at skirting height is not a coping.  Roof
    and gable faces are reported separately: a sloped roof form
    is not coping evidence and must not silently satisfy the
    check.  The half-height split is a measurement convention,
    not an aesthetic line (a gable wall's eave cornice sits
    below the ridge and still counts).
    """
    wall_z = {}
    face_evidence = defaultdict(list)
    for shell in scene.shells:
        for face in shell.faces:
            pts = [shell.vertices_cm[i] for i in face.vertices]
            if not pts:
                continue
            z0 = min(p[2] for p in pts) / 100.0
            z1 = max(p[2] for p in pts) / 100.0
            if face.kind == "exterior_wall":
                lo, hi = wall_z.get(shell.building_id,
                                    (math.inf, -math.inf))
                wall_z[shell.building_id] = (min(lo, z0),
                                             max(hi, z1))
            elif face.kind in ("parapet", "plinth", "roof",
                               "gable"):
                face_evidence[shell.building_id].append(
                    (face.kind, z0, z1))
    sweep_evidence = defaultdict(list)
    for sweep in scene.sweeps:
        if sweep.kind in _TOP_CLOSURE_SWEEP_KINDS \
                + _BASE_CLOSURE_SWEEP_KINDS:
            path = sweep.path_cm or []
            if not path:
                continue
            sweep_evidence[sweep.building_id].append((
                sweep.kind,
                min(p[2] for p in path) / 100.0,
                max(p[2] for p in path) / 100.0))
    buildings = sorted(set(wall_z) | set(face_evidence)
                       | set(sweep_evidence))
    rows = []
    missing_top, missing_base = [], []
    measurable = 0
    for building in buildings:
        if building not in wall_z:
            rows.append({
                "building_id": building,
                "status": "not_measurable_named",
                "reason": ("no exterior-wall faces, so there is "
                           "no wall top/foot to close")})
            continue
        measurable += 1
        z_lo, z_hi = wall_z[building]
        mid = (z_lo + z_hi) / 2.0
        top, base, misplaced, roof_form = [], [], [], []
        for kind, e0, e1 in (face_evidence.get(building, [])
                             + sweep_evidence.get(building, [])):
            entry = {"kind": kind, "z_m": [round(e0, 3),
                                           round(e1, 3)]}
            if kind in ("cornice", "parapet"):
                (top if e1 >= mid else misplaced).append(entry)
            elif kind in ("plinth", "plinth_trim"):
                (base if e0 <= mid else misplaced).append(entry)
            else:
                roof_form.append(entry)
        def summarise(entries):
            by_kind = {}
            for entry in entries:
                row = by_kind.setdefault(entry["kind"], {
                    "kind": entry["kind"], "count": 0,
                    "z_m": [entry["z_m"][0], entry["z_m"][1]]})
                row["count"] += 1
                row["z_m"][0] = min(row["z_m"][0],
                                    entry["z_m"][0])
                row["z_m"][1] = max(row["z_m"][1],
                                    entry["z_m"][1])
            return [by_kind[k] for k in sorted(by_kind)]

        rows.append({
            "building_id": building,
            "wall_z_m": [round(z_lo, 3), round(z_hi, 3)],
            "top_closure": summarise(top) or "absent_named",
            "base_closure": summarise(base) or "absent_named",
            "misplaced_evidence_not_counted":
                summarise(misplaced),
            "roof_form_present_not_coping_evidence":
                bool(roof_form),
        })
        if not top:
            missing_top.append(building)
        if not base:
            missing_base.append(building)
    basis = {
        "definition": ("per building, top closure = cornice "
                       "sweep or parapet face reaching the "
                       "upper half of the exterior-wall z "
                       "range; base closure = plinth face or "
                       "plinth_trim sweep starting in the lower "
                       "half; wrong-half evidence is named "
                       "misplaced and does not count"),
        "existence_only": ("presence is measured, quality is "
                           "not; absence can be a style "
                           "decision (plinth-less concrete, "
                           "high-tech) and warns only against "
                           "a declared requirement"),
        "roof_form_not_coping": ("roof/gable faces are listed "
                                 "separately and never satisfy "
                                 "top closure by themselves"),
        "buildings": rows,
    }
    if not measurable:
        basis["reason"] = ("no building with exterior-wall "
                           "faces to measure closure on")
        return None, basis, missing_top, missing_base
    value = {
        "buildings_measured": measurable,
        "with_top_closure": measurable - len(missing_top),
        "with_base_closure": measurable - len(missing_base),
    }
    return value, basis, missing_top, missing_base


_ENTRY_CUE_RADIUS_M = 3.0
_ENTRY_COLUMN_RADIUS_M = 4.0
_ENTRY_RECESS_MIN_M = 0.3


def _entry_readability(scene):
    """(value, basis, entrances_without_cue, buildings_no_door).

    Fourth adoption item (increment 127), closing the WEAK_ENTRY
    naming gap from increment 125 the same way facade_closure
    closed MISSING_CLOSURE: existence of named cue categories per
    entrance door, never a readability verdict and never a cue
    score.  A door counts as an entrance only by kit_tag
    ``door_entrance`` -- interior doors never count, and a scene
    with no entrance door names that absence instead of guessing
    which opening is the entry.  Cue categories, each measured
    against declared conventions (radii/recess below are
    measurement conventions, not aesthetic lines):

    - wider_than_median_window: door width strictly greater than
      the median window-assembly width of the same building
      (no windows -> category not measurable, named);
    - entrance_light: a light_entrance instance in the building;
    - canopy_or_porch / steps_or_stoop: instance or sweep whose
      tag/kind/semantic names canopy/porch/portico or step/stoop
      within the cue radius of the door in plan;
    - door_surround_trim: a sweep sharing the door's semantic id
      (the window-trim pattern applied to the door opening);
    - flanking_columns: at least two column instances within the
      column radius in plan (one column is named, not counted);
    - recessed_entry: door centre inset from the building
      exterior-wall bounding box by more than the recess convention;
    - gallery_or_eave_overhead: a perimeter_gallery/eave sweep
      path point within the cue radius in plan.

    What this cannot see is named in the basis: approach path,
    sightlines, signage, colour contrast of the door leaf itself
    and whether a cue is actually visible from the street.
    """
    # Recess is measured against the exterior-wall bbox only:
    # balcony slabs, roof overhangs and plinths protrude past
    # the wall plane and would make every flush door look
    # recessed (measured on the preset baseline, increment 127).
    bbox = {}
    for shell in scene.shells:
        vertices = getattr(shell, "vertices_cm", None)
        if not isinstance(vertices, list) or not vertices:
            continue
        wall_pts = [vertices[i] for face in shell.faces
                    if face.kind == "exterior_wall"
                    for i in face.vertices]
        if not wall_pts:
            continue
        lo = [min(p[k] for p in wall_pts) / 100.0
              for k in range(2)]
        hi = [max(p[k] for p in wall_pts) / 100.0
              for k in range(2)]
        prev = bbox.get(shell.building_id)
        bbox[shell.building_id] = (
            lo if prev is None else
            [min(prev[0][k], lo[k]) for k in range(2)],
            hi if prev is None else
            [max(prev[1][k], hi[k]) for k in range(2)])
    doors = [i for i in scene.instances
             if getattr(i, "kit_tag", None) == "door_entrance"]
    windows = defaultdict(list)
    for inst in scene.instances:
        if getattr(inst, "semantic_role", None) \
                == "window_assembly":
            windows[inst.building_id].append(
                inst.target_bounds_cm[0] / 100.0)
    buildings = sorted(set(bbox)
                       | {d.building_id for d in doors})
    rows = []
    without_cue = []
    for door in sorted(doors, key=lambda d: d.id):
        dx, dy = (door.location_cm[0] / 100.0,
                  door.location_cm[1] / 100.0)
        width_m = door.target_bounds_cm[0] / 100.0
        cues = []
        notes = {}
        med = (median(windows[door.building_id])
               if windows.get(door.building_id) else None)
        if med is None:
            notes["wider_than_median_window"] = (
                "not_measurable_named_no_window_assemblies")
        elif width_m > med:
            cues.append("wider_than_median_window")
        notes["median_window_width_m"] = (
            round(med, 3) if med is not None else None)
        for inst in scene.instances:
            if inst.building_id != door.building_id:
                continue
            tag = f"{inst.kit_tag or ''}:{inst.semantic_id or ''}"
            dist = math.hypot(inst.location_cm[0] / 100.0 - dx,
                              inst.location_cm[1] / 100.0 - dy)
            if "light_entrance" in tag or "light:entrance" in tag:
                if "entrance_light" not in cues:
                    cues.append("entrance_light")
            if dist <= _ENTRY_CUE_RADIUS_M:
                if any(t in tag for t in
                       ("canopy", "porch", "portico")) \
                        and "canopy_or_porch" not in cues:
                    cues.append("canopy_or_porch")
                if any(t in tag for t in ("step", "stoop")) \
                        and "steps_or_stoop" not in cues:
                    cues.append("steps_or_stoop")
        columns = sum(
            1 for inst in scene.instances
            if inst.building_id == door.building_id
            and getattr(inst, "semantic_role", None) == "column"
            and math.hypot(inst.location_cm[0] / 100.0 - dx,
                           inst.location_cm[1] / 100.0 - dy)
            <= _ENTRY_COLUMN_RADIUS_M)
        notes["columns_within_radius"] = columns
        if columns >= 2:
            cues.append("flanking_columns")
        for sweep in scene.sweeps:
            if sweep.building_id != door.building_id:
                continue
            if sweep.semantic_id == door.semantic_id \
                    and "door_surround_trim" not in cues:
                cues.append("door_surround_trim")
            path = sweep.path_cm or []
            near = any(
                math.hypot(p[0] / 100.0 - dx,
                           p[1] / 100.0 - dy)
                <= _ENTRY_CUE_RADIUS_M for p in path)
            if not near:
                continue
            tag = f"{sweep.kind or ''}:{sweep.semantic_id or ''}"
            if any(t in tag for t in
                   ("canopy", "porch", "portico")) \
                    and "canopy_or_porch" not in cues:
                cues.append("canopy_or_porch")
            if any(t in tag for t in ("step", "stoop")) \
                    and "steps_or_stoop" not in cues:
                cues.append("steps_or_stoop")
            if ("gallery" in tag or "eave" in tag) \
                    and "gallery_or_eave_overhead" not in cues:
                cues.append("gallery_or_eave_overhead")
        box = bbox.get(door.building_id)
        if box is None:
            notes["recessed_entry"] = (
                "not_measurable_named_no_exterior_wall_bbox")
        else:
            inset = min(dx - box[0][0], box[1][0] - dx,
                        dy - box[0][1], box[1][1] - dy)
            notes["door_centre_inset_from_bbox_m"] = round(
                inset, 3)
            if inset > _ENTRY_RECESS_MIN_M:
                cues.append("recessed_entry")
        rows.append({
            "building_id": door.building_id,
            "door_id": door.id,
            "door_width_m": round(width_m, 3),
            "door_height_m": round(
                door.target_bounds_cm[2] / 100.0, 3),
            "cue_categories_present": sorted(cues),
            "notes": notes,
        })
        if not cues:
            without_cue.append(door.id)
    no_door = [b for b in buildings
               if b not in {d.building_id for d in doors}]
    basis = {
        "definition": ("per entrance door (kit_tag "
                       "door_entrance only; interior doors "
                       "never count), which named cue "
                       "categories are present; categories "
                       "are listed, never summed into a "
                       "readability score"),
        "measurement_conventions": {
            "cue_radius_m": _ENTRY_CUE_RADIUS_M,
            "column_radius_m": _ENTRY_COLUMN_RADIUS_M,
            "recess_min_inset_m": _ENTRY_RECESS_MIN_M,
            "note": ("radii and recess inset are measurement "
                     "conventions for attributing nearby "
                     "evidence to a door, not aesthetic "
                     "lines"),
        },
        "existence_only": ("cue presence is measured, "
                           "readability from the approach is "
                           "not; a cue-less door can be a "
                           "deliberate quiet entry and warns "
                           "only against a declared "
                           "requirement"),
        "not_seen_named": ("approach path, sightlines, "
                           "signage, door-leaf colour "
                           "contrast and street visibility "
                           "are not measured"),
        "entrances": rows,
        "buildings_without_entrance_door_named": no_door,
    }
    value = {
        "entrances_measured": len(rows),
        "entrances_with_any_cue": len(rows) - len(without_cue),
        "cue_categories_present": sorted(
            {c for row in rows
             for c in row["cue_categories_present"]}),
    }
    return value, basis, without_cue, no_door


def _kit_binding_rows(scene):
    """(kits, rows) or (None, []) when the scene has no kits.

    Shared by uv_module_scale (increment 128) and
    facade_material_count (increment 129) so both read the same
    bindings the same way.  Malformed kit data is a named
    ValueError: a binding that cannot be read must not silently
    drop out of either measurement.
    """
    kits = getattr(scene, "tectonic_kits", None)
    if kits is None or kits == {}:
        return None, []
    if not isinstance(kits, dict):
        raise ValueError(
            "scene.tectonic_kits must be a dict of style_id -> "
            f"kit, got {type(kits).__name__}")
    rows = []
    for style_id in sorted(kits):
        kit = kits[style_id]
        if not isinstance(kit, dict) \
                or not isinstance(kit.get("bindings"), list):
            raise ValueError(
                f"tectonic kit {style_id!r} must be a dict "
                "with a bindings list to measure kit "
                "bindings")
        for binding in kit["bindings"]:
            if not isinstance(binding, dict):
                raise ValueError(
                    f"tectonic kit {style_id!r} binding must "
                    f"be a dict, got {type(binding).__name__}")
            slot_name = binding.get("slot_name")
            semantic = binding.get("semantic")
            tile = binding.get("triplanar_tile_m")
            if not isinstance(slot_name, str) or not slot_name \
                    or not isinstance(semantic, str) \
                    or not semantic:
                raise ValueError(
                    f"tectonic kit {style_id!r} binding needs "
                    "non-empty slot_name and semantic to name "
                    f"its material, got {binding!r}")
            if isinstance(tile, bool) \
                    or not isinstance(tile, (int, float)) \
                    or not math.isfinite(tile) or tile <= 0:
                raise ValueError(
                    f"tectonic kit {style_id!r} binding "
                    f"{slot_name}/{semantic} triplanar_tile_m "
                    "must be a positive finite number, got "
                    f"{tile!r}")
            rows.append({
                "style_id": style_id,
                "slot_name": slot_name,
                "semantic": semantic,
                "triplanar_tile_m": round(float(tile), 4),
                "source": binding.get("source"),
                "transparent": bool(
                    binding.get("transparent", False)),
            })
    return kits, rows


def _facade_material_count(scene):
    """Distinct semantic materials bound by the scene's kits.

    Increment 129: the count max_materials declares against.
    Unknown-semantic fallback bindings are listed by name and
    excluded (a neutral placeholder is not a material decision,
    same rule as increment 128); transparent bindings (glass)
    are counted -- glass competes on the facade like any other
    material -- and listed separately so the composition of
    the count is visible.  No kits -> named not measurable.
    """
    kits, rows = _kit_binding_rows(scene)
    if kits is None:
        return None, {
            "reason": ("scene carries no tectonic_kits, so no "
                       "bound semantic materials exist to "
                       "count; hand-built scenes name this "
                       "instead of guessing a count"),
        }
    counted = [r for r in rows
               if r["source"] != "unknown_semantic_fallback"]
    fallback_named = [
        f"{r['style_id']}:{r['slot_name']}/{r['semantic']}"
        for r in rows
        if r["source"] == "unknown_semantic_fallback"]
    semantics = sorted({r["semantic"] for r in counted})
    transparent = sorted({r["semantic"] for r in counted
                          if r["transparent"]})
    basis = {
        "definition": ("distinct semantic materials bound by "
                       "the scene's tectonic kits; one semantic "
                       "bound in several slots counts once"),
        "counted_not_seen_named": (
            "bindings are declared kit composition, not "
            "visible area: a bound material hidden on the "
            "compiled facade still counts, and area balance "
            "is facade_material_share, a separate check"),
        "semantics": semantics,
        "transparent_semantics_counted_named": transparent,
        "fallback_bindings_excluded_named": fallback_named,
        "bindings": rows,
    }
    if not counted:
        basis["reason"] = (
            "every kit binding is an unknown-semantic "
            "fallback, so no declared material exists to "
            "count")
        return None, basis
    value = {
        "kits_measured": len(kits),
        "distinct_semantic_materials": len(semantics),
        "semantics": semantics,
        "transparent_semantics": transparent,
        "fallback_bindings_named": fallback_named,
    }
    return value, basis


def _uv_module_scale(scene):
    """Declared triplanar tile modules from the scene's kits.

    Returns (value, basis, outside_range_candidates) where value
    is None when the scene carries no tectonic kits (hand-built
    scenes) -- named not measurable, never guessed.  Malformed
    kit data is a named ValueError: a tile module that cannot be
    read must not silently drop out of the measurement.
    Transparent bindings (glass) and unknown-semantic fallback
    bindings are listed by name and excluded from the module
    statistics: a glass tile is not a texture module, and a
    fallback tile is a neutral placeholder, not a material
    decision.
    """
    kits, rows = _kit_binding_rows(scene)
    if kits is None:
        return None, {
            "reason": ("scene carries no tectonic_kits, so no "
                       "declared triplanar tile module exists "
                       "to measure; hand-built scenes name this "
                       "instead of guessing a module"),
        }, []
    measured = [r for r in rows if not r["transparent"]
                and r["source"] != "unknown_semantic_fallback"]
    fallback_named = [
        f"{r['style_id']}:{r['slot_name']}/{r['semantic']}"
        for r in rows
        if r["source"] == "unknown_semantic_fallback"]
    transparent_named = [
        f"{r['style_id']}:{r['slot_name']}/{r['semantic']}"
        for r in rows if r["transparent"]
        and r["source"] != "unknown_semantic_fallback"]
    by_semantic = defaultdict(list)
    for row in measured:
        by_semantic[row["semantic"]].append(row)
    inconsistent = []
    for semantic in sorted(by_semantic):
        tiles = sorted({r["triplanar_tile_m"]
                        for r in by_semantic[semantic]})
        if len(tiles) > 1:
            inconsistent.append({
                "semantic": semantic,
                "triplanar_tile_m_values": tiles,
                "bindings": [
                    f"{r['style_id']}:{r['slot_name']}"
                    for r in by_semantic[semantic]],
            })
    basis = {
        "definition": ("declared triplanar tile module "
                       "(triplanar_tile_m, the world-space "
                       "texture repeat in metres) per "
                       "tectonic-kit binding; the same semantic "
                       "material bound at different tile sizes "
                       "in one scene is named inconsistent"),
        "declared_not_applied_named": (
            "tile values are declared PBR starting parameters "
            "requested by the kit; no UE master material "
            "applies them yet (increment 120), so this "
            "measures declared-module consistency, not "
            "rendered texel density"),
        "no_real_world_module_truth_named": (
            "Parti holds no surveyed real-world module size "
            "per semantic material and invents none; a tile "
            "is judged only against internal consistency and "
            "a caller-declared uv_tile_range_m"),
        "compiled_layer_uv_not_measured_named": (
            "parti.uv derives world-metre UVs for the "
            "CompiledGeometry layer by construction; that "
            "separate path is not re-measured here"),
        "bindings": rows,
        "inconsistent_semantics": inconsistent,
        "fallback_bindings_excluded_named": fallback_named,
        "transparent_bindings_excluded_named":
            transparent_named,
    }
    if not measured:
        basis["reason"] = (
            "every kit binding is transparent or an "
            "unknown-semantic fallback, so no declared "
            "material module exists to measure")
        return None, basis, []
    tiles = [r["triplanar_tile_m"] for r in measured]
    value = {
        "kits_measured": len(kits),
        "bindings_measured": len(measured),
        "tile_m_min": min(tiles),
        "tile_m_max": max(tiles),
        "tile_m_ratio_max_over_min": round(
            max(tiles) / min(tiles), 4),
        "inconsistent_semantics_named": [
            row["semantic"] for row in inconsistent],
        "fallback_bindings_named": fallback_named,
        "transparent_bindings_excluded": len(transparent_named),
    }
    return value, basis, measured


def aesthetic_checks_receipt(scene, thresholds=None,
                             floor_heights_m=None) -> dict:
    """Eight deterministic facade measurements for one scene.

    ``thresholds`` is opt-in: without it every check is
    ``measured_only_no_threshold_declared``.  With it, a check
    outside its declared limit is a named warning in the receipt
    and in ``warnings`` -- never a failure, never a score.
    """
    _validate_scene(scene)
    declared = _validate_thresholds(thresholds)
    faces, interior_facing_excluded = _vertical_facade_faces(scene)
    wall_faces = [f for f in faces if f["kind"] == "exterior_wall"]
    cells = _visible_cells(faces)
    wall_cells = [c for c in cells if c["kind"] == "exterior_wall"]
    warnings = []
    checks = {}

    # 1. Homogeneous facade run.
    if wall_cells:
        runs = defaultdict(list)
        for cell in wall_cells:
            runs[(cell["building_id"], cell["angle_deg"],
                  cell["offset_m"], cell["slot"])].append(
                      (cell["t0"], cell["t1"]))
        per_group = [
            {"building_id": building, "angle_deg": angle,
             "plane_offset_m": round(offset, 3),
             "slot": _slot_name(slot),
             "run_m": round(_longest_run(intervals), 3)}
            for (building, angle, offset, slot), intervals
            in sorted(runs.items())]
        longest = max(row["run_m"] for row in per_group)
        basis = {
            "definition": ("longest merged tangent projection of "
                           "visible exterior-wall cells sharing "
                           "building, direction, plane and "
                           "material slot"),
            "openings_do_not_break_the_run": (
                "sill/head cells cover the projection over "
                "window holes"),
            "articulation_not_a_break": (
                "sweeps and kit instances (cornice, trim, "
                "columns) do not break a run in this "
                "measurement"),
            "groups": per_group,
        }
        limit = declared.get("max_homogeneous_run_m")
        if limit is None:
            checks["homogeneous_facade_run_m"] = _check(
                "measured_only_no_threshold_declared",
                longest, basis)
        elif longest > limit:
            warning = (
                f"homogeneous_facade_run {longest:.2f}m exceeds "
                f"the declared {limit:.2f}m limit (named "
                "warning, not a gate; the external 15-20m claim "
                "is uncalibrated)")
            warnings.append(warning)
            checks["homogeneous_facade_run_m"] = _check(
                "named_warning_over_declared_threshold",
                longest, basis, limit, warning)
        else:
            checks["homogeneous_facade_run_m"] = _check(
                "within_declared_threshold", longest, basis, limit)
    else:
        checks["homogeneous_facade_run_m"] = _check(
            "not_measurable_named", None,
            {"reason": "scene has no visible exterior-wall cells"})

    # 2. Facade depth planes.
    if wall_cells:
        planes = defaultdict(list)
        for cell in wall_cells:
            planes[(cell["building_id"], cell["angle_deg"],
                    cell["offset_m"])].append(cell)
        per_direction = defaultdict(list)
        below_convention = 0
        for (building, angle, offset), group in sorted(
                planes.items()):
            area = sum(c["area_m2"] for c in group)
            frontage = _union_length(
                [(c["t0"], c["t1"]) for c in group])
            if area >= _MIN_PLANE_AREA_M2 \
                    and frontage >= _MIN_PLANE_FRONTAGE_M:
                per_direction[(building, angle)].append({
                    "plane_offset_m": round(offset, 3),
                    "visible_area_m2": round(area, 3),
                    "frontage_m": round(frontage, 3)})
            else:
                below_convention += 1
        counts = {f"{building}@{angle}deg": len(rows)
                  for (building, angle), rows
                  in sorted(per_direction.items())}
        richest = max(counts.values()) if counts else 0
        basis = {
            "definition": ("visible exterior-wall planes per "
                           "building and facade direction; a "
                           "plane counts only with visible area "
                           f">= {_MIN_PLANE_AREA_M2}m2 and "
                           f"frontage >= "
                           f"{_MIN_PLANE_FRONTAGE_M}m (measurement "
                           "convention, not an aesthetic line)"),
            "planes_per_direction": counts,
            "planes_below_convention_not_counted":
                below_convention,
            "planes": {f"{building}@{angle}deg": rows
                       for (building, angle), rows
                       in sorted(per_direction.items())},
        }
        limit = declared.get("min_depth_planes")
        if limit is None:
            checks["facade_depth_planes"] = _check(
                "measured_only_no_threshold_declared",
                richest, basis)
        elif richest < limit:
            warning = (
                f"facade_depth_planes richest direction has "
                f"{richest} plane(s), below the declared "
                f"minimum {limit} (named warning, not a gate; "
                "the external >=3 claim is uncalibrated)")
            warnings.append(warning)
            checks["facade_depth_planes"] = _check(
                "named_warning_under_declared_threshold",
                richest, basis, limit, warning)
        else:
            checks["facade_depth_planes"] = _check(
                "within_declared_threshold", richest, basis, limit)
    else:
        checks["facade_depth_planes"] = _check(
            "not_measurable_named", None,
            {"reason": "scene has no visible exterior-wall cells"})

    # 3. Facade material share by slot.
    slot_area = defaultdict(float)
    for cell in cells:
        slot_area[cell["slot"]] += cell["area_m2"]
    instances_counted = 0
    interior_doors_excluded = 0
    for inst in scene.instances:
        if "interior_door" in (inst.semantic_id or ""):
            interior_doors_excluded += 1
            continue
        bounds = inst.target_bounds_cm
        if len(bounds) != 3 or any(
                isinstance(v, bool)
                or not isinstance(v, (int, float))
                or not math.isfinite(v) or v < 0 for v in bounds):
            raise ValueError(
                f"instance {inst.id!r} target_bounds_cm must be "
                f"three non-negative finite numbers, got "
                f"{bounds!r}")
        slot_area[inst.material_slot] += (
            bounds[0] * bounds[2] / 10000.0)
        instances_counted += 1
    sweeps_counted = 0
    sweeps_without_profile = 0
    for sweep in scene.sweeps:
        profile = sweep.profile_2d_cm or []
        if not profile:
            sweeps_without_profile += 1
            continue
        path = sweep.path_cm or []
        length_cm = sum(math.dist(a, b)
                        for a, b in zip(path, path[1:]))
        if sweep.closed_path and len(path) > 1:
            length_cm += math.dist(path[-1], path[0])
        profile_height_cm = (max(p[1] for p in profile)
                             - min(p[1] for p in profile))
        slot_area[sweep.material_slot] += (
            length_cm * profile_height_cm / 10000.0)
        sweeps_counted += 1
    total_area = sum(slot_area.values())
    if total_area > 0:
        shares = {_slot_name(slot): round(area / total_area, 4)
                  for slot, area in sorted(slot_area.items())}
        basis = {
            "definition": ("facade area share by material slot: "
                           "visible shell facade cells "
                           "(exterior_wall/plinth/parapet/gable) "
                           "+ kit-instance frontal area "
                           "(width x height) + sweep area "
                           "approximated as path length x "
                           "profile height"),
            "slot_is_not_semantic_material": (
                "one slot binds one semantic material per style "
                "through the tectonic kit; shares are slot "
                "shares, and instance/sweep approximations can "
                "overlap wall cells they sit on"),
            "total_facade_area_m2": round(total_area, 3),
            "instances_counted": instances_counted,
            "interior_door_instances_excluded":
                interior_doors_excluded,
            "sweeps_counted": sweeps_counted,
            "sweeps_without_profile_not_counted":
                sweeps_without_profile,
        }
        targets = declared.get("material_share_targets")
        if targets is None:
            checks["facade_material_share"] = _check(
                "measured_only_no_threshold_declared",
                shares, basis)
        else:
            tolerance = declared["material_share_tolerance"]
            deviations = {}
            for name, target in sorted(targets.items()):
                actual = shares.get(name, 0.0)
                deviations[name] = {
                    "target": target, "actual": actual,
                    "deviation": round(actual - target, 4)}
            over = {name: row for name, row in deviations.items()
                    if abs(row["deviation"]) > tolerance}
            basis["deviations_from_declared_targets"] = deviations
            if over:
                warning = (
                    "facade_material_share deviates from the "
                    "declared targets beyond the declared "
                    f"tolerance {tolerance}: "
                    + ", ".join(
                        f"{name} {row['actual']:.3f} vs target "
                        f"{row['target']:.3f}"
                        for name, row in sorted(over.items()))
                    + " (named warning, not a gate; the external "
                    "70/20/10 claim is uncalibrated)")
                warnings.append(warning)
                checks["facade_material_share"] = _check(
                    "named_warning_outside_declared_targets",
                    shares, basis,
                    {"targets": targets, "tolerance": tolerance},
                    warning)
            else:
                checks["facade_material_share"] = _check(
                    "within_declared_threshold", shares, basis,
                    {"targets": targets, "tolerance": tolerance})
    else:
        checks["facade_material_share"] = _check(
            "not_measurable_named", None,
            {"reason": "scene has no facade area to share out"})

    # 4. Ground-floor height ratio.
    ratio, ratio_basis = _ground_floor_ratio(
        scene, faces, floor_heights_m)
    if ratio is None:
        checks["ground_floor_height_ratio"] = _check(
            "not_measurable_named", None, ratio_basis)
    else:
        limit = declared.get("min_ground_floor_ratio")
        if limit is None:
            checks["ground_floor_height_ratio"] = _check(
                "measured_only_no_threshold_declared",
                round(ratio, 4), ratio_basis)
        elif ratio < limit:
            warning = (
                f"ground_floor_height_ratio {ratio:.3f} is "
                f"below the declared minimum {limit:.3f} "
                "(named warning, not a gate; the external "
                "1.15x claim is uncalibrated)")
            warnings.append(warning)
            checks["ground_floor_height_ratio"] = _check(
                "named_warning_under_declared_threshold",
                round(ratio, 4), ratio_basis, limit, warning)
        else:
            checks["ground_floor_height_ratio"] = _check(
                "within_declared_threshold", round(ratio, 4),
                ratio_basis, limit)

    # 5. Facade closure existence (increment 126).
    closure_value, closure_basis, missing_top, missing_base = \
        _facade_closure(scene)
    if closure_value is None:
        checks["facade_closure"] = _check(
            "not_measurable_named", None, closure_basis)
    else:
        require_top = declared.get("require_top_closure")
        require_base = declared.get("require_base_closure")
        if require_top is None and require_base is None:
            checks["facade_closure"] = _check(
                "measured_only_no_threshold_declared",
                closure_value, closure_basis)
        else:
            lacking = []
            if require_top and missing_top:
                lacking.append(
                    "top closure missing on building(s) "
                    + ", ".join(missing_top))
            if require_base and missing_base:
                lacking.append(
                    "base closure missing on building(s) "
                    + ", ".join(missing_base))
            declared_req = {k: True for k in
                            ("require_top_closure",
                             "require_base_closure")
                            if declared.get(k)}
            if lacking:
                warning = (
                    "facade_closure: " + "; ".join(lacking)
                    + " (named warning against the declared "
                    "requirement, not a gate; a plinth-less or "
                    "cornice-less facade can be a style "
                    "decision)")
                warnings.append(warning)
                checks["facade_closure"] = _check(
                    "named_warning_missing_declared_closure",
                    closure_value, closure_basis, declared_req,
                    warning)
            else:
                checks["facade_closure"] = _check(
                    "within_declared_threshold", closure_value,
                    closure_basis, declared_req)

    # 6. Entry cue existence (increment 127) against a
    # declared requirement and/or preferred cue (increment 129).
    entry_value, entry_basis, doors_without_cue, no_door = \
        _entry_readability(scene)
    require_cue = declared.get("require_entry_cue")
    preferred_cue = declared.get("preferred_entry_cue")
    if require_cue is None and preferred_cue is None:
        checks["entry_readability"] = _check(
            "measured_only_no_threshold_declared",
            entry_value, entry_basis)
    else:
        lacking = []
        if require_cue and doors_without_cue:
            lacking.append(
                "entrance door(s) with no named cue category: "
                + ", ".join(doors_without_cue))
        if preferred_cue and preferred_cue not in \
                entry_value["cue_categories_present"]:
            lacking.append(
                f"declared preferred_entry_cue "
                f"{preferred_cue!r} is absent from every "
                "entrance door (cues present: "
                + (", ".join(
                    entry_value["cue_categories_present"])
                   or "none") + ")")
        if no_door:
            lacking.append(
                "building(s) with no entrance door named: "
                + ", ".join(no_door))
        declared_req = {}
        if require_cue:
            declared_req["require_entry_cue"] = True
        if preferred_cue:
            declared_req["preferred_entry_cue"] = preferred_cue
        if lacking:
            warning = (
                "entry_readability: " + "; ".join(lacking)
                + " (named warning against the declared "
                "requirement, not a gate; a quiet cue-less "
                "entry can be a style decision, and generation "
                "does not build the preferred cue)")
            warnings.append(warning)
            checks["entry_readability"] = _check(
                "named_warning_missing_declared_entry_cue",
                entry_value, entry_basis, declared_req, warning)
        else:
            checks["entry_readability"] = _check(
                "within_declared_threshold", entry_value,
                entry_basis, declared_req)

    # 7. UV module scale (increment 128).
    uv_value, uv_basis, uv_measured = _uv_module_scale(scene)
    uv_range = declared.get("uv_tile_range_m")
    if uv_value is None:
        if uv_range is not None:
            uv_basis["declared_range_not_applied_named"] = (
                f"declared uv_tile_range_m {uv_range} could "
                "not be applied: no declared material module "
                "was measurable")
        checks["uv_module_scale"] = _check(
            "not_measurable_named", None, uv_basis)
    elif uv_range is None:
        checks["uv_module_scale"] = _check(
            "measured_only_no_threshold_declared",
            uv_value, uv_basis)
    else:
        outside = [
            r for r in uv_measured
            if not uv_range[0] <= r["triplanar_tile_m"]
            <= uv_range[1]]
        if outside:
            warning = (
                "uv_module_scale: declared tile module "
                "outside the declared range "
                f"[{uv_range[0]:.2f}, {uv_range[1]:.2f}]m: "
                + ", ".join(
                    f"{r['style_id']}:{r['slot_name']}/"
                    f"{r['semantic']} "
                    f"{r['triplanar_tile_m']:.2f}m"
                    for r in outside)
                + " (named warning against the declared "
                "range, not a gate; Parti holds no "
                "real-world module truth of its own)")
            warnings.append(warning)
            checks["uv_module_scale"] = _check(
                "named_warning_outside_declared_uv_tile_range",
                uv_value, uv_basis,
                {"uv_tile_range_m": uv_range}, warning)
        else:
            checks["uv_module_scale"] = _check(
                "within_declared_threshold", uv_value,
                uv_basis, {"uv_tile_range_m": uv_range})

    # 8. Facade material count (increment 129).
    count_value, count_basis = _facade_material_count(scene)
    max_materials = declared.get("max_materials")
    if count_value is None:
        if max_materials is not None:
            count_basis["declared_max_not_applied_named"] = (
                f"declared max_materials {max_materials} "
                "could not be applied: no bound semantic "
                "materials were measurable")
        checks["facade_material_count"] = _check(
            "not_measurable_named", None, count_basis)
    elif max_materials is None:
        checks["facade_material_count"] = _check(
            "measured_only_no_threshold_declared",
            count_value, count_basis)
    elif count_value["distinct_semantic_materials"] \
            > max_materials:
        warning = (
            "facade_material_count: "
            f"{count_value['distinct_semantic_materials']} "
            "distinct semantic materials bound ("
            + ", ".join(count_value["semantics"])
            + f") exceeds the declared max_materials "
            f"{max_materials} (named warning against the "
            "declared line, not a gate; generation does not "
            "prune the palette to meet it)")
        warnings.append(warning)
        checks["facade_material_count"] = _check(
            "named_warning_over_declared_max_materials",
            count_value, count_basis,
            {"max_materials": max_materials}, warning)
    else:
        checks["facade_material_count"] = _check(
            "within_declared_threshold", count_value,
            count_basis, {"max_materials": max_materials})

    # Increment 125: L1-L4 label + PenaltyCode name per check
    # (presentation/naming only; no layer roll-up, no deduction).
    for check_name, row in checks.items():
        label = AESTHETIC_CHECK_LAYERS[check_name]
        row["layer"] = label["layer"]
        row["layer_id"] = LAYERS[label["layer"]]["id"]
        row["penalty_code"] = label["penalty_code"]

    return {
        "schema": AESTHETIC_CHECKS_SCHEMA,
        "source": _SOURCE,
        "calibration_status": (
            "uncalibrated_external_claims_no_default_thresholds"),
        "measurement_basis": {
            "visible_cells": (
                "per building and direction, the tangent/z "
                "breakpoint grid is owned by the outermost "
                "vertical facade face covering each cell, so "
                "wall-box back faces own nothing and recessed "
                "planes stay visible through openings; "
                "non-rectangular faces enter by bounding "
                "rectangle"),
            "direction_bucket_deg": 1,
            "plane_bucket_m": _PLANE_BUCKET_M,
            "exterior_wall_faces_seen": len(wall_faces),
            "interior_facing_faces_excluded":
                interior_facing_excluded,
            "visible_facade_cells": len(cells),
        },
        "checks": checks,
        "warnings": warnings,
        "note": ("measurements only: no merged score, no pass/"
                 "fail, no automatic patch.  Warnings exist "
                 "only against thresholds the caller declared; "
                 "the external numbers in source are "
                 "uncalibrated claims, not Parti lines"),
    }


def preset_aesthetic_distribution() -> dict:
    """All 13 presets measured on one declared baseline scene.

    Baseline: the two-floor office example solved as a bar
    typology (14m x 10m, two 3.0m floors), compiled once per
    preset.  The point is calibration data: which of the four
    measurements actually vary by style on identical massing, and
    which are properties of the massing/program instead.
    """
    from .examples import office_two_floor
    from .hybrid_compiler import compile_typology_hybrid
    from .style import PRESETS
    from .typology import solve_typology

    plan = solve_typology(office_two_floor(), typology="bar",
                          seed=0)
    rows = {}
    for style_id in sorted(PRESETS):
        scene = compile_typology_hybrid(plan, PRESETS[style_id])
        receipt = aesthetic_checks_receipt(scene)
        checks = receipt["checks"]
        rows[style_id] = {
            "homogeneous_facade_run_m":
                checks["homogeneous_facade_run_m"]["value"],
            "facade_depth_planes":
                checks["facade_depth_planes"]["value"],
            "facade_material_share":
                checks["facade_material_share"]["value"],
            "ground_floor_height_ratio":
                checks["ground_floor_height_ratio"]["value"],
            "facade_closure":
                checks["facade_closure"]["value"],
            "entry_readability":
                checks["entry_readability"]["value"],
            "uv_module_scale":
                checks["uv_module_scale"]["value"],
            "facade_material_count":
                checks["facade_material_count"]["value"],
            "style_declarations":
                style_declared_thresholds(PRESETS[style_id]),
        }

    def summary(key):
        values = [row[key] for row in rows.values()
                  if row[key] is not None]
        return {"min": min(values), "median": median(values),
                "max": max(values), "measured_presets": len(values)}

    share_summary = {}
    for slot_name in sorted(MATERIAL_SLOTS.values()):
        values = [row["facade_material_share"].get(slot_name, 0.0)
                  for row in rows.values()]
        share_summary[slot_name] = {
            "min": round(min(values), 4),
            "median": round(median(values), 4),
            "max": round(max(values), 4)}

    findings = []
    runs = {row["homogeneous_facade_run_m"] for row in rows.values()}
    if len(runs) == 1:
        findings.append(
            f"homogeneous run is {runs.pop()}m for every preset "
            "on this baseline -- the full facade length; the "
            "measurement saturates at massing length and style "
            "articulation (sweeps/instances) does not break it, "
            "so no line can be calibrated from presets alone")
    ratios = {row["ground_floor_height_ratio"]
              for row in rows.values()}
    if len(ratios) == 1:
        findings.append(
            f"ground-floor ratio is {ratios.pop()} for every "
            "preset: floor heights come from the program/"
            "typology, not the style, so preset distribution "
            "cannot calibrate this check")
    plane_values = sorted({row["facade_depth_planes"]
                           for row in rows.values()})
    findings.append(
        f"depth planes vary by preset {plane_values}: most "
        "presets compile a single visible wall plane per "
        "direction on this massing, recessed-loggia presets "
        "reach more; the external >=3 claim would warn on most "
        "of the current catalogue")
    wall_shares = [row["facade_material_share"].get(
        "primary_wall", 0.0) for row in rows.values()]
    findings.append(
        f"primary_wall slot share ranges "
        f"{min(wall_shares):.3f}-{max(wall_shares):.3f} across "
        "presets; the external 70/20/10 split is inside the "
        "observed range for some presets and far outside for "
        "trim-heavy ones, so it cannot be adopted as a line "
        "without a style-by-style decision")

    no_base = sorted(
        sid for sid, row in rows.items()
        if row["facade_closure"]
        and row["facade_closure"]["with_base_closure"] == 0)
    no_top = sorted(
        sid for sid, row in rows.items()
        if row["facade_closure"]
        and row["facade_closure"]["with_top_closure"] == 0)
    findings.append(
        f"facade closure on this baseline: top closure present "
        f"for {len(rows) - len(no_top)}/{len(rows)} presets"
        + (f" (absent: {', '.join(no_top)})" if no_top else "")
        + f", base closure present for "
        f"{len(rows) - len(no_base)}/{len(rows)}"
        + (f" (absent: {', '.join(no_base)} -- plinth-less "
           "styles, a style decision the check names but does "
           "not judge)" if no_base else ""))

    cueless = sorted(
        sid for sid, row in rows.items()
        if row["entry_readability"]["entrances_measured"]
        and row["entry_readability"]
        ["entrances_with_any_cue"] == 0)
    cue_union = sorted(
        {c for row in rows.values()
         for c in row["entry_readability"]
         ["cue_categories_present"]})
    findings.append(
        f"entry cues on this baseline: every preset compiles "
        f"one entrance door; cue categories seen across "
        f"presets: {', '.join(cue_union) or 'none'}"
        + (f"; presets whose door carries no named cue "
           f"category: {', '.join(cueless)} (named, not "
           "judged -- a quiet entry can be the style)"
           if cueless else
           "; every preset door carries at least one named "
           "cue category"))

    uv_rows = {sid: row["uv_module_scale"]
               for sid, row in rows.items()
               if row["uv_module_scale"]}
    if uv_rows:
        tile_mins = [r["tile_m_min"] for r in uv_rows.values()]
        tile_maxs = [r["tile_m_max"] for r in uv_rows.values()]
        inconsistent_presets = sorted(
            sid for sid, r in uv_rows.items()
            if r["inconsistent_semantics_named"])
        findings.append(
            f"declared UV tile modules on this baseline: "
            f"per-preset opaque binding tiles span "
            f"{min(tile_mins):.2f}-{max(tile_maxs):.2f}m "
            f"across {len(uv_rows)} presets (declared "
            "starting parameters, not applied by a UE master "
            "material yet, and no real-world module truth is "
            "claimed)"
            + (f"; presets binding one semantic at two tile "
               f"sizes: {', '.join(inconsistent_presets)}"
               if inconsistent_presets else
               "; no preset binds one semantic material at "
               "two tile sizes"))

    counts = [row["facade_material_count"]
              ["distinct_semantic_materials"]
              for row in rows.values()
              if row["facade_material_count"]]
    unset_max = sorted(
        sid for sid, row in rows.items()
        if "max_materials" in
        row["style_declarations"]["unset_named"])
    unset_cue = sorted(
        sid for sid, row in rows.items()
        if "preferred_entry_cue" in
        row["style_declarations"]["unset_named"])
    if counts:
        findings.append(
            f"distinct semantic materials bound per preset on "
            f"this baseline: {min(counts)}-{max(counts)} "
            f"across {len(counts)} presets (declared kit "
            "composition, not visible area); "
            f"max_materials is unset (named gap, no value "
            f"invented) for {len(unset_max)}/{len(rows)} "
            "presets and preferred_entry_cue unset for "
            f"{len(unset_cue)}/{len(rows)} -- filling either "
            "is a per-style decision, not a calibration "
            "output")

    return {
        "schema": AESTHETIC_DISTRIBUTION_SCHEMA,
        "source": _SOURCE,
        "calibration_status": (
            "distribution_measured_no_line_set"),
        "baseline": {
            "program": "office_two_floor example",
            "typology": "bar",
            "seed": 0,
            "note": ("identical massing for every preset; "
                     "differences are style compilation only"),
        },
        "presets": rows,
        "summary": {
            "homogeneous_facade_run_m": summary(
                "homogeneous_facade_run_m"),
            "facade_depth_planes": summary(
                "facade_depth_planes"),
            "ground_floor_height_ratio": summary(
                "ground_floor_height_ratio"),
            "facade_material_share_by_slot": share_summary,
        },
        "calibration_findings": findings,
        "note": ("calibration data only: no threshold is set "
                 "by this distribution and no preset passes or "
                 "fails anything"),
    }

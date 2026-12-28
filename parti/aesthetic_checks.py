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
- ground-floor / standard-floor height ratio.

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

from .aesthetic_taxonomy import AESTHETIC_CHECK_LAYERS, LAYERS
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
                   "min_ground_floor_ratio")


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
    return out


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


def aesthetic_checks_receipt(scene, thresholds=None,
                             floor_heights_m=None) -> dict:
    """Four deterministic facade measurements for one scene.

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

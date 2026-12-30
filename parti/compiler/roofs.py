"""WP-5 parametric roof geometry compilers (9 roof forms, East Asian upturn & ridges)."""
from __future__ import annotations

import math

from ..geometry import roof_curve_deflection, to_ue_cm
from ..style import StyleDNA
from ..typology import MassingVolume
from .types import (
    EPS,
    SLOT,
    KitInstance,
    ProfileSweep,
    pt_ue,
    rotate_xy,
    ShellBuilder,
)

WP5_ROOFS = ("pyramid", "dome", "barrel_vault", "folded_plate")

# --- WP-5 remainder: East Asian corner eave upturn + ridge sweeps ---
# Borrowing, critically: 翼角起翘 is adopted as a parametric eave
# lift driven by the existing 举折 concavity signal (the same
# >=0.10 threshold that already switches hip to 歇山), not as a
# decorative add-on for every pitched roof: straight-eave styles
# (concavity < 0.10) keep identical shell geometry (ridge
# sweeps below are construction lines, emitted for all pitched). The lift is
# highest at the corner, decays quadratically toward mid-eave and
# toward the ridge, so the eave line curves up only near corners
# the way 角梁/仔角梁 raise a real corner. Rejected / not faked:
# 斗拱 brackets under the corner (WP-7), tile-by-tile 瓦垄
# corrugation, and a separate upturn style knob (no DNA field
# exists; inventing one would silently change preset meaning).
_UPTURN_MIN_CONCAVITY = 0.10
_EAVE_SEG_FRACS = (0.0, 0.06, 0.14, 0.25, 0.5, 0.75, 0.86, 0.94, 1.0)
_RIDGE_PROFILE = [[-10.0, 0.0], [10.0, 0.0], [8.0, 18.0], [-8.0, 18.0]]
_CHUIJI_PROFILE = [[-7.0, 0.0], [7.0, 0.0], [5.0, 12.0], [-5.0, 12.0]]


def _eave_upturn_m(dna, rise_m: float) -> float:
    """Corner lift in metres; 0 unless the roof is East-Asian curved."""
    if dna.roof_curve_concavity < _UPTURN_MIN_CONCAVITY:
        return 0.0
    return round(min(0.45, 1.2 * dna.roof_curve_concavity * rise_m), 4)


def _corner_lift_m(u: float, eave_t: float, upturn_m: float) -> float:
    """Lift at eave-length fraction u, eave_t 1 at eave / 0 at ridge."""
    if upturn_m <= 0.0:
        return 0.0
    dist = min(u, 1.0 - u)
    f = max(0.0, 1.0 - dist / 0.25)
    return upturn_m * f * f * eave_t * eave_t


def _ridge_sweep(sweeps, building_id, vol, name, pts_m, offset_m,
                 rotation_deg, pivot_m, profile=_CHUIJI_PROFILE):
    sweeps.append(ProfileSweep(
        id=f"{building_id}:{vol.id}:{name}",
        building_id=building_id, kind="roof_ridge",
        semantic_id=f"{vol.id}:{name}",
        material_slot=SLOT["roof"],
        path_cm=[pt_ue(px, py, pz, offset_m, rotation_deg, pivot_m)
                 for px, py, pz in pts_m],
        profile_2d_cm=[list(q) for q in profile],
        closed_path=False))


def _diagonal_ridge_pts(start, corner, z_eave, rise, concavity,
                        upturn_m):
    """垂脊 path ridge-end -> eave corner along 举折 + corner lift."""
    pts = []
    for eave_t in (0.0, 0.25, 0.5, 0.75, 1.0):
        x = start[0] + (corner[0] - start[0]) * eave_t
        y = start[1] + (corner[1] - start[1]) * eave_t
        z = (z_eave + rise * (1.0 - eave_t)
             + roof_curve_deflection(1.0 - eave_t, concavity, rise)
             + _corner_lift_m(0.0, eave_t, upturn_m))
        pts.append((x, y, z))
    return pts



def compile_wp5_roof(sb, vol, dna, z_eave, building_id, offset_m,
                      sweeps, instances, rotation_deg, pivot_m):
    """WP-5 roofs: pyramid / dome+drum / barrel vault / folded plate.

    Borrowing, critically: segmented revolution/loft surfaces are the
    generic parametric-surface idea behind Rhino/Grasshopper roof
    definitions, adopted as typed architectural forms with named
    parts (drum, springing end walls, fold ridges) rather than a
    general NURBS kernel. Rejected for v0, and not faked: smooth
    shading claims (facets are flat, counts are in semantic ids),
    pendentive/squinch transition geometry (the dome drum sits on a
    flat roof slab whose corners stay visible), and structural
    shell thickness (single surface over an eave slab, like the
    pitched roofs). Every facet ring is CCW seen from outside in
    Parti coordinates, matching the pitched-roof convention.
    """
    eave = max(0.0, dna.eave_depth_m)
    x0, y0 = vol.x_m - eave, vol.y_m - eave
    x1, y1 = vol.x_m + vol.w_m + eave, vol.y_m + vol.d_m + eave
    w_eff, d_eff = x1 - x0, y1 - y0
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    kind = dna.roof
    pitch = math.radians(max(5.0, min(60.0, dna.roof_pitch_deg)))
    sb.box("slab", f"{vol.id}:roof_base", "roof",
           x0, y0, z_eave - 0.12, x1, y1, z_eave)

    def finial(z_top):
        if not dna.ridge_ornament:
            return
        orn_kind = next(
            (n.kind for n in dna.ornament_nodes
             if n.anchor == "roof_ridge_end"), "ridge_finial")
        orn_scale = next(
            (n.scale_m for n in dna.ornament_nodes
             if n.anchor == "roof_ridge_end"), 0.6)
        instances.append(KitInstance(
            id=f"{building_id}:{vol.id}:roof_finial",
            building_id=building_id, semantic_role="ornament_node",
            kit_tag=orn_kind, style_id=dna.id,
            material_slot=SLOT["accent"],
            location_cm=pt_ue(cx, cy, z_top, offset_m,
                               rotation_deg, pivot_m),
            rotation_deg=[0.0, -rotation_deg, 0.0],
            target_bounds_cm=[round(orn_scale * 100, 1),
                              round(orn_scale * 60, 1),
                              round(orn_scale * 100, 1)],
            semantic_id=f"{vol.id}:roof_apex"))

    if kind == "pyramid":
        # 攒尖: rectangular rings lofted to a single apex; roof
        # concavity (举折) subdivides the slope like the hip roof.
        rise = round(min(w_eff, d_eff) / 2.0 * math.tan(pitch), 4)
        concavity = dna.roof_curve_concavity
        steps = 4 if concavity > 0.01 else 1
        upturn = _eave_upturn_m(dna, rise)
        # Ring corners CCW from SW; each side is segmented only
        # when corner upturn lifts its ends (翼角起翘), otherwise
        # the original single-facet-per-side loft is unchanged.
        fracs = _EAVE_SEG_FRACS if upturn > 0 else (0.0, 1.0)
        rings = []
        for s in range(steps + 1):
            t = s / steps  # 0 eave -> 1 apex
            hx = (w_eff / 2.0) * (1.0 - t)
            hy = (d_eff / 2.0) * (1.0 - t)
            z = (z_eave + rise * t
                 + roof_curve_deflection(t, concavity, rise))
            corners = [(cx - hx, cy - hy), (cx + hx, cy - hy),
                       (cx + hx, cy + hy), (cx - hx, cy + hy)]
            ring = []
            for e in range(4):
                ax, ay = corners[e]
                bx, by = corners[(e + 1) % 4]
                for u in fracs[:-1]:
                    ring.append((ax + (bx - ax) * u,
                                 ay + (by - ay) * u,
                                 z + _corner_lift_m(u, 1.0 - t,
                                                    upturn)))
            rings.append(ring)
        side_names = ("s", "e", "n", "w")
        per_side = len(fracs) - 1
        for s in range(steps):
            lo, hi = rings[s], rings[s + 1]
            for e in range(4):
                for j in range(per_side):
                    k = e * per_side + j
                    k2 = (k + 1) % len(lo)
                    a, b, c, d = lo[k], lo[k2], hi[k2], hi[k]
                    pts = [a, b, c] if c == d else [a, b, c, d]
                    suffix = f"_{j}" if upturn > 0 else ""
                    sb.face("roof",
                            f"{vol.id}:roof_pyramid_"
                            f"{side_names[e]}_{s}{suffix}",
                            "roof", pts)
        # 垂脊: four diagonal ridge sweeps apex -> eave corners,
        # following the same 举折 + upturn curve as the facets.
        for name, corner in (("sw", (x0, y0)), ("se", (x1, y0)),
                             ("ne", (x1, y1)), ("nw", (x0, y1))):
            _ridge_sweep(
                sweeps, building_id, vol, f"ridge_chuiji_{name}",
                _diagonal_ridge_pts((cx, cy), corner, z_eave,
                                    rise, concavity, upturn),
                offset_m, rotation_deg, pivot_m)
        finial(z_eave + rise)
        return

    if kind == "dome":
        # 穹顶 + 鼓座: polygonal drum with window instances, then a
        # segmented hemisphere. The drum is inscribed in the short
        # span; slab corners outside it stay as flat roof.
        r = min(w_eff, d_eff) / 2.0
        drum_h = round(max(1.0, min(2.4, 0.22 * r)), 4)
        segs = 24
        bands = 6

        def ring(radius, z):
            return [(cx + radius * math.cos(2 * math.pi * i / segs),
                     cy + radius * math.sin(2 * math.pi * i / segs), z)
                    for i in range(segs)]

        drum_lo = ring(r, z_eave)
        drum_hi = ring(r, z_eave + drum_h)
        for i in range(segs):
            j = (i + 1) % segs
            sb.face("gable", f"{vol.id}:dome_drum_{i}", "wall",
                    [drum_lo[i], drum_lo[j], drum_hi[j], drum_hi[i]])
        sweeps.append(ProfileSweep(
            id=f"{building_id}:{vol.id}:dome_drum_cornice",
            building_id=building_id, kind="cornice",
            semantic_id=f"{vol.id}:dome_drum",
            material_slot=SLOT["accent"],
            path_cm=[pt_ue(px, py, z_eave + drum_h, offset_m,
                            rotation_deg, pivot_m)
                     for px, py, _ in drum_hi],
            profile_2d_cm=[[0.0, 0.0], [16.0, 0.0], [20.0, 14.0],
                           [0.0, 14.0]],
            closed_path=True))
        if dna.window_ratio_target > 0:
            win_tag = ("window_arched" if dna.arch_rise_ratio >= 0.2
                       else "window_standard")
            win_w = min(1.2, 2 * math.pi * r / segs * 0.55)
            win_h = min(dna.window_height_m, drum_h - 0.25)
            for i in range(0, segs, 2):
                phi = 2 * math.pi * (i + 0.5) / segs
                instances.append(KitInstance(
                    id=f"{building_id}:{vol.id}:drum_win_{i}",
                    building_id=building_id,
                    semantic_role="window_assembly",
                    kit_tag=win_tag, style_id=dna.id,
                    material_slot=SLOT["glass"],
                    location_cm=pt_ue(
                        cx + r * math.cos(phi),
                        cy + r * math.sin(phi),
                        z_eave + (drum_h - win_h) / 2.0,
                        offset_m, rotation_deg, pivot_m),
                    # UE yaw: south normal 0, east 270 (y mirrored).
                    rotation_deg=[0.0,
                                  (270.0 - math.degrees(phi))
                                  % 360.0 - rotation_deg, 0.0],
                    target_bounds_cm=[round(win_w * 100, 1), 24.0,
                                      round(win_h * 100, 1)],
                    semantic_id=f"{vol.id}:dome_drum:opening_{i}"))
        prev = drum_hi
        for b in range(1, bands + 1):
            phi = (math.pi / 2.0) * b / bands
            if b == bands:
                apex = (cx, cy, z_eave + drum_h + r)
                for i in range(segs):
                    j = (i + 1) % segs
                    sb.face("roof", f"{vol.id}:roof_dome_{b}_{i}",
                            "roof", [prev[i], prev[j], apex])
            else:
                cur = ring(r * math.cos(phi),
                           z_eave + drum_h + r * math.sin(phi))
                for i in range(segs):
                    j = (i + 1) % segs
                    sb.face("roof", f"{vol.id}:roof_dome_{b}_{i}",
                            "roof",
                            [prev[i], prev[j], cur[j], cur[i]])
                prev = cur
        finial(z_eave + drum_h + r)
        return

    # barrel_vault / folded_plate share a profile across the short
    # span, extruded along the long axis, with profile end walls.
    ridge_x_axis = w_eff >= d_eff
    span = d_eff if ridge_x_axis else w_eff
    half = span / 2.0
    if kind == "barrel_vault":
        # True circular segment: pitch is the springing tangent
        # angle, rise = half * tan(pitch / 2).
        alpha = max(math.radians(10.0), pitch)
        rise = half * math.tan(alpha / 2.0)
        radius = (half * half + rise * rise) / (2.0 * rise)
        n = 12
        profile = []
        for i in range(n + 1):
            u = -half + span * i / n
            z = (z_eave + math.sqrt(max(0.0, radius ** 2 - u ** 2))
                 - (radius - rise))
            profile.append((u, z_eave if i in (0, n) else z))
    else:  # folded_plate
        # Zigzag folds: valleys at both eaves, module ~1.8m a slope.
        n = max(4, int(round(span / 1.8)))
        if n % 2:
            n += 1
        fold_pitch = math.radians(
            max(10.0, min(45.0, dna.roof_pitch_deg)))
        rise = (span / n) * math.tan(fold_pitch)
        profile = [(-half + span * i / n,
                    z_eave + (rise if i % 2 else 0.0))
                   for i in range(n + 1)]

    def pt(u, z, along):
        # u across span (centred), along = 0/1 at the two ends.
        if ridge_x_axis:
            return (x0 if along == 0 else x1, cy + u, z)
        return (cx + u, y0 if along == 0 else y1, z)

    for i in range(len(profile) - 1):
        (ua, za), (ub, zb) = profile[i], profile[i + 1]
        if ridge_x_axis:
            pts = [pt(ua, za, 0), pt(ua, za, 1),
                   pt(ub, zb, 1), pt(ub, zb, 0)]
        else:
            pts = [pt(ua, za, 1), pt(ua, za, 0),
                   pt(ub, zb, 0), pt(ub, zb, 1)]
        sb.face("roof", f"{vol.id}:roof_{kind}_{i}", "roof", pts)
    # End walls: profile strip down to the eave line. Winding
    # follows the gable-triangle convention per end.
    for end in (0, 1):
        for i in range(len(profile) - 1):
            (ua, za), (ub, zb) = profile[i], profile[i + 1]
            if za <= z_eave + EPS and zb <= z_eave + EPS:
                continue
            a_base = pt(ua, z_eave, end)
            b_base = pt(ub, z_eave, end)
            a_top = pt(ua, za, end)
            b_top = pt(ub, zb, end)
            # Outward normal is -axis at end 0, +axis at end 1;
            # the axis direction flips with ridge orientation.
            flip = (end == 0) == ridge_x_axis
            pts = ([b_base, a_base, a_top, b_top] if flip
                   else [a_base, b_base, b_top, a_top])
            pts = [p for k, p in enumerate(pts)
                   if k == 0 or any(
                       abs(p[m] - pts[k - 1][m]) > 1e-9
                       for m in range(3))]
            if len(pts) >= 3:
                sb.face("gable",
                        f"{vol.id}:{kind}_end{end}_{i}", "wall", pts)


def compile_curved_or_pitched_roof(
    sb: ShellBuilder,
    vol: MassingVolume,
    dna: StyleDNA,
    z_eave: float,
    building_id: str,
    offset_m: tuple[float, float, float],
    sweeps: list[ProfileSweep],
    instances: list[KitInstance],
    rotation_deg: float = 0.0,
    pivot_m: tuple[float, float] = (0.0, 0.0),
) -> None:
    """Compile flat, shed, gable, hip (举折 curve), or WP-5 roofs."""
    eave = max(0.0, dna.eave_depth_m)
    x0, y0 = vol.x_m - eave, vol.y_m - eave
    x1, y1 = vol.x_m + vol.w_m + eave, vol.y_m + vol.d_m + eave
    w_eff = x1 - x0
    d_eff = y1 - y0
    roof_kind = dna.roof if dna.roof != "any" else "gable"

    if roof_kind == "flat":
        sb.box("slab", f"{vol.id}:roof_slab", "roof",
               vol.x_m, vol.y_m, z_eave - 0.2, vol.x_m + vol.w_m, vol.y_m + vol.d_m, z_eave)
        # Parapet walls around perimeter
        ph = 0.65
        pt = 0.2
        sb.box("parapet", f"{vol.id}:parapet_s", "wall", vol.x_m, vol.y_m, z_eave, vol.x_m + vol.w_m, vol.y_m + pt, z_eave + ph)
        sb.box("parapet", f"{vol.id}:parapet_n", "wall", vol.x_m, vol.y_m + vol.d_m - pt, z_eave, vol.x_m + vol.w_m, vol.y_m + vol.d_m, z_eave + ph)
        sb.box("parapet", f"{vol.id}:parapet_w", "wall", vol.x_m, vol.y_m + pt, z_eave, vol.x_m + pt, vol.y_m + vol.d_m - pt, z_eave + ph)
        sb.box("parapet", f"{vol.id}:parapet_e", "wall", vol.x_m + vol.w_m - pt, vol.y_m + pt, z_eave, vol.x_m + vol.w_m, vol.y_m + vol.d_m - pt, z_eave + ph)
        return

    if roof_kind == "shed":
        # Monopitch (单坡) roof rising from south eave to north clerestory
        pitch_rad = math.radians(max(5.0, min(45.0, dna.roof_pitch_deg)))
        shed_rise = round(d_eff * math.tan(pitch_rad), 4)
        z_hi = z_eave + shed_rise
        sb.box("slab", f"{vol.id}:roof_base", "roof", x0, y0, z_eave - 0.12, x1, y1, z_eave)
        sb.face("roof", f"{vol.id}:roof_shed", "roof", [
            (x0, y0, z_eave), (x1, y0, z_eave), (x1, y1, z_hi), (x0, y1, z_hi),
        ])
        # High north clerestory & side gable walls
        sb.face("gable", f"{vol.id}:shed_north", "wall", [
            (x1, y1, z_eave), (x0, y1, z_eave), (x0, y1, z_hi), (x1, y1, z_hi),
        ])
        sb.face("gable", f"{vol.id}:shed_west", "wall", [
            (x0, y1, z_eave), (x0, y0, z_eave), (x0, y1, z_hi),
        ])
        sb.face("gable", f"{vol.id}:shed_east", "wall", [
            (x1, y0, z_eave), (x1, y1, z_eave), (x1, y1, z_hi),
        ])
        return

    if roof_kind in WP5_ROOFS:
        compile_wp5_roof(sb, vol, dna, z_eave, building_id,
                          offset_m, sweeps, instances,
                          rotation_deg, pivot_m)
        return

    # Pitched roof (gable or hip), ridge along longer axis.
    # Written once in (a=along ridge, b=across) coordinates; the
    # y-ridge case is the x/y mirror, so face rings are reversed
    # there to keep outward normals. (Previously the y-ridge
    # branch was a hand copy that silently lacked the ridge sweep
    # and ridge ornaments the x-ridge branch emitted.)
    pitch_rad = math.radians(max(5.0, min(60.0, dna.roof_pitch_deg)))
    ridge_x_axis = w_eff >= d_eff
    half_span = (d_eff / 2.0) if ridge_x_axis else (w_eff / 2.0)
    rise = round(half_span * math.tan(pitch_rad), 4)
    concavity = dna.roof_curve_concavity
    steps = 4 if concavity > 0.01 else 1
    upturn = _eave_upturn_m(dna, rise)
    fracs = _EAVE_SEG_FRACS if upturn > 0 else (0.0, 1.0)
    a_lo, a_hi = (x0, x1) if ridge_x_axis else (y0, y1)
    b_c = (y0 + y1) / 2.0 if ridge_x_axis else (x0 + x1) / 2.0
    inset = (min(half_span, (w_eff if ridge_x_axis else d_eff) * 0.35)
             if roof_kind == "hip" else 0.0)
    ra0, ra1 = a_lo + inset, a_hi - inset
    xieshan = (roof_kind == "hip" and concavity >= 0.1
               and inset > 0.4)

    def pt(a, b, z):
        return (a, b, z) if ridge_x_axis else (b, a, z)

    def face(kind, semantic_id, slot, pts):
        if not ridge_x_axis:
            pts = list(reversed(pts))
        sb.face(kind, semantic_id, slot, pts)

    def slope_z(eave_t):
        # eave_t: 0 ridge -> 1 eave, with 举折 deflection.
        return (z_eave + rise * (1.0 - eave_t)
                + roof_curve_deflection(1.0 - eave_t, concavity,
                                        rise))

    def a_at(u, eave_t):
        lo = ra0 - inset * eave_t
        hi = ra1 + inset * eave_t
        return lo + (hi - lo) * u

    # Eave soffit slab under overhang
    sb.box("slab", f"{vol.id}:roof_base", "roof", x0, y0, z_eave - 0.12, x1, y1, z_eave)

    # South/west-side and north/east-side slopes, segmented along
    # the eave only when corner upturn lifts the ends.
    for s in range(steps):
        t0, t1 = s / steps, (s + 1) / steps
        for j in range(len(fracs) - 1):
            u0, u1 = fracs[j], fracs[j + 1]
            suffix = f"_{j}" if upturn > 0 else ""
            face("roof", f"{vol.id}:roof_s_{s}{suffix}", "roof", [
                pt(a_at(u0, t1), b_c - half_span * t1,
                   slope_z(t1) + _corner_lift_m(u0, t1, upturn)),
                pt(a_at(u1, t1), b_c - half_span * t1,
                   slope_z(t1) + _corner_lift_m(u1, t1, upturn)),
                pt(a_at(u1, t0), b_c - half_span * t0,
                   slope_z(t0) + _corner_lift_m(u1, t0, upturn)),
                pt(a_at(u0, t0), b_c - half_span * t0,
                   slope_z(t0) + _corner_lift_m(u0, t0, upturn)),
            ])
            face("roof", f"{vol.id}:roof_n_{s}{suffix}", "roof", [
                pt(a_at(u1, t1), b_c + half_span * t1,
                   slope_z(t1) + _corner_lift_m(u1, t1, upturn)),
                pt(a_at(u0, t1), b_c + half_span * t1,
                   slope_z(t1) + _corner_lift_m(u0, t1, upturn)),
                pt(a_at(u0, t0), b_c + half_span * t0,
                   slope_z(t0) + _corner_lift_m(u0, t0, upturn)),
                pt(a_at(u1, t0), b_c + half_span * t0,
                   slope_z(t0) + _corner_lift_m(u1, t0, upturn)),
            ])

    # End treatments. end 0 = a_lo side, end 1 = a_hi side; base
    # runs b_hi->b_lo at end 0 and b_lo->b_hi at end 1 (winding).
    for end in (0, 1):
        a_end = a_lo if end == 0 else a_hi
        ra_end = ra0 if end == 0 else ra1
        tag = "w" if end == 0 else "e"
        b_from = b_c + half_span if end == 0 else b_c - half_span
        b_to = b_c - half_span if end == 0 else b_c + half_span
        if xieshan:
            # East Asian Hip-and-Gable (歇山): lower hip skirt +
            # recessed upper gable triangle (山花).
            z_mid = z_eave + rise * 0.45
            top_from = b_c + half_span * 0.55 if end == 0 \
                else b_c - half_span * 0.55
            top_to = b_c - half_span * 0.55 if end == 0 \
                else b_c + half_span * 0.55
            for j in range(len(fracs) - 1):
                u0, u1 = fracs[j], fracs[j + 1]
                suffix = f"_{j}" if upturn > 0 else ""
                face("roof",
                     f"{vol.id}:roof_{tag}_skirt{suffix}", "roof", [
                         pt(a_end, b_from + (b_to - b_from) * u0,
                            z_eave + _corner_lift_m(u0, 1.0, upturn)),
                         pt(a_end, b_from + (b_to - b_from) * u1,
                            z_eave + _corner_lift_m(u1, 1.0, upturn)),
                         pt(ra_end, top_from + (top_to - top_from) * u1,
                            z_mid + _corner_lift_m(u1, 0.55, upturn)),
                         pt(ra_end, top_from + (top_to - top_from) * u0,
                            z_mid + _corner_lift_m(u0, 0.55, upturn)),
                     ])
            top_lift = _corner_lift_m(0.0, 0.55, upturn)
            face("gable", f"{vol.id}:xieshan_gable_{tag}", "accent", [
                pt(ra_end, top_from, z_mid + top_lift),
                pt(ra_end, top_to, z_mid + top_lift),
                pt(ra_end, b_c, z_eave + rise),
            ])
        elif roof_kind == "hip":
            apex = pt(ra_end, b_c, z_eave + rise)
            for j in range(len(fracs) - 1):
                u0, u1 = fracs[j], fracs[j + 1]
                suffix = f"_{j}" if upturn > 0 else ""
                face("roof", f"{vol.id}:roof_{tag}{suffix}", "roof", [
                    pt(a_end, b_from + (b_to - b_from) * u0,
                       z_eave + _corner_lift_m(u0, 1.0, upturn)),
                    pt(a_end, b_from + (b_to - b_from) * u1,
                       z_eave + _corner_lift_m(u1, 1.0, upturn)),
                    apex,
                ])
        else:
            # Gable wall; with upturn its top edge follows the
            # lifted slope edges so no gap opens at the corners.
            if upturn > 0:
                pts = [pt(a_end, b_from, z_eave),
                       pt(a_end, b_to, z_eave)]
                side = -1.0 if end == 0 else 1.0
                for k in range(steps + 1):
                    t = 1.0 - k / steps
                    pts.append(pt(
                        a_end, b_c + side * half_span * t,
                        slope_z(t) + _corner_lift_m(0.0, t, upturn)))
                for k in range(1, steps + 1):
                    t = k / steps
                    pts.append(pt(
                        a_end, b_c - side * half_span * t,
                        slope_z(t) + _corner_lift_m(0.0, t, upturn)))
                # Drop the duplicated base corners at both ends.
                pts = pts[:-1]
            else:
                pts = [pt(a_end, b_from, z_eave),
                       pt(a_end, b_to, z_eave),
                       pt(a_end, b_c, z_eave + rise)]
            face("gable", f"{vol.id}:gable_{tag}", "wall", pts)

    # 正脊 sweep + ridge-end ornaments, both ridge orientations.
    _ridge_sweep(sweeps, building_id, vol, "ridge",
                 [pt(ra0, b_c, z_eave + rise),
                  pt(ra1, b_c, z_eave + rise)],
                 offset_m, rotation_deg, pivot_m,
                 profile=_RIDGE_PROFILE)
    if dna.ridge_ornament:
        for idx_end, ra in enumerate((ra0, ra1)):
            orn_kind = next((n.kind for n in dna.ornament_nodes if n.anchor == "roof_ridge_end"), "ridge_finial")
            orn_scale = next((n.scale_m for n in dna.ornament_nodes if n.anchor == "roof_ridge_end"), 0.6)
            px, py, pz = pt(ra, b_c, z_eave + rise)
            yaw = ((0.0 if idx_end == 0 else 180.0) if ridge_x_axis
                   else (90.0 if idx_end == 0 else 270.0))
            instances.append(KitInstance(
                id=f"{building_id}:{vol.id}:ridge_orn_{idx_end}",
                building_id=building_id,
                semantic_role="ornament_node",
                kit_tag=orn_kind,
                style_id=dna.id,
                material_slot=SLOT["accent"],
                location_cm=pt_ue(px, py, pz, offset_m,
                                   rotation_deg, pivot_m),
                # UE y is south (mirrored), so a CCW Parti
                # rotation lands as negative UE yaw.
                rotation_deg=[0.0, yaw - rotation_deg, 0.0],
                target_bounds_cm=[round(orn_scale * 100, 1), round(orn_scale * 60, 1), round(orn_scale * 100, 1)],
                semantic_id=f"{vol.id}:ridge_end_{idx_end}",
            ))

    # 垂脊 (and 戗脊 on 歇山) diagonal ridge sweeps to all four
    # eave corners, following 举折 + corner lift.
    corner_names = (("sw", "nw", "se", "ne") if ridge_x_axis
                    else ("sw", "se", "nw", "ne"))
    corners_ab = ((a_lo, b_c - half_span), (a_lo, b_c + half_span),
                  (a_hi, b_c - half_span), (a_hi, b_c + half_span))
    for (ca, cb), cname in zip(corners_ab, corner_names):
        ra_end = ra0 if ca == a_lo else ra1
        if xieshan:
            skirt_top = pt(ra_end,
                           b_c + (half_span * 0.55 if cb > b_c
                                  else -half_span * 0.55),
                           z_eave + rise * 0.45
                           + _corner_lift_m(0.0, 0.55, upturn))
            _ridge_sweep(
                sweeps, building_id, vol, f"ridge_chuiji_{cname}",
                [pt(ra_end, b_c, z_eave + rise), skirt_top],
                offset_m, rotation_deg, pivot_m)
            corner_pt = pt(ca, cb, z_eave + upturn)
            mid_pt = tuple((skirt_top[k] + corner_pt[k]) / 2.0
                           for k in range(3))
            _ridge_sweep(
                sweeps, building_id, vol, f"ridge_qiangji_{cname}",
                [skirt_top, mid_pt, corner_pt],
                offset_m, rotation_deg, pivot_m)
        else:
            _ridge_sweep(
                sweeps, building_id, vol, f"ridge_chuiji_{cname}",
                [pt(a, b, z) for a, b, z in _diagonal_ridge_pts(
                    (ra_end, b_c), (ca, cb), z_eave, rise,
                    concavity, upturn)],
                offset_m, rotation_deg, pivot_m)


# Increment 194 (architecture queue P2-1, fourth batch): the helpers
# above are imported by sibling compiler modules and the
# hybrid_compiler facade, so they carry public names; the underscore
# spellings remain as aliases.
_WP5_ROOFS = WP5_ROOFS
_compile_curved_or_pitched_roof = compile_curved_or_pitched_roof
_compile_wp5_roof = compile_wp5_roof

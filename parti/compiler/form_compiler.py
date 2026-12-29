"""WP-4 compositional FormRecipe -> HybridCompiledScene v2 compiler."""
from __future__ import annotations

import math
from dataclasses import asdict, replace
from typing import Optional

from ..facade_grammar import (
    BASE_SILL_CAP_M,
    LATTICE_FACE_OFFSET_M,
    STRUT_FACE_OFFSET_M,
    ZONE_OPENING_HEIGHT_SCALE,
    arch_opening_profile,
    layout_facade_bays,
    loggia_recess_plan,
    split_facade_zones,
    string_course_boundaries,
    string_course_profile_cm,
)
from ..form_grammar import FormNode, FormRecipe, evaluate_form_recipe
from ..geometry import arch_points
from ..ir import Degradation
from ..style import PRESETS, StyleDNA
from ..tectonic_kit import tectonic_kits_for_dnas
from ..typology import MassingVolume
from .facades import (
    _LATTICE_KIND,
    _emit_diagonal_struts,
    _emit_eave_brackets,
    _emit_lattice_screen,
    _emit_loggia_recess,
    _emit_perimeter_gallery,
    _flush_lattice_state,
    _lattice_state,
    _trait_degradation,
)
from .roofs import _WP5_ROOFS, _compile_curved_or_pitched_roof, _compile_wp5_roof
from .types import (
    HYBRID_FRAME,
    HYBRID_SCHEMA_VERSION,
    _DOOR_ROLES,
    _EPS,
    _SLOT,
    HybridCompiledScene,
    KitInstance,
    ProfileSweep,
    ShellMesh,
    _build_metrics,
    _pt_ue,
    _rotate_xy,
    _ShellBuilder,
    _validate_dna,
    _window_kit_tag,
)


# --- WP-4: FormRecipe compositional form compiler -------------------
#
# Borrowing, critically: the additive/subtractive massing tree is the
# generic CSG idea behind SketchUp/Rhino massing and CityEngine CGA
# massing rules, adopted as typed architectural ops (base/wing/
# setback/cantilever/carve/bridge) rather than a general boolean
# kernel. True carving is exact box subtraction (a solid minus
# axis-aligned voids decomposes into disjoint sub-boxes, so slabs
# never span a court and the cut faces become inner facades with
# openings). Rejected for v0, and named in the receipt instead of
# faked: boolean union of interpenetrating solids, subtraction
# involving rotated volumes. WP-5 roof forms
# (pyramid/dome/barrel_vault/folded_plate) compile as real
# geometry since increment 61. Interior fit-out is deferred by
# the blueprint, so decomposition seams carry no walls.

_FORM_ROOF_MAP = {"flat": "flat", "gable": "gable", "hip": "hip",
                  "hip_gable": "hip", "shed": "shed",
                  "pyramid": "pyramid", "dome": "dome",
                  "barrel_vault": "barrel_vault",
                  "folded_plate": "folded_plate"}


def _box_subtract(box, cut):
    """box minus cut (x0,y0,z0,x1,y1,z1 tuples) -> disjoint boxes."""
    ix0, iy0, iz0 = (max(box[0], cut[0]), max(box[1], cut[1]),
                     max(box[2], cut[2]))
    ix1, iy1, iz1 = (min(box[3], cut[3]), min(box[4], cut[4]),
                     min(box[5], cut[5]))
    if ix1 - ix0 <= _EPS or iy1 - iy0 <= _EPS or iz1 - iz0 <= _EPS:
        return [box]
    pieces = []
    # x slabs (full y/z), then y slabs within the x overlap, then
    # z slabs within the xy overlap: the union is exactly box-cut.
    if ix0 > box[0] + _EPS:
        pieces.append((box[0], box[1], box[2], ix0, box[4], box[5]))
    if ix1 < box[3] - _EPS:
        pieces.append((ix1, box[1], box[2], box[3], box[4], box[5]))
    if iy0 > box[1] + _EPS:
        pieces.append((ix0, box[1], box[2], ix1, iy0, box[5]))
    if iy1 < box[4] - _EPS:
        pieces.append((ix0, iy1, box[2], ix1, box[4], box[5]))
    if iz0 > box[2] + _EPS:
        pieces.append((ix0, iy0, box[2], ix1, iy1, iz0))
    if iz1 < box[5] - _EPS:
        pieces.append((ix0, iy0, iz1, ix1, iy1, box[5]))
    return pieces


def _node_box(node: FormNode):
    return (node.x_m, node.y_m, node.z_m,
            node.x_m + node.w_m, node.y_m + node.d_m,
            node.z_m + node.h_m)


def _node_aabb(node: FormNode):
    """Plan AABB (exact when unrotated, bounding when rotated)."""
    pivot = (node.x_m + node.w_m / 2.0, node.y_m + node.d_m / 2.0)
    pts = [_rotate_xy(x, y, node.rotation_deg, pivot)
           for x in (node.x_m, node.x_m + node.w_m)
           for y in (node.y_m, node.y_m + node.d_m)]
    return (min(p[0] for p in pts), min(p[1] for p in pts),
            max(p[0] for p in pts), max(p[1] for p in pts))


def _overlap_len(a0, a1, b0, b1) -> float:
    return min(a1, b1) - max(a0, b0)


def _form_face_kind(node: FormNode, voids: list, sub, side: str):
    """'exterior' | 'court' | None for one sub-box face.

    A face on the node boundary is an exterior facade; a face lying
    on a void boundary (with real overlap against that void) is an
    inner court/atrium facade; anything else is a decomposition
    seam and carries no wall (interior is deferred, not faked).
    """
    eps = 1e-4
    if side == "south":
        if abs(sub[1] - node.y_m) < eps:
            return "exterior"
        return "court" if any(
            abs(sub[1] - (v.y_m + v.d_m)) < eps
            and _overlap_len(sub[0], sub[3], v.x_m, v.x_m + v.w_m) > eps
            and _overlap_len(sub[2], sub[5], v.z_m, v.z_m + v.h_m) > eps
            for v in voids) else None
    if side == "north":
        if abs(sub[4] - (node.y_m + node.d_m)) < eps:
            return "exterior"
        return "court" if any(
            abs(sub[4] - v.y_m) < eps
            and _overlap_len(sub[0], sub[3], v.x_m, v.x_m + v.w_m) > eps
            and _overlap_len(sub[2], sub[5], v.z_m, v.z_m + v.h_m) > eps
            for v in voids) else None
    if side == "west":
        if abs(sub[0] - node.x_m) < eps:
            return "exterior"
        return "court" if any(
            abs(sub[0] - (v.x_m + v.w_m)) < eps
            and _overlap_len(sub[1], sub[4], v.y_m, v.y_m + v.d_m) > eps
            and _overlap_len(sub[2], sub[5], v.z_m, v.z_m + v.h_m) > eps
            for v in voids) else None
    if abs(sub[3] - (node.x_m + node.w_m)) < eps:
        return "exterior"
    return "court" if any(
        abs(sub[3] - v.x_m) < eps
        and _overlap_len(sub[1], sub[4], v.y_m, v.y_m + v.d_m) > eps
        and _overlap_len(sub[2], sub[5], v.z_m, v.z_m + v.h_m) > eps
        for v in voids) else None


def _emit_form_wall(sb, node, dna, sub, side, kind, fl, zf0, zf1,
                    fh, building_id, instances, door_allowed,
                    floors_total=1, arch_notes=None,
                    loggia_state=None, sweeps=None,
                    lattice_state=None):
    """One facade segment decomposed around window/door openings."""
    wall_t = max(0.22, min(0.55, dna.wall_reveal_depth_m
                           if dna.wall_reveal_depth_m > 0 else 0.24))
    if side in ("south", "north"):
        span0, span = sub[0], sub[3] - sub[0]
        fixed = sub[1] if side == "south" else sub[4] - wall_t
        is_y = False
    else:
        span0, span = sub[1], sub[4] - sub[1]
        fixed = sub[0] if side == "west" else sub[3] - wall_t
        is_y = True
    yaw = {"south": 0.0, "north": 180.0, "west": 90.0,
           "east": 270.0}[side]
    # Inner court facades face the void, opposite the exterior yaw.
    if kind == "court":
        yaw = (yaw + 180.0) % 360.0
    wwr = (dna.wwr_map().get(side, dna.window_ratio_target)
           if kind == "exterior" else dna.window_ratio_target)
    win_w = dna.window_widths_m[-1] if dna.window_widths_m else 1.5
    win_h = min(dna.window_height_m, fh - 0.6)
    sill_h = min(dna.window_sill_m, max(0.0, fh - win_h - 0.35))
    win_tag = _window_kit_tag(dna)
    # WP-7 split grammar: rhythm bays + tripartite zone proportions,
    # parameter-driven only. Zone shortfall degradations are emitted
    # once per node by the caller, not per wall segment.
    bays = layout_facade_bays(span, dna, wwr)
    zones, _zone_degs = split_facade_zones(floors_total, dna, node.id)
    zone = next((name for name, fls in zones.items() if fl in fls),
                "shaft")
    win_h = min(fh - 0.6,
                win_h * ZONE_OPENING_HEIGHT_SCALE[zone])
    if zone == "base":
        sill_h = min(sill_h, BASE_SILL_CAP_M)
    win_h = min(win_h, max(0.3, fh - sill_h - 0.35))
    door_bay = (min(range(len(bays)),
                    key=lambda i: abs((bays[i].u0_m + bays[i].u1_m) / 2.0
                                      - span / 2.0))
                if bays else -1)
    tag = f"{node.id}:{kind}_{side}:f{fl}"

    def wbox(name, a0, a1, za, zb):
        if is_y:
            sb.box("exterior_wall", f"{tag}:{name}", "wall",
                   fixed, span0 + a0, za, fixed + wall_t, span0 + a1, zb)
        else:
            sb.box("exterior_wall", f"{tag}:{name}", "wall",
                   span0 + a0, fixed, za, span0 + a1, fixed + wall_t, zb)

    cursor = 0.0
    for b, bay in enumerate(bays):
        u0, u1 = bay.opening_u0_m, bay.opening_u1_m
        actual_win_w = u1 - u0
        is_door = door_allowed and b == door_bay
        if wwr <= 0 and not is_door:
            continue
        o_sill = 0.0 if is_door else sill_h
        o_h = min(2.2, fh - 0.35) if is_door else win_h
        loggia = None
        if side == "south" and kind == "exterior" and not is_door:
            loggia, _ln = loggia_recess_plan(
                dna, sub[4] - sub[1], fh)
            if loggia_state is not None:
                loggia_state["notes"].update(_ln)
                if loggia is not None:
                    loggia_state["emitted"] = True
        if loggia is not None:
            o_sill, o_h = 0.0, loggia.mouth_height_m
        o_top = o_sill + o_h
        if u0 > cursor + _EPS:
            wbox(f"pier_{b}", cursor, u0, zf0, zf1)
        if o_sill > _EPS:
            wbox(f"sill_{b}", u0, u1, zf0, zf0 + o_sill)
        if zf0 + o_top < zf1 - _EPS:
            wbox(f"head_{b}", u0, u1, zf0 + o_top, zf1)
        if not is_door and dna.opening_shape != "rectangular":
            profile = arch_opening_profile(dna, actual_win_w, o_h)
            if arch_notes is not None:
                arch_notes.update(profile.notes)
            for i, (a0, a1, za, zb) in enumerate(
                    profile.spandrel_boxes):
                wbox(f"arch_sp_{b}_{i}", u0 + a0, u0 + a1,
                     zf0 + o_sill + za, zf0 + o_sill + zb)
        if loggia is not None:
            _emit_loggia_recess(
                sb, f"{tag}:{b}", span0 + u0, span0 + u1, fixed,
                wall_t, loggia, zf0, zf1, sill_h, win_h, dna,
                arch_notes)
            if fl > 0:
                instances.append(KitInstance(
                    id=f"{building_id}:{tag}:loggia_railing_{b}",
                    building_id=building_id,
                    semantic_role="loggia_railing",
                    kit_tag="railing_glass_trim",
                    style_id=dna.id,
                    material_slot=_SLOT["accent"],
                    location_cm=_pt_ue(
                        span0 + (u0 + u1) / 2.0, fixed + 0.06, zf0,
                        (0.0, 0.0, 0.0), node.rotation_deg,
                        (node.x_m + node.w_m / 2.0,
                         node.y_m + node.d_m / 2.0)),
                    rotation_deg=[0.0, yaw - node.rotation_deg, 0.0],
                    target_bounds_cm=[
                        round(actual_win_w * 100, 1), 8.0, 105.0],
                    semantic_id=f"{tag}:loggia_{b}",
                ))
        cursor = u1
        um = (u0 + u1) / 2.0
        cx = fixed + wall_t / 2.0 if is_y else span0 + um
        cy = span0 + um if is_y else fixed + wall_t / 2.0
        if loggia is not None:
            cy = fixed + wall_t + loggia.depth_m + wall_t / 2.0
        instances.append(KitInstance(
            id=f"{building_id}:{tag}:{'door' if is_door else 'win'}_{b}",
            building_id=building_id,
            semantic_role="door_assembly" if is_door
            else "window_assembly",
            kit_tag="door_entrance" if is_door else win_tag,
            style_id=dna.id,
            material_slot=_SLOT["trim"] if is_door else _SLOT["glass"],
            location_cm=_pt_ue(
                cx, cy,
                zf0 + (sill_h if loggia is not None else o_sill),
                (0.0, 0.0, 0.0),
                               node.rotation_deg,
                               (node.x_m + node.w_m / 2.0,
                                node.y_m + node.d_m / 2.0)),
            # UE y is south (mirrored): CCW Parti rotation is
            # negative UE yaw.
            rotation_deg=[0.0, yaw - node.rotation_deg, 0.0],
            target_bounds_cm=[round(actual_win_w * 100, 1),
                              round(wall_t * 100, 1),
                              round((win_h if loggia is not None
                                     else o_h) * 100, 1)],
            semantic_id=f"{tag}:opening_{b}",
        ))
        # Channel B: lattice screen slats (WP-7, inc. 75)
        if not is_door and sweeps is not None \
                and lattice_state is not None \
                and dna.shading_type in _LATTICE_KIND:
            if loggia is not None:
                lattice_state["suppressed_loggia"] += 1
            else:
                # Exterior face plane; court faces look into the
                # void, so the offset flips with the yaw.
                outward = -1.0 if side in ("south", "west") else 1.0
                if kind == "court":
                    outward = -outward
                face = (fixed if outward < 0
                        else fixed + wall_t)
                plane = face + outward * LATTICE_FACE_OFFSET_M
                pivot = (node.x_m + node.w_m / 2.0,
                         node.y_m + node.d_m / 2.0)

                def _lat_pt(u_m, z_m, _plane=plane, _u0=u0,
                            _is_y=is_y, _z=zf0 + o_sill,
                            _pivot=pivot):
                    if _is_y:
                        return _pt_ue(_plane,
                                      span0 + _u0 + u_m,
                                      _z + z_m, (0.0, 0.0, 0.0),
                                      node.rotation_deg, _pivot)
                    return _pt_ue(span0 + _u0 + u_m, _plane,
                                  _z + z_m, (0.0, 0.0, 0.0),
                                  node.rotation_deg, _pivot)

                _emit_lattice_screen(
                    sweeps, lattice_state, building_id,
                    f"{tag}:bay{b}", dna, actual_win_w, o_h,
                    _lat_pt)
    if cursor < span - _EPS:
        wbox("pier_end", cursor, span, zf0, zf1)


def compile_form_recipe_hybrid(
        recipe: FormRecipe,
        dna: Optional[StyleDNA] = None,
        external_asset_mapping: Optional[dict] = None,
        ) -> HybridCompiledScene:
    """Compile a FormRecipe into a 3-channel HybridCompiledScene.

    Node x_m/y_m is the unrotated min corner; rotation_deg rotates
    the node CCW in plan about its footprint centre. Every op in
    FORM_OPS emits geometry; every shortfall (rotated
    carve, interpenetration, floating mass, unsupported bridge end,
    style features this compiler does not emit) is a named
    Degradation, never a silent substitution. Increment 157:
    ``external_asset_mapping`` (semantic -> UE asset path,
    user-declared) is plumbed to the tectonic kit; ``None``
    (default) leaves the payload exactly as before.
    """
    evaluation = evaluate_form_recipe(recipe)  # raises when invalid
    if dna is None:
        if recipe.style_id not in PRESETS:
            raise ValueError(
                f"unknown style_id {recipe.style_id!r}; "
                f"choose from {sorted(PRESETS)}")
        dna = PRESETS[recipe.style_id]
    _validate_dna(dna)
    solids = [n for n in recipe.nodes if not n.is_void]
    voids = [n for n in recipe.nodes if n.is_void]
    if not solids:
        raise ValueError(
            f"FormRecipe {recipe.name!r} has no solid nodes to compile")
    by_id = {n.id: n for n in recipe.nodes}
    building_id = recipe.name
    degs = list(evaluation.degradations)
    if dna.id != recipe.style_id:
        degs.append(Degradation(
            "capability_gap", recipe.name,
            f"style override {dna.id!r} used instead of recipe "
            f"style_id {recipe.style_id!r}"))
    trait_deg = _trait_degradation(
        building_id, dna, facade_grammar=True,
        string_course=any(n.op != "plinth_base" and n.floors >= 3
                          for n in solids))
    if trait_deg is not None:
        degs.append(trait_deg)
    unemitted = []
    if dna.opening_shape != "rectangular" \
            or dna.molding_complexity >= 0.35:
        unemitted.append(
            "window surround sweeps (the arch opening shape "
            "itself is emitted; only its trim sweep is not)")
    if dna.opening_shape != "rectangular":
        unemitted.append(
            f"arched entrance door ({dna.opening_shape} windows "
            "emitted, door opening stays rectangular)")
    if dna.structure_exposure != "concealed" \
            or dna.column_shape != "none":
        unemitted.append("exposed columns")
    if dna.panel_joint_module_m > 0.3:
        unemitted.append("facade panel joints")
    if dna.lighting_accent_targets:
        unemitted.append("lighting accent anchors")
    if unemitted:
        degs.append(Degradation(
            "capability_gap", recipe.name,
            "style features not emitted by the form compiler yet "
            "(WP-7 facade grammar): " + "; ".join(unemitted)))

    # Which voids actually subtract from which solids.
    applied: dict[str, list] = {n.id: [] for n in solids}
    for void in voids:
        cut_any = False
        for node in solids:
            box, cut = _node_box(node), _node_box(void)
            if _overlap_len(box[0], box[3], cut[0], cut[3]) <= _EPS \
                    or _overlap_len(box[1], box[4], cut[1], cut[4]) <= _EPS \
                    or _overlap_len(box[2], box[5], cut[2], cut[5]) <= _EPS:
                continue
            if node.rotation_deg or void.rotation_deg:
                degs.append(Degradation(
                    "capability_gap", void.id,
                    f"carve not subtracted from {node.id!r}: "
                    "subtraction involving a rotated volume is not "
                    "implemented; the solid is emitted whole and "
                    "the void lining/paving marks the intent"))
                continue
            applied[node.id].append(void)
            cut_any = True
            if void.op == "carve_atrium" \
                    and void.z_m + void.h_m < node.z_m + node.h_m - _EPS:
                degs.append(Degradation(
                    "capability_gap", void.id,
                    f"atrium capped by the slab above at "
                    f"{void.z_m + void.h_m:.2f}m; no skylight is "
                    "emitted"))
        if not cut_any and not any(
                d.element_id == void.id for d in degs):
            degs.append(Degradation(
                "capability_gap", void.id,
                "carve intersects no solid; emitted as open court "
                "paving only"))

    # Interpenetration / support / bridge-end honesty checks.
    for i, a in enumerate(solids):
        for b in solids[i + 1:]:
            aa, bb = _node_aabb(a), _node_aabb(b)
            vol = (_overlap_len(aa[0], aa[2], bb[0], bb[2])
                   * _overlap_len(aa[1], aa[3], bb[1], bb[3])
                   * _overlap_len(a.z_m, a.z_m + a.h_m,
                                  b.z_m, b.z_m + b.h_m))
            if vol > 0.01:
                degs.append(Degradation(
                    "capability_gap", f"{a.id}:{b.id}",
                    f"solids interpenetrate by ~{vol:.2f}m3"
                    + (" (rotated AABB estimate)"
                       if a.rotation_deg or b.rotation_deg else "")
                    + "; boolean union is not performed, internal "
                    "faces remain in the shell"))
    for node in solids:
        if node.op == "add_bridge":
            aa = _node_aabb(node)
            ends = (("west", aa[0], "x"), ("east", aa[2], "x")) \
                if node.w_m >= node.d_m else \
                (("south", aa[1], "y"), ("north", aa[3], "y"))
            for end_name, plane, axis in ends:
                supported = False
                for other in solids:
                    if other.id == node.id:
                        continue
                    ob = _node_aabb(other)
                    if _overlap_len(node.z_m, node.z_m + node.h_m,
                                    other.z_m,
                                    other.z_m + other.h_m) <= _EPS:
                        continue
                    if axis == "x" and _overlap_len(
                            aa[1], aa[3], ob[1], ob[3]) > _EPS \
                            and ob[0] - 0.05 <= plane <= ob[2] + 0.05:
                        supported = True
                    if axis == "y" and _overlap_len(
                            aa[0], aa[2], ob[0], ob[2]) > _EPS \
                            and ob[1] - 0.05 <= plane <= ob[3] + 0.05:
                        supported = True
                if not supported:
                    degs.append(Degradation(
                        "capability_gap", node.id,
                        f"bridge {end_name} end touches no solid; "
                        "the span is emitted unsupported"))
        elif node.op == "cantilever":
            parent = by_id.get(node.parent_id)
            if parent is not None and not parent.is_void:
                aa, bb = _node_aabb(node), _node_aabb(parent)
                area = (_overlap_len(aa[0], aa[2], bb[0], bb[2])
                        * _overlap_len(aa[1], aa[3], bb[1], bb[3]))
                if area <= _EPS:
                    degs.append(Degradation(
                        "capability_gap", node.id,
                        f"cantilever footprint does not overlap "
                        f"parent {parent.id!r} in plan; emitted "
                        "unsupported"))
        elif node.z_m > 0.55 and node.op != "plinth_base":
            aa = _node_aabb(node)
            supported = any(
                other.id != node.id
                and abs(other.z_m + other.h_m - node.z_m) <= 0.05
                and _overlap_len(aa[0], aa[2],
                                 _node_aabb(other)[0],
                                 _node_aabb(other)[2]) > 0.1
                and _overlap_len(aa[1], aa[3],
                                 _node_aabb(other)[1],
                                 _node_aabb(other)[3]) > 0.1
                for other in solids)
            if not supported:
                degs.append(Degradation(
                    "capability_gap", node.id,
                    f"mass floats at z={node.z_m:.2f}m with no solid "
                    "touching its underside; emitted as authored"))

    shells: list[ShellMesh] = []
    sweeps: list[ProfileSweep] = []
    instances: list[KitInstance] = []
    form_arch_notes: set = set()
    form_loggia_state = {"notes": set(), "emitted": False}
    form_lattice_state = _lattice_state()

    for node in solids:
        pivot = (node.x_m + node.w_m / 2.0, node.y_m + node.d_m / 2.0)
        sb = _ShellBuilder(f"{building_id}:{node.id}:shell",
                           building_id, dna.id, (0.0, 0.0, 0.0),
                           node.rotation_deg, pivot)
        if node.op == "plinth_base" or node.floors == 0:
            sb.box("plinth", f"{node.id}:plinth", "floor",
                   node.x_m, node.y_m, node.z_m,
                   node.x_m + node.w_m, node.y_m + node.d_m,
                   node.z_m + node.h_m)
            sweeps.append(ProfileSweep(
                id=f"{building_id}:{node.id}:plinth_trim",
                building_id=building_id, kind="plinth_trim",
                semantic_id=f"{node.id}:plinth",
                material_slot=_SLOT["accent"],
                path_cm=[_pt_ue(x, y, node.z_m + node.h_m,
                                (0.0, 0.0, 0.0), node.rotation_deg, pivot)
                         for x, y in (
                             (node.x_m, node.y_m),
                             (node.x_m + node.w_m, node.y_m),
                             (node.x_m + node.w_m,
                              node.y_m + node.d_m),
                             (node.x_m, node.y_m + node.d_m))],
                profile_2d_cm=[[0.0, 0.0], [8.0, 0.0], [8.0, -10.0],
                               [0.0, -14.0]],
                closed_path=True))
            shells.append(sb.build())
            continue

        floors = max(1, node.floors)
        fh = node.h_m / floors
        _zones, zone_degs = split_facade_zones(floors, dna, node.id)
        degs.extend(zone_degs)
        node_voids = applied[node.id]
        sub_boxes = [_node_box(node)]
        for void in node_voids:
            cut = _node_box(void)
            sub_boxes = [piece for box in sub_boxes
                         for piece in _box_subtract(box, cut)]
        carved = bool(node_voids)
        if not sub_boxes:
            degs.append(Degradation(
                "capability_gap", node.id,
                "carve removes the whole solid; nothing emitted"))
            continue
        roof_form = node.roof_form
        if carved and roof_form != "flat":
            degs.append(Degradation(
                "capability_gap", node.id,
                f"roof_form {roof_form!r} over a carved solid "
                "is not built; flat cap pieces are emitted instead"))
            roof_form = "flat"
        node_dna = replace(
            dna, roof=_FORM_ROOF_MAP[roof_form],
            roof_curve_concavity=max(dna.roof_curve_concavity, 0.18)
            if node.roof_form == "hip_gable"
            else dna.roof_curve_concavity)
        # node_dna is deliberately not re-validated: 'shed' and the
        # WP-5 forms are legal form roofs the roof compiler emits,
        # but StyleDNA ROOF_PREFS does not list them yet.

        for idx, sub in enumerate(sub_boxes):
            # Floor slabs (never spanning a carved void).
            for fl in range(floors):
                level = node.z_m + fl * fh
                if sub[2] - _EPS <= level < sub[5] - _EPS:
                    kind_id = (f"{node.id}:soffit" if fl == 0
                               and node.op == "cantilever"
                               else f"{node.id}:slab_f{fl}")
                    sb.box("slab", f"{kind_id}#{idx}", "floor",
                           sub[0], sub[1], level - 0.18,
                           sub[3], sub[4], level)
            if sub[2] > node.z_m + _EPS and all(
                    abs(sub[2] - (node.z_m + fl * fh)) > _EPS
                    for fl in range(floors + 1)):
                sb.box("slab", f"{node.id}:cap_slab#{idx}", "floor",
                       sub[0], sub[1], sub[2] - 0.18,
                       sub[3], sub[4], sub[2])
            # Facade walls per floor segment.
            for fl in range(floors):
                zf0 = max(sub[2], node.z_m + fl * fh)
                zf1 = min(sub[5], node.z_m + (fl + 1) * fh)
                if zf1 - zf0 <= _EPS:
                    continue
                for side in ("south", "north", "west", "east"):
                    kind = _form_face_kind(node, node_voids, sub, side)
                    if kind is None:
                        continue
                    # Door only on the piece holding the south
                    # facade centre, so a carved podium does not
                    # grow one entrance per decomposition piece.
                    door_allowed = (
                        kind == "exterior" and side == "south"
                        and fl == 0 and node.z_m <= 1.0
                        and node.role in ("main", "podium")
                        and node.op == "base_mass"
                        and sub[0] - _EPS
                        <= node.x_m + node.w_m / 2.0
                        <= sub[3] + _EPS)
                    _emit_form_wall(sb, node, dna, sub, side, kind,
                                    fl, zf0, zf1, fh, building_id,
                                    instances, door_allowed,
                                    floors_total=floors,
                                    arch_notes=form_arch_notes,
                                    loggia_state=form_loggia_state,
                                    sweeps=sweeps,
                                    lattice_state=form_lattice_state)
            # Roof on pieces reaching the node top.
            if abs(sub[5] - (node.z_m + node.h_m)) < 1e-4:
                if carved:
                    # Flat cap piece + parapet only on facade
                    # faces (exterior edge and court guard), never
                    # along decomposition seams.
                    sb.box("slab", f"{node.id}:roof_slab#{idx}",
                           "roof", sub[0], sub[1], sub[5] - 0.2,
                           sub[3], sub[4], sub[5])
                    pt, ph = 0.2, 0.65
                    for side in ("south", "north", "west", "east"):
                        if _form_face_kind(node, node_voids, sub,
                                           side) is None:
                            continue
                        if side == "south":
                            rect = (sub[0], sub[1], sub[3], sub[1] + pt)
                        elif side == "north":
                            rect = (sub[0], sub[4] - pt, sub[3], sub[4])
                        elif side == "west":
                            rect = (sub[0], sub[1], sub[0] + pt, sub[4])
                        else:
                            rect = (sub[3] - pt, sub[1], sub[3], sub[4])
                        sb.box("parapet",
                               f"{node.id}:parapet_{side}#{idx}", "wall",
                               rect[0], rect[1], sub[5],
                               rect[2], rect[3], sub[5] + ph)
                else:
                    vol = MassingVolume(
                        id=node.id, role=node.role, x_m=sub[0],
                        y_m=sub[1], w_m=sub[3] - sub[0],
                        d_m=sub[4] - sub[1], base_floor=0, floors=1,
                        floor_height_m=fh)
                    _compile_curved_or_pitched_roof(
                        sb, vol, node_dna, sub[5], building_id,
                        (0.0, 0.0, 0.0), sweeps, instances,
                        node.rotation_deg, pivot)
        if not carved:
            sweeps.append(ProfileSweep(
                id=f"{building_id}:{node.id}:cornice",
                building_id=building_id, kind="cornice",
                semantic_id=f"{node.id}:eave_line",
                material_slot=_SLOT["accent"],
                path_cm=[_pt_ue(x, y, node.z_m + node.h_m,
                                (0.0, 0.0, 0.0), node.rotation_deg, pivot)
                         for x, y in (
                             (node.x_m, node.y_m),
                             (node.x_m + node.w_m, node.y_m),
                             (node.x_m + node.w_m,
                              node.y_m + node.d_m),
                             (node.x_m, node.y_m + node.d_m))],
                profile_2d_cm=(
                    [[round(u * 100, 2), round(v * 100, 2)]
                     for u, v in dna.cornice_profile_2d]
                    if dna.cornice_profile_2d
                    else [[0.0, 0.0], [18.0, 0.0], [22.0, 16.0],
                          [0.0, 16.0]]),
                closed_path=True))
        # WP-7 string courses at tripartite zone boundaries.
        # Uncarved: one closed perimeter sweep per boundary (same
        # point order/profile convention as cornice). Carved: the
        # band runs per facade segment -- exterior and court faces
        # only, never across the void or along decomposition seams;
        # court segments traverse reversed so the profile projects
        # into the court, matching the exterior convention.
        bounds, _bound_degs = string_course_boundaries(
            floors, dna, node.id)
        for bound in bounds:
            z_band = node.z_m + bound.level_floor * fh
            band_id = (f"{bound.below_zone}_{bound.above_zone}")
            profile = string_course_profile_cm(dna)
            if not carved:
                sweeps.append(ProfileSweep(
                    id=f"{building_id}:{node.id}:"
                       f"string_course_{band_id}",
                    building_id=building_id, kind="string_course",
                    semantic_id=f"{node.id}:string_course:"
                                f"{bound.below_zone}->"
                                f"{bound.above_zone}",
                    material_slot=_SLOT["accent"],
                    path_cm=[_pt_ue(x, y, z_band, (0.0, 0.0, 0.0),
                                    node.rotation_deg, pivot)
                             for x, y in (
                                 (node.x_m, node.y_m),
                                 (node.x_m + node.w_m, node.y_m),
                                 (node.x_m + node.w_m,
                                  node.y_m + node.d_m),
                                 (node.x_m, node.y_m + node.d_m))],
                    profile_2d_cm=profile,
                    closed_path=True))
                continue
            for idx, sub in enumerate(sub_boxes):
                if not sub[2] - _EPS <= z_band < sub[5] - _EPS:
                    continue
                for side in ("south", "north", "west", "east"):
                    kind = _form_face_kind(node, node_voids, sub, side)
                    if kind is None:
                        continue
                    # Exterior faces run the full segment; court
                    # faces are clipped to each void they actually
                    # face, so no band runs along an interior
                    # decomposition seam inside the solid.
                    if kind == "exterior":
                        spans = [(sub[0], sub[3])] if side in (
                            "south", "north") else [(sub[1], sub[4])]
                    else:
                        spans = []
                        for v in node_voids:
                            if side == "south" and abs(
                                    sub[1] - (v.y_m + v.d_m)) < 1e-4:
                                spans.append((max(sub[0], v.x_m),
                                              min(sub[3],
                                                  v.x_m + v.w_m)))
                            elif side == "north" and abs(
                                    sub[4] - v.y_m) < 1e-4:
                                spans.append((max(sub[0], v.x_m),
                                              min(sub[3],
                                                  v.x_m + v.w_m)))
                            elif side == "west" and abs(
                                    sub[0] - (v.x_m + v.w_m)) < 1e-4:
                                spans.append((max(sub[1], v.y_m),
                                              min(sub[4],
                                                  v.y_m + v.d_m)))
                            elif side == "east" and abs(
                                    sub[3] - v.x_m) < 1e-4:
                                spans.append((max(sub[1], v.y_m),
                                              min(sub[4],
                                                  v.y_m + v.d_m)))
                        spans = [sp for sp in spans
                                 if sp[1] - sp[0] > _EPS]
                    for si, (a0, a1) in enumerate(spans):
                        if side == "south":
                            pts = [(a0, sub[1]), (a1, sub[1])]
                        elif side == "north":
                            pts = [(a1, sub[4]), (a0, sub[4])]
                        elif side == "west":
                            pts = [(sub[0], a1), (sub[0], a0)]
                        else:
                            pts = [(sub[3], a0), (sub[3], a1)]
                        if kind == "court":
                            pts.reverse()
                        sweeps.append(ProfileSweep(
                            id=f"{building_id}:{node.id}:"
                               f"string_course_{band_id}"
                               f"#{idx}_{side}_{si}",
                            building_id=building_id,
                            kind="string_course",
                            semantic_id=f"{node.id}:string_course:"
                                        f"{bound.below_zone}->"
                                        f"{bound.above_zone}:"
                                        f"{kind}_{side}#{idx}",
                            material_slot=_SLOT["accent"],
                            path_cm=[_pt_ue(x, y, z_band,
                                            (0.0, 0.0, 0.0))
                                     for x, y in pts],
                            profile_2d_cm=profile,
                            closed_path=False))
        # WP-7 diagonal struts (increment 74), same plan as the
        # volume path. A carved solid gets none: members would
        # float across the court void, named instead.
        if dna.cantilever_strategy == "diagonal_struts":
            if carved:
                degs.append(Degradation(
                    "capability_gap", node.id,
                    "diagonal_struts not emitted on a carved "
                    "solid: members would float across the "
                    "court void"))
            else:
                _emit_diagonal_struts(
                    sweeps, degs, building_id, node.id,
                    node.x_m, node.y_m, node.w_m, node.d_m,
                    node.z_m, floors, fh,
                    rotation_deg=node.rotation_deg, pivot_m=pivot,
                    door_centre_u=(node.w_m / 2.0
                                   if node.z_m <= 1.0
                                   and node.role in ("main",
                                                     "podium")
                                   and node.op == "base_mass"
                                   else None))
        # WP-7 eave brackets (increment 76), same plan as the
        # volume path. A carved solid gets none: the eave line
        # is broken by the court, named instead.
        if dna.cantilever_strategy == "stepped_brackets":
            if carved:
                degs.append(Degradation(
                    "capability_gap", node.id,
                    "eave brackets not emitted on a carved "
                    "solid: the eave line is broken by the "
                    "court void"))
            else:
                _emit_eave_brackets(
                    sweeps, degs, building_id, node.id,
                    node.x_m, node.y_m, node.w_m, node.d_m,
                    node.z_m + node.h_m, dna,
                    rotation_deg=node.rotation_deg, pivot_m=pivot)
        # WP-7 perimeter gallery (increment 77), same plan as
        # the volume path. Ground solids only; a carved solid
        # gets none (deck would cross the court), named instead.
        if dna.gallery_depth_m > 0 and node.z_m <= 1.0:
            if carved:
                degs.append(Degradation(
                    "capability_gap", node.id,
                    "perimeter gallery not emitted on a carved "
                    "solid: the deck would cross the court void"))
            else:
                _emit_perimeter_gallery(
                    sb, sweeps, degs, building_id, node.id,
                    node.x_m, node.y_m, node.w_m, node.d_m,
                    node.z_m, fh, dna,
                    rotation_deg=node.rotation_deg, pivot_m=pivot,
                    door_centre_u=(node.w_m / 2.0
                                   if node.role in ("main",
                                                    "podium")
                                   and node.op == "base_mass"
                                   else None))
        # Setback terrace ring on the parent roof.
        if node.op == "setback":
            parent = by_id.get(node.parent_id)
            if parent is None or parent.is_void:
                degs.append(Degradation(
                    "capability_gap", node.id,
                    "setback has no solid parent; no terrace ring "
                    "is emitted"))
            elif node.rotation_deg or parent.rotation_deg:
                degs.append(Degradation(
                    "capability_gap", node.id,
                    "setback terrace ring not emitted for a "
                    "rotated setback/parent"))
            elif parent.roof_form != "flat":
                degs.append(Degradation(
                    "capability_gap", node.id,
                    f"setback sits on a {parent.roof_form!r} parent "
                    "roof; no terrace ring is emitted"))
            elif abs(parent.z_m + parent.h_m - node.z_m) > 0.05 \
                    or node.x_m < parent.x_m - _EPS \
                    or node.y_m < parent.y_m - _EPS \
                    or node.x_m + node.w_m \
                    > parent.x_m + parent.w_m + _EPS \
                    or node.y_m + node.d_m \
                    > parent.y_m + parent.d_m + _EPS:
                degs.append(Degradation(
                    "capability_gap", node.id,
                    "setback footprint is not inside the parent "
                    "roof at its top level; no terrace ring is "
                    "emitted"))
            else:
                strips = (
                    ("south", parent.x_m, parent.y_m,
                     parent.x_m + parent.w_m, node.y_m),
                    ("north", parent.x_m, node.y_m + node.d_m,
                     parent.x_m + parent.w_m,
                     parent.y_m + parent.d_m),
                    ("west", parent.x_m, node.y_m, node.x_m,
                     node.y_m + node.d_m),
                    ("east", node.x_m + node.w_m, node.y_m,
                     parent.x_m + parent.w_m,
                     node.y_m + node.d_m),
                )
                for name, x0, y0, x1, y1 in strips:
                    sb.box("terrace_platform",
                           f"{node.id}:terrace_{name}", "floor",
                           x0, y0, node.z_m, x1, y1, node.z_m + 0.08)
        shells.append(sb.build())

    # Void floors: court paving / atrium floor piece.
    if voids:
        vsb = _ShellBuilder(f"{building_id}:voids:shell",
                            building_id, dna.id)
        for void in voids:
            kind = ("courtyard_paving" if void.op == "carve_court"
                    else "slab")
            vsb.box(kind, f"{void.id}:floor", "floor",
                    void.x_m, void.y_m, void.z_m - 0.12,
                    void.x_m + void.w_m, void.y_m + void.d_m,
                    void.z_m)
        shells.append(vsb.build())

    _flush_lattice_state(degs, recipe.name, dna,
                         form_lattice_state)
    for note in sorted(form_arch_notes):
        degs.append(Degradation(
            "capability_gap", recipe.name, note))
    for note in sorted(form_loggia_state["notes"]):
        degs.append(Degradation(
            "capability_gap", recipe.name, note))
    if form_loggia_state["emitted"]:
        degs.append(Degradation(
            "capability_gap", recipe.name,
            f"recessed loggia ({dna.loggia_depth_m:.2f}m) emitted "
            "on south exterior bays only; court/other facades "
            "keep flat windows and the entrance bay stays a "
            "door, no loggia furniture/planting is modelled"))
    if not any(i.kit_tag == "door_entrance" for i in instances):
        degs.append(Degradation(
            "capability_gap", recipe.name,
            "no entrance door emitted (no ground-level main/podium "
            "base_mass with a south span >= 2.2m)"))
    metrics = _build_metrics(1, len(voids), shells, sweeps,
                             instances, [dna.id])
    kits, kit_degs = tectonic_kits_for_dnas(
        [dna], external_asset_mapping)
    degs.extend(kit_degs)
    return HybridCompiledScene(
        schema_version=HYBRID_SCHEMA_VERSION,
        frame=HYBRID_FRAME,
        units="cm",
        scene_name=recipe.name,
        shells=shells,
        sweeps=sweeps,
        instances=instances,
        material_palettes={dna.id: asdict(dna.materials)},
        metrics=metrics,
        degradations=degs,
        tectonic_kits=kits,
    )

"""3-Channel Hybrid Geometry Compiler (HybridCompiledScene v2).

Upgrades Parti's compilation output from bare flat-box meshes to a
true Unreal Engine 5 architectural delivery contract:

- **Channel A (shells)**: Continuous structural geometry (plinths,
  exterior walls with deep window/door reveals, interior partitions,
  floor slabs, curved/pitched roofs with real eave overhangs,
  courtyard/plaza paving) in UE centimetres (`x east, y south, z up`).
  Compiled in UE5 to DynamicMesh (preview) -> Nanite StaticMesh (bake).
- **Channel B (sweeps)**: Parametric 2D profiles swept along 3D
  polylines (cornices, plinth mouldings, tripartite string courses,
  arched window surrounds, roof ridges). Compiled in UE5 via
  GeometryScript `AppendSweepPolygon` for crisp architectural shadow
  lines without hand-building meshes.
- **Channel C (instances)**: Semantic Tectonic Kit instances
  (windows, doors, columns, shading louvers, ornament nodes, accent
  lights) with exact UE transforms and target bounds. Compiled in UE5
  via `InstancedStaticMesh (ISM)` so users can seamlessly bind Quixel
  Megascans / Fab asset packs or studio kits without breaking plan
  logic.

Works identically for both single buildings (``compile_typology_hybrid``)
and multi-building complexes (``compile_masterplan_hybrid``).
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field, replace
from typing import Optional

from .compile import MATERIAL_SLOTS
from .facade_grammar import (BASE_SILL_CAP_M, LOGGIA_CHEEK_M,
                             ZONE_OPENING_HEIGHT_SCALE,
                             STRUT_FACE_OFFSET_M, STRUT_SECTION_M,
                             BRACKET_SECTION_M, BRACKET_STACK_M,
                             GALLERY_COLUMN_SECTION_M,
                             LATTICE_FACE_OFFSET_M,
                             arch_opening_profile,
                             diagonal_strut_plan, eave_bracket_plan,
                             lattice_screen_plan,
                             layout_facade_bays, loggia_recess_plan,
                             perimeter_gallery_plan,
                             split_facade_zones,
                             string_course_boundaries,
                             string_course_profile_cm)
from .form_grammar import FormNode, FormRecipe, evaluate_form_recipe
from .geometry import arch_points, roof_curve_deflection, to_ue_cm
from .ir import BuildingPlan, Degradation, FloorPlan, Program, Site
from .masterplan import BuildingSlot, MasterplanResult
from .openings import OpeningKind, OpeningParams, WallEdge, generate_openings
from .style import PRESETS, StyleDNA, apply_style
from .typology import MassingVolume, TypologyPlan

HYBRID_SCHEMA_VERSION = "2"
HYBRID_FRAME = "ue_cm:x_east,y_south,z_up"
_SLOT_BY_NAME = {name: number for number, name in MATERIAL_SLOTS.items()}
_SLOT = {
    "slab": _SLOT_BY_NAME["slab"],
    "floor": _SLOT_BY_NAME["slab"],
    "primary_wall": _SLOT_BY_NAME["primary_wall"],
    "wall": _SLOT_BY_NAME["primary_wall"],
    "glass": _SLOT_BY_NAME["glass"],
    "roof_surface": _SLOT_BY_NAME["roof_surface"],
    "roof": _SLOT_BY_NAME["roof_surface"],
    "trim": _SLOT_BY_NAME["trim"],
    "accent": _SLOT_BY_NAME["trim"],
}
_EPS = 1e-6
_DOOR_ROLES = ("main", "entry_wing", "podium")


def _window_kit_tag(dna: StyleDNA) -> str:
    if dna.opening_shape == "pointed_arch":
        return "window_pointed_arch"
    if dna.opening_shape == "round_arch":
        return "window_arched"
    return ("window_ribbon"
            if 0 < dna.opening_aspect_ratio <= 0.35
            else "window_standard")


def _validate_dna(dna: StyleDNA) -> None:
    """Reject an invalid StyleDNA at the compiler door.

    Without this, ``roof="mansard"`` silently compiled as gable and a
    negative window width reached the UE contract as a negative
    ``target_bounds_cm`` — validation existed but this entry point
    never called it.
    """
    errs = dna.validate()
    if errs:
        raise ValueError(
            f"invalid StyleDNA {dna.id!r}: " + "; ".join(errs))


def _unconsumed_traits(dna: StyleDNA,
                       facade_grammar: bool = False,
                       string_course: bool = False) -> list[str]:
    """Style traits this compiler does not actually emit.

    Legal DNA values that produce no geometry/instance here must be
    named in the receipt, not silently dropped (e.g. ando_concrete's
    panel joints). Diagonal struts are emitted since increment 74
    and name their own partial boundary at the emission site.
    """
    out: list[str] = []
    for trait in dna.unsupported_traits:
        out.append(f"unsupported trait {trait!r}")
    # Lattice screens (vertical louvers / horizontal fins /
    # perforated grid) are emitted since increment 75 and name
    # their own boundary/refusal at the emission site.
    if dna.shading_type == "deep_reveal":
        out.append("shading_type 'deep_reveal' (no distinct shading "
                   "geometry; only wall reveal thickness)")
    if dna.cantilever_strategy == "transfer_beam":
        out.append("cantilever_strategy 'transfer_beam' "
                   "(stepped_brackets and diagonal_struts are "
                   "emitted; a transfer beam is not)")
    columns_emitted = (
        dna.structure_exposure != "concealed"
        or dna.column_shape != "none"
        or dna.corner_treatment == "chamfered_pilaster")
    for node in dna.ornament_nodes:
        if node.anchor == "column_capital" and columns_emitted:
            continue
        if node.anchor == "roof_ridge_end" and dna.ridge_ornament \
                and dna.roof in ("gable", "hip", "any"):
            continue
        out.append(f"ornament node {node.kind!r} at anchor "
                   f"{node.anchor!r} (anchor not emitted)")
    if dna.rhythm_pattern and not facade_grammar:
        out.append(f"rhythm_pattern {dna.rhythm_pattern!r} "
                   "(bay rhythm is uniform)")
    if dna.relief_depth_m > 0:
        out.append(f"relief_depth_m {dna.relief_depth_m:g} "
                   "(no facade-relief geometry)")
    if dna.panel_joint_module_m > 0 or dna.panel_joint_groove_m > 0:
        out.append(f"panel joints module {dna.panel_joint_module_m:g}m "
                   f"/ groove {dna.panel_joint_groove_m:g}m "
                   "(no panel-joint geometry)")
    if tuple(dna.tripartite_ratio) != (0.0, 1.0, 0.0):
        if facade_grammar and string_course:
            pass  # zone proportions + boundary string courses emitted
        elif facade_grammar:
            out.append(
                f"tripartite_ratio {tuple(dna.tripartite_ratio)} "
                "(string-course sweep not emitted: no solid/volume "
                "reaches 3 floors, so no zone boundary exists "
                "to mark)")
        else:
            out.append(
                f"tripartite_ratio {tuple(dna.tripartite_ratio)} "
                "(string course position is fixed, ratio unused)")
    elif dna.composition == "tripartite":
        # Declared tripartite composition with a plain ratio has no
        # zone boundary to mark; the old fixed floor-1 band is gone
        # from every path, so name it instead of silently dropping.
        out.append("composition 'tripartite' with plain "
                   "tripartite_ratio (0, 1, 0) (no zone boundary, "
                   "no string course emitted)")
    for target in dna.lighting_accent_targets:
        if target != "under_eave":
            out.append(f"lighting accent {target!r} placed at the "
                       "south facade centre (anchor approximated)")
    if dna.ornament_density > 0:
        out.append(f"ornament_density {dna.ornament_density:g} "
                   "(no ornament-density backend)")
    if dna.weathering_rain_streak > 0 or dna.weathering_moss_height_m > 0 \
            or dna.weathering_edge_wear > 0:
        out.append("weathering rules (no weathering channel in "
                   "hybrid scene)")
    if dna.material_roughness:
        out.append("material_roughness (palettes carry no roughness)")
    if dna.lighting_wash_temp_k:
        out.append(f"lighting_wash_temp_k {dna.lighting_wash_temp_k:g} "
                   "(accent lights carry no colour temperature)")
    return out


def _trait_degradation(building_id: str, dna: StyleDNA,
                       facade_grammar: bool = False,
                       string_course: bool = False):
    traits = _unconsumed_traits(dna, facade_grammar, string_course)
    if not traits:
        return None
    return Degradation(
        "capability_gap", building_id,
        f"style {dna.id!r} traits not emitted by hybrid compiler: "
        + "; ".join(traits))


def _emit_diagonal_struts(sweeps, degradations, building_id,
                          element_id, x_m, y_m, w_m, d_m, z_base,
                          floors, floor_height_m,
                          offset_m=(0.0, 0.0, 0.0),
                          rotation_deg=0.0, pivot_m=(0.0, 0.0),
                          door_centre_u=None, suppressed=()):
    """WP-7 diagonal struts v0, shared by both compilers.

    One square-section member per structural bay per floor on the
    south/north facades, direction alternating per bay (nodes on
    floor lines), centreline offset off the wall face so the
    member reads as expressed structure, not a line on glass.
    The entrance bay on the south ground floor is skipped by
    name -- a strut across the door is a defect, not a diagrid.
    East/west facades, node gussets, tie rods and any cantilever
    load claim are named unemitted; the section is a magnitude,
    not sized structure."""
    plan, notes = diagonal_strut_plan(w_m, floor_height_m)
    if plan is None:
        for note in notes:
            degradations.append(Degradation(
                "capability_gap", f"{building_id}:{element_id}",
                note))
        return 0
    half_cm = round(STRUT_SECTION_M * 50.0, 1)
    profile = [[-half_cm, -half_cm], [half_cm, -half_cm],
               [half_cm, half_cm], [-half_cm, half_cm]]
    count = 0
    skipped_door = 0
    for side, fy in (("south", y_m - STRUT_FACE_OFFSET_M),
                     ("north", y_m + d_m + STRUT_FACE_OFFSET_M)):
        for fl in range(floors):
            zf0 = z_base + fl * floor_height_m
            zf1 = zf0 + floor_height_m
            for bi, (u0, u1, rises_right) in enumerate(plan.bays):
                if side == "south" and fl == 0 \
                        and door_centre_u is not None \
                        and u0 <= door_centre_u <= u1:
                    skipped_door += 1
                    continue
                lo, hi = ((u0, u1) if rises_right else (u1, u0))
                sweeps.append(ProfileSweep(
                    id=(f"{building_id}:{element_id}:dstrut_"
                        f"{side}_f{fl}_b{bi}"),
                    building_id=building_id,
                    kind="diagonal_strut",
                    semantic_id=(f"{element_id}:diagonal_strut:"
                                 f"{side}_f{fl}_b{bi}"),
                    material_slot=_SLOT["accent"],
                    path_cm=[
                        _pt_ue(x_m + lo, fy, zf0, offset_m,
                               rotation_deg, pivot_m),
                        _pt_ue(x_m + hi, fy, zf1, offset_m,
                               rotation_deg, pivot_m)],
                    profile_2d_cm=profile,
                    closed_path=False))
                count += 1
    detail = (
        f"diagonal_struts emitted on south/north facades only "
        f"({count} members, bay {plan.bay_width_m:g}m, "
        f"{plan.angle_deg:g} degrees, "
        f"{STRUT_SECTION_M:g}m square section is a magnitude "
        "not sized structure); east/west facades, node gussets "
        "and tie rods not emitted, no cantilever load claim")
    if skipped_door:
        detail += ("; south ground-floor entrance bay "
                   "strut(s) omitted so the door stays clear")
    if suppressed:
        detail += ("; " + " and ".join(suppressed) +
                   " suppressed where the struts run")
    degradations.append(Degradation(
        "capability_gap", f"{building_id}:{element_id}", detail))
    return count


def _emit_eave_brackets(sweeps, degradations, building_id,
                        element_id, x_m, y_m, w_m, d_m, z_top,
                        dna, offset_m=(0.0, 0.0, 0.0),
                        rotation_deg=0.0, pivot_m=(0.0, 0.0)):
    """WP-7 eave brackets / 斗拱 v0, shared by both compilers.

    Abstract layered brackets on the south/north column-head
    line: a dou block plus two tiers, each tier an outward arm
    carrying a transverse arm at its tip, projection growing
    toward the eave drip. Replaces the pre-76 token instance
    (bounds only, no members) and the deep-eave inference --
    only a declared stepped_brackets strategy emits. East/west
    and corner brackets, 昂/耍头, painted decoration and any
    load claim are named unemitted; sections are magnitudes."""
    plan, notes = eave_bracket_plan(w_m, dna.eave_depth_m)
    if plan is None:
        for note in notes:
            degradations.append(Degradation(
                "capability_gap", f"{building_id}:{element_id}",
                note))
        return 0
    half_cm = round(BRACKET_SECTION_M * 50.0, 1)
    profile = [[-half_cm, -half_cm], [half_cm, -half_cm],
               [half_cm, half_cm], [-half_cm, half_cm]]
    dou_half_cm = 12.0
    dou_profile = [[-dou_half_cm, -dou_half_cm],
                   [dou_half_cm, -dou_half_cm],
                   [dou_half_cm, dou_half_cm],
                   [-dou_half_cm, dou_half_cm]]
    members = 0

    def add(tag, pts, prof=profile):
        nonlocal members
        sweeps.append(ProfileSweep(
            id=f"{building_id}:{element_id}:ebracket_{tag}",
            building_id=building_id, kind="eave_bracket",
            semantic_id=f"{element_id}:eave_bracket:{tag}",
            material_slot=_SLOT["accent"],
            path_cm=[_pt_ue(px, py, pz, offset_m,
                            rotation_deg, pivot_m)
                     for px, py, pz in pts],
            profile_2d_cm=prof, closed_path=False))
        members += 1

    for side, face_y, out in (("south", y_m, -1.0),
                              ("north", y_m + d_m, 1.0)):
        for bi, u in enumerate(plan.positions_m):
            bx = x_m + u
            add(f"{side}_{bi}_dou",
                [(bx, face_y + out * 0.07,
                  z_top - BRACKET_STACK_M),
                 (bx, face_y + out * 0.07, z_top - 0.42)],
                dou_profile)
            for ti, (dz, t_len, o_len) in enumerate(plan.tiers):
                z = z_top + dz
                add(f"{side}_{bi}_t{ti}_out",
                    [(bx, face_y, z),
                     (bx, face_y + out * o_len, z)])
                add(f"{side}_{bi}_t{ti}_cross",
                    [(bx - t_len / 2.0, face_y + out * o_len, z),
                     (bx + t_len / 2.0, face_y + out * o_len, z)])
    detail = (
        f"eave brackets (abstracted dougong) emitted on "
        f"south/north column-head lines only "
        f"({len(plan.positions_m) * 2} brackets, spacing "
        f"{plan.spacing_m:g}m, projection "
        f"{plan.projection_m:g}m under a "
        f"{dna.eave_depth_m:g}m eave, {members} members, "
        f"{BRACKET_SECTION_M:g}m section is a magnitude not "
        "sized timber); east/west and corner brackets, "
        "ang/shuatou members and painted decoration not "
        "emitted, not a historical bracket-set system, no "
        "eave load claim")
    for note in plan.notes:
        detail += "; " + note
    degradations.append(Degradation(
        "capability_gap", f"{building_id}:{element_id}", detail))
    return members


def _emit_perimeter_gallery(sb, sweeps, degradations, building_id,
                            element_id, x_m, y_m, w_m, d_m,
                            z_base, floor_height_m, dna,
                            offset_m=(0.0, 0.0, 0.0),
                            rotation_deg=0.0, pivot_m=(0.0, 0.0),
                            door_centre_u=None, suppressed=()):
    """WP-7 perimeter gallery / 檐廊 v0, shared by both compilers.

    Declared gallery_depth_m only -- a deep eave alone no longer
    infers a gallery (that conflated every deep-eave style with
    an engawa/veranda, and classical tripartite with a portico).
    Ground south/east/west wrap: deck strips, outer beam and
    real column sweeps on the 3.6m module, entrance opening kept
    clear. North wrap, upper galleries, courtyard connection,
    furniture/activity semantics and any load claim are named
    unemitted; sections are magnitudes."""
    if dna.gallery_depth_m == 0:
        return 0
    if dna.loggia_depth_m > 0:
        degradations.append(Degradation(
            "capability_gap", f"{building_id}:{element_id}",
            f"perimeter gallery ({dna.gallery_depth_m:.2f}m) "
            "not emitted: a recessed loggia is also declared "
            "and the two thresholds conflict; the loggia wins"))
        return 0
    if dna.cantilever_strategy == "diagonal_struts":
        degradations.append(Degradation(
            "capability_gap", f"{building_id}:{element_id}",
            f"perimeter gallery ({dna.gallery_depth_m:.2f}m) "
            "not emitted: diagonal struts run on the same "
            "facades and would cross the gallery columns"))
        return 0
    plan, notes = perimeter_gallery_plan(
        w_m, dna.gallery_depth_m, floor_height_m)
    if plan is None:
        for note in notes:
            degradations.append(Degradation(
                "capability_gap", f"{building_id}:{element_id}",
                note))
        return 0
    depth = plan.depth_m
    clear = plan.clear_height_m
    beam_z0 = z_base + clear
    beam_z1 = beam_z0 + 0.25
    half_cm = round(GALLERY_COLUMN_SECTION_M * 50.0, 1)
    profile = [[-half_cm, -half_cm], [half_cm, -half_cm],
               [half_cm, half_cm], [-half_cm, half_cm]]
    columns = 0
    skipped_door = 0
    side_notes = []

    def column(tag, cx, cy):
        nonlocal columns
        sweeps.append(ProfileSweep(
            id=f"{building_id}:{element_id}:gallery_col_{tag}",
            building_id=building_id, kind="perimeter_gallery",
            semantic_id=f"{element_id}:gallery_column:{tag}",
            material_slot=_SLOT["accent"],
            path_cm=[_pt_ue(cx, cy, z_base, offset_m,
                            rotation_deg, pivot_m),
                     _pt_ue(cx, cy, beam_z0, offset_m,
                            rotation_deg, pivot_m)],
            profile_2d_cm=profile, closed_path=False))
        columns += 1

    # South strip carries the corners; west/east strips run
    # between the south deck edge and the north wall.
    sb.box("slab", f"{element_id}:gallery_deck", "floor",
           x_m - depth, y_m - depth, z_base - 0.18,
           x_m + w_m + depth, y_m, z_base)
    sb.box("slab", f"{element_id}:gallery_beam", "accent",
           x_m - depth, y_m - depth, beam_z0,
           x_m + w_m + depth, y_m - depth + 0.22, beam_z1)
    for ci, u in enumerate(plan.positions_m):
        if door_centre_u is not None \
                and abs(u - door_centre_u) < 0.75:
            skipped_door += 1
            continue
        column(f"south_{ci}", x_m + u, y_m - depth + 0.11)
    for side, sx in (("west", x_m - depth), ("east", x_m + w_m)):
        side_plan, side_refusals = perimeter_gallery_plan(
            d_m, dna.gallery_depth_m, floor_height_m)
        if side_plan is None:
            side_notes.extend(
                f"{side} gallery side skipped: {n}"
                for n in side_refusals)
            continue
        sb.box("slab", f"{element_id}:gallery_deck_{side}",
               "floor", sx, y_m, z_base - 0.18,
               sx + depth, y_m + d_m, z_base)
        beam_x0 = sx if side == "west" else sx + depth - 0.22
        sb.box("slab", f"{element_id}:gallery_beam_{side}",
               "accent", beam_x0, y_m, beam_z0,
               beam_x0 + 0.22, y_m + d_m, beam_z1)
        col_x = sx + 0.11 if side == "west" else sx + depth - 0.11
        for ci, u in enumerate(side_plan.positions_m):
            if u <= 0.01:
                continue  # corner column already on south strip
            column(f"{side}_{ci}", col_x, y_m + u)
    detail = (
        f"perimeter gallery emitted on ground south/east/west "
        f"facades only ({depth:g}m deep, {clear:g}m clear, "
        f"{columns} columns on a {plan.spacing_m:g}m module, "
        f"{GALLERY_COLUMN_SECTION_M:g}m section is a magnitude "
        "not sized timber); north wrap, upper galleries, "
        "courtyard connection and furniture/activity semantics "
        "not emitted, no load claim")
    if skipped_door:
        detail += ("; entrance opening kept clear of gallery "
                   "columns")
    if suppressed:
        detail += ("; " + " and ".join(suppressed) +
                   " suppressed where the gallery runs")
    for note in list(plan.notes) + side_notes:
        detail += "; " + note
    degradations.append(Degradation(
        "capability_gap", f"{building_id}:{element_id}", detail))
    return columns


_LATTICE_KIND = {"vertical_timber_louvers": "vertical",
                 "horizontal_fins": "horizontal",
                 "perforated_screen": "grid"}


def _lattice_state():
    return {"openings": 0, "slats": 0, "notes": set(),
            "porosities": [], "suppressed_loggia": 0}


def _emit_lattice_screen(sweeps, state, building_id, tag, dna,
                         opening_w_m, opening_h_m, pt):
    """WP-7 lattice screen v0, shared by both compilers.

    Real slat sweeps at the declared spacing (whole slats fitted,
    actual spacing/porosity reported), replacing the old one
    token louver per window. ``pt(u_m, z_m)`` maps opening-local
    coords to UE cm. Refusals and the flat-slat boundary are
    named in the state, flushed once per building/volume."""
    plan, notes = lattice_screen_plan(
        opening_w_m, opening_h_m, dna.shading_spacing_m,
        dna.shading_depth_m, _LATTICE_KIND[dna.shading_type])
    if plan is None:
        state["notes"].update(
            f"shading_type {dna.shading_type!r}: {n}"
            for n in notes)
        return
    state["openings"] += 1
    state["porosities"].append(plan.porosity)
    half_w = round(plan.slat_width_m * 50.0, 1)
    half_d = round(plan.depth_m * 50.0, 1)
    profile = [[-half_w, -half_d], [half_w, -half_d],
               [half_w, half_d], [-half_w, half_d]]
    for i, u in enumerate(plan.vertical_centres_m):
        sweeps.append(ProfileSweep(
            id=f"{building_id}:{tag}:lattice_v{i}",
            building_id=building_id, kind="lattice_screen",
            semantic_id=f"{tag}:lattice_screen",
            material_slot=_SLOT["accent"],
            path_cm=[pt(u, 0.0), pt(u, opening_h_m)],
            profile_2d_cm=profile, closed_path=False))
        state["slats"] += 1
    for i, z in enumerate(plan.horizontal_centres_m):
        sweeps.append(ProfileSweep(
            id=f"{building_id}:{tag}:lattice_h{i}",
            building_id=building_id, kind="lattice_screen",
            semantic_id=f"{tag}:lattice_screen",
            material_slot=_SLOT["accent"],
            path_cm=[pt(0.0, z), pt(opening_w_m, z)],
            profile_2d_cm=profile, closed_path=False))
        state["slats"] += 1


def _flush_lattice_state(degradations, scope, dna, state):
    """One named receipt per scope; silence is not an option when
    a screen was declared but nothing could be emitted."""
    if dna.shading_type not in _LATTICE_KIND:
        return
    for note in sorted(state["notes"]):
        degradations.append(Degradation(
            "capability_gap", scope, note))
    if state["openings"]:
        por = state["porosities"]
        detail = (
            f"lattice screen ({dna.shading_type}) emitted as "
            f"flat slats on {state['openings']} opening(s) "
            f"({state['slats']} slats, declared spacing "
            f"{dna.shading_spacing_m:g}m, porosity "
            f"{min(por):.0%}-{max(por):.0%} is a magnitude, not "
            "an airflow/daylight simulation); profiled/turned "
            "members, operable sash behind the screen and "
            "density gradient not emitted")
        if dna.opening_shape != "rectangular":
            detail += ("; screen stays rectangular over the "
                       "arched opening head")
        if state["suppressed_loggia"]:
            detail += ("; loggia bays keep their recess and "
                       "carry no screen")
        degradations.append(Degradation(
            "capability_gap", scope, detail))
    elif not state["notes"]:
        degradations.append(Degradation(
            "capability_gap", scope,
            f"lattice screen ({dna.shading_type}) declared but "
            "no window opening could carry it (doors/loggia "
            "bays are not screened)"))



def _validate_volume(vol: MassingVolume) -> None:
    for name in ("x_m", "y_m", "w_m", "d_m", "floor_height_m"):
        v = getattr(vol, name)
        if isinstance(v, bool) or not isinstance(v, (int, float)) \
                or not math.isfinite(v):
            raise ValueError(
                f"volume {vol.id!r}: {name} must be finite, got {v!r}")
    if vol.w_m <= 0 or vol.d_m <= 0:
        raise ValueError(
            f"volume {vol.id!r}: footprint must be positive, "
            f"got {vol.w_m:g}x{vol.d_m:g}m")
    if vol.floors < 1:
        raise ValueError(
            f"volume {vol.id!r}: floors must be >= 1, got {vol.floors}")
    if vol.base_floor < 0:
        raise ValueError(
            f"volume {vol.id!r}: base_floor must be >= 0, "
            f"got {vol.base_floor}")
    if vol.floor_height_m <= 0:
        raise ValueError(
            f"volume {vol.id!r}: floor_height_m must be > 0, "
            f"got {vol.floor_height_m:g}")


@dataclass
class ShellFace:
    kind: str            # plinth | exterior_wall | partition | slab |
                         # roof | gable | parapet | courtyard_paving | plaza_paving |
                         # terrace_platform | retaining_wall | site_steps |
                         # corridor_paving
    semantic_id: str
    material_slot: int
    vertices: list       # indices into ShellMesh.vertices_cm


@dataclass
class ShellMesh:
    id: str
    building_id: str
    style_id: str
    vertices_cm: list    # list[[x, y, z], ...]
    faces: list          # list[ShellFace]


@dataclass
class ProfileSweep:
    id: str
    building_id: str
    kind: str            # cornice | plinth_trim | string_course | window_trim | roof_ridge
    semantic_id: str
    material_slot: int
    path_cm: list        # list[[x, y, z], ...] 3D polyline in UE cm
    profile_2d_cm: list  # list[[u, v], ...] 2D cross-section in cm
    closed_path: bool = False


@dataclass
class KitInstance:
    id: str
    building_id: str
    semantic_role: str   # window_assembly | door_assembly | column |
                         # shading_louver | ornament_node | accent_light
    kit_tag: str         # e.g. window_arched | window_standard | column_circular |
                         # louver_vertical | abstracted_dougong | wash_light
    style_id: str
    material_slot: int
    location_cm: list    # [x, y, z]
    rotation_deg: list   # [pitch, yaw, roll]
    target_bounds_cm: list  # [width_cm, depth_cm, height_cm]
    semantic_id: str


@dataclass
class HybridCompileMetrics:
    building_count: int
    shell_count: int
    vertex_count: int
    face_count: int
    sweep_count: int
    instance_count: int
    instance_counts_by_role: dict
    courtyard_count: int
    styles_used: list


@dataclass
class HybridCompiledScene:
    schema_version: str
    frame: str
    units: str
    scene_name: str
    shells: list         # list[ShellMesh]
    sweeps: list         # list[ProfileSweep]
    instances: list      # list[KitInstance]
    material_palettes: dict  # style_id -> {wall, roof, floor, accent}
    metrics: HybridCompileMetrics
    degradations: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _rotate_xy(x_m: float, y_m: float, rotation_deg: float,
               pivot_m: tuple[float, float]) -> tuple[float, float]:
    """Rotate a plan point CCW (x east, y north) about a pivot."""
    if not rotation_deg:
        return x_m, y_m
    rad = math.radians(rotation_deg)
    cos_r, sin_r = math.cos(rad), math.sin(rad)
    dx, dy = x_m - pivot_m[0], y_m - pivot_m[1]
    return (pivot_m[0] + dx * cos_r - dy * sin_r,
            pivot_m[1] + dx * sin_r + dy * cos_r)


class _ShellBuilder:
    def __init__(self, mesh_id: str, building_id: str, style_id: str,
                 offset_m: tuple[float, float, float] = (0.0, 0.0, 0.0),
                 rotation_deg: float = 0.0,
                 pivot_m: tuple[float, float] = (0.0, 0.0)):
        self.mesh_id = mesh_id
        self.building_id = building_id
        self.style_id = style_id
        self.ox, self.oy, self.oz = offset_m
        # WP-4: local (unrotated) geometry is rotated about the
        # pivot at vertex emission, so every box/face helper above
        # stays axis-aligned in local space while the shell lands
        # rotated in the scene. Rotation is CCW in Parti plan
        # coordinates (x east, y north).
        self.rotation_deg = rotation_deg
        self.pivot_m = pivot_m
        self._verts: list[tuple[float, float, float]] = []
        self._vmap: dict[tuple[float, float, float], int] = {}
        self.faces: list[ShellFace] = []

    def _v(self, p_m: tuple[float, float, float]) -> int:
        rx, ry = _rotate_xy(p_m[0], p_m[1], self.rotation_deg,
                            self.pivot_m)
        wx = round(rx + self.ox, 5)
        wy = round(ry + self.oy, 5)
        wz = round(p_m[2] + self.oz, 5)
        key = (wx, wy, wz)
        idx = self._vmap.get(key)
        if idx is None:
            idx = len(self._verts)
            self._vmap[key] = idx
            self._verts.append(key)
        return idx

    def face(self, kind: str, semantic_id: str, slot_name: str,
             pts_m: list[tuple[float, float, float]]) -> None:
        # Reverse ring so right-hand normal stays outward after y-flip in to_ue_cm
        indices = [self._v(p) for p in reversed(pts_m)]
        self.faces.append(ShellFace(kind, semantic_id, _SLOT[slot_name], indices))

    def box(self, kind: str, semantic_id: str, slot_name: str,
            x0: float, y0: float, z0: float,
            x1: float, y1: float, z1: float) -> bool:
        if x1 - x0 <= _EPS or y1 - y0 <= _EPS or z1 - z0 <= _EPS:
            return False
        c = [
            (x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1),
        ]
        for ring in (
            (0, 3, 2, 1), (4, 5, 6, 7),
            (0, 1, 5, 4), (2, 3, 7, 6),
            (0, 4, 7, 3), (1, 2, 6, 5),
        ):
            self.face(kind, semantic_id, slot_name, [c[i] for i in ring])
        return True

    def build(self) -> ShellMesh:
        verts_cm = [list(to_ue_cm(x, y, z)) for x, y, z in self._verts]
        return ShellMesh(
            id=self.mesh_id,
            building_id=self.building_id,
            style_id=self.style_id,
            vertices_cm=verts_cm,
            faces=self.faces,
        )


def _pt_ue(x_m: float, y_m: float, z_m: float,
           offset_m: tuple[float, float, float],
           rotation_deg: float = 0.0,
           pivot_m: tuple[float, float] = (0.0, 0.0)) -> list[float]:
    rx, ry = _rotate_xy(x_m, y_m, rotation_deg, pivot_m)
    return list(to_ue_cm(rx + offset_m[0], ry + offset_m[1],
                         z_m + offset_m[2]))


_WP5_ROOFS = ("pyramid", "dome", "barrel_vault", "folded_plate")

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
        material_slot=_SLOT["roof"],
        path_cm=[_pt_ue(px, py, pz, offset_m, rotation_deg, pivot_m)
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



def _compile_wp5_roof(sb, vol, dna, z_eave, building_id, offset_m,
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
            material_slot=_SLOT["accent"],
            location_cm=_pt_ue(cx, cy, z_top, offset_m,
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
            material_slot=_SLOT["accent"],
            path_cm=[_pt_ue(px, py, z_eave + drum_h, offset_m,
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
                    material_slot=_SLOT["glass"],
                    location_cm=_pt_ue(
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
            if za <= z_eave + _EPS and zb <= z_eave + _EPS:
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


def _compile_curved_or_pitched_roof(
    sb: _ShellBuilder,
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

    if roof_kind in _WP5_ROOFS:
        _compile_wp5_roof(sb, vol, dna, z_eave, building_id,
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
                material_slot=_SLOT["accent"],
                location_cm=_pt_ue(px, py, pz, offset_m,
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

def _emit_loggia_recess(sb, tag, x0, x1, y0, wall_t, loggia,
                        zf0, zf1, sill_h, win_h, dna, arch_notes):
    """South loggia recess behind one bay mouth (WP-7, inc. 68).

    Local plan coords, south facade at y0, interior toward +y:
    floor/ceiling slabs and side cheeks span the declared depth,
    the back wall carries the bay window (sill/head/arch
    spandrel decomposed exactly like a flat-facade window).
    The mouth itself (piers/head/arch) is the caller's outer
    wall decomposition."""
    depth = loggia.depth_m
    y_back = y0 + wall_t + depth
    z_mouth_top = zf0 + loggia.mouth_height_m
    sb.box("slab", f"{tag}:loggia_floor", "floor",
           x0, y0, zf0 - 0.16, x1, y_back, zf0)
    sb.box("slab", f"{tag}:loggia_ceiling", "floor",
           x0, y0 + wall_t, z_mouth_top, x1, y_back, zf1)
    for side_name, cx0, cx1 in (
            ("cheek_l", x0, x0 + LOGGIA_CHEEK_M),
            ("cheek_r", x1 - LOGGIA_CHEEK_M, x1)):
        sb.box("exterior_wall", f"{tag}:loggia_{side_name}", "wall",
               cx0, y0 + wall_t, zf0, cx1, y_back, z_mouth_top)
    if sill_h > _EPS:
        sb.box("exterior_wall", f"{tag}:loggia_back_sill", "wall",
               x0, y_back, zf0, x1, y_back + wall_t, zf0 + sill_h)
    if zf0 + sill_h + win_h < zf1 - _EPS:
        sb.box("exterior_wall", f"{tag}:loggia_back_head", "wall",
               x0, y_back, zf0 + sill_h + win_h,
               x1, y_back + wall_t, zf1)
    if dna.opening_shape != "rectangular":
        profile = arch_opening_profile(dna, x1 - x0, win_h)
        if arch_notes is not None:
            arch_notes.update(profile.notes)
        for i, (a0, a1, za, zb) in enumerate(
                profile.spandrel_boxes):
            sb.box("exterior_wall",
                   f"{tag}:loggia_back_arch_sp_{i}", "wall",
                   x0 + a0, y_back, zf0 + sill_h + za,
                   x0 + a1, y_back + wall_t, zf0 + sill_h + zb)


def _emit_volume_tectonics(
    sb: _ShellBuilder,
    vol: MassingVolume,
    dna: StyleDNA,
    plinth_h: float,
    building_id: str,
    offset_m: tuple[float, float, float],
    sweeps: list[ProfileSweep],
    instances: list[KitInstance],
    degradations: list,
) -> None:
    """Emit shells, sweeps, and tectonic kit instances for one MassingVolume."""
    wall_t = max(0.22, min(0.55, dna.wall_reveal_depth_m if dna.wall_reveal_depth_m > 0 else 0.24))
    z_base = plinth_h + vol.base_floor * vol.floor_height_m
    z_top = z_base + vol.floors * vol.floor_height_m

    # 1. Base Plinth (Channel A + Channel B plinth trim)
    if vol.base_floor == 0 and plinth_h > 0.05:
        pad = 0.25 if dna.base_plinth_height_m > 0 else 0.1
        sb.box("plinth", f"{vol.id}:plinth", "floor",
               vol.x_m - pad, vol.y_m - pad, 0.0,
               vol.x_m + vol.w_m + pad, vol.y_m + vol.d_m + pad, plinth_h)
        sweeps.append(ProfileSweep(
            id=f"{building_id}:{vol.id}:plinth_trim",
            building_id=building_id,
            kind="plinth_trim",
            semantic_id=f"{vol.id}:plinth",
            material_slot=_SLOT["accent"],
            path_cm=[
                _pt_ue(vol.x_m - pad, vol.y_m - pad, plinth_h, offset_m),
                _pt_ue(vol.x_m + vol.w_m + pad, vol.y_m - pad, plinth_h, offset_m),
                _pt_ue(vol.x_m + vol.w_m + pad, vol.y_m + vol.d_m + pad, plinth_h, offset_m),
                _pt_ue(vol.x_m - pad, vol.y_m + vol.d_m + pad, plinth_h, offset_m),
            ],
            profile_2d_cm=[[0.0, 0.0], [8.0, 0.0], [8.0, -10.0], [0.0, -14.0]],
            closed_path=True,
        ))

    # 2. Floor slabs + Exterior Walls with rhythmic openings per storey
    wwr_map = dna.wwr_map()
    base_win_h = min(dna.window_height_m, vol.floor_height_m - 0.6)
    base_sill_h = min(dna.window_sill_m,
                      max(0.0, vol.floor_height_m - base_win_h - 0.35))
    # WP-7 split grammar, same consumption as the form compiler:
    # tripartite zones apportioned over this volume's floors (a
    # stacked podium/tower pair therefore carries per-volume zones,
    # named below, not one building-wide composition), rhythm bays
    # per facade span, string courses at the zone boundaries.
    zones, zone_degs = split_facade_zones(vol.floors, dna, vol.id)
    degradations.extend(zone_degs)
    if vol.base_floor > 0 and tuple(dna.tripartite_ratio) != (0.0, 1.0, 0.0):
        degradations.append(Degradation(
            "capability_gap", f"{building_id}:{vol.id}",
            "tripartite zones apportioned per volume, not over the "
            f"whole building: volume starts at floor {vol.base_floor} "
            "yet carries its own base/shaft/crown split"))
    win_tag = _window_kit_tag(dna)
    arch_notes: set = set()
    loggia_notes: set = set()
    loggia_emitted = False
    lattice_state = _lattice_state()

    for fl in range(vol.floors):
        zf0 = z_base + fl * vol.floor_height_m
        zf1 = zf0 + vol.floor_height_m
        # Floor slab
        sb.box("slab", f"{vol.id}:slab_f{fl}", "floor",
               vol.x_m, vol.y_m, zf0 - 0.18, vol.x_m + vol.w_m, vol.y_m + vol.d_m, zf0)
        zone = next((name for name, fls in zones.items()
                     if fl in fls), "shaft")
        win_h = min(vol.floor_height_m - 0.6,
                    base_win_h * ZONE_OPENING_HEIGHT_SCALE[zone])
        sill_h = (min(base_sill_h, BASE_SILL_CAP_M)
                  if zone == "base" else base_sill_h)
        win_h = min(win_h,
                    max(0.3, vol.floor_height_m - sill_h - 0.35))

        # Build 4 exterior walls with decomposed window openings
        edges = [
            ("south", vol.x_m, vol.y_m, vol.w_m, 0.0, 0.0),
            ("north", vol.x_m, vol.y_m + vol.d_m - wall_t, vol.w_m, 180.0, 0.0),
            ("west",  vol.x_m, vol.y_m, vol.d_m, 90.0, 1.0),
            ("east",  vol.x_m + vol.w_m - wall_t, vol.y_m, vol.d_m, 270.0, 1.0),
        ]
        for edge_name, ex, ey, span, yaw_deg, is_y in edges:
            target_wwr = wwr_map.get(edge_name, dna.window_ratio_target)
            # WP-7: rhythm bays + corner treatment from the grammar;
            # no pattern keeps the previous uniform bays/formula.
            # Spans under 2.2m return no bays (solid wall).
            bays = layout_facade_bays(span, dna, target_wwr)
            door_bay = (min(range(len(bays)),
                            key=lambda i: abs(
                                (bays[i].u0_m + bays[i].u1_m) / 2.0
                                - span / 2.0))
                        if bays else -1)

            # Emit wall segments decomposed around openings
            cursor = 0.0
            for b, bay in enumerate(bays):
                u0, u1 = bay.opening_u0_m, bay.opening_u1_m
                actual_win_w = u1 - u0
                is_door = (fl == 0 and vol.base_floor == 0 and edge_name == "south" and b == door_bay and vol.role in _DOOR_ROLES)
                if target_wwr <= 0 and not is_door:
                    # WWR 0 is a legal "no windows on this edge"
                    # instruction; the 0.8m width floor must not
                    # override it. The pier run covers the bay.
                    continue
                o_sill = 0.0 if is_door else sill_h
                o_h = min(2.2, vol.floor_height_m - 0.35) if is_door else win_h
                # WP-7 loggia: south non-door bays recess behind
                # the facade line; mouth is floor-to-head-beam,
                # the window moves to the back wall (below).
                loggia = None
                if edge_name == "south" and not is_door:
                    loggia, _ln = loggia_recess_plan(
                        dna, vol.d_m, vol.floor_height_m)
                    loggia_notes.update(_ln)
                if loggia is not None:
                    loggia_emitted = True
                    o_sill, o_h = 0.0, loggia.mouth_height_m
                o_top = o_sill + o_h

                def _wbox(tag: str, a0: float, a1: float, za: float, zb: float):
                    if is_y:
                        sb.box("exterior_wall", f"{vol.id}:{edge_name}:f{fl}:{tag}", "wall",
                               ex, ey + a0, za, ex + wall_t, ey + a1, zb)
                    else:
                        sb.box("exterior_wall", f"{vol.id}:{edge_name}:f{fl}:{tag}", "wall",
                               ex + a0, ey, za, ex + a1, ey + wall_t, zb)

                # Pier before opening
                if u0 > cursor + _EPS:
                    _wbox(f"pier_{b}", cursor, u0, zf0, zf1)
                # Sill below opening
                if o_sill > _EPS:
                    _wbox(f"sill_{b}", u0, u1, zf0, zf0 + o_sill)
                # Header above opening
                if zf0 + o_top < zf1 - _EPS:
                    _wbox(f"head_{b}", u0, u1, zf0 + o_top, zf1)
                # True arch hole: stepped spandrel fill above the
                # arch curve (windows only; the entrance door stays
                # rectangular and is named below, not faked arched).
                profile = None
                if not is_door and dna.opening_shape != "rectangular":
                    profile = arch_opening_profile(
                        dna, actual_win_w, o_h)
                    arch_notes.update(profile.notes)
                    for i, (a0, a1, za, zb) in enumerate(
                            profile.spandrel_boxes):
                        _wbox(f"arch_sp_{b}_{i}", u0 + a0, u0 + a1,
                              zf0 + o_sill + za, zf0 + o_sill + zb)
                if loggia is not None:
                    _emit_loggia_recess(
                        sb, f"{vol.id}:south:f{fl}:{b}",
                        ex + u0, ex + u1, ey,
                        wall_t, loggia, zf0, zf1, sill_h, win_h,
                        dna, arch_notes)
                    if fl > 0 or vol.base_floor > 0:
                        instances.append(KitInstance(
                            id=f"{building_id}:{vol.id}:south:f{fl}:loggia_railing_{b}",
                            building_id=building_id,
                            semantic_role="loggia_railing",
                            kit_tag="railing_glass_trim",
                            style_id=dna.id,
                            material_slot=_SLOT["accent"],
                            location_cm=_pt_ue(
                                ex + (u0 + u1) / 2.0, ey + 0.06,
                                zf0, offset_m),
                            rotation_deg=[0.0, 0.0, 0.0],
                            target_bounds_cm=[
                                round(actual_win_w * 100, 1),
                                8.0, 105.0],
                            semantic_id=f"{vol.id}:south:f{fl}:loggia_{b}",
                        ))
                cursor = u1

                # Channel C: KitInstance for window or door assembly
                um = (u0 + u1) / 2.0
                cx = (ex + wall_t / 2.0) if is_y else (ex + um)
                cy = (ey + um) if is_y else (ey + wall_t / 2.0)
                if loggia is not None:
                    # Window sits in the loggia back wall; its
                    # sill/height stay the bay window's, not the
                    # mouth's.
                    cy = ey + wall_t + loggia.depth_m + wall_t / 2.0
                instances.append(KitInstance(
                    id=f"{building_id}:{vol.id}:{edge_name}:f{fl}:{'door' if is_door else 'win'}_{b}",
                    building_id=building_id,
                    semantic_role="door_assembly" if is_door else "window_assembly",
                    kit_tag="door_entrance" if is_door else win_tag,
                    style_id=dna.id,
                    material_slot=_SLOT["trim"] if is_door else _SLOT["glass"],
                    location_cm=_pt_ue(
                        cx, cy,
                        zf0 + (sill_h if loggia is not None
                               else o_sill), offset_m),
                    rotation_deg=[0.0, yaw_deg, 0.0],
                    target_bounds_cm=[
                        round(actual_win_w * 100, 1),
                        round(wall_t * 100, 1),
                        round((win_h if loggia is not None
                               else o_h) * 100, 1),
                    ],
                    semantic_id=f"{vol.id}:{edge_name}:f{fl}:opening_{b}",
                ))

                # Channel B: Arched or molded window surround sweep
                if not is_door and (profile is not None or dna.molding_complexity >= 0.35):
                    out_off = -0.05 if edge_name in ("south", "west") else wall_t + 0.05
                    arch_pts = []
                    if profile is not None:
                        # Trim follows the same outline the hole
                        # was decomposed from (arch part only).
                        for u_pt, z_pt in profile.outline[2:]:
                            px = (ex + out_off) if is_y else (ex + u0 + u_pt)
                            py = (ey + u0 + u_pt) if is_y else (ey + out_off)
                            arch_pts.append(_pt_ue(
                                px, py, zf0 + o_sill + z_pt, offset_m))
                    else:
                        # Rectangular frame head + jambs
                        for u_pt, z_pt in ((u0, zf0 + o_sill), (u0, zf0 + o_top), (u1, zf0 + o_top), (u1, zf0 + o_sill)):
                            px = (ex + out_off) if is_y else (ex + u_pt)
                            py = (ey + u_pt) if is_y else (ey + out_off)
                            arch_pts.append(_pt_ue(px, py, z_pt, offset_m))
                    sweeps.append(ProfileSweep(
                        id=f"{building_id}:{vol.id}:{edge_name}:f{fl}:wtrim_{b}",
                        building_id=building_id,
                        kind="window_trim",
                        semantic_id=f"{vol.id}:{edge_name}:f{fl}:opening_{b}",
                        material_slot=_SLOT["accent"],
                        path_cm=arch_pts,
                        profile_2d_cm=[[0.0, 0.0], [10.0, 0.0], [10.0, 8.0], [0.0, 8.0]],
                        closed_path=False,
                    ))

                # Channel B: lattice screen slats (WP-7, inc. 75)
                if not is_door and dna.shading_type in _LATTICE_KIND:
                    if loggia is not None:
                        lattice_state["suppressed_loggia"] += 1
                    else:
                        out_off = (-LATTICE_FACE_OFFSET_M
                                   if edge_name in ("south", "west")
                                   else wall_t
                                   + LATTICE_FACE_OFFSET_M)

                        def _lat_pt(u_m, z_m, _ex=ex, _ey=ey,
                                    _u0=u0, _off=out_off,
                                    _is_y=is_y,
                                    _z=zf0 + o_sill):
                            if _is_y:
                                return _pt_ue(_ex + _off,
                                              _ey + _u0 + u_m,
                                              _z + z_m, offset_m)
                            return _pt_ue(_ex + _u0 + u_m,
                                          _ey + _off,
                                          _z + z_m, offset_m)

                        _emit_lattice_screen(
                            sweeps, lattice_state, building_id,
                            f"{vol.id}:{edge_name}:f{fl}:bay{b}",
                            dna, actual_win_w, o_h, _lat_pt)

            # Trailing pier
            if cursor < span - _EPS:
                if is_y:
                    sb.box("exterior_wall", f"{vol.id}:{edge_name}:f{fl}:pier_end", "wall",
                           ex, ey + cursor, zf0, ex + wall_t, ey + span, zf1)
                else:
                    sb.box("exterior_wall", f"{vol.id}:{edge_name}:f{fl}:pier_end", "wall",
                           ex + cursor, ey, zf0, ex + span, ey + wall_t, zf1)

    for note in sorted(arch_notes):
        degradations.append(Degradation(
            "capability_gap", f"{building_id}:{vol.id}", note))
    _flush_lattice_state(degradations,
                         f"{building_id}:{vol.id}", dna,
                         lattice_state)
    for note in sorted(loggia_notes):
        degradations.append(Degradation(
            "capability_gap", f"{building_id}:{vol.id}", note))
    if loggia_emitted:
        degradations.append(Degradation(
            "capability_gap", f"{building_id}:{vol.id}",
            f"recessed loggia ({dna.loggia_depth_m:.2f}m) emitted "
            "on south bays only; other facades keep flat windows "
            "and the entrance bay stays a door, no loggia "
            "furniture/planting is modelled"))
    if dna.opening_shape != "rectangular" \
            and vol.base_floor == 0 and vol.role in _DOOR_ROLES:
        degradations.append(Degradation(
            "capability_gap", f"{building_id}:{vol.id}",
            f"{dna.opening_shape} windows emitted; the entrance "
            "door opening stays rectangular (no arched door kit)"))
    if vol.base_floor == 0 and vol.role in _DOOR_ROLES and vol.w_m < 2.2:
        degradations.append(Degradation(
            "capability_gap", f"{building_id}:{vol.id}",
            f"no entrance door emitted: south span {vol.w_m:g}m "
            "< 2.2m opening threshold, facade is solid"))

    # 3. Exposed Structural Columns & Capitals (Channel C)
    if dna.structure_exposure != "concealed" or dna.column_shape != "none" or dna.corner_treatment == "chamfered_pilaster":
        col_tag = f"column_{dna.column_shape}" if dna.column_shape != "none" else "column_square"
        col_h = vol.floors * vol.floor_height_m
        col_dia = round(max(0.24, col_h * max(0.035, dna.column_radius_ratio) * 2.0), 3)
        # Place columns at corners + intermediate structural bays along south/north
        nx = max(2, int(round(vol.w_m / 3.6)) + 1)
        xs = [vol.x_m + i * (vol.w_m / (nx - 1)) for i in range(nx)]
        col_pts = []
        for x in xs:
            col_pts.append((x, vol.y_m))
            col_pts.append((x, vol.y_m + vol.d_m))
        cap_node = next((n for n in dna.ornament_nodes if n.anchor == "column_capital"), None)
        for ci, (cx, cy) in enumerate(col_pts):
            instances.append(KitInstance(
                id=f"{building_id}:{vol.id}:col_{ci}",
                building_id=building_id,
                semantic_role="column",
                kit_tag=col_tag,
                style_id=dna.id,
                material_slot=_SLOT["accent"],
                location_cm=_pt_ue(cx, cy, z_base, offset_m),
                rotation_deg=[0.0, 0.0, 0.0],
                target_bounds_cm=[round(col_dia * 100, 1), round(col_dia * 100, 1), round(col_h * 100, 1)],
                semantic_id=f"{vol.id}:col_{ci}",
            ))
            if cap_node:
                instances.append(KitInstance(
                    id=f"{building_id}:{vol.id}:cap_{ci}",
                    building_id=building_id,
                    semantic_role="ornament_node",
                    kit_tag=cap_node.kind,
                    style_id=dna.id,
                    material_slot=_SLOT["accent"],
                    location_cm=_pt_ue(cx, cy, z_top - 0.25, offset_m),
                    rotation_deg=[0.0, 0.0, 0.0],
                    target_bounds_cm=[round(cap_node.scale_m * 100, 1)] * 3,
                    semantic_id=f"{vol.id}:cap_{ci}",
                ))

    # 4. Cornice / Eave Moulding Sweep (Channel B)
    profile_cm = (
        [[round(u * 100, 2), round(v * 100, 2)] for u, v in dna.cornice_profile_2d]
        if dna.cornice_profile_2d
        else [[0.0, 0.0], [18.0, 0.0], [22.0, 16.0], [0.0, 16.0]]
    )
    sweeps.append(ProfileSweep(
        id=f"{building_id}:{vol.id}:cornice",
        building_id=building_id,
        kind="cornice",
        semantic_id=f"{vol.id}:eave_line",
        material_slot=_SLOT["accent"],
        path_cm=[
            _pt_ue(vol.x_m, vol.y_m, z_top, offset_m),
            _pt_ue(vol.x_m + vol.w_m, vol.y_m, z_top, offset_m),
            _pt_ue(vol.x_m + vol.w_m, vol.y_m + vol.d_m, z_top, offset_m),
            _pt_ue(vol.x_m, vol.y_m + vol.d_m, z_top, offset_m),
        ],
        profile_2d_cm=profile_cm,
        closed_path=True,
    ))

    # 5. String courses at the tripartite zone boundaries (WP-7,
    # increment 66: replaces the fixed floor-1 band; a plain ratio
    # emits none, <3 floors has no boundary and is named above).
    bounds, _bound_degs = string_course_boundaries(
        vol.floors, dna, vol.id)
    for bound in bounds:
        z_band = z_base + bound.level_floor * vol.floor_height_m
        sweeps.append(ProfileSweep(
            id=(f"{building_id}:{vol.id}:string_course_"
                f"{bound.below_zone}_{bound.above_zone}"),
            building_id=building_id,
            kind="string_course",
            semantic_id=(f"{vol.id}:string_course:"
                         f"{bound.below_zone}->{bound.above_zone}"),
            material_slot=_SLOT["accent"],
            path_cm=[
                _pt_ue(vol.x_m, vol.y_m, z_band, offset_m),
                _pt_ue(vol.x_m + vol.w_m, vol.y_m, z_band, offset_m),
                _pt_ue(vol.x_m + vol.w_m, vol.y_m + vol.d_m, z_band, offset_m),
                _pt_ue(vol.x_m, vol.y_m + vol.d_m, z_band, offset_m),
            ],
            profile_2d_cm=string_course_profile_cm(dna),
            closed_path=True,
        ))

    # 6. Roof (curved/pitched/flat)
    _compile_curved_or_pitched_roof(sb, vol, dna, z_top, building_id, offset_m, sweeps, instances)

    # 6b. Entrance rain canopy over main south door
    if vol.base_floor == 0 and vol.role in ("main", "entry_wing", "podium") and vol.w_m >= 3.2:
        cw = min(2.6, vol.w_m * 0.35)
        cx0 = vol.x_m + (vol.w_m - cw) * 0.5
        cz = z_base + min(2.55, vol.floor_height_m - 0.35)
        sb.box("slab", f"{vol.id}:entry_canopy", "accent",
               cx0, vol.y_m - 1.15, cz, cx0 + cw, vol.y_m + 0.05, cz + 0.14)

    # 6c. Upper-floor south cantilevered balconies + railings
    if vol.floors >= 2 and vol.w_m >= 4.0 and dna.loggia_depth_m == 0 \
            and dna.gallery_depth_m == 0 \
            and dna.cantilever_strategy != "diagonal_struts":
        bal_w = min(4.2, vol.w_m * 0.45)
        bal_d = 1.25
        bx0 = vol.x_m + (vol.w_m - bal_w) * 0.5
        for fl in range(1, vol.floors):
            bz = z_base + fl * vol.floor_height_m
            sb.box("slab", f"{vol.id}:balcony_f{fl}", "floor",
                   bx0, vol.y_m - bal_d, bz - 0.16, bx0 + bal_w, vol.y_m, bz)
            instances.append(KitInstance(
                id=f"{building_id}:{vol.id}:railing_f{fl}",
                building_id=building_id,
                semantic_role="balcony_railing",
                kit_tag="railing_glass_trim",
                style_id=dna.id,
                material_slot=_SLOT["accent"],
                location_cm=_pt_ue(bx0 + bal_w * 0.5, vol.y_m - bal_d, bz, offset_m),
                rotation_deg=[0.0, 0.0, 0.0],
                target_bounds_cm=[round(bal_w * 100, 1), round(bal_d * 100, 1), 105.0],
                semantic_id=f"{vol.id}:balcony_railing_f{fl}",
            ))

    # 6d. Eave brackets / 斗拱 (WP-7, increment 76): declared
    # stepped_brackets only -- a deep eave alone no longer
    # infers brackets (that conflated every deep-eave style
    # with dougong), and members are real sweeps, not the old
    # token instance.
    if dna.cantilever_strategy == "stepped_brackets":
        _emit_eave_brackets(
            sweeps, degradations, building_id, vol.id,
            vol.x_m, vol.y_m, vol.w_m, vol.d_m, z_top, dna,
            offset_m=offset_m)

    # 6e. Pitched-roof masonry chimney for Nordic / Mediterranean residential styles
    if dna.roof in ("gable", "hip") and dna.id in ("nordic_timber", "mediterranean_villa") and vol.role == "main":
        ch_x = vol.x_m + vol.w_m * 0.72
        ch_y = vol.y_m + vol.d_m * 0.65
        ch_top = z_top + min(3.2, (min(vol.w_m, vol.d_m) * 0.5) * math.tan(math.radians(dna.roof_pitch_deg)) + 0.85)
        sb.box("exterior_wall", f"{vol.id}:chimney", "wall",
               ch_x, ch_y, z_top - 0.5, ch_x + 0.75, ch_y + 0.75, ch_top)
        sb.box("parapet", f"{vol.id}:chimney_cap", "accent",
               ch_x - 0.08, ch_y - 0.08, ch_top, ch_x + 0.83, ch_y + 0.83, ch_top + 0.14)

    # 6f. Perimeter gallery / 檐廊 (WP-7, increment 77):
    # declared gallery_depth_m only -- a deep eave alone no
    # longer infers a gallery, and columns are real sweeps,
    # not the old token instances.
    if vol.base_floor == 0 and dna.gallery_depth_m > 0:
        _emit_perimeter_gallery(
            sb, sweeps, degradations, building_id, vol.id,
            vol.x_m, vol.y_m, vol.w_m, vol.d_m, z_base,
            vol.floor_height_m, dna, offset_m=offset_m,
            door_centre_u=(vol.w_m / 2.0
                           if vol.role in _DOOR_ROLES
                           and vol.w_m >= 2.2 else None),
            suppressed=(("south balconies",)
                        if vol.floors >= 2 and vol.w_m >= 4.0
                        and dna.loggia_depth_m == 0 else ()))

    # 6g. Primitive 2: Facade Panel Joint / Modular Grid Rhythm (Channel B sweeps)
    # Driven purely by StyleDNA.panel_joint_module_m (Ando concrete, High-Tech grid, Neo-Chinese)
    if dna.panel_joint_module_m > 0.3 and vol.w_m >= dna.panel_joint_module_m:
        mod = dna.panel_joint_module_m
        gw = round(max(2.0, dna.panel_joint_groove_m * 100.0), 2)
        n_joints = min(24, int(vol.w_m / mod))
        for ji in range(1, n_joints):
            jx = vol.x_m + ji * mod
            if jx >= vol.x_m + vol.w_m - 0.2:
                break
            sweeps.append(ProfileSweep(
                id=f"{building_id}:{vol.id}:pjoint_s_{ji}",
                building_id=building_id,
                kind="panel_joint",
                semantic_id=f"{vol.id}:panel_joint_s_{ji}",
                material_slot=_SLOT["accent"],
                path_cm=[
                    _pt_ue(jx, vol.y_m - 0.02, z_base, offset_m),
                    _pt_ue(jx, vol.y_m - 0.02, z_top, offset_m),
                ],
                profile_2d_cm=[[-gw * 0.5, 0.0], [gw * 0.5, 0.0], [gw * 0.5, 2.5], [-gw * 0.5, 2.5]],
                closed_path=False,
            ))

    # 6h. Diagonal struts (WP-7 remainder, increment 74): the
    # braced-bay members high_tech declares. South balcony and
    # perimeter gallery are suppressed above where struts run
    # (they would cross the members) and named here.
    if dna.cantilever_strategy == "diagonal_struts":
        suppressed = []
        if vol.floors >= 2 and vol.w_m >= 4.0 \
                and dna.loggia_depth_m == 0:
            suppressed.append("south balconies")
        if vol.base_floor == 0 and dna.gallery_depth_m > 0:
            suppressed.append("perimeter gallery")
        _emit_diagonal_struts(
            sweeps, degradations, building_id, vol.id,
            vol.x_m, vol.y_m, vol.w_m, vol.d_m, z_base,
            vol.floors, vol.floor_height_m, offset_m=offset_m,
            door_centre_u=(vol.w_m / 2.0
                           if vol.base_floor == 0
                           and vol.role in _DOOR_ROLES
                           and vol.w_m >= 2.2 else None),
            suppressed=tuple(suppressed))

    # 7. Architectural Lighting Accent Anchors (Channel C)
    if dna.lighting_accent_targets:
        for t_idx, target in enumerate(dna.lighting_accent_targets):
            lz = z_top - 0.15 if target == "under_eave" else z_base + 0.2
            instances.append(KitInstance(
                id=f"{building_id}:{vol.id}:light_{t_idx}",
                building_id=building_id,
                semantic_role="accent_light",
                kit_tag=f"light_{target}",
                style_id=dna.id,
                material_slot=_SLOT["accent"],
                location_cm=_pt_ue(vol.x_m + vol.w_m * 0.5, vol.y_m - 0.3, lz, offset_m),
                rotation_deg=[0.0, 0.0, 0.0],
                target_bounds_cm=[20.0, 20.0, 20.0],
                semantic_id=f"{vol.id}:light:{target}",
            ))


def _compile_building_into(
    building_id: str,
    typology_plan: TypologyPlan,
    dna: StyleDNA,
    offset_m: tuple[float, float, float],
    extra_plinth_m: float,
    shells: list[ShellMesh],
    sweeps: list[ProfileSweep],
    instances: list[KitInstance],
    degradations: list,
) -> None:
    _validate_dna(dna)
    for _name, _v in zip(("offset_x", "offset_y", "offset_z"),
                         offset_m):
        if not math.isfinite(_v):
            raise ValueError(
                f"building {building_id!r}: {_name} must be finite, "
                f"got {_v!r}")
    if not math.isfinite(extra_plinth_m):
        raise ValueError(
            f"building {building_id!r}: plinth height must be "
            f"finite, got {extra_plinth_m!r}")
    for vol in typology_plan.volumes:
        _validate_volume(vol)
    trait_deg = _trait_degradation(
        building_id, dna, facade_grammar=True,
        string_course=any(v.floors >= 3
                          for v in typology_plan.volumes))
    if trait_deg is not None:
        degradations.append(trait_deg)
    sb = _ShellBuilder(f"{building_id}:shell", building_id, dna.id, offset_m)
    plinth_h = max(dna.base_plinth_height_m, extra_plinth_m)
    instances_before = len(instances)

    for vol in typology_plan.volumes:
        _emit_volume_tectonics(sb, vol, dna, plinth_h, building_id, offset_m, sweeps, instances, degradations)

    if not any(i.kit_tag == "door_entrance"
               for i in instances[instances_before:]):
        degradations.append(Degradation(
            "capability_gap", building_id,
            "no entrance door emitted for this building (no "
            "main/entry_wing/podium volume with a south span "
            ">= 2.2m at ground floor)"))

    # Interior room partitions with real walkthrough doorway cutouts
    seen_edges = set()
    door_w = 0.95
    door_h = 2.15
    for r in typology_plan.floor_plan.rooms:
        zf0 = plinth_h + r.floor * typology_plan.site.floor_height_m
        zf1 = zf0 + typology_plan.site.floor_height_m
        dh = min(door_h, (zf1 - zf0) - 0.35)
        # Emit east & north internal edges that aren't on site boundary
        if r.x + r.w < typology_plan.site.width_m - 0.05:
            key = ("v", round(r.x + r.w, 2), round(r.y, 2), round(r.y + r.d, 2), r.floor)
            if key not in seen_edges:
                seen_edges.add(key)
                px = r.x + r.w
                if r.d >= door_w + 0.6:
                    mid_y = r.y + r.d * 0.5
                    dy0, dy1 = mid_y - door_w * 0.5, mid_y + door_w * 0.5
                    sb.box("partition", f"{r.id}:part_e_a", "wall", px - 0.05, r.y, zf0, px + 0.05, dy0, zf1)
                    sb.box("partition", f"{r.id}:part_e_b", "wall", px - 0.05, dy1, zf0, px + 0.05, r.y + r.d, zf1)
                    sb.box("partition", f"{r.id}:part_e_hdr", "wall", px - 0.05, dy0, zf0 + dh, px + 0.05, dy1, zf1)
                    instances.append(KitInstance(
                        id=f"{building_id}:{r.id}:idoor_e",
                        building_id=building_id,
                        semantic_role="door_assembly",
                        kit_tag="door_interior",
                        style_id=dna.id,
                        material_slot=_SLOT["trim"],
                        location_cm=_pt_ue(px, mid_y, zf0, offset_m),
                        rotation_deg=[0.0, 90.0, 0.0],
                        target_bounds_cm=[round(door_w * 100, 1), 12.0, round(dh * 100, 1)],
                        semantic_id=f"{r.id}:interior_door_e",
                    ))
                else:
                    sb.box("partition", f"{r.id}:part_e", "wall", px - 0.05, r.y, zf0, px + 0.05, r.y + r.d, zf1)
                    degradations.append(Degradation(
                        "capability_gap", f"{building_id}:{r.id}",
                        f"east partition has no doorway: segment "
                        f"{r.d:g}m < {door_w + 0.6:g}m doorway "
                        "threshold (solid wall emitted)"))
        if r.y + r.d < typology_plan.site.depth_m - 0.05:
            key = ("h", round(r.y + r.d, 2), round(r.x, 2), round(r.x + r.w, 2), r.floor)
            if key not in seen_edges:
                seen_edges.add(key)
                py = r.y + r.d
                if r.w >= door_w + 0.6:
                    mid_x = r.x + r.w * 0.5
                    dx0, dx1 = mid_x - door_w * 0.5, mid_x + door_w * 0.5
                    sb.box("partition", f"{r.id}:part_n_a", "wall", r.x, py - 0.05, zf0, dx0, py + 0.05, zf1)
                    sb.box("partition", f"{r.id}:part_n_b", "wall", dx1, py - 0.05, zf0, r.x + r.w, py + 0.05, zf1)
                    sb.box("partition", f"{r.id}:part_n_hdr", "wall", dx0, py - 0.05, zf0 + dh, dx1, py + 0.05, zf1)
                    instances.append(KitInstance(
                        id=f"{building_id}:{r.id}:idoor_n",
                        building_id=building_id,
                        semantic_role="door_assembly",
                        kit_tag="door_interior",
                        style_id=dna.id,
                        material_slot=_SLOT["trim"],
                        location_cm=_pt_ue(mid_x, py, zf0, offset_m),
                        rotation_deg=[0.0, 0.0, 0.0],
                        target_bounds_cm=[round(door_w * 100, 1), 12.0, round(dh * 100, 1)],
                        semantic_id=f"{r.id}:interior_door_n",
                    ))
                else:
                    sb.box("partition", f"{r.id}:part_n", "wall", r.x, py - 0.05, zf0, r.x + r.w, py + 0.05, zf1)
                    degradations.append(Degradation(
                        "capability_gap", f"{building_id}:{r.id}",
                        f"north partition has no doorway: segment "
                        f"{r.w:g}m < {door_w + 0.6:g}m doorway "
                        "threshold (solid wall emitted)"))

    # Walkable stair flights for multi-storey volumes
    for vol in typology_plan.volumes:
        if vol.floors < 2:
            continue
        if vol.w_m < 3.0 or vol.d_m < 3.6:
            degradations.append(Degradation(
                "stair_missing", f"{building_id}:{vol.id}",
                f"no stair flight emitted for {vol.floors}-storey "
                f"volume {vol.w_m:g}x{vol.d_m:g}m (needs "
                ">= 3.0x3.6m); upper floors unreachable in scene"))
            continue
        stair_w = 1.15
        n_steps = 14
        run_len = min(vol.d_m - 1.2, 3.6)
        tread_d = run_len / n_steps
        sx0 = vol.x_m + vol.w_m - stair_w - 0.35
        sy0 = vol.y_m + 0.6
        for fl in range(vol.floors - 1):
            z0 = plinth_h + (vol.base_floor + fl) * vol.floor_height_m
            riser = vol.floor_height_m / n_steps
            for st in range(n_steps):
                sz = z0 + st * riser
                sy = sy0 + st * tread_d
                sb.box("slab", f"{vol.id}:stair_f{fl}_s{st}", "trim",
                       sx0, sy, sz, sx0 + stair_w, sy + tread_d + 0.03, sz + riser)

    # Courtyard paving slabs + architectural reflecting pool for generous courtyards
    for c in typology_plan.courtyards:
        sb.box("courtyard_paving", f"{building_id}:{c.id}", "floor",
               c.x_m, c.y_m, c.elevation_m, c.x_m + c.w_m, c.y_m + c.d_m, c.elevation_m + 0.12)
        if c.area_m2 >= 12.0 and c.kind != "terrace":
            inset_x = max(0.8, c.w_m * 0.22)
            inset_y = max(0.8, c.d_m * 0.22)
            if c.w_m - 2 * inset_x >= 1.4 and c.d_m - 2 * inset_y >= 1.4:
                # Stone coping rim + reflective water basin (glass/water slot)
                sb.box("plinth", f"{building_id}:{c.id}:pool_rim", "accent",
                       c.x_m + inset_x - 0.15, c.y_m + inset_y - 0.15, c.elevation_m + 0.12,
                       c.x_m + c.w_m - inset_x + 0.15, c.y_m + c.d_m - inset_y + 0.15, c.elevation_m + 0.28)
                sb.box("courtyard_water", f"{building_id}:{c.id}:pool_water", "glass",
                       c.x_m + inset_x, c.y_m + inset_y, c.elevation_m + 0.14,
                       c.x_m + c.w_m - inset_x, c.y_m + c.d_m - inset_y, c.elevation_m + 0.24)

    shells.append(sb.build())


def _build_metrics(
    building_count: int,
    courtyard_count: int,
    shells: list[ShellMesh],
    sweeps: list[ProfileSweep],
    instances: list[KitInstance],
    styles_used: list[str],
) -> HybridCompileMetrics:
    by_role: dict[str, int] = {}
    for inst in instances:
        by_role[inst.semantic_role] = by_role.get(inst.semantic_role, 0) + 1
    return HybridCompileMetrics(
        building_count=building_count,
        shell_count=len(shells),
        vertex_count=sum(len(s.vertices_cm) for s in shells),
        face_count=sum(len(s.faces) for s in shells),
        sweep_count=len(sweeps),
        instance_count=len(instances),
        instance_counts_by_role=by_role,
        courtyard_count=courtyard_count,
        styles_used=sorted(set(styles_used)),
    )


def compile_typology_hybrid(
    typology_plan: TypologyPlan,
    dna: Optional[StyleDNA] = None,
    scene_name: str = "parti_building",
) -> HybridCompiledScene:
    """Compile one TypologyPlan + StyleDNA into a 3-channel HybridCompiledScene."""
    style = dna or PRESETS["plain"]
    _validate_dna(style)
    shells: list[ShellMesh] = []
    sweeps: list[ProfileSweep] = []
    instances: list[KitInstance] = []
    degs = list(typology_plan.degradations)

    _compile_building_into(
        "bldg_0", typology_plan, style, (0.0, 0.0, 0.0), 0.0,
        shells, sweeps, instances, degs,
    )
    palettes = {style.id: asdict(style.materials)}
    metrics = _build_metrics(
        1, len(typology_plan.courtyards), shells, sweeps, instances, [style.id],
    )
    return HybridCompiledScene(
        schema_version=HYBRID_SCHEMA_VERSION,
        frame=HYBRID_FRAME,
        units="cm",
        scene_name=scene_name,
        shells=shells,
        sweeps=sweeps,
        instances=instances,
        material_palettes=palettes,
        metrics=metrics,
        degradations=degs,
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
        dna: Optional[StyleDNA] = None) -> HybridCompiledScene:
    """Compile a FormRecipe into a 3-channel HybridCompiledScene.

    Node x_m/y_m is the unrotated min corner; rotation_deg rotates
    the node CCW in plan about its footprint centre. Every op in
    FORM_OPS emits geometry; every shortfall (rotated
    carve, interpenetration, floating mass, unsupported bridge end,
    style features this compiler does not emit) is a named
    Degradation, never a silent substitution.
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
    )


# WP-2 site works (hillside terraces / retaining walls / steps /
# corridor paving). Thresholds are geometry conventions, not code
# values: a slot whose terrain levelling plinth exceeds the flat-site
# minimum (0.3m in masterplan._place_slot) by a material margin gets
# a terraced platform; risers stay walkable at <= 0.18m.
_SITE_TERRACE_MIN_DROP_M = 0.45
_SITE_TERRACE_MARGIN_M = 1.5
_SITE_MAX_RISER_M = 0.18
_SITE_TREAD_M = 0.3
_SITE_CORRIDOR_MAX_GAP_M = 14.0
_SITE_CORRIDOR_WIDTH_M = 2.4


def _site_rects_overlap(a, b) -> bool:
    return (a[0] < b[2] - _EPS and b[0] < a[2] - _EPS
            and a[1] < b[3] - _EPS and b[1] < a[3] - _EPS)


def _emit_site_works(masterplan: MasterplanResult,
                     levels: dict, degs: list) -> Optional[ShellMesh]:
    """Terraced platforms + retaining walls + entrance steps +
    inter-building corridor paving for sloped masterplans.

    Borrowing, critically: the terraced-platform / retaining-wall /
    external-stair kit is generic hillside-building practice, adopted
    as geometry only. A single downhill retaining side is *rejected*
    here: MasterplanResult carries no terrain grid or slope
    direction, so the platform is retained on all four sides and the
    entrance steps assume the south (entrance) side — both named in
    the receipt rather than silently pretending to know the slope.
    Flat masterplans emit nothing, so their scenes are unchanged.
    """
    slots = [s for s in masterplan.buildings if s.id in levels]
    obstacles = [(s.x_m, s.y_m, s.x_m + s.w_m, s.y_m + s.d_m)
                 for s in masterplan.buildings
                 if all(math.isfinite(v) for v in
                        (s.x_m, s.y_m, s.w_m, s.d_m))
                 and s.w_m > 0 and s.d_m > 0]
    building_rects = list(obstacles)
    obstacles += [(p.x_m, p.y_m, p.x_m + p.w_m, p.y_m + p.d_m)
                  for p in masterplan.public_spaces
                  if all(math.isfinite(v) for v in
                         (p.x_m, p.y_m, p.w_m, p.d_m))
                  and p.w_m > 0 and p.d_m > 0]
    sb = _ShellBuilder("site:site_works", "site", "plain", (0.0, 0.0, 0.0))

    for slot in slots:
        top = levels[slot.id]
        drop = top - slot.base_elevation_m
        # Trigger on terrain levelling, not style plinth: a flat
        # site in a high-plinth style (neo_chinese 0.9m) is not a
        # hillside and must compile exactly as before.
        if slot.plinth_height_m <= _SITE_TERRACE_MIN_DROP_M:
            continue
        if not all(math.isfinite(v) for v in
                   (slot.x_m, slot.y_m, slot.w_m, slot.d_m,
                    slot.base_elevation_m)) \
                or slot.w_m <= 0 or slot.d_m <= 0:
            degs.append(Degradation(
                "capability_gap", f"site:{slot.id}",
                "site works not emitted: degenerate slot geometry "
                f"{slot.w_m:g}x{slot.d_m:g}m at "
                f"({slot.x_m:g}, {slot.y_m:g})"))
            continue
        if slot.rotation_deg:
            degs.append(Degradation(
                "capability_gap", f"site:{slot.id}",
                f"site works not emitted: rotation_deg "
                f"{slot.rotation_deg:g} not applied, an axis-aligned "
                "terrace would misalign with the slot"))
            continue
        # Terrace margin per side, clipped by site bounds and by
        # neighbouring footprints / public spaces so the platform
        # never swallows a plaza or the next building.
        margins = {"west": _SITE_TERRACE_MARGIN_M,
                   "east": _SITE_TERRACE_MARGIN_M,
                   "south": _SITE_TERRACE_MARGIN_M,
                   "north": _SITE_TERRACE_MARGIN_M}
        margins["west"] = min(margins["west"], max(0.0, slot.x_m))
        margins["south"] = min(margins["south"], max(0.0, slot.y_m))
        if math.isfinite(masterplan.site_width_m):
            margins["east"] = min(
                margins["east"],
                max(0.0, masterplan.site_width_m
                    - (slot.x_m + slot.w_m)))
        if math.isfinite(masterplan.site_depth_m):
            margins["north"] = min(
                margins["north"],
                max(0.0, masterplan.site_depth_m
                    - (slot.y_m + slot.d_m)))
        own = (slot.x_m, slot.y_m,
               slot.x_m + slot.w_m, slot.y_m + slot.d_m)
        for ob in obstacles:
            if ob == own or _site_rects_overlap(ob, own):
                continue
            if ob[1] < own[3] - _EPS and own[1] < ob[3] - _EPS:
                if ob[2] <= own[0] + _EPS:
                    margins["west"] = min(margins["west"],
                                          own[0] - ob[2])
                if ob[0] >= own[2] - _EPS:
                    margins["east"] = min(margins["east"],
                                          ob[0] - own[2])
            if ob[0] < own[2] - _EPS and own[0] < ob[2] - _EPS:
                if ob[3] <= own[1] + _EPS:
                    margins["south"] = min(margins["south"],
                                           own[1] - ob[3])
                if ob[1] >= own[3] - _EPS:
                    margins["north"] = min(margins["north"],
                                           ob[1] - own[3])
        clipped = [f"{side} {margins[side]:.2f}m"
                   for side in ("west", "east", "south", "north")
                   if margins[side] < _SITE_TERRACE_MARGIN_M - _EPS]
        if clipped:
            degs.append(Degradation(
                "capability_gap", f"site:{slot.id}",
                "terrace margin clipped by site bounds / neighbour / "
                "public space: " + ", ".join(clipped)
                + f" (target {_SITE_TERRACE_MARGIN_M:g}m)"))
        x0 = slot.x_m - margins["west"]
        x1 = slot.x_m + slot.w_m + margins["east"]
        y0 = slot.y_m - margins["south"]
        y1 = slot.y_m + slot.d_m + margins["north"]
        z0 = slot.base_elevation_m
        sb.box("terrace_platform", f"site:{slot.id}:terrace", "floor",
               x0, y0, top - 0.25, x1, y1, top)
        # Entrance steps to the slot's low terrain elevation.
        # Slope direction is not carried by MasterplanResult, so
        # placement is named in the receipt. Preferred: a south
        # flight from the entrance facade. If the site bound or a
        # neighbour blocks it, a flight along the south terrace
        # strip descending west past the terrace edge. Steps may
        # land on public paving, never inside a neighbour.
        n_risers = max(1, math.ceil(drop / _SITE_MAX_RISER_M))
        riser = drop / n_risers
        run = (n_risers - 1) * _SITE_TREAD_M
        step_w = min(_SITE_CORRIDOR_WIDTH_M, slot.w_m)
        cx = slot.x_m + slot.w_m / 2.0
        south_rect = (cx - step_w / 2.0, slot.y_m - run,
                      cx + step_w / 2.0, slot.y_m)
        south_ok = run > 0 and south_rect[1] >= -_EPS and not any(
            ob != own and _site_rects_overlap(ob, south_rect)
            for ob in building_rects)
        strip_w = min(1.2, margins["south"] - 0.3)
        side_rect = (x0 - _SITE_TREAD_M, y0 + 0.3,
                     x0 + run, y0 + 0.3 + strip_w)
        side_ok = (not south_ok and run > 0 and strip_w >= 0.9
                   and side_rect[0] >= -_EPS and side_rect[2] <= x1
                   and not any(ob != own
                               and _site_rects_overlap(ob, side_rect)
                               for ob in building_rects))
        wall_t = 0.3
        walls = [("north", (x0, y1 - wall_t, x1, y1)),
                 ("east", (x1 - wall_t, y0 + wall_t, x1, y1 - wall_t))]
        if south_ok:
            # South retaining wall split around the step flight.
            walls += [
                ("south_west", (x0, y0, south_rect[0], y0 + wall_t)),
                ("south_east", (south_rect[2], y0, x1, y0 + wall_t)),
                ("west", (x0, y0 + wall_t, x0 + wall_t, y1 - wall_t))]
        elif side_ok:
            walls += [
                ("south", (x0, y0, x1, y0 + wall_t)),
                ("west_north", (x0, side_rect[3], x0 + wall_t,
                                y1 - wall_t))]
        else:
            walls += [
                ("south", (x0, y0, x1, y0 + wall_t)),
                ("west", (x0, y0 + wall_t, x0 + wall_t, y1 - wall_t))]
        for side, rect in walls:
            sb.box("retaining_wall",
                   f"site:{slot.id}:retaining_{side}", "wall",
                   rect[0], rect[1], z0, rect[2], rect[3], top)
        if south_ok:
            for i in range(n_risers - 1):
                sy1 = slot.y_m - i * _SITE_TREAD_M
                sb.box("site_steps",
                       f"site:{slot.id}:entrance_step_{i}", "trim",
                       south_rect[0], sy1 - _SITE_TREAD_M, z0,
                       south_rect[2], sy1, top - (i + 1) * riser)
            placement = "entrance steps placed south of the facade"
        elif side_ok:
            for i in range(n_risers - 1):
                sx0 = x0 - _SITE_TREAD_M + i * _SITE_TREAD_M
                sb.box("site_steps",
                       f"site:{slot.id}:entrance_step_{i}", "trim",
                       sx0, side_rect[1], z0,
                       sx0 + _SITE_TREAD_M, side_rect[3],
                       z0 + (i + 1) * riser)
            placement = ("south entrance flight blocked, steps placed "
                         "along the south terrace strip descending west")
        else:
            placement = None
            degs.append(Degradation(
                "capability_gap", f"site:{slot.id}",
                f"entrance steps not emitted: {n_risers} risers need "
                f"{run:.2f}m run, blocked south and along the south "
                "terrace strip by site bounds or a neighbour"))
        if placement is not None:
            degs.append(Degradation(
                "capability_gap", f"site:{slot.id}",
                f"terrace retained around the platform and {placement}: "
                "MasterplanResult carries no terrain slope direction, "
                "so the downhill side is not known to the compiler"))

    # Corridor paving between facing neighbours at different levels:
    # each slot links to its nearest facing neighbour (gap <= 14m,
    # projection overlap >= corridor width), deduplicated per pair.
    pairs = {}
    for a in slots:
        if a.rotation_deg or not all(
                math.isfinite(v) for v in
                (a.x_m, a.y_m, a.w_m, a.d_m)):
            continue
        best = None
        for b in slots:
            if b.id == a.id or b.rotation_deg or not all(
                    math.isfinite(v) for v in
                    (b.x_m, b.y_m, b.w_m, b.d_m)):
                continue
            for axis in ("x", "y"):
                if axis == "x":
                    gap = max(b.x_m - (a.x_m + a.w_m),
                              a.x_m - (b.x_m + b.w_m))
                    overlap = (min(a.y_m + a.d_m, b.y_m + b.d_m)
                               - max(a.y_m, b.y_m))
                else:
                    gap = max(b.y_m - (a.y_m + a.d_m),
                              a.y_m - (b.y_m + b.d_m))
                    overlap = (min(a.x_m + a.w_m, b.x_m + b.w_m)
                               - max(a.x_m, b.x_m))
                if 0 < gap <= _SITE_CORRIDOR_MAX_GAP_M \
                        and overlap >= _SITE_CORRIDOR_WIDTH_M:
                    cand = (gap, b.id, axis, overlap)
                    if best is None or cand < best[0]:
                        best = (cand, b)
        if best is not None:
            (gap, _bid, axis, overlap), b = best
            key = tuple(sorted((a.id, b.id)))
            pairs.setdefault(key, (a, b, axis, gap, overlap))
    for (aid, bid), (a, b, axis, gap, overlap) in sorted(pairs.items()):
        lo, hi = (a, b) if levels[a.id] <= levels[b.id] else (b, a)
        diff = levels[hi.id] - levels[lo.id]
        if diff <= _SITE_MAX_RISER_M:
            continue
        if axis == "x":
            gx0 = min(a.x_m + a.w_m, b.x_m + b.w_m)
            gx1 = gx0 + gap
            cy = (max(a.y_m, b.y_m)
                  + min(a.y_m + a.d_m, b.y_m + b.d_m)) / 2.0
            rect = (gx0, cy - _SITE_CORRIDOR_WIDTH_M / 2.0,
                    gx1, cy + _SITE_CORRIDOR_WIDTH_M / 2.0)
            hi_at_high_end = hi.x_m >= gx1 - _EPS
        else:
            gy0 = min(a.y_m + a.d_m, b.y_m + b.d_m)
            gy1 = gy0 + gap
            cx = (max(a.x_m, b.x_m)
                  + min(a.x_m + a.w_m, b.x_m + b.w_m)) / 2.0
            rect = (cx - _SITE_CORRIDOR_WIDTH_M / 2.0, gy0,
                    cx + _SITE_CORRIDOR_WIDTH_M / 2.0, gy1)
            hi_at_high_end = hi.y_m >= gy1 - _EPS
        sb.box("corridor_paving", f"site:corridor:{aid}:{bid}",
               "floor", rect[0], rect[1], levels[lo.id] - 0.15,
               rect[2], rect[3], levels[lo.id])
        n_risers = max(1, math.ceil(diff / _SITE_MAX_RISER_M))
        run = (n_risers - 1) * _SITE_TREAD_M
        if run > gap - 0.3:
            degs.append(Degradation(
                "capability_gap", f"site:corridor:{aid}:{bid}",
                f"corridor paving emitted at the lower level but "
                f"{diff:.2f}m rise is unstepped: {n_risers} risers "
                f"need {run:.2f}m run, gap is {gap:.2f}m"))
            continue
        riser = diff / n_risers
        for i in range(n_risers - 1):
            # i = 0 is the lowest step, next to the low building.
            if axis == "x":
                if hi_at_high_end:
                    sx1 = rect[2] - (n_risers - 2 - i) * _SITE_TREAD_M
                    sx0 = sx1 - _SITE_TREAD_M
                else:
                    sx0 = rect[0] + (n_risers - 2 - i) * _SITE_TREAD_M
                    sx1 = sx0 + _SITE_TREAD_M
                sb.box("site_steps",
                       f"site:corridor:{aid}:{bid}:step_{i}", "trim",
                       sx0, rect[1], levels[lo.id], sx1, rect[3],
                       levels[lo.id] + (i + 1) * riser)
            else:
                if hi_at_high_end:
                    sy1 = rect[3] - (n_risers - 2 - i) * _SITE_TREAD_M
                    sy0 = sy1 - _SITE_TREAD_M
                else:
                    sy0 = rect[1] + (n_risers - 2 - i) * _SITE_TREAD_M
                    sy1 = sy0 + _SITE_TREAD_M
                sb.box("site_steps",
                       f"site:corridor:{aid}:{bid}:step_{i}", "trim",
                       rect[0], sy0, levels[lo.id], rect[2], sy1,
                       levels[lo.id] + (i + 1) * riser)
    return sb.build() if sb.faces else None


def compile_masterplan_hybrid(
    masterplan: MasterplanResult,
    style_overrides: Optional[dict[str, StyleDNA]] = None,
) -> HybridCompiledScene:
    """Compile an entire Masterplan (multi-building complex + plazas) into one scene."""
    overrides = style_overrides or {}
    shells: list[ShellMesh] = []
    sweeps: list[ProfileSweep] = []
    instances: list[KitInstance] = []
    palettes: dict[str, dict] = {}
    styles_used: list[str] = []
    degs = list(masterplan.degradations)

    slot_ids = {slot.id for slot in masterplan.buildings}
    for key in overrides:
        if key not in slot_ids:
            degs.append(Degradation(
                "capability_gap", str(key),
                "style override names no building slot; ignored"))

    # Site public spaces (plazas, streets, gardens)
    site_sb = _ShellBuilder("site:public_spaces", "site", "plain", (0.0, 0.0, 0.0))
    for ps in masterplan.public_spaces:
        if not all(math.isfinite(v) for v in
                   (ps.x_m, ps.y_m, ps.w_m, ps.d_m, ps.elevation_m)) \
                or ps.w_m <= 0 or ps.d_m <= 0:
            degs.append(Degradation(
                "capability_gap", f"site:{ps.id}",
                f"public space not emitted: degenerate geometry "
                f"{ps.w_m:g}x{ps.d_m:g}m at ({ps.x_m:g}, {ps.y_m:g})"))
            continue
        site_sb.box("plaza_paving", f"site:{ps.id}", "floor",
                    ps.x_m, ps.y_m, ps.elevation_m - 0.1,
                    ps.x_m + ps.w_m, ps.y_m + ps.d_m, ps.elevation_m + 0.05)
    if site_sb.faces:
        shells.append(site_sb.build())

    courtyard_total = 0
    compiled = 0
    finished_levels: dict = {}
    seen_degs = {(d.kind, d.element_id, d.detail) for d in degs}
    for slot in masterplan.buildings:
        if slot.typology_plan is None:
            degs.append(Degradation("capability_gap", slot.id, "building slot has no solved typology_plan"))
            continue
        # Hand-built masterplans may not have merged per-building
        # degradations into the top-level list (solve_masterplan
        # does, prefixed); add any that are missing, never twice.
        for d in slot.typology_plan.degradations:
            key = (d.kind, f"{slot.id}:{d.element_id}", d.detail)
            if key not in seen_degs:
                seen_degs.add(key)
                degs.append(Degradation(key[0], key[1], key[2]))
        if slot.id in overrides:
            style = overrides[slot.id]
        elif slot.style_id in PRESETS:
            style = PRESETS[slot.style_id]
        else:
            style = PRESETS["plain"]
            degs.append(Degradation(
                "capability_gap", slot.id,
                f"unknown style_id {slot.style_id!r}; compiled as "
                "'plain' instead"))
        _validate_dna(style)
        if slot.rotation_deg:
            if not math.isfinite(slot.rotation_deg):
                raise ValueError(
                    f"building slot {slot.id!r}: rotation_deg must "
                    f"be finite, got {slot.rotation_deg!r}")
            degs.append(Degradation(
                "capability_gap", slot.id,
                f"rotation_deg {slot.rotation_deg:g} not applied: "
                "hybrid compiler emits axis-aligned buildings only"))
        styles_used.append(style.id)
        palettes[style.id] = asdict(style.materials)
        courtyard_total += len(slot.typology_plan.courtyards)
        _compile_building_into(
            slot.id,
            slot.typology_plan,
            style,
            (slot.x_m, slot.y_m, slot.base_elevation_m),
            slot.plinth_height_m,
            shells, sweeps, instances, degs,
        )
        compiled += 1
        # Finished ground-floor level, matching the plinth the
        # building compiler actually emitted.
        finished_levels[slot.id] = slot.base_elevation_m + max(
            style.base_plinth_height_m, slot.plinth_height_m)

    site_works = _emit_site_works(masterplan, finished_levels, degs)
    if site_works is not None:
        shells.append(site_works)

    metrics = _build_metrics(
        compiled, courtyard_total, shells, sweeps, instances, styles_used,
    )
    return HybridCompiledScene(
        schema_version=HYBRID_SCHEMA_VERSION,
        frame=HYBRID_FRAME,
        units="cm",
        scene_name=masterplan.name,
        shells=shells,
        sweeps=sweeps,
        instances=instances,
        material_palettes=palettes,
        metrics=metrics,
        degradations=degs,
    )

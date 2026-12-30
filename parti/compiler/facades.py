"""WP-7 split-grammar facade, tectonics, loggia, gallery, bracket, strut & lattice emitters."""
from __future__ import annotations

import math

from ..facade_grammar import (
    BASE_SILL_CAP_M,
    BRACKET_SECTION_M,
    BRACKET_STACK_M,
    GALLERY_COLUMN_SECTION_M,
    LATTICE_FACE_OFFSET_M,
    LOGGIA_CHEEK_M,
    STRUT_FACE_OFFSET_M,
    STRUT_SECTION_M,
    ZONE_OPENING_HEIGHT_SCALE,
    arch_opening_profile,
    diagonal_strut_plan,
    eave_bracket_plan,
    lattice_screen_plan,
    layout_facade_bays,
    loggia_recess_plan,
    perimeter_gallery_plan,
    split_facade_zones,
    string_course_boundaries,
    string_course_profile_cm,
)
from ..geometry import arch_points, to_ue_cm
from ..ir import Degradation
from ..style import StyleDNA
from ..typology import MassingVolume
from .roofs import _WP5_ROOFS, _compile_curved_or_pitched_roof, _compile_wp5_roof
from .types import (
    DOOR_ROLES,
    EPS,
    SLOT,
    KitInstance,
    ProfileSweep,
    pt_ue,
    ShellBuilder,
    window_kit_tag,
)

def unconsumed_traits(dna: StyleDNA,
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


def trait_degradation(building_id: str, dna: StyleDNA,
                       facade_grammar: bool = False,
                       string_course: bool = False):
    traits = unconsumed_traits(dna, facade_grammar, string_course)
    if not traits:
        return None
    return Degradation(
        "capability_gap", building_id,
        f"style {dna.id!r} traits not emitted by hybrid compiler: "
        + "; ".join(traits))


def emit_diagonal_struts(sweeps, degradations, building_id,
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
                    material_slot=SLOT["accent"],
                    path_cm=[
                        pt_ue(x_m + lo, fy, zf0, offset_m,
                               rotation_deg, pivot_m),
                        pt_ue(x_m + hi, fy, zf1, offset_m,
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


def emit_eave_brackets(sweeps, degradations, building_id,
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
            material_slot=SLOT["accent"],
            path_cm=[pt_ue(px, py, pz, offset_m,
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


def emit_perimeter_gallery(sb, sweeps, degradations, building_id,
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
            material_slot=SLOT["accent"],
            path_cm=[pt_ue(cx, cy, z_base, offset_m,
                            rotation_deg, pivot_m),
                     pt_ue(cx, cy, beam_z0, offset_m,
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


LATTICE_KIND = {"vertical_timber_louvers": "vertical",
                 "horizontal_fins": "horizontal",
                 "perforated_screen": "grid"}


def lattice_state():
    return {"openings": 0, "slats": 0, "notes": set(),
            "porosities": [], "suppressed_loggia": 0}


def emit_lattice_screen(sweeps, state, building_id, tag, dna,
                         opening_w_m, opening_h_m, pt):
    """WP-7 lattice screen v0, shared by both compilers.

    Real slat sweeps at the declared spacing (whole slats fitted,
    actual spacing/porosity reported), replacing the old one
    token louver per window. ``pt(u_m, z_m)`` maps opening-local
    coords to UE cm. Refusals and the flat-slat boundary are
    named in the state, flushed once per building/volume."""
    plan, notes = lattice_screen_plan(
        opening_w_m, opening_h_m, dna.shading_spacing_m,
        dna.shading_depth_m, LATTICE_KIND[dna.shading_type])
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
            material_slot=SLOT["accent"],
            path_cm=[pt(u, 0.0), pt(u, opening_h_m)],
            profile_2d_cm=profile, closed_path=False))
        state["slats"] += 1
    for i, z in enumerate(plan.horizontal_centres_m):
        sweeps.append(ProfileSweep(
            id=f"{building_id}:{tag}:lattice_h{i}",
            building_id=building_id, kind="lattice_screen",
            semantic_id=f"{tag}:lattice_screen",
            material_slot=SLOT["accent"],
            path_cm=[pt(0.0, z), pt(opening_w_m, z)],
            profile_2d_cm=profile, closed_path=False))
        state["slats"] += 1


def flush_lattice_state(degradations, scope, dna, state):
    """One named receipt per scope; silence is not an option when
    a screen was declared but nothing could be emitted."""
    if dna.shading_type not in LATTICE_KIND:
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



def emit_loggia_recess(sb, tag, x0, x1, y0, wall_t, loggia,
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
    if sill_h > EPS:
        sb.box("exterior_wall", f"{tag}:loggia_back_sill", "wall",
               x0, y_back, zf0, x1, y_back + wall_t, zf0 + sill_h)
    if zf0 + sill_h + win_h < zf1 - EPS:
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


def emit_volume_tectonics(
    sb: ShellBuilder,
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
            material_slot=SLOT["accent"],
            path_cm=[
                pt_ue(vol.x_m - pad, vol.y_m - pad, plinth_h, offset_m),
                pt_ue(vol.x_m + vol.w_m + pad, vol.y_m - pad, plinth_h, offset_m),
                pt_ue(vol.x_m + vol.w_m + pad, vol.y_m + vol.d_m + pad, plinth_h, offset_m),
                pt_ue(vol.x_m - pad, vol.y_m + vol.d_m + pad, plinth_h, offset_m),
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
    win_tag = window_kit_tag(dna)
    arch_notes: set = set()
    loggia_notes: set = set()
    loggia_emitted = False
    volume_lattice_state = lattice_state()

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
                is_door = (fl == 0 and vol.base_floor == 0 and edge_name == "south" and b == door_bay and vol.role in DOOR_ROLES)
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
                if u0 > cursor + EPS:
                    _wbox(f"pier_{b}", cursor, u0, zf0, zf1)
                # Sill below opening
                if o_sill > EPS:
                    _wbox(f"sill_{b}", u0, u1, zf0, zf0 + o_sill)
                # Header above opening
                if zf0 + o_top < zf1 - EPS:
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
                    emit_loggia_recess(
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
                            material_slot=SLOT["accent"],
                            location_cm=pt_ue(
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
                    material_slot=SLOT["trim"] if is_door else SLOT["glass"],
                    location_cm=pt_ue(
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
                            arch_pts.append(pt_ue(
                                px, py, zf0 + o_sill + z_pt, offset_m))
                    else:
                        # Rectangular frame head + jambs
                        for u_pt, z_pt in ((u0, zf0 + o_sill), (u0, zf0 + o_top), (u1, zf0 + o_top), (u1, zf0 + o_sill)):
                            px = (ex + out_off) if is_y else (ex + u_pt)
                            py = (ey + u_pt) if is_y else (ey + out_off)
                            arch_pts.append(pt_ue(px, py, z_pt, offset_m))
                    sweeps.append(ProfileSweep(
                        id=f"{building_id}:{vol.id}:{edge_name}:f{fl}:wtrim_{b}",
                        building_id=building_id,
                        kind="window_trim",
                        semantic_id=f"{vol.id}:{edge_name}:f{fl}:opening_{b}",
                        material_slot=SLOT["accent"],
                        path_cm=arch_pts,
                        profile_2d_cm=[[0.0, 0.0], [10.0, 0.0], [10.0, 8.0], [0.0, 8.0]],
                        closed_path=False,
                    ))

                # Channel B: lattice screen slats (WP-7, inc. 75)
                if not is_door and dna.shading_type in LATTICE_KIND:
                    if loggia is not None:
                        volume_lattice_state["suppressed_loggia"] += 1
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
                                return pt_ue(_ex + _off,
                                              _ey + _u0 + u_m,
                                              _z + z_m, offset_m)
                            return pt_ue(_ex + _u0 + u_m,
                                          _ey + _off,
                                          _z + z_m, offset_m)

                        emit_lattice_screen(
                            sweeps, volume_lattice_state, building_id,
                            f"{vol.id}:{edge_name}:f{fl}:bay{b}",
                            dna, actual_win_w, o_h, _lat_pt)

            # Trailing pier
            if cursor < span - EPS:
                if is_y:
                    sb.box("exterior_wall", f"{vol.id}:{edge_name}:f{fl}:pier_end", "wall",
                           ex, ey + cursor, zf0, ex + wall_t, ey + span, zf1)
                else:
                    sb.box("exterior_wall", f"{vol.id}:{edge_name}:f{fl}:pier_end", "wall",
                           ex + cursor, ey, zf0, ex + span, ey + wall_t, zf1)

    for note in sorted(arch_notes):
        degradations.append(Degradation(
            "capability_gap", f"{building_id}:{vol.id}", note))
    flush_lattice_state(degradations,
                         f"{building_id}:{vol.id}", dna,
                         volume_lattice_state)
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
            and vol.base_floor == 0 and vol.role in DOOR_ROLES:
        degradations.append(Degradation(
            "capability_gap", f"{building_id}:{vol.id}",
            f"{dna.opening_shape} windows emitted; the entrance "
            "door opening stays rectangular (no arched door kit)"))
    if vol.base_floor == 0 and vol.role in DOOR_ROLES and vol.w_m < 2.2:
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
                material_slot=SLOT["accent"],
                location_cm=pt_ue(cx, cy, z_base, offset_m),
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
                    material_slot=SLOT["accent"],
                    location_cm=pt_ue(cx, cy, z_top - 0.25, offset_m),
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
        material_slot=SLOT["accent"],
        path_cm=[
            pt_ue(vol.x_m, vol.y_m, z_top, offset_m),
            pt_ue(vol.x_m + vol.w_m, vol.y_m, z_top, offset_m),
            pt_ue(vol.x_m + vol.w_m, vol.y_m + vol.d_m, z_top, offset_m),
            pt_ue(vol.x_m, vol.y_m + vol.d_m, z_top, offset_m),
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
            material_slot=SLOT["accent"],
            path_cm=[
                pt_ue(vol.x_m, vol.y_m, z_band, offset_m),
                pt_ue(vol.x_m + vol.w_m, vol.y_m, z_band, offset_m),
                pt_ue(vol.x_m + vol.w_m, vol.y_m + vol.d_m, z_band, offset_m),
                pt_ue(vol.x_m, vol.y_m + vol.d_m, z_band, offset_m),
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
                material_slot=SLOT["accent"],
                location_cm=pt_ue(bx0 + bal_w * 0.5, vol.y_m - bal_d, bz, offset_m),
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
        emit_eave_brackets(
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
        emit_perimeter_gallery(
            sb, sweeps, degradations, building_id, vol.id,
            vol.x_m, vol.y_m, vol.w_m, vol.d_m, z_base,
            vol.floor_height_m, dna, offset_m=offset_m,
            door_centre_u=(vol.w_m / 2.0
                           if vol.role in DOOR_ROLES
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
                material_slot=SLOT["accent"],
                path_cm=[
                    pt_ue(jx, vol.y_m - 0.02, z_base, offset_m),
                    pt_ue(jx, vol.y_m - 0.02, z_top, offset_m),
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
        emit_diagonal_struts(
            sweeps, degradations, building_id, vol.id,
            vol.x_m, vol.y_m, vol.w_m, vol.d_m, z_base,
            vol.floors, vol.floor_height_m, offset_m=offset_m,
            door_centre_u=(vol.w_m / 2.0
                           if vol.base_floor == 0
                           and vol.role in DOOR_ROLES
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
                material_slot=SLOT["accent"],
                location_cm=pt_ue(vol.x_m + vol.w_m * 0.5, vol.y_m - 0.3, lz, offset_m),
                rotation_deg=[0.0, 0.0, 0.0],
                target_bounds_cm=[20.0, 20.0, 20.0],
                semantic_id=f"{vol.id}:light:{target}",
            ))


# Increment 193 (architecture queue P2-1, third batch): the helpers
# above are imported by sibling compiler modules and the
# hybrid_compiler facade, so they carry public names; the underscore
# spellings remain as aliases.
_emit_diagonal_struts = emit_diagonal_struts
_emit_eave_brackets = emit_eave_brackets
_emit_lattice_screen = emit_lattice_screen
_emit_loggia_recess = emit_loggia_recess
_emit_perimeter_gallery = emit_perimeter_gallery
_emit_volume_tectonics = emit_volume_tectonics
_flush_lattice_state = flush_lattice_state
_lattice_state = lattice_state
_trait_degradation = trait_degradation
_unconsumed_traits = unconsumed_traits
_LATTICE_KIND = LATTICE_KIND

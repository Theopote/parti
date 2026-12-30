"""Single-building TypologyPlan -> HybridCompiledScene v2 compiler."""
from __future__ import annotations

import math
from dataclasses import asdict
from typing import Optional

from ..ir import Degradation
from ..style import PRESETS, StyleDNA
from ..tectonic_kit import tectonic_kits_for_dnas
from ..typology import TypologyPlan
from .facades import emit_volume_tectonics, trait_degradation
from .types import (
    HYBRID_FRAME,
    HYBRID_SCHEMA_VERSION,
    SLOT,
    HybridCompiledScene,
    KitInstance,
    ProfileSweep,
    ShellMesh,
    build_metrics,
    pt_ue,
    ShellBuilder,
    validate_dna,
    validate_volume,
)

def compile_building_into(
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
    validate_dna(dna)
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
        validate_volume(vol)
    trait_deg = trait_degradation(
        building_id, dna, facade_grammar=True,
        string_course=any(v.floors >= 3
                          for v in typology_plan.volumes))
    if trait_deg is not None:
        degradations.append(trait_deg)
    sb = ShellBuilder(f"{building_id}:shell", building_id, dna.id, offset_m)
    plinth_h = max(dna.base_plinth_height_m, extra_plinth_m)
    instances_before = len(instances)

    for vol in typology_plan.volumes:
        emit_volume_tectonics(sb, vol, dna, plinth_h, building_id, offset_m, sweeps, instances, degradations)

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
                        material_slot=SLOT["trim"],
                        location_cm=pt_ue(px, mid_y, zf0, offset_m),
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
                        material_slot=SLOT["trim"],
                        location_cm=pt_ue(mid_x, py, zf0, offset_m),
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


def compile_typology_hybrid(
    typology_plan: TypologyPlan,
    dna: Optional[StyleDNA] = None,
    scene_name: str = "parti_building",
    external_asset_mapping: Optional[dict] = None,
) -> HybridCompiledScene:
    """Compile one TypologyPlan + StyleDNA into a 3-channel HybridCompiledScene.

    Increment 157: ``external_asset_mapping`` (semantic -> UE
    asset path, user-declared) is plumbed to the tectonic kits
    so a declared mapping can actually reach the payload
    through a compile path; ``None`` (default) leaves the
    payload exactly as before, no mapping implied.
    """
    style = dna or PRESETS["plain"]
    validate_dna(style)
    shells: list[ShellMesh] = []
    sweeps: list[ProfileSweep] = []
    instances: list[KitInstance] = []
    degs = list(typology_plan.degradations)

    compile_building_into(
        "bldg_0", typology_plan, style, (0.0, 0.0, 0.0), 0.0,
        shells, sweeps, instances, degs,
    )
    palettes = {style.id: asdict(style.materials)}
    metrics = build_metrics(
        1, len(typology_plan.courtyards), shells, sweeps, instances, [style.id],
    )
    kits, kit_degs = tectonic_kits_for_dnas(
        [style], external_asset_mapping)
    degs.extend(kit_degs)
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
        tectonic_kits=kits,
    )


# Increment 194 (architecture queue P2-1, fourth batch):
# compile_building_into is imported by sibling compiler modules and
# the hybrid_compiler facade, so it carries a public name; the
# underscore spelling remains as an alias.
_compile_building_into = compile_building_into

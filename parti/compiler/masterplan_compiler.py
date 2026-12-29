"""Multi-building MasterplanResult -> HybridCompiledScene v2 compiler."""
from __future__ import annotations

import math
from dataclasses import asdict
from typing import Optional

from ..ir import Degradation
from ..masterplan import MasterplanResult
from ..style import PRESETS, StyleDNA
from ..tectonic_kit import tectonic_kits_for_dnas
from .site_works import _emit_site_works
from .types import (
    HYBRID_FRAME,
    HYBRID_SCHEMA_VERSION,
    HybridCompiledScene,
    KitInstance,
    ProfileSweep,
    ShellMesh,
    _build_metrics,
    _ShellBuilder,
    _validate_dna,
)
from .typology_compiler import _compile_building_into

def compile_masterplan_hybrid(
    masterplan: MasterplanResult,
    style_overrides: Optional[dict[str, StyleDNA]] = None,
    external_asset_mapping: Optional[dict] = None,
) -> HybridCompiledScene:
    """Compile an entire Masterplan (multi-building complex + plazas) into one scene.

    Increment 157: one declared ``external_asset_mapping``
    (semantic -> UE asset path) applies to every kit in the
    scene; per-style mappings are not claimed. ``None``
    (default) leaves the payload exactly as before.
    """
    overrides = style_overrides or {}
    shells: list[ShellMesh] = []
    sweeps: list[ProfileSweep] = []
    instances: list[KitInstance] = []
    palettes: dict[str, dict] = {}
    kit_dnas: list = []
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
        kit_dnas.append(style)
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
    kits, kit_degs = tectonic_kits_for_dnas(
        kit_dnas, external_asset_mapping)
    degs.extend(kit_degs)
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
        tectonic_kits=kits,
    )

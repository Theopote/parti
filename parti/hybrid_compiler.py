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

"""Modular 3-Channel Hybrid Geometry Compiler subpackage (HybridCompiledScene v2)."""
from .compiler.facades import (
    _emit_diagonal_struts,
    _emit_eave_brackets,
    _emit_lattice_screen,
    _emit_loggia_recess,
    _emit_perimeter_gallery,
    _emit_volume_tectonics,
    _flush_lattice_state,
    _lattice_state,
    _trait_degradation,
    _unconsumed_traits,
)
from .compiler.form_compiler import compile_form_recipe_hybrid
from .compiler.masterplan_compiler import compile_masterplan_hybrid
from .compiler.roofs import _WP5_ROOFS, _compile_curved_or_pitched_roof, _compile_wp5_roof
from .compiler.site_works import _emit_site_works
from .compiler.types import (
    HYBRID_FRAME,
    HYBRID_SCHEMA_VERSION,
    HybridCompiledScene,
    HybridCompileMetrics,
    KitInstance,
    ProfileSweep,
    ShellFace,
    ShellMesh,
    _build_metrics,
    _pt_ue,
    _rotate_xy,
    _ShellBuilder,
    _validate_dna,
    _validate_volume,
    _window_kit_tag,
)
from .compiler.typology_compiler import _compile_building_into, compile_typology_hybrid

__all__ = [
    "HYBRID_FRAME",
    "HYBRID_SCHEMA_VERSION",
    "HybridCompileMetrics",
    "HybridCompiledScene",
    "KitInstance",
    "ProfileSweep",
    "ShellFace",
    "ShellMesh",
    "compile_form_recipe_hybrid",
    "compile_masterplan_hybrid",
    "compile_typology_hybrid",
]

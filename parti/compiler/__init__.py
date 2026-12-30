"""Modular 3-Channel Hybrid Geometry Compiler subpackage (HybridCompiledScene v2)."""
from .facades import (
    emit_diagonal_struts,
    emit_eave_brackets,
    emit_lattice_screen,
    emit_loggia_recess,
    emit_perimeter_gallery,
    emit_volume_tectonics,
    flush_lattice_state,
    lattice_state,
    trait_degradation,
    unconsumed_traits,
)
from .form_compiler import compile_form_recipe_hybrid
from .masterplan_compiler import compile_masterplan_hybrid
from .roofs import _WP5_ROOFS, _compile_curved_or_pitched_roof, _compile_wp5_roof
from .site_works import _emit_site_works
from .types import (
    HYBRID_FRAME,
    HYBRID_SCHEMA_VERSION,
    HybridCompiledScene,
    HybridCompileMetrics,
    KitInstance,
    ProfileSweep,
    ShellFace,
    ShellMesh,
    build_metrics,
    pt_ue,
    rotate_xy,
    ShellBuilder,
    validate_dna,
    validate_volume,
    window_kit_tag,
)
from .typology_compiler import _compile_building_into, compile_typology_hybrid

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

"""Modular 3-Channel Hybrid Geometry Compiler subpackage (HybridCompiledScene v2)."""
from .facades import (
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
    _build_metrics,
    _pt_ue,
    _rotate_xy,
    _ShellBuilder,
    _validate_dna,
    _validate_volume,
    _window_kit_tag,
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

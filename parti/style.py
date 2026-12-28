"""Style DNA v1 — style as parametric law, not an asset pile.

Adopted 2026-12-24 from external concept reviews (see
docs/inspiration-ue-agent-studio.md and docs/style-dna.md): a style is
a set of measurable rules across six dimensions — massing/proportion,
tectonics/structure, fenestration, detailing, material/weathering,
lighting — that parameterise the Facade / Material / Massing /
Openings layers against the style-invariant Semantic Skeleton
(parti/skeleton.py). It is deliberately *not* a mesh library and
*not* free text: every field is typed and range-checked, unknown
fields are rejected, units are metres everywhere (the source schema's
cm fields are converted once, at the parser boundary, by name), and
any trait the current engine cannot express is returned as a named
``capability_gap`` degradation instead of being silently dropped or
faked with a texture.

Applying a StyleDNA never moves rooms: plan logic stays invariant
under style translation ("re-tectonizing"). ``translate_style`` runs
the full loop — regenerate openings and massing under the new DNA,
evaluate before/after side by side (no merged grade), and surface
conflicts (eave vs neighbour clearance, ridge vs height limit) as
proposals that are only applied when the caller confirms; an agent
never silently narrows an eave or lowers a storey.

Rejected from the source schema, with reasons in docs/style-dna.md:
bespoke 3D-GenAI ornament nodes (the *anchor* interface is kept as
``ornament_nodes`` — anchor/kind/scale, no prompt, no generation),
reference-image gene extraction as an automated claim (a vision
model may *propose* a DNA document; it enters through the same strict
parser plus capability gaps, and its provenance is the caller's to
state), and silent conflict arbitration.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from .aesthetic_taxonomy import ENTRY_CUE_CATEGORIES
from .ir import (DOCUMENT_SCHEMA_VERSION, BuildingPlan, Degradation,
                 Facade, MaterialPalette, RoomUse)
from .massing import MassingParams, derive_massing
from .openings import (OpeningParams, evaluate_openings,
                       generate_openings)
from .skeleton import derive_skeleton

SYMMETRIES = ("none", "preferred", "axial")
COMPOSITIONS = ("plain", "tripartite", "grid", "free")
ROOF_PREFS = ("any", "flat", "gable", "hip")
CORNER_TREATMENTS = ("plain", "chamfered_pilaster", "wrapped_glass",
                     "solid_pier")
STRUCTURE_EXPOSURES = ("concealed", "expressed_frame", "expressed_grid")
COLUMN_SHAPES = ("none", "circular", "square")
CANTILEVER_STRATEGIES = ("none", "stepped_brackets", "diagonal_struts",
                         "transfer_beam")
SHADING_TYPES = ("none", "vertical_timber_louvers", "horizontal_fins",
                 "deep_reveal", "perforated_screen")
ORNAMENT_ANCHORS = ("roof_ridge_end", "column_capital", "entrance",
                    "corner", "parapet")
ACCENT_TARGETS = ("under_eave", "column_base", "louver_backlit",
                  "entrance", "facade_wash")
EDGES = ("north", "south", "east", "west")
OPENING_SHAPES = ("rectangular", "round_arch", "pointed_arch")

_FIELDS = {
    "id", "name", "symmetry", "composition", "window_ratio_target",
    "window_widths_m", "window_sill_m", "window_height_m", "roof",
    "roof_pitch_deg", "eave_depth_m", "relief_depth_m",
    "ornament_density", "materials", "unsupported_traits", "note",
    # v1 six-dimension fields (all metres, all range-checked)
    "era_reference", "climate_affinity", "symmetry_bias",
    "tripartite_ratio", "emphasis", "corner_treatment",
    "base_plinth_height_m", "structure_exposure", "column_shape",
    "column_radius_ratio", "column_entasis", "roof_curve_concavity",
    "ridge_ornament", "cantilever_strategy", "wwr_by_orientation",
    "opening_aspect_ratio", "opening_shape", "arch_rise_ratio",
    "rhythm_pattern", "loggia_depth_m", "gallery_depth_m",
    "wall_reveal_depth_m", "shading_type", "shading_spacing_m",
    "shading_depth_m", "shading_apply_to_uses", "molding_complexity",
    "cornice_profile_2d", "panel_joint_module_m",
    "panel_joint_groove_m", "ornament_nodes", "material_roughness",
    "weathering_rain_streak", "weathering_moss_height_m",
    "weathering_edge_wear", "lighting_wash_temp_k",
    "lighting_accent_targets",
    # increment 129 (external aesthetic adoption, declaration
    # only: 0 / "" = unset, no default is invented)
    "max_materials", "preferred_entry_cue",
}


@dataclass(frozen=True)
class OrnamentNode:
    """Interface reservation for bespoke ornament at a semantic
    anchor. Parametric backend only: ``kind`` names a future
    parametric component (e.g. "abstracted_dougong"); there is no
    prompt field and no generative-asset path (rejected, see docs)."""
    anchor: str
    kind: str
    scale_m: float


@dataclass(frozen=True)
class StyleDNA:
    """One style as parametric law. Ranges are sanity bounds, not
    taste: they reject nonsense (ratio 3.0, eave -1 m), not opinion."""
    id: str
    name: str
    symmetry: str = "none"            # none | preferred | axial
    composition: str = "plain"        # plain | tripartite | grid | free
    window_ratio_target: float = 0.25  # glazed / facade wall, (0, 0.9]
    window_widths_m: tuple = (0.9, 1.5, 1.8)
    window_sill_m: float = 0.9
    window_height_m: float = 1.5
    roof: str = "any"                 # any | flat | gable | hip
    roof_pitch_deg: float = 30.0      # used when roof is gable/hip
    eave_depth_m: float = 0.0         # desired overhang; engine gap v1
    relief_depth_m: float = 0.0       # facade in/out depth (shadow play)
    ornament_density: float = 0.0     # 0..1, >0 needs ornament backend
    materials: MaterialPalette = field(default_factory=MaterialPalette)
    unsupported_traits: tuple = ()    # named traits engine cannot do yet
    note: str = ""
    # --- v1: meta (descriptive; no generation effect, stated as such)
    era_reference: str = ""
    climate_affinity: tuple = ()
    # --- v1: 1 massing & proportion
    symmetry_bias: float = 0.0        # 0..1 strength of symmetry wish
    tripartite_ratio: tuple = (0.0, 1.0, 0.0)  # base/shaft/crown, sums 1
    emphasis: float = 0.0             # -1 horizontal .. +1 vertical
    corner_treatment: str = "plain"
    base_plinth_height_m: float = 0.0
    # --- v1: 2 tectonics & structure (coordination, not calculation)
    structure_exposure: str = "concealed"
    column_shape: str = "none"
    column_radius_ratio: float = 0.0  # radius / column height
    column_entasis: float = 0.0
    roof_curve_concavity: float = 0.0  # 举折 curve, 0..0.5
    ridge_ornament: bool = False
    cantilever_strategy: str = "none"
    # --- v1: 3 fenestration grammar
    wwr_by_orientation: tuple = ()    # tuple[(edge, ratio)], sorted
    opening_aspect_ratio: float = 0.0  # width/height wish, 0 = unset
    opening_shape: str = "rectangular"  # OPENING_SHAPES
    arch_rise_ratio: float = 0.0      # rise = ratio x width/2; pointed needs > 1
    rhythm_pattern: str = ""          # e.g. "A-B-A-B-A", "" = unset
    loggia_depth_m: float = 0.0       # recessed loggia depth, 0 = none
    gallery_depth_m: float = 0.0      # perimeter gallery depth, 0 = none
    wall_reveal_depth_m: float = 0.0
    shading_type: str = "none"
    shading_spacing_m: float = 0.0
    shading_depth_m: float = 0.0
    shading_apply_to_uses: tuple = ()  # RoomUse values
    # --- v1: 4 detailing & profiles
    molding_complexity: float = 0.0   # 0..1
    cornice_profile_2d: tuple = ()    # tuple[(x_m, y_m)] sweep profile
    panel_joint_module_m: float = 0.0  # 0 = no panel joint logic
    panel_joint_groove_m: float = 0.0
    ornament_nodes: tuple = ()        # tuple[OrnamentNode]
    # --- v1: 5 material & weathering (backend deferred; IR reserved)
    material_roughness: tuple = ()    # tuple[(slot, 0..1)]
    weathering_rain_streak: float = 0.0
    weathering_moss_height_m: float = 0.0
    weathering_edge_wear: float = 0.0
    # --- v1: 6 lighting & atmosphere (backend deferred; IR reserved)
    lighting_wash_temp_k: float = 0.0  # 0 = unset, else 1800..6500
    lighting_accent_targets: tuple = ()
    # --- increment 129: declared aesthetic intent, checked by
    # parti.aesthetic_checks against the compiled scene; style
    # translation does not prune materials or generate the cue,
    # and that limit is named as a capability gap when declared.
    max_materials: int = 0       # 0 = unset, else distinct
    # semantic materials the facade may bind (sanity 1..20)
    preferred_entry_cue: str = ""  # "" = unset, else one of
    # ENTRY_CUE_CATEGORIES (the cues increment 127 can measure)

    def wwr_map(self) -> dict:
        return dict(self.wwr_by_orientation)

    def validate(self) -> list:
        errs = []
        # NaN slips through every range comparison below (all False),
        # so finiteness is checked explicitly, by field name, first.
        _scalars = (
            "window_ratio_target", "window_sill_m", "window_height_m",
            "roof_pitch_deg", "eave_depth_m", "relief_depth_m",
            "ornament_density", "symmetry_bias", "emphasis",
            "base_plinth_height_m", "column_radius_ratio",
            "column_entasis", "roof_curve_concavity",
            "opening_aspect_ratio", "arch_rise_ratio",
            "wall_reveal_depth_m", "loggia_depth_m", "gallery_depth_m",
            "shading_spacing_m",
            "shading_depth_m", "molding_complexity",
            "panel_joint_module_m", "panel_joint_groove_m",
            "weathering_rain_streak", "weathering_moss_height_m",
            "weathering_edge_wear", "lighting_wash_temp_k",
        )
        for _name in _scalars:
            _v = getattr(self, _name)
            if isinstance(_v, bool) or not isinstance(_v, (int, float)) \
                    or not math.isfinite(_v):
                errs.append(f"{_name} must be a finite number, "
                            f"got {_v!r}")
        _seqs = (
            ("window_widths_m", self.window_widths_m),
            ("tripartite_ratio", self.tripartite_ratio),
            ("wwr_by_orientation",
             tuple(r for _e, r in self.wwr_by_orientation)),
            ("cornice_profile_2d",
             tuple(c for _p in self.cornice_profile_2d for c in _p)),
            ("ornament_nodes.scale_m",
             tuple(n.scale_m for n in self.ornament_nodes)),
            ("material_roughness",
             tuple(r for _s, r in self.material_roughness)),
        )
        for _name, _vals in _seqs:
            for _v in _vals:
                if isinstance(_v, bool) \
                        or not isinstance(_v, (int, float)) \
                        or not math.isfinite(_v):
                    errs.append(f"{_name} must contain only finite "
                                f"numbers, got {_v!r}")
                    break
        if not self.id or not self.id.replace("_", "").isalnum():
            errs.append(f"style id {self.id!r} must be a slug")
        if self.symmetry not in SYMMETRIES:
            errs.append(f"symmetry must be one of {SYMMETRIES}")
        if self.composition not in COMPOSITIONS:
            errs.append(f"composition must be one of {COMPOSITIONS}")
        if self.roof not in ROOF_PREFS:
            errs.append(f"roof must be one of {ROOF_PREFS}")
        if not 0 < self.window_ratio_target <= 0.9:
            errs.append("window_ratio_target must lie in (0, 0.9]")
        if not self.window_widths_m or any(
                w <= 0 for w in self.window_widths_m):
            errs.append("window_widths_m must be positive widths")
        if self.window_sill_m < 0 or self.window_height_m <= 0:
            errs.append("window sill/height must be >= 0 / > 0")
        if self.roof in ("gable", "hip") and not (
                5.0 <= self.roof_pitch_deg <= 60.0):
            errs.append("roof_pitch_deg must lie in [5, 60] for pitched")
        if self.eave_depth_m < 0 or self.relief_depth_m < 0:
            errs.append("eave/relief depth must be >= 0")
        if not 0.0 <= self.ornament_density <= 1.0:
            errs.append("ornament_density must lie in [0, 1]")
        # v1 ranges
        if not 0.0 <= self.symmetry_bias <= 1.0:
            errs.append("symmetry_bias must lie in [0, 1]")
        tr = self.tripartite_ratio
        if len(tr) != 3 or any(v < 0 for v in tr) \
                or abs(sum(tr) - 1.0) > 1e-6:
            errs.append("tripartite_ratio must be 3 non-negative "
                        "parts summing to 1")
        if not -1.0 <= self.emphasis <= 1.0:
            errs.append("emphasis must lie in [-1, 1] "
                        "(-1 horizontal, +1 vertical)")
        if self.corner_treatment not in CORNER_TREATMENTS:
            errs.append(f"corner_treatment must be one of "
                        f"{CORNER_TREATMENTS}")
        if not 0.0 <= self.base_plinth_height_m <= 3.0:
            errs.append("base_plinth_height_m must lie in [0, 3]")
        if self.structure_exposure not in STRUCTURE_EXPOSURES:
            errs.append(f"structure_exposure must be one of "
                        f"{STRUCTURE_EXPOSURES}")
        if self.column_shape not in COLUMN_SHAPES:
            errs.append(f"column_shape must be one of {COLUMN_SHAPES}")
        if not 0.0 <= self.column_radius_ratio <= 0.2:
            errs.append("column_radius_ratio must lie in [0, 0.2]")
        if not 0.0 <= self.column_entasis <= 0.1:
            errs.append("column_entasis must lie in [0, 0.1]")
        if not 0.0 <= self.roof_curve_concavity <= 0.5:
            errs.append("roof_curve_concavity must lie in [0, 0.5]")
        if self.cantilever_strategy not in CANTILEVER_STRATEGIES:
            errs.append(f"cantilever_strategy must be one of "
                        f"{CANTILEVER_STRATEGIES}")
        seen_edges = set()
        for edge, ratio in self.wwr_by_orientation:
            if edge not in EDGES:
                errs.append(f"wwr_by_orientation: bad edge {edge!r}")
            if edge in seen_edges:
                errs.append(f"wwr_by_orientation: duplicate {edge!r}")
            seen_edges.add(edge)
            if not 0.0 <= ratio <= 0.9:
                errs.append(f"wwr_by_orientation[{edge!r}] must lie "
                            "in [0, 0.9]")
        if self.opening_aspect_ratio < 0:
            errs.append("opening_aspect_ratio must be >= 0 (0 = unset)")
        if self.opening_shape not in OPENING_SHAPES:
            errs.append(f"opening_shape must be one of "
                        f"{OPENING_SHAPES}")
        if not 0.0 <= self.arch_rise_ratio <= 2.0:
            errs.append("arch_rise_ratio must lie in [0, 2]")
        if self.opening_shape == "rectangular" \
                and self.arch_rise_ratio > 0:
            errs.append("opening_shape 'rectangular' conflicts "
                        "with arch_rise_ratio > 0; declare "
                        "round_arch/pointed_arch or set ratio 0")
        if self.opening_shape in ("round_arch", "pointed_arch") \
                and self.arch_rise_ratio <= 0:
            errs.append(f"opening_shape {self.opening_shape!r} "
                        "needs arch_rise_ratio > 0")
        if self.opening_shape == "pointed_arch" \
                and self.arch_rise_ratio <= 1.0:
            errs.append("pointed_arch needs arch_rise_ratio > 1 "
                        "(rise above the semicircle)")
        if self.rhythm_pattern:
            parts = self.rhythm_pattern.split("-")
            if any(len(p) != 1 or not p.isalpha() for p in parts):
                errs.append("rhythm_pattern must be single letters "
                            "joined by '-', e.g. 'A-B-A'")
        if not 0.0 <= self.wall_reveal_depth_m <= 1.0:
            errs.append("wall_reveal_depth_m must lie in [0, 1]")
        if not 0.0 <= self.loggia_depth_m <= 3.0:
            errs.append("loggia_depth_m must lie in [0, 3]")
        if not 0.0 <= self.gallery_depth_m <= 3.0:
            errs.append("gallery_depth_m must lie in [0, 3]")
        if self.shading_type not in SHADING_TYPES:
            errs.append(f"shading_type must be one of {SHADING_TYPES}")
        if self.shading_spacing_m < 0 or self.shading_depth_m < 0:
            errs.append("shading spacing/depth must be >= 0")
        uses = {u.value for u in RoomUse}
        for use in self.shading_apply_to_uses:
            if use not in uses:
                errs.append(f"shading_apply_to_uses: unknown use {use!r}")
        if not 0.0 <= self.molding_complexity <= 1.0:
            errs.append("molding_complexity must lie in [0, 1]")
        if self.cornice_profile_2d:
            pts = self.cornice_profile_2d
            if len(pts) < 2 or any(len(p) != 2 for p in pts) \
                    or any(x < 0 or y < 0 for x, y in pts):
                errs.append("cornice_profile_2d must be >= 2 points "
                            "with non-negative metre coordinates")
            elif any(x > 2.0 or y > 2.0 for x, y in pts):
                # Closed profiles legitimately return in x (the
                # source example ends back at x=0); bound the size
                # instead of forcing monotonicity.
                errs.append("cornice_profile_2d coordinates must lie "
                            "within 2 m (profile, not plan geometry)")
        if self.panel_joint_module_m < 0 \
                or self.panel_joint_groove_m < 0:
            errs.append("panel joint module/groove must be >= 0")
        for node in self.ornament_nodes:
            if node.anchor not in ORNAMENT_ANCHORS:
                errs.append(f"ornament node anchor must be one of "
                            f"{ORNAMENT_ANCHORS}, got {node.anchor!r}")
            if not node.kind or node.scale_m <= 0:
                errs.append("ornament node needs a kind and "
                            "scale_m > 0")
        for slot, rough in self.material_roughness:
            if slot not in ("wall", "roof", "floor", "accent"):
                errs.append(f"material_roughness: bad slot {slot!r}")
            if not 0.0 <= rough <= 1.0:
                errs.append(f"material_roughness[{slot!r}] must lie "
                            "in [0, 1]")
        for name in ("weathering_rain_streak", "weathering_edge_wear"):
            if not 0.0 <= getattr(self, name) <= 1.0:
                errs.append(f"{name} must lie in [0, 1]")
        if not 0.0 <= self.weathering_moss_height_m <= 3.0:
            errs.append("weathering_moss_height_m must lie in [0, 3]")
        if self.lighting_wash_temp_k and not (
                1800 <= self.lighting_wash_temp_k <= 6500):
            errs.append("lighting_wash_temp_k must lie in "
                        "[1800, 6500] (0 = unset)")
        for target in self.lighting_accent_targets:
            if target not in ACCENT_TARGETS:
                errs.append(f"lighting accent target must be one of "
                            f"{ACCENT_TARGETS}, got {target!r}")
        if isinstance(self.max_materials, bool) \
                or not isinstance(self.max_materials, int) \
                or not 0 <= self.max_materials <= 20:
            errs.append("max_materials must be an integer in "
                        "[0, 20] (0 = unset; the bound is a "
                        f"sanity limit, not taste), got "
                        f"{self.max_materials!r}")
        if self.preferred_entry_cue \
                and self.preferred_entry_cue \
                not in ENTRY_CUE_CATEGORIES:
            errs.append("preferred_entry_cue must be '' (unset) "
                        "or one of the measurable cue categories "
                        f"{ENTRY_CUE_CATEGORIES}, got "
                        f"{self.preferred_entry_cue!r}")
        return errs


def _nested_to_flat(data: dict, errs: list) -> dict:
    """Map the source concept's six-dimension nested schema onto the
    flat v1 fields. Unit conversion happens here and only here:
    *_cm fields become metres; east_west expands to east+west;
    bespoke_genai_nodes prompts are rejected by name (anchor kept
    only via ornament_nodes with a parametric kind)."""
    flat = {}
    meta = data.get("meta") or {}
    if "name" in meta:
        flat["name"] = meta["name"]
    if "era_reference" in meta:
        flat["era_reference"] = meta["era_reference"]
    if "climate_affinity" in meta:
        flat["climate_affinity"] = meta["climate_affinity"]
    if "style_id" in data:
        flat["id"] = data["style_id"]
    d1 = data.get("1_massing_and_proportion") or {}
    if "symmetry_bias" in d1:
        flat["symmetry_bias"] = d1["symmetry_bias"]
        flat["symmetry"] = "axial" if d1["symmetry_bias"] >= 0.8 \
            else "preferred" if d1["symmetry_bias"] >= 0.4 else "none"
    if "tripartite_ratio" in d1:
        t = d1["tripartite_ratio"]
        flat["tripartite_ratio"] = [t.get("base", 0), t.get("shaft", 0),
                                    t.get("crown", 0)]
        flat["composition"] = "tripartite"
    if "vertical_vs_horizontal_emphasis" in d1:
        flat["emphasis"] = d1["vertical_vs_horizontal_emphasis"]
    if "corner_treatment" in d1:
        flat["corner_treatment"] = d1["corner_treatment"]
    if "base_plinth_height_m" in d1:
        flat["base_plinth_height_m"] = d1["base_plinth_height_m"]
    d2 = data.get("2_tectonics_and_structure") or {}
    if "structure_exposure" in d2:
        flat["structure_exposure"] = d2["structure_exposure"]
    col = d2.get("column_profile") or {}
    if "shape" in col:
        flat["column_shape"] = col["shape"]
    if "radius_ratio_to_height" in col:
        flat["column_radius_ratio"] = col["radius_ratio_to_height"]
    if "entasis" in col:
        flat["column_entasis"] = col["entasis"]
    roof = d2.get("roof_grammar") or {}
    roof_map = {"flat_parapet": "flat", "hip_and_gable_curved": "hip",
                "pitched_pediment": "gable", "gable": "gable",
                "hip": "hip", "flat": "flat"}
    if "type" in roof:
        if roof["type"] not in roof_map:
            errs.append(f"roof_grammar.type {roof['type']!r} has no "
                        "engine roof form; name it in "
                        "unsupported_traits instead")
        else:
            flat["roof"] = roof_map[roof["type"]]
    if "pitch_deg" in roof:
        flat["roof_pitch_deg"] = roof["pitch_deg"]
    if "eave_overhang_m" in roof:
        flat["eave_depth_m"] = roof["eave_overhang_m"]
    if "curve_concavity" in roof:
        flat["roof_curve_concavity"] = roof["curve_concavity"]
    if "ridge_ornament_slot" in roof:
        flat["ridge_ornament"] = bool(roof["ridge_ornament_slot"])
    if "cantilever_strategy" in d2:
        flat["cantilever_strategy"] = d2["cantilever_strategy"]
    d3 = data.get("3_fenestration_grammar") or {}
    if "wwr_by_orientation" in d3:
        wwr = {}
        for edge, ratio in (d3["wwr_by_orientation"] or {}).items():
            if edge == "east_west":
                wwr["east"] = wwr["west"] = ratio
            else:
                wwr[edge] = ratio
        flat["wwr_by_orientation"] = wwr
        if wwr:
            flat["window_ratio_target"] = round(
                sum(wwr.values()) / len(wwr), 4)
    shape = d3.get("opening_shape") or {}
    if "type" in shape:
        type_map = {"rectangular": "rectangular",
                    "round_arch": "round_arch", "arched": "round_arch",
                    "pointed_arch": "pointed_arch",
                    "pointed": "pointed_arch"}
        if shape["type"] not in type_map:
            errs.append(f"opening_shape.type {shape['type']!r} "
                        f"has no engine opening shape; use one of "
                        f"{sorted(type_map)}")
        else:
            flat["opening_shape"] = type_map[shape["type"]]
    if "aspect_ratio_wh" in shape:
        flat["opening_aspect_ratio"] = shape["aspect_ratio_wh"]
    if "arch_rise_ratio" in shape:
        flat["arch_rise_ratio"] = shape["arch_rise_ratio"]
    if "rhythm_pattern" in d3:
        flat["rhythm_pattern"] = d3["rhythm_pattern"]
    if "wall_reveal_depth_cm" in d3:
        flat["wall_reveal_depth_m"] = d3["wall_reveal_depth_cm"] / 100.0
    shading = d3.get("shading_system") or {}
    if "type" in shading:
        flat["shading_type"] = shading["type"]
    if "spacing_cm" in shading:
        flat["shading_spacing_m"] = shading["spacing_cm"] / 100.0
    if "depth_cm" in shading:
        flat["shading_depth_m"] = shading["depth_cm"] / 100.0
    if "apply_to_functions" in shading:
        flat["shading_apply_to_uses"] = shading["apply_to_functions"]
    d4 = data.get("4_detailing_and_profiles") or {}
    if "molding_complexity" in d4:
        flat["molding_complexity"] = d4["molding_complexity"]
    if "cornice_profile_2d" in d4:
        flat["cornice_profile_2d"] = d4["cornice_profile_2d"]
    joint = d4.get("panel_joint_logic") or {}
    if joint.get("enabled"):
        flat["panel_joint_module_m"] = joint.get("module_m", 0)
        flat["panel_joint_groove_m"] = \
            joint.get("groove_width_cm", 0) / 100.0
    for node in d4.get("bespoke_genai_nodes") or []:
        errs.append(
            "bespoke_genai_nodes are rejected (no generative-asset "
            f"path); anchor {node.get('anchor')!r} may be declared "
            "as ornament_nodes with a parametric kind instead")
    d5 = data.get("5_material_and_weathering") or {}
    palette = d5.get("palette") or {}
    slot_map = {"primary_wall": "wall", "roof_surface": "roof",
                "structure_trim": "accent", "base_plinth": None}
    materials, roughness = {}, {}
    for key, entry in palette.items():
        slot = slot_map.get(key, key)
        if slot is None:
            continue  # plinth material: no slot yet, named in docs
        if isinstance(entry, dict):
            if "semantic" in entry:
                materials[slot] = entry["semantic"]
            if "roughness" in entry:
                roughness[slot] = entry["roughness"]
    if materials:
        flat["materials"] = materials
    if roughness:
        flat["material_roughness"] = roughness
    weather = d5.get("weathering_rules") or {}
    if "rain_streak_intensity" in weather:
        flat["weathering_rain_streak"] = weather["rain_streak_intensity"]
    if "ground_moss_height_m" in weather:
        flat["weathering_moss_height_m"] = weather["ground_moss_height_m"]
    if "edge_wear_factor" in weather:
        flat["weathering_edge_wear"] = weather["edge_wear_factor"]
    d6 = data.get("6_lighting_and_atmosphere") or {}
    if "exterior_wash_temp_k" in d6:
        flat["lighting_wash_temp_k"] = d6["exterior_wash_temp_k"]
    if "accent_targets" in d6:
        flat["lighting_accent_targets"] = d6["accent_targets"]
    # Increment 129 declarations ride the material/lighting
    # dimensions in nested form; flat form takes them directly.
    if "max_materials" in d5:
        flat["max_materials"] = d5["max_materials"]
    if "preferred_entry_cue" in d6:
        flat["preferred_entry_cue"] = d6["preferred_entry_cue"]
    return flat


def parse_style_dna(data: dict) -> StyleDNA:
    """Strict dict -> StyleDNA, flat v1 or nested six-dimension form.

    Unknown fields and bad values are all collected and raised
    together; nothing is guessed or kept loose (same discipline as
    the LLM program parser)."""
    if not isinstance(data, dict):
        raise ValueError("style DNA must be a JSON object")
    errs = []
    # Serialised documents carry schema_version (presets/*.json,
    # schemas/); absent is pre-freeze input, unknown is rejected
    # by name rather than guessed at.
    version = data.get("schema_version")
    if version is not None and version != DOCUMENT_SCHEMA_VERSION:
        errs.append(f"unknown schema_version {version!r}; this "
                    f"parser speaks {DOCUMENT_SCHEMA_VERSION!r}")
    data = {k: v for k, v in data.items() if k != "schema_version"}
    if any(k[0].isdigit() for k in data) or "style_id" in data:
        data = _nested_to_flat(data, errs)
    errs += [f"unknown field {k!r}" for k in data if k not in _FIELDS]
    kw = {k: v for k, v in data.items() if k in _FIELDS}
    if "materials" in kw:
        m = kw["materials"]
        if not isinstance(m, dict):
            errs.append("materials must be an object")
            kw.pop("materials")
        else:
            allowed = {"wall", "roof", "floor", "accent"}
            errs += [f"unknown material field {k!r}"
                     for k in m if k not in allowed]
            kw["materials"] = MaterialPalette(
                **{k: v for k, v in m.items() if k in allowed})
    for key in ("window_widths_m", "unsupported_traits",
                "climate_affinity", "shading_apply_to_uses",
                "lighting_accent_targets", "tripartite_ratio"):
        if key in kw:
            if not isinstance(kw[key], (list, tuple)):
                errs.append(f"{key} must be a list")
                kw.pop(key)
            else:
                kw[key] = tuple(kw[key])
    for key in ("wwr_by_orientation", "material_roughness"):
        if key in kw:
            if not isinstance(kw[key], dict):
                errs.append(f"{key} must be an object")
                kw.pop(key)
            else:
                kw[key] = tuple(sorted(kw[key].items()))
    if "cornice_profile_2d" in kw:
        pts = kw["cornice_profile_2d"]
        if not isinstance(pts, (list, tuple)):
            errs.append("cornice_profile_2d must be a list of points")
            kw.pop("cornice_profile_2d")
        else:
            kw["cornice_profile_2d"] = tuple(tuple(p) for p in pts)
    if "ornament_nodes" in kw:
        nodes = []
        for node in kw["ornament_nodes"] or []:
            if not isinstance(node, dict) \
                    or set(node) - {"anchor", "kind", "scale_m"}:
                errs.append("ornament_nodes entries take only "
                            "anchor/kind/scale_m (no prompt field)")
                continue
            nodes.append(OrnamentNode(
                anchor=node.get("anchor", ""), kind=node.get("kind", ""),
                scale_m=node.get("scale_m", 0)))
        kw["ornament_nodes"] = tuple(nodes)
    for req in ("id", "name"):
        if req not in kw:
            errs.append(f"missing required field {req!r}")
    if errs:
        raise ValueError("invalid style DNA: " + "; ".join(errs))
    dna = StyleDNA(**kw)
    errs = dna.validate()
    if errs:
        raise ValueError("invalid style DNA: " + "; ".join(errs))
    return dna


# Presets are starting laws to argue with, not quality claims. Traits
# the engine cannot express are listed, so applying a preset reports
# exactly which part of the style is missing today. v1 values for
# ando/neo_chinese/classical follow the source concept's three-style
# comparison table where it gives numbers.
PRESETS = {
    "plain": StyleDNA(id="plain", name="Plain (engine default)"),
    "classical": StyleDNA(
        id="classical", name="Classical tripartite",
        symmetry="axial", symmetry_bias=0.9, composition="tripartite",
        tripartite_ratio=(0.20, 0.65, 0.15), emphasis=0.4,
        base_plinth_height_m=0.6,
        window_ratio_target=0.22, window_widths_m=(0.9, 1.2),
        window_sill_m=1.0, window_height_m=1.8,
        opening_shape="round_arch", arch_rise_ratio=0.5,
        wall_reveal_depth_m=0.25,
        rhythm_pattern="A-B-A-B-A",
        roof="hip", roof_pitch_deg=30.0, eave_depth_m=0.6,
        relief_depth_m=0.15, ornament_density=0.6,
        molding_complexity=0.7,
        cornice_profile_2d=((0, 0), (0.2, 0), (0.25, 0.1),
                            (0.6, 0.15), (0.6, 0.3), (0, 0.3)),
        materials=MaterialPalette(wall="limestone", roof="slate_grey",
                                  floor="oak", accent="bronze"),
        ornament_nodes=(OrnamentNode("column_capital",
                                     "volute_capital", 0.6),),
        unsupported_traits=("column orders",
                            "rusticated base")),
    "ando_concrete": StyleDNA(
        id="ando_concrete", name="Minimal exposed concrete",
        symmetry="preferred", symmetry_bias=0.5, composition="grid",
        tripartite_ratio=(0.0, 1.0, 0.0), emphasis=0.1,
        window_ratio_target=0.18, window_widths_m=(0.6, 1.8),
        window_sill_m=0.0, window_height_m=2.4,
        opening_aspect_ratio=0.2, wall_reveal_depth_m=0.5,
        panel_joint_module_m=1.8, panel_joint_groove_m=0.01,
        roof="flat", eave_depth_m=0.0, relief_depth_m=0.3,
        ornament_density=0.0,
        materials=MaterialPalette(wall="exposed_concrete",
                                  roof="exposed_concrete",
                                  floor="polished_concrete",
                                  accent="blackened_steel"),
        unsupported_traits=("formwork tie-hole grid",
                            "frameless glass detail",
                            "geometric motif voids")),
    "neo_chinese": StyleDNA(
        id="neo_chinese", name="Neo-Chinese / Tang-inspired",
        era_reference="Tang Dynasty / Modern Minimalist",
        climate_affinity=("temperate", "subtropical"),
        symmetry="axial", symmetry_bias=0.85, composition="tripartite",
        tripartite_ratio=(0.15, 0.60, 0.25), emphasis=-0.6,
        corner_treatment="chamfered_pilaster",
        base_plinth_height_m=0.9,
        structure_exposure="expressed_frame", column_shape="circular",
        column_radius_ratio=0.045, column_entasis=0.02,
        cantilever_strategy="stepped_brackets",
        gallery_depth_m=1.8,
        window_ratio_target=0.28, window_widths_m=(0.9, 1.5),
        window_sill_m=0.9, window_height_m=1.5,
        wwr_by_orientation=(("east", 0.30), ("north", 0.22),
                            ("south", 0.48), ("west", 0.30)),
        opening_aspect_ratio=0.75, rhythm_pattern="A-B-A-B-A",
        wall_reveal_depth_m=0.35,
        shading_type="vertical_timber_louvers",
        shading_spacing_m=0.18, shading_depth_m=0.12,
        shading_apply_to_uses=("corridor", "living", "office"),
        molding_complexity=0.35,
        cornice_profile_2d=((0, 0), (0.2, 0), (0.25, 0.1),
                            (0.6, 0.15), (0.6, 0.3), (0, 0.3)),
        panel_joint_module_m=1.2, panel_joint_groove_m=0.015,
        ornament_nodes=(
            OrnamentNode("roof_ridge_end", "abstracted_chiwen", 0.8),
            OrnamentNode("column_capital", "abstracted_dougong", 0.6)),
        material_roughness=(("accent", 0.65), ("roof", 0.70),
                            ("wall", 0.85)),
        weathering_rain_streak=0.4, weathering_moss_height_m=0.6,
        weathering_edge_wear=0.25,
        lighting_wash_temp_k=2700,
        lighting_accent_targets=("under_eave", "column_base",
                                 "louver_backlit"),
        roof="hip", roof_pitch_deg=26.0, roof_curve_concavity=0.18,
        ridge_ornament=True, eave_depth_m=1.8,
        relief_depth_m=0.2, ornament_density=0.4,
        materials=MaterialPalette(wall="white_lime_plaster",
                                  roof="matte_grey_clay_tile",
                                  floor="dark_timber",
                                  accent="charred_cedar_wood"),
        # Increment 75: lattice screens are emitted slats now;
        # only the ridge curvature stays unsupported.
        unsupported_traits=("roof ridge curvature (举折)",)),
    "high_tech": StyleDNA(
        id="high_tech", name="High-tech exposed structure",
        symmetry="none", composition="free", emphasis=0.6,
        structure_exposure="expressed_grid",
        cantilever_strategy="diagonal_struts",
        window_ratio_target=0.55, window_widths_m=(1.5, 1.8),
        window_sill_m=0.3, window_height_m=2.1,
        # Increment 52 fills the holes gene station 7 named.
        # Orientation split keeps the 0.55 mean: west lowest
        # (low sun glare/heat), north highest (diffuse light
        # only), south/east between. Starting law, not a
        # climate simulation result.
        wwr_by_orientation=(("east", 0.55), ("north", 0.65),
                            ("south", 0.60), ("west", 0.40)),
        # Horizontal fins: the environmental-skin gene's low-
        # tech branch. Depth/spacing 0.45 m is a magnitude for
        # south-sun cut-off at office scale, not a sized
        # shading calculation; emitted as flat fin slats since
        # increment 75, porosity reported not simulated.
        shading_type="horizontal_fins", shading_spacing_m=0.45,
        shading_depth_m=0.45,
        shading_apply_to_uses=("cafe_seating", "living", "office"),
        # Curtain-wall module 1.5 m matches the preset's own
        # window widths (1.5/1.8 m) and common unitised-panel
        # magnitude; groove 0.02 m is a shadow-gap magnitude.
        panel_joint_module_m=1.5, panel_joint_groove_m=0.02,
        roof="flat", relief_depth_m=0.45, ornament_density=0.2,
        materials=MaterialPalette(wall="glass_curtain",
                                  roof="standing_seam_grey",
                                  floor="polished_concrete",
                                  accent="painted_steel"),
        unsupported_traits=("exposed trusses / tie rods",
                            "services as facade composition",
                            "signage mount points")),
    "nordic_timber": StyleDNA(
        id="nordic_timber", name="Nordic timber house",
        symmetry="preferred", symmetry_bias=0.4, composition="plain",
        emphasis=-0.2,
        window_ratio_target=0.30, window_widths_m=(0.9, 1.5, 1.8),
        window_sill_m=0.6, window_height_m=1.8,
        # Increment 52 fills the holes gene station 6 named.
        # Low-sun split, mean 0.2875 near the 0.30 target:
        # south harvests winter sun, north stays small for
        # diffuse light and heat loss. Starting law for
        # Swedish-mid-latitude magnitude, not a simulation.
        wwr_by_orientation=(("east", 0.28), ("north", 0.15),
                            ("south", 0.42), ("west", 0.30)),
        # Raised stone plinth 0.45 m: above splash/snow line
        # magnitude (between kyoto_machiya 0.35 and classical
        # 0.6 in this preset set); massing has no plinth
        # geometry yet, so it still reports as a gap.
        base_plinth_height_m=0.45,
        roof="gable", roof_pitch_deg=38.0, eave_depth_m=0.45,
        relief_depth_m=0.05, ornament_density=0.05,
        materials=MaterialPalette(wall="timber_cladding",
                                  roof="standing_seam_grey",
                                  floor="pine", accent="blackened_steel"),
        unsupported_traits=("vertical board rhythm",)),
    "mediterranean_villa": StyleDNA(
        id="mediterranean_villa", name="Mediterranean / Tuscan courtyard villa",
        era_reference="Vernacular Mediterranean",
        climate_affinity=("mediterranean", "arid"),
        symmetry="preferred", symmetry_bias=0.55, composition="tripartite",
        tripartite_ratio=(0.18, 0.67, 0.15), emphasis=-0.3,
        corner_treatment="solid_pier",
        base_plinth_height_m=0.45,
        structure_exposure="concealed",
        window_ratio_target=0.22, window_widths_m=(0.9, 1.2, 1.5),
        window_sill_m=0.9, window_height_m=1.6,
        wwr_by_orientation=(("east", 0.20), ("north", 0.18),
                            ("south", 0.30), ("west", 0.16)),
        opening_shape="round_arch", arch_rise_ratio=0.45,
        loggia_depth_m=1.8,
        wall_reveal_depth_m=0.35,
        shading_type="deep_reveal", shading_depth_m=0.35,
        molding_complexity=0.45,
        cornice_profile_2d=((0, 0), (0.15, 0), (0.22, 0.08),
                            (0.45, 0.14), (0.45, 0.24), (0, 0.24)),
        roof="hip", roof_pitch_deg=20.0, eave_depth_m=0.75,
        relief_depth_m=0.25, ornament_density=0.25,
        weathering_rain_streak=0.2, weathering_edge_wear=0.35,
        lighting_wash_temp_k=2700,
        lighting_accent_targets=("entrance", "under_eave"),
        materials=MaterialPalette(wall="warm_stucco",
                                  roof="terracotta_tile",
                                  floor="travertine",
                                  accent="aged_timber"),
        unsupported_traits=("wrought iron juliet balconies",)),
    # WP-8 first new tradition (increment 69): hot-arid
    # courtyard logic reusing landed geometry -- pointed arch
    # (67), recessed loggia as iwan/riwaq approximation (68),
    # perforated_screen declared for mashrabiya and emitted as
    # a flat slat grid since increment 75. Dome,
    # pishtaq, girih and muqarnas stay unsupported_traits.
    "islamic_courtyard": StyleDNA(
        id="islamic_courtyard",
        name="Islamic courtyard / sahn, iwan, mashrabiya",
        era_reference="Vernacular Islamic (Arab/Persian)",
        climate_affinity=("arid", "mediterranean"),
        symmetry="preferred", symmetry_bias=0.7,
        composition="plain", emphasis=0.2,
        corner_treatment="solid_pier",
        base_plinth_height_m=0.3,
        structure_exposure="concealed",
        window_ratio_target=0.16, window_widths_m=(0.6, 0.9, 1.2),
        window_sill_m=1.0, window_height_m=1.5,
        wwr_by_orientation=(("east", 0.14), ("north", 0.18),
                            ("south", 0.22), ("west", 0.10)),
        opening_shape="pointed_arch", arch_rise_ratio=1.25,
        opening_aspect_ratio=0.6,
        loggia_depth_m=2.4,
        wall_reveal_depth_m=0.45,
        shading_type="perforated_screen",
        shading_spacing_m=0.08, shading_depth_m=0.12,
        molding_complexity=0.55,
        cornice_profile_2d=((0, 0), (0.18, 0), (0.18, 0.12),
                            (0.30, 0.12), (0.30, 0.30), (0, 0.30)),
        roof="flat",
        relief_depth_m=0.3, ornament_density=0.6,
        weathering_rain_streak=0.1, weathering_edge_wear=0.3,
        lighting_wash_temp_k=2700,
        lighting_accent_targets=("entrance", "facade_wash"),
        materials=MaterialPalette(
            wall="lime_plaster_sandstone",
            roof="flat_terrace_lime",
            floor="stone_tile",
            accent="turquoise_glazed_tile"),
        unsupported_traits=("dome on squinches",
                            "pishtaq portal frame",
                            "girih geometric tilework",
                            "muqarnas vaulting")),
    # WP-8 second new tradition (increment 70): stone bay
    # system reusing landed geometry -- pointed arch (67),
    # steep gable roof, rhythm bays (64). Flying buttresses,
    # ribbed vault and spire/pinnacles stay unsupported_traits;
    # tracery is declared by density only, no stone-bar geometry.
    "gothic_stone": StyleDNA(
        id="gothic_stone",
        name="Gothic stone / pointed arch, lancet, steep roof",
        era_reference="High Gothic (12th-14th c. northern Europe)",
        climate_affinity=("temperate", "cold"),
        symmetry="axial", symmetry_bias=0.85,
        composition="plain", emphasis=0.9,
        corner_treatment="solid_pier",
        base_plinth_height_m=0.6,
        structure_exposure="concealed",
        window_ratio_target=0.28, window_widths_m=(0.6, 0.9),
        window_sill_m=0.9, window_height_m=2.4,
        wwr_by_orientation=(("east", 0.30), ("north", 0.22),
                            ("south", 0.32), ("west", 0.28)),
        opening_shape="pointed_arch", arch_rise_ratio=1.6,
        opening_aspect_ratio=0.35,
        rhythm_pattern="A-B-A-B-A",
        wall_reveal_depth_m=0.5,
        shading_type="deep_reveal", shading_depth_m=0.5,
        molding_complexity=0.7,
        cornice_profile_2d=((0, 0), (0.15, 0), (0.15, 0.12),
                            (0.35, 0.2), (0.35, 0.4), (0, 0.4)),
        roof="gable", roof_pitch_deg=55.0, eave_depth_m=0.3,
        relief_depth_m=0.35, ornament_density=0.65,
        weathering_rain_streak=0.35, weathering_edge_wear=0.4,
        weathering_moss_height_m=0.3,
        lighting_wash_temp_k=3000,
        lighting_accent_targets=("entrance", "facade_wash"),
        materials=MaterialPalette(
            wall="ashlar_limestone",
            roof="slate_shingle",
            floor="stone_tile",
            accent="lead_came_glass"),
        unsupported_traits=("flying buttresses",
                            "ribbed stone vault",
                            "spire and pinnacles")),
    # WP-8 third new tradition (increment 71): hot-humid
    # stilt-house section reusing landed parameters -- raised
    # floor height via base_plinth (solid plinth, open post
    # undercroft NOT emitted and named in the genes), deep eave
    # 1.8 m (volume path emits gallery/brackets), timber
    # louvers per window. Kerawang lattice, tiered roof layers
    # and carved finials stay unsupported_traits.
    "southeast_asian_tropical": StyleDNA(
        id="southeast_asian_tropical",
        name="Southeast Asian tropical / stilt house, deep eave",
        era_reference="Vernacular Malay/Thai/Indonesian stilt house",
        climate_affinity=("tropical", "humid"),
        symmetry="preferred", symmetry_bias=0.4,
        composition="plain", emphasis=-0.4,
        corner_treatment="plain",
        base_plinth_height_m=1.8,
        structure_exposure="expressed_frame",
        column_shape="square", column_radius_ratio=0.045,
        window_ratio_target=0.36,
        window_widths_m=(0.9, 1.2, 1.8),
        window_sill_m=0.45, window_height_m=1.9,
        wwr_by_orientation=(("east", 0.38), ("north", 0.34),
                            ("south", 0.42), ("west", 0.30)),
        opening_aspect_ratio=0.7,
        rhythm_pattern="A-B-A-B",
        wall_reveal_depth_m=0.12,
        shading_type="vertical_timber_louvers",
        shading_spacing_m=0.15, shading_depth_m=0.08,
        gallery_depth_m=1.8,
        shading_apply_to_uses=("living", "corridor", "entry"),
        molding_complexity=0.35,
        cornice_profile_2d=((0, 0), (0.3, 0), (0.3, 0.1),
                            (0, 0.1)),
        roof="hip", roof_pitch_deg=42.0, eave_depth_m=1.8,
        relief_depth_m=0.15, ornament_density=0.35,
        weathering_rain_streak=0.45,
        weathering_moss_height_m=0.6,
        weathering_edge_wear=0.3,
        lighting_wash_temp_k=2700,
        lighting_accent_targets=("under_eave", "entrance"),
        materials=MaterialPalette(
            wall="timber_board",
            roof="thatch_atap",
            floor="timber_plank",
            accent="dark_hardwood"),
        unsupported_traits=("multi-tier stacked roof layers",
                            "kerawang ventilation lattice",
                            "carved gable finials")),
    # WP-8 fourth new tradition (increment 72): 1920s-30s
    # setback tower reusing landed parameters -- tripartite
    # base/shaft/crown, vertical emphasis 0.9, narrow tall
    # windows in deep reveals, stepped cornice profile, warm
    # facade wash. Per-floor setback massing is NOT driven by
    # this preset (no StyleDNA setback parameter; named in the
    # genes), and sunburst bands, stepped crown silhouette and
    # grille/relief craft stay unsupported_traits.
    "art_deco_tower": StyleDNA(
        id="art_deco_tower",
        name="Art Deco tower / setback, vertical piers",
        era_reference="1920s-1930s Art Deco skyscraper",
        climate_affinity=("temperate", "continental"),
        symmetry="axial", symmetry_bias=0.8,
        composition="tripartite",
        tripartite_ratio=(0.15, 0.70, 0.15), emphasis=0.9,
        corner_treatment="solid_pier",
        base_plinth_height_m=1.2,
        structure_exposure="concealed",
        column_shape="square", column_radius_ratio=0.05,
        window_ratio_target=0.30,
        window_widths_m=(0.75, 0.9, 1.2),
        window_sill_m=0.9, window_height_m=2.1,
        wwr_by_orientation=(("east", 0.30), ("north", 0.28),
                            ("south", 0.34), ("west", 0.28)),
        opening_aspect_ratio=0.4,
        rhythm_pattern="A-B-A-B-A",
        wall_reveal_depth_m=0.35,
        shading_type="deep_reveal", shading_depth_m=0.35,
        molding_complexity=0.65,
        cornice_profile_2d=((0, 0), (0.15, 0), (0.15, 0.15),
                            (0.3, 0.15), (0.3, 0.3),
                            (0.45, 0.3), (0.45, 0.45),
                            (0, 0.45)),
        panel_joint_module_m=1.2, panel_joint_groove_m=0.01,
        ornament_nodes=(OrnamentNode("entrance",
                                     "stepped_portal", 3.0),),
        roof="flat", relief_depth_m=0.3,
        ornament_density=0.55,
        material_roughness=(("accent", 0.3), ("wall", 0.55)),
        weathering_rain_streak=0.25, weathering_edge_wear=0.25,
        lighting_wash_temp_k=3000,
        lighting_accent_targets=("entrance", "facade_wash"),
        materials=MaterialPalette(
            wall="limestone_and_brick",
            roof="flat_terrace_metal",
            floor="terrazzo_marble",
            accent="bronze_and_nickel"),
        unsupported_traits=("sunburst and chevron ornament bands",
                            "stepped crown and spire silhouette",
                            "metal grille lobby and relief "
                            "sculpture")),
    # WP-8 fifth and last new tradition (increment 73): 1950s-70s
    # social-housing/civic megastructure reusing landed
    # parameters -- grid composition of repeated units, horizontal
    # emphasis -0.7, deep 0.6 m recessed openings at low WWR
    # ~0.22, deep relief, heavy rain-streak weathering, zero
    # ornament. Distinct from ando_concrete (smooth fair-faced
    # concrete, minimalist contemplation): rough board-formed
    # beton brut at collective scale. Cantilever strategy stays
    # "none" on purpose -- megastructure cantilever/transfer
    # structure, external service cores/streets in the sky and
    # board-formed texture stay unsupported_traits, not faked.
    "brutalist_monolith": StyleDNA(
        id="brutalist_monolith",
        name="Brutalist monolith / beton brut megastructure",
        era_reference="1950s-1970s Brutalism / social housing",
        climate_affinity=("temperate", "continental"),
        symmetry="preferred", symmetry_bias=0.4,
        composition="grid", emphasis=-0.7,
        corner_treatment="solid_pier",
        base_plinth_height_m=1.5,
        structure_exposure="expressed_grid",
        column_shape="square", column_radius_ratio=0.08,
        window_ratio_target=0.22,
        window_widths_m=(0.9, 1.2, 1.5),
        window_sill_m=0.9, window_height_m=1.5,
        wwr_by_orientation=(("east", 0.22), ("north", 0.18),
                            ("south", 0.26), ("west", 0.22)),
        opening_aspect_ratio=0.8,
        rhythm_pattern="A-A-B-A-A",
        wall_reveal_depth_m=0.6,
        shading_type="deep_reveal", shading_depth_m=0.6,
        molding_complexity=0.1,
        panel_joint_module_m=2.4, panel_joint_groove_m=0.02,
        roof="flat", relief_depth_m=0.6,
        ornament_density=0.0,
        material_roughness=(("accent", 0.7), ("wall", 0.95)),
        weathering_rain_streak=0.8, weathering_moss_height_m=0.4,
        weathering_edge_wear=0.5,
        materials=MaterialPalette(
            wall="board_formed_concrete",
            roof="board_formed_concrete",
            floor="raw_concrete_screed",
            accent="weathered_steel_and_timber"),
        unsupported_traits=(
            "external sculptural service cores and streets "
            "in the sky",
            "board-formed formwork texture and tie holes",
            "megastructure cantilever and transfer structure")),
    "kyoto_machiya": StyleDNA(
        id="kyoto_machiya", name="Kyoto Machiya / Japanese timber",
        era_reference="Edo / Contemporary Japanese",
        climate_affinity=("temperate", "humid"),
        symmetry="none", symmetry_bias=0.35, composition="grid",
        tripartite_ratio=(0.10, 0.70, 0.20), emphasis=-0.7,
        corner_treatment="chamfered_pilaster",
        base_plinth_height_m=0.35,
        structure_exposure="expressed_frame", column_shape="square",
        column_radius_ratio=0.035,
        window_ratio_target=0.32, window_widths_m=(0.9, 1.8),
        window_sill_m=0.45, window_height_m=1.9,
        wwr_by_orientation=(("east", 0.28), ("north", 0.22),
                            ("south", 0.45), ("west", 0.25)),
        rhythm_pattern="A-B-A-B", wall_reveal_depth_m=0.25,
        shading_type="vertical_timber_louvers",
        shading_spacing_m=0.12, shading_depth_m=0.10,
        gallery_depth_m=0.9,
        shading_apply_to_uses=("living", "corridor", "entry", "cafe_seating"),
        molding_complexity=0.2,
        cornice_profile_2d=((0, 0), (0.35, 0), (0.35, 0.12), (0, 0.12)),
        roof="gable", roof_pitch_deg=24.0, roof_curve_concavity=0.08,
        eave_depth_m=1.35, relief_depth_m=0.2, ornament_density=0.15,
        weathering_moss_height_m=0.4, weathering_edge_wear=0.2,
        lighting_wash_temp_k=2400,
        lighting_accent_targets=("under_eave", "louver_backlit", "entrance"),
        materials=MaterialPalette(wall="cedar_slat_plaster",
                                  roof="ibushi_dark_tile",
                                  floor="hinoki_timber",
                                  accent="dark_cedar"),
        unsupported_traits=("shoji sliding screens",)),
}


@dataclass
class StyleResult:
    dna: StyleDNA
    opening_params: OpeningParams
    massing_params: MassingParams
    degradations: list = field(default_factory=list)  # capability gaps


def _capability_gaps(plan: BuildingPlan, dna: StyleDNA) -> list:
    gaps = []

    def gap(detail):
        gaps.append(Degradation("capability_gap", dna.id, detail))

    for trait in dna.unsupported_traits:
        gap(f"style trait not expressible yet: {trait}")
    if dna.eave_depth_m > 0:
        gap(f"eave overhang {dna.eave_depth_m:.2f} m desired; massing "
            "has no overhang geometry")
    if dna.relief_depth_m > 0:
        gap(f"facade relief depth {dna.relief_depth_m:.2f} m desired; "
            "no facade-relief layer yet (shadow depth unmodelled)")
    if dna.ornament_density > 0:
        gap(f"ornament density {dna.ornament_density:.2f} desired; "
            "no ornament backend (parametric or asset) yet")
    if dna.symmetry == "axial":
        gap("axial symmetry requested; solver does not enforce facade "
            "symmetry (plan logic unchanged)")
    if dna.composition == "tripartite":
        base, shaft, crown = dna.tripartite_ratio
        gap(f"tripartite composition {base:.2f}:{shaft:.2f}:"
            f"{crown:.2f} desired; no facade-band layer yet")
    if dna.base_plinth_height_m > 0:
        gap(f"base plinth {dna.base_plinth_height_m:.2f} m desired; "
            "massing has no plinth geometry")
    if dna.corner_treatment != "plain":
        gap(f"corner treatment {dna.corner_treatment!r} desired; "
            "corners are plain in v1")
    if dna.structure_exposure != "concealed":
        gap(f"structure exposure {dna.structure_exposure!r} desired; "
            "no structure layer yet (grid is coordination only)")
    if dna.column_shape != "none":
        gap(f"{dna.column_shape} columns (radius ratio "
            f"{dna.column_radius_ratio:.3f}, entasis "
            f"{dna.column_entasis:.3f}) desired; no column geometry yet")
    if dna.cantilever_strategy != "none":
        gap(f"cantilever strategy {dna.cantilever_strategy!r} desired; "
            "multi-box massing can measure it, but style "
            "translation does not generate cantilever geometry")
    if dna.roof_curve_concavity > 0:
        gap(f"roof curve concavity {dna.roof_curve_concavity:.2f} "
            "desired; roof facets are planar in v1")
    if dna.ridge_ornament:
        gap("ridge ornament slot desired; no ornament backend yet")
    if dna.opening_shape != "rectangular":
        gap(f"{dna.opening_shape} openings (rise ratio "
            f"{dna.arch_rise_ratio:.2f}) desired; solver openings "
            "stay rectangular (the hybrid compiler emits the arch "
            "hole, this plan path does not)")
    if dna.wall_reveal_depth_m > 0:
        gap(f"wall reveal depth {dna.wall_reveal_depth_m:.2f} m "
            "desired; wall thickness/reveal not modelled yet")
    if dna.loggia_depth_m > 0:
        gap(f"loggia depth {dna.loggia_depth_m:.2f} m desired; "
            "solver plan path has no loggia space (the hybrid "
            "compiler emits a south recessed loggia, this plan "
            "path does not)")
    if dna.gallery_depth_m > 0:
        gap(f"perimeter gallery depth {dna.gallery_depth_m:.2f} m "
            "desired; solver plan path has no gallery space (the "
            "hybrid compiler emits a ground south/east/west "
            "gallery, this plan path does not)")
    if dna.shading_type != "none":
        applicable = []
        if plan.plan is not None:
            skeleton = derive_skeleton(plan)
            applicable = sorted({
                s.adjacent_zone for s in skeleton.envelope_segments
                if s.adjacent_use in dna.shading_apply_to_uses
                or s.daylight_priority == "diffused_only"})
        gap(f"shading {dna.shading_type!r} (spacing "
            f"{dna.shading_spacing_m:.2f} m, depth "
            f"{dna.shading_depth_m:.2f} m) desired for uses "
            f"{list(dna.shading_apply_to_uses)}"
            + (f"; applicable segments: {', '.join(applicable)}"
               if applicable else "")
            + "; no shading geometry yet")
    if dna.molding_complexity > 0:
        gap(f"molding complexity {dna.molding_complexity:.2f} "
            "desired; no molding backend yet")
    if dna.cornice_profile_2d:
        gap(f"cornice sweep profile ({len(dna.cornice_profile_2d)} "
            "points) desired; no profile-sweep backend yet")
    if dna.panel_joint_module_m > 0:
        gap(f"panel joint logic (module "
            f"{dna.panel_joint_module_m:.2f} m, groove "
            f"{dna.panel_joint_groove_m:.3f} m) desired; no facade "
            "panel layer yet")
    for node in dna.ornament_nodes:
        gap(f"ornament node {node.kind!r} at {node.anchor} "
            f"(scale {node.scale_m:.2f} m) desired; parametric "
            "ornament backend not built (generative assets rejected)")
    if dna.weathering_rain_streak > 0 \
            or dna.weathering_moss_height_m > 0 \
            or dna.weathering_edge_wear > 0:
        gap("weathering (rain streak "
            f"{dna.weathering_rain_streak:.2f}, moss to "
            f"{dna.weathering_moss_height_m:.2f} m, edge wear "
            f"{dna.weathering_edge_wear:.2f}) desired; material "
            "weathering backend deferred (IR reserved)")
    if dna.lighting_wash_temp_k or dna.lighting_accent_targets:
        gap(f"exterior lighting ({dna.lighting_wash_temp_k:.0f} K, "
            f"accents {list(dna.lighting_accent_targets)}) desired; "
            "lighting backend deferred (IR reserved)")
    if dna.max_materials:
        gap(f"max_materials {dna.max_materials} declared; style "
            "translation does not prune the material palette -- "
            "the declaration is checked against the compiled "
            "scene by aesthetic_checks (facade_material_count), "
            "not enforced at generation")
    if dna.preferred_entry_cue:
        gap(f"preferred_entry_cue {dna.preferred_entry_cue!r} "
            "declared; style translation does not generate the "
            "cue -- its presence is checked against the "
            "compiled scene by aesthetic_checks "
            "(entry_readability), not enforced at generation")
    return gaps


def apply_style(plan: BuildingPlan, dna: StyleDNA) -> StyleResult:
    """Translate ``plan`` into ``dna`` without touching plan logic.

    Writes Facade + MaterialPalette on the plan, returns the opening /
    massing parameters the style implies, and names every trait the
    engine cannot honour yet. Rooms, adjacency and locks are untouched
    by construction — style is downstream of program."""
    errs = dna.validate()
    if errs:
        raise ValueError("invalid style DNA: " + "; ".join(errs))
    gaps = _capability_gaps(plan, dna)
    roof = dna.roof
    if roof == "any":
        roof = plan.massing.roof if plan.massing else "flat"
    elif plan.massing and plan.massing.roof != roof:
        gaps.append(Degradation(
            "capability_gap", dna.id,
            f"style roof {roof!r} overrides massing roof "
            f"{plan.massing.roof!r}; re-derive massing to apply"))
    plan.facade = Facade(window_ratio_target=dna.window_ratio_target,
                         entrance_edge=plan.facade.entrance_edge,
                         style=dna.id)
    plan.materials = replace(dna.materials)
    opening_params = OpeningParams(
        window_widths_m=tuple(dna.window_widths_m),
        window_sill_m=dna.window_sill_m,
        window_height_m=dna.window_height_m,
        target_wwr_by_edge=dna.wwr_map())
    massing_params = MassingParams(
        roof=roof,
        roof_pitch_deg=dna.roof_pitch_deg if roof != "flat" else 30.0)
    return StyleResult(dna=dna, opening_params=opening_params,
                       massing_params=massing_params, degradations=gaps)


@dataclass
class StyleConflict:
    """A style wish colliding with a supplied limit. ``proposal`` is
    what *would* resolve it; nothing is applied unless the caller
    confirms, and plan-logic changes (storey height) are never
    auto-applied even then — they are the user's program decision."""
    kind: str                # eave_vs_clearance | ridge_vs_height_limit
    detail: str
    proposal: str
    applied: bool = False


@dataclass
class TranslationResult:
    dna: StyleDNA
    style: StyleResult
    openings_before: object      # OpeningResult
    openings_after: object
    evaluation_before: object    # OpeningEvaluation
    evaluation_after: object
    massing_before: object       # MassingResult
    massing_after: object
    conflicts: list = field(default_factory=list)
    degradations: list = field(default_factory=list)


def _rhythm_degradation(dna: StyleDNA, openings) -> list:
    """Check the widest facade's window-width sequence against the
    rhythm pattern (letters = width classes, widest = A). Evaluation
    only in v1: generation does not yet compose to a pattern, and a
    mismatch speaks instead of being massaged."""
    if not dna.rhythm_pattern:
        return []
    by_edge = {}
    for o in openings:
        if o.kind.value == "window" and o.floor == 0:
            by_edge.setdefault(o.edge.value, []).append(o)
    if not by_edge:
        return []
    edge, wins = max(by_edge.items(), key=lambda kv: len(kv[1]))
    wins = sorted(wins, key=lambda o: o.offset_m)
    widths = sorted({round(o.width_m, 3) for o in wins}, reverse=True)
    letters = {w: chr(ord("A") + i) for i, w in enumerate(widths)}
    actual = "-".join(letters[round(o.width_m, 3)] for o in wins)
    if actual == dna.rhythm_pattern:
        return []
    return [Degradation(
        "style_rhythm_missed", dna.id,
        f"rhythm pattern {dna.rhythm_pattern} desired; widest facade "
        f"({edge}) generated {actual} — generation does not compose "
        "to a pattern yet")]


def translate_style(plan: BuildingPlan, dna: StyleDNA,
                    max_height_m: float = None,
                    neighbor_clearance_m: float = None,
                    confirm_compromises: bool = False
                    ) -> TranslationResult:
    """Full re-tectonizing loop on a solved plan.

    Before: openings/massing under the plan's current facade.
    After: apply_style, regenerate openings (per-orientation WWR
    honoured above the daylight minimum) and massing under the DNA,
    evaluate both, and report conflicts. Compromises (narrowing the
    eave to the neighbour clearance) apply only with
    ``confirm_compromises=True`` and are recorded; height conflicts
    propose pitch/storey changes but never apply them — storey height
    is program, not style. Plan rooms are never moved."""
    if plan.plan is None:
        raise ValueError("BuildingPlan has no floor plan yet; solve first")
    openings_before = generate_openings(plan)
    evaluation_before = evaluate_openings(plan, openings_before.openings)
    massing_before = derive_massing(plan)

    style = apply_style(plan, dna)
    degradations = list(style.degradations)
    conflicts = []

    effective_eave = dna.eave_depth_m
    if neighbor_clearance_m is not None \
            and dna.eave_depth_m > neighbor_clearance_m:
        applied = bool(confirm_compromises)
        conflicts.append(StyleConflict(
            kind="eave_vs_clearance",
            detail=f"eave overhang {dna.eave_depth_m:.2f} m exceeds "
                   f"neighbour clearance {neighbor_clearance_m:.2f} m",
            proposal=f"narrow eave to {neighbor_clearance_m:.2f} m",
            applied=applied))
        if applied:
            effective_eave = neighbor_clearance_m
            degradations.append(Degradation(
                "style_compromise_applied", dna.id,
                f"eave narrowed {dna.eave_depth_m:.2f} -> "
                f"{effective_eave:.2f} m (confirmed by caller)"))
        else:
            degradations.append(Degradation(
                "style_conflict_unresolved", dna.id,
                "eave/clearance conflict left unresolved; confirm "
                "the compromise or change the style/limit"))

    openings_after = generate_openings(
        plan, params=style.opening_params)
    evaluation_after = evaluate_openings(
        plan, openings_after.openings, params=style.opening_params)
    massing_params = style.massing_params
    if max_height_m is not None:
        massing_params = replace(massing_params,
                                 max_height_m=max_height_m)
    massing_after = derive_massing(plan, params=massing_params)
    plan.massing = massing_after.massing

    ridge = massing_after.metrics.ridge_height_m
    if max_height_m is not None and ridge > max_height_m:
        conflicts.append(StyleConflict(
            kind="ridge_vs_height_limit",
            detail=f"ridge height {ridge:.2f} m exceeds limit "
                   f"{max_height_m:.2f} m under style roof "
                   f"{dna.roof!r} at {dna.roof_pitch_deg:.0f} deg",
            proposal="reduce roof pitch or storey height — storey "
                     "height is program, never auto-applied; "
                     "pitch change needs caller confirmation via a "
                     "revised DNA",
            applied=False))
        degradations.append(Degradation(
            "style_conflict_unresolved", dna.id,
            "ridge/height-limit conflict left unresolved; no silent "
            "pitch or storey-height change was made"))

    degradations += openings_after.degradations
    degradations += evaluation_after.degradations
    degradations += massing_after.degradations
    degradations += _rhythm_degradation(dna, openings_after.openings)
    return TranslationResult(
        dna=dna, style=style, openings_before=openings_before,
        openings_after=openings_after,
        evaluation_before=evaluation_before,
        evaluation_after=evaluation_after,
        massing_before=massing_before, massing_after=massing_after,
        conflicts=conflicts, degradations=degradations)


_NUMERIC_BLEND = (
    "symmetry_bias", "emphasis", "base_plinth_height_m",
    "column_radius_ratio", "column_entasis", "roof_curve_concavity",
    "window_ratio_target", "window_sill_m", "window_height_m",
    "roof_pitch_deg", "eave_depth_m", "relief_depth_m",
    "ornament_density", "opening_aspect_ratio", "arch_rise_ratio",
    "wall_reveal_depth_m", "loggia_depth_m", "gallery_depth_m",
            "shading_spacing_m",
    "shading_depth_m", "molding_complexity", "panel_joint_module_m",
    "panel_joint_groove_m", "weathering_rain_streak",
    "weathering_moss_height_m", "weathering_edge_wear",
)
_DISCRETE_BLEND = (
    "symmetry", "composition", "roof", "corner_treatment",
    "structure_exposure", "column_shape", "cantilever_strategy",
    "shading_type", "rhythm_pattern", "opening_shape",
    # increment 129 declarations: discrete, never interpolated
    # or silently dropped to unset
    "max_materials", "preferred_entry_cue",
)


def blend_styles(a: StyleDNA, b: StyleDNA, t: float):
    """Style blending with honest semantics.

    Numeric law interpolates linearly; discrete law (enums, rhythm,
    materials, window modules) cannot interpolate — it switches at
    t=0.5 to the nearer parent and every switch is named in the
    returned notes. Unsupported traits and ornament nodes union.
    Returns (StyleDNA, notes)."""
    if not 0.0 <= t <= 1.0:
        raise ValueError("blend t must lie in [0, 1]")
    for dna in (a, b):
        errs = dna.validate()
        if errs:
            raise ValueError(f"invalid style DNA {dna.id!r}: "
                             + "; ".join(errs))
    notes = []
    kw = {}
    for name in _NUMERIC_BLEND:
        kw[name] = getattr(a, name) * (1 - t) + getattr(b, name) * t
    tri = tuple(x * (1 - t) + y * t
                for x, y in zip(a.tripartite_ratio, b.tripartite_ratio))
    total = sum(tri) or 1.0
    kw["tripartite_ratio"] = tuple(v / total for v in tri)
    wwr_a, wwr_b = a.wwr_map(), b.wwr_map()
    kw["wwr_by_orientation"] = tuple(sorted(
        (edge, wwr_a.get(edge, a.window_ratio_target) * (1 - t)
         + wwr_b.get(edge, b.window_ratio_target) * t)
        for edge in set(wwr_a) | set(wwr_b)))
    rough_a, rough_b = dict(a.material_roughness), \
        dict(b.material_roughness)
    kw["material_roughness"] = tuple(sorted(
        (slot, rough_a.get(slot, 0.8) * (1 - t)
         + rough_b.get(slot, 0.8) * t)
        for slot in set(rough_a) | set(rough_b)))
    nearer, farther = (a, b) if t < 0.5 else (b, a)
    for name in _DISCRETE_BLEND:
        kw[name] = getattr(nearer, name)
        if getattr(a, name) != getattr(b, name):
            notes.append(
                f"{name}: discrete law, took {nearer.id!r} value "
                f"{getattr(nearer, name)!r} (t={t:.2f}); "
                f"{farther.id!r} value "
                f"{getattr(farther, name)!r} not interpolated")
    if a.cornice_profile_2d and b.cornice_profile_2d \
            and len(a.cornice_profile_2d) == len(b.cornice_profile_2d):
        kw["cornice_profile_2d"] = tuple(
            (x1 * (1 - t) + x2 * t, y1 * (1 - t) + y2 * t)
            for (x1, y1), (x2, y2) in zip(a.cornice_profile_2d,
                                          b.cornice_profile_2d))
    else:
        kw["cornice_profile_2d"] = nearer.cornice_profile_2d
        if a.cornice_profile_2d != b.cornice_profile_2d:
            notes.append("cornice_profile_2d: point counts differ or "
                         f"one side empty, took {nearer.id!r} profile")
    kw.update(
        id=f"{a.id}_x_{b.id}", name=f"{a.name} x {b.name} (t={t:.2f})",
        window_widths_m=nearer.window_widths_m,
        materials=replace(nearer.materials),
        unsupported_traits=tuple(sorted(
            set(a.unsupported_traits) | set(b.unsupported_traits))),
        ornament_nodes=tuple({(n.anchor, n.kind): n
                              for n in a.ornament_nodes
                              + b.ornament_nodes}.values()),
        shading_apply_to_uses=tuple(sorted(
            set(a.shading_apply_to_uses)
            | set(b.shading_apply_to_uses))),
        lighting_wash_temp_k=(
            a.lighting_wash_temp_k * (1 - t)
            + b.lighting_wash_temp_k * t
            if a.lighting_wash_temp_k and b.lighting_wash_temp_k
            else nearer.lighting_wash_temp_k),
        lighting_accent_targets=tuple(sorted(
            set(a.lighting_accent_targets)
            | set(b.lighting_accent_targets))),
        ridge_ornament=a.ridge_ornament or b.ridge_ornament,
        note=f"blend of {a.id} and {b.id} at t={t:.2f}")
    if a.window_widths_m != b.window_widths_m:
        notes.append(f"window_widths_m: discrete modules, took "
                     f"{nearer.id!r} {nearer.window_widths_m}")
    if a.materials != b.materials:
        notes.append(f"materials: discrete palette, took "
                     f"{nearer.id!r} palette")
    if kw["opening_shape"] == "rectangular" \
            and kw["arch_rise_ratio"] > 0:
        notes.append(
            f"arch_rise_ratio {kw['arch_rise_ratio']:.2f} dropped "
            "to 0: blended opening_shape is rectangular (discrete "
            "law) and the two must not contradict")
        kw["arch_rise_ratio"] = 0.0
    blended = StyleDNA(**kw)
    errs = blended.validate()
    if errs:
        raise ValueError("blend produced invalid DNA: "
                         + "; ".join(errs))
    return blended, notes

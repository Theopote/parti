"""Style DNA v0 — style as parametric law, not an asset pile.

Adopted 2026-12-24 from an external concept review (see
docs/inspiration-ue-agent-studio.md): a style is a set of measurable
rules — composition, window ratio and module, roof form, eave and
relief depth, ornament density, material palette — that parameterise
the existing Facade / Material / Massing / Openings layers. It is
deliberately *not* a mesh library and *not* free text: every field is
typed and range-checked, unknown fields are rejected, and any trait
the current engine cannot express (arches, dougong brackets, exposed
trusses...) is returned as a named ``capability_gap`` degradation
instead of being silently dropped or faked with a texture.

Applying a StyleDNA never moves rooms: plan logic stays invariant
under style translation ("re-tectonizing" in the source concept).
What changes is facade discipline, openings parameters, roof form
and materials — and every change that cannot be honoured speaks.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace

from .ir import BuildingPlan, Degradation, Facade, MaterialPalette
from .massing import MassingParams
from .openings import OpeningParams

SYMMETRIES = ("none", "preferred", "axial")
COMPOSITIONS = ("plain", "tripartite", "grid", "free")
ROOF_PREFS = ("any", "flat", "gable", "hip")

_FIELDS = {
    "id", "name", "symmetry", "composition", "window_ratio_target",
    "window_widths_m", "window_sill_m", "window_height_m", "roof",
    "roof_pitch_deg", "eave_depth_m", "relief_depth_m",
    "ornament_density", "materials", "unsupported_traits", "note",
}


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
    eave_depth_m: float = 0.0         # desired overhang; engine gap v0
    relief_depth_m: float = 0.0       # facade in/out depth (shadow play)
    ornament_density: float = 0.0     # 0..1, >0 needs ornament backend
    materials: MaterialPalette = field(default_factory=MaterialPalette)
    unsupported_traits: tuple = ()    # named traits engine cannot do yet
    note: str = ""

    def validate(self) -> list:
        errs = []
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
        return errs


def parse_style_dna(data: dict) -> StyleDNA:
    """Strict dict -> StyleDNA. Unknown fields and bad values are all
    collected and raised together; nothing is guessed or kept loose
    (same discipline as the LLM program parser)."""
    if not isinstance(data, dict):
        raise ValueError("style DNA must be a JSON object")
    errs = [f"unknown field {k!r}" for k in data if k not in _FIELDS]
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
    for key in ("window_widths_m", "unsupported_traits"):
        if key in kw:
            if not isinstance(kw[key], (list, tuple)):
                errs.append(f"{key} must be a list")
                kw.pop(key)
            else:
                kw[key] = tuple(kw[key])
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
# exactly which part of the style is missing today.
PRESETS = {
    "plain": StyleDNA(id="plain", name="Plain (engine default)"),
    "classical": StyleDNA(
        id="classical", name="Classical tripartite",
        symmetry="axial", composition="tripartite",
        window_ratio_target=0.22, window_widths_m=(0.9, 1.2),
        window_sill_m=1.0, window_height_m=1.8,
        roof="hip", roof_pitch_deg=30.0, eave_depth_m=0.6,
        relief_depth_m=0.15, ornament_density=0.6,
        materials=MaterialPalette(wall="limestone", roof="slate_grey",
                                  floor="oak", accent="bronze"),
        unsupported_traits=("arched openings", "column orders",
                            "cornice profile", "rusticated base")),
    "ando_concrete": StyleDNA(
        id="ando_concrete", name="Minimal exposed concrete",
        symmetry="preferred", composition="grid",
        window_ratio_target=0.18, window_widths_m=(0.6, 1.8),
        window_sill_m=0.0, window_height_m=2.4,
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
        symmetry="axial", composition="tripartite",
        window_ratio_target=0.28, window_widths_m=(0.9, 1.5),
        window_sill_m=0.9, window_height_m=1.5,
        roof="hip", roof_pitch_deg=28.0, eave_depth_m=1.2,
        relief_depth_m=0.2, ornament_density=0.4,
        materials=MaterialPalette(wall="white_render", roof="grey_tile",
                                  floor="dark_timber", accent="timber"),
        unsupported_traits=("roof ridge curvature (举折)",
                            "dougong brackets", "lattice screens")),
    "high_tech": StyleDNA(
        id="high_tech", name="High-tech exposed structure",
        symmetry="none", composition="free",
        window_ratio_target=0.55, window_widths_m=(1.5, 1.8),
        window_sill_m=0.3, window_height_m=2.1,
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
        symmetry="preferred", composition="plain",
        window_ratio_target=0.30, window_widths_m=(0.9, 1.5, 1.8),
        window_sill_m=0.6, window_height_m=1.8,
        roof="gable", roof_pitch_deg=38.0, eave_depth_m=0.45,
        relief_depth_m=0.05, ornament_density=0.05,
        materials=MaterialPalette(wall="timber_cladding",
                                  roof="standing_seam_grey",
                                  floor="pine", accent="blackened_steel"),
        unsupported_traits=("vertical board rhythm",)),
}


@dataclass
class StyleResult:
    dna: StyleDNA
    opening_params: OpeningParams
    massing_params: MassingParams
    degradations: list = field(default_factory=list)  # capability gaps


def apply_style(plan: BuildingPlan, dna: StyleDNA) -> StyleResult:
    """Translate ``plan`` into ``dna`` without touching plan logic.

    Writes Facade + MaterialPalette on the plan, returns the opening /
    massing parameters the style implies, and names every trait the
    engine cannot honour yet. Rooms, adjacency and locks are untouched
    by construction — style is downstream of program."""
    errs = dna.validate()
    if errs:
        raise ValueError("invalid style DNA: " + "; ".join(errs))
    gaps = []
    for trait in dna.unsupported_traits:
        gaps.append(Degradation(
            "capability_gap", dna.id,
            f"style trait not expressible yet: {trait}"))
    if dna.eave_depth_m > 0:
        gaps.append(Degradation(
            "capability_gap", dna.id,
            f"eave overhang {dna.eave_depth_m:.2f} m desired; massing "
            "v0 has no overhang geometry"))
    if dna.relief_depth_m > 0:
        gaps.append(Degradation(
            "capability_gap", dna.id,
            f"facade relief depth {dna.relief_depth_m:.2f} m desired; "
            "no facade-relief layer yet (shadow depth unmodelled)"))
    if dna.ornament_density > 0:
        gaps.append(Degradation(
            "capability_gap", dna.id,
            f"ornament density {dna.ornament_density:.2f} desired; "
            "no ornament backend (parametric or asset) yet"))
    if dna.symmetry == "axial":
        gaps.append(Degradation(
            "capability_gap", dna.id,
            "axial symmetry requested; solver does not enforce facade "
            "symmetry (plan logic unchanged)"))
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
        window_height_m=dna.window_height_m)
    massing_params = MassingParams(
        roof=roof,
        roof_pitch_deg=dna.roof_pitch_deg if roof != "flat" else 30.0)
    return StyleResult(dna=dna, opening_params=opening_params,
                       massing_params=massing_params, degradations=gaps)

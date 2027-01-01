"""Compositional Architectural Form Grammar IR (Phase 2 / WP-4 Foundation).

Implements the Chief Architect strategic pivot (docs/master-blueprint.md):
**Form & Massing First, Interior Fit-Out Optional/Deferred.**

Instead of forcing every building through single-rectangle room slicing,
an architect (human or AI) composes a deterministic, replayable
``FormRecipe`` out of typed 3D architectural massing nodes and sculpting
operations:
- ``base_mass``   : primary volume (supports arbitrary ``rotation_deg``!)
- ``add_wing``    : secondary or rotated wing attached to the composition
- ``setback``     : upper-storey setback creating habitable terraces
- ``cantilever``  : overhanging upper volume with measured support ratio
- ``carve_court`` : subtractive courtyard / forecourt negative space
- ``carve_atrium``: subtractive interior atrium void
- ``add_bridge``  : elevated skybridge / covered gallery connecting wings
- ``plinth_base`` : terrain-levelling masonry/concrete base plinth

Every recipe validates strictly (rejecting unknown ops, roof types, or
non-positive extents), evaluates exact architectural massing metrics
(footprint, GFA, volume, void ratio, max cantilever ratio, max height),
and reports every shortfall as a named ``Degradation``.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

from .ir import DOCUMENT_SCHEMA_VERSION, Degradation

FORM_OPS = (
    "base_mass",
    "add_wing",
    "setback",
    "cantilever",
    "carve_court",
    "carve_atrium",
    "add_bridge",
    "plinth_base",
)

ROOF_FORMS = (
    "flat",
    "gable",
    "hip",
    "hip_gable",      # East Asian 歇山
    "shed",           # Monopitch 单坡
    "pyramid",        # Pavilion 攒尖
    "dome",           # Classical / Islamic 穹顶
    "barrel_vault",   # 筒拱
    "folded_plate",   # 折板
)

NODE_ROLES = (
    "main",
    "podium",
    "tower",
    "wing",
    "pavilion",
    "bridge",
    "plinth",
    "void",
)


@dataclass(frozen=True)
class FormNode:
    """One additive solid or subtractive void in an architectural form tree."""
    id: str
    op: str                      # one of FORM_OPS
    role: str                    # one of NODE_ROLES
    x_m: float
    y_m: float
    z_m: float
    w_m: float
    d_m: float
    h_m: float
    floors: int = 1
    rotation_deg: float = 0.0    # breaks the axis-aligned box prison!
    roof_form: str = "flat"      # one of ROOF_FORMS
    is_void: bool = False
    parent_id: str = ""
    note: str = ""

    def validate(self) -> list[str]:
        errs: list[str] = []
        if not self.id or not self.id.strip():
            errs.append("FormNode.id must be non-empty")
        if self.op not in FORM_OPS:
            errs.append(f"node {self.id!r}: unknown op {self.op!r} (allowed: {FORM_OPS})")
        if self.role not in NODE_ROLES:
            errs.append(f"node {self.id!r}: unknown role {self.role!r} (allowed: {NODE_ROLES})")
        if self.roof_form not in ROOF_FORMS:
            errs.append(f"node {self.id!r}: unknown roof_form {self.roof_form!r}")
        for fname in ("x_m", "y_m", "z_m", "w_m", "d_m", "h_m", "rotation_deg"):
            val = getattr(self, fname)
            if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
                errs.append(f"node {self.id!r}: {fname} must be a finite number")
        if self.w_m <= 0 or self.d_m <= 0 or self.h_m <= 0:
            errs.append(f"node {self.id!r}: w_m/d_m/h_m must be > 0")
        if not isinstance(self.floors, int) or isinstance(self.floors, bool) or self.floors < 0:
            errs.append(f"node {self.id!r}: floors must be int >= 0")
        if self.op in ("carve_court", "carve_atrium") and not self.is_void:
            errs.append(f"node {self.id!r}: carve op {self.op!r} must set is_void=True")
        return errs

    @property
    def volume_m3(self) -> float:
        return self.w_m * self.d_m * self.h_m

    @property
    def footprint_m2(self) -> float:
        return self.w_m * self.d_m


@dataclass
class FormRecipe:
    """Ordered, replayable architectural form-sculpting recipe."""
    name: str
    style_id: str
    nodes: list                  # list[FormNode]
    max_height_limit_m: float = 0.0   # 0 = unset
    max_cantilever_ratio: float = 0.45
    schema_version: str = DOCUMENT_SCHEMA_VERSION

    def validate(self) -> list[str]:
        errs: list[str] = []
        # Increment 242: recipe-level declarations were the one
        # surface validate() never checked -- a negative height
        # limit read as "unset" (the declared limit silently
        # dropped), a non-positive cantilever ratio made every
        # overhang exceed (or, huge, silently disabled the check's
        # meaning), and a cantilever without parent_id skipped the
        # ratio check entirely with no degradation. Declared limits
        # must be usable numbers, named when they are not.
        if not isinstance(self.name, str) or not self.name.strip():
            errs.append("FormRecipe.name must be a non-empty string")
        if not isinstance(self.style_id, str) or not self.style_id.strip():
            errs.append("FormRecipe.style_id must be a non-empty string")
        if (isinstance(self.max_height_limit_m, bool)
                or not isinstance(self.max_height_limit_m, (int, float))
                or not math.isfinite(self.max_height_limit_m)
                or self.max_height_limit_m < 0):
            errs.append(
                "max_height_limit_m must be a finite number >= 0 "
                f"(0 = unset), got {self.max_height_limit_m!r}")
        if (isinstance(self.max_cantilever_ratio, bool)
                or not isinstance(self.max_cantilever_ratio, (int, float))
                or not math.isfinite(self.max_cantilever_ratio)
                or self.max_cantilever_ratio <= 0):
            errs.append(
                "max_cantilever_ratio must be a finite number > 0, "
                f"got {self.max_cantilever_ratio!r}")
        if not self.nodes:
            errs.append("FormRecipe requires at least one FormNode")
        seen: set[str] = set()
        for n in self.nodes:
            if n.id in seen:
                errs.append(f"duplicate FormNode id {n.id!r}")
            seen.add(n.id)
            errs.extend(n.validate())
        by_id = {n.id: n for n in self.nodes}
        for n in self.nodes:
            if n.parent_id and n.parent_id not in seen:
                errs.append(f"node {n.id!r}: parent_id {n.parent_id!r} not found")
            if n.op == "cantilever" and not n.parent_id:
                errs.append(
                    f"node {n.id!r}: cantilever requires parent_id "
                    "(the support mass its overhang ratio is measured "
                    "against); without one the ratio check cannot run")
            # Parent chains must terminate: a self-parent or cycle
            # makes "support mass" meaningless and every parent
            # walk downstream a potential infinite loop.
            chain: list[str] = []
            cursor = n
            while cursor.parent_id and cursor.parent_id in by_id:
                if cursor.parent_id in chain or cursor.parent_id == n.id:
                    errs.append(
                        f"node {n.id!r}: parent_id chain cycles "
                        f"({' -> '.join(chain + [cursor.parent_id])})")
                    break
                chain.append(cursor.parent_id)
                cursor = by_id[cursor.parent_id]
        return errs

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class FormMetrics:
    solid_count: int
    void_count: int
    has_non_orthogonal: bool
    roof_forms_used: list
    gross_solid_volume_m3: float
    void_volume_m3: float
    net_volume_m3: float
    void_ratio: float
    ground_footprint_m2: float
    estimated_gfa_m2: float
    max_height_m: float


@dataclass
class FormEvaluation:
    schema_version: str
    recipe_name: str
    metrics: FormMetrics
    degradations: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def evaluate_form_recipe(recipe: FormRecipe) -> FormEvaluation:
    """Validate and compute exact architectural massing metrics + degradations."""
    errs = recipe.validate()
    if errs:
        raise ValueError("invalid FormRecipe: " + "; ".join(errs))

    solids = [n for n in recipe.nodes if not n.is_void]
    voids = [n for n in recipe.nodes if n.is_void]
    by_id = {n.id: n for n in recipe.nodes}
    degs: list[Degradation] = []

    if not solids:
        degs.append(Degradation("capability_gap", recipe.name, "recipe has no solid mass nodes"))

    gross_vol = sum(n.volume_m3 for n in solids)
    void_vol = sum(n.volume_m3 for n in voids)
    net_vol = max(0.0, gross_vol - void_vol)
    void_ratio = round(void_vol / max(1e-6, gross_vol), 4) if gross_vol > 0 else 0.0

    ground_fp = sum(n.footprint_m2 for n in solids if n.z_m <= 0.5)
    gfa = sum(n.footprint_m2 * max(1, n.floors) for n in solids if n.role != "plinth")
    max_h = max((n.z_m + n.h_m for n in solids), default=0.0)
    non_ortho = any(abs(n.rotation_deg % 90.0) > 0.01 for n in solids)
    roofs = sorted({n.roof_form for n in solids})

    # Check height limit honestly (never clamp silently)
    if recipe.max_height_limit_m > 0 and max_h > recipe.max_height_limit_m + 1e-4:
        degs.append(Degradation(
            "site_overflow", recipe.name,
            f"max height {max_h:.2f}m exceeds max_height_limit_m {recipe.max_height_limit_m:.2f}m"))

    # Check cantilever overhang ratio against parent mass
    for n in solids:
        if n.op == "cantilever" and n.parent_id in by_id:
            p = by_id[n.parent_id]
            overhang_x = max(0.0, (n.x_m + n.w_m) - (p.x_m + p.w_m), p.x_m - n.x_m)
            overhang_y = max(0.0, (n.y_m + n.d_m) - (p.y_m + p.d_m), p.y_m - n.y_m)
            ratio = max(overhang_x / max(0.1, n.w_m), overhang_y / max(0.1, n.d_m))
            if ratio > recipe.max_cantilever_ratio:
                degs.append(Degradation(
                    "cantilever_ratio_exceeded", n.id,
                    f"cantilever ratio {ratio:.2f} exceeds limit {recipe.max_cantilever_ratio:.2f}"))

    metrics = FormMetrics(
        solid_count=len(solids),
        void_count=len(voids),
        has_non_orthogonal=non_ortho,
        roof_forms_used=roofs,
        gross_solid_volume_m3=round(gross_vol, 2),
        void_volume_m3=round(void_vol, 2),
        net_volume_m3=round(net_vol, 2),
        void_ratio=void_ratio,
        ground_footprint_m2=round(ground_fp, 2),
        estimated_gfa_m2=round(gfa, 2),
        max_height_m=round(max_h, 2),
    )
    return FormEvaluation(
        schema_version=DOCUMENT_SCHEMA_VERSION,
        recipe_name=recipe.name,
        metrics=metrics,
        degradations=degs,
    )


# --- Canonical Reference Form Recipes (WP-4 Benchmark Targets) ---

def cantilever_view_villa_recipe() -> FormRecipe:
    """Rotated 15° cantilevered modern concrete villa overlooking a view."""
    return FormRecipe(
        name="cantilever_view_villa",
        style_id="ando_concrete",
        nodes=[
            FormNode("plinth", "plinth_base", "plinth", 0.0, 0.0, 0.0, 18.0, 12.0, 0.9, floors=0),
            FormNode("ground_bar", "base_mass", "podium", 0.0, 0.0, 0.9, 16.0, 10.0, 3.6, floors=1, roof_form="flat", parent_id="plinth"),
            FormNode("upper_cantilever", "cantilever", "wing", 2.0, -2.8, 4.5, 14.0, 11.0, 3.3, floors=1, rotation_deg=15.0, roof_form="flat", parent_id="ground_bar", note="rotated 15 deg toward south view"),
            FormNode("entry_court", "carve_court", "void", 11.0, 0.0, 0.9, 5.0, 4.0, 3.6, floors=0, is_void=True, parent_id="ground_bar"),
        ],
    )


def twin_tower_skybridge_recipe() -> FormRecipe:
    """Podium + two asymmetric setback towers linked by an elevated skybridge."""
    return FormRecipe(
        name="twin_tower_skybridge",
        style_id="high_tech",
        max_height_limit_m=36.0,
        nodes=[
            FormNode("podium", "base_mass", "podium", 0.0, 0.0, 0.0, 42.0, 24.0, 8.0, floors=2, roof_form="flat"),
            FormNode("atrium", "carve_atrium", "void", 16.0, 6.0, 0.0, 10.0, 12.0, 8.0, floors=0, is_void=True, parent_id="podium"),
            FormNode("west_tower", "setback", "tower", 2.0, 4.0, 8.0, 14.0, 16.0, 21.0, floors=6, roof_form="flat", parent_id="podium"),
            FormNode("east_tower", "setback", "tower", 26.0, 4.0, 8.0, 14.0, 16.0, 14.0, floors=4, roof_form="flat", parent_id="podium"),
            FormNode("skybridge", "add_bridge", "bridge", 16.0, 9.0, 18.0, 10.0, 6.0, 3.8, floors=1, roof_form="flat", parent_id="west_tower"),
        ],
    )


def neo_chinese_courtyard_hall_recipe() -> FormRecipe:
    """Raised plinth + main hip-and-gable hall + twin side pavilions."""
    return FormRecipe(
        name="neo_chinese_courtyard_hall",
        style_id="neo_chinese",
        nodes=[
            FormNode("plinth", "plinth_base", "plinth", 0.0, 0.0, 0.0, 26.0, 22.0, 0.9, floors=0),
            FormNode("main_hall", "base_mass", "main", 2.0, 12.0, 0.9, 22.0, 9.0, 6.4, floors=2, roof_form="hip_gable", parent_id="plinth"),
            FormNode("west_wing", "add_wing", "wing", 2.0, 2.0, 0.9, 6.0, 10.0, 3.4, floors=1, roof_form="gable", parent_id="plinth"),
            FormNode("east_wing", "add_wing", "wing", 18.0, 2.0, 0.9, 6.0, 10.0, 3.4, floors=1, roof_form="gable", parent_id="plinth"),
            FormNode("central_court", "carve_court", "void", 8.0, 2.0, 0.9, 10.0, 10.0, 3.4, floors=0, is_void=True, parent_id="plinth"),
        ],
    )

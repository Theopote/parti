"""TectonicKit contract v0 (WP-9, increment 78).

WP-9 wants UE5 film-grade materials instead of the default
BasicShapeMaterial plastic look: a master material with
world-aligned triplanar PBR, roughness/normal, vertex-colour
weathering (``weathering.py``) and real refractive glass, plus
three demo ``UPartiTectonicKitDataAsset`` kits (neo-Chinese,
Mediterranean, modern minimal) and a Quixel Megascans / Fab
mapping tutorial.

What Python pins now — and all it pins: the *binding contract*
between the semantic material names StyleDNA already declares
(``MaterialPalette`` wall/roof/floor/accent), the compile
material slots (``compile.MATERIAL_SLOTS`` 0 slab, 1
primary_wall, 2 glass, 3 roof_surface, 4 trim) and the PBR
parameters a UE master-material instance must receive per slot.
Every preset semantic name resolves to explicit starting
parameters (base colour, roughness, metallic, triplanar tile
size in metres, normal strength, weathering susceptibility);
StyleDNA ``material_roughness`` overrides win over registry
defaults and say so in the binding's ``source``.

Honest boundaries, named not hidden:

* These are *starting values* chosen by material class, not
  measured albedo/roughness and not a rendered result. No UE
  ``Content/`` asset exists yet, ``CanContainContent`` is still
  false, and nothing here has been seen under Lumen; the WP-9
  acceptance (zero-tuning brick/timber/concrete + transparent
  reflective glass in UE 5.8) remains a real-machine verdict.
* ``external_asset_hint`` carries search keywords for a future
  Megascans/Fab mapping only. ``external_asset_path`` is always
  ``None`` in v0 — inventing asset paths that do not exist in
  the user's library would be a fake success.
* An unknown semantic name is a named ``capability_gap``
  degradation with neutral fallback parameters, never a silent
  substitution; out-of-range parameters are rejected by name,
  never clamped into plausibility.
* Glass is slot 2 and is not in ``MaterialPalette``; the kit
  binds it explicitly (transparent, IOR 1.52) and says where it
  came from. A palette wall that *is* glass (high_tech
  ``glass_curtain``) binds transparent on the wall slot and is
  named as such, not quietly made opaque.

Borrowed, critically: triplanar world-aligned mapping (standard
UE ArchViz practice for generated geometry without authored
UVs — adopted as the mapping contract, since Parti geometry
has no per-building UV authoring step; the Python UV reference
in ``uv.py`` stays the fallback for export paths) and the
master-material-instance parameter pattern already adopted in
``weathering.py``. Rejected: shipping binary ``.uasset``
materials authored blind from here (unverifiable, would fake
the WP-9 acceptance), and per-style hand-tuned colour tables
presented as measured values.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .compile import MATERIAL_SLOTS
from .ir import Degradation
from .style import PRESETS, StyleDNA

# Palette field -> compile material slot (compile.MATERIAL_SLOTS).
PALETTE_SLOT = {"floor": 0, "wall": 1, "roof": 3, "accent": 4}
GLASS_SLOT = 2

# Roadmap WP-9 demo kits: neo-Chinese, Mediterranean, modern
# minimal. "Modern minimal" is the plain preset, named as such —
# there is no separate modern-minimal style tradition.
DEMO_KIT_STYLE_IDS = ("neo_chinese", "mediterranean_villa", "plain")


@dataclass(frozen=True)
class MaterialParams:
    """PBR starting parameters for one semantic material.

    ``base_color_srgb`` is a #RRGGBB starting albedo,
    ``triplanar_tile_m`` the world-space texture repeat in
    metres (the scale decision triplanar mapping exists to
    make explicit), ``weathering_susceptibility`` 0..1 how
    strongly vertex-colour weathering may bite (polished stone
    resists, lime plaster drinks). ``ior`` is set only for
    transparent materials.
    """
    base_color_srgb: str
    roughness: float
    metallic: float = 0.0
    triplanar_tile_m: float = 2.0
    normal_strength: float = 0.5
    weathering_susceptibility: float = 0.5
    transparent: bool = False
    ior: float = None
    external_asset_hint: str = ""


def _p(color, rough, tile=2.0, normal=0.5, weather=0.5,
       metallic=0.0, hint=""):
    return MaterialParams(color, rough, metallic, tile, normal,
                          weather, False, None, hint)


# Every semantic name any preset palette declares, plus the
# slot-2 glass. Values are material-class starting points.
SEMANTIC_MATERIALS = {
    # plasters / renders / stucco
    "render_white": _p("#F2EFE9", 0.85, 3.0, 0.25, 0.6,
                       hint="white render plaster wall"),
    "white_lime_plaster": _p("#F5F1E6", 0.9, 3.0, 0.3, 0.8,
                             hint="lime plaster white wall"),
    "warm_stucco": _p("#E8D3AC", 0.88, 3.0, 0.35, 0.7,
                      hint="warm stucco plaster wall"),
    "lime_plaster_sandstone": _p("#E3D2AE", 0.9, 2.5, 0.4, 0.8,
                                 hint="lime plaster sandstone wall"),
    "flat_terrace_lime": _p("#E9E2D2", 0.92, 3.0, 0.2, 0.7,
                            hint="lime terrace roof surface"),
    "cedar_slat_plaster": _p("#D8C6A8", 0.85, 1.8, 0.5, 0.6,
                             hint="cedar slat plaster wall"),
    # stone
    "limestone": _p("#D9CFB8", 0.8, 2.0, 0.45, 0.5,
                    hint="limestone ashlar wall"),
    "ashlar_limestone": _p("#CFC2A6", 0.85, 1.6, 0.6, 0.6,
                           hint="ashlar limestone blocks"),
    "limestone_and_brick": _p("#C9A98C", 0.85, 2.0, 0.55, 0.6,
                              hint="limestone brick facade"),
    "travertine": _p("#E2D6BE", 0.55, 2.0, 0.3, 0.35,
                     hint="travertine stone floor"),
    "stone_tile": _p("#B9B0A0", 0.7, 1.2, 0.4, 0.4,
                     hint="stone tile floor"),
    "terrazzo_marble": _p("#D8D2C8", 0.35, 2.0, 0.15, 0.2,
                          hint="terrazzo marble floor"),
    # concrete
    "exposed_concrete": _p("#B8B4AC", 0.82, 2.4, 0.35, 0.55,
                           hint="exposed fair faced concrete"),
    "board_formed_concrete": _p("#A9A49A", 0.9, 2.0, 0.65, 0.7,
                                hint="board formed concrete"),
    "polished_concrete": _p("#C4C0B8", 0.4, 3.0, 0.12, 0.25,
                            hint="polished concrete floor"),
    "raw_concrete_screed": _p("#ABA69C", 0.95, 3.0, 0.3, 0.6,
                              hint="raw concrete screed floor"),
    # timber
    "oak": _p("#B08954", 0.6, 1.8, 0.4, 0.3,
              hint="oak wood floor planks"),
    "pine": _p("#D9B98A", 0.65, 1.8, 0.4, 0.35,
               hint="pine wood floor planks"),
    "dark_timber": _p("#5C4230", 0.7, 1.8, 0.45, 0.4,
                      hint="dark timber floor"),
    "hinoki_timber": _p("#E0C298", 0.62, 1.8, 0.35, 0.3,
                        hint="hinoki cypress wood"),
    "timber_plank": _p("#9A7448", 0.75, 1.8, 0.5, 0.5,
                       hint="timber plank floor"),
    "timber_cladding": _p("#A87F52", 0.78, 2.0, 0.55, 0.55,
                          hint="timber cladding boards"),
    "timber_board": _p("#8F6B42", 0.8, 2.0, 0.55, 0.6,
                       hint="timber board wall"),
    "aged_timber": _p("#7A5C3E", 0.85, 1.8, 0.6, 0.7,
                      hint="aged weathered timber"),
    "dark_cedar": _p("#4E3826", 0.78, 1.8, 0.5, 0.5,
                     hint="dark cedar wood"),
    "dark_hardwood": _p("#4A3220", 0.65, 1.6, 0.45, 0.4,
                        hint="dark hardwood"),
    "charred_cedar_wood": _p("#2E2A26", 0.92, 1.8, 0.7, 0.45,
                             hint="charred cedar shou sugi ban"),
    "weathered_steel_and_timber": _p("#6E6258", 0.8, 2.0, 0.55,
                                     0.75,
                                     hint="weathered steel timber"),
    # roof coverings
    "matte_grey_clay_tile": _p("#6E6E72", 0.88, 1.2, 0.7, 0.6,
                               hint="grey clay roof tile"),
    "terracotta_tile": _p("#B4653F", 0.85, 1.2, 0.7, 0.6,
                          hint="terracotta roof tile"),
    "ibushi_dark_tile": _p("#3C3F44", 0.55, 1.2, 0.65, 0.4,
                           hint="dark ceramic roof tile"),
    "slate_grey": _p("#565B61", 0.7, 1.4, 0.6, 0.5,
                     hint="slate roof shingles"),
    "slate_shingle": _p("#4C5157", 0.75, 1.2, 0.65, 0.55,
                        hint="slate shingle roof"),
    "standing_seam_grey": _p("#8A8F94", 0.45, 1.5, 0.35, 0.3,
                             metallic=0.6,
                             hint="standing seam metal roof"),
    "flat_terrace_metal": _p("#7E8388", 0.5, 2.0, 0.2, 0.35,
                             metallic=0.6,
                             hint="flat metal roof terrace"),
    "thatch_atap": _p("#A98F5F", 0.98, 1.6, 0.9, 0.85,
                      hint="thatch atap roof"),
    # metals / accents
    "blackened_steel": _p("#33363A", 0.5, 1.5, 0.25, 0.35,
                          metallic=0.85,
                          hint="blackened steel metal"),
    "painted_steel": _p("#5A6068", 0.45, 1.5, 0.2, 0.3,
                        metallic=0.4,
                        hint="painted steel metal"),
    "bronze": _p("#8C6A3F", 0.38, 1.2, 0.25, 0.45,
                 metallic=0.95, hint="bronze metal"),
    "bronze_and_nickel": _p("#9A7F52", 0.32, 1.2, 0.2, 0.35,
                            metallic=0.95,
                            hint="bronze nickel metal trim"),
    "turquoise_glazed_tile": _p("#3E8E8A", 0.28, 0.9, 0.5, 0.25,
                                hint="turquoise glazed tile"),
    # glass (transparent; IOR of soda-lime glass)
    "glass_curtain": MaterialParams(
        "#BFD4D8", 0.08, 0.0, 3.0, 0.05, 0.1, True, 1.52,
        "glass curtain wall"),
    "lead_came_glass": MaterialParams(
        "#AFC4BC", 0.18, 0.0, 0.9, 0.3, 0.2, True, 1.52,
        "leaded glass window"),
    "glass": MaterialParams(
        "#C7D8DC", 0.06, 0.0, 3.0, 0.03, 0.08, True, 1.52,
        "clear architectural glass"),
}

# Neutral fallback for an unknown semantic name. Used only with
# a named capability_gap degradation alongside it.
_FALLBACK = _p("#B0ACA4", 0.85, 2.0, 0.3, 0.5)


@dataclass(frozen=True)
class SlotBinding:
    slot: int
    slot_name: str
    semantic: str
    params: MaterialParams
    # preset_palette | style_roughness_override | kit_glass |
    # unknown_semantic_fallback
    source: str
    external_asset_path: str = None  # v0: hints only, no paths

    def to_dict(self) -> dict:
        p = self.params
        return {
            "slot": self.slot, "slot_name": self.slot_name,
            "semantic": self.semantic, "source": self.source,
            "base_color_srgb": p.base_color_srgb,
            "roughness": p.roughness, "metallic": p.metallic,
            "triplanar_tile_m": p.triplanar_tile_m,
            "normal_strength": p.normal_strength,
            "weathering_susceptibility":
                p.weathering_susceptibility,
            "transparent": p.transparent, "ior": p.ior,
            "external_asset_hint": p.external_asset_hint,
            "external_asset_path": self.external_asset_path,
        }


@dataclass
class TectonicKit:
    """One style's slot bindings, ready to serialise for a UE
    DataAsset / master-material instance. ``degradations``
    carries every named gap; an empty list means every slot
    bound from a known semantic, not that it looks good."""
    kit_id: str
    style_id: str
    bindings: tuple = ()
    degradations: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "kit_id": self.kit_id, "style_id": self.style_id,
            "bindings": [b.to_dict() for b in self.bindings],
            "degradations": [
                {"kind": d.kind, "element_id": d.element_id,
                 "detail": d.detail}
                for d in self.degradations],
        }


def validate_params(semantic: str, p: MaterialParams) -> list:
    """Reject nonsense by name; never clamp. Returns errors."""
    errs = []
    for name in ("roughness", "metallic", "normal_strength",
                 "weathering_susceptibility"):
        v = getattr(p, name)
        if not math.isfinite(v) or not 0.0 <= v <= 1.0:
            errs.append(f"{semantic}: {name} {v!r} must lie "
                        "in [0, 1]")
    if not math.isfinite(p.triplanar_tile_m) \
            or p.triplanar_tile_m <= 0:
        errs.append(f"{semantic}: triplanar_tile_m "
                    f"{p.triplanar_tile_m!r} must be > 0")
    c = p.base_color_srgb
    if not (isinstance(c, str) and len(c) == 7 and c[0] == "#"
            and all(ch in "0123456789ABCDEFabcdef"
                    for ch in c[1:])):
        errs.append(f"{semantic}: base_color_srgb {c!r} must "
                    "be #RRGGBB")
    if p.transparent:
        if p.ior is None or not 1.3 <= p.ior <= 1.7:
            errs.append(f"{semantic}: transparent material "
                        f"needs ior in [1.3, 1.7], got {p.ior!r}")
    elif p.ior is not None:
        errs.append(f"{semantic}: opaque material must not "
                    "claim refraction (ior set)")
    return errs


def build_tectonic_kit(dna: StyleDNA) -> TectonicKit:
    """Bind a style's palette + glass slot to PBR parameters.

    StyleDNA ``material_roughness`` overrides the registry
    roughness for that palette field and the binding says so.
    Unknown semantics degrade by name with neutral fallback
    parameters; a transparent palette wall is named, not
    silently opaqued.
    """
    degradations = []
    roughness_override = dict(dna.material_roughness)
    bindings = []
    for palette_field, slot in sorted(PALETTE_SLOT.items(),
                                      key=lambda kv: kv[1]):
        semantic = getattr(dna.materials, palette_field)
        params = SEMANTIC_MATERIALS.get(semantic)
        if params is None:
            degradations.append(Degradation(
                "capability_gap", f"tectonic_kit:{semantic}",
                f"semantic material {semantic!r} (palette "
                f"{palette_field}) has no registry parameters; "
                "neutral fallback bound and named, not silent"))
            bindings.append(SlotBinding(
                slot, MATERIAL_SLOTS[slot], semantic, _FALLBACK,
                "unknown_semantic_fallback"))
            continue
        source = "preset_palette"
        if palette_field in roughness_override:
            from dataclasses import replace
            params = replace(
                params,
                roughness=roughness_override[palette_field])
            source = "style_roughness_override"
        if params.transparent and palette_field == "wall":
            degradations.append(Degradation(
                "capability_gap", f"tectonic_kit:{semantic}",
                f"palette wall {semantic!r} is transparent "
                "glass bound on the primary_wall slot; named "
                "so the wall slot is not assumed opaque"))
        bindings.append(SlotBinding(
            slot, MATERIAL_SLOTS[slot], semantic, params, source))
    bindings.append(SlotBinding(
        GLASS_SLOT, MATERIAL_SLOTS[GLASS_SLOT], "glass",
        SEMANTIC_MATERIALS["glass"], "kit_glass"))
    bindings.sort(key=lambda b: b.slot)
    kit = TectonicKit(kit_id=f"tectonic_{dna.id}",
                      style_id=dna.id,
                      bindings=tuple(bindings),
                      degradations=degradations)
    errors = validate_kit(kit)
    if errors:
        raise ValueError("invalid tectonic kit: "
                         + "; ".join(errors))
    return kit


def validate_kit(kit: TectonicKit) -> list:
    """Every compile slot bound exactly once, params sane."""
    errs = []
    slots = [b.slot for b in kit.bindings]
    for slot, name in sorted(MATERIAL_SLOTS.items()):
        if slots.count(slot) != 1:
            errs.append(f"slot {slot} ({name}) bound "
                        f"{slots.count(slot)} times, must be 1")
    for slot in slots:
        if slot not in MATERIAL_SLOTS:
            errs.append(f"unknown material slot {slot!r}")
    for b in kit.bindings:
        if b.slot_name != MATERIAL_SLOTS.get(b.slot):
            errs.append(f"slot {b.slot}: name {b.slot_name!r} "
                        "does not match compile.MATERIAL_SLOTS")
        errs += validate_params(b.semantic, b.params)
    return errs


def kit_for_style_id(style_id: str) -> TectonicKit:
    """Unknown style is an error the caller sees — no silent
    plain fallback (the compile-receipt discipline)."""
    dna = PRESETS.get(style_id)
    if dna is None:
        raise ValueError(
            f"unknown style_id {style_id!r}; known: "
            f"{sorted(PRESETS)}")
    return build_tectonic_kit(dna)


def demo_kits() -> list:
    """The three WP-9 roadmap demo kits, in roadmap order."""
    return [kit_for_style_id(s) for s in DEMO_KIT_STYLE_IDS]


# ------------------------------------------------------------------
# Increment 120: kit bindings travel with the hybrid scene and the
# UE compiler consumes them, instead of guessing colour/roughness
# from semantic-name substrings. What a MaterialInstanceDynamic on
# the engine BasicShapeMaterial can even receive is limited, and
# SetScalarParameterValue on a parameter the parent material does
# not expose silently no-ops in UE — so this receipt says
# "requested", never "applied", and names every parameter that
# still waits for the WP-9 master-material .uasset (which only a
# real UE machine can author/verify; not faked from here).
UE_MID_REQUESTED_PARAMS = ("Color", "Roughness", "Metallic")
UE_MASTER_MATERIAL_PENDING_PARAMS = (
    "triplanar_tile_m", "normal_strength",
    "weathering_susceptibility", "ior", "opacity")


def srgb_hex_to_linear(hex_color: str) -> tuple:
    """#RRGGBB sRGB -> linear RGB floats (UE FLinearColor space).

    The UE heuristic this replaces hand-wrote linear values; the
    kit contract stores sRGB starting albedos, so the conversion
    happens once, here, where it is testable — not per call site.
    """
    errs = validate_params("srgb_hex_to_linear", MaterialParams(
        hex_color, 0.5))
    if errs:
        raise ValueError("; ".join(errs))
    out = []
    for i in (1, 3, 5):
        c = int(hex_color[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045
                   else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(round(v, 6) for v in out)


def ue_mid_application_receipt(kit: TectonicKit) -> dict:
    """Per-slot: what UE will request on the MID vs what is pending.

    ``requested`` is not ``applied``: whether BasicShapeMaterial
    exposes Roughness/Metallic is a UE-side fact this Python
    receipt cannot verify, and a missing parameter no-ops
    silently in UE. Transparent bindings additionally name
    ``opacity`` pending — the kit contract carries no opacity
    value, so none is invented here or in C++.
    """
    slots = []
    for b in kit.bindings:
        p = b.params
        pending = ["triplanar_tile_m", "normal_strength",
                   "weathering_susceptibility"]
        if p.transparent:
            pending += ["ior", "opacity"]
        slots.append({
            "slot": b.slot, "slot_name": b.slot_name,
            "semantic": b.semantic, "source": b.source,
            "transparent": p.transparent,
            "requested": {
                "Color": list(srgb_hex_to_linear(
                    p.base_color_srgb)),
                "Roughness": p.roughness,
                "Metallic": p.metallic,
            },
            "pending_master_material_params": pending,
            # Increment 140: the values those pending parameters
            # will receive once a master material exposes them,
            # keyed by UE parameter name. Opacity stays None:
            # the kit contract carries no opacity value and
            # none is invented to fill the table.
            "master_material_values": master_material_values(p),
        })
    return {
        "kit_id": kit.kit_id, "style_id": kit.style_id,
        "status": "requested_on_basic_shape_mid_unverified_"
                  "until_wp9_master_material_uasset",
        "slots": slots,
        "not_claimed": (
            "requested MID parameters are not proof the parent "
            "material exposes or honours them; triplanar tiling, "
            "normal strength, weathering, refraction IOR and "
            "glass opacity wait for the WP-9 master-material "
            ".uasset authored and verified on a real UE machine"),
    }


def tectonic_kits_for_dnas(dnas, external_asset_mapping=None
                           ) -> tuple:
    """Scene payload kits per actual StyleDNA + degradations.

    Built from the DNA objects the compiler really used — a
    caller-overridden palette or roughness must reach UE, not
    the preset that happens to share the id. Two different DNAs
    claiming one style id in a scene: first wins and the
    conflict is named, never silently merged.

    Increment 156: ``external_asset_mapping`` (semantic -> UE
    asset path, user-declared) is consumed here, not just
    validated (increment 154): valid declared paths travel in
    each binding and ue_mid_application slot so UE can load
    them; unmapped/malformed/conflicting semantics keep the
    kit starting parameters with the fallback named per slot.
    ``None`` (default) leaves the payload exactly as before —
    no mapping was declared, none is implied.
    """
    kits, degradations, seen = {}, [], {}
    for dna in dnas:
        if dna.id in seen:
            if seen[dna.id] != dna:
                degradations.append(Degradation(
                    "capability_gap", f"tectonic_kit:{dna.id}",
                    f"two different StyleDNA objects claim style "
                    f"id {dna.id!r} in one scene; the first "
                    "kit travels, the second is named here and "
                    "its materials are not applied"))
            continue
        seen[dna.id] = dna
        kit = build_tectonic_kit(dna)
        entry = kit.to_dict()
        entry["ue_mid_application"] = ue_mid_application_receipt(kit)
        if external_asset_mapping is not None:
            receipt, ext_degs = \
                external_asset_application_receipt(
                    kit, external_asset_mapping)
            applied = receipt["applied_paths_declared_only"]
            for binding in entry["bindings"]:
                binding["external_asset_path"] = applied.get(
                    binding["semantic"])
            for slot in entry["ue_mid_application"]["slots"]:
                slot["external_asset_path"] = applied.get(
                    slot["semantic"])
                slot["material_source"] = (
                    "external_asset_declared_unverified"
                    if slot["semantic"] in applied else
                    "kit_starting_parameters_named_fallback")
            entry["external_asset_application"] = receipt
            degradations.extend(ext_degs)
        kits[dna.id] = entry
        degradations.extend(kit.degradations)
    return kits, degradations


def tectonic_kits_for_style_ids(style_ids,
                                external_asset_mapping=None
                                ) -> tuple:
    """Preset-id convenience wrapper over tectonic_kits_for_dnas.

    An unknown style id gets no kit entry and a named
    capability_gap — the UE side then falls back to its semantic
    heuristic and must name that fallback in its receipt, rather
    than this layer silently substituting the plain kit.
    """
    kits, degradations = {}, []
    for style_id in style_ids:
        if style_id in kits:
            continue
        dna = PRESETS.get(style_id)
        if dna is None:
            degradations.append(Degradation(
                "capability_gap", f"tectonic_kit:{style_id}",
                f"style_id {style_id!r} has no preset, so no "
                "TectonicKit bindings travel with the scene; UE "
                "material choice for it is heuristic fallback "
                "and must be named as such"))
            continue
        sub_kits, sub_degs = tectonic_kits_for_dnas(
            [dna], external_asset_mapping)
        kits.update(sub_kits)
        degradations.extend(sub_degs)
    return kits, degradations


# ------------------------------------------------------------------
# Increment 140: the WP-9 master-material parameter contract.
#
# The .uasset itself can only be authored and judged on a real UE
# machine (blind-writing binary assets was rejected in increment
# 78). What CAN land here is the exact contract that asset must
# satisfy, so authoring it is a checklist instead of guesswork,
# and a manifest checker that names every gap when UE reports
# what a candidate parent material actually exposes. UE parameter
# names are PascalCase (the names CreateArchitecturalMaterial
# already requests); kit_field names the Python source of the
# value, or None where the kit contract carries no value.
MASTER_MATERIAL_PARAM_CONTRACT = (
    {"ue_name": "Color", "type": "vector",
     "kit_field": "base_color_srgb",
     "required_for": "all",
     "note": "linear RGB, converted once in Python from the "
             "sRGB starting albedo"},
    {"ue_name": "Roughness", "type": "scalar",
     "kit_field": "roughness", "required_for": "all",
     "note": "0..1, StyleDNA material_roughness may override"},
    {"ue_name": "Metallic", "type": "scalar",
     "kit_field": "metallic", "required_for": "all",
     "note": "0..1"},
    {"ue_name": "TriplanarTileM", "type": "scalar",
     "kit_field": "triplanar_tile_m", "required_for": "all",
     "note": "world-space triplanar repeat in metres; the "
             "master material owns the world-aligned mapping, "
             "the kit only declares the scale"},
    {"ue_name": "NormalStrength", "type": "scalar",
     "kit_field": "normal_strength", "required_for": "all",
     "note": "0..1 starting strength for the normal detail "
             "the master material supplies"},
    {"ue_name": "WeatheringSusceptibility", "type": "scalar",
     "kit_field": "weathering_susceptibility",
     "required_for": "all",
     "note": "0..1 how strongly vertex-colour weathering "
             "(weathering.py contract) may bite"},
    {"ue_name": "IOR", "type": "scalar", "kit_field": "ior",
     "required_for": "transparent",
     "note": "refraction index, transparent bindings only; "
             "an opaque master material need not expose it"},
    {"ue_name": "Opacity", "type": "scalar", "kit_field": None,
     "required_for": "transparent",
     "note": "the kit contract carries NO opacity value; the "
             "transparent master material must expose the "
             "parameter and its authored default stands until "
             "a value source is decided — none is invented"},
)


def master_material_values(p: MaterialParams) -> dict:
    """UE-name -> value for the pending master-material params.

    Opacity is present with value None for transparent params so
    the absence is explicit in the payload, not a missing key a
    consumer might fill with a guess.
    """
    values = {
        "TriplanarTileM": p.triplanar_tile_m,
        "NormalStrength": p.normal_strength,
        "WeatheringSusceptibility": p.weathering_susceptibility,
    }
    if p.transparent:
        values["IOR"] = p.ior
        values["Opacity"] = None
    return values


def master_material_contract() -> dict:
    """The authoring checklist for the WP-9 .uasset, as data."""
    return {
        "schema": "parti-master-material-contract-v1",
        "parameters": [dict(e) for e in
                       MASTER_MATERIAL_PARAM_CONTRACT],
        "authoring_boundary": (
            "this contract names the parameters the opaque and "
            "transparent master materials must expose; it does "
            "not create the .uasset, and exposing a parameter "
            "does not prove the material graph honours it "
            "visually — that judgement needs a real UE machine "
            "under Lumen"),
    }


MASTER_MATERIAL_VARIANTS = ("opaque", "transparent", "both")


def _required_for_variant(spec, variant) -> bool:
    if variant == "both":
        return True
    if variant == "transparent":
        return True
    return spec["required_for"] == "all"


def validate_master_material_manifest(declared,
                                      variant="both") -> dict:
    """Check what a candidate parent material exposes.

    ``declared`` is an iterable of {"name", "type"} entries as
    UE would report them (scalar/vector). ``variant`` says which
    master material this is (increment 144): "opaque" requires
    only the required_for="all" parameters — the contract says
    an opaque master need not expose IOR/Opacity, so before
    this it could never be ready; "transparent" requires every
    parameter; "both" (the default, preserving the increment-140
    behaviour) checks one material against the whole contract.
    Missing required parameters, type mismatches on required
    parameters and malformed entries are named; contract
    parameters present but not required for the variant are
    listed with their declared type, not silently dropped and
    not blocking; extra parameters are listed, not an error.
    Status is ready only when every parameter required for the
    variant is present with the right type; anything else is
    incomplete_named, never a silent pass. An unknown variant
    raises ValueError instead of guessing.
    """
    if variant not in MASTER_MATERIAL_VARIANTS:
        raise ValueError(
            f"unknown master material variant {variant!r}; "
            f"expected one of {MASTER_MATERIAL_VARIANTS}")
    seen, malformed = {}, []
    for entry in declared or []:
        if (not isinstance(entry, dict)
                or not isinstance(entry.get("name"), str)
                or entry.get("type") not in ("scalar", "vector")):
            malformed.append(repr(entry))
            continue
        if entry["name"] in seen:
            malformed.append(
                f"duplicate parameter {entry['name']!r}")
            continue
        seen[entry["name"]] = entry["type"]
    missing, mismatched, not_required = [], [], []
    for spec in MASTER_MATERIAL_PARAM_CONTRACT:
        name = spec["ue_name"]
        if not _required_for_variant(spec, variant):
            if name in seen:
                not_required.append({
                    "ue_name": name,
                    "declared_type": seen[name],
                    "contract_type": spec["type"],
                    "required_for": spec["required_for"]})
            continue
        if name not in seen:
            missing.append({
                "ue_name": name, "type": spec["type"],
                "required_for": spec["required_for"]})
        elif seen[name] != spec["type"]:
            mismatched.append({
                "ue_name": name,
                "contract_type": spec["type"],
                "declared_type": seen[name]})
    contract_names = {e["ue_name"]
                      for e in MASTER_MATERIAL_PARAM_CONTRACT}
    extra = sorted(n for n in seen if n not in contract_names)
    ready = not missing and not mismatched and not malformed
    return {
        "schema": "parti-master-material-manifest-v1",
        "variant": variant,
        "status": ("ready_for_kit_values" if ready
                   else "incomplete_named"),
        "missing": missing,
        "type_mismatches": mismatched,
        "malformed_entries": malformed,
        "present_but_not_required_for_variant": not_required,
        "extra_parameters_not_driven_by_kit": extra,
        "not_claimed": (
            "a ready manifest proves the parent material "
            "exposes the named parameters with the right "
            "types; it does not prove the graph uses them, "
            "nor any Lumen visual quality"),
    }


def validate_master_material_pair(opaque_declared,
                                  transparent_declared) -> dict:
    """Check the opaque + transparent master-material pair.

    The WP-9 authoring step produces two parent materials; a
    kit scene needs both (glass slots cannot fall back to the
    opaque master silently). Each side is checked against its
    own variant; the pair is ready only when both are, and the
    incomplete side is named, never averaged away. A side
    passed as None is named missing_manifest, not treated as
    an empty-but-fine manifest.
    """
    sides = {}
    for variant, declared in (("opaque", opaque_declared),
                              ("transparent",
                               transparent_declared)):
        if declared is None:
            sides[variant] = {
                "schema": "parti-master-material-manifest-v1",
                "variant": variant,
                "status": "missing_manifest",
                "missing": [], "type_mismatches": [],
                "malformed_entries": [],
                "present_but_not_required_for_variant": [],
                "extra_parameters_not_driven_by_kit": [],
                "not_claimed": (
                    "no manifest was supplied for this "
                    "variant; nothing about the asset is "
                    "claimed")}
        else:
            sides[variant] = validate_master_material_manifest(
                declared, variant=variant)
    incomplete = [v for v in ("opaque", "transparent")
                  if sides[v]["status"]
                  != "ready_for_kit_values"]
    return {
        "schema": "parti-master-material-pair-v1",
        "status": ("pair_ready_for_kit_values"
                   if not incomplete else "incomplete_named"),
        "incomplete_variants": incomplete,
        "opaque": sides["opaque"],
        "transparent": sides["transparent"],
        "not_claimed": (
            "a ready pair proves both parent materials expose "
            "the parameters their variant requires; it does "
            "not prove either graph uses them, nor any Lumen "
            "visual quality — that needs the real UE machine"),
    }


# ------------------------------------------------------------------
# Increment 154: external-asset (Megascans/Fab) mapping contract.
#
# Increment 78 left external_asset_hint as search keywords and
# external_asset_path always None, with the one-click mapping
# tutorial waiting for a real asset-library round. The paths live
# in the user's UE project, so Python still invents none. What
# lands here is the machine-checkable half of that tutorial: a
# per-demo-kit mapping plan (which semantic, which hint, which
# parent-material variant) and a validator for a user-declared
# semantic -> UE asset path mapping. Unmapped semantics are named
# incomplete, never silently left on the starting parameters;
# unknown semantics and malformed paths are named, never dropped;
# one asset path serving both a transparent and an opaque
# semantic is a named variant conflict (glass cannot quietly
# double as a wall). A ready verdict proves only that every
# required semantic declares a syntactically UE-shaped path — not
# that the asset exists in the project, is licensed, or looks
# right under Lumen; that judgement needs the real UE machine.

def external_asset_mapping_plan(style_ids=DEMO_KIT_STYLE_IDS) -> dict:
    """The mapping worksheet for the WP-9 demo kits, as data.

    One row per kit slot in roadmap order: semantic, search hint,
    transparency and the parent-material variant it needs.
    ``external_asset_path`` stays None and status stays
    ``unmapped_named`` until the user declares a real path from
    their own library and validate_external_asset_mapping checks
    it. An unknown style id raises (kit_for_style_id discipline),
    never a silent plain substitution.
    """
    rows = []
    for style_id in style_ids:
        kit = kit_for_style_id(style_id)
        for b in kit.bindings:
            rows.append({
                "style_id": style_id,
                "slot": b.slot, "slot_name": b.slot_name,
                "semantic": b.semantic,
                "external_asset_hint":
                    b.params.external_asset_hint,
                "transparent": b.params.transparent,
                "required_parent_variant": (
                    "transparent" if b.params.transparent
                    else "opaque"),
                "external_asset_path": None,
                "status": "unmapped_named",
            })
    return {
        "schema": "parti-external-asset-mapping-plan-v1",
        "style_ids": list(style_ids),
        "rows": rows,
        "required_semantics": sorted({r["semantic"]
                                      for r in rows}),
        "not_claimed": (
            "hints are search keywords for the user's own "
            "Megascans/Fab library; no asset path is invented "
            "here, and an unmapped semantic keeps its kit "
            "starting parameters named as such, not as a "
            "mapped external material"),
    }


def _asset_path_problem(path):
    """None if UE-asset-path-shaped, else the named problem.

    UE object paths look like /Game/Materials/M_Brick or
    /Parti/Materials/M_Parti_ArchPBR: leading slash, no
    whitespace, no trailing slash, at least a mount point and a
    name. Existence in the user's project is not checked here
    and is not claimed.
    """
    if not isinstance(path, str) or not path.strip():
        return "path must be a non-empty string"
    if path != path.strip() or any(c.isspace() for c in path):
        return "path must not contain whitespace"
    if not path.startswith("/"):
        return ("path must be a UE object path starting with "
                "'/' (e.g. /Game/...), not a filesystem path")
    if path.endswith("/") or "//" in path:
        return "path must not end with '/' or contain '//'"
    if len([seg for seg in path.split("/") if seg]) < 2:
        return ("path needs at least a mount point and an "
                "asset name (e.g. /Game/M_Brick)")
    return None


def validate_external_asset_mapping(declared,
                                    style_ids=DEMO_KIT_STYLE_IDS
                                    ) -> dict:
    """Check a user-declared semantic -> asset path mapping.

    ``declared`` maps semantic names to UE asset paths from the
    user's own library. Required semantics are those the given
    kits bind (default: the three WP-9 demo kits). Missing
    required semantics, unknown semantics, malformed paths and
    transparent/opaque variant conflicts on one shared path are
    each named; extra known semantics beyond the required set
    are listed, not an error; sharing one path among same-
    variant semantics is listed as reuse, not silently assumed
    intended. Ready only when every required semantic maps to a
    well-formed path with no named problem.
    """
    plan = external_asset_mapping_plan(style_ids)
    required = plan["required_semantics"]
    if not isinstance(declared, dict):
        raise ValueError(
            "external asset mapping must be a dict of "
            f"semantic -> UE asset path, got {declared!r}")
    unknown, malformed, mapped = [], [], {}
    for semantic, path in declared.items():
        if semantic not in SEMANTIC_MATERIALS:
            unknown.append({"semantic": semantic,
                            "declared_path": path})
            continue
        problem = _asset_path_problem(path)
        if problem:
            malformed.append({"semantic": semantic,
                              "declared_path": path,
                              "problem": problem})
            continue
        mapped[semantic] = path
    unmapped = [s for s in required if s not in mapped]
    by_path = {}
    for semantic, path in mapped.items():
        by_path.setdefault(path, []).append(semantic)
    reuse, variant_conflicts = [], []
    for path, semantics in sorted(by_path.items()):
        if len(semantics) < 2:
            continue
        variants = {("transparent"
                     if SEMANTIC_MATERIALS[s].transparent
                     else "opaque") for s in semantics}
        entry = {"external_asset_path": path,
                 "semantics": sorted(semantics)}
        if len(variants) > 1:
            variant_conflicts.append(entry)
        else:
            reuse.append(entry)
    extra = sorted(s for s in mapped if s not in required)
    ready = (not unmapped and not unknown and not malformed
             and not variant_conflicts)
    return {
        "schema": "parti-external-asset-mapping-v1",
        "style_ids": list(style_ids),
        "status": ("mapping_ready_named" if ready
                   else "incomplete_named"),
        "mapped": {s: mapped[s] for s in sorted(mapped)},
        "unmapped_required_semantics": unmapped,
        "unknown_semantics": unknown,
        "malformed_paths": malformed,
        "variant_conflicts": variant_conflicts,
        "shared_path_reuse": reuse,
        "extra_mapped_semantics_not_required": extra,
        "not_claimed": (
            "a ready mapping proves every required semantic "
            "declares a well-formed UE asset path with no "
            "variant conflict; it does not prove the asset "
            "exists in the user's project, is licensed for "
            "use, or looks right under Lumen — that needs "
            "the real UE machine"),
    }


# ------------------------------------------------------------------
# Increment 156: consume the declared mapping into the payload.
#
# Increment 154 validated a user-declared semantic -> asset path
# mapping but nothing consumed it: binding external_asset_path
# stayed None, so UE had no path to load even after a ready
# verdict. This receipt is the consumption half for one kit:
# only well-formed, known, non-conflicting declared paths are
# applied; everything else keeps the kit starting parameters
# and is named per slot, never silently substituted. Applied
# still means declared-unverified (increment 173 renames the
# receipt field to applied_paths_declared_only, schema v2, so
# the name itself cannot be read as verified): existence,
# licence and Lumen
# look are UE-machine facts (checklist section 7), and a UE
# load failure must name its fallback there too.

def external_asset_application_receipt(kit, declared) -> tuple:
    """(receipt, degradations) applying ``declared`` to ``kit``.

    Required semantics are the kit's own bindings (a custom DNA
    may bind semantics no preset plan lists). Unknown semantics,
    malformed paths and transparent/opaque variant conflicts on
    one shared path are named and NOT applied; extra known
    semantics beyond this kit are listed, not applied to slots
    this kit does not have. Unmapped kit semantics degrade by
    name to the kit starting parameters.
    """
    if not isinstance(declared, dict):
        raise ValueError(
            "external asset mapping must be a dict of "
            f"semantic -> UE asset path, got {declared!r}")
    kit_semantics = [b.semantic for b in kit.bindings]
    unknown, malformed, valid = [], [], {}
    for semantic, path in declared.items():
        if semantic not in SEMANTIC_MATERIALS:
            unknown.append({"semantic": semantic,
                            "declared_path": path})
            continue
        problem = _asset_path_problem(path)
        if problem:
            malformed.append({"semantic": semantic,
                              "declared_path": path,
                              "problem": problem})
            continue
        valid[semantic] = path
    by_path = {}
    for semantic, path in valid.items():
        by_path.setdefault(path, []).append(semantic)
    reuse, variant_conflicts, conflicted = [], [], set()
    for path, semantics in sorted(by_path.items()):
        if len(semantics) < 2:
            continue
        variants = {("transparent"
                     if SEMANTIC_MATERIALS[s].transparent
                     else "opaque") for s in semantics}
        entry = {"external_asset_path": path,
                 "semantics": sorted(semantics)}
        if len(variants) > 1:
            variant_conflicts.append(entry)
            conflicted.update(semantics)
        else:
            reuse.append(entry)
    applied = {s: valid[s] for s in sorted(valid)
               if s in kit_semantics and s not in conflicted}
    extra = sorted(s for s in valid
                   if s not in kit_semantics
                   and s not in conflicted)
    slots, degradations = [], []
    for b in kit.bindings:
        path = applied.get(b.semantic)
        slots.append({
            "slot": b.slot, "slot_name": b.slot_name,
            "semantic": b.semantic,
            "external_asset_path": path,
            "material_source": (
                "external_asset_declared_unverified" if path
                else "kit_starting_parameters_named_fallback"),
        })
        if not path:
            degradations.append(Degradation(
                "capability_gap",
                f"tectonic_kit:{kit.style_id}:{b.semantic}",
                f"slot {b.slot} ({b.slot_name}, semantic "
                f"{b.semantic!r}) has no declared-only external "
                "asset path; kit starting parameters travel "
                "named as fallback, not as a mapped external "
                "material"))
    for item in unknown:
        degradations.append(Degradation(
            "capability_gap",
            f"tectonic_kit:{kit.style_id}:{item['semantic']}",
            f"declared external asset semantic "
            f"{item['semantic']!r} is unknown and was not "
            "applied"))
    for item in malformed:
        degradations.append(Degradation(
            "capability_gap",
            f"tectonic_kit:{kit.style_id}:{item['semantic']}",
            f"declared external asset path for "
            f"{item['semantic']!r} is malformed "
            f"({item['problem']}) and was not applied"))
    for item in variant_conflicts:
        degradations.append(Degradation(
            "capability_gap",
            f"tectonic_kit:{kit.style_id}:variant_conflict",
            f"external asset path "
            f"{item['external_asset_path']!r} is declared for "
            f"both transparent and opaque semantics "
            f"{item['semantics']}; none of them applied"))
    applied_slots = sum(1 for s in slots
                        if s["external_asset_path"])
    if applied_slots == len(slots) and not (
            unknown or malformed or variant_conflicts):
        status = "all_slots_external_declared_unverified"
    elif applied_slots:
        status = "partial_external_declared_named_fallback"
    else:
        status = "no_external_path_declared_named_fallback"
    receipt = {
        "schema": "parti-external-asset-application-v2",
        "kit_id": kit.kit_id, "style_id": kit.style_id,
        "status": status,
        "applied_paths_declared_only": applied,
        "slots": slots,
        "unknown_semantics": unknown,
        "malformed_paths": malformed,
        "variant_conflicts": variant_conflicts,
        "shared_path_reuse": reuse,
        "extra_declared_semantics_not_in_kit": extra,
        "not_claimed": (
            "a path in applied_paths_declared_only is "
            "user-declared and unverified: "
            "it does not prove the asset exists in the UE "
            "project, is licensed, loads as a material, or "
            "looks right under Lumen; UE must name any load "
            "failure and its fallback in the compile receipt"),
    }
    return receipt, degradations


# ------------------------------------------------------------------
# Increment 158: UE panel mapping text contract.
#
# Increment 157 wired external_asset_mapping into the compile
# paths and endpoints, but the UE panel had nowhere to type a
# mapping, so a user in the editor still could not declare one.
# The panel gets one multiline text box; this is its format
# contract, mirrored dependency-free in C++
# (PartiExternalAssetMappingText.h) and differential-tested.
# One declaration per line, ``semantic = /Game/...``; blank
# lines and ``#`` comments are skipped and counted. Empty text
# is absent (mapping None, payload unchanged -- distinct from
# the explicit empty object of increment 157). Any malformed
# line, duplicate semantic or malformed path makes the whole
# text invalid_named with every problem listed by line: the
# panel must refuse to send rather than silently drop the bad
# lines and compile with a partial mapping the user did not
# declare. Unknown semantics are NOT rejected here; they pass
# through so the application receipt names them per slot
# (increment 156), exactly as the endpoint boundary does.

def parse_external_asset_mapping_text(text) -> dict:
    """Parse panel mapping text into a named receipt.

    Returns status absent_empty_text (mapping None),
    parsed_named (mapping dict) or invalid_named (mapping
    None, errors listing every bad line). Never coerces,
    never last-wins a duplicate, never drops a bad line.
    """
    if not isinstance(text, str):
        raise ValueError(
            "external asset mapping text must be a string, "
            f"got {text!r}")
    mapping, errors, first_line = {}, [], {}
    skipped = 0
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            skipped += 1
            continue
        if "=" not in line:
            errors.append({
                "line": lineno, "text": raw,
                "problem": ("expected 'semantic = /Game/...' "
                            "with an '=' separator")})
            continue
        semantic, _, path = line.partition("=")
        semantic, path = semantic.strip(), path.strip()
        if not semantic or any(c.isspace() for c in semantic):
            errors.append({
                "line": lineno, "text": raw,
                "problem": ("semantic name must be one "
                            "non-empty token without "
                            f"whitespace, got {semantic!r}")})
            continue
        problem = _asset_path_problem(path)
        if problem:
            errors.append({"line": lineno, "text": raw,
                           "problem": problem})
            continue
        if semantic in mapping:
            errors.append({
                "line": lineno, "text": raw,
                "problem": (
                    f"duplicate semantic {semantic!r} "
                    f"(first declared on line "
                    f"{first_line[semantic]}); refusing to "
                    "silently keep either declaration")})
            continue
        mapping[semantic] = path
        first_line[semantic] = lineno
    if errors:
        status, declared = "invalid_named", None
    elif mapping:
        status, declared = "parsed_named", dict(mapping)
    else:
        status, declared = "absent_empty_text", None
    return {
        "schema": "parti-external-asset-mapping-text-v1",
        "status": status,
        "mapping": declared,
        "declared_semantics": sorted(mapping),
        "errors": errors,
        "skipped_blank_or_comment_lines": skipped,
        "not_claimed": (
            "parsing proves only the text is well-formed "
            "declarations; unknown semantics, asset existence, "
            "licence and Lumen look are named downstream by "
            "the application receipt and the real UE machine, "
            "and invalid text must not be sent at all"),
    }


def external_asset_mapping_text_template(
        style_ids=DEMO_KIT_STYLE_IDS) -> str:
    """Commented worksheet text for the panel text box.

    One commented line per required semantic of the given
    kits, path side left empty for the user's own library;
    no asset path is invented. As-is it parses to
    absent_empty_text, so pasting the template alone declares
    nothing.
    """
    plan = external_asset_mapping_plan(style_ids)
    lines = [
        "# Parti external asset mapping (WP-9): one line per",
        "# semantic, uncomment and fill with a path from your",
        "# own UE project, e.g. brick_red = /Game/Materials/M_Brick",
        "# Empty text declares no mapping; a malformed line",
        "# refuses the whole send, named by line.",
    ]
    lines += [f"# {s} = " for s in plan["required_semantics"]]
    return "\n".join(lines) + "\n"

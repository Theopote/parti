"""Visual Critique & Confirmation-Gated Proposal Orchestrator (M3 Foundation).

Implements Parti's architectural critique discipline:
1. **Itemized Rubric Only**: Evaluates 5 separate architectural dimensions
   (massing_proportion, daylight_fenestration, style_tectonic_fidelity,
   site_integration, circulation_logic) — NEVER collapses them into a
   single merged ``overall_score``.
2. **Read-Only Second Opinion + Confirmation Gate**: Critique produces
   structured ``CritiqueProposal`` objects (``requires_confirmation=True``).
   Nothing mutates the scene until the architect explicitly confirms a
   proposal ID via ``/v1/critique/apply``.
3. **Honest Provenance**: Labels whether the critique came from a live
   multimodal vision model (``vision_llm``) or the deterministic
   geometry/style audit (``deterministic_audit``).
4. **No Silent Fallback**: An unknown style/typology, malformed or
   unreviewed degradation kinds, and captures the deterministic audit
   did not inspect are all named in ``degradation_notes``; no dimension
   reports ``strong`` for input it never actually reviewed.
5. **Gene-Aware Style Self-Evaluation** (increment 54): the style
   dimension audits against the style's culture-gene set
   (``parti.style_genes``), not just preset fields. Expressed /
   partial / gap genes are listed separately in ``gene_audit``; a
   style with gap genes never reports ``strong``, and gap genes get
   no proposal -- they are engine capability gaps that neither
   ``switch_style`` nor ``adjust_seed`` can close, so offering one
   would be a fake fix. Design-choice findings keep their
   confirmation-gated proposals; capability findings stay named.
6. **L1-L4 Labels, Not Gates** (increment 125): dimensions carry
   one primary L1-L4 presentation label each
   (``parti.aesthetic_taxonomy``); the external hard-gate reading
   and any layer roll-up status/score are rejected by name.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional

from .aesthetic_taxonomy import group_dimensions_by_layer
from .ir import DOCUMENT_SCHEMA_VERSION
from .style import PRESETS
from .style_genes import STYLE_GENE_SETS, genes_for_style
from .typology import TYPOLOGIES

CRITIQUE_DIMENSIONS = (
    "massing_proportion",
    "daylight_fenestration",
    "style_tectonic_fidelity",
    "site_integration",
    "circulation_logic",
)

# Capture views the UE side is contracted to supply. Anything else is
# named in the report instead of being silently counted as evidence.
KNOWN_CAPTURE_VIEWS = ("hero_south", "courtyard", "aerial_nw",
                       "interior_living")

# Degradation kinds (parti.ir.Degradation) each dimension actually
# reviews. Kinds outside every set are listed as unreviewed in the
# report notes -- never dropped, and a dimension never claims a clean
# bill for kinds it did not look at.
SITE_DEGRADATION_KINDS = frozenset({"site_overflow"})
DAYLIGHT_DEGRADATION_KINDS = frozenset({"no_daylight"})
CIRCULATION_DEGRADATION_KINDS = frozenset({
    "adjacency_missed", "unreachable", "stair_missing",
    "stair_unreachable", "room_missing",
})
REVIEWED_DEGRADATION_KINDS = (SITE_DEGRADATION_KINDS
                              | DAYLIGHT_DEGRADATION_KINDS
                              | CIRCULATION_DEGRADATION_KINDS)


@dataclass(frozen=True)
class CameraCaptureRef:
    view_name: str               # hero_south | courtyard | aerial_nw | interior_living
    image_path: str = ""
    semantic_tags: tuple = ()


@dataclass(frozen=True)
class DimensionAudit:
    dimension: str               # one of CRITIQUE_DIMENSIONS
    status: str                  # strong | acceptable | needs_attention
    note: str


@dataclass(frozen=True)
class CritiqueProposal:
    id: str
    dimension: str
    summary: str
    action: str                  # change_typology | switch_style | adjust_seed
    args: dict
    requires_confirmation: bool = True


@dataclass
class CritiqueReport:
    schema_version: str
    session_id: str
    source: str                  # deterministic_audit | vision_llm
    scene_name: str
    captures_received: int
    dimensions: list             # list[DimensionAudit] — never merged into one grade
    proposals: list              # list[CritiqueProposal]
    degradation_notes: list = field(default_factory=list)
    # Structured style-gene audit for the AI architect / panel:
    # {style_id, gene_set, expressed[], partial[], gap[]} with
    # {id, name_zh} entries (gap entries also carry gap_note), or
    # gene_set=None when the style has no gene set. None only when
    # the style_id itself is unknown (nothing was audited).
    gene_audit: Optional[dict] = None
    # Increment 125: L1-L4 presentation labels grouping the five
    # dimensions (exactly one primary layer each, member
    # statuses verbatim, no layer status/score/gate).  Filled by
    # run_architectural_critique; None only for hand-built reports
    # that never went through it.
    dimension_layers: Optional[dict] = None

    def to_dict(self) -> dict:
        return asdict(self)


def run_architectural_critique(
    session_id: str,
    scene_name: str,
    typology: str,
    style_id: str,
    captures: Optional[list[CameraCaptureRef]] = None,
    degradations: Optional[list[dict]] = None,
) -> CritiqueReport:
    """Run an itemized, read-only architectural critique with confirmable proposals."""
    caps = captures or []
    # Malformed degradation entries (non-dict, missing/blank kind) are
    # counted and named below, not silently skipped.
    deg_kinds: list[str] = []
    malformed_degs = 0
    for d in degradations or []:
        kind = d.get("kind") if isinstance(d, dict) else None
        if isinstance(kind, str) and kind.strip():
            deg_kinds.append(kind)
        else:
            malformed_degs += 1
    known_style = style_id in PRESETS
    dna = PRESETS[style_id] if known_style else PRESETS["plain"]

    dims: list[DimensionAudit] = []
    proposals: list[CritiqueProposal] = []
    notes: list[str] = []
    gene_audit: Optional[dict] = None
    if not known_style:
        notes.append(
            f"Unknown style_id {style_id!r}; audited against the neutral "
            f"'plain' preset instead. Known styles: "
            f"{', '.join(sorted(PRESETS))}.")
    if malformed_degs:
        notes.append(
            f"{malformed_degs} degradation entr"
            f"{'y was' if malformed_degs == 1 else 'ies were'} malformed "
            f"(not an object with a non-empty 'kind') and could not be "
            f"reviewed.")
    unreviewed: dict[str, int] = {}
    for kind in deg_kinds:
        if kind not in REVIEWED_DEGRADATION_KINDS:
            unreviewed[kind] = unreviewed.get(kind, 0) + 1
    if unreviewed:
        listing = ", ".join(f"{k} x{v}" for k, v in sorted(unreviewed.items()))
        notes.append(
            f"Degradation kind(s) not reviewed by any critique dimension: "
            f"{listing}. They remain open findings, not a clean bill.")

    # 1. Massing & proportion
    if typology not in TYPOLOGIES:
        dims.append(DimensionAudit(
            "massing_proportion", "needs_attention",
            f"Unknown typology {typology!r}; massing was not audited. "
            f"Known typologies: {', '.join(TYPOLOGIES)}."))
    elif typology == "bar":
        dims.append(DimensionAudit(
            "massing_proportion", "acceptable",
            "Single bar volume is compact but creates no sheltered outdoor courtyard space."))
        proposals.append(CritiqueProposal(
            id="prop_courtyard_upgrade",
            dimension="massing_proportion",
            summary="Upgrade bar massing to U-courtyard to frame a sunny outdoor court.",
            action="change_typology",
            args={"typology": "u_courtyard"},
        ))
    else:
        dims.append(DimensionAudit(
            "massing_proportion", "strong",
            f"Multi-volume '{typology}' parti establishes clear spatial hierarchy and outdoor negative space."))

    # 2. Daylight & fenestration
    wwr = dna.window_ratio_target
    daylight_degs = [k for k in deg_kinds if k in DAYLIGHT_DEGRADATION_KINDS]
    if daylight_degs:
        dims.append(DimensionAudit(
            "daylight_fenestration", "needs_attention",
            f"{len(daylight_degs)} room(s) reported with no daylight "
            f"(no_daylight), regardless of style '{dna.id}' target WWR "
            f"({wwr:.0%})."))
    elif wwr < 0.20:
        dims.append(DimensionAudit(
            "daylight_fenestration", "needs_attention",
            f"Style '{dna.id}' target WWR ({wwr:.0%}) is restrained; verify deep rooms receive adequate daylight."))
    else:
        dims.append(DimensionAudit(
            "daylight_fenestration", "strong",
            f"Style '{dna.id}' target WWR ({wwr:.0%}) with reveal depth {dna.wall_reveal_depth_m:.2f}m balances daylight and shadow."))

    # 3. Style tectonic fidelity
    if not known_style:
        # No switch_style proposal here: fix the unknown id first, the
        # audit above ran against 'plain' only as a named fallback.
        dims.append(DimensionAudit(
            "style_tectonic_fidelity", "needs_attention",
            f"Style {style_id!r} is not a known preset, so no tectonic "
            f"grammar could be audited; figures above use 'plain'."))
    elif dna.id == "plain":
        # plain has no gene set by design (it must not borrow one);
        # gene_audit says so instead of implying a clean audit.
        gene_audit = {"style_id": dna.id, "gene_set": None,
                      "expressed": [], "partial": [], "gap": []}
        dims.append(DimensionAudit(
            "style_tectonic_fidelity", "needs_attention",
            "Using neutral 'plain' preset; no regional tectonic grammar (cornice, louvers, columns) is expressed, and 'plain' has no culture-gene set to audit against."))
        proposals.append(CritiqueProposal(
            id="prop_apply_neo_chinese",
            dimension="style_tectonic_fidelity",
            summary="Apply 'neo_chinese' Style DNA for curved eaves, timber columns, and courtyard shading.",
            action="switch_style",
            args={"style_id": "neo_chinese"},
        ))
    else:
        genes = genes_for_style(dna.id)
        preset_note = (f"Style '{dna.id}' expresses roof={dna.roof}, "
                       f"eave={dna.eave_depth_m:.2f}m, "
                       f"shading={dna.shading_type}.")
        if genes is None:
            # A preset without a gene set cannot claim tectonic
            # fidelity beyond its own fields.
            gene_audit = {"style_id": dna.id, "gene_set": None,
                          "expressed": [], "partial": [], "gap": []}
            dims.append(DimensionAudit(
                "style_tectonic_fidelity", "needs_attention",
                preset_note + f" No culture-gene set exists yet for "
                f"'{dna.id}', so fidelity beyond preset fields was "
                f"not audited."))
        else:
            by_cap = {cap: [g for g in genes if g.capability == cap]
                      for cap in ("expressed", "partial", "gap")}
            gene_audit = {
                "style_id": dna.id,
                "gene_set": STYLE_GENE_SETS[dna.id],
                "expressed": [{"id": g.id, "name_zh": g.name_zh}
                              for g in by_cap["expressed"]],
                "partial": [{"id": g.id, "name_zh": g.name_zh}
                            for g in by_cap["partial"]],
                "gap": [{"id": g.id, "name_zh": g.name_zh,
                         "gap_note": g.gap_note}
                        for g in by_cap["gap"]],
            }
            counts = (f"gene audit ({gene_audit['gene_set']}, "
                      f"{len(genes)} genes): "
                      f"{len(by_cap['expressed'])} expressed / "
                      f"{len(by_cap['partial'])} partial / "
                      f"{len(by_cap['gap'])} gap")
            if by_cap["gap"]:
                gap_names = ", ".join(
                    f"{g.id}（{g.name_zh}）" for g in by_cap["gap"])
                # Gap genes are engine capability gaps: no
                # switch_style/adjust_seed proposal can close them,
                # so none is offered -- naming them is the finding.
                notes.append(
                    f"Style gene gap(s) for '{dna.id}': {gap_names}. "
                    f"These are engine capability gaps; no critique "
                    f"proposal is offered for them because neither "
                    f"switch_style nor adjust_seed can close them.")
                status = ("acceptable" if by_cap["expressed"]
                          else "needs_attention")
                dims.append(DimensionAudit(
                    "style_tectonic_fidelity", status,
                    preset_note + f" {counts}; gap genes: {gap_names}."))
            elif by_cap["partial"]:
                dims.append(DimensionAudit(
                    "style_tectonic_fidelity", "acceptable",
                    preset_note + f" {counts}; partial genes are "
                    f"listed in gene_audit, none fully expressed "
                    f"beyond the expressed set."))
            else:
                dims.append(DimensionAudit(
                    "style_tectonic_fidelity", "strong",
                    preset_note + f" {counts}."))
        if dna.unsupported_traits:
            notes.append(f"Style traits still uncompiled: {', '.join(dna.unsupported_traits)}")

    # 4. Site integration (reviews site_overflow only; other kinds are
    # named as unreviewed above rather than implied clean here)
    site_degs = [k for k in deg_kinds if k in SITE_DEGRADATION_KINDS]
    if site_degs:
        dims.append(DimensionAudit(
            "site_integration", "needs_attention",
            f"{len(site_degs)} site_overflow finding(s) reported in degradations."))
    else:
        dims.append(DimensionAudit(
            "site_integration", "strong",
            "No site_overflow degradations reported (the only site kind "
            "this dimension reviews)."))

    # 5. Circulation logic
    adj_degs = [k for k in deg_kinds if k in CIRCULATION_DEGRADATION_KINDS]
    if adj_degs:
        dims.append(DimensionAudit(
            "circulation_logic", "needs_attention",
            f"{len(adj_degs)} circulation shortfall(s) "
            f"({', '.join(sorted(set(adj_degs)))}); consider testing next layout seed."))
        proposals.append(CritiqueProposal(
            id="prop_next_seed",
            dimension="circulation_logic",
            summary="Explore next deterministic solver seed to improve room adjacency.",
            action="adjust_seed",
            args={"seed_delta": 1},
        ))
    else:
        dims.append(DimensionAudit(
            "circulation_logic", "strong",
            "No adjacency/connectivity/stair/room-missing degradations "
            "reported (the kinds this dimension reviews)."))

    if not caps:
        notes.append("No UE viewport captures supplied; audit ran on IR & StyleDNA semantics only.")
    else:
        # Honest provenance: this deterministic audit never opens the
        # images. Counting captures must not imply a vision review ran.
        notes.append(
            f"{len(caps)} capture(s) received but NOT inspected: this is "
            f"the deterministic audit, no vision model looked at the "
            f"images. Views: {', '.join(c.view_name for c in caps)}.")
        missing_path = [c.view_name for c in caps if not c.image_path]
        if missing_path:
            notes.append(
                f"Capture(s) without an image_path: "
                f"{', '.join(missing_path)}.")
        unknown_views = sorted({c.view_name for c in caps
                                if c.view_name not in KNOWN_CAPTURE_VIEWS})
        if unknown_views:
            notes.append(
                f"Unrecognized capture view name(s): "
                f"{', '.join(unknown_views)} (known: "
                f"{', '.join(KNOWN_CAPTURE_VIEWS)}).")

    return CritiqueReport(
        schema_version=DOCUMENT_SCHEMA_VERSION,
        session_id=session_id,
        source="deterministic_audit",
        scene_name=scene_name,
        captures_received=len(caps),
        dimensions=dims,
        proposals=proposals,
        degradation_notes=notes,
        gene_audit=gene_audit,
        dimension_layers=group_dimensions_by_layer(dims),
    )

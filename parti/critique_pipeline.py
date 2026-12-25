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
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional

from .ir import DOCUMENT_SCHEMA_VERSION
from .style import PRESETS
from .typology import TYPOLOGIES

CRITIQUE_DIMENSIONS = (
    "massing_proportion",
    "daylight_fenestration",
    "style_tectonic_fidelity",
    "site_integration",
    "circulation_logic",
)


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
    degs = degradations or []
    dna = PRESETS.get(style_id) or PRESETS["plain"]

    dims: list[DimensionAudit] = []
    proposals: list[CritiqueProposal] = []
    notes: list[str] = []

    # 1. Massing & proportion
    if typology == "bar":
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
    if wwr < 0.20:
        dims.append(DimensionAudit(
            "daylight_fenestration", "needs_attention",
            f"Style '{dna.id}' target WWR ({wwr:.0%}) is restrained; verify deep rooms receive adequate daylight."))
    else:
        dims.append(DimensionAudit(
            "daylight_fenestration", "strong",
            f"Style '{dna.id}' target WWR ({wwr:.0%}) with reveal depth {dna.wall_reveal_depth_m:.2f}m balances daylight and shadow."))

    # 3. Style tectonic fidelity
    if dna.id == "plain":
        dims.append(DimensionAudit(
            "style_tectonic_fidelity", "needs_attention",
            "Using neutral 'plain' preset; no regional tectonic grammar (cornice, louvers, columns) is expressed."))
        proposals.append(CritiqueProposal(
            id="prop_apply_neo_chinese",
            dimension="style_tectonic_fidelity",
            summary="Apply 'neo_chinese' Style DNA for curved eaves, timber columns, and courtyard shading.",
            action="switch_style",
            args={"style_id": "neo_chinese"},
        ))
    else:
        dims.append(DimensionAudit(
            "style_tectonic_fidelity", "strong",
            f"Style '{dna.id}' expresses roof={dna.roof}, eave={dna.eave_depth_m:.2f}m, shading={dna.shading_type}."))
        if dna.unsupported_traits:
            notes.append(f"Style traits still uncompiled: {', '.join(dna.unsupported_traits)}")

    # 4. Site integration
    site_degs = [d for d in degs if d.get("kind") in ("site_overflow",)]
    if site_degs:
        dims.append(DimensionAudit(
            "site_integration", "needs_attention",
            f"{len(site_degs)} site constraint finding(s) reported in degradations."))
    else:
        dims.append(DimensionAudit(
            "site_integration", "strong",
            "No site overflow or spacing degradations reported."))

    # 5. Circulation logic
    adj_degs = [d for d in degs if d.get("kind") in ("adjacency_missed", "unreachable")]
    if adj_degs:
        dims.append(DimensionAudit(
            "circulation_logic", "needs_attention",
            f"{len(adj_degs)} room adjacency/connectivity shortfall(s); consider testing next layout seed."))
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
            "Room circulation and adjacencies show zero reported shortfalls."))

    if not caps:
        notes.append("No UE viewport captures supplied; audit ran on IR & StyleDNA semantics only.")

    return CritiqueReport(
        schema_version=DOCUMENT_SCHEMA_VERSION,
        session_id=session_id,
        source="deterministic_audit",
        scene_name=scene_name,
        captures_received=len(caps),
        dimensions=dims,
        proposals=proposals,
        degradation_notes=notes,
    )

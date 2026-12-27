"""Per-design partial-gene expression signals (increment 101).

Candidate n of the AI-architect reasoning line. Increment 100
recorded consulted-but-unnamed partial focus genes as
``unnamed_no_evidence``: deepened-or-ignored could not be
distinguished because gene ``capability`` is a static
classification of the gene set, not a measurement of one
design. This module inventories which partial genes *do* have
a per-design, deterministic signal in the compiled scene, and
lands that one signal class: compiled-scene emission.

A partial gene has a scene-emission signal only when the
hybrid compiler emits a named artefact for the gene's
expressed part -- a profile sweep kind (``lattice_screen``,
``eave_bracket``, ``perimeter_gallery``, ``diagonal_strut``,
``panel_joint``), a kit instance tag/role (``window_arched``,
``window_pointed_arch``, ``window_ribbon``,
``abstracted_chiwen``, ``column``), or a shell face
``semantic_id`` marker (``:loggia_``). Each registered signal
states its scope: the part of the gene the emission evidences,
which is never the whole gene (the gene stays partial; its
``gap_note`` still names what is missing).

Generic channels are deliberately NOT signals, because they
fire for nearly every style and would misattribute: the
``cornice`` sweep does not evidence classical
``entablature_cornice``, a solid ``plinth`` face does not
evidence southeast-asian ``stilt_raised_living`` (the gene's
own gap_note says the solid plinth must not pose as open
stilts), and ``accent_light`` instances do not evidence
art-deco ``night_lighting_crown``. Partial genes without a
registered signal are classified ``no_scene_signal``: their
``parti_fields`` are preset parameters or spatial/material
semantics with no per-design measurement, so only a dedicated
planner self-report channel (a new LLM output field, its own
increment) could evidence deepening them.

Honesty boundary, stated in every receipt: emission evidences
that the gene's emitted part is present in *this* compiled
design. It does not evidence that the planner deepened the
gene -- emission is driven by the style preset and typology,
which the LLM program does not set -- and absence evidences
only that nothing was emitted (refused, suppressed, or not
applicable; matching degradations are listed when they name
the feature). The increment-100 disposition states are
unchanged: ``unnamed_no_evidence`` is not rewritten by an
emission count.
"""
from __future__ import annotations

from .style_genes import GENE_SETS, STYLE_GENE_SETS

# (gene_set, gene_id) -> signal spec. ``channel`` is where the
# compiler emits; ``match`` is the exact kind/tag/role/marker;
# ``scope`` is the part of the gene the emission evidences;
# ``degradation_keywords`` find degradation details that name
# this feature when emission was refused or suppressed.
EMISSION_SIGNALS = {
    ("chinese", "dougong_bracket"): {
        "channel": "sweep_kind", "match": "eave_bracket",
        "scope": "abstracted stepped bracket sweeps on the "
                 "north/south column-head lines only; east/west "
                 "and corner sets, ang/shuatou and colour "
                 "painting remain unbuilt (gene gap_note)",
        "degradation_keywords": ("bracket", "dougong"),
    },
    ("chinese", "facade_bay_detail"): {
        "channel": "sweep_kind", "match": "lattice_screen",
        "scope": "vertical lattice bars with named spacing/"
                 "porosity only; lattice patterns and openable "
                 "sashes remain unbuilt",
        "degradation_keywords": ("lattice",),
    },
    ("chinese", "corridor_gallery"): {
        "channel": "sweep_kind", "match": "perimeter_gallery",
        "scope": "ground-floor south/east/west eave gallery "
                 "only; courtyard-linking, north and upper "
                 "galleries remain unbuilt",
        "degradation_keywords": ("gallery",),
    },
    ("chinese", "ridge_ornament"): {
        "channel": "instance_kit_tag",
        "match": "abstracted_chiwen",
        "scope": "ridge-end anchor instances only; no ridge "
                 "ornament geometry backend exists",
        "degradation_keywords": ("chiwen", "ridge ornament"),
    },
    ("kyoto_machiya", "koshi_lattice"): {
        "channel": "sweep_kind", "match": "lattice_screen",
        "scope": "vertical timber lattice bars only; one-way "
                 "visibility and openable lattice sections "
                 "remain unmodelled",
        "degradation_keywords": ("lattice", "koshi"),
    },
    ("classical", "arched_openings"): {
        "channel": "instance_kit_tag", "match": "window_arched",
        "scope": "round-arch window assemblies only; Palladian "
                 "triple openings, continuous arcades and "
                 "arched doors remain unbuilt",
        "degradation_keywords": ("arch",),
    },
    ("mediterranean_villa", "loggia_threshold"): {
        "channel": "face_semantic_contains", "match": ":loggia_",
        "scope": "south recessed loggia faces only; "
                 "courtyard/west loggias and plan-level "
                 "connectivity remain unbuilt",
        "degradation_keywords": ("loggia",),
    },
    ("mediterranean_villa", "arched_openings"): {
        "channel": "instance_kit_tag", "match": "window_arched",
        "scope": "round-arch window assemblies only; loggia/"
                 "door arches and masonry construction remain "
                 "unbuilt",
        "degradation_keywords": ("arch",),
    },
    ("ando_concrete", "slit_openings_low_wwr"): {
        "channel": "instance_kit_tag", "match": "window_ribbon",
        "scope": "ribbon-tagged window assemblies (preset "
                 "opening aspect) only; no slit-opening "
                 "geometry or per-room daylight check exists",
        "degradation_keywords": ("slit", "ribbon"),
    },
    ("high_tech", "exposed_trusses_tie_rods"): {
        "channel": "sweep_kind", "match": "diagonal_strut",
        "scope": "alternating diagonal struts on north/south "
                 "facades only; east/west facades, trusses, "
                 "tie rods and nodes remain unbuilt, and the "
                 "section is a magnitude, not a structural "
                 "calculation",
        "degradation_keywords": ("strut", "truss"),
    },
    ("high_tech", "industrial_kit_of_parts"): {
        "channel": "sweep_kind", "match": "panel_joint",
        "scope": "panel joint lines at the declared module "
                 "only; no parts list, connection nodes or "
                 "replacement paths exist",
        "degradation_keywords": ("panel joint",),
    },
    ("islamic_courtyard", "iwan_threshold"): {
        "channel": "face_semantic_contains", "match": ":loggia_",
        "scope": "recessed hall faces only; no barrel vault, "
                 "full-span opening or four-iwan axis exists",
        "degradation_keywords": ("loggia", "iwan"),
    },
    ("islamic_courtyard", "pointed_arch_structure"): {
        "channel": "instance_kit_tag",
        "match": "window_pointed_arch",
        "scope": "pointed-arch window assemblies only; "
                 "four-centred/horseshoe arches and arched "
                 "doors remain unbuilt, not a structural "
                 "calculation",
        "degradation_keywords": ("arch",),
    },
    ("islamic_courtyard", "mashrabiya_screen"): {
        "channel": "sweep_kind", "match": "lattice_screen",
        "scope": "flat lattice bars only; projecting bay "
                 "volume, density gradient and turned-wood "
                 "members remain unbuilt",
        "degradation_keywords": ("lattice", "mashrabiya"),
    },
    ("gothic_stone", "pointed_arch_thrust"): {
        "channel": "instance_kit_tag",
        "match": "window_pointed_arch",
        "scope": "pointed-arch window assemblies only; "
                 "multi-centred arches and arched doors "
                 "remain unbuilt, not a structural "
                 "calculation",
        "degradation_keywords": ("arch",),
    },
    ("southeast_asian_tropical", "veranda_threshold"): {
        "channel": "sweep_kind", "match": "perimeter_gallery",
        "scope": "ground-floor perimeter gallery only; "
                 "furniture/activity semantics, plan "
                 "connectivity and north wrap remain unbuilt",
        "degradation_keywords": ("gallery", "veranda"),
    },
    ("southeast_asian_tropical", "timber_post_frame"): {
        "channel": "instance_role", "match": "column",
        "scope": "column instances on the volume path only; "
                 "mortise-and-tenon joints and column-grid "
                 "solving remain unbuilt, not a structural "
                 "calculation",
        "degradation_keywords": ("column",),
    },
    ("southeast_asian_tropical",
     "louvered_operable_openings"): {
        "channel": "sweep_kind", "match": "lattice_screen",
        "scope": "vertical timber louver bars only; adjustable "
                 "angle, sliding sashes and insect screens "
                 "remain unbuilt",
        "degradation_keywords": ("lattice", "louver"),
    },
    ("brutalist_monolith", "repeated_bay_relief_grid"): {
        "channel": "sweep_kind", "match": "panel_joint",
        "scope": "panel joint lines at the declared module "
                 "only; balcony recesses and precast-unit "
                 "geometry remain unbuilt",
        "degradation_keywords": ("panel joint",),
    },
}

_NO_SIGNAL_REASON = (
    "no registered compiled-scene emission signal; the gene's "
    "parti_fields are preset parameters or spatial/material "
    "semantics with no per-design measurement, so only a "
    "dedicated planner self-report channel could evidence "
    "deepening it")


def _partial_genes():
    for gene_set, genes in GENE_SETS.items():
        for gene in genes:
            if gene.capability == "partial":
                yield gene_set, gene


def inventory_partial_gene_signals() -> list:
    """Classify every partial gene by signal availability.

    Raises by name if the registry names a gene that is not a
    current partial gene -- a stale registry must not silently
    claim a signal for a gene that moved or was reclassified.
    """
    partial_keys = {(gs, g.id) for gs, g in _partial_genes()}
    stale = sorted(set(EMISSION_SIGNALS) - partial_keys)
    if stale:
        raise ValueError(
            f"emission signal registry names non-partial or "
            f"unknown gene(s) {stale}; refusing a stale "
            f"inventory")
    rows = []
    for gene_set, gene in _partial_genes():
        spec = EMISSION_SIGNALS.get((gene_set, gene.id))
        if spec is not None:
            rows.append({
                "gene_set": gene_set, "gene_id": gene.id,
                "dimension": gene.dimension,
                "signal_class": "scene_emission",
                "channel": spec["channel"],
                "match": spec["match"],
                "scope": spec["scope"],
            })
        else:
            rows.append({
                "gene_set": gene_set, "gene_id": gene.id,
                "dimension": gene.dimension,
                "signal_class": "no_scene_signal",
                "channel": None, "match": None,
                "scope": _NO_SIGNAL_REASON,
            })
    return rows


def _scene_counts(scene) -> dict:
    """Emission counts by channel/match; malformed scene refused."""
    for attr in ("sweeps", "instances", "shells"):
        if not isinstance(getattr(scene, attr, None), list):
            raise ValueError(
                f"scene.{attr} must be a list to check gene "
                f"expression, got "
                f"{type(getattr(scene, attr, None)).__name__}")
    counts = {"sweep_kind": {}, "instance_kit_tag": {},
              "instance_role": {}, "face_semantic_contains": {}}
    for sweep in scene.sweeps:
        kind = getattr(sweep, "kind", None)
        if isinstance(kind, str):
            counts["sweep_kind"][kind] = (
                counts["sweep_kind"].get(kind, 0) + 1)
    for inst in scene.instances:
        for channel, attr in (("instance_kit_tag", "kit_tag"),
                              ("instance_role",
                               "semantic_role")):
            value = getattr(inst, attr, None)
            if isinstance(value, str):
                counts[channel][value] = (
                    counts[channel].get(value, 0) + 1)
    markers = {spec["match"] for spec in EMISSION_SIGNALS.values()
               if spec["channel"] == "face_semantic_contains"}
    for marker in markers:
        counts["face_semantic_contains"][marker] = sum(
            1 for shell in scene.shells
            for face in getattr(shell, "faces", [])
            if marker in str(getattr(face, "semantic_id", "")))
    return counts


def partial_gene_expression_receipt(style_id: str, scene,
                                    degradations=()) -> dict:
    """Per-partial-gene emission check for one compiled design.

    Three states, never merged: ``emitted`` (the registered
    artefact is in this scene, count given), ``not_emitted``
    (signal exists, count zero), ``no_scene_signal`` (no
    per-design measurement exists; self-report channel only).
    Degradation details naming the feature are listed so a
    refusal/suppression is distinguishable from silence.
    """
    gene_set = STYLE_GENE_SETS.get(style_id)
    if gene_set is None:
        return {
            "style_id": style_id, "gene_set": None,
            "genes": [],
            "counts": {"emitted": 0, "not_emitted": 0,
                       "no_scene_signal": 0},
            "note": (f"style {style_id!r} has no gene set; "
                     f"no partial-gene expression was checked "
                     f"and none is implied"),
        }
    counts_by_channel = _scene_counts(scene)
    details = [str(getattr(d, "detail", ""))
               for d in (degradations or ())]
    rows = []
    counts = {"emitted": 0, "not_emitted": 0,
              "no_scene_signal": 0}
    for gene in GENE_SETS[gene_set]:
        if gene.capability != "partial":
            continue
        spec = EMISSION_SIGNALS.get((gene_set, gene.id))
        if spec is None:
            counts["no_scene_signal"] += 1
            rows.append({
                "gene_id": gene.id, "status": "no_scene_signal",
                "channel": None, "match": None, "count": None,
                "scope": _NO_SIGNAL_REASON,
                "degradation_mentions": [],
            })
            continue
        count = counts_by_channel[spec["channel"]].get(
            spec["match"], 0)
        status = "emitted" if count else "not_emitted"
        counts[status] += 1
        mentions = [d for d in details
                    if any(k in d.lower()
                           for k in spec["degradation_keywords"])]
        rows.append({
            "gene_id": gene.id, "status": status,
            "channel": spec["channel"], "match": spec["match"],
            "count": count, "scope": spec["scope"],
            "degradation_mentions": mentions,
        })
    return {
        "style_id": style_id, "gene_set": gene_set,
        "genes": rows, "counts": counts,
        "note": ("emitted evidences only that the gene's "
                 "emitted part (see scope) is present in this "
                 "compiled design; emission is preset/typology "
                 "driven and does not credit the planner with "
                 "deepening the gene, which stays partial. "
                 "not_emitted means nothing was emitted "
                 "(refused, suppressed or not applicable; "
                 "degradation_mentions name it when the "
                 "compiler said so). no_scene_signal genes "
                 "have no per-design measurement; only a "
                 "dedicated planner self-report channel could "
                 "evidence deepening them. The partial-focus "
                 "disposition states are unchanged by this "
                 "receipt"),
    }

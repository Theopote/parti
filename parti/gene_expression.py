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
planner self-report channel (landed increment 103:
``gene_deepening_self_report_receipt`` below) could evidence
deepening them.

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

import re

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


def _report_fields(report):
    """(gene_id, deepening, program_evidence) from a report
    object or dict; malformed reports refused by name -- the
    parser already enforces shape, so a bad one here is a
    caller bug, not planner output to forgive."""
    if isinstance(report, dict):
        values = (report.get("gene_id"), report.get("deepening"),
                  report.get("program_evidence"))
    else:
        values = (getattr(report, "gene_id", None),
                  getattr(report, "deepening", None),
                  getattr(report, "program_evidence", None))
    if not all(isinstance(v, str) and v.strip() for v in values):
        raise ValueError(
            f"gene deepening report must carry non-empty "
            f"gene_id/deepening/program_evidence, got {values!r}")
    return values


_ROOM_CITATION_RE = re.compile(r"room:([A-Za-z0-9_-]+)")

EVIDENCE_ROOM_CHECK_STATUSES = (
    "verified", "unknown_room_cited", "no_room_citation",
    "program_unavailable")


def program_evidence_room_check(evidence: str,
                                program_room_ids) -> dict:
    """Cross-check room citations in self-report evidence (105).

    Candidate r: increment 103/104 recorded the planner's
    ``program_evidence`` text without checking it. Free text is
    not parseable evidence, so a room is cited explicitly as
    ``room:<id>`` (the LLM prompt now says so); this checks
    exactly those citations against the program the planner
    actually output. ``verified`` means every cited room id
    exists in that program -- nothing more: the rest of the
    evidence text (adjacency, area, daylight claims) is not
    verified here, a verified citation does not credit
    deepening, and the self-report classification is unchanged
    either way. Evidence with no ``room:`` citation is
    ``no_room_citation`` (unparseable as room evidence, named,
    not silently passed), a citation naming a room the program
    does not have is ``unknown_room_cited`` with the ids listed,
    and ``program_room_ids=None`` (caller cannot name the
    program) is ``program_unavailable``, never implied verified.
    """
    cited = []
    for room_id in _ROOM_CITATION_RE.findall(evidence or ""):
        if room_id not in cited:
            cited.append(room_id)
    if program_room_ids is None:
        return {"status": "program_unavailable",
                "cited_room_ids": cited,
                "verified_room_ids": [],
                "unknown_room_ids": []}
    known = set(program_room_ids)
    verified = [r for r in cited if r in known]
    unknown = [r for r in cited if r not in known]
    if not cited:
        status = "no_room_citation"
    elif unknown:
        status = "unknown_room_cited"
    else:
        status = "verified"
    return {"status": status, "cited_room_ids": cited,
            "verified_room_ids": verified,
            "unknown_room_ids": unknown}


def gene_deepening_self_report_receipt(
        style_id: str, reports, *, consulted: bool, basis: str,
        supplied_partial_ids=None,
        program_room_ids=None) -> dict:
    """Validate planner self-reports for this design (inc. 103).

    Candidate p: the dedicated channel increment 101 said the
    68 no-scene-signal partial genes would need. A report is
    credited ``self_reported`` only when the gene is partial
    in the resolved style's gene set AND was actually supplied
    to the planner (``supplied_partial_ids``; None means the
    caller cannot name the supplied set, stated in the
    receipt, and only the partial check applies). Reports
    naming a gap/expressed/unknown gene
    (``invalid_not_partial`` -- a gap gene can never be
    self-reported as deepened), a partial gene that was not
    supplied (``invalid_not_supplied``), or arriving when no
    planner was consulted (``invalid_not_consulted``) are
    named and never credited. Duplicate gene ids are refused.

    Increment 105 adds the room-citation cross-check
    (``program_evidence_room_check``) beside the classification:
    ``program_room_ids`` names the rooms of the program the
    planner output (None = caller cannot name it, stated as
    ``program_unavailable``); each report row carries its
    ``evidence_room_check`` and the receipt counts them
    separately in ``evidence_room_check_counts``. The check
    never rewrites the self-report status.

    Honesty boundary: ``self_reported`` records the planner's
    claim with its cited program evidence; only the explicit
    ``room:<id>`` citations are verified against the program,
    the rest of the evidence text is not independently
    verified against the program or the compiled scene, a
    verified citation credits no deepening, the gene stays
    partial,
    and neither the partial-focus disposition nor the
    scene-emission receipt is rewritten. ``not_reported`` is
    no claim made -- not proof the gene was ignored.
    """
    gene_set = STYLE_GENE_SETS.get(style_id)
    genes = GENE_SETS[gene_set] if gene_set else []
    by_id = {g.id: g for g in genes}
    partial_ids = [g.id for g in genes
                   if g.capability == "partial"]
    supplied = (None if supplied_partial_ids is None
                else list(supplied_partial_ids))
    if supplied is not None:
        unknown_supplied = [g for g in supplied
                            if g not in partial_ids]
        if unknown_supplied:
            raise ValueError(
                f"supplied_partial_ids names non-partial "
                f"gene(s) {unknown_supplied} for style "
                f"{style_id!r}; refusing a stale supplied set")
    room_ids = (None if program_room_ids is None
                else list(program_room_ids))
    if room_ids is not None and len(set(room_ids)) != len(room_ids):
        raise ValueError(
            f"program_room_ids has duplicate room id(s) "
            f"{room_ids}; refusing an ambiguous program")
    evidence_counts = {status: 0 for status in
                       EVIDENCE_ROOM_CHECK_STATUSES}
    parsed, seen = [], set()
    for report in reports or ():
        gene_id, deepening, evidence = _report_fields(report)
        if gene_id in seen:
            raise ValueError(
                f"duplicate gene deepening report for "
                f"{gene_id!r}; one report per gene")
        seen.add(gene_id)
        parsed.append((gene_id, deepening, evidence))
    report_rows, credited = [], {}
    counts = {"partial_total": len(partial_ids),
              "self_reported": 0, "not_reported": 0,
              "not_consulted": 0, "invalid_reports": 0,
              "self_reported_no_scene_signal": 0,
              "self_reported_with_scene_signal": 0}
    for gene_id, deepening, evidence in parsed:
        if not consulted:
            status = "invalid_not_consulted"
            reason = ("no planner was consulted this round, "
                      "so no self-report can be credited")
        elif gene_id not in partial_ids:
            status = "invalid_not_partial"
            gene = by_id.get(gene_id)
            reason = (
                f"gene capability is {gene.capability!r} in "
                f"gene set {gene_set!r}, not partial; only "
                f"partial genes can be self-reported"
                if gene is not None else
                f"unknown gene id for gene set {gene_set!r}"
                if gene_set else
                f"style {style_id!r} has no gene set")
        elif supplied is not None and gene_id not in supplied:
            status = "invalid_not_supplied"
            reason = ("partial gene was not in the subset "
                      "supplied to the planner this round")
        else:
            status, reason = "self_reported", None
            credited[gene_id] = (deepening, evidence)
        if status == "self_reported":
            counts["self_reported"] += 1
            key = ("self_reported_with_scene_signal"
                   if (gene_set, gene_id) in EMISSION_SIGNALS
                   else "self_reported_no_scene_signal")
            counts[key] += 1
        else:
            counts["invalid_reports"] += 1
        check = program_evidence_room_check(evidence, room_ids)
        evidence_counts[check["status"]] += 1
        report_rows.append({
            "gene_id": gene_id, "status": status,
            "deepening": deepening,
            "program_evidence": evidence, "reason": reason,
            "evidence_room_check": check})
    gene_rows = []
    for gene_id in partial_ids:
        if not consulted:
            status = "not_consulted"
        elif gene_id in credited:
            status = "self_reported"
        else:
            status = "not_reported"
        if status != "self_reported":
            counts[status] += 1
        deepening, evidence = credited.get(gene_id, (None, None))
        gene_check = (program_evidence_room_check(evidence, room_ids)
                      if evidence is not None else None)
        gene_rows.append({
            "gene_id": gene_id, "status": status,
            "signal_class": (
                "scene_emission"
                if (gene_set, gene_id) in EMISSION_SIGNALS
                else "no_scene_signal"),
            "supplied_to_planner": (
                None if supplied is None
                else gene_id in supplied),
            "deepening": deepening,
            "program_evidence": evidence,
            "evidence_room_check": gene_check})
    return {
        "style_id": style_id, "gene_set": gene_set,
        "planner_consulted": consulted, "basis": basis,
        "supplied_partial_ids": supplied,
        "program_room_ids": room_ids,
        "evidence_room_check_counts": evidence_counts,
        "genes": gene_rows, "reports": report_rows,
        "counts": counts,
        "note": ("self_reported is the planner's claim with "
                 "cited program evidence, not a measurement: "
                 "only explicit room:<id> citations are "
                 "checked against the output program "
                 "(evidence_room_check, counted separately, "
                 "never rewriting the self-report status and "
                 "crediting no deepening); the rest of the "
                 "evidence text is not independently "
                 "verified against the program or scene here, "
                 "the gene stays partial, and the partial-"
                 "focus disposition and scene-emission "
                 "receipts are unchanged. not_reported means "
                 "no claim was made, not proof the gene was "
                 "ignored. Invalid reports are named, never "
                 "credited; a gap gene can never be "
                 "self-reported as deepened"),
    }

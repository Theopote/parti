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


_ADJACENCY_CITATION_RE = re.compile(
    r"adjacent\(\s*room:([A-Za-z0-9_-]+)\s*,"
    r"\s*room:([A-Za-z0-9_-]+)\s*\)")

EVIDENCE_ADJACENCY_CHECK_STATUSES = (
    "verified", "undeclared_adjacency_cited",
    "unknown_room_cited", "no_adjacency_citation",
    "program_unavailable")


def program_evidence_adjacency_check(evidence: str,
                                     program_adjacencies,
                                     program_room_ids=None) -> dict:
    """Cross-check adjacency statements in evidence (inc. 106).

    Candidate s: increment 105 verified that cited rooms exist,
    but an evidence text could still claim two real rooms are
    adjacent when the output program never declared it. An
    adjacency relied on is therefore stated explicitly as
    ``adjacent(room:<a>,room:<b>)`` (the LLM prompt now says
    so; this parenthesised form, not a hyphen join, keeps
    hyphenated room ids unambiguous). A cited pair is
    ``verified`` only when the program the planner actually
    output declares the adjacency in ``adjacent_to`` in either
    direction -- that proves the declaration exists, not that
    the solved layout truly places the rooms side by side, and
    it credits no deepening. A pair of real rooms with no such
    declaration (including a room cited adjacent to itself,
    which the program contract forbids declaring) is
    ``undeclared_adjacency_cited`` with the pairs listed; a
    pair naming a room the program does not have is
    ``unknown_room_cited``. Evidence making no adjacency
    statement is ``no_adjacency_citation`` -- not a failure:
    evidence may rest on area or daylight instead, so this
    state is counted but never degraded. Citations present
    while ``program_adjacencies=None`` (caller cannot name the
    program's declarations) are ``program_unavailable``, never
    implied verified. The check never rewrites the self-report
    classification.
    """
    cited, seen_pairs = [], set()
    for a, b in _ADJACENCY_CITATION_RE.findall(evidence or ""):
        key = frozenset((a, b))
        if key not in seen_pairs:
            seen_pairs.add(key)
            cited.append([a, b])
    if not cited:
        return {"status": "no_adjacency_citation",
                "cited_pairs": [], "verified_pairs": [],
                "undeclared_pairs": [], "unknown_pairs": [],
                "unknown_room_ids": []}
    if program_adjacencies is None:
        return {"status": "program_unavailable",
                "cited_pairs": cited, "verified_pairs": [],
                "undeclared_pairs": [], "unknown_pairs": [],
                "unknown_room_ids": []}
    declared = {frozenset((room_id, other))
                for room_id, others in
                program_adjacencies.items()
                for other in others}
    if program_room_ids is not None:
        known = set(program_room_ids)
    else:
        known = set(program_adjacencies) | {
            other for others in program_adjacencies.values()
            for other in others}
    verified, undeclared, unknown_pairs = [], [], []
    unknown_rooms = []
    for pair in cited:
        a, b = pair
        missing = [r for r in pair if r not in known]
        if missing:
            unknown_pairs.append(pair)
            for room_id in missing:
                if room_id not in unknown_rooms:
                    unknown_rooms.append(room_id)
        elif a != b and frozenset(pair) in declared:
            verified.append(pair)
        else:
            undeclared.append(pair)
    if unknown_pairs:
        status = "unknown_room_cited"
    elif undeclared:
        status = "undeclared_adjacency_cited"
    else:
        status = "verified"
    return {"status": status, "cited_pairs": cited,
            "verified_pairs": verified,
            "undeclared_pairs": undeclared,
            "unknown_pairs": unknown_pairs,
            "unknown_room_ids": unknown_rooms}


def _validated_program_adjacencies(program_adjacencies,
                                   room_ids):
    """Normalise the declared-adjacency map or refuse by name.

    A malformed map is a caller bug (the architect builds it
    from the output program's rooms), not planner output to
    forgive: unknown rooms, self-adjacency and duplicate
    entries would make the cross-check ambiguous.
    """
    if program_adjacencies is None:
        return None
    if not isinstance(program_adjacencies, dict):
        raise ValueError(
            f"program_adjacencies must be a mapping of room id "
            f"to adjacent room ids or None, got "
            f"{program_adjacencies!r}")
    known = None if room_ids is None else set(room_ids)
    normalised = {}
    for room_id, others in program_adjacencies.items():
        if not isinstance(room_id, str) or not room_id.strip():
            raise ValueError(
                f"program_adjacencies key must be a non-empty "
                f"room id, got {room_id!r}")
        if known is not None and room_id not in known:
            raise ValueError(
                f"program_adjacencies names room {room_id!r} "
                f"absent from program_room_ids; refusing an "
                f"ambiguous program")
        if isinstance(others, (str, bytes)) or not hasattr(
                others, "__iter__"):
            raise ValueError(
                f"program_adjacencies[{room_id!r}] must be an "
                f"iterable of room ids, got {others!r}")
        targets = list(others)
        for other in targets:
            if not isinstance(other, str) or not other.strip():
                raise ValueError(
                    f"program_adjacencies[{room_id!r}] entries "
                    f"must be non-empty room ids, got {other!r}")
            if other == room_id:
                raise ValueError(
                    f"program_adjacencies[{room_id!r}] declares "
                    f"the room adjacent to itself; the program "
                    f"contract forbids that")
            if known is not None and other not in known:
                raise ValueError(
                    f"program_adjacencies[{room_id!r}] names "
                    f"room {other!r} absent from "
                    f"program_room_ids; refusing an ambiguous "
                    f"program")
        if len(set(targets)) != len(targets):
            raise ValueError(
                f"program_adjacencies[{room_id!r}] has "
                f"duplicate entries {targets}; refusing an "
                f"ambiguous program")
        normalised[room_id] = targets
    return normalised


_DAYLIGHT_CITATION_RE = re.compile(
    r"daylight\(\s*room:([A-Za-z0-9_-]+)\s*\)\s*=\s*"
    r"(true|false)")

EVIDENCE_DAYLIGHT_CHECK_STATUSES = (
    "verified", "mismatched_daylight_cited",
    "unknown_room_cited", "no_daylight_citation",
    "program_unavailable")


def program_evidence_daylight_check(evidence: str,
                                    program_daylight,
                                    program_room_ids=None) -> dict:
    """Cross-check daylight statements in evidence (inc. 107).

    Candidate t: increments 105/106 verified cited rooms exist
    and cited adjacencies are declared, but evidence could
    still claim a room needs (or does not need) daylight when
    the output program declares the opposite. A daylight fact
    relied on is therefore stated explicitly as
    ``daylight(room:<id>)=true`` / ``=false`` (the LLM prompt
    now says so) and checked against that room's declared
    ``needs_daylight`` in the program the planner actually
    output. ``verified`` proves only that declaration matches
    -- not that the solved layout gives the room daylight, and
    it credits no deepening. A statement contradicting the
    declaration (including citing the same room both ways, so
    one statement must contradict it) is
    ``mismatched_daylight_cited`` with each mismatched
    statement and the declared value listed; a statement
    naming a room the program does not have is
    ``unknown_room_cited``. Evidence making no daylight
    statement is ``no_daylight_citation`` -- not a failure:
    evidence may rest on area or adjacency instead, so this
    state is counted but never degraded. Statements present
    while ``program_daylight=None`` (caller cannot name the
    program's declarations) are ``program_unavailable``, never
    implied verified. The check never rewrites the self-report
    classification.
    """
    cited, seen = [], set()
    for room_id, value in _DAYLIGHT_CITATION_RE.findall(
            evidence or ""):
        statement = {"room_id": room_id,
                     "needs_daylight": value == "true"}
        key = (room_id, statement["needs_daylight"])
        if key not in seen:
            seen.add(key)
            cited.append(statement)
    empty = {"cited_statements": [], "verified_statements": [],
             "mismatched_statements": [], "unknown_statements": [],
             "unknown_room_ids": []}
    if not cited:
        return {"status": "no_daylight_citation", **empty}
    if program_daylight is None:
        return {"status": "program_unavailable",
                **empty, "cited_statements": cited}
    known = (set(program_room_ids)
             if program_room_ids is not None
             else set(program_daylight))
    verified, mismatched, unknown = [], [], []
    unknown_rooms = []
    for statement in cited:
        room_id = statement["room_id"]
        if room_id not in known or room_id not in program_daylight:
            unknown.append(statement)
            if room_id not in unknown_rooms:
                unknown_rooms.append(room_id)
        elif program_daylight[room_id] is statement[
                "needs_daylight"]:
            verified.append(statement)
        else:
            mismatched.append({
                **statement,
                "declared_needs_daylight":
                    program_daylight[room_id]})
    if unknown:
        status = "unknown_room_cited"
    elif mismatched:
        status = "mismatched_daylight_cited"
    else:
        status = "verified"
    return {"status": status, "cited_statements": cited,
            "verified_statements": verified,
            "mismatched_statements": mismatched,
            "unknown_statements": unknown,
            "unknown_room_ids": unknown_rooms}


def _validated_program_daylight(program_daylight, room_ids):
    """Normalise the declared-daylight map or refuse by name.

    A malformed map is a caller bug (the architect builds it
    from the output program's rooms): a non-bool value (an int
    0/1 included -- bool is the program contract) or a room
    absent from ``program_room_ids`` would make the
    cross-check ambiguous.
    """
    if program_daylight is None:
        return None
    if not isinstance(program_daylight, dict):
        raise ValueError(
            f"program_daylight must be a mapping of room id "
            f"to needs_daylight bool or None, got "
            f"{program_daylight!r}")
    known = None if room_ids is None else set(room_ids)
    normalised = {}
    for room_id, value in program_daylight.items():
        if not isinstance(room_id, str) or not room_id.strip():
            raise ValueError(
                f"program_daylight key must be a non-empty "
                f"room id, got {room_id!r}")
        if known is not None and room_id not in known:
            raise ValueError(
                f"program_daylight names room {room_id!r} "
                f"absent from program_room_ids; refusing an "
                f"ambiguous program")
        if not isinstance(value, bool):
            raise ValueError(
                f"program_daylight[{room_id!r}] must be a "
                f"bool needs_daylight declaration, got "
                f"{value!r}")
        normalised[room_id] = value
    return normalised


_AREA_CITATION_RE = re.compile(
    r"area\(\s*room:([A-Za-z0-9_-]+)\s*\)\s*=\s*"
    r"(-?\d+(?:\.\d+)?)(?:\s*m2)?")

EVIDENCE_AREA_CHECK_STATUSES = (
    "verified", "mismatched_area_cited",
    "unknown_room_cited", "no_area_citation",
    "program_unavailable")

# Predeclared tolerance (inc. 108): a restated area verifies
# when it is within max(0.05 m2, 0.5% of the declared
# target_area_m2) -- 0.05 m2 covers restating a one-decimal
# declaration rounded, 0.5% keeps large rooms from failing on
# proportionally trivial restatement rounding. Fixed here,
# before any LLM run, never fitted to planner output.
AREA_EVIDENCE_ABS_TOLERANCE_M2 = 0.05
AREA_EVIDENCE_REL_TOLERANCE = 0.005


def program_evidence_area_check(evidence: str,
                                program_areas,
                                program_room_ids=None) -> dict:
    """Cross-check area statements in evidence (inc. 108).

    Candidate u: increments 105-107 verified cited rooms,
    declared adjacencies and declared daylight, but evidence
    could still rest on an area the output program never
    declared for that room. An area relied on is therefore
    stated explicitly as ``area(room:<id>)=<m2>`` (the LLM
    prompt now says so) and checked against that room's
    declared ``target_area_m2`` in the program the planner
    actually output, within the predeclared tolerance
    max(0.05 m2, 0.5% of declared) -- restatement rounding,
    fixed in advance, not fitted. ``verified`` proves only
    that declaration matches within tolerance -- not that the
    solved layout gives the room that area, and it credits
    no deepening. A statement outside tolerance (including
    citing the same room at two areas farther apart than
    tolerance allows, so one must mismatch) is
    ``mismatched_area_cited`` with each mismatched statement,
    the declared value and the tolerance applied listed; a
    statement naming a room the program does not have is
    ``unknown_room_cited``. Evidence making no area statement
    is ``no_area_citation`` -- not a failure: evidence may
    rest on adjacency or daylight instead, so this state is
    counted but never degraded. Statements present while
    ``program_areas=None`` (caller cannot name the program's
    declarations) are ``program_unavailable``, never implied
    verified. The check never rewrites the self-report
    classification.
    """
    cited, seen = [], set()
    for room_id, value in _AREA_CITATION_RE.findall(
            evidence or ""):
        statement = {"room_id": room_id,
                     "area_m2": float(value)}
        key = (room_id, statement["area_m2"])
        if key not in seen:
            seen.add(key)
            cited.append(statement)
    empty = {"cited_statements": [], "verified_statements": [],
             "mismatched_statements": [], "unknown_statements": [],
             "unknown_room_ids": [],
             "tolerance": {
                 "abs_m2": AREA_EVIDENCE_ABS_TOLERANCE_M2,
                 "rel": AREA_EVIDENCE_REL_TOLERANCE}}
    if not cited:
        return {"status": "no_area_citation", **empty}
    if program_areas is None:
        return {"status": "program_unavailable",
                **empty, "cited_statements": cited}
    known = (set(program_room_ids)
             if program_room_ids is not None
             else set(program_areas))
    verified, mismatched, unknown = [], [], []
    unknown_rooms = []
    for statement in cited:
        room_id = statement["room_id"]
        if room_id not in known or room_id not in program_areas:
            unknown.append(statement)
            if room_id not in unknown_rooms:
                unknown_rooms.append(room_id)
            continue
        declared = program_areas[room_id]
        tolerance = max(AREA_EVIDENCE_ABS_TOLERANCE_M2,
                        AREA_EVIDENCE_REL_TOLERANCE * declared)
        # 1e-9 guards float representation at the boundary
        # (28.14 - 28.0 is 0.14000000000000057 in binary).
        if abs(statement["area_m2"] - declared) <= (
                tolerance + 1e-9):
            verified.append(statement)
        else:
            mismatched.append({
                **statement,
                "declared_target_area_m2": declared,
                "tolerance_m2": tolerance})
    if unknown:
        status = "unknown_room_cited"
    elif mismatched:
        status = "mismatched_area_cited"
    else:
        status = "verified"
    return {"status": status, "cited_statements": cited,
            "verified_statements": verified,
            "mismatched_statements": mismatched,
            "unknown_statements": unknown,
            "unknown_room_ids": unknown_rooms,
            "tolerance": empty["tolerance"]}


def _validated_program_areas(program_areas, room_ids):
    """Normalise the declared-area map or refuse by name.

    A malformed map is a caller bug (the architect builds it
    from the output program's rooms): a bool, non-finite or
    non-positive value (the program contract is
    ``target_area_m2 > 0``) or a room absent from
    ``program_room_ids`` would make the cross-check
    ambiguous.
    """
    if program_areas is None:
        return None
    if not isinstance(program_areas, dict):
        raise ValueError(
            f"program_areas must be a mapping of room id "
            f"to target_area_m2 number or None, got "
            f"{program_areas!r}")
    known = None if room_ids is None else set(room_ids)
    normalised = {}
    for room_id, value in program_areas.items():
        if not isinstance(room_id, str) or not room_id.strip():
            raise ValueError(
                f"program_areas key must be a non-empty "
                f"room id, got {room_id!r}")
        if known is not None and room_id not in known:
            raise ValueError(
                f"program_areas names room {room_id!r} "
                f"absent from program_room_ids; refusing an "
                f"ambiguous program")
        if (isinstance(value, bool)
                or not isinstance(value, (int, float))
                or value != value
                or value in (float("inf"), float("-inf"))
                or value <= 0):
            raise ValueError(
                f"program_areas[{room_id!r}] must be a "
                f"positive finite target_area_m2 number, got "
                f"{value!r}")
        normalised[room_id] = float(value)
    return normalised

_FLOOR_CITATION_RE = re.compile(
    r"floor\(\s*room:([A-Za-z0-9_-]+)\s*\)\s*=\s*"
    r"(-?\d+)")

EVIDENCE_FLOOR_CHECK_STATUSES = (
    "verified", "mismatched_floor_cited",
    "unknown_room_cited", "no_floor_citation",
    "program_unavailable")


def program_evidence_floor_check(evidence: str,
                                 program_floors,
                                 program_room_ids=None) -> dict:
    """Cross-check floor statements in evidence (inc. 109).

    Candidate v: increments 105-108 verified cited rooms,
    declared adjacencies, declared daylight and declared
    areas, but evidence could still rest on a room being on
    a storey the output program never declared for it (the
    classic multi-floor claim: bedrooms upstairs over a
    ground-floor hall). A floor relied on is therefore
    stated explicitly as ``floor(room:<id>)=<int>`` (the LLM
    prompt now says so) and checked against that room's
    declared ``floor`` in the program the planner actually
    output. Floor is a discrete declaration (int >= 0,
    0=ground), so there is no tolerance: exact match or
    mismatch. ``verified`` proves only that declaration
    matches -- not that the solved layout places the room
    on that storey, and it credits no deepening. A statement
    contradicting the declaration (including citing the
    same room at two floors, so one statement must
    contradict it) is ``mismatched_floor_cited`` with each
    mismatched statement and the declared value listed; a
    statement naming a room the program does not have is
    ``unknown_room_cited``. Evidence making no floor
    statement is ``no_floor_citation`` -- not a failure:
    evidence may rest on adjacency, daylight or area
    instead (and a single-storey program's evidence may
    never need the floor), so this state is counted but
    never degraded. Statements present while
    ``program_floors=None`` (caller cannot name the
    program's declarations) are ``program_unavailable``,
    never implied verified. The check never rewrites the
    self-report classification.
    """
    cited, seen = [], set()
    for room_id, value in _FLOOR_CITATION_RE.findall(
            evidence or ""):
        statement = {"room_id": room_id,
                     "floor": int(value)}
        key = (room_id, statement["floor"])
        if key not in seen:
            seen.add(key)
            cited.append(statement)
    empty = {"cited_statements": [], "verified_statements": [],
             "mismatched_statements": [], "unknown_statements": [],
             "unknown_room_ids": []}
    if not cited:
        return {"status": "no_floor_citation", **empty}
    if program_floors is None:
        return {"status": "program_unavailable",
                **empty, "cited_statements": cited}
    known = (set(program_room_ids)
             if program_room_ids is not None
             else set(program_floors))
    verified, mismatched, unknown = [], [], []
    unknown_rooms = []
    for statement in cited:
        room_id = statement["room_id"]
        if room_id not in known or room_id not in program_floors:
            unknown.append(statement)
            if room_id not in unknown_rooms:
                unknown_rooms.append(room_id)
        elif program_floors[room_id] == statement["floor"]:
            verified.append(statement)
        else:
            mismatched.append({
                **statement,
                "declared_floor": program_floors[room_id]})
    if unknown:
        status = "unknown_room_cited"
    elif mismatched:
        status = "mismatched_floor_cited"
    else:
        status = "verified"
    return {"status": status, "cited_statements": cited,
            "verified_statements": verified,
            "mismatched_statements": mismatched,
            "unknown_statements": unknown,
            "unknown_room_ids": unknown_rooms}


def _validated_program_floors(program_floors, room_ids):
    """Normalise the declared-floor map or refuse by name.

    A malformed map is a caller bug (the architect builds it
    from the output program's rooms): a bool, non-int or
    negative value (the program contract is ``floor`` int
    >= 0, 0=ground) or a room absent from
    ``program_room_ids`` would make the cross-check
    ambiguous.
    """
    if program_floors is None:
        return None
    if not isinstance(program_floors, dict):
        raise ValueError(
            f"program_floors must be a mapping of room id "
            f"to floor int or None, got {program_floors!r}")
    known = None if room_ids is None else set(room_ids)
    normalised = {}
    for room_id, value in program_floors.items():
        if not isinstance(room_id, str) or not room_id.strip():
            raise ValueError(
                f"program_floors key must be a non-empty "
                f"room id, got {room_id!r}")
        if known is not None and room_id not in known:
            raise ValueError(
                f"program_floors names room {room_id!r} "
                f"absent from program_room_ids; refusing an "
                f"ambiguous program")
        if (isinstance(value, bool)
                or not isinstance(value, int) or value < 0):
            raise ValueError(
                f"program_floors[{room_id!r}] must be an "
                f"int floor >= 0 declaration, got {value!r}")
        normalised[room_id] = value
    return normalised



_ENTRANCE_EDGE_CITATION_RE = re.compile(
    r"\bentrance_edge\s*=\s*(south|north|east|west)\b")

EVIDENCE_ENTRANCE_EDGE_CHECK_STATUSES = (
    "verified", "mismatched_entrance_edge_cited",
    "no_entrance_edge_citation", "program_unavailable")

ENTRANCE_EDGES = ("south", "north", "east", "west")


def program_evidence_entrance_edge_check(
        evidence: str, program_entrance_edge) -> dict:
    """Cross-check entrance-edge statements (inc. 110).

    Candidate w: increments 105-109 verified cited rooms,
    declared adjacencies, declared daylight, declared areas
    and declared floors, but evidence could still rest on
    the entrance being on an edge the output program never
    declared (the classic approach claim: entry court on
    the south street). An entrance edge relied on is
    therefore stated explicitly as
    ``entrance_edge=<south|north|east|west>`` (the LLM
    prompt now says so) and checked against the declared
    ``site.entrance_edge`` of the program the planner
    actually output. The edge is a discrete declaration,
    so there is no tolerance: exact match or mismatch.
    ``verified`` proves only that declaration matches --
    not that the solved layout puts the entrance on that
    edge, and it credits no deepening. A statement
    contradicting the declaration (including citing two
    different edges, so at least one statement must
    contradict it) is ``mismatched_entrance_edge_cited``
    with each mismatched statement and the declared value
    listed. Evidence making no entrance-edge statement is
    ``no_entrance_edge_citation`` -- not a failure:
    evidence may rest on adjacency, daylight, area or
    floor instead, so this state is counted but never
    degraded. Only the four lowercase values after a
    word-boundary ``entrance_edge=`` count; an uppercase
    value or a longer prefixed name (``site_entrance_edge``)
    is not a statement and never impersonates one.
    Statements present while ``program_entrance_edge=None``
    (caller cannot name the program's declaration) are
    ``program_unavailable``, never implied verified. The
    check never rewrites the self-report classification.
    """
    cited, seen = [], set()
    for value in _ENTRANCE_EDGE_CITATION_RE.findall(
            evidence or ""):
        statement = {"entrance_edge": value}
        if value not in seen:
            seen.add(value)
            cited.append(statement)
    empty = {"cited_statements": [], "verified_statements": [],
             "mismatched_statements": []}
    if not cited:
        return {"status": "no_entrance_edge_citation", **empty}
    if program_entrance_edge is None:
        return {"status": "program_unavailable",
                **empty, "cited_statements": cited}
    verified, mismatched = [], []
    for statement in cited:
        if statement["entrance_edge"] == program_entrance_edge:
            verified.append(statement)
        else:
            mismatched.append({
                **statement,
                "declared_entrance_edge":
                    program_entrance_edge})
    status = ("mismatched_entrance_edge_cited" if mismatched
              else "verified")
    return {"status": status, "cited_statements": cited,
            "verified_statements": verified,
            "mismatched_statements": mismatched}


def _validated_program_entrance_edge(program_entrance_edge):
    """Normalise the declared entrance edge or refuse by name.

    A malformed value is a caller bug (the architect reads
    it from the output program's ``site.entrance_edge``,
    whose contract is one of south/north/east/west): a
    non-string or any other string would make the
    cross-check ambiguous.
    """
    if program_entrance_edge is None:
        return None
    if program_entrance_edge not in ENTRANCE_EDGES:
        raise ValueError(
            f"program_entrance_edge must be one of "
            f"{ENTRANCE_EDGES} or None, got "
            f"{program_entrance_edge!r}")
    return program_entrance_edge


_SITE_DIMENSION_CITATION_RE = re.compile(
    r"\b(site_width_m|site_depth_m)\s*=\s*"
    r"(-?\d+(?:\.\d+)?)(?:\s*m\b)?")
_SITE_FLOORS_CITATION_RE = re.compile(
    r"\bsite_floors\s*=\s*(-?\d+)(?!\.\d)")

EVIDENCE_SITE_CHECK_STATUSES = (
    "verified", "mismatched_site_cited",
    "no_site_citation", "program_unavailable")

# Predeclared tolerance (inc. 111), same shape as the area
# check (inc. 108): a restated site width/depth verifies
# when within max(0.05 m, 0.5% of the declared value) --
# restatement rounding, fixed here before any LLM run,
# never fitted to planner output. site_floors is discrete
# (declared site.max_floors), so it has no tolerance.
SITE_EVIDENCE_ABS_TOLERANCE_M = 0.05
SITE_EVIDENCE_REL_TOLERANCE = 0.005

SITE_FIELDS = ("site_width_m", "site_depth_m", "site_floors")


def program_evidence_site_check(evidence: str,
                                program_site) -> dict:
    """Cross-check site-value statements in evidence (inc. 111).

    Candidate x: increments 105-110 verified cited rooms,
    declared adjacencies, daylight, areas, floors and the
    entrance edge, but evidence could still rest on site
    dimensions or a storey count the output program never
    declared (the classic narrow-lot claim: a 12 m frontage
    driving the parti). A site value relied on is therefore
    stated explicitly as ``site_width_m=<m>``,
    ``site_depth_m=<m>`` or ``site_floors=<int>`` (the LLM
    prompt now says so) and checked against the declared
    ``site.width_m`` / ``site.depth_m`` / ``site.max_floors``
    of the program the planner actually output. Width and
    depth verify within the predeclared tolerance
    max(0.05 m, 0.5% of declared); floors is discrete, exact
    match or mismatch. ``verified`` proves only those
    declarations match -- not that the solved layout fits
    the site or uses that many storeys (max_floors is a
    declared cap), and it credits no deepening. A statement
    outside tolerance / contradicting the cap (including
    citing the same field at two values farther apart than
    tolerance allows, so one must mismatch) is
    ``mismatched_site_cited`` with each mismatched statement,
    the declared value and, for dimensions, the tolerance
    applied listed. Evidence making no site statement is
    ``no_site_citation`` -- not a failure: evidence may rest
    on rooms, adjacency, daylight, area, floor or entrance
    edge instead, so this state is counted but never
    degraded. Only the three word-boundary field names
    count; a longer prefixed name (``lot_site_width_m``) is
    not a statement and never impersonates one, and a
    fractional ``site_floors=1.5`` is not a statement either.
    Statements present while ``program_site=None`` (caller
    cannot name the program's declarations) are
    ``program_unavailable``, never implied verified. The
    check never rewrites the self-report classification.
    """
    cited, seen = [], set()
    found = [(m.start(), m.group(1), float(m.group(2)))
             for m in _SITE_DIMENSION_CITATION_RE.finditer(
                 evidence or "")]
    found += [(m.start(), "site_floors", int(m.group(1)))
              for m in _SITE_FLOORS_CITATION_RE.finditer(
                  evidence or "")]
    for _pos, field, value in sorted(found):
        statement = {"field": field, "value": value}
        key = (field, value)
        if key not in seen:
            seen.add(key)
            cited.append(statement)
    empty = {"cited_statements": [], "verified_statements": [],
             "mismatched_statements": [],
             "tolerance": {
                 "abs_m": SITE_EVIDENCE_ABS_TOLERANCE_M,
                 "rel": SITE_EVIDENCE_REL_TOLERANCE}}
    if not cited:
        return {"status": "no_site_citation", **empty}
    if program_site is None:
        return {"status": "program_unavailable",
                **empty, "cited_statements": cited}
    declared_by_field = {
        "site_width_m": program_site["width_m"],
        "site_depth_m": program_site["depth_m"],
        "site_floors": program_site["max_floors"]}
    verified, mismatched = [], []
    for statement in cited:
        declared = declared_by_field[statement["field"]]
        if statement["field"] == "site_floors":
            if statement["value"] == declared:
                verified.append(statement)
            else:
                mismatched.append({
                    **statement,
                    "declared_max_floors": declared})
            continue
        tolerance = max(SITE_EVIDENCE_ABS_TOLERANCE_M,
                        SITE_EVIDENCE_REL_TOLERANCE * declared)
        # 1e-9 guards float representation at the boundary,
        # as in the area check.
        if abs(statement["value"] - declared) <= (
                tolerance + 1e-9):
            verified.append(statement)
        else:
            mismatched.append({
                **statement,
                "declared_value_m": declared,
                "tolerance_m": tolerance})
    status = ("mismatched_site_cited" if mismatched
              else "verified")
    return {"status": status, "cited_statements": cited,
            "verified_statements": verified,
            "mismatched_statements": mismatched,
            "tolerance": empty["tolerance"]}


def _validated_program_site(program_site):
    """Normalise the declared site values or refuse by name.

    A malformed value is a caller bug (the architect reads
    it from the output program's ``site``, whose contract is
    width_m/depth_m positive finite and max_floors int >= 1):
    a missing/extra key, a bool, a non-finite or
    non-positive dimension, or a non-int / < 1 max_floors
    would make the cross-check ambiguous.
    """
    if program_site is None:
        return None
    if not isinstance(program_site, dict):
        raise ValueError(
            f"program_site must be a mapping with width_m, "
            f"depth_m and max_floors or None, got "
            f"{program_site!r}")
    if set(program_site) != {"width_m", "depth_m",
                             "max_floors"}:
        raise ValueError(
            f"program_site must name exactly width_m, "
            f"depth_m and max_floors, got "
            f"{sorted(program_site)}; refusing an ambiguous "
            f"program")
    normalised = {}
    for key in ("width_m", "depth_m"):
        value = program_site[key]
        if (isinstance(value, bool)
                or not isinstance(value, (int, float))
                or value != value
                or value in (float("inf"), float("-inf"))
                or value <= 0):
            raise ValueError(
                f"program_site[{key!r}] must be a positive "
                f"finite site dimension in metres, got "
                f"{value!r}")
        normalised[key] = float(value)
    floors = program_site["max_floors"]
    if (isinstance(floors, bool)
            or not isinstance(floors, int) or floors < 1):
        raise ValueError(
            f"program_site['max_floors'] must be an int "
            f">= 1 declaration, got {floors!r}")
    normalised["max_floors"] = floors
    return normalised


_STAIR_CORE_ANCHOR_CITATION_RE = re.compile(
    r"\bstair_core_anchor\s*=\s*(east|west)\b")
_STAIR_CORE_DIMENSION_CITATION_RE = re.compile(
    r"\b(stair_core_width_m|stair_core_depth_m)\s*=\s*"
    r"(-?\d+(?:\.\d+)?)(?:\s*m\b)?")

EVIDENCE_STAIR_CORE_CHECK_STATUSES = (
    "verified", "mismatched_stair_core_cited",
    "no_stair_core_citation", "program_unavailable")

STAIR_CORE_ANCHORS = ("east", "west")

# Predeclared tolerance (inc. 226), same shape as the site
# check (inc. 111): a restated core width/depth verifies
# when within max(0.05 m, 0.5% of declared). The anchor is
# discrete, so it has no tolerance.
STAIR_CORE_EVIDENCE_ABS_TOLERANCE_M = 0.05
STAIR_CORE_EVIDENCE_REL_TOLERANCE = 0.005

STAIR_CORE_FIELDS = ("stair_core_anchor",
                     "stair_core_width_m",
                     "stair_core_depth_m")


def program_evidence_stair_core_check(
        evidence: str, program_stair_core) -> dict:
    """Cross-check stair-core statements in evidence (226).

    Increment 225 gave the LLM contract a ``stair_core``
    channel (anchor east/west, width/depth), so the planner
    can now decide which side strip the vertical core takes
    -- but the seven evidence faces (inc. 105-111) predate
    that channel, so evidence could rest on a core anchor
    or footprint the output program never declared, and
    nobody checked it. Worse, an omitted ``stair_core`` is
    not a chosen east core: the solver defaults a
    multi-floor program to the east strip and names that
    ``stair_core_defaulted``, so citing
    ``stair_core_anchor=east`` against an omitted core
    would impersonate a declaration the planner never
    made. A core fact relied on is therefore stated
    explicitly as ``stair_core_anchor=<east|west>``,
    ``stair_core_width_m=<m>`` or
    ``stair_core_depth_m=<m>`` (the LLM prompt now says
    so) and checked against the declared
    ``Program.stair_core`` of the program the planner
    actually output. ``program_stair_core`` is the
    declared core as ``{"anchor", "width_m", "depth_m"}``,
    the string ``"absent"`` when the output program
    declared no core (every cited statement then
    mismatches, named ``declared_stair_core: "absent"``
    -- the solver's defaulted strip never verifies a
    citation), or None when the caller cannot name the
    program (``program_unavailable``, never implied
    verified). Anchor verifies exactly; width/depth
    within the predeclared tolerance max(0.05 m, 0.5% of
    declared). ``verified`` proves only those
    declarations match -- not that the solved layout
    places a usable stair there, and it credits no
    deepening. Evidence making no stair-core statement is
    ``no_stair_core_citation`` -- not a failure: evidence
    may rest on rooms, adjacency, daylight, area, floor,
    entrance edge or site instead, so this state is
    counted but never degraded. Only the three
    word-boundary field names count; a longer prefixed
    name (``my_stair_core_anchor``) or an uppercase value
    is not a statement and never impersonates one. The
    check never rewrites the self-report classification.
    """
    cited, seen = [], set()
    found = [(m.start(), "stair_core_anchor", m.group(1))
             for m in _STAIR_CORE_ANCHOR_CITATION_RE.finditer(
                 evidence or "")]
    found += [(m.start(), m.group(1), float(m.group(2)))
              for m in
              _STAIR_CORE_DIMENSION_CITATION_RE.finditer(
                  evidence or "")]
    for _pos, field, value in sorted(found):
        statement = {"field": field, "value": value}
        key = (field, value)
        if key not in seen:
            seen.add(key)
            cited.append(statement)
    empty = {"cited_statements": [],
             "verified_statements": [],
             "mismatched_statements": [],
             "tolerance": {
                 "abs_m":
                     STAIR_CORE_EVIDENCE_ABS_TOLERANCE_M,
                 "rel":
                     STAIR_CORE_EVIDENCE_REL_TOLERANCE}}
    if not cited:
        return {"status": "no_stair_core_citation", **empty}
    if program_stair_core is None:
        return {"status": "program_unavailable",
                **empty, "cited_statements": cited}
    verified, mismatched = [], []
    for statement in cited:
        if program_stair_core == "absent":
            mismatched.append({
                **statement,
                "declared_stair_core": "absent"})
            continue
        if statement["field"] == "stair_core_anchor":
            if statement["value"] == \
                    program_stair_core["anchor"]:
                verified.append(statement)
            else:
                mismatched.append({
                    **statement,
                    "declared_anchor":
                        program_stair_core["anchor"]})
            continue
        declared = program_stair_core[
            "width_m" if statement["field"]
            == "stair_core_width_m" else "depth_m"]
        tolerance = max(
            STAIR_CORE_EVIDENCE_ABS_TOLERANCE_M,
            STAIR_CORE_EVIDENCE_REL_TOLERANCE * declared)
        if abs(statement["value"] - declared) <= (
                tolerance + 1e-9):
            verified.append(statement)
        else:
            mismatched.append({
                **statement,
                "declared_value_m": declared,
                "tolerance_m": tolerance})
    status = ("mismatched_stair_core_cited" if mismatched
              else "verified")
    return {"status": status, "cited_statements": cited,
            "verified_statements": verified,
            "mismatched_statements": mismatched,
            "tolerance": empty["tolerance"]}


def _validated_program_stair_core(program_stair_core):
    """Normalise the declared stair core or refuse by name.

    None (caller cannot name the program) and ``"absent"``
    (the output program declared no core -- distinct from
    unavailable, because a citation against an omitted
    core must mismatch rather than read unverifiable)
    pass through; a declared core must name exactly
    anchor/width_m/depth_m with anchor east/west and
    positive finite dimensions, mirroring the LLM
    contract's ``stair_core`` shape (inc. 225).
    """
    if program_stair_core is None or \
            program_stair_core == "absent":
        return program_stair_core
    if not isinstance(program_stair_core, dict):
        raise ValueError(
            f"program_stair_core must be a mapping with "
            f"anchor, width_m and depth_m, 'absent' or "
            f"None, got {program_stair_core!r}")
    if set(program_stair_core) != {"anchor", "width_m",
                                   "depth_m"}:
        raise ValueError(
            f"program_stair_core must name exactly anchor, "
            f"width_m and depth_m, got "
            f"{sorted(program_stair_core)}; refusing an "
            f"ambiguous program")
    anchor = program_stair_core["anchor"]
    if anchor not in STAIR_CORE_ANCHORS:
        raise ValueError(
            f"program_stair_core['anchor'] must be one of "
            f"{STAIR_CORE_ANCHORS}, got {anchor!r}")
    normalised = {"anchor": anchor}
    for key in ("width_m", "depth_m"):
        value = program_stair_core[key]
        if (isinstance(value, bool)
                or not isinstance(value, (int, float))
                or value != value
                or value in (float("inf"), float("-inf"))
                or value <= 0):
            raise ValueError(
                f"program_stair_core[{key!r}] must be a "
                f"positive finite core dimension in "
                f"metres, got {value!r}")
        normalised[key] = float(value)
    return normalised

# Increment 112: the evidence faces checked beside a
# self-report (inc. 105-111, eighth face inc. 226), in
# receipt order. Each face
# keeps its own status vocabulary; the coverage summary
# below lists them side by side and never merges them.
EVIDENCE_COMPOSITION_CHECK_STATUSES = (
    "verified", "unknown_building_cited",
    "mismatched_layout_cited", "no_composition_citation",
    "composition_unavailable")

_LAYOUT_CITATION_RE = re.compile(r"(?<![A-Za-z0-9_])layout=([a-z_]+)")
_BUILDING_CITATION_RE = re.compile(r"building:\[([^\]]+)\]")


def composition_evidence_check(evidence: str, layout,
                               building_names) -> dict:
    """Cross-check composition citations in evidence (inc. 139).

    The masterplan composition channel's counterpart of the
    room-citation check: evidence cites the composition it
    claims to deepen explicitly as ``layout=<layout>`` and
    ``building:[<name>]`` (brackets because building names carry
    spaces). ``verified`` means every cited layout/building is
    the composition the planner actually output -- nothing
    more: it does not prove the gene was deepened, credits no
    deepening and rewrites no self-report status. Unknown
    buildings and a layout the composition does not have are
    named with the citations listed; evidence citing neither
    is ``no_composition_citation``; ``layout=None`` (caller
    cannot name the composition) is
    ``composition_unavailable``, never implied verified.
    """
    cited_layouts = []
    for value in _LAYOUT_CITATION_RE.findall(evidence or ""):
        if value not in cited_layouts:
            cited_layouts.append(value)
    cited_buildings = []
    for value in _BUILDING_CITATION_RE.findall(evidence or ""):
        name = value.strip()
        if name and name not in cited_buildings:
            cited_buildings.append(name)
    if layout is None or building_names is None:
        return {"status": "composition_unavailable",
                "cited_layouts": cited_layouts,
                "cited_buildings": cited_buildings,
                "unknown_buildings": [],
                "mismatched_layouts": []}
    known = set(building_names)
    unknown = [b for b in cited_buildings if b not in known]
    mismatched = [v for v in cited_layouts if v != layout]
    if unknown:
        status = "unknown_building_cited"
    elif mismatched:
        status = "mismatched_layout_cited"
    elif cited_layouts or cited_buildings:
        status = "verified"
    else:
        status = "no_composition_citation"
    return {"status": status,
            "cited_layouts": cited_layouts,
            "cited_buildings": cited_buildings,
            "unknown_buildings": unknown,
            "mismatched_layouts": mismatched}


EVIDENCE_COVERAGE_FACES = (
    ("room", "evidence_room_check",
     EVIDENCE_ROOM_CHECK_STATUSES),
    ("adjacency", "evidence_adjacency_check",
     EVIDENCE_ADJACENCY_CHECK_STATUSES),
    ("daylight", "evidence_daylight_check",
     EVIDENCE_DAYLIGHT_CHECK_STATUSES),
    ("area", "evidence_area_check",
     EVIDENCE_AREA_CHECK_STATUSES),
    ("floor", "evidence_floor_check",
     EVIDENCE_FLOOR_CHECK_STATUSES),
    ("entrance_edge", "evidence_entrance_edge_check",
     EVIDENCE_ENTRANCE_EDGE_CHECK_STATUSES),
    ("site", "evidence_site_check",
     EVIDENCE_SITE_CHECK_STATUSES),
    ("stair_core", "evidence_stair_core_check",
     EVIDENCE_STAIR_CORE_CHECK_STATUSES),
)


def evidence_coverage_summary(report_rows) -> dict:
    """Eight-face evidence coverage, side by side (112/226).

    Candidate y: increments 105-111 each check one face of a
    self-report's ``program_evidence`` and count it
    separately (increment 226 adds the stair-core face);
    nothing yet shows the faces of one
    report together. This summary does exactly that and no
    more: per report, each face's status verbatim beside
    the others, plus per-face status counts over the
    reports. It computes no merged score, no ranking and
    no pass/fail -- verified on one face says nothing about
    another face, a no-citation face is not a failed claim,
    and the summary neither rewrites the self-report
    classification nor credits any deepening. Malformed
    rows (missing face, status outside the face's
    vocabulary, duplicate gene id) are refused by name
    rather than summarised around.
    """
    face_counts = {face: {status: 0 for status in statuses}
                   for face, _, statuses
                   in EVIDENCE_COVERAGE_FACES}
    per_report, seen = [], set()
    for row in report_rows or ():
        gene_id = row.get("gene_id") if isinstance(
            row, dict) else None
        if not gene_id:
            raise ValueError(
                f"evidence coverage row without gene_id: "
                f"{row!r}; refusing to summarise it")
        if gene_id in seen:
            raise ValueError(
                f"duplicate evidence coverage row for "
                f"{gene_id!r}; one row per report")
        seen.add(gene_id)
        faces = {}
        for face, key, statuses in EVIDENCE_COVERAGE_FACES:
            check = row.get(key)
            status = (check.get("status")
                      if isinstance(check, dict) else None)
            if status not in statuses:
                raise ValueError(
                    f"evidence coverage for {gene_id!r} face "
                    f"{face!r} has status {status!r}, not one "
                    f"of {statuses}; refusing to summarise "
                    f"a malformed check")
            faces[face] = status
            face_counts[face][status] += 1
        per_report.append({
            "gene_id": gene_id,
            "status": row.get("status"),
            "faces": faces})
    return {
        "faces": [face for face, _, _
                  in EVIDENCE_COVERAGE_FACES],
        "per_report": per_report,
        "face_counts": face_counts,
        "note": ("eight evidence faces listed side by side "
                 "per report with per-face counts, never "
                 "merged into a score, ranking or pass/fail: "
                 "verified on one face says nothing about "
                 "another, a no-citation face is counted, "
                 "not a failed claim, and this summary "
                 "rewrites no self-report classification "
                 "and credits no deepening"),
    }


def gene_deepening_self_report_receipt(
        style_id: str, reports, *, consulted: bool, basis: str,
        supplied_partial_ids=None,
        program_room_ids=None,
        program_adjacencies=None,
        program_daylight=None,
        program_areas=None,
        program_floors=None,
        program_entrance_edge=None,
        program_site=None,
        program_stair_core=None,
        composition_layout=None,
        composition_building_names=None) -> dict:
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
    never rewrites the self-report status. Increment 106 adds
    the adjacency-statement cross-check
    (``program_evidence_adjacency_check``) beside it:
    ``program_adjacencies`` names the output program's declared
    ``adjacent_to`` map (None = caller cannot name it); each
    report row carries its ``evidence_adjacency_check`` and the
    receipt counts them separately in
    ``evidence_adjacency_check_counts``. A verified pair proves
    the declaration exists, not that the solved layout places
    the rooms side by side. Increment 107 adds the
    daylight-statement cross-check
    (``program_evidence_daylight_check``) beside it:
    ``program_daylight`` names the output program's declared
    ``needs_daylight`` map (None = caller cannot name it);
    each report row carries its ``evidence_daylight_check``
    and the receipt counts them separately in
    ``evidence_daylight_check_counts``. A verified statement
    proves the declaration matches, not that the solved
    layout gives the room daylight. Increment 108 adds the
    area-statement cross-check
    (``program_evidence_area_check``) beside it:
    ``program_areas`` names the output program's declared
    ``target_area_m2`` map (None = caller cannot name it);
    each report row carries its ``evidence_area_check`` and
    the receipt counts them separately in
    ``evidence_area_check_counts``. A verified statement
    proves the declaration matches within the predeclared
    tolerance, not that the solved layout gives the room
    that area. Increment 109 adds the floor-statement
    cross-check (``program_evidence_floor_check``) beside
    it: ``program_floors`` names the output program's
    declared ``floor`` map (None = caller cannot name it);
    each report row carries its ``evidence_floor_check``
    and the receipt counts them separately in
    ``evidence_floor_check_counts``. Floor is discrete, so
    a verified statement proves the declaration matches
    exactly, not that the solved layout places the room on
    that storey. Increment 110 adds the entrance-edge
    statement cross-check
    (``program_evidence_entrance_edge_check``) beside it:
    ``program_entrance_edge`` names the output program's
    declared ``site.entrance_edge`` (None = caller cannot
    name it); each report row carries its
    ``evidence_entrance_edge_check`` and the receipt counts
    them separately in
    ``evidence_entrance_edge_check_counts``. The edge is
    discrete, so a verified statement proves the
    declaration matches exactly, not that the solved layout
    puts the entrance on that edge. Increment 111 adds the
    site-value statement cross-check
    (``program_evidence_site_check``) beside it:
    ``program_site`` names the output program's declared
    ``site.width_m`` / ``site.depth_m`` / ``site.max_floors``
    (None = caller cannot name it); each report row carries
    its ``evidence_site_check`` and the receipt counts them
    separately in ``evidence_site_check_counts``. Width and
    depth verify within the predeclared tolerance
    max(0.05 m, 0.5% of declared), floors exactly; a
    verified statement proves the declarations match, not
    that the solved layout fits the site or uses that many
    storeys. Increment 226 adds the stair-core
    statement cross-check
    (``program_evidence_stair_core_check``) beside it:
    ``program_stair_core`` names the output program's
    declared ``stair_core`` anchor/width_m/depth_m, the
    string ``"absent"`` when it declared no core (a cited
    statement then mismatches -- the solver's defaulted
    east strip is not a declaration), or None when the
    caller cannot name it; each report row carries its
    ``evidence_stair_core_check`` and the receipt counts
    them separately in ``evidence_stair_core_check_counts``.
    The anchor verifies exactly, width/depth within the
    predeclared tolerance; a verified statement proves the
    declarations match, not that the solved layout places
    a usable stair there. Increment 112 adds
    ``evidence_coverage``: the eight faces of each report
    listed side by side with
    per-face counts (``evidence_coverage_summary``), never
    merged into a score or ranking, rewriting no
    classification and crediting no deepening. Increment 139
    adds the masterplan composition channel: when the caller
    names ``composition_layout`` + ``composition_building_names``
    (both or neither, refused otherwise), each report row also
    carries ``evidence_composition_check`` (explicit
    ``layout=<layout>`` / ``building:[<name>]`` citations checked
    against the composition actually output) counted in
    ``evidence_composition_check_counts`` beside -- never merged
    into -- the eight program faces, which read
    ``program_unavailable`` for composition evidence because it
    cites a layout and buildings, not one program's rooms.

    Honesty boundary: ``self_reported`` records the planner's
    claim with its cited program evidence; only the explicit
    ``room:<id>`` citations, ``adjacent(room:<a>,room:<b>)``
    statements, ``daylight(room:<id>)=true/false``
    statements, ``area(room:<id>)=<m2>`` statements,
    ``floor(room:<id>)=<int>`` statements,
    ``entrance_edge=<edge>`` statements,
    ``site_width_m`` / ``site_depth_m`` / ``site_floors``
    statements and ``stair_core_anchor`` /
    ``stair_core_width_m`` / ``stair_core_depth_m``
    statements are
    verified against the program, the rest of
    the evidence text is not independently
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
    adjacencies = _validated_program_adjacencies(
        program_adjacencies, room_ids)
    daylight = _validated_program_daylight(
        program_daylight, room_ids)
    areas = _validated_program_areas(program_areas, room_ids)
    floors = _validated_program_floors(program_floors, room_ids)
    entrance_edge = _validated_program_entrance_edge(
        program_entrance_edge)
    site = _validated_program_site(program_site)
    stair_core = _validated_program_stair_core(
        program_stair_core)
    if (composition_layout is None) != (
            composition_building_names is None):
        raise ValueError(
            "composition_layout and composition_building_names "
            "must be named together or not at all; refusing a "
            "half-named composition")
    comp_names = (None if composition_building_names is None
                  else list(composition_building_names))
    if comp_names is not None:
        if (not isinstance(composition_layout, str)
                or not composition_layout.strip()):
            raise ValueError(
                "composition_layout must be a non-empty string")
        if (not comp_names
                or len(set(comp_names)) != len(comp_names)
                or not all(isinstance(n, str) and n.strip()
                           for n in comp_names)):
            raise ValueError(
                f"composition_building_names must be unique "
                f"non-empty names, got {comp_names!r}")
    composition_counts = {
        status: 0 for status in
        EVIDENCE_COMPOSITION_CHECK_STATUSES}
    evidence_counts = {status: 0 for status in
                       EVIDENCE_ROOM_CHECK_STATUSES}
    adjacency_counts = {status: 0 for status in
                        EVIDENCE_ADJACENCY_CHECK_STATUSES}
    daylight_counts = {status: 0 for status in
                       EVIDENCE_DAYLIGHT_CHECK_STATUSES}
    area_counts = {status: 0 for status in
                   EVIDENCE_AREA_CHECK_STATUSES}
    floor_counts = {status: 0 for status in
                    EVIDENCE_FLOOR_CHECK_STATUSES}
    entrance_edge_counts = {
        status: 0 for status in
        EVIDENCE_ENTRANCE_EDGE_CHECK_STATUSES}
    site_counts = {status: 0 for status in
                   EVIDENCE_SITE_CHECK_STATUSES}
    stair_core_counts = {
        status: 0 for status in
        EVIDENCE_STAIR_CORE_CHECK_STATUSES}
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
        adjacency_check = program_evidence_adjacency_check(
            evidence, adjacencies, room_ids)
        adjacency_counts[adjacency_check["status"]] += 1
        daylight_check = program_evidence_daylight_check(
            evidence, daylight, room_ids)
        daylight_counts[daylight_check["status"]] += 1
        area_check = program_evidence_area_check(
            evidence, areas, room_ids)
        area_counts[area_check["status"]] += 1
        floor_check = program_evidence_floor_check(
            evidence, floors, room_ids)
        floor_counts[floor_check["status"]] += 1
        entrance_edge_check = (
            program_evidence_entrance_edge_check(
                evidence, entrance_edge))
        entrance_edge_counts[entrance_edge_check["status"]] += 1
        site_check = program_evidence_site_check(
            evidence, site)
        site_counts[site_check["status"]] += 1
        stair_core_check = (
            program_evidence_stair_core_check(
                evidence, stair_core))
        stair_core_counts[stair_core_check["status"]] += 1
        composition_check = None
        if comp_names is not None:
            composition_check = composition_evidence_check(
                evidence, composition_layout, comp_names)
            composition_counts[composition_check["status"]] += 1
        report_rows.append({
            "gene_id": gene_id, "status": status,
            "deepening": deepening,
            "program_evidence": evidence, "reason": reason,
            "evidence_room_check": check,
            "evidence_adjacency_check": adjacency_check,
            "evidence_daylight_check": daylight_check,
            "evidence_area_check": area_check,
            "evidence_floor_check": floor_check,
            "evidence_entrance_edge_check":
                entrance_edge_check,
            "evidence_site_check": site_check,
            "evidence_stair_core_check": stair_core_check,
            **({"evidence_composition_check": composition_check}
               if composition_check is not None else {})})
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
        gene_adjacency_check = (
            program_evidence_adjacency_check(
                evidence, adjacencies, room_ids)
            if evidence is not None else None)
        gene_daylight_check = (
            program_evidence_daylight_check(
                evidence, daylight, room_ids)
            if evidence is not None else None)
        gene_area_check = (
            program_evidence_area_check(
                evidence, areas, room_ids)
            if evidence is not None else None)
        gene_floor_check = (
            program_evidence_floor_check(
                evidence, floors, room_ids)
            if evidence is not None else None)
        gene_entrance_edge_check = (
            program_evidence_entrance_edge_check(
                evidence, entrance_edge)
            if evidence is not None else None)
        gene_site_check = (
            program_evidence_site_check(evidence, site)
            if evidence is not None else None)
        gene_stair_core_check = (
            program_evidence_stair_core_check(
                evidence, stair_core)
            if evidence is not None else None)
        gene_composition_check = (
            composition_evidence_check(
                evidence, composition_layout, comp_names)
            if evidence is not None and comp_names is not None
            else None)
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
            "evidence_room_check": gene_check,
            "evidence_adjacency_check": gene_adjacency_check,
            "evidence_daylight_check": gene_daylight_check,
            "evidence_area_check": gene_area_check,
            "evidence_floor_check": gene_floor_check,
            "evidence_entrance_edge_check":
                gene_entrance_edge_check,
            "evidence_site_check": gene_site_check,
            "evidence_stair_core_check":
                gene_stair_core_check,
            **({"evidence_composition_check":
                gene_composition_check}
               if comp_names is not None else {})})
    receipt = {
        "style_id": style_id, "gene_set": gene_set,
        "planner_consulted": consulted, "basis": basis,
        "supplied_partial_ids": supplied,
        "program_room_ids": room_ids,
        "program_adjacencies": adjacencies,
        "program_daylight": daylight,
        "program_areas": areas,
        "program_floors": floors,
        "program_entrance_edge": entrance_edge,
        "program_site": site,
        "program_stair_core": stair_core,
        "evidence_room_check_counts": evidence_counts,
        "evidence_adjacency_check_counts": adjacency_counts,
        "evidence_daylight_check_counts": daylight_counts,
        "evidence_area_check_counts": area_counts,
        "evidence_floor_check_counts": floor_counts,
        "evidence_entrance_edge_check_counts":
            entrance_edge_counts,
        "evidence_site_check_counts": site_counts,
        "evidence_stair_core_check_counts":
            stair_core_counts,
        "evidence_coverage": evidence_coverage_summary(
            report_rows),
        "genes": gene_rows, "reports": report_rows,
        "counts": counts,
        "note": ("self_reported is the planner's claim with "
                 "cited program evidence, not a measurement: "
                 "only explicit room:<id> citations, "
                 "adjacent(room:<a>,room:<b>) statements, "
                 "daylight(room:<id>)=true/false statements, "
                 "area(room:<id>)=<m2> statements, "
                 "floor(room:<id>)=<int> statements, "
                 "entrance_edge=<edge> statements and "
                 "site_width_m/site_depth_m/site_floors "
                 "statements and stair_core_anchor/"
                 "stair_core_width_m/stair_core_depth_m "
                 "statements "
                 "are checked against the output program "
                 "(evidence_room_check, "
                 "evidence_adjacency_check, "
                 "evidence_daylight_check, "
                 "evidence_area_check, "
                 "evidence_floor_check, "
                 "evidence_entrance_edge_check, "
                 "evidence_site_check and "
                 "evidence_stair_core_check, counted "
                 "separately, never rewriting the "
                 "self-report status and crediting no "
                 "deepening; a verified adjacency pair proves "
                 "the adjacent_to declaration exists, not "
                 "that the solved layout places the rooms "
                 "side by side, and a verified daylight "
                 "statement proves the needs_daylight "
                 "declaration matches, not that the solved "
                 "layout gives the room daylight, and a "
                 "verified area statement proves the "
                 "target_area_m2 declaration matches within "
                 "the predeclared tolerance (max 0.05 m2, "
                 "0.5% of declared), not that the solved "
                 "layout gives the room that area, and a "
                 "verified floor statement proves the floor "
                 "declaration matches exactly (discrete, no "
                 "tolerance), not that the solved layout "
                 "places the room on that storey, and a "
                 "verified entrance-edge statement proves "
                 "the site.entrance_edge declaration matches "
                 "exactly (discrete, no tolerance), not that "
                 "the solved layout puts the entrance on "
                 "that edge, and a verified site statement "
                 "proves the site.width_m/depth_m "
                 "declarations match within the predeclared "
                 "tolerance (max 0.05 m, 0.5% of declared) "
                 "and site.max_floors exactly, not that "
                 "the solved layout fits the site or uses "
                 "that many storeys, and a verified "
                 "stair-core statement proves the declared "
                 "stair_core anchor exactly and width/depth "
                 "within the predeclared tolerance (max "
                 "0.05 m, 0.5% of declared) -- a citation "
                 "against an omitted core mismatches, the "
                 "solver's defaulted strip is not a "
                 "declaration -- not that the solved layout "
                 "places a usable stair there); the rest "
                 "of the "
                 "evidence text is not independently "
                 "verified against the program or scene here, "
                 "the gene stays partial, and the partial-"
                 "focus disposition and scene-emission "
                 "receipts are unchanged. not_reported means "
                 "no claim was made, not proof the gene was "
                 "ignored. Invalid reports are named, never "
                 "credited; a gap gene can never be "
                 "self-reported as deepened. "
                 "evidence_coverage lists the eight faces "
                 "side by side per report with per-face "
                 "counts and merges none of them"),
    }
    if comp_names is not None:
        receipt["composition_layout"] = composition_layout
        receipt["composition_building_names"] = comp_names
        receipt["evidence_composition_check_counts"] = (
            composition_counts)
        receipt["note"] += (
            "; composition evidence (increment 139) is checked "
            "separately in evidence_composition_check: explicit "
            "layout=<layout> and building:[<name>] citations "
            "against the composition actually output, counted "
            "in evidence_composition_check_counts and never "
            "merged into the eight program faces (which read "
            "program_unavailable here because composition "
            "evidence cites a layout and buildings, not one "
            "program); a verified citation proves only that "
            "the cited layout/buildings are in the output "
            "composition, not that the gene was deepened")
    return receipt


SCENE_DIFF_STATUSES = (
    "diff_bound_signal_increased",
    "signal_present_no_diff",
    "signal_absent_in_current_scene",
    "signal_decreased",
    "unbindable_no_scene_signal",
    "unbound_no_baseline",
    "unbound_baseline_style_mismatch",
    "not_self_reported_no_diff_credit",
)


def _expression_rows(receipt, label):
    if not isinstance(receipt, dict) or not isinstance(
            receipt.get("genes"), list):
        raise ValueError(
            f"{label} expression receipt must be a dict with "
            f"a genes list; refusing to diff around it")
    rows = {}
    for row in receipt["genes"]:
        gene_id = row.get("gene_id") if isinstance(
            row, dict) else None
        if not gene_id or gene_id in rows:
            raise ValueError(
                f"{label} expression receipt has missing or "
                f"duplicate gene_id {gene_id!r}; refusing an "
                f"ambiguous diff")
        count = row.get("count")
        if count is not None and (
                isinstance(count, bool)
                or not isinstance(count, int) or count < 0):
            raise ValueError(
                f"{label} expression count for {gene_id!r} "
                f"is {count!r}, not a non-negative int or "
                f"None; refusing to diff it")
        rows[gene_id] = row
    return rows


def self_report_scene_diff_receipt(
        self_report_receipt, current_expression,
        baseline_expression=None, *,
        baseline_basis="no_baseline_supplied") -> dict:
    """Bind self-reports to a machine-checkable scene diff.

    Increment 117, queue item 3 (Mlin's 2026-12-27 rule: a
    self-report channel must bind to a checkable scene
    difference or credit nothing). Increments 103-112 record
    the planner's claim and check its cited program
    statements, but presence of a registered emission in the
    current scene alone credits nothing -- increment 101
    established emission is preset/typology driven. So the
    only credited state here is
    ``diff_bound_signal_increased``: the gene has a
    registered signal, a baseline expression receipt for the
    *same style* was supplied, and the signal count strictly
    increased against that baseline. Every other
    self-reported claim is named and uncredited:
    ``unbindable_no_scene_signal`` (no registered signal
    exists to diff), ``unbound_no_baseline``,
    ``unbound_baseline_style_mismatch`` (counts across
    styles are not comparable),
    ``signal_present_no_diff`` (already emitted in the
    baseline; presence is the preset's, not the claim's),
    ``signal_absent_in_current_scene`` and
    ``signal_decreased``. Invalid reports are listed as
    ``not_self_reported_no_diff_credit`` and never diffed
    into credit. The self-report classification itself is
    not rewritten, no merged score is computed, and even a
    diff-bound increase does not prove the planner caused
    it -- brief, site, typology or seed may also have
    changed between the two designs; ``baseline_basis``
    names what the baseline is so that judgement stays
    visible instead of implied.
    """
    if not isinstance(self_report_receipt, dict) or not \
            isinstance(self_report_receipt.get("reports"),
                       list):
        raise ValueError(
            "self_report_receipt must be a dict with a "
            "reports list; refusing to bind around it")
    style_id = self_report_receipt.get("style_id")
    gene_set = self_report_receipt.get("gene_set")
    current_rows = _expression_rows(
        current_expression, "current")
    if current_expression.get("style_id") != style_id or \
            current_expression.get("gene_set") != gene_set:
        raise ValueError(
            f"current expression receipt style/gene_set "
            f"{current_expression.get('style_id')!r}/"
            f"{current_expression.get('gene_set')!r} does "
            f"not match self-report receipt "
            f"{style_id!r}/{gene_set!r}; refusing to bind "
            f"a claim to another design's scene")
    baseline_rows = None
    baseline_style = None
    if baseline_expression is not None:
        baseline_rows = _expression_rows(
            baseline_expression, "baseline")
        baseline_style = baseline_expression.get("style_id")
    counts = {status: 0 for status in SCENE_DIFF_STATUSES}
    counts["self_reported_total"] = 0
    counts["scene_diff_credited"] = 0
    rows, seen = [], set()
    for report in self_report_receipt["reports"]:
        gene_id = report.get("gene_id") if isinstance(
            report, dict) else None
        if not gene_id or gene_id in seen:
            raise ValueError(
                f"self-report receipt has missing or "
                f"duplicate gene_id {gene_id!r}; refusing "
                f"an ambiguous diff")
        seen.add(gene_id)
        spec = EMISSION_SIGNALS.get((gene_set, gene_id))
        current_count = baseline_count = delta = None
        if report.get("status") != "self_reported":
            status = "not_self_reported_no_diff_credit"
        else:
            counts["self_reported_total"] += 1
            if spec is None:
                status = "unbindable_no_scene_signal"
            elif baseline_rows is None:
                status = "unbound_no_baseline"
                current_count = _signal_count(
                    current_rows, gene_id, "current")
            elif baseline_style != style_id:
                status = "unbound_baseline_style_mismatch"
                current_count = _signal_count(
                    current_rows, gene_id, "current")
            else:
                current_count = _signal_count(
                    current_rows, gene_id, "current")
                baseline_count = _signal_count(
                    baseline_rows, gene_id, "baseline")
                delta = current_count - baseline_count
                if delta > 0:
                    status = "diff_bound_signal_increased"
                elif delta < 0:
                    status = "signal_decreased"
                elif current_count:
                    status = "signal_present_no_diff"
                else:
                    status = "signal_absent_in_current_scene"
        credited = status == "diff_bound_signal_increased"
        counts[status] += 1
        counts["scene_diff_credited"] += int(credited)
        rows.append({
            "gene_id": gene_id,
            "self_report_status": report.get("status"),
            "status": status,
            "scene_diff_credit": credited,
            "channel": spec["channel"] if spec else None,
            "match": spec["match"] if spec else None,
            "scope": spec["scope"] if spec else
                     _NO_SIGNAL_REASON,
            "current_count": current_count,
            "baseline_count": baseline_count,
            "delta": delta})
    return {
        "style_id": style_id, "gene_set": gene_set,
        "baseline_basis": baseline_basis,
        "baseline_style_id": baseline_style,
        "reports": rows, "counts": counts,
        "note": ("a self-report is credited here only as "
                 "diff_bound_signal_increased: registered "
                 "signal, same-style baseline supplied, and "
                 "signal count strictly increased against "
                 "that baseline. Presence without a diff is "
                 "the preset's, not the claim's; no-signal "
                 "genes are unbindable and stay uncredited "
                 "however sincere the claim; invalid "
                 "reports earn no diff credit. The "
                 "self-report classification is not "
                 "rewritten and no merged score is "
                 "computed. Even a diff-bound increase "
                 "does not prove the planner caused it -- "
                 "brief, site, typology or seed may also "
                 "have changed; baseline_basis names the "
                 "baseline so that stays visible"),
    }


def _signal_count(rows, gene_id, label):
    row = rows.get(gene_id)
    if row is None or row.get("count") is None:
        raise ValueError(
            f"{label} expression receipt has no signal "
            f"count for {gene_id!r}; refusing to diff a "
            f"stale receipt")
    return row["count"]

"""L1-L4 dimension labels and PenaltyCode vocabulary (increment 125).

Second adoption item from the eight external aesthetic files
forwarded by Navi on 2026-12-28 (evaluated before adoption, Mlin
reviewed).  Two naming aids survive, both stripped of the external
chain's arithmetic:

- **L1-L4 layers as dimension labels only.**  The external
  AestheticStandard.md layered critique into L1 construction
  truth / L2 formal grammar / L3 material & light / L4 context &
  atmosphere, with L1 as a hard gate.  Parti adopts the four
  labels as a presentation taxonomy for its existing critique
  dimensions and deterministic aesthetic checks -- and explicitly
  does NOT adopt the gate semantics: no layer passes, fails,
  blocks or outranks another, and a layer grouping never rolls
  member statuses up into a layer status or score.  Each item has
  exactly one primary layer (secondary aspects are named in text,
  never counted), so grouping cannot double-count a finding --
  the condition Mlin attached to this adoption.
- **PenaltyCode vocabulary as names, not deductions.**  The
  external schema's six codes (FLOATING_ELEMENT, MISSING_CLOSURE,
  FLAT_FACADE, MATERIAL_OVERLOAD, WEAK_ENTRY, UV_SCALE) are kept
  as a shared naming vocabulary for findings.  The deduction
  values, weights and weighted-score arithmetic that came with
  them are rejected by name, as in increments 5/8/124: a code
  here carries a definition, a layer and an honest coverage
  status, never a number of points.  Codes Parti does not yet
  check are ``not_yet_checked_named`` -- listing a code must not
  imply the check exists.
"""
from __future__ import annotations

AESTHETIC_TAXONOMY_SCHEMA = "parti-aesthetic-taxonomy-v1"

_SOURCE = {
    "origin": ("external aesthetic files forwarded by Navi "
               "2026-12-28 (AestheticStandard.md L1-L4 layers, "
               "aesthetic_schema.py PenaltyCode), adapted after "
               "critical evaluation; Mlin reviewed the adoption "
               "list"),
    "adapted": ("L1-L4 as presentation labels with exactly one "
                "primary layer per item; PenaltyCode names with "
                "definitions and honest coverage status"),
    "rejected": ("L1 as a hard gate, layer pass/fail or roll-up "
                 "status, deduction values, dimension weights, "
                 "weighted-score arithmetic, pass threshold"),
}

LAYERS = {
    "L1": {
        "id": "construction_truth",
        "name_zh": "构造真值",
        "covers": ("whether the building stands, connects and "
                   "can be entered and circulated through"),
        "gate_semantics": ("none: label only, the external hard-"
                           "gate reading is rejected by name"),
    },
    "L2": {
        "id": "formal_grammar",
        "name_zh": "形式语法",
        "covers": ("massing, proportion, rhythm, facade "
                   "articulation and style grammar"),
        "gate_semantics": "none: label only",
    },
    "L3": {
        "id": "material_light",
        "name_zh": "材料光影",
        "covers": ("material balance, daylight, fenestration "
                   "and shadow depth"),
        "gate_semantics": "none: label only",
    },
    "L4": {
        "id": "context_atmosphere",
        "name_zh": "语境氛围",
        "covers": ("site fit, street interface, neighbours and "
                   "atmosphere"),
        "gate_semantics": "none: label only",
    },
}

# Exactly one primary layer per critique dimension.  Secondary
# aspects are named so the simplification is visible, never
# counted as a second membership.
DIMENSION_LAYERS = {
    "massing_proportion": {
        "layer": "L2",
        "secondary_aspects_named_not_counted": ["L4"],
    },
    "daylight_fenestration": {
        "layer": "L3",
        "secondary_aspects_named_not_counted": ["L2"],
    },
    "style_tectonic_fidelity": {
        "layer": "L2",
        "secondary_aspects_named_not_counted": ["L1", "L3"],
    },
    "site_integration": {
        "layer": "L4",
        "secondary_aspects_named_not_counted": ["L1"],
    },
    "circulation_logic": {
        "layer": "L1",
        "secondary_aspects_named_not_counted": ["L2"],
    },
}

# Entry cue categories measured by increment 127 and named by
# StyleDNA.preferred_entry_cue (increment 129): one vocabulary,
# so a style cannot prefer a cue the check cannot see.
ENTRY_CUE_CATEGORIES = (
    "wider_than_median_window", "entrance_light",
    "canopy_or_porch", "steps_or_stoop", "door_surround_trim",
    "flanking_columns", "recessed_entry",
    "gallery_or_eave_overhead",
)

# The deterministic checks of increments 124/126, same discipline.
AESTHETIC_CHECK_LAYERS = {
    "homogeneous_facade_run_m": {
        "layer": "L2", "penalty_code": "FLAT_FACADE",
    },
    "facade_depth_planes": {
        "layer": "L2", "penalty_code": "FLAT_FACADE",
    },
    "facade_material_share": {
        "layer": "L3", "penalty_code": "MATERIAL_OVERLOAD",
    },
    "ground_floor_height_ratio": {
        "layer": "L2", "penalty_code": None,
    },
    "facade_closure": {
        "layer": "L2", "penalty_code": "MISSING_CLOSURE",
    },
    "entry_readability": {
        "layer": "L4", "penalty_code": "WEAK_ENTRY",
    },
    "uv_module_scale": {
        "layer": "L3", "penalty_code": "UV_SCALE",
    },
    "facade_material_count": {
        "layer": "L3", "penalty_code": "MATERIAL_OVERLOAD",
    },
}

# Coverage status is the honest part: a code whose check does not
# exist yet says so, with the queued adoption item that would
# close it.  No deduction value exists anywhere in this table.
PENALTY_CODES = {
    "FLOATING_ELEMENT": {
        "layer": "L1",
        "definition": ("an element with no support path to the "
                       "ground or to a supported element"),
        "coverage": "partially_covered_named",
        "coverage_basis": ("multibox support_ratio measures "
                           "per-box support in form composition; "
                           "no scene-wide floating-element check "
                           "over compiled shells/instances yet, "
                           "and the external any-XY-overlap rule "
                           "was rejected as too weak (a 99% "
                           "cantilever would pass)"),
    },
    "MISSING_CLOSURE": {
        "layer": "L2",
        "definition": ("roof edge without coping/cornice closure "
                       "or wall-to-ground transition without a "
                       "base/plinth reading"),
        "coverage": "partially_covered_named",
        "coverage_basis": ("increment 126 measures coping/"
                           "cornice-or-parapet and plinth/base "
                           "existence per building; existence "
                           "only, absence warns only against a "
                           "caller-declared requirement, and "
                           "string-course articulation between "
                           "top and base is not judged"),
    },
    "FLAT_FACADE": {
        "layer": "L2",
        "definition": ("a long facade reading as one unarticulated "
                       "plane"),
        "coverage": "partially_covered_named",
        "coverage_basis": ("increment 124 measures homogeneous "
                           "run and depth planes; no threshold is "
                           "calibrated, so the code names the "
                           "finding shape, not a verdict"),
    },
    "MATERIAL_OVERLOAD": {
        "layer": "L3",
        "definition": ("too many competing materials, or one "
                       "material swamping the facade balance"),
        "coverage": "partially_covered_named",
        "coverage_basis": ("increment 124 measures material-slot "
                           "area shares and increment 129 counts "
                           "distinct semantic materials bound by "
                           "the tectonic kits (fallback bindings "
                           "excluded by name); absence warns only "
                           "against a declared max_materials "
                           "(caller threshold or StyleDNA field), "
                           "no balance line is calibrated, and "
                           "the 13 presets leave max_materials "
                           "unset as a named gap"),
    },
    "WEAK_ENTRY": {
        "layer": "L4",
        "definition": ("the entrance is not readable from the "
                       "approach: no cue, recess, canopy or "
                       "hierarchy marks it"),
        "coverage": "partially_covered_named",
        "coverage_basis": ("increment 127 measures named cue "
                           "categories per entrance door "
                           "(wider than the median window, "
                           "entrance light, canopy/porch, "
                           "steps, door surround, flanking "
                           "columns, recess, gallery/eave "
                           "overhead); cue presence is not "
                           "readability from the approach, no "
                           "cue count is a score, and increment "
                           "129 lets a caller or StyleDNA declare "
                           "preferred_entry_cue so absence of "
                           "that named cue warns by name (the "
                           "13 presets leave it unset as a "
                           "named gap)"),
    },
    "UV_SCALE": {
        "layer": "L3",
        "definition": ("texture/UV scale inconsistent with the "
                       "real-world material module"),
        "coverage": "partially_covered_named",
        "coverage_basis": ("increment 128 measures the declared "
                           "triplanar tile module per "
                           "tectonic-kit binding (same semantic "
                           "at two tile sizes named "
                           "inconsistent; caller-declared "
                           "uv_tile_range_m warns by name); "
                           "tile values are declared starting "
                           "parameters not yet applied by a UE "
                           "master material, Parti holds no "
                           "real-world module truth, and "
                           "parti.uv world-metre derivation "
                           "for the compiled layer is a "
                           "separate path not re-measured"),
    },
}


def _validate_assignment(table, item_kind):
    for name, row in table.items():
        layer = row.get("layer")
        if layer not in LAYERS:
            raise ValueError(
                f"{item_kind} {name!r} assigned to unknown layer "
                f"{layer!r}; known layers: {', '.join(LAYERS)}")
        for secondary in row.get(
                "secondary_aspects_named_not_counted", []):
            if secondary not in LAYERS:
                raise ValueError(
                    f"{item_kind} {name!r} names unknown "
                    f"secondary layer {secondary!r}")
            if secondary == layer:
                raise ValueError(
                    f"{item_kind} {name!r} lists its primary "
                    f"layer {layer!r} as secondary")


_validate_assignment(DIMENSION_LAYERS, "critique dimension")
_validate_assignment(AESTHETIC_CHECK_LAYERS, "aesthetic check")
_validate_assignment(PENALTY_CODES, "penalty code")
for _check, _row in AESTHETIC_CHECK_LAYERS.items():
    _code = _row.get("penalty_code")
    if _code is not None and _code not in PENALTY_CODES:
        raise ValueError(
            f"aesthetic check {_check!r} references unknown "
            f"penalty code {_code!r}")


def dimension_layer(dimension: str) -> dict:
    """Primary-layer label for one critique dimension.

    Unknown dimensions are a named error, never a default layer:
    silently labelling an unreviewed dimension would hide that
    the taxonomy has not caught up with the critique.
    """
    row = DIMENSION_LAYERS.get(dimension)
    if row is None:
        raise ValueError(
            f"unknown critique dimension {dimension!r}; known: "
            f"{', '.join(DIMENSION_LAYERS)}")
    layer = LAYERS[row["layer"]]
    return {
        "dimension": dimension,
        "layer": row["layer"],
        "layer_id": layer["id"],
        "layer_name_zh": layer["name_zh"],
        "secondary_aspects_named_not_counted": list(
            row["secondary_aspects_named_not_counted"]),
    }


def group_dimensions_by_layer(dimensions) -> dict:
    """Group dimension audits under their primary layer labels.

    ``dimensions`` is an iterable of mappings (or objects) with
    ``dimension`` and ``status``.  Member statuses are carried
    verbatim and listed separately; there is deliberately no
    layer status, layer score or pass/fail -- a roll-up would be
    the merged judgement Parti rejects, one level up.  Counts
    are membership counts only, and every dimension appears in
    exactly one layer.
    """
    grouped = {code: [] for code in LAYERS}
    seen = set()
    for entry in dimensions:
        name = (entry["dimension"] if isinstance(entry, dict)
                else entry.dimension)
        status = (entry["status"] if isinstance(entry, dict)
                  else entry.status)
        if name in seen:
            raise ValueError(
                f"dimension {name!r} appears twice; grouping it "
                f"twice would double-count one finding")
        seen.add(name)
        label = dimension_layer(name)
        grouped[label["layer"]].append(
            {"dimension": name, "status": status})
    return {
        "schema": AESTHETIC_TAXONOMY_SCHEMA,
        "source": dict(_SOURCE),
        "basis": ("L1-L4 are presentation labels with exactly "
                  "one primary layer per dimension; member "
                  "statuses stay separate, counts are membership "
                  "counts only, and no layer status, score, "
                  "gate or deduction is computed"),
        "layers": {
            code: {
                "layer_id": LAYERS[code]["id"],
                "layer_name_zh": LAYERS[code]["name_zh"],
                "covers": LAYERS[code]["covers"],
                "gate_semantics": LAYERS[code]["gate_semantics"],
                "members": grouped[code],
                "member_count": len(grouped[code]),
            }
            for code in LAYERS
        },
        "dimension_count": len(seen),
    }


def penalty_code_vocabulary() -> dict:
    """The six-code naming vocabulary with coverage status.

    Returned as data for receipts/panels; contains no deduction
    values by construction.
    """
    return {
        "schema": AESTHETIC_TAXONOMY_SCHEMA,
        "source": dict(_SOURCE),
        "basis": ("codes name finding shapes only; deduction "
                  "values, weights and weighted-score arithmetic "
                  "from the external schema are rejected, and "
                  "not_yet_checked_named codes must not be read "
                  "as checks that exist"),
        "codes": {
            code: dict(row) for code, row in PENALTY_CODES.items()
        },
    }

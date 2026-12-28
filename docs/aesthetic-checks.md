# Deterministic facade aesthetic checks (increment 124)

Source: eight external aesthetic files forwarded by Navi on
2026-12-28, critically evaluated before adoption (Mlin reviewed
the adoption list). The external chain centred on an overall
score, a pass threshold and automatic patch iteration — all
rejected by name, as in increments 5/8. What was adapted is four
deterministic measurements the existing evaluation did not have,
implemented in `parti/aesthetic_checks.py` (entry cue
existence added increment 127, UV module scale increment 128,
declared style intent increment 129):

| Check | Measurement |
|---|---|
| `homogeneous_facade_run_m` | Longest merged tangent projection of visible exterior-wall cells sharing building, direction, plane and material slot. Openings do not break the run (sill/head cells cover the projection); sweeps/instances articulation does not break it either — both named in the receipt basis. |
| `facade_depth_planes` | Visible exterior-wall planes per building and facade direction (richest direction reported). A plane counts only with visible area ≥ 2 m² and frontage ≥ 1 m — a measurement convention against reveal/arch slivers, not an aesthetic line. |
| `facade_material_share` | Facade area share by material slot: visible shell facade cells (exterior_wall/plinth/parapet/gable) + kit-instance frontal area + sweep area approximated as path length × profile height. Slot shares, not semantic-material shares; approximations named in the basis. |
| `facade_closure` (increment 126) | Per building, top closure = cornice sweep or parapet face reaching the upper half of the exterior-wall z range; base closure = plinth face or plinth_trim sweep starting in the lower half. Wrong-half evidence is named misplaced and does not count; roof/gable form is listed separately and never satisfies top closure by itself. Existence only — absence warns only against declared `require_top_closure`/`require_base_closure`, since a plinth-less facade can be a style decision. |
| `entry_readability` (increment 127) | Per entrance door (`kit_tag=door_entrance` only; interior doors never count), which named cue categories are present: wider than the median window of the same building, entrance light, canopy/porch or steps within 3 m in plan, door-surround trim sweep sharing the door semantic id, ≥2 columns within 4 m, door centre inset > 0.3 m from the exterior-wall bbox (recess; balcony/roof/plinth protrusion excluded from that bbox), gallery/eave sweep within 3 m. Categories are listed, never summed; cue presence is not readability from the approach (approach path, sightlines, signage, leaf contrast named as not measured). Absence warns only against declared `require_entry_cue`, and
since increment 129 absence of a declared `preferred_entry_cue`
(caller threshold or StyleDNA field, one of the eight measurable
categories) warns by name; generation does not build the cue. a building with no entrance door is named, not guessed. |
| `uv_module_scale` (increment 128) | Declared triplanar tile module (`triplanar_tile_m`, world-space texture repeat in metres) per tectonic-kit binding in the scene: per-binding list, opaque non-fallback min/max/ratio, and the same semantic material bound at two tile sizes in one scene named inconsistent. Transparent (glass) and unknown-semantic fallback bindings are named and excluded from the statistics — a glass tile is not a texture module and a fallback tile is a placeholder, not a decision. Warns only against a caller-declared `uv_tile_range_m`; Parti holds no real-world module truth and invents none. Tile values are declared starting parameters not yet applied by a UE master material, so this measures declared-module consistency, not rendered texel density; `parti.uv` world-metre derivation for the CompiledGeometry layer is a separate path, named as not re-measured. Scenes without tectonic kits report `not_measurable_named`. |
| `facade_material_count` (increment 129) | Distinct semantic materials bound by the scene's tectonic kits (one semantic in several slots counts once). Transparent glass is counted and listed separately; unknown-semantic fallback bindings are named and excluded. Bindings are declared kit composition, not visible area — area balance is `facade_material_share`. Warns only against a declared `max_materials` (caller threshold or StyleDNA field via `style_declared_thresholds`); generation does not prune the palette to meet it. Scenes without kits report `not_measurable_named`, and a declared maximum that could not be applied is named in the basis. |
| `ground_floor_height_ratio` | Ground floor height over the median upper floor height, from caller-declared `floor_heights_m` or per-floor exterior-wall semantic tokens. Scenes without either (form-compiler scenes, single storey) report `not_measurable_named`, never a guessed ratio. |

Visibility: shell walls are boxes, so every pier/sill box carries
a back face inside the wall. Per building and direction, the
tangent/z breakpoint grid is owned by the outermost vertical
facade face covering each cell; faces whose normal points toward
their building's bounding-box centre are excluded as
interior-facing and counted in the receipt. Recessed planes
(loggia backs, entry reveals) stay visible through their
openings. Non-rectangular faces enter by bounding rectangle.

## Calibration discipline

The external numbers — homogeneous facade ≤ 15–20 m, depth
planes ≥ 3, material share 70/20/10, ground floor ≥ 1.15× — are
**uncalibrated claims**, recorded in every receipt's `source`
block. They are not Parti thresholds:

- No default thresholds. Without caller-declared `thresholds`,
  every check is `measured_only_no_threshold_declared`.
- Declared thresholds are opt-in (same discipline as massing
  limits). Exceeding one produces a named warning
  (`named_warning_*`), never a failure, a deduction or a score.
- There is no merged score, pass/fail or automatic patch
  anywhere in the receipt.

## 13-preset distribution (calibration data)

`preset_aesthetic_distribution()` — CLI:
`python -m parti --aesthetic-distribution` — measures all 13
style presets compiled over one declared baseline (two-floor
office example, bar typology, seed 0; identical massing, style
compilation only). First run findings, also computed into the
receipt's `calibration_findings`:

- Homogeneous run is 14.0 m for every preset — the full facade
  length. The measurement saturates at massing length, so no
  line can be calibrated from presets alone; a longer/more
  varied massing set is needed before any run limit means
  anything.
- Ground-floor ratio is 1.0 for every preset: floor heights
  come from the program/typology, not the style. Preset
  distribution cannot calibrate this check.
- Depth planes vary by preset (1–3, median 1): most presets
  compile a single visible wall plane per direction on this
  massing; recessed-loggia presets (mediterranean_villa,
  islamic_courtyard) reach 3. The external ≥ 3 claim would warn
  on most of the current catalogue.
- Entry cues: every preset compiles one entrance door;
  ando_concrete, nordic_timber and plain doors carry no named
  cue category on this baseline (door no wider than the median
  window, no entrance light/columns/gallery), the other ten
  carry at least one. Named, not judged — a quiet entry can be
  the style.
- Facade closure: top closure present for 13/13 presets, base
  closure for 10/13 (absent: ando_concrete, high_tech, plain —
  plinth-less styles the check names but does not judge).
- Declared UV tile modules span 0.90–3.00 m across presets
  (opaque bindings; islamic_courtyard's 0.9 m glazed tile is
  the minimum, several presets declare a 3.0 m wall render).
  No preset binds one semantic material at two tile sizes.
  Declared starting parameters only — nothing applies them in
  UE yet, and no real-world module line is set from this.
- Distinct semantic materials bound per preset: 4–5
  (ando_concrete/brutalist_monolith 4, the other eleven 5,
  glass included). `max_materials` and `preferred_entry_cue`
  are unset for 13/13 presets — a named gap, no value invented;
  filling either is a per-style decision, not a calibration
  output.
- Primary-wall slot share ranges 0.399–0.747 across presets
  (glass 0.086–0.255, trim 0.042–0.357). The external 70/20/10
  split sits inside the observed range for some presets and far
  outside for trim-heavy ones; adopting it as a line would need
  a style-by-style decision, not a global threshold.

No threshold is set by this distribution and no preset passes or
fails anything. Entry readability landed as increment 127, UV
module scale as increment 128 and StyleDNA
`max_materials`/`preferred_entry_cue` as increment 129;
deterministic-first VLM gating remains queued separately.

## L1-L4 labels and PenaltyCode vocabulary (increment 125)

Second adoption item, in `parti/aesthetic_taxonomy.py`. The
external L1 construction truth / L2 formal grammar / L3 material
& light / L4 context & atmosphere layers are adopted as
presentation labels only: each critique dimension and each of the
checks above carries exactly one primary layer (secondary
aspects named, never counted, so grouping cannot double-count a
finding), member statuses stay verbatim, and there is no layer
status, score, pass/fail or gate -- the external "L1 as hard
gate" reading is rejected by name. Critique reports carry the
grouping as `dimension_layers`; check rows carry `layer` and
`penalty_code`.

The external PenaltyCode six codes (FLOATING_ELEMENT,
MISSING_CLOSURE, FLAT_FACADE, MATERIAL_OVERLOAD, WEAK_ENTRY,
UV_SCALE) are adopted as a naming vocabulary with definitions
and honest coverage status, without the deduction values,
weights or weighted-score arithmetic that came with them.
FLAT_FACADE, MATERIAL_OVERLOAD, (since increment 126)
MISSING_CLOSURE, (since increment 127) WEAK_ENTRY and (since
increment 128) UV_SCALE are partially covered by the
measurements above, FLOATING_ELEMENT partially by multibox
support ratios. No code remains `not_yet_checked_named`, and
none claims full coverage -- each coverage basis names what
its check does not see. Since increment 129 a declared
StyleDNA `preferred_entry_cue`/`max_materials` is checked
against the compiled scene; both fields stay unset on the 13
presets as a named gap.

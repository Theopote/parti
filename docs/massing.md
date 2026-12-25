# Massing layer v0

`parti/massing.py` derives the volume (IR layer 3) from a solved floor
plan. Before this increment `BuildingPlan.massing` was a placeholder
nothing filled; now `derive_massing(program, plan, params)` returns a
`MassingResult` (the IR `Massing`, a `MassingMetrics`, and degradation
receipts), and `apply_massing(doc, params)` stores the derived massing
back into a `BuildingPlan`. Same shape as the openings layer: read the
IR, report, change nothing else.

## What is derived

- Footprint (the site rectangle — see limits), stacked storeys,
  eaves and ridge height.
- Gross floor area, net program area, circulation area (corridor +
  stair/landing), unassigned area, and net-to-gross efficiency.
- Wall area per orientation (gable triangles land on the gable-end
  walls), sloped roof area, envelope area, volume (box + roof), and
  form factor (envelope / volume, the standard compactness proxy —
  geometry only, not an energy simulation).
- Roof forms: `flat`, `gable`, `hip`, pitch configurable
  (`MassingParams.roof_pitch_deg`, default 30°, validated to
  [5°, 60°] for pitched roofs; ignored for flat). Gable ridge runs
  along the longer axis (east-west on a square footprint). Hip area
  is footprint / cos(pitch), exact for equal-pitch facets; hip volume
  by prismatoid.

## Degradations (they speak)

- `unassigned_area` — per floor, area that is neither a program room
  nor circulation is named with its size instead of being absorbed
  into room areas; placed area exceeding the footprint is named too.
- `footprint_overflow` — a room reaching beyond the site rectangle.
- `empty_floor` — a missing intermediate storey; the massing still
  stacks through it, and says so.
- `floor_overflow` — stacked storeys beyond `site.max_floors`.
- Opt-in limits, silent when unset (Parti ships no zoning defaults —
  inventing one would be a fake code claim): `max_height_m` (to
  ridge), `max_coverage`, `min_efficiency` report
  `height_limit_exceeded` / `coverage_exceeded` /
  `efficiency_below_target` when missed.

## Honest limits

- **Site conflates plot and footprint.** The solver tiles the whole
  site, so coverage is 1.0 by construction: no setback, yard, or
  L-shaped footprint exists yet. Setting `max_coverage < 1.0` makes
  the receipt state this instead of hiding it. Separating plot from
  footprint is a future increment (it changes the solver's rectangle,
  not just this layer).
- Single box here: step-backs, podium/tower, cantilever and atrium
  volumes live in the multi-box layer (increment 16,
  [multibox.md](multibox.md)), which evaluates a stated stack but
  does not reshape the solved plan; roof overhang still absent;
  wall thickness ignored (areas to the site boundary, as the
  plan's are).
- Efficiency counts solver-placed corridor/stair as circulation and
  everything else as net; open-plan circulation inside a program room
  (cafe seating) therefore reads as net. Stated, not adjusted.

## Try it

```bash
python3 -m parti house --roof gable
python3 -m parti office2 --roof hip
```

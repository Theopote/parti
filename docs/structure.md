# Structure layer v0 (increment 15)

Regular column-grid overlay, span/cantilever checks, and
opening-vs-column rhythm. Until now the only "grid" in Parti was
the semantic skeleton's coordination axes — room boundaries,
perimeter columns, explicitly not a structural design — and
nothing could say whether a solved plan spans plausibly, where a
column would stand inside a room, or whether a window dies into
a column line. This layer answers those three questions and
keeps its place: it is a coordination overlay, not structural
design. No loads, member sizing, foundations, lateral system, or
code claim.

## Types (`parti/structure.py`)

- `StructureParams(target_bay_m=4.5, min_bay_m=2.4,
  max_span_m=7.5, column_size_m=0.4,
  min_opening_clearance_m=0.3, max_cantilever_ratio=0.4,
  min_clear_height_m=None)` — experience values for everyday
  frames, stated so they can be argued with (same discipline as
  the openings daylight threshold). Inconsistent bounds
  (`min > target > max`) are rejected by name.
  `min_clear_height_m` is opt-in: Parti invents no ceiling
  requirement.
- `CantileverSpec(edge, depth_m, floor>=1)` — a requested
  overhang. A ground-floor "cantilever" is rejected: that is a
  bigger footprint.
- `StructureColumn` (`col_x{i}y{j}`, skeleton `grid_ref` form;
  corner/perimeter/interior; same grid every floor — no transfer
  structure is modelled, so none is implied), `Bay`,
  `StructureMetrics`, `StructureResult`.

## Evaluation (`evaluate_structure`)

Pure, like site/massing/openings: reads program + solved plan
(+ openings, + cantilever specs), returns grid/columns/metrics
and `Degradation` receipts, moves nothing.

- **Grid**: per axis, the bay count whose bay is closest to
  `target_bay_m` inside `[min_bay_m, max_span_m]` (ties: fewer
  bays). When no count satisfies both bounds, the
  least-violating grid is still returned and named
  (`span_exceeded` / `bay_below_minimum`), never clamped.
- **Intrusion**: a column strictly inside a room (clear of every
  wall by more than half the column) is named per room —
  `column_intrudes_room`, with `column_in_stair_core` /
  `column_in_corridor` as their own kinds because those are
  obstructions, not furnishing decisions. A column on a partition
  line is coordination, not intrusion.
- **Facade rhythm**: with openings supplied, any opening whose
  jamb comes within `min_opening_clearance_m` of a column face
  on its wall is `opening_column_conflict`. Without openings,
  the receipt says `opening_rhythm_not_checked` and the count
  metric is `None` — unverified, not passed.
- **Cantilever**: depth is ratio-checked against the adjacent
  back-span bay (`cantilever_ratio_exceeded`,
  `cantilever_floor_missing`), but geometry is not generated —
  massing v0 is a single box, slabs are solid rectangles — so
  every request also carries a `capability_gap`. Checking a
  ratio is not modelling a cantilever.
- **Metrics**: grid axes, bays, column counts, max span per
  axis, `slab_span_m` (shorter governing bay — what a one-way
  slab works over, kept separate so max span is never read as a
  slab claim), indicative beam depth (max span / 12) and clear
  height below it (`clear_height_below_minimum` only against an
  opt-in stated minimum), intrusions by room, opening conflict
  count, cantilever ratios.

## What it surfaces on the worked examples

All four examples get 12 columns (2 interior), max span 5.0 m —
and every one has findings the plan score cannot see:

- house: columns stand in the living room (4, 5) and the bath
  (8, 5); 5 of the generated openings conflict with column
  lines, including the entrance door against x=8.
- cafe: columns in seating and kitchen; entrance door centred
  on the x=5 column line; 5 opening conflicts.
- office: both interior columns in the open office (arguably
  fine there — named so it is a decision, not an accident);
  2 opening conflicts.
- office2: intrusions on both floors (open office, meeting,
  pantry_2, open_office_2); 6 opening conflicts.

The openings generator centres windows in room segments, not in
bays; that mismatch is now measured (counts pinned in tests)
instead of invisible. Increment 18 made the generator
rhythm-aware (opt-in `structure_params`, daylight > clearance >
desired area; conflicts house 5→3, cafe 5→4, office 2→2,
office2 6→6, remainder named `opening_bay_rhythm_unmet` — see
[openings.md](openings.md)). A solver that aligns partitions
to the grid remains the deeper follow-up.

## Wiring

- `python3 -m parti house --structure` generates openings on
  the bay rhythm, then prints grid, spans, the named bay
  trade-offs, and every remaining finding.
- `schemas/structure-params.schema.json` is generated from the
  dataclass (`scripts/export_schemas.py`, drift-guarded) — the
  ninth cross-end schema.

## Honest limits

Rectangular footprint, regular grid only (no offset/transfer
columns, no shear walls/cores as structure, stair core not
credited as bracing). Column size is a coordination square, not
a sized member. The solver does not yet move rooms to avoid
columns or align partitions to bays; this layer reports the
disagreement. (Multi-box massing landed in increment 16,
CompiledGeometry in 17, bay-rhythm openings in 18; next in
queue: UE spike S0.)

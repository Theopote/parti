# BuildingPlan IR specification (v0)

The intermediate representation between intent and geometry. Implemented
in `parti/ir.py`; this document is the contract the UE plugin and the LLM
translator both code against.

## Design rules

1. **Strong types, closed vocabularies.** Room uses, roof forms, styles
   are enums. Unknown fields are rejected with an error, never kept
   silently (the FormaCraft loose-envelope lesson).
2. **Units and axes.** Metres everywhere in the IR (UE backend converts
   to cm). x east, y north, origin at the site's south-west corner,
   floor 0 is ground.
3. **Stable identity.** Every element has an `id` that survives
   regeneration and a `source` tag: `llm`, `user`, or `rule`.
4. **Degradation speaks.** Unmet requirements are `Degradation` entries
   on the plan; inexpressible intent is a `capability_gaps` entry on the
   document. Neither may be dropped to make output look clean.
5. **Hand-edit locking.** `locked=True` elements (set when the user edits
   by hand) are constraints for the solver, not suggestions. If a locked
   element makes the program unsatisfiable, the solver reports it; it
   never moves the element quietly.

## The five layers

### 1. Program — what the building must do
`Program { building_type, site, rooms[], corridor_width_m }`
- `Site { width_m, depth_m, entrance_edge, max_floors, floor_height_m }`
- `RoomProgram { id, use: RoomUse, target_area_m2, min_width_m,
  needs_daylight, adjacent_to[], source, locked }`
- `adjacent_to` is a wish list with receipts: each entry is either
  satisfied (shared wall) or reported as `adjacency_missed`.

### 2. Plan — where rooms are
`FloorPlan { rooms: PlacedRoom[], site, degradations[] }`
- `PlacedRoom { id, use, x, y, w, d, floor, source, locked }`
  (axis-aligned rectangles in v0; polygons are a later, explicit step).

### 3. Massing — the volume
`Massing { footprint_w_m, footprint_d_m, floors, floor_height_m, roof }`
- `roof ∈ {flat, gable, hip}` in v0.

### 4. Facade — openings discipline
`Facade { window_ratio_target, entrance_edge, style }`
- Style is a constrained vocabulary that grows by review, not free text.

### 5. Material — palette
`MaterialPalette { wall, roof, floor, accent }` — named palette entries,
resolved to UE materials by the backend; the IR never carries asset paths.

## Candidates and comparison

A generation run produces 2–3 `BuildingPlan` documents differing in
`candidate_index` (and `seed`), sharing the same `Program`. Comparison
uses the evaluation receipt (mean area error, adjacency satisfied,
degradation list) — candidates are never ranked by a single blended
score that could hide a degradation.

## Evaluation receipt (v0, implemented in `parti/solver.py`)

Checks: area shortfall (<85% of target), min-width violation, daylight
(room touches an external wall), requested adjacency, entrance
reachability through shared-wall door graph, site overflow. Each failure
is a `Degradation { kind, element_id, detail }` shown to the user.

## Explicitly not in v0

Wall thickness and construction layers, door/window placement, stairs and
multi-floor plans, non-rectangular sites/rooms, structure, services,
code compliance. Each enters the IR as typed fields with evaluation
checks, or not at all.

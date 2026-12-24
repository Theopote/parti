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
`Program { building_type, site, rooms[], corridor_width_m, stair_core? }`
- `Site { width_m, depth_m, entrance_edge, max_floors, floor_height_m }`
- `RoomProgram { id, use: RoomUse, target_area_m2, min_width_m,
  needs_daylight, adjacent_to[], source, locked, floor }` — `floor`
  (default 0) is the storey the room belongs to; a room at or above
  `site.max_floors` is a validation error, not a silent clamp.
- `adjacent_to` is a wish list with receipts: each entry is either
  satisfied (shared wall) or reported as `adjacency_missed`. Adjacency
  is same-floor only: a cross-floor wish is a validation error (a
  shared wall cannot span storeys), and footprint overlap in plan
  projection never counts as touching.
- Room uses include `pantry` (tea point people gather at — distinct
  from `utility` plant/storage) and `stair` (solver-placed core).
- `StairCore { width_m, depth_m, anchor }` (default 2.4 x 5.4 m, a
  dog-leg stair footprint, `anchor` east|west): the solver reserves a
  full-depth strip of `width_m` along the anchor edge on every floor;
  the stair sits at the strip's north end with identical x/y/w/d on
  every floor and the rest of the strip is the landing (`landing_N`).
  Rooms are sliced in the remaining rectangle, so they cannot overlap
  the core. A multi-floor program without a `stair_core` gets the
  default core **and** a `stair_core_defaulted` degradation saying so;
  specifying the core explicitly is how the user acknowledges it. An
  occupied storey range with an empty intermediate floor places
  core + landing + open plate there and reports `empty_floor`.

### 2. Plan — where rooms are
`FloorPlan { rooms: PlacedRoom[], site, degradations[] }` — one
document holds every storey; `plan.floors` / `plan.rooms_on_floor(f)`
split it back up.
- `PlacedRoom { id, use, x, y, w, d, floor, source, locked }`
  (axis-aligned rectangles in v0; polygons are a later, explicit step).
  Solver-placed circulation: `corridor` (single floor) /
  `corridor_N`, `stair_N`, `landing_N` per floor N.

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
reachability through shared-wall door graph (stair cores are the
vertical links between storeys), site overflow, same-floor room
overlap, program room placed on its own floor and within
`max_floors` (`floor_mismatch` / `floor_overflow`), stair core present
on every storey (`stair_missing`) and vertically aligned
(`core_misaligned`), and every room able to reach its floor's stair
(`stair_unreachable`). Each failure is a
`Degradation { kind, element_id, detail }` shown to the user. The
solver guarantees core alignment and non-overlap by construction; the
checks exist so hand-edited or locked plans cannot fake them.

## Explicitly not in v0

Wall thickness and construction layers, door/window placement, a
modelled stair (the core is a footprint reservation: no flights,
landings geometry, headroom or fire-escape rules), cores anchored
north/south or mid-plan, non-rectangular sites/rooms, structure,
services, code compliance. Each enters the IR as typed fields with
evaluation checks, or not at all.

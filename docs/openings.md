# Openings layer v0 — doors and windows

Implemented in `parti/openings.py`, self-contained: it reads the IR
(`Program` / `FloorPlan` / `Facade`) and returns openings plus
degradation receipts. It does not change `solver.evaluate`; the finer
daylight check lives here.

## Why this layer exists

Solver v1 judged daylight by "room touches an external wall". That is
necessary but not sufficient — a 0.9 m slit on a 30 m2 living room
touches a wall and still leaves the room dark. The openings layer
places actual windows and a door, then judges daylight by glazed area.

## Data model

`Opening { id, kind: window|door, edge: north|south|east|west,
offset_m, width_m, height_m, sill_m, room_id, floor, source }`

- `offset_m` is measured along the wall from the site's south-west
  origin: x of the west jamb on north/south walls, y of the south jamb
  on east/west walls (same axes as the IR).
- `Opening.validate(floor_height_m, wall_length_m)` checks positive
  sizes, `sill + height <= floor height`, door sill = 0, and the
  opening ending within the wall. Belonging to the room's own wall
  segment is an evaluation check (it needs the plan).

## Generation rules (`generate_openings`)

Accepts `(program, plan)` or a `BuildingPlan`; deterministic; door
first, then rooms in program order. Every shortfall is a named
`Degradation` in the result — nothing is dropped silently.

1. **Entrance door** on the site entrance edge (the site edge is
   authoritative because the solver laid the corridor out from it; a
   disagreeing `Facade.entrance_edge` is reported as
   `entrance_edge_mismatch`, not obeyed and not ignored). Room
   preference: entry room, then corridor — with the door aligned to
   the entry room's projection onto the wall, so you enter facing it —
   then a public room (living / cafe seating / office), then any room
   on the edge. Default 1.2 m wide (allowed 1.0–1.5), 2.1 m high. A
   segment too short for the minimum door, or forcing a narrower
   door, is reported (`entrance_door_segment_too_short` /
   `entrance_door_narrowed`).
2. **Windows for daylight rooms** on the room's primary facade: the
   longest orientation-weighted exterior segment. Required glazed
   area = floor area × daylight threshold (default 1/7, see below);
   desired area = required × orientation factor (south 1.30, east /
   west 1.15, north 1.00 — south gets more glass, north less, but the
   factor only scales *above* the minimum, so a north room is never
   knowingly sized below the daylight threshold). Window widths come
   from modules 0.9 / 1.5 / 1.8 m, sill 0.9 m, height 1.5 m; the
   chosen combination is the smallest total width that reaches the
   desired width (then fewest windows), or the widest that fits.
   Placement keeps a 0.3 m pier at segment ends, 0.45 m between
   windows, and 0.3 m beside the entrance door; windows distribute
   across both sides of a door sharing the wall (cafe storefront).
3. **No-daylight rooms get no window** by default. The one opt-in:
   `OpeningParams(bathroom_high_window=True)` gives bathroom/WC rooms
   a single 0.6 × 0.6 m window at sill 1.8 m (privacy + ventilation).
   Off by default so "needs_daylight=False" means what it says.
4. **Failure speaks**: a daylight room touching no external wall
   (`no_exterior_wall_for_window`), a segment too short for the
   smallest module (`window_segment_too_short`), and a wall that
   cannot fit enough glass for the daylight minimum
   (`window_area_below_daylight_minimum`) each produce a degradation
   with the numbers, instead of a quietly dark room.

All numbers above are `OpeningParams` fields — rules of thumb stated
in one place so they can be argued with, not constants buried in code.

## Bay rhythm (increment 18)

`generate_openings(..., structure_params=StructureParams())` lays
openings out inside the structural bays: each column line on a
wall, expanded by half the column plus
`min_opening_clearance_m`, becomes a keep-out interval at
generation time — repairing the increment-15
`opening_column_conflict` findings instead of only reporting
them. Opt-in: without `structure_params` behaviour is exactly
v0 and `result.opening_column_conflicts is None` (not checked,
never a fake 0); with it, the count is the openings still in
conflict, each named.

Priority is explicit and tested: **daylight minimum (when
achievable at all) > bay clearance > desired glazed area**.

- A room that can meet daylight inside its bays gets the
  bay-clean placement; if that trades away desired width it
  carries `window_area_reduced_for_bay_rhythm` with both widths.
- A room whose segment geometry makes daylight + clearance
  jointly impossible keeps its daylight (or its smallest
  shortfall) and carries `opening_bay_rhythm_unmet` naming the
  column lines — the repair is then a grid or partition move,
  which this layer does not make silently.
- The entrance door is scored jointly with the windows: the
  centred placement and the nearest bay-clean placements each
  run a full generation pass, scored by daylight shortfall,
  then remaining conflicts, then glazed area, then door
  displacement. Moving the door therefore never silently
  starves a room (cafe: every bay-clean door costs the seating
  its daylight minimum, so the centred door stays, named;
  house: the door slides to end exactly at the keep-out
  boundary; office2: the bay-clean door also frees the
  reception segment, which gains its first window).

Measured on the worked examples (seed 0, default params):
conflicts house 5→3, cafe 5→4, office 2→2, office2 6→6, with
no daylight regression anywhere (satisfied rooms stay
satisfied; total shortfall never grows). The remaining
conflicts are segment-geometry facts, not placement laziness:
e.g. the house living segment (west 1.20–5.76 m, column line
at y=5) cannot fit its daylight width clear of the line.
Honest limit: the choice is all-or-nothing per room (bay-clean
placement vs plain placement); a mixed placement that cleans
some windows and sacrifices one is not searched yet, and
corner rooms still get one primary facade, so a secondary
segment cannot rescue a bay-starved primary. Both are named
follow-ups, after UE spike S0 in the queue. (This increment
also fixed a latent `_place_widths` bug: empty usable
intervals were treated as interchangeable regardless of
length, which bay keep-outs exposed by splitting segments
into unequal intervals.)

## Evaluation (`evaluate_openings`)

Re-checks any opening set (generated or hand-edited):

- per room: window count/area, **window/floor ratio**, **window/wall
  ratio** (against that room's exterior wall area; `None` — undefined,
  not zero — for interior rooms), and the refined daylight verdict:
  satisfied only with at least one window *and* window/floor ratio at
  or above the threshold. Rooms not requiring daylight report
  `daylight_satisfied=None` (not applicable, not a free pass).
- building **window/wall ratio** (window area only, doors excluded,
  over gross perimeter wall area) vs `Facade.window_ratio_target`,
  with signed deviation; beyond the tolerance (default 0.05 absolute)
  it is a `facade_window_ratio_deviation` degradation. Generation
  does not inflate windows to chase the facade target — if the target
  is unreachable at sane window sizes, the receipt says so.
- structural faults: `invalid_opening`, `opening_overlap` (same wall,
  same floor), `opening_outside_room_segment`,
  `opening_unknown_room`, `entrance_door_missing`,
  `entrance_door_wrong_edge`.

**The 1/7 threshold is an experience value** (a common rule of thumb
for habitable-room window area), configurable via
`daylight_min_window_floor_ratio`. It is not a building-code citation
and this layer makes no code-compliance claim.

## Presentation (`render_elevation`)

ASCII elevation of one facade viewed from outside (`W` window, `D`
door), with a legend of room / offset / size per opening. Left-to-right
follows the outside view: south elevation has west on the left, north
elevation east on the left, east elevation north on the right, west
elevation north on the left.

## Worked example (house, seed 0)

7 windows + 1 door, zero generation degradations; every daylight room
meets the 1/7 minimum (window/floor 0.157–0.219). Building
window/wall ratio is 0.126 against the default facade target 0.25 —
reported as a deviation of −0.124. That gap is real: at 1.5 m window
height, 25% of gross wall area would need roughly half the perimeter
glazed, including the corridor/entry/bath walls that this layer
deliberately leaves blank. Either the target, the window height, or
the blank-wall rule has to move; the receipt forces that decision
instead of papering over it.

## Explicitly not in v0

Corner rooms get windows on one primary facade only (no wrap-around
corner glass); no interior doors; no shading, glazing transmittance,
view, or privacy analysis; no operable/fixed distinction; single
floor geometry (the `floor` field exists, multi-floor plans do not
yet); no structural lintel/pier verification beyond the pier margins;
no code compliance. Each enters as typed fields with evaluation
checks, or not at all.

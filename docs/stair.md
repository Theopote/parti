# Stair flights v0 (increment 20)

`parti/stair.py` plans the dog-leg stair inside a placed stair
core; `parti/compiled.py` emits it. Until this increment the core
was a footprint reservation and the flight a named capability gap
in every compiled document — a two-storey building whose compiled
geometry had no way up.

## Layout convention

Flights run along the core's longer axis, entry at the low end
(south for the solver's cores: core at the north end, landing
strip south of it). Flight 1 takes the first half across the core
(west half), rises away from the entry to a half landing at the
far end; flight 2 returns on the second half and arrives flush
with the entry edge one storey up. The convention is stated, not
inferred from doors: if the doors say entry should be the other
half, the door check names the mismatch and the architect flips
the convention — the planner does not silently flip per project.

## Sizing (StairParams, all stated)

- Risers: smallest count keeping riser ≤ 0.175 m, split as
  evenly as possible; an odd count makes the landing L-shaped
  (one half a tread deeper) instead of a two-riser step.
- Tread: Blondel `2·riser + tread = 0.63`, clamped to
  [0.25, 0.32] m. A short core tightens the tread toward the
  minimum and names the tightening; below the minimum the flight
  is skipped by name, never steepened past the bounds.
- Flight width below 0.9 m: skipped by name, core not widened.
- Surplus run becomes landing depth (flights anchored at the
  entry edge so arrival is flush with the slab opening). Landing
  deeper than 1.5× flight width is reported as core surplus —
  reserved footprint is program area someone pays for.
- Steps/landing are 0.15 m tread slabs, so identical flights
  stack with headroom `floor_height − 0.15`; below the stated
  2.0 m minimum that is named.

## Compiled emission

- `stair_step` / `stair_landing` boxes (slab material slot),
  semantic ids `stair:<core>:f<floor>:flight<1|2|0>:<index>`.
- The slab above a flight is decomposed around the core
  footprint: the well is real geometry (`slab_opening_area_m2`
  in metrics), not a stair poking through a floor. No flight
  (doesn't fit, misaligned cores, core with no storey pair) →
  slab stays solid and the reason is named.
- Doors serving the core are checked against the entry/arrival
  flight spans (`check_stair_doors`): a lower door must land in
  the flight-1 span on the entry edge, an upper door in the
  flight-2 span; side doors open over the flight/well. The door
  layer owns placement; this layer refuses silence.

## Worked example findings (office2, 2.4 × 5.4 m core, 3.0 m)

18 risers of 0.167 m, tread 0.297 m, 16 treads + landing, well
12.96 m². Three honest findings, all named in the receipt:

- Half landing 3.03 m deep: the default 5.4 m core run is about
  1.83 m deeper than this stair needs at a comfort tread.
  Shrinking the default core (or giving the surplus to the
  landing strip rooms) is an architect call, recorded here.
- Entry and arrival doors are centred on the core's south wall
  by the door layer — exactly on the boundary between the two
  flights, straddling both. Doors into a stair core should align
  to a flight, not the core centre.
- The upper open-office door opens from the west wall over
  flight 1 mid-height. The door layer's circulation preference
  does not know the core's inside is a well.

## Guard v0 (increment 33)

`plan_stair_guard` plans the inner-edge handrail and balusters
for both flights — the edge where the drop to the neighbouring
flight grows toward the entry end, so flight 2's rail is also
the well guard at arrival. Stated parameters (`StairParams`):
rail top 0.9 m above each tread top, 0.05 m square rail section
flush against the inner edge (each flight's rail in its own
half, at its own height), 0.04 m square balusters counted so
every clear gap stays ≤ 0.10 m. If the rail leaves clear width
below the stated 0.9 m flight minimum, that is named and the
guard is planned anyway. Compiled as `stair_handrail` /
`stair_baluster` boxes (trim slot), counted in
`stair_guard_segment_count`. Worked example (office2): 16 rail
segments + 32 balusters.

## Honest limits (named wherever a flight compiles)

Stringer, wall-side handrail and under-stair use are not
modelled (`compiled:stair_detail`); the inner rail is stepped
per tread (axis-aligned boxes), not sloped, and the landing —
full core width, one-riser edge drop — carries no guard. No
winders, no straight/L/U variants — dog-leg in a rectangular
core only. Nothing here has run inside Unreal Engine; whether
tread slabs want collision proxies is an S0 question like the
rest of the compiled document.

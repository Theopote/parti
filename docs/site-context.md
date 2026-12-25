# SiteContext IR v0 (increment 14)

Typed site facts and the plot/footprint split. Until now `ir.Site`
conflated plot and footprint: the solver tiles the whole rectangle,
coverage was 1.0 by construction, and there was nowhere to state a
setback, a street edge, or where true north is. Massing v0 named
that as its honest limit; this layer is the fix's first half —
facts and evaluation. The solver still tiles a rectangle and does
not shrink to setbacks or rotate to north; when the footprint does
not fit the envelope, the receipt says so instead of geometry
quietly moving.

## Types (`parti/site.py`)

- `Setbacks(south, north, east, west)` — metres from each plot
  edge. Zero is a stated fact (build to the line), not a missing
  value. Negative or non-finite values are rejected by name.
- `SiteContext(plot_width_m, plot_depth_m, setbacks, street_edges,
  north_offset_deg, preferred_main_orientation, max_coverage)` —
  the plot is what you own; the footprint is what the solver tiles
  (`ir.Site`); the buildable envelope is where the footprint may
  sit. Three different numbers, kept apart.
  - `street_edges`: edges facing a street (a corner plot has two).
    Empty, duplicated or unknown edges are rejected — a landlocked
    plot is a fact to state, not an empty tuple to guess at.
  - `north_offset_deg`: plot-north rotated clockwise from true
    north, `(-180, 180]`. Out-of-range values are rejected, not
    silently normalised.
  - `preferred_main_orientation`: an 8-wind compass label or
    `None`. Opt-in, because which orientation is good is a
    climate/hemisphere call; Parti ships no "south is good"
    default (the first user is near the equator).
  - `max_coverage`: opt-in limit, same no-invented-zoning rule as
    massing limits.
- `buildable_envelope(ctx)` → rect in plot coordinates. Setbacks
  that consume the plot yield a non-positive rect; evaluation
  names it (`buildable_envelope_empty`) instead of clamping.
- `compass_of_edge(edge, north_offset_deg)` — the compass point an
  edge's outward normal faces, bucketed to 8 winds.

## Evaluation (`evaluate_site`)

Pure, like massing/openings: reads program + solved plan + context,
returns metrics and `Degradation` receipts, moves nothing.

Metrics: plot/envelope/footprint areas, coverage
(footprint / plot), open area, street frontage (plot and
footprint), main-room frontage per edge and per compass point
(living / cafe seating / office exterior wall, all floors),
preferred-orientation frontage share (`None` when not asked or
when main rooms have no exterior wall at all — never a fake 0.0),
entrance-on-street.

Named findings: `site_context_defaulted` (no context supplied:
plot == footprint, zero setbacks, street == entrance edge,
coverage 1.0 by construction, not measured),
`buildable_envelope_empty`, `footprint_exceeds_envelope`,
`coverage_exceeded`, `entrance_not_on_street`,
`entrance_room_off_street` (entry room reaches neither the
entrance edge nor a corridor on it — corridor-mediated arrival is
a working sequence, not a miss; programs with no entry room, e.g.
cafe seating, are not judged here, the openings layer owns the
door), `main_room_frontage_missed`.

Worked-example facts this surfaces: the house's living room gets
west frontage only under solver v1, so a stated south preference
is reported missed with the actual compass split; the cafe's
seating wraps three edges.

## Wiring

- `derive_massing(..., site_context=ctx)` uses plot area as the
  coverage denominator. Without a context the v0 identity holds
  and the coverage-limit receipt says why. Envelope findings are
  not duplicated into massing.
- `schemas/site-context.schema.json` is generated from the
  dataclass (`scripts/export_schemas.py`, drift-guarded by tests)
  — the eighth cross-end schema.

## Honest limits

Rectangular plot only. Footprint assumed at the envelope's
south-west offset; no footprint placement choice, no L-shape, no
rotation of the plan to true north. No neighbours, slope,
easements or view corridors. Frontage is wall length, not a
daylight simulation. Next in queue: structure layer v0 (column
grid overlay, span/cantilever checks), then multi-box massing,
then UE spike S0.

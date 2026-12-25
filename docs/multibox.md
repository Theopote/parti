# Multi-box massing v0 (increment 16)

`parti/multibox.py` states a building volume as axis-aligned solid
boxes minus axis-aligned voids — the three moves massing v0's single
box could not express:

- **Setback / podium-tower** — an upper box inset from the one below;
  the exposed ring is measured as `terrace_area_m2`.
  `podium_tower_boxes(w, d, podium_floors, total_floors, inset_m=…,
  insets_m={edge: …})` builds the pair; negative insets are refused
  (that is a cantilever — state it as an explicit `BoxSpec`).
- **Cantilever** — an upper box shifted past the mass below. Per box:
  `support_ratio` and `unsupported_area_m2`; the exposed underside is
  `soffit_area_m2`. A stated cantilever is a design move, not a
  defect: it becomes a degradation only against an opt-in
  `min_support_ratio` / `footprint_limit_m`. The structure layer's
  back-span ratio check remains the coordination tool.
- **Atrium** — a `VoidSpec` carved through boxes
  (`centered_atrium_void` helper). Removed volume, atrium floor and
  atrium walls are measured; a void roofed over by solid above is
  named `enclosed_void`, never sold as a daylit atrium.

## Exactness

Metrics are exact for rectilinear geometry, not sampled: box/void
edges form a coordinate-compression grid and volume, per-floor
plates and exposed faces are summed over cells. Overlapping solids
count once in the union but are named (`box_overlap`). A single box
reproduces massing v0's numbers exactly (pinned by test). Envelope
excludes ground-contact faces, includes terraces, soffits and
atrium walls/floor. `volume_vs_bbox` / `envelope_vs_bbox` compare
against the flat-roof bounding box, so a setback's volume shed vs
envelope cost reads directly (office2 podium/tower demo: volume
0.78 of bbox, envelope 0.92).

## Degradations (they speak)

`box_overlap`, `footprint_overflow` (opt-in limit),
`support_below_minimum` (opt-in), `floating_box` (zero support —
disconnected, not a cantilever), `disconnected_mass` (solid that
never reaches the ground through face-connected mass),
`void_no_effect`, `enclosed_void`, `empty_massing`.

## Honest limits

- Axis-aligned boxes, flat tops, uniform floor height; no pitched
  roof composed over a multi-box stack yet; wall thickness ignored.
- This layer **evaluates a stated stack; it does not reshape solved
  rooms, slabs or skeleton segments to fit the boxes.** The
  `sculpt_slab_massing` agent tool therefore stays a named
  capability gap, and the structure/style/skeleton cantilever gaps
  now say exactly that instead of "single box".
- Form factor is a geometry proxy, not an energy simulation. No
  structural claim follows from a support ratio.

## Try it

```bash
python3 -m parti office2 --multibox
```

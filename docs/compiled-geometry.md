# CompiledGeometry v0 (increment 17)

`parti/compiled.py` is the middle step of the thin-compiler chain
(docs/external-review-evaluation.md, docs/decisions.md 2026-12-25):

```
intent -> Program + Style DNA
       -> BuildingPlan IR + Semantic Skeleton   (semantic, Python)
       -> Python deterministic compile          (this module)
       -> CompiledGeometry document             (absolute geometry)
       -> UE PartiCore thin compiler            (executes only)
```

Until now the document was "待建" — the UE skeleton drafts had no
defined input, which is exactly how rule logic creeps back into
C++. Now the input is defined, generated and schema-pinned
(`schemas/compiled-geometry.schema.json`, drift-guarded like the
other schemas), and the S0 spike can verify the consumer against a
real document instead of a guess.

## The document

- `frame: "ue_cm:x_east,y_south,z_up"`, `units: "cm"`,
  `schema_version` — stated in the document, never guessed by the
  consumer. Vertices are converted once, in Python, through the
  single conversion point `geometry.to_ue_cm`; the UE side
  converts nothing.
- `vertices_cm`: deduplicated absolute vertices.
- `faces`: polygons (quads; roof/gable triangles) over vertex
  indices, each with `kind` (`exterior_wall | partition | slab |
  roof | gable | glazing | door_leaf`), `semantic_id` (the IR
  element it came from: `wall:south:f0`, an opening id,
  `partition:v3.60:f0:0.00-4.20`, `slab:f1`, `roof:south`) and
  `material_slot` from the one table in `parti/compile.py`
  (0 slab, 1 primary_wall, 2 glass, 3 roof_surface, 4 trim).
  Semantic ids are what selection, weathering and the compile
  receipt key on — geometry without provenance is not shipped.
- Face rings are reversed after the y-flip conversion so the
  right-hand-rule normal stays outward in document coordinates
  (pinned by test on the slab). **Unverified against UE:** whether
  DynamicMesh's triangulator wants exactly this winding is an S0
  check. If S0 flips it, the flip happens in this module, once —
  not per-builder in C++.
- `metrics`: vertex/face counts, counts by kind, slots used,
  bounding box (cm), exterior-wall gross/net/opening-cut areas,
  unioned partition length, compiled roof area.
- `degradations` + `receipt`: every gap below, named, and a
  `CompileReceipt` (generation, element counts, bound slots,
  `data_source: "inline"`) satisfying the increment-11 contract.

## Compilation rules (all in Python)

- Exterior walls: boxes of `wall_thickness_m` (default 0.2 m)
  centred on the footprint edge, decomposed around openings into
  piers / sill panels / headers. Net wall area + opening area =
  gross wall area exactly (test-pinned against an independent
  perimeter computation and the openings' own areas).
- Openings that do not fit their wall, or overlap a neighbour, are
  named in `degradations` and skipped — never clamped or nudged
  into place. Windows compile to a glazing box (glass slot);
  entrance doors to a door-leaf box (trim slot) the consumer may
  hide or animate. The void is the gap in the wall decomposition.
- Interior partitions derive from placed-room edges, unioned per
  line: two rooms sharing a wall compile one partition, not two
  coincident ones (test-pinned: each partition semantic id owns
  exactly its 6 box faces). Since increment 19 they are cut
  around interior doorways (piers + header, area conservation
  test-pinned, `interior_door_leaf` boxes) — see
  [interior-doors.md](interior-doors.md).
- One slab box per storey, top at floor level. Flat roof is a slab
  with its top at the eaves line; gable/hip are sloped facets plus
  gable triangles. Rise and ridge direction follow
  `parti.massing` exactly — compiled roof area and ridge height
  agree with the massing layer for all three forms on both worked
  examples (test-pinned). One convention, two computations, no
  drift.
- Deterministic: same plan + openings + params → byte-identical
  `to_dict()` (test-pinned), JSON-serialisable as-is.

Worked example (house, gable, increment 19): 458 vertices, 412
faces; exterior wall gross 132.0 m² = net 112.8 + opening cuts
19.2; partitions 48.3 m with 8 interior doors (cut 15.1 m²);
roof 138.6 m²; bbox cm [-10, -1010, -20]..[1210, 10, 589].

## Consumer validation (increment 21, S0/S1 preparation)

`validate_compiled_document(doc)` in `parti/compiled.py` is the
check the UE PartiCore side runs on receipt, written in Python
first so S0/S1 implements against a tested contract instead of
prose. Input is the plain dict as received over JSON; output is a
list of named `invalid_document` degradations (empty = clean).
It verifies, without clamping, dropping or defaulting anything:

- `schema_version`, `frame` (`ue_cm:x_east,y_south,z_up`) and
  `units` (`cm`) exactly — a different frame converted anyway
  would mirror the building silently;
- vertices are three finite numbers each and deduplicated;
- every face has a known kind (`COMPILED_FACE_KINDS`), a non-empty
  `semantic_id`, a `material_slot` from the one slot table, at
  least 3 in-range distinct indices, and non-degenerate area
  (Newell);
- `metrics` recounts to the same vertex/face counts, element
  counts, slots used and bounding box — the consumer cross-checks
  what it received instead of trusting the header;
- `degradations` and `receipt` are present: a compile that cannot
  state its shortfalls or provenance must not render as clean.

It deliberately does **not** re-derive design rules (openings,
roof, style): Python stays the single source, the consumer only
checks the document is internally what it claims to be. The four
worked examples validate clean after a JSON round-trip
(`tests/test_compiled_document.py`, 16 tests); each defect class
above is pinned by a mutation test named at its exact location.

## Golden corpus (increment 22, S0/S1 prep)

`examples/compiled/{house,cafe,office,office2}.json` are the four
worked examples compiled at the default seed and committed
byte-stable, with `manifest.json` recording each file's sha256,
byte size, vertex/face/element counts and degradation count.
Generated by `scripts/export_golden.py` from `parti/golden.py`,
drift-guarded by `tests/test_golden.py` (committed bytes equal
generator output, no stale files, every document validates clean,
manifest hashes/counts recount, stair and interior-door kinds
actually present). This is the fixed input set the UE consumer is
written and regression-tested against at S0/S1; a diff here means
compiler output moved, deliberately. Coverage is the four examples
at seed 0 only — not evidence about other programs or seeds.

## Reference consumer assembly (increment 23, S0/S1 prep)

`parti/consumer.py` pins what the consumer *builds*, after
increment 21 pinned what it checks and increment 22 froze its
input. `assemble_compiled_document(doc)` is mechanical only:
validate first (an invalid document is refused whole — no partial
mesh exists to render as if complete), fan-triangulate each face
from vertex 0 preserving authored winding, carry
kind/semantic_id/material_slot onto every triangle, compute unit
normals (right-hand rule) and areas, and group triangles by
material slot (the draw groups materials bind to) and by kind,
counts and areas partitioning the whole.

Named instead of hidden: a non-planar face (vertex deviation from
the Newell plane over 0.01 cm — the golden corpus is exactly
planar, deviation 0), a degenerate fan triangle (collinear triple,
skipped because it has no normal), and a fan triangle whose
normal opposes the face Newell normal (concave/self-intersecting
ring, where fan-from-vertex-0 is unsound). The golden manifest
now records each document's assembly summary (house 828
triangles / 1116.6 m2, cafe 732, office 720, office2 1620), so
S1 proves its mesh matches expected output, not just that it
accepted the input. Triangle area conserves independent Newell
polygon area on all four examples (test-pinned).

Limits: no vertex welding beyond the document's deduplication,
no UVs, smoothing groups, tangents or collision — UE-side
derivations S0/S1 decides, named absent here. Whether UE's
triangulator wants this winding remains the open S0 check; if it
flips, the flip happens once in `parti/compiled.py`.

## Reference OBJ export (increments 24+27, S0/S1 prep)

`parti/obj_export.py` makes increment 23's reference mesh
inspectable before Unreal exists on the authoring machine:
`export_compiled_document_obj(doc)` writes the assembled mesh as
Wavefront OBJ, so the exact geometry S1 must reproduce can be
opened in Blender or any OBJ viewer and looked at, and S1 can
diff its import against a file instead of prose. A refused
document exports nothing (empty text, findings by name);
assembly degradations are carried into the result and counted in
the OBJ header. Triangles are grouped by material slot
(`g`/`usemtl`, the draw groups materials bind to), each face
preceded by a provenance comment (face index, kind, semantic
id), flat per-triangle normals, and since increment 27 the
reference UVs of increment 26 written as `vt` with faces
`f v/vt/vn` — material binding is inspectable in the same file
instead of named absent. UVs stay world metres (outside 0..1,
sometimes negative; tiling wrap is the consumer's stated job,
per-face normalisation would destroy the texel-density
contract), distinct `vt` entries deduplicated in first-use
order (house 751, cafe 631, office 653, office2 1461) and
counted in the header beside the split-vertex cost; UV
degradations (distortion, degenerate) are carried and counted
like assembly degradations, and signed UV area is written as
derived — no silent v-flip at the file boundary. Tests parse
the OBJ back and pin the UV triples multiset-equal to the
derivation, UV area conserved, signed area uniformly negative
on the golden corpus, and the gable roof's distortion named in
the header.

Coordinate conversion is stated in the header because OBJ
carries neither frame nor units: document
`ue_cm:x_east,y_south,z_up` (left-handed, cm) maps by the proper
rotation `obj = (x, z, -y) / 100` to `obj_m:x_east,y_up,z_north`
(right-handed, metres). Determinant +1, so authored winding and
outward normals survive — test-pinned by parsing the OBJ back
and checking every face's geometric normal against its written
`vn` on all four golden documents, plus area/group/bbox
conservation against the assembly. All document vertices are
emitted in document order; unreferenced ones are counted in the
header, not quietly renumbered away.

Limits, named in the header: no material
library (`.mtl` not invented; `usemtl` only names the slot), no
tangents, smoothing groups or collision. This is the inspectable form of
the expected-output contract, not evidence the UE side works.

## Consumer topology audit (increment 25, S0/S1 prep)

`parti/topology.py` pins what S1 must not assume about increment
23's reference mesh when handing it to a UE DynamicMesh: the
compiled building is a collection of closed box components that
touch and overlap at interfaces, not one manifold solid.
`audit_compiled_document(doc)` counts, over the reference
assembly, edge incidence (open / manifold / non-manifold, with
maximum incidence), orientation consistency of manifold edges,
coincident triangle pairs split same-winding vs
opposite-winding, edge-connected components, unreferenced
vertices, and V-E+T as a recountable number (not a genus claim).
A refused document audits nothing; assembly degradations are
carried through; findings are named Degradations, aggregated
where per-item naming would flood. Nothing is repaired, welded,
culled or reoriented — whether S1 splits components, drops
internal caps, or feeds DynamicMesh as-is is the S0/S1 decision
this audit informs.

Measured on the golden corpus: zero open edges and zero
orientation-inconsistent manifold edges on all four examples;
non-manifold edges house 46, cafe 44, office 40, office2 102
(max incidence 4, office2 also 2 edges at incidence 6);
components 30 / 25 / 26 / 61. Office2 additionally has 6
coincident opposite-winding triangle pairs — the f1 east-wall
and partition box caps sitting exactly on the f0 caps at the
floor interface — named by provenance in the audit (coincident
opposite faces are a z-fighting risk where exposed and dead
geometry where not). The golden manifest now records each
document's topology summary, and `--compiled` prints the audit
with its findings. A consumer written against a
single-manifold assumption would fail or silently repair on
this input; that assumption is now counted false in advance.

## Reference UV derivation (increment 26, S0/S1 prep)

`parti/uv.py` closes the absence increments 23-25 kept naming:
materials cannot bind without UVs, so the derivation S1
implements is pinned in Python first. World-scale box projection
over the reference assembly: each triangle projects along its
dominant normal axis, UVs are world metres (a 1 m tile is 1 m on
the building, texel density uniform by construction), u runs
screen-right and v screen-up viewed from outside (walls keep
v = +z, tops take v = north), so texture text reads correctly
from outside. The six-plane table in the module is the whole
convention.

Measured on the golden corpus: every triangle is axis-aligned
(flat roofs), so UV area equals mesh area exactly on all four
examples (house 1116.6 m2), projection planes balance evenly
(138 per plane on house — closed boxes), and every signed UV
area is negative: with the geometric convention in this
left-handed frame, authored winding is uniformly clockwise in UV
space. If UE's tangent derivation wants the opposite, negate v
here, once — an S0 check, named like the winding flip, not
assumed. Per-corner UVs force vertex splits, counted in the
summary and the golden manifest (house 1466 split vertices from
460 referenced) instead of arriving as an S1 vertex-count
surprise; box-projection seams at element edges are inherent and
not repaired.

Distortion is named, not absorbed: a triangle below the 0.9
dominant-axis floor stretches its texture along the slope. The
gable-roof house measures 4 distorted triangles at factor 0.866
(cos 30, x1.15 stretch, worst face `roof:south` named in the
degradation); whether roofs get their own projection is the
S0/S1 decision this informs. `--compiled` prints the UV summary
with its findings. Smoothing groups remain a named
UE-side gap; increment 27 carried these UVs into the OBJ
export (`vt`, see above) and increment 28 derived the tangent
frame from them (see below).

## Reference tangent derivation (increment 28, S0/S1 prep)

`parti/tangents.py` closes the absence increments 26-27 kept
naming beside the UVs: a normal map cannot shade without a
tangent frame, and handedness is where this left-handed document
frame silently mirrors normal detail if the consumer assumes
instead of recounts. Per assembly triangle, `T_raw = dP/du` and
`B_raw = dP/dv` from positions and the increment-26 UVs; the
stored tangent is `T_raw` orthogonalised against the triangle
normal and normalised (UE's `FVector4` xyz), and handedness
`w = sign(dot(cross(N, T), B_raw))` so the consumer reconstructs
`B = cross(N, T) * w`.

Measured on the golden corpus: `w` is -1 on every triangle of
all four examples — the tangent-frame face of increment 26's
uniformly negative signed UV area. If S0 flips v, `w` flips
with it, here, once; a consumer hard-coding `w = +1` mirrors
every normal map on this corpus. Raw scales are exactly 1.0 and
T/B shear exactly 0 (world-metre UVs, axis-aligned faces), so
the stored unit frame loses nothing there; the full
render-vertex split (vertex+UV+normal+tangent+w) exceeds the
UV-only split by only 6-14 per example (house 1472 vs 1466),
counted in the summary and the golden manifest. Named instead
of hidden: anisotropy where raw scale leaves the exact band
(gable roof `|dP/dv|` 1.155 — the unit frame cannot represent
that UV gradient, normal detail stretches up the slope), shear
beyond 0.01 degrees, degenerate-UV triangles getting
`tangent=None, w=0` rather than an invented fallback, and mixed
handedness if it ever occurs. `--compiled` prints the tangent
summary with its findings. Smoothing groups and collision
remain named UE-side gaps.

## Reference collision-proxy derivation (increment 29, S0/S1 prep)

`parti/collision.py` closes the collision absence increments
23-28 kept naming beside smoothing groups. The obvious shortcut
is measurably wrong: one AABB per edge-connected component
(increment 25) seals every cut opening — house component AABBs
total 90.1 m3 against 84.8 m3 of actual solid, the difference
being exactly the doorways and windows. So collision boxes are
an exact decomposition of the solid volume: winding-number sweep
along +x over coordinate-compression rows (overlapping
wall/slab/partition interfaces union instead of cancelling by
parity), inside intervals merged into maximal pairwise-disjoint
boxes whose volumes sum to the union static solid.

Policy, stated instead of assumed: door leaves are excluded
from static collision and named by count (a static leaf seals
its doorway; leaves are the consumer's dynamic/openable
elements), glazing blocks, and non-axis-aligned faces (sloped
roof facets) plus non-rectangular axis faces (gable triangles)
are excluded by name — the document carries them as single
surfaces, so v0 has no collision above the eaves and a sloped
proxy is an S0 decision. An open solid's unterminated sweep
rows are named and contribute no box. Measured on the golden
corpus: house 71 boxes / 81.59 m3, cafe 65 / 87.39, office 61 /
90.56, office2 180 / 150.77; tests pin doorway centres outside
every box beside a glazing centre inside one, disjointness, and
volume conservation. The golden manifest records the summary;
`--compiled` prints it. Whether UE wants these as
simple-collision boxes on one actor or per-element components
is the S0/S1 decision this informs. Smoothing groups remain a
named UE-side gap.

## Reference lightmap-UV derivation (increment 30, S0/S1 prep)

`parti/lightmap.py` closes the baked-lighting absence beside
smoothing groups: UE lightmaps need a non-overlapping UV1 inside
0..1, which world-metre UV0 deliberately is not. One chart per
document face (triangles keep their relative UV0 layout, seams
exactly at face boundaries; coplanar charts are not merged in
v0), first-fit shelf packing into a square atlas at a stated
target density with stated padding, uniform density shrink —
named, with the achieved density — when the shelves overflow.
Charts never overlap and never leave 0..1 to make the numbers
work. Door leaves (dynamic, as increment 29) and glazing
(translucent) are excluded by named policy and carry `uv1=None`.

Measured on the golden corpus at the stated defaults (1024
atlas, target 32 texels/metre, 2-texel padding): no example
reaches the target in one atlas — house 318 charts at 27.9
texels/metre (utilization 77.5%), cafe 282 at 25.5 (64.9%),
office 276 at 28.1 (83.7%), office2 648 at 21.7 (84.9%). A 2048
atlas reaches 32 on the house. Adding UV1 raises the split-
vertex count again (house 1466 UV0-only to 1656 UV0+UV1). The
golden manifest records the summary; `--compiled` prints it.
Whether the building is one actor/one atlas, per-element
atlases, or merged coplanar charts is the S0/S1 decision these
densities inform; sub-texel charts (none at default density,
named when a lower target creates them) and the excluded-kind
counts are degradations, not silent policy. Smoothing groups
were the remaining named UE-side gap until increment 31.

## Reference smoothing-group derivation (increment 31, S0/S1 prep)

`parti/smoothing.py` closes that gap: which shared edges shade
as one surface and which meet hard. Two faces join a group only
across an exactly shared edge, only when their normals meet
within a stated threshold (default 30 degrees), and only within
one material slot; a non-manifold edge (3+ faces) joins nothing
and is named in aggregate; coplanar faces meeting only at a
T-junction stay separate groups (identical corner normals, so
split vertices, never a shading seam). Corner normals are
corner-angle-weighted inside a group, so a singleton group
reproduces the flat normal exactly.

Measured on the golden corpus: it is entirely hard-edged. Every
manifold edge meets at exactly 90 degrees (house 736, cafe 644,
office 640, office2 1420), groups are all singletons, and the
smoothed split-vertex count equals the flat count (house 1472).
The shortcut this forbids is measured, not asserted: averaging
face normals by vertex position would bend every corner normal
by more than 5 degrees, by up to 90 degrees (107.5 on office2,
where opposite faces at one vertex drag the average past
perpendicular) — a counted hazard degradation in every result.
Sloped roofs are the first real candidates: the gable ridge
normals meet at 60 degrees (twice the pitch), hard at the
default threshold, one smooth edge and 30-degree corner
deviation if S0 raises the threshold to 65 — a stated decision
the derivation makes measurable. The golden manifest records
the summary; `--compiled` prints it.

## Honest limits (named in every result)

- **Door swing / furniture clearance unchecked**, open-plan pairs
  get a standard leaf (increment 19; `compiled:door_swing`).
- **Stair detail is partial**: flights compile as tread/
  landing slabs with the slab above cut around the well
  (increment 20, [stair.md](stair.md)) and, since increment 33,
  an inner-edge handrail + balusters stepped per tread (the
  arrival rail doubles as the well guard). Stringer, wall-side
  handrail and under-stair use remain named gaps, and the rail
  is stepped boxes, not a sloped rail.
- No roof overhang or wall finish layers; faces are the
  structural envelope. Collision proxies derive from those
  faces since increment 29 (above), with door leaves dynamic
  and no proxy above the eaves on sloped roofs. Lightmap UV1
  derives since increment 30, at densities below the stated
  32 texels/metre target in a single 1024 atlas on every
  example — measured, not tuned away. Smoothing groups derive
  since increment 31: the corpus is entirely hard-edged and
  position-averaged normals are a measured hazard, not a
  fallback.
- Rectangular footprint only (the solver's current world);
  multi-box stacks (increment 16) are evaluated, not yet compiled
  — compiling a podium/tower stack is the natural v1 once S0
  proves the consumer.
- Nothing here has run inside Unreal Engine. The document is the
  contract S0 verifies; it is not evidence the UE side works.

## Try it

```bash
python3 -m parti house --roof gable --compiled
python3 -m parti office2 --compiled
```

# Parti — AI architecture for Unreal Engine

> *Parti*: the organising idea of a building — its plan logic before its form.
> Parti generates single buildings and building groups in Unreal Engine from
> a functional program, not from a pile of parameters: you describe how the
> building should work, a deterministic solver lays out the plan, and every
> shortfall is reported instead of hidden.

**Status: prototype core only.** What exists today is the engine-agnostic
heart — a strong-typed BuildingPlan IR, a deterministic floor-plan solver
v1 (constraint-aware slicing: adjacency groups merged before cutting,
daylight rooms ordered to the exterior, minimum width clamped into split
ratios, seeded multi-start search), candidate generation (2-3 genuinely
different layouts per program, compared on separate metrics with no
merged grade), a self-evaluation layer, an LLM translation layer
(BYOK, OpenAI-compatible; strict parser, capability-gap receipt, no
silent fallback — see [docs/llm-translation.md](docs/llm-translation.md)),
multi-floor solving with an aligned stair core (small-office examples,
one and two floors), an openings layer v0 (windows/entrance door by
daylight need and orientation, window-to-floor evaluation, ASCII
elevation — see [docs/openings.md](docs/openings.md)), and a massing
layer v0 (volume derived from the plan: height, GFA, net-to-gross
efficiency, envelope/form factor, flat/gable/hip roof geometry,
unassigned floor area named instead of absorbed — see
[docs/massing.md](docs/massing.md)), a Style DNA layer v1 (six-
dimension parametric law over facade/material/massing/openings,
per-orientation window ratios in generation, full re-tectonizing
loop with before/after evaluation, conflict proposals never silently
applied, honest style blending — see
[docs/style-dna.md](docs/style-dna.md)), a Semantic Skeleton layer
(style-invariant envelope segments with semantic labels/anchors,
daylight priorities, facade hierarchy, dirty-segment hashes), a
geometry-contract layer (2D polygon-with-holes, rhythm window layout
with keep-outs, arch sampling, miter/roof-curve formulas, the single
UE coordinate conversion — see
[docs/ue-compiler-evaluation.md](docs/ue-compiler-evaluation.md)),
an atomic tool registry (12 tools, mandatory reason, strict
boundary validation, receipts — see
[docs/agent-tools.md](docs/agent-tools.md)), a visual-review
contract (semantic auto-cameras, Set-of-Mark anchoring, itemised
critique schema with merged grades rejected by name — see
[docs/visual-review.md](docs/visual-review.md)), and weathering /
selection contracts (vertex-colour writing rules, semantic brush
context, snapshot timeline — see
[docs/weathering-and-ui.md](docs/weathering-and-ui.md)), and
unverified UE plugin skeleton drafts (two-module split, uplugin/
Build.cs/header contracts, segment-direction and winding rules —
see [docs/ue-plugin-skeleton.md](docs/ue-plugin-skeleton.md);
never compiled, no UE install on the authoring machine), and a
backend session state machine (isolated sessions, bounded history,
labelled mock agent off by default — parti/backend.py), and a
multi-provider tool-calling layer (OpenAI-compatible / Gemini /
Anthropic adapters over stdlib HTTP, provider-bound BYOK keys,
transactional multi-tool batches, confirmation-gated critique
loop — see [docs/multi-provider-tools.md](docs/multi-provider-tools.md);
mock-tested only, never run against a real provider), and roof /
camera-adjustment contracts (height-limit ridge planning as a
confirmed proposal, near-rectangle substitution and moved-camera
receipts — increments 10)
, and a SiteContext layer v0 (typed site facts: plot/footprint
split with per-edge setbacks and buildable envelope, street edges
checked against the entrance, true-north offset rotating edge
compass orientations, main-room frontage per edge/compass with an
opt-in preferred orientation reported by name when missed, real
coverage into massing — see
[docs/site-context.md](docs/site-context.md); the solver does not
yet shrink to setbacks, and the receipt says so when the footprint
does not fit), and a structure layer v0 (regular column-grid
overlay with deterministic bay choice, span/bay bound checks,
column-intrusion naming per room, opening-vs-column facade
rhythm, cantilever ratio checks with geometry as a named gap —
see [docs/structure.md](docs/structure.md); coordination only,
no structural-design claim, and every worked example currently
has named structure findings the plan score cannot see), and a
multi-box massing layer v0 (podium/tower setback with measured
terrace, cantilever support ratio/soffit, atrium voids with
enclosed-void naming; exact rectilinear union metrics by
coordinate compression, single box reproducing massing v0 —
see [docs/multibox.md](docs/multibox.md); it evaluates a stated
stack and does not reshape solved rooms to fit it), and a
CompiledGeometry layer v0 (the absolute-geometry hand-off to the
thin UE compiler: deduplicated UE-cm vertices, faces carrying kind
/ semantic id / material slot, exterior walls decomposed around
openings with exact area conservation, partitions unioned per
shared line, roof facets agreeing with the massing layer, compile
receipt with every gap named — see
[docs/compiled-geometry.md](docs/compiled-geometry.md); stair flights are a named gap, not silently absent),
and bay-rhythm openings (opt-in `structure_params`: openings
laid out inside the structural bays at generation time,
daylight minimum outranking bay clearance outranking desired
area, entrance door scored jointly with the windows, every
trade-off named — conflicts on the worked examples house 5→3,
cafe 5→4, office 2→2, office2 6→6 with no daylight regression;
see [docs/openings.md](docs/openings.md)), and interior doors
v0 (requested adjacencies get doorways, remaining rooms connect
via a circulation-preferring spanning tree from the entrance,
too-short shared walls and unreachable rooms named per room;
partitions cut with area conservation — see
[docs/interior-doors.md](docs/interior-doors.md); it exposed that
the house example's corridor reaches only three rooms, recorded
there as an architect call, not silently re-weighted), and stair
flights v0 (dog-leg planned inside the placed core: riser/tread
sizing with named tightening or named skip, L-shaped landing on
odd riser counts, surplus core depth reported, tread slabs
compiled with the slab above cut around the well, core doors
checked against entry/arrival flight spans — see
[docs/stair.md](docs/stair.md); on the two-floor office it names
the default core ~1.8 m deeper than the stair needs and both
core doors straddling the two flights), and consumer-side
document validation (increment 21, S0/S1 preparation:
`validate_compiled_document` checks the JSON document exactly as
the UE PartiCore side will — frame/units/version exact, finite
deduplicated vertices, known face kinds/slots, in-range
non-degenerate faces, metrics recount, receipt/degradations
present; every defect named, nothing clamped or dropped),
and a golden compiled-document corpus (increment 22:
`examples/compiled/*.json`, the four worked examples compiled at
the default seed, byte-stable with a sha256/count manifest,
drift-guarded — the fixed input set the UE consumer is written
against at S0/S1), and a reference consumer mesh assembly
(increment 23: `parti/consumer.py` builds what PartiCore must
build from a valid document — fan triangulation preserving
winding and provenance, computed normals/areas, material-slot
and kind draw groups partitioning the mesh, invalid documents
refused whole, non-planar/degenerate/winding-disagreeing faces
named; the golden manifest now records each document's expected
assembly summary, e.g. house 828 triangles / 1116.6 m2, so S1
verifies output as well as input; no UVs/smoothing/collision,
those stay named UE-side derivations), and a reference OBJ
export (increment 24: `parti/obj_export.py` writes the assembled
mesh as Wavefront OBJ for inspection in Blender/any viewer
before Unreal exists here — refused documents export nothing,
assembly degradations counted in the header, material-slot
groups with per-face provenance comments, flat normals, and the
stated proper rotation `obj = (x, z, -y) / 100` from
`ue_cm:x_east,y_south,z_up` to right-handed Y-up metres so
winding/outward normals survive; no UVs or material library,
named in the header — see
[docs/compiled-geometry.md](docs/compiled-geometry.md); since
increment 27 it also carries the reference UVs as `vt`), and a
consumer topology audit (increment 25: `parti/topology.py`
counts what S1 must not assume about the reference mesh — the
golden corpus has zero open edges and orientation-consistent
manifold edges, but 40-102 non-manifold interface edges and
25-61 edge-connected components per example, and office2 has 6
coincident opposite-winding triangle pairs at the stacked-floor
interface; every finding named, nothing repaired or culled, and
the golden manifest records each document's topology summary —
see [docs/compiled-geometry.md](docs/compiled-geometry.md)), and a
reference UV derivation (increment 26: `parti/uv.py` pins
world-scale box projection for material binding — UV area equals
mesh area exactly on the axis-aligned golden corpus, signed UV
area uniformly negative in this left-handed frame so the v-flip
question is an explicit S0 check, per-corner split-vertex cost
counted in the manifest (house 1466 from 460), sloped-roof
distortion named at factor 0.866 instead of absorbed — see
[docs/compiled-geometry.md](docs/compiled-geometry.md)), and
OBJ-with-UVs (increment 27: the reference export writes `vt` +
`f v/vt/vn`, world-metre UVs outside 0..1 stated in the header,
distinct vt counted beside split vertices — house 751/1466 —
UV degradations carried and counted, signed UV area unflipped),
and a reference tangent derivation (increment 28: `parti/tangents.py`
pins the per-triangle tangent frame normal maps shade with —
unit tangent along +u orthogonalised against the normal,
handedness w measured per triangle and uniformly -1 on the
golden corpus, so a consumer hard-coding w=+1 would mirror
every normal map; raw scale exactly 1 and shear 0 on the
corpus, sloped-roof anisotropy |dP/dv| 1.155 named, full
render-vertex split only 6-14 above the UV-only split; the
golden manifest records the tangent summary — see
[docs/compiled-geometry.md](docs/compiled-geometry.md)), and
a reference collision-proxy derivation (increment 29:
`parti/collision.py` decomposes the exact union of the static
solids into pairwise-disjoint boxes by winding-number sweep —
house 71 boxes / 81.59 m3 — so doorways stay open where a
per-component AABB would seal them; door leaves are excluded
by named policy as the consumer's dynamic elements, glazing
blocks, sloped-roof/gable faces are excluded by name with no
collision above the eaves, and the golden manifest records
the summary — see
[docs/compiled-geometry.md](docs/compiled-geometry.md)), and
a reference lightmap-UV derivation (increment 30:
`parti/lightmap.py` packs one chart per face into a 1024 atlas
at a stated 32 texels/metre target with padding, shrinking
density uniformly and naming the shortfall when the shelves
overflow — no golden example reaches the target in one atlas:
house 27.9, cafe 25.5, office 28.1, office2 21.7 texels/metre;
door leaves/glazing excluded by named policy with `uv1=None`,
split-vertex cost counted — see
[docs/compiled-geometry.md](docs/compiled-geometry.md)), and
a reference smoothing-group derivation (increment 31:
`parti/smoothing.py` groups faces only across exact shared
edges within a stated 30-degree threshold and one material
slot, non-manifold edges kept hard and named, corner normals
angle-weighted inside a group — the golden corpus is entirely
hard-edged, every manifold edge at exactly 90 degrees, and
position-averaged normals are a measured hazard bending every
corner by up to 90-107.5 degrees; see
[docs/compiled-geometry.md](docs/compiled-geometry.md))
— in pure Python (standard library only), 444 tests. Cross-end
contracts are machine-readable: `schemas/*.json` and
`presets/*.json` are generated from the Python sources
(`scripts/export_schemas.py`, drift-guarded by tests), the
transport envelope is frozen with a protocol version
([docs/ws-protocol.md](docs/ws-protocol.md)), and the UE side is
decided as a thin compiler over Python-compiled geometry, never a
second rule engine ([docs/external-review-evaluation.md](docs/external-review-evaluation.md)). All worked examples (house, cafe,
office, two-floor office) currently solve with zero degradations; that
is a statement about these programs, not a general quality claim. The
LLM layer has never been run against a real provider. Architect
judgment calls on candidates/weights are recorded in
[docs/decisions.md](docs/decisions.md). The Unreal C++ editor plugin does **not** exist yet; see
[docs/ue-plugin-plan.md](docs/ue-plugin-plan.md) for module plan and spike
list. Nothing here has been run inside Unreal Engine, and no generation
quality claim is made beyond what the tests and examples show.

## Why

Existing UE building generators split in two: procedural tools with no
natural language and no floor-plan logic, and LLM/MCP demos with language
but no architectural semantics — unrepeatable and unverifiable. Parti's
bet (see `~/workspace/ue-building-plugin/` research, 2026-12-24):
**functional program as a first-class citizen; the LLM only translates
language into a program; a deterministic solver owns geometry; evaluation
ships on day one; degradation always speaks.**

Primary audience: ArchViz / architects. First building types: house,
small office, cafe — everyday buildings with interiors you can walk
through and edit, not landmarks.

## Architecture

```mermaid
flowchart LR
    U[User: language + parameters] --> LLM[LLM translator<br/>BYOK, structured output]
    LLM --> P[Program<br/>rooms / areas / adjacency]
    U -. form input, no key needed .-> P
    P --> S[Deterministic solver<br/>plan layout]
    S --> IR[BuildingPlan IR<br/>program/plan/massing/facade/material]
    IR --> E[Evaluation<br/>area / adjacency / daylight / reachability]
    E --> R[Receipt: score + degradations<br/>2-3 candidates to compare]
    IR --> UE[UE backends, planned<br/>Geometry Script shell + ISM components<br/>PCG for site layer only]
    R --> U
```

Rules that are not negotiable:

- **No silent degradation.** Anything unmet — area shortfall, missed
  adjacency, no daylight, unreachable room, inexpressible intent — is a
  named entry in the receipt.
- **Deterministic core.** Same program + seed → same plan. The LLM never
  places geometry.
- **Hand edits are locked.** Elements the user touched survive
  regeneration; conflicts are reported, not overwritten.
- **Keys stay bound to their destination.** Each provider key only ever
  goes to that provider's endpoint (lesson imported from FormaCraft).

## Roadmap

- **M1 — single building with interior program** (house / small office /
  cafe): IR + solver + evaluation (this repo, growing), then the UE
  editor plugin: preview / confirm / undo, shell baking, component
  assembly, local edits, candidate comparison.
- **M2 — building groups**: plot subdivision, street edge, style
  coherence across buildings; PCG as the site layer.
- **M3 — SketchUp channel**: context import and round-trip with the
  tools architects already use.

Near-term increment queue (from the 2026-12-24 external-concept
reviews, [docs/inspiration-ue-agent-studio.md](docs/inspiration-ue-agent-studio.md)
and [docs/style-dna.md](docs/style-dna.md); style-translation loop,
visual-review contract and tool registry landed in increment 6,
SiteContext IR v0 in increment 14, structure layer v0 in
increment 15, multi-box massing v0 in increment 16,
CompiledGeometry v0 in increment 17, bay-rhythm openings in
increment 18, interior doors in increment 19, stair flights
in increment 20, consumer document validation in increment 21,
golden compiled-document corpus in increment 22, reference
consumer assembly in increment 23, reference OBJ export in
increment 24, consumer topology audit in increment 25,
reference UV derivation in increment 26, OBJ-with-UVs in
increment 27, reference tangent derivation in increment 28,
reference collision-proxy derivation in increment 29,
reference lightmap-UV derivation in increment 30,
reference smoothing-group derivation in increment 31):
UE spike S0
(version decision + skeleton drafts actually compiling + module-name
verification) then S1-S6.
Rejected there, with reasons: 3D-GenAI ornament assets,
LangGraph/RAG orchestration, iterate-until-the-vision-model-is-
pleased loops, silent conflict arbitration, merged aesthetic grades.
All nineteen external concepts synthesised in
[docs/inspiration-synthesis-19.md](docs/inspiration-synthesis-19.md)
(adoption ledger, queue judgement: SiteContext first, UE S0 prepared
in parallel, no new C++ drafts before S0 runs). CompiledGeometry
document (absolute-geometry hand-off to the thin UE compiler)
landed in increment 17 on the S0-preparation track.

## Relation to FormaCraft

FormaCraft (Minecraft) proved the interaction skeleton — language → plan
→ preview/confirm/undo — and, over ten review rounds, where it breaks:
a loose plan schema compensated by repair logic, no interior program, a
thin evaluation layer, silent degradation. Parti reuses the skeleton and
the lessons, not the schema: BuildingPlan is strong-typed from day one,
rooms are first-class, and evaluation is built before vocabulary.

## Try the prototype

```bash
cd ~/workspace/parti
python3 -m parti house                 # or: cafe | office | office2
python3 -m parti house --candidates 3  # 2-3 candidates + comparison
python3 -m parti house --roof gable    # massing summary, pitched roof
python3 -m parti house --style neo_chinese  # re-tectonize + gaps
python3 -m parti house --structure     # bay-rhythm openings + grid
python3 -m parti office2 --multibox    # podium/tower stack metrics
python3 -m parti house --roof gable --compiled  # absolute geometry
python3 -m parti --describe "a small house..."  # BYOK: PARTI_LLM_* env
python3 -m unittest discover -s tests
```

Output: ASCII floor plan, room areas, separate quality metrics (area
error / adjacency / daylight / minimum width / aspect — never one merged
grade), and the degradation list. Solver v0 reported two honest
shortfalls on the house example (living-room daylight, kids' bedroom
width) and missed the cafe counter/kitchen adjacency; v1 clears all
three on these examples. Programs it cannot satisfy still report every
shortfall by name.

## Name check (2026-12-24)

Fab: no plugin named Parti found. GitHub `Theopote/parti`: free.
PyPI `parti`: free. npm `parti`: taken (inactive package, ~4 downloads/
week). `parti.app`: registered; `parti.ai`: inconclusive via RDAP.
Note: Google's text-to-image model is also called Parti — different
field, but expect search noise; a qualifier (e.g. "Parti for Unreal")
may be wise for the Fab listing. Details in
[docs/name-check.md](docs/name-check.md).

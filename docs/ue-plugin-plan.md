# UE plugin plan (not yet built)

Honest status: no C++ code exists. This machine cannot compile Unreal
Engine plugins, so this document is the module plan and spike list to
execute on a machine with UE 5.8 installed. Source research:
`~/workspace/ue-building-plugin/tech-route-2026-12-24.md`.

## Module division

| Module | Type | Responsibility |
|---|---|---|
| `PartiCore` | Runtime (no editor deps) | BuildingPlan IR types, solver port, evaluation. Pure logic, unit-testable outside the editor. |
| `PartiEditor` | Editor | Panel (Slate/EUW), preview actor group, confirm via `FScopedTransaction`, asset staging → promotion, orphan cleanup. |
| `PartiBackends` | Editor | Geometry Script shell generation + bake to StaticMesh (Nanite); ISM+Nanite component assembly (doors/windows/furniture); PCG site layer for M2 only. |
| `PartiLLM` | Editor | BYOK provider clients, structured output into Program, key↔destination binding, usage receipt, retry budget. |

Generated content must land as native actors/components; uninstalling
Parti must not break a level. Optional runtime behaviour (interactive
doors) ships as a separate opt-in module later.

## Rendering discipline (from research, to verify in spike)

- Shell split into wall/floor/roof meshes; wall thickness 10–20 cm for
  Lumen; glass as separate non-Nanite meshes.
- Components via ISM (not HISM — Lumen gap reported in 5.8).
- DynamicMesh/ProceduralMesh for preview only; delivery is baked
  StaticMesh with Nanite.

## Spike list (before M1 commitment)

1. S0: UE 5.8 + empty C++ plugin panel; read City Sample PCG building
   subgraph, note where its semantics stop.
2. S1: Geometry Script shell with **2D polygon-with-holes extrusion**
   for door/window openings (iron law adopted 2026-12-24, see
   docs/ue-compiler-evaluation.md; 3D boolean only as a control group
   to measure failure rate). Verify actual GeometryCore/
   GeometryScript API names against 5.8 headers — names in external
   concept docs are unverified until then.
   S1b: thread model — build DynamicMesh off game thread, submit on
   it; measure submission cost, async collision visibility.
3. S2: Bake + Nanite + Lumen interior look (leaks, surface-cache
   holes); MaterialID/PolyGroups, world-scale planar UV, vertex-
   colour channels (weathering contract in parti/geometry.py).
4. S3: ISM component instancing, incremental add/remove at 1k+ scale;
   ISM vs HISM under Lumen measured, not assumed.
5. S4: Preview → confirm → save → reopen → undo → abandon-cleanup loop,
   zero orphan assets.
6. S5: One LLM provider, structured output → Program, 20 house prompts:
   legal-plan rate, capability-gap rate, key-destination matrix test.
7. S6: PCG site probe (plots + placement) or explicit scope cut.

S1/S4/S5 are route-level risks; any failure sends the route back for
revision before M1 scheduling. Effort estimates live in the research
doc (spikes 62–102 h for an experienced UE C++ developer; M1 8–14 weeks
full-time, component-library art excluded).

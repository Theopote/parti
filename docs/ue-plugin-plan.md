# UE plugin plan (not yet built)

Honest status: no C++ code exists. This machine cannot compile Unreal
Engine plugins, so this document is the module plan and spike list to
execute on a machine with UE installed (version not yet decided —
external concepts claim 5.7, earlier research assumed 5.8; Fab target
version is Navi's call, see docs/ue-plugin-skeleton.md). Unverified
skeleton drafts (uplugin/Build.cs/header contracts) live in
`ue-skeleton/`; they have never been compiled. Source research:
`~/workspace/ue-building-plugin/tech-route-2026-12-24.md`.

## Module division

Two modules for M1 (merged 2026-12-24 with the external skeleton
concept; Backends/LLM fold in, split later only if compile/packaging
boundaries demand it):

| Module | Type | Responsibility |
|---|---|---|
| `PartiCore` | Runtime (no editor deps) | **Thin compiler** (decided 2026-12-25, docs/external-review-evaluation.md): consumes the Python-compiled geometry document (absolute geometry / material slots / PolyGroups / vertex-colour rules / receipt), builds DynamicMesh/ISM, binds materials, collision, compile receipt. It does **not** re-derive openings/roof/style rules — Python is the single source, C++ executes. JSON parsing (single m→cm conversion point), WebSocket signalling client. Solver is not ported; local backend process (S5 verifies round-trip). |
| `PartiEditor` | Editor | Panel (Slate), EdMode/semantic brush, preview actor group, confirm via `FScopedTransaction`, capture, bake to StaticMesh (Nanite) + ISM assembly, asset staging → promotion, orphan cleanup, BYOK LLM clients (keys never ship in Runtime). PCG site layer M2 only. |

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

1. S0: decide installed UE version (Fab target = Navi's call) + empty
   two-module plugin from `ue-skeleton/` drafts actually compiling;
   verify every module/plugin name against engine headers and plugin
   list (GeometryCore/GeometryFramework/DynamicMesh existence,
   GeometryScripting/ModelingTools plugin names, EditorFramework/ITF
   modules) and collect real UHT errors on the draft headers. Read
   City Sample PCG building subgraph, note where its semantics stop.
   S0 failure invalidates all API assumptions below.
2. S1: Geometry Script shell with **2D polygon-with-holes extrusion**
   (winding after y-flip normalised at parse, builder re-checks)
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
   S2b: Substrate detection + standard-material fallback measured;
   plugin never edits host DefaultEngine.ini silently (opt-in only).
4. S3: ISM component instancing, incremental add/remove at 1k+ scale;
   ISM vs HISM under Lumen measured, not assumed.
5. S4: Preview → confirm → save → reopen → undo → abandon-cleanup loop,
   zero orphan assets.
6. S5: backend-process round trip (editor launches/monitors the
   local Python backend; slider recompile latency measured) + one
   LLM provider, structured output → Program, 20 house prompts:
   legal-plan rate, capability-gap rate, key-destination matrix test.
7. S6: PCG site probe (plots + placement) or explicit scope cut.

S1/S4/S5 are route-level risks; any failure sends the route back for
revision before M1 scheduling. Effort estimates live in the research
doc (spikes 62–102 h for an experienced UE C++ developer; M1 8–14 weeks
full-time, component-library art excluded).

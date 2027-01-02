"""Demo: python -m parti [house|cafe|office|office2] [--candidates 2|3] [--seed N]
       python -m parti --describe "a small house..."   (BYOK, PARTI_LLM_*)"""
import argparse
import json
import sys

from .examples import cafe, house, office, office_two_floor
from .massing import MassingParams, derive_massing
from .multibox import (MultiBoxParams, evaluate_multibox,
                       podium_tower_boxes)
from .llm import (LlmConfigError, LlmTransportError, ProgramParseError,
                  translate_description)
from .ir import BuildingPlan
from .compiled import compile_geometry
from .consumer import assemble_compiled_document
from .topology import audit_compiled_document
from .collision import derive_compiled_document_collision
from .lightmap import derive_compiled_document_lightmap
from .smoothing import derive_compiled_document_smoothing
from .tangents import derive_compiled_document_tangents
from .uv import derive_compiled_document_uvs
from .openings import generate_openings
from .solver import candidates, layout_distance, render_ascii, score, solve
from .structure import StructureParams, evaluate_structure
from .style import PRESETS, translate_style
from .typology import TYPOLOGIES, solve_typology
from .masterplan import MASTERPLAN_LAYOUTS, MasterplanSpec, solve_masterplan
from .hybrid_compiler import compile_masterplan_hybrid, compile_typology_hybrid
from .tectonic_kit import parse_external_asset_mapping_text
from .server import PartiLocalServer


def _show(program, plan, roof="flat") -> None:
    for floor in plan.floors:
        if len(plan.floors) > 1:
            print(f"--- floor {floor} ---")
        print(render_ascii(plan, floor=floor))
        print()
    for r in plan.rooms:
        print(f"{r.id:16s} f{r.floor} {r.w:5.2f} x {r.d:5.2f} m  "
              f"= {r.area_m2:6.1f} m2")
    print("\nscore:", json.dumps(score(program, plan)))
    massing = derive_massing(program, plan, MassingParams(roof=roof))
    m = massing.metrics
    print(f"massing: {m.footprint_w_m:.1f} x {m.footprint_d_m:.1f} m "
          f"footprint, {m.floors} floor(s), eaves {m.eaves_height_m:.1f} m, "
          f"ridge {m.ridge_height_m:.1f} m ({roof}), "
          f"GFA {m.gross_floor_area_m2:.0f} m2, "
          f"efficiency {m.efficiency:.2f}, "
          f"envelope {m.envelope_area_m2:.0f} m2, "
          f"form factor {m.form_factor:.2f} /m")
    for d in massing.degradations:
        print(f"  [massing:{d.kind}] {d.element_id}: {d.detail}")
    if plan.degradations:
        print("degradations (must be shown to the user):")
        for d in plan.degradations:
            print(f"  [{d.kind}] {d.element_id}: {d.detail}")
    else:
        print("degradations: none")


def _load_external_asset_mapping(path):
    """Increment 163: CLI mapping file, panel text format.

    The UE panel (increment 158) and every scene endpoint
    (157/159/160/161) accept a declared external asset mapping,
    but the CLI hybrid/masterplan compiles had nowhere to
    declare one, so a mapping typed in the editor could not be
    reproduced from the terminal. The file uses the exact panel
    format (``semantic = /Game/...`` per line) and the same
    parser: invalid text is refused whole, by line, never
    partially applied; empty/comment-only text is
    absent_empty_text and declares nothing, named as such.
    Returns (mapping_or_None, receipt). Raises ValueError with
    a named message for an unreadable or invalid file.
    """
    try:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        raise ValueError(
            f"external asset mapping file {path!r} could not "
            f"be read: {exc}; nothing was compiled") from None
    receipt = parse_external_asset_mapping_text(text)
    if receipt["status"] == "invalid_named":
        problems = "; ".join(
            f"line {e['line']}: {e['problem']}"
            for e in receipt["errors"])
        raise ValueError(
            f"external asset mapping file {path!r} is "
            f"invalid_named ({problems}); refusing the whole "
            "file, no partial mapping was applied and nothing "
            "was compiled")
    return receipt["mapping"], receipt


def _print_external_asset_mapping_receipt(scene, receipt):
    """Name where a CLI-declared mapping landed, per kit.

    Applied paths are user-declared and unverified (asset
    existence/licence/Lumen stay real-machine questions);
    unknown semantics and unmapped slots are named, never
    silently dropped or read as mapped.
    """
    if receipt["status"] == "absent_empty_text":
        print("external asset mapping: absent_empty_text "
              "(file declares nothing; compiled without a "
              "mapping, kit starting parameters as before)")
        return
    for style_id in sorted(scene.tectonic_kits):
        app = scene.tectonic_kits[style_id].get(
            "external_asset_application")
        if app is None:
            print(f"external asset mapping [{style_id}]: no "
                  "application receipt in scene payload; "
                  "mapping not claimed applied")
            continue
        unmapped = [slot["semantic"] for slot in app["slots"]
                    if slot["external_asset_path"] is None]
        unknown = [u["semantic"]
                   for u in app["unknown_semantics"]]
        print(f"external asset mapping [{style_id}]: "
              f"{app['status']}; applied_paths_declared_only "
              f"{app['applied_paths_declared_only']} "
              f"(declared only, unverified); "
              f"unknown semantics not applied {unknown}; "
              f"unmapped slots on named kit fallback "
              f"{unmapped}")


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="parti")
    parser.add_argument("name", nargs="?", default="house",
                        choices=["house", "cafe", "office", "office2"])
    parser.add_argument("--candidates", type=int, default=0,
                        help="generate 2-3 candidates and compare them")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--roof", default="flat",
                        choices=["flat", "gable", "hip"],
                        help="roof form for the massing summary")
    parser.add_argument("--structure", action="store_true",
                        help="overlay the regular column grid; openings "
                             "are generated on the bay rhythm "
                             "(increment 18) and prints bays/spans, "
                             "column intrusions and any remaining "
                             "opening-vs-column conflicts with their "
                             "named trade-offs (coordination check, "
                             "not structural design)")
    parser.add_argument("--multibox", action="store_true",
                        help="evaluate a podium/tower multi-box stack "
                             "(1 podium floor, upper floors inset "
                             "1.5 m) over the example footprint; "
                             "prints terrace/envelope/support metrics")
    parser.add_argument("--compiled", action="store_true",
                        help="compile absolute geometry (the UE "
                             "thin-compiler hand-off); prints "
                             "vertex/face counts by kind, wall area "
                             "conservation and every named gap")
    parser.add_argument("--style", default=None, choices=sorted(PRESETS),
                        help="re-tectonize under a Style DNA preset; "
                             "prints before/after WWR, conflicts and "
                             "every capability gap")
    parser.add_argument("--describe", metavar="TEXT", default=None,
                        help="translate a natural-language description via "
                             "the BYOK LLM layer (PARTI_LLM_* env), then "
                             "solve it; capability gaps are printed first")
    parser.add_argument("--typology", default=None, choices=list(TYPOLOGIES),
                        help="solve inside an architectural massing typology "
                             "(bar/l_wing/u_courtyard/o_courtyard/podium_tower/stepped_terrace)")
    parser.add_argument("--hybrid", action="store_true",
                        help="compile 3-channel HybridCompiledScene v2 "
                             "(shells + sweeps + tectonic ISM instances)")
    parser.add_argument("--masterplan", default=None,
                        choices=list(MASTERPLAN_LAYOUTS),
                        help="solve and compile a multi-building masterplan")
    parser.add_argument("--external-asset-mapping", default=None,
                        metavar="PATH",
                        help="WP-9 external asset mapping file in "
                             "the UE panel text format (one "
                             "'semantic = /Game/...' line per "
                             "declaration, increment 163); "
                             "applies only to --masterplan or "
                             "--typology with --hybrid/--style "
                             "scene compiles, refused by name "
                             "otherwise rather than silently "
                             "ignored; invalid lines refuse the "
                             "whole file")
    parser.add_argument("--serve", type=int, nargs="?", const=18765,
                        default=None, metavar="PORT",
                        help="start localhost HTTP backend server for UE5 (default 18765)")
    parser.add_argument("--byok-eval-plan", action="store_true",
                        help="print BYOK llm eval readiness + call/cost "
                             "cap plan as JSON; never calls the "
                             "network and never prints the key")
    parser.add_argument("--byok-eval-run", action="store_true",
                        help="run the BYOK llm eval (requires "
                             "PARTI_LLM_* env and an explicit "
                             "--byok-max-calls covering the worst "
                             "case) and print the archive JSON; "
                             "blocked by name otherwise, no case run")
    parser.add_argument("--byok-eval-set", default="fixed",
                        choices=["fixed", "extended",
                                 "channel-probe",
                                 "footprint-reallocation"],
                        help="eval set for --byok-eval-plan/"
                             "--byok-eval-run: fixed = intent-set-v1 "
                             "(8 cases, worst case 115 calls, the "
                             "default so archived runs stay "
                             "comparable); extended = "
                             "intent-set-v2-extended (16 cases, "
                             "2 masterplan, worst case 230 calls; "
                             "increment 142); channel-probe = "
                             "channel-probe-set-v2-inc224-252 "
                             "(20 cases, one design round each, "
                             "worst case 138 calls; criteria "
                             "predeclared in increments 233/253, "
                             "v1 nine channels ran in 249, "
                             "footprint pair ran 2027-01-02, 10/18 "
                             "calls); footprint-reallocation = "
                             "footprint-reallocation-probe-set-v1-"
                             "inc257 (3 cases, one explicit case "
                             "per layout, one design round each, "
                             "worst case 27 calls; criteria "
                             "predeclared in increment 257, wired "
                             "in increment 258)")
    parser.add_argument("--byok-max-calls", type=int, default=None,
                        metavar="N",
                        help="declared call cap for --byok-eval-plan/"
                             "--byok-eval-run (worst case is 10 calls "
                             "per fixed intent-set case)")
    parser.add_argument("--byok-case-ids", default=None,
                        metavar="ID,ID",
                        help="explicit comma-separated eval case "
                             "subset for --byok-eval-plan/"
                             "--byok-eval-run; caps are recomputed "
                             "for the subset, unknown ids refused "
                             "by name (omit for the whole fixed "
                             "intent set)")
    parser.add_argument("--byok-max-cost", type=float, default=None,
                        metavar="AMOUNT",
                        help="declared total cost cap; checkable "
                             "only together with "
                             "--byok-cost-per-call and "
                             "--byok-currency (Parti invents no "
                             "provider pricing)")
    parser.add_argument("--byok-cost-per-call", type=float,
                        default=None, metavar="AMOUNT",
                        help="caller-declared per-call cost ceiling "
                             "for the --byok-max-cost check")
    parser.add_argument("--byok-currency", default=None,
                        metavar="CODE",
                        help="currency code for --byok-max-cost / "
                             "--byok-cost-per-call, e.g. USD")
    parser.add_argument("--byok-archive-out", default=None,
                        metavar="PATH",
                        help="also write the --byok-eval-run "
                             "archive (real or blocked, same "
                             "schema) to PATH; refuses to "
                             "overwrite an existing file")
    parser.add_argument("--demo-script", metavar="TEXT",
                        default=None,
                        help="assemble the 60-second demo script "
                             "for one brief (three candidates, "
                             "deliberation trace, four walk-in "
                             "cameras, named gaps); a script "
                             "from records, not a rendered video")
    parser.add_argument("--demo-select", metavar="ID",
                        default=None,
                        help="candidate id the architect selects "
                             "for --demo-script (omit to stop at "
                             "the candidates, awaiting selection; "
                             "nothing is auto-selected)")
    parser.add_argument("--demo-selection-reason", metavar="TEXT",
                        default="",
                        help="the architect's stated selection "
                             "reason for --demo-select (omit: "
                             "recorded not_provided, never "
                             "invented)")
    parser.add_argument("--aesthetic-distribution",
                        action="store_true",
                        help="measure the four deterministic "
                             "facade aesthetic checks (homogeneous "
                             "run, depth planes, material share, "
                             "ground-floor ratio) on all 13 style "
                             "presets over one declared baseline; "
                             "calibration data only, no threshold "
                             "is set and nothing passes or fails")
    parser.add_argument("--byok-compare-archives", default=None,
                        metavar="A.json,B.json",
                        help="compare two or more BYOK eval "
                             "archive JSON files side by side "
                             "(increment 143): dimensions never "
                             "merged, no winner; mismatched set "
                             "version/cases/cap or a blocked arm "
                             "is named not_comparable")
    args = parser.parse_args(argv)

    external_asset_mapping = None
    external_asset_mapping_receipt = None
    if args.external_asset_mapping is not None:
        compiles_scene = (
            args.masterplan is not None
            or (args.typology is not None
                and (args.hybrid or args.style)))
        earlier_branch = (
            args.byok_compare_archives
            or args.aesthetic_distribution
            or args.demo_script is not None
            or args.byok_eval_plan or args.byok_eval_run
            or args.serve is not None)
        if not compiles_scene or earlier_branch:
            print(
                "error: --external-asset-mapping only applies "
                "to a scene compile (--masterplan, or "
                "--typology with --hybrid/--style) and no "
                "earlier-return mode; refusing to silently "
                "ignore a declared mapping, nothing was run",
                file=sys.stderr)
            raise SystemExit(2)
        try:
            (external_asset_mapping,
             external_asset_mapping_receipt) = \
                _load_external_asset_mapping(
                    args.external_asset_mapping)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            raise SystemExit(2) from None

    if args.byok_compare_archives:
        from .byok_eval import build_provider_comparison
        paths = [p.strip() for p in
                 args.byok_compare_archives.split(",") if p.strip()]
        try:
            archives = []
            for path in paths:
                with open(path, encoding="utf-8") as fh:
                    archives.append(json.load(fh))
            comparison = build_provider_comparison(archives)
        except (OSError, ValueError) as exc:
            print(json.dumps(
                {"status": "blocked",
                 "blocked_reason": str(exc),
                 "note": "no comparison was built; archives are "
                         "read-only inputs, nothing was run"},
                ensure_ascii=False, indent=2))
            return
        print(json.dumps(comparison, ensure_ascii=False, indent=2))
        return

    if args.aesthetic_distribution:
        from .aesthetic_checks import (
            preset_aesthetic_distribution)
        print(json.dumps(preset_aesthetic_distribution(),
                         ensure_ascii=False, indent=2))
        return

    if args.demo_script is not None:
        from .demo_script import (build_demo_script,
                                  render_demo_script)
        try:
            script = build_demo_script(
                args.demo_script,
                selected_candidate_id=args.demo_select,
                selection_reason=args.demo_selection_reason,
                seed=args.seed)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            raise SystemExit(2) from None
        print(render_demo_script(script))
        return

    if args.byok_eval_plan or args.byok_eval_run:
        from .byok_eval import (build_blocked_byok_archive,
                                build_byok_archive, byok_readiness,
                                plan_byok_eval, select_byok_cases)
        from .eval_harness import (
            CHANNEL_PROBE_SET, CHANNEL_PROBE_SET_VERSION,
            EVAL_SET_VERSION, EXTENDED_EVAL_SET_VERSION,
            EXTENDED_INTENT_SET_V2, FIXED_INTENT_SET,
            FOOTPRINT_REALLOCATION_PROBE_SET,
            FOOTPRINT_REALLOCATION_SET_VERSION,
            channel_probe_coverage,
            footprint_reallocation_coverage,
            intent_set_coverage, run_channel_probe_eval,
            run_eval, run_footprint_reallocation_eval)
        readiness = byok_readiness()
        requested = (None if args.byok_case_ids is None else
                     args.byok_case_ids.split(","))
        try:
            # Increment 142: the extended set is opt-in only;
            # default fixed keeps v1 archives comparable. The
            # selection receipt carries the set version and its
            # coverage so an archive can never be read as the
            # other set's result.
            # Increment 236: channel-probe is its own set with
            # one design round per case (worst 138 whole-set);
            # it must never ride the five-round intent harness.
            probe_mode = args.byok_eval_set == "channel-probe"
            footprint_mode = (
                args.byok_eval_set == "footprint-reallocation")
            # Increment 258: both probe sets run one design
            # round per case; neither rides the five-round
            # intent harness.
            one_round_mode = probe_mode or footprint_mode
            if probe_mode:
                case_set = [p.case for p in CHANNEL_PROBE_SET]
                set_version = CHANNEL_PROBE_SET_VERSION
                set_label = "channel_probe_set_v2"
            elif footprint_mode:
                case_set = [p.case for p in
                            FOOTPRINT_REALLOCATION_PROBE_SET]
                set_version = FOOTPRINT_REALLOCATION_SET_VERSION
                set_label = "footprint_reallocation_probe_set_v1"
            elif args.byok_eval_set == "extended":
                case_set = EXTENDED_INTENT_SET_V2
                set_version = EXTENDED_EVAL_SET_VERSION
                set_label = "extended_intent_set_v2"
            else:
                case_set = FIXED_INTENT_SET
                set_version = EVAL_SET_VERSION
                set_label = "fixed_intent_set"
            selected, selection = select_byok_cases(
                case_set, requested, set_label=set_label)
            selection = dict(
                selection, case_set=args.byok_eval_set,
                eval_set_version=set_version)
            selected_probes = None
            selected_footprint_probes = None
            if probe_mode:
                wanted = set(selection["selected_case_ids"])
                selected_probes = [
                    p for p in CHANNEL_PROBE_SET
                    if p.case.case_id in wanted]
                selection["channel_probe_coverage"] = (
                    channel_probe_coverage())
                selection["pairing_complete"] = (
                    len(selected_probes)
                    == len(CHANNEL_PROBE_SET))
                if not selection["pairing_complete"]:
                    selection["note"] += (
                        "; subset of the probe set: pairing "
                        "incomplete, results do not read as the "
                        "full nine-channel verdict")
            elif footprint_mode:
                wanted = set(selection["selected_case_ids"])
                selected_footprint_probes = [
                    p for p in FOOTPRINT_REALLOCATION_PROBE_SET
                    if p.case.case_id in wanted]
                selection["footprint_reallocation_coverage"] = (
                    footprint_reallocation_coverage())
                selection["layouts_complete"] = (
                    len(selected_footprint_probes)
                    == len(FOOTPRINT_REALLOCATION_PROBE_SET))
                if not selection["layouts_complete"]:
                    selection["note"] += (
                        "; subset of the footprint reallocation "
                        "set: layouts incomplete, results do not "
                        "read as the three-layout verdict")
            else:
                selection["intent_set_coverage"] = (
                    intent_set_coverage(case_set, set_version))
            plan = plan_byok_eval(
                len(selected), max_calls=args.byok_max_calls,
                max_cost=args.byok_max_cost,
                declared_cost_per_call=args.byok_cost_per_call,
                currency=args.byok_currency,
                case_ids=selection["selected_case_ids"],
                # Increment 137: masterplan rounds cost composition
                # + per-building bespoke calls; declare them so
                # the cap covers the real worst case.
                masterplan_case_count=sum(
                    1 for c in selected
                    if c.expected_masterplan is True),
                design_rounds_per_case=1 if one_round_mode else 5)
        except ValueError as exc:
            print(json.dumps(
                {"status": "blocked", "readiness": readiness,
                 "blocked_reason": str(exc),
                 "note": "no case was run; the rule planner was "
                         "not scored under an LLM label"},
                ensure_ascii=False, indent=2))
            return
        if not args.byok_eval_run:
            print(json.dumps({"readiness": readiness, "plan": plan,
                              "case_selection": selection},
                             ensure_ascii=False, indent=2))
            return
        if args.byok_archive_out:
            import os
            if os.path.exists(args.byok_archive_out):
                # Refuse before any call is spent, never after.
                print(json.dumps(
                    {"status": "blocked",
                     "blocked_reason": (
                         "archive path already exists, refusing "
                         f"to overwrite: {args.byok_archive_out}"),
                     "archive_not_written": True,
                     "note": "no case was run"},
                    ensure_ascii=False, indent=2))
                return
        if readiness["status"] != "ready" or plan["status"] != "ready":
            archive = build_blocked_byok_archive(
                readiness, plan, selection=selection)
        else:
            archive = build_byok_archive(
                run_channel_probe_eval(
                    "llm", probes=selected_probes)
                if probe_mode else
                run_footprint_reallocation_eval(
                    "llm", probes=selected_footprint_probes)
                if footprint_mode else
                run_eval("llm", cases=selected,
                         set_version=set_version),
                readiness, plan, selection=selection)
        if args.byok_archive_out:
            with open(args.byok_archive_out, "x",
                      encoding="utf-8") as fh:
                json.dump(archive, fh, ensure_ascii=False, indent=2)
                fh.write("\n")
            archive = dict(archive,
                           archive_written_to=args.byok_archive_out)
        print(json.dumps(archive, ensure_ascii=False, indent=2))
        return

    if args.serve is not None:
        srv = PartiLocalServer(port=args.serve)
        print(f"Parti local backend listening on http://127.0.0.1:{srv.port}")
        if srv.auth_token_configured:
            print("Backend auth: per-launch token required "
                  "(X-Parti-Token); token value not printed.")
        else:
            print("Backend auth: NOT configured -- any local "
                  "process can call this backend. Start it "
                  "from the UE panel for a per-launch token, "
                  "or set PARTI_BACKEND_TOKEN in the "
                  "environment of both backend and client.")
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            srv.stop()
        return

    if args.masterplan is not None:
        style_id = args.style or "neo_chinese"
        spec = MasterplanSpec(
            name=f"demo_{args.masterplan}",
            layout=args.masterplan,
            site_width_m=48.0,
            site_depth_m=42.0,
            style_family=style_id,
            building_programs=[
                ("Main Hall", office_two_floor(), "u_courtyard", style_id),
                ("West Pavilion", house(), "l_wing", style_id),
                ("East Cafe", cafe(), "bar", style_id),
                ("Gatehouse", office(), "bar", style_id),
            ],
        )
        mp = solve_masterplan(spec, seed=args.seed)
        scene = compile_masterplan_hybrid(
            mp, external_asset_mapping=external_asset_mapping)
        mm, sm = mp.metrics, scene.metrics
        print(f"masterplan ({mm.layout}): {mm.building_count} buildings, "
              f"coverage {mm.coverage_ratio:.1%}, FAR {mm.far:.2f}, "
              f"public space {mm.public_space_area_m2:.0f} m2, "
              f"min spacing {mm.min_actual_spacing_m:.1f} m")
        print(f"hybrid scene v{scene.schema_version}: "
              f"{sm.shell_count} shells ({sm.vertex_count} verts, {sm.face_count} faces), "
              f"{sm.sweep_count} sweeps, {sm.instance_count} ISM instances "
              f"({sm.instance_counts_by_role})")
        if external_asset_mapping_receipt is not None:
            _print_external_asset_mapping_receipt(
                scene, external_asset_mapping_receipt)
        return

    if args.typology is not None:
        prog = {"house": house, "cafe": cafe, "office": office,
                "office2": office_two_floor}[args.name]()
        tp = solve_typology(prog, typology=args.typology, seed=args.seed)
        tm = tp.metrics
        print(f"typology ({tm.typology}): {tm.volume_count} volumes, "
              f"{tm.courtyard_count} courtyards ({tm.courtyard_area_m2:.1f} m2), "
              f"footprint {tm.footprint_area_m2:.1f} m2, GFA {tm.total_gfa_m2:.1f} m2, "
              f"adjacency {tm.adjacency_satisfied}/{tm.adjacency_total}")
        if args.hybrid or args.style:
            dna = PRESETS[args.style or "neo_chinese"]
            scene = compile_typology_hybrid(
                tp, dna=dna,
                external_asset_mapping=external_asset_mapping)
            sm = scene.metrics
            print(f"hybrid scene v{scene.schema_version} [{dna.id}]: "
                  f"{sm.shell_count} shells ({sm.vertex_count} verts, {sm.face_count} faces), "
                  f"{sm.sweep_count} sweeps, {sm.instance_count} ISM instances "
                  f"({sm.instance_counts_by_role})")
            if external_asset_mapping_receipt is not None:
                _print_external_asset_mapping_receipt(
                    scene, external_asset_mapping_receipt)
        return

    if args.describe is not None:
        try:
            program, gaps = translate_description(args.describe)
        except (LlmConfigError, LlmTransportError,
                ProgramParseError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            raise SystemExit(2) from None
        if gaps:
            print("capability gaps (intent not turned into program):")
            for g in gaps:
                print(f"  [{g.kind.value}] {g.source_text!r}: {g.detail}")
        else:
            print("capability gaps: none reported by the model")
        print()
        _show(program, solve(program, seed=args.seed), roof=args.roof)
        return

    program = {"house": house, "cafe": cafe, "office": office,
               "office2": office_two_floor}[args.name]()

    if not args.candidates:
        plan = solve(program, seed=args.seed)
        _show(program, plan, roof=args.roof)
        if args.structure:
            openings = generate_openings(
                program, plan, structure_params=StructureParams())
            for d in openings.degradations:
                print(f"  [openings:{d.kind}] {d.element_id}: "
                      f"{d.detail}")
            result = evaluate_structure(
                program, plan, openings=openings.openings)
            m = result.metrics
            print(f"\nstructure: grid x {list(m.grid_x_m)} "
                  f"y {list(m.grid_y_m)}, {m.column_count} columns "
                  f"({m.interior_column_count} interior), max span "
                  f"{m.max_span_m:.2f} m, slab span "
                  f"{m.slab_span_m:.2f} m, indicative beam "
                  f"{m.indicative_beam_depth_m:.2f} m, clear "
                  f"{m.clear_height_below_beam_m:.2f} m")
            for d in result.degradations:
                print(f"  [structure:{d.kind}] {d.element_id}: "
                      f"{d.detail}")
            if not result.degradations:
                print("  [structure] no findings")
        if args.multibox:
            floors = max(plan.floors) + 1
            if floors < 2:
                print("\nmultibox: example has one floor; a "
                      "podium/tower stack needs >= 2 floors "
                      "(try office2) — nothing evaluated")
            else:
                site = program.site
                result = evaluate_multibox(
                    podium_tower_boxes(site.width_m, site.depth_m,
                                       podium_floors=1,
                                       total_floors=floors,
                                       inset_m=1.5),
                    params=MultiBoxParams(
                        floor_height_m=site.floor_height_m,
                        footprint_limit_m=(site.width_m,
                                           site.depth_m)))
                m = result.metrics
                print(f"\nmultibox podium/tower: GFA "
                      f"{m.gross_floor_area_m2:.0f} m2, volume "
                      f"{m.volume_m3:.0f} m3 ({m.volume_vs_bbox:.2f} "
                      f"of bbox), envelope {m.envelope_area_m2:.0f} "
                      f"m2 ({m.envelope_vs_bbox:.2f} of bbox), "
                      f"terrace {m.terrace_area_m2:.0f} m2, roof "
                      f"{m.roof_area_m2:.0f} m2, form factor "
                      f"{m.form_factor:.2f} /m")
                for b in m.boxes:
                    print(f"  box {b.id}: plate "
                          f"{b.plate_area_m2:.0f} m2, support "
                          f"{b.support_ratio:.2f}, unsupported "
                          f"{b.unsupported_area_m2:.0f} m2")
                for d in result.degradations:
                    print(f"  [multibox:{d.kind}] {d.element_id}: "
                          f"{d.detail}")
                if not result.degradations:
                    print("  [multibox] no findings")
        if args.compiled:
            cg = compile_geometry(
                program, plan,
                massing_params=MassingParams(roof=args.roof))
            m = cg.metrics
            print(f"\ncompiled geometry ({cg.frame}): "
                  f"{m.vertex_count} vertices, {m.face_count} faces "
                  f"{m.element_counts}")
            print(f"  exterior wall gross {m.exterior_wall_gross_area_m2:.1f} "
                  f"= net {m.exterior_wall_net_area_m2:.1f} + opening cuts "
                  f"{m.opening_cut_area_m2:.1f} m2; partitions "
                  f"{m.partition_length_m:.1f} m with "
                  f"{m.interior_door_count} interior doors "
                  f"(cut {m.partition_cut_area_m2:.1f} m2); "
                  f"stairs {m.stair_flight_count} flight(s)/"
                  f"{m.stair_step_count} steps, slab wells "
                  f"{m.slab_opening_area_m2:.1f} m2; roof "
                  f"{m.roof_area_m2:.1f} m2; bbox cm "
                  f"{[round(v) for v in m.bbox_min_cm]}.."
                  f"{[round(v) for v in m.bbox_max_cm]}")
            for d in cg.degradations:
                print(f"  [compiled:{d.kind}] {d.element_id}: "
                      f"{d.detail}")
            mesh = assemble_compiled_document(cg.to_dict())
            slots = ", ".join(
                f"{g.key} {g.triangle_count} tri/"
                f"{g.area_m2:.1f} m2"
                for g in mesh.by_material_slot)
            print(f"  consumer reference mesh: "
                  f"{len(mesh.triangles)} triangles, "
                  f"{mesh.total_area_m2:.1f} m2 total; {slots}")
            for d in mesh.degradations:
                print(f"  [consumer:{d.kind}] {d.element_id}: "
                      f"{d.detail}")
            audit = audit_compiled_document(cg.to_dict())
            print(f"  topology audit: {audit.edge_count} edges "
                  f"({audit.open_edge_count} open, "
                  f"{audit.non_manifold_edge_count} non-manifold "
                  f"max incidence {audit.max_edge_incidence}), "
                  f"{audit.component_count} component(s), "
                  f"{audit.coincident_triangle_pair_count} "
                  f"coincident triangle pair(s)")
            for d in audit.degradations:
                print(f"  [topology:{d.kind}] {d.element_id}: "
                      f"{d.detail}")
            uvs = derive_compiled_document_uvs(cg.to_dict())
            print(f"  reference UVs: {uvs.uv_area_m2:.1f} m2 UV "
                  f"area vs {uvs.mesh_area_m2:.1f} m2 mesh, "
                  f"{uvs.exact_scale_triangle_count}/"
                  f"{len(uvs.triangles)} exact-scale, "
                  f"{uvs.split_vertex_count} split vertices from "
                  f"{uvs.referenced_vertex_count} referenced")
            for d in uvs.degradations:
                print(f"  [uv:{d.kind}] {d.element_id}: "
                      f"{d.detail}")
            tangents = derive_compiled_document_tangents(
                cg.to_dict())
            print(f"  reference tangents: "
                  f"{tangents.derived_count}/"
                  f"{len(tangents.triangles)} derived, "
                  f"handedness +{tangents.positive_handedness_count}"
                  f"/-{tangents.negative_handedness_count}, "
                  f"{tangents.full_split_vertex_count} full split "
                  f"vertices vs {tangents.uv_split_vertex_count} "
                  f"UV-only")
            for d in tangents.degradations:
                if d.kind.startswith("tangent_"):
                    print(f"  [tangent:{d.kind}] {d.element_id}: "
                          f"{d.detail}")
            collision = derive_compiled_document_collision(
                cg.to_dict())
            print(f"  reference collision: "
                  f"{len(collision.boxes)} disjoint box(es), "
                  f"{collision.total_volume_m3:.2f} m3 static "
                  f"solid, {collision.dynamic_leaf_count} door "
                  f"leaf/leaves dynamic")
            for d in collision.degradations:
                if d.kind.startswith("collision_"):
                    print(f"  [collision:{d.kind}] "
                          f"{d.element_id}: {d.detail}")
            lightmap = derive_compiled_document_lightmap(
                cg.to_dict())
            print(f"  reference lightmap UVs: "
                  f"{len(lightmap.charts)} chart(s) in a "
                  f"{lightmap.atlas_resolution} atlas at "
                  f"{lightmap.achieved_texels_per_metre:.1f}/"
                  f"{lightmap.target_texels_per_metre:g} "
                  f"texels/metre, utilization "
                  f"{lightmap.utilization:.1%}, "
                  f"{lightmap.excluded_triangle_count} "
                  f"triangle(s) excluded by policy")
            for d in lightmap.degradations:
                if d.kind.startswith("lightmap_"):
                    print(f"  [lightmap:{d.kind}] "
                          f"{d.element_id}: {d.detail}")
            smoothing = derive_compiled_document_smoothing(
                cg.to_dict())
            print(f"  reference smoothing: "
                  f"{smoothing.group_count} group(s) for "
                  f"{len(smoothing.faces)} face(s), "
                  f"{smoothing.smooth_edge_count} smooth / "
                  f"{smoothing.hard_edge_count} hard edge(s), "
                  f"min manifold angle "
                  f"{smoothing.min_manifold_angle_deg:.1f} deg, "
                  f"position-averaging would bend "
                  f"{smoothing.position_average_hazard_corner_count}"
                  f" corner(s) by up to "
                  f"{smoothing.position_average_max_deviation_deg:.1f}"
                  f" deg")
            for d in smoothing.degradations:
                if d.kind.startswith("smoothing_"):
                    print(f"  [smoothing:{d.kind}] "
                          f"{d.element_id}: {d.detail}")
        if args.style:
            doc = BuildingPlan(program=program, plan=plan)
            res = translate_style(doc, PRESETS[args.style])
            print(f"\nstyle translation -> {args.style}: WWR "
                  f"{res.evaluation_before.building_window_wall_ratio:.3f}"
                  f" -> "
                  f"{res.evaluation_after.building_window_wall_ratio:.3f}"
                  f", openings {len(res.openings_before.openings)} -> "
                  f"{len(res.openings_after.openings)}, roof "
                  f"{res.massing_after.massing.roof}")
            for c in res.conflicts:
                print(f"  [conflict:{c.kind}] {c.detail}; "
                      f"proposal: {c.proposal} "
                      f"(applied={c.applied})")
            for d in res.degradations:
                print(f"  [{d.kind}] {d.element_id}: {d.detail}")
        return

    cands = candidates(program, count=args.candidates, seed=args.seed)
    for c in cands:
        print(f"\n=== candidate {c.index} "
              f"(strategy={c.strategy}, seed={c.seed}) ===")
        _show(program, c.plan, roof=args.roof)

    # Comparison: metrics side by side, no merged total grade.
    print("\n=== comparison (no merged grade; read the trade-offs) ===")
    header = (f"{'candidate':22s} {'area_err':>8s} {'adjacency':>9s} "
              f"{'daylight':>8s} {'min_width':>9s} {'max_aspect':>10s} "
              f"{'degradations':>12s}")
    print(header)
    for c in cands:
        m = c.metrics
        print(f"{c.index} {c.strategy:20s} {m['mean_area_error']:8.3f} "
              f"{m['adjacency_satisfied']:>9s} "
              f"{m['daylight_satisfied']:>8s} "
              f"{m['min_width_satisfied']:>9s} "
              f"{m['max_aspect_ratio']:10.2f} {m['degradations']:12d}")
    for i in range(len(cands)):
        for j in range(i + 1, len(cands)):
            d = layout_distance(cands[i].plan, cands[j].plan)
            print(f"layout distance {i} vs {j}: {d:.2f} m "
                  f"(mean room-centroid distance)")


if __name__ == "__main__":
    main()

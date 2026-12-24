"""Demo: python -m parti [house|cafe] [--candidates 2|3] [--seed N]"""
import argparse
import json

from .examples import cafe, house
from .solver import candidates, layout_distance, render_ascii, score, solve


def _show(program, plan) -> None:
    print(render_ascii(plan))
    print()
    for r in plan.rooms:
        print(f"{r.id:10s} {r.w:5.2f} x {r.d:5.2f} m  = {r.area_m2:6.1f} m2")
    print("\nscore:", json.dumps(score(program, plan)))
    if plan.degradations:
        print("degradations (must be shown to the user):")
        for d in plan.degradations:
            print(f"  [{d.kind}] {d.element_id}: {d.detail}")
    else:
        print("degradations: none")


def main() -> None:
    parser = argparse.ArgumentParser(prog="parti")
    parser.add_argument("name", nargs="?", default="house",
                        choices=["house", "cafe"])
    parser.add_argument("--candidates", type=int, default=0,
                        help="generate 2-3 candidates and compare them")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()
    program = {"house": house, "cafe": cafe}[args.name]()

    if not args.candidates:
        _show(program, solve(program, seed=args.seed))
        return

    cands = candidates(program, count=args.candidates, seed=args.seed)
    for c in cands:
        print(f"\n=== candidate {c.index} "
              f"(strategy={c.strategy}, seed={c.seed}) ===")
        _show(program, c.plan)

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

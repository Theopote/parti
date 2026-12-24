"""Demo: python -m parti [house|cafe]"""
import json
import sys

from .examples import cafe, house
from .solver import render_ascii, score, solve


def main() -> None:
    name = sys.argv[1] if len(sys.argv) > 1 else "house"
    program = {"house": house, "cafe": cafe}[name]()
    plan = solve(program)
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


if __name__ == "__main__":
    main()

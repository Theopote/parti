#!/usr/bin/env python3
"""Regenerate examples/compiled/*.json from the worked examples.

Golden CompiledGeometry documents for the UE consumer (S0/S1):
byte-stable, manifest-hashed, drift-guarded by tests/test_golden.py.
Never hand-edit the JSON. Usage: python3 scripts/export_golden.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from parti.golden import export_golden  # noqa: E402


def main() -> int:
    out = ROOT / "examples" / "compiled"
    out.mkdir(parents=True, exist_ok=True)
    for name, text in sorted(export_golden().items()):
        (out / name).write_text(text)
        print(f"examples/compiled/{name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Regenerate schemas/*.json and presets/*.json from Python sources.

Python is the single source of truth (parti/schemas.py dataclasses,
parti/style.py PRESETS); the JSON files are generated artefacts for
the UE side and other consumers. Never hand-edit them: a test pins
them to this script's output. Usage: python3 scripts/export_schemas.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from parti.schemas import SCHEMA_VERSION, export_schemas  # noqa: E402
from parti.style import PRESETS  # noqa: E402
from parti.tools import _dna_to_dict  # noqa: E402


def _dump(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def main() -> int:
    for name, schema in sorted(export_schemas().items()):
        _dump(ROOT / "schemas" / name, schema)
        print(f"schemas/{name}")
    for preset_id, dna in sorted(PRESETS.items()):
        doc = {"schema_version": SCHEMA_VERSION, **_dna_to_dict(dna)}
        _dump(ROOT / "presets" / f"{preset_id}.json", doc)
        print(f"presets/{preset_id}.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

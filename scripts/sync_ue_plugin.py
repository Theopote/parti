#!/usr/bin/env python3
"""Build Parti UE5 plugin via RunUAT and sync prebuilt binaries to a UE project.

Usage:
    python scripts/sync_ue_plugin.py --ue "C:\\Program Files\\Epic Games\\UE_5.8" \
        --project "C:\\Users\\navib\\OneDrive\\文档\\Unreal Projects\\我的项目"
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN_SRC = ROOT / "ue-plugin" / "Parti" / "Parti.uplugin"
STAGE_DIR = ROOT / "Saved" / "PartiPluginBuild"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build & sync Parti UE5 plugin")
    parser.add_argument("--ue", default=r"C:\Program Files\Epic Games\UE_5.8",
                        help="Path to Unreal Engine install directory")
    parser.add_argument("--project", default=None,
                        help="Target UE project directory (containing *.uproject)")
    parser.add_argument("--skip-build", action="store_true",
                        help="Skip RunUAT BuildPlugin and sync existing Saved/PartiPluginBuild")
    args = parser.parse_args()

    if not args.skip_build:
        run_uat = Path(args.ue) / "Engine" / "Build" / "BatchFiles" / "RunUAT.bat"
        if not run_uat.exists():
            print(f"error: RunUAT.bat not found at {run_uat}", file=sys.stderr)
            return 2
        cmd = [
            str(run_uat), "BuildPlugin",
            f"-Plugin={PLUGIN_SRC}",
            f"-Package={STAGE_DIR}",
            "-TargetPlatforms=Win64",
            "-Rocket",
        ]
        print("Running:", " ".join(cmd))
        res = subprocess.run(cmd)
        if res.returncode != 0:
            return res.returncode

    if args.project:
        proj_dir = Path(args.project)
        dst = proj_dir / "Plugins" / "Parti"
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(STAGE_DIR, dst)

        # Mark Installed=true so Blueprint-only projects load prebuilt DLLs directly
        uplugin_path = dst / "Parti.uplugin"
        uplugin = json.loads(uplugin_path.read_text(encoding="utf-8"))
        uplugin["Installed"] = True
        uplugin_path.write_text(json.dumps(uplugin, indent=2) + "\n", encoding="utf-8")

        # Enable GeometryScripting & Parti in *.uproject
        uprojs = list(proj_dir.glob("*.uproject"))
        if uprojs:
            uproj_path = uprojs[0]
            uproj = json.loads(uproj_path.read_text(encoding="utf-8"))
            plugins = uproj.setdefault("Plugins", [])
            names = {p.get("Name") for p in plugins}
            for req in ("GeometryScripting", "Parti"):
                if req not in names:
                    plugins.append({"Name": req, "Enabled": True})
            uproj_path.write_text(json.dumps(uproj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"Updated {uproj_path}")
        print(f"Synced prebuilt Parti plugin -> {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

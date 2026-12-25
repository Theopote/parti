"""Local HTTP/JSON Backend Server for Unreal Engine (stdlib only).

Binds strictly to ``127.0.0.1`` by default (never exposes a public port
without explicit opt-in). Wraps Parti's deterministic Typology Solver,
Masterplan Solver, 3-Channel Hybrid Compiler, Style DNA presets, and
Backend state machine so the UE5 Editor plugin (``PartiCore`` /
``PartiEditor``) gets millisecond round-trip compilation with zero
logic duplication in C++.
"""
from __future__ import annotations

import json
import threading
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Optional

from .architect_agent import (ArchitectSession, DesignBrief,
                              configure_llm_settings, get_llm_settings_status,
                              llm_configured)
from .backend import Backend
from .critique_pipeline import CameraCaptureRef, run_architectural_critique
from .examples import cafe, house, office, office_two_floor
from .hybrid_compiler import (HYBRID_SCHEMA_VERSION,
                              compile_masterplan_hybrid,
                              compile_typology_hybrid)
from .ir import Program, Site
from .masterplan import (MASTERPLAN_LAYOUTS, MasterplanSpec, TerrainGrid,
                         solve_masterplan)
from .plan_svg import render_typology_svg
from .plot_polygon import PlotPolygon, solve_plot_polygon
from .style import PRESETS
from .tools import _dna_to_dict
from .typology import TYPOLOGIES, solve_typology, typology_candidates

_EXAMPLES = {
    "house": house,
    "cafe": cafe,
    "office": office,
    "office2": office_two_floor,
}


def _program_from_request(body: dict) -> Program:
    name = body.get("example", "house")
    if name not in _EXAMPLES:
        raise ValueError(f"unknown example {name!r}; choose from {sorted(_EXAMPLES)}")
    prog = _EXAMPLES[name]()
    # Optional site overrides from UE viewport
    w = body.get("site_width_m")
    d = body.get("site_depth_m")
    floors = body.get("max_floors")
    fh = body.get("floor_height_m")
    if any(v is not None for v in (w, d, floors, fh)):
        new_site = Site(
            width_m=float(w) if w is not None else prog.site.width_m,
            depth_m=float(d) if d is not None else prog.site.depth_m,
            entrance_edge=prog.site.entrance_edge,
            max_floors=int(floors) if floors is not None else prog.site.max_floors,
            floor_height_m=float(fh) if fh is not None else prog.site.floor_height_m,
        )
        prog = Program(
            building_type=prog.building_type,
            rooms=list(prog.rooms),
            site=new_site,
            corridor_width_m=prog.corridor_width_m,
            stair_core=prog.stair_core,
        )
    return prog


def handle_compile_request(body: dict) -> dict:
    """Pure function backing POST /v1/compile (easy to unit-test)."""
    prog = _program_from_request(body)
    typology = body.get("typology", "l_wing")
    style_id = body.get("style_id", "neo_chinese")
    seed = int(body.get("seed", 0))
    if style_id not in PRESETS:
        raise ValueError(f"unknown style_id {style_id!r}; choose from {sorted(PRESETS)}")
    tp = solve_typology(prog, typology=typology, seed=seed)
    scene = compile_typology_hybrid(
        tp, dna=PRESETS[style_id],
        scene_name=body.get("scene_name", f"{prog.building_type}_{typology}_{style_id}"),
    )
    return {
        "status": "ok",
        "typology_metrics": asdict(tp.metrics),
        "scene": scene.to_dict(),
    }


def handle_candidates_request(body: dict) -> dict:
    """Pure function backing POST /v1/candidates."""
    prog = _program_from_request(body)
    typs = tuple(body.get("typologies") or ("bar", "l_wing", "u_courtyard"))
    seed = int(body.get("seed", 0))
    cands = typology_candidates(prog, typologies=typs, seed=seed)
    return {
        "status": "ok",
        "candidates": [
            {
                "typology": c.typology,
                "metrics": asdict(c.metrics),
                "courtyard_count": len(c.courtyards),
                "degradation_count": len(c.degradations),
                "degradations": [asdict(d) for d in c.degradations],
            }
            for c in cands
        ],
    }


def handle_masterplan_request(body: dict) -> dict:
    """Pure function backing POST /v1/masterplan."""
    layout = body.get("layout", "courtyard_complex")
    style_family = body.get("style_family", "neo_chinese")
    if style_family not in PRESETS:
        raise ValueError(f"unknown style_family {style_family!r}")
    site_w = float(body.get("site_width_m", 48.0))
    site_d = float(body.get("site_depth_m", 42.0))
    seed = int(body.get("seed", 0))

    raw_bldgs = body.get("buildings")
    if not raw_bldgs:
        # Sensible 4-building default architectural complex
        raw_bldgs = [
            {"name": "Main Hall", "example": "office2", "typology": "u_courtyard", "style_id": style_family},
            {"name": "West Pavilion", "example": "house", "typology": "l_wing", "style_id": style_family},
            {"name": "East Tea House", "example": "cafe", "typology": "bar", "style_id": style_family},
            {"name": "South Gatehouse", "example": "office", "typology": "bar", "style_id": style_family},
        ]

    bldg_programs = []
    for entry in raw_bldgs:
        ex_name = entry.get("example", "house")
        if ex_name not in _EXAMPLES:
            raise ValueError(f"unknown example {ex_name!r}")
        bldg_programs.append((
            entry.get("name", ex_name),
            _EXAMPLES[ex_name](),
            entry.get("typology", "bar"),
            entry.get("style_id", style_family),
        ))

    terrain_data = body.get("terrain")
    terrain = TerrainGrid()
    if isinstance(terrain_data, dict) and terrain_data.get("heights_m"):
        terrain = TerrainGrid(
            origin_x_m=float(terrain_data.get("origin_x_m", 0.0)),
            origin_y_m=float(terrain_data.get("origin_y_m", 0.0)),
            cell_size_m=float(terrain_data.get("cell_size_m", 10.0)),
            heights_m=tuple(tuple(float(z) for z in row) for row in terrain_data["heights_m"]),
        )

    spec = MasterplanSpec(
        name=body.get("name", f"masterplan_{layout}"),
        layout=layout,
        site_width_m=site_w,
        site_depth_m=site_d,
        style_family=style_family,
        terrain=terrain,
        building_programs=bldg_programs,
    )
    mp = solve_masterplan(spec, seed=seed)
    scene = compile_masterplan_hybrid(mp)
    return {
        "status": "ok",
        "masterplan_metrics": asdict(mp.metrics),
        "scene": scene.to_dict(),
    }


def make_handler(backend: Backend, architect_sessions: Optional[dict[str, ArchitectSession]] = None):
    sessions = architect_sessions if architect_sessions is not None else {}

    def _get_session(sid: str) -> ArchitectSession:
        if sid not in sessions:
            sessions[sid] = ArchitectSession(session_id=sid)
        return sessions[sid]

    class PartiHandler(BaseHTTPRequestHandler):
        def _send_json(self, code: int, payload: Any) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return  # quiet by default; UE reads structured responses

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/health":
                llm_stat = get_llm_settings_status()
                self._send_json(200, {
                    "status": "ok",
                    "hybrid_schema_version": HYBRID_SCHEMA_VERSION,
                    "llm_configured": llm_stat["configured"],
                    "llm_provider": llm_stat["provider"],
                    "llm_model": llm_stat["model"],
                    "presets": sorted(PRESETS),
                    "typologies": list(TYPOLOGIES),
                    "layouts": list(MASTERPLAN_LAYOUTS),
                })
                return
            if self.path == "/v1/settings/llm":
                self._send_json(200, {"status": "ok", "llm": get_llm_settings_status()})
                return
            if self.path == "/v1/presets":
                self._send_json(200, {
                    "status": "ok",
                    "presets": {k: _dna_to_dict(v) for k, v in sorted(PRESETS.items())},
                })
                return
            if self.path.startswith("/v1/plan.svg"):
                from urllib.parse import parse_qs, urlparse
                qs = parse_qs(urlparse(self.path).query)
                ex = qs.get("example", ["house"])[0]
                typ = qs.get("typology", ["u_courtyard"])[0]
                sid = qs.get("style_id", ["neo_chinese"])[0]
                fl = int(qs.get("floor", ["0"])[0])
                seed = int(qs.get("seed", ["0"])[0])
                prog = _program_from_request({"example": ex})
                tp = solve_typology(prog, typology=typ, seed=seed)
                svg = render_typology_svg(tp, floor=fl, title=f"Parti Plan — {ex} ({typ})", style_id=sid)
                raw = svg.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "image/svg+xml; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
            self._send_json(404, {"status": "error", "detail": f"unknown route {self.path!r}"})

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0") or "0")
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
                if not isinstance(body, dict):
                    raise ValueError("JSON body must be an object")
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                self._send_json(400, {"status": "error", "detail": f"invalid JSON: {exc}"})
                return

            try:
                if self.path == "/v1/compile":
                    self._send_json(200, handle_compile_request(body))
                elif self.path == "/v1/candidates":
                    self._send_json(200, handle_candidates_request(body))
                elif self.path == "/v1/masterplan":
                    self._send_json(200, handle_masterplan_request(body))
                elif self.path == "/v1/command":
                    self._send_json(200, backend.handle(body))
                elif self.path == "/v1/design":
                    sid = str(body.get("session_id") or "default")
                    sess = _get_session(sid)
                    brief = DesignBrief(
                        prompt=str(body.get("prompt") or ""),
                        site_width_m=body.get("site_width_m"),
                        site_depth_m=body.get("site_depth_m"),
                        max_floors=body.get("max_floors"),
                        preferred_style=body.get("style_id") or body.get("preferred_style"),
                        preferred_typology=body.get("typology") or body.get("preferred_typology"),
                        is_masterplan=body.get("is_masterplan"),
                        masterplan_layout=body.get("masterplan_layout"),
                        seed=int(body.get("seed", 0)),
                    )
                    res = sess.design(brief)
                    self._send_json(200, {"status": "ok", **res.to_dict()})
                elif self.path == "/v1/session/lock":
                    sid = str(body.get("session_id") or "default")
                    sess = _get_session(sid)
                    item = sess.lock(
                        str(body["element_id"]),
                        str(body.get("kind", "typology")),
                        str(body["pinned_value"]),
                        str(body.get("reason", "user_locked")),
                    )
                    self._send_json(200, {"status": "ok", "lock": asdict(item)})
                elif self.path == "/v1/session/rollback":
                    sid = str(body.get("session_id") or "default")
                    sess = _get_session(sid)
                    res = sess.rollback(int(body["version"]))
                    if res is None:
                        status = sess.version_status(int(body["version"]))
                        detail = (f"version {body.get('version')} was evicted "
                                  f"(snapshot cap reached); rollback unavailable"
                                  if status == "evicted" else
                                  f"version {body.get('version')} not found")
                        self._send_json(404, {"status": "rejected", "detail": detail, "version_status": status})
                    else:
                        self._send_json(200, {"status": "ok", **res.to_dict()})
                elif self.path == "/v1/settings/llm":
                    stat = configure_llm_settings(
                        provider=str(body.get("provider") or "openai_compatible"),
                        base_url=str(body.get("base_url") or ""),
                        model=str(body.get("model") or ""),
                        api_key=body.get("api_key"),
                        clear=bool(body.get("clear", False)),
                    )
                    self._send_json(200, {"status": "ok", "llm": stat})
                elif self.path == "/v1/site/polygon":
                    plot = PlotPolygon(
                        vertices_m=tuple(tuple(p) for p in body["vertices_m"]),
                        street_edge_indices=tuple(body.get("street_edge_indices") or (0,)),
                        setbacks_m=tuple(body.get("setbacks_m") or ()),
                        north_offset_deg=float(body.get("north_offset_deg", 0.0)),
                    )
                    env = solve_plot_polygon(plot)
                    self._send_json(200, {"status": "ok", "envelope": env.to_dict()})
                elif self.path == "/v1/critique":
                    caps = [
                        CameraCaptureRef(
                            view_name=str(c.get("view_name", "viewport")),
                            image_path=str(c.get("image_path", "")),
                            semantic_tags=tuple(c.get("semantic_tags") or ()),
                        )
                        for c in (body.get("captures") or [])
                    ]
                    rep = run_architectural_critique(
                        session_id=str(body.get("session_id") or "default"),
                        scene_name=str(body.get("scene_name") or "parti_building"),
                        typology=str(body.get("typology") or "bar"),
                        style_id=str(body.get("style_id") or "plain"),
                        captures=caps,
                        degradations=body.get("degradations") or [],
                    )
                    self._send_json(200, {"status": "ok", "critique": rep.to_dict()})
                elif self.path == "/v1/critique/apply":
                    if not body.get("confirmed", False):
                        self._send_json(400, {
                            "status": "rejected",
                            "detail": "critique proposals require explicit confirmed=true from the architect",
                        })
                        return
                    sid = str(body.get("session_id") or "default")
                    sess = _get_session(sid)
                    action = str(body.get("action") or "")
                    args = body.get("args") or {}
                    brief = DesignBrief(
                        prompt=str(body.get("prompt") or ""),
                        preferred_typology=args.get("typology") if action == "change_typology" else body.get("typology"),
                        preferred_style=args.get("style_id") if action == "switch_style" else body.get("style_id"),
                        seed=int(body.get("seed", 0)) + (int(args.get("seed_delta", 0)) if action == "adjust_seed" else 0),
                    )
                    res = sess.design(brief)
                    self._send_json(200, {"status": "ok", **res.to_dict()})
                else:
                    self._send_json(404, {"status": "error", "detail": f"unknown route {self.path!r}"})
            except ValueError as exc:
                self._send_json(422, {"status": "rejected", "detail": str(exc)})
            except Exception as exc:  # pragma: no cover
                self._send_json(500, {"status": "error", "detail": str(exc)})

    return PartiHandler


class PartiLocalServer:
    """Managed localhost HTTP server (127.0.0.1 only)."""

    def __init__(self, host: str = "127.0.0.1", port: int = 18765,
                 backend: Optional[Backend] = None):
        self.host = host
        self.backend = backend or Backend()
        self._httpd = ThreadingHTTPServer((host, port), make_handler(self.backend))
        self.port = self._httpd.server_address[1]
        self._thread: Optional[threading.Thread] = None

    def start_background(self) -> None:
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def serve_forever(self) -> None:
        self._httpd.serve_forever()

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()

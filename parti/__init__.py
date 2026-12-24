"""Parti — AI architecture for Unreal Engine (prototype core)."""
from .ir import (BuildingPlan, Degradation, Facade, FloorPlan, Massing,
                 MaterialPalette, PlacedRoom, Program, RoomProgram, RoomUse,
                 Site, Source, StairCore)
from .massing import (MassingMetrics, MassingParams, MassingResult,
                      apply_massing, derive_massing)
from .llm import (PROGRAM_JSON_SCHEMA, SYSTEM_PROMPT, CapabilityGap,
                  GapKind, LlmConfig, LlmConfigError, LlmTransportError,
                  ProgramParseError, parse_program_json, to_building_plan,
                  translate_description)
from .openings import (Opening, OpeningEvaluation, OpeningKind,
                       OpeningParams, OpeningResult, RoomOpeningMetrics,
                       WallEdge, evaluate_openings, exterior_segments,
                       generate_openings, render_elevation)
from .solver import (STRATEGIES, Candidate, candidates, evaluate,
                     layout_distance, render_ascii, score, solve)
from .style import (PRESETS, StyleDNA, StyleResult, apply_style,
                    parse_style_dna)

__all__ = [
    "BuildingPlan", "Degradation", "Facade", "FloorPlan", "Massing",
    "MaterialPalette", "PlacedRoom", "Program", "RoomProgram", "RoomUse",
    "Site", "Source", "StairCore", "STRATEGIES", "Candidate", "candidates",
    "evaluate", "layout_distance", "render_ascii", "score", "solve",
    "PROGRAM_JSON_SCHEMA", "SYSTEM_PROMPT", "CapabilityGap", "GapKind",
    "LlmConfig", "LlmConfigError", "LlmTransportError", "ProgramParseError",
    "parse_program_json", "to_building_plan", "translate_description",
    "Opening", "OpeningEvaluation", "OpeningKind", "OpeningParams",
    "OpeningResult", "RoomOpeningMetrics", "WallEdge",
    "evaluate_openings", "exterior_segments", "generate_openings",
    "render_elevation",
    "MassingMetrics", "MassingParams", "MassingResult",
    "apply_massing", "derive_massing",
    "PRESETS", "StyleDNA", "StyleResult", "apply_style",
    "parse_style_dna",
]

"""Parti — AI architecture for Unreal Engine (prototype core)."""
from .ir import (BuildingPlan, Degradation, Facade, FloorPlan, Massing,
                 MaterialPalette, PlacedRoom, Program, RoomProgram, RoomUse,
                 Site, Source)
from .solver import (STRATEGIES, Candidate, candidates, evaluate,
                     layout_distance, render_ascii, score, solve)

__all__ = [
    "BuildingPlan", "Degradation", "Facade", "FloorPlan", "Massing",
    "MaterialPalette", "PlacedRoom", "Program", "RoomProgram", "RoomUse",
    "Site", "Source", "STRATEGIES", "Candidate", "candidates", "evaluate",
    "layout_distance", "render_ascii", "score", "solve",
]

"""Parti — AI architecture for Unreal Engine (prototype core)."""
from .ir import (BuildingPlan, Degradation, Facade, FloorPlan, Massing,
                 MaterialPalette, PlacedRoom, Program, RoomProgram, RoomUse,
                 Site, Source, StairCore)
from .massing import (MassingMetrics, MassingParams, MassingResult,
                      apply_massing, derive_massing)
from .llm import (PROGRAM_JSON_SCHEMA, SYSTEM_PROMPT, CapabilityGap,
                  GapKind, GeneDeepeningReport, LlmConfig,
                  LlmConfigError, LlmTransportError,
                  ProgramParseError, ProgramTranslation,
                  parse_program_json, to_building_plan,
                  translate_description)
from .openings import (Opening, OpeningEvaluation, OpeningKind,
                       OpeningParams, OpeningResult, RoomOpeningMetrics,
                       WallEdge, evaluate_openings, exterior_segments,
                       generate_openings, render_elevation)
from .solver import (STRATEGIES, Candidate, candidates, evaluate,
                     layout_distance, render_ascii, score, solve)
from .skeleton import (Column, Core, EnvelopeSegment, Level, RoofZone,
                       SemanticAnchor, SemanticSkeleton, SiteSemantics,
                       SkeletonRequests, Slab, SpatialZone,
                       derive_skeleton, diff_skeletons)
from .geometry import (WallLayout, WallWindow, arch_points,
                       layout_wall_windows, miter_factor, polygon_area,
                       polygon_with_holes_area, roof_curve_deflection,
                       to_ue_cm, validate_holes,
                       weathering_vertex_color)
from .style import (PRESETS, OrnamentNode, StyleConflict, StyleDNA,
                    StyleResult, TranslationResult, apply_style,
                    blend_styles, parse_style_dna, translate_style)
from .style_genes import (CHINESE_GENES, GENE_SETS,
                          KYOTO_MACHIYA_GENES, STYLE_GENE_SETS,
                          StyleGene, gene_brief,
                          gene_brief_for_style, genes_for_dimension,
                          genes_for_style, preset_gene_report,
                          validate_genes)
from .review import (MAX_ROUNDS, RUBRIC_DIMENSIONS, CameraPlan,
                     CameraView, CritiqueReceipt, check_oscillation,
                     estimate_review_cost, parse_critique, plan_cameras)
from .selection import (SelectionContext, SnapshotNode,
                        SnapshotTimeline, package_selection)
from .tools import (PATCHABLE_PATHS, TOOLS, ToolReceipt, ToolSession,
                    ToolSpec, envelope, execute_tool)
from .weathering import (MaterialWeatheringParams, VertexSample,
                         height_lerp_mask, weathering_params,
                         write_vertex_color)
from .site import (COMPASS, EDGES, EnvelopeRect, Setbacks, SiteContext,
                   SiteMetrics, SiteResult, buildable_envelope,
                   compass_of_edge, evaluate_site)
from .multibox import (BoxMetrics, BoxSpec, MultiBoxMetrics,
                       MultiBoxParams, MultiBoxResult, VoidMetrics,
                       VoidSpec, centered_atrium_void,
                       evaluate_multibox, podium_tower_boxes)
from .compiled import (CompiledFace, CompiledGeometry,
                       CompiledMetrics, CompiledParams,
                       compile_geometry, validate_compiled_document)
from .consumer import (ConsumerGroup, ConsumerMesh,
                       ConsumerTriangle,
                       assemble_compiled_document)
from .obj_export import (OBJ_FRAME, ObjExport,
                         export_compiled_document_obj)
from .topology import TopologyAudit, audit_compiled_document
from .uv import (DISTORTION_FLOOR, TriangleUVs, UVDerivation,
                 derive_compiled_document_uvs)
from .tangents import (TangentDerivation, TriangleTangent,
                       derive_compiled_document_tangents)
from .collision import (DYNAMIC_KINDS, CollisionBox,
                        CollisionDerivation,
                        derive_compiled_document_collision)
from .smoothing import (FaceSmoothing, SmoothingDerivation,
                        derive_compiled_document_smoothing)
from .structure import (Bay, CantileverSpec, StructureColumn,
                        StructureMetrics, StructureParams,
                        StructureResult, choose_bay_count,
                        evaluate_structure)
from .typology import (TYPOLOGIES, CourtyardVoid, FootprintPolygon,
                       MassingVolume, TypologyMetrics, TypologyPlan,
                       generate_typology_massing, solve_typology,
                       typology_candidates)
from .masterplan import (MASTERPLAN_LAYOUTS, BuildingSlot,
                         MasterplanMetrics, MasterplanResult,
                         MasterplanSpec, PublicSpace, TerrainGrid,
                         UrbanAxis, check_setback_coordination,
                         check_skyline_gradient, check_view_corridors,
                         masterplan_from_subdivision, solve_masterplan)
from .hybrid_compiler import (HYBRID_FRAME, HYBRID_SCHEMA_VERSION,
                              HybridCompiledScene, HybridCompileMetrics,
                              KitInstance, ProfileSweep, ShellFace,
                              ShellMesh, compile_masterplan_hybrid,
                              compile_typology_hybrid)
from .server import (PartiLocalServer, handle_candidates_request,
                     handle_compile_request, handle_masterplan_request)
from .architect_agent import (ArchitectSession, DesignBrief, DesignResult,
                              DesignSnapshot, LockedElement, PartiDecision,
                              plan_from_brief)
from .plan_svg import render_typology_svg
from .plot_polygon import (BuildableEnvelopeResult, Parcel, PlotPolygon,
                           SubdivisionParams, SubdivisionResult,
                           SubdivisionSpace, normalize_ccw, signed_area,
                           solve_plot_polygon, solve_plot_subdivision)
from .critique_pipeline import (CRITIQUE_DIMENSIONS, KNOWN_CAPTURE_VIEWS,
                                REVIEWED_DEGRADATION_KINDS, CameraCaptureRef,
                                CritiqueProposal, CritiqueReport,
                                DimensionAudit, run_architectural_critique)
from .form_grammar import (FORM_OPS, NODE_ROLES, ROOF_FORMS,
                           FormEvaluation, FormMetrics, FormNode, FormRecipe,
                           cantilever_view_villa_recipe, evaluate_form_recipe,
                           neo_chinese_courtyard_hall_recipe,
                           twin_tower_skybridge_recipe)
from .site_strategy import (SiteStrategyResult, StrategyEntry,
                            derive_site_strategies,
                            site_strategy_disposition_receipt)
from .sculpt import (SCULPT_HANDLES, SculptOp, SculptReceipt,
                     SculptSession, apply_sculpt_ops, sculpt_and_compile)
from .gene_retrieval import (GeneConflictProposal, GeneMatch,
                             GeneSelection, intent_terms,
                             select_genes_for_intent)
from .gene_expression import (EMISSION_SIGNALS,
                              EVIDENCE_COVERAGE_FACES,
                              evidence_coverage_summary,
                              gene_deepening_self_report_receipt,
                              program_evidence_adjacency_check,
                              program_evidence_area_check,
                              program_evidence_daylight_check,
                              program_evidence_floor_check,
                              program_evidence_entrance_edge_check,
                              program_evidence_site_check,
                              program_evidence_room_check,
                              inventory_partial_gene_signals,
                              partial_gene_expression_receipt)

__all__ = [
    "BuildingPlan", "Degradation", "Facade", "FloorPlan", "Massing",
    "MaterialPalette", "PlacedRoom", "Program", "RoomProgram", "RoomUse",
    "Site", "Source", "StairCore", "STRATEGIES", "Candidate", "candidates",
    "evaluate", "layout_distance", "render_ascii", "score", "solve",
    "PROGRAM_JSON_SCHEMA", "SYSTEM_PROMPT", "CapabilityGap", "GapKind",
    "LlmConfig", "LlmConfigError", "LlmTransportError", "ProgramParseError",
    "parse_program_json", "to_building_plan", "translate_description",
    "GeneDeepeningReport", "ProgramTranslation",
    "Opening", "OpeningEvaluation", "OpeningKind", "OpeningParams",
    "OpeningResult", "RoomOpeningMetrics", "WallEdge",
    "evaluate_openings", "exterior_segments", "generate_openings",
    "render_elevation",
    "MassingMetrics", "MassingParams", "MassingResult",
    "apply_massing", "derive_massing",
    "PRESETS", "StyleDNA", "StyleResult", "apply_style",
    "parse_style_dna", "OrnamentNode", "StyleConflict",
    "TranslationResult", "blend_styles", "translate_style",
    "CHINESE_GENES", "GENE_SETS", "KYOTO_MACHIYA_GENES",
    "STYLE_GENE_SETS", "StyleGene", "gene_brief",
    "gene_brief_for_style", "genes_for_style",
    "genes_for_dimension", "preset_gene_report", "validate_genes",
    "GeneConflictProposal", "GeneMatch", "GeneSelection",
    "intent_terms", "select_genes_for_intent",
    "EMISSION_SIGNALS", "inventory_partial_gene_signals",
    "partial_gene_expression_receipt",
    "gene_deepening_self_report_receipt",
    "EVIDENCE_COVERAGE_FACES",
    "evidence_coverage_summary",
    "program_evidence_room_check",
    "program_evidence_adjacency_check",
    "program_evidence_daylight_check",
    "program_evidence_area_check",
    "program_evidence_floor_check",
    "program_evidence_entrance_edge_check",
    "program_evidence_site_check",
    "Column", "Core", "EnvelopeSegment", "Level", "RoofZone",
    "SemanticAnchor", "SemanticSkeleton", "SiteSemantics",
    "SkeletonRequests", "Slab", "SpatialZone", "derive_skeleton",
    "diff_skeletons",
    "WallLayout", "WallWindow", "arch_points", "layout_wall_windows",
    "miter_factor", "polygon_area", "polygon_with_holes_area",
    "roof_curve_deflection", "to_ue_cm", "validate_holes",
    "weathering_vertex_color",
    "PATCHABLE_PATHS", "TOOLS", "ToolReceipt", "ToolSession",
    "ToolSpec", "envelope", "execute_tool",
    "MAX_ROUNDS", "RUBRIC_DIMENSIONS", "CameraPlan", "CameraView",
    "CritiqueReceipt", "check_oscillation", "estimate_review_cost",
    "parse_critique", "plan_cameras",
    "SelectionContext", "SnapshotNode", "SnapshotTimeline",
    "package_selection",
    "MaterialWeatheringParams", "VertexSample", "height_lerp_mask",
    "weathering_params", "write_vertex_color",
    "COMPASS", "EDGES", "EnvelopeRect", "Setbacks", "SiteContext",
    "SiteMetrics", "SiteResult", "buildable_envelope",
    "compass_of_edge", "evaluate_site",
    "BoxMetrics", "BoxSpec", "MultiBoxMetrics", "MultiBoxParams",
    "MultiBoxResult", "VoidMetrics", "VoidSpec",
    "centered_atrium_void", "evaluate_multibox", "podium_tower_boxes",
    "CompiledFace", "CompiledGeometry", "CompiledMetrics",
    "CompiledParams", "compile_geometry",
    "validate_compiled_document",
    "ConsumerGroup", "ConsumerMesh", "ConsumerTriangle",
    "assemble_compiled_document",
    "OBJ_FRAME", "ObjExport", "export_compiled_document_obj",
    "TopologyAudit", "audit_compiled_document",
    "DISTORTION_FLOOR", "TriangleUVs", "UVDerivation",
    "derive_compiled_document_uvs",
    "TangentDerivation", "TriangleTangent",
    "derive_compiled_document_tangents",
    "DYNAMIC_KINDS", "CollisionBox", "CollisionDerivation",
    "derive_compiled_document_collision",
    "FaceSmoothing", "SmoothingDerivation",
    "derive_compiled_document_smoothing",
    "Bay", "CantileverSpec", "StructureColumn", "StructureMetrics",
    "StructureParams", "StructureResult", "choose_bay_count",
    "evaluate_structure",
]

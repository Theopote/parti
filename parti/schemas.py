"""Cross-end JSON Schema export (increment 13, external review).

Python dataclasses are the single source of truth; the UE side and
any other consumer read the generated ``schemas/*.json`` instead of
hand-mirroring types (the drift failure this prevents is documented
in docs/external-review-evaluation.md). Regenerate with
``python3 scripts/export_schemas.py``; a test pins the committed
files to this module's output, so a field added in Python without
regenerating fails CI instead of silently desynchronising the ends.

Every schema carries ``schema_version`` as a const. Bump
SCHEMA_VERSION when a generated schema changes incompatibly;
consumers must reject a version they do not know by name, never
guess (same discipline as the strict parsers).
"""
from __future__ import annotations

import dataclasses
import enum
import typing

from .compile import CompileReceipt, MATERIAL_SLOTS
from .compiled import CompiledGeometry
from .hybrid_compiler import HybridCompiledScene
from .ir import DOCUMENT_SCHEMA_VERSION, BuildingPlan, Program
from .masterplan import MasterplanResult
from .site import SiteContext
from .skeleton import SemanticSkeleton
from .structure import StructureParams
from .style import StyleDNA
from .tools import PROTOCOL_VERSION, ToolReceipt
from .typology import TypologyPlan

SCHEMA_VERSION = DOCUMENT_SCHEMA_VERSION
_DRAFT = "https://json-schema.org/draft/2020-12/schema"

_SCALARS = {str: "string", float: "number", int: "integer",
            bool: "boolean"}


def _type_schema(tp) -> dict:
    """Dataclass field type -> JSON Schema fragment. Untyped
    containers stay permissive arrays/objects: the schema names the
    shape we actually guarantee, it does not invent precision."""
    origin = typing.get_origin(tp)
    args = typing.get_args(tp)
    if origin is typing.Union:  # Optional[X]
        non_none = [a for a in args if a is not type(None)]
        if len(non_none) == 1 and len(args) == 2:
            return {"anyOf": [_type_schema(non_none[0]),
                              {"type": "null"}]}
        return {"anyOf": [_type_schema(a) for a in args]}
    if origin in (list, tuple):
        schema = {"type": "array"}
        if args:
            schema["items"] = _type_schema(args[0])
        return schema
    if origin is dict:
        return {"type": "object"}
    if isinstance(tp, type) and issubclass(tp, enum.Enum):
        return {"type": "string",
                "enum": [member.value for member in tp]}
    if dataclasses.is_dataclass(tp):
        return _dataclass_schema(tp)
    if tp in _SCALARS:
        return {"type": _SCALARS[tp]}
    return {}


def _dataclass_schema(cls) -> dict:
    hints = typing.get_type_hints(cls)
    properties = {}
    required = []
    for f in dataclasses.fields(cls):
        properties[f.name] = _type_schema(hints.get(f.name, typing.Any))
        if f.default is dataclasses.MISSING and \
                f.default_factory is dataclasses.MISSING:
            required.append(f.name)
    schema = {"type": "object", "properties": properties,
              "additionalProperties": False}
    if required:
        schema["required"] = required
    return schema


def _document(title: str, body: dict,
              version_field: str = "schema_version",
              version_value: str = SCHEMA_VERSION) -> dict:
    schema = {"$schema": _DRAFT, "title": title,
              "schema_version": SCHEMA_VERSION}
    schema.update(body)
    # The version is also a required property of the payload
    # itself, so a consumer can check it before trusting fields.
    props = dict(schema.get("properties", {}))
    props[version_field] = {"const": version_value}
    schema["properties"] = props
    required = list(schema.get("required", []))
    if version_field not in required:
        required.append(version_field)
    schema["required"] = required
    return schema


def _envelope_schema() -> dict:
    # Mirrors parti.tools.envelope + parti.backend.Backend.handle;
    # docs/ws-protocol.md freezes the semantics.
    return _document("Parti transport envelope", {
        "type": "object",
        "properties": {
            "msg_id": {"type": "string"},
            "type": {"enum": ["COMMAND", "EVENT", "STREAM",
                              "RESPONSE"]},
            "action": {"type": "string"},
            "timestamp": {"type": "string"},
            "payload": {"type": "object"},
        },
        # timestamp: required on COMMAND/EVENT/STREAM (built via
        # tools.envelope); backend RESPONSEs may omit it and let
        # the transport wrapper stamp it (docs/ws-protocol.md).
        "required": ["msg_id", "type", "action", "payload"],
        "additionalProperties": False,
    }, version_field="protocol_version",
        version_value=PROTOCOL_VERSION)


def export_schemas() -> dict:
    """filename -> schema dict, deterministic (sorted keys on dump).
    """
    return {
        "program.schema.json": _document(
            "Parti Program (functional program)",
            _dataclass_schema(Program)),
        "buildingplan-ir.schema.json": _document(
            "Parti BuildingPlan IR (semantic layers; absolute "
            "geometry is derived, see docs/decisions.md "
            "thin-compiler entry)",
            _dataclass_schema(BuildingPlan)),
        "style-dna.schema.json": _document(
            "Parti Style DNA (flat document form)",
            _dataclass_schema(StyleDNA)),
        "skeleton.schema.json": _document(
            "Parti Semantic Skeleton",
            _dataclass_schema(SemanticSkeleton)),
        "ws-envelope.schema.json": _envelope_schema(),
        "tool-receipt.schema.json": _document(
            "Parti tool receipt", _dataclass_schema(ToolReceipt)),
        "site-context.schema.json": _document(
            "Parti SiteContext (typed site facts; plot/footprint "
            "split, setbacks, street edges, north offset)",
            _dataclass_schema(SiteContext)),
        "structure-params.schema.json": _document(
            "Parti StructureParams (column-grid overlay rules of "
            "thumb; coordination only, no structural-design claim)",
            _dataclass_schema(StructureParams)),
        "compiled-geometry.schema.json": _document(
            "Parti CompiledGeometry (absolute geometry hand-off to "
            "the thin UE compiler; UE cm, material slots, receipt)",
            _dataclass_schema(CompiledGeometry)),
        "compile-receipt.schema.json": _document(
            "Parti compile receipt (material slots "
            + ", ".join(f"{k}={v}" for k, v in
                        sorted(MATERIAL_SLOTS.items())) + ")",
            _dataclass_schema(CompileReceipt)),
        "typology-plan.schema.json": _document(
            "Parti TypologyPlan (multi-wing/courtyard/podium-tower parti)",
            _dataclass_schema(TypologyPlan)),
        "masterplan.schema.json": _document(
            "Parti MasterplanResult (building complex + terrain + public spaces)",
            _dataclass_schema(MasterplanResult)),
        "hybrid-scene.schema.json": _document(
            "Parti HybridCompiledScene v2 (3-channel UE5 hand-off: "
            "Shells + Parametric Sweeps + Tectonic ISM Kit Instances)",
            _dataclass_schema(HybridCompiledScene)),
    }

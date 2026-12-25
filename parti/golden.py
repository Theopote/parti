"""Golden CompiledGeometry documents (increment 22, S0/S1 prep).

The UE PartiCore consumer is written against documents, not against
this codebase. When S0/S1 finally run on a machine with Unreal, the
first thing that side needs is a fixed corpus: real compiled
documents for the four worked examples, byte-stable, each passing
``validate_compiled_document`` clean, with a manifest whose hashes
and counts let the consumer prove it received what Python sent. Since
increment 23 each entry also records the reference consumer
assembly summary (parti.consumer) for that document, so S1
checks its mesh against expected output, not just its input;
since increment 25 it also records the topology audit summary
(parti.topology) of that mesh, since increment 26 the
reference UV derivation summary (parti.uv), since
increment 28 the reference tangent derivation summary
(parti.tangents), since increment 29 the reference
collision-proxy derivation summary (parti.collision), since
increment 30 the reference lightmap-UV derivation summary
(parti.lightmap), and since increment 31 the reference
smoothing-group derivation summary (parti.smoothing).

This module is the generator; ``scripts/export_golden.py`` writes
``examples/compiled/*.json`` and a drift test pins the committed
files to this output, exactly like schemas/presets. Regenerating is
a deliberate act: a diff in a golden document means the compiler's
output moved, and the manifest hash moves with it — never hand-edit
the JSON to make a test pass.

Honest limits: the corpus covers the four worked examples at the
default seed only. It proves the document shape and gives the
consumer regression inputs; it is not evidence about other programs,
other seeds, or anything inside Unreal.
"""
from __future__ import annotations

import hashlib
import json

from .compiled import compile_geometry
from .consumer import assemble_compiled_document
from .examples import cafe, house, office, office_two_floor
from .ir import DOCUMENT_SCHEMA_VERSION
from .solver import solve
from .collision import derive_compiled_document_collision
from .lightmap import derive_compiled_document_lightmap
from .smoothing import derive_compiled_document_smoothing
from .tangents import derive_compiled_document_tangents
from .topology import audit_compiled_document
from .uv import derive_compiled_document_uvs

# CLI name -> example factory, same names as `python -m parti`.
GOLDEN_EXAMPLES = {
    "house": house,
    "cafe": cafe,
    "office": office,
    "office2": office_two_floor,
}


def _render(doc: dict) -> str:
    return json.dumps(doc, indent=1, sort_keys=True,
                      ensure_ascii=False) + "\n"


def golden_documents() -> dict:
    """{example_name: compiled document dict}, default seed."""
    documents = {}
    for name, factory in GOLDEN_EXAMPLES.items():
        program = factory()
        documents[name] = compile_geometry(
            program, solve(program)).to_dict()
    return documents


def export_golden() -> dict:
    """{filename: file text} for examples/compiled/, manifest last.

    The manifest records, per document, the sha256 of the exact
    bytes written plus the counts a consumer recounts, so a
    truncated or edited corpus file is detectable without trusting
    the file itself.
    """
    files = {}
    entries = {}
    for name, doc in sorted(golden_documents().items()):
        text = _render(doc)
        filename = f"{name}.json"
        files[filename] = text
        metrics = doc["metrics"]
        entries[name] = {
            "file": filename,
            "sha256": hashlib.sha256(
                text.encode("utf-8")).hexdigest(),
            "bytes": len(text.encode("utf-8")),
            "vertex_count": metrics["vertex_count"],
            "face_count": metrics["face_count"],
            "element_counts": metrics["element_counts"],
            "degradation_count": len(doc["degradations"]),
            # Increment 23: expected consumer output for this
            # document — the mesh summary S1 must reproduce.
            "consumer": assemble_compiled_document(doc).summary(),
            # Increment 25: measured topology of that mesh — the
            # non-manifold/component facts S1 must not assume away.
            "topology": audit_compiled_document(doc).summary(),
            # Increment 26: expected UV derivation for that mesh
            # — split-vertex cost and scale facts S1 recounts
            # before binding materials.
            "uv": derive_compiled_document_uvs(doc).summary(),
            # Increment 28: expected tangent derivation for
            # that mesh — handedness/scale facts and the full
            # render-vertex split cost S1 recounts before
            # shading a normal map.
            "tangents":
                derive_compiled_document_tangents(doc).summary(),
            # Increment 29: expected collision derivation for
            # that mesh — disjoint box count and exact union
            # volume S1 recounts before a visitor walks in.
            "collision":
                derive_compiled_document_collision(doc).summary(),
            # Increment 30: expected lightmap-UV derivation for
            # that mesh — achieved texel density in one atlas
            # S1 recounts before baking static lighting.
            "lightmap":
                derive_compiled_document_lightmap(doc).summary(),
            # Increment 31: expected smoothing derivation for
            # that mesh — group/hard-edge facts and the
            # position-averaging hazard S1 recounts before it
            # shades a corner.
            "smoothing":
                derive_compiled_document_smoothing(doc).summary(),
        }
    manifest = {
        "schema_version": DOCUMENT_SCHEMA_VERSION,
        "generated_by": "scripts/export_golden.py",
        "seed": 0,
        "documents": entries,
    }
    files["manifest.json"] = _render(manifest)
    return files

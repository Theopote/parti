"""Compile receipt contract (increment 11, nineteenth concept).

The external BuildingActor integration layer has the right skeleton —
pure-data compiled payload, generation counter discarding stale
async results, worker copies by value with zero UObject access,
GameThread commit — and the wrong receipt: compile time only,
while parse failure keeps old/demo data behind a Warning, a
missing file silently falls back to the built-in demo, partial
JSON success returns true, out-of-range column grid indices
continue silently, an auto-generated roof is never named, and
null material slots pass without a word. A user who thinks their
building loaded, looking at the demo gallery, has been lied to
by omission. This module pins the contract the Actor must honour.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .ir import Degradation

# MaterialID slots, extending the facade contract (1 wall, 2 glass)
# and roof contract (3 roof surface, 4 trim) with 0 slab/floor.
# Single source: C++ constants mirror this table, never redefine.
MATERIAL_SLOTS = {
    0: "slab",
    1: "primary_wall",
    2: "glass",
    3: "roof_surface",
    4: "trim",
}


@dataclass
class CompileReceipt:
    """What a compile must report besides how long it took.
    compile_ms is a measurement the caller supplies, never a
    claim baked into the contract."""
    generation: int
    degradations: list = field(default_factory=list)
    element_counts: dict = field(default_factory=dict)
    material_slots_bound: tuple = ()
    compile_ms: float = None
    data_source: str = ""        # file | inline | demo


def validate_compile_receipt(receipt: CompileReceipt) -> list:
    """Name every silent-failure form in a compile receipt:
    unbound material slots, missing data-source provenance, and
    a receipt that reports only timing."""
    degradations = []
    bound = set(receipt.material_slots_bound)
    for slot, name in sorted(MATERIAL_SLOTS.items()):
        if slot not in bound:
            degradations.append(Degradation(
                "capability_gap", f"material_slot:{name}",
                f"material slot {slot} ({name}) unbound; geometry "
                "in it renders with a default material — named, "
                "not silent"))
    if receipt.data_source not in ("file", "inline", "demo"):
        degradations.append(Degradation(
            "capability_gap", "compile",
            f"data source {receipt.data_source!r} unstated; the "
            "user must know whether they see their building, "
            "inline JSON, or the built-in demo"))
    elif receipt.data_source == "demo":
        degradations.append(Degradation(
            "capability_gap", "compile",
            "showing built-in demo data, not the requested "
            "building (fallback must be visible, not a Warning "
            "in a log nobody reads)"))
    return degradations


def resolve_data_source(file_path: str = "", file_exists: bool = False,
                        inline_json: str = "",
                        allow_demo: bool = False):
    """Pick the compile input, naming every fallback. Returns
    (source, degradations). A requested file that does not exist
    is an error the user sees — never a silent demo. Demo data
    requires explicit opt-in."""
    if file_path:
        if file_exists:
            return "file", []
        degradations = [Degradation(
            "capability_gap", "compile",
            f"requested data file {file_path!r} does not exist")]
        if allow_demo:
            degradations.append(Degradation(
                "capability_gap", "compile",
                "falling back to built-in demo data (explicitly "
                "allowed); this is not the requested building"))
            return "demo", degradations
        return "", degradations
    if inline_json.strip():
        return "inline", []
    if allow_demo:
        return "demo", [Degradation(
            "capability_gap", "compile",
            "no input supplied; showing built-in demo data "
            "(explicitly allowed)")]
    return "", [Degradation(
        "capability_gap", "compile",
        "no data file or inline JSON supplied and demo fallback "
        "not allowed; nothing compiled")]


class GenerationGuard:
    """Async compile generation counter: only the latest
    generation may commit; stale results are discarded *and
    counted*, so a compile storm is visible in the receipt
    instead of silently eating work."""

    def __init__(self):
        self.current = 0
        self.discarded = 0

    def next(self) -> int:
        self.current += 1
        return self.current

    def accept(self, generation: int) -> bool:
        if generation == self.current:
            return True
        self.discarded += 1
        return False

    def receipt_degradations(self) -> list:
        if not self.discarded:
            return []
        return [Degradation(
            "capability_gap", "compile",
            f"{self.discarded} stale compile result(s) discarded "
            "by generation guard (superseded before commit)")]

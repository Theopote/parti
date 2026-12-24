"""Semantic selection + snapshot timeline contracts v0.

Adopted 2026-12-24 from an external Slate UI / design-theater
concept (see docs/weathering-and-ui.md). The information architecture
is adopted: style card + metric sliders, agent dialogue with
@segment references, snapshot timeline with click-to-compare, and
semantic brush selection resolving geometry back to skeleton ids
(PolyGroup -> Semantic ID mapping is real engineering, UE spike).

Boundaries kept: timeline nodes carry itemised metrics, never a
merged score; the theater replays the real design log (tool +
reason + outcome), skippable, annotations anchored to degradations
or review proposals; annotation fade-out never triggers automatic
correction — confirmation does. Slate/ITF API names and 60 fps
claims are unverified until installed-machine spike.

Python pins the data contracts: selection context packaging (what a
brush stroke sends with a user directive) and the snapshot timeline
model (versions, itemised metrics, user-picked comparison).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .skeleton import SemanticSkeleton


@dataclass(frozen=True)
class SelectionContext:
    """What a semantic brush/point selection packages with the user's
    directive: resolved skeleton ids with their semantic labels, so
    the agent reasons about "the south living wall", not triangles."""
    segment_ids: tuple
    zone_ids: tuple
    labels: tuple            # human-readable, e.g. "@living_south_f0"
    directive: str

    def to_payload(self) -> dict:
        return {"segment_ids": list(self.segment_ids),
                "zone_ids": list(self.zone_ids),
                "labels": list(self.labels),
                "directive": self.directive}


def package_selection(skeleton: SemanticSkeleton, segment_ids,
                      directive: str) -> SelectionContext:
    """Resolve selected segment ids against the skeleton. Unknown
    ids are rejected by name — a brush hit that resolves to nothing
    must say so, not silently drop from the directive."""
    by_id = {s.id: s for s in skeleton.envelope_segments}
    unknown = [sid for sid in segment_ids if sid not in by_id]
    if unknown:
        raise ValueError(f"selection references unknown segment(s) "
                         f"{unknown}; PolyGroup->Semantic mapping "
                         "gap must be reported, not dropped")
    if not directive or not directive.strip():
        raise ValueError("directive text is required")
    segments = [by_id[sid] for sid in segment_ids]
    return SelectionContext(
        segment_ids=tuple(segment_ids),
        zone_ids=tuple(sorted({s.adjacent_zone for s in segments})),
        labels=tuple(f"@{s.id} ({s.edge} {s.adjacent_use}, "
                     f"{s.facade_hierarchy})" for s in segments),
        directive=directive)


@dataclass
class SnapshotNode:
    """One timeline node: a state version with itemised metrics.
    No merged score field exists — by design, not omission."""
    state_version: int
    label: str               # 初稿 / R1 / R2 / 定稿 / user label
    metrics: dict = field(default_factory=dict)   # itemised only
    degradation_count: int = 0
    reason: str = ""         # tool reason that produced this node

    def __post_init__(self):
        for banned in ("overall_score", "score", "grade", "total"):
            if banned in self.metrics:
                raise ValueError(
                    f"snapshot metrics must stay itemised; "
                    f"{banned!r} is a merged grade")


@dataclass
class SnapshotTimeline:
    """Versioned snapshots with user-picked comparison. Rollback is
    selecting an earlier node (state_version), never an automatic
    best-by-score choice."""
    nodes: list = field(default_factory=list)

    def add(self, node: SnapshotNode) -> None:
        if self.nodes and node.state_version \
                <= self.nodes[-1].state_version:
            raise ValueError("snapshot versions must increase")
        self.nodes.append(node)

    def compare(self, version_a: int, version_b: int) -> dict:
        """Itemised metric deltas between two nodes, side by side."""
        by_version = {n.state_version: n for n in self.nodes}
        for v in (version_a, version_b):
            if v not in by_version:
                raise ValueError(f"unknown snapshot version {v}")
        a, b = by_version[version_a], by_version[version_b]
        keys = sorted(set(a.metrics) | set(b.metrics))
        return {k: (a.metrics.get(k), b.metrics.get(k)) for k in keys}

    def rollback_target(self, version: int) -> SnapshotNode:
        """The node the user picked. Caller recompiles from that
        state version and notifies the agent (sync_rollback_state);
        nothing here auto-selects by merit."""
        for node in self.nodes:
            if node.state_version == version:
                return node
        raise ValueError(f"unknown snapshot version {version}")

# Interior doors v0 (increment 19)

`parti/interior_doors.py` places doorways between rooms;
`parti/compiled.py` cuts them into partitions. This closes the
`compiled:interior_doors` gap named since increment 17 — and makes
the evaluation layer's "door path" a physical fact instead of a
shared-wall fiction: a plan whose rooms touch but cannot be
entered now says so, per room.

## Placement rules (Python only, UE executes)

- A doorway needs a shared wall segment of at least
  `width + 2*clearance` (default 0.9 + 2x0.15 = 1.2 m, height
  2.1 m). Shorter shared walls are never stretched to fit.
- Requested adjacencies (`adjacent_to`) get a door whenever the
  segment fits — the user asked those rooms to work together. A
  requested pair with too short (or no) shared wall is named.
- Remaining rooms connect via a spanning tree from the entrance
  side (entry → corridor → stair → first room; stair cores link
  storeys without a door). Frontier edges prefer circulation
  rooms, then longer shared walls, then room ids: a bedroom opens
  off the corridor when the plan allows, and only through another
  room when it does not. That forced case keeps reason
  `connectivity` in the door record — visible, not hidden.
- One door per pair, centred on the shared segment, shifted only
  to avoid overlapping a door already on the same partition line;
  if no shift fits the door is skipped and named.
- Unreachable rooms are named with the longest shared wall they
  do have, so the fix is obvious from the receipt.

## Compilation

Partitions decompose around doorways into piers + header with
exact area conservation (`partition_net + partition_cut =
partition_gross`, test-pinned against the doors' own areas), and
each doorway compiles an `interior_door_leaf` box (trim slot) the
consumer may hide or animate. A doorway that does not fit its
partition interval, overlaps a neighbour, or names a partition
line no room edge produces is named and skipped — never clamped.
Caller-supplied `interior_doors=[]` compiles solid and says so
(`compiled:interior_doors`); generated doors replace that blanket
gap with the narrower `compiled:door_swing`.

## What it exposed on the worked examples

All four examples connect every room with zero findings
(house 8 doors / 9 rooms, cafe 5/6, office 7/7, office2 13/14),
but the house plan's corridor only touches living, entry and the
main bedroom: bath opens off the entry, the kids' bedroom off the
dining room, the study through the kids' bedroom. The door layer
did not create that weakness — it made it legible. Whether the
solver should score corridor access per room (not just entrance
contact) is an architect call, recorded here, not silently
encoded as a weight.

## Honest limits

- Door swing and furniture clearance are not checked.
- Open-plan pairs (living-dining, counter-seating) get the same
  0.9 m leaf as a bedroom; cased openings / wider spans are not
  modelled.
- Privacy is not a rule: a bathroom reachable only through a
  bedroom gets that door, reason named.
- Door position is segment-centre, not furniture- or
  circulation-path-aware.

#pragma once

#include "CoreMinimal.h"
#include "EdMode.h"

class APartiBuildingActor;

/** WP-6 sculpt EdMode (increment 123, third step: mouse drag input).
 *
 * Draws the sculpt handle anchors of the selected
 * APartiBuildingActor from its LastSculptHandlesJson manifest and
 * now drags them: left-press picks the nearest anchor within an
 * explicit radius, mouse move previews the delta locally (drag
 * plane through the grab point containing the axis, the UE gizmo
 * convention the Python contract in parti/sculpt.py pins), and
 * release sends exactly one drag through
 * APartiBuildingActor::SculptFormNode -- the same backend round
 * trip the details panel drives. Anchor positions and drag
 * directions arrive pre-converted to UE centimetres by the backend
 * (anchor_ue_cm / drag_direction_ue); this mode adds only the actor
 * transform and never re-derives sign or mirror conventions.
 * Locked nodes' handles are drawn red, not hidden, and a press on
 * one names the lock in the actor status instead of dragging.
 * Void (carve) nodes draw magenta, solids cyan.
 *
 * Boundaries, stated plainly: no live recompile during the drag
 * (preview is local arithmetic, the backend runs once on release);
 * the actor transform is assumed rigid/uniform-scale for delta
 * conversion; rotate deltas negate the UE-plane signed angle
 * because the backend y-mirror flips winding. This C++ is not
 * compiled or run on a real machine yet -- the Python contract
 * (pick_sculpt_handle / ray_drag_delta / SculptDrag) is the
 * verified half, and anchor landing plus drag feel wait for
 * Navi's UE 5.8.4 machine.
 */
class FPartiSculptEdMode : public FEdMode
{
public:
	static const FEditorModeID EM_PartiSculpt;

	virtual void Render(const FSceneView* View, FViewport* Viewport,
		FPrimitiveDrawInterface* PDI) override;
	virtual bool InputKey(FEditorViewportClient* ViewportClient,
		FViewport* Viewport, FKey Key, EInputEvent Event) override;
	virtual bool MouseMove(FEditorViewportClient* ViewportClient,
		FViewport* Viewport, int32 X, int32 Y) override;
	virtual bool UsesToolkits() const override { return false; }

private:
	/** Pick radius around an anchor, world centimetres. Explicit,
	 * not screen-space yet: a press beyond it picks nothing and
	 * says so, never grabs a far handle silently. */
	static constexpr double PickRadiusCm = 60.0;

	bool bDragging = false;
	FString DragNodeId;
	FString DragHandle;
	bool bDragAngular = false;
	FVector GrabWorld = FVector::ZeroVector;
	FVector DragAxisWorld = FVector::ZeroVector;
	FVector DragPivotWorld = FVector::ZeroVector;
	double PreviewDelta = 0.0; // metres, or degrees for rotate

	APartiBuildingActor* SelectedActor() const;
	bool DeprojectMouse(FEditorViewportClient* ViewportClient,
		FViewport* Viewport, FVector& OutOrigin,
		FVector& OutDirection) const;
	bool BeginDrag(FEditorViewportClient* ViewportClient,
		FViewport* Viewport);
	void UpdateDrag(FEditorViewportClient* ViewportClient,
		FViewport* Viewport);
	void EndDrag(bool bCommit);
};

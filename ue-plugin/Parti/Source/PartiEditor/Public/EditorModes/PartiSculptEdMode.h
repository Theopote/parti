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
 * Increment 132: during the drag the mode also draws a local ghost
 * box -- the dragged node's bounds after the same box semantics
 * parti.sculpt.sculpt_ghost_preview pins (face drags move one face,
 * west/south outward, rotate about the footprint centre), yellow,
 * or the original box red when the delta would collapse a
 * dimension below the backend minimum (never clamped). The ghost
 * is the node box only: roofs, facade grammar, openings and kit
 * instances are not previewed, and no backend call is made until
 * release.
 *
 * Boundaries, stated plainly: no live recompile during the drag
 * (preview is local arithmetic, the backend runs once on release);
 * the actor transform is assumed rigid/uniform-scale for delta
 * conversion; rotate deltas negate the UE-plane signed angle
 * because the backend y-mirror flips winding. This C++ is not
 * compiled or run on a real machine yet -- the Python contract
 * (pick_sculpt_handle_by_ray / ray_drag_delta / SculptDrag) is the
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
	/** Pick tolerance around an anchor, screen pixels (increment
	 * 138): converted per anchor at its depth via the perspective
	 * frustum height, exactly as parti.sculpt.screen_pick_radius_m
	 * pins. Orthographic viewports have no depth-scaled frustum and
	 * keep the explicit world radius below, named as such. A press
	 * beyond the tolerance picks nothing and says so, never grabs
	 * a far handle silently. */
	static constexpr double PickRadiusPx = 14.0;
	static constexpr double OrthoPickRadiusCm = 60.0;

	bool bDragging = false;
	FString DragNodeId;
	FString DragHandle;
	bool bDragAngular = false;
	FVector GrabWorld = FVector::ZeroVector;
	FVector DragAxisWorld = FVector::ZeroVector;
	FVector DragPivotWorld = FVector::ZeroVector;
	double PreviewDelta = 0.0; // metres, or degrees for rotate
	// Dragged node bounds from the manifest (recipe metres/degrees,
	// bounds_m), captured at grab time for the ghost box; the ghost
	// mirrors sculpt_ghost_preview box semantics only.
	bool bDragVoid = false;
	double DragBounds[7] = {0, 0, 0, 0, 0, 0, 0}; // x y z w d h rot
	void DrawGhostBox(APartiBuildingActor* Actor,
		FPrimitiveDrawInterface* PDI) const;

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

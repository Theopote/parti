#pragma once

#include "CoreMinimal.h"
#include "EdMode.h"

/** WP-6 sculpt EdMode (increment 122, second step).
 *
 * Draws the sculpt handle anchors of the selected
 * APartiBuildingActor from its LastSculptHandlesJson manifest.
 * Anchor positions and drag directions arrive pre-converted to UE
 * centimetres by the backend (anchor_ue_cm / drag_direction_ue);
 * this mode adds only the actor transform and never re-derives
 * sign or mirror conventions. Locked nodes' handles are drawn in
 * red, not hidden -- the manifest contract is that a locked drag
 * is refused by name, and hiding the handle would hide the lock.
 * Void (carve) nodes draw magenta, solids cyan.
 *
 * Boundary, stated plainly: this step renders anchors only.
 * Mouse drag input is the next WP-6 step; until then drags run
 * through APartiBuildingActor::SculptFormNode (details panel),
 * which is the same backend round trip the drag will drive.
 */
class FPartiSculptEdMode : public FEdMode
{
public:
	static const FEditorModeID EM_PartiSculpt;

	virtual void Render(const FSceneView* View, FViewport* Viewport,
		FPrimitiveDrawInterface* PDI) override;
	virtual bool UsesToolkits() const override { return false; }
};

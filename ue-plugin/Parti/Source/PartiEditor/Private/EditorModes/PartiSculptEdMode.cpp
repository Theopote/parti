#include "EditorModes/PartiSculptEdMode.h"

#include "Actors/PartiBuildingActor.h"
#include "Editor.h"
#include "HAL/PlatformTime.h"
#include "EditorViewportClient.h"
#include "Engine/Selection.h"
#include "InputCoreTypes.h"
#include "PrimitiveDrawInterface.h"
#include "SceneView.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

const FEditorModeID FPartiSculptEdMode::EM_PartiSculpt(
	TEXT("EM_PartiSculpt"));

namespace
{
bool ReadVec3(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field,
	FVector& Out)
{
	const TArray<TSharedPtr<FJsonValue>>* Arr = nullptr;
	if (!Obj->TryGetArrayField(Field, Arr) || !Arr || Arr->Num() != 3)
	{
		return false;
	}
	Out = FVector((*Arr)[0]->AsNumber(), (*Arr)[1]->AsNumber(),
		(*Arr)[2]->AsNumber());
	return true;
}

bool ParseManifest(const APartiBuildingActor* Actor,
	TSharedPtr<FJsonObject>& OutRoot,
	const TArray<TSharedPtr<FJsonValue>>*& OutNodes)
{
	OutNodes = nullptr;
	if (!Actor || Actor->LastSculptHandlesJson.IsEmpty())
	{
		return false;
	}
	if (!FJsonSerializer::Deserialize(
			TJsonReaderFactory<>::Create(Actor->LastSculptHandlesJson),
			OutRoot)
		|| !OutRoot.IsValid())
	{
		return false;
	}
	return OutRoot->TryGetArrayField(TEXT("nodes"), OutNodes)
		&& OutNodes != nullptr;
}
} // namespace

APartiBuildingActor* FPartiSculptEdMode::SelectedActor() const
{
	if (!GEditor)
	{
		return nullptr;
	}
	return Cast<APartiBuildingActor>(
		GEditor->GetSelectedActors()->GetTop(
			APartiBuildingActor::StaticClass()));
}

void FPartiSculptEdMode::Render(const FSceneView* /*View*/,
	FViewport* /*Viewport*/, FPrimitiveDrawInterface* PDI)
{
	if (!PDI)
	{
		return;
	}
	APartiBuildingActor* Actor = SelectedActor();
	TSharedPtr<FJsonObject> Root;
	const TArray<TSharedPtr<FJsonValue>>* Nodes = nullptr;
	if (!ParseManifest(Actor, Root, Nodes))
	{
		// No manifest (nothing compiled yet, or an older backend):
		// draw nothing. The actor status already names which.
		return;
	}
	const FTransform ActorTransform = Actor->GetActorTransform();
	if (bDragging)
	{
		DrawGhostBox(Actor, PDI);
	}
	for (const TSharedPtr<FJsonValue>& NodeValue : *Nodes)
	{
		const TSharedPtr<FJsonObject> Node = NodeValue->AsObject();
		if (!Node.IsValid())
		{
			continue;
		}
		bool bLocked = false;
		bool bVoid = false;
		Node->TryGetBoolField(TEXT("locked"), bLocked);
		Node->TryGetBoolField(TEXT("is_void"), bVoid);
		const FLinearColor Color = bLocked
			? FLinearColor::Red
			: (bVoid ? FLinearColor(1.0f, 0.0f, 1.0f) : FLinearColor(0.0f, 1.0f, 1.0f));
		const TArray<TSharedPtr<FJsonValue>>* Handles = nullptr;
		if (!Node->TryGetArrayField(TEXT("handles"), Handles)
			|| !Handles)
		{
			continue;
		}
		for (const TSharedPtr<FJsonValue>& HandleValue : *Handles)
		{
			const TSharedPtr<FJsonObject> Handle =
				HandleValue->AsObject();
			FVector AnchorCm;
			FVector Direction;
			if (!Handle.IsValid()
				|| !ReadVec3(Handle, TEXT("anchor_ue_cm"), AnchorCm))
			{
				continue;
			}
			const FVector WorldAnchor =
				ActorTransform.TransformPosition(AnchorCm);
			const bool bActive = bDragging
				&& DragHandle == Handle->GetStringField(
					TEXT("handle"));
			PDI->DrawPoint(WorldAnchor,
				bActive ? FLinearColor::Yellow : Color,
				bActive ? 14.0f : 10.0f, SDPG_Foreground);
			if (ReadVec3(Handle, TEXT("drag_direction_ue"), Direction))
			{
				// 50 cm tick along the positive-drag direction, so
				// west/south outward signs are visible, not guessed.
				const FVector WorldDir =
					ActorTransform.TransformVectorNoScale(Direction);
				PDI->DrawLine(WorldAnchor,
					WorldAnchor + WorldDir * 50.0f, Color,
					SDPG_Foreground, 2.0f);
			}
		}
	}
}

void FPartiSculptEdMode::DrawGhostBox(APartiBuildingActor* Actor,
	FPrimitiveDrawInterface* PDI) const
{
	// Mirror of parti.sculpt.sculpt_ghost_preview box semantics
	// (increment 132): face drags move one face (west/south
	// outward), move_* translate, rotate turns about the footprint
	// centre. Node box only -- roofs/facade/openings/kit are not
	// in the ghost; the live pipeline swaps the full scene.
	double X = DragBounds[0], Y = DragBounds[1], Z = DragBounds[2];
	double W = DragBounds[3], D = DragBounds[4], H = DragBounds[5];
	double Rot = DragBounds[6];
	const double Delta = PreviewDelta;
	if (DragHandle == TEXT("top")) { H += Delta; }
	else if (DragHandle == TEXT("east")) { W += Delta; }
	else if (DragHandle == TEXT("west")) { X -= Delta; W += Delta; }
	else if (DragHandle == TEXT("north")) { D += Delta; }
	else if (DragHandle == TEXT("south")) { Y -= Delta; D += Delta; }
	else if (DragHandle == TEXT("move_x")) { X += Delta; }
	else if (DragHandle == TEXT("move_y")) { Y += Delta; }
	else if (DragHandle == TEXT("move_z")) { Z += Delta; }
	else if (DragHandle == TEXT("rotate")) { Rot += Delta; }
	else { return; }
	// Would-collapse (backend MIN_DIM_M = 0.3): draw the original
	// box red, never a clamped or inverted ghost.
	const bool bCollapse = FMath::Min3(W, D, H) < 0.3;
	if (bCollapse)
	{
		X = DragBounds[0]; Y = DragBounds[1]; Z = DragBounds[2];
		W = DragBounds[3]; D = DragBounds[4]; H = DragBounds[5];
		Rot = DragBounds[6];
	}
	const double Cx = X + W / 2.0, Cy = Y + D / 2.0;
	const double Rad = FMath::DegreesToRadians(Rot);
	const double CosR = FMath::Cos(Rad), SinR = FMath::Sin(Rad);
	const double Local[8][3] = {
		{X, Y, Z}, {X + W, Y, Z}, {X + W, Y + D, Z}, {X, Y + D, Z},
		{X, Y, Z + H}, {X + W, Y, Z + H},
		{X + W, Y + D, Z + H}, {X, Y + D, Z + H}};
	const FTransform ActorTransform = Actor->GetActorTransform();
	FVector Corner[8];
	for (int32 i = 0; i < 8; ++i)
	{
		const double Dx = Local[i][0] - Cx, Dy = Local[i][1] - Cy;
		const double Rx = Cx + Dx * CosR - Dy * SinR;
		const double Ry = Cy + Dx * SinR + Dy * CosR;
		// Recipe metres -> UE cm with the backend y-mirror.
		Corner[i] = ActorTransform.TransformPosition(
			FVector(Rx * 100.0, -Ry * 100.0, Local[i][2] * 100.0));
	}
	static const int32 Edges[12][2] = {
		{0, 1}, {1, 2}, {2, 3}, {3, 0}, {4, 5}, {5, 6},
		{6, 7}, {7, 4}, {0, 4}, {1, 5}, {2, 6}, {3, 7}};
	const FLinearColor Color = bCollapse
		? FLinearColor::Red
		: (bDragVoid ? FLinearColor(1.0f, 0.0f, 1.0f) : FLinearColor::Yellow);
	for (const auto& Edge : Edges)
	{
		PDI->DrawLine(Corner[Edge[0]], Corner[Edge[1]], Color,
			SDPG_Foreground, 2.0f);
	}
}

bool FPartiSculptEdMode::DeprojectMouse(
	FEditorViewportClient* ViewportClient, FViewport* Viewport,
	FVector& OutOrigin, FVector& OutDirection) const
{
	if (!ViewportClient || !Viewport)
	{
		return false;
	}
	FSceneViewFamilyContext ViewFamily(FSceneViewFamily::ConstructionValues(
		Viewport,
		ViewportClient->GetScene(),
		ViewportClient->EngineShowFlags));
	const FSceneView* View = ViewportClient->CalcSceneView(&ViewFamily);
	if (!View)
	{
		return false;
	}
	View->DeprojectFVector2D(
		FVector2D(Viewport->GetMouseX(), Viewport->GetMouseY()),
		OutOrigin, OutDirection);
	return !OutDirection.IsNearlyZero();
}

bool FPartiSculptEdMode::BeginDrag(
	FEditorViewportClient* ViewportClient, FViewport* Viewport)
{
	APartiBuildingActor* Actor = SelectedActor();
	if (LiveState && LiveState->bResolved)
	{
		LiveState.Reset();
	}
	if (LiveState)
	{
		// Previous drag has not drained: its recipe basis is
		// still moving, so a new drag would offer deltas against
		// stale bounds. Refuse by name, never queue silently.
		if (Actor)
		{
			Actor->LastStatusMessage = FString::Printf(
				TEXT("Sculpt refused: previous live drag %s still "
					"awaiting backend responses; wait for it to "
					"drain, nothing picked."),
				*LiveState->DragId);
		}
		return true;
	}
	TSharedPtr<FJsonObject> Root;
	const TArray<TSharedPtr<FJsonValue>>* Nodes = nullptr;
	FVector RayOrigin;
	FVector RayDirection;
	if (!ParseManifest(Actor, Root, Nodes)
		|| !DeprojectMouse(ViewportClient, Viewport, RayOrigin,
			RayDirection))
	{
		return false; // not ours to consume; status already names it
	}
	// Nearest anchor to the mouse ray within the pixel tolerance
	// (Python pick_sculpt_handle_by_ray is the verified contract:
	// each anchor's point-to-ray distance becomes pixels at its own
	// depth, 2*depth*tan(fov/2)/viewport_height centimetres per
	// pixel). Orthographic viewports keep the explicit world
	// radius, named in the no-pick status; a perspective viewport
	// without a usable FOV/height refuses by name instead of
	// silently falling back to a world radius.
	const bool bOrtho = ViewportClient->IsOrtho();
	const double FovDeg = ViewportClient->ViewFOV;
	const int32 HeightPx = Viewport->GetSizeXY().Y;
	if (!bOrtho && (HeightPx <= 0 || FovDeg <= 0.0 || FovDeg >= 180.0))
	{
		Actor->LastStatusMessage = FString::Printf(
			TEXT("Sculpt: cannot pick -- viewport FOV %.1f deg / "
				"height %d px unusable for the screen-space pick "
				"radius; nothing picked."),
			FovDeg, HeightPx);
		return false;
	}
	const double TanHalfFov = FMath::Tan(
		FMath::DegreesToRadians(FovDeg) * 0.5);
	const FTransform ActorTransform = Actor->GetActorTransform();
	double BestMetric = bOrtho ? OrthoPickRadiusCm : PickRadiusPx;
	bool bFound = false;
	bool bFoundLocked = false;
	FString BestNodeId;
	FString BestHandle;
	FString BestKind;
	FVector BestAnchor = FVector::ZeroVector;
	FVector BestAxis = FVector::ZeroVector;
	FVector BestPivot = FVector::ZeroVector;
	bool bBestVoid = false;
	double BestBounds[7] = {0, 0, 0, 0, 0, 0, 0};
	for (const TSharedPtr<FJsonValue>& NodeValue : *Nodes)
	{
		const TSharedPtr<FJsonObject> Node = NodeValue->AsObject();
		if (!Node.IsValid())
		{
			continue;
		}
		bool bLocked = false;
		bool bVoid = false;
		Node->TryGetBoolField(TEXT("locked"), bLocked);
		Node->TryGetBoolField(TEXT("is_void"), bVoid);
		const TSharedPtr<FJsonObject>* Bounds = nullptr;
		double NodeBounds[7] = {0, 0, 0, 0, 0, 0, 0};
		if (Node->TryGetObjectField(TEXT("bounds_m"), Bounds)
			&& Bounds && (*Bounds).IsValid())
		{
			static const TCHAR* Fields[7] = {TEXT("x_m"), TEXT("y_m"),
				TEXT("z_m"), TEXT("w_m"), TEXT("d_m"), TEXT("h_m"),
				TEXT("rotation_deg")};
			for (int32 i = 0; i < 7; ++i)
			{
				NodeBounds[i] =
					(*Bounds)->GetNumberField(Fields[i]);
			}
		}
		const TArray<TSharedPtr<FJsonValue>>* Handles = nullptr;
		if (!Node->TryGetArrayField(TEXT("handles"), Handles)
			|| !Handles)
		{
			continue;
		}
		for (const TSharedPtr<FJsonValue>& HandleValue : *Handles)
		{
			const TSharedPtr<FJsonObject> Handle =
				HandleValue->AsObject();
			FVector AnchorCm;
			FVector Direction;
			if (!Handle.IsValid()
				|| !ReadVec3(Handle, TEXT("anchor_ue_cm"), AnchorCm)
				|| !ReadVec3(Handle, TEXT("drag_direction_ue"),
					Direction))
			{
				continue;
			}
			const FVector WorldAnchor =
				ActorTransform.TransformPosition(AnchorCm);
			const double Along = FVector::DotProduct(
				WorldAnchor - RayOrigin, RayDirection);
			if (Along <= 0.0)
			{
				continue; // behind the camera
			}
			const double Dist = FVector::Distance(WorldAnchor,
				RayOrigin + RayDirection * Along);
			const double Metric = bOrtho
				? Dist
				: Dist * HeightPx / (2.0 * Along * TanHalfFov);
			if (Metric < BestMetric)
			{
				BestMetric = Metric;
				bFound = true;
				bFoundLocked = bLocked;
				bBestVoid = bVoid;
				for (int32 i = 0; i < 7; ++i)
				{
					BestBounds[i] = NodeBounds[i];
				}
				BestNodeId = Node->GetStringField(TEXT("node_id"));
				BestHandle = Handle->GetStringField(TEXT("handle"));
				BestKind = Handle->GetStringField(TEXT("drag_kind"));
				BestAnchor = WorldAnchor;
				BestAxis = ActorTransform
					.TransformVectorNoScale(Direction)
					.GetSafeNormal();
				// Rotate pivot: pivot_m is recipe metres; convert
				// with the same y-mirror the backend applies.
				const TSharedPtr<FJsonObject>* Pivot = nullptr;
				if (Handle->TryGetObjectField(TEXT("pivot_m"), Pivot)
					&& Pivot && (*Pivot).IsValid())
				{
					BestPivot = ActorTransform.TransformPosition(
						FVector(
							(*Pivot)->GetNumberField(TEXT("x_m"))
								* 100.0,
							-(*Pivot)->GetNumberField(TEXT("y_m"))
								* 100.0,
							AnchorCm.Z));
				}
				else
				{
					BestPivot = WorldAnchor;
				}
			}
		}
	}
	if (!bFound)
	{
		Actor->LastStatusMessage = bOrtho
			? FString::Printf(
				TEXT("Sculpt: no handle within %.0f cm of the "
					"cursor (orthographic world radius); "
					"nothing picked."), OrthoPickRadiusCm)
			: FString::Printf(
				TEXT("Sculpt: no handle within %.0f px of the "
					"cursor; nothing picked."), PickRadiusPx);
		return false;
	}
	if (bFoundLocked)
	{
		// Locked handles are pickable so the refusal names the lock.
		Actor->LastStatusMessage = FString::Printf(
			TEXT("Sculpt refused: node %s is locked; handle %s "
				"not dragged, locked element not overwritten."),
			*BestNodeId, *BestHandle);
		return true;
	}
	bDragging = true;
	LiveState = MakeShared<FLiveDragState>(
		FString::Printf(TEXT("ue-drag-%d-%s-%s"), ++DragCounter,
			*BestNodeId, *BestHandle),
		LiveIntervalMs);
	LiveState->NodeId = BestNodeId;
	LiveState->Handle = BestHandle;
	LiveState->Actor = Actor;
	DragNodeId = BestNodeId;
	DragHandle = BestHandle;
	bDragAngular = BestKind == TEXT("angular");
	GrabWorld = BestAnchor;
	DragAxisWorld = BestAxis;
	DragPivotWorld = BestPivot;
	PreviewDelta = 0.0;
	bDragVoid = bBestVoid;
	for (int32 i = 0; i < 7; ++i)
	{
		DragBounds[i] = BestBounds[i];
	}
	Actor->LastStatusMessage = FString::Printf(
		TEXT("Sculpt dragging %s.%s (ghost box + live recompile "
			"every %.0f ms; release finishes, Esc cancels and "
			"restores)."),
		*DragNodeId, *DragHandle, LiveIntervalMs);
	return true;
}

void FPartiSculptEdMode::UpdateDrag(
	FEditorViewportClient* ViewportClient, FViewport* Viewport)
{
	APartiBuildingActor* Actor = SelectedActor();
	FVector RayOrigin;
	FVector RayDirection;
	if (!bDragging || !Actor
		|| !DeprojectMouse(ViewportClient, Viewport, RayOrigin,
			RayDirection))
	{
		return;
	}
	// Drag plane through the grab point: contains the axis and
	// faces the camera as much as the axis allows (linear), or
	// horizontal (rotate). A ray parallel to the plane keeps the
	// last preview -- named in the status, never snapped to zero.
	FVector Normal;
	if (bDragAngular)
	{
		Normal = FVector::UpVector;
	}
	else
	{
		const FVector Side = FVector::CrossProduct(
			RayDirection, DragAxisWorld);
		if (Side.IsNearlyZero())
		{
			Actor->LastStatusMessage = FString::Printf(
				TEXT("Sculpt %s.%s: looking down the drag axis; "
					"delta undefined, preview kept at %+.3f."),
				*DragNodeId, *DragHandle, PreviewDelta);
			return;
		}
		Normal = FVector::CrossProduct(DragAxisWorld, Side)
			.GetSafeNormal();
	}
	const double Denom = FVector::DotProduct(RayDirection, Normal);
	if (FMath::Abs(Denom) < KINDA_SMALL_NUMBER)
	{
		Actor->LastStatusMessage = FString::Printf(
			TEXT("Sculpt %s.%s: mouse ray parallel to the drag "
				"plane; preview kept at %+.3f."),
			*DragNodeId, *DragHandle, PreviewDelta);
		return;
	}
	const double T = FVector::DotProduct(GrabWorld - RayOrigin,
		Normal) / Denom;
	const FVector Hit = RayOrigin + RayDirection * T;
	if (bDragAngular)
	{
		const FVector A = GrabWorld - DragPivotWorld;
		const FVector B = Hit - DragPivotWorld;
		if (A.Size2D() < KINDA_SMALL_NUMBER
			|| B.Size2D() < KINDA_SMALL_NUMBER)
		{
			Actor->LastStatusMessage = FString::Printf(
				TEXT("Sculpt %s.rotate: drag through the footprint "
					"centre; angle undefined, preview kept."),
				*DragNodeId);
			return;
		}
		const double CrossZ = A.X * B.Y - A.Y * B.X;
		// Negate: the backend y-mirror flips winding, so a recipe
		// CCW rotation reads clockwise in the UE xy plane.
		PreviewDelta = -FMath::RadiansToDegrees(
			FMath::Atan2(CrossZ, A.X * B.X + A.Y * B.Y));
	}
	else
	{
		PreviewDelta = FVector::DotProduct(Hit - GrabWorld,
			DragAxisWorld) / 100.0; // cm -> metres
	}
	Actor->LastStatusMessage = FString::Printf(
		TEXT("Sculpt dragging %s.%s: %+.3f %s (live pipeline "
			"offered; release finishes, Esc cancels)."),
		*DragNodeId, *DragHandle, PreviewDelta,
		bDragAngular ? TEXT("deg") : TEXT("m"));
	OfferLive(false);
}

bool FPartiSculptEdMode::DragWouldCollapse() const
{
	// Same box semantics as the ghost: a face drag shrinking a
	// dimension below the backend minimum (0.3 m) would collapse.
	double W = DragBounds[3], D = DragBounds[4], H = DragBounds[5];
	if (DragHandle == TEXT("top")) { H += PreviewDelta; }
	else if (DragHandle == TEXT("east")
		|| DragHandle == TEXT("west")) { W += PreviewDelta; }
	else if (DragHandle == TEXT("north")
		|| DragHandle == TEXT("south")) { D += PreviewDelta; }
	return FMath::Min3(W, D, H) < 0.3;
}

void FPartiSculptEdMode::OfferLive(bool bFinish)
{
	APartiBuildingActor* Actor = SelectedActor();
	if (!LiveState || !Actor)
	{
		return;
	}
	const double NowMs = FPlatformTime::Seconds() * 1000.0;
	const PartiLiveDrag::FPipelineReceipt Receipt = bFinish
		? LiveState->Pipeline.Finish(NowMs, PreviewDelta,
			DragWouldCollapse())
		: LiveState->Pipeline.Offer(NowMs, PreviewDelta,
			DragWouldCollapse());
	if (bFinish)
	{
		LiveState->bFinishRequested = true;
	}
	if (Receipt.Status
		== PartiLiveDrag::EPipelineStatus::InvalidInput)
	{
		Actor->LastStatusMessage = FString::Printf(
			TEXT("Sculpt live %s refused by name: %s; nothing "
				"sent for this offer."),
			*LiveState->DragId,
			UTF8_TO_TCHAR(Receipt.Error));
		return;
	}
	if (Receipt.bHasSendNow)
	{
		SendLiveIncrement(LiveState, Receipt.SendSeq,
			Receipt.SendDelta);
	}
	if (bFinish)
	{
		if (Receipt.bDrained)
		{
			LiveState->bResolved = true;
			Actor->LastStatusMessage = FString::Printf(
				TEXT("Sculpt %s finished drained: applied %+.3f, "
					"lost %+.3f%s."),
				*LiveState->DragId, Receipt.AppliedDeltaTotal,
				Receipt.LostDelta,
				Receipt.LostDelta == 0.0
					? TEXT(" (final position reached)")
					: TEXT(" (final position NOT reached, named)"));
		}
		else
		{
			Actor->LastStatusMessage = FString::Printf(
				TEXT("Sculpt %s finished, awaiting backend "
					"responses (in flight %+.3f, pending %+.3f%s); "
					"scene swaps only on applied seq."),
				*LiveState->DragId, Receipt.InFlightDelta,
				Receipt.PendingDelta,
				Receipt.bDivergenceCorrectionSubmitted
					? TEXT(", divergence correction submitted")
					: TEXT(""));
		}
	}
}

void FPartiSculptEdMode::SendLiveIncrement(
	const TSharedPtr<FLiveDragState>& State, int32 Seq,
	double Delta)
{
	APartiBuildingActor* Actor = State->Actor.Get();
	if (!Actor)
	{
		// Actor gone: complete as failed so the pipeline ledger
		// names the loss instead of hanging in flight.
		State->Pipeline.Complete(Seq, "failed");
		State->bResolved = true;
		return;
	}
	Actor->SculptFormNodeLive(State->NodeId, State->Handle, Delta,
		State->DragId,
		FOnPartiLiveSculptOutcome::CreateLambda(
			[State, Seq](const FString& Outcome,
				const FString& RecipeJson,
				const FString& HandlesJson,
				const FPartiHybridScene& Scene,
				const FString& Message)
			{
				const PartiLiveDrag::FPipelineReceipt Receipt =
					State->Pipeline.Complete(Seq,
						TCHAR_TO_UTF8(*Outcome));
				APartiBuildingActor* A = State->Actor.Get();
				if (Receipt.bHasSwapScene && Receipt.bSwapScene
					&& A)
				{
					// The only scene swap in the live path:
					// pipeline verdict for this seq.
					A->ApplyLiveSculptScene(Scene, RecipeJson,
						HandlesJson, State->DragId);
				}
				if (Receipt.Status == PartiLiveDrag::
						EPipelineStatus::DiscardedCancelledResponse)
				{
					State->bAwaitingCancelledResponse = false;
					if (A)
					{
						// Stateless recipe transport: a
						// discarded response never advanced
						// the stored recipe, so it owes no
						// extra inverse beyond the swapped
						// total already being restored.
						A->LastStatusMessage = FString::Printf(
							TEXT("Sculpt %s: cancelled seq %d "
								"response discarded by name; "
								"scene not swapped, no extra "
								"inverse owed (recipe never "
								"advanced)."),
							*State->DragId, Seq);
					}
					if (!State->bInversePending)
					{
						State->bResolved = true;
					}
					return;
				}
				if (Receipt.bHasSendNow)
				{
					SendLiveIncrement(State, Receipt.SendSeq,
						Receipt.SendDelta);
				}
				if (State->bFinishRequested && Receipt.bDrained)
				{
					State->bResolved = true;
					if (A)
					{
						A->LastStatusMessage = FString::Printf(
							TEXT("Sculpt %s drained: applied "
								"%+.3f, lost %+.3f%s. %s"),
							*State->DragId,
							Receipt.AppliedDeltaTotal,
							Receipt.LostDelta,
							Receipt.bFinalPositionReached
								? TEXT(" (final position "
									"reached)")
								: TEXT(" (final position NOT "
									"reached, named)"),
							*Message);
					}
				}
				else if (Outcome != TEXT("applied") && A)
				{
					A->LastStatusMessage = FString::Printf(
						TEXT("Sculpt %s seq %d %s; scene kept, "
							"lost %+.3f re-covered at finish. "
							"%s"),
						*State->DragId, Seq, *Outcome,
						Receipt.LostDelta, *Message);
				}
			}));
}

void FPartiSculptEdMode::SendLiveInverse(
	const TSharedPtr<FLiveDragState>& State, double Delta)
{
	APartiBuildingActor* Actor = State->Actor.Get();
	if (!Actor)
	{
		State->bInversePending = false;
		State->bResolved = !State->bAwaitingCancelledResponse;
		return;
	}
	State->bInversePending = true;
	Actor->SculptFormNodeLive(State->NodeId, State->Handle, Delta,
		State->DragId,
		FOnPartiLiveSculptOutcome::CreateLambda(
			[State, Delta](const FString& Outcome,
				const FString& RecipeJson,
				const FString& HandlesJson,
				const FPartiHybridScene& Scene,
				const FString& Message)
			{
				State->bInversePending = false;
				APartiBuildingActor* A = State->Actor.Get();
				if (Outcome == TEXT("applied") && A)
				{
					A->ApplyLiveSculptScene(Scene, RecipeJson,
						HandlesJson, State->DragId);
					A->LastStatusMessage = FString::Printf(
						TEXT("Sculpt %s cancelled; inverse "
							"%+.3f applied, pre-drag recipe "
							"restored."),
						*State->DragId, Delta);
				}
				else if (A)
				{
					A->LastStatusMessage = FString::Printf(
						TEXT("Sculpt %s cancelled but inverse "
							"%+.3f %s; scene NOT restored, "
							"named. %s"),
						*State->DragId, Delta, *Outcome,
						*Message);
				}
				if (!State->bAwaitingCancelledResponse)
				{
					State->bResolved = true;
				}
			}));
}

void FPartiSculptEdMode::EndDrag(bool bCommit)
{
	APartiBuildingActor* Actor = SelectedActor();
	const FString NodeId = DragNodeId;
	const FString Handle = DragHandle;
	if (!bCommit)
	{
		// Esc: cancel the pipeline and restore what actually
		// swapped. The single inverse_owed is applied-based;
		// the throttle's due-based upper bound is never added.
		bDragging = false;
		DragNodeId.Reset();
		DragHandle.Reset();
		PreviewDelta = 0.0;
		if (!Actor || !LiveState)
		{
			if (LiveState)
			{
				LiveState->bResolved = true;
			}
			return;
		}
		const PartiLiveDrag::FPipelineReceipt Receipt =
			LiveState->Pipeline.Cancel();
		LiveState->bCancelled = true;
		LiveState->bAwaitingCancelledResponse =
			Receipt.bCancelledInFlightUnknown;
		if (Receipt.bHasInverseOwed
			&& Receipt.InverseOwed != 0.0)
		{
			Actor->LastStatusMessage = FString::Printf(
				TEXT("Sculpt %s cancelled; restoring swapped "
					"total via inverse %+.3f%s."),
				*LiveState->DragId, Receipt.InverseOwed,
				Receipt.bCancelledInFlightUnknown
					? TEXT(" (one seq still in flight, its "
						"response will be discarded by name)")
					: TEXT(""));
			SendLiveInverse(LiveState, Receipt.InverseOwed);
		}
		else
		{
			Actor->LastStatusMessage = FString::Printf(
				TEXT("Sculpt drag on %s.%s cancelled; nothing "
					"swapped, nothing owed%s."),
				*NodeId, *Handle,
				Receipt.bCancelledInFlightUnknown
					? TEXT(" (in-flight response will be "
						"discarded by name)")
					: TEXT(""));
			if (!Receipt.bCancelledInFlightUnknown)
			{
				LiveState->bResolved = true;
			}
		}
		return;
	}
	// Release: finish the pipeline while PreviewDelta still
	// holds the absolute final delta -- trailing edge plus a
	// named divergence correction, never a second one-shot
	// drag on top of the live increments.
	OfferLive(true);
	bDragging = false;
	DragNodeId.Reset();
	DragHandle.Reset();
	PreviewDelta = 0.0;
}

bool FPartiSculptEdMode::InputKey(
	FEditorViewportClient* ViewportClient, FViewport* Viewport,
	FKey Key, EInputEvent Event)
{
	if (Key == EKeys::LeftMouseButton && Event == IE_Pressed
		&& !bDragging)
	{
		return BeginDrag(ViewportClient, Viewport);
	}
	if (Key == EKeys::LeftMouseButton && Event == IE_Released
		&& bDragging)
	{
		UpdateDrag(ViewportClient, Viewport);
		EndDrag(true);
		return true;
	}
	if (Key == EKeys::Escape && Event == IE_Pressed && bDragging)
	{
		EndDrag(false);
		return true;
	}
	return false;
}

bool FPartiSculptEdMode::MouseMove(
	FEditorViewportClient* ViewportClient, FViewport* Viewport,
	int32 /*X*/, int32 /*Y*/)
{
	if (!bDragging)
	{
		return false;
	}
	UpdateDrag(ViewportClient, Viewport);
	return true;
}

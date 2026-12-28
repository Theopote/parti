#include "EditorModes/PartiSculptEdMode.h"

#include "Actors/PartiBuildingActor.h"
#include "Editor.h"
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
			: (bVoid ? FLinearColor::Magenta : FLinearColor::Cyan);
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

bool FPartiSculptEdMode::DeprojectMouse(
	FEditorViewportClient* ViewportClient, FViewport* Viewport,
	FVector& OutOrigin, FVector& OutDirection) const
{
	if (!ViewportClient || !Viewport)
	{
		return false;
	}
	const FSceneView* View = ViewportClient->GetSceneView();
	if (!View)
	{
		return false;
	}
	View->DeprojectScreenToWorld(
		FVector2D(Viewport->GetMouseX(), Viewport->GetMouseY()),
		OutOrigin, OutDirection);
	return !OutDirection.IsNearlyZero();
}

bool FPartiSculptEdMode::BeginDrag(
	FEditorViewportClient* ViewportClient, FViewport* Viewport)
{
	APartiBuildingActor* Actor = SelectedActor();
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
	// Nearest anchor to the mouse ray within the explicit radius
	// (Python pick_sculpt_handle is the verified contract; here the
	// distance is point-to-ray in world centimetres).
	const FTransform ActorTransform = Actor->GetActorTransform();
	double BestDist = PickRadiusCm;
	bool bFound = false;
	bool bFoundLocked = false;
	FString BestNodeId;
	FString BestHandle;
	FString BestKind;
	FVector BestAnchor = FVector::ZeroVector;
	FVector BestAxis = FVector::ZeroVector;
	FVector BestPivot = FVector::ZeroVector;
	for (const TSharedPtr<FJsonValue>& NodeValue : *Nodes)
	{
		const TSharedPtr<FJsonObject> Node = NodeValue->AsObject();
		if (!Node.IsValid())
		{
			continue;
		}
		bool bLocked = false;
		Node->TryGetBoolField(TEXT("locked"), bLocked);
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
			if (Dist < BestDist)
			{
				BestDist = Dist;
				bFound = true;
				bFoundLocked = bLocked;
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
		Actor->LastStatusMessage = FString::Printf(
			TEXT("Sculpt: no handle within %.0f cm of the cursor; "
				"nothing picked."), PickRadiusCm);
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
	DragNodeId = BestNodeId;
	DragHandle = BestHandle;
	bDragAngular = BestKind == TEXT("angular");
	GrabWorld = BestAnchor;
	DragAxisWorld = BestAxis;
	DragPivotWorld = BestPivot;
	PreviewDelta = 0.0;
	Actor->LastStatusMessage = FString::Printf(
		TEXT("Sculpt dragging %s.%s (preview only; release sends "
			"one backend drag, Esc cancels)."),
		*DragNodeId, *DragHandle);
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
		TEXT("Sculpt dragging %s.%s: %+.3f %s (preview only; "
			"release sends one backend drag, Esc cancels)."),
		*DragNodeId, *DragHandle, PreviewDelta,
		bDragAngular ? TEXT("deg") : TEXT("m"));
}

void FPartiSculptEdMode::EndDrag(bool bCommit)
{
	APartiBuildingActor* Actor = SelectedActor();
	const FString NodeId = DragNodeId;
	const FString Handle = DragHandle;
	const double Delta = PreviewDelta;
	bDragging = false;
	DragNodeId.Reset();
	DragHandle.Reset();
	PreviewDelta = 0.0;
	if (!Actor)
	{
		return;
	}
	if (!bCommit)
	{
		Actor->LastStatusMessage = FString::Printf(
			TEXT("Sculpt drag on %s.%s cancelled; recipe untouched."),
			*NodeId, *Handle);
		return;
	}
	if (FMath::IsNearlyZero(Delta))
	{
		Actor->LastStatusMessage = FString::Printf(
			TEXT("Sculpt %s.%s ended at zero delta; nothing sent "
				"to the backend."), *NodeId, *Handle);
		return;
	}
	// One backend round trip on release, through the same entry the
	// details panel uses; rejected/noop receipts name themselves
	// there and leave the scene untouched.
	Actor->SculptNodeId = NodeId;
	Actor->SculptHandle = Handle;
	Actor->SculptDelta = static_cast<float>(Delta);
	Actor->SculptFormNode();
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

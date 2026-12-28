#include "EditorModes/PartiSculptEdMode.h"

#include "Actors/PartiBuildingActor.h"
#include "Editor.h"
#include "Engine/Selection.h"
#include "PrimitiveDrawInterface.h"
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
} // namespace

void FPartiSculptEdMode::Render(const FSceneView* /*View*/,
	FViewport* /*Viewport*/, FPrimitiveDrawInterface* PDI)
{
	// drag input is the next WP-6 step: this Render only proves the
	// manifest anchors land on the faces they drag, on a real
	// machine, before mouse handling is wired to SculptFormNode.
	if (!GEditor || !PDI)
	{
		return;
	}
	APartiBuildingActor* Actor = Cast<APartiBuildingActor>(
		GEditor->GetSelectedActors()->GetTop(
			APartiBuildingActor::StaticClass()));
	if (!Actor || Actor->LastSculptHandlesJson.IsEmpty())
	{
		// No manifest (nothing compiled yet, or an older backend):
		// draw nothing. The actor status already names which.
		return;
	}
	TSharedPtr<FJsonObject> Root;
	if (!FJsonSerializer::Deserialize(
			TJsonReaderFactory<>::Create(Actor->LastSculptHandlesJson),
			Root)
		|| !Root.IsValid())
	{
		return;
	}
	const TArray<TSharedPtr<FJsonValue>>* Nodes = nullptr;
	if (!Root->TryGetArrayField(TEXT("nodes"), Nodes) || !Nodes)
	{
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
			PDI->DrawPoint(WorldAnchor, Color, 10.0f,
				SDPG_Foreground);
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

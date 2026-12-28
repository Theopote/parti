#include "Data/PartiHybridParser.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
	bool ParseVec3(const TArray<TSharedPtr<FJsonValue>>& Arr, FVector& OutVec)
	{
		if (Arr.Num() != 3)
		{
			return false;
		}
		OutVec = FVector(Arr[0]->AsNumber(), Arr[1]->AsNumber(), Arr[2]->AsNumber());
		return true;
	}

	bool ParseVec2(const TArray<TSharedPtr<FJsonValue>>& Arr, FVector2D& OutVec)
	{
		if (Arr.Num() != 2)
		{
			return false;
		}
		OutVec = FVector2D(Arr[0]->AsNumber(), Arr[1]->AsNumber());
		return true;
	}
}

bool FPartiHybridParser::ParseSceneJson(const FString& JsonString, FPartiHybridScene& OutScene, TArray<FString>& OutErrors)
{
	OutScene = FPartiHybridScene();
	OutErrors.Reset();

	TSharedPtr<FJsonObject> Root;
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(JsonString);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
	{
		OutErrors.Add(TEXT("Failed to deserialize JSON document."));
		return false;
	}

	// Increment 119: deliberation chain text lives in the
	// design response envelope beside "scene", not inside the
	// scene document. Absent (older backend / non-design
	// route) leaves it empty; nothing is invented here.
	Root->TryGetStringField(TEXT("deliberation_trace_text"),
		OutScene.DeliberationTraceText);

	// Allow both direct scene documents and HTTP response envelopes {"scene": {...}}
	const TSharedPtr<FJsonObject>* SceneObjPtr = nullptr;
	TSharedPtr<FJsonObject> SceneObj = Root;
	if (Root->TryGetObjectField(TEXT("scene"), SceneObjPtr) && SceneObjPtr && SceneObjPtr->IsValid())
	{
		SceneObj = *SceneObjPtr;
	}

	if (!SceneObj->TryGetStringField(TEXT("schema_version"), OutScene.SchemaVersion) ||
		OutScene.SchemaVersion != ExpectedSchemaVersion)
	{
		OutErrors.Add(FString::Printf(
			TEXT("Unsupported or missing schema_version '%s' (expected '%s')."),
			*OutScene.SchemaVersion, ExpectedSchemaVersion));
		return false;
	}

	SceneObj->TryGetStringField(TEXT("frame"), OutScene.Frame);
	SceneObj->TryGetStringField(TEXT("scene_name"), OutScene.SceneName);

	// Channel A: shells
	const TArray<TSharedPtr<FJsonValue>>* ShellsArr = nullptr;
	if (SceneObj->TryGetArrayField(TEXT("shells"), ShellsArr) && ShellsArr)
	{
		for (const TSharedPtr<FJsonValue>& ShellVal : *ShellsArr)
		{
			const TSharedPtr<FJsonObject> SObj = ShellVal->AsObject();
			if (!SObj.IsValid()) continue;

			FPartiShellMesh Shell;
			SObj->TryGetStringField(TEXT("id"), Shell.Id);
			SObj->TryGetStringField(TEXT("building_id"), Shell.BuildingId);
			SObj->TryGetStringField(TEXT("style_id"), Shell.StyleId);

			const TArray<TSharedPtr<FJsonValue>>* VertsArr = nullptr;
			if (SObj->TryGetArrayField(TEXT("vertices_cm"), VertsArr) && VertsArr)
			{
				Shell.VerticesCm.Reserve(VertsArr->Num());
				for (const TSharedPtr<FJsonValue>& VVal : *VertsArr)
				{
					FVector Pt;
					if (ParseVec3(VVal->AsArray(), Pt))
					{
						Shell.VerticesCm.Add(Pt);
					}
					else
					{
						OutErrors.Add(FString::Printf(TEXT("Shell '%s' has malformed vertex."), *Shell.Id));
					}
				}
			}

			const TArray<TSharedPtr<FJsonValue>>* FacesArr = nullptr;
			if (SObj->TryGetArrayField(TEXT("faces"), FacesArr) && FacesArr)
			{
				Shell.Faces.Reserve(FacesArr->Num());
				for (const TSharedPtr<FJsonValue>& FVal : *FacesArr)
				{
					const TSharedPtr<FJsonObject> FObj = FVal->AsObject();
					if (!FObj.IsValid()) continue;

					FPartiShellFace Face;
					FObj->TryGetStringField(TEXT("kind"), Face.Kind);
					FObj->TryGetStringField(TEXT("semantic_id"), Face.SemanticId);
					FObj->TryGetNumberField(TEXT("material_slot"), Face.MaterialSlot);

					const TArray<TSharedPtr<FJsonValue>>* IdxArr = nullptr;
					if (FObj->TryGetArrayField(TEXT("vertices"), IdxArr) && IdxArr)
					{
						for (const TSharedPtr<FJsonValue>& IV : *IdxArr)
						{
							Face.Vertices.Add(static_cast<int32>(IV->AsNumber()));
						}
					}
					Shell.Faces.Add(MoveTemp(Face));
				}
			}
			OutScene.Shells.Add(MoveTemp(Shell));
		}
	}

	// Channel B: sweeps
	const TArray<TSharedPtr<FJsonValue>>* SweepsArr = nullptr;
	if (SceneObj->TryGetArrayField(TEXT("sweeps"), SweepsArr) && SweepsArr)
	{
		for (const TSharedPtr<FJsonValue>& SwVal : *SweepsArr)
		{
			const TSharedPtr<FJsonObject> SwObj = SwVal->AsObject();
			if (!SwObj.IsValid()) continue;

			FPartiProfileSweep Sweep;
			SwObj->TryGetStringField(TEXT("id"), Sweep.Id);
			SwObj->TryGetStringField(TEXT("building_id"), Sweep.BuildingId);
			SwObj->TryGetStringField(TEXT("kind"), Sweep.Kind);
			SwObj->TryGetStringField(TEXT("semantic_id"), Sweep.SemanticId);
			SwObj->TryGetNumberField(TEXT("material_slot"), Sweep.MaterialSlot);
			SwObj->TryGetBoolField(TEXT("closed_path"), Sweep.bClosedPath);

			const TArray<TSharedPtr<FJsonValue>>* PathArr = nullptr;
			if (SwObj->TryGetArrayField(TEXT("path_cm"), PathArr) && PathArr)
			{
				for (const TSharedPtr<FJsonValue>& PVal : *PathArr)
				{
					FVector Pt;
					if (ParseVec3(PVal->AsArray(), Pt))
					{
						Sweep.PathCm.Add(Pt);
					}
				}
			}

			const TArray<TSharedPtr<FJsonValue>>* ProfArr = nullptr;
			if (SwObj->TryGetArrayField(TEXT("profile_2d_cm"), ProfArr) && ProfArr)
			{
				for (const TSharedPtr<FJsonValue>& PVal : *ProfArr)
				{
					FVector2D Pt;
					if (ParseVec2(PVal->AsArray(), Pt))
					{
						Sweep.Profile2DCm.Add(Pt);
					}
				}
			}
			OutScene.Sweeps.Add(MoveTemp(Sweep));
		}
	}

	// Channel C: kit instances
	const TArray<TSharedPtr<FJsonValue>>* InstArr = nullptr;
	if (SceneObj->TryGetArrayField(TEXT("instances"), InstArr) && InstArr)
	{
		for (const TSharedPtr<FJsonValue>& IVal : *InstArr)
		{
			const TSharedPtr<FJsonObject> IObj = IVal->AsObject();
			if (!IObj.IsValid()) continue;

			FPartiKitInstance Inst;
			IObj->TryGetStringField(TEXT("id"), Inst.Id);
			IObj->TryGetStringField(TEXT("building_id"), Inst.BuildingId);
			IObj->TryGetStringField(TEXT("semantic_role"), Inst.SemanticRole);
			IObj->TryGetStringField(TEXT("kit_tag"), Inst.KitTag);
			IObj->TryGetStringField(TEXT("style_id"), Inst.StyleId);
			IObj->TryGetNumberField(TEXT("material_slot"), Inst.MaterialSlot);
			IObj->TryGetStringField(TEXT("semantic_id"), Inst.SemanticId);

			const TArray<TSharedPtr<FJsonValue>>* LocArr = nullptr;
			if (IObj->TryGetArrayField(TEXT("location_cm"), LocArr) && LocArr)
			{
				ParseVec3(*LocArr, Inst.LocationCm);
			}
			const TArray<TSharedPtr<FJsonValue>>* RotArr = nullptr;
			if (IObj->TryGetArrayField(TEXT("rotation_deg"), RotArr) && RotArr && RotArr->Num() == 3)
			{
				Inst.RotationDeg = FRotator((*RotArr)[0]->AsNumber(), (*RotArr)[1]->AsNumber(), (*RotArr)[2]->AsNumber());
			}
			const TArray<TSharedPtr<FJsonValue>>* BndArr = nullptr;
			if (IObj->TryGetArrayField(TEXT("target_bounds_cm"), BndArr) && BndArr)
			{
				ParseVec3(*BndArr, Inst.TargetBoundsCm);
			}
			OutScene.Instances.Add(MoveTemp(Inst));
		}
	}

	// Material palettes per StyleDNA
	const TSharedPtr<FJsonObject>* PalettesObj = nullptr;
	if (SceneObj->TryGetObjectField(TEXT("material_palettes"), PalettesObj) && PalettesObj && PalettesObj->IsValid())
	{
		for (const auto& Pair : (*PalettesObj)->Values)
		{
			const TSharedPtr<FJsonObject> PObj = Pair.Value->AsObject();
			if (!PObj.IsValid()) continue;
			FPartiMaterialPalette Pal;
			PObj->TryGetStringField(TEXT("wall"), Pal.Wall);
			PObj->TryGetStringField(TEXT("roof"), Pal.Roof);
			PObj->TryGetStringField(TEXT("floor"), Pal.Floor);
			PObj->TryGetStringField(TEXT("accent"), Pal.Accent);
			OutScene.MaterialPalettes.Add(FString(Pair.Key), MoveTemp(Pal));
		}
	}

	// Degradations
	const TArray<TSharedPtr<FJsonValue>>* DegArr = nullptr;
	if (SceneObj->TryGetArrayField(TEXT("degradations"), DegArr) && DegArr)
	{
		for (const TSharedPtr<FJsonValue>& DVal : *DegArr)
		{
			const TSharedPtr<FJsonObject> DObj = DVal->AsObject();
			if (!DObj.IsValid()) continue;
			FPartiDegradation Deg;
			DObj->TryGetStringField(TEXT("kind"), Deg.Kind);
			DObj->TryGetStringField(TEXT("element_id"), Deg.ElementId);
			DObj->TryGetStringField(TEXT("detail"), Deg.Detail);
			OutScene.Degradations.Add(MoveTemp(Deg));
		}
	}

	return OutErrors.Num() == 0;
}

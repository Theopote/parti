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

	// Increment 120: TectonicKit bindings per style. Absent on
	// older backends — left empty, never invented; the compiler
	// names its heuristic fallback in that case. Malformed
	// entries are skipped by shape, not repaired into plausible
	// materials.
	const TSharedPtr<FJsonObject>* KitsObj = nullptr;
	if (SceneObj->TryGetObjectField(TEXT("tectonic_kits"), KitsObj) && KitsObj && KitsObj->IsValid())
	{
		for (const auto& Pair : (*KitsObj)->Values)
		{
			const TSharedPtr<FJsonObject> KitObj = Pair.Value->AsObject();
			if (!KitObj.IsValid()) continue;
			const TSharedPtr<FJsonObject>* AppObj = nullptr;
			if (!KitObj->TryGetObjectField(TEXT("ue_mid_application"), AppObj) || !AppObj || !AppObj->IsValid()) continue;
			const TArray<TSharedPtr<FJsonValue>>* SlotsArr = nullptr;
			if (!(*AppObj)->TryGetArrayField(TEXT("slots"), SlotsArr) || !SlotsArr) continue;
			TArray<FPartiTectonicBinding> Bindings;
			for (const TSharedPtr<FJsonValue>& SVal : *SlotsArr)
			{
				const TSharedPtr<FJsonObject> SObj = SVal->AsObject();
				if (!SObj.IsValid()) continue;
				FPartiTectonicBinding B;
				double SlotNum = -1.0;
				if (!SObj->TryGetNumberField(TEXT("slot"), SlotNum)) continue;
				B.Slot = static_cast<int32>(SlotNum);
				SObj->TryGetStringField(TEXT("semantic"), B.Semantic);
				SObj->TryGetStringField(TEXT("source"), B.Source);
				// Increment 156: declared external asset path.
				// Absent/null on older backends or unmapped
				// slots; TryGetStringField then fails and the
				// path stays empty (kit fallback, named by
				// the compiler), never invented here.
				SObj->TryGetStringField(TEXT("external_asset_path"), B.ExternalAssetPath);
				SObj->TryGetBoolField(TEXT("transparent"), B.bTransparent);
				const TSharedPtr<FJsonObject>* ReqObj = nullptr;
				if (SObj->TryGetObjectField(TEXT("requested"), ReqObj) && ReqObj && ReqObj->IsValid())
				{
					const TArray<TSharedPtr<FJsonValue>>* ColArr = nullptr;
					if ((*ReqObj)->TryGetArrayField(TEXT("Color"), ColArr) && ColArr && ColArr->Num() == 3)
					{
						B.Color = FLinearColor(
								static_cast<float>((*ColArr)[0]->AsNumber()),
								static_cast<float>((*ColArr)[1]->AsNumber()),
								static_cast<float>((*ColArr)[2]->AsNumber()));
					}
					double Num = 0.0;
					if ((*ReqObj)->TryGetNumberField(TEXT("Roughness"), Num)) B.Roughness = static_cast<float>(Num);
					if ((*ReqObj)->TryGetNumberField(TEXT("Metallic"), Num)) B.Metallic = static_cast<float>(Num);
				}
				// Increment 140: master-material values for the
				// pending parameters. Absent on older backends;
				// left unset (bHasMasterMaterialValues=false),
				// never defaulted into plausible numbers.
				const TSharedPtr<FJsonObject>* MMObj = nullptr;
				if (SObj->TryGetObjectField(TEXT("master_material_values"), MMObj) && MMObj && MMObj->IsValid())
				{
					double MMNum = 0.0;
					bool bAny = false;
					if ((*MMObj)->TryGetNumberField(TEXT("TriplanarTileM"), MMNum)) { B.TriplanarTileM = static_cast<float>(MMNum); bAny = true; }
					if ((*MMObj)->TryGetNumberField(TEXT("NormalStrength"), MMNum)) { B.NormalStrength = static_cast<float>(MMNum); bAny = true; }
					if ((*MMObj)->TryGetNumberField(TEXT("WeatheringSusceptibility"), MMNum)) { B.WeatheringSusceptibility = static_cast<float>(MMNum); bAny = true; }
					if ((*MMObj)->TryGetNumberField(TEXT("IOR"), MMNum)) { B.IOR = static_cast<float>(MMNum); B.bHasIOR = true; bAny = true; }
					// Opacity is null in the payload by design
					// (no kit value); TryGetNumberField on it
					// fails and nothing is invented.
					B.bHasMasterMaterialValues = bAny;
				}
				const TArray<TSharedPtr<FJsonValue>>* PendArr = nullptr;
				if (SObj->TryGetArrayField(TEXT("pending_master_material_params"), PendArr) && PendArr)
				{
					for (const TSharedPtr<FJsonValue>& PVal : *PendArr)
					{
						B.PendingParams.Add(PVal->AsString());
					}
				}
				Bindings.Add(MoveTemp(B));
			}
			if (Bindings.Num() > 0)
			{
				OutScene.TectonicKits.Add(FString(Pair.Key), MoveTemp(Bindings));
			}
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

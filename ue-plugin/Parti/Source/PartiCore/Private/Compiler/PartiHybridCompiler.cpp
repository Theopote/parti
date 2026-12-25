#include "Compiler/PartiHybridCompiler.h"
#include "PartiCoreModule.h"

#include "Components/DynamicMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "DynamicMesh/MeshNormals.h"
#include "GeometryScript/MeshPrimitiveFunctions.h"
#include "GeometryScript/MeshUVFunctions.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "UDynamicMesh.h"

using namespace UE::Geometry;

namespace
{
	TArray<FTransform> BuildSweepFrames(const TArray<FVector>& Path, bool bClosed)
	{
		TArray<FTransform> Frames;
		const int32 N = Path.Num();
		if (N < 2) return Frames;

		Frames.Reserve(N + (bClosed ? 1 : 0));
		for (int32 i = 0; i < N; ++i)
		{
			const FVector Curr = Path[i];
			const FVector Next = Path[(i + 1) % N];
			const FVector Prev = Path[(i - 1 + N) % N];
			FVector Dir;
			if (!bClosed && i == 0) Dir = (Next - Curr).GetSafeNormal();
			else if (!bClosed && i == N - 1) Dir = (Curr - Prev).GetSafeNormal();
			else Dir = ((Next - Curr).GetSafeNormal() + (Curr - Prev).GetSafeNormal()).GetSafeNormal();

			if (Dir.IsNearlyZero()) Dir = FVector::ForwardVector;
			const FQuat Rot = FRotationMatrix::MakeFromZ(Dir).ToQuat();
			Frames.Add(FTransform(Rot, Curr, FVector::OneVector));
		}
		if (bClosed && N >= 2)
		{
			Frames.Add(Frames[0]);
		}
		return Frames;
	}

	/** Append an oriented box directly into FDynamicMesh3 with explicit MaterialID. */
	void AppendOrientedBox(
		FDynamicMesh3& Mesh,
		FDynamicMeshMaterialAttribute* MatAttr,
		const FTransform& Frame,
		const FVector& LocalCenter,
		const FVector& HalfExtents,
		int32 MaterialSlot,
		int32& OutTriangles)
	{
		const FVector Signs[8] = {
			{-1,-1,-1}, {+1,-1,-1}, {+1,+1,-1}, {-1,+1,-1},
			{-1,-1,+1}, {+1,-1,+1}, {+1,+1,+1}, {-1,+1,+1},
		};
		int32 V[8];
		for (int32 i = 0; i < 8; ++i)
		{
			const FVector LocalPt = LocalCenter + Signs[i] * HalfExtents;
			const FVector WorldPt = Frame.TransformPosition(LocalPt);
			V[i] = Mesh.AppendVertex(FVector3d(WorldPt.X, WorldPt.Y, WorldPt.Z));
		}
		static const int32 Quads[6][4] = {
			{0, 1, 2, 3}, // -Z
			{4, 7, 6, 5}, // +Z
			{0, 4, 5, 1}, // -Y
			{2, 6, 7, 3}, // +Y
			{0, 3, 7, 4}, // -X
			{1, 5, 6, 2}, // +X
		};
		for (int32 q = 0; q < 6; ++q)
		{
			const int32 T1 = Mesh.AppendTriangle(V[Quads[q][0]], V[Quads[q][1]], V[Quads[q][2]]);
			const int32 T2 = Mesh.AppendTriangle(V[Quads[q][0]], V[Quads[q][2]], V[Quads[q][3]]);
			if (T1 >= 0) { if (MatAttr) MatAttr->SetValue(T1, MaterialSlot); ++OutTriangles; }
			if (T2 >= 0) { if (MatAttr) MatAttr->SetValue(T2, MaterialSlot); ++OutTriangles; }
		}
	}

	/** Map semantic StyleDNA material names to authentic architectural linear RGB colors. */
	FLinearColor SemanticMaterialColor(const FString& Name, int32 SlotFallback)
	{
		const FString Low = Name.ToLower();
		if (Low.Contains(TEXT("lime")) || Low.Contains(TEXT("white"))) return FLinearColor(0.84f, 0.81f, 0.75f);
		if (Low.Contains(TEXT("stucco"))) return FLinearColor(0.76f, 0.59f, 0.42f);
		if (Low.Contains(TEXT("terracotta"))) return FLinearColor(0.54f, 0.21f, 0.12f);
		if (Low.Contains(TEXT("clay")) || Low.Contains(TEXT("ibushi")) || Low.Contains(TEXT("slate"))) return FLinearColor(0.14f, 0.16f, 0.19f);
		if (Low.Contains(TEXT("standing_seam"))) return FLinearColor(0.22f, 0.25f, 0.28f);
		if (Low.Contains(TEXT("exposed_concrete")) || Low.Contains(TEXT("polished_concrete"))) return FLinearColor(0.45f, 0.46f, 0.45f);
		if (Low.Contains(TEXT("charred")) || Low.Contains(TEXT("dark_cedar")) || Low.Contains(TEXT("dark_timber"))) return FLinearColor(0.11f, 0.07f, 0.05f);
		if (Low.Contains(TEXT("aged_timber")) || Low.Contains(TEXT("cedar")) || Low.Contains(TEXT("timber")) || Low.Contains(TEXT("oak")) || Low.Contains(TEXT("pine")) || Low.Contains(TEXT("hinoki"))) return FLinearColor(0.42f, 0.26f, 0.14f);
		if (Low.Contains(TEXT("limestone")) || Low.Contains(TEXT("travertine"))) return FLinearColor(0.72f, 0.67f, 0.56f);
		if (Low.Contains(TEXT("bronze"))) return FLinearColor(0.35f, 0.25f, 0.14f);
		if (Low.Contains(TEXT("steel"))) return FLinearColor(0.08f, 0.09f, 0.10f);
		if (Low.Contains(TEXT("glass"))) return FLinearColor(0.28f, 0.48f, 0.62f);

		switch (SlotFallback)
		{
		case 0: return FLinearColor(0.55f, 0.53f, 0.49f); // slab
		case 1: return FLinearColor(0.80f, 0.78f, 0.74f); // wall
		case 2: return FLinearColor(0.32f, 0.54f, 0.68f); // glass
		case 3: return FLinearColor(0.20f, 0.22f, 0.25f); // roof
		default: return FLinearColor(0.24f, 0.17f, 0.12f); // trim
		}
	}

	UMaterialInstanceDynamic* CreateTintedMaterial(UObject* Outer, UMaterialInterface* BaseMat, const FLinearColor& Color)
	{
		if (!BaseMat) return nullptr;
		UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(BaseMat, Outer);
		if (MID)
		{
			MID->SetVectorParameterValue(TEXT("Color"), Color);
		}
		return MID;
	}
}

FPartiCompileReceipt FPartiHybridCompiler::CompileSceneToActor(
	AActor* OwnerActor,
	UDynamicMeshComponent* ShellMeshComp,
	const FPartiHybridScene& Scene,
	const UPartiTectonicKitDataAsset* KitAsset,
	TArray<TObjectPtr<UInstancedStaticMeshComponent>>& OutISMComponents,
	TArray<TObjectPtr<UPointLightComponent>>* OutAccentLights,
	bool bSpawnAccentLights)
{
	const double StartTime = FPlatformTime::Seconds();
	FPartiCompileReceipt Receipt;

	if (!OwnerActor || !ShellMeshComp)
	{
		Receipt.Warnings.Add(TEXT("Invalid OwnerActor or ShellMeshComp."));
		return Receipt;
	}

	UDynamicMesh* DynMesh = ShellMeshComp->GetDynamicMesh();
	if (!DynMesh)
	{
		Receipt.Warnings.Add(TEXT("ShellMeshComp has no UDynamicMesh."));
		return Receipt;
	}

	// Clear previous dynamic mesh, ISMs, and accent lights
	DynMesh->Reset();
	for (UInstancedStaticMeshComponent* OldISM : OutISMComponents)
	{
		if (OldISM)
		{
			OldISM->DestroyComponent();
		}
	}
	OutISMComponents.Reset();
	if (OutAccentLights)
	{
		for (UPointLightComponent* OldLight : *OutAccentLights)
		{
			if (OldLight)
			{
				OldLight->DestroyComponent();
			}
		}
		OutAccentLights->Reset();
	}

	// Collect instances that have no custom KitAsset mesh and should compile as
	// crisp procedural architectural assemblies (windows, doors, slatted louvers).
	TArray<const FPartiKitInstance*> ProceduralAssemblies;
	TMap<FString, TArray<const FPartiKitInstance*>> ISMGroupedByTag;

	for (const FPartiKitInstance& Inst : Scene.Instances)
	{
		if (Inst.SemanticRole == TEXT("accent_light"))
		{
			continue; // Lighting anchors do not emit solid geometry
		}
		const bool bHasCustomMesh = KitAsset && KitAsset->KitMeshes.Contains(Inst.KitTag) && KitAsset->KitMeshes[Inst.KitTag] != nullptr;
		if (!bHasCustomMesh && (
			Inst.SemanticRole == TEXT("window_assembly") ||
			Inst.SemanticRole == TEXT("door_assembly") ||
			Inst.SemanticRole == TEXT("shading_louver") ||
			Inst.SemanticRole == TEXT("balcony_railing") ||
			Inst.SemanticRole == TEXT("eave_bracket")))
		{
			ProceduralAssemblies.Add(&Inst);
		}
		else
		{
			ISMGroupedByTag.FindOrAdd(Inst.KitTag).Add(&Inst);
		}
	}

	// -----------------------------------------------------------------
	// Channel A: Continuous Structural Shells + Procedural Architectural Assemblies
	// -----------------------------------------------------------------
	DynMesh->EditMesh([&](FDynamicMesh3& Mesh)
	{
		Mesh.EnableAttributes();
		Mesh.Attributes()->EnableMaterialID();
		FDynamicMeshMaterialAttribute* MatAttr = Mesh.Attributes()->GetMaterialID();

		for (const FPartiShellMesh& Shell : Scene.Shells)
		{
			TArray<int32> VertMap;
			VertMap.Reserve(Shell.VerticesCm.Num());
			for (const FVector& V : Shell.VerticesCm)
			{
				VertMap.Add(Mesh.AppendVertex(FVector3d(V.X, V.Y, V.Z)));
			}

			for (const FPartiShellFace& Face : Shell.Faces)
			{
				const int32 NumIdx = Face.Vertices.Num();
				if (NumIdx < 3) continue;

				const int32 V0 = Face.Vertices[0];
				if (!VertMap.IsValidIndex(V0)) continue;

				for (int32 i = 1; i + 1 < NumIdx; ++i)
				{
					const int32 V1 = Face.Vertices[i];
					const int32 V2 = Face.Vertices[i + 1];
					if (!VertMap.IsValidIndex(V1) || !VertMap.IsValidIndex(V2)) continue;

					const int32 Tid = Mesh.AppendTriangle(VertMap[V0], VertMap[V1], VertMap[V2]);
					if (Tid >= 0)
					{
						if (MatAttr)
						{
							MatAttr->SetValue(Tid, FMath::Clamp(Face.MaterialSlot, 0, 4));
						}
						++Receipt.ShellTriangles;
					}
				}
			}
		}

		// Procedural architectural assemblies (frames, mullions, recessed glass, slatted louvers)
		for (const FPartiKitInstance* Inst : ProceduralAssemblies)
		{
			const double W = FMath::Max(20.0, Inst->TargetBoundsCm.X);
			const double D = FMath::Max(8.0, Inst->TargetBoundsCm.Y);
			const double H = FMath::Max(20.0, Inst->TargetBoundsCm.Z);
			const FTransform Frame(Inst->RotationDeg, Inst->LocationCm, FVector::OneVector);

			if (Inst->SemanticRole == TEXT("window_assembly"))
			{
				const double Frm = 6.0;
				// Left & right jambs, head, projecting sill (slot 4 = trim)
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(-W * 0.5 + Frm * 0.5, 0, H * 0.5), FVector(Frm * 0.5, D * 0.45, H * 0.5), 4, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(+W * 0.5 - Frm * 0.5, 0, H * 0.5), FVector(Frm * 0.5, D * 0.45, H * 0.5), 4, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, 0, H - Frm * 0.5), FVector(W * 0.5, D * 0.45, Frm * 0.5), 4, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, 0, Frm * 0.5), FVector(W * 0.5 + 4.0, D * 0.62, Frm * 0.6), 4, Receipt.ShellTriangles);
				// Center mullion
				if (W >= 110.0)
				{
					AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, 0, H * 0.5), FVector(2.5, D * 0.30, H * 0.5 - Frm), 4, Receipt.ShellTriangles);
				}
				// Recessed glass pane (slot 2 = glass)
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, 0, H * 0.5), FVector(W * 0.5 - Frm, 1.5, H * 0.5 - Frm), 2, Receipt.ShellTriangles);
				++Receipt.InstancesPlaced;
			}
			else if (Inst->SemanticRole == TEXT("door_assembly"))
			{
				const double Frm = 7.0;
				// Door jambs + head (open walkthrough for interior doors!)
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(-W * 0.5 + Frm * 0.5, 0, H * 0.5), FVector(Frm * 0.5, D * 0.55, H * 0.5), 4, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(+W * 0.5 - Frm * 0.5, 0, H * 0.5), FVector(Frm * 0.5, D * 0.55, H * 0.5), 4, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, 0, H - Frm * 0.5), FVector(W * 0.5, D * 0.55, Frm * 0.5), 4, Receipt.ShellTriangles);
				if (Inst->KitTag == TEXT("door_entrance"))
				{
					// Glazed architectural entrance transom + lower kick panel
					AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, 0, H * 0.85), FVector(W * 0.5 - Frm, 2.0, H * 0.12), 2, Receipt.ShellTriangles);
				}
				++Receipt.InstancesPlaced;
			}
			else if (Inst->SemanticRole == TEXT("shading_louver"))
			{
				const int32 NumSlats = FMath::Clamp(FMath::RoundToInt(W / 18.0), 4, 12);
				for (int32 s = 0; s < NumSlats; ++s)
				{
					const double U = -W * 0.45 + (W * 0.90) * (static_cast<double>(s) / FMath::Max(1, NumSlats - 1));
					AppendOrientedBox(Mesh, MatAttr, Frame, FVector(U, 0, H * 0.5), FVector(1.8, D * 0.5, H * 0.5), 4, Receipt.ShellTriangles);
				}
				++Receipt.InstancesPlaced;
			}
			else if (Inst->SemanticRole == TEXT("balcony_railing"))
			{
				// Front & side top handrails + posts + glass balustrade panel
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, 0, H - 3.0), FVector(W * 0.5, 3.5, 3.0), 4, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(-W * 0.5, -D * 0.5, H - 3.0), FVector(3.5, D * 0.5, 3.0), 4, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(+W * 0.5, -D * 0.5, H - 3.0), FVector(3.5, D * 0.5, 3.0), 4, Receipt.ShellTriangles);
				// Corner posts
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(-W * 0.5, 0, H * 0.5), FVector(3.5, 3.5, H * 0.5), 4, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(+W * 0.5, 0, H * 0.5), FVector(3.5, 3.5, H * 0.5), 4, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, 0, H * 0.5), FVector(3.0, 3.0, H * 0.5), 4, Receipt.ShellTriangles);
				// Glass balustrade front & sides
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, 0, H * 0.48), FVector(W * 0.5 - 4.0, 1.5, H * 0.42), 2, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(-W * 0.5, -D * 0.5, H * 0.48), FVector(1.5, D * 0.5 - 4.0, H * 0.42), 2, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(+W * 0.5, -D * 0.5, H * 0.48), FVector(1.5, D * 0.5 - 4.0, H * 0.42), 2, Receipt.ShellTriangles);
				++Receipt.InstancesPlaced;
			}
			else if (Inst->SemanticRole == TEXT("eave_bracket"))
			{
				// 3-tier stepped East Asian dougong / corbel bracket supporting deep eaves
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, 0, H * 0.2), FVector(W * 0.30, D * 0.25, H * 0.16), 4, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, 0, H * 0.52), FVector(W * 0.42, D * 0.38, H * 0.16), 4, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, 0, H * 0.84), FVector(W * 0.50, D * 0.50, H * 0.16), 4, Receipt.ShellTriangles);
				++Receipt.InstancesPlaced;
			}
		}

		FMeshNormals::QuickRecomputeOverlayNormals(Mesh);
	}, EDynamicMeshChangeType::GeneralEdit, EDynamicMeshAttributeChangeFlags::Unknown, false);

	// -----------------------------------------------------------------
	// Channel B: Parametric Profile Sweeps -> GeometryScript AppendSweepPolygon
	// -----------------------------------------------------------------
	FGeometryScriptPrimitiveOptions SweepOpts;
	SweepOpts.PolygroupMode = EGeometryScriptPrimitivePolygroupMode::PerFace;
	SweepOpts.bFlipOrientation = false;

	for (const FPartiProfileSweep& Sweep : Scene.Sweeps)
	{
		if (Sweep.PathCm.Num() < 2 || Sweep.Profile2DCm.Num() < 3) continue;
		TArray<FTransform> Frames = BuildSweepFrames(Sweep.PathCm, Sweep.bClosedPath);
		if (Frames.Num() < 2) continue;

		UGeometryScriptLibrary_MeshPrimitiveFunctions::AppendSweepPolygon(
			DynMesh,
			SweepOpts,
			FTransform::Identity,
			Sweep.Profile2DCm,
			Frames,
			Sweep.bClosedPath,
			!Sweep.bClosedPath);
		++Receipt.SweepsBuilt;
	}

	// World-scale architectural Box UVs (1m = 100cm tiling) for PBR materials
	const FTransform UVBoxTransform(FQuat::Identity, FVector::ZeroVector, FVector(100.0, 100.0, 100.0));
	UGeometryScriptLibrary_MeshUVFunctions::SetMeshUVsFromBoxProjection(
		DynMesh,
		0,
		UVBoxTransform,
		FGeometryScriptMeshSelection());

	ShellMeshComp->NotifyMeshUpdated();

	// -----------------------------------------------------------------
	// Style-Aware 5-Slot Architectural Materials (KitAsset overrides auto-MIDs)
	// -----------------------------------------------------------------
	FPartiMaterialPalette ActivePal;
	for (const auto& Pair : Scene.MaterialPalettes)
	{
		ActivePal = Pair.Value;
		break;
	}
	UMaterialInterface* BaseShapeMat = LoadObject<UMaterialInterface>(
		nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));

	const FString SlotSemanticNames[5] = {
		ActivePal.Floor, ActivePal.Wall, TEXT("glass"), ActivePal.Roof, ActivePal.Accent
	};

	TArray<UMaterialInterface*> ResolvedSlotMats;
	ResolvedSlotMats.SetNumZeroed(5);
	for (int32 SlotIdx = 0; SlotIdx < 5; ++SlotIdx)
	{
		UMaterialInterface* ChosenMat = nullptr;
		if (KitAsset)
		{
			if (const TObjectPtr<UMaterialInterface>* MatPtr = KitAsset->SlotMaterials.Find(SlotIdx))
			{
				ChosenMat = MatPtr->Get();
			}
		}
		if (!ChosenMat && BaseShapeMat)
		{
			ChosenMat = CreateTintedMaterial(OwnerActor, BaseShapeMat, SemanticMaterialColor(SlotSemanticNames[SlotIdx], SlotIdx));
		}
		ResolvedSlotMats[SlotIdx] = ChosenMat;
		if (ChosenMat)
		{
			ShellMeshComp->SetMaterial(SlotIdx, ChosenMat);
		}
	}

	// -----------------------------------------------------------------
	// Channel C: Tectonic Kit Instances -> InstancedStaticMeshComponents
	// -----------------------------------------------------------------
	UStaticMesh* FallbackCube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	UStaticMesh* FallbackCylinder = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));

	for (const auto& Pair : ISMGroupedByTag)
	{
		const FString& Tag = Pair.Key;
		const TArray<const FPartiKitInstance*>& Group = Pair.Value;

		UStaticMesh* MeshToUse = nullptr;
		if (KitAsset)
		{
			if (const TObjectPtr<UStaticMesh>* Found = KitAsset->KitMeshes.Find(Tag))
			{
				MeshToUse = Found->Get();
			}
		}
		if (!MeshToUse)
		{
			MeshToUse = Tag.Contains(TEXT("circular")) ? FallbackCylinder : FallbackCube;
		}
		if (!MeshToUse)
		{
			Receipt.Warnings.Add(FString::Printf(TEXT("No mesh available for kit_tag '%s'."), *Tag));
			continue;
		}

		UInstancedStaticMeshComponent* ISM = NewObject<UInstancedStaticMeshComponent>(
			OwnerActor, *FString::Printf(TEXT("PartiISM_%s"), *Tag));
		ISM->SetupAttachment(OwnerActor->GetRootComponent());
		ISM->SetStaticMesh(MeshToUse);
		ISM->SetMobility(EComponentMobility::Movable);
		ISM->RegisterComponent();

		const FVector MeshSize = MeshToUse->GetBoundingBox().GetSize();
		const FVector SafeMeshSize(
			FMath::Max(1.0, MeshSize.X),
			FMath::Max(1.0, MeshSize.Y),
			FMath::Max(1.0, MeshSize.Z));

		for (const FPartiKitInstance* Inst : Group)
		{
			const FVector Scale(
				Inst->TargetBoundsCm.X / SafeMeshSize.X,
				Inst->TargetBoundsCm.Y / SafeMeshSize.Y,
				Inst->TargetBoundsCm.Z / SafeMeshSize.Z);
			const FVector CenterLoc = Inst->LocationCm + FVector(0.0, 0.0, Inst->TargetBoundsCm.Z * 0.5);
			ISM->AddInstance(FTransform(Inst->RotationDeg, CenterLoc, Scale), false);
			++Receipt.InstancesPlaced;
		}

		if (Group.Num() > 0)
		{
			const int32 Slot = FMath::Clamp(Group[0]->MaterialSlot, 0, 4);
			if (ResolvedSlotMats[Slot])
			{
				ISM->SetMaterial(0, ResolvedSlotMats[Slot]);
			}
		}

		OutISMComponents.Add(ISM);
	}

	// Optional warm architectural wash lights (capped at 12 for Lumen performance)
	if (bSpawnAccentLights && OutAccentLights)
	{
		int32 LightCount = 0;
		for (const FPartiKitInstance& Inst : Scene.Instances)
		{
			if (Inst.SemanticRole != TEXT("accent_light") || LightCount >= 12) continue;
			UPointLightComponent* Light = NewObject<UPointLightComponent>(
				OwnerActor, *FString::Printf(TEXT("PartiLight_%d"), LightCount));
			Light->SetupAttachment(OwnerActor->GetRootComponent());
			Light->SetRelativeLocation(Inst.LocationCm);
			Light->SetIntensity(800.0f);
			Light->SetAttenuationRadius(550.0f);
			Light->SetSourceRadius(25.0f);
			Light->SetLightColor(FLinearColor(1.0f, 0.78f, 0.54f));
			Light->SetCastShadows(false);
			Light->SetMobility(EComponentMobility::Movable);
			Light->RegisterComponent();
			OutAccentLights->Add(Light);
			++LightCount;
		}
	}

	Receipt.bSuccess = true;
	Receipt.CompileMs = (FPlatformTime::Seconds() - StartTime) * 1000.0;
	UE_LOG(LogPartiCore, Log,
		TEXT("Parti compiled '%s': %d shell+tectonic tris, %d sweeps, %d assemblies/ISMs in %.1f ms."),
		*Scene.SceneName, Receipt.ShellTriangles, Receipt.SweepsBuilt, Receipt.InstancesPlaced, Receipt.CompileMs);
	return Receipt;
}

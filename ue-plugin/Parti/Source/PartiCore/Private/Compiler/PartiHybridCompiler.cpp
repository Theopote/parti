#include "Compiler/PartiHybridCompiler.h"
#include "PartiCoreModule.h"

#include "Components/DynamicMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "DynamicMesh/MeshNormals.h"
#include "GeometryScript/MeshPrimitiveFunctions.h"
#include "GeometryScript/MeshUVFunctions.h"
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
}

FPartiCompileReceipt FPartiHybridCompiler::CompileSceneToActor(
	AActor* OwnerActor,
	UDynamicMeshComponent* ShellMeshComp,
	const FPartiHybridScene& Scene,
	const UPartiTectonicKitDataAsset* KitAsset,
	TArray<TObjectPtr<UInstancedStaticMeshComponent>>& OutISMComponents)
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

	// Clear previous dynamic mesh and ISMs
	DynMesh->Reset();
	for (UInstancedStaticMeshComponent* OldISM : OutISMComponents)
	{
		if (OldISM)
		{
			OldISM->DestroyComponent();
		}
	}
	OutISMComponents.Reset();

	// -----------------------------------------------------------------
	// Channel A: Continuous Structural Shells -> FDynamicMesh3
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
		if (Sweep.PathCm.Num() < 2 || Sweep.Profile2DCm.Num() < 3)
		{
			continue;
		}
		TArray<FTransform> Frames = BuildSweepFrames(Sweep.PathCm, Sweep.bClosedPath);
		if (Frames.Num() < 2)
		{
			continue;
		}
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

	// Bind 5 MaterialID slots from KitAsset if provided
	if (KitAsset)
	{
		for (int32 SlotIdx = 0; SlotIdx <= 4; ++SlotIdx)
		{
			if (const TObjectPtr<UMaterialInterface>* MatPtr = KitAsset->SlotMaterials.Find(SlotIdx))
			{
				if (MatPtr->Get())
				{
					ShellMeshComp->SetMaterial(SlotIdx, MatPtr->Get());
				}
			}
		}
	}

	// -----------------------------------------------------------------
	// Channel C: Tectonic Kit Instances -> InstancedStaticMeshComponents
	// -----------------------------------------------------------------
	UStaticMesh* FallbackCube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	UStaticMesh* FallbackCylinder = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));

	TMap<FString, TArray<const FPartiKitInstance*>> GroupedByTag;
	for (const FPartiKitInstance& Inst : Scene.Instances)
	{
		GroupedByTag.FindOrAdd(Inst.KitTag).Add(&Inst);
	}

	for (const auto& Pair : GroupedByTag)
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
			// Center Z upward from base placement point
			const FVector CenterLoc = Inst->LocationCm + FVector(0.0, 0.0, Inst->TargetBoundsCm.Z * 0.5);
			ISM->AddInstance(FTransform(Inst->RotationDeg, CenterLoc, Scale), false);
			++Receipt.InstancesPlaced;
		}

		if (KitAsset && Group.Num() > 0)
		{
			if (const TObjectPtr<UMaterialInterface>* MatPtr = KitAsset->SlotMaterials.Find(Group[0]->MaterialSlot))
			{
				if (MatPtr->Get())
				{
					ISM->SetMaterial(0, MatPtr->Get());
				}
			}
		}

		OutISMComponents.Add(ISM);
	}

	Receipt.bSuccess = true;
	Receipt.CompileMs = (FPlatformTime::Seconds() - StartTime) * 1000.0;
	UE_LOG(LogPartiCore, Log,
		TEXT("Parti compiled '%s': %d shell tris, %d sweeps, %d ISM instances in %.1f ms."),
		*Scene.SceneName, Receipt.ShellTriangles, Receipt.SweepsBuilt, Receipt.InstancesPlaced, Receipt.CompileMs);
	return Receipt;
}

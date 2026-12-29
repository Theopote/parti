#include "Compiler/PartiHybridCompiler.h"
#include "PartiCoreModule.h"

#include "Components/DynamicMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DynamicMesh/DynamicMeshAttributeSet.h"
#include "DynamicMesh/MeshNormals.h"
#include "DynamicMeshEditor.h"
#include "Generators/SweepGenerator.h"
#include "GeometryScript/MeshUVFunctions.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "UDynamicMesh.h"

using namespace UE::Geometry;

namespace
{
	/** Append one ProfileSweep into TargetMesh inside a single EditMesh transaction. */
	bool AppendProfileSweepToMesh(
		FDynamicMesh3& TargetMesh,
		FDynamicMeshEditor& MeshEditor,
		const FPartiProfileSweep& Sweep,
		int32& OutTriangles)
	{
		if (Sweep.Profile2DCm.Num() < 3)
		{
			return false;
		}
		TArray<FVector> CleanPath = Sweep.PathCm;
		if (Sweep.bClosedPath && CleanPath.Num() >= 2 &&
			FVector::DistSquared(CleanPath[0], CleanPath.Last()) < 0.01)
		{
			CleanPath.Pop();
		}
		const int32 MinPts = Sweep.bClosedPath ? 3 : 2;
		const int32 N = CleanPath.Num();
		if (N < MinPts)
		{
			return false;
		}

		FGeneralizedCylinderGenerator SweepGen;
		for (const FVector2D& Pt : Sweep.Profile2DCm)
		{
			SweepGen.CrossSection.AppendVertex(FVector2d(Pt.X, Pt.Y));
		}
		if (SweepGen.CrossSection.VertexCount() < 3)
		{
			return false;
		}
		// FGeneralizedCylinderGenerator expects CCW outer profiles (like MakeCircle);
		// normalize CW profiles (e.g. plinth_trim) so normals always face outward.
		if (SweepGen.CrossSection.IsClockwise())
		{
			SweepGen.CrossSection.Reverse();
		}

		SweepGen.Path.Reserve(N);
		SweepGen.PathFrames.Reserve(N);
		for (int32 i = 0; i < N; ++i)
		{
			const FVector Curr = CleanPath[i];
			const FVector Next = CleanPath[(i + 1) % N];
			const FVector Prev = CleanPath[(i - 1 + N) % N];
			FVector Dir;
			if (!Sweep.bClosedPath && i == 0)
			{
				Dir = (Next - Curr).GetSafeNormal();
			}
			else if (!Sweep.bClosedPath && i == N - 1)
			{
				Dir = (Curr - Prev).GetSafeNormal();
			}
			else
			{
				Dir = ((Next - Curr).GetSafeNormal() + (Curr - Prev).GetSafeNormal()).GetSafeNormal();
				if (Dir.IsNearlyZero())
				{
					Dir = (Next - Curr).GetSafeNormal();
				}
			}
			if (Dir.IsNearlyZero())
			{
				Dir = FVector::ForwardVector;
			}

			// AxisX = path tangent (Dir), AxisY = Up ^ Dir (outward horizontal), AxisZ = upward.
			const FVector UpHint = (FMath::Abs(Dir.Z) > 0.98) ? FVector(1.0, 0.0, 0.0) : FVector::UpVector;
			const FQuaterniond Rot(FRotationMatrix::MakeFromXZ(Dir, UpHint).ToQuat());
			const FVector3d Loc(Curr.X, Curr.Y, Curr.Z);
			SweepGen.Path.Add(Loc);
			SweepGen.PathFrames.Add(FFrame3d(Loc, Rot.AxisY(), Rot.AxisZ(), Rot.AxisX()));
		}

		SweepGen.bLoop = Sweep.bClosedPath;
		SweepGen.bCapped = !Sweep.bClosedPath;
		SweepGen.InitialFrame = SweepGen.PathFrames[0];
		SweepGen.EnableMitering(1.5);
		SweepGen.Generate();

		FDynamicMesh3 TempSweep(&SweepGen);
		if (TempSweep.TriangleCount() == 0)
		{
			return false;
		}
		TempSweep.EnableAttributes();
		TempSweep.Attributes()->EnableMaterialID();
		if (FDynamicMeshMaterialAttribute* TempMat = TempSweep.Attributes()->GetMaterialID())
		{
			const int32 ClampedSlot = FMath::Clamp(Sweep.MaterialSlot, 0, 4);
			for (int32 Tid : TempSweep.TriangleIndicesItr())
			{
				TempMat->SetValue(Tid, ClampedSlot);
			}
		}

		FMeshIndexMappings Mappings;
		MeshEditor.AppendMesh(&TempSweep, Mappings);
		OutTriangles += TempSweep.TriangleCount();
		return true;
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

	struct FSemanticMatSpec
	{
		FLinearColor Color;
		float Roughness = 0.80f;
		float Metallic = 0.0f;
		bool bTranslucent = false;
		// Increment 120: the kit contract carries no opacity
		// value, so kit-bound glass requests none and names
		// opacity pending; only the heuristic spec sets alpha.
		bool bHasOpacity = true;
		// Increment 140: master-material contract values from
		// the kit binding. bHasMasterMaterialValues=false
		// (heuristic spec, or older backend) requests none of
		// them; the receipt names that instead of guessing.
		bool bHasMasterMaterialValues = false;
		float TriplanarTileM = 0.0f;
		float NormalStrength = 0.0f;
		float WeatheringSusceptibility = 0.0f;
		bool bHasIOR = false;
		float IOR = 0.0f;
	};

	/** Map semantic StyleDNA material names to PBR starting parameters aligned with tectonic_kit.py. */
	FSemanticMatSpec SemanticMaterialProps(const FString& Name, int32 SlotFallback)
	{
		const FString Low = Name.ToLower();
		if (SlotFallback == 2 || Low.Contains(TEXT("glass")))
		{
			return { FLinearColor(0.32f, 0.52f, 0.60f, 0.34f), 0.08f, true };
		}
		if (Low.Contains(TEXT("lime")) || Low.Contains(TEXT("white"))) return { FLinearColor(0.84f, 0.81f, 0.75f), 0.88f, false };
		if (Low.Contains(TEXT("stucco"))) return { FLinearColor(0.76f, 0.59f, 0.42f), 0.88f, false };
		if (Low.Contains(TEXT("terracotta"))) return { FLinearColor(0.54f, 0.21f, 0.12f), 0.85f, false };
		if (Low.Contains(TEXT("ibushi"))) return { FLinearColor(0.05f, 0.06f, 0.075f), 0.55f, false };
		if (Low.Contains(TEXT("clay")) || Low.Contains(TEXT("slate"))) return { FLinearColor(0.06f, 0.07f, 0.085f), 0.82f, false };
		if (Low.Contains(TEXT("standing_seam")) || Low.Contains(TEXT("metal"))) return { FLinearColor(0.24f, 0.27f, 0.30f), 0.45f, false };
		if (Low.Contains(TEXT("polished_concrete")) || Low.Contains(TEXT("terrazzo"))) return { FLinearColor(0.52f, 0.52f, 0.50f), 0.38f, false };
		if (Low.Contains(TEXT("exposed_concrete")) || Low.Contains(TEXT("board_formed")) || Low.Contains(TEXT("concrete"))) return { FLinearColor(0.45f, 0.46f, 0.45f), 0.84f, false };
		if (Low.Contains(TEXT("charred")) || Low.Contains(TEXT("dark_cedar")) || Low.Contains(TEXT("dark_timber"))) return { FLinearColor(0.11f, 0.07f, 0.05f), 0.85f, false };
		if (Low.Contains(TEXT("aged_timber")) || Low.Contains(TEXT("cedar")) || Low.Contains(TEXT("timber")) || Low.Contains(TEXT("oak")) || Low.Contains(TEXT("pine")) || Low.Contains(TEXT("hinoki"))) return { FLinearColor(0.42f, 0.26f, 0.14f), 0.72f, false };
		if (Low.Contains(TEXT("travertine"))) return { FLinearColor(0.76f, 0.70f, 0.58f), 0.55f, false };
		if (Low.Contains(TEXT("limestone")) || Low.Contains(TEXT("stone"))) return { FLinearColor(0.72f, 0.67f, 0.56f), 0.80f, false };
		if (Low.Contains(TEXT("turquoise"))) return { FLinearColor(0.08f, 0.36f, 0.34f), 0.28f, false };
		if (Low.Contains(TEXT("bronze"))) return { FLinearColor(0.35f, 0.25f, 0.14f), 0.35f, false };
		if (Low.Contains(TEXT("steel"))) return { FLinearColor(0.08f, 0.09f, 0.10f), 0.48f, false };

		switch (SlotFallback)
		{
		case 0: return { FLinearColor(0.55f, 0.53f, 0.49f), 0.82f, false }; // slab
		case 1: return { FLinearColor(0.80f, 0.78f, 0.74f), 0.85f, false }; // wall
		case 2: return { FLinearColor(0.32f, 0.52f, 0.60f, 0.34f), 0.08f, true }; // glass
		case 3: return { FLinearColor(0.20f, 0.22f, 0.25f), 0.78f, false }; // roof
		default: return { FLinearColor(0.24f, 0.17f, 0.12f), 0.68f, false }; // trim
		}
	}

	// Increment 140: Set*ParameterValue on a parameter the
	// parent material does not expose no-ops silently in UE.
	// Ask the parent first (Get*ParameterValue reports whether
	// the parameter exists), set only what is exposed, and
	// return the missing names so the compile receipt can name
	// them per slot instead of a blanket "unverified". Exposed
	// still does not prove the graph honours the value
	// visually; that judgement needs the real machine.
	UMaterialInstanceDynamic* CreateArchitecturalMaterial(
		UObject* Outer,
		UMaterialInterface* OpaqueBaseMat,
		UMaterialInterface* TranslucentBaseMat,
		const FSemanticMatSpec& Spec,
		TArray<FString>& OutMissingParams)
	{
		UMaterialInterface* BaseMat = (Spec.bTranslucent && TranslucentBaseMat) ? TranslucentBaseMat : OpaqueBaseMat;
		if (!BaseMat) return nullptr;
		UMaterialInstanceDynamic* MID = UMaterialInstanceDynamic::Create(BaseMat, Outer);
		if (!MID) return nullptr;
		auto SetScalarIfExposed = [&](const TCHAR* Name, float Value)
		{
			float Existing = 0.0f;
			if (BaseMat->GetScalarParameterValue(FMaterialParameterInfo(FName(Name)), Existing))
			{
				MID->SetScalarParameterValue(FName(Name), Value);
			}
			else
			{
				OutMissingParams.Add(Name);
			}
		};
		FLinearColor ExistingColor;
		if (BaseMat->GetVectorParameterValue(FMaterialParameterInfo(FName(TEXT("Color"))), ExistingColor))
		{
			MID->SetVectorParameterValue(TEXT("Color"), Spec.Color);
		}
		else
		{
			OutMissingParams.Add(TEXT("Color"));
		}
		SetScalarIfExposed(TEXT("Roughness"), Spec.Roughness);
		SetScalarIfExposed(TEXT("Metallic"), Spec.Metallic);
		if (Spec.bHasMasterMaterialValues)
		{
			SetScalarIfExposed(TEXT("TriplanarTileM"), Spec.TriplanarTileM);
			SetScalarIfExposed(TEXT("NormalStrength"), Spec.NormalStrength);
			SetScalarIfExposed(TEXT("WeatheringSusceptibility"), Spec.WeatheringSusceptibility);
			if (Spec.bHasIOR)
			{
				SetScalarIfExposed(TEXT("IOR"), Spec.IOR);
			}
		}
		if (Spec.bTranslucent && Spec.bHasOpacity)
		{
			SetScalarIfExposed(TEXT("Opacity"), Spec.Color.A);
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
			Inst.SemanticRole == TEXT("loggia_railing") ||
			Inst.SemanticRole == TEXT("eave_bracket") ||
			Inst.KitTag == TEXT("abstracted_dougong") ||
			Inst.KitTag == TEXT("abstracted_chiwen")))
		{
			ProceduralAssemblies.Add(&Inst);
		}
		else
		{
			ISMGroupedByTag.FindOrAdd(Inst.KitTag).Add(&Inst);
		}
	}

	// -----------------------------------------------------------------
	// Channel A + B: Continuous Structural Shells, Procedural Assemblies & Batch Profile Sweeps
	// -----------------------------------------------------------------
	DynMesh->EditMesh([&](FDynamicMesh3& Mesh)
	{
		Mesh.EnableAttributes();
		Mesh.Attributes()->EnableMaterialID();
		FDynamicMeshMaterialAttribute* MatAttr = Mesh.Attributes()->GetMaterialID();

		for (const FPartiShellMesh& Shell : Scene.Shells)
		{
			// Allocate per-face vertices so touching slabs/walls never share a
			// non-manifold edge (FDynamicMesh3 rejects a 3rd triangle on any
			// shared edge with NonManifoldID, which caused missing diagonal halves).
			for (const FPartiShellFace& Face : Shell.Faces)
			{
				const int32 NumIdx = Face.Vertices.Num();
				if (NumIdx < 3) continue;

				TArray<int32, TInlineAllocator<8>> FaceVerts;
				bool bAllValid = true;
				for (int32 k = 0; k < NumIdx; ++k)
				{
					const int32 SrcIdx = Face.Vertices[k];
					if (!Shell.VerticesCm.IsValidIndex(SrcIdx))
					{
						bAllValid = false;
						break;
					}
					const FVector& V = Shell.VerticesCm[SrcIdx];
					FaceVerts.Add(Mesh.AppendVertex(FVector3d(V.X, V.Y, V.Z)));
				}
				if (!bAllValid) continue;

				const int32 ClampedSlot = FMath::Clamp(Face.MaterialSlot, 0, 4);
				for (int32 i = 1; i + 1 < NumIdx; ++i)
				{
					// Parti emits right-handed CCW rings reversed after Y-flip; UE's left-handed
					// FDynamicMesh3 front-face normal is (V2-V0)x(V1-V0), so (V0, V2, V1) faces outward.
					const int32 Tid = Mesh.AppendTriangle(FaceVerts[0], FaceVerts[i + 1], FaceVerts[i]);
					if (Tid >= 0)
					{
						if (MatAttr)
						{
							MatAttr->SetValue(Tid, ClampedSlot);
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
			else if (Inst->SemanticRole == TEXT("balcony_railing") || Inst->SemanticRole == TEXT("loggia_railing"))
			{
				const bool bHasSideReturns = (Inst->SemanticRole == TEXT("balcony_railing"));
				// Front top handrail + posts + glass balustrade panel
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, 0, H - 3.0), FVector(W * 0.5, 3.5, 3.0), 4, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(-W * 0.5, 0, H * 0.5), FVector(3.5, 3.5, H * 0.5), 4, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(+W * 0.5, 0, H * 0.5), FVector(3.5, 3.5, H * 0.5), 4, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, 0, H * 0.5), FVector(3.0, 3.0, H * 0.5), 4, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, 0, H * 0.48), FVector(W * 0.5 - 4.0, 1.5, H * 0.42), 2, Receipt.ShellTriangles);
				if (bHasSideReturns)
				{
					AppendOrientedBox(Mesh, MatAttr, Frame, FVector(-W * 0.5, -D * 0.5, H - 3.0), FVector(3.5, D * 0.5, 3.0), 4, Receipt.ShellTriangles);
					AppendOrientedBox(Mesh, MatAttr, Frame, FVector(+W * 0.5, -D * 0.5, H - 3.0), FVector(3.5, D * 0.5, 3.0), 4, Receipt.ShellTriangles);
					AppendOrientedBox(Mesh, MatAttr, Frame, FVector(-W * 0.5, -D * 0.5, H * 0.48), FVector(1.5, D * 0.5 - 4.0, H * 0.42), 2, Receipt.ShellTriangles);
					AppendOrientedBox(Mesh, MatAttr, Frame, FVector(+W * 0.5, -D * 0.5, H * 0.48), FVector(1.5, D * 0.5 - 4.0, H * 0.42), 2, Receipt.ShellTriangles);
				}
				++Receipt.InstancesPlaced;
			}
			else if (Inst->SemanticRole == TEXT("eave_bracket") || Inst->KitTag == TEXT("abstracted_dougong"))
			{
				// Authentic 4-tier corbelled East Asian dougong bracket set (坐斗 -> 华拱 -> 泥道拱 -> 撩檐枋)
				const double BaseW = FMath::Min(W, 90.0);
				const double BaseD = FMath::Min(D, 75.0);
				const double BaseH = FMath::Min(H, 55.0);
				// Tier 1: 座斗 (capital block)
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, 0, BaseH * 0.14), FVector(BaseW * 0.22, BaseD * 0.22, BaseH * 0.14), 4, Receipt.ShellTriangles);
				// Tier 2: 泥道拱 (transverse lower arm) + 华拱 (outward cantilever arm)
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, 0, BaseH * 0.38), FVector(BaseW * 0.42, BaseD * 0.12, BaseH * 0.10), 4, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, -BaseD * 0.08, BaseH * 0.42), FVector(BaseW * 0.12, BaseD * 0.38, BaseH * 0.10), 4, Receipt.ShellTriangles);
				// Tier 3: 瓜子拱 (wider transverse arm) + upper small blocks (散斗)
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, -BaseD * 0.14, BaseH * 0.66), FVector(BaseW * 0.50, BaseD * 0.14, BaseH * 0.10), 4, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(-BaseW * 0.36, -BaseD * 0.14, BaseH * 0.56), FVector(BaseW * 0.08, BaseD * 0.10, BaseH * 0.08), 4, Receipt.ShellTriangles);
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(+BaseW * 0.36, -BaseD * 0.14, BaseH * 0.56), FVector(BaseW * 0.08, BaseD * 0.10, BaseH * 0.08), 4, Receipt.ShellTriangles);
				// Tier 4: 撩檐枋 (top eave bearing beam)
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, -BaseD * 0.18, BaseH * 0.88), FVector(BaseW * 0.54, BaseD * 0.24, BaseH * 0.11), 4, Receipt.ShellTriangles);
				++Receipt.InstancesPlaced;
			}
			else if (Inst->KitTag == TEXT("abstracted_chiwen"))
			{
				// Sculpted stepped East Asian roof-ridge finial (吻兽) instead of a raw cube
				const double CW = FMath::Min(W, 48.0);
				const double CD = FMath::Min(D, 26.0);
				const double CH = FMath::Min(H, 60.0);
				// Base collar riding the ridge
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(0, 0, CH * 0.16), FVector(CW * 0.46, CD * 0.45, CH * 0.16), 4, Receipt.ShellTriangles);
				// Swept vertical body
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(-CW * 0.08, 0, CH * 0.48), FVector(CW * 0.30, CD * 0.36, CH * 0.22), 4, Receipt.ShellTriangles);
				// Upturned curved tail crest
				AppendOrientedBox(Mesh, MatAttr, Frame, FVector(-CW * 0.22, 0, CH * 0.82), FVector(CW * 0.20, CD * 0.26, CH * 0.18), 4, Receipt.ShellTriangles);
				++Receipt.InstancesPlaced;
			}
		}

		// Channel B: Batch Profile Sweeps inside the same FDynamicMesh3 edit transaction
		FDynamicMeshEditor MeshEditor(&Mesh);
		for (const FPartiProfileSweep& Sweep : Scene.Sweeps)
		{
			if (AppendProfileSweepToMesh(Mesh, MeshEditor, Sweep, Receipt.ShellTriangles))
			{
				++Receipt.SweepsBuilt;
			}
		}

		// Per-triangle architectural flat normals prevent diagonal Gouraud shading bands on walls/roofs
		Mesh.EnableAttributes();
		FMeshNormals::InitializeOverlayToPerTriangleNormals(Mesh.Attributes()->PrimaryNormals());
	}, EDynamicMeshChangeType::GeneralEdit, EDynamicMeshAttributeChangeFlags::Unknown, false);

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
	FString ActiveStyleId;
	for (const auto& Pair : Scene.MaterialPalettes)
	{
		ActivePal = Pair.Value;
		ActiveStyleId = Pair.Key;
		break;
	}
	if (Scene.MaterialPalettes.Num() > 1)
	{
		// Pre-existing limitation, now named instead of silent:
		// one shell mesh carries one 5-slot material set, so a
		// multi-style scene renders every building with the
		// first palette/kit. Per-building slots are future work.
		Receipt.Warnings.Add(FString::Printf(
			TEXT("WP-9: scene carries %d style palettes; shell materials use style '%s' only (single 5-slot set), other styles' kits not applied."),
			Scene.MaterialPalettes.Num(), *ActiveStyleId));
	}
	const TArray<FPartiTectonicBinding>* ActiveKit =
		Scene.TectonicKits.Find(ActiveStyleId);
	// Increment 153 (WP-9): prefer the plugin master materials
	// authored on a real UE machine (checklist section 6 in
	// docs/ue-acceptance-checklist.md) over the engine defaults.
	// Until those .uasset files exist the load returns null and
	// the engine material stands -- named in the receipt below,
	// never a silent substitution either way. Parameter exposure
	// is still asked per slot (increment 140), so a master
	// material missing a contract parameter is named per slot.
	UMaterialInterface* PartiMasterOpaque = LoadObject<UMaterialInterface>(
		nullptr, TEXT("/Parti/Materials/M_Parti_ArchPBR.M_Parti_ArchPBR"));
	UMaterialInterface* PartiMasterGlass = LoadObject<UMaterialInterface>(
		nullptr, TEXT("/Parti/Materials/M_Parti_ArchGlass.M_Parti_ArchGlass"));
	UMaterialInterface* BaseShapeMat = PartiMasterOpaque ? PartiMasterOpaque
		: LoadObject<UMaterialInterface>(
			nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	UMaterialInterface* TranslucentBaseMat = PartiMasterGlass ? PartiMasterGlass
		: LoadObject<UMaterialInterface>(
			nullptr, TEXT("/Engine/EngineDebugMaterials/M_SimpleTranslucent.M_SimpleTranslucent"));
	Receipt.Warnings.Add(FString::Printf(
		TEXT("WP-9 parent materials: opaque=%s, transparent=%s.%s%s"),
		PartiMasterOpaque ? TEXT("/Parti/Materials/M_Parti_ArchPBR") : TEXT("BasicShapeMaterial (engine fallback)"),
		PartiMasterGlass ? TEXT("/Parti/Materials/M_Parti_ArchGlass") : TEXT("M_SimpleTranslucent (engine fallback)"),
		PartiMasterOpaque ? TEXT("") : TEXT(" M_Parti_ArchPBR .uasset not found; author it per checklist section 6."),
		PartiMasterGlass ? TEXT("") : TEXT(" M_Parti_ArchGlass .uasset not found; author it per checklist section 6.")));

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
		if (ChosenMat)
		{
			Receipt.Warnings.Add(FString::Printf(
				TEXT("WP-9 slot %d (%s): TectonicKit DataAsset override material used; declared kit binding not requested."),
				SlotIdx, *SlotSemanticNames[SlotIdx]));
		}
		else if (BaseShapeMat)
		{
			const FPartiTectonicBinding* Binding = nullptr;
			if (ActiveKit)
			{
				for (const FPartiTectonicBinding& B : *ActiveKit)
				{
					if (B.Slot == SlotIdx) { Binding = &B; break; }
				}
			}
			if (Binding && !Binding->ExternalAssetPath.IsEmpty())
			{
				// Increment 156: user-declared external asset
				// (Megascans/Fab) material for this slot. The
				// declared path is unverified until loaded
				// here; a load failure names the fallback to
				// the kit starting parameters below, never a
				// silent substitution either way.
				ChosenMat = LoadObject<UMaterialInterface>(
					nullptr, *Binding->ExternalAssetPath);
				if (ChosenMat)
				{
					Receipt.Warnings.Add(FString::Printf(
						TEXT("WP-9 slot %d (%s): declared external asset material loaded from '%s'; kit starting parameters not requested for this slot."),
						SlotIdx, *Binding->Semantic, *Binding->ExternalAssetPath));
				}
				else
				{
					Receipt.Warnings.Add(FString::Printf(
						TEXT("WP-9 slot %d (%s): declared external asset '%s' failed to load as a material; falling back to kit starting parameters, named not silent."),
						SlotIdx, *Binding->Semantic, *Binding->ExternalAssetPath));
				}
			}
			if (Binding && !ChosenMat)
			{
				FSemanticMatSpec Spec;
				Spec.Color = Binding->Color;
				Spec.Roughness = Binding->Roughness;
				Spec.Metallic = Binding->Metallic;
				Spec.bTranslucent = Binding->bTransparent;
				Spec.bHasOpacity = false;
				Spec.bHasMasterMaterialValues = Binding->bHasMasterMaterialValues;
				Spec.TriplanarTileM = Binding->TriplanarTileM;
				Spec.NormalStrength = Binding->NormalStrength;
				Spec.WeatheringSusceptibility = Binding->WeatheringSusceptibility;
				Spec.bHasIOR = Binding->bHasIOR;
				Spec.IOR = Binding->IOR;
				TArray<FString> MissingParams;
				ChosenMat = CreateArchitecturalMaterial(
					OwnerActor, BaseShapeMat, TranslucentBaseMat, Spec, MissingParams);
				Receipt.Warnings.Add(FString::Printf(
					TEXT("WP-9 slot %d (%s, source %s): kit Color/Roughness/Metallic requested on parent-material MID; parameters the parent material does not expose (named, not silently dropped): %s; pending params: %s%s."),
					SlotIdx, *Binding->Semantic, *Binding->Source,
					MissingParams.Num() > 0 ? *FString::Join(MissingParams, TEXT(", ")) : TEXT("none"),
					*FString::Join(Binding->PendingParams, TEXT(", ")),
					Binding->bHasMasterMaterialValues ? TEXT("") : TEXT(" (no master-material values in payload; older backend)")));
			}
			else if (!Binding)
			{
				TArray<FString> MissingParams;
				ChosenMat = CreateArchitecturalMaterial(
					OwnerActor,
					BaseShapeMat,
					TranslucentBaseMat,
					SemanticMaterialProps(SlotSemanticNames[SlotIdx], SlotIdx),
					MissingParams);
				Receipt.Warnings.Add(FString::Printf(
					TEXT("WP-9 slot %d (%s): no TectonicKit binding in scene payload; semantic-name heuristic fallback used, not declared parameters; parameters the parent material does not expose: %s."),
					SlotIdx, *SlotSemanticNames[SlotIdx],
					MissingParams.Num() > 0 ? *FString::Join(MissingParams, TEXT(", ")) : TEXT("none")));
			}
		}
		else
		{
			Receipt.Warnings.Add(FString::Printf(
				TEXT("WP-9 slot %d (%s): no parent material loaded (neither M_Parti_ArchPBR nor BasicShapeMaterial); slot left without material."),
				SlotIdx, *SlotSemanticNames[SlotIdx]));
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

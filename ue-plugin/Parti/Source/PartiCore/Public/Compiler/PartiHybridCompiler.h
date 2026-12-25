#pragma once

#include "CoreMinimal.h"
#include "Data/PartiHybridTypes.h"

class AActor;
class UDynamicMeshComponent;
class UInstancedStaticMeshComponent;
class UPointLightComponent;

/**
 * 3-Channel UE 5.8 Thin Compiler:
 * - Channel A: Direct FDynamicMesh3 shell assembly (with MaterialIDs & normals)
 * - Channel B: GeometryScript AppendSweepPolygon for cornices/mouldings/arches
 * - Channel C: InstancedStaticMeshComponent placement for tectonic kits
 *
 * Never derives architectural rules in C++; Python is the single source of truth.
 */
class PARTICORE_API FPartiHybridCompiler
{
public:
	static FPartiCompileReceipt CompileSceneToActor(
		AActor* OwnerActor,
		UDynamicMeshComponent* ShellMeshComp,
		const FPartiHybridScene& Scene,
		const UPartiTectonicKitDataAsset* KitAsset,
		TArray<TObjectPtr<UInstancedStaticMeshComponent>>& OutISMComponents,
		TArray<TObjectPtr<UPointLightComponent>>* OutAccentLights = nullptr,
		bool bSpawnAccentLights = true);
};

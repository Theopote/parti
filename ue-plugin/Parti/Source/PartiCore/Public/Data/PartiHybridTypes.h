#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "PartiHybridTypes.generated.h"

/** Channel A: one polygonal face in a structural shell mesh. */
USTRUCT(BlueprintType)
struct PARTICORE_API FPartiShellFace
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Shell")
	FString Kind;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Shell")
	FString SemanticId;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Shell")
	int32 MaterialSlot = 1;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Shell")
	TArray<int32> Vertices;
};

/** Channel A: continuous structural shell mesh in UE cm (x east, y south, z up). */
USTRUCT(BlueprintType)
struct PARTICORE_API FPartiShellMesh
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Shell")
	FString Id;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Shell")
	FString BuildingId;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Shell")
	FString StyleId;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Shell")
	TArray<FVector> VerticesCm;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Shell")
	TArray<FPartiShellFace> Faces;
};

/** Channel B: parametric 2D profile swept along a 3D polyline in UE cm. */
USTRUCT(BlueprintType)
struct PARTICORE_API FPartiProfileSweep
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Sweep")
	FString Id;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Sweep")
	FString BuildingId;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Sweep")
	FString Kind;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Sweep")
	FString SemanticId;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Sweep")
	int32 MaterialSlot = 4;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Sweep")
	TArray<FVector> PathCm;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Sweep")
	TArray<FVector2D> Profile2DCm;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Sweep")
	bool bClosedPath = false;
};

/** Channel C: semantic tectonic kit instance placed via InstancedStaticMesh. */
USTRUCT(BlueprintType)
struct PARTICORE_API FPartiKitInstance
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Instance")
	FString Id;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Instance")
	FString BuildingId;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Instance")
	FString SemanticRole;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Instance")
	FString KitTag;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Instance")
	FString StyleId;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Instance")
	int32 MaterialSlot = 4;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Instance")
	FVector LocationCm = FVector::ZeroVector;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Instance")
	FRotator RotationDeg = FRotator::ZeroRotator;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Instance")
	FVector TargetBoundsCm = FVector(100.0, 100.0, 100.0);

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Instance")
	FString SemanticId;
};

/** Honest named degradation reported by the solver or compiler. */
USTRUCT(BlueprintType)
struct PARTICORE_API FPartiDegradation
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Receipt")
	FString Kind;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Receipt")
	FString ElementId;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Receipt")
	FString Detail;
};

/** Semantic material names exported per StyleDNA preset. */
USTRUCT(BlueprintType)
struct PARTICORE_API FPartiMaterialPalette
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	FString Wall;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	FString Roof;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	FString Floor;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	FString Accent;
};

/**
 * Increment 120: one TectonicKit slot binding as declared by
 * parti/tectonic_kit.py and carried in the scene payload
 * (tectonic_kits[style_id].ue_mid_application.slots). Color is
 * linear RGB converted once in Python from the sRGB starting
 * albedo. PendingParams names what a BasicShapeMaterial MID
 * cannot receive (triplanar/normal/weathering/IOR/opacity) —
 * those wait for the WP-9 master-material .uasset and must stay
 * named in the compile receipt, not silently dropped.
 */
USTRUCT(BlueprintType)
struct PARTICORE_API FPartiTectonicBinding
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	int32 Slot = -1;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	FString Semantic;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	FString Source;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	bool bTransparent = false;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	FLinearColor Color = FLinearColor::White;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	float Roughness = 0.8f;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	float Metallic = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	TArray<FString> PendingParams;

	// Increment 140: values for the pending parameters, keyed
	// by the master-material contract (parti/tectonic_kit.py
	// MASTER_MATERIAL_PARAM_CONTRACT). bHasMasterMaterialValues
	// is false for older backends that sent no values — the
	// compiler then requests none of them and names that,
	// instead of filling defaults the kit never declared.
	// Opacity has no kit value by design and is absent here.
	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	bool bHasMasterMaterialValues = false;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	float TriplanarTileM = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	float NormalStrength = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	float WeatheringSusceptibility = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	bool bHasIOR = false;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	float IOR = 0.0f;

	// Increment 156: user-declared external asset (Megascans/
	// Fab) material path for this slot, consumed from the
	// declared mapping by parti/tectonic_kit.py. Empty means
	// no mapping was declared/applied for this slot and the
	// kit starting parameters stand, named as fallback. A
	// non-empty path is declared-unverified until the compiler
	// loads it; a load failure must name its fallback.
	UPROPERTY(BlueprintReadOnly, Category = "Parti|Material")
	FString ExternalAssetPath;
};

/** Complete 3-channel HybridCompiledScene v2 document. */
USTRUCT(BlueprintType)
struct PARTICORE_API FPartiHybridScene
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Parti")
	FString SchemaVersion;

	UPROPERTY(BlueprintReadOnly, Category = "Parti")
	FString Frame;

	UPROPERTY(BlueprintReadOnly, Category = "Parti")
	FString SceneName;

	UPROPERTY(BlueprintReadOnly, Category = "Parti")
	TArray<FPartiShellMesh> Shells;

	UPROPERTY(BlueprintReadOnly, Category = "Parti")
	TArray<FPartiProfileSweep> Sweeps;

	UPROPERTY(BlueprintReadOnly, Category = "Parti")
	TArray<FPartiKitInstance> Instances;

	UPROPERTY(BlueprintReadOnly, Category = "Parti")
	TMap<FString, FPartiMaterialPalette> MaterialPalettes;

	// Increment 120: style_id -> declared TectonicKit bindings.
	// Empty for scenes from an older backend; the compiler then
	// uses its semantic-name heuristic and names that fallback.
	// Note: kept as C++-only field because UHT forbids nested containers (TMap<K, TArray<V>>).
	TMap<FString, TArray<FPartiTectonicBinding>> TectonicKits;

	UPROPERTY(BlueprintReadOnly, Category = "Parti")
	TArray<FPartiDegradation> Degradations;

	// Increment 119: rendered deliberation chain (parti
	// deliberation_trace_text) carried in the design response
	// envelope, presented verbatim in the panel status. Empty
	// when the response carried none (older backend or a
	// non-design route); the actor names that absence instead
	// of inventing a chain.
	UPROPERTY(BlueprintReadOnly, Category = "Parti")
	FString DeliberationTraceText;
};

/** Compilation receipt returned by PartiHybridCompiler. */
USTRUCT(BlueprintType)
struct PARTICORE_API FPartiCompileReceipt
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Receipt")
	bool bSuccess = false;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Receipt")
	int32 ShellTriangles = 0;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Receipt")
	int32 SweepsBuilt = 0;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Receipt")
	int32 InstancesPlaced = 0;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Receipt")
	double CompileMs = 0.0;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Receipt")
	TArray<FString> Warnings;
};

/** WP-10 four-view camera placement with anti-occlusion receipt. */
USTRUCT(BlueprintType)
struct PARTICORE_API FPartiCameraView
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Camera")
	FString Name;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Camera")
	FVector PositionM = FVector::ZeroVector;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Camera")
	FVector LookAtM = FVector::ZeroVector;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Camera")
	float FocalMm = 35.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Camera")
	FString Purpose;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Camera")
	bool bClear = true;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Camera")
	TArray<FString> Adjustments;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Camera")
	TArray<FString> OccludedBy;
};

/**
 * User-editable DataAsset binding semantic KitTags (e.g. "window_arched",
 * "column_circular", "abstracted_dougong") and the 5 standard MaterialID
 * slots (0=slab, 1=primary_wall, 2=glass, 3=roof_surface, 4=trim) to
 * custom StaticMeshes (Quixel Megascans, Fab packs, or studio assets).
 */
UCLASS(BlueprintType)
class PARTICORE_API UPartiTectonicKitDataAsset : public UDataAsset
{
	GENERATED_BODY()

public:
	/** Map from KitTag (e.g. "window_arched", "column_circular") to StaticMesh. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Kit")
	TMap<FString, TObjectPtr<UStaticMesh>> KitMeshes;

	/** Map from MaterialSlot (0..4) to MaterialInterface. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Materials")
	TMap<int32, TObjectPtr<UMaterialInterface>> SlotMaterials;
};

// DRAFT - UNVERIFIED. Never compiled (no UE install on the authoring
// machine). Declaration only: the external concept's BuildingActor
// .cpp is not adopted as code. Adopted structure: pure-data compiled
// payload, generation counter discarding stale async results,
// worker copies by value (zero UObject access off-thread),
// GameThread commit, MID reuse. Rejected silence: parse failure
// keeping old/demo data behind a Warning, missing file silently
// showing the demo, partial JSON success returning true, column
// grid index out of range continuing, slab polygon failure
// returning, auto-generated roof unnamed, null material slots,
// and a receipt that reports only compile time. The contract is
// parti/compile.py; full list docs/ue-plugin-skeleton.md
// (nineteenth concept).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "PartiBuildingActor.generated.h"

class UDynamicMeshComponent;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;

// Compile receipt: degradations first, timing last. CompileMs is
// measured on the user's machine at spike time; "tens of
// milliseconds" from the source concept is not a claim we make.
struct FPartiCompileReceipt
{
	TArray<FString> Degradations;
	int32 Generation = 0;
	int32 DiscardedStaleResults = 0;
	FString DataSource; // file | inline | demo - always stated
	TArray<int32> MaterialSlotsBound; // 0 slab 1 wall 2 glass
	                                  // 3 roof 4 trim
	double CompileMs = -1.0; // -1 = not measured
};

UCLASS()
class PARTICORE_API APartiBuildingActor : public AActor
{
	GENERATED_BODY()

public:
	// Demo fallback is opt-in and visible in the receipt/UI, never
	// the silent answer to a missing file or a parse failure.
	UPROPERTY(EditAnywhere, Category = "Parti")
	bool bAllowDemoFallback = false;

	// Async compile is the default once the threading spike (S1b)
	// verifies ownership rules; synchronous compile on the
	// GameThread is an explicit debug choice, not the default
	// that freezes the editor on a large skeleton.
	UPROPERTY(EditAnywhere, Category = "Parti")
	bool bUseAsyncCompile = true;

	// Auto roof from the top slab is named in the receipt
	// (roof_auto, with the height limit it assumed), never an
	// invented roof the user did not ask for.
	UPROPERTY(EditAnywhere, Category = "Parti")
	bool bAutoGenerateRoofFromTopSlab = true;

	// Returns the receipt; partial success is degradations in it,
	// not a bare true. Presets and demo skeleton are exported
	// from the Python single source (parti/style.py PRESETS),
	// never re-typed in C++ where numbers drift.
	FPartiCompileReceipt ApplyJsonStringsAndRebuild(
		const FString& SkeletonJson, const FString& StyleJson);
};

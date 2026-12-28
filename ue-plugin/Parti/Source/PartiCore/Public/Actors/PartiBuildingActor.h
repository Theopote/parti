#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Data/PartiHybridTypes.h"
#include "PartiBuildingActor.generated.h"

class UDynamicMeshComponent;
class UInstancedStaticMeshComponent;
class UPointLightComponent;

/**
 * Native UE5 Actor that hosts a Parti single building or multi-building
 * Masterplan compiled through the 3-channel Hybrid Thin Compiler.
 */
UCLASS(Blueprintable, Placeable)
class PARTICORE_API APartiBuildingActor : public AActor
{
	GENERATED_BODY()

public:
	APartiBuildingActor();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Parti|Components")
	TObjectPtr<USceneComponent> SceneRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Parti|Components")
	TObjectPtr<UDynamicMeshComponent> ShellMeshComponent;

	UPROPERTY(Transient, VisibleAnywhere, BlueprintReadOnly, Category = "Parti|Components")
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> KitISMComponents;

	UPROPERTY(Transient, VisibleAnywhere, BlueprintReadOnly, Category = "Parti|Components")
	TArray<TObjectPtr<UPointLightComponent>> AccentLightComponents;

	/** Automatically sample UE5 Landscape / WorldStatic ground elevation for Masterplans. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Site")
	bool bSampleWorldTerrain = true;

	/** Spawn subtle 2700K architectural wash lights at StyleDNA accent_light anchors. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Lighting")
	bool bSpawnArchitecturalLights = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Design")
	FString BackendUrl = TEXT("http://127.0.0.1:18765");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Design")
	bool bMasterplanMode = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Design")
	FString ExampleProgram = TEXT("house");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Design")
	FString Typology = TEXT("u_courtyard");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Design")
	FString StyleId = TEXT("neo_chinese");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Design")
	FString MasterplanLayout = TEXT("courtyard_complex");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Design")
	FString FormPreset = TEXT("neo_chinese_courtyard_hall");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Design")
	FString RoofFormOverride = TEXT("preset_default");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Design")
	int32 Seed = 0;

	/** Optional Tectonic Kit DataAsset mapping KitTags & MaterialSlots to Megascans/Fab assets. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Kit")
	TObjectPtr<UPartiTectonicKitDataAsset> TectonicKit;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Parti|Receipt")
	FPartiCompileReceipt LastReceipt;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Parti|Receipt")
	FString LastStatusMessage;

	/** WP-6: exact FormRecipe JSON from the last form compile / sculpt
	 *  response, sent back verbatim on the next drag. Empty until a
	 *  FormRecipe compile succeeds (named in the status, not invented). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Parti|Sculpt")
	FString LastFormRecipeJson;

	/** WP-6: sculpt_handles manifest JSON for LastFormRecipeJson
	 *  (per node/handle anchor_ue_cm + drag_direction_ue, converted
	 *  by the backend). The Parti Sculpt EdMode draws these anchors;
	 *  empty when an older backend returned no sculpt_handles. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Parti|Sculpt")
	FString LastSculptHandlesJson;

	/** WP-6 drag target: node id from the sculpt_handles manifest. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Sculpt")
	FString SculptNodeId;

	/** WP-6 drag handle: top/east/west/north/south/move_x/move_y/move_z/rotate. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Sculpt")
	FString SculptHandle = TEXT("top");

	/** WP-6 drag amount: metres, or degrees for rotate. Never clamped
	 *  locally; a collapsing/locked drag is refused by name. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Sculpt")
	float SculptDelta = 1.0f;

	/** WP-6 snap grid in metres (0 = no snap); snapping is reported. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Sculpt")
	float SculptSnapM = 0.0f;

	/** Request live generation or Re-Tectonizing from the local Python backend. */
	UFUNCTION(CallInEditor, BlueprintCallable, Category = "Parti|Actions")
	void GenerateFromBackend();

	/** Request WP-4/5/7 FormRecipe compilation (non-orthogonal volumes, 9 roofs, split-grammar facades). */
	UFUNCTION(CallInEditor, BlueprintCallable, Category = "Parti|Actions")
	void GenerateFormRecipeFromBackend();

	/** WP-6: apply one sculpt drag (SculptNodeId/SculptHandle/SculptDelta)
	 *  to LastFormRecipeJson via POST /v1/form/sculpt. Applied drags
	 *  refresh the scene and the stored recipe; rejected/noop drags
	 *  leave both untouched and name the reason in LastStatusMessage.
	 *  The Parti Sculpt EdMode draws the manifest anchors; viewport
	 *  drag input driving this round trip is the next WP-6 step. */
	UFUNCTION(CallInEditor, BlueprintCallable, Category = "Parti|Actions")
	void SculptFormNode();

	/** Request AI Architect design from a natural-language brief (ZH or EN). */
	UFUNCTION(BlueprintCallable, Category = "Parti|Actions")
	void DesignFromPrompt(const FString& Prompt, const FString& SessionId = TEXT("ue_editor"));

	/** Directly apply a parsed HybridCompiledScene document. */
	UFUNCTION(BlueprintCallable, Category = "Parti|Actions")
	FPartiCompileReceipt ApplyHybridScene(const FPartiHybridScene& Scene);

	/** Restore the previous generated HybridCompiledScene (works across async HTTP updates). */
	UFUNCTION(CallInEditor, BlueprintCallable, Category = "Parti|Actions")
	bool UndoLastGeneration();

	/** Clear generated shell and ISM components. */
	UFUNCTION(CallInEditor, BlueprintCallable, Category = "Parti|Actions")
	void ClearGenerated();

private:
	bool bHasActiveScene = false;
	FPartiHybridScene ActiveScene;
	TArray<FPartiHybridScene> SceneHistory;
};

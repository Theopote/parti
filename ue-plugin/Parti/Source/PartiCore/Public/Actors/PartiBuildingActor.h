#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Data/PartiHybridTypes.h"
#include "PartiBuildingActor.generated.h"

class UDynamicMeshComponent;
class UInstancedStaticMeshComponent;
class UPointLightComponent;

/** Increment 190 (architecture queue P1-3): structured state of
 *  the actor's last async generation request (single/masterplan
 *  compile, FormRecipe compile, design-from-brief). The panel
 *  reads this enum instead of guessing completion from the
 *  LastStatusMessage prefix ("Compiled"/"Error:"), so rewording
 *  a status line can no longer strand the panel on "designing..."
 *  or mirror a stale message. LastStatusMessage stays the human
 *  receipt; this enum is the machine verdict beside it. */
UENUM(BlueprintType)
enum class EPartiAsyncDesignState : uint8
{
	Idle,
	InFlight,
	Succeeded,
	Failed
};

/** WP-6 live sculpt outcome (increment 151): Outcome is exactly
 *  applied / rejected / failed -- the PartiLiveDrag pipeline's
 *  vocabulary. A backend noop is reported as rejected with the
 *  noop named in Message (a due increment that changed nothing
 *  must not swap the scene or count as applied). The actor sends
 *  but does NOT apply: the EdMode pipeline decides swap_scene,
 *  then calls ApplyLiveSculptScene. */
DECLARE_DELEGATE_FiveParams(FOnPartiLiveSculptOutcome,
	const FString& /*Outcome*/, const FString& /*RecipeJson*/,
	const FString& /*HandlesJson*/,
	const FPartiHybridScene& /*Scene*/,
	const FString& /*Message*/);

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

	/** Increment 158 (WP-9): external-asset mapping text, one
	 *  "semantic = /Game/..." declaration per line, filled from
	 *  the panel. Empty declares no mapping (payload unchanged);
	 *  malformed text refuses the send by line, never partial.
	 *  Applies to single/masterplan/form compile and, since
	 *  increment 159, design-from-brief as well. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Kit",
		meta = (MultiLine = true))
	FString ExternalAssetMappingText;

	/** Optional Tectonic Kit DataAsset mapping KitTags & MaterialSlots to Megascans/Fab assets. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Kit")
	TObjectPtr<UPartiTectonicKitDataAsset> TectonicKit;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Parti|Receipt")
	FPartiCompileReceipt LastReceipt;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Parti|Receipt")
	FString LastStatusMessage;

	/** Increment 190: machine verdict for the last async
	 *  generation request; see EPartiAsyncDesignState. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Parti|Receipt")
	EPartiAsyncDesignState LastAsyncDesignState = EPartiAsyncDesignState::Idle;

	/** Increment 190: generation counter bumped by every new
	 *  async generation request and by any synchronous scene
	 *  change that supersedes one (direct apply, live-sculpt
	 *  swap, undo, clear). A waiter records the generation it
	 *  dispatched; a terminal state only counts for that same
	 *  generation, and a changed generation means the request
	 *  was superseded -- named, never silently mirrored. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Parti|Receipt")
	int64 AsyncDesignGeneration = 0;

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

	/** WP-6 live drag increment (increment 151): send one due
	 *  increment through POST /v1/form/sculpt and report the
	 *  outcome WITHOUT applying the scene -- swap is the
	 *  PartiLiveDrag pipeline's verdict, executed via
	 *  ApplyLiveSculptScene. Snap is sent as 0 for live
	 *  increments (per-increment snapping would fight the hand;
	 *  named here, the final position is unsnapped). The recipe
	 *  basis is LastFormRecipeJson at send time, which only
	 *  advances on a pipeline-approved swap, so a rejected or
	 *  discarded increment never becomes the next basis. */
	void SculptFormNodeLive(const FString& NodeId,
		const FString& Handle, double Delta,
		const FString& CoalesceKey,
		FOnPartiLiveSculptOutcome OnOutcome);

	/** WP-6: execute a pipeline-approved swap_scene. Consecutive
	 *  swaps with the same CoalesceKey (one drag) replace the
	 *  active scene without pushing undo history -- one undo
	 *  returns to the pre-drag scene, mirroring
	 *  SculptSession.apply(coalesce_key=...) -- while the first
	 *  swap of a drag pushes history as usual. Recipe/handles
	 *  advance only here; empty ones from an older backend are
	 *  named in the status, not invented. */
	FPartiCompileReceipt ApplyLiveSculptScene(
		const FPartiHybridScene& Scene, const FString& RecipeJson,
		const FString& HandlesJson, const FString& CoalesceKey);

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
	/** Increment 190: start an async generation request --
	 *  bump the generation, mark InFlight, return the new
	 *  generation for the response handler to check against. */
	int64 BeginAsyncDesign();
	/** Increment 190: record a terminal verdict only if the
	 *  responding request is still the current generation; a
	 *  stale response must not flip a newer request's state. */
	void FinishAsyncDesign(int64 Generation, bool bSucceeded);
	/** Increment 190: a synchronous scene change supersedes
	 *  any in-flight request for waiters: bump the generation
	 *  and settle the state, so a panel waiting on the old
	 *  generation names the supersession instead of hanging. */
	void SupersedeAsyncDesign(EPartiAsyncDesignState SettledState);
	FPartiCompileReceipt ApplyHybridSceneInternal(
		const FPartiHybridScene& Scene, bool bPushHistory);
	bool bHasActiveScene = false;
	// Live-drag undo coalescing (increment 151): key of the drag
	// whose swaps currently replace the active scene; cleared by
	// any non-live apply and by undo.
	FString LastLiveCoalesceKey;
	// Live increments sent and not yet answered; the details
	// panel one-shot refuses by name while this is non-zero so
	// two recipe bases never race.
	int32 LiveSculptInFlightCount = 0;
	FPartiHybridScene ActiveScene;
	TArray<FPartiHybridScene> SceneHistory;
};

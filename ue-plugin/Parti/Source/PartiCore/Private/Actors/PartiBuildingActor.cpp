#include "Actors/PartiBuildingActor.h"
#include "Compiler/PartiHybridCompiler.h"
#include "Data/PartiTerrainSampler.h"
#include "Network/PartiBackendClient.h"
#include "PartiCoreModule.h"

#include "Components/DynamicMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "UDynamicMesh.h"

APartiBuildingActor::APartiBuildingActor()
{
	PrimaryActorTick.bCanEverTick = false;

	SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("PartiRoot"));
	SetRootComponent(SceneRoot);

	ShellMeshComponent = CreateDefaultSubobject<UDynamicMeshComponent>(TEXT("PartiShellMesh"));
	ShellMeshComponent->SetupAttachment(SceneRoot);
	ShellMeshComponent->SetMobility(EComponentMobility::Movable);
	// +2 cm vertical lift avoids coplanar Z-fighting with UE default Z=0 floor planes
	ShellMeshComponent->SetRelativeLocation(FVector(0.0, 0.0, 2.0));
}

int64 APartiBuildingActor::BeginAsyncDesign()
{
	++AsyncDesignGeneration;
	LastAsyncDesignState = EPartiAsyncDesignState::InFlight;
	return AsyncDesignGeneration;
}

void APartiBuildingActor::FinishAsyncDesign(int64 Generation, bool bSucceeded)
{
	if (Generation != AsyncDesignGeneration)
	{
		// Stale response: a newer request (or a synchronous
		// scene change) owns the state now; do not flip it.
		return;
	}
	LastAsyncDesignState = bSucceeded
		? EPartiAsyncDesignState::Succeeded
		: EPartiAsyncDesignState::Failed;
}

void APartiBuildingActor::SupersedeAsyncDesign(EPartiAsyncDesignState SettledState)
{
	++AsyncDesignGeneration;
	LastAsyncDesignState = SettledState;
}

void APartiBuildingActor::GenerateFromBackend()
{
	const int64 Generation = BeginAsyncDesign();
	LastStatusMessage = TEXT("Requesting scene from local Parti backend...");
	TWeakObjectPtr<APartiBuildingActor> WeakSelf(this);

	auto Handler = FOnPartiSceneReceived::CreateLambda(
		[WeakSelf, Generation](bool bSuccess, const FPartiHybridScene& Scene, const FString& ErrorMsg)
		{
			APartiBuildingActor* Self = WeakSelf.Get();
			if (!Self) return;
			if (Generation != Self->AsyncDesignGeneration)
			{
				// Stale response: a newer request or a
				// synchronous scene change superseded this
				// generation; discard by name instead of
				// swapping the scene or overwriting the
				// current status with an old result.
				UE_LOG(LogPartiCore, Warning,
					TEXT("Parti async response discarded: generation %lld superseded by %lld"),
					static_cast<long long>(Generation),
				static_cast<long long>(Self->AsyncDesignGeneration));
				return;
			}

			if (!bSuccess)
			{
				Self->LastStatusMessage = FString::Printf(TEXT("Error: %s"), *ErrorMsg);
				Self->FinishAsyncDesign(Generation, false);
				UE_LOG(LogPartiCore, Error, TEXT("Parti backend request failed: %s"), *ErrorMsg);
				return;
			}
			Self->LastLiveCoalesceKey.Reset();
			Self->ApplyHybridSceneInternal(Scene, true);
			Self->FinishAsyncDesign(Generation, true);
		});

	if (bMasterplanMode)
	{
		const float SiteW = (MasterplanLayout == TEXT("subdivision")) ? 110.0f : 48.0f;
		const float SiteD = (MasterplanLayout == TEXT("subdivision")) ? 76.0f : 42.0f;
		FString TerrainJson;
		FString NeighborsJson;
		if (bSampleWorldTerrain && GetWorld())
		{
			TerrainJson = FPartiTerrainSampler::SampleWorldTerrainJson(
				GetWorld(), this, GetActorLocation(), SiteW, SiteD, 5);
			// WP-3: 30 m neighbour scan rides the same opt-in;
			// "[]" (scanned, none) is sent, empty (scan failed)
			// is omitted so the backend claims nothing.
			NeighborsJson = FPartiTerrainSampler::ScanNeighborBuildingsJson(
				GetWorld(), this, GetActorLocation(), SiteW, SiteD, 30.0f);
		}
		FPartiBackendClient::RequestMasterplan(
			BackendUrl, MasterplanLayout, StyleId, SiteW, SiteD, Seed, MoveTemp(Handler), TerrainJson, NeighborsJson, ExternalAssetMappingText);
	}
	else
	{
		FPartiBackendClient::RequestSingleBuilding(BackendUrl, ExampleProgram, Typology, StyleId, Seed, MoveTemp(Handler), ExternalAssetMappingText);
	}
}

void APartiBuildingActor::GenerateFormRecipeFromBackend()
{
	const int64 Generation = BeginAsyncDesign();
	LastStatusMessage = FString::Printf(
		TEXT("Compiling FormRecipe '%s' (style=%s, roof=%s)..."),
		*FormPreset, *StyleId, *RoofFormOverride);
	TWeakObjectPtr<APartiBuildingActor> WeakSelf(this);

	FPartiBackendClient::RequestFormRecipeCompile(
		BackendUrl,
		FormPreset,
		StyleId,
		RoofFormOverride,
		FOnPartiFormCompileReceived::CreateLambda(
			[WeakSelf, Generation](bool bSuccess, const FPartiHybridScene& Scene,
				const FString& RecipeJson, const FString& HandlesJson,
				const FString& ErrorMsg)
			{
				APartiBuildingActor* Self = WeakSelf.Get();
				if (!Self) return;
				if (Generation != Self->AsyncDesignGeneration)
				{
					// Stale response: a newer request or a
					// synchronous scene change superseded this
					// generation; discard by name instead of
					// swapping the scene or overwriting the
					// current status with an old result.
					UE_LOG(LogPartiCore, Warning,
						TEXT("Parti async response discarded: generation %lld superseded by %lld"),
						static_cast<long long>(Generation),
				static_cast<long long>(Self->AsyncDesignGeneration));
					return;
				}
				if (!bSuccess)
				{
					Self->LastStatusMessage = FString::Printf(TEXT("Error: %s"), *ErrorMsg);
					Self->FinishAsyncDesign(Generation, false);
					UE_LOG(LogPartiCore, Error, TEXT("Parti form compile failed: %s"), *ErrorMsg);
					return;
				}
				Self->LastLiveCoalesceKey.Reset();
				Self->ApplyHybridSceneInternal(Scene, true);
				// WP-6: keep the exact compiled recipe for sculpting;
				// an older backend without it is named, not papered over.
				Self->LastFormRecipeJson = RecipeJson;
				Self->LastSculptHandlesJson = HandlesJson;
				if (HandlesJson.IsEmpty())
				{
					Self->LastStatusMessage += TEXT(
						"\n(sculpt: backend returned no sculpt_handles; "
						"EdMode handle anchors unavailable until "
						"backend updates)");
				}
				if (RecipeJson.IsEmpty())
				{
					Self->LastStatusMessage += TEXT(
						"\n(sculpt: backend returned no recipe; "
						"WP-6 drag unavailable until backend updates)");
				}
				// Terminal verdict after the status appends, so a
				// waiter mirroring on Succeeded sees the full text.
				Self->FinishAsyncDesign(Generation, true);
			}), ExternalAssetMappingText);
}

void APartiBuildingActor::SculptFormNode()
{
	if (LiveSculptInFlightCount > 0)
	{
		// One recipe basis at a time: a panel one-shot racing a
		// live drag increment would send against a stale recipe.
		LastStatusMessage = FString::Printf(
			TEXT("Sculpt refused: %d live drag increment(s) still "
				"in flight; wait for the drag to drain, nothing "
				"sent."), LiveSculptInFlightCount);
		return;
	}
	if (LastFormRecipeJson.IsEmpty())
	{
		LastStatusMessage = TEXT(
			"Sculpt unavailable: no FormRecipe compiled yet "
			"(run GenerateFormRecipeFromBackend first).");
		return;
	}
	if (SculptNodeId.IsEmpty() || SculptHandle.IsEmpty())
	{
		LastStatusMessage = TEXT(
			"Sculpt unavailable: set SculptNodeId and SculptHandle "
			"(node ids come from the sculpt_handles manifest).");
		return;
	}
	LastStatusMessage = FString::Printf(
		TEXT("Sculpting %s.%s by %+.3f..."), *SculptNodeId, *SculptHandle,
		SculptDelta);
	TWeakObjectPtr<APartiBuildingActor> WeakSelf(this);
	FPartiBackendClient::RequestFormSculpt(
		BackendUrl, LastFormRecipeJson, SculptNodeId, SculptHandle,
		static_cast<double>(SculptDelta), TArray<FString>(),
		static_cast<double>(SculptSnapM),
		FOnPartiSculptReceived::CreateLambda(
			[WeakSelf](bool bSuccess, const FString& Status,
				const FString& RecipeJson, const FString& HandlesJson,
				const FPartiHybridScene& Scene,
				const FString& Message)
			{
				APartiBuildingActor* Self = WeakSelf.Get();
				if (!Self) return;
				if (!bSuccess)
				{
					Self->LastStatusMessage = FString::Printf(
						TEXT("Sculpt error: %s"), *Message);
					UE_LOG(LogPartiCore, Error, TEXT("Parti sculpt failed: %s"), *Message);
					return;
				}
				if (Status != TEXT("applied"))
				{
					// rejected/noop: scene and stored recipe stay as
					// they were; the receipt says why, verbatim.
					Self->LastStatusMessage = FString::Printf(
						TEXT("Sculpt %s (scene unchanged):\n%s"),
						*Status, *Message);
					return;
				}
				Self->ApplyHybridScene(Scene);
				if (!RecipeJson.IsEmpty())
				{
					Self->LastFormRecipeJson = RecipeJson;
				}
				if (!HandlesJson.IsEmpty())
				{
					Self->LastSculptHandlesJson = HandlesJson;
				}
				Self->LastStatusMessage = FString::Printf(
					TEXT("Sculpt applied.\n%s\n%s"),
					*Self->LastStatusMessage, *Message);
			}), ExternalAssetMappingText);
}

void APartiBuildingActor::SculptFormNodeLive(const FString& NodeId,
	const FString& Handle, double Delta,
	const FString& CoalesceKey,
	FOnPartiLiveSculptOutcome OnOutcome)
{
	// Send only, never apply (increment 151): the EdMode
	// PartiLiveDrag pipeline owns the swap_scene verdict, so a
	// stale/cancelled response can be discarded by seq. Every
	// path reports exactly one outcome in the pipeline's
	// vocabulary; a local refusal is "failed", never silence.
	auto Report = [&OnOutcome](const TCHAR* Outcome,
		const FString& Message)
	{
		FPartiHybridScene Empty;
		OnOutcome.ExecuteIfBound(FString(Outcome), FString(),
			FString(), Empty, Message);
	};
	if (LastFormRecipeJson.IsEmpty())
	{
		Report(TEXT("failed"), TEXT(
			"live sculpt unavailable: no FormRecipe compiled yet"));
		return;
	}
	if (NodeId.IsEmpty() || Handle.IsEmpty()
		|| CoalesceKey.IsEmpty())
	{
		Report(TEXT("failed"), TEXT(
			"live sculpt unavailable: node/handle/coalesce_key "
			"must all be named"));
		return;
	}
	++LiveSculptInFlightCount;
	TWeakObjectPtr<APartiBuildingActor> WeakSelf(this);
	// Snap 0 for live increments, named in the header: snapping
	// each due increment would fight the hand.
	FPartiBackendClient::RequestFormSculpt(
		BackendUrl, LastFormRecipeJson, NodeId, Handle, Delta,
		TArray<FString>(), 0.0,
		FOnPartiSculptReceived::CreateLambda(
			[WeakSelf, OnOutcome = MoveTemp(OnOutcome)](
				bool bSuccess, const FString& Status,
				const FString& RecipeJson,
				const FString& HandlesJson,
				const FPartiHybridScene& Scene,
				const FString& Message) mutable
			{
				if (APartiBuildingActor* Self = WeakSelf.Get())
				{
					Self->LiveSculptInFlightCount = FMath::Max(
						0, Self->LiveSculptInFlightCount - 1);
				}
				if (!bSuccess)
				{
					OnOutcome.ExecuteIfBound(TEXT("failed"),
						FString(), FString(), Scene, Message);
					return;
				}
				if (Status == TEXT("applied"))
				{
					OnOutcome.ExecuteIfBound(TEXT("applied"),
						RecipeJson, HandlesJson, Scene, Message);
					return;
				}
				// rejected, and noop mapped to rejected with
				// the noop named: neither swaps the scene.
				OnOutcome.ExecuteIfBound(TEXT("rejected"),
					FString(), FString(), Scene,
					FString::Printf(TEXT("backend status %s: %s"),
						*Status, *Message));
			}), ExternalAssetMappingText);
}

FPartiCompileReceipt APartiBuildingActor::ApplyLiveSculptScene(
	const FPartiHybridScene& Scene, const FString& RecipeJson,
	const FString& HandlesJson, const FString& CoalesceKey)
{
	// First swap of a drag pushes undo history; later swaps of
	// the same drag replace the active scene in place, so one
	// undo returns to the pre-drag scene (increment 145/151).
	// A live-sculpt swap changes the scene under any waiter;
	// supersede so the panel names it instead of mirroring
	// this swap as its design result.
	SupersedeAsyncDesign(EPartiAsyncDesignState::Succeeded);
	const bool bCoalesce = !CoalesceKey.IsEmpty()
		&& CoalesceKey == LastLiveCoalesceKey && bHasActiveScene;
	LastLiveCoalesceKey = CoalesceKey;
	FPartiCompileReceipt Receipt =
		ApplyHybridSceneInternal(Scene, !bCoalesce);
	if (!RecipeJson.IsEmpty())
	{
		LastFormRecipeJson = RecipeJson;
	}
	else
	{
		LastStatusMessage += TEXT(
			"\n(live sculpt: backend returned no recipe; stored "
			"recipe NOT advanced, next increment basis is stale "
			"by name until backend updates)");
	}
	if (!HandlesJson.IsEmpty())
	{
		LastSculptHandlesJson = HandlesJson;
	}
	LastStatusMessage += FString::Printf(
		TEXT("\n(live sculpt swap, coalesce_key %s%s)"),
		*CoalesceKey,
		bCoalesce ? TEXT(", undo step coalesced")
			: TEXT(", new undo step"));
	return Receipt;
}

void APartiBuildingActor::DesignFromPrompt(const FString& Prompt, const FString& SessionId)
{
	const int64 Generation = BeginAsyncDesign();
	LastStatusMessage = TEXT("Planning architectural parti from brief...");
	TWeakObjectPtr<APartiBuildingActor> WeakSelf(this);

	FPartiBackendClient::RequestDesignFromPrompt(
		BackendUrl, Prompt, SessionId, Seed,
		FOnPartiSceneReceived::CreateLambda(
			[WeakSelf, Generation](bool bSuccess, const FPartiHybridScene& Scene, const FString& ErrorMsg)
			{
				APartiBuildingActor* Self = WeakSelf.Get();
				if (!Self) return;
				if (Generation != Self->AsyncDesignGeneration)
				{
					// Stale response: a newer request or a
					// synchronous scene change superseded this
					// generation; discard by name instead of
					// swapping the scene or overwriting the
					// current status with an old result.
					UE_LOG(LogPartiCore, Warning,
						TEXT("Parti async response discarded: generation %lld superseded by %lld"),
						static_cast<long long>(Generation),
				static_cast<long long>(Self->AsyncDesignGeneration));
					return;
				}
				if (!bSuccess)
				{
					Self->LastStatusMessage = FString::Printf(TEXT("Error: %s"), *ErrorMsg);
					Self->FinishAsyncDesign(Generation, false);
					UE_LOG(LogPartiCore, Error, TEXT("Parti design brief failed: %s"), *ErrorMsg);
					return;
				}
				Self->LastLiveCoalesceKey.Reset();
				Self->ApplyHybridSceneInternal(Scene, true);
				Self->FinishAsyncDesign(Generation, true);
			}), ExternalAssetMappingText);
}

FPartiCompileReceipt APartiBuildingActor::ApplyHybridScene(const FPartiHybridScene& Scene)
{
	LastLiveCoalesceKey.Reset();
	// A direct (synchronous) apply supersedes any in-flight
	// async request for waiters; the async handlers above call
	// ApplyHybridSceneInternal directly so they can finish
	// their own generation instead of superseding themselves.
	SupersedeAsyncDesign(EPartiAsyncDesignState::Succeeded);
	return ApplyHybridSceneInternal(Scene, true);
}

FPartiCompileReceipt APartiBuildingActor::ApplyHybridSceneInternal(
	const FPartiHybridScene& Scene, bool bPushHistory)
{
	if (bPushHistory && bHasActiveScene)
	{
		if (SceneHistory.Num() >= 15)
		{
			SceneHistory.RemoveAt(0);
		}
		SceneHistory.Add(ActiveScene);
	}
	ActiveScene = Scene;
	bHasActiveScene = true;

	LastReceipt = FPartiHybridCompiler::CompileSceneToActor(
		this, ShellMeshComponent, Scene, TectonicKit, KitISMComponents,
		&AccentLightComponents, bSpawnArchitecturalLights);
	LastStatusMessage = FString::Printf(
		TEXT("Compiled '%s': %d tris, %d sweeps, %d ISM/assemblies, %d lights, %d degradations (%.1f ms)"),
		*Scene.SceneName, LastReceipt.ShellTriangles, LastReceipt.SweepsBuilt,
		LastReceipt.InstancesPlaced, AccentLightComponents.Num(),
		Scene.Degradations.Num(), LastReceipt.CompileMs);
	// Increment 119: present the deliberation chain verbatim
	// under the compile receipt; name its absence rather
	// than silently showing a receipt-only status.
	if (!Scene.DeliberationTraceText.IsEmpty())
	{
		LastStatusMessage += TEXT("\n") + Scene.DeliberationTraceText;
	}
	else
	{
		LastStatusMessage += TEXT(
			"\n(deliberation chain: response carried no "
			"deliberation_trace_text; not presented)");
	}
	return LastReceipt;
}

bool APartiBuildingActor::UndoLastGeneration()
{
	if (SceneHistory.Num() == 0)
	{
		LastStatusMessage = TEXT("Nothing left to undo in Parti history.");
		return false;
	}
	LastLiveCoalesceKey.Reset();
	SupersedeAsyncDesign(EPartiAsyncDesignState::Idle);
	const FPartiHybridScene Prev = SceneHistory.Pop();
	ActiveScene = Prev;
	bHasActiveScene = true;
	LastReceipt = FPartiHybridCompiler::CompileSceneToActor(
		this, ShellMeshComponent, Prev, TectonicKit, KitISMComponents,
		&AccentLightComponents, bSpawnArchitecturalLights);
	LastStatusMessage = FString::Printf(
		TEXT("Restored previous scene '%s' (%d undo steps remaining)."),
		*Prev.SceneName, SceneHistory.Num());
	return true;
}

void APartiBuildingActor::ClearGenerated()
{
	if (ShellMeshComponent && ShellMeshComponent->GetDynamicMesh())
	{
		ShellMeshComponent->GetDynamicMesh()->Reset();
		ShellMeshComponent->NotifyMeshUpdated();
	}
	for (UInstancedStaticMeshComponent* ISM : KitISMComponents)
	{
		if (ISM)
		{
			ISM->DestroyComponent();
		}
	}
	KitISMComponents.Reset();
	for (UPointLightComponent* Light : AccentLightComponents)
	{
		if (Light)
		{
			Light->DestroyComponent();
		}
	}
	AccentLightComponents.Reset();
	SupersedeAsyncDesign(EPartiAsyncDesignState::Idle);
	LastStatusMessage = TEXT("Cleared.");
}

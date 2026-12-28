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

void APartiBuildingActor::GenerateFromBackend()
{
	LastStatusMessage = TEXT("Requesting scene from local Parti backend...");
	TWeakObjectPtr<APartiBuildingActor> WeakSelf(this);

	auto Handler = FOnPartiSceneReceived::CreateLambda(
		[WeakSelf](bool bSuccess, const FPartiHybridScene& Scene, const FString& ErrorMsg)
		{
			APartiBuildingActor* Self = WeakSelf.Get();
			if (!Self) return;

			if (!bSuccess)
			{
				Self->LastStatusMessage = FString::Printf(TEXT("Error: %s"), *ErrorMsg);
				UE_LOG(LogPartiCore, Error, TEXT("Parti backend request failed: %s"), *ErrorMsg);
				return;
			}
			Self->ApplyHybridScene(Scene);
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
			BackendUrl, MasterplanLayout, StyleId, SiteW, SiteD, Seed, MoveTemp(Handler), TerrainJson, NeighborsJson);
	}
	else
	{
		FPartiBackendClient::RequestSingleBuilding(BackendUrl, ExampleProgram, Typology, StyleId, Seed, MoveTemp(Handler));
	}
}

void APartiBuildingActor::GenerateFormRecipeFromBackend()
{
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
			[WeakSelf](bool bSuccess, const FPartiHybridScene& Scene,
				const FString& RecipeJson, const FString& HandlesJson,
				const FString& ErrorMsg)
			{
				APartiBuildingActor* Self = WeakSelf.Get();
				if (!Self) return;
				if (!bSuccess)
				{
					Self->LastStatusMessage = FString::Printf(TEXT("Error: %s"), *ErrorMsg);
					UE_LOG(LogPartiCore, Error, TEXT("Parti form compile failed: %s"), *ErrorMsg);
					return;
				}
				Self->ApplyHybridScene(Scene);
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
			}));
}

void APartiBuildingActor::SculptFormNode()
{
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
			}));
}

void APartiBuildingActor::DesignFromPrompt(const FString& Prompt, const FString& SessionId)
{
	LastStatusMessage = TEXT("Planning architectural parti from brief...");
	TWeakObjectPtr<APartiBuildingActor> WeakSelf(this);

	FPartiBackendClient::RequestDesignFromPrompt(
		BackendUrl, Prompt, SessionId, Seed,
		FOnPartiSceneReceived::CreateLambda(
			[WeakSelf](bool bSuccess, const FPartiHybridScene& Scene, const FString& ErrorMsg)
			{
				APartiBuildingActor* Self = WeakSelf.Get();
				if (!Self) return;
				if (!bSuccess)
				{
					Self->LastStatusMessage = FString::Printf(TEXT("Error: %s"), *ErrorMsg);
					UE_LOG(LogPartiCore, Error, TEXT("Parti design brief failed: %s"), *ErrorMsg);
					return;
				}
				Self->ApplyHybridScene(Scene);
			}));
}

FPartiCompileReceipt APartiBuildingActor::ApplyHybridScene(const FPartiHybridScene& Scene)
{
	if (bHasActiveScene)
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
	LastStatusMessage = TEXT("Cleared.");
}

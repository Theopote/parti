#pragma once

#include "CoreMinimal.h"
#include "Data/PartiHybridTypes.h"
#include "Data/PartiSitePolygonTypes.h"
#include "Interfaces/IHttpRequest.h"

DECLARE_DELEGATE_ThreeParams(FOnPartiSceneReceived, bool /*bSuccess*/, const FPartiHybridScene& /*Scene*/, const FString& /*ErrorMessage*/);
DECLARE_DELEGATE_TwoParams(FOnPartiTextReceived, bool /*bSuccess*/, const FString& /*SummaryText*/);
DECLARE_DELEGATE_ThreeParams(FOnPartiEnvelopeReceived, bool /*bSuccess*/, const FPartiBuildableEnvelope& /*Envelope*/, const FString& /*ErrorMessage*/);
DECLARE_DELEGATE_ThreeParams(FOnPartiCamerasReceived, bool /*bSuccess*/, const TArray<FPartiCameraView>& /*Views*/, const FString& /*ErrorMessage*/);

/** Localhost HTTP client talking to parti.server (127.0.0.1:18765). */
class PARTICORE_API FPartiBackendClient
{
public:
	/** Create an HTTP request that bypasses system proxy (e.g. Clash/VPN) for 127.0.0.1/localhost. */
	static TSharedRef<IHttpRequest, ESPMode::ThreadSafe> CreateLocalAwareRequest(const FString& Url);
	static void RequestSingleBuilding(
		const FString& BackendUrl,
		const FString& ExampleName,
		const FString& Typology,
		const FString& StyleId,
		int32 Seed,
		FOnPartiSceneReceived OnComplete);

	static void RequestFormRecipeCompile(
		const FString& BackendUrl,
		const FString& PresetName,
		const FString& StyleId,
		const FString& RoofFormOverride,
		FOnPartiSceneReceived OnComplete);

	static void RequestMasterplan(
		const FString& BackendUrl,
		const FString& Layout,
		const FString& StyleFamily,
		float SiteWidthM,
		float SiteDepthM,
		int32 Seed,
		FOnPartiSceneReceived OnComplete,
		const FString& OptionalTerrainJson = FString(),
		const FString& OptionalNeighborsJson = FString());

	static void RequestCameraPlan(
		const FString& BackendUrl,
		const FString& VolumesJson,
		const FString& OptionalNeighborsJson,
		const FString& StreetEdge,
		FOnPartiCamerasReceived OnComplete);

	static void RequestDesignFromPrompt(
		const FString& BackendUrl,
		const FString& Prompt,
		const FString& SessionId,
		int32 Seed,
		FOnPartiSceneReceived OnComplete);

	static void RequestHealthCheck(
		const FString& BackendUrl,
		FOnPartiTextReceived OnComplete);

	static void RequestRollback(
		const FString& BackendUrl,
		const FString& SessionId,
		int32 TargetVersion,
		FOnPartiSceneReceived OnComplete);

	static void RequestCandidatesSummary(
		const FString& BackendUrl,
		const FString& ExampleName,
		int32 Seed,
		FOnPartiTextReceived OnComplete);

	static void RequestLockElement(
		const FString& BackendUrl,
		const FString& SessionId,
		const FString& ElementId,
		const FString& Kind,
		const FString& PinnedValue,
		FOnPartiTextReceived OnComplete);

	static void RequestCritique(
		const FString& BackendUrl,
		const FString& SessionId,
		const FString& SceneName,
		const FString& Typology,
		const FString& StyleId,
		const FString& CapturePath,
		FOnPartiTextReceived OnComplete);

	static void RequestSolveSitePolygon(
		const FString& BackendUrl,
		const FString& PlotPolygonJson,
		FOnPartiEnvelopeReceived OnComplete);

private:
	static void PostJsonAndParseScene(
		const FString& Url,
		const FString& PayloadJson,
		FOnPartiSceneReceived OnComplete);
};

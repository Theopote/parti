#pragma once

#include "CoreMinimal.h"
#include "Data/PartiHybridTypes.h"

DECLARE_DELEGATE_ThreeParams(FOnPartiSceneReceived, bool /*bSuccess*/, const FPartiHybridScene& /*Scene*/, const FString& /*ErrorMessage*/);
DECLARE_DELEGATE_TwoParams(FOnPartiTextReceived, bool /*bSuccess*/, const FString& /*SummaryText*/);

/** Localhost HTTP client talking to parti.server (127.0.0.1:18765). */
class PARTICORE_API FPartiBackendClient
{
public:
	static void RequestSingleBuilding(
		const FString& BackendUrl,
		const FString& ExampleName,
		const FString& Typology,
		const FString& StyleId,
		int32 Seed,
		FOnPartiSceneReceived OnComplete);

	static void RequestMasterplan(
		const FString& BackendUrl,
		const FString& Layout,
		const FString& StyleFamily,
		float SiteWidthM,
		float SiteDepthM,
		int32 Seed,
		FOnPartiSceneReceived OnComplete,
		const FString& OptionalTerrainJson = FString());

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

	static void RequestConfigureLlm(
		const FString& BackendUrl,
		const FString& Provider,
		const FString& BaseUrl,
		const FString& Model,
		const FString& ApiKey,
		bool bClear,
		FOnPartiTextReceived OnComplete);

private:
	static void PostJsonAndParseScene(
		const FString& Url,
		const FString& PayloadJson,
		FOnPartiSceneReceived OnComplete);
};

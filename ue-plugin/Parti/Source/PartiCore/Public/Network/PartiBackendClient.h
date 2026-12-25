#pragma once

#include "CoreMinimal.h"
#include "Data/PartiHybridTypes.h"

DECLARE_DELEGATE_ThreeParams(FOnPartiSceneReceived, bool /*bSuccess*/, const FPartiHybridScene& /*Scene*/, const FString& /*ErrorMessage*/);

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
		FOnPartiSceneReceived OnComplete);

	static void RequestDesignFromPrompt(
		const FString& BackendUrl,
		const FString& Prompt,
		const FString& SessionId,
		int32 Seed,
		FOnPartiSceneReceived OnComplete);

private:
	static void PostJsonAndParseScene(
		const FString& Url,
		const FString& PayloadJson,
		FOnPartiSceneReceived OnComplete);
};

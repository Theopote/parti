#pragma once

#include "CoreMinimal.h"
#include "Network/PartiBackendClient.h" // FOnPartiTextReceived only; no key material

/**
 * Editor-only BYOK settings forwarder (increment 53).
 *
 * The API key exists in exactly two places: the PartiEditor panel's
 * masked field and the local 127.0.0.1 backend's process memory.
 * PartiCore (Runtime) must never see it -- this class lives in
 * PartiEditor so a packaged Runtime build cannot contain the
 * forwarding path at all. Pinned by tests/test_byok_boundary.py.
 */
class FPartiLlmSettingsClient
{
public:
	static void RequestConfigureLlm(
		const FString& BackendUrl,
		const FString& Provider,
		const FString& BaseUrl,
		const FString& Model,
		const FString& ApiKey,
		bool bClear,
		bool bChinese,
		FOnPartiTextReceived OnComplete);

	static void RequestTestLlm(
		const FString& BackendUrl,
		bool bChinese,
		FOnPartiTextReceived OnComplete);
};

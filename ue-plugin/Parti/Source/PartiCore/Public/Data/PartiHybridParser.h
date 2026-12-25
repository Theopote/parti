#pragma once

#include "CoreMinimal.h"
#include "Data/PartiHybridTypes.h"

/** Strict JSON parser for HybridCompiledScene v2 (no silent fallbacks). */
class PARTICORE_API FPartiHybridParser
{
public:
	static constexpr const TCHAR* ExpectedSchemaVersion = TEXT("2");

	/** Parse a JSON string (either raw scene or backend wrapper {"scene": {...}}). */
	static bool ParseSceneJson(const FString& JsonString, FPartiHybridScene& OutScene, TArray<FString>& OutErrors);
};

// DRAFT - UNVERIFIED. Never compiled (no UE install on the authoring
// machine); FJsonObject API details must be checked at spike S0.
// Declaration only - no .cpp exists yet, on purpose: the contract is
// what week 1 fixes, the implementation is spike work.
//
// Parsing discipline (differs from the source concept on purpose):
// - Errors are COLLECTED and returned by name (field path + reason),
//   mirroring parti/llm.py strict parsing. Missing required fields,
//   unknown enum strings and out-of-range values are errors, never
//   silent fallbacks (no "unknown orientation -> South", no hard
//   Get*Field that crashes on absence).
// - This parser is the ONE conversion point: JSON metres right-handed
//   (x east, y north) -> in-memory centimetres left-handed (y flipped),
//   mirroring parti/geometry.py to_ue_cm. No other file converts.
// - Y-flip reverses polygon winding (CCW -> CW); ParsePolygon2D
//   normalises winding back and the slab builder still checks
//   orientation before triangulating (defence in depth).
#pragma once

#include "CoreMinimal.h"
#include "PartiSkeletonTypes.h"
#include "PartiStyleDNATypes.h"

class FJsonObject;

struct FPartiParseResult
{
	bool bOk = false;
	// Every problem found, "path: reason". Non-empty => bOk false and
	// the output struct must not be used.
	TArray<FString> Errors;
	// Non-fatal notes (e.g. unknown extra fields ignored, named).
	TArray<FString> Warnings;
};

class PARTICORE_API FPartiJsonParser
{
public:
	static double MetersToCm(double Meters) { return Meters * 100.0; }
	static FVector2D MetersToUE2D(double XM, double YM)
	{
		return FVector2D(XM * 100.0, -YM * 100.0);
	}

	static FPartiParseResult ParseSkeleton(
		const TSharedPtr<FJsonObject>& Json,
		FPartiSemanticSkeleton& OutSkeleton);

	static FPartiParseResult ParseStyleDNA(
		const TSharedPtr<FJsonObject>& Json,
		FPartiStyleDNA& OutStyle);

private:
	static bool ParsePolygon2D(
		const TSharedPtr<FJsonObject>& Json, const FString& Field,
		const FString& Path, FPartiPolygon2D& Out,
		TArray<FString>& Errors);
	static bool ParseOrientation(
		const FString& Value, const FString& Path,
		EPartiOrientation& Out, TArray<FString>& Errors);
	static bool ParseRoomUse(
		const FString& Value, const FString& Path,
		EPartiRoomUse& Out, TArray<FString>& Errors);
};

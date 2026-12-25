#pragma once

#include "CoreMinimal.h"

class AActor;
class UWorld;

/**
 * Samples real UE5 Landscape / WorldStatic ground elevation under a site
 * footprint so Parti's Masterplan solver can generate terrain-following
 * building elevations and automatic masonry plinths (no floating buildings!).
 */
class PARTICORE_API FPartiTerrainSampler
{
public:
	/**
	 * Line-trace an NxN grid over WidthM x DepthM in Parti coordinates
	 * (+X east, +Y north -> UE -Y) and return a JSON object string matching
	 * parti.masterplan.TerrainGrid, or empty string if no ground was hit.
	 */
	static FString SampleWorldTerrainJson(
		UWorld* World,
		const AActor* IgnoreActor,
		const FVector& OriginWorldCm,
		float WidthM,
		float DepthM,
		int32 GridN = 5);
};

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

	/**
	 * WP-3 neighbour scan: every StaticMeshActor whose axis-aligned
	 * bounds lie within RadiusM (default 30 m) of the plot rectangle,
	 * as a JSON array matching parti.site.NeighborBuilding (plot
	 * coordinates +x east, +y north, origin plot SW, metres).
	 * Returns "[]" when the scan ran and found nothing; empty string
	 * only when the scan could not run (no world / bad plot size),
	 * so "not scanned" is never reported as "no neighbours".
	 * Bounds are AABBs: a rotated building reports its bounding box,
	 * not its facade. Landscape/terrain actors are not
	 * StaticMeshActors and are excluded by construction; other
	 * on-site props are NOT filtered beyond IgnoreActor, and any
	 * box overlapping the plot is sent through so Python names it
	 * (neighbor_overlaps_plot) instead of C++ silently dropping it.
	 * UNVERIFIED on a real UE build until Navi compiles it.
	 */
	static FString ScanNeighborBuildingsJson(
		UWorld* World,
		const AActor* IgnoreActor,
		const FVector& OriginWorldCm,
		float WidthM,
		float DepthM,
		float RadiusM = 30.0f);
};

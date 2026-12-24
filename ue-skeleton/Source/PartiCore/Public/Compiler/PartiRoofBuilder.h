// DRAFT - UNVERIFIED. Never compiled (no UE install on the authoring
// machine). Declaration only, on purpose: the external concept's
// "complete compilable" RoofBuilder .cpp is NOT adopted as code -
// its API names are unverified, and its silent paths (early return
// on invalid boundary, parapet omitted after the slab is already
// committed, height-limit pitch clamp with a 30 cm headroom
// exception and a 40 cm rise floor that can both breach the limit,
// near-rectangle outline silently replaced by its bounding frame,
// non-rectangle fallback to a flat roof without a word) violate
// the receipt discipline. The Python contract in parti/geometry.py
// (roof_slope_z / plan_roof_ridge / plan_roof_frame /
// normalize_polygon / offset_polygon) is the spec; this builder
// implements it. Full gap list: docs/ue-compiler-evaluation.md
// (seventeenth concept).
#pragma once

#include "CoreMinimal.h"
#include "Data/PartiSkeletonTypes.h"
#include "Data/PartiStyleDNATypes.h"

namespace UE::Geometry { class FDynamicMesh3; }

// Every shortfall is named; the builder validates all parts before
// committing any geometry (no half-built roof), and a height-limit
// clamp is a proposal until the caller confirms it.
struct FPartiRoofReceipt
{
	TArray<FString> Degradations; // "roof: reason"
	FString FormUsed;             // flat_parapet | hip | gable |
	                              // concentric_fallback | none
	double DesiredRiseCm = 0.0;
	double AppliedRiseCm = 0.0;
	bool bShapeSubstituted = false; // near-rectangle -> frame
};

class PARTICORE_API FPartiRoofBuilder
{
public:
	// MaterialIDs extend the facade contract: 1 wall (parapet /
	// gable), 2 glass, 3 roof surface, 4 trim (coping / soffit /
	// fascia / ridge). S2 verifies slot assignment in engine.
	static constexpr int32 MatID_PrimaryWall = 1;
	static constexpr int32 MatID_Glass       = 2;
	static constexpr int32 MatID_RoofSurface = 3;
	static constexpr int32 MatID_Trim        = 4;

	// Construction constants below are conventions, not code or
	// regulation claims; each is a StyleDNA field candidate
	// (slab/parapet/ridge dimensions) once a second style needs a
	// different value. Subdivision counts are quality parameters
	// to be measured at spike time, not facts.
	//   roof slab 32 cm, pitched build-up 24 cm, parapet 28 cm,
	//   coping 10 cm + 5 cm drip overhang, ridge half-width 18 cm
	//   height 30 cm, gable wall 30 cm.
	//
	// Form naming is honest: the four-slope builder is a hip roof.
	// It has no gablets (山花), so it is not a 歇山
	// (hip-and-gable) roof; that form stays an unsupported trait
	// until built. Concavity above the monotonic bound (0.24) is
	// upturned eaves (反宇飞翘), also unbuilt - named as a gap,
	// never clamped silently.
	static FPartiRoofReceipt BuildRoofZone(
		const FPartiRoofZone& RoofData,
		const FPartiStyleDNA& Style,
		double BaseElevationCm,
		double GroundElevationCm,
		bool bConfirmHeightClamp,
		int32 SemanticPolyGroupId,
		UE::Geometry::FDynamicMesh3& OutMesh);
};

// DRAFT - UNVERIFIED. Never compiled (no UE install on the authoring
// machine). Declaration only, on purpose: the external concept's
// "complete compilable" FacadeBuilder .cpp is NOT adopted as code -
// its API names (FExtrudeMesh fields, MeshTransforms,
// DynamicMeshEditor, PlanarPolygon generator) are unverified, and
// its window layout is missing anchor/column keep-outs, rhythm,
// daylight priority and the daylight floor that the Python contract
// (parti/geometry.py layout_wall_windows) already pins. The C++
// builder implements that contract; it is not a second design.
// Full gap list: docs/ue-plugin-skeleton.md (eleventh concept).
#pragma once

#include "CoreMinimal.h"
#include "Data/PartiSkeletonTypes.h"
#include "Data/PartiStyleDNATypes.h"

namespace UE::Geometry { class FDynamicMesh3; }

// Every shortfall is named in the receipt; the builder never returns
// silently (no "wall too small -> nothing", no "window too small ->
// no window" without an entry here).
struct FPartiBuildReceipt
{
	TArray<FString> Degradations; // "segment_id: reason"
	int32 WindowCount = 0;
	double AchievedWwr = 0.0;
	double TargetWwr = 0.0;
};

class PARTICORE_API FPartiFacadeBuilder
{
public:
	// Wall-local frame: U along segment (start->end as ordered by
	// parti.skeleton.segment_endpoints_m, CCW around footprint),
	// V up, W = U x V = outward normal on every edge. Extrusion
	// goes inward (-W) by reveal depth; glass sits mid-reveal.
	// MaterialIDs: 1 wall, 2 glass (contract, S2 verifies).
	// Vertex colours: R rain streak, G moss, B edge wear - written
	// per-vertex-element with split normals at sharp edges, or the
	// edge-wear claim is not made (see skeleton doc).
	static FPartiBuildReceipt BuildWallSegment(
		const FPartiEnvelopeSegment& Segment,
		const FPartiStyleDNA& Style,
		UE::Geometry::FDynamicMesh3& OutMesh,
		TArray<FTransform>& OutLouverTransforms);
};

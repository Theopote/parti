// DRAFT - UNVERIFIED. Never compiled (no UE install on the authoring
// machine). Declaration only: the external concept's CameraDirector
// .cpp is not adopted as code. Its occlusion search (deterministic
// yaw candidates, then farthest-unoccluded degradation with a
// clearance buffer) is adopted as behaviour; its silence is not -
// every fallback tier, moved camera and failed terrain snap is
// named in the receipt (parti/review.py adjust_camera /
// validate_camera_plan / choose_interior_zone is the contract).
// Full gap list: docs/visual-review.md (eighteenth concept).
#pragma once

#include "CoreMinimal.h"
#include "Data/PartiSkeletonTypes.h"

class AActor;

// Per-view receipt: standard placement or named deviation.
struct FPartiCameraReceipt
{
	TArray<FString> Degradations;   // "camera_<view>: reason"
	TArray<FString> Adjustments;    // occlusion yaw / terrain snap /
	                                // distance degradation, per view
};

struct FPartiCameraConfig
{
	// No defaults that hide decisions: trace channel and the
	// ignore list are required inputs. Forgetting ActorsToIgnore
	// makes the building occlude itself; the interface must not
	// rely on the caller remembering (no default empty list).
	ECollisionChannel TraceChannel;
	double OcclusionClearanceCm = 120.0;
	double HumanEyeHeightCm = 165.0;
	double InteriorEyeHeightCm = 160.0;
	bool bSnapToTerrain = true;
	bool bDrawDebug = false;
};

class PARTIEDITOR_API FPartiCameraDirector
{
public:
	// Four standard views, matching parti/review.py plan_cameras:
	// entrance_eye (35 mm), aerial (50 mm, from best-view edge when
	// known - stated fallback to access edge, never silently
	// re-aimed at the primary facade), interior_out (24 mm),
	// facade_closeup (85 mm). The external concept built only
	// three; the closeup is not optional. Tilt-shift / vertical
	// correction is unbuilt and named as a gap in the receipt.
	//
	// Segment outward normals come from the CCW segment-direction
	// contract (increment 7): the director asserts them and alarms
	// on mismatch instead of guessing from orientation labels and
	// bounding-box centres. A double-check that silently switches
	// criterion at a dot threshold hides contract breakage.
	static FPartiCameraReceipt PlanViews(
		const FPartiSemanticSkeleton& Skeleton,
		const FPartiCameraConfig& Config,
		const TArray<AActor*>& ActorsToIgnore,
		TArray<struct FPartiCaptureViewRequest>& OutRequests,
		TArray<struct FPartiSemanticLabel>& OutLabels);
};

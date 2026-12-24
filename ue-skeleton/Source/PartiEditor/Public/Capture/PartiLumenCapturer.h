// DRAFT - UNVERIFIED. Never compiled (no UE install on the authoring
// machine). Declaration only: the external concept's "complete"
// capturer .cpp is not adopted as code; API names (ASceneCapture2D,
// bAlwaysPersistRenderingState, SCS_FinalToneCurveHDR,
// UGameplayStatics::GetViewProjectionMatrix,
// FSceneView::ProjectWorldToScreen, UKismetRenderingLibrary canvas
// draw, ImageWrapper JPEG) are verified at the capture spike
// (docs/visual-review.md, sixteenth concept). Contract corrections
// vs the source concept are encoded in this interface so they
// cannot be lost:
//  - every save result is checked and reported per image; a path
//    in the result is never proof the file was written;
//  - spawn/component failure ends the batch with a named error,
//    not a silent empty result;
//  - marks not drawn (behind / out of frame / edge / occluded)
//    are returned by id with reasons, never silently dropped, and
//    occluded marks are never labelled as if visible;
//  - FOV is derived from the planned focal length at one
//    conversion point (parti/review.py focal_to_hfov_deg), not a
//    hardcoded 60 degrees matching none of the planned views;
//  - filenames carry round + view + content hash, not second-
//    resolution timestamps that overwrite a same-second recapture;
//  - CancelCapture fires the cancelled delegate exactly once, so
//    callers never wait on a callback that will not come;
//  - the owner holds this object via UPROPERTY (GC contract);
//    AddToRoot is not a substitute for an owner.
#pragma once

#include "CoreMinimal.h"
#include "PartiLumenCapturer.generated.h"

class UWorld;

/** One semantic mark to project onto the labelled twin image. */
USTRUCT(BlueprintType)
struct FPartiSemanticLabel
{
	GENERATED_BODY()

	UPROPERTY()
	FName ElementId; // skeleton mark id, e.g. a wall segment id

	UPROPERTY()
	FVector WorldCenterCm = FVector::ZeroVector; // UE cm, left-handed
};

/** One planned viewpoint (from parti/review.py plan_cameras). */
USTRUCT(BlueprintType)
struct FPartiCaptureViewRequest
{
	GENERATED_BODY()

	UPROPERTY()
	FString ViewName; // entrance_eye | aerial | interior_out | facade_closeup

	UPROPERTY()
	FVector CameraLocationCm = FVector::ZeroVector;

	UPROPERTY()
	FRotator CameraRotation = FRotator::ZeroRotator;

	// Horizontal FOV derived from focal_mm at the single conversion
	// point; never a free-standing magic number.
	UPROPERTY()
	float HorizontalFovDegrees = 54.4f; // 35 mm reference
};

/** A mark that was not drawn, with the reason the reviewer needs. */
USTRUCT(BlueprintType)
struct FPartiDroppedLabel
{
	GENERATED_BODY()

	UPROPERTY()
	FName ElementId;

	// behind | out_of_frame | edge_clipped | occluded
	UPROPERTY()
	FString Reason;
};

/** Per-view outcome. Paths are claims; the Saved flags are proof. */
USTRUCT(BlueprintType)
struct FPartiCaptureViewResult
{
	GENERATED_BODY()

	UPROPERTY()
	FString ViewName;

	UPROPERTY()
	FString CleanImagePath;

	UPROPERTY()
	FString SoMImagePath;

	UPROPERTY()
	bool bCleanSaved = false;

	UPROPERTY()
	bool bSoMSaved = false;

	UPROPERTY()
	TArray<FPartiDroppedLabel> DroppedLabels;

	// Non-empty: this view failed; paths above must not be used.
	UPROPERTY()
	FString Error;
};

DECLARE_DELEGATE_OneParam(FPartiOnCaptureBatchCompleted,
	const TArray<FPartiCaptureViewResult>& /*Results*/);
DECLARE_DELEGATE(FPartiOnCaptureCancelled);

UCLASS()
class PARTIEDITOR_API UPartiLumenCapturer : public UObject
{
	GENERATED_BODY()

public:
	// Warm-up frames are a spike-measured parameter, not a
	// constant of nature: Lumen temporal convergence depends on
	// scene and version. Default is the source concept's 8 until
	// measured; the measured value and its evidence go in docs.
	static constexpr int32 DefaultWarmupFrames = 8;
	static constexpr int32 CaptureWidth = 1280;
	static constexpr int32 CaptureHeight = 720;

	/**
	 * Capture clean + Set-of-Mark twin images for each view.
	 * Exactly one of OnCompleted / OnCancelled fires, exactly once.
	 * ReadPixels-style synchronous readback, if used, is measured
	 * at the spike; "async" in the name must be earned, not claimed.
	 */
	void CaptureViewsAsync(
		UWorld* World,
		const TArray<FPartiCaptureViewRequest>& Requests,
		const TArray<FPartiSemanticLabel>& Labels,
		const FString& OutputDir,
		int32 RoundIndex,
		FPartiOnCaptureBatchCompleted OnCompleted,
		FPartiOnCaptureCancelled OnCancelled);

	/** Abort the batch; fires OnCancelled once, cleans up actors. */
	void CancelCapture();
};

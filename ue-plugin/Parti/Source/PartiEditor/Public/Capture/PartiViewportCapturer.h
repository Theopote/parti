#pragma once

#include "CoreMinimal.h"

/**
 * M3 Framework Contract: Captures the active UE5 Editor viewport to a PNG
 * under Saved/PartiCaptures/ for read-only architectural visual critique
 * (POST /v1/critique).
 */
class PARTIEDITOR_API FPartiViewportCapturer
{
public:
	/** Request a high-contrast viewport capture and return the target PNG path. */
	static FString CaptureActiveViewportPng(const FString& TagName = TEXT("hero"));
};

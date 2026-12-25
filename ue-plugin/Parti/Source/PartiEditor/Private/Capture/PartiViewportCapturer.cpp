#include "Capture/PartiViewportCapturer.h"
#include "HAL/FileManager.h"
#include "Misc/DateTime.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

FString FPartiViewportCapturer::CaptureActiveViewportPng(const FString& TagName)
{
	const FString Dir = FPaths::Combine(FPaths::ProjectSavedDir(), TEXT("PartiCaptures"));
	IFileManager::Get().MakeDirectory(*Dir, true);

	const FString Timestamp = FDateTime::Now().ToString(TEXT("%Y%m%d_%H%M%S"));
	const FString FilePath = FPaths::Combine(Dir, FString::Printf(TEXT("parti_%s_%s.png"), *TagName, *Timestamp));

	FScreenshotRequest::RequestScreenshot(FilePath, false, false);
	return FilePath;
}

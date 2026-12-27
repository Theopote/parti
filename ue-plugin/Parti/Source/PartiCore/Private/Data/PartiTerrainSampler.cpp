#include "Data/PartiTerrainSampler.h"
#include "CollisionQueryParams.h"
#include "Engine/World.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "GameFramework/Actor.h"

FString FPartiTerrainSampler::SampleWorldTerrainJson(
	UWorld* World,
	const AActor* IgnoreActor,
	const FVector& OriginWorldCm,
	float WidthM,
	float DepthM,
	int32 GridN)
{
	if (!World || GridN < 2 || WidthM <= 1.0f || DepthM <= 1.0f)
	{
		return FString();
	}

	const float CellM = FMath::Max(WidthM, DepthM) / static_cast<float>(GridN - 1);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(PartiTerrainTrace), false);
	if (IgnoreActor)
	{
		Params.AddIgnoredActor(IgnoreActor);
	}

	bool bAnyHit = false;
	TArray<FString> RowStrings;
	RowStrings.Reserve(GridN);

	for (int32 iy = 0; iy < GridN; ++iy)
	{
		const float YM = iy * CellM;
		TArray<FString> ColStrings;
		ColStrings.Reserve(GridN);

		for (int32 ix = 0; ix < GridN; ++ix)
		{
			const float XM = ix * CellM;
			// Parti (x east, y north) -> UE cm (x east, y south = -y)
			const FVector Start(OriginWorldCm.X + XM * 100.0, OriginWorldCm.Y - YM * 100.0, OriginWorldCm.Z + 5000.0);
			const FVector End(Start.X, Start.Y, OriginWorldCm.Z - 5000.0);

			FHitResult Hit;
			float RelZ = 0.0f;
			if (World->LineTraceSingleByChannel(Hit, Start, End, ECC_WorldStatic, Params))
			{
				bAnyHit = true;
				RelZ = static_cast<float>((Hit.Location.Z - OriginWorldCm.Z) / 100.0);
			}
			ColStrings.Add(FString::Printf(TEXT("%.3f"), RelZ));
		}
		RowStrings.Add(FString::Printf(TEXT("[%s]"), *FString::Join(ColStrings, TEXT(","))));
	}

	if (!bAnyHit)
	{
		return FString();
	}

	return FString::Printf(
		TEXT("{\"origin_x_m\":0.0,\"origin_y_m\":0.0,\"cell_size_m\":%.3f,\"heights_m\":[%s]}"),
		CellM,
		*FString::Join(RowStrings, TEXT(",")));
}

namespace
{
FString EscapeJsonName(const FString& Name)
{
	FString Out = Name;
	Out.ReplaceInline(TEXT("\\"), TEXT("\\\\"));
	Out.ReplaceInline(TEXT("\""), TEXT("\\\""));
	return Out;
}
} // namespace

FString FPartiTerrainSampler::ScanNeighborBuildingsJson(
	UWorld* World,
	const AActor* IgnoreActor,
	const FVector& OriginWorldCm,
	float WidthM,
	float DepthM,
	float RadiusM)
{
	if (!World || WidthM <= 1.0f || DepthM <= 1.0f || RadiusM <= 0.0f)
	{
		return FString();
	}

	TArray<FString> Entries;
	for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
	{
		const AStaticMeshActor* Actor = *It;
		if (!Actor || Actor == IgnoreActor)
		{
			continue;
		}
		const FString Label = Actor->GetActorNameOrLabel();
		const FString LowLabel = Label.ToLower();
		// Skip sky domes, ground planes, landscapes, and Parti's own baked assets
		if (LowLabel.Contains(TEXT("skysphere")) || LowLabel.Contains(TEXT("skydome")) ||
			LowLabel.Contains(TEXT("backdrop")) || LowLabel.Contains(TEXT("floor")) ||
			LowLabel.Contains(TEXT("ground")) || LowLabel.Contains(TEXT("plane")) ||
			LowLabel.Contains(TEXT("landscape")) || LowLabel.Contains(TEXT("parti")))
		{
			continue;
		}
		FVector BoundsOrigin;
		FVector BoundsExtent;
		Actor->GetActorBounds(false, BoundsOrigin, BoundsExtent);
		if (BoundsExtent.X <= 0.0 || BoundsExtent.Y <= 0.0
			|| BoundsExtent.Z < 50.0
			|| BoundsExtent.X > 15000.0 || BoundsExtent.Y > 15000.0)
		{
			continue;
		}
		// UE cm (x east, y south) -> Parti plot m (x east, y north).
		const float MinX = static_cast<float>(
			(BoundsOrigin.X - BoundsExtent.X - OriginWorldCm.X) / 100.0);
		const float MaxX = static_cast<float>(
			(BoundsOrigin.X + BoundsExtent.X - OriginWorldCm.X) / 100.0);
		const float MinY = static_cast<float>(
			-(BoundsOrigin.Y + BoundsExtent.Y - OriginWorldCm.Y) / 100.0);
		const float MaxY = static_cast<float>(
			-(BoundsOrigin.Y - BoundsExtent.Y - OriginWorldCm.Y) / 100.0);
		const float HeightM = static_cast<float>(BoundsExtent.Z * 2.0 / 100.0);
		const float BaseZ = static_cast<float>(
			(BoundsOrigin.Z - BoundsExtent.Z - OriginWorldCm.Z) / 100.0);

		const float Dx = FMath::Max3(-MaxX, MinX - WidthM, 0.0f);
		const float Dy = FMath::Max3(-MaxY, MinY - DepthM, 0.0f);
		if (FMath::Sqrt(Dx * Dx + Dy * Dy) > RadiusM)
		{
			continue;
		}
		Entries.Add(FString::Printf(
			TEXT("{\"name\":\"%s\",\"min_x_m\":%.2f,\"min_y_m\":%.2f,"
				 "\"max_x_m\":%.2f,\"max_y_m\":%.2f,\"height_m\":%.2f,"
				 "\"base_z_m\":%.2f}"),
			*EscapeJsonName(Label),
			MinX, MinY, MaxX, MaxY, HeightM, BaseZ));
	}
	return FString::Printf(TEXT("[%s]"), *FString::Join(Entries, TEXT(",")));
}

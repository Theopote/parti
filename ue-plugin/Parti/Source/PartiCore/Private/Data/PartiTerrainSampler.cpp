#include "Data/PartiTerrainSampler.h"
#include "CollisionQueryParams.h"
#include "Engine/World.h"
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

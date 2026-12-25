#pragma once

#include "CoreMinimal.h"
#include "PartiSitePolygonTypes.generated.h"

/**
 * M2 Framework Contract: Arbitrary 2D site boundary drawn in UE5 viewport
 * (mirrors parti/plot_polygon.py PlotPolygon).
 */
USTRUCT(BlueprintType)
struct PARTICORE_API FPartiPlotPolygon
{
	GENERATED_BODY()

	/** 2D site vertices in metres (Parti frame: +X east, +Y north). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Site")
	TArray<FVector2D> VerticesM;

	/** Indices of edges facing a street (used to orient primary facade). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Site")
	TArray<int32> StreetEdgeIndices;

	/** Optional per-edge inward setback distances in metres. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Site")
	TArray<float> SetbacksM;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Site")
	float NorthOffsetDeg = 0.0f;
};

/** Result returned by POST /v1/site/polygon. */
USTRUCT(BlueprintType)
struct PARTICORE_API FPartiBuildableEnvelope
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Site")
	float PlotAreaM2 = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Site")
	float SetbackAreaM2 = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Site")
	float DominantAngleDeg = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Site")
	FVector2D BuildableOriginM = FVector2D::ZeroVector;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Site")
	float BuildableWidthM = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Site")
	float BuildableDepthM = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Parti|Site")
	float UtilizationRatio = 0.0f;
};

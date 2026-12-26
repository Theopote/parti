#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Data/PartiSitePolygonTypes.h"
#include "PartiSiteBoundaryActor.generated.h"

class USplineComponent;

/**
 * M2 Interactive Site Boundary Actor.
 * Drag or Alt-drag the closed linear USplineComponent points directly in the
 * UE5 viewport to define any arbitrary polygon parcel (trapezoid, corner lot,
 * angled street frontage), then click "Solve Drawn Site Polygon" in Parti Studio.
 */
UCLASS(Blueprintable, Placeable)
class PARTICORE_API APartiSiteBoundaryActor : public AActor
{
	GENERATED_BODY()

public:
	APartiSiteBoundaryActor();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Parti|Site")
	TObjectPtr<USplineComponent> BoundarySpline;

	/** Index of the primary street-facing edge (0 = between point 0 and 1). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Site", meta = (ClampMin = "0"))
	int32 StreetEdgeIndex = 0;

	/** Uniform inward setback distance in metres applied to all parcel edges. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Parti|Site", meta = (ClampMin = "0.0"))
	float UniformSetbackM = 2.0f;

	/** Extract world-space spline vertices in Parti metres (+X east, +Y north). */
	UFUNCTION(BlueprintCallable, Category = "Parti|Site")
	FPartiPlotPolygon ExtractPlotPolygon() const;

	/** Serialize this site polygon into the exact JSON body for POST /v1/site/polygon. */
	FString BuildPlotPolygonJson() const;
};

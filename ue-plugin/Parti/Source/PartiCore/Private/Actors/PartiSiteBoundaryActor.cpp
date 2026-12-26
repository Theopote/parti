#include "Actors/PartiSiteBoundaryActor.h"
#include "Components/SplineComponent.h"

APartiSiteBoundaryActor::APartiSiteBoundaryActor()
{
	PrimaryActorTick.bCanEverTick = false;

	BoundarySpline = CreateDefaultSubobject<USplineComponent>(TEXT("SiteBoundarySpline"));
	SetRootComponent(BoundarySpline);
	BoundarySpline->SetClosedLoop(true);
	BoundarySpline->ClearSplinePoints(false);

	// Default 24m x 20m editable parcel in UE cm (x east, y south = -y)
	const TArray<FVector> DefaultPts = {
		FVector(0.0, 0.0, 0.0),
		FVector(2400.0, 0.0, 0.0),
		FVector(2400.0, -2000.0, 0.0),
		FVector(0.0, -2000.0, 0.0),
	};
	for (int32 i = 0; i < DefaultPts.Num(); ++i)
	{
		BoundarySpline->AddSplinePoint(DefaultPts[i], ESplineCoordinateSpace::Local, false);
		BoundarySpline->SetSplinePointType(i, ESplinePointType::Linear, false);
	}
	BoundarySpline->UpdateSpline();
}

FPartiPlotPolygon APartiSiteBoundaryActor::ExtractPlotPolygon() const
{
	FPartiPlotPolygon Out;
	if (!BoundarySpline)
	{
		return Out;
	}
	const int32 NumPts = BoundarySpline->GetNumberOfSplinePoints();
	Out.VerticesM.Reserve(NumPts);
	Out.SetbacksM.Reserve(NumPts);
	for (int32 i = 0; i < NumPts; ++i)
	{
		const FVector WorldCm = BoundarySpline->GetLocationAtSplinePoint(i, ESplineCoordinateSpace::World);
		// UE cm (x east, y south) -> Parti metres (x east, y north = -y)
		Out.VerticesM.Add(FVector2D(WorldCm.X / 100.0, -WorldCm.Y / 100.0));
		Out.SetbacksM.Add(FMath::Max(0.0f, UniformSetbackM));
	}
	Out.StreetEdgeIndices.Add(FMath::Clamp(StreetEdgeIndex, 0, FMath::Max(0, NumPts - 1)));
	return Out;
}

FString APartiSiteBoundaryActor::BuildPlotPolygonJson() const
{
	const FPartiPlotPolygon Plot = ExtractPlotPolygon();
	TArray<FString> VertStrs;
	TArray<FString> SbStrs;
	for (const FVector2D& V : Plot.VerticesM)
	{
		VertStrs.Add(FString::Printf(TEXT("[%.3f,%.3f]"), V.X, V.Y));
	}
	for (float Sb : Plot.SetbacksM)
	{
		SbStrs.Add(FString::Printf(TEXT("%.3f"), Sb));
	}
	const int32 StreetIdx = Plot.StreetEdgeIndices.Num() > 0 ? Plot.StreetEdgeIndices[0] : 0;
	return FString::Printf(
		TEXT("{\"vertices_m\":[%s],\"street_edge_indices\":[%d],\"setbacks_m\":[%s]}"),
		*FString::Join(VertStrs, TEXT(",")),
		StreetIdx,
		*FString::Join(SbStrs, TEXT(",")));
}

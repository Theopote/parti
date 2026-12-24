// DRAFT - UNVERIFIED. Never compiled (no UE install on the authoring
// machine); UHT/USTRUCT details must be checked at spike S0.
// Contract mirror of parti/skeleton.py: field names track the Python
// IR; lengths here are centimetres AFTER the single conversion point
// (PartiJsonParser), the IR/JSON side stays metres. See
// docs/ue-plugin-skeleton.md for the field-by-field mapping and gaps.
#pragma once

#include "CoreMinimal.h"
#include "PartiSkeletonTypes.generated.h"

// UHT cannot nest TArray<TArray<FVector2D>> and FJsonObjectConverter
// cannot map [[x,y],...]; polygons get a wrapper + explicit parsing.
USTRUCT(BlueprintType)
struct FPartiPolygon2D
{
	GENERATED_BODY()
	// UE cm, left-handed (y flipped at parse). Winding normalised by
	// the parser (y-flip reverses orientation; see geometry.py
	// to_ue_polygon_cm contract + test).
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TArray<FVector2D> PointsCm;
};

UENUM(BlueprintType)
enum class EPartiOrientation : uint8
{
	North, South, East, West
	// No "Unknown" fallback value on purpose: an unrecognised string
	// is a parse error collected by name, never silently South.
};

UENUM(BlueprintType)
enum class EPartiFacadeHierarchy : uint8
{
	Primary, Secondary, Service
};

UENUM(BlueprintType)
enum class EPartiDaylightPriority : uint8
{
	High, DiffusedOnly, Low, None
	// Python v0 emits high|diffused_only|none; Low reserved so the
	// contract does not need a breaking change when it appears.
};

UENUM(BlueprintType)
enum class EPartiPrivacyLevel : uint8
{
	Public, SemiPublic, Private
};

// Room function is an enum, not free FName: mirrors parti.ir.RoomUse.
// Unknown use strings are parse errors, not new categories.
UENUM(BlueprintType)
enum class EPartiRoomUse : uint8
{
	Living, Bedroom, Kitchen, Bathroom, Study, Dining, Entry,
	Corridor, CafeSeating, Counter, Storage, Office, Meeting,
	Wc, Utility, Pantry, Stair
};

USTRUCT(BlueprintType)
struct FPartiSiteSemantics
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FVector2D NorthVector2D = FVector2D(0.0, 1.0);
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double GroundElevationCm = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	EPartiOrientation AccessEdge = EPartiOrientation::South;
	// Optional edges: bHas* false = unknown, never invented.
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	bool bHasBestViewEdge = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	EPartiOrientation BestViewEdge = EPartiOrientation::South;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	bool bHasNoiseEdge = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	EPartiOrientation NoiseEdge = EPartiOrientation::North;
};

USTRUCT(BlueprintType)
struct FPartiLevel
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	int32 Index = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double ElevationCm = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double FloorHeightCm = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double SlabThicknessCm = 20.0; // nominal, coordination only
};

USTRUCT(BlueprintType)
struct FPartiColumn
{
	GENERATED_BODY()
	// Integer grid indices (source concept) instead of grid_ref
	// strings: cheaper and type-safe in C++; the string ref ("C3")
	// stays a Python-side label. Indices must be range-checked
	// against GridXCm/GridYCm at parse time, by name on failure.
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	int32 GridIndexX = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	int32 GridIndexY = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	bool bIsCorner = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	bool bLoadBearing = true; // coordination assumption, stated
};

USTRUCT(BlueprintType)
struct FPartiCantileverEdge
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	int32 EdgeIndex = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double OverhangCm = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	bool bRequiresSupportExpression = false;
	// Contract reserved; Python v0 requests yield a named gap.
};

USTRUCT(BlueprintType)
struct FPartiSlab
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	int32 Floor = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FPartiPolygon2D Boundary;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TArray<FPartiPolygon2D> Voids; // atrium: gap in v0, field kept
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TArray<FPartiCantileverEdge> CantileverEdges;
};

USTRUCT(BlueprintType)
struct FPartiRoofZone
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FName Role = TEXT("roof"); // roof | terrace (terrace: gap v0)
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	bool bHasMaxRidgeHeight = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double MaxRidgeHeightCm = 0.0;
};

USTRUCT(BlueprintType)
struct FPartiSpatialZone
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FString Id;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	EPartiRoomUse Use = EPartiRoomUse::Living;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	int32 Floor = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FPartiPolygon2D Polygon;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	EPartiDaylightPriority DaylightPriority = EPartiDaylightPriority::None;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	EPartiPrivacyLevel PrivacyLevel = EPartiPrivacyLevel::Private;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	bool bDoubleHeight = false; // gap in v0, field kept
};

USTRUCT(BlueprintType)
struct FPartiSemanticAnchor
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FName Kind; // entrance | window_zone (open set, validated in parser)
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double UPosition = 0.5; // 0..1 along segment, range-checked
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double MinWidthCm = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double MinHeightCm = 0.0;
};

USTRUCT(BlueprintType)
struct FPartiEnvelopeSegment
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FString Id;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	EPartiOrientation Edge = EPartiOrientation::South;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	int32 Floor = 0;
	// Along-wall offsets + explicit endpoints: Python derives segments
	// per edge; the UE builder needs world endpoints. Both carried so
	// neither side recomputes the other's convention silently.
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FVector2D StartCm = FVector2D::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FVector2D EndCm = FVector2D::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double BaseElevationCm = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double HeightCm = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FString AdjacentZoneId;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	EPartiRoomUse AdjacentUse = EPartiRoomUse::Living;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	EPartiFacadeHierarchy Hierarchy = EPartiFacadeHierarchy::Secondary;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	EPartiDaylightPriority DaylightPriority = EPartiDaylightPriority::None;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TArray<FPartiSemanticAnchor> Anchors;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FString ContentHash; // dirty-segment diff, from Python skeleton

	double GetLengthCm() const
	{
		return FVector2D::Distance(StartCm, EndCm);
	}
};

USTRUCT(BlueprintType)
struct FPartiSemanticSkeleton
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FPartiSiteSemantics Site;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TArray<double> GridXCm;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TArray<double> GridYCm;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TArray<FPartiLevel> Levels;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TArray<FPartiColumn> Columns;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TArray<FPartiSlab> Slabs;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FPartiRoofZone RoofZone;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TArray<FPartiSpatialZone> Zones;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TArray<FPartiEnvelopeSegment> EnvelopeSegments;
	// Cores (stair footprint per floor) omitted in week-1 draft:
	// Python Core exists; add FPartiCore before multi-floor UE work,
	// tracked in docs/ue-plugin-skeleton.md gaps table.
};

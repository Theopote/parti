// DRAFT - UNVERIFIED. Never compiled (no UE install on the authoring
// machine); UHT/USTRUCT details must be checked at spike S0.
// Contract mirror of parti/style.py StyleDNA v1 (six dimensions).
// Lengths are centimetres after the single conversion point; ratios
// and degrees pass through. Fields the UE backend cannot express yet
// are carried, not dropped: dropping them at parse would be silent
// degradation. See docs/ue-plugin-skeleton.md.
#pragma once

#include "CoreMinimal.h"
#include "PartiSkeletonTypes.h"
#include "PartiStyleDNATypes.generated.h"

USTRUCT(BlueprintType)
struct FPartiRoofGrammar
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FName Type = TEXT("any"); // any | flat | gable | hip
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double PitchDeg = 30.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double EaveDepthCm = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double CurveConcavity = 0.0; // 举折, 0..0.5, range-checked
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	bool bRidgeOrnament = false;
};

USTRUCT(BlueprintType)
struct FPartiShadingGrammar
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FName Type = TEXT("none"); // none | vertical_timber_louvers | ...
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double SpacingCm = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double DepthCm = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TArray<EPartiRoomUse> ApplyToUses;
};

USTRUCT(BlueprintType)
struct FPartiFenestrationGrammar
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double WindowRatioTarget = 0.25;
	// Per-orientation WWR; -1 = unset (fall back to target, stated).
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double WwrNorth = -1.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double WwrSouth = -1.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double WwrEast = -1.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double WwrWest = -1.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TArray<double> WindowWidthsCm;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double WindowSillCm = 90.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double WindowHeightCm = 150.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double OpeningAspectRatio = 0.0; // 0 = unset
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double ArchRiseRatio = 0.0; // 0 = rectangular
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FString RhythmPattern; // e.g. "A-B-A-B-A", "" = unset
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double WallRevealDepthCm = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FPartiShadingGrammar Shading;
};

USTRUCT(BlueprintType)
struct FPartiWeatheringRules
{
	GENERATED_BODY()
	// Defaults near zero: new buildings stay new unless asked.
	UPROPERTY(EditAnywhere, BlueprintReadWrite,
		meta = (ClampMin = "0.0", ClampMax = "1.0"))
	double RainStreak = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double MossHeightCm = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite,
		meta = (ClampMin = "0.0", ClampMax = "1.0"))
	double EdgeWear = 0.0;
};

USTRUCT(BlueprintType)
struct FPartiOrnamentNode
{
	GENERATED_BODY()
	// Anchor interface only. No prompt field: GenAI ornament
	// generation is rejected (docs/decisions.md); a parametric
	// ornament backend may fill these anchors later.
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FName AnchorTag;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FName Kind;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double ScaleCm = 0.0;
};

USTRUCT(BlueprintType)
struct FPartiMaterialPalette
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FName Wall;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FName Roof;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FName Floor;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FName Accent;
};

USTRUCT(BlueprintType)
struct FPartiStyleDNA
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FString Id;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FString Name;
	// 1 massing & proportion
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FName Symmetry = TEXT("none"); // none | preferred | axial
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double SymmetryBias = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FName Composition = TEXT("plain"); // plain | tripartite | grid | free
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FVector TripartiteRatio = FVector(0.0, 1.0, 0.0); // base/shaft/crown
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double Emphasis = 0.0; // -1 horizontal .. +1 vertical
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FName CornerTreatment = TEXT("plain");
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double BasePlinthHeightCm = 0.0;
	// 2 tectonics & structure (coordination, not calculation)
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FName StructureExposure = TEXT("concealed");
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FName ColumnShape = TEXT("none");
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double ColumnRadiusRatio = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double ColumnEntasis = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FName CantileverStrategy = TEXT("none");
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FPartiRoofGrammar Roof;
	// 3 fenestration
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FPartiFenestrationGrammar Fenestration;
	// 4 detailing
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double ReliefDepthCm = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double OrnamentDensity = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double MoldingComplexity = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FPartiPolygon2D CorniceProfile2D; // sweep profile, cm
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double PanelJointModuleCm = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double PanelJointGrooveCm = 0.0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TArray<FPartiOrnamentNode> OrnamentNodes;
	// 5 material & weathering (backend deferred; IR reserved)
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FPartiMaterialPalette Palette;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	FPartiWeatheringRules Weathering;
	// 6 lighting (backend deferred; IR reserved)
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	double LightingWashTempK = 0.0; // 0 = unset, else 1800..6500
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TArray<FString> LightingAccentTargets;
	UPROPERTY(EditAnywhere, BlueprintReadWrite)
	TArray<FString> UnsupportedTraits; // named, never dropped
};

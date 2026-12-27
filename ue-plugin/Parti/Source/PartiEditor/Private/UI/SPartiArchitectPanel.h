#pragma once

#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/Input/SComboBox.h"

class APartiBuildingActor;

/** Dockable UE5 Slate panel for Parti Architect Studio (Bilingual ZH / EN). */
class SPartiArchitectPanel : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SPartiArchitectPanel) {}
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);

private:
	FText L(const TCHAR* En, const TCHAR* Zh) const;
	FReply OnToggleLanguageClicked();
	FReply OnPlaceAnchorAtViewportClicked();
	FReply OnGenerateClicked(bool bMasterplan);
	FReply OnCompileFormRecipeClicked();
	FReply OnCycleCameraViewClicked();
	FReply OnDesignFromPromptClicked();
	FReply OnCompareCandidatesClicked();
	FReply OnLockCurrentStyleClicked();
	FReply OnLockCurrentTypologyClicked();
	FReply OnCaptureAndCritiqueClicked();
	FReply OnSpawnOrSolveSitePolygonClicked();
	FReply OnCheckBackendClicked();
	FReply OnStartBackendClicked();
	FReply OnNextVariantClicked();
	FReply OnOpenSvgPlanClicked();
	FReply OnRollbackClicked();
	FReply OnApplyLlmSettingsClicked(bool bClear);
	FReply OnTestLlmConnectionClicked();
	FReply OnBakeNaniteClicked();
	void RefreshModelsForProvider(const FString& ProviderName);
	APartiBuildingActor* FindOrSpawnPartiActor();
	FVector ComputeViewportPlacementPoint(UWorld* World) const;

	bool bUseChinese = true;
	int32 CurrentSeed = 0;
	int32 CurrentCameraViewIndex = 0;

	TArray<TSharedPtr<FString>> ProgramOptions;
	TArray<TSharedPtr<FString>> TypologyOptions;
	TArray<TSharedPtr<FString>> StyleOptions;
	TArray<TSharedPtr<FString>> LayoutOptions;
	TArray<TSharedPtr<FString>> FormPresetOptions;
	TArray<TSharedPtr<FString>> RoofFormOptions;
	TArray<TSharedPtr<FString>> LlmProviderOptions;
	TArray<TSharedPtr<FString>> LlmModelOptions;

	TSharedPtr<FString> SelectedProgram;
	TSharedPtr<FString> SelectedTypology;
	TSharedPtr<FString> SelectedStyle;
	TSharedPtr<FString> SelectedLayout;
	TSharedPtr<FString> SelectedFormPreset;
	TSharedPtr<FString> SelectedRoofForm;
	TSharedPtr<FString> SelectedLlmProvider;
	TSharedPtr<FString> SelectedLlmModel;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> LlmModelCombo;

	FString BackendUrl = TEXT("http://127.0.0.1:18765");
	FString DesignPrompt = TEXT("24x20米南向新中式两层合院别墅");
	FString LlmBaseUrl;
	FString LlmModel = TEXT("gemini-2.5-flash");
	FString LlmApiKey;
	FString StatusText = TEXT("就绪。请点击“检查连接”确认本地后端（127.0.0.1:18765）在线。");
};

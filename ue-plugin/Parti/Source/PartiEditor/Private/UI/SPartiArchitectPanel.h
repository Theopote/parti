#pragma once

#include "CoreMinimal.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/Input/SComboBox.h"

class APartiBuildingActor;
struct FPartiPanelOptions;

/** Dockable UE5 Slate panel for Parti Architect Studio (Bilingual ZH / EN). */
class SPartiArchitectPanel : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SPartiArchitectPanel) {}
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);

	// Increment 119: while a design-from-brief request is in
	// flight, mirror the actor status (compile receipt +
	// deliberation chain) into the panel status box.
	virtual void Tick(const FGeometry& AllottedGeometry,
		const double InCurrentTime,
		const float InDeltaTime) override;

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
	FReply OnApplyCritiqueProposalClicked();
	FReply OnSpawnOrSolveSitePolygonClicked();
	FReply OnCheckBackendClicked();
	FReply OnStartBackendClicked();
	FReply OnNextVariantClicked();
	FReply OnOpenSvgPlanClicked();
	FReply OnUndoLocalClicked();
	FReply OnRollbackClicked();
	FReply OnApplyLlmSettingsClicked(bool bClear);
	FReply OnTestLlmConnectionClicked();
	FReply OnBakeNaniteClicked();
	// Increment 183: replace the six dropdown lists with
	// the backend-served options, preserving each selection
	// by value; a selection the backend no longer offers is
	// reset to the first option and named in the status, an
	// empty list keeps the offline default and is named.
	void ApplyPanelOptions(const FPartiPanelOptions& Options);
	void RefreshModelsForProvider(const FString& ProviderName);
	void SelectProviderByName(const FString& ProviderName);
	void SelectBaseUrlForProvider(const FString& ProviderName);
	FString DetectProviderFromApiKey(const FString& Key) const;
	APartiBuildingActor* FindOrSpawnPartiActor();
	FVector ComputeViewportPlacementPoint(UWorld* World) const;

	bool bUseChinese = true;
	bool bCustomBaseUrlMode = false;
	int32 CurrentSeed = 0;
	int32 CurrentCameraViewIndex = 0;
	// 0 = SingleBuilding, 1 = Masterplan, 2 = FormRecipe
	int32 LastGenerationMode = 0;

	TArray<TSharedPtr<FString>> ProgramOptions;
	TArray<TSharedPtr<FString>> TypologyOptions;
	TArray<TSharedPtr<FString>> StyleOptions;
	TArray<TSharedPtr<FString>> LayoutOptions;
	TArray<TSharedPtr<FString>> FormPresetOptions;
	TArray<TSharedPtr<FString>> RoofFormOptions;
	TArray<TSharedPtr<FString>> LlmProviderOptions;
	TArray<TSharedPtr<FString>> LlmModelOptions;
	TArray<TSharedPtr<FString>> LlmBaseUrlOptions;

	TSharedPtr<FString> SelectedProgram;
	TSharedPtr<FString> SelectedTypology;
	TSharedPtr<FString> SelectedStyle;
	TSharedPtr<FString> SelectedLayout;
	TSharedPtr<FString> SelectedFormPreset;
	TSharedPtr<FString> SelectedRoofForm;
	TSharedPtr<FString> SelectedLlmProvider;
	TSharedPtr<FString> SelectedLlmModel;
	TSharedPtr<FString> SelectedLlmBaseUrlOption;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> ProgramCombo;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> TypologyCombo;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> StyleCombo;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> LayoutCombo;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> FormPresetCombo;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> RoofFormCombo;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> LlmProviderCombo;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> LlmModelCombo;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> LlmBaseUrlCombo;

	FString BackendUrl = TEXT("http://127.0.0.1:18765");
	FString DesignPrompt = TEXT("24x20米南向新中式两层合院别墅");
	FString LlmBaseUrl;
	FString LlmModel = TEXT("gemini-2.5-flash");
	FString LlmApiKey;
	// Increment 158 (WP-9): external-asset mapping text,
	// "semantic = /Game/..." per line; empty = no mapping.
	FString ExternalAssetMappingText;
	// Pre-validate before dispatch; on invalid text sets
	// StatusText naming every bad line and returns false so
	// nothing is sent with a partial mapping.
	bool ValidateExternalAssetMappingText();
	FString StatusText = TEXT("就绪。下拉选项尚未从后端加载（当前仅离线默认单值）；请点击“检查连接”确认本地后端（127.0.0.1:18765）在线并加载选项。");
	// Increment 165: proposals from the last critique,
	// verbatim JSON array; applied one at a time, each
	// only on an explicit confirm-button click. The
	// index advances only after a successful apply, so
	// a failed proposal stays retryable and named.
	FString PendingCritiqueProposalsJson;
	int32 NextCritiqueProposalIndex = 0;
	// Base typology/style the next proposal redesigns
	// from; updated after a successful change_typology
	// / switch_style so later proposals build on the
	// applied state, not the pre-critique selection.
	FString CritiqueBaseTypology;
	FString CritiqueBaseStyle;
	// Increment 119: actor whose design status Tick mirrors.
	TWeakObjectPtr<APartiBuildingActor> DesignStatusActor;
	bool bAwaitingDesignStatus = false;
};

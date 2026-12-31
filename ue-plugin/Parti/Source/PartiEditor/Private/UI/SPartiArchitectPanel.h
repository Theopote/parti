#pragma once

#include "CoreMinimal.h"
#include "Network/PartiBackendClient.h"
#include "Widgets/Input/SComboBox.h"
#include "Widgets/SCompoundWidget.h"

class APartiBuildingActor;
class SVerticalBox;
class SWidgetSwitcher;

/** Dockable UE5 Slate panel for Parti Studio (UI v3: Design / Compare / Delivery + Settings, Bilingual ZH / EN). */
class SPartiArchitectPanel : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SPartiArchitectPanel) {}
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs);

	// Increment 119/190: while an async generation request
	// (design-from-brief, single/masterplan compile, FormRecipe
	// compile) is in flight, mirror the actor status (compile
	// receipt + deliberation chain) into the panel status box
	// when its structured state reaches a terminal verdict.
	virtual void Tick(const FGeometry& AllottedGeometry,
		const double InCurrentTime,
		const float InDeltaTime) override;

private:
	// UI v3 tab builders
	TSharedRef<SWidget> BuildTopBar();
	TSharedRef<SWidget> BuildTabBar();
	TSharedRef<SWidget> BuildDesignTab();
	TSharedRef<SWidget> BuildCompareTab();
	TSharedRef<SWidget> BuildDeliveryTab();
	TSharedRef<SWidget> BuildSettingsTab();
	void RebuildCandidatesList();
	void RebuildDegradationsList();
	int32 GetDeliveryBadgeCount() const;
	int32 GetPendingCritiqueCount() const;
	FText GetCurrentCritiqueSummaryText() const;

	FText L(const TCHAR* En, const TCHAR* Zh) const;
	FReply OnSelectTabClicked(int32 TabIndex);
	FReply OnToggleSettingsClicked();
	FReply OnToggleSculptModeClicked();
	FReply OnToggleLockClicked(const FString& ElementId, const FString& Kind, const FString& Value);
	FReply OnToggleLanguageClicked();
	FReply OnPlaceAnchorAtViewportClicked();
	FReply OnGenerateClicked(bool bMasterplan);
	FReply OnCompileFormRecipeClicked();
	FReply OnCycleCameraViewClicked();
	FReply OnDesignFromPromptClicked();
	FReply OnCompareCandidatesClicked();
	FReply OnSelectCandidateCardClicked(int32 Index);
	FReply OnApplySelectedCandidateClicked();
	FReply OnLockCurrentStyleClicked();
	FReply OnLockCurrentTypologyClicked();
	FReply OnCaptureAndCritiqueClicked();
	FReply OnApplyCritiqueProposalClicked();
	FReply OnSkipCritiqueProposalClicked();
	FReply OnSpawnOrSolveSitePolygonClicked();
	FReply OnCheckBackendClicked();
	FReply OnStartBackendClicked();
	FReply OnNextVariantClicked();
	FReply OnOpenSvgPlanClicked();
	FReply OnUndoLocalClicked();
	FReply OnRollbackClicked();
	FReply OnSaveSessionClicked();
	FReply OnRestoreSessionClicked();
	FReply OnApplyLlmSettingsClicked(bool bClear);
	FReply OnTestLlmConnectionClicked();
	FReply OnFetchLiveModelsClicked();
	void ApplyLiveModelList(const TArray<FString>& LiveModels);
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

	// UI v3 navigation & connection state
	// ActiveTabIndex: 0 = Design, 1 = Compare, 2 = Delivery
	int32 ActiveTabIndex = 0;
	bool bShowSettings = false;
	bool bBackendConnected = false;
	bool bLlmActive = false;
	bool bMasterplanScope = false;
	int32 SessionVersion = 1;

	// Per-condition lock states (synced via /v1/session/lock & /v1/session/unlock)
	TSet<FString> LockedElements;

	bool bUseChinese = true;
	bool bCustomBaseUrlMode = false;
	bool bCustomModelMode = false;
	float AutoCheckBackendTimer = -1.0f;
	int32 CurrentSeed = 0;
	int32 CurrentCameraViewIndex = 0;
	// 0 = SingleBuilding, 1 = Masterplan, 2 = FormRecipe
	int32 LastGenerationMode = 0;

	TArray<TSharedPtr<FString>> ScopeOptions;
	TArray<TSharedPtr<FString>> ProgramOptions;
	TArray<TSharedPtr<FString>> TypologyOptions;
	TArray<TSharedPtr<FString>> StyleOptions;
	TArray<TSharedPtr<FString>> LayoutOptions;
	TArray<TSharedPtr<FString>> FormPresetOptions;
	TArray<TSharedPtr<FString>> RoofFormOptions;
	TArray<TSharedPtr<FString>> LlmProviderOptions;
	TArray<TSharedPtr<FString>> LlmModelOptions;
	TArray<TSharedPtr<FString>> LlmBaseUrlOptions;

	TSharedPtr<FString> SelectedScope;
	TSharedPtr<FString> SelectedProgram;
	TSharedPtr<FString> SelectedTypology;
	TSharedPtr<FString> SelectedStyle;
	TSharedPtr<FString> SelectedLayout;
	TSharedPtr<FString> SelectedFormPreset;
	TSharedPtr<FString> SelectedRoofForm;
	TSharedPtr<FString> SelectedLlmProvider;
	TSharedPtr<FString> SelectedLlmModel;
	TSharedPtr<FString> SelectedLlmBaseUrlOption;

	TSharedPtr<SComboBox<TSharedPtr<FString>>> ScopeCombo;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> ProgramCombo;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> TypologyCombo;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> StyleCombo;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> LayoutCombo;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> FormPresetCombo;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> RoofFormCombo;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> LlmProviderCombo;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> LlmModelCombo;
	TSharedPtr<SComboBox<TSharedPtr<FString>>> LlmBaseUrlCombo;

	TSharedPtr<SWidgetSwitcher> MainSwitcher;
	TSharedPtr<SVerticalBox> CandidatesListBox;
	TSharedPtr<SVerticalBox> DegradationsListBox;

	// UI v3 Compare tab state (no auto-selection)
	TArray<FPartiCandidateInfo> CompareCandidates;
	int32 SelectedCandidateIndex = INDEX_NONE;
	FString SelectionReasonText;

	// UI v3 Delivery tab degradation items
	TArray<FString> LatestDegradationNotes;

	FString BackendUrl = TEXT("http://127.0.0.1:18765");
	FString DesignPrompt = TEXT("24x20米南向新中式两层合院别墅");
	FString LlmBaseUrl;
	FString LlmModel = TEXT("gemini-3.5-flash-lite");
	FString LlmApiKey;
	// Increment 158 (WP-9): external-asset mapping text,
	// "semantic = /Game/..." per line; empty = no mapping.
	FString ExternalAssetMappingText;
	// Pre-validate before dispatch; on invalid text sets
	// StatusText naming every bad line and returns false so
	// nothing is sent with a partial mapping.
	bool ValidateExternalAssetMappingText();
	FString StatusText = TEXT("就绪。下拉选项尚未从后端加载（当前仅离线默认单值）；请点击顶部“启动”或“设置 -> 检查连接”加载完整选项。");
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
	// Increment 119/190: actor whose async generation status
	// Tick mirrors, and the generation this panel dispatched.
	// Completion is the actor's EPartiAsyncDesignState reaching
	// Succeeded/Failed for this same generation -- never a
	// LastStatusMessage prefix guess; a changed generation
	// means a later operation superseded the request and Tick
	// names that instead of mirroring the wrong result.
	// Increment 220: a restore that hit the backend's named
	// 409 (same id already live) is parked here verbatim;
	// only a second explicit restore click sends it with
	// replace_existing=true. Cleared on any restore outcome
	// other than that first conflict.
	FString PendingRestoreStateJson;
	bool bRestoreReplaceArmed = false;
	TWeakObjectPtr<APartiBuildingActor> AsyncStatusActor;
	int64 AwaitingAsyncGeneration = 0;
	bool bAwaitingAsyncStatus = false;
	// Arm the Tick mirror for the request just dispatched on
	// Actor (call after dispatch: BeginAsyncDesign has bumped
	// the generation synchronously).
	void AwaitAsyncStatus(APartiBuildingActor* Actor);
};

#include "UI/SPartiArchitectPanel.h"
#include "Actors/PartiBuildingActor.h"
#include "Actors/PartiSiteBoundaryActor.h"
#include "Capture/PartiViewportCapturer.h"
#include "Data/PartiExternalAssetMappingText.h"
#include "Data/PartiTerrainSampler.h"
#include "EditorModes/PartiSculptEdMode.h"
#include "Network/PartiBackendClient.h"
#include "Network/PartiLlmSettingsClient.h"

#include "CollisionQueryParams.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "DesktopPlatformModule.h"
#include "Editor.h"
#include "IDesktopPlatform.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "EditorModeManager.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GeometryScript/CreateNewAssetUtilityFunctions.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformProcess.h"
#include "LevelEditorViewport.h"
#include "Misc/Guid.h"
#include "Rendering/DrawElements.h"
#include "ScopedTransaction.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "Styling/AppStyle.h"
#include "Styling/CoreStyle.h"
#include "UDynamicMesh.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Input/SMultiLineEditableTextBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SExpandableArea.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SSeparator.h"
#include "Widgets/Layout/SWidgetSwitcher.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SLeafWidget.h"
#include "Widgets/Text/STextBlock.h"

#define LOCTEXT_NAMESPACE "PartiArchitectPanel"

namespace
{
	const FLinearColor PartiAccentBlue(0.11f, 0.45f, 0.91f, 1.0f);
	const FLinearColor PartiPlanBlue(0.50f, 0.72f, 1.00f, 1.0f);
	const FLinearColor PartiAmberLock(0.95f, 0.72f, 0.25f, 1.0f);
	const FLinearColor PartiOnlineGreen(0.28f, 0.80f, 0.46f, 1.0f);
	const FLinearColor PartiOfflineMuted(0.60f, 0.60f, 0.60f, 1.0f);
	const FLinearColor PartiCardDark(0.08f, 0.08f, 0.09f, 1.0f);
	const FLinearColor PartiCardSelected(0.07f, 0.14f, 0.24f, 1.0f);
	const FLinearColor PartiWarnBg(0.16f, 0.12f, 0.06f, 1.0f);

	/** Lightweight Slate 2D massing plan diagram rendered via OnPaint for the Compare tab. */
	class SPartiMassingPlanPreview : public SLeafWidget
	{
	public:
		SLATE_BEGIN_ARGS(SPartiMassingPlanPreview)
			: _Typology(TEXT("u_courtyard"))
			, _bMasterplan(false)
		{}
			SLATE_ARGUMENT(FString, Typology)
			SLATE_ARGUMENT(bool, bMasterplan)
		SLATE_END_ARGS()

		void Construct(const FArguments& InArgs)
		{
			TypologyKey = InArgs._Typology.ToLower();
			bIsMasterplan = InArgs._bMasterplan;
		}

		virtual FVector2D ComputeDesiredSize(float) const override
		{
			return FVector2D(64.0f, 64.0f);
		}

		virtual int32 OnPaint(
			const FPaintArgs& Args,
			const FGeometry& AllottedGeometry,
			const FSlateRect& MyCullingRect,
			FSlateWindowElementList& OutDrawElements,
			int32 LayerId,
			const FWidgetStyle& InWidgetStyle,
			bool bParentEnabled) const override
		{
			const FSlateBrush* WhiteBrush = FCoreStyle::Get().GetBrush("GenericWhiteBox");
			const FVector2D Size = AllottedGeometry.GetLocalSize();
			const float W = Size.X;
			const float H = Size.Y;

			// Subtle frame background
			FSlateDrawElement::MakeBox(
				OutDrawElements, LayerId,
				AllottedGeometry.ToPaintGeometry(),
				WhiteBrush, ESlateDrawEffect::None,
				FLinearColor(0.11f, 0.12f, 0.14f, 1.0f));

			auto DrawRect = [&](float NX, float NY, float NW, float NH, const FLinearColor& Col)
			{
				const FVector2D Pos(NX * W, NY * H);
				const FVector2D Ext(NW * W, NH * H);
				FSlateDrawElement::MakeBox(
					OutDrawElements, LayerId + 1,
					AllottedGeometry.ToPaintGeometry(
						FVector2f(static_cast<float>(Ext.X), static_cast<float>(Ext.Y)),
						FSlateLayoutTransform(FVector2f(static_cast<float>(Pos.X), static_cast<float>(Pos.Y)))),
					WhiteBrush, ESlateDrawEffect::None, Col);
			};

			if (bIsMasterplan)
			{
				// Multi-building cluster footprint
				DrawRect(0.14f, 0.14f, 0.72f, 0.18f, PartiPlanBlue);
				DrawRect(0.14f, 0.38f, 0.22f, 0.44f, PartiPlanBlue);
				DrawRect(0.64f, 0.38f, 0.22f, 0.44f, PartiPlanBlue);
				DrawRect(0.42f, 0.56f, 0.16f, 0.26f, PartiPlanBlue * 0.75f);
			}
			else if (TypologyKey.Contains(TEXT("u_courtyard")))
			{
				DrawRect(0.16f, 0.16f, 0.68f, 0.22f, PartiPlanBlue);
				DrawRect(0.16f, 0.16f, 0.22f, 0.68f, PartiPlanBlue);
				DrawRect(0.62f, 0.16f, 0.22f, 0.68f, PartiPlanBlue);
			}
			else if (TypologyKey.Contains(TEXT("l_wing")) || TypologyKey.StartsWith(TEXT("l_")))
			{
				DrawRect(0.18f, 0.16f, 0.24f, 0.68f, PartiPlanBlue);
				DrawRect(0.18f, 0.60f, 0.64f, 0.24f, PartiPlanBlue);
			}
			else if (TypologyKey.Contains(TEXT("courtyard")))
			{
				DrawRect(0.16f, 0.16f, 0.68f, 0.18f, PartiPlanBlue);
				DrawRect(0.16f, 0.66f, 0.68f, 0.18f, PartiPlanBlue);
				DrawRect(0.16f, 0.16f, 0.18f, 0.68f, PartiPlanBlue);
				DrawRect(0.66f, 0.16f, 0.18f, 0.68f, PartiPlanBlue);
			}
			else if (TypologyKey.Contains(TEXT("bar")))
			{
				DrawRect(0.12f, 0.36f, 0.76f, 0.28f, PartiPlanBlue);
			}
			else if (TypologyKey.Contains(TEXT("tower")))
			{
				DrawRect(0.14f, 0.18f, 0.72f, 0.64f, PartiPlanBlue * 0.55f);
				DrawRect(0.30f, 0.30f, 0.40f, 0.40f, PartiPlanBlue);
			}
			else
			{
				// Stepped / twin-mass silhouette
				DrawRect(0.14f, 0.22f, 0.44f, 0.56f, PartiPlanBlue);
				DrawRect(0.46f, 0.34f, 0.40f, 0.44f, PartiPlanBlue * 0.78f);
			}

			return LayerId + 2;
		}

	private:
		FString TypologyKey;
		bool bIsMasterplan = false;
	};
}

FText SPartiArchitectPanel::L(const TCHAR* En, const TCHAR* Zh) const
{
	return FText::FromString(bUseChinese ? Zh : En);
}

void SPartiArchitectPanel::Tick(const FGeometry& AllottedGeometry,
	const double InCurrentTime, const float InDeltaTime)
{
	SCompoundWidget::Tick(AllottedGeometry, InCurrentTime, InDeltaTime);
	if (AutoCheckBackendTimer > 0.0f)
	{
		AutoCheckBackendTimer -= InDeltaTime;
		if (AutoCheckBackendTimer <= 0.0f)
		{
			AutoCheckBackendTimer = -1.0f;
			OnCheckBackendClicked();
		}
	}
	// Increment 119/190: async generation is on the actor;
	// mirror its final status (compile receipt + deliberation
	// chain, or the named error) into the panel status box
	// once, instead of leaving "designing..." up forever.
	// Completion is the structured EPartiAsyncDesignState for
	// the generation this panel dispatched -- the old
	// LastStatusMessage prefix guess ("Compiled"/"Error:")
	// is gone, so rewording a status line cannot strand or
	// falsely complete the wait.
	if (!bAwaitingAsyncStatus)
	{
		return;
	}
	APartiBuildingActor* Actor = AsyncStatusActor.Get();
	if (!Actor)
	{
		bAwaitingAsyncStatus = false;
		StatusText = bUseChinese
			? TEXT("等待中的生成请求已放弃：目标 Actor 已不存在，结果未呈现。")
			: TEXT("Awaited generation abandoned: the target actor no longer exists; no result presented.");
		return;
	}
	if (Actor->AsyncDesignGeneration != AwaitingAsyncGeneration)
	{
		// A later operation superseded the dispatched request;
		// name it and show the current status rather than
		// mirroring another operation's result as this one.
		bAwaitingAsyncStatus = false;
		StatusText = (bUseChinese
			? FString::Printf(TEXT("等待中的生成请求已被后续操作取代（代次 %lld -> %lld），不再等待旧请求。当前状态：\n"),
				static_cast<long long>(AwaitingAsyncGeneration),
				static_cast<long long>(Actor->AsyncDesignGeneration))
			: FString::Printf(TEXT("Awaited generation superseded by a later operation (generation %lld -> %lld); no longer waiting on the old request. Current status:\n"),
				static_cast<long long>(AwaitingAsyncGeneration),
				static_cast<long long>(Actor->AsyncDesignGeneration)))
			+ Actor->LastStatusMessage;
		return;
	}
	if (Actor->LastAsyncDesignState == EPartiAsyncDesignState::Succeeded
		|| Actor->LastAsyncDesignState == EPartiAsyncDesignState::Failed)
	{
		StatusText = Actor->LastStatusMessage;
		bAwaitingAsyncStatus = false;
	}
}

void SPartiArchitectPanel::AwaitAsyncStatus(APartiBuildingActor* Actor)
{
	AsyncStatusActor = Actor;
	AwaitingAsyncGeneration = Actor ? Actor->AsyncDesignGeneration : 0;
	bAwaitingAsyncStatus = Actor != nullptr;
}

FReply SPartiArchitectPanel::OnSelectTabClicked(int32 TabIndex)
{
	bShowSettings = false;
	ActiveTabIndex = FMath::Clamp(TabIndex, 0, 2);
	if (MainSwitcher.IsValid())
	{
		MainSwitcher->SetActiveWidgetIndex(ActiveTabIndex);
	}
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnToggleSettingsClicked()
{
	bShowSettings = !bShowSettings;
	if (MainSwitcher.IsValid())
	{
		MainSwitcher->SetActiveWidgetIndex(bShowSettings ? 3 : ActiveTabIndex);
	}
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnToggleSculptModeClicked()
{
	if (!GEditor)
	{
		return FReply::Handled();
	}
	APartiBuildingActor* Actor = FindOrSpawnPartiActor();
	if (Actor)
	{
		GEditor->SelectNone(false, true);
		GEditor->SelectActor(Actor, true, true, true);
	}
	FEditorModeTools& ModeTools = GLevelEditorModeTools();
	if (ModeTools.IsModeActive(FPartiSculptEdMode::EM_PartiSculpt))
	{
		ModeTools.DeactivateMode(FPartiSculptEdMode::EM_PartiSculpt);
		StatusText = bUseChinese
			? TEXT("已退出 3D 推拉塑形模式（Parti Sculpt）。")
			: TEXT("Exited 3D Sculpt Mode (Parti Sculpt).");
	}
	else
	{
		ModeTools.ActivateMode(FPartiSculptEdMode::EM_PartiSculpt);
		StatusText = bUseChinese
			? TEXT("已进入 3D 推拉塑形模式（Parti Sculpt）：拖动视口中的青色/品红色手柄实时推拉体块，按 Esc 取消，Ctrl+Z 撤销。")
			: TEXT("Entered 3D Sculpt Mode (Parti Sculpt): drag cyan/magenta handles in viewport, Esc to cancel, Ctrl+Z to undo.");
	}
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnToggleLockClicked(const FString& ElementId, const FString& Kind, const FString& Value)
{
	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	if (LockedElements.Contains(ElementId))
	{
		FPartiBackendClient::RequestUnlockElement(
			BackendUrl, TEXT("ue_editor"), ElementId,
			FOnPartiTextReceived::CreateLambda([WeakSelf, ElementId](bool bOk, const FString& Msg)
			{
				if (TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin())
				{
					if (bOk)
					{
						Self->LockedElements.Remove(ElementId);
					}
					Self->StatusText = Msg;
				}
			}));
	}
	else
	{
		FPartiBackendClient::RequestLockElement(
			BackendUrl, TEXT("ue_editor"), ElementId, Kind, Value,
			FOnPartiTextReceived::CreateLambda([WeakSelf, ElementId](bool bOk, const FString& Msg)
			{
				if (TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin())
				{
					if (bOk)
					{
						Self->LockedElements.Add(ElementId);
					}
					Self->StatusText = Msg;
				}
			}));
	}
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnToggleLanguageClicked()
{
	bUseChinese = !bUseChinese;
	StatusText = bUseChinese
		? TEXT("已切换为中文界面。")
		: TEXT("Switched UI language to English.");
	RebuildCandidatesList();
	RebuildDegradationsList();
	return FReply::Handled();
}

int32 SPartiArchitectPanel::GetPendingCritiqueCount() const
{
	TArray<TSharedPtr<FJsonValue>> Proposals;
	if (PendingCritiqueProposalsJson.IsEmpty()
		|| !FJsonSerializer::Deserialize(
			TJsonReaderFactory<>::Create(PendingCritiqueProposalsJson), Proposals))
	{
		return 0;
	}
	return FMath::Max(0, Proposals.Num() - NextCritiqueProposalIndex);
}

int32 SPartiArchitectPanel::GetDeliveryBadgeCount() const
{
	return LatestDegradationNotes.Num() + GetPendingCritiqueCount();
}

FText SPartiArchitectPanel::GetCurrentCritiqueSummaryText() const
{
	TArray<TSharedPtr<FJsonValue>> Proposals;
	if (PendingCritiqueProposalsJson.IsEmpty()
		|| !FJsonSerializer::Deserialize(
			TJsonReaderFactory<>::Create(PendingCritiqueProposalsJson), Proposals)
		|| Proposals.Num() == 0)
	{
		return L(
			TEXT("No pending proposals. Click 'Capture & 5-Dim Critique' to review the active viewport."),
			TEXT("暂无待确认的审查提案。点击下方“截屏并五维建筑审查”开始审查。"));
	}
	if (NextCritiqueProposalIndex >= Proposals.Num())
	{
		return bUseChinese
			? FString::Printf(TEXT("本轮共 %d 条审查提案已全部处理完毕；可再次截屏审查。"), Proposals.Num())
				.IsEmpty() ? FText::GetEmpty() : FText::FromString(FString::Printf(TEXT("本轮共 %d 条审查提案已全部处理完毕；可再次截屏审查。"), Proposals.Num()))
			: FText::FromString(FString::Printf(TEXT("All %d critique proposal(s) processed; run critique again for new proposals."), Proposals.Num()));
	}
	const TSharedPtr<FJsonObject> P = Proposals[NextCritiqueProposalIndex]->AsObject();
	if (!P.IsValid())
	{
		return L(TEXT("Malformed proposal entry."), TEXT("审查提案格式异常。"));
	}
	FString Id, Action, Rationale;
	P->TryGetStringField(TEXT("id"), Id);
	P->TryGetStringField(TEXT("action"), Action);
	if (!P->TryGetStringField(TEXT("rationale"), Rationale))
	{
		P->TryGetStringField(TEXT("description"), Rationale);
	}
	return FText::FromString(FString::Printf(
		TEXT("[%d/%d] %s — %s%s"),
		NextCritiqueProposalIndex + 1,
		Proposals.Num(),
		*Id,
		*Action,
		Rationale.IsEmpty() ? TEXT("") : *FString::Printf(TEXT("\n%s"), *Rationale)));
}

void SPartiArchitectPanel::Construct(const FArguments& /*InArgs*/)
{
	// Scope options (Single Building vs Masterplan)
	ScopeOptions.Add(MakeShared<FString>(TEXT("single")));
	ScopeOptions.Add(MakeShared<FString>(TEXT("masterplan")));
	SelectedScope = ScopeOptions[0];

	// Increment 183: the six option lists come from the
	// backend (/health panel_options, single source in the
	// registries the handlers validate against); the C++
	// copies are retired so they cannot drift. Until a
	// health check lands, each list holds only its named
	// offline default -- generation needs the backend
	// anyway, and the status line says options are not
	// loaded yet rather than presenting defaults as the
	// full catalogue.
	ProgramOptions.Add(MakeShared<FString>(TEXT("house")));
	TypologyOptions.Add(MakeShared<FString>(TEXT("u_courtyard")));
	StyleOptions.Add(MakeShared<FString>(TEXT("neo_chinese")));
	LayoutOptions.Add(MakeShared<FString>(TEXT("courtyard_complex")));
	FormPresetOptions.Add(MakeShared<FString>(TEXT("neo_chinese_courtyard_hall")));
	RoofFormOptions.Add(MakeShared<FString>(TEXT("preset_default")));
	for (const TCHAR* Prov : { TEXT("auto"), TEXT("deepseek"), TEXT("gemini"), TEXT("openai"), TEXT("anthropic"), TEXT("qwen"), TEXT("openrouter"), TEXT("ollama"), TEXT("openai_compatible") })
		LlmProviderOptions.Add(MakeShared<FString>(Prov));
	for (const TCHAR* UrlOpt : {
		TEXT("https://api.deepseek.com/v1"),
		TEXT("https://generativelanguage.googleapis.com/v1beta/openai"),
		TEXT("https://api.openai.com/v1"),
		TEXT("https://api.anthropic.com/v1"),
		TEXT("https://dashscope.aliyuncs.com/compatible-mode/v1"),
		TEXT("https://openrouter.ai/api/v1"),
		TEXT("http://127.0.0.1:11434/v1"),
		TEXT("custom")
	})
		LlmBaseUrlOptions.Add(MakeShared<FString>(UrlOpt));

	SelectedProgram = ProgramOptions[0];
	SelectedTypology = TypologyOptions[0];      // u_courtyard (offline default)
	SelectedStyle = StyleOptions[0];            // neo_chinese
	SelectedLayout = LayoutOptions[0];          // courtyard_complex
	SelectedFormPreset = FormPresetOptions[0];  // neo_chinese_courtyard_hall
	SelectedRoofForm = RoofFormOptions[0];      // preset_default
	SelectedLlmProvider = LlmProviderOptions[0]; // auto
	SelectedLlmBaseUrlOption = LlmBaseUrlOptions[0];
	RefreshModelsForProvider(TEXT("auto"));

	ChildSlot
	[
		SNew(SBorder)
		.BorderImage(FAppStyle::GetBrush("ToolPanel.DarkGroupBorder"))
		.Padding(FMargin(10.0f, 10.0f))
		[
			SNew(SVerticalBox)

			// 1. Persistent Top Bar (Title + Status Pill + Undo + Settings)
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
			[
				BuildTopBar()
			]

			// 2. 3-Tab Navigation Bar (Design | Compare | Delivery)
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
			[
				BuildTabBar()
			]

			// 3. Main Page Switcher (0=Design, 1=Compare, 2=Delivery, 3=Settings)
			+ SVerticalBox::Slot().FillHeight(1.0f)
			[
				SAssignNew(MainSwitcher, SWidgetSwitcher)
				.WidgetIndex(0)
				+ SWidgetSwitcher::Slot()[ BuildDesignTab() ]
				+ SWidgetSwitcher::Slot()[ BuildCompareTab() ]
				+ SWidgetSwitcher::Slot()[ BuildDeliveryTab() ]
				+ SWidgetSwitcher::Slot()[ BuildSettingsTab() ]
			]
		]
	];

	RebuildCandidatesList();
	RebuildDegradationsList();
}

TSharedRef<SWidget> SPartiArchitectPanel::BuildTopBar()
{
	return SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
		[
			SNew(STextBlock)
			.Text(FText::FromString(TEXT("Parti Studio")))
			.Font(FCoreStyle::GetDefaultFontStyle("Bold", 13))
		]
		+ SHorizontalBox::Slot().FillWidth(1.0f).VAlign(VAlign_Center).Padding(0, 0, 6, 0)
		[
			SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 4, 0)
			[
				SNew(STextBlock)
				.Text(FText::FromString(TEXT("●")))
				.ColorAndOpacity_Lambda([this]()
				{
					return bBackendConnected ? FSlateColor(PartiOnlineGreen) : FSlateColor(PartiOfflineMuted);
				})
				.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
			]
			+ SHorizontalBox::Slot().FillWidth(1.0f).VAlign(VAlign_Center)
			[
				SNew(STextBlock)
				.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
				.ColorAndOpacity(FSlateColor(FLinearColor(0.76f, 0.78f, 0.80f, 1.0f)))
				.Text_Lambda([this]()
				{
					if (!bBackendConnected)
					{
						return L(TEXT("Backend offline"), TEXT("后端未启动"));
					}
					if (bLlmActive)
					{
						return bUseChinese
							? FText::FromString(FString::Printf(TEXT("已连接 · LLM (%s)"), *LlmModel))
							: FText::FromString(FString::Printf(TEXT("Connected · LLM (%s)"), *LlmModel));
					}
					return L(TEXT("Connected, offline rules"), TEXT("后端已连接，离线规则规划"));
				})
			]
		]
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 4, 0)
		[
			SNew(SButton)
			.Visibility_Lambda([this]() { return bBackendConnected ? EVisibility::Collapsed : EVisibility::Visible; })
			.OnClicked_Raw(this, &SPartiArchitectPanel::OnStartBackendClicked)
			.ToolTipText_Lambda([this]() { return L(TEXT("Launch local Parti backend (127.0.0.1:18765)"), TEXT("一键启动本地 Parti 后端（127.0.0.1:18765）")); })
			[
				SNew(STextBlock)
				.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
				.Text_Lambda([this]() { return L(TEXT("Start"), TEXT("启动")); })
			]
		]
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 4, 0)
		[
			SNew(SButton)
			.OnClicked_Raw(this, &SPartiArchitectPanel::OnUndoLocalClicked)
			.ToolTipText_Lambda([this]() { return L(TEXT("Undo Last Generation / Sculpt"), TEXT("撤销上一步生成或推拉")); })
			[
				SNew(STextBlock)
				.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
				.Text_Lambda([this]() { return L(TEXT("Undo"), TEXT("撤销")); })
			]
		]
		+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
		[
			SNew(SButton)
			.ButtonColorAndOpacity_Lambda([this]()
			{
				return bShowSettings ? FSlateColor(PartiAccentBlue) : FSlateColor(FLinearColor(0.24f, 0.25f, 0.27f, 1.0f));
			})
			.OnClicked_Raw(this, &SPartiArchitectPanel::OnToggleSettingsClicked)
			[
				SNew(STextBlock)
				.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
				.Text_Lambda([this]() { return bShowSettings ? L(TEXT("Back"), TEXT("返回")) : L(TEXT("Settings"), TEXT("设置")); })
			]
		];
}

TSharedRef<SWidget> SPartiArchitectPanel::BuildTabBar()
{
	auto MakeTabButton = [this](int32 Index, TFunction<FText()> LabelFn)
	{
		return SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(SButton)
				.ButtonStyle(FAppStyle::Get(), "NoBorder")
				.HAlign(HAlign_Center)
				.ContentPadding(FMargin(4.0f, 6.0f))
				.OnClicked_Lambda([this, Index]() { return OnSelectTabClicked(Index); })
				[
					SNew(STextBlock)
					.Font(FCoreStyle::GetDefaultFontStyle("Bold", 10))
					.ColorAndOpacity_Lambda([this, Index]()
					{
						const bool bActive = (!bShowSettings && ActiveTabIndex == Index);
						return bActive
							? FSlateColor(FLinearColor::White)
							: FSlateColor(FLinearColor(0.62f, 0.64f, 0.67f, 1.0f));
					})
					.Text_Lambda(MoveTemp(LabelFn))
				]
			]
			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(SBox).HeightOverride(2.0f)
				[
					SNew(SBorder)
					.BorderImage(FCoreStyle::Get().GetBrush("GenericWhiteBox"))
					.BorderBackgroundColor_Lambda([this, Index]()
					{
						const bool bActive = (!bShowSettings && ActiveTabIndex == Index);
						return bActive
							? FSlateColor(PartiAccentBlue)
							: FSlateColor(FLinearColor(0.20f, 0.21f, 0.23f, 1.0f));
					})
				]
			];
	};

	return SNew(SHorizontalBox)
		+ SHorizontalBox::Slot().FillWidth(1.0f)
		[
			MakeTabButton(0, [this]() { return L(TEXT("Design"), TEXT("设计")); })
		]
		+ SHorizontalBox::Slot().FillWidth(1.0f)
		[
			MakeTabButton(1, [this]()
			{
				if (CompareCandidates.Num() > 0)
				{
					return bUseChinese
						? FText::FromString(FString::Printf(TEXT("比选 (%d)"), CompareCandidates.Num()))
						: FText::FromString(FString::Printf(TEXT("Compare (%d)"), CompareCandidates.Num()));
				}
				return L(TEXT("Compare"), TEXT("比选"));
			})
		]
		+ SHorizontalBox::Slot().FillWidth(1.0f)
		[
			MakeTabButton(2, [this]()
			{
				const int32 Badge = GetDeliveryBadgeCount();
				if (Badge > 0)
				{
					return bUseChinese
						? FText::FromString(FString::Printf(TEXT("回执与交付 (%d)"), Badge))
						: FText::FromString(FString::Printf(TEXT("Delivery (%d)"), Badge));
				}
				return L(TEXT("Delivery"), TEXT("回执与交付"));
			})
		];
}

TSharedRef<SWidget> SPartiArchitectPanel::BuildDesignTab()
{
	auto MakeCombo = [](const TArray<TSharedPtr<FString>>& Options, TSharedPtr<FString>& SelectedRef,
		TSharedPtr<SComboBox<TSharedPtr<FString>>>& ComboRef,
		TFunction<void(TSharedPtr<FString>)> ExtraOnChange = nullptr)
	{
		return SAssignNew(ComboRef, SComboBox<TSharedPtr<FString>>)
			.OptionsSource(&Options)
			.InitiallySelectedItem(SelectedRef)
			.OnGenerateWidget_Lambda([](TSharedPtr<FString> Item)
			{
				return SNew(STextBlock).Text(FText::FromString(*Item));
			})
			.OnSelectionChanged_Lambda([&SelectedRef, ExtraOnChange](TSharedPtr<FString> NewVal, ESelectInfo::Type)
			{
				if (NewVal.IsValid())
				{
					SelectedRef = NewVal;
					if (ExtraOnChange) ExtraOnChange(NewVal);
				}
			})
			[
				SNew(STextBlock).Text_Lambda([&SelectedRef]()
				{
					return SelectedRef.IsValid() ? FText::FromString(*SelectedRef) : FText::GetEmpty();
				})
			];
	};

	auto MakeLockBtn = [this](const FString& ElementId, const FString& Kind, TFunction<FString()> ValueGetter)
	{
		return SNew(SBox).WidthOverride(68.0f)
			[
				SNew(SButton)
				.HAlign(HAlign_Center)
				.ButtonColorAndOpacity_Lambda([this, ElementId]()
				{
					return LockedElements.Contains(ElementId)
						? FSlateColor(FLinearColor(0.32f, 0.24f, 0.10f, 1.0f))
						: FSlateColor(FLinearColor(0.22f, 0.23f, 0.25f, 1.0f));
				})
				.OnClicked_Lambda([this, ElementId, Kind, ValueGetter]()
				{
					return OnToggleLockClicked(ElementId, Kind, ValueGetter());
				})
				[
					SNew(STextBlock)
					.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
					.ColorAndOpacity_Lambda([this, ElementId]()
					{
						return LockedElements.Contains(ElementId)
							? FSlateColor(PartiAmberLock)
							: FSlateColor(FLinearColor(0.86f, 0.88f, 0.90f, 1.0f));
					})
					.Text_Lambda([this, ElementId]()
					{
						return LockedElements.Contains(ElementId)
							? L(TEXT("Locked"), TEXT("已锁定"))
							: L(TEXT("Lock"), TEXT("锁定"));
					})
				]
			];
	};

	auto MakeConditionRow = [](TFunction<FText()> LabelFn, TSharedRef<SWidget> Control, TSharedRef<SWidget> LockBtn)
	{
		return SNew(SHorizontalBox)
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
			[
				SNew(SBox).WidthOverride(56.0f)
				[
					SNew(STextBlock)
					.ColorAndOpacity(FSlateColor(FLinearColor(0.75f, 0.77f, 0.80f, 1.0f)))
					.Text_Lambda(MoveTemp(LabelFn))
				]
			]
			+ SHorizontalBox::Slot().FillWidth(1.0f).VAlign(VAlign_Center).Padding(0, 0, 6, 0)
			[
				Control
			]
			+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
			[
				LockBtn
			];
	};

	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().FillHeight(1.0f)
		[
			SNew(SScrollBox)
			+ SScrollBox::Slot().Padding(0, 2, 4, 8)
			[
				SNew(SVerticalBox)

				// ---- Brief Section ----
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
				[
					SNew(STextBlock)
					.Font(FCoreStyle::GetDefaultFontStyle("Bold", 11))
					.Text_Lambda([this]() { return L(TEXT("What would you like to design?"), TEXT("想设计什么？")); })
				]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
				[
					SNew(SBox).HeightOverride(64.0f)
					[
						SNew(SMultiLineEditableTextBox)
						.Text(FText::FromString(DesignPrompt))
						.AutoWrapText(true)
						.HintText_Lambda([this]() { return L(TEXT("Describe site, floors, style, courtyard (ZH/EN)..."), TEXT("输入自然语言建筑需求（如：24x20米南向新中式两层合院别墅）...")); })
						.OnTextChanged_Lambda([this](const FText& NewText)
						{
							DesignPrompt = NewText.ToString();
						})
					]
				]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 12)
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 4, 0)
					[
						SNew(SButton)
						.HAlign(HAlign_Center)
						.OnClicked_Raw(this, &SPartiArchitectPanel::OnSpawnOrSolveSitePolygonClicked)
						[
							SNew(STextBlock)
							.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
							.Text_Lambda([this]() { return L(TEXT("Site Boundary"), TEXT("绘制用地红线")); })
						]
					]
					+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 4, 0)
					[
						SNew(SButton)
						.HAlign(HAlign_Center)
						.OnClicked_Raw(this, &SPartiArchitectPanel::OnPlaceAnchorAtViewportClicked)
						[
							SNew(STextBlock)
							.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
							.Text_Lambda([this]() { return L(TEXT("Place Anchor"), TEXT("放置生成锚点")); })
						]
					]
					+ SHorizontalBox::Slot().FillWidth(1.0f)
					[
						SNew(SButton)
						.HAlign(HAlign_Center)
						.ButtonColorAndOpacity_Lambda([]()
						{
							const bool bActive = GEditor && GLevelEditorModeTools().IsModeActive(FPartiSculptEdMode::EM_PartiSculpt);
							return bActive ? FSlateColor(PartiAccentBlue) : FSlateColor(FLinearColor(0.22f, 0.23f, 0.25f, 1.0f));
						})
						.OnClicked_Raw(this, &SPartiArchitectPanel::OnToggleSculptModeClicked)
						[
							SNew(STextBlock)
							.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
							.Text_Lambda([this]() { return L(TEXT("3D Sculpt"), TEXT("3D 推拉塑形")); })
						]
					]
				]

				// ---- Design Conditions + Inline Locks ----
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 2)
				[
					SNew(STextBlock)
					.Font(FCoreStyle::GetDefaultFontStyle("Bold", 11))
					.Text_Lambda([this]() { return L(TEXT("Design Conditions"), TEXT("设计条件")); })
				]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
				[
					SNew(STextBlock)
					.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
					.ColorAndOpacity(FSlateColor(FLinearColor(0.60f, 0.62f, 0.65f, 1.0f)))
					.Text_Lambda([this]() { return L(TEXT("Locked items stay fixed across subsequent AI iterations"), TEXT("锁定的项目在后续 AI 迭代中保持不变")); })
				]

				// Row 1: Scope
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 5)
				[
					MakeConditionRow(
						[this]() { return L(TEXT("Scope"), TEXT("范围")); },
						SAssignNew(ScopeCombo, SComboBox<TSharedPtr<FString>>)
						.OptionsSource(&ScopeOptions)
						.InitiallySelectedItem(SelectedScope)
						.OnGenerateWidget_Lambda([this](TSharedPtr<FString> Item)
						{
							const bool bMp = (Item.IsValid() && *Item == TEXT("masterplan"));
							return SNew(STextBlock).Text(bMp ? L(TEXT("Masterplan Complex"), TEXT("建筑群总图")) : L(TEXT("Single Building"), TEXT("单体建筑")));
						})
						.OnSelectionChanged_Lambda([this](TSharedPtr<FString> NewVal, ESelectInfo::Type)
						{
							if (NewVal.IsValid())
							{
								SelectedScope = NewVal;
								bMasterplanScope = (*NewVal == TEXT("masterplan"));
							}
						})
						[
							SNew(STextBlock).Text_Lambda([this]()
							{
								return bMasterplanScope ? L(TEXT("Masterplan Complex"), TEXT("建筑群总图")) : L(TEXT("Single Building"), TEXT("单体建筑"));
							})
						],
						MakeLockBtn(TEXT("scope"), TEXT("scope"), [this]() { return bMasterplanScope ? FString(TEXT("masterplan")) : FString(TEXT("single")); })
					)
				]

				// Row 2: Program
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 5)
				[
					MakeConditionRow(
						[this]() { return L(TEXT("Program"), TEXT("功能")); },
						MakeCombo(ProgramOptions, SelectedProgram, ProgramCombo),
						MakeLockBtn(TEXT("program"), TEXT("program"), [this]() { return SelectedProgram.IsValid() ? *SelectedProgram : FString(TEXT("house")); })
					)
				]

				// Row 3: Typology (Single) or Masterplan Layout (Masterplan)
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 5)
				[
					MakeConditionRow(
						[this]() { return bMasterplanScope ? L(TEXT("Layout"), TEXT("总图布局")) : L(TEXT("Massing"), TEXT("体块")); },
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight()
						[
							SNew(SBox)
							.Visibility_Lambda([this]() { return bMasterplanScope ? EVisibility::Collapsed : EVisibility::Visible; })
							[
								MakeCombo(TypologyOptions, SelectedTypology, TypologyCombo)
							]
						]
						+ SVerticalBox::Slot().AutoHeight()
						[
							SNew(SBox)
							.Visibility_Lambda([this]() { return bMasterplanScope ? EVisibility::Visible : EVisibility::Collapsed; })
							[
								MakeCombo(LayoutOptions, SelectedLayout, LayoutCombo)
							]
						],
						MakeLockBtn(TEXT("typology"), TEXT("typology"), [this]() { return SelectedTypology.IsValid() ? *SelectedTypology : FString(TEXT("u_courtyard")); })
					)
				]

				// Row 4: Style
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 5)
				[
					MakeConditionRow(
						[this]() { return L(TEXT("Style"), TEXT("风格")); },
						MakeCombo(StyleOptions, SelectedStyle, StyleCombo),
						MakeLockBtn(TEXT("style_id"), TEXT("style"), [this]() { return SelectedStyle.IsValid() ? *SelectedStyle : FString(TEXT("neo_chinese")); })
					)
				]

				// Row 5: Roof
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
				[
					MakeConditionRow(
						[this]() { return L(TEXT("Roof"), TEXT("屋顶")); },
						MakeCombo(RoofFormOptions, SelectedRoofForm, RoofFormCombo),
						MakeLockBtn(TEXT("roof_form"), TEXT("roof"), [this]() { return SelectedRoofForm.IsValid() ? *SelectedRoofForm : FString(TEXT("preset_default")); })
					)
				]

				// ---- Collapsible Advanced Section ----
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
				[
					SNew(SBorder)
					.BorderImage(FAppStyle::GetBrush("ToolPanel.GroupBorder"))
					.Padding(FMargin(8.0f, 6.0f))
					[
						SNew(SExpandableArea)
						.InitiallyCollapsed(true)
						.HeaderContent()
						[
							SNew(SVerticalBox)
							+ SVerticalBox::Slot().AutoHeight()
							[
								SNew(STextBlock)
								.Font(FCoreStyle::GetDefaultFontStyle("Bold", 10))
								.Text_Lambda([this]() { return L(TEXT("Advanced"), TEXT("高级")); })
							]
							+ SVerticalBox::Slot().AutoHeight()
							[
								SNew(STextBlock)
								.Font(FCoreStyle::GetDefaultFontStyle("Regular", 8))
								.ColorAndOpacity(FSlateColor(FLinearColor(0.60f, 0.62f, 0.65f, 1.0f)))
								.Text_Lambda([this]() { return L(TEXT("Seed, form recipes, external asset mapping (collapsed by default)"), TEXT("种子、形体配方、外部资产映射（默认收起）")); })
							]
						]
						.BodyContent()
						[
							SNew(SVerticalBox)
							+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 4)
							[
								SNew(SHorizontalBox)
								+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 6, 0)
								[
									SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Form Recipe:"), TEXT("形体配方:")); })
								]
								+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
								[
									MakeCombo(FormPresetOptions, SelectedFormPreset, FormPresetCombo)
								]
								+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
								[
									SNew(STextBlock)
									.ColorAndOpacity(FSlateColor(FLinearColor(0.65f, 0.67f, 0.70f, 1.0f)))
									.Text_Lambda([this]() { return FText::FromString(FString::Printf(TEXT("Seed: %d"), CurrentSeed)); })
								]
							]
							+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
							[
								SNew(SButton)
								.HAlign(HAlign_Center)
								.OnClicked_Raw(this, &SPartiArchitectPanel::OnCompileFormRecipeClicked)
								[
									SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Compile Form Recipe (9 Roofs)"), TEXT("生成形体配方 (9种屋顶)")); })
								]
							]
							+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 3)
							[
								SNew(STextBlock)
								.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
								.AutoWrapText(true)
								.Text_Lambda([this]() { return L(
									TEXT("External asset mapping (WP-9, optional; one 'semantic = /Game/...' per line; empty = kit starting parameters; applies to single/masterplan/form compile and design-from-brief):"),
									TEXT("外部资产映射（WP-9，可选；每行 'semantic = /Game/...'；留空用 kit 起始参数；适用于单体/总图/形体编译与 AI 按描述设计）：")); })
							]
							+ SVerticalBox::Slot().AutoHeight()
							[
								SNew(SBox).HeightOverride(68.0f)
								[
									SNew(SMultiLineEditableTextBox)
									.Text(FText::FromString(ExternalAssetMappingText))
									.HintText(FText::FromString(TEXT("# brick_red = /Game/Materials/M_Brick")))
									.OnTextChanged_Lambda([this](const FText& NewText)
									{
										ExternalAssetMappingText = NewText.ToString();
									})
								]
							]
						]
					]
				]

				// Compact Status Preview Strip
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
				[
					SNew(SBorder)
					.BorderImage(FAppStyle::GetBrush("ToolPanel.GroupBorder"))
					.Padding(FMargin(8.0f, 6.0f))
					[
						SNew(STextBlock)
						.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
						.AutoWrapText(true)
						.ColorAndOpacity(FSlateColor(FLinearColor(0.76f, 0.78f, 0.80f, 1.0f)))
						.Text_Lambda([this]() { return FText::FromString(StatusText); })
					]
				]
			]
		]

		// ---- Sticky Footer ----
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 0)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
			[
				SNew(SSeparator).Orientation(Orient_Horizontal)
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.5f).Padding(0, 0, 6, 0)
				[
					SNew(SButton)
					.HAlign(HAlign_Center)
					.ContentPadding(FMargin(8.0f, 8.0f))
					.ButtonColorAndOpacity(FSlateColor(PartiAccentBlue))
					.OnClicked_Lambda([this]() { return OnGenerateClicked(bMasterplanScope); })
					[
						SNew(STextBlock)
						.Font(FCoreStyle::GetDefaultFontStyle("Bold", 10))
						.ColorAndOpacity(FSlateColor(FLinearColor::White))
						.Text_Lambda([this]() { return bMasterplanScope ? L(TEXT("Generate Masterplan"), TEXT("生成建筑群总图")) : L(TEXT("Generate Building"), TEXT("生成建筑")); })
					]
				]
				+ SHorizontalBox::Slot().FillWidth(1.0f)
				[
					SNew(SButton)
					.HAlign(HAlign_Center)
					.ContentPadding(FMargin(6.0f, 8.0f))
					.OnClicked_Raw(this, &SPartiArchitectPanel::OnDesignFromPromptClicked)
					[
						SNew(STextBlock)
						.Font(FCoreStyle::GetDefaultFontStyle("Bold", 10))
						.Text_Lambda([this]() { return L(TEXT("AI From Brief"), TEXT("AI 按描述设计")); })
					]
				]
			]
			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
				[
					SNew(SButton)
					.HAlign(HAlign_Center)
					.ContentPadding(FMargin(6.0f, 6.0f))
					.OnClicked_Raw(this, &SPartiArchitectPanel::OnCompareCandidatesClicked)
					[
						SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Compare 3 Options First"), TEXT("先比选 3 个方案")); })
					]
				]
				+ SHorizontalBox::Slot().FillWidth(1.0f)
				[
					SNew(SButton)
					.HAlign(HAlign_Center)
					.ContentPadding(FMargin(6.0f, 6.0f))
					.OnClicked_Raw(this, &SPartiArchitectPanel::OnNextVariantClicked)
					[
						SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Next Variant"), TEXT("换一个变体")); })
					]
				]
			]
		];
}

TSharedRef<SWidget> SPartiArchitectPanel::BuildCompareTab()
{
	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().FillHeight(1.0f)
		[
			SNew(SScrollBox)
			+ SScrollBox::Slot().Padding(0, 2, 4, 8)
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
				[
					SNew(STextBlock)
					.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
					.ColorAndOpacity(FSlateColor(FLinearColor(0.68f, 0.70f, 0.73f, 1.0f)))
					.AutoWrapText(true)
					.Text_Lambda([this]()
					{
						return L(
							TEXT("Three spatial organizations for the same brief. The system never auto-selects."),
							TEXT("同一任务书的三种空间组织。系统不自动代选。"));
					})
				]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
				[
					SAssignNew(CandidatesListBox, SVerticalBox)
				]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
				[
					SNew(SBorder)
					.BorderImage(FAppStyle::GetBrush("ToolPanel.GroupBorder"))
					.Padding(FMargin(10.0f, 8.0f))
					[
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 3)
						[
							SNew(STextBlock)
							.Font(FCoreStyle::GetDefaultFontStyle("Bold", 9))
							.Text_Lambda([this]() { return L(TEXT("Comparison dimensions listed separately — no composite score"), TEXT("对比维度分项列出，不合成总分")); })
						]
						+ SVerticalBox::Slot().AutoHeight()
						[
							SNew(STextBlock)
							.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
							.ColorAndOpacity(FSlateColor(FLinearColor(0.65f, 0.67f, 0.70f, 1.0f)))
							.Text_Lambda([this]() { return L(TEXT("Floor Area (m²)  ·  Unmet Adjacencies  ·  Degradations"), TEXT("面积 [数值]  ·  未满足的邻接 [条数]  ·  降级 [条数]")); })
						]
					]
				]
			]
		]

		// ---- Sticky Footer: Selection Reason + Generate Selected ----
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 0)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
			[
				SNew(SSeparator).Orientation(Orient_Horizontal)
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
			[
				SNew(STextBlock)
				.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
				.ColorAndOpacity(FSlateColor(FLinearColor(0.75f, 0.77f, 0.80f, 1.0f)))
				.Text_Lambda([this]() { return L(TEXT("Selection reason (recorded in decision log)"), TEXT("选择理由（记入决策记录）")); })
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
			[
				SNew(SEditableTextBox)
				.HintText_Lambda([this]() { return L(TEXT("e.g. Better south courtyard daylight and entry sequence..."), TEXT("例如：南向院落采光更好、入口动线清晰...")); })
				.Text_Lambda([this]() { return FText::FromString(SelectionReasonText); })
				.OnTextChanged_Lambda([this](const FText& NewText) { SelectionReasonText = NewText.ToString(); })
			]
			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(SButton)
				.HAlign(HAlign_Center)
				.ContentPadding(FMargin(8.0f, 8.0f))
				.ButtonColorAndOpacity(FSlateColor(PartiAccentBlue))
				.OnClicked_Raw(this, &SPartiArchitectPanel::OnApplySelectedCandidateClicked)
				[
					SNew(STextBlock)
					.Font(FCoreStyle::GetDefaultFontStyle("Bold", 10))
					.ColorAndOpacity(FSlateColor(FLinearColor::White))
					.Text_Lambda([this]() { return L(TEXT("Generate Selected Option"), TEXT("按选中方案生成")); })
				]
			]
		];
}

void SPartiArchitectPanel::RebuildCandidatesList()
{
	if (!CandidatesListBox.IsValid())
	{
		return;
	}
	CandidatesListBox->ClearChildren();

	if (CompareCandidates.Num() == 0)
	{
		CandidatesListBox->AddSlot().AutoHeight().Padding(0, 0, 0, 6)
		[
			SNew(SBorder)
			.BorderImage(FAppStyle::GetBrush("ToolPanel.GroupBorder"))
			.Padding(FMargin(12.0f, 12.0f))
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
				[
					SNew(STextBlock)
					.AutoWrapText(true)
					.Text_Lambda([this]()
					{
						return L(
							TEXT("No candidates loaded yet. Generate 3 spatial candidates from the current brief to compare them side by side."),
							TEXT("尚未生成比选方案。点击下方按钮，按当前任务书生成 3 个空间组织方案进行对比。"));
					})
				]
				+ SVerticalBox::Slot().AutoHeight()
				[
					SNew(SButton)
					.HAlign(HAlign_Center)
					.OnClicked_Raw(this, &SPartiArchitectPanel::OnCompareCandidatesClicked)
					[
						SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Load 3 Candidates"), TEXT("生成 3 个比选方案")); })
					]
				]
			]
		];
		return;
	}

	for (int32 Idx = 0; Idx < CompareCandidates.Num(); ++Idx)
	{
		const FPartiCandidateInfo& Cand = CompareCandidates[Idx];
		const bool bSelected = (SelectedCandidateIndex == Idx);
		const FString Title = FString::Printf(
			TEXT("%s  [%s]"),
			*(Cand.MasterplanLayout.IsEmpty() ? Cand.Typology : Cand.MasterplanLayout),
			*Cand.StyleId);
		const FString MetricsLine = bUseChinese
			? FString::Printf(TEXT("面积 %.0f㎡  ·  邻接缺口 %d  ·  降级 %d"), Cand.FloorAreaM2, Cand.UnmetAdjacencies, Cand.DegradationCount)
			: FString::Printf(TEXT("Area %.0fm²  ·  Unmet Adj %d  ·  Degradations %d"), Cand.FloorAreaM2, Cand.UnmetAdjacencies, Cand.DegradationCount);

		CandidatesListBox->AddSlot().AutoHeight().Padding(0, 0, 0, 8)
		[
			SNew(SBorder)
			.BorderImage(FCoreStyle::Get().GetBrush("GenericWhiteBox"))
			.BorderBackgroundColor(bSelected ? FSlateColor(PartiCardSelected) : FSlateColor(PartiCardDark))
			.Padding(FMargin(10.0f, 10.0f))
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top).Padding(0, 0, 10, 0)
					[
						SNew(SPartiMassingPlanPreview)
						.Typology(Cand.Typology)
						.bMasterplan(!Cand.MasterplanLayout.IsEmpty())
					]
					+ SHorizontalBox::Slot().FillWidth(1.0f).VAlign(VAlign_Center)
					[
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 3)
						[
							SNew(STextBlock)
							.Font(FCoreStyle::GetDefaultFontStyle("Bold", 10))
							.Text(FText::FromString(Title))
						]
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
						[
							SNew(STextBlock)
							.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
							.ColorAndOpacity(FSlateColor(FLinearColor(0.70f, 0.72f, 0.75f, 1.0f)))
							.AutoWrapText(true)
							.Text(FText::FromString(Cand.Rationale))
						]
						+ SVerticalBox::Slot().AutoHeight()
						[
							SNew(STextBlock)
							.Font(FCoreStyle::GetDefaultFontStyle("Regular", 8))
							.ColorAndOpacity(FSlateColor(PartiPlanBlue))
							.Text(FText::FromString(MetricsLine))
						]
					]
				]
				+ SVerticalBox::Slot().AutoHeight()
				[
					SNew(SButton)
					.HAlign(HAlign_Center)
					.ContentPadding(FMargin(6.0f, 5.0f))
					.ButtonColorAndOpacity(bSelected ? FSlateColor(PartiAccentBlue) : FSlateColor(FLinearColor(0.22f, 0.23f, 0.25f, 1.0f)))
					.OnClicked_Lambda([this, Idx]() { return OnSelectCandidateCardClicked(Idx); })
					[
						SNew(STextBlock)
						.ColorAndOpacity(bSelected ? FSlateColor(FLinearColor::White) : FSlateColor(FLinearColor(0.86f, 0.88f, 0.90f, 1.0f)))
						.Text(bSelected ? L(TEXT("Selected"), TEXT("已选中")) : L(TEXT("Choose This Option"), TEXT("选这个方案")))
					]
				]
			]
		];
	}
}

TSharedRef<SWidget> SPartiArchitectPanel::BuildDeliveryTab()
{
	return SNew(SVerticalBox)
		+ SVerticalBox::Slot().FillHeight(1.0f)
		[
			SNew(SScrollBox)
			+ SScrollBox::Slot().Padding(0, 2, 4, 8)
			[
				SNew(SVerticalBox)

				// ---- Version Row ----
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().FillWidth(1.0f).VAlign(VAlign_Center)
					[
						SNew(STextBlock)
						.Font(FCoreStyle::GetDefaultFontStyle("Bold", 10))
						.Text_Lambda([this]()
						{
							return bUseChinese
								? FText::FromString(FString::Printf(TEXT("版本 v%d（当前）"), SessionVersion))
								: FText::FromString(FString::Printf(TEXT("Version v%d (Current)"), SessionVersion));
						})
					]
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
					[
						SNew(SButton)
						.OnClicked_Raw(this, &SPartiArchitectPanel::OnRollbackClicked)
						[
							SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Rollback v1"), TEXT("回退 v1")); })
						]
					]
				]

				// ---- Session Save/Restore (increment 220) ----
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 4, 0)
					[
						SNew(SButton)
						.HAlign(HAlign_Center)
						.OnClicked_Raw(this, &SPartiArchitectPanel::OnSaveSessionClicked)
						[
							SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Save Session"), TEXT("保存会话")); })
						]
					]
					+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(4, 0, 0, 0)
					[
						SNew(SButton)
						.HAlign(HAlign_Center)
						.OnClicked_Raw(this, &SPartiArchitectPanel::OnRestoreSessionClicked)
						[
							SNew(STextBlock).Text_Lambda([this]() { return bRestoreReplaceArmed ? L(TEXT("Replace Live Session"), TEXT("替换活会话")) : L(TEXT("Restore Session"), TEXT("恢复会话")); })
						]
					]
				]

				// ---- Degradations Section ----
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
				[
					SNew(STextBlock)
					.Font(FCoreStyle::GetDefaultFontStyle("Bold", 10))
					.Text_Lambda([this]() { return L(TEXT("Degradations You Should Know"), TEXT("需要你知道的降级")); })
				]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
				[
					SAssignNew(DegradationsListBox, SVerticalBox)
				]

				// ---- Critique Proposals Section ----
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
				[
					SNew(STextBlock)
					.Font(FCoreStyle::GetDefaultFontStyle("Bold", 10))
					.Text_Lambda([this]() { return L(TEXT("Critique Proposals"), TEXT("审查提案")); })
				]
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
				[
					SNew(SBorder)
					.BorderImage(FAppStyle::GetBrush("ToolPanel.GroupBorder"))
					.Padding(FMargin(10.0f, 8.0f))
					[
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
						[
							SNew(STextBlock)
							.AutoWrapText(true)
							.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
							.Text_Lambda([this]() { return GetCurrentCritiqueSummaryText(); })
						]
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
						[
							SNew(STextBlock)
							.Font(FCoreStyle::GetDefaultFontStyle("Regular", 8))
							.ColorAndOpacity(FSlateColor(FLinearColor(0.60f, 0.62f, 0.65f, 1.0f)))
							.Text_Lambda([this]() { return L(TEXT("Confirm one at a time — never auto-applied"), TEXT("逐条确认，不会自动应用")); })
						]
						// Increment 165: each click confirms and
						// applies exactly one stored critique
						// proposal; proposals never auto-apply.
						+ SVerticalBox::Slot().AutoHeight()
						[
							SNew(SHorizontalBox)
							+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
							[
								SNew(SButton)
								.HAlign(HAlign_Center)
								.OnClicked_Raw(this, &SPartiArchitectPanel::OnApplyCritiqueProposalClicked)
								[
									SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Confirm & Apply Next Critique Proposal"), TEXT("确认应用下一条审查提案")); })
								]
							]
							+ SHorizontalBox::Slot().AutoWidth()
							[
								SNew(SButton)
								.OnClicked_Raw(this, &SPartiArchitectPanel::OnSkipCritiqueProposalClicked)
								[
									SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Skip"), TEXT("先跳过")); })
								]
							]
						]
					]
				]

				// ---- Review Tool Buttons Row ----
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().FillWidth(1.2f).Padding(0, 0, 4, 0)
					[
						SNew(SButton)
						.HAlign(HAlign_Center)
						.OnClicked_Raw(this, &SPartiArchitectPanel::OnCaptureAndCritiqueClicked)
						[
							SNew(STextBlock)
							.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
							.Text_Lambda([this]() { return L(TEXT("Capture & 5-Dim Critique"), TEXT("截屏并五维建筑审查")); })
						]
					]
					+ SHorizontalBox::Slot().FillWidth(0.9f).Padding(0, 0, 4, 0)
					[
						SNew(SButton)
						.HAlign(HAlign_Center)
						.OnClicked_Raw(this, &SPartiArchitectPanel::OnCycleCameraViewClicked)
						[
							SNew(STextBlock)
							.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
							.Text_Lambda([this]() { return L(TEXT("4-View Cam"), TEXT("切换机位")); })
						]
					]
					+ SHorizontalBox::Slot().FillWidth(0.9f)
					[
						SNew(SButton)
						.HAlign(HAlign_Center)
						.OnClicked_Raw(this, &SPartiArchitectPanel::OnOpenSvgPlanClicked)
						[
							SNew(STextBlock)
							.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
							.Text_Lambda([this]() { return L(TEXT("2D Plan"), TEXT("2D 平面图")); })
						]
					]
				]

				// ---- Full Live Receipt & Deliberation Log ----
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
				[
					SNew(SBorder)
					.BorderImage(FAppStyle::GetBrush("ToolPanel.GroupBorder"))
					.Padding(FMargin(8.0f, 6.0f))
					[
						SNew(STextBlock)
						.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
						.AutoWrapText(true)
						.Text_Lambda([this]() { return FText::FromString(StatusText); })
					]
				]
			]
		]

		// ---- Sticky Footer: Honest Bake Scope + Primary Bake CTA ----
		+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 0)
		[
			SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
			[
				SNew(SSeparator).Orientation(Orient_Horizontal)
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
			[
				SNew(STextBlock)
				.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
				.ColorAndOpacity(FSlateColor(FLinearColor(0.68f, 0.70f, 0.73f, 1.0f)))
				.AutoWrapText(true)
				.Text_Lambda([this]()
				{
					return L(
						TEXT("Bakes native Nanite StaticMesh + ISM groups (zero plugin dependency). Lights are not included."),
						TEXT("烘焙生成原生 Nanite 静态网格和 ISM，灯光不包含在内。"));
				})
			]
			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(SButton)
				.HAlign(HAlign_Center)
				.ContentPadding(FMargin(8.0f, 8.0f))
				.ButtonColorAndOpacity(FSlateColor(PartiAccentBlue))
				.OnClicked_Raw(this, &SPartiArchitectPanel::OnBakeNaniteClicked)
				[
					SNew(STextBlock)
					.Font(FCoreStyle::GetDefaultFontStyle("Bold", 10))
					.ColorAndOpacity(FSlateColor(FLinearColor::White))
					.Text_Lambda([this]() { return L(TEXT("Bake Native Nanite StaticMesh"), TEXT("烘焙为原生 Nanite 静态网格 (可卸插件)")); })
				]
			]
		];
}

void SPartiArchitectPanel::RebuildDegradationsList()
{
	if (!DegradationsListBox.IsValid())
	{
		return;
	}
	DegradationsListBox->ClearChildren();

	if (LatestDegradationNotes.Num() == 0)
	{
		DegradationsListBox->AddSlot().AutoHeight()
		[
			SNew(SBorder)
			.BorderImage(FAppStyle::GetBrush("ToolPanel.GroupBorder"))
			.Padding(FMargin(10.0f, 8.0f))
			[
				SNew(STextBlock)
				.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
				.ColorAndOpacity(FSlateColor(FLinearColor(0.62f, 0.64f, 0.67f, 1.0f)))
				.Text_Lambda([this]() { return L(TEXT("No degradations reported in the latest receipt."), TEXT("当前无降级记录。")); })
			]
		];
		return;
	}

	for (const FString& Note : LatestDegradationNotes)
	{
		DegradationsListBox->AddSlot().AutoHeight().Padding(0, 0, 0, 6)
		[
			SNew(SBorder)
			.BorderImage(FCoreStyle::Get().GetBrush("GenericWhiteBox"))
			.BorderBackgroundColor(FSlateColor(PartiWarnBg))
			.Padding(FMargin(10.0f, 8.0f))
			[
				SNew(STextBlock)
				.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
				.ColorAndOpacity(FSlateColor(PartiAmberLock))
				.AutoWrapText(true)
				.Text(FText::FromString(Note))
			]
		];
	}
}

TSharedRef<SWidget> SPartiArchitectPanel::BuildSettingsTab()
{
	return SNew(SScrollBox)
		+ SScrollBox::Slot().Padding(0, 2, 4, 8)
		[
			SNew(SVerticalBox)

			// Language & Backend Section
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
			[
				SNew(SBorder)
				.BorderImage(FAppStyle::GetBrush("ToolPanel.GroupBorder"))
				.Padding(FMargin(10.0f, 8.0f))
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
					[
						SNew(STextBlock)
						.Font(FCoreStyle::GetDefaultFontStyle("Bold", 10))
						.Text_Lambda([this]() { return L(TEXT("General & Local Backend"), TEXT("常规设置与本地后端")); })
					]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().FillWidth(1.0f).VAlign(VAlign_Center)
						[
							SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Interface Language:"), TEXT("界面语言:")); })
						]
						+ SHorizontalBox::Slot().AutoWidth()
						[
							SNew(SButton)
							.OnClicked_Raw(this, &SPartiArchitectPanel::OnToggleLanguageClicked)
							[
								SNew(STextBlock)
								.Text_Lambda([this]() { return FText::FromString(bUseChinese ? TEXT("EN / 英文") : TEXT("中文 / ZH")); })
							]
						]
					]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
						[
							SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Backend:"), TEXT("本地后端:")); })
						]
						+ SHorizontalBox::Slot().FillWidth(1.0f)
						[
							SNew(SEditableTextBox)
							.Text(FText::FromString(BackendUrl))
							.OnTextCommitted_Lambda([this](const FText& NewText, ETextCommit::Type)
							{
								BackendUrl = NewText.ToString().TrimStartAndEnd();
							})
						]
					]
					+ SVerticalBox::Slot().AutoHeight()
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
						[
							SNew(SButton)
							.HAlign(HAlign_Center)
							.OnClicked_Raw(this, &SPartiArchitectPanel::OnCheckBackendClicked)
							[
								SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Check Connection"), TEXT("检查连接")); })
							]
						]
						+ SHorizontalBox::Slot().FillWidth(1.0f)
						[
							SNew(SButton)
							.HAlign(HAlign_Center)
							.OnClicked_Raw(this, &SPartiArchitectPanel::OnStartBackendClicked)
							[
								SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Start Backend"), TEXT("启动后端")); })
							]
						]
					]
				]
			]

			// BYOK LLM API Settings Section
			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
			[
				SNew(SBorder)
				.BorderImage(FAppStyle::GetBrush("ToolPanel.GroupBorder"))
				.Padding(FMargin(10.0f, 8.0f))
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
					[
						SNew(STextBlock)
						.Font(FCoreStyle::GetDefaultFontStyle("Bold", 10))
						.Text_Lambda([this]() { return L(TEXT("LLM API Key (BYOK, Local Memory Only)"), TEXT("LLM 大模型 API Key（自带密钥，仅存本地内存）")); })
					]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 4)
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
						[ SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("API Key:"), TEXT("API 密钥:")); }) ]
						+ SHorizontalBox::Slot().FillWidth(1.0f)
						[
							SNew(SEditableTextBox)
							.IsPassword(true)
							.HintText_Lambda([this]() { return L(TEXT("Paste API key (auto-detects DeepSeek / Gemini / OpenAI / Claude / OpenRouter)"), TEXT("粘贴 API Key（自动识别 DeepSeek / Gemini / OpenAI / Claude / OpenRouter）")); })
							.OnTextChanged_Lambda([this](const FText& NewText)
							{
								LlmApiKey = NewText.ToString().TrimStartAndEnd();
								const FString Detected = DetectProviderFromApiKey(LlmApiKey);
								if (!Detected.IsEmpty())
								{
									SelectProviderByName(Detected);
									StatusText = bUseChinese
										? FString::Printf(TEXT("已根据 API Key 自动识别供应商为 [%s] 并匹配接口地址（如为通义千问请手动选 qwen）。点击“测试连接”即可自动保存并测通。"), *Detected)
										: FString::Printf(TEXT("Auto-detected provider [%s] and matched endpoint URL from API key. Click 'Test Connection' to save & verify."), *Detected);
								}
							})
						]
					]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 4)
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
						[ SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Provider:"), TEXT("供应商:")); }) ]
						+ SHorizontalBox::Slot().FillWidth(1.0f)
						[
							SAssignNew(LlmProviderCombo, SComboBox<TSharedPtr<FString>>)
							.OptionsSource(&LlmProviderOptions)
							.InitiallySelectedItem(SelectedLlmProvider)
							.OnGenerateWidget_Lambda([](TSharedPtr<FString> Item)
							{
								return SNew(STextBlock).Text(FText::FromString(*Item));
							})
							.OnSelectionChanged_Lambda([this](TSharedPtr<FString> NewVal, ESelectInfo::Type)
							{
								if (!NewVal.IsValid()) return;
								SelectedLlmProvider = NewVal;
								RefreshModelsForProvider(*NewVal);
							})
							[
								SNew(STextBlock).Text_Lambda([this]()
								{
									return SelectedLlmProvider.IsValid() ? FText::FromString(*SelectedLlmProvider) : FText::GetEmpty();
								})
							]
						]
					]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 4)
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
						[ SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Model:"), TEXT("模型:")); }) ]
						+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 4, 0)
						[
							SAssignNew(LlmModelCombo, SComboBox<TSharedPtr<FString>>)
							.OptionsSource(&LlmModelOptions)
							.InitiallySelectedItem(SelectedLlmModel)
							.OnGenerateWidget_Lambda([this](TSharedPtr<FString> Item)
							{
								if (Item.IsValid() && *Item == TEXT("custom"))
								{
									return SNew(STextBlock).Text(L(TEXT("Custom Model ID..."), TEXT("自定义模型名称...")));
								}
								return SNew(STextBlock).Text(FText::FromString(*Item));
							})
							.OnSelectionChanged_Lambda([this](TSharedPtr<FString> NewVal, ESelectInfo::Type)
							{
								if (!NewVal.IsValid()) return;
								SelectedLlmModel = NewVal;
								if (*NewVal == TEXT("custom"))
								{
									bCustomModelMode = true;
									return;
								}
								bCustomModelMode = false;
								LlmModel = *NewVal;
							})
							[
								SNew(STextBlock).Text_Lambda([this]()
								{
									if (bCustomModelMode)
									{
										return L(TEXT("Custom Model ID..."), TEXT("自定义模型名称..."));
									}
									return FText::FromString(LlmModel);
								})
							]
						]
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
						[
							SNew(SButton)
							.OnClicked_Raw(this, &SPartiArchitectPanel::OnFetchLiveModelsClicked)
							.ToolTipText_Lambda([this]() { return L(TEXT("Auto-discover available models from provider /models API"), TEXT("自动从供应商接口识别当前 API Key 可用的最新模型列表")); })
							[
								SNew(STextBlock)
								.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
								.Text_Lambda([this]() { return L(TEXT("Fetch"), TEXT("自动识别")); })
							]
						]
					]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 2)
					[
						SNew(SHorizontalBox)
						.Visibility_Lambda([this]() { return bCustomModelMode ? EVisibility::Visible : EVisibility::Collapsed; })
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
						[ SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Custom Model:"), TEXT("自定义模型:")); }) ]
						+ SHorizontalBox::Slot().FillWidth(1.0f)
						[
							SNew(SEditableTextBox)
							.HintText_Lambda([this]() { return L(TEXT("e.g. gemini-3.5-flash-lite"), TEXT("例如：gemini-3.5-flash-lite")); })
							.Text_Lambda([this]() { return FText::FromString(LlmModel); })
							.OnTextChanged_Lambda([this](const FText& NewText) { LlmModel = NewText.ToString().TrimStartAndEnd(); })
						]
					]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 4)
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
						[ SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Endpoint:"), TEXT("接口地址:")); }) ]
						+ SHorizontalBox::Slot().FillWidth(1.0f)
						[
							SAssignNew(LlmBaseUrlCombo, SComboBox<TSharedPtr<FString>>)
							.OptionsSource(&LlmBaseUrlOptions)
							.InitiallySelectedItem(SelectedLlmBaseUrlOption)
							.OnGenerateWidget_Lambda([this](TSharedPtr<FString> Item)
							{
								if (Item.IsValid() && *Item == TEXT("custom"))
								{
									return SNew(STextBlock).Text(L(TEXT("Custom URL (Relay / Local)..."), TEXT("自定义中转 / 本地地址...")));
								}
								return SNew(STextBlock).Text(FText::FromString(*Item));
							})
							.OnSelectionChanged_Lambda([this](TSharedPtr<FString> NewVal, ESelectInfo::Type)
							{
								if (!NewVal.IsValid()) return;
								SelectedLlmBaseUrlOption = NewVal;
								if (*NewVal == TEXT("custom"))
								{
									bCustomBaseUrlMode = true;
									SelectProviderByName(TEXT("openai_compatible"));
									return;
								}
								bCustomBaseUrlMode = false;
								LlmBaseUrl = *NewVal;
								if (LlmBaseUrl.Contains(TEXT("deepseek.com"))) SelectProviderByName(TEXT("deepseek"));
								else if (LlmBaseUrl.Contains(TEXT("googleapis.com"))) SelectProviderByName(TEXT("gemini"));
								else if (LlmBaseUrl.Contains(TEXT("anthropic.com"))) SelectProviderByName(TEXT("anthropic"));
								else if (LlmBaseUrl.Contains(TEXT("dashscope.aliyuncs.com"))) SelectProviderByName(TEXT("qwen"));
								else if (LlmBaseUrl.Contains(TEXT("openrouter.ai"))) SelectProviderByName(TEXT("openrouter"));
								else if (LlmBaseUrl.Contains(TEXT("11434"))) SelectProviderByName(TEXT("ollama"));
								else if (LlmBaseUrl.Contains(TEXT("api.openai.com"))) SelectProviderByName(TEXT("openai"));
							})
							[
								SNew(STextBlock).Text_Lambda([this]()
								{
									if (bCustomBaseUrlMode)
									{
										return L(TEXT("Custom URL (Relay / Local)..."), TEXT("自定义中转 / 本地地址..."));
									}
									return FText::FromString(LlmBaseUrl.IsEmpty() ? TEXT("(Auto from Provider)") : LlmBaseUrl);
								})
							]
						]
					]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 2)
					[
						SNew(SHorizontalBox)
						.Visibility_Lambda([this]() { return bCustomBaseUrlMode ? EVisibility::Visible : EVisibility::Collapsed; })
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
						[ SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Custom URL:"), TEXT("自定义地址:")); }) ]
						+ SHorizontalBox::Slot().FillWidth(1.0f)
						[
							SNew(SEditableTextBox)
							.HintText_Lambda([this]() { return L(TEXT("e.g. https://your-relay.com/v1"), TEXT("例如：https://your-relay.com/v1")); })
							.Text_Lambda([this]() { return FText::FromString(LlmBaseUrl); })
							.OnTextChanged_Lambda([this](const FText& NewText) { LlmBaseUrl = NewText.ToString().TrimStartAndEnd(); })
						]
					]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 2)
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
						[
							SNew(SButton)
							.HAlign(HAlign_Center)
							.OnClicked_Lambda([this]() { return OnApplyLlmSettingsClicked(false); })
							[
								SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Apply Settings"), TEXT("保存配置")); })
							]
						]
						+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
						[
							SNew(SButton)
							.HAlign(HAlign_Center)
							.OnClicked_Raw(this, &SPartiArchitectPanel::OnTestLlmConnectionClicked)
							[
								SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Test Connection"), TEXT("测试连接")); })
							]
						]
						+ SHorizontalBox::Slot().AutoWidth()
						[
							SNew(SButton)
							.OnClicked_Lambda([this]() { return OnApplyLlmSettingsClicked(true); })
							[
								SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Clear"), TEXT("清除")); })
							]
						]
					]
				]
			]

			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(SBorder)
				.BorderImage(FAppStyle::GetBrush("ToolPanel.GroupBorder"))
				.Padding(FMargin(8.0f, 6.0f))
				[
					SNew(STextBlock)
					.Font(FCoreStyle::GetDefaultFontStyle("Regular", 9))
					.AutoWrapText(true)
					.Text_Lambda([this]() { return FText::FromString(StatusText); })
				]
			]
		];
}

FVector SPartiArchitectPanel::ComputeViewportPlacementPoint(UWorld* World) const
{
	if (GEditor)
	{
		for (FLevelEditorViewportClient* VC : GEditor->GetLevelViewportClients())
		{
			if (VC && VC->IsPerspective())
			{
				const FVector CamLoc = VC->GetViewLocation();
				const FVector CamFwd = VC->GetViewRotation().Vector();
				const FVector TraceEnd = CamLoc + CamFwd * 25000.0;
				if (World)
				{
					FHitResult Hit;
					FCollisionQueryParams Params(SCENE_QUERY_STAT(PartiAnchorTrace), false);
					if (World->LineTraceSingleByChannel(Hit, CamLoc, TraceEnd, ECC_WorldStatic, Params))
					{
						return Hit.Location;
					}
				}
				if (FMath::Abs(CamFwd.Z) > 0.05)
				{
					const double T = -CamLoc.Z / CamFwd.Z;
					if (T > 200.0 && T < 25000.0)
					{
						return CamLoc + CamFwd * T;
					}
				}
				return FVector(CamLoc.X + CamFwd.X * 1500.0, CamLoc.Y + CamFwd.Y * 1500.0, 0.0);
			}
		}
	}
	return FVector::ZeroVector;
}

APartiBuildingActor* SPartiArchitectPanel::FindOrSpawnPartiActor()
{
	UWorld* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
	if (!World) return nullptr;

	for (TActorIterator<APartiBuildingActor> It(World); It; ++It)
	{
		return *It;
	}

	FActorSpawnParameters Params;
	Params.Name = FName(TEXT("PartiArchitectActor"));
	const FVector SpawnLoc = ComputeViewportPlacementPoint(World);
	return World->SpawnActor<APartiBuildingActor>(APartiBuildingActor::StaticClass(), SpawnLoc, FRotator::ZeroRotator, Params);
}

FReply SPartiArchitectPanel::OnPlaceAnchorAtViewportClicked()
{
	UWorld* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
	if (!World)
	{
		StatusText = bUseChinese ? TEXT("错误：未找到活动编辑关卡。") : TEXT("Error: No active editor world found.");
		return FReply::Handled();
	}

	const FScopedTransaction Tx(LOCTEXT("PartiPlaceAnchorTx", "Place Parti Building Anchor"));
	APartiBuildingActor* Actor = FindOrSpawnPartiActor();
	if (!Actor)
	{
		return FReply::Handled();
	}

	const FVector TargetLoc = ComputeViewportPlacementPoint(World);
	Actor->Modify();
	Actor->SetActorLocation(TargetLoc);
	if (GEditor)
	{
		GEditor->SelectNone(false, true);
		GEditor->SelectActor(Actor, true, true, true);
	}

	StatusText = bUseChinese
		? FString::Printf(TEXT("已将 Parti 建筑锚点放置到视口焦点 (%.1f m, %.1f m, %.1f m)。可用 W/E 移动旋转，然后点击下方生成按钮。"),
			TargetLoc.X / 100.0, TargetLoc.Y / 100.0, TargetLoc.Z / 100.0)
		: FString::Printf(TEXT("Placed Parti anchor at viewport focus (%.1f m, %.1f m, %.1f m). Move/rotate with W/E, then click Generate."),
			TargetLoc.X / 100.0, TargetLoc.Y / 100.0, TargetLoc.Z / 100.0);
	return FReply::Handled();
}

bool SPartiArchitectPanel::ValidateExternalAssetMappingText()
{
	// Increment 158: same parser the backend client uses;
	// invalid text is named here and nothing is dispatched,
	// never a silent partial mapping.
	const PartiExternalAssetMappingText::FMappingTextReceipt
		Receipt = PartiExternalAssetMappingText::Parse(
			std::string(TCHAR_TO_UTF8(*ExternalAssetMappingText)));
	if (Receipt.Status != "invalid_named")
	{
		return true;
	}
	TArray<FString> Lines;
	for (const auto& Error : Receipt.Errors)
	{
		Lines.Add(FString::Printf(TEXT("line %d: %s"), Error.Line,
			*FString(UTF8_TO_TCHAR(Error.Problem.c_str()))));
	}
	StatusText = (bUseChinese
		? FString(TEXT("错误：外部资产映射文本无效，未发送任何请求："))
		: FString(TEXT("Error: external asset mapping text "
			"invalid, nothing sent: ")))
		+ FString::Join(Lines, TEXT("; "));
	return false;
}

FReply SPartiArchitectPanel::OnGenerateClicked(bool bMasterplan)
{
	const FScopedTransaction Transaction(LOCTEXT("PartiGenerateTx", "Parti Generate Architecture"));
	APartiBuildingActor* Actor = FindOrSpawnPartiActor();
	if (!Actor)
	{
		StatusText = bUseChinese ? TEXT("错误：未找到活动编辑关卡。") : TEXT("Error: No active editor world found.");
		return FReply::Handled();
	}

	Actor->Modify();
	Actor->BackendUrl = BackendUrl;
	Actor->bMasterplanMode = bMasterplan;
	LastGenerationMode = bMasterplan ? 1 : 0;
	Actor->ExampleProgram = SelectedProgram.IsValid() ? *SelectedProgram : TEXT("house");
	Actor->Typology = SelectedTypology.IsValid() ? *SelectedTypology : TEXT("u_courtyard");
	Actor->StyleId = SelectedStyle.IsValid() ? *SelectedStyle : TEXT("neo_chinese");
	Actor->MasterplanLayout = SelectedLayout.IsValid() ? *SelectedLayout : TEXT("courtyard_complex");
	Actor->Seed = CurrentSeed;
	if (!ValidateExternalAssetMappingText())
	{
		return FReply::Handled();
	}
	Actor->ExternalAssetMappingText = ExternalAssetMappingText;
	Actor->GenerateFromBackend();
	AwaitAsyncStatus(Actor);
	++SessionVersion;

	StatusText = bUseChinese
		? FString::Printf(TEXT("已发送%s请求 [%s / %s] -> %s"),
			bMasterplan ? TEXT("建筑群总图") : TEXT("单体建筑"),
			bMasterplan ? *Actor->MasterplanLayout : *Actor->Typology,
			*Actor->StyleId, *Actor->BackendUrl)
		: FString::Printf(TEXT("Dispatched %s request [%s / %s] -> %s"),
			bMasterplan ? TEXT("Masterplan") : TEXT("Single Building"),
			bMasterplan ? *Actor->MasterplanLayout : *Actor->Typology,
			*Actor->StyleId, *Actor->BackendUrl);

	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnCompileFormRecipeClicked()
{
	const FScopedTransaction Transaction(LOCTEXT("PartiCompileFormTx", "Parti Compile Form Recipe"));
	APartiBuildingActor* Actor = FindOrSpawnPartiActor();
	if (!Actor)
	{
		StatusText = bUseChinese ? TEXT("错误：未找到活动编辑关卡。") : TEXT("Error: No active editor world found.");
		return FReply::Handled();
	}

	Actor->Modify();
	Actor->BackendUrl = BackendUrl;
	Actor->StyleId = SelectedStyle.IsValid() ? *SelectedStyle : TEXT("neo_chinese");
	Actor->FormPreset = SelectedFormPreset.IsValid() ? *SelectedFormPreset : TEXT("neo_chinese_courtyard_hall");
	LastGenerationMode = 2;
	Actor->RoofFormOverride = SelectedRoofForm.IsValid() ? *SelectedRoofForm : TEXT("preset_default");
	if (!ValidateExternalAssetMappingText())
	{
		return FReply::Handled();
	}
	Actor->ExternalAssetMappingText = ExternalAssetMappingText;
	Actor->GenerateFormRecipeFromBackend();
	AwaitAsyncStatus(Actor);
	++SessionVersion;

	StatusText = bUseChinese
		? FString::Printf(TEXT("已发送形体配方编译 [%s | 风格=%s | 屋顶=%s] -> %s/v1/form/compile"),
			*Actor->FormPreset, *Actor->StyleId, *Actor->RoofFormOverride, *Actor->BackendUrl)
		: FString::Printf(TEXT("Dispatched FormRecipe [%s | style=%s | roof=%s] -> %s/v1/form/compile"),
			*Actor->FormPreset, *Actor->StyleId, *Actor->RoofFormOverride, *Actor->BackendUrl);
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnCycleCameraViewClicked()
{
	APartiBuildingActor* Actor = FindOrSpawnPartiActor();
	if (!Actor || !Actor->ShellMeshComponent)
	{
		StatusText = bUseChinese
			? TEXT("请先生成建筑或形体配方，再切换四机位。")
			: TEXT("Generate a building or form recipe first before planning cameras.");
		return FReply::Handled();
	}

	FBox Box(EForceInit::ForceInit);
	if (UDynamicMesh* DynMesh = Actor->ShellMeshComponent->GetDynamicMesh())
	{
		DynMesh->ProcessMesh([&Box](const UE::Geometry::FDynamicMesh3& Mesh)
		{
			if (Mesh.TriangleCount() > 0)
			{
				const UE::Geometry::FAxisAlignedBox3d B = Mesh.GetBounds();
				Box = FBox(FVector(B.Min.X, B.Min.Y, B.Min.Z), FVector(B.Max.X, B.Max.Y, B.Max.Z));
			}
		});
	}
	if (!Box.IsValid || Box.GetSize().GetMax() < 50.0)
	{
		StatusText = bUseChinese
			? TEXT("当前锚点还没有生成几何体，请先点击“生成建筑”或“生成形体配方”。")
			: TEXT("No generated geometry bounds found on PartiArchitectActor — click Generate or Compile Form Recipe first.");
		return FReply::Handled();
	}

	const float MinXM = static_cast<float>(Box.Min.X / 100.0);
	const float MaxXM = static_cast<float>(Box.Max.X / 100.0);
	const float MinYM = static_cast<float>(-Box.Max.Y / 100.0);
	const float MaxYM = static_cast<float>(-Box.Min.Y / 100.0);
	const float WidthM = FMath::Max(4.0f, MaxXM - MinXM);
	const float DepthM = FMath::Max(4.0f, MaxYM - MinYM);
	const float HeightM = FMath::Max(3.2f, static_cast<float>(Box.Max.Z / 100.0));
	const int32 EstFloors = FMath::Max(1, FMath::RoundToInt(HeightM / 3.4f));
	const float FloorH = HeightM / static_cast<float>(EstFloors);

	const FString VolumesJson = FString::Printf(
		TEXT("[{\"id\":\"active_mass\",\"role\":\"main\",\"x_m\":%.2f,\"y_m\":%.2f,\"w_m\":%.2f,\"d_m\":%.2f,\"base_floor\":0,\"floors\":%d,\"floor_height_m\":%.2f}]"),
		MinXM, MinYM, WidthM, DepthM, EstFloors, FloorH);

	FString NeighborsJson;
	if (Actor->GetWorld())
	{
		NeighborsJson = FPartiTerrainSampler::ScanNeighborBuildingsJson(
			Actor->GetWorld(), Actor, Actor->GetActorLocation(),
			FMath::Max(WidthM, MaxXM), FMath::Max(DepthM, MaxYM), 40.0f);
	}

	const int32 TargetIdx = CurrentCameraViewIndex;
	CurrentCameraViewIndex = (CurrentCameraViewIndex + 1) % 4;
	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	TWeakObjectPtr<APartiBuildingActor> WeakActor(Actor);

	FPartiBackendClient::RequestCameraPlan(
		BackendUrl, VolumesJson, NeighborsJson, TEXT("south"),
		FOnPartiCamerasReceived::CreateLambda([WeakSelf, WeakActor, TargetIdx](bool bOk, const TArray<FPartiCameraView>& Views, const FString& Err)
		{
			TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin();
			if (!Self) return;
			if (!bOk || Views.Num() == 0)
			{
				Self->StatusText = FString::Printf(TEXT("Camera plan error: %s"), *Err);
				return;
			}

			const FPartiCameraView& View = Views[TargetIdx % Views.Num()];
			APartiBuildingActor* Act = WeakActor.Get();
			const FTransform ActorXf = Act ? Act->GetActorTransform() : FTransform::Identity;
			const FVector CamLocCm = ActorXf.TransformPosition(
				FVector(View.PositionM.X * 100.0, -View.PositionM.Y * 100.0, View.PositionM.Z * 100.0));
			const FVector LookAtCm = ActorXf.TransformPosition(
				FVector(View.LookAtM.X * 100.0, -View.LookAtM.Y * 100.0, View.LookAtM.Z * 100.0));

			bool bMovedViewport = false;
			if (GEditor)
			{
				for (FLevelEditorViewportClient* VC : GEditor->GetLevelViewportClients())
				{
					if (VC && VC->IsPerspective())
					{
						VC->SetViewLocation(CamLocCm);
						VC->SetViewRotation((LookAtCm - CamLocCm).Rotation());
						VC->Invalidate();
						bMovedViewport = true;
						break;
					}
				}
			}

			const FString AdjNote = View.Adjustments.Num() > 0
				? FString::Printf(TEXT(" | avoided: %s"), *FString::Join(View.Adjustments, TEXT(", ")))
				: (View.bClear ? TEXT(" | clear") : FString::Printf(TEXT(" | OCCLUDED: %s"), *FString::Join(View.OccludedBy, TEXT(", "))));

			Self->StatusText = FString::Printf(
				TEXT("%s [%d/%d] %s (%.0fmm)%s%s"),
				Self->bUseChinese ? TEXT("机位") : TEXT("Camera"),
				(TargetIdx % Views.Num()) + 1,
				Views.Num(),
				*View.Name,
				View.FocalMm,
				*AdjNote,
				bMovedViewport ? TEXT("") : TEXT(" [no perspective viewport]"));
		}));

	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnDesignFromPromptClicked()
{
	const FScopedTransaction Transaction(LOCTEXT("PartiDesignBriefTx", "Parti Design From Brief"));
	APartiBuildingActor* Actor = FindOrSpawnPartiActor();
	if (!Actor)
	{
		StatusText = bUseChinese ? TEXT("错误：未找到活动编辑关卡。") : TEXT("Error: No active editor world found.");
		return FReply::Handled();
	}
	Actor->Modify();
	Actor->BackendUrl = BackendUrl;
	if (!ValidateExternalAssetMappingText())
	{
		return FReply::Handled();
	}
	Actor->ExternalAssetMappingText = ExternalAssetMappingText;
	// Increment 119/190: Tick mirrors the actor status
	// (receipt + deliberation chain) into the panel when the
	// structured state for this generation turns terminal.
	Actor->DesignFromPrompt(DesignPrompt, TEXT("ue_editor"));
	AwaitAsyncStatus(Actor);
	++SessionVersion;
	StatusText = bUseChinese
		? FString::Printf(TEXT("正在按描述规划建筑：“%s”"), *DesignPrompt)
		: FString::Printf(TEXT("Designing from brief: \"%s\""), *DesignPrompt);
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnCompareCandidatesClicked()
{
	const FString Style = SelectedStyle.IsValid() ? *SelectedStyle : TEXT("neo_chinese");
	const FString Typ = SelectedTypology.IsValid() ? *SelectedTypology : TEXT("u_courtyard");
	const FString Layout = SelectedLayout.IsValid() ? *SelectedLayout : TEXT("courtyard_complex");
	StatusText = bUseChinese ? TEXT("正在对比 3 个建筑方案（不自动代选）...") : TEXT("Comparing 3 architectural parti candidates (no auto-selection)...");
	OnSelectTabClicked(1);
	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	FPartiBackendClient::RequestDesignCandidates(
		BackendUrl, TEXT("ue_editor"), DesignPrompt, Style, Typ, bMasterplanScope, Layout, CurrentSeed,
		FOnPartiCandidatesReceived::CreateLambda([WeakSelf](bool bOk, const TArray<FPartiCandidateInfo>& Candidates, const FString& Summary)
		{
			if (TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin())
			{
				Self->StatusText = Summary;
				if (bOk)
				{
					Self->CompareCandidates = Candidates;
					Self->SelectedCandidateIndex = INDEX_NONE;
					Self->RebuildCandidatesList();
				}
			}
		}));
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnSelectCandidateCardClicked(int32 Index)
{
	if (CompareCandidates.IsValidIndex(Index))
	{
		SelectedCandidateIndex = Index;
		RebuildCandidatesList();
		const FPartiCandidateInfo& C = CompareCandidates[Index];
		StatusText = bUseChinese
			? FString::Printf(TEXT("已选中候选方案 [%s / %s]；可填写选择理由后点击“按选中方案生成”。"), *C.Typology, *C.StyleId)
			: FString::Printf(TEXT("Selected candidate [%s / %s]; add an optional reason and click Generate Selected Option."), *C.Typology, *C.StyleId);
	}
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnApplySelectedCandidateClicked()
{
	if (!CompareCandidates.IsValidIndex(SelectedCandidateIndex))
	{
		StatusText = bUseChinese
			? TEXT("请先在上方点击选中一个候选方案（系统不自动代选）。")
			: TEXT("Please select one candidate card above first (system never auto-selects).");
		return FReply::Handled();
	}
	APartiBuildingActor* Actor = FindOrSpawnPartiActor();
	if (!Actor)
	{
		StatusText = bUseChinese ? TEXT("错误：未找到活动编辑关卡。") : TEXT("Error: No active editor world found.");
		return FReply::Handled();
	}

	const FPartiCandidateInfo& Cand = CompareCandidates[SelectedCandidateIndex];
	const FString Style = SelectedStyle.IsValid() ? *SelectedStyle : TEXT("neo_chinese");
	const FString Typ = SelectedTypology.IsValid() ? *SelectedTypology : TEXT("u_courtyard");
	const FString Layout = SelectedLayout.IsValid() ? *SelectedLayout : TEXT("courtyard_complex");
	StatusText = bUseChinese
		? FString::Printf(TEXT("正在按选中方案 [%s] 生成三维建筑并记入决策记录..."), *Cand.CandidateId)
		: FString::Printf(TEXT("Generating selected candidate [%s] and recording selection reason..."), *Cand.CandidateId);

	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	TWeakObjectPtr<APartiBuildingActor> WeakActor(Actor);
	FPartiBackendClient::RequestSelectCandidate(
		BackendUrl, TEXT("ue_editor"), DesignPrompt, Style, Typ, bMasterplanScope, Layout, CurrentSeed,
		Cand.CandidateId, SelectionReasonText,
		FOnPartiSceneReceived::CreateLambda([WeakSelf, WeakActor, Cand](bool bOk, const FPartiHybridScene& Scene, const FString& Err)
		{
			TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin();
			if (!Self) return;
			if (!bOk)
			{
				Self->StatusText = FString::Printf(TEXT("Candidate generation failed: %s"), *Err);
				return;
			}
			if (APartiBuildingActor* A = WeakActor.Get())
			{
				A->ApplyHybridScene(Scene);
			}
			++Self->SessionVersion;
			Self->StatusText = Self->bUseChinese
				? FString::Printf(TEXT("已按选中方案 [%s / %s] 生成建筑，选择理由已记入决策记录。"), *Cand.Typology, *Cand.StyleId)
				: FString::Printf(TEXT("Generated selected candidate [%s / %s]; selection reason recorded."), *Cand.Typology, *Cand.StyleId);
		}));
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnLockCurrentStyleClicked()
{
	const FString Style = SelectedStyle.IsValid() ? *SelectedStyle : TEXT("neo_chinese");
	return OnToggleLockClicked(TEXT("style_id"), TEXT("style"), Style);
}

FReply SPartiArchitectPanel::OnLockCurrentTypologyClicked()
{
	const FString Typ = SelectedTypology.IsValid() ? *SelectedTypology : TEXT("u_courtyard");
	return OnToggleLockClicked(TEXT("typology"), TEXT("typology"), Typ);
}

FReply SPartiArchitectPanel::OnCaptureAndCritiqueClicked()
{
	const FString Typ = SelectedTypology.IsValid() ? *SelectedTypology : TEXT("u_courtyard");
	const FString Style = SelectedStyle.IsValid() ? *SelectedStyle : TEXT("neo_chinese");
	const FString CapPath = FPartiViewportCapturer::CaptureActiveViewportPng(TEXT("critique"));
	StatusText = bUseChinese
		? FString::Printf(TEXT("已截屏 -> %s；正在执行五维建筑审查..."), *CapPath)
		: FString::Printf(TEXT("Captured viewport -> %s; running 5-dim architectural critique..."), *CapPath);

	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	FPartiBackendClient::RequestCritique(
		BackendUrl, TEXT("ue_editor"), TEXT("ue_viewport_building"), Typ, Style, CapPath,
		FOnPartiCritiqueReceived::CreateLambda(
			[WeakSelf, Typ, Style](bool bOk, const FString& Report, const FString& ProposalsJson)
		{
			if (TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin())
			{
				// Increment 165: store proposals for the
				// confirm-apply button; receiving a
				// critique applies nothing by itself.
				Self->PendingCritiqueProposalsJson = bOk ? ProposalsJson : FString();
				Self->NextCritiqueProposalIndex = 0;
				Self->CritiqueBaseTypology = Typ;
				Self->CritiqueBaseStyle = Style;
				Self->StatusText = Report;
				Self->LatestDegradationNotes.Reset();
				TArray<FString> Lines;
				Report.ParseIntoArrayLines(Lines, true);
				for (const FString& Line : Lines)
				{
					if (Line.Contains(TEXT("Degradation")) || Line.Contains(TEXT("degradation")) || Line.Contains(TEXT("降级")))
					{
						Self->LatestDegradationNotes.Add(Line);
					}
				}
				Self->RebuildDegradationsList();
			}
		}));
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnSkipCritiqueProposalClicked()
{
	TArray<TSharedPtr<FJsonValue>> Proposals;
	if (PendingCritiqueProposalsJson.IsEmpty()
		|| !FJsonSerializer::Deserialize(
			TJsonReaderFactory<>::Create(PendingCritiqueProposalsJson),
			Proposals)
		|| NextCritiqueProposalIndex >= Proposals.Num())
	{
		StatusText = bUseChinese
			? TEXT("当前没有可跳过的待确认提案。")
			: TEXT("No pending critique proposal to skip.");
		return FReply::Handled();
	}
	++NextCritiqueProposalIndex;
	StatusText = bUseChinese
		? FString::Printf(TEXT("已跳过当前审查提案（未改动场景），剩余 %d 条待确认。"), FMath::Max(0, Proposals.Num() - NextCritiqueProposalIndex))
		: FString::Printf(TEXT("Skipped current critique proposal (scene untouched); %d remaining."), FMath::Max(0, Proposals.Num() - NextCritiqueProposalIndex));
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnApplyCritiqueProposalClicked()
{
	// Increment 165: this click is the architect's
	// explicit confirmation for exactly one proposal.
	TArray<TSharedPtr<FJsonValue>> Proposals;
	if (PendingCritiqueProposalsJson.IsEmpty()
		|| !FJsonSerializer::Deserialize(
			TJsonReaderFactory<>::Create(PendingCritiqueProposalsJson),
			Proposals)
		|| Proposals.Num() == 0)
	{
		StatusText = bUseChinese
			? TEXT("没有待确认的审查提案：先运行截屏审查，提案不会自动应用。")
			: TEXT("No critique proposals pending: run Capture & Critique first; proposals never auto-apply.");
		return FReply::Handled();
	}
	if (NextCritiqueProposalIndex >= Proposals.Num())
	{
		StatusText = FString::Printf(
			TEXT("All %d critique proposal(s) already confirm-applied; run critique again for new proposals."),
			Proposals.Num());
		return FReply::Handled();
	}
	const TSharedPtr<FJsonObject> Proposal =
		Proposals[NextCritiqueProposalIndex]->AsObject();
	if (!Proposal.IsValid())
	{
		StatusText = TEXT("Stored critique proposal is malformed; nothing sent.");
		return FReply::Handled();
	}
	if (!ValidateExternalAssetMappingText())
	{
		return FReply::Handled();
	}
	APartiBuildingActor* Actor = FindOrSpawnPartiActor();
	if (!Actor)
	{
		StatusText = bUseChinese ? TEXT("错误：未找到活动编辑关卡。") : TEXT("Error: No active editor world found.");
		return FReply::Handled();
	}
	const FString ProposalId = Proposal->GetStringField(TEXT("id"));
	const FString Action = Proposal->GetStringField(TEXT("action"));
	const TSharedPtr<FJsonObject>* ArgsObj = nullptr;
	FString ArgsJson = TEXT("{}");
	if (Proposal->TryGetObjectField(TEXT("args"), ArgsObj)
		&& ArgsObj && ArgsObj->IsValid())
	{
		FJsonSerializer::Serialize(ArgsObj->ToSharedRef(),
			TJsonWriterFactory<>::Create(&ArgsJson));
	}
	const FString BaseTyp = CritiqueBaseTypology.IsEmpty()
		? (SelectedTypology.IsValid() ? *SelectedTypology : TEXT("u_courtyard"))
		: CritiqueBaseTypology;
	const FString BaseStyle = CritiqueBaseStyle.IsEmpty()
		? (SelectedStyle.IsValid() ? *SelectedStyle : TEXT("neo_chinese"))
		: CritiqueBaseStyle;
	StatusText = FString::Printf(
		TEXT("Confirm-applying critique proposal %s [%s] (%d/%d)..."),
		*ProposalId, *Action,
		NextCritiqueProposalIndex + 1, Proposals.Num());
	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	TWeakObjectPtr<APartiBuildingActor> WeakActor(Actor);
	const int32 AppliedIndex = NextCritiqueProposalIndex;
	FPartiBackendClient::RequestCritiqueApply(
		BackendUrl, TEXT("ue_editor"), Action, ArgsJson,
		DesignPrompt, BaseTyp, BaseStyle, CurrentSeed,
		/*bConfirmedByArchitect=*/true,
		FOnPartiSceneReceived::CreateLambda(
			[WeakSelf, WeakActor, ProposalId, Action, ArgsJson, AppliedIndex]
			(bool bOk, const FPartiHybridScene& Scene, const FString& Err)
		{
			TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin();
			if (!Self) return;
			if (!bOk)
			{
				// Index does not advance: the same
				// proposal stays pending and retryable.
				Self->StatusText = FString::Printf(
					TEXT("Critique proposal %s [%s] NOT applied: %s (still pending, click again to retry)"),
					*ProposalId, *Action, *Err);
				return;
			}
			if (APartiBuildingActor* A = WeakActor.Get())
			{
				A->ApplyHybridScene(Scene);
			}
			Self->NextCritiqueProposalIndex = AppliedIndex + 1;
			++Self->SessionVersion;
			// Later proposals redesign from the applied
			// state, not the pre-critique selection.
			TSharedPtr<FJsonObject> Args;
			if (FJsonSerializer::Deserialize(
					TJsonReaderFactory<>::Create(ArgsJson), Args)
				&& Args.IsValid())
			{
				FString Value;
				if (Action == TEXT("change_typology")
					&& Args->TryGetStringField(TEXT("typology"), Value))
				{
					Self->CritiqueBaseTypology = Value;
				}
				else if (Action == TEXT("switch_style")
					&& Args->TryGetStringField(TEXT("style_id"), Value))
				{
					Self->CritiqueBaseStyle = Value;
				}
				else if (Action == TEXT("adjust_seed"))
				{
					double Delta = 0.0;
					if (Args->TryGetNumberField(TEXT("seed_delta"), Delta))
					{
						Self->CurrentSeed += static_cast<int32>(Delta);
					}
				}
			}
			Self->StatusText = FString::Printf(
				TEXT("Critique proposal %s [%s] confirm-applied; scene updated. Click again to confirm the next proposal, if any."),
				*ProposalId, *Action);
		}), ExternalAssetMappingText);
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnSpawnOrSolveSitePolygonClicked()
{
	UWorld* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
	if (!World)
	{
		StatusText = bUseChinese ? TEXT("未找到活动编辑关卡。") : TEXT("No active editor world.");
		return FReply::Handled();
	}

	APartiSiteBoundaryActor* Boundary = nullptr;
	for (TActorIterator<APartiSiteBoundaryActor> It(World); It; ++It)
	{
		Boundary = *It;
		break;
	}

	if (!Boundary)
	{
		const FScopedTransaction Tx(LOCTEXT("SpawnSitePolyTx", "Spawn Parti Site Boundary Polygon"));
		const FVector SpawnLoc = ComputeViewportPlacementPoint(World);
		Boundary = World->SpawnActor<APartiSiteBoundaryActor>(APartiSiteBoundaryActor::StaticClass(), SpawnLoc, FRotator::ZeroRotator);
		if (Boundary)
		{
			Boundary->SetActorLabel(TEXT("PartiSiteBoundary"));
			if (GEditor)
			{
				GEditor->SelectNone(false, true);
				GEditor->SelectActor(Boundary, true, true, true);
			}
		}
		StatusText = bUseChinese
			? TEXT("已在视口生成用地红线样条 PartiSiteBoundary！直接拖拽（或 Alt+拖拽添加）顶点围出范围，再点一次本按钮即可求解退界并贴合生成建筑。")
			: TEXT("Spawned PartiSiteBoundary spline! Drag/Alt-drag vertices in viewport to shape your parcel, then click again to solve & orient building.");
		return FReply::Handled();
	}

	const FString PlotJson = Boundary->BuildPlotPolygonJson();
	StatusText = bUseChinese ? TEXT("正在求解用地多边形退界与沿街朝向...") : TEXT("Solving arbitrary site polygon setbacks & street alignment...");
	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	TWeakObjectPtr<APartiBuildingActor> WeakActor(FindOrSpawnPartiActor());
	FPartiBackendClient::RequestSolveSitePolygon(
		BackendUrl, PlotJson,
		FOnPartiEnvelopeReceived::CreateLambda([WeakSelf, WeakActor](bool bOk, const FPartiBuildableEnvelope& Env, const FString& Err)
		{
			TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin();
			if (!Self) return;
			if (!bOk)
			{
				Self->StatusText = FString::Printf(TEXT("Site polygon error: %s"), *Err);
				return;
			}
			if (APartiBuildingActor* Actor = WeakActor.Get())
			{
				const FScopedTransaction Tx(LOCTEXT("ApplySiteEnvTx", "Orient Parti Building to Site Envelope"));
				Actor->Modify();
				Actor->SetActorLocation(FVector(Env.BuildableOriginM.X * 100.0, -Env.BuildableOriginM.Y * 100.0, Actor->GetActorLocation().Z));
				Actor->SetActorRotation(FRotator(0.0, -Env.DominantAngleDeg, 0.0));
				Actor->GenerateFromBackend();
			}
			Self->StatusText = Self->bUseChinese
				? FString::Printf(TEXT("红线求解完成：用地 %.0f m² -> 退界后 %.0f m² | 可建 %.1fx%.1fm（利用率 %.0f%%，沿街转角 %.1f°）"),
					Env.PlotAreaM2, Env.SetbackAreaM2, Env.BuildableWidthM, Env.BuildableDepthM,
					Env.UtilizationRatio * 100.0f, Env.DominantAngleDeg)
				: FString::Printf(TEXT("Site solved: plot %.0f m² -> setback %.0f m² | buildable %.1fx%.1fm (util %.0f%%, street yaw %.1f°)"),
					Env.PlotAreaM2, Env.SetbackAreaM2, Env.BuildableWidthM, Env.BuildableDepthM,
					Env.UtilizationRatio * 100.0f, Env.DominantAngleDeg);
		}));
	return FReply::Handled();
}

void SPartiArchitectPanel::ApplyPanelOptions(const FPartiPanelOptions& Options)
{
	// Increment 183: backend lists replace the offline
	// defaults. Selection is preserved by value; a value
	// the backend no longer offers resets to the first
	// option and is named, never silently swapped. An
	// empty list (older backend) keeps the current list
	// and is named by the health summary.
	TArray<FString> ResetNotes;
	auto ApplyList = [&ResetNotes](
		const TCHAR* Name, const TArray<FString>& BackendList,
		TArray<TSharedPtr<FString>>& PanelList,
		TSharedPtr<FString>& Selected,
		TSharedPtr<SComboBox<TSharedPtr<FString>>>& Combo)
	{
		if (BackendList.Num() == 0)
		{
			return;
		}
		const FString Previous = Selected.IsValid() ? *Selected : FString();
		PanelList.Reset();
		TSharedPtr<FString> Preserved;
		for (const FString& Item : BackendList)
		{
			TSharedPtr<FString> Entry = MakeShared<FString>(Item);
			if (Item == Previous)
			{
				Preserved = Entry;
			}
			PanelList.Add(Entry);
		}
		if (Preserved.IsValid())
		{
			Selected = Preserved;
		}
		else
		{
			Selected = PanelList[0];
			ResetNotes.Add(FString::Printf(
				TEXT("%s: '%s' not offered by backend, reset to '%s' (named)"),
				Name, *Previous, **Selected));
		}
		if (Combo.IsValid())
		{
			Combo->RefreshOptions();
		}
	};
	ApplyList(TEXT("programs"), Options.Programs, ProgramOptions, SelectedProgram, ProgramCombo);
	ApplyList(TEXT("typologies"), Options.Typologies, TypologyOptions, SelectedTypology, TypologyCombo);
	ApplyList(TEXT("styles"), Options.Styles, StyleOptions, SelectedStyle, StyleCombo);
	ApplyList(TEXT("layouts"), Options.Layouts, LayoutOptions, SelectedLayout, LayoutCombo);
	ApplyList(TEXT("form_presets"), Options.FormPresets, FormPresetOptions, SelectedFormPreset, FormPresetCombo);
	ApplyList(TEXT("roof_forms"), Options.RoofForms, RoofFormOptions, SelectedRoofForm, RoofFormCombo);
	if (ResetNotes.Num() > 0)
	{
		StatusText += TEXT(" | ") + FString::Join(ResetNotes, TEXT("; "));
	}
}

FReply SPartiArchitectPanel::OnCheckBackendClicked()
{
	StatusText = bUseChinese ? TEXT("正在检查本地 Parti 后端连接...") : TEXT("Checking local Parti backend...");
	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	FPartiBackendClient::RequestHealthCheck(
		BackendUrl,
		FOnPartiHealthReceived::CreateLambda(
			[WeakSelf](bool bOk, const FString& Msg, const FPartiPanelOptions& Options)
		{
			if (TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin())
			{
				Self->bBackendConnected = bOk;
				Self->StatusText = Msg;
				if (bOk)
				{
					Self->ApplyPanelOptions(Options);
				}
			}
		}));
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnStartBackendClicked()
{
	// Increment 182: per-launch random backend token. It
	// reaches the child through the environment (inherited
	// by CreateProc), never the command line, and is kept
	// only in FPartiBackendClient for the X-Parti-Token
	// header -- not logged, not shown in the panel.
	const FString BackendToken =
		FGuid::NewGuid().ToString(EGuidFormats::Digits);
	FPartiBackendClient::SetBackendToken(BackendToken);
	FPlatformMisc::SetEnvironmentVar(
		TEXT("PARTI_BACKEND_TOKEN"), *BackendToken);
	FProcHandle Proc = FPlatformProcess::CreateProc(
		TEXT("python"),
		TEXT("-m parti --serve 18765"),
		true, true, true, nullptr, 0,
		TEXT("D:\\development\\parti"),
		nullptr);
	if (Proc.IsValid())
	{
		AutoCheckBackendTimer = 1.5f;
		StatusText = bUseChinese
			? TEXT("已启动本地 Parti 后端（127.0.0.1:18765，本次启动随机 token 鉴权已启用），正在自动检查连接并加载完整选项...")
			: TEXT("Launched local Parti backend (127.0.0.1:18765, per-launch token auth on). Auto-checking connection in 1.5s...");
	}
	else
	{
		// Launch failed: drop the token so requests to a
		// manually started backend do not carry a stale one.
		FPartiBackendClient::SetBackendToken(FString());
		StatusText = bUseChinese
			? TEXT("未能启动 'python -m parti --serve 18765'，请确认 Python 已加入 PATH。")
			: TEXT("Could not launch 'python -m parti --serve 18765'. Ensure Python is on PATH.");
	}
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnNextVariantClicked()
{
	++CurrentSeed;
	auto AdvanceOption = [](const TArray<TSharedPtr<FString>>& Opts, TSharedPtr<FString>& Selected)
	{
		if (Opts.Num() == 0) return;
		int32 CurIdx = 0;
		for (int32 i = 0; i < Opts.Num(); ++i)
		{
			if (Opts[i] == Selected)
			{
				CurIdx = i;
				break;
			}
		}
		Selected = Opts[(CurIdx + 1) % Opts.Num()];
	};

	if (LastGenerationMode == 2)
	{
		AdvanceOption(FormPresetOptions, SelectedFormPreset);
		return OnCompileFormRecipeClicked();
	}
	if (LastGenerationMode == 1 || bMasterplanScope)
	{
		AdvanceOption(LayoutOptions, SelectedLayout);
		return OnGenerateClicked(true);
	}
	AdvanceOption(TypologyOptions, SelectedTypology);
	return OnGenerateClicked(false);
}

FReply SPartiArchitectPanel::OnUndoLocalClicked()
{
	APartiBuildingActor* Actor = FindOrSpawnPartiActor();
	if (!Actor)
	{
		StatusText = bUseChinese ? TEXT("当前关卡没有可撤销的 Parti 建筑。") : TEXT("No active Parti actor to undo.");
		return FReply::Handled();
	}
	if (Actor->UndoLastGeneration())
	{
		SessionVersion = FMath::Max(1, SessionVersion - 1);
		StatusText = bUseChinese
			? FString::Printf(TEXT("已撤销并恢复上一版三维建筑：%s"), *Actor->LastStatusMessage)
			: Actor->LastStatusMessage;
	}
	else
	{
		StatusText = bUseChinese ? TEXT("没有更多可撤销的历史步骤（至少先生成两次）。") : TEXT("No earlier Parti scene in undo history.");
	}
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnOpenSvgPlanClicked()
{
	const FString Prog = SelectedProgram.IsValid() ? *SelectedProgram : TEXT("house");
	const FString Typ = SelectedTypology.IsValid() ? *SelectedTypology : TEXT("u_courtyard");
	const FString Style = SelectedStyle.IsValid() ? *SelectedStyle : TEXT("neo_chinese");
	const FString Url = FString::Printf(
		TEXT("%s/v1/plan.svg?example=%s&typology=%s&style_id=%s&seed=%d"),
		*BackendUrl, *Prog, *Typ, *Style, CurrentSeed);
	FPlatformProcess::LaunchURL(*Url, nullptr, nullptr);
	StatusText = bUseChinese
		? FString::Printf(TEXT("已在浏览器打开 2D 建筑平面图：%s"), *Url)
		: FString::Printf(TEXT("Opened 2D Architectural Plan SVG: %s"), *Url);
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnRollbackClicked()
{
	APartiBuildingActor* Actor = FindOrSpawnPartiActor();
	if (!Actor)
	{
		StatusText = bUseChinese ? TEXT("当前关卡没有可回退的 Parti 建筑。") : TEXT("No active Parti actor to roll back.");
		return FReply::Handled();
	}
	StatusText = bUseChinese ? TEXT("正在将当前会话回退至 v1...") : TEXT("Rolling back session 'ue_editor' to v1...");
	TWeakObjectPtr<APartiBuildingActor> WeakActor(Actor);
	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	FPartiBackendClient::RequestRollback(
		BackendUrl, TEXT("ue_editor"), 1,
		FOnPartiSceneReceived::CreateLambda([WeakActor, WeakSelf](bool bOk, const FPartiHybridScene& Scene, const FString& Err)
		{
			if (TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin())
			{
				if (!bOk)
				{
					Self->StatusText = FString::Printf(TEXT("Rollback failed: %s"), *Err);
					return;
				}
				if (APartiBuildingActor* A = WeakActor.Get())
				{
					A->ApplyHybridScene(Scene);
					Self->SessionVersion = 1;
					Self->StatusText = FString::Printf(TEXT("Rolled back to v1 -> %s"), *A->LastStatusMessage);
				}
			}
		}));
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnSaveSessionClicked()
{
	// Increment 220: export first, then let the architect
	// choose where the document lives. A failed export or a
	// cancelled dialog writes nothing and says so by name.
	StatusText = bUseChinese
		? TEXT("正在导出当前会话状态…")
		: TEXT("Exporting current session state...");
	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	const bool bZh = bUseChinese;
	FPartiBackendClient::RequestSessionExport(
		BackendUrl, TEXT("ue_editor"),
		FOnPartiSessionStateReceived::CreateLambda(
			[WeakSelf, bZh](bool bOk, const FString& StateJson, const FString& Message)
			{
				TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin();
				if (!Self) return;
				if (!bOk)
				{
					Self->StatusText = Message;
					return;
				}
				IDesktopPlatform* Desktop = FDesktopPlatformModule::Get();
				if (!Desktop)
				{
					Self->StatusText = bZh
						? TEXT("会话已导出但文件对话框不可用，未保存任何文件。")
						: TEXT("Session exported but no file dialog available; nothing saved.");
					return;
				}
				TArray<FString> OutFiles;
				const bool bChosen = Desktop->SaveFileDialog(
					nullptr,
					bZh ? TEXT("保存 Parti 会话状态") : TEXT("Save Parti Session State"),
					FPaths::ProjectSavedDir(),
					TEXT("parti-session-ue_editor.json"),
					TEXT("Parti session state (*.json)|*.json"),
					EFileDialogFlags::None, OutFiles);
				if (!bChosen || OutFiles.IsEmpty())
				{
					Self->StatusText = bZh
						? TEXT("已取消保存会话，未写入任何文件。")
						: TEXT("Session save cancelled; nothing written.");
					return;
				}
				if (!FFileHelper::SaveStringToFile(StateJson, *OutFiles[0],
						FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
				{
					Self->StatusText = FString::Printf(
						TEXT("Session save failed: could not write %s"), *OutFiles[0]);
					return;
				}
				Self->StatusText = FString::Printf(
					TEXT("Session 'ue_editor' saved to %s (locks/snapshots/design log; no credentials in the document)."),
					*OutFiles[0]);
			}));
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnRestoreSessionClicked()
{
	// Increment 220: second click after a named 409 is the
	// explicit confirmation to replace the live session;
	// the first attempt always sends replace_existing=false.
	if (bRestoreReplaceArmed && !PendingRestoreStateJson.IsEmpty())
	{
		const FString ArmedState = PendingRestoreStateJson;
		PendingRestoreStateJson.Empty();
		bRestoreReplaceArmed = false;
		StatusText = bUseChinese
			? TEXT("正在显式替换当前活会话…")
			: TEXT("Replacing live session explicitly...");
		TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
		FPartiBackendClient::RequestSessionRestore(
			BackendUrl, ArmedState, /*bReplaceExisting=*/true,
			FOnPartiSessionRestoreReceived::CreateLambda(
				[WeakSelf](bool bOk, bool /*bConflict*/, int32 RestoredVersion, const FString& Message)
				{
					if (TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin())
					{
						Self->StatusText = Message;
						if (bOk && RestoredVersion > 0) Self->SessionVersion = RestoredVersion;
					}
				}));
		return FReply::Handled();
	}
	IDesktopPlatform* Desktop = FDesktopPlatformModule::Get();
	if (!Desktop)
	{
		StatusText = bUseChinese
			? TEXT("文件对话框不可用，未恢复任何会话。")
			: TEXT("No file dialog available; nothing restored.");
		return FReply::Handled();
	}
	TArray<FString> OutFiles;
	const bool bChosen = Desktop->OpenFileDialog(
		nullptr,
		bUseChinese ? TEXT("恢复 Parti 会话状态") : TEXT("Restore Parti Session State"),
		FPaths::ProjectSavedDir(), TEXT(""),
		TEXT("Parti session state (*.json)|*.json"),
		EFileDialogFlags::None, OutFiles);
	if (!bChosen || OutFiles.IsEmpty())
	{
		StatusText = bUseChinese
			? TEXT("已取消恢复会话，当前活会话未动。")
			: TEXT("Session restore cancelled; live session untouched.");
		return FReply::Handled();
	}
	FString StateJson;
	if (!FFileHelper::LoadFileToString(StateJson, *OutFiles[0]))
	{
		StatusText = FString::Printf(
			TEXT("Session restore failed: could not read %s"), *OutFiles[0]);
		return FReply::Handled();
	}
	StatusText = bUseChinese
		? TEXT("正在恢复会话状态（不覆盖活会话）…")
		: TEXT("Restoring session state (live session not overwritten)...");
	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	const bool bZh = bUseChinese;
	FPartiBackendClient::RequestSessionRestore(
		BackendUrl, StateJson, /*bReplaceExisting=*/false,
		FOnPartiSessionRestoreReceived::CreateLambda(
			[WeakSelf, StateJson, bZh](bool bOk, bool bConflict, int32 RestoredVersion, const FString& Message)
			{
				TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin();
				if (!Self) return;
				if (bConflict)
				{
					// Park verbatim; only a second explicit
					// click replaces the live session.
					Self->PendingRestoreStateJson = StateJson;
					Self->bRestoreReplaceArmed = true;
					Self->StatusText = Message + (bZh
						? TEXT(" 再次点击「恢复会话」将显式替换当前活会话。")
						: TEXT(" Click Restore Session again to explicitly replace the live session."));
					return;
				}
				Self->PendingRestoreStateJson.Empty();
				Self->bRestoreReplaceArmed = false;
				Self->StatusText = Message;
				if (bOk && RestoredVersion > 0) Self->SessionVersion = RestoredVersion;
			}));
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnApplyLlmSettingsClicked(bool bClear)
{
	const FString Prov = SelectedLlmProvider.IsValid() ? *SelectedLlmProvider : TEXT("auto");
	if (bClear)
	{
		LlmApiKey.Empty();
		bLlmActive = false;
	}
	StatusText = bClear
		? (bUseChinese ? TEXT("正在清除 LLM API Key...") : TEXT("Clearing LLM API Key..."))
		: (bUseChinese ? TEXT("正在保存 LLM 配置到本地后端内存...") : TEXT("Applying BYOK LLM settings to local backend..."));
	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	const FString SavedBackendUrl = BackendUrl;
	const bool bZh = bUseChinese;
	const bool bHasKey = !LlmApiKey.IsEmpty();
	const FString UrlToSend = (bCustomBaseUrlMode || Prov == TEXT("openai_compatible") || Prov == TEXT("ollama")) ? LlmBaseUrl : FString();
	FPartiLlmSettingsClient::RequestConfigureLlm(
		SavedBackendUrl, Prov, UrlToSend, LlmModel, LlmApiKey, bClear, bZh,
		FOnPartiTextReceived::CreateLambda([WeakSelf, bClear, bHasKey, SavedBackendUrl, bZh](bool bOk, const FString& Msg)
		{
			if (TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin())
			{
				Self->StatusText = Msg;
				if (bOk && !bClear && bHasKey)
				{
					Self->bLlmActive = true;
					// Auto-discover live available models from provider
					FPartiLlmSettingsClient::RequestListLlmModels(
						SavedBackendUrl, bZh,
						FOnPartiModelsReceived::CreateLambda([WeakSelf](bool bListOk, const TArray<FString>& LiveModels, const FString& ListMsg)
						{
							if (TSharedPtr<SPartiArchitectPanel> S2 = WeakSelf.Pin())
							{
								if (bListOk && LiveModels.Num() > 0)
								{
									S2->ApplyLiveModelList(LiveModels);
									S2->StatusText += TEXT(" | ") + ListMsg;
								}
							}
						}));
				}
			}
		}));
	return FReply::Handled();
}

void SPartiArchitectPanel::ApplyLiveModelList(const TArray<FString>& LiveModels)
{
	if (LiveModels.Num() == 0)
	{
		return;
	}
	LlmModelOptions.Reset();
	bCustomModelMode = false;
	TSharedPtr<FString> Preserved;
	for (const FString& M : LiveModels)
	{
		TSharedPtr<FString> Entry = MakeShared<FString>(M);
		if (M == LlmModel)
		{
			Preserved = Entry;
		}
		LlmModelOptions.Add(Entry);
	}
	LlmModelOptions.Add(MakeShared<FString>(TEXT("custom")));
	if (Preserved.IsValid())
	{
		SelectedLlmModel = Preserved;
	}
	else
	{
		SelectedLlmModel = LlmModelOptions[0];
		LlmModel = *SelectedLlmModel;
	}
	if (LlmModelCombo.IsValid())
	{
		LlmModelCombo->RefreshOptions();
		LlmModelCombo->SetSelectedItem(SelectedLlmModel);
	}
}

FReply SPartiArchitectPanel::OnFetchLiveModelsClicked()
{
	const FString Prov = SelectedLlmProvider.IsValid() ? *SelectedLlmProvider : TEXT("auto");
	const FString UrlToSend = (bCustomBaseUrlMode || Prov == TEXT("openai_compatible") || Prov == TEXT("ollama")) ? LlmBaseUrl : FString();
	StatusText = bUseChinese
		? TEXT("正在从供应商接口自动识别当前 API Key 可用的模型列表...")
		: TEXT("Fetching live available models from provider /models endpoint...");
	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	const FString SavedBackendUrl = BackendUrl;
	const bool bZh = bUseChinese;

	auto DoFetch = [WeakSelf, SavedBackendUrl, bZh]()
	{
		FPartiLlmSettingsClient::RequestListLlmModels(
			SavedBackendUrl, bZh,
			FOnPartiModelsReceived::CreateLambda([WeakSelf](bool bOk, const TArray<FString>& LiveModels, const FString& Msg)
			{
				if (TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin())
				{
					if (bOk && LiveModels.Num() > 0)
					{
						Self->ApplyLiveModelList(LiveModels);
					}
					Self->StatusText = Msg;
				}
			}));
	};

	if (!LlmApiKey.IsEmpty())
	{
		FPartiLlmSettingsClient::RequestConfigureLlm(
			SavedBackendUrl, Prov, UrlToSend, LlmModel, LlmApiKey, false, bZh,
			FOnPartiTextReceived::CreateLambda([WeakSelf, DoFetch](bool bApplied, const FString& ApplyMsg)
			{
				TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin();
				if (!Self) return;
				if (!bApplied)
				{
					Self->StatusText = ApplyMsg;
					return;
				}
				DoFetch();
			}));
	}
	else
	{
		DoFetch();
	}
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnTestLlmConnectionClicked()
{
	const FString Prov = SelectedLlmProvider.IsValid() ? *SelectedLlmProvider : TEXT("auto");
	const FString UrlToSend = (bCustomBaseUrlMode || Prov == TEXT("openai_compatible") || Prov == TEXT("ollama")) ? LlmBaseUrl : FString();
	StatusText = bUseChinese
		? TEXT("正在应用当前配置并向上游大模型发起真实连通性测试（最多等待 15 秒）...")
		: TEXT("Applying current settings and sending live probe to LLM provider (up to 15s)...");
	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	const FString SavedBackendUrl = BackendUrl;
	const bool bZh = bUseChinese;

	if (!LlmApiKey.IsEmpty())
	{
		FPartiLlmSettingsClient::RequestConfigureLlm(
			SavedBackendUrl, Prov, UrlToSend, LlmModel, LlmApiKey, false, bZh,
			FOnPartiTextReceived::CreateLambda([WeakSelf, SavedBackendUrl, bZh](bool bApplied, const FString& ApplyMsg)
			{
				TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin();
				if (!Self) return;
				if (!bApplied)
				{
					Self->StatusText = ApplyMsg;
					return;
				}
				FPartiLlmSettingsClient::RequestTestLlm(
					SavedBackendUrl, bZh,
					FOnPartiTextReceived::CreateLambda([WeakSelf](bool bOk, const FString& Msg)
					{
						if (TSharedPtr<SPartiArchitectPanel> S2 = WeakSelf.Pin())
						{
							S2->bLlmActive = bOk;
							S2->StatusText = Msg;
						}
					}));
			}));
	}
	else
	{
		FPartiLlmSettingsClient::RequestTestLlm(
			SavedBackendUrl, bZh,
			FOnPartiTextReceived::CreateLambda([WeakSelf](bool bOk, const FString& Msg)
			{
				if (TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin())
				{
					Self->bLlmActive = bOk;
					Self->StatusText = Msg;
				}
			}));
	}
	return FReply::Handled();
}

FString SPartiArchitectPanel::DetectProviderFromApiKey(const FString& Key) const
{
	if (Key.StartsWith(TEXT("AIza"))) return TEXT("gemini");
	if (Key.StartsWith(TEXT("sk-ant-"))) return TEXT("anthropic");
	if (Key.StartsWith(TEXT("sk-or-v1-"))) return TEXT("openrouter");
	if (Key.StartsWith(TEXT("sk-proj-"))) return TEXT("openai");
	if (Key.StartsWith(TEXT("sk-")) && Key.Len() == 35)
	{
		bool bAllHex = true;
		for (int32 i = 3; i < Key.Len(); ++i)
		{
			if (!FChar::IsHexDigit(Key[i]))
			{
				bAllHex = false;
				break;
			}
		}
		if (bAllHex) return TEXT("deepseek");
	}
	if (Key.StartsWith(TEXT("sk-")) && Key.Len() > 35) return TEXT("openai");
	return FString();
}

void SPartiArchitectPanel::SelectProviderByName(const FString& ProviderName)
{
	if (SelectedLlmProvider.IsValid() && *SelectedLlmProvider == ProviderName)
	{
		return;
	}
	for (const TSharedPtr<FString>& Opt : LlmProviderOptions)
	{
		if (Opt.IsValid() && *Opt == ProviderName)
		{
			SelectedLlmProvider = Opt;
			if (LlmProviderCombo.IsValid())
			{
				LlmProviderCombo->SetSelectedItem(Opt);
			}
			RefreshModelsForProvider(ProviderName);
			return;
		}
	}
}

void SPartiArchitectPanel::SelectBaseUrlForProvider(const FString& ProviderName)
{
	if (ProviderName == TEXT("openai_compatible"))
	{
		bCustomBaseUrlMode = true;
		for (const TSharedPtr<FString>& Opt : LlmBaseUrlOptions)
		{
			if (Opt.IsValid() && *Opt == TEXT("custom"))
			{
				SelectedLlmBaseUrlOption = Opt;
				if (LlmBaseUrlCombo.IsValid()) LlmBaseUrlCombo->SetSelectedItem(Opt);
				break;
			}
		}
		return;
	}
	bCustomBaseUrlMode = false;
	for (const TSharedPtr<FString>& Opt : LlmBaseUrlOptions)
	{
		if (Opt.IsValid() && *Opt == LlmBaseUrl)
		{
			SelectedLlmBaseUrlOption = Opt;
			if (LlmBaseUrlCombo.IsValid()) LlmBaseUrlCombo->SetSelectedItem(Opt);
			return;
		}
	}
}

void SPartiArchitectPanel::RefreshModelsForProvider(const FString& ProviderName)
{
	LlmModelOptions.Reset();
	bCustomModelMode = false;
	if (ProviderName == TEXT("gemini"))
	{
		LlmBaseUrl = TEXT("https://generativelanguage.googleapis.com/v1beta/openai");
		for (const TCHAR* M : { TEXT("gemini-3.5-flash-lite"), TEXT("gemini-3.5-flash"), TEXT("gemini-2.5-flash"), TEXT("gemini-2.5-pro") })
			LlmModelOptions.Add(MakeShared<FString>(M));
	}
	else if (ProviderName == TEXT("anthropic"))
	{
		LlmBaseUrl = TEXT("https://api.anthropic.com/v1");
		for (const TCHAR* M : { TEXT("claude-sonnet-4-20250514"), TEXT("claude-3-7-sonnet-latest") })
			LlmModelOptions.Add(MakeShared<FString>(M));
	}
	else if (ProviderName == TEXT("deepseek"))
	{
		LlmBaseUrl = TEXT("https://api.deepseek.com/v1");
		for (const TCHAR* M : { TEXT("deepseek-chat"), TEXT("deepseek-reasoner") })
			LlmModelOptions.Add(MakeShared<FString>(M));
	}
	else if (ProviderName == TEXT("qwen"))
	{
		LlmBaseUrl = TEXT("https://dashscope.aliyuncs.com/compatible-mode/v1");
		for (const TCHAR* M : { TEXT("qwen-plus"), TEXT("qwen-max") })
			LlmModelOptions.Add(MakeShared<FString>(M));
	}
	else if (ProviderName == TEXT("openrouter"))
	{
		LlmBaseUrl = TEXT("https://openrouter.ai/api/v1");
		for (const TCHAR* M : { TEXT("openai/gpt-4o-mini"), TEXT("anthropic/claude-sonnet-4"), TEXT("google/gemini-2.5-flash") })
			LlmModelOptions.Add(MakeShared<FString>(M));
	}
	else if (ProviderName == TEXT("ollama"))
	{
		LlmBaseUrl = TEXT("http://127.0.0.1:11434/v1");
		for (const TCHAR* M : { TEXT("qwen2.5:14b"), TEXT("llama3.1") })
			LlmModelOptions.Add(MakeShared<FString>(M));
	}
	else
	{
		LlmBaseUrl = (ProviderName == TEXT("auto")) ? FString() : TEXT("https://api.openai.com/v1");
		for (const TCHAR* M : { TEXT("gpt-4o-mini"), TEXT("gpt-4o"), TEXT("deepseek-chat"), TEXT("gemini-3.5-flash-lite") })
			LlmModelOptions.Add(MakeShared<FString>(M));
	}
	LlmModelOptions.Add(MakeShared<FString>(TEXT("custom")));

	SelectBaseUrlForProvider(ProviderName);

	if (LlmModelOptions.Num() > 0)
	{
		SelectedLlmModel = LlmModelOptions[0];
		LlmModel = *SelectedLlmModel;
	}
	if (LlmModelCombo.IsValid())
	{
		LlmModelCombo->RefreshOptions();
		LlmModelCombo->SetSelectedItem(SelectedLlmModel);
	}
}

FReply SPartiArchitectPanel::OnBakeNaniteClicked()
{
	APartiBuildingActor* Actor = FindOrSpawnPartiActor();
	if (!Actor || !Actor->ShellMeshComponent || !Actor->ShellMeshComponent->GetDynamicMesh())
	{
		StatusText = bUseChinese ? TEXT("未找到可烘焙的 Parti 预览网格。") : TEXT("No generated Parti preview mesh found to bake.");
		return FReply::Handled();
	}

	const FScopedTransaction Transaction(LOCTEXT("PartiBakeNaniteTx", "Parti Bake Native Nanite StaticMesh"));
	FGeometryScriptCreateNewStaticMeshAssetOptions Opts;
	Opts.bEnableNanite = true;
	Opts.bEnableCollision = true;
	Opts.bEnableRecomputeNormals = false;
	Opts.bEnableRecomputeTangents = true;

	const FString Timestamp = FDateTime::Now().ToString(TEXT("%Y%m%d_%H%M%S"));
	const FString AssetPath = FString::Printf(TEXT("/Game/PartiGenerated/SM_Parti_%s"), *Timestamp);

	EGeometryScriptOutcomePins Outcome = EGeometryScriptOutcomePins::Failure;
	UStaticMesh* BakedMesh = UGeometryScriptLibrary_CreateNewAssetFunctions::CreateNewStaticMeshAssetFromMesh(
		Actor->ShellMeshComponent->GetDynamicMesh(),
		AssetPath,
		Opts,
		Outcome);

	if (Outcome != EGeometryScriptOutcomePins::Success || !BakedMesh)
	{
		StatusText = FString::Printf(TEXT("Bake failed for %s (check Output Log)."), *AssetPath);
		return FReply::Handled();
	}

	int32 BakedISMCount = 0;
	if (UWorld* World = Actor->GetWorld())
	{
		AStaticMeshActor* BakedActor = World->SpawnActor<AStaticMeshActor>(
			AStaticMeshActor::StaticClass(), Actor->GetActorLocation(), Actor->GetActorRotation());
		if (BakedActor && BakedActor->GetStaticMeshComponent())
		{
			UStaticMeshComponent* BakedSMC = BakedActor->GetStaticMeshComponent();
			BakedSMC->SetStaticMesh(BakedMesh);
			const int32 NumMats = Actor->ShellMeshComponent->GetNumMaterials();
			for (int32 SlotIdx = 0; SlotIdx < NumMats; ++SlotIdx)
			{
				if (UMaterialInterface* Mat = Actor->ShellMeshComponent->GetMaterial(SlotIdx))
				{
					BakedSMC->SetMaterial(SlotIdx, Mat);
				}
			}

			for (UInstancedStaticMeshComponent* SrcISM : Actor->KitISMComponents)
			{
				if (!SrcISM || !SrcISM->GetStaticMesh() || SrcISM->GetInstanceCount() == 0)
				{
					continue;
				}
				UInstancedStaticMeshComponent* NativeISM = NewObject<UInstancedStaticMeshComponent>(
					BakedActor, *FString::Printf(TEXT("BakedISM_%d"), BakedISMCount));
				NativeISM->SetupAttachment(BakedActor->GetRootComponent());
				NativeISM->SetStaticMesh(SrcISM->GetStaticMesh());
				NativeISM->SetMobility(EComponentMobility::Static);
				if (UMaterialInterface* Mat0 = SrcISM->GetMaterial(0))
				{
					NativeISM->SetMaterial(0, Mat0);
				}
				for (int32 InstIdx = 0; InstIdx < SrcISM->GetInstanceCount(); ++InstIdx)
				{
					FTransform InstXf;
					if (SrcISM->GetInstanceTransform(InstIdx, InstXf, false))
					{
						NativeISM->AddInstance(InstXf, false);
					}
				}
				BakedActor->AddInstanceComponent(NativeISM);
				NativeISM->RegisterComponent();
				++BakedISMCount;
			}

			BakedActor->SetActorLabel(FString::Printf(TEXT("PartiBaked_%s"), *Timestamp));
		}
	}

	StatusText = bUseChinese
		? FString::Printf(TEXT("已烘焙原生 Nanite 静态网格 (%s) + %d 组原生 ISM（零插件依赖，卸载 Parti 后仍正常渲染）。"), *AssetPath, BakedISMCount)
		: FString::Printf(TEXT("Baked native Nanite StaticMesh (%s) + %d native ISM groups (zero plugin dependency)."), *AssetPath, BakedISMCount);
	return FReply::Handled();
}

#undef LOCTEXT_NAMESPACE

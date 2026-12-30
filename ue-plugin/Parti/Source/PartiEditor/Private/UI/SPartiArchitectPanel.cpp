#include "UI/SPartiArchitectPanel.h"
#include "Actors/PartiBuildingActor.h"
#include "Actors/PartiSiteBoundaryActor.h"
#include "Capture/PartiViewportCapturer.h"
#include "Data/PartiExternalAssetMappingText.h"
#include "Data/PartiTerrainSampler.h"
#include "Network/PartiBackendClient.h"
#include "Network/PartiLlmSettingsClient.h"

#include "CollisionQueryParams.h"
#include "Components/DynamicMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "Editor.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GeometryScript/CreateNewAssetUtilityFunctions.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformProcess.h"
#include "LevelEditorViewport.h"
#include "Misc/Guid.h"
#include "ScopedTransaction.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "Styling/AppStyle.h"
#include "UDynamicMesh.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Input/SMultiLineEditableTextBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SExpandableArea.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

#define LOCTEXT_NAMESPACE "PartiArchitectPanel"

FText SPartiArchitectPanel::L(const TCHAR* En, const TCHAR* Zh) const
{
	return FText::FromString(bUseChinese ? Zh : En);
}

void SPartiArchitectPanel::Tick(const FGeometry& AllottedGeometry,
	const double InCurrentTime, const float InDeltaTime)
{
	SCompoundWidget::Tick(AllottedGeometry, InCurrentTime, InDeltaTime);
	// Increment 119: design-from-brief is async on the actor;
	// mirror its final status (compile receipt + deliberation
	// chain, or the named error) into the panel status box
	// once, instead of leaving "designing..." up forever.
	if (!bAwaitingDesignStatus)
	{
		return;
	}
	APartiBuildingActor* Actor = DesignStatusActor.Get();
	if (!Actor)
	{
		bAwaitingDesignStatus = false;
		return;
	}
	const FString& Msg = Actor->LastStatusMessage;
	if (Msg.StartsWith(TEXT("Compiled")) || Msg.StartsWith(TEXT("Error:")))
	{
		StatusText = Msg;
		bAwaitingDesignStatus = false;
	}
}

FReply SPartiArchitectPanel::OnToggleLanguageClicked()
{
	bUseChinese = !bUseChinese;
	StatusText = bUseChinese
		? TEXT("已切换为中文界面。")
		: TEXT("Switched UI language to English.");
	return FReply::Handled();
}

void SPartiArchitectPanel::Construct(const FArguments& /*InArgs*/)
{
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

	auto MakeCombo = [](const TArray<TSharedPtr<FString>>& Options, TSharedPtr<FString>& SelectedRef,
		TSharedPtr<SComboBox<TSharedPtr<FString>>>& ComboRef)
	{
		return SAssignNew(ComboRef, SComboBox<TSharedPtr<FString>>)
			.OptionsSource(&Options)
			.InitiallySelectedItem(SelectedRef)
			.OnGenerateWidget_Lambda([](TSharedPtr<FString> Item)
			{
				return SNew(STextBlock).Text(FText::FromString(*Item));
			})
			.OnSelectionChanged_Lambda([&SelectedRef](TSharedPtr<FString> NewVal, ESelectInfo::Type)
			{
				if (NewVal.IsValid()) SelectedRef = NewVal;
			})
			[
				SNew(STextBlock).Text_Lambda([&SelectedRef]()
				{
					return SelectedRef.IsValid() ? FText::FromString(*SelectedRef) : FText::GetEmpty();
				})
			];
	};

	auto MakeSection = [this](const TCHAR* TitleEn, const TCHAR* TitleZh, TSharedRef<SWidget> Inner)
	{
		return SNew(SBorder)
			.BorderImage(FAppStyle::GetBrush("ToolPanel.GroupBorder"))
			.Padding(FMargin(10.0f, 8.0f))
			[
				SNew(SVerticalBox)
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
				[
					SNew(STextBlock)
					.Text_Lambda([this, TitleEn, TitleZh]() { return L(TitleEn, TitleZh); })
					.Font(FCoreStyle::GetDefaultFontStyle("Bold", 10))
				]
				+ SVerticalBox::Slot().AutoHeight()
				[
					Inner
				]
			];
	};

	ChildSlot
	[
		SNew(SScrollBox)
		+ SScrollBox::Slot()
		[
			SNew(SBorder)
			.Padding(12.0f)
			[
				SNew(SVerticalBox)

				// ---------------- Header + Language Switch ----------------
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
				[
					SNew(SHorizontalBox)
					+ SHorizontalBox::Slot().FillWidth(1.0f).VAlign(VAlign_Center)
					[
						SNew(STextBlock)
						.Text_Lambda([this]() { return L(TEXT("Parti Architect Studio — AI Architecture (v2)"), TEXT("Parti 建筑设计工作室 — AI 建筑引擎 (v2)")); })
						.Font(FCoreStyle::GetDefaultFontStyle("Bold", 14))
					]
					+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)
					[
						SNew(SButton)
						.OnClicked_Raw(this, &SPartiArchitectPanel::OnToggleLanguageClicked)
						[
							SNew(STextBlock)
							.Text_Lambda([this]() { return FText::FromString(bUseChinese ? TEXT("EN / 英文") : TEXT("中文 / ZH")); })
						]
					]
				]

				// ---------------- Backend Connection Bar ----------------
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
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
					+ SHorizontalBox::Slot().AutoWidth().Padding(4, 0, 0, 0)
					[
						SNew(SButton)
						.OnClicked_Raw(this, &SPartiArchitectPanel::OnCheckBackendClicked)
						[
							SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Check"), TEXT("检查连接")); })
						]
					]
					+ SHorizontalBox::Slot().AutoWidth().Padding(4, 0, 0, 0)
					[
						SNew(SButton)
						.OnClicked_Raw(this, &SPartiArchitectPanel::OnStartBackendClicked)
						[
							SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Start Backend"), TEXT("启动后端")); })
						]
					]
				]

				// ---------------- Section 1: 3D Placement & Site Boundary ----------------
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
				[
					MakeSection(
						TEXT("1. 3D Viewport Placement & Site Boundary"),
						TEXT("1. 3D 视口选址定位与用地红线"),
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight()
						[
							SNew(SHorizontalBox)
							+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
							[
								SNew(SButton)
								.HAlign(HAlign_Center)
								.OnClicked_Raw(this, &SPartiArchitectPanel::OnPlaceAnchorAtViewportClicked)
								[
									SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Place Anchor at Viewport"), TEXT("在视口中心放置生成锚点")); })
								]
							]
							+ SHorizontalBox::Slot().FillWidth(1.0f)
							[
								SNew(SButton)
								.HAlign(HAlign_Center)
								.OnClicked_Raw(this, &SPartiArchitectPanel::OnSpawnOrSolveSitePolygonClicked)
								[
									SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Draw / Solve Site Polygon"), TEXT("绘制 / 求解用地红线")); })
								]
							]
						]
					)
				]

				// ---------------- Section 2: AI Brief & Generation ----------------
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
				[
					MakeSection(
						TEXT("2. AI Brief & Massing Generation"),
						TEXT("2. AI 设计任务书与建筑生成"),
						SNew(SVerticalBox)

						+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 6)
						[
							SNew(SHorizontalBox)
							+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
							[
								SNew(SEditableTextBox)
								.Text(FText::FromString(DesignPrompt))
								.HintText_Lambda([this]() { return L(TEXT("Describe site, floors, style, courtyard (ZH/EN)..."), TEXT("输入自然语言建筑需求（如：24x20米南向新中式两层合院）...")); })
								.OnTextChanged_Lambda([this](const FText& NewText)
								{
									DesignPrompt = NewText.ToString();
								})
							]
							+ SHorizontalBox::Slot().AutoWidth()
							[
								SNew(SButton)
								.OnClicked_Raw(this, &SPartiArchitectPanel::OnDesignFromPromptClicked)
								[
									SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Design from Brief"), TEXT("AI 按描述设计")); })
								]
							]
						]

						+ SVerticalBox::Slot().AutoHeight().Padding(0, 3)
						[
							SNew(SHorizontalBox)
							+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 6, 0)
							[ SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Style:"), TEXT("风格:")); }) ]
							+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 8, 0)[ MakeCombo(StyleOptions, SelectedStyle, StyleCombo) ]
							+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 6, 0)
							[ SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Program:"), TEXT("功能:")); }) ]
							+ SHorizontalBox::Slot().FillWidth(0.75f)[ MakeCombo(ProgramOptions, SelectedProgram, ProgramCombo) ]
						]

						+ SVerticalBox::Slot().AutoHeight().Padding(0, 3)
						[
							SNew(SHorizontalBox)
							+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 6, 0)
							[ SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Typology:"), TEXT("体块类型:")); }) ]
							+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 8, 0)[ MakeCombo(TypologyOptions, SelectedTypology, TypologyCombo) ]
							+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 6, 0)
							[ SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Masterplan:"), TEXT("总图布局:")); }) ]
							+ SHorizontalBox::Slot().FillWidth(1.0f)[ MakeCombo(LayoutOptions, SelectedLayout, LayoutCombo) ]
						]

						+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 4)
						[
							SNew(SHorizontalBox)
							+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
							[
								SNew(SButton)
								.HAlign(HAlign_Center)
								.OnClicked_Lambda([this]() { return OnGenerateClicked(false); })
								[
									SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Generate Single Building"), TEXT("生成 / 重算单体建筑")); })
								]
							]
							+ SHorizontalBox::Slot().FillWidth(1.0f)
							[
								SNew(SButton)
								.HAlign(HAlign_Center)
								.OnClicked_Lambda([this]() { return OnGenerateClicked(true); })
								[
									SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Generate Complex (Masterplan)"), TEXT("生成建筑群总图")); })
								]
							]
						]

					+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 2)
					[
						SNew(STextBlock).Text_Lambda([this]() { return L(
							TEXT("External asset mapping (WP-9, optional; one 'semantic = /Game/...' per line; empty = kit starting parameters; applies to single/masterplan/form compile and design-from-brief):"),
							TEXT("外部资产映射（WP-9，可选；每行 'semantic = /Game/...'；留空用 kit 起始参数；适用于单体/总图/形体编译与 AI 按描述设计）：")); })
						.AutoWrapText(true)
					]
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
					[
						SNew(SBox).HeightOverride(72.0f)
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
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 2)
						[
							SNew(SHorizontalBox)
							+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 6, 0)
							[ SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Form Preset:"), TEXT("形体配方:")); }) ]
							+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)[ MakeCombo(FormPresetOptions, SelectedFormPreset, FormPresetCombo) ]
							+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 6, 0)
							[ SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Roof:"), TEXT("屋顶:")); }) ]
							+ SHorizontalBox::Slot().FillWidth(0.75f)[ MakeCombo(RoofFormOptions, SelectedRoofForm, RoofFormCombo) ]
						]

						+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 0)
						[
							SNew(SHorizontalBox)
							+ SHorizontalBox::Slot().FillWidth(1.2f).Padding(0, 0, 6, 0)
							[
								SNew(SButton)
								.HAlign(HAlign_Center)
								.OnClicked_Raw(this, &SPartiArchitectPanel::OnCompileFormRecipeClicked)
								[
									SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Compile Form Recipe (9 Roofs)"), TEXT("生成形体配方 (9种屋顶)")); })
								]
							]
							+ SHorizontalBox::Slot().FillWidth(0.75f).Padding(0, 0, 6, 0)
							[
								SNew(SButton)
								.HAlign(HAlign_Center)
								.OnClicked_Raw(this, &SPartiArchitectPanel::OnNextVariantClicked)
								[
									SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Next Seed"), TEXT("下一变体")); })
								]
							]
							+ SHorizontalBox::Slot().FillWidth(0.75f)
							[
								SNew(SButton)
								.HAlign(HAlign_Center)
								.OnClicked_Raw(this, &SPartiArchitectPanel::OnOpenSvgPlanClicked)
								[
									SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("2D Plan SVG"), TEXT("2D 平面图")); })
								]
							]
						]
					)
				]

				// ---------------- Section 3: Review, Locks & Cameras ----------------
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
				[
					MakeSection(
						TEXT("3. Design Locks, Comparison & 4-View Review"),
						TEXT("3. 设计锁定、多方案比选与四机位审查"),
						SNew(SVerticalBox)
						+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 4)
						[
							SNew(SHorizontalBox)
							+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
							[
								SNew(SButton)
								.HAlign(HAlign_Center)
								.OnClicked_Raw(this, &SPartiArchitectPanel::OnLockCurrentStyleClicked)
								[
									SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Lock Style"), TEXT("锁定当前风格")); })
								]
							]
							+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
							[
								SNew(SButton)
								.HAlign(HAlign_Center)
								.OnClicked_Raw(this, &SPartiArchitectPanel::OnLockCurrentTypologyClicked)
								[
									SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Lock Typology"), TEXT("锁定当前体块")); })
								]
							]
							+ SHorizontalBox::Slot().FillWidth(1.0f)
							[
								SNew(SButton)
								.HAlign(HAlign_Center)
								.OnClicked_Raw(this, &SPartiArchitectPanel::OnCompareCandidatesClicked)
								[
									SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Compare 3 Partis"), TEXT("比选 3 个方案")); })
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
								.OnClicked_Raw(this, &SPartiArchitectPanel::OnCycleCameraViewClicked)
								[
									SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Cycle 4-View Camera"), TEXT("切换四机位 (防遮挡)")); })
								]
							]
							+ SHorizontalBox::Slot().FillWidth(1.0f)
							[
								SNew(SButton)
								.HAlign(HAlign_Center)
								.OnClicked_Raw(this, &SPartiArchitectPanel::OnCaptureAndCritiqueClicked)
								[
									SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Capture & 5-Dim Critique"), TEXT("截屏并五维建筑审查")); })
								]
							]
						]
					// Increment 165: each click confirms and
					// applies exactly one stored critique
					// proposal; proposals never auto-apply.
					+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 0)
					[
						SNew(SButton)
							.HAlign(HAlign_Center)
							.OnClicked_Raw(this, &SPartiArchitectPanel::OnApplyCritiqueProposalClicked)
							[
								SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Confirm & Apply Next Critique Proposal"), TEXT("确认应用下一条审查提案")); })
							]
					]
					)
				]

				// ---------------- Section 4: Delivery & Rollback ----------------
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
				[
					MakeSection(
						TEXT("4. Nanite Delivery & Version Rollback"),
						TEXT("4. Nanite 资产烘焙交付与版本回退"),
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
						[
							SNew(SButton)
							.HAlign(HAlign_Center)
							.OnClicked_Raw(this, &SPartiArchitectPanel::OnBakeNaniteClicked)
							[
								SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Bake Native Nanite StaticMesh"), TEXT("烘焙为原生 Nanite 静态网格 (可卸插件)")); })
							]
						]
						+ SHorizontalBox::Slot().AutoWidth().Padding(0, 0, 6, 0)
						[
							SNew(SButton)
							.OnClicked_Raw(this, &SPartiArchitectPanel::OnUndoLocalClicked)
							[
								SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Undo Last"), TEXT("撤销上一步")); })
							]
						]
						+ SHorizontalBox::Slot().AutoWidth()
						[
							SNew(SButton)
							.OnClicked_Raw(this, &SPartiArchitectPanel::OnRollbackClicked)
							[
								SNew(STextBlock).Text_Lambda([this]() { return L(TEXT("Rollback v1"), TEXT("回退 v1")); })
							]
						]
					)
				]

				// ---------------- Live Status & Receipt Box ----------------
				+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 8)
				[
					SNew(SBorder)
					.BorderImage(FAppStyle::GetBrush("ToolPanel.DarkGroupBorder"))
					.Padding(FMargin(10.0f, 8.0f))
					[
						SNew(STextBlock)
						.AutoWrapText(true)
						.Text_Lambda([this]() { return FText::FromString(StatusText); })
					]
				]

				// ---------------- Section 5: BYOK LLM API Settings ----------------
				+ SVerticalBox::Slot().AutoHeight()
				[
					SNew(SExpandableArea)
					.InitiallyCollapsed(true)
					.HeaderContent()
					[
						SNew(STextBlock)
						.Text_Lambda([this]() { return L(TEXT("Settings — LLM API Key (BYOK, Local Memory Only)"), TEXT("设置 — LLM 大模型 API Key（自带密钥，仅存本地内存）")); })
						.Font(FCoreStyle::GetDefaultFontStyle("Bold", 10))
					]
					.BodyContent()
					[
						SNew(SVerticalBox)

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
							+ SHorizontalBox::Slot().FillWidth(1.0f)
							[
								SAssignNew(LlmModelCombo, SComboBox<TSharedPtr<FString>>)
								.OptionsSource(&LlmModelOptions)
								.InitiallySelectedItem(SelectedLlmModel)
								.OnGenerateWidget_Lambda([](TSharedPtr<FString> Item)
								{
									return SNew(STextBlock).Text(FText::FromString(*Item));
								})
								.OnSelectionChanged_Lambda([this](TSharedPtr<FString> NewVal, ESelectInfo::Type)
								{
									if (NewVal.IsValid())
									{
										SelectedLlmModel = NewVal;
										LlmModel = *NewVal;
									}
								})
								[
									SNew(STextBlock).Text_Lambda([this]()
									{
										return FText::FromString(LlmModel);
									})
								]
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

						+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 2)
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
		? FString::Printf(TEXT("已将 Parti 建筑锚点放置到视口焦点 (%.1f m, %.1f m, %.1f m)。可用 W/E 移动旋转，然后点击下方任意生成按钮。"),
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
			? TEXT("当前锚点还没有生成几何体，请先点击“生成单体建筑”或“生成形体配方”。")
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
	// Increment 119: Tick mirrors the actor status (receipt +
	// deliberation chain) into the panel when it lands.
	DesignStatusActor = Actor;
	bAwaitingDesignStatus = true;
	Actor->DesignFromPrompt(DesignPrompt, TEXT("ue_editor"));
	StatusText = bUseChinese
		? FString::Printf(TEXT("正在按描述规划建筑：“%s”"), *DesignPrompt)
		: FString::Printf(TEXT("Designing from brief: \"%s\""), *DesignPrompt);
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnCompareCandidatesClicked()
{
	const FString Prog = SelectedProgram.IsValid() ? *SelectedProgram : TEXT("house");
	StatusText = bUseChinese ? TEXT("正在对比 3 个建筑方案...") : TEXT("Comparing 3 architectural parti candidates...");
	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	FPartiBackendClient::RequestCandidatesSummary(
		BackendUrl, Prog, 0,
		FOnPartiTextReceived::CreateLambda([WeakSelf](bool, const FString& Summary)
		{
			if (TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin())
			{
				Self->StatusText = Summary;
			}
		}));
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnLockCurrentStyleClicked()
{
	const FString Style = SelectedStyle.IsValid() ? *SelectedStyle : TEXT("neo_chinese");
	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	FPartiBackendClient::RequestLockElement(
		BackendUrl, TEXT("ue_editor"), TEXT("style_id"), TEXT("style"), Style,
		FOnPartiTextReceived::CreateLambda([WeakSelf](bool, const FString& Msg)
		{
			if (TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin())
			{
				Self->StatusText = Msg;
			}
		}));
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnLockCurrentTypologyClicked()
{
	const FString Typ = SelectedTypology.IsValid() ? *SelectedTypology : TEXT("u_courtyard");
	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	FPartiBackendClient::RequestLockElement(
		BackendUrl, TEXT("ue_editor"), TEXT("typology"), TEXT("typology"), Typ,
		FOnPartiTextReceived::CreateLambda([WeakSelf](bool, const FString& Msg)
		{
			if (TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin())
			{
				Self->StatusText = Msg;
			}
		}));
	return FReply::Handled();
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
			}
		}));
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
		StatusText = bUseChinese
			? TEXT("已启动本地 Parti 后端（127.0.0.1:18765，本次启动随机 token 鉴权已启用），1 秒后点击“检查连接”。")
			: TEXT("Launched local Parti backend (127.0.0.1:18765, per-launch token auth on). Click 'Check' in 1s.");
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
	if (LastGenerationMode == 1)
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
					Self->StatusText = FString::Printf(TEXT("Rolled back to v1 -> %s"), *A->LastStatusMessage);
				}
			}
		}));
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnApplyLlmSettingsClicked(bool bClear)
{
	const FString Prov = SelectedLlmProvider.IsValid() ? *SelectedLlmProvider : TEXT("auto");
	if (bClear)
	{
		LlmApiKey.Empty();
	}
	StatusText = bClear
		? (bUseChinese ? TEXT("正在清除 LLM API Key...") : TEXT("Clearing LLM API Key..."))
		: (bUseChinese ? TEXT("正在保存 LLM 配置到本地后端内存...") : TEXT("Applying BYOK LLM settings to local backend..."));
	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	const FString UrlToSend = (Prov == TEXT("openai_compatible") || Prov == TEXT("ollama")) ? LlmBaseUrl : FString();
	FPartiLlmSettingsClient::RequestConfigureLlm(
		BackendUrl, Prov, UrlToSend, LlmModel, LlmApiKey, bClear, bUseChinese,
		FOnPartiTextReceived::CreateLambda([WeakSelf](bool, const FString& Msg)
		{
			if (TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin())
			{
				Self->StatusText = Msg;
			}
		}));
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

	// Auto-apply current UI fields first so users never test stale saved settings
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
					FOnPartiTextReceived::CreateLambda([WeakSelf](bool, const FString& Msg)
					{
						if (TSharedPtr<SPartiArchitectPanel> S2 = WeakSelf.Pin())
						{
							S2->StatusText = Msg;
						}
					}));
			}));
	}
	else
	{
		FPartiLlmSettingsClient::RequestTestLlm(
			SavedBackendUrl, bZh,
			FOnPartiTextReceived::CreateLambda([WeakSelf](bool, const FString& Msg)
			{
				if (TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin())
				{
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
	if (ProviderName == TEXT("gemini"))
	{
		LlmBaseUrl = TEXT("https://generativelanguage.googleapis.com/v1beta/openai");
		for (const TCHAR* M : { TEXT("gemini-2.5-flash"), TEXT("gemini-2.5-pro") })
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
		for (const TCHAR* M : { TEXT("gpt-4o-mini"), TEXT("gpt-4o"), TEXT("deepseek-chat"), TEXT("gemini-2.5-flash") })
			LlmModelOptions.Add(MakeShared<FString>(M));
	}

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

#include "UI/SPartiArchitectPanel.h"
#include "Actors/PartiBuildingActor.h"
#include "Actors/PartiSiteBoundaryActor.h"
#include "Capture/PartiViewportCapturer.h"
#include "Data/PartiTerrainSampler.h"
#include "Network/PartiBackendClient.h"
#include "Network/PartiLlmSettingsClient.h"

#include "Components/DynamicMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Editor.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GeometryScript/CreateNewAssetUtilityFunctions.h"
#include "DynamicMesh/DynamicMesh3.h"
#include "HAL/PlatformProcess.h"
#include "LevelEditorViewport.h"
#include "ScopedTransaction.h"
#include "UDynamicMesh.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SExpandableArea.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

#define LOCTEXT_NAMESPACE "PartiArchitectPanel"

void SPartiArchitectPanel::Construct(const FArguments& /*InArgs*/)
{
	for (const TCHAR* P : { TEXT("house"), TEXT("cafe"), TEXT("office"), TEXT("office2") })
		ProgramOptions.Add(MakeShared<FString>(P));
	for (const TCHAR* T : { TEXT("bar"), TEXT("l_wing"), TEXT("u_courtyard"), TEXT("o_courtyard"), TEXT("podium_tower"), TEXT("stepped_terrace") })
		TypologyOptions.Add(MakeShared<FString>(T));
	for (const TCHAR* S : { TEXT("neo_chinese"), TEXT("mediterranean_villa"), TEXT("kyoto_machiya"), TEXT("ando_concrete"), TEXT("classical"), TEXT("nordic_timber"), TEXT("high_tech"), TEXT("plain") })
		StyleOptions.Add(MakeShared<FString>(S));
	for (const TCHAR* L : { TEXT("courtyard_complex"), TEXT("subdivision"), TEXT("street_block"), TEXT("hillside_cluster"), TEXT("single_plot") })
		LayoutOptions.Add(MakeShared<FString>(L));
	for (const TCHAR* F : { TEXT("neo_chinese_courtyard_hall"), TEXT("cantilever_view_villa"), TEXT("twin_tower_skybridge") })
		FormPresetOptions.Add(MakeShared<FString>(F));
	for (const TCHAR* R : { TEXT("preset_default"), TEXT("flat"), TEXT("gable"), TEXT("hip"), TEXT("hip_gable"), TEXT("shed"), TEXT("pyramid"), TEXT("dome"), TEXT("barrel_vault"), TEXT("folded_plate") })
		RoofFormOptions.Add(MakeShared<FString>(R));
	for (const TCHAR* Prov : { TEXT("auto"), TEXT("gemini"), TEXT("openai"), TEXT("anthropic"), TEXT("deepseek"), TEXT("qwen"), TEXT("openrouter"), TEXT("ollama"), TEXT("openai_compatible") })
		LlmProviderOptions.Add(MakeShared<FString>(Prov));

	SelectedProgram = ProgramOptions[0];
	SelectedTypology = TypologyOptions[2]; // u_courtyard
	SelectedStyle = StyleOptions[0];       // neo_chinese
	SelectedLayout = LayoutOptions[0];     // courtyard_complex
	SelectedFormPreset = FormPresetOptions[0]; // neo_chinese_courtyard_hall
	SelectedRoofForm = RoofFormOptions[0];     // preset_default
	SelectedLlmProvider = LlmProviderOptions[0]; // auto
	RefreshModelsForProvider(TEXT("auto"));

	auto MakeCombo = [](const TArray<TSharedPtr<FString>>& Options, TSharedPtr<FString>& SelectedRef)
	{
		return SNew(SComboBox<TSharedPtr<FString>>)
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

	ChildSlot
	[
		SNew(SScrollBox)
		+ SScrollBox::Slot()
		[
		SNew(SBorder)
		.Padding(12.0f)
		[
			SNew(SVerticalBox)

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 0, 0, 10)
			[
				SNew(STextBlock)
				.Text(LOCTEXT("Header", "Parti Architect Studio — Hybrid AI Architecture (v2)"))
				.Font(FCoreStyle::GetDefaultFontStyle("Bold", 14))
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 4)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
				[ SNew(STextBlock).Text(LOCTEXT("BackendLbl", "Backend URL:")) ]
				+ SHorizontalBox::Slot().FillWidth(1.0f)
				[
					SNew(SEditableTextBox)
					.Text(FText::FromString(BackendUrl))
					.OnTextCommitted_Lambda([this](const FText& NewText, ETextCommit::Type)
					{
						BackendUrl = NewText.ToString();
					})
				]
				+ SHorizontalBox::Slot().AutoWidth().Padding(4, 0, 0, 0)
				[
					SNew(SButton)
					.Text(LOCTEXT("CheckBtn", "Check"))
					.OnClicked_Raw(this, &SPartiArchitectPanel::OnCheckBackendClicked)
				]
				+ SHorizontalBox::Slot().AutoWidth().Padding(4, 0, 0, 0)
				[
					SNew(SButton)
					.Text(LOCTEXT("StartSrvBtn", "Start Backend"))
					.OnClicked_Raw(this, &SPartiArchitectPanel::OnStartBackendClicked)
				]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 6)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
				[ SNew(STextBlock).Text(LOCTEXT("ProgramLbl", "Program:")) ]
				+ SHorizontalBox::Slot().FillWidth(1.0f)[ MakeCombo(ProgramOptions, SelectedProgram) ]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 6)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
				[ SNew(STextBlock).Text(LOCTEXT("TypologyLbl", "Massing Typology:")) ]
				+ SHorizontalBox::Slot().FillWidth(1.0f)[ MakeCombo(TypologyOptions, SelectedTypology) ]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 6)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
				[ SNew(STextBlock).Text(LOCTEXT("StyleLbl", "Global Style DNA:")) ]
				+ SHorizontalBox::Slot().FillWidth(1.0f)[ MakeCombo(StyleOptions, SelectedStyle) ]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 6)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
				[ SNew(STextBlock).Text(LOCTEXT("MasterplanLbl", "Masterplan Layout:")) ]
				+ SHorizontalBox::Slot().FillWidth(1.0f)[ MakeCombo(LayoutOptions, SelectedLayout) ]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 6)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
				[ SNew(STextBlock).Text(LOCTEXT("FormPresetLbl", "Form Recipe Preset:")) ]
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)[ MakeCombo(FormPresetOptions, SelectedFormPreset) ]
				+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 6, 0)
				[ SNew(STextBlock).Text(LOCTEXT("RoofFormLbl", "Roof:")) ]
				+ SHorizontalBox::Slot().FillWidth(0.75f)[ MakeCombo(RoofFormOptions, SelectedRoofForm) ]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 4)
			[
				SNew(STextBlock)
				.Text(LOCTEXT("PromptHeader", "Natural Language Design Brief (ZH / EN):"))
				.Font(FCoreStyle::GetDefaultFontStyle("Bold", 10))
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 2, 0, 6)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
				[
					SNew(SEditableTextBox)
					.Text(FText::FromString(DesignPrompt))
					.OnTextChanged_Lambda([this](const FText& NewText)
					{
						DesignPrompt = NewText.ToString();
					})
				]
				+ SHorizontalBox::Slot().AutoWidth()
				[
					SNew(SButton)
					.Text(LOCTEXT("DesignBtn", "Design from Brief"))
					.OnClicked_Raw(this, &SPartiArchitectPanel::OnDesignFromPromptClicked)
				]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 10, 0, 4)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
				[
					SNew(SButton)
					.HAlign(HAlign_Center)
					.Text(LOCTEXT("GenSingle", "Generate / Re-Tectonize Building"))
					.OnClicked_Lambda([this]() { return OnGenerateClicked(false); })
				]
				+ SHorizontalBox::Slot().FillWidth(1.0f)
				[
					SNew(SButton)
					.HAlign(HAlign_Center)
					.Text(LOCTEXT("GenMasterplan", "Generate Building Complex (Masterplan)"))
					.OnClicked_Lambda([this]() { return OnGenerateClicked(true); })
				]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 4)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
				[
					SNew(SButton)
					.HAlign(HAlign_Center)
					.Text(LOCTEXT("NextVariantBtn", "Next Variant (Seed +1)"))
					.OnClicked_Raw(this, &SPartiArchitectPanel::OnNextVariantClicked)
				]
				+ SHorizontalBox::Slot().FillWidth(1.0f)
				[
					SNew(SButton)
					.HAlign(HAlign_Center)
					.Text(LOCTEXT("OpenSvgBtn", "Open 2D Architectural Plan (SVG)"))
					.OnClicked_Raw(this, &SPartiArchitectPanel::OnOpenSvgPlanClicked)
				]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 4)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
				[
					SNew(SButton)
					.HAlign(HAlign_Center)
					.Text(LOCTEXT("LockStyle", "Lock Style DNA"))
					.OnClicked_Raw(this, &SPartiArchitectPanel::OnLockCurrentStyleClicked)
				]
				+ SHorizontalBox::Slot().FillWidth(1.0f)
				[
					SNew(SButton)
					.HAlign(HAlign_Center)
					.Text(LOCTEXT("LockTypology", "Lock Typology"))
					.OnClicked_Raw(this, &SPartiArchitectPanel::OnLockCurrentTypologyClicked)
				]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 4)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
				[
					SNew(SButton)
					.HAlign(HAlign_Center)
					.Text(LOCTEXT("CaptureCritiqueBtn", "Capture & Critique (5-Dim Audit)"))
					.OnClicked_Raw(this, &SPartiArchitectPanel::OnCaptureAndCritiqueClicked)
				]
				+ SHorizontalBox::Slot().FillWidth(1.0f)
				[
					SNew(SButton)
					.HAlign(HAlign_Center)
					.Text(LOCTEXT("SolveSitePolyBtn", "Draw / Solve Site Polygon"))
					.OnClicked_Raw(this, &SPartiArchitectPanel::OnSpawnOrSolveSitePolygonClicked)
				]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 4)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
				[
					SNew(SButton)
					.HAlign(HAlign_Center)
					.Text(LOCTEXT("CompileFormBtn", "Compile Form Recipe (9 Roofs / WP-4/5/7)"))
					.OnClicked_Raw(this, &SPartiArchitectPanel::OnCompileFormRecipeClicked)
				]
				+ SHorizontalBox::Slot().FillWidth(1.0f)
				[
					SNew(SButton)
					.HAlign(HAlign_Center)
					.Text(LOCTEXT("CycleCamBtn", "Cycle 4-View Camera (Anti-Occlusion)"))
					.OnClicked_Raw(this, &SPartiArchitectPanel::OnCycleCameraViewClicked)
				]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 4)
			[
				SNew(SButton)
				.HAlign(HAlign_Center)
				.Text(LOCTEXT("ComparePartis", "Compare 3 Parti Candidates"))
				.OnClicked_Raw(this, &SPartiArchitectPanel::OnCompareCandidatesClicked)
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 4, 0, 4)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
				[
					SNew(SButton)
					.HAlign(HAlign_Center)
					.Text(LOCTEXT("BakeNanite", "Bake Preview Shell to Native Nanite StaticMesh"))
					.OnClicked_Raw(this, &SPartiArchitectPanel::OnBakeNaniteClicked)
				]
				+ SHorizontalBox::Slot().AutoWidth()
				[
					SNew(SButton)
					.Text(LOCTEXT("RollbackBtn", "Rollback v1"))
					.OnClicked_Raw(this, &SPartiArchitectPanel::OnRollbackClicked)
				]
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 10)
			[
				SNew(STextBlock)
				.AutoWrapText(true)
				.Text_Lambda([this]() { return FText::FromString(StatusText); })
			]

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 8, 0, 0)
			[
				SNew(SExpandableArea)
				.InitiallyCollapsed(true)
				.HeaderContent()
				[
					SNew(STextBlock)
					.Text(LOCTEXT("SettingsHeader", "Settings — LLM API Key (BYOK, Local Memory Only)"))
					.Font(FCoreStyle::GetDefaultFontStyle("Bold", 10))
				]
				.BodyContent()
				[
					SNew(SVerticalBox)

					+ SVerticalBox::Slot().AutoHeight().Padding(0, 4)
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
						[ SNew(STextBlock).Text(LOCTEXT("ApiKeyLbl", "API Key:")) ]
						+ SHorizontalBox::Slot().FillWidth(1.0f)
						[
							SNew(SEditableTextBox)
							.IsPassword(true)
							.HintText(LOCTEXT("ApiKeyHint", "Paste API key (auto-detects Gemini / OpenAI / Claude / OpenRouter)"))
							.OnTextChanged_Lambda([this](const FText& NewText)
							{
								LlmApiKey = NewText.ToString().TrimStartAndEnd();
								if (SelectedLlmProvider.IsValid() && *SelectedLlmProvider == TEXT("auto"))
								{
									if (LlmApiKey.StartsWith(TEXT("AIza"))) RefreshModelsForProvider(TEXT("gemini"));
									else if (LlmApiKey.StartsWith(TEXT("sk-ant-"))) RefreshModelsForProvider(TEXT("anthropic"));
									else if (LlmApiKey.StartsWith(TEXT("sk-or-v1-"))) RefreshModelsForProvider(TEXT("openrouter"));
									else if (LlmApiKey.StartsWith(TEXT("sk-"))) RefreshModelsForProvider(TEXT("openai"));
								}
							})
						]
					]

					+ SVerticalBox::Slot().AutoHeight().Padding(0, 4)
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 8, 0)
						[ SNew(STextBlock).Text(LOCTEXT("ProvLbl", "Provider:")) ]
						+ SHorizontalBox::Slot().FillWidth(1.0f)
						[
							SNew(SComboBox<TSharedPtr<FString>>)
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
						[ SNew(STextBlock).Text(LOCTEXT("ModelLbl", "Model:")) ]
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
						[ SNew(STextBlock).Text(LOCTEXT("BaseUrlLbl", "Base URL (Optional):")) ]
						+ SHorizontalBox::Slot().FillWidth(1.0f)
						[
							SNew(SEditableTextBox)
							.HintText(LOCTEXT("BaseUrlHint", "Auto-filled for named providers; edit only for custom relays"))
							.Text_Lambda([this]() { return FText::FromString(LlmBaseUrl); })
							.OnTextChanged_Lambda([this](const FText& NewText) { LlmBaseUrl = NewText.ToString(); })
						]
					]

					+ SVerticalBox::Slot().AutoHeight().Padding(0, 6, 0, 2)
					[
						SNew(SHorizontalBox)
						+ SHorizontalBox::Slot().FillWidth(1.0f).Padding(0, 0, 6, 0)
						[
							SNew(SButton)
							.HAlign(HAlign_Center)
							.Text(LOCTEXT("ApplyLlmBtn", "Apply LLM Settings"))
							.OnClicked_Lambda([this]() { return OnApplyLlmSettingsClicked(false); })
						]
						+ SHorizontalBox::Slot().AutoWidth()
						[
							SNew(SButton)
							.Text(LOCTEXT("ClearLlmBtn", "Clear Key"))
							.OnClicked_Lambda([this]() { return OnApplyLlmSettingsClicked(true); })
						]
					]
				]
			]
		]
		]
	];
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
	return World->SpawnActor<APartiBuildingActor>(APartiBuildingActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, Params);
}

FReply SPartiArchitectPanel::OnGenerateClicked(bool bMasterplan)
{
	const FScopedTransaction Transaction(LOCTEXT("PartiGenerateTx", "Parti Generate Architecture"));
	APartiBuildingActor* Actor = FindOrSpawnPartiActor();
	if (!Actor)
	{
		StatusText = TEXT("Error: No active editor world found.");
		return FReply::Handled();
	}

	Actor->Modify();
	Actor->BackendUrl = BackendUrl;
	Actor->bMasterplanMode = bMasterplan;
	Actor->ExampleProgram = SelectedProgram.IsValid() ? *SelectedProgram : TEXT("house");
	Actor->Typology = SelectedTypology.IsValid() ? *SelectedTypology : TEXT("u_courtyard");
	Actor->StyleId = SelectedStyle.IsValid() ? *SelectedStyle : TEXT("neo_chinese");
	Actor->MasterplanLayout = SelectedLayout.IsValid() ? *SelectedLayout : TEXT("courtyard_complex");
	Actor->Seed = CurrentSeed;
	Actor->GenerateFromBackend();

	StatusText = FString::Printf(
		TEXT("Dispatched %s request [%s / %s] -> %s"),
		bMasterplan ? TEXT("Masterplan") : TEXT("Single Building"),
		bMasterplan ? *Actor->MasterplanLayout : *Actor->Typology,
		*Actor->StyleId,
		*Actor->BackendUrl);

	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnCompileFormRecipeClicked()
{
	const FScopedTransaction Transaction(LOCTEXT("PartiCompileFormTx", "Parti Compile Form Recipe"));
	APartiBuildingActor* Actor = FindOrSpawnPartiActor();
	if (!Actor)
	{
		StatusText = TEXT("Error: No active editor world found.");
		return FReply::Handled();
	}

	Actor->Modify();
	Actor->BackendUrl = BackendUrl;
	Actor->StyleId = SelectedStyle.IsValid() ? *SelectedStyle : TEXT("neo_chinese");
	Actor->FormPreset = SelectedFormPreset.IsValid() ? *SelectedFormPreset : TEXT("neo_chinese_courtyard_hall");
	Actor->RoofFormOverride = SelectedRoofForm.IsValid() ? *SelectedRoofForm : TEXT("preset_default");
	Actor->GenerateFormRecipeFromBackend();

	StatusText = FString::Printf(
		TEXT("Dispatched FormRecipe [%s | style=%s | roof=%s] -> %s/v1/form/compile"),
		*Actor->FormPreset,
		*Actor->StyleId,
		*Actor->RoofFormOverride,
		*Actor->BackendUrl);
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnCycleCameraViewClicked()
{
	APartiBuildingActor* Actor = FindOrSpawnPartiActor();
	if (!Actor || !Actor->ShellMeshComponent)
	{
		StatusText = TEXT("Generate a building or form recipe first before planning cameras.");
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
		StatusText = TEXT("No generated geometry bounds found on PartiArchitectActor — click Generate or Compile Form Recipe first.");
		return FReply::Handled();
	}

	// Convert UE local cm (x east, y south) back to Parti plot metres (x east, y north).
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
		BackendUrl,
		VolumesJson,
		NeighborsJson,
		TEXT("south"),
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
				? FString::Printf(TEXT(" | avoided blocker: %s"), *FString::Join(View.Adjustments, TEXT(", ")))
				: (View.bClear ? TEXT(" | line-of-sight clear") : FString::Printf(TEXT(" | OCCLUDED by: %s"), *FString::Join(View.OccludedBy, TEXT(", "))));

			Self->StatusText = FString::Printf(
				TEXT("Camera [%d/%d] %s (%.0fmm)%s%s"),
				(TargetIdx % Views.Num()) + 1,
				Views.Num(),
				*View.Name,
				View.FocalMm,
				*AdjNote,
				bMovedViewport ? TEXT("") : TEXT(" [no perspective viewport open]"));
		}));

	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnDesignFromPromptClicked()
{
	const FScopedTransaction Transaction(LOCTEXT("PartiDesignBriefTx", "Parti Design From Brief"));
	APartiBuildingActor* Actor = FindOrSpawnPartiActor();
	if (!Actor)
	{
		StatusText = TEXT("Error: No active editor world found.");
		return FReply::Handled();
	}
	Actor->Modify();
	Actor->BackendUrl = BackendUrl;
	Actor->DesignFromPrompt(DesignPrompt, TEXT("ue_editor"));
	StatusText = FString::Printf(TEXT("Designing from brief: \"%s\""), *DesignPrompt);
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnCompareCandidatesClicked()
{
	const FString Prog = SelectedProgram.IsValid() ? *SelectedProgram : TEXT("house");
	StatusText = TEXT("Comparing 3 architectural parti candidates...");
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
	StatusText = FString::Printf(TEXT("Captured viewport -> %s; running 5-dim architectural critique..."), *CapPath);

	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	FPartiBackendClient::RequestCritique(
		BackendUrl, TEXT("ue_editor"), TEXT("ue_viewport_building"), Typ, Style, CapPath,
		FOnPartiTextReceived::CreateLambda([WeakSelf](bool, const FString& Report)
		{
			if (TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin())
			{
				Self->StatusText = Report;
			}
		}));
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnSpawnOrSolveSitePolygonClicked()
{
	UWorld* World = GEditor ? GEditor->GetEditorWorldContext().World() : nullptr;
	if (!World)
	{
		StatusText = TEXT("No active editor world.");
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
		Boundary = World->SpawnActor<APartiSiteBoundaryActor>(APartiSiteBoundaryActor::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator);
		if (Boundary)
		{
			Boundary->SetActorLabel(TEXT("PartiSiteBoundary"));
		}
		StatusText = TEXT("Spawned PartiSiteBoundary spline! Drag/Alt-drag points in viewport, then click again to solve & orient building.");
		return FReply::Handled();
	}

	const FString PlotJson = Boundary->BuildPlotPolygonJson();
	StatusText = TEXT("Solving arbitrary site polygon setbacks & street alignment...");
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
			Self->StatusText = FString::Printf(
				TEXT("Site solved: plot %.0f m² -> setback %.0f m² | buildable %.1fx%.1fm (util %.0f%%, street yaw %.1f°)"),
				Env.PlotAreaM2, Env.SetbackAreaM2, Env.BuildableWidthM, Env.BuildableDepthM,
				Env.UtilizationRatio * 100.0f, Env.DominantAngleDeg);
		}));
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnCheckBackendClicked()
{
	StatusText = TEXT("Checking local Parti backend...");
	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	FPartiBackendClient::RequestHealthCheck(
		BackendUrl,
		FOnPartiTextReceived::CreateLambda([WeakSelf](bool, const FString& Msg)
		{
			if (TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin())
			{
				Self->StatusText = Msg;
			}
		}));
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnStartBackendClicked()
{
	FProcHandle Proc = FPlatformProcess::CreateProc(
		TEXT("python"),
		TEXT("-m parti --serve 18765"),
		true, true, true, nullptr, 0,
		TEXT("D:\\development\\parti"),
		nullptr);
	if (Proc.IsValid())
	{
		StatusText = TEXT("Launched local Parti backend (127.0.0.1:18765). Click 'Check' in 1s.");
	}
	else
	{
		StatusText = TEXT("Could not launch 'python -m parti --serve 18765'. Ensure Python is on PATH.");
	}
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnNextVariantClicked()
{
	++CurrentSeed;
	return OnGenerateClicked(false);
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
	StatusText = FString::Printf(TEXT("Opened 2D Architectural Plan SVG: %s"), *Url);
	return FReply::Handled();
}

FReply SPartiArchitectPanel::OnRollbackClicked()
{
	APartiBuildingActor* Actor = FindOrSpawnPartiActor();
	if (!Actor)
	{
		StatusText = TEXT("No active Parti actor to roll back.");
		return FReply::Handled();
	}
	StatusText = TEXT("Rolling back session 'ue_editor' to v1...");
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
	StatusText = bClear ? TEXT("Clearing LLM API Key...") : TEXT("Applying BYOK LLM settings to local backend...");
	TWeakPtr<SPartiArchitectPanel> WeakSelf = SharedThis(this);
	// Send empty base_url for non-custom providers so backend binds the official endpoint cleanly
	const FString UrlToSend = (Prov == TEXT("openai_compatible") || Prov == TEXT("ollama")) ? LlmBaseUrl : FString();
	FPartiLlmSettingsClient::RequestConfigureLlm(
		BackendUrl, Prov, UrlToSend, LlmModel, LlmApiKey, bClear,
		FOnPartiTextReceived::CreateLambda([WeakSelf](bool, const FString& Msg)
		{
			if (TSharedPtr<SPartiArchitectPanel> Self = WeakSelf.Pin())
			{
				Self->StatusText = Msg;
			}
		}));
	return FReply::Handled();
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
		for (const TCHAR* M : { TEXT("gpt-4o-mini"), TEXT("gpt-4o"), TEXT("gemini-2.5-flash"), TEXT("deepseek-chat") })
			LlmModelOptions.Add(MakeShared<FString>(M));
	}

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
		StatusText = TEXT("No generated Parti preview mesh found to bake.");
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
			// Preserve all 5 material slots from preview shell
			const int32 NumMats = Actor->ShellMeshComponent->GetNumMaterials();
			for (int32 SlotIdx = 0; SlotIdx < NumMats; ++SlotIdx)
			{
				if (UMaterialInterface* Mat = Actor->ShellMeshComponent->GetMaterial(SlotIdx))
				{
					BakedSMC->SetMaterial(SlotIdx, Mat);
				}
			}

			// Clone all Channel C Kit ISM components as pure native UE5 components (zero Parti dependency)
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

	StatusText = FString::Printf(
		TEXT("Baked native Nanite StaticMesh (%s) + %d native ISM groups (zero plugin dependency)."),
		*AssetPath, BakedISMCount);
	return FReply::Handled();
}

#undef LOCTEXT_NAMESPACE

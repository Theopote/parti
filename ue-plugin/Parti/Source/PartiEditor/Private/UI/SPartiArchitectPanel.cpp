#include "UI/SPartiArchitectPanel.h"
#include "Actors/PartiBuildingActor.h"

#include "Editor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "ScopedTransaction.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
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
	for (const TCHAR* L : { TEXT("courtyard_complex"), TEXT("street_block"), TEXT("hillside_cluster"), TEXT("single_plot") })
		LayoutOptions.Add(MakeShared<FString>(L));

	SelectedProgram = ProgramOptions[0];
	SelectedTypology = TypologyOptions[2]; // u_courtyard
	SelectedStyle = StyleOptions[0];       // neo_chinese
	SelectedLayout = LayoutOptions[0];     // courtyard_complex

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

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 12, 0, 4)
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

			+ SVerticalBox::Slot().AutoHeight().Padding(0, 10)
			[
				SNew(STextBlock)
				.AutoWrapText(true)
				.Text_Lambda([this]() { return FText::FromString(StatusText); })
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
	Actor->GenerateFromBackend();

	StatusText = FString::Printf(
		TEXT("Dispatched %s request [%s / %s] -> %s"),
		bMasterplan ? TEXT("Masterplan") : TEXT("Single Building"),
		bMasterplan ? *Actor->MasterplanLayout : *Actor->Typology,
		*Actor->StyleId,
		*Actor->BackendUrl);

	return FReply::Handled();
}

#undef LOCTEXT_NAMESPACE

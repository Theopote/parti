#include "PartiEditorModule.h"
#include "EditorModes/PartiSculptEdMode.h"
#include "UI/SPartiArchitectPanel.h"

#include "EditorModeRegistry.h"
#include "Framework/Docking/TabManager.h"
#include "Widgets/Docking/SDockTab.h"
#include "WorkspaceMenuStructure.h"
#include "WorkspaceMenuStructureModule.h"

const FName FPartiEditorModule::PartiStudioTabName(TEXT("PartiArchitectStudio"));

void FPartiEditorModule::StartupModule()
{
	// WP-6 sculpt handles (increment 122): anchor rendering first,
	// mouse drag input next; see FPartiSculptEdMode.
	FEditorModeRegistry::Get().RegisterMode<FPartiSculptEdMode>(
		FPartiSculptEdMode::EM_PartiSculpt,
		NSLOCTEXT("PartiEditor", "SculptModeName", "Parti Sculpt"),
		FSlateIcon(), true);
	FGlobalTabmanager::Get()->RegisterNomadTabSpawner(
		PartiStudioTabName,
		FOnSpawnTab::CreateRaw(this, &FPartiEditorModule::OnSpawnPartiStudioTab))
		.SetDisplayName(NSLOCTEXT("PartiEditor", "TabTitle", "Parti Architect Studio"))
		.SetMenuType(ETabSpawnerMenuType::Enabled)
		.SetGroup(WorkspaceMenu::GetMenuStructure().GetLevelEditorCategory());
}

void FPartiEditorModule::ShutdownModule()
{
	FEditorModeRegistry::Get().UnregisterMode(
		FPartiSculptEdMode::EM_PartiSculpt);
	FGlobalTabmanager::Get()->UnregisterNomadTabSpawner(PartiStudioTabName);
}

TSharedRef<SDockTab> FPartiEditorModule::OnSpawnPartiStudioTab(const FSpawnTabArgs& /*SpawnTabArgs*/)
{
	return SNew(SDockTab)
		.TabRole(ETabRole::NomadTab)
		[
			SNew(SPartiArchitectPanel)
		];
}

IMPLEMENT_MODULE(FPartiEditorModule, PartiEditor)

#include "PartiEditorModule.h"
#include "UI/SPartiArchitectPanel.h"

#include "Framework/Docking/TabManager.h"
#include "Widgets/Docking/SDockTab.h"
#include "WorkspaceMenuStructure.h"
#include "WorkspaceMenuStructureModule.h"

const FName FPartiEditorModule::PartiStudioTabName(TEXT("PartiArchitectStudio"));

void FPartiEditorModule::StartupModule()
{
	FGlobalTabmanager::Get()->RegisterNomadTabSpawner(
		PartiStudioTabName,
		FOnSpawnTab::CreateRaw(this, &FPartiEditorModule::OnSpawnPartiStudioTab))
		.SetDisplayName(NSLOCTEXT("PartiEditor", "TabTitle", "Parti Architect Studio"))
		.SetMenuType(ETabSpawnerMenuType::Enabled)
		.SetGroup(WorkspaceMenu::GetMenuStructure().GetLevelEditorCategory());
}

void FPartiEditorModule::ShutdownModule()
{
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

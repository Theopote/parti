#pragma once

#include "Modules/ModuleManager.h"

class SDockTab;
class FSpawnTabArgs;

class FPartiEditorModule : public IModuleInterface
{
public:
	static const FName PartiStudioTabName;

	virtual void StartupModule() override;
	virtual void ShutdownModule() override;

private:
	TSharedRef<SDockTab> OnSpawnPartiStudioTab(const FSpawnTabArgs& SpawnTabArgs);
};

#include "PartiCoreModule.h"

DEFINE_LOG_CATEGORY(LogPartiCore);

void FPartiCoreModule::StartupModule()
{
	UE_LOG(LogPartiCore, Log, TEXT("PartiCore module started (Hybrid Thin Compiler v2)."));
}

void FPartiCoreModule::ShutdownModule()
{
	UE_LOG(LogPartiCore, Log, TEXT("PartiCore module shut down."));
}

IMPLEMENT_MODULE(FPartiCoreModule, PartiCore)

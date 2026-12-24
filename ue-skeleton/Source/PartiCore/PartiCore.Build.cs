// DRAFT - UNVERIFIED. Never compiled; no UE install on the authoring
// machine. Module names must be checked against the installed engine
// (spike S0, docs/ue-plugin-skeleton.md) before this file is trusted.
using UnrealBuildTool;

public class PartiCore : ModuleRules
{
	public PartiCore(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = ModuleRules.PCHUsageMode.UseExplicitOrSharedPCHs;
		// NOTE: bEnableExceptions is deliberately NOT set. The source
		// concept set it false claiming worker-thread safety; exception
		// mode is an ABI/project setting, unrelated to thread safety.

		PublicDependencyModuleNames.AddRange(new string[]
		{
			"Core",
			"CoreUObject",
			"Engine",
			"GeometryCore",       // FDynamicMesh3 etc. - verify at S0
			"GeometryFramework"   // UDynamicMeshComponent - verify at S0
			// "DynamicMesh" from the source concept is OMITTED: module
			// existence/overlap with GeometryCore unverified; add only
			// if S0 header check proves it exists and is needed.
			// "GeometryScriptingCore" likewise deferred: direct
			// GeometryCore use is the plan; add if S1 needs it.
		});

		PrivateDependencyModuleNames.AddRange(new string[]
		{
			"Json",
			"JsonUtilities",
			"WebSockets",  // signalling only, lazy-loaded; see skeleton doc
			"HTTP"         // capture upload / LLM provider calls
			// MeshDescription/StaticMeshDescription/MeshConversion moved
			// to PartiEditor: baking is an editor operation.
		});
	}
}

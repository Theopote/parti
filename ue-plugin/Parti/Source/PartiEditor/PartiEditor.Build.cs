using UnrealBuildTool;

public class PartiEditor : ModuleRules
{
	public PartiEditor(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = ModuleRules.PCHUsageMode.UseExplicitOrSharedPCHs;

		PublicDependencyModuleNames.AddRange(new string[]
		{
			"Core",
			"CoreUObject",
			"Engine",
			"PartiCore"
		});

		PrivateDependencyModuleNames.AddRange(new string[]
		{
			"Slate",
			"SlateCore",
			"InputCore",
			"UnrealEd",
			"LevelEditor",
			"WorkspaceMenuStructure",
			"GeometryFramework",
			"GeometryScriptingCore",
			"GeometryScriptingEditor",
			"HTTP",
			"Json"
		});
	}
}

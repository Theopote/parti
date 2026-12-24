// DRAFT - UNVERIFIED. Never compiled; no UE install on the authoring
// machine. Module names must be checked against the installed engine
// (spike S0, docs/ue-plugin-skeleton.md) before this file is trusted.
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
			"UnrealEd",        // FScopedTransaction (Ctrl+Z)
			"LevelEditor",     // viewport overlay
			"EditorFramework", // UEdMode base - verify at S0
			"ToolMenus",
			"Projects",        // plugin dir / preset paths
			"InteractiveToolsFramework",       // semantic brush - verify S0
			"EditorInteractiveToolsFramework", // verify S0
			"ImageWrapper",    // capture JPG/PNG encode
			"GeometryScriptingEditor", // bake to StaticMesh - verify S0
			"AssetTools",
			"AssetRegistry",
			"MeshDescription",       // bake path (moved from Core draft)
			"StaticMeshDescription", // verify S0
			"MeshConversion"         // verify S0
			// RenderCore/RHI from the source concept OMITTED until a
			// capture implementation proves it needs them directly;
			// SceneCapture lives in Engine.
		});
	}
}

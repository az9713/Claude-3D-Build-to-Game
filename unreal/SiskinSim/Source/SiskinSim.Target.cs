using UnrealBuildTool;

public class SiskinSimTarget : TargetRules
{
	public SiskinSimTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.V8;
		IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_9;
		ExtraModuleNames.Add("SiskinSim");
		// Keeps the folder names of the build computer out of the program.
		bOverrideBuildEnvironment = true;
		AdditionalLinkerArguments = "/PDBALTPATH:%_PDB%";
	}
}

using System.IO;
using UnrealBuildTool;

public class SiskinSim : ModuleRules
{
	public SiskinSim(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore", "RHI", "Sockets", "Networking" });

		// The flight model lives outside the Unreal project, in drone-sim/flight.
		PrivateIncludePaths.Add(Path.GetFullPath(Path.Combine(ModuleDirectory, "../../../../flight")));
	}
}

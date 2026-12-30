@echo off
rem Makes the Windows download in unreal\Package. First variable: Shipping (default) or Development.
set "CONFIG=%~1"
if "%CONFIG%"=="" set "CONFIG=Shipping"
"%USERPROFILE%\Epic Games\UE_5.9\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun -project="%~dp0SiskinSim\SiskinSim.uproject" -target=SiskinSim -platform=Win64 -clientconfig=%CONFIG% -build -cook -stage -pak -iostore -compressed -prereqs -nodebuginfo -archive -archivedirectory="%~dp0Package\%CONFIG%" -utf8output -unattended

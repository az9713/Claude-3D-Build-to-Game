@echo off
rem Makes the map Shore. First variable: the parts to make (textures meshes materials level). No variable: all.
if not "%~1"=="" set "SHORE_STEPS=%~1"
"%USERPROFILE%\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" "%~dp0SiskinSim\SiskinSim.uproject" "-ExecutePythonScript=%~dp0setup_shore.py" -unattended -nosplash %~2

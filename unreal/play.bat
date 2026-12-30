@echo off
rem Starts the test field in a window. README.md has the keys.
start "" "%USERPROFILE%\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe" "%~dp0SiskinSim\SiskinSim.uproject" /Game/Field %* -game -windowed -ResX=1280 -ResY=720

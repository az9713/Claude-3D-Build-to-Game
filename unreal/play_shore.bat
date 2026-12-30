@echo off
rem Starts the lake shore and the start of the forest in a window.
start "" "%USERPROFILE%\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe" "%~dp0SiskinSim\SiskinSim.uproject" /Game/Shore %* -game -windowed -ResX=1280 -ResY=720

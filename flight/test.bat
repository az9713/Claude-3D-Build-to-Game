@echo off
rem Builds and runs the number tests with Visual Studio Build Tools 2022.
setlocal
call "%ProgramFiles(x86)%\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul 2>nul || exit /b 1
if not exist "%~dp0build" mkdir "%~dp0build"
cl /nologo /std:c++17 /O2 /W4 /WX /EHsc "%~dp0test_flight.cpp" /Fo"%~dp0build\\" /Fe"%~dp0build\test_flight.exe" >"%~dp0build\cl.log" || (type "%~dp0build\cl.log" & exit /b 1)
"%~dp0build\test_flight.exe"

@echo off
setlocal
set "OUTPUT=%~dp0dist"
if not exist "%OUTPUT%" mkdir "%OUTPUT%"

for %%P in (Sylpf.Audio Sylpf.Video Sylpf.Vision Sylpf.Effects) do call :BuildProject %%P || exit /b 1

echo Bibliotecas compiladas em "%OUTPUT%"
exit /b 0

:BuildProject
set "PROJECT=%~1"
set "PROJECT_DIR=%~dp0%PROJECT%"
set "PROJECT_OUTPUT=%PROJECT_DIR%\bin\Release\net10.0-windows"

dotnet build "%PROJECT_DIR%\%PROJECT%.csproj" --configuration Release
if errorlevel 1 exit /b 1

copy /y "%PROJECT_OUTPUT%\*.dll" "%OUTPUT%\" >nul
if errorlevel 1 exit /b 1

set "NATIVE_OUTPUT=%PROJECT_OUTPUT%\runtimes\win-x64\native"
if exist "%NATIVE_OUTPUT%\*.dll" (
    if not exist "%OUTPUT%\runtimes\win-x64\native" mkdir "%OUTPUT%\runtimes\win-x64\native"
    copy /y "%NATIVE_OUTPUT%\*.dll" "%OUTPUT%\runtimes\win-x64\native\" >nul
    if errorlevel 1 exit /b 1
)
exit /b 0

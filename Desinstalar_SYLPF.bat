@echo off
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Desinstalar_SYLPF.ps1" %*
if errorlevel 1 (
    echo A desinstalacao da SYLPF encontrou um erro.
    pause
    exit /b 1
)
endlocal

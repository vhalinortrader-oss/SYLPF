@echo off
cd /d "%~dp0"
python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=1)" >nul 2>nul
if errorlevel 1 start "SYLPF API" /min pythonw sylpf_server.py
timeout /t 2 /nobreak >nul
start "" http://127.0.0.1:8000/

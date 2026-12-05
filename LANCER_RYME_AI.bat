@echo off
title RYME AI (serveur) - fermez cette fenetre pour arreter
cd /d "%~dp0"
if exist "lite.flag" title RYME AI LITE (serveur) - fermez cette fenetre pour arreter
if not exist ".venv\Scripts\python.exe" echo Lancez d'abord INSTALLER_RYME_AI.bat & pause & exit /b 1

if exist "lite.flag" set "RYME_LITE=1"
set "OLLAMA=ollama"
where ollama >nul 2>&1 || set "OLLAMA=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
"%OLLAMA%" list >nul 2>&1
if errorlevel 1 start "" /min "%OLLAMA%" serve
timeout /t 4 >nul

if exist "ComfyUI_windows_portable\python_embeded\python.exe" start "ComfyUI (images)" /min /d "%~dp0ComfyUI_windows_portable" python_embeded\python.exe -s ComfyUI\main.py --windows-standalone-build --disable-auto-launch

if not defined RYME_PAGE set "RYME_PAGE=http://127.0.0.1:8000"
start "" cmd /c "timeout /t 6 >nul & start %RYME_PAGE%"
echo RYME AI demarre sur http://127.0.0.1:8000
".venv\Scripts\python.exe" -m uvicorn ryme.main:app --host 127.0.0.1 --port 8000
pause

@echo off
title RYME AI (serveur en ligne) - fermez cette fenetre pour arreter
cd /d "%~dp0"
if exist "lite.flag" title RYME AI LITE (serveur en ligne) - fermez cette fenetre pour arreter
if not exist ".venv\Scripts\python.exe" echo Lancez d'abord INSTALLER_RYME_AI_LITE.bat & pause & exit /b 1

set "RYME_ONLINE=1"
if exist "lite.flag" set "RYME_LITE=1"

rem --- Token d'acces (obligatoire en ligne) ---
if not defined RYME_TOKEN (
  set /p "RYME_TOKEN=Token d'acces [obligatoire] : "
)
if "%RYME_TOKEN%"=="" (
  echo Aucun token saisi. Definissez RYME_TOKEN avant de lancer. & pause & exit /b 1
)

rem --- Ollama : local si present, sinon RYME_OLLAMA_URL pointe vers un serveur distant ---
set "OLLAMA=ollama"
where ollama >nul 2>&1 || set "OLLAMA=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
"%OLLAMA%" list >nul 2>&1
if errorlevel 1 start "" /min "%OLLAMA%" serve
timeout /t 4 >nul

echo.
echo RYME AI demarre en MODE EN LINE sur http://0.0.0.0:8000
echo Acces depuis le reseau : http://<adresse-IP-de-cet-ordinateur>:8000
echo Le token d'acces est : %RYME_TOKEN%
echo.
"".venv\Scripts\python.exe"" -m uvicorn ryme.main:app --host 0.0.0.0 --port 8000
pause

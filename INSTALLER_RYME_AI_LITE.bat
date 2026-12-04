@echo off
title Installation de RYME AI LITE
cd /d "%~dp0"
echo.
echo  Installation de RYME AI LITE (PC sans carte NVIDIA) - ne fermez pas cette fenetre.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" -Lite
echo.
pause

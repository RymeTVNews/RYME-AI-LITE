# Installation en une ligne de RYME AI LITE (Windows 10/11)
# Usage (dans PowerShell) :
#   irm https://raw.githubusercontent.com/RymeTVNews/RYME-AI-LITE/main/install-online.ps1 | iex
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$target = Join-Path $env:USERPROFILE "RYME_AI_LITE"
$zip = Join-Path $env:TEMP "RYME-AI-LITE.zip"
$tmp = Join-Path $env:TEMP "RYME-AI-LITE-extract"

Write-Host ">> Telechargement de RYME AI LITE depuis GitHub..." -ForegroundColor Cyan
Invoke-WebRequest -UseBasicParsing "https://github.com/RymeTVNews/RYME-AI-LITE/archive/refs/heads/main.zip" -OutFile $zip
if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
Expand-Archive $zip -DestinationPath $tmp -Force
$src = (Get-ChildItem $tmp | Select-Object -First 1).FullName
New-Item -ItemType Directory -Force $target | Out-Null
Copy-Item (Join-Path $src "*") $target -Recurse -Force
Remove-Item $zip -Force -ErrorAction SilentlyContinue
Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
Write-Host (">> Fichiers copies dans " + $target) -ForegroundColor Cyan

Set-Location $target
powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $target "install.ps1") -Lite

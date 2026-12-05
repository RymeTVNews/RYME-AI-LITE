# Installation de RYME AI (Windows 10/11)
# Normal : carte NVIDIA 12 Go de VRAM minimum.  -Lite : PC sans NVIDIA (petit modele, pas d'images)
param([switch]$Lite)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
Set-Location $PSScriptRoot

function Say($m) { Write-Host ("`n>> " + $m) -ForegroundColor Cyan }
function Fail($m) { Write-Host ("`nERREUR : " + $m) -ForegroundColor Red; Read-Host "Appuyez sur Entree pour fermer"; exit 1 }
function Refresh-Path { $env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User") }
function Winget-Install($id, $label) {
    Say ("Installation : " + $label)
    winget install --id $id -e --silent --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { Write-Host ("(winget code " + $LASTEXITCODE + " : probablement deja installe, on continue)") -ForegroundColor Yellow }
}
function Find-Python {
    foreach ($c in @("$env:LOCALAPPDATA\Programs\Python\Python312\python.exe", "C:\Program Files\Python312\python.exe")) { if (Test-Path $c) { return $c } }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $p = & py -3.12 -c "import sys;print(sys.executable)" 2>$null
        if ($p -and (Test-Path $p)) { return $p }
    }
    return $null
}

# 1. Carte graphique
if ($Lite) { Say "Mode LITE : pas de carte NVIDIA requise"; $m = Get-CimInstance Win32_ComputerSystem; Write-Host ("RAM : " + [math]::Round($m.TotalPhysicalMemory/1GB,1) + " Go") }
else {
Say "Verification de la carte graphique"
if (-not (Get-Command nvidia-smi -ErrorAction SilentlyContinue)) {
    Fail "Carte NVIDIA introuvable (nvidia-smi absent). Installez le pilote depuis nvidia.com/drivers puis relancez."
}
$vram = [int](& nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | Select-Object -First 1)
Write-Host ("Memoire video detectee : " + $vram + " Mo")
if ($vram -lt 11500) {
    $r = Read-Host "Moins de 12 Go de VRAM : RYME AI sera tres lent ou plantera. Continuer quand meme ? (o/n)"
    if ($r -ne "o") { exit 1 }
}
}

# 2. Programmes de base
if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    Fail "winget est introuvable. Ouvrez le Microsoft Store, mettez a jour 'Programme d'installation d'application', puis relancez."
}
$py = Find-Python
if (-not $py) { Winget-Install "Python.Python.3.12" "Python 3.12"; Refresh-Path; $py = Find-Python }
if (-not $py) { Fail "Python 3.12 introuvable apres installation. Redemarrez le PC et relancez." }
Write-Host ("Python : " + $py)

$ollama = (Get-Command ollama -ErrorAction SilentlyContinue).Source
if (-not $ollama) { Winget-Install "Ollama.Ollama" "Ollama (moteur d'IA)"; Refresh-Path; $ollama = (Get-Command ollama -ErrorAction SilentlyContinue).Source }
if (-not $ollama) { $ollama = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" }
if (-not (Test-Path $ollama)) { Fail "Ollama introuvable apres installation. Redemarrez le PC et relancez." }

$sevenZip = "C:\Program Files\7-Zip\7z.exe"
if (-not $Lite) {
    if (-not (Test-Path $sevenZip)) { Winget-Install "7zip.7zip" "7-Zip"; }
    if (-not (Test-Path $sevenZip)) { Fail "7-Zip introuvable apres installation." }
}

# 3. Environnement Python de RYME
Say "Preparation de RYME AI"
if (-not (Test-Path ".venv\Scripts\python.exe")) { & $py -m venv .venv }
& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { Fail "L'installation des composants Python a echoue (connexion internet ?)." }

# 4. Modele de texte
$model = "qwen3:14b"; $size = "9 Go"
if ($Lite) { $model = "qwen3:4b"; $size = "2,5 Go"; Set-Content -Path (Join-Path $PSScriptRoot "lite.flag") -Value "lite" }
elseif (Test-Path (Join-Path $PSScriptRoot "lite.flag")) { Remove-Item (Join-Path $PSScriptRoot "lite.flag") }
Say ("Demarrage d'Ollama et telechargement du modele de texte (environ " + $size + ", patience)")
& $ollama list *> $null
if ($LASTEXITCODE -ne 0) { Start-Process $ollama -ArgumentList "serve" -WindowStyle Hidden; Start-Sleep -Seconds 6 }
& $ollama pull $model
if ($LASTEXITCODE -ne 0) { Fail "Le telechargement du modele a echoue. Relancez le script : il reprendra ou il s'est arrete." }
Winget-Install "Gyan.FFmpeg" "FFmpeg (videos MP4)"
if ($Lite) {
    Say "Telechargement du petit modele rapide (environ 1,4 Go)"
    & $ollama pull qwen3:1.7b
    if ($LASTEXITCODE -ne 0) { Write-Host "(modele rapide non installe : RYME utilisera le modele principal)" -ForegroundColor Yellow }
    Say "Telechargement du modele de vision (environ 1,7 Go) : permet de partir d'une image jointe"
    & $ollama pull moondream
    if ($LASTEXITCODE -ne 0) { Write-Host "(modele de vision non installe : les images jointes ne seront pas decrites)" -ForegroundColor Yellow }
}

# 5. ComfyUI (images) - ignore en mode Lite
if (-not $Lite) {
$comfy = Join-Path $PSScriptRoot "ComfyUI_windows_portable"
if (-not (Test-Path "$comfy\python_embeded\python.exe")) {
    Say "Telechargement de ComfyUI (environ 2 Go)"
    $arc = Join-Path $PSScriptRoot "ComfyUI_windows_portable_nvidia.7z"
    & curl.exe -L -C - --retry 5 -o $arc "https://github.com/Comfy-Org/ComfyUI/releases/latest/download/ComfyUI_windows_portable_nvidia.7z"
    if ($LASTEXITCODE -ne 0) { Fail "Telechargement de ComfyUI echoue. Relancez le script." }
    Say "Extraction de ComfyUI"
    & $sevenZip x $arc ("-o" + $PSScriptRoot) -y | Out-Null
    Remove-Item $arc -ErrorAction SilentlyContinue
}
$ckpt = "$comfy\ComfyUI\models\checkpoints\sd_xl_base_1.0.safetensors"
if ((-not (Test-Path $ckpt)) -or ((Get-Item $ckpt).Length -lt 6900000000)) {
    Say "Telechargement du modele d'images SDXL (environ 7 Go, patience)"
    & curl.exe -L -C - --retry 5 -o $ckpt "https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/resolve/main/sd_xl_base_1.0.safetensors"
    if ($LASTEXITCODE -ne 0) { Fail "Telechargement du modele d'images echoue. Relancez le script : il reprendra." }
}
}

# 6. Raccourci sur le bureau
Say "Creation du raccourci sur le bureau"
$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut((Join-Path ([Environment]::GetFolderPath("Desktop")) ($(if ($Lite) { "RYME AI LITE" } else { "RYME AI" }) + ".lnk")))
$lnk.TargetPath = Join-Path $PSScriptRoot "LANCER_RYME_AI.bat"
$lnk.WorkingDirectory = $PSScriptRoot
$lnk.Save()
$lnk2 = $ws.CreateShortcut((Join-Path ([Environment]::GetFolderPath("Desktop")) "RYME Studio 2D.lnk"))
$lnk2.TargetPath = Join-Path $PSScriptRoot "LANCER_STUDIO_2D.bat"
$lnk2.WorkingDirectory = $PSScriptRoot
$lnk2.Save()

Write-Host "`nINSTALLATION TERMINEE." -ForegroundColor Green
Write-Host "Double-cliquez sur le raccourci RYME AI (LITE) ou RYME Studio 2D (images et videos) sur votre bureau (ou LANCER_RYME_AI.bat) pour demarrer."
$r = Read-Host "Lancer RYME AI maintenant ? (o/n)"
if ($r -eq "o") { Start-Process (Join-Path $PSScriptRoot "LANCER_RYME_AI.bat") }

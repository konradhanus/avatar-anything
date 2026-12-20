# Avatar Anything — One-Command Windows Installer
# Usage: irm https://raw.githubusercontent.com/konradhanus/avatar-anything/main/install.ps1 | iex
$ErrorActionPreference = "Stop"

$RepoUrl = "https://github.com/konradhanus/avatar-anything.git"
$TargetDir = if (Test-Path ".\installer\setup_avatar_anything.py") { (Get-Location).Path } else { Join-Path (Get-Location).Path "avatar-anything" }

Write-Host ""
Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host "  AVATAR ANYTHING  —  100% Local AI 3D Character Pipeline" -ForegroundColor White
Write-Host "  Flow Repo (Apache-2.0) · External Models Downloaded Separately" -ForegroundColor DarkGray
Write-Host "==================================================================" -ForegroundColor Cyan
Write-Host ""

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Error "Git is required. Install from https://git-scm.com/downloads and re-run."
}
$PyCmd = if (Get-Command python -ErrorAction SilentlyContinue) { "python" } elseif (Get-Command py -ErrorAction SilentlyContinue) { "py -3" } else { $null }
if (-not $PyCmd) {
    Write-Error "Python 3.11 or 3.12 is required. Install from https://python.org and re-run."
}

if (-not (Test-Path (Join-Path $TargetDir "installer\setup_avatar_anything.py"))) {
    Write-Host "[1/4] Cloning avatar-anything into $TargetDir ..." -ForegroundColor Yellow
    git clone $RepoUrl $TargetDir
}
Set-Location $TargetDir

Write-Host "[2/4] Creating isolated Python virtual environment (.venv) ..." -ForegroundColor Yellow
if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Invoke-Expression "$PyCmd -m venv .venv"
}

Write-Host "[3/4] Installing lightweight orchestrator & MCP dependencies ..." -ForegroundColor Yellow
& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip -q
& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt -q

if (Get-Command npm -ErrorAction SilentlyContinue) {
    if (-not (Test-Path "runner\static\index.html")) {
        Write-Host "[3b/4] Building Studio Web UI (React + Three.js) ..." -ForegroundColor Yellow
        Push-Location "runner\ui"
        cmd /c "npm install --no-audit --no-fund && npm run build"
        Pop-Location
    }
} else {
    Write-Host "[INFO] Node.js not found — install Node 20+ and run 'cd runner/ui && npm install && npm run build' to compile the Web UI." -ForegroundColor DarkYellow
}

Write-Host "[4/4] Launching Interactive GPU & License Profile Wizard ..." -ForegroundColor Green
& ".\.venv\Scripts\python.exe" "installer\setup_avatar_anything.py"

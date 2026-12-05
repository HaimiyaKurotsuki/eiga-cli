$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot
try {

Write-Host "Building eiga-cli binary..."

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "Error: uv is not installed." -ForegroundColor Red
    exit 1
}

uv sync
uv run pyinstaller --clean --noconfirm eiga-cli.spec

# Reject a broken binary before it reaches the install directory.
$bin = "dist\eiga-cli.exe"
if (-not (Test-Path $bin)) { throw "PyInstaller did not produce $bin" }
python scripts/check_bundle.py $bin "windows-x86_64"
foreach ($flags in @(@('--help'), @('--player-version'), @('--_yt-dlp', '--version'))) {
    & $bin @flags | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Binary check failed: $($flags -join ' ')" }
}

$installDir = "$env:LOCALAPPDATA\Programs\eiga-cli"

New-Item -ItemType Directory -Force -Path $installDir | Out-Null

Copy-Item $bin "$installDir\eiga-cli.exe" -Force

$extDir = Join-Path $env:LOCALAPPDATA "eiga-cli\extensions"
New-Item -ItemType Directory -Force -Path $extDir | Out-Null

Write-Host "Installed to $installDir" -ForegroundColor Green
Write-Host "Extensions directory: $extDir"
Write-Host "Install extensions with: eiga-cli extensions install <path-or-git-url>"
Write-Host "Or point config at an existing checkout, or set extensions_dir in %APPDATA%\eiga-cli\config.json."
Write-Host ""
Write-Host "Add this directory to your PATH:"
Write-Host $installDir
} finally {
    Pop-Location
}

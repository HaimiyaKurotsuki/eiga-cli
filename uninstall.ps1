$ErrorActionPreference = "Stop"

$installDir = "$env:LOCALAPPDATA\Programs\eiga-cli"
$target = Join-Path $installDir "eiga-cli.exe"

Write-Host "Starting uninstallation of eiga-cli..."

if (Test-Path $target) {
    Remove-Item $target -Force
    Write-Host "Removed $target" -ForegroundColor Green
} else {
    Write-Host "Warning: $target was not found." -ForegroundColor Yellow
}

foreach ($name in @("dist", "build")) {
    $path = Join-Path $PSScriptRoot $name
    if (Test-Path $path) {
        Write-Host "Cleaning up local $name directory..."
        Remove-Item $path -Recurse -Force
    }
}

Write-Host ""
Write-Host "Note: if you added $installDir to your PATH manually, remove it from your shell profile if it is no longer needed." -ForegroundColor Yellow
Write-Host "Uninstallation complete!" -ForegroundColor Green

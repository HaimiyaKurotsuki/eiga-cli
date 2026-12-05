# Managed uninstaller for eiga-cli (Windows).
param(
    [switch]$Purge,
    [switch]$Yes,
    [switch]$DryRun,
    [string]$Prefix = "",
    [switch]$Help
)

$ErrorActionPreference = 'Stop'

function Show-Usage {
    @"
Usage: uninstall.ps1 [-Purge] [-Yes] [-DryRun] [-Prefix DIR]

Removes a managed eiga-cli install (binary/shim + app payload + metadata).
By default keeps config, cache, and extensions.

Options:
  -Purge      Also remove config, cache, and extensions
  -Yes        Accepted for scripted use
  -DryRun     Show what would be removed
  -Prefix DIR Use DIR\Programs\eiga-cli (matches install.ps1 -Prefix)
  -Help       Show this help
"@
}

if ($Help) { Show-Usage; exit 0 }

function Write-Warn([string]$Message) { Write-Host "warning: $Message" -ForegroundColor Yellow }
function Remove-PathSafe([string]$Path) {
    if (Test-Path $Path) {
        Write-Host "remove $Path"
        if (-not $DryRun) {
            Remove-Item -Recurse -Force -LiteralPath $Path -ErrorAction SilentlyContinue
        }
    }
}

if ($Prefix) {
    $root = Join-Path $Prefix 'Programs\eiga-cli'
} elseif ($env:EIGA_INSTALL_ROOT) {
    $root = $env:EIGA_INSTALL_ROOT
} else {
    $root = Join-Path $env:LOCALAPPDATA 'Programs\eiga-cli'
}
$exe = Join-Path $root 'eiga-cli.exe'
$cmd = Join-Path $root 'eiga-cli.cmd'
$appDir = Join-Path $root 'app'
$metadataPath = Join-Path $root 'install.json'
$backup = Join-Path $root 'eiga-cli.old.exe'
$configDir = Join-Path $env:APPDATA 'eiga-cli'
$dataDir = Join-Path $env:LOCALAPPDATA 'eiga-cli'
$extensionsDir = Join-Path $dataDir 'extensions'

if (-not (Test-Path $metadataPath) -and -not (Test-Path $exe) -and -not (Test-Path $cmd) -and -not (Test-Path $appDir)) {
    Write-Warn "No managed install metadata found at $metadataPath."
    Write-Warn "If this was a legacy/manual install, only known install files are removed."
}

Remove-PathSafe $exe
Remove-PathSafe $cmd
Remove-PathSafe $backup
Remove-PathSafe $appDir
Remove-PathSafe $metadataPath
Remove-PathSafe (Join-Path $root '.update.lock')
Remove-PathSafe (Join-Path $root '.eiga-apply-update.cmd')

if ($Purge) {
    Remove-PathSafe $configDir
    Remove-PathSafe $dataDir
    Remove-PathSafe $extensionsDir
    Remove-PathSafe $root
} else {
    Write-Host "kept: $configDir"
    Write-Host "kept: $dataDir (cache/extensions)"
}

# Remove root from user PATH.
$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
if ($userPath) {
    $parts = @($userPath.Split(';') | Where-Object { $_ -and $_.Trim() -ne '' -and $_.TrimEnd('\') -ine $root.TrimEnd('\') })
    $newPath = ($parts -join ';')
    if ($newPath -ne $userPath) {
        if (-not $DryRun) { [Environment]::SetEnvironmentVariable('Path', $newPath, 'User') }
        Write-Host "removed $root from user PATH"
    }
}

if (-not $DryRun -and (Test-Path $root)) {
    try {
        $items = Get-ChildItem -Force -LiteralPath $root -ErrorAction SilentlyContinue
        if (-not $items) { Remove-Item -Force -LiteralPath $root -ErrorAction SilentlyContinue }
    } catch { }
}

Write-Host "eiga-cli uninstall complete." -ForegroundColor Green
if (-not $Purge) { Write-Host "Reinstall later; your config/extensions will be reused." }

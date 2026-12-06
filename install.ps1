# Managed installer for eiga-cli (Windows).
# Default: install latest stable release binary.
param(
    [string]$Channel = "",
    [string]$Version = "",
    [string]$Tag = "",
    [string]$Ref = "",
    [string]$Prefix = "",
    [switch]$BuildFromSource,
    [switch]$WithWebview,
    [switch]$AllowBrowserOnly,
    [switch]$NoPathHint,
    [switch]$DryRun,
    [switch]$Yes,
    [switch]$Help
)

$ErrorActionPreference = 'Stop'

function Show-Usage {
    @"
Usage: install.ps1 [options]

Options:
  -Channel binary|source    Install channel (default: binary)
  -Version X.Y.Z            Pin a release version
  -Tag vX.Y.Z               Pin a release tag
  -Ref REF                  Git ref for source channel
  -BuildFromSource          Build PyInstaller binary from this checkout
  -WithWebview              Source/build: install player-webview extra
  -AllowBrowserOnly         -BuildFromSource only: allow a browser-only build
                            (skips the native-webview bundle guard)
  -Prefix DIR               Install under DIR (test/dev)
  -NoPathHint               Do not print PATH instructions
  -DryRun                   Resolve and print actions only
  -Yes                      Accepted for scripted use
  -Help                     Show this help

Environment:
  EIGA_REPO, EIGA_RELEASE_BASE, EIGA_API_BASE, EIGA_INSTALL_ROOT, EIGA_NO_SMOKE=1
"@
}

if ($Help) { Show-Usage; exit 0 }

function Write-Err([string]$Message) { [Console]::Error.WriteLine("error: $Message") }
function Die([string]$Message) { Write-Err $Message; exit 1 }
function Need-Cmd([string]$Name) {
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) { Die "required command not found: $Name" }
}

$repo = if ($env:EIGA_REPO) { $env:EIGA_REPO } else { 'HaimiyaKurotsuki/eiga-cli' }
$apiBase = if ($env:EIGA_API_BASE) { $env:EIGA_API_BASE.TrimEnd('/') } else { 'https://api.github.com' }
$releaseBase = if ($env:EIGA_RELEASE_BASE) { $env:EIGA_RELEASE_BASE.TrimEnd('/') } else { "https://github.com/$repo/releases/download" }

if ($Tag -and -not $Version) { $Version = $Tag.TrimStart('v') }
if ($Version) { $Version = $Version.TrimStart('v'); $Tag = "v$Version" }

$osName = 'windows'
$arch = if ($env:PROCESSOR_ARCHITECTURE -match 'ARM64') { 'aarch64' } else { 'x86_64' }

if ($Prefix) {
    $root = Join-Path $Prefix 'Programs\eiga-cli'
} elseif ($env:EIGA_INSTALL_ROOT) {
    $root = $env:EIGA_INSTALL_ROOT
} else {
    $root = Join-Path $env:LOCALAPPDATA 'Programs\eiga-cli'
}
$appDir = Join-Path $root 'app'
$exe = Join-Path $root 'eiga-cli.exe'
$payload = $exe
$backup = Join-Path $root 'eiga-cli.old.exe'
$metadataPath = Join-Path $root 'install.json'
$configDir = Join-Path $env:APPDATA 'eiga-cli'
$dataDir = Join-Path $env:LOCALAPPDATA 'eiga-cli'
$extensionsDir = Join-Path $dataDir 'extensions'

function Supports-Binary {
    return (($osName -eq 'windows' -or $osName -eq 'linux') -and ($arch -eq 'x86_64' -or $arch -eq 'aarch64'))
}

if (-not $Channel) {
    if ($BuildFromSource) { $Channel = 'binary' }
    elseif (Supports-Binary) { $Channel = 'binary' }
    else { $Channel = 'source' }
}
if ($Channel -ne 'binary' -and $Channel -ne 'source') { Die "-Channel must be 'binary' or 'source'" }
if ($Channel -eq 'binary' -and -not (Supports-Binary) -and -not $BuildFromSource) {
    Die "no binary release is published for $osName/$arch; use -Channel source"
}
if ($Ref -and $Channel -ne 'source') { Die "-Ref is only supported for -Channel source" }
if ($AllowBrowserOnly -and -not $BuildFromSource) {
    Die "-AllowBrowserOnly is only valid with -BuildFromSource"
}
if ($AllowBrowserOnly -and $WithWebview) {
    Die "-AllowBrowserOnly conflicts with -WithWebview"
}

function Get-LatestStableTag {
    $headers = @{ 'User-Agent' = 'eiga-cli-installer'; 'Accept' = 'application/vnd.github+json' }
    try {
        $rel = Invoke-RestMethod -Uri "$apiBase/repos/$repo/releases/latest" -Headers $headers -UseBasicParsing
        if ($rel.tag_name -match '^v\d+\.\d+\.\d+$') { return [string]$rel.tag_name }
    } catch { }
    $rels = Invoke-RestMethod -Uri "$apiBase/repos/$repo/releases?per_page=30" -Headers $headers -UseBasicParsing
    foreach ($r in $rels) {
        if ($r.tag_name -match '^v\d+\.\d+\.\d+$') { return [string]$r.tag_name }
    }
    Die "could not resolve latest stable release tag (set -Version X.Y.Z)"
}

function Write-Metadata([string]$ChannelName, [string]$Ver, [string]$TagName, [string]$RefName, [string]$Commit, [string]$AppPath, [string]$ExePath, $Previous) {
    if (-not $Previous) { $Previous = @{} }
    $obj = [ordered]@{
        schema_version = 1
        channel = $ChannelName
        version = $Ver
        tag = $TagName
        commit = $Commit
        ref = $RefName
        source_url = "https://github.com/$repo"
        app_path = $AppPath
        exe_path = $ExePath
        os = $osName
        arch = $arch
        managed_by = 'install.ps1'
        installed_at = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
        previous = $Previous
    }
    $dir = Split-Path -Parent $metadataPath
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
    $tmp = "$metadataPath.tmp.$PID"
    $obj | ConvertTo-Json -Depth 5 | Set-Content -Path $tmp -Encoding UTF8
    Move-Item -Force -Path $tmp -Destination $metadataPath
}

function Ensure-UserPath([string]$Dir) {
    $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
    if (-not $userPath) { $userPath = '' }
    $parts = @($userPath.Split(';') | Where-Object { $_ -and $_.Trim() -ne '' })
    $has = $false
    foreach ($p in $parts) { if ($p.TrimEnd('\') -ieq $Dir.TrimEnd('\')) { $has = $true; break } }
    if (-not $has) {
        $newPath = if ($userPath.Trim()) { $userPath.TrimEnd(';') + ';' + $Dir } else { $Dir }
        [Environment]::SetEnvironmentVariable('Path', $newPath, 'User')
        return $true
    }
    return $false
}

function Smoke-Test([string]$Bin) {
    if ($env:EIGA_NO_SMOKE -eq '1') { return }
    & $Bin --version | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "smoke test failed: $Bin --version" }
}

function Install-BinaryRelease {
    Need-Cmd curl.exe
    if (-not $Tag) { $Tag = Get-LatestStableTag; $Version = $Tag.TrimStart('v') }
    $asset = "eiga-cli-$Version-windows-$arch.exe"
    $url = "$releaseBase/$Tag/$asset"
    $sumUrl = "$releaseBase/$Tag/SHA256SUMS"

    Write-Host "channel:  binary"
    Write-Host "release:  $Tag"
    Write-Host "asset:    $asset"
    Write-Host "target:   $exe"
    if ($DryRun) { Write-Host "dry-run:  would download $url and verify against $sumUrl"; return }

    New-Item -ItemType Directory -Force -Path $root | Out-Null
    New-Item -ItemType Directory -Force -Path $appDir | Out-Null
    New-Item -ItemType Directory -Force -Path $extensionsDir | Out-Null

    $tmp = Join-Path $appDir ".eiga-cli.download.$PID.exe"
    $sumTmp = Join-Path $appDir ".SHA256SUMS.$PID"
    try {
        Write-Host "Downloading $url"
        Invoke-WebRequest -Uri $url -OutFile $tmp -UseBasicParsing
        Invoke-WebRequest -Uri $sumUrl -OutFile $sumTmp -UseBasicParsing
        $expected = $null
        foreach ($line in Get-Content $sumTmp) {
            $parts = $line.Trim() -split '\s+'
            if ($parts.Count -ge 2) {
                $name = $parts[-1].TrimStart('*')
                if ($name -eq $asset) { $expected = $parts[0].ToLower(); break }
            }
        }
        if (-not $expected) { throw "no checksum entry for $asset in SHA256SUMS" }
        $actual = (Get-FileHash -Algorithm SHA256 -Path $tmp).Hash.ToLower()
        if ($actual -ne $expected) {
            throw "checksum mismatch for $asset`n  expected: $expected`n  actual:   $actual`nThe current install was not changed."
        }
        Smoke-Test $tmp

        $previous = @{}
        if (Test-Path $exe) {
            Copy-Item -Force -Path $exe -Destination $backup
            $previous = @{ version = ''; path = $backup }
        }
        Move-Item -Force -Path $tmp -Destination $exe
        Write-Metadata -ChannelName 'binary' -Ver $Version -TagName $Tag -RefName '' -Commit '' -AppPath $exe -ExePath $exe -Previous $previous
    } finally {
        if (Test-Path $tmp) { Remove-Item -Force $tmp -ErrorAction SilentlyContinue }
        if (Test-Path $sumTmp) { Remove-Item -Force $sumTmp -ErrorAction SilentlyContinue }
    }

    $pathChanged = $false
    if (-not $NoPathHint) { $pathChanged = Ensure-UserPath $root }
    Write-Host "Installed eiga-cli $Version" -ForegroundColor Green
    Write-Host "exe:        $exe"
    Write-Host "extensions: $extensionsDir"
    if ($pathChanged) { Write-Host "Added $root to your user PATH. Open a new terminal to use it." -ForegroundColor Yellow }
    elseif (-not $NoPathHint) { Write-Host "PATH already contains $root" }
}

function Install-Source {
    Need-Cmd git
    Need-Cmd uv
    $refToUse = $Ref
    if (-not $refToUse) {
        if ($Tag) { $refToUse = $Tag } else { $refToUse = Get-LatestStableTag; $Tag = $refToUse; $Version = $refToUse.TrimStart('v') }
    }
    if (-not $Version -and $refToUse -match '^v') { $Version = $refToUse.TrimStart('v'); $Tag = $refToUse }
    if (-not $Version) { $Version = $refToUse }

    Write-Host "channel:  source"
    Write-Host "ref:      $refToUse"
    Write-Host "target:   $appDir"
    if ($DryRun) { Write-Host "dry-run:  would clone/update https://github.com/$repo.git and sync dependencies"; return }

    New-Item -ItemType Directory -Force -Path $root | Out-Null
    New-Item -ItemType Directory -Force -Path $extensionsDir | Out-Null
    if (Test-Path (Join-Path $appDir '.git')) {
        & git -C $appDir fetch --tags --depth 1 origin
        if ($LASTEXITCODE -ne 0) { throw "git fetch failed" }
        & git -C $appDir checkout --force $refToUse
        if ($LASTEXITCODE -ne 0) { throw "git checkout failed" }
    } else {
        if (Test-Path $appDir) { Remove-Item -Recurse -Force $appDir }
        & git clone --depth 1 --branch $refToUse "https://github.com/$repo.git" $appDir
        if ($LASTEXITCODE -ne 0) { throw "git clone failed" }
    }
    $commit = (& git -C $appDir rev-parse HEAD).Trim()

    $syncArgs = @('sync', '--no-dev', '--project', $appDir)
    if ($WithWebview) { $syncArgs += @('--extra', 'player-webview') }
    & uv @syncArgs
    if ($LASTEXITCODE -ne 0) { throw "uv sync failed" }

    $shim = Join-Path $root 'eiga-cli.cmd'
    $venvExe = Join-Path $appDir '.venv\Scripts\eiga-cli.exe'
    "@echo off`r`n`"$venvExe`" %*`r`n" | Set-Content -Path $shim -Encoding ASCII
    # Also create a copy as eiga-cli.exe is not possible for source; keep metadata pointing at .cmd.
    Smoke-Test $shim

    Write-Metadata -ChannelName 'source' -Ver $Version -TagName $Tag -RefName $refToUse -Commit $commit -AppPath $appDir -ExePath $shim -Previous @{}
    $pathChanged = $false
    if (-not $NoPathHint) { $pathChanged = Ensure-UserPath $root }
    Write-Host "Installed eiga-cli $Version (source, $($commit.Substring(0,12)))" -ForegroundColor Green
    Write-Host "exe:        $shim"
    Write-Host "app:        $appDir"
    Write-Host "extensions: $extensionsDir"
    if ($pathChanged) { Write-Host "Added $root to your user PATH. Open a new terminal to use it." -ForegroundColor Yellow }
}

function Install-BuildFromSource {
    Need-Cmd uv
    if (-not (Test-Path 'pyproject.toml') -or -not (Test-Path 'eiga-cli.spec')) {
        Die "-BuildFromSource must be run from the eiga-cli checkout (pyproject.toml not found)"
    }
    $pyproject = Get-Content pyproject.toml -Raw
    $m = [regex]::Match($pyproject, '(?m)^version\s*=\s*"([^"]+)"')
    if (-not $m.Success) { Die "could not read version from pyproject.toml" }
    $Version = $m.Groups[1].Value
    $Tag = "v$Version"
    Write-Host "channel:  binary (built from local source)"
    Write-Host "version:  $Version"
    if ($DryRun) { Write-Host "dry-run:  would run uv sync + pyinstaller and install to $exe"; return }

    if ($AllowBrowserOnly) {
        $env:EIGA_PLAYER_WEBVIEW = '0'
    } else {
        $env:EIGA_PLAYER_WEBVIEW = '1'
    }
    Write-Host "webview:  $($env:EIGA_PLAYER_WEBVIEW) (EIGA_PLAYER_WEBVIEW)"

    $syncArgs = @('sync')
    if ($WithWebview) { $syncArgs += @('--extra', 'player-webview') }
    & uv @syncArgs
    if ($LASTEXITCODE -ne 0) { throw "uv sync failed" }
    & uv run pyinstaller --clean --noconfirm eiga-cli.spec
    if ($LASTEXITCODE -ne 0) { throw "pyinstaller failed" }

    $bin = 'dist\eiga-cli.exe'
    if (-not (Test-Path $bin)) { throw "PyInstaller did not produce $bin" }
    $checkArgs = @($bin, 'windows-x86_64')
    if ($AllowBrowserOnly) { $checkArgs += '--allow-browser-only' }
    & python scripts/check_bundle.py @checkArgs
    if ($LASTEXITCODE -ne 0) { throw "bundle check failed" }
    foreach ($flags in @(@('--help'), @('--version'))) {
        & $bin @flags | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Binary check failed: $($flags -join ' ')" }
    }

    New-Item -ItemType Directory -Force -Path $root | Out-Null
    New-Item -ItemType Directory -Force -Path $extensionsDir | Out-Null
    $previous = @{}
    if (Test-Path $exe) { Copy-Item -Force -Path $exe -Destination $backup; $previous = @{ version = ''; path = $backup } }
    Copy-Item -Force -Path $bin -Destination $exe
    $commit = ''
    if (Get-Command git -ErrorAction SilentlyContinue) {
        try { $commit = (& git rev-parse HEAD).Trim() } catch { $commit = '' }
    }
    Write-Metadata -ChannelName 'binary' -Ver $Version -TagName $Tag -RefName '' -Commit $commit -AppPath $exe -ExePath $exe -Previous $previous
    $pathChanged = $false
    if (-not $NoPathHint) { $pathChanged = Ensure-UserPath $root }
    Write-Host "Installed eiga-cli $Version (local build)" -ForegroundColor Green
    Write-Host "exe:        $exe"
    if ($pathChanged) { Write-Host "Added $root to your user PATH. Open a new terminal to use it." -ForegroundColor Yellow }
}

try {
    Push-Location $PSScriptRoot
} catch { }

try {
    if ($BuildFromSource) {
        Install-BuildFromSource
    } elseif ($Channel -eq 'source') {
        Install-Source
    } else {
        Install-BinaryRelease
    }
} finally {
    try { Pop-Location } catch { }
}

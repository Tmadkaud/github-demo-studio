# Installs (or refreshes) the runtime of the github-demo-video skill.
#   pwsh -File setup.ps1 [-Force] [-SkipCapture]
# Engine (Remotion) and capture (Playwright) dependencies go to %LOCALAPPDATA%\github-demo-studio
# (override: $env:GITHUB_DEMO_ENGINE_HOME). Nothing is written in the skill folder. Each checkout then
# renders from engines\<checkout> (tools/common.py) and runs its own capture scripts (capture/playwright.mjs).
param([switch]$Force, [switch]$SkipCapture)
$ErrorActionPreference = 'Stop'
$skill = Split-Path -Parent $PSScriptRoot
$cache = if ($env:GITHUB_DEMO_ENGINE_HOME) { $env:GITHUB_DEMO_ENGINE_HOME } else { Join-Path $env:LOCALAPPDATA 'github-demo-studio' }
$engine = Join-Path $cache 'engine'
$capture = Join-Path $cache 'capture'
New-Item -ItemType Directory -Force $engine, $capture | Out-Null

function Install-Npm($dir, $label) {
    $stamp = Join-Path $dir '.installed'
    $hash = (Get-FileHash (Join-Path $dir 'package.json')).Hash
    if ($Force -or -not (Test-Path (Join-Path $dir 'node_modules')) -or -not (Test-Path $stamp) -or (Get-Content $stamp) -ne $hash) {
        Write-Host "npm install ($label)..."
        Push-Location $dir
        try { npm install --no-audit --no-fund --loglevel=error; if ($LASTEXITCODE) { throw "npm install failed ($label)" } }
        finally { Pop-Location }
        Set-Content $stamp $hash
    } else { Write-Host "$label : node_modules up to date" }
}

# 1. Engine sources (src, public, render.mjs, package.json) then dependencies.
robocopy (Join-Path $skill 'engine') $engine /E /XD node_modules /NFL /NDL /NJH /NJS /NP | Out-Null
Install-Npm $engine 'engine'
Push-Location $engine
try { npx remotion browser ensure | Out-Null } finally { Pop-Location }

# 2. Capture (Playwright drives the installed Microsoft Edge: no browser download).
if (-not $SkipCapture) {
    robocopy (Join-Path $skill 'capture') $capture *.mjs *.html package.json /NFL /NDL /NJH /NJS /NP | Out-Null
    Install-Npm $capture 'capture'
}

# 3. Python packages used by the tools.
python -m pip install --quiet --disable-pip-version-check numpy pillow imageio-ffmpeg winocr
if ($LASTEXITCODE) { throw 'pip install failed' }

# 4. Checks.
$ffprobe = Join-Path $engine 'node_modules\@remotion\compositor-win32-x64-msvc\ffprobe.exe'
$ok = Test-Path $ffprobe
Write-Host ("ffprobe (Remotion): " + $(if ($ok) { 'OK' } else { 'MISSING' }))
$tok = az account get-access-token --scope https://cognitiveservices.azure.com/.default --query accessToken -o tsv 2>$null
Write-Host ("Azure Speech token (az): " + $(if ($tok) { 'OK' } else { 'MISSING: run az login' }))
Write-Host "Engine: $engine"
Write-Host "Capture: $capture"

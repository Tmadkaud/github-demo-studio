# Installs the Studio from a clone of this repository: the skill and the canvas become visible to the
# GitHub Copilot app (personal skill + user canvas), then the runtime is installed (tools/setup.ps1).
#   powershell -ExecutionPolicy Bypass -File install.ps1 [-Mode link|copy] [-Clone <path>] [-NoSetup]
# link (default): ~/.copilot/skills/github-demo-video and ~/.copilot/extensions/github-demo-studio become
#   junctions to the clone, so the clone's checked-out branch is live (git pull to update).
# copy: plain copies (run install.ps1 again after each git pull).
# Existing folders that are not links are moved to ~/.copilot/github-demo-studio/backups/<date-time>/.
param(
    [ValidateSet('link', 'copy')][string]$Mode = 'link',
    [string]$Clone = $PSScriptRoot,
    [switch]$NoSetup
)
$ErrorActionPreference = 'Stop'
$Clone = (Resolve-Path -LiteralPath $Clone).Path
$copilot = if ($env:COPILOT_HOME) { $env:COPILOT_HOME } else { Join-Path $HOME '.copilot' }
$items = @(
    @{ Src = Join-Path $Clone 'skills\github-demo-video'; Dst = Join-Path $copilot 'skills\github-demo-video' },
    @{ Src = Join-Path $Clone '.github\extensions\github-demo-studio'; Dst = Join-Path $copilot 'extensions\github-demo-studio' }
)
foreach ($i in $items) {
    if (-not (Test-Path -LiteralPath (Join-Path $i.Src 'README.md')) -and -not (Test-Path -LiteralPath (Join-Path $i.Src 'SKILL.md'))) {
        throw "Not found in the clone: $($i.Src)"
    }
}
$backup = Join-Path $copilot ('github-demo-studio\backups\' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
foreach ($i in $items) {
    $existing = Get-Item -LiteralPath $i.Dst -Force -ErrorAction SilentlyContinue
    if ($existing) {
        if ($existing.LinkType) {
            [System.IO.Directory]::Delete($i.Dst, $false)  # removes the link only, never its target
        } else {
            $saved = Join-Path $backup (Split-Path $i.Dst -Leaf)
            New-Item -ItemType Directory -Force $backup | Out-Null
            try { Move-Item -LiteralPath $i.Dst -Destination $saved }
            catch { throw "Cannot move $($i.Dst) (in use?). Close the GitHub Copilot app, then run install.ps1 again. $_" }
            Write-Host "Backup: $saved"
        }
    }
    New-Item -ItemType Directory -Force (Split-Path $i.Dst) | Out-Null
    if ($Mode -eq 'link') {
        New-Item -ItemType Junction -Path $i.Dst -Target $i.Src | Out-Null
        Write-Host "Link: $($i.Dst) -> $($i.Src)"
    } else {
        robocopy $i.Src $i.Dst /E /XD node_modules __pycache__ /XF .source-write.lock /NFL /NDL /NJH /NJS /NP | Out-Null
        if ($LASTEXITCODE -ge 8) { throw "robocopy failed ($LASTEXITCODE): $($i.Src)" }
        Write-Host "Copy: $($i.Src) -> $($i.Dst)"
    }
}
if (-not $NoSetup) { & (Join-Path $Clone 'skills\github-demo-video\tools\setup.ps1') }
Write-Host 'Next: in the GitHub Copilot app, reload the extensions (or restart the app) to load the canvas.'

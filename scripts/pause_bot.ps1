<#
    Toggle the bot's pause switch.

    Flips `logs/PAUSE`. The bot checks for it before every poll, so pausing
    takes effect in under a second and always lands BETWEEN decisions -- never
    between playing a card and reading the result.

    The supervisor (`run_set.py`) checks the same file and holds its stall
    detection while it exists, so a pause of any length will not be mistaken
    for a freeze and recovered from.

    Usage:
        .\pause_bot.ps1              # toggle
        .\pause_bot.ps1 -Pause       # force paused
        .\pause_bot.ps1 -Resume      # force running
        .\pause_bot.ps1 -Status      # report without changing anything

    To put it on a key, see BIND A KEY in the header of this file's companion
    note, or scripts/README-pause.md.
#>
param(
    [switch]$Pause,
    [switch]$Resume,
    [switch]$Status
)

$ErrorActionPreference = 'Stop'
$pauseFile = Join-Path (Split-Path -Parent $PSScriptRoot) "logs\PAUSE"
$logsDir = Split-Path -Parent $pauseFile
if (-not (Test-Path $logsDir)) { New-Item -ItemType Directory -Force -Path $logsDir | Out-Null }

function Test-Paused { Test-Path $pauseFile }

if ($Status) {
    if (Test-Paused) { Write-Host "PAUSED" -ForegroundColor Yellow }
    else { Write-Host "running" -ForegroundColor Green }
    return
}

# Decide the target state, then write it. Toggling reads once and acts once, so
# two fast presses cannot both read "running" and both try to pause.
$target = if ($Pause) { $true } elseif ($Resume) { $false } else { -not (Test-Paused) }

if ($target) {
    Set-Content -Path $pauseFile -Value "paused" -Encoding utf8
    Write-Host "PAUSED -- the bot stops after its current decision." -ForegroundColor Yellow
    Write-Host "Press again to resume. The supervisor will not restart it while paused." -ForegroundColor DarkGray
} else {
    if (Test-Paused) { Remove-Item $pauseFile -Force }
    Write-Host "RESUMED" -ForegroundColor Green
}

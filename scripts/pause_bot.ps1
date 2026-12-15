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

# Debounce. A Windows shortcut hotkey can fire more than once for a single
# press -- measured live on 2026-12-15, four presses each produced a pause and
# an unwanted resume 4-5 seconds later, so the bot never stayed stopped. A
# toggle is the worst shape for that, because the second fire silently undoes
# the first. Within the window, a repeat fire is ignored rather than honoured.
#
# -Pause and -Resume are explicit and always obeyed; only the toggle debounces.
# BOTH directions, which the first version of this got wrong. Debouncing only
# the pause left resume exposed: a press resumed, and the second fire four
# seconds later paused it again, so the switch oscillated and looked dead.
# The stamp is a file of its own because the pause file does not exist while
# running, so there is nothing to read an age from in that half of the cycle.
$DebounceSeconds = 6
$stamp = Join-Path $logsDir ".pause_toggle"
if (-not $Pause -and -not $Resume -and (Test-Path $stamp)) {
    $age = (Get-Date) - (Get-Item $stamp).LastWriteTime
    if ($age.TotalSeconds -lt $DebounceSeconds) {
        $state = if (Test-Paused) { "PAUSED" } else { "running" }
        Write-Host ("still $state -- ignoring a repeat press {0:N1}s after the last one." -f $age.TotalSeconds) -ForegroundColor Yellow
        Write-Host "Wait a moment, then press again." -ForegroundColor DarkGray
        return
    }
}

$target = if ($Pause) { $true } elseif ($Resume) { $false } else { -not (Test-Paused) }

# Stamp honoured TOGGLES only, in either direction, so the next one debounces.
# Not -Pause/-Resume: those are deliberate commands, and stamping them armed
# the debounce against the user's next genuine press for six seconds -- so an
# explicit resume made the following hotkey press do nothing.
if (-not $Pause -and -not $Resume) {
    Set-Content -Path $stamp -Value (Get-Date -Format o) -Encoding utf8
}

if ($target) {
    Set-Content -Path $pauseFile -Value "paused" -Encoding utf8
    Write-Host "PAUSED -- the bot stops after its current decision." -ForegroundColor Yellow
    Write-Host "Press again to resume. The supervisor will not restart it while paused." -ForegroundColor DarkGray
} else {
    if (Test-Paused) { Remove-Item $pauseFile -Force }
    Write-Host "RESUMED" -ForegroundColor Green
}

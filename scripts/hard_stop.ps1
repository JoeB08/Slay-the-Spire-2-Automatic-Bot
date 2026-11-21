# Independent backstop that stops an unattended set at a given time.
#
# The supervisor's own --until already stops the bot and closes the game, and
# it has done that cleanly. This exists for the case where the supervisor
# itself is gone -- it needed recovery three times on 2026-11-20 -- which
# would otherwise leave the bot and the game running past the agreed time.
#
# Usage:  hard_stop.ps1 -StopAt "11:30"
#
# Targets only this project's processes: the supervisor (run_set.py), the bot
# (bot.main) and the game. It never touches any other python process.
param(
    [string]$StopAt = "11:30"
)

$ErrorActionPreference = 'SilentlyContinue'
$log = "C:\Claude STS Bot\sts2_bot\logs\run_set.log"

# Resolve the target to the next occurrence of that clock time.
$target = [DateTime]::ParseExact($StopAt, 'HH:mm', $null)
if ($target -le (Get-Date)) { $target = $target.AddDays(1) }

Add-Content -Path $log -Encoding utf8 `
    -Value ("{0}  hard-stop guard armed for {1}" -f (Get-Date -Format 'MM-dd HH:mm:ss'), $target.ToString('MM-dd HH:mm'))

while ((Get-Date) -lt $target) {
    $remaining = ($target - (Get-Date)).TotalSeconds
    if ($remaining -gt 60) { Start-Sleep -Seconds 60 } else { Start-Sleep -Seconds ([Math]::Max(1, $remaining)) }
}

$killed = @()
foreach ($p in Get-CimInstance Win32_Process -Filter "Name='python.exe'") {
    if ($p.CommandLine -match 'run_set\.py|bot\.main') {
        $killed += "python $($p.ProcessId)"
        Stop-Process -Id $p.ProcessId -Force
    }
}
foreach ($g in Get-Process SlayTheSpire2) {
    $killed += "game $($g.Id)"
    Stop-Process -Id $g.Id -Force
}

$stamp = Get-Date -Format 'MM-dd HH:mm:ss'
if ($killed.Count) {
    $msg = "hard stop at $StopAt -- ended: " + ($killed -join ', ')
} else {
    $msg = "hard stop at $StopAt -- nothing was running; the supervisor had already finished"
}
Add-Content -Path $log -Value "$stamp  $msg" -Encoding utf8

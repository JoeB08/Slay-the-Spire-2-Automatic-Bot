<#
    A global hotkey for the pause switch that does not go through Explorer.

    Windows shortcut hotkeys (the "Shortcut key" box on a .lnk) are registered
    by Explorer, and they stop working for reasons you cannot see: on
    2026-12-15 one worked for two minutes and then fired zero times in 25
    seconds of pressing. The Desktop being inside OneDrive makes it worse --
    sync rewrites the .lnk and the registration goes with it.

    This watches the keys directly with GetAsyncKeyState, so nothing but this
    process has to stay healthy. No install, no AutoHotkey, no admin.

    It also cannot double-fire: it waits for the key to be released before it
    will act again, which the .lnk route could not promise.

    Usage:
        .\pause_hotkey.ps1                 # Ctrl+Alt+F8, until you close it
        .\pause_hotkey.ps1 -Key F9
        .\pause_hotkey.ps1 -NoCtrl -NoAlt  # bare F8

    Leave it running in a terminal while you watch the bot. Ctrl-C stops it.
#>
param(
    [string]$Key = "F8",
    [switch]$NoCtrl,
    [switch]$NoAlt
)

$ErrorActionPreference = 'Stop'
$toggle = Join-Path $PSScriptRoot "pause_bot.ps1"
if (-not (Test-Path $toggle)) { throw "cannot find $toggle" }

Add-Type @"
using System;
using System.Runtime.InteropServices;
public static class Keys {
    [DllImport("user32.dll")] public static extern short GetAsyncKeyState(int vKey);
    public static bool Down(int k) { return (GetAsyncKeyState(k) & 0x8000) != 0; }
}
"@

# F1 is 0x70, and they run consecutively. Done with arithmetic rather than
# [System.Windows.Forms.Keys], which is not loaded in a bare PowerShell and
# throws a terminating type-not-found that `2>$null` does not catch.
if ($Key -match '^[Ff]([1-9]|1[0-2])$') { $vk = 0x6F + [int]$Matches[1] }
else { throw "unrecognised key '$Key' -- use F1 to F12" }
$VK_CONTROL = 0x11; $VK_MENU = 0x12

$combo = @()
if (-not $NoCtrl) { $combo += "Ctrl" }
if (-not $NoAlt)  { $combo += "Alt" }
$combo += $Key
Write-Host ("Listening for {0}. Leave this window open; Ctrl-C to stop." -f ($combo -join "+")) -ForegroundColor Cyan
Write-Host "It toggles the bot's pause switch. Status: " -NoNewline
& $toggle -Status

$wasDown = $false
while ($true) {
    $hit = [Keys]::Down($vk) `
        -and ($NoCtrl -or [Keys]::Down($VK_CONTROL)) `
        -and ($NoAlt  -or [Keys]::Down($VK_MENU))

    if ($hit -and -not $wasDown) {
        # Acts once per press: the release below is what re-arms it, so a held
        # key cannot flip the switch dozens of times.
        & $toggle
        $wasDown = $true
    } elseif (-not [Keys]::Down($vk)) {
        $wasDown = $false
    }
    Start-Sleep -Milliseconds 40
}

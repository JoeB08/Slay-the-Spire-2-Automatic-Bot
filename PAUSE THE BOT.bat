@echo off
REM Toggles the bot's pause switch. Double-click, or bind a key to this file
REM via its shortcut's Properties -> Shortcut key. See scripts/README-pause.md.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\pause_bot.ps1"
timeout /t 1 >nul

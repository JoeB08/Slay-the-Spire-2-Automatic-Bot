# Pausing the bot while you watch

The bot stops **between decisions** when `logs/PAUSE` exists, and resumes the
moment it is gone. It checks before every poll, so pausing takes effect in
under a second and never lands between playing a card and reading the result.

The supervisor (`run_set.py`) checks the same file and **holds its stall
detection** while it exists, so a pause of any length will not be mistaken for
a freeze and recovered from. Without that, anything over `STUCK_MINUTES` (8)
would be read as a frozen bot and restarted.

## Bind it to a key

Windows gives a shortcut a global hotkey, and no extra software is needed.

1. Right-click **`PAUSE THE BOT.bat`** (in the project root) → **Create shortcut**
2. Move the shortcut to your **Desktop** (Windows only honours hotkeys on
   shortcuts kept on the Desktop or in the Start Menu)
3. Right-click the shortcut → **Properties** → click the **Shortcut key** box
4. Press the key you want, for example **F8** — Windows fills in
   `Ctrl + Alt + F8`, which is what you press
5. Set **Run** to **Minimized** so no window flashes up
6. **OK**

That combination now toggles pause from inside the game.

### A press that fires twice

A Windows shortcut hotkey sometimes fires more than once for one press.
Measured live: four presses each produced a pause and an unwanted resume 4-5
seconds later, so the bot never stayed stopped and the switch looked broken.

The toggle ignores a repeat press within 6 seconds, **in either direction**,
so a double-fire is harmless. To resume, wait a moment and press again.
`-Pause` and `-Resume` are explicit and never debounced.

Both directions matter. The first version debounced only the pause, which left
resume exposed: a press resumed the bot and the second fire four seconds later
paused it again, so the switch oscillated and looked dead. The timestamp lives
in `logs/.pause_toggle` rather than on the pause file, because while the bot is
running there is no pause file to read an age from.

### If the hotkey feels sluggish

Windows shortcut hotkeys go through Explorer and can take a beat, especially
with a fullscreen game in front. If that bothers you, [AutoHotkey](https://www.autohotkey.com/)
gives an instant one — a single line in a `.ahk` file:

```autohotkey
F8::Run, "C:\Claude STS Bot\sts2_bot\PAUSE THE BOT.bat",, Hide
```

That is a dependency the project does not otherwise need, so it is a
preference rather than a recommendation.

## From a terminal

```powershell
.\scripts\pause_bot.ps1            # toggle
.\scripts\pause_bot.ps1 -Pause     # force paused
.\scripts\pause_bot.ps1 -Resume    # force running
.\scripts\pause_bot.ps1 -Status    # report, change nothing
```

## What you will see

The decision log gets one `{"event": "paused"}` line and one
`{"event": "resumed"}` line per pause — not one per check — so a long pause
does not bury the run's decisions. The supervisor log says `paused by the
switch -- stall detection held`, which is also what explains the gap when you
read the log the next morning.

## If the bot will not start playing

Check for a stray `logs/PAUSE` left behind from last time:

```powershell
.\scripts\pause_bot.ps1 -Status
```

The file is the entire state, which is the point: nothing is hidden in a
process somewhere. It lives under `logs/`, which the published copy excludes,
so it can never be committed or published by accident.

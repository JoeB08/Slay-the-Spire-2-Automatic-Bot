"""A pause switch for watching the bot play.

Watching a run is how two real bugs were found -- the Sandpit counter and the
Survivor/Ricochet play -- and both needed a closer look at a board that was
about to change. This makes the bot stop between decisions on demand.

A sentinel file, not a signal or a socket, for three reasons:

* anything can toggle it -- a keyboard shortcut, a terminal, a click;
* it survives a bot restart, so a pause is not silently lost when the
  supervisor's recovery relaunches the process mid-pause;
* it is visible. `logs/PAUSE` existing is the whole state, and a stray one
  left behind explains a bot that will not start playing.

It pauses BETWEEN decisions, never inside one. The loop checks before it polls,
so a pause never lands between "card played" and "state read", which would
leave the settle gate reasoning about a board it never saw settle.

**The supervisor must know about this.** `run_set.py` declares a stall when the
decision log stops growing for STUCK_MINUTES (8) and restarts the bot, so
without `is_paused` there too, any pause longer than eight minutes would be
read as a freeze and recovered from.
"""
from __future__ import annotations

import time
from pathlib import Path

# Beside the logs rather than at the project root: the published copy excludes
# `logs/*`, so a pause file can never be committed or published by accident.
PAUSE_FILE = Path(__file__).parent.parent / "logs" / "PAUSE"

# How often to re-check while paused. Fast enough that resuming feels
# immediate, slow enough that a long pause is not a busy-loop.
POLL_SECONDS = 0.1


def is_paused() -> bool:
    """Is the pause switch on? Never raises -- a pause must not break a run."""
    try:
        return PAUSE_FILE.exists()
    except OSError:
        return False


def pause() -> None:
    try:
        PAUSE_FILE.parent.mkdir(parents=True, exist_ok=True)
        PAUSE_FILE.write_text("paused\n", encoding="utf-8")
    except OSError:
        pass


def resume() -> None:
    try:
        PAUSE_FILE.unlink()
    except (OSError, FileNotFoundError):
        pass


def toggle() -> bool:
    """Flip the switch. Returns True if the bot is now paused."""
    if is_paused():
        resume()
        return False
    pause()
    return True


def wait_while_paused(on_pause=None, on_resume=None) -> bool:
    """Block while the switch is on. Returns True if it actually waited.

    `on_pause` and `on_resume` are called once each, not per check, so a long
    pause writes two log lines rather than thousands.
    """
    if not is_paused():
        return False
    if on_pause is not None:
        on_pause()
    while is_paused():
        time.sleep(POLL_SECONDS)
    if on_resume is not None:
        on_resume()
    return True

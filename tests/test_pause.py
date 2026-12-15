"""The watcher's pause switch.

Watching a run is how two real bugs were found -- the Sandpit death counter and
the Survivor/Ricochet play -- and both needed a closer look at a board that was
about to change. The switch stops the bot between decisions on demand.

Two properties matter more than the toggling itself, and each would be a silent
failure:

* **It pauses BETWEEN decisions, never inside one.** The loop checks before it
  polls, so a pause cannot land between "card played" and "state read", which
  would leave the settle gate judging a board it never saw settle.
* **The supervisor must not mistake it for a freeze.** `run_set.py` declares a
  stall when the decision log stops growing for STUCK_MINUTES (8) and restarts
  the bot. A paused bot writes nothing, so without the switch being visible
  there, any pause over eight minutes would be recovered from -- the exact
  opposite of what the watcher asked for.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

from bot import pause

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "run_set.py"


def _redirect(tmp_path, monkeypatch):
    """Point the switch at a temp file so tests never touch the real one."""
    target = tmp_path / "PAUSE"
    monkeypatch.setattr(pause, "PAUSE_FILE", target)
    return target


# --- the switch itself -------------------------------------------------------

def test_absent_file_means_running(tmp_path, monkeypatch):
    _redirect(tmp_path, monkeypatch)
    assert pause.is_paused() is False


def test_pause_then_resume(tmp_path, monkeypatch):
    target = _redirect(tmp_path, monkeypatch)
    pause.pause()
    assert pause.is_paused() is True and target.exists()
    pause.resume()
    assert pause.is_paused() is False and not target.exists()


def test_toggle_reports_the_new_state(tmp_path, monkeypatch):
    _redirect(tmp_path, monkeypatch)
    assert pause.toggle() is True
    assert pause.toggle() is False


def test_resume_when_not_paused_is_harmless(tmp_path, monkeypatch):
    """A stray resume must not raise -- it is bound to a key someone will
    press twice."""
    _redirect(tmp_path, monkeypatch)
    pause.resume()
    assert pause.is_paused() is False


def test_an_unreadable_switch_reads_as_running(tmp_path, monkeypatch):
    """A pause must never break a run. If the check itself fails, the bot keeps
    playing rather than stopping forever."""
    def boom():
        raise OSError("disk gone")
    monkeypatch.setattr(pause, "PAUSE_FILE", type("P", (), {"exists": staticmethod(boom)})())
    assert pause.is_paused() is False


# --- waiting -----------------------------------------------------------------

def test_waiting_does_nothing_when_not_paused(tmp_path, monkeypatch):
    _redirect(tmp_path, monkeypatch)
    assert pause.wait_while_paused() is False


def test_the_callbacks_fire_once_each_not_per_check(tmp_path, monkeypatch):
    """A long pause must write two log lines, not thousands."""
    target = _redirect(tmp_path, monkeypatch)
    pause.pause()
    calls = {"pause": 0, "resume": 0}
    checks = {"n": 0}

    real_exists = target.exists

    def exists_then_resume():
        # Still paused for the first few checks, then the switch goes off.
        checks["n"] += 1
        if checks["n"] > 3:
            return False
        return real_exists()

    monkeypatch.setattr(pause, "PAUSE_FILE",
                        type("P", (), {"exists": staticmethod(exists_then_resume)})())
    monkeypatch.setattr(pause.time, "sleep", lambda _s: None)

    waited = pause.wait_while_paused(
        on_pause=lambda: calls.__setitem__("pause", calls["pause"] + 1),
        on_resume=lambda: calls.__setitem__("resume", calls["resume"] + 1),
    )
    assert waited is True
    assert checks["n"] > 3, "it must have re-checked while paused"
    assert calls == {"pause": 1, "resume": 1}


# --- the supervisor must know ------------------------------------------------

def test_the_supervisor_imports_the_same_switch():
    """One definition of where the sentinel lives. If run_set.py grew its own
    copy of the path, the two could drift and a pause would stop the bot while
    the supervisor restarted it."""
    source = SCRIPT.read_text(encoding="utf-8")
    assert "from bot.pause import is_paused" in source


def test_the_supervisor_holds_stall_detection_while_paused():
    """The failure this prevents: a paused bot writes nothing, the log stops
    growing, and after STUCK_MINUTES the supervisor relaunches it."""
    source = SCRIPT.read_text(encoding="utf-8")
    assert "if paused():" in source
    held = source.split("if paused():", 1)[1].split("static_for", 1)[0]
    assert "last_growth = time.time()" in held, \
        "while paused, the stall clock must be held"


def test_the_pause_file_is_never_published():
    """`logs/*` is excluded from the public copy, so a pause file left behind
    cannot be committed or published.

    Read from the source, not from `pause.PAUSE_FILE`: conftest redirects that
    attribute for every test so none of them can see the developer's live
    switch, which would make this assertion about a temp directory."""
    src = (Path(__file__).resolve().parent.parent / "bot" / "pause.py").read_text(
        encoding="utf-8")
    assert 'parent.parent / "logs" / "PAUSE"' in src


def test_the_loop_checks_the_switch_before_it_polls():
    """Ordering is the property, not merely that the call appears.

    Checked after the poll instead, a pause could land between playing a card
    and reading the result -- leaving the settle gate judging a board it never
    saw settle. Read as an AST rather than as text: a mutation that neutered
    the call to `None and pause.wait_while_paused(...)` left the source
    substring in place and passed a text search, while doing nothing at all.
    """
    import ast

    loop_src = (Path(__file__).resolve().parent.parent / "bot" / "loop.py").read_text(
        encoding="utf-8")
    tree = ast.parse(loop_src)

    run = next(n for n in ast.walk(tree)
               if isinstance(n, ast.FunctionDef) and n.name == "run")
    loop = next(n for n in run.body if isinstance(n, ast.While))

    def is_pause_stmt(node):
        """A bare call to pause.wait_while_paused(...), not one buried in an
        expression that may never evaluate it."""
        return (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
                and isinstance(node.value.func, ast.Attribute)
                and node.value.func.attr == "wait_while_paused")

    def polls_state(node):
        return any(isinstance(c, ast.Attribute) and c.attr == "get_state"
                   for c in ast.walk(node))

    check = next((i for i, n in enumerate(loop.body) if is_pause_stmt(n)), None)
    poll = next((i for i, n in enumerate(loop.body) if polls_state(n)), None)
    assert check is not None, "the loop must consult the pause switch as a statement"
    assert poll is not None
    assert check < poll, "the switch must be checked BEFORE the state is polled"


# --- the hotkey fires more than once ----------------------------------------

def test_the_toggle_script_debounces_a_repeat_press():
    """A Windows shortcut hotkey can fire twice for one press.

    Measured live on 2026-12-15: four presses each produced a pause and an
    unwanted resume 4-5 seconds later, so the bot never stayed stopped. A
    toggle is the worst shape for that, because the second fire silently
    undoes the first and the switch looks broken rather than bouncy.

    Checked by source because the debounce lives in PowerShell: the test suite
    runs on Linux in CI, where the script cannot be executed at all.
    """
    src = (Path(__file__).resolve().parent.parent / "scripts" / "pause_bot.ps1").read_text(
        encoding="utf-8")
    assert "$DebounceSeconds" in src, "the toggle must debounce repeat presses"
    guard = src.split("$DebounceSeconds", 1)[1].split("$target =", 1)[0]
    assert "LastWriteTime" in guard, "the debounce must measure the pause's age"
    assert "-not $Pause -and -not $Resume" in guard, \
        "-Pause and -Resume are explicit and must never be debounced"


def test_the_toggle_script_really_debounces(tmp_path):
    """The behaviour itself, where PowerShell exists to run it."""
    import shutil, subprocess
    ps = shutil.which("powershell") or shutil.which("pwsh")
    if ps is None:
        return  # not Windows; the source check above still applies
    script = Path(__file__).resolve().parent.parent / "scripts" / "pause_bot.ps1"
    run = lambda *a: subprocess.run([ps, "-NoProfile", "-ExecutionPolicy", "Bypass",
                                     "-File", str(script), *a],
                                    capture_output=True, text=True, timeout=60)
    try:
        run("-Resume")
        # Clear the debounce stamp. This test drives the REAL switch, so a
        # recent genuine toggle -- a keypress, the hotkey listener -- leaves a
        # fresh stamp that eats the first press below and fails the test for
        # reasons that have nothing to do with the code.
        stamp = SCRIPT.parent.parent / "logs" / ".pause_toggle"
        if stamp.exists():
            stamp.unlink()
        run()                      # press: pauses
        second = run()             # the double-fire
        assert "ignoring a repeat press" in second.stdout
        assert "PAUSED" in run("-Status").stdout, "the pause must survive a double-fire"
    finally:
        run("-Resume")

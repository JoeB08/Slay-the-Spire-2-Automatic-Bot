"""A slow launch is not a failed launch.

The 2026-11-21 set logged 10 recovery events, and 4 of them printed "restart
FAILED" and then succeeded on the supervisor's next pass 60-80 seconds later --
once immediately after a cooling break. Nothing was wrong: a cold Steam start
can take longer than one wait for the mod API, so the first attempt times out
while the game is still coming up.

That cost a wasted poll cycle each time and, worse, spent the `restarts`
counter that abandons the night at MAX_RESTARTS. The counter has to mean "this
is broken", not "Steam was slow".

Both directions are pinned, because only one is obvious: the retry must rescue
a launch that needed a second attempt, and must NOT paper over a game that is
genuinely never coming up -- that still has to fail, and fail promptly enough
that the outer loop can give up at MAX_RESTARTS.
"""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "run_set.py"


def _load():
    spec = importlib.util.spec_from_file_location("run_set", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rs = _load()


class _Harness:
    """Stands in for the launch machinery and records what was said."""

    def __init__(self, results):
        self.results = list(results)
        self.attempts = 0
        self.closes = 0
        self.said = []

    def install(self, mod):
        mod.start_bot = self._start
        mod.close_game = self._close
        mod.stop_bot = lambda: None
        mod.say = self.said.append
        mod.time.sleep = lambda _s: None
        return self

    def _start(self):
        self.attempts += 1
        return self.results.pop(0) if self.results else False

    def _close(self):
        self.closes += 1


def _fresh(results):
    mod = _load()
    return mod, _Harness(results).install(mod)


def test_a_launch_that_needs_a_second_attempt_succeeds():
    mod, h = _fresh([False, True])
    assert mod.start_with_retry("recover") is True
    assert h.attempts == 2
    assert any("came up on attempt 2" in m for m in h.said)


def test_the_game_is_closed_between_attempts():
    """A game that launched but never answered the API is exactly what needs
    relaunching, so the retry must not just wait again on the same process."""
    mod, h = _fresh([False, True])
    mod.start_with_retry("recover")
    assert h.closes == 1


def test_a_first_attempt_that_works_does_not_retry():
    mod, h = _fresh([True])
    assert mod.start_with_retry("recover") is True
    assert h.attempts == 1
    assert h.closes == 0
    assert not any("retrying" in m for m in h.said)


def test_a_launch_that_never_comes_up_still_fails():
    """The retry must not hide a broken game. This has to return False so the
    caller can count it toward MAX_RESTARTS and abandon the night."""
    mod, h = _fresh([False, False])
    assert mod.start_with_retry("recover") is False
    assert h.attempts == rs.RESTART_ATTEMPTS


def test_recover_reports_success_when_the_retry_rescues_it():
    """The visible symptom being fixed: recover() used to print FAILED for a
    launch that was merely slow."""
    mod, h = _fresh([False, True])
    assert mod.recover("the bot process is gone", 1) is True
    assert any("restart succeeded" in m for m in h.said)
    assert not any("FAILED" in m for m in h.said)


def test_recover_still_reports_a_real_failure():
    mod, h = _fresh([False, False])
    assert mod.recover("the bot process is gone", 1) is False
    assert any("restart FAILED" in m for m in h.said)


def test_the_supervisor_starts_the_bot_before_watching():
    """A cold start must not look like a crash.

    main() used to enter the watch loop without starting anything, assuming
    the bot had been launched separately. When it had not, the first health
    check a full POLL_SECONDS later found nothing and reported "the bot
    process is gone" before recovering -- true, but it reads as a failure, and
    three cold starts on 2026-12-15 each logged one before playing a card.
    """
    source = SCRIPT.read_text(encoding="utf-8")
    head = source.split("def main", 1)[1].split("while True:", 1)[0]
    assert "if not bot_running():" in head, \
        "main() must start the bot before entering the watch loop"
    assert "start_with_retry" in head, \
        "and it must use the retry, since a cold Steam start can outlast one wait"

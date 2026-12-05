"""One summary per run, not one per recording session.

A capture holds every run played while the recorder is up. The 2026-11-21 one
holds an abandoned floor-7 run and then a win to floor 50, and a single
end-of-session summary described only the win -- the abandoned run had no
recorded outcome at all, and the analysis had to re-derive run boundaries from
floor resets by hand, twice.

The timing rule is the one the first live recording taught: the profile's win
counter only moves once the run closes out to the MENU. It still read 3 while
the player sat on a floor-50 event having already cleared the boss, and became
4 at the menu. So a run is summarised on the menu, where the counter is
current, and never earlier.
"""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "shadow_record.py"


def _load():
    spec = importlib.util.spec_from_file_location("shadow_record", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sr = _load()


class _GS:
    """The slice of GameState the tracker reads."""

    def __init__(self, state_type, floor=0, act=0, hp=None, character="The Silent"):
        self.state_type = state_type
        self.floor = floor
        self.act = act
        self.hp = hp
        self._c = character

    @property
    def player(self):
        return {"character": self._c} if self._c else {}

    @property
    def is_combat(self):
        return self.state_type in ("monster", "elite", "boss")


def test_a_session_that_only_saw_the_menu_has_no_run():
    t = sr.RunTracker()
    t.observe(_GS("menu"))
    assert t.live is False, "nothing to describe, so nothing may be written"


def test_an_in_run_state_makes_the_run_live():
    t = sr.RunTracker()
    t.observe(_GS("monster", floor=3, act=1, hp=60))
    assert t.live is True
    assert t.max_floor == 3 and t.last_live_hp == 60


def test_the_menu_does_not_overwrite_the_finishing_hp():
    """The menu carries no HP. Treating it as live put final_hp 0 on a
    confirmed victory -- a win that read like a death."""
    t = sr.RunTracker()
    t.observe(_GS("event", floor=50, act=3, hp=34))
    t.observe(_GS("menu"))
    assert t.last_live_hp == 34 and t.max_floor == 50


def test_a_floor_reset_is_a_restart():
    """A new run begun without the menu in between."""
    t = sr.RunTracker()
    for f in (1, 4, 7):
        t.observe(_GS("monster", floor=f, act=1, hp=20))
    assert t.restarted(_GS("event", floor=1, act=1, hp=70)) is True


def test_climbing_through_an_act_is_not_a_restart():
    """Floor stays monotonic within a run, so only a sharp drop counts --
    otherwise every act transition would split one run into two."""
    t = sr.RunTracker()
    for f in (15, 16, 17):
        t.observe(_GS("monster", floor=f, act=1, hp=50))
    assert t.restarted(_GS("map", floor=18, act=2, hp=50)) is False
    assert t.restarted(_GS("monster", floor=16, act=1, hp=50)) is False


def test_nothing_restarts_before_a_run_is_live():
    t = sr.RunTracker()
    assert t.restarted(_GS("event", floor=1, act=1, hp=70)) is False


def test_the_cleared_boss_floor_survives_to_the_summary():
    t = sr.RunTracker()
    t.observe(_GS("boss", floor=50, act=3, hp=40))
    t.observe(_GS("rewards", floor=50, act=3, hp=40))
    assert t.cleared_boss_floor == 50


def test_entering_a_new_fight_clears_the_cleared_boss():
    """Only the most recent boss can count as cleared."""
    t = sr.RunTracker()
    t.observe(_GS("boss", floor=17, act=1, hp=58))
    t.observe(_GS("rewards", floor=17, act=1, hp=58))
    t.observe(_GS("monster", floor=18, act=2, hp=58))
    assert t.cleared_boss_floor is None


def test_the_next_run_inherits_the_counter_as_its_baseline():
    """Carrying wins_after forward is what makes a per-run delta meaningful
    without a second profile read."""
    sr._poll_profile = lambda: {"total_wins": 4,
                                "characters": [{"id": "SILENT", "total_wins": 4}]}
    first = sr.RunTracker(wins_before=3)
    first.observe(_GS("event", floor=50, act=3, hp=34))
    summary = first.summary()
    assert summary["outcome"] == "victory"
    nxt = sr.RunTracker(wins_before=summary["wins_after"])
    assert nxt.wins_before == 4
    # The same profile now proves nothing for the new run -- correctly.
    nxt.observe(_GS("event", floor=12, act=1, hp=30))
    assert nxt.summary()["outcome"] == "ended"


def test_the_successor_carries_the_counter_forward():
    """The wiring, not just the constructor. A mutation that dropped the
    inheritance passed every test until this existed, because the line sat in
    a closure inside the recording loop."""
    sr._poll_profile = lambda: {"total_wins": 4,
                                "characters": [{"id": "SILENT", "total_wins": 4}]}
    first = sr.RunTracker(wins_before=3)
    first.observe(_GS("event", floor=50, act=3, hp=34))
    summary = first.summary()
    assert summary["wins_after"] == 4
    assert first.successor(summary).wins_before == 4


def test_the_successor_starts_otherwise_clean():
    sr._poll_profile = lambda: None
    first = sr.RunTracker(wins_before=3)
    first.observe(_GS("boss", floor=17, act=1, hp=58))
    nxt = first.successor(first.summary())
    assert nxt.live is False and nxt.max_floor == 0 and nxt.decisions == 0
    assert nxt.cleared_boss_floor is None and nxt.last_live_hp is None

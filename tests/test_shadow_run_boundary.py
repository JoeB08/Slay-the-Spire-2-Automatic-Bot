"""Reconstruction must not read across a run boundary.

Every per-screen reconstruction in `shadow_analyze.py` works out what the human
did by looking *forward*. A capture holds every run played while the recorder
was up -- the 2026-11-21 one holds an abandoned floor-7 run before the win --
so an unguarded lookahead attributes the next run's opening screens to the end
of the previous run. That is a confident wrong answer, not a missing one.

`_map` was guarded when the map comparison was rewritten. The others were not,
and the boundary in that capture turned out to be harmless only by luck: the
dying run ended on an empty hand, so the combat hand-diff happened to produce
nothing. Running the real capture before and after this change gives identical
figures, so these tests are the only thing that demonstrates the guards work --
each uses a boundary that is *not* benign.

Both directions are pinned. A guard that simply refused to look forward would
make everything unclear and quietly destroy the tool's coverage, so each test
has a within-one-run twin that must still reconstruct.
"""
import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "shadow_analyze.py"


def _load():
    spec = importlib.util.spec_from_file_location("shadow_analyze", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sa = _load()


def _rec(screen, floor, act=1, hand=(), **raw):
    payload = {"player": {"hand": [{"name": n, "index": k}
                                   for k, n in enumerate(hand)]}}
    payload.update(raw)
    return {"state": {"state_type": screen, "floor": floor, "act": act},
            "options": {}, "bot_fields": {}, "bot_action": None, "raw": payload}


# --- the forward-scan helpers -------------------------------------------------

def test_next_same_stops_at_a_run_boundary():
    recs = [_rec("shop", 40), _rec("map", 40), _rec("shop", 1)]
    assert sa._next_same(recs, 0, "shop") is None


def test_next_same_still_works_inside_one_run():
    recs = [_rec("shop", 40), _rec("map", 40), _rec("shop", 41)]
    assert sa._next_same(recs, 0, "shop") is recs[2]


def test_next_other_stops_at_a_run_boundary():
    recs = [_rec("rest_site", 40), _rec("monster", 1)]
    assert sa._next_other(recs, 0, "rest_site") is None


def test_next_other_still_works_inside_one_run():
    recs = [_rec("rest_site", 40), _rec("monster", 41)]
    assert sa._next_other(recs, 0, "rest_site") is recs[1]


# --- combat, where the damage would have been worst --------------------------

def test_combat_does_not_read_the_next_run_as_a_card_played():
    """The non-benign version of the real capture's boundary: a run that ends
    mid-fight holding cards, and a new run whose first hand is smaller. The
    hand-diff reads the difference as a card the human played."""
    recs = [_rec("monster", 7, hand=("Strike", "Defend")),
            _rec("monster", 1, hand=("Strike",))]
    human, _ = sa._combat(recs, 0, recs[0])
    assert human is None, "a card 'leaving hand' across runs is not a play"


def test_combat_still_reads_a_play_inside_one_run():
    recs = [_rec("monster", 7, hand=("Strike", "Defend")),
            _rec("monster", 7, hand=("Strike",))]
    human, _ = sa._combat(recs, 0, recs[0])
    assert human == "Defend"


# --- events ------------------------------------------------------------------

def _event(floor, chosen=None, act=1):
    opts = [{"index": 0, "title": "Take the gold", "was_chosen": chosen == 0},
            {"index": 1, "title": "Leave", "was_chosen": chosen == 1}]
    return _rec("event", floor, act=act, event={"options": opts})


def test_the_event_scan_stops_at_a_run_boundary():
    recs = [_event(40), _event(1, chosen=1)]
    human, _ = sa._event(recs, 0, recs[0])
    assert human is None


def test_the_event_scan_still_reads_a_choice_inside_one_run():
    recs = [_event(40), _event(40, chosen=1)]
    human, _ = sa._event(recs, 0, recs[0])
    assert human == "Leave"

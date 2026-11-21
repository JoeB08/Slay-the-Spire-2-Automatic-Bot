"""The shadow recorder's run outcome.

A human-played capture is only worth comparing against if we know whether the
run was won, and the rule is the live recorder's: HP is 0 at game_over whether
the run was won or lost, so it can never be the test. Only the game's own
`total_wins` counter may call a victory -- clearing the final boss is not
enough, because the run then goes to The Architect and a death there leaves a
trace identical to a win.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_recorder():
    spec = importlib.util.spec_from_file_location(
        "shadow_record", ROOT / "scripts" / "shadow_record.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


sr = _load_recorder()


def _summary(monkeypatch_profile, **kw):
    """Build a summary with the profile read stubbed out."""
    sr._poll_profile = lambda: monkeypatch_profile
    args = dict(character="The Silent", wins_at_start=3, max_act=3, max_floor=48,
                last_live_screen="event", last_live_hp=33,
                cleared_boss_floor=48, recorded=10)
    args.update(kw)
    return sr._run_summary(**args)


SILENT_3 = {"total_wins": 3, "characters": [{"id": "SILENT", "total_wins": 3}]}
SILENT_4 = {"total_wins": 4, "characters": [{"id": "SILENT", "total_wins": 4}]}


def test_a_victory_needs_the_counter_to_move():
    s = _summary(SILENT_4)
    assert s["outcome"] == "victory"
    assert s["outcome_source"] == "profile"
    assert s["wins_before"] == 3 and s["wins_after"] == 4


def test_surviving_the_fighting_is_not_a_victory_on_its_own():
    """The Architect case. Boss cleared, rewards taken, an event reached, and
    the counter never moved -- which is what dying at the last step looks
    like. Reported as unconfirmed rather than guessed either way."""
    s = _summary(SILENT_3)
    assert s["outcome"] == "ended"
    assert s["outcome_source"] == "screens"


def test_dying_in_a_fight_is_a_death():
    s = _summary(SILENT_3, last_live_screen="boss")
    assert s["outcome"] == "death"
    assert s["final_hp"] == 0


def test_a_win_with_another_character_is_not_credited():
    """The top-level total moves for any character, so it must not be read
    when the character's own row is present and unchanged."""
    other = {"total_wins": 9,
             "characters": [{"id": "SILENT", "total_wins": 3},
                            {"id": "IRONCLAD", "total_wins": 6}]}
    assert _summary(other)["outcome"] == "ended"


def test_times_won_is_not_the_win_counter():
    """`times_won` lives on card_stats and counts runs won holding that card.
    It moves by about thirty per victory; summing it reads card statistics."""
    bait = {"total_wins": 3,
            "characters": [{"id": "SILENT", "total_wins": 3}],
            "card_stats": [{"id": "BASH", "times_won": 30},
                           {"id": "STRIKE", "times_won": 44}]}
    assert _summary(bait)["outcome"] == "ended"


def test_an_unreadable_profile_cannot_claim_a_win():
    """A profile that will not load leaves the outcome unconfirmed rather than
    stopping the recording or inventing a result."""
    assert _summary(None)["outcome"] == "ended"
    assert _summary(None, last_live_screen="boss")["outcome"] == "death"


def test_cleared_final_boss_means_the_last_floor_reached():
    """A boss cleared on an earlier floor is not the final boss."""
    assert _summary(SILENT_3, cleared_boss_floor=48, max_floor=48)["cleared_final_boss"] is True
    assert _summary(SILENT_3, cleared_boss_floor=33, max_floor=48)["cleared_final_boss"] is False
    assert _summary(SILENT_3, cleared_boss_floor=None)["cleared_final_boss"] is False


def test_the_summary_is_marked_so_the_analyser_skips_it():
    assert _summary(SILENT_3)["kind"] == "run_summary"


def test_a_victory_keeps_the_hp_it_finished_on():
    """The menu carries no HP. Treating it as a live state overwrote the last
    real reading with None and put final_hp 0 on a confirmed victory, which
    reads exactly like a death."""
    s = _summary(SILENT_4, last_live_screen="event", last_live_hp=34)
    assert s["outcome"] == "victory"
    assert s["final_hp"] == 34

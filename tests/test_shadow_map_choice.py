"""Which map node was taken — the human's against the bot's.

`shadow_analyze.py` used to compare the *screen the human landed on* against
the *node type the bot picked*. Those are different vocabularies: an `Unknown`
node resolves to an `event` screen, 6 times out of 6 in the capture checked, so
every one of those read as a disagreement.

It reported **53%** map agreement where comparing nodes properly gives **100%**
on the same capture, and that wrong number was most of the reason routing
looked like a weakness of this bot. It was nearly reported as a finding.

The map payload carries `current_position`, so the node actually moved to is
readable from the next map record instead of inferred from what the screen
became. Two boundaries must stop that lookahead, and both produce a confident
wrong answer rather than a missing one if they are forgotten:

  * a **new act** gets a new map, whose `current_position` is its starting
    node and nowhere the player chose to go;
  * a **new run** -- a capture holds every run played while the recorder was
    up, and the 2026-11-21 one holds an abandoned floor-7 run before the win.

Anything unreadable must come back unclear, never guessed.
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

# The three nodes on offer, as the mod serialises them.
OPTS = [
    {"index": 0, "col": 0, "row": 1, "type": "Monster"},
    {"index": 1, "col": 3, "row": 1, "type": "Unknown"},
    {"index": 2, "col": 5, "row": 1, "type": "RestSite"},
]


def _map_rec(bot_index, act=1, floor=1):
    return {
        "state": {"state_type": "map", "act": act, "floor": floor},
        "options": {"next_options": OPTS},
        "bot_fields": {"index": bot_index},
        "raw": {"map": {"next_options": OPTS,
                        "current_position": {"col": 3, "row": 0, "type": "Ancient"}}},
    }


def _at(col, row, type_, act=1, floor=3):
    """A later map record, showing where the player actually ended up."""
    return {
        "state": {"state_type": "map", "act": act, "floor": floor},
        "options": {"next_options": []},
        "bot_fields": {},
        "raw": {"map": {"next_options": [],
                        "current_position": {"col": col, "row": row, "type": type_}}},
    }


def _fight(act=1, floor=2):
    return {"state": {"state_type": "monster", "act": act, "floor": floor},
            "options": {}, "bot_fields": {}, "raw": {}}


def test_an_unknown_node_and_an_event_screen_are_not_a_disagreement():
    """The original bug. Both sides took the `?` node; it merely turned into an
    event screen, which the old comparison read as the human's choice."""
    recs = [_map_rec(1), _fight(), _at(3, 1, "Unknown")]
    human, bot = sa._map(recs, 0, recs[0])
    assert human == bot == "unknown"


def test_a_real_disagreement_is_still_reported():
    """The mirror: the bot wanted the rest site, the human took the monster."""
    recs = [_map_rec(2), _fight(), _at(0, 1, "Monster")]
    human, bot = sa._map(recs, 0, recs[0])
    assert human == "monster" and bot == "restsite"


def test_the_node_is_found_however_far_ahead_the_next_map_is():
    """A whole fight sits between two map screens, so a short lookahead misses
    most of them -- it left 27 of 39 map decisions unreadable."""
    recs = [_map_rec(0)] + [_fight()] * 20 + [_at(0, 1, "Monster")]
    human, bot = sa._map(recs, 0, recs[0])
    assert human == "monster" and bot == "monster"


def test_the_lookahead_stops_at_a_new_act():
    """A new act's `current_position` is its entry node. Reading across that
    boundary reports the entry node as the human's pick.

    The act-2 entry node here sits at col 0 row 1 *on purpose* -- the same
    coordinates as this map's Monster option. With an entry node that matches
    nothing on offer the comparison comes back unreadable whether or not the
    boundary is honoured, so the test proves nothing; a mutation check caught
    exactly that. Grids repeat, so the collision is realistic as well."""
    recs = [_map_rec(0), _fight(), _at(0, 1, "Monster", act=2, floor=18)]
    human, bot = sa._map(recs, 0, recs[0])
    assert human is None, "an act boundary must leave this unreadable"
    assert bot == "monster"


def test_the_lookahead_stops_at_a_new_run():
    """A capture holds every run played while the recorder was up."""
    recs = [_map_rec(0, floor=7), _fight(floor=7), _at(0, 1, "Monster", floor=1)]
    human, bot = sa._map(recs, 0, recs[0])
    assert human is None, "a run boundary must leave this unreadable"


def test_a_node_that_was_never_on_offer_is_unclear_not_guessed():
    """Position that matches no offered node: say so rather than inventing a
    choice from whatever the position happens to name."""
    recs = [_map_rec(0), _fight(), _at(9, 9, "Treasure")]
    human, _ = sa._map(recs, 0, recs[0])
    assert human is None


def test_no_next_map_record_at_all_is_unclear():
    recs = [_map_rec(0), _fight()]
    human, bot = sa._map(recs, 0, recs[0])
    assert human is None and bot == "monster"

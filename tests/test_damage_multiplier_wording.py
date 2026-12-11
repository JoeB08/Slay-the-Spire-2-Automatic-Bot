"""Read the percentage; don't assume "double".

The game re-worded Tracking from "Weak enemies take double damage from Attacks"
to "...take 50% more damage from Attacks". `_DOUBLE_DAMAGE_RE` stopped matching
it, so `_damage_multiplier` returned 1.0 and the bot was blind to a bonus it
actually had. Tracking appears **1198 times** in the logged runs. The "weak"
branch in that function exists precisely to handle Tracking, so this worked
until a patch changed the wording underneath it.

Assuming 2.0 would now be wrong by half even if the pattern still matched, so
the percentage is parsed out of the text.

The hard part is the sign. "Receive 50% more damage" (Vulnerable, Surrounded)
sits on the *player's own* status list exactly as Tracking does, and means
damage we TAKE -- multiplying our output by it would be backwards. Shrink reads
"your Attacks deal 30% less damage", a reduction valued elsewhere. Wording is
the only separator available, so each is pinned.
"""
from bot.game_state import GameState
from bot.strategy import combat


def _gs(statuses, enemy_statuses=()):
    return GameState({
        "state_type": "monster",
        "run": {"act": 1, "floor": 5, "ascension": 0},
        "battle": {"is_play_phase": True, "enemies": [{
            "entity_id": "E0", "name": "Jaw Worm", "hp": 40, "max_hp": 40,
            "block": 0, "status": list(enemy_statuses), "intents": []}]},
        "player": {"character": "The Silent", "hp": 70, "max_hp": 70, "gold": 0,
                   "energy": 3, "block": 0, "potions": [], "relics": [],
                   "status": list(statuses), "hand": [], "draw_pile": [],
                   "discard_pile": [], "exhaust_pile": []},
    })


TRACKING = {"name": "Tracking",
            "description": "Weak enemies take 50% more damage from Attacks."}
TRACKING_OLD = {"name": "Tracking",
                "description": "Weak enemies take double damage from Attacks."}
WEAK_ON_ENEMY = {"name": "Weak", "description": "Attacks deal 25% less damage for 1 turn."}
VULNERABLE_ON_US = {"name": "Vulnerable",
                    "description": "Receive 50% more damage from Attacks for 2 turns."}
SURROUNDED = {"name": "Surrounded",
              "description": "Receive 50% more damage if attacked from behind."}
SHRINK = {"name": "Shrink",
          "description": "While Shrinker Beetle is alive, your Attacks deal 30% less damage."}


def _mult(statuses, enemy_statuses=()):
    gs = _gs(statuses, enemy_statuses)
    return combat._player_damage_multiplier(gs, gs.enemies[0])


def test_tracking_against_a_weakened_enemy_is_fifty_percent():
    assert _mult([TRACKING], [WEAK_ON_ENEMY]) == 1.5


def test_tracking_against_an_unweakened_enemy_does_nothing():
    """The bonus is conditional on the target, not a flat buff."""
    assert _mult([TRACKING], []) == 1.0


def test_the_old_double_wording_still_doubles():
    """If any card is still phrased that way it must keep working."""
    assert _mult([TRACKING_OLD], [WEAK_ON_ENEMY]) == 2.0


def test_vulnerable_on_us_does_not_raise_our_damage():
    """It is damage we take. It sits on the same status list as Tracking and
    reads "50% more damage", so only the wording separates them."""
    assert _mult([VULNERABLE_ON_US], [WEAK_ON_ENEMY]) == 1.0


def test_surrounded_does_not_raise_our_damage():
    assert _mult([SURROUNDED], [WEAK_ON_ENEMY]) == 1.0


def test_a_damage_reduction_is_not_read_as_a_bonus():
    assert _mult([SHRINK], [WEAK_ON_ENEMY]) == 1.0


def test_no_relevant_status_leaves_damage_alone():
    assert _mult([], [WEAK_ON_ENEMY]) == 1.0


def test_the_percentage_is_read_not_assumed():
    """A different number must give a different multiplier."""
    thirty = {"name": "Mystery", "description": "Weak enemies take 30% more damage from Attacks."}
    assert _mult([thirty], [WEAK_ON_ENEMY]) == 1.3

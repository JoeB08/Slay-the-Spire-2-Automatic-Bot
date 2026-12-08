"""The bot's potion step is a standing decision, not a card choice.

"This potion is worth drinking in this position" re-fires on every snapshot
while the potion stays unspent. Counted as card-choice disagreements, one
becomes dozens, and that has twice produced a wrong headline figure that was
nearly reported as a finding:

  * a single held Gambler's Brew put one boss fight at 2% agreement, where its
    real card-choice figure is 58%;
  * a look at multi-enemy fights read 20% agreement, where the figure with
    potions separated is 48%.

So they get their own bucket, like the leftover-play-vs-hold one, and are
counted **once per position** rather than once per poll -- 119 raw records in
the 2026-11-21 capture collapse to 55 positions.

Dropping them silently would be the other error: the bot wanting to drink in
fights a winning human held through is a real strategic question, and it stays
visible in its own line.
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


def _rec(hp=50, enemy_hp=100, potions=("Gambler's Brew",), hand=("Strike",), floor=33):
    return {
        "state": {"state_type": "boss", "floor": floor, "act": 2},
        "bot_action": "use_potion",
        "bot_fields": {},
        "raw": {
            "player": {"hp": hp,
                       "potions": [{"name": n} for n in potions],
                       "hand": [{"name": n, "index": k} for k, n in enumerate(hand)]},
            "battle": {"enemies": [{"name": "Knowledge Demon", "hp": enemy_hp}]},
        },
    }


def test_the_same_position_polled_twice_is_one_disagreement():
    a, b = _rec(), _rec()
    assert sa._potion_position(a) == sa._potion_position(b)


def test_playing_a_card_does_not_make_it_a_new_position():
    """The hand changes with every card played. Including it would make each
    poll look fresh and defeat the whole collapse."""
    a = _rec(hand=("Strike", "Defend", "Shiv"))
    b = _rec(hand=("Strike",))
    assert sa._potion_position(a) == sa._potion_position(b)


def test_the_fight_moving_on_is_a_new_position():
    """Enemy HP falling is a genuinely different decision: a potion worth
    holding at full HP may be worth drinking near the end."""
    assert sa._potion_position(_rec(enemy_hp=100)) != sa._potion_position(_rec(enemy_hp=40))


def test_taking_damage_is_a_new_position():
    assert sa._potion_position(_rec(hp=50)) != sa._potion_position(_rec(hp=22))


def test_drinking_one_is_a_new_position():
    assert sa._potion_position(_rec(potions=("Gambler's Brew", "Skill Potion"))) \
        != sa._potion_position(_rec(potions=("Skill Potion",)))


def test_a_different_fight_is_a_new_position():
    assert sa._potion_position(_rec(floor=33)) != sa._potion_position(_rec(floor=35))


def test_the_bucket_is_named_as_a_policy_question_not_a_defect():
    """It is not scored against the bot, and not hidden either."""
    assert sa.POTION == "policy:drink-vs-hold"
    assert sa.POTION != sa.STYLISTIC

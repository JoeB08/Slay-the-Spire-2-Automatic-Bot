"""The Act 2 boss kills on a timer, not with damage.

The Insatiable has 321 HP and applies Sandpit -- "In 4 turns, you will be
eaten and die" -- while handing out Frantic Escape: "Get farther away.
Increase Sandpit by 1. Increase the cost of this card by 1." The HP total is
bait; the fight is a survival puzzle. A run reached floor 33 and was eaten
while attacking into it.

Frantic Escape is a *Status* card, so the hand-clog rule would otherwise rank
it as dead weight and discard the only answer.
"""
from __future__ import annotations

from bot.game_state import GameState
from bot.strategy import combat


ESCAPE = {"name": "Frantic Escape", "cost": "1", "type": "Status",
          "can_play": True, "index": 0,
          "description": "Get farther away. Increase Sandpit by 1. "
                         "Increase the cost of this card by 1.",
          "target_type": "Self"}
STRIKE = {"name": "Strike", "cost": "1", "type": "Attack", "can_play": True,
          "index": 1, "description": "Deal 6 damage.", "target_type": "AnyEnemy"}
SOOT = {"name": "Soot", "cost": "0", "type": "Status", "can_play": False,
        "index": 2, "description": "Unplayable.", "target_type": "Self"}


# The wording the game actually uses, which is NOT one template. At 2 or more
# turns it counts down in words; on the final turn it stops giving a number
# and names the enemy instead. Captured from logs/run_20261120_055822.jsonl:
# 27 occurrences of the one-turn form. A fixture that uses the "In N turns"
# text for every value tests a string the game never sends at 1 -- which is
# how the bot shipped a death-clock step that went blind on the only turn
# where it decides anything.
def sandpit_text(amount):
    if amount is not None and amount <= 1:
        return "When The Insatiable takes its turn, you will be eaten and die."
    return "In %d turns, you will be eaten and die." % amount


def _state(sandpit, hand=(ESCAPE, STRIKE, SOOT)):
    status = []
    if sandpit is not None:
        status.append({"name": "Sandpit", "amount": sandpit, "type": "Buff",
                       "text": sandpit_text(sandpit)})
    return GameState({
        "state_type": "boss",
        "run": {"act": 2, "floor": 33, "ascension": 0},
        "player": {"hp": 50, "max_hp": 70, "energy": 3, "block": 0, "status": [],
                   "potions": [], "hand": [dict(c) for c in hand], "draw_pile": [],
                   "discard_pile": [], "exhaust_pile": [],
                   "discard_pile_count": 0, "exhaust_pile_count": 0},
        "battle": {"enemies": [{
            "entity_id": "THE_INSATIABLE_0", "name": "The Insatiable",
            "hp": 321, "max_hp": 321, "block": 0, "status": status,
            "intents": [{"type": "Attack", "label": "12", "title": "", "description": ""}]}]},
    })


def _played(gs):
    action, fields = combat.decide(gs)
    if action != "play_card":
        return action
    return next(c["name"] for c in gs.hand if c["index"] == fields["card_index"])


def test_the_clock_is_detected():
    name, turns = combat._death_clock(_state(4).enemies)
    assert name == "Sandpit" and turns == 4


def test_no_clock_when_the_status_is_absent():
    assert combat._death_clock(_state(None).enemies) is None


BIG_HIT = {"name": "Murder+", "cost": "2", "type": "Attack", "can_play": True,
           "index": 3, "description": "Deal 20 damage.", "target_type": "AnyEnemy"}
POWER = {"name": "Footwork+", "cost": "1", "type": "Power", "can_play": True,
         "index": 4, "description": "Gain 3 Dexterity.", "target_type": "Self"}


def test_the_escape_displaces_a_weak_play():
    """A basic Strike into a 321 HP boss is worth less than a turn alive."""
    assert _played(_state(4)) == "Frantic Escape"


def test_but_never_displaces_real_damage_while_the_clock_has_slack():
    assert _played(_state(4, hand=(ESCAPE, BIG_HIT))) == "Murder+"


def test_and_never_displaces_a_power_while_the_clock_has_slack():
    assert _played(_state(4, hand=(ESCAPE, POWER))) == "Footwork+"


def test_but_the_last_turn_outranks_everything():
    """With the clock about to run out, nothing else matters."""
    assert _played(_state(1, hand=(ESCAPE, BIG_HIT))) == "Frantic Escape"
    assert _played(_state(1, hand=(ESCAPE, POWER))) == "Frantic Escape"


def test_the_escape_card_is_not_counted_as_hand_clog():
    gs = _state(4)
    assert combat._dead_cards_in_hand(gs.hand, gs.enemies) == 1  # Soot only


def test_the_escape_card_is_never_discarded():
    from bot.strategy import cards as card_db
    from bot.strategy import misc_screens as m
    gs = _state(2)
    counts = card_db.deck_tag_counts([c["name"] for c in gs.hand])
    ranks = {c["name"]: m._discard_rank(c, counts, 3, gs.enemies, 0, 0, 0, gs.hand)
             for c in gs.hand}
    assert min(ranks, key=lambda n: ranks[n]) == "Frantic Escape"


def test_malaise_plus_is_recognised_as_a_weak_card():
    r""""Apply X+1 Weak" matched neither \d+ nor X, so Malaise+ was not
    treated as a Weak card and got pointed at the lowest-HP enemy."""
    malaise = {"name": "Malaise+", "cost": "X", "type": "Skill", "can_play": True,
               "description": "Enemy loses X+1 Strength. Apply X+1 Weak. "
                              "Gain 2 Tainted. Exhaust.",
               "target_type": "AnyEnemy"}
    assert combat._card_applies_weak(malaise) is True
    small = {"entity_id": "S", "name": "Small", "hp": 12, "max_hp": 40, "block": 0,
             "status": [], "intents": [{"type": "Attack", "label": "3",
                                        "title": "", "description": ""}]}
    big = {"entity_id": "B", "name": "Big", "hp": 132, "max_hp": 132, "block": 0,
           "status": [], "intents": [{"type": "Attack", "label": "11",
                                      "title": "", "description": ""}]}
    assert combat._choose_target(malaise, [small, big])["entity_id"] == "B"


# --- Knowledge Demon: "choose a card" where every option is a penalty -------

class TestPenaltyChoices:
    """The other Act 2 boss forces a permanent penalty every few turns.

    All options score 0 block and 0 damage, so the mid-combat ranking tied and
    `max()` took whatever the game listed first. A live run took
    Disintegration twice -- 13 self-damage a turn -- and died at floor 33.
    """

    DISINTEGRATION = {"name": "Disintegration",
                      "description": "At the end of your turn, take 6 damage."}
    MIND_ROT = {"name": "Mind Rot", "description": "Draw 1 fewer card each turn."}
    SLOTH = {"name": "Sloth",
             "description": "You cannot play more than 3 cards each turn."}

    def _deck(self, block_cards):
        return GameState({
            "state_type": "boss",
            "run": {"act": 2, "floor": 33, "ascension": 0},
            "player": {"hp": 50, "max_hp": 70, "energy": 3, "block": 0,
                       "status": [], "potions": [], "hand": block_cards,
                       "draw_pile": [], "discard_pile": [], "exhaust_pile": [],
                       "discard_pile_count": 0, "exhaust_pile_count": 0},
            "battle": {"enemies": [{
                "entity_id": "E", "name": "Knowledge Demon", "hp": 379,
                "max_hp": 379, "block": 0, "status": [],
                "intents": [{"type": "Attack", "label": "19",
                             "title": "", "description": ""}]}]},
        })

    NO_BLOCK = [{"name": "Strike", "type": "Attack", "cost": "1",
                 "description": "Deal 6 damage."}]
    ALL_BLOCK = [{"name": "Defend+", "type": "Skill", "cost": "1",
                  "description": "Gain 8 Block."} for _ in range(5)]

    def test_mind_rot_is_the_default_pick(self):
        gs = self._deck(self.NO_BLOCK)
        assert (combat._penalty_cost(self.MIND_ROT, gs)
                < combat._penalty_cost(self.DISINTEGRATION, gs))

    def test_a_play_cap_still_beats_unblockable_bleed(self):
        gs = self._deck(self.NO_BLOCK)
        assert (combat._penalty_cost(self.SLOTH, gs)
                < combat._penalty_cost(self.DISINTEGRATION, gs))

    def test_but_bleed_wins_when_the_deck_really_blocks(self):
        """"The bot should choose damage if it feels like it has enough block."""
        gs = self._deck(self.ALL_BLOCK)
        assert combat._block_per_turn(gs) > 0, "block capacity must be measurable"
        assert (combat._penalty_cost(self.DISINTEGRATION, gs)
                < combat._penalty_cost(self.MIND_ROT, gs))

    def test_block_per_turn_is_actually_wired(self):
        """It silently returned 0.0 while reading a non-existent attribute."""
        assert combat._block_per_turn(self._deck(self.ALL_BLOCK)) > 10
        assert combat._block_per_turn(self._deck(self.NO_BLOCK)) == 0

    def test_ordinary_cards_are_not_penalties(self):
        assert combat._penalty_cost({"name": "Strike",
                                     "description": "Deal 6 damage."}) == 0.0


# --- the final turn, which is the whole fight ---------------------------------

def test_the_last_turn_wording_is_still_a_death_clock():
    """At one turn left the game stops saying "In N turns". The clock must
    still be read, because this is the only turn the escape has to be played."""
    enemy = {"status": [{"name": "Sandpit", "amount": 1, "type": "Buff",
                         "text": sandpit_text(1)}]}
    assert combat._death_clock([enemy]) == ("Sandpit", 1)


def test_escapes_on_the_final_turn_even_with_damage_in_hand():
    """The bug that let The Insatiable eat the bot: at Sandpit 1 it played
    Strike into a 321 HP boss instead of the escape, because the clock was
    never detected and so `last_chance` could not fire."""
    gs = _state(1)
    action, fields = combat._decide(gs)
    played = next((c for c in gs.hand if c["index"] == fields.get("card_index")), None)
    assert action == "play_card"
    assert played is not None and played["name"] == "Frantic Escape"


def test_the_turn_count_comes_from_amount_not_the_sentence():
    """`amount` is the authoritative counter; the sentence is prose that
    changes shape. Where they can both be read, amount wins."""
    enemy = {"status": [{"name": "Sandpit", "amount": 2, "type": "Buff",
                         "text": "In 4 turns, you will be eaten and die."}]}
    assert combat._death_clock([enemy]) == ("Sandpit", 2)


def test_an_ordinary_buff_is_not_a_death_clock():
    """The broadened match must not turn every status into a countdown."""
    for text in ("Deals 4 damage at the end of your turn.",
                 "When this dies, you gain 1 Strength.",
                 "Your attacks deal 25% less damage."):
        enemy = {"status": [{"name": "Whatever", "amount": 3, "text": text}]}
        assert combat._death_clock([enemy]) is None, text


# --- Block is not a substitute for escaping -----------------------------------

def _state_with_piles(sandpit, hand, draw=(), discard=()):
    """Like _state, but with the draw and discard piles filled in. The game
    exposes both as full card lists, which is what makes counting possible."""
    gs = _state(sandpit, hand=hand)
    gs.raw["player"]["draw_pile"] = [dict(c) for c in draw]
    gs.raw["player"]["discard_pile"] = [dict(c) for c in discard]
    gs.raw["player"]["draw_pile_count"] = len(draw)
    gs.raw["player"]["discard_pile_count"] = len(discard)
    return gs


# 14, not 8: DEATH_CLOCK_WEAK_PLAY_BAR is 8.0 and the comparison is `<=`, so a
# Defend for exactly 8 is "weak enough to displace" either way and cannot tell
# the two behaviours apart. A mutation check caught this test passing with the
# old block-crediting code still in place.
BIG_DEFEND = {"name": "Bulwark+", "cost": "1", "type": "Skill", "can_play": True,
              "index": 7, "description": "Gain 14 Block.", "target_type": "Self"}


def test_block_never_outranks_the_escape():
    """Block cannot stop the eating -- when the clock expires we die through
    any amount of it -- so a Defend must never be read as the better use of
    the energy instead of escaping."""
    gs = _state_with_piles(3, hand=(ESCAPE, BIG_DEFEND, SOOT), draw=(ESCAPE,))
    action, fields = combat._decide(gs)
    played = next((c for c in gs.hand if c["index"] == fields.get("card_index")), None)
    assert action == "play_card"
    assert played is not None and played["name"] == "Frantic Escape"


# --- reading the piles --------------------------------------------------------

def test_the_last_escape_is_played_not_held():
    """With no escape in either pile there is nothing to draw, and the hand is
    discarded at end of turn -- so holding it bets the run on a shuffle.

    BIG_HIT, not STRIKE: a 20-damage attack puts `best_alternative` above
    DEATH_CLOCK_WEAK_PLAY_BAR so `worth_displacing` is False. Without that the
    escape is played for the ordinary reason and the test proves nothing --
    a mutation check caught exactly that."""
    gs = _state_with_piles(2, hand=(ESCAPE, BIG_HIT, SOOT), draw=(STRIKE,), discard=(STRIKE,))
    action, fields = combat._decide(gs)
    played = next((c for c in gs.hand if c["index"] == fields.get("card_index")), None)
    assert action == "play_card"
    assert played is not None and played["name"] == "Frantic Escape"


def test_another_escape_in_the_draw_pile_buys_patience():
    """With a replacement still in the deck the clock keeps its slack and real
    damage is the better play -- the point of not escaping every single turn."""
    gs = _state_with_piles(3, hand=(ESCAPE, BIG_HIT, SOOT), draw=(ESCAPE, STRIKE))
    action, fields = combat._decide(gs)
    played = next((c for c in gs.hand if c["index"] == fields.get("card_index")), None)
    assert played is not None and played["name"] != "Frantic Escape"


def test_an_escape_in_the_discard_pile_still_counts():
    """The discard pile is reshuffled into the draw pile, so a card there is
    not lost and does not make this one the last."""
    gs = _state_with_piles(3, hand=(ESCAPE, BIG_HIT, SOOT), discard=(ESCAPE,))
    action, fields = combat._decide(gs)
    played = next((c for c in gs.hand if c["index"] == fields.get("card_index")), None)
    assert played is not None and played["name"] != "Frantic Escape"


def test_the_clock_is_banked_even_with_escapes_left_in_the_deck():
    """This reverses an earlier rule. A strong attack used to win here, on the
    reasoning that a replacement escape in the draw pile kept the clock's
    slack intact. It does not: the escape in hand goes to the discard pile at
    end of turn whether it is played or not, so holding it trades a turn that
    is certain for a draw that is not.

    Both logged deaths ended exactly that way -- clock at 1, no escape in
    hand, 4 and 5 of them stranded in the discard pile against one or two in
    the draw pile. Paired with the clock-3 test above, which still plays the
    attack: 2 is where banking starts, not where the deck runs dry."""
    gs = _state_with_piles(2, hand=(ESCAPE, BIG_HIT, SOOT), draw=(ESCAPE, STRIKE))
    action, fields = combat._decide(gs)
    played = next((c for c in gs.hand if c["index"] == fields.get("card_index")), None)
    assert action == "play_card"
    assert played is not None and played["name"] == "Frantic Escape"


def test_the_last_escape_is_banked_a_turn_earlier():
    """With nothing in either pile there is no reshuffle to wait for, so the
    last escape starts banking one turn sooner than the rest: played at 3,
    where an escape with replacements behind it is not."""
    gs = _state_with_piles(3, hand=(ESCAPE, BIG_HIT, SOOT), draw=(STRIKE,), discard=(STRIKE,))
    action, fields = combat._decide(gs)
    played = next((c for c in gs.hand if c["index"] == fields.get("card_index")), None)
    assert action == "play_card"
    assert played is not None and played["name"] == "Frantic Escape"


def test_the_last_escape_is_held_while_the_clock_has_real_slack():
    """Being the last escape is not on its own a reason to burn it: at 4 turns
    there is time to draw, deal damage, and escape later at the higher cost."""
    gs = _state_with_piles(4, hand=(ESCAPE, BIG_HIT, SOOT), draw=(STRIKE,), discard=(STRIKE,))
    action, fields = combat._decide(gs)
    played = next((c for c in gs.hand if c["index"] == fields.get("card_index")), None)
    assert played is not None and played["name"] == "Murder+"


# --- racing the clock instead of banking it -----------------------------------
#
# From the human win of 2026-11-21 (logs/shadow_matriarch_hunt.jsonl): at clock
# 2 the player held Frantic Escape and attacked The Insatiable from 46 down to
# 7, because a clock of 2 already granted the turn in which lethal was
# near-certain. Banking a turn you do not need costs the tempo that wins the
# race, so damage now gets a say -- but only ever to suppress banking, never on
# the final turn.

def _nearly_dead(gs, hp):
    gs.raw["battle"]["enemies"][0]["hp"] = hp
    return gs


def test_the_clock_is_raced_when_the_fight_ends_inside_it():
    """Clock 2 and a boss that needs MORE than one turn but fewer than two.

    30 HP, not 18: at 18 the estimate clamps to 1.0 turn, which is lethal this
    turn and so cannot tell `turns_left <= clock_turns` from
    `<= clock_turns - 1`. A mutation check caught exactly that. 30 HP gives
    1.5 turns -- the real shape of the human's position, needing the turn the
    clock already grants rather than being lethal right now."""
    gs = _nearly_dead(
        _state_with_piles(2, hand=(ESCAPE, BIG_HIT, SOOT), draw=(ESCAPE,)), 30)
    action, fields = combat._decide(gs)
    played = next((c for c in gs.hand if c["index"] == fields.get("card_index")), None)
    assert action == "play_card"
    assert played is not None and played["name"] == "Murder+"


def test_a_fight_that_outlasts_the_clock_is_still_banked():
    """The mirror: same clock, same hand, a boss far out of reach. Racing it
    loses, so the turn is banked -- which is the run-73 death."""
    gs = _state_with_piles(2, hand=(ESCAPE, BIG_HIT, SOOT), draw=(ESCAPE,))
    action, fields = combat._decide(gs)
    played = next((c for c in gs.hand if c["index"] == fields.get("card_index")), None)
    assert action == "play_card"
    assert played is not None and played["name"] == "Frantic Escape"


def test_the_final_turn_escapes_even_with_the_kill_in_reach():
    """At clock 1 the escape is never skipped. Being wrong about reach here
    kills outright, and `last_chance` must outrank any damage estimate --
    which is optimistic, because it ignores the energy to play the hand."""
    gs = _nearly_dead(
        _state_with_piles(1, hand=(ESCAPE, BIG_HIT, SOOT), draw=(ESCAPE,)), 18)
    action, fields = combat._decide(gs)
    played = next((c for c in gs.hand if c["index"] == fields.get("card_index")), None)
    assert action == "play_card"
    assert played is not None and played["name"] == "Frantic Escape"

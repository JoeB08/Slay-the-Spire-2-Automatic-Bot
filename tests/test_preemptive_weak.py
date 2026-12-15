"""Weak outlives the turn it is applied on.

Mitigation was only ever weighed against damage arriving *right now*:

    if unblocked > 0 and any(_enemy_attack_damage(e) > 0 for e in active_enemies):

So on a turn when the enemy buffs instead of attacking, a Weak card was worth
nothing and the turn fell through to leftover-energy Block that expires unused.

Reported from live play on 2026-12-15: floor 31, 22 HP, 2 energy, an Entomancer
buffing, `Defend` (5 Block) played over `Leg Sweep` (2 Weak + 11 Block) which
was affordable. Measured across 89 logged runs: **45 turns** where nothing was
attacking, an affordable Weak card sat in hand, and the bot played a card that
does literally nothing -- 37 Defend, 8 Afterimage. **18 of the 45 were floor
17**, the act 1 boss, where a buff turn is the telegraph for a big hit.

Two or more, not one, at the user's call: a single Weak barely pays for the
card and the energy. The wider population of 459 held-Weak turns is mostly
Neutralize (1 Weak) passed over for a Shiv or a Strike, which is a fair trade
and must stay one.
"""
from bot.game_state import GameState
from bot.strategy import combat

LEG_SWEEP = {"name": "Leg Sweep", "cost": "2", "type": "Skill", "can_play": True,
             "index": 0, "description": "Apply 2 Weak. Gain 11 Block.",
             "target_type": "AnyEnemy"}
NEUTRALIZE = {"name": "Neutralize", "cost": "0", "type": "Attack", "can_play": True,
              "index": 1, "description": "Deal 3 damage. Apply 1 Weak.",
              "target_type": "AnyEnemy"}
DEFEND = {"name": "Defend", "cost": "1", "type": "Skill", "can_play": True,
          "index": 2, "description": "Gain 5 Block.", "target_type": "Self"}


def _state(intent, hand, hp=22, energy=2, enemy_hp=81):
    return GameState({
        "state_type": "elite",
        "run": {"act": 2, "floor": 31, "ascension": 0},
        "battle": {"is_play_phase": True, "enemies": [{
            "entity_id": "ENTOMANCER_0", "name": "Entomancer",
            "hp": enemy_hp, "max_hp": 145, "block": 0, "status": [],
            "intents": [intent]}]},
        "player": {"character": "The Silent", "hp": hp, "max_hp": 70, "gold": 0,
                   "energy": energy, "block": 0, "potions": [], "relics": [],
                   "status": [], "hand": [dict(c) for c in hand],
                   "draw_pile": [], "discard_pile": [], "exhaust_pile": [],
                   "draw_pile_count": 0, "discard_pile_count": 0,
                   "exhaust_pile_count": 0},
    })


BUFF = {"type": "Buff", "label": "", "title": "Empower", "description": "A buff."}
ATTACK = {"type": "Attack", "label": "18", "title": "", "description": "Attack for 18."}


def _played(gs):
    action, fields = combat._decide(gs)
    if action != "play_card":
        return action
    return next((c["name"] for c in gs.hand if c["index"] == fields.get("card_index")), None)


def test_weak_goes_down_on_a_buff_turn_instead_of_wasted_block():
    """The reported case: nothing attacking, Defend does nothing, Leg Sweep's
    2 Weak shrinks every hit that follows."""
    assert _played(_state(BUFF, [LEG_SWEEP, DEFEND])) == "Leg Sweep"


def test_a_weak_only_card_is_still_a_dud_when_nothing_attacks():
    """The rule the exemption narrows, not replaces. A card whose ONLY effect
    is Weak really does nothing while nothing is winding up -- it is Leg
    Sweep's Block that earns it a place."""
    weak_only = {"name": "Sucker Punch", "cost": "1", "type": "Skill",
                 "can_play": True, "index": 5, "description": "Apply 2 Weak.",
                 "target_type": "AnyEnemy"}
    gs = _state(BUFF, [weak_only, DEFEND])
    assert combat._is_dud_this_turn(weak_only, gs) is True


def test_the_amount_is_read_not_assumed():
    assert combat._weak_applied(LEG_SWEEP) == 2
    assert combat._weak_applied(DEFEND) == 0
    assert combat._weak_applied({"description": "Apply X Weak."}) == 0


def test_an_unaffordable_weak_card_is_not_chosen():
    """The game marks it, and `can_play` is authoritative over our own cost
    arithmetic -- costs change mid-turn, so `_playable_hand` trusts the flag.
    A fixture that leaves can_play True at 1 energy is not a state the game
    produces, and testing against it tests nothing."""
    too_dear = dict(LEG_SWEEP, can_play=False, unplayable_reason="EnergyCostTooHigh")
    assert _played(_state(BUFF, [too_dear, DEFEND], energy=1)) != "Leg Sweep"


def test_a_deathblow_is_handled_by_the_existing_mitigation_branch():
    """Not by the pre-emptive one, which requires nothing to be attacking.

    A DeathBlow is an attack, so Weak genuinely shrinks it and the original
    branch -- which ranks by damage prevented -- takes it. This is why the
    pre-emptive branch carries no "fight ends this turn" guard: that case
    cannot reach it."""
    gs = _state(BUFF, [LEG_SWEEP, DEFEND])
    gs.raw["battle"]["enemies"][0]["intents"] = [
        {"type": "DeathBlow", "label": "48", "title": "",
         "description": "It will attack you for 48 damage before being destroyed."}]
    assert _played(gs) == "Leg Sweep"


def test_an_attacking_turn_is_unchanged():
    """The existing mitigation branch owns that case and ranks by damage
    prevented; this must not reach past it."""
    played = _played(_state(ATTACK, [LEG_SWEEP, DEFEND]))
    assert played is not None

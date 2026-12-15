"""The game renders energy as an image placeholder, not the word.

A card's live text reads "Next turn, gain [silent_energy_icon.png]", so any
pattern matching the *word* energy misses it. `\\benergy\\b` cannot match inside
`silent_energy_icon`: the underscore is a word character, so there is no
boundary on either side.

`_GAINS_ENERGY_RE` already allowed for this. `_UTILITY_TEXT_RE` did not, and
`_is_pure_block` consults it to decide whether a Block card does anything else.
A card giving Block plus energy would therefore be treated as a plain Defend
and skipped whenever nothing needed blocking, throwing the energy away.

**Latent, not observed.** Of the 12 cards logged with the icon in their text --
Sidestep, Tactician, Pounce, Pinpoint, Jackpot, Production and upgrades -- none
also gives Block, so nothing in the recorded runs was misread. This is pinned
because one printing of a Block-plus-energy card would trip it silently.
"""
from bot.strategy import combat

ICON = "[silent_energy_icon.png]"


def test_the_icon_counts_as_energy_utility():
    assert combat._UTILITY_TEXT_RE.search(f"Next turn, gain {ICON}.")


def test_the_word_still_counts():
    assert combat._UTILITY_TEXT_RE.search("Next turn, gain 1 Energy.")


def test_the_other_utility_words_are_unaffected():
    for word in ("Draw 2 cards.", "Gain 3 Dexterity.", "Gain 2 Strength.",
                 "Retain."):
        assert combat._UTILITY_TEXT_RE.search(word), word


def test_a_plain_defend_is_still_not_utility():
    assert not combat._UTILITY_TEXT_RE.search("Gain 5 Block.")


def test_a_block_card_that_also_gives_energy_is_not_pure_block():
    """The failure this prevents: scored as a plain Defend, so skipped when
    nothing needs blocking, and the energy is lost with it."""
    card = {"name": "Hypothetical", "description": f"Gain 6 Block. Gain {ICON}."}
    assert not combat._is_pure_block(card)


def test_a_plain_defend_is_still_pure_block():
    assert combat._is_pure_block({"name": "Defend", "description": "Gain 5 Block."})


# --- a block card that enables something is not a plain Defend ---------------
#
# `_UTILITY_TEXT_RE` had no word for `discard` or `shiv`, so two real cards read
# as plain Defends -- 186 times across the logged runs (124 Survivor, 62 Cloak
# and Dagger). Survivor's discard is the Sly enabler: discarding Ricochet plays
# it for free, which is the Silent's core engine. Reported from live play:
# Survivor and Ricochet in hand against 17 incoming, and the bot played a
# 5-Block Defend over Survivor's 8 Block plus 12 free damage at the same cost.

SURVIVOR = {"name": "Survivor", "description": "Gain 8 Block. Discard 1 card."}
CLOAK = {"name": "Cloak and Dagger",
         "description": "Gain 6 Block. Add 1 Shiv into your Hand."}


def test_a_block_card_that_discards_is_not_pure_block():
    """The discard is what triggers a Sly card for free."""
    assert not combat._is_pure_block(SURVIVOR)


def test_a_block_card_that_makes_a_shiv_is_not_pure_block():
    assert not combat._is_pure_block(CLOAK)


def test_a_block_card_that_draws_is_still_not_pure_block():
    """Backflip was already handled; it must stay handled."""
    assert not combat._is_pure_block(
        {"name": "Backflip", "description": "Gain 5 Block. Draw 2 cards."})


def test_a_real_defend_is_still_pure_block():
    """The whole point of the classification: a Defend does nothing else, so
    skipping it when nothing needs blocking is correct."""
    assert combat._is_pure_block({"name": "Defend", "description": "Gain 5 Block."})
    assert combat._is_pure_block({"name": "Defend+", "description": "Gain 8 Block."})

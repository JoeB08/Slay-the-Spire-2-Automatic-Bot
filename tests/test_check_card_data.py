"""The card-data checker must flag real drift and stay quiet about the rest.

`data/silent_cards.json` was pulled on 2026-08-26 against fast-moving Early
Access, so it needs checking -- but a naive comparison of the file's text
against a live payload's `description` produces false positives, and did: it
was investigated as a stale-data bug and the file turned out to be right.

The file holds **base** values; a payload holds what the game is rendering at
that moment. Murder reads 8, 10 or 30 depending on cards drawn; Precise Cut
reads 5, 4 or 3 because it decreases per card in hand; energy renders as an
image; and the game appends suffixes like "(Hits 0 times)".

So the tests pin both halves: a changed cost or a changed *static* text must
fail, and every legitimate variation must not. A checker that cried wolf would
be worse than none -- it would train us to ignore it.
"""
import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "check_card_data.py"


def _load():
    spec = importlib.util.spec_from_file_location("check_card_data", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ccd = _load()


def _log(tmp_path, cards):
    """A one-record capture holding `cards` in the draw pile."""
    rec = {"raw": {"player": {"draw_pile": cards, "hand": [], "discard_pile": [],
                              "exhaust_pile": []}}}
    path = tmp_path / "run.jsonl"
    path.write_text(json.dumps(rec) + "\n", encoding="utf-8")
    return [str(path)]


def _data(tmp_path, monkeypatch, cards):
    path = tmp_path / "silent_cards.json"
    path.write_text(json.dumps({"cards": cards, "starters": []}), encoding="utf-8")
    monkeypatch.setattr(ccd, "DATA", path)


def test_a_changed_cost_is_drift(tmp_path, monkeypatch):
    _data(tmp_path, monkeypatch, [{"name": "Shiv", "cost": 0, "text": "Deal 4 damage."}])
    logs = _log(tmp_path, [{"name": "Shiv", "cost": "1", "description": "Deal 4 damage."}])
    drift, _ = ccd.check(logs)
    assert any("cost" in d for d in drift)


def test_a_changed_number_alone_is_not_drift(tmp_path, monkeypatch):
    """Numbers cannot be compared at all, so only prose is.

    Strength and Dexterity are added into the *printed* number with nothing in
    the text to say so: Assassinate reads "Deal 10 damage" 183 times with no
    Strength and "Deal 11" at Strength 1; Blur reads "Gain 5 Block" 1353 times
    and "Gain 8" at Dexterity 3. An earlier version compared the numbers and
    reported four cards as stale whose base values were correct -- it had taken
    the latest sighting as truth and some were modifier-inflated.

    The cost of this rule is real and worth stating: a genuine balance patch
    that only changes a number will not be caught here. Catching it would mean
    separating base from modified, which the payload does not support."""
    _data(tmp_path, monkeypatch, [{"name": "Defend", "cost": 1, "text": "Gain 5 Block."}])
    logs = _log(tmp_path, [{"name": "Defend", "cost": "1", "description": "Gain 8 Block."}])
    drift, _ = ccd.check(logs)
    assert not any("text" in d for d in drift)


def test_a_reworded_effect_is_drift(tmp_path, monkeypatch):
    """What the check is actually for: the effect itself changing."""
    _data(tmp_path, monkeypatch, [{"name": "Haze", "cost": 2,
                                   "text": "Sly. Apply 4 Poison to ALL enemies."}])
    logs = _log(tmp_path, [{"name": "Haze", "cost": "2",
                            "description": "Apply 4 Poison and 1 Weak to ALL enemies."}])
    drift, _ = ccd.check(logs)
    assert any("Haze" in d for d in drift)


def test_losing_a_keyword_is_drift(tmp_path, monkeypatch):
    """Sly is load-bearing -- it drives synergy scoring -- so a card losing it
    must not slip through."""
    _data(tmp_path, monkeypatch, [{"name": "Haze", "cost": 2, "text": "Sly. Apply Poison."}])
    logs = _log(tmp_path, [{"name": "Haze", "cost": "2", "description": "Apply Poison."}])
    drift, _ = ccd.check(logs)
    assert any("Haze" in d for d in drift)


def test_the_energy_word_and_the_icon_are_the_same_token(tmp_path, monkeypatch):
    """The file writes "1 Energy" where the game renders an image, including
    mid-sentence ("Costs 1 less Energy")."""
    _data(tmp_path, monkeypatch, [{"name": "Pinpoint", "cost": 2,
          "text": "Deal 15 damage. Costs 1 less Energy for each Skill played this turn."}])
    logs = _log(tmp_path, [{"name": "Pinpoint", "cost": "2",
          "description": "Deal 11 damage. Costs 1 less [silent_energy_icon.png] for each Skill played this turn."}])
    assert ccd.check(logs)[0] == []


def test_an_agreeing_card_is_not_drift(tmp_path, monkeypatch):
    _data(tmp_path, monkeypatch, [{"name": "Defend", "cost": 1, "text": "Gain 5 Block."}])
    logs = _log(tmp_path, [{"name": "Defend", "cost": "1", "description": "Gain 5 Block."}])
    assert ccd.check(logs)[0] == []


def test_a_scaling_card_rendering_its_live_value_is_not_drift(tmp_path, monkeypatch):
    """Murder: base 1, observed at 30 twenty-nine cards into a fight."""
    _data(tmp_path, monkeypatch, [{"name": "Murder", "cost": 2,
          "text": "Deal 1 damage. Deals 1 additional damage for each card drawn this combat."}])
    logs = _log(tmp_path, [{"name": "Murder", "cost": "2",
          "description": "Deal 30 damage. Deals 1 additional damage for each card drawn this combat."}])
    assert ccd.check(logs)[0] == []


def test_a_card_that_scales_downward_is_not_drift(tmp_path, monkeypatch):
    """Precise Cut: base 13, which is the highest it will ever read."""
    _data(tmp_path, monkeypatch, [{"name": "Precise Cut", "cost": 1,
          "text": "Deal 13 damage. Deals 2 less damage for each other card in your Hand."}])
    logs = _log(tmp_path, [{"name": "Precise Cut", "cost": "1",
          "description": "Deal 5 damage. Deals 2 less damage for each other card in your Hand."}])
    assert ccd.check(logs)[0] == []


def test_the_energy_icon_is_not_drift(tmp_path, monkeypatch):
    _data(tmp_path, monkeypatch, [{"name": "Sidestep", "cost": 1,
                                   "text": "Next turn, gain 1 Energy."}])
    logs = _log(tmp_path, [{"name": "Sidestep", "cost": "1",
          "description": "Next turn, gain [silent_energy_icon.png]."}])
    assert ccd.check(logs)[0] == []


def test_a_computed_suffix_is_not_drift(tmp_path, monkeypatch):
    _data(tmp_path, monkeypatch, [{"name": "Finisher", "cost": 1,
          "text": "Deal 6 damage for each Attack already played this turn."}])
    logs = _log(tmp_path, [{"name": "Finisher", "cost": "1",
          "description": "Deal 6 damage for each Attack already played this turn. (Hits 0 times)"}])
    assert ccd.check(logs)[0] == []


def test_a_card_absent_from_the_file_is_not_drift(tmp_path, monkeypatch):
    """Statuses, curses and colourless cards are out of scope by design."""
    _data(tmp_path, monkeypatch, [{"name": "Defend", "cost": 1, "text": "Gain 5 Block."}])
    logs = _log(tmp_path, [{"name": "Defend", "cost": "1", "description": "Gain 5 Block."},
                           {"name": "Burn", "cost": "0", "description": "Unplayable."}])
    assert ccd.check(logs)[0] == []


def test_a_card_never_seen_is_reported_but_does_not_fail(tmp_path, monkeypatch):
    """Only cards that reached a deck are observable, so this cannot tell being
    cut from never offered from never picked. It is a question, not a defect."""
    _data(tmp_path, monkeypatch, [{"name": "Defend", "cost": 1, "text": "Gain 5 Block."},
                                  {"name": "Wraith Form", "cost": 3, "text": "Gain 2 Intangible."}])
    logs = _log(tmp_path, [{"name": "Defend", "cost": "1", "description": "Gain 5 Block."}])
    drift, unseen = ccd.check(logs)
    assert drift == []
    assert unseen == ["Wraith Form"]


def test_an_upgraded_card_is_not_compared_to_its_base(tmp_path, monkeypatch):
    """Upgrades have their own file and their own base values."""
    _data(tmp_path, monkeypatch, [{"name": "Defend", "cost": 1, "text": "Gain 5 Block."}])
    logs = _log(tmp_path, [{"name": "Defend", "cost": "1", "description": "Gain 5 Block."},
                           {"name": "Defend+", "cost": "1", "description": "Gain 8 Block."}])
    assert ccd.check(logs)[0] == []


def test_a_cheaper_cost_than_the_file_is_not_drift(tmp_path, monkeypatch):
    """In-combat effects reduce a card's displayed cost, so a cheaper sighting
    proves nothing. An earlier version flagged eight cards on single sightings
    of 0, every one of which a discount explains."""
    _data(tmp_path, monkeypatch, [{"name": "Pounce", "cost": 2, "text": "Deal 14 damage."}])
    logs = _log(tmp_path, [{"name": "Pounce", "cost": "0", "description": "Deal 14 damage."}])
    drift, _ = ccd.check(logs)
    assert not any("cost" in d for d in drift)


def test_a_dearer_cost_than_the_file_is_drift(tmp_path, monkeypatch):
    """A discount cannot raise a cost, so this direction is reportable."""
    _data(tmp_path, monkeypatch, [{"name": "Outbreak", "cost": 1, "text": "Apply Poison."}])
    logs = _log(tmp_path, [{"name": "Outbreak", "cost": "3", "description": "Apply Poison."}])
    drift, _ = ccd.check(logs)
    assert any("cost" in d for d in drift)


def test_a_newer_log_overrides_an_older_one(tmp_path, monkeypatch):
    """The point of the whole check. Pooling all of history reported no drift
    at all, because a card whose text the game CHANGED still matched how it
    used to read -- and agreement with a four-month-old payload is exactly
    what drift looks like."""
    import os
    _data(tmp_path, monkeypatch, [{"name": "Haze", "cost": 2,
                                   "text": "Sly. Apply 4 Poison to ALL enemies."}])
    old_log = tmp_path / "old.jsonl"
    old_log.write_text(json.dumps({"raw": {"player": {"draw_pile": [
        {"name": "Haze", "cost": "2", "description": "Sly. Apply 4 Poison to ALL enemies."}]}}}) + "\n",
        encoding="utf-8")
    new_log = tmp_path / "new.jsonl"
    new_log.write_text(json.dumps({"raw": {"player": {"draw_pile": [
        {"name": "Haze", "cost": "2", "description": "Apply 4 Poison and 1 Weak to ALL enemies."}]}}}) + "\n",
        encoding="utf-8")
    os.utime(old_log, (1_600_000_000, 1_600_000_000))
    os.utime(new_log, (1_700_000_000, 1_700_000_000))
    drift, _ = ccd.check([str(old_log), str(new_log)])
    assert any("Haze" in d for d in drift), "the newer reading must win"
    # And the other way round: if the newest log agrees, there is no drift.
    os.utime(old_log, (1_800_000_000, 1_800_000_000))
    drift, _ = ccd.check([str(old_log), str(new_log)])
    assert not any("Haze" in d for d in drift)


def test_a_cost_is_only_wrong_if_the_game_usually_disagrees(tmp_path, monkeypatch):
    """Dominant AND dearer. Each half came from a false positive.

    Dearer alone reported Strangle stale on 6 sightings at cost 2 against 1950
    at cost 1 -- cards that raise their own cost put stray values in the data.
    Dominant alone reported Murder, Pounce and Predator, every sighting of
    which was discounted to 0, and Pinpoint, whose own text says it "costs 1
    less for each Skill played this turn".
    """
    _data(tmp_path, monkeypatch, [{"name": "Strangle", "cost": 1, "text": "Deal damage."}])
    cards = [{"name": "Strangle", "cost": "1", "description": "Deal damage."}] * 50
    cards += [{"name": "Strangle", "cost": "2", "description": "Deal damage."}]
    logs = _log(tmp_path, cards)
    drift, _ = ccd.check(logs)
    assert not any("cost" in d for d in drift), "a stray dearer sighting is not drift"


def test_a_cost_the_game_usually_reads_dearer_is_drift(tmp_path, monkeypatch):
    _data(tmp_path, monkeypatch, [{"name": "Outbreak", "cost": 1, "text": "Apply Poison."}])
    cards = [{"name": "Outbreak", "cost": "3", "description": "Apply Poison."}] * 50
    cards += [{"name": "Outbreak", "cost": "1", "description": "Apply Poison."}]
    logs = _log(tmp_path, cards)
    drift, _ = ccd.check(logs)
    assert any("cost" in d for d in drift)


def test_a_card_seen_only_while_discounted_is_not_drift(tmp_path, monkeypatch):
    """Every sighting of Murder, Pounce and Predator was at cost 0."""
    _data(tmp_path, monkeypatch, [{"name": "Pounce", "cost": 2, "text": "Deal damage."}])
    logs = _log(tmp_path, [{"name": "Pounce", "cost": "0", "description": "Deal damage."}] * 40)
    drift, _ = ccd.check(logs)
    assert not any("cost" in d for d in drift)


def test_the_real_data_file_has_no_drift():
    """The live check. After the 2026-12-14 corrections this must stay clean,
    so a future game patch shows up as a failing test rather than quietly
    wrong card scoring."""
    import glob
    root = SCRIPT.parent.parent
    logs = (sorted(glob.glob(str(root / "logs" / "*.jsonl")))
            + sorted(glob.glob(str(root / "logs" / "*.jsonl.gz"))))
    if not logs:
        return
    drift, _ = ccd.check(logs)
    assert drift == [], "card data has drifted from the game:\n  " + "\n  ".join(drift)

"""Has the game drifted away from `data/silent_cards.json`?

The file was pulled on 2026-08-26 and the game is fast-moving Early Access, so
it needs checking against what the game has actually reported. Every logged run
carries authoritative card payloads, so the check needs no new data.

What it does NOT flag, because these differences are correct and reporting them
drowns the real ones (see KNOWLEDGE.md, "Card text"):

* **Scaling cards.** The file holds the base; the payload holds the value right
  now. Murder reads 8, 10 or 30 depending on cards drawn this combat; Precise
  Cut reads 5, 4 or 3 because it *decreases* per card in hand. Investigated as
  a data error once -- the file was right both times.
* **The energy icon.** Live text renders `[silent_energy_icon.png]` where the
  file reads `1 Energy`.
* **Computed suffixes** the game appends: `(Hits 0 times)`, `(Plays 0 Shivs)`,
  `(Gain 0 Block)`.
* **Cards absent from the file.** It is a *Silent* card list: statuses, curses
  and colourless cards are out of scope by design.

What it flags, because each would mean the file is genuinely wrong:

* a **cost** that disagrees,
* a **static text** -- no scaling clause, no icon, no suffix -- that differs.

Cards never seen in play are reported separately and do **not** fail the check.
Only cards that reached a deck are observable here, so "never seen" conflates
three things it cannot tell apart: cut from the game, never offered, and offered
but never picked by the bot's own deck policy. The third is the most likely and
is a question about the bot, not the data.

Usage:
    python scripts/check_card_data.py            # all logs
    python scripts/check_card_data.py --quiet    # exit code only
"""
from __future__ import annotations

import argparse
import glob
import gzip
import io
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DATA = ROOT / "bot" / "strategy" / "data" / "silent_cards.json"

# Numbers in a live payload cannot be compared to the file at all, so they are
# masked out and only the prose is compared.
#
# Strength and Dexterity are added into the *printed* number, with nothing in
# the text to say so: Assassinate reads "Deal 10 damage" 183 times with no
# Strength and "Deal 11" with Strength 1, and Blur reads "Gain 5 Block" 1353
# times and "Gain 8" at Dexterity 3. Cards also scale on board state (Murder by
# cards drawn, Precise Cut by cards in hand), and the game appends computed
# suffixes like "(Hits 0 times)".
#
# An earlier version of this compared the numbers and flagged four cards whose
# base values were correct -- it had taken the most recent sighting as the truth
# and some of those were modifier-inflated. Masking digits catches what actually
# matters, a card whose *effect* was re-worded, and cannot be fooled by any of
# the above.
NUMBERS = re.compile(r"\d+")
SUFFIX = re.compile(r"\s*\((?:Hits|Plays|Gain)[^)]*\)", re.IGNORECASE)
# The file writes "1 Energy"; the game renders an image. Both become one token,
# or every energy card reads as drifted.
ENERGY = re.compile(r"\[[a-z_]*energy[a-z_]*\.png\]|\benergy\b", re.IGNORECASE)
ICON = re.compile(r"\[[a-z_]+\.png\]", re.IGNORECASE)


def prose(text: str) -> str:
    """A card's wording with every live-varying part removed."""
    text = SUFFIX.sub("", text or "")
    text = ENERGY.sub("<energy>", text)
    text = ICON.sub("<icon>", text)
    text = NUMBERS.sub("#", text)
    text = " ".join(text.split()).strip().lower()
    # The icon carries its own quantity, so the file's "1 Energy" and the
    # game's "[silent_energy_icon.png]" differ by a leading number as well as
    # the word. Collapse both to one token.
    text = text.replace("# <energy>", "<energy>")
    return text


def _iter_logs(paths: list[str]):
    for path in paths:
        opener = (lambda p: gzip.open(p, "rt", encoding="utf-8", errors="replace")) \
            if path.endswith(".gz") else \
            (lambda p: io.open(p, encoding="utf-8", errors="replace"))
        with opener(path) as handle:
            for line in handle:
                if '"name"' not in line:
                    continue
                try:
                    yield json.loads(line)
                except ValueError:
                    continue


def observed(paths: list[str]) -> dict[str, Counter]:
    """Each base card's texts **as most recently seen**.

    Oldest log first, and a newer log's readings replace an older log's for that
    card. Pooling all of history instead was the first version of this, and it
    reported no drift at all: a card whose text the game has *changed* still
    matched, because the file agreed with how it used to read. Agreement with a
    four-month-old payload is exactly what drift looks like.
    """
    latest: dict[str, Counter] = {}
    for path in sorted(paths, key=lambda p: (os.path.getmtime(p), p)):
        here: dict[str, Counter] = defaultdict(Counter)
        for rec in _iter_logs([path]):
            player = (rec.get("raw") or {}).get("player") or {}
            for pile in ("hand", "draw_pile", "discard_pile", "exhaust_pile"):
                for card in player.get(pile) or []:
                    if not isinstance(card, dict):
                        continue
                    name = card.get("name")
                    # Upgrades have their own file and their own base values.
                    if not name or name.endswith("+"):
                        continue
                    here[name][(str(card.get("cost")), card.get("description") or "")] += 1
        latest.update(here)
    return latest


def check(paths: list[str]) -> tuple[list[str], list[str]]:
    """(drift, unseen). Only `drift` means the file is wrong."""
    data = json.loads(DATA.read_text(encoding="utf-8"))
    static = {c["name"]: c for c in data["cards"] + data["starters"]}
    seen = observed(paths)
    problems: list[str] = []

    for name, variants in sorted(seen.items()):
        entry = static.get(name)
        if entry is None:
            continue  # not a Silent card, or not in scope -- see the docstring
        # Cost is checked in one direction only. In-combat effects *reduce* a
        # card's displayed cost (Pinpoint costs 1 less per Skill played; Pounce
        # makes the next Skill free), so seeing a cheaper cost than the file
        # says proves nothing -- an earlier version of this flagged eight cards
        # on single sightings of 0, every one of which a discount explains.
        # A cost *higher* than the file cannot come from a discount, so that is
        # the only direction worth reporting. A card that raises its own cost
        # (Frantic Escape, "Increase the cost of this card by 1") can still
        # produce a false positive here, so the message says what to check.
        # The dominant reading, not merely a sighting. Strangle was reported
        # stale on 6 sightings at cost 2 against 1950 at cost 1 -- cards that
        # raise their own cost (Frantic Escape) and one-off effects put stray
        # values in the data, so a cost is only wrong if the game usually
        # disagrees with the file.
        costs: Counter = Counter()
        for cost, _ in variants:
            if cost.isdigit():
                costs[int(cost)] += variants[(cost, _)]
        file_cost = entry.get("cost")
        if costs and isinstance(file_cost, int):
            usual, _count = costs.most_common(1)[0]
            # Dominant AND dearer. Both halves are needed and each was learned
            # from a false positive:
            #   * dearer alone reported Strangle on 6 sightings at 2 against
            #     1950 at 1 -- cards that raise their own cost put stray values
            #     in the data;
            #   * dominant alone reported Murder, Pounce and Predator, every
            #     sighting of which was discounted to 0, and Pinpoint, which
            #     says outright that it "costs 1 less for each Skill played".
            # The cost of this, as with numbers: a patch that *lowers* a cost
            # cannot be told from a discount and will not be caught.
            if usual > file_cost:
                problems.append(
                    "cost: %s is %s in the file but reads %s in %d of %d sightings "
                    "-- a discount cannot raise a cost"
                    % (name, file_cost, usual, costs[usual], sum(costs.values()))
                )
        file_text = (entry.get("text") or "").strip()
        live_texts = {desc.strip() for _, desc in variants if desc}
        if not live_texts:
            continue
        if prose(file_text) in {prose(t) for t in live_texts}:
            continue
        problems.append(
            "text: %s\n      file: %s\n      game: %s"
            % (name, file_text, sorted(live_texts)[0])
        )

    unseen = [name for name in sorted(static) if name not in seen]
    return problems, unseen


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--quiet", action="store_true", help="exit code only")
    ap.add_argument("logs", nargs="*", help="log files (default: logs/ and archives)")
    args = ap.parse_args()

    paths = args.logs or (
        sorted(glob.glob(str(ROOT / "logs" / "*.jsonl")))
        + sorted(glob.glob(str(ROOT / "logs" / "*.jsonl.gz")))
        + sorted(glob.glob(str(ROOT / "stats" / "archive" / "*" / "*.jsonl.gz")))
    )
    if not paths:
        if not args.quiet:
            print("no logs to check against")
        return 0

    problems, unseen = check(paths)
    if not args.quiet:
        print("checked %s against %d log file(s)" % (os.path.basename(str(DATA)), len(paths)))
        if not problems:
            print("no drift: costs and static texts all agree")
        for problem in problems:
            print("  " + problem)
        if unseen:
            print("\n%d card(s) never seen in play. NOT a failure -- only cards that"
                  % len(unseen))
            print("reached a deck are observable, so this cannot tell being cut from")
            print("never offered from never picked by the bot's deck policy:")
            print("  " + ", ".join(unseen))
    # Only real drift fails. An unseen card is a question, not a defect.
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())

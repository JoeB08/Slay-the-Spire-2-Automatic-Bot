"""Watch a *human-played* run and record what the bot would have done.

Read-only: this polls `GET /api/v1/singleplayer` and never posts an action. It
deliberately uses `requests.get` directly rather than `ApiClient`, which has a
`post_action` method -- there is no code path here that can act.

Read-only is **not** the same as harmless. The mod serialises the entire game
state on every GET, so polling too hard starves the game: a human player hit a
locked shop screen twice, and it cleared the instant this stopped. Hence the
adaptive rate below, and the sleep on every path out of the loop.

At every decision point it records three things:
  * the screen and the options actually on offer,
  * what the bot's own strategy would have chosen (`loop._dispatch`), and
  * the raw state, so `shadow_analyze.py` can reconstruct what *you* chose by
    diffing against the next recorded state.

Usage (stop the bot first -- two things driving one game fight each other):
    python scripts/shadow_record.py
    python scripts/shadow_record.py --out logs/my_run.jsonl

Ctrl-C to stop. Then:
    python scripts/shadow_analyze.py logs/shadow_<timestamp>.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot import deck_memory  # noqa: E402
from bot.run_recorder import wins_from_profile  # noqa: E402
from bot.game_state import GameState  # noqa: E402
from bot.loop import (  # noqa: E402
    _available_options,
    _combat_detail,
    _decision_fingerprint,
    _dispatch,
    _summary,
)

API_URL = "http://localhost:15526/api/v1/singleplayer"
# The game's own win counter. Read directly rather than through ApiClient for
# the same reason as the state URL: ApiClient can post actions and this file
# must have no code path that acts.
PROFILE_URL = "http://localhost:15526/api/v1/profile"

# Polling is not free. The mod serialises the whole game state on every GET,
# and at 0.4s that was enough to lock up the shop screen for a human player --
# twice, reproducibly, and it cleared the moment the recorder stopped. So the
# rate is adaptive: fast during combat, where states change quickly and the
# granularity is the whole point, and slow everywhere else, where the screen
# sits still and one snapshot per change is all the analysis needs.
POLL_SECONDS = 0.4          # combat
SLOW_POLL_SECONDS = 2.5     # map, events, rewards
IDLE_POLL_SECONDS = 5.0     # shop, rest site -- the screens that actually locked up
FAST_SCREENS = {"monster", "elite", "boss", "hand_select", "card_select"}
# Normally a shop's contents don't change while you browse, and a purchase
# leaves a permanent mark (`is_stocked` flips false and stays false), so entry
# and exit snapshots are enough to reconstruct what was bought. This is the
# screen a human found locked twice, hence the heavy back-off.
#
# The exception is a restocking relic (the Courier replaces each card you buy),
# where the shelf genuinely changes mid-visit and a 5s gap could miss an item
# appearing and being bought. Detected from relic text rather than a name, so
# an equivalent relic counts too.
IDLE_SCREENS = {"shop", "rest_site"}
_RESTOCK_HINTS = ("restock", "replaces it", "replace it", "new card")


def _shop_restocks(gs) -> bool:
    for relic in gs.relics:
        text = (relic.get("description") or "").lower()
        if any(h in text for h in _RESTOCK_HINTS):
            return True
    return False

# Screens where a choice is actually being made. Everything else (loading,
# animations, the enemy's phase) is noise for this purpose.
DECISION_SCREENS = {
    "monster", "elite", "boss", "hand_select", "card_select", "card_reward",
    "rewards", "map", "event", "rest_site", "shop", "treasure",
    "relic_select", "bundle_select", "crystal_sphere",
}


def _poll() -> dict | None:
    try:
        r = requests.get(API_URL, timeout=3)
        r.raise_for_status()
        return r.json()
    except (requests.RequestException, ValueError):
        return None


def _poll_profile() -> dict | None:
    """The save profile, or None. Never raises -- a profile that cannot be read
    must not stop a recording, it only leaves the outcome unconfirmed."""
    try:
        r = requests.get(PROFILE_URL, timeout=3)
        r.raise_for_status()
        return r.json()
    except (requests.RequestException, ValueError):
        return None


class RunTracker:
    """Per-run outcome state.

    One summary per *session* described only whichever run happened to be last.
    A capture spans every run played while the recorder is up -- the 2026-11-21
    one holds an abandoned floor-7 run and then a win to floor 50 -- so the
    abandoned run had no recorded outcome at all and the analysis had to
    re-derive run boundaries from floor resets by hand, twice.

    `live` is what distinguishes "no run yet" from "a run is under way": a
    session that only ever saw the menu has nothing to describe, and writing
    "ended" for it puts a verdict on a recording that never started.
    """

    def __init__(self, wins_before=None):
        self.wins_before = wins_before
        self.character = None
        self.max_act = 0
        self.max_floor = 0
        self.last_live_screen = None
        self.last_live_hp = None
        self.last_combat = None
        self.cleared_boss_floor = None
        self.live = False
        self.decisions = 0

    def observe(self, gs) -> None:
        if self.character is None and gs.player.get("character"):
            self.character = gs.player.get("character")
        # The live recorder's guard, and for the same reason: `menu` carries no
        # floor or HP, so treating it as a live state overwrites the last real
        # reading with None. That put final_hp 0 on a confirmed victory the
        # first time this ran -- a win that read like a death.
        if gs.state_type not in ("menu", "game_over") and (gs.floor or 0) > 0:
            self.live = True
            self.max_act = max(self.max_act, gs.act or 0)
            self.max_floor = max(self.max_floor, gs.floor or 0)
            self.last_live_screen = gs.state_type
            self.last_live_hp = gs.hp
        # A rewards screen on the floor of the boss just fought is proof the
        # boss died rather than the player. Entering any new fight clears it,
        # so only the most recent boss can count.
        if gs.is_combat:
            self.cleared_boss_floor = None
            self.last_combat = {"state_type": gs.state_type, "floor": gs.floor}
        elif (gs.state_type == "rewards" and self.last_combat
                and self.last_combat.get("state_type") == "boss"
                and self.last_combat.get("floor") == gs.floor):
            self.cleared_boss_floor = gs.floor

    def restarted(self, gs) -> bool:
        """Has a *new* run begun without the menu in between?

        The floor resetting is the signal. A sharp drop rather than any drop,
        because act transitions and the odd payload keep floor monotonic within
        a run.
        """
        # No `self.live` term: before a run is live `max_floor` is 0, so the
        # comparison below is against -2 and can never be true. A mutation
        # check showed the guard made no difference, which is the honest
        # reason to leave it out rather than keep it for reassurance.
        return (gs.floor or 0) > 0 and (gs.floor or 0) < self.max_floor - 2

    def successor(self, summary: dict) -> "RunTracker":
        """The tracker for the next run, baselined on this one's result.

        Carrying `wins_after` forward is what makes the next run's delta
        meaningful without a second profile read. This is a method rather than
        a line in the recording loop because a mutation check found that line
        untested -- it sat in a closure no test could reach.
        """
        return RunTracker(wins_before=summary.get("wins_after"))

    def summary(self) -> dict:
        return _run_summary(
            self.character, self.wins_before, self.max_act, self.max_floor,
            self.last_live_screen, self.last_live_hp, self.cleared_boss_floor,
            self.decisions,
        )


# `kind` marks this apart from the decision records. shadow_analyze.py skips
# any record carrying it, so older captures (which have no summary) and newer
# ones both read correctly.
RUN_SUMMARY_KIND = "run_summary"


def _run_summary(character, wins_at_start, max_act, max_floor,
                 last_live_screen, last_live_hp, cleared_boss_floor, recorded) -> dict:
    """Decide the run's outcome the way bot/run_recorder.py does.

    hp is 0 at game_over whether the run was won or lost, so it can never be
    the test -- the live recorder filed 290 runs as deaths for exactly that
    reason, including a victory. Only the profile counter may call a win.
    """
    wins_now = wins_from_profile(_poll_profile(), character)
    died = last_live_screen in ("monster", "elite", "boss")
    if (wins_at_start is not None and wins_now is not None
            and wins_now > wins_at_start):
        outcome, source = "victory", "profile"
    elif died:
        outcome, source = "death", "screens"
    else:
        # Survived the fighting but unconfirmed. Undercounting a win is
        # recoverable; inventing one quietly corrupts the metric.
        outcome, source = "ended", "screens"
    return {
        "kind": RUN_SUMMARY_KIND,
        "ts": time.time(),
        "character": character,
        "outcome": outcome,
        "outcome_source": source,
        "wins_before": wins_at_start,
        "wins_after": wins_now,
        "cleared_final_boss": (cleared_boss_floor is not None
                               and cleared_boss_floor == max_floor),
        "act_reached": max_act,
        "floor_reached": max_floor,
        "final_hp": 0 if died else (last_live_hp or 0),
        "decision_points": recorded,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Record a human run + the bot's shadow decisions")
    parser.add_argument("--out", default=None, help="output .jsonl (default: logs/shadow_<timestamp>.jsonl)")
    args = parser.parse_args()

    out = Path(args.out) if args.out else (
        Path(__file__).resolve().parent.parent / "logs" /
        f"shadow_{datetime.now():%Y%m%d_%H%M%S}.jsonl"
    )
    out.parent.mkdir(exist_ok=True)

    print(f"[shadow] recording to {out}")
    print("[shadow] read-only -- this never sends an action. Ctrl-C to stop.")

    deck_memory.load()
    last_fp = None
    recorded = 0

    # Outcome tracking. The rule is the live recorder's and is deliberately
    # strict: only the game's own counter may call a win. Clearing the final
    # boss is NOT enough -- the run then goes to The Architect, which can kill
    # you, and a death there leaves a trace identical to a victory (boss
    # cleared, rewards taken, event reached, then hp 0 either way). Inference
    # can separate a death from a non-death; it cannot separate a win from
    # dying at the last step, so it is not allowed to try.
    run = RunTracker()
    runs_written = 0

    def finish_run(why: str) -> None:
        """Write the run's summary and start a fresh tracker.

        The win counter only moves once the run closes out to the MENU -- it
        still read 3 while a player sat on a floor-50 event having already
        cleared the boss, and became 4 at the menu. So this is called on the
        menu, where the profile is current, and the next run inherits that
        reading as its baseline rather than costing another profile read.
        """
        nonlocal run, runs_written
        if not run.live:
            return
        summary = run.summary()
        summary["ended_by"] = why
        with open(out, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(summary, default=str) + chr(10))
        runs_written += 1
        print(f"[shadow] run {runs_written}: {summary['outcome']} "
              f"({summary['outcome_source']}), floor {summary['floor_reached']}, "
              f"cleared_final_boss={summary['cleared_final_boss']}")
        if summary["outcome"] == "ended":
            print("[shadow] 'ended' means the fighting was survived but the "
                  "game's own counter did not confirm a win -- not a loss, "
                  "just unconfirmed. Stop the recorder AFTER the menu.")
        run = run.successor(summary)

    try:
        while True:
            raw = _poll()
            if not raw or "error" in raw:
                time.sleep(POLL_SECONDS)
                continue

            gs = GameState(raw)
            # Keep the bot's deck knowledge current the same way the live loop
            # does, so its shadow decisions are made on the same information.
            deck_memory.remember(gs)

            # --- outcome tracking (runs on every poll, not just decisions) ---
            if run.wins_before is None and gs.player.get("character"):
                run.wins_before = wins_from_profile(
                    _poll_profile(), gs.player.get("character"))
                print(f"[shadow] {gs.player.get('character')}: "
                      f"wins before this run = {run.wins_before}")
            # The menu is where a finished run is summarised: the profile's win
            # counter is current there and nowhere earlier.
            if gs.state_type == "menu":
                finish_run("menu")
            elif run.restarted(gs):
                # A new run begun without the menu in between. The counter
                # cannot have moved for it, so this is a restart, not a win.
                finish_run("restarted")
            run.observe(gs)

            if gs.state_type in FAST_SCREENS:
                delay = POLL_SECONDS
            elif gs.state_type in IDLE_SCREENS:
                # A restocking relic means the shelf really does change while
                # you shop, so don't go as quiet.
                delay = SLOW_POLL_SECONDS if _shop_restocks(gs) else IDLE_POLL_SECONDS
            else:
                delay = SLOW_POLL_SECONDS

            if gs.state_type not in DECISION_SCREENS or raw.get("ready_for_command") is False:
                time.sleep(delay)
                continue

            fp = _decision_fingerprint(gs)
            if fp == last_fp:
                time.sleep(delay)
                continue
            last_fp = fp

            try:
                action, fields = _dispatch(gs)
            except Exception as e:  # a shadow decision must never stop the recording
                action, fields = "error", {"error": repr(e)}

            if action == "state":
                # Not a decision (the enemy is acting, a screen is settling).
                # This used to `continue` *without sleeping*, turning the
                # recorder into an unthrottled busy-loop that hammered the API
                # as fast as it could answer -- a far bigger load than the
                # nominal poll rate suggests, and the likeliest reason a human
                # player found the shop screen locked up.
                time.sleep(delay)
                continue

            record = {
                "ts": time.time(),
                "state": _summary(gs),
                "options": _available_options(gs),
                "combat": _combat_detail(gs),
                "bot_action": action,
                "bot_fields": fields,
                # Needed to reconstruct what the human actually did.
                "raw": raw,
            }
            with open(out, "a", encoding="utf-8") as f:
                f.write(json.dumps(record, default=str) + "\n")
            recorded += 1
            run.decisions += 1
            print(f"[shadow] {recorded:4d}  {gs.state_type:12} act{gs.act} f{gs.floor}  "
                  f"bot would: {action} {fields}")

            time.sleep(delay)
    except KeyboardInterrupt:
        print(f"\n[shadow] stopped. {recorded} decision points recorded to {out}")
    finally:
        # The run still in progress when the recorder was stopped. `live` is
        # false for a session that only ever saw the menu, and writing "ended"
        # for that would put a verdict on a recording that never started.
        finish_run("stopped")
        if runs_written == 0:
            print("[shadow] nothing recorded; no run summary written.")
        else:
            print(f"[shadow] {runs_written} run summary(ies) written to {out}")


if __name__ == "__main__":
    main()

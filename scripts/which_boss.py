"""Which boss is at the end of this act? Read-only.

The map payload names the act's boss from floor 1 (`map.boss.name`), so a run
being rerolled for a particular boss does not have to be played to floor 17 to
find out. Discovered while hunting a Lagavulin Matriarch run on 2026-11-21.

Read-only by construction, like shadow_record.py: a plain `requests.get`, never
ApiClient, which can post actions.

Usage:
    python scripts/which_boss.py               # print it once
    python scripts/which_boss.py --watch       # print it each time it changes
    python scripts/which_boss.py --want "Lagavulin Matriarch" --watch
"""
from __future__ import annotations

import argparse
import sys
import time

import requests

API_URL = "http://localhost:15526/api/v1/singleplayer"


def boss_now() -> tuple[str | None, int | None]:
    """(boss name, floor), or (None, None) if it cannot be read yet."""
    try:
        payload = requests.get(API_URL, timeout=3).json()
    except (requests.RequestException, ValueError):
        return None, None
    if not isinstance(payload, dict):
        return None, None
    game_map = payload.get("map") or {}
    boss = game_map.get("boss") or {}
    if not boss:
        # `bosses` is the list form; some acts list more than one.
        listed = game_map.get("bosses") or []
        boss = listed[0] if listed else {}
    floor = (payload.get("run") or {}).get("floor")
    return (boss.get("name") or None), floor


def main() -> None:
    ap = argparse.ArgumentParser(description="Name this act's boss (read-only)")
    ap.add_argument("--watch", action="store_true", help="keep printing as it changes")
    ap.add_argument("--want", default=None, help="say loudly when this boss comes up")
    ap.add_argument("--interval", type=float, default=3.0)
    args = ap.parse_args()

    last = object()
    while True:
        name, floor = boss_now()
        if name != last:
            last = name
            if name is None:
                print("[boss] no map yet (menu, or the run has not started)", flush=True)
            else:
                mark = ""
                if args.want:
                    mark = "  <<< THIS IS THE ONE" if name.lower() == args.want.lower() else "  (reroll)"
                print(f"[boss] act boss: {name}   floor {floor}{mark}", flush=True)
        if not args.watch:
            return
        try:
            time.sleep(args.interval)
        except KeyboardInterrupt:
            return


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(0)

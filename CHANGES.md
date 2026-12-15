# Changes — needed, in progress, and done

Living document. **Update it in the same edit as the code change**, not
afterwards. Every entry says what the evidence was, because the recurring
failure mode on this project has been acting on a single observation and
over-correcting.

Companion file: `KNOWLEDGE.md` -- how the game and API actually behave.

Two orthogonal labels are used, and they are **not** the same thing:

**Evidence grade** — how much the claim can be trusted:

| Grade | Meaning |
|---|---|
| **A** | A defect provable from logs or a test. True regardless of run outcomes. |
| **B** | A pattern across 20+ recorded runs. |
| **C** | From a single run (bot or human). A hypothesis, not a finding. |

Nothing at grade C gets acted on alone. The human floor-48 run is one run and
could have been luck.

**Priority** — the numbered order of the "To do" section below. Grade and
priority diverge on purpose: extending the analyzer is grade A but priority 4,
because it measures rather than improves; the elite wall is grade B but
priority 2, because it is where runs actually end.

---

## Done — housekeeping (2026-09-30, no behaviour change)

None of this touches a decision. The bot plays the same game before and after,
which is the claim each item had to prove rather than assert.

* **Archived decision logs are gzipped — 396 MB to 13 MB.** The whole project
  went from 402 MB to 19 MB. The archives cannot simply be deleted: they are the
  only real regression test here, since `decision_snapshot.py` replays every
  payload in them to show a refactor changed nothing. They were also JSON text
  repeating the same field names 90,000 times.

  `scripts/compress_logs.py` packs each log to a temporary name, reads it back,
  and compares SHA-256 with the original before deleting it. `runs.jsonl`, all
  markdown, `bot_stdout.log` and zero-byte stub logs are left plain, the last of
  those so the `st_size > 0` filters that skip them keep working.

  Every reader now goes through `bot/log_io.py`. The subtle requirement was
  **ordering**: `decision_snapshot.py` and `analysis/replay_compare.py` key
  payloads by position and compare index by index, so `log_glob` sorts on the
  name with the suffix stripped. Without that, a baseline recorded before
  packing would compare different payloads afterwards and report differences
  that were not there.

  *Evidence it changed nothing:* the same 116 logs still yield 90,219 rows
  (65,805 with a `raw` payload) in the same order, with an identical SHA-256
  over the whole concatenated stream; and nine report scripts —
  `analyze_runs`, `set_history`, `card_rewards_audit`, `audit_decisions`,
  `archetype_report`, `analysis/killers`, `analysis/fight_cost`,
  `analysis/boss_by_hp`, `analysis/dying_kill_scan` — produce byte-identical
  output to their pre-compression runs. `tests/test_log_io.py` covers the
  round trip, the BOM, a truncated final line, and the ordering.

* **Recording is opt-in (`bot/recording.py`).** Six things used to be written
  unconditionally: the decision log, `runs.jsonl`, the run story, the relic
  history, the deck cache and the relaunch log. They are now gated on a
  `RECORD_RUNS` file beside the package, overridable with `STS2_RECORD=1`/`0`.
  This copy commits the marker, so nothing here changes.

  Nothing in `strategy/` or the pipeline reads the switch, so the decisions are
  untouched; with recording off the deck is still remembered in memory and a
  finished run still resets its bookkeeping, both covered by
  `tests/test_recording.py` along with the positive control.

* **A public copy, generated rather than forked** — `scripts/make_public_copy.py`
  builds `C:\sts2-silent-bot` from `git ls-files`, holding back `logs/`,
  `stats/`, the session reports, the working notes, `.claude/` and
  `scripts/analysis/` (hardcoded to this machine). The only difference between
  the two copies is the **absence of a file**, so there is no second bot to keep
  in sync and no question of which copy a bug lives in. The script refuses a
  destination it did not create, scans the result for anything naming this
  machine, and asks the exported copy itself whether recording is off.

  *Verified:* the copy's own suite passes (558 tests), and driving its `BotLoop`
  through three turns of a stubbed fight created no files at all.

* Two small fixes found on the way: `decision_snapshot.py`'s default baseline
  path was a personal scratch directory (now the OS temp dir), and the test
  suite wrote `logs/deck_memory.json` into the real `logs/` folder on any test
  that called `deck_memory.remember` (now `tmp_path`).

---

## Done and measured

Everything here is in `master` and has been through a set. The full write-up for
each batch -- the payloads, the reasoning, the per-run evidence -- is in the
report of the set that measured it, archived beside that set's data. The prose
that used to sit in this section was moved out on 2026-10-08; git has it.

| Batch | Measured by | Verdict |
|---|---|---|
| **2026-08-29 (late)**, 11 changes | `set_20260830_20runs_batch2` — 19.9 (+/-3.7), or 19.2 over 19 excluding one contaminated run | the lift off the 13.6-average era |
| **2026-09-10**, 13 changes | set 3, `set_20260911_20runs_merged` — 19.2 (+/-3.9) | **no measurable change**; every number inside set 2's margin |
| **2026-09-11**, 8 changes from set 3's findings, one fix after the merge, and the 6 found during set 4's first attempt | set 4, `partial_20260912_16runs_set4` — 23.2 (+/-4.4) over 16 runs | **no proven change**; nominally ahead on all three measures, every interval overlapping |

> **Corrected 2026-10-08.** This section used to head the last group "staged
> during set 4 — on `next-set-fixes`, **not in its build**". That was written
> during set 4's first attempt, which was then abandoned and restarted on the
> user's call so that every counted run carried those fixes. All five are in
> `06816a4`, set 4's own build: they were committed at 09-11 11:06 against a set
> that started at 21:31. Set 4 measured them.

### What was in each batch

**2026-08-29 (late)** — the skip-memory leak (the largest defect found on this
project); "lose N HP" is unblockable; held Status cards get played away; capped
turns (Ringing); hand clog; relics feed archetype detection; one engine card is
a direction, not a build; potion magnitude; shop order is relic → removal →
cards; discard tier 4 agrees with the purge step; sequencing consolidated.

**2026-09-10** — the loop ended turns with playable cards; card potions were
only drunk when dying; Sly Block cards kept for a free discard; Fan of Knives
first against a crowd; a hand-discard whose discard is the payoff is not a dud;
the Waterfall Giant's last turn spent on Block; random-target damage is not a
promised kill; two incoming-damage calculations disagreed (the widest of these);
most Block for the energy; Normality caps plays, not just energy; leaders first
with minions not ignored; the Gambit; and the Lagavulin poison-on-offer rule
removed at the user's request.

**2026-09-11** — no kill that leaves a lethal hit coming; HP carried along the
route with a heal before the boss or a long stretch; Giant potions wait for its
death blow; Skittish counted; Smoggy and Gas Bombs; Sly draw/energy cards not
paid for; draw first on a dying turn; Accuracy in card rewards. Plus, from set
4's first attempt: a dangerous route is not a dead one; attack on the Lagavulin
Matriarch's last asleep turn; the relaunch loop (a successful menu click reset
the recovery counter, so the escape never fired); resume a paused run
(`STS2_KEEP_RUN`); the whole map in the log; Decimillipede segments revive.

---

## Done — not yet measured

Set 5 (2026-10-08 to 2026-11-13, 20 runs) was a replication of set 4 at full
size on a `bot/strategy/` byte-identical to set 4's: **24.1 (+/-5.0)** average
floor against set 4's 23.2 (+/-4.4), 16/20 reaching the act 1 boss, 6.3 damage
per floor. Overlapping margins, as expected of a replication — no difference
demonstrated, and none was being tested.

Staged on `next-set-fixes`, from the 11-13 stall (below): **four recovery-path
fixes, no change to how a game is played.** Two of them are in
`bot/strategy/`, which normally would end a set's comparability, but neither
can alter a decision the game currently accepts — one only fires after four
rejected actions on one screen, the other is a new public alias. So a set on
this build remains comparable with set 5 for gameplay; it is the stall that
should disappear, not the numbers that should move.

| Fix | Evidence | Where |
|---|---|---|
| The mod's rejection message is reported, not dropped | **A** — every Crystal Sphere rejection logged `-> None` for want of reading any key but `message`; the reply that would name the right action was discarded | `api_client._error_detail` |
| An exhausted action probe stays exhausted | **A** — the give-up path called `reset_crystal_sphere()`, which restarted the candidate list on the next poll: the anti-loop path *was* the loop | `misc_screens.decide_crystal_sphere` |
| A screen that rejects everything ends the run | **A** — 5 rejected actions in a row on one screen means an unsatisfiable prompt, not a frozen engine, so resuming the autosave lands straight back on it. Relaunch once and abandon instead of spending the freeze grace | `loop._recover_from_stuck`, `ERROR_STREAK_UNPLAYABLE` |
| A save waiting on the main menu is abandoned, not resumed | **A** — a fresh process sees a plain menu, so the in-progress check never fired and the menu default resumed the stuck run. 52 restarts, 52 resumes. `STS2_KEEP_RUN` still wins | `loop._abandon_preexisting_run` |

14 tests cover them (`tests/test_crystal_sphere_stall.py`, and two added to
`tests/test_startup_abandon.py`); 572 pass.

### The two measurement tools, 2026-11-13 (recommendations 1 and 4)

Neither touches a decision; `bot/` cannot import from `scripts/`.

| Tool | What it answers | Evidence |
|---|---|---|
| `scripts/damage_per_round.py` | Damage dealt per round in the fight that ended each run, grouped by how far the run got | **A** — reproduces the figures recommendation 1 derived by hand: set 4's boss losses at 9.7 mean / 8.7 median / 7.5-13.0 range, every run's fight matching its recorded killer |
| `scripts/recover_interrupted.py` | Runs that never reached `game_over`, rebuilt from the decision log into `runs_interrupted.jsonl` | **A** — recovered both known losses: set 4's seventeenth run and the act 3 floor 39 run of 11-13 (1802 decisions across 56 relaunch fragments) |

Two things the first tool says that recommendation 1 did not:

* The groups **overlap** once every run is included. Runs that reached act 2
  go down to 12.4 (a floor-31 death to Entomancer) against a boss loss as high
  as 13.0 (Vantom). What separates cleanly is narrower and more useful: the
  seven act 1 boss losses cluster at 9.7 (+/-1.6), and the one fight that beat
  that boss sits at 14.8. The tool prints `OVERLAPPING` when this happens
  rather than asserting a separation it cannot show.
* The deciding fight of a deep run is act 2 content, not the act 1 boss, so
  the two groups are not measuring the same thing. Judging an act-1 deck
  change wants the act-1 boss fight specifically.

The second tool immediately changed a conclusion, which is the argument for
having built it: set 4's seventeenth run **won** its act 1 boss fight at 14.8
damage per round and reached floor 31, where an interruption ended it. Every
document here described that fight as nearly winning. The bar for beating the
act 1 boss is therefore demonstrated rather than estimated, and set 4's real
record is 17 runs with 8 of 15 boss attempts won.

Reconstructed rows go in `runs_interrupted.jsonl`, never in `runs.jsonl`:
appending them would silently change the figures of sets whose reports are
already written, and a set's numbers must not move under whoever reads them
next. `damage_per_round.py --with-interrupted` opts in.

**Still unknown:** the action name that actually reveals a Crystal Sphere
tile. All four guesses are rejected. The first fix above is what will name it
— the next time that screen appears, the log will carry whatever the mod says
about the rejection instead of `None`.

---

### One per-turn damage engine, and a deck small enough to draw it, 2026-11-13

Recommendation 2, both halves, in `bot/strategy/cards.py`. Grade **B** now, not
C: the direction holds in three independent sets, and the behaviour change
itself is grade **A** — a test, not an argument.

| | What it does |
|---|---|
| First engine jumps the queue | When the deck owns **no** damage engine, an engine on offer is the pick, ahead of the deck-relative quality bar. That bar judges a card against the median of the deck already held, which is the one comparison a first `Infinite Blades` always loses. |
| Flat picks damped past 20 cards | Each flat addition costs the engine draw frequency. Exempt: a card that *is* an engine, and a card that feeds one the deck owns — those make the engine better rather than rarer. |

The before/after, from the same offer and the same starter deck:

| Offer | Before | After |
|---|---|---|
| `Infinite Blades` / `Backstab` / `Deflect` | **Backstab** | **Infinite Blades** |
| `Noxious Fumes` / `Backstab` / `Deflect` | Noxious Fumes | Noxious Fumes |

Noxious Fumes was already taken on its own rating, so the change bites exactly
where the recommendation said it would: an engine whose intrinsic rating sits
below a flat alternative.

**`ENGINE_TAGS` was not reused for this, on purpose.** It counts every Power, so
`Footwork` (Dexterity), `Wraith Form` (Intangible) and `Well-Laid Plans`
(Retain) all satisfy it while adding no damage at all — and asking "does this
deck own an engine yet?" with the broad set lets a `Footwork` suppress the pull
toward the first real engine. `damage_engine_kind()` is the narrow test: a Power
or standalone payoff that also carries a damage-producing tag. It splits them in
two, because the distinction decides whether the card is an engine *in this
deck*:

* **self** — produces the damage it scales (`Infinite Blades` makes the Shivs,
  `Noxious Fumes` applies the poison). An engine in any deck.
* **payoff** — multiplies damage the deck has to supply. `Accuracy` with no
  Shivs is a dead card, so it only counts once an enabler is present.

Thirteen cards in the pool qualify; every Power it excludes is block, dexterity,
intangible, retain or draw. `Afterimage` is the one case the tag rule
over-reaches on (it scales Block) and is excluded by name.

**Engine density is now measured at floor 17**, which is what made this
actionable at all. Density at *death* cannot separate cause from effect — a run
that died on floor 8 never had the floors to find an engine — so the 4%/16%
split was partly just depth. `RunRecorder` now keeps the deck as it stood on
each act-boss floor (`deck_at_floor`, keyed `a1f17`), captured on the way past
because a run that loses the boss never reaches `game_over` holding that deck.
`damage_per_round.py` reports it as `dmg-eng@17`, with the number of runs it
rests on, and prints `--` rather than 0% for runs recorded before the snapshot
existed — a missing measurement is not a density of zero.

32 tests (`tests/test_engine_density.py`); 628 pass.

#### Measured, 2026-11-14 — it works and it does not help

Two 20-run sets on this build, back to back, no edit between them: sets 7 and 8.

| | pre-change (5+6) | post-change (7+8) |
|---|---:|---:|
| Average floor | 21.4 (+/-3.4) | 22.4 (+/-3.1) — **p=0.70** |
| Reached act 2 | 18/40 | 20/40 — p=0.82 |
| Runs owning >=1 damage engine | 14/40 (35%) | **27/40 (67%) — p=0.007** |
| Damage engines per deck | 0.35 / 0.55 | 1.15 / 1.95 |

**Grade A on behaviour:** at matched depth (21.4 vs 22.4), engine ownership
nearly doubled, and the floor-17 snapshot shows 26/31 runs holding an engine at
the act 1 boss floor. The code does exactly what it was written to do.

**Nothing on outcome.** Depth, act 2 reach and damage taken per floor are all
unchanged. The figure the change was built to move — act 1 boss losses at ~11
damage per round against the 14.8 that beat that boss — did not move: **9.7,
10.7, 11.1, 9.9, 11.4** across sets 4 to 8, flat through both post-change sets.

The one surviving fragment of support, from the floor-17 snapshot pooled over
sets 7+8 (n=31): owning **no** engine at the boss floor is clearly worst, 1/5
into act 2 against 19/26 for the rest. Beyond the first engine the pattern is
non-monotonic (1 engine: floor 29.5; 2: 22.4; 3+: 31.7), r=+0.32 p=0.066 — small-n
noise, and no argument for stacking. Grade C.

Kept, not reverted: it is a proven behaviour change with a coherent rationale and
no measured cost. But it is not an improvement, and nothing should be built on
the assumption that it was one.

### The Crystal Sphere is playable, 2026-11-13 — grade A for the protocol

The screen that ate the night of 11-13 can now be played rather than escaped.
The action names came from the mod's own help text, held as UTF-16 literals in
`<game>/mods/STS2_MCP.dll`:

> Use `crystal_sphere_set_tool(tool)` with `big` or `small`, then
> `crystal_sphere_click_cell(x, y)`.

**None of the four names the bot probed for a night exists in the mod.**
`crystal_sphere_click`, `_select`, `_reveal` and `_select_cell` each return
"Unknown action", and a tool was never selected at all, so no ordering of them
could ever have worked. The probe and its bookkeeping are gone with the
guesswork; `loop.py`'s unplayable-screen escalation stays as the backstop for
the next unknown screen.

What is and is not established, kept apart deliberately:

| Claim | Grade |
|---|---|
| These are the mod's action names and signatures | **A** — its own documentation |
| The payload shape (`tool`, `can_use_*_tool`, `clickable_cells`, …) | **A** — live fixture |
| The handler plays the minigame *correctly* | **unverified** — no sphere screen has come up since |
| `big` over `small` | **C** — a judgement; three divinations, and the binding constraint on this bot is output rather than survival. One constant to flip |

The method generalises and is the part worth keeping: `shop`, `rest_site`,
`treasure` and `bundle_select` are all still marked "built on defensive field-
name guesses" in `README.md`, and every one of them can be settled by decoding
that DLL as UTF-16LE instead of by losing a run. See `KNOWLEDGE.md`.

`tests/test_crystal_sphere_stall.py` was retargeted from the probe to the
protocol; 634 pass.

## Done — infrastructure (not gameplay)

| Change | Evidence | Where |
|---|---|---|
| Test suite can no longer force-kill the real game | **A** — `test_loop.py` drives `run()` from 7 places unstubbed; with `time.sleep` patched out, one pytest run fired 7 `steam://rungameid` requests in 3s. This was the "game keeps restarting on its own" mystery. Verified 0 relaunches/run, was 7 | `tests/conftest.py` |
| Test suite can no longer write to the real stats file | **A** — 54 synthetic rows vs 21 real runs, reporting avg floor 6.4 against a true ~13 | `tests/conftest.py` |
| Every game relaunch logs its caller | **A** — needed to catch the above | `recovery._note_relaunch` → `stats/relaunch_log.txt` |
| Shadow recorder + analyzer for human runs | — | `scripts/shadow_record.py`, `scripts/shadow_analyze.py` |
| Analyzer no longer counts one declined suggestion as N disagreements | **A** — inflated elite disagreement, reported 13% agreement when it was 56% | `scripts/shadow_analyze.py` |

---

## To do — ordered

Set 4 reordered this list. The evidence for the first four is in
[`REPORT_20260930_recommendations.md`](REPORT_20260930_recommendations.md), and
the standing constraint has moved with it: **floor 17 is close to saturated**
(14 of 16 in set 4, only 2 runs dying before it), and what remains are
damage-output losses. So work belongs in `cards.py`, `shop.py` and `rest.py`,
not in the combat pipeline — `combat.py` is where nearly every past bug came
from and damage taken per floor is the best it has ever been (6.1).

### 1. Damage per round, as the primary metric — grade A
Floor depth cannot resolve the changes now being made: set 3 (19.2 +/-3.9) and
set 4 (23.2 +/-4.4) overlap after 36 runs between them. Damage dealt per round
in the deciding fight separates the outcomes completely — **27.8** mean for runs
that reached act 2 against **9.6** for runs that lost the act 1 boss, with no
overlap at all between the groups — so a deck change can be judged on roughly 8
runs instead of 20+. Compute it per run from the decision log (each named
enemy's `max_hp - hp` over the fight, divided by rounds) and report it beside
average floor and damage per floor. It is a leading indicator, not the goal:
keep damage per floor next to it, or a change that raises output while dying
sooner will look like progress.

### 2. Recover interrupted runs into `runs.jsonl` — grade A
A run interrupted before `game_over` never reaches `RunRecorder.finish`, so it
exists only in the decision log and is invisible to every analysis, all of which
start from `runs.jsonl`. Two have been lost this way, and one held the most
informative fight of set 4 — Soul Fysh **killed**, which is the evidence that
the bar is 1.7x current output rather than 3x. Either checkpoint a provisional
record periodically, or reconstruct one from the decision log when no run covers
its time span.

### 3. ~~One engine beats another flat card~~ — **built 2026-11-13**, see above
Implemented on `next-set-fixes`; waiting on set 6 to finish so there is a
baseline to measure it against. The fight that motivated it did not come close,
it **won** — see the correction above.

### 4. Soul Fysh's Intangible cycle — grade A
Its kit, from the payloads:

    Attack intents      7, 10, 13, 16, 18, 24   (escalates through the fight)
    StatusCard intents  "give you 1 Status card", "...2 Status cards"
    Self status         Intangible 1 -- "Reduce all damage taken and HP loss
                        to 1. Lasts for 1 turn."
    Applies             Weak 1 to us
    HP                  211

Verified across six logged fights: **Intangible lands on rounds 5, 10, 15 and
20** — every occurrence is a multiple of five, 17 of 96 rounds, 18% of the
fight. `_playable_hand` already declines to attack into it (verified live, set 4
run 5), but the bot does not *plan* for it: those rounds should be spent on
Block, draw and setup with burst held for the rounds either side.

Check first whether poison is also reduced to 1. The status text says it caps HP
loss, which suggests yes — if so, poison ticks want timing off-cycle; if not,
poison is the counter to this boss and item 3 should prefer poison engines
specifically. That answer belongs in `KNOWLEDGE.md` before any code change.

Damage escalating 7 → 24 means the fight cannot be allowed to drag, which pulls
against stalling: stall only on the turns Intangible is actually up.

### 5. Hand clog: value outlets higher as unplayable cards accumulate — grade B
Still live, and it serves two enemies at once. Wrigglers add `Infection` every
other turn and Soul Fysh deals 1-2 Status cards a turn; with three or four
generators the hand clogs faster than a starter deck clears it. At the decisive
logged turn the bot held four Infections and one Strike — it did not choose not
to block, it had nothing to block with. The outlet promotion of 2026-08-29 was a
first pass and was never measured on its own.

### 6. Floor 7-9 elite wall — grade B (measured on `act1_classic` only)
0% of deaths before floor 7; **45% at floors 7-9** (n=31). Byrdonis x3, Bygone
Effigy x3, Wriggler packs x4. Set 4 saw only 2 of 16 runs die before floor 17,
so the route-projection and pre-boss heal work may have overtaken this —
re-measure before acting on it.

### 7. Shop policy: removal vs relics — grade C
The bot picked `card_removal` in 4 of 8 shop divergences and potions in 2; the
human bought relics every time (Eternal Feather, Cloak and Dagger, Red Mask,
Dolly's Mirror) and reached floor 48. One run, so a hypothesis only.

### 8. Elite potion behaviour — grade C, do not act yet
The bot opens every elite wanting a potion and holds that view all fight; the
human drank none and reached floor 48. **Contradicted** by an earlier live
observation of the bot dying with three unused potions, and the
aggressive-in-elites rule exists by explicit request. Needs a second human run
or a controlled A/B before touching. Open from the same record: two potions
spent in one turn at 16/70 HP, the aggressive-at-low-HP rule firing as designed.

### 9. Map routing — grade C
Nothing was ever recorded under this heading beyond the title.

### Resolved

Full write-ups are in the Done sections above and in git history.

| Was | Closed |
|---|---|
| `_self_damage_in_hand` misses "lose N HP" (1a) | 2026-08-29 |
| Bubble Bubble played into unpoisoned enemies (1b) | 2026-08-29 |
| Hardened Shell / damage caps (2) | 2026-08-28 |
| Wriggler Infection clog, the outlet promotion (4) | 2026-08-29 — but the priority problem is item 5 |
| Extend the shadow analyzer (5) | 2026-08-28 |
| `card_select` picks by static score (9) | 2026-08-29 |
| Forced discards ignore Retain (10) | 2026-08-29 |
| Thorns is invisible to the bot (11) | 2026-08-29 |
| Measure the fixed build (old item 1) | superseded; five sets have been measured since |
| Soul Fysh, how to fight it (old item 15) | quantified as item 4 and in the recommendations report |

---

## Standing lessons

* **A 20-run set cannot resolve a change, and a p-value between two sets is
  noise.** Sets 7 and 8 ran on one identical build with no edit between them and
  differ at floor p=0.015 — while the change they shared, measured on 40 runs
  each side, gives p=0.70. Set-to-set variance is larger than anything being
  tested for. Set 7 alone looked like the first real improvement in the
  project's history; set 8 erased it. Compare **pooled runs across sets on the
  same build**, never one set against one set, and treat any single set's
  headline figure as a draw from a wide distribution. Set 5 was the warning
  (24.1 with none of the change) and was nearly explained away at the time.
* **A field whose value never varies is a broken field, not a finding.**
  `run_recorder.finish()` decided every run's outcome with
  `outcome = "death" if gs.hp <= 0 else "ended"`, reading hp from the
  `game_over` state -- which the mod fills with a fixed `"Run ended."` and an hp
  of 0 whether the run was won or lost. The ternary could never return anything
  but "death", and did not, across **281 consecutive runs**. The bot won on
  2026-11-19 and the win was filed as `killed_by: Aeonglass`. No test caught it,
  because every test asserted the value the code already produced. The lesson is
  not "check the hp field" -- it is that an outcome column reading the same value
  281 times running is evidence about the instrument, not about the world, and
  nothing in the analysis scripts was asking that question of any column. Outcome
  now comes from the game's own `times_won` counter; inference is forbidden from
  claiming a win at all, because clearing the final boss is not the end of a run
  -- The Architect follows and can kill you, and a death there looks identical.
* **A growing log is not a working bot, and a watchdog must print what it
  measured.** The supervisor's stall guard required the API to be unreachable
  *and* the decision log to have stopped growing. When the game wedges the bot
  writes a `get_state_error` record every eleven seconds, so the log grows
  steadily and `static_for` never leaves zero — the guard was blinded by the
  exact symptom it existed to catch. It watched a dead API for forty minutes on
  2026-11-19 while printing `bot alive, API up`, which was *literal text* rather
  than the values it had just read. Any liveness signal that the failure itself
  produces is not a liveness signal; and a heartbeat that cannot say `DOWN` is
  decoration.
* **Some states no relaunch can fix, and the watchdog must name them rather
  than retry.** Second instance in two days: a mod that will not load
  (2026-11-18) and a main menu locked behind a manual unlock reveal
  (2026-11-19). Both are indistinguishable from "slow" if you only watch from
  outside, and both cost a night before being named. When a restart cannot
  change the outcome, stop and say which human action is required.
* **`can_confirm` means "confirming is legal", never "enough is selected".**
  Three screens have now been caught assuming otherwise (retain prompts,
  multi-pick `card_select`, Enchant). Assume any new selection screen is
  guilty until a live payload proves otherwise.
* **Check a surprising measurement against raw records before believing it.**
  Four analyzer artifacts have masqueraded as findings: elite agreement
  "13%" (really 56%), rewards "22%" (click order), rest sites "60%" (really
  100%), and a map divergence that was the analyzer pairing the wrong record.
* **Read-only is not the same as harmless.** A GET-only recorder froze the
  game twice by polling too hard.
* **Helpers get written and left unwired.** `_debuff_is_wasted`,
  `_thorns_cost` and `_mitigation_value` were all defined before being
  called. Grep for call sites before claiming a fix works.
* **Key names differ between the raw payload and the logs** (`description`
  vs `text`). Two wrong conclusions came from analysing the logged shape.

---

## Decided against

| Rejected | Why |
|---|---|
| Raising `EARLY_BAR_FACTOR` to take more cards early | The early-intake shortfall was the upgrade bug, not the threshold: **8 of 11** early skips were offers where *every* card was upgraded and therefore scored 0.0. Raising the bar as well would have compounded into an over-correction — and would have re-made a mistake already made and reverted once in this project. |
| Auto-abandoning a non-zero-ascension run | Reaching the main menu requires relaunching the game. If the ascension were sticky that would relaunch forever. Flag loudly and finish the run marked instead. |
| `_is_defensive_only` in the value step | Kept Block-plus-Weak cards (Leg Sweep) out of the *value* step when nothing was winding up, so a free turn went to damage. Reverted: the set it ran on had damage **per floor** go the wrong way (5.72 -> 6.57) and deaths below floor 13 go 0% -> 22%. Investigation then showed the original code already handled the reported case — the old rule only fired when *nothing* was attacking, so it could never have caused "2 Defends instead of Leg Sweep". **A fix for a non-bug that caused a regression.** |
| `_defence_already_covered` in the value step | Skipped a Block card when the hit was already fully blocked and the card's mitigation was under `MIN_MITIGATION_VALUE`. Aimed at one real pattern (37 Block banked against 5 incoming with three Strikes unplayed) but measured on the set it fired on **26.2% of all turns** — by far the widest reach of any unmeasured change in that build, which scored 13.9 against a 20.9 baseline. Retry only against a controlled comparison. |

---

## Open questions

- ~~Does an ascension control appear in the API payload on character-select?~~
  **Answered 2026-08-28: no.** See priority 1. It is a manual setting; the
  tripwire and the stats filter are the net.
- Gold rewards cap at +5.0 (reached at 100 gold), so 150 and 600 gold score
  identically. Deliberate cap, but probably too low now that card offers can
  reach +10.5. Needs evidence before tuning, not a guess.
- The bot cannot see the map when choosing at Neow: that state carries only
  `['event', 'player', 'run', 'state_type']`, and the order is
  `event(NEOW) → card_select → event(NEOW) → map`, so there is nothing cached
  either. Routing to a shop to remove an accepted curse is not possible at
  that moment — and in the logged act the nearest Shop was row 11 of 15, so it
  would not have helped anyway.
- Is the deck-size ↔ depth correlation (+0.77 real cards vs floor) causal, or
  just that deeper runs collect more cards? Partly circular; do not cite as
  causal.
- The act 1 boss on floor 17 kills 41% of the runs that reach it (7 of 17,
  both sets pooled) — far and away the biggest single gate; the act 2 boss is
  next at 3. Lagavulin Matriarch is 3 of the 7, and the bot leaves it at 46,
  112 and 119 HP of 222. The handling is not missing: `boss_intel.py` carries
  the Matriarch and `combat.py` knows its sleep opening and its 12-block-a-turn
  re-block. It is a damage-throughput shortfall, so the lead points at **act 1
  card selection**, not combat tactics.
- Two explanations for that cluster were tested and are **wrong** — do not
  re-propose them:
  - *"It reaches the boss with no potions."* It holds 0 in all 7 deaths, but
    `counts` shows 3–5 `use_potion` in the same runs. It spent them, which is
    what `potions.py` is told to do at a boss.
  - *"Its deck is starter-bloated."* 40–53% Strike/Defend at floor 17 looks
    damning, but splitting the runs on it gives **mean floor 25.2 on both
    sides**, and the winning run sat at 45% — dead median. Deck size and
    starter fraction at floor 17 predict nothing. Same circularity as the
    deck-size ↔ depth note above.
- **Refinement of the note above (n=27, not 19):** the floor-17 cluster is not
  about Lagavulin Matriarch. The 11 deaths there span six bosses (Matriarch 4,
  Kin Priest 3, Soul Fysh 2, Kin Follower, Waterfall Giant, Vantom), and the
  kill rate is flat across *all* act bosses — 44% at floor 17, 57% at 33, 50%
  at 48 — so floor 17 only leads on volume. Act bosses are **62% of all
  deaths**. What is consistent is the shortfall: the bot removes 50% of the
  boss at floor 17, 62% at 33, 82% at 48 before dying. Lead is deck quality
  per act. **Superseded at n=36 — see the next entry; that 50% was wrong.**
- `MILESTONE_FLOORS = (17, 33, 50)` can never fire its third entry: the final
  boss is on floor **48** and no run has passed 48. Across 27 runs the only
  deck snapshots are `a1f17` and `a2f33`, so the deck that fights the final
  boss — including on the winning run — is never recorded. Same family as the
  `hp <= 0` win bug: not a wrong value, but a field that cannot be populated.
  Check a milestone is reachable before trusting its absence.
- **Corrected at n=36.** The "50% of the boss at floor 17" above mixed two
  different failures together. Separating them: in *contested* fights the bot
  removes **65%** of the act 1 boss (n=10) and **55%** of the act 2 boss
  (n=5) — it loses by about a third of a health bar, not half. Run 27 left
  the final boss on 90 HP of 512, 18% short.
- The other failure is only three deaths but it is **not a damage problem**:
  runs 23, 26 and 31 died swinging at enemies still on 97–100% HP (run 31 to
  a Tracker Raider on a full 22/22), having arrived with `hp_low_water` of
  4, 4 and 6. That is routing and when-to-rest. Keep it separate from the
  boss shortfall so damage does not get tuned to fix it.
- Act bosses are **54% of all deaths** (19 of 35) and kill ~half of what
  reaches them: 42% at floor 17, 50% at floor 33. The 13 floor-17 deaths
  span six bosses, so no boss-specific mechanic explains it.
- **The Insatiable's death clock was invisible on the only turn that mattered.**
  Sandpit counts down in prose — "In 3 turns, you will be eaten and die." —
  but on the **final** turn the game stops giving a number:
  "When The Insatiable takes its turn, you will be eaten and die." The old
  `_DEATH_CLOCK_RE` required `in (\d+) turns?,`, so it detected the clock at
  5, 4, 3 and 2 and returned `None` at 1. Since `DEATH_CLOCK_LAST_CHANCE = 1`
  is the whole point of the step, `last_chance` could never fire: the bot
  played Strike into a 321 HP boss and was eaten. Fixed by matching what the
  status *means* (`you will ... die`) and taking the count from `amount`, an
  integer the game maintains and never rephrases.
  The existing test suite passed throughout, because its fixture used the
  "In 4 turns" text for *every* amount — a string the game never sends at 1.
  **Lesson: when a fixture hardcodes one phrasing, it is testing the fixture.**
  Capture the real text at each value, especially the boundary.
- **Open question, not yet changed:** across three logged Insatiable fights the
  bot ended a turn still holding a playable Frantic Escape **14 times**. The
  hand is discarded at end of turn, so each of those threw the card away. With
  `DEATH_CLOCK_LAST_CHANCE = 1` the plan depends on *drawing* an escape on the
  single final turn, and `worth_displacing` keeps it from playing one earlier
  whenever a decent attack is in hand. Raising the threshold to 2 would trade
  a little damage for a far better chance of holding the card when it is
  needed. Needs a measured set before tuning — do not guess.
- **Block was being read as an alternative to escaping, and it is not one.**
  `_alternative_value` returned `max(block, damage)`, so a Defend above
  `DEATH_CLOCK_WEAK_PLAY_BAR` suppressed the escape. But Block cannot stop the
  eating — when the clock expires we die through any amount of it — so Block is
  never "the better use of the energy" *instead of* escaping. Damage still can
  be, because killing the boss ends the fight and the clock with it, so damage
  alone now sets the bar. The Block genuinely needed to survive this turn's
  attack is still protected, by `can_still_block`, which `last_chance` already
  bypasses. (The Insatiable does attack while the clock runs — 21, 22, 28, 30
  and 8x2/10x2 were all logged — so Block is not useless in the fight; it is
  only useless *against the clock*.)
- **The bot now reads the draw and discard piles to count its escapes.** The
  game exposes both as full card lists, not just sizes, so this is readable
  rather than guessed. It matters because the hand is discarded at end of turn:
  holding an escape does not keep it, it bets on drawing it again. That bet is
  fine with spares in the deck and fatal with none, so the **last** escape is
  played at `DEATH_CLOCK_LAST_ESCAPE_SLACK = 2` turns rather than held for a
  turn that may arrive without it. This is what the 14 logged discards were.
  With a replacement still in a pile the old patience is unchanged.
- **Three of the new tests passed for the wrong reason until a mutation check
  caught them.** A `Defend+` for exactly 8 Block sits on the 8.0 bar, where
  `<=` makes it displaceable either way; and a plain `Strike` is weak enough
  that `worth_displacing` fires without the new rule. Both were rewritten
  (14 Block, and a 20-damage attack) and each behaviour is now pinned from
  both sides. **Lesson: a new test that passes immediately has not been shown
  to test anything — break the code and watch it fail.**

---

## The death clock, reversed — and what human-played captures showed (2026-11-21/25)

> **Superseding the entry above.** `DEATH_CLOCK_LAST_ESCAPE_SLACK = 2` — "play
> the *last* escape at 2 turns, keep the old patience while spares remain" — is
> **wrong and has been replaced**. It is left above rather than deleted because
> the reasoning for it was sound and the thing that broke it is worth seeing.

**Evidence A — holding an escape does not save it.** The hand is discarded at
end of turn, so a held escape reaches the discard pile exactly as a played one
does, minus the turn it would have bought. It comes back only on a reshuffle,
and *every* logged death to this boss was lost waiting for one: clock at 1, no
escape in hand, and 4, 4 and 5 of them stranded in the discard pile against one
or two in the draw pile. The patience rule was what stranded them.

So the clock, not the deck, is where the resource keeps:

- `DEATH_CLOCK_BANK_AT = 2` — bank the clock at 2 turns regardless of what
  remains in the piles.
- `DEATH_CLOCK_LAST_ESCAPE_BANK_AT = 3` — with no refill to wait for, the last
  escape banks a turn earlier.
- The pile count still does real work, but inverted: it now decides *how early*
  to start banking rather than *whether* to bank at all.

**Then damage got a say, from a human win.** A recorded human run beat this
boss while holding the escape at clock 2 and attacking it from 46 HP to 7,
because a clock of 2 already granted the turn in which lethal was near-certain.
The clock is a *count of turns*, so an escape is only needed when the fight
cannot be finished inside the turns already granted:

```python
can_finish_in_time = ctx.turns_left <= clock_turns
must_not_waste = clock_turns <= bank_at and not can_finish_in_time
```

`ctx.turns_left` (expected turns to kill) already existed. It is optimistic —
it sums the whole hand's damage without checking the energy exists to play it —
and being wrong in that direction kills outright rather than merely costing
tempo, so it **only ever suppresses banking**. At clock 1 the escape still
plays unconditionally. Checked against both real positions: the human's needed
~1.2 turns against a clock of 2 and races; the logged death needed ~8 against
the same clock and still banks.

**Considered, built, measured, reverted.** "No escape in hand, so dig for one
with a draw card." Across 126 logged decisions with this status visible the
case never arose once — 16 were at clock 1 with no escape in hand, and not one
of those had both a safe draw card in hand *and* an escape in the draw pile.
Neither fatal turn held a draw card at all. Do not re-add without new evidence.

### Comparing against human play

Captures of human-played runs record the whole API payload per decision, so any
capture replays against any later build by feeding the stored state back through
`decide()`. Two method notes that cost real time to learn:

- **Isolate the potion step when comparing card choice.** It re-fires on every
  snapshot a potion stays unspent, which inflated one disagreement into dozens
  and made one boss read as 2% agreement when the true figure is 58%.
- **A screen type is not a node type.** A map comparison that reads the screen
  the human landed on against the node type the bot picked counts
  `Unknown`-node-versus-`event`-screen as a disagreement. It resolved to the
  same thing 6 times out of 6, which is most of why routing first appeared to
  be a problem.

### Two diagnoses retracted

Both were in this file or the working notes, and neither survived measurement.

- **"The lead is deck quality per act."** Decks at the act 1 boss are
  statistically indistinguishable between runs that beat it and runs that die
  to it — size 20.95 vs 21.40, upgrades 2.44 vs 2.64, basic fraction 0.41 vs
  0.42, every p > 0.4 (n=41 vs 25). Measured by those three properties only, so
  it rules out "too thin or unupgraded", not "archetype never matters".
- **"HP on arrival is the lever, so fix routing and rest."** HP on arrival does
  separate survivors from deaths (median 61 vs 50, Mann-Whitney p = 0.020 over
  72 encounters) and that was read as a routing failure. On a human winning run
  the bot would have taken **18 of 19 map nodes identically**, the single
  difference being between two Treasure nodes. Given the same position the bot
  routes like a player who wins, so the HP gap is most likely a *symptom* of
  losing HP in fights rather than a cause to fix in routing.

### A caution worth more than either fix

The largest single divergence from human play is that the bot **plays on where
the human stops** — 55 cases against 19 the other way. It looks like a flaw and
it is not: 32 of the 55 are leftover Shivs, **no enemy in any of the 32 had
Thorns or any on-hit punishment**, and a held Shiv is lost at end of turn
anyway. The bot is right there; the human left roughly 128 damage unplayed.

**A human doing something differently is not evidence the bot is wrong.** Check
for the mechanism that would make it right before changing anything.

### Where the project actually stands

Act 1 completion, as a share of runs attempted: **19% → 56%** (6/31 on the
first day of logging, 28/50 in the most recent set; Fisher p = 0.0013, 356 runs
logged in total). The share of runs reaching the act 1 boss went 35% → 80%, and
reaching the act 2 boss 0% → 24%.

What has **not** improved is boss conversion: 55% → 70% at the act 1 boss,
p = 0.47, which is noise. The gains are in arriving alive, not in winning the
fight. One boss carries almost all of the act 1 shortfall — 31% survived
against 75% for every other act 1 boss, Fisher p = 0.0023 over 72 encounters —
and that is the only act 1 finding that passes a significance test.

---

## A slow launch is not a failed launch (2026-11-27)

**Evidence B — 4 of 10 recovery events in one unattended set.** Each printed
`restart FAILED` and then succeeded on the supervisor's next pass 60-80 seconds
later, one of them immediately after a cooling break. Nothing was broken: a
cold Steam start can outlast a single wait for the mod API, so the first
attempt times out while the game is still coming up.

Two costs. A wasted poll cycle each time, and — worse — it spent the `restarts`
counter that abandons the night at `MAX_RESTARTS`. That counter has to mean
"this is broken", not "Steam was slow".

`start_with_retry()` now wraps `start_bot()` with `RESTART_ATTEMPTS = 2`, used
by both `recover()` and the post-break resume. The game is closed between
attempts, because a game that launched and never answered the API is exactly
what needs relaunching. A launch that genuinely never comes up still returns
False promptly, so the outer loop can still give up.

Pinned from both sides, and mutation-checked: removing the retry, dropping the
close between attempts, never reporting failure, and ignoring the result each
fail the test that owns that behaviour. The "never comes up" direction matters
most — a retry that papered over a dead game would ground the bot silently.

---

## The map comparison was measuring the wrong thing (2026-11-30)

**Evidence A.** `shadow_analyze.py` compared the *screen the human landed on*
against the *node type the bot picked*. Those are different vocabularies: an
`Unknown` node resolves to an `event` screen — 6 times out of 6 in the capture
checked — so every one of those counted as a disagreement.

It reported **53%** map agreement where comparing nodes properly gives
**100%** on the same capture. That wrong number was most of the reason routing
looked like a weakness of this bot, and it came within one step of being
written up as a finding. It is also what retired the "fix the routing"
diagnosis recorded further up this file.

The map payload carries `current_position`, so the node actually taken is
readable from the next map record rather than inferred from what the screen
turned into. Three things that each produce a *confident wrong answer* rather
than a missing one if neglected:

- **The lookahead has to be unbounded.** A whole fight sits between two map
  screens, so the 8-record span used elsewhere left 27 of 39 map decisions
  unreadable.
- **It must stop at an act boundary.** A new act's `current_position` is its
  entry node, nowhere the player chose to go. Reading across it reported the
  entry node as the human's pick.
- **It must stop at a run boundary.** A capture holds every run played while
  the recorder was up; the 2026-11-21 one holds an abandoned floor-7 run before
  the win.

A position matching nothing on offer now comes back unclear rather than being
read off the position itself. 29 of 48 map decisions are unclear, which is
honest: unreadable, not guessed.

**And a test that proved nothing until a mutation check caught it.** The
act-boundary test used an entry node at coordinates matching none of the
offered nodes, so the comparison came back unreadable whether or not the
boundary was honoured. Rebuilt with the entry node colliding with a real
option — which is realistic, since grids repeat.

---

## One summary per run, and no reading across runs (2026-12-05)

Two follow-ups on the capture tooling, both closing gaps left half-done.

**Every reconstruction now stops at a run boundary.** Each one works out what
the human did by looking *forward*, and a capture holds every run played while
the recorder was up. The map comparison was guarded when it was rewritten;
`_next_same`, `_next_other`, the combat hand-diff and the event scan were not.

This is hardening, not a visible fix — the real capture gives identical figures
before and after, because its boundary was harmless by luck: the dying run
ended on an empty hand, so the hand-diff produced nothing. That is not a
property to rely on. The tests are therefore the only demonstration, and each
uses a boundary that is **not** benign, with a within-one-run twin: a guard
that refused to look forward at all would make everything unclear and destroy
the tool's coverage while looking like a success.

**The recorder writes one summary per run, not one per session.** A capture
holding an abandoned run and then a win described only the win, so the
abandoned run had no recorded outcome and the analysis re-derived run
boundaries from floor resets by hand, twice.

A run is summarised **on the menu** and nowhere earlier, because that is the
only place the profile's win counter is current — it still read 3 while the
player sat on a floor-50 event having already cleared the boss, and became 4 at
the menu. A floor reset without a menu in between is treated as a restart
rather than a win, since the counter cannot have moved. Each run inherits the
previous one's `wins_after` as its baseline, so a per-run delta costs no extra
profile read.

**Two mutations exposed weak work rather than weak tests.** One showed a
`self.live` guard in the restart check made no difference at all — before a run
is live `max_floor` is 0, so the comparison is against −2 and can never fire —
so it was removed rather than kept for reassurance. The other showed the
counter-inheritance line sat in a closure no test could reach; it is now a
method on the tracker, and two tests pin it.

---

## The deck that fights the final boss was never recorded (2026-12-05)

**Evidence A.** Deck snapshots fired on a hardcoded floor list,
`MILESTONE_FLOORS = (17, 33, 50)`. Act layouts move the boss, so across the
logged runs:

| boss | floors actually seen | in the old list? |
|---|---|---|
| act 1 | 17 | yes |
| act 2 | 33, **35** | 33 only |
| act 3 | **48**, 50 | 50 only |

Floor 48 is where *every* bot run that reached the final boss met it. So the
deck that fights the final boss had never once been recorded — including on the
run that won. The act 2 snapshot was lost whenever that act ran long.

This was previously filed as "the third milestone can never fire, remove it",
on the belief that the final boss is always floor 48. That was generalised from
the bot's own runs; a human run reached floor 50. **Removing the entry would
have been the wrong fix to the wrong bug.**

Snapshots now trigger on the **boss screen** rather than a floor number. Keys
stay `a{act}f{floor}`, so rows written before this read exactly as they did,
and `boss_deck(record, act)` resolves an act's snapshot without the caller
needing to know its floor — which is what `damage_per_round.py` now uses
instead of the literal `"a1f17"`.

Two things worth recording about the tests:

- **The existing tests encoded the bug.** They asserted the deck was recorded
  "at floor 17" using a fixture whose screen was `monster`. The fixture was
  unfaithful — floor 17 *is* a boss screen — and the assertion passed only
  because the trigger was the floor. Fixed, with the mirror added: a trash
  fight on the boss floor must *not* be snapshotted.
- **A mutation that nothing could catch found a real latent bug.** Nothing
  distinguished "first matching key" from "last", because an act has one boss
  and no fixture had two. Chasing it showed the keys were being sorted as
  *strings*, so `a3f100` would sort before `a3f48`. The tie-break is now
  defined (earliest floor — the boss the run met) and numeric.

---

## The potion artifact gets its own bucket, and the elite gap is not a finding (2026-12-08)

**A negative result first, recorded so it is not chased again.** Elites were
the weakest comparison against human play, and multi-enemy fights looked like
the reason: agreement read **20%** with three enemies alive against 57-67% with
one or two. It is not a finding. Most of that 20% was the potion step, and with
potion decisions separated the figures are:

| living enemies | agreement |
|---|---|
| 1 | 64% |
| 2 | 69% |
| 3+ | 48% (n=21) |

Still lower, but on 21 decisions and with **no mechanism**. The obvious
candidate — that the bot neglects AoE in crowds — is dead: of 11 three-enemy
divergences, the human played an AoE card where the bot did not **zero** times,
the bot did so twice, and in 8 neither did. Nothing to act on.

**The artifact that caused it now has a bucket.** The bot's potion step is a
standing decision — "this potion is worth drinking in this position" — and it
re-fires on every snapshot while the potion stays unspent. Counted as
card-choice disagreements, one becomes dozens, and it has now produced a wrong
headline figure **twice**: a single held Gambler's Brew put one boss fight at 2%
where its real figure is 58%, and the multi-enemy look above read 20% for 48%.
Both were one step from being reported.

Knowing the trap was not enough -- it was documented in this file and still
caught the next analysis. So `shadow_analyze.py` now separates these the way it
already separates leftover-play-vs-hold, counted **once per position** rather
than once per poll: 119 raw records in the 2026-11-21 capture collapse to 55
positions. Card-choice figures move to boss 69%, elite 58%, monster 72%.

Dropping them silently would be the other error. The bot wanting to drink in
fights a winning human held through is a real strategic question -- it keeps its
own line, named `policy:drink-vs-hold` rather than anything implying a defect,
because which side is right is not yet known and needs a measured set.

---

## A block card that enables something is not a plain Defend (2026-12-15)

**Evidence A, from live play.** Watching run 87, the user reported that the bot
held Survivor and Ricochet against 17 incoming and played a 5-Block Defend
instead. Survivor costs the same, gives **8** Block, and its discard would have
triggered Ricochet -- Sly, so discarded it plays free -- for 12 damage. Strictly
better on both axes, and passed over.

`card_db.is_sly` was not the problem: Ricochet is correctly flagged in both the
live payload and the static data. The problem is one word missing from one
regex. `_UTILITY_TEXT_RE` read

    draw | energy | dexterity | strength | retain

with no term for **discard** or **shiv**, so `_is_pure_block` answered True for

| card | text | what was invisible |
|---|---|---|
| Survivor | Gain 8 Block. Discard 1 card. | the Sly enabler |
| Cloak and Dagger | Gain 6 Block. Add 1 Shiv into your Hand. | the Shiv |

`_is_pure_block` exists so the value step can skip a card that only blocks when
nothing needs blocking. Both of these do something else, and both were being
treated as Defends -- **186 times across the logged runs** (124 Survivor, 62
Cloak and Dagger). Discarding a Sly card is the Silent's core win condition, and
the one function asking "does this block card do anything else?" could not see
it.

This is the **third** instance of the same bug class in this file: an
incomplete vocabulary list in a regex that reads card text. The first was
`_GAINS_ENERGY_RE` missing the energy image placeholder; the second was
`_UTILITY_TEXT_RE` missing it as well; this is the third. The lesson is not
"add the word" -- it is that **every such list is a hypothesis about the game's
vocabulary, and the game's vocabulary is not ours to assume.**

### Measured while investigating, and NOT acted on

Across 32,859 logged combat decisions, 6,888 had nothing attacking
(`incoming == 0`). Of those, 903 played a card the bot itself classifies as pure
block, and 197 did so with an attack playable instead.

That looks like a second finding and it is not yet one. 186 of the 903 are the
misclassification above, so the number is contaminated by the very bug being
fixed. It wants re-measuring after this change before anyone concludes the
leftover-energy rule spends on the wrong thing.

---

## A pause switch, because watching is what finds the bugs (2026-12-15)

Two of the bot's real defects were found by a person watching it play, not by
reading logs: the Sandpit death counter, and the Survivor/Ricochet play the
same evening. The logs held 186 instances of the second one and nobody noticed.
Both needed a closer look at a board that was about to change, so the bot now
stops on demand.

`logs/PAUSE` existing is the whole state. The loop checks **before every poll**,
so a pause takes effect in under a second and always lands *between* decisions
-- checked after the poll instead, it could land between playing a card and
reading the result, leaving the settle gate judging a board it never saw settle.

A file rather than a signal or a socket, for three reasons: anything can toggle
it, it survives a bot restart so a pause is not silently lost to recovery, and
it is visible -- a stray one explains a bot that will not start playing.

**The part that is easy to miss.** `run_set.py` declares a stall when the
decision log stops growing for `STUCK_MINUTES` (8) and restarts the bot. A
paused bot writes nothing, so without the switch being visible to the
supervisor too, any pause over eight minutes would be read as a freeze and
recovered from -- the exact opposite of what the watcher asked for. The
supervisor imports the same `is_paused`, rather than keeping its own copy of
the path, so the two cannot drift.

Bound to a key with a Windows shortcut hotkey; `scripts/README-pause.md` has
the steps, and an AutoHotkey line for anyone who wants it crisper.

**Two mutations found weak tests rather than confirming work.** Nothing pinned
the ordering, so a mutation that disabled the call entirely passed; and the
replacement test searched the source as *text*, so neutering the call to
`None and pause.wait_while_paused(...)` kept the substring and passed again.
It reads the loop as an AST now and requires the call to be a statement before
the poll.

---

## Damage comes first on a free turn (2026-12-15)

**Reported live three times in one session, each the same shape:** a turn when
nothing was attacking, spent on a card that did not advance the race. Defend
over an affordable Leg Sweep at floor 31; Backflip over three Strikes at floor
17 against a 182 HP Soul Fysh, twice.

Two separate causes, and the first is the more embarrassing.

### Leg Sweep was never even in the hand

`_is_dud_this_turn` writes off a Weak card when nothing is winding up. The
comment above that rule says, in full:

> The Block exemption matters and was missing: Leg Sweep reads "Apply 2 Weak.
> Gain 12 Block", so writing it off left the bot unable to play a 12-Block card
> at all -- it stacked two Defends for 10 instead.

The condition never had the exemption the comment describes. So Leg Sweep was
discarded as a dud on every buff turn and never reached `_playable_hand`.
One missing clause, `and not _card_block(card)`.

### Value outranked damage on turns where value changed nothing

The ladder puts value (rung 3) above damage (rung 4), which is right while a
fight is being survived and wrong on a free turn. Measured over 89 logged runs:
**1,043 turns** with nothing attacking where a non-damage card was played with
an affordable attack in hand, **314 of them on boss floors**.

`_step_value` now yields when nothing is attacking and an attack is affordable.
Powers and sequencing are untouched -- they sit at rungs 1.2 and 1.4, above
this -- so a Power still lands early where it scales best.

**This is the largest behavioural change the bot has had**, and the user's
call. The evidence only firmly supports the 64 pure-Defend cases; the rest are
draw and setup plays that are arguably fine. It wants a set either side.

### What was built and thrown away

A pre-emptive Weak rule with a `WEAK_WORTH_PREEMPTING = 2` threshold, at the
user's suggestion that one Weak is not worth a card. It worked, and it was
deleted: once the dud fix lets Leg Sweep into the hand, the existing ranking
already plays it, and a second mechanism for the same outcome is one more thing
to keep right. Its `_fight_ends_this_turn` guard turned out to be unreachable
as well -- that helper means a DeathBlow is winding up, and a DeathBlow is an
attack, so a branch requiring nothing to be attacking could never see one.

### And the pause switch could hang the whole test suite

A leftover `logs/PAUSE` hung every test that runs `BotLoop.run()`: those patch
`time.sleep` to a no-op, and `wait_while_paused` spins on sleep, so the
combination is an unbreakable busy-loop. The suite produced no output and no
failing test, and the cause looked like the combat change being made at the
time. A `conftest` fixture now redirects `PAUSE_FILE` for every test, because
the bot is right to block -- it is the tests that must not depend on a file
outside the repository.

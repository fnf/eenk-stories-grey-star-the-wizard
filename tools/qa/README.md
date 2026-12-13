# Grey Star shared QA suite (stdlib-only, no prose output)

One suite for all books. Per-book differences live in `bookNN/qa_config.py`
(data only). Shared scripts resolve the book dir from `--book` / `--book-dir`.

## Layout

- `Grey Star/tools/qa/` — shared scripts (this dir)
  - `qa_full.py` — main structural gate (knots/diverts/orphans/gates/checks)
  - `qa_fuzz.py` — random-walk reachability + static RNT unit + directed tests
  - `qa_montecarlo.py` — combat Monte Carlo (GS Staff/WILLPOWER branch for Grey Star books, wired book 01 Phase 5b; legacy LW model for non-GS books)
  - `qa_p8.py` — P8 regression, book-1-only behaviour (SKIP for 02-21)
  - `qa_ink_harness.py` — executable Ink pilot: drives the real compiled
    runtime via `inkcpp_cl -p` play mode on a scratch copy (first/last/
    advance/random policies, snapshot/restore equivalence, optional
    forced-RNT variant, optional `--ledger` variant).
    Manual/opt-in only, NOT in any `book.json` qa list yet. Counts/hashes
    only. Run: `py -3 tools/qa/qa_ink_harness.py --book 01 --steps 300`
    (add `--rnt 0..9` to force every `roll_rnt()` via a variant compile;
    snapshot at prompt 25 by default, `--snapshot-at 0` disables).
    `--ledger` injects a tracker line at every sect head and checks
    END/nobles/pack invariants per entry (alive END in 1..max, never entered
    dead, nobles/pack within caps, counters >= 0, weapons <= 2, no duplicate
    pack items; discipline count is INFO — GM books model it by rank).
    `--boundary CASE` (repeatable, auto-enables `--ledger`, advance
    policy) injects boundary VAR probes at the sect1 head before the
    tracker (END heal/clamp/zero/over, nobles cap/floor/over, weapons
    add/refuse/over, pack fill/over on simple-`pack_used` books only);
    oracle is obs0, negative controls report EXPECTED. Pilot: B01
    13/13 PASS/EXPECTED, B29 PASS+SKIP, B23 nobles cap200 PASS.
    `--policy advance` rotates least-recently-picked menu labels (labels
    stay in memory, never printed) and completes paged wizards that
    first/last/random loop in (needed for B29). Known finding: B29
    advance play crashes inkcpp_cl at sect291's wager choices (a `->->`
    return with no tunnel frame; same pattern censused in 25 B29 sects) —
    reproduces without the ledger; fix belongs in B29's enrich pipeline.
  - `qa_exploit_cycles.py` — read-only INFO census (strict for book 01 via cfg `exploit_cycles_strict`, Phase 5b) for same-visit FREE
    re-roll loops: intra-knot segment-graph SCCs over `sections_*.ink`
    that re-execute a `roll_rnt()` assignment with no consumption token
    (nobles/END/meal/item/combat/set-once flag) and no exit-only roll.
    Wired in book01 `book.json` qa (Phase 5b). Counts/
    section/stitch/var names only, never prose. Run:
    `py -3 tools/qa/qa_exploit_cycles.py --book 01` (add `--strict`
    to exit 1 on flagged-unallowlisted or stale/uncited allows).
  - `qa_combat_diff.py` — read-only INFO differential: canonical CRT
    (`tools/gen_crt.py` vs `engine/crt.ink`, 130 cells + ratio bands)
    vs each book's combat tunnels (canonical col/rnt/eloss/lloss core,
    in-loop exit precedence, brace-aware flag-clear audit on every
    exit). Dead-entry guards (B03-B08, 47 corpus-wide) are a separate
    INFO `deadguard=` class (no combat round runs; ruled benign, not
    flagged); guarded transforms catalogued INFO only. Manual/opt-in
    only, NOT in any `book.json` qa list yet. Run:
    `py -3 tools/qa/qa_combat_diff.py --book 01` (add `--strict` to
    exit 1 on crt/core/clear diffs; all 29 books clean at landing).
  - `qa_state_bfs.py` — path-sensitive BFS INFO complement to
    qa_full's stateless gate: state (knot, nobles, relevant items/
    flags, counters) over the 17 qa_fuzz discipline presets, veteran
    nobles threshold reps seeded, unknown atoms traversable+censused
    (may-reachability). Per-book `state_bfs_allow` in qa_config.py
    (B10 sect219 = ruled closed leg) + `--strict`. Manual/opt-in
    only, NOT in any `book.json` qa list yet. Run:
    `py -3 tools/qa/qa_state_bfs.py --book 02`
  - `qa_bfs_crt.py`, `qa_detail.py`, `qa_gaps.py`, `qa_signals.py`,
    `qa_unvisited.py` — book-01 diagnostics, invoke with `--book 01`
  - `_common.py` — path/config/knot/seed helpers (not a gate)
- `bookNN/qa_config.py` — per-book config: regexes, skips, ALLOW lists,
  expected combat/RNT counts+lists, fuzz/montecarlo parameters, toolkit path.

## How to run

From a book dir, or anywhere with `--book`:

```bash
cd Lone\ Wolf/book01
python ../tools/qa/qa_full.py --book 01
python ../tools/qa/qa_fuzz.py --book 01 200
python ../tools/qa/qa_p8.py --book 01
python ../tools/qa/qa_bfs_crt.py --book 01   # diagnostics, book 01 only

cd ../book02
python ../tools/qa/qa_full.py --book 02
python ../tools/qa/qa_fuzz.py --book 02 200
python ../tools/qa/qa_montecarlo.py --book 02

cd ../book03
python ../tools/qa/qa_full.py --book 03
python ../tools/qa/qa_fuzz.py --book 03 200
python ../tools/qa/qa_montecarlo.py --book 03

cd ../book04
python ../tools/qa/qa_full.py --book 04
python ../tools/qa/qa_fuzz.py --book 04 200
python ../tools/qa/qa_montecarlo.py --book 04

cd ../book05
python ../tools/qa/qa_full.py --book 05
python ../tools/qa/qa_fuzz.py --book 05 200
python ../tools/qa/qa_montecarlo.py --book 05

cd ../book06
python ../tools/qa/qa_full.py --book 06
python ../tools/qa/qa_fuzz.py --book 06 200
python ../tools/qa/qa_montecarlo.py --book 06

cd ../book07
python ../tools/qa/qa_full.py --book 07
python ../tools/qa/qa_fuzz.py --book 07 200
python ../tools/qa/qa_montecarlo.py --book 07

cd ../book08
python ../tools/qa/qa_full.py --book 08
python ../tools/qa/qa_fuzz.py --book 08 200
python ../tools/qa/qa_montecarlo.py --book 08
```

Or with an explicit dir (also used for temp-copy negative tests):

```bash
python Lone\ Wolf/tools/qa/qa_full.py --book-dir /tmp/book01_neg
```

QA reads `build/full/sections_*.ink` + `build/full/bookNN_full.json` only
(`qa_p8` additionally reads the toolkit/CRT text via the config path).
All scripts print counts/section-numbers/regexes only — never book prose.

## Failure vs info

Exit codes: 0 pass (or SKIP), 1 genuine violation, 2 usage/env error.

`qa_full` FAILS on: knots missing, unresolved diverts, orphans excl
start/terminals, unreachable_bfs (BFS from sect1 excl
start/terminals/orphan_allow; baseline clean on all 29 books),
choice-audit violations (many/dup/long/digits), healing
overlap, evade_max, RNT partition violations, mech_untodoed (minus ALLOW),
mech_nodigit (when scanned, minus ALLOW), danger/notice (config-listed),
readability over-limit (only when the book config marks it gating),
expected combat/RNT counts/lists mismatch, final JSON inkVersion mismatch
(validated only when the compiled JSON is present; absent prints SKIP),
bold_phantom, intro, todo (any TODO(..) remaining). INFO-only: terminals,
fanout, gated/continue lists, checkpoint missing, healing missing/counts,
readability stats, mech suppressed/hits.

`qa_fuzz` FAILS on: walk softlocks, static RNT_UNIT miss, directed-test fail.
INFO-only: gated/mandatory lists, visit coverage, unvisited sampling,
walk RNT outcomes, gated-only, combat-branch coverage, terminal split
(dead `game_over` terminals vs victory/other, hit counts), STATEFUL
census/stats (see below).

`qa_fuzz` main walk is stateful (info-only; gates unchanged): creation
CS/END/nobles rolled from rules.ink offsets, per-sect literal END/nobles/meal
effects, CRT combat sims parsed from `engine/crt.ink` with
`combat_result` routing at p=0.65 (else legacy movement). END<=0 ends a
walk (`dead_end`); nobles gates spend. The gated-reachability loop stays
legacy. Approximations counted in the STATEFUL census line (variable END
forms, variable combat stats, no progression/weapon bonuses beyond
combat spell/Weapon Skill +2, no consumable healing) make GM-book walks
pessimistic — read `dead_end_runs` as model output, not book balance.

`qa_montecarlo` FAILS on: parse-count mismatch vs config expects, mid-low
winrate outside ALLOW, drain/sword/shield/helm/waist advantage failures,
plus timeout/evade-death checks where the book config enables them.

`qa_p8` FAILS on any of its S1/S3/S4/S5 checks (book 01 only).

## ALLOW mechanism

Explicit per-book exceptions live in `bookNN/qa_config.py`:

- `mech_untodoed_allow` — e.g. book 02 allows sect 242 (documented false
  positive: digit+keyword prose hit with mechanics already encoded).
- `mech_nodigit_allow`, `healing_overlap_skip`, `readability_allow`,
  `rnt_mix_skip` / `rnt_bespoke_skip` / `rnt_unit_loop_skip`,
  `mc_allow_midlow` — same pattern: named lists with a comment.
- `expected_combat_list` / `expected_rnt_list` (+counts) — exact structural
  fingerprint; any drift fails the gate until the config is updated.

Overrides for ad-hoc checks: `qa_full.py` accepts `--expect-combat-knots`,
`--expect-combat-blocks`, `--expect-rnt-knots`, and `--allow-mech` (comma
list, e.g. `--allow-mech none`). These never touch build outputs.

## Determinism

All fuzz seeds derive from stable hashlib digests of the config name, plus a
fixed master seed for the random5 discipline sets. The same seed set is used
on every run on every machine. Monte Carlo uses fixed per-sect seeds.
No seeding depends on interpreter string randomization.

# Grey Star shared QA suite (stdlib-only, no prose output)

One suite for all books (01–04). Per-book differences live in
`bookNN/qa_config.py` (data only). Shared scripts resolve the book dir
from `--book` / `--book-dir` and read `build/full/sections_*.ink` (plus
the compiled JSON where a gate needs it). All scripts print counts and
section numbers only — never book prose.

## Layout

- `qa_full.py` — main structural gate: knots, unresolved diverts,
  orphans/unreachable (minus config allows), choice audit, RNT
  partitions, uncoded-mechanic prose scan (`mech_untodoed`), TODO
  census, bold-phantom, choice-newline and intro checks, expected combat/RNT
  fingerprints, readability stats.
- `qa_fuzz.py` — random-walk coverage plus static RNT unit checks.
  Grey Star model (`gs_combat_model` in qa_config): Staff
  WILLPOWER-spend combat sim (enemy loss × spend, CS−6 at
  WILLPOWER ≤ 0, evasion unlock round only) and only legal
  choose-5-of-7 Lesser Magick presets.
- `qa_montecarlo.py` — combat Monte Carlo. The Grey Star branch parses
  the CRT from `engine/crt.ink` at runtime and fails only on
  parse/count mismatch against the config fingerprints; win rates are
  report data (see `book01/decisions.log` (i)).
- `qa_state_bfs.py` — path-sensitive may-reach BFS complementing
  qa_full's stateless gate (unknown GS state atoms stay traversable
  and are censused). Strict when the book config sets
  `state_bfs_strict` (all four books set it) or with `--strict`.
- `qa_exploit_cycles.py` — read-only census of same-visit FREE
  re-roll loops; strict in every book via cfg `exploit_cycles_strict`.
- `qa_ink_harness.py` — drives the real compiled runtime via
  `inkcpp_cl` play mode on a scratch copy (first/last/advance/random
  policies, snapshot/restore, optional forced-RNT variant and
  `--ledger` invariant tracking). Wired in every book's qa list; the
  ledger/boundary modes remain manual runs.
- `qa_detail.py`, `qa_gaps.py`, `qa_signals.py`, `qa_unvisited.py` —
  diagnostics: TODO/detail census, signal coverage gaps, signal-vs-code
  cross-check, and unreachable-section census. `qa_unvisited` requires
  the unreachable set to equal the config `orphan_allow` list exactly
  (a stale allow fails too).
- `_common.py` — path/config/knot/seed helpers (not a gate).

Every book wires all ten gates in `book.json` (`qa_full`,
`qa_state_bfs`, `qa_ink_harness`, `qa_fuzz`, `qa_montecarlo`,
`qa_exploit_cycles`, `qa_gaps`, `qa_unvisited`, `qa_detail`,
`qa_signals`), run in order by `tools/build.py`.

## How to run

From the repo root:

```bash
python tools/qa/qa_full.py --book 01
python tools/qa/qa_fuzz.py --book 01 200
python tools/qa/qa_montecarlo.py --book 01
python tools/qa/qa_state_bfs.py --book 01 --strict
python tools/qa/qa_ink_harness.py --book 01 --steps 300
```

Or run the whole pipeline (QA included) with
`python tools/build.py --book 01`.

## Failure vs info

Exit codes: 0 pass (or SKIP), 1 genuine violation, 2 usage/env error.

- `qa_full` FAILS on: missing knots, unresolved diverts, orphans /
  unreachable sections (excl. config allows), choice-audit violations,
  RNT partition violations, `mech_untodoed` (minus ALLOW), danger /
  notice legs listed in config, expected combat/RNT counts and lists,
  missing compiled JSON, bold phantom, choice-newline, intro shape, any remaining
  TODO, gated-count census mismatch (when `expected_gated_count`
  is pinned). Readability is INFO-only unless the book config
  sets `readability_fail`.
- `qa_fuzz` FAILS on: walk softlocks, static RNT_UNIT misses.
  Coverage and walk statistics are INFO-only (directed tests are
  skipped for Grey Star books: `DIRECTED_SKIPPED=OK`).
- `qa_montecarlo` (Grey Star branch) FAILS on parse/count mismatch vs
  config expects only; win% per combat cell is report data.
- `qa_state_bfs` FAILS (strict mode) on unallowed graph-only sections.
- `qa_exploit_cycles` FAILS (strict mode) on flagged, stale, or
  uncited allows.

## ALLOW mechanism

Explicit per-book exceptions live in `bookNN/qa_config.py`, each with
a comment giving the reason (and a matching `decisions.log` entry for
the book):

- `orphan_allow` — sections unreachable in the source graph, kept
  as-is (Book 1: sects 110 and 342; enforced exactly by qa_unvisited).
- `mech_untodoed_allow`, `signal_nocode_allow` — prose hits whose
  mechanics are documented flavour with no player state change.
- `rnt_bespoke_skip` — RNT shapes the generic partition parser cannot
  express (compensated by qa_fuzz's static enumeration).
- `expected_combat_list` / `expected_rnt_list` (+ counts) — exact
  structural fingerprints; drift fails the gate until the config is
  updated deliberately.
- `exploit_cycles_strict`, `state_bfs_strict` — make the INFO censuses
  gating for that book.

No ALLOW grows without a `decisions.log` entry for the book.

## Determinism

All fuzz seeds derive from stable hashlib digests plus fixed master
seeds; Monte Carlo uses fixed per-section seeds. The same seed set is
used on every run on every machine, and no seeding depends on
interpreter string randomization. For byte-identical `.bin` rebuilds
also pin `SOURCE_DATE_EPOCH` (see `TOOLCHAIN.md`).

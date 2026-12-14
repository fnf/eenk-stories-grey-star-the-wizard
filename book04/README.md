# Book 4 — War of the Wizards

Per-book workspace for the fourth Grey Star port: build configuration,
character-creation rules (fresh and veteran paths), and rulings for
this book. Shared engine and pipeline code live in the repo-level
`engine/` and `tools/` directories; this folder holds only Book 4
data and original Ink.

## Files

- `book.json` — build/QA configuration consumed by the shared tools
  (materials layout, 360 section chunks, pipeline steps, ingest
  signals, including a named signal for each Higher Magick).
- `rules.ink` — Book 4 rules, including the `new_character` creation
  tunnel called by the generated book main. Fresh characters roll
  only Combat Skill (RNT + 10), start with fixed Willpower 50 and
  fixed Endurance 30, choose 5 of 7 Lesser Magicks and 4 of 6 Higher
  Magicks (kept in the engine's separate Higher Magicks list), and
  choose whether the Moonstone is carried in hand or in the Backpack.
  The veteran path offers both Combat Skill readings (retain by
  stepper, or re-roll), sets Willpower to 50 plus the final carried
  score and Endurance to 30 plus the final carried score, keeps the
  prior five Lesser Magicks plus one more, reaches five Higher
  Magicks in total, and transfers kept equipment onto a fresh chart
  (see `decisions.log`).
- `qa_config.py` — QA configuration: regex tokens, the (empty)
  orphan allow-list, creation-rule asserts, measured Phase 3
  `expected_*` fingerprints (combat/RNT lists and params, gated
  census, terminals, images), and directed asserts for the coded
  Book 4 mechanics.
- `decisions.log` — short rulings and deferred items for this book.
- `tools/enrich_p1.py` / `tools/enrich_p2.py` — the Phase 2 enrich
  passes on the shared enrich harness (mechanic coding, body
  effects, choice gates; Phase 3 added long-knot pagination).
- `build.sh` — thin wrapper delegating to the shared orchestrator.

## Building

Fetch the local source materials first (see the repo-level
`TOOLCHAIN.md`), then run:

    ./build.sh

or equivalently `python tools/build.py --book 04` from the repo root.
Toolchain binary locations are supplied through environment variables
only; never write local paths into tracked files (see
`CONTRIBUTING.md`). `tools/build.py` defaults `SOURCE_DATE_EPOCH` to the HEAD
commit time when unset/invalid, so plain rebuilds are
byte-identical per commit; set it explicitly to pin a
different value.

Build outputs and generated section drafts stay in ignored directories
and are never committed; neither is any book prose.

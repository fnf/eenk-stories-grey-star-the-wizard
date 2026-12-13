# Book 3 — Beyond the Nightmare Gate

Per-book workspace for the third Grey Star port: build configuration,
character-creation rules (fresh and veteran paths), and rulings for
this book. Shared engine and pipeline code live in the repo-level
`engine/` and `tools/` directories; this folder holds only Book 3
data and original Ink.

## Files

- `book.json` — build/QA configuration consumed by the shared tools
  (materials layout, 350 section chunks, pipeline steps, ingest
  signals).
- `rules.ink` — Book 3 rules, including the `new_character` creation
  tunnel called by the generated book main. The veteran path offers
  both score readings (retain previous Combat Skill/Endurance by
  stepper, or re-roll all scores), always re-picks Willpower by the
  completed-books tier, keeps the prior five Magicks plus one
  additional Magick, and transfers kept equipment (Backpack and Herb
  Pouch contents included) onto a fresh chart (see `decisions.log`).
- `qa_config.py` — QA configuration: regex tokens, the orphan
  allow-list, measured `expected_*` fingerprints, and directed
  knot/choice/rules asserts (see `decisions.log`).
- `decisions.log` — short rulings and deferred items for this book.
- `build.sh` — thin wrapper delegating to the shared orchestrator.

## Building

Fetch the local source materials first (see the repo-level
`TOOLCHAIN.md`), then run:

    ./build.sh

or equivalently `python tools/build.py --book 03` from the repo root.
Toolchain binary locations are supplied through environment variables
only; never write local paths into tracked files (see
`CONTRIBUTING.md`). `tools/build.py` defaults `SOURCE_DATE_EPOCH` to the HEAD
commit time when unset/invalid, so plain rebuilds are
byte-identical per commit; set it explicitly to pin a
different value.

Build outputs and generated section drafts stay in ignored directories
and are never committed; neither is any book prose.

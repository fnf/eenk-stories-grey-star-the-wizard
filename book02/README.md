# Book 2 — The Forbidden City

Per-book workspace for the second Grey Star port: build configuration,
character-creation rules (fresh and veteran-of-Book-1 paths), and
rulings for this book. Shared engine and pipeline code live in the
repo-level `engine/` and `tools/` directories; this folder holds only
Book 2 data and original Ink.

## Files

- `book.json` — build/QA configuration consumed by the shared tools
  (materials layout, 310 section chunks, pipeline steps, ingest signals).
- `rules.ink` — Book 2 rules, including the `new_character` creation
  tunnel called by the generated book main. The veteran path transfers
  Book 1 combat skill, endurance, magicks, weapons and Special Items
  onto a fresh chart (see `decisions.log`).
- `qa_config.py` — QA configuration, including the measured
  `expected_*` fingerprints from the Phase 4 full build.
- `decisions.log` — short rulings and deferred items for this book.
- `build.sh` — thin wrapper delegating to the shared orchestrator.

## Building

Fetch the local source materials first (see the repo-level `TOOLCHAIN.md`),
then run:

    ./build.sh

or equivalently `python tools/build.py --book 02` from the repo root.
Toolchain binary locations are supplied through environment variables
only; never write local paths into tracked files (see `CONTRIBUTING.md`).

Build outputs and generated section drafts stay in ignored directories
and are never committed; neither is any book prose.

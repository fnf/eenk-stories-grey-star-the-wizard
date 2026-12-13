# Book 1 — Grey Star the Wizard

Per-book workspace for the first Grey Star port: build configuration,
character-creation rules, and rulings for this book. Shared engine and
pipeline code live in the repo-level `engine/` and `tools/` directories;
this folder holds only Book 1 data and original Ink.

## Files

- `book.json` — build/QA configuration consumed by the shared tools
  (materials layout, section chunks, pipeline steps, ingest signals).
- `rules.ink` — Book 1 rules, including the `new_character` creation
  tunnel called by the generated book main.
- `qa_config.py` — complete QA configuration for the wired gates in
  `book.json` (fingerprints, allow-lists, strict-mode flags).
- `decisions.log` — short rulings and deferred items for this book.
- `build.sh` — thin wrapper delegating to the shared orchestrator.

## Building

Fetch the local source materials first (see the repo-level `TOOLCHAIN.md`),
then run:

    ./build.sh

or equivalently `python tools/build.py --book 01` from the repo root.
Toolchain binary locations are supplied through environment variables
only; never write local paths into tracked files (see `CONTRIBUTING.md`).

Build outputs and generated section drafts stay in ignored directories
and are never committed; neither is any book prose.

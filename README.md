# Grey Star the Wizard — eenk (X4) port

Playable ports of the *World of Lone Wolf* Grey Star books for the custom
eenk firmware on the USB-locked Xteink X4, written in Ink.

Books (Project Aon, in order):

1. [Grey Star the Wizard](https://www.projectaon.org/en/Main/GreyStarTheWizard)
2. [The Forbidden City](https://www.projectaon.org/en/Main/TheForbiddenCity)
3. [Beyond the Nightmare Gate](https://www.projectaon.org/en/Main/BeyondTheNightmareGate)
4. [War of the Wizards](https://www.projectaon.org/en/Main/WarOfTheWizards)

Rules: [Readers' Handbook — World of Lone Wolf](https://www.projectaon.org/en/ReadersHandbook/WorldofLoneWolf)
and [combat rules](https://www.projectaon.org/en/ReadersHandbook/WorldofLoneWolfCombat).
Grey Star mechanics differ from Lone Wolf (Combat Skill / Endurance /
Willpower, 5 of 7 Lesser Magicks, Wizard's Staff combat spending
Willpower); see `TOOLCHAIN.md` and each book's `rules.ink`.

Status: Books 1–4 (*Grey Star the Wizard* / *The Forbidden City* /
*Beyond the Nightmare Gate* / *War of the Wizards*) are complete and built by
`python tools/build.py --book 01` / `python tools/build.py --book 02` /
`python tools/build.py --book 03` / `python tools/build.py --book 04`
(all QA gates wired in their pipelines).

Layout:

- `tools/` — shared build pipeline (`build.py`, `package_media.py`, …)
- `engine/` — shared Ink engine (`toolkit.ink`, generated `crt.ink`)
- `bookNN/` — per-book port workspaces (from the shared pipeline, never
  copied from another book)

Quickstart: `./download_books.sh` fetches the Project Aon source
materials into the gitignored `./Materials/` directory (or set
`GREYSTAR_MATERIALS` / pass `--dest`); then see `TOOLCHAIN.md`.

## Converter manifest (`eenk-converter.json`)

`eenk-converter.json` (repo root) is the eenky converter manifest:
eenky reads it to list and build the available books directly from
this repo. It lists all four completed books. Each item downloads
the Project Aon EPUB + XHTML zip and the real front cover
(`cover.jpg`, gamebooks.org gallery): eenky fetches only manifest
downloads before running `tools/build.py`, and the Project Aon
EPUBs carry no cover, so the cover entry is required for eenky
builds (local builds fetch the same file via `download_books.sh`).
Each item's `lastUpdateTime` is
the committer time (UTC) of the last commit that changed that book's
output-determining files (`bookNN/rules.ink`, `bookNN/tools/`,
`bookNN/book.json`, plus shared output-determining
`engine/toolkit.ink`/`engine/crt.ink`/`tools/draft.py`,
`tools/ingest.py`, `tools/fix_bold_cond.py`, `tools/gs_common.py`,
`tools/gs_ops.py`, `tools/gen_crt.py`) — never a
shared/cloned timestamp. After
committing a book change, run
`python tools/update_last_update_times.py`, commit the
converter-only follow-up, and `--check` will list any stale entries.

This is a single public-safe repo: no private/public sync pair, and no
local-machine details (absolute paths, toolchain or materials locations)
in any tracked file — local values go in environment variables only.
Book text and raw materials are never committed (see `.gitignore`).

Original code in this repo is MIT (see `LICENSE`). Book material itself
remains under the Project Aon license (personal use only, no
redistribution) and is not included here.

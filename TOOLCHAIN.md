# Toolchain

Pipeline: Ink source → `inklecate` → story `.json` → `inkcpp_cl` → `.bin`
(header/media packaging via `tools/package_media.py`), orchestrated by
`tools/build.py` from each book's `book.json` pipeline list.

## Environment variables (local values stay out of the repo)

| Variable | Meaning |
|---|---|
| `INKLECATE` | Path to the `inklecate` binary (or put it on `PATH`) |
| `INKCPP_CL` | Path to the `inkcpp_cl` binary (or put it on `PATH`) |
| `PYTHON` | Python interpreter for manual tool runs (`build.py` itself always uses its own interpreter for subprocesses) |
| `GREYSTAR_MATERIALS` | Optional override for your local Project Aon materials directory. Unset defaults to `./Materials` in this repo (gitignored), filled by the download script below |

The Ink binaries ship with the eenky desktop app (Ink toolchain under its
`resources/ink` directory). Point the variables above at your local copy;
never commit those paths.

## Downloading materials (do this first)

Fetch the Project Aon raws locally (EPUB + XHTML zip per book, `gs`
series codes `01gstw`/`02tfc`/`03btng`/`04wotw`; Project Aon publishes
no PDF for these books):

    ./download_books.sh                    (all 4 books)
    ./download_books.sh 1 1                (book 1 only, LW-style range)
    python tools/download_materials.py --book 01 --force

Destination: `./Materials` (gitignored) by default, or `--dest DIR` /
`$GREYSTAR_MATERIALS` for a directory outside the repo. The script is
stdlib-only, idempotent (valid existing downloads are skipped), extracts
each XHTML zip into `<book>/xhtml/`, and writes a per-book `README.md`
and `book_index.tsv` into the Materials dir. Materials are personal-use
Project Aon raws: never commit them (`.gitignore` enforces this).

## Building

    python tools/build.py --book 01

(requires `book01/book.json`; per-book steps such as ingest/draft/enrich
land with each book's scaffold). Shipping builds require a usable
`inkcpp_cl` and never package a stale `.bin`; `package_media --check`
runs before packing. After any draft/enrich regeneration, run
`tools/fix_bold_cond.py` before compiling (bare `**` at line start is
parsed by inklecate as a choice).

## In-repo tools (self-contained repo)

This repository stands alone: every tool needed to build and QA the books
lives under `tools/` here, and nothing imports from, reads from, or
depends on any other repository. Shared patterns were copied in and
adapted (Grey Star mechanics, books 01-04, env-var-only configuration);
check with `python tools/check_no_local_paths.py` (the gate also rejects
other-repo references).

| Tool | Purpose |
|---|---|
| `tools/download_materials.py` | Download Project Aon EPUB/XHTML raws locally (via `./download_books.sh`) |
| `tools/build.py` | Per-book pipeline runner (ingest/draft/enrich/QA/build steps from `book.json`) |
| `tools/ingest.py` | Structural parse of raw section files (link graph, signals) |
| `tools/draft.py` | Auto-draft sections to Ink from ingest output + `book.json` signals |
| `tools/fix_bold_cond.py` | Prefix bare line-start `**` so inklecate does not read phantom choices |
| `tools/package_media.py` | `.bin`/`.eenk` packaging + `--check` |
| `tools/gen_crt.py` | Generate `engine/crt.ink` Combat Results Table (re-verify values per book) |
| `tools/gs_common.py` | Chunk/knot harness for per-book enrich scripts |
| `tools/gs_ops.py` | Shared section-transformation ops for enrich passes |
| `tools/prune_checkpoints.py` | Drop useless manual checkpoints before compile |
| `tools/update_last_update_times.py` | Maintain converter `lastUpdateTime` from this repo's git history |
| `tools/qa/` | QA suite: `qa_full` (structural gates), `qa_fuzz` (random-walk + coverage), `qa_state_bfs`, `qa_exploit_cycles`, `qa_ink_harness` (drives real inkcpp_cl play mode), `qa_montecarlo` (combat sim), plus detail/gaps/signals/unvisited helpers |
| `engine/toolkit.ink` | Shared Grey Star engine (CS/ENDURANCE/WILLPOWER, Lesser Magicks, Staff combat skeleton) |

Scaffold notes: `qa_fuzz` carries the generic walk/coverage core only -
per-book directed checks are authored fresh per book. `qa_montecarlo`'s GS branch
(Staff WILLPOWER-spend model, CRT parsed from `engine/crt.ink`) was
wired and gated at Book 01 in Phase 5b (decisions.log (i)). `engine/crt.ink` is
generator output; regenerate with `gen_crt.py`, never hand-edit.

## No-local-paths gate

    python tools/check_no_local_paths.py --install-hook
    python tools/check_no_local_paths.py --staged

The hook fails any commit whose staged files contain absolute local
paths or drive-letter paths. Commit authorship elsewhere is unaffected.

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
| `GREYSTAR_MATERIALS` | Your local directory holding the Project Aon raw materials (outside this repo; required, there is no in-repo default) |

The Ink binaries ship with the eenky desktop app (Ink toolchain under its
`resources/ink` directory). Point the variables above at your local copy;
never commit those paths.

## Building

    python tools/build.py --book 01

(requires `book01/book.json`; per-book steps such as ingest/draft/enrich
land with each book's scaffold). Shipping builds require a usable
`inkcpp_cl` and never package a stale `.bin`; `package_media --check`
runs before packing. After any draft/enrich regeneration, run
`tools/fix_bold_cond.py` before compiling (bare `**` at line start is
parsed by inklecate as a choice).

## No-local-paths gate

    python tools/check_no_local_paths.py --install-hook
    python tools/check_no_local_paths.py --staged

The hook fails any commit whose staged files contain absolute local
paths or drive-letter paths. Commit authorship elsewhere is unaffected.

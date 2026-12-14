#!/usr/bin/env python3
"""Single build orchestrator for Grey Star the Wizard Books 1-4.

Replaces bookXX/build.sh (now thin wrappers exec'ing this script).
Steps come from bookXX/book.json ``pipeline`` in order; QA honours the
``qa`` list. Any step failure stops the build, names the step, and
propagates its exit code.

Usage:
    python tools/build.py --book 01 [--skip-qa] [--skip-compile]
                          [--skip-compile-bin] [--all]
                          [--cover PATH] [--thumbnail PATH]
                          [--with-media] [--with-eenk]
    --skip-qa          skip QA scripts
    --skip-compile     skip inklecate + inkcpp_cl (Python steps + QA only)
    --skip-compile-bin skip only the inkcpp_cl .bin step (.json still built)
    --cover PATH       optional cover image override (JPG/PNG, any size);
                       implies --with-media (see tools/package_media.py)
    --thumbnail PATH   optional thumbnail override (else @thumbnail/cover)
    --with-media       build .media sidecar (cover+thumbnail+inline art);
                       refreshes the 128B .bin header (flags bit0=.media
                       exists, bit1=@autocheckpoint in meta, so shipped
                       books are flags=3 with media, 2 without) so the
                       firmware loads it; needs Pillow + compiled .json/.bin.
                       (The title header itself is now stamped automatically
                       after every compile, with or without this flag.)
    --with-eenk        also write bookNN_full.eenk ZIP (.bin + .media);
                       implies --with-media
Env: GREYSTAR_MATERIALS, INKLECATE, INKCPP_CL, SOURCE_DATE_EPOCH
(defaults to the HEAD commit time when unset/invalid, so plain
rebuilds are deterministic; see ensure_source_date_epoch).
See ../TOOLCHAIN.md.
Subprocesses always use sys.executable (no python/python3 guessing).

Compiler resolution:
    inklecate: $INKLECATE > PATH (inklecate|inklecate2).
               Missing (without --skip-compile) is ERROR exit 1 with
               install guidance -- never WARN-and-exit-0.
    inkcpp_cl: $INKCPP_CL > PATH. Missing is WARN for plain JSON-only
               builds (bin optional; final .eenk comes from the eenky
               GUI); a failing run is ERROR. Shipping builds
               (--with-media/--with-eenk/--cover/--thumbnail) REQUIRE a
               usable inkcpp_cl: missing is ERROR exit 1, never a stale
               .bin packaged under a fresh .media. --skip-compile or
               --skip-compile-bin combined with a shipping flag is
               likewise ERROR. Shipping runs package_media --check
               (every inline IMAGE must resolve) before packing.
               Review round 2 caveat: every book's default pipeline also
               runs qa_ink_harness, which needs inkcpp_cl to replay
               the story and exits 2 without it -- so a default
               build effectively requires inkcpp_cl even when the
               .bin itself is optional (--skip-qa restores JSON-only).

book.json schema (JSON has no comments -- this docstring is the note):
    id               "01"|"02"|"03"|"04"
    code             Project Aon code (per-book, from Project Aon)
    number           1..4 (human book number; summary titles, hints)
    title            header @title, e.g. "Grey Star the Wizard"
    author           header @author (per-book)
    materials_dir    dir under $GREYSTAR_MATERIALS, e.g. "01 - Grey Star the Wizard"
    source_subdir    raws under materials_dir (layout per book)
    cover_src        fallback cover JPG basename in materials_dir
    cover_epub       EPUB basename holding 600x800 cover.jpg (preferred)
    cover_name       build output name ("cover.jpg")
    section_count    per-book section total (from source)
    chunks           [[lo,hi],...] per book (chunk filenames derived)
    includes         INCLUDE lines for the main .ink, e.g.
                     ["../../../engine/crt.ink", "../../../engine/toolkit.ink",
                      "../../rules.ink"] (shared engine + per-book rules)
    pipeline         ordered build steps: "gen_crt", "ingest", "draft",
                     "enrich_pN..." (existing per-book order), optional
                     "fix_bold_cond" (only where the book used it),
                     "compile", "qa". ("prune_checkpoints" is legacy and unused:
                     @autocheckpoint replaced manual checkpoint tags.)
    qa               shared QA scripts, e.g. ["qa_full","qa_fuzz"]
    summary_title    "Book N" (ingest summary.md heading)
    signal_method_note  null or the word-boundary note
    signals          [{name, keywords[], word_boundary}] -- ingest signals
                     as data (per-book signal set)
    build_notes      optional extra end-of-build lines
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

GS_ROOT = Path(__file__).resolve().parent.parent
BOOKS = ("01", "02", "03", "04")
# No in-repo toolchain fallback (single public repo): inklecate comes from $INKLECATE or PATH.


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # Old build.sh exited 1 (not 2) on unknown args; keep that.
        self.print_usage(sys.stderr)
        print("build.py: error: " + str(message), file=sys.stderr)
        sys.exit(1)


def load_book(book):
    path = GS_ROOT / ("book" + book) / "book.json"
    try:
        f = path.open(encoding="utf-8")
    except FileNotFoundError:
        # Review round 2: --all / a future book number used to die
        # with a raw traceback after earlier books had built.
        print("ERROR: missing %s (book %s is not scaffolded yet)"
              % (path, book), file=sys.stderr)
        raise SystemExit(1)
    with f:
        return json.load(f)


def resolve_materials():
    env = os.environ.get("GREYSTAR_MATERIALS")
    if env:
        return Path(env)
    # Default: the gitignored ./Materials dir filled by download_books.sh.
    return GS_ROOT / "Materials"


def validate_materials(book, cfg, mat):
    if mat is None:
        print("ERROR: no Materials directory resolved (see TOOLCHAIN.md).", file=sys.stderr)
        return False
    want = mat / cfg["materials_dir"]
    if not want.is_dir():
        num = cfg.get("number", int(book))
        print("ERROR: Materials not found at " + str(want), file=sys.stderr)
        print("Fetch them first: python tools/download_materials.py --book "
              + str(num).zfill(2) + " (or set GREYSTAR_MATERIALS; see TOOLCHAIN.md).",
              file=sys.stderr)
        return False
    return True


def ensure_source_date_epoch():
    """Default-pin $SOURCE_DATE_EPOCH for deterministic packaging.

    tools/package_media.py timestamps the .bin header and ZIP
    entries from SOURCE_DATE_EPOCH; unset/invalid used to fall
    back to the wall clock, so two plain builds of identical
    sources produced different .bin bytes (Book 3 review
    rounds (j)/(k) could only claim determinism under a
    caller-pinned SDE). A caller-set valid value always wins;
    unset/invalid defaults to the HEAD commit time (0 when git
    is unavailable), exported into the environment so every
    subprocess inherits it."""
    raw = os.environ.get("SOURCE_DATE_EPOCH", "").strip()
    if raw:
        try:
            int(raw)
            return
        except ValueError:
            pass
    epoch = 0
    try:
        r = subprocess.run(["git", "log", "-1", "--format=%ct"],
                           cwd=str(GS_ROOT), capture_output=True,
                           text=True, timeout=15)
        if r.returncode == 0:
            epoch = int(r.stdout.strip())
    except Exception:
        epoch = 0
    os.environ["SOURCE_DATE_EPOCH"] = str(epoch)
    print("SOURCE_DATE_EPOCH unset/invalid: defaulting to %d "
          "(HEAD commit time) for deterministic packaging" % epoch)


def run_step(label, cmd, cwd=None):
    """Run one command; return exit code. Prints === cmd === like build.sh."""
    print("=== " + " ".join(str(c) for c in cmd) + " ===")
    sys.stdout.flush()
    try:
        r = subprocess.run(cmd, cwd=str(cwd or GS_ROOT))
    except FileNotFoundError as e:
        print("ERROR: step '" + label + "' cannot start: " + str(e), file=sys.stderr)
        return 1
    if r.returncode != 0:
        print("BUILD FAILED at step '" + label + "' (exit "
              + str(r.returncode) + ")", file=sys.stderr)
    return r.returncode


def resolve_inklecate():
    env = os.environ.get("INKLECATE")
    if env:
        return env
    for name in ("inklecate", "inklecate2"):
        hit = shutil.which(name)
        if hit:
            return hit
    return None


def resolve_inkcpp():
    env = os.environ.get("INKCPP_CL")
    if env:
        return env
    return shutil.which("inkcpp_cl") or ""


def usable_binary(path):
    if not path:
        return False
    p = Path(path)
    if p.exists():
        return True
    return shutil.which(str(path)) is not None


def step_compile(book):
    full = GS_ROOT / ("book" + book) / "build" / "full"
    ink_src = full / ("book" + book + "_full.ink")
    ink_json = full / ("book" + book + "_full.json")
    ink = resolve_inklecate()
    if not usable_binary(ink):
        print("ERROR: inklecate not found. Install from "
              "https://github.com/inkle/ink/releases/tag/v1.1.1", file=sys.stderr)
        print("  or open " + str(ink_src) + " in eenky for one-click compile. "
              "See ../TOOLCHAIN.md.", file=sys.stderr)
        print("  (set $INKLECATE, add inklecate to PATH, or use --skip-compile)",
              file=sys.stderr)
        return 1
    rc = run_step("compile:inklecate",
                  [ink, "-o", str(ink_json), str(ink_src)])
    if rc:
        return rc
    if not ink_json.exists():
        print("ERROR: step 'compile:inklecate' produced no "
              + str(ink_json), file=sys.stderr)
        return 1
    return 0


def step_compile_bin(book, require=False):
    full = GS_ROOT / ("book" + book) / "build" / "full"
    ink_json = full / ("book" + book + "_full.json")
    ink_bin = full / ("book" + book + "_full.bin")
    cpp = resolve_inkcpp()
    if os.environ.get("INKCPP_CL") and not usable_binary(cpp):
        # Review round 3: an env-set but unusable INKCPP_CL fails
        # closed (mirrors inklecate), so a stale .bin is never kept
        # beside fresh .ink/.json while QA passes on the fresh JSON.
        print("ERROR: $INKCPP_CL is set but not usable: %s "
              "(fix the path or unset it to fall back to PATH)" % cpp,
              file=sys.stderr)
        return 1
    if not usable_binary(cpp):
        if require:
            print("ERROR: inkcpp_cl not found but a shipping build "
                  "(--with-media/--with-eenk) requires a fresh .bin; "
                  "refusing to package a stale .bin. Set $INKCPP_CL to "
                  "eenky resources/ink/win/inkcpp_cl.exe (see TOOLCHAIN.md).",
                  file=sys.stderr)
            return 1
        print("WARN: inkcpp_cl not found. Get it via eenky "
              "(https://github.com/t0mg/eenky/releases,",
              file=sys.stderr)
        print("  resources/ink/win/inkcpp_cl.exe) or open the .ink in eenky "
              "for one-click .eenk.", file=sys.stderr)
        return 0
    if require:
        # Shipping build: drop stale .media/.eenk before recompiling
        # so a failed QA run cannot leave a fresh .bin (flags derived
        # from .media existence) paired with old media. Media is
        # repacked only after QA passes (pending_media in build_book).
        for _stale in (full / ("book" + book + "_full.media"),
                       full / ("book" + book + "_full.eenk")):
            if _stale.exists():
                _stale.unlink()
    return run_step("compile:inkcpp_cl",
                    [cpp, "-o", str(ink_bin), str(ink_json)])


def step_qa(book, cfg):
    for qa in cfg.get("qa", []):
        script = GS_ROOT / "tools" / "qa" / (qa + ".py")
        if not script.exists():
            print("ERROR: step 'qa:" + qa + "' missing script "
                  + str(script), file=sys.stderr)
            return 1
        rc = run_step("qa:" + qa,
                      [sys.executable, str(script), "--book", book])
        if rc:
            return rc
    return 0


def step_media(book, cover=None, thumbnail=None, with_eenk=False):
    """Optional .media (+ .eenk) step (package_media.py)."""
    # Ship-artifact gate: verify every inline IMAGE resolves before
    # packing (package_media --check exits 1 on any missing local IMAGE).
    check_cmd = [sys.executable, str(GS_ROOT / "tools" / "package_media.py"),
                 "--book", book, "--check"]
    if cover:
        check_cmd += ["--cover", cover]
    if thumbnail:
        check_cmd += ["--thumbnail", thumbnail]
    rc = run_step("media:check", check_cmd)
    if rc:
        return rc
    cmd = [sys.executable, str(GS_ROOT / "tools" / "package_media.py"),
           "--book", book]
    if cover:
        cmd += ["--cover", cover]
    if thumbnail:
        cmd += ["--thumbnail", thumbnail]
    if with_eenk:
        cmd += ["--with-eenk"]
    return run_step("media", cmd)


def step_header(book):
    """Always stamp 128B title header so plain rebuilds keep titles."""
    cmd = [sys.executable, str(GS_ROOT / "tools" / "package_media.py"),
           "--book", book, "--header-only"]
    return run_step("header", cmd)


def build_book(book, skip_qa=False, skip_compile=False, skip_bin=False,
               cover=None, thumbnail=None, with_media=False, with_eenk=False):
    cfg = load_book(book)
    mat = resolve_materials()
    print("BOOK=" + book + " (" + cfg.get("title", "") + ")")
    print("MAT=" + str(mat))
    if not validate_materials(book, cfg, mat):
        print("BUILD FAILED at step 'materials' (exit 1)", file=sys.stderr)
        return 1
    book_dir = GS_ROOT / ("book" + book)
    pending_media = False
    for step in cfg.get("pipeline", []):
        if step == "gen_crt":
            rc = run_step("gen_crt", [sys.executable,
                                      str(GS_ROOT / "tools" / "gen_crt.py"),
                                      "--book", book])
        elif step == "ingest":
            rc = run_step("ingest", [sys.executable,
                                     str(GS_ROOT / "tools" / "ingest.py"),
                                     "--book", book])
        elif step == "draft":
            rc = run_step("draft", [sys.executable,
                                    str(GS_ROOT / "tools" / "draft.py"),
                                    "--book", book, "--force"])
        elif step.startswith("enrich_"):
            rc = run_step(step, [sys.executable,
                                 str(book_dir / "tools" / (step + ".py"))])
        elif step == "fix_bold_cond":
            rc = run_step("fix_bold_cond", [sys.executable,
                                            str(GS_ROOT / "tools"
                                                / "fix_bold_cond.py"),
                                            "--book", book])
        elif step == "prune_checkpoints":
            rc = run_step("prune_checkpoints", [sys.executable,
                                                str(GS_ROOT / "tools"
                                                    / "prune_checkpoints.py"),
                                                "--book", book])
        elif step == "compile":
            shipping = bool(with_media or with_eenk or cover or thumbnail)
            if skip_compile:
                if shipping:
                    print("ERROR: --skip-compile cannot be combined with a "
                          "shipping build (--with-media/--with-eenk): the "
                          "shipped .bin would not match the current .ink.",
                          file=sys.stderr)
                    return 1
                print("(--skip-compile: Python steps done, "
                      "skipping inklecate/inkcpp_cl)")
                continue
            rc = step_compile(book)
            if rc:
                print("BUILD FAILED at step 'compile:inklecate' (exit "
                      + str(rc) + ")", file=sys.stderr)
                return rc
            if skip_bin:
                if shipping:
                    print("ERROR: --skip-compile-bin cannot be combined "
                          "with a shipping build (--with-media/"
                          "--with-eenk): a fresh .bin is required.",
                          file=sys.stderr)
                    return 1
                print("(--skip-compile-bin: skipping inkcpp_cl .bin step)")
                continue
            rc = step_compile_bin(book, require=shipping)
            if rc:
                return rc
            if not usable_binary(resolve_inkcpp()):
                if shipping:
                    print("ERROR: inkcpp_cl missing on a shipping build; "
                          "refusing to package a stale .bin (see above).",
                          file=sys.stderr)
                    return 1
                print("WARN: skipping header re-stamp (inkcpp_cl missing, stale .bin kept)", file=sys.stderr)
                continue
            # Always re-stamp title header: inkcpp_cl overwrites .bin raw,
            # which used to leave generic "Book01 full" titles on plain
            # rebuilds. Header-only needs no Pillow; flags = bit0 (.media
            # exists) | bit1 (@autocheckpoint), so 3 with media / 2 without.
            rc = step_header(book)
            if rc:
                return rc
            if shipping:
                # Review round 3: defer the media step until after
                # the QA pipeline step, so a failed QA run never
                # leaves fresh shippable artifacts behind.
                pending_media = True
            continue
        elif step == "qa":
            if skip_qa:
                print("(--skip-qa: skipping QA)")
                continue
            rc = step_qa(book, cfg)
        else:
            print("ERROR: unknown pipeline step '" + step
                  + "' in book" + book + "/book.json", file=sys.stderr)
            return 1
        if rc:
            return rc
    if pending_media:
        rc = step_media(book, cover=cover, thumbnail=thumbnail,
                        with_eenk=with_eenk)
        if rc:
            return rc
    print("BUILD DONE: book" + book + "/build/full/book" + book
          + "_full.ink (+ .json/.bin if compiled)")
    if with_media or with_eenk or cover or thumbnail:
        _media = book_dir / "build" / "full" / ("book" + book + "_full.media")
        if _media.exists():
            print("Media: book" + book + "/build/full/book" + book
                  + "_full.media (+ .eenk if --with-eenk) ready for SD "
                  "/stories/greystar" + book + "/")
        else:
            print("WARN: media step produced no .media for book" + book
                  + " (nothing to pack); the .bin stands alone "
                  "without illustrations.")
    else:
        print("Next: re-run with --with-media for .media (title header already stamped), "
              "or open book" + book + "/build/full/book" + book
              + "_full.ink in eenky -> one-click .eenk (+ .media with illustrations)")
        print("  -> install via eenky Device Manager USB, or copy .bin+.media "
              "to SD /stories/greystar" + book + "/")
    for note in cfg.get("build_notes", []):
        print(note)
    return 0


def main(argv=None):
    ap = Parser(description="Grey Star the Wizard single build orchestrator.")
    ap.add_argument("--book", action="append", default=[],
                    help="book number 01|02|03|04 (repeatable)")
    ap.add_argument("--all", action="store_true", help="all books")
    ap.add_argument("--skip-qa", action="store_true", help="skip QA scripts")
    ap.add_argument("--skip-compile", action="store_true",
                    help="skip inklecate/inkcpp_cl (Python steps + QA only)")
    ap.add_argument("--skip-compile-bin", action="store_true",
                    help="skip only the inkcpp_cl .bin step (ERROR with --with-media/--with-eenk)")
    ap.add_argument("--cover", default=None,
                    help="optional cover image override (implies --with-media)")
    ap.add_argument("--thumbnail", default=None,
                    help="optional thumbnail override (implies --with-media)")
    ap.add_argument("--with-media", action="store_true",
                    help="build .media sidecar (title header is always stamped)")
    ap.add_argument("--with-eenk", action="store_true",
                    help="also write .eenk ZIP (implies --with-media)")
    args = ap.parse_args(argv)
    books = list(BOOKS) if args.all else args.book
    if not books:
        ap.error("need --book NN and/or --all")
    for b in books:
        if b not in BOOKS:
            print("ERROR: unknown --book '" + str(b)
                  + "' (want 01|02|03|04)", file=sys.stderr)
            return 1
    ensure_source_date_epoch()
    for b in books:
        rc = build_book(b, skip_qa=args.skip_qa,
                        skip_compile=args.skip_compile,
                        skip_bin=args.skip_compile_bin,
                        cover=args.cover, thumbnail=args.thumbnail,
                        with_media=args.with_media, with_eenk=args.with_eenk)
        if rc:
            return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())

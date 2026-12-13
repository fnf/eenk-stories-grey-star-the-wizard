#!/usr/bin/env python3
"""Download Grey Star source materials from Project Aon (local only).

Fetches, per book, the EPUB and the XHTML zip published by Project Aon
(``gs`` series) into a local Materials directory, extracts the XHTML zip,
and writes a per-book README plus a ``book_index.tsv`` index there.

Materials are Project Aon copyrighted raws for personal use only: the
Materials directory is gitignored and nothing downloaded here is ever
committed to this repo. Default destination is ``<repo>/Materials``
(gitignored); override with ``--dest DIR`` or the ``GREYSTAR_MATERIALS``
environment variable to keep raws elsewhere. This script is stdlib-only
and needs no other repository: everything it uses lives in this repo.

Project Aon publishes no PDF for the ``gs`` series, so none is attempted.

Usage:
    python tools/download_materials.py                 (all 4 books)
    python tools/download_materials.py --book 01
    python tools/download_materials.py --book 01 --book 03
    python tools/download_materials.py 1 2             (range, LW-style)
    ./download_books.sh 1 4                            (same, via wrapper)
    python tools/download_materials.py --dest DIR      (custom Materials dir)
    python tools/download_materials.py --force         (re-download + re-extract)
"""
import argparse
import os
import sys
import time
import urllib.error
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

GS_ROOT = Path(__file__).resolve().parent.parent

# num, Project Aon code, title, materials folder, Project Aon page slug
BOOKS = (
    ("01", "01gstw", "Grey Star the Wizard", "01 - Grey Star the Wizard", "GreyStarTheWizard"),
    ("02", "02tfc", "The Forbidden City", "02 - The Forbidden City", "TheForbiddenCity"),
    ("03", "03btng", "Beyond the Nightmare Gate", "03 - Beyond the Nightmare Gate", "BeyondTheNightmareGate"),
    ("04", "04wotw", "War of the Wizards", "04 - War of the Wizards", "WarOfTheWizards"),
)
EPUB_URL = "https://www.projectaon.org/en/epub/gs/{code}.epub"
XHTML_URL = "https://www.projectaon.org/en/xhtml/gs/{code}/{code}.zip"
INFO_URL = "https://www.projectaon.org/en/Main/Books"
USER_AGENT = "greystar-eenk-materials-download/1.0"
RETRIES = 3


def normalize_book(value):
    v = str(value).strip().lstrip("0") or "0"
    if not v.isdigit() or not 1 <= int(v) <= 4:
        raise argparse.ArgumentTypeError("book must be 01..04: %r" % value)
    return "%02d" % int(v)


def resolve_dest(arg_dest):
    if arg_dest:
        return Path(arg_dest)
    env = os.environ.get("GREYSTAR_MATERIALS")
    if env:
        return Path(env)
    return GS_ROOT / "Materials"  # gitignored default (see .gitignore)


def fetch(url, dest, force):
    """Download url to dest (via .tmp + verify + rename). Returns True on success."""
    if dest.is_file() and not force and zipfile.is_zipfile(str(dest)):
        print("  exists, skip: %s" % dest.name)
        return True
    tmp = dest.with_suffix(dest.suffix + ".tmp")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(1, RETRIES + 1):
        try:
            with urllib.request.urlopen(req, timeout=120) as resp, open(tmp, "wb") as f:
                while True:
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    f.write(chunk)
            break
        except (urllib.error.URLError, urllib.error.HTTPError, OSError) as e:
            print("  attempt %d/%d failed (%s)" % (attempt, RETRIES, e))
            if attempt < RETRIES:
                time.sleep(2)
    else:
        tmp.unlink(missing_ok=True)
        return False
    if not zipfile.is_zipfile(str(tmp)):
        print("  FAILED: %s is not a valid zip/epub archive" % dest.name)
        tmp.unlink(missing_ok=True)
        return False
    tmp.replace(dest)
    print("  downloaded %s size=%d" % (dest.name, dest.stat().st_size))
    return True


def extract_xhtml(zip_path, dest_dir, force):
    """Extract the XHTML zip into dest_dir/xhtml (zip-slip guarded)."""
    xhtml_dir = dest_dir / "xhtml"
    if xhtml_dir.is_dir() and any(xhtml_dir.iterdir()) and not force:
        print("  xhtml/ exists, skip extract")
        return True
    xhtml_dir.mkdir(parents=True, exist_ok=True)
    root = xhtml_dir.resolve()
    try:
        zf = zipfile.ZipFile(str(zip_path))
    except zipfile.BadZipFile as e:
        print("  FAILED: cannot open %s (%s)" % (zip_path.name, e))
        return False
    count = 0
    with zf:
        for name in zf.namelist():
            target = (xhtml_dir / name).resolve()
            if target != root and root not in target.parents:
                print("  FAILED: unsafe path in zip: %s" % name)
                return False
            zf.extract(name, xhtml_dir)
            count += 1
    sects = sum(1 for _ in xhtml_dir.rglob("sect*.htm"))
    print("  extracted %d entries (%d sect*.htm files) into xhtml/" % (count, sects))
    return sects > 0


def write_book_readme(dest_dir, num, code, title, epub_url, xhtml_url):
    lines = [
        "# Book %s - %s (%s)" % (num, title, code),
        "",
        "Source: Project Aon (%s)" % INFO_URL,
        "Downloaded: %s" % datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "",
        "## Files",
        "- `%s.epub` - EPUB (structured, preserves choice links)" % code,
        "- `%s.xhtml.zip` - Original XHTML zip from Project Aon" % code,
        "- `xhtml/` - Extracted XHTML (full with images) - ingest source",
        "- PDF: not published by Project Aon for this book (no PDF in the gs series)",
        "",
        "## License reminder",
        "Project Aon License - personal use only, no redistribution.",
        "Keep these materials local; never commit book text or raws to any repo.",
        "",
        "## Source URLs",
        "- Info: %s" % INFO_URL,
        "- EPUB: %s" % epub_url,
        "- XHTML: %s" % xhtml_url,
        "",
    ]
    with open(dest_dir / "README.md", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines))


def write_book_index(base):
    rows = ["num|slug|epub|pdf|xhtml_zip"]
    for num, code, _title, _folder, slug in BOOKS:
        rows.append("%s|%s|%s||%s" % (num, slug, EPUB_URL.format(code=code),
                                       XHTML_URL.format(code=code)))
    with open(base / "book_index.tsv", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(rows) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("start", nargs="?", type=int, help="first book number 1..4 (range form, with end)")
    ap.add_argument("end", nargs="?", type=int, help="last book number 1..4 (range form, with start)")
    ap.add_argument("--book", action="append", type=normalize_book, default=[],
                    help="book to fetch, 01..04 (repeatable; default: all)")
    ap.add_argument("--all", action="store_true", help="all 4 books (the default)")
    ap.add_argument("--dest", default=None,
                    help="Materials directory (default: $GREYSTAR_MATERIALS or ./Materials)")
    ap.add_argument("--force", action="store_true",
                    help="re-download and re-extract even if files exist")
    args = ap.parse_args(argv)

    if args.start is not None:
        lo = args.start
        hi = args.end if args.end is not None else lo
        if not 1 <= lo <= hi <= 4:
            ap.error("range must satisfy 1 <= start <= end <= 4")
        wanted = ["%02d" % n for n in range(lo, hi + 1)]
    elif args.book:
        wanted = list(dict.fromkeys(args.book))  # de-dupe, keep order
    else:
        wanted = [b[0] for b in BOOKS]

    base = resolve_dest(args.dest)
    base.mkdir(parents=True, exist_ok=True)
    print("Materials directory: %s" % base)

    failures = []
    for num, code, title, folder, _slug in BOOKS:
        if num not in wanted:
            continue
        dest_dir = base / folder
        dest_dir.mkdir(parents=True, exist_ok=True)
        epub_url = EPUB_URL.format(code=code)
        xhtml_url = XHTML_URL.format(code=code)
        print("=== [%s/04] %s (%s) -> %s ===" % (num, title, code, folder))
        ok = fetch(epub_url, dest_dir / (code + ".epub"), args.force)
        ok = fetch(xhtml_url, dest_dir / (code + ".xhtml.zip"), args.force) and ok
        if ok:
            ok = extract_xhtml(dest_dir / (code + ".xhtml.zip"), dest_dir, args.force)
        if ok:
            write_book_readme(dest_dir, num, code, title, epub_url, xhtml_url)
            print("  README written")
        else:
            failures.append(num)
            print("  FAILED book %s" % num)
        time.sleep(1)

    write_book_index(base)
    if failures:
        print("FAILED books: %s" % ", ".join(failures))
        return 1
    print("DONE: %d book(s) ready in %s" % (len(wanted), base))
    return 0


if __name__ == "__main__":
    sys.exit(main())

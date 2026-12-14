#!/usr/bin/env python3
"""Set each book's eenk-converter.json ``lastUpdateTime`` from git history.

Rule: a book's ``lastUpdateTime`` is the committer time (UTC, ``...Z``) of
the most recent commit that changed that book's output-determining files:

    bookNN/rules.ink   bookNN/tools/   bookNN/book.json
    engine/toolkit.ink   engine/crt.ink   tools/draft.py
    tools/ingest.py   tools/fix_bold_cond.py   tools/gs_common.py
    tools/gs_ops.py   tools/gen_crt.py
    (shared: count for every book; draft.py emits the .ink output,
    ingest feeds draft, fix_bold_cond rewrites chunks pre-compile,
    gs_common/gs_ops are imported by every book's enrich scripts,
    gen_crt.py generates crt.ink)

Doc-only touches (``README.md``, ``decisions.log``, ``qa_config.py``,
``build.sh`` mode/content) do not count, and neither does editing
``eenk-converter.json`` itself. The shared engine files determine
every book's output, so an engine-only commit advances all entries. Recomputing every entry from history is
therefore idempotent -- and only changes the entries whose book actually
changed (the rule this script exists to enforce). Cloning a neighbouring
entry when registering a new book must NOT copy its ``lastUpdateTime``;
run this script after the book's commit lands (a converter-only follow-up
commit), then ``--check`` is clean.

Run from a full-history clone of this repository (single public repo:
full history is available, unlike a snapshot clone).

Usage:
    py tools/update_last_update_times.py            # rewrite stale entries
    py tools/update_last_update_times.py --check    # list stale entries, exit 1 if any
"""
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

GS_ROOT = Path(__file__).resolve().parents[1]
CONVERTER = GS_ROOT / "eenk-converter.json"
SUBSTANTIVE = ("rules.ink", "tools", "book.json")
SHARED_SUBSTANTIVE = ("engine/toolkit.ink", "engine/crt.ink", "tools/draft.py",
                      "tools/ingest.py", "tools/fix_bold_cond.py",
                      "tools/gs_common.py", "tools/gs_ops.py",
                      "tools/gen_crt.py")


def last_change_unix(book_dir):
    paths = [f"{book_dir}/{name}" for name in SUBSTANTIVE] + list(SHARED_SUBSTANTIVE)
    out = subprocess.run(
        ["git", "-C", str(GS_ROOT), "log", "-1", "--format=%ct", "--", *paths],
        capture_output=True, text=True, check=True,
    )
    text = out.stdout.strip()
    return int(text) if text else None


def fmt(unix_ts):
    return datetime.fromtimestamp(unix_ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main(argv):
    check = "--check" in argv
    data = json.loads(CONVERTER.read_text(encoding="utf-8"))
    stale = []
    for item in data["items"]:
        book_dir = item["outputInk"].split("/")[0]
        try:
            ts = last_change_unix(book_dir)
        except subprocess.CalledProcessError as exc:
            print(f"error: git log failed for {book_dir}: {exc.stderr.strip()}", file=sys.stderr)
            return 2
        if ts is None:
            print(f"warning: no history for {book_dir} (id {item['id']}); keeping {item.get('lastUpdateTime')}")
            continue
        new = fmt(ts)
        old = item.get("lastUpdateTime")
        if old != new:
            stale.append((item["id"], book_dir, old, new))
            if not check:
                item["lastUpdateTime"] = new
    if stale:
        for book_id, book_dir, old, new in stale:
            print(f"book{book_id} ({book_dir}): {old} -> {new}")
    else:
        print("all lastUpdateTime values current")
    if check:
        return 1 if stale else 0
    if stale:
        with CONVERTER.open("w", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(data, indent=2) + "\n")
        print(f"updated {len(stale)} entr{'y' if len(stale) == 1 else 'ies'} in {CONVERTER.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

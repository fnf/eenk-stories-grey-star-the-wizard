#!/usr/bin/env python3
"""Fail if tracked files contain local-machine details.

Single public repo rule: file contents must never contain absolute local
paths, drive-letter paths, or machine-specific locations. Local values
belong in environment variables (see TOOLCHAIN.md), never in the repo.

This gate scans file contents only. Commit authorship (GitHub name/email)
is the maintainer's public identity and is intentionally not scanned.

Usage:
    python tools/check_no_local_paths.py [--staged] [--forbid TEXT]...
    python tools/check_no_local_paths.py --install-hook

Default file set: tracked files plus untracked, non-ignored files.
--staged scans the staged contents (for a pre-commit hook).
--forbid TEXT adds a literal string that must not appear (run locally
with your own username etc.; the literal itself is never committed).
This script is excluded from the scan because it contains the patterns.
"""
import argparse
import pathlib
import re
import subprocess
import sys

SELF = "tools/check_no_local_paths.py"

PATTERNS = [
    # Lookbehind keeps URL schemes (https://) and words like IMAGE:\s from matching.
    ("drive-letter path", re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]")),
    ("single-letter mount path", re.compile(r"(?:^|[\s\"'(=])/[a-zA-Z]/")),
    ("macOS home path", re.compile(r"/Users/")),
    ("Linux home path", re.compile(r"/home/")),
    ("UNC path", re.compile(r"\\\\[A-Za-z0-9_.-]+\\")),
    # NB: this repo's own download_books.sh wrapper is intentional (LW-style
    # UX, own implementation) and must not match; ban other-repo identifiers.
    ("other-repo reference", re.compile(r"LONEWOLF_|lw_common|lw_ops|lw_cs|lw_end|lw_dead|crt_lw|Ported Stories")),
]


def git_lines(args):
    r = subprocess.run(["git"] + args, capture_output=True, text=True)
    if r.returncode != 0:
        return None
    return [ln for ln in r.stdout.splitlines() if ln.strip()]


def collect(args):
    """Yield (relpath, text) pairs to scan."""
    if args.staged:
        paths = git_lines(["diff", "--cached", "--name-only", "--diff-filter=ACM"])
    else:
        paths = git_lines(["ls-files", "--cached", "--others", "--exclude-standard"])
    if paths is None:
        # Fail closed: scanning nothing must never report OK.
        print("ERROR: git command failed; refusing to scan an empty file set", file=sys.stderr)
        raise SystemExit(2)
    for rel in paths:
        if rel.replace("\\", "/") == SELF:
            continue
        if args.staged:
            r = subprocess.run(["git", "show", ":" + rel],
                               capture_output=True)
            if r.returncode != 0:
                print("WARN: cannot read staged file %s; skipped "
                      "(review round 2)" % rel, file=sys.stderr)
                continue
            raw = r.stdout
        else:
            p = pathlib.Path(rel)
            if not p.is_file():
                print("WARN: listed path %s is not a regular file; "
                      "skipped (review round 2)" % rel, file=sys.stderr)
                continue
            raw = p.read_bytes()
        if b"\x00" in raw[:8192]:
            continue  # binary
        yield rel, raw.decode("utf-8", "ignore")


def install_hook():
    hook = pathlib.Path(".git") / "hooks" / "pre-commit"
    if hook.exists():
        print("pre-commit hook already exists, leaving it alone: " + str(hook))
        return 0
    with open(hook, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("#!/bin/sh\n"
                 "exec \"${PYTHON:-python}\" tools/check_no_local_paths.py --staged\n")
    try:
        hook.chmod(0o755)
    except OSError:
        pass
    print("installed " + str(hook))
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--staged", action="store_true",
                    help="scan staged contents (pre-commit mode)")
    ap.add_argument("--forbid", action="append", default=[], metavar="TEXT",
                    help="extra literal string that must not appear (repeatable)")
    ap.add_argument("--install-hook", action="store_true",
                    help="write a pre-commit hook running this gate on staged files")
    args = ap.parse_args()
    if args.install_hook:
        return install_hook()
    extra = [(f"forbidden text {t!r}", re.compile(re.escape(t)))
             for t in args.forbid if t]
    pats = PATTERNS + extra
    hits = 0
    for rel, text in collect(args):
        for lineno, line in enumerate(text.splitlines(), 1):
            for label, rx in pats:
                if rx.search(line):
                    print(f"{rel}:{lineno}: {label}")
                    hits += 1
                    break
    if hits:
        print(f"FAIL: {hits} local-detail hit(s). Move local values to "
              "environment variables; see TOOLCHAIN.md.")
        return 1
    print("OK: no local paths found")
    return 0


if __name__ == "__main__":
    sys.exit(main())

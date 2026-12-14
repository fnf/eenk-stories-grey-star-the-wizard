#!/usr/bin/env python3
"""Shared QA helpers — stdlib only, never prints prose.

Path resolution: --book-dir wins; else --book NN resolves via the Grey Star
root (parent of tools/); else infer from cwd when cwd is bookNN.
Per-book config: bookNN/qa_config.py, data only, loaded via importlib.
Stable seeds use hashlib so the same seed set is produced on every run.
"""
import argparse
import hashlib
import importlib.util
import pathlib
import re
import sys

KNOT_RE = re.compile(r"^===\s*sect(\d+)\s*===")
# Sect-edge diverts only: a divert to an in-knot stitch
# (sectNN.page2-style page turn) is intra-knot flow, not a sect
# graph edge (review round 3).
DIVERT_RE = re.compile(r"->\s*sect(\d+)(?![\d.])")
CHOICE_RE = re.compile(r"^\s*\+\s*(.*?)->\s*sect(\d+)")
CHOICE_ANY_RE = re.compile(r"^\s*\+\s*(.*?)->\s*(\w+)")
STITCH_RE = re.compile(r"^-\s*\((\w+)\)")
HAS_MAGIC_RE = re.compile(r"has_magic\((\w+)\)")
HAS_HIGHER_MAGIC_RE = re.compile(r"has_higher_magic\((\w+)\)")
HASDISC_RE = HAS_MAGIC_RE  # legacy alias (has_disc checks); same has_magic regex semantics
TODO_RE = re.compile(r"//\s*TODO\(([^)]+)\)")

def strip_ink_comment(line):
    """Return ``line`` cut at the first ``//`` (Ink has no block comments).

    Graph scans (divert/choice) must use this: enrich markers like
    ``// P5: danger suffix (->sect267 death)`` contain phantom diverts,
    and a choice glued after ``//`` on one line is dead in Ink.
    (Mirror: tools/gs_common.py carries the same helper for build code.)
    """
    i = line.find("//")
    return line[:i] if i >= 0 else line


# Grey Star: choose 5 of 7 Lesser Magicks. War of the Wizards only:
# also choose 4 of 6 Higher Magicks, kept in a SEPARATE vocabulary
# (engine HigherMagicks LIST / has_higher_magic()); a Higher token in
# a preset never satisfies a Lesser gate and vice versa. Books 1-3
# configs set no Higher pick, so their preset sets are unchanged.
MAGICKS = ["Sorcery", "Enchantment", "Elementalism", "Alchemy",
           "Prophecy", "Psychomancy", "Evocation"]
HIGHER_MAGICKS = ["Thaumaturgy", "Telergy", "Physiurgy", "Theurgy",
                  "Visionary", "Necromancy"]
ALL_MAGICKS = MAGICKS + HIGHER_MAGICKS
DISCS = MAGICKS  # legacy alias for ported QA helpers; prefer MAGICKS

CHUNK_NAMES = ()  # no series-wide defaults; derive per-book from book.json


def chunk_names_from_ranges(ranges):
    """Derive chunk filenames from book.json ``chunks`` [[lo,hi],...]."""
    return tuple(f"sections_{lo:03d}_{hi:03d}.ink" for lo, hi in ranges)


def book_section_count(book_dir, default=0):
    """Read book.json section_count (per book.json section_count); fallback default."""
    try:
        import json
        bj = pathlib.Path(book_dir) / "book.json"
        if bj.exists():
            cfg = json.loads(bj.read_text(encoding="utf-8"))
            return int(cfg.get("section_count", default))
    except Exception:
        pass
    return default


def add_book_args(ap):
    ap.add_argument("--book", choices=["01", "02", "03", "04"], default=None,
                    help="book number (resolves bookNN from the repo root)")
    ap.add_argument("--book-dir", default=None,
                    help="explicit book directory (wins over --book)")


def resolve_book_dir(args, qa_file):
    if getattr(args, "book_dir", None):
        p = pathlib.Path(args.book_dir)
        if not p.is_dir():
            print(f"ERROR book-dir not found: {p}", file=sys.stderr)
            sys.exit(2)
        return p.resolve()
    if getattr(args, "book", None):
        qa_dir = pathlib.Path(qa_file).resolve().parent
        root = qa_dir.parent.parent
        p = root / ("book" + args.book)
        if not p.is_dir():
            print(f"ERROR book dir not found: {p}", file=sys.stderr)
            sys.exit(2)
        return p.resolve()
    cwd = pathlib.Path.cwd()
    m = re.match(r"^book(\d\d)$", cwd.name)
    if m and (cwd / "qa_config.py").exists():
        return cwd.resolve()
    print("ERROR need --book 01|02|03|04 or --book-dir", file=sys.stderr)
    sys.exit(2)


def load_qa_config(book_dir):
    cfg_path = pathlib.Path(book_dir) / "qa_config.py"
    if not cfg_path.exists():
        print(f"ERROR missing config: {cfg_path}", file=sys.stderr)
        sys.exit(2)
    spec = importlib.util.spec_from_file_location("qa_config", str(cfg_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return dict(mod.QA)


def chunk_paths(book_dir):
    full = pathlib.Path(book_dir) / "build" / "full"
    names = CHUNK_NAMES
    try:
        import json
        bj = pathlib.Path(book_dir) / "book.json"
        if bj.exists():
            cfg = json.loads(bj.read_text(encoding="utf-8"))
            rng = cfg.get("chunks")
            if rng:
                names = chunk_names_from_ranges(rng)
    except Exception as e:
        # Review round 2: warn instead of silently falling back to
        # the default chunk set on a malformed/unreadable book.json.
        print(f"WARN chunk_paths: cannot parse book.json ({e}); "
              "using default chunk names", file=sys.stderr)
    return [full / n for n in names]


def load_knots(book_dir):
    knots = {}
    order = []
    paths = chunk_paths(book_dir)
    if not paths:
        # Review round 2: fail closed rather than returning an empty
        # census that callers can misread as "TODO census=0 PASS".
        print("ERROR load_knots: no chunk paths resolved for %s"
              % book_dir, file=sys.stderr)
        sys.exit(2)
    for p in paths:
        if not p.exists():
            print(f"ERROR missing chunk: {p}", file=sys.stderr)
            sys.exit(2)
        cur = None
        for raw in p.read_text(encoding="utf-8").splitlines():
            m = KNOT_RE.match(raw.strip())
            if m:
                cur = int(m.group(1))
                knots[cur] = []
                order.append(cur)
                continue
            if cur is not None:
                knots[cur].append(raw)
    return knots, order


def stable_seed(name, salt="qa-fuzz-v1"):
    digest = hashlib.sha256(("%s:%s" % (salt, name)).encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


def parse_int_list(text):
    text = (text or "").strip()
    if text == "" or text.lower() == "none":
        return []
    out = []
    for tok in text.split(","):
        tok = tok.strip()
        if tok:
            out.append(int(tok))
    return out

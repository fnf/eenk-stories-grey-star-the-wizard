#!/usr/bin/env python3
# Bold-guard fix - idempotent, stdlib only. Shared Wave 2A implementation
# (was copy-pasted for Book 1/2; B3 joined after phantom-choice bug).
# inklecate v1.1.1 parses ANY bare ** at line start as Ink * choice:
# - indented ** inside {...} => ERROR (nested choice without parent)
# - column-0 ** => silent phantom flg-18 choice (e.g. stats_stage, You pick)
# Prepending empty-string literal keeps output identical, compiles clean.
# Fixes engine/toolkit.ink + book rules.ink + sections chunks.
# Run after any draft/enrich regen, before inklecate.
# No book text embedded. Match is indent + bold prefix only.
# Usage: python tools/fix_bold_cond.py --book 01|02|03|04 (from Grey Star the Wizard/).
import argparse
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from gs_common import book_paths, read_text, write_text
GS_ROOT = Path(__file__).resolve().parent.parent
KNOT_RE = re.compile(r'^=== sect(\d+) ===\s*$')
MARKER = '// BOLD-COND:'
MARKER_LINE = '// BOLD-COND: empty-string prefix (inklecate v1.1.1 nested-choice parse)\n'
INDENT_BOLD_RE = re.compile(r'^([ \t]*)\*\*')
PREFIX = chr(123) + chr(34) + chr(34) + chr(125)
BOLD2 = chr(42) + chr(42)
FULLPREFIX = PREFIX + BOLD2
def fix_lines(lines):
    out = []
    fixed = 0
    for ln in lines:
        m = INDENT_BOLD_RE.match(ln)
        if m and FULLPREFIX not in ln:
            indent = m.group(1)
            out.append(indent + PREFIX + ln[len(indent):])
            fixed += 1
        else:
            out.append(ln)
    return out, fixed
def run_book(book):
    bp = book_paths(GS_ROOT / f'book{book}')
    TOOLKITS, FULL, CHUNKS = [bp.engine_toolkit, bp.rules], bp.full, bp.chunks
    for TOOLKIT in TOOLKITS:
        if not TOOLKIT.exists():
            print(f'ERROR: missing {TOOLKIT}', file=sys.stderr)
            return 1
    for fn in CHUNKS:
        if not (FULL / fn).exists():
            print(f'ERROR: missing {FULL / fn}', file=sys.stderr)
            return 1
    t_fixed = 0
    for TOOLKIT in TOOLKITS:
        t_lines = read_text(TOOLKIT).splitlines(keepends=True)
        t_new, t_fixed_one = fix_lines(t_lines)
        t_fixed += t_fixed_one
        if t_fixed_one:
            write_text(TOOLKIT, ''.join(t_new), newline='\n')
    total_fixed = 0
    new_marked = []
    for fn in CHUNKS:
        p = FULL / fn
        lines = read_text(p).splitlines(keepends=True)
        file_fixed = 0
        file_marked = []
        cur_sid = None
        fixed_sids = set()
        for i, ln in enumerate(lines):
            m = KNOT_RE.match(ln.strip())
            if m:
                cur_sid = int(m.group(1))
                continue
            if INDENT_BOLD_RE.match(ln) and FULLPREFIX not in ln:
                indent = INDENT_BOLD_RE.match(ln).group(1)
                lines[i] = indent + PREFIX + ln[len(indent):]
                total_fixed += 1
                file_fixed += 1
                if cur_sid is not None:
                    fixed_sids.add(cur_sid)
        knot_starts = {}
        for i, ln in enumerate(lines):
            m = KNOT_RE.match(ln.strip())
            if m:
                knot_starts[int(m.group(1))] = i
        starts_sorted = sorted(knot_starts.items(), key=lambda kv: kv[1])
        sid_end = {}
        for idx, (sid, s) in enumerate(starts_sorted):
            e = starts_sorted[idx + 1][1] if idx + 1 < len(starts_sorted) else len(lines)
            sid_end[sid] = e
        for sid in sorted(fixed_sids):
            if sid not in knot_starts:
                continue
            s = knot_starts[sid]
            e = sid_end[sid]
            if MARKER in ''.join(lines[s:e]):
                continue
            inserted = False
            for j in range(s, e):
                if lines[j].strip() == '# CHECKPOINT':
                    lines.insert(j + 1, MARKER_LINE)
                    inserted = True
                    break
            if not inserted:
                lines.insert(s + 1, MARKER_LINE)
            new_marked.append(sid)
            file_marked.append(sid)
            knot_starts = {}
            for i2, ln2 in enumerate(lines):
                m2 = KNOT_RE.match(ln2.strip())
                if m2:
                    knot_starts[int(m2.group(1))] = i2
            starts_sorted = sorted(knot_starts.items(), key=lambda kv: kv[1])
            sid_end = {}
            for idx2, (sid2, s2) in enumerate(starts_sorted):
                e2 = starts_sorted[idx2 + 1][1] if idx2 + 1 < len(starts_sorted) else len(lines)
                sid_end[sid2] = e2
        # Skip no-op writes (mtime/md5 discipline; old code rewrote all
        # chunks every run even when fixed=0).
        if file_fixed or file_marked:
            write_text(p, ''.join(lines), newline='\n')
    t_total = 0
    for TOOLKIT in TOOLKITS:
        t_total += read_text(TOOLKIT).count(FULLPREFIX)
    s_total = 0
    s_mark = 0
    for fn in CHUNKS:
        txt = read_text(FULL / fn)
        s_total += txt.count(FULLPREFIX)
        s_mark += txt.count(MARKER)
    print(f'bold-cond done: toolkit_fixed={t_fixed} toolkit_total(shared engine + book rules)={t_total} sections_fixed={total_fixed} sections_total={s_total} marked={sorted(new_marked)} markers={s_mark}')
    return 0
def main(argv=None):
    """CLI: --book 01|02|03|04 (repeatable)."""
    ap = argparse.ArgumentParser(description='Bold-cond fix for books.')
    ap.add_argument('--book', action='append', choices=['01', '02', '03', '04'], default=[],
                    help='book number (repeatable)')
    args = ap.parse_args(argv)
    if not args.book:
        ap.error('need --book NN')
    for b in args.book:
        rc = run_book(b)
        if rc:
            return rc
    return 0
if __name__ == '__main__':
    sys.exit(main())

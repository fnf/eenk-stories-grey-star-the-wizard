#!/usr/bin/env python3
# Prune useless CHECKPOINTs — idempotent, stdlib only.
# Shared Wave 2A implementation (was book01-only; --book 01|02|03|04).
# Keeps CHECKPOINT only where rewind is useful: player choice (+),
# Random Number retry (roll_rnt), or combat retry (-> combat().
# Drops linear bridges, offer-only detours, instant-death terminals.
# Why: eenk keeps a single unnamed checkpoint (overwritten each time).
# A checkpoint in a linear/death section overwrites the last meaningful
# one, so "Rewind to last checkpoint" replays the current dead-end
# instead of returning to the previous choice. After pruning, rewind
# from death/linear goes to the last branching/RNT/combat section,
# where the player can choose differently or retry rolls.
# Run after enrich + fix_bold_cond, before inklecate.
# No book text embedded. Anchor is knot header + Ink syntax only.
# Usage: python tools/prune_checkpoints.py --book 01 (from the repo root).
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gs_common import book_paths, read_text, write_text

GS_ROOT = Path(__file__).resolve().parent.parent

KNOT_RE = re.compile(r'^===\s*sect(\d+)\s*===\s*$')
# Unnamed checkpoint only; named (CHECKPOINT: Title) are milestones, keep.
CP_RE = re.compile(r'^\s*#\s*CHECKPOINT\s*$')
CHOICE_RE = re.compile(r'^\s*\+\s')
RNT_RE = re.compile(r'roll_rnt\s*\(\s*\)')
COMBAT_RE = re.compile(r'->\s*combat(_capped|_drain|_surprise)?\s*\(')


def knot_useful(lines):
    for ln in lines:
        if CHOICE_RE.match(ln):
            return True
        if RNT_RE.search(ln):
            return True
        if COMBAT_RE.search(ln):
            return True
    return False


def run_book(book):
    bp = book_paths(GS_ROOT / f'book{book}')
    FULL, CHUNKS = bp.full, bp.chunks
    for fn in CHUNKS:
        if not (FULL / fn).exists():
            print(f'ERROR: missing {FULL / fn}', file=sys.stderr)
            return 1
    total_keep = 0
    total_drop = 0
    dropped = []
    kept_death = 0
    dropped_death = 0
    for fn in CHUNKS:
        p = FULL / fn
        lines = read_text(p).splitlines(keepends=True)
        # Split into (header_idx, sid, start, end)
        starts = []
        for i, ln in enumerate(lines):
            m = KNOT_RE.match(ln.strip())
            if m:
                starts.append((int(m.group(1)), i))
        starts.sort(key=lambda x: x[1])
        # Process each knot range
        out = []
        for idx, (sid, s) in enumerate(starts):
            e = starts[idx + 1][1] if idx + 1 < len(starts) else len(lines)
            # Preserve any pre-knot header (only for first knot: file comment)
            if idx == 0 and s > 0:
                out.extend(lines[:s])
            body = lines[s:e]
            has_cp = any(CP_RE.match(l) for l in body)
            useful = knot_useful(body)
            is_death = any('-> game_over' in l for l in body)
            if has_cp and not useful:
                body = [l for l in body if not CP_RE.match(l)]
                total_drop += 1
                dropped.append(sid)
                if is_death:
                    dropped_death += 1
            else:
                if has_cp:
                    total_keep += 1
                    if is_death:
                        kept_death += 1
            out.extend(body)
        write_text(p, ''.join(out), newline='\n')
    print(f'prune done: kept={total_keep} dropped={total_drop} '
          f'death_kept_retryable={kept_death} death_dropped_instant={dropped_death}')
    if dropped:
        print(f'dropped_sids={dropped}')
    return 0


def main(argv=None):
    """CLI: --book NN (repeatable; 01-04)."""
    ap = argparse.ArgumentParser(description='Prune useless CHECKPOINTs.')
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

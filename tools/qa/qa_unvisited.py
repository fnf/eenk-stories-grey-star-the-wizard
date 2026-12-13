#!/usr/bin/env python3
"""Book-01 diagnostic: unvisited-knot incoming analysis. No prose."""
import argparse
import collections
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import _common

ap = argparse.ArgumentParser(description="book01 diagnostic qa_unvisited")
_common.add_book_args(ap)
args = ap.parse_args()
BOOK_DIR = _common.resolve_book_dir(args, __file__)
_cfg = _common.load_qa_config(BOOK_DIR)
if _cfg.get("book") != "01":
    print("ERROR qa_unvisited is a book01-only diagnostic; use --book 01", file=sys.stderr)
    sys.exit(2)
print(f"BOOK 01 dir={BOOK_DIR.name} (diagnostic, info only)")

DIVERT_RE = _common.DIVERT_RE
CHOICE_RE = _common.CHOICE_RE
knots, _ = _common.load_knots(BOOK_DIR)

incoming = collections.defaultdict(list)
for sid, lines in knots.items():
    for ln in lines:
        for m in DIVERT_RE.finditer(ln):
            tgt = int(m.group(1))
            s = ln.strip()
            typ = "divert"
            if s.startswith("+"):
                typ = "choice"
                if "has_magic" in s:
                    typ = "choice-gated"
                elif "gold" in s:
                    typ = "choice-gold"
            elif "roll" in s or "{roll" in s:
                typ = "rnt-branch"
            elif "has_magic" in s:
                typ = "mandatory?"
            elif "lost" in s:
                typ = "lose_check"
            elif "gs_end" in s:
                typ = "end_gate"
            elif "combat_result" in s:
                typ = "combat-branch"
            elif "{0 ==" in s or "{0==" in s:
                typ = "unreachable-placeholder-OBSOLETE"
            incoming[tgt].append((sid, typ, s[:120]))

unvis = [5, 57, 93, 109, 122, 164, 227, 244, 271, 348]
for t in unvis:
    print(f"\nsect{t} incoming ({len(incoming[t])}):")
    for src, typ, ln in incoming[t]:
        print(f"  from sect{src} [{typ}] :: {ln[:100]}")
    divs = [int(m.group(1)) for ln in knots[t] for m in DIVERT_RE.finditer(ln)]
    print(f"  outgoing: {divs}")
    print("  code lines:")
    for ln in knots[t]:
        s = ln.strip()
        if s.startswith(("~", "{", "}", "-", "+", "#", "/", "->")) or "TODO" in s or "combat" in s or "roll_rnt" in s:
            if s.startswith("+"):
                m = CHOICE_RE.match(ln)
                if m:
                    lab = re.sub(r"^\{[^}]*\}\s*", "", m.group(1).strip())
                    bm = re.match(r"^\[(.*?)\]\s*\*\*(.*?)\*\*\s*$", lab.strip())
                    if bm:
                        lab = bm.group(1).strip()
                    print(f"    + [len={len(lab)} gated={'has_magic' in s} gold={'gold' in s}] -> sect{m.group(2)}")
                else:
                    print("    + ???")
            else:
                if "combat" in s:
                    s = re.sub(r'combat(?:_capped)?\(".*?",', 'combat("[NAME]",', s)
                print(f"    {s[:120]}")

print("\n--- link_graph.tsv incoming for unvisited ---")
try:
    lg = (BOOK_DIR / "ingest_output" / "link_graph.tsv").read_text(encoding="utf-8").splitlines()
    print(f"header: {lg[0]}")
    for line in lg[:5]:
        print(line[:200])
    for line in lg[1:]:
        for u in unvis:
            if f"sect{u}.htm" in line or f"\t{u}\t" in line or f" {u} " in line:
                print(line[:300])
                break
except Exception as e:
    print(f"link_graph read err: {e}")

print("\n--- sect231/339 structure (evade+rounds?) ---")
for sid in [231, 339, 203]:
    print(f"\nsect{sid}:")
    for ln in knots[sid]:
        s = ln.strip()
        if s.startswith(("~", "{", "}", "-", "+", "#", "/", "->")) or "TODO" in s or "combat" in s or "roll_rnt" in s:
            if s.startswith("+"):
                m = CHOICE_RE.match(ln)
                if m:
                    lab = re.sub(r"^\{[^}]*\}\s*", "", m.group(1).strip())
                    bm = re.match(r"^\[(.*?)\]\s*\*\*(.*?)\*\*\s*$", lab.strip())
                    if bm:
                        lab = bm.group(1).strip()
                    print(f"    + [len={len(lab)}] -> sect{m.group(2)}")
            else:
                s2 = re.sub(r'combat(?:_capped)?\(".*?",', 'combat("[NAME]",', s)
                print(f"    {s2[:140]}")

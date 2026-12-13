#!/usr/bin/env python3
"""Book-01 diagnostic: signal-vs-TODO gap details. No prose."""
import argparse
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import _common

ap = argparse.ArgumentParser(description="book01 diagnostic qa_gaps")
_common.add_book_args(ap)
args = ap.parse_args()
BOOK_DIR = _common.resolve_book_dir(args, __file__)
_cfg = _common.load_qa_config(BOOK_DIR)
if _cfg.get("book") != "01":
    print("ERROR qa_gaps is a book01-only diagnostic; use --book 01", file=sys.stderr)
    sys.exit(2)
print(f"BOOK 01 dir={BOOK_DIR.name} (diagnostic, info only)")

TODO_RE = _common.TODO_RE
COMBAT_ANY_RE = re.compile(r"->\s*combat(_capped)?\(")
knots, _ = _common.load_knots(BOOK_DIR)


def code_tags(sid):
    lines = knots[sid]
    txt = "\n".join(lines)
    tags = []
    if COMBAT_ANY_RE.search(txt):
        tags.append("combat")
    if "roll_rnt()" in txt:
        tags.append("RNT")
    if TODO_RE.search(txt):
        tags.append("TODO:" + ",".join(sorted(set(TODO_RE.findall(txt)))))
    else:
        tags.append("no-TODO")
    m = re.findall(r"gs_end\s*=\s*gs_end\s*-\s*(\d+)", txt)
    if m:
        tags.append(f"lose{m}")
    if "gold >=" in txt:
        tags.append("gold-gate")
    if "has_magic" in txt:
        tags.append("gated")
    divs = [int(x.group(1)) for ln in lines for x in re.finditer(r"->\s*sect(\d+)", ln)]
    tags.append(f"divs{divs}")
    return "; ".join(tags)


print("GOLD signals_not_todo [76,78,242,304]:")
for sid in [76, 78, 242, 304]:
    print(f"  sect{sid}: {code_tags(sid)}")
print("GOLD todo_not_signals [212,262,349,350]:")
for sid in [212, 262, 349, 350]:
    print(f"  sect{sid}: {code_tags(sid)}")

print("\nEVADE leftover signals [146,175,325] (not allow, not deferred):")
for sid in [146, 175, 325]:
    print(f"  sect{sid}: {code_tags(sid)}")
    for ln in knots[sid]:
        if ln.strip().startswith("+"):
            tgt = re.search(r"sect(\d+)", ln)
            print(f"    choice gated={'has_magic' in ln} -> {tgt.group(1) if tgt else '?'}")

print("\nITEM signals_not_todo (30) tags:")
for sid in [14, 16, 17, 53, 55, 58, 66, 78, 85, 96, 121, 131, 138, 152, 180, 187, 195, 228, 247, 255, 272, 276, 280, 289, 295, 313, 316, 327, 340, 343]:
    print(f"  sect{sid}: {code_tags(sid)}")

print("\nITEM todo_not_signals (14) tags:")
for sid in [15, 98, 123, 124, 164, 170, 184, 193, 199, 212, 236, 328, 349, 350]:
    print(f"  sect{sid}: {code_tags(sid)}")

print("\nUN-TODOED 19 digit+keyword (re-evaluate with combat/lose context):")
for sid in [36, 63, 72, 112, 119, 138, 146, 166, 180, 191, 208, 220, 246, 253, 308, 313, 320, 336, 340]:
    print(f"  sect{sid}: {code_tags(sid)}")

print("\nUNTODOED breakdown: combat vs non-combat")
combat_set = {17, 29, 34, 43, 55, 63, 72, 112, 133, 136, 138, 169, 170, 180, 191, 208, 220, 227, 229, 231, 246, 253, 255, 260, 283, 336, 339, 340, 342}
untodoed = [36, 63, 72, 112, 119, 138, 146, 166, 180, 191, 208, 220, 246, 253, 308, 313, 320, 336, 340]
print(f"  combat knots in untodoed (expected, stats already encoded): {sorted(set(untodoed) & combat_set)}")
print(f"  non-combat untodoed (needs manual review): {sorted(set(untodoed) - combat_set)}")
for sid in sorted(set(untodoed) - combat_set):
    print(f"    sect{sid}: {code_tags(sid)}")

print("\nHEALING cross-check:")
for sid in sorted(knots):
    txt = "\n".join(knots[sid])
    has_c = bool(COMBAT_ANY_RE.search(txt))
    has_h0 = "section_restore(0)" in txt
    has_h1 = "section_restore(1)" in txt
    if has_c and not has_h1:
        print(f"  sect{sid}: COMBAT but no healing(1)!")
    if not has_c and not has_h0:
        print(f"  sect{sid}: non-combat but no healing(0)!")
print("\nLOSE already-encoded check: lose code present means END loss handled, TODO not needed for that")

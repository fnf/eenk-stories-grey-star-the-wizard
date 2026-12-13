#!/usr/bin/env python3
"""Book-01 diagnostic: signals cross-check + mechanics gap. No prose."""
import argparse
import collections
import csv
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import _common

ap = argparse.ArgumentParser(description="book01 diagnostic qa_signals")
_common.add_book_args(ap)
args = ap.parse_args()
BOOK_DIR = _common.resolve_book_dir(args, __file__)
_cfg = _common.load_qa_config(BOOK_DIR)
if _cfg.get("book") != "01":
    print("ERROR qa_signals is a book01-only diagnostic; use --book 01", file=sys.stderr)
    sys.exit(2)
print(f"BOOK 01 dir={BOOK_DIR.name} (diagnostic, info only)")

DIVERT_RE = _common.DIVERT_RE
TODO_RE = _common.TODO_RE
knots, _ = _common.load_knots(BOOK_DIR)

for t in [80, 203, 344]:
    srcs = [s for s in knots if t in [int(m.group(1)) for ln in knots[s] for m in DIVERT_RE.finditer(ln)]]
    print(f"sect{t} incoming from: {srcs}")
    print(f"  outgoing: {[int(m.group(1)) for ln in knots[t] for m in DIVERT_RE.finditer(ln)]}")

sig_path = BOOK_DIR / "ingest_output" / "signals.tsv"
lines = sig_path.read_text(encoding="utf-8").splitlines()
print(f"\nsignals.tsv header: {lines[0][:200]}")
hdr = lines[0].split("\t")
print(f"  cols: {hdr}")
with open(sig_path, encoding="utf-8") as f:
    r = csv.DictReader(f, delimiter="\t")
    print(f"  dict keys: {r.fieldnames}")
    counts = collections.Counter()
    sig_sections = collections.defaultdict(list)
    for row in r:
        sid = None
        for k in ["id", "sid", "section", "num", "from"]:
            if k in row and row[k]:
                try:
                    sid = int(row[k])
                    break
                except Exception:
                    pass
        if sid is None:
            try:
                sid = int(list(row.values())[0])
            except Exception:
                continue
        for k, v in row.items():
            if k.lower() in ("id", "sid", "section", "num", "excerpt", "text", "anchor"):
                continue
            if v and v.strip() not in ("", "0", "False", "false"):
                if v.strip() in ("1", "True", "true", "Y", "y", "x"):
                    counts[k] += 1
                    sig_sections[k].append(sid)
    print(f"  flag counts: {dict(counts)}")
    for k in sorted(sig_sections):
        print(f"  {k}: {len(sig_sections[k])} sections={sorted(sig_sections[k])[:100]}")

COMBAT_ANY_RE = re.compile(r"->\s*combat(_capped)?\(")
combat_knots = set(s for s in knots if COMBAT_ANY_RE.search("\n".join(knots[s])))
print(f"\nCOMBAT true knots (29): {sorted(combat_knots)} count={len(combat_knots)}")
summary_combat = [1, 7, 14, 17, 18, 29, 32, 34, 36, 43, 45, 47, 50, 55, 62, 63, 72, 74, 76, 82, 83, 85, 87, 97, 112, 113, 119, 133, 136, 138, 144, 146, 147, 158, 159, 164, 166, 169, 170, 172, 180, 188, 191, 193, 194, 203, 208, 212, 216, 220, 227, 229, 231, 232, 236, 246, 247, 253, 255, 260, 262, 276, 280, 282, 283, 286, 296, 304, 308, 309, 313, 319, 320, 322, 326, 336, 339, 340, 342, 343]
print(f"FALSE-POSITIVE combat signals (in 80 but not true 29): {sorted(set(summary_combat) - combat_knots)} count={len(set(summary_combat) - combat_knots)}")
print(f"TRUE combat not in signals? {sorted(combat_knots - set(summary_combat))}")

todos = collections.defaultdict(list)
for sid, lines2 in knots.items():
    for ln in lines2:
        for m in TODO_RE.finditer(ln):
            todos[m.group(1)].append(sid)
for k in ["mech-meal", "mech-gold", "mech-item"]:
    print(f"\nTODO {k}: {sorted(set(todos[k]))}")
summary_gold = [12, 33, 46, 62, 76, 78, 94, 124, 162, 184, 197, 242, 263, 269, 291, 304, 315, 319]
todo_gold = sorted(set(todos["mech-gold"]))
print(f"GOLD signals vs TODO diff: signals_not_todo={sorted(set(summary_gold) - set(todo_gold))} todo_not_signals={sorted(set(todo_gold) - set(summary_gold))}")
summary_meal = [1, 10, 11, 12, 15, 17, 18, 20, 23, 29, 30, 34, 37, 47, 55, 56, 62, 66, 77, 83, 84, 85, 96, 110, 112, 113, 114, 115, 117, 123, 125, 127, 128, 129, 130, 131, 132, 133, 136, 137, 139, 141, 144, 147, 150, 152, 154, 161, 162, 166, 168, 169, 170, 172, 174, 184, 187, 191, 192, 199, 208, 212, 216, 219, 220, 225, 229, 235, 241, 243, 244, 245, 247, 250, 254, 255, 256, 257, 261, 263, 266, 271, 275, 280, 282, 283, 284, 285, 286, 289, 290, 297, 300, 307, 308, 309, 319, 324, 327, 328, 330, 333, 336, 340, 342, 345, 347, 348, 350]
todo_meal = sorted(set(todos["mech-meal"]))
print(f"MEAL todo {todo_meal} all in signals? {set(todo_meal) <= set(summary_meal)}")
summary_item = [14, 16, 17, 20, 45, 53, 55, 58, 62, 66, 76, 78, 83, 85, 96, 113, 121, 131, 137, 138, 144, 148, 152, 161, 162, 174, 180, 187, 188, 195, 205, 228, 243, 247, 255, 258, 272, 274, 276, 277, 280, 289, 290, 291, 294, 295, 297, 304, 305, 307, 313, 316, 327, 338, 340, 343, 347]
todo_item = sorted(set(todos["mech-item"]))
print(f"ITEM signals {len(summary_item)} vs todo {len(todo_item)}")
print(f"  signals_not_todo={sorted(set(summary_item) - set(todo_item))}")
print(f"  todo_not_signals={sorted(set(todo_item) - set(summary_item))}")

print("\nEVADE signals 14: [43,85,144,146,169,175,180,191,220,231,262,322,325,339]")
print("  combat allow=1 (7): [17,29,34,43,55,63,72,112,133,136,138,169,170,180,191,208,220,227,229,231,246,253,255,260,283,336,339,340,342] filtered allow")
COMBAT_RE = re.compile(r'->\s*combat(?:_capped)?\(".*?",\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)')
allow_knots = []
for sid in knots:
    for ln in knots[sid]:
        m = COMBAT_RE.search(ln)
        if m and m.group(3) == "1":
            allow_knots.append(sid)
            break
print(f"  allow=1: {sorted(set(allow_knots))}")
print(f"  allow expected [43,169,180,191,220,231,339] match={sorted(set(allow_knots)) == [43, 169, 180, 191, 220, 231, 339]}")
print(f"  evade-deferred TODO (4): {sorted(set(todos['evade-deferred']))}")
print(f"  evade-rounds TODO (4): {sorted(set(todos['evade-rounds']))}")

print("\nDEATH signals 14: [1,112,117,174,192,212,229,255,266,286,319,327,345,350]")
print("TERMINALS 17: [53,54,60,108,127,154,185,219,234,259,271,286,292,306,309,327,350]")

print("\nMECHANICS GAP mapping (TODO -> missing toolkit call):")
print("  mech-meal -> require_meal(is_wilderness?) + add_meals/deduct")
print("  mech-gold -> add_gold(n) / gold>=thr gate")
print("  mech-item -> add_pack(item)/add_weapon/add_special + gates")
print("  temp-mods -> temp gs_cs adjust around combat()")
print("  immunity -> immune_mb flag already set for 4, verify remaining")
print("  nav-mech -> conditional diverts (END/gold/key/item gates) or lose END")
print("  trailing -> post-choice prose divert (already silent divert, verify)")
print("  hand-rnt -> staged RNT logic (21 3-roll, 158/188 cost)")
print("  1-link-other -> pre/post prose + silent divert (verify)")
print("  evade-rounds -> allow/rounds already set, verify within/still rules")
print("  evade-deferred -> plain divert, verify combat lives elsewhere")

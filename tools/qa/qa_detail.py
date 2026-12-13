#!/usr/bin/env python3
"""Book-01 diagnostic: per-knot detail dump. No prose output."""
import argparse
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import _common

ap = argparse.ArgumentParser(description="book01 diagnostic qa_detail")
_common.add_book_args(ap)
args = ap.parse_args()
BOOK_DIR = _common.resolve_book_dir(args, __file__)
_cfg = _common.load_qa_config(BOOK_DIR)
if _cfg.get("book") != "01":
    print("ERROR qa_detail is a book01-only diagnostic; use --book 01", file=sys.stderr)
    sys.exit(2)
print(f"BOOK 01 dir={BOOK_DIR.name} (diagnostic, info only)")

DIVERT_RE = _common.DIVERT_RE
CHOICE_RE = _common.CHOICE_RE
knots, _ = _common.load_knots(BOOK_DIR)

print("CHOICE_LABEL lengths >85 (sid: max_len, n_choices):")
for sid in sorted(knots):
    labs = []
    for ln in knots[sid]:
        m = CHOICE_RE.match(ln)
        if m:
            lab = re.sub(r"^\{[^}]*\}\s*", "", m.group(1).strip()).strip()
            bm = re.match(r"^\[(.*?)\]\s*\*\*(.*?)\*\*\s*$", lab)
            if bm:
                lab = bm.group(1).strip()
            labs.append(len(lab))
    if labs and max(labs) > 85:
        print(f"  sect{sid}: max={max(labs)} lens={labs} n={len(labs)}")

print("\nSECT180 diverts:")
print(f"  targets={[int(m.group(1)) for ln in knots[180] for m in DIVERT_RE.finditer(ln)]}")
print("\nDUP divert knots (total>distinct):")
for sid in sorted(knots):
    t = [int(m.group(1)) for ln in knots[sid] for m in DIVERT_RE.finditer(ln)]
    if len(t) != len(set(t)):
        print(f"  sect{sid}: total={len(t)} distinct={len(set(t))} targets={t}")

HASDISC_RE = _common.HASDISC_RE
print("\nGATED disciplines per knot (discipline token only, allowed):")
for sid in sorted(knots):
    discs = []
    for ln in knots[sid]:
        if ln.strip().startswith("+") and "has_magic" in ln:
            discs.extend(HASDISC_RE.findall(ln))
    for ln in knots[sid]:
        if re.search(r"\{has_magic\(\w+\)", ln) and "-> sect" not in ln:
            discs.extend(HASDISC_RE.findall(ln))
    if discs:
        print(f"  sect{sid}: {discs}")

print("\nRNT structure per knot (thresholds + targets, numbers only):")
for sid in sorted(knots):
    txt = "\n".join(knots[sid])
    if "roll_rnt()" in txt:
        targets = [int(m.group(1)) for ln in knots[sid] for m in DIVERT_RE.finditer(ln)]
        conds = re.findall(r"roll\d*\s*(<=|>=|>|<|==)\s*(\d+)", txt)
        print(f"  sect{sid}: targets={targets} conds={conds} n_roll_calls={txt.count('roll_rnt()')}")

COMBAT_RE = re.compile(r'->\s*combat(?:_capped)?\(".*?",\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)')
print("\nCOMBAT stats (CS/END/allow/rounds/immune, numbers only):")
for sid in sorted(knots):
    for ln in knots[sid]:
        m = COMBAT_RE.search(ln)
        if m:
            capped = "_capped" if "combat_capped" in ln else ""
            capm = re.search(r'combat_capped\(".*?",\s*\d+,\s*\d+,\s*\d+,\s*\d+,\s*\d+,\s*(\d+)', ln)
            cap = f" cap={capm.group(1)}" if capm else ""
            print(f"  sect{sid}: CS={m.group(1)} END={m.group(2)} allow={m.group(3)} rounds={m.group(4)} immune={m.group(5)}{cap}{capped}")

print("\nGOLD gates:")
for sid in sorted(knots):
    for ln in knots[sid]:
        if "gold >=" in ln:
            print(f"  sect{sid}: {ln.strip()[:80]}")

print("\nEND gates (gs_end conditions):")
for sid in sorted(knots):
    for ln in knots[sid]:
        if "gs_end" in ln and ("<" in ln or ">=" in ln) and ("{" in ln or "if" in ln.lower() or "?" in ln):
            if "-> sect" not in ln and "~" not in ln:
                print(f"  sect{sid}: {ln.strip()[:80]}")

print("\nHEALING(1) knots (should = combat knots):")
h1 = [s for s in knots if "section_restore(1)" in "\n".join(knots[s])]
print(f"  {sorted(h1)}")

LOSE_RE = re.compile(r"gs_end\s*=\s*gs_end\s*-\s*(\d+)")
print("\nLOSE END code (numbers only):")
for sid in sorted(knots):
    vals = LOSE_RE.findall("\n".join(knots[sid]))
    if vals:
        print(f"  sect{sid}: lose={vals}")

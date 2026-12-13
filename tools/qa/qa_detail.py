#!/usr/bin/env python3
"""Book-01 diagnostic: per-knot detail dump. No prose output.

Phase 5b: the NOBLES/END gate sections previously printed raw knot
lines (choice-label prose); they now print extracted condition
numbers/tokens only. The LW section_restore healing section is
replaced with a Grey Star willpower-spend census (GS has no
section_restore model). The script now fails (exit 1) when any
TODO(...) remains in generated ink; otherwise exit 0."""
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
print(f"BOOK 01 dir={BOOK_DIR.name} (diagnostic; exits 1 on any remaining TODO)")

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

print("\nORPHAN_ALLOW sects outgoing (sect numbers only):")
for _sid in _cfg.get("orphan_allow", []):
    if _sid in knots:
        print(f"  sect{_sid}: targets={[int(m.group(1)) for ln in knots[_sid] for m in DIVERT_RE.finditer(_common.strip_ink_comment(ln))]}")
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

print("\nNOBLES gates (threshold numbers only):")
for sid in sorted(knots):
    vals = re.findall(r"nobles\s*>=\s*(\d+)", "\n".join(knots[sid]))
    if vals:
        print(f"  sect{sid}: thresholds={vals}")

print("\nSTAT gates (gs_* condition tokens + numbers only):")
for sid in sorted(knots):
    txt = "\n".join(knots[sid])
    conds = re.findall(r"gs_(?:end|willpower|cs)\s*(?:>=|<=|>|<|==)\s*\d+", txt)
    spends = re.findall(r"spend_willpower\s*\(\s*\d+\s*\)", txt)
    if conds or spends:
        print(f"  sect{sid}: conds={conds} spends={spends}")

print("\nSECTION_RESTORE knots (GS model: none expected):")
sr = [s for s in knots if "section_restore" in "\n".join(knots[s])]
print(f"  count={len(sr)} sects={sorted(sr)}")

LOSE_RE = re.compile(r"gs_end\s*=\s*gs_end\s*-\s*(\d+)")
print("\nLOSE END code (numbers only):")
for sid in sorted(knots):
    vals = LOSE_RE.findall("\n".join(knots[sid]))
    if vals:
        print(f"  sect{sid}: lose={vals}")

_todo_total = sum(len(_common.TODO_RE.findall("\n".join(knots[s]))) for s in knots)
print(f"\nTODO census={_todo_total}")
print(f"QA_DETAIL book=01 {'PASS' if not _todo_total else 'FAIL:todo=' + str(_todo_total)}")
sys.exit(1 if _todo_total else 0)

#!/usr/bin/env python3
"""Book-01 diagnostic gate: signals cross-check vs generated ink. No prose.

Phase 5b rewrite: the Phase 1 version carried hardcoded Lone-Wolf
summary sect lists (combat/nobles/meal/item/evade/death) that do not
describe Grey Star Book 1. This version derives everything live
from ingest_output/signals.tsv + the generated chunks + qa_config:

- signal flag counts/sect lists per column (numbers only);
- true combat knots (combat calls) vs the combat signal and vs cfg
  expected_combat_list when present (mismatch fails);
- nobles/meal/rnt signal sects must carry a code token
  (cfg signal_nocode_allow excuses measured flavour mentions);
- allow_evasion combat sects listed from the combat calls;
- terminals (knots with no sect divert) counted vs death signals
  (INFO overlap counts only);
- orphan_allow sects incoming/outgoing (sect numbers only);
- any TODO(...) left in generated ink fails.

Exit 0 pass, 1 fail, 2 usage/env error. Sect numbers/counts only.
"""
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
cfg = _common.load_qa_config(BOOK_DIR)
if cfg.get("book") != "01":
    print("ERROR qa_signals is a book01-only diagnostic; use --book 01", file=sys.stderr)
    sys.exit(2)
print(f"BOOK 01 dir={BOOK_DIR.name} (diagnostic gate)")

knots, _ = _common.load_knots(BOOK_DIR)
txts = {sid: "\n".join(lines) for sid, lines in knots.items()}
fails = []

# orphan_allow incoming/outgoing (sect numbers only)
incoming = collections.defaultdict(list)
outgoing = {}
for sid, lines in knots.items():
    tgts = []
    for ln in lines:
        for m in _common.DIVERT_RE.finditer(_common.strip_ink_comment(ln)):
            tgts.append(int(m.group(1)))
            incoming[int(m.group(1))].append(sid)
    outgoing[sid] = tgts
for sid in cfg.get("orphan_allow", []):
    print(f"sect{sid} incoming={sorted(incoming.get(sid, []))} outgoing={outgoing.get(sid, [])}")

sig_path = BOOK_DIR / "ingest_output" / "signals.tsv"
sig = collections.defaultdict(list)
try:
    with open(sig_path, encoding="utf-8") as f:
        hdr = f.readline().rstrip("\n").split("\t")
    with open(sig_path, encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            try:
                sid = int(list(row.values())[0])
            except Exception:
                continue
            for k, v in row.items():
                if k.lower() in ("id", "sid", "section", "num", "from"):
                    continue
                if v and v.strip() not in ("", "0", "False", "false"):
                    sig[k].append(sid)
except Exception as exc:
    print(f"ERROR signals.tsv unreadable: {type(exc).__name__}", file=sys.stderr)
    sys.exit(2)
print(f"signals cols={hdr}")
for k in sorted(sig):
    sects = sorted(set(sig[k]))
    print(f"  {k}: count={len(sects)} sects={sects}")

COMBAT_RE = re.compile(r'->\s*combat\w*\(".*?",\s*(-?\d+),\s*(-?\d+),\s*(\d+),\s*(\d+),\s*(\d+)')
combat_true = sorted(s for s in knots if COMBAT_RE.search(txts[s]))
allow_sects = sorted({s for s in knots for m in COMBAT_RE.finditer(txts[s]) if m.group(3) == "1"})
print(f"combat true_knots={combat_true} count={len(combat_true)}")
print(f"combat allow_evasion_sects={allow_sects}")
exp = cfg.get("expected_combat_list")
if exp is not None and sorted(exp) != combat_true:
    fails.append(f"combat_list_mismatch got={combat_true} exp={sorted(exp)}")
combat_sig = sorted(set(sig.get("combat", [])))
print(f"combat signal_only={sorted(set(combat_sig) - set(combat_true))} "
      f"true_no_signal={sorted(set(combat_true) - set(combat_sig))}")
if sorted(set(combat_true) - set(combat_sig)):
    fails.append("combat_true_no_signal")

CODE_RE = {
    "nobles": re.compile(r"take_nobles\(|add_nobles\(|\bnobles\s*>=|nobles\s*=\s*nobles\s*[+-]"),
    "meal": re.compile(r"require_meal\(|\bmeals\s*=\s*meals\s*[+-]"),
    "rnt": re.compile(r"roll_rnt\(\)"),
}
allow = cfg.get("signal_nocode_allow", {}) or {}
for cat, code_re in CODE_RE.items():
    sects = sorted(set(sig.get(cat, [])))
    bad = [s for s in sects if not code_re.search(txts.get(s, "")) and s not in allow.get(cat, [])]
    print(f"{cat}: signal={len(sects)} uncovered={bad}")
    if bad:
        fails.append(f"{cat}_uncovered={bad}")

terminals = sorted(s for s in knots if not outgoing[s])
death_sig = sorted(set(sig.get("death", [])))
print(f"terminals count={len(terminals)} sects={terminals}")
print(f"INFO death_signal={len(death_sig)} overlap_terminals={len(set(death_sig) & set(terminals))}")

todo_total = sum(len(_common.TODO_RE.findall(t)) for t in txts.values())
print(f"TODO census={todo_total}")
if todo_total:
    fails.append(f"todo={todo_total}")

print(f"QA_SIGNALS book=01 {'PASS' if not fails else 'FAIL:' + ','.join(fails)}")
sys.exit(1 if fails else 0)

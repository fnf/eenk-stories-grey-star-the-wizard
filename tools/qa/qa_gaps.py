#!/usr/bin/env python3
"""Book-01 diagnostic gate: live signal-vs-code gap census. No prose.

Phase 5b rewrite: the Phase 1 version carried hardcoded Lone-Wolf
book-01 sect lists and a section_restore (Healing) cross-check that
is meaningless in Grey Star (no Healing discipline, no
section_restore model). This version derives every list live from
ingest_output/signals.tsv + the generated chunks:

- nobles/meal/rnt signal sects must carry a matching code token
  (cfg signal_nocode_allow excuses measured flavour mentions);
- true combat knots must all carry the combat signal;
- any TODO(...) left in generated ink fails (census);
- willpower/endurance signal sects without a spend/assignment token
  are INFO only (threshold/flavour mentions; counted for the
  prose-mechanic scan class, decisions.log (i)).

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

ap = argparse.ArgumentParser(description="book01 diagnostic qa_gaps")
_common.add_book_args(ap)
args = ap.parse_args()
BOOK_DIR = _common.resolve_book_dir(args, __file__)
cfg = _common.load_qa_config(BOOK_DIR)
if cfg.get("book") != "01":
    print("ERROR qa_gaps is a book01-only diagnostic; use --book 01", file=sys.stderr)
    sys.exit(2)
print(f"BOOK 01 dir={BOOK_DIR.name} (diagnostic gate)")

knots, _ = _common.load_knots(BOOK_DIR)
txts = {sid: "\n".join(lines) for sid, lines in knots.items()}

sig_path = BOOK_DIR / "ingest_output" / "signals.tsv"
sig = collections.defaultdict(list)
try:
    with open(sig_path, encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            first = list(row.values())[0]
            try:
                sid = int(first)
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

CODE_RE = {
    "nobles": re.compile(r"take_nobles\(|add_nobles\(|\bnobles\s*>=|nobles\s*=\s*nobles\s*[+-]"),
    "meal": re.compile(r"require_meal\(|\bmeals\s*=\s*meals\s*[+-]"),
    "rnt": re.compile(r"roll_rnt\(\)"),
}
allow = cfg.get("signal_nocode_allow", {}) or {}
fails = []

for cat in ("nobles", "meal", "rnt"):
    sects = sorted(set(sig.get(cat, [])))
    uncovered = [s for s in sects if not CODE_RE[cat].search(txts.get(s, ""))]
    excused = [s for s in uncovered if s in allow.get(cat, [])]
    bad = [s for s in uncovered if s not in allow.get(cat, [])]
    print(f"{cat}: signal={len(sects)} uncovered={bad} excused={excused}")
    if bad:
        fails.append(f"{cat}_uncovered={bad}")

combat_true = sorted(s for s in knots if re.search(r"->\s*combat\w*\(", txts[s]))
combat_sig = sorted(set(sig.get("combat", [])))
missing_sig = [s for s in combat_true if s not in combat_sig]
print(f"combat: true={len(combat_true)} signal={len(combat_sig)} "
      f"signal_only={sorted(set(combat_sig) - set(combat_true))} true_no_signal={missing_sig}")
if missing_sig:
    fails.append(f"combat_no_signal={missing_sig}")

def _nocode(cat, code_re):
    sects = sorted(set(sig.get(cat, [])))
    return [s for s in sects if not code_re.search(txts.get(s, ""))]

will_nocode = _nocode("willpower", re.compile(
    r"spend_willpower\(|gs_willpower\s*=\s*gs_willpower\s*[+-]|gs_willpower\s*(>=|<=|>|<)"))
end_nocode = _nocode("endurance", re.compile(
    r"gs_end\s*=\s*gs_end\s*[+-]|gs_end_max|->\s*combat\w*\(|require_meal\(|gs_end\s*(>=|<=|>|<)"))
print(f"INFO willpower signal_no_code count={len(will_nocode)} sects={will_nocode}")
print(f"INFO endurance signal_no_code count={len(end_nocode)} sects={end_nocode}")

todo_total = sum(len(_common.TODO_RE.findall(t)) for t in txts.values())
print(f"TODO census={todo_total}")
if todo_total:
    fails.append(f"todo={todo_total}")

print(f"QA_GAPS book=01 {'PASS' if not fails else 'FAIL:' + ','.join(fails)}")
sys.exit(1 if fails else 0)

#!/usr/bin/env python3
"""Book-01 diagnostic gate: live unreachable-knot census. No prose.

Phase 5b rewrite: the Phase 1 version carried a hardcoded
Lone-Wolf unvisited sect list and printed raw knot lines (prose) to
stdout. This version derives everything live from the generated
chunks and prints sect numbers/counts/types only:

- stateless BFS from sect1 over all diverts: unreachable knots must
  be exactly cfg orphan_allow (measured [110, 342]); anything else
  fails;
- per-unreachable incoming sources (sect numbers) + outgoing
  targets (sect numbers);
- INFO census: knots whose every incoming divert sits on a gated
  line (has_magic / nobles>= / gs_* condition on a choice line);
- INFO census: knots with zero incoming diverts overall.

Exit 0 pass, 1 fail, 2 usage/env error.
"""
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
cfg = _common.load_qa_config(BOOK_DIR)
if cfg.get("book") != "01":
    print("ERROR qa_unvisited is a book01-only diagnostic; use --book 01", file=sys.stderr)
    sys.exit(2)
print(f"BOOK 01 dir={BOOK_DIR.name} (diagnostic gate)")

knots, _ = _common.load_knots(BOOK_DIR)
DIVERT_RE = _common.DIVERT_RE
GATED_LINE_RE = re.compile(r"has_magic\(|nobles\s*>=|gs_end\s*(>=|<=|>|<)|gs_willpower\s*(>=|<=|>|<)|gs_cs\s*(>=|<=|>|<)")

incoming = collections.defaultdict(list)  # tgt -> [(src, gated_bool)]
outgoing = {}
for sid, lines in knots.items():
    tgts = []
    for ln in lines:
        clean = _common.strip_ink_comment(ln)
        gated = bool(GATED_LINE_RE.search(clean))
        for m in DIVERT_RE.finditer(clean):
            t = int(m.group(1))
            tgts.append(t)
            incoming[t].append((sid, gated))
    outgoing[sid] = tgts

seen = set()
stack = [1] if 1 in knots else []
while stack:
    x = stack.pop()
    if x in seen or x not in knots:
        continue
    seen.add(x)
    stack.extend(outgoing.get(x, []))
unreachable = sorted(set(knots) - seen)
orphan_allow = sorted(cfg.get("orphan_allow", []))
print(f"reachable={len(seen)}/{len(knots)} unreachable={unreachable} orphan_allow={orphan_allow}")
for sid in unreachable:
    srcs = sorted({s for s, _g in incoming.get(sid, [])})
    print(f"  sect{sid} incoming_from={srcs} outgoing={outgoing.get(sid, [])}")

zero_incoming = sorted(s for s in knots if not incoming.get(s))
print(f"INFO zero_incoming count={len(zero_incoming)} sects={zero_incoming}")

gated_only = sorted(
    s for s in knots
    if s != 1 and incoming.get(s) and all(g for _src, g in incoming[s])
)
print(f"INFO gated_only_incoming count={len(gated_only)} sects={gated_only}")

# Exact-match gate: the unreachable set must equal orphan_allow, so
# a stale allow entry (a sect that became reachable) also fails.
bad = [s for s in unreachable if s not in orphan_allow]
stale = [s for s in orphan_allow if s not in unreachable]
ok = not bad and not stale
print(f"QA_UNVISITED book=01 {'PASS' if ok else 'FAIL:unreachable=' + str(bad) + ' stale_allow=' + str(stale)}")
sys.exit(0 if ok else 1)

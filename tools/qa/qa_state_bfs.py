#!/usr/bin/env python3
"""Stateful may-reach BFS complementing qa_full's stateless unreachable gate.

Read-only censuses, strict (exit 1) with --strict or cfg
state_bfs_strict.  Wired into book.json qa lists where configured.
Precedent: qa_exploit_cycles.py (same _common book args, counts/sect numbers
only -- never story prose -- optional --strict).

Purpose: path-sensitive directed BFS WITHOUT cloning per-book directed
functions.  qa_full's
unreachable_bfs gate is stateless (every divert in a knot is an edge);
this tool tracks the small relevant state (nobles, cond-read items/flags,
cond-read counters) so a section that is graph-reachable but needs state
the player cannot have is distinguishable from one that is genuinely
reachable.  GRAPH_ONLY below is exactly that difference.

SOUNDNESS INVARIANT (may-reach over-approximation): an "unreachable"
finding must be trustworthy, so no modelling unknown is ever allowed to
kill a path.  Every uncertain effect branches over all modelled outcomes
(conditional lines apply-or-not, unknown nobles widens to threshold
representatives, remove-one branches over every relevant item present);
every unknown condition atom is traversable and censused (UNKNOWN_COND);
unknown effects are censused (UNKNOWN_EFF) and widened where they can
touch tracked state.  Widening (adding branches) is the only legitimate
fix for a wrongly-killed path; abstractions are never tuned to force
zero by dropping outcomes.

DISCIPLINE PRESETS: Grey Star printed creation -- all 21 choose-5-of-7
Lesser Magick combinations (C(7,5)=21, book_configs over
_common.MAGICKS).  Disc/rank
predicates are per-preset constants: _has_magic unfolds to a preset-list
membership test, rank_* / *_is_* unfold to LIST_COUNT(disciplines|
magnakai|magicks) >= N against the preset size.  Grey Star creation
stat ranges (CS 10-19; WILLPOWER=ENDURANCE 20-29 with END capped at
its start) seed initial variants via qa_config creation_stat_corners
when the book lists creation_stat_vars; gs_cs/gs_end/gs_end_max/
gs_willpower are then modelled counters (spend_willpower and the
require_meal starve branch shift them).  Magnakai disc *names* (B06+)
are not in the preset vocabulary, so those atoms are UNKNOWN
(traversable, censused) -- a known blind spot, see below.

STATE KEY (per preset): (knot, nobles, items_mask, flags_mask, counters).
nobles is exact 0..nobles_cap (cap read from the book's clamp, 50 universal;
lune-denominated books use their lune var mapped onto the same field).
items/flags are the cond-read closure only: pack/special items and flag
vars read by any choice or conditional-divert condition in the sections,
plus 2-level predicate unfolding through rules.ink/toolkit.ink function
bodies; pure disc predicates excluded; weapons excluded by design
(weapons ? X atoms are UNKNOWN, censused -- weapon state is not tracked
in phase 1); knot-local temps excluded (their atoms are UNKNOWN);
creation-ambiguous flags (written both 0 and 1 in creation knots, e.g.
has_backpack) excluded and UNKNOWN.  Counters (arrows/meals/doses/...
cond-read numeric vars with self +/- literal writes or counter names)
live in cells of a predicate abstraction over [0, max(8,
max_threshold+2)]: intervals between comparison thresholds collected
from expanded template conditions (exact values when thresholds are
dense).  Effects shift intervals and branch over every overlapped
cell; comparisons evaluate three-valued over intervals.  The same
bucketing applies to nobles on books where nobles is not
Pareto-dominated (see below), replacing exact nobles 0..cap there.  Visited states are
stored grouped per (preset,knot,masks,non-dominated dims) -> Pareto
frontier of nobles/counter vectors: a dimension is dominance-pruned
(higher value dominates lower at the same partial key) only when every
evaluated condition is provably monotone non-decreasing in it (AST scan
over template conditions with 2-level predicate expansion; ==/!= and
upper-bound reads disqualify).  Books with nobles </== gates (B06) keep bucketed
nobles; monotone books (B04) keep only the nobles frontier, exact dedup
otherwise.  Flag/counter atoms with no modelled grant anywhere
(=1 literal or ?-mirror for flags) are excluded from tracked state
and UNKNOWN -- weapon-mirror flags are the motivating case, weapons
being untracked.  Initial states branch over creation grants (VAR
defaults, single-grant and all-max variants from creation-knot
literals, following calls into stash-restore helpers).  Dominance is the spec's Pareto-merge of nobles per
(knot,masks) keeping the surviving (nondominated) set.

TRANSITIONS: head-segment straight-line effects at knot entry
(qa_fuzz parse_knot discipline; later-segment straight effects ride
on that segment's templates, not entry -- applying them at entry
would kill paths through other segments), plus literal modelled effects in
choice bodies on edges (add_nobles/take_nobles/pay/gain_nobles literal args,
clamped; offer_pack/weapon/meals, add_pack/add_weapon/add_special/
add_meal literal-arg may-acquire; drop_weapon; use_arrow -1;
relevant-flag literal writes ~ bNN_x = 0/1).  Tunnel diverts
-> fn(lit) resolve against function/knot bodies in rules.ink,
engine/toolkit.ink and the assembled full ink: each choice-body or
conditional group in the body is an alternative outcome (plus leave/noop).
Stitch knots resolve via gather segments in the same knot, widened
existentially; a loop-back divert to a segment already being resolved
becomes a self-loop template on the same knot (one iteration per BFS
step, entry effects reapplied -- counted stitchself).  Sequential
straight tunnels in a segment compose as pseudo-effects in order
(branching from each tunnel's groups at apply time), not as
alternative exits.  Fallthrough choices continue to post-choice-set
straight lines and to bare-gather (`-`) segments.  Choices after an
unconditional pure divert in the same segment are flow-dead in Ink
sequential semantics (verified against compiled JSON container
order) and are eliminated, censused as DEAD_CHOICE.  Nested-segment
conditions whose variables are written by effects earlier along the
resolution path are relaxed to traversable (condrelax, counted):
concatenating them onto the outer path would evaluate them on stale
state (e.g. a post-wager nobles<=0 gate behind a nobles>=stake choice).  END is excluded from key and effects in phase 1 (combat
is existential: branch over combat_result route targets parsed from the
knot chunk, else over all diverts in the knot).  Meals are a clamped
counter with existential require_meal branches (meal-1 /
starve-censused; the no-decrement branches coincide in
state because END is excluded).

ABSTRACTIONS (stay abstract/widened, counted): remove_one_pack_item /
lose_one_* (branch over relevant items present, plus backpack-or-meal
variant branches over meals), offer_* pack-full swaps (may-acquire +
may-lose-any via the tunnel alternative groups), variable-arg nobles
(widen to threshold representatives {0,cap,cur,t-1,t,t+1}), all other
~ calls/assignments (resolved 2 levels when a body exists in
rules/toolkit/full ink; otherwise censused and widened only where the
name can touch nobles/items/counters -- an unresolved effect assumed
state-neutral on tracked vars can only over-approximate, never kill).

TERMINATION: finite key space plus a hard expansion cap (default
1,000,000 expansions shared across presets, --max-expansions); on
exhaustion capped=1 is reported and counts are partial.  Settling is
round-robin by per-knot expansion count (then stateless depth) --
identical seen/exit sets if run to completion, far better sect
coverage under cap.  Presets run sequentially (all-full first);
when no condition is anti-monotone in preset inclusion (scan:
negative disc occurrences, rank ==/upper bounds), all-full's
reachable set is a superset of every preset's and the remaining
runs are skipped (preset_shortcut=1, executed=1).

OUTPUT (final line per book):
QA_STATE_BFS book=NN INFO presets=P visited=N graph_only=N
softlock_risk=N unknown_cond=N unknown_eff=N starve=N widened=N capped=0|1
allowed=N stale=M
visited = distinct states enqueued (summed over executed presets).
GRAPH_ONLY = sects seen by the qa_full-style stateless BFS (all sect
diverts, excl start/terminals/orphan_allow) but not state-seen.
SOFTLOCK_RISK = visited knots with at least one template whose exits
were false in every reaching state (and no terminal exit either;
under the cap, reaching states are those expanded, so softlock_risk
is a candidate list, not a proof).
unknown_cond / unknown_eff / widened = distinct censused atom/effect
descriptors (see INFO lines); starve = distinct sects where a
require_meal executed with meals==0.  allowed/stale count the optional
qa_config state_bfs_allow sect list (INFO ALLOW matched/stale; stale is
INFO only, never crashes); --strict exits 1 iff (graph_only - allowed)
is non-empty.
Exit 2 on usage/env error (inherited from _common).

BLIND SPOTS (phase 1): healing/combat-outcome probabilities not
modelled (combat existential; END/CS tracked as counters only on
books whose config lists creation_stat_vars); weapons untracked (weapons ? X and
LIST_COUNT(weapons) unknown); Magnakai disc names unknown-atom in every
preset (disc-only softlocks in B06+ are therefore not flagged); rank by
preset *size* only; knot-local temps unknown-atom; later-segment straight effects are
prepended to that segment's choice templates (they may execute after
some choices in file order -- over-approximation); bucketed
counters/nobles lose exact-value precision inside a cell (comparisons
straddling a cell are unknown/traversable, never false); creation
initial variants cover VAR/single-grant/all-max starts, so a gate
needing one creation grant present and another absent can be missed;
fallthrough/tunnel-continuation fallbacks widen to all knot diverts
(counted); lune and nobles (where both exist) share one abstract purse.
Stdlib only.  Every scanned line is stripped with
_common.strip_ink_comment first (enrich markers contain phantom diverts).
"""

import argparse
import collections
import functools
import heapq
import itertools
import pathlib
import random
import re
import sys
import zlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import _common

DEFAULT_CAP = 1000000
STATE_BRANCH_CAP = 128

KNOWN_COUNTERS = {"meals", "meal", "healing_potion", "meal_potion",
                  "red_meal"}
IGNORE_CALLS = {"check_death", "section_restore", "clear_potion",
                "clear_alether", "sync_torch_mirror"}
KEYWORDS = {"and", "or", "not", "true", "false", "return", "temp", "VAR"}
LIST_VARS = {"pack", "special", "weapons", "disciplines", "magnakai",
             "magicks", "backpack_items", "herb_pouch_items",
             "special_items"}
# Grey Star stat vars modelled as counters when the book config
# lists them in creation_stat_vars (creation corners seed starts).
GS_STAT_VARS = {"gs_cs", "gs_end", "gs_end_max", "gs_willpower"}
ITEM_LIST_VARS = ("pack", "special", "weapons", "backpack_items",
                  "herb_pouch_items", "special_items")

DIVERT_TOKEN_RE = re.compile(
    r"->\s*([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?(?:\s*\((?:[^()]|\([^()]*\))*\))?)?")
TOKEN_RE = re.compile(
    r"^([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)?)\s*(?:\((.*)\))?$", re.S)
SECT_TOKEN_RE = re.compile(r"^sect(\d+)(?:\.(\w+))?$")
IDENT_RE = re.compile(r"^[A-Za-z_]\w*$")
INT_RE = re.compile(r"^-?\d+$")
CALL_RE = re.compile(r"^([A-Za-z_]\w*)\s*\((.*)\)\s*$", re.S)
ASSIGN_RE = re.compile(r"^(?:temp\s+)?([A-Za-z_]\w*)\s*(\+=|-=|=)\s*(.+)$")
HEADER_RE = re.compile(r"^===\s*(?:function\s+)?([A-Za-z_]\w*)\s*(?:\(([^)]*)\))?\s*===")
GATHER_RE = re.compile(r"^-\s*\((\w+)\)")
LEADING_COND_RE = re.compile(r"^\+\s*\{([^{}]*)\}")
INLINE_COND_RE = re.compile(r"^\{([^{}]*)\}\s*->")
PURE_DIVERT_RE = re.compile(
    r"^->\s*([A-Za-z_]\w*(?:\.\w+)?(?:\s*\((?:[^()]|\([^()]*\))*\))?)\s*$")
OPENER_RE = re.compile(r"^(?:-\s*)?(?:\{([^{}]+):\s*|\{([^{}]+)\}\s*:?\s*)$")
INT_EXPR_RE = re.compile(r"^(-?\d+|0\s*-\s*\d+|\d+\s*-\s*0)$")


def strip_comment(line):
    return _common.strip_ink_comment(line)


def indent_of(raw):
    expanded = raw.expandtabs(4)
    return len(expanded) - len(expanded.lstrip(" "))


def _is_nobles_call(fname):
    """Currency calls only (add_nobles/take_nobles/b9_add_lune/...).
    Noun uses like offer_nobles_key are item tunnels, not currency."""
    if "offer" in fname or fname.startswith("has_"):
        return False
    if fname in ("add_nobles", "take_nobles", "add_lune", "take_lune",
                 "gain_nobles", "pay_nobles", "gain_lune", "pay_lune"):
        return True
    return bool(re.fullmatch(
        r"[A-Za-z_]*?(?:add|take|pay|gain|spend)_(?:nobles|lune)[A-Za-z_]*",
        fname))


@functools.lru_cache(maxsize=None)
def parse_int_token(text):
    if text is None:
        return None
    s = text.strip()
    try:
        return int(s)
    except ValueError:
        pass
    m = re.match(r"^0\s*-\s*(\d+)$", s)
    if m:
        return -int(m.group(1))
    m = re.match(r"^(\d+)\s*-\s*0$", s)
    if m:
        return int(m.group(1))
    m = re.match(r"^\(\s*(-?\d+)\s*\)$", s)
    if m:
        return int(m.group(1))
    return None


def split_args(text):
    if text is None or not text.strip():
        return []
    if "(" not in text and '"' not in text:
        return [p.strip() for p in text.split(",")]
    args, cur, depth, instr = [], "", 0, False
    for ch in text:
        if instr:
            cur += ch
            if ch == '"':
                instr = False
        elif ch == '"':
            instr = True
            cur += ch
        elif ch == "(":
            depth += 1
            cur += ch
        elif ch == ")":
            depth -= 1
            cur += ch
        elif ch == "," and depth == 0:
            args.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        args.append(cur.strip())
    return args


def divert_tokens(text):
    """All divert target tokens in a stripped line: 'name(args)' or ''."""
    out = []
    for m in DIVERT_TOKEN_RE.finditer(text):
        out.append((m.group(1) or "").strip())
    return out


def parse_token(raw):
    raw = (raw or "").strip()
    if not raw:
        return ("", None)
    m = TOKEN_RE.match(raw)
    if not m:
        return (raw, None)
    return (m.group(1), m.group(2) if m.group(2) is not None else None)


def extract_effect(text):
    """Return the '~ ...' effect segment of a line, or None."""
    i = text.find("~")
    if i < 0:
        return None
    seg = text[i:].strip()
    if re.match(r"~\s*(?:temp\s+)?[A-Za-z_]\w*\s*(?:\(|=|\+=|-=)", seg):
        return seg
    return None


def effect_live(seg):
    """False for effects that never change tracked state (temps, gs_*/
    roll assignments, healing/death bookkeeping).  Safe to drop at parse
    time: apply_one already ignores exactly these without census."""
    s = seg[1:].strip() if seg.startswith("~") else seg
    if re.match(r"temp\s+", s):
        return False
    m = ASSIGN_RE.match(s)
    if m:
        var = m.group(1)
        if (var.startswith("gs_") and var not in GS_STAT_VARS) \
                or "rnt" in var or re.fullmatch(r"roll\d*", var):
            return False
        if "roll_rnt()" in m.group(3):
            return False
        return True
    cm = CALL_RE.match(s)
    if cm and cm.group(1) in IGNORE_CALLS:
        return False
    return True


# --------------------------------------------------------------------------
# Condition parsing (Ink expressions -> AST tuples)
# AST: ('num',v) ('str',v) ('var',name) ('item',cat,token)
#      ('listhas',listvar,token) ('call',name,[args])
#      ('cmp',op,l,r) ('and',a,b) ('or',a,b) ('not',a) ('bin',op,l,r)
# --------------------------------------------------------------------------

_TOKEN_SPEC = [
    ("NUM", r"\d+"),
    ("STR", r'"[^"]*"'),
    ("OP2", r"==|!=|>=|<="),
    ("ID", r"[A-Za-z_]\w*"),
    ("OP", r"[><+\-*]"),
    ("LP", r"\("), ("RP", r"\)"), ("COMMA", r","),
    ("QMARK", r"\?"),
]
_TOKEN_MASTER = re.compile("|".join("(?P<%s>%s)" % (n, p) for n, p in _TOKEN_SPEC))


def _tokenize(text):
    toks, i = [], 0
    while i < len(text):
        if text[i].isspace():
            i += 1
            continue
        m = _TOKEN_MASTER.match(text, i)
        if not m:
            raise ValueError("bad char %r" % text[i])
        kind = m.lastgroup
        toks.append((kind, m.group(kind)))
        i = m.end()
    toks.append(("EOF", ""))
    return toks


class _CondParser:
    def __init__(self, text):
        self.toks = _tokenize(text)
        self.pos = 0

    def peek(self):
        return self.toks[self.pos]

    def next(self):
        tok = self.toks[self.pos]
        self.pos += 1
        return tok

    def expect(self, kind):
        tok = self.next()
        if tok[0] != kind:
            raise ValueError("want %s got %r" % (kind, tok))
        return tok

    def parse(self):
        node = self.p_or()
        if self.peek()[0] != "EOF":
            raise ValueError("trailing tokens")
        return node

    def p_or(self):
        node = self.p_and()
        while self.peek() == ("ID", "or"):
            self.next()
            node = ("or", node, self.p_and())
        return node

    def p_and(self):
        node = self.p_not()
        while self.peek() == ("ID", "and"):
            self.next()
            node = ("and", node, self.p_not())
        return node

    def p_not(self):
        if self.peek() == ("ID", "not"):
            self.next()
            return ("not", self.p_not())
        return self.p_cmp()

    def p_cmp(self):
        node = self.p_add()
        kind, val = self.peek()
        if kind in ("OP2",) or (kind == "OP" and val in (">", "<")):
            self.next()
            node = ("cmp", val, node, self.p_add())
        return node

    def p_add(self):
        node = self.p_mul()
        while self.peek()[0] == "OP" and self.peek()[1] in ("+", "-"):
            op = self.next()[1]
            node = ("bin", op, node, self.p_mul())
        return node

    def p_mul(self):
        node = self.p_unary()
        while self.peek() == ("OP", "*"):
            self.next()
            node = ("bin", "*", node, self.p_unary())
        return node

    def p_unary(self):
        if self.peek() == ("OP", "-"):
            self.next()
            operand = self.p_unary()
            if operand[0] == "num":
                return ("num", -operand[1])
            return ("bin", "-", ("num", 0), operand)
        return self.p_primary()

    def p_primary(self):
        kind, val = self.next()
        if kind == "NUM":
            return ("num", int(val))
        if kind == "STR":
            return ("str", val[1:-1])
        if kind == "LP":
            node = self.p_or()
            self.expect("RP")
            return node
        if kind == "ID":
            if self.peek()[0] == "QMARK":
                self.next()
                _k2, tok = self.next()
                if _k2 not in ("ID", "NUM"):
                    raise ValueError("bad ? token")
                if val in ITEM_LIST_VARS:
                    return ("item", val, tok)
                return ("listhas", val, tok)
            if self.peek()[0] == "LP":
                self.next()
                args = []
                if self.peek()[0] != "RP":
                    while True:
                        args.append(self.p_or())
                        if self.peek()[0] == "COMMA":
                            self.next()
                            continue
                        break
                self.expect("RP")
                return ("call", val, tuple(args))
            return ("var", val)
        raise ValueError("unexpected %r" % ((kind, val),))


def parse_cond_ast(text, cache):
    if text in cache:
        return cache[text]
    try:
        ast = _CondParser(text).parse()
    except Exception:
        ast = None
    cache[text] = ast
    return ast


# --------------------------------------------------------------------------
# Book model: closure, defs, templates, evaluator, effects, BFS
# --------------------------------------------------------------------------

class Model:
    def __init__(self, book_dir, cfg):
        self.book_dir = pathlib.Path(book_dir)
        self.cfg = cfg
        self.knots, self.order = _common.load_knots(book_dir)
        self.unknown_cond = set()
        self.unknown_eff = set()
        self.widened = set()
        self.starve_sites = set()
        self.dead_choice_sites = set()
        self.nobles_bucketed = False
        self.nobles_buckets = None
        self.cond_cache = {}
        self._unfold_cache = {}
        self._func_var_cache = {}
        self._load_defs()
        self._load_vars()
        self._build_closure()
        self._parse_all_knots()
        self._build_templates()
        self._build_counter_buckets()

    # ---------- definitions & VARs ----------
    def _iter_def_sources(self):
        # Priority rules > toolkit > full ink: parse in that order, first wins.
        sources = []
        rules = self.book_dir / "rules.ink"
        if rules.exists():
            sources.append(rules)
        for rel in self.cfg.get("toolkit_path", []) or []:
            p = (self.book_dir / rel)
            if p.exists():
                sources.append(p)
        full_dir = self.book_dir / "build" / "full"
        book = str(self.cfg.get("book", "")).strip()
        if book.isdigit():
            full = full_dir / ("book%s_full.ink" % book.zfill(2))
            if full.exists():
                sources.append(full)
        return sources

    def _load_defs(self):
        self.defs = {}   # name -> (params, [(indent, stripped_text)])
        for path in self._iter_def_sources():
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
            cur_name, cur_params, cur_body = None, [], []

            def flush():
                if cur_name is None:
                    return
                if re.fullmatch(r"sect\d+", cur_name):
                    return
                if cur_name not in self.defs:
                    self.defs[cur_name] = (list(cur_params), list(cur_body))

            for raw in lines:
                m = HEADER_RE.match(raw.strip())
                if m:
                    flush()
                    cur_name = m.group(1)
                    cur_params = split_args(m.group(2))
                    cur_body = []
                    continue
                if cur_name is not None:
                    cur_body.append((indent_of(raw), strip_comment(raw)))
            flush()

    def _load_vars(self):
        self.var_init = {}
        for path in self._iter_def_sources():
            for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
                m = re.match(r"^VAR\s+([A-Za-z_]\w*)\s*=\s*(-?\d+)\s*$", raw.strip())
                if m and m.group(1) not in self.var_init:
                    self.var_init[m.group(1)] = int(m.group(2))

    # ---------- cond-read closure ----------
    def _section_lines(self):
        out = []
        for sid in self.order:
            for raw in self.knots[sid]:
                out.append(strip_comment(raw))
        return out

    def _collect_conds(self, slines):
        conds = []
        for text in slines:
            s = text.strip()
            if s.startswith("+"):
                m = LEADING_COND_RE.match(s)
                if m:
                    conds.append(m.group(1))
                continue
            for m in re.finditer(r"\{([^{}]{1,200})\}\s*->", s):
                conds.append(m.group(1))
            m = OPENER_RE.match(s)
            if m:
                conds.append(m.group(1) or m.group(2))
            m = re.match(r"^\{([^{}]{1,200})\}\s*:\s*$", s)
            if m:
                conds.append(m.group(1))
        return conds

    def _scan_expr(self, expr, depth, items, vars_out, seen_funcs, exclude):
        for cat, tok in re.findall(r"\b(pack|special|weapons)\s*\?\s*([A-Za-z_]\w*)", expr):
            if tok not in exclude:
                items.add("%s:%s" % (cat, tok))
        if depth < 2:
            for fn in re.findall(r"\b([A-Za-z_]\w*)\s*\(", expr):
                if fn in seen_funcs or fn not in self.defs:
                    continue
                seen_funcs.add(fn)
                params, body = self.defs[fn]
                body_text = "\n".join(t for _i, t in body)
                self._scan_expr(body_text, depth + 1, items, vars_out,
                                seen_funcs, set(params) | set(exclude))
        e2 = re.sub(r"\b\w+\s*\?\s*\w+", " ", expr)
        e2 = re.sub(r"\b[A-Za-z_]\w*\s*\([^()]*\)", " ", e2)
        e2 = re.sub(r'"[^"]*"', " ", e2)
        for v in re.findall(r"[A-Za-z_]\w*", e2):
            if v not in KEYWORDS:
                vars_out.add(v)

    def _creation_scan(self):
        created_items, ambiguous_flags = set(), set()
        flag_literals = collections.defaultdict(set)
        counter_literals = collections.defaultdict(set)
        # Creation knots plus bodies they call (depth<=2: stash-restore
        # and kit helpers grant flags/counters at creation time).
        bodies = []
        seen_defs = set()
        queue = []
        for name in ("new_character", "veteran_character", "new_character_new",
                     "choose_path"):
            if name in self.defs:
                queue.append((name, 0))
        while queue:
            name, depth = queue.pop(0)
            if name in seen_defs or name not in self.defs:
                continue
            seen_defs.add(name)
            _params, body = self.defs[name]
            bodies.append(body)
            if depth < 2:
                text_all = "\n".join(t for _i, t in body)
                for fn in re.findall(r"\b([A-Za-z_]\w*)\s*\(", text_all):
                    if fn in self.defs and fn not in seen_defs:
                        queue.append((fn, depth + 1))
                for fn in re.findall(r"->\s*([A-Za-z_]\w*)", text_all):
                    if fn in self.defs and fn not in seen_defs:
                        queue.append((fn, depth + 1))
        for body in bodies:
            for _ind, text in body:
                for cat, tok in re.findall(
                        r"\b(pack|special|weapons)\s*\+=\s*([A-Za-z_]\w*)", text):
                    created_items.add("%s:%s" % (cat, tok))
                for fn, cat in (("add_pack", "pack"), ("add_special", "special"),
                                ("add_weapon", "weapons")):
                    for tok in re.findall(r"\b%s\(\s*([A-Za-z_]\w*)\s*\)" % fn, text):
                        created_items.add("%s:%s" % (cat, tok))
                for var, tok in re.findall(
                        r"\b(pack|special|weapons)\s*=\s*\(([^)]*)\)", text):
                    for t in re.findall(r"[A-Za-z_]\w*", tok):
                        created_items.add("%s:%s" % (var, t))
                for var, val in re.findall(
                        r"~\s*(?:temp\s+)?([A-Za-z_]\w*)\s*=\s*([01])(?![\d.])", text):
                    flag_literals[var].add(val)
                for var, val in re.findall(
                        r"~\s*(?:temp\s+)?([A-Za-z_]\w*)\s*=\s*(-?\d+)\s*$", text.strip()):
                    counter_literals[var].add(int(val))
        for var, vals in flag_literals.items():
            if vals == {"0", "1"}:
                ambiguous_flags.add(var)
        return created_items, ambiguous_flags, counter_literals, flag_literals

    def _section_granted_items(self, slines):
        granted = set()
        for text in slines:
            for cat, tok in re.findall(r"\b(pack|special|weapons)\s*\+=\s*([A-Za-z_]\w*)", text):
                granted.add("%s:%s" % (cat, tok))
            for fn, cat in (("add_pack", "pack"), ("add_special", "special"),
                            ("add_weapon", "weapons")):
                for tok in re.findall(r"\b%s\(\s*([A-Za-z_]\w*)\s*\)" % fn, text):
                    granted.add("%s:%s" % (cat, tok))
            for tok in re.findall(r"->\s*offer_pack\(\s*([A-Za-z_]\w*)", text):
                granted.add("pack:%s" % tok)
            for tok in re.findall(r"->\s*\w*offer\w*pack\w*\(\s*([A-Za-z_]\w*)", text):
                granted.add("pack:%s" % tok)
        return granted

    def _build_closure(self):
        slines = self._section_lines()
        self.section_lines = slines
        conds = self._collect_conds(slines)
        self.cond_strings = conds

        # Nobles-like vars: nobles/lune + bNN_lune/bNN_nobles style names read in conds.
        nobles_vars = {"nobles", "lune"}
        for c in conds:
            for v in re.findall(r"\b([A-Za-z_]\w*)\s*(?:==|!=|>=|<=|>|<)", c):
                if re.fullmatch(r"b\d+_(lune|nobles)", v) or v in ("nobles", "lune"):
                    nobles_vars.add(v)
                elif "lune" in v and re.search(r"\b%s\s*(>=|<=|>|<|==)" % re.escape(v), c):
                    nobles_vars.add(v)
        self.nobles_vars = nobles_vars

        # Nobles cap: clamp `var > N: var = N` in rules/toolkit, else 50.
        cap = 50
        clamp_text = ""
        rules = self.book_dir / "rules.ink"
        if rules.exists():
            clamp_text += rules.read_text(encoding="utf-8", errors="replace")
        for rel in self.cfg.get("toolkit_path", []) or []:
            p = self.book_dir / rel
            if p.exists():
                clamp_text += "\n" + p.read_text(encoding="utf-8", errors="replace")
        for gv in sorted(nobles_vars):
            for m in re.finditer(r"\b%s\s*>\s*(\d+)" % re.escape(gv), clamp_text):
                cap = max(cap, int(m.group(1)))
        self.nobles_cap = cap

        # Nobles thresholds (for widening representatives).
        self.nobles_thresholds = set()
        for c in conds:
            for v, n in re.findall(r"\b([A-Za-z_]\w*)\s*(?:==|!=|>=|<=|>|<)\s*(-?\d+)", c):
                if v in nobles_vars or "nobles" in v or "lune" in v:
                    self.nobles_thresholds.add(int(n))
            for n, v in re.findall(r"(-?\d+)\s*(?:==|!=|>=|<=|>|<)\s*([A-Za-z_]\w*)", c):
                if v in nobles_vars or "nobles" in v or "lune" in v:
                    self.nobles_thresholds.add(int(n))

        items, vars_read = set(), set()
        for c in conds:
            self._scan_expr(c, 0, items, vars_read, set(), set())

        all_text = "\n".join(slines)
        for src in self._iter_def_sources():
            all_text += "\n" + src.read_text(encoding="utf-8", errors="replace")
        temps = set(re.findall(r"\btemp\s+([A-Za-z_]\w*)", all_text))

        flag_writes = collections.defaultdict(set)
        self_counter = set()
        for m in re.finditer(r"~\s*(?:temp\s+)?([A-Za-z_]\w*)\s*=\s*([01])(?![\d.])", all_text):
            flag_writes[m.group(1)].add(m.group(2))
        for v in re.findall(r"~\s*(?:temp\s+)?([A-Za-z_]\w*)\s*=\s*\1\s*[+-]", all_text):
            self_counter.add(v)
        for v in re.findall(r"~\s*([A-Za-z_]\w*)\s*(?:\+=|-=)", all_text):
            self_counter.add(v)

        cmp_ops = collections.defaultdict(set)
        cmp_vals = collections.defaultdict(set)
        for c in conds:
            for v, op, n in re.findall(r"\b([A-Za-z_]\w*)\s*(==|!=|>=|<=|>|<)\s*(-?\d+)", c):
                cmp_ops[v].add(op)
                cmp_vals[v].add(int(n))
            for n, op, v in re.findall(r"(-?\d+)\s*(==|!=|>=|<=|>|<)\s*([A-Za-z_]\w*)", c):
                cmp_ops[v].add(op)
                cmp_vals[v].add(int(n))

        created_items, ambiguous_flags, creation_counter_literals, \
            creation_flag_literals = self._creation_scan()
        self.created_items = created_items
        self.section_granted = self._section_granted_items(slines)
        # Creation-only items are UNKNOWN atoms (never tracked bits).
        self.unknown_creation_items = {
            it for it in created_items
            if it not in self.section_granted and ":" in it}

        rel_items = sorted(it for it in items
                           if not it.startswith("weapons:")
                           and it not in self.unknown_creation_items)
        self.rel_items = rel_items
        self.item_idx = {name: i for i, name in enumerate(rel_items)}

        counters, flags = [], []
        excluded = temps | nobles_vars | LIST_VARS | KEYWORDS | {"combat_result"}
        known_flags = (set(flag_writes) | set(creation_flag_literals)
                       | set(self.var_init))
        # A cond-read flag/counter with no modelled grant anywhere
        # (=1 literal or ?-mirror assignment for flags; self +/-
        # or literal assignment for counters, creation included) can
        # never be set by tracked effects -- e.g. weapon-mirror flags
        # (weapons are untracked).  Excluding it makes its atoms
        # UNKNOWN/traversable instead of permanently false.
        grantable_flags = {
            v for v in vars_read
            if re.search(r"~\s*(?:temp\s+)?%s\s*=\s*1(?![\d.])" % re.escape(v),
                         all_text)
            or re.search(r"~\s*(?:temp\s+)?%s\s*=[^\n]*\?" % re.escape(v),
                         all_text)}
        grantable_counters = {
            v for v in vars_read
            if v in self_counter or v in creation_counter_literals
            or re.search(r"~\s*(?:temp\s+)?%s\s*=\s*-?\d+" % re.escape(v),
                         all_text)}
        for v in sorted(vars_read):
            if v in excluded:
                continue
            stat_vars = set(self.cfg.get("creation_stat_vars") or [])
            if (v.startswith("gs_") and v not in stat_vars) \
                    or re.fullmatch(r"roll\d*", v) or "rnt" in v:
                continue
            if v in ambiguous_flags:
                continue
            is_counter = (
                v in KNOWN_COUNTERS
                or v in stat_vars
                or v.endswith("_arrows") or v == "arrows"
                or v.endswith("_doses")
                or v == "fireseeds" or v.endswith("_fireseeds")
                or "_count" in v
                or (v in self_counter and (
                    cmp_ops.get(v, set()) - {"==", "!="}
                    or any(abs(x) > 1 for x in cmp_vals.get(v, ())))))
            if is_counter:
                if v in grantable_counters or v in stat_vars:
                    counters.append(v)
            elif v in known_flags and v in grantable_flags:
                flags.append(v)
            # else: never written 0/1 anywhere modelled -> UNKNOWN atom
            # in evaluation (traversable, censused), not a tracked flag.
        self.counters = sorted(set(counters))
        self.flags = sorted(set(flags))
        self.counter_idx = {name: i for i, name in enumerate(self.counters)}
        self.flag_idx = {name: i for i, name in enumerate(self.flags)}
        self.ambiguous_flags = ambiguous_flags & vars_read
        self.temps = temps

        self.counter_caps = []
        cap_overrides = self.cfg.get("counter_cap_overrides") or {}
        for v in self.counters:
            if v in cap_overrides:
                self.counter_caps.append(int(cap_overrides[v]))
            else:
                thr = max([abs(x) for x in cmp_vals.get(v, ())] + [0])
                self.counter_caps.append(max(8, thr + 2))

        # Initial masks / counters.
        self.init_items_mask = 0
        for name, i in self.item_idx.items():
            if name in created_items:
                self.init_items_mask |= (1 << i)
        self.init_flags_mask = 0
        for name, i in self.flag_idx.items():
            if self.var_init.get(name, 0):
                self.init_flags_mask |= (1 << i)
        init_counters = []
        for v in self.counters:
            val = self.var_init.get(v, 0)
            if v == "meals":
                val = max(val, 1)   # qa_fuzz precedent: meals start = 1
            if (v.endswith("_arrows") or v == "arrows") and val == 0:
                lits = creation_counter_literals.get(v, set())
                if lits:
                    val = max(lits)
            cap_i = self.counter_caps[self.counter_idx[v]]
            init_counters.append(max(0, min(cap_i, val)))
        self.init_counter_points = tuple(init_counters)
        self.init_counters = tuple(init_counters)  # buckified after templates
        # Initial-state variants: VAR defaults, plus single-grant and
        # all-max variants for flags/counters granted at creation
        # (kit-page choices in creation knots are not sects in the BFS
        # graph).  Existential may-reach starts, never kills: a gate on
        # a creation-granted flag/counter (e.g. B07 fireseeds) is
        # satisfiable in the all-max/single variants, ==0 gates in the
        # VAR-default variant.
        variants = [(self.init_items_mask, self.init_flags_mask,
                     self.init_counter_points)]
        grant_flags = [f for f in self.flags
                       if creation_flag_literals.get(f) == {"1"}]
        grant_counters = []
        for v in self.counters:
            lits = creation_counter_literals.get(v, set())
            if lits and max(lits) > self.init_counter_points[self.counter_idx[v]]:
                grant_counters.append((v, max(lits)))
        for f in grant_flags:
            variants.append((self.init_items_mask,
                             self.init_flags_mask | (1 << self.flag_idx[f]),
                             self.init_counter_points))
        for v, mx in grant_counters:
            ct = list(self.init_counter_points)
            ct[self.counter_idx[v]] = max(
                0, min(self.counter_caps[self.counter_idx[v]], mx))
            variants.append((self.init_items_mask, self.init_flags_mask,
                             tuple(ct)))
        if grant_flags or grant_counters:
            fm = self.init_flags_mask
            for f in grant_flags:
                fm |= (1 << self.flag_idx[f])
            ct = list(self.init_counter_points)
            for v, mx in grant_counters:
                ct[self.counter_idx[v]] = max(
                    0, min(self.counter_caps[self.counter_idx[v]], mx))
            variants.append((self.init_items_mask, fm, tuple(ct)))
        # Grey Star creation stat corners (config data): cross every
        # variant above with each printed-creation corner for the
        # creation_stat_vars counters (CS/END/END_MAX/WILLPOWER
        # ranges).  Existential may-reach widening only.
        stat_vars = list(self.cfg.get("creation_stat_vars") or [])
        corners = self.cfg.get("creation_stat_corners") or []
        stat_cells = [(v, self.counter_idx[v]) for v in stat_vars
                      if v in self.counter_idx]
        if corners and stat_cells and len(stat_cells) == len(stat_vars):
            crossed = []
            for (im, fm2, ct0) in variants:
                for corner in corners:
                    ct = list(ct0)
                    for (_v, ci), val in zip(stat_cells, corner):
                        ct[ci] = max(0, min(self.counter_caps[ci], int(val)))
                    crossed.append((im, fm2, tuple(ct)))
            variants = variants + crossed
        self.init_state_variant_points = list(dict.fromkeys(variants))

        # Initial nobles: qa_fuzz creation-offset discipline on rules.ink.
        self.init_nobles = self._initial_nobles()

        reps = {0, cap}
        for t in self.nobles_thresholds:
            for d in (-1, 0, 1):
                if 0 <= t + d <= cap:
                    reps.add(t + d)
        self.nobles_reps = sorted(reps)

    def _initial_nobles(self):
        rules = self.book_dir / "rules.ink"
        txt = rules.read_text(encoding="utf-8", errors="replace") if rules.exists() else ""
        gv_alt = "|".join(re.escape(v) for v in sorted(self.nobles_vars))
        roll_vals = [int(x) for x in re.findall(
            r"\b(?:%s)\s*=\s*roll_rnt\(\)\s*\+\s*(\d+)" % gv_alt, txt)]
        if roll_vals:
            off = collections.Counter(roll_vals).most_common(1)[0][0]
            base = list(range(off, off + 10))
        elif re.search(r"\b(?:%s)\s*=\s*roll_rnt\(\)" % gv_alt, txt):
            base = list(range(0, 10))
        else:
            lit_vals = [int(x) for x in re.findall(
                r"\b(?:%s)\s*=\s*(\d+)\s*$" % gv_alt, txt, re.M)
                if int(x) <= self.nobles_cap]
            if lit_vals:
                base = [collections.Counter(lit_vals).most_common(1)[0][0]]
            else:
                base = [0]
        # Veteran nobles seeding (may-reach widening only): a
        # veteran_character can attain nobles up to the cap (carried
        # stepper +-1/+-5 via add_nobles, clamped at nobles_cap, plus a
        # roll_rnt()+10 pouch capped at nobles_cap in B06+), whereas a
        # new character starts at roll_rnt()+10 (10..19).  Seeding
        # only the new-character range therefore falsely leaves
        # sections behind a nobles>=threshold gate graph-only (e.g.
        # B08 sect20 via sect244 nobles>=20, its in-graph gains being
        # graph-disjoint from sect244).  Simple detection:
        # "veteran_character" present in rules.ink AND a veteran
        # nobles stepper/pouch pattern (add_nobles(<int>) stepper calls,
        # a vet_nobles segment, or *_vet_carried / *_vet_pouch vars).
        # When detected, union attainable representatives covering
        # every nobles threshold in the book -- section thresholds
        # (self.nobles_thresholds) plus rules.ink nobles comparisons --
        # seeding {t-1, t, t+1} clipped to [0, nobles_cap] for each
        # threshold t, plus {0, nobles_cap}.  Extra attainable seeds
        # only widen may-reachability (sound over-approximation);
        # books without a veteran nobles path keep the base list.
        has_veteran_nobles = (
            "veteran_character" in txt
            and re.search(
                r"add_nobles\(\s*-?\d+\s*\)|vet_nobles|_vet_carried\b|_vet_pouch\b",
                txt))
        if not has_veteran_nobles:
            return base
        cap = self.nobles_cap
        thresholds = set(getattr(self, "nobles_thresholds", ()) or ())
        for v, n in re.findall(
                r"\b([A-Za-z_]\w*)\s*(?:==|!=|>=|<=|>|<)\s*(-?\d+)", txt):
            if v in self.nobles_vars or "nobles" in v or "lune" in v:
                thresholds.add(int(n))
        for n, v in re.findall(
                r"(-?\d+)\s*(?:==|!=|>=|<=|>|<)\s*([A-Za-z_]\w*)", txt):
            if v in self.nobles_vars or "nobles" in v or "lune" in v:
                thresholds.add(int(n))
        reps = {0, cap}
        for t in thresholds:
            for d in (-1, 0, 1):
                if 0 <= t + d <= cap:
                    reps.add(t + d)
        return sorted(set(base) | reps)

    # ---------- knot parsing ----------
    def _parse_all_knots(self):
        self.parsed = {}
        for sid in self.order:
            self.parsed[sid] = self._parse_knot(sid)

    def _parse_knot(self, sid):
        raw_lines = [(indent_of(r), strip_comment(r)) for r in self.knots[sid]]
        segments = []
        seg = {"label": "", "lines": []}
        segments.append(seg)
        label_to_seg = {}
        for ind, text in raw_lines:
            s = text.strip()
            m = GATHER_RE.match(s) if ind == 0 else None
            if m or (ind == 0 and s == "-"):
                # Bare `-` gathers also join sequential choice sets in
                # the weave (e.g. take-item choice, then `-`, then
                # exit choices): they are segment boundaries too.
                seg = {"label": m.group(1) if m else "", "lines": []}
                if m:
                    label_to_seg[m.group(1)] = len(segments)
                segments.append(seg)
                continue
            seg["lines"].append((ind, text))

        entry_effects = []
        for seg_idx, seg in enumerate(segments):
            choices, straight = [], []
            straight_with_idx = []
            last_choice_end = 0
            lines = seg["lines"]
            i = 0
            flow_dead = False
            cond_ctx = None
            gather_ctx = False
            brace_block = False
            while i < len(lines):
                ind, text = lines[i]
                s = text.strip()
                if s.startswith("+"):
                    cond_m = LEADING_COND_RE.match(s)
                    cond = cond_m.group(1) if cond_m else None
                    body = []
                    j = i + 1
                    while j < len(lines):
                        ind2, txt2 = lines[j]
                        if not txt2.strip():
                            j += 1
                            continue
                        if ind2 <= ind:
                            break
                        body.append((ind2, txt2))
                        j += 1
                    body_effects = []
                    body_tokens = []
                    for ind2, txt2 in body:
                        body_tokens.extend(divert_tokens(txt2))
                        eff = extract_effect(txt2)
                        if eff and effect_live(eff):
                            body_effects.append((eff, ind2 > ind + 4))
                    if flow_dead:
                        # Choice after an unconditional straight divert
                        # in the same segment: unreachable in Ink flow
                        # (verified against compiled JSON container
                        # order).  Censused, not modelled as an exit.
                        self.dead_choice_sites.add(sid)
                    else:
                        choices.append({
                            "cond": cond,
                            "inline_tokens": divert_tokens(s),
                            "body_effects": body_effects,
                            "body_tokens": body_tokens,
                            "indent": ind,
                        })
                    last_choice_end = j
                    i = j
                    continue
                straight.append((ind, text))
                straight_with_idx.append((i, ind, text))
                eff = extract_effect(text)
                # Entry effects are head-segment straight effects only:
                # later-segment effects ride on that segment's templates
                # (applying them at knot entry would kill paths that
                # enter the knot through a different segment).
                if eff and effect_live(eff) and seg_idx == 0:
                    entry_effects.append((eff, ind > 0))
                if not flow_dead:
                    om = OPENER_RE.match(s) or re.match(r"^\{([^{}]+)\}\s*:\s*$", s)
                    if om:
                        cond_ctx = om.group(1) or om.group(2)
                    elif s == "{":
                        brace_block = True
                    elif s == "}":
                        brace_block = False
                        cond_ctx = None
                        gather_ctx = False
                    elif s.startswith("- else"):
                        cond_ctx = None
                        gather_ctx = True
                    elif re.match(r"^-\s+\S.*:\s*$", s) and not GATHER_RE.match(s):
                        gather_ctx = True
                    elif not cond_ctx and not gather_ctx and not brace_block \
                            and not INLINE_COND_RE.match(s):
                        pm = PURE_DIVERT_RE.match(s)
                        if pm:
                            nm, _a = parse_token(pm.group(1))
                            if nm in ("END", "game_over") \
                                    or SECT_TOKEN_RE.match(nm) \
                                    or nm in label_to_seg:
                                flow_dead = True
                    if divert_tokens(text):
                        gather_ctx = False
                i += 1
            seg["choices"] = choices
            seg["straight"] = straight
            seg["post_straight"] = [(ind, txt) for (li, ind, txt)
                                    in straight_with_idx
                                    if li >= last_choice_end]

        joined = "\n".join(t for _i, t in raw_lines)
        route = {}
        for m in re.finditer(r'combat_result\s*==\s*"(win|evaded|dead|timeout)"', joined):
            dm = re.search(r"->\s*sect(\d+)", joined[m.end():m.end() + 160])
            if dm:
                route.setdefault(m.group(1), int(dm.group(1)))
        sect_divs = []
        for _i, t in raw_lines:
            for m in _common.DIVERT_RE.finditer(t):
                sect_divs.append(int(m.group(1)))
        return {
            "segments": segments,
            "label_to_seg": label_to_seg,
            "entry_effects": entry_effects,
            "route": route,
            "sect_divs": sect_divs,
            "joined": joined,
        }

    # ---------- tunnel groups ----------
    def tunnel_groups(self, name, args):
        key = (name, tuple(args))
        cache = getattr(self, "_tunnel_cache", None)
        if cache is None:
            cache = self._tunnel_cache = {}
        if key not in cache:
            base, groups = self._tunnel_groups_uncached(name, list(args))
            # Drop effect lines that cannot change tracked state or
            # census (weapon calls; pack/special touches of items not
            # in the relevant set) and dedup identical alternative
            # groups -- offer_* bodies carry ~25 swap groups that mostly
            # collapse to the same relevant outcome.
            def relevant(item):
                text = item[0]
                s = text[1:].strip() if text.startswith("~") else text
                cm = CALL_RE.match(s)
                if cm and cm.group(1) in ("add_weapon", "drop_weapon"):
                    return False
                am = ASSIGN_RE.match(s)
                if am and am.group(1) in ("pack", "special")                         and am.group(2) in ("+=", "-="):
                    toks = re.findall(r"[A-Za-z_]\w*", am.group(3))
                    if toks and all("%s:%s" % (am.group(1), tok)
                                    not in self.item_idx for tok in toks):
                        return False
                return True

            base = [ln for ln in base if relevant(ln)]
            seen_grp = set()
            kept = []
            for grp in groups:
                fg = tuple(ln for ln in grp if relevant(ln))
                if fg and fg not in seen_grp:
                    seen_grp.add(fg)
                    kept.append(list(fg))
            cache[key] = (base, kept)
        return cache[key]

    def _subst_params(self, text, params, args):
        for p, a in zip(params, args):
            a = a.strip()
            text = re.sub(r"\b%s\b" % re.escape(p), a, text)
        return text

    def _tunnel_groups_uncached(self, name, args):
        """Return (base_effects, [alternative groups]) for a defn call."""
        if name not in self.defs:
            return [], []
        params, body = self.defs[name]
        base, groups = [], []
        i = 0
        while i < len(body):
            ind, text = body[i]
            s = self._subst_params(text.strip(), params, args)
            if not s:
                i += 1
                continue
            if s.startswith("+"):
                grp = []
                j = i + 1
                while j < len(body):
                    ind2, txt2 = body[j]
                    if not txt2.strip():
                        j += 1
                        continue
                    if ind2 <= ind:
                        break
                    eff = extract_effect(self._subst_params(txt2, params, args))
                    if eff and effect_live(eff):
                        grp.append((eff, ind2 > ind + 4))
                    j += 1
                if grp:
                    groups.append(grp)
                i = j
                continue
            if OPENER_RE.match(s) or re.match(r"^\{([^{}]+)\}\s*:\s*$", s):
                grp = []
                j = i + 1
                while j < len(body):
                    ind2, txt2 = body[j]
                    if not txt2.strip():
                        j += 1
                        continue
                    if ind2 <= ind and txt2.strip() != "}":
                        break
                    eff = extract_effect(self._subst_params(txt2, params, args))
                    if eff and effect_live(eff):
                        grp.append((eff, True))
                    j += 1
                if grp:
                    groups.append(grp)
                i = j
                continue
            eff = extract_effect(s)
            if eff and effect_live(eff):
                base.append((eff, ind > 0))
            i += 1
        return base, groups

    # ---------- templates ----------
    def _build_templates(self):
        self.templates = {}
        for sid in self.order:
            self._cur_sid = sid
            seen = set()
            tmpls = self._segment_exits(sid, 0, ())
            dedup = []
            seen_keys = set()
            for t in tmpls:
                if t not in seen_keys:
                    seen_keys.add(t)
                    dedup.append(t)
            self.templates[sid] = dedup

    # A template: (target_sect_or_None, conds_tuple, effects_tuple, alts_tuple)
    # target None = terminal exit (game_over/END/falloff).  effects are
    # (text, conditional) pairs.  alts are alternative effect groups from
    # a tunnel body (plus () = noop alternative).
    def _cond_relaxed(self, sid, cond_text, effects):
        """True if cond reads a variable written by effects occurring
        before it along the resolution path.  Nested-segment conditions
        are concatenated onto the outer path and would otherwise be
        evaluated on the entry state with stale values (e.g. a
        post-wager nobles<=0 gate behind a nobles>=stake choice).  Relaxed
        conditions are traversable and censused (widened)."""
        if not effects:
            return False
        cond_vars = set(re.findall(r"[A-Za-z_]\w*", cond_text))
        written = set()
        for (txt, _c) in effects:
            s = txt[1:].strip() if txt.strip().startswith("~") else txt.strip()
            am = ASSIGN_RE.match(s)
            if am:
                v = am.group(1)
                written.add(v)
                if v in ("pack", "special", "weapons"):
                    written.update(re.findall(r"[A-Za-z_]\w*", am.group(3)))
                if self._is_nobles_var(v):
                    written.update(self.nobles_vars)
                continue
            cm = CALL_RE.match(s)
            if cm:
                fn = cm.group(1)
                written.add(fn)
                if "nobles" in fn or "lune" in fn:
                    written.update(self.nobles_vars)
                written.update(re.findall(r"[A-Za-z_]\w*", cm.group(2)))
        if cond_vars & written:
            self.widened.add("condrelax:%s" % sid)
            return True
        return False

    def _prepend(self, sid, conds, effects, alts, sub):
        out = []
        for (tgt, tconds, teff, talts) in sub:
            kept = tuple(c for c in tconds
                         if not self._cond_relaxed(sid, c, effects))
            out.append((tgt, tuple(conds) + kept,
                        tuple(effects) + tuple(teff), talts))
        return out

    def _scan_straight(self, sid, seg_idx, seen, straight,
                     effects, seg_effects):
        out = []
        cond_ctx = None
        gather_ctx = False
        brace_block = False
        opener_effects = []
        prefix_tunnels = []
        for pos, (ind, text) in enumerate(straight):
            s = text.strip()
            if not s:
                continue
            if s.startswith("~"):
                eff = extract_effect(text)
                if eff and effect_live(eff):
                    item = (eff, cond_ctx is not None or ind > 0)
                    seg_effects.append(item)
                    if seg_idx > 0:
                        effects.append(item)
                continue
            om = OPENER_RE.match(s) or re.match(r"^\{([^{}]+)\}\s*:\s*$", s)
            if om:
                cond_ctx = om.group(1) or om.group(2)
                opener_effects = list(effects)
                eff = extract_effect(text)
                if eff and effect_live(eff):
                    seg_effects.append((eff, True))
                    if seg_idx > 0:
                        effects.append((eff, True))
                continue
            if s == "{":
                brace_block = True
                continue
            if s == "}":
                brace_block = False
                cond_ctx = None
                gather_ctx = False
                continue
            if s.startswith("- else"):
                cond_ctx = None
                gather_ctx = True
                continue
            if re.match(r"^-\s+\S.*:\s*$", s) and not GATHER_RE.match(s):
                gather_ctx = True
            toks = divert_tokens(text)
            if toks:
                inline_m = INLINE_COND_RE.match(s)
                inline_cond = inline_m.group(1) if inline_m else None
                later = []
                for _i2, t2 in straight[pos + 1:]:
                    if t2.strip().startswith("~"):
                        continue
                    later.extend(divert_tokens(t2))
                kill_after = False
                for ti, tok in enumerate(toks):
                    conds = ()
                    if ti == 0 and inline_cond:
                        conds = (inline_cond,)
                    elif cond_ctx:
                        conds = (cond_ctx,)
                    if self._is_tunnel_token(sid, tok):
                        # Sequential straight tunnels compose: pseudo-
                        # effect applied in order on every exit template
                        # of this segment (branching alternatives come
                        # from the tunnel body's own groups at apply time).
                        pseudo = "~ " + tok.strip()
                        if effect_live(pseudo):
                            cond_flag = bool(inline_cond or cond_ctx)
                            item = (pseudo, cond_flag)
                            effects.append(item)
                            seg_effects.append(item)
                            prefix_tunnels.append(item)
                        continue
                    cond_was_present = bool(conds)
                    if conds and self._cond_relaxed(
                            sid, conds[0],
                            effects if inline_cond else opener_effects):
                        conds = ()
                    cont = toks[ti + 1:] + later
                    out.extend(self._resolve_target(
                        sid, tok, conds, tuple(effects), cont, seg_idx, seen))
                    if not cond_was_present and not gather_ctx and not brace_block \
                            and PURE_DIVERT_RE.match(s):
                        nm, _a = parse_token(tok)
                        if nm in ("END", "game_over") \
                                or SECT_TOKEN_RE.match(nm) \
                                or nm in self.parsed[sid]["label_to_seg"]:
                            kill_after = True
                # A straight divert ends this flow path (tunnel chains are
                # handled through continuation tokens).
                cond_ctx = None
                gather_ctx = False
                if kill_after:
                    # Unconditional exit divert: later straight content
                    # in this segment is flow-dead in Ink.
                    break
            elif "~" in text:
                eff = extract_effect(text)
                if eff and effect_live(eff):
                    item = (eff, cond_ctx is not None or ind > 0)
                    seg_effects.append(item)
                    if seg_idx > 0:
                        effects.append(item)
        return out, prefix_tunnels

    def _segment_exits(self, sid, seg_idx, seen):
        parsed = self.parsed[sid]
        segs = parsed["segments"]
        if seg_idx >= len(segs):
            return [(None, (), (), ((),))]
        if seg_idx in seen:
            self.widened.add("stitchloop:%s" % sid)
            return []
        seen = seen + (seg_idx,)
        seg = segs[seg_idx]
        out = []
        # Straight diverts in this segment.  `effects` accumulates this
        # segment's straight effects for its divert templates (head-
        # segment ~ effects are already entry effects, so seg0 only
        # accumulates tunnels there); `seg_effects` is the full ordered
        # prefix (straight ~ lines + tunnel pseudo-effects) prepended
        # to this segment's choice/fallthrough templates.
        effects = []
        seg_effects = []
        out, prefix_tunnels = self._scan_straight(
            sid, seg_idx, seen, seg["straight"], effects,
            seg_effects)
        choice_prefix = tuple(seg_effects) if seg_idx > 0 else tuple(prefix_tunnels)
        # Choice exits in this segment.
        for choice in seg["choices"]:
            out.extend(self._choice_exits(sid, seg_idx, choice, seen,
                                          prefix=choice_prefix))
        # Fallthrough: no choices and no straight exit -> next segment.
        seg = segs[seg_idx]
        if not seg["choices"] and not out and seg_idx + 1 < len(segs):
            sub = self._segment_exits(sid, seg_idx + 1, seen)
            out.extend(self._prepend(sid, (), choice_prefix, ((),), sub))
        return out

    def _choice_exits(self, sid, seg_idx, choice, seen, prefix=()):
        conds = (choice["cond"],) if choice["cond"] else ()
        if conds and self._cond_relaxed(sid, conds[0], prefix):
            conds = ()
        effects = tuple(prefix) + tuple(choice["body_effects"])
        inline = [t for t in choice["inline_tokens"]]
        primary = []
        if inline and any(inline):
            primary = list(inline)
        elif inline:
            primary = list(choice["body_tokens"])
        else:
            primary = list(choice["body_tokens"])
        primary = [t for t in primary if t is not None]
        if primary:
            out = []
            for ti, tok in enumerate(primary):
                if tok == "" and ti != len(primary) - 1:
                    continue
                cont = primary[ti + 1:] + list(choice["body_tokens"])
                out.extend(self._resolve_target(
                    sid, tok, conds, effects, cont, seg_idx, seen))
            return out
        # Fallthrough choice: after its body, flow continues with the
        # straight lines following the choice set in this segment
        # (post_straight) and/or the next segment's exits.
        parsed = self.parsed[sid]
        out = []
        post = parsed["segments"][seg_idx].get("post_straight") or []
        if post:
            scanned, _pt = self._scan_straight(sid, seg_idx, seen, post,
                                               [], [])
            out.extend(self._prepend(sid, conds, effects, ((),), scanned))
        if seg_idx + 1 < len(parsed["segments"]):
            sub = self._segment_exits(sid, seg_idx + 1, seen)
            out.extend(self._prepend(sid, conds, effects, ((),), sub))
        if not out:
            out = [(None, conds, effects, ((),))]
        return out

    def _all_sect_templates(self, sid, conds, effects, alts=((),)):
        out = []
        for tgt in dict.fromkeys(self.parsed[sid]["sect_divs"]):
            if tgt in self.knots:
                out.append((tgt, tuple(conds), tuple(effects), tuple(alts)))
        return out

    def _is_tunnel_token(self, sid, tok):
        name, _args = parse_token(tok)
        if not name or name in ("END", "game_over"):
            return False
        if SECT_TOKEN_RE.match(name) or re.match(r"^combat\w*$", name):
            return False
        if name in self.parsed[sid]["label_to_seg"]:
            return False
        return (name in self.defs or "(" in tok
                or name.startswith(("offer_", "take_", "add_"))
                or "_offer_" in name)

    def _resolve_target(self, sid, raw_tok, conds, effects, cont, seg_idx, seen):
        name, args_str = parse_token(raw_tok)
        if name == "" :
            # Bare '->' with nothing after: tunnel-return marker in a
            # chain; treat as transparent continuation.
            return self._continuation(sid, conds, effects, cont, seg_idx, seen, ((),))
        if name in ("END", "game_over"):
            return [(None, tuple(conds), tuple(effects), ((),))]
        sm = SECT_TOKEN_RE.match(name)
        if sm:
            sect = int(sm.group(1))
            stitch = sm.group(2)
            if stitch:
                lbl = self.parsed[sid]["label_to_seg"].get(stitch)
                if lbl is not None:
                    if lbl in seen:
                        # Loop back to a segment already being resolved:
                        # one iteration per BFS step (self-loop template).
                        self.widened.add("stitchself:%s" % sid)
                        return [(sid, tuple(conds), tuple(effects), ((),))]
                    sub = self._segment_exits(sid, lbl, seen)
                    return self._prepend(sid, conds, effects, ((),), sub)
                self.widened.add("stitchmiss:%s.%s" % (sid, stitch))
                return self._all_sect_templates(sid, conds, effects)
            if sect in self.knots:
                return [(sect, tuple(conds), tuple(effects), ((),))]
            return [(None, tuple(conds), tuple(effects), ((),))]
        if re.match(r"^combat\w*$", name):
            route = self.parsed[sid]["route"]
            targets = [t for t in route.values() if t in self.knots]
            if targets:
                return [(t, tuple(conds), tuple(effects), ((),))
                        for t in dict.fromkeys(targets)]
            self.widened.add("combatfb:%s" % sid)
            return self._all_sect_templates(sid, conds, effects)
        if name in self.parsed[sid]["label_to_seg"]:
            lbl = self.parsed[sid]["label_to_seg"][name]
            if lbl in seen:
                self.widened.add("stitchself:%s" % sid)
                return [(sid, tuple(conds), tuple(effects), ((),))]
            sub = self._segment_exits(sid, lbl, seen)
            return self._prepend(sid, conds, effects, ((),), sub)
        # Tunnel / function knot.
        if name in self.defs:
            args = split_args(args_str) if args_str is not None else []
            base, groups = self.tunnel_groups(name, args)
            alts = tuple(tuple(g) for g in groups) + ((),)
            _params, body = self.defs[name]
            body_tokens = []
            for _i, t in body:
                body_tokens.extend(divert_tokens(t))
            sect_toks = []
            for tok in body_tokens:
                nm, _a = parse_token(tok)
                if SECT_TOKEN_RE.match(nm) and not nm.endswith("."):
                    sect_toks.append(tok)
                elif nm in ("game_over", "END"):
                    sect_toks.append(tok)
            eff2 = tuple(effects) + tuple(base)
            if sect_toks:
                out = []
                for tok in dict.fromkeys(sect_toks):
                    out.extend(self._resolve_target(
                        sid, tok, conds, eff2, [], seg_idx, seen))
                # Tunnel alternatives apply on top of base effects.
                return [(t, c, e, alts) for (t, c, e, _a) in out]
            sub = self._continuation(sid, conds, eff2, cont, seg_idx, seen, alts)
            return sub
        # Unknown divert target: censused, transparent continuation.
        self.unknown_eff.add("divert:%s" % name)
        self.widened.add("divert:%s" % name)
        return self._continuation(sid, conds, effects, cont, seg_idx, seen, ((),))

    def _continuation(self, sid, conds, effects, cont, seg_idx, seen, alts):
        cont = [t for t in cont if t != ""]
        if cont:
            out = []
            for ti, tok in enumerate(cont):
                sub = self._resolve_target(
                    sid, tok, (), (), cont[ti + 1:], seg_idx, seen)
                out.extend((t, tuple(conds) + c, tuple(effects) + e, alts)
                           for (t, c, e, _a) in sub)
            return out
        parsed = self.parsed[sid]
        if seg_idx + 1 < len(parsed["segments"]):
            sub = self._segment_exits(sid, seg_idx + 1, seen)
            return [(t, tuple(conds) + c, tuple(effects) + e, alts)
                    for (t, c, e, _a) in sub]
        self.widened.add("tunnelcont:%s" % sid)
        return self._all_sect_templates(sid, conds, effects, alts)

    def _build_counter_buckets(self):
        """Predicate-abstraction intervals per counter.

        Cells are the intervals between comparison thresholds read from
        expanded template conditions, so every evaluated comparison is
        constant on a cell (unknown only across a cell boundary the
        comparison itself straddles -- by construction none do for
        threshold comparisons; ==/!= against a cell interior still
        evaluates three-valued).  Effects shift intervals and branch
        over every cell the shifted interval overlaps: a sound
        widening (may-reach), never a kill.  Counters stay exact-sized
        in the state tuple as (lo, hi) cell intervals."""
        thresholds = {name: set() for name in self.counters}

        def visit(node):
            if not isinstance(node, tuple) or not node:
                return
            if node[0] == "var" and node[1] in thresholds:
                thresholds[node[1]].add(0)
                return
            if node[0] == "cmp":
                _k, _op, last, rast = node
                for side, other in ((last, rast), (rast, last)):
                    if other[0] == "num":
                        for name in self.counters:
                            if self._ast_contains(side, {name}):
                                thresholds[name].add(other[1])
            for x in node:
                if isinstance(x, tuple):
                    visit(x)

        for tmpls in self.templates.values():
            for (_t, conds, _e, _a) in tmpls:
                for ctext in conds:
                    ast = parse_cond_ast(ctext, self.cond_cache)
                    if ast is not None:
                        visit(self._expand_ast(ast))
        self.counter_buckets = []
        for name in self.counters:
            cap = self.counter_caps[self.counter_idx[name]]
            pts = {0, cap + 1}
            for t in thresholds[name]:
                pts.add(max(0, min(cap + 1, t)))
                pts.add(max(0, min(cap + 1, t + 1)))
            ordered = sorted(pts)
            cells = []
            for i in range(len(ordered) - 1):
                lo, hi = ordered[i], ordered[i + 1] - 1
                if lo <= hi and hi >= 0 and lo <= cap:
                    cells.append((max(0, lo), min(cap, hi)))
            self.counter_buckets.append(cells)
        self.init_counters = tuple(
            self._bucket_of(self.counter_idx[name], val)
            for name, val in zip(self.counters, self.init_counter_points))
        self.init_state_variants = [
            (im, fm, tuple(self._bucket_of(self.counter_idx[name], val)
                           for name, val in zip(self.counters, ct)))
            for (im, fm, ct) in self.init_state_variant_points]

    def _bucket_of(self, cidx, val):
        cap = self.counter_caps[cidx]
        v = max(0, min(cap, val))
        for cell in self.counter_buckets[cidx]:
            if cell[0] <= v <= cell[1]:
                return cell
        return self.counter_buckets[cidx][-1]

    def _shift_cells(self, cidx, cell, delta):
        """Cells overlapping clamp(cell + delta): existential successors."""
        cache = getattr(self, "_shift_cache", None)
        if cache is None:
            cache = self._shift_cache = {}
        key = (cidx, cell, delta)
        hit = cache.get(key)
        if hit is not None:
            return hit
        cap = self.counter_caps[cidx]
        lo = max(0, min(cap, cell[0] + delta))
        hi = max(0, min(cap, cell[1] + delta))
        if lo > hi:
            lo, hi = hi, lo
        hit = [c for c in self.counter_buckets[cidx]
               if c[1] >= lo and c[0] <= hi]
        cache[key] = hit
        return hit

    # ---------- condition evaluation ----------
    # eval returns (known: bool, value)
    def _tri_val(self, known, val):
        if not known:
            return (False, None)
        if isinstance(val, tuple) and val and val[0] == "iv":
            lo, hi = val[1], val[2]
            if lo == hi:
                return (True, lo != 0)
            if lo > 0:
                return (True, True)
            return (False, None)
        return (True, bool(val))

    def _range_val(self, val):
        if isinstance(val, tuple) and val and val[0] == "iv":
            return (val[1], val[2])
        if isinstance(val, bool):
            return (int(val), int(val))
        if isinstance(val, int):
            return (val, val)
        return None

    def eval_ast(self, ast, state, preset, depth=0):
        nobles, items, flags, counters = state
        kind = ast[0]
        if kind == "num":
            return True, ast[1]
        if kind == "str":
            return True, ast[1]
        if kind == "var":
            name = ast[1]
            if name in self.nobles_vars:
                if self.nobles_bucketed and isinstance(nobles, tuple):
                    return True, ("iv", nobles[0], nobles[1])
                return True, nobles
            if name in self.flag_idx:
                return True, 1 if (flags >> self.flag_idx[name]) & 1 else 0
            if name in self.counter_idx:
                cell = counters[self.counter_idx[name]]
                if isinstance(cell, tuple):
                    return True, ("iv", cell[0], cell[1])
                return True, cell
            if name in self.ambiguous_flags:
                self.unknown_cond.add("flagambig:%s" % name)
                return False, None
            if name in self.temps:
                self.unknown_cond.add("temp:%s" % name)
                return False, None
            if name in LIST_VARS or name.startswith("gs_") or "rnt" in name \
                    or re.fullmatch(r"roll\d*", name):
                self.unknown_cond.add("var:%s" % name)
                return False, None
            self.unknown_cond.add("var:%s" % name)
            return False, None
        if kind == "item":
            _k, cat, tok = ast
            if cat == "weapons":
                self.unknown_cond.add("weapons:%s" % tok)
                return False, None
            key = "%s:%s" % (cat, tok)
            if key in self.unknown_creation_items:
                self.unknown_cond.add("item:%s" % key)
                return False, None
            if key in self.item_idx:
                return True, bool((items >> self.item_idx[key]) & 1)
            self.unknown_cond.add("item:%s" % key)
            return False, None
        if kind == "listhas":
            _k, lst, tok = ast
            if lst in ("disciplines", "magicks"):
                # A Higher token can never satisfy a Lesser LIST check.
                return True, (tok in preset and tok in _common.MAGICKS)
            if lst == "higher_magicks":
                if tok in _common.HIGHER_MAGICKS:
                    return True, tok in preset
                return True, False
            if lst == "magnakai" or lst.endswith("_disciplines"):
                if tok in _common.MAGICKS:
                    return True, tok in preset
                self.unknown_cond.add("disc:%s:%s" % (lst, tok))
                return False, None
            self.unknown_cond.add("listhas:%s:%s" % (lst, tok))
            return False, None
        if kind == "call":
            return self._eval_call(ast, state, preset, depth)
        if kind == "not":
            known, val = self.eval_ast(ast[1], state, preset, depth)
            tk, tv = self._tri_val(known, val)
            return (True, not tv) if tk else (False, None)
        if kind == "and":
            k1, v1 = self.eval_ast(ast[1], state, preset, depth)
            k1, v1 = self._tri_val(k1, v1)
            if k1 and not v1:
                return True, False
            k2, v2 = self.eval_ast(ast[2], state, preset, depth)
            k2, v2 = self._tri_val(k2, v2)
            if k2 and not v2:
                return True, False
            if k1 and k2:
                return True, bool(v1) and bool(v2)
            return False, None
        if kind == "or":
            k1, v1 = self.eval_ast(ast[1], state, preset, depth)
            k1, v1 = self._tri_val(k1, v1)
            if k1 and v1:
                return True, True
            k2, v2 = self.eval_ast(ast[2], state, preset, depth)
            k2, v2 = self._tri_val(k2, v2)
            if k2 and v2:
                return True, True
            if k1 and k2:
                return True, False
            return False, None
        if kind == "cmp":
            _k, op, last, rast = ast
            k1, v1 = self.eval_ast(last, state, preset, depth)
            k2, v2 = self.eval_ast(rast, state, preset, depth)
            if not (k1 and k2):
                return False, None
            ra, rb = self._range_val(v1), self._range_val(v2)
            if ra is not None and rb is not None and \
                    ((isinstance(v1, tuple) and v1 and v1[0] == "iv")
                     or (isinstance(v2, tuple) and v2 and v2[0] == "iv")):
                alo, ahi = ra
                blo, bhi = rb
                if op == "==":
                    if alo == ahi == blo == bhi:
                        return True, True
                    if ahi < blo or bhi < alo:
                        return True, False
                    return False, None
                if op == "!=":
                    if ahi < blo or bhi < alo:
                        return True, True
                    if alo == ahi == blo == bhi:
                        return True, False
                    return False, None
                if op == "<":
                    if ahi < blo:
                        return True, True
                    if alo >= bhi:
                        return True, False
                    return False, None
                if op == "<=":
                    if ahi <= blo:
                        return True, True
                    if alo > bhi:
                        return True, False
                    return False, None
                if op == ">":
                    if alo > bhi:
                        return True, True
                    if ahi <= blo:
                        return True, False
                    return False, None
                if op == ">=":
                    if alo >= bhi:
                        return True, True
                    if ahi < blo:
                        return True, False
                    return False, None
                return False, None
            try:
                if op == "==":
                    return True, v1 == v2
                if op == "!=":
                    return True, v1 != v2
                if isinstance(v1, str) or isinstance(v2, str):
                    return False, None
                if op == ">=":
                    return True, v1 >= v2
                if op == "<=":
                    return True, v1 <= v2
                if op == ">":
                    return True, v1 > v2
                if op == "<":
                    return True, v1 < v2
            except TypeError:
                return False, None
            return False, None
        if kind == "bin":
            _k, op, last, rast = ast
            k1, v1 = self.eval_ast(last, state, preset, depth)
            k2, v2 = self.eval_ast(rast, state, preset, depth)
            ra, rb = self._range_val(v1), self._range_val(v2)
            if k1 and k2 and ra is not None and rb is not None and \
                    ((isinstance(v1, tuple) and v1 and v1[0] == "iv")
                     or (isinstance(v2, tuple) and v2 and v2[0] == "iv")):
                alo, ahi = ra
                blo, bhi = rb
                if op == "+":
                    return True, ("iv", alo + blo, ahi + bhi)
                if op == "-":
                    return True, ("iv", alo - bhi, ahi - blo)
                if op == "*":
                    prods = [alo * blo, alo * bhi, ahi * blo, ahi * bhi]
                    return True, ("iv", min(prods), max(prods))
                return False, None
            if not (k1 and k2 and isinstance(v1, (int, bool))
                    and isinstance(v2, (int, bool))):
                return False, None
            if op == "+":
                return True, int(v1) + int(v2)
            if op == "-":
                return True, int(v1) - int(v2)
            if op == "*":
                return True, int(v1) * int(v2)
            return False, None
        return False, None

    def _arg_token(self, arg_ast):
        if arg_ast[0] == "var":
            return arg_ast[1]
        if arg_ast[0] == "num":
            return str(arg_ast[1])
        if arg_ast[0] == "str":
            return '"%s"' % arg_ast[1]
        return None

    def _eval_call(self, ast, state, preset, depth):
        _k, name, args = ast
        if name == "LIST_COUNT" and len(args) == 1 and args[0][0] == "var":
            lst = args[0][1]
            if lst == "magicks":
                return True, sum(1 for _t in preset if _t in _common.MAGICKS)
            if lst == "higher_magicks":
                return True, sum(1 for _t in preset if _t in _common.HIGHER_MAGICKS)
            if lst in ("disciplines", "magnakai"):
                return True, len(preset)
            self.unknown_cond.add("LIST_COUNT:%s" % lst)
            return False, None
        if name == "pack_used":
            self.unknown_cond.add("pack_used")
            return False, None
        if name in ("has_magic", "has_higher_magic") or name.endswith("_has_magic") or name.endswith("_has_higher_magic"):
            tok = self._arg_token(args[0]) if args else None
            _higher_call = "higher" in name
            if tok and tok in _common.HIGHER_MAGICKS:
                return True, (tok in preset) if _higher_call else False
            if tok and tok in _common.MAGICKS:
                return True, False if _higher_call else (tok in preset)
            self.unknown_cond.add("disc:%s:%s" % (name, tok))
            return False, None
        if depth < 2 and name in self.defs:
            val = self._eval_unfolded(name, args, state, preset, depth)
            if val is not None:
                return val
        self.unknown_cond.add("call:%s" % name)
        return False, None

    def _unfold_pattern(self, name, arg_tokens):
        """Cached [(cond_ast|None, value_ast)] return pattern, or None."""
        key = (name, tuple(arg_tokens))
        if key in self._unfold_cache:
            return self._unfold_cache[key]
        result = self._build_unfold_pattern(name, arg_tokens)
        self._unfold_cache[key] = result
        return result

    def _build_unfold_pattern(self, name, arg_tokens):
        params, body = self.defs[name]
        lines = []
        for ind, text in body:
            lines.append((ind, self._subst_params(text.strip(), params, arg_tokens)))
        returns = []
        ok_pattern = True
        i = 0
        saw_return = False
        while i < len(lines):
            ind, s = lines[i]
            if not s:
                i += 1
                continue
            m = OPENER_RE.match(s) or re.match(r"^\{([^{}]+)\}\s*:\s*$", s)
            if m:
                cond_text = m.group(1) or m.group(2)
                j = i + 1
                found = None
                while j < len(lines):
                    ind2, s2 = lines[j]
                    if s2 and ind2 <= ind and s2 != "}":
                        break
                    rm = re.match(r"^~\s*return\s+(.+)$", s2)
                    if rm:
                        found = rm.group(1).strip()
                        break
                    j += 1
                if found is None:
                    ok_pattern = False
                    break
                returns.append((cond_text, found))
                saw_return = True
                i = j + 1
                continue
            rm = re.match(r"^~\s*return\s+(.+)$", s)
            if rm:
                returns.append((None, rm.group(1).strip()))
                saw_return = True
                i += 1
                continue
            if s.startswith("~") and ("return" not in s):
                i += 1
                continue
            if s == "}":
                i += 1
                continue
            ok_pattern = False
            break
        if not ok_pattern or not saw_return:
            return None
        pattern = []
        for cond_text, val_text in returns:
            if cond_text is not None:
                cast = parse_cond_ast(cond_text, self.cond_cache)
                if cast is None:
                    return None
            else:
                cast = None
            vast = parse_cond_ast(val_text, self.cond_cache)
            if vast is None:
                iv = parse_int_token(val_text)
                if iv is None:
                    return None
                vast = ("num", iv)
            pattern.append((cast, vast))
        return pattern

    def _eval_unfolded(self, name, args, state, preset, depth):
        arg_tokens = [self._arg_token(a) for a in args]
        if any(t is None for t in arg_tokens):
            return None
        pattern = self._unfold_pattern(name, arg_tokens)
        if pattern is None:
            return None
        # Evaluate in order; unknown condition before a known-true return
        # makes the result unknown (the earlier return may fire).
        for cast, vast in pattern:
            if cast is not None:
                known, cval = self.eval_ast(cast, state, preset, depth + 1)
                if not known:
                    return (False, None)
                if not cval:
                    continue
            return self.eval_ast(vast, state, preset, depth + 1)
        return (False, None)

    def _func_varset(self, name, depth=0):
        """Vars a function body reads (2 levels), for monotonicity scans."""
        if depth == 0 and name in self._func_var_cache:
            return self._func_var_cache[name]
        if name not in self.defs or depth > 2:
            return set()
        _params, body = self.defs[name]
        text = "\n".join(t for _i, t in body)
        out = set()
        for v in re.findall(r"[A-Za-z_]\w*", text):
            if v not in KEYWORDS:
                out.add(v)
        if depth < 2:
            for fn in re.findall(r"\b([A-Za-z_]\w*)\s*\(", text):
                if fn != name and fn in self.defs:
                    out |= self._func_varset(fn, depth + 1)
        if depth == 0:
            self._func_var_cache[name] = out
        return out

    def cond_unknown(self, cond_text, state, preset):
        """True/False/None (None = unknown, traversable)."""
        ast = parse_cond_ast(cond_text, self.cond_cache)
        if ast is None:
            # Deterministic bucket (review round 2): the old
            # "%s" % abs(hash(...)) % 9999 chained formatting raised
            # TypeError, and hash() is PYTHONHASHSEED-dependent.
            self.unknown_cond.add(
                "condparse:%d" % (zlib.crc32(cond_text.encode("utf-8", "ignore")) % 9999))
            return None
        known, val = self.eval_ast(ast, state, preset, 0)
        if not known:
            return None
        return bool(val)

    # ---------- effects ----------
    def _clamp_nobles(self, nobles):
        return max(0, min(self.nobles_cap, nobles))

    def _nobles_widen(self, states):
        out = set()
        if self.nobles_bucketed:
            rep_cells = {self._nobles_bucket_of(r) for r in self.nobles_reps}
            for (nobles, items, flags, counters) in states:
                cur = nobles if isinstance(nobles, tuple) \
                    else self._nobles_bucket_of(nobles)
                for c in rep_cells | {cur}:
                    out.add((c, items, flags, counters))
            return out
        reps = set(self.nobles_reps)
        for (nobles, items, flags, counters) in states:
            for r in reps | {nobles}:
                out.add((r, items, flags, counters))
        return out

    def _counter_widen(self, states, cidx):
        out = set()
        cells = self.counter_buckets[cidx]
        for (nobles, items, flags, counters) in states:
            cur = counters[cidx]
            if not isinstance(cur, tuple):
                cur = self._bucket_of(cidx, cur)
            for r in {cells[0], cells[-1], cur}:
                lst = list(counters)
                lst[cidx] = r
                out.add((nobles, items, flags, tuple(lst)))
        return out

    def _cap_states(self, states):
        if len(states) <= STATE_BRANCH_CAP:
            return states
        lst = sorted(states)
        step = max(1, len(lst) // STATE_BRANCH_CAP)
        kept = set(lst[::step][:STATE_BRANCH_CAP])
        kept.add(lst[0])
        kept.add(lst[-1])
        return kept

    def apply_seq(self, effects, states, sid, depth=0):
        # Memoize singleton applications: the same (effects, state)
        # recurs across presets (effects are preset-independent) and
        # around loops.  Census side effects fire on first computation.
        cache = getattr(self, "_apply_cache", None)
        if cache is None:
            cache = self._apply_cache = {}
        single = None
        key = None
        if len(states) == 1:
            single = next(iter(states))
            key = (tuple(effects), single, sid, depth)
            hit = cache.get(key)
            if hit is not None:
                return set(hit)
        for (text, conditional) in effects:
            if conditional:
                nxt = self.apply_one(text, states, sid, depth) | set(states)
            else:
                nxt = self.apply_one(text, states, sid, depth)
            states = self._cap_states(set(nxt))
            if not states:
                break
        if single is not None:
            if len(cache) > 300000:
                cache.clear()
            cache[key] = frozenset(states)
        return states

    def _effect_parse(self, s):
        cache = getattr(self, "_effect_parse_cache", None)
        if cache is None:
            cache = self._effect_parse_cache = {}
        hit = cache.get(s, False)
        if hit is not False:
            return hit
        if s.startswith(("temp ", "temp\t")):
            parsed = ("temp",)
        else:
            am = ASSIGN_RE.match(s)
            if am:
                parsed = ("assign", am.group(1), am.group(2),
                          am.group(3).strip())
            else:
                cm = CALL_RE.match(s)
                if cm:
                    parsed = ("call", cm.group(1),
                              tuple(split_args(cm.group(2))))
                elif IDENT_RE.match(s):
                    # Bare tunnel/function name (Ink allows omitting ()
                    # for zero-arg calls, e.g. `-> b7_offer_wine ->`
                    # composed as a `~ b7_offer_wine` pseudo-effect).
                    parsed = ("call", s, ())
                else:
                    parsed = ("other",)
        cache[s] = parsed
        return parsed

    def apply_one(self, text, states, sid, depth):
        if not states:
            return set()
        s = text.strip()
        if s.startswith("~"):
            s = s[1:].strip()
        parsed = self._effect_parse(s)
        if parsed[0] == "assign":
            return self._apply_assign(parsed[1], parsed[2], parsed[3],
                                      states, sid)
        if parsed[0] == "call":
            return self._apply_call(parsed[1], list(parsed[2]),
                                    states, sid, depth)
        return set(states)

    def _is_nobles_var(self, var):
        return (var in self.nobles_vars or var in ("nobles", "lune")
                or bool(re.fullmatch(r"b\d+_(?:lune|nobles)", var))
                or var.endswith(("_lune", "_nobles", "_gc")))

    def _self_delta_re(self, var):
        cache = getattr(self, "_delta_re_cache", None)
        if cache is None:
            cache = self._delta_re_cache = {}
        pat = cache.get(var)
        if pat is None:
            pat = cache[var] = re.compile(r"^%s\s*([+\-])\s*(.+)$" % re.escape(var))
        return pat

    def _apply_assign(self, var, op, rhs, states, sid):
        if var not in self.counter_idx and (
                var.startswith("gs_") or "rnt" in var
                or re.fullmatch(r"roll\d*", var)):
            return set(states)          # END/CS/RNG excluded phase 1
        if "roll_rnt()" in rhs:
            return set(states)          # fresh roll into untracked var
        if var in ITEM_LIST_VARS:
            return self._apply_list_assign(var, op, rhs, states)
        if self._is_nobles_var(var):
            return self._apply_nobles_assign(var, op, rhs, states, sid)
        if var in self.counter_idx:
            cidx = self.counter_idx[var]

            def cell_of(st):
                cur = st[3][cidx]
                return cur if isinstance(cur, tuple) else self._bucket_of(cidx, cur)

            def shifted(states_in, delta):
                out = set()
                for st in states_in:
                    for cell in self._shift_cells(cidx, cell_of(st), delta):
                        lst = list(st[3])
                        lst[cidx] = cell
                        out.add((st[0], st[1], st[2], tuple(lst)))
                return out

            def set_cell(states_in, cell):
                out = set()
                for st in states_in:
                    lst = list(st[3])
                    lst[cidx] = cell
                    out.add((st[0], st[1], st[2], tuple(lst)))
                return out

            dm = self._self_delta_re(var).match(rhs)
            if op == "=" and dm:
                delta = parse_int_token(dm.group(2))
                if delta is not None:
                    d = delta if dm.group(1) == "+" else -delta
                    return shifted(states, d)
                self.unknown_eff.add("assign:%s" % var)
                self.widened.add("assign:%s" % var)
                return self._counter_widen(states, cidx)
            iv = parse_int_token(rhs)
            if iv is not None:
                if op == "+=":
                    return shifted(states, iv)
                if op == "-=":
                    return shifted(states, -iv)
                return set_cell(states, self._bucket_of(cidx, iv))
            if op in ("+=", "-="):
                delta = parse_int_token(rhs)
                if delta is not None:
                    d = delta if op == "+=" else -delta
                    return shifted(states, d)
            self.unknown_eff.add("assign:%s" % var)
            self.widened.add("assign:%s" % var)
            return self._counter_widen(states, cidx)
        if var in self.flag_idx:
            fidx = self.flag_idx[var]
            iv = parse_int_token(rhs)
            if iv in (0, 1) and op == "=":
                out = set()
                for (g, it, fl, ct) in states:
                    nfl = (fl | (1 << fidx)) if iv else (fl & ~(1 << fidx))
                    out.add((g, it, nfl, ct))
                return out
            if iv == 1 and op == "+=":
                return {(g, it, fl | (1 << fidx), ct) for (g, it, fl, ct) in states}
            self.unknown_eff.add("assign:%s" % var)
            self.widened.add("assign:%s" % var)
            out = set()
            for (g, it, fl, ct) in states:
                out.add((g, it, fl & ~(1 << fidx), ct))
                out.add((g, it, fl | (1 << fidx), ct))
            return out
        self.unknown_eff.add("assign:%s" % var)
        return set(states)

    def _apply_nobles_bucketed(self, var, op, rhs, states):
        def shifted(delta):
            out = set()
            for (g, it, fl, ct) in states:
                cell = g if isinstance(g, tuple) else self._nobles_bucket_of(g)
                for nc in self._nobles_shift_cells(cell, delta):
                    out.add((nc, it, fl, ct))
            return out

        if op in ("+=", "-="):
            delta = parse_int_token(rhs)
            if delta is not None:
                return shifted(delta if op == "+=" else -delta)
            self.unknown_eff.add("noblesassign:%s" % var)
            self.widened.add("noblesassign:%s" % var)
            return self._nobles_widen(states)
        dm = self._self_delta_re(var).match(rhs)
        if dm:
            delta = parse_int_token(dm.group(2))
            if delta is not None:
                return shifted(delta if dm.group(1) == "+" else -delta)
            self.unknown_eff.add("noblesassign:%s" % var)
            self.widened.add("noblesassign:%s" % var)
            return self._nobles_widen(states)
        iv = parse_int_token(rhs)
        if iv is not None:
            cell = self._nobles_bucket_of(iv)
            return {(cell, it, fl, ct) for (g, it, fl, ct) in states}
        self.unknown_eff.add("noblesassign:%s" % var)
        self.widened.add("noblesassign:%s" % var)
        return self._nobles_widen(states)

    def _apply_nobles_assign(self, var, op, rhs, states, sid):
        cap = self.nobles_cap
        if self.nobles_bucketed:
            return self._apply_nobles_bucketed(var, op, rhs, states)
        if op in ("+=", "-="):
            delta = parse_int_token(rhs)
            if delta is not None:
                d = delta if op == "+=" else -delta
                return {(0 if g + d < 0 else cap if g + d > cap else g + d, it, fl, ct)
                        for (g, it, fl, ct) in states}
            self.unknown_eff.add("noblesassign:%s" % var)
            self.widened.add("noblesassign:%s" % var)
            return self._nobles_widen(states)
        dm = self._self_delta_re(var).match(rhs)
        if dm:
            delta = parse_int_token(dm.group(2))
            if delta is not None:
                d = delta if dm.group(1) == "+" else -delta
                return {(0 if g + d < 0 else cap if g + d > cap else g + d, it, fl, ct)
                        for (g, it, fl, ct) in states}
            self.unknown_eff.add("noblesassign:%s" % var)
            self.widened.add("noblesassign:%s" % var)
            return self._nobles_widen(states)
        iv = parse_int_token(rhs)
        if iv is not None:
            return {(0 if iv < 0 else cap if iv > cap else iv, it, fl, ct)
                    for (g, it, fl, ct) in states}
        self.unknown_eff.add("noblesassign:%s" % var)
        self.widened.add("noblesassign:%s" % var)
        return self._nobles_widen(states)

    def _apply_list_assign(self, var, op, rhs, states):
        cat = var
        toks = re.findall(r"[A-Za-z_]\w*", rhs)
        if cat == "weapons":
            return set(states)          # weapons untracked phase 1
        out = set()
        for (g, it, fl, ct) in states:
            nit = it
            for tok in toks:
                key = "%s:%s" % (cat, tok)
                if key not in self.item_idx:
                    continue
                bit = 1 << self.item_idx[key]
                if op == "-=":
                    nit &= ~bit
                elif op == "+=":
                    nit |= bit
                elif op == "=":
                    nit |= bit
            out.add((g, nit, fl, ct))
        return out

    def _apply_call(self, fname, args, states, sid, depth):
        arg0 = args[0] if args else ""
        iv = parse_int_token(arg0) if args else None
        # Nobles-like literal calls.
        if _is_nobles_call(fname):
            if self.nobles_bucketed:
                if iv is not None and len(args) == 1:
                    d = -abs(iv) if ("pay" in fname or "spend" in fname
                                     or "cost" in fname) else iv
                    out = set()
                    for (g, it, fl, ct) in states:
                        cell = g if isinstance(g, tuple) \
                            else self._nobles_bucket_of(g)
                        for nc in self._nobles_shift_cells(cell, d):
                            out.add((nc, it, fl, ct))
                    return out
                self.unknown_eff.add("noblescall:%s" % fname)
                self.widened.add("noblescall:%s" % fname)
                return self._nobles_widen(states)
            if iv is not None and len(args) == 1:
                cap = self.nobles_cap
                out = set()
                for (g, it, fl, ct) in states:
                    if "pay" in fname or "spend" in fname or "cost" in fname:
                        ng = g - abs(iv)
                    else:
                        ng = g + iv
                    out.add(((0 if ng < 0 else cap if ng > cap else ng), it, fl, ct))
                return out
            self.unknown_eff.add("noblescall:%s" % fname)
            self.widened.add("noblescall:%s" % fname)
            return self._nobles_widen(states)
        if fname == "spend_willpower" and iv is not None and len(args) == 1:
            # Grey Star: deduct WILLPOWER (may go negative; modelled
            # counter shifts down, floored cells still satisfy <=0).
            widx = self.counter_idx.get("gs_willpower")
            if widx is None:
                return set(states)
            out = set()
            for (g, it, fl, ct) in states:
                cell = ct[widx]
                if not isinstance(cell, tuple):
                    cell = self._bucket_of(widx, cell)
                for nc in self._shift_cells(widx, cell, -abs(iv)):
                    lst = list(ct)
                    lst[widx] = nc
                    out.add((g, it, fl, tuple(lst)))
            return out
        if fname == "require_meal" or fname.endswith("_require_meal"):
            out = set(states)   # meal-1 / starve branches (starve keeps counters; END excluded)
            meals_idx = self.counter_idx.get("meals")
            laum_idx = self.counter_idx.get("meal")
            starved = False
            for (g, it, fl, ct) in states:
                if meals_idx is not None:
                    cell = ct[meals_idx]
                    if not isinstance(cell, tuple):
                        cell = self._bucket_of(meals_idx, cell)
                    if cell[1] > 0:
                        for nc in self._shift_cells(meals_idx, cell, -1):
                            lst = list(ct)
                            lst[meals_idx] = nc
                            out.add((g, it, fl, tuple(lst)))
                    if cell[0] == 0:
                        starved = True
                if laum_idx is not None:
                    lcell = ct[laum_idx]
                    if not isinstance(lcell, tuple):
                        lcell = self._bucket_of(laum_idx, lcell)
                    if lcell[1] > 0:
                        for nc in self._shift_cells(laum_idx, lcell, -1):
                            lst = list(ct)
                            lst[laum_idx] = nc
                            out.add((g, it, fl, tuple(lst)))
            if starved or meals_idx is None:
                self.starve_sites.add(sid)
            # Grey Star starve branch costs 3 ENDURANCE: branch the
            # modelled gs_end counter down where it is tracked.
            eidx = self.counter_idx.get("gs_end")
            if starved and eidx is not None:
                shifted = set()
                for (g, it, fl, ct) in out:
                    cell = ct[eidx]
                    if not isinstance(cell, tuple):
                        cell = self._bucket_of(eidx, cell)
                    for nc in self._shift_cells(eidx, cell, -3):
                        lst = list(ct)
                        lst[eidx] = nc
                        shifted.add((g, it, fl, tuple(lst)))
                out = out | shifted
                self.widened.add("require_meal:end")
            return self._cap_states(out)
        if "use_arrow" in fname:
            cidx = None
            for name, idx in self.counter_idx.items():
                if name.endswith("_arrows") or name == "arrows":
                    cidx = idx
                    break
            if cidx is None:
                return set(states)
            out = set()
            for (g, it, fl, ct) in states:
                cell = ct[cidx]
                if not isinstance(cell, tuple):
                    cell = self._bucket_of(cidx, cell)
                for nc in self._shift_cells(cidx, cell, -1):
                    lst = list(ct)
                    lst[cidx] = nc
                    out.add((g, it, fl, tuple(lst)))
            return out
        if "remove_one_pack" in fname or fname == "remove_one_backpack_item_or_meal" \
                or "remove_one_backpack" in fname:
            out = set(states)
            for (g, it, fl, ct) in states:
                cleared = False
                for key, idx in self.item_idx.items():
                    if key.startswith("pack:") and (it >> idx) & 1:
                        out.add((g, it & ~(1 << idx), fl, ct))
                        cleared = True
                if "or_meal" in fname:
                    mi = self.counter_idx.get("meals")
                    if mi is not None:
                        mcell = ct[mi]
                        if not isinstance(mcell, tuple):
                            mcell = self._bucket_of(mi, mcell)
                        if mcell[1] > 0:
                            for nc in self._shift_cells(mi, mcell, -1):
                                lst = list(ct)
                                lst[mi] = nc
                                out.add((g, it, fl, tuple(lst)))
                            cleared = True
                if not cleared:
                    out.add((g, it, fl, ct))
            self.widened.add("removeone:%s" % fname)
            return self._cap_states(out)
        if "lose_one" in fname:
            out = set(states)
            for (g, it, fl, ct) in states:
                for idx in range(len(self.rel_items)):
                    if (it >> idx) & 1:
                        out.add((g, it & ~(1 << idx), fl, ct))
            self.widened.add("loseone:%s" % fname)
            return self._cap_states(out)
        if fname in ("add_pack", "add_special"):
            cat = "pack" if fname == "add_pack" else "special"
            if IDENT_RE.match(arg0.strip()):
                key = "%s:%s" % (cat, arg0.strip())
                if key in self.item_idx:
                    bit = 1 << self.item_idx[key]
                    return {(g, it | bit, fl, ct) for (g, it, fl, ct) in states}
                return set(states)
            self.unknown_eff.add("call:%s" % fname)
            self.widened.add("call:%s" % fname)
            return set(states)
        if fname in ("add_weapon", "drop_weapon"):
            return set(states)          # weapons untracked phase 1
        meals_map = {"add_meals": "meals", "add_meals_partial": "meals",
                     "add_meal": "meal",
                     "add_meal_potion": "meal_potion",
                     "add_healing_potion": "healing_potion",
                     "add_red_meal": "red_meal"}
        if fname in meals_map:
            cname = meals_map[fname]
            out = set(states)
            if fname == "add_meal_potion":
                key = "pack:MealPotion"
                if key in self.item_idx:
                    bit = 1 << self.item_idx[key]
                    out = {(g, it | bit, fl, ct) for (g, it, fl, ct) in states}
            if fname == "add_healing_potion":
                key = "pack:HealingPotion"
                if key in self.item_idx:
                    bit = 1 << self.item_idx[key]
                    out = {(g, it | bit, fl, ct) for (g, it, fl, ct) in states}
            if cname in self.counter_idx:
                cidx = self.counter_idx[cname]
                if iv is not None:
                    res = set()
                    for (g, it, fl, ct) in out:
                        cell = ct[cidx]
                        if not isinstance(cell, tuple):
                            cell = self._bucket_of(cidx, cell)
                        for nc in self._shift_cells(cidx, cell, iv):
                            lst = list(ct)
                            lst[cidx] = nc
                            res.add((g, it, fl, tuple(lst)))
                    return res
                self.unknown_eff.add("call:%s" % fname)
                self.widened.add("call:%s" % fname)
                return self._counter_widen(out, cidx)
            return out
        if fname in IGNORE_CALLS:
            return set(states)
        # Whitelisted body resolution (tunnels and helpers), depth <= 2.
        if depth < 2 and fname in self.defs:
            base, groups = self.tunnel_groups(fname, args)
            mid = self.apply_seq(base, states, sid, depth + 1)
            out = set(mid)
            for grp in groups:
                out |= self.apply_seq(grp, mid, sid, depth + 1)
            if base or groups:
                return self._cap_states(out)
            return set(states)
        # Unknown effect: census; widen only where the name can touch
        # tracked state (state-neutral assumption is over-approximating).
        self.unknown_eff.add("call:%s" % fname)
        out = set(states)
        lname = fname.lower()
        if any(k in lname for k in ("nobles", "lune", "coin", "crowns")):
            out |= self._nobles_widen(states)
            self.widened.add("call:%s" % fname)
        elif any(k in lname for k in ("remove", "lose", "take", "give", "drop")):
            for (g, it, fl, ct) in states:
                for idx in range(len(self.rel_items)):
                    if (it >> idx) & 1:
                        out.add((g, it & ~(1 << idx), fl, ct))
            self.widened.add("call:%s" % fname)
        elif any(k in lname for k in ("pack", "special", "item", "meal",
                                       "meal", "gain", "buy", "sell")):
            out |= self._nobles_widen(states)
            self.widened.add("call:%s" % fname)
        return self._cap_states(out)

    # ---------- dominance (sound Pareto pruning) ----------
    # A state with higher nobles (or a higher counter) dominates a lower one
    # at the same (knot, items, flags, other counters) iff every evaluated
    # condition is monotone non-decreasing in that dimension and every
    # effect is monotone in it (literal +/-/set/widen-reps are; see
    # _apply_*).  Dimensions failing the scan stay exact.
    def _ast_contains(self, ast, names):
        if isinstance(ast, tuple):
            if len(ast) >= 2 and ast[0] == "var" and ast[1] in names:
                return True
            return any(self._ast_contains(x, names) for x in ast)
        if isinstance(ast, (list, set)):
            return any(self._ast_contains(x, names) for x in ast)
        return False

    def _sign(self, ast, varset, depth=0):
        kind = ast[0]
        if kind == "var":
            return 1 if ast[1] in varset else 0
        if kind in ("num", "str"):
            return 0
        if kind == "bin":
            _k, op, last, rast = ast
            sl = self._sign(last, varset, depth)
            sr = self._sign(rast, varset, depth)
            if sl is None or sr is None:
                return None
            if op == "*":
                if last[0] == "num" or rast[0] == "num":
                    c = last[1] if last[0] == "num" else rast[1]
                    s = sr if last[0] == "num" else sl
                    if c > 0:
                        return s
                    if c < 0:
                        return -s if s else 0
                    return 0
                return 0 if (sl == 0 and sr == 0) else None
            if op == "-":
                sr = -sr if sr else 0
            if sl == 0:
                return sr
            if sr == 0:
                return sl
            return sl if sl == sr else None
        cls = self._classify(ast, varset, depth)
        return {"inc": 1, "dec": -1, "const": 0}.get(cls)

    def _classify(self, ast, varset, depth=0):
        kind = ast[0]
        if kind in ("num", "str"):
            return "const"
        if kind == "var":
            return "inc" if ast[1] in varset else "const"
        if kind in ("item", "listhas"):
            return "bad" if ast[2] in varset else "const"
        if kind == "call":
            _k, name, args = ast
            # Remaining calls in an expanded AST are exactly those the
            # evaluator cannot unfold (depth/pattern/arg limits): they
            # are UNKNOWN atoms, traversable for every state, hence
            # constant wrt pass-set monotonicity.  Calls whose *args*
            # mention the variable (LIST_COUNT/has_magic style) stay bad.
            if self._ast_contains(ast, varset):
                return "bad"
            return "const"
        if kind == "not":
            c = self._classify(ast[1], varset, depth)
            return {"inc": "dec", "dec": "inc"}.get(c, c)
        if kind in ("and", "or"):
            def _const_bool(node):
                if node[0] == "num":
                    return node[1] != 0
                if node[0] == "str":
                    return bool(node[1])
                return None
            cb1, cb2 = _const_bool(ast[1]), _const_bool(ast[2])
            if kind == "and":
                if cb1 is False or cb2 is False:
                    return "const"
                if cb1 is True:
                    return self._classify(ast[2], varset, depth)
                if cb2 is True:
                    return self._classify(ast[1], varset, depth)
            else:
                if cb1 is True or cb2 is True:
                    return "const"
                if cb1 is False:
                    return self._classify(ast[2], varset, depth)
                if cb2 is False:
                    return self._classify(ast[1], varset, depth)
            c1 = self._classify(ast[1], varset, depth)
            c2 = self._classify(ast[2], varset, depth)
            if "bad" in (c1, c2):
                return "bad"
            if c1 == "const":
                return c2
            if c2 == "const":
                return c1
            return c1 if c1 == c2 else "bad"
        if kind == "bin":
            s = self._sign(ast, varset, depth)
            return {1: "inc", -1: "dec", 0: "const"}.get(s, "bad")
        if kind == "cmp":
            _k, op, last, rast = ast
            sl = self._sign(last, varset, depth)
            sr = self._sign(rast, varset, depth)
            if sl is None or sr is None:
                return "bad"
            if sl != 0 and sr != 0:
                return "bad"
            s = sl if sr == 0 else -sr
            if s == 0:
                return "const"
            if op in ("==", "!="):
                # Bool-valued side (and/or/not/cmp produce 0/1): ==1 keeps
                # direction, ==0 flips it; numeric equality stays bad.
                for side, other in ((last, rast), (rast, last)):
                    if side[0] in ("and", "or", "not", "cmp") \
                            and other[0] == "num" and other[1] in (0, 1):
                        cls = self._classify(side, varset, depth)
                        if cls not in ("inc", "dec"):
                            return cls
                        if other[1] == 0:
                            cls = {"inc": "dec", "dec": "inc"}[cls]
                        if op == "!=":
                            cls = {"inc": "dec", "dec": "inc"}[cls]
                        return cls
                return "bad"
            if op in (">=", ">"):
                return "inc" if s > 0 else "dec"
            if op in ("<=", "<"):
                return "inc" if s < 0 else "dec"
            return "bad"
        return "bad"

    def _expand_ast(self, ast, depth=0):
        kind = ast[0]
        if kind == "call":
            _k, name, args = ast
            if depth < 2 and name in self.defs:
                arg_tokens = [self._arg_token(a) for a in args]
                if all(t is not None for t in arg_tokens):
                    pattern = self._unfold_pattern(name, arg_tokens)
                    if pattern:
                        if len(pattern) == 1 and pattern[0][0] is None:
                            return self._expand_ast(pattern[0][1], depth + 1)
                        def _truthy(vast):
                            if vast[0] == "num":
                                return vast[1] != 0
                            if vast[0] == "str":
                                return bool(vast[1])
                            return None
                        if all(_truthy(v) is not None for _c, v in pattern):
                            expr = None
                            prev_conds = []
                            for cast, vast in pattern:
                                term_val = ("num", 1 if _truthy(vast) else 0)
                                if cast is not None:
                                    cast_x = self._expand_ast(cast, depth + 1)
                                    guard = cast_x
                                    for g in prev_conds:
                                        guard = ("and", ("not", g), guard)
                                    term = ("and", guard, term_val)
                                    prev_conds.append(cast_x)
                                else:
                                    guard = None
                                    for g in prev_conds:
                                        guard = ("not", g) if guard is None \
                                            else ("and", guard, ("not", g))
                                    term = term_val if guard is None \
                                        else ("and", guard, term_val)
                                expr = term if expr is None else ("or", expr, term)
                            return expr
            return ("call", name, tuple(self._expand_ast(a, depth + 1)
                                         if isinstance(a, tuple) else a
                                         for a in args))
        if kind in ("and", "or"):
            return (kind, self._expand_ast(ast[1], depth),
                    self._expand_ast(ast[2], depth))
        if kind == "not":
            return ("not", self._expand_ast(ast[1], depth))
        if kind in ("cmp", "bin"):
            return (kind, ast[1], self._expand_ast(ast[2], depth),
                    self._expand_ast(ast[3], depth))
        return ast

    def _compute_dominance(self):
        """(nobles_dominated, [dominated counter names]) over template conds."""
        asts = []
        for tmpls in self.templates.values():
            for (_t, conds, _e, _a) in tmpls:
                for ctext in conds:
                    ast = parse_cond_ast(ctext, self.cond_cache)
                    if ast is None:
                        self.nobles_dominated = False
                        self.dom_counters = []
                        return
                    asts.append(self._expand_ast(ast))
        nobleset = set(self.nobles_vars)
        self.nobles_dominated = all(
            self._classify(a, nobleset) in ("inc", "const") for a in asts)
        self.dom_counters = [
            name for name in self.counters
            if all(self._classify(a, {name}) in ("inc", "const") for a in asts)
            and all(lo == hi for lo, hi in
                    self.counter_buckets[self.counter_idx[name]])]
        # Non-dominated nobles: bucket by comparison thresholds (same
        # predicate abstraction as counters).  Dominated nobles stays
        # exact under the Pareto frontier.
        if self.nobles_dominated:
            self.nobles_bucketed = False
            self.nobles_buckets = None
            return
        thresholds = set()

        def visit(node):
            if not isinstance(node, tuple) or not node:
                return
            if node[0] == "var" and node[1] in nobleset:
                thresholds.add(0)
                return
            if node[0] == "cmp":
                _k, _op, last, rast = node
                for side, other in ((last, rast), (rast, last)):
                    if other[0] == "num" and self._ast_contains(side, nobleset):
                        thresholds.add(other[1])
            for x in node:
                if isinstance(x, tuple):
                    visit(x)

        for a in asts:
            visit(a)
        cap = self.nobles_cap
        pts = {0, cap + 1}
        for t in thresholds:
            pts.add(max(0, min(cap + 1, t)))
            pts.add(max(0, min(cap + 1, t + 1)))
        ordered = sorted(pts)
        cells = []
        for i in range(len(ordered) - 1):
            lo, hi = ordered[i], ordered[i + 1] - 1
            if lo <= hi and hi >= 0 and lo <= cap:
                cells.append((max(0, lo), min(cap, hi)))
        self.nobles_buckets = cells
        self.nobles_bucketed = True

    def _nobles_bucket_of(self, val):
        v = max(0, min(self.nobles_cap, val))
        for cell in self.nobles_buckets:
            if cell[0] <= v <= cell[1]:
                return cell
        return self.nobles_buckets[-1]

    def _nobles_shift_cells(self, cell, delta):
        cache = getattr(self, "_nobles_shift_cache", None)
        if cache is None:
            cache = self._nobles_shift_cache = {}
        key = (cell, delta)
        hit = cache.get(key)
        if hit is not None:
            return hit
        cap = self.nobles_cap
        lo = max(0, min(cap, cell[0] + delta))
        hi = max(0, min(cap, cell[1] + delta))
        if lo > hi:
            lo, hi = hi, lo
        hit = [c for c in self.nobles_buckets if c[1] >= lo and c[0] <= hi]
        cache[key] = hit
        return hit

    # ---------- BFS ----------
    def stateless_seen(self):
        diverts_per = {}
        for sid, lines in self.knots.items():
            diverts_per[sid] = [int(m.group(1)) for ln in lines
                                for m in _common.DIVERT_RE.finditer(strip_comment(ln))]
        terminals = {s for s in self.knots if not diverts_per.get(s)}
        seen = set()
        if 1 in self.knots:
            seen = {1}
            stack = [1]
            while stack:
                cur = stack.pop()
                for nxt in diverts_per.get(cur, []):
                    if nxt in self.knots and nxt not in seen:
                        seen.add(nxt)
                        stack.append(nxt)
        orphan_allow = set(self.cfg.get("orphan_allow", []) or [])
        graph = seen - {1} - terminals - orphan_allow
        return graph, terminals

    def _preset_antitone(self):
        """True if any evaluated condition is anti-monotone in the preset
        inclusion order (negative disc occurrence, rank ==/upper-bound,
        disc atom in arithmetic, ...).  Conservative syntactic scan over
        expanded template conditions."""
        def is_disc_atom(node):
            if node[0] == "listhas" and len(node) >= 3 and (
                    node[1] in ("disciplines", "magnakai", "magicks", "higher_magicks")
                    or node[1].endswith("_disciplines")):
                return "atom"
            if node[0] == "call" and len(node) >= 3:
                if node[1] in ("has_magic", "has_higher_magic") or node[1].endswith("_has_magic") or node[1].endswith("_has_higher_magic"):
                    return "atom"
                if node[1] == "LIST_COUNT":
                    for a in node[2]:
                        if isinstance(a, tuple) and a and a[0] == "var" \
                                and a[1] in ("disciplines", "magnakai", "magicks", "higher_magicks"):
                            return "count"
            return None

        def contains_disc(node):
            if isinstance(node, tuple):
                if is_disc_atom(node):
                    return True
                return any(contains_disc(x) for x in node)
            if isinstance(node, (list, set)):
                return any(contains_disc(x) for x in node)
            return False

        def walk(node, parity):
            # returns True if anti-monotone occurrence found
            if not isinstance(node, tuple) or not node:
                return False
            kind = node[0]
            if kind == "not":
                return walk(node[1], 1 - parity)
            if kind in ("and", "or"):
                return walk(node[1], parity) or walk(node[2], parity)
            if kind == "cmp":
                _k, op, last, rast = node
                latom, ratom = is_disc_atom(last), is_disc_atom(rast)
                if latom and ratom:
                    return True
                if latom == "count" or ratom == "count":
                    if op in (">=", ">") and latom == "count" and not ratom:
                        return parity == 1
                    if op in ("<=", "<") and ratom == "count" and not latom:
                        return parity == 1
                    return True
                if latom or ratom:
                    side, other = (last, rast) if latom else (rast, last)
                    if op in ("==", "!="):
                        if other[0] == "num" and other[1] in (0, 1):
                            flip = (other[1] == 0) ^ (op == "!=")
                            return (parity ^ (1 if flip else 0)) == 1
                        return True
                    if op in (">=", ">") and other[0] == "num":
                        return parity == 1
                    return True
                return walk(last, parity) or walk(rast, parity)
            if kind == "bin":
                return contains_disc(node)
            if kind in ("listhas", "call"):
                if is_disc_atom(node):
                    return parity == 1
                if kind == "call":
                    return any(walk(a, parity) for a in node[2]
                               if isinstance(a, tuple) and a)
                return False
            return False

        for tmpls in self.templates.values():
            for (_t, conds, _e, _a) in tmpls:
                for ctext in conds:
                    ast = parse_cond_ast(ctext, self.cond_cache)
                    if ast is None:
                        return True
                    if walk(self._expand_ast(ast), 0):
                        return True
        return False

    def run_bfs(self, presets, max_expansions):
        """Sequential preset runs (all-full first if present: execution
        order only; Grey Star presets are the 21 choose-5-of-7 combos,
        which include no all-full, so all of them run).  When no condition is
        anti-monotone in preset inclusion (_preset_antitone), every
        preset's reachable states are a subset of all-full's, so the
        remaining runs cannot add sects or exits; they are skipped and
        shortcut=1 is reported.  Otherwise all presets run."""
        self._compute_dominance()
        nobles_dom = self.nobles_dominated
        dom_cidx = [self.counter_idx[n] for n in self.dom_counters]
        dom_cidx_set = set(dom_cidx)

        def dom_key(sid, state):
            counters_key = tuple(
                0 if i in dom_cidx_set else v for i, v in enumerate(state[3]))
            return (sid, state[1], state[2], counters_key,
                    0 if nobles_dom else state[0])

        def dom_vec(state):
            vec = []
            if nobles_dom:
                vec.append(state[0])
            for i in dom_cidx:
                vec.append(state[3][i])
            return tuple(vec)

        run_presets = list(presets)
        full_first = ([c for c in run_presets if c[0] == "all-full"]
                      + [c for c in run_presets if c[0] != "all-full"])
        shortcut = False
        if any(c[0] == "all-full" for c in run_presets) \
                and not self._preset_antitone():
            run_presets = [c for c in run_presets if c[0] == "all-full"]
            shortcut = True
        else:
            run_presets = full_first
        self.preset_shortcut = shortcut

        # Stateless sect depths (for round-robin settling order below).
        depth = {}
        if 1 in self.knots:
            depth[1] = 0
            dq = collections.deque([1])
            divs = {}
            for _sid, _lines in self.knots.items():
                divs[_sid] = [int(x.group(1)) for _ln in _lines
                              for x in _common.DIVERT_RE.finditer(strip_comment(_ln))]
            while dq:
                _cur = dq.popleft()
                for _nxt in divs.get(_cur, []):
                    if _nxt in self.knots and _nxt not in depth:
                        depth[_nxt] = depth[_cur] + 1
                        dq.append(_nxt)

        init_state_base = (0, self.init_items_mask, self.init_flags_mask,
                           self.init_counters)
        state_seen = set()
        visited_states = set()
        exit_ok = set()        # (preset_idx, sid)
        visited_by_preset = collections.defaultdict(set)
        expansions = 0
        capped = False
        for pidx, (_pname, preset) in enumerate(run_presets):
            if capped:
                break
            # (knot,masks,non-dominated dims) -> nondominated vectors.
            # With no dominated dims this is exact-key dedup (nobles set
            # per partial key); with dominated dims it is the Pareto
            # merge: a vector >= an existing one on every dominated
            # dimension is pruned.
            dom_seen = {}
            queue = []
            seq = [0]
            expanded_count = collections.Counter()

            def enqueue(sid, state):
                key = dom_key(sid, state)
                vec = dom_vec(state)
                vecs = dom_seen.setdefault(key, [])
                for ev in vecs:
                    if all(e >= n for e, n in zip(ev, vec)):
                        return
                vecs[:] = [ev for ev in vecs
                           if not all(n >= e for e, n in zip(ev, vec))]
                vecs.append(vec)
                visited_states.add((pidx, sid) + state)
                seq[0] += 1
                heapq.heappush(queue, (expanded_count[sid],
                                       depth.get(sid, 1000000), seq[0],
                                       sid, state))
                state_seen.add(sid)
                visited_by_preset[pidx].add(sid)

            if 1 not in self.knots:
                continue
            raw_inits = [((self._nobles_bucket_of(g0) if self.nobles_bucketed
                           else g0), im, fm, ct)
                         for g0 in self.init_nobles
                         for (im, fm, ct) in self.init_state_variants]
            for st in self.apply_seq(self.parsed[1]["entry_effects"],
                                     set(raw_inits), 1):
                enqueue(1, st)
            while queue and not capped:
                # Round-robin settling order (heap by per-knot expansion
                # count, then stateless depth): identical seen/exit sets
                # if run to completion, but every knot's states are
                # interleaved, so deep sections are seen early instead
                # of after every state variant of a shallow shop loop --
                # decisive for sect coverage under the shared cap.
                _c, _d, _s, sid, state = heapq.heappop(queue)
                expanded_count[sid] += 1
                expansions += 1
                if expansions > max_expansions:
                    capped = True
                    break
                for (tgt, conds, effects, alts) in self.templates.get(sid, []):
                    ok = True
                    for ctext in conds:
                        r = self.cond_unknown(ctext, state, preset)
                        if r is False:
                            ok = False
                            break
                    if not ok:
                        continue
                    exit_ok.add((pidx, sid))
                    succ = self.apply_seq(list(effects), {state}, sid)
                    alt_out = set(succ)
                    for grp in alts:
                        if grp:
                            alt_out |= self.apply_seq(list(grp), succ, sid)
                    alt_out = self._cap_states(alt_out)
                    if tgt is None:
                        continue
                    entry = self.parsed[tgt]["entry_effects"]
                    ests = self.apply_seq(entry, alt_out, tgt) if entry else alt_out
                    for est in ests:
                        enqueue(tgt, est)
        softlock = []
        for sid in set().union(*visited_by_preset.values()) if visited_by_preset else set():
            if not self.templates.get(sid):
                continue
            if not any((pidx, sid) in exit_ok for pidx in visited_by_preset
                       if sid in visited_by_preset[pidx]):
                softlock.append(sid)
        return {
            "visited": len(visited_states),
            "state_seen": state_seen,
            "softlock": sorted(softlock),
            "expansions": expansions,
            "capped": capped,
            "shortcut": shortcut,
            "executed": len(run_presets),
        }

def book_configs(cfg=None):
    """Grey Star creation presets: every choose-5-of-7 Lesser Magick
    combination (C(7,5) = 21). Printed creation allows exactly 5 of
    the 7 Lesser Magicks, so illegal sizes (0/1/7) and random
    samples are not presets. Stat start ranges are seeded as
    initial-state variants from qa_config creation_stat_corners.

    Book 4 (cfg higher_preset_pick=4): the product of the fresh
    Lesser combos with every choose-4-of-6 Higher combination
    (21 x 15 = 315 presets; a preset set is the union, and the
    has_magic/has_higher_magic evaluators above keep the two
    vocabularies separate). Configs without higher_preset_pick
    (Books 1-3) return the unchanged 21 Lesser-only presets."""
    cfg = cfg or {}
    lesser_pick = int(cfg.get("fuzz_preset_pick", 5) or 5)
    combos = list(itertools.combinations(_common.MAGICKS, lesser_pick))
    higher_pick = int(cfg.get("higher_preset_pick", 0) or 0)
    if not higher_pick:
        return [("combo-%02d" % (i + 1), set(c)) for i, c in enumerate(combos)]
    higher_combos = list(itertools.combinations(_common.HIGHER_MAGICKS, higher_pick))
    presets = []
    idx = 0
    for lesser in combos:
        for higher in higher_combos:
            idx += 1
            presets.append(("combo-%03d" % idx, set(lesser) | set(higher)))
    return presets


def _book_label(book_dir, cfg):
    raw = cfg.get("book", "")
    if isinstance(raw, int) and not isinstance(raw, bool):
        return "%02d" % raw
    if isinstance(raw, str) and raw.strip().isdigit():
        return "%02d" % int(raw.strip())
    if isinstance(raw, str) and raw.strip():
        return raw.strip()
    m = re.match(r"^book(\d\d)$", book_dir.name)
    return m.group(1) if m else "??"


def _state_bfs_allow(cfg, graph_only):
    """(matched, stale_display, stale_count) for qa_config state_bfs_allow.

    Optional list of sect ints (single int tolerated, digit strings
    parsed, mirroring qa_exploit_cycles sane-int handling); default
    empty.  matched = allow entries present in graph_only (sorted,
    deduped); stale = valid entries absent from graph_only plus any
    malformed entries (repr) -- stale is INFO only, never crashes.
    """
    raw = cfg.get("state_bfs_allow", []) if isinstance(cfg, dict) else []
    if raw is None:
        entries = []
    elif isinstance(raw, (list, tuple, set)):
        entries = list(raw)
    else:
        entries = [raw]
    allow = set()
    bad = []
    for e in entries:
        if isinstance(e, bool):
            bad.append(repr(e))
        elif isinstance(e, int):
            allow.add(e)
        elif isinstance(e, str) and re.match(r"^\d+$", e.strip()):
            allow.add(int(e.strip()))
        else:
            bad.append(repr(e))
    graph = set(graph_only)
    matched = sorted(allow & graph)
    stale = sorted(allow - graph)
    return matched, stale + bad, len(stale) + len(bad)


def main():
    ap = argparse.ArgumentParser(description="stateful may-reach BFS (strict via qa_config state_bfs_strict)")
    _common.add_book_args(ap)
    ap.add_argument("--strict", action="store_true",
                    help="exit 1 if (graph_only - state_bfs_allow) > 0")
    ap.add_argument("--max-expansions", type=int, default=None,
                    help="hard expansion cap shared across presets "
                    "(default: cfg state_bfs_max_expansions or %d)"
                    % DEFAULT_CAP)
    args = ap.parse_args()
    book_dir = _common.resolve_book_dir(args, __file__)
    cfg = _common.load_qa_config(book_dir)
    book = _book_label(book_dir, cfg)
    print("BOOK %s dir=%s" % (book, book_dir.name))

    model = Model(book_dir, cfg)
    presets = book_configs(cfg)
    model._compute_dominance()
    print("INFO rel_items=%d rel_flags=%d counters=%d nobles_cap=%d "
          "init_nobles=%s templates=%d nobles_dominated=%d dom_counters=%s "
          "nobles_bucketed=%d nobles_cells=%d"
          % (len(model.rel_items), len(model.flags), len(model.counters),
             model.nobles_cap, model.init_nobles,
             sum(len(v) for v in model.templates.values()),
             1 if model.nobles_dominated else 0,
             ",".join(model.dom_counters),
             1 if model.nobles_bucketed else 0,
             len(model.nobles_buckets) if model.nobles_buckets else 0))
    print("INFO counters_list=%s" % ",".join(model.counters))
    print("INFO creation_unknown_items=%d ambiguous_flags=%d"
          % (len(model.unknown_creation_items), len(model.ambiguous_flags)))

    graph_seen, _terminals = model.stateless_seen()
    # Review round 3: per-book expansion cap via cfg (Book 1's
    # search now completes just past the old 1,000,000 default);
    # strict mode fails on capped searches, so the cap must let
    # the wired search actually finish.
    max_exp = args.max_expansions
    if max_exp is None:
        max_exp = int(cfg.get("state_bfs_max_expansions", DEFAULT_CAP))
    result = model.run_bfs(presets, max_exp)
    graph_only = sorted(graph_seen - result["state_seen"])
    allowed_list, stale_list, stale_count = _state_bfs_allow(cfg, graph_only)
    unallowed = [s for s in graph_only if s not in set(allowed_list)]
    softlock = result["softlock"]

    print("INFO visited=%d expansions=%d capped=%d preset_shortcut=%d executed=%d"
          % (result["visited"], result["expansions"],
             1 if result["capped"] else 0,
             1 if result.get("shortcut") else 0, result.get("executed", 0)))
    print("INFO GRAPH_ONLY count=%d list=%s"
          % (len(graph_only), graph_only[:60]))
    print("INFO ALLOW matched=%s stale=%s" % (allowed_list, stale_list))
    print("INFO SOFTLOCK_RISK count=%d list=%s"
          % (len(softlock), softlock[:60]))
    print("INFO UNKNOWN_COND count=%d list=%s"
          % (len(model.unknown_cond), sorted(model.unknown_cond)[:60]))
    print("INFO UNKNOWN_EFF count=%d list=%s"
          % (len(model.unknown_eff), sorted(model.unknown_eff)[:60]))
    print("INFO WIDENED count=%d list=%s"
          % (len(model.widened), sorted(model.widened)[:60]))
    print("INFO DEAD_CHOICE sects=%s" % sorted(model.dead_choice_sites)[:60])
    print("INFO STARVE sects=%s" % sorted(model.starve_sites)[:60])
    print("QA_STATE_BFS book=%s INFO presets=%d visited=%d graph_only=%d "
          "softlock_risk=%d unknown_cond=%d unknown_eff=%d starve=%d "
          "widened=%d capped=%d allowed=%d stale=%d"
          % (book, len(presets), result["visited"], len(graph_only),
             len(softlock), len(model.unknown_cond), len(model.unknown_eff),
             len(model.starve_sites), len(model.widened),
             1 if result["capped"] else 0, len(allowed_list), stale_count))
    # Review round 3: strict mode also fails on a capped search or
    # any softlock-risk sect (a sect whose exits are false in every
    # reaching state is exactly the no-visible-choice bug class,
    # not a PASS with an INFO line).
    if (args.strict or cfg.get("state_bfs_strict")) and (
            unallowed or result["capped"] or softlock):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Unified Monte Carlo combat QA. Live-parses sections_*.ink, sims toolkit order.

Numbers only: sect IDs + stats. No prose, no enemy names.
Exit 0 iff all asserts pass (or SKIP when disabled for the book), 1 on fail.
GS branch (cfg gs_combat_model): Staff/WILLPOWER model, CRT parsed
from engine/crt.ink; legacy LW model below serves non-GS books only.
Per-book expects/ALLOW/checks come from bookNN/qa_config.py.
"""
import argparse
import ast
import collections
import pathlib
import random
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import _common

CRT_FALLBACK = {
    1: [(0, 999), (0, 999), (0, 8), (0, 6), (1, 6), (2, 5), (3, 5), (4, 5), (5, 4), (6, 4), (7, 4), (8, 3), (9, 3)],
    2: [(0, 999), (0, 8), (0, 7), (1, 6), (2, 5), (3, 5), (4, 4), (5, 4), (6, 4), (7, 4), (8, 3), (9, 3), (10, 2)],
    3: [(0, 8), (0, 7), (1, 6), (2, 5), (3, 5), (4, 4), (5, 4), (6, 3), (7, 3), (8, 2), (9, 2), (10, 2), (11, 2)],
    4: [(0, 8), (1, 7), (2, 6), (3, 5), (4, 4), (5, 4), (6, 3), (7, 3), (8, 2), (9, 2), (10, 2), (11, 2), (12, 2)],
    5: [(1, 7), (2, 6), (3, 5), (4, 4), (5, 4), (6, 3), (7, 2), (8, 2), (9, 2), (10, 2), (11, 1), (12, 1), (14, 1)],
    6: [(2, 6), (3, 6), (4, 5), (5, 4), (6, 3), (7, 2), (8, 2), (9, 2), (10, 2), (11, 1), (12, 1), (14, 1), (16, 1)],
    7: [(3, 5), (4, 5), (5, 4), (6, 3), (7, 2), (8, 2), (9, 1), (10, 1), (11, 1), (12, 0), (14, 0), (16, 0), (18, 0)],
    8: [(4, 4), (5, 4), (6, 3), (7, 2), (8, 1), (9, 1), (10, 0), (11, 0), (12, 0), (14, 0), (16, 0), (18, 0), (999, 0)],
    9: [(5, 3), (6, 3), (7, 2), (8, 0), (9, 0), (10, 0), (11, 0), (12, 0), (14, 0), (16, 0), (18, 0), (999, 0), (999, 0)],
    0: [(6, 0), (7, 0), (8, 0), (9, 0), (10, 0), (11, 0), (12, 0), (14, 0), (16, 0), (18, 0), (999, 0), (999, 0), (999, 0)],
}

def _run_gs_montecarlo(book_dir, cfg, book, n):
    # Grey Star Staff/WILLPOWER Monte Carlo (Phase 5b). Single source
    # for CRT values: engine/crt.ink (ratio bands + both loss tables
    # parsed at runtime; no retyped numbers). Creation offsets are
    # parsed from rules.ink (direct or temp-var roll form), falling
    # back to the printed-creation defaults 10/20/20.
    # Baseline policy per trial: fresh independent creation rolls
    # (CS=off+RNT, END=off+RNT, WILLPOWER=off+RNT; END capped at its
    # start by construction); Staff mode spend min(5,WILLPOWER) per
    # round while WILLPOWER>0 (CS unchanged, enemy loss x spend, 999
    # unscaled, GS loss unscaled), else CS-6 x1; if allow_evasion,
    # evade at the earliest allowed round (after_rounds<=0 means from
    # round 1, after_rounds=N means from round N+1, review round 3;
    # that round still applies GS loss, dead takes precedence over
    # evaded over win, per engine/toolkit.ink); after_rounds only
    # unlocks evasion (no timeout). Literal printed round limits
    # (combat_round_limit = N assigned before the call) ARE modelled
    # (Book 3 review round (k)): the limit round without a kill is
    # "survived" (win only when combat_win_at_limit is set and the
    # foe died that round), and gs_ignore_end_loss = 1 zeroes GS
    # losses incl. the 999 sentinel. Expression limits (Book 1's
    # 5 - najin_rounds) stay unmodelled. Temp CS modifiers, dagger,
    # staff_lost and magicks/items are NOT in the baseline.
    # Exit convention: 1 only on parse/CRT mismatch vs cfg expects;
    # win rates are report data (0% cells flagged, informational).
    crt_path = book_dir / cfg.get("crt_path", "../engine/crt.ink")
    try:
        crt_txt = crt_path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        print(f"QA_MONTECARLO book={book} FAIL crt_missing=1")
        return 2
    bands = []
    part = crt_txt.split("function ratio_to_col", 1)[1].split("=== function", 1)[0]
    for ln in part.splitlines():
        m = re.search(r"return\s+(\d+)", ln)
        if not m:
            continue
        lo = hi = None
        for op, val in re.findall(r"ratio\s*(<=|>=|==)\s*(-?\d+)", ln):
            v = int(val)
            if op == "<=":
                hi = v
            elif op == ">=":
                lo = v
            else:
                lo = hi = v
        bands.append((lo, hi, int(m.group(1))))
    def _table(anchor):
        tbl = [[0] * 10 for _ in range(13)]
        seg = crt_txt.split(anchor, 1)[1].split("=== function", 1)[0]
        rnt = None
        for ln in seg.splitlines():
            m = re.search(r"-\s*rnt\s*==\s*(\d+)", ln)
            if m:
                rnt = int(m.group(1))
                continue
            m = re.search(r"-\s*col\s*==\s*(\d+):\s*~ v = (\d+)", ln)
            if m and rnt is not None:
                tbl[int(m.group(1))][rnt] = int(m.group(2))
        return tbl
    try:
        crt_enemy = _table("crt_enemy_loss")
        crt_gs = _table("crt_gs_loss")
    except Exception:
        print(f"QA_MONTECARLO book={book} FAIL crt_parse=1")
        return 2
    if len(bands) != 13 or sum(sum(r) for r in crt_enemy) == 0 or sum(sum(r) for r in crt_gs) == 0:
        print(f"QA_MONTECARLO book={book} FAIL crt_parse=1 bands={len(bands)}")
        return 2
    def ratio_to_col(ratio):
        for lo, hi, col in bands:
            if (lo is None or ratio >= lo) and (hi is None or ratio <= hi):
                return col
        return bands[-1][2]
    # creation offsets from rules.ink
    rules_txt = ""
    rp = book_dir / "rules.ink"
    if rp.exists():
        rules_txt = rp.read_text(encoding="utf-8", errors="replace")
    def _off(var, default):
        vals = [int(x) for x in re.findall(re.escape(var) + r"\s*=\s*roll_rnt\(\)\s*\+\s*(\d+)", rules_txt)]
        if vals:
            return collections.Counter(vals).most_common(1)[0][0]
        for tv in re.findall(r"(\w+)\s*=\s*roll_rnt\(\)", rules_txt):
            vals = [int(x) for x in re.findall(re.escape(var) + r"\s*=\s*" + re.escape(tv) + r"\s*\+\s*(\d+)", rules_txt)]
            if vals:
                return collections.Counter(vals).most_common(1)[0][0]
        return default
    cs_off = _off("gs_cs", 10)
    end_off = _off("gs_end", 20)
    will_off = _off("gs_willpower", 20)
    # Fixed creation scores (War of the Wizards: WILLPOWER 50,
    # ENDURANCE 30): a bare positive literal assignment at end of
    # line. The = 0 creation resets and the veteran "= 50 + carried"
    # formula do not match; Books 1-3 (rolled scores) have none, so
    # their offsets/trials are unchanged. CS stays RNT + 10 there.
    def _fixed_val(var):
        vals = [int(x) for x in re.findall(
            r"\b%s\s*=\s*(\d+)\s*$" % re.escape(var), rules_txt, re.M)]
        vals = [v for v in vals if v > 0]
        return collections.Counter(vals).most_common(1)[0][0] if vals else None
    will_fixed = _fixed_val("gs_willpower")
    end_fixed = _fixed_val("gs_end")
    if will_fixed is not None:
        will_off = will_fixed
    if end_fixed is not None:
        end_off = end_fixed
    _fixed_note = (f" will_fixed={will_fixed} end_fixed={end_fixed}"
                   if (will_fixed is not None or end_fixed is not None) else "")
    # parse combat calls (balanced-paren, quote-aware; foe arg ignored)
    cells = []
    parse_fail = 0
    knots = {}
    order = []
    for cp in _common.chunk_paths(book_dir):
        cur = None
        for ln in cp.read_text(encoding="utf-8", errors="replace").splitlines():
            m = _common.KNOT_RE.match(ln.strip())
            if m:
                cur = int(m.group(1))
                knots[cur] = []
                order.append(cur)
                continue
            if cur is not None:
                knots[cur].append(_common.strip_ink_comment(ln))
    for sid in order:
        stxt = "\n".join(knots[sid])
        idx = 0
        for m in re.finditer(r"->\s*combat\w*\s*\(", stxt):
            i = m.end()
            depth = 1
            instr = False
            j = i
            while j < len(stxt) and depth:
                ch = stxt[j]
                if instr:
                    if ch == '"':
                        instr = False
                elif ch == '"':
                    instr = True
                elif ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                j += 1
            raw = stxt[i:j - 1]
            args = []
            cur = ""
            instr = False
            cdepth = 0
            for ch in raw:
                if instr:
                    cur += ch
                    if ch == '"':
                        instr = False
                elif ch == '"':
                    instr = True
                    cur += ch
                elif ch == "(":
                    cdepth += 1
                    cur += ch
                elif ch == ")":
                    cdepth -= 1
                    cur += ch
                elif ch == "," and cdepth == 0:
                    args.append(cur.strip())
                    cur = ""
                else:
                    cur += ch
            if cur.strip():
                args.append(cur.strip())
            def _lit(k):
                return int(args[k]) if k < len(args) and re.fullmatch(r"-?\d+", args[k]) else None
            ecs, eend, allow, after, immune = _lit(1), _lit(2), _lit(3), _lit(4), _lit(5)
            if ecs is None or eend is None or allow is None or after is None or immune is None or len(args) != 6:
                parse_fail += 1
                continue
            _pfx = stxt[:m.start()]
            _ig = re.findall(r"gs_ignore_end_loss\s*=\s*(\d+)", _pfx)
            _lm = re.findall(r"combat_round_limit\s*=\s*(\d+)(?=\s*(?:\r?\n|$))", _pfx)
            _wl = re.findall(r"combat_win_at_limit\s*=\s*(\d+)", _pfx)
            _if = re.findall(r"combat_ignore_first\s*=\s*(\d+)", _pfx)
            _sl = bool(re.search(r"(?m)^\s*~\s*staff_lost\s*=\s*1\s*$", _pfx))
            _ignore = bool(_ig and _ig[-1] == "1")
            _limit = int(_lm[-1]) if _lm else 0
            _winat = bool(_wl and _wl[-1] == "1")
            _first = bool(_if and _if[-1] == "1")
            _dw = re.findall(r"gs_combat_drain_will\s*=\s*(\d+)", _pfx)
            _de = re.findall(r"gs_combat_drain_end\s*=\s*(\d+)", _pfx)
            # MC baseline carries no magick state, so a shield/plain
            # drain pair is modelled conservatively at the plain
            # (max) END rate; WILLPOWER drain is unconditional.
            _drainw = int(_dw[-1]) if _dw else 0
            _draine = max([int(x) for x in _de], default=0)
            cells.append((sid, idx, ecs, eend, allow, after, immune, _ignore, _limit, _winat, _first, _sl, _drainw, _draine))
            idx += 1
    exp_blocks = cfg.get("expected_combat_blocks")
    exp_knots = cfg.get("expected_combat_knots")
    got_knots = len({c[0] for c in cells})
    print(f"BOOK {book} GS-MONTECARLO N={n} cells={len(cells)} knots={got_knots} parse_fail={parse_fail} cs_off={cs_off} end_off={end_off} will_off={will_off}{_fixed_note}")
    print("STRATEGY staff-spend-max,will<=0:CS-6,evade-earliest,no-timeout,limit+ignore+first+staffless+drain-modelled")
    fails = []
    if parse_fail:
        fails.append(f"parse_fail={parse_fail}")
    if exp_blocks is not None and len(cells) != exp_blocks:
        fails.append(f"blocks={len(cells)}!={exp_blocks}")
    if exp_knots is not None and got_knots != exp_knots:
        fails.append(f"knots={got_knots}!={exp_knots}")
    if fails:
        print(f"QA_MONTECARLO book={book} FAIL:{','.join(fails)}")
        return 1
    tot_w = tot_t = 0
    zero_sects = []
    zero_evaded_sects = []
    for sid, idx, ecs, eend, allow, after, immune, _ignore, _limit, _winat, _first, _sl, _drainw, _draine in cells:
        rng = random.Random(_common.stable_seed(f"sect{sid}#{idx}", salt="qa-montecarlo-gs-v1"))
        counts = {"win": 0, "dead": 0, "evaded": 0, "timeout": 0, "survived": 0}
        rounds_sum = 0
        for _ in range(n):
            cs = cs_off + rng.randint(0, 9)
            end = end_fixed if end_fixed is not None else end_off + rng.randint(0, 9)
            will = will_fixed if will_fixed is not None else will_off + rng.randint(0, 9)
            foe = eend
            outcome = "timeout"
            for rnd in range(1, 501):
                evading = bool(allow) and (after <= 0 or rnd > after)
                spend = 0
                eff = cs
                mult = 1
                if _sl:
                    # Forced-staffless knot (Book 3 sect57 sets
                    # staff_lost = 1 before the call): no Staff
                    # spends are legal; model the bare-hands
                    # CS-8 baseline (the dagger CS-6 total is
                    # possession-dependent and unmodelled here).
                    eff = cs - 8
                elif not evading:
                    if will > 0:
                        spend = min(5, will)
                        mult = spend
                    else:
                        eff = cs - 6
                col = ratio_to_col(eff - ecs)
                rnt = rng.randint(0, 9)
                el = crt_enemy[col][rnt]
                ll = crt_gs[col][rnt]
                will -= spend
                if _ignore:
                    ll = 0
                if _first and rnd == 1:
                    ll = 0
                if ll >= 999:
                    end = 0
                else:
                    end -= ll
                if end <= 0:
                    outcome = "dead"
                    rounds_sum += rnd
                    break
                if _drainw or _draine:
                    will -= _drainw
                    end -= _draine
                    if end <= 0:
                        outcome = "dead"
                        rounds_sum += rnd
                        break
                if evading:
                    outcome = "evaded"
                    rounds_sum += rnd
                    break
                foe = 0 if el >= 999 else max(0, foe - el * mult)
                if _limit and rnd >= _limit:
                    if _winat and foe <= 0:
                        outcome = "win"
                    else:
                        outcome = "survived"
                    rounds_sum += rnd
                    break
                if foe <= 0:
                    outcome = "win"
                    rounds_sum += rnd
                    break
            else:
                rounds_sum += 500
            counts[outcome] += 1
        tot_w += counts["win"]
        tot_t += n
        pct = lambda c: int(round(c * 100 / n)) if n else 0
        print(f"  sect{sid}#{idx} CS={ecs} END={eend} allow={allow} after={after} win={pct(counts['win'])}% dead={pct(counts['dead'])}% evaded={pct(counts['evaded'])}% survived={pct(counts['survived'])}% timeout={pct(counts['timeout'])}% avgR={rounds_sum / n:.1f}")
        if counts["win"] == 0:
            zero_sects.append(sid)
            if counts["evaded"] > 0:
                zero_evaded_sects.append(sid)
    overall = int(round(tot_w * 100 / tot_t)) if tot_t else 0
    print(f"OVERALL trials={tot_t} win={overall}% zero_win_sects={sorted(set(zero_sects))} zero_win_evaded_sects={sorted(set(zero_evaded_sects))}")
    print(f"QA_MONTECARLO book={book} PASS (GS baseline; win% is report data)")
    return 0


def ratio_to_col(r):
    if r <= -11:
        return 0
    if r <= -9:
        return 1
    if r <= -7:
        return 2
    if r <= -5:
        return 3
    if r <= -3:
        return 4
    if r <= -1:
        return 5
    if r == 0:
        return 6
    if r <= 2:
        return 7
    if r <= 4:
        return 8
    if r <= 6:
        return 9
    if r <= 8:
        return 10
    if r <= 10:
        return 11
    return 12


def main():
    ap = argparse.ArgumentParser(description="unified qa_montecarlo")
    _common.add_book_args(ap)
    ap.add_argument("--n", type=int, default=2000, help="sims per cell (default 2000)")
    args = ap.parse_args()
    book_dir = _common.resolve_book_dir(args, __file__)
    cfg = _common.load_qa_config(book_dir)
    book = cfg.get("book", "?")
    if not cfg.get("montecarlo_enabled", False):
        print(f"BOOK {book} MONTECARLO SKIP (no gate for this book)")
        sys.exit(0)
    n = int(args.n)
    if cfg.get("gs_combat_model", False):
        sys.exit(_run_gs_montecarlo(book_dir, cfg, book, n))
    print(f"BOOK {book} dir={book_dir.name} N={n}")

    # CRT source of truth: shared tools/gen_crt.py (Wave 2B retired the
    # per-book bookNN/tools/gen_crt.py copies; the old path below is kept
    # as legacy fallback only). Never silently sim a stale table.
    gs_root = pathlib.Path(__file__).resolve().parent.parent.parent
    crt = None
    crt_src = None
    for gen_path in (gs_root / "tools" / "gen_crt.py",
                     book_dir / "tools" / "gen_crt.py"):
        if gen_path.exists():
            try:
                gen_text = gen_path.read_text(encoding="utf-8")
                m = re.search(r"^CRT = (\{.*?^\})", gen_text, re.M | re.S)
                if m:
                    crt = ast.literal_eval(m.group(1))
                    crt_src = str(gen_path)
                    break
            except Exception:
                crt = None
    if crt is None:
        crt = CRT_FALLBACK
        print("WARN: tools/gen_crt.py CRT unreadable, using CRT_FALLBACK",
              file=sys.stderr)
    elif crt != CRT_FALLBACK:
        print(f"WARN: CRT_FALLBACK stale vs {crt_src} (using source)",
              file=sys.stderr)

    knot_re = re.compile(r"^===\s*sect(\d+)\s*===")
    # B4 forms: temp(name,ecs,eend,allow,ev0,immune,cs_delta,temp_rounds),
    # breath(name,ecs,eend,allow,ev0,immune,breath_var,drain) where breath is
    # a VAR name not a literal, oneround(name,ecs,eend,immune) 4-arg.
    # 7th group widened (-?\d+ -> [\w-]+) to capture breath VAR; 8th group
    # added for temp_rounds/drain. B2/B3 calls (max 7 args, numeric 7th)
    # parse identically: f7 == old x, g8 == None.
    # B5: double 6-arg (uncond x2), parry 7-arg (R1 blank), trap 7-arg (RNT fall),
    # 2evade 5-arg (always-evade); surprise VAR free -> free=0 + surpriseVar.
    # P10: win_branch 5-arg (fight-to-win, no timeout) + win_branch_parry (R1 blank).
    # B6 P5: +threshold 7-arg (early-stop win) +win_branch_evade 7-arg (fight-to-win+evade). B1-5 safe (no such calls).
    call_re = re.compile(r'->\s*(combat(?:_drain|_surprise|_capped_carry|_capped_parry|_capped_2evade|_capped|_ally|_venom_foe|_special_foe|_temp|_breath|_oneround|_double|_rnt_trap|_win_branch_parry|_win_branch_evade|_win_branch_temp|_win_branch|_threshold)?)\("(.*?)",\s*([\w]+)(?:,\s*([\w]+))?(?:,\s*(\d+))?(?:,\s*(\d+))?(?:,\s*(\d+))?(?:,\s*([\w-]+))?(?:,\s*(-?\d+))?(?:,\s*(-?\d+))?\)')  # B20 P6: optional 9th numeric arg (combat_threshold 9-arg form; additive, None pre-B20)
    kalk_full = {"k1_end": 35, "k2_end": 32, "k3_end": 30,
                 "special_foe1_end": 35, "special_foe2_end": 32, "special_foe3_end": 30}
    chunks = _common.chunk_paths(book_dir)
    sects = {}
    # QA-GATE B13 opt-in: double condition lives in rules.ink combat fns
    # (double_eloss==1 and has_the staff()==1), not in the knot text the
    # parser scans, so knot-only detection misclassifies it "uncond".
    # Books with mc_dbl_rules_cond=true only; default off = legacy behaviour.
    dbl_rules_cond = False
    if cfg.get("mc_dbl_rules_cond"):
        try:
            rules_txt = (book_dir / "rules.ink").read_text(encoding="utf-8")
            dbl_rules_cond = "double_eloss == 1 and has_the staff() == 1" in rules_txt
        except Exception:
            dbl_rules_cond = False
    for p in chunks:
        cur, buf = None, []

        def flush():
            if cur is None:
                return
            t = "\n".join(buf)
            fights = []
            for m in call_re.finditer(t):
                kind, _, a, b, c, d, e, f7, g8, h9 = m.groups()  # B20 P6: h9 = optional 9th arg (threshold form only)
                dblU, parry, trap, cap2ev, surpriseVar, surprise, winbranch, thresh = 0, 0, None, 0, 0, 0, 0, 0
                if kind == "combat_venom_foe":
                    ecs, eend, allow, ev0, immune = int(a), int(b), 0, 0, 1
                    td, tn, bv, bd, oro, x = 0, 0, 0, 0, 0, 0
                elif kind == "combat_oneround":
                    ecs, eend, allow, ev0, immune = int(a), int(b), 0, 0, int(c)
                    td, tn, bv, bd, oro, x = 0, 0, 0, 0, 1, 0
                elif kind == "combat_capped_2evade":
                    # B5 5-arg (ecs,eend,immune,maxr), always-evade 2 targets.
                    ecs = int(a)
                    if b is not None and b.isdigit():
                        eend = int(b)
                    elif b in kalk_full:
                        eend = kalk_full[b]
                    elif b == "capped_foe_end":
                        eend = "capped_foe_end"
                    elif b is not None:
                        me = re.search(r"%s\s*=\s*(\d+)" % re.escape(b), t)
                        eend = int(me.group(1)) if me else b
                    else:
                        continue
                    immune = int(c)
                    maxr = int(d)
                    allow, ev0 = 1, 1
                    td, tn, bv, bd, oro, x = 0, 0, 0, 0, 0, maxr
                    cap2ev = 1
                elif kind in ("combat_win_branch", "combat_win_branch_parry", "combat_win_branch_evade", "combat_win_branch_temp"):
                    # P10 5-arg (ecs,eend,immune,maxr), fight-to-win, no timeout/evade; caller branches by b5_win_rounds.
                    # B6 P5: win_branch_evade 7-arg (ecs,eend,immune,maxr,allow,ev0) fight-to-win+evade; threshold below.
                    ecs = int(a)
                    if b is not None and b.isdigit():
                        eend = int(b)
                    elif b in kalk_full:
                        eend = kalk_full[b]
                    elif b == "capped_foe_end":
                        eend = "capped_foe_end"
                    elif b is not None:
                        me = re.search(r"%s\s*=\s*(\d+)" % re.escape(b), t)
                        eend = int(me.group(1)) if me else b
                    else:
                        continue
                    immune = int(c)
                    # maxr int(d) unused for winrate (fight-to-win); kept for docs.
                    if kind == "combat_win_branch_evade":
                        # B6 P5: 7-arg evade (e=allow,f7=ev0); B1-5 safe (no such calls).
                        try:
                            allow = int(e) if e is not None else 0
                        except ValueError:
                            allow = 0
                        try:
                            ev0 = int(f7) if f7 is not None and str(f7).lstrip("-").isdigit() else 0
                        except ValueError:
                            ev0 = 0
                    else:
                        allow, ev0 = 0, 0
                    td, tn, bv, bd, oro, x = 0, 0, 0, 0, 0, 0
                    winbranch = 1
                    if kind == "combat_win_branch_temp":
                        # B10 Dec 11: 7-arg (ecs,eend,immune,maxr,delta,temp_rounds);
                        # call_re groups: delta word lands in f7, temp_rounds in g8
                        # (e is numeric-only). Delta VAR resolved from knot first
                        # ~temp assign, as combat_temp (conditional = conservative).
                        # Counts winbranch + temp (temp_n set).
                        if f7 is None:
                            td = 0
                        elif str(f7).lstrip("-").isdigit():
                            td = int(f7)
                        else:
                            me2 = re.search(r"~\s*temp\s+" + re.escape(str(f7)) + r"\s*=\s*(-?\d+)", t)
                            td = int(me2.group(1)) if me2 else 0
                        tn = int(g8) if g8 is not None and str(g8).lstrip("-").isdigit() else 0
                    if kind == "combat_win_branch_parry":
                        parry = 1
                else:
                    ecs = int(a)
                    if b is not None and b.isdigit():
                        eend = int(b)
                    elif b in kalk_full:
                        eend = kalk_full[b]
                    elif b == "capped_foe_end":
                        eend = "capped_foe_end"
                    elif b is not None:
                        me = re.search(r"%s\s*=\s*(\d+)" % re.escape(b), t)
                        eend = int(me.group(1)) if me else b
                    else:
                        continue
                    if c is None or d is None or e is None:
                        # B11 sect298 VAR allow (ev298): unparsed by design,
                        # fuzz covers (B11 deferred); B20 optional-arg groups
                        # turned the skip into an int(None) crash -- restored
                        # skip Dec 11 (mc_expect counts unchanged).
                        continue
                    allow, ev0, immune = int(c), int(d), int(e)
                    td, tn, bv, bd, oro = 0, 0, 0, 0, 0
                    thresh = 0
                    if kind == "combat_temp":
                        # B6 P5 VAR-safe: delta may be VAR (delta71 etc); default from knot text, else 0. B1-5 ints unaffected.
                        if f7 is None:
                            td = 0
                        elif str(f7).lstrip("-").isdigit():
                            td = int(f7)
                        else:
                            me2 = re.search(r"~\s*temp\s+" + re.escape(str(f7)) + r"\s*=\s*(-?\d+)", t)
                            td = int(me2.group(1)) if me2 else 0
                        if g8 is None:
                            tn = 0
                        elif str(g8).lstrip("-").isdigit():
                            tn = int(g8)
                        else:
                            tn = 0
                        x = 0
                    elif kind == "combat_threshold":
                        # B6 P5: early-stop win when foe<=threshold; model as reduced END. B1-5 safe (no such calls).
                        # B20 P6: 9-arg form (cs_delta,temp_rounds,threshold): thresh = 9th arg h9;
                        # temp delta deliberately unmodelled here (tn stays 0, conservative), as in B6 form.
                        try:
                            thresh = int(h9) if h9 is not None else (int(f7) if f7 is not None and str(f7).lstrip("-").isdigit() else 0)
                        except ValueError:
                            thresh = 0
                        if isinstance(eend, int):
                            eend = max(1, eend - thresh)
                        x = 0
                    elif kind == "combat_breath":
                        bv = f7  # VAR name; rolled per-trial in sim_fight
                        bd = int(g8) if g8 is not None else 0
                        x = 0
                    elif kind == "combat_double":
                        dblU = 1
                        x = 0
                    elif kind == "combat_capped_parry":
                        parry = 1
                        x = int(f7) if f7 is not None else 0
                    elif kind == "combat_rnt_trap":
                        # B6 P5 VAR-safe: trap may be VAR (trap=-1/0); default from knot text, else None. B1-5 ints unaffected.
                        if f7 is None:
                            trap = None
                        elif str(f7).lstrip("-").isdigit():
                            trap = int(f7)
                        else:
                            me2 = re.search(r"~\s*temp\s+" + re.escape(str(f7)) + r"\s*=\s*(-?\d+)", t)
                            if me2:
                                v = int(me2.group(1))
                                trap = v if v >= 0 else None
                            else:
                                trap = None
                        x = 0
                    elif kind == "combat_surprise":
                        surprise = 1
                        if f7 is None:
                            x = 0
                        elif f7.lstrip("-").isdigit():
                            x = int(f7)
                        else:
                            x = 0  # B5 VAR free (free334), conservative 0
                            surpriseVar = 1
                    else:
                        if kind == "combat_surprise":
                            surprise = 1
                        x = int(f7) if f7 is not None and f7.lstrip("-").isdigit() else 0
                        if kind in ("combat_capped", "combat_capped_carry"):
                            pass
                    if kind == "combat_surprise":
                        surprise = 1
                fights.append(dict(ecs=ecs, eend=eend, allow=allow, ev0=ev0, immune=immune,
                                   drain=x if kind == "combat_drain" else 0,
                                   free=x if kind == "combat_surprise" else 0,
                                   cap=x if kind in ("combat_capped", "combat_capped_carry", "combat_capped_parry", "combat_capped_2evade") else 0,
                                   carry=1 if kind == "combat_capped_carry" else 0,
                                   dot=x if kind == "combat_ally" else 0,
                                   venom_foe=1 if kind == "combat_venom_foe" else 0,
                                   temp_delta=td, temp_n=tn, breath_var=bv,
                                   breath_drain=bd, oneround=oro,
                                   dblU=dblU, parry=parry, trap=trap, cap2ev=cap2ev, winbranch=winbranch, thresh=thresh,
                                   surpriseVar=surpriseVar, surprise=surprise))
            if fights:
                dbl = "double_eloss = 1" in t
                sects[cur] = dict(fights=fights,
                    dbl=("cond" if "{ special ? the Staff" in t or "has_the staff()" in t or dbl_rules_cond else "uncond") if dbl else None,
                    r1=("r1_cs" in t and cur != 158), r1b=("r1_cs" in t and cur != 158),
                    bare="gs_cs = gs_cs - 4" in t,
                    # P10: Mace suppress (253 b5_mace_bonus) is not spear; exclude to avoid +2 artifact.
                    spear=("suppress_unarmed = 1" in t) and ("gs_cs = gs_cs - 4" not in t) and ("b5_mace_bonus" not in t),
                    pmb1="partial MB +1" in t or ("gs_cs = gs_cs + 1" in t and "combat spell" in t),
                    pre=(lambda m: int(m.group(1)) if m else 0)(re.search(r"gs_end\s*=\s*gs_end\s*-\s*(\d+)", t)),
                    # B7 P5: venom x2/x3 (b7_venom_mult) + air-drain (b7_round_drain). B1-6 safe (no b7_ strings, 0).
                    # B8 P5: same for b8_ (shared-safe b[78]_; worst-case max, Kai-baseline conservative).
                    # B9 P5: same for b9_ (shared-safe b[789]_; B09 82 venomx2 only, no round_drain).
                    venom=(lambda ms: max(int(x) for x in ms) if ms else 0)(re.findall(r"b[789]_venom_mult\s*=\s*(\d+)", t)),
                    rdrain=(lambda m: int(m.group(1)) if m else 0)(re.search(r"b[789]_round_drain\s*=\s*(\d+)", t)))
        for ln in p.read_text(encoding="utf-8").splitlines():
            m = knot_re.match(ln.strip())
            if m:
                flush()
                cur, buf = int(m.group(1)), []
            elif cur is not None:
                buf.append(ln)
        flush()
    for p in chunks:
        t = p.read_text(encoding="utf-8")
        if "=== sect158 ===" in t and 158 not in sects and "r1_eloss" in t and "r1_lloss" in t:
            sects[158] = dict(fights=[dict(ecs=20, eend=28, allow=0, ev0=0, immune=0,
                                           drain=0, free=0, cap=1, carry=0, dot=0, venom_foe=0, single1=1,
                                           temp_delta=0, temp_n=0, breath_var=0, breath_drain=0, oneround=0)],
                              dbl=None, r1=False, r1b=False, bare=False, spear=False, pmb1=False, pre=0, venom=0, rdrain=0)

    def eff_cs(b, f, s):
        e = b["cs"] + (-4 if s["bare"] else 0)
        if b["mb"] and not f["immune"]:
            e += 2
        if s["pmb1"] and b["mb"] and f["immune"]:
            e += 1
        if b.get("shield_item"):
            e += 2
        if b.get("helm_item"):
            e += cfg.get("mc_helm_cs", 2)
        if s["bare"]:
            return e
        if s["spear"]:
            return e + (2 if b["spear"] else 0)
        if b["ws"]:
            e += 2
        if b["sword"]:
            e += 8
        if b.get("bone_item"):
            e += 1
        return e

    def dbl_for(b, s):
        return s["dbl"] == "uncond" or (s["dbl"] == "cond" and b["sword"])

    def sim_fight(f, s, eff, lw, dbl_on, shield, policy, rng, foe_in=None):
        foe, maxr = (foe_in if foe_in is not None else f["eend"]), f["cap"] or 50
        if f.get("oneround"):
            maxr = 1
        # B4 breath: roll safe rounds per fight (RNT 0->10; MoM +2 not modeled).
        breath_n = 0
        if f.get("breath_var"):
            breath_n = rng.randint(0, 9)
            if breath_n == 0:
                breath_n = 10
        for rnd in range(1, maxr + 1):
            e2 = eff + (2 if rnd == 1 and s.get("r1b") else 0)
            if f.get("temp_n") and rnd <= f["temp_n"]:
                e2 += f["temp_delta"]
            rnt = rng.randint(0, 9)
            el, ll = crt[rnt][ratio_to_col(e2 - f["ecs"])]
            if rnd <= f["free"]:
                ll = 0
            if f["venom_foe"]:
                if ll > 0 or ll >= 999:
                    ll = 999 if rng.randint(0, 9) == 9 else 0
            # B7 P5: venom x2/x3 multiplies lloss (K/0 unaffected). B1-6 safe (venom 0).
            if s.get("venom", 0) and 0 < ll < 999:
                ll *= s["venom"]
            if dbl_on and 0 < el < 999:
                el *= 2
            # B5 double: unconditional x2 (K/0 unaffected).
            if f.get("dblU") and 0 < el < 999:
                el *= 2
            # B5 parry: R1 blank incl K (overrides double).
            if f.get("parry") and rnd == 1:
                el = 0
            foe = 0 if el >= 999 else max(0, foe - el)
            if f["dot"] and foe > 0 and el < 999:
                foe = max(0, foe - f["dot"])
            if ll >= 999:
                lw = 0
            elif ll > 0:
                lw -= ll
            if f["drain"] and lw > 0 and not shield:
                lw -= f["drain"]
            if f.get("breath_drain") and lw > 0 and rnd > breath_n:
                lw -= f["breath_drain"]
            # B7 P5: air-drain per round (no shield, B1-6 safe).
            if s.get("rdrain", 0) and lw > 0:
                lw -= s["rdrain"]
            # B5 trap: RNT fall after damage, dead>trapped>win (Ink P7 order).
            dead = lw <= 0
            if dead:
                return "dead", rnd, lw
            if f.get("trap") is not None and rnt == f.get("trap"):
                return "trapped", rnd, lw
            if foe <= 0:
                return "win", rnd, lw
            if f["allow"] and rnd >= f["ev0"] and policy == "evade":
                return "evaded", rnd, lw
        # B5/B4 oneround: Ink returns win unless dead (routes on eloss-vs-lloss),
        # not win-only-if-foe-dead. Timeout would be artifact (B5-244 0% mid).
        if f.get("oneround"):
            return "win", maxr, lw
        return "timeout", maxr, lw

    def sim_capped_foe(f, s, eff, lw, dbl_on, shield, rng):
        foe, maxr = f["eend"], f["cap"] or 50
        for rnd in range(1, maxr + 1):
            el, ll = crt[rng.randint(0, 9)][ratio_to_col(eff - f["ecs"])]
            if rnd <= f["free"]:
                ll = 0
            # B7 P5: venom (B1-6 safe, 0).
            if s.get("venom", 0) and 0 < ll < 999:
                ll *= s["venom"]
            if dbl_on and 0 < el < 999:
                el *= 2
            foe = 0 if el >= 999 else max(0, foe - el)
            if f["dot"] and foe > 0 and el < 999:
                foe = max(0, foe - f["dot"])
            if ll >= 999:
                lw = 0
            elif ll > 0:
                lw -= ll
            if f["drain"] and lw > 0 and not shield:
                lw -= f["drain"]
            # B7 P5: air-drain (B1-6 safe, 0).
            if s.get("rdrain", 0) and lw > 0:
                lw -= s["rdrain"]
            dead = lw <= 0
            if foe <= 0 and not dead:
                return "win", rnd, lw, 0
            if dead:
                return "dead", rnd, lw, foe
        return "timeout", maxr, lw, foe

    def sim_chain(s, b, policy, rng, sword=None, shield=None, shield_item=None,
                  helm_item=None, waist_item=None, bone_item=None):
        b = dict(b)
        if sword is not None:
            b["sword"] = sword
        if shield is not None:
            b["shield"] = shield
        if shield_item is not None:
            b["shield_item"] = shield_item
        if helm_item is not None:
            b["helm_item"] = helm_item
        if waist_item is not None:
            b["waist_item"] = waist_item
        if bone_item is not None:
            b["bone_item"] = bone_item
        lw, tot = b["end"] + (2 if b.get("waist_item") else 0) + (cfg.get("mc_helm_end", 0) if b.get("helm_item") else 0) - s["pre"], 0
        for i, f in enumerate(s["fights"]):
            if f["eend"] == "capped_foe_end":
                prev = s["fights"][i - 1]
                r, nn, lw2, foe = sim_capped_foe(prev, s, eff_cs(b, prev, s), lw, dbl_for(b, s), b["shield"], rng)
                tot += nn
                if r == "dead":
                    return "dead", tot
                if r == "win":
                    return "win", tot
                r, nn, lw = sim_fight(f, s, eff_cs(b, f, s), lw2, dbl_for(b, s), b["shield"], policy, rng, foe_in=foe)
                tot += nn
                if r != "win":
                    return r, tot
                continue
            r, nn, lw = sim_fight(f, s, eff_cs(b, f, s), lw, dbl_for(b, s), b["shield"], policy, rng)
            tot += nn
            if r != "win":
                return r, tot
        return "win", tot

    def winrate(sid, b, policy, nn, **kw):
        rng = random.Random(100000 + sid)
        w = d = t = rs = 0
        for _ in range(nn):
            r, rn = sim_chain(sects[sid], b, policy, rng, **kw)
            rs += rn
            if r == "win":
                w += 1
            elif r == "dead":
                d += 1
            else:
                t += 1 if r == "timeout" else 0
        return w / nn * 100, d / nn * 100, t, rs / nn

    low = dict(cs=10, end=20, mb=False, ws=False, sword=False, shield=False, spear=False,
               shield_item=False, helm_item=False, waist_item=False, bone_item=False)
    mid = dict(cs=15, end=25, mb=True, ws=True, sword=False, shield=False, spear=True,
               shield_item=False, helm_item=False, waist_item=False, bone_item=False)
    high = dict(cs=18, end=30, mb=True, ws=True, sword=True, shield=True, spear=True,
                shield_item=True, helm_item=True, waist_item=True, bone_item=True)
    fails = []
    nb = sum(len(s["fights"]) for s in sects.values())
    ne = sum(f["allow"] for s in sects.values() for f in s["fights"])
    nd = sum(1 for s in sects.values() for f in s["fights"] if f["drain"])
    # B5: surprise counts blocks (surprise flag), not free>0 (334 VAR free=0).
    # B1-B4 identical (all surprise have free>0).
    nf = sum(1 for s in sects.values() for f in s["fights"] if f.get("surprise", f["free"]))
    nc = sum(1 for s in sects.values() for f in s["fights"] if f["cap"])
    nr1 = sum(1 for s in sects.values() if s["r1"])
    ndbl = sum(1 for s in sects.values() if s["dbl"])
    nj = sum(1 for s in sects.values() for f in s["fights"] if f["venom_foe"])
    na = sum(1 for s in sects.values() for f in s["fights"] if f["dot"])
    ncy = sum(1 for s in sects.values() for f in s["fights"] if f["carry"])
    nt = sum(1 for s in sects.values() for f in s["fights"] if f.get("temp_n"))
    nbr = sum(1 for s in sects.values() for f in s["fights"] if f.get("breath_var"))
    no = sum(1 for s in sects.values() for f in s["fights"] if f.get("oneround"))
    n_dblU = sum(1 for s in sects.values() for f in s["fights"] if f.get("dblU"))
    n_trap = sum(1 for s in sects.values() for f in s["fights"] if f.get("trap") is not None)
    n_parry = sum(1 for s in sects.values() for f in s["fights"] if f.get("parry"))
    n_cap2ev = sum(1 for s in sects.values() for f in s["fights"] if f.get("cap2ev"))
    n_winbranch = sum(1 for s in sects.values() for f in s["fights"] if f.get("winbranch"))
    n_thresh = sum(1 for s in sects.values() for f in s["fights"] if f.get("thresh"))
    print(f"PARSE blocks={nb} knots={len(sects)} evAllow={ne} drain={nd} surprise={nf} capped={nc} r1={nr1} double={ndbl} venom_foe={nj} ally={na} carry={ncy} temp={nt} breath={nbr} oneround={no} doubleUncond={n_dblU} rntTrap={n_trap} parry={n_parry} cap2ev={n_cap2ev} winbranch={n_winbranch} thresh={n_thresh}")
    print(f"SANITY N={n} LW20v20:")
    for ratio in (-11, -8, -5, -3, -1, 0, 2, 4, 6, 8, 11):
        f = dict(ecs=10, eend=20, allow=0, ev0=0, immune=1, drain=0, free=0, cap=0, dot=0, venom_foe=0,
                 temp_delta=0, temp_n=0, breath_var=0, breath_drain=0, oneround=0)
        s0, rng, w, d, t, rs = dict(r1=False, r1b=False), random.Random(42 + ratio), 0, 0, 0, 0
        for _ in range(n):
            r, rn, _ = sim_fight(f, s0, 10 + ratio, 20, False, False, "fight", rng)
            rs += rn
            w += r == "win"
            d += r == "dead"
            t += r == "timeout"
        print(f"  ratio={ratio:+d} col={ratio_to_col(ratio)} win={w / n * 100:.1f} dead={d / n * 100:.1f} timeout={t} avgR={rs / n:.1f}")
    print(f"SECT nf flags[dbl/r1/bare/spear/pre/drain/free] fights[ecs/eend/allow/ev0/immune] low/mid/highWin evDead avgR (N={n}):")
    tot_t = 0
    midwin = {}
    evdead = {}
    for sid in sorted(sects):
        s = sects[sid]
        fl = f"{s['dbl'] or 0}/{int(s['r1'])}/{int(s['bare'])}/{int(s['spear'])}/{s['pre']}/{max([f['drain'] for f in s['fights']])}/{max([f['free'] for f in s['fights']])}"
        fg = " ".join(f"{f['ecs']}/{f['eend']}/{f['allow']}/{f['ev0']}/{f['immune']}" for f in s["fights"])
        lw, _, t1, _ = winrate(sid, low, "fight", n)
        tot_t += t1
        mw, _, t2, ar = winrate(sid, mid, "fight", n)
        tot_t += t2
        hw, _, t3, _ = winrate(sid, high, "fight", n)
        tot_t += t3
        midwin[sid] = mw
        ed = 0
        if any(f["allow"] for f in s["fights"]):
            _, ed, t4, _ = winrate(sid, mid, "evade", 1000)
            tot_t += t4
            evdead[sid] = ed
        print(f"  sect{sid} nf={len(s['fights'])} {fl} [{fg}] low={lw:.1f} mid={mw:.1f} high={hw:.1f} evDead={ed:.1f} avgR={ar:.1f}")
    print(f"DRAIN shield advantage N={n} mid+spear (no/yes mental ward):")
    for sid in sorted(s for s in sects if any(f["drain"] for f in sects[s]["fights"])):
        a, _, t1, _ = winrate(sid, mid, "fight", n, shield=False)
        tot_t += t1
        c, _, t2, _ = winrate(sid, mid, "fight", n, shield=True)
        tot_t += t2
        print(f"  sect{sid} no={a:.1f} yes={c:.1f} delta={c - a:+.1f}")
        if not c > a:
            fails.append(f"drain{sid}")
    sw = []
    if cfg.get("mc_check_sword", True):
        print(f"SWORD advantage N={n} mid (no/yes, cond-double+R1+uncond):")
        # B5 dblU excluded (uncond x2, 240/370 already 100% mid; +8 gives 0 delta, mean would fail).
        for sid in sorted(s for s in sects if sects[s]["dbl"] or sects[s]["r1"]):
            a, _, t1, _ = winrate(sid, mid, "fight", n, sword=False)
            tot_t += t1
            c, _, t2, _ = winrate(sid, mid, "fight", n, sword=True)
            tot_t += t2
            sw.append((c, a))
            print(f"  sect{sid} no={a:.1f} yes={c:.1f} delta={c - a:+.1f}")
            if not c >= a:
                fails.append(f"sword{sid}")
    sh = []
    if cfg.get("mc_check_shield", True):
        print(f"SHIELD advantage N={n} mid (no/yes Shield item +2, stacks bare/spear):")
        for sid in sorted(sects):
            a, _, t1, _ = winrate(sid, mid, "fight", n, shield_item=False)
            tot_t += t1
            c, _, t2, _ = winrate(sid, mid, "fight", n, shield_item=True)
            tot_t += t2
            sh.append((c, a))
            if c - a < -0.1 or c < a:
                print(f"  sect{sid} no={a:.1f} yes={c:.1f} delta={c - a:+.1f}")
            if not c >= a - 0.1:
                fails.append(f"shield{sid}")
        print(f"  SHIELD mean no={sum(a for _, a in sh) / len(sh):.1f} yes={sum(c for c, _ in sh) / len(sh):.1f}")
    helm = []
    if cfg.get("mc_check_helm", False):
        print(f"HELM advantage N={n} mid (no/yes SilverHelm item +2, stacks bare/spear):")
        for sid in sorted(sects):
            a, _, t1, _ = winrate(sid, mid, "fight", n, helm_item=False)
            tot_t += t1
            c, _, t2, _ = winrate(sid, mid, "fight", n, helm_item=True)
            tot_t += t2
            helm.append((c, a))
            if c - a < -0.1 or c < a:
                print(f"  sect{sid} no={a:.1f} yes={c:.1f} delta={c - a:+.1f}")
            if not c >= a - 0.1:
                fails.append(f"helm{sid}")
        print(f"  HELM mean no={sum(a for _, a in helm) / len(helm):.1f} yes={sum(c for c, _ in helm) / len(helm):.1f}")
    waist = []
    if cfg.get("mc_check_waist", False):
        print(f"WAIST advantage N={n} mid (no/yes Waistcoat +2 END):")
        for sid in sorted(sects):
            a, _, t1, _ = winrate(sid, mid, "fight", n, waist_item=False)
            tot_t += t1
            c, _, t2, _ = winrate(sid, mid, "fight", n, waist_item=True)
            tot_t += t2
            waist.append((c, a))
            if c - a < -0.1 or c < a:
                print(f"  sect{sid} no={a:.1f} yes={c:.1f} delta={c - a:+.1f}")
            if not c >= a - 0.1:
                fails.append(f"waist{sid}")
        print(f"  WAIST mean no={sum(a for _, a in waist) / len(waist):.1f} yes={sum(c for c, _ in waist) / len(waist):.1f}")
    allow = set(cfg.get("mc_allow_midlow", []))
    bad = {s: v for s, v in midwin.items() if v <= 5}
    print(f"ALLOW {sorted(allow)} FAILMID {sorted(bad)} " + " ".join(f"{s}={v:.1f}" for s, v in sorted(bad.items())))
    exp = cfg.get("mc_expect", {})
    for got, tag in ((nb, "blocks"), (len(sects), "knots"), (ne, "evAllow"), (nd, "drain"),
                     (nf, "surprise"), (nc, "capped"), (nr1, "r1"), (ndbl, "double"),
                     (nj, "venom_foe"), (na, "ally"), (ncy, "carry"),
                     (nt, "temp"), (nbr, "breath"), (no, "oneround"),
                     (n_dblU, "doubleUncond"), (n_trap, "rntTrap"), (n_parry, "parry"), (n_cap2ev, "cap2ev"), (n_winbranch, "winbranch"), (n_thresh, "thresh")):
        if tag in exp and got != exp[tag]:
            fails.append(f"{tag}={got}!={exp[tag]}")
    if cfg.get("mc_check_timeouts_zero", False) and tot_t != 0:
        fails.append(f"timeouts={tot_t}")
    if set(bad) - allow:
        fails.append(f"midLow={sorted(set(bad) - allow)}")
    if cfg.get("mc_check_evdead_zero", False) and any(v != 0 for v in evdead.values()):
        fails.append(f"evDead={[s for s, v in evdead.items() if v != 0]}")
    if sw and not sum(c for c, _ in sw) > sum(a for _, a in sw):
        fails.append("swordMean")
    if sh and not sum(c for c, _ in sh) > sum(a for _, a in sh):
        fails.append("shieldMean")
    if helm and not sum(c for c, _ in helm) > sum(a for _, a in helm):
        fails.append("helmMean")
    if waist and not sum(c for c, _ in waist) > sum(a for _, a in waist):
        fails.append("waistMean")
    print("ASSERT " + ("PASS" if not fails else f"FAIL {fails}"))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

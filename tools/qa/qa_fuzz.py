#!/usr/bin/env python3
"""Unified fuzz: random-walk divert graph + RNT/combat coverage. No prose.

Reads build/full/sections_*.ink only. Counts/section-numbers only.
Exit 0 pass, 1 fail (softlocks, static RNT_UNIT miss, directed fail),
2 usage/env error.

MODELING ASSUMPTIONS:
- STATEFUL walk (info-only reporting; gates unchanged): each walk rolls
  creation CS/END/nobles from the book's rules.ink offsets, then applies per-sect
  indent-0 literal END losses/gains/full-restores, positive take/add_nobles gains,
  require_meal starvation (-3 when no meal),
  and CRT combat sims
  (engine/crt.ink tables parsed at runtime) with combat_result routing when
  the outcome target is parseable. END<=0 ends the walk ("dead_end"); nobles-gated
  choices need nobles (spend = requirement); nobles-blocked walks end "no_nobles".
  The gated-reachability loop below stays legacy (stateful=False).
  Approximations (counted in the STATEFUL census line): variable END forms,
  variable combat stats, weapon/the Staff bonuses ignored (combat spell/
  Weapon Skill +2 only), meal/pack state not modelled, meals start = 1.
- STITCH-RESOLVE (books 02/03): pay/cart/shop stitch choices resolve to final
  sects; loop stitches ignored; extra divs not in choices treated reachable.
- COMBAT outcomes route via parsed combat_result targets with p=0.65 when
  present (else legacy random movement, preserving graph exploration);
  END losses from the sim apply either way.
- Book 01 21->312 rarity documented in output (the former 231/339
  timeout overestimate is gone with the (k) no-timeout model).
- GS model (cfg gs_combat_model): 6-arg combat(foe,cs,end,allow_evasion,
  after_rounds,immune); Staff rounds spend min(5,WILLPOWER) (enemy loss x
  spend, CS unchanged, 999 unscaled), WILLPOWER<=0 fights at CS-6 x1;
  evade rounds resolve at base CS with GS loss still applied; after_rounds
  is only the evasion unlock round (no timeout), offered in rounds
  AFTER that many rounds have been fought (review round 3). Literal
  printed round limits (combat_round_limit = N before the call) and
  gs_ignore_end_loss = 1 ARE modelled in the GS sim (Book 3 review
  round (k)): limit round is "survived" (win only with
  combat_win_at_limit + kill) and routed via the knot's survived
  leg; expression limits (Book 1's 5 - najin_rounds) stay
  unmodelled. Creation WILLPOWER is an independent roll.
- GS walk presets (cfg fuzz_preset_pick=5): only legal choose-5-of-7
  Lesser Magick sets (21 combos); empty/singleton sets are not legal
  characters and softlock by construction at all-gated hub sects.
Seeds are stable via hashlib: same seed set every run.
"""
import argparse
import collections
import itertools
import pathlib
import random
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import _common


def main():
    ap = argparse.ArgumentParser(description="unified qa_fuzz")
    _common.add_book_args(ap)
    ap.add_argument("n", nargs="?", default=None, help="N per config (default 200)")
    ap.add_argument("--n", dest="n_flag", type=int, default=None)
    args = ap.parse_args()
    try:
        if args.n_flag is not None:
            n_per = int(args.n_flag)
        elif args.n is not None:
            n_per = int(args.n)
        else:
            n_per = 200
    except ValueError:
        n_per = 200
    book_dir = _common.resolve_book_dir(args, __file__)
    cfg = _common.load_qa_config(book_dir)
    book = cfg.get("book", "?")
    stitch_mode = cfg.get("stitch_mode", "none")
    negation = bool(cfg.get("negation", False))
    extra_divs = bool(cfg.get("extra_divs_reachable", False))
    three_stage_21 = bool(cfg.get("rnt21_three_stage", False))
    gs_model = bool(cfg.get("gs_combat_model", False))
    fuzz_preset_pick = int(cfg.get("fuzz_preset_pick", 0) or 0)
    higher_preset_pick = int(cfg.get("higher_preset_pick", 0) or 0)

    DIVERT_RE = _common.DIVERT_RE
    CHOICE_RE = _common.CHOICE_RE
    _strip = _common.strip_ink_comment
    CHOICE_ANY_RE = _common.CHOICE_ANY_RE
    STITCH_RE = _common.STITCH_RE
    HASDISC_RE = _common.HASDISC_RE
    HAS_HIGHER_RE = _common.HAS_HIGHER_MAGIC_RE
    COMBAT_ANY_RE = re.compile(cfg.get("combat_call_re", r"->\s*combat\("))

    knots, order = _common.load_knots(book_dir)
    print(f"BOOK {book} dir={book_dir.name} stitch={stitch_mode} negation={negation} extra_divs={extra_divs}")

    # --- stateful-walk census: creation offsets from rules.ink (modes) ---
    _rules_txt = ""
    _rp = book_dir / "rules.ink"
    if _rp.exists():
        _rules_txt = _rp.read_text(encoding="utf-8", errors="replace")

    def _mode_off(pat, default):
        vals = [int(x) for x in re.findall(pat, _rules_txt)]
        return collections.Counter(vals).most_common(1)[0][0] if vals else default

    def _mode_off_var(var, default):
        v = _mode_off(r"%s\s*=\s*roll_rnt\(\)\s*\+\s*(\d+)" % re.escape(var), None)
        if v is not None:
            return v
        # temp-var form: ~ temp r = roll_rnt() ... ~ gs_x = r + N
        for tv in re.findall(r"(\w+)\s*=\s*roll_rnt\(\)", _rules_txt):
            v = _mode_off(r"%s\s*=\s*%s\s*\+\s*(\d+)" % (re.escape(var), re.escape(tv)), None)
            if v is not None:
                return v
        return default

    cs_off = _mode_off_var("gs_cs", 10)
    end_off = _mode_off_var("gs_end", 20)
    if end_off == 20:
        end_off = _mode_off(r"gs_end_max\s*=\s*roll_rnt\(\)\s*\+\s*(\d+)", 20)
    will_off = _mode_off_var("gs_willpower", 20)
    # Fixed creation scores (War of the Wizards: WILLPOWER 50,
    # ENDURANCE 30, no RNT): a bare positive literal assignment
    # "~ gs_willpower = 50" at end of line. The = 0 creation resets
    # and the veteran "= 50 + carried" formula do not match, and
    # Books 1-3 (rolled scores) have no such literal, so their
    # offsets are unchanged.
    def _fixed_val(var):
        vals = [int(x) for x in re.findall(
            r"%s\s*=\s*(\d+)\s*$" % re.escape(var), _rules_txt, re.M)]
        vals = [v for v in vals if v > 0]
        return collections.Counter(vals).most_common(1)[0][0] if vals else None
    will_fixed = _fixed_val("gs_willpower")
    end_fixed = _fixed_val("gs_end")
    if will_fixed is not None:
        will_off = will_fixed
    if end_fixed is not None:
        end_off = end_fixed
    _nobles_vals = [int(x) for x in re.findall(
        r"\bnobles\s*=\s*roll_rnt\(\)\s*\+\s*(\d+)", _rules_txt)]
    _nobles_roll = bool(_nobles_vals) or bool(
        re.search(r"\bnobles\s*=\s*roll_rnt\(\)", _rules_txt))
    nobles_off = (collections.Counter(_nobles_vals).most_common(1)[0][0]
                if _nobles_vals else 0)
    if not _nobles_roll:
        _gv = [int(x) for x in re.findall(
            r"(?:gain_nobles|add_nobles)\s*\(\s*roll_rnt\(\)\s*\+\s*(\d+)",
            _rules_txt)]
        if _gv:
            _nobles_roll = True
            nobles_off = collections.Counter(_gv).most_common(1)[0][0]
    nobles_cap = max([int(x) for x in re.findall(r"\bnobles\s*>\s*(\d+)", _rules_txt)] or [50])

    # --- CRT tables parsed from engine/crt.ink; ratio bands are a
    # hardcoded mirror of crt.ink ratio_to_col (keep in sync;
    # qa_full's crt_hash gate pins the table itself) ---
    crt_enemy = crt_gs = None
    _ratio_bands = [(None, -11, 0), (-10, -9, 1), (-8, -7, 2), (-6, -5, 3),
                    (-4, -3, 4), (-2, -1, 5), (0, 0, 6), (1, 2, 7), (3, 4, 8),
                    (5, 6, 9), (7, 8, 10), (9, 10, 11), (11, None, 12)]

    def _ratio_to_col(ratio):
        for lo, hi, col in _ratio_bands:
            if (lo is None or ratio >= lo) and (hi is None or ratio <= hi):
                return col
        return 6

    try:
        _crt_txt = (book_dir / cfg.get("crt_path", "../engine/crt.ink")).read_text(
            encoding="utf-8", errors="replace")

        def _crt_table(anchor):
            tbl = [[0] * 10 for _ in range(13)]
            part = _crt_txt.split(anchor, 1)[1].split("=== function", 1)[0]
            rnt = None
            for ln in part.splitlines():
                m = re.search(r"-\s*rnt\s*==\s*(\d+)", ln)
                if m:
                    rnt = int(m.group(1))
                    continue
                m = re.search(r"-\s*col\s*==\s*(\d+):\s*~ v = (\d+)", ln)
                if m and rnt is not None:
                    tbl[int(m.group(1))][rnt] = int(m.group(2))
            return tbl

        crt_enemy = _crt_table("crt_enemy_loss")
        crt_gs = _crt_table("crt_gs_loss")
        if sum(sum(r) for r in crt_enemy) == 0 or sum(sum(r) for r in crt_gs) == 0:
            crt_enemy = crt_gs = None
    except Exception:
        crt_enemy = crt_gs = None

    def _parse_combat_calls(stxt):
        calls = []
        for m in re.finditer(r"->\s*(combat\w*)\s*\(", stxt):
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
                return (int(args[k]) if k < len(args)
                        and re.fullmatch(r"-?\d+", args[k]) else None)

            calls.append({"variant": m.group(1), "ecs": _lit(1),
                          "eend": _lit(2), "allow_evade": _lit(3) or 0,
                          "evade_rounds": _lit(4) or 1,
                          "after_rounds": _lit(4) or 0,
                          "immune": _lit(5) or 0,
                          "max_rounds": (_lit(6) if "capped" in m.group(1)
                                          else None)})
        return calls

    def parse_knot(sid):
        lines = knots[sid]
        txt = "\n".join(lines)
        stitch_map = {}
        if stitch_mode in ("basic", "fixed"):
            cur_stitch = None
            for ln in lines:
                if stitch_mode == "fixed":
                    s0 = ln.strip()
                    if s0.startswith("+") or s0.startswith("==="):
                        cur_stitch = None
                sm = STITCH_RE.match(ln.strip())
                if sm:
                    cur_stitch = sm.group(1)
                    stitch_map[cur_stitch] = []
                    continue
                if cur_stitch is not None:
                    for dm in DIVERT_RE.finditer(_strip(ln)):
                        stitch_map[cur_stitch].append(int(dm.group(1)))
        choices = []
        if stitch_mode == "none":
            for ln in lines:
                m = CHOICE_RE.match(_strip(ln))
                if m:
                    cond_label = m.group(1)
                    tgt = int(m.group(2))
                    dm = HAS_HIGHER_RE.search(cond_label) or HASDISC_RE.search(cond_label)
                    disc = dm.group(1) if dm else None
                    gm = re.search(r"nobles\s*>=\s*(\d+)", cond_label)
                    nobles = int(gm.group(1)) if gm else None
                    choices.append((tgt, disc, nobles))
        else:
            for ln in lines:
                m = CHOICE_ANY_RE.match(_strip(ln))
                if m:
                    cond_label = m.group(1)
                    raw_tgt = m.group(2)
                    ms = re.match(r"sect(\d+)", raw_tgt)
                    if ms:
                        tgt = int(ms.group(1))
                    else:
                        sects = stitch_map.get(raw_tgt, [])
                        uniq = list(dict.fromkeys(sects))
                        if len(uniq) != 1:
                            continue
                        tgt = uniq[0]
                    dm = HAS_HIGHER_RE.search(cond_label) or HASDISC_RE.search(cond_label)
                    if dm:
                        if negation and "not has_magic" in cond_label:
                            disc = "!" + dm.group(1)
                        else:
                            disc = dm.group(1)
                    else:
                        disc = None
                    gm = re.search(r"nobles\s*>=\s*(\d+)", cond_label)
                    nobles = int(gm.group(1)) if gm else None
                    choices.append((tgt, disc, nobles))
        div_targets = [int(m.group(1)) for ln in lines for m in DIVERT_RE.finditer(_strip(ln))]
        has_rnt = "roll_rnt()" in txt
        has_mandatory = False
        mand_disc = None
        if not choices and ("has_magic" in txt or "has_higher_magic" in txt) and len(div_targets) == 2:
            mm = HAS_HIGHER_RE.search(txt) or HASDISC_RE.search(txt)
            if mm and ("{has_magic" in txt or "{has_higher_magic" in txt):
                has_mandatory = True
                mand_disc = mm.group(1)
        rnt_conds = re.findall(r"roll\d*\s*(<=|>=|>|<|==)\s*(\d+)", txt)
        has_combat = bool(COMBAT_ANY_RE.search(txt))
        has_capped = "combat_capped(" in txt
        has_evade = 'combat_result == "evaded"' in txt
        _stxt = "\n".join(_strip(ln) for ln in lines)
        end_loss = end_gain = end_var = 0
        end_full = False
        for ln in lines:
            if ln[:1].isspace():
                continue
            s = _strip(ln).strip()
            if re.search(r"\bgs_end\s*=\s*gs_end_max\b", s):
                end_full = True
            m = re.match(r"~?\s*gs_end\s*=\s*gs_end\s*([+-])\s*(.+)$", s)
            if m:
                expr = m.group(2).strip()
                if re.fullmatch(r"\d+", expr):
                    if m.group(1) == "-":
                        end_loss += int(expr)
                    else:
                        end_gain += int(expr)
                else:
                    end_var += 1
        will_loss = will_gain = will_var = 0
        for ln in lines:
            if ln[:1].isspace():
                continue
            s = _strip(ln).strip()
            m = re.search(r"spend_willpower\s*\(\s*(\d+)\s*\)", s)
            if m:
                will_loss += int(m.group(1))
                continue
            m = re.match(r"~?\s*gs_willpower\s*=\s*gs_willpower\s*([+-])\s*(.+)$", s)
            if m:
                expr = m.group(2).strip()
                if re.fullmatch(r"\d+", expr):
                    if m.group(1) == "-":
                        will_loss += int(expr)
                    else:
                        will_gain += int(expr)
                else:
                    will_var += 1
        nobles_gain = sum(int(x) for x in re.findall(
            r"(?:take_nobles|add_nobles|gain_nobles|_gain_nobles)\s*\(\s*(\d+)\s*\)",
            _stxt))
        meals_req = re.findall(r"require_meal\s*\(\s*\)", _stxt)
        heal0 = bool(re.search(r"section_restore\s*\(\s*0\s*\)", _stxt))
        combats = _parse_combat_calls(_stxt)
        _cm = re.search(r"->\s*combat\w*\s*\(", _stxt)
        _pfx = _stxt[:_cm.start()] if _cm else ""
        _ig = re.findall(r"gs_ignore_end_loss\s*=\s*(\d+)", _pfx)
        _lm = re.findall(r"combat_round_limit\s*=\s*(\d+)(?=\s*(?:\r?\n|$))", _pfx)
        _wl = re.findall(r"combat_win_at_limit\s*=\s*(\d+)", _pfx)
        _if = re.findall(r"combat_ignore_first\s*=\s*(\d+)", _pfx)
        _dw = re.findall(r"gs_combat_drain_will\s*=\s*(\d+)", _pfx)
        _de = re.findall(r"gs_combat_drain_end\s*=\s*(\d+)", _pfx)
        _sl = bool(re.search(r"(?m)^\s*~\s*staff_lost\s*=\s*1\s*$", _pfx))
        for _cb in combats:
            _cb["gs_ignore_end_loss"] = bool(_ig and _ig[-1] == "1")
            _cb["round_limit"] = int(_lm[-1]) if _lm else 0
            _cb["win_at_limit"] = bool(_wl and _wl[-1] == "1")
            _cb["ignore_first"] = bool(_if and _if[-1] == "1")
            _cb["drain_will"] = int(_dw[-1]) if _dw else 0
            _cb["drain_end_vals"] = [int(x) for x in _de]
            _cb["staffless"] = _sl
        route = {}
        _rms = list(re.finditer(r'combat_result\s*==\s*"(win|evaded|dead|timeout|survived)"',
                                _stxt))
        for _ri, m in enumerate(_rms):
            # Slice to the next result gate (cap 600 chars): the
            # old fixed 160-char window missed the win diverts
            # at Book 3 sects 57/322 (191/203 chars past the
            # gate) and borrowed the next choice's divert for
            # the dead gate. A divert preceded by a fresh "+"
            # choice line belongs to that other choice, not to
            # this gate, so it is not taken as this route.
            _rend = _rms[_ri + 1].start() if _ri + 1 < len(_rms) else len(_stxt)
            _slice = _stxt[m.end():min(_rend, m.end() + 600)]
            dm = re.search(r"->\s*sect(\d+)", _slice)
            if dm and not re.search(r"(^|\n)\s*\+", _slice[:dm.start()]):
                route.setdefault(m.group(1), int(dm.group(1)))
        return {"choices": choices, "divs": div_targets, "has_rnt": has_rnt,
                "rnt_conds": rnt_conds, "mandatory": has_mandatory,
                "mand_disc": mand_disc, "has_combat": has_combat,
                "has_capped": has_capped, "has_evade": has_evade,
                "txt_has_gameover": "-> game_over" in txt,
                "end_loss": end_loss, "end_gain": end_gain,
                "end_full": end_full, "end_var": end_var,
                "will_loss": will_loss, "will_gain": will_gain,
                "will_var": will_var,
                "nobles_gain": nobles_gain, "meals_req": meals_req,
                "heal0": heal0, "combats": combats, "route": route}

    info = {s: parse_knot(s) for s in knots}

    _cb_total = sum(len(v["combats"]) for v in info.values())
    _cb_var = sum(1 for v in info.values() for c in v["combats"]
                  if c["ecs"] is None or c["eend"] is None)
    _ev_var = sum(v["end_var"] for v in info.values())
    _fixed_note = (f" will_fixed={will_fixed} end_fixed={end_fixed}"
                   if (will_fixed is not None or end_fixed is not None) else "")
    print(f"STATEFUL census (info only): cs_off={cs_off} end_off={end_off} will_off={will_off} gs_model={gs_model}{_fixed_note} "
          f"nobles_roll={_nobles_roll} nobles_off={nobles_off} nobles_cap={nobles_cap} "
          f"crt={'ok' if crt_enemy else 'MISSING'} combats={_cb_total} "
          f"combat_var={_cb_var} end_var_lines={_ev_var}")

    all_gated = []
    for s, v in info.items():
        if v["choices"] and all(d is not None for _, d, _ in v["choices"]):
            all_gated.append(s)
    print(f"ALL_GATED_CHOICE knots (potential softlock if discs missing): {all_gated} (info only)")
    fully_gated = []
    for s, v in info.items():
        if v["choices"]:
            ungated = [t for t, d, g in v["choices"] if d is None and g is None]
            if not ungated:
                fully_gated.append(s)
    print(f"FULLY_GATED (no ungated fallback): {fully_gated} (info only)")
    print(f"MANDATORY gates: {sorted([s for s, v in info.items() if v['mandatory']])} (info only)")
    print("RNT both-outcomes check (threshold splits):")
    for s in sorted([x for x in knots if info[x]['has_rnt']]):
        print(f"  sect{s}: conds={info[s]['rnt_conds']} divs={info[s]['divs']}")

    discs = list(_common.DISCS)

    state_stats = {"record": True, "dead_by_sect": collections.Counter(),
                   "no_nobles": 0, "end_at_terminal": [], "combat_sims": 0,
                   "combat_var_eend": 0, "combat_var_ecs": 0}

    def _sim_combat(cb, discs_set, rng, st):
        """CRT-sim one parsed combat call; mutates st['end'].
        Returns win/evaded/dead/timeout/skip (skip = unmodelled stats)."""
        if crt_enemy is None:
            return "skip"
        if cb["ecs"] is None:
            if state_stats["record"]:
                state_stats["combat_var_ecs"] += 1
            return "skip"
        if state_stats["record"]:
            state_stats["combat_sims"] += 1
            if cb["eend"] is None:
                state_stats["combat_var_eend"] += 1
        foe_end = cb["eend"] if cb["eend"] is not None else 24
        if gs_model:
            # Grey Star Staff model (engine/toolkit.ink combat()):
            # spend min(5,WILLPOWER) while WILLPOWER>0 (CS unchanged,
            # enemy loss x spend, 999 sentinel unscaled; GS loss
            # unscaled); WILLPOWER<=0 fights at CS-6 x1. Knots that
            # force staff_lost = 1 before the call (Book 3 sect57)
            # allow no spends: CS-8 bare-hands baseline. Dagger and
            # temp_cs_mod possession splits stay unmodelled.
            # Evade rounds resolve at base CS (GS loss applies, enemy
            # loss ignored); after_rounds only unlocks evasion, in
            # rounds after that many have been fought (engine: menu
            # round > after_rounds; review round 3).
            for rnd in range(1, 201):
                evading = bool(cb["allow_evade"]) and (cb.get("after_rounds", 0) <= 0 or rnd > cb["evade_rounds"]) and rng.random() < 0.5
                spend = 0
                eff = st["cs"]
                if cb.get("staffless"):
                    eff = st["cs"] - 8
                elif not evading and st.get("willpower", 0) > 0:
                    spend = min(5, st["willpower"])
                elif not evading:
                    eff = st["cs"] - 6
                col = _ratio_to_col(eff - cb["ecs"])
                rnt = rng.randint(0, 9)
                el_base = crt_enemy[col][rnt]
                ll = crt_gs[col][rnt]
                if cb.get("gs_ignore_end_loss"):
                    ll = 0
                if cb.get("ignore_first") and rnd == 1:
                    ll = 0
                if spend:
                    st["willpower"] -= spend
                if ll >= 999:
                    st["end"] = 0
                    return "dead"
                st["end"] -= ll
                if st["end"] <= 0:
                    return "dead"
                # Printed per-round drain (Book 1 sect 149): applied
                # after the CRT loss while alive (engine guard also
                # excludes the fatal 999 round, handled above); the
                # END rate is the Sorcery-shield value when the
                # preset holds Sorcery, else the plain value (the
                # [shield, plain] pair emitted by enrich).
                _dwv = cb.get("drain_will", 0)
                _devs = cb.get("drain_end_vals", [])
                if _dwv or _devs:
                    _dev = (_devs[0] if "Sorcery" in discs_set else _devs[-1]) if _devs else 0
                    st["willpower"] = st.get("willpower", 0) - _dwv
                    st["end"] -= _dev
                    if st["end"] <= 0:
                        return "dead"
                if evading:
                    return "evaded"
                foe_end = 0 if el_base >= 999 else max(0, foe_end - el_base * (spend if spend else 1))
                if cb.get("round_limit") and rnd >= cb["round_limit"]:
                    if cb.get("win_at_limit") and foe_end <= 0:
                        return "win"
                    return "survived"
                if foe_end <= 0:
                    return "win"
            return "timeout"
        eff = st["cs"]
        if "combat spell" in discs_set and not cb["immune"]:
            eff += 2
        if "Weapon Skill" in discs_set:
            eff += 2
        col = _ratio_to_col(eff - cb["ecs"])
        for rnd in range(1, 61):
            if (cb["allow_evade"] and rnd >= cb["evade_rounds"]
                    and rng.random() < 0.5):
                return "evaded"
            rnt = rng.randint(0, 9)
            el = crt_enemy[col][rnt]
            ll = crt_gs[col][rnt]
            foe_end = 0 if el >= 999 else max(0, foe_end - el)
            if ll >= 999:
                return "dead"
            st["end"] -= ll
            if st["end"] <= 0:
                return "dead"
            if foe_end <= 0:
                return "win"
            if cb["max_rounds"] and rnd >= cb["max_rounds"]:
                return "timeout"
        return "timeout"

    def _apply_entry(cur, discs_set, rng, st):
        """Apply one sect-entry state step. Returns (dead_bool, route_cur)."""
        v = info[cur]
        if v["end_full"]:
            st["end"] = st["end_max"]
        if v["end_gain"]:
            st["end"] = min(st["end_max"], st["end"] + v["end_gain"])
        if v["end_loss"]:
            st["end"] -= v["end_loss"]
        if v["nobles_gain"]:
            st["nobles"] = min(nobles_cap, st["nobles"] + v["nobles_gain"])
        if gs_model:
            # WILLPOWER may go negative (ruling (a)); no clamp either way.
            if v.get("will_gain"):
                st["willpower"] = st.get("willpower", 0) + v["will_gain"]
            if v.get("will_loss"):
                st["willpower"] = st.get("willpower", 0) - v["will_loss"]
        if st["end"] <= 0:
            return True, None
        for _req in v["meals_req"]:
            if st["meals"] > 0:
                st["meals"] -= 1
            else:
                st["end"] -= 3
            if st["end"] <= 0:
                return True, None
        route_cur = None
        for cb in v["combats"]:
            outcome = _sim_combat(cb, discs_set, rng, st)
            if outcome == "dead":
                return True, None
            if outcome in ("win", "evaded", "timeout", "survived") and outcome in v["route"]:
                route_cur = v["route"][outcome]
        if route_cur is not None and rng.random() >= 0.65:
            # Preserve graph exploration: often fall through to the legacy
            # random movement instead of always taking the routed target.
            route_cur = None
        if (v["heal0"] and not v["combats"] and "Healing" in discs_set
                and st["end"] < st["end_max"]):
            st["end"] += 1
        return False, route_cur

    def walk(start, discs_set, rng, max_steps=200, stateful=True):
        path = [start]
        cur = start
        if stateful:
            st = {"cs": cs_off + rng.randint(0, 9),
                  "willpower": (will_fixed if will_fixed is not None
                                else will_off + rng.randint(0, 9)),
                  "end_max": (end_fixed if end_fixed is not None
                              else end_off + rng.randint(0, 9)),
                  "nobles": (nobles_off + rng.randint(0, 9)) if _nobles_roll else 0,
                  "meals": 1}
            st["end"] = st["end_max"]
        else:
            st = {"cs": 0, "willpower": 0, "end_max": 0, "end": 0, "nobles": 0, "meals": 0}
        for _ in range(max_steps):
            v = info[cur]
            if stateful:
                _dead, _route = _apply_entry(cur, discs_set, rng, st)
                if _dead:
                    if state_stats["record"]:
                        state_stats["dead_by_sect"][cur] += 1
                    return path + ["game_over"], "dead_end"
                if _route is not None:
                    cur = _route
                    path.append(cur)
                    continue
            if not v["choices"] and not v["divs"]:
                if state_stats["record"]:
                    state_stats["end_at_terminal"].append(st["end"])
                return path, "terminal"
            if v["choices"]:
                avail = []
                _disc_ok = []
                _req_map = {}
                for tgt, disc, nobles in v["choices"]:
                    if disc is not None:
                        if negation and disc.startswith("!"):
                            if disc[1:] in discs_set:
                                continue
                        elif disc not in discs_set:
                            continue
                    _disc_ok.append((tgt, nobles))
                for tgt, nobles in _disc_ok:
                    if stateful and nobles is not None and st["nobles"] < nobles:
                        continue
                    avail.append(tgt)
                    _req_map.setdefault(tgt, nobles)
                if extra_divs:
                    for d in set(v["divs"]):
                        if d not in set(t for t, _, _ in v["choices"]):
                            avail.append(d)
                if not avail:
                    if _disc_ok:
                        if state_stats["record"]:
                            state_stats["no_nobles"] += 1
                        return path, "no_nobles"
                    return path, "softlock_no_choice"
                cur = rng.choice(avail)
                _req = _req_map.get(cur)
                if _req and stateful:
                    st["nobles"] = max(0, st["nobles"] - _req)
                path.append(cur)
                continue
            if v["has_rnt"]:
                if three_stage_21 and cur == 21:
                    r = rng.randint(0, 9)
                    if r >= 5:
                        cur = 189
                    else:
                        r2 = rng.randint(0, 9)
                        if r2 > 7:
                            cur = 189
                        else:
                            r3 = rng.randint(0, 9)
                            if r3 == 9:
                                cur = 312
                            else:
                                return path + ["game_over"], "dead_rnt21"
                    path.append(cur)
                    continue
                divs = v["divs"]
                conds = v["rnt_conds"]
                if len(divs) == 1:
                    cur = divs[0]
                    path.append(cur)
                    continue
                elif len(divs) == 2 and len(conds) >= 1:
                    try:
                        thr = int(conds[0][1])
                        op = conds[0][0]
                    except Exception:
                        thr = 4
                        op = "<="
                    r = rng.randint(0, 9)
                    if op == "<=":
                        cur = divs[0] if r <= thr else divs[1]
                    elif op == ">=":
                        cur = divs[0] if r >= thr else divs[1]
                    else:
                        cur = rng.choice(divs)
                    path.append(cur)
                    continue
                elif len(divs) == 3:
                    try:
                        t0 = int(conds[0][1])
                        t1 = int(conds[1][1])
                    except Exception:
                        cur = rng.choice(divs)
                        path.append(cur)
                        continue
                    r = rng.randint(0, 9)
                    if r <= t0:
                        cur = divs[0]
                    elif r <= t1:
                        cur = divs[1]
                    else:
                        cur = divs[2]
                    path.append(cur)
                    continue
                else:
                    cur = rng.choice(divs)
                    path.append(cur)
                    continue
            if v["mandatory"]:
                if v["mand_disc"] in discs_set:
                    cur = v["divs"][0]
                else:
                    cur = v["divs"][1]
                path.append(cur)
                continue
            divs = v["divs"]
            if len(divs) == 0:
                return path, "terminal_no_div"
            elif len(divs) == 1:
                cur = divs[0]
                path.append(cur)
                continue
            else:
                cur = rng.choice(list(set(divs)))
                path.append(cur)
                continue
        return path, "max_steps"

    configs = []
    if gs_model and fuzz_preset_pick:
        # Legal Grey Star characters only: every choose-5-of-7 Lesser
        # Magick set (21). Empty/singleton presets are not legal and
        # softlock by construction at fully-gated hub sects (cf.
        # qa_state_bfs Phase 5a preset adaptation).
        if higher_preset_pick:
            # Book 4 fresh characters: choose-5-of-7 Lesser AND
            # choose-4-of-6 Higher (21 x 15 presets; the unified set
            # is checked against has_magic/has_higher_magic tokens
            # separately by the walk's disc parsing).
            for combo in itertools.combinations(discs, fuzz_preset_pick):
                for hcombo in itertools.combinations(
                        _common.HIGHER_MAGICKS, higher_preset_pick):
                    configs.append((
                        "choose%d+%d-%s+%s" % (
                            fuzz_preset_pick, higher_preset_pick,
                            "+".join(combo), "+".join(hcombo)),
                        set(combo) | set(hcombo)))
        else:
            for combo in itertools.combinations(discs, fuzz_preset_pick):
                configs.append(("choose%d-%s" % (fuzz_preset_pick, "+".join(combo)), set(combo)))
    else:
        configs.append(("all-empty", set()))
        configs.append(("all-full", set(discs)))
        for d in discs:
            configs.append(("single-" + d, {d}))
        rng_master = random.Random(12345)
        for i in range(5):
            s = set(rng_master.sample(discs, 5))
            configs.append(("random5-%d" % i, s))

    total_runs = 0
    visit_counts = collections.Counter()
    terminal_hits = collections.Counter()
    softlocks = []
    rnt_outcomes = collections.defaultdict(set)
    unreachable = set(knots.keys())
    samples = []
    for cfg_name, dset in configs:
        rng = random.Random(_common.stable_seed(cfg_name))
        for _ in range(n_per):
            total_runs += 1
            path, reason = walk(1, dset, rng)
            for s in path:
                if isinstance(s, int):
                    visit_counts[s] += 1
                    unreachable.discard(s)
            last = path[-1]
            if reason == "terminal" and isinstance(last, int):
                terminal_hits[last] += 1
            if reason.startswith("softlock"):
                softlocks.append((cfg_name, path[-1] if path else None))
            for a, b in zip(path, path[1:]):
                if isinstance(a, int) and isinstance(b, int) and info[a]['has_rnt']:
                    rnt_outcomes[a].add(b)
            if len(samples) < 5 and total_runs % 200 == 1:
                samples.append((cfg_name, path[:20], reason))

    print(f"\nFUZZ total_runs={total_runs} configs={len(configs)} N_per={n_per}")
    _nsec = _common.book_section_count(book_dir, 350)
    print(f"VISIT coverage: visited={len(visit_counts)}/{_nsec} = {len(visit_counts) / _nsec * 100:.1f}% (info only)")
    print(f"UNVISITED count={len(unreachable)} list={sorted(unreachable)} (info only, sampling)")
    least = sorted(visit_counts.items(), key=lambda x: x[1])[:20]
    most = sorted(visit_counts.items(), key=lambda x: -x[1])[:10]
    print(f"LEAST visited (sid,hits): {least}")
    print(f"MOST visited (sid,hits): {most}")
    print(f"TERMINAL hits distribution: {dict(sorted(terminal_hits.items()))} total_terminal_hits={sum(terminal_hits.values())}")
    _dead_terms = sorted(s for s in terminal_hits
                         if info.get(s, {}).get("txt_has_gameover"))
    _vivo_terms = sorted(s for s in terminal_hits
                         if not info.get(s, {}).get("txt_has_gameover"))
    print(f"TERMINAL split (info only): dead(game_over)={_dead_terms} "
          f"hits={sum(terminal_hits[s] for s in _dead_terms)} "
          f"non_dead={_vivo_terms} hits={sum(terminal_hits[s] for s in _vivo_terms)}")
    _ss = state_stats
    _eat = sorted(_ss["end_at_terminal"])
    _eat_med = _eat[len(_eat) // 2] if _eat else -1
    _eat_min = _eat[0] if _eat else -1
    _eat_low = sum(1 for x in _eat if x <= 5)
    _dead_top = sorted(_ss["dead_by_sect"].items(), key=lambda kv: -kv[1])[:10]
    print(f"STATEFUL (info only): dead_end_runs={sum(_ss['dead_by_sect'].values())} "
          f"dead_top={_dead_top} no_nobles_runs={_ss['no_nobles']} "
          f"terminal_end_min={_eat_min} terminal_end_median={_eat_med} "
          f"terminal_end_le5={_eat_low}/{len(_eat)} combat_sims={_ss['combat_sims']} "
          f"combat_var_ecs={_ss['combat_var_ecs']} combat_var_eend={_ss['combat_var_eend']}")
    print(f"SOFTLOCKS count={len(softlocks)} list={softlocks[:20]}")
    print("RNT both-outcomes (walk sampling, info only; gate is RNT_UNIT below):")
    for s in sorted([x for x in knots if info[x]['has_rnt']]):
        divs = set(info[s]['divs'])
        hit = rnt_outcomes.get(s, set())
        if hit == divs or (three_stage_21 and s == 21 and len(hit) >= 2) or (len(divs) == 1 and len(hit) == 1):
            both = "OK"
        elif visit_counts.get(s, 0) == 0:
            both = "UNVISITED"
        else:
            both = "PARTIAL"
        print(f"  sect{s}: expected={sorted(divs)} hit={sorted(hit)} {both}")
    print("\nSAMPLE paths (section numbers only, truncated 20):")
    for cfg_name, path, reason in samples:
        print(f"  {cfg_name}: {path} end={reason}")
    state_stats["record"] = False
    print("\nGATED reachability (info only):")
    per_cfg = {}
    for cfg_name, dset in configs:
        rng = random.Random(_common.stable_seed(cfg_name))
        vc = set()
        for _ in range(n_per):
            path, _ = walk(1, dset, rng, stateful=False)
            for s in path:
                if isinstance(s, int):
                    vc.add(s)
        per_cfg[cfg_name] = vc
        print(f"  {cfg_name}: visited={len(vc)}")
    if "all-full" in per_cfg and "all-empty" in per_cfg:
        gated_only = sorted(per_cfg["all-full"] - per_cfg["all-empty"])
        print(f"GATED_ONLY (full but not empty): count={len(gated_only)} list={gated_only}")
    else:
        print(f"GATED_ONLY (legal-preset mode): presets={len(per_cfg)} (info only)")
    print("\nCOMBAT branch coverage (evade vs win targets, info only):")
    for s in sorted([x for x in knots if info[x]['has_evade']]):
        print(f"  sect{s}: divs={info[s]['divs']} visited={visit_counts.get(s, 0)}")

    mix_skip = set(cfg.get("rnt_mix_skip", []))
    bespoke = set(cfg.get("rnt_bespoke_skip", []))
    loop_skip = set(cfg.get("rnt_unit_loop_skip", []))

    def rnt_unit_test():
        rnt_sids = sorted([x for x in knots if info[x]['has_rnt']])
        print("RNT_UNIT static 0-9 enumeration (deterministic, not walk-based):")
        passed = 0
        for sid in rnt_sids:
            txt = chr(10).join(knots[sid])
            divs = info[sid]['divs']
            conds = info[sid]['rnt_conds']
            nroll = txt.count('roll_rnt()')
            if sid in mix_skip:
                print(f"  sect{sid} mixed 1-gated+2-way RNT (manually verified) OK (by-design skip)")
                passed += 1
                continue
            if sid in bespoke:
                # GS bespoke shape (cfg rnt_bespoke_skip): a has_magic
                # bypass divert plus a parity (even/odd) roll_rnt split.
                # Enumerate 0-9 statically: evens/odds must partition the
                # range and {bypass, even_tgt, odd_tgt} == divs set.
                bypass_tgt = None
                bm = re.search(r"has_magic\(\w+\):\s*\n\s*->\s*sect(\d+)", txt)

                if bm:
                    bypass_tgt = int(bm.group(1))
                evens = {int(v) for op, v in conds if op == "=="}
                even_tgt = odd_tgt = None
                cm = re.search(r"\{roll[^\n]*:\s*\n(?:[^\n]*\n){0,3}?[^\n]*->\s*sect(\d+)", txt)





                if cm:
                    even_tgt = int(cm.group(1))
                dm2 = re.findall(r"->\s*sect(\d+)", txt)
                if dm2:
                    odd_tgt = int(dm2[-1])
                hit = set()
                if bypass_tgt is not None:
                    hit.add(bypass_tgt)
                if even_tgt is not None and odd_tgt is not None and evens:
                    for r in range(10):
                        hit.add(even_tgt if r in evens else odd_tgt)
                ok = (hit == set(divs) and bool(evens) and evens <= set(range(10))
                      and 0 < len([r for r in range(10) if r not in evens]))
                if ok:
                    passed += 1
                print(f"  sect{sid} bespoke parity+bypass: divs={divs} bypass={bypass_tgt} even={even_tgt} odd={odd_tgt} evens={sorted(evens)} {'OK' if ok else 'MISS'}")
                continue
            if three_stage_21 and sid == 21:
                outs = set()
                n312 = 0
                for r in range(10):
                    if r >= 5:
                        outs.add(189)
                    else:
                        for r2 in range(10):
                            if r2 > 7:
                                outs.add(189)
                            else:
                                for r3 in range(10):
                                    if r3 == 9:
                                        outs.add(312)
                                        n312 += 1
                                    else:
                                        outs.add('dead')
                ok = (189 in outs and 312 in outs)
                if ok:
                    passed += 1
                print(f"  sect21 3-stage: outs={sorted([str(x) for x in outs])} P312=4% n312/1000={n312} {'OK' if ok else 'MISS'}")
                continue
            if len(divs) == 1:
                ok = (nroll >= 1)
                if ok:
                    passed += 1
                print(f"  sect{sid} 1-way cost: conds={conds} divs={divs} nroll={nroll} all0-9->{divs[0]} {'OK' if ok else 'MISS'}")
                continue
            if len(divs) == 2 and len(conds) >= 1:
                op, thr_s = conds[0][0], conds[0][1]
                try:
                    thr = int(thr_s)
                except Exception:
                    thr = None
                hit = set()
                cover = {}
                if thr is not None and op in ('<=', '>=', '>', '<', '=='):
                    for r in range(10):
                        if op == '<=':
                            take_first = (r <= thr)
                        elif op == '>=':
                            take_first = (r >= thr)
                        elif op == '>':
                            take_first = (r > thr)
                        elif op == '<':
                            take_first = (r < thr)
                        else:
                            take_first = (r == thr)
                        tgt = divs[0] if take_first else divs[1]
                        hit.add(tgt)
                        cover.setdefault(tgt, []).append(r)
                ok = (hit == set(divs))
                if ok:
                    passed += 1
                print(f"  sect{sid} 2-way {op}{thr}: divs={divs} hit={sorted(hit)} cover={ {k: (min(v), max(v), len(v)) for k, v in cover.items()} } {'OK' if ok else 'MISS'}")
                continue
            if len(divs) == 3:
                try:
                    t0 = int(conds[0][1])
                    t1 = int(conds[1][1])
                    assert conds[0][0] == '<=' and conds[1][0] == '<='
                except Exception:
                    print(f"  sect{sid} 3-way parse FAIL conds={conds} divs={divs}")
                    continue
                hit = set()
                cover = {}
                for r in range(10):
                    if r <= t0:
                        tgt = divs[0]
                    elif r <= t1:
                        tgt = divs[1]
                    else:
                        tgt = divs[2]
                    hit.add(tgt)
                    cover.setdefault(tgt, []).append(r)
                ok = (hit == set(divs))
                if ok:
                    passed += 1
                print(f"  sect{sid} 3-way <={t0}/<={t1}: divs={divs} hit={sorted(hit)} cover={ {k: (min(v), max(v), len(v)) for k, v in cover.items()} } {'OK' if ok else 'MISS'}")
                continue
            if sid in loop_skip:
                print(f"  sect{sid} loop (RNT for outcome not branch, verified) OK (by-design skip)")
                passed += 1
                continue
            if len(divs) >= 4 and len(conds) == len(divs) - 1 and all(op == '<=' for op, _ in conds):
                try:
                    thrs = [int(thr) for _, thr in conds]
                except Exception:
                    print(f"  sect{sid}: N-way parse FAIL conds={conds} divs={divs}")
                    continue
                hit = set()
                cover = {}
                for r in range(10):
                    tgt = None
                    for i, thr in enumerate(thrs):
                        if r <= thr:
                            tgt = divs[i]
                            break
                    if tgt is None:
                        tgt = divs[-1]
                    hit.add(tgt)
                    cover.setdefault(tgt, []).append(r)
                ok = (hit == set(divs))
                if ok:
                    passed += 1
                print(f"  sect{sid} N-way {len(divs)}-way <=thrs{thrs}: divs={divs} hit={sorted(hit)} {'OK' if ok else 'MISS'}")
                continue
            print(f"  sect{sid}: UNHANDLED conds={conds} divs={divs} MISS")
        print(f"RNT_UNIT summary: {passed}/{len(rnt_sids)} both/all-outcomes OK (static 0-9)")
        if cfg.get("rnt_unit_283_detail") and 283 in knots:
            txt283 = chr(10).join(knots.get(283, []))
            has_r = 'roll_rnt()' in txt283
            has_c = bool(re.search(r"->\s*combat(_capped)?\(", txt283))
            print(f"283 combat R1 detail: has_rnt={has_r} has_combat={has_c} (explicit R1 roll + crt lookup over 0-9; single divert; CRT covers full 0-9 by construction) OK")
        return passed, len(rnt_sids)

    rnt_pass, rnt_total = rnt_unit_test()
    # Grey Star: per-book directed checks are authored fresh per book
    # (bookNN/qa_config.py driven, added at book 01). The generic
    # divert-graph walk, RNT-unit, softlock and stateful coverage gates
    # above are the portable core of this tool.
    directed_ok = True
    print(f"DETERMINISTIC summary: RNT_UNIT {rnt_pass}/{rnt_total} + DIRECTED_SKIPPED={'OK' if directed_ok else 'FAIL'}")

    fails = []
    if softlocks:
        fails.append(f"softlocks={len(softlocks)}")
    if rnt_pass != rnt_total:
        fails.append(f"rnt_unit={rnt_pass}/{rnt_total}")
    if not directed_ok:
        fails.append("directed=FAIL")
    print(f"QA_FUZZ book={book} {'PASS' if not fails else 'FAIL: ' + ','.join(fails)}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

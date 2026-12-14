#!/usr/bin/env python3
"""Unified full-draft QA — structural only, NEVER prints prose.

Reads build/full/sections_*.ink + build/full/bookNN_full.json only.
Counts/section-numbers/regexes only. Exit 0 pass, 1 fail, 2 usage/env error.

FAIL (genuine violations, minus explicit per-book ALLOW):
  knots missing, unresolved diverts, orphans excl start/terminals,
  unreachable_bfs (BFS from sect1 excl start/terminals/orphan_allow),
  choice audit viol_many/dup/long/digits, restore overlap, evade_max,
  RNT partition, mech_untodoed, mech_nodigit (when scanned),
  danger/notice (config-listed death-leg/notice presence),
  readability over-limit (only when config readability_fail is true),
  expected combat/RNT counts/lists mismatch, final JSON inkVersion mismatch,
  final JSON missing (review round 2: formerly a silent SKIP/PASS),
  bold_phantom (bare ** at line start => Ink * flg-18 phantom choice),
  choice_newline (bold choice echo without trailing <br>),
  intro (main book_intro knot missing or start chain broken),
  todo (any TODO(..) remaining in sections_*.ink),
  image census/missing (media round: pinned marker/file counts when
  expected_image_* set; any referenced PNG absent beside the chunks).
  gated census (expected_gated_count pin when set).
INFO (never fails): terminals, fanout, continue, checkpoint missing,
  restore counts, readability stats, mech suppressed.
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re
import statistics
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import _common


def main():
    ap = argparse.ArgumentParser(description="unified qa_full")
    _common.add_book_args(ap)
    ap.add_argument("--expect-combat-knots", type=int, default=None)
    ap.add_argument("--expect-combat-blocks", type=int, default=None)
    ap.add_argument("--expect-rnt-knots", type=int, default=None)
    ap.add_argument("--allow-mech", default=None,
                    help="comma-separated sect list overriding config mech_untodoed_allow")
    args = ap.parse_args()
    book_dir = _common.resolve_book_dir(args, __file__)
    cfg = _common.load_qa_config(book_dir)
    book = cfg.get("book", "?")
    full = book_dir / "build" / "full"

    KNOT_RE = _common.KNOT_RE
    DIVERT_RE = _common.DIVERT_RE
    CHOICE_RE = _common.CHOICE_RE
    _strip = _common.strip_ink_comment
    GAMEOVER_RE = re.compile(r"->\s*game_over")
    END_RE = re.compile(r"->\s*END\b")
    LABEL_DIGIT_RE = re.compile(cfg["label_digit_re"])
    TODO_RE = _common.TODO_RE
    CHECKPOINT_RE = re.compile(r"#\s*CHECKPOINT")
    RESTORE_RE = re.compile(r"section_restore\((\d)\)")
    COMBAT_CALL_RE = re.compile(cfg["combat_call_re"])
    RNT_RE = re.compile(r"roll_rnt\(\)|combat_rnt_trap\(")  # P10: include trap (357; B1-4 safe)
    CAPPED_RE = re.compile(cfg["capped_re"])
    RNT_COND_RE = re.compile(r"roll\d*\s*(<=|>=|>|<|==)\s*(\d+)")
    MECH_KW = re.compile(cfg["mech_kw_re"], re.IGNORECASE)
    MECH_CODE_RE = re.compile(cfg["mech_code_re"])
    DIGIT = re.compile(r"\d")

    DANGER_TAG = "(Danger!)"  # mirror of tools/gs_ops.py DANGER_TAG (qa/ stays import-light)
    fails = []

    def fail_tag(name, bad, detail=""):
        if bad:
            fails.append(name)
        return ("FAIL" if bad else "ok")

    knots, order = _common.load_knots(book_dir)
    print(f"BOOK {book} dir={book_dir.name}")
    _nsec = _common.book_section_count(book_dir, 350)
    missing = sorted(set(range(1, _nsec + 1)) - set(knots))
    print(f"KNOTS total={len(knots)} range={min(knots)}-{max(knots)} missing={missing[:20]}")
    print(f"GATE knots_missing {fail_tag('knots_missing', bool(missing))} count={len(missing)}")

    # Media round: inline illustration census. Markers are emitted by
    # draft.py (# IMAGE: illN.png / smallN.png at source position);
    # every referenced file must sit beside the chunks for
    # package_media/eenky to pack, and per-book pins lock the census
    # so a later draft/enrich change cannot silently drop art.
    IMAGE_RE = re.compile(r"#\s*IMAGE:\s*(\S+)")
    image_paths = []
    for _lines in knots.values():
        for _ln in _lines:
            image_paths.extend(IMAGE_RE.findall(_ln))
    image_missing = sorted({p for p in image_paths if not (full / p).exists()})
    exp_im = cfg.get("expected_image_markers")
    exp_if = cfg.get("expected_image_files")
    image_bad = []
    if exp_im is not None and len(image_paths) != exp_im:
        image_bad.append(f"markers={len(image_paths)} != expected {exp_im}")
    if exp_if is not None and len(set(image_paths)) != exp_if:
        image_bad.append(f"files={len(set(image_paths))} != expected {exp_if}")
    print(f"IMAGE_CENSUS markers={len(image_paths)} unique_files={len(set(image_paths))} "
          f"missing={image_missing} expected_markers={exp_im} expected_files={exp_if}")
    print(f"GATE images_census {fail_tag('images_census', bool(image_bad))} {image_bad if image_bad else ''}".rstrip())
    print(f"GATE images_missing {fail_tag('images_missing', bool(image_missing))}")

    diverts_per = {}
    incoming = collections.Counter()
    all_divs = 0
    for sid, lines in knots.items():
        t = []
        for ln in lines:
            for m in DIVERT_RE.finditer(_strip(ln)):
                t.append(int(m.group(1)))
        diverts_per[sid] = t
        all_divs += len(t)
        for x in t:
            incoming[x] += 1
    unresolved = sorted([t for sid in diverts_per for t in diverts_per[sid] if t not in knots])
    print(f"DIVERTS total_sect_diverts={all_divs} distinct_edges={len(set((s, t) for s in diverts_per for t in diverts_per[s]))}")
    print(f"UNRESOLVED count={len(unresolved)} list={unresolved[:20]}")
    print(f"GATE unresolved {fail_tag('unresolved', bool(unresolved))}")

    terminals = sorted([s for s in knots if len(diverts_per[s]) == 0])
    print(f"TERMINALS count={len(terminals)} list={terminals}")
    for s in terminals:
        txt = "\n".join(knots[s])
        print(f"  term sect{s}: game_over={bool(GAMEOVER_RE.search(txt))} END={bool(END_RE.search(txt))}")
    # Review round 3: terminals are exempt from the orphan and
    # unreachable gates above, so pin the exact set - a mid-story
    # knot that loses its only divert would otherwise silently
    # become an exempt "terminal" and pass every gate.
    exp_term = cfg.get("expected_terminals")
    term_bad = []
    if exp_term is not None and terminals != list(exp_term):
        term_bad.append(f"terminals={terminals} != expected {list(exp_term)}")
    print(f"GATE terminals_exact {fail_tag('terminals_exact', bool(term_bad))} {term_bad if term_bad else ''}".rstrip())

    orphans = sorted([s for s in knots if incoming.get(s, 0) == 0])
    print(f"ORPHANS raw count={len(orphans)} list={orphans}")
    orphan_allow = set(cfg.get("orphan_allow", []))
    orphans_excl = [s for s in orphans if s not in (1,) + tuple(terminals) and s not in orphan_allow]
    print(f"ORPHANS excl start/death/terminal+allow{sorted(orphan_allow)}: {orphans_excl}")
    print(f"GATE orphans {fail_tag('orphans', bool(orphans_excl))}")

    # BFS reachability from sect1 over the same divert graph. The
    # indegree-0 orphans gate above cannot see a disconnected cluster
    # whose knots divert only to each other. GATE (29-book baseline
    # clean at introduction: unreachable=0 for every book).
    _seen = {1}
    _stack = [1]
    while _stack:
        _cur = _stack.pop()
        for _nxt in diverts_per.get(_cur, []):
            if _nxt in knots and _nxt not in _seen:
                _seen.add(_nxt)
                _stack.append(_nxt)
    unreachable = sorted(s for s in knots
                         if s not in _seen and s not in (1,) + tuple(terminals)
                         and s not in orphan_allow)
    print(f"BFS_UNREACHABLE count={len(unreachable)} list={unreachable[:40]}")
    print(f"GATE unreachable_bfs {fail_tag('unreachable_bfs', bool(unreachable))}")

    main_p = full / ("book%s_full.ink" % book)
    try:
        main_txt = main_p.read_text(encoding="utf-8")
    except FileNotFoundError:
        main_txt = ""
    _seg = (main_txt.split("=== book_intro ===", 1)[1].split("===", 1)[0]
            if "=== book_intro ===" in main_txt else "")
    _first = next((ln.strip() for ln in _seg.splitlines() if ln.strip()), "")
    title_ok = _first.startswith(chr(123) + chr(34) * 2 + chr(125) + "**")
    _tseg = (main_txt.split("=== story_so_far ===", 1)[1].split("===", 1)[0]
            if "=== story_so_far ===" in main_txt else "")
    _tfirst = next((ln.strip() for ln in _tseg.splitlines() if ln.strip()), "")
    tssf_head_ok = _tfirst.startswith(chr(123) + chr(34) * 2 + chr(125) + chr(42) * 2 + "The Story So Far" + chr(42) * 2)
    # Story So Far is entered by a straight divert from book_intro, never a
    # `+ [The Story So Far.]` choice the reader must press to see it.
    tssf_ok = ("=== story_so_far ===" in main_txt and "-> story_so_far" in _seg
               and "+ [The Story So Far.]" not in main_txt and "**The Story So Far**" in main_txt and tssf_head_ok)
    intro_ok = ("=== book_intro ===" in main_txt and "-> book_intro" in main_txt
                and "-> new_character ->" in main_txt and "-> sect1" in main_txt
                and "Begin your journey." in main_txt
                and "@autocheckpoint" in main_txt
                and tssf_ok and title_ok
                and "# CHECKPOINT" not in main_txt)
    print(f"INTRO book_intro in {main_p.name} (want True): {intro_ok} tssf={tssf_ok} title_bold={title_ok}")
    print(f"GATE intro {fail_tag('intro', not intro_ok)}")
    _GUARD = chr(123) + chr(34) * 2 + chr(125)
    _SECT_HEAD_RE = re.compile("^(" + re.escape(_GUARD) + ")?" + re.escape(chr(42) * 2) + r"Section (\d+)" + re.escape(chr(42) * 2) + "$")
    _DISP_RE = re.compile(r": COMBAT SKILL \d+ ENDURANCE \d+")
    _head_bad = []
    _disp_bad = []
    _sign_bad = []
    for _sid, _lines in knots.items():
        _found = []
        for _ln in _lines:
            _s = _strip(_ln).strip()
            _hm = _SECT_HEAD_RE.match(_s)
            if _hm:
                _found.append(int(_hm.group(2)))
            if _DISP_RE.search(_s) and not (_s.startswith(_GUARD + chr(42) * 2) or _s.startswith(chr(42) * 2)):
                _disp_bad.append(_sid)
            if _s.startswith("Signpost:"):
                _sign_bad.append(_sid)
        if _found:  # printed "Section N" heading: section numbers are internal addressing, NEVER printed
            _head_bad.append(_sid)
    print(f"HEADINGS sect_printed={sorted(set(_head_bad))} combat_disp_plain={sorted(set(_disp_bad))} signpost_plain={sorted(set(_sign_bad))} (want [] [] [])")
    print(f"GATE headings {fail_tag('headings', bool(_head_bad or _disp_bad or _sign_bad))}")
    _CONT_PAGE_RE = re.compile(r"^\+ \[Continue\.] \*\*Continue\.\*\*(<br>)? -> (?:cont\d+|story_so_far_\d+)$")
    _cont_bad = []
    for _sid, _lines in knots.items():
        for _ln in _lines:
            _cm = _CONT_PAGE_RE.match(_strip(_ln).strip())
            if _cm and not _cm.group(1):
                _cont_bad.append(_sid)
    for _ln in main_txt.splitlines():
        _cm = _CONT_PAGE_RE.match(_strip(_ln).strip())
        if _cm and not _cm.group(1):
            _cont_bad.append("main")
    print(f"CONTINUE paging_no_br={sorted(set(_cont_bad), key=str)} (want [])")
    print(f"GATE continue_newline {fail_tag('continue_newline', bool(_cont_bad))}")

    # CHOICE_NEWLINE gate: every bold-echo choice (`+ [Label] **Label**`)
    # must carry the trailing <br> that ends its echoed line on eenk;
    # without it the chosen choice glues onto the next paragraph.
    _CHOICE_BOLD_RE = re.compile(r"^\+\s+(?:\{[^}]*\}\s+)?\[.*?\]\s*\*\*.*?\*\*(<br>)?\s*(?:->.*)?$")
    _choice_bad = []
    _choice_total = 0
    _choice_sources = []
    for _sid, _lines in knots.items():
        _choice_sources.append((_sid, _lines))
    _choice_sources.append(("main", main_txt.splitlines()))
    for _extra, _tag in ((book_dir.parent / "engine" / "toolkit.ink", "toolkit.ink"), (book_dir / "rules.ink", "rules.ink")):
        try:
            _choice_sources.append((_tag, _extra.read_text(encoding="utf-8").splitlines()))
        except FileNotFoundError:
            pass
    for _origin, _lines in _choice_sources:
        for _ln in _lines:
            _em = _CHOICE_BOLD_RE.match(_strip(_ln).strip())
            if _em:
                _choice_total += 1
                if not _em.group(1):
                    _choice_bad.append(_origin)
    print(f"CHOICE_NEWLINE choices={_choice_total} no_br={sorted(set(_choice_bad), key=str)} (want [])")
    print(f"GATE choice_newline {fail_tag('choice_newline', bool(_choice_bad))}")

    fan_distinct = collections.Counter()
    fan_total = collections.Counter()
    for s in knots:
        fan_distinct[len(set(diverts_per[s]))] += 1
        fan_total[len(diverts_per[s])] += 1
    print(f"FANOUT distinct_targets histogram: {dict(sorted(fan_distinct.items()))}")
    print(f"FANOUT total_diverts histogram: {dict(sorted(fan_total.items()))}")
    print(f"HIGH_FANOUT distinct>=4: {sorted([s for s in knots if len(set(diverts_per[s])) >= 4])}")

    viol_long = []
    viol_digits = []
    viol_dup = []
    viol_many = []
    choice_counts = {}
    for sid, lines in knots.items():
        labels = []
        for ln in lines:
            m = CHOICE_RE.match(_strip(ln))
            if m:
                lab = re.sub(r"^\{[^}]*\}\s*", "", m.group(1).strip()).strip()
                bm = re.match(r"^\[(.*?)\]\s*\*\*(.*?)\*\*(?:<br>)?\s*$", lab)
                if bm:
                    lab = bm.group(1).strip()
                labels.append(lab)
        choice_counts[sid] = len(labels)
        if len(labels) > 8:
            viol_many.append(sid)
        # Review round 3: [Continue.] page-turn labels repeat by
        # design on paginated knots (sect 350 stitches), so they
        # are not duplicate choices for this audit.
        _real_labels = [l for l in labels if l != "Continue."]
        if len(_real_labels) != len(set(_real_labels)):
            viol_dup.append(sid)
        for lab in labels:
            if len(lab) > 85:
                viol_long.append(sid)
                break
        for lab in labels:
            if LABEL_DIGIT_RE.search(lab):
                viol_digits.append(sid)
                break
    print(f"CHOICES total_knots_with_choices={sum(1 for v in choice_counts.values() if v > 0)} total_choices={sum(choice_counts.values())}")
    print(f"CHOICES per-knot histogram: {dict(sorted(collections.Counter(choice_counts.values()).items()))}")
    # Config opt-out (mirrors mech_untodoed_allow): a book may pin
    # source-true hubs with more than 8 printed options in
    # "choice_many_allow"; default [] preserves prior behaviour.
    choice_many_allow = set(cfg.get("choice_many_allow", []))
    viol_many_eff = sorted(set(viol_many) - choice_many_allow)
    print(f"CHOICE_AUDIT viol_many(>8)={viol_many} allow={sorted(choice_many_allow)} effective={viol_many_eff}")
    print(f"CHOICE_AUDIT viol_dup(distinct)={viol_dup}")
    print(f"CHOICE_AUDIT viol_long(>85)={viol_long}")
    print(f"CHOICE_AUDIT viol_digits(section-nums)={viol_digits}")
    mx = max(choice_counts.values())
    print(f"CHOICE max_per_knot={mx} at={[s for s, c in choice_counts.items() if c == mx]}")
    for nm, lst in (("choice_many", viol_many_eff), ("choice_dup", viol_dup),
                    ("choice_long", viol_long), ("choice_digits", viol_digits)):
        print(f"GATE {nm} {fail_tag(nm, bool(lst))} list={lst}")
    # LOOP_STATIC (INFO): raw '+' counts incl stitch targets (shops/gambles
    # divert to cart_stake/shop266/... not sectNN, so CHOICE_RE misses them).
    # The choice_many gate above cannot enforce the loop-rule on stitch
    # loops; this census makes them visible instead of hidden.
    loop_counts = {}
    for sid, lines in knots.items():
        # Raw '+' lines (incl '->'-newline diverts like cart_stake238,
        # which CHOICE_ANY_RE misses for lack of a same-line target).
        n_any = sum(1 for ln in lines if ln.strip().startswith("+"))
        loop_counts[sid] = n_any
    loop_mx = max(loop_counts.values()) if loop_counts else 0
    print(f"LOOP_STATIC max_raw_plus={loop_mx} "
          f"at={sorted([s for s, c in loop_counts.items() if c == loop_mx])} "
          f"(info only; includes stitch targets)")
    # Book02 P13 stepper guard: sect266 must keep the Top/Buy/Sell stepper
    # (re-flattening to an 18-choice loop recompiles to a 12MB .bin).
    # Config opt-out (Phase 4, Grey Star Book 2): that sect-266 shop
    # shape belongs to another series' book 02; a book config may set
    # "shop266_stepper": False when its sect 266 is not that shop
    # (Grey Star Book 2 sect 266 is a Mind Gem take/leave knot, pinned
    # by directed asserts instead). Default preserves prior behavior.
    if cfg.get("shop266_stepper", book == "02") and 266 in knots:
        t266 = "\n".join(knots[266])
        stepper_ok = ("buy266_step" in t266 and "sell266_step" in t266
                      and "P13-DONE" in t266)
        print(f"GATE shop266_stepper {fail_tag('shop266_stepper', not stepper_ok)}")
    gated_knots = []
    for sid, lines in knots.items():
        for ln in lines:
            # P8: census all gate kinds (was has_magic only, missed rank/item).
            # P6: +B5 tokens (mirror qa_config mech_code_re; INFO-only, B4 33->36 precedent). P10: +b6_ (nobles skipped, would drift B2/B5 counts).
            if ln.strip().startswith("+") and any(
                k in ln for k in (
                    "has_magic", "has_higher_magic", "rank_", "has_torch", "has_firesphere",
                    "has_pick", "has_badge", "b4_has_dval", "b4_visited_gorn",
                    "has_the staff", "special ?",
                    "weapons ?", "pack ?", "has_backpack",
                    "b5_", "has_one_arm", "has_jewelled", "has_onyx",
                    "has_graveweed", "has_copper", "has_cube", "has_prism",
                    "has_ever",
                    "b6_",  # P10: B6 gates (bow/arrows/wm/flags; B1-5 safe, no b6_ elsewhere).
                    "b28_",  # B28 R4: B28 gates (INFO-only; B5/B6 precedent; was count=2 stale).
                    "gs_willpower", "gs_end", "gs_cs",  # GS stat gates (review round 3).
                    "lit_torch", "combat_rounds", "combat_result",
                    "has_talisman", "gs_kazim_stone", "evocation_attempted",
                    "laumspur_doses", "pouch_laumspur_doses", "empty_vials",
                    "has_herb_pouch", "backpack_lost", "special_items ?", "backpack_items ?",
                    "herb_pouch_items ?", "nobles >", "nobles >=",
                )
            ):
                gated_knots.append(sid)
                break
    print(f"GATED_CHOICE knots count={len(gated_knots)} list={sorted(gated_knots)}")
    # Gated census is a FAIL when the book pins expected_gated_count
    # (promoted from INFO WARN after all four books' counts were
    # re-verified current; a stale pin once shipped in Book 4 (m)
    # because the WARN did not gate).
    exp_gated = cfg.get("expected_gated_count")
    if exp_gated is not None and len(gated_knots) != exp_gated:
        print(f"FAIL: gated count {len(gated_knots)} != expected {exp_gated}")
        fails.append("gated_count")

    continue_knots = []
    for sid, lines in knots.items():
        for ln in lines:
            m = CHOICE_RE.match(_strip(ln))
            if m:
                lab = re.sub(r"^\{[^}]*\}\s*", "", m.group(1).strip()).strip()
                bm = re.match(r"^\[(.*?)\]\s*\*\*(.*?)\*\*(?:<br>)?\s*$", lab)
                if bm:
                    lab = bm.group(1).strip()
                if lab == "Continue.":
                    continue_knots.append(sid)
                    break
    print(f"CONTINUE fallback knots count={len(continue_knots)} list={sorted(continue_knots)} (note: intentional)")
    # DANGER/NOTICE (config-driven; no-op when keys absent): every listed
    # danger leg must survive as a real '+' choice carrying (Danger!), and
    # every listed notice knot must print its warning substring. Guards the
    # Book04 P5 bug class (choices commented out behind // markers).
    bad_danger = []
    for sid, tgt_raw in sorted((cfg.get("danger_choices") or {}).items()):
        tgts = tgt_raw if isinstance(tgt_raw, list) else [tgt_raw]
        for tgt in tgts:
            hit = False
            for ln in knots.get(sid, []):
                c = _strip(ln)
                m = CHOICE_RE.match(c)
                if m and int(m.group(2)) == tgt and DANGER_TAG in c:
                    hit = True
                    break
            if not hit:
                bad_danger.append(f"{sid}->{tgt}" if len(tgts) > 1 else sid)
    print(f"DANGER legs={sorted((cfg.get('danger_choices') or {}).items())} missing={bad_danger}")
    print(f"GATE danger {fail_tag('danger', bool(bad_danger))}")
    bad_notice = []
    for sid, substr in sorted((cfg.get("notice_texts") or {}).items()):
        code = chr(10).join(_strip(ln) for ln in knots.get(sid, []))
        if substr not in code:
            bad_notice.append(sid)
    print(f"NOTICE knots={sorted((cfg.get('notice_texts') or {}))} missing={bad_notice}")
    print(f"GATE notice {fail_tag('notice', bool(bad_notice))}")


    forced_cp = [s for s in knots if any(CHECKPOINT_RE.search(l) for l in knots[s])]
    missing_heal = []
    heal0 = []
    heal1 = []
    for s in knots:
        txt = "\n".join(knots[s])
        m = RESTORE_RE.findall(txt)
        if not m:
            missing_heal.append(s)
        else:
            if "0" in m:
                heal0.append(s)
            if "1" in m:
                heal1.append(s)
    print(f"CHECKPOINT forced count={len(forced_cp)} list={forced_cp} (expect 0 with @autocheckpoint)")
    print(f"HEALING missing={missing_heal} (info only)")
    print(f"HEALING heal0 count={len(heal0)} heal1 count={len(heal1)}")
    overlap_skip = set(cfg.get("restore_overlap_skip", []))
    overlap = sorted(set(heal0) & set(heal1) - overlap_skip)
    print(f"HEALING overlap heal0+heal1 (want [], skip={sorted(overlap_skip)})={overlap}")
    print(f"GATE restore_overlap {fail_tag('restore_overlap', bool(overlap))}")

    combat_knots = sorted([s for s in knots if any(COMBAT_CALL_RE.search(l) for l in knots[s])])
    print(f"COMBAT knots count={len(combat_knots)} list={combat_knots}")
    nblocks = sum(sum(1 for l in knots[s] if COMBAT_CALL_RE.search(l)) for s in combat_knots)
    print(f"COMBAT blocks total={nblocks}")
    viol_evmax = []
    for s in combat_knots:
        txt2 = chr(10).join(knots[s])
        for mm in CAPPED_RE.finditer(txt2):
            allow, ev, mxc = map(int, mm.groups())
            if ev > mxc:
                viol_evmax.append((s, ev, mxc))
    print(f"EVADE_MAX viol(ev>max)={viol_evmax} (want [])")
    print(f"GATE evade_max {fail_tag('evade_max', bool(viol_evmax))}")

    rnt_knots = sorted([s for s in knots if any(RNT_RE.search(l) for l in knots[s])])
    print(f"RNT knots count={len(rnt_knots)} list={rnt_knots}")
    bespoke = set(cfg.get("rnt_bespoke_skip", []))
    mix_skip = set(cfg.get("rnt_mix_skip", []))
    skip21 = bool(cfg.get("rnt_skip_21", False))
    expect21 = cfg.get("rnt_expect_21_divs", None)
    rnt_part_viol = []
    for s in rnt_knots:
        if s in bespoke:
            continue
        if s == 21 and skip21:
            continue
        if s in mix_skip:
            continue
        txt3 = chr(10).join(knots[s])
        divs = [int(m.group(1)) for ln in knots[s] for m in DIVERT_RE.finditer(_strip(ln))]
        conds = RNT_COND_RE.findall(txt3)
        if s == 21 and expect21 is not None:
            if set(divs) != set(expect21):
                rnt_part_viol.append((s, f"divs={sorted(set(divs))} want {sorted(expect21)}"))
            continue
        if len(set(divs)) == 1:
            continue
        if len(divs) == 2 and len(conds) >= 1:
            op, thr_s = conds[0][0], conds[0][1]
            try:
                thr = int(thr_s)
            except ValueError:
                rnt_part_viol.append((s, f"thr parse {conds}"))
                continue
            hit = set()
            for rr in range(10):
                if op == '<=':
                    take_first = (rr <= thr)
                elif op == '>=':
                    take_first = (rr >= thr)
                elif op == '>':
                    take_first = (rr > thr)
                elif op == '<':
                    take_first = (rr < thr)
                else:
                    take_first = (rr == thr)
                hit.add(divs[0] if take_first else divs[1])
            if hit != set(divs):
                rnt_part_viol.append((s, f"2-way {op}{thr} hit={sorted(hit)}"))
            continue
        if len(divs) == 3:
            try:
                t0 = int(conds[0][1])
                t1 = int(conds[1][1])
                assert conds[0][0] == '<=' and conds[1][0] == '<='
            except Exception:
                rnt_part_viol.append((s, f"3-way parse conds={conds}"))
                continue
            hit = set()
            for rr in range(10):
                if rr <= t0:
                    hit.add(divs[0])
                elif rr <= t1:
                    hit.add(divs[1])
                else:
                    hit.add(divs[2])
            if hit != set(divs):
                rnt_part_viol.append((s, f"3-way hit={sorted(hit)}"))
            continue
        # Review round 2: unhandled shapes (2-way with no condition,
        # or 4+ diverts) previously fell through with no violation.
        rnt_part_viol.append((s, f"unhandled divs={divs} conds={conds}"))
    print(f"RNT_PARTITION viol count={len(rnt_part_viol)} list={rnt_part_viol} (want [])")
    print(f"GATE rnt_partition {fail_tag('rnt_partition', bool(rnt_part_viol))}")

    exp_ck = args.expect_combat_knots if args.expect_combat_knots is not None else cfg.get("expected_combat_knots")
    exp_cb = args.expect_combat_blocks if args.expect_combat_blocks is not None else cfg.get("expected_combat_blocks")
    exp_rn = args.expect_rnt_knots if args.expect_rnt_knots is not None else cfg.get("expected_rnt_knots")
    exp_cl = cfg.get("expected_combat_list")
    exp_rl = cfg.get("expected_rnt_list")
    print(f"EXPECT combat_knots={exp_ck} combat_blocks={exp_cb} rnt_knots={exp_rn}")
    bad_expect = []
    if exp_ck is not None and len(combat_knots) != exp_ck:
        bad_expect.append(f"combat_knots={len(combat_knots)}!={exp_ck}")
    if exp_cb is not None and nblocks != exp_cb:
        bad_expect.append(f"combat_blocks={nblocks}!={exp_cb}")
    if exp_rn is not None and len(rnt_knots) != exp_rn:
        bad_expect.append(f"rnt_knots={len(rnt_knots)}!={exp_rn}")
    if exp_cl is not None and combat_knots != list(exp_cl):
        bad_expect.append(f"combat_list mismatch extra={sorted(set(combat_knots) - set(exp_cl))} missing={sorted(set(exp_cl) - set(combat_knots))}")
    if exp_rl is not None and rnt_knots != list(exp_rl):
        bad_expect.append(f"rnt_list mismatch extra={sorted(set(rnt_knots) - set(exp_rl))} missing={sorted(set(exp_rl) - set(rnt_knots))}")
    print(f"GATE expect {fail_tag('expect', bool(bad_expect))} {bad_expect if bad_expect else ''}".rstrip())

    # Review round 3: combat parameter fingerprint (the sect-list
    # fingerprint alone let enemy CS/END/evasion args drift
    # silently), CRT table hash, and directed gate assertions for
    # the (k)/(l)/(m) fix sects. The BFS/fuzz models treat stat and
    # item gates as UNKNOWN/traversable (sound may-reach), so only
    # directed checks like these catch a gate regression.
    bad_params = []
    exp_params = cfg.get("expected_combat_params")
    if exp_params is not None:
        _cb_re = re.compile(r'-> combat\("[^"]*",\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)')
        for sid in combat_knots:
            got = []
            for ln in knots[sid]:
                if ln.strip().startswith("//"):
                    continue
                got += [[int(x) for x in m.groups()] for m in _cb_re.finditer(ln)]
            want = [list(v) for v in exp_params.get(str(sid), [])]
            if got != want:
                bad_params.append(f"sect{sid} params={got} != expected {want}")
    print(f"GATE combat_params {fail_tag('combat_params', bool(bad_params))} {bad_params if bad_params else ''}".rstrip())

    bad_crt = []
    exp_crt = cfg.get("expected_crt_sha256")
    if exp_crt is not None:
        _crt_p = pathlib.Path(__file__).resolve().parents[2] / "engine" / "crt.ink"
        _crt_got = hashlib.sha256(_crt_p.read_bytes()).hexdigest() if _crt_p.exists() else "(missing)"
        if _crt_got != exp_crt:
            bad_crt.append(f"crt.ink sha256={_crt_got} != expected {exp_crt}")
    print(f"GATE crt_hash {fail_tag('crt_hash', bool(bad_crt))} {bad_crt if bad_crt else ''}".rstrip())

    bad_asserts = []
    for _entry in cfg.get("knot_asserts", []):
        _sid, _needle = int(_entry[0]), str(_entry[1])
        if _sid not in knots or _needle not in "\n".join(knots[_sid]):
            bad_asserts.append(f"sect{_sid} lacks {_needle!r}")
    # Absent knot asserts (optional config key): [sect, needle] fails
    # when the needle IS present in the knot text. Pins the negative
    # cell of a conditional (e.g. Book 3 sect322 staffless/staff-held
    # branches) that positive substring asserts cannot express.
    # Absent key = no-op (Books 1/2/4 behaviour unchanged).
    for _entry in cfg.get("knot_asserts_absent", []):
        _sid, _needle = int(_entry[0]), str(_entry[1])
        if _sid in knots and _needle in "\n".join(knots[_sid]):
            bad_asserts.append(f"sect{_sid} unexpectedly contains {_needle!r}")
    for _entry in cfg.get("choice_asserts", []):
        _sid, _tgt, _needle = int(_entry[0]), int(_entry[1]), str(_entry[2])
        _ok = False
        if _sid in knots:
            _lines = knots[_sid]
            for _i, _ln in enumerate(_lines):
                if re.search(r"-> sect%d\b" % _tgt, _ln):
                    _win = "\n".join(_lines[max(0, _i - 16):_i + 1])
                    if _needle in _win:
                        _ok = True
                        break
        if not _ok:
            bad_asserts.append(f"sect{_sid} -> sect{_tgt} lacks {_needle!r} near the divert")
    # Rules-file asserts (optional config keys): substring and
    # ordered-pair pins for the creation/veteran tunnel in
    # bookNN/rules.ink, which lives outside the section chunks
    # scanned above (Book 3 review round (j): the veteran Staff
    # leave bug was invisible to every chunk-based gate). Ordered
    # pairs pass only when the second needle occurs after the
    # first. Absent keys = no-op (Books 1-2 behaviour unchanged).
    if cfg.get("rules_asserts") or cfg.get("rules_asserts_ordered"):
        _rules_p = book_dir / "rules.ink"
        _rules_text = ""
        if _rules_p.exists():
            _rules_text = _rules_p.read_text(encoding="utf-8", errors="replace")
        for _needle in cfg.get("rules_asserts", []):
            if str(_needle) not in _rules_text:
                bad_asserts.append(f"rules.ink lacks {str(_needle)!r}")
        for _entry in cfg.get("rules_asserts_ordered", []):
            _a, _b = str(_entry[0]), str(_entry[1])
            _ia = _rules_text.find(_a)
            _ib = _rules_text.find(_b, _ia + len(_a)) if _ia >= 0 else -1
            if _ia < 0 or _ib < 0:
                bad_asserts.append(f"rules.ink lacks order {_a!r} before {_b!r}")
    # Ordered knot asserts (optional config key): [sect, first, second]
    # passes only when `first` occurs before `second` in the knot text.
    # Pins ordering the substring asserts above cannot express (e.g. a
    # cost applied before a threshold block, an avoid choice placed
    # before its combat tunnel). Absent key = no-op (Book 1 config).
    for _entry in cfg.get("knot_asserts_ordered", []):
        _sid, _first, _second = int(_entry[0]), str(_entry[1]), str(_entry[2])
        _text = chr(10).join(knots[_sid]) if _sid in knots else ""
        _ia, _ib = _text.find(_first), _text.find(_second)
        if _ia < 0 or _ib < 0 or _ia >= _ib:
            bad_asserts.append(f"sect{_sid} lacks order {_first!r} before {_second!r}")
    print(f"GATE directed_asserts {fail_tag('directed_asserts', bool(bad_asserts))} {bad_asserts if bad_asserts else ''}".rstrip())

    todos = collections.defaultdict(list)
    for sid, lines in knots.items():
        for ln in lines:
            for m in TODO_RE.finditer(ln):
                todos[m.group(1)].append(sid)
    print("TODO categories:")
    for k in sorted(todos):
        v = sorted(set(todos[k]))
        print(f"  {k}: count={len(v)} sections={v}")
    print(f"GATE todo {fail_tag('todo', bool(todos))} total={sum(len(set(v)) for v in todos.values())}")

    split_marker = cfg.get("readability_split_marker")
    read_allow = set(cfg.get("readability_allow", []))
    read_fail = bool(cfg.get("readability_fail", False))

    def knot_wrapped(lines):
        txt = "\n".join(lines)
        # P10: accept P5 or P10 split markers (B5 1/200 P5 + 160/69 P10; B1-4 P5 only).
        has_split = (split_marker and split_marker in txt) or ("// P10: split long" in txt)
        if has_split:
            pages = []
            cur = 0
            for ln in lines:
                s = ln.strip()
                if s.startswith("+ [Continue"):
                    pages.append(cur)
                    cur = 0
                    continue
                if not s:
                    continue
                if s.startswith(("~", "{", "}", "-", "+", "#", "/", "->")):
                    continue
                cur += len(s) + 1
            pages.append(cur)
            chars = max(pages) if pages else 0
            return chars / 60.0, chars, len(pages)
        chars = 0
        for ln in lines:
            s = ln.strip()
            if not s:
                continue
            if s.startswith(("~", "{", "}", "-", "+", "#", "/", "->")):
                continue
            chars += len(s) + 1
        return chars / 60.0, chars, 1

    long_knots = []
    for sid, lines in knots.items():
        wrapped, chars, npages = knot_wrapped(lines)
        if wrapped > 40 and sid not in read_allow:
            long_knots.append((sid, round(wrapped, 1), chars))
    long_knots.sort(key=lambda x: -x[1])
    if read_fail:
        print(f"READABILITY knots>40wrapped excl {sorted(read_allow)} count={len(long_knots)} list={long_knots[:30]} (want [])")
        print(f"GATE readability {fail_tag('readability', bool(long_knots))}")
    else:
        print(f"READABILITY knots>40wrapped count={len(long_knots)} list={long_knots[:30]} (info only)")
    all_wrapped = []
    for sid, lines in knots.items():
        wrapped, _, _ = knot_wrapped(lines)
        all_wrapped.append(wrapped)
    print(f"READABILITY wrapped stats: max={max(all_wrapped):.1f} mean={statistics.mean(all_wrapped):.1f} median={statistics.median(all_wrapped):.1f} p90={sorted(all_wrapped)[int(len(all_wrapped) * 0.9)]:.1f} (info only)")
    for fsid in cfg.get("readability_focus", []):
        if fsid in knots:
            w, c, p = knot_wrapped(knots[fsid])
            print(f"READABILITY sect{fsid} wrapped={w:.1f} chars={c} pages={p}")

    if args.allow_mech is not None:
        mech_allow = set(_common.parse_int_list(args.allow_mech))
        print(f"ALLOW mech_untodoed override={sorted(mech_allow)}")
    else:
        mech_allow = set(cfg.get("mech_untodoed_allow", []))
    flag = []
    suppressed_by_mechcode = []
    for sid, lines in knots.items():
        txt_all = chr(10).join(lines)
        has_todo = bool(TODO_RE.search(txt_all))
        has_mechcode = bool(MECH_CODE_RE.search(txt_all))
        hit = False
        for ln in lines:
            s = ln.strip()
            if not s or s.startswith(("~", "{", "}", "-", "+", "#", "/", "->")):
                continue
            if DIGIT.search(s) and MECH_KW.search(s):
                hit = True
                break
        if hit and not has_todo and not has_mechcode:
            flag.append(sid)
        elif hit and not has_todo and has_mechcode:
            suppressed_by_mechcode.append(sid)
    flag_eff = sorted(set(flag) - mech_allow)
    print(f"MECH_UNTODOED digit+keyword without TODO nor mech-code: count={len(flag)} list={sorted(flag)} allow={sorted(mech_allow)} effective={flag_eff}")
    print(f"GATE mech_untodoed {fail_tag('mech_untodoed', bool(flag_eff))}")
    print(f"MECH_SUPPRESSED (no TODO but mech-code present, not flagged): count={len(suppressed_by_mechcode)} list={sorted(suppressed_by_mechcode)} (info only)")
    all_hits = []
    for sid, lines in knots.items():
        for ln in lines:
            s = ln.strip()
            if not s or s.startswith(("~", "{", "}", "-", "+", "#", "/", "->")):
                continue
            if DIGIT.search(s) and MECH_KW.search(s):
                all_hits.append(sid)
                break
    print(f"MECH_HITS digit+keyword total: count={len(all_hits)} (info only)")
    if cfg.get("nodigit_scan"):
        nod_allow = set(cfg.get("mech_nodigit_allow", []))
        restore_re = re.compile(r"restor|regain", re.IGNORECASE)
        endur_re = re.compile(r"endurance", re.IGNORECASE)
        flag_nodigit = []
        for sid, lines in knots.items():
            txt_all = chr(10).join(lines)
            if TODO_RE.search(txt_all) or MECH_CODE_RE.search(txt_all):
                continue
            for ln in lines:
                s = ln.strip()
                if not s or s.startswith(("~", "{", "}", "-", "+", "#", "/", "->")):
                    continue
                if restore_re.search(s) and endur_re.search(s):
                    flag_nodigit.append(sid)
                    break
        flag_nodigit_eff = sorted(set(flag_nodigit) - nod_allow)
        print(f"MECH_NODIGIT restor/endurance without mech-code: count={len(flag_nodigit)} list={sorted(flag_nodigit)} (want [])")
        print(f"GATE mech_nodigit {fail_tag('mech_nodigit', bool(flag_nodigit_eff))}")

    # BOLD_PHANTOM gate: bare ** at line start parses as Ink * choice (flg-18).
    # All bold must carry {""} prefix (see tools/fix_bold_cond.py). Fail on bare.
    BARE_BOLD_RE = re.compile(r'^[ \t]*\*\*')
    bare_bold = []
    for sid, lines in knots.items():
        for ln in lines:
            if BARE_BOLD_RE.match(ln):
                bare_bold.append(sid)
                break
    for extra in [book_dir.parent / "engine" / "toolkit.ink", book_dir / "rules.ink", main_p]:
        try:
            for ln in extra.read_text(encoding="utf-8").splitlines():
                if BARE_BOLD_RE.match(ln):
                    bare_bold.append(extra.name)
                    break
        except FileNotFoundError:
            pass
    print(f"BOLD_PHANTOM bare ** at line start (want []): {sorted(set(bare_bold), key=str)}")
    print(f"GATE bold_phantom {fail_tag('bold_phantom', bool(bare_bold))}")

    jf = full / cfg.get("full_json", "book%s_full.json" % book)
    if jf.exists():
        d = json.loads(jf.read_text(encoding="utf-8-sig"))
        print(f"JSON {jf.name}: inkVersion={d.get('inkVersion')} keys={list(d.keys())} root_len={len(d.get('root', []))} listDefs={list(d.get('listDefs', {}).keys())[:5]}")
        bad_json = (d.get("inkVersion") != 21)
        print("GATE json_inkversion %s got=%s want=21" % (fail_tag('json_inkversion', bad_json), d.get('inkVersion')))
    else:
        # Review round 2: missing compiled JSON is a FAIL, not a SKIP.
        # A standalone or --skip-compile QA run must not PASS against
        # absent/stale build output.
        print(f"GATE json_missing {fail_tag('json_missing', True)} file={jf.name}")

    print(f"QA_FULL book={book} {'PASS' if not fails else 'FAIL: ' + ','.join(fails)}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

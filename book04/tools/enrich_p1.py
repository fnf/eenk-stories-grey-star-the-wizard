#!/usr/bin/env python3
"""Phase 2 structural enrichment for Book 4 (enrich_p1).

Original code only: transforms draft-emitted Ink structure in the
generated section chunks and clears the structural TODO classes
nav-mech, temp-mods, 1-link-other, hand-rnt, evade-rounds,
evade-deferred and immunity. It also rewrites four draft blocks
whose possession gates are the wrong shape (sects 29/98/218/234)
and inserts the one combat the draft missed (sect 28, evasion
timing only; see decisions.log). The mech-item / mech-nobles TODO
classes are owned by enrich_p2.

Idempotent: every pass keys on its own TODO line, marker or
pre-replacement text, so a second run changes nothing. Re-runnable
after draft --force regenerates the chunks. Run from the repo root
with no args, as ``python book04/tools/enrich_p1.py`` (the build.py
enrich_pN step declared in book04/book.json).

Run order is draft -> enrich_p1 -> enrich_p2 -> fix_bold_cond.
"""
import re
import sys
from pathlib import Path

BOOK_DIR = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from gs_common import (  # noqa: E402
    book_paths,
    get_knot_text,
    load_chunks,
    replace_knot,
    save_chunks,
    split_knots,
    strip_ink_comment,
)

BP = book_paths(BOOK_DIR)
FULL = BP.full
CHUNKS = BP.chunks

# --- Per-section data (section -> values only, no prose) ---

# Sect 12 teleport choices, keyed by choice index (all targets 39):
# 0 = Thaumaturgy cast (pre-gated by draft), spend 2 at the branch;
# 1 = Temeris Potion leg (flag consumed at the branch);
# 2 = Moonstone Dimension Door leg, spend 4 and one tracked use.
NAV12_INDEX = (0, 1, 2)
# Potion-of-Invulnerability drink choices gated on the carried flag
# (sects 76/274/279); the not-drink choice stays ungated.
NAV_POTION_GATES = {(76, 84), (274, 294), (279, 8)}

# Draft block gates rewritten to the printed state test.
BLOCK_GATES = [
    (29, "{has_higher_magic(Necromancy):", "{gs_necro_incantation != 0:"),
    (98, "{has_higher_magic(Thaumaturgy):", "{gs_protection != 0:"),
    (218, "{has_higher_magic(Thaumaturgy):", "{gs_protection != 0:"),
    (234, "{has_magic(Alchemy):",
     "{(has_magic(Alchemy) or has_higher_magic(Theurgy)):"),
]

# Whole-fight Combat Skill modifiers (sect -> temp_cs_mod).
TEMP_MODS = {51: -1, 87: -2, 128: -2, 235: -2, 256: 3}
TEMP_MOD_MARKER = "// P1: temporary Combat Skill modifier"

# Hand-RNT stat totals: sect -> (stat expression, threshold,
# high target, low target); high side is total >= threshold.
HAND_RNT_STAT = {
    62: ("gs_end", 12, 71, 96),
    238: ("gs_end", 13, 86, 80),
    259: ("gs_end", 12, 199, 263),
    318: ("gs_willpower + gs_end", 25, 220, 173),
}

# Hand-RNT plain rolls with conditional modifiers:
# sect -> (threshold, low target, high target, [(condition, amount)]).
# Low side is modified roll <= threshold.
HAND_RNT_PLAIN = {
    148: (5, 130, 55, [
        ("(special_items ? SilverCharm)", 1),
        ("(special_items ? MagicTalisman)", 1),
        ("has_magic(Sorcery)", 1),
        ("has_magic(Prophecy)", 1),
        ("has_magic(Psychomancy)", 1),
        ("has_higher_magic(Visionary)", 1),
        ("has_higher_magic(Telergy)", 1),
    ]),
    149: (5, 171, 182, [
        ("(special_items ? SilverCharm)", 1),
        ("(special_items ? MagicTalisman)", 1),
    ]),
    255: (3, 208, 283, [
        ("(special_items ? MagicTalisman)", 2),
    ]),
}

# Sect 4 three-band combined-stat roll: (high target, mid target,
# low target) for total >= 50, total >= 30, else.
HAND_RNT_SECT4 = (11, 16, 40)

# Evade assertions for drafted combat calls: sect -> (allow,
# after_rounds). Sect 216 is owned by the enrich_p2 pre-combat
# evasion pass (review round: printed "evade now" before any
# round, so the tunnel flag is 0 there), not asserted here.
EVADE_ASSERT = {123: (1, 1)}

# Choice-level evasion sects: sect -> evade choice target.
EVADE_DEFERRED = {60: 286, 114: 106, 125: 129}

# Immunity TODO sects carry no combat call (the draft immunity
# flag is body-text only; the engine ignores the legacy 6th arg).
IMMUNITY_SECTS = (211, 217)

CHOICE_RE = re.compile(
    r"^(\s*\+)\s*(?:\{([^}]*)\}\s*)?\[([^\]]*)\]\s+\*\*(.+?)\*\*(?:<br>)?\s*->\s*sect(\d+)\s*$"
)
COMBAT_RE = re.compile(
    r'-> combat\(("[^"]*")\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\)'
)
DIVERT_RE = re.compile(r"->\s*sect(\d+)")


def parse_choice(line):
    m = CHOICE_RE.match(line)
    if not m:
        return None
    return {
        "cond": m.group(2),
        "label": m.group(3),
        "target": int(m.group(5)),
    }


def knot_lines(knot_text):
    core = knot_text.rstrip("\n")
    suffix = knot_text[len(core):]
    if not core:
        return [], suffix
    return core.split("\n"), suffix


def join_lines(lines, suffix):
    return "\n".join(lines) + suffix


def sect_ids(data):
    out = []
    for fn in CHUNKS:
        _, spans = split_knots(data[fn])
        out.extend(s for s, _a, _b in spans)
    return sorted(out)


def get_lines(data, sid):
    _fn, knot = get_knot_text(data, CHUNKS, sid)
    if knot is None:
        return None, None
    return knot_lines(knot)


def put_lines(data, sid, lines, suffix):
    return replace_knot(data, CHUNKS, sid, join_lines(lines, suffix))


def todo_tag(tag):
    return "// TODO(%s)" % tag


def has_todo(lines, tag):
    return todo_tag(tag) in "\n".join(lines)


def drop_todo(lines, tag):
    want = todo_tag(tag)
    return [ln for ln in lines if ln.strip() != want]


def warn(sid, tag, why):
    print("WARN: enrich_p1 sect%d %s: %s" % (sid, tag, why), file=sys.stderr)


def sect_divert_targets(knot_text):
    out = []
    for ln in knot_text.splitlines():
        for m in DIVERT_RE.finditer(strip_ink_comment(ln)):
            out.append(int(m.group(1)))
    return out


# --- 1-link-other: single-exit knots already fully wired ---

def pass_one_link_other(data, sids):
    tag = "1-link-other"
    done = 0
    for sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is None or not has_todo(lines, tag):
            continue
        _fn, knot = get_knot_text(data, CHUNKS, sid)
        if len(set(sect_divert_targets(knot))) == 1:
            put_lines(data, sid, drop_todo(lines, tag), suffix)
            done += 1
        else:
            warn(sid, tag, "sect divert set not single")
    return done


# --- nav-mech: coded gates / branch spends on choices ---

def _branch_choice(label, target, cond, body):
    lines = ["+ {%s} [%s] **%s**<br>" % (cond, label, label)]
    lines += ["    " + b for b in body]
    lines.append("    -> sect%d" % target)
    return lines


def pass_nav_mech(data, sids):
    tag = "nav-mech"
    done = 0
    for sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is None or not has_todo(lines, tag):
            continue
        parsed = {}
        for i, ln in enumerate(lines):
            p = parse_choice(ln)
            if p:
                parsed[i] = p
        replacements = {}
        choices = list(parsed.items())
        if sid == 12:
            if len(choices) != 3:
                warn(sid, tag, "want 3 choices, got %d" % len(choices))
                continue
            for idx, (i, p) in enumerate(choices):
                if idx == 0:
                    replacements[i] = _branch_choice(
                        p["label"], p["target"],
                        "has_higher_magic(Thaumaturgy) and gs_willpower >= 2",
                        ["~ spend_willpower(2)",
                         "**WILLPOWER spent: 2. WILLPOWER remaining: "
                         "{gs_willpower}.**"],
                    )
                elif idx == 1:
                    replacements[i] = _branch_choice(
                        p["label"], p["target"],
                        "gs_temeris_potion != 0",
                        ["~ gs_temeris_potion = 0",
                         "**Temeris Potion used.**"],
                    )
                else:
                    replacements[i] = _branch_choice(
                        p["label"], p["target"],
                        "(backpack_items ? Moonstone) and gs_willpower >= 4",
                        ["~ spend_willpower(4)",
                         "**WILLPOWER spent: 4. WILLPOWER remaining: "
                         "{gs_willpower}.**",
                         "~ gs_moonstone_uses = gs_moonstone_uses + 1",
                         "**Moonstone used. Uses: {gs_moonstone_uses}.**"],
                    )
        else:
            applied = False
            for i, p in choices:
                if (sid, p["target"]) in NAV_POTION_GATES and not p["cond"]:
                    replacements[i] = [
                        "+ {gs_invuln_potion != 0} [%s] **%s**<br> -> sect%d"
                        % (p["label"], p["label"], p["target"])
                    ]
                    applied = True
            if not applied:
                warn(sid, tag, "no potion gate applied")
                continue
        new_lines = []
        for i, ln in enumerate(lines):
            if i in replacements:
                new_lines.extend(replacements[i])
            elif ln.strip() == todo_tag(tag):
                continue
            else:
                new_lines.append(ln)
        put_lines(data, sid, new_lines, suffix)
        done += 1
    return done


# --- block gates: printed state tests replace possession gates ---

def pass_block_gates(data, sids):
    done = 0
    for sid, old, new in BLOCK_GATES:
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None:
            continue
        hits = [i for i, ln in enumerate(lines) if ln.strip() == old]
        if not hits:
            continue  # already rewritten (idempotent rerun)
        if len(hits) != 1:
            warn(sid, "block-gate", "anchor found %dx (want 1x)" % len(hits))
            continue
        lines[hits[0]] = lines[hits[0]].replace(old, new, 1)
        put_lines(data, sid, lines, suffix)
        done += 1
    return done


# --- temp-mods: whole-fight Combat Skill modifiers ---

def pass_temp_mods(data, sids):
    tag = "temp-mods"
    done = 0
    for sid, mod in sorted(TEMP_MODS.items()):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or TEMP_MOD_MARKER in "\n".join(lines):
            continue
        combat_idx = [
            i for i, ln in enumerate(lines)
            if "-> combat(" in ln and not ln.strip().startswith("//")
        ]
        if len(combat_idx) != 1:
            warn(sid, tag, "want exactly 1 combat call, got %d"
                 % len(combat_idx))
            continue
        before = [
            TEMP_MOD_MARKER + " for this combat (enrich_p1)",
            "~ temp_cs_mod = %d" % mod,
            "~ temp_cs_mod_rounds = 0",
            "**Combat Skill modifier %+d: this combat only.**" % mod,
        ]
        after = [
            "// P1: expire temporary Combat Skill modifier (enrich_p1)",
            "{temp_cs_mod != 0:",
            "    **Temporary Combat Skill modifier expired.**",
            "}",
            "~ temp_cs_mod = 0",
            "~ temp_cs_mod_rounds = 0",
        ]
        ci = combat_idx[0]
        new_lines = []
        for i, ln in enumerate(lines):
            if ln.strip() == todo_tag(tag):
                continue
            if i == ci:
                new_lines.extend(before)
                new_lines.append(ln)
                new_lines.extend(after)
            else:
                new_lines.append(ln)
        put_lines(data, sid, new_lines, suffix)
        done += 1
    return done


# --- hand-rnt: player-picked rolls coded as silent roll_rnt() ---

def rnt_total_block(mods, threshold, low_tgt, high_tgt):
    block = [
        "// P1: RNT total with conditional modifiers (enrich_p1; silent roll)",
        "~ temp roll = roll_rnt()",
    ]
    for cond, amt in mods:
        block.append("{%s:" % cond)
        block.append("    ~ roll = roll + %d" % amt)
        block.append("}")
    block.append("**Total: {roll}.**")
    block.append("{roll <= %d:" % threshold)
    block.append("    -> sect%d" % low_tgt)
    block.append("- else:")
    block.append("    -> sect%d" % high_tgt)
    block.append("}")
    return block


def hand_rnt_stat_block(stat, thr, high_tgt, low_tgt):
    return [
        "// P1: RNT stat total (enrich_p1; silent roll)",
        "~ temp roll = roll_rnt()",
        "~ temp total = %s + roll" % stat,
        "**Total: {total}.**",
        "{total >= %d:" % thr,
        "    -> sect%d" % high_tgt,
        "- else:",
        "    -> sect%d" % low_tgt,
        "}",
    ]


def _is_prompt_sentence(sent):
    low = sent.lower()
    if "random number" not in low:
        return False
    return any(w in low for w in ("pick", "select", "choose", "may add"))


def strip_body_prompts(lines):
    out = []
    for ln in lines:
        s = ln.strip()
        if s and s[0] not in "+~{-}>#/":
            parts = re.split(r"(?<=[.!?])\s+", s)
            kept = [p for p in parts if p and not _is_prompt_sentence(p)]
            stripped = " ".join(kept).strip()
            if s != stripped:
                if stripped:
                    out.append(stripped)
                continue
        out.append(ln)
    return out


def _replace_roll_choices(lines, sid, targets, block):
    """Replace the roll-range choice lines (targets) with block."""
    idx = []
    for i, ln in enumerate(lines):
        p = parse_choice(ln)
        if p and p["target"] in targets:
            idx.append(i)
    choices_total = sum(1 for ln in lines if parse_choice(ln))
    if len(idx) != len(targets) or choices_total != len(targets):
        warn(sid, "hand-rnt", "roll choice shape mismatch (%d/%d choices)"
             % (len(idx), choices_total))
        return None
    first = idx[0]
    new_lines = []
    for i, ln in enumerate(lines):
        if ln.strip() == todo_tag("hand-rnt"):
            continue
        if i in idx:
            if i == first:
                new_lines.extend(block)
            continue
        new_lines.append(ln)
    return new_lines


def pass_hand_rnt(data, sids):
    tag = "hand-rnt"
    done = 0
    for sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is None or not has_todo(lines, tag):
            continue
        if sid == 295:
            roll_idx = [i for i, ln in enumerate(lines)
                        if ln.strip() == "~ temp roll = roll_rnt()"]
            if len(roll_idx) != 1:
                warn(sid, tag, "want 1 precoded roll line, got %d"
                     % len(roll_idx))
                continue
            # Printed algorithm read literally (review round):
            # subtract 1; if the result is zero (or, for a raw 0,
            # below it) pick again; the adjusted result is the
            # WILLPOWER cost, so the cost runs 1..8.
            block = [
                "// P1: RNT cost roll, adjusted result repicked (enrich_p1)",
                "- (roll295_loop)",
                "~ temp roll = roll_rnt()",
                "{roll <= 1:",
                "    -> roll295_loop",
                "}",
                "~ spend_willpower(roll - 1)",
                "{\"\"}**Random Number: {roll}. WILLPOWER spent: "
                "{roll - 1}. WILLPOWER remaining: {gs_willpower}.**",
            ]
            ri = roll_idx[0]
            new_lines = []
            for i, ln in enumerate(lines):
                if ln.strip() == todo_tag(tag):
                    continue
                if "**You pick {roll}.**" in ln:
                    continue
                if i == ri:
                    new_lines.extend(block)
                else:
                    new_lines.append(ln)
            new_lines = strip_body_prompts(new_lines)
            put_lines(data, sid, new_lines, suffix)
            done += 1
            continue
        if sid == 4:
            hi, mid, lo = HAND_RNT_SECT4
            block = [
                "// P1: RNT combined-stat three-band (enrich_p1; silent roll)",
                "~ temp roll = roll_rnt()",
                "~ temp total = gs_willpower + gs_end + roll",
                "**Random Number: {roll}. Total: {total}.**",
                "{total >= 50:",
                "    -> sect%d" % hi,
                "}",
                "{total >= 30 and total < 50:",
                "    -> sect%d" % mid,
                "}",
                "{total < 30:",
                "    -> sect%d" % lo,
                "}",
            ]
            new_lines = _replace_roll_choices(lines, sid, {hi, mid, lo}, block)
            if new_lines is None:
                continue
            put_lines(data, sid, new_lines, suffix)
            done += 1
            continue
        if sid in HAND_RNT_STAT:
            stat, thr, hi, lo = HAND_RNT_STAT[sid]
            block = hand_rnt_stat_block(stat, thr, hi, lo)
            new_lines = _replace_roll_choices(lines, sid, {hi, lo}, block)
            if new_lines is None:
                continue
            put_lines(data, sid, new_lines, suffix)
            done += 1
            continue
        if sid in HAND_RNT_PLAIN:
            thr, lo, hi, mods = HAND_RNT_PLAIN[sid]
            block = rnt_total_block(mods, thr, lo, hi)
            new_lines = _replace_roll_choices(lines, sid, {lo, hi}, block)
            if new_lines is None:
                continue
            put_lines(data, sid, new_lines, suffix)
            done += 1
            continue
        warn(sid, tag, "no hand-RNT spec for sect")
    return done


# Review round 2: draft strips the RNT prompt/modifier sentences
# at sects 148/255 (mid-paragraph), leaving Talisman-only text
# ("add another 1" with no antecedent at 148; the +2 modifier
# uncoded-in-print at 255). Restore the printed sentences, the
# sect149 pattern in this book. Sect 3 keeps its silent roll:
# a plain boring turn-to with no modifiers (series pattern).
RNT_PROSE_RESTORE = {
    148: ("you prepare to travel. If you possess the Magic Talisman",
          "you prepare to travel. Pick a number from the Random "
          "Number Table. If you have the Silver Charm of Jnana "
          "the Wise, add 1 to this number. If you possess the "
          "Magic Talisman"),
    255: ("throw 5 WILLPOWER points at the door.",
          "throw 5 WILLPOWER points at the door. Pick a number "
          "from the Random Number Table. If you have the Magic "
          "Talisman of the Shianti, add 2 to the number you have "
          "picked."),
}


def pass_rnt_prose(data, sids):
    done = 0
    for sid, (old, new) in sorted(RNT_PROSE_RESTORE.items()):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None:
            continue
        changed = False
        for i, ln in enumerate(lines):
            if new in ln:
                continue
            if old in ln:
                lines[i] = ln.replace(old, new, 1)
                changed = True
        if changed:
            put_lines(data, sid, lines, suffix)
            done += 1
    return done


# --- evade: sect28 combat insertion, arg asserts, deferred ---

INSERT28_MARKER = "// P1: evasion combat inserted (enrich_p1)"


def pass_insert28(data, sids):
    tag = "evade-rounds"
    sid = 28
    if sid not in sids:
        return 0
    lines, suffix = get_lines(data, sid)
    if lines is None or INSERT28_MARKER in "\n".join(lines):
        return 0
    if not has_todo(lines, tag):
        return 0
    idx = []
    for i, ln in enumerate(lines):
        p = parse_choice(ln)
        if p and p["target"] in (41, 72, 87):
            idx.append(i)
    if len(idx) != 3:
        warn(sid, tag, "want 3 outcome choices, got %d" % len(idx))
        return 0
    block = [
        INSERT28_MARKER,
        "~ combat_round_limit = 3",
        "~ combat_win_at_limit = 1",
        "~ gs_combat_evasion_cond = 1",
        '-> combat("Toad Demon", 17, 16, 1, 1, 0) ->',
        "~ combat_round_limit = 0",
        "~ combat_win_at_limit = 0",
        "~ gs_combat_evasion_cond = 0",
        "~ check_death()",
        "{gs_dead:",
        "    -> game_over",
        "}",
        "{",
        '- combat_result == "dead":',
        "    -> game_over",
        '- combat_result == "evaded":',
        "    -> sect41",
        '- combat_result == "win":',
        "    -> sect72",
        '- combat_result == "survived":',
        "    -> sect87",
        "}",
    ]
    first = idx[0]
    new_lines = []
    for i, ln in enumerate(lines):
        if ln.strip() == todo_tag(tag):
            continue
        if i in idx:
            if i == first:
                new_lines.extend(block)
            continue
        new_lines.append(ln)
    put_lines(data, sid, new_lines, suffix)
    return 1


def pass_evade_rounds(data, sids):
    tag = "evade-rounds"
    verified = 0
    for sid, (allow, after) in sorted(EVADE_ASSERT.items()):
        if sid not in sids:
            warn(sid, tag, "assert sect missing from chunks")
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None:
            continue
        hits = [
            i for i, ln in enumerate(lines)
            if COMBAT_RE.search(strip_ink_comment(ln))
        ]
        if not hits:
            warn(sid, tag, "no combat call found")
            continue
        mismatched = []
        for i in hits:
            m = COMBAT_RE.search(strip_ink_comment(lines[i]))
            if (int(m.group(4)), int(m.group(5))) != (allow, after):
                mismatched.append(i)
        if mismatched and not has_todo(lines, tag):
            warn(sid, tag, "evasion args mismatch (assert only)")
            continue
        if mismatched:
            new_lines = list(lines)
            for i in mismatched:
                def repl(m, allow=allow, after=after):
                    return '-> combat(%s, %s, %s, %d, %d, %s)' % (
                        m.group(1), m.group(2), m.group(3), allow, after,
                        m.group(6),
                    )
                new_lines[i] = COMBAT_RE.sub(repl, new_lines[i], count=1)
            new_lines = drop_todo(new_lines, tag)
            put_lines(data, sid, new_lines, suffix)
        elif has_todo(lines, tag):
            put_lines(data, sid, drop_todo(lines, tag), suffix)
        verified += 1
    return verified


EVASION_WINDOW_MARKER = "// P1: evasion window (enrich_p1)"


def pass_evasion_window(data, sids):
    # Sect 123 (review round): evasion offered after the first
    # round only; not evading in round 2 means fight to the death.
    # The engine flag closes the offer after round 2.
    sid = 123
    if sid not in sids:
        return 0
    lines, suffix = get_lines(data, sid)
    if lines is None or EVASION_WINDOW_MARKER in "\n".join(lines):
        return 0
    idxs = [
        i for i, ln in enumerate(lines)
        if "-> combat(" in ln and not ln.strip().startswith("//")
    ]
    if len(idxs) != 1:
        warn(sid, "evasion-window", "want exactly 1 combat call, got %d"
             % len(idxs))
        return 0
    ci = idxs[0]
    new_lines = (lines[:ci]
                 + [EVASION_WINDOW_MARKER,
                    "~ gs_combat_evasion_last_round = 2",
                    lines[ci],
                    "~ gs_combat_evasion_last_round = 0"]
                 + lines[ci + 1:])
    put_lines(data, sid, new_lines, suffix)
    return 1


def pass_evade_deferred(data, sids):
    tag = "evade-deferred"
    done = 0
    for sid, tgt in sorted(EVADE_DEFERRED.items()):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or not has_todo(lines, tag):
            continue
        _fn, knot = get_knot_text(data, CHUNKS, sid)
        has_combat = "-> combat(" in "\n".join(
            strip_ink_comment(ln) for ln in knot.splitlines()
        )
        has_evade_choice = any(
            (p and "evade" in p["label"].lower() and p["target"] == tgt)
            for p in (parse_choice(ln) for ln in lines)
        )
        if not has_combat and has_evade_choice:
            put_lines(data, sid, drop_todo(lines, tag), suffix)
            done += 1
        else:
            warn(sid, tag, "choice-level evade shape not verified")
    return done


def pass_immunity(data, sids):
    tag = "immunity"
    done = 0
    for sid in IMMUNITY_SECTS:
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or not has_todo(lines, tag):
            continue
        _fn, knot = get_knot_text(data, CHUNKS, sid)
        has_combat = "-> combat(" in "\n".join(
            strip_ink_comment(ln) for ln in knot.splitlines()
        )
        if not has_combat:
            put_lines(data, sid, drop_todo(lines, tag), suffix)
            done += 1
        else:
            warn(sid, tag, "combat call present; immunity TODO kept")
    return done


def main():
    try:
        data = load_chunks(FULL, CHUNKS)
    except FileNotFoundError as exc:
        print("ERROR: missing chunk %s" % exc.filename, file=sys.stderr)
        return 1
    sids = sect_ids(data)
    counts = [
        ("nav-mech", pass_nav_mech(data, sids)),
        ("block-gates", pass_block_gates(data, sids)),
        ("temp-mods", pass_temp_mods(data, sids)),
        ("1-link-other", pass_one_link_other(data, sids)),
        ("hand-rnt", pass_hand_rnt(data, sids)),
        ("rnt-prose", pass_rnt_prose(data, sids)),
        ("insert28", pass_insert28(data, sids)),
        ("evasion-window", pass_evasion_window(data, sids)),
        ("evade-rounds-assert", pass_evade_rounds(data, sids)),
        ("evade-deferred", pass_evade_deferred(data, sids)),
        ("immunity", pass_immunity(data, sids)),
    ]
    save_chunks(FULL, data)
    print(
        "enrich_p1: "
        + " ".join("%s=%d" % (name, n) for name, n in counts)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Phase 2 structural enrichment for Book 3 (enrich_p1).

Original code only: transforms draft-emitted Ink structure in the
generated section chunks and clears the structural TODO classes
trailing, nav-mech, temp-mods, 1-link-other, hand-rnt and
evade-deferred, and asserts the evasion arguments of every combat
call (after_rounds is the evasion-unlock round only; no combat
timeout is coded here). The mech-item / mech-nobles TODO classes
are deliberately left untouched (enrich_p2).

Idempotent: every pass keys on its own TODO line or on its own
inserted marker, so a second run changes nothing. Re-runnable
after draft --force regenerates the chunks. Run from the repo
root with no args, as ``python book03/tools/enrich_p1.py`` (the
build.py enrich_pN step declared in book03/book.json).

No book text is embedded: transforms are regexes over Ink
structure plus the small per-section data tables below (section
numbers, targets, condition strings, amounts and evasion args
only). Trailing post-divert text (dropped by the draft label
builder) is recovered at runtime from the source sections via
tools/draft.py.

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
BOOK_ID = BOOK_DIR.name[4:] if BOOK_DIR.name.startswith("book") else "03"

# --- Per-section data (section -> values only, no prose) ---

# Navigation gates on choices: (section, target) -> Ink condition.
# Existing vars/lists only (engine/toolkit.ink + book03/rules.ink).
# Complementary possession partitions gate both branches exactly,
# so no possession state loses every choice. Sect 207 ->237 is a
# stated voluntary spend whose amount lands at the sect237 entry
# (enrich_p2 floors the choice there and codes the entry spend;
# no add-spend is coded here).
NAV_GATES = {
    (16, 37): "(special_items ? MindGem)",
    (16, 69): "(elessin_pipes > 0) and backpack_lost == 0",
    (30, 58): "(backpack_items ? Rope) and backpack_lost == 0",
    (48, 244): "(backpack_items ? Rope)",
    (48, 212): "not (backpack_items ? Rope)",
    (127, 219): "(special_items ? MindGem) and gs_willpower >= 1",
    (131, 82): "((special_items ? EagleKey) or gs_key_eagle != 0)",
    (131, 141): "((special_items ? WolfKey) or gs_key_wolf != 0)",
    (131, 35): "((special_items ? DragonKey) or gs_key_dragon != 0)",
    (205, 231): "((special_items ? EagleKey) or (special_items ? WolfKey) or (special_items ? DragonKey) or (special_items ? SpiderKey) or (backpack_items ? CrystalTowerKeys) or gs_key_eagle != 0 or gs_key_wolf != 0 or gs_key_dragon != 0 or gs_key_spider != 0)",
    (207, 219): "(special_items ? MindGem) and gs_willpower >= 1",
    (264, 217): "(backpack_items ? Rope)",
    (264, 292): "not (backpack_items ? Rope)",
    (280, 301): "(special_items ? MindGem)",
    (309, 20): "(special_items ? Map)",
    (309, 62): "not (special_items ? Map)",
    (315, 301): "(special_items ? MindGem)",
    (320, 301): "(special_items ? MindGem)",
}

# Navigation spends stated in the choice text and coded at the
# choice (Book 2 sect227 shape): none in Book 3. The one stated
# voluntary nav spend (207 ->237) is charged once at the target
# entry by enrich_p2, so no spend is coded here.
NAV_SPENDS = {}

# ENDURANCE threshold splits: section -> (threshold, high target,
# low target) with the high side read as gs_end >= threshold (the
# printed "more than N" side, expressed at N+1 for integer END).
# The draft emitted these condition blocks reversed; the pass
# rewrites the block to the printed directions.
END_THRESHOLDS = {
    92: (17, 44, 283),
    209: (17, 297, 283),
    225: (21, 195, 180),
}

# Staffless-fight Combat Skill penalties (sects 57/322). The
# printed deduction is a TOTAL for the whole fight (-8 without the
# Staff, -6 with the Jewelled Dagger). The engine tunnel already
# applies its own no-Staff branch penalties on top of
# gs_cs + temp_cs_mod (dagger choice net -5, fight-without-magic
# -6 with a side weapon or dagger held, -8 bare-handed), so the
# pre-combat temp modifier here is only the OFFSET that makes the
# tunnel's best branch land on the printed total: dagger held
# -1 (dagger branch -5 -> -6 total), side weapon only -2 (-6 ->
# -8), bare-handed 0 (-8). Sect 57 is staffless on every path
# (scene rush from sect16), so it forces staff_lost = 1. Sect 322
# is conditional ("if you are fighting without your Staff"): the
# offset applies only when staff_lost is already set on arrival
# (sect49 summon restores the Staff; the diplomatic palace entry
# never lost it), and the tunnel's Staff spends stay available
# when the Staff is held. Review round (j): the previous form
# set temp_cs_mod = -6/-8 AND staff_lost = 1, double-counting the
# penalty (-11..-16 effective) and stripping the Staff at sect322
# even after the paid summon at sect49.
STAFFLESS_TEMP_SECTS = (57, 322)
FORCE_STAFFLESS_SECTS = (57,)
TEMP_MOD_MARKER = "// P1: temporary Combat Skill modifier"

# Evasion arguments per combat section: section -> (allow_evasion,
# after_rounds), asserted against every draft combat call. No
# combat in this book offers evasion (sect17 states there is no
# time to evade; sect84 is steering prose with no combat call;
# sect291 evasion is choice-level, see EVADE_DEFERRED), so every
# call asserts (0, 0). after_rounds is the evasion-unlock round
# only and is never used as a combat timeout here.
EVADE_ASSERT = {
    17: (0, 0),
    57: (0, 0),
    64: (0, 0),
    87: (0, 0),
    97: (0, 0),
    108: (0, 0),
    123: (0, 0),
    137: (0, 0),
    178: (0, 0),
    188: (0, 0),
    194: (0, 0),
    243: (0, 0),
    296: (0, 0),
    322: (0, 0),
}

# Sections whose evasion is choice-level navigation (a divert
# choice, no combat tunnel call in the section): verified
# structurally, the TODO line is dropped without inventing any
# combat call. Section -> expected evade choice target.
EVADE_DEFERRED = {
    291: 131,
}

# Hand-RNT conditional modifiers: section -> [(condition, amount)].
# Data fallback for sects whose prompt sentences the draft already
# stripped from the knot bodies.
HAND_RNT_MODS = {
    19: [("(special_items ? MagicTalisman)", 2)],
    310: [("(special_items ? MagicTalisman)", 2)],
    172: [("(special_items ? SilverCharm)", 1),
          ("(special_items ? MagicTalisman)", 1)],
    217: [("(special_items ? SilverCharm)", 1),
          ("(special_items ? MagicTalisman)", 1)],
    246: [("(special_items ? SilverCharm)", 1),
          ("(special_items ? MagicTalisman)", 1)],
}

# Hand-RNT sects the draft pre-coded with the modifier added
# unconditionally: section -> (split threshold, low target, high
# target). The pass replaces the pre-coded segment with a silent
# roll plus the conditional modifier above.
HAND_RNT_PRECODED = {
    19: (3, 13, 77),
    310: (3, 13, 77),
}

# Hand-RNT stat-total shapes: section -> (stat expression,
# threshold, high target, low target). The silent roll is added
# to the current stat total; high side is total >= threshold.
HAND_RNT_STAT = {
    6: ("gs_cs", 15, 248, 93),
    22: ("gs_end", 20, 59, 65),
    44: ("gs_end", 20, 59, 65),
    78: ("gs_willpower", 9, 304, 83),
    290: ("gs_willpower", 9, 304, 83),
}

# Hand-RNT stat-total with a preceding ungated choice: section ->
# (stat, threshold, high, low, keep-target). The kept choice
# stays in the gather; a generic Continue choice leads to an
# internal gather holding the silent roll block.
HAND_RNT_STAT_KEEP = {
    4: ("gs_end", 20, 59, 65, 115),
}

# Hand-RNT bypass shape gated on a Magick: section -> (discipline,
# threshold, bypass target, high target, low target). The roll
# (plus current WILLPOWER) happens only on the bypass-false leg.
HAND_RNT_BYPASS = {
    174: ("Enchantment", 20, 156, 86, 104),
}

# Hand-RNT mixed shape: the knot offers action choices plus two
# roll-range choices. Section -> (low target, high target, split):
# a silent roll is taken on entry and the two range choices are
# gated on it; the action choices stay as drafted.
HAND_RNT_MIXED = {
    121: (139, 145, 5),
}

DISCIPLINES = (
    "Sorcery",
    "Enchantment",
    "Elementalism",
    "Alchemy",
    "Prophecy",
    "Psychomancy",
    "Evocation",
)

WORD_NUMS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
}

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


def ink_escape_body(s):
    s = s.replace("[", "(").replace("]", ")")
    s = s.replace("{", "(").replace("}", ")").replace("#", "\\#")
    stripped = s.lstrip()
    if stripped.startswith(("*", "+", "-", "=", "~", "|", ">", "<", "/", "\\")):
        idx = len(s) - len(stripped)
        s = s[:idx] + "\\" + s[idx:]
    return s


def ink_escape_label(s):
    s = s.replace("[", "(").replace("]", ")")
    s = s.replace("{", "(").replace("}", ")").replace("#", "\\#")
    return s.replace("->", "-").strip()


def meaningful_post(post):
    p = post.strip()
    if p in ("", ".", "?", "!", "'"):
        return False
    if re.match(r"^[\s\.\?\!\'\"‘’“”\-\u2013\u2014:;,()]*$", p):
        return False
    return bool(re.search(r"[A-Za-z]{2,}", p))


def load_source_sections():
    try:
        import draft as draft_mod

        draft_mod.configure(BOOK_ID)
        if not draft_mod.SRC.exists():
            raise FileNotFoundError("source dir")
        return draft_mod.build_sections()
    except Exception as exc:  # materials absent: trailing pass skipped
        print(
            "WARN: enrich_p1 source sections unavailable (%s); "
            "trailing pass skipped" % type(exc).__name__,
            file=sys.stderr,
        )
        return None


# --- trailing: post-divert text dropped by the draft label builder ---

def pass_trailing(data, sids, src_secs):
    tag = "trailing"
    done = 0
    if src_secs is None:
        return 0
    for sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is None or not has_todo(lines, tag):
            continue
        src_choices = [
            c
            for c in src_secs.get(sid, {}).get("choices", [])
            if c.get("target") is not None and meaningful_post(c.get("post", ""))
        ]
        if not src_choices:
            warn(sid, tag, "no source post found")
            continue
        parsed_by_idx = {}
        for i, ln in enumerate(lines):
            p = parse_choice(ln)
            if p:
                parsed_by_idx[i] = p
        if not parsed_by_idx:
            # Single-divert shape: the draft already emitted the post
            # text as a pre-divert body line; nothing to restructure.
            _fn, knot = get_knot_text(data, CHUNKS, sid)
            if len(set(sect_divert_targets(knot))) == 1:
                put_lines(data, sid, drop_todo(lines, tag), suffix)
                done += 1
            else:
                warn(sid, tag, "no choice lines, divert set not single")
            continue
        replacements = {}
        ok = True
        for c in src_choices:
            tgt = c["target"]
            post = c["post"].strip()
            idx = next(
                (i for i, p in parsed_by_idx.items() if p["target"] == tgt), None
            )
            if idx is None:
                ok = False
                break
            p = parsed_by_idx[idx]
            cond_prefix = ("{%s} " % p["cond"]) if p["cond"] else ""
            if re.match(r"^\.\s*\(", post) or post.startswith("("):
                # Parenthetical note class: land as a choice-body line
                # executed only when this choice is taken.
                note = re.sub(r"^\.\s*", "", post) if post.startswith(".") else post
                note = ink_escape_body(note)
                replacements[idx] = [
                    "+ %s[%s] **%s**<br>" % (cond_prefix, p["label"], p["label"]),
                    "    " + note,
                    "    -> sect%d" % tgt,
                ]
            elif post.lower().startswith("and "):
                # Continuation class: complete the choice label.
                core = p["label"][:-1] if p["label"].endswith(".") else p["label"]
                new_label = ink_escape_label(core + " " + post)
                if not new_label.endswith("."):
                    new_label += "."
                replacements[idx] = [
                    "+ %s[%s] **%s**<br> -> sect%d"
                    % (cond_prefix, new_label, new_label, tgt)
                ]
            else:
                ok = False
                break
        if not ok:
            warn(sid, tag, "unhandled post class")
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


# --- nav-mech: coded gates / spends / END thresholds on choices ---

def rewrite_end_threshold(lines, sid):
    """Rewrite a reversed draft END block to the printed directions.

    Expected shape (either direction):
        {gs_end < T:
            -> sectA
        - else:
            -> sectB
        }
    Returns new lines, or None when the shape does not validate.
    """
    thr, high, low = END_THRESHOLDS[sid]
    idx = None
    for i, ln in enumerate(lines):
        if re.match(r"^\s*\{gs_end [<>]=? \d+:\s*$", ln):
            idx = i
            break
    if idx is None or idx + 4 >= len(lines):
        return None
    cur_thr = int(re.search(r"gs_end [<>]=? (\d+):", lines[idx]).group(1))
    # Printed side is "more than cur_thr" (high) vs "thr or less"
    # (low), i.e. the integer split at cur_thr + 1.
    if cur_thr + 1 != thr:
        return None
    div_a = re.search(r"-> sect(\d+)", lines[idx + 1])
    div_b = re.search(r"-> sect(\d+)", lines[idx + 3])
    if not div_a or not div_b or "- else:" not in lines[idx + 2]:
        return None
    if {int(div_a.group(1)), int(div_b.group(1))} != {high, low}:
        return None
    new_lines = list(lines)
    indent = lines[idx][:len(lines[idx]) - len(lines[idx].lstrip())]
    new_lines[idx] = "%s{gs_end >= %d:" % (indent, thr)
    new_lines[idx + 1] = re.sub(r"-> sect\d+", "-> sect%d" % high, lines[idx + 1])
    new_lines[idx + 3] = re.sub(r"-> sect\d+", "-> sect%d" % low, lines[idx + 3])
    return new_lines


def pass_nav_mech(data, sids):
    tag = "nav-mech"
    done = 0
    for sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is None or not has_todo(lines, tag):
            continue
        if sid in END_THRESHOLDS:
            new_lines = rewrite_end_threshold(lines, sid)
            if new_lines is None:
                warn(sid, tag, "END threshold block shape mismatch")
                continue
            put_lines(data, sid, drop_todo(new_lines, tag), suffix)
            done += 1
            continue
        replacements = {}
        applied = False
        for i, ln in enumerate(lines):
            p = parse_choice(ln)
            if not p or p["cond"]:
                continue
            key = (sid, p["target"])
            if key in NAV_SPENDS:
                amt = NAV_SPENDS[key]
                loud = (
                    "**You exert %d WILLPOWER. WILLPOWER remaining: "
                    "{gs_willpower}.**" % amt
                )
                replacements[i] = [
                    "+ [%s] **%s**<br>" % (p["label"], p["label"]),
                    "    ~ spend_willpower(%d)" % amt,
                    "    " + loud,
                    "    -> sect%d" % p["target"],
                ]
                applied = True
            elif key in NAV_GATES:
                cond = NAV_GATES[key]
                replacements[i] = [
                    "+ {%s} [%s] **%s**<br> -> sect%d"
                    % (cond, p["label"], p["label"], p["target"])
                ]
                applied = True
        if not applied:
            # Already-gated knot (defensive): drop the TODO only.
            keys = [k for k in list(NAV_GATES) + list(NAV_SPENDS) if k[0] == sid]
            all_gated = bool(keys) and all(
                any(
                    (parse_choice(ln) or {}).get("target") == t
                    and (parse_choice(ln) or {}).get("cond")
                    for ln in lines
                )
                for _s, t in keys
            )
            if all_gated:
                put_lines(data, sid, drop_todo(lines, tag), suffix)
                done += 1
            else:
                warn(sid, tag, "no gate/spend applied")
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


# --- wish-choice routing: sect133 Elementalism leg ---
# The source routes Elementalism holders to sect78 only "and wish
# to use it"; the draft emitted a forced has_magic partition.
# Replace it with the printed choice (use Elementalism, or fight
# on to sect188), both targets unchanged. The optional weapon
# gift to Tanith in the same section stays uncoded (decisions.log
# (h) deferral: which weapon transfers is unspecified in print).
WISH133_MARKER = "// P1: wish-choice routing (enrich_p1)"


def pass_wish133(data, sids):
    sid = 133
    if sid not in sids:
        return 0
    lines, suffix = get_lines(data, sid)
    if lines is None or any(WISH133_MARKER in ln for ln in lines):
        return 0
    want = [
        "{has_magic(Elementalism):",
        "-> sect78",
        "- else:",
        "-> sect188",
        "}",
    ]
    stripped = [ln.strip() for ln in lines]
    idx = None
    for i in range(len(stripped) - len(want) + 1):
        if stripped[i : i + len(want)] == want:
            idx = i
            break
    if idx is None:
        warn(sid, "wish133", "partition block not found")
        return 0
    block = [
        WISH133_MARKER,
        "+ {has_magic(Elementalism)} [Use Elementalism.] **Use Elementalism.**<br> -> sect78",
        "+ [Fight on through the birds.] **Fight on through the birds.**<br> -> sect188",
    ]
    new_lines = lines[:idx] + block + lines[idx + len(want) :]
    put_lines(data, sid, new_lines, suffix)
    return 1


# --- guard hubs: Backpack items cannot be shown while stored ---
# Review round (k): the Parchment (Backpack) and Glass Rod
# (Backpack) shows at the city gate (95/254/333/348 -> 289/267)
# and palace (136/170/196/208 -> 166/196) were ungated, so they
# stayed selectable throughout the backpack_lost window (sect
# 344 footnote: Backpack and all Backpack Items left in the
# Ethetron, no access until the sect278 recovery) -- the same
# stored-item use review round (j) gated for the Rope (30) and
# Pipe (16). The coin shows (Special pocket items) stay ungated
# per decisions (h) zero-choice avoidance, so every gather keeps
# free choices. Sect 196 has no rod choice (it is the rod
# target knot itself). This pass is TODO-independent (the draft
# tagged these knots mech-item, not nav-mech) and idempotent via
# its marker.
GUARD_BACKPACK_MARKER = "// P1: guard-hub Backpack gate (enrich_p1)"
GUARD_BACKPACK_TARGETS = {
    95: (267, 289),
    136: (166, 196),
    170: (166, 196),
    196: (166,),
    208: (166, 196),
    254: (267, 289),
    333: (267, 289),
    348: (267, 289),
}


def pass_guard_backpack(data, sids):
    done = 0
    for sid, targets in sorted(GUARD_BACKPACK_TARGETS.items()):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or any(GUARD_BACKPACK_MARKER in ln for ln in lines):
            continue
        new_lines = []
        applied = False
        already = False
        for ln in lines:
            p = parse_choice(ln)
            if p and p["target"] in targets and "backpack_lost == 0" in (p["cond"] or ""):
                already = True
                new_lines.append(ln)
            elif p and p["target"] in targets and "backpack_lost == 0" not in (p["cond"] or ""):
                cond = "backpack_lost == 0"
                if p["cond"]:
                    cond = "(%s) and %s" % (p["cond"], cond)
                new_lines.append(
                    "+ {%s} [%s] **%s**<br> -> sect%d"
                    % (cond, p["label"], p["label"], p["target"])
                )
                applied = True
            elif "TODO(" in ln:
                continue
            else:
                new_lines.append(ln)
        if not applied:
            if already:
                # Re-run over built chunks (markers are stripped
                # downstream): choices already carry the gate.
                continue
            warn(sid, "guard-backpack", "no parchment/rod choice gated")
            continue
        put_lines(data, sid, [GUARD_BACKPACK_MARKER] + new_lines, suffix)
        done += 1
    return done


# --- choice labels: draft-generic or truncated labels ---
# Review round (l): the draft label builder strips the clause
# naming the item/power/key, leaving duplicate "Show it to the
# guard (2)." labels at the palace guard hubs (136/170/196/208;
# the city hubs 95/254/333/348 already name the item), duplicate
# "Use it." labels where two different Powers are gated, sect131
# labels asserting only the Tanith branch of an either/or gate,
# directionless sect311 one-sword labels, and truncated win
# labels at sects 57/322. This pass rewrites them from the
# source-verified (sect, target) map below and, for the generic
# "Use it" shapes, from the choice gate itself (named Power or
# MindGem). TODO-independent and idempotent: a rewritten label
# no longer matches any rule, and table targets already carrying
# the new label are left untouched.
LABEL_FIXES = {
    57: {107: "If you have killed the Elessi, or continue and win the combat."},
    131: {82: "Use the Eagle Key.", 141: "Use the Wolf Key.", 35: "Use the Dragon Key."},
    136: {151: "Show him the Copper Coin.", 166: "Show him the Parchment.", 196: "Show him the Glass Rod."},
    170: {136: "Give him the Silver Coin.", 151: "Give him the Copper Coin.", 166: "Show him the Parchment.", 196: "Show him the Glass Rod."},
    196: {151: "Show him the Copper Coin.", 136: "Show him the Silver Coin.", 170: "Show him the Gold Coin.", 166: "Show him the Parchment."},
    208: {170: "Give him the Gold Coin.", 136: "Give him the Silver Coin.", 151: "Give him the Copper Coin.", 166: "Show him the Parchment.", 196: "Show him the Glass Rod."},
    311: {89: "Move diagonally to the left onto a one-sword flagstone.", 11: "Move diagonally to the right onto a one-sword flagstone."},
    322: {107: "If you have killed the Elessi, or continue and win the combat."},
}
GENERIC_USE_RE = re.compile(r"^Use it(?: \(\d+\))?\.$")
GENERIC_PASS_RE = re.compile(r"^Use it to pass the guard undetected(?: \(\d+\))?\.$")
# Multi-line (body) choice first lines carry no -> sectN on the
# choice line itself, so parse_choice misses them; match those
# too (the sect121 MindGem case is handled by the enrich_p2
# sweep instead: its gate is authored after this pass).
CHOICE_BODY_RE = re.compile(
    r"^(\s*\+)\s*(?:\{([^}]*)\}\s*)?\[([^\]]*)\]\s+\*\*(.+?)\*\*(?:<br>)?\s*$"
)


def generic_use_label(label, cond):
    """New label for a draft-generic "Use it" shape, or None."""
    lab = label.strip()
    if GENERIC_USE_RE.match(lab):
        m = re.search(r"has_magic\((\w+)\)", cond)
        if m:
            return "Use %s." % m.group(1)
        if "MindGem" in cond:
            return "Use the MindGem."
        if "elessin_pipes" in cond:
            return "Use the Elessi Pipe."
        if "? Rope" in cond:
            return "Use the Rope."
    elif GENERIC_PASS_RE.match(lab):
        m = re.search(r"has_magic\((\w+)\)", cond)
        if m:
            return "Use %s to pass the guard undetected." % m.group(1)
        if "MindGem" in cond:
            return "Use the MindGem to pass the guard undetected."
    return None


def pass_choice_labels(data, sids):
    done = 0
    for sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is None:
            continue
        new_lines = []
        changed = False
        for ln in lines:
            p = parse_choice(ln)
            new_label = None
            if p:
                cond = p["cond"] or ""
                if sid in LABEL_FIXES and p["target"] in LABEL_FIXES[sid]:
                    if p["label"] != LABEL_FIXES[sid][p["target"]]:
                        new_label = LABEL_FIXES[sid][p["target"]]
                elif GENERIC_USE_RE.match(p["label"].strip()) or GENERIC_PASS_RE.match(p["label"].strip()):
                    new_label = generic_use_label(p["label"], cond)
            if new_label:
                prefix = "+ {%s} " % p["cond"] if p["cond"] else "+ "
                new_lines.append("%s[%s] **%s**<br> -> sect%d" % (prefix, new_label, new_label, p["target"]))
                changed = True
            else:
                mb = CHOICE_BODY_RE.match(ln)
                body_label = generic_use_label(mb.group(3), mb.group(2) or "") if mb else None
                if body_label:
                    prefix = "+ {%s} " % mb.group(2) if mb.group(2) else "+ "
                    new_lines.append("%s[%s] **%s**<br>" % (prefix, body_label, body_label))
                    changed = True
                else:
                    new_lines.append(ln)
        if changed:
            put_lines(data, sid, new_lines, suffix)
            done += 1
    return done


# --- temp-mods: temporary Combat Skill modifiers around combat() ---

def temp_mod_from_lines(lines):
    body = []
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        if s[0] in "+~{-}>#":
            continue
        if "-> combat(" in s:
            continue
        body.append(s)
    text = " ".join(body)
    total = 0
    rounds = 0
    found = False
    for sent in re.split(r"(?<=[.!?])\s+", text):
        low = sent.lower()
        if "combat skill" not in low:
            continue
        m = re.search(
            r"\b(add|increase|deduct|reduce|subtract)\s+(?:only\s+)?(\d+)\b"
            r"[^\.]{0,60}?\bcombat skill\b",
            low,
        )
        if not m:
            continue
        # Conditional sentences (two amounts, possession split)
        # are handled by TEMP_MOD_COND, not by this parser.
        if "unless" in low or "if you possess" in low:
            continue
        sign = 1 if m.group(1) in ("add", "increase") else -1
        amt = int(m.group(2))
        mf = re.search(r"\bfurther\s+(\d+)\b", low)
        if mf:
            amt += int(mf.group(1))
        total += sign * amt
        found = True
        mr = re.search(r"\bfirst\s+(\d+|one|two|three|four|five|six)\s+rounds\b", low)
        if mr:
            tok = mr.group(1)
            rounds = WORD_NUMS.get(tok, int(tok) if tok.isdigit() else 0)
    if not found:
        return None
    return total, rounds


def pass_temp_mods(data, sids):
    tag = "temp-mods"
    done = 0
    targets = sorted(set(STAFFLESS_TEMP_SECTS) | set(sids))
    for sid in targets:
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None:
            continue
        text = "\n".join(lines)
        if TEMP_MOD_MARKER in text:
            continue
        if sid not in STAFFLESS_TEMP_SECTS and todo_tag(tag) not in text:
            continue
        combat_idx = [
            i
            for i, ln in enumerate(lines)
            if "-> combat(" in ln and not ln.strip().startswith("//")
        ]
        if len(combat_idx) != 1:
            warn(sid, tag, "want exactly 1 combat call, got %d" % len(combat_idx))
            continue
        if sid in STAFFLESS_TEMP_SECTS:
            before = [TEMP_MOD_MARKER + " for this combat (enrich_p1)"]
            if sid in FORCE_STAFFLESS_SECTS:
                before.append("~ staff_lost = 1")
                before.append("**Staff lost.**")
            before.append("~ temp_cs_mod = 0")
            before.append("{staff_lost != 0 and has_dagger != 0:")
            before.append("    ~ temp_cs_mod = -1")
            before.append("}")
            before.append(
                "{staff_lost != 0 and has_dagger == 0 and gs_side_weapon != 0:"
            )
            before.append("    ~ temp_cs_mod = -2")
            before.append("}")
            before.append("{staff_lost != 0:")
            before.append(
                "    **PENALTY:** without the Staff, a Combat Skill penalty applies this combat."
            )
            before.append("}")
            before.append("~ temp_cs_mod_rounds = 0")
        else:
            mod = temp_mod_from_lines(lines)
            if mod is None:
                warn(sid, tag, "no modifier parsed from body text")
                continue
            total, rounds = mod
            before = [
                TEMP_MOD_MARKER + " for this combat (enrich_p1)",
                "~ temp_cs_mod = %d" % total,
                "~ temp_cs_mod_rounds = %d" % rounds,
                "**Combat Skill modifier %+d: this combat only.**" % total,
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


# --- hand-rnt: player-picked rolls coded as silent roll_rnt() ---

def _is_prompt_sentence(sent):
    low = sent.lower()
    if "pick a number" in low and "random number table" in low:
        return True
    if "select a number" in low and "random number table" in low:
        return True
    if re.search(r"\bmay add\s+\d+\s+to\b", low):
        return True
    if re.search(r"\badd\s+(?:a further|another|further)\s+\d+\b", low):
        return True
    if re.search(r"\badd\s+\d+\s+to\b[^.]*\bnumber\b", low):
        return True
    return False


def strip_prompt_sentences(line):
    parts = re.split(r"(?<=[.!?])\s+", line.strip())
    kept = [p for p in parts if p and not _is_prompt_sentence(p)]
    return " ".join(kept).strip()


def strip_body_prompts(lines):
    out = []
    for ln in lines:
        s = ln.strip()
        if s and s[0] not in "~{-}>#/":
            stripped = strip_prompt_sentences(ln)
            if s != stripped:
                if stripped:
                    out.append(stripped)
                continue
        out.append(ln)
    return out


def rnt_mods_from_lines(lines):
    body = []
    for ln in lines:
        s = ln.strip()
        if not s or s[0] in "+~{-}>#":
            continue
        if "-> combat(" in s:
            continue
        body.append(s)
    mods = []
    for sent in re.split(r"(?<=[.!?])\s+", " ".join(body)):
        low = sent.lower()
        m_add = re.search(r"\badd\s+(?:a further|another|further\s+)?(\d+)\s+to\b", low)
        if not m_add:
            continue
        amt = int(m_add.group(1))
        m_w = re.search(r"willpower[^.]*?greater than\s+(\d+)", low)
        if m_w:
            cond = "gs_willpower > %d" % int(m_w.group(1))
        elif "silver charm" in low:
            cond = "(special_items ? SilverCharm)"
        elif "talisman" in low:
            cond = "(special_items ? MagicTalisman)"
        elif "chaksu" in low:
            cond = "(special_items ? ChaksuPipes)"
        else:
            disc = next((d for d in DISCIPLINES if d.lower() in low), None)
            if disc is None:
                return None
            cond = "has_magic(%s)" % disc
        mods.append((cond, amt))
    return mods


def rnt_total_block(mods, threshold, low_tgt, high_tgt):
    block = [
        "// P1: RNT total with conditional modifiers "
        "(enrich_p1; silent roll)",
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


def hand_rnt_stat_block(stat, thr, high_tgt, low_tgt, indent=""):
    i = indent
    return [
        i + "// P1: RNT stat total (enrich_p1; silent roll)",
        i + "~ temp roll = roll_rnt()",
        i + "~ temp total = %s + roll" % stat,
        i + "**Total: {total}.**",
        i + "{total >= %d:" % thr,
        i + "    -> sect%d" % high_tgt,
        i + "- else:",
        i + "    -> sect%d" % low_tgt,
        i + "}",
    ]


def hand_rnt_generic_block(sid, parsed, lines):
    # Two total ranges with conditional modifiers (2 choices).
    if len(parsed) != 2:
        return None
    range_re = r"(\d+)\s*[-\u2013\u2014]\s*(\d+)"
    m1 = re.search(range_re, parsed[0]["label"])
    m2 = re.search(range_re, parsed[1]["label"])
    if not m1 or not m2:
        return None
    if int(m1.group(1)) != 0 or int(m2.group(1)) != int(m1.group(2)) + 1:
        return None
    mods = HAND_RNT_MODS.get(sid)
    if mods is None:
        mods = rnt_mods_from_lines(lines)
    if not mods:
        return None
    return rnt_total_block(mods, int(m1.group(2)), parsed[0]["target"],
                            parsed[1]["target"])


def replace_precoded_segment(lines, sid):
    """Replace a draft pre-coded roll segment with the coded block."""
    thr, low_tgt, high_tgt = HAND_RNT_PRECODED[sid]
    mods = HAND_RNT_MODS.get(sid)
    if mods is None:
        return None
    start = None
    for i, ln in enumerate(lines):
        if "roll_rnt()" in strip_ink_comment(ln):
            start = i
            break
    if start is None:
        return None
    if start > 0 and "silent RNT" in lines[start - 1]:
        start -= 1
    # Segment runs to the closing brace of the {roll <= N: block.
    open_idx = None
    for i in range(start, len(lines)):
        if re.search(r"\{roll <= \d+:", lines[i]):
            open_idx = i
            break
    if open_idx is None:
        return None
    close_idx = None
    for i in range(open_idx, len(lines)):
        if lines[i].strip() == "}":
            close_idx = i
            break
    if close_idx is None:
        return None
    seg = "\n".join(lines[start:close_idx + 1])
    if "{roll <= %d:" % thr not in seg:
        return None
    if sorted(set(sect_divert_targets(seg))) != sorted([low_tgt, high_tgt]):
        return None
    block = rnt_total_block(mods, thr, low_tgt, high_tgt)
    return lines[:start] + block + lines[close_idx + 1:]


def _replace_choices_with_block(lines, choice_idx, block):
    first_idx = choice_idx[0]
    built = []
    for i, ln in enumerate(lines):
        if ln.strip() == todo_tag("hand-rnt"):
            continue
        if i in choice_idx:
            if i == first_idx:
                built.extend(block)
            continue
        built.append(ln)
    return built


def pass_hand_rnt(data, sids):
    tag = "hand-rnt"
    done = 0
    for sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is None or not has_todo(lines, tag):
            continue
        parsed = []
        choice_idx = []
        for i, ln in enumerate(lines):
            p = parse_choice(ln)
            if p:
                parsed.append(p)
                choice_idx.append(i)
        new_lines = None
        if sid in HAND_RNT_MIXED:
            low_tgt, high_tgt, split = HAND_RNT_MIXED[sid]
            targets = [p["target"] for p in parsed]
            if low_tgt not in targets or high_tgt not in targets:
                warn(sid, tag, "mixed roll-range choices not found")
                continue
            built = []
            inserted = False
            for i, ln in enumerate(lines):
                if ln.strip() == todo_tag(tag):
                    continue
                if i == choice_idx[0] and not inserted:
                    built.append(
                        "// P1: silent pick for roll-range choices (enrich_p1)"
                    )
                    built.append("~ temp roll = roll_rnt()")
                    built.append("**Pick: {roll}.**")
                    inserted = True
                p = parse_choice(ln)
                if p and p["target"] == low_tgt:
                    built.append(
                        "+ {roll <= %d} [%s] **%s**<br> -> sect%d"
                        % (split, p["label"], p["label"], low_tgt)
                    )
                elif p and p["target"] == high_tgt:
                    built.append(
                        "+ {roll >= %d} [%s] **%s**<br> -> sect%d"
                        % (split + 1, p["label"], p["label"], high_tgt)
                    )
                else:
                    built.append(ln)
            new_lines = strip_body_prompts(built)
        elif sid in HAND_RNT_BYPASS:
            disc, thr, tgt_bypass, tgt_high, tgt_low = HAND_RNT_BYPASS[sid]
            targets = [p["target"] for p in parsed]
            if targets != [tgt_bypass, tgt_high, tgt_low]:
                warn(sid, tag, "bypass shape mismatch")
                continue
            block = [
                "// P1: Magick bypass else RNT stat total (enrich_p1; silent roll)",
                "{has_magic(%s):" % disc,
                "    -> sect%d" % tgt_bypass,
                "- else:",
                "    ~ temp roll = roll_rnt()",
                "    ~ temp total = gs_willpower + roll",
                "    **Total: {total}.**",
                "    {total >= %d:" % thr,
                "        -> sect%d" % tgt_high,
                "    - else:",
                "        -> sect%d" % tgt_low,
                "    }",
                "}",
            ]
            new_lines = strip_body_prompts(
                _replace_choices_with_block(lines, choice_idx, block)
            )
        elif sid in HAND_RNT_STAT_KEEP:
            stat, thr, high_tgt, low_tgt, keep_tgt = HAND_RNT_STAT_KEEP[sid]
            targets = [p["target"] for p in parsed]
            if keep_tgt not in targets or high_tgt not in targets or low_tgt not in targets:
                warn(sid, tag, "stat-keep shape mismatch")
                continue
            gather = "rnt%d_done" % sid
            block = [
                "+ [Continue.] **Continue.**<br> -> %s" % gather,
                "- (%s)" % gather,
            ] + hand_rnt_stat_block(stat, thr, high_tgt, low_tgt)
            built = []
            inserted = False
            for i, ln in enumerate(lines):
                if ln.strip() == todo_tag(tag):
                    continue
                if i in choice_idx:
                    p = parse_choice(ln)
                    if p and p["target"] == keep_tgt:
                        built.append(ln)
                    elif not inserted:
                        # Generic Continue leg, inserted once at the
                        # first non-kept choice position.
                        built.extend(block)
                        inserted = True
                    continue
                built.append(ln)
            if not inserted:
                warn(sid, tag, "stat-keep Continue leg not inserted")
                continue
            new_lines = strip_body_prompts(built)
        elif sid in HAND_RNT_STAT:
            stat, thr, high_tgt, low_tgt = HAND_RNT_STAT[sid]
            targets = [p["target"] for p in parsed]
            if sorted(targets) != sorted([high_tgt, low_tgt]):
                warn(sid, tag, "stat-total shape mismatch")
                continue
            block = hand_rnt_stat_block(stat, thr, high_tgt, low_tgt)
            new_lines = strip_body_prompts(
                _replace_choices_with_block(lines, choice_idx, block)
            )
        elif sid in HAND_RNT_PRECODED:
            replaced = replace_precoded_segment(lines, sid)
            if replaced is None:
                warn(sid, tag, "pre-coded segment shape mismatch")
                continue
            new_lines = strip_body_prompts(drop_todo(replaced, tag))
        else:
            block = hand_rnt_generic_block(sid, parsed, lines) if parsed else None
            if block is None:
                warn(sid, tag, "unhandled hand-rnt knot shape")
                continue
            new_lines = strip_body_prompts(
                _replace_choices_with_block(lines, choice_idx, block)
            )
        put_lines(data, sid, new_lines, suffix)
        done += 1
    return done


# --- evade-rounds / evade-deferred: per-section evasion args ---

def pass_evade_rounds(data, sids):
    """Assert every combat call's evasion args; set them only where
    an evade-rounds TODO is present (none in Book 3).
    Returns the number of combat knots verified."""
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
        verified += 1
    return verified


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


def main():
    try:
        data = load_chunks(FULL, CHUNKS)
    except FileNotFoundError as exc:
        print("ERROR: missing chunk %s" % exc.filename, file=sys.stderr)
        return 1
    sids = sect_ids(data)
    src_secs = load_source_sections()
    counts = [
        ("trailing", pass_trailing(data, sids, src_secs)),
        ("nav-mech", pass_nav_mech(data, sids)),
        ("wish133", pass_wish133(data, sids)),
        ("guard-backpack", pass_guard_backpack(data, sids)),
        ("choice-labels", pass_choice_labels(data, sids)),
        ("temp-mods", pass_temp_mods(data, sids)),
        ("1-link-other", pass_one_link_other(data, sids)),
        ("hand-rnt", pass_hand_rnt(data, sids)),
        ("evade-rounds-assert", pass_evade_rounds(data, sids)),
        ("evade-deferred", pass_evade_deferred(data, sids)),
    ]
    save_chunks(FULL, data)
    print(
        "enrich_p1: "
        + " ".join("%s=%d" % (name, n) for name, n in counts)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

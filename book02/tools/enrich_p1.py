#!/usr/bin/env python3
"""Phase 3a structural enrichment for Book 2 (enrich_p1).

Original code only: transforms draft-emitted Ink structure in the
generated section chunks and clears the structural TODO classes
trailing, nav-mech, temp-mods (including the subtract-form sects the
draft detector misses), 1-link-other, hand-rnt, evade-deferred, and
asserts the evade-rounds arguments. The mech-item / mech-nobles /
mech-meal TODO classes are deliberately left untouched (Phase 3b).

Idempotent: every pass keys on its own TODO line or on its own
inserted marker, so a second run changes nothing. Re-runnable after
draft --force regenerates the chunks. Run from the repo root with
no args, as ``python book02/tools/enrich_p1.py`` (the build.py
enrich_pN step declared in book02/book.json).

No book text is embedded: transforms are regexes over Ink structure
plus the small per-section data tables below (section numbers,
targets, condition strings, amounts and evasion args only).
Trailing post-divert text (dropped by the draft label builder) is
recovered at runtime from the source sections via tools/draft.py.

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
BOOK_ID = BOOK_DIR.name[4:] if BOOK_DIR.name.startswith("book") else "02"

# --- Per-section data (section -> values only, no prose) ---

# Navigation gates on choices: (section, target) -> Ink condition.
# Existing vars/lists only (engine/toolkit.ink + book02/rules.ink).
# Complementary possession partitions gate both branches exactly,
# so no possession state loses every choice. Non-partition item
# choices with a printed wish-only precondition stay ungated (the
# Black Rod choice at sect 122, as at the sects 113/143/272 hubs).
NAV_GATES = {
    (6, 238): "(special_items ? MindGem)",
    (6, 55): "not (special_items ? MindGem)",
    (85, 157): "(backpack_items ? Rope)",
    (85, 304): "not (backpack_items ? Rope)",
    (122, 143): "(special_items ? MindGem)",
    (186, 164): "(backpack_items ? Rope)",
    (186, 294): "not (backpack_items ? Rope)",
    (227, 63): "(special_items ? MindGem)",
}

# Navigation spends: (section, target) -> WILLPOWER amount spent in
# the choice body (loud line follows). No willpower floor gate is
# coded at sect 227: it has no ungated fallback choice, so a floor
# could hide every choice; spend_willpower may go negative.
NAV_SPENDS = {
    (227, 107): 2,
    (227, 24): 3,
}

# ENDURANCE threshold splits: section -> (threshold, high target,
# low target). The draft emitted these condition blocks reversed;
# the pass rewrites the block to the printed directions.
END_THRESHOLDS = {
    18: (15, 62, 70),
    164: (12, 191, 277),
    169: (10, 232, 202),
    171: (10, 66, 202),
}

# Sect 214 nav choice is a self-assessed food-sufficiency split with
# no numeric printed threshold: verified structurally and the
# nav-mech TODO dropped without inventing a gate. The mech-meal
# TODO in the same knot stays for Phase 3b.
NAV_VERIFY_DROP = {
    214: (32, 195),
}

# Temporary Combat Skill modifiers: section -> expected total for
# the whole combat (rounds 0). Sect 83 is the draft-flagged add
# form; sects 20/61/82/116/123 are the subtract form the draft
# detector misses (no TODO), coded from this table. The pass still
# parses the amount from the knot body text and refuses to code on
# a table mismatch.
TEMP_MOD_TABLE = {
    20: -2,
    61: -2,
    82: -2,
    83: 2,
    116: -2,
    123: -2,
}
TEMP_MOD_MARKER = "// P1: temporary Combat Skill modifier"

# Evasion arguments per combat section: section -> (allow_evasion,
# after_rounds), asserted against every draft combat call. Sect 163
# is the only allow_evasion=1 case at the draft stage (after_rounds
# 0: offered from round 1); review round (o) in enrich_p2 then
# moves sect 163's evasion to a pre-combat choice and rewrites the
# tunnel to allow_evasion=0 (final shape pinned in qa_config.py).
# Sect 83 (combat call present,
# evasion noun in prose only, no evade exit) and the cannot-evade
# combat sects 20/61/123 correctly assert 0.
EVADE_ASSERT = {
    4: (0, 0),
    10: (0, 0),
    11: (0, 0),
    20: (0, 0),
    39: (0, 0),
    61: (0, 0),
    82: (0, 0),
    83: (0, 0),
    99: (0, 0),
    116: (0, 0),
    123: (0, 0),
    134: (0, 0),
    163: (1, 0),
    176: (0, 0),
    251: (0, 0),
    254: (0, 0),
    273: (0, 0),
    301: (0, 0),
}

# Sections whose evasion is choice-level navigation (a divert
# choice, no combat tunnel call in the section): verified
# structurally, the TODO line is dropped without inventing any
# combat call. Section -> expected evade choice target.
EVADE_DEFERRED = {
    23: 243,
    105: 185,
    115: 283,
    140: 25,
    231: 84,
    245: 243,
}

# Sect 241 is an evasion-noun sect with no combat call, no evade
# choice and a single exit; nothing is coded there.

# Hand-RNT conditional modifiers: section -> [(condition, amount)].
# Data fallback for sects whose prompt sentences the draft already
# stripped from the knot bodies.
HAND_RNT_MODS = {
    5: [("(special_items ? MagicTalisman)", 2),
        ("(special_items ? SilverCharm)", 1)],
    89: [("(special_items ? MagicTalisman)", 2)],
    146: [("(special_items ? ChaksuPipes)", 3)],
}

# Hand-RNT sects the draft pre-coded with the modifier added
# unconditionally: section -> (split threshold, low target, high
# target). The pass replaces the pre-coded segment with a silent
# roll plus the conditional modifier above.
HAND_RNT_PRECODED = {
    89: (4, 110, 100),
    146: (5, 42, 289),
}

# Hand-RNT ENDURANCE-bypass shape: section -> (bypass threshold,
# bypass target, low target, high target). The roll happens only
# on the bypass-false leg.
HAND_RNT_BYPASS = {
    153: (10, 19, 27, 33),
}

# Hand-RNT single-exit shape: section -> expected target. The
# draft roll and loud pick line are verified in place; the END
# loss equal to the pick is a Phase 3b body effect (with the
# mech-item TODO in the same knot), not coded here.
HAND_RNT_SINGLE = {
    45: 71,
}

# Footnote cross-reference verification: section -> (printed main
# target, footnote cf. target). Sect 162's footnote link is a
# cross-reference to the alternate healing sect (reached from
# sect 145 by the complementary leaf partition), not a player
# choice in sect 162, so no divert is coded; a marker line records
# the verdict in the chunk. The footnote WILLPOWER cost is a
# Phase 3b body effect, not coded here.
FOOTNOTE_VERIFY = {
    162: (59, 120),
}
FOOTNOTE_MARKER = "// P1: footnote cf. link verified non-choice (enrich_p1)"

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
    if cur_thr != thr:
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
        if sid in NAV_VERIFY_DROP:
            parsed = [parse_choice(ln) for ln in lines]
            targets = tuple(p["target"] for p in parsed if p)
            if targets == NAV_VERIFY_DROP[sid] and all(
                not p["cond"] for p in parsed if p
            ):
                put_lines(data, sid, drop_todo(lines, tag), suffix)
                done += 1
            else:
                warn(sid, tag, "verify-drop shape mismatch")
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
            # Spend choices carry their spend in the body, so a
            # gated spend choice above counts as applied, not here.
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
    formula = False
    found = False
    for sent in re.split(r"(?<=[.!?])\s+", text):
        low = sent.lower()
        if "combat skill" not in low:
            continue
        if "mental" in low and "willpower" in low and "endurance" in low:
            formula = True
            found = True
            continue
        m = re.search(
            r"\b(add|increase|deduct|reduce|subtract)\s+(\d+)\b"
            r"[^.]{0,60}?\bcombat skill\b",
            low,
        )
        if not m:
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
    return formula, total, rounds


def pass_temp_mods(data, sids):
    tag = "temp-mods"
    done = 0
    targets = sorted(set(TEMP_MOD_TABLE) | set(sids))
    for sid in targets:
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None:
            continue
        text = "\n".join(lines)
        if TEMP_MOD_MARKER in text:
            continue
        if sid not in TEMP_MOD_TABLE and todo_tag(tag) not in text:
            continue
        combat_idx = [
            i
            for i, ln in enumerate(lines)
            if "-> combat(" in ln and not ln.strip().startswith("//")
        ]
        if len(combat_idx) != 1:
            warn(sid, tag, "want exactly 1 combat call, got %d" % len(combat_idx))
            continue
        mod = temp_mod_from_lines(lines)
        if mod is None:
            warn(sid, tag, "no modifier parsed from body text")
            continue
        formula, total, rounds = mod
        expected = TEMP_MOD_TABLE.get(sid)
        if expected is not None and not formula and total != expected:
            warn(
                sid,
                tag,
                "parsed total %+d != table %+d" % (total, expected),
            )
            continue
        if formula:
            expr = "(gs_willpower + gs_end) - gs_cs"
            loud = (
                "**Combat Skill modifier: mental total "
                "{gs_willpower + gs_end} for this combat.**"
            )
        else:
            expr = str(total)
            if rounds > 0:
                loud = "**Combat Skill modifier %+d for the first %d rounds.**" % (
                    total,
                    rounds,
                )
            else:
                loud = "**Combat Skill modifier %+d: this combat only.**" % total
        before = [
            TEMP_MOD_MARKER + " for this combat (enrich_p1)",
            "~ temp_cs_mod = " + expr,
            "~ temp_cs_mod_rounds = %d" % rounds,
            loud,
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
    if re.search(r"\bmay add\s+\d+\s+to\b", low):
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
        m_add = re.search(r"\badd\s+(\d+)\s+to\b", low)
        if not m_add:
            continue
        amt = int(m_add.group(1))
        m_w = re.search(r"willpower[^.]*?greater than\s+(\d+)", low)
        if m_w:
            cond = "gs_willpower > %d" % int(m_w.group(1))
        elif "silver charm" in low:
            cond = "(special_items ? SilverCharm)"
        elif "magic talisman" in low:
            cond = "(special_items ? MagicTalisman)"
        elif "chaksu pipes" in low:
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


def hand_rnt_bypass_block(sid, parsed):
    thr, tgt_bypass, tgt_low, tgt_high = HAND_RNT_BYPASS[sid]
    if [p["target"] for p in parsed] != [tgt_bypass, tgt_low, tgt_high]:
        return None
    if "endurance" not in parsed[0]["label"].lower():
        return None
    nums = [int(x) for x in re.findall(r"\d+", parsed[0]["label"])]
    if nums != [thr]:
        return None
    return [
        "// P1: ENDURANCE bypass else RNT range split "
        "(enrich_p1; silent roll)",
        "{gs_end >= %d:" % thr,
        "    -> sect%d" % tgt_bypass,
        "- else:",
        "    ~ temp roll = roll_rnt()",
        "    **Total: {roll}.**",
        "    {roll <= 5:",
        "        -> sect%d" % tgt_low,
        "    - else:",
        "        -> sect%d" % tgt_high,
        "    }",
        "}",
    ]


def hand_rnt_generic_block(sid, parsed, lines):
    # Shape B: two total ranges with conditional modifiers (2 choices).
    if len(parsed) != 2:
        return None
    range_re = r"(\d+)\s*[-\u2013\u2014]\s*(\d+)"
    m1 = re.search(range_re, parsed[0]["label"])
    m2 = re.search(range_re, parsed[1]["label"])
    if not m1 or not m2:
        return None
    if int(m1.group(1)) != 0 or int(m2.group(1)) != int(m1.group(2)) + 1:
        return None
    mods = rnt_mods_from_lines(lines)
    if mods is None:
        return None
    if not mods:
        mods = HAND_RNT_MODS.get(sid)
        if mods is None:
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
        text = "\n".join(lines)
        new_lines = None
        if sid in HAND_RNT_SINGLE:
            tgt = HAND_RNT_SINGLE[sid]
            if (
                "roll_rnt()" in text
                and "You pick {roll}" in text
                and sect_divert_targets(text) == [tgt]
            ):
                new_lines = strip_body_prompts(drop_todo(lines, tag))
            else:
                warn(sid, tag, "single-exit roll shape not verified")
                continue
        elif sid in HAND_RNT_BYPASS:
            block = hand_rnt_bypass_block(sid, parsed) if parsed else None
            if block is None:
                warn(sid, tag, "bypass shape mismatch")
                continue
            first_idx = choice_idx[0]
            built = []
            for i, ln in enumerate(lines):
                if ln.strip() == todo_tag(tag):
                    continue
                if i in choice_idx:
                    if i == first_idx:
                        built.extend(block)
                    continue
                built.append(ln)
            new_lines = strip_body_prompts(built)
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
            first_idx = choice_idx[0]
            built = []
            for i, ln in enumerate(lines):
                if ln.strip() == todo_tag(tag):
                    continue
                if i in choice_idx:
                    if i == first_idx:
                        built.extend(block)
                    continue
                built.append(ln)
            new_lines = strip_body_prompts(built)
        put_lines(data, sid, new_lines, suffix)
        done += 1
    return done


# --- evade-rounds / evade-deferred: per-section evasion args ---

def pass_evade_rounds(data, sids):
    """Assert every combat call's evasion args; set them only where
    an evade-rounds TODO is present (none in Book 2 at Phase 3a).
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


# --- footnote cf. link: verify non-choice, record marker ---

def pass_footnote_verify(data, sids):
    tag = "footnote-verify"
    done = 0
    for sid, (main_tgt, _cf_tgt) in sorted(FOOTNOTE_VERIFY.items()):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or FOOTNOTE_MARKER in "\n".join(lines):
            continue
        _fn, knot = get_knot_text(data, CHUNKS, sid)
        if sorted(set(sect_divert_targets(knot))) == [main_tgt]:
            new_lines = list(lines)
            insert_at = 1 if new_lines and new_lines[0].startswith("===") else 0
            new_lines.insert(insert_at, FOOTNOTE_MARKER)
            put_lines(data, sid, new_lines, suffix)
            done += 1
        else:
            warn(sid, tag, "main divert set mismatch")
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
        ("temp-mods", pass_temp_mods(data, sids)),
        ("1-link-other", pass_one_link_other(data, sids)),
        ("hand-rnt", pass_hand_rnt(data, sids)),
        ("evade-rounds-assert", pass_evade_rounds(data, sids)),
        ("evade-deferred", pass_evade_deferred(data, sids)),
        ("footnote-verify", pass_footnote_verify(data, sids)),
    ]
    save_chunks(FULL, data)
    print(
        "enrich_p1: "
        + " ".join("%s=%d" % (name, n) for name, n in counts)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

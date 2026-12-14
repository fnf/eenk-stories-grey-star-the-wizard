#!/usr/bin/env python3
"""Phase 4a structural enrichment for Book 1 (enrich_p1).

Original code only: transforms draft-emitted Ink structure in the
generated section chunks and clears the structural TODO classes
trailing, nav-mech, temp-mods, 1-link-other, hand-rnt, evade-rounds
and evade-deferred. The mech-item / mech-nobles / mech-meal TODO
classes are deliberately left untouched (Phase 4b).

Idempotent: every pass keys on its own TODO line, so a second run
(no TODOs left) changes nothing. Re-runnable after draft --force
regenerates the chunks. Run from the repo root with no args, as
``python book01/tools/enrich_p1.py`` (build.py enrich_pN step).

No book text is embedded: transforms are regexes over Ink structure
and mechanic keywords, plus the small per-section data tables below
(section numbers, targets, condition strings and evasion args only).
Trailing post-divert text (dropped by the draft label builder) is
recovered at runtime from the source sections via tools/draft.py.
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
BOOK_ID = BOOK_DIR.name[4:] if BOOK_DIR.name.startswith("book") else "01"

# --- Per-section data (section -> values only, no prose) ---

# Navigation gates: (section, target) -> Ink condition expression.
# Existing vars/lists only (engine/toolkit.ink + book01/rules.ink).
# Phase 4b migrated the Phase 4a minimal gate flags onto the item
# LISTs in rules.ink (single source of truth): conditions below test
# LIST membership, and enrich_p2 pickup/use code writes the LISTs.
NAV_GATES = {
    (18, 264): "(special_items ? Medallion) and (backpack_items ? PinkLiquid)",
    (19, 35): "(backpack_items ? Torch) and (backpack_items ? Tinderbox)",
    # Review round 3: printed possession partitions draft left
    # ungated (exact complements, so no state loses both choices).
    (10, 51): "gs_kazim_stone != 0",
    (10, 90): "gs_kazim_stone == 0",
    (34, 133): "nobles > 0",
    (65, 72): "(herb_pouch_items ? YabariOintment)",
    (65, 83): "not (herb_pouch_items ? YabariOintment)",
    (176, 153): "(special_items ? GaolersKeys)",
    (178, 160): "laumspur_doses > 0 or pouch_laumspur_doses > 0",
    (292, 346): "(special_items ? Amulet)",
    (292, 199): "not (special_items ? Amulet)",
    (42, 216): "has_dagger != 0",
    (42, 262): "(special_items ? OtherWeapon)",
    (74, 194): "(backpack_items ? Rope)",
    (74, 219): "not (backpack_items ? Rope)",
    (98, 108): "(backpack_items ? Torch) and (backpack_items ? Tinderbox)",
    (151, 297): (
        "has_herb_pouch != 0 and empty_vials >= 1 "
        "and (herb_pouch_items ? Saltpetre) "
        "and (herb_pouch_items ? Sulphur) "
        "and (herb_pouch_items ? EzeranCrystals)"
    ),
    (170, 73): "(herb_pouch_items ? EzeranAcid)",
    (170, 159): "has_magic(Sorcery)",
}

# Navigation spends: (section, target) -> WILLPOWER amount spent by
# taking the choice (choice-body spend, loud feedback line follows).
NAV_SPENDS = {
    (19, 46): 1,
    (98, 115): 1,
}

# Evasion args per section: section -> (allow_evasion, after_rounds).
# after_rounds is the opening round parsed from the section text
# (evade becomes offerable from that round; engine timeout semantics
# are documented in engine/toolkit.ink combat()).
EVADE_ROUNDS = {
    133: (1, 2),
    154: (1, 1),
}

# Sections whose evasion is choice-level navigation (a divert choice,
# no combat tunnel call in the section): verified structurally, the
# TODO line is dropped without inventing any combat call.
EVADE_DEFERRED = (266, 331)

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
    if re.match(r"^[\s\.\?\!\'\"\u2018\u2019\u201c\u201d\-\u2013\u2014:;,()]*$", p):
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
        if lines is None or todo_tag(tag) not in "\n".join(lines):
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


# --- nav-mech: coded gates / spends on navigation choices ---

def pass_nav_mech(data, sids):
    tag = "nav-mech"
    done = 0
    # Review round 3: knots with NAV_GATES/NAV_SPENDS entries are
    # processed even when the draft emitted no nav-mech TODO for
    # them (the sects 10/34/65/176/178/292 possession partitions
    # were left ungated without a TODO). Already-gated choices are
    # skipped by the condition check below, so this is idempotent.
    gate_sids = {s for (s, _t) in list(NAV_GATES) + list(NAV_SPENDS)}
    for sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is None:
            continue
        if todo_tag(tag) not in "\n".join(lines) and sid not in gate_sids:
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
                cond = "gs_willpower >= %d" % amt
                loud = (
                    "**You exert %d WILLPOWER. WILLPOWER remaining: "
                    "{gs_willpower}.**" % amt
                )
                replacements[i] = [
                    "+ {%s} [%s] **%s**<br>" % (cond, p["label"], p["label"]),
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
                for s, t in keys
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
    for sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is None or todo_tag(tag) not in "\n".join(lines):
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
            "// P1: temporary Combat Skill modifier for this combat (enrich_p1)",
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
        if lines is None or todo_tag(tag) not in "\n".join(lines):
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
        else:
            disc = next((d for d in DISCIPLINES if d.lower() in low), None)
            if disc is None:
                return None
            cond = "has_magic(%s)" % disc
        mods.append((cond, amt))
    return mods


# Review round 2: the draft prompt-stripping pass deletes the
# "may add N" sentences before this pass runs, so body-parsed
# modifiers come back empty for the affected sects. Data-only
# fallback table (condition, amount) keyed by section; used only
# when the body parse finds no modifiers, and absence of both is a
# loud warn upstream (block None), never a silent unmodified roll.
HAND_RNT_MODS = {
    49: [("(special_items ? SilverCharm)", 1), ("gs_willpower > 10", 2)],
}


def hand_rnt_block(parsed_choices, lines, sid=None):
    # Shape A: discipline bypass, else parity roll (3 choices).
    if len(parsed_choices) == 3 and parsed_choices[0]["cond"]:
        m = re.search(r"has_magic\((\w+)\)", parsed_choices[0]["cond"])
        d2 = [int(x) for x in re.findall(r"\d+", parsed_choices[1]["label"])]
        d3 = [int(x) for x in re.findall(r"\d+", parsed_choices[2]["label"])]
        if (
            m
            and d2
            and d3
            and all(d % 2 == 0 for d in d2)
            and all(d % 2 == 1 for d in d3)
        ):
            evens = sorted(set(d2) | {0})
            cond_expr = " or ".join("roll == %d" % d for d in evens)
            return [
                "// P1: discipline bypass else parity RNT (enrich_p1; silent roll)",
                "{%s:" % parsed_choices[0]["cond"],
                "    -> sect%d" % parsed_choices[0]["target"],
                "- else:",
                "    ~ temp roll = roll_rnt()",
                "    {%s:" % cond_expr,
                "        **Even number picked.**",
                "        -> sect%d" % parsed_choices[1]["target"],
                "    - else:",
                "        **Odd number picked.**",
                "        -> sect%d" % parsed_choices[2]["target"],
                "    }",
                "}",
            ]
    # Shape B: two total ranges with conditional modifiers (2 choices).
    if len(parsed_choices) == 2:
        range_re = r"(\d+)\s*[\-\u2013\u2014]\s*(\d+)"
        m1 = re.search(range_re, parsed_choices[0]["label"])
        m2 = re.search(range_re, parsed_choices[1]["label"])
        if m1 and m2:
            mods = rnt_mods_from_lines(lines)
            if mods is None:
                return None
            if not mods:
                mods = HAND_RNT_MODS.get(sid)
                if mods is None:
                    return None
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
            block.append("{roll <= %d:" % int(m1.group(2)))
            block.append("    -> sect%d" % parsed_choices[0]["target"])
            block.append("- else:")
            block.append("    -> sect%d" % parsed_choices[1]["target"])
            block.append("}")
            return block
    return None


def pass_hand_rnt(data, sids):
    tag = "hand-rnt"
    done = 0
    for sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is None or todo_tag(tag) not in "\n".join(lines):
            continue
        parsed = []
        choice_idx = []
        for i, ln in enumerate(lines):
            p = parse_choice(ln)
            if p:
                parsed.append(p)
                choice_idx.append(i)
        block = hand_rnt_block(parsed, lines, sid) if parsed else None
        if block is None:
            warn(sid, tag, "unhandled hand-rnt knot shape")
            continue
        first_idx = choice_idx[0]
        new_lines = []
        for i, ln in enumerate(lines):
            if ln.strip() == todo_tag(tag):
                continue
            if i in choice_idx:
                if i == first_idx:
                    new_lines.extend(block)
                continue
            s = ln.strip()
            if s and s[0] not in "~{-}>#/":
                stripped = strip_prompt_sentences(ln)
                if s != stripped:
                    if stripped:
                        new_lines.append(stripped)
                    continue
            new_lines.append(ln)
        put_lines(data, sid, new_lines, suffix)
        done += 1
    return done


# --- evade-rounds / evade-deferred: per-section evasion args ---

def pass_evade_rounds(data, sids):
    tag = "evade-rounds"
    done = 0
    for sid, (allow, after) in sorted(EVADE_ROUNDS.items()):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or todo_tag(tag) not in "\n".join(lines):
            continue
        hits = [i for i, ln in enumerate(lines) if COMBAT_RE.search(strip_ink_comment(ln))]
        if not hits:
            warn(sid, tag, "no combat call found")
            continue
        new_lines = list(lines)
        for i in hits:
            def repl(m, allow=allow, after=after):
                return '-> combat(%s, %s, %s, %d, %d, %s)' % (
                    m.group(1),
                    m.group(2),
                    m.group(3),
                    allow,
                    after,
                    m.group(6),
                )

            new_lines[i] = COMBAT_RE.sub(repl, new_lines[i], count=1)
        new_lines = drop_todo(new_lines, tag)
        put_lines(data, sid, new_lines, suffix)
        done += 1
    return done


def pass_evade_deferred(data, sids):
    tag = "evade-deferred"
    done = 0
    for sid in EVADE_DEFERRED:
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or todo_tag(tag) not in "\n".join(lines):
            continue
        _fn, knot = get_knot_text(data, CHUNKS, sid)
        has_combat = "-> combat(" in "\n".join(
            strip_ink_comment(ln) for ln in knot.splitlines()
        )
        has_evade_choice = any(
            (p and "evade" in p["label"].lower())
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
        ("temp-mods", pass_temp_mods(data, sids)),
        ("1-link-other", pass_one_link_other(data, sids)),
        ("hand-rnt", pass_hand_rnt(data, sids)),
        ("evade-rounds", pass_evade_rounds(data, sids)),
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

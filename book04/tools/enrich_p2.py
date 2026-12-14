#!/usr/bin/env python3
"""Phase 2 mechanic enrichment for Book 4 (enrich_p2).

Original code only: codes the printed item, currency, spend and
combat-route mechanics draft.py left as TODO(mech-item) /
TODO(mech-nobles) or uncoded, and applies the Book 4 rulings in
decisions.log: mandated-magic shortfall splits (a2) at sects
104/112/139/175/193, Higher-Magick possession gates via
has_higher_magic(), Moonstone use tracking at coded use sites,
Phinomel Pod pickups and the sect355 permanent Combat Skill gain,
Tarama Seed pickup and free out-of-combat use choices, generic
side-weapon pickups, and the invulnerability-protection state
(potion at sects 49/8/84/294, Thaumaturgy casts at sects 19/91).

Idempotent: every pass keys on its own TODO line, marker,
condition already-correct test or pre-replacement text, so a
second run changes nothing and a re-run after draft --force
re-applies cleanly. Run from the repo root with no args, as
``python book04/tools/enrich_p2.py``.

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

TAGS = ("mech-item", "mech-nobles")
CHOICE_RE = re.compile(
    r"^(\s*\+)\s*(?:\{([^}]*)\}\s*)?\[([^\]]*)\]\s+\*\*(.+?)\*\*\s*->\s*sect(\d+)\s*$"
)
TOP_DIVERT_RE = re.compile(r"^->\s*sect\d+\s*$")
BODY_MARKER = "// P2: body stat effects (enrich_p2)"
BRANCH_MARKER = "// P2: branch spend (enrich_p2)"
MANDATED_MARKER = "// P2: mandated-magic shortfall (enrich_p2)"
PHINOMEL_USE_MARKER = "// P2: Phinomel Pods used (enrich_p2)"
PROTECTION_MARKER = "// P2: invulnerability protection (enrich_p2)"
ROUND_LIMIT_MARKER = "// P2: round limit (enrich_p2)"


def todo_tag(tag):
    return "// TODO(%s)" % tag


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
    core = knot.rstrip("\n")
    suffix = knot[len(core):]
    if not core:
        return [], suffix
    return core.split("\n"), suffix


def put_lines(data, sid, lines, suffix):
    return replace_knot(data, CHUNKS, sid, "\n".join(lines) + suffix)


def warn(sid, why):
    print("WARN: enrich_p2 sect%d %s" % (sid, why), file=sys.stderr)


def parse_choice(line):
    m = CHOICE_RE.match(line)
    if not m:
        return None
    return {"cond": m.group(2), "label": m.group(3), "target": int(m.group(5))}


def ind(lines, prefix="    "):
    return [(prefix + ln) if ln else ln for ln in lines]


def _insert_index(lines):
    depth = 0
    for idx, ln in enumerate(lines):
        s = ln.strip()
        if depth == 0 and (
            parse_choice(ln)
            or TOP_DIVERT_RE.match(s)
            or (ln[:1] not in (" ", "\t") and s.startswith("{") and s.endswith(":"))
        ):
            return idx
        if s == "}":
            depth = max(0, depth - 1)
        elif s == "{" or (
            s.startswith("{") and s.endswith(":") and not s.startswith('{"\"}')
        ):
            depth += 1
    return None


# --- Ink block generators (indent-relative; "" = knot top level) ---

def pickup_backpack(item, display, i=""):
    return [
        i + "{backpack_items ? %s:" % item,
        i + "    **Already carried:** %s. Backpack: {backpack_count()}/8." % display,
        i + "- else:",
        i + "    {backpack_count() < 8:",
        i + "        ~ backpack_items += " + item,
        i + "        **Picked up:** %s. Backpack: {backpack_count()}/8." % display,
        i + "    - else:",
        i + "        **Backpack full (8/8): %s left behind.**" % display,
        i + "    }",
        i + "}",
    ]


def pickup_special(item, display, i=""):
    mirror = []
    if item in ("OtherWeapon", "SilverKnife", "Spear"):
        mirror.append(i + "    ~ gs_side_weapon = 1")
    if item == "JewelledDagger":
        mirror.append(i + "    ~ has_dagger = 1")
        mirror.append(i + "    ~ gs_side_weapon = 1")
    lines = (
        [i + "{special_items ? %s:" % item]
        + mirror
        + [
            i + "    **Already carried:** %s (Special Item)." % display,
            i + "- else:",
            i + "    ~ special_items += " + item,
        ]
        + mirror
        + [
            i + "    **Picked up:** %s (Special Item)." % display,
            i + "}",
        ]
    )
    return lines


def pickup_herb(item, display, i=""):
    return [
        i + "{herb_pouch_items ? %s:" % item,
        i + "    **Already carried:** %s. Pouch: {herb_pouch_count()}/8." % display,
        i + "- else:",
        i + "    {has_herb_pouch != 0 and herb_pouch_count() < 8:",
        i + "        ~ herb_pouch_items += " + item,
        i + "        **Picked up:** %s. Pouch: {herb_pouch_count()}/8." % display,
        i + "    - else:",
        i + "        **No Herb Pouch room: %s left behind.**" % display,
        i + "    }",
        i + "}",
    ]


def counter_pickup_backpack(listvar_item, counter, display, i=""):
    return [
        i + "{backpack_count() < 8:",
        i + "    ~ %s = %s + 1" % (counter, counter),
        i + "    ~ backpack_items += " + listvar_item,
        i + "    **Picked up:** %s. Backpack: {backpack_count()}/8." % display,
        i + "- else:",
        i + "    **Backpack full (8/8): %s left behind.**" % display,
        i + "}",
    ]


def vial_gain(i=""):
    return [
        i + "{has_herb_pouch != 0 and herb_pouch_count() < 8:",
        i + "    ~ empty_vials = empty_vials + 1",
        i + "    ~ herb_pouch_items += EmptyVial",
        i + "    **Picked up:** Empty Vial (Herb Pouch). Vials: {empty_vials}.",
        i + "- else:",
        i + "    **No Herb Pouch room: Empty Vial left behind.**",
        i + "}",
    ]


def dose_gain_backpack(i=""):
    return counter_pickup_backpack("LaumspurDose", "laumspur_doses",
                                   "Laumspur dose", i)


def tarama_gain(n, i=""):
    return [
        i + "~ tarama_seeds = tarama_seeds + %d" % n,
        i + "~ special_items += TaramaSeed",
        i + "**Picked up:** %d Tarama Seeds (no room taken). "
            "Seeds: {tarama_seeds}." % n,
    ]


def split_take(take_label, body, leave_label, i=""):
    lines = [i + "+ [%s] **%s**" % (take_label, take_label)]
    lines += ind(body, i + "    ")
    lines += [
        i + "+ [%s] **%s**" % (leave_label, leave_label),
        i + "-",
    ]
    return lines


def drink_potion_block():
    return [
        "// P2: Potion of Invulnerability drunk (enrich_p2)",
        "{gs_invuln_potion != 0:",
        "    ~ gs_invuln_potion = 0",
        "    ~ gs_protection = 1",
        "    **Potion of Invulnerability drunk. Protection active.**",
        "    {has_herb_pouch != 0 and herb_pouch_count() < 8:",
        "        ~ empty_vials = empty_vials + 1",
        "        ~ herb_pouch_items += EmptyVial",
        "        **Empty Vial kept (Herb Pouch). Vials: {empty_vials}.**",
        "    - else:",
        "        **Empty Vial left behind (no Herb Pouch room).**",
        "    }",
        "}",
    ]


def make_potion_block():
    return [
        "// P2: Potion of Invulnerability made (enrich_p2)",
        "{empty_vials > 0 and gs_invuln_potion == 0:",
        "    ~ empty_vials = empty_vials - 1",
        "    {empty_vials == 0:",
        "        ~ herb_pouch_items -= EmptyVial",
        "    }",
        "    ~ gs_invuln_potion = 1",
        "    **Potion of Invulnerability made and carried. "
        "Vials: {empty_vials}.**",
        "- else:",
        "    **No Potion of Invulnerability made.**",
        "}",
    ]


def phinomel_grant_block(n):
    lines = []
    for _ in range(n):
        lines += counter_pickup_backpack("PhinomelPod", "phinomel_pods",
                                         "Phinomel Pod")
    return lines


def sect25_splits():
    return (
        split_take("Take the Rope.", pickup_backpack("Rope", "Rope"),
                   "Leave the Rope.")
        + split_take("Take the Sword and Sheath.",
                     pickup_special("OtherWeapon", "Sword")
                     + pickup_special("Sheath", "Sheath"),
                     "Leave the Sword and Sheath.")
        + split_take("Take the Spear.", pickup_special("Spear", "Spear"),
                     "Leave the Spear.")
        + split_take("Take the Dagger and Sheath.",
                     pickup_special("OtherWeapon", "Dagger")
                     + pickup_special("Sheath", "Sheath"),
                     "Leave the Dagger and Sheath.")
        + split_take("Take the Torch.", pickup_backpack("Torch", "Torch"),
                     "Leave the Torch.")
        + split_take("Take the Tinderbox.",
                     pickup_backpack("Tinderbox", "Tinderbox"),
                     "Leave the Tinderbox.")
    )


def sect29_splits():
    return (
        split_take("Take the Rope.", pickup_backpack("Rope", "Rope"),
                   "Leave the Rope.")
        + split_take("Take the Tinderbox.",
                     pickup_backpack("Tinderbox", "Tinderbox"),
                     "Leave the Tinderbox.")
        + split_take("Take the Sword.",
                     pickup_special("OtherWeapon", "Sword"),
                     "Leave the Sword.")
    )


def sect34_splits():
    return (
        split_take("Take the Empty Vials.", vial_gain() + vial_gain(),
                   "Leave the Empty Vials.")
        + split_take("Take the Saltpetre.",
                     pickup_herb("Saltpetre", "Saltpetre"),
                     "Leave the Saltpetre.")
        + split_take("Take the Sulphur.", pickup_herb("Sulphur", "Sulphur"),
                     "Leave the Sulphur.")
        + split_take("Take the Pestle and Mortar.",
                     pickup_backpack("PestleAndMortar", "Pestle and Mortar"),
                     "Leave the Pestle and Mortar.")
        + split_take("Take the Tinderbox.",
                     pickup_backpack("Tinderbox", "Tinderbox"),
                     "Leave the Tinderbox.")
    )


def sect331_splits(with_temeris):
    lines = (
        split_take("Take the Laumspur.",
                   dose_gain_backpack() + dose_gain_backpack(),
                   "Leave the Laumspur.")
        + split_take("Take the Alether.",
                     pickup_backpack("Alether", "Alether"),
                     "Leave the Alether.")
        + split_take("Take the Tarama Seeds.", tarama_gain(2),
                     "Leave the Tarama Seeds.")
        + split_take("Take the Calacena Mushrooms.",
                     pickup_backpack("CalacenaMushrooms",
                                     "Calacena Mushrooms"),
                     "Leave the Calacena Mushrooms.")
        + split_take("Take the Ezeran Acid.",
                     pickup_special("EzeranAcid", "Ezeran Acid"),
                     "Leave the Ezeran Acid.")
    )
    if with_temeris:
        lines += split_take(
            "Take the Temeris Potion.",
            ["~ gs_temeris_potion = 1",
             "**Picked up:** Temeris Potion."],
            "Leave the Temeris Potion.")
    return lines


# Entry blocks keyed on the mech-item TODO line (sect -> lines).
ENTRY_ITEM_BLOCKS = {
    8: drink_potion_block,
    49: make_potion_block,
    84: drink_potion_block,
    294: drink_potion_block,
    11: lambda: ["// P2: Phinomel Pods picked up (enrich_p2)"]
              + phinomel_grant_block(9),
    16: lambda: ["// P2: Phinomel Pods picked up (enrich_p2)"]
              + phinomel_grant_block(6),
    40: lambda: ["// P2: Phinomel Pods picked up (enrich_p2)"]
              + phinomel_grant_block(3),
}

# Split-take sequences inserted at the mech-item TODO line.
SPLIT_ITEM_BLOCKS = {
    25: sect25_splits,
    29: sect29_splits,
    34: sect34_splits,
    312: lambda: split_take("Take the Laumspur.", dose_gain_backpack(),
                           "Leave the Laumspur."),
    331: lambda: sect331_splits(True),
    336: lambda: sect331_splits(False),
}

# Sects verified flavour-only for the item class (no delta coded).
ITEM_DROP_SECTS = {
    3, 15, 30, 35, 38, 48, 55, 63, 79, 97, 135, 159, 161, 165, 184,
    209, 210, 215, 229, 233, 249, 310, 348,
}
NOBLES_DROP_SECTS = {43, 201, 206, 297}


def pass_item_specs(data, sids):
    tag = "mech-item"
    done = 0
    for sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is None or todo_tag(tag) not in "\n".join(lines):
            continue
        if sid in ENTRY_ITEM_BLOCKS:
            block = ENTRY_ITEM_BLOCKS[sid]()
        elif sid in SPLIT_ITEM_BLOCKS:
            block = SPLIT_ITEM_BLOCKS[sid]()
        else:
            continue
        new_lines = []
        for ln in lines:
            if ln.strip() == todo_tag(tag):
                new_lines.extend(block)
            else:
                new_lines.append(ln)
        if sid in (331, 336):
            # Gate the pods choice on pods held (both legs).
            gated = []
            for ln in new_lines:
                p = parse_choice(ln)
                if p and p["target"] == 355 and not p["cond"]:
                    gated.append("+ {phinomel_pods > 0} [%s] **%s** -> sect355"
                                 % (p["label"], p["label"]))
                elif p and p["target"] == 359 and not p["cond"]:
                    gated.append(
                        "+ {phinomel_pods == 0} [%s] **%s** -> sect359"
                        % (p["label"], p["label"]))
                else:
                    gated.append(ln)
            new_lines = gated
        put_lines(data, sid, new_lines, suffix)
        done += 1
    return done


def pass_drop_todos(data, sids):
    done = 0
    for sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is None:
            continue
        new_lines = list(lines)
        changed = False
        if sid in ITEM_DROP_SECTS:
            kept = [ln for ln in new_lines
                    if ln.strip() != todo_tag("mech-item")]
            changed = changed or len(kept) != len(new_lines)
            new_lines = kept
        if sid in NOBLES_DROP_SECTS:
            kept = [ln for ln in new_lines
                    if ln.strip() != todo_tag("mech-nobles")]
            changed = changed or len(kept) != len(new_lines)
            new_lines = kept
        if changed:
            put_lines(data, sid, new_lines, suffix)
            done += 1
    return done


# --- Body stat effects (entry spends / flat gains and losses) ---

BODY_SPENDS = {
    7: 2, 21: 1, 22: 2, 25: 1, 26: 2, 35: 2, 41: 1, 46: 2, 55: 2,
    58: 1, 64: 2, 65: 2, 67: 2, 69: 2, 73: 2, 74: 2, 83: 2, 88: 2,
    91: 4, 108: 1, 113: 2, 114: 2, 117: 2, 122: 1, 124: 1, 125: 1,
    132: 2, 137: 2, 143: 2, 146: 2, 154: 1, 159: 1, 162: 1, 164: 6,
    167: 2, 169: 1, 171: 2, 173: 2, 174: 2, 179: 2, 181: 2, 182: 2,
    185: 2, 189: 2, 194: 1, 195: 2, 198: 2, 204: 2, 205: 2, 209: 4,
    211: 1, 217: 2, 219: 1, 220: 2, 221: 2, 243: 2, 249: 2, 255: 5,
    258: 2, 266: 1, 278: 1, 288: 2, 289: 1, 291: 2, 305: 2, 314: 1,
    327: 2, 333: 2,
    # Phase 3: unconditional body costs the Phase 2 census missed
    # (inbound choice carries no spend; cost stated in target body).
    133: 2, 303: 2, 304: 2, 324: 2,
}

FLAT_EFFECTS = {
    16: [("end_lose", 2)],
    21: [("end_lose", 1)],
    40: [("end_lose", 3)],
    38: [("end_gain", 1)],
    127: [("end_lose", 1)],
    125: [("end_halve_up", 0)],
    164: [("end_lose", 2)],
    234: [("end_lose", 1)],
    300: [("end_gain", 4), ("will_gain", 3)],
    312: [("end_gain", 4)],
    328: [("end_gain", 8), ("will_gain", 9)],
}

# Extra entry lines appended after the spend/flat block for a sect.
EXTRA_ENTRY = {
    21: ["~ gs_moonstone_uses = gs_moonstone_uses + 1",
         "**Moonstone used. Uses: {gs_moonstone_uses}.**"],
    35: ["~ gs_necro_incantation = 1",
         "**Necromancy incantation active.**"],
    91: ["~ gs_protection = 1",
         "**Protection active (Thaumaturgy).**"],
    113: ["~ gs_necro_incantation = 1",
          "**Necromancy incantation active.**"],
    146: ["~ gs_necro_incantation = 1",
          "**Necromancy incantation active.**"],
    209: ["~ gs_moonstone_uses = gs_moonstone_uses + 1",
          "**Moonstone used. Uses: {gs_moonstone_uses}.**"],
}


def _effect_lines(ops, i=""):
    lines = []
    for kind, n in ops:
        if kind == "will_spend":
            lines += [
                i + "~ spend_willpower(%d)" % n,
                i + "**WILLPOWER spent:** %d. WILLPOWER remaining: "
                    "{gs_willpower}." % n,
            ]
        elif kind == "will_gain":
            lines += [
                i + "~ gs_willpower = gs_willpower + %d" % n,
                i + "**WILLPOWER increased:** +%d. WILLPOWER: "
                    "{gs_willpower}." % n,
            ]
        elif kind == "end_lose":
            lines += [
                i + "~ gs_end = gs_end - %d" % n,
                i + "~ check_death()",
                i + "**ENDURANCE lost:** %d. ENDURANCE: {gs_end}." % n,
                i + "{gs_dead:",
                i + "    -> game_over",
                i + "}",
            ]
        elif kind == "end_gain":
            lines += [
                i + "~ gs_end = gs_end + %d" % n,
                i + "{gs_end > gs_end_max:",
                i + "    ~ gs_end = gs_end_max",
                i + "}",
                i + "**ENDURANCE restored:** +%d (capped). ENDURANCE: "
                    "{gs_end}." % n,
            ]
        elif kind == "end_halve_up":
            lines += [
                i + "~ gs_end = gs_end - (gs_end / 2)",
                i + "~ check_death()",
                i + "**ENDURANCE halved (rounded up).** ENDURANCE: {gs_end}.",
                i + "{gs_dead:",
                i + "    -> game_over",
                i + "}",
            ]
        else:
            raise ValueError("unknown body effect %r" % (kind,))
    return lines


def pass_body_effects(data, sids):
    done = 0
    targets = sorted(set(BODY_SPENDS) | set(FLAT_EFFECTS))
    for sid in targets:
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or any(BODY_MARKER in ln for ln in lines):
            continue
        ops = []
        if sid in BODY_SPENDS:
            ops.append(("will_spend", BODY_SPENDS[sid]))
        ops += FLAT_EFFECTS.get(sid, [])
        block = [BODY_MARKER] + _effect_lines(ops) + EXTRA_ENTRY.get(sid, [])
        idx = _insert_index(lines)
        if idx is None:
            warn(sid, "body-effects anchor not found")
            continue
        put_lines(data, sid, lines[:idx] + block + lines[idx:], suffix)
        done += 1
    return done


# --- Choice gates: discipline / state gates and WILLPOWER floors ---

FLOORS = {}


def _add_floor(preds, target, cost):
    for p in preds:
        FLOORS[(p, target)] = cost


_add_floor([18], 255, 5)
_add_floor([18, 115, 208], 289, 1)
_add_floor([18, 115, 208], 181, 2)
_add_floor([43], 58, 1)
_add_floor([43, 58], 67, 2)
_add_floor([79], 124, 1)
_add_floor([79], 185, 2)
_add_floor([81, 177], 146, 2)
_add_floor([81], 169, 1)
_add_floor([159, 194], 83, 2)
_add_floor([159, 194], 122, 1)
_add_floor([225], 159, 1)
_add_floor([225], 194, 1)
_add_floor([225], 148, 2)
_add_floor([200], 113, 2)
_add_floor([170], 108, 1)
_add_floor([50], 162, 1)
_add_floor([86, 280, 353], 314, 1)
_add_floor([86, 280, 353], 7, 2)
_add_floor([86, 280, 353], 26, 2)
_add_floor([227, 23], 35, 2)
_add_floor([9], 69, 2)
_add_floor([13], 22, 2)
_add_floor([35], 46, 2)
_add_floor([23, 227], 65, 2)
_add_floor([119], 74, 2)
_add_floor([90], 114, 2)
_add_floor([46], 117, 2)
_add_floor([200], 137, 2)
_add_floor([132], 143, 2)
_add_floor([113], 174, 2)
_add_floor([215], 179, 2)
_add_floor([183], 189, 2)
_add_floor([121], 204, 2)
_add_floor([245], 205, 2)
_add_floor([245], 154, 1)
_add_floor([141], 221, 2)
_add_floor([69], 243, 2)
_add_floor([231], 258, 2)
_add_floor([97], 288, 2)
_add_floor([320], 125, 1)
_add_floor([183], 219, 1)
_add_floor([142], 249, 2)
_add_floor([237], 249, 2)
_add_floor([142, 237], 266, 1)
_add_floor([321], 305, 2)
_add_floor([337], 333, 2)
_add_floor([337], 327, 2)
_add_floor([352], 195, 2)
_add_floor([52], 73, 2)
_add_floor([47], 88, 2)
_add_floor([88], 64, 2)
_add_floor([158], 167, 2)
_add_floor([167], 209, 5)
_add_floor([167], 192, 5)
_add_floor([196], 278, 1)
_add_floor([196], 291, 2)
_add_floor([39], 21, 1)
_add_floor([203], 91, 4)
_add_floor([203], 132, 2)
_add_floor([203], 164, 6)
_add_floor([203], 198, 2)

# Full condition replacements (discipline/state/threshold gates).
COND_REPLACE = {
    (15, 34): "has_higher_magic(Theurgy)",
    (81, 177): "has_higher_magic(Visionary)",
    (167, 176): "gs_willpower < 5",
    (196, 278): "has_magic(Sorcery)",
    (196, 291): "has_magic(Sorcery)",
    (203, 91): "has_higher_magic(Thaumaturgy)",
    (203, 132): "has_higher_magic(Thaumaturgy)",
    (203, 164): "has_higher_magic(Thaumaturgy)",
    (203, 198): "has_higher_magic(Thaumaturgy)",
    (204, 104): "gs_protection != 0",
    (237, 249): "has_higher_magic(Visionary)",
    (271, 44): "gs_willpower < 20",
    (271, 284): "gs_willpower >= 20",
    # Phase 3: sum-threshold test (test only, no chart adjustment);
    # gated like the Books 1-3 sum choices.
    (310, 5): "(gs_end + gs_willpower) > 10",
    (310, 2): "(gs_end + gs_willpower) <= 10",
}


def pass_choice_gates(data, sids):
    done = 0
    keys = sorted(set(FLOORS) | set(COND_REPLACE))
    by_pred = {}
    for pred, target in keys:
        by_pred.setdefault(pred, []).append(target)
    for pred in sorted(by_pred):
        if pred not in sids:
            continue
        lines, suffix = get_lines(data, pred)
        if lines is None:
            continue
        new_lines = list(lines)
        changed = False
        for target in sorted(by_pred[pred]):
            if (pred, target) == (321, 305):
                # Block shape (not a choice): floor the block gate.
                for i, ln in enumerate(new_lines):
                    if ln.strip() == "{has_higher_magic(Visionary):":
                        new_lines[i] = (
                            "{has_higher_magic(Visionary) and "
                            "gs_willpower >= 2:")
                        changed = True
                    elif ln.strip() == (
                            "{has_higher_magic(Visionary) and "
                            "gs_willpower >= 2:"):
                        pass  # already floored
                continue
            idxs = []
            for i, ln in enumerate(new_lines):
                p = parse_choice(ln)
                if p and p["target"] == target:
                    idxs.append(i)
            if not idxs:
                warn(pred, "choice gate target %d not found" % target)
                continue
            for i in idxs:
                p = parse_choice(new_lines[i])
                if (pred, target) in COND_REPLACE:
                    base = COND_REPLACE[(pred, target)]
                elif p["cond"]:
                    base = p["cond"]
                else:
                    base = ""
                floor = FLOORS.get((pred, target))
                if floor and ("gs_willpower >= %d" % floor) not in base:
                    base = (base + " and " if base else "") + \
                        "gs_willpower >= %d" % floor
                if not base or base == p["cond"]:
                    continue
                indent = new_lines[i][:len(new_lines[i])
                                        - len(new_lines[i].lstrip())]
                new_lines[i] = "%s+ {%s} [%s] **%s** -> sect%d" % (
                    indent, base, p["label"], p["label"], target)
                changed = True
        if changed:
            put_lines(data, pred, new_lines, suffix)
            done += 1
    return done


# --- Branch spends: spend coded in the predecessor choice body ---

def _spend_body(cost, extra):
    lines = [
        "~ spend_willpower(%d)" % cost,
        "**WILLPOWER spent:** %d. WILLPOWER remaining: {gs_willpower}."
        % cost,
    ]
    lines += extra
    return lines


def _moonstone_extra():
    return ["~ gs_moonstone_uses = gs_moonstone_uses + 1",
            "**Moonstone used. Uses: {gs_moonstone_uses}.**"]


# (pred, target, cost, discipline cond or None, extra body lines)
BRANCH_SPENDS = [
    (19, 57, 4, "has_higher_magic(Thaumaturgy)",
     ["~ gs_protection = 1", "**Protection active (Thaumaturgy).**"]),
    (24, 57, 3, "has_higher_magic(Necromancy)", []),
    (92, 145, 1, "(backpack_items ? Moonstone)", _moonstone_extra()),
    (190, 307, 1, "(backpack_items ? Moonstone)", _moonstone_extra()),
    (5, 316, 3, "(backpack_items ? Moonstone)", _moonstone_extra()),
    (180, 316, 3, "(backpack_items ? Moonstone)", _moonstone_extra()),
]

# (pred, target, cost, discipline cond or None): orig choice spends,
# plus a Tarama Seed choice to the same target (free, out of combat).
SEED_BRANCHES = [
    (347, 338, 2, "has_magic(Elementalism)"),
    (347, 332, 1, "has_higher_magic(Physiurgy)"),
    (358, 157, 1, None),
]


def _branch_block(label, target, cond, body):
    lines = ["+ {%s} [%s] **%s**" % (cond, label, label)]
    lines += ["    " + b for b in body]
    lines.append("    -> sect%d" % target)
    return lines


def _seed_block(target, disc):
    cond = "tarama_seeds > 0"
    if disc:
        cond = disc + " and " + cond
    body = [
        "~ tarama_seeds = tarama_seeds - 1",
        "{tarama_seeds == 0:",
        "    ~ special_items -= TaramaSeed",
        "}",
        "**Tarama Seed used. Seeds: {tarama_seeds}.**",
    ]
    # Seed body lines are indented one level under the choice.
    lines = ["+ {%s} [Use a Tarama Seed.] **Use a Tarama Seed.**" % cond]
    for b in body:
        lines.append("    " + b if b != "    ~ special_items -= TaramaSeed"
                     else "        ~ special_items -= TaramaSeed")
    lines.append("    -> sect%d" % target)
    return lines


def pass_branch_spends(data, sids):
    done = 0
    sites = {}
    for pred, target, cost, disc, extra in BRANCH_SPENDS:
        sites.setdefault(pred, []).append(
            ("spend", target, cost, disc, extra))
    for pred, target, cost, disc in SEED_BRANCHES:
        sites.setdefault(pred, []).append(
            ("seed", target, cost, disc, []))
    for pred in sorted(sites):
        if pred not in sids:
            continue
        lines, suffix = get_lines(data, pred)
        if lines is None or any(BRANCH_MARKER in ln for ln in lines):
            continue
        replacements = {}
        ok = True
        for kind, target, cost, disc, extra in sites[pred]:
            idx = None
            for i, ln in enumerate(lines):
                p = parse_choice(ln)
                if p and p["target"] == target and i not in replacements:
                    idx = i
                    break
            if idx is None:
                warn(pred, "branch-spend target %d not found" % target)
                ok = False
                break
            p = parse_choice(lines[idx])
            cond_parts = []
            if disc:
                cond_parts.append(disc)
            cond_parts.append("gs_willpower >= %d" % cost)
            cond = " and ".join(cond_parts)
            block = _branch_block(p["label"], target, cond,
                                  _spend_body(cost, extra))
            if kind == "seed":
                block += _seed_block(target, disc)
            replacements[idx] = block
        if not ok:
            continue
        new_lines = []
        for i, ln in enumerate(lines):
            if i in replacements:
                if i == min(replacements):
                    new_lines.append(BRANCH_MARKER)
                new_lines.extend(replacements[i])
            else:
                new_lines.append(ln)
        put_lines(data, pred, new_lines, suffix)
        done += 1
    return done


def pass_sect165(data, sids):
    sid = 170
    if sid not in sids:
        return 0
    lines, suffix = get_lines(data, sid)
    if lines is None or any(BRANCH_MARKER in ln for ln in lines):
        return 0
    idx = None
    for i, ln in enumerate(lines):
        p = parse_choice(ln)
        if p and p["target"] == 165:
            idx = i
            break
    if idx is None:
        warn(sid, "sect165 choice not found")
        return 0
    p = parse_choice(lines[idx])
    cond = ("((has_magic(Sorcery) and gs_willpower >= 2) or "
            "(has_higher_magic(Thaumaturgy) and gs_willpower >= 1)) and "
            "(special_items ? MindGem)")
    block = [
        BRANCH_MARKER,
        "+ {%s} [%s] **%s**" % (cond, p["label"], p["label"]),
        "    {has_higher_magic(Thaumaturgy):",
        "        ~ spend_willpower(1)",
        "        **WILLPOWER spent:** 1. WILLPOWER remaining: {gs_willpower}.",
        "    - else:",
        "        ~ spend_willpower(2)",
        "        **WILLPOWER spent:** 2. WILLPOWER remaining: {gs_willpower}.",
        "    }",
        "    -> sect165",
    ]
    new_lines = lines[:idx] + block + lines[idx + 1:]
    put_lines(data, sid, new_lines, suffix)
    return 1


def pass_sect328(data, sids):
    sid = 328
    if sid not in sids:
        return 0
    lines, suffix = get_lines(data, sid)
    marker = "// P2: sect328 teleport legs (enrich_p2)"
    if lines is None or any(marker in ln for ln in lines):
        return 0
    idx = None
    for i, ln in enumerate(lines):
        p = parse_choice(ln)
        if p and p["target"] == 191:
            idx = i
            break
    if idx is None:
        warn(sid, "sect328 teleport choice not found")
        return 0
    p = parse_choice(lines[idx])
    block = [
        marker,
        "+ {has_higher_magic(Thaumaturgy) and gs_willpower >= 2} "
        "[Use Thaumaturgy to teleport.] **Use Thaumaturgy to teleport.**",
        "    ~ spend_willpower(2)",
        "    **WILLPOWER spent:** 2. WILLPOWER remaining: {gs_willpower}.",
        "    -> sect191",
        "+ {gs_temeris_potion != 0} [Use the Temeris Potion to teleport.] "
        "**Use the Temeris Potion to teleport.**",
        "    ~ gs_temeris_potion = 0",
        "    **Temeris Potion used.**",
        "    -> sect191",
        "+ {(backpack_items ? Moonstone) and gs_willpower >= 4} "
        "[%s] **%s**" % (p["label"], p["label"]),
        "    ~ spend_willpower(4)",
        "    **WILLPOWER spent:** 4. WILLPOWER remaining: {gs_willpower}.",
        "    ~ gs_moonstone_uses = gs_moonstone_uses + 1",
        "    **Moonstone used. Uses: {gs_moonstone_uses}.**",
        "    -> sect191",
    ]
    new_lines = lines[:idx] + block + lines[idx + 1:]
    put_lines(data, sid, new_lines, suffix)
    return 1


# --- Mandated-magic shortfall (ruling a2, entry shape) ---

MANDATED = {104: 2, 112: 1, 139: 1, 175: 9, 193: 2}
MOONSTONE_MANDATED = {112, 139}


def pass_mandated(data, sids):
    done = 0
    for sid, cost in sorted(MANDATED.items()):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or any(MANDATED_MARKER in ln for ln in lines):
            continue
        idx = _insert_index(lines)
        if idx is None:
            warn(sid, "mandated anchor not found")
            continue
        gather = "pay%d_done" % sid
        spent = ("**WILLPOWER spent:** %d. WILLPOWER remaining: "
                 "{gs_willpower}." % cost)
        uses = []
        if sid in MOONSTONE_MANDATED:
            uses = ["    ~ gs_moonstone_uses = gs_moonstone_uses + 1",
                    "    **Moonstone used. Uses: {gs_moonstone_uses}.**"]
        block = [MANDATED_MARKER]
        if sid == 104:
            block += [
                "{gs_protection != 0:",
                "    ~ gs_protection = 0",
                "    **Invulnerability protection has faded.**",
                "}",
            ]
        block.append("+ {gs_willpower >= %d} [Spend %d WILLPOWER.] "
                     "**Spend %d WILLPOWER.**" % (cost, cost, cost))
        block.append("    ~ spend_willpower(%d)" % cost)
        block.append("    " + spent)
        block += uses
        block.append("    -> %s" % gather)
        block.append("+ {gs_willpower < %d} [Lose %d WILLPOWER.] "
                     "**Lose %d WILLPOWER.**" % (cost, cost, cost))
        block.append("    ~ spend_willpower(%d)" % cost)
        block.append("    " + spent)
        block += uses
        block.append("    -> %s" % gather)
        block.append("+ {gs_willpower < %d} [Pay shortfall with "
                     "ENDURANCE.] **Pay shortfall with ENDURANCE.**" % cost)
        block.append("    **Shortfall:** {%d - gs_willpower} WILLPOWER "
                     "lacking: {2 * (%d - gs_willpower)} ENDURANCE due "
                     "(2 per point)." % (cost, cost))
        block.append("    ~ pay_shortfall_with_end(%d)" % cost)
        block += uses
        block.append("    **ENDURANCE: {gs_end}. WILLPOWER: {gs_willpower}.**")
        block.append("    -> %s" % gather)
        block.append("- (%s)" % gather)
        put_lines(data, sid, lines[:idx] + block + lines[idx:], suffix)
        done += 1
    return done


# --- Phinomel use at sect355 ---

def pass_phinomel_use(data, sids):
    sid = 355
    if sid not in sids:
        return 0
    lines, suffix = get_lines(data, sid)
    if lines is None or any(PHINOMEL_USE_MARKER in ln for ln in lines):
        return 0
    idx = None
    for i, ln in enumerate(lines):
        if TOP_DIVERT_RE.match(ln.strip()):
            idx = i
            break
    if idx is None:
        warn(sid, "phinomel divert anchor not found")
        return 0
    block = [
        PHINOMEL_USE_MARKER,
        "{phinomel_pods > 0:",
        "    **Phinomel Pods used:** {phinomel_pods}. "
        "COMBAT SKILL +1 per pod.",
        "    ~ gs_cs = gs_cs + phinomel_pods",
        "    ~ phinomel_pods = 0",
        "    ~ backpack_items -= PhinomelPod",
        "    **COMBAT SKILL: {gs_cs}.**",
        "}",
    ]
    put_lines(data, sid, lines[:idx] + block + lines[idx:], suffix)
    return 1


# --- Protection at the invulnerability combats (sects 161/184/233) ---

def pass_protection_combats(data, sids):
    done = 0
    for sid in (161, 184, 233):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or any(PROTECTION_MARKER in ln for ln in lines):
            continue
        idx = None
        for i, ln in enumerate(lines):
            if "-> combat(" in ln and not ln.strip().startswith("//"):
                idx = i
                break
        if idx is None:
            warn(sid, "protection combat call not found")
            continue
        block = [
            PROTECTION_MARKER,
            "{gs_protection != 0:",
            "    ~ gs_ignore_end_loss = 1",
            "    **Protected: ENDURANCE losses ignored this combat.**",
            "}",
        ]
        put_lines(data, sid, lines[:idx] + block + lines[idx:], suffix)
        done += 1
    return done


# --- Round-limited combats and round-gated outcome choices ---

ROUND_LIMITS = {161: (1, 178, 184), 184: (1, 178, 214)}


def pass_round_limits(data, sids):
    done = 0
    for sid, (limit, win_tgt, stop_tgt) in sorted(ROUND_LIMITS.items()):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None:
            continue
        new_lines = []
        applied = 0
        has_marker = any(ROUND_LIMIT_MARKER in ln for ln in lines)
        for ln in lines:
            if "-> combat(" in ln and not ln.strip().startswith("//"):
                if not has_marker:
                    new_lines.append(ROUND_LIMIT_MARKER)
                    new_lines.append("~ combat_round_limit = %d" % limit)
                    new_lines.append("~ combat_win_at_limit = 1")
                    applied += 1
                new_lines.append(ln)
                if not has_marker:
                    new_lines.append("~ combat_round_limit = 0")
                    new_lines.append("~ combat_win_at_limit = 0")
                continue
            p = parse_choice(ln)
            if p and p["target"] == win_tgt:
                cond = ('combat_result == "win" and combat_rounds <= %d'
                        % limit)
                if p["cond"] != cond:
                    new_lines.append("+ {%s} [%s] **%s** -> sect%d"
                                     % (cond, p["label"], p["label"], win_tgt))
                    applied += 1
                    continue
            if p and p["target"] == stop_tgt:
                cond = 'combat_result == "survived"'
                if p["cond"] != cond:
                    new_lines.append("+ {%s} [%s] **%s** -> sect%d"
                                     % (cond, p["label"], p["label"], stop_tgt))
                    applied += 1
                    continue
            new_lines.append(ln)
        if applied:
            put_lines(data, sid, new_lines, suffix)
            done += 1
    return done


def pass_round_gate51(data, sids):
    sid = 51
    if sid not in sids:
        return 0
    lines, suffix = get_lines(data, sid)
    if lines is None:
        return 0
    conds = {
        109: 'combat_result == "win" and combat_rounds <= 3',
        123: 'combat_result == "win" and combat_rounds >= 4',
    }
    new_lines = []
    changed = False
    for ln in lines:
        p = parse_choice(ln)
        if p and p["target"] in conds and p["cond"] != conds[p["target"]]:
            new_lines.append("+ {%s} [%s] **%s** -> sect%d"
                             % (conds[p["target"]], p["label"], p["label"],
                                p["target"]))
            changed = True
        else:
            new_lines.append(ln)
    if changed:
        put_lines(data, sid, new_lines, suffix)
        return 1
    return 0


# --- Long-knot pagination (knots over 40 wrapped lines): split
# top-level prose into <=1150-char pages separated by [Continue.]
# choices to separate page knots (Book 3 P10 pattern, Phase 3).
# Sect-based parsers keep one sect knot; page turns are not sect
# edges. Splits only between top-level prose lines at brace
# depth 0, never inside choices or conditional blocks. Sect list
# measured by qa_full readability (>40 wrapped = >2400 chars).

LONG_SECTS = [1, 25, 38, 201, 260, 282, 298, 312, 328]
SPLIT_MARKER = "// P10: split long"
PAGE_TARGET = 1150


def _qa_prose_len(s):
    if not s:
        return 0
    if s[0] in "~{}-+#/>" or s.startswith("->"):
        return 0
    return len(s) + 1


def _is_top_prose(ln):
    if not ln or ln[:1] in (" ", "\t"):
        return False
    s = ln.strip()
    if not s or s[0] in "~{}-+#/>" or s.startswith("->") or s.startswith("==="):
        return False
    return True


def pass_pagination(data, sids):
    done = 0
    for sid in LONG_SECTS:
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or any(SPLIT_MARKER in ln for ln in lines):
            continue
        head = []
        j = 0
        if j < len(lines) and lines[j].strip().startswith("==="):
            head.append(lines[j])
            j += 1
        while j < len(lines) and lines[j].strip().startswith("//"):
            head.append(lines[j])
            j += 1
        marker = "%s (enrich_p2 sect %d pagination)" % (SPLIT_MARKER, sid)
        new_lines = head + [marker]
        page_chars = 0
        page_no = 1
        depth = 0
        for i in range(j, len(lines)):
            ln = lines[i]
            s = ln.strip()
            if (
                i > j
                and depth == 0
                and _is_top_prose(ln)
                and _is_top_prose(lines[i - 1])
                and page_chars > 0
                and page_chars + _qa_prose_len(s) > PAGE_TARGET
            ):
                page_no += 1
                new_lines.append("+ [Continue.] **Continue.** -> page%d_%d" % (sid, page_no))
                new_lines.append("")
                new_lines.append("=== page%d_%d ===" % (sid, page_no))
                page_chars = 0
            new_lines.append(ln)
            page_chars += _qa_prose_len(s)
            if s == "}":
                depth = max(0, depth - 1)
            elif s.startswith("{") and s.endswith(":") and not s.startswith('{"'):
                depth += 1
        if page_no > 1:
            put_lines(data, sid, new_lines, suffix)
            done += 1
    return done


def main():
    try:
        data = load_chunks(FULL, CHUNKS)
    except FileNotFoundError as exc:
        print("ERROR: missing chunk %s" % exc.filename, file=sys.stderr)
        return 1
    sids = sect_ids(data)
    counts = [
        ("item-specs", pass_item_specs(data, sids)),
        ("drop-todos", pass_drop_todos(data, sids)),
        ("body-effects", pass_body_effects(data, sids)),
        ("choice-gates", pass_choice_gates(data, sids)),
        ("branch-spends", pass_branch_spends(data, sids)),
        ("sect165", pass_sect165(data, sids)),
        ("sect328", pass_sect328(data, sids)),
        ("mandated", pass_mandated(data, sids)),
        ("phinomel-use", pass_phinomel_use(data, sids)),
        ("protection-combats", pass_protection_combats(data, sids)),
        ("round-limits", pass_round_limits(data, sids)),
        ("round-gate51", pass_round_gate51(data, sids)),
        ("pagination", pass_pagination(data, sids)),
    ]
    save_chunks(FULL, data)
    print(
        "enrich_p2: "
        + " ".join("%s=%d" % (name, n) for name, n in counts)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

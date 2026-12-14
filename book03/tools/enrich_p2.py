#!/usr/bin/env python3
"""Phase 2 content enrichment for Book 3 (enrich_p2).

Original code only: codes the item / nobles mechanics that the
draft flagged with TODO(mech-item) and TODO(mech-nobles), gates
leftover possession / threshold / voluntary-spend choices, codes
printed body stat effects (WILLPOWER spends and gains, ENDURANCE
losses and capped restores, footnote costs), handles the
confiscation / recovery arc, the door-revisit state, the key
keeps, the Senara buds-or-potions choice, the loot splits and
the over-long knots. Every TODO sect is coded or adjudicated
flavour/no-op (verdicts in decisions.log).

Item state lives in book03/rules.ink LISTs; gate conditions
emitted by enrich_p1 test LIST membership in those same lists.

Idempotent: the main pass keys on the TODO lines (a second run
finds none and changes nothing); every other pass keys on its own
inserted marker or on the choice condition it establishes.
Re-runnable after draft --force + enrich_p1 regenerates the
chunks. Run from the repo root with no args, as
``python book03/tools/enrich_p2.py``.

No book text is embedded: transforms are data tables (section
numbers, item identifiers, amounts, condition strings) plus
short generic UI labels and loud lines. Optional takes are
fall-through take/leave choice splits that keep the section's
divert targets unchanged.
Run order in book.json: draft -> enrich_p1 -> enrich_p2 ->
fix_bold_cond.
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

TAGS = ("mech-meal", "mech-nobles", "mech-item")
CHOICE_RE = re.compile(
    r"^(\s*\+)\s*(?:\{([^}]*)\}\s*)?\[([^\]]*)\]\s+\*\*(.+?)\*\*(?:<br>)?\s*->\s*sect(\d+)\s*$"
)


def todo_tag(tag):
    return "// TODO(%s)" % tag


def sect_ids(data):
    out = []
    for fn in CHUNKS:
        _head, spans = split_knots(data[fn])
        out.extend(s for s, _a, _b in spans)
    return sorted(out)


def get_lines(data, sid):
    _fn, knot = get_knot_text(data, CHUNKS, sid)
    if knot is None:
        return None, None
    core = knot.rstrip("\n")
    return core.split("\n") if core else [], knot[len(core):]


def put_lines(data, sid, lines, suffix):
    return replace_knot(data, CHUNKS, sid, "\n".join(lines) + suffix)


def warn(sid, why):
    print("WARN: enrich_p2 sect%d: %s" % (sid, why), file=sys.stderr)


def parse_choice(line):
    m = CHOICE_RE.match(line)
    if not m:
        return None
    return {"cond": m.group(2), "label": m.group(3), "target": int(m.group(5))}


def ind(lines, prefix="    "):
    return [(prefix + ln) if ln else ln for ln in lines]


def is_todo(ln):
    return ln.strip() in (todo_tag(t) for t in TAGS)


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
    # Mirror assignments fire on BOTH branches (review round (k)):
    # an already-carried weapon must still leave gs_side_weapon /
    # has_dagger set, or a re-pickup after confiscation would keep
    # the mirror cleared while the LIST holds the weapon.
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


def counter_pickup_backpack(listvar_item, counter, display, i=""):
    # Per-article Backpack stock counted in a counter var (the
    # LIST member is set idempotently; the counter carries slots).
    return [
        i + "{backpack_count() < 8:",
        i + "    ~ %s = %s + 1" % (counter, counter),
        i + "    ~ backpack_items += " + listvar_item,
        i + "    **Picked up:** %s. Backpack: {backpack_count()}/8." % display,
        i + "- else:",
        i + "    **Backpack full (8/8): %s left behind.**" % display,
        i + "}",
    ]


def remove_item(listvar, item, display, verb, i=""):
    return [
        i + "{%s ? %s:" % (listvar, item),
        i + "    ~ %s -= %s" % (listvar, item),
        i + "    **%s:** %s." % (verb, display),
        i + "}",
    ]


def split_take(take_label, body, leave_label, i=""):
    lines = [i + "+ [%s] **%s**<br>" % (take_label, take_label)]
    lines += ind(body, i + "    ")
    lines += [
        i + "+ [%s] **%s**<br>" % (leave_label, leave_label),
        i + "-",
    ]
    return lines


def senara_bud_pickup_block(i=""):
    return [
        i + "{has_herb_pouch != 0 and herb_pouch_count() < 8:",
        i + "    ~ herb_pouch_items += SenaraBud",
        i + "    ~ senara_buds = senara_buds + 1",
        i + "    **Picked up:** Senara Bud (Herb Pouch). Buds: {senara_buds}. Pouch: {herb_pouch_count()}/8.",
        i + "- else:",
        i + "    **No Herb Pouch room: Senara Bud left behind.**",
        i + "}",
    ]


def medallion_backpack_block(i=""):
    return [
        i + "{backpack_count() < 8 and emerald_medallions < 2:",
        i + "    ~ emerald_medallions = emerald_medallions + 1",
        i + "    **Picked up:** Emerald Medallion. Backpack: {backpack_count()}/8.",
        i + "- else:",
        i + "    **Backpack full (8/8): Emerald Medallion left behind.**",
        i + "}",
    ]


def copper_block(i=""):
    return [
        i + "{copper_coins < 2:",
        i + "    ~ copper_coins = copper_coins + 1",
        i + "    ~ special_items += CopperCoin",
        i + "    **Picked up:** Copper Coin (Special Item).",
        i + "}",
    ]


def keys240_block():
    # Footnote ruling: remaining Keys are kept as a single
    # Backpack item, or given to Tanith to carry (noted flag).
    return [
        "// P2: remaining Keys kept (enrich_p2)",
        "+ [Keep the Keys to the Crystal Tower.] **Keep the Keys to the Crystal Tower.**<br>",
        "    {backpack_items ? CrystalTowerKeys:",
        "        **Already carried:** Keys to the Crystal Tower. Backpack: {backpack_count()}/8.",
        "        ~ gs_key_eagle = 1",
        "        ~ gs_key_wolf = 1",
        "        ~ gs_key_dragon = 1",
        "        ~ gs_key_spider = 1",
        "    - else:",
        "        {backpack_count() < 8:",
        "            ~ backpack_items += CrystalTowerKeys",
        "            ~ gs_key_eagle = 1",
        "            ~ gs_key_wolf = 1",
        "            ~ gs_key_dragon = 1",
        "            ~ gs_key_spider = 1",
        "            **Picked up:** Keys to the Crystal Tower. Backpack: {backpack_count()}/8.",
        "        - else:",
        "            ~ gs_key_eagle = 1",
        "            ~ gs_key_wolf = 1",
        "            ~ gs_key_dragon = 1",
        "            ~ gs_key_spider = 1",
        "            **Backpack full (8/8): Keys to the Crystal Tower carried by Tanith instead.**",
        "        }",
        "    }",
        "+ [Leave the Keys with Tanith.] **Leave the Keys with Tanith.**<br>",
        "    ~ gs_key_eagle = 1",
        "    ~ gs_key_wolf = 1",
        "    ~ gs_key_dragon = 1",
        "    ~ gs_key_spider = 1",
        "    **Keys carried by Tanith.**",
        "-",
    ]


def senara177_block():
    # Footnote ruling: pick the buds or mix potions, not both.
    # Each branch diverts to sect293 after its body (review
    # round (l): previously both + choices were takable in
    # sequence, so the XOR footnote was unenforced).
    lines = ["// P2: Senara buds or potions (enrich_p2)"]
    lines.append("+ [Pick the Senara buds.] **Pick the Senara buds.**<br>")
    for _ in range(5):
        lines += ind(senara_bud_pickup_block(), "    ")
    lines.append("    -> sect293")
    lines.append("+ [Mix Senara potions.] **Mix Senara potions.**<br>")
    mix = [
        "{(backpack_items ? PestleAndMortar) and empty_vials > 0:",
    ]
    for _ in range(5):
        mix += [
            "    {empty_vials > 0:",
            "        ~ empty_vials = empty_vials - 1",
            "        {empty_vials == 0:",
            "            ~ herb_pouch_items -= EmptyVial",
            "        }",
            "        ~ herb_pouch_items += SenaraPotion",
            "        ~ senara_potions = senara_potions + 1",
            "        **Senara potion mixed:** carried in your Herb Pouch. Pouch: {herb_pouch_count()}/8.",
            "    }",
        ]
    mix += [
        "- else:",
        "    **No Pestle and Mortar or empty Vial: no potion mixed.**",
        "}",
    ]
    lines += ind(mix, "    ")
    lines.append("    -> sect293")
    lines.append("-")
    return lines


def loot305_block():
    lines = ["// P2: loot splits (enrich_p2)"]
    lines += split_take(
        "Keep the Elessin Pipes.",
        counter_pickup_backpack("ElessinPipe", "elessin_pipes", "Elessin Pipe")
        + counter_pickup_backpack("ElessinPipe", "elessin_pipes", "Elessin Pipe")
        + counter_pickup_backpack("ElessinPipe", "elessin_pipes", "Elessin Pipe"),
        "Leave the Elessin Pipes.",
    )
    lines += split_take(
        "Keep the Emerald Medallions.",
        pickup_special("EmeraldMedallion", "Emerald Medallion")
        + medallion_backpack_block()
        + medallion_backpack_block(),
        "Leave the Emerald Medallions.",
    )
    lines += split_take(
        "Keep the Parchment.",
        pickup_backpack("Parchment", "Parchment"),
        "Leave the Parchment.",
    )
    lines += split_take(
        "Keep the Silver Coin.",
        pickup_special("SilverCoin", "Silver Coin"),
        "Leave the Silver Coin.",
    )
    lines += split_take(
        "Keep the Gold Coin.",
        pickup_special("GoldCoin", "Gold Coin"),
        "Leave the Gold Coin.",
    )
    lines += split_take(
        "Keep the Copper Coins.",
        copper_block() + copper_block(),
        "Leave the Copper Coins.",
    )
    lines += split_take(
        "Keep the Glass Rod.",
        pickup_backpack("GlassRod", "Glass Rod"),
        "Leave the Glass Rod.",
    )
    return lines


def offer116_block():
    lines = ["// P2: Gyronome and offered items (enrich_p2)"]
    lines += pickup_special("Gyronome", "Gyronome")
    lines += split_take(
        "Take the Short Sword and Sheath.",
        pickup_special("OtherWeapon", "Short Sword")
        + pickup_special("Sheath", "Sheath"),
        "Leave the Short Sword and Sheath.",
    )
    lines += split_take(
        "Take the Rope.",
        pickup_backpack("Rope", "Rope"),
        "Leave the Rope.",
    )
    lines += split_take(
        "Take the Potion of Healing.",
        pickup_backpack("PotionOfHealing", "Potion of Healing"),
        "Leave the Potion of Healing.",
    )
    lines += split_take(
        "Take the Spear.",
        pickup_special("Spear", "Spear"),
        "Leave the Spear.",
    )
    return lines


def backpack_left_block():
    return [
        "// P2: Backpack left in the Ethetron (enrich_p2)",
        "{backpack_lost == 0:",
        "    ~ backpack_lost = 1",
        "    **Backpack left behind:** Backpack contents stored in the Ethetron.",
        "}",
    ]


# --- Per-section specs: sid -> (anchor, lines, tagset) ---
# anchor "todo": insert at the first mech TODO line, then drop all
# mech TODOs in the knot. Verdict-only sects have an empty tagset
# entry via VERDICTS (sect 319 is special-cased before pass_main).

VERDICTS = {
    # Coded elsewhere in this pass (body effects, gates, thresholds,
    # entry spends) or adjudicated flavour / use-in-action: the
    # TODO is dropped with no entry state change here (reasons in
    # decisions.log).
    3, 5, 17, 19, 23, 36, 37, 45, 50, 56, 59, 63, 71, 79, 81, 91,
    100, 102, 105, 106, 112, 122, 126, 127, 140, 141, 163, 167,
    172, 175, 179, 186, 200, 206, 211, 212, 217, 219, 229, 250,
    259, 274, 276, 278, 293, 303, 314, 315, 320, 332, 339, 347,
}

SPECS = {}


def spec(sid, lines, tags, anchor="todo"):
    SPECS[sid] = (anchor, lines, set(tags))


spec(12, pickup_special("Map", "Map"), {"item"})
spec(58, [
    "{backpack_items ? Rope:",
    "    {backpack_lost == 0:",
    "        ~ backpack_items -= Rope",
    "        **Lost:** Rope (left behind).",
    "    }",
    "}",
], {"item"})
spec(116, offer116_block(), {"item"})
spec(125, split_take("Keep the Bunch of Keys.", pickup_special("BunchOfKeys", "Bunch of Keys"), "Leave the Bunch of Keys."), {"item"})
spec(150, split_take("Keep the Eagle Key.", pickup_special("EagleKey", "Eagle Key"), "Leave the Eagle Key."), {"item"})
spec(177, senara177_block(), {"item"})
spec(197, split_take("Keep the Dragon Key.", pickup_special("DragonKey", "Dragon Key"), "Leave the Dragon Key."), {"item"})
spec(198, split_take("Keep the Prism.", pickup_special("Prism", "Prism"), "Leave the Prism."), {"item"})
spec(240, keys240_block(), {"item"})
spec(242, split_take("Keep the Dragon Key.", pickup_special("DragonKey", "Dragon Key"), "Leave the Dragon Key."), {"item"})
spec(244, remove_item("backpack_items", "Rope", "Rope (left behind)", "Lost"), {"item"})
spec(273, pickup_special("Map", "Map"), {"item"})
spec(287, split_take("Keep the Wolf Key.", pickup_special("WolfKey", "Wolf Key"), "Leave the Wolf Key."), {"item"})
spec(305, loot305_block(), {"item"})
spec(344, backpack_left_block(), {"item"})


def pass_main(data, sids):
    counts = {"meal": 0, "nobles": 0, "item": 0, "verdict": 0}
    for sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is None:
            continue
        present = [t for t in TAGS if any(ln.strip() == todo_tag(t) for ln in lines)]
        if not present:
            continue
        if sid in VERDICTS:
            new_lines = [ln for ln in lines if not is_todo(ln)]
            put_lines(data, sid, new_lines, suffix)
            counts["verdict"] += 1
            continue
        if sid not in SPECS:
            warn(sid, "mech TODOs %s with no spec" % present)
            continue
        _anchor, block, tags = SPECS[sid]
        new_lines = []
        inserted = False
        for ln in lines:
            if not inserted and ln.strip() in (todo_tag(t) for t in TAGS):
                new_lines.extend(block)
                inserted = True
                continue
            if is_todo(ln):
                continue
            new_lines.append(ln)
        if not inserted:
            warn(sid, "no TODO anchor found")
            continue
        put_lines(data, sid, new_lines, suffix)
        for t in ("meal", "nobles", "item"):
            if t in tags:
                counts[t] += 1
        if not tags:
            counts["verdict"] += 1
    return counts


# --- Sect 319: Ezeran Acid preparation (ingredient consumption,
# conditional heating spend, optional vial keep) ---

ACID319_MARKER = "// P2: Ezeran Acid preparation (enrich_p2)"
ACID312_MARKER = "// P2: Acid poured away (enrich_p2)"


def pass_acid319(data, sids):
    done = 0
    # Sect 312 pours the acid over the lock (review round (k)):
    # the kept vial is consumed there on every path (319 keep,
    # 319 use-all never added it, veteran-held acid). Remove it
    # if present; the lookup is independent of the 319 marker so
    # chunks enriched before (k) gain the removal on re-run.
    if 312 in sids:
        lines312, suffix312 = get_lines(data, 312)
        if lines312 is not None and not any(ACID312_MARKER in ln for ln in lines312):
            block312 = [ACID312_MARKER] + remove_item(
                "special_items", "EzeranAcid", "Ezeran Acid", "Acid poured"
            )
            at312 = next(
                (i for i, ln in enumerate(lines312) if parse_choice(ln)),
                len(lines312),
            )
            put_lines(data, 312, lines312[:at312] + block312 + lines312[at312:], suffix312)
            done += 1
    sid = 319
    if sid not in sids:
        return done
    lines, suffix = get_lines(data, sid)
    if lines is None or any(ACID319_MARKER in ln for ln in lines):
        return done
    todo_i = next((i for i, ln in enumerate(lines) if is_todo(ln)), None)
    div_i = None
    for i in range(todo_i or 0, len(lines)):
        if re.match(r"^\s*->\s*sect312\s*$", lines[i]):
            div_i = i
            break
    if todo_i is None or div_i is None:
        warn(sid, "acid319 anchors not found")
        return 0
    block = [ACID319_MARKER]
    for item in ("EzeranCrystals", "Sulphur", "Saltpetre"):
        block += remove_item("herb_pouch_items", item, item, "Ingredient used")
    block += [
        "{not (backpack_items ? Tinderbox):",
        "    ~ spend_willpower(1)",
        "    **WILLPOWER spent:** 1. WILLPOWER remaining: {gs_willpower}.",
        "}",
        "+ {empty_vials > 0} [Keep the acid in a Vial.] **Keep the acid in a Vial.**<br>",
        "    {empty_vials > 0:",
        "        ~ empty_vials = empty_vials - 1",
        "        {empty_vials == 0:",
        "            ~ herb_pouch_items -= EmptyVial",
        "        }",
        "        {not (special_items ? EzeranAcid):",
        "            ~ special_items += EzeranAcid",
        "        }",
        "        **Acid kept:** Ezeran Acid in a Vial. Special Item.",
        "    }",
        "    -> sect312",
        "+ [Use all the acid on the lock.] **Use all the acid on the lock.**<br> -> sect312",
    ]
    new_lines = lines[:todo_i] + block + lines[div_i + 1:]
    put_lines(data, sid, new_lines, suffix)
    return done + 1


# --- Entry blocks (confiscation / recovery arc) ---

ENTRY_BLOCKS = {
    49: [
        "// P2: Staff recovered (enrich_p2)",
        "{gs_staff_confiscated != 0:",
        "    ~ gs_staff_confiscated = 0",
        "    {staff_lost != 0:",
        "        ~ staff_lost = 0",
        "        **Staff recovered:** Wizard's Staff regained.",
        "    }",
        "}",
    ],
    99: [
        "// P2: Staff recovered (enrich_p2)",
        "{gs_staff_confiscated != 0:",
        "    ~ gs_staff_confiscated = 0",
        "    {staff_lost != 0:",
        "        ~ staff_lost = 0",
        "        **Staff recovered:** Wizard's Staff regained.",
        "    }",
        "}",
    ],
    107: [
        "// P2: Staff recovered (enrich_p2)",
        "{gs_staff_confiscated != 0:",
        "    ~ gs_staff_confiscated = 0",
        "    {staff_lost != 0:",
        "        ~ staff_lost = 0",
        "        **Staff recovered:** Wizard's Staff regained.",
        "    }",
        "}",
    ],
    182: [
        "// P2: weapons returned (enrich_p2)",
        "{gs_staff_confiscated != 0:",
        "    ~ gs_staff_confiscated = 0",
        "    {staff_lost != 0:",
        "        ~ staff_lost = 0",
        "        **Returned:** Wizard's Staff restored.",
        "    }",
        "}",
        "{gs_weapon_confiscated != 0:",
        "    ~ gs_weapon_confiscated = 0",
        "    {(special_items ? OtherWeapon) or (special_items ? Spear):",
        "        ~ gs_side_weapon = 1",
        "    }",
        "    **Returned:** confiscated weapon restored.",
        "}",
        "{gs_gyronome_blessed == 0:",
        "    ~ gs_gyronome_blessed = 1",
        "    **Gyronome adjusted.**",
        "}",
    ],
    191: [
        "// P2: weapons confiscated (enrich_p2)",
        "{staff_lost == 0:",
        "    ~ staff_lost = 1",
        "    ~ gs_staff_confiscated = 1",
        "    **Confiscated:** Wizard's Staff taken.",
        "}",
        "{(special_items ? OtherWeapon) or (special_items ? Spear):",
        "    {not ((special_items ? SilverKnife) or (special_items ? JewelledDagger)):",
        "        ~ gs_side_weapon = 0",
        "    }",
        "    {gs_weapon_confiscated == 0:",
        "        ~ gs_weapon_confiscated = 1",
        "        **Confiscated:** other weapon taken.",
        "    }",
        "}",
    ],
    278: [
        "// P2: Backpack recovered (enrich_p2)",
        "{backpack_lost != 0:",
        "    ~ backpack_lost = 0",
        "    **Backpack recovered:** Backpack contents regained.",
        "}",
    ],
}


_TOP_DIVERT_RE = re.compile(r"^->\s*(sect\d+|combat\(|END\b|game_over)")


def _insert_index(lines):
    depth = 0
    for idx, ln in enumerate(lines):
        s = ln.strip()
        if depth == 0 and (
            parse_choice(ln)
            or _TOP_DIVERT_RE.match(s)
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


def pass_entry_blocks(data, sids):
    done = 0
    for sid, block in sorted(ENTRY_BLOCKS.items()):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None:
            continue
        if any(block[0] in ln for ln in lines):
            # Idempotence migration (review round (l)): chunks
            # enriched before the confiscated-gate fix carry the
            # old {staff_lost != 0: recovery shape under the same
            # marker; rewrite it in place instead of skipping, so
            # a re-run over pre-(l) built chunks converges.
            if sid in (49, 99, 107):
                mi = next(i for i, ln in enumerate(lines) if block[0] in ln)
                if mi + 1 < len(lines) and lines[mi + 1].strip() == "{staff_lost != 0:":
                    # Forward-scan for the old block's closing
                    # brace at the opening line's indent instead
                    # of the fixed mi+6 offset (review round (o)):
                    # correct for the verified 5-line old shape
                    # (close at mi+5, remainder from mi+6) and
                    # robust to interior-line changes. Abort if
                    # a choice/divert appears first (no close).
                    _gate = lines[mi + 1]
                    _indent = _gate[:len(_gate) - len(_gate.lstrip())]
                    _close = None
                    for _j in range(mi + 1, len(lines)):
                        _ln = lines[_j]
                        if parse_choice(_ln) or _TOP_DIVERT_RE.match(_ln.strip()):
                            break
                        if (
                            _ln.strip() == "}"
                            and _ln[:len(_indent)] == _indent
                            and len(_ln) - len(_ln.lstrip()) == len(_indent)
                        ):
                            _close = _j
                            break
                    if _close is not None:
                        lines = lines[:mi + 1] + block[1:] + lines[_close + 1:]
                        put_lines(data, sid, lines, suffix)
                        done += 1
            continue
        idx = _insert_index(lines)
        if idx is None:
            warn(sid, "entry-block anchor not found")
            continue
        put_lines(data, sid, lines[:idx] + block + lines[idx:], suffix)
        done += 1
    return done


# --- Choice gates: possession / threshold / voluntary floors
# (authoritative replacement; idempotent because a correct
# condition is untouched) ---

ANY_KEY_COND = "((special_items ? EagleKey) or (special_items ? WolfKey) or (special_items ? DragonKey) or (special_items ? SpiderKey) or (backpack_items ? CrystalTowerKeys) or gs_key_eagle != 0 or gs_key_wolf != 0 or gs_key_dragon != 0 or gs_key_spider != 0)"
SUM20_LO = "(gs_end + gs_willpower) <= 20"
SUM20_HI = "(gs_end + gs_willpower) > 20"

CHOICE_GATES = {
    # Stat-total threshold partitions (both branches gated).
    (21, 271): SUM20_LO, (21, 284): SUM20_HI,
    (220, 271): SUM20_LO, (220, 284): SUM20_HI,
    (248, 271): SUM20_LO, (248, 284): SUM20_HI,
    (326, 271): SUM20_LO, (326, 284): SUM20_HI,
    (32, 67): "gs_willpower >= 12", (32, 104): "gs_willpower < 12",
    (202, 16): "gs_willpower >= 12", (202, 28): "gs_willpower < 12",
    (171, 84): "(gs_cs + gs_willpower) >= 16",
    (171, 129): "(gs_cs + gs_willpower) < 16",
    (247, 215): "(gs_cs + gs_willpower) >= 15",
    (247, 233): "(gs_cs + gs_willpower) < 15",
    (219, 163): "gs_willpower > 10", (219, 179): "gs_willpower <= 10",
    # Printed WILLPOWER floors on single legs (fallbacks exist).
    (66, 21): "gs_willpower >= 4",
    (85, 220): "gs_willpower >= 4",
    (226, 334): "gs_willpower >= 6",
    (334, 80): "gs_willpower >= 11",
    (162, 192): "gs_willpower >= 2",
    (176, 192): "gs_willpower >= 2",
    (185, 192): "gs_willpower >= 2",
    # Possession conditions printed in the choice text.
    (118, 312): "(special_items ? EzeranAcid)",
    (118, 319): "has_magic(Alchemy) and (herb_pouch_items ? EzeranCrystals) and (herb_pouch_items ? Sulphur) and (herb_pouch_items ? Saltpetre) and (backpack_items ? PestleAndMortar)",
    (121, 102): "(special_items ? MindGem) and gs_willpower >= 1",
    (205, 231): ANY_KEY_COND,
    # Sect 231 widened with the collective CrystalTowerKeys item
    # (Phase 3): sect 205 admits that item, so every 231 key choice
    # also accepts it; prevents a zero-choice gather for a holder
    # whose individual key flags are unset.
    (231, 98): "((special_items ? SpiderKey) or gs_key_spider != 0 or (backpack_items ? CrystalTowerKeys))",
    (231, 251): "((special_items ? WolfKey) or gs_key_wolf != 0 or (backpack_items ? CrystalTowerKeys))",
    (231, 68): "((special_items ? EagleKey) or gs_key_eagle != 0 or (backpack_items ? CrystalTowerKeys))",
    (231, 281): "((special_items ? DragonKey) or gs_key_dragon != 0 or (backpack_items ? CrystalTowerKeys))",
    (278, 303): "gs_gyronome_blessed != 0",
    (278, 314): "gs_gyronome_blessed == 0",
    (280, 301): "(special_items ? MindGem) and gs_willpower >= 1",
    (315, 301): "(special_items ? MindGem) and gs_willpower >= 1",
    (320, 301): "(special_items ? MindGem) and gs_willpower >= 1",
    # Voluntary Magick choices: floor at the target-entry cost
    # (printed rule: never choose a Power without sufficient
    # WILLPOWER). Every site has an ungated fallback choice in
    # the same gather, so flooring cannot hide every choice.
    (8, 149): "has_magic(Prophecy) and gs_willpower >= 1",
    (42, 149): "has_magic(Prophecy) and gs_willpower >= 1",
    (10, 161): "has_magic(Prophecy) and gs_willpower >= 1",
    (10, 193): "has_magic(Psychomancy) and gs_willpower >= 1",
    (56, 161): "has_magic(Prophecy) and gs_willpower >= 1",
    (56, 193): "has_magic(Psychomancy) and gs_willpower >= 1",
    (143, 161): "has_magic(Prophecy) and gs_willpower >= 1",
    (143, 193): "has_magic(Psychomancy) and gs_willpower >= 1",
    (161, 193): "has_magic(Psychomancy) and gs_willpower >= 1",
    (16, 25): "has_magic(Sorcery) and gs_willpower >= 2",
    # Summoning presupposes a Staff to summon: held (fresh /
    # veteran-taken) or confiscated at sect191 (wrench it back,
    # sect49). A veteran who left the Staff at creation
    # (staff_lost = 1, never confiscated) must not be offered
    # it; the rush leg (16->57) stays ungated (review (l)).
    (16, 49): "has_magic(Sorcery) and gs_willpower >= 3 and (staff_lost == 0 or gs_staff_confiscated != 0)",
    (23, 347): "has_magic(Prophecy) and gs_willpower >= 1",
    (70, 347): "has_magic(Prophecy) and gs_willpower >= 1",
    (100, 347): "has_magic(Prophecy) and gs_willpower >= 1",
    (132, 347): "has_magic(Prophecy) and gs_willpower >= 1",
    (302, 347): "has_magic(Prophecy) and gs_willpower >= 1",
    (75, 78): "has_magic(Elementalism) and gs_willpower >= 1",
    (205, 78): "has_magic(Elementalism) and gs_willpower >= 1",
    (85, 103): "has_magic(Enchantment) and gs_willpower >= 2",
    (86, 345): "has_magic(Prophecy) and gs_willpower >= 1",
    (134, 345): "has_magic(Prophecy) and gs_willpower >= 1",
    (116, 147): "has_magic(Prophecy) and gs_willpower >= 1",
    (116, 152): "has_magic(Psychomancy) and gs_willpower >= 1",
    (147, 152): "has_magic(Psychomancy) and gs_willpower >= 1",
    (152, 147): "has_magic(Prophecy) and gs_willpower >= 1",
    (121, 111): "has_magic(Enchantment) and gs_willpower >= 1",
    (127, 207): "has_magic(Prophecy) and gs_willpower >= 1",
    (127, 213): "has_magic(Enchantment) and gs_willpower >= 1",
    (207, 213): "has_magic(Enchantment) and gs_willpower >= 1",
    (128, 146): "has_magic(Prophecy) and gs_willpower >= 1",
    (154, 169): "has_magic(Elementalism) and gs_willpower >= 1",
    (160, 169): "has_magic(Elementalism) and gs_willpower >= 1",
    (183, 169): "has_magic(Elementalism) and gs_willpower >= 1",
    (155, 5): "has_magic(Prophecy) and gs_willpower >= 1",
    (175, 5): "has_magic(Prophecy) and gs_willpower >= 1",
    (195, 5): "has_magic(Prophecy) and gs_willpower >= 1",
    (166, 39): "has_magic(Psychomancy) and gs_willpower >= 1",
    (166, 55): "has_magic(Prophecy) and gs_willpower >= 1",
    (230, 39): "has_magic(Psychomancy) and gs_willpower >= 1",
    (230, 55): "has_magic(Prophecy) and gs_willpower >= 1",
    (191, 9): "has_magic(Prophecy) and gs_willpower >= 1",
    (249, 24): "has_magic(Prophecy) and gs_willpower >= 1",
    (250, 299): "has_magic(Prophecy) and gs_willpower >= 1",
    (257, 337): "has_magic(Prophecy) and gs_willpower >= 1",
    (323, 337): "has_magic(Prophecy) and gs_willpower >= 1",
    (280, 294): "has_magic(Enchantment) and gs_willpower >= 2",
    (315, 294): "has_magic(Enchantment) and gs_willpower >= 2",
    (320, 294): "has_magic(Enchantment) and gs_willpower >= 2",
    (324, 236): "has_magic(Prophecy) and gs_willpower >= 1",
    (336, 224): "has_magic(Psychomancy) and gs_willpower >= 1",
    (118, 173): "has_magic(Sorcery) and gs_willpower >= 2",
    # Voluntary Staff / stated-cost legs whose amount lands at
    # the target entry (floored here; entry spend coded once).
    # Sect 15 exception (review round (j)): the gather has NO
    # ungated fallback (both printed legs cost WILLPOWER at their
    # targets), so the cheaper leg (15->36) stays unfloored --
    # flooring both legs left a zero-choice knot at WILLPOWER <= 0
    # after the entry spend. The >= 2 floor on the dearer leg
    # (15->3) stands (the plain leg remains as fallback).
    (15, 3): "gs_willpower >= 2",
    (24, 148): "gs_willpower >= 2",
    (96, 148): "gs_willpower >= 2",
    (142, 148): "gs_willpower >= 2",
    (249, 148): "gs_willpower >= 2",
    (49, 340): "gs_willpower >= 2",
    (121, 120): "gs_willpower >= 2",
    (75, 64): "gs_willpower >= 2",
    (118, 261): "gs_willpower >= 2",
    (96, 138): "gs_willpower >= 1",
    (207, 237): "gs_willpower >= 1",
    (253, 276): "gs_willpower >= 1",
    (299, 317): "gs_willpower >= 1",
    (339, 112): "gs_willpower >= 2",
    # Review round (j): further voluntary legs with an ungated
    # fallback in the same gather, floored at the target-entry
    # cost (each verified against its gather; 41/54/73 cross-seeks
    # keep the ungated Cease/Stop leg and the ->88 hub leg, whose
    # entry spend is 0, unfloored as before).
    (41, 73): "gs_willpower >= 1",
    (41, 54): "gs_willpower >= 1",
    (54, 41): "gs_willpower >= 1",
    (54, 73): "gs_willpower >= 1",
    (73, 41): "gs_willpower >= 1",
    (73, 54): "gs_willpower >= 1",
    (70, 339): "gs_willpower >= 1",
    (206, 339): "gs_willpower >= 1",
    (223, 339): "gs_willpower >= 1",
    (72, 326): "gs_willpower >= 3",
    (130, 34): "gs_willpower >= 1",
    (222, 334): "gs_willpower >= 2",
    (346, 334): "gs_willpower >= 2",
    (227, 31): "gs_willpower >= 2",
    (267, 313): "gs_willpower >= 1",
    (289, 313): "gs_willpower >= 1",
}


# --- choice labels: generic "Use it" sweep (review round (l)) ---
# enrich_p1's label pass rewrites the (sect, target) table and
# the generic shapes it can see, but some choice gates are
# authored HERE (pass_choice_gates below runs after enrich_p1):
# the sect121 MindGem choice is ungated in the draft, so at
# enrich_p1 time its cond names neither Power nor item and the
# generic rule cannot fire. This sweep re-applies the same
# cond-based generic rules after pass_choice_gates has made
# the conditions authoritative. Idempotent: rewritten labels
# no longer match. (Table fixes live in enrich_p1 only.)
GENERIC_LABEL_RE = re.compile(r"^Use it(?: \(\d+\))?\.$")
GENERIC_PASS_LABEL_RE = re.compile(r"^Use it to pass the guard undetected(?: \(\d+\))?\.$")
CHOICE_BODY_LABEL_RE = re.compile(
    r"^(\s*\+)\s*(?:\{([^}]*)\}\s*)?\[([^\]]*)\]\s+\*\*(.+?)\*\*(?:<br>)?\s*$"
)


def generic_label(label, cond):
    lab = label.strip()
    if GENERIC_LABEL_RE.match(lab):
        m = re.search(r"has_magic\((\w+)\)", cond)
        if m:
            return "Use %s." % m.group(1)
        if "MindGem" in cond:
            return "Use the MindGem."
        if "elessin_pipes" in cond:
            return "Use the Elessi Pipe."
        if "? Rope" in cond:
            return "Use the Rope."
    elif GENERIC_PASS_LABEL_RE.match(lab):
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
            new_label = generic_label(p["label"], p["cond"] or "") if p else None
            if new_label:
                prefix = "+ {%s} " % p["cond"] if p["cond"] else "+ "
                new_lines.append("%s[%s] **%s**<br> -> sect%d" % (prefix, new_label, new_label, p["target"]))
                changed = True
            else:
                mb = CHOICE_BODY_LABEL_RE.match(ln)
                body_label = generic_label(mb.group(3), mb.group(2) or "") if mb else None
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


def pass_choice_gates(data, sids):
    done = 0
    for sid in sids:
        gates = {t: c for (s, t), c in CHOICE_GATES.items() if s == sid}
        if not gates:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None:
            continue
        new_lines = []
        applied = 0
        for ln in lines:
            p = parse_choice(ln)
            if p and p["target"] in gates and p["cond"] != gates[p["target"]]:
                new_lines.append(
                    "+ {%s} [%s] **%s**<br> -> sect%d"
                    % (gates[p["target"]], p["label"], p["label"], p["target"])
                )
                applied += 1
            else:
                new_lines.append(ln)
        if applied:
            put_lines(data, sid, new_lines, suffix)
            done += applied
    return done


# --- Body stat effects (printed spends / gains / losses) ---

BODY_MARKER = "// P5: body stat effects (enrich_p2)"

BODY_EFFECTS = {
    3: [("will_spend", 2)], 5: [("will_spend", 1)], 9: [("will_spend", 1)],
    15: [("will_spend", 1)], 21: [("will_spend", 3)], 24: [("will_spend", 1)],
    25: [("will_spend", 2)], 31: [("will_spend", 2)], 34: [("will_spend", 1)],
    36: [("will_spend", 1)], 39: [("will_spend", 1)], 41: [("will_spend", 1)],
    46: [("will_gain", 1)], 49: [("will_spend", 3)], 54: [("will_spend", 1)],
    55: [("will_spend", 1)], 64: [("will_spend", 2)], 73: [("will_spend", 1)],
    78: [("will_spend", 1)], 96: [("will_spend", 1)], 101: [("will_spend", 1)],
    102: [("will_spend", 1)], 103: [("will_spend", 2)], 111: [("will_spend", 1)],
    112: [("will_spend", 2)], 120: [("will_spend", 2)], 138: [("will_spend", 1)],
    146: [("will_spend", 1)], 147: [("will_spend", 1)], 148: [("will_spend", 2)],
    149: [("will_spend", 1)], 152: [("will_spend", 1)], 154: [("will_spend", 2)],
    161: [("will_spend", 1)], 169: [("will_spend", 1)],
    173: [("will_spend", 2), ("door_open", 0)], 193: [("will_spend", 1)],
    207: [("will_spend", 1)], 213: [("will_spend", 1)], 219: [("will_spend", 1)],
    220: [("will_spend", 3)], 224: [("will_spend", 1)], 236: [("will_spend", 1)],
    237: [("will_spend", 1)], 248: [("will_spend", 3)],
    261: [("will_spend", 2), ("door_open", 0)], 268: [("will_spend", 1)],
    276: [("will_spend", 1), ("end_lose", 1)], 294: [("will_spend", 2)],
    299: [("will_spend", 1)], 301: [("will_spend", 1)], 312: [("door_open", 0)],
    313: [("will_spend", 1)], 317: [("will_spend", 1)], 326: [("will_spend", 3)],
    334: [("will_spend", 2)], 337: [("will_spend", 1)], 339: [("will_spend", 1)],
    340: [("will_spend", 2)], 345: [("will_spend", 1)], 347: [("will_spend", 1)],
    192: [("end_halve_up", 0)], 216: [("end_gain", 2)],
    293: [("end_gain", 4)], 296: [("end_lose", 6)],
    324: [("end_gain", 2), ("will_gain", 1)],
    338: [("end_gain", 4), ("will_gain", 2)],
}


def _effect_lines(ops, i=""):
    lines = []
    for kind, n in ops:
        if kind == "will_spend":
            lines += [
                i + "~ spend_willpower(%d)" % n,
                i + "**WILLPOWER spent:** %d. WILLPOWER remaining: {gs_willpower}." % n,
            ]
        elif kind == "will_gain":
            lines += [
                i + "~ gs_willpower = gs_willpower + %d" % n,
                i + "**WILLPOWER increased:** +%d. WILLPOWER: {gs_willpower}." % n,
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
                i + "**ENDURANCE restored:** +%d (capped). ENDURANCE: {gs_end}." % n,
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
        elif kind == "door_open":
            lines += [
                i + "{gs_door_opened == 0:",
                i + "    ~ gs_door_opened = 1",
                i + "    **Door opened.**",
                i + "}",
            ]
        else:
            raise ValueError("unknown body effect %r" % (kind,))
    return lines


def pass_body_effects(data, sids):
    done = 0
    for sid, ops in sorted(BODY_EFFECTS.items()):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or any(BODY_MARKER in ln for ln in lines):
            continue
        idx = _insert_index(lines)
        if idx is None:
            warn(sid, "body-effects anchor not found")
            continue
        block = [BODY_MARKER] + _effect_lines(ops)
        put_lines(data, sid, lines[:idx] + block + lines[idx:], suffix)
        done += 1
    return done


# --- Voluntary spend choices stated in the choice text ---
# Coded in the choice body (loud line follows) and floored on
# WILLPOWER, preserving any printed gate already on the choice.
# Every site has an ungated fallback choice in the same gather.

CHOICE_SPEND_MARKER = "// P5: choice WILLPOWER spend (enrich_p2)"

SPEND_CHOICES = {
    (113, 185): 2, (162, 185): 2, (176, 185): 2,
    (213, 253): 1, (345, 288): 1,
}


def pass_spend_choices(data, sids):
    done = 0
    for sid in sids:
        spends = {t: n for (s, t), n in SPEND_CHOICES.items() if s == sid}
        if not spends:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None:
            continue
        new_lines = []
        applied = 0
        for i, ln in enumerate(lines):
            p = parse_choice(ln)
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if (
                p and p["target"] in spends and not p["cond"]
                and CHOICE_SPEND_MARKER not in nxt
            ):
                n = spends[p["target"]]
                new_lines.append(
                    "+ {gs_willpower >= %d} [%s] **%s**<br>" % (n, p["label"], p["label"])
                )
                new_lines.append("    " + CHOICE_SPEND_MARKER)
                new_lines += _effect_lines([("will_spend", n)], i="    ")
                new_lines.append("    -> sect%d" % p["target"])
                applied += 1
            elif (
                p and p["target"] in spends and p["cond"]
                and CHOICE_SPEND_MARKER not in nxt
                and "gs_willpower >=" not in p["cond"]
            ):
                n = spends[p["target"]]
                cond = "%s and gs_willpower >= %d" % (p["cond"], n)
                new_lines.append(
                    "+ {%s} [%s] **%s**<br>" % (cond, p["label"], p["label"])
                )
                new_lines.append("    " + CHOICE_SPEND_MARKER)
                new_lines += _effect_lines([("will_spend", n)], i="    ")
                new_lines.append("    -> sect%d" % p["target"])
                applied += 1
            else:
                new_lines.append(ln)
        if applied:
            put_lines(data, sid, new_lines, suffix)
            done += applied
    return done


# --- Round-limited combats with printed routes ---

ROUND_LIMIT_MARKER = "// P2: round limit (enrich_p2)"
# sect -> (limit, win target, stop target). Sects 87/123 are
# survive-N-rounds single continuations (both legs fall through
# to the same target). Sects 57/322: a kill in the limit round
# takes the win leg; a survived limit takes the cease leg (the
# printed higher-ENDURANCE condition cannot be tested after the
# tunnel, see decisions.log). Sect 296: win-within-3 vs not
# beaten after 3.
ROUND_LIMITS = {
    194: (2, 51, 51),
    57: (3, 107, 99),
    87: (3, 150, 150),
    123: (3, 117, 117),
    296: (3, 106, 287),
    322: (3, 107, 99),
}
WIN_AT_LIMIT_SECTS = {57, 322, 296}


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
        for ln in lines:
            if "-> combat(" in ln and not ln.strip().startswith("//"):
                if not any(ROUND_LIMIT_MARKER in x for x in lines):
                    new_lines.append(ROUND_LIMIT_MARKER)
                    new_lines.append("~ combat_round_limit = %d" % limit)
                    if sid in WIN_AT_LIMIT_SECTS:
                        new_lines.append("~ combat_win_at_limit = 1")
                    applied += 1
                new_lines.append(ln)
                if not any(ROUND_LIMIT_MARKER in x for x in lines):
                    new_lines.append("~ combat_round_limit = 0")
                    if sid in WIN_AT_LIMIT_SECTS:
                        new_lines.append("~ combat_win_at_limit = 0")
                continue
            p = parse_choice(ln)
            if p and p["target"] == win_tgt and win_tgt != stop_tgt:
                cond = 'combat_result == "win" and combat_rounds <= %d' % limit
                if p["cond"] != cond:
                    new_lines.append(
                        "+ {%s} [%s] **%s**<br> -> sect%d"
                        % (cond, p["label"], p["label"], win_tgt)
                    )
                    applied += 1
                    continue
            if p and p["target"] == stop_tgt and win_tgt != stop_tgt:
                cond = 'combat_result == "survived"'
                if p["cond"] != cond:
                    new_lines.append(
                        "+ {%s} [%s] **%s**<br> -> sect%d"
                        % (cond, p["label"], p["label"], stop_tgt)
                    )
                    applied += 1
                    continue
            new_lines.append(ln)
        if applied:
            put_lines(data, sid, new_lines, suffix)
            done += 1
    return done


# --- Pre-combat exits (printed stop/cease at any time) ---

PRECOMBAT_MARKER = "// P2: pre-combat exit (enrich_p2)"
# sect -> (exit target, win target)
PRECOMBAT_AVOID = {
    97: (61, 124),
    243: (218, 286),
}
# Sect 243 only: a lost combat is the printed ending leg, not
# the engine game_over leaf (dead branches divert there).
PRECOMBAT_DEAD_TARGET = {243: 350}
# Sect 97 only: the printed disregard-ENDURANCE-losses rule for
# the door fight (review round (j); previously deferred for lack
# of an engine hook -- gs_ignore_end_loss now provides it).
NO_LOSS_SECTS = {97}


def pass_precombat_avoid(data, sids):
    done = 0
    for sid, (exit_tgt, win_tgt) in sorted(PRECOMBAT_AVOID.items()):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or any(PRECOMBAT_MARKER in ln for ln in lines):
            continue
        exit_label = None
        new_lines = []
        for i, ln in enumerate(lines):
            p = parse_choice(ln)
            if p and p["target"] == exit_tgt:
                exit_label = p["label"]
                continue
            if p and p["target"] == win_tgt:
                cond = 'combat_result == "win"'
                if p["cond"] != cond:
                    new_lines.append(
                        "+ {%s} [%s] **%s**<br> -> sect%d"
                        % (cond, p["label"], p["label"], win_tgt)
                    )
                    continue
            if sid in PRECOMBAT_DEAD_TARGET and p and p["target"] == PRECOMBAT_DEAD_TARGET[sid]:
                # Drop the dead choice entirely (review round
                # (o)): the real dead diverts (gs_dead /
                # combat_result == "dead" -> dead target) are
                # rewritten separately below; a gated choice
                # to the same target is dead code after them.
                continue
            new_lines.append(ln)
        if exit_label is None:
            warn(sid, "pre-combat exit choice not found, restructure skipped")
            continue
        if sid in PRECOMBAT_DEAD_TARGET:
            tgt = PRECOMBAT_DEAD_TARGET[sid]
            fixed = []
            replaced = 0
            for i, ln in enumerate(new_lines):
                if (
                    ln.strip() == "-> game_over" and i > 0
                    and (
                        new_lines[i - 1].strip() == "{gs_dead:"
                        or 'combat_result == "dead"' in new_lines[i - 1]
                    )
                ):
                    fixed.append("    -> sect%d" % tgt if ln.startswith("    ") else "-> sect%d" % tgt)
                    replaced += 1
                else:
                    fixed.append(ln)
            if not replaced:
                warn(sid, "pre-combat dead-branch divert not found")
                continue
            new_lines = fixed
        pre_idx = None
        for i, ln in enumerate(new_lines):
            if "-> combat(" in ln and not ln.strip().startswith("//"):
                pre_idx = i
                break
        if pre_idx is None:
            warn(sid, "pre-combat anchor not found, restructure skipped")
            continue
        gather = "fight_%d" % sid
        block = [
            PRECOMBAT_MARKER,
            "+ [%s] **%s**<br> -> sect%d" % (exit_label, exit_label, exit_tgt),
            "+ [Fight.] **Fight.**<br> -> %s" % gather,
            "- (%s)" % gather,
        ]
        if sid in NO_LOSS_SECTS:
            block.append("~ gs_ignore_end_loss = 1")
            block.append("**ENDURANCE losses disregarded this combat.**")
        new_lines = new_lines[:pre_idx] + block + new_lines[pre_idx:]
        put_lines(data, sid, new_lines, suffix)
        done += 1
    return done


# --- Sect 118 door revisit (footnote ruling: an opened door is
# stepped through or left by, never re-opened) ---

DOOR118_MARKER = "// P2: door revisit (enrich_p2)"


def pass_door118(data, sids):
    done = 0
    sid = 118
    if sid not in sids:
        return 0
    lines, suffix = get_lines(data, sid)
    if lines is None or any(DOOR118_MARKER in ln for ln in lines):
        return 0
    choice_idx = [i for i, ln in enumerate(lines) if parse_choice(ln)]
    if not choice_idx:
        warn(sid, "door118 choices not found")
        return 0
    first = choice_idx[0]
    last = choice_idx[-1]
    original = lines[first:last + 1]
    block = [
        DOOR118_MARKER,
        "{gs_door_opened != 0:",
        "    + [Step through the open door.] **Step through the open door.**<br> -> sect125",
        "    + [Go back to the large stairway.] **Go back to the large stairway.**<br> -> sect239",
        "- else:",
    ]
    block += ind(original, "    ")
    # Review round (j): ungated fallback in the unopened branch
    # (mirrors the opened branch's go-back choice) so a player
    # with no door-opening means left in the gather is not faced
    # with a zero-choice knot; BFS cannot see this state because
    # gs_door_opened is untracked.
    block.append(
        "    + [Go back to the large stairway (the door stays locked).] **Go back to the large stairway (the door stays locked).**<br> -> sect239"
    )
    block.append("}")
    new_lines = lines[:first] + block + lines[last + 1:]
    put_lines(data, sid, new_lines, suffix)
    return 1


# --- Long-knot pagination (knots over 40 wrapped lines): split
# top-level prose into <=1150-char pages separated by [Continue.]
# choices to separate page knots. Sect-based parsers keep one
# sect knot; page turns are not sect edges. Splits only between
# top-level prose lines at brace depth 0, never inside choices
# or conditional blocks.

LONG_SECTS = [12, 105, 116, 250]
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
        # Head: knot header plus any leading comment lines.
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
        # Precompute brace depth at each line boundary (depth of
        # the block context the following line sits in).
        for i in range(j, len(lines)):
            ln = lines[i]
            s = ln.strip()
            # Split before this prose line if the current page is
            # full and this boundary is a safe top-level prose join.
            if (
                i > j
                and depth == 0
                and _is_top_prose(ln)
                and _is_top_prose(lines[i - 1])
                and page_chars > 0
                and page_chars + _qa_prose_len(s) > PAGE_TARGET
            ):
                page_no += 1
                new_lines.append("+ [Continue.] **Continue.**<br> -> page%d_%d" % (sid, page_no))
                new_lines.append("")
                new_lines.append("=== page%d_%d ===" % (sid, page_no))
                page_chars = 0
            new_lines.append(ln)
            page_chars += _qa_prose_len(s)
            if s == "}":
                depth = max(0, depth - 1)
            elif s.startswith("{") and s.endswith(":") and not s.startswith('{"\"}'):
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
        ("acid319", pass_acid319(data, sids)),
    ]
    main_counts = pass_main(data, sids)
    counts.append(("main-item", main_counts["item"]))
    counts.append(("main-verdict", main_counts["verdict"]))
    counts += [
        ("entry-blocks", pass_entry_blocks(data, sids)),
        ("choice-gates", pass_choice_gates(data, sids)),
        ("choice-labels", pass_choice_labels(data, sids)),
        # Body effects BEFORE spend-choices (Phase 3 fix): the body
        # insertion anchor keys on the first single-line choice;
        # spend-choices rewrites its choice to multi-line first, which
        # pushed the entry spend inside that choice block at sects
        # 213/345 (exit paths skipped the entry cost).
        ("body-effects", pass_body_effects(data, sids)),
        ("spend-choices", pass_spend_choices(data, sids)),
        ("round-limits", pass_round_limits(data, sids)),
        ("precombat-avoid", pass_precombat_avoid(data, sids)),
        ("door118", pass_door118(data, sids)),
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

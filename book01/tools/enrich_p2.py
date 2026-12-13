#!/usr/bin/env python3
"""Phase 4b content enrichment for Book 1 (enrich_p2).

Original code only: codes the item / nobles / meal mechanics that
the draft flagged with TODO(mech-item), TODO(mech-nobles) and
TODO(mech-meal), gates the leftover discipline-name choices left
ungated by earlier phases, and drops each TODO once its section is
coded or adjudicated as flavour/no-op (verdicts in decisions.log).
Item state lives in book01/rules.ink LISTs; gate conditions emitted
by enrich_p1 test LIST membership in those same lists.

Idempotent: the main pass keys on the TODO lines (a second run
finds none and changes nothing); the choice-body and discipline
passes key on their own markers/conditions. Re-runnable after
draft --force + enrich_p1 regenerates the chunks. Run from the
repo root with no args, as ``python book01/tools/enrich_p2.py``
(build.py enrich_pN step).

No book text is embedded: transforms are data tables (section
numbers, item identifiers, amounts) plus short generic UI labels.
Optional takes are coded as fall-through choice splits (take /
leave) that keep the section's divert targets unchanged.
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
    r"^(\s*\+)\s*(?:\{([^}]*)\}\s*)?\[([^\]]*)\]\s+\*\*(.+?)\*\*\s*->\s*sect(\d+)\s*$"
)
DIVERT_RE = re.compile(r"->\s*sect(\d+)")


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


# --- Ink block generators (indent-relative; "" = knot top level) ---

def pickup_backpack(item, display, i=""):
    return [
        i + "{backpack_count() < 8:",
        i + "    ~ backpack_items += " + item,
        i + "    **Picked up:** %s. Backpack: {backpack_count()}/8." % display,
        i + "- else:",
        i + "    **Backpack full (8/8): %s left behind.**" % display,
        i + "}",
    ]


def pickup_special(item, display, i=""):
    return [
        i + "~ special_items += " + item,
        i + "**Picked up:** %s (Special Item)." % display,
    ]


def pickup_pouch(item, display, i=""):
    return [
        i + "{herb_pouch_count() < 8:",
        i + "    ~ herb_pouch_items += " + item,
        i + "    **Picked up:** %s (Herb Pouch). Pouch: {herb_pouch_count()}/8." % display,
        i + "- else:",
        i + "    **Herb Pouch full (8/8): %s left behind.**" % display,
        i + "}",
    ]


def dose_pickup_backpack(display, i=""):
    return [
        i + "{backpack_count() < 8:",
        i + "    ~ laumspur_doses = laumspur_doses + 1",
        i + "    ~ backpack_items += LaumspurDose",
        i + "    **Picked up:** %s. Backpack: {backpack_count()}/8." % display,
        i + "- else:",
        i + "    **Backpack full (8/8): %s left behind.**" % display,
        i + "}",
    ]


def pickup_meals(n, i=""):
    lines = []
    for _ in range(n):
        lines += [
            i + "{backpack_count() < 8:",
            i + "    ~ meals = meals + 1",
            i + "    **Picked up:** Meal. Meals: {meals}.",
            i + "- else:",
            i + "    **Backpack full (8/8): Meal left behind.**",
            i + "}",
        ]
    return lines


def eat_meals(n, i=""):
    lines = []
    for _ in range(n):
        lines += [
            i + "// P2: instructed Meal (enrich_p2)",
            i + "~ p2_ate_meal = meals > 0",
            i + "~ require_meal()",
            i + "{p2_ate_meal:",
            i + "    **Meal eaten.** Meals: {meals}.",
            i + "- else:",
            i + "    **No Meal held: lose 3 ENDURANCE. ENDURANCE: {gs_end}.**",
            i + "}",
            i + "{gs_dead:",
            i + "    -> game_over",
            i + "}",
        ]
    return lines


def give_meals(n, i=""):
    return [
        i + "{meals >= %d:" % n,
        i + "    ~ meals = meals - %d" % n,
        i + "    **Meals given:** %d Meals. Meals: {meals}." % n,
        i + "- else:",
        i + "    **Meals given:** {meals} Meals (all held).",
        i + "    ~ meals = 0",
        i + "}",
    ]


def noble_gain(n, i=""):
    return [
        i + "~ add_nobles(%d)" % n,
        i + "**Gained:** %d Nobles. Nobles: {nobles}." % n,
    ]


def noble_pay(n, i=""):
    return [
        i + "~ p2_paid_nobles = take_nobles(%d)" % n,
        i + "{p2_paid_nobles:",
        i + "    **Paid:** %d Nobles. Nobles: {nobles}." % n,
        i + "- else:",
        i + "    **Cannot pay:** %d Nobles. Nobles held: {nobles}." % n,
        i + "}",
    ]


def tarama_gain(n, i=""):
    return [
        i + "~ tarama_seeds = tarama_seeds + %d" % n,
        i + "**Picked up:** %d Tarama Seeds (no room taken). Seeds: {tarama_seeds}." % n,
    ]


def remove_item(listvar, item, display, verb, i=""):
    return [
        i + "{%s ? %s:" % (listvar, item),
        i + "    ~ %s -= %s" % (listvar, item),
        i + "    **%s:** %s." % (verb, display),
        i + "}",
    ]


def split_take(take_label, body, leave_label, i=""):
    # Fall-through take/leave choice split; the gather keeps the
    # section's original following divert(s) as the only exits.
    lines = [
        i + "+ [%s] **%s**" % (take_label, take_label),
    ]
    lines += ind(body)
    lines += [
        i + "+ [%s] **%s**" % (leave_label, leave_label),
        i + "-",
    ]
    return lines


def shop_split(take_label, price, gain_lines, leave_label, i=""):
    # Pay at body indent, then gain lines nested in the paid branch.
    lines = [
        i + "+ [%s] **%s**" % (take_label, take_label),
        i + "    ~ p2_paid_nobles = take_nobles(%d)" % price,
        i + "    {p2_paid_nobles:",
    ]
    lines += ind(gain_lines, "        ")
    lines += [
        i + "    - else:",
        i + "        **Cannot pay:** %d Nobles. Nobles held: {nobles}." % price,
        i + "    }",
        i + "+ [%s] **%s**" % (leave_label, leave_label),
        i + "-",
    ]
    return lines


def confiscate_block(i=""):
    return [
        i + "// P2: Staff and Backpack confiscated (enrich_p2)",
        i + "{staff_lost == 0 and backpack_lost == 0:",
        i + "    ~ staff_lost = 1",
        i + "    ~ backpack_lost = 1",
        i + "    **Confiscated:** Wizard's Staff and Backpack taken.",
        i + "}",
    ]


def recover_block(i=""):
    return [
        i + "// P2: Staff and Backpack recovered (enrich_p2)",
        i + "{staff_lost != 0 or backpack_lost != 0:",
        i + "    ~ staff_lost = 0",
        i + "    ~ backpack_lost = 0",
        i + "    **Recovered:** Wizard's Staff and Backpack returned.",
        i + "}",
    ]


def laumspur_branch(i=""):
    # Alchemist stores the dose (pouch cap, dose count var); anyone
    # else swallows it fresh for a capped +4 ENDURANCE.
    return [
        i + "// P2: Laumspur pick/store/swallow (enrich_p2)",
        i + "{has_magic(Alchemy):",
        i + "    {herb_pouch_count() < 8:",
        i + "        ~ laumspur_doses = laumspur_doses + 1",
        i + "        **Stored:** Laumspur dose (Herb Pouch). Doses: {laumspur_doses}.",
        i + "    - else:",
        i + "        **Herb Pouch full (8/8): Laumspur left.**",
        i + "    }",
        i + "- else:",
        i + "    ~ gs_end = gs_end + 4",
        i + "    {gs_end > gs_end_max:",
        i + "        ~ gs_end = gs_end_max",
        i + "    }",
        i + "    **Laumspur swallowed fresh:** +4 ENDURANCE (capped). ENDURANCE: {gs_end}.",
        i + "}",
    ]


# --- Per-section specs: sid -> (anchor, lines, tagset) ---
# anchor "todo": insert at the first mech TODO line, then drop all
# mech TODOs in the knot. "first_choice": insert before the first
# choice line. Sect 101 is special-cased in the driver.
# tagset records which TODO classes the spec codes (for the summary
# line); verdict-only sects have an empty tagset entry via VERDICTS.

VERDICTS = {
    # Pure flavour / no takeable item / use-in-action only; the TODO
    # is dropped with no state change (reasons in decisions.log (g)).
    29, 39, 52, 74, 112, 151, 190, 194, 207, 219, 284, 294, 349,
}

SPECS = {}


def spec(sid, lines, tags, anchor="todo"):
    SPECS[sid] = (anchor, lines, set(tags))


# Meal-coded sects (instructed eats / gives)
spec(2, eat_meals(2), {"meal"})
spec(3, eat_meals(1) + give_meals(2), {"meal"})
spec(59, eat_meals(1), {"meal"})
spec(78, eat_meals(1), {"meal"})
spec(168, eat_meals(2), {"meal"})

# Mandatory noble payments / gains and meal gains
spec(16, noble_pay(20) + pickup_backpack("JadeStones", "20 Jade Stones"), {"nobles", "item"})
spec(21, [], set())  # verdict: companion's own purchase, no player change
spec(217, noble_pay(5), {"nobles"})
spec(252, pickup_meals(5), {"meal", "item"})
spec(339, noble_pay(1), {"nobles"})

# Single conditional removals / confiscations / recoveries
spec(51, remove_item("backpack_items", "KazimStone", "Kazim Stone", "Lost"), {"item"})
spec(73, remove_item("herb_pouch_items", "EzeranAcid", "Ezeran Acid (vial discarded)", "Used"), {"item"})
spec(264, remove_item("backpack_items", "PinkLiquid", "Pink Liquid (swallowed; vial discarded)", "Used"), {"item"})
spec(269, remove_item("backpack_items", "Rope", "Rope", "Lost"), {"item"})
spec(291, confiscate_block(), {"item"})
spec(300, confiscate_block(), {"item"})
spec(311, confiscate_block(), {"item"})
spec(245, recover_block(), {"item"})

# Laumspur store/swallow branches
spec(38, laumspur_branch(), {"item"})
spec(58, laumspur_branch(), {"item"})

# Optional single/multi splits on linear flows
spec(37, split_take("Keep the Keys and Nobles.", pickup_special("GaolersKeys", "Gaoler's Keys") + noble_gain(3), "Leave them.")
     + split_take("Take the Dagger.", pickup_special("OtherWeapon", "Dagger"), "Leave the Dagger."), {"nobles", "item"})
spec(71, split_take("Keep the Nobles.", noble_gain(10), "Leave the Nobles.")
     + split_take("Take the Dagger.", pickup_special("OtherWeapon", "Dagger"), "Leave the Dagger."), {"nobles", "item"})
spec(171, split_take("Keep the Nobles.", noble_gain(5), "Leave the Nobles.")
     + split_take("Take the Sword.", pickup_special("OtherWeapon", "Sword"), "Leave the Sword."), {"nobles", "item"})
spec(87, pickup_special("Amulet", "Amulet")
     + split_take("Take the Dagger.", pickup_special("OtherWeapon", "Dagger"), "Leave the Dagger."), {"item"})
spec(125, split_take("Keep the Keys.", pickup_special("GaolersKeys", "Gaoler's Keys"), "Leave the Keys."), {"item"})
spec(209, split_take("Keep the Pink Liquid.", pickup_backpack("PinkLiquid", "Pink Liquid"), "Leave the Pink Liquid.")
     + split_take("Keep the Medallion.", pickup_special("Medallion", "Medallion"), "Leave the Medallion."), {"item"})
spec(221, recover_block()
     + split_take("Take the Kazim Stone.", pickup_backpack("KazimStone", "Kazim Stone"), "Leave the Kazim Stone."), {"item"})

# Sect 243: dagger keep split after the combat, gated on the win.
spec(243, split_take(
    "Keep the Gaoler's Dagger.",
    [
        "{combat_result == \"win\":",
        "    ~ special_items += OtherWeapon",
        "    **Picked up:** Dagger (Weapon).",
        "- else:",
        "    **Dagger not taken.**",
        "}",
    ],
    "Leave the Dagger."), {"item"}, anchor="first_choice")

# Sect 297: mix the acid (consume pouch ingredients, gain the acid).
spec(297, remove_item("herb_pouch_items", "Saltpetre", "Saltpetre (mixed into potion)", "Used")
     + remove_item("herb_pouch_items", "Sulphur", "Sulphur (mixed into potion)", "Used")
     + remove_item("herb_pouch_items", "EzeranCrystals", "Ezeran Crystals (dissolved into potion)", "Used")
     + pickup_pouch("EzeranAcid", "Ezeran Acid"), {"item"})

# Sect 43: backpack contents, keep any (meal gain coded here).
spec(43, split_take("Take the Meals.", pickup_meals(3), "Leave the Meals.")
     + split_take("Take the Laumspur.", dose_pickup_backpack("Laumspur vial"), "Leave the Laumspur.")
     + split_take("Take the Torches.", pickup_backpack("Torch", "Torches"), "Leave the Torches.")
     + split_take("Take the Rope.", pickup_backpack("Rope", "Rope"), "Leave the Rope.")
     + split_take("Take the Tinderbox.", pickup_backpack("Tinderbox", "Tinderbox"), "Leave the Tinderbox."), {"meal", "item"})

# Sect 161: gift list, take any within the Backpack cap.
spec(161, split_take("Take the Silver Charm.", pickup_special("SilverCharm", "Silver Charm"), "Leave the Silver Charm.")
     + split_take("Take the Meals.", pickup_meals(5), "Leave the Meals.")
     + split_take("Take the Broadsword.", pickup_special("OtherWeapon", "Broadsword"), "Leave the Broadsword.")
     + split_take("Take the Laumspur Potions.", dose_pickup_backpack("Laumspur potion") + dose_pickup_backpack("Laumspur potion"), "Leave the Laumspur Potions.")
     + split_take("Take the Rope.", pickup_backpack("Rope", "Rope"), "Leave the Rope."), {"meal", "item"})

# Sect 193: alchemist gift list (Herb Pouch items plus pestle/seeds).
spec(193, split_take("Take the Pestle and Mortar.", pickup_backpack("PestleAndMortar", "Pestle and Mortar"), "Leave the Pestle and Mortar.")
     + split_take("Take the Ezeran Crystals.", pickup_pouch("EzeranCrystals", "Ezeran Crystals"), "Leave the Ezeran Crystals.")
     + split_take("Take the Yabari Ointment.", pickup_pouch("YabariOintment", "Yabari Ointment"), "Leave the Yabari Ointment.")
     + split_take("Take the Tarama Seeds.", tarama_gain(4), "Leave the Tarama Seeds."), {"item"})

# Sect 215: gift list, take any (single-home items; see rules.ink).
spec(215, split_take("Take the Elixir.", pickup_backpack("RendalimElixir", "Rendalim's Elixir"), "Leave the Elixir.")
     + split_take("Take the Meals.", pickup_meals(5), "Leave the Meals.")
     + split_take("Take the Pestle and Mortar.", pickup_backpack("PestleAndMortar", "Pestle and Mortar"), "Leave the Pestle and Mortar.")
     + split_take("Take the Tarama Seeds.", tarama_gain(3), "Leave the Tarama Seeds.")
     + split_take("Take the Calacena Mushrooms.", pickup_backpack("CalacenaMushrooms", "Calacena Mushrooms"), "Leave the Calacena Mushrooms."), {"meal", "item"})

# Sect 183: shop stall, one unit per offered line at its price.
spec(183, shop_split("Buy the Ezeran Crystals.", 5, pickup_pouch("EzeranCrystals", "Ezeran Crystals"), "Leave the Ezeran Crystals.")
     + shop_split("Buy the Pestle and Mortar.", 5, pickup_backpack("PestleAndMortar", "Pestle and Mortar"), "Leave the Pestle and Mortar.")
     + shop_split("Buy the Naphtha.", 2, pickup_backpack("Naphtha", "Naphtha"), "Leave the Naphtha.")
     + shop_split("Buy a Laumspur Vial.", 2, dose_pickup_backpack("Laumspur vial"), "Leave the Laumspur Vial.")
     + shop_split("Buy the Graveweed Essence.", 1, pickup_backpack("GraveweedEssence", "Graveweed Essence"), "Leave the Graveweed Essence.")
     + shop_split("Buy the Alether.", 2, pickup_backpack("Alether", "Alether"), "Leave the Alether.")
     + shop_split("Buy the Azawood Leaves.", 5, pickup_backpack("AzawoodLeaves", "Azawood Leaves"), "Leave the Azawood Leaves.")
     + shop_split("Buy a Tarama Seed.", 3, tarama_gain(1), "Leave the Tarama Seeds."), {"nobles", "item"})

# Sect 101: pass the other weapon to Shan (+2 CS) before the combats,
# expire the modifier after them (special anchors in the driver).
SPEC_101_BEFORE = [
    "// P2: other weapon passed to Shan (enrich_p2)",
    "{special_items ? OtherWeapon:",
    "    ~ special_items -= OtherWeapon",
    "    ~ temp_cs_mod = 2",
    "    ~ temp_cs_mod_rounds = 0",
    "    **Weapon passed to Shan:** Combat Skill +2 for these combats.",
    "}",
]
SPEC_101_AFTER = [
    "// P2: expire Shan weapon modifier (enrich_p2)",
    "{temp_cs_mod != 0:",
    "    **Combat Skill modifier expired.**",
    "}",
    "~ temp_cs_mod = 0",
    "~ temp_cs_mod_rounds = 0",
]
spec(101, [], {"item"})

# Sect 22 / 91 light choices and sect 280 boat sale are coded by the
# choice-body pass below; their TODOs are dropped here as verdicts.
for _sid in (22, 91, 280):
    spec(_sid, [], set())

# --- Ungated discipline-name choices (Phase 3 leftovers) ---
# (sect, target) -> discipline. Only choices that genuinely require
# the Lesser Magick are gated. Left ungated (logged): sect 116 (both
# choices sit behind the already-gated Sorcery entry at sect 175),
# sect 305 (a return divert, no discipline choice of its own), and
# sect 170 -> 159 (already gated by enrich_p1).
DISCIPLINE_GATES = {
    (95, 109): "Sorcery",
    (142, 159): "Sorcery",
    (142, 170): "Alchemy",
    (159, 114): "Sorcery",
    (172, 95): "Sorcery",
    (172, 124): "Enchantment",
    (172, 271): "Elementalism",
    (172, 151): "Alchemy",
    (172, 236): "Psychomancy",
    (172, 211): "Prophecy",
    (172, 250): "Evocation",
    (199, 31): "Elementalism",
    (199, 48): "Sorcery",
}

# Sect 164: found Nobles/Meals plus an optional sword.
spec(164, noble_gain(10) + pickup_meals(2)
     + split_take("Take the Sword.", pickup_special("OtherWeapon", "Sword"), "Leave the Sword."),
     {"nobles", "meal", "item"})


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
            new_lines = [ln for ln in lines if ln.strip() not in (todo_tag(t) for t in TAGS)]
            put_lines(data, sid, new_lines, suffix)
            counts["verdict"] += 1
            continue
        if sid not in SPECS:
            warn(sid, "mech TODOs %s with no spec" % present)
            continue
        anchor, block, tags = SPECS[sid]
        new_lines = []
        if sid == 101:
            inserted_before = inserted_after = False
            for ln in lines:
                if ln.strip() in (todo_tag(t) for t in TAGS):
                    continue
                if not inserted_before and "-> combat(" in strip_ink_comment(ln):
                    new_lines.extend(SPEC_101_BEFORE)
                    inserted_before = True
                if not inserted_after and ln.strip() == "-> sect130":
                    new_lines.extend(SPEC_101_AFTER)
                    inserted_after = True
                new_lines.append(ln)
            if not (inserted_before and inserted_after):
                warn(sid, "101 anchors not both found")
                continue
        elif anchor == "first_choice":
            inserted = False
            for ln in lines:
                if ln.strip() in (todo_tag(t) for t in TAGS):
                    continue
                if not inserted and parse_choice(ln):
                    new_lines.extend(block)
                    inserted = True
                new_lines.append(ln)
            if not inserted:
                warn(sid, "no choice anchor found")
                continue
        else:
            inserted = False
            for ln in lines:
                if not inserted and ln.strip() in (todo_tag(t) for t in TAGS):
                    new_lines.extend(block)
                    inserted = True
                    continue
                if ln.strip() in (todo_tag(t) for t in TAGS):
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


def pass_choice_bodies(data, sids):
    done = 0
    # Sect 22 / 91: the light-your-way choice (torch, else staff light).
    for sid, target in ((22, 334), (91, 141)):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None:
            continue
        if any("P2: torch else staff light" in ln for ln in lines):
            continue
        new_lines = []
        applied = False
        for ln in lines:
            p = parse_choice(ln)
            if p and p["target"] == target and not p["cond"] and not applied:
                new_lines += [
                    "+ [%s] **%s**" % (p["label"], p["label"]),
                    "    // P2: torch else staff light (enrich_p2)",
                    "    {(backpack_items ? Torch) and (backpack_items ? Tinderbox):",
                    "        **Torch lit.**",
                    "    - else:",
                    "        ~ spend_willpower(1)",
                    "        **Staff tip lit.** WILLPOWER spent: 1. WILLPOWER remaining: {gs_willpower}.**",
                    "    }",
                    "    -> sect%d" % target,
                ]
                applied = True
            else:
                new_lines.append(ln)
        if applied:
            put_lines(data, sid, new_lines, suffix)
            done += 1
        else:
            warn(sid, "light choice not found")
    # Sect 280: agreeing to sell the boat pays its price.
    sid = 280
    if sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is not None and not any("P2: boat sale price" in ln for ln in lines):
            new_lines = []
            applied = False
            for ln in lines:
                p = parse_choice(ln)
                if p and p["target"] == 16 and not p["cond"] and not applied:
                    new_lines += [
                        "+ [%s] **%s**" % (p["label"], p["label"]),
                        "    // P2: boat sale price (enrich_p2)",
                        "    ~ add_nobles(20)",
                        "    **Gained:** 20 Nobles. Nobles: {nobles}.",
                        "    -> sect16",
                    ]
                    applied = True
                else:
                    new_lines.append(ln)
            if applied:
                put_lines(data, sid, new_lines, suffix)
                done += 1
            else:
                warn(sid, "sell choice not found")
    return done


def pass_discipline_gates(data, sids):
    done = 0
    for sid in sids:
        keys = {t: d for (s, t), d in DISCIPLINE_GATES.items() if s == sid}
        if not keys:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None:
            continue
        new_lines = []
        applied = 0
        for ln in lines:
            p = parse_choice(ln)
            if p and p["target"] in keys and not p["cond"]:
                cond = "has_magic(%s)" % keys[p["target"]]
                new_lines.append(
                    "+ {%s} [%s] **%s** -> sect%d"
                    % (cond, p["label"], p["label"], p["target"])
                )
                applied += 1
            else:
                new_lines.append(ln)
        if applied:
            put_lines(data, sid, new_lines, suffix)
            done += applied
    return done


# --- Phase 5a: body-text stat effects and threshold/spend choices ---
# Decisions.log (g) handed the uncoded prose stat effects to Phase 5.
# BODY_EFFECTS codes unconditional entry effects (WILLPOWER spends via
# spend_willpower, ENDURANCE losses with a death check, capped
# restores, WILLPOWER gains, one halving) at the first top-level
# choice/divert of the knot. Amounts are data only (no book text).
# THRESHOLD_GATES/SPEND_CHOICES code the printed numeric choice
# conditions that draft left unconditional. Idempotent: the body
# pass keys on its marker line; the choice pass keys on the choice
# having no condition yet.
BODY_MARKER = "// P5: body stat effects (enrich_p2)"
CHOICE_MARKER = "// P5: choice WILLPOWER spend (enrich_p2)"

BODY_EFFECTS = {
    11: [("will_spend", 1)], 12: [("will_spend", 3)], 30: [("will_spend", 2)],
    31: [("will_spend", 1)], 38: [("will_gain", 2), ("end_gain", 4)],
    46: [("will_spend", 1)], 48: [("will_spend", 3)], 52: [("will_spend", 1)],
    53: [("will_spend", 1)], 57: [("will_spend", 1)], 58: [("will_gain", 3), ("end_gain", 6)],
    59: [("will_gain", 1), ("end_gain", 2)], 64: [("will_spend", 1)],
    70: [("will_spend", 2)], 76: [("will_spend", 1)], 78: [("will_gain", 1), ("end_gain", 2)],
    81: [("will_spend", 2)], 84: [("will_spend", 3)],
    85: [("will_gain", 1), ("end_gain", 1)], 87: [("will_spend", 2)],
    88: [("will_spend", 2), ("will_spend", 1)], 92: [("will_spend", 1)],
    94: [("will_spend", 1)], 101: [("will_spend", 2)], 102: [("will_spend", 2)],
    107: [("will_spend", 2)], 111: [("will_spend", 2)], 115: [("will_spend", 1)],
    116: [("will_spend", 1)], 123: [("will_spend", 1)], 124: [("will_spend", 2)],
    132: [("will_spend", 2)], 139: [("will_spend", 2)],
    143: [("will_spend", 1), ("end_lose", 1)],
    150: [("will_spend", 4), ("end_lose", 2)],
    158: [("will_spend", 1)], 162: [("will_spend", 2)],
    165: [("will_spend", 5), ("end_lose", 5)],
    168: [("end_lose", 1)], 179: [("will_spend", 1)], 181: [("will_spend", 1)],
    185: [("will_spend", 1)], 201: [("end_gain", 1), ("will_gain", 1)],
    202: [("will_spend", 1)], 204: [("will_spend", 2)], 229: [("will_spend", 2)],
    235: [("will_spend", 1)], 236: [("will_spend", 1)], 239: [("will_spend", 2)],
    248: [("will_spend", 1)], 254: [("will_spend", 2)], 257: [("will_spend", 1)],
    270: [("will_gain", 1), ("end_gain", 3)], 273: [("will_spend", 1)],
    278: [("will_spend", 1)], 279: [("will_spend", 1)], 285: [("will_spend", 2)],
    288: [("will_spend", 2)], 301: [("will_gain", 10)], 304: [("will_spend", 1)],
    305: [("will_spend", 2)], 311: [("end_lose", 1)], 313: [("will_spend", 1)],
    314: [("will_spend", 1)], 320: [("will_spend", 4), ("end_lose", 4)],
    323: [("will_spend", 1), ("end_halve", 0)], 345: [("will_spend", 1)],
    # Phase 5b residual prose scan (decisions.log (i)): clear-cut
    # unconditional entry effects the Phase 5a pass missed (cost /
    # lose amounts in entry prose; sects 5/66/96/298/329 already carry
    # a coded END loss from the spec pass, their WILLPOWER spend was
    # uncoded). Amounts are data only (no book text).
    5: [("will_spend", 2)], 56: [("will_spend", 2)],
    66: [("will_spend", 1)], 96: [("will_spend", 2)],
    117: [("will_spend", 1)], 120: [("will_spend", 1)],
    265: [("will_spend", 1)], 272: [("end_lose", 2)],
    298: [("will_spend", 2)], 329: [("will_spend", 1)],
}

# Phase 5b: clear-cut whole-combat Combat Skill modifiers that draft
# never tagged temp-mods (no TODO reached enrich_p1). Each sect has
# exactly one combat call; the pass mirrors enrich_p1's before/after
# temp_cs_mod lines and keys on its own marker.
CS_MOD_MARKER = "// P5b: temporary Combat Skill modifier for this combat (enrich_p2)"
CS_MODS = {
    120: (3, 0),
    231: (-2, 0),
}


THRESHOLD_GATES = {
    (226, 295): "(50 - (gs_willpower + gs_cs)) >= 15",
    (226, 320): "(50 - (gs_willpower + gs_cs)) <= 14",
    (242, 341): "(gs_end + gs_willpower) >= 20",
    (242, 316): "(gs_end + gs_willpower) <= 19",
    (281, 331): "gs_willpower >= 10",
    (281, 32): "gs_willpower < 10",
    (289, 150): "gs_willpower < 15",
    (289, 175): "gs_willpower >= 15",
    (294, 319): "gs_end < 10",
    (294, 344): "gs_end >= 10",
    (332, 96): "gs_willpower >= 2",
    (332, 9): "gs_willpower < 2",
    (150, 237): "gs_willpower <= 0",
    (150, 348): "has_talisman",
    (165, 177): "gs_willpower <= 0",
    (165, 192): "gs_willpower > 0",
    (314, 150): "gs_willpower < 2",
}

SPEND_CHOICES = {
    (116, 150): 2, (191, 323): 2, (191, 314): 3, (191, 288): 4,
    (314, 320): 2, (314, 226): 2, (323, 299): 2, (323, 226): 1,
}


def _effect_lines(ops, i=""):
    lines = []
    for kind, n in ops:
        if kind == "will_spend":
            lines += [
                i + "~ spend_willpower(%d)" % n,
                i + "**WILLPOWER spent:** %d. WILLPOWER remaining: {gs_willpower}.**" % n,
            ]
        elif kind == "will_gain":
            lines += [
                i + "~ gs_willpower = gs_willpower + %d" % n,
                i + "**WILLPOWER increased:** +%d. WILLPOWER: {gs_willpower}.**" % n,
            ]
        elif kind == "end_lose":
            lines += [
                i + "~ gs_end = gs_end - %d" % n,
                i + "~ check_death()",
                i + "**ENDURANCE lost:** %d. ENDURANCE: {gs_end}.**" % n,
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
                i + "**ENDURANCE restored:** +%d (capped). ENDURANCE: {gs_end}.**" % n,
            ]
        elif kind == "end_halve":
            lines += [
                i + "~ gs_end = gs_end - (gs_end / 2)",
                i + "~ check_death()",
                i + "**ENDURANCE halved.** ENDURANCE: {gs_end}.**",
                i + "{gs_dead:",
                i + "    -> game_over",
                i + "}",
            ]
        else:
            raise ValueError("unknown body effect %r" % (kind,))
    return lines


_TOP_DIVERT_RE = re.compile(r"^->\s*(sect\d+|combat\(|END\b|game_over)")


def _insert_index(lines):
    depth = 0
    for idx, ln in enumerate(lines):
        s = ln.strip()
        if depth == 0 and (parse_choice(ln) or _TOP_DIVERT_RE.match(s)):
            return idx
        if s == "}":
            depth = max(0, depth - 1)
        elif s == "{" or (s.startswith("{") and s.endswith(":")
                          and not s.startswith('{"\"\"}')):
            depth += 1
    return None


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

def pass_cs_mods(data, sids):
    """Phase 5b: whole-combat temp CS modifiers (CS_MODS). Mirrors
    enrich_p1 pass_temp_mods before/after lines around the single
    combat tunnel call; idempotent on CS_MOD_MARKER."""
    done = 0
    for sid, (mod, rounds) in sorted(CS_MODS.items()):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or any(CS_MOD_MARKER in ln for ln in lines):
            continue
        combat_idx = [
            i for i, ln in enumerate(lines)
            if "-> combat(" in ln and not ln.strip().startswith("//")
        ]
        if len(combat_idx) != 1:
            warn(sid, "cs-mod want exactly 1 combat call, got %d" % len(combat_idx))
            continue
        loud = "**Combat Skill modifier %+d: this combat only.**" % mod
        before = [
            CS_MOD_MARKER,
            "~ temp_cs_mod = %d" % mod,
            "~ temp_cs_mod_rounds = %d" % rounds,
            loud,
        ]
        after = [
            "// P5b: expire temporary Combat Skill modifier (enrich_p2)",
            "{temp_cs_mod != 0:",
            "    **Temporary Combat Skill modifier expired.**",
            "}",
            "~ temp_cs_mod = 0",
            "~ temp_cs_mod_rounds = 0",
        ]
        ci = combat_idx[0]
        new_lines = lines[:ci] + before + [lines[ci]] + after + lines[ci + 1:]
        put_lines(data, sid, new_lines, suffix)
        done += 1
    return done


def pass_choice_stats(data, sids):
    done = 0
    for sid in sids:
        gates = {t: c for (s, t), c in THRESHOLD_GATES.items() if s == sid}
        spends = {t: n for (s, t), n in SPEND_CHOICES.items() if s == sid}
        if not gates and not spends:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None:
            continue
        new_lines = []
        applied = 0
        for ln in lines:
            p = parse_choice(ln)
            if p and not p["cond"] and p["target"] in gates:
                new_lines.append(
                    "+ {%s} [%s] **%s** -> sect%d"
                    % (gates[p["target"]], p["label"], p["label"], p["target"])
                )
                applied += 1
            elif p and not p["cond"] and p["target"] in spends:
                n = spends[p["target"]]
                new_lines.append(
                    "+ {gs_willpower >= %d} [%s] **%s**"
                    % (n, p["label"], p["label"])
                )
                new_lines.append("    " + CHOICE_MARKER)
                new_lines += _effect_lines([("will_spend", n)], i="    ")
                new_lines.append("    -> sect%d" % p["target"])
                applied += 1
            else:
                new_lines.append(ln)
        if applied:
            put_lines(data, sid, new_lines, suffix)
            done += applied
    return done


def main():
    try:
        data = load_chunks(FULL, CHUNKS)
    except FileNotFoundError as exc:
        print("ERROR: missing chunk %s" % exc.filename, file=sys.stderr)
        return 1
    sids = sect_ids(data)
    counts = pass_main(data, sids)
    bodies = pass_choice_bodies(data, sids)
    disc = pass_discipline_gates(data, sids)
    body5 = pass_body_effects(data, sids)
    csmod5 = pass_cs_mods(data, sids)
    choice5 = pass_choice_stats(data, sids)
    save_chunks(FULL, data)
    print(
        "enrich_p2: meal=%d nobles=%d item=%d verdict=%d choice_bodies=%d discipline=%d body_effects=%d cs_mods=%d choice_stats=%d"
        % (counts["meal"], counts["nobles"], counts["item"], counts["verdict"], bodies, disc, body5, csmod5, choice5)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

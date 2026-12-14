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
    r"^(\s*\+)\s*(?:\{([^}]*)\}\s*)?\[([^\]]*)\]\s+\*\*(.+?)\*\*(?:<br>)?\s*->\s*sect(\d+)\s*$"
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
    # Review round 3: already-held guard (one-off items only; counted
    # items use dose_pickup_backpack/pickup_meals instead).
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
    # Review round 3: already-held guard; OtherWeapon pickups also
    # mirror gs_side_weapon for the engine -6/-8 penalty logic.
    lines = [
        i + "{special_items ? %s:" % item,
        i + "    **Already carried:** %s (Special Item)." % display,
        i + "- else:",
        i + "    ~ special_items += " + item,
    ]
    if item == "OtherWeapon":
        lines.append(i + "    ~ gs_side_weapon = 1")
    lines += [
        i + "    **Picked up:** %s (Special Item)." % display,
        i + "}",
    ]
    return lines


def pickup_pouch(item, display, i=""):
    return [
        i + "{herb_pouch_items ? %s:" % item,
        i + "    **Already carried:** %s (Herb Pouch). Pouch: {herb_pouch_count()}/8." % display,
        i + "- else:",
        i + "    {has_herb_pouch != 0 and herb_pouch_count() < 8:",
        i + "        ~ herb_pouch_items += " + item,
        i + "        **Picked up:** %s (Herb Pouch). Pouch: {herb_pouch_count()}/8." % display,
        i + "    - else:",
        i + "        **No Herb Pouch room: %s left behind.**" % display,
        i + "    }",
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


def noble_pay_gain(n, gain_lines, i="", prereq=None, blocked=None):
    # Mandatory payment gating a gain: gain lines run only in the
    # paid branch, so an unpaid player does not receive the item.
    # With prereq (review round 3), the capacity/prereq check runs
    # BEFORE payment (shop_split pattern), so a refused player keeps
    # their Nobles; blocked is the loud refusal text.
    if prereq:
        lines = [
            i + "{%s:" % prereq,
            i + "    ~ p2_paid_nobles = take_nobles(%d)" % n,
            i + "    {p2_paid_nobles:",
            i + "        **Paid:** %d Nobles. Nobles: {nobles}." % n,
        ]
        lines += ind(gain_lines, i + "        ")
        lines += [
            i + "    - else:",
            i + "        **Cannot pay:** %d Nobles. Nobles held: {nobles}." % n,
            i + "    }",
            i + "- else:",
            i + "    **Cannot buy:** %s" % (blocked or "no room."),
            i + "}",
        ]
        return lines
    lines = [
        i + "~ p2_paid_nobles = take_nobles(%d)" % n,
        i + "{p2_paid_nobles:",
        i + "    **Paid:** %d Nobles. Nobles: {nobles}." % n,
    ]
    lines += ind(gain_lines, i + "    ")
    lines += [
        i + "- else:",
        i + "    **Cannot pay:** %d Nobles. Nobles held: {nobles}." % n,
        i + "}",
    ]
    return lines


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
        i + "+ [%s] **%s**<br>" % (take_label, take_label),
    ]
    lines += ind(body)
    lines += [
        i + "+ [%s] **%s**<br>" % (leave_label, leave_label),
        i + "-",
    ]
    return lines


def shop_split(take_label, price, gain_lines, leave_label, i="", prereq=None, blocked=None, cond=None, back=None):
    # Pay at body indent, then gain lines nested in the paid branch.
    # prereq (optional Ink condition) is checked BEFORE payment, so a
    # full container (or a missing Herb Pouch) refuses loudly without
    # taking the player's Nobles.
    # Menu mode (sect 183 shop menu, decisions.log (s)): cond gates
    # choice visibility (hero-creation style: unaffordable, already
    # owned or no-room lines are hidden) and back diverts to the
    # shop page stitch after each purchase instead of the sequential
    # Leave choice + gather. The prereq/pay/gain body is unchanged
    # and still guards the purchase if cond ever lets it through.
    if cond:
        lines = [
            i + "+ {%s} [%s] **%s**<br>" % (cond, take_label, take_label),
        ]
    else:
        lines = [
            i + "+ [%s] **%s**<br>" % (take_label, take_label),
        ]
    if prereq:
        lines += [
            i + "    {%s:" % prereq,
            i + "        ~ p2_paid_nobles = take_nobles(%d)" % price,
            i + "        {p2_paid_nobles:",
        ]
        lines += ind(gain_lines, i + "            ")
        lines += [
            i + "        - else:",
            i + "            **Cannot pay:** %d Nobles. Nobles held: {nobles}." % price,
            i + "        }",
            i + "    - else:",
            i + "        **Cannot buy:** %s" % (blocked or "no room."),
            i + "    }",
        ]
    else:
        lines += [
            i + "    ~ p2_paid_nobles = take_nobles(%d)" % price,
            i + "    {p2_paid_nobles:",
        ]
        lines += ind(gain_lines, i + "        ")
        lines += [
            i + "    - else:",
            i + "        **Cannot pay:** %d Nobles. Nobles held: {nobles}." % price,
            i + "    }",
        ]
    if back:
        lines.append(i + "    -> " + back)
    else:
        lines += [
            i + "+ [%s] **%s**<br>" % (leave_label, leave_label),
            i + "-",
        ]
    return lines


def shop183_menu():
    # Sect 183 (Madam Tarlas' stall) as a two-page looping menu,
    # replacing the one-at-a-time sequential splits: all lines on a
    # page are visible at once with prices in the label (like hero
    # creation, decisions.log (s)). One page holds 4 items + page
    # flip + Leave = 6 visible choices, inside the 8-choice bound
    # (8 items + Leave on one page would be 9). Each Buy choice is
    # gated on affordability, room and not-already-owned (counted
    # lines Laumspur/Tarama gate on their shop stock counters,
    # reset on entry below); after a purchase the body diverts
    # back to the same page stitch, and the page prompt reprints
    # with the live Nobles total. The loop terminates because every
    # purchase spends Nobles and stock is finite. Leave diverts to
    # sect26, the knot's original fall-through exit.
    bp = "backpack_count() < 8"
    bp_blocked = "Backpack full (8/8)."
    prompt = ("Nobles held: {nobles}. Backpack: {backpack_count()}/8. "
              "Herb Pouch: {herb_pouch_count()}/8.")
    lines = [
        "// P2: sect183 shop menu, two pages (enrich_p2; decisions.log (s))",
        "~ shop_laumspur_bought = 0",
        "~ shop_tarama_bought = 0",
        "- (shop183_page1)",
        prompt,
    ]
    lines += shop_split(
        "Buy the Ezeran Crystals - 5 Nobles.", 5,
        pickup_pouch("EzeranCrystals", "Ezeran Crystals"), "",
        prereq="has_herb_pouch != 0 and herb_pouch_count() < 8",
        blocked="requires an Herb Pouch with room.",
        cond=("nobles >= 5 and not (herb_pouch_items ? EzeranCrystals) "
              "and has_herb_pouch != 0 and herb_pouch_count() < 8"),
        back="shop183_page1")
    lines += shop_split(
        "Buy the Pestle and Mortar - 5 Nobles.", 5,
        pickup_backpack("PestleAndMortar", "Pestle and Mortar"), "",
        prereq=bp, blocked=bp_blocked,
        cond=("nobles >= 5 and not (backpack_items ? PestleAndMortar) "
              "and backpack_count() < 8"),
        back="shop183_page1")
    lines += shop_split(
        "Buy the Naphtha - 2 Nobles.", 2,
        pickup_backpack("Naphtha", "Naphtha"), "",
        prereq=bp, blocked=bp_blocked,
        cond=("nobles >= 2 and not (backpack_items ? Naphtha) "
              "and backpack_count() < 8"),
        back="shop183_page1")
    lines += shop_split(
        "Buy a Laumspur Vial - 2 Nobles each.", 2,
        dose_pickup_backpack("Laumspur vial")
        + ["~ shop_laumspur_bought = shop_laumspur_bought + 1"], "",
        prereq=bp, blocked=bp_blocked,
        cond=("nobles >= 2 and shop_laumspur_bought < 2 "
              "and backpack_count() < 8"),
        back="shop183_page1")
    lines += [
        "+ [More items.] **More items.**<br>",
        "    -> shop183_page2",
        "+ [Leave the stall.] **Leave the stall.**<br>",
        "    -> sect26",
        "-",
        "- (shop183_page2)",
        prompt,
    ]
    lines += shop_split(
        "Buy the Graveweed Essence - 1 Noble.", 1,
        pickup_backpack("GraveweedEssence", "Graveweed Essence"), "",
        prereq=bp, blocked=bp_blocked,
        cond=("nobles >= 1 and not (backpack_items ? GraveweedEssence) "
              "and backpack_count() < 8"),
        back="shop183_page2")
    lines += shop_split(
        "Buy the Alether - 2 Nobles.", 2,
        pickup_backpack("Alether", "Alether"), "",
        prereq=bp, blocked=bp_blocked,
        cond=("nobles >= 2 and not (backpack_items ? Alether) "
              "and backpack_count() < 8"),
        back="shop183_page2")
    lines += shop_split(
        "Buy the Azawood Leaves - 5 Nobles.", 5,
        pickup_backpack("AzawoodLeaves", "Azawood Leaves"), "",
        prereq=bp, blocked=bp_blocked,
        cond=("nobles >= 5 and not (backpack_items ? AzawoodLeaves) "
              "and backpack_count() < 8"),
        back="shop183_page2")
    lines += shop_split(
        "Buy a Tarama Seed - 3 Nobles each.", 3,
        tarama_gain(1)
        + ["~ shop_tarama_bought = shop_tarama_bought + 1"], "",
        cond="nobles >= 3 and shop_tarama_bought < 3",
        back="shop183_page2")
    lines += [
        "+ [First items.] **First items.**<br>",
        "    -> shop183_page1",
        "+ [Leave the stall.] **Leave the stall.**<br>",
        "    -> sect26",
        "-",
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
    # Review round 2: the printed rule is permissive for Alchemists
    # ("may store it ... Swallowing it will regain 4 ENDURANCE"), so
    # an Alchemist chooses store-vs-swallow; a full pouch falls back
    # to the fresh swallow. Non-Alchemists see only the swallow
    # choice (printed mandate, unchanged). Stored doses count
    # against the pouch cap via pouch_laumspur_doses (rules.ink);
    # on-demand dose use stays out of the model (decisions.log (g)).
    return [
        i + "// P2: Laumspur pick/store/swallow (enrich_p2)",
        i + "+ {has_magic(Alchemy)} [Store the Laumspur in your Herb Pouch.] **Store the Laumspur in your Herb Pouch.**<br>",
        i + "    {herb_pouch_count() < 8:",
        i + "        ~ pouch_laumspur_doses = pouch_laumspur_doses + 1",
        i + "        **Stored:** Laumspur dose (Herb Pouch). Pouch doses: {pouch_laumspur_doses}. Pouch: {herb_pouch_count()}/8.",
        i + "    - else:",
        i + "        ~ gs_end = gs_end + 4",
        i + "        {gs_end > gs_end_max:",
        i + "            ~ gs_end = gs_end_max",
        i + "        }",
        i + "        **Herb Pouch full (8/8): Laumspur swallowed fresh instead:** +4 ENDURANCE (capped). ENDURANCE: {gs_end}.",
        i + "    }",
        i + "+ [Swallow the Laumspur fresh.] **Swallow the Laumspur fresh.**<br>",
        i + "    ~ gs_end = gs_end + 4",
        i + "    {gs_end > gs_end_max:",
        i + "        ~ gs_end = gs_end_max",
        i + "    }",
        i + "    **Laumspur swallowed fresh:** +4 ENDURANCE (capped). ENDURANCE: {gs_end}.",
        i + "-",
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
spec(16, noble_pay_gain(20, pickup_backpack("JadeStones", "20 Jade Stones"),
                        prereq="backpack_count() < 8",
                        blocked="Backpack full (8/8); no Nobles paid."), {"nobles", "item"})
spec(21, [], set())  # verdict: companion's own purchase, no player change
spec(217, noble_pay(5), {"nobles"})
spec(252, pickup_meals(5), {"meal", "item"})
spec(339, noble_pay(1), {"nobles"})

# Single conditional removals / confiscations / recoveries
spec(51, remove_item("backpack_items", "KazimStone", "Kazim Stone", "Lost")
     + ["~ gs_kazim_stone = 0"], {"item"})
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
# Sect 71: the kept Nobles are your seized pouch money (sect 133,
# stored in seized_nobles) plus the thief's own 10 (review round 3).
spec(71, split_take("Keep the Nobles.", [
         "~ add_nobles(seized_nobles + 10)",
         "**Gained:** {seized_nobles + 10} Nobles (your own {seized_nobles} back, plus 10 more). Nobles: {nobles}.",
         "~ seized_nobles = 0",
     ], "Leave the Nobles.")
     + split_take("Take the Dagger.", pickup_special("OtherWeapon", "Dagger"), "Leave the Dagger."), {"nobles", "item"})
spec(171, split_take("Keep the Nobles.", noble_gain(5), "Leave the Nobles.")
     + split_take("Take the Sword.", pickup_special("OtherWeapon", "Sword"), "Leave the Sword."), {"nobles", "item"})
spec(87, pickup_special("Amulet", "Amulet")
     + split_take("Take the Dagger.", pickup_special("OtherWeapon", "Dagger"), "Leave the Dagger."), {"item"})
spec(125, split_take("Keep the Keys.", pickup_special("GaolersKeys", "Gaoler's Keys"), "Leave the Keys."), {"item"})
spec(209, split_take("Keep the Pink Liquid.", pickup_backpack("PinkLiquid", "Pink Liquid"), "Leave the Pink Liquid.")
     + split_take("Keep the Medallion.", pickup_special("Medallion", "Medallion"), "Leave the Medallion."), {"item"})
spec(221, recover_block()
     + split_take("Take the Kazim Stone.", [
         "{gs_kazim_stone != 0:",
         "    {backpack_items ? KazimStone:",
         "        **Kazim Stone:** in your Backpack. Backpack: {backpack_count()}/8.",
         "    - else:",
         "        {backpack_count() < 8:",
         "            ~ backpack_items += KazimStone",
         "            **Kazim Stone placed:** in your Backpack. Backpack: {backpack_count()}/8.",
         "        - else:",
         "            **Backpack full (8/8): Kazim Stone left behind.**",
         "        }",
         "    }",
         "- else:",
         "    **No Kazim Stone:** you do not have it to place.",
         "}",
     ], "Leave the Kazim Stone."), {"item"})

# Sect 243: dagger keep split after the combat, gated on the win.
spec(243, split_take(
    "Keep the Gaoler's Dagger.",
    [
        "{combat_result == \"win\":",
        "    {special_items ? OtherWeapon:",
        "        **Already carried:** Dagger (Weapon).",
        "    - else:",
        "    ~ special_items += OtherWeapon",
        "    ~ gs_side_weapon = 1",
        "    **Picked up:** Dagger (Weapon).",
        "    }",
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

# Sect 183: shop stall as a two-page looping menu (shop183_menu,
# decisions.log (s)); supersedes the sequential per-unit splits.
# Printed stock/prices unchanged: Laumspur stock 2 at 2 each,
# Tarama Seeds stock 3 at 3 each, all other lines stock 1.
spec(183, shop183_menu(), {"nobles", "item"})

# Sect 101: pass the other weapon to Shan (+2 CS) before the combats,
# expire the modifier after them (special anchors in the driver).
SPEC_101_BEFORE = [
    "// P2: other weapon passed to Shan (enrich_p2)",
    "{special_items ? OtherWeapon:",
    "    ~ special_items -= OtherWeapon",
    "    ~ gs_side_weapon = 0",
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
# Review round 2: sect 172 -> 250 moved to THRESHOLD_GATES (it also
# requires evocation_attempted == 0, not just the Evocation magick).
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
        matches = 0
        applied = False
        for ln in lines:
            p = parse_choice(ln)
            if p and p["target"] == target and not p["cond"]:
                matches += 1
            if p and p["target"] == target and not p["cond"] and not applied:
                new_lines += [
                    # Review round 3: the light choice is only
                    # offerable with a usable Torch pair or at
                    # least 1 WILLPOWER to spend (printed rules bar
                    # choosing Staff magic without sufficient
                    # WILLPOWER); the darkness choice stays ungated.
                    "+ {%s} [%s] **%s**<br>" % (
                        "((backpack_items ? Torch) and (backpack_items ? Tinderbox)) or gs_willpower >= 1",
                        p["label"], p["label"]),
                    "    // P2: torch else staff light (enrich_p2)",
                    "    {(backpack_items ? Torch) and (backpack_items ? Tinderbox):",
                    "        ~ lit_torch = 1",
                    "        **Torch lit.**",
                    "    - else:",
                    "        ~ spend_willpower(1)",
                    "        **Staff tip lit.** WILLPOWER spent: 1. WILLPOWER remaining: {gs_willpower}.",
                    "    }",
                    "    -> sect%d" % target,
                ]
                applied = True
            else:
                new_lines.append(ln)
        if matches != 1:
            warn(sid, "light choice want exactly 1 match to sect%d, got %d" % (target, matches))
        elif applied:
            put_lines(data, sid, new_lines, suffix)
            done += 1
    # Sect 280: agreeing to sell the boat pays its price.
    sid = 280
    if sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is not None and not any("P2: boat sale price" in ln for ln in lines):
            new_lines = []
            matches = 0
            applied = False
            for ln in lines:
                p = parse_choice(ln)
                if p and p["target"] == 16 and not p["cond"]:
                    matches += 1
                if p and p["target"] == 16 and not p["cond"] and not applied:
                    new_lines += [
                        "+ [%s] **%s**<br>" % (p["label"], p["label"]),
                        "    // P2: boat sale price (enrich_p2)",
                        "    ~ add_nobles(20)",
                        "    **Gained:** 20 Nobles. Nobles: {nobles}.",
                        "    -> sect16",
                    ]
                    applied = True
                else:
                    new_lines.append(ln)
            if matches != 1:
                warn(sid, "sell choice want exactly 1 match to sect16, got %d" % matches)
            elif applied:
                put_lines(data, sid, new_lines, suffix)
                done += 1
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
                    "+ {%s} [%s] **%s**<br> -> sect%d"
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
    11: [("will_spend", 1)], 12: [("will_spend", 3)], 15: [("half_restore", 0)],
    30: [("will_spend", 2)],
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
    109: [("will_spend", 4)],
    116: [("will_spend", 1), ("will_spend", 1)], 123: [("will_spend", 1)], 124: [("will_spend", 2)],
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
    314: [("will_spend", 1), ("end_halve", 0)], 320: [("will_spend", 4), ("end_lose", 4)],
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
    # Review round 2 prose scan (decisions.log (l)): entry amounts
    # the earlier scans left uncoded. Sect 4 uses the whole remaining
    # WILLPOWER total before its terminal section (will_zero).
    4: [("will_zero", 0)], 114: [("will_spend", 2)],
    211: [("will_spend", 1)], 215: [("will_spend", 1)],
    268: [("end_lose", 1)],
    # Review round 3: sect 91 entry kill cost (its light-branch
    # spend masked the omission); sect 133 money-pouch seizure
    # (stored in seized_nobles for sect 71); sect 160 consumes the
    # given Laumspur dose (Herb Pouch first, else Backpack).
    91: [("will_spend", 1)], 133: [("seize_nobles", 0)],
    160: [("laumspur_give", 0)],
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
    # Printed routing: WILLPOWER above zero OR Talisman -> 348;
    # WILLPOWER zero-or-below AND no Talisman -> 237 (a true partition).
    (150, 237): "gs_willpower <= 0 and has_talisman == 0",
    (150, 348): "gs_willpower > 0 or has_talisman",
    (165, 177): "gs_willpower <= 0",
    (165, 192): "gs_willpower > 0",
    (314, 150): "gs_willpower < 2",
    # Review round 2 (decisions.log (l)). A None gate strips any
    # existing condition (authoritative-gate override in
    # pass_choice_stats): sect 211's ignore choice is ungated.
    (142, 286): "(special_items ? GaolersKeys)",
    (172, 250): "has_magic(Evocation) and evocation_attempted == 0",
    (211, 250): "has_magic(Evocation) and evocation_attempted == 0",
    (211, 172): None,
    (272, 322): 'combat_result == "win" and combat_rounds <= 3',
    (272, 315): 'combat_result == "win" and combat_rounds >= 4',
    (284, 207): "lit_torch != 0",
    (284, 310): 'combat_result == "win"',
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
                i + "**WILLPOWER spent:** %d. WILLPOWER remaining: {gs_willpower}." % n,
            ]
        elif kind == "will_gain":
            lines += [
                i + "~ gs_willpower = gs_willpower + %d" % n,
                i + "**WILLPOWER increased:** +%d. WILLPOWER: {gs_willpower}." % n,
            ]
        elif kind == "will_zero":
            lines += [
                i + "~ gs_willpower = 0",
                i + "**WILLPOWER spent:** all remaining. WILLPOWER remaining: {gs_willpower}.",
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
        elif kind == "end_halve":
            lines += [
                i + "~ gs_end = gs_end - (gs_end / 2)",
                i + "~ check_death()",
                i + "**ENDURANCE halved.** ENDURANCE: {gs_end}.",
                i + "{gs_dead:",
                i + "    -> game_over",
                i + "}",
            ]
        elif kind == "half_restore":
            # Sect 15 printed consensus (source note): add half the
            # CURRENT total to each score (x1.5), END capped at the
            # starting value, WILLPOWER uncapped; a non-positive
            # score gains nothing (no printed restore from <= 0).
            lines += [
                i + "{gs_end > 0:",
                i + "    ~ gs_end = gs_end + (gs_end / 2)",
                i + "    {gs_end > gs_end_max:",
                i + "        ~ gs_end = gs_end_max",
                i + "    }",
                i + "    **ENDURANCE restored:** half of current added (capped). ENDURANCE: {gs_end}.",
                i + "- else:",
                i + "    **ENDURANCE not restored:** no positive total to halve. ENDURANCE: {gs_end}.",
                i + "}",
                i + "{gs_willpower > 0:",
                i + "    ~ gs_willpower = gs_willpower + (gs_willpower / 2)",
                i + "    **WILLPOWER restored:** half of current added. WILLPOWER: {gs_willpower}.",
                i + "- else:",
                i + "    **WILLPOWER not restored:** no positive total to halve. WILLPOWER: {gs_willpower}.",
                i + "}",
            ]
        elif kind == "seize_nobles":
            lines += [
                i + "~ seized_nobles = nobles",
                i + "~ nobles = 0",
                i + "**Money pouch handed over:** {seized_nobles} Nobles taken. Nobles: {nobles}.",
            ]
        elif kind == "laumspur_give":
            lines += [
                i + "{pouch_laumspur_doses > 0:",
                i + "    ~ pouch_laumspur_doses = pouch_laumspur_doses - 1",
                i + "    **Laumspur given:** 1 dose from your Herb Pouch. Pouch doses: {pouch_laumspur_doses}.",
                i + "- else:",
                i + "    {laumspur_doses > 0:",
                i + "        ~ laumspur_doses = laumspur_doses - 1",
                i + "        **Laumspur given:** 1 dose from your Backpack. Backpack doses: {laumspur_doses}.",
                i + "    }",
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
        # "+" anchors multi-line choice heads (no -> sectN on the
        # head line, so parse_choice misses them; e.g. sect 114).
        if depth == 0 and (parse_choice(ln) or s.startswith("+")
                           or _TOP_DIVERT_RE.match(s)):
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
            if p and p["target"] in gates:
                # THRESHOLD_GATES are authoritative (review round 2):
                # replace a differing existing condition, and a None
                # gate strips the condition entirely. Already-correct
                # conditions are left untouched (idempotent re-runs).
                gate = gates[p["target"]]
                if gate is not None and p["cond"] != gate:
                    new_lines.append(
                        "+ {%s} [%s] **%s**<br> -> sect%d"
                        % (gate, p["label"], p["label"], p["target"])
                    )
                    applied += 1
                elif gate is None and p["cond"]:
                    new_lines.append(
                        "+ [%s] **%s**<br> -> sect%d"
                        % (p["label"], p["label"], p["target"])
                    )
                    applied += 1
                else:
                    new_lines.append(ln)
            elif p and not p["cond"] and p["target"] in spends:
                n = spends[p["target"]]
                new_lines.append(
                    "+ {gs_willpower >= %d} [%s] **%s**<br>"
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


# --- Ruling (a2): mandated-choice shortfall split (both payments) ---
# Sites are choices gated on has_magic only whose body spends a fixed
# WILLPOWER cost (the (a) plain-subtraction coding). Each site becomes
# three choices to the same target: affordable (gs_willpower >= cost,
# spend), shortfall-subtract (gs_willpower < cost, spend may go
# negative) and shortfall-END (gs_willpower < cost,
# pay_shortfall_with_end(cost) with loud lines; END clamped >= 1).
# Voluntary spends gated gs_willpower >= n (SPEND_CHOICES, NAV_SPENDS
# in enrich_p1) and unconditional BODY_EFFECTS entry spends are NOT
# choice sites and are unchanged (decisions.log (a2)).
SHORTFALL_MARKER = "// P5a2: shortfall split (enrich_p2)"
# sect -> (discipline, target, WILLPOWER cost); labels are derived
# from the draft choice label at runtime (no book text embedded).
# Correction (final review): no sites. Sect 114's 2 WILLPOWER is an
# unconditional entry spend (BODY_EFFECTS), not a Prophecy choice
# cost, so _insert_index must land it before the first choice head
# and pass_shortfall_split must not re-charge it as a choice-body
# spend/shortfall. Dict left empty (pass dormant) to keep the (a2)
# split machinery available without an active site.
SHORTFALL_SITES = {}

def pass_shortfall_split(data, sids):
    done = 0
    for sid, (disc, target, cost) in sorted(SHORTFALL_SITES.items()):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or any(SHORTFALL_MARKER in ln for ln in lines):
            continue
        start = None
        label = ""
        for i, ln in enumerate(lines):
            if ln.lstrip().startswith("+") and ("has_magic(%s)" % disc) in ln:
                m = re.search(r"\[([^\]]*)\]", ln)
                if m:
                    start = i
                    label = m.group(1).strip()
                    break
        if start is None:
            warn(sid, "shortfall choice not found")
            continue
        divert = None
        notes = []
        for j in range(start + 1, min(len(lines), start + 14)):
            ln = lines[j]
            if ("-> sect%d" % target) in ln:
                divert = j
                break
            stripped = ln.strip()
            if (stripped and not stripped.startswith("~")
                    and "spend_willpower" not in stripped
                    and "WILLPOWER spent" not in stripped
                    and not stripped.startswith("//")):
                notes.append("    " + stripped)
        if divert is None:
            warn(sid, "shortfall divert not found")
            continue
        spent = "**WILLPOWER spent:** %d. WILLPOWER remaining: {gs_willpower}." % cost
        # Keep the body-effects marker: the replaced span contained
        # it, and pass_body_effects keys idempotency on its presence.
        block = [BODY_MARKER, SHORTFALL_MARKER]
        block.append(
            "+ {has_magic(%s) and gs_willpower >= %d} [%s Spend %d WILLPOWER.] **%s Spend %d WILLPOWER.**<br>"
            % (disc, cost, label, cost, label, cost))
        block += notes
        block.append("    ~ spend_willpower(%d)" % cost)
        block.append("    " + spent)
        block.append("    -> sect%d" % target)
        block.append(
            "+ {has_magic(%s) and gs_willpower < %d} [%s Lose %d WILLPOWER.] **%s Lose %d WILLPOWER.**<br>"
            % (disc, cost, label, cost, label, cost))
        block += notes
        block.append("    ~ spend_willpower(%d)" % cost)
        block.append("    " + spent)
        block.append("    -> sect%d" % target)
        block.append(
            "+ {has_magic(%s) and gs_willpower < %d} [%s Pay shortfall with ENDURANCE.] **%s Pay shortfall with ENDURANCE.**<br>"
            % (disc, cost, label, label))
        block += notes
        block.append("    ~ temp shortfall = %d - gs_willpower" % cost)
        block.append("    ~ pay_shortfall_with_end(%d)" % cost)
        block.append(
            "    **Shortfall paid with ENDURANCE:** {shortfall} WILLPOWER lacking "
            "at 2 ENDURANCE per point (ENDURANCE minimum 1). "
            "ENDURANCE: {gs_end}. WILLPOWER: {gs_willpower}.")
        block.append("    -> sect%d" % target)
        put_lines(data, sid, lines[:start] + block + lines[divert + 1:], suffix)
        done += 1
    return done


EVOKE_MARKER = "// P2: Evocation attempted (enrich_p2)"


def pass_evocation_attempted(data, sids):
    # Entry to sect 250 is the Evocation attempt; set the flag there
    # so the sect 172/211 gates close after a 250 -> 305 refusal loop
    # (printed: may not choose Evocation a second time).
    done = 0
    sid = 250
    if sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is not None and not any(EVOKE_MARKER in ln for ln in lines):
            idx = _insert_index(lines)
            if idx is None:
                warn(sid, "evocation anchor not found")
            else:
                block = [
                    EVOKE_MARKER,
                    "~ evocation_attempted = 1",
                    "**Evocation attempted.**",
                ]
                put_lines(data, sid, lines[:idx] + block + lines[idx:], suffix)
                done += 1
    return done


TORCH_MARKER = "// P2: lit Torch divert (enrich_p2)"


def pass_torch284(data, sids):
    # Sect 284 printed routing: carrying a lit Torch turns to sect
    # 207 BEFORE the battle; otherwise the Mantiz combat is fought
    # and only a win turns to sect 310 (gated in THRESHOLD_GATES).
    done = 0
    sid = 284
    if sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is not None and not any(TORCH_MARKER in ln for ln in lines):
            idxs = [
                i for i, ln in enumerate(lines)
                if "-> combat(" in ln and not ln.strip().startswith("//")
            ]
            if len(idxs) != 1:
                warn(sid, "torch284 combat anchor count %d" % len(idxs))
            else:
                block = [
                    TORCH_MARKER,
                    "{lit_torch != 0:",
                    "    **Lit Torch carried: turn aside from the battle.**",
                    "    -> sect207",
                    "}",
                ]
                put_lines(
                    data, sid,
                    lines[:idxs[0]] + block + lines[idxs[0]:],
                    suffix,
                )
                done += 1
    return done


# --- Review round 3: round-limited combats, sect 98 lit Torch,
# sect 25 Kazim Stone grab, sect 350 pagination ---

ROUND_LIMIT_MARKER = "// P2: round limit (enrich_p2)"
ROUND_LIMITS = {120: 3, 149: 4, 281: 1}


def _combat_line_idxs(lines):
    return [i for i, ln in enumerate(lines)
            if "-> combat(" in ln and not ln.strip().startswith("//")]


def pass_round_limits(data, sids):
    """Printed round-limit combat exits (review round 3): sects
    120/149 end when still alive after N rounds; sect 281 fights
    only one round; sect 101 ends when still alive after five
    cumulative rounds across its nine-foe chain. The engine
    returns combat_result "survived" at the limit (dead takes
    precedence); sects 120/149/281 already route survived falls
    through to their printed destinations, sect 101 diverts to
    sect 130 here. Keyed on ROUND_LIMIT_MARKER (idempotent)."""
    done = 0
    for sid, limit in sorted(ROUND_LIMITS.items()):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or any(ROUND_LIMIT_MARKER in ln for ln in lines):
            continue
        idxs = _combat_line_idxs(lines)
        if len(idxs) != 1:
            warn(sid, "round-limit want exactly 1 combat call, got %d" % len(idxs))
            continue
        ci = idxs[0]
        new_lines = (lines[:ci]
                     + [ROUND_LIMIT_MARKER,
                        "~ combat_round_limit = %d" % limit,
                        lines[ci],
                        "~ combat_round_limit = 0"]
                     + lines[ci + 1:])
        put_lines(data, sid, new_lines, suffix)
        done += 1
    sid = 101
    if sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is not None and not any(ROUND_LIMIT_MARKER in ln for ln in lines):
            idxs = _combat_line_idxs(lines)
            if len(idxs) != 9:
                warn(sid, "sect101 want 9 combat calls, got %d" % len(idxs))
            else:
                new_lines = []
                for idx, ln in enumerate(lines):
                    if idx in idxs:
                        if idx == idxs[0]:
                            new_lines += [ROUND_LIMIT_MARKER, "~ najin_rounds = 0"]
                        new_lines.append("~ combat_round_limit = 5 - najin_rounds")
                        new_lines.append(ln)
                        new_lines += [
                            "~ najin_rounds = najin_rounds + combat_rounds",
                            "{combat_result == \"survived\":",
                            "    ~ temp_cs_mod = 0",
                            "    ~ temp_cs_mod_rounds = 0",
                            "    ~ combat_round_limit = 0",
                            "    -> sect130",
                            "}",
                        ]
                    else:
                        new_lines.append(ln)
                put_lines(data, sid, new_lines, suffix)
                done += 1
    return done


COMBAT_DRAIN_MARKER = "// P2: combat drain (enrich_p2)"


def pass_combat_drain(data, sids):
    """Sect 149 Kleasa printed per-round drain (decisions.log (p),
    closing the (i) residual): every combat round subtracts 1
    WILLPOWER and 2 ENDURANCE, or 1 ENDURANCE with a Sorcery shield
    erected. Engine applies/clears gs_combat_drain_* flags
    (toolkit.ink); keyed on COMBAT_DRAIN_MARKER (idempotent)."""
    done = 0
    sid = 149
    if sid in sids:
        lines, suffix = get_lines(data, sid)
        if lines is not None and not any(COMBAT_DRAIN_MARKER in ln for ln in lines):
            idxs = _combat_line_idxs(lines)
            if len(idxs) != 1:
                warn(sid, "combat-drain want exactly 1 combat call, got %d" % len(idxs))
            else:
                ci = idxs[0]
                new_lines = (lines[:ci]
                             + [COMBAT_DRAIN_MARKER,
                                "~ gs_combat_drain_will = 1",
                                "{has_magic(Sorcery):",
                                "    ~ gs_combat_drain_end = 1",
                                "- else:",
                                "    ~ gs_combat_drain_end = 2",
                                "}",
                                lines[ci]]
                             + lines[ci + 1:])
                put_lines(data, sid, new_lines, suffix)
                done += 1
    return done


def _rewrite_divert_choice(lines, target, body_lines, marker, sid=None):
    matches = 0
    for ln in lines:
        p = parse_choice(ln)
        if p and p["target"] == target:
            matches += 1
    if matches != 1:
        if sid is not None:
            warn(sid, "round3 choice target %d want exactly 1 match, got %d" % (target, matches))
        return lines, False
    new_lines = []
    applied = False
    for ln in lines:
        p = parse_choice(ln)
        if p and p["target"] == target and not applied:
            head = "+ "
            if p["cond"]:
                head += "{%s} " % p["cond"]
            head += "[%s] **%s**<br>" % (p["label"], p["label"])
            new_lines.append(head)
            new_lines.append("    " + marker)
            new_lines += [("    " + b) if b else b for b in body_lines]
            new_lines.append("    -> sect%d" % target)
            applied = True
        else:
            new_lines.append(ln)
    if not applied:
        return lines, False
    return new_lines, True


def pass_round3_choice_bodies(data, sids):
    """Sect 98 Torch choice sets lit_torch (the underground route
    98->108->135->197->213->284 never passes sects 22/91 where
    lit_torch is set); sect 25 take choice actually picks up the
    Kazim Stone (capacity-checked, sets gs_kazim_stone). Both
    rewrite the plain divert choice into a choice with a body,
    keyed on their marker comments (review round 3)."""
    done = 0
    jobs = [
        (98, 108, ["~ lit_torch = 1", "**Torch lit.**"],
         "// P2: lit torch (enrich_p2)"),
        (25, 77, [
            "{backpack_items ? KazimStone:",
            "    **Already carried:** Kazim Stone. Backpack: {backpack_count()}/8.",
            "- else:",
            "    {backpack_count() < 8:",
            "        ~ backpack_items += KazimStone",
            "        ~ gs_kazim_stone = 1",
            "        **Picked up:** Kazim Stone. Backpack: {backpack_count()}/8.",
            "    - else:",
            "        **Backpack full (8/8): Kazim Stone left behind.**",
            "    }",
            "}",
        ], "// P2: Kazim Stone grab (enrich_p2)"),
    ]
    for sid, target, body, marker in jobs:
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or any(marker in ln for ln in lines):
            continue
        new_lines, applied = _rewrite_divert_choice(lines, target, body, marker, sid=sid)
        if applied:
            put_lines(data, sid, new_lines, suffix)
            done += 1
        # else: _rewrite_divert_choice already warned (count != 1).
    return done


def pass_sect350_pagination(data, sids):
    """Paginate the over-long final knot (sect 350, ~76 wrapped
    lines: the sole readability residual since review round (k))
    into ~1600-char pages separated by [Continue.] choices to
    separate page knots, reusing the draft tssf_pages grouping
    and the qa_full P10 split-marker page measure (review round
    3). Keyed on the P10 split marker (idempotent)."""
    sid = 350
    if sid not in sids:
        return 0
    lines, suffix = get_lines(data, sid)
    if lines is None or any("// P10: split long" in ln for ln in lines):
        return 0
    tail_idx = next((i for i, ln in enumerate(lines) if "Press BACK" in ln), None)
    if tail_idx is None:
        warn(sid, "sect350 pagination tail not found")
        return 0
    head = []
    j = 0
    # get_lines includes the === sect350 === header as line 0; keep
    # it (and any leading comment lines) at the head so the split
    # marker lands inside the knot, after the header (review
    # round 3 caught the marker leaking into the previous knot).
    if j < tail_idx and lines[j].strip().startswith("==="):
        head.append(lines[j])
        j += 1
    while j < tail_idx and lines[j].strip().startswith("//"):
        head.append(lines[j])
        j += 1
    pages = []
    cur = []
    cur_len = 0
    for ln in lines[j:tail_idx]:
        if cur and cur_len + len(ln) + 1 > 1600:
            pages.append(cur)
            cur = []
            cur_len = 0
        cur.append(ln)
        cur_len += len(ln) + 1
    if cur:
        pages.append(cur)
    if len(pages) < 2:
        return 0
    new_lines = head + ["// P10: split long (enrich_p2 sect 350 pagination)"]
    for pi, page in enumerate(pages):
        new_lines += page
        if pi < len(pages) - 1:
            # Separate page knots (the draft tssf_pages pattern):
            # sect-based QA parsers keep sect350 as one knot (page
            # turns are not sect edges) while full-ink parsers
            # (BFS/fuzz/harness) traverse the page knots directly.
            new_lines.append("+ [Continue.] **Continue.**<br> -> finalpage%d" % (pi + 2))
            new_lines.append("")
            new_lines.append("=== finalpage%d ===" % (pi + 2))
    new_lines += lines[tail_idx:]
    put_lines(data, sid, new_lines, suffix)
    return 1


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
    shortfall = pass_shortfall_split(data, sids)
    evoke = pass_evocation_attempted(data, sids)
    torch284 = pass_torch284(data, sids)
    limits = pass_round_limits(data, sids)
    drain = pass_combat_drain(data, sids)
    bodies3 = pass_round3_choice_bodies(data, sids)
    pag350 = pass_sect350_pagination(data, sids)
    save_chunks(FULL, data)
    print(
        "enrich_p2: meal=%d nobles=%d item=%d verdict=%d choice_bodies=%d discipline=%d body_effects=%d cs_mods=%d choice_stats=%d shortfall=%d evoke=%d torch284=%d limits=%d drain=%d bodies3=%d pag350=%d"
        % (counts["meal"], counts["nobles"], counts["item"], counts["verdict"], bodies, disc, body5, csmod5, choice5, shortfall, evoke, torch284, limits, drain, bodies3, pag350)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Phase 3b content enrichment for Book 2 (enrich_p2).

Original code only: codes the item / nobles / meal mechanics that
the draft flagged with TODO(mech-item), TODO(mech-nobles) and
TODO(mech-meal), gates leftover discipline-name and possession /
threshold choices, codes printed body stat effects (WILLPOWER
spends and gains, ENDURANCE losses and capped restores, footnote
costs), applies the mandated-shortfall choice splits of ruling
(a2) at the footnote-forced sites, handles the Karmo potion
carried-stock and first-combat deferral, and paginates the
over-long knots. Every TODO sect is coded or adjudicated
flavour/no-op (verdicts in decisions.log entry (j)).

Item state lives in book02/rules.ink LISTs; gate conditions
emitted by enrich_p1 test LIST membership in those same lists.

Idempotent: the main pass keys on the TODO lines (a second run
finds none and changes nothing); every other pass keys on its own
inserted marker or on the choice condition it establishes.
Re-runnable after draft --force + enrich_p1 regenerates the
chunks. Run from the repo root with no args, as
``python book02/tools/enrich_p2.py``.

No book text is embedded: transforms are data tables (section
numbers, item identifiers, amounts) plus short generic UI labels
derived at runtime from draft choice labels where a label is
needed. Optional takes are fall-through take/leave choice splits
that keep the section's divert targets unchanged.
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


# Targeted fail-loud mismatches recorded by the counting passes
# below (choice gates, discipline 227, leaf branches, spend
# choices, round limits, labels, pagination). main() returns
# non-zero only when this list is non-empty; the pre-existing
# warn() sites elsewhere do not touch it.
FAILURES = []


def fail(sid, why):
    FAILURES.append((sid, why))
    warn(sid, why)


HEADER_RE = re.compile(r"^\s*\+\s*(?:\{([^}]*)\}\s*)?\[([^\]]*)\]")


def choices_to(lines, target):
    # Choice headers diverting to target, whether the divert is on
    # the header line itself or in its body within 8 lines (before
    # the next header): [(index, cond-or-None, label)]. Breaks on
    # the next header before testing its line, so consecutive
    # single-line choices never cross-match.
    found = []
    pat = re.compile(r"->\s*sect%d\b" % target)
    for i, ln in enumerate(lines):
        if not ln.lstrip().startswith("+"):
            continue
        m = HEADER_RE.match(ln)
        if not m:
            continue
        for j in range(i, min(len(lines), i + 8)):
            if j > i and lines[j].lstrip().startswith("+"):
                break
            if pat.search(lines[j]):
                found.append((i, m.group(1), m.group(2)))
                break
    return found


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
    lines = [
        i + "{special_items ? %s:" % item,
        i + "    **Already carried:** %s (Special Item)." % display,
        i + "- else:",
        i + "    ~ special_items += " + item,
    ]
    if item in ("OtherWeapon", "SilverKnife"):
        lines.append(i + "    ~ gs_side_weapon = 1")
    if item == "JewelledDagger":
        lines.append(i + "    ~ has_dagger = 1")
        lines.append(i + "    ~ gs_side_weapon = 1")
    lines += [
        i + "    **Picked up:** %s (Special Item)." % display,
        i + "}",
    ]
    return lines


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


def fill_meals(i=""):
    # Sect 173: take food up to the Backpack cap (no printed count).
    return [
        i + "// P2: fill Backpack with Meals (enrich_p2)",
        i + "~ gs_meal_room = 8 - backpack_count()",
        i + "{gs_meal_room > 0:",
        i + "    ~ meals = meals + gs_meal_room",
        i + "    **Meals taken:** {gs_meal_room} Meals (Backpack filled). Meals: {meals}. Backpack: {backpack_count()}/8.",
        i + "- else:",
        i + "    **Backpack full (8/8): no Meals taken.**",
        i + "}",
    ]


def eat_meals(n, i=""):
    lines = []
    for _ in range(n):
        lines += [
            i + "// P2: instructed Meal (enrich_p2)",
            i + "~ gs_ate_meal = meals > 0",
            i + "~ require_meal()",
            i + "{gs_ate_meal:",
            i + "    **Meal eaten.** Meals: {meals}.",
            i + "- else:",
            i + "    **No Meal held: lose 3 ENDURANCE. ENDURANCE: {gs_end}.**",
            i + "}",
            i + "{gs_dead:",
            i + "    -> game_over",
            i + "}",
        ]
    return lines



def remove_item(listvar, item, display, verb, i=""):
    return [
        i + "{%s ? %s:" % (listvar, item),
        i + "    ~ %s -= %s" % (listvar, item),
        i + "    **%s:** %s." % (verb, display),
        i + "}",
    ]


def leaf_pickup_block(i=""):
    return [
        i + "{has_herb_pouch != 0 and herb_pouch_count() < 8:",
        i + "    ~ herb_pouch_items += AzawoodLeaf",
        i + "    ~ azawood_leaves = azawood_leaves + 1",
        i + "    **Picked up:** Azawood leaf (Herb Pouch). Leaves: {azawood_leaves}. Pouch: {herb_pouch_count()}/8.",
        i + "- else:",
        i + "    **No Herb Pouch room: Azawood leaf left behind.**",
        i + "}",
    ]


def leaf_use_block(i=""):
    return [
        i + "// P2: use one Azawood leaf (enrich_p2)",
        i + "{azawood_leaves > 0:",
        i + "    ~ azawood_leaves = azawood_leaves - 1",
        i + "    {azawood_leaves == 0:",
        i + "        ~ herb_pouch_items -= AzawoodLeaf",
        i + "    }",
        i + "    **Azawood leaf used:** 1 leaf. Leaves: {azawood_leaves}.",
        i + "- else:",
        i + "    **No Azawood leaf held.**",
        i + "}",
    ]


def split_take(take_label, body, leave_label, i="", cond=None):
    take_head = i + "+ "
    if cond:
        take_head += "{%s} " % cond
    take_head += "[%s] **%s**<br>" % (take_label, take_label)
    lines = [take_head]
    lines += ind(body, i + "    ")
    lines += [
        i + "+ [%s] **%s**<br>" % (leave_label, leave_label),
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


def discard_backpack_block(i=""):
    return [
        i + "// P2: Backpack discarded (enrich_p2)",
        i + "~ backpack_items = ()",
        i + "~ laumspur_doses = 0",
        i + "~ meals = 0",
        i + "**Backpack discarded:** Backpack contents lost. Meals: {meals}. Backpack: {backpack_count()}/8.",
    ]


# --- Per-section specs: sid -> (anchor, lines, tagset) ---
# anchor "todo": insert at the first mech TODO line, then drop all
# mech TODOs in the knot. Verdict-only sects have an empty tagset
# entry via VERDICTS (sect 45 is special-cased before pass_main).

VERDICTS = {
    # Coded elsewhere in this pass (body effects, gates, thresholds,
    # entry spends) or adjudicated flavour / use-in-action: the
    # TODO is dropped with no entry state change here (reasons in
    # decisions.log (j)).
    1, 6, 49, 51, 95, 117, 125, 126, 140, 143, 144, 157, 164,
    174, 196, 198, 205, 238, 277, 282, 292, 305,
}

SPECS = {}


def spec(sid, lines, tags, anchor="todo"):
    SPECS[sid] = (anchor, lines, set(tags))


spec(2, pickup_meals(3), {"item", "meal"})
spec(12, pickup_meals(3), {"item", "meal"})
spec(37, split_take("Take the Silver Knife.", pickup_special("SilverKnife", "Silver Knife"), "Leave the Silver Knife."), {"item"})
spec(103, split_take("Keep the Shianti tome.", pickup_backpack("ShiantiTome", "Shianti tome"), "Leave the tome.")
          + split_take("Keep the Black Rod.", pickup_special("BlackRod", "Black Rod"), "Leave the Black Rod."), {"item"})
spec(120, leaf_use_block(), {"item"})
spec(133, split_take("Take the Meals.", pickup_meals(5), "Leave the Meals.")
          + split_take("Take the Short Sword and Sheath.", pickup_special("OtherWeapon", "Short Sword") + pickup_special("Sheath", "Sheath"), "Leave the Short Sword and Sheath.")
          + split_take("Take the Laumspur Potions.", dose_pickup_backpack("Laumspur potion") + dose_pickup_backpack("Laumspur potion"), "Leave the Laumspur Potions.")
          + split_take("Take the Rope.", pickup_backpack("Rope", "Rope"), "Leave the Rope."), {"item", "meal"})
spec(138, leaf_use_block(), {"item"})
spec(149, confiscate_block(), {"item"})
spec(150, eat_meals(1), {"meal"})
spec(173, fill_meals(), {"item", "meal"})
spec(191, remove_item("backpack_items", "Rope", "Rope (cut)", "Lost"), {"item"})
spec(200, recover_block(), {"item"})
spec(214, eat_meals(1), {"meal"})
spec(216, split_take("Break off three Azawood leaves.", leaf_pickup_block() + leaf_pickup_block() + leaf_pickup_block(), "Leave the leaves."), {"item"})
# Sect 233 (review round (n)): the five Nobles are pocketed by the
# NPC companion in the printed text; the player is offered only the
# Gold Tooth. No nobles gain is coded (signal allow-listed).
spec(233, split_take("Keep the Gold Tooth.", pickup_special("GoldTooth", "Gold Tooth"), "Leave the Gold Tooth."), {"nobles", "item"})
spec(247, pickup_special("ChaksuPipes", "Chaksu Pipes"), {"item"})
spec(266, split_take("Take the Mind Gem.", pickup_special("MindGem", "Mind Gem"), "Leave the Mind Gem."), {"item"})
spec(297, discard_backpack_block(), {"item"})
spec(299, leaf_use_block(), {"item"})
# Sect 220 (mech-nobles): assembled-nobles noun mention only.
SPECS[220] = ("todo", [], set())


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


# --- Sect 45: Karmo potion make (empty-vial conversion; the draft
# pick roll is removed here and rolled at taking time, before the
# first combat -- see pass_karmo_hook) ---

KARMO_MAKE_MARKER = "// P2: Karmo potion make (enrich_p2)"


def pass_karmo45(data, sids):
    done = 0
    sid = 45
    if sid not in sids:
        return 0
    lines, suffix = get_lines(data, sid)
    if lines is None or any(KARMO_MAKE_MARKER in ln for ln in lines):
        return 0
    todo_i = next((i for i, ln in enumerate(lines) if is_todo(ln)), None)
    roll_i = next(
        (i for i, ln in enumerate(lines) if "temp roll = roll_rnt()" in ln), None
    )
    if todo_i is None or roll_i is None or roll_i + 1 >= len(lines):
        warn(sid, "karmo45 anchors not found")
        return 0
    # Review round (p): already-carried guard -- re-entering sect 45
    # via the 194->2 loop with a potion kept and a spare vial must
    # not consume the vial for a second (LIST no-op) potion.
    body = [
        "{herb_pouch_items ? KarmoPotion:",
        "    **Karmo potion already carried:** no Vial is used.",
        "- else:",
        "    {empty_vials > 0:",
        "        ~ empty_vials = empty_vials - 1",
        "        {empty_vials == 0:",
        "            ~ herb_pouch_items -= EmptyVial",
        "        }",
        "        ~ herb_pouch_items += KarmoPotion",
        "        **Karmo potion made:** carried in your Herb Pouch. Pouch: {herb_pouch_count()}/8.",
        "    - else:",
        "        **No empty Vial: Karmo potion cannot be made.**",
        "    }",
        "}",
    ]
    # Gate on holding an empty Vial, in CHOICE_GATES condition
    # format; the Leave leg stays unconditional (no zero-choice
    # state). This fall-through split choice carries no ->sect on
    # its header, so it is emitted here rather than through
    # CHOICE_GATES/pass_choice_gates (which key on divert headers).
    block = [KARMO_MAKE_MARKER] + split_take(
        "Make the Karmo potion.", body, "Leave the Karmo bush.",
        cond="empty_vials > 0",
    )
    # Replace TODO..pick-loud segment (roll + loud lines) with the
    # split; the gather falls through to the original divert.
    new_lines = lines[:todo_i] + block + lines[roll_i + 2:]
    put_lines(data, sid, new_lines, suffix)
    return 1


# --- Entry blocks for non-TODO sects (meal gains 106/217; the
# sect 148 footnote Black Rod marking) ---

ENTRY_MARKER = "// P2: entry block (enrich_p2)"
ENTRY_BLOCKS = {
    106: pickup_meals(4),
    148: [ENTRY_MARKER] + pickup_special("BlackRod", "Black Rod"),
    217: pickup_meals(6),
}
for _sid in ENTRY_BLOCKS:
    if _sid != 148:
        ENTRY_BLOCKS[_sid] = [ENTRY_MARKER] + ENTRY_BLOCKS[_sid]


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
            s.startswith("{") and s.endswith(":") and not s.startswith('{""}')
        ):
            depth += 1
    return None


def pass_entry_blocks(data, sids):
    done = 0
    for sid, block in sorted(ENTRY_BLOCKS.items()):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or any(ENTRY_MARKER in ln for ln in lines):
            continue
        idx = _insert_index(lines)
        if idx is None:
            warn(sid, "entry-block anchor not found")
            continue
        put_lines(data, sid, lines[:idx] + block + lines[idx:], suffix)
        done += 1
    return done


# --- Choice-body pickup: sect 196 take the Gem (->131) ---

CHOICE_PICKUP_MARKER = "// P2: take Mind Gem (enrich_p2)"


def pass_choice_pickups(data, sids):
    done = 0
    sid, target = 196, 131
    if sid not in sids:
        return 0
    lines, suffix = get_lines(data, sid)
    if lines is None or any(CHOICE_PICKUP_MARKER in ln for ln in lines):
        return 0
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
            new_lines.append("    " + CHOICE_PICKUP_MARKER)
            new_lines += ind(pickup_special("MindGem", "Mind Gem"))
            new_lines.append("    -> sect%d" % target)
            applied = True
        else:
            new_lines.append(ln)
    if applied:
        put_lines(data, sid, new_lines, suffix)
        done += 1
    else:
        warn(sid, "gem take choice not found")
    return done


# --- Choice gates: discipline / possession / threshold (authoritative
# replacement; idempotent because a correct condition is untouched) ---

CHOICE_GATES = {
    # Discipline-name choices left ungated by the draft.
    (65, 165): "has_magic(Prophecy) and gs_willpower >= 4",
    (67, 79): "has_magic(Prophecy) and gs_willpower >= 4",
    (143, 122): "has_magic(Sorcery)",
    (170, 279): "has_magic(Sorcery) and gs_willpower >= 3",
    (183, 68): "has_magic(Sorcery) and gs_willpower >= 1",
    (199, 68): "has_magic(Sorcery) and gs_willpower >= 1",
    (223, 152): "has_magic(Sorcery)",
    (258, 263): "has_magic(Sorcery)",
    # Printed WILLPOWER floor on the Sorcery door route.
    (103, 279): "has_magic(Sorcery) and gs_willpower >= 3",
    # Possession conditions printed in the choice text.
    (59, 138): "has_magic(Alchemy) and azawood_leaves > 0",
    (113, 143): "has_magic(Sorcery) and (special_items ? MindGem)",
    (272, 143): "has_magic(Sorcery) and (special_items ? MindGem) and gs_willpower >= 2",
    (145, 120): "azawood_leaves > 0",
    (145, 162): "azawood_leaves == 0",
    (224, 96): "(special_items ? BlackRod)",
    (224, 170): "not (special_items ? BlackRod)",
    # Black Rod use choices (review round (n)): the choices presuppose
    # possession (the Rod is taken at sects 103/148); gating them
    # stops rodless players firing/throwing/giving a Rod never taken,
    # and stops sect 148's marking pickup granting the Rod to a
    # rodless arrival via sect 170. Player states reaching the
    # Kleasa hubs with neither Rod nor Sorcery have no printed exit
    # either (print-faithful dead end).
    (113, 229): "(special_items ? BlackRod)",
    (122, 229): "(special_items ? BlackRod)",
    (143, 229): "(special_items ? BlackRod)",
    (272, 229): "(special_items ? BlackRod)",
    (170, 148): "(special_items ? BlackRod)",
    (250, 101): "(special_items ? ChaksuPipes)",
    (287, 3): "(special_items ? ChaksuPipes)",
    # Numeric threshold partitions.
    (49, 280): "(gs_end + gs_willpower) <= 25",
    (49, 205): "(gs_end + gs_willpower) >= 26",
    (141, 280): "(gs_end + gs_willpower) <= 25",
    (141, 205): "(gs_end + gs_willpower) >= 26",
    (219, 48): "gs_willpower >= 15",
    (219, 189): "gs_willpower >= 12 and gs_willpower <= 14",
    (219, 114): "gs_willpower <= 11",
    (286, 48): "gs_willpower >= 12",
    (286, 189): "gs_willpower <= 11",
    # Review round (p): voluntary wish-form Power/Staff legs whose
    # stated cost lands at the target entry (BODY_EFFECTS totals).
    # Printed rule (gamerulz fn3): never choose a Power or the Staff
    # without sufficient WILLPOWER. Every site has an unconditional
    # fallback leg in the same gather, so flooring cannot hide every
    # choice. Mandated/no-choice spends, footnote shortfall splits
    # (91/207/287/206/262) and NOFLOOR partitions stand unchanged.
    (16, 35): "has_magic(Prophecy) and gs_willpower >= 1",
    (37, 64): "has_magic(Prophecy) and gs_willpower >= 1",
    (43, 201): "has_magic(Prophecy) and gs_willpower >= 1",
    (43, 117): "gs_willpower >= 2",
    (47, 139): "has_magic(Enchantment) and gs_willpower >= 4",
    (59, 137): "has_magic(Evocation) and gs_willpower >= 3",
    (68, 147): "has_magic(Prophecy) and gs_willpower >= 1",
    (68, 223): "gs_willpower >= 2",
    (68, 258): "gs_willpower >= 2",
    (69, 139): "has_magic(Enchantment) and gs_willpower >= 4",
    (73, 231): "has_magic(Prophecy) and gs_willpower >= 1",
    (76, 281): "has_magic(Prophecy) and gs_willpower >= 1",
    (95, 210): "has_magic(Elementalism) and gs_willpower >= 3",
    (103, 170): "has_magic(Psychomancy) and gs_willpower >= 1",
    (111, 256): "has_magic(Elementalism) and gs_willpower >= 2",
    (111, 269): "has_magic(Enchantment) and gs_willpower >= 2",
    (111, 295): "has_magic(Evocation) and gs_willpower >= 3",
    (111, 132): "gs_willpower >= 2",
    (125, 181): "has_magic(Sorcery) and gs_willpower >= 2",
    (125, 230): "has_magic(Elementalism) and gs_willpower >= 2",
    (135, 178): "has_magic(Enchantment) and gs_willpower >= 1",
    (140, 105): "gs_willpower >= 2",
    (144, 266): "has_magic(Sorcery) and gs_willpower >= 1",
    (144, 196): "gs_willpower >= 2",
    (168, 201): "has_magic(Prophecy) and gs_willpower >= 1",
    (168, 117): "gs_willpower >= 2",
    (175, 119): "has_magic(Prophecy) and gs_willpower >= 1",
    (187, 201): "has_magic(Prophecy) and gs_willpower >= 1",
    (187, 117): "gs_willpower >= 2",
    (203, 159): "gs_willpower >= 2",
    (215, 170): "has_magic(Psychomancy) and gs_willpower >= 1",
    (231, 241): "gs_willpower >= 2",
    (235, 105): "gs_willpower >= 2",
    (237, 170): "has_magic(Psychomancy) and gs_willpower >= 1",
    (238, 198): "has_magic(Psychomancy) and gs_willpower >= 3",
    (257, 278): "has_magic(Sorcery) and gs_willpower >= 2",
    (257, 188): "gs_willpower >= 2",
    (267, 64): "has_magic(Prophecy) and gs_willpower >= 1",
    (272, 122): "has_magic(Sorcery) and gs_willpower >= 2",
    (278, 160): "gs_willpower >= 2",
    (278, 192): "gs_willpower >= 4",
    (288, 170): "has_magic(Psychomancy) and gs_willpower >= 1",
}


def pass_choice_gates(data, sids):
    done = 0
    for (sid, target), cond in sorted(CHOICE_GATES.items()):
        if sid not in sids:
            fail(sid, "choice gate to sect%d not satisfied: sect missing" % target)
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None:
            fail(sid, "choice gate to sect%d not satisfied: knot missing" % target)
            continue
        new_lines = []
        applied = 0
        for ln in lines:
            p = parse_choice(ln)
            if p and p["target"] == target and p["cond"] != cond:
                new_lines.append(
                    "+ {%s} [%s] **%s**<br> -> sect%d"
                    % (cond, p["label"], p["label"], target)
                )
                applied += 1
            else:
                new_lines.append(ln)
        if applied:
            put_lines(data, sid, new_lines, suffix)
            done += applied
        # Applied-vs-expected: satisfied when every choice to the
        # target carries the gate condition after this pass --
        # newly applied, or already correct on re-run (including
        # multi-line body diverts such as the sect-67 trance).
        found = choices_to(new_lines, target)
        if not found or any(c != cond for _i, c, _l in found):
            fail(sid, "choice gate to sect%d (%s) not satisfied" % (target, cond))
    return done


def pass_discipline_227(data, sids):
    # Sect 227: the two Sorcery choices carry their spends in
    # multi-line bodies (coded by enrich_p1 without a floor). Gate
    # both headers on Sorcery; the MindGem choice is already gated.
    done = 0
    sid = 227
    if sid not in sids:
        fail(sid, "discipline gates not satisfied: sect missing")
        return 0
    lines, suffix = get_lines(data, sid)
    if lines is None:
        fail(sid, "discipline gates not satisfied: knot missing")
        return 0
    targets = {107, 24}
    new_lines = list(lines)
    for i, ln in enumerate(lines):
        if not ln.startswith("+ ") or ln.startswith("+ {"):
            continue
        tgt = None
        for j in range(i + 1, min(len(lines), i + 5)):
            m = re.search(r"->\s*sect(\d+)", lines[j])
            if m:
                tgt = int(m.group(1))
                break
            if lines[j].startswith("+"):
                break
        if tgt in targets:
            new_lines[i] = "+ {has_magic(Sorcery)} " + ln[2:]
            done += 1
    if done:
        put_lines(data, sid, new_lines, suffix)
    # Applied-vs-expected: both Sorcery legs gated after this pass.
    for target in sorted(targets):
        found = choices_to(new_lines, target)
        if not found or any(c != "has_magic(Sorcery)" for _i, c, _l in found):
            fail(sid, "discipline gate to sect%d not satisfied" % target)
    return done


def pass_leaf_branches(data, sids):
    # Sects 17/72: the Alchemy branch also requires an Azawood leaf
    # or bundle portion in the Herb Pouch (printed condition).
    done = 0
    for sid in (17, 72):
        if sid not in sids:
            fail(sid, "Alchemy leaf branch gate not satisfied: sect missing")
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None:
            fail(sid, "Alchemy leaf branch gate not satisfied: knot missing")
            continue
        new_lines = []
        applied = False
        for ln in lines:
            if ln.strip() == "{has_magic(Alchemy):" and not applied:
                new_lines.append("{has_magic(Alchemy) and azawood_leaves > 0:")
                applied = True
            else:
                new_lines.append(ln)
        if applied:
            put_lines(data, sid, new_lines, suffix)
            done += 1
        # Applied-vs-expected: transformed (or already transformed
        # on re-run) branch line present after this pass.
        if "{has_magic(Alchemy) and azawood_leaves > 0:" not in new_lines:
            fail(sid, "Alchemy leaf branch gate not satisfied")
    return done


# --- Phase 5a analogue: body stat effects ---

BODY_MARKER = "// P5: body stat effects (enrich_p2)"
CHOICE_SPEND_MARKER = "// P5: choice WILLPOWER spend (enrich_p2)"

BODY_EFFECTS = {
    4: [("end_lose", 2)], 7: [("will_spend", 2)], 29: [("will_spend", 1)],
    34: [("will_spend", 3)], 35: [("will_spend", 1)], 36: [("will_spend", 3)],
    42: [("will_spend_prepaid", 2)], 43: [("will_spend", 1)], 47: [("will_spend", 2)],
    51: [("will_spend", 2)], 55: [("will_spend", 1)], 58: [("will_spend", 2)],
    62: [("end_lose", 2)], 63: [("will_spend", 2)], 64: [("will_spend", 1)],
    66: [("will_spend", 1)], 68: [("will_spend", 1)],
    69: [("will_spend", 2)], 71: [("end_lose", 1)], 86: [("will_spend", 2)],
    96: [("will_spend", 1)], 105: [("will_spend", 2)], 112: [("will_spend", 1)],
    117: [("will_spend", 2)], 119: [("will_spend", 1)], 120: [("will_spend", 3)],
    122: [("will_spend", 2)], 132: [("will_spend", 2)], 133: [("end_gain", 1), ("will_gain", 1)],
    137: [("will_spend", 3)], 139: [("will_spend_prepaid", 4)], 143: [("will_spend", 2)],
    147: [("will_spend", 1)], 155: [("will_spend", 2)], 159: [("will_spend", 2)],
    160: [("will_spend", 2)], 162: [("will_spend", 3)], 163: [("will_spend", 1)],
    165: [("will_spend", 4), ("end_lose", 1)], 169: [("end_lose", 8)],
    170: [("will_spend", 1)], 174: [("will_spend", 1)], 178: [("will_spend", 1)],
    181: [("will_spend", 2)], 187: [("will_spend", 1)], 188: [("will_spend", 2)],
    189: [("end_lose", 4)], 192: [("will_spend", 4)], 196: [("will_spend", 2)],
    198: [("will_spend", 1), ("will_spend", 2)], 200: [("end_gain", 2), ("will_gain", 1)],
    201: [("will_spend", 1)], 203: [("will_spend_prepaid", 2)], 205: [("will_spend", 4)],
    210: [("will_spend", 3)], 223: [("will_spend", 2)], 226: [("will_spend", 4)],
    230: [("will_spend", 2)], 231: [("will_spend", 1)], 234: [("will_spend", 2)],
    241: [("will_spend", 2)], 249: [("end_gain", 1)], 256: [("will_spend", 2)],
    258: [("will_spend", 2)], 266: [("will_spend", 1)], 269: [("will_spend", 2)],
    274: [("will_spend", 2)], 278: [("will_spend", 2)], 281: [("will_spend", 1)],
    282: [("will_spend", 1)], 285: [("will_spend", 2)], 289: [("will_spend_prepaid", 2)],
    292: [("will_spend", 1)], 295: [("will_spend", 3)], 298: [("will_spend", 1)],
}


def _effect_lines(ops, i=""):
    lines = []
    for kind, n in ops:
        if kind == "will_spend":
            lines += [
                i + "~ spend_willpower(%d)" % n,
                i + "**WILLPOWER spent:** %d. WILLPOWER remaining: {gs_willpower}." % n,
            ]
        elif kind == "will_spend_prepaid":
            lines += [
                i + "{gs_sf_prepaid != 0:",
                i + "    ~ gs_sf_prepaid = 0",
                i + "    **WILLPOWER already paid.** WILLPOWER remaining: {gs_willpower}.",
                i + "- else:",
                i + "    ~ spend_willpower(%d)" % n,
                i + "    **WILLPOWER spent:** %d. WILLPOWER remaining: {gs_willpower}." % n,
                i + "}",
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
# Floor-gated (a fallback choice exists at the hub) and no-floor
# (no fallback choice exists, so a floor could hide every choice;
# the spend is coded plain and may go negative).

SPEND_CHOICES = {
    (41, 307): 1, (166, 307): 1,
    (112, 190): 1, (112, 253): 2,
    (279, 288): 2, (279, 237): 3, (279, 215): 4,
}
SPEND_CHOICES_NOFLOOR = {
    (29, 112): 2, (29, 136): 3, (29, 219): 4,
    (136, 286): 1, (136, 253): 2,
    (174, 14): 2, (174, 142): 3,
}


def _spend_choice_pass(data, sids, table, floored):
    done = 0
    for (sid, target), n in sorted(table.items()):
        if sid not in sids:
            fail(sid, "spend choice to sect%d not satisfied: sect missing" % target)
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None:
            fail(sid, "spend choice to sect%d not satisfied: knot missing" % target)
            continue
        new_lines = []
        applied = 0
        for i, ln in enumerate(lines):
            p = parse_choice(ln)
            nxt = lines[i + 1] if i + 1 < len(lines) else ""
            if (
                p and p["target"] == target and not p["cond"]
                and CHOICE_SPEND_MARKER not in nxt
            ):
                head = "+ "
                if floored:
                    head += "{gs_willpower >= %d} " % n
                head += "[%s] **%s**<br>" % (p["label"], p["label"])
                new_lines.append(head)
                new_lines.append("    " + CHOICE_SPEND_MARKER)
                new_lines += _effect_lines([("will_spend", n)], i="    ")
                new_lines.append("    -> sect%d" % target)
                applied += 1
            else:
                new_lines.append(ln)
        if applied:
            put_lines(data, sid, new_lines, suffix)
            done += applied
        # Applied-vs-expected: every choice to the target carries
        # the spend marker (and the floor, when floored) after this
        # pass -- newly applied, or already coded on re-run.
        found = choices_to(new_lines, target)
        ok = bool(found) and all(
            (not floored or c == "gs_willpower >= %d" % n)
            and idx + 1 < len(new_lines)
            and CHOICE_SPEND_MARKER in new_lines[idx + 1]
            for idx, c, _l in found
        )
        if not ok:
            fail(sid, "spend choice to sect%d (%d WILLPOWER) not satisfied" % (target, n))
    return done


def pass_spend_choices(data, sids):
    done = _spend_choice_pass(data, sids, SPEND_CHOICES, True)
    done += _spend_choice_pass(data, sids, SPEND_CHOICES_NOFLOOR, False)
    return done


# --- Ruling (a2): mandated-shortfall splits ---
# (a) Footnote-forced Power-choice hubs: sect 91 Enchantment
# (->139, cost 4 at the target entry), sect 287 Enchantment
# (->203, cost 2 at the target entry) and sect 207 Enchantment
# (->146, cost 2 charged uniformly at both sect-146 exits,
# sects 42/289; review round (n) resolved the sect 207 route the
# (j) audit left indeterminate). Each becomes three choices
# to the same target; the shortfall branches prepay via
# gs_sf_prepaid so the target entry effect (will_spend_prepaid)
# does not charge twice. The affordable branch leaves the flag
# clear and the target entry spends plainly.
# (b) Footnote-forced Staff uses at entry (sects 206/262, cost 1):
# the forced use becomes a three-way payment choice diverting to
# an internal gather, then the original flow continues.
# All other has_magic choices state a wish to use the Power and
# are voluntary (entry costs at targets stay plain; voluntary
# amounts stated in choice texts are coded by the spend passes).

SHORTFALL_MARKER = "// P2: shortfall split (enrich_p2)"
HUB_SHORTFALL_SITES = {
    91: ("Enchantment", 139, 4),
    207: ("Enchantment", 146, 2),
    287: ("Enchantment", 203, 2),
}
ENTRY_SHORTFALL_SITES = {206: 1, 262: 1}


def _shortfall_end_lines(cost, i="    "):
    return [
        i + "~ gs_sf_short = %d - gs_willpower" % cost,
        i + "~ gs_sf_end_loss = gs_sf_short * 2",
        i + "**Shortfall:** {gs_sf_short} WILLPOWER lacking: {gs_sf_end_loss} ENDURANCE due (2 per point).",
        i + "{gs_end - gs_sf_end_loss < 1:",
        i + "    **ENDURANCE minimum 1 applies.**",
        i + "}",
        i + "~ pay_shortfall_with_end(%d)" % cost,
    ]


def pass_hub_shortfall(data, sids):
    done = 0
    for sid, (disc, target, cost) in sorted(HUB_SHORTFALL_SITES.items()):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or any(SHORTFALL_MARKER in ln for ln in lines):
            continue
        idx = None
        label = ""
        for i, ln in enumerate(lines):
            p = parse_choice(ln)
            if p and p["target"] == target and p["cond"] == "has_magic(%s)" % disc:
                idx = i
                label = p["label"]
                break
        if idx is None:
            warn(sid, "shortfall hub choice not found")
            continue
        spent = "**WILLPOWER spent:** %d. WILLPOWER remaining: {gs_willpower}." % cost
        block = [SHORTFALL_MARKER]
        block.append(
            "+ {has_magic(%s) and gs_willpower >= %d} [%s] **%s**<br> -> sect%d"
            % (disc, cost, label, label, target)
        )
        block.append(
            "+ {has_magic(%s) and gs_willpower < %d} [%s Lose %d WILLPOWER.] **%s Lose %d WILLPOWER.**<br>"
            % (disc, cost, label, cost, label, cost)
        )
        block.append("    ~ spend_willpower(%d)" % cost)
        block.append("    ~ gs_sf_prepaid = 1")
        block.append("    " + spent)
        block.append("    -> sect%d" % target)
        block.append(
            "+ {has_magic(%s) and gs_willpower < %d} [%s Pay shortfall with ENDURANCE.] **%s Pay shortfall with ENDURANCE.**<br>"
            % (disc, cost, label, label)
        )
        block += _shortfall_end_lines(cost)
        block.append("    ~ gs_sf_prepaid = 1")
        block.append("    **ENDURANCE: {gs_end}. WILLPOWER: {gs_willpower}.**")
        block.append("    -> sect%d" % target)
        put_lines(data, sid, lines[:idx] + block + lines[idx + 1:], suffix)
        done += 1
    return done


def pass_entry_shortfall(data, sids):
    done = 0
    for sid, cost in sorted(ENTRY_SHORTFALL_SITES.items()):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or any(SHORTFALL_MARKER in ln for ln in lines):
            continue
        idx = _insert_index(lines)
        if idx is None:
            warn(sid, "entry shortfall anchor not found")
            continue
        gather = "pay%d_done" % sid
        spent = "**WILLPOWER spent:** %d. WILLPOWER remaining: {gs_willpower}." % cost
        block = [SHORTFALL_MARKER]
        block.append(
            "+ {gs_willpower >= %d} [Spend %d WILLPOWER.] **Spend %d WILLPOWER.**<br>"
            % (cost, cost, cost)
        )
        block.append("    ~ spend_willpower(%d)" % cost)
        block.append("    " + spent)
        block.append("    -> %s" % gather)
        block.append(
            "+ {gs_willpower < %d} [Lose %d WILLPOWER.] **Lose %d WILLPOWER.**<br>"
            % (cost, cost, cost)
        )
        block.append("    ~ spend_willpower(%d)" % cost)
        block.append("    " + spent)
        block.append("    -> %s" % gather)
        block.append(
            "+ {gs_willpower < %d} [Pay shortfall with ENDURANCE.] **Pay shortfall with ENDURANCE.**<br>"
            % cost
        )
        block += _shortfall_end_lines(cost)
        block.append("    **ENDURANCE: {gs_end}. WILLPOWER: {gs_willpower}.**")
        block.append("    -> %s" % gather)
        block.append("- (%s)" % gather)
        put_lines(data, sid, lines[:idx] + block + lines[idx:], suffix)
        done += 1
    return done


# --- Round-limited combats with printed fast-win / stop routes ---

ROUND_LIMIT_MARKER = "// P2: round limit (enrich_p2)"
# sect -> (limit, win target, stop target). Sect 134 (review round
# (n)): survive-3-rounds exit only; both targets are the printed
# continuation (an earlier kill also falls through to it).
ROUND_LIMITS = {
    20: (4, 97, 149),
    61: (5, 271, 149),
    134: (3, 153, 153),
    273: (3, 85, 182),
}
# Sects whose printed partition is win-in-limit -> win leg /
# lasts-more-than-limit -> stop leg: a kill exactly in the limit
# round takes the win leg (engine combat_win_at_limit; Book 1
# "still alive after N rounds" sects keep survived-first).
WIN_AT_LIMIT_SECTS = {20, 61, 273}


def pass_round_limits(data, sids):
    done = 0
    for sid, (limit, win_tgt, stop_tgt) in sorted(ROUND_LIMITS.items()):
        if sid not in sids:
            fail(sid, "round-limit gate not satisfied: sect missing")
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None:
            fail(sid, "round-limit gate not satisfied: knot missing")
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
            if p and p["target"] == win_tgt:
                cond = 'combat_result == "win" and combat_rounds <= %d' % limit
                if p["cond"] != cond:
                    new_lines.append(
                        "+ {%s} [%s] **%s**<br> -> sect%d"
                        % (cond, p["label"], p["label"], win_tgt)
                    )
                    applied += 1
                    continue
            # Elif, not a second if: when win_tgt == stop_tgt (the
            # sect-134 shape) a win-correct choice must not fall
            # through and be rewritten with the stop condition.
            elif p and p["target"] == stop_tgt:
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
        # Applied-vs-expected: limit marker present after this pass
        # (inserted now or already present on re-run), and any
        # win/stop choices carry their partition conditions. Sect
        # 134 has no win/stop choices (bare fall-through divert),
        # so the marker alone satisfies it.
        ok = any(ROUND_LIMIT_MARKER in x for x in new_lines)
        win_cond = 'combat_result == "win" and combat_rounds <= %d' % limit
        for _i, c, _l in choices_to(new_lines, win_tgt):
            if c != win_cond:
                ok = False
        if stop_tgt != win_tgt:
            for _i, c, _l in choices_to(new_lines, stop_tgt):
                if c != 'combat_result == "survived"':
                    ok = False
        if not ok:
            fail(sid, "round-limit gate not satisfied")
    return done


# --- Karmo potion: take/keep choice before the first combat after
# making, halve after a taken combat (footnote discretion: roll
# loss before halving). Review round (n): taking is the player's
# choice ("when taken before combat"); the Phase 3b forced take at
# the first combat is replaced by a take/keep choice pair gated on
# holding the potion, so the potion can be saved for a later fight. ---

KARMO_TAKE_MARKER = "// P2: Karmo potion taken before combat (enrich_p2)"
KARMO_END_MARKER = "// P2: Karmo potion after combat (enrich_p2)"
COMBAT_SECTS = [4, 10, 11, 20, 39, 61, 82, 83, 99, 116, 123, 134, 163, 176, 251, 254, 273, 301]


def pass_karmo_hook(data, sids):
    done = 0
    for sid in COMBAT_SECTS:
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or any(KARMO_TAKE_MARKER in ln for ln in lines):
            continue
        idxs = [
            i for i, ln in enumerate(lines)
            if "-> combat(" in ln and not ln.strip().startswith("//")
        ]
        if len(idxs) != 1:
            warn(sid, "karmo hook want exactly 1 combat call, got %d" % len(idxs))
            continue
        before = [
            KARMO_TAKE_MARKER,
            "+ {herb_pouch_items ? KarmoPotion} [Take the Karmo potion.] **Take the Karmo potion.**<br>",
            "    ~ herb_pouch_items -= KarmoPotion",
            "    ~ gs_karmo_roll = roll_rnt()",
            "    ~ gs_end = gs_end * 2",
            "    ~ gs_willpower = gs_willpower * 2",
            "    ~ gs_karmo_active = 1",
            "    **Karmo potion taken:** ENDURANCE and WILLPOWER doubled for this combat. Pick: {gs_karmo_roll}.",
            "+ {herb_pouch_items ? KarmoPotion} [Keep the Karmo potion.] **Keep the Karmo potion.**<br>",
            "-",
        ]
        after = [
            KARMO_END_MARKER,
            "{gs_karmo_active != 0:",
            "    ~ gs_karmo_active = 0",
            "    {gs_dead == 0:",
            "        ~ gs_end = gs_end - gs_karmo_roll",
            "        ~ gs_end = gs_end - (gs_end / 2)",
            "        ~ gs_willpower = gs_willpower - (gs_willpower / 2)",
            "        ~ check_death()",
            "        **Karmo potion ends:** side-effect loss and halving applied. ENDURANCE: {gs_end}. WILLPOWER: {gs_willpower}.",
            "        {gs_dead:",
            "            -> game_over",
            "        }",
            "    }",
            "}",
        ]
        ci = idxs[0]
        new_lines = lines[:ci] + before + [lines[ci]] + after + lines[ci + 1:]
        put_lines(data, sid, new_lines, suffix)
        done += 1
    return done


# --- Review round (n) passes -------------------------------------
# Sect 99 ignore-first-round, sect 254 avoid-before-combat, and
# sect 119 enter-building Combat Skill modifier. Each pass keys on
# its own inserted marker; a second run changes nothing.

IGNORE_FIRST_MARKER = "// P2: ignore first round (enrich_p2)"
IGNORE_FIRST_SECTS = [99]


def pass_ignore_first(data, sids):
    # Sect 99: printed surprise attack ignores ENDURANCE lost in
    # the first combat round (engine combat_ignore_first).
    done = 0
    for sid in IGNORE_FIRST_SECTS:
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or any(IGNORE_FIRST_MARKER in ln for ln in lines):
            continue
        idxs = [
            i for i, ln in enumerate(lines)
            if "-> combat(" in ln and not ln.strip().startswith("//")
        ]
        if len(idxs) != 1:
            warn(sid, "ignore-first want exactly 1 combat call, got %d" % len(idxs))
            continue
        ci = idxs[0]
        block = [IGNORE_FIRST_MARKER, "~ combat_ignore_first = 1"]
        new_lines = (
            lines[:ci] + block + [lines[ci], "~ combat_ignore_first = 0"] + lines[ci + 1:]
        )
        put_lines(data, sid, new_lines, suffix)
        done += 1
    return done


AVOID254_MARKER = "// P2: avoid before combat sect 254 (enrich_p2)"


def pass_avoid254(data, sids):
    # Sect 254 (review round (n)): the printed avoid exit is taken
    # INSTEAD of fighting. The draft coded both exits as post-combat
    # choices, so a player could fight (and pay) then take the avoid
    # exit, skipping the win destination. Restructure: the avoid
    # choice moves before the Karmo take block / combat tunnel, and
    # the post-combat choice is gated on a win.
    sid = 254
    if sid not in sids:
        return 0
    lines, suffix = get_lines(data, sid)
    if lines is None or any(AVOID254_MARKER in ln for ln in lines):
        return 0
    avoid_label = None
    new_lines = []
    for ln in lines:
        p = parse_choice(ln)
        if p and p["target"] == 92:
            avoid_label = p["label"]
            continue
        if p and p["target"] == 158:
            new_lines.append(
                '+ {combat_result == "win"} [%s] **%s**<br> -> sect158'
                % (p["label"], p["label"])
            )
            continue
        new_lines.append(ln)
    if avoid_label is None:
        warn(sid, "avoid254: avoid choice not found, restructure skipped")
        return 0
    pre_idx = None
    for i, ln in enumerate(new_lines):
        if KARMO_TAKE_MARKER in ln or (
            "-> combat(" in ln and not ln.strip().startswith("//")
        ):
            pre_idx = i
            break
    if pre_idx is None:
        warn(sid, "avoid254: combat anchor not found, restructure skipped")
        return 0
    # The fight leg is an explicit paired choice diverting to the
    # gather: a lone diverting avoid choice would make the gather
    # (and the whole fight) unreachable in Ink flow.
    block = [
        AVOID254_MARKER,
        "+ [%s] **%s**<br> -> sect92" % (avoid_label, avoid_label),
        "+ [Fight the Gatekeeper.] **Fight the Gatekeeper.**<br> -> fight_254",
        "- (fight_254)",
    ]
    new_lines = new_lines[:pre_idx] + block + new_lines[pre_idx:]
    put_lines(data, sid, new_lines, suffix)
    return 1


ENTER119_MARKER = "// P2: enter-building modifier (enrich_p2)"


def pass_enter119(data, sids):
    # Sect 119 (review round (n)): entering the building grants
    # +2 Combat Skill for the ensuing sect-39 fight (may-add applies
    # if taken, Book 1 may-add precedent). The modifier is set in
    # the sect-119 choice body and cleared after the sect-39 tunnel.
    done = 0
    if 119 in sids:
        lines, suffix = get_lines(data, 119)
        if lines is not None and not any(ENTER119_MARKER in ln for ln in lines):
            new_lines = []
            applied = 0
            for ln in lines:
                p = parse_choice(ln)
                if p and p["target"] == 39:
                    new_lines.append(ENTER119_MARKER)
                    new_lines.append("+ [%s] **%s**<br>" % (p["label"], p["label"]))
                    new_lines.append("    ~ temp_cs_mod = 2")
                    new_lines.append("    ~ temp_cs_mod_rounds = 0")
                    new_lines.append("    {\"\"}**Combat Skill modifier +2: this combat only.**")
                    new_lines.append("    -> sect39")
                    applied += 1
                    continue
                new_lines.append(ln)
            if applied:
                put_lines(data, 119, new_lines, suffix)
                done += 1
            else:
                warn(119, "enter119: choice to sect 39 not found")
    if 39 in sids:
        lines, suffix = get_lines(data, 39)
        if lines is not None and not any(ENTER119_MARKER in ln for ln in lines):
            idxs = [
                i for i, ln in enumerate(lines)
                if "-> combat(" in ln and not ln.strip().startswith("//")
            ]
            if len(idxs) != 1:
                warn(39, "enter119: want exactly 1 combat call, got %d" % len(idxs))
            else:
                ci = idxs[0]
                clear = [
                    ENTER119_MARKER,
                    "{temp_cs_mod != 0:",
                    '    {"\"}**Temporary Combat Skill modifier expired.**',
                    "}",
                    "~ temp_cs_mod = 0",
                    "~ temp_cs_mod_rounds = 0",
                ]
                new_lines = lines[: ci + 1] + clear + lines[ci + 1:]
                put_lines(data, 39, new_lines, suffix)
                done += 1
    return done


# --- Review round (o) passes -------------------------------------
# Sect 51 wish choice, sect 67 trance paid on use, sect 163
# evade-before-combat, Black Rod loss at sects 172/218. Each pass
# keys on its own inserted marker; a second run changes nothing.

WISH51_MARKER = "// P2 review (o): sect 51 wish choice (enrich_p2)"


def pass_wish51(data, sids):
    # Sect 51: the printed leg to sect 226 needs three conjuncts
    # (decide the Elemental will fail, have Sorcery, wish to create
    # the Shield); the draft auto-routed on Sorcery alone. Replace
    # the conditional block with an explicit choice pair so a
    # Sorcery holder may decline into the sect-56 leg. The Shield
    # choice is WILLPOWER-floored at the sect-226 entry cost (the
    # printed never-choose-without-sufficient-WILLPOWER rule; the
    # ungated decline leg guarantees a visible choice).
    sid = 51
    if sid not in sids:
        return 0
    lines, suffix = get_lines(data, sid)
    if lines is None or any(WISH51_MARKER in ln for ln in lines):
        return 0
    start = None
    for i, ln in enumerate(lines):
        if ln.strip() == "{has_magic(Sorcery):":
            start = i
            break
    if start is None:
        warn(sid, "wish51: Sorcery block not found, restructure skipped")
        return 0
    end = None
    has226 = has56 = False
    for j in range(start, min(len(lines), start + 8)):
        if "-> sect226" in lines[j]:
            has226 = True
        if "-> sect56" in lines[j]:
            has56 = True
        if lines[j].strip() == "}" and j > start:
            end = j
            break
    if end is None or not (has226 and has56):
        warn(sid, "wish51: block shape mismatch, restructure skipped")
        return 0
    block = [
        WISH51_MARKER,
        "+ {has_magic(Sorcery) and gs_willpower >= 4} [Create a Shield of Sorcery about yourself.] **Create a Shield of Sorcery about yourself.**<br> -> sect226",
        "+ [Do not create it.] **Do not create it.**<br> -> sect56",
    ]
    put_lines(data, sid, lines[:start] + block + lines[end + 1:], suffix)
    return 1


TRANCE67_MARKER = "// P2 review (o): sect 67 trance paid on use (enrich_p2)"


def pass_trance67(data, sids):
    # Sect 67: the 4-WILLPOWER trance cost is charged only when the
    # player wishes to use Prophecy (sect-79 leg). The former entry
    # spend (removed from BODY_EFFECTS) charged players taking the
    # Do-not leg to sect 89 for a trance never entered. Move the
    # spend into the sect-79 choice body, floored at 4 (the ungated
    # Do-not leg guarantees a visible choice).
    sid = 67
    if sid not in sids:
        return 0
    lines, suffix = get_lines(data, sid)
    if lines is None or any(TRANCE67_MARKER in ln for ln in lines):
        return 0
    new_lines = []
    applied = 0
    for ln in lines:
        p = parse_choice(ln)
        if p and p["target"] == 79:
            # Single-sourced from CHOICE_GATES[(67, 79)].
            new_lines.append(
                "+ {%s} [%s] **%s**<br>"
                % (CHOICE_GATES[(67, 79)], p["label"], p["label"])
            )
            new_lines.append("    " + TRANCE67_MARKER)
            new_lines += _effect_lines([("will_spend", 4)], i="    ")
            new_lines.append("    -> sect79")
            applied += 1
        else:
            new_lines.append(ln)
    if not applied:
        warn(sid, "trance67: choice to sect 79 not found")
        return 0
    put_lines(data, sid, new_lines, suffix)
    return 1


EVADE163_MARKER = "// P2 review (o): sect 163 evade before combat (enrich_p2)"
COMBAT163_RE = re.compile(
    r'-> combat\("Shadakine Warrior", 18, 25, \d+, \d+, 0\) ->'
)


def pass_evoke163(data, sids):
    # Sect 163: print allows evading the combat altogether before
    # it begins (the enemy has not yet attacked). The draft coded
    # evasion inside round 1 of the tunnel, charging a combat
    # round the text does not impose. Restructure like sect 254:
    # pre-combat Evade/Fight choices (Fight diverts to the
    # fight_163 gather so the fight stays reachable), the tunnel
    # evasion argument rewritten to 0, and the post-combat evaded
    # branch removed (a win falls through to sect 88).
    sid = 163
    if sid not in sids:
        return 0
    lines, suffix = get_lines(data, sid)
    if lines is None or any(EVADE163_MARKER in ln for ln in lines):
        return 0
    new_lines = []
    removed = False
    i = 0
    while i < len(lines):
        if lines[i].strip() == '- combat_result == "evaded":':
            removed = True
            i += 1
            if i < len(lines) and "-> sect30" in lines[i]:
                i += 1
            continue
        new_lines.append(lines[i])
        i += 1
    if not removed:
        warn(sid, "evade163: evaded branch not found, restructure skipped")
        return 0
    rewritten = False
    for idx, ln in enumerate(new_lines):
        if "-> combat(" in ln and not ln.strip().startswith("//"):
            new_lines[idx] = COMBAT163_RE.sub(
                '-> combat("Shadakine Warrior", 18, 25, 0, 0, 0) ->', ln
            )
            rewritten = new_lines[idx] != ln
    if not rewritten:
        warn(sid, "evade163: combat call not rewritten, restructure skipped")
        return 0
    pre_idx = None
    for i, ln in enumerate(new_lines):
        if KARMO_TAKE_MARKER in ln or (
            "-> combat(" in ln and not ln.strip().startswith("//")
        ):
            pre_idx = i
            break
    if pre_idx is None:
        warn(sid, "evade163: combat anchor not found, restructure skipped")
        return 0
    block = [
        EVADE163_MARKER,
        "+ [Evade the combat altogether.] **Evade the combat altogether.**<br> -> sect30",
        "+ [Fight the Shadakine Warrior.] **Fight the Shadakine Warrior.**<br> -> fight_163",
        "- (fight_163)",
    ]
    new_lines = new_lines[:pre_idx] + block + new_lines[pre_idx:]
    put_lines(data, sid, new_lines, suffix)
    return 1


ROD_LOSS_MARKER = "// P2 review (o): Black Rod lost (enrich_p2)"


def pass_rod_loss(data, sids):
    # Sects 172/218: the Kleasa takes the Black Rod (hurled and
    # picked up at sect 172; drawn from the player's grasp at
    # sect 218). Both sects divert to the terminal sect 310, so no
    # routing depended on the removal; code it so the carried
    # state stays truthful at the ending.
    done = 0
    for sid in (172, 218):
        if sid not in sids:
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None or any(ROD_LOSS_MARKER in ln for ln in lines):
            continue
        idxs = [
            i for i, ln in enumerate(lines) if ln.strip() == "-> sect310"
        ]
        if len(idxs) != 1:
            warn(
                sid,
                "rod-loss: want exactly 1 divert to sect 310, got %d"
                % len(idxs),
            )
            continue
        block = [
            ROD_LOSS_MARKER,
            "~ special_items -= BlackRod",
            "**Black Rod lost:** taken by the Kleasa.",
        ]
        i = idxs[0]
        put_lines(data, sid, lines[:i] + block + lines[i:], suffix)
        done += 1
    return done


# --- Long-knot pagination (draft-warning sects): split top-level
# prose into <=1200-char pages separated by [Continue.] choices
# to separate page knots, mirroring the Book 1 sect 350 pattern.
# Sect-based parsers keep one sect knot; page turns are not sect
# edges. Splits only between top-level prose lines at brace
# depth 0, never inside choices or conditional blocks.

LONG_SECTS = [1, 7, 34, 60, 66, 111, 125, 133, 140, 149, 150, 151, 211, 235, 247, 250, 257, 297, 298, 307]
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
            fail(sid, "pagination split not satisfied: sect missing")
            continue
        lines, suffix = get_lines(data, sid)
        if lines is None:
            fail(sid, "pagination split not satisfied: knot missing")
            continue
        if any(SPLIT_MARKER in ln for ln in lines):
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
            elif s.startswith("{") and s.endswith(":") and not s.startswith('{""}'):
                depth += 1
        if page_no > 1:
            put_lines(data, sid, new_lines, suffix)
            done += 1
        else:
            # Applied-vs-expected: every LONG_SECT splits (marker
            # inserted now, or already present on re-run above).
            fail(sid, "pagination split not satisfied: no split point found")
    return done


# --- Review round (p): truncated choice labels + sect 162 prose ---
# Sect 41's ->307 choice label is a cost-only fragment; sect 166
# prints the same choice in full (derived at runtime). Sect 278's
# ->192 label drops its bird-inclusion clause. Sect 162's footnote
# rationale sentence was dropped by the draft; restore it ahead of
# the coded spend.

LABEL41_OLD = "At the cost of 1 WILLPOWER point."
LABEL278_OLD = "At a still greater cost of WILLPOWER points."
LABEL278_NEW = "Also include the Ooslo bird behind your Shield."
LABEL_COMBAT_OLD = "Do not continue with the combat but."
LABEL_COMBAT_NEW = "Break off the combat immediately."
COMBAT_LABEL_SECTS = (20, 61, 273)
SECT162_MARKER = "// P2: sect162 footnote rationale (enrich_p2)"
SECT162_LINE = (
    "As you have used your Power of Evocation against the "
    "Deathgaunts, you must deduct 3 WILLPOWER points."
)


def _choice_label_before(lines, target):
    for i, ln in enumerate(lines):
        if not ln.lstrip().startswith("+"):
            continue
        for j in range(i, min(len(lines), i + 8)):
            if "-> sect%d" % target in lines[j]:
                m = re.search(r"\[([^\]]*)\]", ln)
                return m.group(1) if m else None
            if j > i and lines[j].lstrip().startswith("+"):
                break
    return None


def _relabel(lines, old, new):
    done = 0
    out = []
    for ln in lines:
        if ("[%s]" % old) in ln and ("**%s**" % old) in ln:
            ln = ln.replace("[%s]" % old, "[%s]" % new)
            ln = ln.replace("**%s**" % old, "**%s**" % new)
            done += 1
        out.append(ln)
    return out, done


def _label_to(lines, target):
    found = choices_to(lines, target)
    return found[0][2] if found else None


def pass_labels_p(data, sids):
    done = 0
    # Applied-vs-expected per site: restored label present after
    # this pass -- newly relabelled, or already restored on re-run.
    if 41 not in sids or 166 not in sids:
        fail(41, "label restoration to sect307 not satisfied: sect 41/166 missing")
    else:
        l166, _suf = get_lines(data, 166)
        full = _choice_label_before(l166, 307) if l166 else None
        lines, suffix = get_lines(data, 41)
        if not full or full == LABEL41_OLD or not lines:
            fail(41, "label restoration to sect307 not satisfied")
        else:
            if _label_to(lines, 307) != full:
                lines, n = _relabel(lines, LABEL41_OLD, full)
                if n:
                    put_lines(data, 41, lines, suffix)
                    done += n
            if _label_to(lines, 307) != full:
                fail(41, "label restoration to sect307 not satisfied")
    if 278 not in sids:
        fail(278, "label restoration to sect192 not satisfied: sect missing")
    else:
        lines, suffix = get_lines(data, 278)
        if not lines:
            fail(278, "label restoration to sect192 not satisfied: knot missing")
        else:
            lines, n = _relabel(lines, LABEL278_OLD, LABEL278_NEW)
            if n:
                put_lines(data, 278, lines, suffix)
                done += n
            if _label_to(lines, 192) != LABEL278_NEW:
                fail(278, "label restoration to sect192 not satisfied")
    # Dangling combat-exit labels (sects 20/61/273): the draft
    # label ends mid-sentence; complete it without a section
    # number. Targets are the round-limit stop legs.
    for sid in COMBAT_LABEL_SECTS:
        stop_tgt = ROUND_LIMITS[sid][2]
        if sid not in sids:
            fail(sid, "combat label restoration not satisfied: sect missing")
            continue
        lines, suffix = get_lines(data, sid)
        if not lines:
            fail(sid, "combat label restoration not satisfied: knot missing")
            continue
        lines, n = _relabel(lines, LABEL_COMBAT_OLD, LABEL_COMBAT_NEW)
        if n:
            put_lines(data, sid, lines, suffix)
            done += n
        if _label_to(lines, stop_tgt) != LABEL_COMBAT_NEW:
            fail(sid, "combat label restoration not satisfied")
    return done


def pass_sect162_p(data, sids):
    sid = 162
    if sid not in sids:
        return 0
    lines, suffix = get_lines(data, sid)
    if lines is None or any(SECT162_MARKER in ln for ln in lines):
        return 0
    idx = next(
        (i for i, ln in enumerate(lines) if BODY_MARKER in ln), None
    )
    if idx is None:
        warn(sid, "sect162 body marker not found")
        return 0
    new_lines = lines[:idx] + [SECT162_MARKER, SECT162_LINE] + lines[idx:]
    put_lines(data, sid, new_lines, suffix)
    return 1


def main():
    FAILURES.clear()
    try:
        data = load_chunks(FULL, CHUNKS)
    except FileNotFoundError as exc:
        print("ERROR: missing chunk %s" % exc.filename, file=sys.stderr)
        return 1
    sids = sect_ids(data)
    karmo45 = pass_karmo45(data, sids)
    counts = pass_main(data, sids)
    pickups = pass_choice_pickups(data, sids)
    gates = pass_choice_gates(data, sids)
    disc227 = pass_discipline_227(data, sids)
    branches = pass_leaf_branches(data, sids)
    body5 = pass_body_effects(data, sids)
    entry = pass_entry_blocks(data, sids)
    spends = pass_spend_choices(data, sids)
    hub_sf = pass_hub_shortfall(data, sids)
    entry_sf = pass_entry_shortfall(data, sids)
    limits = pass_round_limits(data, sids)
    karmo = pass_karmo_hook(data, sids)
    ignfirst = pass_ignore_first(data, sids)
    avoid254 = pass_avoid254(data, sids)
    enter119 = pass_enter119(data, sids)
    wish51 = pass_wish51(data, sids)
    trance67 = pass_trance67(data, sids)
    evade163 = pass_evoke163(data, sids)
    rodloss = pass_rod_loss(data, sids)
    labels_p = pass_labels_p(data, sids)
    sect162_p = pass_sect162_p(data, sids)
    pages = pass_pagination(data, sids)
    save_chunks(FULL, data)
    print(
        "enrich_p2: meal=%d nobles=%d item=%d verdict=%d karmo45=%d pickups=%d gates=%d disc227=%d branches=%d body_effects=%d entry=%d spends=%d hub_shortfall=%d entry_shortfall=%d limits=%d karmo_hook=%d ignore_first=%d avoid254=%d enter119=%d wish51=%d trance67=%d evade163=%d rodloss=%d labels_p=%d sect162_p=%d pages=%d"
        % (
            counts["meal"], counts["nobles"], counts["item"], counts["verdict"],
            karmo45, pickups, gates, disc227, branches, body5, entry, spends,
            hub_sf, entry_sf, limits, karmo, ignfirst, avoid254, enter119,
            wish51, trance67, evade163, rodloss, labels_p, sect162_p, pages,
        )
    )
    # Non-zero only on a targeted fail-loud mismatch recorded
    # above; a clean run (fresh or idempotent re-run) exits 0.
    if FAILURES:
        print(
            "enrich_p2: %d targeted mismatch(es) (see WARN lines above)"
            % len(FAILURES),
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

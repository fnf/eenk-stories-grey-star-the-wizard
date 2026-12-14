# QA config for Grey Star Book 3 (data only).
# Phase 3 (see decisions.log (i)): every expected_* fingerprint
# below was measured from the final Phase 3 chunks/compile graph
# (14 combat knots / 14 blocks, 14 RNT knots, 29 terminals,
# gated census 97 at (j); 105 after (k)). Structure mirrors book02/qa_config.py.
# "orphan_allow" is [190, 144] as measured in Phase 3: sect 160
# is reachable in the source graph (also inbound from sects 183
# and 201), so the Phase 1 chain-endpoint listing was stale and
# is removed; qa_unvisited requires the unreachable set to equal
# this list exactly. No links were invented for 190/144.
# "danger_choices"/"notice_texts" stay absent: following Books
# 1-2, the book has no (Danger!) choices and no notice lines,
# so those gates are no-ops here (confirmed Phase 3).
# Review round (j) pins below cover: veteran Staff/pouch fixes in
# rules.ink (rules_asserts), sect57/322 staffless-penalty offsets,
# sect49/99 Staff recovery + gs_staff_confiscated gating at
# 191/182, sect194 round limit, sect97 disregard-losses flag,
# sect118 unopened-door fallback, sect319 acid as Special Item,
# sect240 full-Backpack Tanith keys, backpack_lost gates at
# 16/30/58, sect133 wish-choice routing, and the added WILLPOWER
# floors (sect15 cheaper leg deliberately unfloored: no fallback).
# Review round (k) pins: guard-hub backpack_lost gates (Parchment/
# Glass Rod shows), sect312 acid removal + sect319 already-held
# guard, sect191 exempt-weapon mirror guard, creation numerics
# in rules_asserts.
# "nodigit_scan" stays off (no section_restore healing model in
# this series). Monte Carlo runs the Grey Star Staff branch
# (gs_combat_model), never the legacy sword/shield model.
QA = {
    "book": "03",
    # Sections unreachable from sect 1 in the source graph, kept
    # as-is (no links invented); excluded from orphan/BFS gates.
    # Measured Phase 3 (ingest graph): 190 has no inbound and 144
    # is inbound only from 190; sect 160 is reachable via 183/201
    # (Phase 1 listed it as the chain endpoint; corrected here).
    "orphan_allow": [190, 144],
    # Source-true 9-choice door hubs (five Keys, inscription,
    # strike the door, two Magick uses; verified against the
    # source sections in Phase 3). qa_full's >8 audit otherwise
    # fails on source shape alone; see decisions.log (i).
    "choice_many_allow": [56, 143],
    # Choice labels must not print section numbers (internal
    # addressing); same pattern as Books 1-2 (stat-threshold and
    # WILLPOWER-spend numbers in labels stay legal).
    "label_digit_re": r"(?i)\bsection\s+\d+\b|\bsect\.?\s*\d+\b|\b(?:turn|go|move|proceed|head)\s+to\s+\d+\b",
    # Grey Star combat calls are tunnels into combat(...)
    "combat_call_re": r"->\s*combat\w*\(",
    # Capped-combat evasion check: groups are (allow, evade, maximum).
    # No capped variant exists in the engine, so this is inert.
    "capped_re": r'combat_capped\(\s*"[^"]*"\s*,\s*\d+\s*,\s*\d+\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)',
    # Mechanic keywords (case-insensitive in qa_full): the Lesser
    # Magicks attested in the Book 3 census plus the core
    # stats/items of this series, including the gold signal token.
    # The meal and evocation tokens are omitted: the Phase 1
    # census found both in 0 sections (see decisions.log).
    "mech_kw_re": r"endurance|willpower|combat skill|nobles?|gold|sorcery|enchantment|elementalism|alchemy|prophecy|psychomancy|random number|\bstaff\b",
    # Ink code tokens that show a mechanic was actually coded; a knot
    # carrying one is not flagged as prose-only mechanics by qa_full.
    # Tokens cover the engine helpers and the Book 3 rules.ink
    # item/counter state (LISTs, dose/leaf counters, side-weapon
    # and staff-loss flags); Phase 3 may extend this list with any
    # scratch vars its enrich passes introduce.
    "mech_code_re": r"gs_cs|gs_end|gs_willpower|\bnobles\b|\bmeals\b|magicks|has_magic|roll_rnt\(|spend_willpower|pay_shortfall_with_end|require_meal|check_death|add_nobles|take_nobles|combat\(|has_dagger|has_herb_pouch|laumspur_doses|pouch_laumspur_doses|empty_vials|azawood_leaves|backpack_items|herb_pouch_items|special_items|backpack_count\(|herb_pouch_count\(|staff_lost|gs_side_weapon|backpack_lost|temp_cs_mod|combat_rounds|combat_round_limit|combat_result|elessin_pipes|emerald_medallions|copper_coins|senara_buds|senara_potions|gs_gyronome_blessed|gs_door_opened|gs_key_eagle|gs_key_wolf|gs_key_dragon|gs_key_spider|gs_weapon_confiscated|gs_staff_confiscated|gs_ignore_end_loss|EagleKey|WolfKey|DragonKey|SpiderKey|CrystalTowerKeys|PotionOfHealing|GlassRod|Gyronome",
    # Measured structural fingerprints (Phase 3, final chunks):
    # 14 combat knots / 14 combat blocks, 14 RNT knots. The RNT
    # set is the 14 source Random Number Table sections; no
    # combat sect carries a routing roll_rnt() in this book.
    "expected_combat_knots": 14,
    "expected_combat_blocks": 14,
    "expected_rnt_knots": 14,
    "expected_combat_list": [17, 57, 64, 87, 97, 108, 123, 137, 178, 188, 194, 243, 296, 322],
    "expected_rnt_list": [4, 6, 19, 22, 44, 78, 121, 172, 174, 217, 235, 246, 290, 310],
    # Measured terminal set, pinned exactly (29 sects; ingest
    # source graph and final chunks agree. The Phase 1 census
    # count of 30 in decisions.log (e) was a miscount, corrected
    # in (i); terminals are exempt from orphan/unreachable).
    "expected_terminals": [7, 28, 40, 53, 63, 71, 80, 81, 83, 104, 109, 126, 129, 164, 165, 168, 189, 203, 233, 269, 270, 271, 272, 286, 292, 308, 328, 349, 350],
    # Combat params fingerprint (enemy CS, enemy END, allow_evasion,
    # after_rounds, immune) per call; no tunnel offers evasion.
    # Sects 97/243 use pre-combat exit choices instead (pinned
    # below); sect 97's disregard-END-losses rule is coded via
    # gs_ignore_end_loss (review round (j), superseding (h)).
    "expected_combat_params": {"17": [[21, 28, 0, 0, 0]], "57": [[12, 25, 0, 0, 0]], "64": [[20, 24, 0, 0, 0]], "87": [[30, 30, 0, 0, 0]], "97": [[30, 45, 0, 0, 0]], "108": [[20, 25, 0, 0, 0]], "123": [[30, 30, 0, 0, 0]], "137": [[30, 25, 0, 0, 0]], "178": [[20, 20, 0, 0, 0]], "188": [[26, 30, 0, 0, 0]], "194": [[21, 25, 0, 0, 0]], "243": [[30, 35, 0, 0, 0]], "296": [[20, 26, 0, 0, 0]], "322": [[12, 25, 0, 0, 0]]},
    # CRT hash pins engine/crt.ink bytes. The Book 3 CRT PNG pair
    # is byte-identical to Books 1-2 (Phase 1 MD5 check, see
    # decisions.log), so the shared engine file is unchanged.
    "expected_crt_sha256": "5dda3f90dc3e91c5302ef5475af48f9932ec15a8a4af136b08db87a12c103d56",
    # Directed assertions (Phase 3; Book 2 pattern): pins for the
    # coded mechanics the BFS/fuzz UNKNOWN-traversable models
    # cannot regress-test -- acid preparation (319), door-revisit
    # pairs (118), round limits and win-at-limit routing, the
    # NOFLOOR hubs at 88/27 (ungated gather labels pinned),
    # MindGem gates (127/315/320), the WILLPOWER threshold
    # partition (219), blessed partition and Backpack recovery
    # (278, lost at 344), Senara buds/potions (177), footnote
    # costs (78/148), pre-combat exits (97/243), confiscation
    # and recovery (57/107/191/182), the unconditional rest gain
    # (324), every voluntary/printed WILLPOWER floor choice
    # (184 choice asserts at (l)), and the stat-total RNT shapes skipped
    # below. Sect 133's bird-combat bonus stays uncoded by
    # ruling (no engine hook; decisions.log (h)) and sect 97
    # disregard-losses flag is coded ((j) pins above).
    "knot_asserts": [
        [319, "herb_pouch_items -= EzeranCrystals"],
        [319, "herb_pouch_items -= Sulphur"],
        [319, "herb_pouch_items -= Saltpetre"],
        [319, "not (backpack_items ? Tinderbox)"],
        [319, "~ special_items += EzeranAcid"],
        [312, "~ special_items -= EzeranAcid"],
        [319, "not (special_items ? EzeranAcid)"],
        [191, "not ((special_items ? SilverKnife) or (special_items ? JewelledDagger))"],
        [194, "~ combat_round_limit = 2"],
        [97, "~ gs_ignore_end_loss = 1"],
        [58, "{backpack_lost == 0:"],
        [240, "carried by Tanith instead"],
        [133, "+ {has_magic(Elementalism)} [Use Elementalism.]"],
        [319, "empty_vials = empty_vials - 1"],
        [118, "gs_door_opened != 0"],
        [118, "(special_items ? EzeranAcid)"],
        [57, "~ combat_round_limit = 3"],
        [57, "~ combat_win_at_limit = 1"],
        [57, "~ temp_cs_mod = -1"],
        [57, "~ temp_cs_mod = -2"],
        [57, "{staff_lost != 0 and has_dagger != 0:"],
        [49, "~ staff_lost = 0"],
        [99, "~ staff_lost = 0"],
        [191, "~ gs_staff_confiscated = 1"],
        [182, "{gs_staff_confiscated != 0:"],
        [57, "~ staff_lost = 1"],
        [322, "~ combat_round_limit = 3"],
        [322, "~ combat_win_at_limit = 1"],
        [322, "~ temp_cs_mod = -1"],
        [322, "~ temp_cs_mod = -2"],
        [322, "{staff_lost != 0 and has_dagger != 0:"],
        # Sect322 staff_lost is conditional only (review (j)):
        # the absence of an unconditional assignment is pinned
        # by knot_asserts_absent below (review round (o)).
        [87, "~ combat_round_limit = 3"],
        [123, "~ combat_round_limit = 3"],
        [296, "~ combat_round_limit = 3"],
        [296, "~ combat_win_at_limit = 1"],
        [296, "~ gs_end = gs_end - 6"],
        [88, "Master the winds that surround you."],
        [88, "Summon your own powers of the air."],
        [27, "Desire the aid of the Fire Elemental."],
        [27, "Desire the aid of the Water Elemental."],
        [27, "Desire the aid of the Earth Elemental."],
        [219, "~ spend_willpower(1)"],
        [219, "gs_willpower > 10"],
        [219, "gs_willpower <= 10"],
        [278, "~ backpack_lost = 0"],
        [278, "gs_gyronome_blessed != 0"],
        [278, "gs_gyronome_blessed == 0"],
        [344, "~ backpack_lost = 1"],
        [344, "{backpack_lost == 0:"],
        [177, "herb_pouch_items += SenaraBud"],
        [177, "senara_buds = senara_buds + 1"],
        [177, "(backpack_items ? PestleAndMortar) and empty_vials > 0"],
        [177, "herb_pouch_items += SenaraPotion"],
        [177, "senara_potions = senara_potions + 1"],
        [78, "~ spend_willpower(1)"],
        [148, "~ spend_willpower(2)"],
        [97, "Cease attacking the door at any time."],
        [97, "-> combat(\"Tower Door\", 30, 45, 0, 0, 0)"],
        [243, "Stop fighting at any time."],
        [243, "-> combat(\"Jahksa\", 30, 35, 0, 0, 0)"],
        # Review round (o): sect243 dead choice dropped;
        # the real dead diverts to sect350 remain.
        [243, "-> sect350"],
        [191, "~ staff_lost = 1"],
        [191, "~ gs_side_weapon = 0"],
        [191, "~ gs_weapon_confiscated = 1"],
        [182, "~ staff_lost = 0"],
        [182, "~ gs_weapon_confiscated = 0"],
        [182, "~ gs_gyronome_blessed = 1"],
        [107, "~ staff_lost = 0"],
        [324, "~ gs_end = gs_end + 2"],
        [324, "~ gs_willpower = gs_willpower + 1"],
        [4, "~ temp total = gs_end + roll"],
        [4, "{total >= 20:"],
        [6, "~ temp total = gs_cs + roll"],
        [6, "{total >= 15:"],
        [22, "~ temp total = gs_end + roll"],
        [22, "{total >= 20:"],
        [44, "~ temp total = gs_end + roll"],
        [44, "{total >= 20:"],
        [78, "~ temp total = gs_willpower + roll"],
        [78, "{total >= 9:"],
        [290, "~ temp total = gs_willpower + roll"],
        [290, "{total >= 9:"],
        [174, "has_magic(Enchantment):"],
        [174, "~ temp total = gs_willpower + roll"],
        [174, "{total >= 20:"],
        [121, "{roll <= 5}"],
        [121, "{roll >= 6}"],
        [213, "~ spend_willpower(1)"],
        [345, "~ spend_willpower(1)"],
        [56, "-> sect97"],
        [143, "-> sect97"],
        # Review round (l): confiscated-gated Staff recovery
        # (49/99/107 -- a veteran who left the Staff at creation
        # must not regain it free), sect57/322 side-weapon gate
        # linkage, sect240 key flags in every branch, the
        # pickup_special side-weapon mirror, and the sect177
        # branch diverts (adjacent-line pins: the buds divert
        # must sit immediately before the Mix choice, the mix
        # divert immediately before the gather dash).
        [49, "{gs_staff_confiscated != 0:"],
        [99, "{gs_staff_confiscated != 0:"],
        [107, "{gs_staff_confiscated != 0:"],
        [322, "{staff_lost != 0 and has_dagger == 0 and gs_side_weapon != 0:"],
        [57, "{staff_lost != 0 and has_dagger == 0 and gs_side_weapon != 0:"],
        [322, "~ temp_cs_mod = 0"],
        [240, "~ gs_key_eagle = 1"],
        [240, "~ gs_key_wolf = 1"],
        [240, "~ gs_key_dragon = 1"],
        [240, "~ gs_key_spider = 1"],
        [116, "~ gs_side_weapon = 1"],
        [177, "-> sect293\n+ [Mix Senara potions.]"],
        [177, "-> sect293\n-"],
    ],
    "knot_asserts_ordered": [
        [97, "Cease attacking the door at any time.", "-> combat(\"Tower Door\""],
        [243, "Stop fighting at any time.", "-> combat(\"Jahksa\""],
        [213, "// P5: body stat effects (enrich_p2)", "+ {gs_willpower >= 1}"],
        [345, "// P5: body stat effects (enrich_p2)", "+ {gs_willpower >= 1}"],
        [78, "~ temp total = gs_willpower + roll", "~ spend_willpower(1)"],
        [278, "~ backpack_lost = 0", "+ {gs_gyronome_blessed != 0}"],
        [118, "(special_items ? EzeranAcid)", "(the door stays locked)"],
        # Review round (l): assignment-inside-gate linkage the
        # substring pins above cannot express.
        [49, "{gs_staff_confiscated != 0:", "~ staff_lost = 0"],
        [99, "{gs_staff_confiscated != 0:", "~ staff_lost = 0"],
        [107, "{gs_staff_confiscated != 0:", "~ staff_lost = 0"],
        [182, "{gs_staff_confiscated != 0:", "~ staff_lost = 0"],
        [191, "not ((special_items ? SilverKnife) or (special_items ? JewelledDagger))", "~ gs_side_weapon = 0"],
        [319, "not (special_items ? EzeranAcid)", "~ special_items += EzeranAcid"],
        [322, "{staff_lost != 0 and has_dagger != 0:", "~ temp_cs_mod = -1"],
        # Review round (o): sect240 already-carried branch
        # sets the key flags, mirroring the other branches.
        [240, "Already carried:** Keys to the Crystal Tower", "~ gs_key_eagle = 1"],
    ],
    # Absent knot asserts (review round (o)): sect322
    # carries only conditional staff_lost tests, never an
    # unconditional assignment (sect57 is the unconditional
    # staffless case).
    "knot_asserts_absent": [
        [322, "~ staff_lost = 1"],
    ],
    # Creation/veteran tunnel pins in rules.ink (review round (j);
    # qa_full rules_asserts support, default-off for Books 1-2).
    "rules_asserts": [
        "~ gs_staff_confiscated = 0",
        "~ gs_ignore_end_loss = 0",
        "~ has_herb_pouch = 1",
        # Review round (k): creation numerics were unpinned --
        # a stepper bound/tier/offset regression passed every
        # gate (BFS presets are fresh-only, MC parses offsets).
        "~ gs_cs = rnt_cs + 10",
        "~ gs_willpower = rnt_wil + 20",
        "~ gs_end = rnt_end + 20",
        "+ {gs_vet_cs < 19}",
        "+ {gs_vet_cs > 10}",
        "+ {gs_vet_end < 29}",
        "+ {gs_vet_end > 1}",
        "~ gs_vet_cs = 15",
        "~ gs_vet_end = 20",
        "~ gs_vet_tier = 25",
        "~ gs_vet_tier = 30",
        "~ gs_willpower = roll_rnt() + gs_vet_tier",
        "~ gs_end_max = gs_vet_end",
        "+ {gs_vet_meals < 8}",
        "~ gs_cs = gs_vet_cs",
        "~ gs_end = gs_vet_end",
        # Review round (l): veteran reroll offsets, the tier-20
        # default, gs_end_max on the fresh/reroll paths, the
        # meals stepper lower bound and its transfer assignment,
        # the fresh meals grant, and the loud Backpack-full line.
        "~ gs_vet_tier = 20",
        "~ gs_cs = rnt_vcs + 10",
        "~ gs_end = rnt_vend + 20",
        "~ gs_end_max = gs_end",
        "~ meals = gs_vet_meals",
        "+ {gs_vet_meals > 0}",
        "~ meals = 4",
        "Backpack full",
        # Review round (o): veteran toggles, counter
        # transfers, pouch-skip gates, and unique vet-
        # section += grants (BFS/fuzz/MC presets are
        # fresh-only, so these pins are the veteran
        # creation coverage; see decisions.log (o)).
        "~ has_dagger = 1",
        "~ gs_side_weapon = 1",
        "{ gs_vet_retain == 1:",
        "{gs_vet_alch_prior == 0: -> vet_summary}",
        "{gs_vet_sixth_alchemy == 1: -> vet_summary}",
        "~ laumspur_doses = gs_vet_laumspur",
        "~ empty_vials = gs_vet_vials",
        "~ azawood_leaves = gs_vet_azawood",
        "~ pouch_laumspur_doses = gs_vet_pouch_laumspur",
        "~ special_items += JewelledDagger",
        "~ special_items += OtherWeapon",
        "~ special_items += SilverKnife",
        "~ special_items += GaolersKeys",
        "~ special_items += Medallion",
        "~ special_items += SilverCharm",
        "~ special_items += Amulet",
        "~ special_items += BlackRod",
        "~ special_items += GoldTooth",
        "~ special_items += ChaksuPipes",
        "~ special_items += MindGem",
        "~ special_items += Sheath",
        "~ special_items += MagicTalisman",
        "~ special_items += EzeranAcid",
        "~ backpack_items += PinkLiquid",
        "~ backpack_items += Torch",
        "~ backpack_items += Tinderbox",
        "~ backpack_items += Rope",
        "~ backpack_items += JadeStones",
        "~ backpack_items += KazimStone",
        "~ backpack_items += PestleAndMortar",
        "~ backpack_items += Naphtha",
        "~ backpack_items += GraveweedEssence",
        "~ backpack_items += Alether",
        "~ backpack_items += RendalimElixir",
        "~ backpack_items += CalacenaMushrooms",
        "~ backpack_items += ShiantiTome",
        "~ backpack_items += LaumspurDose",
        "~ herb_pouch_items += EzeranCrystals",
        "~ herb_pouch_items += YabariOintment",
        "~ herb_pouch_items += KarmoPotion",
    ],
    "rules_asserts_ordered": [
        ["+ [Leave the Wizard's Staff.]", "~ staff_lost = 1"],
        ["- (vet_pouch_toggles)", "~ has_herb_pouch = 1"],
        ["Item: Ezeran Acid (in a Vial).", "~ special_items += EzeranAcid"],
        # Review round (l): Alchemy-as-sixth pouch grant follows
        # the sixth-Alchemy assignment inside the veteran block.
        ["~ gs_vet_sixth_alchemy = 1", "~ herb_pouch_items += Saltpetre"],
        # Review round (o): veteran take headers paired
        # with their Take-branch assignments (the Map/
        # Saltpetre/Sulphur needles are non-unique in
        # rules.ink, so the header-anchored ordered form
        # pins the veteran copies).
        ["Item: Wizard's Staff.", "~ staff_lost = 0"],
        ["Item: Map.", "~ special_items += Map"],
        ["Item: Saltpetre.", "~ herb_pouch_items += Saltpetre"],
        ["Item: Sulphur.", "~ herb_pouch_items += Sulphur"],
    ],
    "choice_asserts": [
        [8, 149, "has_magic(Prophecy) and gs_willpower >= 1"],
        [10, 161, "has_magic(Prophecy) and gs_willpower >= 1"],
        [10, 193, "has_magic(Psychomancy) and gs_willpower >= 1"],
        # (15->36) deliberately has NO floor assert: review round
        # (j) unfloored the cheaper leg (no ungated fallback in
        # the gather; flooring both legs was a zero-choice knot).
        [15, 3, "gs_willpower >= 2"],
        [16, 25, "has_magic(Sorcery) and gs_willpower >= 2"],
        [16, 49, "has_magic(Sorcery) and gs_willpower >= 3"],
        [23, 347, "has_magic(Prophecy) and gs_willpower >= 1"],
        [24, 148, "gs_willpower >= 2"],
        [32, 67, "gs_willpower >= 12"],
        [42, 149, "has_magic(Prophecy) and gs_willpower >= 1"],
        [49, 340, "gs_willpower >= 2"],
        [56, 161, "has_magic(Prophecy) and gs_willpower >= 1"],
        [56, 193, "has_magic(Psychomancy) and gs_willpower >= 1"],
        [66, 21, "gs_willpower >= 4"],
        [70, 347, "has_magic(Prophecy) and gs_willpower >= 1"],
        [75, 64, "gs_willpower >= 2"],
        [75, 78, "has_magic(Elementalism) and gs_willpower >= 1"],
        [85, 103, "has_magic(Enchantment) and gs_willpower >= 2"],
        [85, 220, "gs_willpower >= 4"],
        [86, 345, "has_magic(Prophecy) and gs_willpower >= 1"],
        [96, 138, "gs_willpower >= 1"],
        [96, 148, "gs_willpower >= 2"],
        [100, 347, "has_magic(Prophecy) and gs_willpower >= 1"],
        [113, 185, "has_magic(Sorcery) and gs_willpower >= 2"],
        [116, 147, "has_magic(Prophecy) and gs_willpower >= 1"],
        [116, 152, "has_magic(Psychomancy) and gs_willpower >= 1"],
        [118, 261, "gs_willpower >= 2"],
        [118, 173, "has_magic(Sorcery) and gs_willpower >= 2"],
        [121, 120, "gs_willpower >= 2"],
        [121, 102, "(special_items ? MindGem) and gs_willpower >= 1"],
        [121, 111, "has_magic(Enchantment) and gs_willpower >= 1"],
        [127, 207, "has_magic(Prophecy) and gs_willpower >= 1"],
        [127, 213, "has_magic(Enchantment) and gs_willpower >= 1"],
        [128, 146, "has_magic(Prophecy) and gs_willpower >= 1"],
        [132, 347, "has_magic(Prophecy) and gs_willpower >= 1"],
        [134, 345, "has_magic(Prophecy) and gs_willpower >= 1"],
        [142, 148, "gs_willpower >= 2"],
        [143, 161, "has_magic(Prophecy) and gs_willpower >= 1"],
        [143, 193, "has_magic(Psychomancy) and gs_willpower >= 1"],
        [147, 152, "has_magic(Psychomancy) and gs_willpower >= 1"],
        [152, 147, "has_magic(Prophecy) and gs_willpower >= 1"],
        [154, 169, "has_magic(Elementalism) and gs_willpower >= 1"],
        [155, 5, "has_magic(Prophecy) and gs_willpower >= 1"],
        [160, 169, "has_magic(Elementalism) and gs_willpower >= 1"],
        [161, 193, "has_magic(Psychomancy) and gs_willpower >= 1"],
        [162, 192, "gs_willpower >= 2"],
        [162, 185, "has_magic(Sorcery) and gs_willpower >= 2"],
        [166, 39, "has_magic(Psychomancy) and gs_willpower >= 1"],
        [166, 55, "has_magic(Prophecy) and gs_willpower >= 1"],
        [175, 5, "has_magic(Prophecy) and gs_willpower >= 1"],
        [176, 192, "gs_willpower >= 2"],
        [176, 185, "has_magic(Sorcery) and gs_willpower >= 2"],
        [183, 169, "has_magic(Elementalism) and gs_willpower >= 1"],
        [185, 192, "gs_willpower >= 2"],
        [191, 9, "has_magic(Prophecy) and gs_willpower >= 1"],
        [195, 5, "has_magic(Prophecy) and gs_willpower >= 1"],
        [202, 16, "gs_willpower >= 12"],
        [205, 78, "has_magic(Elementalism) and gs_willpower >= 1"],
        [207, 237, "gs_willpower >= 1"],
        [207, 213, "has_magic(Enchantment) and gs_willpower >= 1"],
        [213, 253, "gs_willpower >= 1"],
        [226, 334, "gs_willpower >= 6"],
        [230, 39, "has_magic(Psychomancy) and gs_willpower >= 1"],
        [230, 55, "has_magic(Prophecy) and gs_willpower >= 1"],
        [249, 24, "has_magic(Prophecy) and gs_willpower >= 1"],
        [249, 148, "gs_willpower >= 2"],
        [250, 299, "has_magic(Prophecy) and gs_willpower >= 1"],
        [253, 276, "gs_willpower >= 1"],
        [257, 337, "has_magic(Prophecy) and gs_willpower >= 1"],
        [280, 301, "(special_items ? MindGem) and gs_willpower >= 1"],
        [280, 294, "has_magic(Enchantment) and gs_willpower >= 2"],
        [299, 317, "gs_willpower >= 1"],
        [302, 347, "has_magic(Prophecy) and gs_willpower >= 1"],
        [315, 301, "(special_items ? MindGem) and gs_willpower >= 1"],
        [315, 294, "has_magic(Enchantment) and gs_willpower >= 2"],
        [320, 301, "(special_items ? MindGem) and gs_willpower >= 1"],
        [320, 294, "has_magic(Enchantment) and gs_willpower >= 2"],
        [323, 337, "has_magic(Prophecy) and gs_willpower >= 1"],
        [324, 236, "has_magic(Prophecy) and gs_willpower >= 1"],
        [334, 80, "gs_willpower >= 11"],
        [336, 224, "has_magic(Psychomancy) and gs_willpower >= 1"],
        [339, 112, "gs_willpower >= 2"],
        [345, 288, "gs_willpower >= 1"],
        [118, 125, "gs_door_opened != 0"],
        [118, 239, "gs_door_opened != 0"],
        [118, 312, "(special_items ? EzeranAcid)"],
        [118, 319, "has_magic(Alchemy) and (herb_pouch_items ? EzeranCrystals)"],
        [127, 219, "(special_items ? MindGem)"],
        [219, 163, "gs_willpower > 10"],
        [219, 179, "gs_willpower <= 10"],
        [278, 303, "gs_gyronome_blessed != 0"],
        [278, 314, "gs_gyronome_blessed == 0"],
        [231, 98, "gs_key_spider != 0 or (backpack_items ? CrystalTowerKeys)"],
        [231, 251, "gs_key_wolf != 0 or (backpack_items ? CrystalTowerKeys)"],
        [231, 68, "gs_key_eagle != 0 or (backpack_items ? CrystalTowerKeys)"],
        [231, 281, "gs_key_dragon != 0 or (backpack_items ? CrystalTowerKeys)"],
        [121, 139, "roll <= 5"],
        [121, 145, "roll >= 6"],
        [319, 312, "empty_vials > 0"],
        [97, 124, "combat_result == \"win\""],
        [243, 286, "combat_result == \"win\""],
        [57, 99, "combat_result == \"survived\""],
        [57, 107, "combat_rounds <= 3"],
        [322, 99, "combat_result == \"survived\""],
        [322, 107, "combat_rounds <= 3"],
        [296, 287, "combat_result == \"survived\""],
        [296, 106, "combat_rounds <= 3"],
        [113, 185, "spend_willpower(2)"],
        [162, 185, "spend_willpower(2)"],
        [176, 185, "spend_willpower(2)"],
        [213, 253, "spend_willpower(1)"],
        [345, 288, "spend_willpower(1)"],
        [88, 96, "Master the winds that surround you."],
        [88, 101, "Summon your own powers of the air."],
        [27, 41, "Desire the aid of the Fire Elemental."],
        [27, 54, "Desire the aid of the Water Elemental."],
        [27, 73, "Desire the aid of the Earth Elemental."],
        [4, 59, "total >= 20"],
        [6, 248, "total >= 15"],
        [22, 59, "total >= 20"],
        [44, 59, "total >= 20"],
        [174, 86, "total >= 20"],
        [174, 156, "has_magic(Enchantment):"],
        # Review round (j) floors/gates.
        [127, 219, "gs_willpower >= 1"],
        [207, 219, "gs_willpower >= 1"],
        [41, 73, "gs_willpower >= 1"],
        [41, 54, "gs_willpower >= 1"],
        [54, 41, "gs_willpower >= 1"],
        [54, 73, "gs_willpower >= 1"],
        [73, 41, "gs_willpower >= 1"],
        [73, 54, "gs_willpower >= 1"],
        [70, 339, "gs_willpower >= 1"],
        [206, 339, "gs_willpower >= 1"],
        [223, 339, "gs_willpower >= 1"],
        [130, 34, "gs_willpower >= 1"],
        [267, 313, "gs_willpower >= 1"],
        [289, 313, "gs_willpower >= 1"],
        [72, 326, "gs_willpower >= 3"],
        [222, 334, "gs_willpower >= 2"],
        [346, 334, "gs_willpower >= 2"],
        [227, 31, "gs_willpower >= 2"],
        [30, 58, "backpack_lost == 0"],
        [16, 69, "backpack_lost == 0"],
        [95, 267, "backpack_lost == 0"],
        [95, 289, "backpack_lost == 0"],
        [254, 267, "backpack_lost == 0"],
        [254, 289, "backpack_lost == 0"],
        [333, 267, "backpack_lost == 0"],
        [333, 289, "backpack_lost == 0"],
        [348, 267, "backpack_lost == 0"],
        [348, 289, "backpack_lost == 0"],
        [136, 166, "backpack_lost == 0"],
        [136, 196, "backpack_lost == 0"],
        [170, 166, "backpack_lost == 0"],
        [170, 196, "backpack_lost == 0"],
        [196, 166, "backpack_lost == 0"],
        [208, 166, "backpack_lost == 0"],
        [208, 196, "backpack_lost == 0"],
        [133, 78, "has_magic(Elementalism)"],
        [133, 188, "Fight on through the birds"],
        # Review round (l): sect16 summon presupposes a Staff
        # (held or confiscated); sect118 unopened fallback
        # routing; sect194 post-combat routing; label rewrites
        # (palace hubs, sect131 keys, sect311 directions,
        # sect57/322 win labels, generic Use-it shapes).
        [16, 49, "gs_staff_confiscated != 0"],
        [118, 239, "the door stays locked"],
        [194, 51, "combat_round_limit = 0"],
        [57, 107, "continue and win the combat"],
        [322, 107, "continue and win the combat"],
        [131, 82, "Use the Eagle Key."],
        [131, 141, "Use the Wolf Key."],
        [131, 35, "Use the Dragon Key."],
        [136, 166, "Show him the Parchment."],
        [136, 196, "Show him the Glass Rod."],
        [170, 136, "Give him the Silver Coin."],
        [196, 170, "Show him the Gold Coin."],
        [208, 196, "Show him the Glass Rod."],
        [311, 89, "left onto a one-sword"],
        [311, 11, "right onto a one-sword"],
        [315, 301, "Use the MindGem to pass"],
        [315, 294, "Use Enchantment to pass"],
        [10, 161, "Use Prophecy."],
        [10, 193, "Use Psychomancy."],
        [127, 219, "Use the MindGem."],
        [121, 102, "Use the MindGem."],
        [16, 69, "Use the Elessi Pipe."],
        [30, 58, "Use the Rope."],
    ],
    # RNT shapes the generic partition parser cannot express
    # (measured Phase 3: all 8 rnt_partition violations; every
    # shape verified against its source section, targets and
    # thresholds unchanged; compensated by directed asserts):
    # - 4/6/22/44/78/290: stat-total shapes (RNT added to END,
    #   CS or WILLPOWER, then a >= threshold split), not a pure
    #   roll <= partition.
    # - 174: has_magic(Enchantment) bypass leg plus a WILLPOWER
    #   stat-total split in the else leg (Book 2 sect 153 class).
    # - 121: mixed gather -- three gated possession/Magick
    #   choices plus the roll <=5 / >=6 fallback pair.
    "rnt_mix_skip": [4, 6, 22, 44, 78, 121, 174, 290],
    "rnt_bespoke_skip": [],
    # Sect 288: digit+keyword prose restates the 2 WILLPOWER
    # points already coded inbound at sect 345 (1 entry spend
    # plus the gated "one more point" choice spend, both pinned
    # above and in the 345 choice asserts). No further in-knot
    # charge; Book 2 sect 307 precedent.
    "mech_untodoed_allow": [288],
    # Measured gated-choice census (qa_full token scan), Phase 3:
    # 105 knots carry a token-gated choice (84 at Phase 3 + 13 in
    # review round (j) floor additions + 8 guard hubs in (k);
    # sect 278's blessed
    # partition gates are outside the qa_full token list and do
    # not count). FAIL pin in qa_full (promoted from INFO warn).
    "expected_gated_count": 105,
    # Media round (m): inline illustration census from the
    # source (39 IMAGE markers, 30 unique files: 20 ill + 10
    # small; qa_full images_census/images_missing gates).
    "expected_image_markers": 39,
    "expected_image_files": 30,
    "readability_fail": True,
    # --- qa_state_bfs ---
    # Strict mode wired, mirroring Books 1-2: the pipeline run
    # exits 1 on any unallowed graph-only section (and on capped
    # runs / softlock risk). Measured search: 36,430 expansions
    # (review round (k); unchanged in (l) -- the new gates sit
    # in the BFS-untracked class) over the 21 presets, with no
    # graph-only or
    # softlock sect (sect 231 zero-choice hardening in (i));
    # the cap mirrors the earlier books' 4,000,000 as headroom.
    "state_bfs_strict": True,
    "state_bfs_max_expansions": 4000000,
    # Shared engine defs/VARs for the BFS model (book-dir relative).
    # The veteran stepper scratch vars are gs_vet_* (gs_ prefix =
    # untracked-stat class), so the veteran creation path in
    # book03/rules.ink does not enter the tracked counter space;
    # no creation_stat_* counters are enabled here (earlier-books
    # precedent).
    "toolkit_path": ["../engine/toolkit.ink"],
    # --- Phase 5b-shaped gates (fuzz / montecarlo / diagnostics) ---
    # Grey Star Staff combat model for qa_fuzz + qa_montecarlo:
    # 6-arg combat(foe,cs,end,allow_evasion,after_rounds,immune),
    # WILLPOWER spends 1..5 scale enemy loss, CS-6 without WILLPOWER.
    "gs_combat_model": True,
    # Legal-character fuzz presets only: choose-5-of-7 Lesser
    # Magick combinations (21), modelling fresh creation. Veteran
    # 6-Magick characters are legal in this book (rules.ink) but
    # the fuzz preset vocabulary is the fresh choose-5 set
    # (earlier-books precedent); veteran-only modifiers are pinned
    # by directed asserts instead.
    "fuzz_preset_pick": 5,
    # qa_montecarlo GS branch is enabled (earlier-books precedent).
    "montecarlo_enabled": True,
    # qa_exploit_cycles strict mode, mirroring Books 1-2.
    "exploit_cycles_strict": True,
    # qa_signals/qa_gaps signal-vs-code allows (Phase 3, measured
    # on final chunks): the sole nobles signal sect 163 is a
    # flavour adjective mention with no player nobles change
    # (decisions.log (h)); all other signals are code-covered.
    "signal_nocode_allow": {"nobles": [163]},
    # qa_full shop266_stepper guard opt-out, mirroring Book 2:
    # that guard pins a shop-stepper shape at sect 266 of another
    # series' book; Grey Star sect numbers carry no such shape.
    "shop266_stepper": False,
}

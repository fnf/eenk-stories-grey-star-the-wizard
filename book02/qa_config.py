# QA config for Grey Star Book 2 (data only).
# Complete Book 2 QA config (Phase 4; see decisions.log (k)).
# Keys tools/qa/qa_full.py indexes directly (cfg[...]) are all
# present, plus "book". Structure mirrors book01/qa_config.py;
# every expected_* value below was measured from the final
# Phase 3b generated chunks (see decisions.log (k)).
# "orphan_allow" is empty: the Book 2 source graph has no
# unreachable sections (measured 310/310 reachable from sect 1).
# "danger_choices"/"notice_texts" stay absent: the book has no
# (Danger!) choices and no notice lines, so those gates are
# no-ops here (measured: 0 such choices in the chunks).
# "nodigit_scan" stays off (no section_restore healing model in
# this series). Monte Carlo runs the Grey Star Staff branch
# (gs_combat_model), never the legacy sword/shield model.
# Media rounds (q)/(r) in decisions.log cover the cover and
# illustration census pins below; they changed no other pin.
QA = {
    "book": "02",
    # Sections with no inbound divert in the source graph, kept
    # as-is (no links invented); excluded from orphan/BFS gates.
    # Measured empty for Book 2 (Phase 2 ingest: 0 orphans).
    "orphan_allow": [],
    # Choice labels must not print section numbers (internal
    # addressing); same pattern as Book 1 (stat-threshold and
    # WILLPOWER-spend numbers in labels stay legal).
    "label_digit_re": r"(?i)\bsection\s+\d+\b|\bsect\.?\s*\d+\b|\b(?:turn|go|move|proceed|head)\s+to\s+\d+\b",
    # Grey Star combat calls are tunnels into combat(...)
    "combat_call_re": r"->\s*combat\w*\(",
    # Capped-combat evasion check: groups are (allow, evade, maximum).
    # No capped variant exists in the engine, so this is inert.
    "capped_re": r'combat_capped\(\s*"[^"]*"\s*,\s*\d+\s*,\s*\d+\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)',
    # Mechanic keywords (case-insensitive in qa_full): the seven Lesser
    # Magicks plus the core stats/items of this series, including the
    # Book 2 gold signal token.
    "mech_kw_re": r"endurance|willpower|combat skill|nobles?|gold|meals?|sorcery|enchantment|elementalism|alchemy|prophecy|psychomancy|evocation|random number|\bstaff\b",
    # Ink code tokens that show a mechanic was actually coded; a knot
    # carrying one is not flagged as prose-only mechanics by qa_full.
    # Includes the series shortfall helper pay_shortfall_with_end and
    # the Book 2 item/counter tokens from rules.ink, including the
    # Phase 3b scratch vars (gs_sf_*, gs_karmo_*, backpack_lost,
    # gs_meal_room, gs_ate_meal).
    "mech_code_re": r"gs_cs|gs_end|gs_willpower|\bnobles\b|\bmeals\b|magicks|has_magic|roll_rnt\(|spend_willpower|pay_shortfall_with_end|require_meal|check_death|add_nobles|take_nobles|combat\(|has_dagger|has_herb_pouch|laumspur_doses|pouch_laumspur_doses|empty_vials|azawood_leaves|backpack_items|herb_pouch_items|special_items|backpack_count\(|herb_pouch_count\(|staff_lost|gs_side_weapon|gs_sf_short|gs_sf_end_loss|gs_sf_prepaid|gs_karmo_roll|gs_karmo_active|backpack_lost|gs_meal_room|gs_ate_meal",
    # Measured structural fingerprints (Phase 4, from final chunks):
    # 18 combat knots / 18 combat blocks, 26 RNT knots. The RNT set
    # is the 8 routing sects (5, 32, 89, 146, 153, 160, 188, 268)
    # plus all 18 combat sects, where roll_rnt() is the deferred
    # Karmo-potion take roll (gs_karmo_roll), not a routing roll.
    # Sect 45 drops out of the draft RNT set: its roll was removed
    # in Phase 3b (potion made and carried; roll at first combat).
    "expected_combat_knots": 18,
    "expected_combat_blocks": 18,
    "expected_rnt_knots": 26,
    "expected_combat_list": [4, 10, 11, 20, 39, 61, 82, 83, 99, 116, 123, 134, 163, 176, 251, 254, 273, 301],
    "expected_rnt_list": [4, 5, 10, 11, 20, 32, 39, 61, 82, 83, 89, 99, 116, 123, 134, 146, 153, 160, 163, 176, 188, 251, 254, 268, 273, 301],
    # Measured terminal set, pinned exactly (terminals are exempt
    # from the orphan/unreachable gates; 27 sects, Phase 2/4).
    "expected_terminals": [3, 33, 56, 70, 90, 98, 102, 110, 127, 128, 152, 167, 179, 193, 202, 213, 220, 236, 239, 242, 244, 260, 261, 263, 277, 280, 310],
    # Combat params fingerprint (enemy CS, enemy END, allow_evasion,
    # after_rounds, immune) per call; no tunnel offers evasion -
    # sects 163/254 evade via pre-combat choices (rounds (n)/(o)).
    # CRT hash pins engine/crt.ink bytes (byte-identical pair
    # for Books 1/2 per decisions.log (d)).
    "expected_combat_params": {"4": [[16, 30, 0, 0, 0]], "10": [[16, 30, 0, 0, 0]], "11": [[18, 24, 0, 0, 0]], "20": [[20, 30, 0, 0, 0]], "39": [[14, 20, 0, 0, 0]], "61": [[20, 30, 0, 0, 0]], "82": [[20, 30, 0, 0, 0]], "83": [[15, 25, 0, 0, 0]], "99": [[17, 20, 0, 0, 0]], "116": [[15, 25, 0, 0, 0]], "123": [[25, 35, 0, 0, 0]], "134": [[18, 23, 0, 0, 0]], "163": [[18, 25, 0, 0, 0]], "176": [[18, 25, 0, 0, 0]], "251": [[20, 25, 0, 0, 0]], "254": [[10, 28, 0, 0, 0]], "273": [[18, 22, 0, 0, 0]], "301": [[14, 20, 0, 0, 0]]},
    "expected_crt_sha256": "5dda3f90dc3e91c5302ef5475af48f9932ec15a8a4af136b08db87a12c103d56",
    # Directed assertions (Phase 4): [sect, substring that must
    # appear in the knot] and [sect, target, substring that must
    # appear within 16 lines above a divert to the target]. These
    # cover Book 2's coded Phase 3 mechanics (shortfall splits and
    # prepaid targets, Karmo hook, confiscation/discard, round
    # limits, Azawood/Alchemy gates, sect 169 ordering pair,
    # hand-RNT modifiers, and the mix-skip RNT shapes below) that
    # the BFS/fuzz UNKNOWN-traversable models cannot regress-test.
    "knot_asserts": [
        [91, "pay_shortfall_with_end(4)"],
        [91, "gs_sf_prepaid = 1"],
        [287, "pay_shortfall_with_end(2)"],
        [287, "gs_sf_prepaid = 1"],
        [206, "pay_shortfall_with_end(1)"],
        [262, "pay_shortfall_with_end(1)"],
        [139, "gs_sf_prepaid != 0"],
        [139, "spend_willpower(4)"],
        [203, "gs_sf_prepaid != 0"],
        [203, "spend_willpower(2)"],
        [45, "herb_pouch_items += KarmoPotion"],
        [45, "empty_vials = empty_vials - 1"],
        [45, "{empty_vials > 0} [Make the Karmo potion.]"],
        [20, "gs_karmo_roll = roll_rnt()"],
        [20, "gs_karmo_active = 1"],
        [149, "~ staff_lost = 1"],
        [149, "~ backpack_lost = 1"],
        [200, "~ staff_lost = 0"],
        [200, "~ backpack_lost = 0"],
        [297, "~ backpack_items = ()"],
        [297, "~ laumspur_doses = 0"],
        [297, "~ meals = 0"],
        [20, "~ combat_round_limit = 4"],
        [20, "~ temp_cs_mod = -2"],
        [61, "~ combat_round_limit = 5"],
        [61, "~ temp_cs_mod = -2"],
        [273, "~ combat_round_limit = 3"],
        [169, "~ gs_end = gs_end - 8"],
        [169, "gs_end >= 10"],
        [5, "~ roll = roll + 2"],
        [5, "(special_items ? SilverCharm)"],
        [5, "roll <= 7"],
        [89, "~ roll = roll + 2"],
        [89, "roll <= 4"],
        [146, "~ roll = roll + 3"],
        [146, "roll <= 5"],
        [153, "gs_end >= 10"],
        [153, "roll <= 5"],
        [266, "special_items += MindGem"],
        [266, "spend_willpower(1)"],
        # Review round (n) pins.
        [207, "pay_shortfall_with_end(2)"],
        [207, "gs_sf_prepaid = 1"],
        [42, "gs_sf_prepaid != 0"],
        [42, "spend_willpower(2)"],
        [289, "gs_sf_prepaid != 0"],
        [289, "spend_willpower(2)"],
        [134, "~ combat_round_limit = 3"],
        [99, "~ combat_ignore_first = 1"],
        [20, "~ combat_win_at_limit = 1"],
        [61, "~ combat_win_at_limit = 1"],
        [273, "~ combat_win_at_limit = 1"],
        [119, "~ temp_cs_mod = 2"],
        [39, "~ temp_cs_mod = 0"],
        [254, '{combat_result == "win"} [Win the combat.]'],
        [254, "[Fight the Gatekeeper.]"],
        # Review round (o) pins.
        [51, "[Create a Shield of Sorcery about yourself.]"],
        [51, "[Do not create it.]"],
        [67, "spend_willpower(4)"],
        [163, "[Fight the Shadakine Warrior.]"],
        [163, "-> sect30"],
        [172, "special_items -= BlackRod"],
        [218, "special_items -= BlackRod"],
        # Review round (p) pins.
        [41, "Make a light from your Staff at the cost of 1 WILLPOWER point."],
        [278, "Also include the Ooslo bird behind your Shield"],
        [162, "Power of Evocation against the Deathgaunts"],
        [45, "Karmo potion already carried"],
    ],
    # Ordered pins (qa_full knot_asserts_ordered): first substring
    # must occur before the second in the knot. Sect 254: the avoid
    # choice precedes the combat tunnel (review round (n)) - the
    # substring asserts alone cannot express that ordering. Sect
    # 169: the END-8 loss lands before the >=10 threshold block.
    "knot_asserts_ordered": [
        [254, "Avoid the combat completely.", '-> combat("Gatekeeper"'],
        [169, "~ gs_end = gs_end - 8", "gs_end >= 10"],
        [163, "Evade the combat altogether.", '-> combat("Shadakine Warrior"'],
        [67, "[Use the Power of Prophecy.]", "spend_willpower(4)"],
    ],
    "choice_asserts": [
        [91, 139, "gs_willpower >= 4"],
        [91, 139, "gs_sf_prepaid = 1"],
        [287, 203, "pay_shortfall_with_end(2)"],
        [17, 299, "has_magic(Alchemy) and azawood_leaves > 0"],
        [72, 299, "has_magic(Alchemy) and azawood_leaves > 0"],
        [59, 138, "has_magic(Alchemy) and azawood_leaves > 0"],
        [145, 120, "azawood_leaves > 0"],
        [145, 162, "azawood_leaves == 0"],
        [20, 149, 'combat_result == "survived"'],
        [20, 97, "combat_rounds <= 4"],
        [61, 149, 'combat_result == "survived"'],
        [61, 271, "combat_rounds <= 5"],
        [273, 85, "combat_rounds <= 3"],
        [273, 182, 'combat_result == "survived"'],
        [163, 30, "Evade the combat altogether."],
        [254, 92, "Avoid the combat completely."],
        [254, 158, 'combat_result == "win"'],
        [207, 146, "pay_shortfall_with_end(2)"],
        [207, 146, "gs_sf_prepaid = 1"],
        [119, 39, "temp_cs_mod = 2"],
        [41, 307, "spend_willpower(1)"],
        [166, 307, "spend_willpower(1)"],
        [51, 226, "gs_willpower >= 4"],
        [51, 56, "Do not create it."],
        [67, 79, "gs_willpower >= 4"],
        [67, 79, "spend_willpower(4)"],
        [183, 68, "gs_willpower >= 1"],
        [199, 68, "gs_willpower >= 1"],
        # Review round (p) pins: voluntary Power/Staff floors.
        [16, 35, "gs_willpower >= 1"],
        [37, 64, "gs_willpower >= 1"],
        [43, 201, "gs_willpower >= 1"],
        [43, 117, "gs_willpower >= 2"],
        [47, 139, "gs_willpower >= 4"],
        [59, 137, "gs_willpower >= 3"],
        [65, 165, "gs_willpower >= 4"],
        [68, 147, "gs_willpower >= 1"],
        [68, 223, "gs_willpower >= 2"],
        [68, 258, "gs_willpower >= 2"],
        [69, 139, "gs_willpower >= 4"],
        [73, 231, "gs_willpower >= 1"],
        [76, 281, "gs_willpower >= 1"],
        [95, 210, "gs_willpower >= 3"],
        [103, 170, "gs_willpower >= 1"],
        [111, 256, "gs_willpower >= 2"],
        [111, 269, "gs_willpower >= 2"],
        [111, 295, "gs_willpower >= 3"],
        [111, 132, "gs_willpower >= 2"],
        [125, 181, "gs_willpower >= 2"],
        [125, 230, "gs_willpower >= 2"],
        [135, 178, "gs_willpower >= 1"],
        [140, 105, "gs_willpower >= 2"],
        [144, 266, "gs_willpower >= 1"],
        [144, 196, "gs_willpower >= 2"],
        [168, 201, "gs_willpower >= 1"],
        [168, 117, "gs_willpower >= 2"],
        [175, 119, "gs_willpower >= 1"],
        [187, 201, "gs_willpower >= 1"],
        [187, 117, "gs_willpower >= 2"],
        [203, 159, "gs_willpower >= 2"],
        [215, 170, "gs_willpower >= 1"],
        [231, 241, "gs_willpower >= 2"],
        [235, 105, "gs_willpower >= 2"],
        [237, 170, "gs_willpower >= 1"],
        [238, 198, "gs_willpower >= 3"],
        [257, 278, "gs_willpower >= 2"],
        [257, 188, "gs_willpower >= 2"],
        [267, 64, "gs_willpower >= 1"],
        [272, 122, "gs_willpower >= 2"],
        [272, 143, "gs_willpower >= 2"],
        [278, 160, "gs_willpower >= 2"],
        [278, 192, "gs_willpower >= 4"],
        [288, 170, "gs_willpower >= 1"],
        # Round (s) pins: sect-45 Karmo gate, every CHOICE_GATES
        # entry lacking an exact (sect, target, cond) pin, and
        # every spend-choice entry lacking any pin for its pair
        # (spend_willpower needle, as at sects 41/166).
        [45, 71, "empty_vials > 0"],
        [16, 35, "has_magic(Prophecy) and gs_willpower >= 1"],
        [37, 64, "has_magic(Prophecy) and gs_willpower >= 1"],
        [43, 201, "has_magic(Prophecy) and gs_willpower >= 1"],
        [47, 139, "has_magic(Enchantment) and gs_willpower >= 4"],
        [49, 205, "(gs_end + gs_willpower) >= 26"],
        [49, 280, "(gs_end + gs_willpower) <= 25"],
        [59, 137, "has_magic(Evocation) and gs_willpower >= 3"],
        [65, 165, "has_magic(Prophecy) and gs_willpower >= 4"],
        [67, 79, "has_magic(Prophecy) and gs_willpower >= 4"],
        [68, 147, "has_magic(Prophecy) and gs_willpower >= 1"],
        [69, 139, "has_magic(Enchantment) and gs_willpower >= 4"],
        [73, 231, "has_magic(Prophecy) and gs_willpower >= 1"],
        [76, 281, "has_magic(Prophecy) and gs_willpower >= 1"],
        [95, 210, "has_magic(Elementalism) and gs_willpower >= 3"],
        [103, 170, "has_magic(Psychomancy) and gs_willpower >= 1"],
        [103, 279, "has_magic(Sorcery) and gs_willpower >= 3"],
        [111, 256, "has_magic(Elementalism) and gs_willpower >= 2"],
        [111, 269, "has_magic(Enchantment) and gs_willpower >= 2"],
        [111, 295, "has_magic(Evocation) and gs_willpower >= 3"],
        [113, 143, "has_magic(Sorcery) and (special_items ? MindGem)"],
        [113, 229, "(special_items ? BlackRod)"],
        [122, 229, "(special_items ? BlackRod)"],
        [125, 181, "has_magic(Sorcery) and gs_willpower >= 2"],
        [125, 230, "has_magic(Elementalism) and gs_willpower >= 2"],
        [135, 178, "has_magic(Enchantment) and gs_willpower >= 1"],
        [141, 205, "(gs_end + gs_willpower) >= 26"],
        [141, 280, "(gs_end + gs_willpower) <= 25"],
        [143, 122, "has_magic(Sorcery)"],
        [143, 229, "(special_items ? BlackRod)"],
        [144, 266, "has_magic(Sorcery) and gs_willpower >= 1"],
        [168, 201, "has_magic(Prophecy) and gs_willpower >= 1"],
        [170, 148, "(special_items ? BlackRod)"],
        [170, 279, "has_magic(Sorcery) and gs_willpower >= 3"],
        [175, 119, "has_magic(Prophecy) and gs_willpower >= 1"],
        [183, 68, "has_magic(Sorcery) and gs_willpower >= 1"],
        [187, 201, "has_magic(Prophecy) and gs_willpower >= 1"],
        [199, 68, "has_magic(Sorcery) and gs_willpower >= 1"],
        [215, 170, "has_magic(Psychomancy) and gs_willpower >= 1"],
        [219, 48, "gs_willpower >= 15"],
        [219, 114, "gs_willpower <= 11"],
        [219, 189, "gs_willpower >= 12 and gs_willpower <= 14"],
        [223, 152, "has_magic(Sorcery)"],
        [224, 96, "(special_items ? BlackRod)"],
        [224, 170, "not (special_items ? BlackRod)"],
        [237, 170, "has_magic(Psychomancy) and gs_willpower >= 1"],
        [238, 198, "has_magic(Psychomancy) and gs_willpower >= 3"],
        [250, 101, "(special_items ? ChaksuPipes)"],
        [257, 278, "has_magic(Sorcery) and gs_willpower >= 2"],
        [258, 263, "has_magic(Sorcery)"],
        [267, 64, "has_magic(Prophecy) and gs_willpower >= 1"],
        [272, 122, "has_magic(Sorcery) and gs_willpower >= 2"],
        [272, 143, "has_magic(Sorcery) and (special_items ? MindGem) and gs_willpower >= 2"],
        [272, 229, "(special_items ? BlackRod)"],
        [286, 48, "gs_willpower >= 12"],
        [286, 189, "gs_willpower <= 11"],
        [287, 3, "(special_items ? ChaksuPipes)"],
        [288, 170, "has_magic(Psychomancy) and gs_willpower >= 1"],
        [29, 112, "spend_willpower(2)"],
        [29, 136, "spend_willpower(3)"],
        [29, 219, "spend_willpower(4)"],
        [112, 190, "spend_willpower(1)"],
        [112, 253, "spend_willpower(2)"],
        [136, 253, "spend_willpower(2)"],
        [136, 286, "spend_willpower(1)"],
        [174, 14, "spend_willpower(2)"],
        [174, 142, "spend_willpower(3)"],
        [279, 215, "spend_willpower(4)"],
        [279, 237, "spend_willpower(3)"],
        [279, 288, "spend_willpower(2)"],
    ],
    # RNT shapes the generic partition parser cannot express
    # (measured Phase 4: the 6 rnt_partition violations). All are
    # compensated by the directed asserts above; targets unchanged.
    # - 153: gs_end>=10 bypass leg (->19) plus a roll<=5 split in
    #   the else leg (->27/33); a bypass+roll shape, not a pure
    #   <= partition (Book 1 sect 286 bespoke class).
    # - 20/61/273: the roll_rnt() is the non-routing Karmo take
    #   roll; routing is by combat_result/combat_rounds (survived
    #   leg vs win-in-limit leg).
    # - 163: Karmo take roll (fight leg); routing by the pre-combat
    #   evade choice and the post-combat win fallthrough (round (o)).
    # - 254: Karmo take roll (fight leg only); routing by the
    #   pre-combat avoid choice and the win-gated post-combat
    #   choice (review round (n) restructure).
    # The other 13 Karmo combat sects have a single distinct
    # divert target and pass both parsers with no skip.
    "rnt_mix_skip": [20, 61, 153, 163, 254, 273],
    # Sect 307: the digit+keyword prose hit (Staff light /
    # WILLPOWER) restates the entry cost that is already coded in
    # both inbound choice bodies (sects 41 and 166 each spend 1
    # WILLPOWER before diverting to 307; pinned by choice_asserts
    # above). No further in-knot charge is printed. Measured as
    # the only mech_untodoed flag in the final chunks; the other
    # candidates checked (1 creation-only, 103/111 gold mentions,
    # 119 text-only) are not flagged (mech-code present or no
    # digit+keyword prose line). See decisions.log (k).
    "mech_untodoed_allow": [307],
    # Measured gated-choice census (qa_full token scan), Phase 4:
    # 64 knots carry a gated '+' choice. Review round (n) re-measure:
    # 79 - the Karmo take/keep choices (gated on holding the potion)
    # in the 18 combat knots plus sect 254's win-gated post-combat
    # choice add 15 knots (the Black Rod gates landed in knots that
    # were already gated). INFO-only warn in qa_full, kept accurate.
    # Review round (o): 80 - sect 51's new floored Shield choice
    # makes sect 51 the 80th gated knot (sects 67/163/183/199 were
    # already gated knots).
    # Review round (p): 85 - the 44 voluntary Power/Staff floors
    # add sects 140/203/231/235/278 as gated knots (the other 39
    # floors landed in already-gated knots).
    # Round (s): 86 - sect 45's Karmo-potion make choice is now
    # gated on empty_vials > 0; sect 45 had no gated choice before,
    # so it is the 86th gated knot.
    "expected_gated_count": 86,
    # Image census (media round): 41 '# IMAGE:' markers referencing
    # 30 unique PNGs (20 ill + 10 small; small4.png exists in source
    # but is unused in sects, so only referenced files pack). Cover
    # is derived from ill1.png (no EPUB/loose raster cover exists).
    # Cover derivation superseded by decisions.log (r): a real
    # front cover replaces the ill1-derived cover; the 41/30
    # census is unchanged.
    "expected_image_markers": 41,
    "expected_image_files": 30,
    "readability_fail": True,
    # --- qa_state_bfs (Phase 4) ---
    # Strict mode wired, mirroring Book 1: the pipeline run exits
    # 1 on any unallowed graph-only section (and on capped runs /
    # softlock risk). Measured Phase 4 search: 31,694 expansions
    # over the 21 presets (see decisions.log (k)/(q)); the cap below
    # mirrors Book 1's 4,000,000 as headroom only.
    "state_bfs_strict": True,
    "state_bfs_max_expansions": 4000000,
    # Shared engine defs/VARs for the BFS model (book-dir relative).
    # The veteran stepper scratch vars are gs_vet_* (gs_ prefix =
    # untracked-stat class), so the veteran creation path in
    # book02/rules.ink does not enter the tracked counter space;
    # no creation_stat_* counters are enabled here (Book 1
    # precedent: modelling gs_willpower alone blew past the cap).
    "toolkit_path": ["../engine/toolkit.ink"],
    # --- Phase 5b-shaped gates (fuzz / montecarlo / diagnostics) ---
    # Grey Star Staff combat model for qa_fuzz + qa_montecarlo:
    # 6-arg combat(foe,cs,end,allow_evasion,after_rounds,immune),
    # WILLPOWER spends 1..5 scale enemy loss, CS-6 without WILLPOWER.
    "gs_combat_model": True,
    # Legal-character fuzz presets only: choose-5-of-7 Lesser
    # Magick combinations (21), modelling fresh creation. Veteran
    # 6-Magick characters are legal in this book (rules.ink) but
    # the fuzz preset vocabulary is the fresh choose-5 set (Book 1
    # precedent); veteran-only modifiers are pinned by the
    # directed asserts above instead.
    "fuzz_preset_pick": 5,
    # qa_montecarlo GS branch is enabled (Book 1 precedent).
    "montecarlo_enabled": True,
    # qa_exploit_cycles strict mode, mirroring Book 1.
    "exploit_cycles_strict": True,
    # qa_signals/qa_gaps signal-vs-code allows (Phase 4, measured):
    # nobles sects 1 (noble adjective, narrative) and 220 (nobles
    # as people) are flavour mentions with no player nobles change
    # (Phase 3b verdicts); sect 233's five Nobles are pocketed by
    # the NPC companion (review round (n) removed the erroneous
    # player gain); rnt sect 45 carries no roll_rnt() in its
    # final knot because the draft pick roll was removed in
    # Phase 3b -- the potion is made and carried at 45 and rolled
    # at the first combat sect entered (gs_karmo_roll), so the
    # signal is covered by construction elsewhere, pinned by the
    # knot asserts above. Meal signal is fully covered (no allow).
    "signal_nocode_allow": {"nobles": [1, 220, 233], "rnt": [45]},
    # qa_full shop266_stepper guard opt-out: that guard pins a
    # shop-stepper shape at sect 266 of another series' book 02.
    # Grey Star Book 2 sect 266 is a Mind Gem take/leave knot (no
    # shop, no stepper); it is pinned by directed knot asserts
    # above instead. See decisions.log (k).
    "shop266_stepper": False,
}

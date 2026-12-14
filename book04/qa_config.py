# QA config for Grey Star Book 4 (data only).
# Phase 3 (see decisions.log (i)): every expected_* fingerprint
# below was measured from the final chunks (36 combat knots /
# 36 blocks, 10 RNT knots, 24 terminals, gated census 80,
# 20 image markers / 20 files). Structure mirrors
# book03/qa_config.py; no value was copied from an earlier book.
# expected_terminals and expected_crt_sha256 were re-verified
# unchanged from the Phase 1 pins against the final chunks.
# "danger_choices"/"notice_texts" stay absent, following Books
# 1-3: this series has no (Danger!) choices and no notice lines,
# so those gates are no-ops here.
# Directed knot/choice asserts below pin the coded Book 4
# mechanics (mandated-magic shortfall sites, Moonstone use
# tracking, Phinomel gains, Tarama Seed free casts, Higher
# Magick gates, protection, side weapons, stat-total RNT shapes,
# and the Phase 3 body-effect fixes). The creation pins in
# rules_asserts are final for rules.ink (fixed WILLPOWER 50 /
# ENDURANCE 30, Higher Magicks in the separate engine LIST,
# Moonstone choice).
# Monte Carlo runs the Grey Star Staff branch (gs_combat_model),
# never a legacy sword/shield model. "nodigit_scan" stays off
# (no section_restore healing model in this series).
QA = {
    "book": "04",
    # Measured Phase 3: 360/360 sections reachable from sect 1
    # (0 unreachable), so the orphan allow-list is empty.
    "orphan_allow": [],
    # Measured Phase 3: max 6 choices per knot (sect 9), no knot
    # over the >8 audit threshold, so this list stays empty.
    "choice_many_allow": [],
    # Choice labels must not print section numbers (internal
    # addressing); same pattern as Books 1-3.
    "label_digit_re": r"(?i)\bsection\s+\d+\b|\bsect\.?\s*\d+\b|\b(?:turn|go|move|proceed|head)\s+to\s+\d+\b",
    # Grey Star combat calls are tunnels into combat(...)
    "combat_call_re": r"->\s*combat\w*\(",
    # Capped-combat evasion check: groups are (allow, evade, maximum).
    # No capped variant exists in the engine, so this is inert.
    "capped_re": r'combat_capped\(\s*"[^"]*"\s*,\s*\d+\s*,\s*\d+\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)',
    # Mechanic keywords (case-insensitive in qa_full): the Lesser
    # and Higher Magicks attested in the Book 4 census plus the
    # core stats/items of this series. The meal, evocation and
    # gold tokens are omitted: the Phase 1 census found each in
    # 0 sections (see decisions.log (e)). Evocation remains a
    # creation choice (5 of 7) despite the 0-section signal.
    "mech_kw_re": r"endurance|willpower|combat skill|nobles?|sorcery|enchantment|elementalism|alchemy|prophecy|psychomancy|thaumaturgy|telergy|physiurgy|theurgy|visionary|necromancy|random number|\bstaff\b|\bmoonstone\b",
    # Ink code tokens that show a mechanic was actually coded; a knot
    # carrying one is not flagged as prose-only mechanics by qa_full.
    # Covers the engine helpers (incl. Higher Magicks), the Book 4
    # rules state (Backpack/Herb Pouch/Special lists, Moonstone and
    # counted-item counters) and prior-book item identifiers that
    # Phase 2 may gate on; Phase 3 extends it with any scratch vars
    # the enrich passes introduce.
    "mech_code_re": r"gs_cs|gs_end|gs_willpower|\bnobles\b|\bmeals\b|magicks|higher_magicks|has_magic|has_higher_magic|roll_rnt\(|spend_willpower|pay_shortfall_with_end|require_meal|check_death|add_nobles|take_nobles|combat\(|has_dagger|has_herb_pouch|gs_moonstone_held|gs_moonstone_in_backpack|gs_moonstone_uses|gs_invuln_potion|gs_protection|gs_temeris_potion|gs_necro_incantation|phinomel_pods|tarama_seeds|laumspur_doses|pouch_laumspur_doses|empty_vials|azawood_leaves|backpack_items|herb_pouch_items|special_items|backpack_count\(|herb_pouch_count\(|staff_lost|gs_side_weapon|temp_cs_mod|combat_rounds|combat_round_limit|combat_result|elessin_pipes|emerald_medallions|copper_coins|senara_buds|senara_potions|gs_ignore_end_loss|Moonstone|PhinomelPod|TaramaSeed|EagleKey|WolfKey|DragonKey|SpiderKey|CrystalTowerKeys|PotionOfHealing|GlassRod|Gyronome|MindGem|MagicTalisman|EzeranAcid",
    # Measured Phase 3 fingerprints (final chunks): 36 combat
    # knots / 36 blocks (one call each), 10 RNT knots. Params are
    # (enemy CS, enemy END, allow_evasion, after_rounds, immune)
    # per call, cross-checked against the montecarlo cells.
    "expected_combat_knots": 36,
    "expected_combat_blocks": 36,
    "expected_rnt_knots": 10,
    "expected_combat_list": [28, 33, 51, 72, 78, 82, 87, 111, 123, 126, 128, 129, 131, 152, 161, 166, 184, 202, 216, 221, 226, 233, 235, 236, 244, 256, 264, 265, 269, 270, 288, 296, 302, 317, 342, 345],
    "expected_rnt_list": [3, 4, 62, 148, 149, 238, 255, 259, 295, 318],
    "expected_combat_params": {"28": [[17, 16, 1, 1, 0]], "33": [[19, 16, 0, 0, 0]], "51": [[20, 15, 0, 0, 0]], "72": [[20, 30, 0, 0, 0]], "78": [[20, 21, 0, 0, 0]], "82": [[21, 22, 0, 0, 0]], "87": [[21, 34, 0, 0, 0]], "111": [[20, 20, 0, 0, 0]], "123": [[24, 25, 1, 1, 0]], "126": [[21, 22, 0, 0, 0]], "128": [[19, 20, 0, 0, 0]], "129": [[10, 20, 0, 0, 0]], "131": [[30, 30, 0, 0, 0]], "152": [[20, 23, 0, 0, 0]], "161": [[20, 31, 0, 0, 0]], "166": [[16, 19, 0, 0, 0]], "184": [[15, 12, 0, 0, 0]], "202": [[19, 18, 0, 0, 0]], "216": [[20, 24, 0, 0, 0]], "221": [[18, 17, 0, 0, 0]], "226": [[18, 17, 0, 0, 0]], "233": [[25, 24, 0, 0, 0]], "235": [[21, 24, 0, 0, 0]], "236": [[18, 24, 0, 0, 0]], "244": [[20, 20, 0, 0, 0]], "256": [[22, 40, 0, 0, 0]], "264": [[21, 34, 0, 0, 0]], "265": [[22, 16, 0, 0, 0]], "269": [[19, 20, 0, 0, 0]], "270": [[30, 40, 0, 0, 0]], "288": [[18, 20, 0, 0, 0]], "296": [[20, 20, 0, 0, 0]], "302": [[24, 25, 0, 0, 0]], "317": [[20, 19, 0, 0, 0]], "342": [[20, 25, 0, 0, 0]], "345": [[30, 25, 0, 0, 0]]},
    # Terminal set re-verified Phase 3 on the final chunks
    # (24 sects with no outgoing sect links; unchanged).
    "expected_terminals": [2, 27, 44, 54, 80, 94, 96, 130, 153, 160, 176, 192, 263, 299, 308, 315, 319, 322, 335, 339, 346, 349, 357, 360],
    # CRT hash pins engine/crt.ink bytes. The Book 4 CRT PNG pair
    # is byte-identical to Books 1-3 (Phase 1 MD5 check, see
    # decisions.log (a)), so the shared engine file is unchanged.
    "expected_crt_sha256": "5dda3f90dc3e91c5302ef5475af48f9932ec15a8a4af136b08db87a12c103d56",
    # Directed asserts (Phase 3): pins for the coded mechanics the
    # BFS/fuzz UNKNOWN-traversable models cannot regress-test --
    # mandated-shortfall splits (104/112/139/175/193), Moonstone
    # Dimension Door and use tracking (12 plus the increment
    # sites), Phinomel pickups and the sect355 permanent gain,
    # Tarama Seed free legs (347/358; no seed token exists in any
    # combat knot, see decisions.log (i)), Higher Magick gates,
    # protection set/fade/ignore-losses combats, generic side
    # weapons (25/29), the stat-total RNT shapes skipped below,
    # the conditional sect165 costs coded at sect170, and the
    # Phase 3 body-effect fixes (38/127/133/303/304/324) with the
    # sect310 sum-threshold gates.
    "knot_asserts": [
        [104, "+ {gs_willpower >= 2}"],
        [104, "~ pay_shortfall_with_end(2)"],
        [104, "~ gs_protection = 0"],
        [104, "- (pay104_done)"],
        [112, "+ {gs_willpower >= 1}"],
        [112, "~ pay_shortfall_with_end(1)"],
        [112, "~ gs_moonstone_uses = gs_moonstone_uses + 1"],
        [139, "+ {gs_willpower >= 1}"],
        [139, "~ pay_shortfall_with_end(1)"],
        [139, "~ gs_moonstone_uses = gs_moonstone_uses + 1"],
        [175, "+ {gs_willpower >= 9}"],
        [175, "~ pay_shortfall_with_end(9)"],
        [175, "- (pay175_done)"],
        [193, "+ {gs_willpower >= 2}"],
        [193, "~ pay_shortfall_with_end(2)"],
        [12, "has_higher_magic(Thaumaturgy) and gs_willpower >= 2"],
        [12, "~ gs_temeris_potion = 0"],
        [12, "(backpack_items ? Moonstone) and gs_willpower >= 4"],
        [12, "~ spend_willpower(4)"],
        [12, "~ gs_moonstone_uses = gs_moonstone_uses + 1"],
        [5, "~ gs_moonstone_uses = gs_moonstone_uses + 1"],
        [21, "~ gs_moonstone_uses = gs_moonstone_uses + 1"],
        [92, "~ gs_moonstone_uses = gs_moonstone_uses + 1"],
        [180, "~ gs_moonstone_uses = gs_moonstone_uses + 1"],
        [190, "~ gs_moonstone_uses = gs_moonstone_uses + 1"],
        [209, "~ gs_moonstone_uses = gs_moonstone_uses + 1"],
        [328, "~ gs_moonstone_uses = gs_moonstone_uses + 1"],
        [328, "has_higher_magic(Thaumaturgy) and gs_willpower >= 2"],
        [355, "{phinomel_pods > 0:"],
        [355, "~ gs_cs = gs_cs + 1"],
        [355, "~ phinomel_pods = phinomel_pods - 1"],
        [355, "- (pool355_loop)"],
        [355, "+ [Leave the pool.] **Leave the pool.**<br> -> sect359"],
        [355, "~ backpack_items -= PhinomelPod"],
        [11, "~ phinomel_pods = phinomel_pods + 1"],
        [16, "~ phinomel_pods = phinomel_pods + 1"],
        [40, "~ phinomel_pods = phinomel_pods + 1"],
        [347, "has_magic(Elementalism) and tarama_seeds > 0"],
        [347, "has_higher_magic(Physiurgy) and tarama_seeds > 0"],
        [347, "~ tarama_seeds = tarama_seeds - 1"],
        [347, "~ special_items -= TaramaSeed"],
        [358, "+ {tarama_seeds > 0} [Use a Tarama Seed.]"],
        [358, "~ tarama_seeds = tarama_seeds - 1"],
        [331, "~ tarama_seeds = tarama_seeds + 2"],
        [336, "~ tarama_seeds = tarama_seeds + 2"],
        [203, "has_higher_magic(Thaumaturgy)} [Make yourself invulnerable to physical attack.]"],
        [81, "has_higher_magic(Visionary)"],
        [19, "has_higher_magic(Thaumaturgy) and gs_willpower >= 4"],
        [19, "~ gs_protection = 1"],
        [91, "~ gs_protection = 1"],
        [161, "~ gs_ignore_end_loss = 1"],
        [184, "~ gs_ignore_end_loss = 1"],
        [233, "~ gs_ignore_end_loss = 1"],
        [25, "~ gs_side_weapon = 1"],
        [25, "~ special_items += Spear"],
        [29, "~ gs_side_weapon = 1"],
        [4, "~ temp total = gs_willpower + gs_end + roll"],
        [4, "{total >= 50:"],
        [4, "{total >= 30 and total < 50:"],
        [4, "{total < 30:"],
        [62, "~ temp total = gs_end + roll"],
        [62, "{total >= 12:"],
        [238, "~ temp total = gs_end + roll"],
        [238, "{total >= 13:"],
        [259, "~ temp total = gs_end + roll"],
        [259, "{total >= 12:"],
        [318, "~ temp total = gs_willpower + gs_end + roll"],
        [318, "{total >= 25:"],
        [170, "has_higher_magic(Thaumaturgy) and gs_willpower >= 1"],
        [170, "(special_items ? MindGem)"],
        [170, "~ spend_willpower(1)"],
        [170, "~ spend_willpower(2)"],
        [38, "~ gs_end = gs_end + 1"],
        [127, "~ gs_end = gs_end - 1"],
        [127, "~ check_death()"],
        [133, "~ spend_willpower(2)"],
        [303, "~ spend_willpower(2)"],
        [304, "~ spend_willpower(2)"],
        [324, "~ spend_willpower(2)"],
        [310, "(gs_end + gs_willpower) > 10"],
        [310, "(gs_end + gs_willpower) <= 10"],
        # Review round (decisions.log (k)): combat modifiers and
        # pre-combat losses, timed/one-round combats, evasion
        # condition/window/pre-combat restructure, floored or
        # deliberately unfloored legs, exact state partitions,
        # stallion state, sect12 fail leg, body-cost amounts.
        [87, "~ temp_cs_mod = -2"],
        [235, "~ temp_cs_mod = -2"],
        [72, "~ gs_end = gs_end - 3"],
        [87, "~ gs_end = gs_end - 3"],
        [111, "~ combat_round_limit = 1"],
        [111, "~ gs_combat_ignore_if_outdamaged = 1"],
        [152, "~ gs_combat_ignore_if_outdamaged = 1"],
        [202, "~ gs_combat_ignore_if_outdamaged = 1"],
        [226, "~ gs_combat_ignore_if_outdamaged = 1"],
        [235, "~ gs_combat_ignore_if_outdamaged = 1"],
        [244, "~ gs_combat_ignore_if_outdamaged = 1"],
        [317, "~ gs_combat_ignore_if_outdamaged = 1"],
        [269, "~ combat_round_limit = 1"],
        [269, 'combat_result == "win" and combat_rounds <= 1'],
        [269, 'combat_result == "survived"'],
        [265, "~ combat_round_limit = 3"],
        [265, "~ combat_win_at_limit = 0"],
        [265, 'combat_result == "win" and combat_rounds <= 3'],
        [270, "~ combat_round_limit = 4"],
        [270, 'combat_result == "win" and combat_rounds <= 4'],
        [302, 'combat_result == "win" and combat_rounds <= 3'],
        [302, 'combat_result == "win" and combat_rounds >= 4'],
        [28, "~ gs_combat_evasion_cond = 1"],
        [123, "~ gs_combat_evasion_last_round = 2"],
        [216, "- (fight_216)"],
        [216, "[Evade combat now.]"],
        [170, "{has_higher_magic(Telergy) and gs_willpower >= 2}"],
        [9, "{has_magic(Enchantment) and gs_willpower >= 1}"],
        [9, "{has_higher_magic(Telergy) and gs_willpower >= 2}"],
        [242, "{gs_willpower >= 2}"],
        [212, "{gs_willpower >= 2}"],
        [261, "{gs_willpower >= 2}"],
        [81, "{has_higher_magic(Visionary) and gs_willpower >= 2}"],
        [203, "{has_higher_magic(Thaumaturgy)} [Levitate.]"],
        [183, "{gs_willpower >= 2} [Attack the demons standing.]"],
        [14, "{gs_moonstone_in_backpack == 0}"],
        [14, "{gs_moonstone_in_backpack != 0}"],
        [257, "{gs_moonstone_in_backpack == 0}"],
        [312, "not (magicks ? Alchemy) and not (higher_magicks ? Theurgy)"],
        [86, "not (((magicks ? Elementalism) and gs_willpower >= 1)"],
        [280, "not (((magicks ? Elementalism) and gs_willpower >= 1)"],
        [353, "not (((magicks ? Elementalism) and gs_willpower >= 1)"],
        [86, "[Use Elementalism.]"],
        [86, "[Use Physiurgy.]"],
        [86, "[Use Thaumaturgy.]"],
        [280, "[Use Elementalism.]"],
        [280, "[Use Physiurgy.]"],
        [280, "[Use Thaumaturgy.]"],
        [353, "[Use Elementalism.]"],
        [353, "[Use Physiurgy.]"],
        [353, "[Use Thaumaturgy.]"],
        [204, "{gs_protection == 0}"],
        [272, "~ gs_stallion_dead = 1"],
        [17, "gs_stallion_dead == 0"],
        [17, "gs_stallion_dead != 0"],
        [186, "gs_stallion_dead != 0"],
        [12, "- (fail12)"],
        [12, "[You are unable to teleport.]"],
        [21, "~ spend_willpower(2)"],
        [111, "~ spend_willpower(2)"],
        [177, "~ spend_willpower(2)"],
        [317, "~ spend_willpower(2)"],
        [25, "[Take the Water Bottle.]"],
        [29, "[Take the Battle Horn.]"],
        [331, "[Take the Mustow Potion.]"],
        # Review round 2 (decisions.log (l)): sect225 floor
        # removed, door legs floored at sect295 minimum cost,
        # pre-combat blast/wound costs, Phinomel projected gate,
        # sect34 pouch offers, sect237 clear, label fixes, RNT
        # modifier prose at 148/255, sect360 epilogue marker.
        [225, "{has_higher_magic(Thaumaturgy)} [Try to teleport yourself to the other side of the doors.]"],
        [18, "{has_higher_magic(Thaumaturgy) and gs_willpower >= 1}"],
        [208, "{has_higher_magic(Thaumaturgy) and gs_willpower >= 1}"],
        [221, "~ spend_willpower(2)"],
        [288, "~ spend_willpower(2)"],
        [11, "phinomel_pods == 3"],
        [34, "[Take the Zakutsk Flower.]"],
        [34, "[Take the Demeril Root.]"],
        [237, "~ gs_necro_incantation = 0"],
        [15, "[Prefer not to use Theurgy, Thaumaturgy, or Necromancy.]"],
        [19, "[Create a spell of invulnerability (4 WILLPOWER).]"],
        [265, "[Do not continue the combat after three rounds.]"],
        [270, "[Do not continue the combat after four rounds.]"],
        [161, "[You and the winged demon are still alive after one round of combat.]"],
        [184, "[You and the Winged Demon are still alive after one round of combat.]"],
        [302, "[Win the combat in four rounds or more.]"],
        [148, "Silver Charm of Jnana the Wise, add 1 to this number"],
        [255, "Magic Talisman of the Shianti, add 2 to the number you have picked"],
        [360, "// P2: epilogue (enrich_p2 review round 2)"],
    ],
    "knot_asserts_ordered": [
        [104, "~ gs_protection = 0", "+ {gs_willpower >= 2}"],
        [112, "+ {gs_willpower < 1} [Pay shortfall with ENDURANCE.]", "~ pay_shortfall_with_end(1)"],
        [355, "~ gs_cs = gs_cs + 1", "~ phinomel_pods = phinomel_pods - 1"],
        [170, "{has_higher_magic(Thaumaturgy):", "~ spend_willpower(1)"],
        [12, "(backpack_items ? Moonstone) and gs_willpower >= 4", "~ gs_moonstone_uses = gs_moonstone_uses + 1"],
        [161, "{gs_protection != 0:", "-> combat("],
        [347, "+ {has_magic(Elementalism) and tarama_seeds > 0} [Use a Tarama Seed.]", "~ tarama_seeds = tarama_seeds - 1"],
        [111, "~ spend_willpower(2)", "-> combat("],
        [221, "~ spend_willpower(2)", "-> combat("],
        [288, "~ spend_willpower(2)", "-> combat("],
        [317, "~ spend_willpower(2)", "-> combat("],
        [72, "~ gs_end = gs_end - 3", "-> combat("],
        [87, "~ gs_end = gs_end - 3", "-> combat("],
    ],
    # Creation/veteran tunnel pins in rules.ink (Phase 1 final):
    # fixed fresh scores, the veteran formulas and stepper bounds,
    # the Higher pick writes, and the Moonstone location writes.
    "rules_asserts": [
        "~ gs_cs = rnt_cs + 10",
        "~ gs_willpower = 50",
        "~ gs_end = 30",
        "~ gs_end_max = gs_end",
        "~ meals = 4",
        "~ meals = gs_vet_meals",
        "+ {gs_vet_meals < 8}",
        "+ {gs_vet_meals > 0}",
        "~ gs_vet_cs = 15",
        "+ {gs_vet_cs < 19}",
        "+ {gs_vet_cs > 10}",
        "+ {gs_vet_will_carry < 40}",
        "+ {gs_vet_will_carry > -20}",
        "~ gs_willpower = 50 + gs_vet_will_carry",
        "+ {gs_vet_end_carry < 29}",
        "+ {gs_vet_end_carry > 1}",
        "~ gs_end = 30 + gs_vet_end_carry",
        "~ gs_cs = gs_vet_cs",
        "~ gs_cs = roll_rnt() + 10",
        "~ higher_magicks += Thaumaturgy",
        "~ higher_magicks += Telergy",
        "~ higher_magicks += Physiurgy",
        "~ higher_magicks += Theurgy",
        "~ higher_magicks += Visionary",
        "~ higher_magicks += Necromancy",
        "LIST_COUNT(higher_magicks) < 5 and not (higher_magicks ? Thaumaturgy)",
        "+ {backpack_count() < 8} [Carry the Moonstone in your Backpack.]",
        "~ gs_moonstone_in_backpack = 1",
        "~ gs_moonstone_in_backpack = 0",
        "~ gs_moonstone_held = 1",
        "Backpack full",
        "~ has_herb_pouch = 1",
        "herb_pouch_items ? ZakutskFlower:",
        "herb_pouch_items ? DemerilRoot:",
    ],
    "rules_asserts_ordered": [
        ["~ gs_vet_sixth_alchemy = 1", "~ herb_pouch_items += Saltpetre"],
        ["~ gs_vet_theurgy_new = 1", "~ herb_pouch_items += Saltpetre"],
        ["+ [Leave the Wizard's Staff.]", "~ staff_lost = 1"],
    ],
    "choice_asserts": [
        [347, 338, "Use a Tarama Seed."],
        [358, 157, "Use a Tarama Seed."],
        [12, 39, "gs_moonstone_uses"],
        [310, 5, "(gs_end + gs_willpower) > 10"],
        [310, 2, "(gs_end + gs_willpower) <= 10"],
    ],
    # Stat-total RNT shapes (Phase 3 measured): the roll is added
    # to gs_end and/or gs_willpower and the total is thresholded,
    # so the roll-only partition parsers cannot enumerate them.
    # Sect 4 is three-band on (willpower + endurance + roll);
    # 62/238/259 are two-band on (endurance + roll); 318 is
    # two-band on (willpower + endurance + roll). Thresholds and
    # formulas are pinned by knot_asserts above (Book 3 precedent).
    "rnt_mix_skip": [4, 62, 238, 259, 318],
    "rnt_bespoke_skip": [],
    # Prose restatements of inbound-coded mechanics (Phase 3
    # measured, sect-specific): 157 (cost coded at 358: spend 1
    # leg / free Tarama leg), 165 (conditional Sorcery 2 /
    # Thaumaturgy 1 costs coded at 170 with the MindGem gate),
    # 332 and 338 (costs coded at 347: spend legs plus free
    # Tarama legs). The body text restates the paid-route cost;
    # no second charge is coded at the target.
    "mech_untodoed_allow": [157, 165, 332, 338],
    # Gated-choice census measured Phase 3 on final chunks
    # (80 knots carry a conditioned choice; includes sect310
    # sum-threshold gates added in Phase 3).
    "expected_gated_count": 80,
    # Media pin re-measured Phase 3 from the drafted chunks:
    # 20 IMAGE markers / 20 PNG files, 0 missing (ill1..ill20).
    # qa_full also fails on any marker whose PNG is missing.
    "expected_image_markers": 20,
    "expected_image_files": 20,
    "readability_fail": True,
    # --- qa_state_bfs ---
    # Strict mode wired, mirroring Books 1-3. The expansion cap
    # mirrors the earlier books' 4,000,000 as headroom; Phase 3
    # records the measured search (the Book 4 preset set is the
    # Lesser x Higher product, see fuzz_preset_pick below).
    "state_bfs_strict": True,
    "state_bfs_max_expansions": 4000000,
    # Shared engine defs/VARs for the BFS model (book-dir relative).
    # The veteran stepper scratch vars are gs_vet_* (gs_ prefix =
    # untracked-stat class), so the veteran creation path in
    # book04/rules.ink does not enter the tracked counter space;
    # no creation_stat_* counters are enabled here (earlier-books
    # precedent; the fixed 50/30 fresh scores are pinned by
    # rules_asserts above instead).
    "toolkit_path": ["../engine/toolkit.ink"],
    # --- Phase 5b-shaped gates (fuzz / montecarlo / diagnostics) ---
    # Grey Star Staff combat model for qa_fuzz + qa_montecarlo.
    "gs_combat_model": True,
    # Legal-character fuzz/BFS presets: fresh creation is
    # choose-5-of-7 Lesser Magicks AND choose-4-of-6 Higher
    # Magicks (21 x 15 = 315 combined presets in qa_state_bfs;
    # qa_fuzz walks the same product). Veteran characters
    # (6 Lesser / 5 Higher) are legal in this book (rules.ink)
    # but the preset vocabulary is the fresh set (earlier-books
    # precedent); veteran-only shapes are pinned by asserts.
    "fuzz_preset_pick": 5,
    "higher_preset_pick": 4,
    # qa_montecarlo GS branch is enabled (earlier-books precedent).
    # Its creation offsets are parsed from rules.ink: CS rolls
    # RNT + 10 while the fixed WILLPOWER 50 / ENDURANCE 30 are
    # recognised as bare literals (shared parser, Phase 1).
    "montecarlo_enabled": True,
    # qa_exploit_cycles strict mode, mirroring Books 1-3.
    "exploit_cycles_strict": True,
    # Sect 295 repick loop: the printed RNT algorithm (repick
    # while the adjusted result is <= 0) is a legitimate reroll
    # cycle -- each iteration re-rolls, and the final cost is set
    # by the last roll, so it cannot be spun for advantage.
    # Cited row: decisions.log entry (k).
    "exploit_cycle_allow": [
        {"sect": 295, "stitch": "roll295_loop", "roll_var": "roll",
         "decision": {"path": "decisions.log", "line": 410}},
    ],
    # qa_signals/qa_gaps signal-vs-code allows (Phase 3 measured):
    # the four nobles-signal sects carry only the adjective use
    # of the signal word (sects 43/201/206/297, incl. the
    # animal/character sense at 206); no currency delta exists
    # at those sects (Phase 2 NOBLES_DROP_SECTS census agrees).
    # No other signal category needs an allow: combat signal-only
    # sects 331/336/355 carry no combat call (pickup/route sects
    # whose signal word is non-combat prose) and are info-only.
    "signal_nocode_allow": {"nobles": [43, 201, 206, 297]},
    # qa_full shop266_stepper guard opt-out, mirroring Books 1-3.
    "shop266_stepper": False,
}

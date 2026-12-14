# QA config for Grey Star Book 1 (data only).
# Complete Book 1 QA config (Phase 5 wired; see decisions.log
# (h)/(i) and the review-round entry (k)). Keys tools/qa/qa_full.py
# indexes directly (cfg[...]) are all present, plus "book".
# "orphan_allow": sects 110 and 342 are unreachable from sect 1 in
# the source graph and are kept as-is (qa_unvisited now requires
# the unreachable set to equal this list exactly).
# "danger_choices"/"notice_texts" stay absent: the book has no
# (Danger!) choices and no notice lines, so those gates are no-ops
# here. "nodigit_scan" stays off (no section_restore healing model
# in this series). Monte Carlo runs the Grey Star Staff branch
# (gs_combat_model), never the legacy sword/shield model.
QA = {
    "book": "01",
    # Sections with no inbound divert in the source graph, kept
    # as-is (no links invented); excluded from orphan/BFS gates.
    "orphan_allow": [110, 342],
    # Choice labels must not print section numbers (internal
    # addressing). Phase 5a: narrowed from a bare-digit ban -- Grey
    # Star printed choice labels legitimately carry stat thresholds
    # and WILLPOWER spends (10 measured sects), so the gate now
    # targets section-reference phrasing only. See decisions.log (h).
    "label_digit_re": r"(?i)\bsection\s+\d+\b|\bsect\.?\s*\d+\b|\b(?:turn|go|move|proceed|head)\s+to\s+\d+\b",
    # Grey Star combat calls are tunnels into combat(...); this also
    # matches any capped variant name if Phase 2 adds one.
    "combat_call_re": r"->\s*combat\w*\(",
    # Capped-combat evasion check: groups are (allow, evade, maximum).
    # No capped variant exists in the engine, so this is inert.
    "capped_re": r'combat_capped\(\s*"[^"]*"\s*,\s*\d+\s*,\s*\d+\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)',
    # Mechanic keywords (case-insensitive in qa_full): the seven Lesser
    # Magicks plus the core stats/items of this series. There is no
    # Healing discipline in Grey Star, so no healing keywords are listed.
    "mech_kw_re": r"endurance|willpower|combat skill|nobles?|meals?|sorcery|enchantment|elementalism|alchemy|prophecy|psychomancy|evocation|random number|\bstaff\b",
    # Ink code tokens that show a mechanic was actually coded; a knot
    # carrying one is not flagged as prose-only mechanics by qa_full.
    # Phase 5a: extended with the Phase 4b item/counter tokens the
    # enrich passes actually emit (item LISTs, dose/seed counters,
    # confiscation flags, scratch vars) so coded sects are not
    # flagged for carrying only those tokens.
    # Review round 2: lit_torch (sect 284), evocation_attempted
    # (sects 172/211/250), combat_rounds (sect 272) tokens added.
    "mech_code_re": r"gs_cs|gs_end|gs_willpower|\bnobles\b|\bmeals\b|magicks|has_magic|roll_rnt\(|spend_willpower|require_meal|check_death|add_nobles|take_nobles|combat\(|has_staff|has_dagger|has_laumspur|has_herb_pouch|tarama_seeds|laumspur_doses|pouch_laumspur_doses|empty_vials|backpack_items|herb_pouch_items|special_items|backpack_count\(|herb_pouch_count\(|staff_lost|backpack_lost|has_talisman|temp_cs_mod|p2_ate_meal|p2_paid_nobles|lit_torch|evocation_attempted|combat_rounds|seized_nobles|gs_kazim_stone|najin_rounds|combat_round_limit|gs_side_weapon",
    # Measured structural fingerprints (Phase 5a, from generated
    # chunks): 26 combat knots / 34 combat blocks, 2 RNT knots.
    "expected_combat_knots": 26,
    "expected_combat_blocks": 34,
    "expected_rnt_knots": 2,
    "expected_combat_list": [99, 101, 117, 120, 133, 149, 154, 189, 197, 203, 205, 224, 231, 243, 246, 255, 259, 260, 265, 272, 281, 284, 308, 309, 321, 337],
    "expected_rnt_list": [49, 286],
    # Media census: 36 IMAGE markers, 30 unique PNG files (19 ill +
    # 11 small; ill20.png unused in sects).
    "expected_image_markers": 36,
    "expected_image_files": 30,
    # Review round 3 fingerprints/assertions (qa_full gates):
    # terminals are exempt from orphan/unreachable gates, so the
    # exact terminal set is pinned; combat params fingerprint every
    # call's (enemy CS, enemy END, allow_evasion, after_rounds,
    # immune) tuple; the CRT hash pins engine/crt.ink bytes (update
    # only after re-verifying against the printed table).
    "expected_terminals": [9, 14, 17, 20, 63, 67, 69, 92, 103, 122, 138, 155, 173, 177, 207, 216, 220, 225, 237, 262, 299, 306, 312, 315, 316, 317, 318, 324, 350],
    "expected_combat_params": {"99": [[25, 32, 0, 0, 0]], "101": [[10, 10, 0, 0, 0], [9, 10, 0, 0, 0], [10, 10, 0, 0, 0], [7, 9, 0, 0, 0], [8, 10, 0, 0, 0], [10, 12, 0, 0, 0], [9, 9, 0, 0, 0], [11, 9, 0, 0, 0], [10, 9, 0, 0, 0]], "117": [[15, 25, 0, 0, 0]], "120": [[25, 30, 0, 0, 0]], "133": [[10, 12, 1, 2, 0]], "149": [[25, 30, 0, 0, 0]], "154": [[15, 18, 1, 1, 0]], "189": [[25, 26, 0, 0, 0]], "197": [[15, 10, 0, 0, 0]], "203": [[15, 18, 0, 0, 0]], "205": [[11, 15, 1, 0, 0]], "224": [[13, 20, 0, 0, 0]], "231": [[12, 30, 0, 0, 0]], "243": [[8, 14, 0, 0, 0]], "246": [[14, 10, 0, 0, 0]], "255": [[15, 25, 0, 0, 0]], "259": [[28, 30, 0, 0, 0]], "260": [[18, 20, 0, 0, 0]], "265": [[14, 18, 0, 0, 0]], "272": [[20, 15, 0, 0, 0]], "281": [[15, 30, 0, 0, 0]], "284": [[20, 25, 0, 0, 0]], "308": [[20, 19, 0, 0, 0]], "309": [[12, 16, 1, 0, 0]], "321": [[8, 10, 1, 0, 0]], "337": [[14, 18, 0, 0, 0]]},
    "expected_crt_sha256": "5dda3f90dc3e91c5302ef5475af48f9932ec15a8a4af136b08db87a12c103d56",
    # Directed assertions (review round 3): [sect, substring that
    # must appear in the knot] and [sect, target, substring that
    # must appear within 16 lines above a divert to the target].
    # These cover the (k)/(l)/(m) gate-fix sects that the BFS/fuzz
    # UNKNOWN-traversable models cannot regress-test.
    "knot_asserts": [
        [101, 'combat_result == "survived"'],
        [101, "~ najin_rounds = najin_rounds + combat_rounds"],
        [120, "~ combat_round_limit = 3"],
        [120, "~ temp_cs_mod = 3"],
        [149, "~ combat_round_limit = 4"],
        [149, "~ gs_combat_drain_will = 1"],
        [149, "~ gs_combat_drain_end = 2"],
        [281, "~ combat_round_limit = 1"],
        [281, "~ temp_cs_mod = -1"],
        [133, "~ seized_nobles = nobles"],
        [71, "seized_nobles + 10"],
        [160, "pouch_laumspur_doses = pouch_laumspur_doses - 1"],
        [98, "~ lit_torch = 1"],
        [91, "// P5: body stat effects"],
        [16, "no Nobles paid"],
        [49, "roll <= 6"],
        [49, "special_items ? SilverCharm"],
        [49, "gs_willpower > 10"],
        [286, "has_magic(Psychomancy)"],
        [286, "roll == 0 or roll == 2 or roll == 4 or roll == 6 or roll == 8"],
        [272, "combat_rounds <= 3"],
        [350, "// P10: split long"],
        [15, "gs_end + (gs_end / 2)"],
        [15, "gs_willpower + (gs_willpower / 2)"],
        [109, "spend_willpower(4)"],
        # Final review: sect 114 entry spend is unconditional
        # (not a choice-body shortfall site); see decisions.log (q).
        [114, "~ spend_willpower(2)"],
    ],
    "choice_asserts": [
        [150, 348, "gs_willpower > 0 or has_talisman"],
        [150, 237, "gs_willpower <= 0 and has_talisman == 0"],
        [10, 51, "gs_kazim_stone != 0"],
        [10, 90, "gs_kazim_stone == 0"],
        [178, 160, "laumspur_doses > 0"],
        [176, 153, "GaolersKeys"],
        [65, 72, "YabariOintment"],
        [65, 83, "not (herb_pouch_items ? YabariOintment)"],
        [292, 346, "(special_items ? Amulet)"],
        [292, 199, "not (special_items ? Amulet)"],
        [34, 133, "nobles > 0"],
        [22, 334, "gs_willpower >= 1"],
        [91, 141, "gs_willpower >= 1"],
        [142, 286, "GaolersKeys"],
        [284, 207, "lit_torch"],
        [272, 322, "combat_rounds <= 3"],
        [25, 77, "KazimStone"],
    ],
    # Sect 286 is a bespoke RNT shape the generic <= partition parser
    # cannot express: a has_magic(Psychomancy) bypass leg plus a
    # parity (even/odd) roll_rnt split. Targets unchanged; see
    # decisions.log (h).
    "rnt_bespoke_skip": [286],
    # Sect 21: digit+keyword prose hit is a companion's own purchase
    # price; no player nobles change (Phase 4b verdict). See
    # decisions.log (g)/(h).
    "mech_untodoed_allow": [21],
    # Measured gated-choice census (qa_full token scan), Phase 5a;
    # re-measured 28 in review round 2 (sects 38/58 gained gated
    # Store choices); re-measured 56 in review round 3 (qa_full
    # token list now includes the Grey Star gate tokens, and the
    # round-3 possession gates added gated knots). FAIL pin in
    # qa_full (promoted from INFO warn; kept accurate);
    # re-measured 57 for the sect 183 shop menu (decisions.log (s):
    # its Buy choices carry nobles>=/item/herb-pouch gate tokens).
    "expected_gated_count": 57,
    # --- qa_state_bfs (Phase 5a) ---
    # Strict mode wired (review round (k)): the pipeline run exits 1
    # on any unallowed graph-only section.
    "state_bfs_strict": True,
    # Review round 3: measured search is 2,388,747 expansions
    # (~25s), past the 1,000,000 default cap; strict mode fails on
    # capped runs, so the cap lets it finish (with headroom).
    "state_bfs_max_expansions": 4000000,
    # Shared engine defs/VARs for the BFS model (book-dir relative).
    "toolkit_path": ["../engine/toolkit.ink"],
    # Creation stat ranges (printed creation: CS 10-19, WILLPOWER=
    # ENDURANCE 20-29 with END capped at its start) are NOT enabled
    # as BFS counters for Book 1: modelling gs_willpower alone blew
    # past the 6,000,000-expansion cap (measured, Phase 5a), so
    # gs_* conditions stay UNKNOWN/traversable (sound may-reach).
    # qa_state_bfs still accepts creation_stat_vars/corners/
    # counter_cap_overrides keys if a later phase enables them.
    # --- Phase 5b (fuzz / montecarlo / diagnostics) ---
    # Grey Star Staff combat model for qa_fuzz + qa_montecarlo:
    # 6-arg combat(foe,cs,end,allow_evasion,after_rounds,immune),
    # WILLPOWER spends 1..5 scale enemy loss, CS-6 without WILLPOWER.
    "gs_combat_model": True,
    # Legal-character fuzz presets only: every choose-5-of-7 Lesser
    # Magick combination (21). Empty/singleton sets are not legal
    # characters (see decisions.log (i)).
    "fuzz_preset_pick": 5,
    # qa_montecarlo GS branch is enabled (see decisions.log (i)).
    "montecarlo_enabled": True,
    # qa_exploit_cycles strict mode by default for this book.
    "exploit_cycles_strict": True,
    # qa_signals signal-vs-code allows (Phase 5b, measured): both are
    # documented flavour mentions with no player nobles change
    # (decisions.log (g): sect 21 companion purchase, sect 252
    # noble-piece explanation). 21 also in mech_untodoed_allow.
    "signal_nocode_allow": {"nobles": [21, 252]},
}

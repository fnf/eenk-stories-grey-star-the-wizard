# QA config for Grey Star Book 1 (data only).
# Phase 1 minimal config: only the keys tools/qa/qa_full.py indexes
# directly (cfg[...]) plus "book", which qa_full uses to name the main
# file. Every other qa_full key has a safe .get default, so they stay
# absent until Phase 5 completes this config (expected counts/lists,
# danger/notice lists, montecarlo wiring with the sword/shield checks
# disabled for this Staff-only series, and so on).
# Phase 4b: "orphan_allow" added (sects 110 and 342 are unreachable
# from sect 1 in the source graph and are kept as-is; both
# qa_full.py and qa_state_bfs.py read cfg.get("orphan_allow")).
# Phase 5a: completed for qa_full / qa_state_bfs (see decisions.log
# (h)). Expected combat/RNT fingerprints are measured from the
# generated chunks. "danger_choices"/"notice_texts" stay absent: the
# book has no (Danger!) choices and no LW-style notice lines, so
# those gates are no-ops here. "nodigit_scan" stays off (no
# section_restore healing model in this series).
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
    # No capped variant exists in the Phase 1 engine, so this is inert
    # until Phase 2/5 wire capped combat for this book.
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
    "mech_code_re": r"gs_cs|gs_end|gs_willpower|\bnobles\b|\bmeals\b|magicks|has_magic|roll_rnt\(|spend_willpower|require_meal|check_death|add_nobles|take_nobles|combat\(|has_staff|has_dagger|has_laumspur|has_herb_pouch|tarama_seeds|laumspur_doses|empty_vials|backpack_items|herb_pouch_items|special_items|backpack_count\(|herb_pouch_count\(|staff_lost|backpack_lost|has_talisman|temp_cs_mod|p2_ate_meal|p2_paid_nobles",
    # Measured structural fingerprints (Phase 5a, from generated
    # chunks): 26 combat knots / 34 combat blocks, 2 RNT knots.
    "expected_combat_knots": 26,
    "expected_combat_blocks": 34,
    "expected_rnt_knots": 2,
    "expected_combat_list": [99, 101, 117, 120, 133, 149, 154, 189, 197, 203, 205, 224, 231, 243, 246, 255, 259, 260, 265, 272, 281, 284, 308, 309, 321, 337],
    "expected_rnt_list": [49, 286],
    # Sect 286 is a bespoke RNT shape the generic <= partition parser
    # cannot express: a has_magic(Psychomancy) bypass leg plus a
    # parity (even/odd) roll_rnt split. Targets unchanged; see
    # decisions.log (h).
    "rnt_bespoke_skip": [286],
    # Sect 21: digit+keyword prose hit is a companion's own purchase
    # price; no player nobles change (Phase 4b verdict). See
    # decisions.log (g)/(h).
    "mech_untodoed_allow": [21],
    # Measured gated-choice census (qa_full token scan), Phase 5a.
    "expected_gated_count": 26,
    # --- qa_state_bfs (Phase 5a) ---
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

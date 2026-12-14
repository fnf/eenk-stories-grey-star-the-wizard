// toolkit.ink - Grey Star shared engine core (Ink 1.1, inkcpp).
// Original engine code for this repo only; no external prose.
// Usage: mains INCLUDE engine/crt.ink + engine/toolkit.ink (both, in that
// order) + bookXX/rules.ink. inklecate resolves INCLUDE relative to the
// main file, so toolkit cannot pull crt itself.
//
// Mechanics encoded here are the series-level summary (verify against each
// book's printed rules before gating):
//   CS = RNT + 10, ENDURANCE = RNT + 20, WILLPOWER = RNT + 20
//   (War of the Wizards: WILLPOWER fixed 50, ENDURANCE 30, CS still
//   RNT + 10; see book04/rules.ink)
//   choose 5 of 7 Lesser Magicks (War of the Wizards fresh: also
//   choose 4 of 6 Higher Magicks, kept in the separate
//   HigherMagicks LIST below -- never merged into LesserMagicks, as
//   Higher-gated sections check both lists); Wizard's Staff is
//   automatic (only weapon)
//   Staff combat: each round choose a WILLPOWER spend (menu capped at 5,
//   see the combat tunnel below); enemy ENDURANCE loss = CRT table value
//   x WILLPOWER spent that round; Grey Star loss is the unscaled value
//   no Staff magic (WILLPOWER <= 0 or Staff lost): CS - 6, unscaled loss
//   Jewelled Dagger (when carried): an extra per-round weapon choice,
//   CS + 1, no WILLPOWER spend, unscaled loss (see decisions.log (b))
//   no Healing discipline (potions/magic restore); uneaten Meal = -3 END,
//   with no wilderness exemption in Book 1 (see require_meal below)
//   currency is Nobles (see decisions.log (c))
//   WILLPOWER may exceed its starting value and may go negative;
//   at <= 0 no magic can be cast. Mandated-spell shortfall offers BOTH
//   printed paths: plain subtraction (may go negative), or paying the
//   shortfall with ENDURANCE at 2 END per point lacking, clamped so
//   END never falls below 1 from this payment (ruling (a2), superseding
//   (a) series-wide; see spend_willpower / pay_shortfall_with_end below).

// ---------- State ----------
VAR gs_cs = 0
VAR gs_end = 0
VAR gs_end_max = 0
VAR gs_willpower = 0
VAR gs_dead = 0

LIST LesserMagicks = Sorcery, Enchantment, Elementalism, Alchemy, Prophecy, Psychomancy, Evocation
VAR magicks = ()

// Higher Magicks (War of the Wizards only; empty in Books 1-3).
// Separate LIST from LesserMagicks on purpose: a Higher pick must
// never satisfy a Lesser has_magic() gate and vice versa. Spelling
// follows the Book 4 printed rules (see book04/decisions.log).
LIST HigherMagicks = Thaumaturgy, Telergy, Physiurgy, Theurgy, Visionary, Necromancy
VAR higher_magicks = ()

VAR nobles = 0
VAR meals = 0
VAR combat_result = "" // "win" | "dead" | "evaded" | "survived" (round limit)
VAR combat_rounds = 0 // rounds fought in the last combat (sect 272 routing)
// Round limit for the next combat (0 = none), set/cleared by enrich
// around the tunnel call (printed "still alive after N rounds" and
// "fight only N round(s)" exits; review round 3). Cleared by combat()
// on every return so a stale limit can never leak into a later fight.
VAR combat_round_limit = 0
// Win-at-limit for the next combat (0 = survived takes precedence,
// the Book 1 "still alive after N rounds" exits; 1 = a kill in the
// limit round takes the win leg, the Book 2 "win in N rounds or
// less / lasts more than N rounds" partition). Set/cleared by
// enrich around the tunnel call; cleared by combat() on return.
VAR combat_win_at_limit = 0
// Ignore-first-round for the next combat (1 = ENDURANCE lost in
// round 1 is ignored; Book 2 sect 99 surprise attack). Set/cleared
// by enrich around the tunnel call; cleared by combat() on return.
VAR combat_ignore_first = 0
// Ignore-all-rounds ENDURANCE loss for the next combat (1 = every
// round's Grey Star loss is disregarded; Book 3 sect 97 door fight,
// printed disregard rule). Set by enrich around the tunnel call;
// cleared by combat() on every return exit, like the caps above.
// The gs_ prefix keeps it in the BFS untracked-stat class.
VAR gs_ignore_end_loss = 0
// Conditional-loss and evasion-window flags for the next combat
// (Book 4 review round; gs_ prefix keeps them in the BFS
// untracked-stat class). gs_combat_ignore_if_outdamaged = 1 makes
// the round's Grey Star ENDURANCE loss void when the enemy loss
// (scaled) exceeds it (printed one-round combats). gs_combat_evasion_cond
// = 1 offers evasion only when the first round's Grey Star loss was
// smaller than the enemy loss (stored in the gs_combat_first_*
// counters at round 1). gs_combat_evasion_last_round > 0 stops the
// evasion offer after that round number. Set/cleared by enrich
// around the tunnel call; cleared by combat() on every return exit,
// like the caps above.
VAR gs_combat_ignore_if_outdamaged = 0
VAR gs_combat_evasion_cond = 0
VAR gs_combat_evasion_last_round = 0
// Per-round drain for the next combat (Book 1 sect 149 Kleasa:
// printed 1 WILLPOWER + 2 ENDURANCE per round, 1 ENDURANCE with a
// Sorcery shield; set by enrich around the tunnel call, applied in
// resolve_round while Grey Star lives, cleared on every return exit
// like the caps above; gs_ prefix = BFS untracked-stat class).
VAR gs_combat_drain_will = 0
VAR gs_combat_drain_end = 0
VAR gs_combat_first_gloss = 0
VAR gs_combat_first_eloss = 0
VAR last_rnt = 0

// Shared combat state. staff_lost is set by sections that take the Staff;
// has_dagger is set by character creation (book01/rules.ink gift choice,
// which keeps setting the flag here; it is declared only here).
VAR staff_lost = 0
VAR has_dagger = 0
// Mirrors OtherWeapon LIST possession (set/cleared by enrich pickup
// and removal code alongside the LIST writes); with has_dagger it
// decides the -6 vs -8 no-Staff penalty in combat(). The gs_ prefix
// keeps it in the BFS untracked-stat class (like gs_cs), so it does
// not multiply the qa_state_bfs search as a tracked flag would
// (review round 3, measured).
VAR gs_side_weapon = 0

// Temporary Combat Skill modifier for the current combat only
// (Phase 4a enrich_p1): set before a combat tunnel call and cleared
// right after it returns. temp_cs_mod_rounds = 0 means the modifier
// applies for the whole combat; a positive value limits it to that
// many opening rounds. Consumed in combat() below (eff_base).
VAR temp_cs_mod = 0
VAR temp_cs_mod_rounds = 0

// Per-book gear/items lists live in bookXX/rules.ink (series has no
// fixed backpack/special-item lists equivalent to draft-era defaults).
// TODO(GS-GEAR-01): define the book 1 item LISTs in rules.ink.

// ---------- RNG ----------
=== function roll_rnt() ===
~ return RANDOM(0, 9)

// ---------- Magicks ----------
=== function has_magic(m) ===
~ return magicks ? m

=== function has_higher_magic(m) ===
~ return higher_magicks ? m

=== function can_cast() ===
~ return gs_willpower > 0

=== function spend_willpower(n) ===
// Deduct n WILLPOWER (may go negative; <= 0 blocks further casting).
// Mandated spells may use this plain path (ruling (a2), decisions.log):
// when a mandated cast exceeds current WILLPOWER and the player chooses
// subtraction, subtract the full amount, even below zero. The alternative
// ENDURANCE payment is pay_shortfall_with_end below; enrich passes offer
// both choices at mandated sites (choice-gated, same divert target).
~ gs_willpower = gs_willpower - n

=== function pay_shortfall_with_end(cost) ===
// Pay a mandated-cast WILLPOWER shortfall with ENDURANCE (ruling (a2)).
// Contract: the caller has choice-gated gs_willpower < cost and the
// player chose the ENDURANCE payment. shortfall = cost - gs_willpower;
// WILLPOWER is set to 0 and ENDURANCE drops by 2 per point lacking,
// clamped to a minimum of 1 (the player is never forced to die by this
// payment; the printed <= 0 death outcome is superseded by the clamp).
// Mutation only: loud lines (amounts, clamp note) are emitted by the
// call site. A call with gs_willpower >= cost is a no-op (defensive).
~ temp shortfall = cost - gs_willpower
{ shortfall > 0:
    ~ gs_willpower = 0
    ~ gs_end = gs_end - (2 * shortfall)
    { gs_end < 1:
        ~ gs_end = 1
    }
}

// ---------- Death / meals / nobles ----------
=== function check_death() ===
{ gs_end <= 0:
    ~ gs_dead = 1
}

=== function require_meal() ===
// Eating consumes 1 meal; going without costs 3 END. Book 1 gives no
// wilderness exemption: being instructed to eat with no meal costs the
// same 3 END anywhere, so this takes no wilderness argument.
{ meals > 0:
    ~ meals = meals - 1
- else:
    ~ gs_end = gs_end - 3
}
~ check_death()

=== function add_nobles(n) ===
~ nobles = nobles + n

=== function take_nobles(n) ===
{ nobles >= n:
    ~ nobles = nobles - n
    ~ return 1
- else:
    ~ return 0
}

// ---------- Combat (Wizard's Staff) ----------
=== combat(foe_name, enemy_cs, enemy_end, allow_evasion, after_rounds, immune_mb) ===
// Tunnel knot. Call exactly as draft emits (6 positional args):
//   -> combat("Name", enemy_cs, enemy_end, allow, rounds, immune) ->
// Param notes:
//   foe_name is used only in the loud entry header below.
//   allow_evasion: draft marks 1 when the section allows evasion.
//   after_rounds: the draft evade_rounds value (0 = anytime, as the
//     section text states). Evasion is offered only in a round AFTER
//     after_rounds rounds have been fought (combat_round >
//     after_rounds), per the printed evasion rule (a round must
//     already have been engaged) and the section wording ("evade
//     after N rounds"); review round 3 fixes the round-1 offer at
//     after_rounds = 1. combat_round_limit (global, set by enrich)
//     is separate: reaching it alive ends the fight "survived".
//   immune_mb: legacy param kept for draft-call compatibility. There is
//     no Mindblast in Grey Star (the draft regex that fills this yields
//     0), so it is accepted and ignored.
//   Temporary modifiers: eff_base = gs_cs + temp_cs_mod (whole combat,
//     or opening temp_cs_mod_rounds rounds when > 0). Enrich sets and
//     clears these around the tunnel call; they never persist past it.
// Per-round weapon choices (never more than 7 visible, bound is 8):
//   Staff magic spends 1..5 (only spends <= current WILLPOWER; the cap
//   of 5 keeps the per-round menu inside the bound, and repeat spending
//   across rounds covers larger total spends) - CS unchanged, enemy
//   loss x spend, Grey Star loss unscaled.
//   Staff normal (WILLPOWER <= 0 or staff_lost) - CS - 6, no spend, x1.
//     With no weapon at all (staff_lost and neither dagger nor side
//     weapon held) the printed penalty is -8 instead (bare hands).
//   Jewelled Dagger (has_dagger) - CS + 1, no spend, x1. This is an
//   additional per-round choice next to the Staff choices, per the
//   finalized dagger ruling (decisions.log (b)); it does not stack a
//   bonus onto Staff-spend rounds. With the Staff lost the dagger is
//   used alone: -6 no-Staff penalty + 1 bonus = net -5 (printed
//   footnote alternative (a); review round 3).
//   Evade (allow_evasion, from after_rounds as above) - that round is
//   calculated at the usual weapon-modified CS with no spend (the
//   -6/-8 penalties above apply; review round 3); enemy loss is
//   ignored, Grey Star loss still applies (Book 1 evasion rule).
// CRT sentinel 999 (either column) is handled before any scaling:
// enemy 999 = instant kill, Grey Star 999 = death (see crt.ink header).
// Outcome on return is in combat_result: "win" | "dead" | "evaded" |
// "survived" (round limit reached alive; dead takes precedence, and
// survived takes precedence over a same-round win unless
// combat_win_at_limit is set, in which case a kill in the limit
// round takes the win leg).
~ temp foe_end = enemy_end
~ temp combat_round = 0
~ combat_rounds = 0
~ combat_result = ""
~ gs_combat_first_gloss = 0
~ gs_combat_first_eloss = 0
{""}**Combat: {foe_name}.**
- (round_loop)
{ foe_end <= 0:
    ~ combat_result = "win"
    ~ combat_round_limit = 0
    ~ combat_win_at_limit = 0
    ~ combat_ignore_first = 0
    ~ gs_ignore_end_loss = 0
    ~ gs_combat_ignore_if_outdamaged = 0
    ~ gs_combat_evasion_cond = 0
    ~ gs_combat_evasion_last_round = 0
    ~ gs_combat_drain_will = 0
    ~ gs_combat_drain_end = 0
    ->->
}
{ gs_end <= 0:
    ~ combat_result = "dead"
    ~ gs_dead = 1
    ~ combat_round_limit = 0
    ~ combat_win_at_limit = 0
    ~ combat_ignore_first = 0
    ~ gs_ignore_end_loss = 0
    ~ gs_combat_ignore_if_outdamaged = 0
    ~ gs_combat_evasion_cond = 0
    ~ gs_combat_evasion_last_round = 0
    ~ gs_combat_drain_will = 0
    ~ gs_combat_drain_end = 0
    ->->
}
~ combat_round = combat_round + 1
~ combat_rounds = combat_round
~ temp eff_base = gs_cs
{ temp_cs_mod_rounds <= 0 or combat_round <= temp_cs_mod_rounds:
    ~ eff_base = gs_cs + temp_cs_mod
}
~ temp eff_cs = gs_cs
~ temp willpower_spend = 0
~ temp foe_multiplier = 1
~ temp evading = 0
Choose how to fight this round.
+ {not staff_lost and gs_willpower >= 1} [Spend 1 WILLPOWER on the Staff.] **Spend 1 WILLPOWER on the Staff.**
    ~ eff_cs = eff_base
    ~ willpower_spend = 1
    ~ foe_multiplier = 1
+ {not staff_lost and gs_willpower >= 2} [Spend 2 WILLPOWER on the Staff.] **Spend 2 WILLPOWER on the Staff.**
    ~ eff_cs = eff_base
    ~ willpower_spend = 2
    ~ foe_multiplier = 2
+ {not staff_lost and gs_willpower >= 3} [Spend 3 WILLPOWER on the Staff.] **Spend 3 WILLPOWER on the Staff.**
    ~ eff_cs = eff_base
    ~ willpower_spend = 3
    ~ foe_multiplier = 3
+ {not staff_lost and gs_willpower >= 4} [Spend 4 WILLPOWER on the Staff.] **Spend 4 WILLPOWER on the Staff.**
    ~ eff_cs = eff_base
    ~ willpower_spend = 4
    ~ foe_multiplier = 4
+ {not staff_lost and gs_willpower >= 5} [Spend 5 WILLPOWER on the Staff.] **Spend 5 WILLPOWER on the Staff.**
    ~ eff_cs = eff_base
    ~ willpower_spend = 5
    ~ foe_multiplier = 5
+ {staff_lost or gs_willpower <= 0} [Fight without Staff magic.] **Fight without Staff magic.**
    {staff_lost and has_dagger == 0 and gs_side_weapon == 0:
        ~ eff_cs = eff_base - 8
    - else:
        ~ eff_cs = eff_base - 6
    }
    ~ willpower_spend = 0
    ~ foe_multiplier = 1
+ {has_dagger != 0} [Fight with the Jewelled Dagger.] **Fight with the Jewelled Dagger.**
    {staff_lost:
        ~ eff_cs = eff_base - 5
    - else:
        ~ eff_cs = eff_base + 1
    }
    ~ willpower_spend = 0
    ~ foe_multiplier = 1
+ {allow_evasion != 0 and (after_rounds <= 0 or combat_round > after_rounds) and (gs_combat_evasion_last_round <= 0 or combat_round <= gs_combat_evasion_last_round) and (gs_combat_evasion_cond == 0 or (combat_round > 1 and gs_combat_first_gloss < gs_combat_first_eloss))} [Evade combat.] **Evade combat.**
    {staff_lost and has_dagger == 0 and gs_side_weapon == 0:
        ~ eff_cs = eff_base - 8
    - else:
        {staff_lost or gs_willpower <= 0:
            ~ eff_cs = eff_base - 6
        - else:
            ~ eff_cs = eff_base
        }
    }
    ~ willpower_spend = 0
    ~ foe_multiplier = 1
    ~ evading = 1
- (resolve_round)
{ willpower_spend > 0:
    ~ spend_willpower(willpower_spend)
}
~ temp rnt = roll_rnt()
~ last_rnt = rnt
~ temp col = ratio_to_col(eff_cs - enemy_cs)
~ temp eloss_base = crt_enemy_loss(col, rnt)
~ temp eloss_scaled = 0
{ eloss_base >= 999:
    ~ eloss_scaled = 999
- else:
    ~ eloss_scaled = eloss_base * foe_multiplier
}
~ temp gloss_raw = crt_gs_loss(col, rnt)
{ combat_ignore_first != 0 and combat_round == 1:
    ~ gloss_raw = 0
    {""}**First-round ENDURANCE loss ignored.**
}
{ gs_ignore_end_loss != 0 and gloss_raw != 0:
    ~ gloss_raw = 0
}
{ gs_combat_ignore_if_outdamaged != 0 and gloss_raw != 999 and eloss_scaled > gloss_raw:
    ~ gloss_raw = 0
    {""}**Enemy ENDURANCE loss exceeds yours: your loss is ignored.**
}
{combat_round == 1:
    ~ gs_combat_first_gloss = gloss_raw
    ~ gs_combat_first_eloss = eloss_scaled
}
{ gloss_raw >= 999:
    ~ gs_end = 0
- else:
    ~ gs_end = gs_end - gloss_raw
}
{ not evading:
    { eloss_base >= 999:
        ~ foe_end = 0
    - else:
        ~ foe_end = foe_end - eloss_scaled
    }
    { foe_end < 0:
        ~ foe_end = 0
    }
}
{ (gs_combat_drain_will > 0 or gs_combat_drain_end > 0) and gs_end > 0 and gloss_raw < 999:
    ~ gs_willpower = gs_willpower - gs_combat_drain_will
    ~ gs_end = gs_end - gs_combat_drain_end
    {" "}**Combat drain:** WILLPOWER -{gs_combat_drain_will}, ENDURANCE -{gs_combat_drain_end}. WILLPOWER: {gs_willpower}. ENDURANCE: {gs_end}.
}
~ check_death()
{""}**Round {combat_round} result.** RNT {rnt}. Combat Skill used: {eff_cs}.
{ willpower_spend > 0:
    {""}**WILLPOWER spent: {willpower_spend}. WILLPOWER remaining: {gs_willpower}.**
}
{ evading:
    Enemy END loss: ignored this round. Enemy END remaining: {foe_end}.
- else:
    { eloss_base >= 999:
        Enemy END loss: instant kill. Enemy END remaining: 0.
    - else:
        Enemy END loss: {eloss_scaled}. Enemy END remaining: {foe_end}.
    }
}
{ gloss_raw >= 999:
    ENDURANCE loss: fatal. ENDURANCE remaining: 0.
- else:
    ENDURANCE loss: {gloss_raw}. ENDURANCE remaining: {gs_end}.
}
{ gs_end <= 0:
    ~ combat_result = "dead"
    ~ combat_round_limit = 0
    ~ combat_win_at_limit = 0
    ~ combat_ignore_first = 0
    ~ gs_ignore_end_loss = 0
    ~ gs_combat_ignore_if_outdamaged = 0
    ~ gs_combat_evasion_cond = 0
    ~ gs_combat_evasion_last_round = 0
    ~ gs_combat_drain_will = 0
    ~ gs_combat_drain_end = 0
    ->->
}
{ evading:
    ~ combat_result = "evaded"
    ~ combat_round_limit = 0
    ~ combat_win_at_limit = 0
    ~ combat_ignore_first = 0
    ~ gs_ignore_end_loss = 0
    ~ gs_combat_ignore_if_outdamaged = 0
    ~ gs_combat_evasion_cond = 0
    ~ gs_combat_evasion_last_round = 0
    ~ gs_combat_drain_will = 0
    ~ gs_combat_drain_end = 0
    ->->
}
{ combat_win_at_limit != 0 and foe_end <= 0:
    ~ combat_result = "win"
    ~ combat_round_limit = 0
    ~ combat_win_at_limit = 0
    ~ combat_ignore_first = 0
    ~ gs_ignore_end_loss = 0
    ~ gs_combat_ignore_if_outdamaged = 0
    ~ gs_combat_evasion_cond = 0
    ~ gs_combat_evasion_last_round = 0
    ~ gs_combat_drain_will = 0
    ~ gs_combat_drain_end = 0
    ->->
}
{ combat_round_limit > 0 and combat_round >= combat_round_limit:
    ~ combat_result = "survived"
    ~ combat_round_limit = 0
    ~ combat_win_at_limit = 0
    ~ combat_ignore_first = 0
    ~ gs_ignore_end_loss = 0
    ~ gs_combat_ignore_if_outdamaged = 0
    ~ gs_combat_evasion_cond = 0
    ~ gs_combat_evasion_last_round = 0
    ~ gs_combat_drain_will = 0
    ~ gs_combat_drain_end = 0
    ->->
}
{ foe_end <= 0:
    ~ combat_result = "win"
    ~ combat_round_limit = 0
    ~ combat_win_at_limit = 0
    ~ combat_ignore_first = 0
    ~ gs_ignore_end_loss = 0
    ~ gs_combat_ignore_if_outdamaged = 0
    ~ gs_combat_evasion_cond = 0
    ~ gs_combat_evasion_last_round = 0
    ~ gs_combat_drain_will = 0
    ~ gs_combat_drain_end = 0
    ->->
}
-> round_loop

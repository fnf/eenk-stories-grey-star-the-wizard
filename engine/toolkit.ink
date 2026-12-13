// toolkit.ink - Grey Star shared engine core (Ink 1.1, inkcpp).
// Original engine code for this repo only; no external prose.
// Usage: mains INCLUDE engine/crt.ink + engine/toolkit.ink (both, in that
// order) + bookXX/rules.ink. inklecate resolves INCLUDE relative to the
// main file, so toolkit cannot pull crt itself.
//
// Mechanics encoded here are the series-level summary (verify against each
// book's printed rules before gating):
//   CS = RNT + 10, ENDURANCE = RNT + 20, WILLPOWER = RNT + 20
//   (War of the Wizards: WILLPOWER fixed 50, ENDURANCE 30)
//   choose 5 of 7 Lesser Magicks; Wizard's Staff is automatic (only weapon)
//   combat ratio = CS - enemy CS; each Staff round spends >= 1 WILLPOWER;
//   enemy ENDURANCE loss = CRT table value x WILLPOWER spent that round
//   no Healing discipline (potions/magic restore); uneaten Meal = -3 END
//   WILLPOWER may exceed its starting value and may go negative;
//   at <= 0 no magic can be cast. TODO(GS-COMBAT-01): confirm the exact
//   mandated-spell shortfall rule (summary: 2 END per WILLPOWER lacking)
//   against Book 1 and encode it in spend_willpower before gating.

// ---------- State ----------
VAR gs_cs = 0
VAR gs_end = 0
VAR gs_end_max = 0
VAR gs_willpower = 0
VAR gs_dead = 0

LIST LesserMagicks = Sorcery, Enchantment, Elementalism, Alchemy, Prophecy, Psychomancy, Evocation
VAR magicks = ()

VAR gold = 0
VAR meals = 0
VAR combat_result = "" // "win" | "dead" | "evaded" | "timeout"
VAR last_rnt = 0

// Per-book gear/items lists live in bookXX/rules.ink (series has no
// fixed backpack/special-item lists equivalent to draft-era defaults).
// TODO(GS-GEAR-01): define the book 1 item LISTs in rules.ink.

// ---------- RNG ----------
=== function roll_rnt() ===
~ return RANDOM(0, 9)

// ---------- Magicks ----------
=== function has_magic(m) ===
~ return magicks ? m

=== function can_cast() ===
~ return gs_willpower > 0

=== function spend_willpower(n) ===
// Deduct n WILLPOWER (may go negative; <= 0 blocks further casting).
// TODO(GS-COMBAT-01): mandated-spell shortfall handling (see header).
~ gs_willpower = gs_willpower - n

// ---------- Death / meals / gold ----------
=== function check_death() ===
{ gs_end <= 0:
    ~ gs_dead = 1
}

=== function require_meal(wilderness) ===
// Eating consumes 1 meal; going without costs 3 END (outside wilderness).
{ meals > 0:
    ~ meals = meals - 1
- else:
    { not wilderness:
        ~ gs_end = gs_end - 3
    }
}
~ check_death()

=== function add_gold(n) ===
~ gold = gold + n

=== function take_gold(n) ===
{ gold >= n:
    ~ gold = gold - n
    ~ return 1
- else:
    ~ return 0
}

// ---------- Combat (Wizard's Staff) ----------
=== combat(enemy_cs, enemy_end) ===
// Skeleton tunnel knot: one RNT per round, auto-spends the 1-WILLPOWER
// minimum. Call as a tunnel: -> combat(enemy_cs, enemy_end) ->
// Outcome on return is in combat_result. TODO(GS-COMBAT-01): player
// WILLPOWER-spend choice UX, evasion, per-book variants; enemy loss must
// be table value x WILLPOWER spent once the choice lands.
~ temp foe_end = enemy_end
~ combat_result = ""
- (round)
{ foe_end <= 0:
    ~ combat_result = "win"
    ->->
}
{ gs_dead:
    ~ combat_result = "dead"
    ->->
}
~ spend_willpower(1)
~ temp rnt = roll_rnt()
~ last_rnt = rnt
~ temp col = ratio_to_col(gs_cs - enemy_cs)
~ temp eloss = crt_enemy_loss(col, rnt)
~ temp gloss = crt_gs_loss(col, rnt)
{ eloss >= 999:
    ~ foe_end = 0
- else:
    ~ foe_end = foe_end - eloss
}
{ gloss >= 999:
    ~ gs_end = 0
- else:
    ~ gs_end = gs_end - gloss
}
~ check_death()
-> round

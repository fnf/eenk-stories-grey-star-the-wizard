// rules.ink - Grey Star Book 4 (War of the Wizards) per-book rules.
// Original code for this repo. Included after engine/crt.ink and
// engine/toolkit.ink by the Book 4 main.
//
// Creation differs from Books 1-3 in three printed respects (see
// decisions.log): only COMBAT SKILL is rolled (RNT + 10);
// WILLPOWER starts fixed at 50 and ENDURANCE fixed at 30 (the
// ENDURANCE cap is the starting total and moves only if a later
// total-raising rule sets gs_end_max itself); and a fresh character
// chooses 5 of 7 Lesser Magicks AND 4 of 6 Higher Magicks. Higher
// picks live in the engine's separate higher_magicks LIST
// (has_higher_magic()), never in magicks, so a Higher gate can
// never be satisfied by a Lesser pick or back. The Moonstone is a
// creation choice: carried in hand (no Backpack slot) or in the
// Backpack (1 slot). Its location is fixed by that choice and is
// not freely switchable in play; Phase 2 use sites increment
// gs_moonstone_uses (the Dimension Door use is the tracked example,
// decisions.log (d)). No gift.
//
// Veteran reading (decisions.log (b)): COMBAT SKILL may be retained
// by stepper (10-19) or re-rolled (RNT + 10); WILLPOWER is always
// 50 + the final carried WILLPOWER entered by stepper; ENDURANCE
// is always 30 + the final carried ENDURANCE entered by stepper,
// with the cap set to that total. Lesser Magicks: the prior five
// plus one more. Higher Magicks: any prior Higher pick entered in
// the prior loop (none can arise from Books 1-3) plus picks to
// reach five in total. Equipment: every kept item from the earlier
// books is taken onto a fresh chart by take/leave toggles (Backpack
// and Herb Pouch contents included, caps enforced at the toggles);
// no fresh issue of Staff, Map or Meals on this path, except a Herb
// Pouch granted fresh when Alchemy is the new sixth Lesser Magick,
// or when Alchemy is not held but Theurgy is newly selected. The
// Moonstone choice is made on this path too: it is this book's
// start item, not a prior-book keep.
//
// Item LISTs: the union of the items obtainable in Books 1-3 (the
// veteran keep-all scope, as assembled for Book 3) plus the Book 4
// additions coded from Phase 2: Moonstone (Backpack home;
// membership means held, the slot depends on
// gs_moonstone_in_backpack), PhinomelPod (Backpack, three pods per slot, counted
// in phinomel_pods) and TaramaSeed (Special, counted per seed in
// tarama_seeds; free out-of-combat spell use only -- never a
// close-combat WILLPOWER spend, decisions.log (f)). Every identifier
// sits in exactly one LIST.

// ---------- Per-book state ----------
// Backpack: carried items other than Meals (engine meals var).
// Maximum 8 including Meals, enforced by backpack_count() checks
// below and in the enrich passes. Counted items: LaumspurDose per
// dose in laumspur_doses, ElessinPipe per pipe in elessin_pipes,
// PhinomelPod per pod in phinomel_pods; the second and later Emerald
// Medallions ride in the Backpack counter emerald_medallions (the
// first is the Special token). Moonstone counts 1 only while
// gs_moonstone_in_backpack != 0.
LIST BackpackItems = LaumspurDose, PinkLiquid, Torch, Tinderbox, Rope, JadeStones, KazimStone, PestleAndMortar, Naphtha, GraveweedEssence, Alether, RendalimElixir, CalacenaMushrooms, ShiantiTome, PotionOfHealing, Parchment, GlassRod, CrystalTowerKeys, ElessinPipe, Moonstone, PhinomelPod
VAR backpack_items = ()

// Herb Pouch (Alchemy Lesser Magick or Theurgy Higher Magick):
// maximum 8. EmptyVial counts per vial in empty_vials, AzawoodLeaf
// per leaf in azawood_leaves, SenaraBud/SenaraPotion per unit in
// senara_buds/senara_potions, and Laumspur doses kept in the pouch
// count in pouch_laumspur_doses (separate from the Backpack dose
// count, series pattern).
LIST HerbPouchItems = EmptyVial, Saltpetre, Sulphur, AzawoodLeaf, KarmoPotion, EzeranCrystals, YabariOintment, SenaraBud, SenaraPotion, ZakutskFlower, DemerilRoot
VAR herb_pouch_items = ()
VAR empty_vials = 0
VAR has_herb_pouch = 0
VAR azawood_leaves = 0

// Special Items carried outside the Backpack. Map is granted at
// fresh creation; on the veteran path it is a keep toggle like
// every other Special Item below. TaramaSeed counts per seed in
// tarama_seeds (Special membership is set with the first seed).
LIST SpecialItems = Map, JewelledDagger, GaolersKeys, Medallion, SilverCharm, Amulet, OtherWeapon, SilverKnife, BlackRod, GoldTooth, ChaksuPipes, MindGem, Sheath, MagicTalisman, Gyronome, Prism, BunchOfKeys, EagleKey, WolfKey, DragonKey, SpiderKey, EmeraldMedallion, CopperCoin, SilverCoin, GoldCoin, Spear, EzeranAcid, TaramaSeed, WaterBottle, BattleHorn, MustowPotion
VAR special_items = ()

// Dose/leaf/pod/seed/coin counts (no room or set semantics would
// lose them).
VAR laumspur_doses = 0
VAR pouch_laumspur_doses = 0
VAR elessin_pipes = 0
VAR emerald_medallions = 0
VAR copper_coins = 0
VAR senara_buds = 0
VAR senara_potions = 0
VAR phinomel_pods = 0
VAR tarama_seeds = 0

// Moonstone state: held from creation on both paths; location
// fixed by the creation choice; uses counted by enrich use sites
// (never decremented, never a free location switch).
VAR gs_moonstone_held = 0
VAR gs_moonstone_in_backpack = 0
VAR gs_moonstone_uses = 0

// Phase 2 coded-mechanic state (enrich passes; gs_ prefix keeps
// these in the untracked-stat class): gs_invuln_potion is the
// carried Potion of Invulnerability flag (made at sect49, drunk
// at sects 8/84/294); gs_protection is the active invulnerability
// protection (potion drunk, or the Thaumaturgy invulnerability
// cast at sects 19/91); gs_temeris_potion is the carried Temeris
// Potion flag (taken at sect331, used at sects 12/328);
// gs_necro_incantation marks an active Necromancy incantation
// (cast at sects 35/113/146, tested at sect29).
VAR gs_invuln_potion = 0
VAR gs_protection = 0
VAR gs_temeris_potion = 0
VAR gs_necro_incantation = 0
// Simar stallion state: set by enrich at the sects whose text kills
// the horse (272, 353); the sects 17/220/186 partitions test it.
VAR gs_stallion_dead = 0

// Veteran-entry scratch values (global vars, reset on entry to
// new_character; gs_ prefix keeps them in the untracked-stat class
// like the other gs_ engine state). Carried ranges mirror the
// Book 2 final-WILLPOWER stepper (-20 to 40, default 0; the round 3
// attainability audit keeps it -- decisions.log (m)); the final
// ENDURANCE entry runs 1 to 29 (default 1; rounds 2-3: the carried
// score is a final ENDURANCE from Books 1-3, whose caps are the
// creation roll 20-29 and never move in play (the B2/B3 veteran
// steppers are likewise 1-29), added to the fixed 30 by footnote 5;
// ZakutskFlower/DemerilRoot in the pouch LIST above are sect34
// offers with no veteran toggle, like PhinomelPod/TaramaSeed).
// The Copper stepper is
// unbounded above (Special Items have no printed cap in this
// series; the player stops with Done).
VAR gs_vet_cs = 15
VAR gs_vet_will_carry = 0
VAR gs_vet_end_carry = 1
VAR gs_vet_retain = 0
VAR gs_vet_alch_prior = 0
VAR gs_vet_sixth_alchemy = 0
VAR gs_vet_theurgy_prior = 0
VAR gs_vet_theurgy_new = 0
VAR gs_vet_meals = 0
VAR gs_vet_laumspur = 0
VAR gs_vet_vials = 0
VAR gs_vet_azawood = 0
VAR gs_vet_pouch_laumspur = 0
VAR gs_vet_elessin = 0
VAR gs_vet_emerald_bp = 0
VAR gs_vet_copper = 0
VAR gs_vet_senara_buds = 0
VAR gs_vet_senara_potions = 0

// ---------- Capacity helpers ----------
=== function backpack_count() ===
// Current backpack load (maximum 8): Meals var, counted doses/
// pipes/pods by count, the Moonstone only while it rides in the
// Backpack, and one per other distinct Backpack member held.
~ temp bp_count = meals
~ bp_count = bp_count + laumspur_doses
{backpack_items ? PinkLiquid:
    ~ bp_count = bp_count + 1
}
{backpack_items ? Torch:
    ~ bp_count = bp_count + 1
}
{backpack_items ? Tinderbox:
    ~ bp_count = bp_count + 1
}
{backpack_items ? Rope:
    ~ bp_count = bp_count + 1
}
{backpack_items ? JadeStones:
    ~ bp_count = bp_count + 1
}
{backpack_items ? KazimStone:
    ~ bp_count = bp_count + 1
}
{backpack_items ? PestleAndMortar:
    ~ bp_count = bp_count + 1
}
{backpack_items ? Naphtha:
    ~ bp_count = bp_count + 1
}
{backpack_items ? GraveweedEssence:
    ~ bp_count = bp_count + 1
}
{backpack_items ? Alether:
    ~ bp_count = bp_count + 1
}
{backpack_items ? RendalimElixir:
    ~ bp_count = bp_count + 1
}
{backpack_items ? CalacenaMushrooms:
    ~ bp_count = bp_count + 1
}
{backpack_items ? ShiantiTome:
    ~ bp_count = bp_count + 1
}
{backpack_items ? PotionOfHealing:
    ~ bp_count = bp_count + 1
}
{backpack_items ? Parchment:
    ~ bp_count = bp_count + 1
}
{backpack_items ? GlassRod:
    ~ bp_count = bp_count + 1
}
{backpack_items ? CrystalTowerKeys:
    ~ bp_count = bp_count + 1
}
{backpack_items ? ElessinPipe:
    ~ bp_count = bp_count + elessin_pipes
}
{backpack_items ? Moonstone and gs_moonstone_in_backpack != 0:
    ~ bp_count = bp_count + 1
}
{backpack_items ? PhinomelPod:
    // Three pods occupy one slot (printed Herb Pouch measure; the
    // Backpack overflow carries the same measure, review round).
    {phinomel_pods > 0:
        ~ bp_count = bp_count + 1
        {phinomel_pods > 3:
            ~ bp_count = bp_count + 1
            {phinomel_pods > 6:
                ~ bp_count = bp_count + 1
            }
        }
    }
}
~ bp_count = bp_count + emerald_medallions
~ return bp_count

=== function herb_pouch_count() ===
// Current pouch load (maximum 8): empty vials, Azawood leaves,
// Senara units and pouch Laumspur doses by count, each other
// distinct Herb Pouch member once.
~ temp hp_count = 0
{herb_pouch_items ? EmptyVial:
    ~ hp_count = hp_count + empty_vials
}
{herb_pouch_items ? Saltpetre:
    ~ hp_count = hp_count + 1
}
{herb_pouch_items ? Sulphur:
    ~ hp_count = hp_count + 1
}
{herb_pouch_items ? KarmoPotion:
    ~ hp_count = hp_count + 1
}
{herb_pouch_items ? EzeranCrystals:
    ~ hp_count = hp_count + 1
}
{herb_pouch_items ? YabariOintment:
    ~ hp_count = hp_count + 1
}
{herb_pouch_items ? AzawoodLeaf:
    ~ hp_count = hp_count + azawood_leaves
}
{herb_pouch_items ? SenaraBud:
    ~ hp_count = hp_count + senara_buds
}
{herb_pouch_items ? SenaraPotion:
    ~ hp_count = hp_count + senara_potions
}
{herb_pouch_items ? ZakutskFlower:
    ~ hp_count = hp_count + 1
}
{herb_pouch_items ? DemerilRoot:
    ~ hp_count = hp_count + 1
}
~ hp_count = hp_count + pouch_laumspur_doses
~ return hp_count

// ---------- Character creation (tunnel) ----------
// Called as a tunnel from the book main: -> new_character ->
// Rolls are silent; only the resulting stat lines are shown.
// Entry is by button choices only (steppers, no typed input).
=== new_character ===
~ magicks = ()
~ higher_magicks = ()
~ backpack_items = ()
~ herb_pouch_items = ()
~ special_items = ()
~ gs_cs = 0
~ gs_end = 0
~ gs_end_max = 0
~ gs_willpower = 0
~ gs_dead = 0
~ staff_lost = 0
~ has_dagger = 0
~ gs_side_weapon = 0
~ meals = 0
~ nobles = 0
~ empty_vials = 0
~ has_herb_pouch = 0
~ laumspur_doses = 0
~ pouch_laumspur_doses = 0
~ azawood_leaves = 0
~ elessin_pipes = 0
~ emerald_medallions = 0
~ copper_coins = 0
~ senara_buds = 0
~ senara_potions = 0
~ phinomel_pods = 0
~ tarama_seeds = 0
~ gs_moonstone_held = 0
~ gs_moonstone_in_backpack = 0
~ gs_moonstone_uses = 0
~ gs_invuln_potion = 0
~ gs_protection = 0
~ gs_stallion_dead = 0
~ gs_temeris_potion = 0
~ gs_necro_incantation = 0
~ combat_result = ""
~ combat_rounds = 0
~ combat_round_limit = 0
~ combat_win_at_limit = 0
~ combat_ignore_first = 0
~ gs_ignore_end_loss = 0
~ last_rnt = 0
~ temp_cs_mod = 0
~ temp_cs_mod_rounds = 0
~ gs_vet_cs = 15
~ gs_vet_will_carry = 0
~ gs_vet_end_carry = 1
~ gs_vet_retain = 0
~ gs_vet_alch_prior = 0
~ gs_vet_sixth_alchemy = 0
~ gs_vet_theurgy_prior = 0
~ gs_vet_theurgy_new = 0
~ gs_vet_meals = 0
~ gs_vet_laumspur = 0
~ gs_vet_vials = 0
~ gs_vet_azawood = 0
~ gs_vet_pouch_laumspur = 0
~ gs_vet_elessin = 0
~ gs_vet_emerald_bp = 0
~ gs_vet_copper = 0
~ gs_vet_senara_buds = 0
~ gs_vet_senara_potions = 0

Choose how to start this adventure.
+ [New character.] **New character.**<br>
    -> fresh_creation
+ [Veteran of an earlier book.] **Veteran of an earlier book.**<br>
    -> vet_path_menu
- (fresh_creation)
// Fresh creation: CS is the only rolled score. WILLPOWER and
// ENDURANCE are the printed fixed totals (decisions.log (c)).
~ temp rnt_cs = roll_rnt()
~ gs_cs = rnt_cs + 10
COMBAT SKILL: {gs_cs}
~ gs_willpower = 50
WILLPOWER: {gs_willpower}
~ gs_end = 30
~ gs_end_max = gs_end
ENDURANCE: {gs_end}
Choose a Lesser Magick (1 of 5).
+ {not (magicks ? Sorcery)} [Sorcery.] **Sorcery.**<br>
    ~ magicks += Sorcery
    Lesser Magick chosen: Sorcery.
+ {not (magicks ? Enchantment)} [Enchantment.] **Enchantment.**<br>
    ~ magicks += Enchantment
    Lesser Magick chosen: Enchantment.
+ {not (magicks ? Elementalism)} [Elementalism.] **Elementalism.**<br>
    ~ magicks += Elementalism
    Lesser Magick chosen: Elementalism.
+ {not (magicks ? Alchemy)} [Alchemy.] **Alchemy.**<br>
    ~ magicks += Alchemy
    Lesser Magick chosen: Alchemy.
+ {not (magicks ? Prophecy)} [Prophecy.] **Prophecy.**<br>
    ~ magicks += Prophecy
    Lesser Magick chosen: Prophecy.
+ {not (magicks ? Psychomancy)} [Psychomancy.] **Psychomancy.**<br>
    ~ magicks += Psychomancy
    Lesser Magick chosen: Psychomancy.
+ {not (magicks ? Evocation)} [Evocation.] **Evocation.**<br>
    ~ magicks += Evocation
    Lesser Magick chosen: Evocation.
-

Choose a Lesser Magick (2 of 5).
+ {not (magicks ? Sorcery)} [Sorcery.] **Sorcery.**<br>
    ~ magicks += Sorcery
    Lesser Magick chosen: Sorcery.
+ {not (magicks ? Enchantment)} [Enchantment.] **Enchantment.**<br>
    ~ magicks += Enchantment
    Lesser Magick chosen: Enchantment.
+ {not (magicks ? Elementalism)} [Elementalism.] **Elementalism.**<br>
    ~ magicks += Elementalism
    Lesser Magick chosen: Elementalism.
+ {not (magicks ? Alchemy)} [Alchemy.] **Alchemy.**<br>
    ~ magicks += Alchemy
    Lesser Magick chosen: Alchemy.
+ {not (magicks ? Prophecy)} [Prophecy.] **Prophecy.**<br>
    ~ magicks += Prophecy
    Lesser Magick chosen: Prophecy.
+ {not (magicks ? Psychomancy)} [Psychomancy.] **Psychomancy.**<br>
    ~ magicks += Psychomancy
    Lesser Magick chosen: Psychomancy.
+ {not (magicks ? Evocation)} [Evocation.] **Evocation.**<br>
    ~ magicks += Evocation
    Lesser Magick chosen: Evocation.
-

Choose a Lesser Magick (3 of 5).
+ {not (magicks ? Sorcery)} [Sorcery.] **Sorcery.**<br>
    ~ magicks += Sorcery
    Lesser Magick chosen: Sorcery.
+ {not (magicks ? Enchantment)} [Enchantment.] **Enchantment.**<br>
    ~ magicks += Enchantment
    Lesser Magick chosen: Enchantment.
+ {not (magicks ? Elementalism)} [Elementalism.] **Elementalism.**<br>
    ~ magicks += Elementalism
    Lesser Magick chosen: Elementalism.
+ {not (magicks ? Alchemy)} [Alchemy.] **Alchemy.**<br>
    ~ magicks += Alchemy
    Lesser Magick chosen: Alchemy.
+ {not (magicks ? Prophecy)} [Prophecy.] **Prophecy.**<br>
    ~ magicks += Prophecy
    Lesser Magick chosen: Prophecy.
+ {not (magicks ? Psychomancy)} [Psychomancy.] **Psychomancy.**<br>
    ~ magicks += Psychomancy
    Lesser Magick chosen: Psychomancy.
+ {not (magicks ? Evocation)} [Evocation.] **Evocation.**<br>
    ~ magicks += Evocation
    Lesser Magick chosen: Evocation.
-

Choose a Lesser Magick (4 of 5).
+ {not (magicks ? Sorcery)} [Sorcery.] **Sorcery.**<br>
    ~ magicks += Sorcery
    Lesser Magick chosen: Sorcery.
+ {not (magicks ? Enchantment)} [Enchantment.] **Enchantment.**<br>
    ~ magicks += Enchantment
    Lesser Magick chosen: Enchantment.
+ {not (magicks ? Elementalism)} [Elementalism.] **Elementalism.**<br>
    ~ magicks += Elementalism
    Lesser Magick chosen: Elementalism.
+ {not (magicks ? Alchemy)} [Alchemy.] **Alchemy.**<br>
    ~ magicks += Alchemy
    Lesser Magick chosen: Alchemy.
+ {not (magicks ? Prophecy)} [Prophecy.] **Prophecy.**<br>
    ~ magicks += Prophecy
    Lesser Magick chosen: Prophecy.
+ {not (magicks ? Psychomancy)} [Psychomancy.] **Psychomancy.**<br>
    ~ magicks += Psychomancy
    Lesser Magick chosen: Psychomancy.
+ {not (magicks ? Evocation)} [Evocation.] **Evocation.**<br>
    ~ magicks += Evocation
    Lesser Magick chosen: Evocation.
-

Choose a Lesser Magick (5 of 5).
+ {not (magicks ? Sorcery)} [Sorcery.] **Sorcery.**<br>
    ~ magicks += Sorcery
    Lesser Magick chosen: Sorcery.
+ {not (magicks ? Enchantment)} [Enchantment.] **Enchantment.**<br>
    ~ magicks += Enchantment
    Lesser Magick chosen: Enchantment.
+ {not (magicks ? Elementalism)} [Elementalism.] **Elementalism.**<br>
    ~ magicks += Elementalism
    Lesser Magick chosen: Elementalism.
+ {not (magicks ? Alchemy)} [Alchemy.] **Alchemy.**<br>
    ~ magicks += Alchemy
    Lesser Magick chosen: Alchemy.
+ {not (magicks ? Prophecy)} [Prophecy.] **Prophecy.**<br>
    ~ magicks += Prophecy
    Lesser Magick chosen: Prophecy.
+ {not (magicks ? Psychomancy)} [Psychomancy.] **Psychomancy.**<br>
    ~ magicks += Psychomancy
    Lesser Magick chosen: Psychomancy.
+ {not (magicks ? Evocation)} [Evocation.] **Evocation.**<br>
    ~ magicks += Evocation
    Lesser Magick chosen: Evocation.
-

Choose a Higher Magick (1 of 4).
+ {not (higher_magicks ? Thaumaturgy)} [Thaumaturgy.] **Thaumaturgy.**<br>
    ~ higher_magicks += Thaumaturgy
    Higher Magick chosen: Thaumaturgy.
+ {not (higher_magicks ? Telergy)} [Telergy.] **Telergy.**<br>
    ~ higher_magicks += Telergy
    Higher Magick chosen: Telergy.
+ {not (higher_magicks ? Physiurgy)} [Physiurgy.] **Physiurgy.**<br>
    ~ higher_magicks += Physiurgy
    Higher Magick chosen: Physiurgy.
+ {not (higher_magicks ? Theurgy)} [Theurgy.] **Theurgy.**<br>
    ~ higher_magicks += Theurgy
    Higher Magick chosen: Theurgy.
+ {not (higher_magicks ? Visionary)} [Visionary.] **Visionary.**<br>
    ~ higher_magicks += Visionary
    Higher Magick chosen: Visionary.
+ {not (higher_magicks ? Necromancy)} [Necromancy.] **Necromancy.**<br>
    ~ higher_magicks += Necromancy
    Higher Magick chosen: Necromancy.
-

Choose a Higher Magick (2 of 4).
+ {not (higher_magicks ? Thaumaturgy)} [Thaumaturgy.] **Thaumaturgy.**<br>
    ~ higher_magicks += Thaumaturgy
    Higher Magick chosen: Thaumaturgy.
+ {not (higher_magicks ? Telergy)} [Telergy.] **Telergy.**<br>
    ~ higher_magicks += Telergy
    Higher Magick chosen: Telergy.
+ {not (higher_magicks ? Physiurgy)} [Physiurgy.] **Physiurgy.**<br>
    ~ higher_magicks += Physiurgy
    Higher Magick chosen: Physiurgy.
+ {not (higher_magicks ? Theurgy)} [Theurgy.] **Theurgy.**<br>
    ~ higher_magicks += Theurgy
    Higher Magick chosen: Theurgy.
+ {not (higher_magicks ? Visionary)} [Visionary.] **Visionary.**<br>
    ~ higher_magicks += Visionary
    Higher Magick chosen: Visionary.
+ {not (higher_magicks ? Necromancy)} [Necromancy.] **Necromancy.**<br>
    ~ higher_magicks += Necromancy
    Higher Magick chosen: Necromancy.
-

Choose a Higher Magick (3 of 4).
+ {not (higher_magicks ? Thaumaturgy)} [Thaumaturgy.] **Thaumaturgy.**<br>
    ~ higher_magicks += Thaumaturgy
    Higher Magick chosen: Thaumaturgy.
+ {not (higher_magicks ? Telergy)} [Telergy.] **Telergy.**<br>
    ~ higher_magicks += Telergy
    Higher Magick chosen: Telergy.
+ {not (higher_magicks ? Physiurgy)} [Physiurgy.] **Physiurgy.**<br>
    ~ higher_magicks += Physiurgy
    Higher Magick chosen: Physiurgy.
+ {not (higher_magicks ? Theurgy)} [Theurgy.] **Theurgy.**<br>
    ~ higher_magicks += Theurgy
    Higher Magick chosen: Theurgy.
+ {not (higher_magicks ? Visionary)} [Visionary.] **Visionary.**<br>
    ~ higher_magicks += Visionary
    Higher Magick chosen: Visionary.
+ {not (higher_magicks ? Necromancy)} [Necromancy.] **Necromancy.**<br>
    ~ higher_magicks += Necromancy
    Higher Magick chosen: Necromancy.
-

Choose a Higher Magick (4 of 4).
+ {not (higher_magicks ? Thaumaturgy)} [Thaumaturgy.] **Thaumaturgy.**<br>
    ~ higher_magicks += Thaumaturgy
    Higher Magick chosen: Thaumaturgy.
+ {not (higher_magicks ? Telergy)} [Telergy.] **Telergy.**<br>
    ~ higher_magicks += Telergy
    Higher Magick chosen: Telergy.
+ {not (higher_magicks ? Physiurgy)} [Physiurgy.] **Physiurgy.**<br>
    ~ higher_magicks += Physiurgy
    Higher Magick chosen: Physiurgy.
+ {not (higher_magicks ? Theurgy)} [Theurgy.] **Theurgy.**<br>
    ~ higher_magicks += Theurgy
    Higher Magick chosen: Theurgy.
+ {not (higher_magicks ? Visionary)} [Visionary.] **Visionary.**<br>
    ~ higher_magicks += Visionary
    Higher Magick chosen: Visionary.
+ {not (higher_magicks ? Necromancy)} [Necromancy.] **Necromancy.**<br>
    ~ higher_magicks += Necromancy
    Higher Magick chosen: Necromancy.
-

Lesser Magicks: {magicks}
Higher Magicks: {higher_magicks}
~ meals = 4
Meals: {meals}. Backpack maximum 8 including Meals.
~ nobles = 0
Nobles: {nobles}.
Wizard's Staff taken. The Staff is your automatic weapon.
~ special_items += Map
Special Item taken: Map.
{ (magicks ? Alchemy) or (higher_magicks ? Theurgy):
    ~ has_herb_pouch = 1
    ~ herb_pouch_items += EmptyVial
    ~ herb_pouch_items += Saltpetre
    ~ herb_pouch_items += Sulphur
    ~ empty_vials = 2
    Herb Pouch taken: 2 empty Vials, Saltpetre, Sulphur. Pouch maximum 8.
}

// Moonstone location is fixed by this choice (decisions.log (d)).
Choose how to carry the Moonstone.
+ [Carry the Moonstone in your hand.] **Carry the Moonstone in your hand.**<br>
    ~ backpack_items += Moonstone
    ~ gs_moonstone_held = 1
    ~ gs_moonstone_in_backpack = 0
    Moonstone carried in hand (no Backpack slot).
+ {backpack_count() < 8} [Carry the Moonstone in your Backpack.] **Carry the Moonstone in your Backpack.**<br>
    ~ backpack_items += Moonstone
    ~ gs_moonstone_held = 1
    ~ gs_moonstone_in_backpack = 1
    Moonstone carried in Backpack (1 slot).
-

Lesser Magicks: {magicks}
Higher Magicks: {higher_magicks}
COMBAT SKILL: {gs_cs}
WILLPOWER: {gs_willpower}
ENDURANCE: {gs_end}
Meals: {meals}
Nobles: {nobles}
Backpack load: {backpack_count()} of 8.
{ has_herb_pouch:
    Herb Pouch load: {herb_pouch_count()} of 8.
}
{ gs_moonstone_in_backpack != 0:
    Moonstone carried in Backpack.
- else:
    Moonstone carried in hand.
}
->->

// Veteran path (decisions.log (b)): the CS menu offers both the
// retain and re-roll readings. WILLPOWER and ENDURANCE then always
// take the printed fixed base plus the final carried score, entered
// by stepper on either CS path.
- (vet_path_menu)
Choose how COMBAT SKILL is set. WILLPOWER and ENDURANCE follow next either way.
+ [Retain the COMBAT SKILL already held.] **Retain the COMBAT SKILL already held.**<br>
    ~ gs_vet_retain = 1
    -> vet_cs_loop
+ [Roll COMBAT SKILL anew.] **Roll COMBAT SKILL anew.**<br>
    ~ gs_vet_retain = 0
    ~ gs_cs = roll_rnt() + 10
    COMBAT SKILL: {gs_cs}
    -> vet_will_loop
- (vet_cs_loop)
Enter the COMBAT SKILL carried over from the earlier book.
Current entry: {gs_vet_cs} (range 10 to 19).
+ {gs_vet_cs < 19} [Raise by 1.] **Raise by 1.**<br>
    ~ gs_vet_cs = gs_vet_cs + 1
    -> vet_cs_loop
+ {gs_vet_cs > 10} [Lower by 1.] **Lower by 1.**<br>
    ~ gs_vet_cs = gs_vet_cs - 1
    -> vet_cs_loop
+ [Done.] **Done.**<br>
-

- (vet_will_loop)
Enter the final WILLPOWER score carried over from the earlier adventure. Book 4 adds it to the fixed 50.
Current entry: {gs_vet_will_carry} (range -20 to 40).
+ {gs_vet_will_carry < 40} [Raise by 1.] **Raise by 1.**<br>
    ~ gs_vet_will_carry = gs_vet_will_carry + 1
    -> vet_will_loop
+ {gs_vet_will_carry > -20} [Lower by 1.] **Lower by 1.**<br>
    ~ gs_vet_will_carry = gs_vet_will_carry - 1
    -> vet_will_loop
+ [Done.] **Done.**<br>
    ~ gs_willpower = 50 + gs_vet_will_carry
    WILLPOWER: {gs_willpower}.
-

- (vet_end_loop)
Enter the final ENDURANCE score carried over from the earlier adventure. Book 4 adds it to the fixed 30, and that total is the ENDURANCE cap.
Current entry: {gs_vet_end_carry} (range 1 to 29).
+ {gs_vet_end_carry < 29} [Raise by 1.] **Raise by 1.**<br>
    ~ gs_vet_end_carry = gs_vet_end_carry + 1
    -> vet_end_loop
+ {gs_vet_end_carry > 1} [Lower by 1.] **Lower by 1.**<br>
    ~ gs_vet_end_carry = gs_vet_end_carry - 1
    -> vet_end_loop
+ [Done.] **Done.**<br>
    ~ gs_end = 30 + gs_vet_end_carry
    ~ gs_end_max = gs_end
    ENDURANCE: {gs_end}.
-

- (vet_after_stats)
{ gs_vet_retain == 1:
    ~ gs_cs = gs_vet_cs
}
COMBAT SKILL: {gs_cs}
WILLPOWER: {gs_willpower}
ENDURANCE: {gs_end}
Choose a prior-book Lesser Magick (1 of 5).
+ {not (magicks ? Sorcery)} [Sorcery.] **Sorcery.**<br>
    ~ magicks += Sorcery
    Lesser Magick chosen: Sorcery.
+ {not (magicks ? Enchantment)} [Enchantment.] **Enchantment.**<br>
    ~ magicks += Enchantment
    Lesser Magick chosen: Enchantment.
+ {not (magicks ? Elementalism)} [Elementalism.] **Elementalism.**<br>
    ~ magicks += Elementalism
    Lesser Magick chosen: Elementalism.
+ {not (magicks ? Alchemy)} [Alchemy.] **Alchemy.**<br>
    ~ magicks += Alchemy
    ~ gs_vet_alch_prior = 1
    Lesser Magick chosen: Alchemy.
+ {not (magicks ? Prophecy)} [Prophecy.] **Prophecy.**<br>
    ~ magicks += Prophecy
    Lesser Magick chosen: Prophecy.
+ {not (magicks ? Psychomancy)} [Psychomancy.] **Psychomancy.**<br>
    ~ magicks += Psychomancy
    Lesser Magick chosen: Psychomancy.
+ {not (magicks ? Evocation)} [Evocation.] **Evocation.**<br>
    ~ magicks += Evocation
    Lesser Magick chosen: Evocation.
-

Choose a prior-book Lesser Magick (2 of 5).
+ {not (magicks ? Sorcery)} [Sorcery.] **Sorcery.**<br>
    ~ magicks += Sorcery
    Lesser Magick chosen: Sorcery.
+ {not (magicks ? Enchantment)} [Enchantment.] **Enchantment.**<br>
    ~ magicks += Enchantment
    Lesser Magick chosen: Enchantment.
+ {not (magicks ? Elementalism)} [Elementalism.] **Elementalism.**<br>
    ~ magicks += Elementalism
    Lesser Magick chosen: Elementalism.
+ {not (magicks ? Alchemy)} [Alchemy.] **Alchemy.**<br>
    ~ magicks += Alchemy
    ~ gs_vet_alch_prior = 1
    Lesser Magick chosen: Alchemy.
+ {not (magicks ? Prophecy)} [Prophecy.] **Prophecy.**<br>
    ~ magicks += Prophecy
    Lesser Magick chosen: Prophecy.
+ {not (magicks ? Psychomancy)} [Psychomancy.] **Psychomancy.**<br>
    ~ magicks += Psychomancy
    Lesser Magick chosen: Psychomancy.
+ {not (magicks ? Evocation)} [Evocation.] **Evocation.**<br>
    ~ magicks += Evocation
    Lesser Magick chosen: Evocation.
-

Choose a prior-book Lesser Magick (3 of 5).
+ {not (magicks ? Sorcery)} [Sorcery.] **Sorcery.**<br>
    ~ magicks += Sorcery
    Lesser Magick chosen: Sorcery.
+ {not (magicks ? Enchantment)} [Enchantment.] **Enchantment.**<br>
    ~ magicks += Enchantment
    Lesser Magick chosen: Enchantment.
+ {not (magicks ? Elementalism)} [Elementalism.] **Elementalism.**<br>
    ~ magicks += Elementalism
    Lesser Magick chosen: Elementalism.
+ {not (magicks ? Alchemy)} [Alchemy.] **Alchemy.**<br>
    ~ magicks += Alchemy
    ~ gs_vet_alch_prior = 1
    Lesser Magick chosen: Alchemy.
+ {not (magicks ? Prophecy)} [Prophecy.] **Prophecy.**<br>
    ~ magicks += Prophecy
    Lesser Magick chosen: Prophecy.
+ {not (magicks ? Psychomancy)} [Psychomancy.] **Psychomancy.**<br>
    ~ magicks += Psychomancy
    Lesser Magick chosen: Psychomancy.
+ {not (magicks ? Evocation)} [Evocation.] **Evocation.**<br>
    ~ magicks += Evocation
    Lesser Magick chosen: Evocation.
-

Choose a prior-book Lesser Magick (4 of 5).
+ {not (magicks ? Sorcery)} [Sorcery.] **Sorcery.**<br>
    ~ magicks += Sorcery
    Lesser Magick chosen: Sorcery.
+ {not (magicks ? Enchantment)} [Enchantment.] **Enchantment.**<br>
    ~ magicks += Enchantment
    Lesser Magick chosen: Enchantment.
+ {not (magicks ? Elementalism)} [Elementalism.] **Elementalism.**<br>
    ~ magicks += Elementalism
    Lesser Magick chosen: Elementalism.
+ {not (magicks ? Alchemy)} [Alchemy.] **Alchemy.**<br>
    ~ magicks += Alchemy
    ~ gs_vet_alch_prior = 1
    Lesser Magick chosen: Alchemy.
+ {not (magicks ? Prophecy)} [Prophecy.] **Prophecy.**<br>
    ~ magicks += Prophecy
    Lesser Magick chosen: Prophecy.
+ {not (magicks ? Psychomancy)} [Psychomancy.] **Psychomancy.**<br>
    ~ magicks += Psychomancy
    Lesser Magick chosen: Psychomancy.
+ {not (magicks ? Evocation)} [Evocation.] **Evocation.**<br>
    ~ magicks += Evocation
    Lesser Magick chosen: Evocation.
-

Choose a prior-book Lesser Magick (5 of 5).
+ {not (magicks ? Sorcery)} [Sorcery.] **Sorcery.**<br>
    ~ magicks += Sorcery
    Lesser Magick chosen: Sorcery.
+ {not (magicks ? Enchantment)} [Enchantment.] **Enchantment.**<br>
    ~ magicks += Enchantment
    Lesser Magick chosen: Enchantment.
+ {not (magicks ? Elementalism)} [Elementalism.] **Elementalism.**<br>
    ~ magicks += Elementalism
    Lesser Magick chosen: Elementalism.
+ {not (magicks ? Alchemy)} [Alchemy.] **Alchemy.**<br>
    ~ magicks += Alchemy
    ~ gs_vet_alch_prior = 1
    Lesser Magick chosen: Alchemy.
+ {not (magicks ? Prophecy)} [Prophecy.] **Prophecy.**<br>
    ~ magicks += Prophecy
    Lesser Magick chosen: Prophecy.
+ {not (magicks ? Psychomancy)} [Psychomancy.] **Psychomancy.**<br>
    ~ magicks += Psychomancy
    Lesser Magick chosen: Psychomancy.
+ {not (magicks ? Evocation)} [Evocation.] **Evocation.**<br>
    ~ magicks += Evocation
    Lesser Magick chosen: Evocation.
-

Choose one additional Lesser Magick (6 of 6).
+ {not (magicks ? Sorcery)} [Sorcery.] **Sorcery.**<br>
    ~ magicks += Sorcery
    Lesser Magick chosen: Sorcery.
+ {not (magicks ? Enchantment)} [Enchantment.] **Enchantment.**<br>
    ~ magicks += Enchantment
    Lesser Magick chosen: Enchantment.
+ {not (magicks ? Elementalism)} [Elementalism.] **Elementalism.**<br>
    ~ magicks += Elementalism
    Lesser Magick chosen: Elementalism.
+ {not (magicks ? Alchemy)} [Alchemy.] **Alchemy.**<br>
    ~ magicks += Alchemy
    ~ gs_vet_sixth_alchemy = 1
    Lesser Magick chosen: Alchemy.
+ {not (magicks ? Prophecy)} [Prophecy.] **Prophecy.**<br>
    ~ magicks += Prophecy
    Lesser Magick chosen: Prophecy.
+ {not (magicks ? Psychomancy)} [Psychomancy.] **Psychomancy.**<br>
    ~ magicks += Psychomancy
    Lesser Magick chosen: Psychomancy.
+ {not (magicks ? Evocation)} [Evocation.] **Evocation.**<br>
    ~ magicks += Evocation
    Lesser Magick chosen: Evocation.
-

Lesser Magicks: {magicks}

// Higher Magicks, veteran shape (decisions.log (b)): first any
// prior Higher picks are entered in the prior loop (none can arise
// from Books 1-3, where the Higher list did not exist), then picks
// are taken until five Higher Magicks are held in total. The pick
// loop keys on the held count, so entering prior picks can only
// shorten it, never overshoot the total.
- (vet_higher_prior_loop)
Choose a Higher Magick already held from an earlier adventure, or finish if you hold none.
Characters from the first three books hold none of these.
+ {LIST_COUNT(higher_magicks) < 5 and not (higher_magicks ? Thaumaturgy)} [Thaumaturgy.] **Thaumaturgy.**<br>
    ~ higher_magicks += Thaumaturgy
    Higher Magick kept: Thaumaturgy.
    -> vet_higher_prior_loop
+ {LIST_COUNT(higher_magicks) < 5 and not (higher_magicks ? Telergy)} [Telergy.] **Telergy.**<br>
    ~ higher_magicks += Telergy
    Higher Magick kept: Telergy.
    -> vet_higher_prior_loop
+ {LIST_COUNT(higher_magicks) < 5 and not (higher_magicks ? Physiurgy)} [Physiurgy.] **Physiurgy.**<br>
    ~ higher_magicks += Physiurgy
    Higher Magick kept: Physiurgy.
    -> vet_higher_prior_loop
+ {LIST_COUNT(higher_magicks) < 5 and not (higher_magicks ? Theurgy)} [Theurgy.] **Theurgy.**<br>
    ~ higher_magicks += Theurgy
    ~ gs_vet_theurgy_prior = 1
    Higher Magick kept: Theurgy.
    -> vet_higher_prior_loop
+ {LIST_COUNT(higher_magicks) < 5 and not (higher_magicks ? Visionary)} [Visionary.] **Visionary.**<br>
    ~ higher_magicks += Visionary
    Higher Magick kept: Visionary.
    -> vet_higher_prior_loop
+ {LIST_COUNT(higher_magicks) < 5 and not (higher_magicks ? Necromancy)} [Necromancy.] **Necromancy.**<br>
    ~ higher_magicks += Necromancy
    Higher Magick kept: Necromancy.
    -> vet_higher_prior_loop
+ [Done.] **Done.**<br>
-

- (vet_higher_pick_loop)
{LIST_COUNT(higher_magicks) >= 5: -> vet_after_higher_picks}
Choose a Higher Magick. Higher Magicks held: {LIST_COUNT(higher_magicks)} of 5.
+ {not (higher_magicks ? Thaumaturgy)} [Thaumaturgy.] **Thaumaturgy.**<br>
    ~ higher_magicks += Thaumaturgy
    Higher Magick chosen: Thaumaturgy.
    -> vet_higher_pick_loop
+ {not (higher_magicks ? Telergy)} [Telergy.] **Telergy.**<br>
    ~ higher_magicks += Telergy
    Higher Magick chosen: Telergy.
    -> vet_higher_pick_loop
+ {not (higher_magicks ? Physiurgy)} [Physiurgy.] **Physiurgy.**<br>
    ~ higher_magicks += Physiurgy
    Higher Magick chosen: Physiurgy.
    -> vet_higher_pick_loop
+ {not (higher_magicks ? Theurgy)} [Theurgy.] **Theurgy.**<br>
    ~ higher_magicks += Theurgy
    ~ gs_vet_theurgy_new = 1
    Higher Magick chosen: Theurgy.
    -> vet_higher_pick_loop
+ {not (higher_magicks ? Visionary)} [Visionary.] **Visionary.**<br>
    ~ higher_magicks += Visionary
    Higher Magick chosen: Visionary.
    -> vet_higher_pick_loop
+ {not (higher_magicks ? Necromancy)} [Necromancy.] **Necromancy.**<br>
    ~ higher_magicks += Necromancy
    Higher Magick chosen: Necromancy.
    -> vet_higher_pick_loop
-

- (vet_after_higher_picks)
Higher Magicks: {higher_magicks}
{ (gs_vet_sixth_alchemy == 1) or ((gs_vet_alch_prior == 0) and ((gs_vet_theurgy_new == 1) or (gs_vet_theurgy_prior == 1))):
    ~ has_herb_pouch = 1
    ~ herb_pouch_items += EmptyVial
    ~ herb_pouch_items += Saltpetre
    ~ herb_pouch_items += Sulphur
    ~ empty_vials = 2
    Herb Pouch taken: 2 empty Vials, Saltpetre, Sulphur. Pouch maximum 8.
}

- (vet_gear_start)
Kept equipment: for each item below, take it only if you held it at the end of the earlier adventure. Everything starts on a fresh chart and no new equipment is issued, except the Herb Pouch grant above when Alchemy was just chosen as the sixth Magick or Theurgy was just selected without Alchemy, and the Moonstone choice at the end of this chart.

Item: Wizard's Staff.
+ [Take the Wizard's Staff.] **Take the Wizard's Staff.**<br>
    ~ staff_lost = 0
    Wizard's Staff taken. The Staff is your automatic weapon.
+ [Leave the Wizard's Staff.] **Leave the Wizard's Staff.**<br>
    ~ staff_lost = 1
    Left behind: Wizard's Staff.
-

Item: Map.
+ [Take the Map.] **Take the Map.**<br>
    ~ special_items += Map
    Special Item taken: Map.
+ [Leave the Map.] **Leave the Map.**<br>
    Left behind: Map.
-
- (vet_meals_loop)
Enter the Meals kept from the earlier adventure (maximum 8 including Backpack items).
Current entry: {gs_vet_meals} (range 0 to 8).
+ {gs_vet_meals < 8} [Raise by 1.] **Raise by 1.**<br>
    ~ gs_vet_meals = gs_vet_meals + 1
    -> vet_meals_loop
+ {gs_vet_meals > 0} [Lower by 1.] **Lower by 1.**<br>
    ~ gs_vet_meals = gs_vet_meals - 1
    -> vet_meals_loop
+ [Done.] **Done.**<br>
    ~ meals = gs_vet_meals
    Meals kept: {meals}.
-

~ nobles = 0
Nobles: {nobles}.

Item: Jewelled Dagger.
+ [Take the Jewelled Dagger.] **Take the Jewelled Dagger.**<br>
    ~ special_items += JewelledDagger
    ~ has_dagger = 1
    ~ gs_side_weapon = 1
    Special Item taken: Jewelled Dagger.
+ [Leave the Jewelled Dagger.] **Leave the Jewelled Dagger.**<br>
    Left behind: Jewelled Dagger.
-

Item: Other Weapon.
+ [Take the Other Weapon.] **Take the Other Weapon.**<br>
    ~ special_items += OtherWeapon
    ~ gs_side_weapon = 1
    Special Item taken: Other Weapon.
+ [Leave the Other Weapon.] **Leave the Other Weapon.**<br>
    Left behind: Other Weapon.
-

Item: Silver Knife.
+ [Take the Silver Knife.] **Take the Silver Knife.**<br>
    ~ special_items += SilverKnife
    ~ gs_side_weapon = 1
    Special Item taken: Silver Knife.
+ [Leave the Silver Knife.] **Leave the Silver Knife.**<br>
    Left behind: Silver Knife.
-

Item: Gaoler's Keys.
+ [Take the Gaoler's Keys.] **Take the Gaoler's Keys.**<br>
    ~ special_items += GaolersKeys
    Special Item taken: Gaoler's Keys.
+ [Leave the Gaoler's Keys.] **Leave the Gaoler's Keys.**<br>
    Left behind: Gaoler's Keys.
-

Item: Medallion.
+ [Take the Medallion.] **Take the Medallion.**<br>
    ~ special_items += Medallion
    Special Item taken: Medallion.
+ [Leave the Medallion.] **Leave the Medallion.**<br>
    Left behind: Medallion.
-

Item: Silver Charm.
+ [Take the Silver Charm.] **Take the Silver Charm.**<br>
    ~ special_items += SilverCharm
    Special Item taken: Silver Charm.
+ [Leave the Silver Charm.] **Leave the Silver Charm.**<br>
    Left behind: Silver Charm.
-

Item: Amulet.
+ [Take the Amulet.] **Take the Amulet.**<br>
    ~ special_items += Amulet
    Special Item taken: Amulet.
+ [Leave the Amulet.] **Leave the Amulet.**<br>
    Left behind: Amulet.
-

Item: Black Rod.
+ [Take the Black Rod.] **Take the Black Rod.**<br>
    ~ special_items += BlackRod
    Special Item taken: Black Rod.
+ [Leave the Black Rod.] **Leave the Black Rod.**<br>
    Left behind: Black Rod.
-

Item: Gold Tooth.
+ [Take the Gold Tooth.] **Take the Gold Tooth.**<br>
    ~ special_items += GoldTooth
    Special Item taken: Gold Tooth.
+ [Leave the Gold Tooth.] **Leave the Gold Tooth.**<br>
    Left behind: Gold Tooth.
-

Item: Chaksu Pipes.
+ [Take the Chaksu Pipes.] **Take the Chaksu Pipes.**<br>
    ~ special_items += ChaksuPipes
    Special Item taken: Chaksu Pipes.
+ [Leave the Chaksu Pipes.] **Leave the Chaksu Pipes.**<br>
    Left behind: Chaksu Pipes.
-

Item: Mind Gem.
+ [Take the Mind Gem.] **Take the Mind Gem.**<br>
    ~ special_items += MindGem
    Special Item taken: Mind Gem.
+ [Leave the Mind Gem.] **Leave the Mind Gem.**<br>
    Left behind: Mind Gem.
-

Item: Sheath.
+ [Take the Sheath.] **Take the Sheath.**<br>
    ~ special_items += Sheath
    Special Item taken: Sheath.
+ [Leave the Sheath.] **Leave the Sheath.**<br>
    Left behind: Sheath.
-

Item: Magic Talisman.
+ [Take the Magic Talisman.] **Take the Magic Talisman.**<br>
    ~ special_items += MagicTalisman
    Special Item taken: Magic Talisman.
+ [Leave the Magic Talisman.] **Leave the Magic Talisman.**<br>
    Left behind: Magic Talisman.
-

Item: Ezeran Acid (in a Vial).
+ [Take the Ezeran Acid (in a Vial).] **Take the Ezeran Acid (in a Vial).**<br>
    ~ special_items += EzeranAcid
    Special Item taken: Ezeran Acid (in a Vial).
+ [Leave the Ezeran Acid (in a Vial).] **Leave the Ezeran Acid (in a Vial).**<br>
    Left behind: Ezeran Acid (in a Vial).
-

Item: Gyronome.
+ [Take the Gyronome.] **Take the Gyronome.**<br>
    ~ special_items += Gyronome
    Special Item taken: Gyronome.
+ [Leave the Gyronome.] **Leave the Gyronome.**<br>
    Left behind: Gyronome.
-

Item: Prism.
+ [Take the Prism.] **Take the Prism.**<br>
    ~ special_items += Prism
    Special Item taken: Prism.
+ [Leave the Prism.] **Leave the Prism.**<br>
    Left behind: Prism.
-

Item: Bunch of Keys.
+ [Take the Bunch of Keys.] **Take the Bunch of Keys.**<br>
    ~ special_items += BunchOfKeys
    Special Item taken: Bunch of Keys.
+ [Leave the Bunch of Keys.] **Leave the Bunch of Keys.**<br>
    Left behind: Bunch of Keys.
-

Item: Eagle Key.
+ [Take the Eagle Key.] **Take the Eagle Key.**<br>
    ~ special_items += EagleKey
    Special Item taken: Eagle Key.
+ [Leave the Eagle Key.] **Leave the Eagle Key.**<br>
    Left behind: Eagle Key.
-

Item: Wolf Key.
+ [Take the Wolf Key.] **Take the Wolf Key.**<br>
    ~ special_items += WolfKey
    Special Item taken: Wolf Key.
+ [Leave the Wolf Key.] **Leave the Wolf Key.**<br>
    Left behind: Wolf Key.
-

Item: Dragon Key.
+ [Take the Dragon Key.] **Take the Dragon Key.**<br>
    ~ special_items += DragonKey
    Special Item taken: Dragon Key.
+ [Leave the Dragon Key.] **Leave the Dragon Key.**<br>
    Left behind: Dragon Key.
-

Item: Emerald Medallion.
+ [Take the Emerald Medallion.] **Take the Emerald Medallion.**<br>
    ~ special_items += EmeraldMedallion
    Special Item taken: Emerald Medallion.
+ [Leave the Emerald Medallion.] **Leave the Emerald Medallion.**<br>
    Left behind: Emerald Medallion.
-

Item: Silver Coin.
+ [Take the Silver Coin.] **Take the Silver Coin.**<br>
    ~ special_items += SilverCoin
    Special Item taken: Silver Coin.
+ [Leave the Silver Coin.] **Leave the Silver Coin.**<br>
    Left behind: Silver Coin.
-

Item: Gold Coin.
+ [Take the Gold Coin.] **Take the Gold Coin.**<br>
    ~ special_items += GoldCoin
    Special Item taken: Gold Coin.
+ [Leave the Gold Coin.] **Leave the Gold Coin.**<br>
    Left behind: Gold Coin.
-

Item: Spear.
+ [Take the Spear.] **Take the Spear.**<br>
    ~ special_items += Spear
    ~ gs_side_weapon = 1
    Special Item taken: Spear.
+ [Leave the Spear.] **Leave the Spear.**<br>
    Left behind: Spear.
-

- (vet_copper_loop)
Enter the Copper Coins kept from the earlier adventure. Special Items have no printed cap, so keep raising until the count is right, then finish.
Current entry: {gs_vet_copper} Copper Coins.
+ [Keep one more coin.] **Keep one more coin.**<br>
    ~ gs_vet_copper = gs_vet_copper + 1
    -> vet_copper_loop
+ {gs_vet_copper > 0} [Keep one fewer coin.] **Keep one fewer coin.**<br>
    ~ gs_vet_copper = gs_vet_copper - 1
    -> vet_copper_loop
+ [Done.] **Done.**<br>
    ~ copper_coins = gs_vet_copper
    { gs_vet_copper > 0:
        ~ special_items += CopperCoin
    }
    Copper Coins kept: {copper_coins}.
-
// Backpack keeps: the Take choice is offered only while the
// Backpack load (maximum 8 including Meals) has room.
{backpack_count() >= 8:
    {""}**Backpack full:** the Backpack already holds 8 items including Meals, so the Backpack items below must be left behind.
}
Item: Pink Liquid.
+ {backpack_count() < 8} [Take the Pink Liquid.] **Take the Pink Liquid.**<br>
    ~ backpack_items += PinkLiquid
    Backpack item taken: Pink Liquid.
+ [Leave the Pink Liquid.] **Leave the Pink Liquid.**<br>
    Left behind: Pink Liquid.
-

Item: Torch.
+ {backpack_count() < 8} [Take the Torch.] **Take the Torch.**<br>
    ~ backpack_items += Torch
    Backpack item taken: Torch.
+ [Leave the Torch.] **Leave the Torch.**<br>
    Left behind: Torch.
-

Item: Tinderbox.
+ {backpack_count() < 8} [Take the Tinderbox.] **Take the Tinderbox.**<br>
    ~ backpack_items += Tinderbox
    Backpack item taken: Tinderbox.
+ [Leave the Tinderbox.] **Leave the Tinderbox.**<br>
    Left behind: Tinderbox.
-

Item: Rope.
+ {backpack_count() < 8} [Take the Rope.] **Take the Rope.**<br>
    ~ backpack_items += Rope
    Backpack item taken: Rope.
+ [Leave the Rope.] **Leave the Rope.**<br>
    Left behind: Rope.
-

Item: Jade Stones.
+ {backpack_count() < 8} [Take the Jade Stones.] **Take the Jade Stones.**<br>
    ~ backpack_items += JadeStones
    Backpack item taken: Jade Stones.
+ [Leave the Jade Stones.] **Leave the Jade Stones.**<br>
    Left behind: Jade Stones.
-

Item: Kazim Stone.
+ {backpack_count() < 8} [Take the Kazim Stone.] **Take the Kazim Stone.**<br>
    ~ backpack_items += KazimStone
    Backpack item taken: Kazim Stone.
+ [Leave the Kazim Stone.] **Leave the Kazim Stone.**<br>
    Left behind: Kazim Stone.
-

Item: Pestle and Mortar.
+ {backpack_count() < 8} [Take the Pestle and Mortar.] **Take the Pestle and Mortar.**<br>
    ~ backpack_items += PestleAndMortar
    Backpack item taken: Pestle and Mortar.
+ [Leave the Pestle and Mortar.] **Leave the Pestle and Mortar.**<br>
    Left behind: Pestle and Mortar.
-

Item: Naphtha.
+ {backpack_count() < 8} [Take the Naphtha.] **Take the Naphtha.**<br>
    ~ backpack_items += Naphtha
    Backpack item taken: Naphtha.
+ [Leave the Naphtha.] **Leave the Naphtha.**<br>
    Left behind: Naphtha.
-

Item: Graveweed Essence.
+ {backpack_count() < 8} [Take the Graveweed Essence.] **Take the Graveweed Essence.**<br>
    ~ backpack_items += GraveweedEssence
    Backpack item taken: Graveweed Essence.
+ [Leave the Graveweed Essence.] **Leave the Graveweed Essence.**<br>
    Left behind: Graveweed Essence.
-

Item: Alether.
+ {backpack_count() < 8} [Take the Alether.] **Take the Alether.**<br>
    ~ backpack_items += Alether
    Backpack item taken: Alether.
+ [Leave the Alether.] **Leave the Alether.**<br>
    Left behind: Alether.
-

Item: Rendalim Elixir.
+ {backpack_count() < 8} [Take the Rendalim Elixir.] **Take the Rendalim Elixir.**<br>
    ~ backpack_items += RendalimElixir
    Backpack item taken: Rendalim Elixir.
+ [Leave the Rendalim Elixir.] **Leave the Rendalim Elixir.**<br>
    Left behind: Rendalim Elixir.
-

Item: Calacena Mushrooms.
+ {backpack_count() < 8} [Take the Calacena Mushrooms.] **Take the Calacena Mushrooms.**<br>
    ~ backpack_items += CalacenaMushrooms
    Backpack item taken: Calacena Mushrooms.
+ [Leave the Calacena Mushrooms.] **Leave the Calacena Mushrooms.**<br>
    Left behind: Calacena Mushrooms.
-

Item: Shianti Tome.
+ {backpack_count() < 8} [Take the Shianti Tome.] **Take the Shianti Tome.**<br>
    ~ backpack_items += ShiantiTome
    Backpack item taken: Shianti Tome.
+ [Leave the Shianti Tome.] **Leave the Shianti Tome.**<br>
    Left behind: Shianti Tome.
-

Item: Potion of Healing.
+ {backpack_count() < 8} [Take the Potion of Healing.] **Take the Potion of Healing.**<br>
    ~ backpack_items += PotionOfHealing
    Backpack item taken: Potion of Healing.
+ [Leave the Potion of Healing.] **Leave the Potion of Healing.**<br>
    Left behind: Potion of Healing.
-

Item: Parchment.
+ {backpack_count() < 8} [Take the Parchment.] **Take the Parchment.**<br>
    ~ backpack_items += Parchment
    Backpack item taken: Parchment.
+ [Leave the Parchment.] **Leave the Parchment.**<br>
    Left behind: Parchment.
-

Item: Glass Rod.
+ {backpack_count() < 8} [Take the Glass Rod.] **Take the Glass Rod.**<br>
    ~ backpack_items += GlassRod
    Backpack item taken: Glass Rod.
+ [Leave the Glass Rod.] **Leave the Glass Rod.**<br>
    Left behind: Glass Rod.
-

Item: Crystal Tower Keys.
+ {backpack_count() < 8} [Take the Crystal Tower Keys.] **Take the Crystal Tower Keys.**<br>
    ~ backpack_items += CrystalTowerKeys
    Backpack item taken: Crystal Tower Keys.
+ [Leave the Crystal Tower Keys.] **Leave the Crystal Tower Keys.**<br>
    Left behind: Crystal Tower Keys.
-

- (vet_laumspur_loop)
Enter the Laumspur doses kept in the Backpack (maximum 8 including Meals).
Current entry: {gs_vet_laumspur} doses.
+ {gs_vet_laumspur + backpack_count() < 8} [Keep one more.] **Keep one more.**<br>
    ~ gs_vet_laumspur = gs_vet_laumspur + 1
    -> vet_laumspur_loop
+ {gs_vet_laumspur > 0} [Keep one fewer.] **Keep one fewer.**<br>
    ~ gs_vet_laumspur = gs_vet_laumspur - 1
    -> vet_laumspur_loop
+ [Done.] **Done.**<br>
    { gs_vet_laumspur > 0:
        ~ backpack_items += LaumspurDose
    }
    ~ laumspur_doses = gs_vet_laumspur
    Laumspur doses kept in Backpack: {laumspur_doses}.
-

- (vet_elessin_loop)
Enter the Elessin Pipes kept in the Backpack (maximum 8 including Meals).
Current entry: {gs_vet_elessin} pipes.
+ {gs_vet_elessin + backpack_count() < 8} [Keep one more.] **Keep one more.**<br>
    ~ gs_vet_elessin = gs_vet_elessin + 1
    -> vet_elessin_loop
+ {gs_vet_elessin > 0} [Keep one fewer.] **Keep one fewer.**<br>
    ~ gs_vet_elessin = gs_vet_elessin - 1
    -> vet_elessin_loop
+ [Done.] **Done.**<br>
    { gs_vet_elessin > 0:
        ~ backpack_items += ElessinPipe
    }
    ~ elessin_pipes = gs_vet_elessin
    Elessin Pipes kept: {elessin_pipes}.
-

- (vet_emerald_bp_loop)
Enter the extra Emerald Medallions kept in the Backpack, beyond any Special Item medallion taken above (maximum 8 including Meals).
Current entry: {gs_vet_emerald_bp} medallions.
+ {gs_vet_emerald_bp + backpack_count() < 8} [Keep one more.] **Keep one more.**<br>
    ~ gs_vet_emerald_bp = gs_vet_emerald_bp + 1
    -> vet_emerald_bp_loop
+ {gs_vet_emerald_bp > 0} [Keep one fewer.] **Keep one fewer.**<br>
    ~ gs_vet_emerald_bp = gs_vet_emerald_bp - 1
    -> vet_emerald_bp_loop
+ [Done.] **Done.**<br>
    ~ emerald_medallions = gs_vet_emerald_bp
    Emerald Medallions kept in Backpack: {emerald_medallions}.
-

// Pouch keeps are offered only when Alchemy came from the prior
// five. When Alchemy was not among the prior five, the pouch was
// either granted fresh above (sixth Alchemy, or Theurgy without
// Alchemy) or not held at all, and there is nothing to toggle.
{gs_vet_alch_prior == 0: -> vet_moonstone_choice}

- (vet_pouch_toggles)
~ has_herb_pouch = 1
Herb Pouch keeps: for each item below, take it only if you held it in the Herb Pouch at the end of the earlier adventure. The Take choice is offered only while the Pouch load (maximum 8) has room.

Item: Saltpetre.
+ {herb_pouch_count() < 8} [Take the Saltpetre.] **Take the Saltpetre.**<br>
    ~ herb_pouch_items += Saltpetre
    ~ has_herb_pouch = 1
    Herb Pouch item taken: Saltpetre.
+ [Leave the Saltpetre.] **Leave the Saltpetre.**<br>
    Left behind: Saltpetre.
-

Item: Sulphur.
+ {herb_pouch_count() < 8} [Take the Sulphur.] **Take the Sulphur.**<br>
    ~ herb_pouch_items += Sulphur
    ~ has_herb_pouch = 1
    Herb Pouch item taken: Sulphur.
+ [Leave the Sulphur.] **Leave the Sulphur.**<br>
    Left behind: Sulphur.
-

Item: Ezeran Crystals.
+ {herb_pouch_count() < 8} [Take the Ezeran Crystals.] **Take the Ezeran Crystals.**<br>
    ~ herb_pouch_items += EzeranCrystals
    ~ has_herb_pouch = 1
    Herb Pouch item taken: Ezeran Crystals.
+ [Leave the Ezeran Crystals.] **Leave the Ezeran Crystals.**<br>
    Left behind: Ezeran Crystals.
-

Item: Yabari Ointment.
+ {herb_pouch_count() < 8} [Take the Yabari Ointment.] **Take the Yabari Ointment.**<br>
    ~ herb_pouch_items += YabariOintment
    ~ has_herb_pouch = 1
    Herb Pouch item taken: Yabari Ointment.
+ [Leave the Yabari Ointment.] **Leave the Yabari Ointment.**<br>
    Left behind: Yabari Ointment.
-

Item: Karmo Potion.
+ {herb_pouch_count() < 8} [Take the Karmo Potion.] **Take the Karmo Potion.**<br>
    ~ herb_pouch_items += KarmoPotion
    ~ has_herb_pouch = 1
    Herb Pouch item taken: Karmo Potion.
+ [Leave the Karmo Potion.] **Leave the Karmo Potion.**<br>
    Left behind: Karmo Potion.
-

- (vet_vials_loop)
Enter the empty Vials kept in the Herb Pouch (maximum 8).
Current entry: {gs_vet_vials} empty Vials.
+ {gs_vet_vials + herb_pouch_count() < 8} [Keep one more.] **Keep one more.**<br>
    ~ gs_vet_vials = gs_vet_vials + 1
    -> vet_vials_loop
+ {gs_vet_vials > 0} [Keep one fewer.] **Keep one fewer.**<br>
    ~ gs_vet_vials = gs_vet_vials - 1
    -> vet_vials_loop
+ [Done.] **Done.**<br>
    { gs_vet_vials > 0:
        ~ herb_pouch_items += EmptyVial
    }
    ~ empty_vials = gs_vet_vials
    { gs_vet_vials > 0:
        ~ has_herb_pouch = 1
    }
    Empty Vials kept: {empty_vials}.
-

- (vet_azawood_loop)
Enter the Azawood Leaves kept in the Herb Pouch (maximum 8).
Current entry: {gs_vet_azawood} leaves.
+ {gs_vet_azawood + herb_pouch_count() < 8} [Keep one more.] **Keep one more.**<br>
    ~ gs_vet_azawood = gs_vet_azawood + 1
    -> vet_azawood_loop
+ {gs_vet_azawood > 0} [Keep one fewer.] **Keep one fewer.**<br>
    ~ gs_vet_azawood = gs_vet_azawood - 1
    -> vet_azawood_loop
+ [Done.] **Done.**<br>
    { gs_vet_azawood > 0:
        ~ herb_pouch_items += AzawoodLeaf
    }
    ~ azawood_leaves = gs_vet_azawood
    { gs_vet_azawood > 0:
        ~ has_herb_pouch = 1
    }
    Azawood Leaves kept: {azawood_leaves}.
-

- (vet_pouch_laumspur_loop)
Enter the Laumspur doses kept in the Herb Pouch (maximum 8).
Current entry: {gs_vet_pouch_laumspur} doses.
+ {gs_vet_pouch_laumspur + herb_pouch_count() < 8} [Keep one more.] **Keep one more.**<br>
    ~ gs_vet_pouch_laumspur = gs_vet_pouch_laumspur + 1
    -> vet_pouch_laumspur_loop
+ {gs_vet_pouch_laumspur > 0} [Keep one fewer.] **Keep one fewer.**<br>
    ~ gs_vet_pouch_laumspur = gs_vet_pouch_laumspur - 1
    -> vet_pouch_laumspur_loop
+ [Done.] **Done.**<br>
    ~ pouch_laumspur_doses = gs_vet_pouch_laumspur
    { gs_vet_pouch_laumspur > 0:
        ~ has_herb_pouch = 1
    }
    Laumspur doses kept in Herb Pouch: {pouch_laumspur_doses}.
-

- (vet_senara_buds_loop)
Enter the Senara Buds kept in the Herb Pouch (maximum 8).
Current entry: {gs_vet_senara_buds} buds.
+ {gs_vet_senara_buds + herb_pouch_count() < 8} [Keep one more.] **Keep one more.**<br>
    ~ gs_vet_senara_buds = gs_vet_senara_buds + 1
    -> vet_senara_buds_loop
+ {gs_vet_senara_buds > 0} [Keep one fewer.] **Keep one fewer.**<br>
    ~ gs_vet_senara_buds = gs_vet_senara_buds - 1
    -> vet_senara_buds_loop
+ [Done.] **Done.**<br>
    { gs_vet_senara_buds > 0:
        ~ herb_pouch_items += SenaraBud
    }
    ~ senara_buds = gs_vet_senara_buds
    { gs_vet_senara_buds > 0:
        ~ has_herb_pouch = 1
    }
    Senara Buds kept: {senara_buds}.
-

- (vet_senara_potions_loop)
Enter the Senara Potions kept in the Herb Pouch (maximum 8).
Current entry: {gs_vet_senara_potions} potions.
+ {gs_vet_senara_potions + herb_pouch_count() < 8} [Keep one more.] **Keep one more.**<br>
    ~ gs_vet_senara_potions = gs_vet_senara_potions + 1
    -> vet_senara_potions_loop
+ {gs_vet_senara_potions > 0} [Keep one fewer.] **Keep one fewer.**<br>
    ~ gs_vet_senara_potions = gs_vet_senara_potions - 1
    -> vet_senara_potions_loop
+ [Done.] **Done.**<br>
    { gs_vet_senara_potions > 0:
        ~ herb_pouch_items += SenaraPotion
    }
    ~ senara_potions = gs_vet_senara_potions
    { gs_vet_senara_potions > 0:
        ~ has_herb_pouch = 1
    }
    Senara Potions kept: {senara_potions}.
-

- (vet_moonstone_choice)
Choose how to carry the Moonstone. This choice fixes where it is carried for this adventure.
+ [Carry the Moonstone in your hand.] **Carry the Moonstone in your hand.**<br>
    ~ backpack_items += Moonstone
    ~ gs_moonstone_held = 1
    ~ gs_moonstone_in_backpack = 0
    Moonstone carried in hand (no Backpack slot).
+ {backpack_count() < 8} [Carry the Moonstone in your Backpack.] **Carry the Moonstone in your Backpack.**<br>
    ~ backpack_items += Moonstone
    ~ gs_moonstone_held = 1
    ~ gs_moonstone_in_backpack = 1
    Moonstone carried in Backpack (1 slot).
-

- (vet_summary)
Lesser Magicks: {magicks}
Higher Magicks: {higher_magicks}
COMBAT SKILL: {gs_cs}
WILLPOWER: {gs_willpower}
ENDURANCE: {gs_end}
Meals: {meals}
Nobles: {nobles}
Backpack load: {backpack_count()} of 8.
{ has_herb_pouch:
    Herb Pouch load: {herb_pouch_count()} of 8.
}
{ gs_moonstone_in_backpack != 0:
    Moonstone carried in Backpack.
- else:
    Moonstone carried in hand.
}
->->

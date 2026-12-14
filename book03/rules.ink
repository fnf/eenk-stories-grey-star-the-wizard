// rules.ink - Grey Star Book 3 per-book rules (original code for this repo).
// Included after engine/crt.ink and engine/toolkit.ink by the Book 3 main.
// Creation: a fresh character rolls CS/WILLPOWER/ENDURANCE, chooses
// 5 of 7 Lesser Magicks, and takes the standard starting gear (no
// creation gift in this book). A veteran instead follows the hybrid
// ruling (see decisions.log): the menu offers both retaining the
// previous CS/ENDURANCE by stepper and re-rolling all scores, with
// WILLPOWER always re-picked as RNT plus a tier bonus, the prior
// five Magicks plus one additional Magick, and every kept item
// taken onto a fresh equipment chart (pouch contents included).
// Item LISTs below are the fresh Book 3 lists: every item obtainable
// in the earlier books (the veteran keep-all scope) plus the
// starting gear and the Book 3-only additions coded by the enrich
// passes (see decisions.log (h); those have no veteran toggles).
// Every identifier sits in exactly one LIST.

// ---------- Per-book state ----------
// Backpack: carried items other than Meals (engine meals var).
// Maximum 8 including Meals, enforced by backpack_count() checks
// below and in the enrich passes. LaumspurDose counts per dose in
// laumspur_doses (each potion is one article).
LIST BackpackItems = LaumspurDose, PinkLiquid, Torch, Tinderbox, Rope, JadeStones, KazimStone, PestleAndMortar, Naphtha, GraveweedEssence, Alether, RendalimElixir, CalacenaMushrooms, ShiantiTome, PotionOfHealing, Parchment, GlassRod, CrystalTowerKeys, ElessinPipe
VAR backpack_items = ()

// Herb Pouch (Alchemy only): maximum 8. EmptyVial counts per vial
// in empty_vials and AzawoodLeaf per leaf in azawood_leaves;
// pouch_laumspur_doses counts Laumspur doses stored in the pouch
// (kept separate from the Backpack dose count, series pattern).
LIST HerbPouchItems = EmptyVial, Saltpetre, Sulphur, AzawoodLeaf, KarmoPotion, EzeranCrystals, YabariOintment, SenaraBud, SenaraPotion
VAR herb_pouch_items = ()
VAR empty_vials = 0
VAR has_herb_pouch = 0
VAR azawood_leaves = 0

// Special Items carried outside the Backpack. Map is granted at
// fresh creation; on the veteran path it is a keep toggle like
// every other Special Item below.
LIST SpecialItems = Map, JewelledDagger, GaolersKeys, Medallion, SilverCharm, Amulet, OtherWeapon, SilverKnife, BlackRod, GoldTooth, ChaksuPipes, MindGem, Sheath, MagicTalisman, Gyronome, Prism, BunchOfKeys, EagleKey, WolfKey, DragonKey, SpiderKey, EmeraldMedallion, CopperCoin, SilverCoin, GoldCoin, Spear, EzeranAcid
VAR special_items = ()

// Dose/leaf counts (no room or set semantics would lose them).
VAR laumspur_doses = 0
VAR pouch_laumspur_doses = 0
VAR elessin_pipes = 0
VAR emerald_medallions = 0
VAR copper_coins = 0
VAR senara_buds = 0
VAR senara_potions = 0
VAR backpack_lost = 0
VAR gs_gyronome_blessed = 0
VAR gs_door_opened = 0
VAR gs_key_eagle = 0
VAR gs_key_wolf = 0
VAR gs_key_dragon = 0
VAR gs_key_spider = 0
VAR gs_weapon_confiscated = 0
VAR gs_staff_confiscated = 0

// Veteran-entry scratch values (global vars, reset on entry to
// new_character; gs_ prefix keeps them in the untracked-stat
// class like the other gs_ engine state).
VAR gs_vet_cs = 15
VAR gs_vet_end = 20
VAR gs_vet_tier = 20
VAR gs_vet_retain = 0
VAR gs_vet_alch_prior = 0
VAR gs_vet_sixth_alchemy = 0
VAR gs_vet_meals = 0
VAR gs_vet_laumspur = 0
VAR gs_vet_vials = 0
VAR gs_vet_azawood = 0
VAR gs_vet_pouch_laumspur = 0

// ---------- Capacity helpers ----------
=== function backpack_count() ===
// Current backpack load (maximum 8): Meals var, Laumspur doses by
// count, and one per other distinct Backpack member held.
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
~ bp_count = bp_count + emerald_medallions
~ return bp_count

=== function herb_pouch_count() ===
// Current pouch load (maximum 8): empty vials and Azawood leaves
// by count, pouch Laumspur doses by count, each other distinct
// Herb Pouch member once.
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
~ hp_count = hp_count + pouch_laumspur_doses
~ return hp_count

// ---------- Character creation (tunnel) ----------
// Called as a tunnel from the book main: -> new_character ->
// Rolls are silent; only the resulting stat lines are shown.
// Entry is by button choices only (steppers, no typed input).
=== new_character ===
~ magicks = ()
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
~ gs_vet_end = 20
~ gs_vet_tier = 20
~ gs_vet_retain = 0
~ gs_vet_alch_prior = 0
~ gs_vet_sixth_alchemy = 0
~ gs_vet_meals = 0
~ gs_vet_laumspur = 0
~ gs_vet_vials = 0
~ gs_vet_azawood = 0
~ gs_vet_pouch_laumspur = 0
~ elessin_pipes = 0
~ emerald_medallions = 0
~ copper_coins = 0
~ senara_buds = 0
~ senara_potions = 0
~ backpack_lost = 0
~ gs_gyronome_blessed = 0
~ gs_door_opened = 0
~ gs_key_eagle = 0
~ gs_key_wolf = 0
~ gs_key_dragon = 0
~ gs_key_spider = 0
~ gs_weapon_confiscated = 0
~ gs_staff_confiscated = 0

Choose how to start this adventure.
+ [New character.] **New character.**<br>
    -> fresh_creation
+ [Veteran of an earlier book.] **Veteran of an earlier book.**<br>
    -> vet_path_menu
- (fresh_creation)
// Fresh creation: identical stat rolls to Books 1-2, no gift choice.
~ temp rnt_cs = roll_rnt()
~ gs_cs = rnt_cs + 10
COMBAT SKILL: {gs_cs}
~ temp rnt_wil = roll_rnt()
~ gs_willpower = rnt_wil + 20
WILLPOWER: {gs_willpower}
~ temp rnt_end = roll_rnt()
~ gs_end = rnt_end + 20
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

Lesser Magicks: {magicks}
~ meals = 4
Meals: {meals}. Backpack maximum 8 including Meals.
~ nobles = 0
Nobles: {nobles}.
Wizard's Staff taken. The Staff is your automatic weapon.
~ special_items += Map
Special Item taken: Map.
{ magicks ? Alchemy:
    ~ has_herb_pouch = 1
    ~ herb_pouch_items += EmptyVial
    ~ herb_pouch_items += Saltpetre
    ~ herb_pouch_items += Sulphur
    ~ empty_vials = 2
    Herb Pouch taken: 2 empty Vials, Saltpetre, Sulphur. Pouch maximum 8.
}

Lesser Magicks: {magicks}
COMBAT SKILL: {gs_cs}
WILLPOWER: {gs_willpower}
ENDURANCE: {gs_end}
Meals: {meals}
Nobles: {nobles}
->->

// Veteran (hybrid ruling, decisions.log): both the retain and the
// re-roll readings are offered. WILLPOWER is always re-picked as
// RNT plus the tier bonus for the earlier books completed.
- (vet_path_menu)
Choose how COMBAT SKILL and ENDURANCE are set. WILLPOWER is re-picked either way, next.
+ [Retain the COMBAT SKILL and ENDURANCE already held.] **Retain COMBAT SKILL and ENDURANCE.**<br>
    ~ gs_vet_retain = 1
    -> vet_cs_loop
+ [Roll all scores anew.] **Roll all scores anew.**<br>
    ~ gs_vet_retain = 0
    -> vet_fresh_roll

- (vet_fresh_roll)
~ temp rnt_vcs = roll_rnt()
~ gs_cs = rnt_vcs + 10
COMBAT SKILL: {gs_cs}
~ temp rnt_vend = roll_rnt()
~ gs_end = rnt_vend + 20
~ gs_end_max = gs_end
ENDURANCE: {gs_end}
-> vet_will_tier_menu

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

- (vet_end_loop)
Enter the ENDURANCE carried over from the earlier book.
Current entry: {gs_vet_end} (range 1 to 29).
+ {gs_vet_end < 29} [Raise by 1.] **Raise by 1.**<br>
    ~ gs_vet_end = gs_vet_end + 1
    -> vet_end_loop
+ {gs_vet_end > 1} [Lower by 1.] **Lower by 1.**<br>
    ~ gs_vet_end = gs_vet_end - 1
    -> vet_end_loop
+ [Done.] **Done.**<br>
-

- (vet_will_tier_menu)
WILLPOWER is now re-picked. Choose the earlier books completed, then roll.
+ [First adventure (no earlier book completed): +20.] **First adventure: +20.**<br>
    ~ gs_vet_tier = 20
    ~ gs_willpower = roll_rnt() + gs_vet_tier
    WILLPOWER: {gs_willpower}.
    -> vet_after_will
+ [Book 1 only, or Book 2 only, completed: +25.] **One earlier book completed: +25.**<br>
    ~ gs_vet_tier = 25
    ~ gs_willpower = roll_rnt() + gs_vet_tier
    WILLPOWER: {gs_willpower}.
    -> vet_after_will
+ [Both Books 1 and 2 completed: +30.] **Both earlier books completed: +30.**<br>
    ~ gs_vet_tier = 30
    ~ gs_willpower = roll_rnt() + gs_vet_tier
    WILLPOWER: {gs_willpower}.
    -> vet_after_will
-

- (vet_after_will)
{ gs_vet_retain == 1:
    ~ gs_cs = gs_vet_cs
    ~ gs_end = gs_vet_end
    ~ gs_end_max = gs_vet_end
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
{ gs_vet_sixth_alchemy == 1:
    ~ has_herb_pouch = 1
    ~ herb_pouch_items += EmptyVial
    ~ herb_pouch_items += Saltpetre
    ~ herb_pouch_items += Sulphur
    ~ empty_vials = 2
    Herb Pouch taken: 2 empty Vials, Saltpetre, Sulphur. Pouch maximum 8.
}

- (vet_gear_start)
Kept equipment: for each item below, take it only if you held it at the end of the earlier adventure. Everything starts on a fresh chart and no new equipment is issued, except the Herb Pouch grant above when Alchemy was just chosen as the sixth Magick.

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
+ [Take the Ezeran Acid.] **Take the Ezeran Acid.**<br>
    ~ special_items += EzeranAcid
    Special Item taken: Ezeran Acid.
+ [Leave the Ezeran Acid.] **Leave the Ezeran Acid.**<br>
    Left behind: Ezeran Acid.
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

- (vet_laumspur_loop)
Enter the Laumspur doses kept in the Backpack (maximum 8 including Meals).
Current entry: {gs_vet_laumspur} doses.
+ {gs_vet_laumspur + backpack_count() < 8} [Keep one more dose.] **Keep one more dose.**<br>
    ~ gs_vet_laumspur = gs_vet_laumspur + 1
    -> vet_laumspur_loop
+ {gs_vet_laumspur > 0} [Keep one fewer dose.] **Keep one fewer dose.**<br>
    ~ gs_vet_laumspur = gs_vet_laumspur - 1
    -> vet_laumspur_loop
+ [Done.] **Done.**<br>
    { gs_vet_laumspur > 0:
        ~ backpack_items += LaumspurDose
    }
    ~ laumspur_doses = gs_vet_laumspur
    Laumspur doses kept in Backpack: {laumspur_doses}.
-

// Pouch keeps are offered only when Alchemy came from the prior
// five (a sixth-Magick Alchemy pouch was granted above instead).
{gs_vet_alch_prior == 0: -> vet_summary}
{gs_vet_sixth_alchemy == 1: -> vet_summary}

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
+ {gs_vet_vials + herb_pouch_count() < 8} [Keep one more vial.] **Keep one more vial.**<br>
    ~ gs_vet_vials = gs_vet_vials + 1
    -> vet_vials_loop
+ {gs_vet_vials > 0} [Keep one fewer vial.] **Keep one fewer vial.**<br>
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
+ {gs_vet_azawood + herb_pouch_count() < 8} [Keep one more leaf.] **Keep one more leaf.**<br>
    ~ gs_vet_azawood = gs_vet_azawood + 1
    -> vet_azawood_loop
+ {gs_vet_azawood > 0} [Keep one fewer leaf.] **Keep one fewer leaf.**<br>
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
+ {gs_vet_pouch_laumspur + herb_pouch_count() < 8} [Keep one more dose.] **Keep one more dose.**<br>
    ~ gs_vet_pouch_laumspur = gs_vet_pouch_laumspur + 1
    -> vet_pouch_laumspur_loop
+ {gs_vet_pouch_laumspur > 0} [Keep one fewer dose.] **Keep one fewer dose.**<br>
    ~ gs_vet_pouch_laumspur = gs_vet_pouch_laumspur - 1
    -> vet_pouch_laumspur_loop
+ [Done.] **Done.**<br>
    ~ pouch_laumspur_doses = gs_vet_pouch_laumspur
    { gs_vet_pouch_laumspur > 0:
        ~ has_herb_pouch = 1
    }
    Laumspur doses kept in Herb Pouch: {pouch_laumspur_doses}.
-

- (vet_summary)
Lesser Magicks: {magicks}
COMBAT SKILL: {gs_cs}
WILLPOWER: {gs_willpower}
ENDURANCE: {gs_end}
Meals: {meals}
Nobles: {nobles}
Backpack load: {backpack_count()} of 8.
{ has_herb_pouch:
    Herb Pouch load: {herb_pouch_count()} of 8.
}
->->

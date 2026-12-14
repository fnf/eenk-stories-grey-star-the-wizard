// rules.ink - Grey Star Book 2 per-book rules (original code for this repo).
// Included after engine/crt.ink and engine/toolkit.ink by the Book 2 main.
// Creation: a fresh character rolls CS/WILLPOWER/ENDURANCE, chooses
// 5 of 7 Lesser Magicks, and takes the standard starting gear (no
// creation gift in this book). A veteran of Book 1 instead enters
// final CS/ENDURANCE by stepper, sets WILLPOWER by the printed
// three-option menu (see decisions.log), chooses the Book 1 five
// Magicks plus one additional Magick, and transfers weapons and
// Special Items held at the end of Book 1 onto a fresh chart.
// Backpack and Herb Pouch contents are not transferred.
// Item LISTs below come from a Phase 1 mechanics-noun census of
// the Book 2 section files and rules pages; Phase 3 enrich passes
// expand them where the census flagged uncertain items (see
// decisions.log). Every identifier sits in exactly one LIST.

// ---------- Per-book state ----------
// Backpack: carried items other than Meals (engine meals var).
// Maximum 8 including Meals, enforced by backpack_count() checks
// in the enrich passes. LaumspurDose counts per dose in
// laumspur_doses (each potion is one article).
LIST BackpackItems = LaumspurDose, Rope, ShiantiTome
VAR backpack_items = ()

// Herb Pouch (Alchemy only): maximum 8. EmptyVial counts per vial
// in empty_vials and AzawoodLeaf per leaf in azawood_leaves;
// pouch_laumspur_doses counts Laumspur doses stored in the pouch
// (kept separate from the Backpack dose count, Book 1 pattern).
// KarmoPotion is census-uncertain (made and taken in one section);
// Phase 3 adjudicates whether it is ever carried.
LIST HerbPouchItems = EmptyVial, Saltpetre, Sulphur, AzawoodLeaf, KarmoPotion
VAR herb_pouch_items = ()
VAR empty_vials = 0
VAR has_herb_pouch = 0
VAR azawood_leaves = 0

// Special Items carried outside the Backpack. Map is granted at
// creation on both paths. OtherWeapon is the generic sword-like
// weapon class (one member however many such weapons are held).
// MagicTalisman, SilverCharm, GaolersKeys, Medallion and Amulet
// are Book 1 items; in this book they enter only through the
// veteran transfer menu (new members inserted in Book 1 LIST
// relative order: GaolersKeys/Medallion after JewelledDagger,
// Amulet after SilverCharm).
LIST SpecialItems = Map, JewelledDagger, GaolersKeys, Medallion, OtherWeapon, SilverKnife, BlackRod, GoldTooth, ChaksuPipes, MindGem, Sheath, MagicTalisman, SilverCharm, Amulet
VAR special_items = ()

// Dose/leaf counts (no room or set semantics would lose them).
VAR laumspur_doses = 0
VAR pouch_laumspur_doses = 0

// Veteran-entry scratch values (global vars, reset on entry to
// new_character; gs_ prefix keeps them in the untracked-stat
// class like the other gs_ engine state).
VAR gs_vet_cs = 0
VAR gs_vet_end = 0
VAR gs_vet_will_end = 0
VAR gs_vet_will_start = 0
VAR gs_vet_will_roll = 0

// Enrich (Phase 3b) scratch state: mandated-shortfall amounts and
// prepaid flag (rules ruling (a2) splits), Karmo potion deferred
// take/halving state, Backpack confiscation flag (sects 149/200),
// meal-fill room scratch (sect 173), instructed-meal loud-line
// scratch (sects 150/214). Globals, not temps (temp redeclare
// across choices in one knot).
VAR gs_sf_short = 0
VAR gs_sf_end_loss = 0
VAR gs_sf_prepaid = 0
VAR gs_karmo_roll = 0
VAR gs_karmo_active = 0
VAR backpack_lost = 0
VAR gs_meal_room = 0
VAR gs_ate_meal = 0

// ---------- Capacity helpers ----------
=== function backpack_count() ===
// Current backpack load (maximum 8): Meals var, Laumspur doses by
// count, and one per other distinct Backpack member held.
~ temp bp_count = meals
~ bp_count = bp_count + laumspur_doses
{backpack_items ? Rope:
    ~ bp_count = bp_count + 1
}
{backpack_items ? ShiantiTome:
    ~ bp_count = bp_count + 1
}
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
{herb_pouch_items ? AzawoodLeaf:
    ~ hp_count = hp_count + azawood_leaves
}
{herb_pouch_items ? KarmoPotion:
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
~ gs_sf_short = 0
~ gs_sf_end_loss = 0
~ gs_sf_prepaid = 0
~ gs_karmo_roll = 0
~ gs_karmo_active = 0
~ backpack_lost = 0
~ gs_meal_room = 0
~ gs_ate_meal = 0
~ combat_result = ""
~ combat_rounds = 0
~ combat_round_limit = 0
~ combat_win_at_limit = 0
~ combat_ignore_first = 0
~ last_rnt = 0
~ temp_cs_mod = 0
~ temp_cs_mod_rounds = 0
~ gs_vet_cs = 15
~ gs_vet_end = 20
~ gs_vet_will_end = 0
~ gs_vet_will_start = 20
~ gs_vet_will_roll = 0

Choose how to start this adventure.
+ [New character.] **New character.**<br>
    -> fresh_creation
+ [Veteran of Book 1.] **Veteran of Book 1.**<br>
    -> vet_cs_loop
- (fresh_creation)
// Fresh creation: identical stat rolls to Book 1, no gift choice.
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

// Veteran of Book 1: stepper entry for final CS and ENDURANCE,
// then the printed WILLPOWER menu. ENDURANCE maximum is set to
// the transferred current ENDURANCE (source silent; decision in
// decisions.log).
- (vet_cs_loop)
Enter the COMBAT SKILL carried over from Book 1.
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
Enter the ENDURANCE carried over from Book 1.
Current entry: {gs_vet_end} (range 1 to 29).
+ {gs_vet_end < 29} [Raise by 1.] **Raise by 1.**<br>
    ~ gs_vet_end = gs_vet_end + 1
    -> vet_end_loop
+ {gs_vet_end > 1} [Lower by 1.] **Lower by 1.**<br>
    ~ gs_vet_end = gs_vet_end - 1
    -> vet_end_loop
+ [Done.] **Done.**<br>
-
- (vet_will_menu)
Choose how WILLPOWER is set. Carrying over the final Book 1 WILLPOWER adds 10 to it.
+ [Use final Book 1 WILLPOWER + 10.] **Use final Book 1 WILLPOWER + 10.**<br>
    -> vet_will_end_loop
+ [Roll a new WILLPOWER score.] **Roll a new WILLPOWER score.**<br>
    ~ gs_vet_will_roll = roll_rnt() + 20
    New WILLPOWER rolled: {gs_vet_will_roll}.
    -> vet_will_roll_bonus
+ [Use original Book 1 starting WILLPOWER + 10.] **Use original Book 1 starting WILLPOWER + 10.**<br>
    -> vet_will_start_loop
- (vet_will_end_loop)
Enter the final Book 1 WILLPOWER.
Current entry: {gs_vet_will_end} (range -20 to 40).
+ {gs_vet_will_end < 40} [Raise by 1.] **Raise by 1.**<br>
    ~ gs_vet_will_end = gs_vet_will_end + 1
    -> vet_will_end_loop
+ {gs_vet_will_end > -20} [Lower by 1.] **Lower by 1.**<br>
    ~ gs_vet_will_end = gs_vet_will_end - 1
    -> vet_will_end_loop
+ [Done.] **Done.**<br>
    ~ gs_willpower = gs_vet_will_end + 10
    WILLPOWER: {gs_willpower}.
    -> vet_after_will
-
- (vet_will_start_loop)
Enter the original Book 1 starting WILLPOWER.
Current entry: {gs_vet_will_start} (range 20 to 31).
+ {gs_vet_will_start < 31} [Raise by 1.] **Raise by 1.**<br>
    ~ gs_vet_will_start = gs_vet_will_start + 1
    -> vet_will_start_loop
+ {gs_vet_will_start > 20} [Lower by 1.] **Lower by 1.**<br>
    ~ gs_vet_will_start = gs_vet_will_start - 1
    -> vet_will_start_loop
+ [Done.] **Done.**<br>
    ~ gs_willpower = gs_vet_will_start + 10
    WILLPOWER: {gs_willpower}.
    -> vet_after_will
-
- (vet_will_roll_bonus)
The rolled WILLPOWER may also take the +10 bonus.
+ [Add the +10 bonus.] **Add the +10 bonus.**<br>
    ~ gs_willpower = gs_vet_will_roll + 10
    WILLPOWER: {gs_willpower}.
    -> vet_after_will
+ [Keep the rolled WILLPOWER as is.] **Keep the rolled WILLPOWER as is.**<br>
    ~ gs_willpower = gs_vet_will_roll
    WILLPOWER: {gs_willpower}.
    -> vet_after_will
- (vet_after_will)
~ gs_cs = gs_vet_cs
~ gs_end = gs_vet_end
~ gs_end_max = gs_vet_end
COMBAT SKILL: {gs_cs}
WILLPOWER: {gs_willpower}
ENDURANCE: {gs_end}

Choose the five Lesser Magicks held from Book 1.
Choose a Book 1 Lesser Magick (1 of 5).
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

Choose a Book 1 Lesser Magick (2 of 5).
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

Choose a Book 1 Lesser Magick (3 of 5).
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

Choose a Book 1 Lesser Magick (4 of 5).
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

Choose a Book 1 Lesser Magick (5 of 5).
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

Transfer from Book 1: for each item below, take it only if you held it at the end of Book 1. Backpack and Herb Pouch contents are not carried over. Only items obtainable in Book 1 are offered (review round (n); items first appearing in this book are taken in play).
Book 1 item: Jewelled Dagger.
+ [Take the Jewelled Dagger.] **Take the Jewelled Dagger.**<br>
    ~ special_items += JewelledDagger
    ~ has_dagger = 1
    ~ gs_side_weapon = 1
    Special Item taken: Jewelled Dagger.
+ [Leave the Jewelled Dagger.] **Leave the Jewelled Dagger.**<br>
    Left behind: Jewelled Dagger.
-

Book 1 item: Other Weapon.
+ [Take the Other Weapon.] **Take the Other Weapon.**<br>
    ~ special_items += OtherWeapon
    ~ gs_side_weapon = 1
    Special Item taken: Other Weapon.
+ [Leave the Other Weapon.] **Leave the Other Weapon.**<br>
    Left behind: Other Weapon.
-







Book 1 item: Magic Talisman.
+ [Take the Magic Talisman.] **Take the Magic Talisman.**<br>
    ~ special_items += MagicTalisman
    Special Item taken: Magic Talisman.
+ [Leave the Magic Talisman.] **Leave the Magic Talisman.**<br>
    Left behind: Magic Talisman.
-

Book 1 item: Silver Charm.
+ [Take the Silver Charm.] **Take the Silver Charm.**<br>
    ~ special_items += SilverCharm
    Special Item taken: Silver Charm.
+ [Leave the Silver Charm.] **Leave the Silver Charm.**<br>
    Left behind: Silver Charm.
-

Book 1 item: Gaoler's Keys.
+ [Take the Gaoler's Keys.] **Take the Gaoler's Keys.**<br>
    ~ special_items += GaolersKeys
    Special Item taken: Gaoler's Keys.
+ [Leave the Gaoler's Keys.] **Leave the Gaoler's Keys.**<br>
    Left behind: Gaoler's Keys.
-

Book 1 item: Medallion.
+ [Take the Medallion.] **Take the Medallion.**<br>
    ~ special_items += Medallion
    Special Item taken: Medallion.
+ [Leave the Medallion.] **Leave the Medallion.**<br>
    Left behind: Medallion.
-

Book 1 item: Amulet.
+ [Take the Amulet.] **Take the Amulet.**<br>
    ~ special_items += Amulet
    Special Item taken: Amulet.
+ [Leave the Amulet.] **Leave the Amulet.**<br>
    Left behind: Amulet.
-

// Veteran summary.
Lesser Magicks: {magicks}
COMBAT SKILL: {gs_cs}
WILLPOWER: {gs_willpower}
ENDURANCE: {gs_end}
Meals: {meals}
Nobles: {nobles}
->->

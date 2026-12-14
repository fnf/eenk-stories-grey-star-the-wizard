// rules.ink - Grey Star Book 1 per-book rules (original code for this repo).
// Included after engine/crt.ink and engine/toolkit.ink by the Book 1 main.
// Creation order: Combat Skill roll, Willpower roll, Endurance roll,
// then exactly 5 of 7 Lesser Magicks, start gear, then exactly 1 gift.
// Phase 4b: item LISTs below are expanded to every item any section
//   gains, loses or uses; enrich_p2 codes the pickups/spends by
//   writing these LISTs (plus the meals/nobles vars). Gate conditions
//   emitted by enrich_p1/p2 test LIST membership (single source of
//   truth; the Phase 4a minimal gate flags were migrated onto the
//   LISTs in Phase 4b, see decisions.log (g)).
// Jewelled Dagger: Phase 2 finalised ruling (b) in decisions.log - the
//   equip footnote permits wielding it together with the Staff (as a
//   player-decided alternative), so combat offers it as an extra
//   per-round weapon choice. Its has_dagger flag is declared in
//   engine/toolkit.ink (shared combat state) and set here.
// Currency uses the engine nobles var (Phase 2 rename, decisions.log (c)).

// ---------- Per-book state ----------
// Backpack: carried items other than Meals. Meals use the engine meals
// count; the backpack capacity (maximum 8 including Meals) is coded
// in backpack_count() below and enforced at every enrich_p2 pickup
// (loud refusal and no add when full). LIST membership is a set, so
// the count enumerates distinct member types plus the meals and
// laumspur_doses vars; each Laumspur dose is one article, so doses
// count per dose (review round 2), not once per LIST member.
LIST BackpackItems = LaumspurDose, PinkLiquid, Torch, Tinderbox, Rope, JadeStones, KazimStone, PestleAndMortar, Naphtha, GraveweedEssence, Alether, RendalimElixir, CalacenaMushrooms, AzawoodLeaves
VAR backpack_items = ()

// Herb Pouch (Alchemy only): pouch contents, maximum 8. Phase 1 grants
// the starting contents in new_character; enrich_p2 enforces the cap
// via herb_pouch_count() below (EmptyVial counts empty_vials times).
// Every item has exactly one home LIST (an identifier in two LISTs
// is ambiguous to inklecate in membership tests). Gift items the
// text allows in either place are homed in the Backpack (the
// pouch/backpack distinction is not gate-visible in Book 1 except
// the acid-formula ingredients, which stay in the pouch).
LIST HerbPouchItems = EmptyVial, Saltpetre, Sulphur, EzeranAcid, EzeranCrystals, YabariOintment
VAR herb_pouch_items = ()
VAR empty_vials = 0
VAR has_herb_pouch = 0

// Special Items carried outside the backpack. OtherWeapon is the
// generic sword/dagger/broadsword class (one member however many
// such weapons are picked up; passing it to Shan clears it).
LIST SpecialItems = Map, JewelledDagger, GaolersKeys, Medallion, SilverCharm, Amulet, OtherWeapon
VAR special_items = ()

// Dose/seed counts (no room or set semantics would lose the count).
// Tarama seeds take up no room in Backpack or Herb Pouch.
VAR laumspur_doses = 0
// Laumspur doses stored in the Herb Pouch (Alchemy branch only, e.g.
// the wild-Laumspur sections): counted against the pouch cap in
// herb_pouch_count() below, separately from Backpack dose counts.
VAR pouch_laumspur_doses = 0
VAR tarama_seeds = 0
// Sect 183 shop-menu stock counters (decisions.log (s)): units of
// the counted lines already bought at Madam Tarlas' stall this
// visit (printed stock: Laumspur 2, Tarama Seeds 3). Reset to 0 on
// entering sect 183 by the enrich_p2 shop menu; the Buy choices
// gate on them alongside affordability and container room.
VAR shop_laumspur_bought = 0
VAR shop_tarama_bought = 0
// Scratch results for enrich_p2 meal/noble blocks (global vars, not
// temps: inklecate rejects redeclaring one temp name per chunk file).
VAR p2_ate_meal = 0
VAR p2_paid_nobles = 0
// Nobles seized with the money pouch at sect 133 (review round 3):
// held aside so sect 71 can restore exactly what was taken, plus
// the thief's own 10, on the keep choice.
VAR seized_nobles = 0
// Set while the Staff/Backpack are confiscated (capture sections set
// both flags; recovery sections clear them). Backpack LIST contents
// are retained in state while lost; no pickup is coded at sections
// reached while the flags are set (the Herb Pouch is retained, per
// the capture text, and keeps working).
VAR backpack_lost = 0

// Lit-Torch state: set when the sect 22/91 light choice takes the
// Torch branch; gates the pre-combat divert at sect 284 (review
// round 2). Torch possession alone (LIST membership) does not set it.
VAR lit_torch = 0
// Evocation attempted: set on entry to sect 250; afterwards the
// Evocation choice at sect 172 and the do-this choice at sect 211
// close (printed "may not choose Evocation a second time", sect 305).
VAR evocation_attempted = 0

// Kazim Stone possession flag: set on the sect 25 grab (only when
// the grab actually puts it in the Backpack), cleared at sect 51
// (the Stone is stolen into the fire). Gates the sect 10 partition
// and the sect 221 placement; the Backpack LIST member alone cannot
// express this because the confiscation arcs retain LIST contents
// in state while the flags are set (review round 3). gs_ prefix:
// same BFS untracked-stat rationale as gs_side_weapon in toolkit.ink.
VAR gs_kazim_stone = 0
// Cumulative combat rounds across the nine-Najin chain at sect 101
// (review round 3 round-limit exit); reset on entry to sect 101.
VAR najin_rounds = 0
// (Staff loss is tracked by staff_lost in engine/toolkit.ink; the
// old has_staff flag was write-only and is removed in review
// round 3.)
// Magic Talisman gift flag (set at creation, gates sect 150).
VAR has_talisman = 0

// ---------- Capacity helpers (Phase 4b) ----------
=== function backpack_count() ===
// Current backpack load: Meals var plus one per distinct Backpack
// member held, except LaumspurDose which counts per dose in
// laumspur_doses (each vial is an article). Pickup code refuses
// (loudly, without adding) at 8.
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
{backpack_items ? AzawoodLeaves:
    ~ bp_count = bp_count + 1
}
~ return bp_count

=== function herb_pouch_count() ===
// Current pouch load (maximum 8): empty vials by count, each other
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
{herb_pouch_items ? EzeranAcid:
    ~ hp_count = hp_count + 1
}
{herb_pouch_items ? EzeranCrystals:
    ~ hp_count = hp_count + 1
}
{herb_pouch_items ? YabariOintment:
    ~ hp_count = hp_count + 1
}
~ hp_count = hp_count + pouch_laumspur_doses
~ return hp_count

// ---------- Character creation (tunnel) ----------
// Called as a tunnel from the book main: -> new_character ->
// Rolls are silent; only the resulting stat lines are shown.
=== new_character ===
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

Choose one gift.
+ [Jewelled Dagger.] **Jewelled Dagger.**<br>
    ~ has_dagger = 1
    ~ gs_side_weapon = 1
    ~ special_items += JewelledDagger
    Jewelled Dagger taken. It may be wielded together with the Wizard's Staff; when used as your weapon it gives COMBAT SKILL +1.
+ [Magic Talisman.] **Magic Talisman.**<br>
    ~ has_talisman = 1
    ~ gs_willpower = gs_willpower + 2
    Magic Talisman taken.
    WILLPOWER: {gs_willpower}
+ [Vial of Laumspur.] **Vial of Laumspur.**<br>
    ~ laumspur_doses = 1
    ~ backpack_items += LaumspurDose
    Vial of Laumspur taken: restore 4 ENDURANCE, one dose only.
-
Lesser Magicks: {magicks}
COMBAT SKILL: {gs_cs}
WILLPOWER: {gs_willpower}
ENDURANCE: {gs_end}
Meals: {meals}
Nobles: {nobles}
->->

# Boss logic

What the logic asks of the party before a boss fight is in logic, for the 75 boss fights in [data/bosses.tsv](../data/bosses.tsv) (story bosses, cave masters, optional bosses, espers, the Arena's ranks and the Chamber of Arms). Section 6 covers where the Visions are when `shuffle_visions` is off.

The code is the reference: [apworld/ff_resonance/boss_logic.py](../apworld/ff_resonance/boss_logic.py) (`TIER_NEEDS`, `TIER_BASELINE`, `MULTI_ACTION`, `BOSS_NEEDS`), each boss's tier and level in `data/bosses.tsv`, and what each party member, Vision and piece of gear can do in [data/game/capabilities.tsv](../data/game/capabilities.tsv) (written by `tools/gen_from_dump.py` from the game's data). The tables in sections 4 and 5 were written from those files in round 163; [docs/explorer.html](explorer.html) shows the same data live.

Related documents: [bosses.md](bosses.md) (how each fight is a location in game), [logic.md](logic.md), [scaling.md](scaling.md), [open_world.md](open_world.md).

## 1. How a boss rule is built

A boss is in logic when all of these hold (`boss_rule`):

1. **Its tier's party, continents and Airship** (`TIER_NEEDS`), and **a Vision for each party member** it asks for (round 167).
2. **Its tier's baseline** (`TIER_BASELINE`): from tier B a heal, from tier C a group heal or a revive.
3. **The boss's own needs** (`BOSS_NEEDS`): its weaknesses, and a way through its worst attack. A boss not listed needs its baseline only.

| Tier | Party members | Visions | Continents in reach | Airship | Baseline |
|---|---|---|---|---|---|
| A | any | any | any | no | none |
| B | 3 | 3 | 2 | no | `heal` |
| C | 4 | 4 | 4 | no | `aoe_heal or revive` |
| D | 5 | 5 | 6 | yes | `aoe_heal or revive` |

- Party members count the starting party plus the members received. With `shuffle_party_members` off, a size the seed cannot reach counts as the most it has.
- Visions match the party size the boss asks for, after the two rules around it (one more for a boss that acts twice, and the most the seed's party can reach). Each party member wears one Vision, and a Vision adds much of a member's power. Round 167 (the user): a tester met Behemoth in logic with every tier need met but no Vision, and could not beat him. A seed always has at least 18 Visions (the two starters and 16 sanctums when they are not shuffled), so the count never needs lowering.
- A boss that acts twice a turn (or more) needs one party member more than its tier, up to five (`MULTI_ACTION`, round 74). A tester's two-member party died on turn one or two against them. Behemoth acts twice and needs five as tier D (round 167).
- A continent counts once the player can get to it (`reaches_continents`, round 204, the user): its unlock, and the Airship or a way on foot (the two bridges and the ferry ports). Until then the unlocks were counted. On foot from Gronoa, which has no port or bridge, four unlocks put tier C in logic with one continent to level on. From Gronoa, Pharm or Mysidia, tiers B and C now wait for the Airship too. The party skills' levels count continents the same way.
- `Airship` holds with `start_with_airship` on.
- Some places sit behind a boss (`after_boss` and `past_boss` in the data): the Crystal Tower's third section and the goal behind Behemoth, the Sanctissimus Shrine's chain (each boss needs the ones before it), Fina's Psyche, Gronoa's south-west plateau behind Lux (Odin's Shadow among it since round 204, and so Bahamut), the Colosseum's shop slots behind the Arena ranks, and on foot the rest of Dirnado behind Liquid Thunder (or the Airship).

## 2. How a capability counts

`has_capability(world, state, capability, level)` holds when any of these can do it. `level` is the boss's logic level (the `level` column of `data/bosses.tsv`).

- **A party member** who learns it at or below the boss's logic level (round 73, the user's call). Scaling puts the boss near the party's level, so this is the level the party is expected to have.
- **A Vision** awake enough. Awakening level N costs one item of tier N (`DT_VisionUpgradeItemData`): Magicite Shard, Magicite, Magicite Cryst. Logic counts level N once the player has two of each tier up to N (`AWAKENING_COPIES`), since a fight's needs often come from two Visions (round 74). Until round 73, unlocked continents stood in for it, and a tester met tier B bosses in logic with no Shard.
- **Shop gear** that someone in the party can wear:
  - Shops restock (no shopsanity, or `restock_shop` on): it counts once a shop that sells it can be reached (its continent, or the Airship for the airship's shop). With shopsanity the slot's Archipelago item must be bought first; logic does not count gil.
  - Shopsanity with `restock_shop` off (round 163): the shop never sells it again, so it counts only once the item is received. Its copies in the pool are progression then (`GEAR_ITEMS`, `items.create_item`).
- **Mechamog Scan** (`mechamog_scan`, round 152): Lid in the party and every step of the third Mechabo quest reachable, as that quest's reward row gives the skill.

An element alone (`fire`) means either kind of attack (`fire_physical` or `fire_magic`). `any_magic` is magic of any element.

Not counted: consumables, gear from chests or the pool (with shops restocking), Vision Mastery Ranks (shuffled or not, round 206), `DebuffResistance` effects (Ribbon, Light Veil, Preventive Care), and summons.

## 3. Calls made along the way

- **Round 72:** Liquid Thunder could not be beaten at party level 3 with Lasswell and Archwitch Fina and no gear. It is tier B with Earth needed. On foot it also holds the rest of Dirnado.
- **Round 73 (the user):** the logic level, the shop gear rule, and Behemoth as a tier B gate for the tower's third section (with the Sworn Six's fixed-damage assist hits cut to 1).
- **Round 74:** Magicite for awakenings; one more party member for a boss that acts twice.
- **Round 121:** tiers C and D got rules of their own, checked against the dump: the cave masters' battle groups are 9079 to 9117 (the old tables had 9969 to 9992), Archaeoaevis and Yakhanati act twice too, and Sephiroth's last phase (unit 2520) is weak to Light of either kind.
- **Rounds 134 to 158:** more fights became locations (Stage B, the Arena, the Chamber of Arms, the espers, Leviathan, Lazarov, Archwitch Fina), each with a rule from its weaknesses in the dump.
- **Round 152 (the user):** Sephiroth's rule follows six strategy guides: Light for phase 3, a group heal and a revive, and either Mechamog Scan or magic with three of phase 2's four infusion weaknesses (Water, Fire, Earth, Ice).
- **Round 162 (a tester):** Behemoth was in logic with two continents as tier B, and a party at level 47 could not beat him. He was tier C at 49 then, with four in the party.
- **Round 167 (the user):** Behemoth is tier D at his own level, 52: testers still found him hard, and one met him in logic with no Visions. Every tier from B asks for a Vision per party member (section 1). The goal is behind Behemoth, so it now needs five in the party, five Visions, six continents and the Airship.
- **Round 163:** gear from shops that do not restock counts only once received (section 2).

Findings from the game data that still hold:

- Rain and Lasswell, the default starters, have no healing, revive or cleanse. Fina's first group heal is Radiant Restoration at level 25: Pray targets one ally.
- `Thunder God's Earrings` (12080) adds Lightning to physical attacks; it does not reduce Lightning damage. Lightning resistance is `Insulated Gloves`, or the Cloud and Lightning Visions.
- No open shop sells an elemental weapon that counts but Icebrand and Kokytos. The shop gear that counts is accessories and armor for resistances and ailments (table in section 4).
- Bosses' stats against a normal enemy of the same level (median of 367 enemies, on the curve scaling uses): HP 3x to 26x, Attack 0.9x to 2.4x, Intelligence 0.5x to 2.75x, Defense and Mind 0.45x to 1.55x. Scaling keeps each ratio, so a boss's danger is its HP, its damage and its mechanics. Liquid Thunder's Intelligence is the highest of all (2.75x).
- Story bosses fight with `battleEventId` cleared so no story scene runs, which turns the first Tellus (9031) into a full fight. Behemoth keeps his battle script and guest, which give the support hits that break him (rounds 141 and 142).

## 4. What gives each capability

Party members by the level they learn it, Visions by awakening, and shop gear by where it is sold. The places are the continents (or the Airship) of the shops open at story 8000 (`SHOP_MAPS` in `tools/gen_apworld_data.py`).

| Capability | Party members (level) | Visions (awakening) | Shop gear (where sold) |
|---|---|---|---|
| `aoe_heal` | Fina 25 | Ayaka 1, Y'shtola 1 | - |
| `cleanse` | Fina 5 | Ayaka 0, Lightning 0, Leah 1 | - |
| `dark_magic` | Archwitch Fina 1, Sakura 13 | Victoria 0, Shantotto 1 | - |
| `dark_physical` | Archwitch Fina 9 | Cecil 0, Sephiroth 0 | - |
| `dispel` | Nichol 7, Sakura 9 | Ayaka 0, Tronn 2 | - |
| `earth_magic` | Lid 3 | Amelia 0, Onion Knight 0 | - |
| `earth_physical` | Lid 1 | Camille 0, Wilhelm 0, Aileen 0, Warrior of Light 0, Bartz 0, Vaan 0 | - |
| `fire_magic` | Rain 1 | Amelia 0, Tronn 0, Onion Knight 0, Terra 0, Squall 0, Sephiroth 1 | - |
| `fire_physical` | Rain 1 | Vaan 0, Clive 0, Squall 1 | - |
| `heal` | Fina 3 | Leah 0, Ayaka 0, Warrior of Light 0, Cecil 0, Tidus 0, Y'shtola 0, Sephiroth 2 | - |
| `ice_magic` | Lasswell 1 | Tronn 0, Victoria 0, Terra 0, Y'shtola 0, Noctis 0, Sephiroth 1 | - |
| `ice_physical` | Lasswell 3 | Charlotte 0, Aileen 0, Lightning 0 | Icebrand (Olderion), Kokytos (Gronoa) |
| `immune_berserk` | - | Vaan 1 | Calm Armlet (Airship, Olderion) |
| `immune_blind` | - | Aileen 1, Squall 1 | Silver-Rimmed Glasses (Airship) |
| `immune_charm` | - | Leah 0 | Monk's Prayer Beads (Airship, Lanzelt, Olderion) |
| `immune_confuse` | - | Victoria 1 | Calm Armlet (Airship, Olderion) |
| `immune_death` | - | Firion 1, Ayaka 2 | Safety Bit (Airship, Mysidia) |
| `immune_paralysis` | - | - | Jeweled Ring (Airship, Olderion) |
| `immune_petrify` | - | - | Jeweled Ring (Airship, Olderion) |
| `immune_poison` | - | Leah 1, Zidane 2 | Star Pendant (Airship, Lanzelt) |
| `immune_silence` | - | Ayaka 1, Shantotto 1, Y'shtola 1 | - |
| `immune_sleep` | - | Wilhelm 2 | Headband (Airship) |
| `immune_slow` | - | Onion Knight 1 | - |
| `libra` | Nichol 2 | Ayaka 0, Leah 0, Aileen 0, Cloud 0, Vaan 0 | - |
| `light_magic` | Fina 1, Sakura 19 | Leah 0 | - |
| `light_physical` | - | Warrior of Light 0, Firion 0, Cecil 0, Noctis 1 | - |
| `lightning_magic` | Sakura 3 | Tronn 0, Shantotto 0, Noctis 0, Sephiroth 1 | - |
| `lightning_physical` | Jake 33 | Warrior of Light 0, Firion 0, Bartz 0, Cloud 0, Lightning 0 | - |
| `reflect` | Lid 25 | Charlotte 2, Cecil 2, Squall 2, Leah 3, Aileen 3 | - |
| `resist_dark` | - | Warrior of Light 2 | Silver Key (Pharm) |
| `resist_earth` | - | Camille 1 | Gaia Gear (Airship), Mole Doll (Pharm) |
| `resist_fire` | - | Clive 1 | Fire Sprite Earrings (Pharm) |
| `resist_ice` | - | Charlotte 1 | Tiara of Frost (Mysidia, Pharm) |
| `resist_light` | - | - | Scintillating Ring (Pharm) |
| `resist_lightning` | - | Cloud 1, Lightning 1 | Insulated Gloves (Pharm) |
| `resist_water` | - | Tidus 1 | Aquatic Veil (Pharm) |
| `resist_wind` | - | Bartz 1 | Fujin's Fuda (Pharm) |
| `revive` | Fina 23 | Ayaka 1, Leah 2 | - |
| `water_magic` | Nichol 3 | Terra 0, Squall 0, Zidane 0, Shantotto 0 | - |
| `water_physical` | - | Camille 0, Charlotte 0, Wilhelm 0, Cloud 0, Tidus 0 | - |
| `wind_magic` | Jake 3 | Victoria 0, Onion Knight 0, Y'shtola 0, Zidane 1 | - |
| `wind_physical` | Jake 1 | Firion 0, Bartz 0, Tidus 0, Clive 0 | - |

## 5. The bosses

Each boss's tier, its logic level (the level its capabilities are counted at, not its level in the game), the party size it needs (tier, plus one for a boss that acts twice; as many Visions since round 167), and its own rule on top of the tier's baseline. Kind: `story`, `cave` (cave master), `optional`, `esper`, `arena` (a rank, keyed by its last fight) or `arms` (Chamber of Arms, which also needs the pedestal's base weapon).

### Tier A (any party, no baseline)

| Group | Boss | Kind | Map | Logic level | Party | Rule beyond the baseline |
|---|---|---|---|---|---|---|
| 9004 | Belmodar | story | 3000 Earth Shrine | 4 | - | baseline only |
| 9012 | The Hunger | story | 3040 Kolobos Ruins | 9 | - | baseline only |
| 9013 | Siren | story | 3030 Siren’s Tower | 11 | - | `heal or lightning` |
| 9014 | Mom Bomb | story | 2050 Dwarven Forge | 14 | - | `water and (heal or resist_fire)` |
| 9079 | Marauder Cave | cave | 10051 Marauder Cave | 15 | - | `heal or wind` |
| 9016 | Adrastea | story | 3060 Mobliz Shipyard | 16 | - | `heal or lightning or water` |
| 9017 | Aether | story | 3070 Wind Shrine | 18 | - | `(ice or resist_wind) and heal` |
| 9018 | Wave Lopros | story | 3080 Cave of Waters | 20 | - | `heal or ice` |
| 9060 | Antlion | optional | 1000 Field | 20 | - | `heal or water` |
| 9908 | Ramuh | esper | 3050 Mt. Thunderclap | 20 | - | `earth` |

### Tier B (3 in the party, 3 Visions, 2 continents, a heal)

| Group | Boss | Kind | Map | Logic level | Party | Rule beyond the baseline |
|---|---|---|---|---|---|---|
| 9083 | Liquid Thunder | story | 3050 Mt. Thunderclap | 13 | 3 | `earth` |
| 9021 | Leviathan | story | 2080 Lake Dorr | 23 | 3 | `lightning or heal` |
| 9080 | Shoggoth Cave | cave | 10052 Shoggoth Cave | 25 | 3 | `(earth_magic or water_magic) and (cleanse or immune_poison)` |
| 9904 | Guardian | story | 3060 Mobliz Shipyard | 25 | 3 | `lightning` |
| 9061 | Alluvion | story | 3110 Water Shrine | 26 | 3 | `lightning` |
| 9084 | Rukh Cave | cave | 10053 Rukh Cave | 26 | 3 | `wind and (dispel or aoe_heal)` |
| 9025 | Ignis | story | 3130 Weapons Factory | 27 | 3 | `water or aoe_heal` |
| 9085 | Mindflayer Cave | cave | 10054 Mindflayer Cave | 28 | 3 | `earth and (cleanse or immune_paralysis)` |
| 9027 | Emperor of Zoldaad | story | 3160 Zoldaad Castle | 30 | 3 | `water` |
| 9029 | Lazarov | story | 5100 Zoldaad Castle | 30 | 3 | `earth or heal` |
| 9909 | Titan | esper | 1000 Field | 30 | 3 | `wind` |
| 9910 | Ifrit | esper | 1000 Field | 33 | 3 | `water` |
| 9088 | Liquid Flame | story | 3180 Nameless Ruins | 34 | 3 | `ice_magic or water_magic` |
| 9089 | Iron Giant | story | 3180 Nameless Ruins | 34 | 3 | `lightning_magic` |
| 9094 | Gogmagog Cave | cave | 10055 Gogmagog Cave | 34 | 3 | `wind or light` |
| 9911 | Shiva | esper | 1000 Field | 35 | 3 | `fire` |
| 9035 | Byblos | story | 3190 Arcane Library | 36 | 4 (acts twice) | `fire or dark` |
| 9093 | Pyroviper Cave | cave | 10056 Pyroviper Cave | 37 | 4 (acts twice) | `water and (aoe_heal or resist_fire)` |
| 9704 | Arena Rank 1 | arena | 2016 Colosseum | 37 | 3 | baseline only |
| 9037 | Archwitch Fina | story | 10042 Battlefield | 38 | 3 | `water or light or aoe_heal` |
| 9031 | Tellus | story | 3180 Nameless Ruins | 39 | 3 | `wind and (aoe_heal or resist_earth)` |
| 9038 | Tellus | story | 3200 Tower of Mysidia | 39 | 4 (acts twice) | `wind and (aoe_heal or resist_earth)` |

### Tier C (4 in the party, 4 Visions, 4 continents, a group heal or a revive)

| Group | Boss | Kind | Map | Logic level | Party | Rule beyond the baseline |
|---|---|---|---|---|---|---|
| 9109 | Salome Cave | cave | 10057 Salome Cave | 39 | 5 (acts twice) | `wind and (cleanse or immune_charm)` |
| 9071 | Arch Gargoyles | story | 3250 Sanctissimus Shrine | 40 | 4 | `wind or light` |
| 9072 | Yakhanati | story | 3250 Sanctissimus Shrine | 40 | 5 (acts twice) | `(wind or dark) and any_magic` |
| 9073 | Test Rider | story | 3250 Sanctissimus Shrine | 40 | 5 (acts twice) | `earth or light` |
| 9074 | Dad Bomb | story | 3250 Sanctissimus Shrine | 40 | 5 (acts twice) | `fire` |
| 9075 | Archaeoaevis | story | 3250 Sanctissimus Shrine | 40 | 5 (acts twice) | `wind` |
| 9039 | Lux | story | 3230 Rugged Mountain Path | 41 | 5 (acts twice) | `dark or resist_light` |
| 9040 | Elfdrit | story | 3240 Gronoa Shrine | 42 | 5 (acts twice) | `(fire or light) and (cleanse or immune_poison)` |
| 9076 | Dragon | story | 3250 Sanctissimus Shrine | 42 | 5 (acts twice) | `lightning` |
| 9044 | Gelidus | story | 3250 Sanctissimus Shrine | 43 | 5 (acts twice) | `fire and (resist_ice or cleanse)` |
| 9913 | Odin's Shadow | esper | 1000 Field | 45 | 4 | `lightning` |
| 9046 | Ignis | story | 3260 Mt. Reizan | 47 | 4 | `water and (resist_fire or aoe_heal)` |
| 9709 | Arena Rank 2 | arena | 2016 Colosseum | 48 | 4 | `any_magic and cleanse` |
| 9048 | Tellus | story | 3271 Forest Path | 49 | 5 (acts twice) | `wind and any_magic` |

### Tier D (5 in the party, 5 Visions, 6 continents, the Airship, a group heal or a revive)

| Group | Boss | Kind | Map | Logic level | Party | Rule beyond the baseline |
|---|---|---|---|---|---|---|
| 9110 | Jotunn Cave | cave | 10058 Jotunn Cave | 42 | 5 (acts twice) | `fire or dark` |
| 9111 | Malboro Varietas Cave | cave | 10059 Malboro Varietas Cave | 45 | 5 (acts twice) | `fire and cleanse` |
| 9138 | Sephiroth | optional | 10218 Whirlpool Hollow | 45 | 5 | `light and aoe_heal and revive and (mechamog_scan or (any_magic and 3 of water, fire, earth, ice))` |
| 9049 | Umbra | story | 3272 Wandering Lands | 50 | 5 (acts twice) | `light or resist_dark` |
| 9050 | Dante | story | 3280 Crystal Tower | 50 | 5 | `earth or light` |
| 9112 | Tartarosaurus Cave | cave | 10061 Tartarosaurus Cave | 50 | 5 | `ice` |
| 9914 | Bahamut | esper | 20001 Airship | 50 | 5 | `aoe_heal and revive` |
| 9922 | Sheratan | arms | 3290 Chamber of Arms | 50 | 5 | `fire` |
| 9924 | Elnath | arms | 3290 Chamber of Arms | 50 | 5 | `lightning` |
| 9927 | Alhena | arms | 3290 Chamber of Arms | 50 | 5 | `water or dark` |
| 9929 | Tegmine | arms | 3290 Chamber of Arms | 50 | 5 | `dark` |
| 9932 | Aldhafera | arms | 3290 Chamber of Arms | 50 | 5 | `lightning` |
| 9934 | Vindemiatrix | arms | 3290 Chamber of Arms | 50 | 5 | `dark` |
| 9940 | Brachium | arms | 3290 Chamber of Arms | 50 | 5 | `light` |
| 9943 | Shaula | arms | 3290 Chamber of Arms | 50 | 5 | `wind` |
| 9945 | Nunki | arms | 3290 Chamber of Arms | 50 | 5 | `fire` |
| 9952 | Dabih | arms | 3290 Chamber of Arms | 50 | 5 | `ice or light` |
| 9954 | Sadalsuud | arms | 3290 Chamber of Arms | 50 | 5 | none (no weakness) |
| 9957 | Alpherg | arms | 3290 Chamber of Arms | 50 | 5 | `ice or wind` |
| 9051 | Behemoth | story | 3280 Crystal Tower | 52 | 5 | `wind or light` |
| 7042 | Intangir | optional | 3010 Dragon’s Maw | 52 | 5 | `earth_magic or light_magic or dark_magic` |
| 9113 | Catacumba Cave | cave | 10062 Catacumba Cave | 54 | 5 | `(fire or light) and (immune_death or revive)` |
| 9114 | Necromonarch Cave | cave | 10063 Necromonarch Cave | 55 | 5 | `fire_physical or light_physical` |
| 9115 | Humbaba Cave | cave | 10064 Humbaba Cave | 55 | 5 | `wind and cleanse` |
| 9116 | Titanoraidos Cave | cave | 10065 Titanoraidos Cave | 60 | 5 | `ice` |
| 9117 | Malboro Menace Cave | cave | 10066 Malboro Menace Cave | 60 | 5 | `fire and cleanse` |
| 7057 | Rogue Magitek Weapon | optional | 3010 Dragon’s Maw | 63 | 5 | `lightning or water` |
| 9715 | Arena Rank 3 | arena | 2016 Colosseum | 70 | 5 | `any_magic and cleanse` |
| 9720 | Arena Rank 4 | arena | 2016 Colosseum | 99 | 5 | `any_magic and cleanse and aoe_heal and revive` |

## 6. Unshuffled Visions (`shuffle_visions = False`) and Side-Quest Locations

When `shuffle_visions` is disabled in [apworld/ff_resonance/options.py](../apworld/ff_resonance/options.py), Visions remain in the MultiWorld state for logic and `final_boss_visions` counting rather than being omitted:

1. Starter Visions (`Tronn (Vision)` `13024001` and `Leah (Vision)` `13045001`, normally granted during the skipped Mitra story event `C01_014_03`) are precollected via `push_precollected` in [apworld/ff_resonance/items.py](../apworld/ff_resonance/items.py).
2. `generate_early()` in [apworld/ff_resonance/world.py](../apworld/ff_resonance/world.py) forces `include_crystals.value = 1` so all 16 Sanctum of Light locations exist, and clamps `final_boss_visions` to the Visions the seed can give: the two starters, the 16 sanctums, and with `include_side_quests` the 7 quest Visions.
3. [apworld/ff_resonance/locations.py](../apworld/ff_resonance/locations.py) locks each of the 16 Sanctum Visions onto its `Sanctum of Light (...)` location (`place_locked_item`), `Sephiroth (Vision)` (`13113001`) onto `Whirlpool Hollow: Sephiroth` (`boss:9138`), and each quest Vision onto its quest's second reward. A boss's own fight location holds its Crystal Fragment.
4. Because locked items at checked locations are sent by the Archipelago server just like shuffled items, the client and Lua mod (`G.CrystalsPatch` and `BOSS_ROWS_NO_REWARD` in [FFRArchipelago/Scripts/game.lua](../FFRArchipelago/Scripts/game.lua)) require no special-case branching: touching the Sanctum crystal or defeating Sephiroth checks the location and grants its own Vision from the server.

### Unshuffled Vision Locations by Continent

| Vision | AP Item ID | Unshuffled Source | Continent / Region |
|---|---|---|---|
| `Tronn` | `13024001` | Precollected at start (`C01_014_03` skipped) | Starting Inventory |
| `Leah` | `13045001` | Precollected at start (`C01_014_03` skipped) | Starting Inventory |
| `Clive` | `13114001` | `Sanctum of Light (Clive)` (`10216`) | `Grandshelt` |
| `Warrior of Light` | `13054001` | `Sanctum of Light (Warrior of Light)` (`10203`) | `Lanzelt` |
| `Cloud` | `13099001` | `Sanctum of Light (Cloud)` (`10208`) | `Lanzelt` |
| `Sephiroth` | `13113001` | `Whirlpool Hollow: Sephiroth` (`boss:9138`, map `10218`) | `Lanzelt` |
| `Terra` | `13091001` | `Sanctum of Light (Terra)` (`10201`) | `Kolobos` |
| `Noctis` | `13112001` | `Sanctum of Light (Noctis)` (`10202`) | `Dirnado` |
| `Zidane` | `13103001` | `Sanctum of Light (Zidane)` (`10206`) | `Dirnado` |
| `Onion Knight` | `13085001` | `Sanctum of Light (Onion Knight)` (`10207`) | `Dirnado` |
| `Tidus` | `13105001` | `Sanctum of Light (Tidus)` (`10200`) | `Olderion` |
| `Firion` | `13083001` | `Sanctum of Light (Firion)` (`10205`) | `Olderion` |
| `Squall` | `13101001` | `Sanctum of Light (Squall)` (`10209`) | `Olderion` |
| `Shantotto` | `13107001` | `Sanctum of Light (Shantotto)` (`10210`) | `Zoldaad` |
| `Cecil` | `13087001` | `Sanctum of Light (Cecil)` (`10211`) | `Zoldaad` |
| `Y'shtola` | `13110001` | `Sanctum of Light (Y'shtola)` (`10212`) | `Zoldaad` |
| `Bartz` | `13089001` | `Sanctum of Light (Bartz)` (`10213`) | `Mysidia` |
| `Lightning` | `13109001` | `Sanctum of Light (Lightning)` (`10214`) | `Mysidia` |
| `Vaan` | `13108001` | `Sanctum of Light (Vaan)` (`10215`) | `Mysidia` |

### Vision Side-Quests (`DT_RequestData.json` & `DT_TalkEventData_VisionCharaEvent.json`)

The remaining 7 Visions come from multi-step character events (`CharaEvent`). At `story = 8000`, all `AcceptCondition` checks on `{progress:0}` are satisfied without checking whether a specific party member is in the active roster, but two quests test another quest's completion counter (`{progress:7}` and `{progress:36}`), and several quests span multiple continents.

| Quest ID | Quest Name | Vision & Extra Reward | Reward Event Row (`Comp`) | Prerequisite at `story = 8000` | Start Map | Step Maps & Boss Fights | Required Continents in Logic |
|---|---|---|---|---|---|---|---|
| `Q22` (`ChrEv_0340`) | Errand's End | `Amelia` (`13017`) + `Magicite` (`25001`) | `ChrEv_0340_005_01` (`{progress:37}>=50`) | `{progress:7}>=60` (`Q06` Token Legacy complete) | `2110` Zoldaad Capital (bulletin board) | `3160` Zoldaad Castle, `2110-2114` Zoldaad -> `2070` Olderion -> `3100` Waterfall Way -> `2110` Zoldaad | `Zoldaad` + `Olderion` |
| `Q23` (`ChrEv_2810`) | Forger of Wills | `Aileen` (`13080`) + `Magicite` (`25001`) | `ChrEv_2810_007_03_03` (`{progress:38}>=40`) | None (`{progress:0}>=5010`) | `2060` Dilmagia (`Dirnado`) | `2061` Shipyard, `2060` Dilmagia (`Dirnado`), `2120` Rebel Hideout (`Zoldaad`), `2020` Village of Kol (`Lanzelt`) -> `2060` Dilmagia | `Dirnado` + `Zoldaad` + `Lanzelt` |
| `Q24` (`ChrEv_2280`) | Victoria Revivified | `Victoria` (`13027`) + `Magicite` (`25001`) | `ChrEv_2280_005_01` (`{progress:39}>=50`) | None (`{progress:0}>=5060`) | `2130` Mysidia (`Mysidia`) | `2130` Mysidia -> `3213` Victoria's Shrine (`Mysidia`) -> `1000` Mysidia field -> `2130` Mysidia (battle `9107`) | `Mysidia` |
| `Q25` (`ChrEv_0410`) | The Call from Beyond | `Camille` (`13033`) + `Magicite` (`25001`) | `ChrEv_0410_007_02` (`{progress:36}>=60`) | None (`{progress:0}>=5000`) | `2113` Imperial Residences (`Zoldaad`) | `1000` Zoldaad field (`ChrEv_0410_002_01`) -> `3121` Phantom Train (`Zoldaad`, battle `9095`) | `Zoldaad` |
| `Q28` (`ChrEv_0470`) | The Shield of the Weak | `Charlotte` (`13060`) + `Magicite Cryst` (`25002`) | `ChrEv_0470_006_01` (`{progress:40}==50`) | None (`{progress:0}>=7000`) | `2030` Grandport Harbor (`Lanzelt`) | `2012`/`2017` Grandshelt -> `3040` Kolobos Ruins (battle `9104`) -> `3031` Cavern of Swords (`Lanzelt`, battle `9105`) -> `2017` Grandshelt | `Lanzelt` + `Grandshelt` + `Kolobos` |
| `Q31` (`ChrEv_2630`) | O General! My General! | `Wilhelm` (`13062`) + `Magicite Cryst` (`25002`) | `ChrEv_2630_005_01` (`{progress:48}==50`) | `{progress:36}==60` (`Q25` Camille quest complete) | `2111` Zoldaad Castle Plaza (`Zoldaad`) | `1000` Zoldaad field (`!{flag:443}`, `!{flag:444}`) -> `2110-2114` Zoldaad -> `3130`/`3131` Weapons Factory -> `2110-2114` Zoldaad | `Zoldaad` |
| `Q32` (`ChrEv_0420`) | The Admirable Apprentice | `Ayaka` (`13051`) + `Magicite Cryst` (`25002`) | `ChrEv_0420_005_01` (`{progress:47}==50`) | None (`{progress:0}>=7020`) | `2170` Town of Sian (`Pharm`) | `3100` Waterfall Way (`Olderion`) -> `10030` Infernal Hollow (`Zoldaad`, battle `9134`) -> `3050` Mt. Thunderclap (`Dirnado`) -> `2170` Sian (`Pharm`) | `Pharm` + `Olderion` + `Zoldaad` + `Dirnado` |

Note on `2113: Imperial Residences` (`Q25` Camille start): [tools/gen_apworld_data.py](../tools/gen_apworld_data.py) lists `2113` in `NO_OPEN_WORLD_ROUTE` because `transitions.tsv` has no walk-trigger door into `2113`. In-game, `2113` is reached from `2110: Zoldaad, the Imperial Capital` via the Zoldaad streetcar talk event (`C04_06Zol_01_Choice`).

### Party Member Character Quests (`Q00-Q07` in `DT_RequestData.json`)

For future side-quest location checks (and `Q06`, which gates `Amelia` `Q22`), these are the map and continent requirements of the 8 party member quests at `story = 8000`:

| Quest ID | Quest Name | Character & Accessory Reward | Reward Event Row (`Comp`) | Start Map | Step Maps & Boss Fights | Required Continents in Logic |
|---|---|---|---|---|---|---|
| `Q00` (`ChrEv_0010`) | A New Leaf | Rain (`12050` Knight's Medallion) | `ChrEv_0010_010_01` (`{progress:1}>=90`) | `20002` Airship Deck | `2012`/`2017`/`2000` Grandshelt -> `3100` Waterfall Way (`Olderion`, battle `9091`) -> `20002` Airship Deck | `HasAirship` + `Grandshelt` + `Olderion` |
| `Q01` (`ChrEv_0020`) | The Twin Titleholders | Lasswell (`12051` Crest of Criticality) | `ChrEv_0020_007_02` (`{progress:2}>=70`) | `2150` Gaberada (`Gronoa`) | `2150` Gaberada -> `10001` Lost Cave (`Grandshelt`, battle `9092`) -> `2150` Gaberada | `Gronoa` + `Grandshelt` |
| `Q02` (`ChrEv_0030`) | Shimmering Reflections | Fina (`12052` Blessed Pendant) | `ChrEv_0030_007_01` (`{progress:3}>=50`) | `2130` Mysidia (`Mysidia`) | `3000`/`3001` Earth Shrine (`Grandshelt`) -> `3030` Siren's Tower (`Lanzelt`) -> `2070` Olderion & `2080` Lake Dorr (`Olderion`) | `Mysidia` + `Grandshelt` + `Lanzelt` + `Olderion` |
| `Q03` (`ChrEv_0040`) | Beyond the Blue | Lid (`12053` Chocobo Nitro) | `ChrEv_0040_006_01` (`{progress:4}>=50`) | `2061` Shipyard (`Dirnado`) | `3060` Mobliz Shipyard & `2060` Dilmagia (`Dirnado`, battle `9093`) -> `20001` Airship | `Dirnado` + `HasAirship` |
| `Q04` (`ChrEv_0050`) | Nichol's Duty | Nichol (`12054` Enchanted Ring + Leviathan) | `ChrEv_0050_007_01` (`{progress:5}>=60`) | `2070` Olderion (`Olderion`) | `2080` Lake Dorr & `3080` Cave of Waters (`Olderion`, battle `9094`) -> `2070` Olderion | `Olderion` |
| `Q05` (`ChrEv_0060`) | Last Respite | Archwitch Fina (`12056` Moonlight Ring) | `ChrEv_0060_008_01` (`{progress:6}>=70`) | `2017` Grandshelt Capital (`Grandshelt`) | `2015`/`2016`/`2012` Grandshelt -> `20002` Airship Deck | `Grandshelt` + `HasAirship` |
| `Q06` (`ChrEv_0070`) | Token Legacy | Jake (`12047` Trick Coin) | `ChrEv_0070_008_01` (`{progress:7}>=60`) | `2110` Zoldaad Capital (`Zoldaad`) | `2110-2114` Zoldaad Capital, `2101`/`2102` Downtown Zoldaad, `3160` Zoldaad Castle (battle `9096`) | `Zoldaad` |
| `Q07` (`ChrEv_0080`) | Mysidia, Ever Blooming | Sakura (`12055` Amulet of Magic Absorption) | `ChrEv_0080_006_01` (`{progress:8}>=60`) | `2130` Mysidia (`Mysidia`) | `2130` Mysidia, `3190` Arcane Library, `3200` Tower of Mysidia (battle `9097`) | `Mysidia` |

## 7. Pacing of default seeds (round 168)

60 default seeds (random continent, two random starting members, on foot, `shuffle_visions` on), filled and played through by spheres, the same 60 again without round 167's Vision rule. "Done" is how many of the seed's locations (about 620) the player can have taken before the boss comes into logic. Medians, with the middle half of the seeds in brackets:

| | Without the Vision rule | With it |
|---|---|---|
| First tier B boss | 11% done (9 to 23%) | 16% done (9 to 24%) |
| Visions held then | 4 (2 to 6), as few as 1 | 5 (3 to 7), never under 3 |
| First tier C boss | 36% done (26 to 46%) | the same |
| First tier D boss, Behemoth and the goal | 50% done (46 to 62%) | the same |
| Visions held at tier D | 14 (11 to 17), as few as 3 | 14 (11 to 17), as few as 6 |

- The rule moved the first tier B boss later in 9 of the 60 seeds, by up to 17 points, and earlier in none. Before it, 16 of the 60 seeds had a tier B boss in logic with fewer than 3 Visions.
- Tiers C and D did not move: party members and continents come later than the Visions those tiers ask for.
- The third Vision comes at a median 9% done, the fifth at 19%.
- The first tier B bosses are most often Alluvion (Water Shrine), Liquid Thunder, Guardian and Gogmagog Cave. The first tier D is most often Dante, or a cave master (Tartarosaurus, Catacumba, Titanoraidos). Behemoth comes into logic with the rest of tier D, at the same point.

Made with a test run in the scratch Archipelago copy (`get_spheres`, round 168). The two runs fill differently, so a seed is not the same seed in both.

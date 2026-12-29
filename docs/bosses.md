# Bosses: design draft

How boss fights come back into an open world seed, and how they open the Crystal Tower.

**Asked for (round 59, 2026-11-11):** bosses back in the game. Each boss gives an item reward (a "Crystal Fragment" or similar). The fragments are an objective: for example, 10 of them open the tower.

Facts here come from the game data dump (`dump/tables`, `dump/maps`, `data/game/`) unless a round is named. Related: [IDEAS.md](../IDEAS.md) ideas 24 (the tower's objectives), 25 (boss fights, the `ffrap_bossfight` test), and 29 (boss logic), [open_world.md](open_world.md), and [boss_logic.md](boss_logic.md) (capability macros, 8-element mitigation, per-boss rules, and unshuffled Vision placement).

## 1. How the game starts a boss fight

- A talk row with `encountGroupId` starts a battle group from `DT_BattleGroup`. 210 rows do this, for 173 groups that exist.
- A map actor runs the row. The actor holds a list of `Condition` and `EventId` pairs: `m_EventSettings` in the level file, `m_EventList` on the live actor (round 59). Four kinds of actor start fights:

| Actor | Used for |
|---|---|
| `BP_MapUnit_NPC_C` | An enemy you can see and touch: the cave masters |
| `CPP_MapGimmick_EventTrigger`, `BP_MapGimmick_EventTrigger_C` | A zone you walk into: Liquid Thunder, the Sanctissimus fights |
| `BP_MapGimmick_InteractEventTrigger_C` | A spot you press a button at: the Twelve Arms pedestals |
| `BP_MapTransitionTrigger_C` | A door into the boss room: most story bosses |

- The group's `battleFinishEventId` names the row to run after a win. That row turns on a flag or moves a counter. The actor's condition tests the same flag, so the boss is gone after a win.
- **A win can be seen with no change to the game:** watch the flag the win row sets.

## 2. Which fights still work at story 8000

An open world save starts at story 8000. A trigger that tests `{progress:0}==N` for an earlier N never fires again. A trigger that tests only its own flag still works. The user saw this in round 59: Liquid Thunder stands on Mt. Thunderclap and starts its fight.

### Tier 1: work now, with their own flag (27 fights)

| Fight | Level | Map | Win flag |
|---|---|---|---|
| Marauder | 15 | 10051 Marauder Cave (Lanzelt) | 146 |
| Shoggoth | 25 | 10052 Shoggoth Cave (Dirnado) | 214 |
| Rukh | 26 | 10053 Rukh Cave (Olderion) | 319 |
| Mindflayer | 28 | 10054 Mindflayer Cave (Olderion) | 320 |
| Gogmagog | 34 | 10055 Gogmagog Cave (Zoldaad) | 433 |
| Pyroviper | 37 | 10056 Pyroviper Cave (Zoldaad) | 434 |
| Salome | 39 | 10057 Salome Cave (Mysidia) | 548 |
| Jotunn | 42 | 10058 Jotunn Cave (Mysidia) | 549 |
| Malboro Varietas | 45 | 10059 Malboro Varietas Cave (Olderion) | 550 |
| Tartarosaurus | 50 | 10061 Tartarosaurus Cave (Pharm) | 551 |
| Catacumba | 54 | 10062 Catacumba Cave (Gronoa) | 552 |
| Necromonarch | 55 | 10063 Necromonarch Cave (Gronoa) | 614 |
| Humbaba | 55 | 10064 Humbaba Cave (Gronoa) | 615 |
| Titanoraidos | 60 | 10065 Titanoraidos Cave (Pharm) | 700 |
| Malboro Menace | 60 | 10066 Malboro Menace Cave (Pharm) | 701 |
| Liquid Thunder | 13 | 3050 Mt. Thunderclap | 215 |
| Sephiroth | 45 | 10218 Whirlpool Hollow | 1018 |
| Intangir | 52 | 3010 Dragon's Maw | 928 |
| Rogue Magitek Weapon | 63 | 3010 Dragon's Maw | 929 |
| Archaeoaevis | 40 | 3250 Sanctissimus Shrine | 608 |
| Dad Bomb | 40 | 3250 Sanctissimus Shrine | 609 |
| Test Rider | 40 | 3250 Sanctissimus Shrine | 610 |
| Yakhanati | 40 | 3250 Sanctissimus Shrine | 611 |
| Arch Gargoyle x2 | 40 | 3250 Sanctissimus Shrine | 612 |
| Dragon | 42 | 3250 Sanctissimus Shrine | 613 |
| Liquid Flame | 32 | 3180 Nameless Ruins | 526 |
| Iron Giant | 32 | 3180 Nameless Ruins | 527 |

The 15 cave masters also turn on flags 1231 and 1232 (shared). The 12 magic pots (flags 914 to 925) work the same way, but they are item puzzles, not bosses.

Left out: the Antlion (world map, Grandshelt, level 20). Its win turns on flag 113 only when flag 10 is on. With flag 10 off the win row sets nothing, so the fight would come back each time. Round 69: the Antlion is a location from world 0.21.1 ("Lanzelt Desert: Antlion", kind `optional`, area Lanzelt), and the mod makes every win take the branch that sets flag 113. Round 67: the Antlion's sandpit is in Lanzelt, at (10814, 13272), not Grandshelt. It is there at story 8000. The Chocobo crosses the sandpit with no fight (`!{ride}` in its trigger), so the Antlion is a gate for a start without the airship (`open_world.md`, section 4).

What a win gives in the game: a cave master gives Magicite (a Shard, a Magicite or a Cryst, by level). Sephiroth gives his vision (13113). The others give nothing. Archaeoaevis's win row writes story 6123, and the two Nameless Ruins bosses write story 5080 and 5110; the mod clears those story writes.

Round 59: the user saw the cave masters and their rewards work on the open world start.

Seen in game: each cave's entrance is open at story 8000, and the Sanctissimus fights and Dragon's Maw can be reached.

### Tier 2: behind a side quest (about 60 fights)

These test a side-quest counter (`{progress:N}`, N not 0) or an item. They may work at 8000, but each quest has steps before the fight.

| Fights | Tested by | Win seen by |
|---|---|---|
| Ramuh (Mt. Thunderclap) | `progress:12` at 0 or 10, flag 12 off | flag 92 |
| Titan (world map, Lanzelt) | item 10499, `progress:13` | flag 96 |
| Ifrit | `progress:18` | flag 94 |
| Shiva (world map, Mysidia) | `progress:20` at 20 | flag 95 |
| Odin's Shadow | `progress:17` | `progress:17` at 30 |
| Bahamut | `progress:46` at 10 | flag 98 |
| Gilgamesh, three fights | `progress:54`. The first is a trap chest in Siren's Tower | `progress:54` |
| Ultima Weapon | a chapter 9 side quest | its win row |
| Typhon, Adamandelion, Sahagin, Phantom Train, Ashasaur, Blood Dragon | each character's quest counter | the counter |
| Twelve Arms, 12 at level 50 and 12 at level 75 | the weapon in the bag, at a pedestal in the Chamber of Arms (3290) | the Victory row's flag |
| Arena, 20 fights up to Shinryu (95) and Omega (99). From mod 0.52.2 (round 63) the Brawler, Gladiator and Champion fights (groups 9705 to 9721) are scaled as bosses; the Fledgling fights use field enemies and are not | the Colosseum's ranks | the rank's proof item (29000 to 29003) |

Siren and Leviathan are story fights (tier 3). Both will give Crystal Fragments: the player starts with Siren as a summon, and the Leviathan summon comes from a side quest.

### Tier 3: story bosses, gone at 8000 (about 28 fights)

Belmodar, The Hunger, Siren, Mom Bomb, Guardian, Epimetheus, Adrastea, Aether (two), Wave Lopros, Water Dragon, Leviathan, Alluvion (two), Ignis (four), the Emperor of Zoldaad, Evan, Lazarov, Slagworm, Byblos, Malboro, Archwitch Fina, Tellus (three), Lux, Elfdrit, Lasswell (two), Gelidus, Umbra (two), Dante, Behemoth.

What they carry:
- The trigger tests one story value, for example Belmodar's `{progress:0}==1040` (condition 1001).
- The fight row is a story scene, and the win row is another. Both move the story counter. Neither can run in an open world.
- 33 groups have a scripted event inside the battle (`battleEventId`), such as tutorial text or a forced loss.
- Some have no trigger of their own. They start from the row before them (Adrastea after the train scene, Leviathan, Lazarov).

`BP_MapTransitionTrigger_C` stores its condition and event list in `mTransitionDataList` (each entry has `pointId`, `FlagCondition`, `isEventOnly` and `EventList`). For The Hunger on map 3040 (Kolobos Ruins), `pointId = 5000` runs `C01_030_01` when `FlagCondition = {progress:0}==1230`.

## 3. Bringing the story bosses back

**What is proven (round 49 to 52, `ffrap_bossfight`):**
- A fight row pointed at any battle group starts that boss on its own stage (Siren from the sword pedestal).
- A chest with `IsTrap` starts a boss in any map that has battles.
- A win row must be a Sequence row with a real sequence. `Gim_EV_Majipot_Delete_02` works and is short.
- A flag on the win row is a working check (flag 1440).

**Built for the first three tier 3 bosses (world 0.19.0, mod 0.50.0):**
- Pre-fight talk rows (`C01_008_02`, `C01_030_01`, `C02_208_01`) have their story writes and flag writes cleared and jump to the unused encounter row `SubEv_C02_SymbolEnemy_Encount`, while `G.SyncStoryBossTrigger` sets `SubEv_C02_SymbolEnemy_Encount.encountGroupId` to the current map's boss group and points that group's win event to `Gim_EV_Majipot_Delete_02`.
- Belmodar (group 9004, flag 1240, map 3000 Earth Shrine): `G.SyncStoryBossTrigger` rewrites `BP_MapGimmick_EventTrigger_C` (`m_EventList[1]` to `!{flag:1240}` / `SubEv_C02_SymbolEnemy_Encount`) and shows `BP_MapUnit_NPC_C` (unit 10003) until flag 1240 is set.
- The Hunger (group 9012, flag 1241, map 3040 Kolobos Ruins): `G.SyncStoryBossTrigger` rewrites `BP_MapTransitionTrigger_C` (`pointId = 5000`) to `FlagCondition = !{flag:1241}`, `isEventOnly = true`, and `EventList[1].EventId = SubEv_C02_SymbolEnemy_Encount`.
- **Round 74: after the win, that rewrite closed Tellus's door in the Nameless Ruins (map 3180).** Once the boss flag is on, the first entry no longer holds, and the game takes the door's next entry. The Hunger's next entry leads on. Tellus's goes to map -1, so the stairs to the upper floor led nowhere. In the game, the first entry has no condition and always goes to point 5000; the fight plays only at story 5070. Mod 0.59.0 gives the 3180 entry `reopen`: once Tellus is won, the first entry is a plain door again (`FlagCondition` empty, `isEventOnly` false, the fight row's condition `!{flag:1245}`). **Round 134: Dante's teleporter did nothing after his win** in the same visit, though its second entry held. Every `data` door now does the same as `reopen` once won, taking the destination from the door's plain entry.
- Mom Bomb (group 9014, flag 1242, map 2050 Dwarven Forge): `G.SyncStoryBossTrigger` rewrites `BP_MapUnit_NPC_C` (unit 10037) to `m_VisiblFlagCondition = !{flag:1242}` and `m_EventSettings.EventList[1]` to `SubEv_C02_SymbolEnemy_Encount`, and shows the pawn with collision enabled until flag 1242 is set.
- While on one of those maps, `Gim_EV_Majipot_Delete_02.OnFlagList[1]` is set to that map's boss flag (`1240` to `1242`), and restored to `915` on other maps so the magic pot puzzles keep their own flag.
- `ffrap_bossfight trigger` runs `G.SyncStoryBossTrigger` with step-by-step pre-write logging.

**Round 62: The Hunger looped.** The door started the fight again as the party came back from it, before the win row ran, so flag 1241 never came on. The Hunger also ships with 0 EXP and in the Enemy category, so it was scaled as a plain enemy and gave nothing. Mod 0.51.0:
- Each fight's condition is `!{flag:N}&!{flag:1441}` (round 134, part fifteen). Flag 1441 is the fought flag: each fight row turns it on, and the mod turns it off once the field has been up for about 2 seconds on a story boss map, or at once on any other map. Until then it was a ready flag the fight needed on, which was off as the player arrived, and a door or zone judged on arrival let the player through the first time. Visibility conditions stay `!{flag:N}`.
- A unit in a boss location's battle group is scaled as a boss. While scaling is on, one with 0 EXP gets about 1350 EXP at level 14, moved along the EXP curve to its level.

Scripted fights need care one by one. The first Umbra and the Ignis and Evan duels end by script or use a fixed party. Leave those out of the first pass.

## 4. The reward and the objective

**Decided (round 59 and round 61, the user):**
- A story boss holds a locked Crystal Fragment and no shuffled item.
- A cave master holds a shuffled item. Its own Magicite goes into the pool.
- The tower's last climb needs `final_boss_fragments` fragments, beside `final_boss_characters` and `final_boss_visions`. Round 73 (world 0.27.0): the default is 14 of the 21 (the user). Round 151 (world 0.33.4): 34 (the user); a default seed has more than that. Round 216 (world 1.1.5): 25 (the user). Round 233 (world 1.2.1): 30 (the user), which a default seed's bosses still cover.
- Siren and Leviathan both hold Crystal Fragments as story bosses.

**Newly introduced idea:**
- Can every boss give give both a Crystal Fragment and a regular location check reward?

**Built (world 0.17.0 to 0.19.0, mod 0.48.0 to 0.50.0):**
- `data/bosses.tsv` lists 30 fights: battle group, win flag, map, kind. The kind `story` gives a fragment (12 fights: Liquid Thunder, the six Sanctissimus fights, Liquid Flame, Iron Giant, Belmodar, The Hunger and Mom Bomb). `cave` and `optional` (Sephiroth, Intangir, the Rogue Magitek Weapon) give a shuffled item.
- A location's key is `boss:<battle group>`. Its region is the continent of its map.
- The mod sends the check when the win flag is on. It empties the cave masters' and Sephiroth's reward lists, and takes story 6123 out of Archaeoaevis's win row.
- A Crystal Fragment is nothing in the game (item kind `token`). The client counts them and writes the count in the `cfg finalboss` line.

**Round 60: all of it works in game.** The cave masters, Liquid Thunder, the six Sanctissimus fights and both Dragon's Maw bosses start, end and send their checks. Sephiroth is open from the start but took no damage at party level 28, even with scaling at 1%: scaling does not write defence. Round 72 correction: the level curve does move Defence and Mind with level (`GROWTH_ORDER` in `game.lua`); only the strength percentages (HP, Attack, Intelligence) leave them alone. Sephiroth's Defence is 1.5x a normal enemy's of his level, so it does not explain the 0 damage either (`docs/boss_logic.md`, section 2).

**Changed after round 60 (world 0.18.0, mod 0.49.0):**
- A boss with a shuffled item keeps its reward pop-up. Its win row gives one Potion in place of its own reward, and the mod writes what the boss held into the pop-up, as for a chest. Not seen in game yet: whether that pop-up is the same dialog box as a chest's.
- `priority_bosses` (on by default) makes the cave masters and the two Dragon's Maw bosses priority locations. Sephiroth is left out until his fight can be won at a fair level. A boss in an excluded region stays excluded.

The two ways to count that were compared:

| | Wins counted by the mod | Crystal Fragment items |
|---|---|---|
| How | The mod counts boss flags on the save | Each boss location holds a locked "Crystal Fragment" item. The client counts fragments received, as it counts visions |
| Logic | An event item per boss | `state.has("Crystal Fragment", player, N)` |
| Seen in | Our notice at the tower | The Archipelago tracker and item feed, and the tower notice |
| Shuffled fragments | No | Possible later: put fragments in the pool, so other players find them |
| A boss's other reward | The location's shuffled item | Needs a second location per boss for a shuffled item |

A third way is fragments shuffled into the whole pool, with bosses as plain checks. Then bosses matter less: a player could reach the count without a fight.

Boss MRP is `ap` in the battle group, which the mod already scales. A large boss MRP makes bosses pay for growth (idea 25).

**Round 97 (the user):** every boss, story, cave master or optional, holds a shuffled item and gives a Crystal Fragment on a location of its own (`fragment:<group>`), checked by the same win. The finish rows that gave nothing get the stand-in Potion, so each win shows its pop-up: the shared story row only on the story boss maps, as it is the game's Majipot row too. Options: `priority_bosses` (cave masters and optional bosses, Sephiroth left out), `priority_story_bosses`, and `priority_espers` (round 155).

## 4a. The story boss survey (round 71, off-line)

Every battle group with a Boss-category unit (155), walked back from its fight row to the map actor that starts it: through talk rows, transition event lists, and earlier fights' win rows. For the story fights (groups 9000 to 9099) not yet in the mod:

| Group | Boss | Map | Starts from | Built in mod 0.55.0? |
|---|---|---|---|---|
| 9013 | Siren | 3030 Siren's Tower | door `m_EventList`, story 1230 | yes, flag 1243 |
| 9017 | Aether | 3070 Wind Shrine | door `m_EventList`, story 2130 | yes, flag 1244 |
| 9031 | Tellus | 3180 Nameless Ruins | door transition point 5000 | yes, flag 1245 |
| 9038 | Tellus | 3200 Tower of Mysidia | zone `m_EventList`, story 5290 (and an NPC) | yes, flag 1246 |
| 9039 | Lux | 3230 Rugged Mountain Path | zone `m_EventList`, story 6080 | yes, flag 1247 |
| 9040 | Elfdrit | 3240 Gronoa Shrine | native zone `m_EventList`, story 6110 | yes, flag 1248 |
| 9044 | Gelidus | 3250 Sanctissimus Shrine | automatic door `m_EventList2`, story 6160 | yes, flag 1249 |
| 9046 | Ignis | 3260 Mt. Reizan | zone `m_EventList`, story 7030 | yes, flag 1950 |
| 9048 | Tellus | 3271 Forest Path (round 76; the Wandering Lands' zone, 3270, is left to the story) | zone `m_EventList`, story 7050 | yes, flag 1951 |
| 9051 | Behemoth | 3280 Crystal Tower | automatic door `m_EventList2`, story 8020 | yes, flag 1960 |
| 9001 | Umbra | 3020 | door, story 1110 | no: a scripted loss (win and loss run the same row) |
| 9024, 9025 | Ignis | 3130 | native zone, story 4140 | no: 9024 is a scripted loss, and 9025 follows it |
| 9016 | Adrastea | 3060 | after battle 9905, in a chain with flags 210 and 211 | round 121: the zone before the third lift (`C02_Moburizu_001_01`, `Dng_04Dir_41_01_EV`), flag 1952 |
| 9021, 9023, 9028, 9029, 9045 | Leviathan, Ignis, Evan, Lazarov, Aether | | no actor found: they run inside longer story scenes | not yet |
| 9027 | Emperor of Zoldaad | 3160 | door with no condition | not yet: to look at |
| 9035 | Byblos | 3190 Arcane Library | a bookshelf (`InteractEventTrigger`), story 5108, hidden otherwise | not yet: the shelf is hidden |
| 9037 | Archwitch Fina | 10041, 10042 | native zone, story 5270 | round 158 (the user): a spot fight on the Battlefield (10042) at (16981, 1662, 302), battle sprite 416, flag 1964 |
| 9042, 9043 | Lasswell | 3250 | door, story 6140 | not yet: a party member's duel |
| 9047 | Alluvion | 3260 | runs after a door into map 2180 | not yet: shares map 3260 with Ignis |
| 9049 | Umbra | 3272 Wandering Lands | after a door, which itself tests `{progress:0}<7090` | round 219 (the user): a spot fight at Archwitch Fina's coordinates (16981, 1662, 302), battle sprite 2067, flag 1966 |
| 9054 to 9056 | Chaotic Darkness, Sol | 3281 | the tower top's chain | no: the final battle |
| 9061 | Alluvion | 3110 Water Shrine | a door's `eventList2` and an after-arrival list | not yet |

**Built (mod 0.55.0, world 0.22.0):** the ten marked "yes". Each is a story boss with a locked Crystal Fragment (22 fragment bosses in all). The mod's new kind `list` rewrites the entry in the named event list (`m_EventList` or `m_EventList2`) on every actor of the named class, the entry that names the boss's own row, to `!{flag:N}&{flag:1441}` (since round 134, part fifteen `&!{flag:1441}`) and the shared fight row. Nothing else on the actor changes, so a door is a door again after the win. The NPCs that showed some bosses before their fights stay hidden: the fight starts at the zone or door alone.

**Round 72:** Behemoth (9051) is out again: it sits right before the final boss, and in the story the Sworn Six weaken it first (the user's call). **Round 73:** it is still no location, but it gates the tower's third section in logic as a tier B fight, and the Sworn Six's three fixed-damage assist skills deal 1 (mod 0.58.0, world 0.26.0; docs/playtesting.md). Elfdrit's zone and the Wandering Lands' two Tellus zones are made 4 times bigger while their boss stands (`scale` in `G.STORY_BOSSES`): the user had to hunt for Elfdrit's and never found Tellus's. **Round 75:** that made them smaller. The zone's box is its actor's root, so `SetActorScale3D(4, 4, 4)` replaced the level's scale: the Forest Path's line across the path (14.1 x 0.44 x 3) became a small box the player walked past. `size` now sets each zone's scale from its own shape. Tellus's zone in the Tower of Mysidia walked the player to a point east of it first, and from the sides a stairway stopped the walk for good; `nowalk` clears the walk's target. **Round 76:** a zone did nothing on the first pass. The game judges a gimmick's state (`m_GimmickCondition`) at the map's load, from the rows as they were then, and turns the zone off; it looks again only on a flag change of its own. The mod turns boss zones on (`SetGimmickCondition(0)`) while their boss stands.

**Boss logic, first step (world 0.23.0).** Each boss has a `tier` in `data/bosses.tsv`, set from its highest unit level by the bands in `boss_logic.md`, section 2: A to 20, B 21 to 39, C 40 to 49, D 50 and up, and the optional superbosses D. The world's rule per tier (`locations.TIER_NEEDS`): A nothing more; B 3 party members and 2 continents unlocked (in reach, since round 204); C 4 and 4; D 5 and 6, and the Airship when it is an item. Party counts above what the seed can give are lowered to it. Fina's Psyche takes Tellus's (9038) tier, and Sanctissimus Shrine's chests and shards take the highest of its first three fights' (Archaeoaevis, Dad Bomb, Test Rider, all C; round 72, the user). The capability rules (healing, elements, status) are the next step.

## 4b. The round 133 survey (v0.34.0 Stage B, off-line)

**The table:** `data/game/event_fights.tsv`, from `tools/gen_from_dump.py`. One row per battle group and each way it starts. It lists every group a talk row starts, and every group with a Boss unit that is not a random battle. Each row has the fight's talk row and fixed party, the map actor whose event chain reaches it, that actor's conditions, the battle event, and what the win row and the rows after it write (flags, counters, items). 228 groups.

**What it showed:**
- **The Boss category misses story bosses.** Wave Lopros, Water Dragon, Epimetheus, Slagworm, Malboro and Dante are in the Enemy category. Round 71's survey went by the category, so it never listed them.
- **A battle event is no problem.** Ten located bosses already have one (Belmodar, The Hunger, Adrastea, the three Tellus fights, Lux, Gelidus, Ignis, the Antlion).
- **Fixed parties:** Lasswell's two fights are Rain alone, Evan's is Lid alone, and the last Sol is Rain alone (`OverwriteBattleParty`). The mod's shared fight row has no fixed party, so these would be fought by the whole party.

### Tier 3 with a map actor

Each starts at one door or zone whose entry tests one story value. This is the shape the mod's `list` kind already rewrites (section 4a). Tier is from the highest unit level (section 4a, "Boss logic").

| Group | Boss | Level, tier | Map | Starts from | Notes |
|---|---|---|---|---|---|
| 9018 | Wave Lopros, with two Snappers | 20, A | 3080 Cave of Waters | door (uid 14), story 3030 | the user's scratchpad |
| 9019 | Ribosome, Green Soul | 21, B | 3090 Old Town, Olderion | zone (uid 1), story 3060 | a small fight before Water Dragon |
| 9020 | Water Dragon | 21, B | 3090 Old Town, Olderion | zone (uid 4), story 3070 | |
| 9904 | Guardian | 25, B | 3060 Mobliz Shipyard | zone (uid 50), story 2095 | win sets flag 212 |
| 9905 | Epimetheus, with a Security Eye | 16, A | 3060 Mobliz Shipyard | zone (uid 47), flag 210, not 211, story 2095 | in the game its win leads to Adrastea |
| 9027 | Emperor of Zoldaad, with a Wraith Praetorian | 30, B | 3160 Zoldaad Castle | door (uid 1): the Throne Room Key, flag 422, story 4210 | battle event 4330 |
| 9030 | Slagworm | 33, B | 3170 (Mysidia) | zone (uid 0), story 5040 | |
| 9035 | Byblos | 36, B | 3190 Arcane Library | bookshelf (uid 34), shown only at story 5108 | the Library's page fights (9032 to 9034, 9097, 9098) move the story to 5108 first |
| 9036 | Malboro | 35, B | 3212 Fina's Psyche | zone (uid 19), story 5210 | can a player reach 3212 at story 8000? |
| 9042, 9043 | Lasswell, two fights | 43, C | 3250 Sanctissimus Shrine | door (uid 8), story 6140; then the NPC, shown at 6150 | Rain alone; 9042's win runs 9043's fight row |
| 9061 | Alluvion | 26, B | 3110 Water Shrine | door (uid 17), story 3180 | battle event 3270 |
| 9047 | Alluvion | 48, C | 3260 Mt. Reizan, and a world map door | door, story 7040 | battle event 7110; Ignis (9046) is on 3260 already |
| 9049 | Umbra | 50, D | 3272 Wandering Lands | door (uid 3), story 7080, shown only below 7090 | battle event 7180; win sets flags 1363, 1364 |
| 9050 | Dante, with a Specter | 50, D | 3280 Crystal Tower | door (uid 2), story 8010 | before Behemoth |

**Round 134:** built Wave Lopros (flag 1253), Alluvion 9061 (1254), the Emperor (1255, with the Throne Room Key in logic), Byblos (1256, the bookshelf shown) and Dante (1257). Four start from a door's transition entry (`mTransitionDataList[n].eventList2`), the mod's new kind `data`. Out, as they cannot be reached at story 8000: Water Dragon and Ribosome (the attacked Old Town, 3090, `NO_ROUTE_MAPS`), Malboro (Fina's Psyche, entered only from the story's battlefield 10044) and Slagworm (map 3170 has no door in). Umbra's door is off at 8000 and leads to event map 5181. Round 134, part two: a map can hold several bosses (each with its own fight row, an Arcane Library shelf's, and win row, another pot's). Guardian (flag 1258) and Lasswell (1259, his own pawn) are built. Epimetheus is left out (his zone, 47, was moved for Adrastea), and so is Alluvion 9047 (her fight plays on arrival in Lake Ryusei, a town).

**Boss pawns (round 134, the user's question).** A boss the player sees on the map is an NPC pawn the level places (`BP_MapUnit_NPC_C`, a map unit id from `DT_MapUnitAsset`). Only six story bosses have one: Belmodar (10003), Mom Bomb (10037), Tellus in the Tower of Mysidia (160), Water Dragon (10046), Guardian (10022) and Lasswell (20). The other story bosses have a field sprite in `DT_MapUnitAsset` (all eight Veritas, Elfdrit 380, the Emperor 330, Slagworm 10043, Malboro 10059, Dante 10079) but no pawn: the story's sequence brings it. A spawned NPC pawn destroys itself or crashes the game (idea 16), and `BP_MapUnit_SymbolEncount`, a field monster, is a `BP_MapUnit` as well. Next: whether a pawn the level has, hidden at story 8000, can take a boss's sprite. The pawn has `CPP_Unit.ChangeAnimationAsset(index)` and keeps `m_MapUnitId`; `ffrap_bosspawn` writes the id and calls it (round 134, part three). **Round 134, part four: it works** when the asset really changes (to 1, then 0): a townsperson became Elfdrit, and The Hunger. Writing the sprite project into the component does not. Seven boss maps have no hidden pawn to borrow (Siren, Lux, Elfdrit, Ignis, the Forest Path's Tellus, Alluvion, Dante); part five's spawned pawn crashed the game in `FinishSpawningActor` (both NPC classes). Part six tries a `BP_MapGimmick_DotObject`, a gimmick that draws a sprite from `DT_MapGimmickAsset`, a table with the same row struct as the map units', so a boss's unit row can be copied into it. **Part eight: it works** (Elfdrit and The Hunger stood on the map, though the player walked through them). Part nine: it can be solid, but a spawned gimmick gets no interaction. **Part ten (the user: walk into the boss):** every story boss without its own pawn has its sprite (`sprite` in `G.STORY_BOSSES`, from `DT_MapUnitAsset` or `DT_BtlUnitAsset`) on its zone or door, spawned when the player is near and removed once it is won. No collision. The gimmick draws only what is already in memory (parts eleven to fourteen): it waits until the field has been up 2 s, a battle row's material is loaded first, and a row whose colour texture is in another monster's folder (Wave Lopros 10049, Dante 10079) loads that texture first. Without these it was a white square. The sprite hides while the field is away, as the fight is drawn in the field's level (part fifteen).

### Tier 3 with no map actor

Leviathan (9021, level 23, battle event 3170, win sets flag 40), Ignis (9023, 27), Evan (9028, 30, Lid alone), Lazarov (9029, 30, battle event 4400) and the second Aether (9045, 46). Story scenes run them, so each needs a host: a door or zone on the map where its scene plays.

**Round 135 survey (off-line):** no talk row and no map actor reaches these fights. Each scene starts from a map's `startupEventList` (`DT_MapData`): a row that runs as the player arrives on the map at one story value. At 8000 none of them runs.

| Group | Boss | Scene starts on arrival at | Story | Host to use |
|---|---|---|---|---|
| 9021 | Leviathan | 2081, Lake Dorr (same map as 2080), `C03_317_01` | 3100 | Lake Dorr has one door (to the world map, uid 0) and no zone. A startup row would force the fight on every arrival in a town: a host needs a spot of its own. |
| 9023 | Ignis | 3130 and 3131, the Weapons Factory (Zoldaad), `C04_418_01`, then `_02` on 3130 | 4130 | Six doors and the zone `C04_421_01` (uid 28, story 4140) on 3130. The zone is the likely host. |
| 9028 | Evan | 5100, an event copy of Zoldaad Castle (same map 2110), `C04_435_01` | 4220 | Event map only: a host in Zoldaad Castle (map 2110) is needed. |
| 9029 | Lazarov | 5050, an event map in Zoldaad, `C04_440_01` (after the chain from Evan's win) | 4240 | Event map only: as Evan. |
| 9045 | Aether | 20002 (the airship's deck) and 5193, `C07_701_01` | 7000 | The deck has one door (to the cabin). A host on the airship, such as an NPC, is needed. |

So only Ignis has a ready host on his own map. The others need a host chosen with the user (a door or NPC in Lake Dorr, Zoldaad Castle and the airship). They wait until round 134's door and fought-flag changes pass in game.

**Hosts chosen (the user, 2026-12-07):**
- Leviathan: a sprite in Lake Dorr's lake, near the shore. Lake Dorr (2080, 2081) has no zone, so the walk-in needs a trigger of the mod's own (a distance check, or a spawned volume): a probe.
- Evan: the top of the Mobliz Shipyard, the empty map past the last lift (Adrastea's lift).
- Lazarov: the Zoldaad Castle balcony (3160), behind the Throne Room Key (item 20021). The castle's door uid 5 leads to Evan's event map 5100 today.
- Ignis 9023 (level 27, the Weapons Factory, 3130) and the second Aether (9045, level 46, the airship's deck at story 7000) are repeat fights of bosses already in the pool (9046 and 9017). Optional: Ignis has a host ready, Aether has none.
- **The user (2026-12-07): Ignis 9023 in, as the Weapons Factory needs a boss; Aether 9045 stays out.**
- **Built in round 153:** Lazarov (9029, flag 1263) on zone uid 7 of the castle's event level (`C04_430_01`, at 28683, 1995, 423), with fight row `C05_Library_EncountA` and win row `Gim_EV_Majipot_Delete_03`, behind the Throne Room Key; Leviathan (9021, flag 1262) on Lake Dorr's interact point uid 1 (at -43266, 1037), whose first row was a line of Rain's. Both carry `host`, so `ffrap_bossat` moves the zone to the player for the test round, which says where the balcony and the shore are. Evan waits for `ffrap_hosts` on the shipyard's top (3062), which is not in the dump.
- **Round 154 (the user):** Evan is the fight on the Zoldaad balcony, and Lazarov's comes right after it. The balcony is its own map, 5100, whose `startupEventList` runs Evan's fight (`C04_435_01`, group 9028) at story 4220. **Built:** kind `startup`: the balcony's arrival event starts Evan (9028, flag 1264, fight row `C05_Library_EncountA`), and Lazarov (9029, flag 1263) once Evan is won (`C05_Library_EncountB`, which is Evan's win row too, so the fights run back to back). Both are written from the castle (3160) too. The castle's zone uid 7 is the game's again. Leviathan's fight was black: Lake Dorr's level streams none of its stage (15), so the mod sets the stage to load on demand on his map (`G.BossStages`). Ignis is now 9025, his second fight (the user), as 9023 ends by script after two rounds.

**Built in round 152 (mod 0.64.4, world 0.33.4): Ignis 9023, "Weapons Factory: Ignis"** (tier B, level 27, flag 1261, which no game row sets). The host is zone uid 28 (`CPP_MapGimmick_EventTrigger`, at 6442, 13709, 32), in the corridor before the east door; its own row, `C04_421_01` (story 4140), starts his second fight in the story (9024). Kind `list`, with Mt. Reizan's Ignis sprite (413). His group (unit 2010) has no lose event: the fight is meant to be won. The story's fight row `C04_418_02` adds no guest and no fixed party, and sets flag 40, which the shared fight row leaves off. His script (4190) only plays `C04_419_01`'s lines at the start, and the mod runs the fight without it.

**Round 155 (the user):** quest bosses (`include_quest_bosses`, Gilgamesh and character-quest bosses) were axed. All story bosses, cave masters, optional bosses, and espers (including Bahamut) are always included in the multiworld, with `priority_espers` (default on) under Locations and `shuffle_summons` (default on) under Items. `G.ArmsPopupKey` matches `{Item1}` in `12Arms_1stAwake` inside the victory sequence.

**Round 156 (the user):** `SEQ_CommonEncount` did not launch battle 9028 during map startup on `5100`, and chest testing group `9028` showed Evan is immune to damage outside his scripted duel. Evan (9028) is left out. Lazarov (9029) stands alone on the castle balcony (`5100`, `kind = "spot"` at `1384, 0, 102`, battle sprite `415`) and starts via `CPP_BFL_TalkEvent:PlayEvent("SubEv_C02_SymbolEnemy_Encount", 0)` when the player walks within `250` units. 72 bosses total (32 story).

**Round 157:** the boss sprites and Lazarov's spot run on main.lua's fast tick (0.1 s), from 0.5 s after the field is up, once the boss sync has written the map's rows. `SetActorHiddenInGame` did not hide a sprite behind its battle (Lazarov, Wave Lopros), so the sprites are destroyed while the field is away and spawned again on return.

**Round 216 (a tester, v1.1.4 world with a mod build that is not v1.1.4's):** Lazarov was not on the balcony, and the tracker had him beaten with no fight. The two go together: the tracker lights a boss only from a sent check, the mod sends his only when flag 1263 is on, and his sprite and spot are left out once it is on. The game's data holds nothing that sets or tests flag 1263. The mod writes it only through the shared win row, and only while the sync runs on map 5100. The log sent starts after the flag was set, so it did not show the cause. Round 217 found it. Each `check boss:` line now says where the player was, when and where the last battle was won, and which map's boss the shared rows were last written for. No live object holds the last battle's group (every class in the usmap was searched), so the line cannot name it.

**Round 217 (the user's save had no Lazarov either): the game's achievements turned our win flags on.** Flags in this file's older notes from 1250 to 1264 are 700 higher now (1263 is 1963).
- The user's `ap_out.txt` has `boss:9029` (Lazarov) right after the Arena's first rank and `boss:9037` (Archwitch Fina) right after the second, with the player in the Colosseum (2016) all along. `boss:9904` (Guardian) came right after the final battle was won.
- The rows that give the rank rewards, `Arena_RankClear_01` and `_02`, unlock `Achievement0013` and `Achievement0014`. The ending's looks to be `Achievement0008` (by its name, "Aspiration's End"). So the game's own code turns on flag 1250 + N when achievement N unlocks. `EAchievementId` goes from 0 to 39, so 1250 to 1289 are the game's. No table, map or Blueprint in the dump has these flags. The three matches are the evidence, as the code itself was not read.
- Fourteen story bosses had flags in that block. Lazarov, Archwitch Fina and Guardian were hit in play. Ignis in the Weapons Factory (1261, "Kweh!", `Tutorial_Chocobo`) and Leviathan (1262, "Airship Enterprise", `Tutorial_AirShip`) could have been.
- **Built:** they have flags 1950 to 1964 now, far from every flag the game's data uses (the last is 1527). A save from before moves its wins once (`G.MoveBossFlags`; flag 1965 marks it): Ignis on Mt. Reizan, Tellus in the Forest Path, Adrastea, Wave Lopros, Alluvion, the Emperor, Byblos, Dante and Behemoth stay beaten. Guardian, Ignis in the Weapons Factory, Leviathan, Lazarov and Archwitch Fina come back even if they were beaten, as their old flags cannot be trusted. Their checks are not sent twice.

**Round 219 (the user, idea 76): Umbra's second fight, 9049, in the Wandering Lands (3272).** 34 story bosses.
- Maps 3272 and 10042 (the Battlefield) share their ground: the save point is at (16688, -825, 203) on both. So he is a `spot` boss where Archwitch Fina stands, and no coordinates were needed.
- His flag is 1966. The save holds 2048 flags, so there is room above it.
- His script (battle event 7180) only plays lines at the start of the fight. The mod clears it, as it does for the other story bosses. The fight has no guest, no fixed party and no lose event.
- A seed made before v1.1.6 does not hold him. The client writes `cfg umbra` from the server's location list, and without it he does not stand there (`G.SetUmbra`).
- His checks, and the rest of the Wandering Lands, also ask for Tellus in the Forest Path, 9048 (the user, 2026-12-23).

**Round 135 survey: fights seen by a flag or a counter.** These need no trigger rewrite, as their own chains run at story 8000. Like the Arena (built in round 135), each can be a boss location checked by what its win writes, with logic for its chain's places:
- The espers: Ramuh (flag 92), Titan (96), Ifrit (94), Shiva (95), Bahamut (98), and Odin's Shadow by counter 17 at 30 (his win sets no flag). Their first steps are the rumour NPCs in the table below.
- Gilgamesh: counter 54 at 10 (9139, Siren's Tower's trap chest, map 3030), at 40 (9140, an NPC on the deck; gives the Genji Gloves) and at 80 (9141, an NPC on the world map; gives the Genji Armor).
- The character-quest bosses, by the counter values their wins write (section "Tier 2: character-quest fights").

`G.BOSSES` checked flags only; Odin, Gilgamesh and the quest bosses need a counter check (`progress` and `value`) added beside it. Round 136 added it, for Odin's Shadow.

Still left out: Umbra 9001 (a scripted loss), Ignis 9024 and 9025 (a scripted loss and the fight after it), Lasswell 9042 (round 137: his pawn could not be reached), the final fights 9053 to 9056, and the opening battlefield's fights 9057 to 9059.

### Tier 2: espers

Each esper's chain runs on its own counter. Every first step holds at story 8000, but see Bahamut.

| Group | Esper | Level, tier | Chain | Fight | Win |
|---|---|---|---|---|---|
| 9908 | Ramuh | 20, A | counter 12: a rumour NPC in Dilmagia (2060) | zone on Mt. Thunderclap (3050) | flag 92 |
| 9909 | Titan | 30, B | counter 13: a rumour NPC in Grandport Harbor (2030), then the world map | a breakable rock on the world map; **needs the Gaia Hammer (10499)** | flag 96 |
| 9910 | Ifrit | 33, B | counter 18: Zoldaad (2110), then the world map | a world map door | flag 94 |
| 9911 | Shiva | 35, B | counter 20: the Village of Sunioo (2140), then the world map | a world map zone | flag 95 |
| 9913 | Odin's Shadow | 45, C | counter 17: Bladerain Stele (10060), then the world map; the Iron Splitter quest | an interact point on the world map | counter 17 to 30 |
| 9914 | Bahamut | 50, D | counter 46: its first step (`Summon700_Bahamut_01`) is the airship cabin's `startupEventList` row, once flags 91 to 97 are on, at story 7000 or more (round 153) | an NPC on the airship (20001), also needing counter 4 not at 30 | flag 98 |

- **The Gaia Hammer comes only from the Arena's rank 2 first clear** (`Arena_RankRewardGet2_First`). It is in no chest, shiny or shop. So Titan needs the Arena, or the hammer as a key item.
- An esper's win row also adds its summon to both Finas (`AbilitySettings`). That stays as in the game, unless the espers are items.
- **Round 143 (the user): Siren comes from her fight**, not the start, with the bosses on; with `shuffle_summons` on (formerly tied to `include_espers`), every esper summon is an item, and the rows that gave a summon (five fights' win rows, Bahamut's `Summon700_Bahamut_04`, Carbuncle's `Summon660_Carbuncle_05`, Nichol's Duty's `ChrEv_0050_006_01`) add the summon command in place of it. Carbuncle's quest is a location, "Ruby Cave: Carbuncle" (flag 91). Ability ids: Siren 430980, Ifrit 430990, Shiva 431000, Ramuh 431010, Carbuncle 431020, Odin 431030, Titan 431040, Bahamut 431050, Leviathan 431060. Only Siren's row adds the summon command (6) as a command.
- **Built in round 136, always on from round 155:** Ramuh, Titan, Ifrit, Shiva, Odin's Shadow, and Bahamut (round 153) are boss locations, each with a Crystal Fragment. The mod checks the first five by their win flags and Odin's Shadow by counter 17 at 30 (`progress` and `value` in `G.BOSSES`). Each chain's first step and fight are on one continent, and the chains run from counter 0, so each needs only its continent and its fight's rule (from the dump's weaknesses: Ramuh earth, Titan wind, Ifrit water, Shiva fire, Odin lightning, Bahamut group heal and revive). The fights keep their own levels.
- **Titan's rock asks for exactly one hammer** (`{item:10499}==1`). The Gaia Hammer is always a key item in the pool, and the Arena's rank 2 row gives the stand-in in its place (`G.GAIA_HAMMER`), so the player cannot hold two. Whether the game counts an equipped hammer is not known: keep it in the bag.

### Tier 2: Ultima Weapon

- **Ultima Weapon** (9921, level 70): its chain starts on the airship and needs **story 8040 or more**. The open start is at 8000, so it never starts. To look at.
- Gilgamesh's three fights and the character-quest fights (Adamandelion, Typhon, Sahagin, Phantom Train True Form, Blood Dragon, Ashasaur) stay quest steps and are not separate boss locations (axed by the user in round 154/155).

### Chamber of Arms (Twelve Arms)

- Each of the 12 pedestals in map 3290 has two fights. The first awakening (level 50) needs the pedestal's base weapon in the bag and its flag (901 to 912) off. Its win gives the awakened weapon and sets the flag.
- **The second awakening (level 75) also needs the weapon's owner at level 70** (`{unitLevel:N}<70` turns it away). That is far past a seed's usual level, so leave it out.
- A first awakening's win also sets flags 1237 and 944, and its pedestal is shown while the final weapon (`{item:10N97}`) is not held.
- **Round 136:** with `include_merchant_ships` on as well, Elnath (Tome, 905) and Shaula (Cloak, 911) are locations too, as ships 3 and 2 sell their weapons. Their rules: lightning and wind.
- **Built in round 135:** `include_chamber_of_arms` (off by default) makes the first awakenings boss locations, each with a Crystal Fragment, checked by its flag. Only the seven whose base weapon a location holds: Aldhafera (Katana, 902), Tegmine (Hammer, 904), Alhena (Firearm, 906), Sheratan (Rod, 907), Nunki (Whip, 908), Vindemiatrix (Garment, 910) and Brachium (Accessory, 912). The Hammer and the Garment are radar treasures, so their two need `include_radar_treasures`. Each fight needs its base weapon, which is a progression item while the option is on, and its rule is tier D at level 50 with the weakness from the dump. The other five (Alpherg, Dabih, Elnath, Sadalsuud, Shaula) wait: their weapons come from an enemy, Chloe's event or a merchant ship, none a location. The mod sends a fight's check only with the seed's `cfg arms`, and leaves the fights' scaling as it was. The win still gives the awakened weapon.
- **Round 218 (PR #4, SoriiOnABudget):** Chloe's weapon event is a side quest location ("Quest: Chloe's Weapon", `quest:100`), so the Ancient Bow is in the pool, and with `include_side_quests` on Dabih (Bow, 903) is a location too, with its fragment. He is weak to ice and light in both his forms (`DT_UnitParameter`, 601 and 602), so his rule is tier D at level 50 with one of them. Seeds made before v1.1.5 do not have Chloe's check. The client writes `cfg chloe 1` only when the server lists it. Without it Chloe gives the Ancient Bow and Dabih's win the Artemis Bow (10399), as in the base game.
- Each pedestal also has one to six more groups with no start of their own. They are likely the fight's later waves.

Where the base weapons come from:

| Weapon | Source |
|---|---|
| Ancient Katana (10298), Firearm (10798), Rod (10898), Whip (10697), Accessory (12098) | chests: Crystal Tower, Oblivion Palace (two, behind Tablet Shards), Pharm, a Zoldaad dungeon |
| Ancient Hammer (10497), Garment (11098) | radar treasures 6 and 2 |
| Ancient Bow (10398) | Chloe's weapon event (`SubEv_C01_Chloe_Weapon_02`, after Secrets Unearthed); a location with `include_side_quests` (round 218) |
| Ancient Cloak (11598), Tome (10598) | the merchant ships, 40,000 and 45,000 gil; locations with `include_merchant_ships` (round 136) |
| Ancient Greatsword (10198), Cuirass (11398) | the Arena's Fledgling Battle 3 and Brawler Battle 5 first-time rewards; locations with `arena_ranks` (round 137) |

### Arena

- 20 fights in four ranks (groups 9700 to 9720, but not 9710). They are started by the Colosseum NPC (2016), and their win rows are empty, so one fight's win cannot be seen.
- A rank's first clear can be seen: flags 116 to 119, with the rank's Proof of Victory. So the Arena is four locations, one per rank.
- Levels by rank: 27 to 37, 40 to 48, 55 to 70, and 75 to 99 (Shinryu 95, Omega 99). Rank 2's first clear also gives the Gaia Hammer.
- Rank 4's fights open only after its orders are heard once (`Arena_RankOrders_04_1st` sets flag 161), and need rank 3 cleared (118). Ranks 2 and 3 need the rank before (116, 117).
- **Built in round 135:** `arena_ranks` (0 to 4, off by default) makes ranks 1 to N boss locations, each with its Crystal Fragment, checked by flags 116 to 119. In `data/bosses.tsv` each rank is kind `arena`, keyed by its last fight (9704, 9709, 9715, 9720). Tiers B, C, D and D at levels 37, 48, 70 and 99, and a rank's rule includes the ranks before it. The broad rules for ranks 2 to 4 (magic of some element and a cure for ailments; rank 4 also a group heal and a revive) are not from the dump yet. The mod sends a rank's check only when the seed's `cfg arena` reaches it, and leaves its fights' scaling as before (rank 1 as field enemies, ranks 2 to 4 as bosses). The first clear's own rewards stay: the Proof of Victory, gil and, at rank 2, the Gaia Hammer. `final_boss_fragments` is lowered to the fragments the seed has.

### Decided with the user (2026-11-30)

- Lasswell's duel is left out; non-duel story fights go through the shared fight row with the whole party.
- Every new boss gives a Crystal Fragment as well as its shuffled item, Twelve Arms and the Arena included when their options are on.
- The Gaia Hammer is a key item in the pool, so Titan needs only the hammer.

### Not bosses

The 12 magic pots (9122 to 9133, flags 914 to 925, levels 15 to 55) are event fights too. They are item puzzles; they could be locations later.

## 5. Order of work

1. **Tier 1 as checks.** Built in world 0.17.0 and mod 0.48.0 (section 4). Round 60 tests it.
2. **A probe for tier 3.** `ffrap_bossfight trigger`: rewrite the dead trigger on the current map, with a log line before each write. Try it on Belmodar (Earth Shrine, map 3000).
3. **Tier 3, a few at a time,** the plain fights first: Belmodar, Siren, Mom Bomb, Aether, Wave Lopros, Slagworm, Byblos, Lux, Elfdrit, Gelidus, Behemoth.
4. **Tier 2,** once the side-quest logic on the user's list is worked out. Espers first.
5. **v0.34.0, Stage B:** the order from round 133's survey (section 4b) is in [roadmap.md](roadmap.md).

## 6. Sources outside the game data

Used to check names, levels and places. The game data wins where they differ.
- [allthings.how, bosses list](https://allthings.how/final-fantasy-resonance-bosses-list/): hand-written, 95 bosses with level, HP and weakness. Few locations.
- [KeenGamer, the 15 cave masters](https://www.keengamer.com/articles/guides/final-fantasy-resonance-all-15-cave-master-locations-weaknesses-and-rewards/): where each cave is, and that each can be fought once, at any time after the story. It puts Marauder's cave in Grandshelt's desert. `maps.tsv` has it under Lanzelt.
- [MeowDB, bosses](https://meowdb.com/db/final-fantasy-resonance/bosses): made from the game's files. Chapter tags and HP, no locations or triggers.

## Round 137: Behemoth and Lasswell

- **Behemoth (9051, flag 1260)** is a boss location again. His walkway (transition uid 11, map 3280) runs `C08_807_01` at story 8020, which Dante's step wrote in the story. With Dante a location (round 134) nothing writes it, and in leg 2 the walkway let the player through with no fight. The walkway is kind `data` with Lasswell's old fight and win rows; it has one entry, so after the win that entry is a plain walkway again. Tier B at 39 (round 73), weak to wind or light. **Round 162:** tier C at 49 (four continents, four in the party, a group heal or a revive). As tier B he was in logic with two continents, and a tester at level 47 could not beat him.
- **Round 141: Behemoth needs his battle script.** Every boss row sets `battleEventId` to -1 so no story scene runs in the fight. Behemoth's script (8080, `C08_808_*`) plays the Sworn Six's support hits, whose breaks let the party hurt him; without it every hit did 1 damage. His group keeps it (`battleEvent` in `G.STORY_BOSSES`). Its rows write no flag, story or map.
- **Round 142: the support hits come from a guest.** With the script back the lines came, but Alluvion and Lux never attacked. The script only plays C08_808_01; the support is guest unit 1014 (Alluvion), whom the story's fight row C08_807_01 puts in the party (`GuestUnitSettings` Type 1, Set) and its win row C08_811_01 takes out (Type 2, Reset). The mod's fight row sets the guest and its win row resets it (`guest` in `G.STORY_BOSSES`).
- **Round 139: Behemoth was not found.** His row is in the walkway actor's own `m_EventList2` (uid 11), not in a `mTransitionDataList` entry, so kind `data` saw nothing: no sprite and no fight. He is kind `list` on `BP_MapTransitionTrigger_C`'s `m_EventList2` now. Check the dump's actor JSON before picking a kind.
- **Lasswell's duel (9042)** is out: his pawn showed, but the scene moved on before the player reached it (the user).

## Round 137: the Arena's battles and the Chamber of Arms' weapons

- **The Arena's battles** (the user): with `arena_ranks` N, each battle of ranks 1 to N is a location holding its first-time reward (`data/arena_battles.tsv`), checked by its `Status` 3 in the save's `colosseumProgress.RankBattle`. The rank locations stay, with their fragments. Fledgling Battle 5's first-time reward is the Gaia Hammer, which leg 2 met as a second hammer: with the espers on it always gives the stand-in.
- **The Chamber of Arms** (the user): the awakened weapons are in the pool, and each awakening's win gives the stand-in. Alpherg (Greatsword) and Sadalsuud (Cuirass) are locations too, as the Arena holds their base weapons (ranks 1 and 2). Dabih (Bow) waited for Chloe's event, which round 218 made a location.


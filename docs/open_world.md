# Open world: design draft

How an open world seed could work. The story is skipped, the world is open, and Archipelago items decide where you can go.

**Why now (round 30, 2026-11-06).** Players on the Archipelago Discord ask mostly for open world, and few want a story mode. Open world comes first, and story mode may never come. Open world also avoids story events that undo our items, such as the story swapping the two Finas.

**Round 31 (2026-11-07): decided.**
- The start: story 7090, then the Crystal Tower (map 3280), where an event moves the story to 8000. Then the Crystal Tower is open and the airship is there. Discovered via FFRSLib developer options, replacing option A's 9000 (section 3).
- The airship is free from the start with no airship item.
- Continents are locked by landing: the airship cannot land on a continent until its unlock item arrives. The game already does this natively for Mysidia before story 5020 (section 4).

**How to use this document:** the same way as [logic.md](logic.md). Each section has what the game data shows, a *Suggestion*, and notes where the decision is yours. Facts come from the game data dump (`data/game/`, `dump/`) unless a round is named. The research scripts are short and can be run again; their results are summarised here.

Related: [logic.md](logic.md), [progression.md](progression.md), and [IDEAS.md](../IDEAS.md) ideas 3 (open world), 4 (vehicles), 16 (map blockers), 17 (airship landing limits) and 19 (a random starting party).

## 1. The idea

1. "New Game (Archipelago)" skips the whole story, not just the prologue. The save starts in the story's cleared state, with the airship.
2. Our own gates replace the story's: continent locks for the airship, blockers at choke points, and items the game already checks.
3. Enemy levels follow the party, so any continent can be first.
4. The locations are the things the cleared world still has: chests, shinies, side quests, optional bosses and NPC gifts.
5. The goal is something the cleared world can still do (section 7).

## 2. What the story counter does in the game data

The story counter is `Progress[0]`. Every story gate is a condition such as `{progress:0}>=5020`, in a table or on a map actor.

**Key values:**

| Value | What happens |
|---|---|
| 1000 to 1260 | Chapter 1. The prologue skip sets 1030 |
| 2000, 3000, ... 8000 | Each chapter starts at its thousand |
| 4250 | The airship appears on the world map (`DT_MapAirShip`, `spawnCondition`) |
| 5020 | World map exits open to Mysidia, Sunioo, the Nameless Ruins, the Tower of Mysidia, Jotunn Cave, Salome Cave and three Sanctums |
| 7090 | The world map exit to the Crystal Tower opens |
| 8050 | After the first Sol fight (battle group 9053), before the last floor (round 57). The goal up to world 0.13.0 |
| 9000 | The ending sets this (event `C08_822_05`, before the staff roll; seen in round 57). The staff roll then sets 8040 again (`StaffRoll_Fin`). Chapter 9 in `DT_ChapterData` is "Epilogue". This is the cleared state |
| over 10000 | Tested in 6 places only (airship deck variants). Probably unused |

**Story blockers mostly close for good.** Of the map blockers with a story condition, most test `<` or `==`: they stand only during one story scene. For example, 42 of the 47 `BP_MapGimmick_NoEntry_C` zones with a story condition are like that. At 9000 nearly all of them are gone. The few that open later (such as `{progress:0}>=4000` in the Earth Shrine) are open at 9000 too.

**The island list follows chapters.** `DT_MapReleaseConditionData` opens one island per chapter, from Grandshelt at 2000 to the Land of the Crystals at 9000. The Colosseum's rematch list uses the same values.

**Flags.** The main story's 633 talk events turn on 91 flags (80 stay on) and turn off 22. Side events turn on 109 more. Map gimmicks set others as you play (doors, switches). A cleared save holds all of the main story's flags.

**Item checks on maps are few.** Only the Throne Room Key door in Zoldaad Castle, the Cabin Key exit on the world map (locked without the key, round 106), and the Chamber of Arms weapons test `{item:N}` on a map. Most item checks are inside talk events.

## 3. The starting state

**Option A: the cleared state (9000).**
- *For:* the world is fully open, and our gates are the only gates. Story blockers are gone. The airship is there.
- *Against:* story events and story bosses do not happen any more, so they cannot be checks. Towns and NPCs are in their after-story state.
- *Needs:* a "skip to the end": the counter at 9000, the main story's flags (from the talk event tables, in story order), the party, and the airship placed (`DT_MapAirShip` has a `gameClearLocation` for exactly this).

**Option B: the airship state (5000).** The first four chapters' lands are open and the airship flies. But chapters 5 to 8 still run as story, and their lands open only through it. This is half story mode.

**Option C: an early state with the story's gates rewritten.** Keep the counter low and rewrite every story condition to an item check. There are hundreds of conditions, and story events would still fire when you walk into them, in a strange order. Too fragile.

**Decided (round 31):** story 7090, then the Crystal Tower, which sets 8000 through its own event (see the top of this document). The open questions for that state are the same as for option A: which towns, events and bosses are still there.

*Earlier suggestion:* option A. Round 31's `ffrap_story 9000` probe (on a save not linked to a seed) shows what the cleared world looks like with only the counter set. Next, we find which flags it needs. The best reference is a real cleared save: if you or a friend has one, an `ffrap_snapshot` of it gives every flag at once.

## 4. Gates: how items decide where you go

| Gate | How | State |
|---|---|---|
| The airship | Free from the start (decided, round 31). From world 0.21.0, `start_with_airship` (on by default until round 166, off since) decides: off starts on foot and makes "Airship" an item (below) | Item: flag 1431, the airship's spawn condition |
| Continents | No landing on a continent until its item arrives (idea 17), with the game's own no-landing boxes (below) | Round 32 probe: `ffrap_noland` |
| Ships and the Chocobo | The Chocobo is item 30002, and the game checks the item (round 5). The ferry is a talk menu at four ports (round 67, below) | Chocobo: given on every seed's open world save from mod 0.43.0. From world 0.20.0, `start_with_chocobo` (on by default) decides: off makes it an item, "Chocobo". Ferry: gated by the continent unlocks from mod 0.53.0 |
| Dungeons and choke points | Our own blockers (idea 16), which work everywhere (mod 0.11.3). Or the game's own exits, with their condition rewritten | Blockers: work. Rewriting a live exit's condition: not tried |
| Key items the game checks | The Throne Room Key door; the Cabin Key exit; the radar parts for world-map treasures | Already in the pool (world 0.3.0) |

**No-landing boxes (found in the game data, round 32):**
- The world map has 111 `BP_MapNonLandingArea_C` actors. Each one is a box (a `CPP_MapAirShipCanNeverLandingBox` component, with a position, a half-size and a yaw) and an `m_Condition` string. While the condition holds, or when it is empty, the airship cannot land in the box.
- Most of the 111 boxes are small (under 700 units across) and have no condition, keeping the airship off town entrances.
- Twelve boxes have conditions. Seven are side-quest steps (`{progress:24}==10` and similar), and two test flag 95 (`!{flag:95}`, in Mysidia). Three are story locks: `{progress:0}<5020` over Mysidia, `{progress:0}<6000` on Gronoa's landing spot (which also runs an event), and `{progress:0}<7020` in Pharm.
- The game locks an entire continent this way: before story 5020, one box of half-size 2400 x 6000 x 700 at (-18053, -8493) with condition `{progress:0}<5020` covers Mysidia.
- A continent lock can be implemented as one or more large boxes per continent with mod-controlled conditions.
- In round 32 testing, a box spawned at airship height (z 1500) lifted the airship over it and broke the camera while still permitting landing. Because the box collision counts as ground, boxes must sit on the terrain like native game boxes (e.g. Mysidia center height 393). The Blueprint has no script; the C++ class `CPP_MapNonLandingArea` reads the box and condition.
- Round 33 probes (mod 0.15.0): `lock mysidia` tests immediate condition evaluation on native boxes, `spawn` places new boxes at ground level, `here` lists boxes under the player, and `show` draws outlines.
- **Round 33 results:**
  - **A changed condition waits for a landing.** `lock mysidia` and `unlock mysidia` worked only after the airship landed and took off again. A spawned box blocked landing at once, but a new condition on it also waited for a landing. So the game reads a box's condition when the box starts, and again when the airship lands or takes off. For continent locks this matters only when an unlock item arrives in flight: the player would have to land somewhere first. Round 34 probes `refresh` (setting the box's collision ourselves) and looks for a function that re-reads the conditions.
  - **The Pharm story box is one landing spot, not the continent.** Half-size 473 x 304 at (-5930, -17400). Locking it cannot lock Pharm. Pharm (and Gronoa, whose story box is also on its landing spot) will need our own big boxes, like Mysidia's.
  - **A spawned box hides the airship's shadow.** It sits at the Mysidia box's height (393, 700 up and down), so its top can be above the ground where it was spawned. Round 34 compares its collision with the game's own boxes (`here` now logs it).
  - `show` draws the box outlines. Useful for placing continent boxes.

**Continent locks (mod 0.22.0):** `G.CONTINENTS` in `game.lua` is 21 rectangles for ten continents, drawn over the landscape tiles, landing points and exits. A test keeps every landing point and exit in one continent at most. Only the Crystal Tower's exit is in none, and the air start is over open sea. A lock is one event flag in the save, 1420 to 1429, on means open, so an Archipelago item can open a continent with the `flag` item kind. The boxes go with each map change, so a check every second puts them back on the world map. Round 41: over land the shadow is red everywhere and no landing worked, on every continent tried, and walking and battles are normal inside a lock. Boarding after a map change crashed the game until mod 0.23.0. Round 42: a save loaded in the air could land before the boxes arrived, so mod 0.24.0 places them from the `LoadMap` post hook, before the first frame. Round 77: a pre-release player landed on the land at the north end of the Grandshelt/Lanzelt stone bridge without Grandshelt's unlock. Grandshelt's own landscape (`Wld_01Gra_landscape_BG`, tiles of 1295 units) reaches south to y 16367 at x 12782 to 15373, but the line was y 17500 there, so it sat in Lanzelt's box. World Map Shiny 127 is on it. Mod 0.60.0 moves the line to y 16700 for x 12700 to 15400 (24 rectangles). A second piece of Grandshelt's landscape, x 6305 to 8400 at y 20200 to 21548, is in no box; whether it is land or sea is not known.

World 0.4.0 puts the locks in real seeds: `starting_continent`, and one Unlock item per other continent. Ardra has no locations, so it has no item and stays locked.

Round 56: the airship's shadow list gains 14 null entries each time the player lands and boards again (`126 -> 210, 84 null` over six landings). `ShadowIgnoreAdd` skips them, and no crash or slowdown was seen, but the list keeps growing in a long session. Worth a look: whether the game copies the old list on boarding, and whether the nulls can be dropped.

Still to decide: whether the Crystal Tower needs a lock (it is open in game, and logic treats it as the last area), whether fast travel (flag 34) stays off, and how to block the ships, caves and walking routes between continents, which can still cross a lock. Round 44: Grandshelt and Lanzelt are joined on foot, so a player walked across. The user suggests a gate, or removing the bridges. Not urgent. Round 48, a rough off-line pass over `transitions.tsv`: the maps that are not the world map join all nine continents into one network, so the routes need a real list before the logic can trust the locks.

**Routes between continents (round 67, off-line).** Every way to get from one continent to another without the airship:

- **Doors and caves: none.** `map_continents` in `tools/gen_apworld_data.py` follows every map exit from the world map. Each map behind the world map is entered from one continent only. The one exception is map 31002, which is not in `maps.tsv`. It is entered from a Grandshelt dungeon (3020), a Grandshelt town (2012) and a Mysidia dungeon (3190), by `auto` exits. It looks like a shared scene map, not a route. Not checked in game. (Round 48's "one network" counted the exits back out to the world map, which are not routes.)
- **The ferry.** Four ports: Grandport Harbor (map 2030, Lanzelt), and points on the world map for Dirnado (point 3900), Olderion (1998) and Zoldaad (1999). The port's NPC or trigger runs a menu row chosen by the story: from story 3210, `Gim_EV_ShipMovement_01_03_Choice` (Grandport), `02_03` (Dirnado), `03_02` (Olderion) and `04_01` (Zoldaad), each with the other three ports and "no". A choice runs `Gim_EV_ShipMovement_0N_Cushion` for port N. The menu sets flag 84 to 87 for where you are, and the cushion sets 80 to 83 for where you go. The cushion chains to the departure scene (`0N_Direction`) by the "from" flag, and that chains to the arrival (`0N_Transition`) by the "to" flag. The arrival clears flags 80 to 88. "No" runs `Gim_EV_ShipMovement_Cancel` (`Cancel_Gra` at Grandport), which clears 84 to 87.
- **Walking on the world map.** Not in the game data in a form we can read: the stone bridge is part of the landscape, not an actor. Round 67 found two, and the user knows of no others: Grandshelt to Lanzelt over the stone bridge, and Lanzelt to Kolobos over the rope bridge. Both are in the mod (`G.CROSSINGS`) from 0.53.1. The continent boxes touch at Grandshelt/Lanzelt (y 17500) and Lanzelt/Kolobos (x 7000 to 8400). The game's own story blockers on the world map (`gimmicks.tsv`) may mark other places it once closed: `BP_MapGimmick_BlockingBase_Wld01Gra_01_C` uid 129 at (14710, 19360), `{progress:0}<5000`, and the blocking bases uid 2 and 17 at (16377, 5288) in Dirnado, switched by flag 203.
- **The Chocobo** rides where the player walks, so walking blockers hold it too (round 67). It also crosses the Antlion's sandpit in Lanzelt with no fight: trigger uid 131 at (10814, 13272), `C01_ArijigokuEncount[!{ride}&!{flag:113}]`. On foot, a win over the Antlion (flag 113) opens it. The Antlion is there at story 8000. What the sandpit cuts off on foot is not known yet. It matters only for the start without the airship, where logic would need the Chocobo or the Antlion for what lies past it. The win sets flag 113 only when story flag 10 is on (`bosses.md`).
- **Facing on foot.** The pawn's rotation reads 0 on foot, whichever way the player faces (round 67). From 0.53.1 the mod takes the way the player last walked from their position, about once a second.

**Gates on those routes (mod 0.53.0).** A route opens with the continent unlock items, the same items that let the airship land:
- **The ferry:** `G.FerrySync` points each menu choice at its trip when the port's continent is open, and at the menu's own cancel row when it is locked. So choosing a locked port ends the talk as "no" does. It runs with the landing locks, about once a second, and writes only what differs.
- **Walking crossings:** a crossing is a world-map blocker (`BP_MapGimmick_BlockingBase_Wld01Gra_01`, scaled) between two continents. It holds while either side is locked. `G.CrossingSync` places them after the world map settles, as the landing boxes are placed. Near a closed one, the feed says which unlock is needed. The places come from play: `ffrap_gate mark <a> <b> [scale] [dist]` puts one `dist` ahead of the player and saves it in `crossings.txt` in the mod folder. `ffrap_gate unmark` removes the nearest, and `ffrap_gate crossings` lists them. From 0.53.1 the two found in round 67 are in the mod, `crossings.txt` replaces them when present, and `move`, `turn` and `size` change the nearest one where it stands.

**The start without the airship (mod 0.54.0, world 0.21.0).**
- Round 68 probe: with `DT_MapAirShip`'s `spawnCondition` set to `{flag:1431}`, the airship was gone after a map change, and turning the flag on brought it back at the next one. The condition is a table value, not saved, so the mod writes it again about once a second while the seed asks for it, from the moment the client sends `cfg airship 0`.
- The new game arrives on foot at the airship landing point beside the starting continent's main town (`G.FOOT_STARTS`). The save's airship is parked at the same point with `IsAlreadySpawnAirship` on, so the game has a place for it when the flag turns on. Flag 31, which boarding writes, is left off.
- The "Airship" item turns on flag 1431 (kind `flag`). The mod parks the airship at the seed's start point, where it lands at the next map change. Round 69: one received in Grandport was parked at the town's own coordinates and landed in Olderion. Round 72: one received on foot inside Gronoa was parked where the player stood, where it could not take off. So from mod 0.57.1 it always waits at the start. `ffrap_airship home` parks it there by hand.
- Logic (`locations.py`): the starting continent needs its unlock only. Every other continent needs its unlock and the Airship, or a way on foot from a continent already reached: the two bridges and the ferry between the four ports, each opened by the far continent's unlock. Mysidia, Gronoa and Pharm have neither, and the Crystal Tower needs the Airship too.
- The Antlion's sandpit in Lanzelt, between Kol and Grandport (round 69). At story 8000 a win did not last: the win row sets flag 113 only when story flag 10 is on. From mod 0.54.1 every open world seed takes that branch (`G.AntlionPatch`), so one win clears the sandpit for good. Logic needs nothing for it: the fight is always there to win, scaled as a boss. The Antlion is also a boss location (world 0.21.1).

**Continent bounds (the first estimate, from landing points; superseded by `G.CONTINENTS`):**

| Continent | x | y |
|---|---|---|
| Grandshelt | 12000 to 18000 | 20000 to 22000 |
| Lanzelt | 10000 to 13000 | 9000 to 15000 |
| Kolobos | 3500 to 15000 | 10500 to 19000 |
| Dirnado | 13000 to 21000 | -3000 to 5000 |
| Olderion | -3000 to 5500 | -5000 to 5500 |
| Zoldaad | -11000 to -1700 | 7000 to 18500 |
| Mysidia | -19500 to -16000 | -11000 to -4000 |
| Gronoa | 9000 to 16000 | -15000 to -13000 |
| Pharm and the Crystal Tower | -11000 to -3500 | -19000 to -5500 |

These bounds are approximate. Kolobos and Lanzelt overlap, requiring multiple boxes or a shared boundary. Walking, the Chocobo, ships, and caves can also cross between continents, requiring blockers (idea 16) or rewritten transition conditions.

## 5. Enemy levels

**What the data shows:**
- Enemy stats are fixed per unit in `DT_UnitParameter` (level, HP, attack). No enemy uses a level curve (`LevelParamId -1` on all 367 enemies), so scaling an enemy requires rewriting its table row.
- Nearly every enemy belongs to one region. Only 9 of 261 units in the encounter tables appear in two regions, so regional scaling remains isolated.
- Levels by region (random encounters):

| Region | Levels | Region | Levels |
|---|---|---|---|
| Grandshelt | 1 to 6 | Zoldaad | 21 to 30 |
| Kolobos | 5 to 9 | Mysidia | 31 to 38 |
| Lanzelt | 6 to 16 | Gronoa | 30 to 42 |
| Dirnado | 11 to 18 | Pharm | 40 to 52 |
| Olderion | 18 to 26 | Crystal Tower | 44 to 54 |
| | | Dragon's Maw (optional) | 45 to 70 |

Bosses run from level 4 (Belmodar) to 99 (Omega).

- Stats follow level closely. A fit over 256 normal enemies, log(stat) against level:

| Stat | Growth per level | Per 10 levels | Fit (r²) |
|---|---|---|---|
| HP | 1.108 | x2.8 | 0.65 |
| Attack | 1.046 | x1.6 | 0.86 |
| Defence | 1.047 | x1.6 | 0.74 |
| Intelligence | 1.062 | x1.8 | 0.67 |
| Mind | 1.048 | x1.6 | 0.68 |
| Agility | 1.047 | x1.6 | 0.77 |
| Break gauge | 1.045 | x1.6 | 0.43 |
| EXP | 1.136 | x3.6 | 0.82 |
| Gil | 1.109 | x2.8 | 0.80 |

MP does not correlate with level (r² 0.09) and remains unchanged.

- The damage formula reads levels directly via `DT_UnitParameterCalc` (`sameLevelDamageCalcMagnification` and `deffenceIgnoreDamageCalcLevelRate`). Level fields must change in tandem with stats.
- Party level is queryable via `CPP_BFL_Unit:GetPlayableUnitLevel`.

**Scaling design.** A scaled enemy keeps base stats adjusted by growth rates: `stat * growth^(new level - own level)`. EXP and gil scale proportionally so leveling remains worthwhile.
- Clamp mode (`enemy_scaling: clamp`, `enemy_level_range: 5`): enemy levels pull into the party average ± 5. A level 40 Gronoa enemy meets a level 10 party at level 15. Grandshelt remains easy while later continents remain appropriately challenging.
- Range 0: all enemies match the party's level.
- Off: original shipped levels.
- Bosses: separate toggle to avoid trivializing or over-buffing boss encounters.
- Updates: rows rewrite on the field whenever the party's average level changes, never during battle.
- MRP is scaled too, from mod 0.31.0: `ap` in `DT_BattleGroup`, by the battle's enemies' average level (round 47).
- From mod 0.34.0 (round 49), an open world seed scales by itself: `follow`, 80% of the party's level plus or minus 2, HP and power at 75%, bosses too. The user chose 75% as a baseline. Low-level enemies need the nerf because many have strong attacks, and it may make mid and late game enemies too easy. It needs a longer game to judge.
- **Round 49 result:** 75% felt right early, but enemies were far too easy from about party level 20, and bosses were too easy all along. Part of it is the band: 80% of level 30 is 24, six levels down, and stats grow about x1.6 to x2.8 per 10 levels. Mod 0.37.0 ramps enemies from 75% power at 80% of the party's level (party level 5) to 100% power at 90% (party level 25), and gives bosses their own band: the party's level, 100% power. The user wants bosses to gate: the right elements or gear should matter. That needs more boss tuning later. World 0.7.0 had yaml options for this. They were removed in 0.8.0, because these belong in the game as sliders (IDEAS.md, idea 18). `ffrap_scale` in the same run still wins, for testing.
- **Round 56: three strengths, and the game's Expert on top.** Players on the Discord who play on Expert want a hard run too. The game's difficulty is `DT_GameDifficultyParam`: Expert gives enemies HP x1.6, break x1.6 and agility x1.4, and the party takes x1.4 damage and deals x0.8. These apply in battle, on top of the enemy rows our scaling writes, so the two stack. Our reward rates multiply each difficulty's own (Expert's MRP x1.5 stays). Mod 0.42.0 adds "AP: Scaling strength" to the Options rows. The level centre and power ramp from party level 5 to 25:

  | Strength | Enemy level | Enemy power | Boss level | Boss power |
  |---|---|---|---|---|
  | Casual | 75% to 85% | 65% to 85% | 95% | 85% |
  | Normal (round 49's curve) | 80% to 90% | 75% to 100% | 100% | 100% |
  | Expert | 90% to 100% | 90% to 115% | 105% | 115% |

  A first guess, to tune from play.
- **Round 63: one step harder, and bosses harder still.** The user found all of it too easy on Normal, and bosses melted (with Laevateinn on Sakura early, which an Archipelago seed can give). Each strength moved up one, and a harder one was added (mod 0.52.0). Bosses on Normal still melted, so on Normal and Expert their level and power ramp too, as the enemies' do: from 10 points over at party level 5 to 20 points over at 25 (mod 0.52.1). The ramp keeps a seed that starts with little gear playable. The names stay the game's, as the row copies its Difficulty buttons. An easier game is the game's Casual with our Casual.

  | Strength | Enemy level | Enemy power | Boss level | Boss power |
  |---|---|---|---|---|
  | Casual (round 56's Normal) | 80% to 90% | 75% to 100% | 100% | 100% |
  | Normal, the default (round 56's Expert for enemies) | 90% to 100% | 90% to 115% | 115% to 125% | 125% to 135% |
  | Expert | 100% to 110% | 105% to 130% | 120% to 130% | 140% to 150% |

- **Round 74: softer bosses on Normal (mod 0.59.0).** Round 72 had already brought Normal's bosses down to 110-115% level and 115-120% power. A Discord tester on Normal still met story bosses that killed a two-member party on turn one or two, and the user found the HP spongy. Normal's bosses are now 105-110% level and 105-110% power. Casual and Expert are unchanged. The table above is round 63's; the numbers in force are `SEED_SCALES` in `main.lua`.
- **Round 77: boss HP, Defence and small parties (mod 0.60.0).** From the pre-release.
  - **Boss HP had its own problem.** Bosses took HP from the enemy curve, which grows about 9% a level. Siren (level 11, 20,000 HP) at level 57 had 2,434,404 HP. The game's own bosses at level 50 have 130,000 to 250,000. Bosses now take HP from a curve fitted to the game's bosses up to level 60 (`G.BOSS_CURVE`, 102 rows), which gives Siren about 320,000.
  - **Defence grows less.** Physical skills fell behind magic. When Defence grows, it grows by the curve's factor to the power 0.75 (`G.DEFENCE_GROWTH`). Siren's Defence at 57 is x3.5 instead of x5.3. Scaling down is unchanged.
  - **Small parties.** Bosses lose 12% power (HP, Attack, Intelligence) for each empty slot of four in the party: 88% with three, 76% with two, 64% alone. The scaling follows the party's size as it follows its level. The log's scale line ends with `(n in the party)`.
- **Round 100: the high end comes down (mod 0.62.0).** On Normal the user found party level 40 a slog and 50 too hard, and at 60 lost to the final boss on Casual with the game on Casual. From level 40 to 60 a player's Attack grows x1.4, a curve enemy's x2.05 and its HP x6.9, so enemies at the party's level pull ahead with each level. Above party level 30, the bands now come from a level that grows 3/4 of a level for each party level (`slowFrom` and `slowRate` in `SEED_RAMP`): 40 counts as 37.5, 50 as 45, 60 as 52.5. The final boss (Chaotic Darkness, level 55) meets a level 60 party at 58 on Normal (was 66) and 53 on Casual (was 60).
- **Round 101: one step softer, HP cut more than Attack, and MRP kept (mod 0.62.0).** The user started a vanilla run and found its enemies much softer than Normal's. A Discord talk agreed: the fights are mostly there for MRP and abilities, so they should be quick, and the bosses are the real fights. The numbers before this round, as a ratio to the same enemy at the party's level and 100%:
  - Normal's enemies sat at the party's level with 115% power from party level 25. At levels 25 to 30 that is 1.15 HP and 1.15 Attack.
  - The clamp puts the enemies of every region ahead of the party at the top of the band, +3 on Normal. That is about half the map, with 1.5x HP at levels 20 to 30. This was the main cause of long hallway fights.
  - Normal's bosses peaked at 1.30 HP and 1.25 Attack at party levels 25 to 30, where the ramp has topped out and round 100's slowdown has not started.

  Each strength moved down one step. Enemies now have separate HP and Attack (Attack also sets Intelligence), and HP is cut more: fights end sooner, but a careless party still gets hurt. Expert is round 100's Normal with 10% less HP. Ramps run from party level 5 to 25, as before:

  | Strength | Enemy level | Enemy HP | Enemy Attack | Band over centre | Boss level | Boss power |
  |---|---|---|---|---|---|---|
  | Casual | 80% to 88% | 60% to 75% | 75% to 90% | +1 | 95% to 100% | 90% to 100% |
  | Normal | 85% to 92% | 70% to 85% | 85% to 100% | +1 | 100% to 103% | 100% to 105% |
  | Expert | 90% to 100% | 80% to 105% | 90% to 115% | +3 | 105% to 110% | 105% to 110% |

  On Normal at party levels 25 to 30, enemies are now about 0.69 HP and 0.92 Attack, and 0.77 HP at the band's top. Bosses are about 1.11 HP and 1.10 Attack. The final boss meets a level 60 party at 54.

  **MRP no longer falls with the band.** Battle MRP follows the enemies' level. A band under the party's level would have cut MRP per battle by 12% at party level 20 and 27% at 60, so the grind for visions would have got longer as the fights got shorter. The seed's scaling now pays MRP as if the band's centre were the party's level (counted with round 100's slowdown): `mrpLift` in the knobs, which `G.ScaleEnemies` adds to the band for the MRP sum only. A boss band at or over the party's level gets no lift. EXP and gil still follow the enemies' real level. The user chose not to add a boss MRP bonus: the MRP slider is the player's choice of how much to grind.
- **Round 158: harder early, less spongy late (mod 0.64.5, build 7f1a9d65).** The user plays low-level runs at EXP x1, because enemies get spongier as the party's level goes up. Testers on v0.33.4 found the scaling too easy. Under party level 20, Normal's enemies died too easily. Past 40, their power felt right, but everything took too long to kill. A curve enemy's HP grows about 9.8% a level at level 40, and a boss's about 5%. The party's damage grows about 1.7% a level.
  - Normal's enemies sit nearer the party: level 95% to 100%, HP 85% to 100%. Their Attack is unchanged (85% to 100%), but it comes up a little with the level. Expert goes up a step. Casual and Normal's bosses are unchanged. The Custom sliders' defaults follow Normal's new top (100/100/100/103/105/105).

    | Strength | Enemy level | Enemy HP | Enemy Attack | Band over centre | Boss level | Boss HP | Boss power |
    |---|---|---|---|---|---|---|---|
    | Casual | 80% to 88% | 60% to 75% | 75% to 90% | +1 | 95% to 100% | 90% to 100% | 90% to 100% |
    | Normal | 95% to 100% | 85% to 100% | 85% to 100% | +1 | 100% to 103% | 100% to 105% | 100% to 105% |
    | Expert | 100% to 103% | 95% to 115% | 95% to 115% | +3 | 107% to 112% | 110% to 115% | 108% to 112% |

  - Past counted level 30 (round 100's slowdown, so party level 30), HP tapers on every strength and on Custom: enemies lose 4.5% of their HP for each counted level, down to 20%, and bosses 1%, down to 50% (`taperFrom`, `hpTaper`, `bossHpTaper` and the floors in `SEED_RAMP`). Power is not tapered. The `scale:` line shows HP after the taper.
  - The time to kill, from the same estimate (normal enemies, against a party at level 30 on the new Normal):

    | Party level | 10 | 20 | 30 | 40 | 50 | 60 | 70 |
    |---|---|---|---|---|---|---|---|
    | Normal enemies before | 0.10 | 0.27 | 0.69 | 1.19 | 1.82 | 3.04 | 5.04 |
    | Normal enemies now | 0.14 | 0.40 | 1.00 | 1.34 | 1.61 | 2.10 | 2.48 |
    | Normal bosses before | 0.30 | 0.64 | 1.11 | 1.45 | 1.72 | 2.10 | 2.52 |
    | Normal bosses now | 0.30 | 0.64 | 1.11 | 1.34 | 1.48 | 1.68 | 1.86 |

  - The estimate leaves out gear, visions and abilities, which grow with the run too. The rates are guesses for the user to tune in play.
- **Round 159: each strength up one (mod 0.64.6).** A tester on v0.33.5 (Lostii, 2026-12-09) played Grandshelt's ruins at party level 3. On Normal, field enemies took one or two hits ("better than before, but not sure if it's enough"), and the first boss did nothing. Normal's damage on non-weak attacks made weaknesses pointless. On Expert it felt "just how it should feel for Normal". They found the game's own Expert bosses spongy late in a vanilla run, and think round 158's late HP taper should fix that. Casual is there for players who find it too hard. They also asked whether three strengths are too many (idea 64).
- **Round 163: a late power taper.** At party level 47 on Normal a tester took 1600 from a plain hit in the Crystal Tower, with 2000 HP. Power had no taper. Past counted level 30 enemy power now loses 1.5% a counted level (down to 50%) and boss power 1% (down to 60%). See scaling.md.
  - Casual is round 158's Normal, Normal is round 158's Expert, and Expert is a new step over it: level 103% to 106%, HP and power 105% to 125%, +3 band; bosses 110% to 115% level, 115% to 125% HP, 112% to 118% power. The Custom sliders' defaults follow Normal's tops (103/115/115/112/115/112), and Custom now takes Normal's +3 band when the enemy strength is Normal.

    | Strength | Enemy level | Enemy HP | Enemy Attack | Band over centre | Boss level | Boss HP | Boss power |
    |---|---|---|---|---|---|---|---|
    | Casual | 95% to 100% | 85% to 100% | 85% to 100% | +1 | 100% to 103% | 100% to 105% | 100% to 105% |
    | Normal | 100% to 103% | 95% to 115% | 95% to 115% | +3 | 107% to 112% | 110% to 115% | 108% to 112% |
    | Expert | 103% to 106% | 105% to 125% | 105% to 125% | +3 | 110% to 115% | 115% to 125% | 112% to 118% |
- **Round 223: less boss HP, and boss power on Sanctity (mod 1.1.7).** Two reports on v1.1.6:
  - The user found bosses spongy around party level 30 on Normal. Lux (9039) at party level 29 had about 100,000 HP and took 622 s. On Custom 103/75/75, Dragon (9076) took 241 s with 89,000 HP and Gelidus (9044) 274 s with 102,000, about 56% of Normal's. Normal's bosses now end at 103% level, 75% HP and 100% power (112/115/112 before). Casual ends at 100/65/90 and Expert at 110/95/110. The starts at party level 5 stay. Lux at party level 30 goes from 111,200 HP to 61,600.
  - A tester (Gamer1758) at about level 60 took 1500 from Lux's Banish and barely 300 from her other attacks. Banish is Light magic and uses Sanctity, which boss power never touched. It does now, through `Divine`. Her Sanctity was only about 12% high for her other stats, so most of that gap is likely the party's gear. With both changes it drops about 30% at that level.
- **Round 216: a level cap (the user, idea 75, mod 1.1.5).** **AP: Scaling level cap**, 25 to 99, is one cap for enemies and bosses, and can be changed at any time. Each kind stays as it was at the party level where it reached the cap, so the taper and MRP stop with the levels. The steps are in [scaling.md](scaling.md). One cap is enough: bosses sit a few levels over enemies and reach it a few party levels earlier.
- **Round 213: Normal's band back to +1, bands capped at low levels, a small-party cut for enemies (mod 1.1.4).** Three reports:
  - Lostii started at party level 1 in Mysidia. Every enemy off Grandshelt was pulled to level 4 by Normal's +3 band, about 2.2 times the HP and 1.7 times the Attack of a level 1 enemy. Gusion hit for about 110 and acted first.
  - The user, at party level 20 to 36 on a `mixed_skill_chaos` seed, found mid-game fights spongy. The +3 band puts every region ahead of the party at its top: at party level 25 that is 1.7 times a same-level enemy's HP. Round 101 had found the same and set it to +1; round 159 brought +3 back. Chaos also stripped most Vision passives (6 left across 9 Visions, against 28 unshuffled), so part of it was chaos.
  - With three members at party level 20 to 32, hallway fights took 60 to 190 s, and about 32 s once the fourth joined.

  A first pass (held on the branch `hold/main-scaling-reset`) moved every strength down one as well. Lostii's two reports show why that was not needed. In Grandshelt (round 159) the enemies sit inside the band, so only the percentages reach them, and round 158's were too low. In Mysidia (this round) they sit at the band's top, so the band is what hurt. Round 159 raised both and fixed the first while it caused the second. So this round changes the band and keeps the percentages:
  - Normal's enemy band is +1 again. Casual is +1 and Expert +3, as before.
  - Below counted level 9 a band's upper offset is at most `floor(counted / 3)` (`abovePer`), for enemies and bosses. A level 1 or 2 party meets enemies ahead at its own level.
  - Normal enemies lose 6% HP and power for each empty slot of four (`enemyEmptySlotCut`); bosses keep 12%. This one is on `main` only, not in v1.0.1, until a run on vanilla skills backs it.
  - Held for now: a discount on the power of enemies scaled down (`downPowerRate`), as the cap puts Gusion at level 1; and lower boss percentages, as the late Cave Masters moved up a tier instead (boss_logic.md).
- **Round 125: enemies and bosses apart, and Custom back (ideas 49 and 56, mod build 8a217013).** Testers asked for boss scaling of its own. Enemies and bosses each have a switch and a strength, so a player can take Casual hallway fights with Expert bosses, or the game's own bosses. A kind switched off keeps the game's stats. **AP: Custom scaling** swaps the strengths for five sliders; each is its value at party level 25 and up, and below that the curve keeps the strength's ramp (round 102's Custom was flat). The curve in force is named in each `scale:` and `battle: won` line, so reports stay comparable (round 103's worry).
- **Round 103: the test presets are gone; preset A is the curve.** The user played round 102 and liked A, and thinks letting every tester set their own curve would add more noise than help. The Scaling test tab, presets B and C and Custom were taken out; the `battle: won` line stays. Round 102's notes follow, for the record.
- **Round 102: test presets on the Archipelago page (mod 0.62.0, removed in round 103).** The user wants crowd feedback on several curves without a release for each. The page has a third tab, **Scaling test** (the Options screen's Graphics tab made ours, as Sound is the Seed tab). Its rows are copies of the game's slider, as the Settings rows are. A radio button would need a `DT_RadioButton` table of four labels, so the preset is a slider from 1 to 4. `ffrap_apmenu testtab off` puts the rows under Settings, in case the Graphics tab does not save them.
  - **Presets:** A is round 101's table. B is "bosses are the fight": hallway enemies further under the party, bosses over it. C is about halfway between round 100 and A. Each has a row per strength, and the strength row still picks it. On Normal at party level 30, against a same-level enemy at 100%:

    | Preset | Enemy HP | Enemy Attack | HP at band top | Boss HP | Boss Attack |
    |---|---|---|---|---|---|
    | A | 0.69 | 0.92 | 0.77 | 1.11 | 1.09 |
    | B | 0.46 | 0.76 | 0.52 | 1.23 | 1.19 |
    | C | 0.90 | 1.04 | 1.11 | 1.21 | 1.17 |

  - **Custom:** five flat percentages (no ramp): enemy level (50 to 120), enemy HP and attack (30 to 150), boss level (70 to 130) and boss power (30 to 200). It uses A's band (1 under, 1 over) and round 100's slowdown, and ignores the strength row. The defaults are A's top on Normal. The log's `scale:` line names it as `preset custom 92/85/100/103/105` (level, HP, attack, boss level, boss power).
  - **A line per battle won:** `battle: won (N in all), S s off the field; preset ..., party level L`. A battle is a stretch off the field that ends with the save's battles-won counter (`Player.WinNum`) up, so the time counts the transitions and the results screen too. It is for comparing presets, not a battle's own time. Whether the game counts every win in `WinNum` is not yet seen in play.
- **Round 63, later: a narrower floor, a wider top (mod 0.52.2).** A level 8 party on Normal met level 5 enemies, and it was like fighting air. The centre was 7 (92%), and the band went 2 under and 2 over it. The clamp lifts every enemy below the band to its bottom, so the early regions all sit there. The user's numbers: the enemies' band goes 1 under the centre, and 1, 3 or 5 over it on Casual, Normal and Expert. Late regions sit at the top, so a region far ahead is a real danger on Expert. The bosses' band stays 2 each way, as bosses felt right. At party level 8 on Normal, enemies are now 6 to 10.
- **Round 63: Arena fights are bosses (mod 0.52.2).** The user wants the Arena to be a challenge. Brawler Battle 1 to Champion Battle 5 (groups 9705 to 9720, and 9721, Ochu's Microchus) take the boss band and power. Their units fight nowhere else, and they keep their 0 EXP. Most of the Gladiator and Champion units were already in the Boss category; this adds the Brawler units, Hidon and the Beast of Ruin. The five Fledgling battles (9700 to 9704) are left as plain enemies: they use field units (Wyvern, Coeurl, Balaur and 10 more), and scaling writes the unit's row, so a boss Wyvern would be a boss on the field too.

  Level counts in the damage formula itself as well as in the stats: `DT_UnitParameterCalc` has `sameLevelDamageCalcMagnification` 2.0 and `deffenceIgnoreDamageCalcLevelRate` 4.0. The formula is native code, so how much a level gap counts is not known.

**Round 31 & 32 findings:**
- The simple exponential growth rate produced excessive attack at low levels. Real enemies follow `log(stat) = a + b log(level) + c level` (r² 0.88 for attack, 0.70 for HP). Using relative level ratios eliminates constant `a`.

| Stat | b | c | Fit (r²) |
|---|---|---|---|
| HP | 0.3675 | 0.08917 | 0.70 |
| Break gauge | -0.1249 | 0.05094 | 0.48 |
| Attack | 0.3207 | 0.02946 | 0.88 |
| Defence | 0.7752 | 0.00867 | 0.83 |
| Intelligence | 0.5644 | 0.03269 | 0.71 |
| Mind | 0.7289 | 0.01236 | 0.75 |
| Agility | 0.7853 | 0.00899 | 0.86 |
| EXP | -0.0647 | 0.12967 | 0.84 |
| Gil | 0.0934 | 0.09910 | 0.82 |

- In the shipped game, parties normally out-level enemies by 10 or more levels from mid-game onward. Late-game enemies placed at exact party levels hit much harder than expected.
- Mod 0.14.0 introduced `at` (band center percentage), `hp`/`power` multipliers, and dynamic `follow` tracking. Mod 0.15.0 splits `attack` and `magic` controls and exports `scale.txt` after each rescale.
- **Round 33: something else wrote enemy rows. It was the FFR Randomizer mod, not the game** (found off-line before round 34; IDEAS.md, idea 10).
  - A Metal Gigantuar in Pharm showed level 45 while our band was 0 to 4. The dump has it at 52. A rescale also read Steel Bat (ID 2, level 1 and HP 68 in the dump) as level 47, HP 4800, attack 422, EXP 1760.
  - FFRRandomizer was enabled. Its enemy shuffle gives a swapped-in enemy the stats of the enemy it replaces. In that seed, Steel Bat fought in place of Nanochu (level 47), and Metal Gigantuar in place of Thunder Gigas (level 45). Both match the levels seen.
  - It writes its rows again every 3 seconds. It undid our rescale 1.5 seconds after we wrote it.
  - So there is no sign yet that the game itself changes `DT_UnitParameter`. Round 34 checks this with the randomizer off: after a save load, the table check should find nothing to write again.
  - Mod 0.15.1's table check (every 10 seconds on the field) and its "originals are the latest values" rule stay. They are cheap and make the rescale hold against anything else that writes the table. Mod 0.15.2 warns when FFRRandomizer is on.

## 6. Locations in the cleared world

| Kind | Count | At 9000 |
|---|---|---|
| Chests | 202 | All present: save state tracks looted flags independently of story progress |
| Shinies | 92 (world map) | Present; some depend on story conditions |
| NPC gifts and side quests | ~200 talk events (idea 21) | Main chapter quests with strict equality story checks expire, but free-talk gifts and post-game quests remain |
| Optional bosses | Espers, 15 strong enemies, Dragon's Maw, superbosses (Omega, Shinryu) | Availability to be verified |
| Vision Sanctums | Most of 26 visions | Availability to be verified |
| Story bosses | - | Defeated: their events check story progress values below 9000 |

## 7. The goal

Because a cleared save starts past the story ending, candidate goals include:
- Tablet Shards: turn in N of the 99 shards (idea 1).
- Espers: defeat and collect the nine Espers.
- Superbosses: defeat Omega (level 99) or Shinryu (level 95) if accessible.
- Multiworld artifacts: collect N custom items distributed across players to open the final area.

Round 48: no seed has been finished yet. The only goal in the apworld was `goal_story_checkpoint` (8001 to 8050), and whether anything in an open world start moves the story past 8000 is not confirmed.

Round 49 (world 0.7.0): the default goal is `tablet_shards`, with `tablet_shards_required` (default 50 of 99). It is a stopgap that needs nothing from the story. It turns on `include_tablet_shards`. The client counts the shards it received, so spending or losing one in game does not matter. Only the shards the goal needs are progression items. The planned goal is the Crystal Tower's final boss, behind objectives (IDEAS.md, idea 24).

Round 58 (world 0.13.0, mod 0.44.0): with the `story_checkpoint` goal, the tower's point of no return stays sealed until the player has `final_boss_characters` party members (default 6, the starting party counts) and `final_boss_visions` visions (default 12) from Archipelago. The goal's logic needs the same counts (IDEAS.md, idea 24).

Round 57: the lock worked in game, and the goal at 8050 fired too early. The order after the point of no return, from `DT_TalkEventData_Chapter08` and `DT_BattleGroup`:

| Row | Battle group | Story | Flag 40 |
|---|---|---|---|
| `C08_811_02` | | 8040 | on |
| `C08_812_01` | 9053, Sol | | on |
| `C08_813_02_A` (after the win) | | 8050 | |
| `C08_815_01` | 9054, the Chaos of Darkness, first form | | |
| `C08_817_01` | 9055, second form | | |
| `C08_819_04` | 9056, Rain alone against Sol | | |
| `C08_821_01` (after the win) | | | off |
| `C08_822_05` | | 9000 | |
| `StaffRoll_Fin` | | 8040 | |

World 0.15.0 makes `final_boss` the default goal. World 0.14.0 renames the goal `final_boss` (`story_checkpoint` still works as its old name) and drops `goal_story_checkpoint`. Mod 0.45.0 writes `won 9056` when flag 40 goes off at story 8050, which happens only after the last win. The client also takes story 9000 as the goal, in case the win was missed.

## 8. What the story used to give, now items

The story natively awards party members, starter visions, the airship, and key items. In open world, these become Archipelago items or starting loadout:
- Party: 8 playable characters (world 0.3.1 places 6 in the pool with Rain and Lasswell starting).
- Visions: all 26 are randomized in the pool.
- Airship: unlock mechanism detailed in section 4.
- Key items: 29 items in the pool (43 with the artifacts, before world 0.10.0).

## 9. Order of work

1. Round 31 probes (`ffrap_scale`, `ffrap_airship`, `ffrap_story 9000`): confirmed scaling works and exposed difficulty spikes.
2. Round 32 probes: validated `at 80` scaling curve and grounded no-landing boxes (`ffrap_noland`).
3. Round 33 probes: test separate `attack`/`magic` multipliers, box locking, ground-height spawning, and box queries. Results: locks apply after a landing; the Pharm story box is one spot; the scaling band in force was not the expected one (the FFR Randomizer mod rewrote it).
4. Round 34 probes: the table check and `ffrap_scale show`. Results: the game does not write enemy rows; `attack 50` felt best at party level 3 in Pharm. The box probes wait for round 35 (no airship on that save).
5. Skip to open world: mod 0.16's `ffrap_openstart` writes story 7090 and an arrival at the Crystal Tower's dock, on a new game or on a skipped save (`now`). Round 35: it works; two tower events set story 8000 and the airship waits at the dock. Round 36: the events write only story 8000, so mod 0.18.0 writes 8000 itself and arrives at the dock (`dock`) or on the world map in the airship (`air`), with no events. Round 37: the user chose `air`, so mod 0.19.0 makes it the default and keeps a choice over a restart. Next: an apworld option sent in slot data, so a seed decides it with no console command.
   - Active Time Chats: an open world start marks all 56 as released and played (`chat.DataMap`) and empties the notice queue (round 37, mod 0.19.0).
   - Vision items waited for good on this start, because the story's first visions never come. Round 38 read the synchro keys, and mod 0.20.0 writes them itself. Round 39: granted visions had no menu, because the Equip screen needs event flag 24, which the story sets at Mitra. Mod 0.21.0 turns on flags 21 and 24.
   - Round 39: the airship vanished after a visit to a town. Mod 0.21.0 sets the save's `IsAlreadySpawnAirship` for the `air` arrival. The `dock` and `event` arrivals do not set it, as they are no longer the default.
   - Fast travel needs event flag 34, which is off on this start. Decide with the continent locks: fast travel could cross a lock.
   - Round 108: it did. "The Tide from the Sky" (Olderion) loads Grandport Harbor in a scene, and the visit made Grandport a fast travel place with Lanzelt locked. The mod marks every map of a locked continent not visited (`G.UnvisitLocked`), so fast travel refuses it.
   - A cleared `ap_state.txt` starts with the switch off, which sends a new game to the Earth Shrine (round 38), so the seed should decide.
   - Locks: round 35 showed `lock` + `refresh` (the box's collision) works on Mysidia without landing. Round 36: the Pharm story box is not buried (its top is at z 371, the ground beside it at 34 to 201); it covers one spot. A spawned box blocks landing on Pharm at once, so continent locks can be our own boxes. Over a box the airship's shadow is gone. Round 37: the channel changes did not obviously bring it back. The airship has a list of actors the shadow's trace ignores (`m_ShadowDecalSphareTraceActorsToIgnore`), and round 38 tested adding our boxes to it (`ffrap_noland shadow`). **It works: the shadow is red over the box, landing is blocked, and removing the box gives the black shadow and landing back at once.** The game lists all 111 of its own boxes the same way. Round 39: the box and its listing last through boarding. Round 40: a box does not last through a map change. Mod 0.22.0 has the real locks (`ffrap_lock`), placed again on every world-map load; see "Continent locks" in section 4.
6. Enemy scaling integration: package tested curves into apworld options applied via `follow`.
7. Gates: continent locks using landing exclusion zones and choke-point blockers for overland crossings.
8. Goal and logic rules: define regions, events, and completion conditions in apworld.

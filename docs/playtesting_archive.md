# Playtesting archive

Completed in-game test rounds and results moved out of [docs/playtesting.md](playtesting.md). Open checks that still need to be tested live in [docs/playtesting.md](playtesting.md); automated suite tests are in [tests/README.md](../tests/README.md).

## Test results so far

**Round 1 (0.1.0, 2026-11-04): passed.**
- Bag items, vision unlock (with all 8 synchro keys), party add and duplicate guards worked. Party add refused a unit when the party was full.
- Story counter reported live (5062 -> 5064).
- Chest checks reported live (`chest:3180:0`, `chest:3180:2`).
- The dump showed:
  - The chest table has 238 rows. Each row's `mapId` and `ID` match the live chest's `m_TreasureBoxData`, so `chest:<mapId>:<ID>` from the table is the location key. Row names do not encode the map.
  - Gil chests have `ItemId = -1` and a `Money` value. `IsTrap` and `battleGroupId` are on every row.
  - `IsOpenTreasureBox` answered `false` for two chests opened moments before. Live checks use the chest's own `m_IsOpen`, so they work. A reconnect re-sync needs the save, so round 2 finds out when the save catches up.

**Round 2 (0.2.0, 2026-11-04): mostly passed, and it found three bugs.**
- Chest export: 238 rows, 56 maps, no duplicate `mapId:ID` keys, 9 gil chests and no trap rows. Row `3020:0` has `battleGroupId 51`, indicating a guarded chest. The export is in `data/chests.tsv`.
- Shinies:
  - The reward is on the actor: `m_ItemId`, `m_ItemNum`, `m_Money` on `CPP_MapGimmick_ItemObjectBase`.
  - `CPP_MapGimmick_FieldItem.m_IsOpen` is the picked-up flag.
  - The save (`IsOpenTreasureBox(map, m_UniqueId)`) answers true the moment one is picked up.
  - Classes seen: `BP_MapGimmick_FieldItem_C`, `_Child_C` and `_Medal_C`.
  - The world map (1000) has 93 field items. 8 of them have no item and no money, only a `VisibleCondition`: they are story or quest points, not pick-ups.
- Save timing: shinies are in the save at once. Chests never were under `m_Id`, even after leaving the map and saving, indicating the save does not key chests by `m_Id`.
- Bug 1, wrong current map: the save's `Map.mapId` lagged minutes behind the real map. Two chests from map 3180 were reported as `chest:1000:0` and `chest:1000:2`. Fixed: the current map is now `CPP_MapManager:GetSameMapId()`, and chests are keyed by their own table row.
- Bug 2, actors lingering after a map change: a map's actors outlive the map change for a moment. Fixed: nothing is evaluated until the map id has held for 3 scans.
- Bug 3, blanking restore: after `ffrap_blank off`, chests in the current map still gave 1 gil. They had spawned while blanking was on, so their original snapshot was already blank. Fixed: originals are keyed by the row's `mapId:ID`, and a spawned chest restores from those.
- Rowless chests: four chests had `m_Id -1` (one in 2010, three already open in 3020).
- Switching saves: reported checks are per install, which fits Archipelago since a location checked once stays checked.

**Round 3 (0.3.0, 2026-11-04): passed the steps that were run; the chest save key is found.**
- Map ids: `GetSameMapId()` was correct on every change (2002, 2001, 2015, 5200, 1000, 3001). The save's `Map.mapId` reported 3020 while in 2002 and 2001.
- Chest save key is `IsOpenTreasureBox(current map, m_UniqueId)`. `TypeData.ID` is the same number.
  - It returned true for every opened chest: 3020:1, 3020:3 to 3020:6, 3001:0, 3001:1 and rowless chests.
  - It returned false for closed chests.
  - `m_Id` matched nothing. Its single match was a collision: `m_Id 7` of chest 3020:7 was the `m_UniqueId` of opened chest 3020:1.
- Rows and maps do not line up: rows `3020:*` sit in map 2002, and rows `2001:*` in map 2001. The row key remains the location key, with `seen.tsv` recording each chest's save key.
- Rowless chests: the three in 2002 (`u50`, `u52`, `u54`) had no item and no money and were already open. They represent story chests whose contents come from an event.
- Shinies: live pickups (`shiny:1000:137`, `shiny:1000:3`) and looted ones (`100`, `150`) were reported. One field shiny (map 3001, uid 80, item 20001) is story-gated: `{progress:31}==20`. Map 2015 has a Medal shiny (item 25004).
- Story counter: jumps made via Modding Tools (1130 -> 5010 -> 1130) reported as `story 5010`. The client treats story reports as "reached at least N".
- Clean start: deleting `ap_state.txt` while keeping `ap_in.txt` re-granted items 0 to 6. A complete clean start deletes all three `ap_*.txt` files and restarts the server.

**Round 5 (mod 0.4.0 with MVP apworld and client, 2026-11-05): passed.**
First connected Archipelago session: new game, local MultiServer, 0.6.7 Launcher, goal 1130.
- Checks and items: 20 chests in 5 maps each sent a check before the goal. Each gave 1 gil, and the real item arrived from the server with a message within 1 second.
- Reconnect: client closed overnight and reconnected. The mod kept the session (17 items applied) and granted nothing twice.
- Goal: story 1130 triggered the goal. Server auto-release sent the remaining 196 items. The mod applied them 5 at a time, every half second, with one message per batch. All 216 were applied, including gil items (9930 -> 13930 gil).
- Blanking restore: after `ffrap_blank off`, chest 2020:1 gave its real item. After `ffrap_blank on`, chest 2020:0 gave 1 gil.
- Sync: `ffrap_sync` reported "0 new checks from 137 known locations".
- Shinies: shinies were disabled, so checks (`shiny:1000:150`, `1000:137`, `2015:4`, `1000:127`) were reported and ignored by the client. Tablet Shard found at map 2020, uid 5.
- Vehicles ([IDEAS.md](file:///c:/Projects/ffresonance-archipelago/IDEAS.md), idea 4):
  - `ffrap_grant item 30002` (Choboco Saddle) enabled riding immediately. Chocobo is gated by item alone.
  - 29520 (Magitek Airship Passkey) is a cosmetic reskin and does not unlock the airship.
  - 30011 (Chocobo Saddle-Bike) produced no visible effect.
- Bug 1, seed name: 0.6.7 client did not store the room's seed name, leading to session key `unknown:0:1`. Fixed by reading seed name directly from `RoomInfo`.
- Bug 2, checks from another save: session started while old save (story 1095) was loaded, reporting `shiny:1000:150` into the new session. Addressed in 0.5.0 via save linking.
- Item names: items 5 and 6 showed as "Item 5" and "Item 6" because they belong to unreleased map 10050. Dropped in world 0.2.0.

Rounds 6 to 9 (2026-11-05) researched and tested the prologue skip; details are in [IDEAS.md](file:///c:/Projects/ffresonance-archipelago/IDEAS.md), idea 2.

**Round 10 (mod 0.7.0, 2026-11-05): per-save item count passed.**
- New game linked automatically. `ffrap_skip 0` ran after the first autosave, linking slot 0 with 0 items.
- Per-save count: saved to slot 3 (`3=0`), then two chests in map 3001 granted Briar Edge and Nodachi. Reloading slot 3 logged `slot 3 holds: 0 applied (was 2)` and granted both again. Saving to slot 4 recorded `4=2`, and loading slot 4 granted nothing.
- Pausing: an older save (slot 1) and a second new game paused as intended.

**Round 11 (mod 0.7.2, world 0.1.3, 2026-11-05): passed.**
Session key included seed number, `/bind` linked an older save, and that save received all items. Title-screen probes ran (see [IDEAS.md](file:///c:/Projects/ffresonance-archipelago/IDEAS.md), idea 6).

**Round 12 (mod 0.7.3, 2026-11-05): title entry works.**
`ffrap_title add` added row 5. Selecting row 5 logged `entry 5` and started a new game.

**Round 13 (mod 0.8.0, 2026-11-05): passed.**
Archipelago entry appeared on the main title menu. Plain New Game paused with a notification pointing to the Archipelago entry. New Game (Archipelago) linked to the seed, autosaved to slot 0 after story 1005, skipped the prologue automatically, and landed at the Earth Shrine.

**Round 14 (mod 0.8.1, 2026-11-05): passed.**
Title menu ordered: Continue, Load Game, New Game, New Game (Archipelago), Options, Quit Game. Version line displayed above 1.0.1.0. Automatic skip executed cleanly.

**Round 15 (mod 0.8.2, 2026-11-05): passed.**
Version text left-justified. HUD layout inspection completed.

**Round 16 (mod 0.8.3, 2026-11-05):**
`ffrap_logo` placed logo on title screen. `ffrap_notice` showed nothing; quest banner dropped in favor of a HUD item feed.

**Round 17 (mod 0.8.4, 2026-11-05): passed.**
Logo integrated cleanly at the end of the version line. HUD layout determined bottom right was clear for the item feed.

**Round 18 (mod 0.9.0, 2026-11-05): crash during initial item feed creation.**
Game crashed on battle result screen with an access violation on the game thread.

**Round 19 (mod 0.9.1, 2026-11-05): crash investigation.**
Feed was still reading legacy configuration. Step logging added.

**Round 20 (mod 0.9.2, 2026-11-05): crash cause identified.**
`tb:SetFont(guide.Text_Name.Font)` crashed due to passing engine-internal `FSlateFontInfo` struct across the Lua boundary. Resolved in 0.9.3 by configuring font object and size explicitly without struct copying.

**Round 21 (mod 0.9.3, 2026-11-05): alignment and visibility debugging.**
Steps ran without crashing, but lines were invisible due to wrong Slate alignment indexing and empty font objects.

**Round 22 (mod 0.9.4, 2026-11-05): root cause of invisible feed.**
`FindFirstOf("WBP_FieldFuncList2_C")` returned an off-screen template widget rather than the active UI instance.

**Round 23 (mod 0.9.5, 2026-11-05): item feed verified.**
Item feed displayed notifications in the bottom right using native `SystemText` font with shadows. Chest items queued during popups and displayed upon dismissal.

**Round 24 (mod 0.10.0, 2026-11-05):**
Item feed enabled by default with adjusted spacing and timing.

**Round 25 (mod 0.10.1, 2026-11-05): passed.**
Silenced unnecessary startup messages. Popup dismissal queue verified.

**Round 26 (mod 0.11.0, world 0.1.4, 2026-11-05): 4-player multiworld passed.**
Tested with Rat1, Rat2, Rat3. Chest popups reflected real contents and sender/receiver names. Gil line hidden. Incoming items queued during menus.

**Round 27 (mod 0.11.1, 2026-11-05):**
Fast checks eliminated popup delay. Identified that reloading older saves previously defaulted to vanilla gil text for scouted checks.

**Round 29, first run (mod 0.11.3, world 0.2.0, 2026-11-06): stopped by idle crash.**
New game skip and 432 chest blanks functioned. Game crashed after idling in menus for 20 minutes with `EXCEPTION_ACCESS_VIOLATION` in `process_simple_actions`.

**Round 29, second run (mod 0.11.3, world 0.2.0, 2026-11-06): root cause identified.**
World-map shinies verified as locations. Multiple crashes observed across different subsystems (`get_string`, `luaH_getshortstr`, `IsA`). Identified memory corruption caused by `LoopAsync` executing Lua callbacks across multiple threads concurrently. Fixed in 0.11.4 by switching all mod timers to `LoopInGameThreadWithDelay`.

**Round 30 (mod 0.11.4, then mod 0.12.0 and world 0.3.0, 2026-11-06): passed.**
- Crash fix confirmed: zero crashes under sustained play across menus, battles, and maps.
- Progression items verified: location names updated; visions granted before Mitra queued safely until story unlocked the menu; key items placed in bag; Archwitch Fina identified as a separate playable unit (1006).
- Probes: trap and NPC gift probes executed ([IDEAS.md](file:///c:/Projects/ffresonance-archipelago/IDEAS.md), ideas 20 and 21).

**Round 31 (mod 0.13.0, 2026-11-07): open world start and scaling evaluation.**
- Starting point established: setting story to 7090 then transitioning to Crystal Tower (map 3280) sets story to 8000, opens the tower, and spawns the airship.
- Airship decided as free from the start; continent gates will use landing restrictions.
- Enemy scaling functioned via `DT_UnitParameter` row patching, but raw exponential curves were overtuned at both ends.

**Round 32 (mod 0.14.0, 2026-11-07): scaling calibration and no-landing box probe.**
- Scaling at `at 80` was significantly improved. Physical attacks hit disproportionately harder than spells due to defense scaling formulas and base stat distributions. Mod 0.15.0 splits knobs into `attack` and `magic` and outputs `scale.txt`.
- Party member additions (`ffrap_grant unit`) worked: units join active party when space permits or roster when full, joining at their native levels (Lid 11, Nichol 19, Archwitch Fina 3, Fina 6).
- No-landing boxes: spawning boxes at flight altitude lifted the airship and broke the camera. Game's native boxes sit on the terrain (Mysidia center z 393). Mod 0.15.0 places boxes at ground level and adds `lock`/`unlock` controls for native continent boxes.

**Round 33 (mod 0.15.0, 2026-11-08): box outlines work; changed conditions need a landing; Pharm lock did nothing; scaling gave the wrong levels.**
- **Outlines:** `ffrap_noland show` draws the boxes. `hide` hides them.
- **Mysidia:** `lock mysidia` and `unlock mysidia` both work, but only after the airship lands and takes off again. The condition is written at once (the log reads it back), so the game reads a box's condition only at some moments: when the box starts, and when the airship lands or takes off.
- **Pharm:** `lock pharm` did not stop landing. The log looks fine. Unlock could not be judged. The likely reason (found off-line): the game's Pharm story box is small. Round 32's box list has it at (-5930, -17400), half-size 473 x 304: about 950 x 600 units, over one spot. It is not a continent lock, so most of Pharm stays open.
- **`spawn`:**
  - The airship kept its normal height (round 32's box lifted it).
  - Landing was blocked at once, with no landing needed. A new box reads its condition when it starts, and the condition was empty.
  - The airship's shadow was gone over the box.
  - `cond {progress:0}<0` (never holds) took effect only after a landing and take-off, as on Mysidia.
- **What the log shows for the boxes:**
  - `show` drew 87 boxes, not the 111 that `list` found in round 32. Some boxes may have no box component, or sit in parts of the map that were not loaded. Not important for now.
  - There is one Pharm story box: `BP_MapNonLandingArea_C_1` at (-5930, -17400), half-size 473 x 304 x 130. That confirms it covers one spot.
  - The spawned box was at (152, 904), on Olderion.
- **Scaling:** enemies in Pharm were level 45 and too strong. The screenshot shows a Metal Gigantuar at level 45. The data dump has it at level 52, and only one unit row has that name. The log explains most of it:
  - `ffrap_scale party follow` worked: party level 3, band 0 to 4, 357 rows changed.
  - **Something else writes enemy rows** (first read as the game; it was the FFR Randomizer mod, see "Off-line, before round 34" below). The first rescale of the run read Steel Bat (ID 2) as level 47, HP 4800, attack 422, EXP 1760. The dump has it at level 1, HP 68. IDs are unique in the dump. So by then the game had already put other values in that row (this save is at story 8000).
  - **A save load undoes our rescale** (wrong too: the randomizer's 3-second rewrite undid it, not the load). After each save load (20:33:05 and 20:33:46), the same `party follow` command had to change 214 rows again. Without a change in between, it would have changed none. `follow` did not notice, because the party level stayed 3.
  - So the level 45 Metal Gigantuar was not our value. Our band (0 to 4) cannot give 45.
  - Afterwards, on the level 52 save (slot 1), follow moved the band to 40 to 44, then `off` restored the rows.
- **Fixed in 0.15.1:**
  - The table check (every 10 seconds on the field) writes our rows back after a load, and logs `scale: the table changed under us`.
  - Our "original" for a row is now the table's latest values, not the first values we read. A row that something else changed since our last write gives a new original, and the log says how many (`something else had changed N rows`, from 0.15.2). So `off` gives back what was there.

**Off-line, before round 34 (2026-11-07): the FFR Randomizer mod wrote the enemy rows, not the game.**
- The dump tool could not run on the laptop (no .NET SDK, no `Mappings.usmap`). The answer came from the installed mods and the full `UE4SS.log` instead.
- Round 33 was the first round on the user's laptop, and the randomizer was still on there: `Mods/FFRRandomizer/enabled.txt` exists, so UE4SS ran FFRRandomizer 1.0.1. Its settings had `enemies=on`, `bosses=on` and `gil_rate=0.25`. At 20:20:54 it logged `Enemies: 225 in random encounters, 222 swapped` and `Applied 6180 field changes`.
- Its enemy shuffle gives a swapped-in enemy the replaced enemy's level, stats, EXP, gil, drops and steals. Its spoiler log for seed 21625644487 has:
  - "Steel Bat (unit 2) fights in place of Nanochu (unit 254)". Nanochu is level 47 in the dump. That is Steel Bat's level 47.
  - "Metal Gigantuar (unit 298) fights in place of Thunder Gigas (unit 186)". Thunder Gigas is level 45. That is the level 45 Metal Gigantuar.
- It writes its whole plan again every 3 seconds. Our rescale at 20:32:26 changed 357 rows. At 20:32:28 it logged `Applied 2147 field changes`: most of our rescale was gone 1.5 seconds later. The 214 rows after each load were its rows, not a reload.
- The chests too: from 20:21:42, one second after the save was linked to the seed, its count went 9, 693, 9, 693... every 3 seconds. That fits our chest blanks and its item shuffle writing the same chest rows in turn. Which value a chest held when it was opened is a matter of timing.
- So there is no sign yet that the game itself changes `DT_UnitParameter`. Rounds 1 to 32 ran on the desktop without the randomizer, so their results stand, round 31 and 32's scaling included. Only round 33's scaling and chest results are affected.
- Fixed in 0.15.2: the mod warns in the log at start, and once on screen when a save loads, if FFRRandomizer is enabled (`enabled.txt`, or `FFRRandomizer : 1` in `mods.txt`). The log text `the game had changed N rows` is now `something else had changed N rows`. IDEAS.md, idea 10 has the details.

**Round 34 (mod 0.15.1, world 0.3.1, 2026-11-07, laptop): scaling holds without the randomizer; Part B not run (no airship).**
- 0.15.2 was not installed yet (the log says 0.15.1). FFRRandomizer was off: no `[FFRRandomizer]` lines.
- **The game does not write enemy rows.** Before any rescale, Steel Bat was level 1, HP 68 and Metal Gigantuar level 52, as in the dump. After a rescale, many save loads and battles, the table check read `367 rows, 0 differ`, and there was not one `table changed under us` line all session. Round 33's rewrites were the randomizer's.
- The level 52 save (slot 1) had Steel Bat at level 1 too. The game's values do not depend on the save.
- `follow` moved the band each time a load changed the party level (3, 1, 3, 4, 3, 53, 8, 3), and the on-screen message named the band ("levels 1 to 4").
- **Feel, in Pharm at party level 3 and band 1 to 4:** `attack 50` felt best. Two caveats from the user:
  - It is not known yet how 50 holds up at higher levels.
  - The bear enemies' skills may be strong on their own. Nearly everything else only cast magic, and that did very little damage.
- **Part B was not run: the airship was gone** on the save used for it. Not explained yet:
  - Round 33's airship tests ran on the same laptop, also without FFRSLib, so FFRSLib's absence alone does not explain it.
  - FFRRandomizer does not touch the airship (nothing in its code does).
  - The user also tried `ffrap_story 8000` on a new Archipelago game (slot 0). The counter changed, but that alone is not the open world start: round 31 went to the Crystal Tower at 7090, and an event there set 8000.
- **Added in 0.16.0: the open world start on an Archipelago new game.** `ffrap_openstart on` makes the prologue skip write story 7090 and an arrival in the Crystal Tower (map 3280) in place of story 1030 and the Earth Shrine. It is the same save, save to slot, reload as the skip. FFRSLib's `ffrs_story_set` and `ffrs_travel` do the same writes, so the mod does not need FFRSLib for it. The arrival is the tower's airship dock, near save point 139. Round 31's arrival point was not recorded, so this spot is a guess from the dump.

**Round 35, first run (mod 0.16.0, world 0.3.1, 2026-11-07, laptop): the open world start did not run, because the switch was off.**
- New Game (Archipelago) skipped the prologue as before: `story counter -> 1030`, `arrival: map 3001`, saved to slot 0 and reloaded at the Earth Shrine.
- The switch was off. `ap_state.txt` reads `openstart 0`, and the log has no line from `ffrap_openstart` at all: the command never reached the mod. The command always logs, so it was not run, or it was typed where the console does not pass it on.
- Nothing on screen tells you either way at the title. This laptop has no ModSettings (`LogicMods` is empty), and the mod's title-screen messages go to ModSettings' Toast. On the field they go to the item feed.
- Fixed in 0.16.1:
  - `ffrap_openstart now` writes the open world start into the loaded save, saves it to its slot and reloads. This needs no new game and no title-screen step. It is what round 31 did by hand: the skip first, then story 7090 and the travel.
  - Choosing New Game (Archipelago) now logs `title: open world start is on` (or `off`).

**Round 35 (mod 0.16.1, world 0.3.1, 2026-11-07, laptop): the open world start works both ways; Mysidia locks and unlocks without landing; the Pharm box was never under the airship.**
- **`ffrap_openstart now`** (slot 0, story 1030, at the Earth Shrine): `story counter -> 7090`, `arrival: map 3280`, saved and reloaded. `story 7090 -> 8000` came 8 to 11 seconds after arriving, after two short cutscenes. Then the player stands at the tower's dock with the airship just below and can board it. It matches round 31's start by hand with FFRSLib.
- **`ffrap_openstart on`, then New Game (Archipelago):** the log said `title: open world start is on`, and the automatic skip wrote story 7090 and map 3280 directly (`story 1005 -> 7090`). The same two cutscenes and `story 7090 -> 8000` followed.
- **The recording (41 s, from the title to the world map):**

| Time | What happens |
|---|---|
| 0 to 2 s | Title, New Game (Archipelago) |
| 3 to 11 s | Opening movie ("A great legend..."), with a Skip button |
| 12 to 19 s | Opening event ("In a bygone era..."), with Auto, Log and Skip |
| 20 to 21 s | Move/Sprint tutorial pop-up |
| 22 to 24 s | Fina on the Battlefield (map 10040, story 1005), autosave; the skip reloads 2 s later |
| 27 to 32 s | Two Crystal Tower events, both skippable; story 7090 -> 8000 |
| 33 s | Control at the dock; "Crystal Tower, recommended level 55" |
| 38 s | World map, in the airship next to the tower: the player boarded (`map 3280 -> 1000` in the log) |

- **What the user wants next:** New Game (Archipelago), watch or skip the opening movie, then the Crystal Tower dock with no Fina segment and no tower cutscenes.
  - The tower cutscenes are story events. What they write should show in a save diff, as the prologue's did (round 6). Then the start can write story 8000 and the rest itself, so the events have nothing to play.
  - The Fina segment is harder. A reload before story 1005 leaves the game with no menus and no movement (round 9), and what holds that lock is still unknown (IDEAS.md, idea 6). Round 36 makes the lock on purpose and probes it.
- **The airship on the old save (slot 3):** `ffrap_airship` read the shipped condition `{progress:0}>=4250`, and the save is at story 8000 on map 1000. The open world start gives a fresh save with the airship, so this save no longer matters.
- **No-landing boxes:**
  - **Mysidia works without landing:** `lock mysidia` + `refresh` blocked landing at once, and `unlock mysidia` + `refresh` allowed it again. `refresh` switches the box's collision on (3) or off (0). The box's collision is what the game's landing check uses. At story 8000 the shipped Mysidia box has its collision off (enabled 0), because its condition `{progress:0}<5020` no longer holds.
  - **Pharm:** `lock pharm` + `refresh` switched the Pharm story box's collision on (3). The landing was tried at (-4968, -17559). The box spans x -6403 to -5457 and y -17704 to -17096, so that spot is about 500 units east of it, and `here` said "under 0 boxes". The box was never under the airship.
  - The Pharm box was not seen, although `show` drew it. It sits at z 110 to 370. If the ground there is higher, the box is buried. That fits the user's note that part of Pharm is too high for the airship. Mod 0.17.0's `here` measures the ground.
  - `show` drew 111 boxes this time, as `list` found in round 32 (87 in round 33).
  - `ffrap_functions CPP_MapNonLandingArea CPP_MapAirShipCanNeverLandingBox`: 0 functions on either class. `find_Landing.txt` names `CPP_MapManager.m_MapNonLandingAreaStorage`, `CPP_MapNonLandingAreaStorage.m_NonLandingAreaList` and `CPP_MapUnit_AirShip.m_NonLandingEvent`. Not needed while the collision switch works.
  - Step 10 (the spawned box) was not run.
- **Added in 0.17.0:**
  - `ffrap_noland here` traces straight down and logs each no-landing box it meets (collision on) and the ground's height.
  - `ffrap_noland spawn [half] [top]`: the box's top can be set (default 1093, the Mysidia box's top). The box stays 1400 tall.
  - `ffrap_skip <slot> force` skips before story 1005, to make the opening's input lock on purpose.
  - `ffrap_input [fix]` logs the player controller's input switches. `fix` runs the engine's resets (`ResetIgnoreInputFlags`, `EnableInput`, `SetInputMode_GameOnly`), logging each step before it runs.
  - `ffrap_inspect <class> [label]` writes `inspect_<class>_<label>.tsv`, so two states of one object can be compared.

**Round 36 (mod 0.17.0, world 0.3.1, 2026-11-07, laptop): the tower events write only the story counter; the Pharm box is not buried; a spawned box blocks landing on Pharm.**
- **Part A, the tower events (snapshots `ow_before`, `ow_dock`, `ow_world`; `tools/snapdiff.py`):**
  - Before (story 1030, Earth Shrine) to the dock after both events: story 1030 -> 8000 (we wrote 7090, the events wrote 8000), map 3280, the player at (-2704.8, -171166.7, 3002.2), and the first visit's bookkeeping for map 3280 (its 14 chests, known and visited). **No event flag changed.** So the events only move the story to 8000.
  - Dock to the world map (the player boarded the airship): map 1000, the player and `Map.airShipLocation` at (-5935, -8305, 2075), `airShipDirection` 2, `IsRidingAirShip` true, event flag 31 on, three chat notices (ATC11, ATC34, ATC55), and the world map's first-visit bookkeeping.
  - So the start can write story 8000 itself and put the player at the dock: the events, which need 7090, do not play. Or it can put the player on the world map in the airship, as boarding did.
- **Part B, the opening's input lock:**
  - `ffrap_input` in the movie, in the locked game (after `ffrap_skip 0 force` at story 1000) and in a normal game: the player controller's move and look switches were false every time. So the lock is not in the engine's controller switches. `ffrap_input fix` ran its three resets; whether movement or menus came back was not reported.
  - `CPP_InputManager` is a world subsystem, made new on each map (the objects were in maps 10040, 3001 and 1000). Its fields hold no state, but it has the functions that matter: `IsEnableInput`, `EnableInput`, `DisableInput`, `GetCurrentInputModeDebugString`, `GetAllIMCStackList`, `ReregistrationCurrentMappingContext` and `RegisterInputMappingContext`.
  - `ffrap_inspect CPP_Task_NewGame` found only the class's default object: there is no live new-game task to read during the movie.
  - `ffrap_find Opening`: the same 6 matches as round 12, nothing new.
- **Part C, ground and boxes (on a chapter 6 save):**
  - Ground heights from the trace: Mysidia 60; Pharm near the story box 34 to 38, rising to 178 and 201 just south of it; Pharm high ground 1031 at (-7717, -16239). Many points read -280 (likely the sea floor), and some hit nothing.
  - Over the Pharm story box, at (-5626, -17203) and (-6114, -17189), the trace hit `BoxComponent` at z 371: the box's top. Its collision was on (3), as its condition `{progress:0}<7020` holds on a chapter 6 save. So **the box is not buried**: it stands 170 to 340 above the ground beside it, over one spot. The user thinks it is where an NPC blocks the path earlier in the game.
  - The trace returns the component, not the actor, so 0.17.0 did not know it as a box and called it "ground at z 371". Fixed in 0.18.0: the box is known by its owner.
  - A box the game has switched on shows profile `AirShipCanNeverLanding`; the switched-off Mysidia box showed `Custom`. A spawned box shows `AirShipCanNeverLanding` too. Our `refresh` only switches the collision, and that was enough on Mysidia in round 35.
  - **A spawned box blocks landing on Pharm at once:** at (-4199, -17190), ground z 34, the log shows half-size 200. The airship's shadow was gone over it, as in round 33.
- **Added in 0.18.0:**
  - **The open world start without the tower events.** `ffrap_openstart` now has three arrivals: `dock` (the default: story 8000 at the dock), `air` (story 8000 on the world map, riding the airship beside the tower, flag 31 on) and `event` (story 7090 at the dock, so the events play, as before).
  - `ffrap_input` also logs the game's input manager: `IsEnableInput`, its input mode and its stack of mapping contexts. `fix` first calls the manager's `EnableInput` and `ReregistrationCurrentMappingContext`, then the engine's resets.
  - `ffrap_noland here` knows a no-landing box by the hit component's owner.
  - `ffrap_noland channel <n> <0|1|2>` sets the spawned boxes' response to one collision channel: a probe for the missing shadow.

**Round 37 (mod 0.18.0, 2026-11-08): the air start is the choice; the input lock survives every reset; the broken title rows are our bug.**
- **Part A, the start with no events:**
  - `dock` and `air` both worked. Story 8000, no cutscenes, "Chapter 8 - Beyond Hope" at the dock.
  - **The user prefers `air`.** Mod 0.19.0 makes it the default.
  - The arrival was not kept over a restart. `air` was set at 12:40, the game restarted at 12:44, and the next start came up at the dock. Fixed in 0.19.0.
  - The user wants a welcome window on a new game, later (IDEAS.md, idea 22).
- **Part B, the opening's input lock:** a forced skip reached the airship, but no `ffrap_input fix` step helped, and the user had to quit with Alt+F4.
  - In the movie: pawn `BP_MapUnit_Player_C`, input manager enabled, 2 mapping contexts.
  - In the locked game: pawn `BP_MapUnitAirShip_C`, input manager enabled, 1 mapping context, move and look not ignored. The fix's five steps ran without an error and changed nothing.
  - The contexts logged as `LocalUnrealParam: 00000000713B9288`, so their names were lost. The elements are wrapped and need `:get()`. Fixed in 0.19.0.
  - Slot 3 was loaded afterwards, but `ffrap_input` was not run there, so there is no normal game to compare.
  - So the lock is not in the engine's switches or the manager's `EnableInput`. The cost of leaving it: the player waits for story 1005 or skips the movie by hand, about 10 seconds. Not worth many more rounds.
- **Part C, the shadow:**
  - `spawn 2000` at (-3927, -17437), then `channel 3 0`, then `channel 4 0`. The user went on to channel 4, so channel 3 most likely did not bring the shadow back. The log cannot show the shadow, and the result was not reported.
  - `here` at (-5857, -17263): the trace now passes the spawned box and hits `Landscape_1` at z 115. The trace is on channel 3, so the channel change worked. The shadow does not depend on that channel alone.
  - The plan's step 13 could not work. At story 8000 the Pharm story box's condition `{progress:0}<7020` is false, so its collision is off (enabled 0), and a trace passes it. The step needs a save before story 7020.
- **Off-line after the round:**
  - **The shadow has its own ignore list.** `CPP_MapUnit_AirShip` has `m_ShadowDecalSphareTraceActorsToIgnore`: a sphere trace places the shadow decal, and this list holds the actors it passes through. A sphere trace can test object types, which response channels do not change. Mod 0.19.0 adds `ffrap_noland shadow`.
  - The custom channels, from `DefaultEngine.ini`: 14 Env_Train, 15 NPC, 16 Minimap, 17 DitherObject, 18 PingerPoint, 19 Pinger, 20 MinimapRecive. Channels 3 and 4 are Visibility and Camera. The profile `AirShipCanNeverLanding` ignores Pawn, Env_Train, PingerPoint and Pinger.
- **Other notes from the user:**
  - **Broken title rows:** at random and rarely, every row but ours read `<MISSING STRING TABLE ENTRY>` until a restart. **Cause, from the code:** `OrderTitleEntries` reads each label as text and writes it back as plain text. A label read before its string table has loaded gives the placeholder, and we then saved the placeholder as the label. The first check runs about half a second after the mod loads, so it was a race. Fixed in 0.19.0: the order waits until every label has its text, with the map untouched.
  - **Active Time Chats should all be marked complete.** The save has `chat.DataMap` (one row per chat, with `IsReleased` and `IsAlreadyPlayed`), `chat.NoticeQueue` and `chat.LatestNotice`. Mod 0.19.0 marks all 56 on an open world start.
- **Seen in the log:**
  - **Vision items wait for good on an open world start.** `item 8 vision 13017 x1: waits (the save owns no vision yet to copy synchro keys from)`. The story gives the first visions in Mitra, and the open world start skips that. `ffrap_visions` (0.19.0) logs the keys on a save that has visions, so the mod can write them with no entry to copy.
  - `client: world version 0.3.0` and an `ap_in.txt` dated 2026-11-06: the client was not running. The 25 items came from the old bridge file. This does not affect the results.
- **Tools added:** `dump_game structs <regex>` prints the fields of any class or struct from the usmap. `dump_game raw <path>` writes files such as the game's ini files to `dump/raw`.

**Round 38 (mod 0.19.0, 2026-11-08): the chats stay done; the shadow's ignore list gives the red shadow; the input manager looks the same in a locked game.**
- **Part A, the air start and the chats:**
  - The start worked, and none of the chats fired. `active time chats: 56 of 56 released and played (56 rows added)`, then `56 rows, 56 released, 56 played; notices [], latest None`.
  - In the chat list some entries are greyed out, because the party members they need are not in the party. That is the game's own `RequiredUnitList` and is fine.
  - The first New Game of the session went to the Earth Shrine: `ap_state.txt` had been cleared, so `openstart` was off. A fresh install does the same, so the seed should decide this.
  - Step 6 (the arrival kept over a restart) did not run: the log has one mod start. The test suite covers it.
- **Part B, the shadow: solved.** Over a spawned box the shadow was gone. `ffrap_noland shadow` brought it back, red. Landing stayed blocked. After `off` the shadow went black and landing worked.
  - The game fills the list itself: 114 entries, which are the airship, 111 no-landing boxes, `CPP_MuchaWorldSetting` and `StaticMeshActor_2`. So a box that is on the list looks exactly like one of the game's own.
- **Part C:**
  - `ffrap_visions` on a chapter 6 save: 21 visions, keys `[1001, 1002, 1003, 1006, 1004, 1005, 1007, 1008]`. These are the eight party members. Mod 0.20.0 writes them itself, so a first vision no longer waits.
  - `ffrap_input` shows `MUCHA_INPUT_MAPPING_CONTEXT_DATA`, 1 context, input enabled, in a normal game and in the locked game alike. (The name printed is the context's type, so two different contexts could still look the same.) So nothing we can read tells a locked game from a normal one. **Parked:** the cost is about 10 seconds per new game (IDEAS.md, idea 2).
- **The title rows** were fine. The race is rare and did not happen in this log (`rebuilt` on the first try), so this is not proof yet. Watch for the `has no text yet` line.
- **Seen in the log:** loading slot 1 with no session logged about 90 `check` lines. This is by design: with no seed every save counts (fake_ap.py testing). The client drops any `ap_out.txt` line that has no matching `seed` line, so nothing reaches a server.
- **Added in 0.20.0:** `UnlockVision` writes the eight keys and no longer needs an owned vision. `ffrap_noland spawn` lists its box for the shadow by itself. `shadow` adds only boxes not listed yet and logs only the entries that are not the game's own boxes.

**Round 39 (mod 0.20.0, 2026-11-08): visions were in the save but not usable; the red shadow lasts through boarding; the airship vanished after a town.**
- **Part A, the first vision:**
  - `vision 13017: ok (visionList 0 -> 1, synchro keys 8, HasVision true)`, and the same for 13128. So the grant works with no vision to copy from.
  - No vision could be equipped, and no menu showed them. Leaving the Equip screen still warned about party members with no vision. Saving and reloading did not change this.
  - In the log, `visionList 0 -> 1` a second time at 13:23:57 is from loading slot 0, the save written before the first grants. It is not a bug. The later save was slot 4.
  - **Cause, off-line:** the Equip screen shows visions only with **event flag 24** on (`DA_ActionEquipment.VisionEnableFlagIdData`). The story turns on flags 21 and 24 at Mitra (`C01_014_04`, story 1090). The warning comes from a separate check that only counts owned visions, which is why it fired.
  - The menu's other gates, from the same assets: 14 Equipment, 16 World Map, 18 Recovery, 19 Party, 26 the main menu (all already on), and **34 fast travel (off on our start)**.
- **Part B, the box over time:**
  - The shadow was red at once with no `shadow` command, and landing was blocked. Landing elsewhere and boarding again kept the red shadow and the block. So the listing lasts through boarding.
  - **Going into a town made the airship disappear** (`map 1000 -> 2170 -> 1000`). So steps 9 and 10 could not finish, and whether a spawned box lasts through a map change is still unknown.
  - **Cause, most likely, off-line:** the save has `Map.IsAlreadySpawnAirship`, and our start never set it. While the airship was being ridden it did not matter. After a map change the game has to place the airship again. `DT_MapAirShip` names `initSpawnPointId` 9000 for a first placement, and no map or landing table has a point 9000. This also fits round 34's unexplained missing airship.
  - **No key item is involved:** the airship's only condition is `{progress:0}>=4250`, and no item in the data unlocks it.
- `GameSaveData*.sav` files begin with `SVHD` and hold no readable field names, so saves can be compared only through `ffrap_snapshot`.
- **Added in 0.21.0:** the open world start turns on flags 21 and 24 and, for the `air` arrival, sets `IsAlreadySpawnAirship`. `ffrap_airship state` logs the airship's save fields.

**Round 40 (mod 0.21.0, 2026-11-08 and 09): visions work; the airship stays; a box does not last through a map change.**
- **Part A, equipping visions:** all worked, with no issues. Both visions could be equipped, battles were fine, and the equipment survived a save and reload. So flags 21 and 24 were what the Equip screen needed.
- **Part B, the airship:** `IsAlreadySpawnAirship` was the cause. The airship stayed in every case: towns (2070, 2090) and a save and reload. `ffrap_airship state` after landing read `placed true, riding false, at (-4109, -17108, 77), direction 4, island 9`, and later `island 5` over Olderion. So the game keeps the island by itself.
- **A spawned box is gone after a map change.** It had to be spawned again after each town. When spawned again it worked (red shadow, no landing). So the locks must place their boxes on every world-map load.
- **Also in the log:** `ffrap_scale` with `follow` on two saves moved the band with the party level (1 to 3 and back).
- **Off-line after the round:**
  - Each continent has its own landscape level (`Wld_<code>_landscape_BG`). Plotting the landscape tiles with every landing point and exit gave a clear map.
  - Landing point ids are not a safe guide to a continent: some are dungeon map ids (3111 is in Olderion, 2190 in Pharm), and `maps.tsv`'s island column is wrong for sanctums. Position is the safe guide.
  - The 21 rectangles in `G.CONTINENTS` place every landing point and exit in exactly one continent, except the Crystal Tower's exit (in none).
  - Event flags 1414 to 1449 are used nowhere in the game's data.
- **Added in 0.22.0: the continent locks.** `ffrap_lock on` keeps a set of boxes on the world map for every locked continent, placed again after each map change, and listed on the airship for the red shadow. A continent's lock is an event flag in the save (1420 to 1429, on means open), so an unlock stays with its save. `ffrap_lock open|close <continent|all>` writes the flag.

**Round 41 (mod 0.22.0, 2026-11-09): the locks hold everywhere; boarding after a map change crashed the game.**
- **Part A, all locked:** the shadow was red everywhere and no landing worked. `show` drew 132 boxes (111 of the game's and our 21), and the screenshots show them where they should be. No problem was reported over high mountains.
- **Part B, opening one:** `open pharm` worked within a second. Sian, the boxes coming back for the other nine and the rest worked. Then, boarding the airship to run step 9, the game crashed.
- **Part C, on foot in a lock:** closing Pharm on foot worked, and walking and battles were normal. Boarding the airship crashed the game, with the boxes visible.
- **Part D:** `ffrap_lock off` removed the locks at once.
- **The two boarding crashes are one bug** (`tools/crashstack.py`). Both read address `0x18` in a UE4SS `UObject` member call, under three Lua `pcall`s from our tick. `0x18` is an object's name field, so a null object was asked for its name. The only objects `ContinentSync` names that are not already checked are the entries of the airship's shadow list. So that list held a null entry the first time we read it on a newly boarded airship. An access violation goes straight through `pcall`. Fixed in 0.23.0: `ObjText` asks `IsValid` first. Each listing now logs how many entries are null, to confirm this.
- **The third crash, on load (07:59:03), is not from the locks.** The stack is `RemoteUnrealParam::construct` in UE4SS's `InitGameState` hook. Our mod has no such hook; among the enabled mods only FFRSLib registers one, and FFRSLib also runs `LoopAsync` timers. Round 29 showed that this kind of thread race crashes at random. It did not come back on the next start. It is not proof, but nothing from the crash on boarding could carry over: the mod keeps its boxes only in memory.
- **Boxes placed twice on the way back from a town** (07:53:20 and 07:53:23): the first set went in while the world map was still arriving. Boxes now wait for three syncs (about 3 seconds) with one controller.
- **Added in 0.23.0:** the null check, the wait, `locks: N boxes on the airship's shadow list (a -> b, k null)` in the log, and the list is taken again if its length changes.

**Round 42 (mod 0.23.0, 2026-11-09): no crashes; a save loaded in the air can land in the first seconds.**
- Every crash path ran with no crash: boarding after a town, closing a continent on foot and boarding, and save and reload.
- **The null entries are confirmed.** The first listing on a new airship often found an empty list (`0 -> 18`). A later one read `162 -> 162, 27 null` and `156 -> 156, 24 null`. So the game fills the list after the airship appears, and it holds nulls. Round 41's crash was one of those being asked for its name.
- `opened pharm` and `boxes placed for pharm` each worked within a second.
- **A gap on load:** after loading a save made in the air over a locked continent, the user could land in the first second or two. The boxes came about 2.5 seconds after the save was seen (08:14:02.6 to 08:14:05.2): the field HUD has to appear, then the sync waits to settle. A player could use this to cross any lock.
- **Added in 0.24.0:** the boxes go in from the engine's `LoadMap` post hook. That runs before the first frame of the new map, so there is no moment without them. The one-second sync stays, to repair anything that differs and to fill the airship's shadow list.

**Round 43 (mod 0.24.0, 2026-11-09): the continent locks are done on the mod side.** The user reports no issues at all with the plan's steps, including landing straight after loading a save in the air. The locks go in during the map load, from the `LoadMap` post hook.

**Added for round 44 (mod 0.25.0, world 0.4.0): a real seed.** Written off-line, and tested by the suite and ten real generations (each starting continent, shinies on and off).
- **Continent logic.** A seed starts with one continent's Unlock item. The others are in the pool and open their continents. The logic has one region per continent. Which continent a chest is on comes from position where the map exits say so (Dragon's Maw opens on Pharm, not Grandshelt), and otherwise from its table. The Crystal Tower and the goal need every unlock.
- **Places with no open world route hold filler only:** the Earth Shrine's inner part (3000), the burning castle (3020), the Imperial Residences (2113) and Fina's Psyche (3211, 3212). Found from the exits and the talk event table, not from play.
- **A starting party from the yaml.** `starting_roster`, then `starting_character_1` to `_4`, each a weighted choice. A repeat becomes someone not chosen. Everyone else is in the pool, Rain and Lasswell included.
- **What makes a non-standard start safe, from the data:** the party, join status and starter gear are all set by the skip. Rain and Lasswell are named by story events only (`OverwriteBattleParty`, chats), which this start skips. Archwitch Fina is reset by the skip and gets her first ability back when she is a starter.
- **Round 44, first look (mod 0.26.0):** the custom party started fine, but Jake was level 27. Everyone now starts at level 1 with HP and MP filled, through the game's own `SetPlayableUnitExperience`, and a member received later joins at the party's average level.
- **The seed now decides the start.** The client writes `cfg openworld 1` and `cfg party ...`. So no console commands are needed, but the client must be connected before New Game (Archipelago). `ffrap_lock off` in the same run still wins over the seed, for testing; an `off` saved from an earlier run does not.

**Round 44 (mods 0.25.0 and 0.26.0, world 0.4.0, 2026-11-09): the first real seed. Continent logic, the custom party and level 1 starts work; story state still gets in the way.**
- **Worked:** Jake and Archwitch Fina as the party, level 1 starts with sensible HP, Grandshelt open and the rest locked, an Unlock opening Gronoa, visions, chests, and `follow` scaling.
- **The Earth Shrine would not let the party leave.** `C01_Dng01Gra43_NoEntry_01` holds while flag 102 is off. Flag 102 comes from the event `C01_010_02`. Fixed in 0.27.0.
- **Other story no-entry zones that are active on this start (from `gimmicks.tsv`, not yet seen in play):** Nameless Ruins (3180, flag 520, a barrier sidequest), Sanctissimus Shrine (3250, flags 617 to 620), Olderion city (2070, story 3130 and up). Round 45 can look at them if the player reaches them.
- **Fast travel did not work.** `Tutorial_FastTravel` sets flags 1180, 13 and 34, and 34 is what the Map screen checks. Fixed in 0.27.0.
- **Crash entering the airship interior** (map 20001, during the sidequest Last Respite). The stack is one `pcall` deep under UE4SS's `process_simple_actions`, reading a stale object. Our mod uses timers from `LoopInGameThreadWithDelay`, not `ExecuteInGameThread`, so this is another mod's callback. FFRSLib's `RegisterLoadMapPostHook` is the best fit: it keeps the world and uses it 1.5 seconds later, under one `pcall`, and the crash came about 2 seconds after the map change. A quest that changes map twice would leave it a dead world. Not proven: round 45 tries the same thing with FFRSLib off.
- **Rain, received from the pool, got no EXP, and gear on her did not count as equipped.** `AddUnit` adds a unit to the party list and leaves `JoinStatus` at NotJoin. The starters go through the skip, which sets it. Fixed in 0.27.0: every join sets `JoinStatus` 0, `IsUsable`, and puts the unit's own gear in the bag. Saves from this round keep the problem.
- **The save slot showed level 1.** The slot's `PlayLevel` appears to be Rain's level (the user's reading; party was level 10). While she has not joined, 0.27.0 keeps her level at the party's.
- **Walking between continents crosses a lock:** Grandshelt to Lanzelt on foot. Not urgent. The user suggests a gate, or removing the bridges if that is possible.
- The Earth Shrine's inner part (3000) was opened in play, so world 0.4.1 takes it off the filler-only list.
- Enemy scaling with `follow` still works in a seed.

**Round 45 (mod 0.27.0, world 0.4.1, 2026-11-09): new seeds; the fixes held, and more story state turned up.**
- Rain and Fina, received from the pool, joined and levelled up with the party (the log shows `1002:6 1001:6`). The airship interior did not crash in three visits. Last Respite was not tried again.
- **The moogle's Vision Enhancement screen has no way out with no vision owned** (the game was restarted). It opens from three talk events, all `BP_VisionUpgradeEntry`. Mod 0.28.0 makes those rows do nothing until the first vision arrives.
- **Tutorials:** the user wants them all off. Every `Tutorial_` row turns on one "seen" flag, in 1160 to 1199 and 1217 to 1229, and tutorials in battles and on maps test that flag. Mod 0.28.0 turns them all on. A few are chained from story events with no test, but those events do not run on this start.
- **Staggering did not work.** Flag 25 is set in `C01_008_02`, the Earth Shrine boss, where the story teaches it. The game's `Setup` start row has it on. Fixed in 0.28.0.
- **Fina could not summon.** `C01_037_01_Choice_After`, after Siren, sets flags 28 and 90. Flag 28 is the summoning, set in 0.28.0. Flag 90 is Siren herself: the other espers have 91 to 98, set when you earn them. Her fight is a story event, so world 0.4.2 makes "Siren (Esper)" an item. A fight on the map is for later, with the other story bosses.
- **Chests with Magicite were not locations.** 17 of the 21 kept chests hold it. World 0.4.2 shuffles those, and the mod blanks them. Resonance Stone and Adamantite stay.
- Twice `chest pop-up ...: no chest pop-up on screen` was logged (chests 2020:0 and 2020:1), so those two kept the game's own text. Nothing else went wrong with them.

**Next, as the user asked:** replace what shinies give, and make the vision crystals into checks that skip the summoning scene (IDEAS.md, idea 23).

**Round 46 (mod 0.28.0, world 0.4.2, 2026-11-09): tutorials, staggering, the moogle and Magicite chests work; Siren did not appear.**
- **Worked:** no tutorials except the opening's, before the first autosave. Staggering works. The moogle's menu stays shut with no vision and opens with one. The Siren's Tower Magicite chest worked as a check.
- **Spare gear on join:** a member who joins keeps their gear on and also got a copy in the bag. The bag copy came from 0.27.0's `FinishJoin`; the earlier equip problem was `JoinStatus`. Removed in 0.29.0.
- **Siren:** received as an item, flag 90 on, and not in the summon menu; Ifrit, earned in play, was. Found off-line: an esper is an ability. The event rows' `AbilitySettings` add it to both Finas (`AddAbilities [6, 430980]`, `AddCommandAbilities [6]` for units 1003 and 1006, in `C01_037_01`). 6 is the summon command and 430980 is Siren. As the user suggested, 0.29.0 gives her to both Finas on an open world start, and the item is gone (world 0.5.0).
- **Added in 0.29.0, world 0.5.0, not yet played:**
  - **Shinies:** a shiny that is a location now gives 1 gil, like a blanked chest. Its `m_ItemId`, `m_ItemNum` and `m_Money` are rewritten on the actor, before the map settles. Only with `include_shinies` (cfg `shinies`).
  - **Crystals:** the 16 sanctum crystals are locations with `include_crystals` (cfg `crystals`). Each opening row (`Int_LegendEV_NN_01`, `_01_Short`) jumps to `_07`, and `_07` keeps its flags and gives nothing. All three are set to Blueprint rows with no Blueprint, which should play nothing. The flag is the check. Not proven: that an empty Blueprint row still applies its `OnFlagList`.
  - The other 10 visions come from sidequests and one boss (`Str_LegendEV_07_Boss`), and still hand out their own.
- **Added in 0.30.0, world 0.6.0, not yet played:** the 99 shinies holding a Tablet Shard are locations with `include_tablet_shards` (cfg `shards`), and the shards are in the pool. Their continent comes from the map's exits, else from its code (`01Gra_02`). Airship and common maps count as open from the start.

**Round 47 (mod 0.29.0, world 0.5.0, 2026-11-09): crystals, shinies, Siren and joins all worked.**
- **Crystals worked as designed:** the scene was skipped, the flag set, and the check went out (`check crystal:10202`). So a Blueprint row with no Blueprint is a no-op that still applies its `OnFlagList`.
- **Shinies** gave 1 gil. **Siren** was in the menu for both Finas. **New members** kept their gear with no copy.
- **Asked for:** shinies should show the Archipelago item in the pop-up, as chests do. Added in 0.31.0: a shiny is scanned when a pop-up opens, and rewrites it the same way. Off-line, `DT_DialogBox_Item` shows the two "You obtained" messages are rows of the same dialog table, so a shiny should use the box the chest code knows. Not yet seen in play. If the game marks a shiny as taken only after its box closes, the text will not change, and step 1 below will show it.
- **MRP was not scaled.** A later continent gave far more. It is not on the enemy: it is `ap` in `DT_BattleGroup`, one value per battle. Mod 0.31.0 scales it from the battle's enemies' average level, on a curve fitted to the shipped groups (459 groups without a boss, r2 0.70). A level 45 battle at party level 3 gives about 6% of its usual MRP.

**Round 48 (mod 0.31.0, world 0.6.0, 2026-11-09): a clean multiworld session. One trap left, at the moogle.**
- **No crashes or other issues** in a 40-minute session over 3 continents, in a multiworld with an automated second slot. Three seeds were started in the log.
- **Shiny pop-ups work.** World-map, town and dungeon shinies logged `chest pop-up for shiny:...: text set, item line hidden`. One check had no pop-up line (`shiny:1000:189`). The timing question from round 47 is closed: the game marks a shiny as taken while its box is up.
- **MRP scaling runs** (`MRP changed in 470 battle groups` at party level 1). The user reported no problem with it.
- **Crystals, Unlock items, party starts and the reload** all behaved. Loading slot 2 rolled the applied items back from 36 to 34 and gave items 34 and 35 again, as designed.
- **The moogle's Vision Enhancement screen would not close** with 2 visions and no usable Magicite. It closed once the player held a Magicite Shard. The user asked if a story tutorial is behind it.
  - **Found off-line:** `WBP_VisionUpgradeLayout:IsClosable` and the list layout's `IsClosable` return false unless the native `CPP_BFL_VisionUpgrade:IsVisionUpgrade` returns true. The layout's `Handle_SyncActionGuide` calls it too. The function's body is native, so what it tests is not known. Play suggests "can the player enhance a vision now", or a tutorial lock of that kind.
  - **Upgrade costs:** `DT_VisionUpgradeItemData` needs item 25000 (Magicite Shard) for level 1, 25001 (Magicite) for level 2, 25002 (Magicite Cryst) for level 3. So a new vision cannot use a Cryst. The two seeds played in the log each gave a Cryst and no Shard.
  - **Fix, mod 0.32.0:** a post hook on `IsVisionUpgrade` answers true in a seed. Not yet seen in play. The hook logs the game's own answer whenever it changes, so round 49 also shows what the function really tests.
- **Noted, not a problem yet:** the airship's shadow list grows while the player picks up world-map shinies (`130 -> 154 -> 178 ...`), and the new entries are null. A map change resets it. The mod's list code asks `IsValid` first, so nulls are safe for it.
- **Tool added:** `DUMP_BYTECODE=1 dotnet run --project tools/dump_game -- assets <path>` also writes each Blueprint function's code, which is how `IsClosable` was read.

**Before round 49 was played (2026-11-09):** the user moved enemy scaling out of the yaml, as it suits in-game sliders better (IDEAS.md, idea 18). The default for a seed is now party sync with follow, HP and power at 75%, bosses too.

**Round 49, first try (mod 0.35.0, world 0.8.0, 2026-11-09): the boss test ran the old revisit.**
- **The seed's scaling started by itself:** `clamp -1 3, hp 75%, attack 75%, magic 75%, with bosses`, with `MRP changed in 598 battle groups`, and it followed the party to level 3.
- **The shard counter works:** `Received Tablet Shard (1/50) from Rat`.
- **The boss test armed without errors:** group 9013's own events were read (start -1, win `C01_037_01`), and 64 crystal rows, 2 fight rows, 2 win rows and the group were written. Two of each because the composite table and its parent table both hold the rows.
- **But touching the crystal asked to revisit the vision.** The player was in map 10231, the Sanctum of Cecil: the inner room of a crystal already claimed (10211). A claimed crystal runs `Int_LegendEV_Retry_Start_04_01`, which the test did not change. Mod 0.35.1 changes its "yes" row too.

**Round 49, second try (mod 0.35.1, 2026-11-09): "yes" did nothing.** The test armed (96 crystal rows), the vanilla revisit no longer played, but no fight started, and touching the crystal again asked again. The guess, and the change in mod 0.35.2, are in IDEAS.md (idea 25). Also found while looking: FFRS_QoL is installed, and it writes the same MRP field as our scaling (idea 18).

**Round 49, third try (mod 0.35.2, 2026-11-09): still no fight.** The log shows the test armed and the `Encount` hook in place, but no `the game asked for a battle` line. So the chain stops before any battle is asked for, or event battles start some other way. Mod 0.35.3 adds a watcher to find out (IDEAS.md, idea 25).

**Round 49, fourth try (mod 0.35.4, world 0.8.1, 2026-11-10): no fight, even with the row's own group.** Group 9957 (the Twelve Arms fight the test borrows) failed like 9013, so the problem is the borrowed row, not the boss. The watcher hooked 29 functions with no crash. A normal random battle showed only as a move to map 20001; it never called `CPP_MapManager:Encount`. Around the crystal only `CPP_TalkEventManager:OnFinishFade` ran. So hooks do not see the game's event and battle code. Mod 0.36.0 tries chests as the trigger instead (IDEAS.md, idea 25). Also seen: the shard counter, the seed's scaling and the shiny pop-ups all still work on world 0.8.1.

**Round 49, fifth try (mod 0.36.1, world 0.8.1, 2026-11-10): the pedestal started Siren.**
- **The sword pedestal works as a boss trigger.** With 9957 it was the sword fight, and with 9013 it was **Siren**, on her own stage. Both wins logged `boss test: WIN seen`. A loss gave the normal game over: Retry, Load or Return to Title.
- **Both wins ended on a black screen**, and the game had to be closed. The after-win row was a Blueprint row with no Blueprint; the game's own after-win rows are all Sequence rows. Mod 0.36.2 changes that (IDEAS.md, idea 25).
- **`ffrap_scale` by hand still wins over the seed:** the user set `hp 200 power 200` to lose a fight on purpose.
- **A crash, on an older mod (0.35.x), leaving the Rugged Mountain cave in Gronoa to the west.** `tools/crashstack.py` shows an access violation in UE4SS's `FName::ToString`, called from a Lua game-thread tick (`process_simple_actions`) through a UObject handle's metamethod. So a tick asked an object for its name after the object was freed. A map load frees the old map's objects, and `G.Live` caches the map manager, which is asked every tick. Mod 0.36.2 forgets cached objects in the `LoadMap` post hook. Not proven to be the cause; if it happens again, send `UE4SS.log` too, so the last lines show what the tick was doing.

**Round 49, sixth try (mod 0.36.2, world 0.8.1, 2026-11-10): a boss from the pedestal works end to end, and a chest starts one.**
- **Pedestal, default win row:** Siren, a win, the sword fight's victory scene (it says the weapon was upgraded, though no item was given), and back in the Chamber. `boss test: WIN seen`.
- **Chest, `quiet`:** a closed chest in map 3050 started Siren. The chest's check went out (`check chest:3050:2`), but its pop-up was missed, as the battle came instead. After the win the screen stayed black. `quiet` used `choice_cancel`, a Sequence row with no sequence. So an after-win row needs a real sequence. Mod 0.37.0 makes `quiet` use the magic pots' short after-win scene.
- **Other answers:** the shard counter counts up in the item feed (no seed finished yet). The moogle's Vision Enhancement screen shows its close button; not yet seen with no Magicite Shard at all.
- **Scaling:** 75% felt good early, but enemies got far too easy from about party level 20, and bosses were too easy all along. The user wants bosses on their own setting, at 100% by default, and to be a real gate. Mod 0.37.0 ramps enemies and gives bosses their own band (docs/open_world.md, section 5).

**Round 50 (mod 0.38.0, world 0.9.0, 2026-11-10): settings work; the Options screen draws our rows.**
- **Settings by console worked:** EXP, MRP, encounters off and on, and the encounter rate all did what they say. The log shows 3 rate rows and 64 to 84 map rows in 13 tables written.
- **The Options probe worked:** "Archipelago test switch" and "Archipelago test slider" showed at the end of the Gameplay tab, in the game's style. No crash.
- **Artifacts:** the sync ran (`artifacts: added to the artifact list: 30000, 30001, ...`), but there is still no Artifacts tab, and the Cuff Links in the bag (x2) cannot be used. On a new game the bag already holds five artifacts before any item: bonus items, so the second Cuff Links came from the seed. The Items screen has no Artifacts tab in its tab list at all (IDEAS.md, idea 26).
- **A trapped chest in a town did not start a fight**, with either win row. Round 49's worked in a dungeon (IDEAS.md, idea 25).
- **The ramp shows in the log:** party level 31 gave "enemies centre 28 (90%), power 100%"; level 7 gave 81% and 78%. The user will judge the feel over a longer game.

**Round 51 (mod 0.39.0, world 0.9.0, 2026-11-10): rows show, values do not arrive; the Cuff Links can be turned on.**
- **Options rows:** `ffrap_menu add` put the six rows in, and they could be changed and applied. But EXP, gil and MRP at 10 gave normal rewards, and the log has no `settings: from the Options screen` line. So the values never reached the mod (IDEAS.md, idea 18).
- **Artifacts:** `ffrap_artifact 30010 on` showed chests on the mini-map. `off` did not take them away, even after a map change. The user found the game's own switch: the Magitek Airship Passkey, a key item with OFF/ON in the Items screen. Artifacts have no icon and show only in the All tab. The Chocobo Saddle-Bike looks unused in the main game (IDEAS.md, idea 26).
- **A trapped chest in a dungeon** (map 3000) started Siren. The user lost, so the after-win scene is still unseen.

**Round 52 (mod 0.39.1, world 0.9.0, 2026-11-10): a chest boss works end to end.**
- **Chest boss:** in a dungeon (map 3000), `ffrap_bossfight 9013 quiet` and a closed chest gave Siren, a win (`boss test: WIN seen`), and the field again.
- **Menu values:** `ffrap_menu dump` showed our six values pending while Options was open, then none after Apply, and none in the option save (97 entries). The game only updates entries it already has (IDEAS.md, idea 18).
- **Artifact switches:** 19 behaviour entries went in, but no switch showed; the artifacts stay greyed out in the All tab. The passkey shows its switch there too, so being a key item seems to be what matters (IDEAS.md, idea 26).

**Round 53 (mod 0.39.2, world 0.9.0, 2026-11-10): the settings menu works.**
- **Menu:** `ffrap_menu add` seeded 6 entries. The rows opened with the current settings; setting EXP, gil and MRP to 10 and the rate to 2 applied at once (`settings: from the Options screen: ...`), and the values were there in the next session (`0 option save entries added`).
- **Passkey:** switching it in the Items screen wrote `29520 on`, then `29520 off`, in the artifact list.
- **Cuff Links:** off, then a load, left the chest icons up. But there was no save between the two, so the load brought the Cuff Links back on. And `zzz_TreasureMinimap_P` in `Paks/~mods` may draw the icons by itself (IDEAS.md, idea 26).

**Round 54 (mod 0.40.0, world 0.9.0, 2026-11-10): the menu goes in by itself; the Cuff Links do nothing so far.**
- **Menu:** with no command, the AP rows were in Options with the values set earlier (`menu: rows added to the Options screen; ... 6 option save entries added`, then `settings: from the Options screen: ... exp 10.0`).
- **Cuff Links:** with `zzz_TreasureMinimap_P` moved out of `Paks/~mods`, the chest icons went away and did not come back with the Cuff Links on, nor after `ffrap_artifact table` and map changes. So the icons were the pak mod's (IDEAS.md, idea 26).
- **Passkey:** switching it on changes the airship as soon as the menu closes.

**Round 55 (mod 0.40.1, world 0.9.0, 2026-11-11): artifacts are parked.**
- **Mini-map:** one mini-map view model, its artifact map empty before and after the passkey switch. `ThiefCuffs` set on in it showed no chest icons, also after a map change.
- **TreasureMinimap:** off-line, the pak changes three mini-map and world-map data assets only, to show chest, exit and "check" icons the game hides (IDEAS.md, ideas 26 and 27).
- **Decided:** artifacts are left out for now, the passkey too. World 0.10.0 and mod 0.41.0 take them out.

**Round 56 (mod 0.42.0, world 0.11.0, 2026-11-11): the palace logic and the shard goal work.**
- **Oblivion Palace:** with 4 shards from Archipelago, one chest opened in game, and Universal Tracker showed chest 1 in logic. At 6 shards the tracker showed the second, and it opened.
- **Shard goal:** reached, the first time it was played to the end.
- **Research Center Ruins (map 3220):** the level 1 card is shiny 32, the level 2 card (33) is behind the level 1 door, and the level 3 card (37) is behind the level 2 door. The level 3 door leads to the White Jade Stone area, with a boss in vanilla.
- **Scaling strength:** the row works, and the difference shows.
- **Menu:** the AP rows did not stay; the user typed `ffrap_menu add` every time. With the rows always there, the user wants the settings on any save again.
- **From the log** (sent after the round):
  - The rows went in at each save load (`menu: rows added ... 7 option save entries added`), and 50 seconds later `ffrap_menu add` found the table with 15 rows again: the game had loaded it again. That is what mod 0.43.0's check every tick is for.
  - The palace turn-in takes the shards you hold: at the first chest the bag went from 4 shards to 0 (the next shard was `held 0 -> 1`). Each step counts the shards turned in so far, so the logic's count of shards received matches.
  - Research Center Ruins, in the order played: card 1 (shiny 32), shard 34, chests 0 and 1, shard 36, chest 3, card 2 (33), chests 5 and 2, shard 35, chest 4, card 3 (37). That is `data/gates.tsv` exactly.
  - The key card pickups are already reported as checks (`check shiny:3220:32`); they are not locations yet.
  - At the goal, the server sent the rest of the player's items (about 350) in 37 seconds, with no trouble. The shard count reads past the goal, such as `Tablet Shard (99/20)`.
  - The airship's shadow list gains 14 null entries each time the player lands on the world map and boards again (`126 -> 210, 84 null` over six landings). No crash or slowdown seen. To look at (open_world.md, section 4).

**Round 57 (mod 0.44.0, world 0.13.0, 2026-11-11): the lock works; the goal came too early.**
- **Menu:** the AP rows were there every time, at the title too.
- **Chocobo:** given on the new seed (`chocobo: saddle given (ok, held 0 -> 1)`), and it works.
- **Chest icons:** shown and kept after map changes (`chest icons on: 3 fields written`). The user asks for more: hide an icon once its chest is open, and mark shinies and shards, as FFRS_QoL does (IDEAS.md, idea 27). The old pak mods moved out of `~mods` were probably overwritten by FFRS_QoL anyway.
- **Research Center Ruins:** not tested; next round.
- **Final boss lock:** `sealed (characters 2/4, visions 0/8)`, the notice showed near the climb, and the prompt stayed away. After the counts came in, `open (characters 6/4, visions 10/8)` and the climb worked.
- **Goal:** sent at story 8050, which is after the first Sol fight and before the last floor. More fights and scenes come after it. The story went 8050 -> 9000 at the "Fin" screen, then 9000 -> 8040 (the staff roll's row sets it back). The user would rather have the win over Sol (Rain alone) as the goal, or 9000.
- **From the log:**
  - `final boss lock: the last climb's trigger was not found (nearest trigger 57538 away)` alternated with `sealed` all through the tower: the trigger is loaded only near the climb. It was sealed again each time it came back.
  - `menu: rows added` came every few seconds to a minute: the game loads the Options table again all the time. The rows were always back in time.
  - The airship's shadow list gained 23 nulls per landing this time (`134 -> 249, 115 null` over five landings).
- **Scratchpad:** Mobliz Shipyard (maps 3060 to 3062): two of three elevators do not work, so chests 1 and 3 and shards 71 and 79 cannot be reached, with a boss there too, it seems. Mt. Thunderclap: the Liquid Thunder symbol on the map starts a boss battle when touched, a model for boss checks (screenshot in `.reference`).

**Round 58 (mod 0.46.0, world 0.15.0, 2026-11-11): the final win is the goal; map markers are left to other mods.**
- **Goal:** `the last battle is won (battle group 9056, flag 40 off)`, then `Goal complete!` right after Rain beat Sol, before the ending's scenes. Story 8050 alone did not send it.
- **Final boss lock:** sealed at visions 8 to 11 of 12, open at 12 of 12.
- **Research Center Ruins:** the logic matches the game.
- **Chest Radar:** the icons showed only on maps loaded after it arrived; a map already drawn kept none until the next map change. Opened chests kept their icons, and there are no shiny or shard markers as FFRS_QoL has. The user chose to leave map markers to other mods, so world 0.16.0 and mod 0.47.0 take the feature out.
- **Quieter log:** `menu: rows added` showed once, and the tower's "trigger was not found" once per visit.
- **Mobliz Shipyard:** `ffrap_inspect` showed elevator 75 with `m_GimmickCondition 1` (deactivated). Off-line, the level (`Dng_04Dir_41_02_GD`) has four elevators: 72 and 74 active, 73 and 75 deactivated. A five-lever puzzle (the right lever is D) turns 73 on in chapter 2; its levers start deactivated too. Nothing in the level turns 75 on. A wrong lever starts a fight (`C02_Moburizu_Switch_Fail_Encount`), maybe the boss the user expected there.

**Round 59 (mod 0.47.0, world 0.16.0, 2026-11-11): one elevator still cannot be reached; bosses come next.**
- **Mobliz Shipyard:** the log has `shipyard: 2 stopped elevators turned on`. The middle elevator works once a keypad to its right is touched. That may have worked before the mod's change. The right elevator is on too (a switch above it, reached with the middle elevator), but it stands at the bottom and nothing at the top calls it. So the chests and shards past it are still out of reach. A lead from `ffrap_inspect`: the elevator's Blueprint has `CallSwitch(InArg, Direction)` and `m_IsCallSwitch`. Next: read that Blueprint's code off-line.
- **FFRS_QoL's map markers:** FFRS_QoL alone showed none. With the TreasureMinimap paks beside it they work: the paks draw the markers, and FFRS_QoL takes a marker away once its chest is found. Both run fine with this mod. Rounds 54 to 58 looked at each one alone, which is why neither seemed to do the whole job.
- **Cave masters:** all there on the open world start. The fights and their own rewards work.
- **Liquid Thunder** stands on Mt. Thunderclap and starts its fight (the scratchpad).
- **A live trigger's events can be read.** `ffrap_inspect CPP_MapGimmick_EventTrigger` on Mt. Thunderclap gave Ramuh's trigger: `m_EventList[0].Condition` is `{progress:12}==0&!{flag:12}|{progress:12}==10&!{flag:12}` and `EventId` is `Summon620_Ramuh_02`. The class has `SetEventList`, `SetEvent`, `GetEventList`, `PlayEvent` and `FindMatchEventByEventList`. This is what bringing the story bosses back needs (docs/bosses.md).
- **The user's choices for bosses:** a story boss gives a locked Crystal Fragment and no shuffled item. A cave master gives a shuffled item. Espers are open: fragments, their own kind of fragment, or left as they are. The user will ask players.
- **From the log:** `client: world version 0.15.0`. The 0.16.0 apworld was not the one in use.
- **Found off-line: the generation tests had not been running.** `python -m unittest worlds.ff_resonance.test` loads only the package, so `run_all.py` ran 6 empty tests and printed ok. 12 tests had gone stale since the location options became on by default. The runner now names `test_generation`, and the tests are fixed.

**Round 60 (mod 0.48.0, world 0.17.0, 2026-11-11): the bosses work as locations.**
- **Cave masters:** Shoggoth's fight starts and ends well, and the win sends the check (`check boss:9080`, then the item). No pop-up comes up, as the win row has no reward left. The user wants the reward pop-up back, saying what the boss held, as a chest's does.
- **Liquid Thunder:** `check boss:9083`, then `Received Crystal Fragment (1/1)`.
- **Sanctissimus Shrine:** all six fights are there and each gives its fragment (2 to 7). No `story` line with 6123 after Archaeoaevis.
- **Dragon's Maw:** Intangir and the Rogue Magitek Weapon are there, and both send their checks.
- **Whirlpool Hollow:** open from the start with only the airship. Sephiroth could not be beaten at party level 28: every hit did 0 damage, even with `ffrap_scale` at 1% HP, attack and magic. Scaling writes level, HP, attack and magic, not defence. So his check and his row without the vision are still not seen.
- **The tower's notice** was not tried.
- **The chest pop-up's text is slower than it was:** a second or two at times. From the log: the first pop-up on each map takes 0.5 s after the check, the later ones none. Round 49 made a map load forget the cached message widget, and the fast check needs that widget.
- **"A few shinies gave no Archipelago item."** The log has five checks with no item after them. Four are in `KEPT_VANILLA` (`chest:3230:2`, `chest:3260:3`, `shiny:1000:4`, `shiny:1000:189`): they keep the game's own item and are not locations. `shiny:3260:1` is in no table (`field_items.tsv` has only 7 and 8 on map 3260). The two shinies hold a Magicite Shard in `field_items.tsv`, which looks wrong for a kept spot: to look at.
- **FFRS_QoL's rates won over ours.** Its code writes the three difficulty rows every 3 seconds. Ours wrote them every 5 seconds, so its values were in use most of the time. It writes the map tables' encounter fields when its config changes, and ours wrote them only on a map change.
- **The user asks for:** the encounter slider from 0.5 to 3 in steps of 0.5, and a yaml option, on by default, that makes the bosses with shuffled items priority locations.
- **Also in the log:** `menu: DT_OP_GameSetting could not be loaded`, twice, in battles on map 10218. It came back by itself.

**Round 61 (mod 0.49.0, world 0.18.0, 2026-11-11): passed.**
- Cave master reward pop-up worked with the 1-Potion stand-in and showed the Archipelago item text.
- Chest pop-up speed is back to immediate on map changes.
- Rates won over FFRS_QoL.
- The encounter rate slider (0.5x to 3x in 0.5 steps) worked as intended.
- Cave masters and Dragon's Maw bosses held priority items (`priority_bosses`).
- Crystal Tower notice ("Crystal Fragments x/y") was deferred to the next round.

**Round 62 (mod 0.50.0, world 0.19.0, 2026-11-11): first report, The Hunger.**
- The Hunger's door in Kolobos Ruins (map 3040) starts the fight.
- **The fight was easy.** The game files put The Hunger (unit 113) and the cave masters in the Enemy category, not Boss. So the mod scaled them as plain enemies: the enemies' band, below the party's level, at 75% power. `scale.txt` had it at level 6 with 1236 HP. It ships at level 9 with about 2500 HP.
- **The win gave no EXP.** The Hunger ships with 0 EXP (`scale.txt`: `113 The Hunger ... EXP 0`). Scaling keeps a 0 at 0.
- **The fight started again after each win, with no way out but loading a save.** Every `story boss` line says `won false`, so flag 1241 never came on. The log has no `story boss` line from 21:23:25 to the reload at 21:25:06, so the field did not come back between the fights. The door's trigger fired again as the party came back from the battle, before the win row could run.
- **Two items came out of a battle at x 0:** Ruby Fragment (20030) and Hoodwink Garb (11024) were in the bag, each at x 0. The user thinks they came from another player during a battle. The log was lost to a restart. The mod gave items whenever a save was loaded, battles included. The likely cause: the battle keeps its own copy of the bag and writes it back as it ends, so the count went back to 0 and only the entry stayed.
- The rest of the round 62 plan was not tried yet. It is in the round 63 plan.

**Changed after round 62 (mod 0.51.0 to 0.52.0, world unchanged):**
- 0.52.0: the user found scaling too easy all round. Each strength moved up one step, and a harder one was added. Casual is the old Normal, Normal (the default) the old Expert, and Expert a step past it. The names were Easy, Standard and Hard on a 1 to 3 slider, as every radio button table in the game is in use. The slider's label ran past its box, so 0.52.1 has the copied Difficulty row back, with the game's names.
- 0.52.1: bosses on Normal still melted. On Normal and Expert their level and power ramp from 10 points over 0.52.0's at party level 5 to 20 points over at 25. Numbers in docs/open_world.md, section 5.
- 0.51.1: received items go in only while the field is on screen. In a battle, a scene or a menu they wait, and the status says `waiting: not on the field`.
- A unit in a boss location's battle group (`G.BOSSES`) is scaled as a boss, whatever its category. That is the boss band at 100% power. This moves the cave masters to the boss band too.
- While scaling is on, a boss unit with 0 EXP gets a story boss's EXP for its level. Mom Bomb (level 14) and Liquid Thunder (level 13) both ship with about 1350, so The Hunger gets about 500 at level 6.
- The three story boss fights (Belmodar, The Hunger, Mom Bomb) also need flag 1441. The mod turns it on after the field has been up for about 2 seconds on a story boss map, and off as soon as the field goes (a battle, a scene, a menu). So the party coming back from the fight cannot set it off again before the win row runs.
- Scaling "off" now puts boss rows back too. Before, the seed's own "off" left them scaled.

**Round 63 (mod 0.52.1 to 0.52.2, world 0.19.0, 2026-11-12): passed, with three bugs and two crashes.**
- During the round, mod 0.52.2: Belmodar with a low-level Rain and Lasswell felt good on the game's Normal with our Normal, and on Expert with Expert. A level 8 party on Normal met level 5 enemies, "like fighting air". The enemies' band was 2 under and 2 over a centre of 7. It is now 1 under the centre, and 1, 3 or 5 over it on Casual, Normal and Expert. The bosses' band is unchanged. The Arena's Brawler, Gladiator and Champion fights are scaled as bosses.
- **Scaling (0.52.2) feels better.** It pushes the player to need the right members and visions for a boss, which is the natural gate the user wants. Bosses need logic of their own now (IDEAS.md, idea 29).
- The Hunger worked. Cave masters worked, and their scaling feels good.
- Nameless Ruins (Liquid Flame, Iron Giant) and Mom Bomb worked, but were too hard for the party and gear the seed had given. The user raised the party's level by hand to finish them. Belmodar worked and felt good.
- The Crystal Tower notice worked. Items received in a battle came after it, with the right counts.
- **Universal Tracker showed fights in logic that could not be won** without more members, visions or gear. Cave masters are priority locations, so progression can sit behind them. IDEAS.md, idea 29.
- **Town of Felicitas Shards 8 and 9 did not send when picked up.** The log has `check shiny:2040:1` on the first visit, which is no location: the live shard read id 1, not the level's 8 or 9. `seen.tsv` has Felicitas medals with ids 0 and 1, and so have the Research Center Ruins and map 3260. On the next visit both `shiny:2040:8` and `shiny:2040:9` came at once, 3 seconds in: the save had them as taken under their real ids. Why the live ids differ is not known.
- **The Research Center Ruins' Tablet Shards (34 to 36) never sent.** Same cause: the log has `check shiny:3220:1`, and 34 to 36 never came.
- **Town of Mitra Chest 3 (`chest:2000:2`) may be out of reach.** The box is at (-657, 13160), far from the town's other four. It is near the same-map doors 9 and 17 (ground floor) and 6 and 21 (upper floors). Those are the exits of an inside room with 3 floors. By the door points, its ground floor door in town is door 22 at (345, 2412) or door 8 at (800, 2462). This is a guess from door ids. It is not seen in game.
- **The Warrior of Light's, Cloud's and Tidus's sanctums were in logic on the wrong continents.** The world took a sanctum's continent from the airship landing point with the sanctum's id, and those ids do not match the sanctums. The door on the world map has the real destinations in `mTransitionDataList`. By the doors: the Warrior of Light (10203) and Cloud (10208) are on Lanzelt, Tidus (10200) on Olderion, Terra (10201) on Kolobos, Noctis (10202) and Zidane (10206) on Dirnado. The log agrees: with only Dirnado newly open, the user entered 10207, 10202 and 10206 within two minutes, and 10201 just after Felicitas.
- **Two crashes, both about 1 h 48 min into a session.** Both are an access violation in UE4SS's handling of a UObject from Lua: an object the engine had already freed.
  - Fast travel to Gaberada with the Iron Splitter quest on (`UECC-...7BC458BB`, 10:08). The Lua ran from a game-thread timer (`LoopInGameThreadWithDelay`), three `pcall`s deep. Our tick (`tick`, `pcall(locksTick)`, `Alive`) has that shape, and so do FFRS_QoL's ticks. The log ends 7 seconds after the world map came back up. Not known which mod it was.
  - Going to the airship's deck (`UECC-...D8B3077E`, 11:57). This Lua ran from an `ExecuteInGameThread` callback, one `pcall` deep, 1 to 2 seconds after map 20002 loaded. This mod does not use `ExecuteInGameThread`. ModSettings does: on each new `WBP_ModSettingsHint`, it queues callbacks at 50, 200, 800 and 2000 ms that call `hint:IsValid()` in a `pcall`. A map load in that time frees the hint, and `IsValid` on a freed object crashes (this mod's round 49 lesson). So the deck crash is most likely ModSettings.

**Changed after round 63 (mod 0.52.3, world 0.19.1):**
- A scouted shiny on the current map is also asked of the save by its own id, each scan. So a pick-up sends its check even when the live actor reads another id. The pop-up may not show for those, as the check comes from the save.
- `gen_from_dump.py` writes each door's destination list in a new `destinations` column of `transitions.tsv`. The world uses it for the continents of maps behind the world map, and a sanctum takes the continent of its door. Six sanctums moved: Tidus to Olderion, Terra to Kolobos, Noctis and Zidane to Dirnado, the Warrior of Light and Cloud to Lanzelt. Sephiroth's boss (Whirlpool Hollow) moved from "Open" to Lanzelt, as its door is in the Lanzelt box.

**Round 64 (mod 0.52.3, world 0.19.1, 2026-11-12): passed, with one bug.**
- The Felicitas shards sent on a new seed. The round 63 save was not tried again.
- Sanctum logic in Universal Tracker is right now.
- Mitra Chest 3 is in reach. It was where the plan said.
- The Arena's Brawler fights feel good as bosses.
- No crashes.
- **Four Earth Shrine chests were sent with nothing opened.** On the first visit to map 3000, `chest:3000:1`, `3`, `4` and `6` were sent together, 3 seconds after the map loaded. That is when its chests came into view. No pop-up showed. The user then opened them, and nothing was sent, because they were sent already. Universal Tracker no longer listed them, so they looked like they were not in the world. They are: the world has all 8 Earth Shrine chests, and the pool always has one item per location, filled up with filler (`items.create_all_items`). The ninth row, `Dng_01Gra_40_0`, has no box in the level.
  - The trigger was most likely the mod asking the save (`IsOpenTreasureBox(3000, m_UniqueId)`). The game itself saw the chests as closed, as the user could open them.
  - All four are `BP_MapGimmick_TreasureBox_C`. The two sent normally (2 and 5) are `TreasureBox002_C`.
  - Each of the four has the uniqueId (4, 5, 6, 9) of a shiny picked up earlier in the seed, on other maps. Round 63 had one case of the same kind: `chest:3050:3` (uid 26) after shinies 26 on maps 3210 and 1000.
  - The dump shows how the game's own Blueprints save these things. A chest calls `OpenTreasureBox(GetSameMapId(), GetId(), GetUniqueId())`. A shiny calls `OpenTreasureBoxWithoutId(GetSameMapId(), GetUniqueId())`, and asks `IsOpenTreasureBox` the same way. The mod uses the `m_UniqueId` field, not `GetUniqueId()`. Whether the two differ is not known yet. They may, and that would also explain Felicitas's live ids (round 63).
- **Starting party.** The user rolls slots 1 and 2 at random and keeps getting Lasswell with Archwitch Fina, or Jake with Sakura, and has never seen Lid or Nichol. The world takes each choice as Archipelago rolls it, and changes only a repeat. 3000 seeds rolled the way `Generate.py` rolls them gave each member between 719 and 793 times out of 6000. So the roll is fair when the yaml says `random`. Not known yet: the user's yaml lines for these options.

**Changed after round 64 (mod 0.52.4):**
- A loaded chest is sent only when the chest itself says open. When the save says open and the chest says closed, the log says `<key>: the save says open, the chest says closed; not sent`, with the save's answer under each key, once per visit. `ffrap_sync` still asks the save.
- The first time a chest or shiny is seen on a visit, the mod asks it for `GetUniqueId()`. If that differs from `m_UniqueId`, the log says `chest <map>:<uid>: GetUniqueId says <id>` (or `shiny`).

**Round 65 (mod 0.52.4, world 0.19.1, 2026-11-12): passed. The snapshot explains round 64.**
- **The save's rows (`snap_es.tsv`, round 64 save).** Each map's `Map.mapGimmick{map}.treasureBox.treasureBoxList` holds only that map's own chests (`ID` 0 and up) and shinies (`ID` -1). No shiny went into another map's list. 13 maps had rows.
  - Map 3000 has its six chests. The four sent early (uids 4, 5, 9, 6) are its first four rows. The two `TreasureBox002_C` chests (14, 15) came after.
  - Other maps had rows with those uids. Open rows had 4, 5, 6 and 9: shinies on the world map (4, 5), Dilmagia 2060 (5, 6), Felicitas 2040 (8, 9, and chests 4 to 7), Gaberada 2150 (9, and chest 4). For 14 and 15, Kolobos Ruins 3040 had closed rows, and the Shipyard 2061 had open ones.
  - **So `IsOpenTreasureBox(map, uid)` answers from another map's row when the map has no row for that uid yet.** That fits all six. 4, 5, 6 and 9 found an open row. 14 and 15 found 3040's closed rows first. Round 63's `chest:3050:3` (uid 26) fits too: map 3050 has no rows in this save, and shinies 26 were open on maps 3210 and 1000. Before round 64, the mod sent a chest the moment this answered true.
  - Kolobos Ruins (3040) has all six of its rows closed, though `chest:3040:0`, `3040:1` and `shiny:3040:15` were sent in round 64's first session. Not known why: an older save loaded, or the game reset the dungeon.
- No chest sent early in round 65 (mod 0.52.4 judges a loaded chest by the chest).
- **No `GetUniqueId` lines.** Mod 0.52.4 logged only a difference, and logged nothing when the call failed. So it is not known whether the call works.
- **Starting party (9 seeds from the user's yaml, all 8 members at weight 50 in slots 1 and 2).** The spoilers' rolls: Rain+Rain, Fina+Rain, Rain+Jake, Lasswell+Lasswell (twice), Jake+Jake, Nichol+Rain, Sakura+Lid, Lid+Nichol. The real party is the two members the spoiler never places. The four repeats became Rain+Fina, Lasswell+Lid, Lasswell+Rain and Jake+Nichol. So the swap can pick Fina and Lid, the defaults of slots 3 and 4: with a roster of 2, only slots 1 and 2 are kept out. 8000 rolls of the yaml's weights through `Generate.get_choice` gave a repeat 12.1% of the time (1 in 8 is 12.5%). Four repeats in nine seeds is luck, about 3 in 100. Not a bug.

**Changed after round 65 (mod 0.52.5):**
- The mod reads the save's rows for a map itself (`game.SaveOpenRows`), and a uid with no row is not open. Shinies, the round 63 scouted-shiny check and `ffrap_sync` use the rows. `IsOpenTreasureBox` is only logged.
- A loaded chest still goes by its own state. When the save disagrees, the log says `the save says open (row <row>, IsOpenTreasureBox <answer>), the chest says closed; not sent`.
- The first `GetUniqueId` answer of each session is logged, and so is a failure: `chest <map>:<uid>: GetUniqueId says <id> (first of the session)`, or `failed: <why>`.

**Round 66 (mod 0.52.5, world 0.19.1, 2026-11-12): passed.**
- The user reports that everything worked as expected: the shards sent on pick-up, and nothing was sent early. No log was sent, so the `GetUniqueId` answer and the `/resync` count are not recorded.
- The chest and shiny work of rounds 63 to 66 is closed. Next: the story bosses, map blockers at the crossings between continents, and options to start without the airship or the Chocobo.

**Changed after round 66 (mod 0.53.0, world 0.20.0):**
- **Routes between continents, off-line.** No door or cave joins two continents. The ways across without the airship are the ferry and walking on the world map (`open_world.md`, section 4).
- **The ferry is gated.** Grandport Harbor (Lanzelt), Dirnado, Olderion and Zoldaad each offer the other three ports. Choosing a port on a locked continent now ends the talk, as "no" does. Open ports work as before.
- **Walking crossings, marked in game.** `ffrap_gate mark <a> <b> [scale] [dist]` puts a world-map blocker ahead of you between continents `a` and `b`, and saves it in `crossings.txt`. It holds while either continent is locked, and comes back after each map change. Near a closed one, the feed says which unlock is needed. `ffrap_gate unmark` removes the nearest, `ffrap_gate crossings` lists them.
- **`start_with_chocobo`** (on by default). Off: the save gets no Chocobo at the start, and "Chocobo" (the game's Choboco Saddle) is an item in the pool. No logic needs it yet.

**Round 67 (mod 0.53.0, world 0.20.0, 2026-11-12): passed.**
- **The ferry works.** With Dirnado locked, the ferry at Grandport would not sail there, and it did once Dirnado opened. The log has `ferry: 24 port choices written` at the start, then 6 each time a port's continent opened or closed.
- **Two walking crossings, and only two:** Grandshelt to Lanzelt over the stone bridge, and Lanzelt to Kolobos over the rope bridge. Both blockers work. They block the way, last through a town visit and a landing, go within a second of `ffrap_lock open lanzelt` (`crossings: 0 placed, 1 opened`), and come back on a close. The feed said "The way is closed. Archipelago needs Lanzelt Unlock" (and "... and Kolobos Unlock" at the second). `crossings.txt`:
  - `grandshelt lanzelt 13684 16599 87 180.0 3.00`
  - `lanzelt kolobos 7889 13983 61 180.0 3.00`
- **Every mark faced north.** On foot the pawn's rotation reads 0 whichever way the player faces, so every cart went 150 units to +x (north on screen) with yaw 180. Both bridges run east to west, so each cart lies along its bridge, not across it. At scale 3 the carts look too big, and the crates float above them (screenshots). The game's own cart (uid 129, Grandshelt, story under 5000) has scale 1.
- **No door or cave joins two continents.** The user knew of none either. The ferry and the two bridges are all the ways across without the airship.
- **`start_with_chocobo: false` works.** No Chocobo at the start, and the item gave one.
- **The Chocobo and the Antlion.** In Lanzelt a sandpit holds the Antlion. Walking in starts the fight. The Chocobo crosses it with no fight, and after a win you walk across. The Antlion is there at story 8000 (the user first thought not, then saw it). The game data agrees: trigger uid 131 on the world map at (10814, 13272), `C01_ArijigokuEncount[!{ride}&!{flag:113}]`. Its win sets flag 113 only when story flag 10 is on (`bosses.md`), which is not checked at story 8000. The Chocobo blocks nothing else.

**Changed after round 67 (mod 0.53.1):**
- **The two crossings are in the mod** (`G.CROSSINGS`), so every install has them. `crossings.txt`, when there is one, is used in their place: delete it to go back to the mod's own list.
- **A mark goes the way you last walked.** The mod follows the player's position about once a second on the world map. `mark` puts the cart 150 ahead in that direction, turned to face you, so it lies across the path. The default scale is 2.
- **The nearest crossing can be changed where it stands:** `ffrap_gate move <dx> <dy> [dz]` (+x is north), `ffrap_gate turn [degrees]` (90 by default) and `ffrap_gate size <scale>`. Each one writes `crossings.txt` and puts the cart back at once.

**Round 68 (mod 0.53.1, world 0.20.0, 2026-11-12): passed.**
- **Both carts sit across their bridges** (screenshots). The user turned, sized and moved them. `crossings.txt`:
  - `grandshelt lanzelt 13684 16599 87 90.0 1.50`
  - `lanzelt kolobos 7834 13928 61 90.0 1.50`
  - Scale 1.5 closes both bridges. Yaw 90 lies across both, though one bridge runs east to west and the other south-west to north-east on screen. Which way +y moves on screen was not reported.
- **The airship can be hidden.** With `ffrap_airship {flag:1431}`, the airship was gone after a visit to a town. `ffrap_grant flag 1431` brought it back at the next map change. It did not go away again, as the flag stayed on (`ffrap_grant` only turns flags on). The condition is not saved: the log shows it written again after each reload.

**Changed after round 68 (mod 0.54.0, world 0.21.0):**
- **The two carts are in the mod** at the round 68 places. Delete `crossings.txt` to use them.
- **`start_with_airship`** (on by default). Off:
  - The new game starts on foot on the starting continent, at the airship landing point beside its main town: the Royal Capital, Village of Kol, Felicitas, Dilmagia, Olderion, Zoldaad, Mysidia, Gaberada or Sian (`G.FOOT_STARTS`). The airship is parked there and hidden.
  - "Airship" is an item. It turns on flag 1431, which is the airship's spawn condition for that seed. The mod writes the condition about once a second from the moment the client sends `cfg airship 0`, before the game loads a map.
  - When the item comes, the mod parks the airship where you stand on the world map (or as soon as you are back on it) and says so. It lands there at your next map change.
  - Logic: a continent other than the starting one needs its unlock and the Airship, or a way on foot. The ways on foot are the two bridges and the ferry, each opened by the far continent's unlock. Mysidia, Gronoa, Pharm and the Crystal Tower need the Airship. The Antlion's sandpit is not in logic yet (part 4).

**Round 69 (mod 0.54.0, world 0.21.0, 2026-11-12): passed, with one bug.**
- **The start on foot works.** The new game arrived by Kol on foot (`arrival: map 1000 at 12470.0, 14980.0, 65.0, on foot, the airship parked there`), with no airship through town visits and a reload. The condition went in at the title screen, before any map loaded (`airship: spawn condition {flag:1431}`).
- **The gates hold on foot.** The stone bridge said "Archipelago needs Grandshelt Unlock", and the ferry only sailed to open ports.
- **The Airship received on the world map** landed where the player stood after the next map change (`parked at (12672, 15192, 39)`).
- **Bug: the Airship received in a town landed in Olderion.** It came in Grandport (map 2030). The mod parked it 14 seconds later at `(498, -777, 502)`, as the map changed to 1000. Those are Grandport's own coordinates: the world map's id was already in, but the pawn was still the town's. Read on the world map, (498, -777) is Olderion. Fast travel could not reach it, as fast travel needs a visit inside the airship first.
- **The Antlion's sandpit is between Kol and Grandport Harbor** (screenshot). A win does not end it: "We managed to fight it off, but it probably won't be long until it attacks us again", and walking in starts the fight again, with or without the Chocobo first. In the user's own cleared save it is gone. The game data says why: the win row `C01_ArijigokuWin` runs `_Win_02` (sets flag 113, "We should be able to cross without riding chocobos now") only when story flag 10 is on, and `_Win_01` (sets nothing) otherwise. Flag 10 is off at the open world start.
  - The user's concern: from the west, the fight puts you on the east side, and with no Chocobo you cannot get back. With a Lanzelt start and no Chocobo or Airship, that leaves about 6 checks for a long time. The user wants a win to clear the sandpit.

**Changed after round 69 (mod 0.54.1, world 0.21.1):**
- **Where the Airship lands.** Received on the world map, it lands where you stand, read only from the world map's own pawn. Received anywhere else, it waits at the seed's start point, which you can always walk back to. `ffrap_airship home` parks it at the start by hand, for a save where it went astray.
- **One win clears the Antlion's sandpit.** On every open world seed, both branches of the win row go to `_Win_02`, which sets flag 113 (`G.AntlionPatch`, logged as `antlion: 2 win choices set to clear the sandpit`).
- **The Antlion is a boss location:** "Lanzelt Desert: Antlion" (battle group 9060, flag 113), with a shuffled item, in Lanzelt. Like the other bosses in the mod's list, it is scaled as a boss.

**Round 70 (mod 0.54.1, world 0.21.1, 2026-11-12): passed.**
- **One win clears the Antlion's sandpit.** The log has `antlion: 2 win choices set to clear the sandpit` on each new game, and `check boss:9060` after the win. The fight did not come back.
- **"Lanzelt Desert: Antlion" is a location.** On the new world 0.21.1 seed the win sent it, and its item (Pharm Unlock) came a second later. It has no reward pop-up of its own (`chest pop-up for boss:9060: no chest pop-up on screen`): its win row gives nothing, so only the feed shows the item.
- **The Airship received in a town waited at the start.** It came in Kol (map 2020): `airship: parked at the start (received off the world map), (12470, 14980, 65)`, and it was there on the way out.
- The round 69 save with the stray airship was an autosave, since overwritten, so `ffrap_airship home` was not tried.
- Not checked yet: how the Antlion feels with scaling on. The user scaled enemies down by hand to test. A bigger play test comes later.
- The airship and Chocobo work of rounds 67 to 70 is done. Next on the user's list: the story bosses.

**Changed after round 70 (mod 0.55.0, world 0.22.0):**
- **Ten more story bosses** (`bosses.md`, section 4a): Siren (Siren's Tower), Aether (Wind Shrine), Tellus (Nameless Ruins, Tower of Mysidia and Wandering Lands), Lux (Rugged Mountain Path), Elfdrit (Gronoa Shrine), Gelidus (Sanctissimus Shrine), Ignis (Mt. Reizan) and Behemoth (Crystal Tower). Each starts where its story fight did, at a zone or a door, and holds a Crystal Fragment. There are now 22 fragment bosses.
- None of them is seen yet: each trigger is a little different, and each may be gone or moved at story 8000.

**Round 71 (mod 0.55.0, world 0.22.0, 2026-11-13): passed for most bosses, with bugs and two crashes.** A long solo seed on the game's Normal with our Normal (`.reference/2026-11-13_playtest ue4ss logs.txt`).
- **Most of the ten story bosses work**: their triggers were found (`1 triggers`), the fights started, and the wins sent their checks.
- **Tellus in the Wandering Lands did not start.** The trigger was found on map 3270 (`1 triggers`), but the user could not find the spot. Its zone is at (235, 102590), past where the way from map 3272 comes in.
- **Elfdrit started only on one square**: the zone is small.
- **Behemoth:** in the story the Sworn Six weaken it first. It sits right before the final boss, and a player should not have to go there before they are ready. The user's call: leave it to the game.
- **Fast travel offered Grandshelt Castle and the Earth Shrine** on a start without the airship. The prologue skip marks maps 2013 and 3001 as visited, so they are fast travel points from the first minute, past the continent locks.
- **Zoldaad Castle Shard 10 was sent with nothing picked up.** The log: `check shiny:3160:11` with its pop-up at 12:02:31, then a trip to map 5100 (an event copy of the castle) and back, then `check shiny:3160:10` at 12:03:46 with `no chest pop-up on screen`. So the shard taken as 11 most likely came back on the next visit reading 10, already taken (the round 63 Felicitas pattern).
- **Grandshelt Castle Chest 2 not found.** The game data: map 2012, box uid 63 at (-30195, 8095, 92). The hall by the castle's west exit to the town (around x -32600) has two doors facing each other, at (-29980, -6000) and (-29980, 6000). The chest is about 2,100 past the second, and much lower (z 92, the doors at 832). The doors are plain doors with no condition.
- **Bosses felt too hard on Normal.** Near level 20 without a full party, some felt unbeatable. At level 30 with a full party, tough but beatable, "a tad too tough for normal". Party size matters more than thought.
- **Two crashes, with no other mods in.** Both in a mod tick, one Lua `pcall` deep, reading a field on a freed object (`UECC-...0E0874F5`: `FFieldClassVariant::GetFName`, reading 0xffffffffffffffff; `UECC-...F767683F`: `FName::ToString`, reading 0x100). Both about a second after leaving the world map: into Mitra (12:53:09) and into a cave (14:44:57). Round 63's two crashes were also near 1 h 50 into a session.
- **Logic, from the user:** Zoldaad Dungeon Chests 1 to 4 and Dungeon Shards 2 and 3 need the Dungeon Key. All of Fina's Psyche is behind Tellus in the Tower of Mysidia. These are only reachable by the airship: World Map Shiny 68, 104 and 105, the Sanctum of Light (Clive), and Malboro Varietas Cave. The user offers to find the rest.
- **Ideas from the user:** merchant ships on the ocean that the airship can visit (`GimEv_MerchantShip_*`, IDEAS.md idea 31), shuffled in, needing the Airship.

**Changed after round 71 (mod 0.56.0, world 0.23.0):**
- **The crash.** The mod kept some game objects from one tick to the next: the map and save managers (`Live`), the chest pop-up's widgets and the item feed's. A kept object can be freed by the garbage collector with no map load the mod sees, and then even `IsValid` on it reads freed memory, which `pcall` cannot catch. The tick that crashed calls `game.InGame()` with no `pcall`, and the only one on the stack was `Alive`'s own. So these are now kept as the object's path, and found again each time with `StaticFindObject`, which looks in the engine's own table and never touches a freed object.
- **Shinies are known by where they stand.** `Scripts/field_items.lua` (generated from the level data) holds every shiny's id and place. A live shiny takes the id of the level's shiny within 150 of it, and the log says so when that differs.
- **Bosses:** Behemoth is out (21 fragment bosses). Elfdrit's zone and both Wandering Lands zones are made 4 times bigger while their boss stands.
- **Fast travel:** an open start marks only the battlefield (5010) as visited, and the airship's deck (20000) when it starts in the airship. Saves already made keep their marks.
- **Boss strength:** Normal's bosses come in to 110 to 115% of the party's level and 115 to 120% power (from 115 to 125% and 125 to 135%). Expert's take Normal's old numbers. Plain enemies are unchanged.
- **Boss logic (first step of `docs/boss_logic.md`).** Each boss has a tier in `data/bosses.tsv`, from its level: A (to 20) needs nothing more, B (21 to 39) 3 party members and 2 continents, C (40 to 49) 4 and 4, D (50 and up, and the optional superbosses) 5 and 6 and the Airship. Party counts above what the seed can give are lowered to it. The per-boss capability rules are not built yet.
- **Logic from the user's notes:** the Dungeon Key for Zoldaad's dungeon (`data/gates.tsv`); Fina's Psyche in logic, behind Tellus's tier; `data/airship_only.tsv` for places only the airship reaches.
- **The user's own changes, reviewed:** unshuffled visions (Tronn and Leah at the start, each sanctum and Sephiroth holding its own vision) work and have a test now. `docs/boss_logic.md` is the plan for boss logic. Its battle group numbers differ from `data/bosses.tsv` in places (Marauder 9969 there, 9079 here; the Antlion 9015 there, 9060 here), so the tiers were set by boss name and level.

**Round 72, before play (world 0.23.0): Universal Tracker showed 0 locations in logic.** The seed started on foot in Mysidia, with Fina and Jake. The world had no tracker support, so Universal Tracker built it again from the yaml and rolled the starting continent and party itself. With the airship off, a tracker world that started elsewhere had nothing in reach.

**Changed (world 0.23.1):** the world takes the seed's own continent, party and options from its slot data when Universal Tracker builds it (`interpret_slot_data`, `ut_can_gen_without_yaml`). The slot data now also sends `shuffle_party_members`, `shuffle_visions` and `shuffle_key_items`. A seed made with 0.23.0 lacks those three, so the tracker takes their defaults (all on).

**Also before play:** Universal Tracker showed Grandshelt Castle Chests 8 to 16 grayed out. Those are excluded locations, on map 3020: the castle burning in the prologue, which has no way in at story 8000. The user: they should not count at all. And the Imperial Residences (2113), on the same no-route list, are reachable: the user went there in the round 71 seed, by the Zoldaad streetcar.

**Changed (world 0.23.2):** map 3020's nine chests are no locations (`NO_ROUTE` in `data.py`), so a seed has 9 fewer. The Imperial Residences' chest and shard are in logic, in Zoldaad. The no-route list now holds map 3020 only.

**And (world 0.23.3):** Grandshelt Castle Chest 2 (`chest:2012:1`) is no location either. The user searched the whole castle and could not find its room; it is most likely one the story passes through and the castle closes later. The castle's other chests are numbered again: Chests 1 to 6 now.

**And (world 0.23.4):** eight more places only the airship reaches, from the user: World Map Shiny 27 (in Pharm by our continent map, not Dirnado), 88 and 89 (Mysidia), 94 and 169 (Lanzelt), Quarry Cave Chest 1 (Zoldaad), Tartarosaurus Cave (Pharm) and Jotunn Cave (Mysidia). Shiny 68 was in already. Shiva's fight (Mysidia, an esper side quest) is airship-only too, but is no location yet.

**And (mod 0.57.0, world 0.24.0): the radar's 13 treasures** (IDEAS.md idea 32, `data/radar.tsv`).
- `include_radar_treasures` (on by default) makes "Radar Treasure 1" to "13" locations. They lie at sea, so they need the Airship.
- Three "Progressive Radar" items take the place of the radar's three parts (Magi-tenna, Resonance Stone, High-Power Generator). In logic, 1 radar opens treasures 1 to 5, 2 open 6 to 9, and 3 open 10 to 13.
- In game, the mod counts the Progressive Radars applied to the save. With 1 it turns the radar on (flag 702); with 2 and 3 it sets the radar quest's step (`{progress:49}`) to 40 and 50, which the later pingers test. It never lowers that step.
- The treasures come in order in the game, as in vanilla: each pinger also needs the one before it found. The logic needs nothing more for that, as the tiers only rise along the chain.
- A treasure's check is its found flag (704 to 716). Its dig row gives one Potion in place of its reward, so the pop-up shows and says what it held.

**And (world 0.24.1):** Sanctissimus Shrine's chests and shards (Chests 1 and 2, Shards 82 and 84) are past its first three fights, Archaeoaevis, Dad Bomb and Test Rider (the user). They need what those bosses need, tier C: four party members and four continents. A place behind bosses (`AFTER_BOSS` in `tools/gen_apworld_data.py`) can now name several, and takes the highest tier.

**And (mod 0.57.1):** an Airship received on foot inside Gronoa was parked where the user stood, in a part of Gronoa the airship cannot take off from, so it was stuck there. The Airship now always waits at the seed's start point, wherever it comes.

**Round 72, in play (mod 0.57.1, world 0.24.1): Liquid Thunder held all of Dirnado.** A new seed on foot from Dirnado, with Lasswell and Archwitch Fina. Universal Tracker showed most of Dirnado in logic, Liquid Thunder too.
- Liquid Thunder stands on Mt. Thunderclap's summit, between Dilmagia and the rest of Dirnado. On foot, only Dilmagia (maps 2060 and 2061, the town and its shipyard), Mt. Thunderclap Shard 22 and the fight are this side of it. The ferry's port is on this side too: the story's chapter 2 lands there.
- At party level 3, on the game's Normal with our Normal, with no gear or Visions, Liquid Thunder could not be beaten. It was tier A, which needs nothing.
- Its stats against a normal enemy of its level: HP 10x, Intelligence 2.75x (its `Gigavolt` is magic, an AoE with Paralysis), Defence 0.9x. Scaling keeps those ratios. The party had no Earth damage, healing, cleansing or Lightning resistance. That is what `docs/boss_logic.md` asks for this fight, but those per-boss rules are not built yet.

**Changed (world 0.24.2):**
- Liquid Thunder is tier B: three party members and a second continent.
- On foot, the rest of Dirnado is past it: 38 locations (Dwarven Forge, Mt. Thunderclap's other chests and shards, Mobliz Shipyard, the Wind Shrine, the world map's shinies, Mom Bomb, Aether, Shoggoth Cave and three sanctums). They need what Liquid Thunder needs, or the Airship to fly over it. With `start_with_airship` on, nothing changes. `PAST_BOSS_ON_FOOT` in `tools/gen_apworld_data.py` holds this; it marks the locations `past_boss`.

**Round 73, before play (world 0.25.0): boss logic by what the party can do.** The user's calls: a character's skill counts from the level it is learned at, up to the boss's own level; shop gear counts where a reachable shop sells it; gear from the item pool never counts, so no gear becomes progression. The Discord playtest starts with this world.
- `data/game/capabilities.tsv` (from `tools/gen_from_dump.py`) has what every party member's skills (by level), Vision's (by awakening) and gear's passives do: element attacks, heals, group heals, revives, cleanses, dispels, Reflect, element resistances and status immunities. 368 rows.
- `apworld/ff_resonance/boss_logic.py` checks them. From tier B a boss needs a healer, from tier C a group heal or a revive. The tier A and B bosses have their own needs too: their weaknesses and a way through their worst attack (`docs/boss_logic.md`, section 2). Liquid Thunder needs Earth and a healer.
- A Vision's awakening counts by continents opened: 1 from two, 2 from four, 3 from five and the Airship.
- `SHOP_MAPS` in `tools/gen_apworld_data.py`: the 55 gear shops open at story 8000, by their names. The only shop gear that counts in logic is resistance and status accessories and armour; no open shop sells an elemental weapon.
- Off-line, 54 seeds (every starting continent, with and without the Airship, 3 seeds each, the real defaults) filled and could be finished.

**Round 73, in play (world 0.25.2): Old Town, Olderion Chests 1 to 3 are no locations.** The user could not reach them. They are on map 3090, the Old Town that monsters attack in chapter 3. Olderion's door to it opens only at story 3050 to 3085 (`transitions.tsv`), and the open start is at 8000. Map 3090 is on the no-route list now, as map 3020 is, so a seed has 3 fewer locations.

**And (world 0.25.3):** World Map Shinies 36, 39 and 145 (Olderion) are airship-only (the user), in `data/airship_only.tsv`. Shiny 68, also in Olderion, was in the table already from round 71.

**And (mod 0.58.0, world 0.26.0): the Crystal Tower in sections.** The user: the first two sections should be in logic as soon as the Airship is, and Behemoth, between sections 2 and 3, can be a tier B boss. The fight between sections 1 and 2 is a plain enemy formation and gates nothing.
- **Logic.** The tower needs only the Airship now (nothing when the seed starts with it), not every continent. Sections 1 and 2 hold Chests 1, 2, 4, 5, 10 and 11 and Shards 124 and 125. Chests 3 and 6 to 9 and Shard 126 are past Behemoth: they need a tier B party (3 members, 2 continents, a healer) with Wind or Light, its weaknesses (`docs/boss_logic.md`). The goal still needs every continent, and Behemoth too.
- **Which section is which,** from the level (map 3280's transition points, dumped off-line): Behemoth's door (transition 11, story 8020) leads to a room at y -125400, and that room's other door to the third section, around (8000, -58000). The user named Chests 7 and 9 as maybe in the first two; the level puts them in the third, with Chest 8 and Shard 126.
- **Behemoth** is level 52 in the game. It is not in `data/bosses.tsv`, which must match the mod's boss list, so its tier is in `boss_logic.py` (`GATE_BOSSES`), with its skills counted to level 39, the top of tier B.
- **The scripted hits.** In the fight, the Sworn Six's ally (unit 1014, Water Flower's Alluvion) uses three skills with fixed damage: 501940 (Water, 2000), 501950 (Light, 2000) and 501960 (Light, 3000, with a defence and magic defence break). The battle's text names three Water support hits, three Light ones and a last one. With Behemoth scaled to a low party, those alone killed it. Mod 0.58.0 sets the three skills' damage (`magnification` in `DT_SkillData`) to 1, on each new save and on each way into the tower. No other unit uses them. The ally's own attack, Ruin (500100), is a common skill and is unchanged.

**And (world 0.27.0):** `final_boss_fragments` defaults to 14 (from 4), and the template yaml (`apworld/Final Fantasy Resonance.yaml`) lists it. When the final boss lock asks for party members or visions, each one received shows its count in the item feed as the fragments do, such as "Jake (3/6)" or "Ifrit (5/12)". The starting party counts, and past the need only the count shows.

**Round 74, a Discord tester's seed (mod 0.58.0, world 0.27.0, 2026-11-15).** The release v0.27.0, on the game's Normal with our Normal, with Lid and Sakura. The feedback is in `.reference/user_feedback_2026-11-15.txt`.
- **The airship radar did nothing.** The mod set flag 702, but the radar works only while `DT_MapPingerData`'s condition holds: the radar's step `{progress:49}` must be 20 or 30 while the found count `{progress:51}` is 13 or less, 40 while it is 14 to 22, and 50 while it is 23 to 31. The game's install row (`SubEv_C05_TreasureRadar_04`) sets the step to 20. The mod left it at 0, and it would have set 40 and 50 without looking at the found count.
- **Places past bosses were in logic.** The boss fights were gated right: off-line, with two members and every continent and Vision, only the seven tier A bosses were in logic. But only Fina's Psyche, Sanctissimus Shrine, the Crystal Tower's third section and Dirnado on foot had a rule for what lies past a boss. The tester had Tower of Mysidia Chest 3 (past Tellus), all of Dragon's Maw and the world map past it (past Intangir), and Gronoa past Lux in logic.
- **Nameless Ruins Chest 4 could not be reached.** The stairs past Tellus had no loading zone. The mod made Tellus's door (`mTransitionDataList[1]`, to point 5000) "event only while flag 1245 is off". After the win the game took the door's second entry, which goes to map -1: nowhere. The Hunger's door has the same rewrite, but its second entry leads on.
- **A Magicite Shard on the world map was not shuffled.** World Map Shinies 4 (Dirnado) and 189 (Pharm) hold one. Magicite was shuffled only from chests, a rule from round 45, before a shiny's reward could be replaced.
- **No Magicite Shard came for hours, and bosses were in logic with 0-star Visions.** The pool had 12 Shards, 12 Magicite and 13 Crysts, and logic counted continents in place of Magicite.
- **Two members could not beat the bosses that act twice a turn** (Lux, Intangir, the Sworn Six): "getting one shot on opening". The tester thinks four members for Pharm and Gronoa's bosses would be fair. Normal's bosses also felt too strong: Siren at level 44 and the Marauder at 42 beat a two-member party.
- **Abandoned Cabin Chest 1 opened without the Cabin Key.** At story 8000 the cabin's door does not test the key (`{item:20033}` picks only the destination). Not changed: a note for when the key is shuffled for its own sake.
- Known and not changed: the Research Center Ruins' key cards and the Zoldaad Throne Key are not locations yet.

**Round 74, before play (mod 0.59.0, world 0.28.0): the fixes.**
- **Versions.** From this round, the versions change once per release (the user's call): mod 0.59.0 and world 0.28.0 stay until the next one. A build tells test installs apart. The mod logs `version 0.59.0 (build <hash of its scripts>)`. `tools/build_apworld.py` stamps the apworld with a hash of its files. The client logs its build, writes it to the mod, and warns when a seed was made with another build (`world_build` in slot data).
- **The radar (mod).** The mod sets the step from the radar level and the found count together (`game.RADAR_BANDS`). With too low a level for the band, it leaves the step alone, so the radar is off there, as in the game.
- **Tellus's door (mod).** Once Tellus is won, the Nameless Ruins door is a plain door again, to the upper floor (`reopen` in `G.STORY_BOSSES`). Nameless Ruins Chest 4 is past Tellus in logic.
- **Places past bosses (world), from the maps' positions.** `AFTER_BOSS` now covers every kind of location on its maps, bosses and sanctums too. New in `tools/gen_apworld_data.py`:
  - Tower of Mysidia Chest 3 is past Tellus. It is on the top floor (z 11247), and the trigger is at z 10950.
  - Earth Shrine Chests 4 to 6 (x 14900) are past Belmodar's triggers (x 11592 to 11767).
  - `FAR_SIDE`: Lux holds Gronoa's south-west plateau, at z 1275 to 1710. That is the Town of Duggle, Gronoa Shrine, Sanctissimus Shrine, Necromonarch Cave and World Map Shinies 161 to 166. The airship does not help there. Gaberada's side is low, at z 610 to 880.
  - Ignis, at the top of Mt. Reizan, holds Pharm's plateau (Lake Ryusei, the Forest Path, the Wandering Lands). All of the mountain's chests are below him.
  - Intangir's blocking box (flag 928) is near Dragon's Maw's south door. On foot, Dragon's Maw and World Map Shiny 149 by its north door need Intangir or the Airship. Intangir is tier D, which wants the Airship anyway.
  - Gear sold in a shop past a boss does not count in logic.
  - 56 locations changed rule.
- **Magicite (world and mod).** Shinies holding Magicite are locations, and the mod blanks them. Magicite is progression (skipping balancing, like the Tablet Shards). A Vision's awakening level N costs one item of tier N (`DT_VisionUpgradeItemData`): Shard, Magicite, Cryst. Logic counts awakening N once there are two of each tier up to N. Two, because a fight's needs often come from two Visions.
- **Small parties (world).** The bosses that act twice a turn need one member more than their tier, up to five. In tier B these are Pyroviper, Salome, Tellus (Tower of Mysidia) and Behemoth. In tier C they are Jotunn, Malboro Varietas, Dad Bomb, Test Rider, Dragon, Gelidus, Lux, Elfdrit and Tellus (Wandering Lands).
- **Normal's bosses (mod).** Their level went from 110-115% of the party's to 105-110%, and their power from 115-120% to 105-110%. Casual and Expert are unchanged.
- Off-line: in the tester's case (two members, every continent and Vision, no Magicite), only the seven tier A bosses are in logic. Five seeds of the real defaults filled.

## Round 72 test plan (mod 0.57.1, world 0.24.1)

**World 0.24.2 (during the round):** copy `dist/ff_resonance.apworld` and generate a new seed for the Liquid Thunder gate. The mod is unchanged.

**Install:** copy `FFRArchipelago/Scripts` (it has a new file, `field_items.lua`) and `dist/ff_resonance.apworld` (0.24.1). A new seed is needed for the logic and fast travel changes. The crash fix, the shard fix and the boss changes also work on the round 71 save.

**1. Play long.** The crash came about 2 hours in, on leaving the world map. **Does it still happen?** If it does, send the crash folder.

**2. Elfdrit and the Wandering Lands' Tellus.** On a save where they are not beaten, walk up to where the story fought them. **Do they start more easily now?** The Wandering Lands' zone is past where the way from map 3272 comes in.

**3. Behemoth** should not start at the Crystal Tower door any more. **Does it?**

**4. Shards and shinies.** Pick up some shards and shinies, especially in Zoldaad Castle and Felicitas, then leave and come back. **Is anything sent that you did not pick up?** Any line `the live one reads id ...` in the log tells us more about the ids.

**5. Fast travel on a new seed** (`start_with_airship: false`). **Are Grandshelt Castle and the Earth Shrine gone from the list?**

**6. Bosses on Normal.** **Do they feel fairer now?** Universal Tracker should keep tier B bosses out of logic until you have 3 party members, and so on.

**7. Airship-only places.** If you find more places only the airship reaches, list them with their names as Universal Tracker shows them: they go in `data/airship_only.tsv`.

**8. The radar treasures.** When a Progressive Radar comes, the log says `radar: level N (flag 702 true, progress 49 ...)`. To try treasures 1 to 5 early, `ffrap_grant flag 702` turns the radar on by hand (a granted item 27006 is not counted: only Archipelago's are).
- Fly the airship over the sea. **Does the radar ping, and can you dig Radar Treasure 1?** The pop-up should say what it held, and the log `check radar:1`.
- **Do they come in order, 1 to 13, with the later ones only after the second and third radar?**
- **Does any scene play** after treasures 5, 9 or 13 (the game's own radar quest lines)?

Send the `[FFRAP]` lines of the log and any crash folder.

## Round 73 test plan (world 0.25.0, mod 0.57.2)

**Install:** copy `dist/ff_resonance.apworld` (0.25.0) into `custom_worlds` and generate a new seed, and copy `FFRArchipelago/Scripts`. Mod 0.57.2 has the user's shorter chest pop-up text ("You found:" and "You found <player>'s:") and a clearer note when the Airship arrives. Round 72's open items (long play, the radar, shards) carry over.

**1. Bosses in logic.** Universal Tracker should show a boss only once your party can hit its weakness and heal. **Was a boss in logic that you could not beat?** Note your party (members and levels), Visions and gear. **Was one out of logic that you beat easily?** Note the same.

**2. The early bosses.** Siren, Marauder, Antlion, Mom Bomb, Aether, Liquid Thunder and the tier B cave masters have their own rules now. **Did any feel wrong for what logic asked?**

**3. Shops.** The logic counts these accessories where they are sold. **Do these shops sell them at story 8000?**
- Jeweled Ring (Paralysis, Petrify) and Calm Armlet (Confuse, Berserk) in Olderion or Amore.
- Monk's Prayer Beads (Charm) in Grandport, Olderion or Amore.
- Star Pendant (Poison) in a Lanzelt shop (Kol or Grandport) or Felicitas.
- The element resistance accessories (Resist Fire, Lightning and the rest) in Sian.
- Safety Bit (Instant Death) in Mysidia.

Also, **is Felicitas's shop the one the data calls "ナシャト"?** If a town's shop sells something else, a screenshot of its list helps.

**4. The Crystal Tower's Behemoth (mod 0.58.0, world 0.26.0, during the round).** Install: copy `FFRArchipelago/Scripts` and `dist/ff_resonance.apworld`, and generate a new seed. On entering the tower the log should say `behemoth: 3 assist hits set to 1 damage`. **In the fight, do the Water and Light support hits now deal 1 or 2 damage, and does the fight end only when your party wins it?** Note any other hit from the allies that still takes a big part of its HP. **Was Behemoth fair for a tier B party,** and was anything past it out of logic that you could reach without the fight?

**5. Goal counters (world 0.27.0).** Install: copy `dist/ff_resonance.apworld` and generate a new seed; the mod is unchanged. **Does each party member and vision received show its count in the item feed, like the Crystal Fragments?**

**Round 75, in play (mod 0.59.0 on a world 0.26.0 seed, 2026-11-16).** The user's own seed.
- **The radar works.** Treasures 1 to 9 were dug, and the step moved from 30 to 40 at treasure 5 as planned. But they came one at a time, in order, as in the game. The user wants each Progressive Radar to open its whole tier.
- **The Resonance Stone came from a chest.** Mt. Reizan's Chest 3 (`chest:3260:3`) holds it in the game, and it was kept as vanilla (a key item, not shuffled). The pool itself has no radar parts with the radar's treasures on.
- **Tellus in the Tower of Mysidia: stuck walking.** From the zone's east or west side, the character walked toward the fight and stopped at a stairway, for good. The zone's event entry (`C05_540_Retry`) walks the player to a target point first (`MoveInfo.MoveTargetPoint`, `CPP_MoveTargetPoint_2`). It hangs on the zone, 250 units east of its middle.
- **Tellus in the Wandering Lands: never found.** The log shows 13 minutes in the Forest Path (map 3271) with the zone patched. The zone is a thin line across the path: its box, the actor's root, has the level scale 14.1 x 0.44 x 3. Round 73's "4 times bigger" was `SetActorScale3D(4, 4, 4)`, which replaces that scale: the line became a 256-unit box, a third as wide, that the player can walk past. Elfdrit's zone (2 x 25 x 2) and the Wandering Lands' (3270, 1 x 6.25 x 1) shrank the same way.
- **Universal Tracker dropped Oblivion Palace from logic** though the user had plenty of shards. Tablet Shards were "useful" by category, and only the pool's copies were marked progression. Universal Tracker makes each received item with `create_item`, so it counted none.

**Round 75, before play (mod 0.59.0, world 0.28.0, same versions): the fixes.**
- **Radar tiers (mod).** Each pinger needs the found count `{progress:51}` at a threshold (point 2 at 10, 3 at 11, up to 13 at 31), and each dig sets it to its own number (10, 11 ... 32). The top of each band (13, 22, 31) is also the threshold of its tier's last point. The mod now holds the count at the top of the player's band, so every treasure of the tier shows at once. After a dig the next tick puts it back. The game's own part steps (`DT_MapAirShip`, which test the count at 14 and 23) never match now.
- **The Resonance Stone chest (world and mod).** With the radar's treasures on, it is a location, "Mt. Reizan Resonance Stone Chest" (`RADAR_PART_CHESTS`), with a Potion in the pool for it. The mod empties it like any shuffled chest (`game.blankRadarParts`). The other two parts come from events of the radar's side quest, not from chests.
- **Story boss zones (mod).** `size` in `G.STORY_BOSSES` is the zone's new scale, set from the level's own shape: the Forest Path 20 x 6 x 4, the Wandering Lands 6 x 10 x 4, Elfdrit 6 x 30 x 4.
- **Tellus in the Tower of Mysidia (mod).** `nowalk` clears the entry's walk target, as most zones have none. The log line ends with `walk off` when it took, or `walk kept`.
- **Tablet Shards (world).** The category is progression (skipping balancing), so every shard counts, in Universal Tracker too. In a seed nothing changes: all 99 were marked already.

**Round 75, in play (mod 0.59.0 build 2dc8cf35, world 0.28.0 build ea6ac2e8, 2026-11-16).** A new seed of the user's.
- **Radar:** with two radars the log said `step 40, found 22`, and Radar Treasure 4 was dug. Works.
- **The Resonance Stone chest** sent its check (`chest:3260:3`), with a Tablet Shard from the pool. Works.
- **Tellus in the Tower of Mysidia:** `walk off`, and the fight started with no walk. Works.
- **Tablet Shards:** Oblivion Palace's chests came into logic in Universal Tracker. Works.
- **Tellus in the Forest Path, and Elfdrit: nothing on the first pass.** Tellus started only on a later visit, near the save point. Elfdrit started on the way back, and then every time after a reload. The same was true of Tellus in Mysidia: three shinies were taken between the first pass and the fight. The base class `CPP_MapGimmick` has a state, `m_GimmickCondition` (Active 0, Deactive 1). The game judges it at the map's load from the zone's rows as they are then: `{progress:0}==7050` is false at story 8000, so the zone is off. The mod writes its rows about 2 seconds later. The game looks again only when a flag changes in its own way, such as a shiny taken. Lux and Ignis worked the same way; their players took a shiny or a chest first.
- **The Forest Path's fight sent "Wandering Lands: Tellus".** The two zones share group 9048 and flag 1251, and the location took map 3270's name.

**Round 76, before play (mod 0.59.0, world 0.28.0, same versions):**
- **Zones on the first pass (mod).** For a boss zone (an `EventTrigger` class) not yet won, the mod sets `m_GimmickCondition` to 0 with `SetGimmickCondition` when it is not 0. The log's story boss line ends with `1 zones turned on` when it did. Doors are left alone.
- **Tellus's place (world and mod).** The fight is the Forest Path's: the location is "Forest Path: Tellus" (map 3271 in `data/bosses.tsv`), with the same id and rules. The Wandering Lands zone (3270) is left to the story, which never runs it at story 8000.

**Round 77, public pre-release feedback (v0.28.0: mod 0.59.0 build 1c03b1ed, world 0.28.0 build 6df97dd3, 2026-11-16).** Several Discord players. Mostly positive: the run works end to end. The notes are in `.reference/2026-11-16_feedback/`. What each report points to, from a first look at the data:

| Report | First look |
|---|---|
| A player climbs an invisible ladder in Mt. Thunderclap (3050). In the story Lid's paid shortcut puts a ladder there; unpaid, you let it down from the top. | The user wants the ladder there but up, to let down from the top; if not, gone. `gimmicks.tsv` shows no ladder gimmick on 3050, so it is probably a mesh or a gimmick in another class. Find the ladder's actor and what the payment sets. |
| After a mod update, and on a second PC, the save needs `/bind` again, and every item already received comes again. | The applied count lives only in `ap_state.txt` (per PC), and the install steps say to delete it on an update. A newly bound save starts at 0. Fix: keep the count and a seed tag in the save itself (IDEAS 35). |
| What happens in the final 1-v-1 with Sol when Rain is not in the party? | Not tested. Rain (1001) is the default first party member but can be left out or be a pool item. Test with `ffrap_story` at the tower top; if it breaks, give Rain to the party with fixed gear for that fight. |
| Nameless Ruins: Tellus's zone fired only after walking past and back. | Round 76's first-pass fix covers `EventTrigger` zones. The Nameless Ruins fight is on a door (`reopen`, round 74), which that fix leaves alone. Needs the log. |
| A player landed on the island between Grandshelt and Lanzelt without Grandshelt Unlock. | Every landing point is in a continent box, but the boxes leave a gap at x 18200 to 20600 below y 17500 (Lanzelt ends at x 18200, Grandshelt starts at y 17500). Likely the island. Needs its position. |
| Late bosses have far too much HP (Siren, level 57: 2,434,404 HP). | `stat * growth^(levels)` compounds. Cap the boss HP growth above level 20 or so. |
| Physical skills fall behind magic. | Scale enemy Defence less steeply. |
| Small parties are wiped by opening attacks. | Cut boss power by a set % for each empty party slot. |
| Wind Shrine Chest 1 (vanilla Mist Hi-Potion) and Waterfall Way Chest 5 (Aquatic Veil) in logic but out of reach. | One report each. Find each chest's position and what stands in front of it. |
| World Map Shiny 167 in logic on a Gronoa start with no airship. | At x 19347, y -19766, the Gronoa NW peninsula. Add it to `data/airship_only.tsv` after a check of the walk. |
| Nameless Ruins Chests 2 and 5 (Magicite, Tyr's Armor) and Shard 14 need both Liquid Flame (9088) and Iron Giant (9089). | Add `after_boss` for both. |

**Round 77, before play (mod 0.60.0 build 8ef015af, world 0.29.0 build e63e4438):** the first cycle after v0.28.0, so both versions moved.
- **Save stamp (mod).** The save keeps its seed's tag and the applied count in event flags 1414 to 1449 (IDEAS 35). A save loaded on another PC, or after `ap_state.txt` is deleted, links itself and gets only what it lacks. Log lines: `save is stamped with this seed: it holds N items`, and `stamp: N items (k flags)` when it is written.
- **Grandshelt island (mod and world).** The Grandshelt/Lanzelt line moves from y 17500 to y 16700 for x 12700 to 15400, from Grandshelt's landscape tiles (`docs/open_world.md`). World Map Shiny 127 is on Grandshelt now.
- **Scaling (mod).** Bosses take HP from a curve fitted to the game's own bosses (Siren at 57: about 320,000, was 2,434,404). Defence grows by the curve's factor to the power 0.75. Bosses lose 12% power per empty party slot of four (`docs/open_world.md`).
- **Logic (world).** World Map Shiny 167 needs the airship. Nameless Ruins Chests 2, 4 and 5, Shard 14 and Tellus need Liquid Flame and Iron Giant: the blocking bases at y -11975 (flag 527) and y -15996 (flag 526) stand before them.
- **Readable names (world).** Every chest, shiny, Tablet Shard and radar treasure has a new name (IDEAS 34). `data/location_names.tsv` has the old and new names. Ids are unchanged, so a seed generated on 0.28.0 keeps working with the new client.
- **Found off-line, for the probes below:**
  - The invisible ladder in Mt. Thunderclap is `BP_MapGimmick_StringLadder_C_2` (uid 20) in `Dng_04Dir_40_01_GD`. Its `VisibleCondition` and `m_FlagCondition` are both `{flag:205}`, the flag Lid's paid shortcut sets. Hidden, its ladder part (`BP_MapGimmickLadder_C_2`) is still climbable. Uids 18 and 19 are rope ladders with no condition and `interactType` Check: the kind you let down from the top. Uid 20 may behave the same with its `VisibleCondition` cleared.
  - Wind Shrine Chest 1 (now "Wind Shrine - Mist Hi-Potion Chest") is at z 5270 by the lift at (13600, 37000); Waterfall Way Chest 5 ("Waterfall Way - Aquatic Veil Chest") is at (310, -16290) by in-map warp 9. Nothing in the data closes either.

## Round 74 test plan (mod 0.59.0 build d8e6e426, world 0.28.0 build ddd8aeb4)

**Install:** copy `FFRArchipelago/Scripts` and `dist/ff_resonance.apworld` into `custom_worlds`, and generate a new seed. The radar and door fixes also work on an older save.

**0. The builds.** The log should say `version 0.59.0 (build d8e6e426)` on load, and `client: world version 0.28.0 (build ddd8aeb4)` once the client connects. The client says the same on start. **Do they match?** If not, an older copy is installed.

**1. The radar.** Receive a Progressive Radar. The log says `radar: level 1 (flag 702 true, step 20, found 0)`. Fly over the sea.
- **Does it ping, and can you dig Radar Treasure 1?**
- After treasure 5 the radar should go quiet until a second radar comes (step 40). After treasure 9 it should go quiet until the third (step 50).
- If all three radars come before any dig, the step should still start at 20.

**2. The Nameless Ruins stairs.** Beat Tellus there, or go back on a save where he is beaten. **Do the stairs lead to the upper floor now, and is Chest 4 there?** Then **can you reach Odin's place** (the tester thought the stairs were the way)?

**3. Places past bosses.** In Universal Tracker:
- Tower of Mysidia Chest 3 should wait for Tellus's needs.
- Duggle, Gronoa Shrine and Sanctissimus Shrine should wait for Lux's (five members, four continents, a group heal or a revive).
- Lake Ryusei, the Forest Path and the Wandering Lands should wait for Ignis's.

Some of these came from positions only. **Please check them in game:**
- Is Dragon's Maw's south door the way in from most of Pharm, and do all seven chests and Shard 4 lie past Intangir's box?
- What does the Rogue Magitek Weapon's box block?
- Can the airship land on Pharm's plateau, by Lake Ryusei? If it can, the plateau needs Ignis or the Airship, as Dirnado does.
- Are Earth Shrine Chests 4 to 6 past Belmodar?
- Is Catacumba Cave (west Gronoa, low ground) on Gaberada's side?

**4. Magicite.** **Do World Map Shinies 4 (Dirnado) and 189 (Pharm) send a check** and give the pop-up's item, not a Magicite Shard? **Do bosses stay out of logic until Magicite comes?**

**5. Bosses on Normal.** **Do they feel fairer?** The double-action bosses now need one more member in logic, and Normal's bosses are a little lower and weaker. Note your party's size and levels for a fight that felt wrong either way.

Send the `[FFRAP]` lines of the log and any crash folder.

## Round 75 test plan (mod 0.59.0 build 2dc8cf35, world 0.28.0 build ea6ac2e8)

**Install:** copy `FFRArchipelago/Scripts`. For the Resonance Stone chest and the Tablet Shard fix, also copy `dist/ff_resonance.apworld` into `custom_worlds` and generate a new seed. The radar and boss zone fixes work on the old seed too.

**0. The builds.** The log should say `version 0.59.0 (build 2dc8cf35)` on load, and with the new apworld `client: world version 0.28.0 (build ea6ac2e8)`.

**1. The radar tiers.** With one Progressive Radar the log says `radar: level 1 (flag 702 true, step 20, found 13)`.
- **Do treasures 1 to 5 all ping at once?** Dig one out of order, such as 3. The log shows found go to 12 and back to 13. **Do the rest still ping?**
- With the second radar, found 22 and step 40: **do 6 to 9 ping too?** With the third, found 31 and step 50: **10 to 13?**

**2. The Resonance Stone chest (new seed).** Open Mt. Reizan's Chest 3. **Does it send a check and show the pop-up, with no Resonance Stone?**

**3. Tellus in the Tower of Mysidia.** Walk into the zone from the east or west side. The log line for map 3200 should end with `walk off`. **Does the fight start, with no walking?** If it says `walk kept`, the game did not take the change; tell me.

**4. Tellus in the Forest Path (map 3271).** The zone is a line across the path near the north end, about 30 m west of the north exit (the door at 2215, 39680 that leads to the world map). The other one is in the Wandering Lands (map 3270), at the far north end (y 102590), next to where you come in from the second Wandering Lands map (3272). Either one is the fight, and winning it once counts. **Does walking through the Forest Path's north end start it now?** If not, `ffrap_status` near the spot, and the log, will help.

**5. Elfdrit in Gronoa Shrine.** The zone is longer and deeper now. **Does it still start the fight where it did before?**

**6. Oblivion Palace in Universal Tracker (new seed).** **Do the Palace's chests come into logic as shards come in, up to the 99-shard chest?**

Send the `[FFRAP]` lines of the log and any crash folder.

## Round 76 test plan (mod 0.59.0 build 1c03b1ed, world 0.28.0 build 6df97dd3)

**Install:** copy `FFRArchipelago/Scripts`. For the Tellus name, also copy `dist/ff_resonance.apworld` into `custom_worlds` and generate a new seed. The zone fix works on the current seed.

**0. The builds.** The log should say `version 0.59.0 (build 1c03b1ed)`, and with the new apworld `client: world version 0.28.0 (build 6df97dd3)`.

**1. Boss zones on the first pass.** Go to a boss you have not fought, with no shiny or chest on the way: Tellus in the Forest Path, Elfdrit, Lux or Ignis. The story boss line should end with `1 zones turned on`. **Does the fight start the first time you walk into the zone?**

**2. Tellus's name (new seed).** **Does the Forest Path's fight send "Forest Path: Tellus"?**

Send the `[FFRAP]` lines of the log and any crash folder.

**Round 77, first try (mod 0.60.0 build 8ef015af, world 0.29.0 build e63e4438, 2026-11-17).** The user's own new seed.
- **The Archipelago new game started in chapter 1, at the Earth Cave.** The log said `open world start is off`. The user had deleted `ap_in.txt` for the new seed while the client was open and connected. The client writes the seed line once, on connecting, so the mod never heard of the new seed. It took the old seed from `ap_state.txt`, with no settings, and ran the plain prologue skip.
- The old save read "not linked to the seed": right, as it is the old seed's. Steam Cloud upload errors at the same time were IPv6 connections failing on Steam's side (`Steam/logs/cloud_log.txt`, "failed to issue"), not the save.

**Round 77, second build (mod 0.60.0 build a659ff7d, world 0.29.0 build 08eba742):**
- **The skip waits for the client (mod).** The automatic prologue skip runs only once a seed line has come in this run (or with `ffrap_openstart on`). Until then it says once: "connect the client to this seed. The prologue skip waits for it". The story holds at 1005, so connecting late works. The title notice says the same when no client has written yet.
- **A deleted `ap_in.txt` is written again (client).** While connected, the client checks that the file exists and, if not, writes the seed, the settings, every item from index 0 and the scouts again. The mod already rereads a new file from the top and applies items by index, so nothing is granted twice.

**Round 77, a crash (mod 0.60.0 build a659ff7d, 2026-11-17 10:30).** On a new seed (Zoldaad start), about a second after walking from Zoldaad Castle's courtyard (2111) into the castle (3160).
- `UECC-...D8790B61`: an access violation in UE4SS's `FName::ToString`, reading 0x100, from a UObject handle's `__index` in a game-thread Lua loop (`process_simple_actions`), one Lua `pcall` deep. The same signature as round 71's second crash.
- The last mod lines are the map change and `chest blanking: 0 rows`. Nothing else ran that logs.
- **The stack does not say which mod's loop it was.** FFRS_QoL was on too (MapMarkers 1), with eight game-thread loops (`gameLoop`), and its HUD keeps widgets from tick to tick and asks them `IsValid()` (`hudWidget`); its own comment says they "may be garbage collected" after a map change. That is the pattern that crashed this mod in round 71. Round 71's crashes had no other mods in, so this mod is not cleared either.

**Round 77, third build (mod 0.60.0 build 08cabc86):** for 12 ticks (6 s) after each map load, `ap_trace.txt` gets a line before each step of the mod's two loops (`map load`, `tick`, `items`, `loot`, ..., `tick done`). After a crash, a last line without its `done` names this mod's step; a `done` as the last line means the crash was in another mod's loop.

**Round 77, a second crash (mod 0.60.0 build 08cabc86, 2026-11-17 13:07), with FFRS_QoL off.** Going from the world map (1000) into the dungeon 3050, within a second or two of the load.
- `UECC-...E3BA7FB5`: the same stack as the first, `FName::ToString` reading 0x100 from a UObject handle's `__index`, in `process_simple_actions`, one Lua `pcall` deep.
- `ap_trace.txt` ends `map load`, `fast tick`, `fast tick done`. This mod's loops were not running when the game crashed.
- The log's last lines are BPModLoaderMod spawning the level's mod actors, ModSettings' last.
- **The likely cause is ModSettings' Lua (`Mods/ModSettings/Scripts/main.lua`), as round 63 suspected.** On each new hint strip (`WBP_ModSettingsHint`, shown at every level load), `NameBothKeys` queues callbacks at 50, 200, 800 and 2000 ms. Each runs `pcall(function() if not hint:IsValid() ...)` from `ExecuteInGameThread`: one `pcall` deep, as on the stack. When the hint is freed before a callback runs, `hint:IsValid()` reads freed memory. Round 63's deck crash and round 71's two crashes had the same shape and timing, and ModSettings was in `mods.txt` then too.
- The fix is in ModSettings: keep the hint's path (`hint:GetFullName()`) and find it again with `StaticFindObject` in each callback, as this mod does since round 72.
- **From the ModSettings Blueprints (dumped off-line with its pak beside the game's):** `ModActor`'s BeginPlay creates the hint when the panel's **Hint on map load** toggle (`HintOnLoad`, on by default) is on, adds it to the viewport, and removes it after a `Delay`. The actor keeps it in its ubergraph frame, so that hint may not be freed in the 2 s. A second cause fits as well: the ModSettings Lua runs its `ExecuteWithDelay` callbacks on UE4SS's async thread, and they call `ExecuteInGameThread` in the same Lua state that the game thread runs. That is the race that crashed this mod at random in round 29. `BP_ModSettings.Toast` also removes every hint on screen and makes a new one, held only by the viewport.
- **This mod cannot patch it.** Each UE4SS Lua mod has its own Lua state, so this mod cannot reach ModSettings' callbacks. The only lever is to turn off ModSettings' `HintOnLoad` toggle, which is the player's choice in another mod, is saved, and leaves the thread race in place. The user's call: list it as a known conflict. The README and the playtester guide say to turn off **Hint on map load** (F10), or to set `ModSettings : 0` in `mods.txt`.

## Round 77 test plan (mod 0.60.0 build 08cabc86, world 0.29.0 build 08eba742)

**Install:** copy `FFRArchipelago/Scripts`, and copy `dist/ff_resonance.apworld` into `custom_worlds`. Close the client before deleting anything in the mod folder (it now writes `ap_in.txt` again if you do not), and start it again after. Generate a new seed for the names and logic. The mod parts also work on a 0.28.0 seed. Keep `ap_state.txt` this time.

**0. The builds.** The log should say `version 0.60.0 (build 08cabc86)`, and the client `world version 0.29.0 (build 08eba742)`.

**1. The save stamp.**
1. Load your linked save from round 76 with the new mod. The log should say `stamp: N items` once, N the items you have. Save the game.
2. Close the game, rename `ap_state.txt` to `ap_state.old.txt`, start the game and connect. Load the same save. **Does it link by itself (`save is stamped with this seed`) and grant nothing again?**
3. If you have a second PC with Steam Cloud, load the save there. **Same question.**
4. Put `ap_state.old.txt` back afterwards if you like; it is no longer needed for stamped saves.

**2. Grandshelt island.** With Lanzelt open and Grandshelt locked, fly over the land at the north end of the stone bridge (around World Map Shiny 127). **Is the shadow red there?** Then check that landing on Lanzelt's coast south of the bridge still works.

**3. Boss scaling.** Fight a boss you know well, and note the party size. The scale line in the log ends with `(n in the party)`; **is n the number in your battle party?** (If it counts reserve members too, the cut never applies.) Change the party size on the field; the log should show a new scale line. **Do bosses feel right on HP? Do physical skills keep up with magic?** Libra on a late boss gives the HP to compare with Siren's 2,434,404.

**4. Readable names.** **Are the new names in the client and Universal Tracker easy to find in game?** Note any that send you to the wrong place. `data/location_names.tsv` has a `name` column for your own names.

**5. Probes for next round (when you pass by):**
- **Mt. Thunderclap ladder:** stand by Lid's shortcut ladder (the invisible one) and run `ffrap_inspect BP_MapGimmick_StringLadder001_C`. Then the same at the top of the climb. Send the log lines.
- **Wind Shrine Chest 1 and Waterfall Way Chest 5:** if you go there, a screenshot of what stops you.
- **Nameless Ruins Tellus:** if the fight starts only on a second pass, send the log from entering the map to the fight.
- **The final duel without Rain:** if you reach the tower top without Rain, say what happens in the 1-v-1.

**6. If the game crashes:** send `Mods/FFRArchipelago/ap_trace.txt` with the crash folder and the log, before starting the game again (the next map load rewrites it). To test the ModSettings finding, turn off **Hint on map load** in the F10 panel, or set `ModSettings : 0` in `Mods/mods.txt` (this turns off only its Lua key binding; the Blueprint panel and its Toast stay), then go in and out of maps for a while.

Send the `[FFRAP]` lines of the log and any crash folder.

**Round 77 results (mod 0.60.0 build 08cabc86, world 0.29.0, 2026-11-17).** The user's own seed, levels 1 to 30, and a level 1 cheat-scaled run to the end.
- **Save stamp:** it seems to work. Steam Cloud's servers had trouble that day, so the second-PC test waits.
- **Grandshelt island:** not tried. Next round, with the players' feedback.
- **Boss scaling:** much better. The party size cut works. Only levels 1 to 30 were played.
- **Readable names:** the user set their own names in `data/location_names.tsv`. They are final for now.
- **Mt. Thunderclap ladder:** no one climbs an invisible ladder. At the top of the cliff an Examine prompt lets the ladder down, as in the base game, and the player can then climb it. Only the ladder's mesh is missing. `ffrap_inspect BP_MapGimmick_StringLadder001_C` gave the first ladder of the class, uid 18 (`BP_MapGimmick_StringLadder_C_0`, lowered, no condition), not uid 20. Uid 20's `VisibleCondition` is `{flag:205}`, the flag Lid's payment sets (event `C02_205`, story 2040). On an open start flag 205 is off, so the mesh stays hidden. Setting flag 205 would also lower the shortcut from the start, so it is not done. A cosmetic issue, left for later.
- **Wind Shrine Chest 1 and Waterfall Way Chest 5:** reachable. The players missed them.
- **Nameless Ruins Tellus:** the fight starts on the first pass now.
- **The final duel without Rain:** it worked, and the goal was sent. This was on a level 1 run with cheat scaling, so a normal levelled save is still to be tried.
- **Crashes:** two, both in the ModSettings Lua mod (see above). It is a known conflict in the README and the playtester guide.

## Round 78 test plan (mod 0.61.0 build d9576a0a, world 0.30.0 build 33c2ffa5)

Side quests as locations (`docs/side_quests.md`) and the Mechabo start (IDEAS.md idea 33).

**Install:** copy `FFRArchipelago/Scripts` (it has a new file, `quests.lua`), and copy `dist/ff_resonance.apworld` into `custom_worlds`. Generate a new seed with `include_side_quests: true` in the yaml (it is off by default). Keep `shuffle_visions` on.

**0. The builds.** The log should say `version 0.61.0 (build d9576a0a)`, and the client `world version 0.30.0 (build 33c2ffa5)`. On the first load of the seed's save the log should say `quests: N reward rows set to the pop-up's stand-in`. There are 43 rows, and N may be twice that, as the game holds the rows in two tables.

**1. Rear Support, Ahoy! (Grandport Harbor, Lanzelt; short).** Talk to Zile, deliver the 4 Turbo Ethers at the quest board, and finish the quest.
- **Does the reward pop-up show the Archipelago item?** The log should say `check quest:13`.
- **Do you still get the 500 gil, and no Magicite Shard?**

**2. A vision quest.** Any of The Shield of the Weak (Charlotte, Grandshelt), Victoria Revivified (Mysidia) or Errand's End (Amelia, after Token Legacy). At the end: **does the pop-up show the Archipelago item, with no vision and no Magicite from the quest?** The vision should come only when its Archipelago item arrives.

**3. Secrets Unearthed (Chloe, Felicitas), if you pass by.** At the end: **is the pop-up the Archipelago item, and does the Magicite Shard still come with it?**

**4. Mechabo (Dwarven Forge, Dirnado).** The log should say `mechabo: progress 16 set to 10` once on the seed's save. **Is Verun at the forge?** Does talking to him play his first meeting, or go straight to the repair request? **Does "Arise, Mechabo!" show in the quest log?** These three quests are not locations yet.

**5. Probes, when you pass by:**
- **The Phantom Train and the Weapons Factory** (Zoldaad): can you get in on our start? The Call from Beyond (from the Imperial Residences) and O General! My General! need them.
- **Mog Tag (Mysidia):** one catch gives a check (`quest:34`); the next two tiers give `quest:35` and `quest:36`.
- **Any quest:** note any whose reward came out wrong: the vanilla item, two pop-ups, or none.

**6. If the game crashes** in a quest's reward scene, send the crash folder, the log and `Mods/FFRArchipelago/ap_trace.txt`. The vision quests' rows are rebuilt from an empty list, the step most likely to go wrong.

Send the `[FFRAP]` lines of the log.

**Round 78 results (mod 0.61.0 build d9576a0a, world 0.30.0 build 33c2ffa5, 2026-11-17).** The user's seed with `include_side_quests` on, started on foot in Olderion with the airship parked. Also the log of FieryBlizzard, a pre-release player on v0.29.0 (mod 0.60.0 build 08cabc86). The notes are in `.reference/2026-11-17/`. The user did not get to every quest yet.
- **Side quests work.** Six quests sent their checks: Medicinal Mission (29), Nichol's Duty (4), The Tide from the Sky (21), Last Respite (5), A New Leaf (0) and the vision quest The Shield of the Weak (28). The vision came only from its Archipelago item. On the normal quests the pop-up showed only the Archipelago item, and the logic held. Log: `quests: 86 reward rows set to the pop-up's stand-in` (43 rows in two tables).
- **Quests with a stat bonus or an esper showed the stand-in Potion.** On Nichol's Duty, Last Respite and A New Leaf the pop-up said Potion, and the Archipelago item came in the feed after it. These are character quests, and the counter moves at the start of a long reward scene. The mod waited 30 s for the pop-up and gave up (`no chest pop-up on screen` for quests 0 and 5). On quest 4 it wrote into the stat bonus dialog, which also says "obtained" but has no item line (`text set (no item line found to hide)`), and the item pop-up after it kept the Potion. The Potion itself comes on every quest: it is the stand-in the game's pop-up needs.
- **Mechabo:** `mechabo: progress 16 set to 10` once, as planned. Verun and the quest log not checked yet.
- **Checks sent with nothing picked up.**
  - The user: Colosseum Shard 2 (`shiny:2016:2`) 3 s after entering the Colosseum for the first time. No pop-up came (`no chest pop-up on screen`).
  - FieryBlizzard: after the Sanctum of Cecil (10211), groups of world-map shinies were sent each time they boarded the airship: 49, 57, 58, then 5, 24, 25, 100 and 102, which are on other continents, and later 1, 3, 4, 7, 21, 22, 82, 99, 104, 105, 127, 128, 130 and 150. Each group came with `locks: 6 boxes on the airship's shadow list (0 -> 6)`, the airship being made again. Their map marker mod's "looted" count did not move for them, and three pick-ups later had no check line: those shinies were still in the game, and the player picked them up after their checks were out. Three Wind Shrine chests (`chest:2130:1`, `:3`, `:4`) were also sent 3 s after a first arrival.
  - What read them as taken is not known. A shiny is sent when the live actor's `m_IsOpen` is true or the save's own row for its map says open, and a scouted shiny on the map also on the save's row alone. The log did not say which. The chests go by `m_IsOpen` alone, so for them it was the live actor.
- **Dragon's Maw was in logic at the start, Intangir was not.** With the airship, the world let the airship stand in for Intangir for all of Dragon's Maw (round 74's rule for its north door). The user: every chest there is past Intangir. FieryBlizzard's run agrees: from the south door they met Intangir before any chest, then Chests 7 and 6, then the Rogue Magitek Weapon, then Shard 4 and Chests 5, 3, 4 and 2, out of the north door, and Chest 1 by the north door on the way back in.

## Round 79 test plan (mod 0.61.0 build 5f81a706, world 0.30.0 build a1ccfcdb)

**The fixes:**
- **Mod: a chest or shiny is sent only with the player near it.** One read as taken farther than 1500 units from the pawn waits until the player walks up to it. Each one held is logged once a visit: `shiny:1000:100 reads taken (live open, save row true), 21345 from the player; not sent until the player is near it`. Each check line now says what read it as taken: `check shiny:1000:47 (live open, save row true, 120 from the player)`. Chests carry their place now (`x`, `y` in `game.LiveChests`).
- **Mod: a quest's pop-up waits through the reward scene.** It counts down only while the field is on screen, and it writes only into a dialog with the item line, so the stat bonus dialog is left alone.
- **World: every location in Dragon's Maw needs Intangir** (`AFTER_BOSS` in `tools/gen_apworld_data.py`): its seven chests, Shard 4 and the Rogue Magitek Weapon. World Map Shiny 149 by the north door still needs Intangir or the airship.

**Install:** copy `FFRArchipelago/Scripts`, and copy `dist/ff_resonance.apworld` into `custom_worlds`. Generate a new seed for the Dragon's Maw logic; the mod parts also work on the round 78 seed.

**0. The builds.** The log should say `version 0.61.0 (build 5f81a706)`, and the client `world version 0.30.0 (build a1ccfcdb)`.

**1. Early checks.** Play as usual, and board the airship often. Look for `reads taken` lines in the log.
- **When one shows, is the shiny or chest still there?** If it is, pick it up: the check should go out then, with a pop-up. Note which signal the line names (`live open`, `save row true` or `save row only`).
- **Does any check go out with nothing picked up?** The check line says how far the player was.
- A shiny you picked up should still be sent at once, with its pop-up, as before.

**2. Quests with a stat bonus or an esper.** Nichol's Duty, Last Respite or A New Leaf (on a new seed), or any other character quest. **Does the last pop-up show the Archipelago item now?** The log should say `chest pop-up for quest:N: text set, item line hidden`. The stand-in Potion still comes, as on every quest.

**3. Dragon's Maw.** In Universal Tracker, Dragon's Maw should be out of logic until Intangir is. **From the north door, can you reach any chest before a fight?** If you can, those chests need the airship only, and the logic is stricter than the game.

**4. The quests from round 78's plan** that were not done yet: Rear Support, Ahoy!, Secrets Unearthed, Mechabo (is Verun at the forge, does "Arise, Mechabo!" show), the Phantom Train and the Weapons Factory, and Mog Tag.

Send the `[FFRAP]` lines of the log.

## Round 80 changes so far (mod 0.61.0 build cac73e78, world 0.30.0 build a1ccfcdb)

Built during round 79, before its results. The plan gets the round 79 fixes too.

**The change:**
- **Mod: the Oblivion Palace safes open with no talk to the princess** (IDEAS.md idea 37). Safe *n* opens at story counter 43 >= 11 + *n*. The mod holds that counter at 10 plus the steps the shards pay for, held plus turned in. The shards stay in the bag. A talk to her still takes them and plays her talks at 28, 60 and 99 turned in.

**Install:** copy `FFRArchipelago/Scripts`. No new seed needed: the apworld is unchanged.

**To test:**
- **First try (build 7c4eba1d, 2026-11-18):** the user's save had 6 shards turned in (counter 12) and 4 held, so the 9-shard safe should open. It did not: the mod read the turn-ins on the world map, where the game says 0, and not again in the palace (`palace: 4 shards held, 1 steps paid, progress 43 at 12`). Fixed in build cac73e78: turn-ins are read in the palace only (IDEAS.md idea 37).
- **0.** The log says `version 0.61.0 (build cac73e78)`. In the palace: `palace: N shards held, T turned in, K steps paid, progress 43 at X`, with X = 10 + K. Before the first visit, `not read yet turned in`.
- **1. Walk in with no talk.** Holding shards, enter the palace without talking to her. **Can you open each safe your shards pay for (3 shards for the first, 6 for the second, and so on), and no more?** Each should send its check.
- **2. A safe in view.** Stand in the palace and receive a shard that pays for a new safe. **Does that safe open at once, or only after you leave and come back?**
- **3. The princess.** Talk to her once. **Does she take the shards and skip the "earned a chest" scenes?** The `palace:` line should then read 0 shards held, with the same steps paid. If you reach 28 turned in, does her milestone talk play?
- **4. A save from before.** On a save where you already turned in shards the old way, the counter should stay where it was or go up, never down.

**Results so far (build cac73e78, 2026-11-18):**
- **Walk in with no talk: works.** On the user's save (6 turned in, 4 held), the 9-shard safe opened.
- **A safe in view: only after a new visit.** Three shards sent from Archipelago while in the palace opened the next safe only after leaving and coming back. Then it opened at once. Left as it is (IDEAS.md idea 37 has the likely fix).
- **The princess and an old save:** not tried yet.

**Round 79 results (mod 0.61.0 build cac73e78, world 0.30.0 build a1ccfcdb, 2026-11-18).** The user's seed, on foot, no airship yet.
- **Early checks:** none so far. No airship yet, so the boarding case is untested.
- **Token Legacy (quest 6) still showed the stand-in Potion.** The order on screen: the reward pop-up (Potion), then the stat bonus box, then the Archipelago item in the client. So the reward pop-up comes first, not last. The log has `check quest:6` at 11:19:12 and no pop-up line at all: the check came after both pop-ups had closed, and a shiny's pop-up replaced the waiting one later.
  - **Why:** the reward row `ChrEv_0070_006_01` gives the item, completes the request and sets counter 7 to 60, all in one row. The game applies the counter after the row's pop-ups. Secrets Unearthed (quest 16) set its counter before its pop-up, which is why it worked.
  - **Fix (build 42898077):** `quests.lua` now has each quest's reward `map` and the counter's value `before` the reward row, from `quest_steps.tsv` (Mog Tag has several and gets none). While a quest's counter reads `before` on its map, an item pop-up in an event there is that quest's: the mod writes it before the check (`chest pop-up for quest:6 before its check: ...`) and the check later writes nothing.
- **The Weight of Mercy (quest 20)** went out 17 s after Secrets Unearthed, in the same town, and its pop-up was never found (`no chest pop-up on screen`). Not asked about yet.
- **Dragon's Maw:** not in logic yet.
- **Quests:** Rear Support, Ahoy! and Secrets Unearthed worked. The Phantom Train and the Weapons Factory are open; not done yet. Mog Tag not reached.

**Round 80, a crash (build cac73e78, 2026-11-18 11:20:03).** On the world map, about 5 s after walking out of Zoldaad (2102). FFRS_QoL (MapMarkers 1) and FFRBestiary were on; ModSettings is gone.
- `UECC-...B474475`: an access violation in `RC::LuaType::push_intproperty`, reading 0x230440020. A Lua loop read an int field (`obj.Field`) of a freed object. The C frames show the loop's callback, then two Lua `pcall`s, then the read.
- `ap_trace.txt` ends `tick 3840 tick done` at 11:20:03. That was the 12th tick after the load, the last one the trace covered, so it cannot say whose loop it was.
- **The shape fits this mod's loops** (`every` → `pcall(tick)` → `pcall(step)`) **and FFRS_QoL's world-map loop** (`guarded` → `pcall(fastWorldMap)` → `wldMapId` → `pcall(function() return s.WldMapId end)`, an int field). The minidump holds no Lua state, so it cannot tell them apart.
- **Build 42898077 traces all the time:** one file handle, unbuffered, started again at each map load and every 4000 lines (about 90 s). The fast tick has two more steps (`fast: pop-up`, `fast: scans`).

## Round 81 test plan (mod 0.61.0 build 27ed563a, world 0.30.0 build a1ccfcdb)

**Install:** copy `FFRArchipelago/Scripts`. No new seed: the apworld is unchanged.

**0. The build.** The log should say `version 0.61.0 (build 27ed563a)`. Build 27ed563a is 42898077 plus the `ffrap_empty` probe (step 4).

**1. A character quest's pop-up.** Token Legacy is done, so try another with a stat bonus: Nichol's Duty, Last Respite, A New Leaf, or any character quest. **Does the first pop-up (the reward) show the Archipelago item?** The log should say `chest pop-up for quest:N before its check: text set, item line hidden`, then `check quest:N`.

**2. Normal quests still work.** On The Weight of Mercy or any town quest: one pop-up with the Archipelago item, and one `chest pop-up for quest:N` line.

**3. The round 79 and 80 items still open:** early checks once you have the airship, Dragon's Maw, the Phantom Train and the Weapons Factory, Mog Tag, the princess talk, and an old save's counter.

**4. Probe: empty rewards (IDEAS.md idea 15, way 1), on a save you can reload.** Save first. `ffrap_empty` makes rewards give nothing, in place of 1 gil or the Potion. A game restart undoes it. Each case asks: **does it open, is there a game pop-up (and what does it say), does the check go out, and is it still taken after you leave and come back?**
- **A chest:** in a dungeon with a closed chest that is a location, run `ffrap_empty chest`. The log lists the chests marked and `empty: N chest rows emptied`. Open one.
- **A shiny:** where a shiny is still there, run `ffrap_empty shiny`, then pick it up.
- **A quest:** before the last step of a quest, run `ffrap_empty quest <id>`, with the id from the check line (`quest:20` is 20). Finish it. **Does the quest still complete in the quest log?** The Weight of Mercy (20) or any town quest will do.
- `ffrap_empty off` puts chests back to 1 gil.
- If it works, the mod can drop the 1 gil and the Potion and show its own text when a check goes out. If an empty chest will not open or is not saved as taken, the idea is out.

**5. If the game crashes:** send `Mods/FFRArchipelago/ap_trace.txt` with the crash folder and the log, before starting the game again. A last line without its `done` names this mod's step. A `done` last means another mod's loop. If the crashes keep coming on the world map, try a session with FFRS_QoL off (`enabled.txt` out of its folder).

Send the `[FFRAP]` lines of the log.

**Round 81 results so far (build 27ed563a, 2026-11-18).**
- **Empty chest (step 4):** `ffrap_empty chest` in map 3140 marked 5 chests (`15 chest rows emptied`: 5 rows in 3 tables). Chest 3 opened, its check went out, and **the game still showed its own "obtained" pop-up, with the item line**. The mod wrote the Archipelago text into it and hid the line, as with 1 gil. The user: it worked.
- **Empty shiny:** `ffrap_empty shiny` emptied shinies 10 and 11. Shiny 10 opened and showed the game's pop-up, which the mod rewrote. No new check: the save had been loaded from before a later save (`82 applied (was 83)`), and shiny 10 had been sent already. The mod shows the pop-up again for a known check, and sends nothing.
- **What this means for idea 15:** way 1 does not take the game's pop-up away. It takes away the 1 gil and keeps the pop-up for the mod to write into. The remaining questions: what the hidden item line said (blank, or "0"), and whether an empty chest is still taken after leaving and coming back.
- **The 0 gil:** the user saw "0 gil" on the empty chest's item line before the mod hid it. So an empty chest shows a "0 gil" pop-up, not a blank one.
- **Empty quest (Rogue Rebel, quest 30):** `ffrap_empty quest 30` emptied its reward row (`2 reward rows`, the row in two tables). The game still showed an "obtained" pop-up with an item line, and the check went out 3 s later. What the line said was not seen: the mod wrote it first.
- **The quest pop-up fix works in game.** Rogue Rebel also sets its counter after its pop-up: `chest pop-up for quest:30 before its check` at 12:03:22, `check quest:30` at 12:03:25. Without build 42898077's fix, this quest would have shown the Potion.
- **No Magicite and no Rose Circlet came, and the quest log shows Rogue Rebel complete.** So the pop-up was the empty row's own, as with chests, and the quest log's prize list gives nothing by itself.
- **Way 1 works for chests, shinies and quests:** an empty reward opens or completes as normal, the check goes out, and the game still shows its pop-up for the mod to write into. The 1 gil and the stand-in Potion are not needed. Not tried: the radar treasures and the boss rewards, which use the Potion too.

**Built after these results (mod 0.61.0 build 1d6caf0a, world 0.30.0 build dbf83717):** chests and shinies are blanked to nothing (`ItemId -1, ItemNum 0, Money 0`) in place of 1 gil, and each quest reward row loses the location's item (`item` in `quests.lua`) in place of the stand-in Potion. Gil and a second item in a quest row stay, as before. The radar treasures and the boss rewards keep the Potion: they were not tried empty. The `ffrap_empty` probe is gone. The apworld changed only in its game page (no more 1 gil).

## Round 82 test plan (mod 0.61.0 build 26b6adfa, world 0.30.0 build dbf83717)

**Install:** copy `FFRArchipelago/Scripts`, and copy `dist/ff_resonance.apworld` into `custom_worlds` (only its game page changed; the round 79 seed still works).

**0. The builds.** The log should say `version 0.61.0 (build 26b6adfa)` and `chest blanking on for this save: N rows changed`; the client `world version 0.30.0 (build dbf83717)`. `quests: N reward rows without the location's item`.

**1. Chests and shinies.** Open a few chests and pick up a few shinies. **Does each show the Archipelago item, with no gil line?** A chest without a scout would show "0 gil".

**2. Quests.** Finish any quest. **One pop-up with the Archipelago item, the quest complete in the log, and no vanilla item?** A quest with gil (Rear Support, Ahoy!, The Weight of Mercy) should still pay its gil.

**3. Leave and come back.** After opening chests in a dungeon, leave and come back. **Are they still open?**

**4. The round 81 plan's steps 1 to 3 and 5** still stand (character quest pop-ups, the open items from rounds 79 and 80, the crash trace).

**5. Probe: an Archipelago entry in the main menu (IDEAS.md idea 38).** Build 26b6adfa is 1d6caf0a plus `ffrap_apmenu`. It needs no pak. FFR Bestiary can stay installed: its entry should stay too. Each step that writes logs an `apmenu:` line before it runs, so if the game crashes, the last `apmenu:` line names the step. A game restart undoes all of it. In game, on the field:
1. `ffrap_apmenu info`. Send `Mods/FFRArchipelago/ffrap_apmenu.txt`.
2. `ffrap_apmenu on`. Open the main menu. **Is there an Archipelago entry above System? Does it show its name, or "???" with a lock?** Pick it: **does the System page open?** That is expected for now.
3. If the entry is missing or shows "???", walk into a town or out to the world map so the menu is built again, and look again. If it is still wrong, restart the game and try `ffrap_apmenu on vision`, which uses a tag the game registers.
4. `ffrap_apmenu info` again (the file is written again). Send it with the log.
5. `ffrap_apmenu layout tutorial`, then open the entry again. **What opens?** Then try `layout option` and `layout journal`. With each one open, run `ffrap_apmenu tree` and send `ffrap_apmenu.txt` (each run writes over the last). `ffrap_apmenu screens` logs which screens exist and which is activated.
6. With the entry's screen open, `ffrap_apmenu text`. **Does "Archipelago test page" show anywhere on it?**
7. After each layout, open System, Quests and Bestiary. **Do they still look and work as before?**

Send the `[FFRAP]` lines of the log.

**Round 82 results, step 5 (the main menu probe, build 26b6adfa, 2026-11-18).** Steps 1 to 4 were not reported yet. The files and screenshots are in `.reference/2026-11-18/`.
- **The entry works with no pak.** `ffrap_apmenu on` (our own tag, never registered) added the row, put it before System and added it to the menu subsystem's maps in one tick. The scene list went from 8 to 9: FFR Bestiary's entry was there already, and both stayed. The user: "the menu looks good so far".
- **The screen can be changed from Lua.** `layout` wrote the soft class with `Conv_SoftClassPathToSoftClassRef` into both the table row and the subsystem's copy, and read it back. Tutorial, Options and Journal each opened from the entry.
- **Each screen opens empty**, as its Blueprint's defaults, since our row has no view model:
  - Tutorial: one framed window with "TITLE", a white image box, "TEXT", two arrows and "1/1" (`WBP_Tutorial`: `Text_Title`, `SizeBox_2` with the image, `SizeBox_1` with `Text_Description`, `Overlay_ButtonNext`, `Overlay_ButtonPreview`, `HorizontalBox_215` with the page count).
  - Options: the whole Options window with its tabs and empty rows. It is built on `WBP_TitlePanelLayout` (`Text_Title`, `Spacer_101`, `NamedSlot_93`), the same panel FFR Bestiary takes over in Help.
  - Journal: the Quests page's two columns with "Goal", "Summary" and "Text" lines. It is the Quests page's own class, so the pool may hand our changes to the real Quests page.
- **Text can be added.** `text` put a TextBlock into the Journal screen's root Overlay, at its top left.
- In the trees, visibility 3 is HitTestInvisible and 4 is SelfHitTestInvisible.
- **The choice: the Tutorial screen.** It is one window, it is not a main menu page of its own, and FFR Bestiary does not use it.

**Built after these results (mod 0.61.0 build 0c2a8b95, world 0.30.0 build 109145bc):**
- `ffrap_apmenu page`: the entry opens the Tutorial screen. The mod sets its title to "Archipelago", hides the image box, the arrows and the page count, and puts the seed's state in the description. Each tick it writes what differs from the screen, so if the game fills the screen again, the page comes back.
- The page lists the goal, the tower lock (party members, Visions, Crystal Fragments), checks done of the total, items received, Tablet Shards held, the continents open and locked, the kinds of locations, and the start.
- The client sends two new lines when they change: `cfg goal <kind> <shards> <shards needed>` and `cfg checks <done> <total>`.

## Round 83 test plan (mod 0.61.0 build 6a38c39e, world 0.30.0 build 91d7b935)

**Install:** copy `FFRArchipelago/Scripts`, and copy `dist/ff_resonance.apworld` into `custom_worlds`. Only the client changed, so the round 79 seed still plays. The client will warn that the seed's build is not its own; that warning is expected this time.

**0. The builds.** The log should say `version 0.61.0 (build 6a38c39e)`; the client `world version 0.30.0 (build 91d7b935)`.

**First try (build 0c2a8b95, apworld 109145bc, 2026-11-18).** The entry opened the Tutorial screen, but it stayed blank: "TITLE", the white box, "TEXT". The page lines in the log were right (goal, tower 2/6, 7/12, 2/10, checks 113 of 497, 117 items, 16 shards, 5 continents open). The log said `apmenu: page: no Text_Title or Text_Description on the screen`: `GetWidgetFromName` found neither, on the layout or on `WBP_Tutorial`. The round 82 `tree` walk did reach them (it follows `GetChildAt` and each user widget's `WidgetTree.RootWidget`). **Fix (build afd59819):** the page finds its parts with that same walk. A miss now logs how many widgets the walk saw.

**Second try (build afd59819, apworld 91d7b935, 2026-11-18).**
- **The page works** (screenshot). One window titled Archipelago, the image box, arrows and page count gone, all 10 lines shown. Long lines wrap: the text box is narrower than the window.
- **The second open was blank and stuck.** The user opened the page (13:10:17), closed it, opened a chest (`check chest:3001:0`, a Tablet Shard came in, 118 items), and opened the page again. The log says `apmenu: page written` at 13:10:57, so the screen was there and activated and got the new text. But only the main menu's background showed, and Back did nothing. Only Alt+F4 got out.
- **Likely cause:** the menu pools one screen per row (`PushSettings.bUsePooling`, copied from System's row). The Tutorial screen is a pop-up the game makes for each tutorial, and the second time the menu handed back the same one. Its closing animation most likely left it faded out, with its input still bound. Not proven: the log has no opacity line.
- **Changes (build 64aeef0d):**
  - Our row's screen is not pooled: `layout` (and `page`) set `bUsePooling` false in the row and the subsystem's copy, and log it (`pooling false`).
  - The page logs and undoes a faded-out window (`apmenu: page WBP_Tutorial render opacity 0 -> 1`).
  - `ffrap_apmenu state` logs the screens (activated, visible, visibility, opacity) and the menu's scene stack.
  - `ffrap_apmenu close` deactivates our open screen: a way out without Alt+F4, if the console still opens.

**Third try (build 64aeef0d, 2026-11-18).**
- The page opened, closed, and opened again, and showed the new numbers (checks 115, 119 items, party 3/6). The second time, Back did nothing.
- `bUsePooling` false changed nothing: the second open was the same screen (no new `page title` lines). The menu's screen container keeps the widget anyway.
- The log confirmed the fade: `page layout render opacity 0.0 -> 1` on the second open. Setting it to 1 made the page show, but it still would not close.
- `ffrap_apmenu state`: our screen activated, visible, opacity 1, and the menu's scene stack `Root, FFRAP`. So the menu still had our page open.
- `ffrap_apmenu close` (DeactivateWidget) took the screen away but left the menu on its empty background with the stack unchanged. Only Alt+F4 got out.

**What the Blueprint does (dump with `DUMP_BYTECODE=1`, `WBP_TutorialLayout`):** it is an EnhancedUI activatable (`CPP_EU_WBP_Activatable`). `OnRequestOpen` plays `A_Open`, and the end of `A_Open` calls `FinishedOpen`. `OnRequestClose` plays `A_Close`, and the end of `A_Close` calls `FinishedClose`. Its `OpenStateProperty` and `CloseStateProperty` have `IsEnableDefaultFinisheCall` false, so the screen itself must call the finish. On the second open the screen sat at opacity 0, the end of `A_Close`: the menu activated it again but never asked it to open. Most likely its open/close state still said closed, so Back's close request was dropped and `FinishedClose`, which the menu waits for, never came.

**Changes (build da0d250c):**
- When the page finds our screen activated at opacity below 1, it calls the screen's own `OnRequestOpen`, once per opening, and logs its state first: `apmenu: page screen at opacity 0 (IsOpeningProcess ..., IsClosingProcess ..., IsCanInput ..., bIsCanceling ...); OnRequestOpen`.
- `ffrap_apmenu close` calls `OnRequestClose`, the way Back does, instead of `DeactivateWidget`.
- `ffrap_apmenu state` adds those four flags.
- The `bUsePooling` write is gone.

**Fourth try (build da0d250c, 2026-11-18).** No change for the player: the second open still would not close. The flags told why.
- On the second open: `IsOpeningProcess false, IsClosingProcess true`. **The first close never finished.** Back asked the screen to close (`A_Close`, then `FinishedClose` at its end), but the menu turned the screen off at once, so `FinishedClose` never ran and the screen stayed "closing". With `IsEnableInProcessingStateChange` false, the next open was refused (opacity 0), and so was the next close.
- Our `OnRequestOpen` call played the open, but the state stayed "closing".
- `ffrap_apmenu close` (`OnRequestClose`) did finish a close: 2 s later the screen was off and `IsClosingProcess false`. But the menu's scene stack still ended with our scene, so the menu stayed on its empty background. It does not wait for a late `FinishedClose`.
- `inspect_WBP_TutorialLayout_C.tsv`: the class chain is `WBP_TutorialLayout_C < CPP_WBP_Tutorial < CPP_WBP_MuchaActivatable < CPP_EU_WBP_Activatable < CommonActivatableWidget`. `FinishedOpen`, `FinishedClose`, `OnRequestOpen` and `OnRequestClose` are callable. Both `OpenStateProperty` and `CloseStateProperty` have every switch false.
- The game's exe names `PushScene`, `PopScene`, `RequestScene` and `OnFinishedSceneOpen`, most likely on `CPP_VM_MainMenu`, which holds `SceneDataStack`.

**`inspect_CPP_VM_MainMenu.tsv` (a run still on build da0d250c, 2026-11-18):** the view model has `PopScene()` (no arguments), `CloseMenu()`, `SetScene(tag, option)`, `TurnScene(advance)`, `OnFinishedSceneOpen()` and `GetCurrentScene()`. `AllSceneDataList` holds our row (10 scenes with FFR Bestiary's). Bestiary's row uses the Journal view model and `CPP_JournalSceneOption`; ours is System's copy (no view model, `IsFillScreen` true). The run showed the same stuck second open, as expected for that build.

**Changes (build 6a38c39e):**
- The page sets our screen's `CloseStateProperty.IsEnableDefaultFinisheCall` to true, so the base class finishes a close itself, the moment Back asks. The next open should then start from "closed", and the menu's own open should play.
- A fallback: a screen that is off but still "closing" for 1.5 s gets `FinishedClose`, logged as `apmenu: screen off but still closing (...); FinishedClose`.
- The page asks `OnRequestOpen` only when no open is under way.
- `ffrap_apmenu close`: with our screen open, `OnRequestClose`. With it already off but the menu still on our scene, `CPP_VM_MainMenu:PopScene`.
- `ffrap_apmenu state` adds `close finish`.

**Fifth try (build 6a38c39e, 2026-11-18): works.** The page opens and closes again and again, and Back works each time. The log was not sent, so it is not known whether the default finish was enough on its own, or the `FinishedClose` fallback also acted. The fallback logs `apmenu: screen off but still closing` when it does.

**1. The page.** In game, run `ffrap_apmenu page`. The log lists the page's lines (`apmenu: page line: ...`). Open the main menu and pick Archipelago. **Does one window show, titled Archipelago, with the lines and no white box, arrows or "1/1"?** Send a screenshot. **Do all the lines fit, or is the text cut off?**

**2. The numbers.** **Do the goal, the tower counts, the checks and the continents match the client and the game?** Open a chest or receive an item, then open the page again. **Do the checks and items received go up?** **Open and close the page three or four times: does it show each time, and does Back always work?** On the second open the log should say `page screen at opacity 0 (...); OnRequestOpen`, and the window should fade in. The log should say `page CloseStateProperty.IsEnableDefaultFinisheCall true` on the first open. On the second open it should say nothing about opacity. If Back does nothing, open the console, run `ffrap_apmenu state`, then `ffrap_inspect CPP_VM_MainMenu` (it writes `inspect_CPP_VM_MainMenu.tsv`), then `ffrap_apmenu close` (once, and again if the screen goes but the empty background stays). Send the log and the file.

**3. Nothing else changed.** After the page, open System, Quests, Bestiary and System > Help, and look at a tutorial from Help. **Do they look and work as before?** A tutorial from Help should still show its own picture and text.

**4. The round 82 plan's steps 1 to 4**, if not done yet.

**5. A new game before the client.** With a new seed, start an Archipelago new game first and connect the client while the game waits on the prologue. Open the first chest. **Does the client send the check without a restart?** This is the 2026-11-18 fault below.

Send the `[FFRAP]` lines of the log.

**Found on 2026-11-18, the first play of a new seed (`.reference/2026-11-18/UE4SS_first play - client did not receive item.log`).** The client did not send a chest check until it was restarted. The game was right: it reported the check. The client dropped it.
- The user had cleared `ap_in.txt` and `ap_out.txt` for the new seed, but `ap_state.txt` still named the old seed. So the game started, wrote `hello` and `seed 92996...` to `ap_out.txt`, and linked the new game to the old seed (09:17:25, "this new game is linked to the seed"). The story then went 1000 -> 1005, so `ap_out.txt` was 4 short lines.
- The client connected and wrote the new seed to `ap_in.txt`. Before the mod saw it, the client read the old 4-line file to its end.
- At 09:17:43 the mod logged `new session 41007...:0:1 (was 92996...:0:1)`. It emptied `ap_out.txt` and wrote `hello`, `seed 41007...` and, in the same tick, `applied 0 ok flag 1421 = true` (item 0, 09:17:43.477). The new file was 80 bytes, the old one 72.
- The client noticed a new file only when it was shorter than what it had read. This one was longer, so the client read on from byte 72, past the new `seed` line. It kept the old seed as the scope and dropped every line after it: `story 8000` and `check chest:2020:0` (09:18:06). A restart read the file from the top, which is why it fixed it. `/resync` would also have.
- **Fix (client, world build 91d7b935):** the client keeps the start of `ap_out.txt` through its first `seed` line (`out_file_head`). When that start changes, the mod started the file over, and the client reads it from the top. A game restart appends `hello` and `seed` to the same file, so its start stays the same and nothing is read twice. `tests/client/test_out_file.py` plays the log's files; the old client fails it.

## Round 84 build notes (mod 0.61.0 build dc66cdd9, world 0.30.0 build 91d7b935)

**Built after round 83 (the page works):** the Archipelago page is a normal feature now.
- The entry is added with no command, whenever the mod runs. Its steps are logged until it is first in the menu; putting it back after the game loads its table again is quiet.
- The row opens the Tutorial screen as soon as it is added. The extra tags and screens of the probe are gone, and so are `info`, `layout`, `screens`, `text` and `page`.
- The page's text box is 1180 wide (it was 750), so the long lines should no longer wrap.
- The page's text is made only while the page is open.
- `ffrap_apmenu off | on | state | close | tree` stay, for when something goes wrong.

**Round 84 results (mod 0.61.0 build dc66cdd9, world 0.30.0 build 91d7b935, 2026-11-18).** The log is the user's paste of the `[FFRAP]` lines.
- **Build check:** passed. The log shows both builds, and `apmenu: AddRow FFRAP_Archipelago ...; scene list 7 -> 8, before System` at the title screen, before any save.
- **The Archipelago page:** works. It appears above System beside Bestiary, the lines fit, it opens and closes again and again with the counts going up, and it is still there after going back to the title. System, Quests, Bestiary and Help work as before. It also showed on a save not linked to the seed (slot 1).
- **A new game before the client (round 83 step 5):** passed with the client fix (world build 91d7b935).
- **Empty rewards (rounds 81 and 82):** passed. Chests and shinies show the Archipelago item with no gil, dungeon chests stay open, town and character quests show one pop-up and complete (`quest:13`, `quest:4` with `before its check`).
- **Distance guard (round 79):** passed. `chest:3080:3 reads taken (live open), 66886 from the player; not sent until the player is near it`, and the check came at the chest (`101 from the player`).
- **Oblivion Palace (round 80):** passed. 6 shards held were turned in at one talk (`palace: 0 shards held, 6 turned in, 2 steps paid`), and the two safes paid for opened (`chest:2031:0`, `chest:2031:1`).
- **Mog Tag (round 78):** the checks came (`quest:34`, `quest:35`) with the right items. But the pop-up said "You obtained a vision!", and the log says `chest pop-up for quest:34: no chest pop-up on screen`. Why: each Mog Tag reward row holds only the location's item (`33:1`, `25001:1`, `25002:1`), so the patch left it empty. An empty row shows a vision pop-up, which the mod does not find. The character quests are empty too, but their pop-up is written before their check, while the game's own item pop-up is up. **Fix (build a87aac00):** a quest with no `before` keeps the stand-in Potion in a row that would be left empty, so the game shows its item pop-up and the mod writes into it.
- **Verun (round 78):** Verun was at the Dwarven Forge and asked for the Ipooh drops, but "Arise, Mechabo!" was not in the quest log. Why: the quest log is fed by each event row's `RequestStateSettings` (Accept, Proceed, Complete). The story row the skip never plays, `C02_219_02`, holds the Accept of request 17. Setting counter 16 to 10 brought Verun, but nothing accepted the quest. **Fix (build a87aac00):** `G.MechaboPatch` puts an Accept of request 17 first in Verun's `C02_MechaboLvUp_00_yet` (he asks for the drops) and `C02_MechaboLvUp_00_ItemGet` (the drops delivered). The rest of the chain is the game's own: it accepts quests 26 and 27 itself.
- **Logic and scaling (rounds 77 and 79):** passed. Dragon's Maw, the stone bridge shadow, and the boss balance above level 30.
- `menu: DT_OP_GameSetting could not be loaded` came twice in a seed's save, minutes apart (14:01:58, 14:46:24). The Options rows were there each time the user looked. Not looked at yet.

**From the user, with round 84:**
- A save not linked to the seed should play as the game made it, with our settings off and the Archipelago page gone, and come back on `/bind` (this reverses round 57). **Built (a87aac00):** on such a save the mod writes the game's own rates and encounters (`settings: the game's own, for a save not linked to the seed`), scaling was already off there, and the page leaves the menu (`apmenu: taken out of the menu`). A linked save, or `/bind`, brings both back. The Options rows stay on the Options screen for now (idea 39).
- A player asked for a way to count shards without the princess's long talk. **Built (a87aac00):** the page says `Tablet Shards: N held, M turned in` (turned in once the palace has been read in this run) and `Oblivion Palace safes: R ready to open, O opened; the next needs S shards in all`, from counter 43 and the safes' checks.
- Fast travel from dungeons. `DA_WldMapParameter`'s `FastTravelProperty.ConditionBehaviorList` has three conditions: the map type (dungeons refuse, `CommonDialog_034`), an event under way, and a place not visited. **Built (a87aac00):** on a seed's save the map type condition travels, with the usual confirm dialog (`fast travel: allowed from dungeons`). The other two stay. Other saves get the game's rule back.
- The Airship item should make the airship a fast travel place. **Built (a87aac00):** with flag 1431 on, the mod marks maps 20001 (the airship) and 20002 (its deck) known and visited (`airship: maps 20001, 20002 marked visited, for fast travel`). Which map the Map screen lists for the airship is not known yet.
- Wording: "Archipelago needs ..." is now "You need ..." in the continent and tower notices. The client's `Told the game what N location(s) hold` line is gone; it was still in the client.

**Round 85 results (mod 0.61.0 builds a87aac00 and 05f33eda, world 0.30.0 build 84e053e7, 2026-11-18).**
- **Build check:** the client first reported world build 91d7b935 (the new apworld was not installed yet), then 84e053e7.
- **A save not linked to the seed:** the page left the menu and the settings went back to the game's own (`settings: the game's own, for a save not linked to the seed`). Loading the linked save, and `/bind`, brought both back. Two things were still on there:
  - The continent locks: `locks: boxes placed for grandshelt, lanzelt, ...` on the vanilla slot, and `ferry: 6 port choices written` from its unlock flags, which are all off.
  - An `ffrap_scale 1` set on the linked save: the seed's own scaling goes off on such a save (`scale: off`), but a hand-set scale did not.
  - **Fix (build b93912a5):** on such a save `locksOn()` is false, so the map load places no boxes. The boxes placed before the save was known, the crossings and the ferry's closed ports come off once per save (`locks: off for a save not linked to the seed (N ferry choices put back)`, `G.FerrySync(true)`). An `ffrap_scale` goes off there too (`scale: ffrap_scale is off for a save not linked to the seed`).
- **Shards on the page:** the numbers were right, but the wording was confusing. The user asked for two lines only: the shards collected, and the Oblivion Palace chests ready to open, with "Safe" renamed "Chest" in the location names too. **Built (b93912a5, world c5fec06a):** `Tablet Shards: N collected` (the shards the seed has sent, or held plus turned in when that is more) and `Oblivion Palace Chests: R ready to open`. The 23 palace locations are now "... N-Shard Chest (...)".
- **Fast travel:** works from dungeons, including one with a boss. Receiving the Airship marked 20001 visited (`airship: maps 20001 marked visited`; 20002 was visited already), and the airship can be fast travelled to.
- **Verun:** "Arise, Mechabo!" still did not start, and three Ipooh kills did not count; Verun still asked for two. The rows were patched (`mechabo: 4 rows of Verun's first step accept its quest`: two tables). Why: request 17's own row in `DT_RequestData` has `AcceptCondition` `{progress:16}==0&{progress:0}>=2120`, and the start had set the counter to 10, so the Accept was refused. Its quest-board step, quest 1001 on board 1000, is "Ipooh" x2 (`ClearConditionList` ID 55), which most likely counts kills only while the quest is accepted. **Fix (b93912a5):** `G.MechaboPatch` also sets request 17's `AcceptCondition` and `Occurrence.Condition` to `{progress:16}==10`.
- **Wording:** `The way is closed. You need ...` shows.
- **Oblivion Palace on an older save (round 80):** no old Archipelago save to test. A vanilla save worked the vanilla way.
- **Options screen probe (build 05f33eda):** every command worked. `ffrap_apmenu options` opened the full Options screen from our entry; changing a setting worked there and in System > Options; Back returned to the menu. `tabs only` left out the other tabs and `tabs all` put them back, so the tab list is read at each open. `text` brought the page back.
- **The log on a late bind:** binding a save near the end of a seed wrote about 80 `reads taken` lines, one `sync: check` line for each of 225 checks, and two lines for each of 280 items. **Built (b93912a5):** the far-away reads of one scan share a line, the first five by name; `sync from save: N new checks` stands alone; with more than 10 items waiting, the feed says `Receiving N items from Archipelago` and `Received N items` in place of a line each, and the stamp is logged once at the end. The per-item `item N ...: ok` lines stay.
- After the bind, `chest pop-up for boss:9014: no chest pop-up on screen`: a pop-up was armed for a check that came from the save. Harmless; not looked at yet.

**Round 86 probe (build b93912a5):** `ffrap_apmenu mode ap|game`, the Options screen as our page (idea 39).

**Round 86 results (mod 0.61.0 build b93912a5, 2026-11-18).**
- **Build check:** the apworld the client loaded was not `c5fec06a`, though the new one was copied. `tools/build_apworld.py` still makes `c5fec06a` from this commit, and the client reports the build of the package it loaded (`version.py`, from its `archipelago.json`). So an older copy was loaded: most likely a Launcher or client that was not restarted, or a second `ff_resonance` world elsewhere (another `.apworld` in `custom_worlds`, or a `worlds/ff_resonance` folder).
- **A save not linked to the seed:** passed. The locks came off (crossings and ferry too) and `ffrap_scale` went off there; the linked save got its locks and the seed's scaling back.
- **Palace names:** passed. A new seed has "... N-Shard Chest (...)" in the client and Universal Tracker.
- **Palace chests on the page:** it said `0 ready to open`, Universal Tracker showed none in logic, and the chests from III on were closed in the save. Not a bug in play. The nearly-finished save bound at 15:58 (round 85) sent `chest:2031:0` to `2031:19` as checks from its own opened chests, so for this seed those locations are done. The page counts chests paid for whose checks are not sent, as the tracker does. The two screens said 61 and 67 collected: the text page was made before a palace visit in that run (turned in not known yet), the Options headings after it (61 held + 6 turned in).
- **Options page probe:** passed. `mode ap` gave one tab named Archipelago with our settings and the page's lines as headings, and none of the game's rows (screenshot). System > Options showed the same while it was on. `mode game` and `text` put everything back.
- **Late bind log:** passed. One feed line for the backlog, one line per scan for far-away pick-ups, no `sync: check` lines.
- **Verun:** passed. "Arise, Mechabo!" showed in the quest log, two Ipooh kills finished it, and the reward was the vanilla Magicite Shard (the quest is not a location). Lid had no new skill, even after `!getitem` added her. That is the game's own: the quest's rows (`C02_MechaboLvUp_00` to `_01`) give no ability. Lid's first Mechabo skill, Mechabo Tackle (404110), comes from `C02_MechaboLvUp_03`, the second step of "Mechabo Evolved". Whether a step's ability reaches Lid while she has not joined is not known.
- **Found looking at Lid:** the open start never runs the story's ability rows. Each character's `C08_817_01` ability, Rain's chapter 6 and 8 abilities and Lid's `Lid_LB2_Get` are missing (IDEAS.md idea 40).

**Round 87 build (mod 0.61.0 build 5acddc01):** the Archipelago entry is the Options screen made our page, switched by a `SetScene` pre-hook and back by the tick, with our rows out of in-game System > Options (IDEAS.md idea 39). Before the round was played, the user asked for two tabs: the page now has Settings (the Gameplay tab) and Seed (the Sound tab, its rows hidden, holding the headings). The first build of the round, ad155ef2, had one tab.

### Round 87 (mod 0.61.0 build 5acddc01, apworld 0.30.0 build c5fec06a)

- **Build check:** passed. After a full restart the client and the mod both showed apworld build c5fec06a, so last round's mismatch was a client still running the old world.
- **Two tabs:** passed, with one fault. Both tabs showed and the player could switch between them, and the Seed tab looked right. On the first open the Settings tab showed the game's rows and not ours; on the next open it showed ours. The log shows the hook wrote the right rows (`mode ap: 21 game rows hidden, 10 heading rows on the Seed tab`) 6 s after the save loaded. Later in the run, `menu: DT_OP_GameSetting could not be loaded` showed that the table was gone for a time. The likely cause: the game loaded the table again after the hook wrote it, and a fresh copy has the game's rows and no changes of ours.
- **Tabs with keyboard and gamepad:** passed, except that a gamepad cannot scroll the Seed tab. No heading row takes the cursor, and the list scrolls with the cursor.
- **System > Options after the page:** passed, every time and in either order.
- **New counts:** passed.
- **Title screen Options:** passed (our rows and the game's under Gameplay). **From the user:** having the settings at the title screen but not in game System > Options could confuse; keep them only in the Archipelago entry.
- **Closing the menu from the page:** passed.

**Round 88 build (mod 0.61.0 build ac15f02e):**
- Our setting rows are in `DT_OP_GameSetting` only while the page is open. They are added when it opens (into whichever copy of the table the game has then) and removed when it closes, so the title screen's Options and System > Options never show them. The tick no longer puts them back.
- While the page is open, each tick checks that the tables still hold the page (`APMENU.Written`) and writes it again if not, logging it once.
- `ffrap_apmenu seedrows command` probe: the seed's lines as Command rows, which may take the cursor.

### Round 88 (mod 0.61.0 build ac15f02e, apworld 0.30.0 build c5fec06a)

- **Build:** passed.
- **First open soon after a load:** passed. Settings showed our settings on the first open. The log once said `apmenu: the Options tables were loaded again with the page open; mode ap: already so`, just after `ffrap_apmenu seedrows command`: the probe command had put the tables back while the page was open, and the page wrote itself again.
- **A setting kept after close and open:** passed.
- **Neither Options screen has our settings:** passed, in game and on the title screen.
- **Seed lines as Command rows:** passed. The cursor moves down the lines and a gamepad scrolls the tab. **From the user:** the Command rows look and feel better than the headings; keep them.
- **Mog Tag:** failed again, now explained. The game's pop-up ("You obtained: Potion", the stand-in) comes first, then the screen fades and the quest completes. The check (`check quest:34`) came after the pop-up, and 30 s later the mod found no pop-up (`no chest pop-up on screen`). Mog Tag had no early pop-up: each tier's reward runs at two counter values (0 or 10 for the first), so the generator gave it no `before`.
- **The Call from Beyond:** showed "You obtained a vision!", and the real reward was the scouted Phoenix Pinion. Its early pop-up waited for map 3121, where the chain starts, but `ChrEv_0410_007_01` moves the player to map 2100 (`TransitionLocation`), and the reward row `_007_02` runs there. The log shows `map 3121 -> 2100`, then `check quest:25`.
- **O General! My General!:** passed.
- **Mechabo Tackle:** failed in both tries (Lid in the party, and Lid added after). Not yet clear: Mechabo Tackle comes from `C02_MechaboLvUp_03`, which runs at counter 16 = 30 with flag 219, the second delivery of "Mechabo Evolved". The round 88 checklist asked for "the first step", which is `_02` and gives no ability. The log did not show the counter.
- **Steam Cloud:** passed. A stamped save on a second PC linked by itself (`save is stamped with this seed`) with no items given twice.

**Round 89 build (mod 0.61.0 build c9dab8b2):**
- The seed's lines are Command rows by default.
- `quest_steps.tsv` has a new column, `at`: the map each row runs on, following any row on the way that moves the player. The early pop-up uses it (The Call from Beyond: 2100).
- A quest's `before` can be several values, with `flags` that must be on too: Mog Tag's tiers are `{ 0, 10 }`, `{ 20, 30 }` and `{ 40, 50 }`, with flag 545 (the chase). The early pop-up is written once per quest.
- A reward row left empty keeps the stand-in Potion, for quests with an early pop-up too.
- The Quests screen's Rewards name the scouted item: the location's entry in `DT_RequestData`'s `Prize` becomes a text entry (ID 0), as "Attribute Bonus: Fina" is.
- The log shows Verun's counter, flag 219 and whether Lid has Mechabo Tackle, each time one changes.

### Round 89 (mod 0.61.0 build c9dab8b2, apworld 0.30.0 build c5fec06a)

- **Build and Seed tab:** passed. The log showed `version 0.61.0 (build c9dab8b2)` and `command row` lines with no console command.
- **Quest rewards:** passed. The Rewards list named the Archipelago item, the other rewards stayed, and the log said `quests: 28 quest rewards show the location's item` once.
- **Save not linked:** passed. `quests: 28 quest rewards back to the game's own`, and the screen showed the game's rewards.
- **Mog Tag:** passed. `chest pop-up for quest:35 before its check: text set, item line hidden`, then `check quest:35`.
- **The Call from Beyond, played again:** the game's Potion pop-up showed. The quest's check had been sent in round 88, and the early pop-up left out quests whose check was sent. The log shows `map 3121 -> 2100` and no pop-up line, so the map fix itself was not tested.
- **Mechabo Tackle:** not reached. The log shows counter 16 at 10, then flag 219 on (the Ipooh drops delivered), then 20 ("Arise, Mechabo!" done), and never 30. Mechabo Tackle comes at 40: talk to Verun at 20 to start "Mechabo Evolved" (30), deliver 3 Dhorme Chimera drops (quest 1002), and talk to him again.
- **Steam Cloud:** passed in round 88 (moved here from the open list).

**From the user, round 89:** item names in Archipelago's colours (light blue filler, dark blue useful, purple progression, red trap), in the item feed, the chest and reward pop-ups and the Quests screen; the name only.

**Round 90 build (mod 0.61.0 build 87f4d742, apworld 0.30.0 build 88874051):**
- The early quest pop-up is written for a quest played again from an older save, its check sent already: once per loaded save.
- The client sends each item's flags and name with its item line, and with each "Sent" message.
- `ffrap_feed colors on` (probe, off at each start): a feed line becomes a row of three TextBlocks, with the item's name in its colour, written into the block's fields before it is on screen.
- `ffrap_popup probe` and `ffrap_popup colors on [attr]` (probe): the chest pop-up's colours (IDEAS.md idea 42).

### Round 90 (mod 0.61.0 build 87f4d742, apworld 0.30.0 build 88874051)

- **Builds:** passed, both in the client and in the mod's log.
- **Feed colours:** passed. `ffrap_feed colors on` showed the four test lines with each name in its colour (`feed colours test: ok, ok, ok, ok`), and real received and sent lines coloured only the name. **From the user:** bold the name too; the colours alone can be hard to read at a glance.
- **Pop-up probe:** the message (`Text_Message`) has no decorators: `DecoratorClasses: 0`, `InstanceDecorators: 0`. `RTBD_TextStyle` is not used there.
- **Pop-up colours:** the name changed colour, but to black. With no decorator, `<text color="...">` is a run whose style the block has no row for, drawn in a fallback style. The colour table also had no rows: `AddRow` with a Lua table added none (`0 colour rows`).
- **Quests screen:** no colours, as expected; it was not built.
- The side quests wait until the colours are done (the user).

**Round 91 build (mod 0.61.0 build ec671324, apworld unchanged, build 88874051):**
- Feed colours are on by default, and the item's name is bold (the SystemText font's Bold typeface).
- `ffrap_popup colors on` (probe): the message keeps the lines without the name ("You found Alice's:"), and the name's line goes into a row of our own TextBlocks under it in the dialog's VerticalBox, centred and styled as the message (size 18, letter spacing 4). The row is removed when the pop-up closes. The markup and colour table code is gone.
- `ffrap_quest colors on` (probe): each Rewards line showing a scouted item gets our row beside its text block (`AddChild` on the block's parent panel), and the block is collapsed. A line the list reuses for another reward gets its own text back.

### Round 91 (mod 0.61.0 build ec671324, apworld 0.30.0 build 88874051)

- **Feed colours with bold names:** passed, with no command.
- **Pop-up colours:** passed. The log showed each `popup step:` and `text set, item line hidden, the name in its colour` for two chests in a row; the old name was gone from the second.
- **Quests screen colours:** not working. "Dream of an Idealist" showed its scouted item ("Blessed Pendant", our text line: no icon, no count) in white, and the log had no `quest colours:` line at all. The search found no line to colour and logged nothing when it found none, so it is not known whether it saw the reward lines, their text block, or the text.

**Round 92 build (mod 0.61.0 build 5d85e80c, apworld unchanged, build 88874051):**
- Pop-up colours are on by default (`ffrap_popup colors off`).
- The Quests screen probe logs what it sees each time that changes: `quest colours: seen: N reward lines, M on screen: "text" (scouted), ...`. It takes a line's block by its name or by its text (the first text block under the line that shows a scouted label).

### Round 92 (mod 0.61.0 build 5d85e80c, apworld 0.30.0 build 88874051)

- **Pop-up colours by default:** passed, on every chest and shiny of the run.
- **Quests screen colours:** not yet. The probe found the reward lines (`seen: 7 reward lines, 2 on screen`), but under each line on screen it found `no text block`. The text block sits in the entry panel's named slot, which the walk down from the line did not reach.
- **The Call from Beyond, played again:** passed. `chest pop-up for quest:25 before its check: text set, item line hidden, the name in its colour`, then `check quest:25` (the user: good now).
- **Mechabo:** Verun showed only "..." and no quest marker, and "Arise, Mechabo!" was not active. This run was a new seed's save with counter 16 at 10, so the step there is "Arise, Mechabo!" (2 Ipooh drops), not "Mechabo Evolved". The log does not say whether the quest log holds request 17.

**Round 93 build (mod 0.61.0 build 2dcd20c4, apworld unchanged, build 88874051):**
- The Quests screen probe finds the reward texts as CommonTextBlocks whose path is in a reward line. In a one-child slot our row takes the block's place (`SetContent`), and the block goes back when the line shows another reward; in a panel it goes beside the hidden block (`AddChild`).
- The `mechabo:` line also gives the quest log's state of quests 17, 26 and 27 (open, done, not started, not in the log), from the save's `request.DataMap`.

### Round 93 (mod 0.61.0 build 2dcd20c4, apworld 0.30.0 build 88874051)

- **Quests screen colours:** not yet. The probe logged `seen: 0 reward texts` when it was turned on and never changed, so no CommonTextBlock whose path is in a reward line was found while the screen was open. Off-line since: the line's own `SetText` writes `CommonTextBlock_194` (a variable of the line), and the entry panel (`WBP_IconEntryLayoutPanel`) holds it in its named slot `Slot_33_Content`.
- **Verun:** `quest 17 open` from the load, so "Arise, Mechabo!" is accepted, but Ipooh kills did not count (the user). Request 17's first step is "Defeat two Ipoohs near the Dwarven Forge": board quest 1001, a hunt of unit 55 (`DeliveryQuantity` 2). Its progress is in the save's `questBoardList` (`State`, `KilledCount`), which the log did not show.

**Round 94 build (mod 0.61.0 build 8aafe048, apworld unchanged, build 88874051):**
- The Quests screen probe takes each line's block from the line's `CommonTextBlock_194` property, or else from the entry panel's `GetContentForSlot("Slot_33_Content")`, and logs which (`by property`, `by slot`, `no text block`).
- The `mechabo:` line also gives board quest 1001's state (none, ordered, met, done, failed) and its kills.

### Round 94 (mod 0.61.0 build 8aafe048, apworld 0.30.0 build 88874051)

- **Quests screen colours:** found but not shown. The blocks were found by the line's property (`"Blessed Pendant" (scouted) by property`), and the log said `coloured: Blessed Pendant (in a NamedSlot)`. On screen the name showed white, then went. The block's parent is a NamedSlot, which holds one child: `AddChild` failed, but UE4SS gave back a null object, which Lua takes as true. So the block was hidden and our row went nowhere.
- **Verun:** the hunt was never ordered. The line read `quest 17 open, ... board quest 1001 none, kills 55 x0`, and three Ipooh kills right outside the Dwarven Forge's back exit did not count. The story event that accepts request 17 (`C02_219_02`) holds only the Accept, so the order is not in the event's data; a save that had played the story had it ordered (round 86).

**Round 95 build (mod 0.61.0 build f04c0650, apworld unchanged, build 88874051):**
- A slot from `AddChild` or `SetContent` counts only when `IsValid()`. In a NamedSlot our row takes the block's place (`SetContent`).
- On a seed's save, for each of Verun's open quests, the board quests of its current step (`DT_RequestData` `ProgressList[step].QuestList`) that read none are set to ordered in the save's `questBoardList`, and the log says `mechabo: board quests N ordered, so their kills count`.

### Round 95 (mod 0.61.0 build f04c0650, apworld 0.30.0 build 88874051)

- **Quests screen colours:** passed. Each scouted line showed the name in its colour and bold (`coloured: Blessed Pendant (in a NamedSlot, in its place)`), and switching quests put the game's lines back. **From the user:** the colour comes a second late each time; can it be at once?
- **Verun, "Arise, Mechabo!":** passed. At load the mod ordered board quest 1001 (`mechabo: board quests 1001 ordered, so their kills count`); two Ipooh kills counted (`kills 55 x2`, `met`), the delivery set flag 219, and the counter went to 20 (quest 17 done).
- **Verun, "Mechabo Evolved":** passed. Talking to him again gave counter 30 and quest 26 open; the dhorme chimera hunt (1002) was ordered by the game itself (no `ordered` line for it); after the delivery the counter went to 40 and Lid had Mechabo Tackle.
- **From the user:** "Arise, Mechabo!" gives no skill; it repairs Mechabo and starts the gather quests. "Mechabo Evolved" gives the first skill, Mechabo Tackle. Round 88's "no Tackle" came from a checklist that asked for the wrong step: the counter never passed 20. The one real fault was the first hunt (1001), never ordered on the open start (round 94); the game orders the later hunts itself.

**Round 96 build (mod 0.61.0 build c2d4d794, apworld unchanged, build 88874051):**
- Quests screen colours are on by default, and quiet in the log: the first line coloured, and any line not coloured. `ffrap_quest colors on` logs every line again.
- `ffrap_quest instant on` (probe): a hook on the reward line's own `SetText` (a Blueprint function, so the hook runs after the text is written) colours each line as the game writes it.

### Round 96 (mod 0.61.0 build c2d4d794, apworld 0.30.0 build 88874051)

- **Quests screen colours by default:** passed, with one log line.
- **Instant colouring (`ffrap_quest instant on`):** passed. The hook registered, and each scouted name showed in its colour at once.

**From the user, before the next release:**
- The Research Center Ruins' key card spots become locations.
- The NPCs who give one-time rewards (the old man with the Lunar Sword and the Brigandine) become locations. Always on, no option.
- Every boss and cave master gives an Archipelago item and a Crystal Fragment, with a pop-up where the fight had none. Options: cave masters priority locations (exists, `priority_bosses`) and story bosses priority locations (new). Decided with the user: all 40 bosses give a fragment; a two-item gift is one location, both items in the pool; the Magi-tenna's NPC is a location; story bosses priority off by default.

**Round 97 build (mod 0.61.0 build 26e942ac, apworld 0.30.0 build 5daa523d):**
- **Bosses:** all 40 hold a shuffled item, story bosses included, and each gives a Crystal Fragment on a location of its own (`fragment:<group>`, AP id 7,000,000,000 + group), sent with the fight's check. `final_boss_fragments` goes up to 40 (default 14). Finish rows with no reward get the stand-in Potion, so every win shows a pop-up: the six Nameless Ruins rows, Liquid Thunder's, the two barrier fights', Intangir's, Rogue Magitek Weapon's and the Antlion's; the story bosses' shared row (`Gim_EV_Majipot_Delete_02`, also the game's Majipot row) only on their maps. New option `priority_story_bosses` (off); `priority_bosses` reads "Priority Cave Masters".
- **Lab key cards:** shinies 3220:32, 33 and 37 are locations ("Gronoa - Research Center Ruins - Level N Lab Key Card Shiny"). Each card is in the pool once; the level 2 spot needs the level 1 card, the level 3 spot both; without key item shuffle each spot keeps its card. The mod blanks them.
- **NPC gifts:** 10 one-time gifts (flags 1400 to 1413, `data/game/gifts.tsv`) are locations (`gift:<flag>`, AP id 8,000,000,000 + flag). Each row gives the stand-in; the check is the gift's flag, set before the pop-up shows, so the pop-up is written as for a cave master. A second item goes into the pool in place of a filler. The Pharm cat's gift needs Mysidia (its cat first). The Magi-tenna's NPC is a location with the radar treasures, like the radar part chests.
- Quests screen colours are instant by default (`ffrap_quest instant off`).

### Round 97 (mod 0.61.0 build 26e942ac, apworld 0.30.0 build 5daa523d), first part

The user is still playing this seed; the rest of the round's checks stay open.

- **Builds and options:** passed. Both builds in the logs; the template shows `priority_bosses` (Priority Cave Masters), `priority_story_bosses` and `final_boss_fragments` up to 40; a seed with `priority_story_bosses: true` put progression on story bosses.
- **A story boss the mod brings back:** passed. Its pop-up showed the item, both checks were sent and the fragment came; Majipots gave nothing extra.
- **Quests screen colours by default:** passed, at once.
- **From the user (logic):** Lyrical Riddles and Elven Maven were in logic from the start, but both end in the Dwarven Forge, past Liquid Thunder. A quest's steps were tested by continent only, and Dilmagia is in Dirnado, so the boss went unseen. Fixed: a step on a map past Liquid Thunder gives the quest the chests' rule (Liquid Thunder's needs, or the Airship). It also caught Beyond the Blue, The Admirable Apprentice and "Reunion".
- **From the user:** can a quest with two rewards give both as Archipelago items? Leave out the stat bonuses, unless they can be items too.

**Round 98 build (mod 0.61.0 build 22b9afbc, apworld 0.30.0 build 91355310):**
- **The Forge quests' logic**, as above (`past_boss` on the quest, from `PAST_BOSS_ON_FOOT`).
- **Second rewards:** 17 quests give a second reward, and each is a location of its own (`quest2:<id>`, AP id 6,100,000,000 + quest, "Quest: <name> - Second Reward"), with the quest's logic. 8 give gil, 2 a second item (Secrets Unearthed, Rogue Rebel) and 7 a vision. The patch takes the second reward out of the row too (a row left empty keeps the stand-in); the check sends both; the pop-up names both, one line each, each in its colour; the Quests screen names both. A vision quest's own location now holds its Magicite, which with `shuffle_visions` off used to be lost; the vision sits on the second location. The stat bonuses are not items (left as they are). The client sends `cfg quest2` from slot data `quest_second_rewards`; a seed without it keeps the old behaviour.

### Round 98 (mod 0.61.0 build 22b9afbc, apworld 0.30.0 build 91355310)

- **Builds:** passed (mod 22b9afbc, client 91355310); at load `quests: 86 reward rows without the location's item` and `quests: 45 quest rewards show the location's item`.
- **Bosses (round 97 checks):** a cave master and a boss whose fight gave nothing before both passed: item pop-up, `check boss:` and `check fragment:`, the fragment in the feed.
- **Quests screen with two rewards:** passed, both names in their colours.
- **NPC gifts:** found and checked: 1400, 1401, 1405 (with radar treasures), 1406, 1408, 1411, 1413. **Failed:** every gift showed the game's Potion. The log shows why: gift 1400's check came and no pop-up was on screen for the next 30 s; gifts 1411 and 1405 wrote into the next chest's pop-up (chest:2000:0 then had none). The check is seen only after the gift's scene has ended.
- **Not found:** the Mist Potion gift in Grandshelt Castle (1409) and the Ether gift in the Commercial District (1407), after talking to every NPC there.
- **From the user (names):** "Magiapolis - West Hall NE Alcove Chest" is in Sakura's house; the Weapons Factory "SE Jump-Stone Platform" is a conveyor platform. World Map Shiny 91 (Mysidia, between Sunioo and Salome Cave) needs the Airship.
- **From the user (colours):** items the server sends (the starting continent's unlock, `!getitem`) showed light blue, as filler. The server sends them with no classification (flags 0).

**Round 99 build (mod 0.61.0 build 0e1022be, apworld 0.30.0 build fbcc579c):**
- **Gift pop-ups:** written early: in an event on a gift's map, with its check not sent yet, an item pop-up is the gift of the nearest gift NPC within 500 units. `gifts.tsv` gains the NPC's `x` and `y`. The check writes no second pop-up.
- **Gifts 1407 and 1409** are no longer locations (`GIFTS_NOT_FOUND`); their NPCs give their own items. 8 gifts are locations.
- **Names:** "Mysidia - Magiapolis - Sakura's House Chest", "Zoldaad - Weapons Factory - SE Conveyor Platform Chest". World Map Shiny 91 is in `airship_only.tsv`.
- **Server items' colour:** an item with no location (start inventory, `!getitem`) is classed by its category in the client (`CLASSIFICATIONS`), so a continent unlock shows purple.

### Round 99 (mod 0.61.0 build 0e1022be, apworld 0.30.0 build fbcc579c)

The user played one seed on one save over two sessions: on a laptop on 2026-11-19 (with FFRS QoL), then on the desktop on 2026-11-20 (without it), about 6 h, which ended in a crash. Not every check was reached.

- **Builds:** passed.
- **Gift pop-ups:** passed, for the gifts the user could reach. A chest near a gift NPC kept its own item.
- **Server items' colour:** passed. The continent unlock showed purple and a `!getitem` filler light blue.
- **A quest that pays gil:** passed. Both rewards were named, each in its colour, and no gil was paid.
- **The Zoldaad gift (1403) was not found.** The user looked in the Slums: an NPC there had a "..." bubble but no talk prompt. Gift 1403 is a talk point in Zoldaad Castle's Dungeon (map 3150, `Dng_06Zol_43_01`, at 515, -37240), not in the Slums. Its name, "Zoldaad - Zoldaad, the Imperial Capital - ...", came from the map's group, because the map's own name is only "Dungeon". The map's chests are named "Zoldaad - Dungeon - ...". The Slums NPC is not a location.
- **Nichol's Duty (quest 4), a stat bonus and an esper:** the first pop-up showed the Archipelago item. The stat bonus and "You can now summon..." came next, and both still had the item's coloured line at the bottom. The game showed them in the same dialog without closing it. The mod removed its coloured rows only when the dialog closed.
- **Checks sent with nothing opened (the laptop, Waterfall Way 3100 and the Town of Amore 2090).** On the first scan after arrival, `chest:3100:0`, `chest:3100:4`, `chest:2090:0` and `chest:2090:2` read `m_IsOpen` true, thousands of units away. Round 79's guard held them only until the player came within 1500: they went out at 1326, 765, 1285 and 933, seconds later. 3100:0 and 2090:0 had no pop-up on screen. On a second visit, `chest:3100:3` read open the same way. None of the five had been seen closed on that visit. All five are `TreasureBox002_C`, but 18 others of that class behaved, so the class is not the cause. FFR_MapMarkers judges looted chests with `IsOpenTreasureBox`, so its "looted" count is not separate evidence. Not known yet: whether the game itself shows these chests open. Round 65 found that `IsOpenTreasureBox(map, uid)` answers from another map's row when the map has no row of its own for that uid, and a chest may take `m_IsOpen` from it when it loads.
- **Repeats from the other computer (the desktop).** The desktop's save held the laptop's openings. Each such chest or shiny read open on arrival, and the mod sent it again: 13 of them, 594 to 1412 units away, each with `no chest pop-up on screen`. The server already had them, so nothing was lost. But each one asked for a pop-up. On the first map, six repeats in the Oblivion Palace (2031) asked for one, then the player opened `chest:2031:6`: its pop-up showed `chest:2031:3`'s item, and 2031:6's own request found no pop-up.
- **The crash (`UECC-Windows-2640C6364148041C9DF9A1AF94216C1B_0000`), about 6 h in, 4 s after the airship landed on the world map (map 20001 -> 1000).** An access violation in `FFieldClassVariant::GetFName` (reading 0x600000001), inside a Lua call to a UFunction, four Lua frames deep, under a game-thread callback. `ap_trace.txt` ends with `tick done`, so by round 77's rule it was not this mod's loop. Two other Lua mods were on: FFR_MapMarkers (four game-thread loops, one for the world map's markers) and FFRBestiary (a 50 ms tick). Round 63's crashes also came about a second after leaving the world map.

**Round 99, ticked later:** the Research Center Ruins key card shinies passed (pop-ups, `check shiny:3220:32`, 33 and 37, and the doors open with the cards from Archipelago).

**v0.30.0 released** (2026-11-19, apworld 0.30.0 build fbcc579c, mod 0.61.0 build 0e1022be, from commit 81bd70a).

**Scaling late in a run (the user's notes on the round 99 seed).** On Normal strength with the game on Normal, the run became a slog at about party level 40. By 50 the user had to set both to Casual. At 60, on Casual and Casual, they could not beat the final boss (Chaotic Darkness, group 9055): its HP was high and it hit hard. Better ailment resistance would have helped, but not enough. The dump shows why it got worse with each level. From level 40 to 60 a player's Attack grows x1.4 and HP x1.5 (`DT_UnitLevelParameter*`), but the enemy curve grows Attack x2.05, Intelligence x2.4 and HP x6.9. Enemies held at the party's level pull further ahead with each level. Chaotic Darkness is level 55 in the game. Scaling put it at 60 on Casual and at 66 on Normal.

**A new game of the game's own (the user, 2026-11-20).** A plain New Game, with the client connected, started Rain at level 55. `G.SyncSlotLevel` keeps an unjoined Rain at the party's level, for the save slot's level, and it asked only `seedCfg.openworld`, which comes back from the last `ap_in.txt` at every start. The prologue's party is Fina at level 55. An audit found more writes that asked only the seed's config, not whether the save is the seed's:
- the table patches run once per save: the vision shop guard, crystals, bosses, radar, quests, gifts, Mechabo, the Antlion and Behemoth;
- the Vision Enhancement screen's hook;
- the airship's spawn condition (`{flag:1431}` in place of the game's), written on the title screen too;
- the lock boxes placed during a map load, before the save is judged (taken off a moment later, round 85);
- with no session at all, every save counted as the seed's (for `fake_ap.py` testing).

**Round 100 build (mod 0.62.0 build 31c0fe10, apworld 0.31.0 build 149e31ed):**
- **A save that is not the seed's gets none of the seed's writes.** Rain's level, the table patches, the vision screen's hook and messages from the client wait for the seed's save (`sessionSave()`). The vision shop's rows are put back. The airship's condition and the map load's lock boxes follow `save.seedExpected()`: the loaded save's verdict, or between loads the last save's, kept in `ap_state.txt` as `lastok`. With no session, only a new game from the Archipelago entry is the seed's; `fake_ap.py` writes a fake seed line and has a `bind` command.
- **The table patches cannot be taken back in a run.** A save of the game's own loaded after the seed's save in the same run says `Archipelago: restart the game before playing this save`. Scaling, chest blanking, the settings, the locks and the vision shop are put back there, as before.
- **Versions bumped for the next cycle:** world 0.31.0 (and the template yaml), mod 0.62.0.
- **Scaling past party level 30 slows down.** The level bands come from a counted level that grows 3/4 of a level for each party level above 30 (`slowFrom` and `slowRate` in `SEED_RAMP`). Level 40 counts as 37.5, 50 as 45, 60 as 52.5. At 60 on Normal, enemies are 52 to 56 and bosses 56 to 60 (were 59 to 63 and 64 to 68). On Casual, bosses are 51 to 55, a little under the final boss's own level. Power percentages are unchanged. The log's `scale:` line says `counted as`. No yaml cap: strength is already an in-game setting, and the curve should be right without one.
- **A chest or shiny never seen closed on this visit is sent only when the map's own save row says taken.** The game writes the row when the player opens one. A held one is logged once per visit, a scan's together: `chest:3100:0 reads taken (live open, save row false, IsOpenTreasureBox true); never seen closed, and the map's save row does not say taken; not sent until it does`. The `IsOpenTreasureBox` answer tells whether the chest took another map's row. One seen closed and then open is sent as before.
- **Such a one gets the pop-up only with the player within 300 units.** A repeat from another computer is still sent, with no pop-up, so the next chest's pop-up keeps its own text.
- **Pop-up rows:** the coloured names go as soon as the dialog's message is no longer the mod's. The item line stays hidden until the dialog closes, as before.
- **Gift 1403 is "Zoldaad - Dungeon - X-Potion and Mist Ether Gift"**, as the map's chests are named.

### Rounds 101 and 102 (no play yet)

**Round 101 build (mod 0.62.0 build 3245e5b1, apworld 0.31.0 build 7c8d8ec3):** every scaling strength one step softer, enemy HP cut more than Attack, and battle MRP paid at the party's level (docs/open_world.md, round 101). v0.31.0 was packaged from it (2026-11-21) but not posted. Round 102 goes into v0.31.0 too, which is packaged again after the user's pre-release testing.

**Round 102 build (mod 0.62.0 build 80d9d5af, apworld 0.31.0 build 7c8d8ec3):**
- **No version bump:** a first build bumped to mod 0.63.0 and world 0.31.1, but v0.31.0 had not been posted, so this goes into it.
- **Scaling test presets** on a third tab of the Archipelago page: a preset slider (A, B, C, Custom) and five Custom sliders. `ffrap_set preset a|b|c|custom` and `ffrap_set elevel|ehp|eatk|blevel|bpower <percent>` set the same. `ffrap_apmenu testtab off` puts the rows under Settings.
- **A `battle: won` line per battle won**, with the time off the field, the preset and the party's level.

### Round 102 and older open items (mod 0.62.0 build 80d9d5af, apworld 0.31.0 build 7c8d8ec3)

The user tested before v0.31.0 goes out (2026-11-21).

- **Builds:** passed.
- **The Scaling test tab:** it showed, and the sliders worked. Preset 2 gave `preset B normal` and stayed 2 after a restart. Custom with enemy HP 60 gave `preset custom 92/60/100/103/105`. The Graphics tab in System > Options was normal after the page closed. Problems:
  - **The page's rows came in a different order at each open.** Our rows are removed when the page closes and added again when it opens. The row map reuses freed slots last-freed-first, so rows removed in order came back reversed, and back again at the next open. The Seed lines move the same way.
  - The help text at the bottom of the screen was cut off at about 140 characters (the preset row's).
  - The user asked for the preset to move the Custom sliders, and a Custom slider to move the preset to 4. Moot: see below.
- **The `battle: won` line worked**, but the first battle said 4 in all. The prologue skip sets the save's battles-won counter to 3, the prologue's own wins.
- **Round 101 scaling (preset A, Normal):** passed. The scale line, short hallway fights, MRP per fight and bosses past level 30 ("much better"), and levels 40 to 60 with the final boss. Expert is not tried yet.
- **Round 100:** `chest:3100:3` was sent only when opened, with its pop-up; `never seen closed` lines matched what the game showed; the stat bonus and esper messages had no coloured line; a plain New Game and the user's own saves got none of the seed's writes; the seed's save then an own save asked for a restart. The second computer and the crash test are still open.
- **Rounds 97 to 99:** the Dirnado quests' logic passed in the tracker.

**The user's decisions after it:**
- Keep preset A and take the Scaling test tab out: letting every tester set their own curve would add more noise than help.
- The Seed tab gets the Graphics tab's monitor icon in place of Sound's speaker.
- White Jade Stone, Black Jade Stone, Magic Tome and Tunnel Key leave the pool: they open nothing.
- A yaml option to show `???` in white for every quest reward.

**Round 103 build (mod 0.62.0 build 7b90595e, apworld 0.31.0 build 66073f7e), still for v0.31.0:**
- The Scaling test tab, presets B and C, Custom and their settings are gone. The `battle: won` line stays, and says `save's win count N`.
- The Seed tab is the Graphics tab (`SEED_CATEGORY` 1, `DT_OP_GraphicSetting`).
- The page's rows are removed last first, so they come back in the same order (`removeRows`).
- `NOT_KEY_ITEMS` gains 20005 to 20008.
- `hide_quest_rewards` (off by default): the client sends `cfg hidequests 1`, and the Quests screen's Rewards read `???` with no colour span. The completion pop-up still names the item.

### Round 103 (mod 0.62.0 build 7b90595e, apworld 0.31.0 build 66073f7e)

The user's pre-release test (2026-11-21): every round 103 check passed. The builds; two tabs, Settings on the gear and Seed on the monitor; the same row order at each open; System > Options' own tabs normal after the page closed; the `battle: won` line with the save's win count; `hide_quest_rewards` on (`???` in white, the completion pop-up still naming the item) and off (coloured names); and no White Jade Stone, Black Jade Stone, Magic Tome or Tunnel Key in the spoiler or the tracker.

**v0.31.0 packaged** from these builds (2026-11-21). The open items carried over in `docs/playtesting.md` go to the user and the v0.31.0 testers.

### A tester's full seed on v0.31.0 (2026-11-22)

The first full seed by a tester to the goal (Normal scaling, progression balancing 65). Their `UE4SS.log`: about 7.5 hours from the start to `Goal complete!`, the last battle at party level 30, 107 battles won (median 36 s off the field, 90% under 3 minutes), 286 checks (121 chests, 120 shinies, 14 bosses with their 14 fragments, 12 crystals, 3 gifts, 2 radar), side quests off. No errors.

What they said: fun and well-rounded; early and mid game fast, late game fine; status effects hard with no Ribbon and few cures; Magicite tight but fair; they took level scaling for a gate at first; their partner's items felt late. They asked for a save folder per seed and a PopTracker pack (IDEAS.md, ideas 11 and 47). The pool findings are idea 48.

**Round 104 build (mod 0.63.0 build c02e6de5, apworld 0.32.0 build 94562703):** the first change after v0.31.0, so both versions move. The pool gains 2 Ribbons and 13 enemy-only accessories (`data/pool_additions.tsv`), 9 extra Magicite (`extra_magicite`), and an early healing vision (`early_healing_vision`). The additions take the cheapest filler, and the pool keeps one filler item per excluded location (IDEAS.md, idea 48). The mod changes only its version.

### Round 104 (mod 0.63.0 build c02e6de5, apworld 0.32.0 build 94562703)

The user tested (2026-11-23). Every check passed:
- Builds.
- The spoiler log had the 2 Ribbons, the enemy-only accessories and 3 more of each Magicite tier.
- A healing vision was in sphere 1 of the player's own world.
- A Ribbon and an imbue charm received from Archipelago went into the bag under accessories and could be equipped.
- `extra_magicite: 0` with `early_healing_vision: false` gave the old Magicite count and no early vision.

**Round 105 build (mod 0.63.0 build 395095c2, apworld 0.32.0 build e38986f1):** no version bump, as v0.32.0 is not out yet.
- **Aileen's forge** (`include_aileens_forge`, off by default; docs/side_quests.md section 7). Eight locations, the nth weapon forged, each needing Forger of Wills' continents, the airship deck and n Adamantite. The pool has eight Adamantite. The forge still gives the chosen weapon: the weapons in the bag are how the mod counts forges, so the count is in the save. The forge's flag (1236) comes on before each forge's pop-up, and the mod turns it off again. The row after a forge ends the forge only with all eight weapons held, not as soon as Rain's is. While the Adamantite received outnumber the weapons forged, an empty bag gets one back, in case the game keeps only one.
- **Lid's airship line:** a seed's save sets the radar's step (progress 49) from 0 to 10, which is what the line itself does. Every other test of the step reads 0 and 10 alike.

### Round 105 (mod 0.63.0 build 395095c2, apworld 0.32.0 build e38986f1)

The user played (2026-11-23). Passed: the builds, the spoiler's eight forge locations and eight Adamantite, and the forge patch's log line (2 rows). The forge itself and Lid's line were not reached yet; they stay open.
- **Every early item came twice.** At 14:10 a load of slot 0 (in Malboro Menace Cave) logged `items: an Archipelago new game: 0 applied (was 13)`, and all 13 items were given again (the Tablet Shards went 3 to 6). Not the forge. Since mod 0.8.0, a load of the slot the Archipelago new game was skipped into counted as that new game, which holds nothing. The skip's own reload did the same at 14:02 (`0 applied (was 1)`), so Pharm Unlock came twice in the feed: the user's "two identical pop-ups" at the start.
- **The two names in a two-reward pop-up touched** (the user).
- **Abandoned Cabin - NW Corner Chest was in logic from a Pharm start, but needs the Cabin Key** (the user). The world-map door runs `C07_Wld_09Pha_Cabin_01` ("the cabin is locked") without the key. Round 74's note that the chest opened without the key was wrong.

**Round 106 build (mod 0.63.0 build 5f911663, apworld 0.32.0 build 4649c0ed):**
- A load of the Archipelago new game's slot takes its count from the save's stamp (or the slot's count), not 0. Only the unsaved new game starts at 0. This fixes both the doubled items and the doubled feed line at the start.
- The second name in a pop-up has 10 px of space above it (`G.POPUP_COLORS.GAP`).
- `data/gates.tsv`: the cabin's chest needs the Cabin Key.

**More round 105 notes (the user, 2026-11-23):**
- **Zoldaad Castle still gave the Throne Room Key** in a story scene with Shera and Ignis, so it could be had out of logic.
- **Grandport Harbor had no vision Moogle**, so a Lanzelt start could not upgrade with Magicite.
- **Zoldaad - Castle - Throne Room West Bushes Chest and Upper Tower SW Alcove Chest need the Throne Room Key**, and were in logic without it.

**Round 107 build (mod 0.63.0 build 52a08832, apworld 0.32.0 build 1a267523), on top of round 106:**
- **The Throne Room Key (found off-line):** the scene is `SubEv_Dng_06Zol_44_GimEv_03` ("questions with the squad leader"), from a walk-in trigger on map 3160 (uid 6, `{item:20021}==0`). Its two answers both give the key: `_03_B` by talking and `_03_A` after battle group 9087. With the key items in the pool (`cfg keyitems`, from `shuffle_key_items`), the mod turns the trigger off each time the map makes it (collision off, `SetGimmickCondition 1`, its condition never true), and both rows give the stand-in Potion in place of the key. With the key items not shuffled, the game's own key stays.
- **Grandport's vision Moogle (found off-line):** NPC 720 on map 2030 shows only with flag 144 (`m_VisiblFlagCondition`). Its chapter 1 scene (`SubEv_C01_Moogle_01`, story 1240) sets it, and the open start skips that scene. Every other town's Moogle has no flag condition. A seed's save gets flag 144, once, so saves already made get it too.
- `data/gates.tsv`: chests 3160:0 and 3160:2 need the Throne Room Key.

**Round 108 notes (the user, 2026-11-24, from testers):**
- **Two shinies on Zoldaad's south-west tip are reached only by the airship**, but were in logic on foot (screenshot of the peninsula). By their names, World Map Shiny 57 (SW Peninsula Tip) and 58 (South Peninsula West Cove).
- **A tester fast travelled to Grandport and walked around Lanzelt before it was unlocked.** Found off-line: "The Tide from the Sky" (Olderion, request 21) runs its fight scene, then `SubEv_C03_Mercedes_02_02` loads Grandport Harbor (map 2030) and `SubEv_C03_Mercedes_03` takes the player back to Olderion (world map point 5012). That visit made Grandport a fast travel place.
- The user asked to build every fix from the round 107 key item audit (docs/logic.md, section 8b).

**Round 108 build (mod 0.63.0 build 4e6c553b, apworld 0.32.0 build 937b4b93):**
- **The Cabin Key, key items shuffled:** the man in front of Sian's inn (NPC 22, map 2170) has three entries: before the cabin, "flag 1410 and no key" (gives the key), and "flag 1410 and the key". On map 2170 the mod points the middle entry at his first line (`FEV_Town_09Pha_01_1044_01`). A stand-in item would have given a Potion at every talk.
- **The Dungeon Key, key items not shuffled:** the mod gives it on map 3150 while it is not held (its soldier's trigger needs story 4180).
- **Logic, key items not shuffled:** every key in `data/gates.tsv` comes in the place of its doors (the cards from the Research Center's shinies, the squad leader's Throne Room Key, the Cabin Key man, the mod's Dungeon Key). Those locations need only their place now, and are no longer filler only (`GIVEN_IN_PLACE` in `locations.py`).
- **The Proofs of Victory are out of the pool.** The Colosseum gives each at its rank clear, and no location needs one.
- **The High-Power Generator: no change.** The merchant ship shows it only with the found count at 23 or more. With the radar treasures on, the mod holds that count at 13 or 22 until the third Progressive Radar, which opens tier 3 anyway. The upgrade's own test needs step 40 or 41 with the count at exactly 23.
- **Fast travel into a locked continent:** on a seed's save, every map of a locked continent (by `maps.tsv`'s island, `G.CONTINENT_MAPS`) is marked not visited (`Map.perMapSaveDataMap`, `bIsVisited`), but the map the player is on. Fast travel refuses a place not visited. It stays known.
- `data/airship_only.tsv`: shinies 1000:57 and 1000:58.
- **The radar goes quiet when there is nothing left to find** (a player: in the game it stops until the next part). The mod held the found count at the top of the band, so it kept pinging. Once every treasure of the level's tiers is found, the count goes 2 past the band's top (15, 24, 33): out of every band of `DT_MapPingerData`'s condition, and off 14 and 23, the counts the game's own part upgrades test. The next Progressive Radar puts it back at its band's top. At 24 and 33 the merchant ship offers the Generator, as the game does at 23; without a count of exactly 23 it upgrades nothing.

**Round 109 notes (a tester, 2026-11-23, v0.31.0: mod 0.62.0 build 7b90595e, apworld 0.31.0 build 66073f7e):**
- **Their starting Rain was level 55, and the Earth Shrine boss fight came back over and over.** Two seeds did the same. They had other mods on (FFRSLib, DevKnobs, QoLTweaks, CheatManagerEnabler and more), "mainly cosmetic".
- **Their `UE4SS.log`:** New Game (Archipelago) linked the new game to the seed, with the open start on. Story 1005 came at 17:28:25, but the game never saved: there is no `saved to slot` line in the seven minutes of the log. The automatic prologue skip waits for the first autosave (it needs a slot to save into and reload from), and it waited without a word. So the seed's save played the prologue (maps 10040 and 10041) and chapter 1 (5010, Grandport, the Earth Shrine), story 1005 to 1040, with every seed patch on.
- **Level 55:** in the prologue the party is Archwitch Fina at level 55. `G.SyncSlotLevel` keeps an unjoined Rain at the party's level. On the seed's save every guard held (open world, `sessionSave()`, on the field), so Rain went to 55 before she joined. Round 100's fix covered only saves that are not the seed's.
- **The boss loop:** `BossesPatch` sends Belmodar's win (group 9004) to `Gim_EV_Majipot_Delete_02`, which sets flag 1240 and writes no story. At story 1040 the game's own story trigger for the fight still holds, and the win no longer moves the story past it. The log ends at story 1040 with a map load every 30 to 40 seconds.
- **Why the game never saved: most likely autosave is off** in the game's Options (`オートセーブ設定`, a row of the Options screen). The user is asking the tester. Other players will turn it off too, and the user does not want to make them turn it on.

**Found off-line for a start with no prologue (round 109):**
- **The new game's first map is a setting:** `DefaultProject.ini` has `[/Script/mucha.CPP_GameSettings] GameStartSettings=(TransitionMapId=10040)`. `CPP_Task_NewGame` is a transition task with a `TransitionMapData` (a `MAP_DATA` row).
- **The new save is built from a table:** `DT_InitGameSaveData`, row `NewGame` (struct `SaveData_InitGameData`): money, party (`[1006]`), inventory, each unit's level, gear, skills and join status (Archwitch Fina joined at 55, the rest `NotJoin`), `OnFlagList` (1160 to 1163, 1182), `Progress` (`{0: 1000}`) and difficulty. There is no map or position in it. A second row, `Setup`, looks like a debug start.
- **The opening is map 10040's startup event:** `{progress:0}==1000 -> C01_001_01` (the movie, the "bygone era" event and the Move tutorial). Map 10040 has a second one, `!{flag:553} & {progress:0}>=5270 -> C05_536_02`, a scene that sets flag 553. Neither the world map (1000) nor the tower's dock (3280) has a startup event at story 8000.
- **The executable names `CPP_MapManager:MapTestStartByLoadSaveData`** and `MapTestStart`, beside `MapTestStartByChoiceSlotLoadSaveData` (the slot reload the prologue skip uses). Their parameters are not known yet.

**Round 109 build (mod 0.63.0 build 6a25a245, apworld 0.32.0 build 937b4b93, unchanged):**
- **The new start (idea 52), behind `ffrap_newstart on`, off by default.** In the title entry's pre-hook, the mod writes the arrival's map into `GameStartSettings.TransitionMapId` and changes the `NewGame` row: the arrival's story, the seed's party joined at level 1, everyone else not joined at level 1, Archwitch Fina with her own weapon and first ability, and the flags the prologue skip writes (plus the air start's 31, and 553). Each write is logged before it runs. Once the new game is in and linked, the mod puts both back, then writes the rest of the skip into the save in place (`SkipPrologue` with the open start) and sets the bag: each starter's gear up to what the party wears, Archwitch Fina's prologue gear out. Two seconds later it calls `MapTestStartByLoadSaveData` if that takes no parameters, to load the map again from the save in memory (the exact arrival, in the airship too). If it takes parameters, it moves the player on foot to the arrival when they are more than 300 away. A reloaded save is the new game only if it carries the seed's stamp.
- **Rain's level sync waits for the open start's story** (8000), so a prologue that still plays (autosave off, the new start off) leaves her at level 1.

**Round 109 results (the user, 2026-11-24, mod 0.63.0 build 6a25a245):**
- **Builds right, and the new start off works as before:** the first run (a Zoldaad seed on foot) autosaved to slot 0 at story 1005 and the prologue skip reloaded into the open start.
- **The new start works up to the arrival.** With `ffrap_newstart on` and an airship seed: `start map 10040 -> 1000`, the `NewGame` row at story 8000 with Rain and Lasswell joined, no opening and no Archwitch Fina. The game read both at New Game, not at start-up. The new game stood on the world map at (17214, 20957), on foot in Grandshelt just south of the Earth Shrine: where the world map puts a new game. The put-back and the skip's writes were all `ok`.
- **The party, menus, Map screen and fast travel worked.** The bag held each starter's gear once (`10100 1, 10200 1, 11000 2, 12000 2`, before and after: the game puts a joined unit's gear in the bag, as guessed). **But Rain's Leather Armor and Earrings of Health were in the bag, not on him.** Lasswell, with the same two pieces, wore his.
- **`MapTestStartByLoadSaveData()` takes no parameters, and it is not a reload from memory: it loaded the save in slot 0.** In the first try that was the earlier Zoldaad seed's autosave: the user landed by Zoldaad on foot with the airship beside them, and liked it, but it was another game. The mod saw no seed stamp and paused it, so the save made by hand after it was not linked. Later the user started a plain New Game, which autosaved into slot 0 on the battlefield. Every new start after it, through a restart and a new seed, loaded that save: Archwitch Fina on the battlefield, `story 8000 -> 1005`. In two of those runs the mod took the battlefield save as the seed's: the map manager stayed up through the load, so the game never left "in game", and the mod wrote the seed's stamp into the loaded data before it judged the load.
- **The plain New Game after the new start was vanilla** (the opening and Archwitch Fina): the put-back works.
- **The user's choice for the start:** on foot by the starting continent's town with the airship parked beside them, for airship seeds too, in place of the air start by the tower.
- Not tested: an on-foot seed, autosave off.

**Round 110 build (mod 0.63.0 build d0634fd8, apworld 0.32.0 build 937b4b93, unchanged):**
- **No more `MapTestStartByLoadSaveData`.** About two seconds after the new game is in, the mod moves the airship (if it is on the map) and the player to the arrival with `K2_SetActorLocation`. The arrival's island may not be loaded at the move, so four ticks later a player found more than 300 below the arrival, or still far from it, is moved again, once. Each move and the place after it are logged.
- **The new start's arrival is the starting continent's town on foot for every seed** (`FOOT_STARTS`), with the airship parked there. On an airship seed the airship is there at once; on an on-foot seed it stays hidden until its item.
- **The starters wear what the `NewGame` row gives them:** weapon, armor and accessories, written into the save when they differ, with a `gear:` line saying what changed.

**Round 110 results (the user, 2026-11-24, mod 0.63.0 build d0634fd8): every check passed.**
- The new start put the player on foot by the starting continent's town (Zoldaad), with the airship beside them on an airship seed and hidden on an on-foot seed. The first time, the user never saw the Earth Shrine: the move came before the screen faded in. After a plain New Game in the same run, Grandshelt showed for a moment, then Zoldaad.
- Rain wore his Leather Armor and Earrings of Health. The airship flew and landed as usual.
- A save made by hand linked when loaded from the title, with no item twice.
- A plain New Game, then New Game (Archipelago): the opening for the first, the town for the second.
- With autosave off in the game's Options: the same.
- **One nit:** the Active Time Chat "Thoughtful Resolve" (ATC11) played when the map loaded. Found off-line: ATC11 is released by no story row or table. The game's own new save already holds it released and waiting (the new-game snapshot that `tests/mod/test_skip.py` copies has it in `NoticeQueue`), and it plays once Lasswell, its `RequiredUnitList`, is in the party: in chapter 1 in the game, at once in a new start. The prologue skip cleared it before its reload; the new start clears it two seconds after the map is up, too late.

**Round 111 build (mod 0.63.0 build 2a01167a, apworld 0.32.0 build 937b4b93, unchanged):**
- **The chats wait.** In the title's pre-hook, every Active Time Chat row of `CDT_ChatEventData` (and its parent tables) gets the first unit not in the starting party as its `RequiredUnitList`. `NewStartFinish` puts them back after it has marked every chat played and emptied the queue.
- **The new start is on by default.** `ffrap_newstart off` goes back to the prologue skip, which also still runs when no seed has been heard this run (round 77).

**v0.31.1 sent to a few testers** (apworld 0.31.1 build 937b4b93, mod 0.62.1 build 55040fae, 2026-11-24): a tester build between public releases, a patch release (CLAUDE.md, "Tester builds and public releases").

### Round 112 (v0.31.1: mod 0.62.1 build 55040fae, apworld 0.31.1 build 937b4b93)

**The user's run (2026-11-24, `UE4SS.log`):** a Dirnado seed on foot, 2 hours 25 minutes from New Game (Archipelago) to the Crystal Tower's top. The new start went as in round 110: `chats wait for unit 1002: 112 rows`, the put-back with `112 chat rows`, the move to Dilmagia, and no chat logged. The Airship came at 21:18 near Dilmagia and was parked at the start, then flown. 8 bosses with their fragments, 11 visions, 5 of 6 party members. At story 8040 the final boss lock sealed the last climb (`characters 5/6, visions 11/12, Crystal Fragments 8/20`) and said so. No crash.

**From the user and testers (2026-11-24; some are the user's own, some testers', as the user said in round 113):**
- "Dirnado - World Map - Shiny on Far-SW Headland West of Sanctum of Onion Knight" (shiny 1000:4) needs the airship.
- "My airship spawned in Zoldaad when I received it, but I started in Dirnado." This was the user's own run, the log above (round 113).
- After the first talk with any vision Moogle, a scene plays: Grandport's, with the player left out of bounds on any other map.
- "Impossible to get to the top of Mysidia Tower", with a screenshot: chapter 8, "Go to the top of the tower". Round 112 took it for the Crystal Tower's final boss lock. Wrong: it is the Tower of Mysidia's lift (round 113), and the chapter 8 objective is the story's own, shown all the time at story 8000.
- Token Legacy needs the Throne Room Key.
- Beyond the Blue needs a party of 4.

**Found off-line:**
- **The Moogle scene:** every Moogle's shop row (`VisionUpgrade`, `VisionUpgrade_Main` in `CDT_TalkEventData_Prod`) goes on to `SubEv_C01_Moogle_02` (or its `_fade`) while `!{flag:145}&{flag:144}`. That scene, staged in Grandport, only sets flag 145. Round 107 set 144 alone, so the first Moogle anywhere played it.
- **Token Legacy:** its last step (`ChrEv_0070_006_01`, value 60) is NPC 14 on map 3160, past the Throne Room Key's door. Errand's End starts after it and has a step at the same NPC.
- **The airship:** the park writes only the save (round 72: one received inside Gronoa stood where the player was). An airship the game shows before a map load stands where the game puts it.

**Round 112 build (mod 0.62.2 build 5d54d782, apworld 0.31.2 build 177b8160):** the first change after v0.31.1, so both patch numbers move.
- **The Moogle:** a seed's save gets flags 144 and 145, so no Moogle plays Grandport's scene. A v0.31.1 save that has 144 gets 145.
- **The airship:** after it comes, the first time an airship is on the world map, one more than 1000 from the start is moved there (`game.MoveAirships`, which the new start uses too), with an `airship: on the world map ...` line.
- **Logic:** shiny 1000:4 needs the Airship (`data/airship_only.tsv`). Token Legacy needs the Throne Room Key (`data/gates.tsv`), and a quest that starts after another takes its keys too (Errand's End and its second reward). Beyond the Blue needs a party of 4 (`party` in `data/quests.tsv`): the starting party counts, and with party members not shuffled and fewer than 4 at the start it is filler only.

### Round 113 (the user, on round 112's reports; mod 0.62.2 build 3b66f1dc, apworld 0.31.2 build 177b8160)

**From the user (2026-11-25):**
- The round 112 reports were partly the user's and partly testers'. The airship one was the user's, with the log of round 112.
- **The airship:** at the start it showed greyed out on the map in Dirnado, where it should be. When the item came, it stood near Zoldaad, where the user had not been. Fast travel to it worked. Not what the feed said.
- **The Tower of Mysidia (map 3200), reproduced by the user:** a lift takes the player to the top, where Fina's Psyche and Tellus are. Take it up, fast travel out, and the lift stays at the top: the top can never be reached again. "Go to the top of the tower" is the story's objective at story 8000, always shown.
- Could the same happen in Siren's Tower, Mobliz Shipyard, the Wind Shrine and other places? And the Shipyard's last lift is still to do (to IDEAS.md, idea 53).

**Found in the log:** at 21:18 the Airship came on the world map and the save was parked at Dilmagia (`airship: parked at the start (received), (13190, 3210, -12)`). So the actor the game spawned stood elsewhere, and leaving the world map (21:20, into Dilmagia) wrote its place back into the save. Round 112's build already moves the actor to the start the first time it is on the world map after it came.

**Found off-line (`tools/lift_audit.py`, `data/game/lifts.tsv`):**
- A lift with `m_IsSave` keeps its stop (the spline point index, `SetGimmickState(m_CurrentSplineKeyIndex)`) in the save, and at a map load starts there, or at `m_InitStepIndex` on a first visit. A "ride" lift (`BP_MapGimmick_Floor_Elevator_Interact2`) moves only when ridden or called; nothing brings it back. Its `m_TransitionDataList` puts it at a stop when the player arrives at a given point; an arrival with no rule keeps the saved stop.
- **The Tower of Mysidia:** lift 13 (z 4586 to 6586) is the way up; a warp at its top puts the player at point 1, by lift 32's top (z 10765). Lift 32 is the way down, and the warp at its bottom puts the player at point 2, by lift 13's bottom. Lift 13 goes to its bottom on arrival at point 2 or at the bottom save point (10000), but not at the door from the world map (point 0). In the game a player always leaves by the way down, which puts it back. Fast travel out from the top, then the door, left it at its top.
- The same gap is in four more dungeons: the Wind Shrine (lifts 71, 72 and 74 have no rules at all, 41 none for the save points), the Water Shrine, the Gronoa Shrine (lift 24 has none) and the Sanctissimus Shrine (six lifts, rules only for two inner points). In all five the only way in from another map is the door a first visit uses (point 0).
- Not changed: the step-on lifts (`BP_MapGimmick_Floor_Elevator`, in Siren's Tower, the Arcane Library and a Gronoa dungeon) have an entry box that calls them to the player. The keypad lifts (`..._Interact`, Mobliz Shipyard, Dilmagia) have call switches. Mobliz Shipyard also has a second door in (point 2).

**Round 113 build (mod 0.62.2 build 3b66f1dc, apworld 0.31.2 build 177b8160, the apworld unchanged):**
- **Lifts:** while the player is on another map, each ride lift of those five dungeons is put back at its first-visit stop in the save (`G.LIFT_RESETS`, from `data/game/lifts.tsv`), once per map change. The game's own arrival rules then run on top, as on a first visit. The log has `lifts: back at their first-visit stops: 3200:13 1 -> 0`, and on a lift map `lifts on map 3200: 13 at 0, 32 at 0` each time a lift's live stop changes. Not seen in game: that the save row's `Value` is the stop. The second line tells.
- **The airship:** when the actor is moved to the start, the save is parked there again too, and the line says what the save had (`the save had placed true, riding false, ... at (x, y, z)`).

### Round 114 (round 113's build tried: mod 0.62.2 build 3b66f1dc, apworld 0.31.2 build 177b8160)

**From the user (2026-11-25):**
- **Ticked on the checklist (round 112's and 113's checks):** the builds; no scene at a first vision Moogle outside Grandport, and a v0.31.1 save the same; the Airship received away from the start stood at the start and stayed there after a town; the spoiler log or tracker put the Far-SW Headland shiny after the Airship, Token Legacy and Errand's End after the Throne Room Key, and Beyond the Blue after 4 party members. From round 111: Active Time Chats stayed quiet for the whole run.
- **The Tower of Mysidia's lift now resets** when the player leaves and comes back. So the save row's `Value` is the lift's stop, as round 113 guessed.
- The other lift dungeons are for the user's next round.
- **A player: the boats in Cave of Waters and the Water Shrine** do the same: they stay where they were left.

**Found off-line:**
- The rafts' logic is native (`CPP_MapGimmick_Object_Raft`, `CPP_MapGimmick_RaftVisibleChange`), so the Blueprints show nothing. The save keeps one row per map, `Map.lastRideRaftMap{map}.UniqueID`: the last raft ridden there. Each crossing has a raft at both ends, and the "visible change" boxes by the docks show one or the other by that row. A first visit has no row, so the row is what keeps a raft on the far side. Cave of Waters (3080) has 9 rafts and the Water Shrine (3110) 7. The only way in to both from another map is point 0.
- **A survey of everything else that keeps its place in the save** (every gimmick Blueprint that calls `SetGimmickState`, `SaveState` or `SetSwitch`, counted over all 159 levels):
  - Lifts: round 113.
  - Rafts: Cave of Waters and the Water Shrine. Fixed in this round.
  - Floors moved by a switch (`BP_MapGimmick_Floor_MoveBySwitch`): Cave of Waters 3, the Water Shrine 3, the Weapons Factory 6. Turning bridges (`..._SequentialRotationBridge`): the Weapons Factory 6. Their state is the switch's (`switchData`), so a reset would undo the puzzle. To check in game whether one can leave the way back closed.
  - Push boxes (`BP_MapGimmick_PushObject_WoodenBox`, a fall box, and 2 blockers that a box clears): the Water Shrine. A pushed box stays; that only keeps a puzzle solved.
  - A falling floor (`BP_MapGimmick_Floor_ShakeAndFalling`): Kolobos Ruins, 1. Once fallen it stays fallen. To check whether it is the way on.
  - Doors, string ladders (Mt. Thunderclap 3, Cave of Waters, the Weapons Factory, the Underground Tunnel, the Research Center Ruins) and breakable objects stay open, down or broken: they only help.
  - The Crystal Tower's 114 see-through floors do not save.

**Round 114 build (mod 0.62.2 build 901ca04e, apworld 0.31.2 build 177b8160, the apworld unchanged):**
- **Rafts:** while the player is on another map, the last raft row of Cave of Waters and the Water Shrine is taken out (`G.RAFT_MAPS`), so the rafts stand as on a first visit. `G.ResetLifts` is now `G.ResetRides`, for both. The log lines are `rides: back as on a first visit: 3080 raft 47 -> none, 3200:13 1 -> 0` and, on the map, `rides on map 3080: last raft 47` (with `lifts ...` on a lift map) each time it changes. Not seen in game: that a first visit has no row, and that the rafts then stand at the near docks.

### Round 115 (mod 0.62.2 build 901ca04e, apworld 0.31.2 build 177b8160)

**From the user (2026-11-26):**
- **Round 111's full run finished with no issues.**
- **Ticked from rounds 106 and 107:** an item that came before the start shows once in the feed and is not given again; a reload gives one of each item, not two; the two names of a two-reward pop-up have space between them. The log's `items: an Archipelago new game: 0 applied (was 1)` came from a second new game after a quit to the title, which is right: the first game had applied 1.
- **The player stuck at the start.** The user walked on the world map while the new start moved Rain from the Earth Shrine to the Town of Sian (Pharm), and Rain could not move after. They quit to the title and started a new game, which went through.
- The user asked: can the start load while something else is on screen, such as the welcome window of idea 22? Can a new game be refused when the client is not connected?

**What the log shows (the first game):**
- 24.26: the save is in, with Rain at point 0 (the Earth Shrine, 17214, 20957). 25.39: the first move, to the arrival (-3920, -17480, 90).
- 27.49: Rain stood 359 from the arrival at z 73, so the user was walking. The check moves the player again when farther than 300 (`G.NEW_START.near`), so it moved a walking player back. That check was meant for a player who fell through an island that was not loaded yet.
- 29.65: Rain stood at exactly -3920, -17480, 90, and the user quit 18 s later. The ground there is at about z 72 (both games read 72 to 73 after a walk), so Rain had not dropped to the ground: the pawn was not moving at all after the second move.
- The second game: the user walked 147 after the first move, under 300, so there was no second move, and it played on.
- So the freeze came with the second move of a walking pawn. Why the pawn stopped is not known. `ffrap_input` reads the controller's and the game's input locks; it was not run.

**Found off-line:**
- **Where a new game stands.** `GameStartSettings` holds only `TransitionMapId`, and the NewGame row (`SaveData_InitGameData`) has no place. The new game uses point 0 of the map, and point 0 of the world map is the Earth Shrine's arrival: a `BP_MapTransitionPoint_C` in `Wld_GD` with `m_PointID 0`. There are 113 points there.
- **The game's dialog windows** are rows of `DialogBoxInfo` in `CDT_DialogBox` (`DT_DialogBox_System` and 12 more): a `DialogTag`, a `Message`, a `ChoiceTag` (such as `UI.Dialog.Choice.YesNo`), and sounds. The title's Quit Game uses `UI.Dialog.Box.QuitGame.Title`. The executable names the calls `OpenDialog`, `RequestOpenDialog`, `IsDialogActive`, `IsOpenDialog`, `CloseDialog`, `BindToDialogClosed` and `GetDialogManager`, on `CPP_BFL_Dialog` and `CPP_DialogManager`. Their parameters need `ffrap_functions` in game.
- **The client is not known to be connected.** At start-up the mod reads the last `ap_in.txt`, which holds the last session's `seed` line, so `seedCfg.heard` is true with no client running. A new game from the Archipelago entry then starts on the last seed's continent and party.
- **The title entry cannot be refused as it is.** `ExecuteEntry`'s pre-hook can change the entry type but not stop the call. The types are Continue 0 to QuitGame 4. What the game does with an unknown type is not known.

### Round 116 (mod 0.62.2 build 517a874b, apworld 0.31.2 build e0989726)

**From Discord (2026-11-26):**
- A player finished a multiworld with very few issues: a Moogle cutscene glitch (likely the vision Moogle's scene that round 112 took out), and some lag in Dragon's Maw.
- Another player had a constant stutter, "like a heartbeat". A third had none. The user feels it on their laptop and not on their desktop.
- An idea for later: a menu to roll cosmetics or music again after the seed is made (idea 9).

**Why a heartbeat stutter fits the mod.** The mod's main loop runs every 0.5 s on the game thread, and each run does its work in one go. UE4SS's `FindAllOf` and `FindFirstOf` go through every object in the game to find a class's instances, so a run with several of them can take a frame or more on a slower CPU. The shiny scan (`G.LiveFieldItems`, every second in game) searched every `CPP_MapGimmick`, hundreds on the world map, and read each one's class in Lua to keep the field items.

**Built:**
- **The start (idea 54, way 1).** The new start moves the player a second time only when they are below the arrival (fell through an island not loaded yet). A player who walked away is left alone. From the save's arrival until the player stands at the arrival, the controller's move input is held (`SetIgnoreMoveInput`, `G.HoldMove`), and it is given back after that, or after 10 s (`G.NEW_START.holdTicks`). The log has `newstart: move input held: ignored true`, then `newstart: move input given back (at the arrival): ignored false; <ffrap_input's line>`.
- **The client's heartbeat (way 2).** While connected to its slot, the client writes `ap_alive.txt` (the Unix time and the session) every 2 s, and deletes it on a disconnect and on exit. The mod reads it at the title (`bridge.readAlive`); one older than 10 s does not count. With no live client, the title entry is labelled "New Game (Archipelago: connect the client)" (the menu shows a new label only when it is made again), and choosing it becomes Load Game, with a notice. `ffrap_title refuse <type>` tries another type in its place; `ffrap_title refuse off` lets the entry start with no client. `tools/fake_ap.py` writes the heartbeat too.
- **The shiny scan** searches only `CPP_MapGimmick_FieldItem`, the native class of all four field item Blueprints (FieldItem, `_Child`, `_Medal`, `_08Gro_40`; their parents read from the dump).
- **Timings.** Each loop run, each step the loops mark and each `FindAllOf` and `FindFirstOf` call is timed with `os.clock`. Every 2 minutes the log has `perf:` lines: each loop's runs, average, maximum and count over 25 ms, then the six steps and the six searches that took the most time. A run over 25 ms is logged at once with its steps over 2 ms (`perf: a tick took 41 ms (ms by step: loot 30, ...)`), at most once per 10 s. `ffrap_perf` logs the summary now.
- **Probe for the welcome window (way 3):** `ffrap_functions CPP_BFL_Dialog CPP_DialogManager` (an existing command) writes the dialog calls' parameters to `functions.txt`.
- **Probe for no move at all (way 4):** `ffrap_point0 on` (not kept), then the Archipelago entry. From the choice until the save is in, the mod looks for the world map's point 0 (`BP_MapTransitionPoint_C`, `m_PointID 0`, in `Wld_GD`) at each tick and map load, moves it to the arrival once found, and logs each try with where the pawn stands. It is put back once the save is in, as the Earth Shrine's door leads to it. `ffrap_point0` alone logs where point 0 stands.

Not seen in game: whether the move lock stops the game's own walking (it uses the engine's `AddMovementInput` check, if the game's pawn goes through it), what Load Game in place of the entry looks like, whether a new label shows without a restart, and the timings themselves.

### Round 117 (round 116's build tried: mod 0.62.2 build 517a874b, apworld 0.31.2 build e0989726)

**From the user (2026-11-27), all on the desktop:**
- **The client check works.** With the client closed the entry read "New Game (Archipelago: connect the client)" and opened Load Game, with the notice. With the client connected, `ap_alive.txt` showed up and the entry started the seed's game. The label changes only when the title screen is made again (a quit to the title), not by itself.
- **The start works.** Rain could not walk until he stood at the town, then walked. One `moved to the arrival` each time, and `move input given back (at the arrival): ignored false` 2 s after it.
- **Shinies, Tablet Shards and a medal shiny still send** with the new scan, and their pop-ups name the Archipelago item.
- **No stutter on the desktop**, but there was little before. The laptop test waits.
- **Lifts and rafts:** the Wind Shrine's lifts, and the rafts of Cave of Waters and the Water Shrine, came back as on a first visit.
- **Kolobos Ruins' falling floor** was gone after a fast travel out, which left the way in blocked. From the far side, a scene has Rain put it back ("elbow grease").
- **Fast travel:** the airship showed grey on the Map screen but could be travelled to. Grandport could be travelled to after The Tide from the Sky with Lanzelt locked. Zoldaad's capital could be travelled to with no visit, after the Ayaka quest's scene was skipped.
- **Radar (round 108's check):** the radar goes quiet when its treasures are dug, but Lid says the radar stopped finding treasure while some are left (likely when the last one in the game's order is dug). A Progressive Radar received while flying turns the radar on at once, but its treasures can be dug only after a map change.
- **Probes:** `functions.txt` for the dialog calls, and the point 0 log.
- **Ticked from earlier rounds:** round 108's builds, the Cabin Key man, the key items in logic and the two Zoldaad shinies; all of rounds 106 and 107 (the Cabin Key and Throne Room Key chests, the squad leader's rows and trigger, Grandport's vision Moogle); all of round 105 (Lid's Mysidia line skipped, the forge's check, Rain's weapon not ending the forge, two Adamantite, the forged count, the choice list with held weapons greyed out); and the carried-over checks of rounds 97 to 101 (Expert, chests opened on another computer, the crash test without the other mods, beaten bosses' fragments, vision quests).

**What the log shows:**
- **Timings, every 2 minutes for 50 minutes.** The main loop averaged 8 to 13 ms a run, with 13 to 60 runs in each 2 minutes over 25 ms. The slow runs were the even ticks, where every step that runs one tick in two came together: "extras, locks" (the seed's extras and the continent locks, 9 to 40 ms), the table patches (8 ms), the loot scan (7 ms) and, every 5 s, scale and settings (5 to 28 ms). The object searches were small: `FindAllOf WBP_FieldFuncList2_C` 1,300 times in 2 minutes for about 230 ms, `CPP_MapGimmick_FieldItem` (the new shiny scan) 40 ms. So the time is in the steps themselves, not in searches. A 25 to 40 ms run is one or two lost frames at 60 fps, once a second; on a slower PC two or three times that.
- **Fast travel to Grandport.** The Tide from the Sky's last step was at Waterfall Way (3100, `check quest:21` at 06:16:58). At 06:17:06 the player went from 3100 to Grandport (2030) by fast travel. The mod had marked Grandport not visited at 06:14:50, after the quest's scene took the player through it. So the not-visited mark (`bIsVisited` in `Map.perMapSaveDataMap`) does not stop the Map screen's fast travel. The game's rule says "a place you haven't visited yet" (`CommonDialog_036`, condition `bCheckLockedMap`), and `DA_WldMapParameter` has no `bEnableFastTravelUnvisitedMap`, so the game tests something else: likely the known mark, or a list held outside the save's rows.
- **The airship.** Since round 109 every seed starts on foot beside its town, with the airship parked there when the seed starts with it. The start marks only the battlefield (5010) visited, and the airship maps (20001, 20002) were marked visited only with the Airship item's flag (1431), which a seed that starts with the airship never sets. So the Map screen showed it grey. Grey places can still be travelled to, which also says the grey is the visited mark and the refusal is something else.
- **Zoldaad.** The log has Zoldaad Unlock received at 06:04:19, and no Zoldaad map in this log. The Ayaka quest (counter 7) starts in Grandport and its scenes run in Zoldaad's stations (2101, 2102). With Zoldaad open, a visit made by a scene counts as a visit, as it does in the game.
- **Point 0 probe.** Point 0 was found only once map 1000 was loading, before the pawn was there. It was moved to the arrival, but Rain still came in at the Earth Shrine (17214, 20957), so the game places a new game from its own data, not from the point actor. The second try read point 0 at 0, 0, 0 (not placed yet) and so put it back to 0, 0, 0. A start with no move is not possible this way.
- **Dialog probe (functions.txt).** `CPP_BFL_Dialog.OpenDialog(InTag, InParent)`, `OpenChoiceDialog(InChoiceTag)`, `OpenItemObtainDialog(InItems)`, `IsDialogActive()`, `CloseDialog(InIsImmediately)`, `BindToDialogClose(InDialogTag, InDel)`, `GetDialogBoxInfo(InTag)`, `DialogTextFormatNamed(InArgs)`. The welcome window (idea 22) can be `OpenDialog` with an existing tag whose row's `Message` is written first. `Map_FastTravel_CanNot` (`UI.Dialog.Box.Map.FastTravel.Prohibited`, OK only) has an empty message, a candidate.
- **The bag** showed Adamantite x2 (round 105's question, answered before).

**Found off-line:**
- **Kolobos Ruins (3040).** `C01_ColobosBridge_Trigger` (while flag 111 is off) leads to a battle (group 9062, not a location) and `C01_ColobosBridge_02`, which sets flag 111: the floor falls. `C01_ColobosBridge_03` (the far side, while flag 112 is off) sets flag 112 and gives nothing. The blocking boxes follow 111 and 112 (`gimmicks.tsv`).

**Built (mod build afd9cf66, apworld unchanged):**
- **The slow steps spread over two ticks (idea 55).** The extras and the table patches run on odd ticks; the continent locks and the loot scan stay on even ticks. The extras are timed in parts (`extras: travel`, `radar, forge`, `key items`, `unvisit`, `palace`, `mechabo`, `rides`, `story boss`), and the locks and the level sync are timed apart, so the next `perf:` lines name the slow part.
- **The airship** of a seed that starts with it is marked visited from the start, so the Map screen no longer shows it grey.
- **Maps of a locked continent** are marked unknown as well as not visited.
- **Probe `ffrap_visited <map> [unvisit|unknown|restore]`:** logs a map's marks, or writes them. A test on an open continent's town tells which mark the Map screen's refusal reads.
- **Kolobos Ruins' floor.** Off the ruins' map, a fallen floor (flag 111 without 112) is put back by setting flag 112, as Rain's scene does (`kolobos: the fallen floor put back`).
- **The Archipelago page** says "Start: on foot on <continent>, the airship beside you", not "in the airship".
- **The point 0 probe is taken out** (`ffrap_point0`, `G.StartPoint`, `G.MoveStartPoint`).

Not done: the title label's refresh while the title is up, and the two radar findings (idea 51).

**After the round, the user decided (2026-11-27):** a place a scene took the player to counts for fast travel only after a visit on foot, on an open continent too (idea 57). **Built (mod build b295fb0e):** the mod keeps the places the player stood in with the field up for two passes (about 2 s), per session in `ap_state.txt`, and marks every other place of a continent unknown and not visited. A session's first pass with this build takes what the save has visited already.

### Round 118 (round 117's build tried: mod 0.62.2 build b295fb0e, apworld 0.31.2 build e0989726)

**From the user (2026-11-27), on the laptop and the desktop:**
- **Ticked:** the builds; the desktop's stutter ("no issues on desktop"); the fast travel probe; `fast travel: 0 places visited already count as walked in` at the first load, with fast travel places as they were; a place a scene took the player to is not a fast travel place until walked in; Kolobos Ruins' floor back after a fast travel out (`kolobos: the fallen floor put back, flag 112`); the Seed tab's start line.
- **Ticked from rounds 113 and 114:** the Water Shrine, the Gronoa Shrine and the Sanctissimus Shrine lifts back at their first-visit stops; the switch floors and turning bridges can still be passed after a fast travel out.
- **Ticked from round 108:** with `shuffle_key_items: false`, `dungeon key: given in Zoldaad Dungeon, as its soldier never comes`.
- **The laptop's stutter:** "better, I think, but still noticeable, especially in the towns I visited if you're paying attention."
- **The airship (a seed that starts with it):** the Map screen no longer shows it grey, but the airship was not there until a map change. A later seed's airship stood next to the player in Zoldaad.
- **The Seed tab:** the user wants "On foot on <continent>, next to your airship".

**What the logs show:**
- **Timings.** The desktop's main loop averaged 13 to 16 ms, with 23 to 30 runs in each 2 minutes over 25 ms. The laptop's averaged 11 to 14 ms, with 2 to 24 (56 in the 2 minutes of the new game). The slow runs are now the odd ticks: `extras: story boss` took 7 to 26 ms on every one (about 115 runs and 750 to 1,000 ms in each 2 minutes, the largest step on both computers), and the patches 6 to 14 ms on the same ticks. On a story boss map (Kolobos Ruins, 3040) the story boss step was 18 to 26 ms. Every 10 s or so `scale, settings` took 15 to 21 ms with no level change.
- **The airship.** In the desktop's Pharm seed the new start logged `newstart: no airship on the map; moved to the arrival`. The game builds the world map at the save's first load (10:02:08), and the mod parks the airship in the save only once the save is in (10:02:10), so the game had placed none. The Zoldaad seed's airship was seen after the player came back out of Zoldaad, at the next world map load.
- **The fast travel probe (laptop).** `ffrap_visited 2170` read `no row in the save` before Sian was visited, then `known true, visited true` after. `unvisit` wrote `visited false; IsVisited false`. The next command got the usage line (most likely a typo for `unknown`), so the unknown step did not run. `restore` came 21 s after `unvisit`, with no map change between. Whether the Map screen refused Sian while it was not visited is not in the log.
- **The laptop's first client line** was world 0.31.1 (build 937b4b93), from the last session's `ap_in.txt`. The client that connected was 0.31.2 (build e0989726).

**Found off-line:**
- **The story boss step** walked every row of `CDT_TalkEventData_Prod` and its parents, each in a `pcall`, twice a second, to find two rows by name (`SubEv_C02_SymbolEnemy_Encount` and `Gim_EV_Majipot_Delete_02`). On a boss map it also walked all 678 rows of `DT_BattleGroup`. That table's row names are descriptions in Japanese, not the group's id, so a group cannot be found by name.
- **The prizes refresh** (`state.PRIZE_EVERY`, the Quests screen's Rewards written again in case the game loaded the table again) waited for a tick that is a multiple of 60. Since round 117 the patches run only on odd ticks, so it never came.
- **The airship's first place.** `DT_MapAirShip`'s `initSpawnPointId` is 9000, and no point has that id. Every start on foot stands on a world map landing point (`BP_MapAirShipLandingPoint_C` in `gimmicks.tsv`): the Royal Capital 1002, Kol 2001, Felicitas 3001, Dilmagia 4002, Olderion 5001, Zoldaad 6002, Mysidia 7001, Gaberada 8001, Sian 9001. Whether `initSpawnPointId` is a landing point id is not known.
- **The parked airship is a gimmick,** `BP_MapGimmick_Vehicle_AirShipe_C` (native `CPP_MapGimmick_AirShip`, from `normalAirShip` in `DT_MapAirShip`). The new start and round 112's move looked only for the ridden airship's classes, so `no airship on the map` did not say whether the parked one was there.
- **The executable names** `CallAirShip`, `Execute_CallAirShip` and `Execute_ResetAirShipLocation`, and a library `CPP_BFL_Airship`. Not tried.

**Built (mod build 2a4f7fce, apworld unchanged):**
- **The story boss step finds its two rows by `FindRow`** (`EachTalkRow(fn, keys)`). On a boss map the battle group is written at the map's first pass and then every 10 passes (`G.STORY_BOSS_GROUP_WRITE`), in case the game loaded the table again.
- **Timings in parts:** `patches: prizes`, `patches: quest colours`, `patches: new save, behemoth`; `scale`, `scale: table check`, `scale: party level`, `fight`, `settings`.
- **The prizes refresh** counts from tick 1, so it falls on a tick the patches run.
- **The airship's first place.** For a seed that starts with the airship, the new start points `initSpawnPointId` at the start's landing point before the new game loads, and puts 9000 back with the rest. The log has `ok   airship's first place: landing point 9000 -> <id>`. The new start's airship search takes in `CPP_MapGimmick_AirShip` too, so its line says `airship CPP_MapGimmick_AirShip from x, y` when the parked one is there, and round 112's move after the item comes can move it.
- **The Seed tab** says `Start: on foot on <continent>, next to your airship`.

Not seen in game: whether the game's first placement reads `initSpawnPointId` as a landing point.

### Round 119 (round 118's build tried: mod 0.62.2 build 2a4f7fce, apworld 0.31.2 build e0989726)

**From the user (2026-11-27), on the desktop:**
- **Ticked:** the builds; the desktop's timings; a story boss (Kolobos Ruins, group 9012) fought and won with its check and fragment; the airship next to the player at the start; the Seed tab's `Start: on foot on Zoldaad, next to your airship`.
- **Still open:** the laptop's stutter and the fast travel probe, for later. The user thinks fast travel works now.
- The user asked for the public release, v0.32.0.

**What the log shows:**
- **The airship's first place works.** `ok   airship's first place: landing point 9000 -> 6002`, then `airship CPP_MapGimmick_AirShip from -6748, 7697; moved to the arrival`. So the game placed its airship gimmick at the first load, about 660 from the landing point (the gimmick's own offset from the point, most likely), and the move put it at the arrival. The put-back line ends `airship's first place 9000`.
- **Timings.** The main loop averaged 8.6 ms, with 5 runs over 25 ms in 2 minutes (23 to 30 in round 118's log). `extras: story boss` is gone from the `steps` line. The largest step is now `patches: quest colours`: 72 runs for 512 ms, about 7 ms a run. A level up takes 22 to 29 ms (`scale: party level`), once per level.
- **The story boss:** `2 fight, 2 win, 1 group rows` on each pass, as before the change. `check boss:9012` and `check fragment:9012` came on the win. 30 s later the log has `chest pop-up for boss:9012: no chest pop-up on screen`, so the mod did not write the boss's pop-up. To ask: what the pop-up said.

**Found off-line:**
- **The quest colours step** tries to register its `SetText` hook every odd tick until it works, and it works only once the Quests screen's reward line class is loaded. In round 118's laptop log the patches took 665 ms in 2 minutes before `quest colours: SetText hook registered` (09:45:41) and dropped out of the six largest steps after it. A failed `RegisterHook` costs about 7 ms.

**Built (mod build in the v0.32.0 release):** the hook is tried only once its class is loaded (`StaticFindObject` on the class path, a cheap look-up). The tick's own colouring is unchanged.

### Round 120 (v0.32.0 tried: mod 0.63.0 build 2a1d876c, apworld 0.32.0 build e0989726)

**From the user (2026-11-28), on the laptop:**
- **The stutter:** "definitely better", but still seen now and then on the world map and in towns. A player who first reported it says the same: much better, still noticed. On the laptop it is "barely noticeable".
- **A story boss's pop-up:** the user thinks many story bosses give no item, so no pop-up comes. The cave masters' pop-ups work.
- **The fast travel probe (Town of Sian, 2170):** with `unvisit` the Map screen showed Sian grey and refused it ("Fast Travel cannot be used to go to a place you haven't visited yet"). With `unknown` it still showed Sian, grey, and refused it. `restore` gave it back.

**What the log shows (`UE4SS_laptop 2026-11-28.log`, 20 minutes):**
- **Timings.** The main loop averaged 8.4 to 14.9 ms, with 0 to 17 runs over 25 ms in each 2 minutes. The fast tick averaged 0.3 ms.
- **The quest colours step was still the largest:** 115 runs and 530 to 940 ms in each 2 minutes, about 7 ms on every odd tick. Its `SetText` hook never registered: the Quests screen was not opened. The search for the reward lines took 0.4 ms of that, so the rest was the hook's try.
- **The 5-second steps came on one tick.** Most runs over 25 ms were every 5 s, with `settings` 5 to 11 ms, `story` 4 to 7 ms (the chest blanking and the status file), `locks` 2 to 4 and `loot` 3 to 9. A level up added `scale: party level`, 27 to 30 ms, once.
- **The field HUD search** (`FindAllOf WBP_FieldFuncList2_C`) ran about 6 times a tick, 400 to 500 ms in each 2 minutes. Every `OnField()` call searched again.

**Found off-line:**
- **The fast travel refusal follows the visited mark** (`bIsVisited`), and a place marked unknown is refused too. Idea 57's marks (unknown and not visited) are right.
- **Lid's "the radar seems to have stopped picking up treasure"** (`SubEv_C05_TreasureRadar_10_01` to `_03`) comes after the dig rows of treasures 5, 9 and 13, the last of each tier in the game's order (`ContinuousEventList`). Treasure 5's needs step 30, 9's step 40 and 13's nothing. The mod holds the step at 30 and 40 (the game sets 30 after the first find), so the line came on those digs while other treasures were left.
- **The radar's dig points** are `CPP_MapPingerPoint` actors with an `m_FlagCondition`, and the pinger (`CPP_MapPinger`) keeps an `m_PingerPointList`. Most likely the list is made when the world map loads, which is why a Progressive Radar received in flight is dug only after a map change. Not tried.
- **Mobliz Shipyard's lift 75** (`Dng_04Dir_41_02_GD`) is the only lift there with no stops and no arrival points (`m_TransitionDataList`) in the level. It stands at -400, 14400, -1620. The keypad Blueprint has `CallSwitch(stop, direction)` (Up 1, Down 2, from `eMapGimmick_Elevator_DirectionType`), which returns false when the lift is at that stop already, and `Execute_BP(stop)`, the keypad's own call.

**Built (mod 0.63.1 build 3f446645, apworld 0.32.1 build e0989726, the apworld unchanged but for its version):**
- **The quest colours hook** is tried only with a reward line on screen (`patches: quest hook` in the timings).
- **The 5-second steps each have a tick of their own** (`state.STATUS_AT`): scale on 0, the status file on 2, the level sync on 4, settings on 5 and the chest blanking on 7. Settings and the blanking take odd ticks, away from the locks and the loot. The blanking and the status file are timed apart (`blank`, `status`).
- **`OnField()` is asked once per loop run** (`G.BeginRun` and `G.EndRun` around each loop's run). A hook outside the loops still asks each time.
- **Lid's line** follows what is left (`G.RadarLidLines`): each of the three rows goes on to it only while that dig would leave no treasure the radar can find. The log has `radar: N of Lid's "stopped picking up treasure" lines set for what is left to dig`.
- **The title entry's label** follows the client while the title stays up (`G.RefreshTitleLabel`, every 3 s). The log has `title: entry label now "..." on screen`.
- **The story boss line** says whether the win row holds the stand-in: `story boss: map ... : 2 fight, 2 win (2 with the stand-in), ...`. Round 97's story boss showed its pop-up with the item, so a win with no pop-up is not how it was built.
- **Probe `ffrap_lift [<uid> [call <stop> up|down | exec <stop> | on]]`:** lists the keypad lifts on the map (condition, stop, spline points, place, distance), or calls one lift's `CallSwitch` or `Execute_BP`.

### Round 121 (off-line, no game build tried; mod 0.63.1 build 3490441c, apworld 0.32.1 build d62f58e9)

**From the user (2026-11-28), playing the game without the mod:** Mobliz Shipyard's third lift leads to nothing else in the shipyard. It leads to scenes and the boss Adrastea, and after the fight the party is in Dwarven Forge. The user asked whether the lift could start Adrastea in the open world, and to start on the roadmap's Stage B.

**Found off-line:**
- **Adrastea's chain.** The third lift's top has the zone `C02_Moburizu_001_01` ("before the lift, the first time", flag 206), then the fence scene (`002_01`, flag 207), the sealed entrance (`005_01`), enemies from the lift (`006_01`, battle 9905), and after the win `007_01`, which moves the party to map 5041 and runs `C02_215_01` (story 2100, map 5040). The cart escape (`C02_216_01`) ends in `C02_216_MV`, the fight with group 9016 (Adrastea, level 16, 25,000 HP, weak to Lightning and Water, battle event 2170). Its win row `C02_218_01` leads to Dwarven Forge.
- **Map 3060's levels.** `DT_MapData_04Dir` loads `Dng_04Dir_41_01_GD` below story 2095 and `Dng_04Dir_41_02_GD` from it, so the open world has the second. The story zones are in the event level `Dng_04Dir_41_01_EV`, which the persistent level streams apart from both (`LevelStreamingDynamic_0`). The zone before the lift is at 415, 13085, 1632. In `41_02` a blocking box (uid 3, `!{flag:207}`) at 400, 15898, 1733 is most likely the fence the story breaks.
- **The shipyard's four locations** said to be past lift 75 (chests 1 and 3, shards 71 and 79) are ordinary logic locations. The user's play says the lift leads nowhere else, so they are reached some other way. Not changed.
- **Tier C and D bosses (Stage B.2).** Each boss unit's weaknesses, passives and traits from `DT_UnitParameter` and `DT_PassiveSkillData`. Every cave master and most story bosses of those tiers have passive 1003, Double Action. Sephiroth's phases are units 595 and 2505 (Magic Defense +60%, endures at 80% HP), 2510 to 2518 (Triple Action, each weak to one of Fire, Ice, Earth and Water) and 2520 (Triple Action, weak to Light, absorbs Dark). So his last phase is weak to Light of either kind, not only physical. Intangir counters physical attacks (passive 1082) and absorbs five elements. `docs/boss_logic.md` section 5 used other group numbers for the cave masters (9969 to 9992); the game's are 9079 to 9117.
- **Story skills the open start skips (Stage B.1, idea 40).** Of every `AbilitySettings` in the talk tables, three are kept for good and come from no level: Lid's second Limit Burst, Enterprise Airstrike (404030, row `Lid_LB2_Get`, run by battle event 4400 after Lazarov, level 30), Fina's Holy (210190, `C06_608_01`, before Lux at level 41, so level 40) and Rain's The Power Within (401130, `C06_626_01`, before Gelidus, level 43). Last Resonance and Radiant Light are added in chapter 8 and taken away again in `C08_819_01`; the summons come with the espers; Lid's Mechabo skills come with the Mechabo quests the mod already runs. Infinity Drive and Crimson Onslaught are Rain's from levels 1 and 25 anyway. Fina has Light magic from level 1, so Holy changes no logic.

**Built:**
- **Adrastea is a story boss** (group 9016, flag 1252, Behemoth's old flag, used by nothing in the game). The `list` kind turns the zone before the third lift into the fight while the flag is off. The win runs the shared story boss row, so the party stays in the shipyard. It holds a shuffled item and a Crystal Fragment (`boss:9016`, `fragment:9016`), tier A, with the rule "a heal, or Lightning, or Water". There are 22 story bosses now.
- **Per-boss rules for tiers C and D** (`BOSS_NEEDS` in `boss_logic.py`), from the dump. Archaeoaevis and Yakhanati join `MULTI_ACTION`. The Sanctissimus fights past the first three already need those three's rules (round 72), so no chain was added.
- **Side quests are on by default** (`include_side_quests`, and the template yaml). The tests' small pool turns them off.
- **Story skills:** the mod adds each of the three when its owner reaches its level (`G.STORY_ABILITIES`, every 5 s on the seed's save), with a notice "Learned from the story: ...". `tools/gen_from_dump.py` puts them in `capabilities.tsv` at the same levels (`STORY_SKILLS`).

### Round 122 (rounds 120 and 121 tried: mod 0.63.1 build 3490441c, apworld 0.32.1 build d62f58e9; built: mod build 6e80d2ed, apworld build 17d001e0)

**From the user (2026-11-28), on the laptop and the desktop:**
- **Builds:** right (`version 0.63.1 (build 3490441c)`, client `world version 0.32.1 (build d62f58e9)`).
- **The stutter:** "actually feels much better now". The desktop's `tick` line averaged 4.4 to 9.9 ms in each 2 minutes, with 0 to 4 runs over 25 ms, nearly all at map changes and level ups.
- **Quest colours:** still work.
- **The title label:** follows the client within about 3 s, both ways (`title: entry label now "..." on screen`).
- **Side quests on by default:** the spoiler log has the quest locations.
- **Lid's radar line:** Lid said nothing after the last treasure, but said something after the first dig. The user wants none of Lid's lines in flight.
- **Adrastea:** the third lift's keypad is green (the mod turns lift 75 on), but walking up to it starts nothing. After the dungeon and back, still nothing.
- **Story skills:** no character at those levels yet. The user asked for them in the Level Up screen's list, with their levels, like the rest.

**What the logs show:**
- **A story boss win** (Kolobos Ruins, `boss:9014`, laptop): the win row held the stand-in (`2 with the stand-in`), and the log has no `chest pop-up for boss:9014` line before it ends 20 s later. The desktop's 3060 fight (below) logged `chest pop-up for boss:9016: no chest pop-up on screen`. So the mod has still not seen a story boss's pop-up. What the screen showed is the next question.
- **Adrastea's check went out from the wrong fight.** On the desktop, `check boss:9016` and `check fragment:9016` came at 15:18:53, after a 25 s battle near chests 1 and 3 on the top floor. Mobliz Shipyard has a Magic Pot (gimmick 85, `Gim_EV_Majipot_Encount_02`, flag 915, at 6130, 10205, 1600), and its after-win row is `Gim_EV_Majipot_Delete_02`: the shared story boss win row. On map 3060 the mod had written flag 1252 into that row, so the pot's win set Adrastea's flag. After that the zone counted as won and switched off.
- **The zone was never in reach.** `ffrap_lift` at the lift put the player 1790 from lift 75 (-400, 14400, -1620): on the ground floor, in front of the shaft. A blocking box with no condition (uid 2 in `41_02`, at -400, 14020, 110, 200 x 20 x 100) stands on the lift's south side. The zone the mod used (`C02_Moburizu_001_01`, uid 48) is on the top floor (415, 13085, 1632), a line 870 wide.
- **Lid after the first dig:** dig rows 1, 14 and 15 go on to `SubEv_C05_TreasureRadar_05` while step 49 is 20, which the mod sets at level 1. That is her scene that moves the step to 30 (`radar: level 1 (... step 30 ...)` after `check radar:1`).

**Found off-line:**
- **Trigger sizes** (`dump/assets/.../Dng_04Dir_41_01_EV.json`): zone 47 (`C02_Moburizu_006_01`, enemies from the lift) is a line across the ground floor at -940, 11500 to 12537. Zone 48 is a line across the top floor. Neither is at the lift. The trigger boxes are their actors' roots, 32 per side at scale 1.
- **`Gim_EV_Majipot_Delete_01`** (Siren's Tower's pot, flag 914) has the same shape as `_02`: a Sequence row, one flag, no items.
- **The Level Up list** is the playable level tables' `AddSkills` (`UNIT_LEVEL_PARAMETER`, a TArray of 3 with -1 for empty). The rows at Lid's 30, Fina's 40 and Rain's 43 are all -1.
- **Universal Tracker's client** (`worlds/tracker/TrackerClient.py`, v0.3.8): `TrackerGameContext(CommonContext)`, `TrackerCommandProcessor`, `run_generator()` after the context is made, `make_gui` returns a Manager class, `on_package` does not call `CommonContext`'s, and a context with the `Tracker` tag connects with no game.

**Built (mod 0.63.1 build 6e80d2ed, apworld 0.32.1 build 17d001e0):**
- **Adrastea wins through `Gim_EV_Majipot_Delete_01`** (`win` in `G.STORY_BOSSES`), so the shipyard's pot keeps its own row and flag. Every pot row that is not the map's win row is the pot's again (`POT_FLAGS`).
- **Zone 47 moves in front of the lift:** centre -400, 13780, 40, scale 8 x 8 x 4 (about 512 x 512 x 256), just south of the blocking box (`move` in `G.STORY_BOSSES`, `G.MoveZone`). Both zones start the fight now (`also`). The story line ends with `zone 47 moved from ... to ...` or `zone 47 in place`, or `not moved:` with the error.
- **`ffrap_flag <n> [on|off]`** reads or sets a flag. The user's seed has flag 1252 on from the pot: `ffrap_flag 1252 off` brings the fight back for a test (its checks are already sent).
- **No Lid lines in flight:** every dig row's next entry is turned off (`G.RadarLidLines`, round 120's version replaced). The log has `radar: Lid's lines after N digs turned off`.
- **Story skills in the Level Up list:** each goes in its owner's level table at its level (`G.StoryLevelRows`), so the game lists it and gives it at that level. The rows are put back on a save not linked to the seed. The mod's own grant stays for a character already past the level.
- **The Seed tab's scaling line** (roadmap C.1): "Scaling: enemies follow your party's level, so no area is out of reach (Normal)", or "Scaling: off, ...". The playtester guide is updated: side quests are locations, the Archipelago page replaces Options > Gameplay, and scaling is not a gate.
- **Universal Tracker in the client** (idea 58, roadmap C.5): with `tracker.apworld` installed, the client's context is `TrackerGameContext` and its commands `TrackerCommandProcessor`, and it calls `run_generator()`. It keeps CommonContext's tags, so it still connects as the player and sends checks. Our `on_package` runs first, then UT's. Without UT, nothing changes.

### Round 123 (a tester on v0.32.0; built: mod 0.63.1 build 302a97a6, apworld unchanged 17d001e0)

**From a tester (Discord, 2026-11-28 and 29), on v0.32.0:**
- Grandshelt's capital was not on the Map screen, though they had been there many times.
- It showed once a side quest pointed there, but fast travel still refused it.

**Found off-line:**
- **`GetSameMapId` answers `DT_MapData`'s `sameMapId`, not the map's own ID.** The capital's maps 2010, 2011 and 2017 all have `sameMapId` 2001, and the castle's 2012 and 3020 have 2002. Lake Dorr's 2081 has 2080. Every other map has -1, and `GetSameMapId` then gives its own ID. `data/game/maps.tsv` has the column now (`same`).
- Neither 2001 nor 2002 is a continent's map. So round 117's walk-in rule never counted the capital or the castle as walked in. And `G.UnvisitLocked` spares only the map the player is on, which it took to be 2001: it marked the capital's own rows unknown and not visited while the player stood in it. That is why it left the Map screen.
- With story 8000, the world map's door into the capital goes to 2017 (`transitions.tsv`).

**Built (mod build 302a97a6):**
- `G.SAME_MAPS` holds the maps each shared id stands for, and `G.PlacesOf` gives the continent maps the player stands in. In the capital, 2010, 2011 and 2017 are walked in together, and none of them is cleared while the player is there.
- A place walked in for the first time is marked known and visited again with the game's own calls (`G.MarkVisited`, as for the airship), because the mod may have cleared it before. The log has `fast travel: map <id> walked in` for each map, then `fast travel: maps ... marked visited again` when a row was put back.
- A save hit by this gets the capital back after one walk in on foot. No new seed is needed.

**Hotfix v0.32.1 (the user, 2026-11-29):** the fix was cherry-picked onto v0.32.0's commit (c9588fc) on branch `release/0.32` and packaged as apworld 0.32.1 (build e0989726, unchanged, so v0.32.0 seeds work) and mod 0.63.1 (build a6a858dc). The suite passed there. `main` moved to world 0.32.2 and mod 0.63.2 (build 5c23f7b5) so its tester builds don't share the hotfix's numbers.

**Released (the user, 2026-11-29):** v0.32.1 "Map/Fast Travel Bugfix", a pre-release on GitHub from tag `0.32.1` (ec14134). The `0.32.0` tag was moved to c9588fc, the commit v0.32.0 was packaged from.

### Round 124 (rounds 122 and 123 tried: mod 0.63.2 build 5c23f7b5, apworld 0.32.2 build 17d001e0; built: mod build 552df8ae, apworld unchanged)

**From the user (2026-11-29), two runs on new seeds (a Mysidia start and a Kolobos start):** every check passed.
- **Builds:** right (`version 0.63.2 (build 5c23f7b5)`, client `world version 0.32.2 (build 17d001e0)`).
- **Grandshelt's capital and castle:** both on the Map screen, and fast travel goes there. The log has `fast travel: map 2010 walked in`, `2011` and `2017` together (08:07:38), then `2012` and `3020` in the castle. The seed was new, so no `marked visited again`.
- **Adrastea** (the Kolobos run): `zone 47 moved from -940, 12019, -0 to -400, 13780, 40`, the fight started at the lift, `check boss:9016` and `check fragment:9016` came after it (113.5 s off the field), and the party stayed in the shipyard.
- **The shipyard's Magic Pot** (the Mysidia run): four wins on map 3060 sent no `check boss:9016`.
- **A story boss's pop-up:** after The Hunger, nothing showed on screen. The user takes that as right. The log has `chest pop-up for boss:9012: no chest pop-up on screen`, and the same for `boss:9016`; both items came in the feed. So a story boss shows no pop-up, and nothing needs to change.
- **Lid in flight:** said nothing after any dig. `radar: Lid's lines after 12 digs turned off` came once. Nine radar treasures went out, and the radar went quiet once all it could find were dug.
- **Story skills:** listed in Level Up (`story skills: 3 level table rows list them`). The party in these logs got to level 21.
- **The Seed tab's scaling line:** right, with scaling on and off. The user asked for "(Settings tab)" to come off the off line.
- **Universal Tracker in the client:** passed.

**Also in the logs (none needs a fix now):**
- **The airship's shadow list** grew by 24 null entries at a time on one world map visit (133, then 157 with 24 null, 181 with 48, 205 with 72) and was back to 133 with 0 null after the next map change. The nulls are the game's own entries: the mod adds only its boxes not on the list, and the box count stayed at 19.
- **63 `shiny 1000:N: GetUniqueId says 0` lines** came at once (08:54:30, Kolobos run). The live shinies read uid 0 that one time. No check came from it: the mod takes a shiny's id from the level's shiny (round 72). The line is only a note.
- **`apmenu: setting rows: DT_OP_GameSetting could not be loaded`** came once (09:04:33) while the user changed scaling on the Archipelago page, as in earlier rounds. It came back by itself; the next settings changes were read as normal.
- **One tick of 341 ms** (09:05:57, `patches: quest colours 330`), 4 s after the Quests screen coloured its rewards. Likely the screen closing and the mod putting its rows back. Once in 30 minutes; to watch.
- **Story 8000 -> 8010 -> 8020** in the Crystal Tower (map 3280): the game's own tower steps (Behemoth's door is at 8020, docs/bosses.md).

**Built (mod build 552df8ae):** the Seed tab's off line reads "Scaling: off, enemies keep the game's levels".

**Round 125 build (mod 0.63.2 build 8a217013, apworld unchanged 17d001e0), ideas 49 and 56 (roadmap C.2):**
- **Enemies and bosses apart.** The Settings tab has **AP: Enemy scaling** and **AP: Boss scaling** switches, and **AP: Enemy strength** and **AP: Boss strength** rows (Casual, Normal, Expert). The settings keys are `scaling` and `strength` for enemies (as before) and `bossscaling` and `bossstrength`. A boss strength never set follows the enemy strength, so a player's old strength holds for both.
- **A kind switched off keeps the game's own stats.** `G.ScaleEnemies` leaves a kind as shipped when its band's knobs say `off`. Both off puts every row back, as scaling off did before.
- **Custom scaling** (a switch, off by default). With it on, the page has five sliders in place of the two strengths: enemy level (50 to 120%), enemy HP and attack (30 to 150%), boss level (70 to 130%) and boss power (30 to 200%). Each slider is its value at party level 25 and up; below that it ramps from party level 5 as the strength's curve does (the strength's start-to-end ratio). Round 102's Custom was flat.
- **Which rows show.** A row with `when` is in the table only in its mode (`G.OptionRowShown`). The page reads the table as it opens, so a flip of Custom shows at the next open; its help text says so. Rows are not added or taken out with the page open: no test yet of what an open list does then.
- **The sliders follow the strengths while Custom is off.** At each open the mod writes the strengths' level-25 values into the sliders' option save entries (`G.SetOptionValues`), so Custom starts from the curve in force.
- **Log names:** the scale and `battle: won` lines say `strength normal`, `strength enemies casual, bosses expert`, `strength enemies off, bosses normal` or `strength custom 92/85/100/103/105`. `ffrap_set` takes the new keys.
- **The Seed tab's line** names enemies, bosses or both, with the strength or "Custom".
- **Fixed with it:** a switch row seeded with no setting given took index 0 (On), not the row's default. Only the tests hit it.

**Round 125 (mod 0.63.2 build 8a217013, apworld 0.32.2 build 17d001e0), ideas 49 and 56:** every check passed.
- **The builds, the rows with Custom off, separate strengths and switches:** passed. With Enemy Casual and Boss Expert the scale line read `strength enemies casual, bosses expert` (06:16:05). With Boss scaling off, The Hunger kept the game's level 9 and HP 2500 (05:40:22).
- **Custom scaling:** passed, but the rows changed only after the player left the page and opened it again. The user: "I hope there's a way we can make it instant because that's not a great experience." Round 126 below. The gamepad question was not answered.
- **Custom values:** passed. Enemy HP 50 gave HP 43% at party level 11 (Soldier HP 73 -> 48). Custom turned off, the sliders followed the strengths again: `88/75/90/100/100 (1 entries written)` (06:12:40), and `88/75/90/110/110` after Boss strength went to Expert (06:15:48).
- **After a restart:** passed (the `settings:` line at 06:12:09).

**Also in the logs:**
- **The slider values read `88.0`** in the scale line (`strength custom 88.0/75.0/...`): the option save gives them back as floats. Fixed in round 126.
- **With Boss scaling off, the scale line still gave the boss numbers** (`bosses off: ... bosses centre 11 (97%), power 93%`), which read as if bosses were scaled. Fixed in round 126.
- **`apmenu: the Options tables were loaded again with the page open`** twice (05:39:15, 05:41:18), each about 20 s after a setting change. Seen since round 88; the page was written again each time.

**Round 126 build (mod 0.63.2 build 7621a6db, apworld unchanged 17d001e0): Custom's rows change on the open page.**
- **How the Options screen builds its list** (its Blueprints, `DUMP_BYTECODE=1 dotnet run --project tools/dump_game -- assets FFRS/Content/UI/Option/Widget`): `WBP_OptionLayout` (native `CPP_OP_Layout`) holds the tab widget `WBP_Option_Tab` (`CPP_OP_WBP_Tab`) and the list `WBP_OptionList` (`CPP_OP_List`, with a `CommonListView`). A tab change clears the list (`OnSelectTabMenu` calls `ClearItem`), and the native code fills it from the new tab's table. `WBP_Option_TabList.TabSelect(index)` calls `CPP_OP_WBP_Tab:TabSelect`, which returns a bool.
- **Every row stays in the table while the page is open.** The other mode's rows have ShowType TitleOnly, as the game's own rows do, so a flip of Custom adds or removes no row under the open list. `APMENU.Mode` now leaves our rows' ShowTypes alone (it set them to GamePlayOnly).
- **A flip with the page open** writes the seven mode rows' ShowTypes (`G.ShowOptionRows`, from the page's tick). Turned on, the sliders first take the strengths' values, so a strength changed in the same visit counts.
- **`ffrap_apmenu live on`** (a test switch, off by default): the mod then has the tab widget select the Seed tab and back, and puts the cursor on the Custom row (`SetFocusedItemByIndex`; at the next tick if the list is built later). Each step is logged before it runs.
- **Without the switch**, a player's own tab switch may already show the new rows. To test.
- **Log fixes:** slider values read as whole numbers (`custom 88/50/90/100/100`), so the save's `88.0` no longer counts as a change. A kind switched off reads `enemies off` or `bosses off` in the scale line, without numbers.

**Round 126 (mod 0.63.2 build 7621a6db, apworld 0.32.2 build 17d001e0):** every check passed.
- **Custom at a tab switch** (live off): passed. A flip wrote the seven rows (`7 rows written`), and switching to the Seed tab and back showed them.
- **Custom at once** (`ffrap_apmenu live on`): it works, with no crash in six flips (`TabSelect 1 true, 0 true; list items 13 -> 10` and back, `cursor to row 5`). But the user: "it's not instant - it takes between 1-3 seconds to switch". The log showed why. Each `settings: from the Options screen` line came on one 0.5 s tick, and the `TabSelect` line about 0.52 s after it, on the next (06:59:44.41 to .93, 07:00:05.10 to .61). The mod read the option save only on its 0.5 s tick, and wrote the rows a tick later. Round 127 below.
- **The sliders start from the strengths in force:** passed. Enemy strength Expert, then Custom on: `the Custom sliders follow the strengths: 100/105/115/110/110 (3 entries written)` (07:00:52).
- **Log lines:** passed. `strength custom 88/75/90/110/110` (whole numbers).

**Round 127 build (mod 0.63.2 build 835b0b16, apworld unchanged 17d001e0): the flip without the wait.**
- **The fast tick (0.1 s) watches the Custom switch** while the page is open. It reads the option save, and on a flip it writes the rows and rebuilds the list in the same pass (`state.apMenuFast`). Before, it took two 0.5 s ticks.
- **Live is on by default.** `ffrap_apmenu live off` leaves the list to a tab switch. The Custom help text no longer says to open the page again.
- **A post-hook on `CPP_CommonMenu_RadioButtonList:ShiftRadioButtonIndex`** times left and right on a switch row. `WBP_OP_RaduiButtonList`'s Blueprint calls it for the keyboard and gamepad; a mouse click does not go through it. The hook keeps only the time, as the list may be rebuilt under the widget. The flip's log line says how many ms after the press the mod saw it. If that number is large, the game writes the option save late, and the next step is to read the switch's own widget.

**Round 127 (mod 0.63.2 build 835b0b16, apworld 0.32.2 build 17d001e0):** every check passed. The user: "Works perfectly now." The flip shows at once with the keyboard, a gamepad and the mouse, and the cursor stays on Custom scaling.
- **The user's edits to the help texts** (kept): Custom scaling "On: set enemy and boss levels and power with sliders."; the level sliders "Enemies' level as a % of your party's." and "Bosses' level as a % of your party's." (the ramp note gone); Boss power without "Small parties get less."
- **The user's question:** why do enemies have HP and attack apart, but bosses one "power"? Make them the same: HP, and power (Attack and Intelligence), for both. Round 128 below.

**Round 128 build (mod 0.63.2 build 9b13ca59, apworld unchanged 17d001e0): HP and power for enemies and bosses alike.**
- **A Boss HP slider** (`bhp`, 30 to 200%, row `FFRAP_BossHp`) next to Boss level and Boss power. **Boss power** is now Attack and Intelligence only. **Enemy attack** is now labelled **Enemy power**; its key (`eatk`) and row (`FFRAP_EnemyAttack`) keep their names, so saved values still read.
- **The presets do not change:** each strength's boss HP pair is its old power pair (`bossHp` in `SEED_SCALES`). The small-party cut (12% a missing member) applies to both.
- **A player who had Custom on keeps the bosses' HP:** a Boss HP never set follows Boss power.
- **Log:** the custom curve has six numbers (`custom 92/85/100/103/105/105`), and the scale line reads `bosses centre N (L%), HP H%, power P%`.

**Round 128 build, part two (mod 0.63.2 build 9e12a974, apworld 0.32.2 build 061daaa7): the save cards (idea 11, roadmap C.3).**
- **The client** writes `server <host:port>` (without `ws://` or `wss://`) and `player <slot name>` into `ap_in.txt` at each session start.
- **The mod keeps a record per slot** in `ap_saves.txt` (new module `cards.lua`): the save's timestamp, the session, the server and the player. A save by the linked game writes it; a save by another game takes it away; loading the linked save writes it too, so older saves get one. A record shows only while the slot's summary still has its timestamp, so a slot saved over without the mod shows nothing.
- **The card** (`WBP_SaveData_Entry_C`, from its Blueprint: `SlotIndex`, `Vertical_Mid` with the chapter and place names, 1100 x 240) gets a TextBlock of ours at the end of `Vertical_Mid`, in `Text_PlaceName`'s font at size 22, gold. The list reuses cards as it scrolls, so each pass reads the card's slot and shows or hides the line; the line is found again by its name (`FFRAP_Card_N`), never kept. The tick looks for cards (also on the title screen), and the fast tick keeps them current while they are on screen. The first line made in a run logs each step.
- **`ffrap_cards`** lists the records; `ffrap_cards off|on` hides or shows the lines.

**Round 128 (mod 0.63.2 build 9e12a974, apworld 0.32.2 build 061daaa7):**
- **The six sliders:** passed. Boss HP 150 and Boss power 50 gave `strength custom 89/83/100/100/150/50` and `bosses ... hp 140%, attack 47%, magic 47%` at party level 11 (08:17:30). The user: "scaling looks good".
- **The save card records:** passed. Loading the linked save wrote `save cards: slot 2 holds 71530546350918682750:0:2 (Jones on archipelago.gg:62501)` (08:15:36), a save wrote it again (08:18:56), and `ffrap_cards` listed it.
- **The card line:** failed. Nothing showed on the Load or Save screens (screenshots: Autosave, 01 and 02 cards with no line), and the log had no `save cards: the Archipelago line ...` line: the pass counted no card. The card has no `SlotIndex` of its own. Its Blueprint's `SetSlotIndex` writes `CPP_VM_SaveData.SlotIndex`, on the card's view model, so `card.SlotIndex` read nothing and every card was skipped. The tests' fake card had the field.

**Round 129 build (mod 0.63.2 build 85f036b5, apworld unchanged 061daaa7): the card line, read from the view model.**
- **The card's save** comes from its view model, `CPP_VM_SaveData` (fields from the usmap: `SlotIndex`, `bSummaryExists`, `SaveDataSummary`). The summary's `DateTime.Ticks` picks the record, so a record matches a card by its save's timestamp alone (`cards.line(ticks)`), whatever the view model's slot numbering.
- **A card that cannot be read now says why** in the log, once: no view model, no `SlotIndex`, or no `Vertical_Mid`.

**Round 129 (mod 0.63.2 build 85f036b5, apworld 0.32.2 build 061daaa7):** every check passed. The user: "Okay we're in business now, woo!" The Load screen showed the gold line on the two Archipelago saves, "Archipelago: Jones on archipelago.gg:62501" and "Archipelago: Jones on localhost:38281", and none on a game of the user's own (screenshot). The line fits under the place name and clear of the portraits; the card's text sits a little closer to the date line. Scrolling, saving to a new slot, saving another game over a slot, and `ffrap_cards` all worked.

**Round 130 build (mod 0.63.2 build 14e1934e, apworld unchanged 061daaa7): the welcome window (idea 22, roadmap C.4).**
- **The window is the game's own dialog.** `CPP_BFL_Dialog.OpenDialog(InTag, InParent)` opens a `CDT_DialogBox` row by its tag. A tag cannot be made up, so the welcome borrows `Map_FastTravel_CanNot` (`UI.Dialog.Box.Map.FastTravel.Prohibited`): OK only, and no message of its own in the table. Its `Message` is written before the window opens, in the composite table and in `DT_DialogBox_Map`, and emptied again on the first tick with no dialog open. The parent is none, as in the game's own calls (`WBP_OptionLayout`, `WBP_ItemLayout`).
- **When:** two ticks (about a second) after the new start gives move input back at the arrival. If another dialog is open it waits. `ffrap_welcome` opens it on the loaded linked save.
- **What it says** (from what the client sent): "Welcome to Archipelago, <slot name>!", the goal (the last battle, or N Tablet Shards), "Enemies follow your party's level, so no area is out of reach." on an open world with scaling on, "Continents open as their items arrive." with locks, and "The main menu's Archipelago entry has your progress and settings."
- **Each step is logged before it runs,** so a crash in the dialog shows the step.

**Round 130 (mod 0.63.2 build 14e1934e, apworld 0.32.2 build 061daaa7):** every check passed. `ffrap_welcome` opened the game's dialog with our text and an OK button (screenshot); OK closed it and emptied the borrowed row; the game's own fast travel "cannot" window still showed as before; and a new Archipelago game opened the window by itself at the arrival. The text fits: the window grows to the lines and wraps the long ones.
- **The user:** leave out what every seed has (the scaling and continents lines). Show the seed's own yaml settings: the goal's real needs; whether party members, Visions, key items (and later Espers) are shuffled or vanilla; which optional checks are on (radar, Aileen's forge, side quests); and later the "sanity" options. Keep the Archipelago entry line.

**Round 131 build (mod 0.63.2 build e12b7a1f, apworld 0.32.2 build f487fd9c): the welcome window shows the seed's settings.**
- **The client sends** `cfg partymembers <0|1>` and `cfg visions <0|1>` (from `shuffle_party_members` and `shuffle_visions`, on in a seed without them). Key items, radar, forge and side quests were sent already.
- **The text:** the welcome with the slot name; the goal ("Goal: receive N Tablet Shards." or "Goal: win the last battle at the top of the Crystal Tower."); for the last battle, "The tower's top needs ..." with each need above 0; "Shuffled: ..." and "In their usual places: ..." for party members, Visions and key items (a kind an older client did not send is left out); "Optional checks: ...", with any that are off after "Off:"; and the Archipelago entry line. Espers and the "sanity" options are not options yet.

**Round 131 (mod 0.63.2 build e12b7a1f, apworld 0.32.2 build f487fd9c):** passed. The window read the user's yaml right: the last battle, "6 party members, 12 Visions and 14 Crystal Fragments", "Shuffled: party members, Visions, key items.", and all three optional checks on (screenshot). It all fits. The user: it looks a little crowded, so put a blank line or padding between the items, and word the last line "You can check your settings and progress in the Archipelago menu".

**Round 132 build (mod 0.63.2 build b2010ab2, apworld unchanged f487fd9c):** the welcome's items are joined with a blank line between them, and the last line is the user's wording.

**Round 132 (mod 0.63.2 build b2010ab2):** the user: "Perfect!", and asked to package the release. No screenshot of the spaced window came, so its fit on the screen stays open in docs/playtesting.md. **Passed (the user, 2026-11-30, tested in another session):** the spaced window fits.

**Released (the user, 2026-11-30):** v0.33.0, the sixth public playtest build, from tag `0.33.0` (65c50d3): apworld 0.33.0 build f487fd9c, mod 0.64.0 build ccc8887b. Rounds 120 to 132 are in it, with v0.32.1's capital fix. Notes: docs/releases/v0.33.0.md.

## v0.34.0 cycle

Planned 2026-11-30 with the user (docs/roadmap.md, milestone 2): Stage A carry-overs and small wins, Stage B the rest of the bosses, Stage C Shopsanity and gil hints. Librasanity, enemysanity, ability checks and stat bonuses wait for v0.35.0. Versions: world 0.33.1, mod 0.64.1 from the first change.

### Round 133 (off-line, Stage A; built: mod 0.64.1 build aa8f6f0b, apworld 0.33.1 build 4de507a2)

**Found off-line:**
- **The Mechabo steps are quest board hunts** (`DT_Request_QuestData`, board 1000): 1001 two Ipooh (unit 55), 1002 three Dhorme Chimera (128), 1003 three Medusa (107), 1004 three Destroyer (119), 1005 three Sandworm (431), 1006 three Mahadeva (402), 1007 three Malbodoom (257). Each shows at one counter value (10, 30 to 60, 80, 90). Board quest 1000 (Rear Support) is a delivery of four Turbo Ethers (item 20); the table does not tell a hunt from a delivery.
- **Where the hunted units are met** (the area tables in `Datatable/Encount/<continent>/`): Ipooh and Medusa in Dirnado, Dhorme Chimera in Lanzelt, Destroyer in Olderion (world map and one dungeon), Sandworm in Zoldaad, Mahadeva in Mysidia, Malbodoom in Gronoa. All on the world maps.
- **Lid's "We already found Mysidia" line** (the scratchpad) was done in round 105: a seed's save starts the radar step at 10. It passed in round 108.

**Built:**
- **`tools/gen_from_dump.py`** writes two new tables: `data/game/board_quests.tsv` (each board quest's condition, target and count) and `data/game/encounters.tsv` (each area's random battles and their units).
- **The three Mechabo quests are locations** (`quest:17`, `quest:26`, `quest:27`, idea 33): their reward rows `C02_MechaboLvUp_01`, `_06` and `_10` lose the Magicite Shard, Magicite and Magicite Cryst to the pool. A hunt needs one of the continents where its unit is met (`HUNT_BOARD_QUESTS` in `tools/gen_apworld_data.py`): Arise needs Dirnado; Evolved Dirnado, Lanzelt, Olderion and Zoldaad; Unleashed those and Mysidia, Gronoa and the Airship. All three are past Liquid Thunder on foot, as the Dwarven Forge is. 31 quest locations now.
- **The Research Center Ruins' three lab key card shinies** keep their suggested names in `data/location_names.tsv` ("Level 1 Lab Key Card Shiny" and so on). Each card is one of a kind, so the names are clear without a room.
- **`ffrap_radar [label]`** (idea 51 probe): logs the radar flag, step and found count, each pinger's `m_PingerPointList` (the points' uids), the point storage's lists, and each live pinger point's condition, hidden state, collision and event count. Reads only.

**Round 133, part two (off-line): the Stage B boss survey.** No mod or world change.
- **`tools/gen_from_dump.py`** writes `data/game/event_fights.tsv`: every fight a talk row starts, and every group with a Boss unit that is not a random battle, once per way it starts (228 groups). The quest walk is now one function, `walk`, which both use; `quest_steps.tsv` came out the same.
- **The findings are in docs/bosses.md, section 4b.** Round 71 went by the Boss category and missed six story bosses in the Enemy category (Wave Lopros, Water Dragon, Epimetheus, Slagworm, Malboro, Dante). Thirteen Tier 3 fights start from one door or zone with a story test, the shape the mod's `list` kind rewrites. Five have no map actor. Lasswell's duel is Rain alone and Evan's is Lid alone. Titan needs the Gaia Hammer, which only the Arena's rank 2 gives. Bahamut's first step is run by nothing in the tables. Ultima Weapon needs story 8040. The Twelve Arms' second awakenings need the owner at level 70. The Arena's single wins cannot be seen, but each rank's first clear can (flags 116 to 119).

**Round 133 (mod 0.64.1 build aa8f6f0b, apworld 0.33.1 build 4de507a2), the user, 2026-11-30, in quick-run mode:**
- **Builds:** passed. The log shows `version 0.64.1 (build aa8f6f0b)` and the client's world 0.33.1 (build 4de507a2).
- **The Mechabo quests:** passed. `check quest:17` (10:20:00), `check quest:26` (10:42:42) and `check quest:27` (10:58:01), each with its pop-up written, and the client and feed agreed. Arise's Archipelago item happened to be a Magicite Shard. Lid learned Mechabo Tackle at counter 40, as in the game.
- **The radar probe:** the cause is found. Before and after a Progressive Radar arrived in flight, all 14 points read `hidden true` (`CPP_MapPinger: 0 live`, the storage's list of 14 the same). After landing and flying again, points 1 to 5 read `hidden false`, and radar treasure 5 was dug at once. So the lists and the conditions are fine: the game sets a point's hidden state only at the world map's load.
- **Not tested** (quick-run mode): the late boss rules and the laptop's timings. They go with the Stage B bosses.

**From the user, with the results:**
- When character abilities are shuffled (idea 28), Lid's Mechabo skills go in that pool.
- The Rugged Mountain Path's Adamantite chest was not shuffled, though Adamantite is in the pool. Are there others?
- Elfdrit and the Forest Path's Tellus still trigger badly. Could every boss be shown by a map actor (its battle sprite), as Belmodar and the cave masters are, for one way of looking and starting?

### Round 134 (round 133 tried; built: mod 0.64.1 build 9fcd256f, apworld 0.33.1 build e22cc0ea)

**Found off-line:**
- **Adamantite:** three chests hold it, the Rugged Mountain Path's and two in the Oblivion Palace (80 and 89 shards), and radar treasure 1. The generator kept every valuable vanilla, so the chests were no locations, and treasure 1's location took filler in place of its Adamantite. The merchant ships sell it too.
- **Boss pawns.** A boss shown on the map is an NPC pawn the level places, `BP_MapUnit_NPC_C` with a map unit id (DT_MapUnitAsset): the cave masters, Belmodar (10003), Mom Bomb (10037). Of the story bosses, only these have one in their level: Belmodar, Mom Bomb, the Tower of Mysidia's Tellus (160), Water Dragon (10046), Guardian (10022) and Lasswell (20). The others (Siren, Aether, Lux, Elfdrit, Gelidus, Ignis, the later Tellus fights, the Alluvions, Wave Lopros, Slagworm, Byblos, Malboro, Dante, Umbra, the Emperor) have a field sprite in DT_MapUnitAsset but no pawn: their sprite comes only in the story's sequence. Idea 16 found that a spawned NPC pawn destroys itself or crashes the game (it needs the map manager's placement). `BP_MapUnit_SymbolEncount` (a field monster that starts a battle on touch) is a `BP_MapUnit` too, and no level places one.
- **Three of the survey's Tier 3 fights cannot be reached:** Water Dragon and Ribosome are in the attacked Old Town (3090, `NO_ROUTE_MAPS` since round 73), Malboro in Fina's Psyche (3212, entered only from the story's battlefield 10044), and Slagworm's map 3170 has no door in.
- **Four Tier 3 fights start from a door's transition entry** (`mTransitionDataList[n].eventList2`): Wave Lopros, Alluvion (3110), the Emperor and Dante. Umbra's door is off at story 8000 and leads to event map 5181: left out for now.

**Built:**
- **The radar in flight:** each radar tick on the world map shows a hidden point whose condition holds (`G.RadarShowPoints`, with `G.ConditionHolds` for plain conditions: flags and counters joined by `&`). The log has `radar: N treasure points shown`.
- **The Adamantite chests are locations** (world): their Adamantite and radar treasure 1's go into the pool, and Aileen's forge adds the rest up to eight. Adamantite is no longer a key item (it opens no door), so `shuffle_key_items` off leaves it in. The client sends `cfg adamantite 1` for such a seed, and only then does the mod blank those chests: an older seed keeps them vanilla. Names: "Lanzelt - Oblivion Palace - 3-Star Chamber 80-Shard Chest", "... 4-Star Chamber 89-Shard Chest", "Gronoa - Rugged Mountain Path - Adamantite Chest".
- **Five more story bosses** (Stage B.2), each with a shuffled item and a Crystal Fragment: Wave Lopros (9018, flag 1253, tier A), Alluvion in the Water Shrine (9061, 1254, B), the Emperor of Zoldaad (9027, 1255, B, with the Throne Room Key in logic), Byblos (9035, 1256, B, acts twice) and Dante (9050, 1257, D). The mod's new kind `data` rewrites the door's transition entry; Byblos's bookshelf is a `list` kind with `show`, which shows it until the win. Rules from the dump's weaknesses (`boss_logic.py`). 27 story bosses, 46 fragment bosses.
- **Location names (the user's scratchpad):** "Mysidia - Magiapolis - North Hall SW Corner Chest" (chest 2130:0) is now "Mysidia - Magiapolis - Potion Factory Chest", and the four "Dirnado - Shipyard - ..." locations are "Dirnado - Dilmagia Shipyard - ...", apart from the Mobliz Shipyard.

**Round 134, part two (Stage B.2a, same build):** bosses that share a map.
- **The mod:** a map's entry in `G.STORY_BOSSES` is one boss or a list of them (`G.STORY_BOSSES_ON`). A second boss on a map has a fight row (`fight`) and a win row (`win`) of its own, so each win sets its own flag. The fight rows are the Arcane Library shelves' (`C05_Library_EncountA` to `E`): the same common encounter sequence as the shared row, and their shelves show only at story 5090 to 5108. A borrowed row's shelf flag (535 to 539) is emptied. The win rows are other magic pots' after-win rows, never the pot of the boss's own map. The `npc` kind can name the pawn by `uid`.
- **Guardian** (9904, flag 1258, tier B, Lightning) at the Mobliz Shipyard's zone 50, beside Adrastea. **Lasswell** (9042, flag 1259, tier C) at his own pawn on Sanctissimus Shrine (unit 20, uid 8), talked to, beside Gelidus: the first boss shown by its own pawn since Mom Bomb. 29 story bosses, 48 fragment bosses.
- **Left out:** Epimetheus (9905): his zone, 47, is the one round 122 moved for Adrastea, and his win leads to her in the story. Lasswell's second duel (9043) follows the first in the story; one fight is his location. The second Alluvion (9047): her fight plays on arrival in Lake Ryusei (2180), a town, where round 50 saw no battle start, and the win row would be the pot's again there.

**Round 134, part three (the user's pawn inspect; built: mod build 9fcd256f, apworld unchanged e22cc0ea):** the boss pawn probe.
- **The NPC pawn** (`inspect_BP_MapUnit_NPC_C_pawn.tsv`, Fina's pawn in a Grandshelt town, map unit 30): `BP_MapUnit_NPC_C < CPP_MapUnit_NPC < CPP_MapUnit < CPP_Unit`. It draws through a SpriteStudio component (`m_pSsPlayerComponent`, `CPP_MuchaSsPlayerComponent`) and keeps `m_MapUnitId`, `m_AnimationAssetIndex` (1) and `m_AnimationName` (idle4). Its functions include `CPP_Unit.ChangeAnimationAsset(InAssetIndex)`, `CPP_MapUnit.ChangeAnimationAssetWithStruct`, `PlayAnimation(name, same)` and `GetMapUnitId`. Nothing names a sprite project directly.
- **The sprites:** each `DT_MapUnitAsset` row lists assets (a SpriteStudio project, its material and three textures). Elfdrit's field sprite (npc0380) has the townsfolk's animation names: Setup, idle2 to idle8, move2 to move8 and their B forms.
- **Built:** `ffrap_bosspawn <map unit id> [asset index]` writes the nearest NPC pawn's `m_MapUnitId`, calls `ChangeAnimationAsset(index)`, plays idle2 and shows it. Each step is logged before it runs. The pawn's sprite component is written to `inspect_bosspawn_before.tsv` and `_after.tsv`, for another way if the asset index alone does not reload the row.

**Round 134, part three tried (mod build 9fcd256f), the user:** no crash, and nothing changed, near four NPCs in Olderion (2070) with `ffrap_bosspawn 380` and `10043`. Each call returned; the pawns were on asset 0 already, so `ChangeAnimationAsset(0)` was likely no change for the game, and `idle2` is not in a townsperson's sprite (theirs play `Idle`). The sprite component (`inspect_bosspawn_*.tsv`, `CPP_MuchaSsPlayerComponent < SsPlayerComponent`) holds `SsProject` (the Ss6Project asset, here `/Game/Chara/Field_Unit/npc0920/npc0920.npc0920`), `AutoPlayAnimPackName` and `AutoPlayAnimationName` (npc0920, down4), and has `Play(AnimPackName, AnimationName, StartFrame, PlayRate, LoopCount, bRoundTrip)`, texture and material replacement, but no call that sets a project.

**Round 134, part four (built: mod build 0aa372e8, apworld unchanged):** the probe's second try. `ffrap_bosspawn force <unit>` writes the map unit id and changes the asset to 1 and back to 0, in case a real change reads the row again. `ffrap_bosspawn project <path> <pack> <anim>` loads a sprite project, writes it into the component's `SsProject` and its auto play names, and calls `Play`. A monster sprite has one pack named after it and the animations `Setup`, `idle` and `atk` (monster305, Slagworm).

**Round 134, part four tried (mod build 0aa372e8), the user, in Olderion (2070):**
- **`ffrap_bosspawn force 380` worked.** The townsperson became Elfdrit's field sprite, standing idle (screenshot). So writing `m_MapUnitId` and then a real change of asset (to 1, then 0) makes the pawn read its `DT_MapUnitAsset` row again. The log read the old project because it read at once, before the game drew the new one. `force 10038` (The Hunger, monster113, one asset) turned the same pawn into The Hunger, at a monster's full size (screenshot).
- **`project` did not work:** writing `SsProject` and calling `Play` showed nothing new, and `Play` returned false for Slagworm's monster305.

**Found off-line, with it (Stage B.2b):** a pawn the level has, hidden at story 8000, can take a boss's sprite. Per story boss map (`dump/maps`, pawns whose visibility is false at 8000):
- **A pawn to borrow:** The Hunger (3040), Adrastea and Guardian (3060, six Guardian pawns), Aether (3070, Dilmagia soldiers), Wave Lopros (3080), the Emperor (3160, Amelia and Sierra at story 4220), Byblos (3190, Sakura at 5110), Gelidus and Lasswell (3250, the party at 6140). Some are side-quest NPCs (the Nameless Ruins' only one is the Odin quest's, `{progress:17}`); only a pawn tied to a past story value is safe to borrow.
- **Its own pawn already:** Belmodar, Mom Bomb, Tellus in the Tower of Mysidia, Water Dragon, Guardian, Lasswell, the Sanctissimus fights and Liquid Thunder and Liquid Flame.
- **No pawn at all:** Siren (3030), Lux (3230), Elfdrit (3240), Ignis (3260), Tellus in the Forest Path (3271), Alluvion (3110) and Dante (3280).
- **The boss's field sprite** (`DT_MapUnitAsset`): the eight Veritas (110 to 180), Elfdrit 380, the Emperor (330, Soze), The Hunger 10038, Adrastea 10014, Slagworm 10043, Dante 10079, and the others by name. None found by name for Siren, Wave Lopros or Byblos yet.

**Round 134, part five (built: mod build 2ede553e, apworld unchanged):** `ffrap_bosspawn spawn <map unit> [class]` spawns a `BP_MapUnit_NPC` (or `BP_MapUnit_NPC_Fixation`) 200 in front of the player, gives it the map unit, a unique id (990) and the same real asset change, and logs two seconds later whether it still stands. Idea 16's spawns used the other map kind's class each time (`BP_MapUnit_NPC` on the world map, `BP_MapUnit_NPC_Field` in a town), so a plain NPC pawn in a dungeon is untried. `G.LoadBlueprintClass` is on `G` now.

**Round 134, part five tried (mod build 2ede553e), the user:** both spawns crashed the game, in Lanzelt's map 3100: `ffrap_bosspawn spawn 380` (BP_MapUnit_NPC) and, after a reload, `... BP_MapUnit_NPC_Fixation`. The last log line both times was `SpawnActor at ...`. The crash (`tools/crashstack.py`) is an access violation reading 0xd8 inside UE4SS's `UWorld::SpawnActor`, in `UGameplayStatics::FinishSpawningActor`: the pawn's start-up reads something null, most likely the placement data a level's pawn has. So a map unit pawn cannot be spawned, whatever the class.

**Round 134, part six (built: mod build 8402922e, apworld unchanged):** `ffrap_bosspawn dot <map unit> [animation]`. `BP_MapGimmick_DotObject` is a gimmick with a sprite component (`CPP_MapGimmick_DotObject`: `m_GimmickId`, `m_AnimationName`, `m_SsPlayerScale`), whose sprite is its row in `DT_MapGimmickAsset` (six rows, among them the doves, 1390). That table's row struct is `DT_MapUnitAsset`'s (`UNIT_ASSET_DATA`). The probe copies the boss's unit row into the gimmick table (`AddRow`, its ID kept), sets the class default's gimmick id and animation, spawns a DotObject in front of the player, and puts the default back. Gimmicks spawn safely (idea 16).

**Round 134, part six tried (mod build 8402922e), the user, in Lanzelt's map 3100:** no crash, and nothing to see (screenshot). Both DotObjects spawned and still stood two seconds later, but each read gimmick id -1: the class default's id (written, the log said, -1 -> 380) did not reach the spawned gimmick, so it had no sprite row.

**Round 134, part seven (built: mod build 0cfbe120, apworld unchanged):** the DotObject spawns in two steps, `GameplayStatics.BeginDeferredActorSpawnFromClass` then `FinishSpawningActor`, with its own `m_GimmickId` and `m_AnimationName` written between them (read back and logged). Plain `SpawnActor` and a write after it is the fallback. The spawned gimmick's fields and functions go to `inspect_bossdot.tsv`.

**Round 134, part seven tried (mod build 0cfbe120), the user, in the Cave of Waters' map 3100:** no crash and nothing to see (screenshot). The two-step spawn never ran: `BeginDeferredActorSpawnFromClass` refused with "UFunction expected 6 parameters, received 5" (UE 5.3 on added a transform scale method). The fallback spawned the gimmick and wrote its id after it had started: it read 380 and 10038, but its sprite component had no project (`SsProject` nil). So a DotObject takes its sprite at start-up only. `inspect_bossdot.tsv` (`BP_MapGimmick_DotObject_C < CPP_MapGimmick_DotObject < CPP_MapGimmick < CPP_FieldObject`): `PlaySsAnimation(name, same, start, rate, loops)`, `GetGimmickId`, `GetSsPlayerComponent`; `m_SsPlayerScale` 3.5, `m_SsPlayerRotation` pitch -20, `m_IsFitBottomTheCollision` true.

**Round 134, part eight (built: mod build a4619142, apworld unchanged):** both calls get the scale method (1, MultiplyWithRoot): `BeginDeferredActorSpawnFromClass` six parameters, `FinishSpawningActor` three. After start-up, `PlaySsAnimation` plays the animation.

**Round 134, part eight tried (mod build a4619142), the user:** **it works.** `ffrap_bosspawn dot 380` and `dot 10038 idle` put Elfdrit and The Hunger in front of the player (screenshot), each with its sprite project (npc0380, monster113) and still there afterwards. The player walks through them. So a boss can be shown on any map: a DotObject gimmick, spawned in two steps with the boss's unit row copied into `DT_MapGimmickAsset`. The Hunger shows at a monster's full size (the gimmick's `m_SsPlayerScale` is 3.5).

**Round 134, part nine (built: mod build f041488b, apworld unchanged):** a DotObject is a map gimmick with an event list (`m_EventList`) and an interact type (`m_MapInteractType`, `eMapInteractType`: 4 Check as shipped, 10 Battle). `ffrap_bosspawn dot <unit> <anim> <group>` gives it an event list entry that runs a spare Arcane Library fight row (`C05_Library_EncountE`) set to the group, and interact type Battle, to see whether interacting starts the fight. Its box gets an extent of 60 x 60 x 100 and the `BlockAllDynamic` profile, to stop the player walking through.

**Round 134, part nine tried (mod build f041488b), the user, in map 3100:** the spawned Elfdrit is solid (screenshot): the player cannot walk through him, though from the sides the box is thin. Interacting does nothing, and no prompt shows. So a spawned gimmick's event list and interact type are not enough: the game's interaction most likely runs through a trigger volume that placed objects get at the map's load. The two-step spawn ran (`m_GimmickId reads 380` before start-up, `PlaySsAnimation returned true`, the sprite project npc0380).

**Round 134, part ten (Stage B.2b, the user's choice: walk into the boss; built: mod build 456ec3f6, apworld unchanged):** every story boss is seen on the map.
- **The sprites:** each story boss in `G.STORY_BOSSES` without a pawn of its own has `sprite` (a `DT_MapUnitAsset` id, or a `DT_BtlUnitAsset` id where the boss has no field sprite: Siren 451, Wave Lopros 2013, Byblos 428) and its idle animation (field sprites `idle2`, monsters and summons `idle`, from the sprite projects' own lists). Belmodar, Mom Bomb and Lasswell keep their own pawns.
- **How:** `G.BossSpriteRow` copies the row into `DT_MapGimmickAsset` before each spawn (added rows do not stay), and `G.SpawnBossSprite` spawns the sprite gimmick in two steps with the ID written between them. `G.BossSpriteTick`, from the story boss sync on the boss's map, spawns it at the boss's trigger (the moved zone for Adrastea) at the player's height once the player is within 3000 and 1000 up or down, spawns it again after a map load frees it, and removes it once the boss is won. It has no collision: a fight that did not start must not leave a sprite blocking a path. The fight stays at the boss's zone or door, which the sprite stands on.
- **The probe** is cut down to `ffrap_bosspawn <map|battle> <id> [animation]`, for checking a sprite. The pawn modes (`force`, `project`, `spawn`) are gone.

**Round 134, part ten tried (mod build 456ec3f6), the user, in the Cave of Waters (3080):** Wave Lopros's sprite stands in the back chamber's doorway, and walking into it starts the fight (screenshot). But on the first visit it was not there: the sprite spawned at the player's height (`at 3150, 100, 102`) while the player was on the floor below, about 800 under the door (Z 900), so it was under the floor. After a load near the door it spawned at 902 and showed.

**Round 134, part eleven (built: mod build 6afec709, apworld unchanged):** a sprite stands at its trigger's own height, which is the player's standing there (the door at 900, the player at it 902), whatever floor the player is on. `sprite.z` can raise or lower one boss's sprite.

**Round 134, part eleven tried (mod build 6afec709), the user:** loading a save in the Cave of Waters showed Wave Lopros as a large white square in the doorway (screenshot). The sprite spawned during the save's load (12:56:55.62, before the mod saw the map, `map nil -> 3080`): too early for its material and textures. The ready flag (1441) did not stop it, as it is in the save and a load brings it back on.

**Round 134, part twelve (built: mod build 50b46d4b, apworld unchanged):** a sprite spawns only once the field has been up about 2 s on the boss map (`BOSS_SPRITE.ready`, set by main.lua from its own count, which a load and a map change reset).

**Round 134, part twelve tried (mod build 50b46d4b), the user:** still a white square after a fresh start and a load, now 2 s after the field was up (13:03:38). So the timing was not it. The difference from the good spawn (12:50): the user had fought Wave Lopros just before, and the battle sprite row (`DT_BtlUnitAsset` 2013) names the battle material, `M_Ss_Component_PBRBattle`, where field rows name `M_Ss_Component_PBR`. Not in memory on a fresh start, it drew white. Elfdrit and The Hunger (field rows) were right on a fresh start in part eight.

**Round 134, part thirteen (built: mod build 3331c458, apworld unchanged):** Wave Lopros's sprite is the Lesser Lopros field row (`DT_MapUnitAsset` 10049: the same monster198, with the field material). Siren and Byblos have only battle rows: the battle material is loaded before their sprites spawn. The 2 s wait stays, as a sprite made before the field is up gains nothing.

**Round 134, part thirteen tried (mod build 3331c458), the user:** still a white square after a fresh start (`sprite map 10049 at 3150, 100, 900`). So the material was not it either. A check of all 17 sprite rows found two whose colour texture (`textureBaseColor`) is in another monster's folder: Wave Lopros's 10049 (monster198) takes `monster199_tex`, and Dante's 10079 (monster159) takes `monster161_tex`. The gimmick draws only what is in memory, and its sprite project brings only its own folder. The good spawn at 12:50 came after the Wave Lopros fight had loaded monster199.

**Round 134, part fourteen (built: mod build 69f6dca1, apworld unchanged):** a sprite can name assets to `load` before it spawns. Wave Lopros loads `monster199_tex` and Dante loads `monster161_tex`; a sprite whose asset will not load is not spawned, and the log says which.

**Round 134, part fourteen tried (mod build 69f6dca1), the user:** Wave Lopros's sprite was right after a fresh start (passed). It also showed behind its own battle, with the monster's animation: the fight is drawn in the field's level. Alluvion (Water Shrine, map 3110): her sprite stood in the doorway at the lift's bottom stop, but the first time the player walked through the door to the next room with no fight. Coming back out and in again started it. The user had ridden the lift down to the door.

The door is not judged by place, so the lift's height is not it. The fight's condition was `!{flag:1254}&{flag:1441}`, with 1441 the ready flag: off until the field had been up about 2 s, off again in any menu or scene. The log has a save written at 13:17:13 from the menu (the flag off) and loaded at 13:19:07. A door with a list of destinations, as a zone does (round 76), seems to choose by the conditions as the player arrives, when the ready flag was always off. So a first pass went through as a plain door, and Elfdrit's and the Forest Path's first-time misses were likely the same.

**Round 134, part fifteen (built: mod build 254af6ff, apworld unchanged):** the guard is turned around. Flag 1441 is now the fought flag: each story boss fight row sets it (`OnFlagList`), a fight needs it off (`!{flag:<boss>}&!{flag:1441}`), and main.lua clears it once the field has been up about 2 s on a boss map, or at once on any other map. On arrival it is off, so the fight is live. A save from an older build on a boss map can hold 1441 on: the first pass there may miss once. Boss sprites hide while the field is away (battles, scenes, menus) and come back once it has been up 2 s.

**Round 134, leg 1 (mod build 254af6ff, apworld e22cc0ea, 2026-11-30), the user:** testing is going well so far.
- Builds: right.
- Location names: passed ("Mysidia - Magiapolis - Potion Factory Chest" and the four Dilmagia Shipyard names).
- Wave Lopros and Alluvion: passed. Each fight started, and the door worked as a door after the win. Alluvion started on the first walk-in with part fifteen's fought flag.
- Mobliz Shipyard: Guardian passed. Adrastea's zone works, but on touching it the player walked back towards the entrance before the fight. The zone was moved in front of the lift (round 122), and its event's walk still led to the story's spot.
- Boss sprites: every one met looked right and showed on the map as expected.
- **Dante: the fight and sprite were fine, but after the win the Crystal Tower's teleporter did nothing**, which blocks the climb and the end of the game. The log: won at 14:52:14, then `won true` lines until the player left at 14:52:49. The door (uid 2, not auto) has two entries: the fight at story 8010 (`isEventOnly`, map -1), and the teleporter to point 10001 at any other story. The mod made the first the fight (`!{flag:1257}&!{flag:1441}`). Once won, the first entry fails and the second holds, yet the door did not take it in that visit. Tellus's door (round 74) needed the same: its fight entry became a plain door again after the win.
- In the log: bosses won were Mom Bomb, Siren, Guardian, Aether, Wave Lopros and Dante; the fought flag was cleared after each (6 times), and no fight started twice. `final boss lock: the last climb's trigger was not found` on arrival in the Crystal Tower is the known line from round 57 (the trigger loads only near the climb).

**Round 134, part sixteen (built: mod build 27295d91, apworld unchanged):**
- A `data` boss door (Wave Lopros, Alluvion, Dante): once the boss is won, its fight entry becomes a plain door to the door's own destination (the first other entry that is not event-only: `mapId`, `pointId`), with no condition, and the fight event's condition is the boss's `!{flag:N}`. The door's own `m_IsEventOnly`, `m_MapId` and `m_PointID` are written to match.
- Adrastea's zone has `nowalk`: its event's walk target is cleared, so the fight starts where the player stands.

**Round 135, part one (built: mod build ba029c5c, apworld build a400217c, world 0.33.1):** the roadmap's v0.34.0 section was in the file twice (the second copy older, with v0.33.0's Stage C); the older copy is gone. Stage B.8, the Arena: `arena_ranks` (0 to 4, off by default) makes ranks 1 to N boss locations, each with a Crystal Fragment, checked by the first clear flags 116 to 119 (docs/bosses.md, Arena). `final_boss_fragments` is lowered to what the seed has, and its maximum is now 52.


**Round 135, part two (off-line survey, no build):** hosts for the Stage B bosses with no map actor, and Stage C's shops. The no-actor scenes (Leviathan, Ignis 9023, Evan, Lazarov, Aether 9045) start from a map's `startupEventList` on arrival at one story value; only Ignis has a zone on his own map to host him (docs/bosses.md, section 4b). The espers, Gilgamesh and the character-quest bosses are seen by a flag or a counter, so they can be built as the Arena was. The five merchant ships are one-time purchases with their own flags (945 to 949), so they can be built as the NPC gifts were; the town shops keep no record of a purchase and need a probe (IDEAS.md, idea 31).

**Round 135, part three (built: mod build 1b861514, apworld build 15064773, world 0.33.1):** Stage B.7, the Chamber of Arms. `include_chamber_of_arms` (off by default) makes seven first awakenings boss locations, each with a Crystal Fragment, checked by the pedestal's flag (docs/bosses.md, Chamber of Arms). Each needs its base weapon, which is progression while the option is on. The other five pedestals wait, as no location holds their weapons. `G.BOSSES` entries behind an option now say which (`option`, `need`), for the Arena and the Chamber alike. `final_boss_fragments`' maximum is 59.

**Round 136 (built: mod build 10aafa1c, apworld build 6aea14fc, world 0.33.1):** Stage B.4, the espers, and Stage C.2, the merchant ships, both off by default.
- `include_espers` makes Ramuh, Titan, Ifrit, Shiva and Odin's Shadow boss locations, each with a Crystal Fragment. `G.BOSSES` can now check a counter (`progress`, `value`) where a win sets no flag: Odin's Shadow, counter 17 at 30. The Gaia Hammer is a key item in the pool, and Titan needs it. Titan's rock asks for exactly one hammer, so the Arena's rank 2 row gives the stand-in in its place (`G.GAIA_HAMMER`, through `G.RowItemToStandIn`, which the Throne Room Key's rows now use too). Bahamut is left out.
- `include_merchant_ships` makes ships 1 to 4 locations (`data/merchant_ships.tsv`). They go through the NPC gifts' path: `gifts.lua` lists them with `ship`, the sale rows give the stand-in, and the check is the sale's flag. The ships sail, so the early pop-up reads the ship's place live (`G.MerchantShipDistance`, matched by actor name), within 3,000 units. Logic asks for the Airship only.
- With both ships and the Chamber of Arms on, Elnath (Tome) and Shaula (Cloak) are locations too. `final_boss_fragments`' maximum is 66.

**Round 134, leg 2 (mod build 10aafa1c, apworld build 6aea14fc, world 0.33.1; tested 2026-12-01):**
- Passed: the builds, the radar received in flight, the Adamantite chests, Dante's teleporter after the win, the Emperor and Byblos, the sprites seen (Tellus three times, Lux, Elfdrit, Gelidus, Ignis, the Emperor, Byblos), the first walk-in, the Arena's ranks, the Chamber of Arms' fights, and the merchant ships. Ship 1's pop-up came 117 away, well inside the 3,000 guess.
- Adrastea: the walk to the story's spot still ran, though the log said `walk off`.
- Titan: no Examine at the rock with the hammer. The log shows `item 10499 x1: ok (held 1 -> 2)`: Fledgling Battle 5's first-time reward is also the Gaia Hammer (`CDT_Colosseum_RankBattle`), and the rock asks for exactly one.
- Behemoth: no fight in the Crystal Tower. His walkway runs its row at story 8020, which the game wrote after Dante; with Dante a location since round 134, nothing writes it.
- Lasswell's sprite showed in Sanctissimus, but the scene moved to the next room before the player reached it. The user: leave that fight out.
- Notes from the user: the welcome window lacks the new options; Ifrit and Shiva need the airship; Ever Blooming needs Byblos first; the Pharm shiny on the islet ESE of Dragon's Maw needs a full clear of Dragon's Maw; Byblos's sprite hid in the shelves; Ignis's sprite came only as the fight started (he is up a slope); the reward pop-up after Victoria Revivified had the wrong font; "Learned from the story" should leave the item feed; no continent in location names (world map shinies and radar treasures reordered); no "(Vision)" in item names; battle sprites for every boss; the Arena's first-time rewards for each battle; in the Chamber of Arms the awakened weapons in the pool and the fights' rewards as Archipelago items (the Ragnarok fight gave nothing); Sanctissimus's steles must be read before each fight; Victoria's Cave was greyed out on the map during Victoria Revivified, but fast travel worked.

**Round 137 part one (mod build a72719d5, apworld build 37dd0547, world 0.33.1):** fixes from leg 2.
- Names (`data/location_names.tsv`): no continent, except world map shinies and radar treasures, which read "World Map Shiny - <continent> - <place>". Places named only by their continent keep it ("Zoldaad Castle", "Zoldaad Dungeon", "Grandshelt Castle"). World map espers are "World Map: Titan". Visions have no "(Vision)" unless their name clashes with another item's (none do).
- Logic: Ifrit and Shiva in `data/airship_only.tsv`; quest 7 (Ever Blooming) after Byblos; shiny 1000:149 after Intangir and the Rogue Magitek Weapon (`AFTER_BOSS_KEYS`).
- Behemoth (9051, flag 1260) is a boss location: kind `data` on the walkway (transition uid 11), with Lasswell's old fight and win rows. The walkway has one entry, so once he is won that entry is given back as a plain walkway (`G.PlainTransition` or the entry itself). Tier B at 39, as round 73 set it. Lasswell (9042) is out.
- Every boss sprite is the battle sprite (`DT_BtlUnitAsset`, ID = the unit's). Only Dante's and Wave Lopros's need a texture from another folder, which they already load. `shift` moves a sprite (Byblos, 350 towards the camera, which looks along +Y). `near` is 8,000.
- Adrastea: `nowalk` also clears the zone's own `m_MoveTargetPoint` (`CPP_MapGimmick_EventTrigger`), which the event entry's walk did not cover.
- The coloured names took the key guide's font; with no HUD (a black screen) they had the engine's default. They now load `/Game/UI/Font/SystemText` then.
- The welcome window lists the Arena (with its ranks), the Chamber of Arms, espers and merchant ships. "Learned from the story" goes to the log only.

**Round 137 part two (mod build f6cfc8da, apworld build f8df934a, world 0.33.1):** the Arena's battles, the Chamber of Arms' weapons and Sanctissimus's steles.
- The Arena: `data/arena_battles.tsv` (from `CDT_Colosseum_RankBattle`) lists the 20 battles and their first-time rewards. With `arena_ranks` N, the battles of ranks 1 to N are locations (`arena:<ID>`, ID 8_600_000_000 + battle), each after its rank's fights in logic. The mod writes the stand-in into their `RewardData.FirstWinItemList` at load and on each visit to the Colosseum, and sends a battle's check once its `Status` in the save's `colosseumProgress.RankBattle` is 3 (the game's `{colosseum:N}==3`). With the espers on, Fledgling Battle 5's Gaia Hammer gives the stand-in whatever the ranks, and that location's hammer stays out of the pool, as the espers add one.
- The Chamber of Arms: each fight holds its awakened weapon (`reward` in `data/bosses.tsv`), so the weapons go into the pool, and the win rows give the stand-in (`G.ARMS_REWARDS`, only for fights that are locations). Alpherg (9957, Greatsword, flag 901) and Sadalsuud (9954, Cuirass, flag 909) join, as Fledgling Battle 3 and Brawler Battle 5 hold their base weapons. Alpherg is weak to ice and wind; Sadalsuud has no weakness. The Bow's (Dabih) waits: Chloe's event is no location.
- Sanctissimus: the four steles (uids 101 to 104) set flags 617 to 620 when read; the mod sets them on arrival (`G.ReadSteles`).
- Victoria's Shrine (3213): leg 2's first visit was too short to count as walked in, so it was marked unseen until the second. Fast travel to it still worked: left open.

**Round 138 part one (off-line, apworld build 9f83f536, world 0.33.1):** Stage C, the shops, world side.
- The save keeps shop purchases: `CPP_MuchaGameSaveData.shop`, a list of `SaveData_ShopItem` (`ItemId`, `ShopID`, `MaxOrderNum`, `CurrentBuyNum`). Round 135's survey had missed it.
- `include_shops` (off by default) makes every slot of a shop open at story 8000 a location (534), holding its own item. The mod side waits for the probe (idea 31).

**Round 138 probe (the user, 2026-12-01, the airship's item shop):** `save.shop` held five records, one per item with a limit (X-Potion, Mist X-Potion, Phoenix Pinion, Fuma Shuriken, Chef's Knife: shop 25), with `MaxOrderNum` from the table. Buying an X-Potion moved its `CurrentBuyNum` from 0 to 1; the Hi-Potion, with no limit, made no record. `ffrap_layout Hi-Potion`: a list entry is `WBP_ActionEntryBase_C`, its name the CommonTextBlock `Text_Name` in a ScaleBox. `ffrap_find Shop`: the screen is `WBP_SHOP_TradeWindow_C`, with `VM_Shop_TradeWindow` (`ShopID`).

**Round 138 part two (mod build 96dd23a6, apworld build 3b506ba8, world 0.33.1):** shopsanity, mod side.
- `shops.lua` (generated) lists the 534 slots. With `cfg shops`, `DT_ShopList` gives each slot a limit of 1 (`G.ShopListPatch`, after a load and on each map), so the shop makes a record for it. A record bought with its limit still 1 is a purchase: the check, the item taken back out of the bag (`G.TakeItem`: the inventory library with a negative count, else the save's row), and the record's and the table's limit raised to the game's own plus one (999 for none). A raised limit with one bought marks the slot handled for later loads; the slot sells its own item again.
- The shop list's names: in `WBP_SHOP` entries, a `Text_Name` showing a slot's item not bought yet becomes a row with the Archipelago item's name in its colour (`G.ShopNameColors`, through `G.ColourBlock`, which the Quests screen's rewards now share). `ffrap_shop on|off|trace`.
- The welcome window lists shops.

**Round 138 part two, tested (the user, 2026-12-01, mod build 96dd23a6, apworld build 3b506ba8):** shops work. Each purchase sent its check, and the bought item left the bag (`AddInventory` with -1), even when equipped from the shop's equip question. The UI: the Archipelago names were far bigger than the game's and centred; Felicitas's Knight's Jacket stayed the game's (the shop list shows "Knight’s Jacket" with a curly apostrophe, `shops.lua` had a straight one); the item icon stayed; the purchase dialog and the equip question name the game's item; your own item gave both "Bought" and "Received" in the feed.

**Round 138 part three (mod build 5bcd9a03):** the coloured names take the block's own font size and its alignment in its slot; the entry's icon (`Slot_32_Icon`, found up from the name's ScaleBox) is hidden while the Archipelago name shows; `shops.lua` names come from the game's own item names; no "Bought" line for your own item. The two dialogs wait for a layout probe.

**Round 138 part three, tested (the user, mod build 5bcd9a03):** the purchase dialog's name is `WBP_SHOP_ItemDetailEntry_C`'s CommonTextBlock `Text_Name`, in a WidgetSwitcher (with `Text_NotEquip`), in the same icon panel as the list's. A bought slot with no limit of its own showed "Remaining: 998". The user: make each slot behave like an item, not gear, so it asks no "Equip now?" and compares no stats, and hide the hover box's description and stats.

**Round 138 part four (mod build 1588e996, apworld build 9efabe96):** each slot that is a location sells a stand-in: a consumable its shop does not sell, the ones no shop sells first (`shops.lua`'s `standin`), different for each slot of a shop. Its price ratio is the slot's price plus a quarter over the stand-in's buy price, so the game's price (buy price times ratio) is the slot's own, floored or rounded (`tests/tools/test_shop_standins.py`, with float32 ratios). The stand-in's record shows the purchase; the stand-in is taken back, the record's limit goes to 2 (handled), and the slot sells its own item at its own limit and ratio, so no "Remaining: 998". The purchase dialog's `Text_Name` gets the Archipelago item's name and its icon is hidden. The hover box waits for a layout probe.

**Round 138 part four, tested (the user, mod build 1588e996, apworld build 9efabe96):** the stand-ins work: the prices are the slots' own, gear asks no "Equip now?" and compares no stats, and the purchase dialog names the Archipelago item. But buying several slots in one visit jumbled the list: the mod wrote the slots at each purchase, the game rebuilt the list (sold-out lines last), and lines used again for other items kept our names or came back centred. The user: hide a bought line until the shop is opened again, show no Held count on a slot, and hide its hover box (`WBP_Tooltip_C`, text in `WBP_Tooltip_Action_C`'s `Text_Description`). `patches: shops` took up to 525 ms now and then.

**Round 138 part five (mod build a066d926):** a purchase sends its check and takes the stand-in back at once, but the slots are written only once the shop is closed (`state.shopTaken` keeps the take-back to one). Meanwhile the fast tick hides a bought slot's row (`WBP_SHOP_ItemData_C`, found by `PathButton:GetItemId()`), sets a slot's Held count (`InventryNum_1`) to "-", and makes the hover box see-through while it shows a stand-in's description (`items.tsv` now has each item's description; `shops.lua`'s `standinDesc`). The names keep the list's alignment (left, centred down) on colouring and on putting the game's block back. The shop tick's perf steps are split.

**Round 138 part five, tested (the user, mod build a066d926):** buying many slots in one visit works, and Held reads "-". But a hidden row was still a stop for a gamepad (the mouse could not pick it), and each purchase showed the game's own names for a moment before ours. The slots' prices were coloured: the game colours a price whose ratio is not 1 (`DA_ShopCorrectPriceTextData`: Discount cyan, Premium yellow, Shortage red). `patches: shops, names` took up to 862 ms.

**Round 138 part six (mod build 10531817):** no row is hidden. A slot bought while the shop is open has its entry emptied (ItemId -1, as the table's own padding, `G.ShopRemoveSlot`), so the next list the shop builds leaves it out; until then it is the game's "Sold Out" line with the Archipelago name greyed. `G.ShopListPatch` finds an emptied entry by its place when the shop closes. The names, the purchase dialog's name and the hover box are on the fast tick. The Discount and Premium price colours are white with shops on; Shortage stays red. The SystemText fallback font is looked up once a session.

**Round 138 part six, tested (the user, mod build 10531817):** the gamepad no longer stops on a bought line. But the prices were still coloured until a purchase and a second opening: the log said "2 price colours made white" at every write, so the game loads `DA_ShopCorrectPriceTextData` afresh and the write at load was gone by the time a shop opened. The hover box still showed on slots: `G.ShopTooltipTick` only acted when its own state changed, so a box made afresh stayed shown. The first switch to our names waited for the slow tick, and making the lines held the game 553 and 697 ms (`fast: shop`). `WBP_Money_C:SetTextColor` takes an `FSlateColor`, which this mod never passes.

**Round 138 part seven (mod build c3e82eda):** the fast tick finds the shop itself; as one opens it writes the price colours (their data in memory then) and works out the names (`state.shopView`). The hover box's opacity is set on every box each pass, and each text it saw is logged once. At most three lines are made a pass (`G.SHOP_COLORS.MAX_NEW`), and the first pass that makes any logs how long it took.

**Round 138 part eight (mod build ce186aed):** fixed the Sell tab bug (`G.ShopOnScreen` checks `VM_Shop_TradeWindow.IsBuy`, returning `nil, true` when selling so recycled rows, Held counts, detail icons, and tooltips restore immediately while keeping `DT_ShopList` untouched until the shop closes). Added an opt-in first-frame UI hook probe behind `ffrap_shop instant on` (off by default): hooks `CPP_VM_Shop_TradeWindow:SetShopID` at startup (patching price colours and registering the Blueprint hooks as the shop loads) plus `WBP_SHOP_ItemData_C:SetOptionMenuEntryInfo`, `WBP_SHOP_TradeWindow_C:HandleChangeFocusedList`, `WBP_SHOP_ItemDetailEntry_C:SetItemID`, and `WBP_SHOP_TradeWindow_C:HandleOpenTradeDialog` (also renaming `WBP_DialogCustomContet_ShopBuy_C`). Dump checks showed `WBP_Tooltip_Action_C:SetText` is an empty stub (MVVM-bound), so tooltips are suppressed via `bAllowDisplayTooltip` and `HideTooltip()` on focus change.

**Round 138 part eight, tested (the user, 2026-12-01, mod build ce186aed):** the Sell tab fix passed with no issues, the hover box stays hidden on all AP items, initial shop open prices are white, and without `instant` names cascade quickly down the list. `ffrap_shop instant on` worked cleanly with no crashes and looks much better. Two nits appeared in the recorded video: prices turned yellow again after the first purchase, and the most recently bought item moved to the bottom of the list as `Sold Out` until the next purchase.

**Round 138 part nine (mod build 5a1856ee):**
- Shop `instant` hooks are now on by default (`G.SHOP_COLORS.instant = true`).
- Added native hook `CPP_VM_Shop_TradeWindow:ClearBuyItemSelect` (`list`), which runs inside `CreateItemList()` right after `Trade()` and before `GetBuyCommandEntryInfo()` re-reads `DT_ShopList`. The handler runs `state.shopProcessPurchases(true)` to remove bought slots (`ItemId = -1`) before the list rebuilds so purchased items disappear right away instead of moving to the bottom as `Sold Out`, calls `game.ShopPriceColors()` (which now patches both `LoadObject` and every live `CPP_DA_ShopCorrectPriceTextData` instance so prices stay white after every purchase), and refreshes `state.shopView(shop)`.
- Added an opt-in first-frame pop-up hook probe (`ffrap_popup instant on`, off by default, logs steps to `ap_trace.txt`): hooks `CPP_BFL_Dialog:OpenDialog`, `WBP_DialogBox_C:SetDialogTag`, and `WBP_DialogBox_C:OnUpdateMessage`. When `SetDialogTag` populates an `"obtained"` dialog whose `Overlay_Custom` is not collapsed, `state.popupScanAndApply(dialog)` scans checks and rewrites the dialog on frame 0 via `G.ChestPopup(text, span, dialog)`, with a 0.5 s grace window in `G.ChestPopupRestore` before `OpenWidget` flips visibility and immediate row cleanup when `OnUpdateMessage` or a new `SetDialogTag` replaces the message.

**Round 138 part nine, tested (the user, 2026-12-02, mod build 5a1856ee, apworld build 9efabe96):**
- Shops, eighth pass: all good. With `instant` on by default, prices stay white after each purchase, a bought slot leaves the list at once, and the Sell tab stays intact. Long names already fit: the row's ScaleBox shrinks "Blue-eyes White Alligator Trading Card" to the column. The user asked for the owning player's name on another player's item ("Rat's Clump of Hair"), as in the pop-up and the feed.
- `ffrap_popup instant on`: the first chest's pop-up was right from the first frame. Every later chest and pickup showed "You found Rat's:" over the game's gil icon and "0", with no coloured name. The log had `popup hook: SetDialogTag handled in 2.0 ms` for the first chest only, then `chest pop-up for ...: text set, item line hidden, the name in its colour` for each later one.
- **Cause (off-line, `WBP_DialogBox` bytecode dumped with `DUMP_BYTECODE=1`):** `SetDialogTag` calls `CreateEmbedCustomWidget` (clears `Overlay_Custom`, adds the tag's custom widget) and then sets `Overlay_Custom` visible when it has children. `OnUpdateMessage` only sets `Text_Message`. Both are Blueprint functions, so our hooks run after them. A new dialog's item line starts collapsed, so on the first chest only the `SetDialogTag` hook found it ready. The game then uses the same dialog again. On a reused dialog the item line is visible from the last pop-up, and `OnUpdateMessage` comes first: its hook wrote our pop-up. Then `SetDialogTag` showed the item line again, and its hook's forced restore took our coloured row out. Our text stayed, and it no longer said "obtained", so nothing wrote it again.

**Round 138 part ten (mod build 8358013f):**
- `G.ChestPopupRetag(w)`: in the `SetDialogTag` hook, a dialog that still shows the message we wrote keeps our pop-up. The mod hides its item line again and keeps the coloured rows, with no forced restore. The log line is `popup hook: SetDialogTag kept our pop-up, item line hidden again`. If the tag has no item line (the Blueprint collapsed it), the line says `but the tag has no item line`. Each hook logs its first pop-up with its time (`popup hook: OnUpdateMessage handled in ... ms`).
- Shops: another player's item reads "Rat's Clump of Hair" in the list, the detail entry and the purchase dialog. Only the item's name is in its colour, as in the pop-up.


**Round 138 part ten, tested (the user, 2026-12-02, mod build 8358013f, apworld build 9efabe96):**
- `ffrap_popup instant on`: passed. Every pop-up in a row was right from the first frame.
- Shops: other players' names passed. The longest, "Rat's Limited Edition Vintage Superhero Lunch Box Complete with Thermos", shrinks to fit its row: small but readable, and names that long are rare.
- Round 137's first three checks passed earlier in the cycle: the builds (mod f6cfc8da, apworld f8df934a), the new location names, and the welcome window's new lines.
- The user felt some stutter again on the desktop. This morning's `perf:` lines were in the usual range: the slow tick averaged 5.9 to 7.8 ms with 0 to 4 runs over 25 ms (map changes and the new game), and the fast tick 0.6 to 0.7 ms (max 23 ms, the first shop opened). The fast tick's shop search (`FindAllOf WBP_SHOP_TradeWindow_C`, about 0.3 ms ten times a second) is new in round 138 and too small to feel. No `perf:` lines from the moment it was felt yet.

**v0.33.1 tester build (mod build 01b5f417, apworld build 269df588):** `instant` pop-ups on by default (`ffrap_popup instant off` turns them off). `priority_story_bosses` is in the Locations option group, next to `priority_bosses`, so the Launcher's template keeps it there. The template yaml requires world 0.33.1.

## Round 139 (v0.33.1 tried: mod 0.64.1 build 01b5f417, apworld 0.33.1 build 269df588; built: mod 0.64.2 build 984260ca, apworld 0.33.2 build 4fb5be51)

**Tested (the user, 2026-12-02, an async with another tester, with screenshots and the log):**
- Builds: passed (`version 0.64.1 (build 01b5f417)`, apworld `269df588`).
- Shopsanity with other players: passed. Each purchase sent its check and left the list at once.
- Pop-ups from the first frame: passed. `popup hook: SetDialogTag kept our pop-up` shows all through the log. Ifrit's win (boss:9910) logged `no chest pop-up on screen`, the known case for boss wins with no item pop-up.
- **Behemoth: failed.** No sprite on the walkway and no fight when walking through it. The log said 0 transitions for map 3280.
- Victoria's Shrine [?]: the user saw it with the Weapons Factory (3130, 3131). The first visit, at 10:06:12, lasted about 3.6 s, and the mod marked it never seen at 10:06:15 (the round 117 rule needs two passes with the field up). "O General! My General!" then took the player there; the place was grey and could not be fast travelled to until the walk-in at 10:18:25. This is the rule working as built. Relaxing it to one pass is open.
- The user asked for the merchant ship's offer to name the Archipelago item, with the player's name when it is someone else's, and for no "Bought ..." feed line: "Sent ... to ..." already says it.
- Other log lines: `shop hook: view ready for shop -1` on the airship (20001), harmless. A stale client line `world version 0.33.1 (build 9efabe96)` before connecting, from the client's last session file.

**Causes (off-line):**
- **Behemoth.** His event row is in the walkway actor's own `m_EventList2` (uid 11, `BP_MapTransitionTrigger_C_18`, Condition `{progress:0}==8020`, EventId `C08_807_01`, `m_PointID` 30003). The actor has no `mTransitionDataList`, so round 137's kind `data` found nothing. The dump's actor JSON shows it plainly.
- **Stutter after the Quests screen.** `patches: quest colours` took 79, 99, 177, 468 and 518 ms on ticks after reward lines had been browsed. Each coloured row was looked up again (block, row, parent) after its line was freed, and a `StaticFindObject` that finds nothing seems to cost about 7 ms (round 120 saw the same). The spikes grew about 25 ms per row.
- **The `locks` step grew** from 18 to 42 to 73 ms over the session. The airship pawn's `m_ShadowDecalSphareTraceActorsToIgnore` gained about 24 null entries at each landing and boarding (135 to 255 over five shinies), and the pass that reads the list went through all of them.

**Built (mod 0.64.2 build 984260ca, apworld 0.33.2 build 4fb5be51):**
- Behemoth is kind `list` on `BP_MapTransitionTrigger_C`'s `m_EventList2`: while he stands the entry runs his fight (`C05_Library_EncountB`), and after the win the condition holds the fight off for good.
- Each coloured row keeps the path of its line (`owner`). `G.DropGoneRows` drops a row whose line is not among the live lines (one `FindAllOf`), with no look-up: `quest colours: dropped N rows whose line is gone`. The shop rows use the same.
- The shadow list's null entries are taken out: the list is emptied and its live entries put back. The log line ends `N null taken out`.
- Merchant ship offers: `DT_GimEv_MerchantShip`'s rows `GimEv_MerchantShip_004` to `_007` (ships 1 to 4) read "Got me <item> here! Yers for <price> gil!", with "<player>'s <item>" for another player's (`G.ShipOfferText`, `state.shipTextTick`). The game's own line is kept first and put back on a save not linked to the seed. `data/merchant_ships.tsv` has an `offer` column, and `gifts.lua` carries each ship's `price` and `offer`.
- No "Bought ..." feed line for a shop slot.

## Round 140 (mod 0.64.2 build 984260ca tried, apworld 0.33.2 build 4fb5be51; built: mod 0.64.2 build 7be83273)

**Tested (the user, 2026-12-02, a new seed on foot on Mysidia, airship as an item):**
- Builds: passed (`version 0.64.2 (build 984260ca)`, `client: world version 0.33.2 (build 4fb5be51)`).
- No "Bought" lines: passed. Six shop slots bought in shops 17 and 18 logged `check shop:...` and `Sent ...` only.
- Quest screen stutter: passed. `quest colours: dropped 6 rows whose line is gone` (then 5, then 11) on leaving the screen, and no tick over 55 ms but the save loads (99 to 119 ms, the table patches of a new save).
- Merchant ship offers: the log has `ships: 4 offers name the location's item`; the user has not talked to a ship yet. The refresh costs about 12 ms once a minute (`patches: ship offers`).
- Airship landings: not tested (no airship yet). One line: `23 boxes on the airship's shadow list (137 -> 137, 0 null taken out)`.
- Timings: the slow tick averaged 4.9 to 8.5 ms, the fast tick 0.7 to 1.1 ms. The world map's arrival tick took 40 to 55 ms (`locks` and `loot`, about 25 ms each), as before.
- **The unobtained airship could be reached by fast travel from a dungeon** but not from the world map (the user). Once on board the helm flew it; a map change took it away, but the Map screen kept it as a fast travel place.
- The user asked what the walk-in rule's "two passes" are (round 139's Weapons Factory).

**Cause (off-line, `DA_WldMapParameter`):** `FastTravelProperty.ConditionBehaviorList` has three conditions: the map type (in a dungeon), an event under way, and a place not visited (`bCheckLockedMap`). The game takes the first that holds. Round 84 made the map type's condition travel, and it was first, so from a dungeon it answered before the not-visited one was asked. Round 117's fast travel to Grandport, marked not visited, came from Waterfall Way (3100), a dungeon: the same cause, not a mark the Map screen ignores. The airship's maps (20001, 20002) are on no continent, so nothing marked them not visited again after the visit.

**Built (mod build 7be83273):**
- With dungeon fast travel on, the map type's condition is moved to the end of the list (`G.DungeonFastTravel`); off puts it first again. From a dungeon, a place not visited and an event under way still refuse.
- Until the Airship item, the airship's maps are marked unknown and not visited each pass, as a locked continent's are, unless the player is on board (`G.UnvisitLocked(walked, shut)`).

**The walk-in rule, for the record:** the mod's slow loop runs every 0.5 s, and the visit step runs on every other pass, so once a second. A place counts once two of those passes in a row find the player on that map with the field up (`G.OnField`: the field HUD showing, so no map fade, scene, menu or battle). That is one to two seconds of play after the fade-in.

## Round 141 (mod 0.64.2 build 984260ca tried, apworld 0.33.2 build 4fb5be51; built: mod 0.64.2 build 38cdba47, apworld build 5f42cd3b)

**Tested (the user, 2026-12-03, a seed carried over from the laptop, party level 8 to 11):**
- Fast travel to the airship before its item (round 140): passed (the user). The desktop's log shows build 984260ca, so the pass came from another session.
- Airship landings: passed (from the log). The shadow list lines read `(133 -> 133, 0 null taken out)`, `(0 -> 19, ...)` and `(147 -> 133, 14 null taken out)`: the list stays near 133. `locks` took 21 to 36 ms, against 73 ms in round 139.
- Battle sprites: every boss seen so far looks right (the user, in progress).
- Logic: the airship cannot land on the islet ESE of Dragon's Maw (the user). Its rule (both Dragon's Maw bosses) stays.
- Stutter on the desktop, and the laptop's timings: passed (the user: nothing felt).
- **Behemoth starts now, but cannot be beaten:** with no Alluvion and Lux support, every hit did 1 damage (the user).
- **A plain win in Kolobos Ruins sent "Colosseum: Fledgling Battle 1"** (`check arena:0` at 07:42:41, then `battle: won (save's win count 14)` in map 3040). The user asked if it was the same formation.
- **Shops (a tester):** some shop names are swapped or confused. In Olderion most of the "Armor and Accessory Shop" is really the weapon shop, and no location there is named "Weapon Shop". The Slums' item, armor and weapon shops are gone once Zoldaad is freed.

**Causes (off-line):**
- Behemoth: round 134's boss rows set every story boss's `battleEventId` to -1, so no story scene runs in the fight. Behemoth's script (8080, `DT_BtlEventDataBundle` row C08_808_01) is what plays the Sworn Six's support hits (talk rows C08_808_*), whose breaks let the party hurt him. Those rows write no flag, story, item or map.
- Arena: group 9700 (Fledgling Battle 1: Wyvern, Magma Tortoise, Coeurl) shares no units with any Kolobos encounter, so it was not the formation. The game marked the battle won itself (`colosseumProgress.RankBattle`, Status 3). The save keeps the Arena battle under way in `colosseum` (`SaveData_Colosseum`: ID, BtlName, battleGroupId), and the most likely story is a Fledgling Battle 1 lost or left on the laptop at level 8 (it is a level 27 fight): the game then took the next win anywhere as its clear. Not seen in game.
- Shops: a town's NPC opens a shop by its `ShopEntry.ShopID`. An ID over 10000 is a counter of up to four lists (`DT_VariousShopsList`): Olderion's NPCs open 2008 (weapons), 10015 (armor 4018 and accessories 6011) and 10 (items). The 8000s "armor and accessory" lists (8002 to 8013, but the Colosseum's 8001 and Zoldaad's 8012 from before its clear) are opened by no NPC; 8003 repeats 4018 and 6011. The seed had 100 slots no one could buy: those lists, the Slums' (14, 2020, 4008: `m_VisiblFlagCondition` `{progress:0}<4250`), the Village of Kol's item shop (5) and the Mitra stall (6002).

**Built (mod build 38cdba47, apworld build 5f42cd3b):**
- Behemoth's group keeps its battle script (`battleEvent = 8080` in `G.STORY_BOSSES`; `BossTestWriteGroup`). His win row is still the mod's, and `G.BehemothPatch` keeps the support hits at 1 damage.
- An Arena clear counts only in the Colosseum (map 2016). A clear that shows up anywhere else, against the last pass, is set back to unlocked (`G.ArenaUnclear`), and the log names the save's battle under way.
- `tools/gen_from_dump.py` writes `data/game/shop_npcs.tsv` (each NPC's shop, counters opened into their lists, with its visible condition). A shop slot is a location only if an NPC opens its shop at the open start (`open_shops` in `tools/gen_apworld_data.py`); boss logic counts gear only from those shops too. Shopsanity has 434 slots (was 534). Immune Poison lost Kolobos's shop and Resist Wind the airship's for one item each, sold only in the dropped lists.

**Other log lines, not looked at yet:** on a reload of slot 2, Crystal Tower chests logged "save says open, chest says closed; not sent" and then "chest pop-up for chest:3280:1: no chest pop-up on screen" (as in round 140 at 3190).

## Round 142 (mod 0.64.2 build 38cdba47 tried, apworld 0.33.2 build 4fb5be51; built: mod 0.64.2 build f5099ab8, then f3581f94)

**Tested (the user, 2026-12-03, the round 141 seed):**
- Merchant ship offers name the Archipelago item: passed (the user). They asked for the name in its colour, as everywhere else.
- **Behemoth:** the fight now starts with its scripted lines, but Alluvion and Lux never attacked, so every hit still did 1 damage (the user).
- The log showed `shops: 381 slots written` on the old seed, whose 100 slots no NPC sells. The user asked for the list, to release them.
- The user asked for the Arena battle's Archipelago item in the Colosseum's battle detail, with an `ffrap_layout Potion`: the first-time reward line is a `WBP_Quest_Reward_Item_C` (`CommonTextBlock_194` in `WBP_IconEntryLayoutPanel_76`'s `Slot_33_Content`), as on the Quests screen.

**Causes (off-line):**
- Behemoth: battle script 8080 only plays talk row C08_808_01 at the start; the "after support" lines come from his AI (`BP_BtlUnitAI_422BehemothK`) as he takes damage. The support hits come from guest unit 1014 (Alluvion, an ally at level 55). The story's fight row C08_807_01 sets `GuestUnitSettings` to `{Type Set, UnitId 1014}`, and its win row C08_811_01 to `{Type Reset}` (`ETalkEventGuestUnitSettingType`: None 0, Set 1, Reset 2). The mod's fight row (C05_Library_EncountB) set no guest.
- Ship offers: the talk window's line (`WBP_TalkWindow_C`'s `m_pTextBlock`, a `CPP_GradualTextBlock`) is a rich text block whose decorator (`RTBD_TextStyle_C`) has no colour styles, and the game's own text uses only `<text style="italic|bold">`. Colour markup could not be checked off-line.

**Built (mod build f5099ab8; the apworld is unchanged):**
- Behemoth's fight row puts guest 1014 in the party and his win row takes it out (`guest` in `G.STORY_BOSSES`, `G.GUEST_SETTING`). A pot's win row is put back to no guest with the rest of its row.
- Ship offers: while the player talks to a ship (off the field, on the world map), the talk window's line is collapsed and a row of our TextBlocks goes after it in `VerticalBox_0`, with the item in its colour (`G.TalkLineColors`, in the fast tick). The font comes from the block's `DefaultTextStyleOverride` (size 22). The game's line comes back when the text changes.
- Colosseum: on the battle detail (`WBP_Coliseum_Detail_C`), the battle is found by the name it shows (`Name`, matched to the rank tables' `BattleName`), and the reward line showing the stand-in's name ("Potion"; no battle's own reward is one) shows that battle's scouted item, its icon hidden (`G.ArenaRewardColors`, in the fast tick). A switch to another battle puts the game's rows back first.
- `G.ColourTidy` now does the shared clean-up for the Quests screen, the talk window and the Colosseum.
- **Arena clears were all set back (the user, later the same day, mod build 38cdba47):** Brawler Battles 3 and 4 were won, but neither showed as won nor sent its check. The log: `arena: battles 7 marked won outside the Colosseum (map 5198); 1 set back to unlocked`. An Arena fight runs on its own map, 5198 (`00Eve_115`, named Colosseum), and the save marks the clear there. Round 141's rule counted only map 2016, so it undid every real clear. Now a clear on the stage stays too (`G.ARENA.stage`), and the check goes out back in the Colosseum (mod build f3581f94). The two battles are unlocked again in the save: win them again. The detail still showed a tick by FIRST-TIME REWARD: the game keeps that apart from the battle's status.
- `dist/unbuyable_shop_locations_4fb5be51.txt` lists the 100 locations round 141 took out (the user then started a new seed instead), for the user to release on the old seed: the Village of Kol Item Shop (6), the Slums' Item (11), Weapon (3) and Armor (2) Shops, the Town of Mitra's Lucky Bell stall (1), and the "Armor and Accessory Shop" slots of Grandport Harbor (9), Olderion (5), Amore (9), Zoldaad (7), Felicitas (6), the Airship (15), Mysidia (8), Sunioo (7) and Sian (11).

## Round 143 (built: mod 0.64.2 build 7c5c6f2e, apworld 0.33.2 build 48ab2539, then mod 44b36db2, apworld 9d557b7d; not played yet)

**Asked (the user, 2026-12-03):** no Siren at the start, but from her fight as the other espers come from theirs; and with `include_espers` on, each esper an item.

**Found (off-line, the talk tables' `AbilitySettings`):** an esper is an ability on both Finas (1003 and 1006). Siren 430980, Ifrit 430990, Shiva 431000, Ramuh 431010, Carbuncle 431020, Odin 431030, Titan 431040, Bahamut 431050, Leviathan 431060. Only Siren's row (C01_037_01) adds the summon command (6) to `commandSkillIdList`; Ramuh's row adds 6 as an ability again, so twice is as in the game. The win rows: Summon620_Ramuh_03 (flag 92), Summon680_Titan_04_01 (96), Summon630_Ifrit_04_01 (94), Summon640_Shiva_03_01 (95), Summon670_Odin_04 (97, the blade delivered, after the Odin's Shadow fight). Summons count in no logic (`capabilities.tsv`).

**Built:**
- With `include_bosses` on, the open start gives no Siren (`siren` in `G.SkipPrologue` and `G.NewStartFinish`). Siren's fight (flag 1243) is the mod's row, which adds no summon, so with the espers off the mod gives her once that flag is on (`G.SummonsTick`). With the bosses off there is no fight, and the start gives her as before.
- A Fina who has a summon but not the summon command gets the command (`G.SummonsTick`), as Ramuh can now come before Siren.
- With `include_espers` on, Siren, Ramuh, Titan, Ifrit, Shiva and Odin are items (`ESPER_ITEMS`, AP id 900,000,000 + the summon's ability; kind `esper`, useful). A received one goes on both Finas (`G.GrantEsper`), as the round 121 story skills write the save's `activeSkillIdList` mid-game. The five win rows add the summon command in place of their summon (`G.EsperRowsPatch`). The client sends `cfg esperitems` from the slot data's `esper_items`, so a seed from before keeps its espers on their fights.
- Not seen in game: whether a summon added mid-game shows before a reload, and whether the battle reads a command added to `commandSkillIdList` mid-game.

**Part two (the user: Carbuncle and Leviathan too):**
- Carbuncle and Leviathan are items with the espers on, so every esper but Bahamut is. Carbuncle's quest (counter 45: the Ruby Cave stele, three Ruby Fragments on Olderion's world map, the stele again) ends in `Summon660_Carbuncle_05`, which sets flag 91 and adds 431020. It is a location now, "Ruby Cave: Carbuncle" (`summon:91`, Olderion, region Side Quests). Ruby Cave (3111) is a plain door off the world map. Leviathan's summon is in Nichol's Duty's reward row `ChrEv_0050_006_01` (flag 93), a side quest location already. Both rows add the summon command in place of the summon.
- The esper items moved to their own base, 950,000,000: the first build had 900,000,000, the gil items' base (no ids met, but a gil amount over 430,000 would have).
- **Played (the user):** after the stele, no fragments on the world map. The mod does not touch counter 45 or these spots. In the game data they show one at a time: the stele's row `Summon660_Carbuncle_01` sets `{progress:45}` to 10, and each spot (world map uids 124, 77, 76) is visible only at 10, 20 or 30, each pick-up moving the counter on. progression.md said all three appear at once; it is corrected. The first spot is at (-2395, 3510), about 4,500 units from the cave door at (-470, -590).

**Played (the user, 2026-12-03, mod 44b36db2, apworld 9d557b7d, a new seed):**
- Carbuncle's quest worked: the three fragments in order, then `check summon:91`. Leviathan's (Nichol's Duty) finished too. Both showed the game's "You can now summon ..." text, which is the scene's own. The user has no Fina yet, so whether the summons were held back is still open. The log's `espers: 28 win rows add no summon` counts entries: 7 rows, 2 Finas each, and each row is in both the talk table and its composite.
- The Sanctissimus stele skip worked, and the session ran smooth.
- The user ticked off: shop names (every shop seen so far was right), Sanctissimus's steles, no "Learned from the story" line in the feed, and the late boss rules.
- Merchant ship 4 (Magicite Cryst) showed the Archipelago item in its colour and took the line out after the purchase. **Ship 2 (Ancient Cloak) showed the game's own offer**, though it gave the Archipelago item on purchase: no `ship talk: coloured` line came for it, so the talk window had the game's line. The table was written at load (`ships: 4 offers name the location's item`), and its rows are written again only every 60 ticks; the likely cause is the game loading `DT_GimEv_MerchantShip` again as the talk began.
- **A long item name ran out of the chest pop-up's frame** (another player's 98-character name). Our name rows are TextBlocks in a HorizontalBox, which do not wrap.
- Asked (the user): take the main quest tracker ("Chapter 8") off the top left of the screen. Idea 59.

## Round 144 (built: mod 0.64.2 build e7f00185, apworld unchanged at 9d557b7d; not played yet)

- **Ship offers:** the talk window's colouring also matches the game's own offer line (`G.SHIP_TEXT.own`, read before the first write) and shows ours in its place, coloured. The log says once if the table had its own lines back (`ships: N offers written again`).
- **Long names on the pop-up:** a name's line longer than 44 bytes (`G.POPUP_COLORS.WRAP`) is broken at spaces into rows of its own (`G.PopupWrap`), each with its part of the name in colour; a part with no name in it is a plain row. A word longer than the width is cut between UTF-8 characters. Rows of one name have no gap between them.
- The esper log line says what it counts: `espers: N summons taken out of their rows (both Finas, each table)`.
- **The quest tracker (found off-line):** the field HUD's `WBP_FieldQuestLayout` holds `WBP_PreferredQuest` (the tracker) and `WBP_QuestNotice`. The layout is shown with flag 32 on and flag 812 off (`EnableFlagIdData`). The tracker's view model has `QuestIdList`, and `CPP_QuestSubsystem` has `MainQuestId` and `PreferredQuestId`. Not built: it needs a probe first (idea 59).

**Played (the user, 2026-12-04, round 143's seed):**
- **Behemoth's fight passed** (round 142's guest fix): the user beat him on this seed.
- The quest tracker probe, with "Chapter 8" on screen: `CPP_QuestSubsystem` has `MainQuestId` 1008 and `PreferredQuestId` -1 (no side quest picked). `ffrap_layout Chapter 8` found only the save screen's `Text_ChapterName` (in `WBP_SaveData_Entry_C`), not the tracker.

## Round 145 (built: mod 0.64.2 build 4a08a314, apworld unchanged at 9d557b7d; not played yet)

- **No main quest tracker (idea 59).** Off-line, from the Blueprint's code: `WBP_PreferredQuest`'s `SetQuestIdList` sets its grid's children count to the list's length, then calls `SetQuestId` on each `WBP_PreferredQuest_Entry`. Each entry's `VM_QuestData` (`CPP_VM_QuestData`) holds `QuestId` and `QuestData`, whose `Category` is 1 for a main quest (`EQuestCategory`: None 0, Main 1, Sub 2, Mini 3).
- On an open world seed's save, the mod collapses each entry whose quest is a main quest (`G.QuestTrackerHide`), every 4 ticks and from a hook on `SetQuestIdList`, which runs after the Blueprint's body. An entry it collapsed is given back with its own visibility when it holds another quest (the tracker reuses its entries) or on another save. A side quest the player picks still shows. Setting `MainQuestId` was not used: the Quests screen and its warp read it too.

**Played (the user, 2026-12-04, mod 4a08a314, round 143's seed):**
- **No main quest tracker passed.** "Chapter 8" was gone from the top left and did not come back on any map change. A side quest picked on the Quests screen showed in the tracker and updated, and quest rewards were given.
- The log said `quest tracker: 1 entries shown again` dozens of times, mostly after chest pop-ups: as the tracker closed it emptied its entry (category None), the mod gave it back, and the hook hid it again when the main quest came back. It never showed, but it was noise and a chance of a flash.
- **The Steam achievement "Conscience Renewed" (clear all party member substories) unlocked on loading the save.** The user asks that a seed not give achievements a player has not earned. Off-line: the trophy names are 1-based (`ST_TrophyName_011` is `Achievement0010`; `Achievement0011` is "Kweh!", given by the `Tutorial_Chocobo` talk row). `Achievement0010` comes from `CPP_TalkEventSceneData`'s `TrophyCompleteCheckAsset` (`DefaultGame.ini`), `DA_TrophyCharaQuestComplete`: ten counters (1 to 8, 31 and 33) each at 50 or 60, checked as a talk scene ends. The mod writes none of them, and Twin Titleholders (counter 2, done at 50) was still open, so why the game gave it is not known yet.

## Round 146 (built: mod 0.64.2 build e76bd4e0, apworld unchanged at 9d557b7d; not played yet)

- **No "Conscience Renewed" on a seed's save.** Every value in `DA_TrophyCharaQuestComplete` is set to 30000 on a seed's save (`G.CharaTrophyHold`), checked every 4 ticks in case the game loads the asset again, and loaded by the mod if the game has not. The game's values come back on another save. The ten counters are logged once a save, to see why the game gave it.
- **The tracker** gives back an entry it hid only when the entry holds a side quest (or on another save), not when it is emptied.

**Played (the user, 2026-12-04, mod e7f00185 then 4a08a314, round 143's seed; "a really good playthrough"):** the log is `rounds139-146_2026-12-04.txt`. Round 146's build (e76bd4e0) was never installed, so its two checks (the trophy, the tracker log) stay open.
- Passed: long names on the pop-up, merchant ship offer colours, the Colosseum's first-time rewards, battle sprites, Adrastea's walk. Shopsanity showed no issues.
- **Ship offers (round 144) passed:** the Ancient Tome ship showed the game's own line, and the mod swapped in ours (`ship talk: coloured: Got an ancient tome! ...`), after `ships: 4 offers written again: the game had its own lines back`. The game does load its text table again.
- **Espers as items passed:** Leviathan (item 339), Carbuncle (item 425) and Siren (item 565) came as items (`ok (summon on both Finas)`), and Archwitch Fina's Summon command listed exactly those three. Winning Odin and Shiva gave no summon. Siren came from her item, not at the start.
- **The Arena:** `check arena:0` to `check arena:9` went out in the Colosseum, with the pop-up written (`chest pop-up for arena:5`), and no clear was seen elsewhere. Arena clears only in the Colosseum and the Arena's battles passed.
- **Ranks 3 and 4 were near unbeatable** on normal/normal at level 45, "with a great party with good gear and visions". The user lowered the scaling to get through.
- **Shopsanity and the Arena:** with `arena_ranks: 2`, the seed needed rank 3 cleared for an item in the Colosseum's shop (a slot opened by the Gladiator Proof). "It was ROUGH."

## Round 147 (built: mod 0.64.2 build 27b74411, apworld 0.33.2 build e9f9e585; not played yet)

- **Arena HP.** Off-line, against the game's 67 story bosses up to level 70 (HP grows 7.8% a level): moved to level 46, rank 3's units had 1.6 to 2.5 times a story boss's HP there, and rank 4's 4 to 9 times. The boss curve stops at `CURVE_TOP` (70), so a level 90 unit lost only what a level 70 one would. Their Attack and magic were 0.5 to 1.4 times a story boss's, so only HP changes: Arena units also take HP from `G.ARENA_CURVE` (that fit, no top) and keep the lower of the two. Ranks 3 and 4 come to 0.5 to 1.5 times; ranks 1 and 2 are not raised.
- **Colosseum shops.** A Colosseum slot whose Proof is past `arena_ranks` holds only filler (excluded). Of its 41 slots, 18 need rank 1, 11 rank 2, and 12 rank 3 (keyed by 9715). No new option.

## Round 148 (built: mod 0.64.2 build 48dd59cc, apworld unchanged (e9f9e585); not played yet)

The user asked for two things with the espers as items: no "You can now summon" window when an esper's scene would teach its summon, and the summons held shown on the Archipelago page, as no key item shows them.

- **The summon window.** It is not in the talk rows. The scene's sequence director calls `CPP_TalkEventSequenceDirector:OpenDialog` with the tag `UI.Dialog.Box.Event.Summon_<name>` (`DT_DialogBox_Event`, nine rows, Siren to Bahamut), and a later event calls `DialogWait` (Ramuh's `SEQ_Summon620_Ramuh_03`, read with `DUMP_BYTECODE=1`). The mod's `WBP_DialogBox_C:SetDialogTag` hook now gets the tag: a summon tag (not Bahamut's) on a seed with the espers as items makes the dialog see-through, and the next fast tick calls `CPP_BFL_Dialog:CloseDialog(true)` and makes it opaque again. `ffrap_summonpopup off` turns it off.
- **The page.** The Seed tab's `Summons:` line lists the summons on either Fina (`G.HeldSummons`), with the espers as items only.

## Round 149 (built: mod 0.64.2 build 984879e6, apworld unchanged (e9f9e585); not played yet)

Idea 61, from a player's `UE4SS.log` and minidump (v0.33.1, UE4SS v4.0.0 Git SHA 30afe5ff), read on the laptop with `tools/crashstack.py` and v4's PDB. The new start found no player pawn at the arrival and two ticks later (`newstart: not on the arrival's map, left there: map 1000, no player pawn`). `save.releaseMove` then called `G.InputState`, which read the pawn's class through `pc:K2_GetPawn():GetClass()`. With no pawn, `K2_GetPawn` hands back a null object, and `GetClass` read address 0x10: an access violation, which `pcall` does not catch. `G.Snapshot` had the same chain.

- `G.InputState` and `G.Snapshot` ask `Alive` of the pawn before using it ("no pawn", `live.pawn none`).
- Why there was no pawn is not known. A guess: v4's object search gives `FindAllOf("PlayerController")` a class default object first, which has no pawn, and `Alive` does not exclude default objects. `PlayerController()` now skips default objects and archetypes (flags 0x30, or a name starting `Default__`) and prefers the controller whose pawn is alive, with the first live one as the fallback (the title screen has no pawn).
- The new start's no-pawn line names the controller used and how many `FindAllOf` gave (`G.PlayerControllerName`), so the next v4 log shows whether the guess was right.
- The desktop has v3 (its own build, Git SHA 1ceefac8) and v4 stored with `tools/ue4ss_switch.py`, v3 live.
- **After the hotfix was packaged, the player reported the same crash on the archive's v3 builds** (1212-gd4aebbf0 and 1221-gaea3ed6e). The crash is not only v4's. The desktop's 1ceefac8 is in no public zip. The user asked for the player's yaml. The README no longer says v4 caused it.
- **The v0.33.2 hotfix:** `release/0.33` from 434e906 (the 0.33.1 tag), the fix cherry-picked (a078db4; one test stub line conflicted), world 0.33.2 and mod 0.64.2 (bbd3cc6). Tests passed; packaged with mod build e8cdee32, apworld build 269df588 (the same files as v0.33.1's). `main` moved to world 0.33.3, mod 0.64.3. Not pushed or tagged yet.

## Round 150 (the laptop, 2026-12-06: mod 0.64.3 build 8e8efb59, apworld e9f9e585; built: mod build 5080c185, hotfix mod build d45066a1)

Three Archipelago new starts on the user's own seed: two on the archive's v3 build 1212-gd4aebbf0 (the build the player crashed on; one with battery saver), then one on UE4SS v4.0.0.

- **No crash in any of them.** Round 149's pawn checks held.
- **No player pawn in two of three.** At 05:47 (v3) and 05:53 (v4) the start found no pawn at the arrival, nor 3.6 s and 1.2 s later, and left the player south of the Earth Shrine. On v4 the user saw no move to Grandshelt. At 05:52 (v3) the pawn was there at once and the start moved the player to the arrival.
- **The controller was the real one** (`Wld_PL:PersistentLevel.CPP_MuchaPlayerController_...`, 1 found), so round 149's default-object guess was wrong.
- **The pawn came late, not never.** In both slow starts a nearby shiny was read a few seconds later, and items came late too (Grandshelt Unlock 6 s and 20 s after the start, against 0 s in the good one).
- **So the cause is timing.** On a slow load the pawn comes after the start's one look. On v0.33.1 that path read the missing pawn and crashed: the player's crash on every UE4SS build. The desktop's fast loads never showed it.
- **The chest on map 3001 sent its check on v4.**
- **v4 elsewhere:** `quest tracker: failed: game.lua:2572: attempt to compare UObject with number`. The tracker entry's category came back as an object on v4.

**Built:**
- The new start looks again each tick while there is no pawn, up to the hold's time limit (`holdTicks`, 10 s), and logs how many ticks the pawn took (f50493c).
- The quest tracker counts a category that is not a number as none (81a5e2b).
- The v0.33.2 hotfix carries the first: cherry-picked onto `release/0.33` (03385b2), tests passed, packaged again with mod build d45066a1, apworld build 269df588. Not pushed or tagged yet.

**Round 150, second laptop run (2026-12-06, mod 0.64.3 build 5080c185 with the hotfix's apworld 0.33.2 build 269df588; the laptop charged, battery saver on).** Three Archipelago new starts, the last on the archive's v3 (1212-gd4aebbf0), the first two on v4 by the order of the switch.
- All three found the pawn at once (`arrived: ... pawn BP_MapUnit_Player_Field_C at 17214, 20957`), moved the player to Grandshelt, and gave move input back at the arrival. So the new wait never ran: the load was fast this time.
- A shiny on map 1000 sent its check (Soul Sabre). The quest tracker hid the main quest with no `failed:` line, on v4 too.
- The installed mod was `main`'s (0.64.3, 5080c185), not the hotfix's (0.64.2, d45066a1): the hotfix's own mod is still to test, and so is the wait on a slow load.

**Round 150, the hotfix on the laptop (2026-12-06, mod 0.64.2 build d45066a1, apworld 0.33.2 build 269df588; the game held to one CPU core).** Two Archipelago new starts: the first on v4 by the order of the switch, the second on the archive's v3 (1212-gd4aebbf0).
- **Both found no pawn at the arrival, waited, and passed.** Each logged `no player pawn yet`, then `the player pawn came 3 ticks after the first look` (1.5 s), moved the player to Grandshelt, and gave move input back at the arrival. The old start gave up at its first look, so both would have left the player south of the Earth Shrine, and on 0.33.1 crashed.
- Shinies sent their checks (Magicite Shard on v4; Tent and Smoke Bomb on v3). No `failed:` line.
- **The hotfix check and the slow-load check passed.** The user felt the wait was short: it lasts only until the pawn comes.

## Round 151 (off-line, 2026-12-07; built: mod 0.64.4 build 02fc5f42, apworld 0.33.4 build e2cb5f17)

v0.33.3 was released on 2026-12-06 (from eefa8a6). The user, planning the rest of v0.34.0:
- **Titan with the Gaia Hammer passed** on a 0.33.2 seed (the user).
- **Hints bought with gil are dropped** (idea 25, item 5): gil already has uses, and shopsanity needs a lot of it.
- **The jump rope minigame** (idea 62) moves to v0.35.0. Gilgamesh, the character-quest bosses and Bahamut stay in v0.34.0.
- **Hosts for the bosses with no map actor:** Leviathan as a sprite in Lake Dorr's lake near the shore, Evan on the top of the Mobliz Shipyard, Lazarov on the Zoldaad Castle balcony behind the Throne Room Key ([bosses.md](bosses.md), section 4b).

**Built (world 0.33.4, mod 0.64.4: the first change after the release):**
- `include_shops` is `shopsanity`, in a new **Sanities** option group (the template too). The slot data key and the client's `cfg shops` line follow it. The docstring says about 430 slots, and the template's text matches the option's again.
- `final_boss_fragments` defaults to 34 (was 14). A default seed has 48 bosses, so it is not lowered; the test checks both.

**Sephiroth's rule: a proposal, from six strategy guides** (geekyinc, allthings.how, ffresonance.wiki, powerupgaming, showgamer, games.gg). What they agree on: level 45, 250,000 HP, and three phases.
- Phase 1 counters physical attacks and takes 60% less magic damage, with no weakness.
- Phase 2 (from 80%) acts three times a turn and rotates four infusions. Each infusion is weak to one element: Fire to Water, Ice to Fire, Lightning to Earth, Wind to Ice. Non-elemental hits are countered with that infusion's -ga spell. Heartless Angel puts the party at 1 HP, and Octaslash is eight hits on one target.
- Phase 3 (from 50,000 HP) is weak to Light and absorbs Dark. Divine Proclamation counts down from 9 and wipes the party at 0.
- The guides suggest level 50 to 60. Two of them (showgamer, games.gg) call Lid's Mechamog Scan the key, as it gives him a weakness in every phase. The others do not mention it.

Mechamog Scan is skill 404120. The game gives it in `C02_MechaboLvUp_10`, the reward row of the third Mechabo quest (`quest:27`, which needs Dirnado, Lanzelt, Olderion, Zoldaad, Mysidia, Gronoa and the Airship). Its text: Mechamog Scan "applies a random weakness to one of your enemies".

Proposed rule (tier D stays: five party members, six continents, the Airship):
- `light`, for phase 3, as now;
- `aoe_heal` and `revive`, both (tier D's baseline asks for either);
- and either Mechamog Scan (Lid in the party and the third Mechabo quest reachable), or magic of some element and three of the four phase 2 weaknesses (`water`, `fire`, `earth`, `ice`).

Waiting on the user before it is built.

## Round 152 (off-line, 2026-12-07; built: mod 0.64.4 build 7cffe4b2, apworld 0.33.4 build 19200e04)

The user: build Sephiroth's rule as proposed in round 151, add Ignis 9023 (the Weapons Factory needs a boss), and leave the second Aether (9045) out.

**Built:**
- **Sephiroth's rule:** Light, a group heal and a revive, and either Mechamog Scan or magic of some element with three of Water, Fire, Earth and Ice. `mechamog_scan` is a capability of its own in `boss_logic.py`: Lid in the party and every place of the third Mechabo quest (`quest:27`'s steps: six continents and the Airship), whether or not side quests are locations. Tests: the scan needs Lid and Zoldaad; the rule fails on Light alone, with no revive, with two weaknesses, and with no magic.
- **Ignis 9023, "Weapons Factory: Ignis"** (tier B, level 27, flag 1261), on zone uid 28 (`C04_421_01`), kind `list`, with sprite 413 ([bosses.md](bosses.md), section 4b). Unit 2010 absorbs Fire and is weak to Water; the rule is Water or a group heal. His group has no lose event. The story's fight row adds no guest and sets flag 40, which the shared row leaves off; his script (4190) only plays lines.
- 69 bosses now (30 story), so `final_boss_fragments` goes up to 69 and a default seed has 49 fragments.
- `gen_apworld_data.py` rewrote `gifts.lua` with LF line endings only; no change.

## Round 153 (off-line, 2026-12-07; built: mod 0.64.4 build 1ae75cbc, apworld 0.33.4 build e1c65197)

The user: start the rest of the boss work (Evan, Lazarov, Gilgamesh, the character-quest bosses, Leviathan and Bahamut), with the probes in the same test plan.

**Built:**
- **Bahamut** (9914, tier D, level 50, no weakness; rule: a group heal and a revive) is an esper location with `include_espers`, "Airship: Bahamut", and his summon (431050) an item. His first step was not "run by nothing": the airship cabin's own `startupEventList` (`DT_MapData_00Com_Prod`, map 20001) runs `Summon700_Bahamut_01` once flags 91 to 97 are on (Carbuncle's quest, Ramuh, Leviathan, Ifrit, Shiva, Titan, Odin), at story 7000 or more, with counter 46 at 0. His NPC then needs counter 4 not at 30 (Typhon's step of Beyond the Blue). His win row `Summon700_Bahamut_04` sets flag 98 and adds his summon, which `G.ESPER.rows` now turns into the summon command. Logic: the five esper fights' rules (`after_boss`), each esper's continent, Olderion (Carbuncle, Nichol's Duty), the Gaia Hammer and the Airship. The "You can now summon" window closes for him too.
- **`include_quest_bosses`** (off by default, under Locations): Gilgamesh's three fights (9139 in Siren's Tower, 9140 on the deck, 9141 on the world map) and six character-quest bosses: Adamandelion 9901, Typhon 9902, Sahagin 9906, the Phantom Train 9095, Blood Dragon 9119, Ashasaur 9134. Each is kind `quest` in `data/bosses.tsv` and a location with a fragment. `QUEST_BOSSES` in the generator gives each one's counter and win value; its steps are the quest's steps below that value plus the fight's own place, and its party need is the quest's (Typhon: 4). The mod checks them by counter (`progress`, `value`, option `questbosses`), Blood Dragon by his win flag 321, as two other rows also move Medicinal Mission to 40. Gilgamesh's Genji Gloves and Genji Armor go into the pool, and his win rows give the stand-in (`G.GilgameshRewardsPatch`). Rules from the dump's weaknesses: Adamandelion and Typhon Ice, Sahagin Lightning, the Phantom Train Ice or Light, Blood Dragon Fire, Ashasaur Fire or Light; Gilgamesh has none.
- **Lazarov** (9029, tier B, level 30, weak to Earth, flag 1263) in Zoldaad Castle, behind the Throne Room Key (`data/gates.tsv`). His host is zone uid 7 of the castle's event level (`C04_430_01`, story 4200, at 28683, 1995, 423), with fight row `C05_Library_EncountA` and win row `Gim_EV_Majipot_Delete_03`, as Guardian has. Where the balcony is, the test round says.
- **Leviathan** (9021, tier B, level 23, weak to Lightning, flag 1262) in Lake Dorr (2080, the map the world map leads to at story 8000). Lake Dorr has no zone; his host is the interact point uid 1 (at -43266, 1037), whose first row, a line of Rain's (`FEV_Town_05Old_20_Rain`), becomes his fight. Its second row, a quest step (counter 3 at 40), stays.
- **`ffrap_bossat`:** a boss entry's `host` names its zone; standing at a spot and running the command moves that zone and the boss's sprite there until the game restarts, and logs the spot for `move`. `G.MoveZone` now scales the zone only when `move.size` is given.
- **`ffrap_hosts`:** the current map's zones, doors, NPCs and lifts with their spots and event rows, and the player's spot, to `hosts_<map>.txt`. For Evan: the shipyard's top (3062, level 04Dir_44) is not in the dump.
- Evan waits for that probe. 81 bosses now (32 story, 6 espers, 9 quest bosses); `final_boss_fragments` goes up to 81, and a seed with only `include_bosses` has 51 fragments (49 before).

## Round 154 (the user, 2026-12-07: round 153's checks on mod 0.64.4 build 1ae75cbc, apworld e1c65197; built: mod 0.64.4 build e66d34aa, apworld 0.33.4 build e4dda53d)

**Results:**
- Builds, Sephiroth's rule, UE4SS v4 elsewhere, the summons on the Archipelago page and the reward pop-up's font: passed.
- Quest tracker log: passed. The log has one "hid the main quest" line per load and no "shown again" lines.
- Bahamut: the quick test (`ffrap_flag 91` to `97`, then the airship) started his fight, and the win sent the check and the fragment. The "You can now summon Bahamut" window still came.
- The summon window (Ramuh, Ifrit, Bahamut): still there. The log said `CloseDialog(true)` ran and "a dialog still open: false" each time.
- The Chamber of Arms: the checks and fragments went out. No weapon came, but a Potion did, and two windows came after the fight: "The {Item1} has regained its strength, transforming it into {Item2}!" with the Potion's name, and "If the ancient armament was equipped before the transformation, it has now been unequipped." The user: blank the Potion, use one window for the reward, and remove the other.
- Lazarov: not on the balcony. The log shows the balcony is its own map, 5100 (`map 3160 -> 5100`), and `ffrap_bossat` there found no boss. `hosts_3160.txt` shows zone uid 7 on the castle's ground floor (Z 423).
- Evan: the user corrected round 153. Evan is the fight on the Zoldaad balcony, and Lazarov's comes right after him in the story. The Mobliz Shipyard has no Evan fight.
- Leviathan: his sprite showed and the fight started, but on a black background. After the win the screen stayed black with no way on.
- Ignis: the fight worked, but it is his first one, with a flame barrier, which ends by script after two rounds. The user wants his second fight, which can be won.
- Adrastea: walking over his old spot on the top floor of the Mobliz Shipyard started the fight away from his sprite on the ground floor.
- Victoria Revivified: after a long stay in Mysidia, a trip to Victoria's Shrine and the black lizards' island left Mysidia greyed out for fast travel.
- The achievement: the user cannot test it, as their Steam account already has it. Taken off the list.

**Findings:**
- **The summon window is the scene's own dialog.** It is a `WBP_DialogBox_C` in a `WBP_DialogLayout_C` in `WBP_TalkEventLayout_C` (the layout log). `CPP_BFL_Dialog` closes only the dialog manager's dialogs, so `CloseDialog` closed nothing. The layout is a `CPP_EU_WBP_Activatable` (`OnRequestClose` plays `A_Close`, as on the Archipelago page's screen in round 83). The box's `InputDecide` (from `CPP_BI_WidgetBasicInput`, `EWidgetInputEventType`: Triggered 0, Pressed 1, Released 2) calls the native class's own first.
- **The Chamber of Arms' windows** are `DT_DialogBox_Event` rows `12Arms_1stAwake` (`{Item1}`, `{Item2}` from the win row's `ObtainItemList`) and `12Arms_Announce`. Neither has "obtained" in it, so the boss check's pop-up found no item pop-up (`chest pop-up for boss:9932: no chest pop-up on screen`).
- **The balcony is map 5100** (`00Eve_83`, "Zoldaad Castle", reached by the castle's door uid 5 at 31081, 16810, 3574). Its map data's `startupEventList` runs `C04_435_01`, Evan's fight (group 9028, with `OverwriteBattleParty` [1004], Lid alone), at story 4220. Its level, `Event_00Eve_83_PL`, streams its own stage (30, `Btl_06Zol_65`).
- **Leviathan's black fight:** Lake Dorr (2080) uses battle stage 15 (`Btl_05Old_62`), whose `isLoadLevelInstance` is false: the map's own level must stream it. `Town_05Old_20_PL` streams none of it; only `05Old_23`'s level (map 2081) does. Stage 39, which is true, is loaded by the game on demand.
- **Ignis's second fight** is group 9025 (row `C04_422_04`, battle script 4230, unit 413: halves Fire, weak to Water). The row adds no guest, party or gear. 9024 is the scripted fight between them.
- **The greyed-out Mysidia:** `ffrap_lock off` was on, but the fast travel rule still took every place on a continent whose flag is off off the map. The log said `maps 2130 not walked in or on locked continents, marked never seen` as the player left Mysidia, and `2110` every second in the castle (28 lines).
- **Log spam:** `trophy: 10 values held back again` came 172 times in an hour.

**Built:**
- **The summon window:** made see-through as before, then from the fast tick, after 0.4 s for its open animation, the box's `InputDecide` with Pressed, then Triggered, then Released (one a tick), and then the layout's `OnRequestClose`, until the layout is closing or gone. Each step is logged before it runs. The box is shown again once it is closing, or after 3 s, so the player can still answer it. A box used again for another tag is shown again at once.
- **The Chamber of Arms:** the first awakening's window now shows the check's item, written from both dialog hooks (`state.armsPopup`; a new dialog gets its tag before its message). The note after it is closed the same way as the summon window, but only right after a window the mod wrote. The stand-in's count is 0, so no Potion goes into the bag. `ffrap_summonpopup off` brings both windows back.
- **Evan and Lazarov** (kind `startup`): the balcony's `startupEventList` starts Evan's fight on arrival (`C05_Library_EncountA`), and Lazarov's once Evan is won (`C05_Library_EncountB`). Evan's win row is Lazarov's fight row, so the two fights run back to back as in the story, and that row also sets Evan's flag (1264). Both are in the castle's list too, so their rows are in place before the balcony loads. The whole party fights Evan. Lazarov's fight row was Behemoth's, whose guest (Alluvion) stayed set after the Crystal Tower: a fight row's guest is now set only for its own boss. Round 153's castle zone (uid 7) is the game's again. Logic: Evan behind the Throne Room Key, rule `heal`; Lazarov after Evan (`after_boss`), rule `heal`.
- **Leviathan:** a boss's `stage` (15) loads on demand while on its map, and is put back on any other map (`G.BossStages`).
- **Ignis:** group 9025 in place of 9023, everywhere. Its location and fragment IDs change.
- **Adrastea:** only the ground floor's zone 47 starts the fight.
- **Fast travel:** the rule takes places off the map on a locked continent only when the locks are on. Each cleared map is logged once a session.
- **The trophy line:** logged the first time and then once every 100 times, with the count.
- 82 bosses now (33 story); a seed with only `include_bosses` has 52 fragments.

## Round 155 (the user's round 154 test results on mod 0.64.4 build e66d34aa, apworld 0.33.4 build e4dda53d; built: mod 0.64.4 build 47458dfe, apworld 0.33.4 build 01412b3c)

**Results from round 154:**
- Passed: builds (`e66d34aa` / `e4dda53d`), no "You can now summon" window on esper wins, Leviathan in Lake Dorr (lake stage loaded on demand), Ignis's second fight (`9025`), Adrastea (top floor zone left alone), fast travel with `ffrap_lock off`, `shopsanity` and `final_boss_fragments` options, Colosseum shops past `arena_ranks`.
- **Chamber of Arms windows:** the Potion was blanked, but both vanilla popups still showed. Why: bytecode of `SEQ_12Arms_02Blade_1stAwake_Victory` shows both `UI.Dialog.Box.Event.12Arms_1stAwake` and `UI.Dialog.Box.Event.12Arms_Announce` open inside the victory sequence before the talk row finishes and sets `OnFlagList` (flags 901-912), so `scanBosses()` found no completed flag yet.
- **Evan and Lazarov on the balcony:** walking out onto the balcony (map 5100) did nothing. Why: `WriteStartupEvent` relied on `MapDataTables()` (`FindAllOf("DataTable")`) instead of `CDT_MapData_Prod`'s `TableFamily`, and Lazarov wrote `slot = 2` on a 1-element `startupEventList`.
- **User direction:** axe the 9 quest bosses (`include_quest_bosses`). Make all story bosses, cave masters, optional bosses, and espers always included in the multiworld (no `include_espers` or `include_quest_bosses` options), keep per-set priority toggles (`priority_bosses`, `priority_story_bosses`, and new `priority_espers`), and add `shuffle_summons` (`DefaultOnToggle`) to choose between summons as multiworld items vs. vanilla rewards from beating espers or finishing quests.

**Built (round 155):**
- **Always-on bosses and espers, priority toggles, `shuffle_summons`, and quest bosses removed:**
  - Removed the 9 quest bosses from `data/bosses.tsv`, `tools/gen_apworld_data.py`, `boss_logic.py`, `game.lua`, and `main.lua` (73 boss rows left: 15 cave, 4 optional, 33 story, 6 esper, 4 arena, 11 arms).
  - Removed `include_espers` and `include_quest_bosses` options. All 6 espers (and the Gaia Hammer in the pool) are now always included alongside story bosses, cave masters, and optional bosses; `final_boss_fragments` caps at 73.
  - Added `priority_espers` (`DefaultOnToggle`, under Locations) beside `priority_bosses` and `priority_story_bosses`, and `shuffle_summons` (`DefaultOnToggle`, under Items) controlling whether the 9 summons are multiworld items (with Carbuncle's quest as a location) or vanilla.
  - Client `write_config` sends `cfg espers 1` for new seeds and maps `shuffle_summons` to `cfg esperitems` (with fallback for legacy seeds). The welcome window reports `summons` under `Shuffled:` or `In their usual places:`.
- **Chamber of Arms popups (`12Arms_1stAwake`, `12Arms_Announce`):** `G.ArmsPopupKey` now matches `{Item1}` in `Text_Message` to the pedestal's boss key so `state.armsPopup` writes the scouted item inside the victory sequence before the flag turns on (and keeps `scanBosses` from queueing a duplicate popup afterward). `G.ArmsPopupTag` and `G.SummonPopupHide` clear `A.dialog` when moving on to the note or another tag.
- **Evan and Lazarov on the balcony (map 5100):** `G.WriteStartupEvent` now patches `CDT_MapData_Prod`'s `TableFamily` plus any live `MAP_DATA` tables and reads back the written `Condition` and `EventId`. Both bosses share `slot = 1` without growing `startupEventList`: Evan writes `slot = 1` until flag `1264` is set, and Lazarov takes over `slot = 1` once flag `1264` is on.

## Round 156 (the user's round 155 balcony probe on mod 0.64.4 build 47458dfe, apworld 0.33.4 build 01412b3c; built: mod 0.64.4 build 645e5fee, apworld 0.33.4 build 05c3d94f)

**Results from round 155:**
- The startup event log on map 5100 read back `!{flag:1264}&!{flag:1441} / C05_Library_EncountA`, and walking onto the balcony cleared flag 1441 twice, meaning `C05_Library_EncountA` ran on startup and set flag 1441 without launching battle 9028 (`SEQ_CommonEncount` does not start a battle during map startup).
- Testing group `9028` via `ffrap_bossfight 9028` showed Evan is immune to damage outside his scripted Lid duel, so the user chose to drop Evan and keep Lazarov (`9029`) standalone on the balcony using his battle sprite (`415`).
- `functions.txt` (from `ffrap_functions CPP_BFL_TalkEvent CPP_TalkEventManager CPP_MapManager CPP_MapGimmick_EventTrigger CPP_BFL_Encount`) returned `CPP_BFL_TalkEvent.PlayEvent(InEventId: NameProperty, InEventType: EnumProperty)` and `CPP_BFL_TalkEvent.IsPlayingEvent(ReturnValue: BoolProperty)`. `hosts_5100.txt` gave balcony coordinates around `(1384, 0, 102)` with only the exit door at `(-1600, 0, 0)`, and `ffrap_bosspawn battle 415 idle` spawned Lazarov cleanly.

**Built (round 156):**
- Removed Evan (`9028`, flag `1264`) from `data/bosses.tsv`, `data/gates.tsv`, `tools/gen_apworld_data.py`, `apworld/ff_resonance/boss_logic.py`, `apworld/Final Fantasy Resonance.yaml`, and `FFRArchipelago/Scripts/game.lua` (72 bosses total: 32 story; `final_boss_fragments` caps at 72).
- Replaced `kind = "startup"` (`G.WriteStartupEvent` / `G.MAP_TABLES` / `G.BALCONY_BOSSES`) with `kind = "spot"` for Lazarov (`9029`, flag `1263`) directly on map `5100` in `G.STORY_BOSSES`: spawns battle sprite `415` at `(1384, 0, 102)` via `BP_MapGimmick_DotObject`, and when the player walks within `250` units after the field is ready and while no event or boss win is active, calls `CPP_BFL_TalkEvent:PlayEvent(FName("SubEv_C02_SymbolEnemy_Encount"), 0)`. Stepping outside `350` units re-arms the spot.
- Updated `BOSS_RULES[9029]` to `earth` or `heal`, behind the Throne Room Key (`20021`), with no `after_boss` dependency.

## Round 157 (the user's round 156 balcony test on mod 0.64.4 build 645e5fee, apworld 0.33.4 build 05c3d94f; built: mod 0.64.4 build 0b44554f, apworld unchanged)

**Results from round 156:**
- Lazarov passed: his sprite stood on the balcony, walking up to him started 9029 (`spot started SubEv_C02_SymbolEnemy_Encount`), and the win sent `check boss:9029` and `check fragment:9029` and removed the sprite.
- He did not feel solid. The spot was checked on the 1 s tick, so the player could walk into or through him and wait up to a second for the fight. The other bosses start on the game's own zone overlap.
- His sprite came about 4.7 s after the map changed (15:55:08.27 to 15:55:12.93): the field's own load, then 2 s of the 1 s tick before `ready`. Leviathan's waited the same way (Lake Dorr's entrance is 4,200 units from his spot, inside `near`).
- A second Lazarov, the white-coated sprite, stood on the balcony wall behind his battle. Wave Lopros's has done the same since round 134, near the screen's edge. The log shows the field was away through the battle (the fought flag was not cleared until after the win), so `G.ShowBossSprites(false)` ran each second. `SetActorHiddenInGame` does not hide the sprite gimmick.

**Built (round 157):**
- `G.BossSpritesFast` runs on main.lua's fast tick (0.1 s). It spawns the sprites and checks Lazarov's spot (`G.BossSpotTick`), once the field has been up 5 fast ticks (0.5 s) and the boss sync has written this map's rows (`BOSS_SPRITE.synced`: the shared fight row names the map's boss). The sync keeps each boss's spot in `BOSS_SPRITE.spots`.
- The moment the field goes away (battle, scene, menu, load), the sprites are destroyed, not hidden, and they spawn again once the field is back 0.5 s. The log says `story boss: N sprites taken down while the field is away`. `G.ShowBossSprites` is gone.
- A sprite line that holds (a texture that will not load) is logged once, not every 0.1 s.

**Round 157 tried (the user):** the builds were right (mod `0b44554f`, apworld `05c3d94f`). The user chose to ship this build as the v0.33.4 tester pre-release, packaged from 84cf501. Round 156's checklist asked whether Lazarov's win showed an item pop-up; a story boss win shows none by design (a known issue since v0.33.3), so the `no chest pop-up on screen` line is expected and the question is dropped.

## Round 158 (v0.33.4: mod 0.64.4 build 0b44554f, apworld 0.33.4 build 05c3d94f; feedback still coming)

**Results so far:**
- Leviathan's fight was black again, with no way to finish it (the user, 2026-12-08, UE4SS v4.0.0). The save loaded straight into Lake Dorr (10:40:05). The mod wrote stage 15's row to load on demand at 10:40:07.3 (`stage 15 loaded on demand (2 rows written)`), after the map was built, and the field went away at 10:40:10 for the fight. Another tester finished his fight.
- Loading that save, walking out to the world map and back in, then fighting: the lake background showed. So the game reads `isLoadLevelInstance` as the map loads, not as the battle starts. Round 155 passed because the user walked in from the world map.
- To fix (not built yet): write the boss stage rows before a map loads, from the map the save or the transition names (the mod knows the save's map at `save loaded, map 2080`, before the level is up), not only once the field HUD is up.
- Testers and the user find v0.33.4's scaling too easy. Nothing in scaling changed since v0.33.0: `SEED_SCALES`, `SEED_RAMP` and the setting defaults are as in round 101 (Normal), and the only curve change since, round 147's `ARENA_CURVE`, is for Arena units. What did change in v0.33.4 is `shuffle_summons`, on by default: the nine summons are items that can come at any level, where v0.33.3's default (`include_espers` off) gave them from esper fights at levels 20 to 45. Still to find out: which strength the testers play on, whether field fights, bosses or both feel easy, and whether they had summons early.

**Built (round 158, mod 0.64.5 build 7f1a9d65, apworld 0.33.5 build 05c3d94f, only the version changed):**
- Scaling, from the user (low-level runs at EXP x1): under level 20 too weak, past 40 too spongy, mostly on HP. Normal's enemies are at 95% to 100% of the party's level with 85% to 100% HP, and Expert is a step harder. Casual and Normal's bosses are unchanged. Past party level 30, HP tapers: enemies lose 4.5% a counted level (down to 20%), bosses 1% (down to 50%). On Normal the time to kill an enemy from party level 30 to 70 grows 2.5 times, where it grew 7 times ([open_world.md](open_world.md), round 158). The Custom sliders' defaults follow (enemy level and HP 100).
- Leviathan's stage on a save loaded in Lake Dorr is not fixed yet.

**Built (round 158 part two, mod 0.64.5 build 44ea9ff5, apworld 0.33.5 build bd759a82, a new location):**
- Leviathan's stage. The stage rows of every story boss now load on demand whenever a seed's save is loaded or expected (`save.seedExpected()`), whatever the map, and go back to the game's own otherwise (`G.SyncBossStages`, every locks tick). A LoadMap pre-hook writes them before each map load too, so a save loaded straight into Lake Dorr finds the row on. The sync only reports the stage now (`stage 15 loads on demand`).
- Archwitch Fina (9037, level 38, tier B) on the Battlefield in Fina's Psyche (10042), from the user. She is a spot fight like Lazarov: battle sprite 416 at the user's mark (16981, 1662, 302), started by walking within 250 units. Her win turns flag 1264 on. Location "Fina's Psyche: Archwitch Fina", with a Crystal Fragment; logic needs water, light or a party heal, behind Tellus (9038) like the rest of the Psyche. 33 story bosses.
- Random battles in Fina's Psyche. The data says the Battlefield maps (10042, 10044) already have them from story 5000 (map row on, condition `{progress:0}>=5000`, steps 600 to 1000, and a pile of the Psyche's table, groups 5018 to 5023). The forest and camp maps (3210 to 3212) have none: their map rows are off and their levels hold no encounter pile. A test command, `ffrap_encounters`, logs the current map's rows and piles; `ffrap_encounters add` turns the current map's row on (with the Battlefield's steps where it has none) and spawns a pile of the Psyche's table at the player, each step logged before it runs. Off by default.
- [scaling.md](scaling.md): the live scaling numbers, step by step, with tables per strength.

## Round 159 (v0.33.5: mod 0.64.5 build 44ea9ff5, apworld 0.33.5 build bd759a82; a Discord tester, 2026-12-09)

**Results:**
- Leviathan on a loaded save passed (Lostii). They saved in the boss arena and before Lake Dorr, quit to the title, loaded and went straight to him, several times. Each time the battle showed the lake and they could finish it.
- Scaling, Grandshelt's ruins at party level 3 (Lostii, with videos). On Normal, field enemies took one or two hits: better than v0.33.4, but non-weak attacks hit so hard that weaknesses did not matter, and the first boss did nothing. On Expert it felt "just how it should feel for Normal". They switched from the game's own Expert to Normal at 80% of a vanilla run because bosses got spongy, and think round 158's late HP taper fixes that. Players who find it too hard can take Casual. They asked whether two strengths would be enough (idea 64).

**Built (round 159, mod 0.64.6 build 24996ecd, apworld 0.33.6 build bd759a82, only the version changed; sent to Lostii as a zip, not a release):**
- Each strength moved up one: Casual is round 158's Normal, Normal is round 158's Expert, and Expert is a new step over it ([open_world.md](open_world.md), round 159; [scaling.md](scaling.md)). The Custom sliders' defaults follow Normal's tops (103/115/115/112/115/112).
- The user ticked the builds check (2026-12-09): the log showed mod `0.64.6 (build 24996ecd)` and apworld build `bd759a82`.

## Round 160 (mod 0.64.6 build 44f95208, apworld 0.33.6 build bd759a82; not tested yet)

**Built:**
- An instant scene skip (idea 65): **AP: Instant scene skip** (`fastskip`), on by default, in the seed's saves. The skip is a 1 s Enhanced Input hold (`IA_UI_Event_Skip`, and `IA_UI_EventPause_Skip` on the pause screen). While a talk event screen on show says `CanSkip`, the fast tick writes those holds down to 0.01 s, and puts them back to 1 s when it does not. `ffrap_fastskip` logs the holds and the screens. The open checks are in [playtesting.md](playtesting.md).

## Round 161 (the user, 2026-12-09: mod 0.64.6 build 44f95208, apworld 0.33.6 build bd759a82; built: mod 0.64.6 build d70aea69)

**Results:**
- The builds check passed: the log showed mod `0.64.6 (build 44f95208)` and apworld build `bd759a82`.
- The instant scene skip works ("works great"). The log shows the holds set to 0.01 s as each scene could be skipped and back to 1 s after it (3 to 5 holds: the player input copies them).
- The game slowed to a crawl, and the user quit (idea 66). They felt it start in a magi-pot battle in the Weapons Factory, and it was at its worst in the Phantom Train battle.
  - What the log shows: the mod's own work did not change. Through the whole session the fast tick averaged 1.4 to 2.4 ms and the main tick 6.4 to 13.9 ms, in the Phantom Train battle too. The fast skip's own step cost 0.7 to 1.3 s each 120 s (two `FindAllOf` a fast tick), about 1% of the game thread.
  - The frame rate did drop. A loop runs on the first frame after its delay, so the time between runs follows the frame time. FFR_MapMarkers' 100 ms loop ran 511 to 516 times a minute from 08:50 to 09:25. It fell to 472 at 09:26 and 465 at 09:27 (the Phantom Train battle, map 3121, 09:25:45 to 09:27:38), then 359 at 09:28 on the world map after the battle. Our fast tick went from about 1028 runs in 120 s to 939 in the window with the battle. The slowdown stayed after the battle, and the user quit at 09:28:42.
  - So the time went into the game's own frames, not into our ticks. Hooks run outside the ticks and are not measured, but round 160 added none. The cause is not found: a leak (ours or the game's), a heavy battle, or the PC. The Weapons Factory stretch (maps 2110 to 2114, 09:12 to 09:15) shows no drop in either loop.

**Built (round 161, mod build d70aea69):**
- The perf summary now gives the Lua heap (`collectgarbage("count")`) and, for each loop, the time between runs (`one each N ms`), which follows the frame time. A growing heap would point to a leak in our Lua; a slow frame with a flat heap points elsewhere.

## Round 162 (Lostii, a Discord tester, 2026-12-09, on round 159's build: mod 0.64.6 build 24996ecd; built: apworld 0.33.6 build 700b0faf)

**Results:**
- Behemoth was in logic with two continents. The tester started with four party members and had one heal Vision. At level 42 he had no checks left but six past Behemoth, quests and shops. The user's rule for Behemoth (four in the party, four continents, a group heal or a revive) is tier C's; round 73 had made him tier B (three in the party plus one for Double Action, two continents, a heal), and the tester's seed met that.
- Behemoth opened with Flame Blast, twice in a row, and killed the party. The tester got to his third phase at level 47, where Meteor hit for 8000 against 2000 HP (idea 67).
- Field enemies in the Crystal Tower hit for 1600 with a plain attack (idea 67).
- One check's name is wrong: "It is not upper" (a screenshot, not seen here). Which check is not known yet.

**Built (round 162, apworld build 700b0faf):**
- Behemoth is tier C at level 49 (the top of tier C, as 39 was of tier B): four continents and a group heal or a revive. He keeps four in the party: he is out of the Double Action step, as the Sworn Six's support hits break him, and the goal needs him, so a fifth would raise every goal to five party members.
- A test holds the start, then adds continents one at a time: he is out of logic with two and three, and in with four.

## Round 163 (the user and Lostii, 2026-12-09: requests; built: mod 0.64.6 build 7a86c925, apworld 0.33.6 build 553a4ddf)

**Results and requests:**
- The game ran with no slowdown in the user's next session (idea 66 stays open).
- Lostii's misnamed check: "Grandshelt Castle - Upper East Wing Corridor Chest" is on the lower floor. The user: the radar treasure named "Plateau East of Earth Shrine" is south of it.
- Lostii: the hard hitters in the Crystal Tower were the Chameleons. The user: the high end of the scaling still needs to come in, as it did when scaling was cut weeks ago; the early game feels right now.
- The user's Discord group: shopsanity prices from a range in the yaml, as a later continent's 50,000 gil slots were out of reach at 400 gil a battle. And `restock_shop`, on by default: off, a bought slot never sells its own item again.
- The user: should the princess skip (idea 37) and fast travel from dungeons be settings too, as the instant scene skip is, or should the skip leave the settings page?

**Built (round 163):**
- The two names: "Grandshelt Castle - Lower East Wing Corridor Chest" and "World Map Radar Treasure - Grandshelt - Plateau South of Earth Shrine" (`data/location_names.tsv`). Location IDs do not change.
- `shop_price_min` (default 100) and `shop_price_max` (default 2,500), 0 to 250,000: each shopsanity slot's price is picked in the range, rounded to 10 gil; a min over the max swaps them. The world sends `shop_prices` in slot data, the client a `cfg shopprices` line (`shop:item=gil`), and the mod sets the stand-in's price ratio from it (`standinPrice` in `shops.lua`). A slot with no price (an older seed) keeps its own. The slots' own prices run from 100 to 250,000 gil (median 2,200; Grandshelt's median 10,000), 4.4 million in all; the default range averages 1,300 a slot, about 560,000 in all.
- `restock_shop` (on by default): off, a bought slot's entry is emptied for good (`ItemId -1`, as the table's padding), and emptied again whenever the game loads the table back. Boss logic then counts shop gear only once received: the 18 pieces of gear any capability names are progression in that case, and `has_capability` asks for the item in place of the shop (`boss_logic.gear_from_pool`). Every one of them is sold by a shopsanity slot, so with no restock the pool's copies are the only ones.
- The late power taper: past counted level 30, enemy Attack and Intelligence lose 1.5% for each counted level, down to 50%, and boss power 1%, down to 60% (`attackTaper`, `bossPowerTaper`). A curve enemy's Attack grows about 3.75% a level at 40 and the party's about 1.7%; with the counted level's 0.75 a party level, the gap is about 1.5% a counted level, which the taper takes back. Normal at party level 40: power 103% (was 115%), bosses 104% (was 112%); at 60, 82% and 89%. `docs/scaling.md` has the tables.
- `docs/boss_logic.md` rebuilt from the live data: the rule (tier, baseline, the boss's own needs), how each capability counts, all 73 bosses by tier with their rules, and what gives each capability. The old first-pass tables (41 bosses, the old group numbers) are gone.
- The settings question is answered in the reply, not built.

## Round 164 (the user, 2026-12-09: requests; built: mod 0.64.6 build a93b27f8, apworld 0.33.6 build d9227981)

**Requests:**
- The user agreed with round 163's answer on settings (idea 68): keep the line, and list the always-on features on the Seed tab.
- The user: 100 to 2,500 gil is too low for the shop prices; 500 to 10,000 for the defaults.

**Built (round 164):**
- The Seed tab ends with a **Quality of life** section: "Fast travel: works from dungeons too", "Oblivion Palace: the safes open with the shards you have, no talk with the princess needed", and the scene skip's line, which follows **AP: Instant scene skip** ("one press skips" or "hold to skip, as in the game").
- `shop_price_min` defaults to 500 and `shop_price_max` to 10,000 (an average of 5,250 a slot, about 2.3 million gil for all 434, half the shops' own 4.4 million).

**Results (the user, 2026-12-09, from an earlier session on round 161's build and older checks):**
- The instant scene skip passed the rest of its checks (round 160, idea 65).
- Bosses, the priority toggles and `shuffle_summons` passed (rounds 155 and 156).
- The boss sprites on the fast tick passed (round 157).
- Fina's Psyche: random battles came on the Battlefield maps, and Archwitch Fina's sprite started her fight. The user did not finish the fight, and has not tried the forest or the camp yet. The user is not sure whether they had battles in the game.

## Round 165 (the user, 2026-12-09: results and requests; built: mod 0.64.6 build 8e296c19, apworld 0.33.6 build 01fa457b)

**Results (round 164's builds, mod a93b27f8 and apworld d9227981):**
- The builds matched.
- Shops with `restock_shop: false` passed: a bought slot stays gone.

**Requests (the user):**
- Archwitch Fina starts with no armor, which makes her starts rough. Give her a Leather Robe, as Fina has.
- A `starting_gil` option, 5,000 by default.
- `shop_price_max` 7,500 by default, not 10,000.

**Built (round 165):**
- Archwitch Fina wears a Leather Robe (11500) in the new start's NewGame row and after the prologue skip, and a starter's bag gets one for her (`STARTER_GEAR`).
- `starting_gil` (0 to 999,999, default 5,000) under **Start**. The world sends it in slot data, the client a `cfg startgil` line, and the new start writes it into the NewGame row's `Money` (the game's own is 1,000), which goes back with the rest of the row. An older seed keeps 1,000. The prologue skip (the fallback when the new start is off) does not set it.
- `shop_price_max` defaults to 7,500: an average of 4,000 a slot, about 1.7 million gil for all 434.

## Round 166 (the user, 2026-12-09: results and requests; built: mod 0.64.6 build 2e1c06b9, apworld 0.33.6 build e46f4c22; packaged as v0.33.6)

**Results (round 165's builds, mod 8e296c19 and apworld 01fa457b):**
- Passed: the builds, `starting_gil` (5,000), Archwitch Fina's Leather Robe, the Seed tab's Quality of life section, shop prices in the yaml's range, and Behemoth out of logic until tier C (round 162).
- The slowdown (idea 66) has not come back; the user takes it for a one-off.
- The late power taper (round 163): at party level 48 field enemies feel good, and bosses fight back but can be beaten. The user thinks boss HP may still be high and will keep fighting: "Tough fights are cool, HP sponges are not." A tester agrees the scaling feels better.
- The two renamed checks are still being checked.
- The Seed tab: with the menu's row style, the "Quality of life:" heading looked like an empty row.

**Requests (the user):**
- A "QoL:" prefix on each line in place of the heading, and shorter words: "Fast travel from anywhere", "Oblivion Palace - skip talking to the princess", "Scene skip - instant" (or "hold to skip").
- New yaml defaults: `start_with_airship` false, `starting_continent` random, every starting character random, `final_boss_visions` 14, `arena_ranks` 2, `priority_story_bosses` true.
- Package a release.

**Built (round 166):**
- The Seed tab's three lines, as asked.
- The defaults, in the options and the template. A Choice's `default = "random"` is rolled at generation, and the template puts its weight on `random`. `starting_roster` stays at 2. The generation tests' small-pool base keeps the old fixed start (Grandshelt, Rain, Lasswell, Fina, Lid, the airship, no Arena, 12 visions); the real-defaults tests now roll the start. A new class for each of the nine continents fills and beats a default seed on foot (they passed three runs in a row).

## Round 167 (the user, 2026-12-10: results, requests and the game's first update; built: mod 0.64.7 build 19c49d8c, apworld 0.33.7 build 7a95ed67)

**Results (v0.33.6, mod 2e1c06b9 and apworld e46f4c22):** every open check passed.
- The builds, the Seed tab's "QoL:" lines (both scene skip texts), the new yaml defaults, the two renamed checks, and Archwitch Fina's win (her location and a Crystal Fragment).
- Scaling on Normal: the user says it "feels great all around now". The late power taper passed, and so did the Arena from rank 3 on.
- The Chamber of Arms' windows passed: the item shows in the first window, the note does not show, and the scene ends normally.
- Random battles in Fina's Psyche: the Battlefield has them. The forest has none, and the user thinks the game has none there either. Left as it is (idea 63, now archived).

**Requests (the user):**
- A tester on v0.33.6 was stuck at Behemoth with every tier need met (party, continents) but no Vision, and could not beat him. Others have also found him hard. Move him to the last tier.
- Count Visions in the tier needs, at least one per party member.
- The game had its first update this morning (2026-12-10): a 3D Resonance movie skip, the Colosseum's first-time rewards, the airship call, typo fixes. Dump the game again and check that nothing breaks the mod.

**Built (round 167):**
- Behemoth is tier D at his game level, 52 (`data/bosses.tsv`): five in the party, six continents, the Airship. The goal is behind him.
- `boss_rule` asks for a Vision per party member the boss asks for: 3, 4 and 5 for tiers B, C and D, one more for a boss that acts twice, up to five. No clamp: a seed has at least 18 Visions. Tests: a tier B boss with two and three Visions, Behemoth with four and five, Tartarosaurus with four and five, and a new class for each continent that fills and beats a default seed on foot with Visions not shuffled (the third Vision is then in a sanctum). 40 random default seeds (both Vision settings, on foot and by Airship) filled and were beatable. The explorer's logic page shows the Visions line.

**The game's update, checked off-line:**
- The update is a patch pak, `FFRS-Windows_0_P` (606 files), and a new exe. The base pak is the same.
- `tools/dump_game` listed a file once per pak that holds it, so each patched map was written twice and `gen_from_dump.py` read it twice. It lists each path once now (loading by path gives the patch's copy). `dump/` is the patched game's now.
- `data/game/` changes in three rows, none of them a location:
  - The Colosseum (2016) has a new shiny, uid 5, shown by `{IsCompensationItem}`. It runs `Compensation_Colosseum_Item`, whose Blueprint (`BP_CompensationEntry`) asks native code (`CPP_BFL_Compensation::GetCompensationItemData`) for the items owed from `CDT_Colosseum_RankBattle`, adds them to the bag and marks them received. The mod writes the stand-in into that table's `FirstWinItemList` for the seed's ranks, so what this gives in a seed needs a test (idea 69).
  - The Chamber of Arms' Bow: Chloe's quest step and the Bow pedestal test flags 903 and 933 (the Bow's two awakenings) in place of holding the Artemis Bow. Dabih and Chloe's quest are no locations.
- No Blueprint the mod hooks was patched. Every native class and function the mod calls is still in the new exe, and so are the hooked UFunctions.
- The new "3D Resonance Movies" row in `DT_OP_GameSetting` is a vanilla row, so the Archipelago page hides it with the others.
- The airship call fix is in the exe; the data has no change. The mod gates the Airship item by `DT_MapAirShip`'s spawn condition, which needs a test.
- Our usmap is from the old exe. The three skill animation tables (`DT_SkillAsset`, `DT_SkillAsset_Prod` and its composite) read as 0 rows, and `eDataTableType` gained a member. The mod reads none of these, but the usmap needs a refresh before the next dump.

## Round 168 (the user, 2026-12-10: the yaml's option text; built: mod 0.64.7 build 4df25a57, apworld 0.33.7 build 93dae2b2)

**Requests (the user):** the user rewrote the option text in `options.py`, which the template yaml, the explorer and Archipelago's options page all read, and the Seed tab's scaling line in `main.lua`.

**Built:**
- The option text is the user's, shorter than before. Proofread: Crystal Tower's spelling, a stray `#` in Priority Espers (it would have shown as a comment mark in the yaml), priority locations hold progression items (not useful ones), Start With Airship says the Airship becomes an item, and Early Healing Vision says it is a Cure or Esuna vision and needs `shuffle_visions`.
- `shop_price_max` defaults to 5,000 (was 7,500 since round 165).
- The Seed tab's scaling line reads "Scaling: on for enemies and bosses (Normal)", "on for enemies, off for bosses", "off for enemies, on for bosses" or "off for enemies and bosses".
- The template yaml is made again off-line with Archipelago's own template code, limited to this world, as the Launcher's "Generate Template Options" makes it. It still asks for Archipelago 0.6.7: the scratch copy is 0.6.8, and players need not update.

**Results (round 168 builds, mod 4df25a57 and apworld 93dae2b2, on the updated game with UE4SS v4.0.0):**
- The updated game starts with UE4SS and the mod. The log shows both builds, the title's Archipelago entry, a new game and a seed's save.
- The Seed tab's scaling line follows both switches. Shopsanity's slots cost 500 to 5,000 gil.
- 3D Resonance Movies works on a seed's save and is not on the Archipelago page.
- The Colosseum's new shiny did not show until the third Arena battle was won, the one whose first-time reward is the Ancient Greatsword. Then it showed and gave the Greatsword a second time. So the game checks the Arena wins against the bag. The user: remove it on seed saves, so no one gets doubles.
- Still open: Behemoth in tier D, the Vision pacing, and the airship call.

**Built (part two, mod build bcc239d2):**
- On a seed's save, the Colosseum's compensation spot gets a condition that never holds and is hidden with no collision, every tick on map 2016 (`G.HideCompensationSpot`, idea 69). The game shows the spot again when a flag changes, so once is not enough.
- The usmap steps: UE4SS v4 has no `UsmapDumperMod` folder. Ctrl+Numpad 6 (its Keybinds mod) or the console's Dumpers tab writes `Mappings.usmap` to `Binaries\Win64`. Fixed in `docs/dev.md`, the dump tool and the checklist.

**Built (part three, the dump with the new exe's usmap):**
- UE4SS v4 wrote the usmap to `Binaries\Win64\ue4ss\FFRS-5.6.1-0+UE5-30afe5ff.usmap`, not `Binaries\Win64\Mappings.usmap`. The dump tool now looks in the `ue4ss` folder too.
- Against the dump made with the old usmap, seven tables changed and nothing else: the three skill animation tables read their rows again (430, 942 and 1355), `eDataTableType` reads right in the two table lists, and `DT_CompensationColosseumData` reads 14 rows. `data/game/` is unchanged.
- The Colosseum's compensation spot reads its own table, not the Arena's first-time rewards: 14 battles, each with an item and two event flags (1500 to 1527). It holds three Adamantite, the Ancient Greatsword, the Gaia Hammer, the Ancient Cuirass, three rings and rank 4's five rewards. Part two's hidden spot covers all of them (idea 69).

**Built (part four, before v0.34.0; docs only):**
- A pacing check of 60 default seeds, with and without round 167's Vision rule ([boss_logic.md](boss_logic.md), section 7). The first tier B boss moves from 11% to 16% of the seed done (median), later in 9 of the 60 seeds and earlier in none. Tiers C and D, Behemoth and the goal do not move (50% done). Before the rule, 16 of the 60 seeds had a tier B boss in logic with fewer than 3 Visions.
- The playtester guide and README name the boss tiers' needs and the game's 2026-12-10 update, and the README says UE4SS v4.0.0 works. The roadmap's v0.34.0 section has its status, and `DISCLOSURE.md` names every mod script, the newer tools and docs, and the user's option text.

## Round 169 (the user, 2026-12-11: rounds 167 and 168 tested; built: mod 0.64.7 build a0dce892, apworld unchanged, 0.33.7 build 2125a856)

**Results (round 168 builds, mod bcc239d2 and apworld 2125a856):**
- Behemoth in tier D: passed. A party with five members and five Visions can beat him when he comes into logic.
- A Vision per party member: passed. The bosses' spheres follow the Visions, and the early bosses still come at a fair pace.
- The airship call: passed. With `start_with_airship: false` the airship cannot be called before the Airship item, and it comes as before after it.
- The Colosseum's shiny: passed. On a seed's save there is no shining spot at the reception after an Arena win.
- One thing to tidy: in the Colosseum's battle detail, the first-time reward showed the game's Potion for about half a second before the Archipelago item took its place.

**Built:**
- The Colosseum's first-time reward is drawn as the game writes the line. A hook on the reward line's `SetItemData` (`WBP_Quest_Reward_Item_C`, a Blueprint function, so the hook runs after the name is written) colours that line at once, as the Quests screen's `SetText` hook has done since round 97. The dumped bytecode of `WBP_Coliseum_Detail_C`'s `Set Rank Battle Data` writes the battle's `Name` first, then the two reward lists (`WBP_Coliseum_RewardList_C`'s `SetItemList`, which calls `SetItemData` on each line), so the hook knows the battle. It finds the detail by going up from the line through its panels; a line on another screen (the class is the Quests screen's too) is left alone (`G.ArenaDetailOf`, `G.ArenaColorHook`).
- The tick keeps the battles' items on the Colosseum's map on the field too, so the hook has them as the menu opens, and registers the hook once the menu is open. The tick still colours and tidies the lines as before. `ffrap_quest arena off` turns the hook off.
- The Arena's colours now also need the seed's save (`sessionSave()`), as the hook does.

## Round 170 (the user, 2026-12-11: round 169 tested on UE4SS v3.0.1 and v4.0.0; built: mod 0.64.7 build 9315e5bf, apworld unchanged)

**Results (round 169 build, mod a0dce892):**
- UE4SS v3 and v4 on the updated game: everything works.
- The Colosseum's rewards: much faster, but the Potion still shows for a fraction of a second. The user is fine with that unless it can be fixed.
- The log (v4) has "arena rewards: SetItemData hook registered" and then only the tick's lines: no "arena rewards (instant)" line, so the hook coloured nothing and the 0.1 s tick drew every reward. The hook registered 1.7 s after the save loaded in the Colosseum, before any menu, so the line's class loads with the map.

**Cause (off-line):** the reward list's `PathMenu` is a `WBP_DirectionLayoutMenu_C`, whose parent is the native `CPP_EU_WBP_DirectionGridMenu` (EnhancedUI). It makes its own entries from `GridProperty.EntryClass` (`WBP_Quest_Reward_Item_C`), so going up from a line through its panels likely never reached the detail, and the hook let the line be. Not proven: the hook logged nothing.

**Built:**
- `G.ArenaDetailOf` tries three ways and says which worked: the climb, then the line's own path (the widget tree it was made in, up to `WBP_Coliseum_Detail_C_N`), then the detail on screen. The hook logs "detail climb", "detail path" or "detail screen" once each, or "detail none" with the classes it went through and the line's path.
- The hook is tried on the Colosseum's map once a second, not only with the menu open, so it is in place before the first battle shows. In the menu it is still tried every tick.

## Round 171 (the user, 2026-12-11: round 170 tested on UE4SS v4.0.0; built: mod 0.64.7 build 0d3c9a47, apworld unchanged)

**Results (round 170 build, mod 9315e5bf):**
- The hook works: the log has "arena rewards (instant): detail path", then the hook took out and coloured the reward as the battle changed. So the climb did not reach the detail and the line's path did (round 170's guess was right).
- The user: the flash that is left comes as the player talks to the receptionist at the registration desk, not as the battle changes. A recording was sent; the log was enough.
- The log: the hook registered at 38.153, 32 s after the save loaded on the Colosseum's map, and the tick coloured the menu's first battle at 38.155. The line's class loads only as the receptionist's menu opens (round 170 read the earlier log wrong), so the menu's first `SetItemData` calls came before the hook, and the 0.1 s tick drew that first battle. Every battle after it came from the hook.
- The fast tick's Colosseum part took 262 ms over 660 runs (7 ms at most): the once-a-second look-up of a class not yet loaded.

**Built:**
- On the Colosseum's map the mod loads the reward line's class itself (`G.LoadObject`) and puts the hook on it, so the hook is on before the receptionist's menu opens.
- Nothing holds a class the mod loads, so it could be unloaded and loaded again, with a new `SetItemData` that has no hook. Once a second on the map, the class's address is checked; a class at another address, or one gone, is loaded and hooked again (`G.ArenaColorHook`).

**Results (the user, 2026-12-11, mod 0d3c9a47):** passed. Talking to the receptionist, the menu's first battle shows the Archipelago item from the first frame, and every battle after it too. Nothing is left open for v0.34.0.

## The check before the stable v1.1.6 (2026-12-26, mod 4ce0630a, apworld f3b49dfb)

v1.1.6 was tagged and packaged as a tester build on 2026-12-23 but not published. Nothing shipped has changed since, so the same tag and files are the stable release.
- The user's log of 2026-12-26 (UE4SS v4.0.0, a multiworld with shops, skills, awakenings and progressive Mastery Ranks): 25 minutes, 8 battles, Belmodar's group 9004 beaten, no errors from the mod and no crash.
- Three boss checks went out with "no battle won since the game started" as the save loaded. That is right: the client had moved from another seed, so the mod sent all 92 of the save's checks again.
- Every test passed. The zip, the apworld and the template match the tag.
- The DeathLink probes were to be trimmed first. They stay, as the live DeathLink uses functions in the same block (roadmap, section 1).

## Rounds 212, 213, 215 and 216: what was left (the user, 2026-12-23)

Passed, every open check.
- **Round 216:** a new seed with no `final_boss_fragments` in its yaml asks for 25 fragments. Raising a set cap gives higher levels in the next `scale:` line. EXP, gil and MRP past the cap seem fine, but the user did not play long past it. They hope players set the cap near where they expect to peak, and the modifiers can be raised if it feels slow.
- **Round 215:** a learned passive shows in the Skills list after the active skills, only under Skills, and the tooltip looks right. A character with no passive has the same list as before. With shopsanity and no `shop_price_max`, no slot costs more than 3,000 gil.
- **Round 213:** Normal's band at level 1 off Grandshelt, at party level 3 to 5 in Grandshelt, and at 20 to 30 in a region ahead; the 6% cut for an empty slot; the later logic for Salome, Jotunn and Malboro Varietas; Casual on a `mixed_skill_chaos` seed.
- **Round 212:** a passive that came as an item has its effect with no AP spent.

## Round 233 (the user, 2026-12-29: the template yaml's new defaults and shorter texts; built: apworld 1.2.1 build 5848bdbf, mod unchanged, 75d6c137)

**The user edited the template yaml** for the 1.2.1 tester release:
- `final_boss_fragments` is 30 by default (25 since round 216).
- `trap_chance` is 5 by default (0 since round 230). A yaml that does not list it gets 5 too.
- The template asks for Archipelago 0.6.8, the current release. The world itself still takes 0.6.7.
- Shorter texts for `start_with_enemies_scanned`, `include_chamber_of_arms`, `include_merchant_ships`, `librasanity`, `exclude_rare_scans`, `librasanity_libra` and `trap_chance`. The template is made from `options.py`, so they are changed there too.

## Rounds 229, 230 and 232 (the user, 2026-12-29, a playthrough with the log; mod 1.2.1 build 75d6c137, apworld build e2511836)

**Results:** passed. "Playtesting felt really good with everything."
- **Knockdown on the first turn (229):** the first enemy to act uses it. The late one of round 228 did not come back.
- **The trap items (230):** named in red as they arrive, one a battle, the oldest first. They are kept over a restart, and do not go off again on an older save. A trap from another player reads "Trap from Rat-4: Deprotega". A trap in a boss battle works (Leviathan cast Debravega).
- **The locked safes (232):** the log has 22 looks at 21 of the Palace's chests, each matched to the chest in front of the player (102 to 134 away). Chests opened right after a look had their own pop-ups.
- **The Checks page (232):** its text is the size of the menu's other entries, and Summon Esper keeps its own icon.
- The log has no Lua errors. Its slowest tick was 83 ms. Four "the save says open, the chest says closed; not sent" lines on map 3190 came after a save was loaded, and those checks had gone out already (as in round 140).

**Not tried:** the Tower of Mysidia's locked safe, Nichol's 18 rows, and `exclude_rare_scans: false`.

## Round 231 (the user, 2026-12-29: Checks in the skills menu, idea 81; built: mod 1.2.1 build d9afccef, apworld unchanged, e2511836)

**Results (the user, in a run already going):** works.
- Checks is the fourth entry, with the Archipelago logo and its help text. Jake's page lists his 13 levels with what each check holds, in the item's color, and the levels past 22 are dim.
- Vaan's Skills shows its own list after it.
- The log has the page made for Rain, Fina, Jake and two others (13 to 18 checks, all scouted).

**The user asked for** smaller text, as the page's was a lot bigger than the menu's other entries, and "See checks by level." as the help. In the screenshot a capital is 23 pixels high on the page and 17 in the menu, so size 24 becomes 18, the size of the game's own text. Fixed in round 232. The user also asked for the scouted item in the Oblivion Palace's locked chests, which showed 0 gil (idea 82).

## Round 228 (the user, 2026-12-29: the trap probe, and DeathLink after its probe was taken out, ideas 20 and 41; built: mod 1.2.1 build f75d12cc, apworld build b81a02b1)

**Built:** `ffrap_trap <name> [sender]` (`traps.lua`): the first living enemy casts one of twelve skills on the party. `ffrap_dlprobe` is gone, and DeathLink and the traps share the cast.

**Results (the user, 2026-12-29, with the log):** passed. Two things are left: a trap in a boss battle was not tried, and one Knockdown came late.
- **The traps** show on the party, with the sender's name in the banner, and wear off (the user ticked all twelve). The log has seven of them cast: Bad Breath, Slow, Poison, Blind, Sleep, Berserk and Debrave, with Silence and Confusion seen through Bad Breath. It has no cast of Silencega, Confusega, Defaithga, Deprotega or Deshellga.
- **None is too harsh or too weak**, Sleep and Confusion included: "It's all good - the nature of the beast!"
- **`ffrap_trap all`** gave one trap a battle, with the rest waiting.
- **With a DeathLink:** Doom went first, and the trap waited for a later battle. A DeathLink after a trap in the same battle ended it with Retry greyed out.
- **The late Knockdown:** with `mode hp 30`, one held from the field did nothing in the next battle, and neither did two more sent during it. The battle after that had it.
  - The log: armed at 09:18:32, `no enemy took it` when the battle was won at 09:19:11. In the next battle an enemy took it 0.25 s after it was armed. The two sent in between joined the one waiting, so only one came.
  - Not a clog. A held DeathLink waited 2 s for the battle to open, and an enemy's first turn can come just then. One that acts before is missed, and Knockdown waits for the next enemy's turn, which never comes if the party wins first. Round 187 saw the same, with the second enemy casting it.
  - The log cannot show whether an enemy acted in that battle. All but two of the 257 enemy AI Blueprints call `SetSkill`, which the swap hooks, and none of the eight enemies of that area is one of the two.

## Round 227 (the user, 2026-12-28: no Libra before the Libra item, idea 30; built: mod 1.2.0 build 9bd7383d, apworld build b81a02b1)

**Results (the user, 2026-12-28, with the log):** passed. The two optional checks, with progressive skills and with mixed chaos, are left to testers.
- **Before the item:** Nichol has no Libra at level 2, or after a save and load. A Vision's skill list shows no Libra and no gap, and its other skills work.
- **After it:** everyone has Libra, and the Visions' rows came back 2 s later (24 slots). A scan sends its check.
- **Another save** has Nichol's and the Visions' own Libra.
- **Left from round 226:** the MRP notice's new wording is right. The Dirnado notice shows, and random battles come after a map change. The user asked for a shorter one, now "Change maps to enable random encounters".

## Round 226 (the user, 2026-12-28: Librasanity, MRP items and enemies scanned from the start, ideas 30 and 80; built: mod 1.2.0 build aeeb8fe1, apworld build c219b300)

**Results (the user, 2026-12-28, with the log):** passed, but for the Dirnado notice, which was not tried.
- **Scan checks:** each scan's check goes out after a win and after an escape, and three scans in one battle send three. A member who joins later has Libra. A save that is not the seed's sends nothing.
- **246 scans are not too many:** "The whole point of it is to be a lot". Whether every enemy is where the list says needs more play, and testers.
- **MRP items:** both the MRP and the gil in its place work, and 50, 150 and 400 feel fine. The user asked for the notice to say "x MRP converted to x gil".
- **Enemies scanned from the start** show their weaknesses, bosses too. The log has 511 records changed at the first load, with no crash.
- **Libra as an item** teaches everyone when it comes, after a save and load too. Until then Nichol can still use his own. The user wants every source of Libra blank until the item arrives.

## Round 225 (the user, 2026-12-28: the Librasanity probe and MRP, ideas 30, 72 and 80; built: mod 1.2.0 build d58c4253, apworld unchanged, f3b49dfb)

**Built:** `ffrap_libra` (watch, give, take, mark), and `ffrap_mastery add <n>`.

**Results (the user, 2026-12-28, one session, with the log, three screenshots and `functions.txt`):**
- **When a scan counts:** the game writes `IsAnalyzed` as the battle ends, 2 to 6 s after `defeatNum` and about 1 s before the field is back. It does so on a win (Wolf, Footpad, Damia) and on an escape (Bomb: scanned, beaten 0). A lost battle with Retry keeps nothing (Damia). Loading an older save takes the scan back.
- **A boss's scan counts the same way** (Liquid Thunder, unit 440).
- **Libra works for all eight members** once it is on their skill list. On a seed with shuffled party skills, the mod's own sync took it off Nichol again, as Libra is one of the shuffled skills.
- **The watch cost** 1.7 ms a pass on average and up to about 20. The user saw no stutter.
- **`mark all` showed an enemy's details but not its weaknesses.** Those are a separate map in the same record, `analyzedElments` (element to known or not).
- **MRP:** `ffrap_mastery add 400` took Sakura with Noctis, never worn in a battle, from 0 to 400 MRP. The abilities menu showed Mastery Rank 4 at once, two checks went out, and it was still right after a battle.
- **`functions.txt`:** `CPP_MapManager` has no `RequestTransition` or `ExecuteTransition` that Lua can call, so there is no map reload for a Dirnado start (72).

**What it means:** logic asks for Libra and a way to the enemy, not for a win. The mod looks for scans as the field comes back.

## Round 224 (the user, 2026-12-28: the save cards' line on both computers; built: mod 1.2.0 build 4d6d7681, apworld unchanged, f3b49dfb)

**Asked:** the Archipelago line on the Load and Save cards is only there on the computer that made the save, which is hard when you play on two.

**Why:** the seed and the item count are in the save itself (round 77), but the server and slot name are in `ap_saves.txt`, in the mod's folder. A card is drawn before its save is loaded, from a summary with no room for text, and the `.sav` files are not readable from outside the game.

**Found off-line:** Steam Cloud takes `GameSaveData*.sav` from `%LOCALAPPDATA%\FFRS\Steam\<Steam ID>`, up to 44 files and 30 MB (the app's `ufs` entry in Steam's `appinfo.vdf`). Steam starts the game with `STEAMID` set to that folder's name, read from the running game on UE4SS v4.0.0.

**Built:** `cards.lua` keeps the same records in `GameSaveDataFFRAP.sav` in that folder too. At start it reads both files and takes the later save of each slot. Started without Steam, it uses `ap_saves.txt` alone. The game looks its saves up by slot number and shows none of the other mods' files in that folder, so it should not see this one.

**Results (the user, 2026-12-28, with `main`):** passed. The save cards' line goes to the other computer. No log was sent.

**Released on 2026-12-28:** v1.1.7 (mod build be001d79, apworld build f3b49dfb) from eca6c38 on `release/1.1`, made here from the `1.1.6` tag with rounds 223 and 224. It takes the place of the laptop's package (e7fbfa8e, from a256e90), which was never pushed. The mod is `main`'s but for the version. The tracker pack is v1.1.6's file, as its data did not change.

## Round 223 (the user, 2026-12-27: boss HP, Sanctity, quiet DeathLinks; built: mod 1.1.7 build e7fbfa8e on `release/1.1`, apworld build unchanged, f3b49dfb)

**Reports on v1.1.6:**
- The user: bosses are spongy, most of all around party level 30, and trying Custom scaling helped. Power is fine at 100%.
- Gamer1758, on Discord, at about level 60 with both Finas, Lid and Sakura: Lux's Banish hit for about 1500 and her other attacks for barely 300.
- The user: a received DeathLink should be a surprise, not a line on screen.

**The user's log (2026-12-26, mod 1.1.6).** They remembered HP and power at 80%. The log ends on Custom with bosses at 103% level, 75% HP and 75% power. The 80s were set too, but no fight was fought on them: a setting changed right before a fight lands only back on the field.

| Boss | Party level | Scaling | Boss HP | Time |
|---|---|---|---|---|
| Lux (9039) | 29 | Normal | about 100,000 | 622 s |
| Dragon (9076) | 33 | Custom 103/75/75 | 89,000 (Normal: 160,000) | 241 s |
| Gelidus (9044) | 34 | Custom 103/75/75 | 102,000 (Normal: 183,000) | 274 s |

**Built:** Normal's bosses end at 103% level, 75% HP and 100% power, Casual's at 100/65/90 and Expert's at 110/95/110. The Custom boss sliders default to 103, 75 and 100. Boss power reaches Sanctity through `Divine`. A received DeathLink is only logged. `ffrap_scale show` in a battle logs the live stats. The reasons are in open_world.md, section 5.

**Results (the user, 2026-12-27 on the laptop, and 2026-12-28 on the desktop with `main`, mod 1.2.0 build 358aa246, UE4SS v4.0.0):** the scaling passed. The laptop's log is not here.
- The `scale:` line at party level 25 to 30, and a story boss around level 30 to 40 on Normal (the laptop).
- A few Cave Masters that use Rejuvenation healed as they should (the laptop). No boss with the common Cure spells was fought.
- Lux (9039) at party level 3 with Fina and Sakura, on Normal: won in 573 s, and nothing about her attacks stood out. The boss line read `107%, HP 84%, power 82%`.
- `scale.txt` has her row from after that fight, at party level 5: Mind 53 and Divine -10, so a Sanctity of 43, 82% of 53. So the row holds what boss power asks for.
- Sanctity in a battle (the desktop, 2026-12-28): passed. `ffrap_scale show lux` in a second fight with her, at party level 3: the row has Mind 38 and Divine -7, and the battle reads Mind 38 and Divine 31. So `GetDivine` gives the whole Sanctity, at 82% of Mind, and her magic defense keeps the full 38.
- A received DeathLink with nothing on screen: passed (2026-12-28, after round 224's build).

## Round 222 (the user, 2026-12-23: progressive Mastery Ranks; built: mod 1.1.6 build 4ce0630a, apworld build 3e0ad6c8)

**Built:** `mastery_rank_items`, `one_per_rank` (the default, as before) or `progressive`. The user asked for it. It was not turned down before: round 206 only left it out.
- Each Vision has one item, such as "Progressive Y'shtola Mastery Rank", with a copy for each rank up to the cutoff. With `each_character`, each member has their own, such as "Progressive Y'shtola Mastery Rank (Lid)".
- Each copy teaches the Vision's next rank with a skill (1, 3, 5, 7, 9), in the order the copies arrive. With chaos, that is the skill dealt to the rank.
- The checks, the logic and the tracker pack are the same as before.

**Results (the user, 2026-12-23, mod 4ce0630a, apworld 3e0ad6c8):** passed. The optional check with `each_character` goes to the testers.
- UE4SS v4.0.0, with `music_shuffle` and DeathLink on: the first copy teaches rank 1, the second rank 3, and both skills stay. No errors from the mod in the log.
- UE4SS v3.0.1, a new seed with `music_shuffle` off: the Seed tab, the Mastery Bonuses list, the Cave of Waters, and the wins against Leviathan, Umbra and Lazarov. No errors from the mod in the log.
- The user asked why Lid got "Lid: Mechamog Scan" with progressive party skills. It is as designed: the six Mechabo quest skills have no level, so `Progressive Lid Skill` leaves them out, and each is always its own item (idea 28). The option's text and the README say so now (apworld build f3b49dfb, text only).
- A boss win stays in the save (round 217's open check): with Umbra beaten and saved, a load of the save from before the fight brought him back, and a load of the save from after it kept him gone. The `boss flags:` line came once in the whole log. The game was not restarted in between, but the win and the mark of the move are both flags in the save.
- Off-line, 266 seeds with random options, solo and two players: 259 filled and can be won. The other 7 stopped with the "Turn off a shuffle option" message, as they had more items than filler to replace.

**The rest (the user, 2026-12-27):** passed. With `each_character`, "Progressive Y'shtola Mastery Rank (Lid)" gives the skill to Lid only.

## Round 221 (the user, 2026-12-23: the Seed tab; built: mod 1.1.6 build 76eb66f0, apworld unchanged, d50d7072)

**Built:** the Seed tab had the same gaps as the welcome window.
- The "Locations" rows also name the Arena with its ranks, the Chamber of Arms, merchant ships, Aileen's forge and shops.
- New rows: "Shuffled", "In their usual places" and "Extras" (DeathLink and the music, with their modes). A row with nothing to say is left out.
- The window and the tab take their lists from the same functions (`state.seedShuffles`, `state.seedOptionalChecks`, `state.seedExtras`), so a new option goes in one place.
- A row is one line on the screen, so a long list goes over several rows, each with its prefix (`state.addPageRows`). A row holds at most 89 characters, the length of the longest "Locations" row before.

**Results (the user, 2026-12-23, mod 76eb66f0):** passed, every check. No row is cut off, and the Extras row follows `/deathlink`.

## Round 220 (the user, 2026-12-23: the welcome window; built: mod 1.1.6 build 748b69b1, apworld unchanged, d50d7072)

**Built:** the welcome window had nothing new since round 155, so it left out much of what a seed can turn on. It needs no new seed, as the client sent all of this already.
- "Shuffled" and "In their usual places" list party skills, Vision awakenings and Mastery Ranks too, with "chaos", "mixed chaos" or "each character" after them. The airship and the Chocobo are listed when they are items.
- Mixed chaos has no line of its own from the client. The mod knows it by the deal: only mixed chaos gives a character a skill that is on no character's own list.
- Shops say "(no restock)" with `restock_shop` off.
- An "Extras" line names DeathLink with its mode, and the shuffled music with its mode. It is left out when both are off.
- The goal's second line is "You need ...", not "The tower's top needs ..." (the user's wording).

**Results (the user, 2026-12-23, mod 76eb66f0):** passed, every check. The window fits the screen with most options on.

## Round 219 (2026-12-23: Umbra, and the story's music; built: mod 1.1.6 build 33c2a3d7, apworld build e83757eb, pack build b53dc141)

`main` moved to 1.1.6: v1.1.5 was released on 2026-12-22 from dddadbe, before this round.

**Built (the user's requests, ideas 76 and 77):**
- Umbra (group 9049) is a boss location in the Wandering Lands, with a Crystal Fragment. How: [bosses.md](bosses.md), round 219.
- The Cave of Waters plays Luka's song. Its map row has the song only below story 3040, and an open start is at 8000.
- Leviathan's fight plays his song. His group is the only one with `isForceContinueBGM` on, so the fight kept Lake Dorr's music. In the story, the scene before the fight has already started the song, and the mod skips that scene.
- `music_shuffle` still wins: with it on, the Cave of Waters and Leviathan's fight play their shuffled tracks. Until now a shuffled track for Leviathan was never heard.

The leftover tutorial scenes (idea 78) are not in this round, as the user wanted no more to test before the release.

**The user's logic change (2026-12-23, commit 9cf2b15, apworld build d50d7072, pack build f1aaa09a):** the Forest Path's North Woods (3271, chest 1 and a shard) and all of the Wandering Lands (3272, Umbra too) also ask for Tellus in the Forest Path (9048).

**Results (the user, 2026-12-23, mod 33c2a3d7, apworld d50d7072, pack f1aaa09a):** passed so far.
- Umbra stands at Archwitch Fina's spot, the fight starts, and the win sends both checks.
- The Cave of Waters plays Luka's song. Leviathan's fight plays his own, and Lake Dorr's music comes back after it.
- Both of Leviathan's cues play. The loop, the default, is the right one.
- The tracker pack: its build in the title bar, the map following the player, the continent unlocks' colors and names, the counters, the pins of bosses, side quests, shops and Umbra, the received items lighting up, and the Items tab fitting the screen.

**The rest (the user, 2026-12-23, mod 4ce0630a):** passed.
- Umbra is there again after a loss, or after leaving the map before the fight. He is not there on a seed made before this build.
- A save that is not a seed's has the game's own music. With `music_shuffle` on, both places play a shuffled track.
- How hard he is stays open, as the user had the scaling turned down. The user wants him in the highest tier: he is close to the last story boss before the Crystal Tower, and very hard in the base game. He is in it (D, level 50).

**His difficulty (the user, 2026-12-27):** in line with the other bosses. He stays in tier D.

## Round 218 (2026-12-22: PR #4 by SoriiOnABudget merged; built: mod 1.1.5 build d768d986, apworld build fa2ecaa3)

**Merged:** the PopTracker maps, pins, counters and hint marks (idea 47), Chloe's weapon event as "Quest: Chloe's Weapon" (`quest:100`), and Dabih, the Bow's pedestal, as a Chamber of Arms location. The PR's own notes called this round 215.

**Fixed on top:**
- The mod took Chloe's Ancient Bow out of every seed with the side quests on, and the Artemis Bow with the Chamber of Arms on, also in seeds made before the check existed. The client now writes `cfg chloe` from the server's own location list, and without it both rewards stay the game's.
- Dabih had no rule of his own. The dump gives him ice and light as weaknesses, in both forms.
- The pack had no source for the Ancient Bow, so its logic never showed Dabih. A side quest is a source now.

Not tested in game yet: the checks are in [playtesting.md](playtesting.md).

**Results (the user, 2026-12-23, mod 4ce0630a, apworld 3e0ad6c8):** passed: Chloe's event gives the Archipelago item and sends `quest:100`, no Ancient Bow comes with it, and Dabih's pedestal starts the fight and sends `boss:9952`. His difficulty and an older seed are still open.

**An older seed (the user, 2026-12-27):** passed. Chloe gives the real Ancient Bow, and no `quest:100` check goes out. Only Dabih's difficulty is open.

## Round 217 (the user, 2026-12-21: no Lazarov on the balcony; built: mod 1.1.5 build 1513238c, apworld unchanged, f1ee6044)

**Results (the user, on mod build 9f8071e0, a finished seed's save):**
- Lazarov was not on Zoldaad Castle's balcony. The log on arrival: `story boss: map 5100 group 9029 flag 1263 (won true)`. A tester had reported the same.
- The Emperor was there and was fought.
- `ap_out.txt` shows when the wins went out: Lazarov after the Arena's first rank, Archwitch Fina after the second, Guardian after the final battle. None of the three was fought.

**Cause and fix:** the game turns on flag 1250 + N when achievement N unlocks, and 14 story bosses had their win flags there. They have flags of their own now ([bosses.md](bosses.md), section 4b). v1.0.0 and every release up to v1.1.4 have the bug.

**Results on the fix (the user, 2026-12-22, mod build 1513238c, the same seed): passed.**
- `boss flags: moved 1250 1254 1257 1260; on but not trusted 1263 1264`. Ignis, Alluvion, Dante and Behemoth kept their wins.
- Lazarov (9029, flag 1963) stood on the balcony, was fought, and read as won. So did Archwitch Fina (9037, flag 1964) in the Battlefield. Neither check went out again.
- The Emperor (9027), Guardian (9904), Adrastea (9016) and Tellus (9038) were fought and won too. The Emperor's and Guardian's checks had gone out before, but the save loaded was from before those wins.
- Round 216's boss lines work: `check boss:9038 (map 3200, a battle just won, boss rows for map 3200)`, and the same for 9016.
- Round 216's level cap works. At cap 30 with the party at 67, enemies stood at 29 to 30 and bosses at 28 to 30, `held since party level 29` (bosses 27). At party level 68 the numbers were the same. Casual and Normal both kept the cap, with custom scaling on and then off. With scaling off, enemies had the game's own numbers.
- No `extras: failed at` line in the session.
- The session ran four hours, much of it idle. The Lua heap went up and down between 10 and 23 MB with no growth, and the tick stayed at about 12.6 ms (idea 66).
- Not covered: a second load of the save, and an Arena rank cleared on a fresh seed.

## Round 212, with what was left of rounds 204 and 206 (the user, 2026-12-16, on the laptop: mixed chaos, idea 28; built: mod 1.1.3 build 7886577e, apworld build 73906f07)

Passed, every check but one, which goes to the testers. UE4SS v3.0.1 Beta, a Gronoa start on foot with `mastery_rank_checks: any_character`. The log had no errors from the mod, and no check was sent twice.
- **A character can learn a passive.** `ffrap_skills give` put Haste Opener on a member, and the next battle started with Haste. So a battle does read `passiveSkillIdList`, as the game's code said.
- Characters used Visions' actives, and Visions used the members' skills. Passives in active slots, and the other way, looked right and worked. A signature move worked on another Vision.
- A Mastery Rank named and taught a skill dealt to it from the other pools.
- After a save and a load, each learned skill was still there once. Universal Tracker's logic was right.
- Round 206, `any_character`: the checks and items have no member's name, and a rank's check went out once.
- Round 204: from Gronoa with no Airship, no tier B or C boss and no party skill past level 10 was in logic, and Odin's Shadow came in only with Lux.
- Left for the testers: the effect of a passive that came as an item, and whether a menu lists it. The log has one put on (Archwitch Fina: Heroic Nature).
- The log lists a skill `5` on Sakura. It is the game's own: her row in `DT_InitGameSaveData` has it.

## Round 211 (the user, 2026-12-16: chaos for Mastery Ranks, idea 28; built: mod 1.1.3 build b6034d00, apworld build ebce8b47)

Passed, every check, with `each_character`. The log had no errors.
- The Mastery Bonuses list names the dealt skills, and each lights up once its item arrives.
- The abilities menu offers a dealt skill with its Vision on or off. A dealt active and a dealt passive both worked in battle.
- Ranks past the cutoff keep the Vision's own skills, and Universal Tracker opens the seed with the rank checks in logic as before.
- A Master Skill in a chaos seed was not tried. Round 205 showed that it reads the same rows live, so it should give the dealt skills.

## Round 210 (the user, 2026-12-16: each member's own skills in the abilities menu, idea 28; built: mod 1.1.3 build 10f3e2fb, apworld unchanged, d8d364ab)

Passed, every check, with `each_character`.
- The abilities menu lists the Mastery Rank skills of the member it is on, and only theirs. The list changes with the member, so `ExecuteUnitActionUpdate` does make the open menu build its list again.
- A skill stays in the list with its Vision off everyone, can be equipped, and works in battle. The member keeps it when another member puts the Vision on.
- The menu is as smooth as before.

## Rounds 206, 208 and 209 (the user, 2026-12-15, on the laptop: Mastery Ranks, faster checks and the awakening checks' lines, idea 28; built: mod 1.1.3 build 4df92025, apworld unchanged, d8d364ab)

Passed but for one bug ("Everything else went perfectly and it was a super fun way to play"), on UE4SS v3.0.1 Beta, with `each_character`. The log had no errors.
- Round 209: each awakening's check is beside its stars, fits, follows the Vision and lights up once awakened.
- Round 208: the bigger locks, the logo in the Level Up window, and the checks going out at once. The game ran as smoothly as before.
- Round 206: Universal Tracker's logic, and a save that isn't the seed's. `any_character` is still to be tested.

The bug: the abilities a member could equip made no sense. One member could equip Guard, the next could equip Guard and Chakra, and so could the one after. With the Visions taken off, nobody could equip them.
- The abilities menu builds a member's list from every owned Vision's Mastery Rank rows, worn or not, at that member's MRP. The rows are shared by the party.
- Since round 206 the rows held the items of whoever wears each Vision. So everyone saw the wearer's skills, and a Vision nobody wore had none.
- The game's own rule is what the user asked for: a skill learned from a Vision can be equipped without it, for AP.

## Round 207, second build (the user, 2026-12-15: the Mastery Bonuses list, idea 28; built: mod 1.1.3 build 52cc031d, apworld unchanged, d8d364ab)

Passed ("Oh that is awesome, nice job!"), on UE4SS v4.0.0. The log had no errors.
- The freeze is gone: the list opened each time. Loading the icon and the names on the tick was the fix.
- The lines were there as the window opened, with no flicker and no "AP+0", so the game keeps a +0 stat as a row and both hooks run. The log's draws took 1 to 8 ms, most of them 3.
- 15 rows fit. The items, colors, lit and dim lines were right, and changed with the member.
- The battle result (Mastery Rank Up) shows the same lines, with New on the checks just reached.
- The moogle's screen, the members' AP and their stats were as before.

The user's asks, for round 208:
- The lock icon a little bigger. It was about 8 pixels high in a 26 pixel slot, as its texture is mostly empty.
- The Archipelago logo for the shuffled party skills and awakenings too, to be consistent.
- The checks out faster, for awakenings too. In the log the player was back on the field at 17:16:22, the checks went out at 17:16:29, and their items came a second later.

## Round 207, first build (the user, 2026-12-15: the Mastery Bonuses list, idea 28; built: mod 1.1.3 build c814cf61, apworld unchanged, d8d364ab)

Failed, on UE4SS v4.0.0: opening a Vision's skill menu froze the game. There was no crash report and no error in the log, and it had to be closed from the Task Manager.
- The build check passed: the log had the build and both hooks registered.
- `ap_trace.txt` had 12 `mastery list` lines and 11 `mastery list done`. The first 11 draws had nothing to show. The 12th, the first with rows, never ended.
- That draw loaded the lock icon (and could load the passive skills' string table) with `LoadAsset_Blocking`, from a hook on a Blueprint function.
- UE4SS's source (`LuaMod.cpp` at 30afe5ff): `script_hook` holds `m_thread_actions_mutex` while the Lua callback runs, and the StaticConstructObject callback takes the same mutex on whichever thread makes the object. The game thread waits for the load, and the loading thread waits for the mutex.
- The freeze fits this in each detail, but no stack was taken, so the next build's test is the proof.

Fixed in build 52cc031d: the icon and the names are loaded on the tick (`mastery_list.Prepare`), `LoadObject` loads nothing while `G.inScriptHook` is set, and the trace marks each kind of line.

## Round 206 (the user, 2026-12-15: Mastery Ranks shuffled, idea 28; built: mod 1.1.3 build 4444f742, apworld build d8d364ab)

Passed so far, on a seed with `each_character` and the cutoff at 7. The log had no errors.
- A rank reached sent the check of the member who reached it (`check rank:13100:1:1004`), and gave no skill.
- An item's skill worked at once, at any rank, and showed at MR 0 in the Mastery Bonuses list.
- Rank 3's MRP for one member sent that member's checks and no one else's.
- Rank 9, past the cutoff, gave its skill and the Master Skill. With the Vision off, the Master Skill still gave the member's received rank skills.
- A Vision moved from Lid to Fina: Guard, Lid's item, stayed in Fina's skill list in the menu until the next battle. It was not there in the battle, and it was gone from the menu after it. The game makes the menu's list as the Vision is put on, before the fast tick writes the rows for the new wearer. The user: functionally everything works.

The user's asks, for round 207:
- Each rank's check in the Mastery Bonuses list, with the scouted item, its owner and its color, as the Level Up window has them, and as instant.
- The received skills easier to see there: a line for the scout and one for the skill, each lit or dim by whether it has been reached or received.

Not tested yet: Universal Tracker, a save that isn't the seed's, and `any_character`.

## Round 205 (the user, 2026-12-15: the Mastery Rank probe, idea 28; built: mod 1.1.3 build 19353ae2, apworld unchanged, 663f4af4)

Passed ("everything went exactly as expected"), on UE4SS v4.0.0, a new game with Camille received in play and Lid (1004) in place of Rain. The log had no errors.
- With 394 MRP written, the next battle took Camille to rank 5 with Lid, and Blade Dance came with it.
- Rank 5's slot cleared: Blade Dance was gone and the rank stayed at 5. Nothing had to be loaded again. Lid's open "all abilities" menu still listed it until he left it, Camille's mastery window did not, and the battle did not have it.
- Rank 7's slot cleared before it was reached: the rank-up to 7 showed with no skill, and nothing broke.
- Blade Dance written into rank 0: a member with no MRP had it in battle. Camille's Mastery Bonuses list showed "Blade Dance, MR 0" lit, with the ranks' own skills below it and no line for a cleared rank.
- `reset` gave the skills back.
- Rank 9 gave Spirit of Camille (1303300), which goes into `equipSkillList`. With it on and Camille off, Lid still had the rank skills. Clearing rank 5 then took Blade Dance away, so the Master Skill reads the same rows live.

**What it means:** an item's skill can sit in rank 0 and work at any rank, as an awakening's does without the stars (round 202). The rows can follow a Vision's wearer. A Master Skill is a second user of the same rows, so one of the two must go first: round 206 gives the rows to the wearer.

## Round 204 (the user, 2026-12-15: every star drawn, and logic that counts continents in reach, idea 28; built: mod 1.1.3 build 7244e689, apworld build 663f4af4)

The star checks passed ("the star stuff looks good now"), all six ticked: both builds in the log and no `star row not drawn` line, two blue stars for a Vision with two items in, the same stars on the list cards, the Awakening Level tab's lines, the moogle's prices, and smooth menus. The two logic checks (continents in reach, Odin's Shadow behind Lux) wait for a later run and stay in `docs/playtesting.md`.

## Round 203 (the user, 2026-12-15: the stars show what's awakened and what's received, idea 28; built: mod 1.1.3 build 7b3ca2f5, apworld build 793c1113)

Partly passed ("The stars look great!"). A Gronoa start on foot, on UE4SS v4.0.0. The builds, the star's animation at the moogle and another save's stars (no blue ones) were ticked. Screenshots and the log showed three star problems:
- The line above the unawakened skills had no first star, and showed the other two gray.
- The cards in the Equipment list and the moogle's list kept the game's gold star, whatever the Vision had.
- Camille, with two awakenings received, had one blue star. Her second was gold in the Equipment menu and gray at the moogle.

The causes, from the dump and the log (`star row not drawn: ... attempt to call a TrivialObject value (method 'GetVisibility')`):
- `WBP_DirectionGridPanel` puts a spacer between two stars, so its second child has no `Image_Star`. The error ended the row there, and only star 1 was ever drawn. UE4SS v4 gives a `TrivialObject` for a property the class does not have. The test's fake row had no spacers.
- A card (`WBP_VisionPanel_C`) calls its star row's `SetLevel` and gives it no Vision. The Vision's view model is on the card.
- Found on the way: the moogle's cards had the price of an awakening past the received ones (a Magicite, green, for a Vision with no star), as the list is made before the fast tick puts the game's levels back.

Two logic problems:
- Four unlocks and no Airship, on a continent with no port or bridge, put bosses in logic that the party could not beat. The tiers counted unlocks, not continents the player can get to.
- World Map: Odin's Shadow was in logic before Lux. He stands on her plateau (16685, -17063, z 1329).

**Fix, round 204:** `awakening.Stars` skips the spacers, takes a card's Vision from the widgets around the row, and leaves the stars past a level's own gray where it hid them. The cards' prices are read again as the moogle's screen opens (`SyncUpGradeCost`). `boss_logic.reaches_continents` counts the continents in reach, for boss tiers and party skill levels. Odin's Shadow and Bahamut are past Lux (`FAR_SIDE`).

## Round 202 (the user, 2026-12-15: an awakening's item works without the stars, idea 28; built: mod 1.1.3 build 51e16bdd, apworld build 793c1113)

Passed, every check ticked ("this all seems to work functionally now"). The round 201 seed, on UE4SS v4.0.0; the log showed both builds and `awakening: 507 slots written (the seed's)`.
- The moogle's screen was seen each time it opened and closed (`3 fields written`, then 6 with Noctis's items in).
- Amelia (13017), her level 1 item already in, took one star from one Magicite Shard: `check awaken:13017:1`. Noctis (13128) got all three of his items and then his third star: `check awaken:13128:3`.
- The problem: the stars did not match from menu to menu. The game's star count (`CPP_VM_Vision:GetAwakeningLevel`) is the highest level whose `masteryPoint` is met, not the save's `awakeningPoint`. A received level has `masteryPoint` 0 outside the moogle's screen, so it counted as a star in the menus and not at the moogle. The user asked for something to tell "you've done" from "you've received".
- Found in the log: fast ticks of 24 ms until the first dialog of the session. The pop-up hooks looked for `WBP_DialogBox_C` on every fast tick, and a `StaticFindObject` that finds nothing costs about 7 ms. The time was logged as `fast: moogle`, the last step with a name.

**Fix, round 203:** the mod draws the stars itself. Every menu uses one widget for a row of stars (`WBP_VisionAwakeningLevel_C`, three `WBP_VisionAwakeningLevelEntry_C`), so one pass on the fast tick covers them all: gold from the save, and a small blue star (`Assets/star_received.png`) for a received item. The pop-up hooks are looked for once in 10 fast ticks, and have their own name in the log.

## Round 201 (the user, 2026-12-14: Vision awakening chaos, idea 28; built: mod 1.1.3 build 6df608c4, apworld build fb55a09a)

Mostly passed ("the shuffled chaotic skills are there and working well"). A new seed on UE4SS v4.0.0 with `shuffle_vision_awakening: chaos`; the log showed both builds and `awakening: 504 slots written (the seed's)`.
- The unawakened kits are dealt, kinds kept. Amelia's showed Cure, Deprotect, Bio, Magic Defense +20% and Dual Guns (pinned); her level 1 row held Protect, Blizzard Surge, Death, Water, Fulminating Spells and Water's Protection.
- The stand-in is the dealt kit's first active: Cure in Amelia's locked rows, Aero Surge in Noctis's.
- Noctis (13128), awakened twice at the moogle with no item: two stars, `check awaken:13128:1` and `:2` (both as the screen closed), and each awakened row showed only the stand-in.
- The problem: Amelia (13017) got `Progressive Amelia Awakening` with no stars. Her level 1 row showed its dealt skills, but locked, as the game does for a level above the stars. The user expected the item alone to make them usable.
- Not tested: another save's rows, and a dealt skill from an awakened row in battle.

**Fix, round 202 (the user's call):** an awakening's item alone switches its skills on. A received row gets `masteryPoint` 0, which round 197 showed turns a level on with no stars. The moogle raises the stars to the next row's `masteryPoint` (round 198), so while its screen (`WBP_VisionUpgradeLayout_C`) is open every row has the game's value again, and the fast tick runs the gate as the screen opens and closes. The logic no longer asks for Magicite for a shuffled awakening's skills.

## Round 200 (the user, 2026-12-14: Vision awakening, vanilla, with a stand-in skill, idea 28; built: mod 1.1.3 build dcf193a1, apworld build 659007f7)

Passed ("it works great now"). The round 199 seed, on UE4SS v4.0.0; the log showed both builds and `awakening: 345 slots written (the seed's)`.
- Lightning (13125) took one star per awakening at the moogle, and the stars stayed: `check awaken:13125:1`, then `:2` fifteen seconds later, each alone.
- `Progressive Lightning Awakening` wrote her row back (`item 34 awaken 131250 x1: ok (6 slots written)`). Other Visions' items did the same.
- A Vision received mid-round (13105) sent its own `check awaken:13105:1`.
- Another save put the game's rows back (`awakening: 333 slots written (the game's)`).
- The screen still opens with `the game says closable is false` and turns true once there is something to awaken; the mod answers true both times.
- Not reported: how the stand-in looks in battle when a Vision has the stars but not the item (the skill may show twice).

## Round 199 (the user, 2026-12-14: Vision awakening, vanilla, with the game's stars, idea 28; built: mod 1.1.3 build 4ff7a165, apworld build b71be65c)

A new seed on UE4SS v4.0.0. The log showed both builds and `awakening: 360 slots written (the seed's)`, and each Progressive awakening received wrote its row back (`item 5 awaken 130450 x1: ok (6 slots written)`).
- Lightning's details showed the one-star to three-star sections empty, as planned.
- One Magicite Shard at the moogle lit Lightning's one-star line, then nothing: no `check awaken:13125:1`, and after leaving the screen the star was gone. The screen offered no further awakening, but Accept still asked to spend a Shard to awaken her again.
- Why (read off-line from `WBP_VisionUpgradeDetailLayout`'s code): the screen finds the next awakening from the skills in the next row (`GetListIndexByNextAwakeningAbility`, `IsMaxAwakeningLevel`). With all three rows empty, the game saw nothing left to awaken: the log has `vision screen: the game says closable is false` as the screen opened. The mod answers true there (round 48, to keep the screen closable), which let the screen run an awakening the game had no row for, so no star was saved.

**Fix, round 200:** an un-received row is never left empty. Slot 1 keeps a copy of the Vision's first unawakened active skill as a stand-in (every Vision has one), and the other slots are cleared.

## Round 198 (the user, 2026-12-14: Vision awakening, vanilla, idea 28; built: mod 1.1.3 build 37903158, apworld build 0b746d75)

Stopped at the first awakening. A new seed on UE4SS v4.0.0 with `shuffle_vision_awakening: vanilla`; the log showed both builds and `awakening: 78 rows written (the seed's)`.
- One Magicite Shard at the moogle took Firion (13101) from no stars to three. All three checks went out in the same second (`awaken:13101:1` to `:3`), and all three levels' skills worked, with no awakening item received.
- Why: the gate wrote `masteryPoint` 4 to switch a level off. The moogle raises `awakeningPoint` to the next row's `masteryPoint`, not by one, so Firion's went from 0 to 4, past every row. The moogle and the stars read the same field the gate used as a switch.

**Decided with the user:** an awakening's check needs the stars (Magicite turned in at the moogle), as the game gives them. Its skills need its item too: a level whose item has not arrived has its row cleared, and the game grays out the levels above the stars as it always does. A cleared row shows empty, not grayed, which is fine.

## Round 197 (the user, 2026-12-14: the Vision awakening probe, idea 28; built: mod 1.1.3 build 36beef41, apworld build 3f837b4a)

All passed, ticked on the checklist. A new seed on UE4SS v4.0.0, with V Ayaka (13051), worn by Rain, and W Amelia (13017).
- The log showed both builds. `ffrap_awake` listed the owned Visions (`13017=0, 13051=0`), what each member wears (`-1` for none), and the rows as the dump has them.
- On: `mastery 13051 1 0` gave unawakened Ayaka her level 1 skills, in the menu and in battle. The `level` fallback was not needed.
- Off: with `awakeningPoint` 1 set by `point`, `mastery 13051 1 4` took the level 1 skills away again.
- The moogle with level 2's row changed (`mastery 13051 2 0`): the screen opened and showed the levels as before, took the Magicite Shard, and the awakening went up.
- Skills written into Ayaka's level 0 row worked in battle: Amelia's Rapid Fire (414200) in slot 1, Rain's Tackle (401080) used by another member, and Magic Attack +30% (1275) as a passive in the empty slot 8.
- The changed skills followed Ayaka to another member and back, and stayed through map changes. `reset` put the game's skills back.

**What it means:** one integer per row switches an awakening level on (`masteryPoint` 0) or off (4), with no array writes. Any active skill, a Vision's or a member's, works in a Vision's slot, and a passive works in an empty one. Vanilla and chaos can be built on these. The user's ask after it: a mixed chaos mode that deals party and Vision skills together.

## Round 196 (the user, 2026-12-14: the music shuffle merged and cut down, idea 9; built: mod 1.1.2 build f19e2e31, apworld build 3f837b4a)

All passed, ticked on the checklist:
- The log showed both builds.
- `per_track`: map and battle pools shuffled, no `write failed` lines; a track played the same new track wherever it played, and battles only got battle themes.
- `every_area`: a new roll on each area, new music going back and forth, no stutter.
- One of the user's own saves got the game's music back, and the seed's save got the shuffle back.
- `off`: no `music:` lines.
- UE4SS v3.0.1: the per_track checks passed too.
- Party skills in the same seed: level-ups sent their checks, and the Level Up window showed the scouted rewards.

**What it means:** the music shuffle ships in 1.1.2. Still open in idea 9: the in-game menu to roll again, and whether event cues stay in the map pool.

## Round 195 (a contributor, 2026-12-14: music_shuffle every_area, idea 9; built: mod 1.1.0 build e2780985, apworld 86efb454)

**Built:** `music_shuffle` as a choice (off, per_track, every_area), a new roll each area entered in every_area mode, and table writes only when something changed.

**Results (the contributor, 2026-12-14, a new every_area seed):**
- "It works! No stutter either." The log shows `mode every_area`, then `area 2110 entered: new roll 1`, `area 1000 ... roll 2`, `area 2102 ... roll 3`, `area 1000 ... roll 4`, and the music changed each time.
- The first pass, after loading, took 115 ms once. A new roll's passes took 20 to 22 ms, on entering an area only.

**What it means:** the music shuffle is done (idea 9). Left for later: the in-game menu to roll again, and whether event and battle cues found in map rows should stay in the map pool.

## Round 194 (a contributor, 2026-12-14: the music shuffle, second try, idea 9; built: mod 1.1.0 build f3a75b16, apworld unchanged, 1c8c5700)

**Built:** the row struct taken by name from `/Script/mucha`, arrays of structs walked, and what the sound manager plays logged when it changes.

**Results (the contributor, 2026-12-14, the round 193 seed):**
- "It works now." The music changed in game.
- Found: `bgmList[].CueName` (text) in the 13 map tables, 56 tracks; `bgmCueName` in the battle groups, 29 tracks. Also found `battleFinishTransition.transitionPlayBGM` and `overrideTransitionCueName`, both empty in every row (0 tracks). 1012 values written.
- `_MAP_BGM_DATA` is `StrProperty Condition, StrProperty CueName`. A map lists more than one cue, each with a condition (the world map has three). Cue names look like `BGM_PP_TOWN_VILLAGE`. The map pool also holds event cues such as `BGM_PP_EVENT_EMERGENCY`, because some map rows list them.
- `CPP_SoundManager.PlayBGM(CueName: Str, Parameter: PLAY_BGM_PARAMETER)`; `GetCurrentPlayBGMId` is a play handle that counts up with each new track (20, 27, 67, 86 ...), not a track id.
- Each pass took 90 to 100 ms, every 5 s: a stutter.
- The contributor's wish: going back and forth between two areas played the same music each time; they would like it to change on each area change.

**What it means:** round 195 adds the `every_area` mode (a new roll each time an area is entered), turns `music_shuffle` into a choice (off, per_track, every_area), and writes the tables only when something changed.

## Round 193 (a contributor, 2026-12-14: the music shuffle, idea 9; built: mod 1.1.0 build 94b12489, apworld 1c8c5700)

Rounds 193 to 195 are PR #2's rounds 189 to 191, numbered again when it was merged into `main` (the party skills rounds already had those numbers).

**Built:** the `music_shuffle` option, and `music.lua`, which found the tables' music fields by name and logged a probe once per game start.

**Results (the contributor, 2026-12-14, a new seed with the option on, UE4SS v4.0.0):**
- Builds 94b12489 and 1c8c5700, `music: shuffle on, seed 5564103`.
- The music did not change. `map: 13 tables, music fields: none` and `battle: 1 tables, music fields: none`. The first rows' dumps printed their names and no fields.
- The name search (55 matches for bgm, 0 for music) names the fields: `MAP_DATA.bgmList` (a struct `_MAP_BGM_DATA` per entry), `BATTLE_GROUP_DATA.bgmCueName` and `isForceContinueBGM`, `BATTLE_ENTRY_DATA.bgmCueName`, `MAP_BGM_CONTROLLE_DATA.bgmId`, `CPP_MapManager.m_BGMId`, and `CPP_SoundManager`'s `PlayBGM`, `PlayBGMWithFadeIn`, `PlayBGMWithCrossfade` and `GetCurrentPlayBGMId`.
- The probe took 1.3 s once (the name search over every object).

**What it means:** the struct a table hands back (`GetRowStruct`) reads as having no fields on UE4SS v4, so the lookup found nothing. Round 194 takes the struct of the same name from `/Script/mucha`, walks arrays of structs (`bgmList`), drops the name search, and logs what the sound manager plays each time it changes.
## Round 192 (the user, 2026-12-14: the Level Up colors and the rest of chaos mode, idea 28; built: mod 1.1.1 build 6271b384, apworld build cba5b5a0)

All passed. The log showed both builds.

- `level up: hooks registered` came once in the session, through map loads and battles.
- The Level Up window's rows were colored as soon as the list showed, and leaving the window at once left no stutter on the field. Each window logged one list line and one "scouted rows, coloured in ms" line.
- Chaos with `party_skill_items: progressive`: each Progressive skill taught the skill dealt to that member's next slot.
- Universal Tracker: the skill locations' logic looked right ("Seems right from what I can tell").

## Round 191 (the user, 2026-12-14: scouted rewards in the Level Up window, chaos party skills, idea 28; built: mod 1.1.1 build a1e641b6, apworld build cba5b5a0)

Mostly passed. The log showed both builds. The rest of the chaos checks (progressive items, Universal Tracker) carry over to round 192.

- The Level Up window showed each skill slot's scout, colored and named for the receiving slot. Levels reached in the battle were marked New, rows past the cutoff kept their skill, and no member learned a skill that hadn't been received.
- The colors came in one row at a time each time the window opened, and leaving the window early left them loading in the background, with the field stuttering tick by tick. The user asked for it to be instant, like the other scouts. The log showed why it was so slow: `level up: hooks registered` came 12 times in the session (after map loads and battles), and every copy of each hook ran. Each list was filled 12 times and each row was queued 12 times ("156 scouted rows" for Lasswell's 13 slots). The fast tick's coloring then cost 50 to 70 ms a tick (`fast: level up 87x 1950 ms`). Fixed in round 192: the hooks are registered once, and each row is colored in its entry's hook as the list is built.
- Chaos mode: skills that started on another member showed on the member named in the item and worked ("Rain: Gentleman's Gambit", "Fina: Blighted Gloom", "Lid: Absolving Hailstorm", "Rain: Drain"). No member showed a skill that hadn't been received.

## Round 190 (the user, 2026-12-14: skills in the Level Up window, finer level logic, two probes, idea 28; built: mod 1.1.1 build 607e19a5, apworld build bb272613)

All passed. The log showed both builds and `skills: 107 level table slots written (the seed's)`. Skill checks went out at level ups and joins.

- The Level Up window listed the skills received for that member, at their levels, with their Limit Bursts. The user asked for something better: show each level's scouted reward there instead, colored and prefixed with the receiving slot like the other scouts. Round 191 builds that, so the "listed once, not twice" check no longer applies.
- Probe 1 (a skill taken away after it was the last one used): the user had no Rain, so used Lasswell. `give 210010 on 1002`, a battle, then `take 210010 on 1002`. The log showed `btlCmdData` command 1 with actions `[215000]` after it, and the next battle worked. Taking a skill off does not break the battle menu.
- Probe 2 (one member using another's skill): Lasswell got Stygian Scythe (407070), Jake Mechabo Kick (404080), Fina Tackle (401080), Nichol Banishing Raid (401050) and Rain Pray (403090). "Everything worked great!" Skills tied to a member in the game's data work on any member, so chaos mode can move all of them.

## Round 189 (the user, 2026-12-14: shuffled party skills, vanilla mode, idea 28; built: mod 1.1.1 build c428e6d4, apworld build ee87a27a)

**Built:** `shuffle_party_skills` (vanilla), `party_skill_level_cutoff` (40) and `party_skill_items` (one per skill, or progressive). Each skill a member learns by level is a location, sent when the member reaches that level, and the skill is an item. Limit Bursts stay. Lid's six Mechabo quest skills are items too. `early_healing_vision` can place a starting member's healing skill. The probe is `ffrap_skills`.

**Results (the user, 2026-12-14, two seeds on UE4SS v4.0.0: one item per skill, then progressive):**
- Both builds showed in the log.
- On a new game each starting member had only their Limit Bursts, and the checks for every skill up to their level went out (`check skill:1005:405060` and the like).
- A battle with only Limit Bursts worked: the command menu, Attack and Items.
- Received skills showed in the item feed and the Abilities menu and worked in battle (`skills: learned Darkfina: Death`, Fina's Shell, Rain's Protect).
- Level ups: the Level Up screen did not list a shuffled skill, the member did not learn it, and its check went out. Level 6 to 14 sent ten checks at once.
- Archwitch Fina, received later, joined without her shuffled skills, and her checks up to her level went out.
- Received skills stayed after saving, going to the title and loading.
- A plain New Game learned skills as usual (`107 level table slots written (the game's)`).
- Progressive: Rain's first two were Fire, then Tackle. Archwitch Fina's four were Dark Pain, Drain, Syphon and Witching Hour, which brought End Witching Hour with it.
- Not run: the battle menu probe. The steps were confusing (the user): they asked to take a skill off by hand while saying the mod puts it back.

**The user's asks:**
- List received skills in the battle result's Level Up window, as the base game lists learned skills.
- Clearer probe steps.
- Every level a member can reach was in logic at once (levels 1 to 20 used boss tier A), so an item needed to go on could sit at a high level. Decided: one more continent each ten levels, and location names without the skill ("Rain Level 3"), since chaos mode moves the skills.
- Chaos mode next.

**Found off-line:** the Level Up window's list is the member's level table (`WBP_Btl_Result_UnitAbilityList.CreateAbilityList` calls `GetUnitLevelUpSkills`), with "New" on the skills of the levels just gained (`BTL_RESULT_UNIT_DATA.addSkillList`, `extraAddSkillList`). `DT_SkillData` ties 61 of the 120 shuffled skills to their member (`mimicableUnitId`, and rows named after the member, such as `フィーナ_AB小いのり` for Pray). The other 59 are spells the Visions also teach.

## Round 188 (the user, 2026-12-14: the DeathLink banner, idea 41; built: mod 1.1.0 build d29bddc0, apworld unchanged, c422c9ff)

**Built:** the battle's skill banner (`WBP_Btl_SkillMsg`) reads "DeathLink: <name>" for a DeathLink's skill, once per strike.

**Results (the user, 2026-12-14, two logs on a Dirnado start, UE4SS v4.0.0):**
- Build d29bddc0.
- **hp (50%):** `banner: DeathLink: Knockdown`, then `BP_BtlUnitAI_016GoblinGuard_C uses Knockdown as its action`, and Nichol 170 -> 85 and Rain 270 -> 135. The game then crashed in that battle while the user updated graphics drivers, which was not the mod. The banner line came 0.2 s before the cast line: the banner shows inside the enemy's turn, and the tick sees the cast after it.
- **doom:** the banner hook registered when the battle UI loaded, `Thief Boss casts Doom`, Retry greyed out, `banner: DeathLink: Doom`.
- **death:** `Footpad casts Execution`, `banner: DeathLink: Execution`, then Defend through a new value and `Defend: decided`.
- The enemies' own skills kept their names.

**What it means:** all three modes, the banner and the Retry lock work. The DeathLink feature is done. The option text and the README now say that hp_loss lands on the next enemy's turn, and they mention the banner.

## Round 187 (the user, 2026-12-14: hp_loss on the enemy's own turn, idea 41; a Dirnado start's battles, idea 72; built: mod 1.1.0 build 49cb9d82, apworld unchanged, c422c9ff)

**Built:** the hp mode writes Knockdown's row and arms the swap; the hit lands on the next enemy's own turn. A battle that ends, or a Retry, before any enemy acts passes the DeathLink on.

**Results (the user, 2026-12-14; the log was not kept):**
- Build 49cb9d82.
- `ffrap_deathlink test` in a battle at full HP: the next enemy cast Knockdown, and the loss stayed for the rest of the battle.
- A Retry before any enemy acted worked, and the DeathLink waited for the next battle.
- `ffrap_deathlink test` on the field: the next battle's second enemy cast Knockdown, not the first. It worked as expected when it came. Not seen again. The likely cause: a held DeathLink arms about 2 s into a battle (`START_TICKS`), so an enemy that acts in those first seconds goes before it. That is as designed.
- A battle won before any enemy acted passed it on to the next battle, and that battle's enemy cast it.
- A Knockdown that knocked out the whole party ended the battle with Retry greyed out, and nothing was sent.
- The next battle had its normal enemy skills.
- **Dirnado start:** saving and loading the save, without moving, made battles come. Any reload of the map fixes it.

**What it means:** hp_loss works. The user asked that a DeathLink's skill read "DeathLink: <name>" in battle (round 188). The Dirnado start is a known issue with a workaround (save and load), to fix after the feature work (idea 72).

## Round 186 (the user, 2026-12-14: Knockdown on the enemy's own turn, idea 41; built: mod 1.1.0 build 530f407b, apworld unchanged, c422c9ff)

**Built:** `ffrap_dlprobe swap <skill>` pre-hooks `CPP_BtlUnitAI.SetSkill` and `SetTargetRandom` and rewrites the skill id once, on the next enemy's turn, so the battle runs the skill as that enemy's own action.

**Results (the user, 2026-12-14, an Olderion start, map 1000):**
- Build 530f407b in the log.
- **Knockdown:** `swap: BP_BtlUnitAI_009Elemental_C's skill 500510 -> 571040` and `swap: targets picked for skill 571040`. The enemy waited for its turn and cast Knockdown on the whole party, and the damage stayed. A minute later `ffrap_dlprobe party` read Jake at 147/190 and Nichol at 130/170, about 20% each (Knockdown's own value), while the save still held 190 and 170.
- **Missile:** `swap: BP_BtlUnitAI_001Default_C's skill 500070 -> 500740`. It worked and hit only the first member (Missile has one target).
- **Olderion start:** battles came right away. The missing battles are a Dirnado start's alone.

**What it means:** the battle keeps damage from a skill an enemy uses on its own turn. Damage the mod forced in with `ActivateSkill` came back (rounds 182 to 184). Round 187 builds the hp mode on the swap.

## Round 185 (the user, 2026-12-14: Dirnado's regions and rate boxes, what schedules an enemy's skill, idea 41; built: mod 1.1.0 build 9e4d18d6, apworld unchanged, c422c9ff)

**Built:** `ffrap_encounters` also lists the rate overwrite boxes and world map regions holding the player, and the player's last arrival (`m_TransitionData`). The checklist added `ffrap_find Scheduled` and `ffrap_find Schedule` in a battle.

**Results (the user, 2026-12-14, one log, two Dirnado starts and one Olderion start):**
- Build 9e4d18d6 in the log.
- **Dirnado, before a map change:** `124 encounter boxes, marked as the player's [3101 3102], holding the player [3101 3102]; 2 rate boxes, holding the player []; 15 regions, holding the player [4000]; arrived by map -1 point -1 from -1`, manager encounter spot 0, 0, 0. A second report after walking: the same, with only box 3101. No battles.
- **After Dirnado (2060) and back:** `28 encounter boxes, marked as the player's [], holding the player [3101 3102]; 0 rate boxes`, region 4000, arrival still -1, and the manager's encounter spot was 13340, 3053, 2: a battle had come there.
- **Olderion start:** `124 encounter boxes, marked as the player's [5301], holding the player [5301]; 2 rate boxes`, region 5000, arrival -1, spot 0, 0, 0. The log ends before any battle, so whether Olderion has them is not in the log.
- **Scheduling:** `CPP_BtlUnitAI` has `SetScheduledSkill`, `GetScheduledSkill` and `m_ScheduledSkillId`; the base AI Blueprint has `SetScheduledSkillWithRandom` and `SetSkillAndTargetWithScheduledSkill`.

**What it means:** the region (4000) and the arrival (-1) are the same before and after the map change, and the two rate boxes in the list hold no one. The Olderion start has the same 124 boxes and 2 rate boxes, so if it has battles, none of these explain Dirnado. Boxes 3101 and 3102 are plain (priority 100, Dirnado's tables, like Olderion's 5301). Dumping the base AI Blueprint showed how an enemy takes its turn: its `ExecuteInner` calls `CPP_BtlUnitAI.SetSkill(id)` and then `SetTargetRandom(id)` to pick targets for that skill. Round 186 hooks those two native calls and rewrites the id on the next enemy's turn, so Knockdown runs as that enemy's own action.

## Round 184 (the user, 2026-12-14: casts whose damage stays, Dirnado's encounter state, idea 41; built: mod 1.1.0 build d420aa21, apworld unchanged, c422c9ff)

**Built:** the field HP write after Knockdown is gone (the hit and the rise are still logged); `ffrap_encounters` also reads each walker's encounter threshold and ratio, the map manager's encounter spot and the encounter sensor. The HP tests used `ffrap_dlprobe call`.

**Results (the user, 2026-12-14, one log, two new games at the foot of Dirnado):**
- Build d420aa21 in the log.
- **No cast keeps its damage.** Missile with `ActivateSkill(500740, unit1, true, true)`: came back. Knockdown with `true, false`: came back. Knockdown with `false, false`: landed at once and came back. `SetCounterSkillId(571040, ...)` returned and no counter came ("couldn't get this one to work"). So it is not the flags or the skill: damage from a skill the mod makes an enemy cast is put back by the battle, while a death (Execution) or a status (Doom) stays.
- **Dirnado: the new fields are the same on both sides.** Before the map change: `124 encounter boxes, marked as the player's [3101 3102], holding the player [3101 3102]`, walker threshold 1.67, ratio 1.0, manager encounter spot 0, 0, 0, two sensors (one shown, map and move true). After Dirnado (2060) and back: `28 encounter boxes`, and every other field the same. In the first new game battles came after the map change, as before. The box count is still the one difference.

**What it means:** hp_loss can't be a cast. What the battle does respect is the field HP at the start of a battle (round 183's Retry started at the written field HP), so the HP loss can go on the field HP between battles. That's a design change for the user to decide. On Dirnado, round 185 reads the two last things a map change can reset that the report doesn't cover: the rate overwrite boxes holding the player (Adrastea's has ratio 0 and no condition) and the world map regions holding the player (the new game spawns in Grandshelt's region 1000 before the mod moves the player into Dirnado's 4000), plus the player's last arrival (`m_TransitionData`).

## Round 183 (the user, 2026-12-12: Retry switched off, the HP loss pinned, the Dirnado start's battles, idea 41; built: mod 1.1.0 build ed2ba987, apworld unchanged, c422c9ff)

**Built:** Retry's row also gets `Type` None while a DeathLink's battle lasts; in the hp mode each member still up after the hit gets that HP written as its field HP (`SetPlayableUnitHitPoint`); `ffrap_encounters` names the encounter boxes holding the player and those marked as the player's, and `overlap` marks them.

**Results (the user, 2026-12-12, one log, two new games at the foot of Dirnado):**
- Build ed2ba987 in the log.
- **Retry: fixed.** Greyed out and nothing happens when picked; Load and Return to Title work (`Retry greyed out and switched off (ItemId -1 -> 99999, Type 2 -> 0)`). After Load, `Retry given back (ItemId 99999 -> -1, Type 0 -> 2)`, and the user's own loss kept a working Retry.
- **HP loss: the pin did not hold.** `Knockdown hit Nichol: HP 119 -> 68; field HP 119 -> 68` and `Rain: HP 270 -> 189; field HP 270 -> 189`, then 3.6 s later, in the same tick for both, `Nichol's HP rose again after the hit: 68 -> 119` and `Rain's ... 189 -> 270` ("HP came back"). After a win, the menu showed the HP the party won with, without the loss ("didn't include the 30 I should have lost"), so the battle's end wrote its own HP over the pinned field HP. Worse, the pin leaked: Nichol's first hit pinned 119, the user then lost on their own, and the Retry started the battle with Nichol at 119. A 90% hit held for the next battle wiped a low party and the battle ended on "The party has fallen" (`Defend: wait: no command menu`, then `no Defend could be sent` 20 s later).
- **Dirnado: the guess was wrong.** Before any map change `ffrap_encounters` read `124 encounter boxes, marked as the player's [3101 3102], holding the player [3101 3102]`, on a chocobo (`BP_MapUnitChocobo_Field_C`) and off it (`BP_MapUnit_Player_Field_C`), and no battle came. `overlap` had nothing to mark, and still no battles. After Dirnado (2060) and back: `28 encounter boxes, marked as the player's [3101], holding the player [3101]`, and battles came. The map rows read on, steps 133 to 267, both times.

**What it means:** Retry is done. The battle keeps the party's HP in a copy of its own that neither the field HP nor a skill cast with `ActivateSkill(..., true, true)` changes; it shows the hit, then puts its own HP back at the next action. Execution's deaths stay because death is a state, not HP. The pin is dropped. Round 184 asks whether another way to cast (other `ActivateSkill` flags, or a counter) changes the battle's own HP. On Dirnado, the boxes are fine; the 124 boxes before the map change (28 after) say the start's map load still holds the levels around the new game's first spot, near Grandshelt. Round 184 reads the walkers' encounter threshold and ratio, the map manager's encounter fields and the encounter sensor, before and after a map change.

## Round 182 (the user, 2026-12-12: the three DeathLink modes, idea 41; built: mod 1.1.0 build 12c9a2ee, apworld build c422c9ff)

**Built:** `death_link_mode` (death, doom, hp_loss) and `death_link_hp_loss`, each an enemy casting one of the game's skills (Execution, Doom, Knockdown at the seed's percent), and the Retry lock as a lease that also puts Knockdown's row back.

**Results (the user, 2026-12-12, four logs: death, hp 30, hp 90, and a doom test on a Dirnado start; the full doom test's log was not saved):**
- Builds 12c9a2ee and c422c9ff in the logs.
- No random battles happen only on a new game started at the foot of Dirnado (round 181's log was one too), and a map change ends it. In the Dirnado log the start moved the player to 13190, 3210, and the pawn read `BP_MapUnitChocobo_Field_C` after the move; the user went into map 2060 and out again, and battles came. Starts at Lanzelt and Olderion had battles. Off-line (`Wld_04Dir_GD`): the start lies in encounter boxes 3101 and 3102, and each box keeps `m_IsOverlap` from its own overlap events.
- death: every check passed. Defend was decided after an Attack, a one-target Skill (`write actionId <skill> -> 400010`), a Skill on all enemies (`the last command has another shape`), a Potion (`write CommandId 7 -> 1`, `write isUseItem true -> false`), and with no command yet in the battle (a new value). Loading from the game over screen gave Retry back, and a loss of the user's own kept Retry. **Retry was greyed out but could still be picked** ("It is grayed out but I can choose it still").
- doom: every check passed. One cast dooms the party, each member falls after three of their own turns, the last one ends the battle on "The party has fallen" with Retry greyed out, and a win before the countdown ends costs nothing more (`Retry given back`). Nothing cures Doom; gear such as the Safety Bit prevents it ("which is okay").
- hp: Knockdown hit for 30% and 90% of max HP, so the battle reads its row at the cast. **The HP came back when each member's turn came up**, unless the hit knocked them out. A hit on a low party knocked everyone out and ended the battle with Retry greyed out, nothing sent. A party that lived through it got the battle back about 21 s after the cast (`the party lived through Knockdown`, `skill 571040 back to magnification 20, accuracy 100`), and a loss of the user's own after that kept Retry and was sent. Held off a battle, the message said the party loses 90% HP in the next battle, and Knockdown came at its start.
- A wipe of the user's own was sent once per battle (two sends for two battles with a Retry between).

**What it means:** Retry needs more than the grey: the dialog's `PressCommand` switches on the row's `Type` and never asks whether the entry is enabled. The hp mode's damage comes back like the PR's memory writes did, so something restores HP at a member's turn. The Dirnado start puts the player inside encounter boxes in a way that leaves them unmarked until a map change. Round 183 builds a fix for Retry, a fix to try for the HP, and a probe with a fix to try for the boxes.

## Round 181 (the user, 2026-12-11: DeathLink's Defend after any command, and Retry greyed out after a DeathLink loss, idea 41; built: mod 1.1.0 build c19079ed, apworld build c8ad7e20)

**Built:** Defend after any command (a new decided value when the battle's last one has another shape, or none), and the Retry row's `ItemId` set to 99999 while a DeathLink's battle lasts, so the game over menu greys Retry out (after the user's talk with a contributor: with Retry, a DeathLink cost only the battle's time).

**Results (the user, 2026-12-11, mod c19079ed, apworld c8ad7e20):** "now battles don't trigger". The log is a new game at the foot of Dirnado (17:06:21) and about a minute of walking on the world map, then the game closed. The settings applied as usual (`encounters on, encounterrate x3.0`, 84 map rows), with no Lua error, no battle, no `deathlink:` line after the start, and no console command. Nothing in the build touches encounters, so the cause is open: round 182 asks for `ffrap_encounters` where no battle comes. None of the DeathLink checks ran; they move to round 182.

**Then (the user, from testers' feedback):** three DeathLink modes with yaml options: death (Execution, the round 180 build), Doom, and a loss of a share of HP (30% by default). Built in round 182.

## Round 180 (the user, 2026-12-11: the DeathLink build, and a probe of a Defend after a Skill or Item, idea 41; built: mod 1.1.0 build b5c6e8f6, apworld build 03d8d770)

**Built:** the PR's DeathLink with the game's own kill (Execution, then Defend through `m_pCmdValue`), DeathLinks off a battle held for the next one, and the review fixes. The probe added `ffrap_dlprobe values`, `defend keep|skill` and `arrays` (round 180 in IDEAS.md idea 41).

**Results (the user, 2026-12-11, UE4SS v4.0.0, a new seed's game on map 1000, Fina and Lasswell against Earth and Red Elementals, enemies at level 1 by `ffrap_scale`):**
- Builds b5c6e8f6 and 03d8d770 in the logs; `deathlink: on`.
- After an Attack (Rain's `402010` on uid 2): Execution, then `Defend: decided` with four writes (action, actor, target, key), and "The party has fallen". Retry was seen as a new battle.
- Held off a battle: the screen said the party falls in the next battle. In it, Execution came about 2 s in, then `Defend: no: no command decided in this game yet`. The user: "Execution yes, but then nothing happens" (the player is left to pick a command). The handler is new each battle (its path changes: `CPP_BtlDelEventCmd_2147447200`, then `_2147443735`), and so is `m_pCmdValue`, so a held DeathLink always lands before any command of its battle.
- The first test of the first game was refused too: its last value had no action key (`action 403010 by 0 on [3] ... parent 0:-1; keys []`).
- `values`: in each battle, `m_pCmdValue` is the last decided command (a value under `/Engine/Transient`), and `m_pMimicCommand` an empty value of the handler's own; `m_MimicRepeatCmds` is empty, and those two are the only live values. No older value is left to reuse. In a battle before any command, `m_pCmdValue` is none.
- After a Skill (Rain's `220050` on uid 2, keys `[1:1,1:220050]`): `defend keep` (data only) and `defend skill` (also command 1, parent 1:1, keys `[1:1,1:400010]`) each ended the battle at once on "The party has fallen" (the user: "yes it comes up immediately"). The same for Jake's `403530` on uid 2.
- After an Item (a Potion, `action 1 ... item true ... parent 1:7; keys [1:7,2:1]`): `keep` and `skill` both worked (the user: "both the defend keep and defend skill commands worked"). A Skill on all enemies was not tried.
- `functions.txt`: 30 functions in 8 classes. `CPP_UI_BtlCmdManager.DecideCommand(UIBtlCmdExecuteData)`, `CPP_VM_BtlCmd.DecideActionKey` and `DecideTarget`, and `CPP_BtlAutoCmdManager.OnPushCommand` are there if the field writes ever stop working.
- A wipe at enemy level 99 sent "The party was wiped out"; after a Retry, a second wipe sent again. One member down in a won battle sent nothing. `/deathlink` off and on showed in the log.
- `arrays`, on a value made with `StaticConstructObject` (outer: the handler) and never sent: adding key 1 and key 2 from Lua tables, `actionKeys:Empty()`, adding a key again, adding a decide data from a Lua table (no arrays in it) and adding a target to it all worked, with no crash. The added data read `parent 0:-1` (the struct's default). Only a whole-array write crashed in round 178.

**What it means:** the Skill and Item case is done by field writes (Defend under the Skills command). The case with no value, which every held DeathLink hits, needs a value the mod makes, and `arrays` shows it can fill one. Round 181 builds both.

## Round 179 (the user, 2026-12-11: send the game's own Defend for the dead member, idea 41; built: mod 1.1.0 build 354c60ac)

**Built:** `ffrap_dlprobe decide` writes single fields of the handler's own `m_pCmdValue` in place, only where they differ (round 179 in IDEAS.md idea 41).

**Results (the user, 2026-12-11, UE4SS v4.0.0, a seed's save on map 1000, Jake and Rain against Hivesguards and Golden Eagles):**
- Jake (uid 0) picked Defend (`400010 by 0 on [0]`). Execution from a Hivesguard's AI (`eai1 ActivateSkill 503140 unit1,unit2 true true`) killed both, and dead Rain's menu came up (command select uid 1).
- `decide` found Jake's Defend in `m_pCmdValue`, wrote `data 1 actionUnitUniqueId` and `data 1 target 1` (now `400010 by 1 on [1]`), and called `OnExecuteDecideCommand`. **"The party has fallen..." came up** (the user: "Yes, the party has fallen menu appears when I do the decide command"). No crash. So the first try already covered the other member's Defend.
- The second part: Rain's Defend twice, then Execution again; the log ends there with no `decide`, and the line was ticked with no note.
- `uids` after the wipe: dead units read unit -1 and dead true, and so does every unused uid (6 to 15): `IsUnitDead` answers true for a uid with no unit.

**What it means:** the in-battle DeathLink works with the game's own pieces: an enemy's Execution (503140) at the head of the order kills the party, and a Defend decided for the dead member whose menu is up runs the battle's own defeat check. Still open for the real build: a battle where no one has decided a command yet (is there an `m_pCmdValue`, maybe from an earlier battle?), and a last command of another shape (Skills and Items have two action keys, Defend one).

## Round 178 (the user, 2026-12-11: decide Defend for the dead member, idea 41; built: mod 1.1.0 build e27ee162)

**Built:** `ffrap_dlprobe decidewatch [off]` and `decide [uid]` (round 178 in IDEAS.md idea 41).

**Results (the user, 2026-12-11, UE4SS v4.0.0, a seed's save on map 1000, Jake and Rain against Sea Scorpions and Hornets):**
- `decidewatch` read every decided command with no trouble. Each has one decide data and its action keys, with the tag `Delegate.Battle.Cmd.Decide`:
  - **Defend** is skill 400010 (防御), target the member itself: `type 0, command -1, data: action 400010 by 1 on [1], parent 0:-1; keys [1:400010]`. Escape is 400020 the same way.
  - **Attack** is each member's own skill (Rain 401010, Jake 406010) on an enemy uid, command -1.
  - **A spell** (Fire, 220010) has command 1 (Skills), parent 1:1 and keys `[1:1, 1:220010]`.
  - **An item** (Potion, id 1) has command 7, `isUseItem` true, parent 1:7 and keys `[1:7, 2:1]`.
  - One Defend of Jake's came with `type 1` (Additional) in place of 0.
- Execution from a Hornet's AI (`eai1 ActivateSkill 503140 unit1,unit2 true true`), after Rain's Defend: both died, and Rain's menu came up (screenshot: Jake and Rain at 0 HP, Rain's command list up).
- `decide` found the handler's own value, `m_pCmdValue`, holding that Defend of Rain's (`400010 by 1 on [1]`): the command it was about to send, already. It then wrote the plain fields and, writing a Lua table over `cmdDecideDataList`, crashed the game ("Fatal error!"). The stack: UE4SS's `push_arrayproperty` read address 0xb while walking the Lua table (`for_each_in_table`, `lua_next`). An access violation, so `pcall` could not catch it.

**What it means:** UE4SS cannot take a Lua table of structs with arrays inside as a whole array (on v4.0.0 at least). The value the game keeps is enough: it already has the Defend's shape, and only its actor and self target need to change for another member. Next: write single fields in place, only where they differ, and send the handler's own value.

## Round 177 (the user, 2026-12-11: tell the battle the party is dead, idea 41; built: mod 1.1.0 build 6c308307)

**Built:** `ffrap_dlprobe uids`, `deadwatch [off]` and `dead <uid,uid>` (round 177 in IDEAS.md idea 41).

**Results (the user, 2026-12-11, UE4SS v4.0.0, a seed's save on map 1000, Jake and Rain against Sea Scorpions and Hornets, then Green Souls and Basilisks):**
- The ids: uid 0 is Jake (1007), uid 1 is Rain (1001), and the enemies follow from 2. A dead unit drops out of `GetUnitIdByUniqueId`: an enemy killed in the first battle, and both members after Execution, no longer printed.
- `deadwatch`: the battle sends a dead state update for every unit (0 to 5) as it starts, then after each action one for the actor and one for each unit it hit, all with the tag `Delegate.Battle.Unit.State.Update.Dead`.
- Execution from enemy 1's AI on Jake's menu (`eai1 ActivateSkill 503140 unit1,unit2 true true`) ran at once: the enemy (uid 2) acted and the battle sent the update for uid 2, then for 0 and 1. So Execution's deaths do send the update. The menu still came up for dead Rain (command select uid 1).
- `dead 0,1` made both values and sent them (the hook saw them, `uid 0: sent`, `uid 1: sent`), with no crash. The command select uid stayed 1, and the next line in the log is one more update for uid 1 seven seconds later, the Defend picked as before. Nothing in the log shows the update itself ending the battle.
- The command task's dead list read all false throughout, even for the dead enemy and the dead members, and its `m_pActionUnit` read nil: the `CPP_BtlTaskCommand` the probe finds is not the one the battle is running.

**What it means:** the dead state update is not what ends the battle: the battle sent it itself for both dead members, and then still asked the dead member for a command. The wipe check runs once a command is decided. Next: copy a real Defend as the game decides it (`OnExecuteDecideCommand`), and send it again for the dead member whose menu is up.

## Round 176 (the user, 2026-12-11: the battle's death events, idea 41; no build, mod 1.1.0 build 7d868546)

**Results (the user, 2026-12-11, UE4SS v4.0.0, Jake and Rain against Sea Scorpions and Hornets):**
- `ffrap_bossfight watch` on the five `CPP_BtlDelEvent*` classes hooked 13 handlers: `CPP_BtlDelEventUnit.OnExecuteUpdateDeadState`; `CPP_BtlDelEventCmd` `RegisterCommandBeginCostData`, `OnExecuteStackMimicRepeatCmd`, `OnExecuteDecideCommand`, `OnExecuteCmdStackUpdate`, `OnExcuteBeginEscape`; `CPP_BtlDelEventSystem` `OnExecuteBeginMessage`, `OnExecuteFinishMessage`, `OnExecuteFinishLibra`; `CPP_BtlDelEventGameOver.OnExecuteGameOverEnd`; `CPP_BtlDelEventResult` `OnExecuteResultGetVision`, `OnExecuteResultGetAbility`, `OnExecuteResultEnd`. No crash.
- A normal death (14:26, a Sea Scorpion's hit on Rain): each action runs BeginMessage, FinishMessage, then `OnExecuteUpdateDeadState` with a `CPP_BtlUnitStateUpdateDeadDelVal` (its fields: `UniqueID` and a tag), several times per action (the call count jumps by 2 to 8): one per unit, it seems. A decided command shows as `OnExecuteDecideCommand` (`CPP_BtlCmdDecideDelegateVal`).
- The watch logs at most 20 lines per handler, and `OnExecuteUpdateDeadState` reached that before the Execution and Vanish tries, so whether those deaths send it is still open.
- Doom (`eai1 ActivateSkill 500710 unit1,unit2 true true`), twice: it did not kill. Doom showed on Rain after Rain had already died, and on Jake alone the next time, and Jake did not fall when the count ran out (screenshot: Jake at 6 HP and his menu up, Rain at 0 with Doom 3 on his panel). Round 175's Doom wipe did work, so Doom is not reliable.
- Execution (`503140`) and then **Defend** on the dead member's menu: "The party has fallen" came up.
- Vanish from each member's own AI on itself (`ai1 ... 501090 unit1,`, `ai2 ... 501090 unit2,`): both went down as the commands were typed, but the battle went on until one more command (Defend) was decided.

**What it means:** the battle checks for a wipe after a decided command's action, through each unit's dead state update. A death the battle did not cause itself needs one more action before it counts. Next: log every dead state update (uid and tag) with no cap, and send that update for the dead members ourselves while the menu is open.

## Round 175 (the user, 2026-12-11: end the battle after a DeathLink, idea 41; no build, mod 1.1.0 build 7d868546)

**Results (the user, 2026-12-11, UE4SS v4.0.0, Jake and Rain against Mu, Basilisks and Diresaurs):**
- Doom to a full wipe (`eai1 ActivateSkill 500710 unit1,unit2 true true`): ticked with no note, so the battle ended in defeat. A first try typed without the targets raised `UFunction expected 4 parameters, received 1`, and nothing ran.
- Execution in the turn order (`... 503140 unit1,unit2 false false`): the enemy used it on its own turn and both members died, but the next turn opened the command menu for dead Rain (screenshot: Jake and Rain at 0 HP, both down, Rain's Attack/Skills/Defend/Items/Escape list up). `true false` did the same. So the timing was not the cause: the battle does not see these deaths as a wipe at all.
- `ffrap_functions` on the battle classes: only `CPP_BFL_Battle` (46 functions, among them `IsUnitDead`, `GetBattleUnitListByRelation`, `EndBattle`, `SpawnUnitGroupDuringBattle`), `CPP_BtlInput` (input handlers: skip skill, pause menu, timeline, game speed, auto battle), `CPP_BtlCmdStack.GetCurrentCommand`, `CPP_BtlDelEventGameOver.OnExecuteGameOverEnd(pValue)` and `CPP_BtlManager.IsBonusAchieved` have any. The task classes (`CPP_BtlTaskCommand`, `CPP_BtlTaskBeginTurn`, `CPP_BtlTaskLose`, `CPP_BtlTaskEnd`), `CPP_BtlJobManager`, `CPP_BtlJobSkipAction` and `CPP_BtlUnitManager` have none. The checklist's markdown came along in the copied command (stray backticks and dashes read as class names): commands in a checklist now go in code blocks.
- `ffrap_inspect CPP_BtlTaskCommand` with the menu open: the task lives under the game instance's `CPP_TaskManager`. It holds `m_pActionUnit`, `m_pPrevActionUnit`, a task state, and `m_UnitDeadStateList`, a map of unit unique id to dead (5 entries for 2 members and 3 enemies, all false). The dump gives its type: `TMap<int32, bool>`.

**What it means:** the command step keeps its own record of who is dead, fed by events (`CPP_BtlDelEventUnit.OnExecuteUpdateDeadState`, most likely). A death by damage, or Doom's death during the doomed member's own action, sends that event. Execution's instant death on a member who is not acting apparently does not, so the battle hands the next turn to a dead member. Next: watch those events for a normal death, a Doom death and an Execution death, and compare.

## Round 174 (the user, 2026-12-11: death skills in a battle, idea 41; built: mod 1.1.0 build 7d868546)

**Built:** `ffrap_dlprobe call` with the enemies (`enemyN`, `eparamN`, `eaiN`), each unit's AI (`aiN`) and lists (`unit1,unit2`); `party` lists the enemies; signatures name array elements and object classes.

**Results (the user, 2026-12-11, on UE4SS v4.0.0, a seed's save on map 1000, Jake and Rain against Sea Scorpions, Green Souls, Basilisks and Diresaurs):**
- `bfind` printed `Targets: ArrayProperty<ObjectProperty>`: the element's class did not come through on v4 (`GetPropertyClass` on an array's inner property). The lists of `CPP_BtlUnit`s worked all the same.
- Vanish (501090) from a party member's AI (`ai1 ... unit1,`), in a battle that opened with an ambush that killed Rain: Jake died, but his command menu stayed up and could be used. Picking a command played his KO. After a reload the same call did nothing visible on screen, four times (with `unit1,` and `unit2,`): a party member's skill waits until that member acts.
- Vanish on each member in turn: both died, but the command input stayed on a dead member, on screen and not usable (screenshot: Rain at 0 HP, his portrait still in the turn banner, no command list). The battle had to be restarted.
- An enemy's certain death, `eai1 ActivateSkill 503140 unit1,unit2 true true` (Execution) and then `501620`: the enemy used it at once, the skill's name showed, and the party died. The user likes Execution. The same soft lock followed: the command input waits on a dead member.
- Doom, `eai1 ActivateSkill 500710 unit1,unit2 true true`: "works fine". The countdown showed and ran out in the game's own turn flow.

**What it means:** the game kills the party with its own skills, but a death while the player's command input is open leaves that input waiting on a dead unit. The battle runs as tasks (`CPP_BtlTaskBeginTurn`, `CPP_BtlTaskCommand`, `CPP_BtlTaskLose`, `CPP_BtlTaskWin`, ...), and the defeat check most likely runs between actions, which the stuck command task never reaches. Doom works because its death comes inside an action. Two ways forward: queue the enemy's skill into the turn order instead of at its head, so it lands on the enemy's own turn; or find the command task's way to give up a dead unit's input.

## Round 173 (the user, 2026-12-11: the DeathLink probe in a battle, idea 41; built: mod 1.1.0 build 80310583)

**Built:** `ffrap_dlprobe bfind` (every class with one of the battle calls the exe names, its signature and its live object) and `ffrap_dlprobe call <target> <function> [args]`. `debug` and `gameover` were taken out.

**Results (the user, 2026-12-11, on UE4SS v4.0.0, a seed's save on map 1000, in a battle with Jake and Rain):**
- `bfind` found six of the 24 calls:
  - `CPP_BtlUnitAI.ActivateSkill(SkillId, Targets: ArrayProperty, doCalcOrder, isAddHead)` and `SetCounterSkillId(skillIds)`. Each battle unit has its AI: the first live one was Jake's or Rain's `CPP_BtlUnitAIFriendlies`.
  - `CPP_BFL_Skill.CreateContEffect(pActionParameter, pTargetParameter, EffectData: SKILL_EFFECT_DATA, SkillId, isPassive, isSchedule)`, a function library. It needs a whole effect row as a struct.
  - `CPP_BtlDelEventUnit.OnExecuteUpdateDeadState(pValue: ObjectProperty)`, live under the battle manager (`CPP_BtlManager_...CPP_BtlDelEventUnit_...`).
  - `CPP_BFL_Battle.IsUnitDead(UniqueID)` and `EndBattle()`.
  - `CPP_UI_BattleSubsystem.HandleBeginGameOver(InValue: ObjectProperty)`, the battle UI's game over.
- `AddContEffect`, `DealDamage`, `DealRegistDamage`, `AppendDamage`, `UnitDead`, `OnDefeat`, `PlayDeathAnim`, `GameOver` and the rest are names in the exe but not functions Lua can call.
- `party` in the battle: Jake 181/190, Rain 152/270, as `unit1` and `unit2`.

**What it means:** the way in is a skill. `ActivateSkill` is how a unit's AI acts, so the probe can have a unit (or an enemy) use one of the game's own death skills. The game has a skill made for this: 501090 "Vanish" (使用者即死) kills its own user through effect 1357, certain instant death that ignores resistance. 501620 is the same death on a target (Doom's countdown ends with it), 503140 "Execution" on a group, and 500710 is Doom. `Targets` is an array, so `call` needed lists, the enemies and each unit's AI: round 174.

## Round 172 (the user, 2026-12-11: the DeathLink probe, idea 41; built: mod 1.1.0 build f386c208, apworld unchanged but for the version)

**Built:** `ffrap_dlprobe` (find, party, hp, debug, gameover), each step logged before it runs, to learn how a received DeathLink could put the party down without the PR's memory scan (IDEAS.md idea 41, PR #1).

**Results (the user, 2026-12-11, on UE4SS v4.0.0, a seed's save on map 1000, party Jake 1007 and Rain 1001):**
- `find`: `CPP_BFL_Unit.SetPlayableUnitHitPoint(UnitId, hp)` and `AddPlayableUnitHitPoint(UnitId, addHp)`; `CPP_BFL_SaveDataUnit.SetSaveDataUnitHitPoint(UnitId, HitPoint)` and `GetSaveDataUnitHitPoint(UnitId)`; the debug calls are on `CPP_DBG_BFL_Unit` (`DBG_SetUnitIdSelectedInUnitDM(UnitId)`, `DBG_ForceDeathInUnitDM()`, `DBG_ForceRevivalInUnitDM(hpRatio)`, `DBG_SetUnitHitPointSelectedInUnitDM(HitPoint)`).
- `hp 1` on the field: the setter took for both, and the save row and the getter read 1 after it. The menu showed 1 HP.
- `hp 0` on the field: the party is dead in the menu at once. Potions cannot be used on them; a Phoenix Down brings one back. A battle then starts with the party down and goes straight to "The party has fallen..." with Retry, Load and Return to Title. **Retry starts the same fight with the party still down**; Load is the way out.
- `hp 0 1001` (Rain only): Rain started the next battle knocked out (`battle unit Rain: HP 0/270, dead true`).
- **In a battle**, `hp 0` reached the battle units (`Jake: HP 0/190, dead true`), but the HP bars did not move, the command menu went away, and the battle never ended: a soft lock, left by loading a save from the system menu. The battle runs its defeat check only through its own damage.
- `debug`: both calls returned with no error and nothing happened (HP unchanged in the save and the battle). The release build's debug calls are empty.
- `gameover`: `C02_CountDown_GameOver_02` played its whole scene (the robots and guardians chase the party, then a "captured" line), the screen went blank, and the game loaded the last autosave. A talk row's `IsGameOver` is a reload of the autosave.

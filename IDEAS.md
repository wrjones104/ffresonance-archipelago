# Ideas and to-investigate

A scratch pad for ideas that are not on the test plan yet. Each one lists what we already know, from logs, dumps and the installed mods, and what to find out.

The chapter-by-chapter progression (party, vehicles, gates, Visions, Espers) is in [docs/progression.md](docs/progression.md). The logic design built on it is in [docs/logic.md](docs/logic.md). Resolved and parked ideas (1–6, 11, 13–19, 21–24, 26, 27, 29, 31–40, 42–44, 48, 49, 51–59, 61, 63, 65, 68, plus boss fights and gil hints from 25) are archived in [docs/ideas_archive.md](docs/ideas_archive.md).

## 7. Enemy randomization

**Idea:** shuffle which enemies appear in each encounter, and maybe the bosses.

**Known so far:**
- Battles start from a table entry: FFRRandomizer's probe hooks `CPP_MapManager:Encount`, whose battle entry carries `battleGroupId`, `battleEventId` and `isEvent` (idea 3). FFRRandomizer already tells boss and event fights apart in the battle tables.
- FFRBestiary maps enemies to areas from the game data (`data.entries`, `mapArea`), so the encounter and enemy tables are readable.

**To find out:**
- Which data tables hold the encounter groups (the enemies in each `battleGroupId`) and the enemy stats.
- How to keep it fair: shuffle within a level band, or scale stats to the area.
- Story and event battles: scripted fights (Iron Giant, bosses) may expect a certain enemy and break if swapped. Start with normal encounters only.
- Whether FFRRandomizer already does some of this, and whether we should build on it or stay out of its way (idea 10).

## 8. Stat, weakness and resistance randomization

**Idea:** randomize enemy stats, elemental weaknesses and resistances, and maybe the party's growth.

**Known so far:**
- The save keeps per-enemy scan data (`unitList[n].analyzedElments{element}`), so elements are keyed per unit in the game data.
- `CPP_BFL_SaveDataUnit` has `GetBaseParameter`, `AddBaseParameter` and `IsAnayzedElement` (from `ffrap_functions`).

**To find out:**
- Which table rows hold enemy stats and element tables, and whether a row change applies at once or needs a map change. Chest rows applied at once (rounds 3 and 4), so data-table patching is a good first guess.
- The Libra / scan display: it should show the randomized weaknesses, or players learn wrong ones.

## 9. Music randomization

**Idea:** shuffle the music for each map and battle.

**Known so far:**
- The game's map data carries the BGM for each map (FFRSLib's notes on `MAP_DATA`: camera id, encounter group, battle stage, BGM, spawn points).
- The save keeps sound settings (`SaveData_Sound_BGMData`, `SaveData_Sound_SaveData`).

**To find out:**
- The BGM ids or cue names in `MAP_DATA` and the battle tables, and whether changing one changes what plays.
- Whether music can be swapped by table rows only, or needs a hook on the play call.

**From a tester (2026-11-26):** with cosmetics or music in the seed, a menu in game to roll them again or change them. The Archipelago page in the main menu (archived ideas 38 and 39) could hold it.

## 10. Conflicts with other mods

**Idea:** know where this mod can clash with others, say so to the player, and avoid the clashes we can.

**Known so far:**
- **FFRRandomizer** patches the same chest table (`CDT_MapGimmickTreasureBox`) that chest blanking changes. Every test plan says to keep it disabled.
- **Round 33: FFRRandomizer was on during a test** (the first round on the user's laptop, where it was still enabled), and it explained the enemy levels that made no sense.
  - It writes its whole plan again every 3 seconds (`CHECK_INTERVAL_MS = 3000`, through `LoopAsync`). Its 1.0.1 plan had 8405 changes: chests, shops, visions, enemies and bosses.
  - Its enemy shuffle gives a swapped-in enemy the replaced enemy's level, stats, EXP, gil, drops and steals (`ENEMY_SPOT_FIELDS`). Steel Bat fought in place of Nanochu (level 47), so Steel Bat's row read level 47, HP 4800. Metal Gigantuar fought in place of Thunder Gigas (level 45), so it showed level 45.
  - 1.5 seconds after our rescale changed 357 rows, it logged `Applied 2147 field changes`: our rescale was gone.
  - From one second after the save was linked to the seed, its count went 9, 693, 9, 693... every 3 seconds. That fits our chest blanks and its item shuffle writing the same chest rows in turn.
  - How to tell: `[FFRRandomizer]` lines in `UE4SS.log`, and `Mods/FFRRandomizer/Status.txt` with `state=applied`.
- **FFRBestiary** reads the same save state (slots, timestamps, visited maps). Nothing has gone wrong running it with this mod: it is a neighbour, not a known conflict. Its notes mention a start-up crash once, in its own code.
- **FFRSLib** adds entries to the System Menu data asset and hooks its view model. A title-menu entry (idea 6) works the same way on a different asset, so both should be able to live together. Two mods writing the same list at once could still clash.
- **ModSettings Lua mod (`Mods/ModSettings`, from FFR Modding Tools):** can crash the game 1 to 2 seconds after a map change when **Hint on map load** is enabled (round 77, `ac54844`). Happens with or without `FFRArchipelago`; the workaround is disabling Hint on map load or setting `ModSettings : 0` in `Mods/mods.txt`.
- **FFRS_QoL:** writes difficulty and encounter fields (`ExpRate`, `MoneyRate`, `MRPointRate`, `ap`, encounters). Mod 0.49.0's fast tick overrides its difficulty writes, and the README advises leaving its encounter rate at 1 and disabling its multiplier and encounter overrides.
- **FFR_MapMarkers and FFRBestiary:** one crash seen about 6 hours into a run after landing the airship with both active (v0.31.0 known issues / `docs/playtesting.md`); still being isolated.
- Any mod that edits the save while we skip the prologue, or that grants items, can confuse the per-save item count.

**To find out:**
- **A start-up check:** done for FFRRandomizer in mod 0.15.2. If `Mods/FFRRandomizer/enabled.txt` exists, or `mods.txt` has `FFRRandomizer : 1`, the mod logs a warning at start and shows it once when the first save loads. Other known clashes can go in the same place.
- **Shared tables:** patch them through one place. Offer a small shared helper, or agree on an order with the other mod authors.
- **A compatibility list** in the README: done (`README.md` now has a "Mod compatibility" section covering `FFRRandomizer`, `FFRS_QoL`, and `ModSettings`, kept updated as new clashes turn up).
- The other conflicts you have seen outside this project: which mods, and what happened.

## 12. The client inside the game

**Idea:** no separate client window. The player types the server, slot name and password in the game and connects from there.

**What is realistic:**
- **UE4SS Lua has no sockets.** The mod can read and write files, start programs and call the game's functions, but cannot open a websocket. That is why the client is a Python program and the two talk through files.
- **Option A, a UE4SS C++ mod.** UE4SS also loads C++ mods (DLLs). APCpp, the C++ Archipelago client library that several PC ports use, could be built into one and called from Lua. That is a real in-game client. The cost: a C++ build against the matching UE4SS version, websocket and TLS libraries, and more to fix when the game or UE4SS updates.
- **Option B, start the existing client from the game.** An in-game connect screen writes host, slot and password to a file. The mod then starts the Archipelago client without its window, using `os.execute` or the launcher with the component's arguments. The player never touches the client, but the Archipelago install is still needed. Generating seeds needs it anyway.
- **Recommendation:** B first, because it reuses the tested client and the file bridge. Then A, if the separate install is still a sticking point. With A the connect screen from B stays, and only what is behind it changes.

**To find out:**
- For B: whether the launcher can start our client with no window and connection arguments, and how to find the install folder (a setting in the mod's config).
- For A: whether APCpp builds against UE4SS's C++ template, and how big a release that makes.

## 20. Trap items, banked until the next battle

**Idea:** trap items that hit the party: "Bad Breath" (random status ailments), and stat downs such as Deprotect (defence down) and Deshell (magic defence down). Status ailments end with the battle. So a trap that arrives on a map or in a menu is banked by the mod and fires at the start of the next battle.

**Known so far:**
- **The statuses, from the game's enums (`eUnitStatusCondition`):** Poison 1, Blind 2, Sleep 3, Silence 4, Paralyzation 5, Confusion 6, Stoned 7, Charme 8, Stop 9, Berserk 10, Doom 11, Slow 12, and the stat downs AttackDown 15, DeffenceDown 16, IntelligenceDown 17, MindDown 18, BreakDmgDown 19, BreakDmgTakenUp 20. There are 87 in all, buffs too (Haste 33, Regene 30).
- **Bad Breath is in the game.** It is skill `くさいいき` in `DT_SkillData` ("Bad Breath"), plus "Super Bad Breath" (`ちょ～くさいいき`). Its effect is row 1376 of `DT_SkillEffectData`: an `AddEffect` with a 50% chance that lasts 3 actions. Its `ParamList` holds 1023, 1027, 1028 and 1029, which look like the ailment effect rows it picks from.
- **A battle start can be seen.** FFRSLib hooks `/Script/mucha.CPP_MapManager:Encount` for field encounters.

**The design:**
- The apworld gets trap items and a `trap_chance` option (filler replaced by traps).
- The mod queues a trap (a new item kind `trap`) and keeps the queue in its state file, so a restart keeps it. At the next battle, once the party's battle units exist, it applies each banked trap and says so in the feed ("Bad Breath! Poison, Blind").
- Traps never fire in a story battle with a fixed party, or in a boss battle, if that can be told apart (a setting).

**Probe results (round 30, `ffrap_find` in a battle):**
- **No call adds a status directly.** `ffrap_find AddStatus` found only the class `CPP_ContFxAddStatusCondRegist`.
- **The game adds statuses through continuous effects.** `CPP_ContFxAddRandStatusCondition` adds a random status (which is what Bad Breath does), and `CPP_ContFxCureStatusCondition` cures one. `CPP_ContEffect.GetStatusCondition` reads an effect's status.
- **Units read their statuses** through `CPP_UnitParameter`: `GetStatusConditionList`, `HasStatusCondition`, `GetStatusConditionEffect`. `CPP_VM_UnitParam` has the same for the UI.
- **Battle units can be found** through `CPP_BFL_Battle`: `GetBattleUnitByUnitId`, `GetBattleUnitListByRelation`, `GetBattleUnitParameterByUnitId` and others. `GetStatusConditionList` is there too.
- There is a debug call, `CPP_DBG_BFL_Battle.DBG_ShowStatusConditionResistances`. The debug battle menu (`DT_DebugMenu_BattleUnit`, 38 entries) may have a "give status" entry to copy.

**To find out (round 31):**
- The parameters of those calls: `ffrap_functions CPP_BFL_Battle CPP_UnitParameter CPP_ContFxAddRandStatusCondition` in a battle.
- How to start a continuous effect on a unit: through a skill (Bad Breath's effect 1376), or by making a `CPP_ContFxAddRandStatusCondition` and adding it to the unit.
- Whether a status set at the very start of a battle is cleared by the battle's own setup.

## 25. Making the run more than picking up checks

**The concern (round 49, 2026-11-09):** the game feels like exploration only: go to an area, get the chests, go to the next. Battles in between are mostly grinding. The user pictures something like FF4 Free Enterprise, where bosses are the real fun and your current setup is what makes each one a puzzle. The hard part is MRP, which needs battles. The likely answer is sliders: grind as much as you like, then turn encounters off until you want more (idea 18).

Boss fights as checks (all 72 bosses, including story bosses, cave masters, optional bosses, espers, Arena ranks and battles, and Chamber of Arms awakenings) are built and archived in [docs/ideas_archive.md](docs/ideas_archive.md) and documented in [docs/bosses.md](docs/bosses.md). Hints bought with gil were dropped on 2026-12-07.

**Still open:**
1. **Bosses pay for growth.** Enemy and boss scaling and MRP retention are in (v0.31.0); dedicated bonus boss EXP and MRP payouts remain open.
2. **Bosses in a shuffled order.** Level sync makes any order fair. What you hold when you meet a boss is the puzzle.
3. **Random objectives each seed.** Configurable static objectives (characters, visions, Crystal Fragments) are in (idea 24); random per-seed objective rolls remain open.
4. **Traps and DeathLink** for multiworld spice (ideas 20 and 41).
5. **Party slots as items.** Start with one or two slots and find the others, if the party limit can be changed.

## 28. Character abilities as checks

**Idea:** party member abilities (Fire, Provoke, etc.) are locked until found in the multiworld. When characters level up and would normal get one or more abilities on that level, instead we would send checks to the server.

**Deferred to v0.35.0 (the user, 2026-11-30),** with 30 and 45: hundreds of locations need a filler design first ([docs/roadmap.md](docs/roadmap.md)).

**The user, round 133:** when abilities are shuffled, Lid's six Mechabo skills (from the Mechabo quests' rows' `AbilitySettings`) go in the pool too.

**The user, 2026-12-10:** the feature Discord asks for most. Two settings:
- Vanilla: each skill's level is a location. Rain reaching level 3 sends the Tackle location, and Rain can use Tackle only once the Tackle item comes in.
- Chaos: skills are shuffled between characters before they go into the multiworld (Rain might get Rampant Elements, Sakura Ice Splitter).

Visions the same way, in two layers: awakening levels, and per-character skills (Lasswell taking Clive to MRP level 2 sends a "Clive, Lasswell, MRP 2" location).

**Feasibility survey (2026-12-10, off-line, from `dump/`):**

Party skills. Each `DT_UnitLevelParameter<name>` row has an `AddSkills` list. The 8 tables hold 127 skills. 17 are learned at level 1 (Limit Bursts and first spells): keep those as the starting kit. That leaves about 110 level locations, plus the 3 story skills (`G.STORY_ABILITIES`) and Lid's 6 Mechabo skills as items. Each location brings its own item, so the pool stays balanced and needs no new filler. Late levels: Archwitch Fina's last skill is at 61, Fina's at 59, Sakura's at 56. An option could cap them.

The mod already has both levers:
- `G.StoryLevelRows` writes level table rows (round 122). Clear the shuffled skills from them so the game never gives them.
- `G.GrantStoryAbilities` appends to a unit's `activeSkillIdList` (round 121). Use it when a skill item comes in.

Also remove, each tick, any shuffled skill a unit holds but has not received. That catches every other way the game gives skills, such as a member who joins at level 40.

The logic work:
- A level location needs the member plus the tier where that level is fair. The boss tiers already think in levels.
- Boss logic takes heal, revive and element capabilities from skills by level (`capabilities.tsv`). With shuffled skills it must count the skill items. Fina's Cure can land anywhere, so seeds may need a healing guarantee like `early_healing_vision`.

Chaos mode. `DT_SkillAsset` gives each skill a Level Sequence, and some are one member's by name (`レイン_LB`, `フィーナ_AB小_いのり` for Pray). Another member using one may play wrong or hang the battle. Generic spells are safe: Visions give Fire, Blizzard and Cure to anyone. Probe first: a test command that gives a unit another member's unique skill, then use it in battle. If unique skills fail, chaos shuffles only the generic spells and each member keeps their own.

Vision awakening. `DT_VisionAwakeningMasteryData` has 4 rows per Vision (levels 0 to 3; `masteryPoint` equals the level). Each row lists up to 8 active or passive skills: 505 in all over the 26 Visions. Awakening is per Vision and is bought with Magicite at the moogle. Levels 1 to 3 make 78 locations. One item per skill would be about 400 items for 78 locations, so use one item per awakening level ("Clive Awakening 2"). Gating means rewriting the table's rows, again each tick (rows come back on a table reload). To find out: in chaos mode, where a received Vision skill goes. In the Vision's row it works only while that Vision is equipped. In the unit's list it stays for good.

Per-character synchro (the "Clive, Lasswell, MRP 2" layer). Each `visionList` entry has `synchroPoints`, keyed by party member (`G.VISION_SYNCHRO_KEYS`). `DT_VisionSynchroMasteryData` has 10 levels per Vision (0 to 9). The usual thresholds are 10, 35, 95, 195, 395, 695 and 1195 points, and some Visions differ. Over the 26 Visions the levels give 130 stat bonuses, 92 passives, 38 actives and 26 Master Skills. All of it per member would be about 1,870 locations, most of them grinding. Scope it down: only the 26 Master Skill levels, or the first member to reach each level. To find out: whether a Master Skill stays on the member when the Vision is taken off.

**Suggested order:**
1. Party skills, vanilla.
2. The animation probe, then chaos.
3. Vision awakening.
4. Synchro, once Master Skills are understood.

Step 1 needs none of the Vision answers and can ship alone.

## 30. Libra options

**Idea(s):** Users have expressed interest in a "Librasanity" option, which basically means there's a check in the multiworld for scanning each enemy. This would introduce a bunch of extra locations, which would need lots of filler to be populated (gil, consumables, magicite, etc.). To help this out, I would want to introduce some supporting stuff:
- start with all characters knowing Libra
- all characters can learn Libra, either naturally or via AP items

Along the same lines, I would also want an option for players to start with all enemies already scanned. If this option is enabled, it would need to disable Librasanity though, otherwise the player would send out hundreds of checks immediately - unless we could set it up where the game needed to "see" the enemy to trigger the check. That's probably more work, but probably doable. Eventually I think I would also want an Enemysanity option, very similar where you get a check for each time you defeat a unique enemy.

**Deferred to v0.35.0 (the user, 2026-11-30),** with 28 and 45.

## 41. Deathlink

**Idea**: when the user's party falls in battle, send out a deathlink to the multiworld. Similarly, when a deathlink is received from the multiworld, the party falls.

**Look into**
* What happens if the player is not in a battle?
  * bank until next battle? Inflict death on all party members?
  * what happens if you enter a battle with all party members in death status?
* What happens if the player is in a cutscene or shopping?

**Built (contributed pull request, mod protocol 3, after round 168):** the `death_link` option. A party wiped out in a battle sends one DeathLink (at most one per battle). A DeathLink received in a battle takes every party member's HP to 0, and the game ends the battle at the end of the turn with its game over and retry screen. One received outside a battle, a cutscene or a shop is ignored, not banked: the contributor's choice, tested in game and in a two-player multiworld. The bridge and the battle adapter are in [docs/deathlink.md](docs/deathlink.md).

**Found:** the game has no function that sets HP. `CPP_BtlUnitParameter` keeps the HP in at least three places (0x10C, 0x434, 0x5AC in testing), found by a scan and checked against `GetHitPoint`. Writing them all still did not hold a lowered HP: the next action brought the old HP back, so an "HP loss" effect was dropped. HP 0 works because the end-of-turn defeat check reads the written copy.

**Open:** banking a DeathLink until the next battle (the roadmap's plan, shared with traps, idea 20) is not built.

## 45. Quest second rewards, and stat bonuses as items

**From the user, 2026-11-19 (round 97).** A quest with two rewards gives both as Archipelago items, to make quests worth doing. Leave out the stat bonuses, unless they can be items too.

**Built (round 98, build 22b9afbc, v0.30.0 `0662c63`):** 17 quests give a second reward (8 gil, 2 an item, 7 a vision), and each is a location of its own, `quest2:<id>` (docs/side_quests.md, section 6).

**Round 106 (mod build 5f911663, shipped in v0.32.0 `c2e8b3a`):** the pop-up's two names touched (the user). The second now has 10 px of space above it.

**To find out (stat bonuses only; second rewards and pop-up spacing shipped):** what writes a character quest's stat bonus ("Attribute Bonus: Fina" in the Rewards list, an ID 0 entry). If it is a field of the reward row, a stat bonus could be an item the mod applies when it comes in. Not looked at yet. Deferred to v0.35.0 with 28 and 30 (the user, 2026-11-30).

## 46. Supporting custom vision mods

**Idea:** Many users have asked for the ability to use custom visions in the AP mod. I haven't looked into how custom visions are done in-game and what sorts of data tables they manipulate, so I don't know how feasible this is technically. We'd also need to think through how this could work functionally in the game. Without having dynamic custom locations, I'm not sure that we could support more than the base number of visions that FFRS has. I do think (and users have suggested) that we could possibly just take the user's full list of available visions (base + mods) and put them into the pool, either with amount caps (pool of 50 total visions gets truncated to 26 for the final available pool), or possibly sacrifice some filler for others. I lean towards truncating to 26, but open to exploring other options.

**Research:** I believe most custom visions are created with https://github.com/FFBE-JP-Translation/FFR-Vision-Studio, though I'm sure there are other methods. An example of a custom vision mod: https://www.nexusmods.com/finalfantasyresonance/mods/321
## 47. A PopTracker pack

**From the user and a tester, 2026-11-22.** [PopTracker](http://poptracker.github.io/) is a map-based tracker with Archipelago auto-tracking. Players like it for the overview a map gives. On the list, not a priority ([docs/roadmap.md](docs/roadmap.md), milestone 4).

**Known so far (PopTracker's PACKS.md and AUTOTRACKING.md):**
- A pack is a folder or zip: `manifest.json`, `scripts/init.lua`, JSON for items, locations, maps and layouts, and the images.
- Logic is rule strings in the locations' JSON: comma-separated codes are AND, array entries are OR, `item:3` is a count, `$func|arg` calls the pack's Lua, `@location/section` reuses another location's rule.
- Map pins are `map_locations` with x and y in the map image's pixels.
- Auto-tracking: the variant's `ap` flag, then `Archipelago:AddClearHandler` (gets slot data), `AddItemHandler` and `AddLocationHandler`. The pack maps Archipelago's ids to its own codes itself.
- Universal Tracker already rebuilds our logic from slot data (round 72), so players have a logic tracker today, without a map.

**To find out:**
- Map images: the world map, and one picture per town or dungeon, or one pin per place with its checks as sections.
- Pin positions: `data/game` has x and y for chests, shinies and radar treasures. A script can turn them into image pixels, as the location names (idea 34) use them.
- Generating the pack's locations and rules from `data.py` and the apworld's rules, so the pack does not drift from the logic. Boss rules (`boss_logic.py`) are the hard part: they count party, visions and Magicite, which suits `$func` rules.
- The options that change the location list (`include_side_quests` and the like), read from slot data in the clear handler.

**Order:** after idea 40, side quests on by default, and the last location renames, so the pack is not rebuilt each round. `data/location_names.tsv` names are all filled (the last three, the Research Center Ruins lab key card shinies, in round 133).

## 50. The field character follows the party leader

**From the user and a tester, 2026-11-22. The user had this idea before, but it was not written down.** On the field the player is always Rain. With `shuffle_party_members` the starting party can be anyone, so the field character could be the party's leader.

**Known so far (from [Change field Leader](https://www.nexusmods.com/finalfantasyresonance/mods/124) on Nexus, version 1.1, read 2026-11-22):**
- It is a UE4SS Lua mod (`ChangeLeader`), with a pak (`000_FFRS_AnimTiming_P`) that fixes diagonal walk animations. F6 or holding L3 changes the field character. It is based on YeOldeTreeStump's FinaLeader script.
- It changes the field look only. Rain comes back for cutscenes and story events it detects, and the chosen character returns after them and after map changes. It has a 2-second cooldown between changes.
- A "Party Members Only (Experimental)" version cycles only the current party and follows party changes. The page says this version may still crash now and then.
- Known gaps: some characters have no ladder climb animation, and some have diagonal movement glitches.
- **Its permissions:** use of its files, changes to them, forks, and changes made with generative AI all need the author's permission first. So we may not take its code. We can find the method ourselves with our own probes, or ask the author.

**Ways to do it:**
1. Compatibility only: test our mod with its Party Members Only version and list it in the README (idea 10). In an Archipelago seed that version already follows our party. Cheap.
2. Our own: the field character is the party's leader, and the swap happens on its own (no key). This needs our own probes: what the field pawn is made from, and how the game plays as Fina in her own story parts.

**To find out:**
- Whether their mod and ours conflict. Our mod checks the pawn's class (`BP_MapUnit_Player_Field_C` on the world map) before it trusts a world-map position (round 69). If the swap changes that class, the airship position and the gate crossings could break.
- Off-line, before a probe: the player pawn Blueprints and any data table that ties a unit to a field mesh and animation set (`dump_game structs` and `assets`).
- How cutscenes find Rain. A scene that looks for Rain's actor may break if the field pawn is someone else. Their mod puts Rain back for scenes, so this risk is real.

## 60. No achievements a seed gives for free

**Asked (the user, round 145, 2026-12-04):** the Steam achievement "Conscience Renewed" (clear all party member substories) unlocked on loading a seed's save. A player who has not earned it would be let down to have it given.

**Found off-line (round 146):**
- The trophy names are 1-based: `ST_TrophyName_011` is `Achievement0010`. Talk rows give some achievements directly (`AchievementData.AchievementId`, such as `Tutorial_Chocobo` for "Kweh!"); `DT_AchievementCondition` lists others' conditions (all party members, all espers, the cave masters).
- "Conscience Renewed" is checked as a talk scene ends, against `DA_TrophyCharaQuestComplete`: counters 1 to 8, 31 and 33 at 50 or 60. The mod writes none of them, and Twin Titleholders was still open, so the cause is not known.

**Built in round 146 (mod build e76bd4e0):** on a seed's save the asset's values are out of reach (`G.CharaTrophyHold`), and the counters are logged once a save. Round 154 (mod build e66d34aa) throttled the `DA_TrophyCharaQuestComplete` log spam, and took "Conscience Renewed" off the test list because the user's Steam account already has it.

**To find out:** whether other achievements come free in a seed (the chapter clears from skipping the story, "Those Who Defy Fate" from party members as items, the espers as items), and the logged counters from an account that does not have "Conscience Renewed" yet.

## 62. The jump rope minigame as locations

**Idea (the user, the scratchpad, 2026-12-06):** the jump rope minigame's rewards as Archipelago locations, behind their own option, off by default. Deferred to v0.35.0 (the user, 2026-12-07).

**To find out:** where the minigame is, what it rewards and at which scores, and which flag or counter records each reward.

## 64. Two scaling strengths instead of three

**Idea (Lostii, a Discord tester, 2026-12-09):** "Maybe 3 difficulty levels is too much and we should reduce it to two?" The game's own difficulty (Casual, Normal, Expert) stacks on top of ours, so a player already has nine pairs.

**Built in round 159 (mod 0.64.6 build 24996ecd):** not this, but each strength moved up one, so Normal is round 158's Expert. Testing that first.

**Round 166:** the user and a tester say the scaling feels better on Normal; nobody has compared the three yet.

**Round 167 (the user):** the scaling "feels great all around now" on Normal. Still nobody has compared the three strengths.

**To find out:** whether testers can tell the three apart after round 159. Dropping one means a strength row of two choices (every radio button table in the game is in use, round 52), and saved settings of 2 must map to the new top.

## 66. The game slows to a crawl in a long session

**Finding (the user, round 161, 2026-12-09):** about 40 minutes into a session on mod build 44f95208, the game slowed until it was hard to play. It got bad in the Phantom Train battle and stayed slow after it.

**What is known (round 161):** the mod's ticks cost the same through the whole session. Two 100 ms loops (ours and FFR_MapMarkers') ran less often from the Phantom Train battle on: the frames got longer while our Lua work did not. Round 161 logs the Lua heap and each loop's time between runs in the perf summary (mod build d70aea69).

**Round 166 (the user):** not seen again in later sessions; the user takes it for a one-off. Open until a long session shows the heap flat.

**To find out:** whether the Lua heap grows over a session; whether a restart brings the speed back; whether it happens with `fastskip` off, or on v0.33.5 (round 159's scaling only); whether hooks that run outside the ticks cost more as the session goes on.

## 67. Bosses that open with a party-wide attack

**Finding (Lostii, a Discord tester, 2026-12-09, on round 159's scaling):** at party level 42 to 47 Behemoth opened with Flame Blast, twice in a row, and killed the whole party. In his third phase Meteor hit for 8000 against 2000 HP. Field enemies in the Crystal Tower hit for 1600 with a plain attack. The user: the Sworn Six open with party-wide attacks too.

**What is known (round 162):** the tester met Behemoth with two continents of shops, as tier B let him in. Round 162 moved him to tier C, so a seed now gives four continents' gear first. Scaled bosses stand a few levels over the party (`bossAt` 107% to 112%), so levelling up does not make one easier.

**Built in round 163 (mod build 7a86c925):** power tapers past counted level 30, enemies 1.5% a counted level (floor 50%) and bosses 1% (floor 60%), as HP has since round 158. Lostii's hard hitters in the Crystal Tower were the Chameleons.

**Round 166 (the user, level 48):** field enemies feel good, and bosses fight back but can be beaten; a tester agrees. Boss HP may still be high. Behemoth stayed out of logic until tier C (passed).

**Round 167 (the user, mod build 19c49d8c, apworld build 7a95ed67):** scaling passed: it "feels great all around now". But a tester on v0.33.6 met Behemoth in logic with every tier need and no Vision, and could not beat him, and others found him hard too. Behemoth is tier D at 52 now (five members, six continents, the Airship), and every tier from B asks for a Vision per party member (docs/boss_logic.md, section 1).

**To find out:** whether boss HP past level 40 is still too high; whether a party that meets Behemoth in tier D logic, with five Visions, can live through his opening; whether the top of the scaling is too steep past party level 40 (field attack 115% on Normal since round 159); whether bosses whose first turn hits the whole party need a fire or other resist in logic, or a lower power.

## 69. The game's updates

**Finding (round 167, 2026-12-10):** the game's first update is a patch pak (`FFRS-Windows_0_P`, 606 files) and a new exe. Its notes: a 3D Resonance movie skip, the Colosseum's first-time rewards, calling the airship before the story gives it, typos. Off-line, against our November dump:
- No Blueprint the mod hooks changed, and every native class and function the mod calls is still in the exe.
- `data/game/` changes in three rows, none a location: the Colosseum's new shiny (uid 5, `{IsCompensationItem}`), and the Bow pedestal and Chloe's quest step in the Chamber of Arms, which test the Bow's awakening flags (903, 933) in place of the Artemis Bow.
- The Colosseum's shiny runs `BP_CompensationEntry`: native code (`CPP_BFL_Compensation::GetCompensationItemData`) lists the items owed from `CDT_Colosseum_RankBattle`, the Blueprint adds them to the bag, and `UpdateReceivedFlags` marks them. The mod writes the stand-in into that table's `FirstWinItemList` for the seed's ranks.
- The airship fix is in the exe only.
- Our usmap is the old exe's: the skill animation tables read empty, and `eDataTableType` gained a member.

**Round 168 (the user's test):** on a seed's save the shiny did not show until the third Arena battle was won, the one whose first-time reward is the Ancient Greatsword. Then it showed and gave the Greatsword a second time. So the game checks the Arena wins against the bag. **Built in round 168** (mod build `bcc239d2`, to test): on a seed's save the spot gets a condition that never holds (`{IsCompensationItem}&!{IsCompensationItem}`) and is hidden with no collision, every tick on map 2016 (`G.HideCompensationSpot`).

**Round 168 (the new usmap):** with the new exe's usmap, `DT_CompensationColosseumData` reads 14 rows. The spot does not read `CDT_Colosseum_RankBattle`: each row is one Arena battle (`ColosseumArenaId`) with its own item and two event flags, `CompensationFlagIndex` and `ReceivedFlagIndex` (1500 to 1527). The items: Adamantite (rank 1 battle 2, rank 2 battles 2 and 3), Ancient Greatsword, Gaia Hammer, Ancient Cuirass, Reflect, Barrier and Protect Rings, and rank 4's Super Ribbon, Lorica Sancta, Lorica Apocalyptica, Dragon Seal and Omega Badge. So on a seed's save it would hand out real copies of Arena locations' items, three extra Adamantite (Aileen's forge counts them) and a second Gaia Hammer. Hiding the spot covers all of it. The mod and the apworld use none of these flags. The skill animation tables read again (430, 942 and 1355 rows), and `eDataTableType` reads right; `data/game/` is unchanged.

**After each update:** make a fresh usmap (press **Ctrl+Numpad 6** in game (UE4SS's built-in Keybinds mod), or click **Generate .usmap file** on the **Dumpers** tab of the UE4SS console. UE4SS v4 writes `FFRS\Binaries\Win64\ue4ss\FFRS-<version>+UE5-<UE4SS sha>.usmap`, and the dump tool takes the newest usmap by itself), dump the game again (`tools/dump_game`), run `python tools/gen_from_dump.py`, and diff `data/game/` and the dump against the last one. List the patch pak's files first: they are what changed.

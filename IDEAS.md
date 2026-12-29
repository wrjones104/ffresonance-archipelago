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

**To find out:** answered in rounds 193 and 194: the cue names are in `MAP_DATA.bgmList[].CueName` and `BATTLE_GROUP_DATA.bgmCueName`, and table rows alone change what plays.

**From a tester (2026-11-26):** with cosmetics or music in the seed, a menu in game to roll them again or change them. The Archipelago page in the main menu (archived ideas 38 and 39) could hold it.

**Round 193 (a contributor, 2026-12-14; mod build 94b12489, apworld build 1c8c5700):** the `music_shuffle` option (off by default, group Cosmetics). The world rolls a seed into slot data (`music_seed`), the client writes `cfg music <seed>`, and `music.lua` remaps each track to another track of its own pool, the same one wherever it plays: map music among map music (`DT_MapData`, row struct `MAP_DATA`), battle music among battle music (`DT_BattleGroup`). Rows with no music are left alone. It writes the seed's save only, checks the tables again every 10 ticks (the game reloads them), and puts the shipped values back for any other save.
- The field names are still a guess. No usmap or dump was at hand, so the mod finds them itself: any number, name or text field (one struct deep) whose name holds bgm, music, sound, song, track or cue. It logs what it finds once per game start (`music: probe:` lines): the first two rows of each table, every loaded data table with such a field, and the classes, functions and fields named for bgm or music.
- If the music is not in these tables (a soft reference to a sound asset, say), the probe's names show where a hook on the play call could go instead.

**Round 193 result:** the music did not change; no field was found. The struct a table hands back reads as having no fields on UE4SS v4. The probe named the fields: `MAP_DATA.bgmList` (array of `_MAP_BGM_DATA`), `BATTLE_GROUP_DATA.bgmCueName`, `MAP_BGM_CONTROLLE_DATA.bgmId`, `CPP_MapManager.m_BGMId`, and `CPP_SoundManager.PlayBGM` and `GetCurrentPlayBGMId`.

**Round 194 (mod build f3a75b16):** the struct is taken by name from `/Script/mucha`, and arrays of structs are walked. Inside a music list, a name or text field (a cue name) or a number ending in id is music; flags and conditions are not. The mod logs what the sound manager plays each time it changes. If the tables are written but the music stays, the next step is a pre-hook on `CPP_SoundManager.PlayBGM`.

**Round 194 result:** it works. The music is `MAP_DATA.bgmList[].CueName` (text, with a `Condition` per entry, 56 tracks) and `BATTLE_GROUP_DATA.bgmCueName` (29 tracks). The contributor asked for new music each time an area is entered: going back and forth played the same track each time.

**Round 195 (mod build e2780985, apworld build 86efb454):** `music_shuffle` is a choice now: `off`, `per_track` (round 194's scheme) and `every_area` (a new roll each time an area is entered, from the seed and the count of areas entered). The tables are written only when something changed (round 194's 90 ms pass every 5 s was a stutter).
**Round 195 result:** passed. New music on each area entered, and no stutter (a new roll costs about 20 ms on arrival).
- To find out: whether the map pool should leave event cues (`BGM_PP_EVENT_*`) and battle cues found in map rows out, and whether battles should roll on each battle in every_area mode. The tester's in-game menu to roll again (above) would fit here too.

**Merged (2026-12-14):** PR #2 merged into `main` for 1.1.2. Its rounds were numbered 189 to 191 on the PR's branch, the same numbers as the party skills rounds on `main`, so they are 193 to 195 here.

**Round 196 (mod 1.1.2 build f19e2e31, apworld 1.1.2 build 3f837b4a):** `music.lua` cut from 618 lines to about 290. The two fields are written by name (both `StrProperty`, from the dump), so the field search by name, the struct lookup in `/Script/mucha`, the start-up probe and the "playing" log (a play handle, not a track) are gone, with `G.Show`, `G.DumpStruct` and `G.FunctionLines` in `game.lua`. Same behavior: the same pools, both modes, and the same pass rules. One change: a pool's roll is seeded from its name (`map`, `battle`), not its field label, so a seed rolls other tracks than round 195's build did.
**Round 196 result:** passed, both modes, on UE4SS v3.0.1 and v4.0.0, with party skills in the same seed. Released in v1.1.2 (tester, 2026-12-14). Left: the menu to roll again and the event cues question (above).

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

**Planned for the 1.2 line (2026-12-28). DeathLink built most of it:** an enemy casts a skill on the whole party with `ActivateSkill`, a held one waits for the next battle, and Doom showed that a status cast this way stays. The banner can name the sender. No continuous effect has to be made by hand.

**Skills that hit the whole party (off-line, `DT_SkillData`):** Bad Breath 505020, Deprotega 235030, Deshellga 235040, Debravega 235050, Defaithga 235060, Slowga 230160, Blindga 235010, Silencega 235020, Poisonga 225180, Mega Berserk 235080. The four stat downs, Slowga, Poisonga and Mega Berserk always land unless resisted; Blindga and Silencega land half the time. Confusega 235070 and Sleepga 235000 land half the time on each member and last two of that member's actions.

**Decided with the user (2026-12-28), for 1.2.1:**
- Confusion and Sleep are in. A player who turns traps on gets what they signed up for.
- Boss battles are not left out, for the same reason.
- `trap_chance`: the share of the filler that becomes traps, 0 by default (5 since round 233). It is the seed's on and off: 0 rolls a seed with no traps.
- One yaml line per trap with its own number, as in many games, so a player can turn a single trap off.
- No switch in the client or the game. The traps are items in the seed, so the choice is made once, in the yaml.
- One trap a battle, with the rest waiting their turn (proposed, no objection).
- First a probe: a test command that fires each trap, to see that each status holds at a battle's start and that a trap and a DeathLink in one battle do not clash.

**Built in round 228 (mod build f75d12cc; passed in game): the probe, `ffrap_trap <name> [sender]`.** `Scripts/traps.lua` holds the twelve traps and their skills: Bad Breath, Slow, Poison, Blind, Silence, Sleep, Confusion, Berserk, Debrave, Defaith, Deprotect and Deshell. The first living enemy casts the skill on the party (`G.CastOnParty`, shared with DeathLink), about 2 s into the battle, and the banner reads "Trap from Alice: Slowga". One trap a battle, and none while a DeathLink has the battle. The log lists each member's ailments as they change. In the game's data Bad Breath picks one of poison, blind, silence and confusion, half the time. No item gives a trap yet, and the queue is not saved.

**Round 228 passed (2026-12-29):** the traps show on the party and wear off, and a trap and a DeathLink in one battle do not clash. The user finds none too harsh or too weak, so the yaml's lines can start equal. A boss battle was not tried yet.

**Built in round 230 (mod build 192d7d7e, apworld build e2511836; passed in game): the trap items.**
- Twelve items, "Slow Trap" and so on, with Archipelago's trap class. The item's ID is 992,000,000 + the skill, and the client sends `item <index> trap <skill>`.
- `trap_chance` (0 to 100; 0 by default then, 5 since round 233) turns that share of the pool's filler items (consumables, gil and MRP) into traps, the filler of the game's own chests too. `trap_weights` is one option with a line per trap, 0 to 100, all 10 by default. A trap at 0, or not listed, is left out.
- How many: the default yaml has about 165 filler items (20% is 33 traps), with librasanity 410 (82), with shopsanity too 625 (125).
- An excluded location can hold a trap, as it can hold any filler. That goes for the rare scans too.
- **Each trap goes off once a seed.** `state.trapsDone` in `ap_state.txt` is how far the casts have come; what waits is worked out from the seed's items. A restart keeps the waiting ones, and an older save loaded brings none back. On another PC the save has no `ap_state.txt`, so the traps it held already are dropped.
- The item feed names a trap when it arrives, before the battle. Decided with the user (2026-12-29): it stays that way, unlike a DeathLink, as a trap is a real Archipelago item. A shop slot, a chest and a skill list name one too, in the trap color.

**Round 230 passed (the user, 2026-12-29):** a full playthrough with traps, bosses and a trap from another player's game included, felt good. **Round 233 (the user; apworld build 5848bdbf):** `trap_chance` is 5 by default, about 8 traps in a default seed.

**To find out (round 31; not needed, as the cast works):**
- The parameters of those calls: `ffrap_functions CPP_BFL_Battle CPP_UnitParameter CPP_ContFxAddRandStatusCondition` in a battle.
- How to start a continuous effect on a unit: through a skill (Bad Breath's effect 1376), or by making a `CPP_ContFxAddRandStatusCondition` and adding it to the unit.
- Whether a status set at the very start of a battle is cleared by the battle's own setup.

## 25. Making the run more than picking up checks

**The concern (round 49, 2026-11-09):** the game feels like exploration only: go to an area, get the chests, go to the next. Battles in between are mostly grinding. The user pictures something like FF4 Free Enterprise, where bosses are the real fun and your current setup is what makes each one a puzzle. The hard part is MRP, which needs battles. The likely answer is sliders: grind as much as you like, then turn encounters off until you want more (idea 18).

Boss fights as checks (all 75 bosses, including story bosses, cave masters, optional bosses, espers, Arena ranks and battles, and Chamber of Arms awakenings) are built and archived in [docs/ideas_archive.md](docs/ideas_archive.md) and documented in [docs/bosses.md](docs/bosses.md). Round 218 (PR #4) made Chloe's weapon event a side quest location, which makes Dabih's Bow pedestal the 73rd. Hints bought with gil were dropped on 2026-12-07.

**Still open:**
1. **Bosses pay for growth.** Enemy and boss scaling and MRP retention are in (v0.31.0); dedicated bonus boss EXP and MRP payouts remain open.
2. **Bosses in a shuffled order.** Level sync makes any order fair. What you hold when you meet a boss is the puzzle.
3. **Random objectives each seed.** Configurable static objectives (characters, visions, Crystal Fragments) are in (idea 24); random per-seed objective rolls remain open.
4. **Traps and DeathLink** for multiworld spice (ideas 20 and 41).
5. **Party slots as items.** Start with one or two slots and find the others, if the party limit can be changed.

## 28. Character abilities as checks

**Idea:** party member abilities (Fire, Provoke, etc.) are locked until found in the multiworld. When characters level up and would normal get one or more abilities on that level, instead we would send checks to the server.

**Deferred to the 1.1 line (was v0.35.0) (the user, 2026-11-30),** with 30 and 45, for want of a filler design. The 2026-12-10 survey below shows party skills need none: each level location brings its own skill item. Party skills, vanilla, are planned for 1.1 ([docs/roadmap.md](docs/roadmap.md)).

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

More on synchro (2026-12-15, off-line, after round 204). The game calls the levels Mastery Ranks. Ranks 1, 3, 5, 7 and 9 give skills (130 in all: 92 passives, 38 actives), and 2, 4, 6 and 8 give stats. Rank 9 also gives stats and the Master Skill, "Spirit of Amelia": "Activates all of Amelia's Mastery Rank abilities" (`DT_MasterSkillData`, with `isRemovable` and an `equipCost` of 100, so it looks like a passive the member equips). Points for ranks 1, 3, 5, 7 and 9 are mostly 10, 95, 395, 1195 and 4195 to 5245. The skill ranks alone are 130 locations if any member counts, 1,040 if each of the eight members has their own.

**Mastery Ranks, decided with the user (2026-12-15):**
- A yaml option picks who earns the checks: any character (the first one to reach a rank sends "Camille Mastery Rank 3") or each character on their own ("Camille Mastery Rank 3 (Lasswell)"). Both get built; the user wants the second for very long seeds.
- A rank cutoff option, 7 by default. Ranks past it are not locations and give their skills as in the base game. At 7 that is 104 checks with any character and 832 with each; at 9 it is 130 and 1,040.
- Only the ranks with a skill (1, 3, 5, 7 and 9) count. The stat ranks stay the game's.
- The masteries come before mixed chaos, so its pool can hold their skills.

**How each character can have their own (off-line, 2026-12-15).** The ranks' rows are shared by the whole party, but the game lets one member at a time wear a Vision ("{VisionName} is currently equipped by {Name}"). So a Vision's rows can follow its wearer: the mod writes the rows for the items that member has, and writes them again when the Vision changes hands. The Master Skill may break this, as it works with the Vision off.

**Round 205 (mod build 19353ae2): the Mastery Rank probe, off unless typed.** `ffrap_mastery` takes the same words as `ffrap_awake`, over `DT_VisionSynchroMasteryData`, and its `point` writes one member's MRP into the save. Passed in round 205 (docs/playtesting_archive.md). What it had to answer:
- Whether clearing a rank's slot takes its skill away and leaves the rank alone, and whether the battle's rank-up window copes with a cleared row.
- Whether a skill written into rank 0 works with no MRP. Rank 0 is empty in every Vision and has five slots, one for each rank with a skill, so a received skill could sit there and never touch the rank the member earned. (`masteryPoint` 0 on the rank's own row would probably raise the rank shown, as it did the stars in round 202.)
- Whether the skills change at once when the rows do, and when the Vision changes hands.
- What the Master Skill does with the Vision off, and whether it follows the rows.

**Round 206 (mod build 4444f742, apworld build d8d364ab): Mastery Ranks, vanilla.** Passed with `each_character` (2026-12-15), but for the abilities menu (round 210). `any_character` passed in round 212.
- Options: `shuffle_mastery_ranks` (off, vanilla, and chaos since round 211), `mastery_rank_checks` (any_character, each_character), `mastery_rank_cutoff` (1 to 9, 7).
- Data: `gen_from_dump.vision_mastery` writes `data/game/vision_mastery.tsv`. `gen_apworld_data` makes `MASTERY_RANKS` in `data.py`.
- Locations `rank:<vision>:<rank>` ("Camille Mastery Rank 5"), or `rank:<vision>:<rank>:<unit>` ("Camille Mastery Rank 5 (Lid)"), for the Visions the seed gives and the members who can join. A check is sent once the save's MRP meets the rank.
- Items "Camille: Mastery Rank 5" and "Camille: Mastery Rank 5 (Lid)" (kind `rank`, game id unit * 1,000,000 + vision * 10 + rank, unit 0 for everyone's). One per rank, or progressive since round 222.
- Logic: the Vision, the member, and one more continent in reach for each rank (`RANK_CONTINENTS`: 1 for rank 1, up to 5 for rank 9). Boss logic does not count a rank's skill, so the items are useful, not progression.
- The mod (`awakening.GateRanks`): the skill of every rank up to the cutoff is cleared from its row, and a received one sits in rank 0. Stat ranks, ranks past the cutoff and the Master Skills stay the game's.
- With each character's own items, a Vision's rows are for its wearer. With nobody wearing it, they are for the first member with its Master Skill equipped (`RankUsers`). The fast tick writes them again when a Vision changes hands. A Vision nobody wears shows no rank skills in its list until someone puts it on.
- Full generation with the largest settings (each character, cutoff 9, both chaos modes) makes 1,845 locations and fills in about a second.
- Known and left: a Vision moved to another member leaves the old wearer's skill in the new one's menu list until the next battle. It can't be used.

**Round 222 (mod build 4ce0630a, apworld build 3e0ad6c8): progressive Mastery Ranks (the user, 2026-12-23).** Passed on UE4SS v3.0.1 and v4.0.0.
- Option `mastery_rank_items` (one_per_rank by default, or progressive), slot data for Universal Tracker only. The mod needs no setting: a progressive item is rank 0 in the game id, and `state.heldRanks` counts it as the Vision's next rank with a skill.
- "Progressive Camille Mastery Rank" and "Progressive Camille Mastery Rank (Lid)", with as many copies as the seed has ranks for that Vision.

**Round 207 (mod build 52cc031d): the checks and skills in the Mastery Bonuses list (the user's ask). Passed (2026-12-15).**
- The first build (c814cf61) froze the game as the list opened: its hook loaded the lock icon (see the lesson in CLAUDE.md). What a draw needs is now loaded on the tick.
- The list (`WBP_VisionSynchroMasteryList`) is the same widget in the equipment menu, at the moogle and in the battle result. The game builds it from the table: the Master Skill, then each filled slot by rank.
- So `GateRanks` gives it lines to draw on: a stat of +0 (`BaseParameter`, params `[11, 0]`, "AP+0") in each shuffled rank, and in rank 0 for each skill not received.
- `mastery_list.lua` writes over those lines: the scout with the Archipelago logo, lit once the rank is reached, and the missing skill's name with a lock. A received skill's line is the game's own, with its rank in place of "MR 0".
- Instant: the list is hidden for two frames after it is filled. Hooks on `SetSynchroLevel` and on its event graph draw the rows before it is shown.
- The member comes from the list's view model (`CPP_VM_Vision.RankProgression.UnitId`), so the lines are right for a member who isn't wearing the Vision.
- The list doesn't scroll, and 14 lines fit. A longer one is drawn smaller (15 lines at cutoff 7, 16 at 9).
- The game keeps a +0 stat as a row, and both hooks run.

**Round 208 (mod build 1f9b19bb): the user's asks after round 207. Passed (2026-12-15).**
- The lock is drawn at twice its size (`L.LOCK_ZOOM`, a render scale, so the text stays put).
- The Level Up window's scouts have the Archipelago logo (`G.LEVELUP.logo`, drawn by `G.IconLine` from `G.ColourBlock`). The logo marks a check in a list that also has the game's own rows.
- Checks for Mastery Ranks, awakenings and skill levels go out as they are reached. `state.checksDue` asks the fast tick to look once: a battle result's Mastery Bonuses or Level Up list was drawn, the field came back, or the moogle's screen is open (each half second). The look every 5 seconds stays as the fallback.
- Not built: a shop's scouted names hide the game's icon and leave its space empty. The logo would fit there.

**Round 210 (mod build 10f3e2fb): each member's own skills in the abilities menu. Passed (2026-12-16).**
- The bug (the user, after round 209): with `each_character`, everyone could equip the wearer's Mastery Rank skills, and nobody could once the Vision was off.
- The menu lists what every owned Vision's rows give the member at their MRP (read from the game's code). The rows are shared, so one set can't be right for all members at once.
- While the menu (`WBP_ActionEquipmentLayout_C`) is open, all the rows hold the items of the member it's on. The mod then calls `CPP_BFL_Unit:ExecuteUnitActionUpdate`, which makes the menu build its list again. When it closes, they go back to each Vision's wearer.
- Battles read a member's `equipSkillList` without looking at the rows, so an equipped skill keeps working with the Vision off.
- Abilities equipped through the bug stay equipped until the player takes them off.

**Round 211 (mod build b6034d00, apworld build ebce8b47): chaos. Passed (2026-12-16).** `shuffle_mastery_ranks: chaos` (2), as agreed with the user (2026-12-16).
- `locations.deal_rank_skills` deals the rank skills up to the cutoff over the Visions the seed gives. All 130 are different, so each is dealt once. Actives and passives are one pool, as rank 0's slots take either.
- Only the seed's Visions are in the deal, so no skill goes to a Vision the player can't get. Ranks past the cutoff keep their own.
- Pinned: Dual Spellblade (1414, Bartz's rank 7), the only rank passive whose description names its own Vision's skills.
- Four rank skills are on awakening levels too (Stagger Power +20%, Magic Counter, Dark Immunity, Critical Hit Rate +20%). No Vision is dealt one its awakening levels already hold, dealt or not.
- One deal for everyone with `each_character`; each member still needs their own item.
- Slot data `mastery_rank_deal` (the tracker takes it back); the client sends `cfg rankdeal`. `awakening.RankSkill` gives a rank's dealt skill to `GateRanks` and to the Mastery Bonuses list. The abilities menu reads the rows, so it needed no change.
- A Vision's Master Skill turns on its rank rows, so it should give the dealt skills (round 205 showed that it reads them live). Not tried in a chaos seed.

**Round 212 (mod build 7886577e, apworld build 73906f07): mixed chaos. Passed, and released in v1.1.3 (tester, 2026-12-16).** The last check, the effect of a passive that came as an item, passed on 2026-12-23. `mixed_skill_chaos`, one switch, built before v1.1.3 so that all the shuffled skills ship together (the user, 2026-12-16).
- It sets `shuffle_party_skills` and `shuffle_vision_awakening` to chaos. It sets `shuffle_mastery_ranks` to chaos only when that is on, as the ranks add up to 1,040 checks. So the slot data, the client and the tracker needed nothing new.
- `locations.deal_mixed_skills` deals one pool over the members' level slots, the awakening slots of the seed's Visions and, with ranks shuffled, their rank slots. Any slot takes an active or a passive. `swap_until_settled` is the swap loop the three older deals had each written out.
- The rules: nobody has a skill twice, counting what they keep. Pinned skills stay. A signature move stays on an awakening slot. Every Vision has an active before any awakening, as the mod's stand-in for a level not received must be one. Each capability the boss logic counts is on at least one awakening slot, since it does not count the ranks.
- Off-line findings, from the game's code:
  - **A member can learn a passive.** A battle builds a member's passives from the equipped ones, then the save's `passiveSkillIdList` (`GetMasterPassiveSkillList`), then the worn Vision's rows. So a learned passive is always on, at no AP. Seen in round 212 with Haste Opener.
  - **The 52 signature moves must stay on a Vision.** `GetUsableActiveSkillsByCommand` lists a member's active only if the skill's `belongCommandList` has the battle command. A signature move has -1 there (Braver, Rapid Fire, Warp-Strike), and only the Vision's own command lists it.
  - A skill's ID gives its kind: passives are 1000 to 1504, actives 210010 and up.
- The data: `SKILL_CAPS` replaces `VISION_SKILL_CAPS` and has the rank skills too, with `VISION_SKILL_NAMES` and `SIGNATURE_SKILLS`. Every member has an item for every dealable skill. Power Stagger is both an active and a passive, so the passive's item is "Power Stagger (Passive)".
- The mod: `awakening.lua` takes a dealt skill's kind from its ID, `G.SyncPartySkills` adds dealt Vision skills to a member (a passive to `passiveSkillIdList`), and `ffrap_skills give` and `take` work on passives.
- `tools/gen_poptracker.py` (idea 47) reads `SKILL_CAPS` too, so the pack's logic knows what a Vision skill dealt to a character does.
- 80 seeds over four sets of options kept every rule, and the 40 that were filled can all be won. About 3 in 10 of the members' skills are passives.

**Round 215 (mod build 9f8071e0): learned passives in the Skills list (the user, 2026-12-21). Passed (2026-12-23).** The user's Archwitch Fina had HP +20% from mixed chaos, and no menu showed it.
- The equipment menu's Skill List (`WBP_UnitSkillPanel_ActionList`) is filled by its Blueprint `SetActionIdList`, from the ids of the command picked on the left. Each entry (`WBP_ActionEntryBase`) looks its skill up by id with `FindActionData`, whatever its kind: the Resonance panel shows a master skill the same way. Passive rows have the same name, icon and description fields as active ones.
- `G.SKILL_PANEL`: a hook on `SetActionIdList` marks the list when it is on the member's first command (Skills) and the member has a passive it does not show. The fast tick calls `SetActionIdList` again with the passives after the actives. The call is not made from the hook, as it would run the hooked function again under UE4SS's Lua lock.
- Not known until it is tried: whether UE4SS turns the Lua table into the function's int array on both v3 and v4, and what the tooltip shows for a passive. A failed call is logged (`skill list: failed`).

**Round 209 (mod build 4df92025): the awakening checks in the Awakening Level tab (the user's yes). Passed (2026-12-15).**
- The star row above each level's skills (`WBP_VisionStatus_AwakeningLevel`, 500 by 50) has only its stars, 130 wide on the left. The check's item goes beside them, so the list has no more rows than before.
- `awakening.Stars` draws it on the fast tick with the stars (`CheckLine`), so no hook is needed. `G.ShrinkToFit` puts the line in a ScaleBox, as the game does for its shop names.
- It is lit by the save's `awakeningPoint`, as the gold stars are. A received item lights the blue star, not the line.

**Decided with the user (2026-12-11), for the 1.1 line:**
- Limit Bursts are never shuffled, in either mode: each member keeps their own. Every other skill is shuffled, the level 1 spells too.
- A yaml option sets a level cutoff. A skill learned past it is not a location, and the member learns it as in the base game. The highest useful cutoff is the highest level any member learns a skill at (61), which shuffles them all.
- A yaml option picks one item per skill or progressive skills (each member's next skill in level order), as other Archipelago worlds do.
- With Limit Bursts out, chaos mode loses its biggest animation risk. Other member-named skills (Fina's Pray, `フィーナ_AB小_いのり`) still need the animation probe, or chaos leaves them with their member.

**Decided with the user (2026-12-14), before step 1:**
- The option is off by default, like every location group since v0.33.0. The default level cutoff is 40.
- The default item mode is one item per skill ("Rain: Tackle"). Progressive is the other choice.
- `early_healing_vision` is extended: a healing skill item for a starting member, placed early, also meets it.

**Counts (2026-12-14, from `dump/`):** the 8 level tables hold 127 skills, 15 of them Limit Bursts (`belongCommandList` 10; two per member, one for Lid). With the story's Holy and The Power Within (Enterprise Airstrike is a Limit Burst and stays), 114 skills are shuffled; Archwitch Fina's Witching Hour and End Witching Hour (both level 6) go as one item, which makes 113 locations. Eight are past level 40, so the default cutoff leaves 105. Meteor (220350) is in two tables, Archwitch Fina's (55) and Sakura's (56): one item for each member. The Mechabo skills learned at level 1 (Kick, Escape) are in Lid's table; the quests' rows give the rest.

**Built (round 189, mod build c428e6d4, apworld build ee87a27a): party skills, vanilla.** Passed in round 189 on two seeds (one item per skill, then progressive), but for the battle menu probe.
- Options: `shuffle_party_skills` (off, vanilla; chaos can be its next value), `party_skill_level_cutoff` (1 to 61, 40), `party_skill_items` (one_per_skill, progressive).
- Data: `gen_from_dump.party_skills` writes `data/game/party_skills.tsv` (every level, story and Mechabo quest skill, Limit Bursts marked). `gen_apworld_data` makes `PARTY_SKILLS` in `data.py` and `FFRArchipelago/Scripts/skills.lua`.
- Locations `skill:<unit>:<skill>` ("Rain Level 3: Tackle"), for members who can join. Each needs its member and the continents (and Airship) of the boss tier at its level: to 20 tier A, to 39 B, to 49 C, past that D.
- Items "Rain: Tackle" (kind `skill`, game id unit * 1,000,000 + skill), or "Progressive Rain Skill" (kind `progskill`). A skill the boss logic counts is progression, the rest useful. The six Mechabo quest skills go in the pool in place of filler, always one item each (in the option's text since v1.1.6, after the user asked).
- Boss logic: with skills shuffled, a capability counts from each skill that gives it once its item is in (a progressive one with as many copies as its place). Limit Bursts and skills past the cutoff count by level as before. Mechamog Scan is its item.
- `early_healing_vision` picks from the healing Visions (visions shuffled) and the starting members' healing skills (skills shuffled; with progressive items, each member's first, with that many copies).
- The mod: `G.LevelTableRows` (was `StoryLevelRows`) clears shuffled skills from the level tables and puts them back on a save not linked to the seed. `G.SyncPartySkills` puts received skills on each member and takes the rest off, every status pass and when an item comes. `G.SkillsReached` sends a skill's check once a joined member's level reaches it. `ffrap_skills` is the probe.
- `-1` slots in the middle of a level row did not upset the Level Up screen (round 189).

**Round 190 (the user's asks after round 189; mod build 607e19a5, apworld build bb272613):**
- The battle result's Level Up window lists a member's level table (`WBP_Btl_Result_UnitAbilityList` calls `GetUnitLevelUpSkills`). A received skill now goes back in its level row (`G.LevelTableRows(on, cutoff, held)`, `state.heldSkills`), so the list shows it. The game may give it again when the member reaches its level, so `G.SyncPartySkills` brings a skill listed twice down to once. The log names Archwitch Fina, not her table ("Darkfina").
- Logic: round 189 put levels 1 to 20 in boss tier A, all in sphere 1, so an item needed to go on could sit at level 20. Archipelago's `progression_balancing` works by sphere and cannot tell them apart. Decided (the user): one more continent each ten levels (`SKILL_LEVEL_CONTINENTS`): to 10 the start only, 11 to 20 one more, up to 41 to 49 with four more, past 49 tier D. Since round 204 they are continents the player can get to, not unlocks held.
- Location names are the level only, "Rain Level 3", since chaos mode moves the skills (the user). Lid's two level 1 skills are "Lid Level 1 (1)" and "(2)".
- Two probes in the test plan: the battle menu after a member's last-used skill is taken off, and one member using another's skill.
- Passed in round 190. Both probes passed: taking a skill off left the battle menu working, and five members used another member's tied skills (Pray, Tackle, Banishing Raid, Mechabo Kick, Stygian Scythe) with no trouble. So chaos moves every shuffled skill.

**Round 191 (mod build a1e641b6, apworld build cba5b5a0):**
- The Level Up window shows each skill slot's scouted reward, colored and named for its slot like the other scouts ("Alice's Hookshot"), in place of the received skills (the user's ask after round 190). Hooks on the list widget (`G.LEVELUP`, `G.LevelUpHooks`): `SetNewAbilityList` puts the member's shuffled slots back in the level table just before the list is built and marks those reached in this battle New; `CreateAbilityList` empties them again right after; each entry's `SetUnitLevelParameter` writes the scout's text. `state.levelUpFast` colors three rows a pass. Round 190's received skills in the level rows and its de-duplication are gone (`G.LevelTableRows(on, cutoff, showUnit)`).
- Chaos mode, `shuffle_party_skills: chaos`. `locations.deal_skills` deals the shuffled skills of the members who can join over their level and story slots at generation: a random shuffle, then swaps until no member has a skill twice or one they learn anyway past the cutoff. Witching Hour stays with Archwitch Fina (it switches her form), and Limit Bursts and the Mechabo quest skills stay as in vanilla. `locations.apply_skill_deal` makes `world.party_skills`, which the logic (`world.skills_by_capability`) and `early_healing_vision` read.
- Items: every member has one for every level or story skill ("Sakura: Tackle", 902 skill items); a skill's capabilities are the same on any member. Slot data `party_skill_deal` (location key to skill) goes back through `take_slot_data` for Universal Tracker, and the client sends it as `cfg skilldeal unit:slot=skill,...`.
- The mod: a progressive copy teaches the skill dealt to its slot (`state.heldSkills`). `G.SyncPartySkills(held, cutoff, chaos)` checks every member's list for every shuffled skill, but for one the member learns past the cutoff.
- Mostly passed in round 191: chaos skills showed and worked on their new members. The Level Up colors came in one row a tick and stuttered the field: the hooks were registered again after each map load and every copy ran (12 by the first level up). Round 192 (mod build 6271b384) registers them once and colors each row in its entry's hook. Passed in round 192, with progressive chaos and Universal Tracker; shipped in v1.1.1 (tester).

**Chaos mode, the plan (2026-12-14):**
- `DT_SkillData` ties 61 of the 120 shuffled skills (Mechabo quest skills included) to their member: `mimicableUnitId` is the member, and the row is named for them (`フィーナ_AB小いのり`, Pray). The other 59 are spells the Visions teach too (Fire, Cure, Protect), which anyone can cast. A few member-named rows have no `mimicableUnitId` (The Power Within, Witching Hour, Hide, Overclock).
- Round 190's probe 2 gives members another's tied skills. If they work, every shuffled skill moves; if not, the tied ones stay with their member and only the Vision spells move.
- The shuffle is a deal of skills over the members' level slots at generation: each member keeps as many skills as before, nobody gets one twice (Meteor is in two tables), Limit Bursts stay. A location stays its slot ("Sakura Level 6"); the item is the skill on its new member ("Sakura: Tackle"). Progressive items follow the new slots' levels.
- The mod's `SyncPartySkills` works from the deal (slot data) instead of `skills.lua`'s owners. (Built in round 191; the Level Up window shows scouts instead of dealt skills.)
- Logic counts a skill's capability for its new member. `early_healing_vision` looks at the starting members' dealt heals.

**Suggested order:**
1. Party skills, vanilla (round 189).
2. The animation probe, then chaos (rounds 191 and 192, v1.1.1).
3. Vision awakening.
4. Mastery Ranks (synchro).
5. Mixed chaos.

Step 1 needs none of the Vision answers and can ship alone.

**Vision awakening, decided with the user (2026-12-14), before step 3:**
- Each Vision's awakenings 1 to 3 are locations, 78 in all ("Amelia Awakening 2"). The check is sent when the Vision's `awakeningPoint` goes up in the save, which the moogle does when the player spends the Magicite.
- The items are progressive per Vision by default ("Progressive Amelia Awakening"), since awakenings come in order. One item per level is the other choice.
- `shuffle_vision_awakening`: off (the default), vanilla or chaos.
- Vanilla: each Vision keeps its level 0 kit (its unawakened skills), and levels 1 to 3 come from the items.
- Chaos is all chaos (the user): the level 0 kits are dealt too, so a Vision may start with skills from another. `early_healing_vision` must then look at the dealt level 0 heals.
- The plan, in rounds: the probe (197), vanilla (198, fixed in 199 and 200), chaos (201), the Mastery Ranks (probe in 205, vanilla in 206, their list in 207 and 208, the awakening checks' lines in 209, the abilities menu in 210, chaos in 211), then mixed chaos (212).

**Counts (2026-12-14, `data/game/vision_awakening.tsv`):** 505 skills over the 26 Visions' 104 rows (318 active, 187 passive), 145 of them at level 0. A row has 8 slots and uses at most 7. A Vision has 16 to 22 skills over its four rows. Every shipped row's `masteryPoint` equals its `Level`. Some passives belong to a Vision's weapon (Amelia's Dual Guns), which chaos must look at. A Vision's `finishBlowSkill` (`DT_VisionItemData`) is not in these rows and stays.

**Round 197 (mod build 36beef41, apworld build 3f837b4a): the probe, off unless typed.**
- `gen_from_dump.vision_awakening` writes `data/game/vision_awakening.tsv` (Vision, level, masteryPoint, slot, active or passive, skill, name).
- `FFRArchipelago/Scripts/awakening.lua` holds Vision awakening, out of `main.lua` and `game.lua`. For now it is `ffrap_awake` only: it lists the save's Visions with their `awakeningPoint`, each member's `equipVisionId` and the rows. It also writes a row's `masteryPoint` or `Level`, one slot's skill (and its kind), or a Vision's `awakeningPoint`. Each write is one field in place and keeps the game's value; `reset` puts them back, and a reloaded table gets them again.
- What the probe must answer: whether a row's skills follow its `masteryPoint`, so an item can switch a level on (0) or off (4) with one integer; whether the moogle's screen still works with the rows changed; and whether a skill written into a slot works in battle, from another Vision or from a party member, and a passive into an empty slot.
- Passed in round 197. `masteryPoint` 0 gives an unawakened Vision a level's skills, and 4 takes them from an awakened one. The moogle still works with rows changed: it takes the Magicite and raises `awakeningPoint`. Another Vision's skill, a member's skill (Tackle) and a passive in an empty slot all worked in battle, followed the Vision between members, and stayed through map changes.

**Mixed chaos (the user, 2026-12-14, after round 197):** a mode that deals party skills and Vision skills from one pool, now that a member's skill works on a Vision.
- What is known: any active skill works in a Vision slot (round 197), and any member's skill works on another member (round 190). A passive a member has equipped works with its Vision off (`equipSkillList`, round 210). Not known: whether a member can learn a passive without the Vision (`passiveSkillIdList`), so that the abilities menu offers it. Round 212 found in the game's code that a battle reads that list, so passives mix too.
- The pools: 120 party skills (Limit Bursts out) and 318 Vision actives. A deal keeps each slot's count, so the members' levels would mostly get Vision spells. Locations and items do not change: a member's level slot is still "Rain Level 3" with a "Rain: <skill>" item, and a Vision's row is still its awakening item.
- Rules carried over: Limit Bursts and Witching Hour stay; no member and no Vision gets a skill twice.
**Round 198 (mod build 37903158, apworld build 0b746d75): vanilla.**
- Options `shuffle_vision_awakening` (off, vanilla) and `vision_awakening_items` (progressive by default, or one_per_level), in their own option group.
- 78 locations, "Amelia Awakening 1" to 3 (`awaken:<vision>:<level>`), only for the Visions the seed gives: all 26 with visions shuffled, else 18 to 25 (Sephiroth never). The check is the save's `awakeningPoint` reaching the level (`awakening.Reached`).
- Items: "Progressive Amelia Awakening" (AP id 970,000,000 + vision * 10) or "Amelia: Awakening 2" (+ level). Progression when the level's rows hold a capability the boss logic counts.
- Logic: an awakening needs its Vision and one Magicite of each tier up to it. The moogle takes the Magicite, so the Vision k-th in a per-seed order (`awakening_order`, in slot data for the tracker) needs k of each tier. The pool gets enough Magicite for every Vision, in place of filler. Boss logic counts a Vision's awakened skills from the items, not from Magicite.
- Mod: `cfg awaken`, item kind `awaken` (vision * 10 + level, 0 for progressive). `awakening.Gate` wrote `masteryPoint` 0 for a held level and 4 for the rest.
- Round 198 in game: one Shard took Firion from no stars to three, with all three checks and skills. The moogle raises `awakeningPoint` to the next row's `masteryPoint`, so the 4 let it jump past every row.

**Round 199 (mod build 4ff7a165, apworld build b71be65c): the game's stars.** Decided with the user: the check needs the stars (Magicite at the moogle), and an awakening's skills need its item as well. `masteryPoint` stays the game's. `awakening.Gate` clears the slots (parameterType None) of each awakening row whose item has not arrived and puts the game's slots back once it has; it keeps each row's game slots as first read. Boss logic counts a Vision's awakening from the item and the Magicite (`boss_logic.awakening`) together.
- Round 199 in game: with every awakening row empty, the moogle saw nothing to awaken. A Shard lit Lightning's first star, but no star was saved and no check went out. The screen finds the next awakening from the next row's skills.

**Round 200: a stand-in skill.** An un-received row keeps slot 1, holding a copy of the Vision's first unawakened active skill, so the game still sees an awakening there. The other slots are cleared. Passed in round 200 (mod build dcf193a1, apworld build 659007f7): one star and one check per Magicite, and the item restores the row. Vanilla is done; chaos is next.

**Round 201: chaos.** `shuffle_vision_awakening: chaos` (2).
- `locations.deal_vision_skills` deals all 26 Visions' skills, levels 0 to 3 (`data.VISION_ROWS`, new), over every Vision's filled slots. Actives go to active slots and passives to passive slots, so each row keeps its kinds and every Vision keeps an active at level 0 for the stand-in. No Vision gets a skill twice.
- Pinned (the user: Dual Guns "is for her skills specifically"): `PINNED_VISION_SKILLS`, the passives whose description (dump/text, `ST_PassiveSkillDescription`) names their own Vision's skills or traits. Examples are Amelia's Dual Guns and Trigger-Happy, Zidane's Steal passives, Noctis's Warp-Strike ones, Bartz's Spellblade pair, and Charlotte's Throw Down the Gauntlet with the Knight of the Sacred Frost it needs. 34 of the 187 passive slots.
- Logic: `world.vision_sources` (capability -> Vision -> lowest level), rebuilt from the deal with `data.VISION_SKILL_CAPS` (new). `has_capability` and `early_healing_vision` (`boss_logic.healing_visions`) read it. An awakening item is progression when its dealt levels hold a counted skill.
- Slot data `vision_skill_deal` (the tracker rebuilds it); the client sends `cfg awakendeal` ("vision=level 0 skills/1/2/3", slots by "."). `awakening.Gate(held, deal)` writes every row's dealt skills, the unawakened row too, and takes the stand-in from the dealt level 0.
- Round 201 in game (mod build 6df608c4, apworld build fb55a09a): the deal, the pinned passives and the stand-ins worked. An awakening's item showed its skills locked until the stars came too, and the user wanted the item alone to work.

**Round 202: the item alone.** A received row gets `masteryPoint` 0 (on with no stars, round 197). While the moogle's screen (`WBP_VisionUpgradeLayout_C`) is open, every row has the game's `masteryPoint` again, so an awakening still raises the stars by one; main.lua's fast tick runs the gate as the screen opens and closes (`state.moogleFast`). Boss logic counts a shuffled awakening's skills from its item alone, with no Magicite (`has_capability`). Passed in round 202 (mod build 51e16bdd, apworld build 793c1113).

**Round 203: the stars (mod build 7b3ca2f5).** The game's star count is the highest level whose `masteryPoint` is met, so after round 202 a received level was a star in the menus and not at the moogle. `awakening.Stars` (fast tick) draws each star row instead: gold from the save's `awakeningPoint`, and a small blue star for an awakening whose item has arrived. One widget, `WBP_VisionAwakeningLevel_C`, draws the stars in every menu. The line above each level in the skill list showed only that level's stars (until round 204). The gold star's art fills its 64x64 frame and its color is baked in, so a tint or a glow behind it would not show; the mark is an Image of the mod's own on top, made like the title logo. Partly passed in round 203: only the first star of a row was drawn, and the list cards were not drawn at all.

**Round 204: every star (mod build 7244e689, apworld build 663f4af4).** The star row's grid has a spacer between two stars, which ended the drawing, and a list card has the Vision where its star row has only a level. Both are handled, every row keeps its three stars, and the moogle's cards read their price again as its screen opens. The same round's logic fixes: an unlock counts toward a boss tier or a party skill's level only once its continent can be reached (`boss_logic.reaches_continents`), and Odin's Shadow and Bahamut are behind Lux. The stars passed in round 204; the logic waits for a later run.

- Decided with the user (2026-12-14): one switch, `mixed_skill_chaos`, on top of the two shuffles. It comes after the Mastery Ranks (2026-12-15), so its pool can hold their skills too. It deals party and Vision skills from one pool and turns both shuffles on in chaos mode, whatever they say, so one setting is enough.

## 30. Libra options

**Idea(s):** Users have expressed interest in a "Librasanity" option, which basically means there's a check in the multiworld for scanning each enemy. This would introduce a bunch of extra locations, which would need lots of filler to be populated (gil, consumables, magicite, etc.). To help this out, I would want to introduce some supporting stuff:
- start with all characters knowing Libra
- all characters can learn Libra, either naturally or via AP items

Along the same lines, I would also want an option for players to start with all enemies already scanned. If this option is enabled, it would need to disable Librasanity though, otherwise the player would send out hundreds of checks immediately - unless we could set it up where the game needed to "see" the enemy to trigger the check. That's probably more work, but probably doable. Eventually I think I would also want an Enemysanity option, very similar where you get a check for each time you defeat a unique enemy.

**Planned for the 1.2 line (the user, 2026-12-28)** as its main feature ([roadmap](docs/roadmap.md)).

**Found off-line (2026-12-28):**
- **A scan is in the save.** `unitList` has 558 records, one per unit: `SaveId`, `IsAnalyzed` (scanned), `defeatNum` (wins over it) and `analyzedElments`. A scan check is a read of `IsAnalyzed`, and an enemysanity check is a read of `defeatNum`. For every enemy of a random battle, `SaveId` is the unit's own ID.
- **261 enemies are in the random battles** (`encounters.tsv`), and each of the 101 encounter tables is used by a box on a map. The boxes are not in `dump/`; `dotnet run --project tools/dump_game -- maps --classes Encount --out <folder>` writes them.
- **About 255 can be checks.** Arachne, Zoldaadian Soldier, Gargoyle and Gremlin are only in boxes whose story condition is over at 8000. Crimson Pot and Azure Pot have a ratio of about 0.
- Nine enemies come up in fewer than 1 battle in 10 even in their best area.
- **Who has Libra (210220):** Nichol at level 2, and five Visions from the start (Leah, Ayaka, Aileen, Cloud, Vaan). It costs 1 MP, has one target, and its data lets any member use it.
- The Analysis Hammer (10419) and Noctis's Scan and Strike (1399) add damage against a scanned enemy, so starting with every enemy scanned makes them stronger.
- FFR Bestiary reads the same flag and lists scanned enemies by area, so it already shows a player what is left. The README should name it.

**Decided with the user (2026-12-28):**
- No boss scans: a story boss is fought once, so its scan could be missed for good. Boss re-fights (79) could change that.
- A yaml option for who has Libra: everyone (the default), one item that teaches the whole party, or as in the game.
- The option to start with every enemy scanned cannot be on together with Librasanity.
- The new filler is gil, useful consumables, MRP (80) and traps (20). **No extra Magicite:** the seed's own copies and `extra_magicite` already set how much there is, and having little is what makes a player think about where to spend it. Gil gets a large share, more so with shopsanity on.

**Built in round 225 (mod build d58c4253, to test):** `ffrap_libra`, a probe (`libra.lua`). `watch` logs each battle and each record that changes, `give` puts Libra on every member's skill list, and `mark` writes `IsAnalyzed`.

**Round 225 passed (2026-12-28):** the save gets `IsAnalyzed` as the battle ends, on a win and on an escape, and a lost battle keeps nothing. All eight members can use Libra. `IsAnalyzed` alone shows details, not weaknesses: those are in `analyzedElments`.

**Built in round 226 (mod build aeeb8fe1, apworld build c219b300; passed in game):**
- `librasanity`: 246 locations, `scan:<unit>`, named after the enemy and the place it is most common ("Scan: Goblin (...)"). The boxes and their enemies are in `data/game/encounter_boxes.tsv`. Logic asks for Libra and any one place the enemy is met. Eight enemies under 1 battle in 10 hold only filler.
- Fewer than the 255 guessed above: nine more are only on maps closed at story 8000 or with no way in.
- `librasanity_libra`: everyone, item or vanilla. Vanilla follows the shuffled skills and Visions, and turns into everyone, with a warning, when nobody in the seed would have Libra.
- `start_with_enemies_scanned`: writes `IsAnalyzed` and all eight elements for every enemy and boss, once for each loaded save. Off with librasanity on.
- Filler: 40% gil, 40% consumables, 20% MRP. With shopsanity on, 50, 30 and 20. No Magicite is added. Traps (20) come next.
- `ffrap_libra` lists the enemies left, by area.
- Assumed, not known: on foot, the world map's small boxes with a priority of 500 or more need the Airship, and the Crystal Tower's deeper boxes are past Behemoth.

**Asked after round 226 (the user, 2026-12-28): with `librasanity_libra: item`, no one has Libra until the item arrives.** Nichol and the Visions included, so no scan check can be made before it. The logic already asks for the item; the game still lets those six scan early.
- Found off-line: six sources, all of the one skill 210220. Nichol at level 2, and Leah, Ayaka, Aileen, Cloud and Vaan before any awakening. No gear and no Mastery Rank has it. "Libra Lenses" (12009) is only a name in the text, with no item.
- Each of those Visions has another active before awakening, so clearing its Libra slot leaves it one.

**Built in round 227 (mod build 9bd7383d, apworld build b81a02b1; passed in game):** with `librasanity_libra: item`, the Libra item is the seed's only Libra.
- Not shuffled: the mod takes Libra off Nichol's list and level row, and out of the five Visions' rows (the skills after it move up, as no row of the game's has a gap). The Visions' come back with the item.
- Party skills vanilla: the item takes the place of "Nichol: Libra". Nichol's level 2 is still a check. With progressive skills he has one copy less, and the logic and the mod both pass over Libra.
- Chaos and mixed chaos: another active skill of the same deal, picked at random and never a signature move, is dealt for each Libra (decided with the user).
- No scan of the same player can hold the Libra item. Minimal accessibility could put it there, where nothing could reach it.
- In `everyone` mode too, Nichol's level row no longer gives Libra, as the game would give it a second time.
- The PopTracker pack counts Nichol's progressive skills with Libra in them, so it needs this rule when it gets the scans (47).

**Asked and built in round 229 (the user, 2026-12-29; apworld build 8ceb783c; `false` not tried in game): `exclude_rare_scans`**, on by default. The eight enemies under 1 battle in 10 hold only filler, as before. Off, they can hold anything, for players who like the hunt. An enemy met only in excluded regions still holds only filler.

**Left:** enemysanity (`defeatNum`).

## 45. Quest second rewards, and stat bonuses as items

**From the user, 2026-11-19 (round 97).** A quest with two rewards gives both as Archipelago items, to make quests worth doing. Leave out the stat bonuses, unless they can be items too.

**Built (round 98, build 22b9afbc, v0.30.0 `0662c63`):** 17 quests give a second reward (8 gil, 2 an item, 7 a vision), and each is a location of its own, `quest2:<id>` (docs/side_quests.md, section 6).

**Round 106 (mod build 5f911663, shipped in v0.32.0 `c2e8b3a`):** the pop-up's two names touched (the user). The second now has 10 px of space above it.

**To find out (stat bonuses only; second rewards and pop-up spacing shipped):** what writes a character quest's stat bonus ("Attribute Bonus: Fina" in the Rewards list, an ID 0 entry). If it is a field of the reward row, a stat bonus could be an item the mod applies when it comes in. Not looked at yet. Deferred to v0.35.0 with 28 and 30 (the user, 2026-11-30).

## 46. Supporting custom vision mods

**Idea:** Many users have asked for the ability to use custom visions in the AP mod. I haven't looked into how custom visions are done in-game and what sorts of data tables they manipulate, so I don't know how feasible this is technically. We'd also need to think through how this could work functionally in the game. Without having dynamic custom locations, I'm not sure that we could support more than the base number of visions that FFRS has. I do think (and users have suggested) that we could possibly just take the user's full list of available visions (base + mods) and put them into the pool, either with amount caps (pool of 50 total visions gets truncated to 26 for the final available pool), or possibly sacrifice some filler for others. I lean towards truncating to 26, but open to exploring other options.

**Research:** I believe most custom visions are created with https://github.com/FFBE-JP-Translation/FFR-Vision-Studio, though I'm sure there are other methods. An example of a custom vision mod: https://www.nexusmods.com/finalfantasyresonance/mods/321
## 47. A PopTracker pack

**From the user and a tester, 2026-11-22.** [PopTracker](http://poptracker.github.io/) is a map-based tracker with Archipelago auto-tracking. Players like it for the overview a map gives. On the list, not a priority ([docs/roadmap.md](docs/roadmap.md), milestone 5).

**Known so far (PopTracker's PACKS.md and AUTOTRACKING.md):**
- A pack is a folder or zip: `manifest.json`, `scripts/init.lua`, JSON for items, locations, maps and layouts, and the images.
- Logic is rule strings in the locations' JSON: comma-separated codes are AND, array entries are OR, `item:3` is a count, `$func|arg` calls the pack's Lua, `@location/section` reuses another location's rule.
- Map pins are `map_locations` with x and y in the map image's pixels.
- Auto-tracking: the variant's `ap` flag, then `Archipelago:AddClearHandler` (gets slot data), `AddItemHandler` and `AddLocationHandler`. The pack maps Archipelago's ids to its own codes itself.
- Universal Tracker already rebuilds our logic from slot data (round 72), so players have a logic tracker today, without a map.

**Tooling built (2026-12-16, contributor support for Lostii):**
- `tools/dump_game -- textures <prefix>` decodes `UTexture2D` assets directly to transparent PNGs (used for `MapCapture`, `Wld`, `Icon/Map`, `Icon/Vision_Face`, and `Picture/Char`: 606 PNGs extracted).
- `tools/gen_poptracker.py` generates a complete PopTracker scaffold into `dist/poptracker/` from `apworld/ff_resonance/data.py` and `boss_logic.py`: `manifest.json`, `items/items.json`, `items/settings.json`, all 2,464 locations grouped in `locations/*.json`, `scripts/autotracking/*.lua`, `scripts/logic/logic_data.lua` + `logic.lua` (transpiled directly from `boss_logic.py`), `map_coords.json` preservation across regenerations, `reference/maps_with_checks.csv` (100 maps with checks, 90 empty maps skipped), `reference/locations.csv`, and filtered PNGs (`reference/maps/` and `images/icons/`).

**Map layer and tracker panel (2026-12-17, contributor SoriiOnABudget, world and mod 1.1.4):**
- Each map picture's world box is in `DA_MapLandCapture` (`MapLandCaptureDataMap[map].AreaLandCaptureDataMap[area]`: `WorldLocation`, `BoxSize`, `CaptureCameraHeight`, `BasePriolity`, the texture). The picture is a square capture, its side the box's longer edge, centred on `WorldLocation`, with capture X = actor y and capture Y = -actor x. That fits 452 of 459 chests and field items, and the pins sat on the floor when checked by eye.
- `tools/place_poptracker_pins.py` reads that table (`data/game/land_capture.tsv`, written by `tools/gen_from_dump.py`) and writes the pins, one map tab per picture, the world map tabs named by continent ("World Map - Grandshelt"), and `scripts/autotracking/map_areas.lua`. 420 of the 426 checks with a position get a pin; the 3 Crystal Tower "Invisible Path" checks and 3 open-sea Radar Treasures lie outside every picture. A pinned check becomes its own child location, so each chest has its own pin.
- The map follows the player: the mod writes `where <map> <x> <y> <z>` on each map change and after a move of 200 units (400 until round 218), the client puts it in data storage under `ffr_where_<team>_<slot>`, and the pack opens the tab of the picture the player stands in (the same choice as the pins).
- The items panel has tabs: the party's tall menu pictures (`Picture/Char/Long`), the Visions (faces from `Icon/Unit_Face_Timeline`, as Sephiroth is only there) with their stars, the key items, the story and cave bosses lit once beaten, and the Armaments with each item type's icon from `Icon/menu`. The bosses moved to the first tab, under the key items, in two groups (story, cave), as there was room to spare at 1440p (the user, 2026-12-18). The tabs are now Items and Armaments. The pack has two variants, picked when it is loaded: Standard (1440p and up, about 1,300 px tall) and Compact (1080p, smaller pictures, the bosses at 40 px on the first tab too, `layouts/items_compact.json`, chosen in `init.lua` by `Tracker.ActiveVariantUID`) (the user, 2026-12-18). The bosses are 2D sprite sheets (`Chara/monster/monster<NNN>/monster<NNN>_tex`), not models. Some hold whole frames, others loose parts the battle puts together. `tools/crop_boss_sprites.py` cuts one frame per boss from the boxes in `tools/boss_sprites.json` (chosen from the sheets' transparent gaps and checked by eye: 45 of 48; Siren, Aether and Leviathan are loose parts and keep their face) into the local pack; a boss with no whole frame keeps its face (2026-12-18). The top row's progression items got icons from `Icon/menu`, picked by eye, as the game gives every valuable the key icon (`DT_ItemIcon` has one icon per category; no radar or tablet icon exists) (2026-12-18). In the tracker's logic a boss lit in the panel counts as beaten, so the places past it open (`BEATEN_BOSS_CODES`; the user, 2026-12-18: the Forest Path stayed red past Ignis). The apworld still asks only for the strength check. Each variant's name ends with the pack's build stamp (`v<world> build <hash>`), as PopTracker's title bar shows the variant name but never the version (the user, 2026-12-18). A Vision's stars are gold (#ffd700), 14 px, centred, on a dark strip, as white stars were lost on the silver frame (the user, 2026-12-18; the colour needs PopTracker 0.31). Beta from 2026-12-18: player guide in `docs/poptracker.md`, open checks in `docs/playtesting.md`. The release zip carries the game's art, as a GitHub release asset (the user's decision, 2026-12-18). PR #3 review (2026-12-18): the pins are built from `data/game/land_capture.tsv` (`gen_from_dump.py`, from `DA_MapLandCapture`), `run_all.py` runs the tools tests with the lupa Python, and `test_main.py` covers the `where` and `stars` lines. The chocobo item is the game's grey map icon tinted chocobo yellow when the pack is built (`TINTED_ICONS`, the user, 2026-12-18). A Vision's stars are the more of the save's `awakeningPoint` (the mod's `stars` line, in data storage under `ffr_stars_<team>_<slot>`) and its awakening items received. The nine continent unlocks were the same grey town icon (the user, 2026-12-20). Each is now tinted after the user's list of each continent's look (`CONTINENT_LOOKS`: Grandshelt meadow green, Lanzelt desert sand, Kolobos beach turquoise, Dirnado lightning yellow, Olderion pastel water blue, Zoldaad lava orange-red, Mysidia snow white, Gronoa decay purple, Pharm cherry-blossom pink, agreed by the user) and shows a three-letter name (GRA, LAN...) printed into the picture (`bake_label`, a 5x7 pixel font), as a script-drawn name was missing until the pack connected. Crystal colours were offered and turned down. The game's text (`ST_C03_330_01`, `ST_C05_510_01`) names eight Crystals: Grandshelt Earth, Dirnado Wind, Olderion Water, Zoldaad Fire, Pharm Lightning (destroyed long ago), Mysidia Light (the Ice Crystal is rumoured there, also destroyed), Gronoa Dark; Lanzelt and Kolobos have none. World map entrance pins follow a door's `destinations`, not its `toMap`, which can be a leftover (2026-12-20): the Warrior of Light's Crystal was pinned on Kolobos's sanctum door (Terra's), red while the user stood in it, and doors that all said 10200 left most sanctums with no pin. Each map tab off the world map now shows the whole location (2026-12-20, the user: one part alone jumped "like a puzzle"): `place_poptracker_pins.py` joins the parts of a map whose pictures lie side by side (cells covered, `joined_members`, at most 25% shared, and touching or overlapping: a town's houses lie far off in the level and made Mitra a long strip in v16), the tab's own part bright and the others at 40% opacity, and pins each check on every tab that shows its part. Another floor in the same place, or an overview of the whole, stays out. The world map is unchanged. Sanctum interiors still have no tab (their Crystal has no position). A location with no door on the world map takes the door of the nearest map that has one, up to 3 doors away (`nearest_entrance`; Grandshelt Castle had no pin, 2026-12-20). A map with no tab follows a map of the same name whose capture boxes hold its own (`map_aliases`): the castle is 2014 early in the story and its checks are on 2012, so the tracker did not follow inside. The real cause in the user's game: the mod reports the castle as 2002 and the capital as 2001 (GetSameMapId), which are not maps of their own, and `map_areas.lua` had no entry for them; it now has one for every sameMapId. Every part a whole picture shows now gets a tab of its own, so the part the player is in lights up: the castle's throne room had no check, so no tab, and the middle floor lit while the user stood in it (2026-12-20). Empty rows and columns wider than 24 px are cut out of a whole picture (`squeeze`), as the castle's floors lay far apart on a mostly black tab. A town's or dungeon's world map pin now lists its pinned checks too, as sections that refer to the checks' own (`ref`): PopTracker colours a pin by its own sections only, so Mt. Thunderclap's pin stayed grey with chests open inside (the user, 2026-12-20). Every door of a location on the world map gets a pin (`world_doors`, doors closer than 600 counted once), not only the first: Mt. Thunderclap has five. A check whose point lies in two world map pictures' boxes goes on the one that shows land there (`shows_land`): a Gronoa shiny (Far-NE Peninsula SW of Humbaba Cave) sat in the black sea of Dirnado's picture (the user, 2026-12-20). The same rule picks the right floor in a cave whose floors' boxes overlap. `tools/check_poptracker_pins.py --pack <pack>` lists every pin of a built pack that sits on an empty part of its picture (the Cave of Waters had pins off its corridors, the user, 2026-12-20). Every picture of a map that has a tab now gets a tab too, checks or not: a small room in Waterfall Way was in no whole picture, so the tracker stayed on another tab while the user stood in it (2026-12-20). The bosses fought on the world map (Ifrit, Titan, Shiva, Odin's Shadow, Antlion) and their Crystal Fragments are pinned at the trigger that starts the fight (`event_fights.tsv` with `quest_steps.tsv`, `gimmicks.tsv` or `transitions.tsv`); they had no pin (the user, 2026-12-20: Ifrit on Zoldaad's mountain). Two check pins at one spot are moved apart (a town's shop pins on its door were too, and showed as rows of squares in v20, so they stack again). The same goes for 42 bosses fought in a dungeon or town (with their fragments): they are pinned at their trigger on its map tab, and the dungeon's world map pin lists them as before. The cave masters, the Arena ranks, Leviathan, Lazarov and a few others have no trigger in the tables and keep only the dungeon pin (audit, 2026-12-20). Built for testing after the audit (the user, 2026-12-20: "Implement all of your ideas"): the 48 side quests are pinned where their reward row is reached (`quest_steps.tsv`), with no door pin for the list; `event_fights.tsv` and `shop_npcs.tsv` gain x, y, z (`gen_from_dump.py`), so the cave masters, Mom Bomb and the Arena's host get pins, and each shop is one pin at its shopkeeper; a town and the places on the same door (its shops) are one pin, the town's, listing their checks as `ref` sections (`_door_groups` in `map_coords.json`); a hinted check is marked Priority on the map (`_read_hints_<team>_<slot>`); a place's tabs with no pin go to the end of its row (they stay, as the follow needs them). A dungeon's whole picture (maps from 3000 up) now joins all its rooms, not only those that touch, and moves them together so at most 300 units lie between them (`compact`): the Water Shrine's rooms lie thousands of units apart and its tab showed one room alone (the user, 2026-12-20). Towns keep the touching rule, as their houses lie far off. `event_fights.tsv` and `shop_npcs.tsv` now hold x, y, z (from a fresh dump on the user's PC, 2026-12-20; no other table changed). A boss, quest, shop or Arena check whose place lies off every picture of its map gets no pin of its own and stays listed on its place's pin (`EVENT_PLACED`, `land_near`): several fights' triggers sat on a tab's top edge (Kolobos Ruins' Hunger). Towns now join all their parts too, moved together like a dungeon's (a Felicitas house stood alone on its tab, the user, 2026-12-20). `map_areas.lua` gives each picture a 32 x 32 grid of drawn cells, and the follow skips a picture with nothing drawn under the player: a small Felicitas part's box held the main street, and the tracker showed that part (the user, 2026-12-20). Whether a point is on a picture now means inside what is drawn (`inside_cells`: the empty space the picture's edge reaches is off the map), not on a drawn pixel: town interiors are wall outlines with a clear floor, and 34 shops lost their pin in the first v22 build. A map audit (`tools/audit_poptracker_maps.py`, 2026-12-20, on the user's PC) found no piece left out of a whole picture that belonged in it; it found other floors drawn dimmed under a part (Weapons Factory worst) and long thin strips (Cave of Waters, Dungeon, Research Center Ruins). A part stays out of a whole picture when over 25% of its drawn cells lie on a chosen part's. A 10% limit (v22) split castles, the Dwarven Forge and Rugged Mountain Path (the user, 2026-12-20: a strip sharing 12% with the path under it). A rule by boxes (a part mostly inside a chosen part's box, v23 test build) split seven more maps, such as Mt. Thunderclap and Mt. Reizan, where a small ledge lies inside a big part's box; it was dropped. A check of all 406 pictures on the user's PC (2026-12-20) found 17 where a small lit part (a balcony, a ledge, a room over the town) floated alone, as the overlap is counted on the smaller part: a part with at least twice the lit part's drawing, holding it in its box, now joins (`holds`). It found stacked floors drawn over each other too (Tower of Mysidia, Dwarven Forge, Gronoa Shrine): two parts sharing 90% of their boxes, each drawing 300 cells or more, now stay apart. A second look (v25) found three pairs no measure tells apart (Mysidia's arch and Dragon's Maw's hook belong to the big part around them, the Weapons Factory's part 1 runs through part 4); they are set by hand in `PAIR_RULES`. The holding rule now needs 1.8 times the cells and 85% inside the box (Research Center Ruins' hook, the Water Shrine's part 14). 36 shops and Arena ranks had no pin, their host behind a counter on the empty part of the room's picture (the user in Duggle, 2026-12-20): their pin moves to the nearest floor within 18 cells (`snap_to_map`), two cells in from its edge (the Zoldaad capital's shops sat on its market's soft edge), chosen by the place, as an Arena rank's first row is a BOSSES row. The tab followed late (the user, 2026-12-20): the mod's `where` line waited for a new map to settle (4 ticks, 2 s) and then for a move of 400 units. It now goes out one tick after a map change and after 200 units (`PLACE.whereStep`, `PLACE.whereSettle`); the client reads it every 0.5 s and the pack follows at once. A lit part under a quarter of its whole picture's longer side is now zoomed in on (`zoom_crop`): the tab shows a window round it, the lit part about 40% of it, the dimmed parts around it, and pins off the window are left out. The window is at least 30% of the picture's longer side and 250 px (a speck gave a 28 px tab), and only dungeons zoom: a town's house keeps the town around it. A pin moved off another at a cropped tab's right edge goes left instead. Waterfall Way's basin and Sanctissimus's hall made the other parts specks (the user, 2026-12-20). The Water Shrine's rooms stay islands: the level has no walkway between them, and the in-map doors' arrival points are not in the tables. The Items tab has two check counters on top (the user, 2026-12-20): checks in logic and not done, and checks done of all (the seed's, from Archipelago's checked and missing lists, once connected). `archipelago.lua` counts again once a second on a frame handler (PopTracker 0.25.9), as logic changes with items, and writes the numbers as overlays on two bars (`COUNTER_CODES`). A world map door now goes on a picture that shows land at it, and on its own continent's picture when that one shows it too (`move_to_own_continent`): Humbaba Cave's island lies on the edge of Dirnado's picture and was pinned there, not on Gronoa's (the user, 2026-12-21). The pictures' edges were smoothed in v30 and v31 (`smooth_edges`, the user chose a light example, 2026-12-21), but on the game's small, blocky pictures it turned rooms into scalloped blobs, and the user had it taken out (2026-12-22: "Cut that", "Restore the original"): every map keeps the game's own edges. The Crystal Tower's invisible path lies in no capture box, between two pictures, and the game's own map shows nothing there: its three chests and tablet shard had no pin (the user, 2026-12-21). A faint panel picture over the path (`EXTRA_AREAS`, written into the pack) gives them a place and joins the rooms above and below. A picture drawn the same as another of its map is that one's tab (`same_tab`; the Airship's ring pictures made four tabs of one picture, 2026-12-21). Two checks whose pins lie on one spot (a cave master and its Crystal Fragment, a world map boss and his) are one pin, the first's, listing the other as a `ref` (`_stacks` in `map_coords.json`; Pyroviper Cave, the user, 2026-12-21); the 14 px nudge is left for pins that only partly coincide. Shops whose pins stand within 20 px of each other, in a chain, on one tab are one pin, the first shop's, listing the others' checks (the Airship's three shopkeepers showed three squares in a row, the user, 2026-12-21). A town's tab now zooms too when its lit part is under a tenth of the picture (Grandshelt Castle 8, Mysidia's small pieces) (the final pass on v30, 2026-12-22). They are joined on each tab, not only on the first shop's first tab (the final pass on v30, 2026-12-22: the Airship's shops still stacked on its other tabs, and two shops in most towns). The bars are only as tall as the text (25 px, 20 in Compact), as an overlay sits at the item's bottom and the numbers looked low (the user, 2026-12-21). The Weapons Factory's part 1 still shows dimmed on part 2's tab, and a whole picture longer than 3 times its height (or taller than 3 times its width) is wrapped into rows (or columns). A shop or the Arena whose host stands off every picture is listed on the town's door pin only. A place with more than one picture now has its own row of tabs inside its continent's (continent, then place, then picture): one row of every picture of a continent grew taller than a 1080p window and cut the map off at the bottom (Weapons Factory, the user, 2026-12-20). The follow opens all three. A cave master's check has the same name as its cave ("Humbaba Cave"), so the pin inside the cave replaced the cave's world map pin; the caves had no pin on the world map (the user, 2026-12-20). The check's pins now join the place's own. The last unpinned checks (2026-12-21, the user: "add the 8 missing pins"): Tellus's fight has triggers on two maps, and the first (Wandering Lands, 3270) lies off its map's picture, so he and his fragment had no pin; a fight now takes a trigger that lies inside a picture of its map (the Forest Path's, 3271). The three radar treasures at sea sit on the edge of the nearest world picture, on their side (`edge_of_nearest`).
- The map pictures and icons are the game's art: never ship them. Each player builds them from their own install.

**Round 218 (PR #4, SoriiOnABudget, merged 2026-12-22 into 1.1.5):** continent unlocks with their own color and short name; pins for bosses, side quests and shops where the fight, reward or shopkeeper is; a dungeon's rooms joined in one picture, with the player's part lit; a place's own world map pin showing the checks inside; counters of checks in logic and done; hinted checks marked. The mod sends the position every 200 units and one tick after a map change. The PR also made Chloe's weapon event and Dabih locations. Fixed on top: seeds made before v1.1.5 keep Chloe's own reward, and Dabih's rule asks for ice or light.

**To find out:**
- Whether the tab switching and the star overlay work in PopTracker itself (the tests use a fake `Tracker`).
- Keep `tools/gen_poptracker.py` in step when v1.1 skill shuffles or later location options change.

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

**Found in round 217:** the save itself says which achievements the game unlocked on it: flag 1250 + N is achievement N (`EAchievementId`, 0 to 39), so `ffrap_flag <1250 + N>` reads one. Our story bosses had flags in that block, and the Arena's ranks and the ending marked three of them beaten ([bosses.md](docs/bosses.md)). They moved to 1950 to 1964.

**To find out:** whether other achievements come free in a seed (the chapter clears from skipping the story, "Those Who Defy Fate" from party members as items, the espers as items), and the logged counters from an account that does not have "Conscience Renewed" yet.

## 62. The jump rope minigame as locations

**Idea (the user, the scratchpad, 2026-12-06):** the jump rope minigame's rewards as Archipelago locations, behind their own option, off by default. Deferred to the 1.1 line (was v0.35.0) (the user, 2026-12-07).

**To find out:** where the minigame is, what it rewards and at which scores, and which flag or counter records each reward.

## 64. Two scaling strengths instead of three

**Idea (Lostii, a Discord tester, 2026-12-09):** "Maybe 3 difficulty levels is too much and we should reduce it to two?" The game's own difficulty (Casual, Normal, Expert) stacks on top of ours, so a player already has nine pairs.

**Built in round 159 (mod 0.64.6 build 24996ecd):** not this, but each strength moved up one, so Normal is round 158's Expert. Testing that first.

**Round 166:** the user and a tester say the scaling feels better on Normal; nobody has compared the three yet.

**Round 167 (the user):** the scaling "feels great all around now" on Normal. Still nobody has compared the three strengths.

**Round 213 (1.1.4, and v1.0.1 without the enemy cut):** a level 1 start in Mysidia met every enemy at level 4, and mid-game regions ahead were spongy. Both came from Normal's +3 band, which is +1 again; below counted level 9 every band's top is capped at `floor(level / 3)`. Normal enemies also lose 6% HP and power per empty party slot. The percentages stay: a first pass that moved every strength down one is held (`hold/main-scaling-reset`), since Grandshelt's in-band enemies were too easy at those numbers in round 159. History in open_world.md, section 5. Chaos seeds (`mixed_skill_chaos`) leave far fewer Vision passives; Casual is the suggestion there.

**Round 223 (1.1.7):** all three strengths' bosses lost HP: from party level 25 Casual is at 65%, Normal at 75% and Expert at 95%.

**To find out:** whether testers can tell the three apart after round 159. Dropping one means a strength row of two choices (every radio button table in the game is in use, round 52), and saved settings of 2 must map to the new top.

## 66. The game slows to a crawl in a long session

**Finding (the user, round 161, 2026-12-09):** about 40 minutes into a session on mod build 44f95208, the game slowed until it was hard to play. It got bad in the Phantom Train battle and stayed slow after it.

**What is known (round 161):** the mod's ticks cost the same through the whole session. Two 100 ms loops (ours and FFR_MapMarkers') ran less often from the Phantom Train battle on: the frames got longer while our Lua work did not. Round 161 logs the Lua heap and each loop's time between runs in the perf summary (mod build d70aea69).

**Round 166 (the user):** not seen again in later sessions; the user takes it for a one-off. Open until a long session shows the heap flat.

**Round 217 (the user, 2026-12-22):** a four-hour session, much of it idle, kept the heap between 10 and 23 MB with no growth, and the tick at about 12.6 ms. The slowdown did not come.

**To find out:** whether a long session of steady play stays as flat; whether a restart brings the speed back; whether it happens with `fastskip` off, or on v0.33.5 (round 159's scaling only); whether hooks that run outside the ticks cost more as the session goes on.

## 67. Bosses that open with a party-wide attack

**Finding (Lostii, a Discord tester, 2026-12-09, on round 159's scaling):** at party level 42 to 47 Behemoth opened with Flame Blast, twice in a row, and killed the whole party. In his third phase Meteor hit for 8000 against 2000 HP. Field enemies in the Crystal Tower hit for 1600 with a plain attack. The user: the Sworn Six open with party-wide attacks too.

**What is known (round 162):** the tester met Behemoth with two continents of shops, as tier B let him in. Round 162 moved him to tier C, so a seed now gives four continents' gear first. Scaled bosses stand a few levels over the party (`bossAt` 107% to 112%), so levelling up does not make one easier.

**Built in round 163 (mod build 7a86c925):** power tapers past counted level 30, enemies 1.5% a counted level (floor 50%) and bosses 1% (floor 60%), as HP has since round 158. Lostii's hard hitters in the Crystal Tower were the Chameleons.

**Round 166 (the user, level 48):** field enemies feel good, and bosses fight back but can be beaten; a tester agrees. Boss HP may still be high. Behemoth stayed out of logic until tier C (passed).

**Round 167 (the user, mod build 19c49d8c, apworld build 7a95ed67):** scaling passed: it "feels great all around now". But a tester on v0.33.6 met Behemoth in logic with every tier need and no Vision, and could not beat him, and others found him hard too. Behemoth is tier D at 52 now (five members, six continents, the Airship), and every tier from B asks for a Vision per party member (docs/boss_logic.md, section 1).

**Round 169 (the user):** Behemoth in tier D passed: a party with five members and five Visions can beat him when he comes into logic. The Vision pacing passed too.

**Round 213 (the user, 1.1.4):** three late Cave Masters move up a tier, to match HP pools about 1.8 to 2.0 times a story boss's of the same level: Salome B to C, Jotunn C to D, Malboro Varietas C to D. Salome now needs five members (she acts twice) and four continents. Jotunn and Malboro Varietas needed five members already; tier D adds six continents and the Airship. It is on the 1.0 line too, in v1.0.1 (released 2026-12-18).

**Round 223 (the user, on v1.1.6):** boss HP was far too high around party level 30: Lux took ten minutes on Normal at level 29. Normal's bosses now end at 103% level, 75% HP and 100% power, in v1.1.7. Boss power also reaches Sanctity, after a tester's report on Lux's Banish. History in open_world.md, section 5.

**To find out:** whether boss HP feels right after round 223, past level 40 too; whether the top of the scaling is too steep past party level 40 (field attack 115% on Normal since round 159); whether bosses whose first turn hits the whole party need a fire or other resist in logic, or a lower power.

## 69. The game's updates

**Finding (round 167, 2026-12-10):** the game's first update is a patch pak (`FFRS-Windows_0_P`, 606 files) and a new exe. Its notes: a 3D Resonance movie skip, the Colosseum's first-time rewards, calling the airship before the story gives it, typos. Off-line, against our November dump:
- No Blueprint the mod hooks changed, and every native class and function the mod calls is still in the exe.
- `data/game/` changes in three rows, none a location: the Colosseum's new shiny (uid 5, `{IsCompensationItem}`), and the Bow pedestal and Chloe's quest step in the Chamber of Arms, which test the Bow's awakening flags (903, 933) in place of the Artemis Bow.
- The Colosseum's shiny runs `BP_CompensationEntry`: native code (`CPP_BFL_Compensation::GetCompensationItemData`) lists the items owed from `CDT_Colosseum_RankBattle`, the Blueprint adds them to the bag, and `UpdateReceivedFlags` marks them. The mod writes the stand-in into that table's `FirstWinItemList` for the seed's ranks.
- The airship fix is in the exe only.
- Our usmap is the old exe's: the skill animation tables read empty, and `eDataTableType` gained a member.

**Round 168 (the user's test):** on a seed's save the shiny did not show until the third Arena battle was won, the one whose first-time reward is the Ancient Greatsword. Then it showed and gave the Greatsword a second time. So the game checks the Arena wins against the bag. **Built in round 168** (mod build `bcc239d2`, to test): on a seed's save the spot gets a condition that never holds (`{IsCompensationItem}&!{IsCompensationItem}`) and is hidden with no collision, every tick on map 2016 (`G.HideCompensationSpot`). Passed in round 169, and so did the airship call: it cannot be called before the Airship item.

**Round 168 (the new usmap):** with the new exe's usmap, `DT_CompensationColosseumData` reads 14 rows. The spot does not read `CDT_Colosseum_RankBattle`: each row is one Arena battle (`ColosseumArenaId`) with its own item and two event flags, `CompensationFlagIndex` and `ReceivedFlagIndex` (1500 to 1527). The items: Adamantite (rank 1 battle 2, rank 2 battles 2 and 3), Ancient Greatsword, Gaia Hammer, Ancient Cuirass, Reflect, Barrier and Protect Rings, and rank 4's Super Ribbon, Lorica Sancta, Lorica Apocalyptica, Dragon Seal and Omega Badge. So on a seed's save it would hand out real copies of Arena locations' items, three extra Adamantite (Aileen's forge counts them) and a second Gaia Hammer. Hiding the spot covers all of it. The mod and the apworld use none of these flags. The skill animation tables read again (430, 942 and 1355 rows), and `eDataTableType` reads right; `data/game/` is unchanged.

**After each update:** make a fresh usmap (press **Ctrl+Numpad 6** in game (UE4SS's built-in Keybinds mod), or click **Generate .usmap file** on the **Dumpers** tab of the UE4SS console. UE4SS v4 writes `FFRS\Binaries\Win64\ue4ss\FFRS-<version>+UE5-<UE4SS sha>.usmap`, and the dump tool takes the newest usmap by itself), dump the game again (`tools/dump_game`), run `python tools/gen_from_dump.py`, and diff `data/game/` and the dump against the last one. List the patch pak's files first: they are what changed.

## 70. Merchant ship 5 as a location

**What we know (round 135's survey, round 136's build):** `include_merchant_ships` makes ships 1 to 4 locations. Ship 5 (`GimEv_MerchantShip_05`, actor 207) sells a radar part, the High-Power Generator (27008), for 60,000 gil. Its flag is 949. It shows at story 8000, and only once the radar quest's counter (51) is at 23 or more, since it is a step of that quest (`quest_steps.tsv`). It was left out because of that radar step.

**To do:** make it a location with the radar treasures, as the Magi-tenna's gift is.

## 71. Gear shuffled or progressive

**Idea (the user, 2026-12-11):** as with skills (idea 28), a yaml option for gear: fully shuffled (today), or progressive, so a first chest cannot hold end-game gear. Progressive gear would come in tiers per slot or weapon type, each copy giving the next tier.

**To find out:** how to group the gear into lines (weapon types, armor slots) and order each line (`data/game/` item stats), what to do with unique gear outside any line (Ribbons, quest rewards, Chamber of Arms awakenings), and how the boss tiers' gear needs change when gear comes in order. Logic would need the Airship and whatever brings the radar counter to 23. Check that the ship still shows on a seed's save when the counter is reached through received radar items, and that the stand-in sale does not hold the radar quest back.

## 72. No battles on a Dirnado start until the map loads again

**Found (the user, rounds 182 to 187):** on a new game that starts at Dirnado, no random battles come on the world map, on foot or on a chocobo. A map change (into Dirnado and back) or saving and loading the save fixes it. Olderion starts get battles at once.

**Known:** the encounter boxes holding the player (3101, 3102), the region (4000), the walker's threshold and ratio, and the arrival data read the same before and after the fix. Boxes 3101 and 3102 and their table (`DT_04Dir_Wld_01_Encount`, no conditions) look like Olderion's. After a map change the map lists 28 encounter boxes and 0 rate boxes in place of 124 and 2. The mod moves the player from the new game's spot (17214, 20957, region 1000) to Dirnado (13190, 3210) with `K2_SetActorLocation`, as it does for Olderion.

**Decided (the user, 2026-12-14):** a known issue for now, with the workaround (save, then load). Fix it after the 1.1 feature work.

**Moved up to the 1.2 line (2026-12-28):** no random battles also means no scans for Librasanity (30).

**Off-line (2026-12-28):** boxes 3101 and 3102 have nothing unusual in the level (priority 100, no condition), so the cause is not in their data. The exe has two calls that may load a map again, `RequestTransition` and `ExecuteTransition`. Round 225 asks for their arguments (`ffrap_functions CPP_MapManager`). Another way, with no such call: start the new game inside Dilmagia, so the player's own walk out is the map change.

**Round 225 (2026-12-28): no map reload from Lua.** `CPP_MapManager` does not have either call as a function. Round 226 (mod build aeeb8fe1) shows a notice on a Dirnado start instead (passed; since then it reads "Change maps to enable random encounters").

**To find out:** what a map load resets that a teleport within the world map does not, and why only Dirnado needs it. The way left to try: start the new game inside Dilmagia (map 2060, the title's `TransitionMapId`). The player's spot there and the Airship's parking are untested, and a broken start is worse than the notice.

## 73. Alluvion's second fight at Lake Ryusei as a boss location

**Idea (the user, the scratchpad, 2026-12-14):** add the boss fight with Alluvion at Lake Ryusei.

**Known:** this is Alluvion's second fight, 9047 (level 48, tier C), battle event 7110 at story 7040. Her first fight, 9061 in the Water Shrine, has been a location since round 134. Round 134 left 9047 out: her fight plays on arrival in Lake Ryusei (2180, a town), and her row in `docs/bosses.md` says she shares map 3260 (Mt. Reizan) with Ignis (9046), whose fight is already there.

**To find out:** where the mod can start her fight at story 8000 without blocking the town. Options: a zone or door in Lake Ryusei with her sprite (as the other story bosses have), or a second fight on Mt. Reizan next to Ignis's (round 134 part two put several bosses on one map).

## 74. Playing in another language

**Found (a tester, 2026-12-18):** shopsanity "did not work" for a player whose game is in French. Their log showed an old mod (0.62.0, from v0.31.0) with the 1.0.0 apworld, which was the real cause: their screenshot showed the game's own stock, as 0.62.0 came before shopsanity. Shops worked once they updated. But the code had a language bug too: the shop list's names, the buy dialog and the hover box were matched on the stand-ins' English names and descriptions (`shops.lua`), and the Arena's reward line on "Potion". In another language nothing matched, so the stand-ins showed. Buying a slot still sent its check, since slots and purchases go by item ID.

**Built (round 214, mod 1.1.5 build c54901ff, after the v1.1.4 release):** `G.ConsumableTexts` reads every consumable's name and description from `DT_ConsumablesItemData` on the tick, in the game's language, and `G.ConsumableText` gives them to the shop view and the Arena line. The English ones are used until the text is read. It is read again after a map load. The log names Potion's text once.

**Known:** the mod's own text (the item feed, pop-ups, the Archipelago page, the merchant ships' offer lines, quest reward lines) is English, and Archipelago item names are English. Each place the mod matches the game's text matches text it wrote itself or read from the game's tables (the ships' own lines, the Arena's battle names, skill names). Not yet tested in game in another language. The user will ask for that test with the next release.

## 75. A level cap for scaling

**The user (2026-12-21):** a cap where scaled enemies and bosses stop growing, 25 to 99, on the Archipelago page with the other scaling settings, changed at any time. One cap for both. It does nothing with scaling off.

**Built (round 216, mod 1.1.5 build 21b49d32):** `levelcap` (row `FFRAP_LevelCap`, default 99, no cap), or `ffrap_set levelcap <25-99>`. How it works is in [docs/scaling.md](docs/scaling.md), step 9. It is a setting of the player's, not a yaml option, as the rest of scaling is. Passed (the user, 2026-12-22 and 2026-12-23).

**To find out:** which caps feel right, and whether EXP, gil and MRP stopping at the cap slows a run too much.

## 77. The story's music for Leviathan and the Cave of Waters

**From players (the user, 2026-12-23):** Leviathan's fight should have its own music, and the Cave of Waters the track with Luka's voice.

**Known (off-line):**
- Leviathan: group 9021 names `BGM_PP_VS_LEVIATHAN_B`, but it is the one group with `isForceContinueBGM` on, so the fight keeps the field's music. In the story, the scene before it (`C03_317_01`) starts `BGM_PP_VS_LEVIATHAN` from its chorus. The mod skips that scene. Turn the field off, then hear which of the two cues is right.
- Cave of Waters (3080): `bgmList` has `BGM_PP_RURUKA_INORINOUTA` (Luka's song) below story 3040 and `BGM_PP_DUNGEON_CAVE1` from 3040. An open start is at 8000.
- `music.lua` writes the same fields, and puts the shipped values back when the shuffle is off. Both changes belong there, and `music_shuffle` should still win over them.

**Built (round 219, mod 1.1.6 build 33c2a3d7):** with the shuffle off, a seed's save plays Luka's song in the Cave of Waters. Leviathan's fight no longer keeps the field's music, with the shuffle on too. It works on seeds already being played. Both passed (the user, 2026-12-23). A save that is not a seed's keeps the game's own music, which passed too.

**Leviathan's cue:** the loop is right (the user, 2026-12-23). The fight uses `BGM_PP_VS_LEVIATHAN_B`, a loop with no intro, as his battle group names it. `ffrap_leviathan full` changes it to `BGM_PP_VS_LEVIATHAN`, which the story's scene starts from its chorus.

## 78. Skip the leftover tutorial scenes

**The user (2026-12-23):** cut these story and tutorial scenes. They can wait for the release after v1.1.6.

| Scene | What starts it | What to do |
|---|---|---|
| Fast travel, after Scott in Dream of an Idealist | `SubEv_C01_Rain_02` runs `Tutorial_FastTravel_Scott` next | empty its `ContinuousEventList` |
| Dilmagia's notice board | `SubEv_C02_BulletinBoard`, flag 221 off | set 221 |
| Water Shrine's box | `SubEv_05Old_Dng44_GimEv`, flag 318 off | set 318 |
| Colosseum, outside | `SubEv_C01_Arena_01`, flag 154 off | set 154 |
| Colosseum, the man inside | `SubEv_C01_Arena_02` on the door, flag 155 off | set 155 |
| Mobliz Shipyard's top floor | `C02_Moburizu_001_01` to `003_01`, flags 206 to 208; the levers set 209 | set 206 to 209, and check lift 73 |
| Last Resonance, in the final battle | battle event 8170 of group 9055, which holds only `Tutorial_AllOutBattle` | clear the group's `battleEventId` |

- The shipyard's levers start switched off, and the right one turns lift 73 on. `G.WakeShipyardElevators` turns 73 on already, so the levers should not be needed. This is the one that can block a player if it is wrong.
- Flag 222 off plays a "you cannot come back for a while" warning in the shipyard. It is not true in an open world, so it could go too.
- All of it is in the mod, so it can work on a seed that is already being played.

## 79. Fighting a boss again

**Idea (the user, 2026-12-28):** let players fight a beaten boss again. The boss's sprite could come back on the map after the win, with a question before the fight so that it is optional. It came up because boss scans are left out of Librasanity (30): with re-fights, no boss scan could be missed for good. It would also give players a place to earn MRP.

**Known:**
- The mod already puts each story boss's sprite on the map and starts the fight from the game's own event rows, while the boss's win flag is off (docs/bosses.md).
- The Chamber of Arms pedestals and the crystals ask before they act, so the game has a yes or no row to copy. Round 49 found two traps with it: a "yes" row must lead to a real fight row, and the row after a win must be a Sequence row, or the screen stays black.
- A second win must not send the check or the Crystal Fragment again. Both go by the win flag, which stays on.

**To find out:** whether the question works on every kind of boss host (zone, door, NPC, startup), and whether a sprite that stays blocks the way past any boss. Start with one boss of each kind.

## 80. MRP as an item

**Idea (the user, from players, 2026-12-28):** an item that gives MRP, for the filler pool. Players ask for more MRP.

**Known:** the save keeps MRP per Vision and member (`visionList[i].synchroPoints`), and round 205 wrote it: the next battle took Camille to the rank the MRP was for. So the item can be the mod's own, with no game item behind it. Half of the random battles pay under 38 MRP, and a quarter pay 90 or more, before scaling. Ranks need 10, about 100, about 500, about 1,500 and about 4,500.

**The design to try:** each member gets the MRP with the Vision they wear when the item comes in, so what a player wears matters. Three sizes, such as 50, 150 and 400. With `shuffle_mastery_ranks` on, the MRP can reach a rank and send its check, as a battle's would.

**Built in round 225 (mod build d58c4253, to test):** `ffrap_mastery add <n>`, the same write as the item would make.

**Round 225 passed (2026-12-28):** the write works for a Vision never worn in a battle, the menu shows the rank at once, and the ranks' checks go out.

**Built in round 226 (mod build aeeb8fe1, apworld build c219b300; passed in game):** 50 MRP, 150 MRP and 400 MRP, in the filler of every seed. With no Vision worn by anyone, the item comes as 20 gil a point. The user finds the three sizes fine.

## 81. A member's checks in the skills menu

**Idea (the user, 2026-12-29):** the only place that shows what a member's levels will send is the Level Up window after a battle. The user wants the list in the menus, as a fourth entry in the skills menu (Skills, the Vision's skills, Limit Bursts, **Checks**), or in the Skills list itself if that is too much work.

**Known, from the dump:**
- The menu is `WBP_UnitSkillLayout`. Its left list (`WBP_UnitSkillPanelCategoryList`) makes an entry per command ID in `SetCommandIdList`, and a picked entry writes its ID in the view model's `CommandId`. Its right side is a `WidgetSwitcher` with two pages, "no skills" and the skills.
- `DT_CommandSkillData` has rows the game never uses. 914 ("[TEMP]Dummy") has a name, a help text and an icon, and no skill belongs to it.

**Built in round 231 (mod build d9afccef, passed in game): the fourth entry (`skill_checks.lua`).**
- It shows with `shuffle_party_skills` on, for a member with checks. It has the Archipelago logo, and its page lists each level with what its check holds, in the item's color. A level not reached yet is dim, as in the Level Up window.
- The mod calls `SetCommandIdList` again with 914 at the end and adds a third page to the switcher. The game turns the page back by itself when the next command has other skills; the mod does it when both have none.
- The window does not scroll. No member has more than 18 rows, and at round 232's size 18 rows fit.
- The heading over the page still says "SKILL LIST".
- Not in the list: Limit Bursts, which are not checks, and Lid's six Mechabo skills, which have no level.
- Mastery Ranks and awakenings have their own lists (rounds 203 and 207).

**Round 232 (the user; mod build 75d6c137, passed in game):** the text is size 18, as the menu's other entries (it was 24), and the help says "See checks by level."

## 82. The scouted item in a locked safe

**Idea (the user, 2026-12-29):** in the game, a locked chest in the Oblivion Palace shows the item it holds. In a seed it showed 0 gil, as the mod empties the chests. It should show the check's item.

**Known, from the dump:** the window is a dialog of its own, tag `UI.Dialog.Box.TreasureBox.CanNotOpen` ("It's locked, but you can make out what's inside."), with the chest's item line under the message. The Palace's 25 chests are safes (`BP_MapGimmick_TreasureBox_Safe`), and the Tower of Mysidia has one more (`chest:3180:4`), opened with a key item.

**Built in round 232 (mod build 75d6c137, passed in game at the Palace; the Tower's safe not tried):** the mod knows the window by its tag and writes the item's name under the game's message, in its color. The safe is the nearest closed chest to the player. A look sends no check and no hint. A chest that is no location keeps the game's window.

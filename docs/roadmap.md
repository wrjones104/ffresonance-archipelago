# Roadmap

What to build next, in order, and what goes together. The ideas themselves, with what is known, are in [IDEAS.md](../IDEAS.md); numbers below are its idea numbers (done ones are in [ideas_archive.md](ideas_archive.md)). This file says only the order and the reasons. Updated 2026-12-10, before the v0.34.0 public release.

## Where we are

A tester (2026-11-22, v0.31.0, Normal scaling, progression balancing 65) finished a full seed. Their `UE4SS.log`:

| | |
|---|---|
| Time | about 7.5 hours, start to `Goal complete!` |
| Party level at the last battle | 30 |
| Battles won | 107; median 36 s off the field, 90% under 3 minutes |
| Checks sent | 286: 121 chests, 120 shinies, 14 bosses with their 14 fragments, 12 crystals, 3 gifts, 2 radar |
| Side quests | off (the default) |
| Errors or crashes | none |

What they said: fun and well-rounded; early and mid game fast, late game fine; status effects hard with no Ribbon and few cures; magicite tight but fair; they thought level scaling was a gate at first; their partner's items felt back-loaded (likely the seed). They asked for a separate save location per seed, and a PopTracker pack.

In **v0.32.0** (`2026-11-27`, world `0.32.0`, mod `0.63.0`), we shipped the item pool pass (2 Ribbons, 13 enemy-only accessories, `extra_magicite`, `early_healing_vision`, Proofs of Victory out, Lid's airship line gone), `include_aileens_forge` (8 airship-deck forge locations), and the rounds 106 to 119 stabilization wave: the direct open start with no prologue or slot reload (52), held move input and the `ap_alive.txt` client heartbeat on the title screen (54), the key-item audit and logic fixes (51), lift/raft/Kolobos floor resets after fast travel out (53), walked-in fast travel (57), and the main-loop stutter pass (55).

So the core loop and the opening are solid. **v0.33.0** (2026-11-30) followed up v0.32.0, finished the core logic with side quests on by default, and added the in-game UX and scaling controls. Three tester builds followed: v0.33.1 (2026-12-02), the v0.33.2 hotfix for the new-game crash on a slow load (idea 61, 2026-12-06), v0.33.3 (2026-12-06), which carries most of v0.34.0's Stages A to C, and v0.33.4 (2026-12-07), with the bosses and espers always in, `shuffle_summons`, and Bahamut, Ignis, Leviathan and Lazarov. v0.33.5 and v0.33.6 (2026-12-08 and 2026-12-09) brought the scaling to where testers like it, and the new yaml defaults. The next public release (v0.34.0) adds the rest of the bosses, the Mechabo quests and shops as locations, a Vision per party member in the boss tiers, and support for the game's first update (2026-12-10).

## The order

Each milestone is about one public release.

### 1. Released: v0.33.0 (world 0.33.0, mod 0.64.0, 2026-11-30) - UX, scaling controls, and core logic

Work batched across tester builds (`0.32.1` / `0.63.1` onward, `0.32.2` / `0.63.2` since the v0.32.1 hotfix) in three stages. Left over for the next cycle: Stage A items 1 (the laptop's timings) and 5 (a Progressive Radar received in flight), Stage B's late boss rules in game, and the welcome window's spacing on screen (C.4).

#### Stage A: v0.32.0 follow-ups and dungeon/UI fixes

Rounds 120 to 124 worked through this list. Left: the laptop's timings and the radar received in flight.

1. Laptop `perf:` timings (55). Round 120 trimmed the quest colours hook, spread the 5-second steps over their own ticks, and asks `OnField()` once per run. Next: the laptop's timings again; Dragon's Maw is still to look at.
2. ~~The `ffrap_visited` check (57).~~ Done in round 120: the Map screen refuses a place marked not visited. Idea 57 is in the archive.
3. ~~Story boss item pop-ups (15).~~ Settled in round 124: a story boss shows no pop-up, the item comes in the feed, and the user takes that as right.
4. ~~Mobliz Shipyard's last lift (53).~~ Done: Adrastea is a story boss at the lift (rounds 121 and 122), passed in round 124. Idea 53 is in the archive.
5. The radar (51). Lid's lines after digs are off (round 122, passed in round 124). Left: digging right away when a Progressive Radar arrives in flight (the pinger's point list, probe next).
6. ~~Refresh the **New Game (Archipelago)** label live on the title screen (54).~~ Built in round 120, to test.

#### Stage B: Finish core logic and turn side quests on by default

Round 121 (mod build 3490441c, apworld build d62f58e9) built all three. Side quests on by default passed in round 122, and the story skills (idea 40, in the archive) in round 124. The late boss rules are still to see in game.

1. Audit story-granted abilities skipped by the open start (`DT_TalkEventData_Chapter*` and `CharaEvent` second Limit Bursts) against `data/game/capabilities.tsv`, and grant what logic or pre-tower play expects (40).
2. Add dump-verified per-boss `BOSS_NEEDS` rules for Tiers C and D in [boss_logic.py](../apworld/ff_resonance/boss_logic.py): Sephiroth (`9138` Phase 3 `light_physical`), Intangir (`7042`), Rogue Magitek Weapon (`7057`), the Sanctissimus gauntlet (`9071` to `9076` and `9044`), and endgame cave masters (`9110` to `9117`). Currently only Tiers A and B have per-boss `BOSS_NEEDS` rules.
3. Switch `include_side_quests` to on by default (`DefaultOnToggle` in [options.py](../apworld/ff_resonance/options.py) and the template YAML), bringing the 28 quest rewards and 17 second rewards (45 checks) into standard seeds. Its logic ([side_quests.md](side_quests.md), section 5) is already done.

#### Stage C: UX, client tracker, and scaling controls

Ideas 49, 56, 58, 11, and 22, plus documentation updates. Most solve the same problem: the player cannot see or tune the seed's state cleanly in game.

1. **Done (round 122, passed in round 124).** Add a scaling explanation line on the Seed tab ("Enemies scale to your party level, so no area is out of reach") and update stale sections of [playtester_guide.md](playtester_guide.md) (which still says quests and NPCs are unshuffled and points to `Options > Gameplay`).
2. **Built in round 125, passed in game. Rounds 126 and 127: the rows change on the open page (passed). Round 128: HP and power sliders for both (passed).** Build unified Enemy/Boss and Custom scaling on the Settings tab (49 + 56): a `Custom scaling` switch (default Off = Standard). In `Standard` mode, Enemies and Bosses get separate On/Off switches and separate `Casual`, `Normal`, and `Expert` preset rows (copied from `Difficulty`). Turning `Custom scaling` on hides the presets and shows the five percentage sliders from round 102 (`891e70d`: `elevel`, `ehp`, `eatk`, `blevel`, `bpower`), seeded from the active presets and logged on `battle: won`.
3. **Done (round 128, fixed and passed in round 129; idea 11 is in the archive).** Mark Archipelago saves on Load and Save slot cards (11): write `server <host:port>` and `player <name>` into `ap_in.txt`, keep a persistent per-slot summary record, and draw the seed/slot line in `WBP_SaveData_Entry_C` (`Vertical_Mid`). This answers "which save is which" without changing the engine's save folder path; look at a separate folder only if testers still mix saves up after the cards.
4. **Built in round 130 (passed); round 131 shows the seed's own settings (passed); round 132 spaces the lines (to test).** Show a one-time welcome window on a new Archipelago game (22) via `CPP_BFL_Dialog.OpenDialog` on an existing `CDT_DialogBox` row (`Map_FastTravel_CanNot`), covering scaling, continent unlocks, and the **Archipelago** menu entry.
5. **Done (round 122, passed in round 124; idea 58 is in the archive).** Integrate Universal Tracker into Final Fantasy Resonance Client (58): subclass `TrackerGameContext` when `tracker.apworld` is installed (with a clean fallback to `CommonContext` when it is not) so players get the **Tracker** tab in the same client window instead of running two clients. Pure Python work in `client.py`, pairing with Stage B's logic completion.

### 2. Next: v0.34.0 (world 0.34.0, mod 0.65.0) - the rest of the bosses, Mechabo, shops

**Status 2026-12-11 (round 169): built and passed in game.** Round 169 passed the Colosseum's compensation spot hidden, the Vision pacing in play (the off-line numbers are in [boss_logic.md](boss_logic.md), section 7), Behemoth in tier D and the airship call. UE4SS v3 and v4 on the updated game passed in round 170. Left before the release, in [playtesting.md](playtesting.md): the Colosseum's rewards drawn at once as the receptionist's menu opens (round 171; battle changes passed in round 171, and the user accepts the near-instant first draw if it cannot be fixed). Then the release steps: the version bump in its own commit, the template yaml, packaging, and the release notes since v0.33.0.

Planned 2026-11-30 with the user. Three stages, with a tester build after each (world 0.33.x, mod 0.64.x). Two rules for the whole cycle:

- **Batch the in-game probes.** Do the off-line surveys for Stages B and C together at the start, so one test plan carries several probes.
- **New location groups get their own option, off by default** (Twelve Arms, the Arena, shops), as side quests were before round 121. Default seeds grow only by what we turn on after testing.

#### Stage A: carry-overs and small wins

Done. Item 8: UE4SS v4 has been the main test build since round 150; v3 needs a short check on the updated game before the release.

1. ~~Round 132's welcome window spacing (C.4 of v0.33.0).~~ Passed (the user, 2026-11-30).
2. ~~The late boss rules of v0.33.0's Stage B, seen in game.~~ Passed in round 143.
3. ~~A Progressive Radar received in flight: dig at once, with no map change (51).~~ Round 134 shows the points; passed in round 134, leg 2.
4. ~~The laptop's `perf:` timings (55).~~ Passed in round 141 ("nothing felt"). Dragon's Maw's lag (one tester) is still unexplained: idea 55.
5. ~~The three Mechabo quests as locations.~~ Built in round 133, passed in game.
6. ~~Names for the 3 Research Center Ruins lab key card shinies (`shiny:3220:32`, `33`, `37`).~~ Done in round 133: they keep their suggested names.
7. ~~Lid's "We already found Mysidia but I think I can..." line on the airship (the scratchpad).~~ Done in round 105 (a seed's save starts the radar step at 10, `G.RADAR_LID_HEARD`) and passed in round 108; the scratchpad note is older than that.
8. UE4SS v4.0.0 (61). A player's Archipelago new game crashes on v4 (no player pawn, then a null object's class read in `G.InputState`). Fix the null pawn and the controller search, test the round on v4 and a short check on v3 before each release (`tools/ue4ss_switch.py`). **Built in round 149** (mod build 984879e6; to test on v4 and v3), with the v0.33.2 hotfix packaged. Round 150 found the cause on the laptop: on a slow load the pawn comes seconds late (any UE4SS build). The start now waits for it, and the hotfix is packaged again (mod build d45066a1). It passed on the laptop on v4 and v3 and was released on 2026-12-06. Left: a longer play on v4 for other reads that hand back an object (round 150 found the quest tracker's, fixed in v0.33.3).

#### Stage B: the rest of the bosses

This closes the "not done yet" known issue ([bosses.md](bosses.md), section 5).

Status at v0.33.3: items 1, 2, 2a, 2b, 4, 7 and 8 are built and passed in game, with Arena ranks 3 and 4's HP open in [playtesting.md](playtesting.md). Titan with the Gaia Hammer passed on a 0.33.2 seed (the user, 2026-12-07). Round 153 built Bahamut, quest bosses, Lazarov and Leviathan. Round 154 built Evan and moved Lazarov to the balcony after him (map 5100), fixed Leviathan's black fight (passed), moved Ignis to his second fight (9025, passed), fixed Adrastea (passed), and closed the summon window (passed). Round 155 (the user) removed quest bosses, made all story bosses, cave masters, optional bosses, and espers always included with per-set priority toggles (`priority_bosses`, `priority_story_bosses`, `priority_espers`) and `shuffle_summons`, and fixed the Chamber of Arms popups: to test. Round 156 (the user) dropped Evan (immune to damage in group 9028) and moved Lazarov on map 5100 to `kind = "spot"` with battle sprite `415` at `(1384, 0, 102)` triggered via `CPP_BFL_TalkEvent:PlayEvent` (passed). Round 157 put the boss sprites and Lazarov's spot on the fast tick and destroys the sprites while the field is away. Rounds 151 to 157 shipped as the v0.33.4 tester pre-release (2026-12-07); the user is testing it in a 5-world multiworld. The user wants all of them in v0.34.0 (2026-12-07): there is no rush to release, and testers want things to do.

1. ~~An off-line survey of every Tier 2 fight and the Tier 3 leftovers.~~ Done in round 133: `data/game/event_fights.tsv` and [bosses.md](bosses.md), section 4b.
2. Tier 3 with a map actor. **Round 134 built five:** Wave Lopros, Alluvion (9061), the Emperor, Byblos and Dante (all passed in round 134, legs 1 and 2). Behemoth (the Crystal Tower walkway) was added in round 137 and passed in round 144. Out, as they cannot be reached at story 8000: Water Dragon and Ribosome (Old Town), Malboro (Fina's Psyche), Slagworm (map 3170). Umbra's door is off at 8000: later. Left for the shared-map work (item 2a): Guardian, Epimetheus, Lasswell and Alluvion (9047). The survey's list was: Wave Lopros (9018), Water Dragon (9020), Guardian (9904), Epimetheus (9905), the Emperor of Zoldaad (9027), Slagworm (9030), Byblos (9035, its bookshelf must be shown), Malboro (9036, if Fina's Psyche can be reached), Lasswell (9042, 9043), both Alluvions (9061, 9047), the Wandering Lands Umbra (9049, its door must be shown) and Dante (9050). Ribosome (9019) is a small fight; leave it unless the user wants it.
2a. Bosses that share a map with a boss the mod has already. **Built in round 134:** a map can hold several bosses, each with its own fight and win rows; Guardian (with Adrastea) and Lasswell, at his own pawn (with Gelidus). Left out: Epimetheus (his zone is Adrastea's) and Alluvion 9047 (her fight plays in a town). Guardian passed in round 134, leg 1. Lasswell's duel was taken out in round 137 (the user: the scene moves on before the player reaches him).
2b. A boss shown on the map for every boss (the user, round 133): only six story bosses have a pawn in their level, and a spawned pawn self-destructs or crashes (idea 16). **Round 134: a pawn the level has can take a boss's sprite** (write `m_MapUnitId`, then a real `ChangeAnimationAsset` change: passed in game). Maps with a hidden pawn to borrow can show their boss that way and start the fight by talking, as Mom Bomb does. Seven boss maps have no pawn (Siren, Lux, Elfdrit, Ignis, the Forest Path's Tellus, Alluvion, Dante). A spawned pawn crashes (round 134), but **a spawned sprite gimmick (`BP_MapGimmick_DotObject`) shows the boss's sprite on any map** (round 134, part eight). A spawned gimmick gets no interaction, so the user chose walk-into-the-boss: **built in round 134, part ten** (every story boss without its own pawn has its sprite on its zone or door). Passed in round 134, leg 2; battle sprites for every boss passed in round 146.
3. Tier 3 with no map actor: Leviathan, Ignis (9023), Evan, Lazarov and the second Aether. Each needs a door or zone on its scene's map as a host. Ignis 9023 was built in round 152 and replaced with his second fight (9025) in round 154 (passed); Leviathan passed in round 154 (`stage 15` loaded on demand); Aether 9045 stays out. Round 156 (the user): Evan (9028) is left out because group 9028 makes him immune to damage outside his scripted duel; Lazarov (9029) stands alone on the Zoldaad Castle balcony (`5100`) with battle sprite `415` (`kind = "spot"`) and starts via `CPP_BFL_TalkEvent:PlayEvent` when walked up to: to test. Round 158 (the user): Archwitch Fina (9037) is a spot fight on the Battlefield in Fina's Psyche (10042), battle sprite 416, and Leviathan's stage loads on demand before a loaded save's map is built: to test. Still left out: Umbra 9001, Ignis 9023 and 9024, Evan 9028, Behemoth and the final fights.
4. Tier 2 espers: Ramuh, Ifrit, Shiva, Odin's Shadow, Titan (Gaia Hammer in the pool) and Bahamut. **Round 155 (the user):** all six espers are always included when bosses are on (no `include_espers` toggle), with `priority_espers` (default on) under Locations and `shuffle_summons` (default on) under Items so players can choose between summons as multiworld items or vanilla esper rewards. Round 154's summon popup close passed; `shuffle_summons` off and `priority_espers` to test.
5. ~~Gilgamesh's three fights.~~ Axed by the user (round 154/155): mostly easy/missable fights while the quest already gives AP rewards. Ultima Weapon needs story 8040, so it never starts on the open start.
6. ~~The character-quest bosses as boss locations.~~ Axed by the user (round 154/155).
7. The Chamber of Arms: the 12 first awakenings (level 50), behind their own option, each needing its base weapon in logic. The second awakenings need level 70: left out. Built in round 135 (`include_chamber_of_arms`, off by default): 11 pedestals whose base weapon a location holds (including Tome/Cloak with merchant ships and Greatsword/Cuirass with Arena 1-2). The fights and checks passed; round 154 blanked the Potion, and round 155 fixed reading `{Item1}` directly inside the victory sequence so the first window shows the AP item and the note closes: to test.
8. The Arena: one location per rank (first clear flags 116 to 119), behind its own option. **Built in round 135** (`arena_ranks`, 0 to 4, default 0; to test). With the espers on (round 136), rank 2's first clear gives the stand-in in place of the Gaia Hammer, which is in the pool. Round 137 made each battle's first-time reward a location. Ranks and battles passed in round 146; ranks 3 and 4 were near unbeatable, and round 147 lowered their HP: to test.
9. A tier and, for C and D, a `BOSS_NEEDS` rule for each new boss in [boss_logic.py](../apworld/ff_resonance/boss_logic.py). Settle Sephiroth's rule here: the user wants him out of early logic (the scratchpad). The new bosses have their rules (round 134 onward). `final_boss_fragments`' default is 34 (the user, round 151); a default seed has 49 bosses (48 before round 152). Sephiroth's rule (round 152, from six strategy guides): Light, a group heal and a revive, and Lid's Mechamog Scan or three of his four phase 2 weaknesses with magic.

Decided with the user (2026-11-30, after the survey):
- **The duels** (Lasswell, Evan) are left out. Non-duel story fights go through the shared fight row: the whole party fights.
- **Every new boss gives a Crystal Fragment** as well as its shuffled item, as round 97 decided for the bosses so far. Twelve Arms and the Arena too, when their options are on. Raise `final_boss_fragments`' default when they are built, and keep it within what the seed's options give.
- **The Gaia Hammer is a key item in the pool.** Titan needs only the hammer. The Arena's rank 2 reward gives it up, as other checks do.

#### Stage C: Shopsanity and hints bought with gil

1. Probe how a purchase can be seen and how a shop slot can be rewritten (`shops.tsv`). Round 135's survey: the town shops keep no record of a purchase (idea 31), so this is a probe. Round 138 found the save's `shop` list (`SaveData_ShopItem`), which likely keeps one; the probe checks it. The world side is built (`include_shops`, now `shopsanity`, 534 slots, 434 since round 141, idea 31). Round 138's probe confirmed the record, and part two built the mod side. Passed in rounds 138 to 146, with other players' items too. Round 147 keeps Colosseum slots past `arena_ranks` to filler: to test.
2. The merchant ships on the ocean first (`GimEv_MerchantShip_01` to `_05`), which need the Airship (31). Round 135's survey: each is a one-time purchase with its own flag (945 to 949), so they can be built as the NPC gifts are, with no probe. **Built in round 136** (`include_merchant_ships`, off by default; to test): ships 1 to 4. Ship 5 sells a radar part and is left out. Then the town shops. Passed in round 134, leg 2; offers naming the Archipelago item in its colour passed in round 146.
3. ~~Hints bought with gil (25, item 5).~~ Dropped (the user, 2026-12-07): gil already has uses, and shopsanity needs a lot of it.

Round 151 renamed `include_shops` to `shopsanity`, in a new **Sanities** option group for this and later sanities.

#### Also for v0.34.0 (the scratchpad)

- ~~YAML: `"random"` as a choice and the default for the starting continent and each starting roster slot.~~ Done in round 166. (The story boss priority option already sits beside `priority_bosses`, since v0.33.1.)

#### Added in rounds 167 and 168

- Every boss tier from B needs a Vision per party member it asks for, and Behemoth is tier D (67).
- The game's first update (2026-12-10): the dump tool reads the patch pak, and the Colosseum's new compensation spot is hidden on seed saves (69).
- The option text is the user's, and `shop_price_max` defaults to 5,000.

#### Deferred to v0.35.0

Decided 2026-11-30: they need a filler design first, and they would make 0.34.0 too big to test.

- Librasanity and enemysanity (30), and character abilities as checks (28). Hundreds of locations.
- Character-quest stat bonuses as items (45). Still unknown what writes them.
- The jump rope minigame as locations, off by default (62; the user, 2026-12-07).

### 3. Multiworld features: DeathLink and traps

Ideas 41 and 20, together. Both need the same piece: something to bank until the next battle starts, then act on the party. Build the battle-start hook and persistent queue in `ap_state.txt` once, then DeathLink and each trap (`Bad Breath`, stat downs) are small on top of it. DeathLink is the one the Archipelago community expects; traps follow.

### 4. PopTracker pack (47)

After milestones 1 and 2, not before. A pack copies the logic and the location list, so each logic change or location rename means a pack update. `data/location_names.tsv` names are all filled (round 133), and Universal Tracker (especially once built into the client in idea 58) covers text and logic tracking in one window until map tracking lands.

### 5. Randomizer extras

Ideas 7 (enemy randomization), 8 (stats, weaknesses), 9 (music shuffle and reroll menu), 46 (custom vision mods), and 50 (the field character follows the party leader), plus shuffled boss order (25.3), random per-seed objectives (25.4), and party slots as items (25.7). Fun, but none of them make a seed fairer.

- 50 is cosmetic but touches the field pawn, which the airship position and gate crossings read (round 69). Cutscenes may look for Rain. Its first step is cheap and goes under Polish: test the Nexus "Change field Leader" mod (Party Members Only) with ours.
- 8 and boss logic touch the same thing: boss logic reads each boss's weaknesses from fixed tables. Weakness randomization must hand its rolls to the logic too, or the logic asks for the wrong elements.
- 7 and 8 clash with FFRRandomizer (10). Settle the compatibility story first.

### Long shot

The in-game client (12). Option B (start the client from the game) is a quality-of-life change with some risk; Option A (a C++ `APCpp` client) is a project of its own. Only if players keep tripping on the separate client.

## Polish, any time

Small items to pick up when a round has room:

- Back-to-back check pop-ups: when two checks arrive at once, the second pop-up shows the game's item (15, known issue).
- The Oblivion Palace safes live refresh when shards arrive while standing inside the palace (37): leave unless cheap.
- Archipelago page layout: headings and framed rows (38). Nice, not needed.
- The two missing gifts, `1407` and `1409` (43).
- Test the Nexus "Change field Leader" mod, Party Members Only version, with ours, and list it in the README if it works (50, way 1). Its permissions do not let us take its code.
- Remove the old autosave prologue-skip fallback once the direct open start (`ffrap_newstart`, v0.32.0) has full playtest mileage (52).
- Artifacts: parked (26).

## What goes together

| Group | Ideas | Shared piece |
|---|---|---|
| v0.32.0 fixes | 15, 51, 53, 54, 55 | follow-ups to the fifth public playtest build |
| Scaling UI | 49, 56, scaling line | Enemy/Boss presets and Custom sliders on the Settings tab |
| In-game state | 11, 22, 38 | showing seed state in the game's UI |
| Logic | 40, Tier C/D `BOSS_NEEDS`, side quests default on | the capability matrix and default seed pool |
| Battle start | 20, 41 | the banked-effect hook and queue |
| Bosses | Tier 2, Tier 3 leftovers, Twelve Arms, Arena | the boss survey, `G.STORY_BOSSES`, tiers and `BOSS_NEEDS` |
| Big location counts | 28, 30, 45 | lots of filler (v0.35.0) |
| Enemy data | 7, 8, boss logic | the logic must read the rolled weaknesses |
| Names | 34, 47 | final location names before a pack |
| Trackers | 47, 58 | `slot_data` rebuild (`take_slot_data`) and client/map tracking |
| Other mods | 10, 50 | the compatibility list |

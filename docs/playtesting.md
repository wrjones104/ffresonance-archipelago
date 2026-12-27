# Playtesting checklist

Only open items that still need to be tested in game live here. Once tested, record the results in [docs/playtesting_archive.md](playtesting_archive.md) and remove completed items from this file. Automated suite tests are documented in [tests/README.md](../tests/README.md).

Current builds: mod and world `1.1.7` (mod build `e7fbfa8e`, apworld build `f3b49dfb`), in `dist/release/v1.1.7`, packaged from a256e90 on `release/1.1` and not released yet. `main` is at 1.2.0 with the same changes. The last release is v1.1.6 (stable, tag `1.1.6`, from 31abe95, 2026-12-26: mod build `4ce0630a`, the same apworld build).

Install: copy `Scripts`, `Assets` and the apworld from `dist`. Send the `[FFRAP]` lines of `UE4SS.log`. If the game crashes, send `Mods/FFRArchipelago/ap_trace.txt`, the crash folder, and the log before starting the game again.

## Open

### Round 223: boss HP, Sanctity and quiet DeathLinks (before v1.1.7 is released)

Copy `Scripts` from `dist/release/v1.1.7/FFRArchipelago.zip`. A v1.1.6 seed goes on as it is. Your last settings were Custom on, with both strengths saved as Casual: turn **AP: Custom scaling** off and set **both** strengths to Normal.

- [ ] The log shows `version 1.1.7 (build e7fbfa8e)`.
- [ ] The `scale:` line at party level 25 to 30 with four members reads `bosses centre ... (103%), ... HP 75%, power 100%`.
- [ ] A story boss around level 30 to 40 on Normal: say how long it took and whether it still feels too long. The `battle: won` line has the seconds.
- [ ] Sanctity, with Lux (the write that is not proven). In a dungeon with a closed chest, with Custom on and **Boss power (%)** at 100, run `ffrap_bossfight 9039 quiet` and open the chest. In the battle, run `ffrap_scale show lux`, and note what Banishga hits for. Load the save, set Boss power to 50, close the menu, and do it again. The second `in battle:` line should have a `Divine` of about half the first, the same `Mind`, and Banishga should hit for clearly less. Send both logs. Load the save after, and do not save over it.
- [ ] A boss that heals or uses Light magic does not heal for 0, hit for 0, or hit for a huge number.
- [ ] A DeathLink received in the field shows nothing on screen, and the next battle has the cast. The log has `held for the next battle`.

### Round 222: progressive Mastery Ranks

`mastery_rank_items: progressive` gives each Vision one item, such as "Progressive Y'shtola Mastery Rank". Each copy teaches the skill of its next rank. Copy `Scripts` and the apworld, and generate a new seed with `shuffle_mastery_ranks: vanilla` and `mastery_rank_items: progressive`.

- [ ] Optional: with `mastery_rank_checks: each_character`, "Progressive Y'shtola Mastery Rank (Lid)" gives the skill to Lid only.

### Round 219: Umbra, and the story's music

Everything passed but his difficulty, which goes to the testers: the user beat him with the scaling turned down. He is in the highest tier (D). Umbra needs a new seed with `include_bosses` on.

- [ ] Say how hard he is at your level. He is weak to light, but counters light hits. Any other hit makes him charge power.

### Round 218: Chloe's weapon event and the Bow's pedestal (PR #4)

Chloe's weapon event is a check now ("Quest: Chloe's Weapon"), and its Ancient Bow opens Dabih's pedestal in the Chamber of Arms, a check with `include_chamber_of_arms` on. Copy `Scripts` and the apworld, and generate a new seed with `include_side_quests` and `include_chamber_of_arms` on.

- [ ] Say how hard Dabih is at your level. He is weak to ice and light, and the logic asks for one of them.
- [ ] On a seed made before this build, with the side quests on (a 1.0.1 or 1.1.4 seed): Chloe gives the real Ancient Bow, and no `check quest:100` line comes.

### Round 217: the bosses' new flags

Lazarov and Archwitch Fina came back and were beaten on 2026-12-22. One check is left. Copy `Scripts` only.

- [ ] On a seed where the Arena is not started: clear its first rank. No `check boss:9029` line comes.

### Round 214: shops and the Arena in another language

A tester playing in another language saw the stand-ins in shops, not the Archipelago items: the mod matched the stand-ins' English names. It now reads them from the game in its own language. It is in v1.1.5. Copy `Scripts` and the apworld. It needs a seed with shopsanity on, and for the last check `arena_ranks` 1 or more. Set the game's text language to anything but English (German, French, Japanese).

- [ ] The log shows mod `1.1.5` or later and the line `shops: stand-in names read in the game's language (item 1 reads "...")`, with Potion's name in that language.
- [ ] A shop's slots show the Archipelago items' names in their colors, not the stand-ins' names (a knife, a Shuriken, a Golden Shell).
- [ ] Hovering a slot shows no stand-in description.
- [ ] The buy dialog names the Archipelago item. Buying it sends the check.
- [ ] Optional: the Colosseum's first-time reward line names the Archipelago item.
- [ ] Switch back to English: shops still show the Archipelago items.

### PopTracker map tracker beta (idea 47)

Pack v1.1.6, mod and apworld 1.1.6. The pack's build is in PopTracker's title bar after the layout's name. Install and use: [docs/poptracker.md](poptracker.md). Say which layout you use (1440p or compact) and send a screenshot with anything that looks wrong.

- [ ] A hinted check is marked on the map until it is found.
- [ ] With `include_chamber_of_arms` and the side quests on, Dabih is listed in the Chamber of Arms.
- [ ] Green and red checks match what you can reach. Name any check that is red but reachable, or green but locked, and how you got there.
- [ ] Each check's pin sits where the chest, shiny or shard is in the game. Name any that are off.
- [ ] A Vision's stars match its awakening level in the save (0 to 3), after an upgrade too.
- [ ] Story and cave bosses light up when beaten, and checks past a beaten boss turn green.

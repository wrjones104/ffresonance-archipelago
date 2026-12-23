# Playtesting checklist

Only open items that still need to be tested in game live here. Once tested, record the results in [docs/playtesting_archive.md](playtesting_archive.md) and remove completed items from this file. Automated suite tests are documented in [tests/README.md](../tests/README.md).

Current builds: mod and world `1.1.6` (mod build `4ce0630a`, apworld build `3e0ad6c8`), on the game as updated on 2026-12-10. The last release is v1.1.5 (tester pre-release, tag `1.1.5`, from dddadbe, 2026-12-22: mod build `d768d986`, apworld build `fa2ecaa3`).

Install: copy `Scripts`, `Assets` and the apworld from `dist`. Send the `[FFRAP]` lines of `UE4SS.log`. If the game crashes, send `Mods/FFRArchipelago/ap_trace.txt`, the crash folder, and the log before starting the game again.

## Open

### Round 222: progressive Mastery Ranks

`mastery_rank_items: progressive` gives each Vision one item, such as "Progressive Y'shtola Mastery Rank". Each copy teaches the skill of its next rank. Copy `Scripts` and the apworld, and generate a new seed with `shuffle_mastery_ranks: vanilla` and `mastery_rank_items: progressive`.

- [ ] The log shows mod `1.1.6` (build `4ce0630a`) and the client apworld build `3e0ad6c8`.
- [ ] The first copy of a Vision's item teaches its rank 1 skill, whatever MRP you have. The Vision's Mastery Bonuses list shows that skill with no lock, and the skill works in a battle.
- [ ] The second copy teaches its rank 3 skill, and the rank 1 skill stays.
- [ ] Optional: with `mastery_rank_checks: each_character`, "Progressive Y'shtola Mastery Rank (Lid)" gives the skill to Lid only.

### Round 219: Umbra, and the story's music

Umbra's fight and the music passed. These are left. Umbra needs a new seed with `include_bosses` on.

- [ ] Lose to him, or leave the map before fighting: he is there again, and the fight starts again.
- [ ] Say how hard he is at your level. He is weak to light, but counters light hits. Any other hit makes him charge power.
- [ ] On a seed made before this build, he is not in the Wandering Lands.
- [ ] On a save that is not a seed's, the Cave of Waters and other music are the game's own.
- [ ] Optional, with `music_shuffle` on: both places play a shuffled track.

### Round 218: Chloe's weapon event and the Bow's pedestal (PR #4)

Chloe's weapon event is a check now ("Quest: Chloe's Weapon"), and its Ancient Bow opens Dabih's pedestal in the Chamber of Arms, a check with `include_chamber_of_arms` on. Copy `Scripts` and the apworld, and generate a new seed with `include_side_quests` and `include_chamber_of_arms` on.

- [ ] The log shows mod `1.1.5` (build `d768d986`) and the client apworld build `fa2ecaa3`, or the current builds above.
- [ ] After Secrets Unearthed, Chloe in Felicitas starts the event, and in the Chamber of Arms she gives the Archipelago item: the pop-up names it, and the check goes out (`quest:100` in the log). No Ancient Bow comes with it.
- [ ] With the Ancient Bow received, Dabih's pedestal starts the fight, and the win sends `boss:9952` and its Crystal Fragment. The window after it names the check's item, not the Artemis Bow.
- [ ] Say how hard Dabih is at your level. He is weak to ice and light, and the logic asks for one of them.
- [ ] On a seed made before this build, with the side quests on (a 1.0.1 or 1.1.4 seed): Chloe gives the real Ancient Bow, and no `check quest:100` line comes.

### Round 217: the bosses' new flags

Lazarov and Archwitch Fina came back and were beaten on 2026-12-22. Two checks are left. Copy `Scripts` only.

- [ ] Save after a boss win, quit the game and load again. The `boss flags:` line does not come back, and Lazarov stays gone.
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

# Playtesting checklist

Only open items that still need to be tested in game live here. Once tested, record the results in [docs/playtesting_archive.md](playtesting_archive.md) and remove completed items from this file. Automated suite tests are documented in [tests/README.md](../tests/README.md).

Current builds: `main` is mod and world `1.2.0` (mod build `4d6d7681`, apworld build `f3b49dfb`). v1.1.7 is not released: its package (mod build `e7fbfa8e`, from a256e90 on the laptop's `release/1.1`) is from before round 224 and has to be made again. The last release is v1.1.6 (stable, tag `1.1.6`, from 31abe95, 2026-12-26: mod build `4ce0630a`, the same apworld build).

Install: copy `Scripts`, `Assets` and the apworld from `dist`. Send the `[FFRAP]` lines of `UE4SS.log`. If the game crashes, send `Mods/FFRArchipelago/ap_trace.txt`, the crash folder, and the log before starting the game again.

## Open

### Round 224: the save cards' Archipelago line on both computers (before v1.1.7 is released)

The gold line on the Load and Save cards now goes with Steam Cloud. Copy `Scripts` to both computers, from the same commit. No new seed is needed. Quit the game, and let Steam finish its sync, before you change computers.

- [ ] The log shows `version 1.2.0 (build 4d6d7681)` and `save cards: GameSaveDataFFRAP.sav beside the game's saves goes with Steam Cloud`.
- [ ] The Load screen lists the same saves as before: no extra slot, no damaged one, and loading works.
- [ ] Save once on the first computer and quit. On the second, open the Load screen before you load anything: those saves show their line, with the slot name and server.
- [ ] Save on the second computer and quit. The first one shows the line for that save.

### Round 223: Sanctity and quiet DeathLinks (before v1.1.7 is released)

- [ ] Sanctity in a battle. One fight with Lux is enough now, at any level: run `ffrap_scale show lux` in it and send the log. The `in battle:` line's `Divine` should be about the row line's `Mind` and `Divine` added together, not `Mind` alone.
- [ ] A DeathLink received in the field shows nothing on screen, and the next battle has the cast. The log has `held for the next battle`.

### Round 218: Chloe's weapon event and the Bow's pedestal (PR #4)

Chloe's weapon event is a check now ("Quest: Chloe's Weapon"), and its Ancient Bow opens Dabih's pedestal in the Chamber of Arms, a check with `include_chamber_of_arms` on. Copy `Scripts` and the apworld, and generate a new seed with `include_side_quests` and `include_chamber_of_arms` on.

- [ ] Say how hard Dabih is at your level. He is weak to ice and light, and the logic asks for one of them.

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

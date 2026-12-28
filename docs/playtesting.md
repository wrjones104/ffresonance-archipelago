# Playtesting checklist

Only open items that still need to be tested in game live here. Once tested, record the results in [docs/playtesting_archive.md](playtesting_archive.md) and remove completed items from this file. Automated suite tests are documented in [tests/README.md](../tests/README.md).

Current builds: `main` is mod and world `1.2.0` (mod build `d58c4253`, apworld build `f3b49dfb`). The last release is v1.1.7 (stable, tag `1.1.7`, from eca6c38 on `release/1.1`, 2026-12-28: mod build `be001d79`, the same apworld build). `main` adds round 225's probe commands to it.

Install: copy `Scripts`, `Assets` and the apworld from `dist`. Send the `[FFRAP]` lines of `UE4SS.log`. If the game crashes, send `Mods/FFRArchipelago/ap_trace.txt`, the crash folder, and the log before starting the game again.

## Open

### Round 225: the Librasanity probe, MRP, and a Dirnado start

Copy `Scripts` only. No new seed is needed, but **use a save you do not need**: parts 3 and 4 write to it. Type the commands in the console, and send `UE4SS.log` after.

- [ ] The log shows mod `1.2.0 (build d58c4253)`.

**1. When a scan counts.** Type `ffrap_libra watch` first. Use an enemy you have not scanned for each line, and leave a few seconds between steps.

- [ ] Type `ffrap_libra give`. A member who did not know Libra has it in the Skills menu in battle, and it works.
- [ ] Scan an enemy, wait 5 seconds, then win.
- [ ] Scan another enemy, then escape.
- [ ] Scan another enemy, then lose the battle and pick Retry. Scan nothing, and win.
- [ ] Scan another enemy, win, then load your last save without saving. Type `ffrap_libra` after the load.
- [ ] Does the game stutter with the watch on? Type `ffrap_libra watch off` after.

**2. Any boss you have not beaten, if one is near.** With the watch on:

- [ ] Scan the boss, then win. Say which boss.

**3. Enemies marked as scanned.**

- [ ] Type `ffrap_libra mark all`, then start a battle with an enemy you never scanned. Its weaknesses and details show as if you had.

**4. MRP.** Give one member a Vision they have never worn in a battle.

- [ ] Note each member's Mastery Rank, then type `ffrap_mastery add 400`. Open the abilities menu before any battle. Say which ranks went up.
- [ ] After one battle, say whether any more went up, and whether the game showed a rank up.

**5. A Dirnado start (idea 72).** Make a new Archipelago game with `starting_continent: dirnado`.

- [ ] Before any map change, type `ffrap_functions CPP_MapManager` and send `functions.txt` from the mod's folder.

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

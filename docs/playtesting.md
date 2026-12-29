# Playtesting checklist

Only open items that still need to be tested in game live here. Once tested, record the results in [docs/playtesting_archive.md](playtesting_archive.md) and remove completed items from this file. Automated suite tests are documented in [tests/README.md](../tests/README.md).

Current builds: `main` is mod and world `1.2.1` (mod build `d9afccef`, apworld build `e2511836`). The last release is v1.2.0 (tester pre-release, tag `1.2.0`, from 1f01943 on `main`, 2026-12-28: mod build `4f142edc`, apworld build `b81a02b1`). The stable release is v1.1.7 (tag `1.1.7`, from eca6c38 on `release/1.1`, 2026-12-28: mod build `be001d79`, apworld build `f3b49dfb`).

Install: copy `Scripts`, `Assets` and the apworld from `dist`. Send the `[FFRAP]` lines of `UE4SS.log`. If the game crashes, send `Mods/FFRArchipelago/ap_trace.txt`, the crash folder, and the log before starting the game again.

## Open

### Round 231: Checks in the skills menu

Copy `Scripts` only. The apworld is the same as round 230's, so a run already started can go on. It needs a seed with `shuffle_party_skills` on. Save first: this adds to one of the game's own menus. If the game crashes there, `ap_trace.txt` has the step.

- [ ] The log shows mod `1.2.1 (build d9afccef)`.
- [ ] Open a member's skills from Equipment & Abilities. **Checks** is the last entry on the left, with the Archipelago logo, and its help text is right.
- [ ] Pick it: the right side lists each level and what its check holds, in the item's color. Levels not reached yet are dim. Compare it with that member's Level Up window.
- [ ] Go up and down the left list, with the controller or keys and with the mouse. Skills, the Vision's skills and Limit Bursts show their own lists as before, and Checks never stays behind.
- [ ] Press confirm on Checks, then back. Nothing gets stuck.
- [ ] Open it for Nichol (the longest list, up to 18 rows), for another member, and for a Fina with Summon Esper. All rows fit the window, and no other entry has the logo.
- [ ] Say whether "SKILL LIST" over the page should say something else.

### Round 230: the trap items

Copy `Scripts` and the apworld, and generate a new seed with `trap_chance: 100`, so traps come fast. The template yaml has the two new options, `trap_chance` and `trap_weights`. Set two or three traps to 0. Round 229's checks can go on the same seed.

- [ ] The log shows mod `1.2.1 (build 192d7d7e)` and apworld build `e2511836`.
- [ ] A check that holds a trap: the feed names it in red ("Received Slow Trap"), and the next battle has it, about 2 s in, with the banner "Trap: Slowga".
- [ ] Get two or three before a battle. They come one battle at a time, the oldest first.
- [ ] With one or more waiting, save, close the game and start it again. They still come. `ffrap_trap` with no name says how many wait.
- [ ] Load a save from before a trap that already went off. Its items come in again, and that trap does not go off a second time.
- [ ] The traps you set to 0 are not in the spoiler.
- [ ] Optional, with a second player: a trap they find for you reads "Trap from <their name>: ...".

### Round 229: Knockdown on the first turn, and the rare scans option

The first check works on any Archipelago save. The commands go in the UE4SS console.

- [ ] On the field, `ffrap_deathlink mode hp 30`, then `ffrap_deathlink test Bob`. In the next battle the first enemy to act uses Knockdown. Try three or four battles, with a fresh `test Bob` before each. If an enemy attacks as normal first, send the log.
- [ ] A trap in a boss battle: `ffrap_trap poison` on the field, then start the boss. Left from round 228.
- [ ] Optional: a new seed with `librasanity: true` and `exclude_rare_scans: false`. The spoiler has something other than filler or a trap on at least one of the eight rare scans: Wraith Soldier, Tunnel Armor, Nanochu, Crunchu, Mammon, A-Type Magitek Armor+, Lieutenant or Amoebozoa. It's luck, so one seed may have none.

### Rounds 226 and 227: what is left for testers

Mod and world 1.2.0. Part of a longer play with `librasanity: true`.

- [ ] Each enemy `ffrap_libra` lists is met where the list says. Name any that never shows up.
- [ ] Optional, `librasanity_libra: item` with `shuffle_party_skills: vanilla` and `party_skill_items: progressive`: Nichol's second Progressive skill teaches Water, and the Level Up window at level 2 names that check's item.
- [ ] Optional, `librasanity_libra: item` with `mixed_skill_chaos: true`: no member, Vision or Mastery Rank shows Libra before the item.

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

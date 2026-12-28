# Playtesting checklist

Only open items that still need to be tested in game live here. Once tested, record the results in [docs/playtesting_archive.md](playtesting_archive.md) and remove completed items from this file. Automated suite tests are documented in [tests/README.md](../tests/README.md).

Current builds: `main` is mod and world `1.2.0` (mod build `aeeb8fe1`, apworld build `c219b300`). The last release is v1.1.7 (stable, tag `1.1.7`, from eca6c38 on `release/1.1`, 2026-12-28: mod build `be001d79`, apworld build `f3b49dfb`). `main` adds Librasanity and MRP items to it.

Install: copy `Scripts`, `Assets` and the apworld from `dist`. Send the `[FFRAP]` lines of `UE4SS.log`. If the game crashes, send `Mods/FFRArchipelago/ap_trace.txt`, the crash folder, and the log before starting the game again.

## Open

### Round 226: Librasanity, MRP items and enemies scanned from the start

Copy `Scripts` and the apworld (`dist/ff_resonance.apworld`), and generate a new seed with `librasanity: true`. Part 1 needs nothing else set. Part 3 needs its own seed.

- [ ] The log shows mod `1.2.0 (build aeeb8fe1)` and the client's apworld build `c219b300`.

**1. Scan checks** (`librasanity_libra: everyone`).

- [ ] Every starting member has Libra in the Skills menu in the first battle.
- [ ] Scan an enemy and win. Its check goes out as the field comes back.
- [ ] Scan another enemy and escape. Its check goes out too.
- [ ] Scan three enemies in one battle. Three checks go out.
- [ ] A party member who joins later has Libra.
- [ ] Type `ffrap_libra`. The log lists the enemies left, by area. The ones you scanned are not there.
- [ ] Say whether 246 scans feel like too many, and whether any listed enemy never shows up where the list says.
- [ ] Load a save of your own (not the seed's), and scan something. No `check scan:` line comes.

**2. MRP items.** Type `/send <you> 150 MRP` in the server console, or wait for one.

- [ ] With Visions worn: each member's MRP for the worn Vision goes up by 150.
- [ ] With no Visions worn: 3,000 gil comes instead, with a notice.
- [ ] Say whether 50, 150 and 400 MRP feel like the right sizes.

**3. Enemies scanned from the start.** The mod writes the weaknesses now as well as the details, which has not been tried in game. Use a save you do not need for the first line.

- [ ] Type `ffrap_libra mark 5` (Goblin), then meet one. It shows its HP and its weaknesses. If the game crashes here, stop and send the log.
- [ ] On a new seed with `start_with_enemies_scanned: true` and `librasanity: false`: every enemy shows its weaknesses, a boss too. No scan checks go out.

**4. Libra as an item** (optional, `librasanity_libra: item`).

- [ ] Only Nichol can use Libra until the item comes. Then everyone can, after a save and load too.

**5. A Dirnado start (idea 72).**

- [ ] On `starting_continent: dirnado`, a notice says to walk into Dilmagia and out again. After that, random battles come.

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

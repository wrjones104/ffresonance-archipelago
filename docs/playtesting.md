# Playtesting checklist

Only open items that still need to be tested in game live here. Once tested, record the results in [docs/playtesting_archive.md](playtesting_archive.md) and remove completed items from this file. Automated suite tests are documented in [tests/README.md](../tests/README.md).

Current builds: mod and world `1.1.5` (mod build `d768d986`, apworld build `fa2ecaa3`), on the game as updated on 2026-12-10. The last release is v1.1.4 (tester pre-release, tag `1.1.4`, from 89ca35d, 2026-12-18: mod build `d2b7c333`, apworld build `67e92685`).

Install: copy `Scripts`, `Assets` and the apworld from `dist`. Send the `[FFRAP]` lines of `UE4SS.log`. If the game crashes, send `Mods/FFRArchipelago/ap_trace.txt`, the crash folder, and the log before starting the game again.

## Open

### Round 218: Chloe's weapon event and the Bow's pedestal (PR #4)

Chloe's weapon event is a check now ("Quest: Chloe's Weapon"), and its Ancient Bow opens Dabih's pedestal in the Chamber of Arms, a check with `include_chamber_of_arms` on. Copy `Scripts` and the apworld, and generate a new seed with `include_side_quests` and `include_chamber_of_arms` on.

- [ ] The log shows mod `1.1.5` (build `d768d986`) and the client apworld build `fa2ecaa3`.
- [ ] After Secrets Unearthed, Chloe in Felicitas starts the event, and in the Chamber of Arms she gives the Archipelago item: the pop-up names it, and the check goes out (`quest:100` in the log). No Ancient Bow comes with it.
- [ ] With the Ancient Bow received, Dabih's pedestal starts the fight, and the win sends `boss:9952` and its Crystal Fragment. The window after it names the check's item, not the Artemis Bow.
- [ ] Say how hard Dabih is at your level. He is weak to ice and light, and the logic asks for one of them.
- [ ] On a seed made before this build, with the side quests on (a 1.0.1 or 1.1.4 seed): Chloe gives the real Ancient Bow, and no `check quest:100` line comes.

### Round 217: the bosses' new flags

Lazarov and Archwitch Fina came back and were beaten on 2026-12-22. Two checks are left. Copy `Scripts` only.

- [ ] Save after a boss win, quit the game and load again. The `boss flags:` line does not come back, and Lazarov stays gone.
- [ ] On a seed where the Arena is not started: clear its first rank. No `check boss:9029` line comes.

### Round 216: 25 fragments, and the feel past the level cap

The cap itself passed on 2026-12-22. Copy `Scripts` and the apworld.

- [ ] A new seed with no `final_boss_fragments` in its yaml: the Seed tab asks for 25 fragments.
- [ ] Raise a cap you had set. The next `scale:` line has the higher levels.
- [ ] Say how the EXP, gil and MRP feel once you are past the cap: they stop growing with the levels.

### Round 215: learned passives in the Skills list, and shop prices up to 3,000

Copy `Scripts` and the apworld. The first checks need a `mixed_skill_chaos` seed where a character has received a passive (such as "Archwitch Fina: HP +20%"). An existing seed works for them. The last one needs a new seed.

- [ ] The log shows the line `skill list: SetActionIdList hook registered` once you are on the field.
- [ ] Open Equipment & Abilities on that character and point at **Skills** on the left. The Skill List shows the passive after the active skills, with its name and icon. The log says `skill list: <name> shows 1 passives`.
- [ ] Move to the other categories (the Vision, Limit Bursts, Summon Esper) and back. The passive shows only under Skills.
- [ ] Move onto the passive in the Skill List. Say what the tooltip shows, and whether anything looks wrong.
- [ ] A character with no passive has the same list as before.
- [ ] If the game crashes or freezes in that menu, send `ap_trace.txt`: its last line names the step. If the passive is missing, send the `skill list:` lines.
- [ ] A new seed with shopsanity and no `shop_price_max` in the yaml: no shop slot costs more than 3,000 gil.

### Round 214: shops and the Arena in another language

A tester playing in another language saw the stand-ins in shops, not the Archipelago items: the mod matched the stand-ins' English names. It now reads them from the game in its own language. This is not in v1.1.4: test it with the next release. Copy `Scripts` and the apworld. It needs a seed with shopsanity on, and for the last check `arena_ranks` 1 or more. Set the game's text language to anything but English (German, French, Japanese).

- [ ] The log shows mod `1.1.5` (build `c54901ff`) and the line `shops: stand-in names read in the game's language (item 1 reads "...")`, with Potion's name in that language.
- [ ] A shop's slots show the Archipelago items' names in their colors, not the stand-ins' names (a knife, a Shuriken, a Golden Shell).
- [ ] Hovering a slot shows no stand-in description.
- [ ] The buy dialog names the Archipelago item. Buying it sends the check.
- [ ] Optional: the Colosseum's first-time reward line names the Archipelago item.
- [ ] Switch back to English: shops still show the Archipelago items.

### Round 213: Normal's band, the low-level cap, small parties, late Cave Masters (ideas 65 and 68)

Copy `Scripts` and the apworld, and generate a new seed. Play on vanilla skills (no `mixed_skill_chaos`) unless a check says otherwise. The `scale:` line in the log gives each band.

- [ ] The log shows mod `1.1.4` (build `d2b7c333`, the v1.1.4 release) or a later build, and the client apworld build `67e92685`.
- [ ] A level 1 start off Grandshelt (Mysidia, Pharm or Gronoa) on Normal: enemies are at level 1 (`1 to 1` in the `scale:` line), and the first fights can be won. Say how hard they hit.
- [ ] A Grandshelt start on Normal at party level 3 to 5: field enemies take more than one or two hits, and the first boss is a real fight (round 159's report, which this round must not bring back).
- [ ] Party level 20 to 30 on Normal with four members, in a region ahead of the party: enemies sit two levels over the centre at most. Say how long hallway fights take, and whether they still feel spongy.
- [ ] With three members, the `scale:` line's enemy HP and attack are 6% lower than with four (one empty slot).
- [ ] Salome's Crystal Fragment and fight come into logic only with five members and four continents; Jotunn's and Malboro Varietas's only with six continents and the Airship.
- [ ] Optional, on a `mixed_skill_chaos` seed: Casual, for enemies and bosses, feels like vanilla Normal.

### PopTracker map tracker beta (idea 47)

Pack v1.1.5, mod and apworld 1.1.5. The pack's build is in PopTracker's title bar after the layout's name. Install and use: [docs/poptracker.md](poptracker.md). Say which layout you use (1440p or compact) and send a screenshot with anything that looks wrong.

- [ ] The title bar shows the pack's build (`v1.1.5 build <hash>`) after loading it. Say which build you have.
- [ ] The map tab follows you: walk into a town, a dungeon, and back to the world map. It should switch within about a second.
- [ ] Each continent unlock has its own color and short name.
- [ ] The counters at the top of the Items tab: "Done" matches the client's count, and PopTracker does not stutter while they update.
- [ ] Bosses, side quests and shops have pins in the right places, and a place's world map pin turns green when a check inside is in logic.
- [ ] A hinted check is marked on the map until it is found.
- [ ] With `include_chamber_of_arms` and the side quests on, Dabih is listed in the Chamber of Arms.
- [ ] Green and red checks match what you can reach. Name any check that is red but reachable, or green but locked, and how you got there.
- [ ] Each check's pin sits where the chest, shiny or shard is in the game. Name any that are off.
- [ ] Party members, Visions and key items light up when received.
- [ ] A Vision's stars match its awakening level in the save (0 to 3), after an upgrade too.
- [ ] Story and cave bosses light up when beaten, and checks past a beaten boss turn green.
- [ ] The whole Items tab fits your screen in the layout you picked.

### Round 212: mixed chaos (idea 28)

Everything else passed (2026-12-16). This one goes to the v1.1.3 testers. It needs a seed with `mixed_skill_chaos: true`.

- [ ] A character who receives a passive ("Rain: HP +20%") has its effect with no AP spent. Say whether a menu lists it.

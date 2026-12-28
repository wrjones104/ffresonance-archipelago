# Playtesting checklist

Only open items that still need to be tested in game live here. Once tested, record the results in [docs/playtesting_archive.md](playtesting_archive.md) and remove completed items from this file. Automated suite tests are documented in [tests/README.md](../tests/README.md).

Current builds: `main` is mod and world `1.2.1` (mod build `f75d12cc`, apworld build `b81a02b1`). The last release is v1.2.0 (tester pre-release, tag `1.2.0`, from 1f01943 on `main`, 2026-12-28: mod build `4f142edc`, apworld build `b81a02b1`). The stable release is v1.1.7 (tag `1.1.7`, from eca6c38 on `release/1.1`, 2026-12-28: mod build `be001d79`, apworld build `f3b49dfb`).

Install: copy `Scripts`, `Assets` and the apworld from `dist`. Send the `[FFRAP]` lines of `UE4SS.log`. If the game crashes, send `Mods/FFRArchipelago/ap_trace.txt`, the crash folder, and the log before starting the game again.

## Open

### Round 228: the trap probe, and DeathLink after its probe was taken out

Copy `Scripts` only. Any Archipelago save works, no new seed. The commands go in the UE4SS console. Use battles that last a few turns, so save first and turn enemy scaling up if they end too fast.

- [ ] The log shows mod `1.2.1 (build f75d12cc)`.
- [ ] In a random battle, `ffrap_trap slow Alice`. An enemy casts at once, the banner reads "Trap from Alice: Slowga", and the party is slowed. Playing on, the ailment stays until its turns run out.
- [ ] In the same battle or others, each of `badbreath`, `poison`, `blind`, `silence`, `sleep`, `confusion`, `berserk`, `debrave`, `defaith`, `deprotect` and `deshell`. Each shows its icon on the party. Blind, silence, sleep, confusion and Bad Breath miss a member half the time.
- [ ] Say which ones feel too harsh or too weak, sleep and confusion most of all.
- [ ] On the field, `ffrap_trap all`, then three battles. Each battle gets one trap, about 2 s in, and the game goes on as normal after it.
- [ ] A trap in a boss battle: `ffrap_trap poison` on the field, then start the boss.
- [ ] `/deathlink` on in the client. On the field, `ffrap_deathlink test Bob` and `ffrap_trap slow Alice`. The next battle has the DeathLink and no trap. After a Load, the trap comes in the next battle.
- [ ] In a battle, `ffrap_trap slow`, and after it `ffrap_deathlink test Bob`. The DeathLink ends the battle, and Retry is greyed out.
- [ ] `ffrap_deathlink mode hp 30`, then `ffrap_deathlink test Bob` in a battle. An enemy's own turn becomes Knockdown, "DeathLink: Knockdown" shows, and the damage stays.
- [ ] Send `UE4SS.log`. Its `trap: statuses:` lines say which ailments each member had.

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

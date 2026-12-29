# Tests

```
python tests/run_all.py
```

The runner runs every test and prints `ok`, `FAIL` (with the last lines of output) or `skip` (with what is missing). It exits non-zero on a failure.

## What there is

| Test | What it checks |
|---|---|
| `mod/test_main.py` | `main.lua` against a stub game module. Covers the item queue, checks, sessions, save linking, the per-save item count, the skip command, the title entry, the Archipelago new game, the item feed, the chest pop-up, the `ffrap_scale` options, the scaling level cap, the boss check log line, the `ffrap_noland` commands, and the PopTracker `where` and `stars` lines (idea 47). Each numbered section is one feature. |
| `mod/test_game.py` | `game.lua` against fake UE4SS objects. Covers the save snapshot and `tools/snapdiff.py`, the probes, the title entry and its order, the version line and the logo, the item feed, the chest pop-up, enemy scaling, the no-landing boxes, and round 189's shuffled party skills (level table slots, each member's skill list with the Vision skills and passives of mixed chaos, and the levels reached), and round 215's learned passives in the equipment menu's Skill List. |
| `mod/test_deathlink.py` | DeathLink (rounds 180 to 182): `deathlink.lua` against fake battle hooks (one death line per wipe, none from a battle a DeathLink lost, a Retry as a new battle, Execution then one Defend in a battle, a DeathLink held off a battle until the next, and the ones not applied), and `game.lua`'s party, Execution and Defend against fake battle units and a fake command handler (Attack and Escape written in place as Defend, a one-target Skill or Item as Defend under the Skills command, and a new value of Defend's shape with no command yet or any other shape, never a whole array written), and Retry greyed out on the game over menu while a DeathLink's battle lasts and given back a tick after. Round 182: the three modes (Doom cast and the battle kept to its end, Knockdown at the seed's percent with its row put back when the lease ends, and a party that lives through it getting the battle back). |
| `mod/test_traps.py` | Trap items (idea 20, rounds 228 and 230): `traps.lua` against fake battle hooks. A trap waits for a battle and is cast once past its opening, one a battle, the oldest first; it waits while a DeathLink has the battle or no enemy can cast; the party's ailments are logged as they change; each trap's skill hits the whole party in the dump; and the seed's trap items are the mod's twelve. `mod/test_main.py` has the items from `ap_in.txt` to the cast, with a restart and an older save. |
| `mod/test_music.py` | The music shuffle (rounds 193 to 196, idea 9): `music.lua` against fake map and battle group tables shaped as the game has them (`bgmList[].CueName` with its `Condition`, and `bgmCueName`). A seed's remap is the same on every run and a permutation of its pool; map and battle music stay in their own pools; rows with no music and the conditions are left alone; a pass runs only when something changed, one pool a call; the shuffle is written again after a table reloads and put back for another save or a seed without the option; a battle table loaded late is shuffled when it comes in. `every_area` rolls again on each area entered (the same seed and count roll the same way), `per_track` does not. |
| `mod/test_awakening.py` | The Vision awakening probe (round 197, idea 28): `awakening.lua` against a fake `DT_VisionAwakeningMasteryData` and save. `ffrap_awake` lists the owned Visions, what each member wears and their rows; a row's `masteryPoint` or `Level`, a slot's skill and kind, and a Vision's `awakeningPoint` are written in place; `reset` puts the game's values back; a reloaded table gets the probe's values again. Round 198: `Gate` switches each awakening row on (masteryPoint 0) or off (4) by its item and puts the game's values back for another save; `Reached` lists the awakenings the moogle gave as check keys. Rounds 203 and 204: `Stars` draws each star row (gold from the save, blue for a received item) past the game's spacers, with a list card's Vision taken from the card, and `RefreshCosts` reads the moogle's prices again. Round 205: `ffrap_mastery` lists and writes the Mastery Rank rows and a member's MRP, and its `reset` leaves the awakening probe's writes alone. Round 206: `GateRanks` takes the skills out of the ranks up to the cutoff and puts received ones in rank 0, for the Vision's user when items are each member's own, with a +0 stat for each check and each missing skill (round 207); `RankUsers` puts the wearer before a Master Skill; `RanksReached` gives the check keys. Round 210: while the abilities menu is open, every Vision's rows are for the member it is on. Round 211: with chaos, a received rank teaches the skill dealt to it. Round 212: with mixed chaos, a slot takes an active or a passive, whichever it held. |
| `mod/test_skip.py` | The prologue skip against a fake new-game save, and the new start against a fake start setting and `NewGame` row. |
| `mod/test_skill_checks.py` | Checks in the skills menu (idea 81, round 231): `skill_checks.lua` against a fake menu. A member with checks gets the entry and its page, the page turns with the picked entry, and an entry used again for another command is the game's own. |
| `mod/test_mastery_list.py` | The Mastery Bonuses list (round 207): `mastery_list.lua` against fake list rows. Each check's line gets its scout and each missing skill's line its name, lit by what the member has reached and received; a received skill's row stays the game's; a second draw makes nothing new; a row used again gets its own name back; long lists and names are drawn smaller; nothing is loaded from the hook; other saves keep the game's list. |
| `mod/test_libra.py` | Librasanity (idea 30): `libra.lua` against a fake save. A scanned enemy of a random battle is a check and a boss is not; the enemies left are listed by area; writing an enemy as scanned writes its elements too and leaves party members and Visions alone; every member learns Libra once, or loses it until its item is in. |
| `tools/test_gen_from_dump.py` | `tools/gen_from_dump.py` against a small fake dump: names, class defaults, map ids, party skills, Vision awakening and Mastery Rank rows, the map pictures' places (`land_capture.tsv`), and the `--check` report. |
| `tools/test_place_poptracker_pins.py` | `tools/place_poptracker_pins.py` and the PopTracker pack's map following (idea 47): the areas from `land_capture.tsv` with each picture's size from its PNG, a pin's pixel from a capture area, world map tabs named by continent, a pinned check as its own child location, and `archipelago.lua` against a fake `Tracker` opening the player's map tab, lighting a beaten boss and drawing a Vision's stars. |
| `tools/test_crop_boss_sprites.py` | `tools/crop_boss_sprites.py` (idea 47): a boss frame cut from its sprite sheet, trimmed and squared, a missing sheet skipped, the generator taking the sprite over the face, and the chocobo icon tinted yellow. |
| `tools/test_crashstack.py` | `tools/crashstack.py`: a minidump read without the game, and the PDB chosen by the crashed UE4SS.dll's timestamp and size, or none. |
| `tools/test_ue4ss_switch.py` | `tools/ue4ss_switch.py`: two UE4SS versions switched both ways beside a fake game, with the player's mods, mod list and settings kept. |
| `tools/test_package_release.py` | `tools/package_release.py`: the release's three files, the mod zip's contents, and that the zip and the apworld carry the builds the script names. |
| `tools/dump_game` (build) | The game dump tool builds. Running it needs the game, so the tests only build it. Skipped without the .NET SDK. |
| `client/test_death_link.py` | The client's DeathLink side: `cfg deathlink`, `deathlink_mode` and `deathlink_hp` lines (death and 30 for a seed from before round 182), a received DeathLink written to `ap_death_in.txt`, and which `death` lines from the mod are sent (not another seed's, an old one, a malformed one, or one while off; at most one every 5 s). |
| `client/test_where.py` | The `where` and `stars` lines from the mod put in data storage for the PopTracker pack (idea 47), once per change. |
| `client/test_session_key.py` | The client's session key with Archipelago 0.6.7 (seed name from `RoomInfo`). |
| `client/test_scout.py` | Location scouting and the `scout` lines. |
| `client/test_version.py` | The client's world version and build, from the folder and from the built `.apworld`. |
| `apworld/ff_resonance/test/` | The world's generation tests, in Archipelago's own framework. |

The fakes stand in for the engine. They follow what the game showed in test rounds, so when the game surprises us, the fake changes too (for example, a template widget that is never drawn, round 22).

## Setup, once

**Mod tests:** these need a Python with `lupa` (Lua 5.4):

```
python -m venv .venv-tests
.venv-tests\Scripts\pip install lupa
```

The runner finds `.venv-tests` by itself. `FFRAP_LUA_PYTHON` points it at another Python.

**Client and world tests:** these need Archipelago's Python (`FFRAP_AP_PYTHON`, default `C:\Projects\archipelago\venv`) and a scratch copy of an Archipelago checkout:

```
python tests/make_aptest.py C:\Projects\archipelago
```

The copy goes to `%LOCALAPPDATA%\ffrap-aptest`, or `FFRAP_APTEST`. The tests copy the world into it each run, so your own checkout is never changed. Make the copy again after you update Archipelago.

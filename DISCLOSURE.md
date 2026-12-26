# AI disclosure

## Was AI used?

Yes, a lot.

## Which tools?

Claude Code (Anthropic), using Claude Opus models, in the Claude desktop app.

## What was it used for?

**Written by Claude:**
- The UE4SS Lua mod: every file in `FFRArchipelago/Scripts`.
- The Archipelago world and client: everything in `apworld/ff_resonance`, including its tests and docs.
- The tools in `tools/`: among them the fake server, the data generators, the apworld builder, the release packager, the data explorer page (`docs/explorer.html`), and the game data dump (`tools/dump_game`, built on the CUE4Parse library, and `tools/gen_from_dump.py`).
- Most of the text in `README.md`, `IDEAS.md` and the files in `docs/` (the design docs, the test plans and their archive), and the GitHub release notes, with notes from me reworded and checked against the game data.
- Research: reading the installed mods (FFR Modding Tools / FFRSLib, FFRS_QoL) and FFR-Randomizer to find out which engine calls and data tables to use.

**Contributed by SoriiOnABudget, also written with Claude:**
- The first version of DeathLink, the music shuffle, most of the PopTracker map tracker, and Chloe's weapon event (pull requests 1 to 4). Their commits name Claude as author or co-author. SoriiOnABudget tested the first three in game or in PopTracker, and I tested Chloe's event. I changed parts of them with Claude after that.

**Done by me:**
- The project's direction and design: a separate project, the game mod as a proof of concept before the apworld, the location types, and the ideas in `IDEAS.md` (Tablet Shards, skipping the prologue, an open-world mode, vehicle gates).
- The game knowledge in `docs/progression.md`.
- The yaml's option text (the docstrings in `options.py`), rewritten by me for v0.34.0.
- All in-game testing. Each test round's logs, dumps and `seen.tsv` files came from my play sessions. That's how we learned how the game really behaves, and it caught several bugs the off-line tests had missed.
- The game data in `data/chests.tsv` and `data/shinies.tsv`, which I exported or recorded in game with the mod's commands.
- Deciding what to keep, and approving each commit.

## How extensively?

Claude wrote nearly all of the code and most of the documentation. My part was design, direction, testing and review.

## How much human review?

Every change was tested in the real game, apart from the checks still open in `docs/playtesting.md`. Code review:

| Part | Files | Reviewed by me |
|---|---|---|
| Game mod | `FFRArchipelago/Scripts/*.lua` | Yes |
| World: items, locations, options | `items.py`, `locations.py`, `options.py`, `world.py` | Yes, and in progress as we go |
| Client and bridge | `client.py`, `components.py` | Yes |
| Generated data | `data.py`, `tools/gen_apworld_data.py` | Yes |
| Tests | `test/` | Yes |
| Docs | `docs/`, `README.md` | Yes |

## Credits

The mod copies no code from other mods. It learned how to call the game from three of them, and its code still follows what they found:
- **FFRSLib**, part of FFR Modding Tools by Kanaruu: the calls that add items, party members and Visions, set story flags and the story counter, and save to a slot.
- **FFRS_QoL**: how to read whether a chest is open (`IsOpenTreasureBox`) and how to set gil.
- **FFR Bestiary**: how to tell which save slot is loaded.

**The Archipelago logo** (`FFRArchipelago/Assets/archipelago_logo.png`) is the Archipelago project's, used with credit in an unpaid project.

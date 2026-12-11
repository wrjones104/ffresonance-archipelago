# Playtesting checklist

Only open items that still need to be tested in game live here. Once tested, record the results in [docs/playtesting_archive.md](playtesting_archive.md) and remove completed items from this file. Automated suite tests are documented in [tests/README.md](../tests/README.md).

Current builds: mod `0.64.7` (`a0dce892`), world `0.33.7` (`2125a856`), round 169, on the game as updated on 2026-12-10. The last release is v0.33.6 (tag `0.33.6`, from 405c4c8). Round 169 changes the mod only: copy `Scripts`. A round 167 or 168 seed still works.

Install: copy `FFRArchipelago/Scripts` and the apworld (`dist/ff_resonance.apworld` into Archipelago's `custom_worlds`), then generate a new seed. Close the Launcher and every client window first. Send the `[FFRAP]` lines of `UE4SS.log`. If the game crashes, send `Mods/FFRArchipelago/ap_trace.txt`, the crash folder, and the log before starting the game again.

## Open from round 169

- [ ] **The Colosseum's rewards at once (round 169).** On a seed with `arena_ranks` of 1 or more, open the reception's rank battles and move through the battles. **Does each battle's first-time reward show the Archipelago item from the first frame, with no Potion before it?** Move back and forth between a battle that is a location and one that is not (a rank past the seed's `arena_ranks`): **does each show its own reward?** The log shows mod `0.64.7 (build a0dce892)` and "arena rewards: SetItemData hook registered" once the menu opens.

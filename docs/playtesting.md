# Playtesting checklist

Only open items that still need to be tested in game live here. Once tested, record the results in [docs/playtesting_archive.md](playtesting_archive.md) and remove completed items from this file. Automated suite tests are documented in [tests/README.md](../tests/README.md).

Current builds: mod `0.64.7` (`0d3c9a47`), world `0.33.7` (`2125a856`), round 171, on the game as updated on 2026-12-10. The last release is v0.33.6 (tag `0.33.6`, from 405c4c8). Rounds 169 to 171 change the mod only: copy `Scripts`. A round 167 or 168 seed still works.

Install: copy `FFRArchipelago/Scripts` and the apworld (`dist/ff_resonance.apworld` into Archipelago's `custom_worlds`), then generate a new seed. Close the Launcher and every client window first. Send the `[FFRAP]` lines of `UE4SS.log`. If the game crashes, send `Mods/FFRArchipelago/ap_trace.txt`, the crash folder, and the log before starting the game again.

## Open from round 171

- [ ] **The Colosseum's rewards at once, from the registration desk (round 171).** On a seed with `arena_ranks` of 1 or more, walk into the Colosseum and talk to the receptionist. **As the menu opens, does the first battle's reward show the Archipelago item from the first frame, with no Potion before it?** Move through a few battles too. The log shows mod `0.64.7 (build 0d3c9a47)` and "arena rewards: SetItemData hook registered" within a second of arriving, before you talk.

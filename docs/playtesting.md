# Playtesting checklist

Only open items that still need to be tested in game live here. Once tested, record the results in [docs/playtesting_archive.md](playtesting_archive.md) and remove completed items from this file. Automated suite tests are documented in [tests/README.md](../tests/README.md).

Current builds: mod `0.64.7` (`bcc239d2`), world `0.33.7` (`93dae2b2`), round 168, on the game as updated on 2026-12-10. The last release is v0.33.6 (tag `0.33.6`, from 405c4c8). Copy `Scripts` and the apworld, and generate a new seed (round 167 changes the boss logic). Round 168 changes the mod only: copy `Scripts`.

Install: copy `FFRArchipelago/Scripts` and the apworld (`dist/ff_resonance.apworld` into Archipelago's `custom_worlds`), then generate a new seed. Close the Launcher and every client window first. Send the `[FFRAP]` lines of `UE4SS.log`. If the game crashes, send `Mods/FFRArchipelago/ap_trace.txt`, the crash folder, and the log before starting the game again.

## DeathLink (contributed pull request)

Generate a seed with `death_link: true` for this slot and a second DeathLink slot. Copy `Scripts` and the apworld.

- [ ] **A wipe sends one DeathLink.** Lose a battle with the whole party down. **Does the other slot die, once?** The log says "deathlink: sent: The party was wiped out".
- [ ] **A DeathLink in a battle loses it.** Kill the other slot while you are in a battle. **Does the game end the battle at the end of the turn with its game over and retry screen?** **Does nothing go back to the other slot?**
- [ ] **Outside a battle nothing happens.** Kill the other slot while you are on the field, in a town or a menu. **Does nothing happen, and does the next battle start as normal?** The log says "ignored, not in a battle".
- [ ] **`ffrap_deathlink test`** in a battle loses it the same way, with no second slot.

## Open from rounds 167 and 168

- [ ] **Behemoth in tier D (round 167).** In the spoiler, Behemoth and the goal come after six continents, five party members, five Visions and the Airship. **When you meet him in logic, can a party with five members and five Visions beat him with good play?**
- [ ] **A Vision per party member (round 167).** Tier B bosses need three Visions, tier C four, tier D five. With `shuffle_visions` on you start with none, so the first tier B bosses come later than before. **In the spoiler, does each boss's sphere come after that many Visions? Do the early bosses still come at a fair pace?** Try one seed with `shuffle_visions: false` too.
- [ ] **The airship call (round 167).** The update fixed calling the airship before the story gives it. In a seed with `start_with_airship: false`, **before you receive the Airship, can you call it or find it on the world map?** **After you receive it, does it come as before?**
- [ ] **The Colosseum's shiny is gone (round 168, idea 69).** On a seed's save, win an Arena battle whose first-time reward you have not had from the game, then go to the reception. **Is there no shining spot?** The log says "colosseum: the update's compensation spot (uid 5) hidden". The log shows mod `0.64.7 (build bcc239d2)`.

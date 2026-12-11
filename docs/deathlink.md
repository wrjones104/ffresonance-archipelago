# DeathLink

Idea 41. The `death_link` option (off by default). `/deathlink` in the client turns it on or off for a session.

## What it does

- **Sending:** when the whole party is knocked out in a battle, a DeathLink goes to every other player with DeathLink on. At most one is sent per battle. A member who starts a battle knocked out does not count, and neither does one member down.
- **Receiving:** when another player dies while you are in a battle, every party member's HP goes to 0. The game ends the battle at the end of the turn with its own game over and retry screen. A battle lost this way sends nothing back.
- **Outside a battle** (field, town, menu, scene, shop), a received DeathLink is ignored and not banked. The mod says so on screen and in the log.

## The bridge (mod protocol 3)

The mod's `hello` line carries the protocol: `hello <version> 3`. The apworld's `MOD_PROTOCOL` stays 2, so an older mod still connects. With `death_link` on and an older mod, the client logs a warning, and DeathLink does nothing in game.

**Config, `ap_in.txt`:** `cfg deathlink 1|0`. Written with the seed's other `cfg` lines when the seed has `death_link` on, and again when `/deathlink` turns it on or off. The mod uses the last such line. A seed without DeathLink writes none, so the mod treats it as off.

**A wipe, `ap_out.txt`:** `death <sequence> <unix time> <cause>`, after the mod's `seed` line. `sequence` starts at 1 for each new `ap_out.txt`. The client sends a DeathLink for each new line, but not for:

- a line from another seed;
- a line already handled (`/resync` reads the file again);
- a line dated more than 10 s before it connected;
- a line within 20 s after it passed on a DeathLink (a second guard against echoes);
- more than one DeathLink every 5 s.

**A received DeathLink, `ap_death_in.txt`:** `<session> <sequence> <unix time> <source> <cause>`. One line, rewritten (not appended) for each DeathLink from another player. The sequence only grows. The mod acts on a line for the linked save's session whose sequence is above the last it handled. On loading, it skips a line older than one minute. The client deletes the file when it starts a session or disconnects.

## In the mod

`Scripts/deathlink.lua` does the above. It runs in the main tick, with the seed's save only (`sessionSave()`). Its battle hooks are in `game.lua`:

- **The party:** the `CPP_BtlUnit` actors whose `m_pAI` is `CPP_BtlUnitAIFriendlies`. An enemy's AI is its own class, such as `BP_BtlUnitAI_005Goblin_C`.
- **Their HP:** `m_pUnitParameter` (`CPP_BtlUnitParameter`) has `GetHitPoint`, `GetMaxHitPoint` and `IsDead`.
- **Setting HP:** the game has no function or reflected field that sets it. The adapter scans `CPP_BtlUnitParameter` with `RegisterCustomProperty` for the int offsets that hold every party member's HP. The scan needs two members with different HP. In testing there were three: 0x10C, 0x434 and 0x5AC; the last did not always hold the HP when the scan ran, so it goes with 0x10C. All are written together, and the write counts only if `GetHitPoint` then returns the new value. If not, the old values go back. The offsets are kept in `deathlink_map.txt` in the mod folder, and scanned again once per session before the first write, so a game update that moves them is found again.
- **The HP bar:** `CPP_VM_BtlUnitParam.HitPointVM` (a `CPP_VM_Point`), set with `SetCurrentPoint`.

A lowered HP did not hold: the next action, by anyone, brought the old HP back, so the damage code keeps another copy out of reach. An "HP loss" effect was tried and dropped for this reason. HP 0 works because the end-of-turn defeat check reads the written copy.

## Console

`ffrap_deathlink [status | test [name] | map hpOffset <offsets> | map clear]`:

- `status`: whether DeathLink is on, the HP offsets and, in a battle, the party's HP.
- `test`: a DeathLink now, as if another player had died (loses the current battle).
- `map`: set or clear the HP offsets by hand, for troubleshooting.

On the contributor's install, UE4SS could not hook the game console (UE4SS.log: `[.ProcessConsoleExec.] Failed to add hook`), so no `ffrap_` command reached the mod. Testing there used temporary key bindings, left out of the mod because `RegisterKeyBind` callbacks run Lua off the game thread.

## Tests

`tests/mod/test_deathlink.py` (`deathlink.lua` and the battle adapter), the DeathLink section of `tests/mod/test_main.py` (the wiring in `main.lua`), `tests/client/test_death_link.py`, and `TestDeathLink` in the world's generation tests.

# DeathLink

Idea 41. The `death_link` option (off by default). `/deathlink` in the client turns it on or off for a session. `death_link_mode` (round 182, from testers' feedback) picks what a received one does, and `death_link_hp_loss` sets the hp_loss mode's share of max HP (1 to 99, 30 by default).

| Mode | The enemy casts | What it costs |
|---|---|---|
| `death` (default) | Execution (503140) | the battle, at once |
| `doom` | Doom (500710) | each member falls after three of their own actions, unless the battle is won first; Nullify Doom blocks it |
| `hp_loss` | Knockdown (571040) at the seed's percent | that share of each member's max HP; a member with less is knocked out. It is the next enemy's own action (round 187) |

## What it does

- **Sending:** when the whole party falls in a battle, a DeathLink goes to every other player with DeathLink on. At most one is sent per battle. A member who starts a battle knocked out does not count, and neither does one member down. A Retry starts the battle again with the party up, and counts as a new battle.
- **Receiving in a battle:** an enemy casts the mode's skill on the party. When the party is all down after it, the game ends the battle with its own "The party has fallen" screen. Retry is greyed out there and does nothing when picked (rounds 181 and 183), so the player loads a save or returns to the title. With Retry, a DeathLink would cost only the battle's time (the user and a contributor, 2026-12-11). A battle lost this way sends nothing back.
  - `death`: the party falls at once.
  - `doom`: the battle stays the DeathLink's to its end. A wipe in it is the DeathLink's: nothing is sent, and Retry is greyed out from the cast. A battle won before the countdown ends costs nothing more.
  - `hp_loss`: a party that lives through the hit (about 20 s after the cast) gets the battle back. A later wipe is the player's own: it is sent, and Retry stays. Retry is greyed out only when the hit wiped the party.
- **Receiving anywhere else** (field, town, menu, scene, shop): the DeathLink is held. It applies a couple of seconds into the next battle. A second one in a battle that already has one is dropped (`hp_loss`: until the party has lived through the first).

Nothing on screen says that a DeathLink came in, in a battle or out of one (the user, round 223): the enemy's cast is the surprise. The mod's log and the Archipelago client still show it. "Pick any command to end the battle" stays, since it only comes once the party is down.

A lost battle ends on the game over screen, so a reserve member is no way out.

## The bridge (mod protocol 3)

The mod's `hello` line carries the protocol: `hello <version> 3`. The apworld's `MOD_PROTOCOL` stays 2, so an older mod still connects. With `death_link` on and an older mod, the client logs a warning, and DeathLink does nothing in game.

**Config, `ap_in.txt`:** `cfg deathlink 1|0`, `cfg deathlink_mode death|doom|hp` and `cfg deathlink_hp <percent>`. Written with the seed's other `cfg` lines when the seed has `death_link` on, and again when `/deathlink` turns it on or off. The mod uses the last line of each. A seed without DeathLink writes none, so the mod treats it as off. A seed from before round 182 has no mode in its slot data, and the client writes `death` and 30.

**A wipe, `ap_out.txt`:** `death <sequence> <unix time> <cause>`, after the mod's `seed` line. `sequence` starts at 1 for each new `ap_out.txt`. The client sends a DeathLink for each new line, but not for:

- a line from another seed;
- a line already handled (`/resync` reads the file again);
- a line dated more than 10 s before it connected;
- more than one DeathLink every 5 s.

The mod never reports a battle a received DeathLink lost, so the client needs no echo guard of its own. A held DeathLink can be applied minutes after the client wrote it.

**A received DeathLink, `ap_death_in.txt`:** `<session> <sequence> <unix time> <source> <cause>`. One line, rewritten (not appended) for each DeathLink from another player. The sequence only grows. The mod acts on a line for the linked save's session whose sequence is above the last it handled. On loading, it skips a line older than one minute. The client deletes the file when it starts a session or disconnects.

## In the mod

`Scripts/deathlink.lua` does the above. It runs in the main tick, with the seed's save only (`sessionSave()`). Its battle hooks are in `game.lua` ("Battle (DeathLink)"), from the probe of rounds 172 to 179 (IDEAS.md idea 41):

- **The party:** the `CPP_BtlUnit` actors whose `m_pAI` is `CPP_BtlUnitAIFriendlies`. An enemy's AI is its own class, such as `BP_BtlUnitAI_005Goblin_C`. `m_pUnitParameter` (`CPP_BtlUnitParameter`) has `GetHitPoint`, `GetMaxHitPoint` and `IsDead`. `G.BattleSides()` reads them once per tick.
- **Step 1, the strike:** the first living enemy's AI runs `ActivateSkill(<skill>, party, true, true)` with the living members as targets (`G.DeathLinkStrike`). The two `true`s put it at the head of the order. Execution (503140) is a certain death on every target that ignores resistance. Doom (500710) has a single target in its row (accuracy 100), but one cast with the whole party as targets dooms each member (round 182). Its effect (1071) ends after the member's third action and casts 501620, certain death. No item or spell cures it; gear such as the Safety Bit prevents it. Knockdown (571040) is group damage as a share of each target's max HP (`TargetMaxHPRatio`, 20 in its row, accuracy 100). Just before the cast the mod writes the seed's percent into its row's `magnification`, and 500 (Regurgitate's) into its `accuracy`. The battle reads the row at the cast: 30% and 90% hit as set (round 182). The battle does the damage itself, so it runs its own dead state updates.
- **Why the hp mode waits for an enemy's turn:** in rounds 182 and 183 Knockdown's damage showed, then came back a few seconds later, every member in the same tick, unless it knocked them out. The PR's memory writes saw the same. The battle keeps the party's HP in a copy of its own: writing the field HP after the hit (`SetPlayableUnitHitPoint`, round 183) did not stop it, the battle's end wrote its own HP over the field HP, and a Retry after the user's own loss started the battle at the written field HP. So that was dropped. The mod logs each member's hit (`Knockdown hit <name>: HP <before> -> <after>`) and its HP rising again (`<name>'s HP rose again after the hit`). Round 184 tried Missile and Knockdown with every `ActivateSkill` flag pair, and a counter: all the damage came back (the counter never fired). The battle keeps deaths and statuses, not damage, from a cast the mod makes. It does start from the field HP, so the HP loss may have to go on the field HP between battles. Round 186 tried the enemy's own turn: `ffrap_dlprobe swap <skill>` rewrites the skill id in the AI's own `SetSkill` and `SetTargetRandom` calls, so the battle runs it as that enemy's action, and that damage stayed.
- **The hp mode, since round 187:** the strike writes Knockdown's row and arms the swap (`G.SkillSwapArm`). On an enemy's turn its AI's `ExecuteInner` calls the native `CPP_BtlUnitAI.SetSkill(id)` and then `SetTargetRandom(id)`; pre-hooks on both change the id to Knockdown's once, for the first AI that is not a party member's. `deathlink.lua` asks `cast()` (`G.SkillSwapCaster`) each tick, and logs `<AI> uses Knockdown as its action` when one has. Until then the battle is still the player's: Retry is kept, and a wipe of their own is sent. That check runs before the wipe watch, so a hit that wipes the party is the DeathLink's. A battle that ends, or a Retry, before any enemy acts puts the DeathLink back for the next battle. The lease disarms the swap along with the row. Death and doom stay on `ActivateSkill`: the battle keeps deaths and statuses. Until round 229 a held DeathLink armed about 2 s into the battle (`START_TICKS`), so an enemy that acted before then went first (rounds 187 and 228). Arming casts nothing, so the hp mode now arms on the battle's first tick. If a member loses HP while Knockdown still waits, the log says so once: an enemy may have acted without the swap.
- **The banner (round 188):** the battle's skill banner (`WBP_Btl_SkillMsg`) shows "DeathLink: <name>" for the DeathLink's skill. Its Blueprint `SetMsgData` writes the banner's `Text` from the message it is given; a hook on a Blueprint function runs after the body, so the mod's hook (`G.SkillLabelHook`) rewrites the `Text` before it is drawn. It acts only when the text is the skill's name, read in the game's language from `ST_SkillName` (key `SkillName<id>`) through `KismetTextLibrary.TextFromStringTable`, and only once per strike. The strike arms it (`G.SkillLabelArm`) and the lease's end disarms it. The log shows `deathlink: banner: DeathLink: <name>`, or `deathlink: no DeathLink label: <why>`.
- **Step 2, Defend:** with the whole party down, the battle opens the next dead member's command menu and waits (rounds 174 to 177). Once the party has been down about 1.5 s, the mod decides Defend (skill 400010) for that member, by and on the menu's uid. A decided command goes to `CPP_BtlDelEventCmd.OnExecuteDecideCommand` as a `CPP_BtlCmdDecideDelegateVal`, and the battle's handler keeps the last one in `m_pCmdValue`. The battle then runs its defeat check (round 179).

Which value the mod sends depends on the last command of the battle:

| Last command | Shape | What the mod sends |
|---|---|---|
| Attack, Defend, Escape | one target, key `1:<skill>` | that value as Defend's own shape: command -1, parent `0:-1`, key `1:400010` (round 179) |
| A Skill or an Item on one target | one target, keys `1:1, 1:<skill>` or `1:7, 2:<item>` | that value as Defend under the Skills command: command 1, parent `1:1`, keys `1:1, 1:400010`, no item (round 180) |
| none yet in this battle, or anything else (a Skill on all enemies, no key) | | a new value of Defend's own shape (round 181) |

The game's own value is changed one field at a time: writing a Lua table over a whole array of structs crashed the game in UE4SS (round 178). Adding one element to an array from a Lua table works (round 180), so a new value made with `StaticConstructObject` (outer: the handler) gets Defend's decide data, its target and its key added, and the tag `Delegate.Battle.Cmd.Decide` that the game's values carry. The handler and its `m_pCmdValue` are new each battle, so a DeathLink held for the next battle always gets a new value.

If no value can be sent, the mod says "pick any command to end the battle": any command on the dead member's menu ends it the same way (round 176).

**Retry greyed out:** the game over menu is built from `DT_Btl_Gameover_Command` each time it opens (`WBP_Btl_Gameover_Dialog.InitCommand`). An entry is enabled when its row's `ItemId` is 0 or less, or when the player holds that item. While a DeathLink's battle lasts, the mod gives the Retry row (`Type` RestartBattle) the `ItemId` 99999, which no item has, so the game greys Retry out itself and the menu keeps its order (`G.RetryLock`). Greyed out, Retry could still be picked (round 182): the dialog's `PressCommand` never asks whether an entry is enabled. It switches on the row's `Type` (2 Retry, 4 Load, 5 Title) and calls `CPP_SystemActionSubsystem.ExecuteAction` with that entry's action. So the row also gets `Type` None (0), which has no branch, and picking it does nothing (round 183). The lock is a lease (`G.DeathLinkLease`), which also keeps Knockdown's row at the seed's percent: `deathlink.lua` renews it each tick from the strike to the battle's end (to the end of the hit, for an `hp_loss` the party lives through), and the main tick (`G.DeathLinkLeaseTick`) gives Retry's row its own `ItemId` (-1) and `Type` (2), and Knockdown's row its own values back on the first tick with no renewal. A title screen, another save or DeathLink switched off all stop the renewals, so no other loss loses Retry. A player's own wipe keeps Retry.

A Load does not apply the same DeathLink again: the mod keeps the last sequence it handled while the game runs. After a game restart it skips a line more than a minute old.

Setting HP was dropped. The PR scanned `CPP_BtlUnitParameter` for the HP's offsets and wrote 0 there; the game's own `SetPlayableUnitHitPoint(id, 0)` hangs a battle (round 172). On the field it puts the party down, but the next battle starts with it down and Retry starts it down again, so Load is the only way out. That is why a DeathLink off a battle waits for the next one.

## Console

`ffrap_deathlink [status | test [name] | mode <death|doom|hp> [percent]]`:

- `status`: whether DeathLink is on, its mode, whether one is held, and in a battle the party's HP.
- `test`: a DeathLink now, as if another player had died. In a battle it strikes at once; elsewhere it waits for the next one.
- `mode`: the strike to use, and for `hp` its percent, until the client writes the seed's own lines again (on connecting, or `/deathlink`).

The probe behind this, `ffrap_dlprobe` (rounds 172 to 186), was taken out in round 228. It is in the tag `1.2.0`. `CPP_UI_BtlCmdManager.DecideCommand` and `CPP_VM_BtlCmd.DecideActionKey` (from `ffrap_functions`, round 180) are the menu's own way in, if the field writes ever stop working.

On the contributor's install, UE4SS could not hook the game console (UE4SS.log: `[.ProcessConsoleExec.] Failed to add hook`), so no `ffrap_` command reached the mod. Testing there used temporary key bindings, left out of the mod because `RegisterKeyBind` callbacks run Lua off the game thread.

## Tests

`tests/mod/test_deathlink.py` (`deathlink.lua` with each mode and the hp mode's hit log, and the party, the strike, Knockdown's row, the lease and Defend in `game.lua`), the DeathLink section of `tests/mod/test_main.py` (the wiring in `main.lua`), `tests/client/test_death_link.py` (the `cfg` lines), and `TestDeathLink` and `TestDeathLinkHpLoss` in the world's generation tests.

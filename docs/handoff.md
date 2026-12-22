# Handoff: where things stand (2026-12-03)

A note for the next agent picking up this work. Read `CLAUDE.md` first: it has the working rules, the release process and the lessons that each cost a round. This note covers what the last session did, what is open, and what to do next.

## State

- Branch `main`, clean after the round 141 commit, nothing pushed (the user pushes).
- Versions: world `0.33.3`, mod `0.64.3`, one past the v0.33.2 hotfix (branch `release/0.33`, 03385b2, mod build `d45066a1`, released 2026-12-06, tag `0.33.2`). Leave them until the next release; the next public one is world 0.34.0, mod 0.65.0.
- Current builds: mod `8e8efb59`, apworld `e9f9e585` (round 149, after the version move). The last release is v0.33.1 (mod `01b5f417`, apworld `269df588`, tag `0.33.1` on 434e906). Get them with:

```powershell
python -c "import sys; sys.path.insert(0,'tools'); import package_release as p; print(p.mod_build(p.MOD))"
```

```powershell
python tools/build_apworld.py
```

- Tests: `python tests/run_all.py` (all pass at the part ten commit). One fast-tick test in `tests/mod/test_main.py` (`assert shows() == [True]`, near the "fast tick reads a flip of Custom" section) failed once and passed on every rerun. Watch it; it may be timing-dependent.

## What the last session built

| Commits | What |
|---|---|
| `b7ac280` (round 136) | Espers (`include_espers`) and merchant ships (`include_merchant_ships`). |
| `a5fd92b` (round 137 part one) | Location names without continents (world map shinies and radar treasures read "World Map Shiny - <continent> - <place>"); no "(Vision)" suffix; Behemoth is a boss location again (flag 1260, his walkway); Lasswell's duel out; battle sprites for every boss; Byblos's sprite shifted towards the camera; sprite range 8,000; Adrastea's zone walk target cleared (`m_MoveTargetPoint`); reward pop-up font falls back to SystemText; welcome window lists the newer options; "Learned from the story" only in the log; logic: Ifrit and Shiva need the Airship, Ever Blooming needs Byblos, the islet ESE of Dragon's Maw needs both its bosses. |
| `37f7371` (round 137 part two) | Arena battles' first-time rewards as locations (`arena:<ID>`, with `arena_ranks`); Chamber of Arms awakened weapons in the pool (win rows give the stand-in); Alpherg and Sadalsuud added; Sanctissimus steles marked read on arrival (flags 617 to 620). |
| `15e2a19` to `72f7c46` (round 138, parts one to seven) | Shopsanity: `include_shops`, 534 slots. See below. |
| `a937860` (round 138 part eight) | Sell tab fix (`IsBuy` check and restoring recycled rows) and opt-in first-frame UI hook probe (`ffrap_shop instant on`). |
| `2dc9ce5` (round 138 part nine) | Shop `instant` hooks turned on by default; `ClearBuyItemSelect` `list` hook removes bought slots before list rebuild and re-whites `DA_ShopCorrectPriceTextData` after every purchase; opt-in `ffrap_popup instant on` probe for `WBP_DialogBox_C` AP item pop-ups. |
| Round 138 part ten (mod `8358013f`) | Pop-up `instant` fix for reused dialogs (`G.ChestPopupRetag`: `SetDialogTag` keeps a pop-up `OnUpdateMessage` already wrote); other players' names in shop rows and dialogs ("Rat's Clump of Hair"). |
| v0.33.1 tester build (mod `01b5f417`, apworld `269df588`) | Pop-up `instant` on by default; `priority_story_bosses` in the Locations option group; the template requires world 0.33.1; release notes in `docs/releases/v0.33.1.md`. |
| Round 150 (mod `5080c185`) | Idea 61's cause: on a slow load the pawn comes seconds after a new game's arrival. The start looks again each tick up to the 10 s hold (f50493c, also on `release/0.33` as 03385b2); the quest tracker takes only a number as a category, for UE4SS v4 (81a5e2b). |
| Round 149 (mod `984879e6`) | Idea 61, the UE4SS v4 crash: the pawn is checked with `Alive` before use (`G.InputState`, `G.Snapshot`), `PlayerController()` skips default objects and prefers the one with a pawn, and the new start logs the controller (`G.PlayerControllerName`). Fix commit e205874, for a v0.33.1 hotfix on `release/0.33`. |
| Round 148 (mod `48dd59cc`) | With the espers as items, the summon window (`UI.Dialog.Box.Event.Summon_*`) is made see-through in the SetDialogTag hook and closed on the next fast tick (`G.SUMMON_POPUP`, `ffrap_summonpopup`); the Seed tab lists the summons held (`G.HeldSummons`). |
| Round 147 (mod `27b74411`, apworld `e9f9e585`) | Arena units take the lower of two HP curves (`G.ARENA_CURVE`, the story bosses' fit with no level cap); Colosseum shop slots past `arena_ranks` hold only filler. |
| Round 146 (mod `e76bd4e0`) | "Conscience Renewed" held back on a seed's save (`G.CharaTrophyHold` sets `DA_TrophyCharaQuestComplete`'s values out of reach; the counters logged); the tracker gives back an entry only for a side quest. Idea 60. |
| Round 145 (mod `4a08a314`) | No main quest tracker on an open world seed's save: entries whose quest is a main quest are collapsed (`G.QuestTrackerHide`, a hook on `WBP_PreferredQuest`'s `SetQuestIdList`). |
| Round 144 (mod `e7f00185`) | Ship offers also swap the game's own line in the talk window (`state.shipSpans` keyed by `G.SHIP_TEXT.own`); long names on the pop-up broken into rows (`G.PopupWrap`). The quest tracker is idea 59. |
| Round 143 (mod `44b36db2`, apworld `9d557b7d`) | No Siren at the start with the bosses on (her fight gives her, `G.SummonsTick`); with `include_espers` on, every esper but Bahamut is an item (`esper` kind, AP id 950,000,000 + ability, `G.GrantEsper`), the rows that gave them add no summon (`G.EsperRowsPatch`, `cfg esperitems`), and Carbuncle's quest is a location (`summon:91`). |
| Round 142 part two (mod `f3581f94`) | An Arena clear on the battle stage (map 5198) stays: round 141's Colosseum-only rule undid every real clear. |
| Round 142 (mod `f5099ab8`) | Behemoth's fight row adds the story's guest, Alluvion (1014), whose hits break him, and his win row takes it out; ship offers with the item in its colour (the talk window's line hidden, our row after it); the Colosseum's battle detail shows each battle's Archipelago item as its first-time reward (`G.ArenaRewardColors`); `dist/unbuyable_shop_locations_4fb5be51.txt` for the old seed. |
| Round 141 (mod `38cdba47`, apworld `5f42cd3b`) | Behemoth keeps his battle script (the Sworn Six's support hits); Arena clears count only in the Colosseum (a stray one is set back); shop slots only for shops an NPC opens at the open start (`shop_npcs.tsv`, 434 slots). |
| Round 140 (mod `7be83273`) | Dungeon fast travel's condition moved last (`DA_WldMapParameter` is first-match), so a place not visited still refuses from a dungeon; the airship's maps marked unvisited until its item. |
| Round 139 (mod `984260ca`, apworld `4fb5be51`) | Behemoth matched on the walkway's own `m_EventList2` (kind `list`); quest and shop colour rows dropped by their line's liveness (`G.DropGoneRows`, the 500 ms ticks); the airship shadow list's null entries taken out (`locks` growth); merchant ship offers name the AP item; no "Bought" feed lines. |

## Shopsanity: how it works now

- **Locations:** `shop:<shop>:<item>`, every slot of a shop an NPC opens at story 8000 (`data/game/shop_npcs.tsv`, `open_shops`), named by its town (`tools/gen_apworld_data.py`: `SHOP_MAPS`, `ITEM_SHOP_MAPS`, `COLOSSEUM_SHOPS`). The Colosseum's slots need Arena rank 1 (and later ranks per proof).
- **Stand-ins:** each slot sells a consumable its shop does not sell (`FFRArchipelago/Scripts/shops.lua`, generated), at a price ratio that keeps the slot's own price (`tests/tools/test_shop_standins.py` checks every price with float32). This avoids "Equip now?" and stat comparisons.
- **Detecting a purchase:** the save's `shop` list (`SaveData_ShopItem`: ShopID, ItemId, MaxOrderNum, CurrentBuyNum) records items with a limit. A slot's stand-in has limit 1; bought 1 with limit 1 is a new purchase. The mod sends the check, takes the stand-in back (`G.TakeItem`, `AddInventory` with -1), and empties the slot's table entry (ItemId -1, `G.ShopRemoveSlot`) so the next list build leaves it out. Once the shop closes, the record's limit goes to 2 (`HANDLED`) and the slot sells its own item again (`G.ShopListPatch`).
- **UI (fast tick, 0.1 s + instant hooks):** names replaced with coloured rows (`G.ShopNameColors` through `G.ColourBlock`, at most 3 new rows a pass); Held column "-"; the hover box made see-through or suppressed via `bAllowDisplayTooltip`; price colours (`DA_ShopCorrectPriceTextData`, Discount and Premium) set white as each shop opens and on each purchase (`ClearBuyItemSelect` `list` hook). Shop `instant` hooks are on by default.
- `ffrap_shop on|off|trace|instant [on|off]` toggles names, tracing, or the first-frame shop hooks; `ffrap_popup instant [on|off]` toggles the first-frame AP item pop-up hooks (on by default since v0.33.1) (`CPP_BFL_Dialog:OpenDialog`, `WBP_DialogBox_C:SetDialogTag`, `OnUpdateMessage`).

## Open in-game checks

`docs/playtesting.md` holds them. Round 139 passed shops and pop-ups with other players; round 140 passed the builds, no Bought lines and the quest screen stutter; round 141 passed airship fast travel, airship landings, the Dragon's Maw islet rule and the stutter. Round 142 passed ship offers naming the item. Round 143 passed Carbuncle's quest as a location, shop names, the steles, no story line in the feed and the late boss rules. Round 144 passed Behemoth's fight; round 145 passed the hidden quest tracker. Round 146 passed long names, ship offers, the esper items, the Colosseum's first-time rewards, Arena clears and battles, battle sprites and Adrastea. Open: Arena HP and Colosseum shops past `arena_ranks` (round 147), no "Conscience Renewed" and the tracker log (round 146, never installed), the reward font, Chamber of Arms. Not looked at: on a reload, chests logged "save says open, chest says closed; not sent" (3190 in round 140, 3280 in round 141).

## Next steps, in order

1. **Versions are bumped** (world 0.33.2, mod 0.64.2); leave them until the next release.
2. **Tester results:** round 139's checks; the desktop stutter if `perf:` lines come in. The round 117 walked-in rule (two passes, one a second, with the field up) marked the Weapons Factory unseen after a 3.6 s visit; the user asked what it means (round 140) and has not asked to change it. If the long-name rows bother anyone, the ScaleBox could get a minimum scale with the name cut short.
3. **Only if hooks cannot do it:** a small UE4SS C++ mod for the UI-heavy parts (it can pass `FSlateColor`, which crashes from Lua, e.g. `WBP_Money_C:SetTextColor`). Keep game logic in Lua. The user and the last session agreed **not** to mod the game's pak files: per-seed data must stay runtime patches, and pak modding means a UE 5.6 editor toolchain, more for players to manage, and breakage on game updates.
4. **Stage C.3 & scratchpad items (`docs/scratchpad.md`):** hints bought with gil (`docs/roadmap.md`, idea 25); YAML option cleanup (story boss priority now sits beside the other boss priority option; still to do: add `"random"` as the default for continent and starting party roster options); jump rope minigame locations behind an opt-in YAML setting (off by default).
5. **Decisions waiting on the user:** `final_boss_fragments`' default (still 14; the maximum is now 68, `len(BOSSES)`); Sephiroth's rule.
6. **Smaller leftovers:** Bahamut (nothing runs his first step: probe), Stage B.3 hosts.

## Gotchas from this session

- **Write edit scripts with the Write tool**, then run them. Bash heredocs collapse `\t` and `\n` (this bit several times again).
- **`main.lua` and `game.lua` are at Lua's 200-local limit.** New state goes on `state`, `G` or a table (`state.SOLD_GREY`, `G.SYSTEM_FONT`).
- **`seedCfg.radar` is a boolean;** the newer options (`arena`, `arms`, `espers`, `ships`, `shops`) are numbers.
- **The game's names have curly apostrophes** ("Knight’s Jacket"); generated names in `data.py` are ASCII. Match on-screen text against `data/game/items.tsv`'s names, not `data.py`'s.
- **Tables or assets the game reloads** lose patches (the price colour asset). Patch at the moment of use, or each time.
- `tools/gen_from_dump.py` rewrites every `data/game/*.tsv`; only `items.tsv` really changed last time (others only line endings: `git checkout` them).
- **UE4SS hooks on Blueprint functions run after the function's body** (native ones before). `SetDialogTag` re-showing `Overlay_Custom` after our write is what broke the pop-up probe.
- **Shop tests:** `tests/mod/test_game.py` (table patches, records, rows, tooltip, price colours) and `tests/mod/test_main.py` (purchase flow, shop open and close, fast tick); fakes for the shop functions sit near `G.SANCTISSIMUS` in `test_main.py`.

"""main.lua against a stub game module and stubbed UE4SS functions (Lua 5.4 via lupa): the item
queue, checks, sessions, save binding, the per-save count, the skip command, the title entry, the
Archipelago new game, the item feed and the chest pop-up. Each numbered section is one feature."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths  # noqa: E402

import os
import time
import shutil
import sys
import re
import tempfile

from lupa import lua54

SRC = str(paths.MOD)                  # the repo's mod folder
# A scratch copy, so the repo is never written. It sits in a Mods folder of its own, as installed,
# so the tests can put other mods next to it.
MODS = tempfile.mkdtemp(prefix="ffrap_main_")
WORK = os.path.join(MODS, "FFRArchipelago")
if os.path.exists(WORK):
    shutil.rmtree(WORK)
shutil.copytree(SRC, WORK, ignore=shutil.ignore_patterns("ap_*.txt", "*.tsv", "ffrap_dump.txt"))
SCRIPTS = os.path.join(WORK, "Scripts").replace("\\", "/")
# Round 224: the mod also writes beside the game's saves, so the tests give it a save folder of their own.
APPDATA, STEAM_ID = os.path.join(MODS, "AppData").replace("\\", "/"), "76561190000000000"
CLOUD_RECORDS = os.path.join(APPDATA, "FFRS", "Steam", STEAM_ID, "GameSaveDataFFRAP.sav")
os.makedirs(os.path.dirname(CLOUD_RECORDS))
VERSION = re.search(r'local VERSION = "([^"]+)"', open(os.path.join(SRC, "Scripts", "main.lua"), encoding="utf-8").read()).group(1)


def path(name):
    return os.path.join(WORK, name)


def read(name):
    p = path(name)
    return open(p, encoding="utf-8").read() if os.path.exists(p) else ""


def runtime():
    L = lua54.LuaRuntime(unpack_returned_tuples=True)
    L.execute(f'package.path = "{SCRIPTS}/?.lua;" .. package.path')
    L.execute(f'os.getenv = function(name) return ({{ LOCALAPPDATA = "{APPDATA}", STEAMID = "{STEAM_ID}" }})[name] end')
    return L


# 1. compile
L = runtime()
for name in ("game", "bridge", "main"):
    src = open(os.path.join(SCRIPTS, name + ".lua"), encoding="utf-8").read()
    ok, err = L.eval("function(s, n) local f, e = load(s, n) return f ~= nil, e end")(src, name)
    assert ok, f"{name}: {err}"
print("compile: ok")

# 2. the real game.BlankChests against a fake composite table, a parent table and live chests
L = runtime()
L.execute(r'''
local function row(map, id, item, n, money, trap)
  return { mapId = map, ID = id, ItemId = item, ItemNum = n, Money = money, IsTrap = trap or false }
end
local function dtable(name, rows, parents)
  local t = { rows = rows, name = name, ParentTables = parents or {} }
  function t:IsValid() return true end
  function t:GetFullName() return self.name end
  function t:ForEachRow(fn) for k, r in pairs(self.rows) do fn(k, r) end end
  return t
end
parent = dtable("parent", { a = row(3020, 1, 10100, 1, -1), b = row(3020, 2, -1, 1, 300), t = row(3020, 3, 5, 1, -1, true) })
root = dtable("root", { a = row(3020, 1, 10100, 1, -1), b = row(3020, 2, -1, 1, 300), t = row(3020, 3, 5, 1, -1, true) }, { parent })
local function actor(r)
  local a = { m_Id = r.ID, m_IsOpen = false, m_UniqueId = 100 + r.ID, TypeData = { ID = 100 + r.ID }, m_TreasureBoxData = r }
  function a:IsValid() return true end
  function a:HasAnyInternalFlags() return false end
  function a:HasAnyFlags() return false end
  return a
end
live = {}
function StaticFindObject(p) if p:find("TreasureBox") then return root end return nil end
function FindAllOf(c) if c == "CPP_MapGimmick_TreasureBox" then return live end return nil end
function FindFirstOf() return nil end
G = (require("game"))
''')
lua = L.eval
assert lua("G.BlankChests(true)") == 4                       # 2 rows x 2 tables; the trap row is skipped
# Round 81: blank is nothing (ItemId -1, ItemNum 0, Money 0), which still opens with its pop-up
assert (lua("root.rows.a.ItemId"), lua("root.rows.a.ItemNum"), lua("root.rows.a.Money")) == (-1, 0, 0)
assert lua("parent.rows.b.Money") == 0 and lua("root.rows.t.ItemId") == 5
# a chest spawns while blanking is on: it copies the already-blank row
L.execute("live[1] = (function() local r = {} for k, v in pairs(root.rows.a) do r[k] = v end return r end)()")
L.execute('''local r = live[1]; local a = { m_Id = r.ID, m_IsOpen = false, m_UniqueId = 101, TypeData = { ID = 101 }, m_TreasureBoxData = r }
function a:IsValid() return true end function a:HasAnyInternalFlags() return false end function a:HasAnyFlags() return false end
live[1] = a''')
assert lua("live[1].m_TreasureBoxData.ItemId") == -1
assert lua("G.BlankChests(false)") == 5                      # 4 table rows + the live chest
assert lua("live[1].m_TreasureBoxData.ItemId") == 10100, "0.2.0 bug: live chest stayed blank"
assert lua("root.rows.b.Money") == 300 and lua("parent.rows.a.ItemId") == 10100
assert lua("G.BlankChests(false)") == 0                      # idempotent
print("blanking: ok")

# 3. main with a stub game (0.3.1)
STUB = r'''
local G = { log = {}, ready = true, story = 1020, map = 2002, saveMap = 3020, saveOpen = {} }
function G.Alive(o) return o ~= nil end
function G.Int(v) return v end
function G.InGame() return G.ready end
function G.ShownInstance(c) return G.shown and G.shown[c] or nil end
function G.EquipMenuUnit() return G.equipMenu end
function G.RefreshAbilities(unit) G.refreshed = G.refreshed or {}; G.refreshed[#G.refreshed + 1] = unit end
function G.CurrentMap() return G.map end
function G.MapId() return G.saveMap end
function G.StoryCounter() return G.story end
function G.PartyIds() return {1001} end
function G.Toast() return false end
G.POPUP_COLORS = { on = false, instant = false, hooked = {}, allHooked = false, inHook = false }
function G.PopupDialogReady(w) return w and w.ready == true end
function G.ChestPopupRetag(w)
  if w and w.ours then return true, "kept our pop-up, item line hidden again" end
  return false
end
function G.PopupHooks(h)
  G.popupHookTries = (G.popupHookTries or 0) + 1
  G.popupHookHandlers = h
  G.POPUP_COLORS.allHooked = G.popupAllHooked == true
  return G.popupHookAdded or {}
end
G.QUEST_COLORS = { on = false }
function G.PlayerControllerName() return "BP_PlayerController_C /Game/Map.BP_PlayerController_C_0 (1 found)" end
G.SUMMON_POPUP = { on = true }
function G.PeekTag(w, tag) return tag == "locked" end
function G.PeekMessage(w) return w and w.lockedMessage == true end
function G.PeekWrite(w, name, span) G.peeks[#G.peeks + 1] = name .. " / " .. span.text return true, "text set" end
G.ARMS_POPUP = {}
function G.ArmsPopupTag(w, tag)
  if not (w and w.awake) then
    if G.ARMS_POPUP.dialog == w then G.ARMS_POPUP.dialog = nil end
    return false
  end
  G.ARMS_POPUP = { dialog = w, text = nil, span = nil, key = nil, wroteAt = nil }
  return true
end
function G.ArmsPopupFor(w) return G.ARMS_POPUP.dialog ~= nil and G.ARMS_POPUP.dialog == w end
function G.ArmsPopupKey(w) return w and w.armsKey or nil end
function G.SummonPopupHide(w, tag)
  if not (w and w.summon) then return nil end
  G.SUMMON_POPUP.pending = w.summon
  return w.summon
end
function G.SummonPopupClose(say)
  local esper = G.SUMMON_POPUP.pending
  G.SUMMON_POPUP.pending = nil
  say("summon pop-up: CloseDialog(true) for " .. esper)
  return "summon pop-up for " .. esper .. " closed (a dialog still open: false)"
end
G.QUEST_TRACKER = { was = {}, on = false, hooked = false }
G.SKILL_PANEL = { on = false, hooked = false }
function G.SkillPanelHook() G.SKILL_PANEL.hooked = true return true end
G.CHARA_TROPHY = { values = {} }
function G.CharaTrophyHold(on, load)
  G.trophyCalls = (G.trophyCalls or 0) + 1
  if not G.trophyAsset then return nil end
  if on then G.CHARA_TROPHY.values = { 50 } else G.CHARA_TROPHY.values = {} end
  return G.trophyWritten or 0, "2=10 6=50"
end
function G.QuestTrackerHide()
  G.trackerOn = G.QUEST_TRACKER.on
  return G.trackerEntries or 0, G.trackerHidden or 0, 0
end
function G.QuestTrackerHook()
  if G.QUEST_TRACKER.hooked then return nil end
  G.QUEST_TRACKER.hooked = true
  return "registered"
end
G.GIFTS = { { key = "gift:1400", flag = 1400, row = "FEV_Town_01Gra_05_981_01", map = 2016, x = 25910, y = -4960 },
            { key = "gift:1405", flag = 1405, row = "FEV_Town_08Gro_01_1540_01", map = 2150, x = 4635, y = -4670, radar = true },
            { key = "gift:1401", flag = 1401, row = "FEV_Town_09Pha_01_1232_01", map = 2170, x = 1100, y = 20810 },
            { key = "gift:1413", flag = 1413, row = "FEV_Town_09Pha_01_9012_02", map = 2170, x = 1165, y = 525 },
            { key = "ship:946", flag = 946, row = "GimEv_MerchantShip_Buy_02", map = 1000, ship = "BP_MapGimmick_MerchantShip_C_3",
              price = 40000, offer = "GimEv_MerchantShip_005" } }
function G.ShipOfferLine(label, price) return label .. " for " .. price end
G.SHIP_TEXT = { own = {} }
G.TALK_COLORS, G.ARENA_COLORS = { rows = {} }, { rows = {} }
function G.TalkLineColors(spans) G.talkSpans = spans; return {} end
function G.ArenaRewardColors(spans) G.arenaSpans = spans; return {} end
function G.ShipOfferText(lines)
  G.shipLines = lines
  local n = 0
  for _ in pairs(lines) do n = n + 1 end
  return n
end
function G.GiftsPatch(radar, ships)
  G.giftPatches, G.giftRadar, G.giftShips = (G.giftPatches or 0) + 1, radar, ships
  return 9
end
function G.QuestColorHook() if G.QUEST_COLORS.hooked then return nil end G.QUEST_COLORS.hooked = true return "registered" end
function G.QuestRewardColors(spans, say)
  G.questSpans = spans
  local out = {}
  for label in pairs(spans) do if not G.questDone then out[#out + 1] = "coloured: " .. label end end
  G.questDone = #out > 0 or G.questDone
  return out, G.questShown or 1
end
function G.BeginRun() end
function G.EndRun() end
function G.GetFlag(i) return false end
function G.MoveBossFlags() return nil end
-- the Archipelago page is on by default; its own section below replaces this
G.APMENU = { Ensure = function() end, Page = function() return nil, "not open" end, Unstick = function() end,
             Unlist = function() return false end }
function G.IsChestOpenInSave(m, uid) return G.saveOpen[m .. ":" .. uid] == true end
function G.SaveOpenRows(m)
  return setmetatable({}, { __index = function(_, uid) if G.saveOpen[m .. ":" .. uid] == true then return true end end })
end
function G.ChestSaveKeys(m, c) return "save keys of " .. tostring(c.uniqueId) end
function G.GameUniqueId(actor)
  if actor and actor.broken then return nil, "no such function" end
  return actor and actor.gameUid
end
G.chests = {
  { uid = 1, open = false, rowMap = 3020, rowId = 1, uniqueId = 7, typeId = 7, itemId = 209, itemNum = 3, money = -1 },
  { uid = 3, open = false, rowMap = 3020, rowId = 3, uniqueId = 63, typeId = 63, itemId = 7, itemNum = 4, money = -1 },
  { uid = -1, open = true, rowMap = -1, rowId = -1, uniqueId = 54, typeId = 54, itemId = -1, itemNum = 1, money = -1 },
  { uid = -1, open = true, rowMap = -1, rowId = -1, uniqueId = 42, typeId = 42, itemId = 5, itemNum = 1, money = -1 },
}
function G.LiveChests() return G.chests end
G.shinies = {
  { uid = 30, open = false, itemId = 16, itemNum = 3, money = -1, class = "BP_MapGimmick_FieldItem_C", visible = "" },
  { uid = 113, open = true, itemId = -1, itemNum = 1, money = -1, class = "BP_MapGimmick_FieldItem_C", visible = "{progress:30}>=20" },
}
function G.LiveFieldItems() return G.shinies end
function G.GrantItem() return "ok", "" end
function G.ApplyRates(e, g, m) G.rates = { e, g, m } return 0 end
function G.ApplyEncounterTables(on, rate) G.encounterTables = { on, rate } return 0, 1 end
function G.ApplyPlayerEncounter(on) G.playerEncounters = on return 0 end
function G.ReadOptionValues() return G.menuValues end
function G.EnsureOptionRows(current)
  G.menuChecks = (G.menuChecks or 0) + 1; G.menuSeed = current
  if G.menuRowsIn then return 0 end
  G.menuRowsIn = true; G.menuAdds = (G.menuAdds or 0) + 1; return 6, "rows"
end
function G.AddOptionRows(say, current) return true, "rows", 6 end
function G.SetOptionValues(values) G.sliderWrites = values; return 5 end
function G.SaveCards(lineFor) G.cardPasses = (G.cardPasses or 0) + 1; return {}, {} end
G.welcomes, G.welcomeBusy, G.welcomeOpen = {}, 0, false
function G.OpenWelcome(text, say)
  if G.welcomeBusy > 0 then G.welcomeBusy = G.welcomeBusy - 1; return false, "another dialog is open" end
  G.welcomes[#G.welcomes + 1] = text; G.welcomeOpen = true; return true
end
function G.WelcomeRestore() if G.welcomeOpen then return false end return true end
G.SHIPYARD_MAP = 3060
function G.WakeShipyardElevators() G.shipyardCalls = (G.shipyardCalls or 0) + 1; return 0 end
G.LIFT_RESETS = { [3200] = { [13] = 0 } }
G.RAFT_MAPS = { [3080] = true }
G.liftResets = {}
function G.ResetRides(here)
    G.liftResets[#G.liftResets + 1] = here
    if here ~= 3200 and G.liftPending then G.liftPending = false; return { "3200:13 1 -> 0" } end
    return {}
end
function G.RideState(m) if m == 3200 then return G.liftStops end end
G.TOWER_TOP = { map = 3280, x = 15890, y = -55300, reach = 500 }
function G.SealTowerTop(sealed) G.sealed = sealed; return 0 end
function G.UnlockVision() return "ok", "" end
function G.HasVision(id) return (G.owned or {})[id] == true end
function G.AddUnit() return "ok", G.unitDetail or "in the active party" end
function G.VisionShopGuard() return nil end
G.CRYSTALS = { { event = 10, map = 10200, flag = 1000 } }
function G.CrystalsPatch() G.crystalPatches = (G.crystalPatches or 0) + 1; return 3 end
G.BOSSES = { { group = 9079, flag = 146 }, { group = 9083, flag = 215 }, { group = 9704, flag = 116, option = "arena", need = 1 },
  { group = 9922, flag = 907, option = "arms", need = 1 }, { group = 9913, progress = 17, value = 30, option = "espers", need = 1 } }
function G.BossesPatch() G.bossPatches = (G.bossPatches or 0) + 1; return 2 end
G.QUESTS = { { key = "quest:13", counter = 28, value = 40, map = 2030, before = 30, rows = { "SubEv_C01_Zairu_04" },
               key2 = "quest2:13", item2 = -1 },
             { key = "quest:6", counter = 7, value = 60, map = 3160, before = 50, rows = { "ChrEv_0070_006_01" } },
             { key = "quest:34", counter = 44, value = 20, rows = { "SubEv_C05_MogChase_06_NPC01_01" } } }
G.CHLOE_QUEST = "quest:100"
function G.SetUmbra(on) G.umbra = on end
function G.QuestsPatch(second, chloe)
  G.questPatches = (G.questPatches or 0) + 1; G.questSecond, G.questChloe = second, chloe; return 2 end
G.MECHABO = { counter = 16, start = 10, delivered = 219, lid = 1004, tackle = 404110, requests = { 17, 26 }, hunt = 1001 }
function G.BoardQuest(id) return G.board or "not on the board" end
function G.OrderRequestQuests(ids) local out = G.toOrder or {}; G.toOrder = nil; return out end
function G.RequestStates(ids) local out = {} for _, id in ipairs(ids) do out[id] = G.requestStates and G.requestStates[id] or "not in the log" end return out end
function G.UnitHasSkill(id, skill) return G.skills and G.skills[skill] end
function G.QuestPrizes(labels) G.prizes = labels; local n = 0; for _ in pairs(labels) do n = n + 1 end; return n end
function G.MechaboPatch() G.mechaboPatches = (G.mechaboPatches or 0) + 1; return 2 end
-- the save's visited maps, and the dungeon fast travel rule as last set
G.visited, G.AIRSHIP_MAPS = {}, { 20001, 20002 }
G.KOLOBOS_BRIDGE = { map = 3040, fell = 111, fixed = 112 }
function G.MarkVisited(maps)
  local marked = {}
  for _, m in ipairs(maps) do
    if not G.visited[m] then G.visited[m] = true; marked[#marked + 1] = m end
  end
  return marked
end
function G.DungeonFastTravel(on)
  if G.fastTravel == on then return nil end
  G.fastTravel = on
  return on and "allowed from dungeons" or "refused from dungeons again (the game's rule)"
end
G.palaceSyncs = 0
function G.PalaceSync()
  G.palaceSyncs = G.palaceSyncs + 1
  if G.palaceSyncs == 1 then return "palace: 5 shards held, 1 steps paid, progress 43 at 11" end
  return nil
end
function G.SyncStoryBossTrigger(say)
  G.storyBossSyncs = (G.storyBossSyncs or 0) + 1
  if G.map == 3000 then G.BOSS_SPRITE.synced = 3000; return true, "group 9004: 2 triggers" end
  G.BOSS_SPRITE.synced = nil
  return nil, "no story boss on map " .. tostring(G.map)
end
G.STORY_BOSS_FOUGHT_FLAG = 1441
G.fought = false
function G.ClearStoryBossFought() if not G.fought then return false end G.fought = false; return true end
-- Round 157: the sprites and Lazarov's spot run on the fast tick once the sync has written a map
G.BOSS_SPRITE = { synced = nil }
G.spriteFast, G.spriteLine = 0, nil
function G.BossSpritesFast() G.spriteFast = G.spriteFast + 1; return G.spriteLine end
function G.BlankFieldItem(s) G.blanked = (G.blanked or 0) + 1; return true end
function G.HideCompensationSpot(s) return s.visible == "{IsCompensationItem}" end
function G.SyncSlotLevel() G.slotSyncs = (G.slotSyncs or 0) + 1; return false end
function G.SetUnitLevel(id, level) G.leveled = { id = id, level = level }; return true, "level " .. level end
function G.PartyLevel() return G.partyLv or 7, "1001:7" end
function G.StoryCounter() return G.story end
function G.SetFlag() return "ok", "" end
-- Round 77: the save stamp, one per save object (a save's flags go where the save goes)
G.STAMP_MAX, G.stamps, G.stampWrites = 4095, {}, 0
function G.SeedTag(key) local h = 0; for i = 1, #key do h = (h * 31 + key:byte(i)) % 2047 end; return h + 1 end
function G.ReadSaveStamp() local s = G.stamps[G.saveObj] or { 0, 0 }; return s[1], s[2] end
function G.WriteSaveStamp(count, tag)
  local s = G.stamps[G.saveObj]
  if s and s[1] == count and s[2] == tag then return 0 end
  G.stamps[G.saveObj] = { count, tag }; G.stampWrites = G.stampWrites + 1; return 1
end
G.blankCalls = {}
function G.BlankChests(on) G.blankCalls[#G.blankCalls + 1] = on return 0 end
G.saveObj, G.saveTicks, G.slotOf = 'SD_1', '0', {}
function G.SaveObjectName() if G.ready then return G.saveObj end return nil end
function G.SavedTicks() return G.saveTicks end
function G.SlotForTicks(t) return G.slotOf[t] end
function G.DumpChests() end
function G.DumpFieldItems() end
function G.ExportChests() return true, "238 rows" end
G.SKIP_FROM_MIN, G.SKIP_FROM_MAX, G.skipRuns, G.reloads = 1005, 1005, 0, {}
G.SKIP_ARRIVAL = { map = 3001 }
G.OPEN_STARTS = { dock = { name = "dock", story = 8000, map = 3280, x = -2704.8, y = -171166.7, z = 3002.2 },
                  air = { name = "air", story = 8000, map = 1000, x = -5935.0, y = -8305.0, z = 2075.0 } }
G.OPEN_START = G.OPEN_STARTS.dock
function G.MarkChatsPlayed(sd) G.chatsMarked = (G.chatsMarked or 0) + 1; return G.chatsOk ~= false, "marked" end
function G.SaveData() return {} end
G.ARENA, G.arenaWins = { map = 2016, stage = 5198 }, {}
G.SANCTISSIMUS = { map = 3250 }
G.SHOP_SLOTS, G.SHOP_BY_STANDIN, G.shopRecords, G.shopMax, G.taken, G.shopPatches = {}, {}, {}, {}, {}, 0
G.SHOP_COLORS = { on = true, instant = false, hooked = {}, allHooked = false, rows = {} }
G.SHOP = { HANDLED = 2 }
function G.ShopKey(shop, item) return "shop:" .. shop .. ":" .. item end
function G.ShopDialogNames(names) G.dialogNames = names; return 0 end
function G.ShopDetailEntry(w, names) return 0 end
function G.ShopRecords() return G.shopRecords end
function G.SetShopRecordMax(index, max) G.shopMax[index] = max; G.shopRecords[index].max = max end
function G.TakeItem(id, n) G.taken[#G.taken + 1] = id; return "ok", "held 1 -> 0" end
function G.ShopListPatch(done, prices, restock) G.shopPatches = G.shopPatches + 1; G.shopPatchArgs = { prices = prices, restock = restock }; return 1 end
function G.ShopOnScreen() return G.shopOnScreen, G.shopWindowOpen ~= nil and G.shopWindowOpen or (G.shopOnScreen ~= nil) end
function G.ShopRowsTick(shop) G.rowsTicks = (G.rowsTicks or 0) + 1 end
function G.ShopRemoveSlot(slot) G.removedSlots = (G.removedSlots or 0) + 1; return true end
G.shopPriceColorsCalls = 0
function G.ShopPriceColors() G.shopPriceColorsCalls = G.shopPriceColorsCalls + 1; return 2 end
function G.ShopNameColors(spans) G.shopSpans = spans; return {}, 0, 0, 0 end
function G.ShopTooltipTick(descs) G.shopDescs = descs end
function G.ConsumableTexts() return G.consumableTexts ~= nil end
function G.ConsumableText(id)
  local t = G.consumableTexts and G.consumableTexts[id]
  if t then return t[1], t[2] end
end
function G.ShopHooks(h)
  G.shopHookHandlers = h
  G.SHOP_COLORS.allHooked = G.shopAllHooked == true
  return G.shopHookAdded or {}
end
function G.ShopHookRow(w, shop, spans) G.hookRowShop = shop; G.hookRowSpans = spans; return { "coloured: standin (hook)" } end
function G.ShopHookFocus(w) G.hookFocusCalls = (G.hookFocusCalls or 0) + 1; return true, 9 end
function G.ReadSteles() G.stelesRead = (G.stelesRead or 0) + 1; return 4 end
function G.ArenaRank(battle) return battle // 5 + 1 end
function G.ArenaWins() return G.arenaWins end
function G.ArenaUnclear(battles)
  G.unclearCalls = (G.unclearCalls or 0) + 1
  local undo, kept = {}, {}
  for _, b in ipairs(battles) do undo[b] = true end
  for _, b in ipairs(G.arenaWins) do if not undo[b] then kept[#kept + 1] = b end end
  G.arenaWins = kept
  return #battles, "ID 0, BtlName None, battleGroupId 9700"
end
function G.ArenaFirstWinPatch(ranks, espers) G.arenaPatches = (G.arenaPatches or 0) + 1; return ranks * 5 end
function G.ArmsRewardsPatch(cfg) G.armsPatches = (G.armsPatches or 0) + 1; return 7 end
function G.ChatState() return "56 rows" end
function G.VisionKeys() return "1 visions" end
G.lockSyncs, G.lockOpens = 0, {}
function G.OnField() return true end
-- DeathLink's battle hooks (deathlink.lua): no battle unless a test sets G.battleParty. Execution
-- takes the party down; Defend is counted.
function G.BattleParty() return G.battleParty end
function G.DeathLinkStrike(mode, pct)
  G.kills, G.strikeMode = (G.kills or 0) + 1, mode .. " " .. tostring(pct)
  for _, m in ipairs(G.battleParty) do m.hp, m.dead = 0, true end
  return true, "Goblin"
end
function G.DeathLinkDefend(say) G.defends = (G.defends or 0) + 1; say("Defend for uid 1"); return "decided" end
-- Retry on the game over menu (the lease itself is tested in test_deathlink.py): renewals and
-- main ticks are counted, and Retry comes back on the first main tick after one with no renewal.
G.RETRY_LOCK, G.retryWrites = { held = false, wanted = false }, 0
function G.DeathLinkLease(grey)
  G.RETRY_LOCK.wanted = true
  if G.RETRY_LOCK.held or not grey then return nil end
  G.RETRY_LOCK.held, G.retryWrites = true, G.retryWrites + 1
  return "Retry greyed out (stub)"
end
function G.DeathLinkLeaseTick()
  local renewed = G.RETRY_LOCK.wanted
  G.RETRY_LOCK.wanted = false
  if not G.RETRY_LOCK.held or renewed then return nil end
  G.RETRY_LOCK.held, G.retryWrites = false, G.retryWrites + 1
  return "Retry given back (stub)"
end
function G.ContinentSync() G.lockSyncs = G.lockSyncs + 1; return {"pharm"}, {} end
function G.ContinentClear() G.lockCleared = true end
function G.ContinentMapLoaded(world, place) G.hookWorld, G.hookPlace = world, place; return place and {"pharm"} or nil, "locks off" end
function G.ContinentStatus() return "open []" end
function G.SetContinentOpen(name, open) if name == "narnia" then return nil, "no continent" end G.lockOpens[name] = open; return 1 end
G.WORLD_MAP, G.ferrySyncs, G.crossingLists = 1000, 0, {}
G.CROSSINGS = { { a = "grandshelt", b = "lanzelt", x = 13684, y = 16599, z = 87, yaw = 180.0, scale = 3.0 } }
function G.FerrySync(allOpen)
  G.ferrySyncs = G.ferrySyncs + 1
  if allOpen then G.ferryAllOpen = (G.ferryAllOpen or 0) + 1 end
  return 0
end
function G.IsContinent(name) return name ~= "narnia" end
function G.ContinentOpen(name) return (G.openContinents or {})[name] == true end
function G.CrossingSync(list) G.crossingLists[#G.crossingLists + 1] = list; return 0, 0 end
function G.CrossingNear(list, range) return nil end
function G.CrossingClear() G.crossingsCleared = true end
G.AIRSHIP_FLAG, G.airshipSyncs, G.parks = 1431, {}, {}
G.RADAR_ON_FLAG, G.RADAR_TIER_PROGRESS, G.RADAR_FOUND_PROGRESS = 702, 49, 51
G.RADAR_LID_HEARD = 10
G.RADAR_QUIET = 2
G.VISION_MOOGLE_FLAGS, G.THRONE_KEY = { 144, 145 }, { map = 3160 }
G.CABIN_KEY, G.DUNGEON_KEY = { map = 2170 }, { item = 20019, map = 3150 }
function G.CabinKeyManOff() return 0 end
function G.UnvisitLocked() return {} end
function G.VisitedMaps() return {} end
G.CONTINENT_OF = {}
function G.PlacesOf(m) return G.CONTINENT_OF[m] and { m } or {} end
G.RADAR_BANDS = { { upTo = 13, steps = { 20, 30 } }, { upTo = 22, steps = { 40 } }, { upTo = 31, steps = { 50 } } }
G.RADAR = {}
for n = 1, 13 do G.RADAR[n] = { n = n, flag = 703 + n, tier = n <= 5 and 1 or n <= 9 and 2 or 3 } end
G.progress, G.radarPatches = {}, 0
function G.ProgressValue(i) return G.progress[i] or 0 end
function G.SetProgressValue(i, n) G.progress[i] = n; return n end
function G.RadarPatch() G.radarPatches = G.radarPatches + 1; return 13 end
G.BEHEMOTH, G.behemothPatches = { map = 3280 }, 0
function G.BehemothPatch() G.behemothPatches = G.behemothPatches + 1; return 3 end
G.FOOT_STARTS = { lanzelt = { name = "foot lanzelt", story = 8000, map = 1000, x = 12470, y = 14980, z = 65 } }
function G.AirshipItemSync(asItem) G.airshipSyncs[#G.airshipSyncs + 1] = asItem; return nil end
G.BOSS_STAGE, G.stageSyncs = { set = {} }, {}
function G.SyncBossStages(on)
    G.stageSyncs[#G.stageSyncs + 1] = on
    local was = next(G.BOSS_STAGE.set) ~= nil
    G.BOSS_STAGE.set = on and { [15] = true } or {}
    return (was ~= (on == true)) and 1 or 0
end
function G.ParkAirship(x, y, z) G.parks[#G.parks + 1] = x .. " " .. y .. " " .. z; return true end
G.shipsOnMap, G.shipFar, G.shipMoves = 0, false, 0
function G.MoveAirships(a, far, step)
    if G.shipsOnMap > 0 and G.shipFar then G.shipMoves = G.shipMoves + 1; return G.shipsOnMap, { "airship from Zoldaad" } end
    return G.shipsOnMap, {}
end
function G.AirshipState() return "placed true" end
function G.AirshipCondition(c) G.airshipWrote = c; return c end
function G.NoLandShadow() return 0, 1, { "box" } end
G.TITLE_LOAD_GAME, G.TITLE_NEW_GAME, G.TITLE_ARCHIPELAGO, G.titleAdds = 1, 2, 5, 0
G.TITLE_LABEL_LIVE, G.TITLE_LABEL_NO_CLIENT = "New Game (Archipelago)", "New Game (Archipelago: connect the client)"
G.titleOk = false   -- the title entry only once a section turns it on
function G.AddTitleEntry()
  G.titleAdds = G.titleAdds + 1
  if G.titleOk then return true, "copied from the New Game row" end
  return false, "DA_Title is not loaded (go to the title screen)"
end
function G.TitleEntries() return "shown [0,1,2,3,4,5], map keys [0,1,2,3,4,5]" end
G.orders, G.titleLines = 0, {}
function G.OrderTitleEntries() G.orders = G.orders + 1; return true, G.orders == 1 and "rebuilt as [0,1,2,5,3,4]" or "already in order" end
G.describes = 0
G.FEED_MAX, G.feedReady, G.feed, G.toasts = 5, true, {}, {}
G.FAST_SKIP, G.skipCan, G.skipWrites = { fast = 0.01, slow = 1.0, on = false }, false, {}
function G.SkipScreenCanSkip() return G.skipCan end
function G.SetSkipHold(fast) G.skipWrites[#G.skipWrites + 1] = fast; G.FAST_SKIP.on = fast; return 2 end
function G.SkipHoldReport() return { "hold stub" } end
function G.FeedLine(text, now, opts)
  if not G.feedReady then return false, "no field HUD" end
  G.feed[#G.feed + 1] = text
  G.feedSpans = G.feedSpans or {}
  G.feedSpans[text] = opts and opts.span and (opts.span.text .. "/" .. tostring(opts.span.flags)) or nil
  return true
end
function G.FeedTick() return 0 end
function G.Toast(msg) G.toasts[#G.toasts + 1] = msg; return true end
G.popups, G.popupReady, G.restores = {}, true, 0
function G.ChestPopup(text, span, dialog)
  if not G.popupReady then return false, "no chest pop-up on screen" end
  G.popups[#G.popups + 1] = text
  G.lastPopupDialog = dialog
  return true, "text set, item line hidden"
end
function G.ChestPopupRestore(force)
  G.restores = G.restores + 1
  if force then G.forceRestores = (G.forceRestores or 0) + 1 end
  G.lastPopupForce = force
end
G.popupOpen = false
function G.PopupJustOpened() local o = G.popupOpen; G.popupOpen = false; return o end
G.layoutAsks = 0
function G.LayoutOf(t) G.layoutAsks = G.layoutAsks + 1; if G.layoutAsks == 3 then return { "widget TextBlock Text_Message" } end return nil end
G.logos = {}
function G.TitleVersionLine(line)
  G.titleLines[#G.titleLines + 1] = line
  return (#G.titleLines == 1) and "added" or "already", {}
end
function G.TitleLogo(path, line) G.logos[#G.logos + 1] = path; return "added", "20x21" end
function G.DescribeWidget(w) G.describes = G.describes + 1; return "widget TextBlock" end
function G.SkipPrologue(opts)
  G.skipParty, G.skipArrival = opts.party, opts.arrival
  G.skipRuns = G.skipRuns + 1; G.skipOpen = opts.openStart; G.story = opts.openStart and 7090 or 1030
  return true, { "ok   stub" }
end
function G.SaveAndReload(slot, map)
  G.reloads[#G.reloads + 1] = slot; G.reloadMap = map
  return true, "saved to slot " .. slot .. ", reloading"
end
G.openStarts = 0
function G.OpenStart() G.openStarts = G.openStarts + 1; G.story = 7090; return true, { "ok   stub" } end
G.TEST_KEY_ID, G.gate, G.injectedItems = 29901, nil, {}
function G.HasActiveGate() return G.gate ~= nil end
function G.PlayerPose()
  return { class = "BP_MapUnit_Player_Field_C", x = 0, y = 0, z = 0, yaw = 0, sx = 1 }
end
function G.InjectValuableItem(id)
  id = id or G.TEST_KEY_ID
  G.injectedItems[#G.injectedItems + 1] = id
  return true, 'added row FFRAP_Key_' .. id .. ': ID=' .. id .. ', name="Bridge Crest"'
end
function G.SpawnGate(kind, dist)
  G.gate = {
    kind = kind or "combo", locked = true, x = 200, y = 0, z = 0,
    dist = tonumber(dist) or 220, bumpDist = 165, cond = nil,
  }
  return true, "spawned " .. G.gate.kind
end
function G.SetGateLock(locked)
  if not G.gate then return false, "no active gate" end
  G.gate.locked = locked
  return true, locked and "locked (visible, collision on)" or "unlocked (hidden, collision off)"
end
function G.SetGateRequirement(cond)
  if not G.gate then return false, "no active gate" end
  G.gate.cond = cond
  if not cond then return true, "requirement cleared" end
  local held = G.gateHeld or 0
  local met = held >= (cond.count or 1)
  G.gate.locked = not met
  local txt = string.format("Bridge Crest (%d/%d)", held, cond.count or 1)
  G.gate.condText = txt
  return true, (met and "unlocked: " or "locked, need ") .. txt
end
function G.PollGate()
  if not G.gate then return nil end
  if G.gate.gone then G.gate = nil; return { gone = true } end
  local changed = nil
  if G.gate.cond then
    local held = G.gateHeld or 0
    local need = G.gate.cond.count or 1
    G.gate.condText = string.format("Bridge Crest (%d/%d)", held, need)
    local wantLocked = held < need
    if wantLocked ~= G.gate.locked then
      G.gate.locked = wantLocked
      changed = wantLocked and "locked" or "unlocked"
    end
  end
  return {
    locked = G.gate.locked, changed = changed, condText = G.gate.condText,
    dist = G.gate.dist, bumpDist = G.gate.bumpDist,
    kind = G.gate.kind, mapId = G.map, x = G.gate.x, y = G.gate.y, z = G.gate.z, actors = 2,
  }
end
function G.ClearGate()
  local n = G.gate and 2 or 0
  G.gate = nil
  return n
end
return G
'''


# Lua that captures the mod's log lines, for boot(CAPTURE).
CAPTURE = "logged = {}; print = function(s) logged[#logged + 1] = tostring(s) end"


def boot(before=""):
    L = runtime()
    L.execute(before)
    L.execute('''
      tickFn = nil; commands = {}
      -- the timers must run on the game thread (0.11.4): LoopAsync runs Lua on another thread
      function LoopInGameThreadWithDelay(ms, fn) if ms == 100 then fastFn = fn else tickFn = fn end end
      function LoopAsync(ms, fn) error("LoopAsync used") end
      function ExecuteInGameThread(fn) fn() end
      function RegisterConsoleCommandGlobalHandler(n, fn) commands[n] = fn end
      hooks = {}
      posts = {}
      function RegisterHook(name, fn, post) hooks[name] = fn; posts[name] = post end
      function RegisterLoadMapPostHook(fn) loadMapHook = fn end
      function RegisterLoadMapPreHook(fn) loadMapPreHook = fn end
    ''')
    G = L.execute(STUB)
    L.globals().package.loaded["game"] = G
    L.execute(f'dofile("{SCRIPTS}/main.lua")')
    return L, G


# a 0.3.0-style seen.tsv line is read and converted
open(path("seen.tsv"), "w", encoding="utf-8", newline="\n").write("xchest\t2002\tu52\trowmap -1\t-1\t1\t-1\t\n")
# Round 100: with no session no save is the seed's, so these runs have one. Their unsaved new game
# is linked to it.
open(path("ap_in.txt"), "w", encoding="utf-8", newline="\n").write("seed\tS0:0:1\n")
# Round 116: the client is connected for these runs. Its heartbeat is read with the game's clock,
# which a later section sets, so this one is written far ahead.
LIVE_FOREVER = 9_999_999_999


def heartbeat(at=LIVE_FOREVER):
    if at is None:
        if os.path.exists(path("ap_alive.txt")):
            os.remove(path("ap_alive.txt"))
    else:
        open(path("ap_alive.txt"), "w", encoding="utf-8", newline="\n").write(f"{at}\tS0:0:1\n")


heartbeat()

L, G = boot(CAPTURE)
# Round 65: the first GetUniqueId answer of a session is logged even when the call fails
G.chests[1].actor = L.table_from({"broken": True})
G.saveOpen["2002:42"] = True                               # round 99: read open on arrival, so the save row must agree
tick = lambda n: [L.execute("tickFn()") for _ in range(n)]
tick(10)
assert "check" not in read("ap_out.txt"), "nothing may be judged while the map settles"
tick(2)
out = read("ap_out.txt")
assert "check\tchest:2002:u42\n" in out, out              # rowless chest with a reward
assert "u54" not in out                                    # rowless, empty, already open: not a location
assert "chest:3020:1" not in out and "shiny:" not in out
seen = read("seen.tsv")
assert "chest\t2002\t7\t3020:1\t209\t3\t-1\t\n" in seen, seen
assert "xchest\t2002\t54\t\t-1\t1\t-1\t\n" in seen and "spot\t2002\t113\t" in seen and "shiny\t2002\t30\t" in seen
first = [s for s in L.eval("logged").values() if "(first of the session)" in s]
assert first == ["[FFRAP] chest 2002:7: GetUniqueId failed: no such function (first of the session)\n"], first
G.chests[1].actor = None

# Round 64: the save says chest 3020:1 (uid 7 in map 2002) is open while the loaded chest says
# closed (the Earth Shrine's four). It is not sent, and the log says so once per visit.
L.execute("logged = {}; print = function(s) logged[#logged + 1] = tostring(s) end")
G.saveOpen["2002:7"] = True
tick(6)
assert "chest:3020:1" not in read("ap_out.txt")
disagree = [s for s in L.eval("logged").values() if "chest:3020:1: the save says open" in s]
assert len(disagree) == 1 and "(row true, IsOpenTreasureBox true)" in disagree[0], list(L.eval("logged").values())
# then the player opens it: sent
G.chests[1].open = True
tick(2)
assert "check\tchest:3020:1\n" in read("ap_out.txt")
G.chests[1].open = False
# a chest or shiny whose GetUniqueId differs from m_UniqueId is logged, on the next visit
LEVEL_UID = 80
G.chests[2].actor = L.table_from({"gameUid": LEVEL_UID})
G.map = 2003
tick(2)
G.map = 2002
tick(14)
assert any(f"chest 2002:63: GetUniqueId says {LEVEL_UID}" in s for s in L.eval("logged").values())
G.chests[2].actor = None

# sync from the save, from another map, after ap_out.txt was lost
G.map = 1000
G.saveOpen["2002:63"] = True                                # chest 3020:3, never seen open live
G.saveOpen["2002:30"] = True                                # shiny 30
os.remove(path("ap_out.txt"))
L, G = boot()
G.map = 1000
G.saveOpen = {"2002:7": True, "2002:63": True, "2002:30": True, "2002:54": True}
[L.execute("tickFn()") for _ in range(12)]                 # round 100: the save is judged first
L.execute('commands["ffrap_sync"]("ffrap_sync", {})')
out = read("ap_out.txt")
for key in ("chest:3020:1", "chest:3020:3", "shiny:2002:30"):
    assert f"check\t{key}\n" in out, (key, out)
assert "u54" not in out and "u52" not in out and "113" not in out
L.execute('commands["ffrap_sync"]("ffrap_sync", {})')
assert read("ap_out.txt").count("chest:3020:3") == 1        # sync twice reports once
L.execute('commands["ffrap_status"]("ffrap_status", {})')
print("main: ok")

# Idea 47 (PR #3 review): the PopTracker pack's `where` and `stars` lines. `where` is written on a
# map change and after a move of PLACE.whereStep (200) units, never for a smaller move; `stars`
# only when a Vision's stars change, and `-` when no Vision is owned.
def lines(kind):
    return [l for l in read("ap_out.txt").splitlines() if l.startswith(kind + "\t")]


L.execute('package.loaded.awakening.SaveState = function() return STARS_OWNED end')
L.execute('STARS_OWNED = {}')
L.execute('package.loaded.game.PlayerPose = function() return { x = PX or 0, y = PY or 0, z = 0 } end')
G.map = 2002
tick(14)
wheres = len(lines("where"))
L.execute("PX, PY = 150, 0")                               # 150 units: under the step
tick(2)
assert len(lines("where")) == wheres, lines("where")
L.execute("PX, PY = 150, 250")                             # 250 more: past it
tick(2)
assert lines("where")[-1] == "where\t2002\t150\t250\t0", lines("where")
assert len(lines("where")) == wheres + 1
G.map = 2003                                               # a map change, standing still
tick(4)                                                    # out soon, not after the map settles
assert lines("where")[-1] == "where\t2003\t150\t250\t0", lines("where")
tick(11)
assert lines("stars")[-1:] == ["stars\t-"], lines("stars")  # no Vision owned
stars = len(lines("stars"))
tick(3)
assert len(lines("stars")) == stars, "written once, not every tick"
L.execute("STARS_OWNED = { [13017] = 2, [13024] = 0, [13001] = 5 }")
tick(2)
assert lines("stars")[-1] == "stars\t13001=3,13017=2,13024=0", lines("stars")   # capped at 3, sorted
assert len(lines("stars")) == stars + 1
tick(3)
assert len(lines("stars")) == stars + 1, "unchanged: not written again"
G.map = 2002
tick(14)
print("where and stars: ok")

# 4. 0.4.0: sessions, cfg, sync, gil, and blanking that leaves key-item chests alone
L = runtime()
L.execute(r'''
local function row(map, id, item, n, money)
  return { mapId = map, ID = id, ItemId = item, ItemNum = n, Money = money, IsTrap = false }
end
local function dtable(name, rows)
  local t = { rows = rows, name = name, ParentTables = {} }
  function t:IsValid() return true end
  function t:GetFullName() return self.name end
  function t:ForEachRow(fn) for k, r in pairs(self.rows) do fn(k, r) end end
  return t
end
root = dtable("root", { a = row(2000, 0, 3, 1, -1), key = row(2011, 1, 30006, 1, -1), gil = row(2001, 2, -1, 1, 400) })
function StaticFindObject(p) if p:find("TreasureBox") then return root end return nil end
function FindAllOf() return nil end
function FindFirstOf() return nil end
G = (require("game"))
''')
assert L.eval("G.BlankChests(true)") == 2
assert L.eval("root.rows.key.ItemId") == 30006, "a key-item chest must keep its content"
assert L.eval("root.rows.gil.Money") == 0 and L.eval("root.rows.a.ItemId") == -1
assert L.eval("G.BlankChests(false)") == 2 and L.eval("root.rows.gil.Money") == 400
print("blanking limit: ok")

for name in ("ap_in.txt", "ap_out.txt", "ap_state.txt", "seen.tsv"):
    if os.path.exists(path(name)):
        os.remove(path(name))
# pre-session leftovers: a check from before connecting must not survive the session start
open(path("ap_out.txt"), "w", encoding="utf-8", newline="\n").write("hello\t0.3.1\ncheck\tchest:2001:0\n")
open(path("seen.tsv"), "w", encoding="utf-8", newline="\n").write(
    "chest\t2002\t7\t3020:1\t209\t3\t-1\t\nshiny\t1000\t30\tBP\t16\t3\t-1\t\n")
open(path("ap_in.txt"), "w", encoding="utf-8", newline="\n").write(
    "seed\tS1:1\ncfg\tblank\t1\n"
    "item\t0\titem\t10100\t1\tCrimson Saber\nitem\t1\tgil\t0\t400\t400 Gil from Bob\n")
L, G = boot()
G.GrantGil = L.eval("function(g) return function(n) g.log[#g.log+1] = 'gil'..n return 'ok', '' end end")(G)
G.GrantItem = L.eval("function(g) return function(id, n) g.log[#g.log+1] = 'item'..id..'x'..n return 'ok', '' end end")(G)
G.saveOpen = L.table_from({"2002:7": True})
G.chests = L.table()
G.shinies = L.table()
tick = lambda n: [L.execute("tickFn()") for _ in range(n)]
out = read("ap_out.txt")
assert out.startswith(f"hello\t{VERSION}\t3\nseed\tS1:1\n") and "chest:2001:0" not in out, out
state = read("ap_state.txt")
assert "seed\tS1:1" in state and "blank\t1" in state, state
tick(6)
assert list(G.log.values()) == ["item10100x1", "gil400"], list(G.log.values())
out = read("ap_out.txt")
assert "check\tchest:3020:1\n" in out, "sync after a new session: " + out   # from seen.tsv + save
assert "shiny:1000:30" not in out

# restart, same session: nothing re-granted, the seed line is written again for the client
L, G = boot()
G.GrantGil = L.eval("function(g) return function(n) g.log[#g.log+1] = 'gil'..n return 'ok', '' end end")(G)
G.GrantItem = L.eval("function(g) return function(id, n) g.log[#g.log+1] = 'item'..id..'x'..n return 'ok', '' end end")(G)
G.chests = L.table()
G.shinies = L.table()
tick(8)
assert list(G.log.values()) == [], list(G.log.values())
out = read("ap_out.txt")
assert out.count("seed\tS1:1") == 2 and out.count("check\tchest:3020:1") == 1, out

# the client asks for a sync while running
G.saveOpen = L.table_from({"1000:30": True})
with open(path("ap_in.txt"), "a", encoding="utf-8", newline="\n") as f:
    f.write("sync\n")
tick(2)
assert "check\tshiny:1000:30\n" in read("ap_out.txt")

# a new seed starts over: ap_out emptied, items re-applied from index 0
open(path("ap_in.txt"), "w", encoding="utf-8", newline="\n").write("seed\tS2:3\nitem\t0\titem\t1\t3\tPotion x3\n")
tick(4)
out = read("ap_out.txt")
assert out.startswith(f"hello\t{VERSION}\t3\nseed\tS2:3\n") and "shiny:1000:30" in out and "chest:3020:1" not in out, out
assert list(G.log.values())[-1] == "item1x3"
print("sessions: ok")


# 5. 0.5.0: each session belongs to one save
for name in ("ap_in.txt", "ap_out.txt", "ap_state.txt", "seen.tsv", "ap_saves.txt", CLOUD_RECORDS):
    if os.path.exists(path(name)):
        os.remove(path(name))
open(path("seen.tsv"), "w", encoding="utf-8", newline="\n").write("chest\t2002\t7\t3020:1\t209\t3\t-1\t\n")
# Round 128: the client names the server and the slot, for the save cards
SERVER, PLAYER = "archipelago.gg:38281", "Jones"
open(path("ap_in.txt"), "w", encoding="utf-8", newline="\n").write(
    f"seed\tS5:0:1\ncfg\tblank\t1\nserver\t{SERVER}\nplayer\t{PLAYER}\nitem\t0\titem\t1\t1\tPotion\n")


def card_records():
    """ap_saves.txt as slot -> (save ticks, session, server, player)."""
    if not os.path.exists(path("ap_saves.txt")):
        return {}
    return {int(f[0]): tuple(f[1:]) for f in (line.split("\t") for line in read("ap_saves.txt").splitlines())}


def boot5(obj, ticks, slots, before=""):
    L, G = boot(before)
    G.GrantItem = L.eval("function(g) return function(id, n) g.log[#g.log+1] = 'item'..id..'x'..n return 'ok', '' end end")(G)
    G.chests, G.shinies = L.table(), L.table()
    G.saveOpen = L.table_from({"2002:7": True})
    G.saveObj, G.saveTicks, G.slotOf = obj, ticks, L.table_from(slots)
    return L, G


def load(G, obj, ticks):
    G.ready = False
    tick(1)
    G.ready = True
    G.saveObj, G.saveTicks = obj, ticks
    tick(7)


def state_slots():
    for line in read("ap_state.txt").splitlines():
        if line.startswith("slots\t"):
            return line[6:]
    return None


# a: the session starts while an existing save (slot 2) is loaded: everything pauses
L, G = boot5("SD_A", "500", {"500": 2, "600": 3})
tick = lambda n: [L.execute("tickFn()") for _ in range(n)]
tick(8)
out = read("ap_out.txt")
assert list(G.log.values()) == [], "no grant into an unlinked save"
assert "check" not in out and "story" not in out, "round 5 bug 2: nothing reported from an unlinked save: " + out
assert True not in list(G.blankCalls.values()), "chests stay vanilla in an unlinked save"
assert "where\t" not in out and "stars\t" not in out, "idea 47: no tracker lines from an unlinked save"
assert state_slots() == "", state_slots()

# b: /bind links it: the item arrives, the save's loot is synced, the slot is kept
with open(path("ap_in.txt"), "a", encoding="utf-8", newline="\n") as f:
    f.write("bind\n")
tick(3)
out = read("ap_out.txt")
assert list(G.log.values()) == ["item1x1"], list(G.log.values())
assert "check\tchest:3020:1\n" in out and "story\t1020\n" in out, out
assert list(G.blankCalls.values())[-1] is True
assert state_slots() == "2", state_slots()
assert card_records() == {2: ("500", "S5:0:1", SERVER, PLAYER)}, "round 128: the linked slot's card"

# c: another save (slot 3) pauses again and unblanks; nothing from it is reported
G.saveOpen = L.table_from({"2002:7": True, "2002:63": True})
G.chests = L.table_from({1: L.table_from({"uid": 3, "open": True, "rowMap": 3020, "rowId": 3, "uniqueId": 63,
                                          "typeId": 63, "itemId": 7, "itemNum": 4, "money": -1})})
load(G, "SD_B", "600")
out = read("ap_out.txt")
assert "chest:3020:3" not in out, out
assert list(G.blankCalls.values())[-1] is False
assert list(card_records()) == [2], "loading another game's save leaves the records alone"
assert "chest\t2002\t63\t3020:3" in read("seen.tsv"), "seen.tsv still records any save"
# ffrap_sync refuses in an unlinked save
L.execute('commands["ffrap_sync"]("ffrap_sync", {})')
assert "chest:3020:3" not in read("ap_out.txt")

# d: the linked slot loads again: resumes, and the open chest in this map counts now
load(G, "SD_C", "500")
out = read("ap_out.txt")
assert "check\tchest:3020:3\n" in out, out
assert list(G.blankCalls.values())[-1] is True

# Round 120: the steps run once in ten ticks (the settings, the chest blanking, the status file)
# came on the same tick, 26 to 30 ms on the laptop every 5 s. Each has a tick of its own now.
STATUS_EVERY = 10
G.settingsRuns = 0
L.eval("function(G) local plain = G.ApplyEncounterTables; "
       "G.ApplyEncounterTables = function(...) G.settingsRuns = G.settingsRuns + 1 return plain(...) end end")(G)
ran = []
for _ in range(STATUS_EVERY):
    if os.path.exists(path("ap_status.txt")):
        os.remove(path("ap_status.txt"))
    settings_before, blanks_before = G.settingsRuns, len(G.blankCalls)
    tick(1)
    ran.append({name for name, did in (("settings", G.settingsRuns > settings_before),
                                       ("blank", len(G.blankCalls) > blanks_before),
                                       ("status", os.path.exists(path("ap_status.txt")))) if did})
assert sorted(name for step in ran for name in step) == ["blank", "settings", "status"], ran
assert all(len(step) <= 1 for step in ran), ran

# e: the linked game saves to slot 4; the summary catches up a tick later
G.saveTicks = "700"
tick(1)
G.slotOf = L.table_from({"500": 2, "600": 3, "700": 4})
tick(1)
assert state_slots() == "2,4", state_slots()
assert card_records()[4] == ("700", "S5:0:1", SERVER, PLAYER), card_records()
assert open(CLOUD_RECORDS, encoding="utf-8").read() == read("ap_saves.txt"), "round 224: the copy for Steam Cloud"
assert L.eval("package.loaded.game.cardPasses") > 0, "the cards are looked at on the tick"

# f: another game saves over slot 4: slot 4 is no longer linked
load(G, "SD_D", "600")
G.slotOf = L.table_from({"500": 2, "600": 3, "700": 4, "900": 4})
G.saveTicks = "900"
tick(2)
assert state_slots() == "2", state_slots()
assert list(card_records()) == [2], "another game saved over slot 4: no line for it"

# g: a new game while the session has a save: paused, not linked
load(G, "SD_E", "0")
assert state_slots() == "2"
G.story = 1030
tick(2)
assert "story\t1030" not in read("ap_out.txt")

# h: restart with an old bind line in ap_in.txt and an unlinked save loaded: stays paused,
# and the slots come back from ap_state.txt
with open(path("ap_in.txt"), "a", encoding="utf-8", newline="\n") as f:
    f.write("item\t1\titem\t2\t1\tHi-Potion\n")
L, G = boot5("SD_F", "600", {"500": 2, "600": 3})
tick = lambda n: [L.execute("tickFn()") for _ in range(n)]
tick(8)
assert list(G.log.values()) == [], list(G.log.values())
load(G, "SD_G", "500")
# 0.11.2: slot 2 was linked holding 0 items (b) and never saved again, so the save on disk lacks
# item 1 as well: both are granted
assert list(G.log.values()) == ["item1x1", "item2x1"], list(G.log.values())

# i: a new seed forgets the old save; an unsaved new game links itself
load(G, "SD_H", "0")
assert list(G.log.values()) == ["item1x1", "item2x1"], "a paused new game gets nothing new"
open(path("ap_in.txt"), "w", encoding="utf-8", newline="\n").write("seed\tS6:0:1\nitem\t0\titem\t3\t1\tEther\n")
tick(3)
assert list(G.log.values())[-1] == "item3x1", list(G.log.values())
assert state_slots() == "", state_slots()

# j: ffrap_bind from the console links an existing save
load(G, "SD_I", "600")
L.execute('commands["ffrap_bind"]("ffrap_bind", {})')
assert state_slots() == "3", state_slots()
L.execute('commands["ffrap_status"]("ffrap_status", {})')

# k: a new game (story 1000) whose timestamp matches linked slot 3 is still a new game: paused
granted = len(list(G.log.values()))
with open(path("ap_in.txt"), "a", encoding="utf-8", newline="\n") as f:
    f.write("item\t1\titem\t4\t1\tPhoenix Down\n")
G.story = 1000
load(G, "SD_J", "600")
tick(3)
assert len(list(G.log.values())) == granted, ("no grant into a new game", list(G.log.values()))
assert state_slots() == "3", state_slots()
# the same slot loaded later in the story is the session's save again
G.story = 1030
load(G, "SD_K", "600")
tick(3)
assert list(G.log.values())[-1] == "item4x1", list(G.log.values())
print("save binding: ok")

# 6. ffrap_skip (0.11.2)
def inbox(text, mode="a"):
    with open(path("ap_in.txt"), mode, encoding="utf-8", newline="\n") as f:
        f.write(text)

inbox("seed\tS7:0:1\n", "w")
tick(3)
assert state_slots() == "", state_slots()
G.story = 1000
load(G, "SD_L", "0")                      # a new game: links itself
inbox("item\t0\titem\t9\t1\tTent\n")
tick(3)
assert list(G.log.values())[-1] == "item9x1", list(G.log.values())
# refused later in the story
G.story = 1030
L.execute('commands["ffrap_skip"]("ffrap_skip", {})')
assert G.skipRuns == 0
# round 9: refused during the opening movie (story 1000)
G.story = 1000
L.execute('commands["ffrap_skip"]("ffrap_skip", {"0"})')
assert G.skipRuns == 0 and len(list(G.reloads.values())) == 0
G.story = 1005
# no slot: applies, saves nothing
L.execute('commands["ffrap_skip"]("ffrap_skip", {})')
assert G.skipRuns == 1 and len(list(G.reloads.values())) == 0
# with a slot on the same save (story now 1030): applied again before saving; the slot is
# linked before the reload
L.execute('commands["ffrap_skip"]("ffrap_skip", {"0"})')
assert G.skipRuns == 2, G.skipRuns
assert list(G.reloads.values()) == [0], list(G.reloads.values())
assert state_slots() == "0", state_slots()
# the reloaded save (slot 0, story 1030) is the session's: the next item arrives
G.slotOf = L.table_from({"800": 0})
load(G, "SD_N", "800")
inbox("item\t1\titem\t10\t1\tPhoenix Down\n")
tick(3)
assert list(G.log.values())[-1] == "item10x1", list(G.log.values())
# a bad slot argument does nothing
L.execute('commands["ffrap_skip"]("ffrap_skip", {"x"})')
assert G.skipRuns == 2
# the reloaded save is a different object at story 1030: refused
L.execute('commands["ffrap_skip"]("ffrap_skip", {"0"})')
assert G.skipRuns == 2 and list(G.reloads.values()) == [0]
print("skip command: ok")

# 7. a per-save item count (0.11.2)
# (also: the S8 file below is longer than the S7 one already read; its new first line makes
# the mod read it from the top)
def grants():
    return [g for g in G.log.values() if g.startswith("item")]

def slot_items():
    for line in read("ap_state.txt").splitlines():
        if line.startswith("slotItems\t"):
            return line[len("slotItems\t"):]
    return None

inbox("seed\tS8:0:1\nclient\t0.1.3\nitem\t0\titem\t100\t1\tA\nitem\t1\titem\t101\t1\tB\nitem\t2\titem\t102\t1\tC\n", "w")
tick(3)
G.story, G.slotOf = 1000, L.table_from({})
before = len(grants())
load(G, "SD_P", "0")                             # a new game links itself and gets all three
assert grants()[before:] == ["item100x1", "item101x1", "item102x1"], grants()[before:]
# the game saves to slot 1 with the three items in it
G.saveTicks = "1000"
G.slotOf = L.table_from({"1000": 1})
tick(2)
assert state_slots() == "1" and slot_items() == "1=3", (state_slots(), slot_items())
# a fourth item arrives, and the game is not saved again
inbox("item\t3\titem\t103\t1\tD\n")
tick(3)
assert grants()[-1] == "item103x1"
n = len(grants())
# reloading slot 1: that save has three items, so D is granted again
G.story = 1030
load(G, "SD_Q", "1000")
assert grants()[n:] == ["item103x1"], grants()[n:]
# the game saves to slot 2 with four; slot 1 keeps its three
G.saveTicks = "1100"
G.slotOf = L.table_from({"1000": 1, "1100": 2})
tick(2)
assert state_slots() == "1,2" and slot_items() == "1=3,2=4", (state_slots(), slot_items())
n = len(grants())
load(G, "SD_R", "1100")                          # slot 2 has everything: nothing granted
assert grants()[n:] == [], grants()[n:]
load(G, "SD_S", "1000")                          # slot 1 lacks D again
assert grants()[n:] == ["item103x1"], grants()[n:]
# binding a save the session never had: it gets all four
G.slotOf = L.table_from({"1000": 1, "1100": 2, "1200": 5})
n = len(grants())
load(G, "SD_T", "1200")
assert grants()[n:] == [], "paused: an unlinked save gets nothing"
L.execute('commands["ffrap_bind"]("ffrap_bind", {})')
tick(3)
assert grants()[n:] == ["item100x1", "item101x1", "item102x1", "item103x1"], grants()[n:]
assert state_slots() == "5" and slot_items() == "5=0", (state_slots(), slot_items())
# it saves; then the game restarts with that save loaded: nothing is granted twice
G.saveTicks = "1300"
G.slotOf = L.table_from({"1000": 1, "1100": 2, "1300": 5})
tick(2)
assert slot_items() == "5=4", slot_items()
L, G = boot5("SD_U", "1300", {"1300": 5})
tick = lambda k: [L.execute("tickFn()") for _ in range(k)]
G.story = 1030
tick(8)
assert [g for g in G.log.values() if g.startswith("item")] == [], list(G.log.values())
assert G.log is not None
print("per-save items: ok")

# 7b. Round 77: the save stamp. A pre-release player updated the mod (and deleted ap_state.txt,
# as the install steps said) or moved to another PC, had to bind again, and got every item twice.
# Now the save says which seed it belongs to and how many items it holds.
SEED_KEY = "S77:0:1"
FOUR_ITEMS = ("item\t0\titem\t100\t1\tA\nitem\t1\titem\t101\t1\tB\n"
              "item\t2\titem\t102\t1\tC\nitem\t3\titem\t103\t1\tD\n")
os.remove(path("ap_state.txt"))
L, G = boot5("SD_V", "1400", {"1400": 3})
tick = lambda k: [L.execute("tickFn()") for _ in range(k)]
G.story = 1030
G.stamps["SD_V"] = L.table_from({1: 3, 2: G.SeedTag(SEED_KEY)})      # stamped elsewhere: 3 items
inbox(f"seed\t{SEED_KEY}\nclient\t0.1.3\n" + FOUR_ITEMS, "w")
tick(8)
assert grants() == ["item103x1"], "only the item the save lacks: " + str(grants())
assert G.stamps["SD_V"][1] == 4, "the stamp follows the items granted"
assert state_slots() == "3", state_slots()
# a save in a slot the session knows, but stamped by another seed (the slot was reused): paused
G.slotOf = L.table_from({"1400": 3, "1500": 3})
G.stamps["SD_W"] = L.table_from({1: 2, 2: G.SeedTag("S8:0:1")})
n = len(grants())
load(G, "SD_W", "1500")
assert grants()[n:] == [], grants()[n:]
assert G.stamps["SD_W"][1] == 2, "another seed's stamp is left alone"
# a plain new game while the session has a save: paused, and a save that is not the session's
# never gets a stamp
load(G, "SD_X", "0")
assert G.stamps["SD_X"] is None, "no stamp on a save that is not the session's"
print("save stamp: ok")

# 8. the title entry (0.7.3): entry 5 becomes New Game and marks the game
G.titleOk = True
n_adds = G.titleAdds
L.execute('commands["ffrap_title"]("ffrap_title", {"add"})')
assert G.titleAdds == n_adds + 1
hook = L.eval('hooks["/Script/mucha.CPP_VM_Title:ExecuteEntry"]')
assert hook is not None
L.execute("""param = { v = 5 }; function param:get() return self.v end; function param:set(x) self.v = x end""")
L.execute('hooks["/Script/mucha.CPP_VM_Title:ExecuteEntry"](nil, param)')
assert L.eval("param.v") == 2, "turned into New Game"
L.execute("""param2 = { v = 1 }; function param2:get() return self.v end; function param2:set(x) self.v = x end""")
L.execute('hooks["/Script/mucha.CPP_VM_Title:ExecuteEntry"](nil, param2)')
assert L.eval("param2.v") == 1, "Load Game left alone"
L.execute('commands["ffrap_title"]("ffrap_title", {"add"})')    # a second add: still one hook
print("title entry: ok")

# 9. the Archipelago new game (0.11.2): the entry is kept at start-up, a plain New Game stays
# vanilla, the Archipelago one links and skips the prologue by itself once it has autosaved
inbox("seed\tS9:0:1\nitem\t0\titem\t200\t1\tE\n", "w")
G.titleOk = True
tick(7)                                           # titleTick runs every 6 ticks
G.story, G.slotOf = 1000, L.table_from({})
n = len(grants())
load(G, "SD_V1", "0")                             # plain New Game: paused
tick(3)
assert grants()[n:] == [], ("vanilla new game gets nothing", grants()[n:])
hook = L.eval('hooks["/Script/mucha.CPP_VM_Title:ExecuteEntry"]')
L.execute("""p5 = { v = 5 }; function p5:get() return self.v end; function p5:set(x) self.v = x end""")
hook(None, L.eval("p5"))
assert L.eval("p5.v") == 2
runs, reloads = G.skipRuns, len(list(G.reloads.values()))
load(G, "SD_AP", "0")                             # the Archipelago new game: linked, gets E
assert grants()[n:] == ["item200x1"], grants()[n:]
tick(6)
assert G.skipRuns == runs, "no skip during the opening movie"
G.story = 1005                                    # Fina can move; then the first autosave
tick(6)
assert G.skipRuns == runs, "no skip before the autosave"
G.saveTicks = "3000"
G.slotOf = L.table_from({"3000": 0})
tick(2)                                           # the autosave is seen and linked
assert G.skipRuns == runs, "waits a moment after the autosave"
tick(6)
assert G.skipRuns == runs + 1, G.skipRuns
assert list(G.reloads.values())[reloads:] == [0], list(G.reloads.values())
assert state_slots() == "0", state_slots()
tick(10)
assert G.skipRuns == runs + 1, "once"
# connecting the client to a new seed after the automatic skip re-links and re-skips with the new seed's party
G.story = 8000
# Round 106: the skip's reload, and a later load of the same slot (a game over), hold the items
# given before the save. They are not given again (the feed showed them twice, round 105's save
# got 2 of each).
G.stamps["SD_AP_RELOADED"] = G.stamps["SD_AP"]
load(G, "SD_AP_RELOADED", "3000")
tick(2)
assert grants()[n:] == ["item200x1"], ("the skip's reload gives nothing again", grants()[n:])
G.stamps["SD_AP_GAME_OVER"] = G.stamps["SD_AP"]
load(G, "SD_AP_GAME_OVER", "3000")
tick(2)
assert grants()[n:] == ["item200x1"], ("a game over's load gives nothing again", grants()[n:])
load(G, "SD_AP_RELOADED", "3000")
tick(2)
inbox("seed\tS9B:0:1\ncfg\topenworld\t1\ncfg\tparty\t1004,1005\n", "w")
tick(2)
assert G.skipRuns == runs + 2 and list(G.skipParty.values()) == [1004, 1005], (G.skipRuns, G.skipParty)
assert state_slots() == "0", state_slots()
# a later load of some other save does not get the Archipelago treatment
G.story = 1030
load(G, "SD_OTHER", "9999")
assert G.skipRuns == runs + 2
assert G.orders >= 1, "the order is checked once the entry is in"
G.ready = False                                   # back at the title screen
tick(13)                                          # two checks: the line, then the logo
assert f"FFRArchipelago {VERSION}" in list(G.titleLines.values()), list(G.titleLines.values())
assert G.describes == 1, "the layout is logged once"
assert len(list(G.logos.values())) >= 1 and list(G.logos.values())[0].endswith("Assets/archipelago_logo.png"), list(G.logos.values())
G.ready = True
print("archipelago new game: ok")

# Round 77: the user deleted ap_in.txt for a new seed and chose Archipelago before the client had
# connected. The skip ran for the old seed in ap_state.txt, with no open world: chapter 1. Now
# the skip waits until the client has written a seed line this run.
os.remove(path("ap_in.txt"))
L, G = boot5("SD_TITLE", "0", {})
L.execute("logged = {}; print = function(s) logged[#logged + 1] = tostring(s) end")
tick = lambda k: [L.execute("tickFn()") for _ in range(k)]
G.titleOk, G.story, G.slotOf = True, 1000, L.table_from({})
tick(7)
L.execute("p6 = { v = 5 }; function p6:get() return self.v end; function p6:set(x) self.v = x end")
L.eval('hooks["/Script/mucha.CPP_VM_Title:ExecuteEntry"]')(None, L.eval("p6"))
runs = G.skipRuns
load(G, "SD_AP2", "0")
G.story, G.saveTicks, G.slotOf = 1005, "4000", L.table_from({"4000": 0})
tick(20)
assert G.skipRuns == runs, "no skip without the client"
waits = [m for m in L.eval("logged").values() if "prologue skip waits" in m]
assert len(waits) == 2, waits      # the title's notice and the field's, once each
inbox("seed\tS77W:0:1\ncfg\topenworld\t1\n", "w")
tick(10)
assert G.skipRuns == runs + 1, "the client connected: the skip runs"
print("skip waits for the client: ok")

# Round 145 (the user): no main quest tracker in the open world, on the seed's save. The hook is
# registered once an entry is found, and the first hide is logged once.
assert G.trackerOn is True, "open world, the seed's save: on"
assert not any("quest tracker" in m for m in L.eval("logged").values()), "no entries yet: quiet, no hook"
G.trackerEntries, G.trackerHidden = 1, 1
tick(8)
tracker = [m.strip() for m in L.eval("logged").values() if "quest tracker" in m]
assert tracker == ["[FFRAP] quest tracker: hid the main quest (1 of 1 entries; logged once)",
                   "[FFRAP] quest tracker: SetQuestIdList hook registered"], tracker
G.trackerEntries, G.trackerHidden = 0, 0
print("quest tracker: ok")

# Round 146 (the user): the character quests' achievement held back on the seed's save, logged
# once a save with the counters; with no asset, said once
trophy = lambda: [m.strip() for m in L.eval("logged").values() if m.startswith("[FFRAP] trophy")]
assert trophy() == ["[FFRAP] trophy: DA_TrophyCharaQuestComplete not loaded; the character quests' achievement is not held back"], trophy()
G.trophyAsset, G.trophyWritten = True, 10
tick(4)
G.trophyWritten = 0
tick(8)
assert trophy()[1:] == ["[FFRAP] trophy: the character quests' achievement held back on this save (10 values; counters 2=10 6=50)"], trophy()
G.trophyWritten = 1
tick(4)
assert trophy()[-1] == "[FFRAP] trophy: 1 values held back again (the asset was loaded again; 1 times this session)", trophy()
# Round 154: the game loads it again every few seconds; the line comes once every TROPHY_SAY_EVERY times
said = len(trophy())
tick(3)
assert len(trophy()) == said, "not every time"
G.trophyWritten = 0
print("character quest trophy: ok")

# Round 109: the new start. With autosave off the game never saved, so the skip above never ran
# and the seed's save played the prologue. With ffrap_newstart on, the title entry sets up the
# game's data so the new game begins at the arrival (story 8000), with no save and no reload.
ARRIVAL_STORY, INHERITED_SLOT = 8000, 2
os.remove(path("ap_in.txt"))
L, G = boot5("SD_TITLE", "0", {})
L.execute(CAPTURE)
tick = lambda k: [L.execute("tickFn()") for _ in range(k)]
L.eval("""function(G)
  G.prepares, G.nsRestores, G.finishes, G.moves, G.armed = {}, 0, {}, 0, false
  G.whereDist, G.whereZ, G.holds = 0, 65, {}
  G.NEW_START = { near = 300, holdTicks = 20 }
  function G.HoldMove(on) G.holds[#G.holds + 1] = tostring(on); return on end
  function G.InputState() return "controller PC_0" end
  function G.NewStartPrepare(opts)
    G.prepares[#G.prepares + 1] = opts.arrival.name .. " " .. table.concat(opts.party or {}, ",")
    G.prepareGil = opts.gil
    G.armed = true
    return true, { "ok   start map 10040 -> " .. opts.arrival.map }
  end
  function G.NewStartRestore()
    if not G.armed then return nil end
    G.armed, G.nsRestores = false, G.nsRestores + 1
    return "start map 10040"
  end
  function G.NewStartFinish(opts)
    G.finishes[#G.finishes + 1] = opts.arrival.name
    return true, { "ok   story counter -> 8000" }
  end
  function G.NewStartWhere(a) return G.whereDist, "map 1000 (arrival 1000)", G.whereZ end
  -- the move lands; with G.sink the player is found below the arrival afterwards
  function G.NewStartMove(a)
    G.moves = G.moves + 1
    G.whereDist, G.whereZ = G.walk or 0, G.sink and a.z - 2000 or a.z
    return true, "moved to the arrival"
  end
end""")(G)
logged = lambda: list(L.eval("logged").values())
G.titleOk, G.slotOf = True, L.table_from({})
inbox("seed\tS109:0:1\ncfg\topenworld\t1\ncfg\tparty\t1004,1005\ncfg\tcontinent\tlanzelt\ncfg\tstartgil\t5000\n", "w")
tick(7)
entry = lambda: L.eval('hooks["/Script/mucha.CPP_VM_Title:ExecuteEntry"]')(None, L.eval(
    "(function() local p = { v = 5 }; function p:get() return self.v end; function p:set(x) self.v = x end; return p end)()"))
entry()
assert len(list(G.prepares.values())) == 1, "on by default since round 110"
assert "newstart\t" not in read("ap_state.txt"), "the default is not written"
L.execute('commands["ffrap_newstart"]("ffrap_newstart", {"off"})')
entry()
assert len(list(G.prepares.values())) == 1 and not G.armed, "off: the prologue skip as before"
L.execute('commands["ffrap_newstart"]("ffrap_newstart", {"on"})')
assert "newstart\t1" in read("ap_state.txt")
entry()
# Round 109 (the user): on foot by the starting continent's town, for an airship seed too
assert list(G.prepares.values())[-1] == "foot lanzelt 1004,1005", list(G.prepares.values())
assert G.prepareGil == 5000, "round 165: the seed's starting gil"
# The new game is at the arrival's story, and its timestamp is the autosave slot's it would
# overwrite: still the Archipelago new game, linked, and finished at once.
G.story, G.saveTicks, G.slotOf = ARRIVAL_STORY, "7000", L.table_from({"7000": INHERITED_SLOT})
runs = G.skipRuns
inbox("item\t0\titem\t200\t1\tE\n")
load(G, "SD_NS", "7000")
assert G.nsRestores == 2 and list(G.finishes.values()) == ["foot lanzelt"], (G.nsRestores, list(G.finishes.values()))
assert any("a new game, although its timestamp matches slot 2" in m for m in logged())
assert [g for g in grants() if g == "item200x1"] == ["item200x1"], grants()
tick(20)
assert G.skipRuns == runs, "the prologue skip stays out of it"
assert G.moves == 0, "near the arrival: not moved"
# Round 115: move input is held from the arrival until the player stands there, then given back
assert list(G.holds.values()) == ["true", "false"], list(G.holds.values())
assert any("move input given back (at the arrival)" in m for m in logged())
# Round 130 (idea 22): the welcome window, once the player stands at the arrival. Round 131 (the
# user): the seed's own settings. Here no goal, slot name or shuffles are sent, and no optional checks.
welcomes = lambda: list(G.welcomes.values())
assert welcomes() == ["Welcome to Archipelago!\n\n"
                      "Optional checks: none. Off: radar treasures, Aileen's forge, side quests, the Arena, the Chamber of Arms, merchant ships, shops.\n\n"
                      "You can check your settings and progress in the Archipelago menu."], welcomes()
assert any("welcome: shown" in m for m in logged())
assert not any("welcome: closed" in m for m in logged()), "the row keeps our text while the window is open"
G.welcomeOpen = False
tick(1)
assert any("welcome: closed; the borrowed row's message emptied" in m for m in logged())
# ffrap_welcome shows it again; a dialog already open makes it wait. With the slot name and goal.
inbox("player\tJones\ncfg\tgoal\ttablet_shards\t3\t20\ncfg\tpartymembers\t1\ncfg\tvisions\t0\n"
      "cfg\tkeyitems\t1\ncfg\tesperitems\t1\ncfg\tradar\t1\ncfg\tquests\t1\n")
G.welcomeBusy = 1
L.execute('commands["ffrap_welcome"]("ffrap_welcome", {})')
tick(1)
assert len(welcomes()) == 1, "another dialog was open: it waits"
tick(3)
assert welcomes()[-1] == ("Welcome to Archipelago, Jones!\n\nGoal: receive 20 Tablet Shards.\n\n"
                          "Shuffled: party members, key items, summons.\n\nIn their usual places: Visions.\n\n"
                          "Optional checks: radar treasures, side quests. Off: Aileen's forge, the Arena, the Chamber of Arms, merchant ships, shops.\n\n"
                          "You can check your settings and progress in the Archipelago menu."), welcomes()
# The last battle's goal names what the tower's top needs (a need of 0 is left out)
G.welcomeOpen = False
inbox("cfg\tgoal\tfinal_boss\t0\t0\ncfg\tfinalboss\t2\t6\t1\t12\t0\t0\ncfg\tforge\t1\ncfg\tarena\t2\ncfg\tespers\t1\ncfg\tesperitems\t0\n")
L.execute('commands["ffrap_welcome"]("ffrap_welcome", {})')
tick(2)
assert welcomes()[-1].startswith("Welcome to Archipelago, Jones!\n\nGoal: win the last battle at the top of the Crystal Tower.\n\n"
                                 "You need 6 party members and 12 Visions.\n\n"), welcomes()[-1]
assert ("Shuffled: party members, key items.\n\nIn their usual places: Visions, summons.\n\n") in welcomes()[-1], welcomes()[-1]
# Round 137: the options of rounds 135 and 136 are listed too
assert ("Optional checks: radar treasures, Aileen's forge, side quests, the Arena (ranks 1 to 2). "
        "Off: the Chamber of Arms, merchant ships, shops.\n\n") in welcomes()[-1], welcomes()[-1]
assert "skills" not in welcomes()[-1] and "Extras" not in welcomes()[-1], "nothing the client did not send"
G.welcomeOpen = False
# Round 220 (the user): the features since then: the airship and the Chocobo as items, the three skill
# shuffles, shops that do not restock, DeathLink and the music. `welcome` shows it after more cfg lines.
def welcome(*cfg):
    G.welcomeOpen = False
    inbox("".join("cfg\t" + "\t".join(line.split()) + "\n" for line in cfg))
    L.execute('commands["ffrap_welcome"]("ffrap_welcome", {})')
    tick(2)
    return welcomes()[-1]
text = welcome("skills 0", "awaken 0", "ranks 0", "airship 1", "chocobo 1", "deathlink 0")
assert "Shuffled: party members, key items.\n\n" in text, "starting with the airship and the Chocobo"
assert "In their usual places: Visions, summons, party skills, Vision awakenings, Mastery Ranks.\n\n" in text, text
assert "Extras" not in text, text
text = welcome("airship 0", "chocobo 0", "skills 1", "awaken 1", "ranks 1", "rankeach 0", "shops 1", "restock 0",
               "deathlink 1", "deathlink_mode doom")
assert "Shuffled: party members, key items, the airship, the Chocobo, party skills, Vision awakenings, Mastery Ranks.\n\n" in text, text
assert "side quests, the Arena (ranks 1 to 2), shops (no restock). Off:" in text, text
assert "\n\nExtras: DeathLink (Doom).\n\n" in text, text
# Chaos: a deal among the characters' own skills, then one with a skill from outside them (mixed chaos)
text = welcome("skills 2", "skilldeal 1001:401080=403090,1003:403090=401080", "awaken 2", "restock 1",
               "deathlink_mode hp", "deathlink_hp 45", "music_mode area", "music 4242")
assert "party skills (chaos), Vision awakenings (chaos), Mastery Ranks.\n\n" in text, text
assert "(ranks 1 to 2), shops. Off:" in text, text
assert "\n\nExtras: DeathLink (45% HP loss), shuffled music (every area).\n\nYou can check" in text, text
text = welcome("skilldeal 1001:401080=220010,1003:403090=401080", "ranks 2", "rankeach 1", "deathlink_mode death",
               "music_mode track")
assert ("party skills (mixed chaos), Vision awakenings (mixed chaos), Mastery Ranks (mixed chaos, each character).\n\n"
        in text), text
assert "Extras: DeathLink (death), shuffled music (per track).\n\n" in text, text
# The checks below go on with a seed without these
welcome("airship 1", "chocobo 1", "skills 0", "awaken 0", "ranks 0", "rankeach 0", "shops 0", "deathlink 0", "music 0")
G.welcomeOpen = False
# Round 109: far from the arrival (where the world map puts a new game): moved. Found below the
# arrival after it (its island not loaded yet): moved again, but only once more.
G.whereDist, G.sink = 28023, True
entry()
load(G, "SD_NS2", "7000")
tick(20)
assert G.moves == 2, G.moves
assert sum(1 for m in logged() if "newstart: after the move:" in m) == 2, logged()[-20:]
assert [g for g in grants() if g == "item200x1"] == ["item200x1", "item200x1"], "once per new game"
G.sink = False
# Round 115: the user walked 359 from the arrival after the move, and a second move froze the pawn.
# A player above the arrival's ground is not moved again, however far they walked.
WALKED = 359
G.whereDist, G.walk, G.moves, G.holds = 28023, WALKED, 0, L.table_from({})
entry()
load(G, "SD_NS115", "7000")
tick(20)
assert G.moves == 1, G.moves
assert list(G.holds.values()) == ["true", "false"], list(G.holds.values())
G.walk = None
# Round 150: on a slow load the pawn came 1 to 6 s after the arrival. The start looks again each
# tick, then moves the player once the pawn is there.
PAWN_LATE_TICKS, FAR = 6, 28023
G.whereDist, G.whereZ, G.moves, G.holds = None, None, 0, L.table_from({})
entry()
seen = len(logged())
load(G, "SD_NS150", "7000")
tick(PAWN_LATE_TICKS)
assert G.moves == 0 and list(G.holds.values()) == ["true"], (G.moves, list(G.holds.values()))
assert sum(1 for m in logged()[seen:] if "no player pawn yet" in m) == 1, logged()[seen:]
assert not any("left there" in m for m in logged()[seen:])
G.whereDist, G.whereZ = FAR, 65
tick(20)
assert G.moves == 1, G.moves
assert any("the player pawn came" in m for m in logged()[seen:]), logged()[seen:]
assert any("move input given back (at the arrival)" in m for m in logged()[seen:])
# No pawn by the hold's time limit: left where it is, with move input given back.
G.whereDist, G.whereZ, G.moves, G.holds = None, None, 0, L.table_from({})
entry()
seen = len(logged())
load(G, "SD_NS150b", "7000")
tick(30)
assert G.moves == 0 and list(G.holds.values()) == ["true", "false"], (G.moves, list(G.holds.values()))
assert sum(1 for m in logged()[seen:] if "left there" in m) == 1, logged()[seen:]
G.whereDist, G.whereZ = 0, 65
# Backing out: a set-up that is never used is put back when the title menu is used again
nsRestores = G.nsRestores
entry()
L.eval('hooks["/Script/mucha.CPP_VM_Title:ExecuteEntry"]')(None, L.eval(
    "(function() local p = { v = 2 }; function p:get() return self.v end; function p:set(x) self.v = x end; return p end)()"))
assert G.nsRestores == nsRestores + 1 and not G.armed, "a plain New Game after it is vanilla"
# Not used with no seed heard this run, or with no open world start
L.execute('commands["ffrap_newstart"]("ffrap_newstart", {"off"})')
entry()
assert len(list(G.prepares.values())) == 7, list(G.prepares.values())
assert "newstart\t0" in read("ap_state.txt")
# Rain matches the party's level only past the open start's story: in the prologue (a skip that
# never ran) the party is Archwitch Fina at 55
syncs = G.slotSyncs or 0
G.story = 1010
tick(30)
assert (G.slotSyncs or 0) == syncs, "no level sync in the vanilla story"
G.story = ARRIVAL_STORY
tick(30)
assert G.slotSyncs > syncs
print("new start: ok")

# Round 116: the client closed, ap_in.txt still held the last seed, and the entry started that
# seed's start. With no heartbeat, or one older than 10 s, the entry becomes Load Game and starts
# nothing; the label says to connect the client the next time the menu is made.
STALE_SECONDS = 60
L.execute('commands["ffrap_newstart"]("ffrap_newstart", {"on"})')
prepared = len(list(G.prepares.values()))
choice = L.eval("(function() local p = { v = 5 }; function p:get() return self.v end; function p:set(x) self.v = x end; return p end)()")
hook = L.eval('hooks["/Script/mucha.CPP_VM_Title:ExecuteEntry"]')
for beat in (None, int(time.time()) - STALE_SECONDS):
    heartbeat(beat)
    choice.v = 5
    hook(None, choice)
    assert choice.v == 1, choice.v
    assert len(list(G.prepares.values())) == prepared, "no start set up"
assert any("no new game without the client (the client was last heard" in m for m in logged())
G.ready = False
tick(7)
assert G.TITLE_LABEL == G.TITLE_LABEL_NO_CLIENT, G.TITLE_LABEL
L.execute('commands["ffrap_title"]("ffrap_title", {"refuse", "off"})')
choice.v = 5
hook(None, choice)
assert choice.v == 2 and len(list(G.prepares.values())) == prepared + 1, ("refusing off: a game with no client", logged()[-8:])
L.execute('commands["ffrap_title"]("ffrap_title", {"refuse"})')
heartbeat(int(time.time()))
tick(7)
assert G.TITLE_LABEL == G.TITLE_LABEL_LIVE, G.TITLE_LABEL
choice.v = 5
hook(None, choice)
assert choice.v == 2 and len(list(G.prepares.values())) == prepared + 2
# Round 117 probe: ffrap_visited writes a map's marks only with a word it knows
SIAN = 2170
L.eval("""function(G)
  G.markCalls = {}
  function G.MapMarks(m, known, visited)
    G.markCalls[#G.markCalls + 1] = m .. ":" .. tostring(known) .. ":" .. tostring(visited)
    return "map " .. m
  end
end""")(G)
for words in ([str(SIAN)], [str(SIAN), "unknown"], [str(SIAN), "restore"], [str(SIAN), "bogus"], ["x"]):
    L.eval('function(w) commands["ffrap_visited"]("ffrap_visited", w) end')(L.table(*words))
assert list(G.markCalls.values()) == [f"{SIAN}:nil:nil", f"{SIAN}:false:false", f"{SIAN}:true:true"], list(G.markCalls.values())
assert any(m.startswith(f"[FFRAP] visited: unknown: map {SIAN}") for m in logged())
G.ready = True
tick(3)
load(G, "SD_P0", "7000")
L.execute('commands["ffrap_newstart"]("ffrap_newstart", {"off"})')   # as the sections below expect
heartbeat()
print("no new game without the client: ok")

# 10. the item feed (0.11.2): one line per item in game; queued while the HUD is away; a long
# queue shows its last lines and how many more; off sends messages to the Toast again
def feed():
    return list(G.feed.values())

# 0.11.2: the "feed 1" that 0.9.0 wrote by itself does not switch the feed on after a restart
with open(path("ap_state.txt"), "a", encoding="utf-8", newline="\n") as f:
    f.write("feed\t1\n")
L, G = boot5("SD_RESTART", "0", {})
G.titleOk = True
tick = lambda n: [L.execute("tickFn()") for _ in range(n)]
tick(8)
hook = L.eval('hooks["/Script/mucha.CPP_VM_Title:ExecuteEntry"]')
L.execute("""p5 = { v = 5 }; function p5:get() return self.v end; function p5:set(x) self.v = x end""")
inbox("seed\tS10:0:1\n", "w")
tick(3)
G.story, G.slotOf = 1000, L.table_from({})
hook(None, L.eval("p5"))
L.execute("p5.v = 5")
hook(None, L.eval("p5"))
load(G, "SD_F1", "0")
# 0.11.2: on by default (it works since 0.9.5): a line per item
inbox("item\t0\titem\t300\t1\tPotion from Bob\nitem\t1\titem\t301\t1\tEther\n")
tick(3)
assert feed()[-2:] == ["Received Potion from Bob", "Received Ether"], feed()
L.execute('commands["ffrap_feed"]("ffrap_feed", {"test", "plain"})')
assert feed()[-3:] == ["Received Potion from Bob", "Sent Ether to Alice", "Received Rod of Focus"], feed()
inbox("item\t1\titem\t301\t1\tEther again\n")
# seven items arrive while the HUD is away (a battle, a loading screen)
G.feedReady = False
inbox("".join(f"item\t{i}\titem\t{400 + i}\t1\tItem{i}\n" for i in range(2, 9)))
tick(3)
n = len(feed())
G.feedReady = True
tick(1)
assert feed()[n:] == ["and 3 more", "Received Item5", "Received Item6", "Received Item7", "Received Item8"], feed()[n:]
# 0.11.2: once the feed has shown a line, messages wait for the HUD however long it is away
# (round 24: a chest pop-up held for 10 s sent its items to the Toast)
G.feedReady = False
toasts = len(list(G.toasts.values()))
n = len(feed())
inbox("item\t9\titem\t600\t1\tHi-Potion\n")
tick(30)
assert list(G.toasts.values())[toasts:] == [], "still waiting after 15 s"
G.feedReady = True
tick(1)
assert feed()[n:] == ["Received Hi-Potion"], feed()[n:]
# off: messages go to the Toast, with the old combined line
L.execute('commands["ffrap_feed"]("ffrap_feed", {"off"})')
assert "itemfeed\t0" in read("ap_state.txt")
toasts = len(list(G.toasts.values()))
inbox("item\t10\titem\t500\t1\tTent\n")
tick(3)
assert list(G.toasts.values())[toasts:] == ["Received Tent"], list(G.toasts.values())[toasts:]
L.execute('commands["ffrap_feed"]("ffrap_feed", {"on"})')
assert "itemfeed\t1" in read("ap_state.txt")
# Round 85: a save bound late in a seed brought 280 items, a feed line each. With more than ten
# waiting, the feed says so once, and once more when they are all in.
CATCH_UP_ITEMS = 14
n = len(feed())
inbox("".join(f"item\t{i}\titem\t{800 + i}\t1\tCatch{i}\n" for i in range(11, 11 + CATCH_UP_ITEMS)))
tick(12)
assert feed()[n:] == [f"Receiving {CATCH_UP_ITEMS} items from Archipelago", f"Received {CATCH_UP_ITEMS} items"], feed()[n:]
inbox(f"item\t{11 + CATCH_UP_ITEMS}\titem\t900\t1\tLast\n")
tick(3)
assert feed()[-1] == "Received Last", "one at a time again"
print("item feed: ok")

# 11. before the feed has shown anything in a run (it cannot find a HUD), the Toast takes messages
# after 10 s; a successful automatic skip and an Archipelago new game's link are only logged
L, G = boot5("SD_FRESH", "0", {})
tick = lambda k: [L.execute("tickFn()") for _ in range(k)]
G.feedReady = False
inbox("seed\tS11:0:1\n", "w")
tick(3)
G.story = 1000
load(G, "SD_FRESH2", "0")
inbox("item\t0\titem\t700\t1\tElixir\n")
tick(3)
assert list(G.toasts.values()) == [] or "Received Elixir" not in list(G.toasts.values())
tick(22)
assert any("Received Elixir" in t for t in G.toasts.values()), list(G.toasts.values())
print("feed fallback: ok")

# 12. the chest pop-up (0.11.2): a scouted chest's check makes the pop-up say what it held
import base64
def b64_scout(key, item, player, flags, own):
    raw = f"{key}\t{item}\t{player}\t{flags}\t{own}"
    return "scout\t" + base64.b64encode(raw.encode("utf-8")).decode("ascii") + "\n"

inbox("seed\tS12:0:1\n" + b64_scout("chest:3020:3", "Hookshot", "Alice", 1, 0) + b64_scout("chest:3020:2", "Tent", "Jones", 0, 1), "w")
L, G = boot5("SD_POP", "0", {})
tick = lambda k: [L.execute("tickFn()") for _ in range(k)]
G.story = 1000
G.chests = L.table()
tick(10)                                   # a new game, linked (no title entry here)
# these chests appear open with no closed sighting first: the save row agrees, as on a real opening
G.saveOpen = L.table_from({"2002:63": True, "2002:8": True, "2002:9": True, "2002:10": True})
G.popupReady = False                       # the pop-up comes up a moment after the check
G.chests = L.table_from({1: L.table_from({"uid": 3, "open": True, "rowMap": 3020, "rowId": 3, "uniqueId": 63,
                                          "typeId": 63, "itemId": 7, "itemNum": 4, "money": -1})})
tick(4)
assert "check\tchest:3020:3" in read("ap_out.txt"), read("ap_out.txt")
assert list(G.popups.values()) == [], "waits for the pop-up"
G.popupReady = True
tick(2)
assert list(G.popups.values()) == ["You found Alice's:\nHookshot"], list(G.popups.values())
# an own item; and a chest with no scout leaves the pop-up alone
G.chests = L.table_from({1: L.table_from({"uid": 2, "open": True, "rowMap": 3020, "rowId": 2, "uniqueId": 8,
                                          "typeId": 8, "itemId": 209, "itemNum": 3, "money": -1}),
                         2: L.table_from({"uid": 4, "open": True, "rowMap": 3020, "rowId": 4, "uniqueId": 9,
                                          "typeId": 9, "itemId": 1, "itemNum": 1, "money": -1})})
tick(6)
assert list(G.popups.values())[1:] == ["You found:\nTent"], list(G.popups.values())
assert G.restores > 0
# 0.11.2: the fast check: a pop-up that has just come up scans the chests at once and rewrites
# the pop-up in the same pass, with no regular tick in between
n = len(list(G.popups.values()))
inbox(b64_scout("chest:3020:5", "Longshot", "Rat2", 1, 0))
tick(1)
G.chests = L.table_from({1: L.table_from({"uid": 5, "open": True, "rowMap": 3020, "rowId": 5, "uniqueId": 10,
                                          "typeId": 10, "itemId": 1, "itemNum": 1, "money": -1})})
G.popupOpen = True
L.execute("fastFn()")
assert "check\tchest:3020:5" in read("ap_out.txt"), "reported by the fast check"
assert list(G.popups.values())[n:] == ["You found Rat2's:\nLongshot"], list(G.popups.values())[n:]
L.execute("fastFn()")                    # nothing new: nothing happens
assert len(list(G.popups.values())) == n + 1
# 0.11.2 (round 27): an older save reloaded; the chest is closed again, then opened again. Its
# check is already reported, but the pop-up still says what it held.
reported = read("ap_out.txt").count("check\tchest:3020:5")
G.chests = L.table_from({1: L.table_from({"uid": 5, "open": False, "rowMap": 3020, "rowId": 5, "uniqueId": 10,
                                          "typeId": 10, "itemId": 1, "itemNum": 1, "money": -1})})
tick(4)                                  # seen closed
G.chests = L.table_from({1: L.table_from({"uid": 5, "open": True, "rowMap": 3020, "rowId": 5, "uniqueId": 10,
                                          "typeId": 10, "itemId": 1, "itemNum": 1, "money": -1})})
G.popupOpen = True
L.execute("fastFn()")
assert read("ap_out.txt").count("check\tchest:3020:5") == reported, "not reported twice"
assert list(G.popups.values())[n + 1:] == ["You found Rat2's:\nLongshot"], list(G.popups.values())
# still open on later scans: no more pop-ups
tick(6)
assert len(list(G.popups.values())) == n + 2
# Round 47: a shiny's pop-up says what it held, as a chest's does, once it is seen picked up
inbox(f"scout\tshiny:{G.map}:77\tLongshot\tRat2\t1\t0\n")
tick(1)
G.chests = L.table()
G.shinies = L.table_from({1: L.table_from({"uid": 77, "open": False, "itemId": -1, "itemNum": 1, "money": 1})})
tick(4)
n = len(list(G.popups.values()))
G.shinies = L.table_from({1: L.table_from({"uid": 77, "open": True, "itemId": -1, "itemNum": 1, "money": 1})})
G.popupOpen = True
L.execute("fastFn()")
assert f"check\tshiny:{G.map}:77" in read("ap_out.txt"), "reported by the fast check"
assert list(G.popups.values())[n:] == ["You found Rat2's:\nLongshot"], list(G.popups.values())[n:]
G.shinies = L.table()
# Round 63: in Felicitas the live shard read id 1, and the save had the level's id 8. A scouted
# shiny on the map is asked of the save by its own id, and one the seed does not hold is not.
FELICITAS, SHARD_UID, LIVE_UID, NOT_A_LOCATION = 2040, 8, 1, 9
SHARD_8_PLACE = (-2733, -3948)                 # data/game/field_items.tsv
inbox(f"scout\tshiny:{FELICITAS}:{SHARD_UID}\tLongshot\tRat2\t1\t0\n")
tick(1)
G.map = FELICITAS
# the player stands by the shard (round 79: a location is sent only with the player near it)
L.execute(f"package.loaded.game.PlayerPose = function() return {{ x = {SHARD_8_PLACE[0] + 100}, y = {SHARD_8_PLACE[1]}, z = 0 }} end")
G.shinies = L.table_from({1: L.table_from({"uid": LIVE_UID, "open": False, "itemId": -1, "itemNum": 1, "money": 1})})
tick(4)
assert f"check\tshiny:{FELICITAS}:{SHARD_UID}" not in read("ap_out.txt"), "not before the save says so"
G.saveOpen[f"{FELICITAS}:{SHARD_UID}"] = True
G.saveOpen[f"{FELICITAS}:{NOT_A_LOCATION}"] = True
tick(4)
out = read("ap_out.txt")
assert out.count(f"check\tshiny:{FELICITAS}:{SHARD_UID}\n") == 1, out
assert f"shiny:{FELICITAS}:{NOT_A_LOCATION}" not in out
G.shinies = L.table()
# Round 72: a live shiny is known by where it stands. Zoldaad Castle's shard 11, taken, came
# back on a later visit reading id 10 and open (round 71), so 10 was sent with nothing picked up.
ZOLDAAD_CASTLE, SHARD_10_PLACE, SHARD_11_PLACE = 3160, (29089, -1073), (30460, 3846)
inbox(f"scout\tshiny:{ZOLDAAD_CASTLE}:10\tLongshot\tRat2\t1\t0\n"
      f"scout\tshiny:{ZOLDAAD_CASTLE}:11\tLongshot\tRat2\t1\t0\n")
G.map = ZOLDAAD_CASTLE
L.execute(f"package.loaded.game.PlayerPose = function() return {{ x = {SHARD_11_PLACE[0]}, y = {SHARD_11_PLACE[1] + 200}, z = 0 }} end")
tick(2)
G.saveOpen[f"{ZOLDAAD_CASTLE}:11"] = True        # taken on the earlier visit
G.shinies = L.table_from({1: L.table_from({"uid": 10, "open": True, "itemId": 25004, "itemNum": 1, "money": -1,
                                            "x": SHARD_11_PLACE[0] + 20, "y": SHARD_11_PLACE[1] - 30})})
tick(10)
out = read("ap_out.txt")
assert f"check\tshiny:{ZOLDAAD_CASTLE}:11\n" in out and f"shiny:{ZOLDAAD_CASTLE}:10" not in out, out[-300:]
# one far from any level shiny keeps the id it reads
G.shinies = L.table_from({1: L.table_from({"uid": 10, "open": False, "itemId": 25004, "itemNum": 1, "money": -1,
                                            "x": SHARD_10_PLACE[0] + 5000, "y": SHARD_10_PLACE[1]})})
tick(2)
G.shinies = L.table()
# Round 78: checks went out with nothing picked up. The Colosseum's shard (map 2016, uid 2) read
# taken on arrival, and world-map shinies a continent away each time a player boarded the airship.
# A chest or shiny read as taken is sent only with the player near it (round 79).
COLOSSEUM, COLOSSEUM_SHARD = 2016, (25789, -10567)
COLOSSEUM_DOOR = (28000, -2000)                # far from the shard
NEAR = 300
inbox(f"scout\tshiny:{COLOSSEUM}:2\tLongshot\tRat2\t1\t0\n"
      f"scout\tchest:3020:9\tLongshot\tRat2\t1\t0\n")
G.map = COLOSSEUM
L.execute(f"local G = package.loaded.game; G.px, G.py = {COLOSSEUM_DOOR[0]}, {COLOSSEUM_DOOR[1]}; "
          "function G.PlayerPose() return { x = G.px, y = G.py, z = 0 } end")
L.execute("logged = {}; print = function(s) logged[#logged + 1] = tostring(s) end")
G.shinies = L.table_from({1: L.table_from({"uid": 2, "open": True, "itemId": 25004, "itemNum": 1, "money": -1,
                                           "x": COLOSSEUM_SHARD[0], "y": COLOSSEUM_SHARD[1]})})
G.chests = L.table_from({1: L.table_from({"uid": 9, "open": True, "rowMap": 3020, "rowId": 9, "uniqueId": 30,
                                          "itemId": 7, "itemNum": 1, "money": -1, "x": 0, "y": 0})})
tick(10)
out = read("ap_out.txt")
assert f"shiny:{COLOSSEUM}:2" not in out and "chest:3020:9" not in out, out[-200:]
# Round 99: in Waterfall Way two chests nobody opened read open on arrival. One read taken with no
# closed sighting on this visit and no save row saying so is held, whatever the distance. Logged
# once per visit, a scan's together, a chest with what IsOpenTreasureBox says (round 65's fallback).
held = [s for s in L.eval("logged").values() if "never seen closed" in s]
assert len(held) == 1 and "2 locations read as taken but never seen closed" in held[0], held
assert f"shiny:{COLOSSEUM}:2 reads taken (live open, save row false)" in held[0], held
assert "chest:3020:9 reads taken (live open, save row false, IsOpenTreasureBox false)" in held[0], held
# the save row alone, for a scouted shiny that is not loaded, is held while the player is far
G.shinies = L.table()
G.saveOpen[f"{COLOSSEUM}:2"] = True
tick(4)
assert f"shiny:{COLOSSEUM}:2" not in read("ap_out.txt")
far = [s for s in L.eval("logged").values() if "not sent until the player is near it" in s]
assert len(far) == 1 and f"shiny:{COLOSSEUM}:2 reads taken (save row only)" in far[0], far
# the pawn cannot be read: still held
L.execute("package.loaded.game.PlayerPose = function() return nil end")
tick(4)
assert f"shiny:{COLOSSEUM}:2" not in read("ap_out.txt")
# the player walks up to it: sent, and the log says what read it as taken
L.execute(f"local G = package.loaded.game; G.px, G.py = {COLOSSEUM_SHARD[0] + NEAR}, {COLOSSEUM_SHARD[1]}; "
          "function G.PlayerPose() return { x = G.px, y = G.py, z = 0 } end")
tick(2)
assert f"check\tshiny:{COLOSSEUM}:2\n" in read("ap_out.txt")
sent = [s for s in L.eval("logged").values() if f"check shiny:{COLOSSEUM}:2" in s]
assert sent and "(save row only, 300 from the player)" in sent[0], sent
# the player at the chest, which still has no save row: held
L.execute(f"local G = package.loaded.game; G.px, G.py = {NEAR}, 0")
tick(2)
assert "chest:3020:9" not in read("ap_out.txt")
# the player opens it, and the game writes its row: sent, with its pop-up
popups = len(list(G.popups.values()))
G.saveOpen[f"{COLOSSEUM}:30"] = True
tick(2)
assert "check\tchest:3020:9\n" in read("ap_out.txt")
assert list(G.popups.values())[popups:] == ["You found Rat2's:\nLongshot"], list(G.popups.values())
# Round 99: a chest opened on another computer reads open on arrival with its save row. It is
# sent again (the server knows it already), with no pop-up: the last such one's text went into
# the next chest the player opened.
inbox(f"scout\tchest:3020:11\tTent\tRat2\t0\t0\n")
G.saveOpen[f"{COLOSSEUM}:31"] = True
G.chests = L.table_from({1: L.table_from({"uid": 11, "open": True, "rowMap": 3020, "rowId": 11, "uniqueId": 31,
                                          "itemId": 7, "itemNum": 1, "money": -1, "x": NEAR + 500, "y": 0})})
tick(2)
assert "check\tchest:3020:11\n" in read("ap_out.txt")
assert list(G.popups.values())[popups + 1:] == [], list(G.popups.values())
G.chests, G.shinies = L.table(), L.table()
for uid in (2, 30, 31):
    G.saveOpen[f"{COLOSSEUM}:{uid}"] = None
print("chest pop-up: ok")
# Round 168 (the user, idea 69): the update's compensation spot is hidden on a seed's save, each
# tick it shows again.
COMPENSATION_UID = 5
G.shinies = L.table_from({1: L.table_from({"uid": COMPENSATION_UID, "open": False, "itemId": -1, "itemNum": 1,
                                           "money": -1, "visible": "{IsCompensationItem}", "x": 0, "y": 0})})
tick(2)
hidden = [s for s in L.eval("logged").values() if "compensation spot" in s]
assert hidden and f"colosseum: the update's compensation spot (uid {COMPENSATION_UID}) hidden" in hidden[0], hidden
G.shinies = L.table()
print("colosseum compensation spot: ok")

# 13. experimental gate and custom key-item probe (0.11.3): works standalone even on unlinked saves
L, G = boot5("SD_GATE", "900", {"900": 6})
tick = lambda k: [L.execute("tickFn()") for _ in range(k)]
tick(6)                                    # settled on an unlinked save
L.execute('commands["ffrap_gate"]("ffrap_gate", {"spawn", "combo", "220"})')
assert G.gate is not None and G.gate.locked is True
assert list(G.feed.values())[-1] == "Gate: spawned combo"

# custom item injection + grant
G.gateHeld = 0
G.GrantItem = L.eval("function(g) return function(id, n) g.gateHeld = (g.gateHeld or 0) + n; g.log[#g.log+1] = 'item'..id..'x'..n; return 'ok', 'held -> '..g.gateHeld end end")(G)
L.execute('commands["ffrap_gate"]("ffrap_gate", {"item"})')
assert list(G.injectedItems.values()) == [29901] and G.gateHeld == 1
assert list(G.log.values())[-1] == "item29901x1"

# bind requirement (3 Bridge Crests): currently 1/3, so locked
L.execute('commands["ffrap_gate"]("ffrap_gate", {"require", "item", "29901", "3"})')
assert G.gate.locked is True
assert list(G.feed.values())[-1] == "Gate: locked, need Bridge Crest (1/3)"

# walk into the locked gate: shows proximity hint once, does not repeat while standing close,
# re-arms after stepping back and waiting 3 s
G.gate.dist = 120
n_feed = len(list(G.feed.values()))
tick(1)
assert list(G.feed.values())[n_feed:] == ["Gate locked: need Bridge Crest (1/3)"]
tick(10)
assert len(list(G.feed.values())) == n_feed + 1, "no spam while standing at the gate"
G.gate.dist = 230
tick(7)                                    # > 3 s later, player backed away
G.gate.dist = 110
tick(1)
assert list(G.feed.values())[-1] == "Gate locked: need Bridge Crest (1/3)"

# collect the remaining 2 Bridge Crests: gate unlocks automatically on next tick
L.execute('commands["ffrap_gate"]("ffrap_gate", {"item", "29901", "2"})')
assert G.gateHeld == 3
tick(1)
assert G.gate.locked is False
assert list(G.feed.values())[-1] == "Gate unlocked! (Bridge Crest (3/3))"

# manual lock clears auto-requirement so it stays locked across ticks; status and clear work
L.execute('commands["ffrap_gate"]("ffrap_gate", {"lock"})')
tick(3)
assert G.gate.locked is True
L.execute('commands["ffrap_gate"]("ffrap_gate", {"status"})')
assert list(G.feed.values())[-1].startswith("Gate (combo): locked")
L.execute('commands["ffrap_gate"]("ffrap_gate", {"clear"})')
assert G.gate is None and list(G.feed.values())[-1] == "Gate cleared (2 actor(s) removed)"
print("gate probe: ok")

# 14. 0.12.0: a vision that cannot go in yet (the save owns none) waits aside; the items after
# it are applied, and it goes in once it can. After a reload it is tried again.
for name in ("ap_in.txt", "ap_out.txt", "ap_state.txt", "seen.tsv"):
    if os.path.exists(path(name)):
        os.remove(path(name))
open(path("ap_in.txt"), "w", encoding="utf-8", newline="\n").write(
    "seed\tS9:1\n"
    "item\t0\tvision\t13100\t1\tWarrior of Light\n"
    "item\t1\titem\t1\t1\tPotion\n"
    "item\t2\tunit\t1004\t1\tLid\n")
L, G = boot()
L.globals().G = G
L.execute(r"""
G.owned, G.visionReady = {}, false
function G.UnlockVision(id)
  if G.owned[id] then return "ok", "already owned" end
  if not G.visionReady then return "wait", "the save owns no vision yet" end
  G.owned[id] = true
  G.log[#G.log + 1] = "vision" .. id
  return "ok", "visionList 2 -> 3"
end
function G.GrantItem(id, n) G.log[#G.log + 1] = "item" .. id .. "x" .. n return "ok", "" end
function G.AddUnit(id) G.log[#G.log + 1] = "unit" .. id return "ok", "" end
""")
G.chests = L.table()
G.shinies = L.table()
tick = lambda n: [L.execute("tickFn()") for _ in range(n)]
tick(6)
assert list(G.log.values()) == ["item1x1", "unit1004"], list(G.log.values())
L.execute("G.visionReady = true")
tick(1)
assert list(G.log.values()) == ["item1x1", "unit1004", "vision13100"], list(G.log.values())
tick(2)
assert list(G.log.values()).count("vision13100") == 1, "an unlocked vision is not granted again"
# the game saves to slot 1 (holding all three), then that slot is loaded into a game that lacks
# the vision: the slot's count stands, and the vision alone is tried again
L.execute("G.saveTicks = '5'; G.slotOf['5'] = 1")
tick(2)
L.execute("G.owned = {}; G.saveObj = 'SD_2'")
tick(3)
assert list(G.log.values()).count("vision13100") == 2, list(G.log.values())
assert list(G.log.values()).count("item1x1") == 1
print("waiting vision: ok")

# 15. 0.14.0: ffrap_scale's options (at, hp, power, boss, follow), and follow moving the band when
# the party's level changes, on the field only. 0.15.0: attack and magic apart, party mode's
# defaults (range 2, at 80), and scale.txt. With no seed: round 85 turns ffrap_scale off on a save
# not linked to one.
if os.path.exists(path("ap_state.txt")):
    os.remove(path("ap_state.txt"))
L, G = boot()
L.globals().G = G
L.execute("""
G.scaleCalls, G.partyLv, G.onField = {}, 40, true
function G.PartyLevel() return G.partyLv, "1001:" .. G.partyLv end
function G.LevelBand(lv, range, at, above)
  local c = math.max(1, math.floor(lv * (at or 100) / 100 + 0.5))
  return c - range, c + (above or range), c
end
function G.OnField() return G.onField end
G.check = { 0, 0, nil, false }
function G.ScaleCheck() return G.check[1], G.check[2], G.check[3], G.check[4] end
function G.UnitRows(w) G.shown = w; return { "table T@1", "  298 Metal Gigantuar: level 45" } end
function G.EnemyBattleStats() return { "in battle: Lux: Divine 214" } end
logged = {}
print = function(s) logged[#logged + 1] = tostring(s) end
function G.ScaleEnemies(mode, a, b, boss, knobs)
  G.scaleCalls[#G.scaleCalls + 1] = string.format("%s %s %s %s hp%d atk%d mag%d", mode, tostring(a), tostring(b),
    tostring(boss), knobs.hp, knobs.attack, knobs.magic)
  return 3, "sample", { "1\tSoldier\tlevel 30 -> 3", "2\tBat\tlevel 1 -> 3" }, G.gameChanged
end
""")
calls = lambda: list(G.scaleCalls.values())
L.execute('commands["ffrap_scale"]("ffrap_scale", {"party", "5", "at", "80", "hp", "70", "boss"})')
assert calls() == ["clamp 27 37 true hp70 atk100 mag100"], calls()
L.execute('commands["ffrap_scale"]("ffrap_scale", {"30", "power", "90"})')
assert calls()[-1] == "fixed 30 nil false hp100 atk90 mag90", calls()
# attack and magic on their own; either one wins over power, in any order
L.execute('commands["ffrap_scale"]("ffrap_scale", {"30", "attack", "60", "power", "80"})')
assert calls()[-1] == "fixed 30 nil false hp100 atk60 mag80", calls()
L.execute('commands["ffrap_scale"]("ffrap_scale", {"30", "magic", "120"})')
assert calls()[-1] == "fixed 30 nil false hp100 atk100 mag120", calls()
L.execute('commands["ffrap_scale"]("ffrap_scale", {"20", "10"})')
assert calls()[-1] == "clamp 10 20 false hp100 atk100 mag100", calls()
L.execute('commands["ffrap_scale"]("ffrap_scale", {"off"})')
assert calls()[-1] == "off nil nil false hp100 atk100 mag100", calls()
L.execute('commands["ffrap_scale"]("ffrap_scale", {"what"})')
assert len(calls()) == 6, "a bad command changes nothing"
# party alone: range 2 around 80% of the party's level (40 -> 32)
L.execute('commands["ffrap_scale"]("ffrap_scale", {"party"})')
assert calls()[-1] == "clamp 30 34 false hp100 atk100 mag100", calls()
# the changed rows went to scale.txt, under a header line
txt = read("scale.txt").splitlines()
assert txt[0].startswith("-- ffrap_scale clamp 30 34") and txt[1] == "1\tSoldier\tlevel 30 -> 3" and len(txt) == 3, txt
# follow: nothing while the level stands; a new band when it changes; nothing in a battle
L.execute('commands["ffrap_scale"]("ffrap_scale", {"party", "3", "at", "50", "follow"})')
assert calls()[-1] == "clamp 17 23 false hp100 atk100 mag100", calls()
tick = lambda n: [L.execute("tickFn()") for _ in range(n)]
tick(20)
assert len(calls()) == 8, calls()
L.execute("G.partyLv = 42; G.onField = false")
tick(20)
assert len(calls()) == 8, "not off the field"
L.execute("G.onField = true")
tick(20)
assert calls()[-1] == "clamp 18 24 false hp100 atk100 mag100" and len(calls()) == 9, calls()
# 0.15.1: ffrap_scale alone says what is in force; the notice names the band
logs = lambda: list(L.globals().logged.values())
assert any("rescaled to party level 40: levels 17 to 23" in l for l in logs()), logs()
L.execute('commands["ffrap_scale"]("ffrap_scale", {})')
assert len(calls()) == 9, "the status changes nothing"
assert any("scale: levels 18 to 24, follow on (party level 42); table check: 0 rows, 0 differ" in l for l in logs()), logs()
# show: one enemy's rows, by name or id
L.execute('commands["ffrap_scale"]("ffrap_scale", {"show", "metal", "gigantuar"})')
assert G.shown == "metal gigantuar" and any("298 Metal Gigantuar: level 45" in l for l in logs()), logs()
assert any("in battle: Lux: Divine 214" in l for l in logs()), "in a battle, the live stats too"
# the table no longer holds what we wrote: logged and written again, on the field only
L.execute('G.check = { 300, 12, "Metal Gigantuar (298): level 52, wrote 20", false }')
L.execute("G.onField = false")
tick(40)
assert len(calls()) == 9, "nothing off the field"
L.execute("G.onField = true")
tick(20)
assert len(calls()) == 10 and calls()[-1] == "clamp 18 24 false hp100 atk100 mag100", calls()
assert any("the table changed under us: 12 of 300 rows differ (Metal Gigantuar (298): level 52, wrote 20)" in l
           for l in logs()), logs()
L.execute("G.gameChanged = 12")
L.execute('commands["ffrap_scale"]("ffrap_scale", {"party", "3", "at", "50", "follow"})')
assert any("something else had changed 12 rows since our last write" in l for l in logs()), logs()
L.execute("G.gameChanged = nil")
L.execute('G.check = { 300, 0, nil, false }')
# a plain ffrap_scale turns follow off
L.execute('commands["ffrap_scale"]("ffrap_scale", {"off"})')
L.execute("G.partyLv = 60")
tick(20)
assert calls()[-1] == "off nil nil false hp100 atk100 mag100" and len(calls()) == 12, calls()
L.execute('commands["ffrap_scale"]("ffrap_scale", {})')
assert any("no rescale in force" in l for l in logs()), logs()
# off: the check does not run, so nothing is written again
L.execute('G.check = { 300, 12, "x", true }')
tick(40)
assert len(calls()) == 12, calls()
# a fixed level keeps its own text, and is written again as it was
L.execute('commands["ffrap_scale"]("ffrap_scale", {"30"})')
assert any("rescaled, every enemy at level 30" in l for l in logs()), logs()
tick(20)
assert calls()[-1] == "fixed 30 nil false hp100 atk100 mag100" and len(calls()) == 14, calls()
L.execute('G.check = { 300, 0, nil, false }')
print("scale options and follow: ok")

# 16. 0.15.0: ffrap_noland's commands reach game.lua with the right arguments
L, G = boot(CAPTURE)
L.globals().G = G
L.execute("""
G.nl = {}
local box = { name = "BOX", x = 1, y = 2, z = 3, ex = 4, ey = 5, ez = 6, yaw = 0, cond = "c" }
function G.NoLandLine(b) return b.name end
function G.NoLandLock(which, on) G.nl[#G.nl + 1] = "lock " .. which .. " " .. tostring(on) return { box } end
function G.NoLandCollision(b) return "collision of " .. b.name end
function G.NoLandRefresh() G.nl[#G.nl + 1] = "refresh" return 1, 2, 1 end
function G.NoLandHere() G.nl[#G.nl + 1] = "here" return { box }, { x = 1, y = 2, z = 3 } end
function G.NoLandShow(on, w) G.nl[#G.nl + 1] = "show " .. tostring(on) .. " " .. tostring(w) return 7 end
function G.NoLandSpawn(half, top) G.nl[#G.nl + 1] = "spawn " .. tostring(half) .. " " .. tostring(top) return box end
function G.GroundUnder()
  return { { name = "BP_MapNonLandingArea_C_1", z = 370, box = true }, { name = "Landscape_1", z = 50, box = false } }
end
function G.NoLandOff() G.nl[#G.nl + 1] = "off" return 2 end
function G.NoLandChannel(ch, r) G.nl[#G.nl + 1] = "channel " .. ch .. " " .. r return 1 end
""")
for args in ('{"lock", "Pharm"}', '{"unlock", "mysidia"}', '{"here"}', '{"show", "30"}', '{"hide"}', '{"spawn"}',
             '{"spawn", "3000", "2500"}', '{"channel", "3", "0"}', '{"channel", "3", "7"}', '{"refresh"}', '{"off"}'):
    L.execute('commands["ffrap_noland"]("ffrap_noland", %s)' % args)
assert list(G.nl.values()) == ["lock pharm true", "lock mysidia false", "here", "show true 30", "show false nil",
                               "spawn 2000 nil", "spawn 3000 2500", "channel 3 0", "refresh", "off"], list(G.nl.values())
# 0.17.0: `here` logs what a trace straight down meets, and names the ground's height
logged = list(L.globals().logged.values())
assert any("trace down hit BP_MapNonLandingArea_C_1 (a no-landing box) at z 370" in s for s in logged), logged
assert any("trace down hit Landscape_1 at z 50" in s for s in logged)
assert any("Under 1 no-landing boxes: BOX; ground at z 50" in s for s in logged)
print("noland commands: ok")

# 17. 0.15.2 (round 33): the FFR Randomizer mod next to this one undoes our chest blanks and enemy
# rescale every 3 seconds. Its enabled.txt, or a "FFRRandomizer : 1" line in mods.txt, turns it on.
# The warning is logged at start and shown once, on the first save load.
WARNING = "FFR Randomizer is on"
randomizer = os.path.join(MODS, "FFRRandomizer")
os.makedirs(randomizer)


def warnings_after_two_loads():
    L, G = boot(CAPTURE)
    at_start = sum(WARNING in s for s in L.globals().logged.values())
    L.execute("tickFn()")
    G.ready = False
    L.execute("tickFn()")
    G.ready = True
    L.execute("tickFn()")
    return at_start, sum(WARNING in s for s in L.globals().logged.values())


assert warnings_after_two_loads() == (0, 0)
open(os.path.join(randomizer, "enabled.txt"), "w").close()
assert warnings_after_two_loads() == (1, 2)          # the start line, then one notice
os.remove(os.path.join(randomizer, "enabled.txt"))
open(os.path.join(MODS, "mods.txt"), "w").write("Keybinds : 1\nFFRRandomizer : 0\n")
assert warnings_after_two_loads() == (0, 0)
open(os.path.join(MODS, "mods.txt"), "w").write("Keybinds : 1\nFFRRandomizer : 1\n")
assert warnings_after_two_loads() == (1, 2)
os.remove(os.path.join(MODS, "mods.txt"))
print("randomizer warning: ok")

# 18. 0.16.0: ffrap_openstart on makes the prologue skip go to the open world start (story 7090,
# the Crystal Tower). Off by default; the switch is kept in ap_state.txt; `at` moves the arrival.
OPEN_MAP, SHRINE_MAP = 3280, 3001
L, G = boot()
G.story = 1005
load(G, "SD_OPEN", "0")
L.execute('commands["ffrap_skip"]("ffrap_skip", {"0"})')
assert G.skipOpen is False and G.reloadMap == SHRINE_MAP, (G.skipOpen, G.reloadMap)
L.execute('commands["ffrap_openstart"]("ffrap_openstart", {"on"})')
assert "openstart\t1\n" in read("ap_state.txt"), read("ap_state.txt")
L.execute('commands["ffrap_openstart"]("ffrap_openstart", {"at", "100", "-200", "300.5"})')
assert (G.OPEN_START.x, G.OPEN_START.y, G.OPEN_START.z) == (100, -200, 300.5)
L.execute('commands["ffrap_openstart"]("ffrap_openstart", {"at", "100"})')
assert G.OPEN_START.x == 100, "a short `at` changes nothing"
L, G = boot()                                     # the switch survives a restart
G.story = 1005
load(G, "SD_OPEN2", "0")
L.execute('commands["ffrap_skip"]("ffrap_skip", {"0"})')
assert G.skipOpen is True and G.reloadMap == OPEN_MAP, (G.skipOpen, G.reloadMap)
L.execute('commands["ffrap_openstart"]("ffrap_openstart", {"off"})')
assert "openstart\t0\n" in read("ap_state.txt")

# 0.16.1 (round 35: the switch was off and the log did not say so): an Archipelago new game logs
# whether it is on. `now` writes the open world start into the loaded save, saves it to its slot
# and reloads at the Crystal Tower; with no save loaded it does nothing.
L, G = boot(CAPTURE)
G.titleOk = True
L.execute("tickFn()")                             # the first tick adds the entry and hooks the choice
L.execute("""param = { v = 5 }; function param:get() return self.v end; function param:set(x) self.v = x end""")
L.execute('hooks["/Script/mucha.CPP_VM_Title:ExecuteEntry"](nil, param)')
assert any("open world start is off" in s for s in L.globals().logged.values())
G.ready = False
L.execute('commands["ffrap_openstart"]("ffrap_openstart", {"now"})')
assert G.openStarts == 0, "no save loaded"
G.story = 1030
G.slotOf = L.table_from({"800": 0})               # the skipped save, in slot 0
load(G, "SD_OPEN3", "800")
reloads = len(list(G.reloads.values()))
L.execute('commands["ffrap_openstart"]("ffrap_openstart", {"now"})')
assert G.openStarts == 1 and G.reloadMap == OPEN_MAP, (G.openStarts, G.reloadMap)
assert list(G.reloads.values())[reloads:] == [0], list(G.reloads.values())
L.execute('commands["ffrap_openstart"]("ffrap_openstart", {"now", "4"})')
assert list(G.reloads.values())[-1] == 4, "an explicit slot"
# 0.18.0: `air` chooses the world-map arrival for this run; the reload then expects map 1000
L.execute('commands["ffrap_openstart"]("ffrap_openstart", {"air"})')
assert any("Open world start is off (air): story 8000, map 1000" in s for s in L.globals().logged.values())
L.execute('commands["ffrap_openstart"]("ffrap_openstart", {"now"})')
assert G.reloadMap == 1000, G.reloadMap
# Round 37: `air` was lost at a restart and the next start came up at the dock. A choice is kept
# under its own key, and a game with no choice writes no key
assert "openarrival\tair\n" in read("ap_state.txt"), read("ap_state.txt")
L, G = boot()
assert G.OPEN_START.name == "air", G.OPEN_START.name
# ffrap_chats shows the state; `done` marks them and says so in the log
G.ready = True
L.execute('commands["ffrap_chats"]("ffrap_chats", {})')
assert (G.chatsMarked or 0) == 0
L.execute('commands["ffrap_chats"]("ffrap_chats", {"done"})')
assert G.chatsMarked == 1
L.execute('commands["ffrap_visions"]("ffrap_visions", {})')
# Round 40: the continent locks. Off by default and writing no key; on keeps them in step, and
# the switch survives a restart. Off clears the boxes.
assert "continentlocks" not in read("ap_state.txt"), read("ap_state.txt")
L.execute('commands["ffrap_lock"]("ffrap_lock", {"on"})')
assert "continentlocks\t1\n" in read("ap_state.txt"), read("ap_state.txt")
L.execute('commands["ffrap_lock"]("ffrap_lock", {"open", "pharm"})')
assert G.lockOpens.pharm is True
L.execute('commands["ffrap_lock"]("ffrap_lock", {"close", "narnia"})')
assert G.lockOpens.narnia is None, "a bad name changes nothing"
L.execute('commands["ffrap_lock"]("ffrap_lock", {"off"})')
assert G.lockCleared is True and "continentlocks\t0\n" in read("ap_state.txt"), read("ap_state.txt")
# Round 44: the seed decides the start: open world, locks and party, until a command says otherwise
open(path("ap_in.txt"), "w", encoding="utf-8", newline="\n").write("seed\tS:0:1\ncfg\topenworld\t1\ncfg\tparty\t1007,1006\n")
L, G = boot()
L.execute("tickFn()")
G.story = 1005
load(G, "SD_SEED", "0")
L.execute('commands["ffrap_skip"]("ffrap_skip", {"0"})')
assert G.skipOpen is True and list(G.skipParty.values()) == [1007, 1006], (G.skipOpen, G.skipParty)
L.execute("worldParam = { get = function() return 'the world' end }")
G.hookPlace = None
L.execute("loadMapHook(nil, worldParam)")
assert G.hookPlace is True, "the seed turns the locks on, even over an old saved off"
L.execute('commands["ffrap_lock"]("ffrap_lock", {"off"})')
L.execute("loadMapHook(nil, worldParam)")
assert G.hookPlace is False, "an explicit off wins"
# Round 77: after a map load, ap_trace.txt names each step of the loops, so a crash shows whether
# this mod's loop was running and where. Round 79: it runs all the time, and starts again after
# TRACE_LINES lines so it stays small.
trace = read("ap_trace.txt").splitlines()
assert trace[0].endswith("map load"), trace
L.execute("tickFn()")
trace = read("ap_trace.txt").splitlines()
steps = [line.split(" ", 3)[3] for line in trace[1:]]
assert steps[0] == "tick" and steps[-1] == "tick done" and "items" in steps and "loot" in steps, steps
TRACE_LINES = int(re.search(r"state.TRACE_LINES, state.traceLines, state.traceFile = (\d+)",
                            open(os.path.join(SRC, "Scripts", "main.lua"), encoding="utf-8").read()).group(1))
lines_per_tick = len(trace)
for _ in range(2 * TRACE_LINES // lines_per_tick):
    L.execute("tickFn()")
trace = read("ap_trace.txt").splitlines()
assert trace[-1].endswith("tick done") and len(trace) <= TRACE_LINES, ("still tracing, and started again", len(trace))
L.execute('commands["ffrap_lock"]("ffrap_lock", {"on"})')
assert "continentlocks\t1\n" in read("ap_state.txt")
open(path("ap_in.txt"), "w", encoding="utf-8", newline="\n").close()
L, G = boot()
L.execute("worldParam = { get = function() return 'the world' end }")
L.execute('commands["ffrap_lock"]("ffrap_lock", {"off"})')
# Round 46: with the seed's cfg, crystals are patched once per save and report by their flag, and
# shinies are blanked
open(path("ap_in.txt"), "w", encoding="utf-8", newline="\n").write("seed\tS:0:1\ncfg\topenworld\t1\ncfg\tshards\t1\ncfg\tcrystals\t1\n")
L, G = boot()
L.execute("tickFn()")
G.story = 8000
load(G, "SD_CRYSTAL", "0")
L.execute('commands["ffrap_bind"]("ffrap_bind", {})')
L.globals().G = G
L.execute("G.shinies = { { uid = 1, itemId = 5, money = -1, open = false } }")
L.execute("for i = 1, 6 do tickFn() end")
assert G.crystalPatches == 1, G.crystalPatches
assert "check\tcrystal:10200" not in read("ap_out.txt")
assert G.blanked >= 1, "a shiny is blanked"
L.execute("local old = G.GetFlag; G.GetFlag = function(i) if i == 1000 then return true end return old and old(i) end")
L.execute("for i = 1, 4 do tickFn() end")
assert read("ap_out.txt").count("check\tcrystal:10200\n") == 1, read("ap_out.txt")
open(path("ap_in.txt"), "w", encoding="utf-8", newline="\n").close()
# Round 44: in a seed, a member received in the open world joins at the party's level; one
# received before the skip, or already in the party, is left alone
open(path("ap_in.txt"), "w", encoding="utf-8", newline="\n").write("seed\tS:0:1\ncfg\topenworld\t1\n")
L, G = boot()
L.execute("tickFn()")
G.story = 8000
load(G, "SD_LEVEL", "0")
L.execute('commands["ffrap_grant"]("ffrap_grant", {"unit", "1007"})')
assert G.leveled.id == 1007 and G.leveled.level == 7, G.leveled
G.leveled = None
G.story = 1005
L.execute('commands["ffrap_grant"]("ffrap_grant", {"unit", "1008"})')
assert G.leveled is None, "before the skip the party is the prologue's Fina"
G.story = 8000
G.unitDetail = "already joined"
L.execute('commands["ffrap_grant"]("ffrap_grant", {"unit", "1008"})')
assert G.leveled is None, "someone already in the party keeps their level"
open(path("ap_in.txt"), "w", encoding="utf-8", newline="\n").close()
L, G = boot()
L.execute("worldParam = { get = function() return 'the world' end }")
L.execute('commands["ffrap_lock"]("ffrap_lock", {"off"})')
# Round 42: each map load goes to the game file with the switch's state
L.execute("""worldParam = { get = function() return "the world" end }""")
L.execute('loadMapHook(nil, worldParam)')
assert G.hookWorld == "the world" and G.hookPlace is False, (G.hookWorld, G.hookPlace)
L.execute('commands["ffrap_lock"]("ffrap_lock", {"on"})')
L.execute('loadMapHook(nil, worldParam)')
assert G.hookPlace is True
L.execute('commands["ffrap_lock"]("ffrap_lock", {"off"})')
# Round 39: `state` reads the airship's save fields and writes no spawn condition
L.execute('commands["ffrap_airship"]("ffrap_airship", {"state"})')
assert G.airshipWrote is None, G.airshipWrote
print("open world start: ok")

# 19. 0.17.0: probes for the opening's input lock. `ffrap_skip <slot> force` skips during the
# opening (story 1000) anyway, and says so; without force it still waits for 1005. `ffrap_input`
# logs the controller's state, and `fix` runs game.InputFix, logging each step.
OPENING_STORY = 1000
L, G = boot(CAPTURE)
G.story = OPENING_STORY
load(G, "SD_FORCE", "0")
L.execute('commands["ffrap_skip"]("ffrap_skip", {"0"})')
assert G.skipRuns == 0, "refused before 1005"
L.execute('commands["ffrap_skip"]("ffrap_skip", {"0", "force"})')
assert G.skipRuns == 1 and list(G.reloads.values())[-1] == 0, G.skipRuns
logged = list(L.globals().logged.values())
assert any(f"skip: forced at story {OPENING_STORY}" in s for s in logged), logged
L.globals().G = G
L.execute("""
function G.InputState() return "controller PC, move input ignored " .. tostring(G.locked) end
G.locked = true
function G.InputFix(step) step("ResetIgnoreInputFlags"); G.locked = false; return { "EnableInput: no" } end
""")
L.execute('commands["ffrap_input"]("ffrap_input", {})')
L.execute('commands["ffrap_input"]("ffrap_input", {"fix"})')
logged = list(L.globals().logged.values())
assert sum("input: controller PC, move input ignored true" in s for s in logged) == 2, logged
assert any("input step: ResetIgnoreInputFlags" in s for s in logged)
assert any("input: failed: EnableInput: no" in s for s in logged)
assert any("input after fix: controller PC, move input ignored false" in s for s in logged)
# ffrap_inspect's label keeps two states of one object in two files
L.execute('function G.Inspect(target, out) out("object", target) return true end')
L.execute('commands["ffrap_inspect"]("ffrap_inspect", {"CPP_InputManager", "locked"})')
L.execute('commands["ffrap_inspect"]("ffrap_inspect", {"CPP_InputManager"})')
assert read("inspect_CPP_InputManager_locked.tsv") == "object\tCPP_InputManager\n", read("inspect_CPP_InputManager_locked.tsv")
assert read("inspect_CPP_InputManager.tsv") == "object\tCPP_InputManager\n"
print("input lock probes: ok")

# Round 48: in a seed, the Vision Enhancement screen can always be closed; outside one the game decides
VISION_EXIT = 'posts["/Script/mucha.CPP_BFL_VisionUpgrade:IsVisionUpgrade"]'
NO = "{ get = function() return false end }"
open(path("ap_in.txt"), "w", encoding="utf-8", newline="\n").write("seed\tS:0:1\ncfg\topenworld\t1\n")
os.remove(path("ap_state.txt"))                             # a new session: its new game is linked
L, G = boot()
tick(1)
assert L.eval(VISION_EXIT) is not None, "hooked at the first tick"
assert L.execute(f"return {VISION_EXIT}(nil, {NO})") is None, "round 100: not before the save is the seed's"
tick(12)
assert L.execute(f"return {VISION_EXIT}(nil, {NO})") is True, "a seed answers true"
assert L.execute(f"return {VISION_EXIT}(nil, nil)") is True, "even if the game's answer cannot be read"
open(path("ap_in.txt"), "w", encoding="utf-8", newline="\n").write("seed\tS:0:1\ncfg\topenworld\t0\n")
L, G = boot()
tick(1)
assert L.execute(f"return {VISION_EXIT}(nil, {NO})") is None, "a vanilla game is left alone"
print("vision screen exit: ok")

# Round 49: a seed scales enemies by itself, once the open world start is reached, and follows the
# party: HP and power at 75%, bosses too. The console wins for the rest of the run. A save that is
# not the seed's goes back. A seed that is not an open world start is left alone.
SCALE_STUB = """
G.scaleCalls, G.partyLv, G.onField = {}, 10, true
G.party = { 1001, 1002, 1003, 1004 }
function G.PartyIds() return G.party end
function G.PartyLevel() return G.partyLv, "1001:" .. G.partyLv end
function G.LevelBand(lv, range, at, above)
  local c = math.max(1, math.floor(lv * (at or 100) / 100 + 0.5))
  return c - range, c + (above or range), c
end
function G.OnField() return G.onField end
G.wins = 0
function G.WinCount() return G.wins end
function G.ScaleCheck() return 0, 0, nil, false end
function G.ScaleEnemies(mode, a, b, boss, knobs, bossBand)
  G.enemySanctity, G.bossSanctity = knobs.sanctity, bossBand and bossBand.knobs.sanctity
  G.scaleCalls[#G.scaleCalls + 1] = string.format("%s %s %s %s hp%d atk%d mag%d", mode, tostring(a), tostring(b),
    tostring(boss), knobs.hp, knobs.attack, knobs.magic) ..
    (bossBand and string.format("; bosses %d %d hp%d", bossBand.a, bossBand.b, bossBand.knobs.hp) or "") ..
    (bossBand and bossBand.knobs.attack ~= bossBand.knobs.hp and string.format(" atk%d", bossBand.knobs.attack) or "") ..
    (bossBand and string.format("; MRP +%d/+%d", knobs.mrpLift or 0, bossBand.knobs.mrpLift or 0) or "") ..
    (knobs.off and "; enemies off" or "") .. (bossBand and bossBand.knobs.off and "; bosses off" or "")
  return 3, "sample", {}, 0
end
"""
inbox("seed\tS49:0:1\ncfg\topenworld\t1\n", "w")
L, G = boot5("SD_SCALE", "0", {"600": 3})
L.globals().G = G
L.execute(SCALE_STUB)
tick = lambda k: [L.execute("tickFn()") for _ in range(k)]
calls = lambda: list(G.scaleCalls.values())
G.story = 1000
G.chests = L.table()
tick(30)
assert calls() == [], "not before the open world start"
G.story = 8000
tick(10)
# Normal by default. Round 159: Normal is round 158's Expert. Party level 10 is a quarter of the
# way up the ramp: centre 101% (10), HP 100%, attack 100%, 1 each way (round 213: +1, was +3);
# bosses 106% (11), HP 101%, power 106%, 2 each way. MRP is paid as at level 10: no lift.
NORMAL_10 = "clamp 9 11 true hp100 atk100 mag100; bosses 9 13 hp101 atk106; MRP +0/+0"
assert calls() == [NORMAL_10], calls()
assert G.bossSanctity == 106 and G.enemySanctity is None, "round 223: boss power reaches Sanctity, enemy power does not"
tick(10)
assert len(calls()) == 1, "once"
G.partyLv = 30
tick(10)
# Round 223: the bosses' end is under their start (112/115/112 before).
NORMAL_30 = "clamp 30 32 true hp115 atk115 mag115; bosses 29 33 hp75 atk100; MRP +0/+0"
assert calls()[-1] == NORMAL_30, "the end of the ramp: centre 103% (31), HP 115%, attack 115%; bosses 103% (31), HP 75%, power 100%"
# Round 100: above 30 the bands follow 3 levels for every 4 the party gains. Party level 40 counts
# as 37.5: enemies centre 39 (103%), bosses 39 (103%). Round 158: past counted level 30 HP tapers,
# enemies' by 4.5% a level and bosses' by 1%: 7.5 levels over leave enemies 115 x 0.714 = 82%,
# bosses 75 x 0.928 = 70%. Round 163: power tapers too, enemies' by 1.5% a level and bosses' by 1%:
# 115 x 0.894 = 103%, 100 x 0.928 = 93%.
G.partyLv = 40
tick(10)
assert calls()[-1] == "clamp 38 40 true hp82 atk103 mag103; bosses 37 41 hp70 atk93; MRP +0/+0", calls()
# Level 60 counts as 52.5: the final boss (Chaotic Darkness, level 55) meets the party at 55.
# 22.5 levels over: enemies' HP 115 x 0.363 = 42%, bosses' 75 x 0.799 = 60%; power 115 x 0.714 = 82%,
# 100 x 0.799 = 80%.
G.partyLv = 60
tick(10)
assert calls()[-1] == "clamp 53 55 true hp42 atk82 mag82; bosses 52 56 hp60 atk80; MRP +0/+0", calls()
L.execute('commands["ffrap_set"]("ffrap_set", {"strength", "casual"})')
L.execute('commands["ffrap_set"]("ffrap_set", {"bossstrength", "casual"})')
tick(10)
assert calls()[-1] == "clamp 52 54 true hp36 atk71 mag71; bosses 51 55 hp52 atk72; MRP +0/+0", "casual at 60: bosses at 53; the taper too"
L.execute('commands["ffrap_set"]("ffrap_set", {"reset"})')
G.partyLv = 3
tick(10)
# Round 213: below counted level 9 a band's top is at most floor(level / 3) over its centre, so
# bosses go 2 under and 1 over at level 3.
NORMAL_3 = "clamp 2 4 true hp95 atk95 mag95; bosses 1 4 hp110 atk108; MRP +0/+0"
assert calls()[-1] == NORMAL_3, "below the ramp: centre 100% (3), HP 95%, attack 95%, 1 over; bosses 107%, HP 110%, power 108%"
# Round 56: a new strength rescales at once. Round 159: expert is a step over round 158's: centre
# 103% (3), HP 105%, attack 105%; bosses 110%, HP 115%, power 112%. Casual is round 158's Normal:
# centre 95% (3), HP 85%, attack 85%, 1 over; bosses 100%, 100%.
L.execute('commands["ffrap_set"]("ffrap_set", {"strength", "expert"})')
L.execute('commands["ffrap_set"]("ffrap_set", {"bossstrength", "expert"})')
tick(10)
assert calls()[-1] == "clamp 2 4 true hp105 atk105 mag105; bosses 1 4 hp115 atk112; MRP +0/+0", calls()
# Round 213 (Lostii, a level 1 start in Mysidia): the cap keeps Expert's +3 band and the bosses' +2
# at the party's own level for levels 1 and 2, +2 at 6 to 8, and lets the full band in from 9.
for level, expected in ((1, "clamp 0 1 true hp105 atk105 mag105; bosses -1 1 hp115 atk112"),
                        (6, "clamp 5 8 true hp106 atk106 mag106; bosses 5 9 hp114 atk112"),
                        (9, "clamp 8 12 true hp109 atk109 mag109; bosses 8 12 hp111 atk112")):
    G.partyLv = level
    tick(10)
    assert calls()[-1] == expected + "; MRP +0/+0", (level, calls()[-1])
G.partyLv = 3
L.execute('commands["ffrap_set"]("ffrap_set", {"strength", "casual"})')
L.execute('commands["ffrap_set"]("ffrap_set", {"bossstrength", "casual"})')
tick(10)
assert calls()[-1] == "clamp 2 4 true hp85 atk85 mag85; bosses 1 4 hp100; MRP +0/+0", calls()
L.execute('commands["ffrap_set"]("ffrap_set", {"reset"})')
tick(10)
assert calls()[-1] == NORMAL_3, "back to normal"
# Ideas 49 and 56: enemies and bosses each have a strength and a switch. Expert enemies, Normal
# bosses at level 3: enemies as expert above, bosses as normal.
SET = lambda *a: L.execute('commands["ffrap_set"]("ffrap_set", {%s})' % ", ".join('"%s"' % x for x in a))
SET("strength", "expert")
SET("bossstrength", "normal")
tick(10)
assert calls()[-1] == "clamp 2 4 true hp105 atk105 mag105; bosses 1 4 hp110 atk108; MRP +0/+0", calls()
# A player who has only ever set the one strength (before idea 56) keeps it for bosses too
SET("reset")
SET("strength", "expert")
tick(10)
assert calls()[-1] == "clamp 2 4 true hp105 atk105 mag105; bosses 1 4 hp115 atk112; MRP +0/+0", calls()
SET("reset")
L.execute(CAPTURE)
SET("bossscaling", "off")
tick(10)
assert calls()[-1] == NORMAL_3 + "; bosses off", "bosses keep the game's stats"
# Round 126: the scale line gives no numbers for a kind switched off
scale_line = lambda: [l for l in L.eval("logged").values() if "scale: party level" in l][-1]
assert "; bosses off; MRP as level" in scale_line() and "bosses centre" not in scale_line(), scale_line()
SET("bossscaling", "on")
SET("scaling", "off")
tick(10)
assert calls()[-1] == NORMAL_3 + "; enemies off", "only the bosses are scaled"
assert ": enemies off; bosses centre" in scale_line(), scale_line()
SET("bossscaling", "off")
tick(10)
assert calls()[-1].startswith("off "), "both off: every row back"
SET("reset")
tick(10)
assert calls()[-1] == NORMAL_3, calls()
# Custom: each slider is its pair's level-25 end. At party level 30, enemies at 100% (30), HP and
# power 100%, 1 over as Normal's band; bosses at 110% (33), HP 120% and power 90% (round 128: HP and
# power apart, as enemies').
L.execute(CAPTURE)
G.partyLv = 30
for key, value in (("custom", "on"), ("elevel", "100"), ("ehp", "100"), ("eatk", "100"), ("blevel", "110"),
                   ("bhp", "120"), ("bpower", "90")):
    SET(key, value)
tick(10)
assert calls()[-1] == "clamp 29 31 true hp100 atk100 mag100; bosses 31 35 hp120 atk90; MRP +0/+0", calls()
assert any("strength custom 100/100/100/110/120/90:" in l for l in L.eval("logged").values()), "the scale line names the curve"
assert "bosses centre 33 (110%), HP 120%, power 90%" in scale_line(), scale_line()
# Round 126: the option save gives a slider back as 95.0; the line still reads whole numbers
G.menuValues = L.eval("{ elevel = 95.0 }")
tick(10)
assert any("strength custom 95/100/100/110/120/90:" in l for l in L.eval("logged").values()), scale_line()
G.menuValues = None
# Below the ramp each value keeps Normal's ratio: enemies at 100 x 100/103 = 97% (3), HP 100 x
# 95/115 = 83%, power 100 x 95/115 = 83%. Round 223: a boss start is held to the strength's own or the
# slider's value, whichever is higher: bosses 110 x 107/103 is held at 110% (3) and HP 120 x 110/75 at
# 120%; power 90 x 108/100 = 97%.
G.partyLv = 3
tick(10)
assert calls()[-1] == "clamp 2 4 true hp83 atk83 mag83; bosses 1 4 hp120 atk97; MRP +0/+0", calls()
SET("elevel", "500")
assert any("elevel 120%" in l for l in L.eval("logged").values()), "a slider is held to its range"
# Round 128: a Custom boss power set before Boss HP had its own slider keeps the bosses' HP too
SET("reset")
SET("custom", "on")
SET("bpower", "120")
tick(10)
assert re.search(r"; bosses \d+ \d+ hp120; MRP", calls()[-1]), calls()
SET("reset")
# Custom with no slider moved is the strength itself, early bosses too
SET("custom", "on")
tick(10)
assert calls()[-1] == NORMAL_3, calls()
SET("reset")
tick(10)
assert calls()[-1] == NORMAL_3, calls()
# Round 216 (the user): one level cap for enemies and bosses. Each kind is scaled for the party level
# at which its centre reaches the cap, so level, HP, power and MRP all stop there. On Normal with a
# cap of 40 that is party level 42 for both (counted 39, 103%).
CAPPED_40 = "clamp 39 40 true hp77 atk100 mag100; bosses 38 40 hp69 atk91; MRP +0/+0"
G.partyLv = 60
SET("levelcap", "40")
L.execute(CAPTURE)
tick(10)
assert calls()[-1] == CAPPED_40, calls()
assert "strength normal, level cap 40:" in scale_line() and scale_line().count("held since party level 42") == 2 \
    and "MRP as level 39 (4 in the party)" in scale_line(), scale_line()
# Expert's bosses (110%) reach the cap earlier than Normal's enemies: party level 38, counted 36
SET("strength", "normal")
SET("bossstrength", "expert")
tick(10)
assert "held since party level 42" in scale_line() and "held since party level 38" in scale_line() \
    and "MRP as level 39 (bosses 36)" in scale_line(), scale_line()
SET("bossstrength", "normal")
tick(10)
n = len(calls())
G.partyLv = 99
tick(10)
assert len(calls()) == n + 1 and calls()[-1] == CAPPED_40, "a stronger party meets the same enemies"
G.partyLv = 30
tick(10)
assert calls()[-1] == NORMAL_30, "under the cap nothing changes"
assert "held since" not in scale_line(), scale_line()
# A band's top stops at the cap before its centre does
SET("levelcap", "32")
tick(10)
assert calls()[-1].startswith("clamp 30 32 true hp115") and "bosses 29 32 hp75" in calls()[-1], calls()
# Changed at any time, from the page's slider too (the option save gives a float)
G.partyLv = 60
G.menuValues = L.eval("{ levelcap = 40.0 }")
tick(10)
assert calls()[-1] == CAPPED_40, calls()
G.menuValues = None
# With Custom: enemies at 80% reach a cap of 25 at party level 31, and MRP stays that level's
SET("custom", "on")
SET("elevel", "80")
SET("levelcap", "25")
G.partyLv = 99
tick(10)
assert calls()[-1].startswith("clamp 24 25 true") and "; MRP +6/" in calls()[-1], calls()
# A kind switched off keeps the game's levels whatever the cap; with both off nothing is scaled
SET("reset")
SET("levelcap", "40")
G.partyLv = 60
SET("scaling", "off")
tick(10)
assert calls()[-1] == CAPPED_40 + "; enemies off", calls()
SET("bossscaling", "off")
tick(10)
n = len(calls())
assert calls()[-1].startswith("off "), calls()
SET("levelcap", "30")
tick(10)
assert len(calls()) == n, "the cap does nothing with scaling off"
for asked, held in (("10", "levelcap 25"), ("120", "levelcap 99")):
    SET("levelcap", asked)
    assert any(l.rstrip().endswith(held) for l in L.eval("logged").values()), "held to 25 to 99, and not a percentage"
SET("reset")
G.partyLv = 3
tick(10)
assert calls()[-1] == NORMAL_3, "99 by default: no cap"
# Round 77: bosses lose 12% power for each empty slot of four. Two in the party: HP 110% x 76%,
# power 108% x 76%. Round 213: enemies lose 6% a slot: 95% x 88% = 84%.
G.party = L.table_from([1001, 1002])
tick(10)
assert calls()[-1] == "clamp 2 4 true hp84 atk84 mag84; bosses 1 4 hp84 atk82; MRP +0/+0", calls()
G.party = L.table_from([1001])
tick(10)
assert calls()[-1] == "clamp 2 4 true hp78 atk78 mag78; bosses 1 4 hp70 atk69; MRP +0/+0", "one in the party: bosses x 64%, enemies x 82%"
n = len(calls())
tick(10)
assert len(calls()) == n, "no rescale while nothing changes"
G.party = L.table_from([1001, 1002, 1003, 1004])
tick(10)
assert calls()[-1] == NORMAL_3, calls()
# Round 102: a line per battle won: the time off the field, the strength and the party's level.
# A menu (off the field, no win) logs nothing.
TICK_S, BATTLE_TICKS = 0.5, 4
G.wins = 5
tick(1)
L.execute(CAPTURE)
G.onField = False
tick(BATTLE_TICKS)
G.onField = True
tick(1)
assert not any("battle: won" in l for l in L.eval("logged").values()), "no win, no line"
G.onField = False
tick(BATTLE_TICKS)
G.wins = 6
G.onField = True
tick(1)
won = [l for l in L.eval("logged").values() if "battle: won" in l]
assert len(won) == 1 and f"battle: won (save's win count 6), {BATTLE_TICKS * TICK_S:.1f} s off the field; strength normal, party level 3" in won[0], won
G.saveObj, G.saveTicks = "SD_OTHER", "600"     # a save in a slot the seed does not hold
tick(30)
assert calls()[-1].startswith("off "), calls()

inbox("seed\tS49b:0:1\ncfg\topenworld\t1\n", "w")
L, G = boot5("SD_SCALE2", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
G.story = 1000
G.chests = L.table()
tick(12)
G.story = 8000
tick(10)
assert calls() == [NORMAL_10], calls()
L.execute('commands["ffrap_scale"]("ffrap_scale", {"off"})')
G.partyLv = 30
tick(30)
assert len(calls()) == 2 and calls()[-1].startswith("off "), calls()

inbox("seed\tS49c:0:1\ncfg\topenworld\t0\n", "w")
L, G = boot5("SD_SCALE3", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
G.story = 8000
G.chests = L.table()
tick(30)
assert calls() == [], "not an open world seed"
print("seed scaling: ok")

# Round 100 (the user): a new game of the game's own started Rain at level 55, Fina's prologue
# level. A save that is not the seed's gets none of the seed's writes: no slot level, no table
# patches, the game's airship condition and no messages from the client. After the seed's save
# patched the tables in this run, it is told to restart the game.
os.remove(path("ap_state.txt"))
inbox("seed\tS100:0:1\ncfg\topenworld\t1\ncfg\tcrystals\t1\ncfg\tbosses\t1\ncfg\tairship\t0\n", "w")
L, G = boot5("SD_SEED", "0", {"700": 4})
L.execute(CAPTURE)
G.story = 8000
tick(30)
assert G.crystalPatches == 1 and G.bossPatches == 1, "the seed's new game is patched"
seed_syncs = G.slotSyncs
assert seed_syncs and seed_syncs > 0, "and its unjoined Rain follows the party's level"
assert list(G.airshipSyncs.values())[-1] is True, "the airship waits for its item"
# Round 158: the boss stages load on demand on the seed's save, set before a map loads too
assert list(G.stageSyncs.values())[-1] is True
assert any("story boss: 1 stage rows set tick (on demand)" in s for s in L.eval("logged").values())
L.execute('loadMapPreHook()')
assert list(G.stageSyncs.values())[-1] is True, "and before a map load"
G.saveObj, G.saveTicks = "SD_MAIN", "700"                    # the player's own save, in slot 4
tick(30)
assert list(G.stageSyncs.values())[-1] is False, "the game's own stages on the player's own save"
assert G.crystalPatches == 1 and G.bossPatches == 1, "no patches for the player's own save"
assert G.slotSyncs == seed_syncs, "Rain's level is left alone"
assert list(G.airshipSyncs.values())[-1] is False, "the game's own airship condition"
restart = [s for s in L.eval("logged").values() if "restart the game before playing this save" in s]
assert len(restart) == 1, list(L.eval("logged").values())
inbox("msg\tSomeone found their Potion\n")
tick(3)
assert not any("Someone found" in s for s in L.eval("logged").values()), "no messages from the client"

# A run that starts on the player's own save writes nothing of the seed's, even before the save is
# judged: the last save was not the seed's (ap_state.txt's lastok).
L, G = boot5("SD_MAIN", "700", {"700": 4})
L.execute(CAPTURE)
G.story = 8000
tick(30)
assert not G.crystalPatches and not G.bossPatches and not G.slotSyncs, (G.crystalPatches, G.slotSyncs)
assert True not in list(G.airshipSyncs.values()), list(G.airshipSyncs.values())
assert True not in list(G.stageSyncs.values()), "no stage on demand before the save is judged"
assert not any("restart the game" in s for s in L.eval("logged").values()), "nothing was patched in this run"

# With no session at all, no save is the seed's.
os.remove(path("ap_state.txt"))
os.remove(path("ap_in.txt"))
L, G = boot5("SD_NEW", "0", {})
L.execute(CAPTURE)
G.story = 8000
tick(30)
assert not any("is linked to the seed" in s for s in L.eval("logged").values()), list(L.eval("logged").values())
assert any("locks: off for a save not linked to the seed" in s for s in L.eval("logged").values())
assert list(G.log.values()) == []
print("saves not linked to the seed: ok")

# Round 57: an open world seed's save gets the Chocobo once; round 58: and the shipyard's elevators
inbox("seed\tS57:0:1\ncfg\topenworld\t1\n", "w")
L, G = boot5("SD_CHOCOBO", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute("function G.HeldCount(id) return G.held or 0 end")
tick = lambda k: [L.execute("tickFn()") for _ in range(k)]
G.chests = L.table()
G.story = 1000
tick(12)
assert "item30002x1" not in list(G.log.values()), "not before the open world start"
G.story = 8000
tick(12)
assert list(G.log.values()).count("item30002x1") == 1, list(G.log.values())
assert G.shipyardCalls is None, "only in the shipyard"
G.map = 3060
tick(12)
assert G.shipyardCalls and G.shipyardCalls > 0
G.map = 2002
G.held = 0
tick(12)
assert list(G.log.values()).count("item30002x1") == 1, "once per save loaded"

# Round 113 (the user): the Tower of Mysidia's lift up waited at its top after a fast travel out.
# Lifts (and, round 114, rafts) go back as on a first visit once per map the player is on; on
# their map, the live state is logged when it changes.
TOWER_OF_MYSIDIA = 3200
L.execute(CAPTURE)
resets_before = len(G.liftResets)
tick(12)
assert len(G.liftResets) == resets_before, "once per map, not each tick"
G.map = TOWER_OF_MYSIDIA
L.execute("G.liftStops = 'lifts 13 at 0, 32 at 0'")
tick(12)
assert list(G.liftResets.values())[-1] == TOWER_OF_MYSIDIA
lines = list(L.eval("logged").values())
assert sum("rides on map 3200: lifts 13 at 0, 32 at 0" in line for line in lines) == 1, lines
L.execute("G.liftStops = 'lifts 13 at 1, 32 at 0'")
tick(12)
assert any("rides on map 3200: lifts 13 at 1, 32 at 0" in line for line in L.eval("logged").values())
G.map = 1000
L.execute("G.liftPending = true")
tick(12)
assert list(G.liftResets.values())[-1] == 1000
assert any("rides: back as on a first visit: 3200:13 1 -> 0" in line for line in L.eval("logged").values())

inbox("seed\tS57b:0:1\ncfg\topenworld\t1\n", "w")
L, G = boot5("SD_CHOCOBO2", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute("function G.HeldCount(id) return 1 end")
G.chests = L.table()
G.story = 8000
tick(12)
assert "item30002x1" not in list(G.log.values()), "a save that holds the saddle gets none"

# Round 67: `cfg chocobo 0` (start_with_chocobo off) makes the saddle an item, so none at the start
inbox("seed\tS67:0:1\ncfg\topenworld\t1\ncfg\tchocobo\t0\n", "w")
L, G = boot5("SD_CHOCOBO3", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute("function G.HeldCount(id) return 0 end")
G.chests = L.table()
G.story = 8000
tick(12)
assert "item30002x1" not in list(G.log.values()), list(G.log.values())
print("chocobo and shipyard: ok")

# Round 67: the walking crossings come from crossings.txt when there is one, and a bad line is skipped.
# `ffrap_gate mark` adds one ahead of the player, `unmark` takes the nearest away again, and the
# ferry is kept in step on every lock check.
GRANDSHELT_BRIDGE = "grandshelt\tlanzelt\t14000\t17600\t120\t90.0\t3.00\n"
KOLOBOS_PASS = "lanzelt\tkolobos\t8300\t12000\t80\t0.0\t2.50\n"
with open(path("crossings.txt"), "w", encoding="utf-8", newline="\n") as f:
    f.write(GRANDSHELT_BRIDGE + KOLOBOS_PASS + "narnia\tlanzelt\t0\t0\t0\t0\t1\n")
inbox("seed\tS67b:0:1\ncfg\topenworld\t1\n", "w")
L, G = boot5("SD_CROSS", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute("function G.HeldCount(id) return 1 end")
G.chests = L.table()
G.story = 8000
tick(12)
assert G.ferrySyncs > 0, "the ferry is synced with the locks"
last = L.eval("G.crossingLists[#G.crossingLists]")
assert len(last) == 2 and last[1].a == "grandshelt" and last[2].b == "kolobos" and last[2].scale == 2.5, len(last)
G.map = 1000
L.execute("function G.CurrentMap() return G.map end")
L.execute("function G.PlayerPose() return { x = 9000, y = 12000, z = 75, yaw = 90.0, fx = 0.0, fy = 1.0 } end")
L.execute('commands["ffrap_gate"]("ffrap_gate", {"mark", "Lanzelt", "kolobos", "4"})')
lines = read("crossings.txt").splitlines()
assert len(lines) == 2 + 1 and lines[2] == "lanzelt\tkolobos\t9000\t12150\t75\t270.0\t4.00", lines
L.execute('commands["ffrap_gate"]("ffrap_gate", {"mark", "lanzelt", "narnia"})')
assert len(read("crossings.txt").splitlines()) == 3, "an unknown continent is refused"
L.execute('commands["ffrap_gate"]("ffrap_gate", {"unmark"})')
assert read("crossings.txt") == GRANDSHELT_BRIDGE + KOLOBOS_PASS, read("crossings.txt")
assert G.crossingsCleared is True, "the blockers are placed again from the new list"
# Round 67: on foot the pawn always says it faces north, so a mark goes the way the player last
# walked: here 200 to the south-west (-y), so the cart is 150 further on, turned back to face them.
L.execute("G.px, G.py = 9000, 12000; function G.PlayerPose() return { x = G.px, y = G.py, z = 75, yaw = 0.0, fx = 1.0, fy = 0.0 } end")
tick(4)
G.py = 11800
tick(4)
L.execute('commands["ffrap_gate"]("ffrap_gate", {"mark", "lanzelt", "kolobos"})')
assert read("crossings.txt").splitlines()[2] == "lanzelt	kolobos	9000	11650	75	90.0	2.00", read("crossings.txt")
# move, turn and size change the nearest one where it stands
L.execute('commands["ffrap_gate"]("ffrap_gate", {"move", "-20", "35"})')
L.execute('commands["ffrap_gate"]("ffrap_gate", {"turn", "45"})')
L.execute('commands["ffrap_gate"]("ffrap_gate", {"size", "1.5"})')
assert read("crossings.txt").splitlines()[2] == "lanzelt	kolobos	8980	11685	75	135.0	1.50", read("crossings.txt")
assert read("crossings.txt").startswith(GRANDSHELT_BRIDGE + KOLOBOS_PASS), "the others are left alone"
os.remove(path("crossings.txt"))
# with no crossings.txt, the mod's own list is used
L, G = boot5("SD_CROSS2", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute("function G.HeldCount(id) return 1 end")
G.chests = L.table()
G.story = 8000
tick(12)
last = L.eval("G.crossingLists[#G.crossingLists]")
assert len(last) == 1 and last[1].x == 13684 and last[1].b == "lanzelt", len(last)
assert not os.path.exists(path("crossings.txt")), "nothing is written until a crossing is changed"
print("crossings: ok")

# Round 69: `cfg airship 0` starts the seed on foot on its starting continent, hides the airship
# behind its item's flag from the first ticks, and parks it where the player stands on the world
# map once the flag turns on, once.
FOOT_START_MAP = 1000
inbox("seed\tS69:0:1\ncfg\topenworld\t1\ncfg\tairship\t0\ncfg\tcontinent\tLanzelt\n", "w")
L, G = boot()
L.execute("tickFn()")
G.story = 1005
load(G, "SD_FOOT", "0")
L.execute('commands["ffrap_skip"]("ffrap_skip", {"0"})')
assert G.skipArrival.name == "foot lanzelt" and G.reloadMap == FOOT_START_MAP, (G.skipArrival, G.reloadMap)
assert list(G.airshipSyncs.values())[-1] is True, "hidden before any map loads"
inbox("seed\tS69b:0:1\ncfg\topenworld\t1\ncfg\tairship\t0\ncfg\tcontinent\tlanzelt\n", "w")
L, G = boot5("SD_AIR", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute("function G.HeldCount(id) return 1 end")
L.execute("G.map = 1000; function G.CurrentMap() return G.map end")
L.execute("G.pawn = 'BP_MapUnit_Player_Field_C'")
L.execute("function G.PlayerPose() return { class = G.pawn, x = 500, y = 600, z = 7, yaw = 0, fx = 1, fy = 0 } end")
L.execute("G.airshipFlag = false; local old = G.GetFlag; G.GetFlag = function(i) if i == G.AIRSHIP_FLAG then return G.airshipFlag end return old and old(i) end")
L.execute("G.shutSeen = -1; function G.UnvisitLocked(walked, shut, locks) G.shutSeen = shut and #shut or 0; G.locksSeen = locks; return {} end")
G.chests = L.table()
G.story = 8000
tick(12)
assert len(G.parks) == 0, "no airship yet"
# Round 140 (the user): until its item, a visit to the airship's maps is taken back
assert G.shutSeen == 2, G.shutSeen
# Round 154 (the user): with ffrap_lock off, places on a continent whose flag is off stay on the Map screen
assert G.locksSeen is True
L.execute('commands["ffrap_lock"]("ffrap_lock", { "off" })')
tick(2)
assert G.locksSeen is False, "the switch reaches the rule"
L.execute('commands["ffrap_lock"]("ffrap_lock", { "on" })')
tick(2)
assert G.locksSeen is True
G.airshipFlag = True
tick(12)
assert G.shutSeen == 0, "the item came: the airship's maps are left alone"
# Round 72: it waits at the seed's start even when it comes on the world map: one parked where
# the player stood, inside Gronoa, could not take off
assert list(G.parks.values()) == ["12470 14980 65"], list(G.parks.values())
tick(12)
assert len(G.parks) == 1, "parked once"
# received in a town, the same
L.execute("G.airshipFlag = false")
tick(12)
L.execute("G.pawn = 'BP_MapUnit_Player_C'")
G.airshipFlag = True
tick(12)
assert list(G.parks.values())[-1] == "12470 14980 65", list(G.parks.values())
L.execute('commands["ffrap_airship"]("ffrap_airship", {"home"})')
assert len(G.parks) == 3 and list(G.parks.values())[-1] == "12470 14980 65", "home parks it at the start"
# Round 112 (the user's v0.31.1 run): one that shows up away from the start is moved there,
# the first time an airship is on the world map after it came. Not in town; once only.
assert G.shipMoves == 0
L.execute(CAPTURE)
L.execute("G.shipsOnMap, G.shipFar, G.map = 1, true, 2030")
tick(12)
assert G.shipMoves == 0, "not while in town"
L.execute("G.pawn, G.map = 'BP_MapUnit_Player_Field_C', 1000")
tick(12)
assert G.shipMoves == 1, G.shipMoves
assert len(G.parks) == 4 and list(G.parks.values())[-1] == "12470 14980 65", "the save is parked at the start again"
assert any("away from the start, moved there: airship from Zoldaad" in line for line in L.eval("logged").values())
tick(12)
assert G.shipMoves == 1, "once: the player may fly it anywhere after"
# a seed that starts in the airship puts the game's condition back over ours
inbox("seed\tS69c:0:1\ncfg\topenworld\t1\n", "w")
L, G = boot()
tick(4)
assert list(G.airshipSyncs.values())[-1] is False
print("airship as an item: ok")

# Round 72: the radar's 13 treasures. Its level is the Progressive Radars (item 27006) applied to
# this save. One turns the radar on (flag 702). A treasure's check is its found flag (704 to 716).
# Round 74: the radar works only while its step (progress 49) matches the band of the found count
# (progress 51): 20 or 30 up to 13, 40 up to 22, 50 up to 31. Round 75: the found count is held at
# the top of the level's band, the threshold of its last treasure, so each radar opens its whole
# tier at once. Each dig sets the count to its own number, and the next tick puts it back.
TIER_ONE_OPEN, TIER_TWO_OPEN, TIER_THREE_OPEN = 13, 22, 31
LID_HEARD = 10    # round 105: the radar's step after Lid's "We already found Mysidia..." line
AFTER_FIRST_DIG, AFTER_FIFTH_DIG, AFTER_LAST_DIG = 10, 14, 32
inbox("seed\tS72r:0:1\ncfg\topenworld\t1\ncfg\tradar\t1\n", "w")
L, G = boot5("SD_RADAR", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute("function G.HeldCount(id) return 1 end")
L.execute("""G.radarFlags = {}
function G.GetFlag(i) return G.radarFlags[i] == true end
function G.SetFlag(i, on) G.radarFlags[i] = on; return "ok", "" end""")
# Round 122: ffrap_flag clears the flag the shipyard's Magic Pot set for Adrastea
ADRASTEA_FLAG = 1952
L.execute(f'commands["ffrap_flag"]("ffrap_flag", {{"{ADRASTEA_FLAG}", "on"}})')
assert L.eval(f"G.radarFlags[{ADRASTEA_FLAG}]") is True
L.execute(f'commands["ffrap_flag"]("ffrap_flag", {{"{ADRASTEA_FLAG}", "off"}})')
assert L.eval(f"G.radarFlags[{ADRASTEA_FLAG}]") is False
L.execute('commands["ffrap_flag"]("ffrap_flag", {"x"})')
assert L.eval(f"G.radarFlags[{ADRASTEA_FLAG}]") is False, "a bad number changes nothing"
G.chests = L.table()
G.story = 8000
tick(12)
assert G.radarPatches >= 1, "the dig rows give the pop-up's stand-in"
assert L.eval("G.radarFlags[702]") is None, "no radar yet"
assert L.eval("G.progress[49]") == LID_HEARD, "round 105: Lid's Mysidia line is skipped"
inbox("item\t0\titem\t27006\t1\tProgressive Radar\n")
tick(12)
assert L.eval("G.radarFlags[702]") is True and L.eval("G.progress[49]") == 20, "level 1: installed"
assert L.eval("G.progress[51]") == TIER_ONE_OPEN, "treasures 1 to 5 at once"
L.execute(f"G.progress[49] = 30; G.progress[51] = {AFTER_FIRST_DIG}")    # the game's first dig
tick(12)
assert L.eval("G.progress[49]") == 30, "the game's own step in the band is left alone"
assert L.eval("G.progress[51]") == TIER_ONE_OPEN, "a dig does not close the tier again"
L.execute(f"G.progress[51] = {AFTER_FIFTH_DIG}")
tick(12)
assert L.eval("G.progress[51]") == TIER_ONE_OPEN and L.eval("G.progress[49]") == 30, "level 1 stays in its band"
inbox("item\t1\titem\t27006\t1\tProgressive Radar\n")
tick(12)
assert L.eval("G.progress[51]") == TIER_TWO_OPEN and L.eval("G.progress[49]") == 40
L.execute("G.progress[49] = 41")    # the merchant's in-between step would turn the radar off
tick(12)
assert L.eval("G.progress[49]") == 40
inbox("item\t2\titem\t27006\t1\tProgressive Radar\n")
tick(12)
assert L.eval("G.progress[51]") == TIER_THREE_OPEN and L.eval("G.progress[49]") == 50
L.execute(f"G.progress[51] = {AFTER_LAST_DIG}")
tick(12)
assert L.eval("G.progress[51]") == TIER_THREE_OPEN, "treasure 13 first: the rest of tier 3 stays open"
L.execute("G.radarFlags[704] = true")
tick(12)
assert "check\tradar:1\n" in read("ap_out.txt") and "radar:2" not in read("ap_out.txt"), read("ap_out.txt")[-200:]

# Round 108 (a player): once every treasure of the level's tiers is dug, the count goes two past the
# band's top, out of every band and off the counts the game's own upgrades test (14 and 23), so the
# radar is quiet. The next radar opens its tier again.
TIER_ONE_QUIET, TIER_TWO_QUIET, TIER_THREE_QUIET = 15, 24, 33
UPGRADE_COUNTS = (14, 23)
inbox("seed\tS108r:0:1\ncfg\topenworld\t1\ncfg\tradar\t1\n", "w")
L, G = boot5("SD_RADAR_QUIET", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute("function G.HeldCount(id) return 1 end")
L.execute("""G.radarFlags = {}
function G.GetFlag(i) return G.radarFlags[i] == true end
function G.SetFlag(i, on) G.radarFlags[i] = on; return "ok", "" end""")
G.chests = L.table()
G.story = 8000
inbox("item\t0\titem\t27006\t1\tProgressive Radar\n")
tick(12)
L.execute("for f = 704, 707 do G.radarFlags[f] = true end")    # four of tier 1's five
tick(12)
assert L.eval("G.progress[51]") == TIER_ONE_OPEN, "one left: the radar still pings"
L.execute("G.radarFlags[708] = true")
tick(12)
assert L.eval("G.progress[51]") == TIER_ONE_QUIET, "tier 1 all dug: quiet"
inbox("item\t1\titem\t27006\t1\tProgressive Radar\n")
tick(12)
assert L.eval("G.progress[51]") == TIER_TWO_OPEN and L.eval("G.progress[49]") == 40, "the next radar opens tier 2"
L.execute("for f = 709, 712 do G.radarFlags[f] = true end")
tick(12)
assert L.eval("G.progress[51]") == TIER_TWO_QUIET
inbox("item\t2\titem\t27006\t1\tProgressive Radar\n")
tick(12)
assert L.eval("G.progress[51]") == TIER_THREE_OPEN and L.eval("G.progress[49]") == 50
L.execute("for f = 713, 716 do G.radarFlags[f] = true end")
tick(12)
assert L.eval("G.progress[51]") == TIER_THREE_QUIET
assert not set(UPGRADE_COUNTS) & {TIER_ONE_QUIET, TIER_TWO_QUIET, TIER_THREE_QUIET}
print("radar: ok")

# Round 105: Aileen's forge. Location n is the nth weapon forged, counted from the eight weapons
# in the bag. The forge's flag comes on before a forge's pop-up: the pop-up names the next
# location, and the flag goes off again. The game keeps one Adamantite at most here, so after a
# forge an empty bag gets one back while the Adamantite received outnumber the weapons forged.
FORGE_FLAG, ADAMANTITE = 1236, 20016
RAIN_WEAPON, LASSWELL_WEAPON = 10190, 10290
inbox("seed\tS105f:0:1\ncfg\topenworld\t1\ncfg\tforge\t1\n", "w")
L, G = boot5("SD_FORGE", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute(f"""G.held, G.forgeFlags, G.forgePatches = {{}}, {{}}, 0
G.FORGE = {{ flag = {FORGE_FLAG}, adamantite = {ADAMANTITE},
            weapons = {{ 10190, 10290, 10390, 10490, 10590, 10790, 10890, 10690 }} }}
function G.ForgePatch() G.forgePatches = G.forgePatches + 1; return 1 end
function G.HeldCount(id) return G.held[id] or 0 end
function G.GetFlag(i) return G.forgeFlags[i] == true end
function G.SetFlag(i, on) G.forgeFlags[i] = on; return "ok", "" end
function G.GrantItem(id, n)
  G.log[#G.log + 1] = "item" .. id .. "x" .. n
  G.held[id] = math.min((G.held[id] or 0) + n, 1)
  return "ok", ""
end""")
G.chests = L.table()
G.story = 8000
tick(12)
assert G.forgePatches >= 1, "the forge ends only with all eight weapons"
assert "forge:" not in read("ap_out.txt"), "no weapon yet"
inbox("item\t0\titem\t20016\t1\tAdamantite\nitem\t1\titem\t20016\t1\tAdamantite\n")
inbox(b64_scout("forge:1", "Hookshot", "Alice", 1, 0))
tick(12)
assert L.eval(f"G.held[{ADAMANTITE}]") == 1, "the second copy was lost"
grants = len([g for g in G.log.values() if g == f"item{ADAMANTITE}x1"])
G.popups, G.popupReady = L.table(), True
L.execute(f"G.forgeFlags[{FORGE_FLAG}] = true; G.held[{ADAMANTITE}] = 0; G.held[{RAIN_WEAPON}] = 1")
G.onField = False
tick(4)
assert "check\tforge:1\n" in read("ap_out.txt") and "forge:2" not in read("ap_out.txt"), read("ap_out.txt")[-200:]
assert list(G.popups.values()) == ["You found Alice's:\nHookshot"], list(G.popups.values())
assert L.eval(f"G.forgeFlags[{FORGE_FLAG}]") is False, "the flag goes off for the next forge"
G.onField = True
tick(4)
assert len([g for g in G.log.values() if g == f"item{ADAMANTITE}x1"]) == grants + 1, "the lost copy comes back"
assert L.eval(f"G.held[{ADAMANTITE}]") == 1
L.execute(f"G.forgeFlags[{FORGE_FLAG}] = true; G.held[{ADAMANTITE}] = 0; G.held[{LASSWELL_WEAPON}] = 1")
tick(4)
assert "check\tforge:2\n" in read("ap_out.txt")
before = len(G.log)
tick(8)
assert len(G.log) == before, "two received, two forged: nothing more to give"
print("forge: ok")

# Round 107 (the user): Grandport's vision Moogle shows only with flag 144, from a chapter 1 scene
# the open start skips: a seed's save gets the flag, once. With the key items in the pool, the
# Zoldaad squad leader's rows give the stand-in, and his trigger is turned off on map 3160 only.
# Round 112: flag 145 too, or every Moogle's first talk plays Grandport's scene. A save from
# v0.31.1 already holds 144 and gets 145 alone.
VISION_MOOGLE_FLAG, MOOGLE_SCENE_SEEN, ZOLDAAD_CASTLE = 144, 145, 3160
for keyitems in ("1", "0"):
    # Round 136: the espers' cfg line rides along: with it, the Arena's hammer gives the stand-in
    # Round 143: and the espers as items, with Titan's item
    inbox(f"seed\tS107{keyitems}:0:1\ncfg\topenworld\t1\ncfg\tkeyitems\t{keyitems}\ncfg\tespers\t{keyitems}\n"
          f"cfg\tesperitems\t{keyitems}\nitem\t0\tesper\t431040\t1\tTitan\n", "w")
    L, G = boot5("SD_107_" + keyitems, "0", {})
    L.globals().G = G
    L.execute(SCALE_STUB)
    L.execute("""G.flags107, G.flagSets, G.rowPatches, G.triggerCalls = {}, 0, 0, 0
function G.GetFlag(i) return G.flags107[i] == true end
function G.SetFlag(i, on) G.flags107[i] = on; G.flagSets = G.flagSets + 1; return "ok", "" end
function G.ThroneKeyRowsPatch() G.rowPatches = G.rowPatches + 1; return 4 end
G.GAIA_HAMMER = { item = 10499, rows = {} }
function G.RowItemToStandIn(rows, item) G.hammerPatches = (G.hammerPatches or 0) + 1; return 2 end
function G.ThroneKeyTriggerOff() G.triggerCalls = G.triggerCalls + 1; return 0 end
G.esperGrants, G.esperRowPatches = {}, 0
function G.GrantEsper(id) G.esperGrants[#G.esperGrants + 1] = id; return true, 2 end
function G.EsperRowsPatch() G.esperRowPatches = G.esperRowPatches + 1; return 6 end
function G.SummonsTick(siren) G.summonsSiren = siren; return {} end
G.ESPER = { locations = { { key = "summon:91", flag = 91 } } }
G.map = 2030""")
    G.chests = L.table()
    G.story = 8000
    tick(12)
    assert L.eval(f"G.flags107[{VISION_MOOGLE_FLAG}]") is True, "the Moogle shows"
    assert L.eval(f"G.flags107[{MOOGLE_SCENE_SEEN}]") is True, "no Grandport scene at the first Moogle"
    assert G.flagSets == 2, G.flagSets
    sets = G.flagSets
    tick(8)
    assert G.flagSets == sets, "set once"
    assert G.triggerCalls == 0, "not off Zoldaad Castle"
    G.map = ZOLDAAD_CASTLE
    tick(8)
    if keyitems == "1":
        assert G.rowPatches >= 1 and G.triggerCalls >= 1, (G.rowPatches, G.triggerCalls)
    else:
        assert G.rowPatches == 0 and G.triggerCalls == 0, "key items not in the pool: the game's own key stays"
    assert (G.hammerPatches or 0) == (1 if keyitems == "1" else 0), G.hammerPatches
    TITAN_SUMMON = 431040
    assert list(G.esperGrants.values()) == [TITAN_SUMMON], "the esper item, once"
    assert G.esperRowPatches == (1 if keyitems == "1" else 0), G.esperRowPatches
    assert G.summonsSiren is False, "the bosses are off: Siren was there from the start"
    # Carbuncle's quest, by the flag its last row sets, with the espers as items
    CARBUNCLE_DONE = 91
    L.execute(f"G.flags107[{CARBUNCLE_DONE}] = true")
    tick(8)
    assert ("check\tsummon:91\n" in read("ap_out.txt")) == (keyitems == "1"), read("ap_out.txt")
inbox("seed\tS107v:0:1\ncfg\topenworld\t1\n", "w")
L, G = boot5("SD_107_v0311", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute(f"""G.flags107, G.flagSets = {{ [{VISION_MOOGLE_FLAG}] = true }}, 0
function G.GetFlag(i) return G.flags107[i] == true end
function G.SetFlag(i, on) G.flags107[i] = on; G.flagSets = G.flagSets + 1; return "ok", "" end
G.map = 2030""")
G.chests = L.table()
G.story = 8000
tick(12)
assert L.eval(f"G.flags107[{MOOGLE_SCENE_SEEN}]") is True and G.flagSets == 1, "a v0.31.1 save gets 145 alone"
print("throne key and vision moogle: ok")

# Round 189 (idea 28): shuffled party skills. A skill item is unit * 1000000 + skill; two
# Progressive Rain Skills are Rain's first two skills in level order. A reached skill's level sends
# its check; the level tables get the seed's cutoff. A seed with no skill shuffle touches nothing.
FINA_CURE, RAIN_FIRE, RAIN_TACKLE, RAIN_PROVOKE, SKILL_CUTOFF = 1003210010, 220010, 401080, 401090, 40
SKILL_STUB = f"""G.synced, G.reachedKeys = {{}}, {{ "skill:1003:210010" }}
G.PARTY_SKILLS = {{ [1001] = {{ levels = "Rain", skills = {{ {{ skill = {RAIN_FIRE}, level = 1, order = 1 }},
  {{ skill = {RAIN_TACKLE}, level = 3, order = 2 }}, {{ skill = {RAIN_PROVOKE}, level = 6, order = 3 }} }} }} }}
function G.SyncPartySkills(held, cutoff, chaos) G.synced[#G.synced + 1] = {{ held = held, cutoff = cutoff, chaos = chaos }}; return {{}}, {{}} end
function G.SkillsReached(cutoff) G.reachedCutoff = cutoff; return G.reachedKeys end
function G.LevelTableRows(on, cutoff, showUnit) G.rows = {{ on = on, cutoff = cutoff or false, showUnit = showUnit or false }}; return 0 end
G.hookCalls, G.LEVELUP = 0, {{}}
function G.LevelUpHooks() G.hookCalls = G.hookCalls + 1; return {{}} end
function G.GrantStoryAbilities(cutoff) G.storyCutoff = cutoff or false; return {{}} end
G.map = 2030"""
inbox(f"seed\tS189:0:1\ncfg\topenworld\t1\ncfg\tskills\t1\ncfg\tskillcutoff\t{SKILL_CUTOFF}\ncfg\tskillitems\t1\n"
      f"item\t0\tskill\t{FINA_CURE}\t1\tFina: Cure\nitem\t1\tprogskill\t1001\t1\tProgressive Rain Skill\n"
      f"item\t2\tprogskill\t1001\t1\tProgressive Rain Skill\n"
      + b64_scout("skill:1003:210010", "Hookshot", "Alice", 1, 0) + b64_scout("skill:1001:401080", "Tent", "Jones", 0, 1), "w")
L, G = boot5("SD_189", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute(SKILL_STUB)
G.chests = L.table()
G.story = 8000
tick(12)
last = G.synced[len(G.synced)]
assert last.cutoff == SKILL_CUTOFF
assert last.held[1003][FINA_CURE % 1000000] and last.held[1001][RAIN_FIRE] and last.held[1001][RAIN_TACKLE]
assert not last.held[1001][RAIN_PROVOKE], "two copies: the first two"
assert "check\tskill:1003:210010\n" in read("ap_out.txt") and G.reachedCutoff == SKILL_CUTOFF
assert G.rows.on is True and G.rows.cutoff == SKILL_CUTOFF and G.storyCutoff == SKILL_CUTOFF
assert G.rows.showUnit is False, "the level rows keep their shuffled slots out"
# Round 191 (the user): the Level Up window shows each skill location's scout.
assert G.LEVELUP.cutoff == SKILL_CUTOFF and G.hookCalls > 0 and G.LEVELUP.logo.endswith("archipelago_logo.png")
assert G.LEVELUP.spans["skill:1003:210010"].show == "Alice's Hookshot"
assert G.LEVELUP.spans["skill:1001:401080"].show == "Tent", "one's own item has no owner"
inbox("seed\tS189off:0:1\ncfg\topenworld\t1\n", "w")
L, G = boot5("SD_189_off", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute(SKILL_STUB)
G.chests = L.table()
G.story = 8000
tick(12)
assert len(G.synced) == 0 and G.reachedCutoff is None and "skill:" not in read("ap_out.txt")
assert G.rows.on is True and G.rows.cutoff is False and G.LEVELUP.cutoff is None
# Round 191 (chaos): Rain's first slot (Fire's) was dealt Fina's Cure, so one copy teaches Cure.
CHAOS_CURE = FINA_CURE % 1000000
inbox(f"seed\tS191:0:1\ncfg\topenworld\t1\ncfg\tskills\t2\ncfg\tskillcutoff\t{SKILL_CUTOFF}\ncfg\tskillitems\t1\n"
      f"cfg\tskilldeal\t1001:{RAIN_FIRE}={CHAOS_CURE},1001:{RAIN_TACKLE}={RAIN_FIRE}\n"
      f"item\t0\tprogskill\t1001\t1\tProgressive Rain Skill\n", "w")
L, G = boot5("SD_191", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute(SKILL_STUB)
G.chests = L.table()
G.story = 8000
tick(12)
last = G.synced[len(G.synced)]
assert last.chaos is True and last.held[1001][CHAOS_CURE] and not last.held[1001][RAIN_FIRE]
print("party skills: ok")

# Round 198 (idea 28): Vision awakening. An awaken item is vision * 10 + level, or level 0 for the
# Vision's next one; the gate gets what is held, and the moogle's awakenings send their checks. A
# seed with no awakening shuffle gates nothing and puts the game's rows back.
AMELIA, ONION_KNIGHT = 13017, 13102
FAKE_AWAKENING = """package.loaded.awakening = { gates = {}, reached = { "awaken:13017:1" } }
local A = package.loaded.awakening
function A.setup() end
function A.Tick() return 0 end
function A.Command() return "" end
A.SCREEN, A.moogle = "WBP_VisionUpgradeLayout_C", false
function A.Gate(held, deal, moogle)
    A.gates[#A.gates + 1] = held or false; A.deal = deal or false; A.moogleArg = moogle or false
    return 0
end
function A.Reached() return A.reached end
A.rankGates, A.ranksReached, A.seen = {}, { "rank:13017:5" }, "1001:13017"
function A.GateRanks(held, cutoff, users, menu, deal)
    A.rankGates[#A.rankGates + 1] = { held = held or false, cutoff = cutoff or false, users = users or false, menu = menu or false,
                                        deal = deal or false }
    return A.rankWrites or 0
end
function A.RankUsers() return { [13017] = 1001 }, A.seen end
function A.RanksReached(cutoff, each) A.reachedArgs = { cutoff, each } return A.ranksReached end
function A.RefreshCosts() A.costs = (A.costs or 0) + 1 return 1 end
function A.Stars(heldNow, scout) A.starred, A.scout = heldNow(), scout return 1 end
local List = {}
package.loaded.mastery_list = List
function List.setup(h) List.info, List.result = h.info, h.result end
function List.Prepare() List.prepared = List.registered == nil or List.prepared end
function List.Register() List.registered = (List.registered or 0) + 1 return {} end"""
inbox(f"seed\tS198:0:1\ncfg\topenworld\t1\ncfg\tawaken\t1\n"
      f"item\t0\tawaken\t{AMELIA * 10}\t1\tProgressive Amelia Awakening\n"
      f"item\t1\tawaken\t{AMELIA * 10}\t1\tProgressive Amelia Awakening\n"
      f"item\t2\tawaken\t{ONION_KNIGHT * 10 + 3}\t1\tOnion Knight: Awakening 3\n", "w")
L, G = boot5("SD_198", "0", {}, FAKE_AWAKENING)
L.globals().G = G
L.execute(SCALE_STUB)
G.chests = L.table()
G.story, G.map = 8000, 2030
tick(24)   # the gate's tick is the 3rd of 10, in seedExtrasTick's odd ticks: 13 and 23 once the save is linked
gates = L.eval("package.loaded.awakening.gates")
last = gates[len(gates)]
assert last[AMELIA][1] and last[AMELIA][2] and not last[AMELIA][3], "two progressive copies: levels 1 and 2"
assert last[ONION_KNIGHT][3] and not last[ONION_KNIGHT][1], "one level's own item"
assert "check\tawaken:13017:1\n" in read("ap_out.txt")
assert L.eval("package.loaded.awakening.deal") is False, "vanilla: no deal"
# Round 201 (chaos): cfg awakendeal reaches the gate as deal[vision][level + 1], slots in order.
FIRE, FIRA, STONE, DUAL_GUNS = 220010, 220020, 220210, 1443
inbox(f"seed\tS201:0:1\ncfg\topenworld\t1\ncfg\tawaken\t2\n"
      f"cfg\tawakendeal\t{AMELIA}={FIRA}.{DUAL_GUNS}/{FIRE}.{STONE}/{STONE}/{FIRE},{ONION_KNIGHT}={FIRE}///\n", "w")
L, G = boot5("SD_201", "0", {}, FAKE_AWAKENING)
L.globals().G = G
L.execute(SCALE_STUB)
G.chests = L.table()
G.story, G.map = 8000, 2030
tick(24)
deal = L.eval("package.loaded.awakening.deal")
assert list(deal[AMELIA][1].values()) == [FIRA, DUAL_GUNS] and list(deal[AMELIA][2].values()) == [FIRE, STONE]
assert list(deal[AMELIA][4].values()) == [FIRE]
assert list(deal[ONION_KNIGHT][1].values()) == [FIRE] and len(deal[ONION_KNIGHT][2]) == 0 and len(deal[ONION_KNIGHT]) == 4
# Round 202: the fast tick gates again as the moogle's screen opens and closes, and the slow tick
# passes what it saw.
n = len(L.eval("package.loaded.awakening.gates"))
L.execute("fastFn()")
assert len(L.eval("package.loaded.awakening.gates")) == n, "no screen: nothing to do"
G.shown = L.table_from({"WBP_VisionUpgradeLayout_C": True})
L.execute("fastFn()")
assert len(L.eval("package.loaded.awakening.gates")) == n + 1 and L.eval("package.loaded.awakening.moogleArg") is True
L.execute("fastFn()")
assert len(L.eval("package.loaded.awakening.gates")) == n + 1, "still open: once"
# Round 208: an awakening given there sends its check within half a second
L.execute("table.insert(package.loaded.awakening.reached, 'awaken:13017:2') for i = 1, 5 do fastFn() end")
assert "check\tawaken:13017:2\n" in read("ap_out.txt")
tick(10)
assert L.eval("package.loaded.awakening.moogleArg") is True, "the slow tick keeps the game's values while it is open"
G.shown = None
L.execute("fastFn()")
assert L.eval("package.loaded.awakening.moogleArg") is False and L.eval("package.loaded.awakening.moogle") is False
assert L.eval("package.loaded.awakening.costs") == 1, "round 204: the cards' prices, as the screen opens only"
# Round 203: the fast tick draws the star rows with what is received.
assert L.eval("package.loaded.awakening.starred") is not None
# Round 209: and with what each awakening's check holds.
inbox(f"scout\tawaken:{AMELIA}:2\tLongshot\tRat2\t1\t0\n")
tick(2)
scout = L.eval("package.loaded.awakening.scout")
span = scout(f"awaken:{AMELIA}:2")
assert (span.show, span.text, span.flags) == ("Rat2's Longshot", "Longshot", 1) and scout(f"awaken:{AMELIA}:3") is None
# The pop-up hooks whose class is not loaded are looked for once in 10 fast ticks, not each time.
G.POPUP_COLORS.instant, G.popupHookTries = True, 0
for _ in range(20):
    L.execute("fastFn()")
assert G.popupHookTries == 2, G.popupHookTries
# Round 226 (idea 30): Librasanity. Everyone learns Libra from the start (cfg libra 0), once its item is
# in (1), or never (2), and the scans the save has go out. MRP goes to the worn Visions, or comes as gil.
FAKE_LIBRA = FAKE_AWAKENING + """
A.given = {}
function A.AddMastery(n) A.given[#A.given + 1] = n return A.nobody and {} or { "1001: 13017 0 -> " .. n } end
package.loaded.libra = { LIBRA = 210220, MEMBERS = { 1001, 1005 }, taught = 0, marked = 0 }
local B = package.loaded.libra
function B.setup() end
function B.Teach() B.taught = B.taught + 1 return {} end
function B.TakeAway() B.takenAway = (B.takenAway or 0) + 1 return {} end
function B.Reached() return { "scan:2" } end
function B.Mark(only, scanned) assert(only == nil and scanned) B.marked = B.marked + 1 return 596 end"""


def libra_boot(name, lines):
    inbox(f"seed\t{name}:0:1\ncfg\topenworld\t1\n" + lines, "w")
    L, G = boot5("SD_" + name, "0", {}, FAKE_LIBRA)
    L.globals().G = G
    L.execute(SCALE_STUB)
    L.execute("G.gil = {} function G.GrantGil(n) G.gil[#G.gil + 1] = n return 'ok', '' end")
    G.chests = L.table()
    G.story, G.map = 8000, 2030
    return L, G


L, G = libra_boot("S226", "cfg\tlibrasanity\t1\ncfg\tlibra\t0\nitem\t0\tmrp\t150\t1\t150 MRP\n")
tick(24)
L.execute("fastFn()")
assert L.eval("package.loaded.libra.taught") > 0 and L.eval("package.loaded.libra.marked") == 0
assert "check\tscan:2\n" in read("ap_out.txt")
assert list(L.eval("package.loaded.awakening.given").values()) == [150] and len(G.gil) == 0
L.execute("package.loaded.awakening.nobody = true")
inbox("item\t1\tmrp\t50\t1\t50 MRP\n")
tick(4)
assert list(G.gil.values()) == [1000], "nobody wears a Vision: 20 gil a point"
# the item: nobody is taught before it, everyone after
L, G = libra_boot("S226item", "cfg\tlibrasanity\t1\ncfg\tlibra\t1\n")
tick(24)
assert L.eval("package.loaded.libra.taught") == 0
# Round 227 (the user): before it Libra is off every member, the level tables and the Visions' rows
assert L.eval("package.loaded.libra.takenAway") > 0 and L.eval("package.loaded.awakening.blank") == 210220
assert G.blankSkill == 210220
inbox("item\t0\tlibra\t210220\t1\tLibra\n")
tick(24)
assert L.eval("package.loaded.libra.taught") > 1, "as it comes, and again for a save loaded later"
assert L.eval("package.loaded.awakening.blank") is None, "the Visions' own again"
assert G.blankSkill == 210220, "a level would give it to Nichol a second time"
taken = L.eval("package.loaded.libra.takenAway")
tick(20)
assert L.eval("package.loaded.libra.takenAway") == taken
# Nichol's progressive skills pass over Libra, his second: two copies are his first and third
NICHOL_SKILLS = """G.PARTY_SKILLS = { [1005] = { levels = "Nichol", skills = { { skill = 405060, level = 1, order = 1 },
  { skill = 210220, level = 2, order = 2 }, { skill = 220130, level = 3, order = 3 }, { skill = 401090, level = 6, order = 4 } } } }"""
for libra, taught in ((1, [405060, 220130]), (0, [405060, 210220])):
    L, G = libra_boot(f"S227prog{libra}", f"cfg\tlibrasanity\t1\ncfg\tlibra\t{libra}\ncfg\tskills\t1\ncfg\tskillcutoff\t{SKILL_CUTOFF}\n"
                      "cfg\tskillitems\t1\n" + "".join(f"item\t{n}\tprogskill\t1005\t1\tProgressive Nichol Skill\n" for n in range(2)))
    L.execute(SKILL_STUB)
    L.execute(NICHOL_SKILLS)
    tick(12)
    assert sorted(G.synced[len(G.synced)].held[1005].keys()) == sorted(taught), libra
# with the party skills shuffled, the sync that takes skills off leaves Libra on
L, G = libra_boot("S226skills", f"cfg\tlibrasanity\t1\ncfg\tlibra\t0\ncfg\tskills\t1\ncfg\tskillcutoff\t{SKILL_CUTOFF}\n")
L.execute(SKILL_STUB)
tick(12)
held = G.synced[len(G.synced)].held
assert held[1001][210220] and held[1005][210220]
# vanilla: only those who have it in the game, and no scans without librasanity
L, G = libra_boot("S226vanilla", "cfg\tlibrasanity\t1\ncfg\tlibra\t2\n")
tick(24)
assert L.eval("package.loaded.libra.taught") == 0 and L.eval("package.loaded.libra.takenAway") is None and G.blankSkill is None
L, G = libra_boot("S226off", "cfg\tscanned\t1\n")
tick(44)
L.execute("fastFn()")
assert L.eval("package.loaded.libra.taught") == 0 and "scan:" not in read("ap_out.txt")
assert L.eval("package.loaded.libra.marked") == 1, "every enemy scanned, once for the save"
print("librasanity: ok")

inbox("seed\tS198off:0:1\ncfg\topenworld\t1\n", "w")
L, G = boot5("SD_198_off", "0", {}, FAKE_AWAKENING)
L.globals().G = G
L.execute(SCALE_STUB)
G.chests = L.table()
G.story, G.map = 8000, 2030
tick(24)
gates = L.eval("package.loaded.awakening.gates")
assert len(gates) > 0 and all(g is False for g in gates.values()), "the game's rows, with nothing gated"
L.execute("fastFn()")
assert L.eval("package.loaded.awakening.starred") is None, "the game's stars"
assert "awaken:" not in read("ap_out.txt")
rank_gates = L.eval("package.loaded.awakening.rankGates")
assert len(rank_gates) > 0 and all(g.held is False for g in rank_gates.values()) and "rank:" not in read("ap_out.txt")
assert L.eval("package.loaded.mastery_list.registered") is None and L.eval("package.loaded.mastery_list.info()") is None
print("vision awakening: ok")

# Round 206 (idea 28): Mastery Ranks. A rank item is unit * 1000000 + vision * 10 + rank, unit 0 for
# everyone. The gate gets what is held, the seed's cutoff and, with each member's items their own, who
# uses each Vision; the fast tick runs it again when a Vision changes hands.
RANK_CUTOFF, LID = 7, 1004
inbox(f"seed\tS206:0:1\ncfg\topenworld\t1\ncfg\tranks\t1\ncfg\trankeach\t0\ncfg\trankcutoff\t{RANK_CUTOFF}\n"
      f"item\t0\trank\t{AMELIA * 10 + 5}\t1\tAmelia: Mastery Rank 5\n"
      "scout\trank:13017:5\tHookshot\tAlice\t1\t0\nscout\trank:13017:1\tTent\tRat\t0\t1\n", "w")
L, G = boot5("SD_206", "0", {}, FAKE_AWAKENING)
L.globals().G = G
L.execute(SCALE_STUB)
G.chests = L.table()
G.story, G.map = 8000, 2030
tick(24)
rank_gates = L.eval("package.loaded.awakening.rankGates")
last = rank_gates[len(rank_gates)]
assert last.held[0][AMELIA][5] and not last.held[0][AMELIA][1] and last.cutoff == RANK_CUTOFF and last.users is False
assert last.deal is False, "vanilla: no deal"
assert "check\trank:13017:5\n" in read("ap_out.txt")
# Round 207: what the Mastery Bonuses list shows
assert L.eval("package.loaded.mastery_list.registered") > 0
assert L.eval("package.loaded.mastery_list.prepared") is True, "what a draw needs is loaded before the hooks are there"
info = L.eval("package.loaded.mastery_list.info()")
assert info.cutoff == RANK_CUTOFF and info.each is False and info.held[0][AMELIA][5] is True
hookshot = info.scout("rank:13017:5")
assert (hookshot.show, hookshot.text, hookshot.flags) == ("Alice's Hookshot", "Hookshot", 1)
assert info.scout("rank:13017:1").show == "Tent" and info.scout("rank:13017:3") is None
assert list(L.eval("package.loaded.awakening.reachedArgs").values()) == [RANK_CUTOFF, False]
# Round 208: checks go out on the next fast tick when something says one may be there, not up to 5 s on
L.execute("package.loaded.awakening.ranksReached = { 'rank:13017:5', 'rank:13017:7' } fastFn()")
assert "rank:13017:7" not in read("ap_out.txt"), "the fast tick does not look by itself"
L.execute("package.loaded.mastery_list.result() fastFn()")
assert "check\trank:13017:7\n" in read("ap_out.txt"), "a battle result's list was drawn"
L.execute("""table.insert(package.loaded.awakening.ranksReached, "rank:13017:3")
stubField = G.OnField
function G.OnField() return false end""")
tick(1)
L.execute("fastFn() G.OnField = stubField")
assert "rank:13017:3" not in read("ap_out.txt")
tick(1)
L.execute("fastFn()")
assert "check\trank:13017:3\n" in read("ap_out.txt"), "back on the field"
rank_gates = L.eval("package.loaded.awakening.rankGates")
n = len(rank_gates)
L.execute("package.loaded.awakening.seen = '1004:13017' fastFn()")
assert len(L.eval("package.loaded.awakening.rankGates")) == n, "everyone's items: no user to follow"
inbox(f"seed\tS206each:0:1\ncfg\topenworld\t1\ncfg\tranks\t1\ncfg\trankeach\t1\ncfg\trankcutoff\t{RANK_CUTOFF}\n"
      f"item\t0\trank\t{LID * 1000000 + AMELIA * 10 + 3}\t1\tAmelia: Mastery Rank 3 (Lid)\n", "w")
L, G = boot5("SD_206_each", "0", {}, FAKE_AWAKENING)
L.globals().G = G
L.execute(SCALE_STUB)
G.chests = L.table()
G.story, G.map = 8000, 2030
tick(24)
rank_gates = L.eval("package.loaded.awakening.rankGates")
last = rank_gates[len(rank_gates)]
assert last.held[LID][AMELIA][3] and last.users[AMELIA] == 1001
assert list(L.eval("package.loaded.awakening.reachedArgs").values()) == [RANK_CUTOFF, True]
n = len(rank_gates)
L.execute("fastFn()")
assert len(L.eval("package.loaded.awakening.rankGates")) == n, "the same users: nothing to do"
L.execute("package.loaded.awakening.seen = '1004:13017' fastFn() fastFn()")
assert len(L.eval("package.loaded.awakening.rankGates")) == n + 1, "a Vision changed hands: once"
# Round 210: the ability menu gets the rows of the member it is open on, and reads them again
n += 1
G.equipMenu = LID
L.execute("package.loaded.awakening.rankWrites = 3 fastFn() fastFn()")
rank_gates = L.eval("package.loaded.awakening.rankGates")
assert len(rank_gates) == n + 1 and rank_gates[n + 1].menu == LID, "the menu opened: once"
assert list(G.refreshed.values()) == [LID]
G.equipMenu = 1001
L.execute("package.loaded.awakening.rankWrites = 0 fastFn()")
assert L.eval("package.loaded.awakening.rankGates")[n + 2].menu == 1001
assert len(G.refreshed) == 1, "the same rows: the list is right as it is"
tick(10)
rank_gates = L.eval("package.loaded.awakening.rankGates")
assert len(rank_gates) == n + 3 and rank_gates[n + 3].menu == 1001, "the slow tick keeps them while it is open"
G.equipMenu = None
L.execute("package.loaded.awakening.rankWrites = 3 fastFn() fastFn()")
rank_gates = L.eval("package.loaded.awakening.rankGates")
assert len(rank_gates) == n + 4 and rank_gates[n + 4].menu is False, "closed: the wearers' rows, for battle"
assert len(G.refreshed) == 1
# Round 222 (the user): a Progressive item (rank 0) is the next rank with a skill, for everyone's items
# and each member's own. A rank held by its own item (the server's !getitem) is passed over.
PROGRESSIVE = 0
inbox(f"seed\tS222:0:1\ncfg\topenworld\t1\ncfg\tranks\t1\ncfg\trankeach\t1\ncfg\trankcutoff\t{RANK_CUTOFF}\n"
      + "".join(f"item\t{i}\trank\t{unit * 1000000 + vision * 10 + rank}\t1\tx\n" for i, (unit, vision, rank) in enumerate((
          (LID, AMELIA, PROGRESSIVE), (LID, AMELIA, PROGRESSIVE), (0, AMELIA, 3), (0, AMELIA, PROGRESSIVE),
          (0, AMELIA, PROGRESSIVE), (LID, ONION_KNIGHT, PROGRESSIVE)))), "w")
L, G = boot5("SD_222", "0", {}, FAKE_AWAKENING)
L.globals().G = G
L.execute(SCALE_STUB)
G.chests = L.table()
G.story, G.map = 8000, 2030
tick(24)
held = L.eval("package.loaded.mastery_list.info()").held
assert set(held[LID][AMELIA]) == {1, 3} and set(held[LID][ONION_KNIGHT]) == {1}, "each member's own, in order"
assert set(held[0][AMELIA]) == {1, 3, 5}, set(held[0][AMELIA])
# Round 211 (chaos): cfg rankdeal reaches the gate and the Mastery Bonuses list as deal[vision][rank]
GUARD, CHAKRA = 400640, 400440
inbox(f"seed\tS211:0:1\ncfg\topenworld\t1\ncfg\tranks\t2\ncfg\trankeach\t0\ncfg\trankcutoff\t{RANK_CUTOFF}\n"
      f"cfg\trankdeal\t{AMELIA}=1:{GUARD}.3:{CHAKRA},{ONION_KNIGHT}=1:{DUAL_GUNS}\n", "w")
L, G = boot5("SD_211", "0", {}, FAKE_AWAKENING)
L.globals().G = G
L.execute(SCALE_STUB)
G.chests = L.table()
G.story, G.map = 8000, 2030
tick(24)
rank_gates = L.eval("package.loaded.awakening.rankGates")
for deal in (rank_gates[len(rank_gates)].deal, L.eval("package.loaded.mastery_list.info()").deal):
    assert dict(deal[AMELIA].items()) == {1: GUARD, 3: CHAKRA} and dict(deal[ONION_KNIGHT].items()) == {1: DUAL_GUNS}
print("mastery ranks: ok")

# Round 108 (the key item audit): with the key items in the pool, the man by Sian's inn is rewritten
# on map 2170 only. With them not shuffled, the Dungeon Key is given in Zoldaad Dungeon while not
# held. Maps of locked continents are marked not visited on every pass.
SIAN, ZOLDAAD_DUNGEON, DUNGEON_KEY = 2170, 3150, 20019
for keyitems in ("1", "0"):
    inbox(f"seed\tS108{keyitems}:0:1\ncfg\topenworld\t1\ncfg\tkeyitems\t{keyitems}\n", "w")
    L, G = boot5("SD_108_" + keyitems, "0", {})
    L.globals().G = G
    L.execute(SCALE_STUB)
    L.execute(CAPTURE)
    L.execute("""G.manCalls, G.unvisits, G.held108, G.grants108 = 0, 0, {}, 0
function G.CabinKeyManOff() G.manCalls = G.manCalls + 1; return 1 end
function G.UnvisitLocked() G.unvisits = G.unvisits + 1; return G.unvisits == 1 and { 2030 } or {} end
function G.HeldCount(id) return G.held108[id] or 0 end
local grant = G.GrantItem
function G.GrantItem(id, n)
  if id ~= 20019 then return grant(id, n) end
  G.grants108 = G.grants108 + 1; G.held108[id] = (G.held108[id] or 0) + n; return "ok", ""
end
G.map = 2030""")
    G.chests = L.table()
    G.story = 8000
    tick(8)
    assert G.unvisits >= 1, "every pass"
    assert sum("2030 not walked in or on locked continents" in l for l in logs()) == 1, "logged once"
    assert G.manCalls == 0 and G.grants108 == 0, "not on their maps"
    G.map = SIAN
    tick(4)
    G.map = ZOLDAAD_DUNGEON
    tick(8)
    if keyitems == "1":
        assert G.manCalls >= 1, "the man stops giving the key"
        assert G.grants108 == 0, "the pool's key is the only one"
    else:
        assert G.manCalls == 0, "key items not in the pool: the man gives his key"
        assert G.grants108 == 1 and L.eval(f"G.held108[{DUNGEON_KEY}]") == 1, "given once, then held"
print("cabin key, dungeon key and locked maps: ok")

# Round 78: side quests. A quest's check is its counter at or past the value its reward row
# writes (Rear Support, Ahoy!: progress 28 at 40). The Mechabo counter (16) starts at 10 on an
# open world seed's save, with or without the quests, and is left alone once it moves.
ZILE_COUNTER, ZILE_REWARD = 28, 40
MECHABO_COUNTER, MECHABO_REQUEST, MECHABO_LATER = 16, 10, 30
inbox("seed\tS78q:0:1\ncfg\topenworld\t1\ncfg\tquests\t1\n", "w")
L, G = boot5("SD_QUESTS", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
G.chests = L.table()
G.story = 8000
tick(12)
assert G.questPatches and G.questPatches >= 1, "the reward rows lose the location's item"
assert L.eval(f"G.progress[{MECHABO_COUNTER}]") == MECHABO_REQUEST, "Verun's repair request"
L.execute(f"G.progress[{ZILE_COUNTER}] = {ZILE_REWARD - 10}")
tick(12)
assert "quest:13" not in read("ap_out.txt"), "a step before the reward is no check"
# Round 78: the reward scene can run past a minute before its pop-up comes (a character quest's
# stat bonus). The pop-up waits through the scene and gives up only after time on the field.
inbox(b64_scout("quest:13", "Hookshot", "Alice", 1, 0))
tick(2)
REWARD_SCENE_TICKS, FIELD_WAIT_TICKS = 200, 60          # 100 s of scene; BOSS_POPUP_TRIES
G.popupReady, G.onField, G.popups = False, False, L.table()
L.execute(f"G.progress[{ZILE_COUNTER}] = {ZILE_REWARD}; G.progress[{MECHABO_COUNTER}] = {MECHABO_LATER}")
tick(REWARD_SCENE_TICKS)
assert "check\tquest:13\n" in read("ap_out.txt") and "quest:34" not in read("ap_out.txt"), read("ap_out.txt")[-200:]
assert "quest2:13" not in read("ap_out.txt") and not G.questSecond, "a seed with no second rewards: no second check"
G.popupReady = True
tick(1)
assert list(G.popups.values()) == ["You found Alice's:\nHookshot"], list(G.popups.values())
G.onField = True
assert L.eval(f"G.progress[{MECHABO_COUNTER}]") == MECHABO_LATER, "the counter is set only at 0"
# Round 79: Token Legacy's row sets its counter only after its pop-ups. While the counter reads
# the value before, an item pop-up in an event on the reward map is the quest's; the check later
# leaves it alone. The same counter value elsewhere, or on the field, writes nothing.
TOKEN_COUNTER, TOKEN_BEFORE, TOKEN_REWARD = 7, 50, 60
ZOLDAAD_CASTLE_MAP, ELSEWHERE_MAP = 3160, 2102
inbox(b64_scout("quest:6", "Seraphim Bow", "Alice", 1, 0))
tick(2)
written = len(G.popups)
L.execute(f"G.progress[{TOKEN_COUNTER}] = {TOKEN_BEFORE}")
G.map, G.onField, G.popupReady = ELSEWHERE_MAP, False, True
tick(2)
assert len(G.popups) == written, "not on the reward map"
G.map, G.onField = ZOLDAAD_CASTLE_MAP, True
tick(2)
assert len(G.popups) == written, "on the field"
G.onField, G.popupReady = False, False
tick(4)
assert len(G.popups) == written, "no pop-up yet"
G.popupReady = True
tick(1)
assert len(G.popups) == written + 1 and G.popups[written + 1] == "You found Alice's:\nSeraphim Bow", list(G.popups.values())
assert "quest:6" not in read("ap_out.txt"), "the check waits for the counter"
L.execute(f"G.progress[{TOKEN_COUNTER}] = {TOKEN_REWARD}")
tick(4)
assert "check\tquest:6\n" in read("ap_out.txt"), read("ap_out.txt")[-200:]
assert len(G.popups) == written + 1, "the check writes no second pop-up"
G.onField = True
# Round 89: Token Legacy played again from an older save of the seed, its check sent already, gets
# its pop-up again; once for that load
L.execute("G.stamps['SD_QUESTS_OLDER'] = G.stamps[G.saveObj]")
load(G, "SD_QUESTS_OLDER", "0")
L.execute(f"G.progress[{TOKEN_COUNTER}] = {TOKEN_BEFORE}")
G.map, G.onField, G.popupReady = ZOLDAAD_CASTLE_MAP, False, True
tick(3)
assert len(G.popups) == written + 2 and G.popups[written + 2] == "You found Alice's:\nSeraphim Bow", list(G.popups.values())
L.execute(f"G.progress[{TOKEN_COUNTER}] = {TOKEN_REWARD}")
G.onField = True
tick(2)
# Round 89 (the user): an item line's flags and name, and a sent item's, colour its name in the feed
L.execute("G.feedReady = true; G.feed = {}; G.feedSpans = {}")
applied = [int(line.split("\t")[1]) for line in read("ap_out.txt").splitlines() if line.startswith("applied\t")]
inbox(f"item\t{max(applied, default=-1) + 1}\titem\t1\t1\tHookshot from Alice\t1\tHookshot\n", "a")
inbox("msg\tSent Ether to Bob\tEther\t2\n", "a")
tick(4)
assert L.eval("G.feedSpans['Received Hookshot from Alice']") == "Hookshot/1", list(G.feed.values())
assert L.eval("G.feedSpans['Sent Ether to Bob']") == "Ether/2", list(G.feed.values())
# Round 91 probes: ffrap_popup colors on traces the next coloured pop-up; ffrap_quest colors on
# hands the quest rewards' spans, by label, to the Quests screen each second
L.execute('commands["ffrap_popup"]("ffrap_popup", {"colors", "on"})')
assert L.eval("package.loaded.game.POPUP_COLORS.on") is True and L.eval("type(package.loaded.game.POPUP_COLORS.trace)") == "function"
L.execute('commands["ffrap_popup"]("ffrap_popup", {"colors", "off"})')
assert L.eval("package.loaded.game.POPUP_COLORS.trace") is None
# Round 88: Mog Tag's tiers run at either of two counter values, while flag 545 (the chase) is on;
# its Potion pop-up came before the check, so the early pop-up writes it
L.execute(CAPTURE)
L.execute("""
  G.QUESTS[#G.QUESTS + 1] = { key = "quest:34", counter = 44, value = 20, map = 2130, before = { 0, 10 },
                              flags = { 545 }, rows = { "SubEv_C05_MogChase_06_NPC01_01" } }
  G.flagsOn = {}
  local oldFlag = G.GetFlag
  function G.GetFlag(i) if G.flagsOn[i] ~= nil then return G.flagsOn[i] end return oldFlag(i) end
""")
MOG_COUNTER, MOG_FIRST_TIER_BEFORE, MOG_CHASE_FLAG, MYSIDIA_MAP = 44, 10, 545, 2130
inbox(b64_scout("quest:34", "Mirage Jacket", "Alice", 1, 0))
tick(2)
written = len(G.popups)
L.execute(f"G.progress[{MOG_COUNTER}] = {MOG_FIRST_TIER_BEFORE}")
G.map, G.onField, G.popupReady = MYSIDIA_MAP, False, True
tick(2)
assert len(G.popups) == written, "no chase on: another pop-up in Mysidia is not Mog Tag's"
L.execute(f"G.flagsOn[{MOG_CHASE_FLAG}] = true")
tick(2)
assert len(G.popups) == written + 1 and G.popups[written + 1] == "You found Alice's:\nMirage Jacket", list(G.popups.values())
G.onField = True
# Round 88 (the user): the Quests screen's Rewards name what each quest location holds
tick(70)
assert L.eval("G.prizes['quest:34']") == "Alice's Mirage Jacket" and L.eval("G.prizes['quest:6']") == "Alice's Seraphim Bow"
assert any("quest rewards show the location's item" in s for s in logs()), logs()
L.execute('commands["ffrap_quest"]("ffrap_quest", {"colors", "on"})')
tick(4)
assert L.eval("G.questSpans[\"Alice's Mirage Jacket\"].text") == "Mirage Jacket" and L.eval("G.questSpans[\"Alice's Mirage Jacket\"].flags") == 1
assert any("quest colours: coloured: " in s for s in logs()), logs()
L.execute('commands["ffrap_quest"]("ffrap_quest", {"colors", "off"})')
assert L.eval("next(G.questSpans)") is None, "off: every row taken out"
# Round 96: on by default and quiet. The first line coloured was logged above (with colors on);
# with them on again by default, no more are
L.execute("package.loaded.game.QUEST_COLORS.on, G.questDone = true, nil; logged = {}")
tick(4)
assert L.eval("G.questDone") is True and not any("quest colours: coloured: " in s for s in logs()), logs()
# and `instant on` registers the SetText hook while the screen is open. Round 120: not before,
# as each try cost about 6 ms on every other tick
L.execute('commands["ffrap_quest"]("ffrap_quest", {"instant", "on"})')
L.execute("G.questShown = 0")
tick(4)
assert not any("quest colours: SetText hook registered" in s for s in logs()), logs()
L.execute("G.questShown = nil")
tick(2)
assert any("quest colours: SetText hook registered" in s for s in logs()), logs()
L.execute('package.loaded.game.QUEST_COLORS.on = false')
# Round 88: Verun's counter, the delivery flag and Lid's Mechabo Tackle are logged when they change
L.execute("G.skills = { [404110] = true }")
tick(2)
assert any("mechabo: progress 16 at 30, flag 219 off, quest 17 not in the log, quest 26 not in the log, "
           "board quest 1001 not on the board, Lid has Mechabo Tackle" in s for s in logs()), logs()
L.execute('G.toOrder = { 1001 }')
tick(2)
assert any("mechabo: board quests 1001 ordered, so their kills count" in s for s in logs()), "round 95"
L.execute('G.requestStates = { [17] = "done", [26] = "open" }')
tick(2)
assert any("quest 17 done, quest 26 open" in s for s in logs()), "round 93: the quests' states, when they change"
n = len([s for s in logs() if s.startswith("mechabo: progress")])
tick(4)
assert len([s for s in logs() if s.startswith("mechabo: progress")]) == n, "logged once per change"

# Round 218: Chloe's weapon event is a check only in a seed that holds it (`cfg chloe`)
CHLOE_COUNTER, CHLOE_REWARD = 50, 20
for seed, chloe in (("S218old", ""), ("S218new", "cfg\tchloe\t1\n")):
    inbox(f"seed\t{seed}:0:1\ncfg\topenworld\t1\ncfg\tquests\t1\n{chloe}", "w")
    L, G = boot5("SD_" + seed.upper(), "0", {})
    L.globals().G = G
    L.execute(SCALE_STUB)
    G.chests = L.table()
    G.story = 8000
    L.execute(f"""
      G.QUESTS[#G.QUESTS + 1] = {{ key = G.CHLOE_QUEST, counter = {CHLOE_COUNTER}, value = {CHLOE_REWARD}, rows = {{ "SubEv_C01_Chloe_Weapon_02" }} }}
      G.progress[{CHLOE_COUNTER}] = {CHLOE_REWARD}""")
    tick(12)
    assert G.questPatches and bool(G.questChloe) == bool(chloe), "the row patch is told whether she is in the seed"
    assert ("check\tquest:100\n" in read("ap_out.txt")) == bool(chloe), (seed, read("ap_out.txt")[-200:])

# Round 219: Umbra stands in the Wandering Lands only in a seed that holds him (`cfg umbra`)
for seed, umbra in (("S219new", "cfg\tumbra\t1\n"), ("S219old", "")):
    inbox(f"seed\t{seed}:0:1\ncfg\topenworld\t1\ncfg\tbosses\t1\n{umbra}", "w")
    L, G = boot5("SD_" + seed.upper(), "0", {})
    L.globals().G = G
    L.execute(SCALE_STUB)
    G.chests = L.table()
    tick(12)
    assert G.umbra is bool(umbra), (seed, G.umbra)
inbox("seed\tS219new:0:1\ncfg\tumbra\t1\n", "w")
tick(2)
assert G.umbra is True
inbox("seed\tS219next:0:1\ncfg\topenworld\t1\n", "w")
tick(2)
assert G.umbra is False, "a new session without the line takes him away"

inbox("seed\tS78n:0:1\ncfg\topenworld\t1\ncfg\tquests\t0\n", "w")
L, G = boot5("SD_NOQUESTS", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
G.chests = L.table()
G.story = 8000
L.execute(f"G.progress[{ZILE_COUNTER}] = {ZILE_REWARD}")
tick(12)
assert G.questPatches is None and "quest:13" not in read("ap_out.txt"), "quests off: no patch, no check"
assert L.eval(f"G.progress[{MECHABO_COUNTER}]") == MECHABO_REQUEST, "the Mechabo start does not need the quests"

# Round 98 (the user): a quest's second reward (Rear Support, Ahoy!'s 500 gil) is a location of its
# own: the patch takes it out, the check sends both, the pop-up names both and the Quests screen too
inbox("seed\tS98q:0:1\ncfg\topenworld\t1\ncfg\tquests\t1\ncfg\tquest2\t1\n", "w")
L, G = boot5("SD_QUEST2", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
G.chests = L.table()
G.story = 8000
tick(12)
assert G.questSecond is True, "the patch takes the second rewards out too"
inbox(b64_scout("quest:13", "Hookshot", "Alice", 1, 0), "a")
inbox(b64_scout("quest2:13", "Potion", "Me", 0, 1), "a")
tick(2)
G.popupReady, G.onField, G.popups = True, False, L.table()
L.execute(f"G.progress[{ZILE_COUNTER}] = {ZILE_REWARD}")
tick(4)
out = read("ap_out.txt")
assert "check\tquest:13\n" in out and "check\tquest2:13\n" in out, out[-200:]
assert list(G.popups.values()) == ["You found:\nAlice's Hookshot\nPotion"], list(G.popups.values())
G.onField = True
tick(70)
assert L.eval("G.prizes['quest:13']") == "Alice's Hookshot" and L.eval("G.prizes['quest2:13']") == "Potion"
# Round 103 (the user): hide_quest_rewards shows ??? on the Quests screen, with no colour; the
# pop-up when the quest is done still names the item
HIDDEN = "???"
inbox("cfg\thidequests\t1\n", "a")
tick(70)
assert L.eval("G.prizes['quest:13']") == HIDDEN and L.eval("G.prizes['quest2:13']") == HIDDEN, L.eval("G.prizes['quest:13']")
assert L.eval("G.questSpans and next(G.questSpans)") in (None, False), "no colour for a hidden reward"
print("side quests: ok")

# IDEAS.md idea 37: the Oblivion Palace counter is held on a seed's save each tick, and its line
# is logged when it changes (game.PalaceSync, tested in test_game.py).
inbox("seed\tS80p:0:1\ncfg\topenworld\t1\n", "w")
L, G = boot5("SD_PALACE", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute(CAPTURE)
G.chests = L.table()
G.story = 1030
tick(12)
assert L.eval("G.palaceSyncs") == 0, "not before the open world start"
G.story = 8000
tick(12)
assert L.eval("G.palaceSyncs") >= 2, "every tick on a seed's save"
palace_logs = [s for s in L.eval("logged").values() if "palace:" in s]
assert len(palace_logs) == 1 and "progress 43 at 11" in palace_logs[0], palace_logs
print("palace safes: ok")

# Round 73: the Behemoth fight's assist hits deal 1 damage. The patch runs on a new save and again
# on each way into the Crystal Tower (map 3280), not on every tick there.
patches = G.behemothPatches
assert patches >= 1, "on the new save"
L.execute(CAPTURE)
G.map = 3280
tick(12)
assert G.behemothPatches == patches + 1, "on entering the tower"
tick(12)
assert G.behemothPatches == patches + 1, "not again while there"
G.map = 1000
tick(12)
G.map = 3280
tick(12)
assert G.behemothPatches == patches + 2, "on the next way in"
assert any("behemoth: 3 assist hits set to 1 damage" in s for s in L.eval("logged").values()), "logged"
print("behemoth: ok")

# Round 58: the tower's last climb stays sealed while the client's counts are short, and says so near it
inbox("seed\tS58:0:1\ncfg\topenworld\t1\ncfg\tfinalboss\t2\t6\t3\t12\n", "w")
L, G = boot5("SD_LOCK", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute(CAPTURE)
L.execute("function G.HeldCount(id) return 1 end")
L.execute("function G.PlayerPose() return { x = G.poseX or 0, y = -55300 } end")
G.chests = L.table()
G.story = 8000
G.map = 1000
L.execute("function G.CurrentMap() return G.map end")
tick(12)
assert G.sealed is None, "nothing outside the tower"
G.map = 3280
G.poseX = 0
tick(12)
assert G.sealed is True
assert not any("way to the top is sealed" in x for x in logs()), "not said far away"
G.poseX = 15000
tick(6)
said = [x for x in logs() if "way to the top is sealed" in x]
assert len(said) == 1 and "characters 2/6, visions 3/12" in said[0], said
tick(6)
assert len([x for x in logs() if "way to the top is sealed" in x]) == 1, "once per approach"
# Round 57: the trigger is loaded only near the climb; its absence is logged once per visit
L.execute("""function G.SealTowerTop(sealed) G.sealed = sealed
  if G.towerFar then return nil, "the last climb's trigger was not found" end return 0 end""")
for far in (True, False, True, False):
    G.towerFar = far
    tick(6)
assert len([x for x in logs() if "trigger was not found" in x]) == 1, logs()
assert len([x for x in logs() if "final boss lock: sealed" in x]) == 1, logs()
# Round 88: the Options rows are added only for the Archipelago page, not by the tick
G.menuRowsIn = False
tick(2)
assert not G.menuAdds and not any("rows added" in x for x in logs()), logs()
inbox("cfg\tfinalboss\t6\t6\t12\t12\n", "a")
tick(6)
assert G.sealed is False, "open once both counts are met"
print("final boss lock: ok")

# Round 58: the last battle is won when flag 40 goes off at story 8050; reported once as `won 9056`
L.execute("G.flag40 = true; local old = G.GetFlag; G.GetFlag = function(i) if i == 40 then return G.flag40 end return old and old(i) end")
G.story = 8050
tick(4)
assert "won\t9056" not in read("ap_out.txt"), "flag 40 is on until the win"
G.flag40 = False
tick(4)
assert read("ap_out.txt").count("won\t9056") == 1, read("ap_out.txt")
tick(4)
assert read("ap_out.txt").count("won\t9056") == 1, "once"
print("last battle: ok")

# Round 49: ffrap_bossfight arms, logs a win once, can be turned off, and arms again on a new save
inbox("seed\tS50:0:1\ncfg\topenworld\t1\n", "w")
L, G = boot5("SD_BOSS", "0", {})
L.globals().G = G
L.execute("""
G.bossArm, G.bossOff, G.bossWon = {}, 0, false
G.BOSS_TEST_FLAG, G.BOSS_TEST_SWORD = 1440, 10198
G.held, G.given = 0, {}
function G.HeldCount(id) return G.held end
function G.GrantItem(id, n) G.given[#G.given + 1] = id; G.held = G.held + n; return "ok", "held 0 -> 1" end
function G.BossTestArm(id, say) G.bossArm[#G.bossArm + 1] = id; return id ~= 1, "detail" end
function G.BossTestOff(say) G.bossOff = G.bossOff + 1; return 3 end
local old = G.GetFlag
function G.GetFlag(i) if i == 1440 then return G.bossWon end return old and old(i) end
local oldSet = G.SetFlag
function G.SetFlag(i, on) if i == 1440 then G.bossWon = on; return "ok", "" end return oldSet(i, on) end
logged = {}
print = function(s) logged[#logged + 1] = tostring(s) end
""")
wins = lambda: [x for x in L.eval("logged").values() if "WIN seen" in x]
tick = lambda k: [L.execute("tickFn()") for _ in range(k)]
G.story = 1000
G.chests = L.table()
tick(12)
L.execute('commands["ffrap_bossfight"]("ffrap_bossfight", {"sword"})')
L.execute('commands["ffrap_bossfight"]("ffrap_bossfight", {"sword"})')
assert list(G.given.values()) == [10198], "the Ancient Greatsword, given once"
L.execute('commands["ffrap_bossfight"]("ffrap_bossfight", {"9013"})')
assert list(G.bossArm.values()) == [9013], list(G.bossArm.values())
tick(3)
assert wins() == [], "no win yet"
G.bossWon = True
tick(3)
assert len(wins()) == 1 and G.bossWon is False, wins()
L.execute('commands["ffrap_bossfight"]("ffrap_bossfight", {"off"})')
assert G.bossOff == 1
G.bossWon = True
tick(3)
assert len(wins()) == 1, "off stops the watch"
G.bossWon = False
L.execute('commands["ffrap_bossfight"]("ffrap_bossfight", {"1"})')
assert list(G.bossArm.values()) == [9013, 1], "a failed arm"
G.bossWon = True
tick(3)
assert len(wins()) == 1, "a failed arm does not watch"
print("boss fight test: ok")

# Round 49: ffrap_bossfight watch hooks each function once, logs a call with its plain arguments,
# then holds back repeats, and stops logging when turned off
L.execute("""
function G.FunctionPaths(c)
  if c == "CPP_MapManager" then return { "/Script/mucha.CPP_MapManager:Encount", "/Script/mucha.CPP_MapManager:Warp" }, true end
  return nil
end
""")
L.execute('commands["ffrap_bossfight"]("ffrap_bossfight", {"watch"})')
L.execute('commands["ffrap_bossfight"]("ffrap_bossfight", {"watch"})')
logs = lambda: list(L.eval("logged").values())
assert sum("hooking /Script/mucha.CPP_MapManager:Warp" in x for x in logs()) == 1, "each function hooked once"
assert any("no class CPP_TalkEventManager" in x for x in logs())
L.execute('hooks["/Script/mucha.CPP_MapManager:Warp"](nil, { get = function() return 9013 end }, { get = function() return { ToString = function() return "Siren" end } end })')
L.execute('hooks["/Script/mucha.CPP_MapManager:Warp"](nil)')
warp = [x for x in logs() if "watch: CPP_MapManager:Warp (" in x]
assert len(warp) == 1 and warp[0].rstrip().endswith("watch: CPP_MapManager:Warp (9013, Siren) call 1"), warp
L.execute('commands["ffrap_bossfight"]("ffrap_bossfight", {"watch", "off"})')
L.execute("os.time = function() return 10^9 end")
L.execute('hooks["/Script/mucha.CPP_MapManager:Warp"](nil)')
assert len([x for x in logs() if "watch: CPP_MapManager:Warp (" in x]) == 1, "off stops the logging"
print("watch probe: ok")

# Round 49: items from Archipelago are granted (an old seed can still send an artifact, a plain item now)
inbox("seed\tS51:0:1\nitem\t0\titem\t30001\t1\tExodus\nitem\t1\titem\t1\t1\tPotion\n", "w")
L, G = boot5("SD_ART", "0", {})
G.story = 1000
G.chests = L.table()
tick = lambda k: [L.execute("tickFn()") for _ in range(k)]
tick(12)
assert "item30001x1" in list(G.log.values()) and "item1x1" in list(G.log.values()), list(G.log.values())
print("item grant: ok")

# Round 50: ffrap_set changes the settings, keeps them in settings.txt (only what was set), and
# they reach the game; scaling off keeps the seed from scaling enemies
for name in ("settings.txt",):
    try:
        os.remove(path(name))
    except FileNotFoundError:
        pass
inbox("seed\tS52:0:1\ncfg\topenworld\t1\n", "w")
L, G = boot5("SD_SET", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
tick = lambda k: [L.execute("tickFn()") for _ in range(k)]
G.story = 1000
G.chests = L.table()
tick(12)
assert list(G.rates.values()) == [1, 1, 1] and list(G.encounterTables.values()) == [True, 1], "the defaults"
# Round 60: the fast tick writes the rates back when something else has changed them
L.execute(CAPTURE)
L.execute("""G.rateCalls = 0
local plain = G.ApplyRates
function G.ApplyRates(e, g, m) G.rateCalls = G.rateCalls + 1; plain(e, g, m); return G.foreignRates and 3 or 0 end""")
L.execute("fastFn()")
assert G.rateCalls == 1 and list(G.rates.values()) == [1, 1, 1]
G.foreignRates = True
L.execute("fastFn(); fastFn()")
G.foreignRates = False
assert len([x for x in logs() if "written back" in x]) == 1, "logged once"
set_ = lambda *a: L.execute('commands["ffrap_set"]("ffrap_set", {' + ", ".join('"%s"' % x for x in a) + '})')
set_("exp", "2")
set_("encounters", "off")
set_("encounterrate", "9")
set_("scaling", "off")
set_("bossscaling", "off")
set_("gil", "lots")
tick(10)
assert list(G.rates.values()) == [2, 1, 1] and list(G.encounterTables.values()) == [False, 5], "held to the range"
assert G.playerEncounters is False
saved = read("settings.txt")
assert "exp 2" in saved and "encounters off" in saved and "encounterrate 5" in saved and "gil" not in saved, saved
G.story = 8000
tick(20)
assert list(G.scaleCalls.values()) == [], "enemy and boss scaling off: the seed does not scale"
# Round 84 (the user): a save not linked to the seed plays as the game made it (round 57 had the
# settings apply to it), and the linked save gets them back
# Round 85: there the continent locks come off once (the boxes, the crossings and the ferry), and
# an ffrap_scale from the linked save goes off too
L.execute('commands["ffrap_scale"]("ffrap_scale", {"1"})')
scaled = len(G.scaleCalls)
L.execute("G.lockCleared = nil; G.ferryAllOpen = 0")
G.slotOf = L.table_from({"900": 5})
load(G, "SD_SET_OTHER", "900")
tick(10)
assert list(G.rates.values()) == [1, 1, 1] and list(G.encounterTables.values()) == [True, 1], "the game's values"
assert G.lockCleared is True and G.ferryAllOpen == 1, "the locks off, once"
assert list(G.scaleCalls.values())[-1].startswith("off "), list(G.scaleCalls.values())
assert len(G.scaleCalls) == scaled + 1, "turned off once"
load(G, "SD_SET", "0")
tick(10)
assert list(G.rates.values()) == [2, 1, 1] and list(G.encounterTables.values()) == [False, 5], "the player's values"
assert G.ferryAllOpen == 1, "the linked save keeps its locks"
L2, G2 = boot5("SD_SET2", "0", {})
L2.execute("tickFn = tickFn")
assert "exp 2" in read("settings.txt"), "kept for the next run"
set_("reset")
assert read("settings.txt").strip() == ""
print("settings: ok")

# Round 50: a value set in the Options screen wins over ffrap_set, and is kept in settings.txt
L.execute('commands["ffrap_set"]("ffrap_set", {"exp", "4"})')
G.menuValues = L.table_from({"exp": 2, "encounters": False})
tick(10)
assert list(G.rates.values())[0] == 2 and list(G.encounterTables.values())[0] is False, "the menu's values"
assert "exp 2" in read("settings.txt") and "encounters off" in read("settings.txt")
print("menu settings: ok")

# Round 88: the Options rows are added when the Archipelago page is written, seeded with the
# current settings; the tick adds none
assert not G.menuAdds, G.menuAdds
print("menu rows: ok")

# Round 59: with the seed's cfg, the boss win rows are patched once per save, a boss reports by its
# win flag, a Crystal Fragment is applied as nothing, and the tower counts fragments
MARAUDER, LIQUID_THUNDER = 9079, 9083
inbox("seed\tS59:0:1\ncfg\topenworld\t1\ncfg\tbosses\t1\ncfg\tgifts\t1\ncfg\tfinalboss\t6\t6\t12\t12\t1\t2\n"
      "item\t0\ttoken\t0\t1\tCrystal Fragment (1/2)\n" + b64_scout(f"boss:{MARAUDER}", "Hookshot", "Alice", 1, 0)
      + b64_scout("gift:1400", "Bow", "Bob", 0, 0), "w")
L, G = boot5("SD_BOSS", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute(CAPTURE)
L.execute("function G.HeldCount(id) return 1 end")
L.execute("function G.PlayerPose() return { x = 15000, y = -55300 } end")
L.execute("function G.CurrentMap() return G.map end")
L.execute("G.wonFlags = {}; local old = G.GetFlag; G.GetFlag = function(i) if G.wonFlags[i] then return true end return old and old(i) end")
G.chests = L.table()
G.story = 8000
G.map = 1000
tick(12)
assert G.bossPatches == 1, G.bossPatches
assert "check\tboss:" not in read("ap_out.txt"), "no win yet"
assert "applied\t0" in read("ap_out.txt"), "a fragment is applied, though it is nothing in the game"
L.execute("G.wonFlags[146] = true")
tick(4)
# Round 97 (the user): with the gifts' cfg line, the gift rows are patched once per save, a gift
# reports by its flag, and its pop-up waits for the gift's; the Magi-tenna's only with the radar
assert G.giftPatches == 1 and not G.giftRadar and not G.giftShips, (G.giftPatches, G.giftRadar, G.giftShips)
assert any("gifts: 9 NPC gift rows give the stand-in" in x for x in logs()), logs()
L.execute("G.wonFlags[1400] = true; G.wonFlags[1405] = true")
tick(4)
assert "check\tgift:1400\n" in read("ap_out.txt") and "gift:1405" not in read("ap_out.txt"), read("ap_out.txt")[-300:]
assert read("ap_out.txt").count(f"check\tboss:{MARAUDER}\n") == 1, read("ap_out.txt")
assert read("ap_out.txt").count(f"check\tfragment:{MARAUDER}\n") == 1, "round 97: the boss's fragment with it"
assert f"check\tboss:{LIQUID_THUNDER}" not in read("ap_out.txt")
# Round 60: the win's pop-up says what the boss held; a boss with no scout asks for none (then the gift's)
assert list(G.popups.values()) == ["You found Alice's:\nHookshot", "You found Bob's:\nBow"], list(G.popups.values())
L.execute("G.wonFlags[215] = true; G.popupOpen = true; fastFn()")
assert f"check\tboss:{LIQUID_THUNDER}\n" in read("ap_out.txt"), "the fast check reports a boss as its pop-up comes up"
assert len(list(G.popups.values())) == 2, "no more: Liquid Thunder has no scout"
tick(4)
assert read("ap_out.txt").count(f"check\tboss:{MARAUDER}\n") == 1, "reported once"
assert read("ap_out.txt").count(f"check\tfragment:{MARAUDER}\n") == 1, "its fragment once too"
assert f"check\tfragment:{LIQUID_THUNDER}\n" in read("ap_out.txt")
# Round 135: an Arena rank reports only when the seed's arena_ranks reaches it
ARENA_RANK_1, RANK_1_CLEARED = 9704, 116
L.execute(f"G.wonFlags[{RANK_1_CLEARED}] = true")
tick(4)
assert f"boss:{ARENA_RANK_1}" not in read("ap_out.txt"), "no cfg line: no Arena locations"
inbox("cfg\tarena\t1\n", "a")
tick(4)
assert f"check\tboss:{ARENA_RANK_1}\n" in read("ap_out.txt") and f"check\tfragment:{ARENA_RANK_1}\n" in read("ap_out.txt")
SHERATAN, ROD_AWAKENED = 9922, 907
L.execute(f"G.wonFlags[{ROD_AWAKENED}] = true")
tick(4)
assert f"boss:{SHERATAN}" not in read("ap_out.txt"), "no Chamber of Arms without its cfg line"
# Round 154 (the user): the awakening's own window shows the check's item, from the dialog's hooks:
# the check is taken there, and written again when the game's message comes after the tag.
inbox("cfg\tarms\t1\n" + b64_scout(f"boss:{SHERATAN}", "Longshot", "Carol", 1, 0), "a")
G.popupReady = False
tick(1)
assert f"check\tboss:{SHERATAN}\n" not in read("ap_out.txt"), "the tick reads the cfg line first"
L.execute(CAPTURE)
L.execute("fastFn(); G.popupReady = true; awakeDlg = { awake = true }; G.popupHookHandlers.setTag(awakeDlg, 'tag')")
assert f"check\tboss:{SHERATAN}\n" in read("ap_out.txt"), "sent from the hook"
assert list(G.popups.values())[-1] == "You found Carol's:\nLongshot" and L.eval("G.lastPopupDialog == awakeDlg")
L.execute("G.popupHookHandlers.update(awakeDlg)")
assert list(G.popups.values())[-2:] == ["You found Carol's:\nLongshot"] * 2, "written again after the message"
assert [m.strip() for m in L.eval("logged").values() if "arms pop-up" in m][-1].endswith(f"arms pop-up for boss:{SHERATAN}: text set, item line hidden")
written = len(list(G.popups.values()))
L.execute("G.popupHookHandlers.update({ ready = false })")
assert len(list(G.popups.values())) == written, "another dialog is not ours"
tick(3)   # with the tick(1) above, the four ticks the later checks count on
assert read("ap_out.txt").count(f"check\tboss:{SHERATAN}\n") == 1
# Round 136: Odin's Shadow sets no flag; his win is counter 17 at 30
ODIN, ODIN_COUNTER, ODIN_WON = 9913, 17, 30
L.execute(f"G.progress[{ODIN_COUNTER}] = {ODIN_WON - 10}")
inbox("cfg\tespers\t1\n", "a")
tick(4)
assert f"boss:{ODIN}" not in read("ap_out.txt"), "the fight not won yet"
L.execute(f"G.progress[{ODIN_COUNTER}] = {ODIN_WON}")
tick(4)
assert f"check\tboss:{ODIN}\n" in read("ap_out.txt") and f"check\tfragment:{ODIN}\n" in read("ap_out.txt")
# Round 98 (the user): a gift's check came after its pop-up had closed. In an event on its map, a
# pop-up is the gift of the nearest NPC whose check is not sent; the check writes no second one
SIAN, NEAR_THE_CAT, FAR_FROM_BOTH = 2170, "{ x = 1200, y = 600 }", "{ x = 9000, y = 9000 }"
inbox(b64_scout("gift:1401", "Ether", "Bob", 0, 0) + b64_scout("gift:1413", "Bell", "Bob", 1, 0), "a")
tick(2)
written = len(G.popups)
L.execute("function G.OnField() return G.onField end")
L.execute(f"function G.PlayerPose() return {FAR_FROM_BOTH} end")
G.map, G.onField, G.popupReady = SIAN, False, True
tick(3)
assert len(G.popups) == written, "no gift NPC near: another pop-up on the map"
L.execute(f"function G.PlayerPose() return {NEAR_THE_CAT} end")
tick(3)
assert len(G.popups) == written + 1 and G.popups[written + 1] == "You found Bob's:\nBell", list(G.popups.values())
assert any("chest pop-up for gift:1413 before its check" in x for x in logs()), logs()
tick(3)
assert len(G.popups) == written + 1, "once"
L.execute("G.wonFlags[1413] = true")
tick(4)
assert "check\tgift:1413\n" in read("ap_out.txt") and len(G.popups) == written + 1, "the check writes no second pop-up"
# Round 136: a merchant ship's sale is a gift on the world map, by the ship's live place, and
# only with the seed's cfg ships
SHIP_2 = "BP_MapGimmick_MerchantShip_C_3"
inbox(b64_scout("ship:946", "Cloak", "Bob", 0, 0), "a")
L.execute(f"function G.MerchantShipDistance(name) if name == '{SHIP_2}' then return G.shipAway end end")
G.map, G.shipAway = 1000, 9000
tick(3)
assert len(G.popups) == written + 1, "the ship is far off"
G.shipAway = 800
tick(3)
assert len(G.popups) == written + 1, "no cfg ships: the sale is no location"
L.execute("G.wonFlags[946] = true")
tick(4)
assert "ship:946" not in read("ap_out.txt")
L.execute("G.wonFlags[946] = nil")
inbox("cfg\tships\t1\n", "a")
tick(3)
assert len(G.popups) == written + 2 and G.popups[written + 2] == "You found Bob's:\nCloak", list(G.popups.values())
assert any("chest pop-up for ship:946 before its check (800 away)" in x for x in logs()), logs()
# Round 139 (the user): the ship's offer names the item, with the player for another player's
assert L.eval("G.shipLines.GimEv_MerchantShip_005") == "Bob's Cloak for 40000", "the offer's line"
# Round 141 (the user): off the field on the world map, the fast tick colours the offer's item
L.execute("G.talkSpans = nil; fastFn()")
assert L.eval('G.talkSpans["Bob\'s Cloak for 40000"].text') == "Cloak"
# Round 144 (the user): ship 2's talk showed the game's own line. That line shows ours too.
GAME_OFFER = "Got an ancient cloak! Yers for 40,000 gil!"
L.execute(f'G.SHIP_TEXT.own.GimEv_MerchantShip_005 = "{GAME_OFFER}"')
tick(1)
L.execute("G.talkSpans = nil; fastFn()")
assert L.eval(f'G.talkSpans["{GAME_OFFER}"].show') == "Bob's Cloak for 40000"
assert L.eval(f'G.talkSpans["{GAME_OFFER}"].text') == "Cloak"
L.execute("G.wonFlags[946] = true")
tick(4)
assert "check\tship:946\n" in read("ap_out.txt") and len(G.popups) == written + 2, "the check writes no second pop-up"
G.onField = True
L.execute("function G.PlayerPose() return { x = 15000, y = -55300 } end")
G.map = 3280
tick(12)
assert G.sealed is True, "one fragment of two keeps the tower sealed"
said = [x for x in logs() if "way to the top is sealed" in x]
assert len(said) == 1 and "Crystal Fragments 1/2" in said[0], said
inbox("cfg\tfinalboss\t6\t6\t12\t12\t2\t2\n", "a")
tick(6)
assert G.sealed is False, "open with both fragments"
G.map = 3000
tick(12)
assert any("story boss: group 9004: 2 triggers" in x for x in logs()), logs()
# Round 157: once the sync has written the map's rows, the fast tick runs the sprites, and a line
# that holds (a texture that will not load) is logged once
before = G.spriteFast
G.spriteLine = "story boss 9004: sprite: could not load T"
L.execute("fastFn(); fastFn(); fastFn()")
assert G.spriteFast == before + 3, "every fast tick"
assert len([x for x in logs() if "could not load T" in x]) == 1, "logged once"
G.spriteLine = None
L.execute("G.BOSS_SPRITE.synced = nil")
L.execute("fastFn()")
assert G.spriteFast == before + 3, "no sync on this map: the sprites wait"
L.execute("G.BOSS_SPRITE.synced = 3000")
# Round 62: a fight row turns the fought flag on, and it stays on until the field has been back a
# while, so coming back from the fight does not start it again before its win row runs. Round 134,
# part fifteen: it is off on arrival, when the game judges a boss door's condition.
G.fought = True
G.onField = False
tick(2)
assert G.fought is True, "a battle: the fought flag stays"
G.onField = True
tick(2)
assert G.fought is True, "not yet: the field has been back for one check only"
tick(2)
assert G.fought is False, G.fought
assert any("the fought flag 1441 cleared" in x for x in logs()), logs()
L.execute('commands["ffrap_bossfight"]("ffrap_bossfight", {"trigger"})')
assert any("boss test: trigger: group 9004: 2 triggers" in x for x in logs()), logs()
G.fought = True
G.map = 1000
tick(2)
assert G.fought is False, "at once away from a story boss map"
print("bosses: ok")

# Round 62: items received in a battle came out of it at x 0, so items go in only on the field
RUBY_FRAGMENT = 10513
L.execute("G.bagAdds = {}; function G.GrantItem(id, n) G.bagAdds[#G.bagAdds + 1] = id; return 'ok', 'held 0 -> 1' end")
G.onField = False
inbox(f"item\t1\titem\t{RUBY_FRAGMENT}\t1\tRuby Fragment\n", "a")
tick(4)
assert len(G.bagAdds) == 0, "nothing goes in during a battle, a scene or a menu"
G.onField = True
tick(2)
assert list(G.bagAdds.values()) == [RUBY_FRAGMENT], list(G.bagAdds.values())
assert any("Received Ruby Fragment" in x for x in logs()), logs()
print("items wait for the field: ok")

# Rounds 82 and 83: the Archipelago page is on by default. The entry is kept in the menu every
# tick; its steps are logged until it is first in the menu, and a reason it cannot be yet is
# logged once. `off` stops it for the run and `on` brings it back.
L, G = boot5("SD_APMENU", "0", {})
G.ready = True
L.execute('''
  local G = package.loaded.game
  G.APMENU = { calls = {}, why = nil, done = nil }
  function G.APMENU.Ensure(say)
    G.APMENU.calls[#G.APMENU.calls + 1] = say and "told" or "quiet"
    if G.APMENU.why then return nil, G.APMENU.why end
    return G.APMENU.done
  end
  function G.APMENU.Page(title, makeBody) return nil, "not open" end
  function G.APMENU.Unstick() end
  function G.APMENU.Unlist() G.APMENU.unlists = (G.APMENU.unlists or 0) + 1; return G.APMENU.unlists == 1 end
''')
apcalls = lambda: list(L.eval("package.loaded.game.APMENU.calls").values())
tick = lambda n: [L.execute("tickFn()") for _ in range(n)]
L.execute("logged = {}; print = function(s) logged[#logged + 1] = tostring(s) end")
logged = lambda: list(L.eval("logged").values())
L.execute('package.loaded.game.APMENU.why = "no DA_MainMenuRoot loaded"')
tick(3)
assert apcalls() == ["told"] * 3, "on with no command, and its steps are told"
assert sum("apmenu: not yet: no DA_MainMenuRoot loaded" in s for s in logged()) == 1, "logged once"
L.execute('package.loaded.game.APMENU.why = nil; package.loaded.game.APMENU.done = "scene list; data added, enable added"')
tick(1)
assert any("apmenu: scene list; data added, enable added" in s for s in logged())
L.execute('package.loaded.game.APMENU.done = "row added"')      # the game loads its table again
tick(2)
assert apcalls()[-2:] == ["quiet", "quiet"] and not any("apmenu: row added" in s for s in logged()), \
    "once in the menu, putting it back is quiet"
L.execute('commands["ffrap_apmenu"]("ffrap_apmenu", {"off"})')
n = len(apcalls())
tick(3)
assert len(apcalls()) == n, "off: no more passes"
L.execute('commands["ffrap_apmenu"]("ffrap_apmenu", {"on"})')
assert len(apcalls()) == n + 1, "on: at once"
print("main menu entry: ok")

# The page's text: the goal and checks from the cfg lines, the tower lock, the continents and the
# seed's start. It is made only when the page asks for it (while the page is open).
L.execute('''
  local G = package.loaded.game
  G.APMENU.done = nil
  G.CONTINENTS = { { name = "grandshelt" }, { name = "lanzelt" }, { name = "kolobos" } }
  G.PALACE = { counter = 43, met = 10, item = 25004, map = 2031, steps = { 3, 6, 9, 12 } }
  G.openContinents = { lanzelt = true }
  function G.HeldCount(id) return id == 25004 and 13 or 0 end
  function G.APMENU.Page(title, makeBody) G.APMENU.paged = { title, makeBody() }; return "written" end
  function G.APMENU.Unstick()
    G.APMENU.unsticks = (G.APMENU.unsticks or 0) + 1
    if G.APMENU.unsticks == 2 then return "finished a stale close; x" end
  end
''')
L.execute("logged = {}")
inbox("seed\tS82:0:1\ncfg\topenworld\t1\ncfg\tshinies\t1\ncfg\tquests\t1\ncfg\tbosses\t0\ncfg\tairship\t0\ncfg\tcontinent\tlanzelt\n"
      "cfg\tfinalboss\t3\t4\t1\t2\t2\t5\ncfg\tgoal\tfinal_boss\t0\t99\ncfg\tchecks\t12\t480\n", "w")
tick(2)
title, body = list(L.eval("package.loaded.game.APMENU.paged").values())
assert title == "Archipelago"
assert sum("apmenu: page shown" in s for s in logged()) == 1, "logged the first time only"
assert any("apmenu: finished a stale close" in s for s in logged()), "the fallback runs each tick"
assert body.split("\n") == [
    "Goal: win the last battle at the top of the Crystal Tower",
    "Tower: party members 3/4, Visions 1/2, Crystal Fragments 2/5",
    "Checks: 12 of 480",
    "Items received: 0",
    "Tablet Shards: 13 collected",
    "Oblivion Palace Chests: 4 ready to open",
    "",
    "Continents open: Lanzelt",
    "Continents locked: Grandshelt, Kolobos",
    "Locations: chests, shinies, side quests",
    "Shuffled: the airship",
    "Start: on foot on Lanzelt",
    "Scaling: on for enemies and bosses (Normal)",
    "QoL: Fast travel from anywhere",
    "QoL: Oblivion Palace - skip talking to the princess",
    "QoL: Scene skip - instant",
], body
inbox("cfg\tgoal\ttablet_shards\t7\t50\n")
tick(2)
body = list(L.eval("package.loaded.game.APMENU.paged").values())[1]
assert body.startswith("Goal: receive 50 Tablet Shards (7 so far)\n"), body
# Round 117: a seed with the airship starts on foot too, the airship beside the player (round 118's wording)
inbox("cfg\tairship\t1\n")
tick(2)
body = list(L.eval("package.loaded.game.APMENU.paged").values())[1]
assert "Start: on foot on Lanzelt, next to your airship" in body.split("\n"), body
# Round 148 (the user): with the espers as items, the summons held, as no key item shows them.
L.execute("package.loaded.game.heldSummons = {}; function package.loaded.game.HeldSummons() return package.loaded.game.heldSummons end")
inbox("cfg\tesperitems\t1\n")
tick(2)
body = list(L.eval("package.loaded.game.APMENU.paged").values())[1].split("\n")
assert body[body.index("Oblivion Palace Chests: 4 ready to open") + 1] == "Summons: none yet", body
L.execute('package.loaded.game.heldSummons = { "Siren", "Ramuh" }')
tick(2)
assert "Summons: Siren, Ramuh" in list(L.eval("package.loaded.game.APMENU.paged").values())[1].split("\n")
inbox("cfg\tesperitems\t0\n")
tick(2)
assert not any(l.startswith("Summons:") for l in list(L.eval("package.loaded.game.APMENU.paged").values())[1].split("\n")), \
    "the game's own summons need no line"
# Round 221 (the user): the rest of the seed's settings. A row is one line on the screen, so a long
# list goes over several rows, each with its prefix.
LONGEST_ROW = 89
inbox("".join("cfg\t" + "\t".join(line.split()) + "\n" for line in (
    "shards 1", "crystals 1", "bosses 1", "radar 1", "forge 1", "arena 4", "arms 1", "ships 1", "shops 1", "restock 0",
    "partymembers 1", "visions 1", "keyitems 0", "airship 0", "chocobo 0", "skills 2", "awaken 2", "ranks 2", "rankeach 1",
    "skilldeal 1001:401080=220010", "deathlink 1", "deathlink_mode doom", "music_mode area", "music 4242")))
tick(2)
body = list(L.eval("package.loaded.game.APMENU.paged").values())[1].split("\n")
first = body.index("Locations: chests, shinies, Tablet Shards, crystals, bosses, radar treasures")
assert body[first + 1:first + 8] == [
    "Locations: Aileen's forge, side quests, the Arena (ranks 1 to 4), the Chamber of Arms",
    "Locations: merchant ships, shops (no restock)",
    "Shuffled: party members, Visions, the airship, the Chocobo, party skills (mixed chaos)",
    "Shuffled: Vision awakenings (mixed chaos), Mastery Ranks (mixed chaos, each character)",
    "In their usual places: key items, summons",
    "Extras: DeathLink (Doom), shuffled music (every area)",
    "Start: on foot on Lanzelt; the Chocobo is an item",
], body
assert max(map(len, body)) <= LONGEST_ROW, body
inbox("cfg\tdeathlink\t0\ncfg\tmusic\t0\ncfg\tradar\t0\ncfg\tforge\t0\ncfg\tarms\t0\ncfg\tships\t0\ncfg\tshops\t0\n")
tick(2)
assert not any(l.startswith("Extras:") for l in list(L.eval("package.loaded.game.APMENU.paged").values())[1].split("\n")),     "both off: no row"
# Round 122 (roadmap C.1): the scaling line follows the player's settings. Ideas 49 and 56:
# enemies and bosses each on or off, a strength each, or Custom. Round 168: the user's wording.
def scaling_line(*settings):
    L.execute('commands["ffrap_set"]("ffrap_set", {"reset"})')
    for key, value in settings:
        L.execute('commands["ffrap_set"]("ffrap_set", {"%s", "%s"})' % (key, value))
    tick(2)
    return next(line for line in list(L.eval("package.loaded.game.APMENU.paged").values())[1].split("\n")
                if line.startswith("Scaling:"))
assert scaling_line(("strength", "casual"), ("bossstrength", "normal")) == \
    "Scaling: on for enemies and bosses (enemies Casual, bosses Normal)"
assert scaling_line(("custom", "on")) == "Scaling: on for enemies and bosses (Custom)"
assert scaling_line(("bossscaling", "off"), ("strength", "expert")) == \
    "Scaling: on for enemies, off for bosses (Expert)"
assert scaling_line(("scaling", "off")) == "Scaling: off for enemies, on for bosses (Normal)"
assert scaling_line(("levelcap", "40")) == "Scaling: on for enemies and bosses (Normal, level cap 40)"
assert scaling_line(("levelcap", "40"), ("scaling", "off"), ("bossscaling", "off")) == "Scaling: off for enemies and bosses"
assert scaling_line(("scaling", "off"), ("bossscaling", "off")) == "Scaling: off for enemies and bosses"
# Round 164 (idea 68): the scene skip's line follows its setting
L.execute('commands["ffrap_set"]("ffrap_set", {"fastskip", "off"})')
tick(2)
assert list(L.eval("package.loaded.game.APMENU.paged").values())[1].split("\n")[-1] == \
    "QoL: Scene skip - hold to skip"
L.execute('commands["ffrap_set"]("ffrap_set", {"reset"})')
# Round 83: `state` logs the page's screens, `close` is a way out of one that will not close, and
# `tree` writes the open page's widgets to ffrap_apmenu.txt
L.execute('''
  local G = package.loaded.game
  function G.APMENU.State() return { "WBP_TutorialLayout_C_1  activated true", "main menu scene stack: x" } end
  function G.APMENU.Close() G.APMENU.closed = true; return "close asked; IsOpeningProcess false" end
  function G.APMENU.Tree() return { "host x", "  Overlay Overlay_0 (visibility 4)" } end
''')
L.execute("logged = {}")
L.execute('commands["ffrap_apmenu"]("ffrap_apmenu", {"state"})')
assert any("apmenu: WBP_TutorialLayout_C_1  activated true" in s for s in logged())
L.execute('commands["ffrap_apmenu"]("ffrap_apmenu", {"close"})')
assert L.eval("package.loaded.game.APMENU.closed") is True
assert any("apmenu: close asked; IsOpeningProcess false" in s for s in logged())
L.execute('commands["ffrap_apmenu"]("ffrap_apmenu", {"tree"})')
assert read("ffrap_apmenu.txt") == "host x\n  Overlay Overlay_0 (visibility 4)\n"
# Round 85 probe: `options` and `text` switch the entry's screen, `tabs` passes its mode on
L.execute("""
  local G = package.loaded.game
  function G.APMENU.Screen(kind) G.APMENU.screenAsked = kind; return { "row: class written", "subsystem: class written" } end
  function G.APMENU.Tabs(mode) G.APMENU.tabsAsked = mode; return { "tab NewRow: Gameplay" } end
""")
L.execute('commands["ffrap_apmenu"]("ffrap_apmenu", {"options"})')
assert L.eval("package.loaded.game.APMENU.screenAsked") == "options"
assert any("apmenu: row: class written" in s for s in logged())
L.execute('commands["ffrap_apmenu"]("ffrap_apmenu", {"tabs", "only"})')
assert L.eval("package.loaded.game.APMENU.tabsAsked") == "only"
L.execute('commands["ffrap_apmenu"]("ffrap_apmenu", {"tabs"})')
assert L.eval("package.loaded.game.APMENU.tabsAsked") == "list", "tabs alone lists them"
L.execute('commands["ffrap_apmenu"]("ffrap_apmenu", {"text"})')
assert L.eval("package.loaded.game.APMENU.screenAsked") == "text"
# Round 86 probe: `mode ap` hands the page's lines to A.Mode and logs the menu's SetScene calls;
# `mode game` stops the logging
L.execute("""
  local G = package.loaded.game
  function G.APMENU.Mode(kind, lines) G.APMENU.modeAsked = { kind, #lines }; return { "mode " .. kind .. ": done" } end
""")
L.execute('commands["ffrap_apmenu"]("ffrap_apmenu", {"mode", "ap"})')
assert list(L.eval("package.loaded.game.APMENU.modeAsked").values())[0] == "ap"
assert list(L.eval("package.loaded.game.APMENU.modeAsked").values())[1] > 0, "the page's lines"
# Ideas 49 and 56: with Custom scaling off, the sliders are set from the strengths as the page
# opens (Casual enemies, Expert bosses: their level-25 ends), and the rows are seeded with them
L.execute('commands["ffrap_set"]("ffrap_set", {"strength", "casual"})')
L.execute('commands["ffrap_set"]("ffrap_set", {"bossstrength", "expert"})')
L.execute('commands["ffrap_apmenu"]("ffrap_apmenu", {"mode", "ap"})')
CASUAL_EXPERT = {"elevel": 100, "ehp": 100, "eatk": 100, "blevel": 110, "bhp": 95, "bpower": 110}
assert dict(L.eval("package.loaded.game.sliderWrites")) == CASUAL_EXPERT, dict(L.eval("package.loaded.game.sliderWrites"))
assert L.eval("package.loaded.game.menuSeed.blevel") == 110, "the rows are seeded with them"
assert any("the Custom sliders follow the strengths: 100/100/100/110/95/110" in s for s in logged())
L.execute("package.loaded.game.sliderWrites = nil")
L.execute('commands["ffrap_set"]("ffrap_set", {"custom", "on"})')
L.execute('commands["ffrap_set"]("ffrap_set", {"elevel", "60"})')
L.execute('commands["ffrap_apmenu"]("ffrap_apmenu", {"mode", "ap"})')
assert L.eval("package.loaded.game.sliderWrites") is None and L.eval("package.loaded.game.menuSeed.elevel") == 60, \
    "with Custom on, the player's sliders are left alone"
L.execute('commands["ffrap_set"]("ffrap_set", {"reset"})')
set_scene = L.eval('hooks["/Script/mucha.CPP_MainMenuSubsystem:SetScene"]')
L.execute("logged = {}")
set_scene(None, L.eval("{ get = function() return { TagName = { ToString = function() return 'UI.MainMenu.Scene.FFRAP' end } } end }"))
assert any("apmenu: SetScene UI.MainMenu.Scene.FFRAP" in s for s in logged()), logged()
L.execute('commands["ffrap_apmenu"]("ffrap_apmenu", {"mode", "game"})')
L.execute("logged = {}")
set_scene(None, L.eval("{ get = function() return { TagName = { ToString = function() return 'UI.MainMenu.Scene.System' end } } end }"))
assert not any("SetScene" in s for s in logged()), "not logged after mode game"
# Round 87: `split off` gives the page one tab, and puts an open page's tables back first
L.execute("package.loaded.game.APMENU.modeSaved = {}")
L.execute('commands["ffrap_apmenu"]("ffrap_apmenu", {"split", "off"})')
assert L.eval("package.loaded.game.APMENU.split") is False
assert list(L.eval("package.loaded.game.APMENU.modeAsked").values())[0] == "game"
L.execute("package.loaded.game.APMENU.modeSaved = nil")
L.execute('commands["ffrap_apmenu"]("ffrap_apmenu", {"split", "on"})')
assert L.eval("package.loaded.game.APMENU.split") is True
# Round 87: picking Archipelago makes the tables our page before its screen opens; they go back
# once the menu has left our scene, at once for another scene, and after 3 s if ours never showed
L.execute("""
  local G = package.loaded.game
  G.APMENU.screen, G.APMENU.top, G.APMENU.modes, G.APMENU.TAG = "options", nil, {}, "UI.MainMenu.Scene.FFRAP"
  function G.APMENU.SceneTop() return G.APMENU.top end
  G.APMENU.written = true
  function G.APMENU.Written() return G.APMENU.written end
  G.menuRowsIn, G.menuAdds = false, 0
  function G.APMENU.Mode(kind, lines)
    G.APMENU.modes[#G.APMENU.modes + 1] = kind
    G.APMENU.modeSaved = kind == "ap" and #lines > 0 or nil
    return { "mode " .. kind .. ": done" }
  end
""")
scene = lambda tag: set_scene(None, L.eval("{ get = function() return { TagName = { ToString = function() return '"
                                           + tag + "' end } } end }"))
modes = lambda: list(L.eval("package.loaded.game.APMENU.modes").values())
OURS, ROOT = "UI.MainMenu.Scene.FFRAP", "UI.MainMenu.Scene.Root"
scene(OURS)
assert modes() == ["ap"], "our page at the click"
assert L.eval("package.loaded.game.menuAdds") == 1, "round 88: our setting rows added for the page"
assert L.eval("package.loaded.game.menuSeed.exp") is not None, "seeded with the settings"
L.execute(f"package.loaded.game.APMENU.top = '{OURS}'")
tick(4)
assert modes() == ["ap"], "kept while the menu is on our scene"
# Round 88: the game loaded the tables again with the page open; written again, logged once
L.execute("logged = {}; package.loaded.game.APMENU.written = false")
tick(2)
assert modes() == ["ap", "ap", "ap"], modes()
assert len([s for s in logged() if "loaded again with the page open" in s]) == 1, logged()
L.execute("package.loaded.game.APMENU.written = true; package.loaded.game.APMENU.modes = { 'ap' }")
# Round 126: Custom flipped with the page open shows its rows at once (APMENU.ShowMode). Turned on,
# the sliders first take the strengths' values. A cursor left to place goes back at the next tick.
L.execute("""
  local G = package.loaded.game
  G.optionRowsCustom, G.shows, G.sliderWrites = false, {}, nil
  function G.APMENU.ShowMode(current)
    G.shows[#G.shows + 1] = current.custom
    G.optionRowsCustom = current.custom == true
    return "2 rows written"
  end
  function G.APMENU.Refocus() G.APMENU.refocus = nil; return "cursor to row 5" end
""")
shows = lambda: list(L.eval("package.loaded.game.shows").values())
tick(1)
assert shows() == [], "no flip, nothing written"
L.execute('commands["ffrap_set"]("ffrap_set", {"strength", "casual"})')
L.execute('commands["ffrap_set"]("ffrap_set", {"custom", "on"})')
L.execute("logged = {}")
tick(1)
CASUAL_BOTH = {"elevel": 100, "ehp": 100, "eatk": 100, "blevel": 100, "bhp": 65, "bpower": 90}
assert shows() == [True] and dict(L.eval("package.loaded.game.sliderWrites")) == CASUAL_BOTH, shows()
assert any("apmenu: 2 rows written" in s for s in logged()), logged()
tick(1)
assert shows() == [True], "once per flip"
L.execute("package.loaded.game.sliderWrites = nil")
L.execute('commands["ffrap_set"]("ffrap_set", {"custom", "off"})')
tick(1)
assert shows() == [True, False] and L.eval("package.loaded.game.sliderWrites") is None, "turned off: the sliders left alone"
L.execute("package.loaded.game.APMENU.refocus = 5; logged = {}")
tick(1)
assert any("apmenu: cursor to row 5" in s for s in logged()) and L.eval("package.loaded.game.APMENU.refocus") is None, logged()
L.execute('commands["ffrap_set"]("ffrap_set", {"reset"})')
# The fast tick (0.1 s) reads a flip of Custom from the option save and writes the rows in the same
# pass, not two 0.5 s ticks later. The log says how long after a switch press the flip came.
L.execute("""
  local G = package.loaded.game
  G.optionRowsCustom, G.shows, G.menuValues = false, {}, { custom = true }
  logged = {}
""")
press = L.eval('hooks["/Script/mucha.CPP_CommonMenu_RadioButtonList:ShiftRadioButtonIndex"]')
press(None, False)
L.execute("fastFn()")
assert shows() == [True], shows()
assert any(re.search(r"apmenu: Custom scaling read as on, \d+ ms after the key press", s) for s in logged()), logged()
L.execute("fastFn()")
assert shows() == [True], "once per flip"
L.execute("package.loaded.game.menuValues = { custom = false }; logged = {}")
L.execute("fastFn()")
assert shows() == [True, False] and any(s.rstrip().endswith("Custom scaling read as off") for s in logged()), \
    "no press seen (a mouse click): no time given"
L.execute("package.loaded.game.APMENU.top = nil; package.loaded.game.menuValues = { custom = true }")
L.execute("fastFn()")
assert shows() == [True, False], "only while the menu is on our page"
L.execute("package.loaded.game.APMENU.top = 'UI.MainMenu.Scene.FFRAP'; package.loaded.game.menuValues = nil")
L.execute('commands["ffrap_set"]("ffrap_set", {"reset"})')
L.execute("package.loaded.game.optionRowsCustom = nil")
# ffrap_apmenu live off leaves the list to a tab switch (round 126: on by default)
L.execute('commands["ffrap_apmenu"]("ffrap_apmenu", {"live", "on"})')
assert L.eval("package.loaded.game.APMENU.live") is True
L.execute('commands["ffrap_apmenu"]("ffrap_apmenu", {"live", "off"})')
assert L.eval("package.loaded.game.APMENU.live") is False
L.execute(f"package.loaded.game.APMENU.top = '{ROOT}'")
tick(1)
assert modes() == ["ap", "game"], "back once the menu leaves it"
scene(OURS)
scene("UI.MainMenu.Scene.System")
assert modes()[-2:] == ["ap", "game"], "another scene: back at once"
scene(OURS)
L.execute("package.loaded.game.APMENU.top = nil")
tick(4)
assert modes()[-1] == "ap", "waits for the menu to show our scene"
tick(4)
assert modes()[-1] == "game", "and gives up after 3 s"
assert any("never showed our scene" in s for s in logged()), "said why"
L.execute("package.loaded.game.APMENU.screen = 'text'")
n = len(modes())
scene(OURS)
assert len(modes()) == n, "the text page needs no switch"
# Round 85: shards turned in count once the palace has been read; and the shards the seed has
# sent, when they are more (two Tablet Shards received here, with the bag emptied by a turn-in)
L.execute("package.loaded.game.PALACE.turned = 9")
tick(2)
body = list(L.eval("package.loaded.game.APMENU.paged").values())[1].split("\n")
assert "Tablet Shards: 22 collected" in body, body
inbox("item\t0\titem\t25004\t1\tTablet Shard\nitem\t1\titem\t25004\t1\tTablet Shard\n")
L.execute("package.loaded.game.PALACE.turned = nil; function package.loaded.game.HeldCount() return 0 end")
tick(4)
body = list(L.eval("package.loaded.game.APMENU.paged").values())[1].split("\n")
assert "Tablet Shards: 2 collected" in body and "Oblivion Palace Chests: 0 ready to open" in body, body
# Round 84 (the user): a save not linked to the seed takes the entry out of the menu, once, and
# the linked save puts it back
L.execute("logged = {}")
G.slotOf = L.table_from({"900": 5})
load(G, "SD_APMENU_OTHER", "900")
n = len(apcalls())
tick(3)
assert L.eval("package.loaded.game.APMENU.unlists") >= 3 and len(apcalls()) == n, "out of the menu, not put back"
assert sum("apmenu: taken out of the menu" in s for s in logged()) == 1, "logged once"
load(G, "SD_APMENU", "0")
tick(1)
assert len(apcalls()) > n, "back in the menu"
print("archipelago page lines: ok")

# Round 74: the build, a hash of the mod's scripts, tells test installs apart while the version
# stays the same until a release. It is logged on load, and a CRLF copy gives the same build. The
# Python copy of the hash is tools/package_release.py's, which names a release's mod build.
sys.path.insert(0, str(paths.REPO / "tools"))
from package_release import MOD_SCRIPTS, mod_build  # noqa: E402

L, G = boot(CAPTURE)
build = mod_build(Path(WORK))
assert any(f"version {VERSION} (build {build})" in x for x in list(L.eval("logged").values())), "logged on load"
crlf = tempfile.mkdtemp(prefix="ffrap_crlf_")
os.makedirs(os.path.join(crlf, "Scripts"))
for name in MOD_SCRIPTS:
    text = open(os.path.join(WORK, "Scripts", name), "rb").read().replace(b"\r\n", b"\n")
    open(os.path.join(crlf, "Scripts", name), "wb").write(text.replace(b"\n", b"\r\n"))
B = runtime()
B.execute("bridge = require('bridge')")
assert B.eval(f"bridge.build('{crlf.replace(os.sep, '/')}/')") == build, "a CRLF copy"
print("build:", build, "ok")

# Round 116: a stutter like a heartbeat on slower PCs. A loop run over 25 ms is logged with its
# slow steps (at most once per 10 s), and ffrap_perf logs each loop, step and object search.
SLOW_CHEST_SCAN_MS = 40
L, G = boot(CAPTURE + """
fakeClock = 0
os.clock = function() return fakeClock end
function FindAllOf(c) fakeClock = fakeClock + 0.003; return {} end
""")
G.ready = True
G.LiveChests = L.eval(f"function() fakeClock = fakeClock + {SLOW_CHEST_SCAN_MS / 1000}; return {{}} end")
for _ in range(12):
    L.execute("tickFn()")
L.execute('FindAllOf("CPP_MapGimmick_FieldItem")')
slow = [m for m in L.eval("logged").values() if m.startswith("[FFRAP] perf: a tick took")]
assert len(slow) == 1 and f"loot {SLOW_CHEST_SCAN_MS}" in slow[0], slow
L.execute('commands["ffrap_perf"]("ffrap_perf", {})')
lines = [m for m in L.eval("logged").values() if m.startswith("[FFRAP] perf: ")]
assert any(m.startswith("[FFRAP] perf: tick 12 runs") for m in lines), lines
assert any("searches FindAllOf CPP_MapGimmick_FieldItem 1x 3 ms" in m for m in lines), lines
# Round 161: the time between a loop's runs follows the frame time, and the Lua heap shows a leak
assert any(re.match(r"\[FFRAP\] perf: tick 12 runs \(one each \d+ ms\), avg", m) for m in lines), lines
assert any(re.match(r"\[FFRAP\] perf: the last \d+ s, Lua heap \d+\.\d MB$", m) for m in lines), lines
print("timings: ok")

# Round 117 (the user): the slow steps all ran on the same tick. The extras (fast travel, rides,
# the airship's marks) and the table patches run on one tick, the locks and the loot on the other.
KOLOBOS_RUINS, SIAN_TOWN, AIRSHIP_DECK = 3040, 2170, 20001
FLOOR_FELL, FLOOR_FIXED = 111, 112
inbox("seed\tS117:0:1\ncfg\topenworld\t1\ncfg\tairship\t1\ncfg\tcontinent\tpharm\n", "w")
L, G = boot5("SD_117", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute(CAPTURE)
L.execute("""
G.map, G.story, G.flags117, G.parity = 3040, 8000, { [111] = true }, {}
function G.CurrentMap() return G.map end
function G.GetFlag(i) return G.flags117[i] == true end
function G.SetFlag(i, on) G.flags117[i] = on; return "ok", "" end
local travel = G.DungeonFastTravel
function G.DungeonFastTravel(on) G.parity.extras = G.ticksSeen % 2; return travel(on) end
function G.ContinentSync() G.parity.locks = G.ticksSeen % 2; return 0, 0 end
""")
G.chests = L.table()
for _ in range(12):
    L.execute("G.ticksSeen = (G.ticksSeen or 0) + 1")
    tick(1)
assert G.parity.extras is not None and G.parity.locks is not None and G.parity.extras != G.parity.locks, dict(G.parity)
# the airship of a seed that starts with it is a visited place from the start (no Airship item)
assert G.visited[AIRSHIP_DECK] is True, "the Map screen showed the airship grey"
# Kolobos Ruins' fallen floor stays down while the player is in the ruins, and is put back after
assert G.flags117[FLOOR_FIXED] is None, "not on the ruins' map"
G.map = SIAN_TOWN
tick(4)
assert G.flags117[FLOOR_FIXED] is True
assert sum("kolobos: the fallen floor put back, flag 112" in m for m in logged()) == 1
tick(4)
assert sum("kolobos: the fallen floor put back" in m for m in logged()) == 1, "once"
print("round 117 ticks, airship, Kolobos floor: ok")

# Round 117 (the user): a place counts for fast travel only once the player stood in it with the
# field up for two passes, not when a scene took them through. The places the save had visited
# before count. The list is the session's, kept in ap_state.txt.
GRANDPORT_117, MOZUL_117, SIAN_117, OPEN_FIELD_117 = 2030, 2100, 2170, 1000
inbox("seed\tS117w:0:1\ncfg\topenworld\t1\n", "w")
L, G = boot5("SD_117W", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute(CAPTURE)
L.execute(f"""
G.map, G.story, G.field117, G.walkedSeen = {SIAN_117}, 8000, false, {{}}
G.CONTINENT_OF = {{ [{GRANDPORT_117}] = "lanzelt", [{MOZUL_117}] = "zoldaad", [{SIAN_117}] = "pharm" }}
function G.CurrentMap() return G.map end
function G.OnField() return G.field117 end
function G.VisitedMaps() return {{ {SIAN_117} }} end
function G.UnvisitLocked(walked)
  G.walkedSeen = {{}}
  for m in pairs(walked or {{}}) do G.walkedSeen[#G.walkedSeen + 1] = m end
  table.sort(G.walkedSeen)
  return {{}}
end
""")
G.chests = L.table()
walked = lambda: list(G.walkedSeen.values())
tick(8)
assert walked() == [SIAN_117], ("the save's visited places count", walked())
assert any("fast travel: 1 places visited already count as walked in" in m for m in logs())
# a scene takes the player through Mozul Station: no field there
G.map = MOZUL_117
tick(6)
assert walked() == [SIAN_117], "a scene's visit does not count"
# on foot in Grandport: the field up for two passes
G.map, G.field117 = GRANDPORT_117, True
tick(6)
assert walked() == [GRANDPORT_117, SIAN_117], walked()
assert sum(f"fast travel: map {GRANDPORT_117} walked in" in m for m in logs()) == 1
G.map = OPEN_FIELD_117
tick(4)
assert walked() == [GRANDPORT_117, SIAN_117], "the world map is no place of a continent"
assert f"walked\t{GRANDPORT_117},{SIAN_117}\n" in read("ap_state.txt"), read("ap_state.txt")
# Hotfix for v0.32.0 (a tester): in the capital G.CurrentMap answers its shared id, 2001, which is
# no continent's map. Each map it stands for is walked in, and their cleared rows are marked again.
CAPITAL_SAME_ID, CAPITAL_MAPS = 2001, [2010, 2011, 2017]
L.execute(f"""
G.marked117 = {{}}
function G.PlacesOf(m)
  if m == {CAPITAL_SAME_ID} then return {{ {", ".join(map(str, CAPITAL_MAPS))} }} end
  return G.CONTINENT_OF[m] and {{ m }} or {{}}
end
local markAirship = G.MarkVisited
function G.MarkVisited(maps)
  if maps == G.AIRSHIP_MAPS then return markAirship(maps) end
  for _, m in ipairs(maps) do G.marked117[#G.marked117 + 1] = m end
  return {{ 2011 }}
end
""")
G.map = CAPITAL_SAME_ID
tick(6)
assert walked() == sorted(CAPITAL_MAPS + [GRANDPORT_117, SIAN_117]), walked()
assert list(G.marked117.values()) == CAPITAL_MAPS, list(G.marked117.values())
assert sum("fast travel: maps 2011 marked visited again" in m for m in logs()) == 1
G.map = OPEN_FIELD_117
tick(4)
G.map = CAPITAL_SAME_ID
tick(6)
assert len(G.marked117) == len(CAPITAL_MAPS), "walked in once"
G.map = OPEN_FIELD_117
tick(4)
# kept over a restart, for the same session
L, G = boot5("SD_117W", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute(f"""
G.map, G.story, G.walkedSeen = {OPEN_FIELD_117}, 8000, {{}}
function G.CurrentMap() return G.map end
function G.VisitedMaps() return {{}} end
function G.UnvisitLocked(walked)
  G.walkedSeen = {{}}
  for m in pairs(walked or {{}}) do G.walkedSeen[#G.walkedSeen + 1] = m end
  table.sort(G.walkedSeen)
  return {{}}
end
""")
G.chests = L.table()
tick(8)
assert list(G.walkedSeen.values()) == sorted(CAPITAL_MAPS + [GRANDPORT_117, SIAN_117]), list(G.walkedSeen.values())
# a new session starts the list again
inbox("seed\tS117x:0:1\ncfg\topenworld\t1\n", "w")
tick(2)
assert f"walked\t{GRANDPORT_117}" not in read("ap_state.txt"), read("ap_state.txt")
print("fast travel after a walk in: ok")

# Round 137 (the user): each Arena battle's first-time reward is a check, for the ranks in the seed
# (battle N is in rank N // 5 + 1), from the battles the save says are won
inbox("cfg\tbosses\t1\ncfg\tarena\t2\n")
tick(1)
# Round 141 (the user): a plain win in Kolobos Ruins marked Fledgling Battle 1 won. Outside the
# Colosseum a new clear is undone and sends nothing.
COLOSSEUM, KOLOBOS_RUINS, FLEDGLING_1 = 2016, 3040, 0
L.execute(f"G.map = {KOLOBOS_RUINS}")
tick(2)
L.execute(f"G.arenaWins = {{ {FLEDGLING_1} }}")
tick(2)
assert f"arena:{FLEDGLING_1}" not in read("ap_out.txt"), "a clear outside the Colosseum is no check"
assert G.unclearCalls == 1 and len(G.arenaWins) == 0, "and it is set back to unlocked"
# Round 142 (the user): an Arena fight runs on the stage map, and the clear shows up there. It
# stays, and the check goes out back in the Colosseum.
ARENA_STAGE = 5198
L.execute(f"G.map = {ARENA_STAGE}; G.arenaWins = {{ 2, 7, 12 }}")
tick(2)
assert G.unclearCalls == 1 and len(G.arenaWins) == 3, "a clear on the stage is kept"
assert "arena:7" not in read("ap_out.txt"), "sent back in the Colosseum"
L.execute(f"G.map = {COLOSSEUM}")
tick(2)
out = read("ap_out.txt")
assert "check\tarena:2\n" in out and "check\tarena:7\n" in out, out
assert "arena:12" not in out, "rank 3 is not in the seed"
# Round 141 (the user): in the Colosseum, off the field, the detail's first-time rewards are the
# scouted items, by battle
inbox(b64_scout("arena:7", "Hookshot", "Alice", 2, 0), "a")
tick(1)
L.execute("G.onField = false; function G.OnField() return G.onField end; G.arenaSpans = nil; fastFn()")
assert L.eval("G.arenaSpans[7].show") == "Alice's Hookshot" and L.eval("G.arenaSpans[7].text") == "Hookshot"
# Round 169: the instant hook's spans are kept on the field too. Round 170: the hook is tried on
# the field once a second, and every tick in the menu until it is on
L.execute(r"""
G.ARENA_COLORS.instant, G.ARENA_COLORS.hooked, G.arenaHookTries, G.classLoaded = true, false, 0, false
function G.ArenaColorHook(report, load)
  G.arenaHookTries, G.arenaHookLoad = G.arenaHookTries + 1, load
  if G.ARENA_COLORS.hooked then return false end
  G.ARENA_COLORS.hooked = G.classLoaded
  return G.classLoaded
end
realClock, clockNow = os.clock, 100; os.clock = function() return clockNow end
G.onField = true; fastFn(); fastFn()
""")
assert L.eval("G.ARENA_COLORS.spans[7].show") == "Alice's Hookshot", "on the field: the spans"
assert L.eval("G.arenaHookTries") == 1, "on the field: one try a second"
L.execute("clockNow = 101; fastFn()")
assert L.eval("G.arenaHookTries") == 2
L.execute("G.onField = false; fastFn(); fastFn()")
assert L.eval("G.arenaHookTries") == 4, "in the menu: every tick"
L.execute(CAPTURE + "; G.classLoaded = true; fastFn(); fastFn()")
assert L.eval("G.arenaHookTries") == 5, "registered once"
# Round 171: the class is loaded on arrival, and checked once a second after the hook is on
assert L.eval("G.arenaHookLoad") is True, "the class is loaded on arrival"
L.execute("clockNow = 102; fastFn(); fastFn()")
assert L.eval("G.arenaHookTries") == 6, "hooked: the class checked once a second"
assert any("arena rewards: SetItemData hook registered" in l for l in logs()), logs()
L.execute("G.ARENA_COLORS.instant, G.ARENA_COLORS.spans, os.clock = nil, {}, realClock")
# Clears won in the Colosseum stay once the player walks out
L.execute(f"G.map = {KOLOBOS_RUINS}")
tick(4)
assert G.unclearCalls == 1 and len(G.arenaWins) == 3
print("arena battles: ok")

# Round 137 (the user): arriving in Sanctissimus Shrine marks its four steles read
L.execute("G.map = 3250")
tick(2)
assert (G.stelesRead or 0) >= 1, "the steles are marked on arrival"
L.execute("G.map = 1000")
tick(1)
print("sanctissimus steles: ok")

# Round 138: shopsanity. A stand-in's save record bought with its limit still 1 is a purchase: the
# check, the stand-in taken back, the limit set to HANDLED; a record bought with another limit is
# only sent again; one not bought with another limit (from before) gets 1
X_POTION, MAGIC_STAFF, ETHER, KNIFE_OF_POISON, HEALING_SPRING, SHURIKEN = 14, 10805, 3, 9, 19, 206
L.execute(f"""for _, s in ipairs({{ {{ key = "shop:25:{X_POTION}", shop = 25, item = {X_POTION}, standin = {KNIFE_OF_POISON}, standinName = "Knife of Poison" }},
  {{ key = "shop:2:{MAGIC_STAFF}", shop = 2, item = {MAGIC_STAFF}, standin = {HEALING_SPRING}, standinName = "Healing Spring" }},
  {{ key = "shop:7:{ETHER}", shop = 7, item = {ETHER}, standin = {SHURIKEN}, standinName = "Shuriken" }} }}) do
  G.SHOP_SLOTS[s.key] = s
  G.SHOP_BY_STANDIN["shop:" .. s.shop .. ":" .. s.standin] = s
end
G.shopRecords = {{ {{ shop = 25, item = {KNIFE_OF_POISON}, max = 1, bought = 1, index = 1 }},
  {{ shop = 2, item = {HEALING_SPRING}, max = 2, bought = 1, index = 2 }},
  {{ shop = 7, item = {SHURIKEN}, max = 3, bought = 0, index = 3 }},
  {{ shop = 25, item = {X_POTION}, max = 5, bought = 4, index = 4 }} }}""")
# Round 163: the seed's prices and its restock switch reach the shop list
inbox(f"cfg\tbosses\t1\ncfg\tshops\t1\ncfg\trestock\t0\ncfg\tshopprices\t25:{X_POTION}=1200,2:{MAGIC_STAFF}=90\n")
tick(2)
assert L.eval("G.shopPatchArgs.restock") is False
assert L.eval(f'G.shopPatchArgs.prices["shop:25:{X_POTION}"]') == 1200 and L.eval(f'G.shopPatchArgs.prices["shop:2:{MAGIC_STAFF}"]') == 90
inbox("cfg\trestock\t1\n")
out = read("ap_out.txt")
assert f"check\tshop:25:{X_POTION}\n" in out and f"check\tshop:2:{MAGIC_STAFF}\n" in out, out
assert list(L.eval("G.taken").values()) == [KNIFE_OF_POISON], "only the new purchase's stand-in is taken back"
assert L.eval("G.shopMax[1]") == 2 and L.eval("G.shopMax[3]") == 1 and L.eval("G.shopMax[2]") is None
assert L.eval("G.shopMax[4]") is None, "a record of the slot's own item is the game's"
assert L.eval("G.shopPatches") >= 1, "the slots are written again after a purchase"
tick(2)
assert list(L.eval("G.taken").values()) == [KNIFE_OF_POISON], "handled once"
print("shops: ok")

# Round 138 part five (the user): while the shop is open, a purchase sends its check and takes the
# stand-in back at once, but the slots are written only once it closes (writing them while open
# jumbled the list); the fast tick hides the bought row meanwhile
ANTIDOTE, SMOKE_BOMB = 7, 24
L.execute(f"""local s = {{ key = "shop:25:{ANTIDOTE}", shop = 25, item = {ANTIDOTE}, standin = {SMOKE_BOMB}, standinName = "Smoke Bomb", standinDesc = "x" }}
G.SHOP_SLOTS[s.key] = s
G.SHOP_BY_STANDIN["shop:25:{SMOKE_BOMB}"] = s
G.shopRecords = {{ {{ shop = 25, item = {SMOKE_BOMB}, max = 1, bought = 1, index = 1 }} }}
G.shopMax, G.taken, G.shopPatches, G.shopOnScreen = {{}}, {{}}, 0, 25""")
inbox(b64_scout(f"shop:25:{ANTIDOTE}", "Hookshot", "Alice", 1, 0))
tick(2)
assert f"check\tshop:25:{ANTIDOTE}\n" in read("ap_out.txt")
# Round 139 (the user): no "Bought Alice's Hookshot" line; "Sent Hookshot to Alice" says it
assert not any(str(t).startswith("Bought") for t in L.eval("G.feed").values()), "no Bought line"
assert list(L.eval("G.taken").values()) == [SMOKE_BOMB] and L.eval("G.shopMax[1]") is None and L.eval("G.shopPatches") == 0
L.execute("fastFn()")
assert (L.eval("G.rowsTicks") or 0) >= 1 and L.eval("G.removedSlots") == 1, "its entry emptied, once"
assert L.eval("G.shopSpans['Smoke Bomb'].color.R") == 0.45, "the fast tick greys the bought slot's name"
# Round 138 part ten (the user): another player's item is named with the player, only the item coloured
assert L.eval("G.shopSpans['Smoke Bomb'].show") == "Alice's Hookshot"
assert L.eval("G.shopSpans['Smoke Bomb'].text") == "Hookshot"
assert L.eval("G.dialogNames['Smoke Bomb']") == "Alice's Hookshot", "the purchase dialog names the player too"
L.execute("G.shopOnScreen = nil")
tick(2)
assert L.eval("G.shopMax[1]") == 2 and L.eval("G.shopPatches") >= 1, "closed: handled and written"
assert list(L.eval("G.taken").values()) == [SMOKE_BOMB], "taken back once"
print("shops while open: ok")

# Part seven: the fast tick finds the shop itself, so a shop's names are worked out as it opens,
# not on the next slow tick
L.execute("G.shopOnScreen = 25; G.shopSpans = nil")
L.execute("fastFn()")
assert L.eval("G.shopSpans") is not None, "the names come on the fast tick"
L.execute("G.shopOnScreen = nil")
L.execute("fastFn()")
print("shops on the fast tick: ok")

# Round 214 (a tester playing in German): the shop's names and hover box matched the stand-ins'
# English text, so the stand-in showed. They are keyed on the game's own text once it is read.
SMOKE_BOMB_DE, SMOKE_BOMB_DE_DESC = "Rauchbombe", "Ermöglicht die Flucht aus einem Kampf."
L.execute(f'G.consumableTexts = {{ [{SMOKE_BOMB}] = {{ "{SMOKE_BOMB_DE}", "{SMOKE_BOMB_DE_DESC}" }}, [1] = {{ "Trank", "x" }} }}')
tick(2)
assert any('stand-in names read in the game\'s language (item 1 reads "Trank")' in l for l in logs()), logs()
L.execute("G.shopRecords = {}; G.shopOnScreen = 25")
L.execute("fastFn()")
assert L.eval(f"G.shopSpans['{SMOKE_BOMB_DE}'].show") == "Alice's Hookshot", "the German name is matched"
assert L.eval("G.shopSpans['Smoke Bomb']") is None, "not the English"
assert L.eval(f"G.dialogNames['{SMOKE_BOMB_DE}']") == "Alice's Hookshot"
assert L.eval("G.shopDescs['ErmöglichtdieFluchtauseinemKampf.']") is True, "the German hover box is hidden"
L.execute(f"G.consumableTexts = nil; G.shopOnScreen = nil; G.shopRecords = {{ {{ shop = 25, item = {SMOKE_BOMB}, max = 1, bought = 1, index = 1 }} }}")
tick(2)
L.execute("fastFn()")
print("shops in another language: ok")

# Part eight: Sell tab keeps the shop open (slots are not rewritten yet), restores Buy-tab colours
# and tooltips, and stops renaming rows; `ffrap_shop instant on` enables the hook handlers and
# turns off fast-tick polling once all hooks are registered.
L.execute(f"""G.shopRecords = {{ {{ shop = 25, item = {SMOKE_BOMB}, max = 1, bought = 1, index = 1 }} }}
G.shopMax = {{}}
G.shopOnScreen = 25; G.shopWindowOpen = true; G.shopPatches = 0; G.rowsTicks = 0""")
L.execute("fastFn()")
assert L.eval("G.shopSpans['Smoke Bomb']") is not None
L.execute("G.shopOnScreen = nil; G.shopWindowOpen = true; G.SHOP.tooltipHidden = true")
L.execute("G.SHOP_COLORS.rows = { a = {} }")
L.execute("fastFn()")
assert L.eval("G.shopSpans['Smoke Bomb']") is None, "Sell tab restores coloured rows"
assert L.eval("G.shopDescs['x']") is None, "Sell tab restores tooltip"
assert L.eval("G.rowsTicks") == 1, "Sell tab skips ShopRowsTick"
tick(2)
assert L.eval("G.shopPatches") == 0 and L.eval("G.shopMax[1]") is None, "Sell tab does not rewrite DT_ShopList while shop is open"
L.execute("G.shopWindowOpen = false; G.SHOP.tooltipHidden = nil; G.SHOP_COLORS.rows = {}")
tick(2)
assert L.eval("G.shopPatches") >= 1 and L.eval("G.shopMax[1]") == 2, "closing the shop writes the slots"

L.execute("G.shopAllHooked = true; G.shopHookAdded = {'open', 'row', 'focus', 'detail', 'buy'}; G.rowsTicks = 0")
L.execute('commands["ffrap_shop"]("ffrap_shop", { "instant", "on" })')
assert L.eval("G.SHOP_COLORS.instant") is True and L.eval("G.SHOP_COLORS.allHooked") is True
L.execute("G.shopOnScreen = 25; G.shopWindowOpen = true")
L.execute("fastFn()")
assert L.eval("G.rowsTicks") == 0, "fast-tick polling pauses when all instant hooks are registered"
L.execute("G.shopHookHandlers.open(25, {})")
L.execute("G.shopHookHandlers.row({})")
assert L.eval("G.hookRowShop") == 25 and L.eval("G.hookRowSpans['Smoke Bomb']") is not None
L.execute("G.shopHookHandlers.focus({})")
assert L.eval("G.hookFocusCalls") == 1
L.execute('commands["ffrap_shop"]("ffrap_shop", { "instant", "off" })')
L.execute("fastFn()")
assert L.eval("G.rowsTicks") == 1, "turning instant off resumes fast-tick polling"
L.execute("G.shopOnScreen = nil; G.shopWindowOpen = false")
print("shops sell tab and instant hooks: ok")

# Part nine: `list` hook (ClearBuyItemSelect) removes the bought slot, takes the stand-in back,
# and re-whites prices before GetBuyCommandEntryInfo rebuilds the shop list.
L.execute(f"""
G.SHOP_COLORS.instant = true
G.SHOP_COLORS.allHooked = true
G.shopRecords = {{ {{ shop = 25, item = {SMOKE_BOMB}, max = 1, bought = 1, index = 1 }} }}
G.shopTakenDone = nil
G.removedSlots, G.shopPriceColorsCalls, G.taken = 0, 0, {{}}
""")
L.execute(f"""local s = {{ key = "shop:25:99", shop = 25, item = 99, standin = {SMOKE_BOMB}, standinName = "Smoke Bomb", standinDesc = "x" }}
G.SHOP_SLOTS[s.key] = s
G.SHOP_BY_STANDIN["shop:25:{SMOKE_BOMB}"] = s
state_shop_reset = true""")
# Use a fresh slot key not yet in state.shopTaken:
L.execute(f"""local s2 = {{ key = "shop:25:98", shop = 25, item = 98, standin = 207, standinName = "Potion207", standinDesc = "y" }}
G.SHOP_SLOTS[s2.key] = s2
G.SHOP_BY_STANDIN["shop:25:207"] = s2
G.shopRecords = {{ {{ shop = 25, item = 207, max = 1, bought = 1, index = 1 }} }}
G.shopOnScreen = 25; G.shopWindowOpen = true""")
inbox(b64_scout("shop:25:98", "Broadsword", "Bob", 1, 0))
tick(1)
# Wait: tick(1) ran slow shopTick; test list hook directly on a fresh purchase!
L.execute(f"""local s3 = {{ key = "shop:25:97", shop = 25, item = 97, standin = 208, standinName = "Potion208", standinDesc = "z" }}
G.SHOP_SLOTS[s3.key] = s3
G.SHOP_BY_STANDIN["shop:25:208"] = s3
G.shopRecords = {{ {{ shop = 25, item = 208, max = 1, bought = 1, index = 1 }} }}
G.removedSlots, G.shopPriceColorsCalls, G.taken = 0, 0, {{}}
G.shopHookHandlers.list({{ IsValid = function() return true end, HasAnyInternalFlags = function() return false end, HasAnyFlags = function() return false end, ShopID = 25 }})
""")
assert L.eval("G.removedSlots") == 1, "list hook empties the bought slot before list rebuild"
assert list(L.eval("G.taken").values()) == [208]
assert L.eval("G.shopPriceColorsCalls") >= 1, "list hook re-whites prices before GetBuyCommandEntryInfo"
assert "check\tshop:25:97\n" in read("ap_out.txt")
L.execute('commands["ffrap_shop"]("ffrap_shop", { "instant", "off" }); G.shopOnScreen = nil; G.shopWindowOpen = false')
print("shop list hook: ok")

# Round 138 part nine: ffrap_popup instant on registers popup hooks and handles Frame-0 SetDialogTag
# and follow-up OnUpdateMessage cleanup.
L.execute("G.popupAllHooked = true; G.popupHookAdded = {'open', 'setTag', 'update'}")
L.execute('commands["ffrap_popup"]("ffrap_popup", { "instant", "on" })')
assert L.eval("G.POPUP_COLORS.instant") is True and L.eval("G.POPUP_COLORS.allHooked") is True
inbox(b64_scout("chest:3020:6", "Ocarina", "Carol", 1, 0))
L.execute("G.map = 2002")
tick(8)
L.execute("""G.chests = { { uid = 6, open = true, rowMap = 3020, rowId = 6, uniqueId = 11, typeId = 11, itemId = 1, itemNum = 1, money = -1 } }
G.saveOpen["2002:11"] = true
G.lastPopupDialog = nil; G.forceRestores = 0
dlg9 = { ready = true, tag = "hook9" }
G.popupHookHandlers.setTag(dlg9)""")
assert "check\tchest:3020:6\n" in read("ap_out.txt")
assert L.eval("G.popups[#G.popups]") == "You found Carol's:\nOcarina"
assert L.eval("G.lastPopupDialog.tag") == "hook9" and L.eval("G.forceRestores") == 1
L.execute("dlg9.ready = false; G.restores = 0; G.popupHookHandlers.update(dlg9)")
assert L.eval("G.restores") == 1 and L.eval("G.lastPopupForce") is None

# Round 138 part ten: a reused dialog runs OnUpdateMessage (which wrote the pop-up) before SetDialogTag.
# SetDialogTag on a dialog still showing our pop-up keeps it: no forced restore, nothing written.
L.execute(CAPTURE)
L.execute("G.forceRestores = 0; dlg10 = { ready = false, ours = true }; G.popupHookHandlers.setTag(dlg10)")
assert (L.eval("G.forceRestores") or 0) == 0, "our pop-up is not torn down by its own SetDialogTag"
assert any("popup hook: SetDialogTag kept our pop-up" in m for m in logged()), logged()
L.execute("dlg10.ours = false; G.popupHookHandlers.setTag(dlg10)")
assert L.eval("G.forceRestores") == 1, "a dialog not showing our pop-up is restored as before"

# Round 232 (the user): a locked safe's window shows the nearest closed chest's scouted item, by the
# player's place at that moment. A chest that is no location keeps the game's window.
SAFE_IV, SAFE_V = "chest:2031:3", "chest:2031:4"
inbox(b64_scout(SAFE_IV, "Hookshot", "Alice", 1, 0) + b64_scout(SAFE_V, "Potion", "Me", 0, 1))
L.execute("""G.peeks, G.popups, G.map = {}, {}, 2031
G.chests = {
  { uid = 3, open = false, rowMap = 2031, rowId = 3, uniqueId = 71, x = 2400, y = 67850 },
  { uid = 4, open = false, rowMap = 2031, rowId = 4, uniqueId = 47, x = 3000, y = 67850 },
  { uid = 5, open = false, rowMap = 2031, rowId = 5, uniqueId = 55, x = 3000, y = 66950 },
  { uid = 2, open = true, rowMap = 2031, rowId = 2, uniqueId = 70, x = 2400, y = 67550 } }
G.realPose = G.PlayerPose
function G.PlayerPose() return { x = G.safeX, y = G.safeY } end
G.safeX, G.safeY = 2300, 67850""")
tick(8)
L.execute("G.popupHookHandlers.setTag({}, 'locked')")
L.execute("G.safeX = 2900; G.popupHookHandlers.update({ lockedMessage = true })")
assert list(L.eval("G.peeks").values()) == ["Alice's Hookshot / Hookshot", "Potion / Potion"], list(L.eval("G.peeks").values())
assert not any(f"check\t{key}" in read("ap_out.txt") for key in (SAFE_IV, SAFE_V)), "a look sends nothing"
L.execute("G.peeks = {}; G.safeY = 66950; G.popupHookHandlers.setTag({}, 'locked')")
L.execute("G.safeY = 60000; G.popupHookHandlers.setTag({}, 'locked')")
assert L.eval("#G.peeks") == 0 and L.eval("#G.popups") == 0
assert any("locked safe: chest:2031:5 is not scouted" in m for m in logged()), logged()
assert any("locked safe: no closed chest near the player" in m for m in logged()), logged()
L.execute("G.chests, G.PlayerPose, G.map = {}, G.realPose, 2002")
tick(8)
L.execute('commands["ffrap_popup"]("ffrap_popup", { "instant", "off" })')
assert L.eval("G.POPUP_COLORS.instant") is False
print("popup instant hooks: ok")

# Round 148 (the user): with the espers as items, "You can now summon" is hidden in SetDialogTag and
# closed on the next fast tick, even with the instant pop-ups off. Without them it is left alone.
L.execute(CAPTURE)
inbox("cfg\tesperitems\t1\n")
tick(1)
L.execute("G.forceRestores = 0; G.popupHookHandlers.setTag({ summon = 'Ramuh' }, 'tag')")
assert L.eval("G.SUMMON_POPUP.pending") == "Ramuh" and (L.eval("G.forceRestores") or 0) == 0
L.execute("fastFn()")
assert L.eval("G.SUMMON_POPUP.pending") is None
assert [m.replace("[FFRAP] ", "").strip() for m in logged() if "summon pop-up" in m] == [
    "summon pop-up: CloseDialog(true) for Ramuh", "summon pop-up for Ramuh closed (a dialog still open: false)"], logged()
inbox("cfg\tesperitems\t0\n")
tick(1)
L.execute("G.popupHookHandlers.setTag({ summon = 'Ramuh' }, 'tag')")
assert L.eval("G.SUMMON_POPUP.pending") is None, "a summon from the game's own row keeps its pop-up"
print("summon pop-up: ok")

# Round 155: Chamber of Arms awakening window opens inside the sequence before flag 902 is set.
# Both hook orders (SetDialogTag first, or OnUpdateMessage first) write the scouted item and keep
# scanBosses from queueing a second pop-up when the flag turns on later; an unscouted pedestal stays vanilla.
import base64
arms_scout = base64.b64encode(b"boss:9932\tMasamune\tAlice\t1\t0").decode("ascii")
L.execute(CAPTURE)
L.execute("G.BOSSES = { { group = 9932, flag = 902, option = 'arms', need = 1 } }")
inbox(f"cfg\tbosses\t1\ncfg\tarms\t1\nscout\t{arms_scout}\n")
tick(1)
# (a) SetDialogTag runs before Text_Message has text, then OnUpdateMessage brings Text_Message
L.execute("armsFlags = {}; function G.GetFlag(i) return armsFlags[i] == true end")
L.execute("G.popups = {}; armsDlg = { awake = true }; G.popupHookHandlers.setTag(armsDlg, 'awake')")
assert L.eval("G.ARMS_POPUP.wroteAt") is None and L.eval("#G.popups") == 0, "waits for Text_Message"
L.execute("armsDlg.armsKey = 'boss:9932'; G.popupHookHandlers.update(armsDlg)")
assert list(L.eval("G.popups").values()) == ["You found Alice's:\nMasamune"], list(L.eval("G.popups").values())
assert L.eval("G.ARMS_POPUP.wroteAt") is not None
assert any("arms pop-up for boss:9932:" in m for m in logged()), logged()
# When flag 902 turns on after the sequence, scanBosses checks boss:9932 without queueing another popup
L.execute("G.popups = {}; armsFlags[902] = true")
tick(1)
assert L.eval("#G.popups") == 0, "already shown inside the sequence"
assert "check\tboss:9932\n" in read("ap_out.txt")
# (b) Unscouted pedestal leaves vanilla popups alone
L.execute("G.popups = {}; armsDlg2 = { awake = true, armsKey = 'boss:9957' }")
L.execute("G.popupHookHandlers.setTag(armsDlg2, 'awake'); G.popupHookHandlers.update(armsDlg2)")
assert L.eval("G.ARMS_POPUP.wroteAt") is None and L.eval("#G.popups") == 0, "not a location in this seed"
# (c) SetDialogTag when Text_Message is already populated (reused dialog / OnUpdateMessage first)
L.execute("G.popups = {}; armsDlg3 = { awake = true, armsKey = 'boss:9932' }")
L.execute("G.popupHookHandlers.setTag(armsDlg3, 'awake')")
assert list(L.eval("G.popups").values()) == ["You found Alice's:\nMasamune"]
assert L.eval("G.ARMS_POPUP.wroteAt") is not None
print("arms pop-up: ok")


# Round 160 (idea 65): in the seed's save with `fastskip` on, the fast tick makes the skip holds
# short while a scene may be skipped, and puts the game's hold back once when it may not.
L.execute(CAPTURE)
L.execute("G.skipWrites = {}; G.skipCan = true; fastFn()")
assert list(L.eval("G.skipWrites").values()) == [True]
assert any("fast skip: 2 skip holds set to 0.01 s" in m for m in logged()), logged()
L.execute("fastFn(); G.skipCan = false; fastFn(); fastFn()")
assert list(L.eval("G.skipWrites").values()) == [True, True, False], "kept short while it may, then back once"
L.execute('commands["ffrap_set"]("ffrap_set", {"fastskip", "off"}); G.skipCan = true; fastFn()')
assert list(L.eval("G.skipWrites").values()) == [True, True, False], "off: the game's hold"
L.execute('commands["ffrap_set"]("ffrap_set", {"fastskip", "on"}); fastFn(); G.ready = false; fastFn(); fastFn()')
assert list(L.eval("G.skipWrites").values()) == [True, True, False, True, False], "back to the game's hold out of the game"
L.execute('G.ready = true; commands["ffrap_fastskip"]("ffrap_fastskip", {})')
assert any("fastskip: hold stub" in m for m in logged()), logged()
print("fast skip: ok")


# Round 228 (idea 20): ffrap_trap. A trap asked for on the field waits for the next battle and is cast
# there once, past its opening; one asked for in the battle comes at once.
L.execute(CAPTURE)
L.execute('''
  G.trapCasts, G.trapParty, G.realParty = {}, nil, G.BattleParty
  function G.BattleParty() return G.trapParty end
  function G.PartyStatuses() return { "Rain: Slow" } end
  function G.SkillLabelDisarm(owner) G.trapUnlabelled = owner end
  function G.CastOnParty(owner, skill, prefix) G.trapCasts[#G.trapCasts + 1] = owner .. " " .. skill .. " " .. prefix; return true, "Goblin" end
  commands["ffrap_trap"]("ffrap_trap", {"slow", "Alice"})
''')
tick(6)
assert len(L.eval("G.trapCasts")) == 0, "no battle"
L.execute('G.trapParty = { { name = "Rain", hp = 100 } }')
tick(6)
assert list(L.eval("G.trapCasts").values()) == ["trap 230160 Trap from Alice: "]
assert any("trap: statuses: Rain: Slow" in m for m in logged()), logged()
L.execute('commands["ffrap_trap"]("ffrap_trap", {"sleep"})')
tick(1)
assert list(L.eval("G.trapCasts").values())[1:] == ["trap 235000 Trap: "]
L.execute("G.trapParty = nil")
tick(1)
assert L.eval("G.trapUnlabelled") == "trap"
L.execute("G.BattleParty = G.realParty")
print("trap command: ok")

# DeathLink: `cfg deathlink 1` turns it on. In the seed's save, a party wiped out in a battle sends
# one death line. A DeathLink received in a battle has an enemy cast Execution, then Defend is decided,
# with nothing sent back; one received off a battle waits for the next. `cfg deathlink 0` turns it off.
L.execute(CAPTURE)
inbox("cfg\tdeathlink\t1\n")
tick(1)
assert any("deathlink: on" in m for m in logged()), logged()
session = [l.split("\t")[1] for l in read("ap_state.txt").splitlines() if l.startswith("seed\t")][0]
deaths = lambda: [l for l in read("ap_out.txt").splitlines() if l.startswith("death\t")]
L.execute("G.battleParty = { { name = 'Rain', hp = 50, max = 300 }, { name = 'Lasswell', hp = 40, max = 280 } }")
tick(1)
assert deaths() == [], "a party that is up sends nothing"
L.execute("G.battleParty[1].hp = 0")
tick(1)
assert deaths() == [], "one member down is not a wipe"
L.execute("G.battleParty[2].hp = 0")
tick(2)
assert len(deaths()) == 1 and deaths()[0].endswith("\tThe party was wiped out"), deaths()
now = int(L.eval("os.time()"))


def received(seq):
    open(path("ap_death_in.txt"), "w", encoding="utf-8", newline="\n").write(
        f"{session}\t{seq}\t{now}\tFriend\tFriend fell\n")


L.execute("G.battleParty = nil")
tick(1)
L.execute("G.battleParty = { { name = 'Rain', hp = 120, max = 300 }, { name = 'Lid', hp = 90, max = 222 } }")
tick(5)
received(1001)
tick(1)
assert L.eval("G.kills") == 1 and L.eval("G.battleParty[1].hp") == 0, "Execution in the battle"
assert any("deathlink: from Friend: Goblin casts Execution" in m for m in logged()), logged()
tick(5)
assert L.eval("G.defends") == 1, "then Defend for the dead member"
assert any("deathlink: Defend for uid 1" in m for m in logged()), logged()
assert len(deaths()) == 1, "a battle lost to a DeathLink sends nothing back"
assert any("deathlink: Retry greyed out (stub)" in m for m in logged()), logged()
assert L.eval("G.retryWrites") == 1, "written once, renewed each tick"
L.execute("G.battleParty = nil")
tick(1)
received(1002)
tick(1)
assert any("deathlink: from Friend: held for the next battle" in m for m in logged()), logged()
assert any("deathlink: Retry given back (stub)" in m for m in logged()), "given back once the battle is gone"
assert L.eval("G.RETRY_LOCK.held") is False
L.execute('commands["ffrap_deathlink"]("ffrap_deathlink", {"status"})')
assert any("waits for the next battle" in m for m in logged()), logged()
L.execute("G.battleParty = { { name = 'Rain', hp = 120, max = 300 } }")
L.execute('commands["ffrap_deathlink"]("ffrap_deathlink", {"status"})')
assert any("deathlink: party Rain 120/300" in m for m in logged()), logged()
tick(5)
assert L.eval("G.kills") == 2 and L.eval("G.battleParty[1].hp") == 0, "applied in the next battle"
L.execute("G.battleParty = nil")
tick(1)
assert L.eval("G.strikeMode") == "death 30", L.eval("G.strikeMode")
# Round 182: the seed's mode and HP loss from the client, and `ffrap_deathlink mode` for a test
inbox("cfg\tdeathlink_mode\thp\ncfg\tdeathlink_hp\t45\n")
tick(1)
assert any("deathlink: mode hp" in m for m in logged()) and any("deathlink: HP loss 45%" in m for m in logged()), logged()
L.execute('commands["ffrap_deathlink"]("ffrap_deathlink", {"mode", "doom"})')
received(1003)
tick(1)
L.execute("G.battleParty = { { name = 'Rain', hp = 120, max = 300 } }")
tick(5)
assert L.eval("G.strikeMode") == "doom 45", L.eval("G.strikeMode")
assert any("deathlink: from Friend: Goblin casts Doom" in m for m in logged()), logged()
L.execute("G.battleParty = nil")
tick(1)
inbox("cfg\tdeathlink\t0\n")
tick(1)
L.execute("G.battleParty = { { name = 'Rain', hp = 120, max = 300 } }")
tick(1)
L.execute("G.battleParty[1].hp = 0")
tick(2)
assert len(deaths()) == 1, "off: nothing sent"
assert any("deathlink: off" in m for m in logged()), logged()
L.execute("G.battleParty = nil")
print("deathlink: ok")

# Round 215 (the user): on the seed's save, the skills tick registers the Skill List hook that shows
# a character's learned passives (game.lua's G.SKILL_PANEL).
assert L.eval("G.SKILL_PANEL.on") is True and L.eval("G.SKILL_PANEL.hooked") is True
print("skill list: ok")

# Round 216 (a tester's Lazarov was marked won with no fight): a boss's check says where the player
# was and when the last battle was won, and an error in the extras pass is logged, once.
LAZAROV, LAZAROV_FLAG, BALCONY = 9029, 1963, 5100
inbox("seed\tS216:0:1\ncfg\topenworld\t1\ncfg\tbosses\t1\n", "w")
L, G = boot5("SD_BOSSLOG", "0", {})
L.globals().G = G
L.execute(SCALE_STUB)
L.execute(CAPTURE)
L.execute("wonFlags = {}; function G.GetFlag(f) return wonFlags[f] == true end; function G.HeldCount() return 1 end")
L.execute(f"G.BOSSES = {{ {{ group = {LAZAROV}, flag = {LAZAROV_FLAG} }}, {{ group = 9027, flag = 1955 }} }}")
G.story, G.chests, G.map = 8000, L.table(), BALCONY
tick(30)
boss_lines = lambda group: [l for l in L.eval("logged").values() if f"check boss:{group}" in l]
L.execute(f"function G.MoveBossFlags() if wonFlags[{LAZAROV_FLAG}] then return nil end wonFlags[{LAZAROV_FLAG}] = true; return 'boss flags: moved 1263' end")
tick(10)
# Round 217: the save's boss flags are moved before the bosses are read
assert [l for l in L.eval("logged").values() if "boss flags:" in l and "moved 1263" in l], "the move is logged"
assert len(boss_lines(LAZAROV)) == 1 and f"(map {BALCONY}, no battle won since the game started, boss rows for map nil)" \
    in boss_lines(LAZAROV)[0], boss_lines(LAZAROV)
# The last win counts with scaling off too
L.execute('commands["ffrap_set"]("ffrap_set", {"scaling", "off"})')
L.execute('commands["ffrap_set"]("ffrap_set", {"bossscaling", "off"})')
tick(10)
G.onField = False
tick(4)
G.wins = G.wins + 1
G.onField = True
tick(1)
L.execute("wonFlags[1955] = true")
tick(10)
assert len(boss_lines(9027)) == 1 and re.search(rf"last battle won \d+ s ago on map {BALCONY}", boss_lines(9027)[0]), boss_lines(9027)
extras_lines = lambda: [l for l in L.eval("logged").values() if "extras: failed at" in l]
assert extras_lines() == [], extras_lines()
L.execute("function G.DungeonFastTravel() error('no travel table') end")
tick(20)
assert len(extras_lines()) == 1 and 'failed at "extras: travel"' in extras_lines()[0] and "no travel table" in extras_lines()[0], \
    extras_lines()
print("boss check log: ok")

# Round 230 (idea 20): trap items. Each waits for a battle, one a battle, names its sender, and is cast
# once a seed: a restart keeps the ones still waiting, and an older save brings none back.
TRAP_STUB = """
  G.trapCasts, G.trapParty = {}, nil
  function G.BattleParty() return G.trapParty end
  function G.PartyStatuses() return { "Rain: none" } end
  function G.SkillLabelDisarm() end
  function G.CastOnParty(owner, skill, prefix) G.trapCasts[#G.trapCasts + 1] = skill .. " " .. prefix; return true, "Goblin" end
"""
TRAP_ITEMS = ("item\t0\ttrap\t230160\t1\tSlow Trap from Alice\t4\tSlow Trap\n"
              "item\t1\tgil\t0\t500\t500 Gil\t0\t500 Gil\n"
              "item\t2\ttrap\t235000\t1\tSleep Trap\t4\tSleep Trap\n"
              "item\t3\ttrap\t225180\t1\tPoison Trap from Al from Bob\t4\tPoison Trap\n")


def trap_battle():
    before = len(L.eval("G.trapCasts"))
    L.execute('G.trapParty = { { name = "Rain", hp = 100 } }')
    tick(12)
    L.execute("G.trapParty = nil")
    tick(2)
    return list(L.eval("G.trapCasts").values())[before:]


def trap_boot(obj, ticks, slots):
    L, G = boot5(obj, ticks, slots)
    L.globals().G = G
    L.execute(TRAP_STUB)
    G.GrantGil = L.eval("function() return 'ok', '' end")
    G.story, G.map = 8000, 2030
    return L, G


traps_done = lambda: [l for l in read("ap_state.txt").splitlines() if l.startswith("trapsdone\t")]
inbox("seed\tS230:0:1\ncfg\topenworld\t1\n" + TRAP_ITEMS, "w")
L, G = trap_boot("SD_TRAP", "0", {"10": 2})
G.stamps["SD_TRAP"] = L.table_from({1: 0, 2: G.SeedTag("S230:0:1")})
tick(24)
assert G.stamps["SD_TRAP"][1] == 4 and len(G.trapCasts) == 0, "all in, none cast off a battle"
assert trap_battle() == ["230160 Trap from Alice: "]
assert traps_done() == ["trapsdone\t1"]
# an older save, from before the first trap: its items come again, the cast trap does not
G.stamps["SD_TRAP_OLD"] = L.table_from({1: 0, 2: G.SeedTag("S230:0:1")})
load(G, "SD_TRAP_OLD", "10")
tick(12)
assert G.stamps["SD_TRAP_OLD"][1] == 4
assert trap_battle() == ["235000 Trap: "], "the player's own trap names nobody"
# the game started again: the last one still waits
L, G = trap_boot("SD_TRAP_2", "20", {"20": 2})
G.stamps["SD_TRAP_2"] = L.table_from({1: 4, 2: G.SeedTag("S230:0:1")})
tick(24)
assert trap_battle() == ["225180 Trap from Al from Bob: "] and traps_done() == ["trapsdone\t4"]
assert trap_battle() == [], "none left"
# another PC: a stamped save and no ap_state.txt. Which traps were cast is not known, so none comes
os.remove(path("ap_state.txt"))
L, G = trap_boot("SD_TRAP_3", "30", {})
G.stamps["SD_TRAP_3"] = L.table_from({1: 3, 2: G.SeedTag("S230:0:1")})
tick(24)
assert trap_battle() == ["225180 Trap from Al from Bob: "], "only the one the save did not have yet"
print("trap items: ok")

# Round 231 (idea 81): Checks in the skills menu, for the seed's save with party skills shuffled only.
FAKE_CHECKS = """package.loaded.skill_checks = { ticks = 0 }
local C = package.loaded.skill_checks
function C.setup(h) C.info, C.logo = h.info, h.logo end
function C.Register() C.registered = true return {} end
function C.Tick() C.ticks = C.ticks + 1 return C.line end"""


def checks_boot(seed, skills):
    inbox(f"seed\t{seed}:0:1\ncfg\topenworld\t1\n{skills}scout\tskill:1001:{RAIN_TACKLE}\tHookshot\tAlice\t1\t0\n", "w")
    L, G = boot5(f"SD_{seed}", "0", {"10": 2}, FAKE_CHECKS)
    L.globals().G = G
    L.execute(SCALE_STUB)
    L.execute(SKILL_STUB)
    G.stamps[f"SD_{seed}"] = L.table_from({1: 0, 2: G.SeedTag(f"{seed}:0:1")})
    G.story, G.map = 8000, 2030
    return L


L = checks_boot("S231", f"cfg\tskills\t1\ncfg\tskillcutoff\t{SKILL_CUTOFF}\n")
tick(24)
checks = L.eval("package.loaded.skill_checks")
assert checks.registered and checks.logo.endswith("archipelago_logo.png")
info = checks.info()
assert info.cutoff == SKILL_CUTOFF and info.scout(f"skill:1001:{RAIN_TACKLE}").show == "Alice's Hookshot"
L.execute(CAPTURE)
checks.line = "1001: 13 checks"
L.execute("fastFn()")
assert checks.ticks > 0 and any("skill checks: 1001: 13 checks" in m for m in logged()), logged()
L = checks_boot("S231off", "")
tick(24)
L.execute("fastFn()")
checks = L.eval("package.loaded.skill_checks")
assert checks.registered is None and checks.ticks == 0 and checks.info() is None
print("skill checks: ok")

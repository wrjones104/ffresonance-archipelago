"""G.SkipPrologue and G.SaveAndReload against a fake new-game save (the snap_new values)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths  # noqa: E402

import sys

from lupa import lua54

SCRIPTS = str(paths.SCRIPTS).replace("\\", "/")
L = lua54.LuaRuntime(unpack_returned_tuples=True)
LEATHER_ROBE = 11500   # Fina's armor; Archwitch Fina wears one too since round 165
VANILLA_GIL = 1000     # DT_InitGameSaveData's NewGame row
L.execute(f'package.path = "{SCRIPTS}/?.lua;" .. package.path')
L.execute(r'''
-- A UE4SS-like TArray: 1-based, # works, reading one past the end grows it by a zeroed element.
function arr(t, zero)
  local a = { items = t, zero = zero == nil and 0 or zero }
  return setmetatable(a, {
    __len = function(self) return #rawget(self, "items") end,
    __index = function(self, k)
      local items = rawget(self, "items")
      if type(k) == "number" then
        if k == #items + 1 then items[k] = rawget(self, "zero") end
        return items[k]
      end
      if k == "Empty" then return function(me) local it = rawget(me, "items") for i = #it, 1, -1 do it[i] = nil end end end
    end,
    __newindex = function(self, k, v) rawget(self, "items")[k] = v end,
  })
end
local function obj(t) t.IsValid = function() return true end
  t.HasAnyInternalFlags = function() return false end; t.HasAnyFlags = function() return false end; return t end

function FName(t) return { s = t, ToString = function(self) return self.s end } end
-- A TMap of chat rows, keyed by name; Add makes an empty row, as the engine zeroes one.
function chatMap(rows)
  local m = { rows = rows }
  function m:ForEach(fn) for id, row in pairs(self.rows) do
    fn({ get = function() return FName(id) end }, { get = function() return row end }) end end
  function m:Add(k, v) self.rows[k:ToString()] = { IsReleased = false, IsAlreadyPlayed = false } end
  return m
end
local flags = {} for i = 1, 1300 do flags[i] = false end
flags[2], flags[9] = true, true                       -- flags 1 and 8: on if the skip runs at 1005
local zeros = {} for i = 1, 20 do zeros[i] = 0 end
sd = obj({
  Progress = { Progress = arr({ 1000, 0 }), eventFlag = arr(flags, false) },
  Party = { partyList = arr({ 1006 }) },
  unitParameterList = arr({
    { UnitId = 1001, JoinStatus = 1, baseParameterList = arr(zeros) },
    { UnitId = 1002, JoinStatus = 1, baseParameterList = arr({ table.unpack(zeros) }) },
    { UnitId = 1006, JoinStatus = 0, commandSkillIdList = arr({}), Experience = 1650154, HitPoint = 5199, MagicPoint = 521, EquipWeaponId = 10699,
      EquipArmorId = 11301, EquipAccessoryIdList = arr({ 12029 }),
      activeSkillIdList = arr({ 408010, 220070, 220030, 408050, 431120, 408030, 220110 }),
      baseParameterList = arr({ table.unpack(zeros) }) },
    { UnitId = 1003, JoinStatus = 1, activeSkillIdList = arr({ 403010 }), commandSkillIdList = arr({}), baseParameterList = arr({}) },
  }),
  unitGuest = { HitPoint = 0, MagicPoint = 0 },
  Player = { WinNum = 0 },
  chat = { DataMap = chatMap({ ATC11 = { IsReleased = true, IsAlreadyPlayed = false } }),
           NoticeQueue = arr({ "ATC11" }), LatestNotice = "ATC11" },
  Map = { mapId = -1, unitLocation = { X = 0.0, Y = 0.0, Z = 0.0 }, unitDirection = 0,
          airShipLocation = { X = -6748.5, Y = 7696.7, Z = 72.6 }, airShipDirection = 0, airShipIslandType = 0, IsRidingAirShip = false,
          IsIntoTheAirShip = false, IsAlreadySpawnAirship = false },
})
bag = { [10699] = 1, [11301] = 1, [12029] = 1, [1] = 4 }
visited, known, saved, reloaded = {}, {}, {}, {}
libs = {
  ["/Script/mucha.Default__CPP_BFL_SaveDataInventory"] = obj({
    SetInventoryItem = function(_, id, n) bag[id] = n end,
    FindInventory = function(_, id) return bag[id] or 0 end }),
  ["/Script/mucha.Default__CPP_BFL_SaveData_PerMap"] = obj({
    AddKnownMap = function(_, m) known[m] = true end, AddVisitedMap = function(_, m) visited[m] = true end,
    IsVisited = function(_, m) return visited[m] == true end }),
  ["/Script/mucha.Default__CPP_BFL_SaveDataProgress"] = obj({
    GetFlag = function(_, i) return sd.Progress.eventFlag[i + 1] end }),
  ["/Script/mucha.Default__CPP_BFL_SaveData"] = obj({ SaveGameData = function(_, slot) saved[#saved + 1] = slot end }),
}
function StaticFindObject(p) return libs[p] end
unitLevels, levelCalls = {}, {}
libs["/Script/mucha.Default__CPP_BFL_Unit"] = obj({
  GetMaxLevel = function() return 99 end,
  GetExpForReachLevel = function(_, id, level) return level == 1 and 0 or level * 100 end,
  SetPlayableUnitExperience = function(_, id, exp, full)
    levelCalls[#levelCalls + 1] = { id = id, full = full }
    unitLevels[id] = exp == 0 and 1 or exp / 100
  end,
  GetPlayableUnitLevel = function(_, id) return unitLevels[id] or 27 end,
})
mgr = obj({ m_pGameSaveData = sd })
mapMgr = obj({ MapTestStartByChoiceSlotLoadSaveData = function(_, slot) reloaded[#reloaded + 1] = slot end })
function FindFirstOf(c)
  if c == "CPP_MuchaSaveDataManager" then return mgr end
  if c == "CPP_MapManager" then return mapMgr end
end
-- Round 72: game.lua keeps objects between ticks as paths (G.PathOf) and finds them again with
-- StaticFindObject, which in the engine finds only objects that still exist. Fakes get a path here.
fakePaths = {}
function fakePathLookup(path)
  local o = fakePaths[path]
  if o and (not o.IsValid or o:IsValid()) then return o end
  return nil
end
local sfoBeforePaths = StaticFindObject
function StaticFindObject(p) return fakePathLookup(p) or (sfoBeforePaths and sfoBeforePaths(p)) end
function FindAllOf() return nil end
G = (require("game"))
G.PathOf = function(o) if not o then return nil end local k = "fake:" .. tostring(o); fakePaths[k] = o; return k end
''')
lua = L.eval

ok, report = L.execute("return G.SkipPrologue()")
lines = list(report.values())
print("\n".join(lines))
assert ok is True, lines
assert all(l.startswith("ok") or l.startswith("     ") for l in lines), lines
assert "     the game reads flag 14 as true" in lines[2], lines[2]

assert lua("G.StoryCounter()") == 1030
on = [i for i in range(1300) if lua(f"sd.Progress.eventFlag[{i + 1}]")]
assert on == [14, 15, 16, 18, 19, 22, 23, 26, 27, 30, 32, 33, 105, 106, 108, 110, 124, 125, 1164, 1225, 1226], on
assert lua("#sd.Party.partyList") == 2 and lua("sd.Party.partyList[1]") == 1001 and lua("sd.Party.partyList[2]") == 1002
assert lua("sd.unitParameterList[1].JoinStatus") == 0 and lua("sd.unitParameterList[2].JoinStatus") == 0
assert lua("sd.unitParameterList[1].baseParameterList[6]") == 3 and lua("sd.unitParameterList[2].baseParameterList[6]") == 0
fina = "sd.unitParameterList[3]"
for field, want in (("JoinStatus", 2), ("Experience", 0), ("HitPoint", 200), ("MagicPoint", 70),
                    ("EquipWeaponId", 10600), ("EquipArmorId", LEATHER_ROBE)):
    assert lua(f"{fina}.{field}") == want, (field, lua(f"{fina}.{field}"))
assert lua(f"#{fina}.EquipAccessoryIdList") == 0 and lua(f"#{fina}.activeSkillIdList") == 0
for item, n in ((10100, 1), (10200, 1), (11000, 2), (12000, 2), (10699, 0), (11301, 0), (12029, 0), (1, 4)):
    assert lua(f"bag[{item}]") == n, (item, lua(f"bag[{item}]"))
assert lua("sd.unitGuest.HitPoint") == 9999 and lua("sd.unitGuest.MagicPoint") == 9999 and lua("sd.Player.WinNum") == 3
for m in (5010, 2013, 20000, 3001):
    assert lua(f"visited[{m}]") is True and lua(f"known[{m}]") is True
assert lua("sd.Map.mapId") == 3001 and lua("sd.Map.unitLocation.X") == -5775.0 and lua("sd.Map.unitLocation.Z") == -197.85
assert lua("sd.Map.unitDirection") == 2

ok, detail = L.execute("return G.SaveAndReload(0)")
assert ok is True and detail == "saved to slot 0 (map 3001, flag 1 false), reloading", detail
assert lua("saved[1]") == 0 and lua("reloaded[1]") == 0

# round 8: the opening's autosave put the real position back and turned flags 1 and 8 on;
# applying the skip again (story already 1030) restores both
L.execute("""sd.Map.mapId = 10040; sd.Map.unitLocation.Y = 50000.0
  sd.Progress.eventFlag[2] = true; sd.Progress.eventFlag[9] = true""")
ok, report = L.execute("return G.SkipPrologue({ inventory = false })")
assert ok is True, list(report.values())
assert any("inventory left alone" in l for l in report.values())
assert lua("sd.Map.mapId") == 3001 and lua("sd.Map.unitLocation.Y") == 0.0
assert lua("sd.Progress.eventFlag[2]") is False and lua("sd.Progress.eventFlag[9]") is False
assert lua("#sd.Party.partyList") == 2 and lua("bag[11000]") == 2, "applying twice changes nothing else"
ok, report = L.execute("return G.SkipPrologue({ inventory = false, party = { 1003 } })")
assert ok is True, list(report.values())
assert lua("sd.unitParameterList[1].JoinStatus") == 1 and lua("sd.unitParameterList[2].JoinStatus") == 1
assert lua("sd.unitParameterList[4].JoinStatus") == 0
ok, report = L.execute("return G.SkipPrologue({ inventory = false })")
assert ok is True and lua("sd.unitParameterList[1].JoinStatus") == 0 and lua("sd.unitParameterList[4].JoinStatus") == 1

# a save that writes the real position over the map: reported, and no reload
L.execute("""libs["/Script/mucha.Default__CPP_BFL_SaveData"].SaveGameData =
  function(_, slot) saved[#saved + 1] = slot; sd.Map.mapId = 10040 end""")
ok, detail = L.execute("return G.SaveAndReload(0)")
assert ok is False and "not 3001" in detail and "Not reloading" in detail, detail
assert lua("#reloaded") == 1, "no second reload"
L.execute("""libs["/Script/mucha.Default__CPP_BFL_SaveData"].SaveGameData = function(_, slot) saved[#saved + 1] = slot end
  sd.Map.mapId = 3001""")

# 0.16.0: the open world start replaces 1030 and the Earth Shrine; the reload then checks for its
# map. 0.18.0 (round 36: the tower's two events wrote only story 8000): the default "dock" start
# writes 8000 at the dock where those events leave the player, so they do not play.
# Round 37: the user chose the air start, so it is the default.
DOCK_STORY, EVENT_STORY, TOWER_MAP, WORLD_MAP = 8000, 7090, 3280, 1000
assert lua("G.OPEN_START.name") == "air", lua("G.OPEN_START.name")
L.execute("G.OPEN_START = G.OPEN_STARTS.dock")
ok, report = L.execute("return G.SkipPrologue({ inventory = false, openStart = true })")
assert ok is True, list(report.values())
assert f"ok   story counter -> {DOCK_STORY}" in list(report.values())
# Round 37: an open world start marks every Active Time Chat as released and played
CHATS = 56
assert f"ok   active time chats: {CHATS} of {CHATS} released and played ({CHATS - 1} rows added), notices cleared, flag 31 on" in list(report.values())
assert lua("#sd.chat.NoticeQueue") == 0 and lua("sd.chat.LatestNotice:ToString()") == "None"
assert lua("sd.chat.DataMap.rows.ATC11.IsAlreadyPlayed") is True and lua("sd.chat.DataMap.rows.ATC63.IsReleased") is True
assert lua("G.ChatState()") == f"{CHATS} rows, {CHATS} released, {CHATS} played; notices [], latest None", lua("G.ChatState()")
assert lua("sd.Progress.eventFlag[32]") is True, "flag 31 is what a chat row turns on"
# Round 39: the Equip screen shows visions only with flag 24, and the story sets 21 with it
assert "ok   open world flags on: 8 features, 53 tutorials" in list(report.values())
# Round 46: Siren is an ability on both Finas, and asking again adds nothing
assert "ok   Siren: summon abilities on both Finas" in list(report.values())
fina_skills = lambda u: [v for v in L.eval(f"rawget(unitAt({u}).activeSkillIdList, 'items')").values()]
L.execute("unitAt = function(id) for i = 1, #sd.unitParameterList do if sd.unitParameterList[i].UnitId == id then return sd.unitParameterList[i] end end end")
assert fina_skills(1003) == [403010, 6, 430980], fina_skills(1003)
assert lua("#unitAt(1006).commandSkillIdList") == 1 and lua("unitAt(1003).commandSkillIdList[1]") == 6
# Round 143 (the user): with the bosses on, Siren comes from her fight. A Fina who has a summon but
# not the command gets the command (only Siren's row adds it); Siren comes once her fight's flag is
# on, unless she is an item.
SIREN, RAMUH, TITAN, SUMMON, SIREN_WON = 430980, 431010, 431040, 6, 1243
L.execute(f"unitAt(1003).activeSkillIdList, unitAt(1003).commandSkillIdList = arr({{ 403010, {RAMUH} }}), arr({{}})")
L.execute("unitAt(1006).activeSkillIdList, unitAt(1006).commandSkillIdList = arr({}), arr({})")
added = list(L.eval("G.SummonsTick(true)").values())
assert added == ["the summon command for unit 1003"], added
assert fina_skills(1003) == [403010, RAMUH, SUMMON] and lua("unitAt(1003).commandSkillIdList[1]") == SUMMON
assert fina_skills(1006) == [], "no summon, no command"
L.execute(f"sd.Progress.eventFlag[{SIREN_WON + 1}] = true")
assert list(L.eval("G.SummonsTick(false)").values()) == [], "Siren is an item"
assert list(L.eval("G.SummonsTick(true)").values()) == ["Siren"]
assert fina_skills(1006) == [SUMMON, SIREN] and lua("unitAt(1006).commandSkillIdList[1]") == SUMMON
assert list(L.eval("G.SummonsTick(true)").values()) == [], "once"
L.execute(f"sd.Progress.eventFlag[{SIREN_WON + 1}] = nil")
# An esper item: its summon on both Finas, once
ok, added = L.execute(f"return G.GrantEsper({TITAN})")
assert ok is True and added == 2, (ok, added)
assert fina_skills(1006) == [SUMMON, SIREN, TITAN]
assert L.execute(f"return G.GrantEsper({TITAN})") == (True, 0)
# Round 148 (the user): the Archipelago page lists the summons either Fina holds, in the game's order
assert list(L.eval("G.HeldSummons()").values()) == ["Siren", "Ramuh", "Titan"]
assert lua("sd.Progress.eventFlag[22]") is True and lua("sd.Progress.eventFlag[25]") is True, "flag i is element i + 1"
# Round 44: fast travel (13, 34, 1180) and the Earth Shrine's exit (102)
assert all(lua(f"sd.Progress.eventFlag[{i + 1}]") is True for i in (13, 34, 1180, 102))
# Round 45: staggering (25), Fina's summoning (28), and every tutorial marked seen
assert all(lua(f"sd.Progress.eventFlag[{i + 1}]") is True for i in (25, 28, 1160, 1199, 1217, 1229))
_events = paths.REPO / "dump/tables/FFRS/Content/Datatable/Event/TalkEvent/CDT_TalkEventData_Prod.json"
if _events.exists():
    import json
    _rows = json.loads(_events.read_text(encoding="utf8"))["Rows"]
    _seen = {f for k, r in _rows.items() if k.startswith("Tutorial_") for f in r.get("OnFlagList") or [] if f >= 1000}
    assert _seen <= set(L.eval("G.OPEN_WORLD_TUTORIALS").values()), _seen - set(L.eval("G.OPEN_WORLD_TUTORIALS").values())
assert lua("sd.Map.IsAlreadySpawnAirship") is False, "the dock start leaves the airship alone"
# the list of ids is the table's: every ATC row, and no Pinger or Nawatobi rows (dump/ is local)
_chat_table = paths.REPO / "dump/tables/FFRS/Content/Datatable/Chat/Event/CDT_ChatEventData.json" if hasattr(paths, "REPO") else None
if _chat_table and _chat_table.exists():
    import json
    _ids = sorted(k for k in json.loads(_chat_table.read_text(encoding="utf8"))["Rows"] if k.startswith("ATC"))
    assert sorted(L.eval("G.CHAT_IDS").values()) == _ids
assert lua("G.StoryCounter()") == DOCK_STORY and lua("sd.Map.mapId") == TOWER_MAP
assert lua("sd.Map.unitLocation.X") == -2704.8 and lua("sd.Map.unitLocation.Y") == -171166.7
assert lua("sd.Map.IsRidingAirShip") is False, "the dock start leaves the airship alone"
ok, detail = L.execute(f"return G.SaveAndReload(0, {TOWER_MAP})")
assert ok is True and detail == f"saved to slot 0 (map {TOWER_MAP}, flag 1 false), reloading", detail
ok, detail = L.execute("return G.SaveAndReload(0)")
assert ok is False and f"map is {TOWER_MAP}" in detail and "not 3001" in detail, "the default still expects 3001"
# 0.16.1: G.OpenStart writes only the story and the arrival, on a save that already had the skip
L.execute("sd.Progress.Progress[1] = 1030; sd.Map.mapId = 3001; sd.Player.WinNum = 12")
ok, report = L.execute("return G.OpenStart()")
assert ok is True and list(report.values())[:2] == [
    f"ok   story counter -> {DOCK_STORY}", f"ok   arrival: map {TOWER_MAP} at -2704.8, -171166.7, 3002.2"], list(report.values())
assert list(report.values())[2].startswith("ok   active time chats: 56 of 56"), list(report.values())
assert list(report.values())[3] == "ok   open world flags on: 8 features, 53 tutorials", list(report.values())
assert lua("G.StoryCounter()") == DOCK_STORY and lua("sd.Map.mapId") == TOWER_MAP
assert lua("sd.Player.WinNum") == 12, "the rest of the save is left alone"
# the "air" start: the world map, riding the airship beside the tower, with flag 31 on
L.execute("G.OPEN_START = G.OPEN_STARTS.air; sd.Progress.eventFlag[32] = false")
ok, report = L.execute("return G.OpenStart()")
assert ok is True and list(report.values())[1] == (
    f"ok   arrival: map {WORLD_MAP} at -5935.0, -8305.0, 2075.0, in the airship, flags 31 on"), list(report.values())
assert lua("sd.Map.IsRidingAirShip") is True and lua("sd.Map.airShipDirection") == 2
# Round 39: the airship stays on the map after a visit to a town only if it counts as placed
assert lua("sd.Map.IsAlreadySpawnAirship") is True
assert lua("G.AirshipState()") == "placed true, riding true, inside false, at (-5935, -8305, 2075), direction 2, island 0", lua("G.AirshipState()")
assert (lua("sd.Map.airShipLocation.X"), lua("sd.Map.airShipLocation.Y"), lua("sd.Map.airShipLocation.Z")) == (-5935.0, -8305.0, 2075.0)
assert lua("sd.Progress.eventFlag[32]") is True, "flag 31 is Lua element 32"
# the "event" start: story 7090 at the dock, so the tower's two events play
L.execute("G.OPEN_START = G.OPEN_STARTS.event")
ok, report = L.execute("return G.OpenStart()")
assert ok is True and lua("G.StoryCounter()") == EVENT_STORY and lua("sd.Map.mapId") == TOWER_MAP
L.execute("G.OPEN_START = G.OPEN_STARTS.dock; sd.Map.IsRidingAirShip = false")
# Round 69: a start on foot by Kol, with the airship parked there for when its item comes
L.execute("G.OPEN_START = G.FOOT_STARTS.lanzelt; sd.Map.IsAlreadySpawnAirship = false; sd.Map.IsRidingAirShip = true")
ok, report = L.execute("return G.OpenStart()")
assert ok is True and list(report.values())[1] == (
    f"ok   arrival: map {WORLD_MAP} at 12470.0, 14980.0, 65.0, on foot, the airship parked there"), list(report.values())
assert lua("sd.Map.IsRidingAirShip") is False and lua("sd.Map.IsAlreadySpawnAirship") is True
assert (lua("sd.Map.airShipLocation.X"), lua("sd.Map.airShipLocation.Y")) == (12470.0, 14980.0)
assert lua("G.ParkAirship(300, 400, 5)") is True and lua("sd.Map.airShipLocation.Y") == 400
L.execute("G.OPEN_START = G.OPEN_STARTS.dock")

# Round 44: a seed's own starting party, here Jake leading Archwitch Fina. They join, Rain and
# Lasswell do not, Fina stays usable with her first ability, and the bag holds the starters' gear.
L.execute("""sd.Progress.Progress[1] = 1005; bag = { [10699] = 1, [11301] = 1, [12029] = 1 }
  sd.Party.partyList = arr({ 1006 })
  G.OPEN_START = G.OPEN_STARTS.air
  unitAt = function(id) for i = 1, #sd.unitParameterList do if sd.unitParameterList[i].UnitId == id then return sd.unitParameterList[i] end end end
  table.insert(rawget(sd.unitParameterList, "items"), { UnitId = 1007, JoinStatus = 1, baseParameterList = arr({}) })
  unitAt(1001).JoinStatus = 1; unitAt(1002).JoinStatus = 1""")
ok, report = L.execute("return G.SkipPrologue({ openStart = true, party = { 1007, 1006 } })")
lines = list(report.values())
assert ok is True, lines
assert "ok   party -> [1007, 1006]" in lines and "ok   join status: Jake, Archwitch Fina 0" in lines, lines
# Round 72: fast travel showed Grandshelt Castle (2013) and the Earth Shrine (3001) from the start,
# past the continent locks. An open start in the airship marks only the battlefield and its deck.
assert "ok   maps known and visited: 5010, 20000" in lines, lines
assert lua("unitAt(1007).JoinStatus") == 0 and lua("unitAt(1006).JoinStatus") == 0 and lua("unitAt(1001).JoinStatus") == 1
assert lua("unitAt(1006).activeSkillIdList[1]") == 408010 and lua("unitAt(1006).EquipWeaponId") == 10600
assert lua("bag[10700]") == 1 and lua("bag[12022]") == 1 and lua("bag[10600]") == 1, "Jake's and her gear"
assert lua(f"bag[{LEATHER_ROBE}]") == 1 and lua("unitAt(1006).EquipArmorId") == LEATHER_ROBE, "round 165: her robe"
assert lua("bag[10100]") is None and lua("bag[10699]") == 0, "Rain's gear stays out, the prologue gear goes"
# Round 44: everyone starts at level 1 with HP and MP filled, Jake's 27 included
assert "ok   party levels: all 8 at level 1" in lines, lines
assert lua("unitLevels[1007]") == 1 and lua("levelCalls[#levelCalls].full") is True
# Round 44: a join ends with JoinStatus 0 and usable. Round 46: and no spare copy of the gear
L.execute("""unitAt(1002).JoinStatus = 1; unitAt(1002).IsUsable = false
libs["/Script/mucha.Default__CPP_BFL_SaveDataInventory"].AddInventory = function(_, id, n) bag[id] = (bag[id] or 0) + n end
bag[10200] = nil""")
L.execute("G.FinishJoin(1002)")
assert lua("unitAt(1002).JoinStatus") == 0 and lua("unitAt(1002).IsUsable") is True and lua("bag[10200]") is None
# Round 44: the save slot's level is Rain's, so while she is away it follows the party
L.execute("""G.PartyLevel = function() return 9, "1007:9" end
G.UnitJoinStatus = function(id) return joinOf[id] end
joinOf = { [1001] = 1 }""")
assert lua("G.SyncSlotLevel()") is True and lua("unitLevels[1001]") == 9
assert lua("G.SyncSlotLevel()") is False, "already there"
L.execute("joinOf[1001] = 0; G.PartyLevel = function() return 20, 'x' end")
assert lua("G.SyncSlotLevel()") is False and lua("unitLevels[1001]") == 9, "once she has joined, her level is her own"
L.execute("G.UnitJoinStatus = nil")
# Round 45: the moogle's screen is closed while the save owns no vision, and opens with the first
L.execute("""
function nameOf(s) return { get = function() return { ToString = function() return s end } end } end
shopRows = { VisionUpgrade = { EventType = 1 }, VisionUpgrade_Main = { EventType = 1 }, FEV_Town_10Cry_41_720_01 = { EventType = 1 },
             Other = { EventType = 1 } }
libs["/Game/Datatable/Event/TalkEvent/CDT_TalkEventData_Prod.CDT_TalkEventData_Prod"] = {
  GetFullName = function() return "CDT" end, IsValid = function() return true end,
  HasAnyInternalFlags = function() return false end, HasAnyFlags = function() return false end,
  ForEachRow = function(_, fn) for k, r in pairs(shopRows) do fn(nameOf(k), r) end end,
  FindRow = function(_, k) return shopRows[k] end }
sd.visionList = arr({}, 0)""")
blocked, rows = L.execute("return G.VisionShopGuard(false, true)")
assert blocked is True and rows == 3 and lua("shopRows.VisionUpgrade.EventType") == 0 and lua("shopRows.Other.EventType") == 1
assert lua("G.VisionShopGuard(false, true)") is None, "no writes while nothing changes"
# Round 100: a save not linked to the seed gets the game's rows back, though it owns no vision
blocked, rows = L.execute("return G.VisionShopGuard(false, false)")
assert blocked is False and rows == 3 and lua("shopRows.VisionUpgrade.EventType") == 1
assert lua("G.VisionShopGuard(true, false)") is None, "and is left alone after that"
blocked, rows = L.execute("return G.VisionShopGuard(true, true)")
assert blocked is True and rows == 3, "the seed's save closes it again"
L.execute("sd.visionList = arr({ 13017 }, 0)")
blocked, rows = L.execute("return G.VisionShopGuard(false, true)")
assert blocked is False and rows == 3 and lua("shopRows.FEV_Town_10Cry_41_720_01.EventType") == 1
L.execute("""sd.visionList = nil""")
# Round 46: the crystals skip to their last row, which keeps its flags and gives nothing
L.execute("""
local function cont(id) return { EventId = FName(id) } end
crystalRows = { Int_LegendEV_10_01 = { EventType = 0, ContinuousEventList = { cont("Int_LegendEV_10_01_MV") } },
  Int_LegendEV_10_01_Short = { EventType = 0, ContinuousEventList = { cont("Int_LegendEV_10_01_MV") } },
  Int_LegendEV_10_07 = { EventType = 0, ObtainItemList = arr({ { ID = 13120 } }), OnFlagList = arr({ 1000, 1017 }) },
  Int_LegendEV_10_02_MV = { EventType = 0 } }
shopRows = crystalRows""")
assert lua("G.CrystalsPatch()") == 3
assert lua("crystalRows.Int_LegendEV_10_01.ContinuousEventList[1].EventId:ToString()") == "Int_LegendEV_10_07"
assert lua("crystalRows.Int_LegendEV_10_01_Short.ContinuousEventList[1].EventId:ToString()") == "Int_LegendEV_10_07"
assert lua("crystalRows.Int_LegendEV_10_01.EventType") == 1 and lua("crystalRows.Int_LegendEV_10_02_MV.EventType") == 0
assert lua("#crystalRows.Int_LegendEV_10_07.ObtainItemList") == 0 and lua("#crystalRows.Int_LegendEV_10_07.OnFlagList") == 2
_crystals = [r.split("\t") for r in (paths.REPO / "data/crystals.tsv").read_text(encoding="utf8").splitlines()[1:]]
_lua = [(c["event"], c["map"], c["flag"]) for c in L.eval("G.CRYSTALS").values()]
assert sorted(_lua) == sorted((int(a), int(b), int(c)) for a, b, c, _ in _crystals), "data/crystals.tsv and G.CRYSTALS differ"
POTION = 1
# Round 59: the boss win rows lose their own reward and story value; other rows are left alone.
# Round 60: the reward becomes one Potion, so the win's pop-up still comes up
L.execute("""
bossRows = { StrEne_C01_Orge_Destroy = { ObtainItemList = arr({ { ID = 25000, Num = 3 } }), OnFlagList = arr({ 146, 1231 }) },
  Dng_08Gro_43_BattleEnd_01 = { ProgressList = arr({ { ID = 0, Value = 6123 } }), OnFlagList = arr({ 608 }), ObtainItemList = arr({}, { ID = 0, Num = 0 }) },
  SubEv_BarrierReleased_BattleEnd_01_A = { ProgressList = arr({ { ID = 0, Value = 5110 } }), OnFlagList = arr({ 526 }) },
  C01_008_02 = { EventType = 0, OnFlagList = arr({ 101 }), OffFlagList = arr({}), ProgressList = arr({ { ID = 0, Value = 1045 } }),
                 ContinuousEventList = arr({ { Condition = "x", EventId = nameOf("None") } }) },
  StrEne_CompleteTrophyGet = { ObtainItemList = arr({ { ID = 1 } }), ProgressList = arr({ { ID = 0, Value = 1 } }) } }
bossGroups = { [9004] = { ID = 9004, battleEventId = 10, battleFinishEventId = nameOf("C01_008_02"),
  battleFinishLoseEventId = nameOf("Lose"), battleFinishEscapeEventId = nameOf("Esc"),
  isResultSkipOnWin = true, isResultSkipOnLose = true },
  [9051] = { ID = 9051, battleEventId = 8080, battleFinishEventId = nameOf("C08_811_01"),
  battleFinishLoseEventId = nameOf("None"), battleFinishEscapeEventId = nameOf("None"),
  isResultSkipOnWin = false, isResultSkipOnLose = false } }
libs["/Game/Datatable/Encount/DT_BattleGroup.DT_BattleGroup"] = {
  GetFullName = function() return "bg1" end, IsValid = function() return true end,
  HasAnyInternalFlags = function() return false end, HasAnyFlags = function() return false end,
  ForEachRow = function(_, fn) for k, r in pairs(bossGroups) do fn(nameOf(tostring(k)), r) end end }
shopRows = bossRows""")
assert lua("G.BossesPatch()") == 7
# Round 97: a finish row with no reward gets the stand-in, so its boss's pop-up comes up
assert (lua("#bossRows.Dng_08Gro_43_BattleEnd_01.ObtainItemList"), lua("bossRows.Dng_08Gro_43_BattleEnd_01.ObtainItemList[1].ID")) == (1, POTION)
assert lua("#bossRows.StrEne_C01_Orge_Destroy.ObtainItemList") == 1 and lua("#bossRows.StrEne_C01_Orge_Destroy.OnFlagList") == 2
assert (lua("bossRows.StrEne_C01_Orge_Destroy.ObtainItemList[1].ID"), lua("bossRows.StrEne_C01_Orge_Destroy.ObtainItemList[1].Num")) == (POTION, 1)
assert lua("#bossRows.Dng_08Gro_43_BattleEnd_01.ProgressList") == 0 and lua("#bossRows.Dng_08Gro_43_BattleEnd_01.OnFlagList") == 1
assert lua("#bossRows.SubEv_BarrierReleased_BattleEnd_01_A.ProgressList") == 0
assert lua("bossRows.C01_008_02.EventType") == 1 and lua("#bossRows.C01_008_02.ProgressList") == 0
assert lua("bossRows.C01_008_02.ContinuousEventList[1].EventId:ToString()") == "SubEv_C02_SymbolEnemy_Encount"
assert lua("bossGroups[9004].battleEventId") == -1 and lua("bossGroups[9004].battleFinishEventId:ToString()") == "Gim_EV_Majipot_Delete_02"
assert lua("bossGroups[9004].isResultSkipOnWin") is False
# Round 141: Behemoth's battle script plays the support hits that break his defence; without it
# every hit did 1 damage. His win row is still the mod's.
BEHEMOTH_SCRIPT = 8080
assert lua("bossGroups[9051].battleEventId") == BEHEMOTH_SCRIPT
assert lua("bossGroups[9051].battleFinishEventId:ToString()") == "Gim_EV_Majipot_Delete_05"
assert lua("#bossRows.StrEne_CompleteTrophyGet.ObtainItemList") == 1 and lua("#bossRows.StrEne_CompleteTrophyGet.ProgressList") == 1
L.execute('libs["/Game/Datatable/Encount/DT_BattleGroup.DT_BattleGroup"] = nil')
_bosses = [r.split("\t") for r in (paths.REPO / "data/bosses.tsv").read_text(encoding="utf8").splitlines()[1:]]
_lua = [(b["group"], b["flag"] or 0) for b in L.eval("G.BOSSES").values()]
assert sorted(_lua) == sorted((int(r[0]), int(r[1] or 0)) for r in _bosses), "data/bosses.tsv and G.BOSSES differ"
_flags = [flag for _, flag in _lua if flag]
assert len(set(_flags)) == len(_flags), "a win flag is one boss"
# Round 136: a boss with no win flag is won by its counter (Odin's Shadow)
by_counter = [(b["group"], b["progress"], b["value"], b["option"]) for b in L.eval("G.BOSSES").values() if not b["flag"]]
assert by_counter == [(9913, 17, 30, "espers")], by_counter
L.execute("shopRows = crystalRows")
# Round 168 (idea 69): the update's Colosseum compensation spot gets a condition that never holds,
# and is hidden with no collision; other spots are left alone.
L.execute("""
function spot(visible, hidden)
  local a = { VisibleCondition = visible }
  function a:SetActorHiddenInGame(h) self.hiddenSet = h end
  function a:SetActorEnableCollision(c) self.collision = c end
  return { actor = a, visible = visible, hidden = hidden } end
comp, story = spot("!{IsPlayingEvent}&{IsCompensationItem}", false), spot("{progress:30}>=20", false)""")
assert lua("G.HideCompensationSpot(story)") is False and lua("story.actor.hiddenSet") is None
assert lua("G.HideCompensationSpot(comp)") is True
assert lua("comp.actor.VisibleCondition") == "{IsCompensationItem}&!{IsCompensationItem}"
assert lua("comp.actor.hiddenSet") is True and lua("comp.actor.collision") is False
L.execute("comp = spot(comp.actor.VisibleCondition, true)")
assert lua("G.HideCompensationSpot(comp)") is False, "already hidden"
L.execute("comp = spot(comp.actor.VisibleCondition, false)")
assert lua("G.HideCompensationSpot(comp)") is True, "the game showed it again"
# Round 46: a shiny that is a location is blanked; a key item, a story spot and an open one are not
L.execute("""
function shiny(id, money, open) local a = { m_ItemId = id, m_ItemNum = 2, m_Money = money }
  return { actor = a, itemId = id, money = money, open = open } end
s1, s2, s3, s4, s5 = shiny(10302, -1), shiny(25004, -1), shiny(-1, -1), shiny(10302, -1, true), shiny(-1, 500)""")
assert lua("G.BlankFieldItem(s1, false, true)") is False, "shards only: a normal shiny stays"
assert lua("G.BlankFieldItem(s1, true, false)") is True and lua("s1.actor.m_ItemId") == -1 and lua("s1.actor.m_Money") == 0
assert lua("s1.actor.m_ItemNum") == 0, "nothing in it (round 81)"
assert lua("G.BlankFieldItem(s5, true, false)") is True and lua("s5.actor.m_Money") == 0, "gil too"
assert lua("G.BlankFieldItem(s2, true, false)") is False and lua("s2.actor.m_ItemId") == 25004, "without the option a Tablet Shard stays"
assert lua("G.BlankFieldItem(s3, true, true)") is False and lua("G.BlankFieldItem(s4, true, true)") is False
L.execute("s1.itemId, s1.money = -1, 0")
assert lua("G.BlankFieldItem(s1, true, true)") is False, "already blank"
# Round 47: with the option a Tablet Shard shiny is blanked too; another key item never is
assert lua("G.BlankFieldItem(s2, false, true)") is True and lua("s2.actor.m_ItemId") == -1
L.execute("s6 = shiny(20009, -1)")
assert lua("G.BlankFieldItem(s6, false, true)") is False, "shards only: a key card stays"
assert lua("G.BlankFieldItem(s6, true, false)") is True and lua("s6.actor.m_ItemId") == -1, \
    "round 97: a lab key card's spot is a location, blanked"
CABIN_KEY = 20033
L.execute(f"s8 = shiny({CABIN_KEY}, -1)")
assert lua("G.BlankFieldItem(s8, true, true)") is False, "another key item stays"
# Round 74: a shiny holding a Magicite Shard is a location, as Magicite chests are
MAGICITE_SHARD = 25000
L.execute(f"s7 = shiny({MAGICITE_SHARD}, -1)")
assert lua("G.BlankFieldItem(s7, false, true)") is False, "shards only: it stays"
assert lua("G.BlankFieldItem(s7, true, false)") is True and lua("s7.actor.m_ItemId") == -1
# Round 45: a chest holding Magicite is blanked like the others; a key item's stays
L.execute("""
chestRows = { { mapId = 3030, ID = 1, ItemId = 25000, ItemNum = 1, Money = -1 }, { mapId = 2031, ID = 20, ItemId = 20016, ItemNum = 1, Money = -1 },
              { mapId = 2020, ID = 1, ItemId = 1, ItemNum = 2, Money = -1 } }
libs["/Game/Datatable/Map/Gimmick/TreasureBox/CDT_MapGimmickTreasureBox.CDT_MapGimmickTreasureBox"] = {
  GetFullName = function() return "chests" end, IsValid = function() return true end,
  HasAnyInternalFlags = function() return false end, HasAnyFlags = function() return false end,
  ForEachRow = function(_, fn) for _, r in ipairs(chestRows) do fn("r", r) end end }
""")
assert lua("G.BlankChests(true)") == 2
assert lua("chestRows[1].ItemId") == -1 and lua("chestRows[1].Money") == 0, "Magicite is blanked"
assert lua("chestRows[2].ItemId") == 20016, "a key item stays"
assert lua("G.BlankChests(false)") == 2 and lua("chestRows[1].ItemId") == 25000, "and it comes back"
# Round 75: with the radar's treasures on, Mt. Reizan's chest with the Resonance Stone is a location
RESONANCE_STONE = 27007
L.execute(f"chestRows[2].ItemId = {RESONANCE_STONE}")
assert lua("G.BlankChests(true)") == 2 and lua("chestRows[2].ItemId") == RESONANCE_STONE, "radar off: the part stays"
L.execute("G.BlankChests(false); G.blankRadarParts = true")
assert lua("G.BlankChests(true)") == 3 and lua("chestRows[2].ItemId") == -1, "radar on: blanked"
L.execute("G.BlankChests(false); G.blankRadarParts = false")
# Round 133 (the user): a seed with cfg adamantite has the Adamantite chests as locations
ADAMANTITE = 20016
L.execute(f"chestRows[2].ItemId = {ADAMANTITE}")
assert lua("G.BlankChests(true)") == 2 and lua("chestRows[2].ItemId") == ADAMANTITE, "an older seed: it stays"
L.execute("G.BlankChests(false); G.blankAdamantite = true")
assert lua("G.BlankChests(true)") == 3 and lua("chestRows[2].ItemId") == -1, "cfg adamantite: blanked"
L.execute("G.BlankChests(false); G.blankAdamantite = false")
# a member who joins later can be set to the party's level, above or below his own
ok, detail = L.execute("return G.SetUnitLevel(1007, 12)")
assert ok is True and detail == "level 12" and lua("unitLevels[1007]") == 12, detail
L.execute("""libs["/Script/mucha.Default__CPP_BFL_Unit"].GetMaxLevel = function() return 15 end""")
ok, detail = L.execute("return G.SetUnitLevel(1007, 40)")
assert ok is True and detail == "level 15", "held to the game's cap"
L.execute("""libs["/Script/mucha.Default__CPP_BFL_Unit"].GetMaxLevel = function() return 99 end""")
L.execute("sd.Party.partyList = arr({ 1006 }); G.OPEN_START = G.OPEN_STARTS.dock")

# the plain prologue skip leaves the chats alone, and a save with no chat data fails the step only
L.execute("sd.chat.DataMap.rows = {}")
ok, report = L.execute("return G.SkipPrologue({ inventory = false })")
assert ok is True and lua("next(sd.chat.DataMap.rows)") is None
L.execute("savedChat = sd.chat; sd.chat = nil")
ok, report = L.execute("return G.OpenStart()")
assert ok is False and list(report.values())[2] == "FAIL active time chats: the save has no chat data"
L.execute("sd.chat = savedChat; G.OPEN_START = G.OPEN_STARTS.dock")

# 0.7.0: an Archipelago item granted before the skip with a starter item's id is kept
L.execute("bag = { [10699] = 1, [11301] = 1, [12029] = 1, [12000] = 1 }; sd.Progress.Progress[1] = 1005")
ok, report = L.execute("return G.SkipPrologue()")
assert ok is True, list(report.values())
assert lua("bag[12000]") == 3 and lua("bag[10699]") == 0 and lua("bag[10100]") == 1, lua("bag[12000]")

# a missing library is reported, and the rest still runs
L.execute('libs["/Script/mucha.Default__CPP_BFL_SaveDataInventory"] = nil; sd.Progress.Progress[1] = 1000')
ok, report = L.execute("return G.SkipPrologue()")
lines = list(report.values())
assert ok is False and any(l.startswith("FAIL inventory") for l in lines), lines
assert sum(1 for l in lines if l.startswith("FAIL")) == 1, lines
# no map manager: the save is written but the reload is left to the player
L.execute("mapMgr.IsValid = function() return false end")
ok, detail = L.execute("return G.SaveAndReload(2)")
assert ok is False and "load the slot by hand" in detail, detail
# Round 49: the boss fight test makes the closed chests near you traps for the group, takes the
# story's scenes off the group, and puts it all back
L.execute("""
talkRows = { ["12Arms_01Sword_1stAwake_Victory"] = { EventType = 0, ObtainItemList = arr({ { ID = 10199 } }), OnFlagList = arr({ 901, 1237 }) },
  ["12Arms_01Sword_1stAwake_Encount"] = { EventType = 0, encountGroupId = 9957 },
  Gim_EV_Majipot_Delete_02 = { EventType = 0, OnFlagList = arr({ 915 }), ObtainItemList = arr({}, { ID = 0, Num = 0 }) },
  Other = { EventType = 0, encountGroupId = 5 } }
shopRows = talkRows
siren = { ID = 9013, battleEventId = 77, battleFinishEventId = FName("C01_037_01"), battleFinishLoseEventId = FName("None"),
          battleFinishEscapeEventId = FName("None"), isResultSkipOnWin = true, isResultSkipOnLose = false }
libs["/Game/Datatable/Encount/DT_BattleGroup.DT_BattleGroup"] = {
  GetFullName = function() return "DT" end, IsValid = function() return true end,
  HasAnyInternalFlags = function() return false end, HasAnyFlags = function() return false end,
  ForEachRow = function(_, fn) groupWalks = groupWalks + 1; fn(nameOf("Siren"), siren) end }
groupWalks = 0
local function chest(map, id) return { mapId = map, ID = id, ItemId = 3, ItemNum = 1, Money = -1, IsTrap = false,
  battleGroupId = -1, battleFinishEventId = FName("None") } end
chestRows = { chest(3020, 1), chest(3020, 2), chest(3020, 3), chest(2000, 1) }
local function actor(data, open) return { IsValid = function() return true end, HasAnyInternalFlags = function() return false end,
  HasAnyFlags = function() return false end, m_Id = data.ID, m_IsOpen = open, m_TreasureBoxData = data } end
nearChests = { actor(chest(3020, 1), false), actor(chest(3020, 2), true) }
function FindAllOf(c) if c == "CPP_MapGimmick_TreasureBox" then return nearChests end return nil end
libs["/Script/mucha.Default__CPP_BFL_SaveDataProgress"].SetFlag = function(_, i, on) sd.Progress.eventFlag[i + 1] = on end
sd.Progress.eventFlag[1441] = true
said = {}
function say(s) said[#said + 1] = s end""")
ok, detail = L.execute("return G.BossTestArm(1, say)")
assert ok is False and "no battle group 1" in detail, detail
ok, detail = L.execute("return G.BossTestArm(9013, say)")
assert ok is True and "1 chests near you (1 table rows, 1 live), 1 pedestal rows" in detail, detail
fight = 'talkRows["12Arms_01Sword_1stAwake_Encount"].encountGroupId'
assert lua(fight) == 9013 and lua("talkRows.Other.encountGroupId") == 5, "only the sword pedestal's fight row"
assert lua("chestRows[1].IsTrap") is True and lua("chestRows[1].battleGroupId") == 9013
assert lua("chestRows[1].battleFinishEventId:ToString()") == "12Arms_01Sword_1stAwake_Victory"
assert lua("nearChests[1].m_TreasureBoxData.IsTrap") is True and lua("nearChests[1].m_TreasureBoxData.battleGroupId") == 9013, "the live copy too"
# Round 143 (the user): with the espers as items, an esper fight's win row adds the summon command
# in place of its summon (Summon620_Ramuh_03 and Summon680_Titan_04_01 as in the dump)
L.execute("""talkRows.Summon620_Ramuh_03 = { AbilitySettings = { UnitSettings = arr({
    { UnitId = 1003, AddAbilities = arr({ 6, 431010 }) }, { UnitId = 1006, AddAbilities = arr({ 6, 431010 }) } }) } }
talkRows.Summon680_Titan_04_01 = { AbilitySettings = { UnitSettings = arr({ { UnitId = 1003, AddAbilities = arr({ 431040 }) } }) } }""")
assert lua("G.EsperRowsPatch()") == 3
assert lua("talkRows.Summon620_Ramuh_03.AbilitySettings.UnitSettings[2].AddAbilities[2]") == 6
assert lua("talkRows.Summon680_Titan_04_01.AbilitySettings.UnitSettings[1].AddAbilities[1]") == 6
assert lua("G.EsperRowsPatch()") == 0, "nothing twice"
L.execute("talkRows.Summon620_Ramuh_03, talkRows.Summon680_Titan_04_01 = nil, nil")
assert lua("chestRows[2].IsTrap") is False and lua("chestRows[3].IsTrap") is False, "an opened chest and one far away stay"
win = 'talkRows["12Arms_01Sword_1stAwake_Victory"]'
assert lua(win + ".EventType") == 0, "still a Sequence row, so its scene fades the screen back in"
assert lua("#" + win + ".ObtainItemList") == 0
assert lua(win + ".OnFlagList[1]") == 1440 and lua(win + ".OnFlagList[2]") == 1440
assert lua("siren.battleEventId") == -1 and lua("siren.battleFinishEventId:ToString()") == "12Arms_01Sword_1stAwake_Victory"
assert lua("siren.isResultSkipOnWin") is False
assert lua("sd.Progress.eventFlag[1441]") is False, "the win flag starts off"
assert "start 77, win C01_037_01" in " ".join(L.eval("said").values()), "the group's own events are logged"
ok, detail = L.execute("return G.BossTestArm(9013, say)")
assert ok is True, "arming again starts from the originals"
assert L.execute("return G.BossTestOff(say)") == 5, "the fight row, the win row, two copies of the chest, and the group"
assert lua(fight) == 9957
assert lua("chestRows[1].IsTrap") is False and lua("chestRows[1].battleGroupId") == -1
assert lua("chestRows[1].battleFinishEventId:ToString()") == "None" and lua("nearChests[1].m_TreasureBoxData.IsTrap") is False
assert lua(win + ".OnFlagList[1]") == 901 and lua(win + ".OnFlagList[2]") == 1237 and lua(win + ".EventType") == 0
# quiet: the win row is the magic pots' after-win row, whose flag is ours while the test is on
pot = "talkRows.Gim_EV_Majipot_Delete_02.OnFlagList[1]"
ok, detail = L.execute("return G.BossTestArm(9013, say, true)")
assert ok is True and lua("siren.battleFinishEventId:ToString()") == "Gim_EV_Majipot_Delete_02"
assert lua("chestRows[1].battleFinishEventId:ToString()") == "Gim_EV_Majipot_Delete_02"
assert lua(pot) == 1440 and lua(win + ".OnFlagList[1]") == 901, "the Victory row is left alone"
L.execute("G.BossTestOff(say)")
assert lua(pot) == 915
assert lua("siren.battleEventId") == 77 and lua("siren.battleFinishEventId:ToString()") == "C01_037_01" and lua("siren.isResultSkipOnWin") is True
assert L.execute("return G.BossTestOff(say)") == 0, "nothing to undo"
L.execute("nearChests = {}")
ok, detail = L.execute("return G.BossTestArm(9013, say)")
assert ok is True and "0 chests near you" in detail and lua(fight) == 9013, "the pedestal works with no chest near"
L.execute("G.BossTestOff(say)")
# Round 62: story boss triggers on maps 3000, 3040 and 2050
L.execute("""
talkRows.SubEv_C02_SymbolEnemy_Encount = { EventType = 0, encountGroupId = 9009 }
storyActors = {
  BP_MapGimmick_EventTrigger_C = { { IsValid = function() return true end, HasAnyInternalFlags = function() return false end,
    HasAnyFlags = function() return false end, m_EventList = arr({ { Condition = "{progress:0}==1040", EventId = nameOf("C01_008_02") } }),
    m_FlagCondition = "", VisibleCondition = "",
    SetGimmickCondition = function(s, c) s.gimmickCond = c end, SetVisible = function(s, v) s.vis = v end,
    SetActorEnableCollision = function(s, v) s.col = v end } },
  BP_MapUnit_NPC_C = { { IsValid = function() return true end, HasAnyInternalFlags = function() return false end,
    HasAnyFlags = function() return false end, m_MapUnitId = 10003, m_VisiblFlagCondition = "",
    SetVisible = function(s, v) s.vis = v end, SetActorHiddenInGame = function(s, v) s.bHidden = v end,
    SetActorEnableCollision = function(s, v) s.col = v end },
    { IsValid = function() return true end, HasAnyInternalFlags = function() return false end,
    HasAnyFlags = function() return false end, m_MapUnitId = 10037, m_VisiblFlagCondition = "",
    m_EventSettings = { EventList = arr({ { Condition = "{progress:0}==2200", EventList = arr({ { Condition = "x", EventId = nameOf("C02_208_01") } }) } }) },
    SetVisible = function(s, v) s.vis = v end, SetActorHiddenInGame = function(s, v) s.bHidden = v end,
    SetActorEnableCollision = function(s, v) s.col = v end } },
  BP_MapTransitionTrigger_C = { { IsValid = function() return true end, HasAnyInternalFlags = function() return false end,
    HasAnyFlags = function() return false end,
    mTransitionDataList = arr({ { pointId = 5000, FlagCondition = "{progress:0}==1230", isEventOnly = false,
                                  EventList = arr({ { Condition = "x", EventId = nameOf("C01_030_01") } }) } }) } } }
function FindAllOf(c) return storyActors[c] end
function G.CurrentMap() return mockMap end
mockMap = 3000""")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert ok is True and "1 triggers, 0 transitions, 1 npcs" in detail, (ok, detail)
assert lua("storyActors.BP_MapGimmick_EventTrigger_C[1].m_EventList[1].Condition") == "!{flag:1240}&!{flag:1441}", "the fight waits for the ready flag"
assert lua("storyActors.BP_MapGimmick_EventTrigger_C[1].VisibleCondition") == "!{flag:1240}", "but the trigger shows until the win"
assert lua("storyActors.BP_MapGimmick_EventTrigger_C[1].m_EventList[1].EventId:ToString()") == "SubEv_C02_SymbolEnemy_Encount"
assert lua("storyActors.BP_MapUnit_NPC_C[1].bHidden") is False and lua("storyActors.BP_MapUnit_NPC_C[1].col") is True
assert lua(pot) == 1240 and lua("talkRows.SubEv_C02_SymbolEnemy_Encount.encountGroupId") == 9004
# Round 97: on a story boss's map the shared win row gives the stand-in, so the boss's pop-up comes up
potItems = "talkRows.Gim_EV_Majipot_Delete_02.ObtainItemList"
assert lua(f"#{potItems}") == 1 and lua(f"{potItems}[1].ID") == POTION
L.execute("sd.Progress.eventFlag[1241] = true")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert ok is True and "(won true)" in detail
assert lua("storyActors.BP_MapGimmick_EventTrigger_C[1].gimmickCond") == 1 and lua("storyActors.BP_MapUnit_NPC_C[1].bHidden") is True
# Round 118: the battle groups are walked at a map's first pass and then every `every` passes
walks = lua("groupWalks")
L.execute("mockMap = 3040")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert lua("groupWalks") == walks + 1, "a new map's first pass writes the group"
for _ in range(lua("G.STORY_BOSS_GROUP_WRITE.every") - 1):
    ok, again = L.execute("return G.SyncStoryBossTrigger(say)")
    assert again == detail, ("the summary keeps the group rows", again, detail)
assert lua("groupWalks") == walks + 1, "not again on the same map"
L.execute("G.SyncStoryBossTrigger(say)")
assert lua("groupWalks") == walks + 2, "then again, in case the game loaded the table again"
assert ok is True and lua("storyActors.BP_MapTransitionTrigger_C[1].mTransitionDataList[1].FlagCondition") == "!{flag:1241}&!{flag:1441}"
assert lua("storyActors.BP_MapTransitionTrigger_C[1].mTransitionDataList[1].isEventOnly") is True
assert lua(pot) == 1241 and lua("talkRows.SubEv_C02_SymbolEnemy_Encount.encountGroupId") == 9012
# Round 74: Tellus's door in the Nameless Ruins has a second entry that goes nowhere (map -1), so
# once Tellus is won its first entry is a plain door again, to the upper floor (point 5000)
L.execute("""storyActors.BP_MapTransitionTrigger_C[1].mTransitionDataList = arr({
  { pointId = 5000, mapId = 3180, FlagCondition = "", isEventOnly = false,
    EventList = arr({ { Condition = "{progress:0}==5070", EventId = nameOf("C05_510_01") } }) },
  { pointId = -1, mapId = -1, FlagCondition = "", isEventOnly = false, EventList = arr({}) } })
mockMap = 3180""")
tellus = "storyActors.BP_MapTransitionTrigger_C[1].mTransitionDataList[1]"
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert lua(tellus + ".FlagCondition") == "!{flag:1245}&!{flag:1441}" and lua(tellus + ".isEventOnly") is True
L.execute("sd.Progress.eventFlag[1246] = true")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert ok is True and "(won true)" in detail and "1 transitions" in detail, detail
assert lua(tellus + ".FlagCondition") == "" and lua(tellus + ".isEventOnly") is False, "a door again"
assert lua(tellus + ".EventList[1].Condition") == "!{flag:1245}", "the fight row no longer runs"
# Round 97: off a story boss's map the shared row is the game's Majipot row again, with no stand-in
L.execute("mockMap = 1000")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert ok is None and lua(f"#{potItems}") == 0 and lua(pot) == 915, (detail, lua(f"#{potItems}"))
L.execute("mockMap = 2050")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert ok is True and lua("storyActors.BP_MapUnit_NPC_C[2].m_VisiblFlagCondition") == "!{flag:1242}"
assert lua("storyActors.BP_MapUnit_NPC_C[2].m_EventSettings.EventList[1].Condition") == "!{flag:1242}&!{flag:1441}"
assert lua("storyActors.BP_MapUnit_NPC_C[2].m_EventSettings.EventList[1].EventList[1].EventId:ToString()") == "SubEv_C02_SymbolEnemy_Encount"
assert lua(pot) == 1242 and lua("talkRows.SubEv_C02_SymbolEnemy_Encount.encountGroupId") == 9014
# Round 71: kind "list" rewrites the one entry that names the boss's row, here Gelidus's automatic
# door, and nothing else on the door, so it works as a door once the boss is won
L.execute("""storyActors.BP_MapTransitionTrigger_C[2] = { IsValid = function() return true end,
  HasAnyInternalFlags = function() return false end, HasAnyFlags = function() return false end,
  m_EventList2 = arr({ { Condition = "{progress:0}==1", EventId = nameOf("Other") },
                       { Condition = "{progress:0}==6160", EventId = nameOf("C06_627_01") } }) }
mockMap = 3250""")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
gelidus = "storyActors.BP_MapTransitionTrigger_C[2].m_EventList2"
assert ok is True and "1 triggers" in detail, detail
assert lua(gelidus + "[2].Condition") == "!{flag:1249}&!{flag:1441}" and lua(gelidus + "[2].EventId:ToString()") == "SubEv_C02_SymbolEnemy_Encount"
assert lua(gelidus + "[1].Condition") == "{progress:0}==1", "other entries stay"
assert lua(pot) == 1249 and lua("talkRows.SubEv_C02_SymbolEnemy_Encount.encountGroupId") == 9044
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert "1 triggers" in detail, "found again by the fight row's name"
# Round 134: kind "data", Wave Lopros's door. The entry that runs her row from its eventList2 gets
# the fight's condition; the next entry, a plain door, is left alone and takes over once she is won.
L.execute("""storyActors.BP_MapTransitionTrigger_C[3] = { IsValid = function() return true end,
  HasAnyInternalFlags = function() return false end, HasAnyFlags = function() return false end,
  K2_GetActorLocation = function() return { X = 3150, Y = 100, Z = 900 } end,
  mTransitionDataList = arr({
    { FlagCondition = "{progress:0}==3030", isEventOnly = true, mapId = -1,
      eventList2 = arr({ { Condition = "{progress:0}==3030", EventId = nameOf("C03_307_01") } }) },
    { FlagCondition = "", isEventOnly = false, mapId = 3080, pointId = 7, eventList2 = arr({}) } }) }
mockMap = 3080""")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
# Stage B.2b: the boss's sprite stands at the door the sync found. Round 157: the sync keeps the
# spot for the fast tick, which spawns the sprite, and says which map's rows it wrote.
assert lua("G.BOSS_SPRITE.spots[9018].X") == 3150 and lua("G.BOSS_SPRITE.spots[9018].Z") == 900
assert lua("G.BOSS_SPRITE.synced") == 3080
lopros = "storyActors.BP_MapTransitionTrigger_C[3].mTransitionDataList"
assert ok is True and "1 transitions" in detail, detail
assert lua(lopros + "[1].FlagCondition") == "!{flag:1953}&!{flag:1441}" and lua(lopros + "[1].isEventOnly") is True
assert lua(lopros + "[1].eventList2[1].EventId:ToString()") == "SubEv_C02_SymbolEnemy_Encount"
assert lua(lopros + "[1].eventList2[1].Condition") == "", "the story test on the event goes too"
assert lua(lopros + "[2].FlagCondition") == "" and lua(lopros + "[2].isEventOnly") is False, "the door entry stays"
assert lua(pot) == 1953 and lua("talkRows.SubEv_C02_SymbolEnemy_Encount.encountGroupId") == 9018
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert "1 transitions" in detail, "found again by the fight row's name"
# Round 134: once Dante was won, his teleporter did nothing. The fight's entry becomes the door's own
LOPROS_DOOR_POINT = 7
L.execute("sd.Progress.eventFlag[1954] = true")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert "won true" in detail and "1 transitions" in detail, detail
assert lua(lopros + "[1].FlagCondition") == "" and lua(lopros + "[1].isEventOnly") is False
assert lua(lopros + "[1].mapId") == 3080 and lua(lopros + "[1].pointId") == LOPROS_DOOR_POINT
assert lua(lopros + "[1].eventList2[1].Condition") == "!{flag:1953}", "the fight never plays again"
door = "storyActors.BP_MapTransitionTrigger_C[3]"
assert lua(door + ".m_IsEventOnly") is False and lua(door + ".m_PointID") == LOPROS_DOOR_POINT
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert "1 transitions" in detail, "still found, by the fight row's name"
L.execute("sd.Progress.eventFlag[1954] = false")
# Byblos's bookshelf shows only at story 5108: `show` shows it until the win
L.execute("""storyActors.BP_MapGimmick_InteractEventTrigger_C = { { IsValid = function() return true end,
  HasAnyInternalFlags = function() return false end, HasAnyFlags = function() return false end,
  VisibleCondition = "{progress:0}==5108", m_GimmickCondition = 1, bHidden = true,
  SetGimmickCondition = function(s, c) s.m_GimmickCondition = c end,
  SetActorHiddenInGame = function(s, v) s.bHidden = v end, SetActorEnableCollision = function(s, v) s.col = v end,
  m_EventList = arr({ { Condition = "{progress:0}==5108", EventId = nameOf("C05_Library_Bookshelf_Boss") } }) } }
mockMap = 3190""")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
shelf = "storyActors.BP_MapGimmick_InteractEventTrigger_C[1]"
assert ok is True and "1 triggers" in detail and detail.endswith("; 1 zones turned on"), detail
assert lua(shelf + ".VisibleCondition") == "!{flag:1956}" and lua(shelf + ".bHidden") is False and lua(shelf + ".col") is True
assert lua(shelf + ".m_EventList[1].Condition") == "!{flag:1956}&!{flag:1441}"
L.execute("sd.Progress.eventFlag[1957] = true")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert "(won true)" in detail and lua(shelf + ".bHidden") is True and lua(shelf + ".col") is False, "hidden once won"
L.execute("sd.Progress.eventFlag[1957] = false")
# Round 75: `size` is the zone's new scale. The zone is the actor's root, so the level's own scale
# (the Forest Path's line across the path, 14.1 x 0.44 x 3) is replaced; 4 x 4 x 4 made it shorter.
L.execute("""
local function zone(event, extra, state)
  local a = { IsValid = function() return true end, HasAnyInternalFlags = function() return false end,
    HasAnyFlags = function() return false end, SetActorScale3D = function(s, v) s.size = v end,
    m_GimmickCondition = state, SetGimmickCondition = function(s, c) s.m_GimmickCondition = c end,
    m_EventList = arr({ { Condition = "x", EventId = nameOf(event), MoveInfo = { MoveTargetPoint = extra } } }) }
  return a
end
storyActors.BP_MapGimmick_EventTrigger_C[1].m_GimmickCondition = 0
storyActors.BP_MapGimmick_EventTrigger_C[2] = zone("C07_713_01", nil, 1)
storyActors.BP_MapGimmick_EventTrigger_C[3] = zone("C05_540_Retry", { IsValid = function() return true end }, 0)
mockMap = 3271""")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
forest = "storyActors.BP_MapGimmick_EventTrigger_C[2]"
assert lua(forest + ".size.X") == 20 and lua(forest + ".size.Y") == 6, "the line, wider and deeper"
assert lua(forest + ".m_EventList[1].Condition") == "!{flag:1951}&!{flag:1441}"
assert "walk" not in detail, detail
# Round 76: the game turned the zone off at the map's load (1), from the rows as they were then,
# and the first pass did nothing. The zone is turned on, and only when it is off.
assert lua(forest + ".m_GimmickCondition") == 0 and detail.endswith("; 1 zones turned on"), detail
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert "turned on" not in detail, detail
# Tellus in the Tower of Mysidia: the entry walks the player to a point east of the zone, and from
# the zone's sides a stairway is in the way. The walk's target is cleared.
L.execute("mockMap = 3200")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
mysidia = "storyActors.BP_MapGimmick_EventTrigger_C[3].m_EventList[1]"
assert ok is True and detail.endswith("; walk off"), detail
assert lua(mysidia + ".MoveInfo.MoveTargetPoint") is None and lua(mysidia + ".Condition") == "!{flag:1246}&!{flag:1441}"
# Round 122: Mobliz Shipyard has a Magic Pot of its own, whose after-win row is the shared win row,
# so beating the pot sent Adrastea's check. Adrastea wins through Siren's Tower pot's row, and the
# shipyard pot's row stays the pot's. The ground floor's zone 47 is moved in front of the lift.
L.execute("""
talkRows.Gim_EV_Majipot_Delete_01 = { EventType = 0, OnFlagList = arr({ 914 }), ObtainItemList = arr({}, { ID = 0, Num = 0 }) }
local function shipyardZone(uid, event, x, y, z)
  return { IsValid = function() return true end, HasAnyInternalFlags = function() return false end,
    HasAnyFlags = function() return false end, m_UniqueId = uid, m_GimmickCondition = 0,
    loc = { X = x, Y = y, Z = z }, K2_GetActorLocation = function(s) return s.loc end,
    K2_SetActorLocation = function(s, v) s.loc = { X = v.X, Y = v.Y, Z = v.Z } end,
    SetActorScale3D = function(s, v) s.size = v end,
    m_MoveTargetPoint = { IsValid = function() return true end },
    m_EventList = arr({ { Condition = "x", EventId = nameOf(event), MoveInfo = { MoveTargetPoint = { IsValid = function() return true end } } } }) }
end
storyActors.BP_MapGimmick_EventTrigger_C[4] = shipyardZone(47, "C02_Moburizu_006_01", -940, 12019, 0)
storyActors.BP_MapGimmick_EventTrigger_C[5] = shipyardZone(48, "C02_Moburizu_001_01", 415, 13085, 1632)
mockMap = 3060""")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
lift, upper = "storyActors.BP_MapGimmick_EventTrigger_C[4]", "storyActors.BP_MapGimmick_EventTrigger_C[5]"
shipyard_win = "talkRows.Gim_EV_Majipot_Delete_01"
assert ok is True and "1 win (1 with the stand-in)" in detail, detail
assert lua(pot) == 915 and lua(f"#{potItems}") == 0, "the shipyard pot's own row: its flag, no stand-in"
assert lua(shipyard_win + ".OnFlagList[1]") == 1952 and lua(f"{shipyard_win}.ObtainItemList[1].ID") == POTION
assert lua(lift + ".m_EventList[1].Condition") == "!{flag:1952}&!{flag:1441}"
assert lua(lift + ".m_EventList[1].EventId:ToString()") == "SubEv_C02_SymbolEnemy_Encount"
# Round 154 (the user): the top floor's zone started the fight away from the sprite; it is the game's again
assert lua(upper + ".m_EventList[1].Condition") == "x" and lua(upper + ".m_EventList[1].EventId:get():ToString()") == "C02_Moburizu_001_01"
assert (lua(lift + ".loc.X"), lua(lift + ".loc.Y"), lua(lift + ".loc.Z")) == (-400, 13780, 40)
assert lua(lift + ".size.X") == 8 and lua(upper + ".loc.Y") == 13085 and lua(upper + ".size") is None
assert "zone 47 moved from -940, 12019, 0 to -400, 13780, 40" in detail, detail
assert lua(lift + ".m_EventList[1].MoveInfo.MoveTargetPoint") is None, "round 134: no walk back to the story's spot"
# Round 137: the walk still ran; the zone has a walk target of its own
assert lua(lift + ".m_MoveTargetPoint") is None and "walk off" in detail.split(" | ")[0], detail
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert detail.split(" | ")[0].endswith("; zone 47 in place"), detail
# Round 134 (Stage B.2a): Guardian on the same map, at zone 50, with a fight row and a win row of
# his own, so his win sets his flag and Adrastea's sets hers. His fight row is a borrowed Arcane
# Library shelf's, whose own shelf flag is emptied.
L.execute("""
talkRows.C05_Library_EncountA = { EventType = 0, encountGroupId = 9033, OnFlagList = arr({ 535 }) }
talkRows.Gim_EV_Majipot_Delete_03 = { EventType = 0, OnFlagList = arr({ 916 }), ObtainItemList = arr({}, { ID = 0, Num = 0 }) }
storyActors.BP_MapGimmick_EventTrigger_C[6] = { IsValid = function() return true end, HasAnyInternalFlags = function() return false end,
  HasAnyFlags = function() return false end, m_UniqueId = 50, m_GimmickCondition = 0,
  m_EventList = arr({ { Condition = "{progress:0}==2095", EventId = nameOf("C02_Moburizu_008_01") } }) }""")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
adrastea, guardian = detail.split(" | ")
guardian_zone, guardian_win = "storyActors.BP_MapGimmick_EventTrigger_C[6].m_EventList[1]", "talkRows.Gim_EV_Majipot_Delete_03"
assert adrastea.startswith("map 3060 group 9016") and guardian.startswith("map 3060 group 9904"), detail
assert "1 fight, 1 win (1 with the stand-in)" in guardian and "1 triggers" in guardian, guardian
assert lua(guardian_zone + ".Condition") == "!{flag:1958}&!{flag:1441}"
assert lua(guardian_zone + ".EventId:ToString()") == "C05_Library_EncountA", "his own fight row"
assert lua("talkRows.C05_Library_EncountA.encountGroupId") == 9904 and lua("#talkRows.C05_Library_EncountA.OnFlagList") == 1
assert lua("talkRows.C05_Library_EncountA.OnFlagList[1]") == 1441, "its shelf's flag gives way to the fought flag"
assert lua(guardian_win + ".OnFlagList[1]") == 1958 and lua(shipyard_win + ".OnFlagList[1]") == 1952, "each win its own flag"
assert lua(lift + ".m_EventList[1].EventId:ToString()") == "SubEv_C02_SymbolEnemy_Encount", "Adrastea's zones keep the shared row"
L.execute("mockMap = 1000")
L.execute("G.SyncStoryBossTrigger(say)")
assert lua(shipyard_win + ".OnFlagList[1]") == 914 and lua(f"#{shipyard_win}.ObtainItemList") == 0, "Siren's Tower pot's row again"
assert lua(guardian_win + ".OnFlagList[1]") == 916, "the Wind Shrine pot's row again"
# Round 137: Lasswell's duel is out again, so Gelidus is alone on his map and Lasswell's pawn is
# the story's. Behemoth takes Lasswell's fight and win rows, on the Crystal Tower's walkway beside
# Dante's warp. The walkway has one entry; once won, that entry is a plain walkway again.
L.execute("""
talkRows.C05_Library_EncountB = { EventType = 0, encountGroupId = 9097, OnFlagList = arr({ 536 }),
  GuestUnitSettings = { Type = 0, UnitId = 0 } }
talkRows.Gim_EV_Majipot_Delete_05 = { EventType = 0, OnFlagList = arr({ 918 }), ObtainItemList = arr({}, { ID = 0, Num = 0 }),
  GuestUnitSettings = { Type = 0, UnitId = 0 } }
mockMap = 3250""")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert " | " not in detail and detail.startswith("map 3250 group 9044"), detail
# Round 139: the walkway's row is the actor's own m_EventList2 (uid 11 in the dump), with no
# mTransitionDataList entry: round 137 matched the data list and never found it.
BEHEMOTH_POINT = 30003
L.execute("""storyActors.BP_MapTransitionTrigger_C[4] = { IsValid = function() return true end,
  HasAnyInternalFlags = function() return false end, HasAnyFlags = function() return false end,
  K2_GetActorLocation = function() return { X = 8100, Y = -297650, Z = 3500 } end,
  m_IsEventOnly = false, m_MapId = -1, m_PointID = 30003, m_UniqueId = 11, mTransitionDataList = arr({}),
  m_EventList2 = arr({ { Condition = "{progress:0}==8020", EventId = nameOf("C08_807_01") } }) }
mockMap = 3280""")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
behemoth_part = next(p for p in detail.split(" | ") if p.startswith("map 3280 group 9051"))
assert "1 triggers" in behemoth_part, behemoth_part
walkway = "storyActors.BP_MapTransitionTrigger_C[4]"
assert lua(walkway + ".m_EventList2[1].Condition") == "!{flag:1960}&!{flag:1441}"
assert lua(walkway + ".m_EventList2[1].EventId:ToString()") == "C05_Library_EncountB", "Lasswell's old fight row"
assert lua(walkway + ".m_PointID") == BEHEMOTH_POINT, "the walkway still goes on"
assert lua("talkRows.C05_Library_EncountB.encountGroupId") == 9051
assert lua("talkRows.Gim_EV_Majipot_Delete_05.OnFlagList[1]") == 1960
# Round 141 (the user): the support hits come from the story's guest, Alluvion, whom the fight row
# puts in the party (Set 1) and the win row takes out (Reset 2), as C08_807_01 and C08_811_01 do
ALLUVION_GUEST, GUEST_SET, GUEST_RESET, GUEST_NONE = 1014, 1, 2, 0
assert lua("talkRows.C05_Library_EncountB.GuestUnitSettings.Type") == GUEST_SET
assert lua("talkRows.C05_Library_EncountB.GuestUnitSettings.UnitId") == ALLUVION_GUEST
assert lua("talkRows.Gim_EV_Majipot_Delete_05.GuestUnitSettings.Type") == GUEST_RESET
L.execute("sd.Progress.eventFlag[1961] = true")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
behemoth_part = next(p for p in detail.split(" | ") if p.startswith("map 3280 group 9051"))
assert "won true" in behemoth_part and "1 triggers" in behemoth_part, behemoth_part
assert lua(walkway + ".m_EventList2[1].Condition") == "!{flag:1960}&!{flag:1441}", "flag 1960 on: the fight never plays again"
assert lua(walkway + ".m_PointID") == BEHEMOTH_POINT and lua(walkway + ".m_IsEventOnly") is False, "a walkway again"
L.execute("sd.Progress.eventFlag[1961] = false; storyActors.BP_MapTransitionTrigger_C[4] = nil")
# Round 156 (the user): Evan (9028) is dropped; Lazarov (9029) stands alone on the castle balcony
# (map 5100) with battle sprite 415 at (1384, 0, 102) and starts via CPP_BFL_TalkEvent:PlayEvent
# when the player walks within 250 units.
LAZAROV, LAZAROV_FLAG = 9029, 1963
assert lua("#G.STORY_BOSSES_ON[3160]") == 1 and lua("G.STORY_BOSSES_ON[3160][1].group") == 9027
assert lua("#G.STORY_BOSSES_ON[5100]") == 1 and lua("G.STORY_BOSSES_ON[5100][1].group") == LAZAROV
assert lua("G.STORY_BOSSES_ON[5100][1].kind") == "spot" and lua("G.STORY_BOSSES_ON[5100][1].sprite.battle") == 415
L.execute("""
local function liveObj(t) t.IsValid = function() return true end
  t.HasAnyInternalFlags = function() return false end; t.HasAnyFlags = function() return false end; return t end
talkRows.SubEv_C02_SymbolEnemy_Encount.OnFlagList = arr({})
talkRows.SubEv_C02_SymbolEnemy_Encount.GuestUnitSettings = { Type = 0, UnitId = 0 }
playEvents, mockPlaying, mockPos = {}, false, { X = -1600, Y = 0, Z = 0 }
libs["/Script/mucha.Default__CPP_BFL_TalkEvent"] = liveObj({
  IsPlayingEvent = function() return mockPlaying end,
  PlayEvent = function(_, id, kind) playEvents[#playEvents + 1] = { id = id:ToString(), kind = kind } end })
local world = liveObj({})
local pawn = liveObj({ K2_GetActorLocation = function() return mockPos end, GetWorld = function() return world end })
storyActors.PlayerController = { liveObj({ K2_GetPawn = function() return pawn end }) }
prevOnFieldSpot, prevSpriteTickSpot = G.OnField, G.BossSpriteTick
mockOnField, spriteTicks = true, 0
G.OnField = function() return mockOnField end
G.BossSpriteTick = function() spriteTicks = spriteTicks + 1 end
G.BOSS_SPRITE.fieldTicks, G.BOSS_SPRITE.synced = 0, nil
mockMap = 5100""")
FIELD_UP_TICKS = lua("G.BOSS_SPRITE.readyTicks")
def fast(times=1):
    line = None
    for _ in range(times):
        line = L.execute("return G.BossSpritesFast(say)")
    return line
# Round 157: the spot runs on the fast tick (0.1 s), and not before the sync has written this
# map's rows: the shared fight row names the map's boss.
L.execute("mockPos = { X = 1384, Y = 0, Z = 102 }")
fast(FIELD_UP_TICKS)
assert lua("#playEvents") == 0 and lua("spriteTicks") == 0, "on the spot, but the rows are not this map's yet"
L.execute("mockPos = { X = -1600, Y = 0, Z = 0 }")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert ok is True and detail.startswith(f"map 5100 group {LAZAROV}"), detail
assert lua("talkRows.SubEv_C02_SymbolEnemy_Encount.encountGroupId") == LAZAROV
assert lua("talkRows.SubEv_C02_SymbolEnemy_Encount.OnFlagList[1]") == 1441
assert lua(f"{pot}") == LAZAROV_FLAG and lua(f"#{potItems}") == 1 and lua(f"{potItems}[1].ID") == POTION
assert lua("G.BOSS_SPRITE.synced") == 5100
fast()
assert lua("#playEvents") == 0 and lua("G.BOSS_SPRITE.spotArmed[9029]") is True, "far from sprite: armed only"
assert lua("spriteTicks") == 1, "his sprite is kept on the same tick"
# Walking within 250 units triggers PlayEvent once
L.execute("mockPos = { X = 1250, Y = 0, Z = 102 }")
line = fast()
assert line == f"story boss {LAZAROV}: spot started SubEv_C02_SymbolEnemy_Encount", line
assert lua("#playEvents") == 1 and lua("playEvents[1].id") == "SubEv_C02_SymbolEnemy_Encount" and lua("playEvents[1].kind") == 0
fast()
assert lua("#playEvents") == 1, "does not re-fire while still standing in range"
# Blocking conditions: already playing event or fought flag 1441 on after stepping back out
L.execute("mockPos = { X = 900, Y = 0, Z = 102 }")
fast()
assert lua("G.BOSS_SPRITE.spotArmed[9029]") is True, "stepping outside 350 units re-arms"
L.execute("mockPos = { X = 1384, Y = 0, Z = 102 }; mockPlaying = true")
fast()
assert lua("#playEvents") == 1, "waits while another talk event is playing"
L.execute("mockPlaying = false; sd.Progress.eventFlag[1442] = true")
fast()
assert lua("#playEvents") == 1, "waits while fought flag 1441 is on"
L.execute("sd.Progress.eventFlag[1442] = false")
fast()
assert lua("#playEvents") == 2, "fires again once event finishes and fought flag clears"
# Off the field (the fight's scene and battle), nothing fires; back on it, the field must be up
# FIELD_UP_TICKS fast ticks again
L.execute("mockPos = { X = 900, Y = 0, Z = 102 }")
fast()
L.execute("mockOnField = false; mockPos = { X = 1384, Y = 0, Z = 102 }")
fast()
L.execute("mockOnField = true")
fast(FIELD_UP_TICKS - 1)
assert lua("#playEvents") == 2 and lua("G.BOSS_SPRITE.ready") is False, "the field is not up long enough yet"
fast()
assert lua("#playEvents") == 3, "back on the field a while: fires"
# Won (flag 1963 on): never fires even when armed and in range
L.execute("mockPos = { X = 900, Y = 0, Z = 102 }")
fast()
L.execute("sd.Progress.eventFlag[1964] = true; mockPos = { X = 1384, Y = 0, Z = 102 }")
fast()
assert lua("#playEvents") == 3 and lua("G.BOSS_SPRITE.spotArmed[9029]") is None
L.execute("""sd.Progress.eventFlag[1964] = false; storyActors.PlayerController = nil
libs["/Script/mucha.Default__CPP_BFL_TalkEvent"] = nil
G.OnField, G.BossSpriteTick = prevOnFieldSpot, prevSpriteTickSpot
G.BOSS_SPRITE.ready, G.BOSS_SPRITE.fieldTicks, G.BOSS_SPRITE.synced = false, 0, nil
G.BOSS_SPRITE.spotArmed = {}""")
# Round 154 (the user): Leviathan's fight was black, as Lake Dorr's level streams none of its stage
# (15). Round 158: a save loaded in Lake Dorr was black again, as the game reads the row as the
# map loads. The stage loads on demand whenever a seed's save is loaded or about to be, whatever
# the map, and is the game's again otherwise. The sync only reports it.
LAKE_DORR_STAGE, OTHER_STAGE = 15, 29
L.execute("""
stageRows = { { ID = 15, isLoadLevelInstance = false }, { ID = 29, isLoadLevelInstance = false } }
fakePaths[G.BOSS_STAGE.TABLE] = { IsValid = function() return true end, GetFullName = function() return "stages" end,
  ForEachRow = function(_, fn) for i, r in ipairs(stageRows) do fn(i, r) end end }
mockMap = 2080""")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert "stage 15 NOT on demand" in detail, detail
assert lua("stageRows[1].isLoadLevelInstance") is False, "the sync writes no stage"
assert lua("G.SyncBossStages(true)") == 1, "one row on"
assert lua("stageRows[1].isLoadLevelInstance") is True and lua("stageRows[2].isLoadLevelInstance") is False
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert "stage 15 loads on demand" in detail, detail
L.execute("mockMap = 1000")
assert lua("G.SyncBossStages(true)") == 0, "kept on away from Lake Dorr"
assert lua("stageRows[1].isLoadLevelInstance") is True
assert lua("G.SyncBossStages(false)") == 1, "no seed's save: the game's own"
assert lua("stageRows[1].isLoadLevelInstance") is False
assert lua("G.BossStages({})") == 0, "nothing to put back"
# Round 158 (the user): Archwitch Fina (9037) on the Battlefield in Fina's Psyche (10042), a spot
# fight at the user's mark with battle sprite 416. Her win turns flag 1964 on.
ARCHWITCH, ARCHWITCH_FLAG = 9037, 1964
assert lua("G.STORY_BOSSES_ON[10042][1].kind") == "spot" and lua("G.STORY_BOSSES_ON[10042][1].sprite.battle") == 416
assert lua("G.STORY_BOSSES_ON[10042][1].at.X") == 16981 and lua("G.STORY_BOSSES_ON[10042][1].radius") == 250
L.execute("mockMap = 10042")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert ok is True and detail.startswith(f"map 10042 group {ARCHWITCH}"), detail
assert lua("talkRows.SubEv_C02_SymbolEnemy_Encount.encountGroupId") == ARCHWITCH
assert lua(pot) == ARCHWITCH_FLAG
# Round 219 (the user): Umbra (9049) in the Wandering Lands (3272), where the ground is the Battlefield's,
# so at Archwitch Fina's spot. He stands there only in a seed that holds him (G.SetUmbra).
UMBRA, UMBRA_FLAG, UMBRA_SPRITE, WANDERING_LANDS = 9049, 1966, 2067, 3272
L.execute(f"mockMap = {WANDERING_LANDS}")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert ok is None and lua(pot) == 915, "a seed from before v1.1.6 has no Umbra"
L.execute("G.SetUmbra(true)")
assert lua(f"G.STORY_BOSSES_ON[{WANDERING_LANDS}][1].sprite.battle") == UMBRA_SPRITE
assert all(lua(f"G.STORY_BOSSES_ON[{WANDERING_LANDS}][1].at.{axis}") == lua(f"G.STORY_BOSSES_ON[10042][1].at.{axis}") for axis in "XYZ")
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert ok is True and detail.startswith(f"map {WANDERING_LANDS} group {UMBRA} flag {UMBRA_FLAG}"), detail
assert lua("talkRows.SubEv_C02_SymbolEnemy_Encount.encountGroupId") == UMBRA and lua(pot) == UMBRA_FLAG
L.execute("G.SetUmbra(false)")
assert lua(f"G.STORY_BOSSES_ON[{WANDERING_LANDS}]") is None, "another seed's session takes him away"
L.execute("G.SetUmbra(true)")
L.execute("mockMap = 1000")   # the world map: no story boss (3060 has Adrastea since round 121)
ok, detail = L.execute("return G.SyncStoryBossTrigger(say)")
assert ok is None and lua(pot) == 915, "off a story boss map, magic pot win row restores flag 915"
assert lua("talkRows.Gim_EV_Majipot_Delete_05.GuestUnitSettings.Type") == GUEST_NONE, "the pot's row resets no guest"
# Round 217: the game turns on flag 1250 + N as achievement N unlocks, from its own code, so no flag
# of ours is in that block. The Arena's first two ranks (13 and 14) had marked Lazarov and Archwitch Fina.
ACHIEVEMENT_FLAGS = range(1250, 1290)
ARENA_RANK_1, ARENA_RANK_2, ENDING = 1263, 1264, 1258
ALLUVION_OLD, ALLUVION_FLAG, GUARDIAN_FLAG = 1254, 1954, 1958
boss_flags = [f for f in L.eval("(function() local t = {} for _, b in ipairs(G.BOSSES) do t[#t + 1] = b.flag or 0 end return t end)()").values()]
assert not set(boss_flags) & set(ACHIEVEMENT_FLAGS), sorted(set(boss_flags) & set(ACHIEVEMENT_FLAGS))
assert lua("G.BOSS_FLAG_MOVE.done") not in boss_flags
story_flags = dict(L.eval("(function() local t = {} for _, list in pairs(G.STORY_BOSSES_ON) do for _, b in ipairs(list) do t[b.group] = b.flag end end return t end)()"))
assert story_flags.items() <= {int(r[0]): int(r[1] or 0) for r in _bosses}.items(), "a boss has one win flag"
flag_on = lambda i: lua(f"sd.Progress.eventFlag[{i + 1}]") is True
set_flag = lambda i, on: L.execute(f"sd.Progress.eventFlag[{i + 1}] = {'true' if on else 'false'}")
for flag in (ALLUVION_OLD, ARENA_RANK_1, ARENA_RANK_2, ENDING):
    set_flag(flag, True)
moved = lua("G.MoveBossFlags()")
assert moved == "boss flags: moved 1254; on but not trusted 1258 1263 1264", moved
assert flag_on(ALLUVION_FLAG), "a real win stays won"
assert not any(flag_on(f) for f in (LAZAROV_FLAG, ARCHWITCH_FLAG, GUARDIAN_FLAG)), "a false win does not"
# Once a save: an achievement unlocked later moves nothing
set_flag(1255, True)
assert lua("G.MoveBossFlags()") is None and not flag_on(1955)
for flag in (ALLUVION_OLD, ARENA_RANK_1, ARENA_RANK_2, ENDING, 1255, ALLUVION_FLAG, lua("G.BOSS_FLAG_MOVE.done")):
    set_flag(flag, False)
print("boss flags: ok")
# Round 134, part fifteen: a fight row turns the fought flag on; it is cleared only when on
L.execute("sd.Progress.eventFlag[1442] = true")
assert L.execute("return G.ClearStoryBossFought()") is True and lua("sd.Progress.eventFlag[1442]") is False
assert L.execute("return G.ClearStoryBossFought()") is False, "already off"
L.execute("G.CurrentMap = function() return mapMgr:GetSameMapId() end; function FindAllOf() return nil end")
# Round 49: the watch probe takes a class's native functions, not its getters, delegates or Blueprint events
L.execute("""
local function fn(name, flags) return { GetFName = function() return { ToString = function() return name end } end,
  GetFunctionFlags = function() return flags end } end
libs["/Script/mucha.CPP_MapManager"] = { IsValid = function() return true end, ForEachFunction = function(_, f)
  for _, x in ipairs({ fn("Encount", 0x400), fn("GetMapId", 0x400), fn("OnDone__DelegateSignature", 0x400),
                       fn("BP_Event", 0x800), fn("Execute_EncountStart", 0x401) }) do f(x) end end }""")
paths, flags_read = L.execute('return G.FunctionPaths("CPP_MapManager")')
assert list(paths.values()) == ["/Script/mucha.CPP_MapManager:Encount", "/Script/mucha.CPP_MapManager:Execute_EncountStart"], list(paths.values())
assert flags_read is True and lua('G.FunctionPaths("CPP_Nothing")') is None
# Round 50: our settings as Options rows with tags of their own, copied from a slider and a switch,
# and their values read back from the option save
L.execute("""
local function tagged(t) return { TagName = FName(t) } end
optRows = { a = { Type = 1, EntryTag = tagged("Delegate.UI.System.Option.Root.GameSetting.EncountSensor"), DefaultRadioButtonIndex = 0 },
            b = { Type = 2, EntryTag = tagged("Delegate.UI.System.Option.Root.GameSetting.GamePad.Sensitivity"),
                  SliderInfo = { MinValue = 1, MaxValue = 10, DefaultValue = 5 } },
            c = { Type = 1, EntryTag = tagged("Delegate.UI.System.Option.Root.GameSetting.Difficulty"), DefaultRadioButtonIndex = 1 } }
optDT = { GetFullName = function() return "opt" end, IsValid = function() return true end,
  HasAnyInternalFlags = function() return false end, HasAnyFlags = function() return false end,
  ForEachRow = function(_, fn) for k, r in pairs(optRows) do fn(nameOf(k), r) end end,
  AddRow = function(_, name, template)
    local copy = {} for k, v in pairs(template) do copy[k] = v end
    copy.EntryTag = { TagName = template.EntryTag.TagName }
    copy.ShowCommandData = { ShowType = 2 }   -- GamePlayOnly, as the game's Difficulty row
    if template.SliderInfo then copy.SliderInfo = { MinValue = 0, MaxValue = 0, DefaultValue = 0 } end
    optRows[name] = copy end,
  FindRow = function(_, name) return optRows[name] end }
libs["/Game/Datatable/UI/Option/Root/GameSetting/DT_OP_GameSetting.DT_OP_GameSetting"] = optDT
FText = FText or function(text) return { ToString = function() return text end } end""")
L.execute("""
savedOptions = { rows = { ["Delegate.UI.System.Option.Root.GameSetting.FFRAP.FFRAP_Gil"] = { Value = 7 } } }
function savedOptions:ForEach(fn) for tag, v in pairs(self.rows) do
  fn({ get = function() return { TagName = FName(tag) } end }, { get = function() return v end }) end end
function savedOptions:Add(k, v) self.rows[k.TagName:ToString()] = v end
seedSave = { IsValid = function() return true end, HasAnyInternalFlags = function() return false end,
  HasAnyFlags = function() return false end, m_EntrySaveDataList = savedOptions }
prevFFOseed = FindFirstOf
function FindFirstOf(c) if c == "CPP_MuchaOptionSaveData" then return seedSave end return prevFFOseed(c) end""")
ok, detail, added = L.execute("return G.AddOptionRows(say, { exp = 4, encounters = false, encounterrate = 9, strength = 2 })")
# Ideas 49 and 56: with Custom scaling off, the page has the two strengths and not the sliders.
# Round 126: all the rows (18 since round 216's level cap) are in the table, the sliders hidden by their ShowType (TitleOnly), so a
# flip of Custom adds or removes no row under the open list. Every row's save entry is seeded
# (the Gil one was there).
ALL_ROWS = 18
SHOW_ALL, SHOW_TITLE = 0, 1
show_type = lambda row: lua(f"optRows.{row}.ShowCommandData.ShowType")
assert added == ALL_ROWS, added
assert ok is True and "3 rows before" in detail and "not added" not in detail and "failed" not in detail, detail
assert f"{ALL_ROWS - 1} option save entries added" in detail, detail
tag = lambda r: 'savedOptions.rows["Delegate.UI.System.Option.Root.GameSetting.FFRAP.' + r + '"]'
assert lua(tag("FFRAP_Exp") + ".Value") == 4 and lua(tag("FFRAP_Exp") + ".Type") == 1, "seeded from the settings"
assert lua(tag("FFRAP_Gil") + ".Value") == 7, "a value the player set is kept"
assert lua(tag("FFRAP_Encounters") + ".Value") == 1 and lua(tag("FFRAP_Encounters") + ".Type") == 2, "off is index 1"
assert lua(tag("FFRAP_EncounterHalves") + ".Value") == 6 and lua(tag("FFRAP_Scaling") + ".Value") == 0, "held to the slider"
assert lua(tag("FFRAP_ScalingStrength") + ".Value") == 2 and lua(tag("FFRAP_ScalingStrength") + ".Type") == 2, "a choice is its index"
assert lua(tag("FFRAP_CustomScaling") + ".Value") == 1 and lua(tag("FFRAP_BossScaling") + ".Value") == 0, "Custom off, bosses on"
assert lua(tag("FFRAP_EnemyLevel") + ".Value") == 103 and lua(tag("FFRAP_EnemyLevel") + ".Type") == 1, "a slider not on the page is seeded too"
assert show_type("FFRAP_EnemyLevel") == SHOW_TITLE and show_type("FFRAP_BossPower") == SHOW_TITLE, "the sliders hidden"
assert show_type("FFRAP_BossStrength") == SHOW_ALL and show_type("FFRAP_CustomScaling") == SHOW_ALL
assert lua("G.optionRowsCustom") is False
# Round 216: the level cap shows with the strengths and with Custom, from 25 to 99 (no cap)
assert show_type("FFRAP_LevelCap") == SHOW_ALL and lua(tag("FFRAP_LevelCap") + ".Value") == 99
assert [lua(f"optRows.FFRAP_LevelCap.SliderInfo.{k}Value") for k in ("Min", "Max", "Default")] == [25, 99, 99]
# The Custom sliders follow the strengths through their save entries, held to each slider's range
wrote = L.execute("return G.SetOptionValues({ elevel = 88, ehp = 115, bpower = 500 })")
assert wrote == 2 and lua(tag("FFRAP_EnemyLevel") + ".Value") == 88 and lua(tag("FFRAP_BossPower") + ".Value") == 200, wrote
assert lua(tag("FFRAP_Exp") + ".Value") == 4, "only the sliders asked for"
L.execute("FindFirstOf = prevFFOseed; G.ForgetObjects()")
assert lua("optRows.FFRAP_Exp.EntryTag.TagName:ToString()") == "Delegate.UI.System.Option.Root.GameSetting.FFRAP.FFRAP_Exp"
assert lua("optRows.FFRAP_Exp.Type") == 2 and lua("optRows.FFRAP_Exp.SliderInfo.MaxValue") == 10
assert lua("optRows.FFRAP_Exp.ShowCommandData.ShowType") == SHOW_ALL, \
    "round 88: the rows are in the table only while the Archipelago page is open"
assert lua("optRows.FFRAP_EncounterHalves.SliderInfo.MaxValue") == 6 and lua("optRows.FFRAP_Scaling.Type") == 1
assert lua("optRows.FFRAP_Exp.DisplayText:ToString()") == "AP: EXP rate"
assert lua("optRows.b.EntryTag.TagName:ToString()").endswith("GamePad.Sensitivity"), "the game's own row is left alone"
assert lua("optRows.FFRAP_ScalingStrength.DefaultRadioButtonIndex") == 1 and lua("optRows.c.EntryTag.TagName:ToString()").endswith(".Difficulty"), \
    "a copy of the Difficulty row, with the game's own left alone"
ok, detail, added = L.execute("return G.AddOptionRows(say)")
assert f"{3 + ALL_ROWS} rows before" in detail and added == 0, "a second run adds nothing"
L.execute("""
local function entry(tag, value) return { get = function() return { TagName = FName(tag) } end }, { get = function() return { Value = value } end } end
optSave = { IsValid = function() return true end, HasAnyInternalFlags = function() return false end, HasAnyFlags = function() return false end,
  m_EntrySaveDataList = { ForEach = function(_, fn)
    fn(entry("Delegate.UI.System.Option.Root.GameSetting.FFRAP.FFRAP_Exp", 3))
    fn(entry("Delegate.UI.System.Option.Root.GameSetting.FFRAP.FFRAP_Encounters", 1))
    fn(entry("Delegate.UI.System.Option.Root.GameSetting.FFRAP.FFRAP_EncounterHalves", 5))
    fn(entry("Delegate.UI.System.Option.Root.GameSetting.FFRAP.FFRAP_EncounterRate", 4))
    fn(entry("Delegate.UI.System.Option.Root.GameSetting.FFRAP.FFRAP_Scaling", 0))
    fn(entry("Delegate.UI.System.Option.Root.GameSetting.FFRAP.FFRAP_ScalingStrength", 2))
    fn(entry("Delegate.UI.System.Option.Root.GameSetting.EncountSensor", 1)) end } }
local prevFFO = FindFirstOf
function FindFirstOf(c) if c == "CPP_MuchaOptionSaveData" then return optSave end return prevFFO(c) end""")
values = L.execute("return G.ReadOptionValues()")
# Round 60: the encounter slider counts in halves, and the old row's saved value is not read
assert dict(values) == {"exp": 3, "encounters": False, "encounterrate": 2.5, "scaling": True, "strength": 2}, dict(values)
# Round 57: the rows are put back when the game's table has lost them, and left alone when there
added = L.execute("return (G.EnsureOptionRows({}))")
assert added == 0, "the rows are there"
DROP_OURS = "for k in pairs(optRows) do if tostring(k):find('^FFRAP_') then optRows[k] = nil end end"
L.execute(DROP_OURS)
added = L.execute("return (G.EnsureOptionRows({}))")
assert added == ALL_ROWS and lua("optRows.FFRAP_Exp.DisplayText:ToString()") == "AP: EXP rate", added
# With Custom scaling on: the five sliders in place of the two strengths
L.execute(DROP_OURS)
added = L.execute("return (G.EnsureOptionRows({ custom = true }))")
assert added == ALL_ROWS and show_type("FFRAP_ScalingStrength") == SHOW_TITLE and show_type("FFRAP_BossStrength") == SHOW_TITLE, added
assert all(show_type(r) == SHOW_ALL for r in ("FFRAP_EnemyLevel", "FFRAP_EnemyHp", "FFRAP_EnemyAttack", "FFRAP_BossLevel",
                                              "FFRAP_BossHp", "FFRAP_BossPower", "FFRAP_LevelCap"))
assert lua("optRows.FFRAP_EnemyAttack.DisplayText:ToString()") == "AP: Enemy power (%)", "round 128: HP and power for both"
assert lua("optRows.FFRAP_BossHp.DisplayText:ToString()") == "AP: Boss HP (%)"
assert lua("G.optionRowsCustom") is True
# Round 126: a flip with the page open writes the eight mode rows' ShowTypes and nothing else
assert lua("G.ShowOptionRows({})") == 8 and lua("G.optionRowsCustom") is False
assert show_type("FFRAP_ScalingStrength") == SHOW_ALL and show_type("FFRAP_EnemyLevel") == SHOW_TITLE
assert show_type("FFRAP_Exp") == SHOW_ALL and show_type("FFRAP_CustomScaling") == SHOW_ALL, "the other rows left as they are"
assert lua("optRows.FFRAP_EnemyLevel.SliderInfo.MaxValue") == 120 and lua("optRows.FFRAP_BossPower.SliderInfo.MinValue") == 30
assert lua("optRows.FFRAP_BossLevel.DisplayText:ToString()") == "AP: Boss level (%)"
assert all(len(lua(f"optRows.{r}.ItemDescription:ToString()")) <= 140 for r in
           ("FFRAP_CustomScaling", "FFRAP_EnemyLevel", "FFRAP_EnemyAttack", "FFRAP_BossPower", "FFRAP_LevelCap")), "round 103: help past 140 is cut"
L.execute(DROP_OURS)
L.execute("G.EnsureOptionRows({})")
# Round 58: the shipyard's two stopped elevators are turned on, the others left alone
L.execute("""
function elevator(uid, condition)
  return { IsValid = function() return true end, HasAnyInternalFlags = function() return false end,
    HasAnyFlags = function() return false end, m_UniqueId = uid, m_GimmickCondition = condition,
    SetGimmickCondition = function(self, c) self.m_GimmickCondition = c end }
end
lifts = { elevator(72, 0), elevator(73, 1), elevator(74, 0), elevator(75, 1) }
prevFAO = FindAllOf
function FindAllOf(c) if c == "BP_MapGimmick_Floor_Elevator_Interact_002_C" then return lifts end return nil end""")
assert lua("G.WakeShipyardElevators()") == 2
assert [lua(f"lifts[{i}].m_GimmickCondition") for i in range(1, 5)] == [0, 0, 0, 0]
assert lua("G.WakeShipyardElevators()") == 0, "nothing twice"
L.execute("FindAllOf = prevFAO")
# Round 58: the tower's last climb is sealed by the trigger's collision, found by its position
L.execute("""
function trigger(x, y)
  return { IsValid = function() return true end, HasAnyInternalFlags = function() return false end,
    HasAnyFlags = function() return false end, collision = true,
    K2_GetActorLocation = function() return { X = x, Y = y, Z = 0 } end,
    GetActorEnableCollision = function(self) return self.collision end,
    SetActorEnableCollision = function(self, on) self.collision = on end }
end
farTrigger, lastTrigger = trigger(0, 0), trigger(15900, -55290)
prevFAO, prevMap = FindAllOf, G.CurrentMap
function FindAllOf(c) if c == "BP_MapGimmick_InteractEventTrigger_C" then return { farTrigger, lastTrigger } end return nil end
function G.CurrentMap() return 3280 end""")
assert lua("G.SealTowerTop(true)") == 1 and lua("lastTrigger.collision") is False and lua("farTrigger.collision") is True
assert lua("G.SealTowerTop(true)") == 0, "nothing twice"
assert lua("G.SealTowerTop(false)") == 1 and lua("lastTrigger.collision") is True
L.execute("function FindAllOf(c) if c == 'BP_MapGimmick_InteractEventTrigger_C' then return { farTrigger } end return nil end")
missing = list(L.execute("return { G.SealTowerTop(true) }").values())
assert len(missing) == 1 and "not found" in missing[0] and "away" in missing[0], missing
L.execute("FindAllOf, G.CurrentMap = prevFAO, prevMap")
# Round 51: the menu dump lists the option save's entries, ours among them
lines = list(L.execute("return G.OptionDump()").values())
assert lines[0] == "CPP_MuchaOptionSaveData: 0 found", lines

# Round 109 (a tester's log): with autosave off the game never saved, so the prologue skip never
# ran. The new start writes the game's start map and its NewGame row before the new game begins.
VANILLA_START_MAP, NEW_GAME_STORY = 10040, 1000
L.execute("""
local function obj(t) t.IsValid = function() return true end
  t.HasAnyInternalFlags = function() return false end; t.HasAnyFlags = function() return false end; return t end
newObj = obj
gameSettings = obj({ GameStartSettings = { TransitionMapId = 10040 } })
libs["/Script/mucha.Default__CPP_GameSettings"] = gameSettings
-- an int -> int TMap, as the row's Progress
function tmap(t)
  local m = { v = t }
  function m:ForEach(fn)
    for k in pairs(self.v) do
      local key = k
      fn({ get = function() return key end },
         { get = function() return self.v[key] end, set = function(_, x) self.v[key] = x end })
    end
  end
  function m:Add(k, x) self.v[k] = x end
  return m
end
function initUnit(id, level, join, weapon, armor, acc, skills)
  return { UnitId = id, Level = level, JoinStatus = join, EquipWeaponId = weapon, EquipArmorId = armor,
           EquipAccessoryIdList = arr(acc), SkillList = arr(skills) }
end
-- the dump's NewGame row, cut down: Archwitch Fina joined at 55, the others not joined
newGameRow = { Progress = tmap({ [0] = 1000 }), Party = { partyList = arr({ 1006 }), guestUnitId = -1 }, Money = 1000,
  OnFlagList = arr({ 1160, 1161, 1162, 1163, 1182 }),
  unitDataList = arr({ initUnit(1001, 1, 1, 10100, 11000, { 12000 }, { 401010 }),
                       initUnit(1002, 1, 1, 10200, 11000, { 12000 }, { 402010 }),
                       initUnit(1006, 55, 0, 10699, 11301, { 12029 }, { 408010, 220070, 220030 }),
                       initUnit(1007, 27, 1, 10700, 11010, { 12022 }, { 406010 }) }) }
setupRow = { Progress = tmap({}), Party = { partyList = arr({ 1001, 1002, 1003, 1004 }) }, OnFlagList = arr({ 13 }),
  unitDataList = arr({ initUnit(1001, 3, 0, 10100, 11000, { 12000 }, { 401010 }) }) }
initTable = obj({ ParentTables = arr({}),
  GetFullName = function() return "DataTable /Game/Datatable/SaveData/DT_InitGameSaveData.DT_InitGameSaveData" end,
  ForEachRow = function(_, fn) fn(FName("Setup"), setupRow); fn(FName("NewGame"), newGameRow) end })
libs["/Game/Datatable/SaveData/DT_InitGameSaveData.DT_InitGameSaveData"] = initTable
-- Round 110: ATC11 ("Thoughtful Resolve") waits for Lasswell; a Pinger row is not an Active Time Chat
chatRows = { ATC11 = { RequiredUnitList = arr({ 1002 }) }, ATC12 = { RequiredUnitList = arr({}) },
             Pinger01 = { RequiredUnitList = arr({ 1004 }) } }
chatTable = obj({ ParentTables = arr({}),
  GetFullName = function() return "DataTable /Game/Datatable/Chat/Event/CDT_ChatEventData.CDT_ChatEventData" end,
  ForEachRow = function(_, fn) for k, r in pairs(chatRows) do fn(FName(k), r) end end })
libs["/Game/Datatable/Chat/Event/CDT_ChatEventData.CDT_ChatEventData"] = chatTable
steps = {}
step = function(what) steps[#steps + 1] = what end
function ints(a) local out = {} for i = 1, #a do out[i] = a[i] end return out end
function unit(id) for i = 1, #newGameRow.unitDataList do local u = newGameRow.unitDataList[i] if u.UnitId == id then return u end end end
""")
ints = lambda expr: list(L.eval(f"ints({expr})").values())
ok, report = L.execute("return G.NewStartPrepare({ arrival = G.OPEN_STARTS.air, party = { 1001, 1002 }, step = step })")
print("\n".join(report.values()))
assert ok is True, list(report.values())
assert lua("gameSettings.GameStartSettings.TransitionMapId") == WORLD_MAP
assert lua("newGameRow.Progress.v[0]") == DOCK_STORY
assert ints("newGameRow.Party.partyList") == [1001, 1002]
assert lua("newGameRow.Money") == VANILLA_GIL, "no seed gil keeps the row's"
assert (lua("unit(1001).JoinStatus"), lua("unit(1001).Level")) == (0, 1)
assert (lua("unit(1007).JoinStatus"), lua("unit(1007).Level")) == (1, 1), "a non-starter stays out, at level 1"
assert (lua("unit(1006).JoinStatus"), lua("unit(1006).Level"), lua("unit(1006).EquipWeaponId"), lua("unit(1006).EquipArmorId")) == (1, 1, 10600, LEATHER_ROBE)
assert ints("unit(1006).EquipAccessoryIdList") == [] and ints("unit(1006).SkillList") == [408010]
assert ints("unit(1001).EquipAccessoryIdList") == [12000], "a starter keeps the row's gear"
flags = ints("newGameRow.OnFlagList")
assert flags[:5] == [1160, 1161, 1162, 1163, 1182] and len(flags) == len(set(flags)), flags
assert {14, 21, 102, 1229, 31, 553} <= set(flags), "the skip's flags, the open world's, the air start's 31 and 553"
assert ints("setupRow.Party.partyList") == [1001, 1002, 1003, 1004], "only the NewGame row"
FIRST_NOT_IN_PARTY = 1003
assert ints("chatRows.ATC11.RequiredUnitList") == [FIRST_NOT_IN_PARTY] and ints("chatRows.ATC12.RequiredUnitList") == [FIRST_NOT_IN_PARTY]
assert ints("chatRows.Pinger01.RequiredUnitList") == [1004], "only Active Time Chats"
assert f"ok   chats wait for unit {FIRST_NOT_IN_PARTY}: 2 rows" in list(report.values()), list(report.values())
steps = list(L.eval("steps").values())
assert steps[0] == f"GameStartSettings.TransitionMapId {VANILLA_START_MAP} -> {WORLD_MAP}", steps
assert "NewGame row: story 8000" in steps and "NewGame row: unit 1006" in steps, steps
assert not any("airship's first place" in r for r in report.values()), "only a seed that starts with the airship"
# Round 118 (the user): a seed with the airship had none at the start until a map change. The
# game's first placement (DT_MapAirShip's initSpawnPointId) points at the start's landing point.
VANILLA_SPAWN_POINT, SIAN_LANDING = 9000, 9001
L.execute("""airshipRow = { initSpawnPointId = 9000 }
libs["/Game/Datatable/Asset/Map/DT_MapAirShip.DT_MapAirShip"] = newObj({ ParentTables = arr({}),
  GetFullName = function() return "DataTable /Game/Datatable/Asset/Map/DT_MapAirShip.DT_MapAirShip" end,
  ForEachRow = function(_, fn) fn(FName("NewRow"), airshipRow) end })""")
ok, report = L.execute("return G.NewStartPrepare({ arrival = G.FOOT_STARTS.pharm, step = step, airship = true })")
assert ok is True and f"ok   airship's first place: landing point {VANILLA_SPAWN_POINT} -> {SIAN_LANDING}" in list(report.values()), list(report.values())
assert lua("airshipRow.initSpawnPointId") == SIAN_LANDING
put = lua("G.NewStartRestore(step)")
assert put.endswith(f"; airship's first place {VANILLA_SPAWN_POINT}"), put
assert lua("airshipRow.initSpawnPointId") == VANILLA_SPAWN_POINT
# a second set-up (the player backed out and chose the entry again) starts from the game's own row.
# Round 165: the seed's starting gil goes in the row, and comes back out with the rest.
SEED_GIL = 5000
ok, report = L.execute(f"return G.NewStartPrepare({{ arrival = G.FOOT_STARTS.lanzelt, party = {{ 1004 }}, step = step, gil = {SEED_GIL} }})")
assert ok is True and ints("newGameRow.Party.partyList") == [1004] and 31 not in ints("newGameRow.OnFlagList")
assert lua("newGameRow.Money") == SEED_GIL and any(f"gil {SEED_GIL}," in r for r in report.values()), list(report.values())
put = lua("G.NewStartRestore(step)")
assert put.startswith(f"start map {VANILLA_START_MAP}; NewGame row in ") and "failed" not in put, put
assert lua("gameSettings.GameStartSettings.TransitionMapId") == VANILLA_START_MAP
assert lua("newGameRow.Progress.v[0]") == NEW_GAME_STORY and ints("newGameRow.Party.partyList") == [1006]
assert lua("newGameRow.Money") == VANILLA_GIL
assert (lua("unit(1006).JoinStatus"), lua("unit(1006).Level"), lua("unit(1006).EquipWeaponId")) == (0, 55, 10699)
assert ints("unit(1006).EquipAccessoryIdList") == [12029] and ints("unit(1006).SkillList") == [408010, 220070, 220030]
assert ints("newGameRow.OnFlagList") == [1160, 1161, 1162, 1163, 1182]
assert ints("chatRows.ATC11.RequiredUnitList") == [1002] and ints("chatRows.ATC12.RequiredUnitList") == []
assert put.endswith("; 2 chat rows"), put
assert lua("G.NewStartRestore(step)") is None, "nothing twice"
# no start setting to write: nothing is changed
L.execute('libs["/Script/mucha.Default__CPP_GameSettings"] = nil')
ok, report = L.execute("return G.NewStartPrepare({ arrival = G.OPEN_STARTS.air, step = step })")
assert ok is False and list(report.values())[0].startswith("FAIL start map"), list(report.values())
assert lua("newGameRow.Progress.v[0]") == NEW_GAME_STORY and lua("G.NewStartRestore(step)") is None
L.execute('libs["/Script/mucha.Default__CPP_GameSettings"] = gameSettings')

# The rest goes into the new game's save in place. The bag is set outright: each starter's gear
# up to what the party wears, Archwitch Fina's prologue gear out.
# Round 109: Rain started with his armor and accessory in the bag, not on. The starters wear
# what the NewGame row gives them; a starter already in it is left alone.
L.execute("""bag = {}
unitAt(1001).EquipWeaponId, unitAt(1001).EquipArmorId, unitAt(1001).EquipAccessoryIdList = 10100, -1, arr({})
unitAt(1002).EquipWeaponId, unitAt(1002).EquipArmorId, unitAt(1002).EquipAccessoryIdList = 10200, 11000, arr({ 12000 })
libs["/Script/mucha.Default__CPP_BFL_SaveDataInventory"] = newObj({
  SetInventoryItem = function(_, id, n) bag[id] = n end, FindInventory = function(_, id) return bag[id] or 0 end })
mapMgr.IsValid = function() return true end""")
ok, report = L.execute("return G.NewStartFinish({ arrival = G.OPEN_STARTS.air, party = { 1001, 1002 } })")
lines = list(report.values())
assert "ok   story counter -> 8000" in lines, lines
assert lines[-2] == "ok   gear: Rain EquipArmorId -1->11000, accessories []->[12000]; Lasswell as the row", lines[-2]
assert lua("unitAt(1001).EquipArmorId") == 11000 and lua("unitAt(1001).EquipAccessoryIdList[1]") == 12000
assert lines[-1] == ("ok   inventory (held before->after): 10100 0->1, 10200 0->1, 10699 0, 11000 0->2, "
                     "11301 0, 12000 0->2, 12029 0"), lines[-1]
L.execute("bag = { [10100] = 1, [10200] = 1, [11000] = 2, [12000] = 2, [10699] = 1 }")
ok, report = L.execute("return G.NewStartFinish({ arrival = G.OPEN_STARTS.air, party = { 1001, 1002 } })")
assert list(report.values())[-1] == ("ok   inventory (held before->after): 10100 1, 10200 1, 10699 1->0, 11000 2, "
                                     "11301 0, 12000 2, 12029 0"), "the game's own gear is not doubled"
assert list(report.values())[-2] == "ok   gear: Rain as the row; Lasswell as the row", "nothing twice"
assert "ok   Siren: summon abilities on both Finas" in list(report.values())
# Round 143 (the user): with the bosses on, no Siren at the start
ok, report = L.execute("return G.NewStartFinish({ arrival = G.OPEN_STARTS.air, party = { 1001, 1002 }, siren = false })")
assert ok is True and not any("Siren" in line for line in report.values()), list(report.values())
print("new start: ok")
print("skip: ok")

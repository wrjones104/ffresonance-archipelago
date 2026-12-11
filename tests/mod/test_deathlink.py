"""DeathLink: deathlink.lua against fake battle hooks, and game.lua's battle adapter against fake
battle units with their HP in fake memory.

deathlink.lua: a wipe in a battle sends one death line (none for one member down, none from a battle
a received DeathLink ended), and a DeathLink received in a battle takes every member's HP to 0. One
received outside a battle, one from another seed, an old one from before loading, and one received
while DeathLink is off are not applied.

game.lua: the party is the units whose AI is CPP_BtlUnitAIFriendlies. Their HP is found in memory by
a scan, every copy is written, and a write counts only if GetHitPoint then agrees."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths  # noqa: E402

import tempfile  # noqa: E402
import time  # noqa: E402

from lupa import lua54  # noqa: E402

SCRIPTS = str(paths.SCRIPTS).replace("\\", "/")


# ---------------------------------------------------------------------------------- deathlink.lua

def fresh():
    folder = tempfile.mkdtemp(prefix="ffrap_dl_") + "/"
    L = lua54.LuaRuntime(unpack_returned_tuples=True)
    L.execute(f'package.path = "{SCRIPTS}/?.lua;" .. package.path')
    D = L.eval('(require("deathlink"))')
    w = {"battle": False, "party": [[100, 200], [80, 300], [60, 150]], "out": [], "msgs": [], "folder": folder,
         "seq": 0, "session": "S:0:1"}

    def party():
        if not w["battle"]:
            return None
        return L.table_from([L.table_from({"name": f"M{i + 1}", "hp": hp, "max": mx})
                             for i, (hp, mx) in enumerate(w["party"])])

    def set_hp(i, hp):
        w["party"][i - 1][0] = hp
        return True

    D.setup(L.table_from({"folder": folder, "session": lambda: w["session"],
                          "write_out": lambda *f: w["out"].append(list(f)), "message": lambda t: w["msgs"].append(t),
                          "log": lambda t: None, "in_battle": lambda: w["battle"], "party": party,
                          "set_hp": set_hp}))
    D.config("deathlink", "1")
    return D, w


def received(w, session="S:0:1", age=0):
    w["seq"] += 1
    with open(w["folder"] + "ap_death_in.txt", "w", encoding="utf-8", newline="\n") as f:
        f.write(f"{session}\t{int(time.time() * 1000) + w['seq']}\t{int(time.time()) - age}\tFriend\tFriend fell\n")


def ticks(D, n=2):
    for _ in range(n):
        D.tick()


def hps(w):
    return [hp for hp, _ in w["party"]]


# received outside a battle: ignored, and not applied when a battle starts later
D, w = fresh()
received(w)
ticks(D)
assert any("no effect outside a battle" in m for m in w["msgs"]), w["msgs"]
w["battle"] = True
ticks(D)
assert hps(w) == [100, 80, 60], hps(w)

# received in a battle: every member to 0, and the loss is not sent back
D, w = fresh()
w["battle"] = True
ticks(D)
received(w)
ticks(D, 4)
assert hps(w) == [0, 0, 0] and w["out"] == [], (hps(w), w["out"])
assert any("the battle is lost" in m for m in w["msgs"]), w["msgs"]

# a wipe sends once; one member down sends nothing
D, w = fresh()
w["battle"] = True
ticks(D)
w["party"][0][0] = 0
ticks(D)
assert w["out"] == [], w["out"]
for m in w["party"]:
    m[0] = 0
ticks(D, 4)
assert len(w["out"]) == 1 and w["out"][0][0] == "death" and w["out"][0][3] == "The party was wiped out", w["out"]

# the next battle sends again, with the next sequence number
w["battle"] = False
ticks(D)
w["party"] = [[10, 10], [10, 10]]
w["battle"] = True
ticks(D)
for m in w["party"]:
    m[0] = 0
ticks(D)
assert len(w["out"]) == 2 and w["out"][1][1] == 2, w["out"]

# a party already down when the battle is first seen is not a new wipe
D, w = fresh()
w["party"] = [[0, 10], [0, 10]]
w["battle"] = True
ticks(D, 3)
assert w["out"] == [], w["out"]

# another seed's DeathLink, and an old one from before loading, are not applied
D, w = fresh()
w["battle"] = True
ticks(D)
received(w, session="OTHER:0:1")
ticks(D)
assert hps(w) == [100, 80, 60], hps(w)
D, w = fresh()
w["battle"] = True
ticks(D)
received(w, age=600)
ticks(D)
assert hps(w) == [100, 80, 60], hps(w)

# off: nothing sent, and a DeathLink received meanwhile is not applied once it is on again
D, w = fresh()
D.config("deathlink", "0")
w["battle"] = True
ticks(D)
received(w)
ticks(D)
for m in w["party"]:
    m[0] = 0
ticks(D)
D.config("deathlink", "1")
w["party"] = [[100, 200]]
ticks(D)
assert w["out"] == [] and hps(w) == [100], (w["out"], hps(w))

# the console test loses the current battle; unknown cfg keys are not DeathLink's
D, w = fresh()
w["battle"] = True
ticks(D)
D.receive("a test")
assert hps(w) == [0, 0, 0], hps(w)
assert not D.config("dleffect", "x")
assert "DeathLink on" in D.status()
print("deathlink.lua: ok")


# ---------------------------------------------------------------------------------- game.lua

REAL, SECOND, THIRD = 0x10C, 0x434, 0x5AC
L = lua54.LuaRuntime(unpack_returned_tuples=True)
L.execute(f'package.path = "{SCRIPTS}/?.lua;" .. package.path')
L.execute(r'''
PropertyTypes = { IntProperty = "Int" }
local props = {}
function RegisterCustomProperty(d)
  props[d.BelongsToClass] = props[d.BelongsToClass] or {}
  props[d.BelongsToClass][d.Name] = d.OffsetInternal
end
local function fname(s) return { ToString = function() return s end } end
local function obj(path, className, mem, extra)
  local classPath = "/Script/mucha." .. className
  local cls = { GetFName = function() return fname(className) end,
                GetFullName = function() return "Class " .. classPath end }
  return setmetatable({ mem = mem }, {
    __index = function(t, k)
      local off = props[classPath] and props[classPath][k]
      if off then return t.mem[off] end
      if extra[k] ~= nil then return extra[k] end
      if k == "GetClass" then return function() return cls end end
      if k == "IsValid" then return function() return true end end
      if k == "HasAnyFlags" or k == "HasAnyInternalFlags" then return function() return false end end
      if k == "GetFullName" then return function() return className .. " " .. path end end
      if k == "GetFName" then return function() return fname("x") end end
      if k == "GetAddress" then return function() return path end end
    end,
    __newindex = function(t, k, v) t.mem[props[classPath][k]] = v end })
end
local friend = obj("/ai", "CPP_BtlUnitAIFriendlies", {}, {})
local goblin = obj("/gob", "BP_BtlUnitAI_005Goblin_C", {}, {})
params, units, bars = {}, {}, {}
local byPath = {}
local rows = { { "Lid", 222, 222, friend }, { "Fina", 100, 199, friend }, { "Rain", 95, 326, friend },
               { "Goblin", 228, 228, goblin } }
for i, r in ipairs(rows) do
  local mem = {}
  for off = 0x28, 0x800, 4 do mem[off] = 3 end
  mem[0x10C], mem[0x434], mem[0x5AC] = r[2], r[2], 999   -- 0x5AC does not hold the HP at scan time
  params[i] = obj("/p" .. i, "CPP_BtlUnitParameter", mem, { UnitName = r[1],
    GetHitPoint = function(s) return s.mem[0x10C] end, GetMaxHitPoint = function() return r[3] end,
    IsDead = function(s) return s.mem[0x10C] <= 0 end })
  units[i] = obj("/u" .. i, "CPP_BtlUnit", {}, { m_pAI = r[4], m_pUnitParameter = params[i] })
  byPath["/u" .. i] = units[i]
  local bar = { IsValid = function() return true end, SetCurrentPoint = function(_, v) bars[i] = v end }
  vms = vms or {}
  vms[i] = obj("/vm" .. i, "CPP_VM_BtlUnitParam", {}, { BtlUnitParam = params[i], HitPointVM = bar })
end
function StaticFindObject(p) return byPath[p] end
function FindAllOf(c)
  if c == "CPP_BtlUnit" then return units end
  if c == "CPP_VM_BtlUnitParam" then return vms end
  return {}
end
G = require("game")
onField = false
G.OnField = function() return onField end
''')
G = L.globals().G
mapFile = tempfile.mkdtemp(prefix="ffrap_dlmap_") + "/deathlink_map.txt"
L.execute(f'G.BattleMapPath = "{mapFile}"')

party = G.BattleParty()
names = [party[i].name for i in range(1, len(party) + 1)]
assert sorted(names) == ["Fina", "Lid", "Rain"], "the Goblin is not in the party: " + str(names)
assert G.InBattle()
for i in range(1, len(party) + 1):
    assert G.SetBattleHp(party[i], 0), names[i - 1]
params = L.eval("params")
for i in range(1, 4):
    mem = params[i].mem
    assert (mem[REAL], mem[SECOND], mem[THIRD]) == (0, 0, 0), (i, mem[REAL], mem[SECOND], mem[THIRD])
assert params[4].mem[REAL] == 228, "the Goblin is untouched"
assert all(L.eval("bars")[i] == 0 for i in range(1, 4)), "the HP bars follow"
assert all(p.dead for p in G.BattleParty().values()), "the party is down"
assert G.BattleMapText("hpOffset") == "0x10C,0x434,0x5AC", G.BattleMapText("hpOffset")
assert open(mapFile, encoding="utf-8").read().strip() == "hpOffset\t0x10C,0x434,0x5AC"

# a saved list is read back, and a bad one is refused
assert G.SetBattleMap("hpOffset", "-") and G.BATTLE.hpOffset is None
assert G.LoadBattleMap(mapFile) == 1 and G.BattleMapText("hpOffset") == "0x10C,0x434,0x5AC"
assert not G.SetBattleMap("hpOffset", "0x3") and not G.SetBattleMap("other", "0x10C")

# on the field there is no battle party
L.execute("onField = true")
assert G.BattleParty() is None and not G.InBattle()
print("game.lua battle adapter: ok")

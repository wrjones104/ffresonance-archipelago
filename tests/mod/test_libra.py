"""Librasanity (IDEAS.md idea 30): libra.lua against a fake save.

The fakes follow the save (round 225): unitList holds one record per unit, with SaveId, IsAnalyzed and
analyzedElments, a TMap from element to whether the player knows it. A scan of a location's enemy is a
check, every member can be taught Libra, and an enemy written as scanned has its elements known too."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths  # noqa: E402

from lupa import lua54  # noqa: E402

SCRIPTS = str(paths.SCRIPTS).replace("\\", "/")
STEEL_BAT, GOBLIN, WOLF, LIQUID_THUNDER = 2, 5, 6, 440
RAIN, NICHOL, NOCTIS = 1001, 1005, 13128
LIBRA = 210220
ELEMENTS = 8

FAKES = r"""
local function box(v) return { get = function() return v end } end
local function Map()
    local at = {}
    return { at = at, Add = function(_, k, v) at[k] = v end,
             ForEach = function(_, fn) for k, v in pairs(at) do fn(box(k), box(v)) end end }
end
SAVE = { unitList = {} }
for _, id in ipairs({ STEEL_BAT, GOBLIN, WOLF, LIQUID_THUNDER, RAIN, NOCTIS }) do
    SAVE.unitList[#SAVE.unitList + 1] = { SaveId = id, IsAnalyzed = false, analyzedElments = Map() }
end
function record(id) for _, r in ipairs(SAVE.unitList) do if r.SaveId == id then return r end end end
function known(id) local n = 0 for _, v in pairs(record(id).analyzedElments.at) do if v then n = n + 1 end end return n end
SKILLS = { [RAIN] = {}, [NICHOL] = { [LIBRA] = true } }
G = {
    Int = function(v) return type(v) == "number" and v or nil end,
    SaveData = function() return SAVE end,
    SetUnitSkill = function(unit, skill, give)
        local list = SKILLS[unit]
        if not list or (list[skill] or false) == give then return false end
        list[skill] = give
        return true
    end,
    SkillLists = function(unit)
        return SKILLS[unit] and "activeSkillIdList [" .. (SKILLS[unit][LIBRA] and LIBRA .. " Libra" or "") .. "]"
    end,
}
logged = {}
M = require("libra")
M.setup({ G = G, log = function(t) logged[#logged + 1] = t end })
"""


def runtime():
    L = lua54.LuaRuntime(unpack_returned_tuples=True)
    L.execute(f'package.path = "{SCRIPTS}/?.lua;" .. package.path')
    for name in ("STEEL_BAT", "GOBLIN", "WOLF", "LIQUID_THUNDER", "RAIN", "NICHOL", "NOCTIS", "LIBRA"):
        L.globals()[name] = globals()[name]
    L.execute(FAKES)
    return L


def command(L, line):
    return L.eval("M.Command({" + ", ".join(f'"{w}"' for w in line.split()) + "})")


def reached(L):
    return list(L.eval("M.Reached()").values())


# ---- the checks: an enemy of a random battle, not a boss, and gone again with an older save
L = runtime()
assert reached(L) == []
L.execute("record(GOBLIN).IsAnalyzed = true record(LIQUID_THUNDER).IsAnalyzed = true")
assert reached(L) == [f"scan:{GOBLIN}"], "a boss's scan is no location"
L.execute("record(GOBLIN).IsAnalyzed = false")
assert reached(L) == []
print("checks ok")

# ---- the scans left, by place
L = runtime()
total = L.eval("(function() local n = 0 for _ in pairs(M.SCANS) do n = n + 1 end return n end)()")
assert command(L, "").startswith(f"libra: {total} enemies left")
assert any("Earth Shrine: " in line and "Steel Bat" in line for line in L.eval("logged").values())
L.execute("record(STEEL_BAT).IsAnalyzed = true logged = {}")
assert command(L, "").startswith(f"libra: {total - 1} enemies left")
assert not any("Steel Bat" in line for line in L.eval("logged").values())
print("left ok")

# ---- mark: the elements too, or the weaknesses read "?" (round 225); party members and Visions are left alone
L = runtime()
assert command(L, f"mark {GOBLIN}") == "libra: mark: 1 enemies changed"
assert L.eval("record(GOBLIN).IsAnalyzed") is True and L.eval("known(GOBLIN)") == ELEMENTS
assert L.eval("record(WOLF).IsAnalyzed") is False and L.eval("known(WOLF)") == 0
L.execute("record(WOLF).IsAnalyzed = true")
assert command(L, "mark all") == "libra: mark: 3 enemies changed", "the wolf's elements were not known yet"
assert L.eval("known(WOLF)") == ELEMENTS and L.eval("known(LIQUID_THUNDER)") == ELEMENTS
assert L.eval("record(RAIN).IsAnalyzed") is False and L.eval("record(NOCTIS).IsAnalyzed") is False
assert command(L, "mark all") == "libra: mark: 0 enemies changed"
assert command(L, "unmark all") == "libra: unmark: 4 enemies changed" and L.eval("known(GOBLIN)") == 0
assert command(L, "mark").startswith("Usage: ffrap_libra"), "never every enemy by accident"
print("mark ok")

# ---- Libra for everyone in the save
L = runtime()
assert list(L.eval("M.Teach()").values()) == [str(RAIN)], "Nichol has it, and the others are not in this save"
assert list(L.eval("M.Teach()").values()) == []
assert list(L.eval("M.TakeAway()").values()) == [str(RAIN), str(NICHOL)], "Nichol's own too"
assert list(L.eval("M.TakeAway()").values()) == [] and list(L.eval("M.Teach()").values()) == [str(RAIN), str(NICHOL)]
assert command(L, f"take {RAIN}") == f"libra: take: {RAIN}"
assert command(L, f"take {RAIN}") == "libra: take: no change"
print("teach ok")

L = runtime()
L.execute("SAVE = nil")
assert command(L, "") == "libra: no save loaded" and reached(L) == [] and command(L, "mark all") == "libra: mark: 0 enemies changed"
print("no save ok")

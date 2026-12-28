"""The Librasanity probe (round 225, IDEAS.md idea 30): libra.lua against a fake save and battle.

The fakes follow the save: unitList holds one record per unit, with SaveId, IsAnalyzed and defeatNum.
The watch logs a battle's start with its enemies' records, each record that changes and whether that
was in a battle, and the battle's end. mark writes IsAnalyzed, and give puts Libra on skill lists."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths  # noqa: E402

from lupa import lua54  # noqa: E402

SCRIPTS = str(paths.SCRIPTS).replace("\\", "/")
STEEL_BAT, GOBLIN, WOLF = 2, 5, 6
RAIN, NICHOL = 1001, 1005
LIBRA = 210220
CHANGES_A_LOAD_MAKES = 40

FAKES = r"""
SAVE = { unitList = {} }
for _, id in ipairs({ STEEL_BAT, GOBLIN, WOLF }) do
    SAVE.unitList[#SAVE.unitList + 1] = { SaveId = id, IsAnalyzed = false, defeatNum = 0 }
end
function record(id) for _, r in ipairs(SAVE.unitList) do if r.SaveId == id then return r end end end
function enemy(id, name) return { name = name, param = { GetUnitId = function() return id end } } end
BATTLE = nil
SKILLS = { [RAIN] = {}, [NICHOL] = { [LIBRA] = true } }
G = {
    Int = function(v) return type(v) == "number" and v or nil end,
    SaveData = function() return SAVE end,
    BattleSides = function() if BATTLE then return { "party" }, BATTLE end end,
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
    L.execute(f"STEEL_BAT, GOBLIN, WOLF = {STEEL_BAT}, {GOBLIN}, {WOLF} RAIN, NICHOL, LIBRA = {RAIN}, {NICHOL}, {LIBRA}")
    L.execute(FAKES)
    return L


def command(L, line):
    return L.eval("M.Command({" + ", ".join(f'"{w}"' for w in line.split()) + "})")


def new_lines(L):
    lines = list(L.eval("logged").values())
    L.execute("logged = {}")
    return lines


# ---- the watch: a scan at the cast, the win, and a quiet tick
L = runtime()
L.execute("M.Tick()")
assert new_lines(L) == [], "off until asked for"
assert command(L, "watch") == "libra: watch on"
L.execute("M.Tick()")
assert new_lines(L) == [], "the first look is what the others are compared with"
L.execute('BATTLE = { enemy(GOBLIN, "Goblin"), enemy(GOBLIN, "Goblin"), enemy(WOLF, "Wolf") } M.Tick()')
assert new_lines(L) == ["libra: battle: Goblin (5) scanned false, beaten 0; Wolf (6) scanned false, beaten 0"]
L.execute("record(GOBLIN).IsAnalyzed = true M.Tick()")
assert new_lines(L) == ["libra: Goblin (5) scanned true, beaten 0: was false, 0 (in a battle)"]
L.execute("M.Tick()")
assert new_lines(L) == []
L.execute("BATTLE = nil record(GOBLIN).defeatNum = 2 M.Tick()")
assert new_lines(L) == ["libra: battle over", "libra: Goblin (5) scanned true, beaten 2: was true, 0 (off a battle)"]
assert command(L, "watch off") == "libra: watch off"
L.execute("record(WOLF).IsAnalyzed = true M.Tick()")
assert new_lines(L) == []
print("watch ok")

# ---- a loaded save changes many records at once: the log gets the first few and a count
L = runtime()
L.execute(f"for i = 1, {CHANGES_A_LOAD_MAKES} do SAVE.unitList[#SAVE.unitList + 1] = "
          "{ SaveId = 100 + i, IsAnalyzed = false, defeatNum = 0 } end")
command(L, "watch")
L.execute("M.Tick() for _, r in ipairs(SAVE.unitList) do if r.SaveId > 100 then r.defeatNum = 1 end end M.Tick()")
lines = new_lines(L)
shown = L.eval("M.LINES")
assert len(lines) == shown + 1 and lines[-1] == f"libra: {CHANGES_A_LOAD_MAKES - shown} more changed"
print("many ok")

# ---- mark and unmark, and the counts
L = runtime()
assert command(L, f"mark {GOBLIN}") == "libra: mark: 1 records changed"
assert L.eval("record(GOBLIN).IsAnalyzed") is True and L.eval("record(WOLF).IsAnalyzed") is False
assert command(L, "mark all") == "libra: mark: 2 records changed", "the one marked already is left alone"
assert command(L, "") == "libra: 3 records, 3 scanned, 0 beaten"
assert command(L, "unmark all") == "libra: unmark: 3 records changed"
assert command(L, "mark").startswith("Usage: ffrap_libra"), "never every record by accident"
print("mark ok")

# ---- Libra on the skill lists
L = runtime()
assert command(L, "give") == f"libra: give: {RAIN}", "Nichol has it, and the others are not in the save"
command(L, "")
assert f"libra: {RAIN} has Libra: true" in new_lines(L)
assert command(L, f"take {RAIN}") == f"libra: take: {RAIN}"
assert command(L, f"take {RAIN}") == "libra: take: no change"
print("give ok")

L = runtime()
L.execute("SAVE = nil")
assert command(L, "") == "libra: no save loaded" and command(L, "mark all") == "libra: mark: 0 records changed"
print("no save ok")

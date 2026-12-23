"""The music shuffle (rounds 193 to 196, IDEAS.md idea 9): music.lua against fake data tables.

The fakes follow the game (round 194's log and the dump): a map row keeps its music in `bgmList`, an
array of _MAP_BGM_DATA { Condition, CueName }, and a battle group in `bgmCueName`. All are strings.

The seed gives the same remap on every run; each pool is a permutation of its own cues (map music
among map music, battle music among battle music); rows with no music and the conditions are left
alone; the shuffle is written only with the seed's save, written again after the game reloads a
table, and put back for any other save. With the shuffle off, a seed's save gets the story music of
round 219 (idea 77): Luka's song in the Cave of Waters and Leviathan's own."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths  # noqa: E402

from lupa import lua54  # noqa: E402

SCRIPTS = str(paths.SCRIPTS).replace("\\", "/")

FAKES = r"""
-- A UE4SS TArray: 1-based, with GetArrayNum.
function Array(items)
    local a = {}
    for i, v in ipairs(items) do a[i] = v end
    return setmetatable(a, { __index = { GetArrayNum = function(self) return #self end } })
end
local function Table(full, rows)
    tableCount = (tableCount or 0) + 1
    local dt = { rows = rows, addr = tableCount }
    function dt:GetAddress() return self.addr end
    function dt:GetFullName() return "DataTable " .. full end
    function dt:IsValid() return true end
    function dt:ForEachRow(fn) for _, r in ipairs(self.rows) do fn(r.name, r.row) end end
    return dt
end

function makeTables()
    local mapRows = {}
    local cues = { { "BGM_PP_TOWN_A" }, { "BGM_PP_FIELD_B", "BGM_PP_FIELD_C" }, { "BGM_PP_DNG_D" },
                   { "BGM_PP_TOWN_A" }, {}, { "None" }, { "BGM_PP_DNG_E" } }
    for i, list in ipairs(cues) do
        local items = {}
        for k, c in ipairs(list) do items[k] = { Condition = "Flag" .. (100 + k), CueName = c } end
        mapRows[#mapRows + 1] = { name = "Map" .. i, row = { ID = 2000 + i, bgmList = Array(items) } }
    end
    MAPS = { Table("/Game/Datatable/Map/MapData/DT_MapData_01Gra.DT_MapData_01Gra", mapRows) }
    local groupRows = {}
    for i = 1, 12 do
        groupRows[#groupRows + 1] = { name = "G" .. i, row = { ID = 9000 + i,
            bgmCueName = (i == 12) and "" or ("BGM_BTL_" .. (i % 4)) } }
    end
    GROUPS = Table("/Game/Datatable/Encount/DT_BattleGroup.DT_BattleGroup", groupRows)
end
makeTables()

function StaticFindObject(path)
    if GROUPS and path:find("DT_BattleGroup", 1, true) then return GROUPS end
    return nil
end

current = 2003
G = {
    BATTLE_GROUP_TABLE = "/Game/Datatable/Encount/DT_BattleGroup.DT_BattleGroup",
    MapDataTables = function() return MAPS end,
    TableFamily = function(root) return { root } end,
    Int = function(v) if type(v) == "number" then return v end return nil end,
    ObjText = function(v) return tostring(v) end,
    CurrentMap = function() return current end,
}
logged = {}
M = require("music")
M.CHECK_TICKS = 1   -- look at the tables' addresses on every call
M.setup({ G = G, log = function(t) logged[#logged + 1] = t end })

function cuesOf(t)
    local out = {}
    for _, r in ipairs(t.rows) do
        local list = {}
        for _, e in ipairs(r.row.bgmList) do list[#list + 1] = e.CueName end
        out[#out + 1] = table.concat(list, "+")
    end
    return out
end
function conditionsOf(t)
    local out = {}
    for _, r in ipairs(t.rows) do for _, e in ipairs(r.row.bgmList) do out[#out + 1] = e.Condition end end
    return out
end
function groupCues()
    local out = {}
    for _, r in ipairs(GROUPS.rows) do out[#out + 1] = r.row.bgmCueName end
    return out
end
"""

MAP_CUES = ["BGM_PP_DNG_D", "BGM_PP_DNG_E", "BGM_PP_FIELD_B", "BGM_PP_FIELD_C", "BGM_PP_TOWN_A"]
BATTLE_CUES = {"BGM_BTL_0", "BGM_BTL_1", "BGM_BTL_2", "BGM_BTL_3"}
SEED = 12345


def runtime():
    L = lua54.LuaRuntime(unpack_returned_tuples=True)
    L.execute(f'package.path = "{SCRIPTS}/?.lua;" .. package.path')
    L.execute(FAKES)
    return L


def cues(L):
    return list(L.eval("cuesOf(MAPS[1])").values())


def group_cues(L):
    return list(L.eval("groupCues()").values())


def has(L, text):
    return any(text in x for x in L.eval("logged").values())


def lua_list(items):
    return "{" + ", ".join(f'"{x}"' for x in items) + "}"


# ---- the random order: same seed, same order; a pool is a permutation of its own cues
L = runtime()
r1 = dict(L.eval(f'M.Remap({SEED}, "map", {lua_list(MAP_CUES)})').items())
r2 = dict(L.eval(f'M.Remap({SEED}, "map", {lua_list(reversed(MAP_CUES))})').items())
assert r1 == r2, "the same seed and cues give the same remap, in any order"
assert sorted(r1.values()) == sorted(r1.keys()), "a remap is a permutation of its own cues"
r3 = dict(L.eval(f'M.Remap(999, "map", {lua_list(MAP_CUES)})').items())
assert r1 != r3, "another seed gives another remap"
a, b = L.eval("M.Rng(7)"), L.eval("M.Rng(7)")
assert [a(10) for _ in range(5)] == [b(10) for _ in range(5)], "the generator is the same on every run"
print("remap ok")

# ---- off: nothing is touched
before = cues(L)
before_groups = group_cues(L)
before_conditions = list(L.eval("conditionsOf(MAPS[1])").values())
assert L.eval("M.Tick(true)") == 0
assert cues(L) == before and group_cues(L) == before_groups, "off: the tables are left alone"

# ---- cfg music <seed> turns it on; the seed's save gets the shuffle, one pool a call
assert L.eval(f'M.config("music", "{SEED}")') is True and L.eval('M.config("deathlink", "1")') is False
assert L.eval("M.Tick(true)") > 0, "the map pool"
assert group_cues(L) == before_groups, "one pool a call"
assert L.eval("M.Tick(true)") > 0, "the battle pool"
after = cues(L)
want = ["+".join(r1[c] for c in row.split("+")) if row and row != "None" else row for row in before]
assert after == want, (after, want)
assert after[0] == after[3], "one cue gets the same new cue wherever it plays"
assert after[4] == "" and after[5] == "None", "rows with no music are left alone"
assert list(L.eval("conditionsOf(MAPS[1])").values()) == before_conditions, "the conditions stay"
groups = group_cues(L)
assert groups != before_groups, "the battle music changed"
assert groups[11] == "" and set(groups[:11]) <= BATTLE_CUES, "battle music stays among battle music"
assert has(L, "map: 5 tracks shuffled") and has(L, "battle: 4 tracks shuffled")
assert has(L, "map 2003: bgmList[1].CueName BGM_PP_DNG_D -> "), "the current map's music is logged"
assert L.eval("M.Tick(true)") == 0, "nothing to write a second time"

# ---- the game loads a table again: shipped values come back, and the shuffle is written again
shuffled = cues(L)
L.execute("makeTables()")
assert cues(L) == before
assert L.eval("M.Tick(true)") > 0
assert cues(L) == shuffled, "the same shuffle after a reload"
assert L.eval("M.Tick(true)") > 0, "the battle groups, on the next call"
assert L.eval("M.Tick(true)") == 0

# ---- per_track: entering another area keeps the same music
L.execute("current = 2004 M.Tick(true)")
assert cues(L) == shuffled and not has(L, "new roll"), "per_track: one remap for the whole game"
assert has(L, "map 2004: bgmList[1].CueName BGM_PP_TOWN_A -> "), "an area entered logs its music"

# ---- another save: the shipped values come back, one pool a call; the seed's save again: shuffled
assert L.eval("M.Tick(false)") > 0
assert L.eval("M.Tick(false)") > 0
assert cues(L) == before and group_cues(L) == before_groups
assert has(L, "put back")
assert L.eval("M.Tick(false)") == 0, "nothing more to put back"
L.execute("M.Tick(true) M.Tick(true)")
assert cues(L) == shuffled

# ---- a new session without a music line: off, and put back
L.execute("M.reset()")
assert L.eval("M.seed") == 0
L.execute("M.Tick(true) M.Tick(true)")
assert cues(L) == before and group_cues(L) == before_groups, "a new seed without the option gets the game's music"
print("music ok")

# ---- the battle groups not loaded yet: shuffled once the game loads them
L = runtime()
L.execute('saved = GROUPS GROUPS = nil M.config("music", "777") M.Tick(true) M.Tick(true)')
assert L.eval("M.Tick(true)") == 0, "no battle table, nothing to write"
L.execute("GROUPS = saved")
assert L.eval("M.Tick(true)") > 0, "the table that came in is shuffled"
assert set(group_cues(L)[:11]) <= BATTLE_CUES
print("late table ok")

# ---- every_area (round 195): each area entered rolls again; the same seed rolls the same way
L = runtime()
L.execute('M.config("music_mode", "area") M.config("music", "4242") M.Tick(true) M.Tick(true)')
assert has(L, "mode every_area")
rolls = [cues(L)]
for n, area in enumerate([2004, 2003, 2004, 2003, 2004], start=1):
    L.execute(f"current = {area} M.Tick(true) M.Tick(true)")
    assert has(L, f"area {area} entered: new roll {n}")
    rolls.append(cues(L))
assert len({tuple(r) for r in rolls}) > 3, "going back and forth plays new music: " + str(rolls)
for r in rolls:
    assert r[4] == "" and r[5] == "None", "rows with no music stay silent"
L2 = runtime()
L2.execute('M.config("music_mode", "area") M.config("music", "4242") M.Tick(true) M.Tick(true)')
L2.execute("current = 2004 M.Tick(true) M.Tick(true)")
assert cues(L2) == rolls[1], "the same seed and area count give the same roll"
L.execute("M.Tick(true)")
assert L.eval("M.Tick(true)") == 0, "no pass while nothing changed"
L.execute("M.reset()")
assert L.eval("M.mode") == "track" and L.eval("M.visits") == 0, "a new session starts per_track, at roll 0"
print("every_area ok")

# ---- the story music (round 219): the Cave of Waters and Leviathan, with the shuffle off
LUKA, CAVE = "BGM_PP_RURUKA_INORINOUTA", "BGM_PP_DUNGEON_CAVE1"
SONG, SONG_LOOP = "BGM_PP_VS_LEVIATHAN", "BGM_PP_VS_LEVIATHAN_B"
ADD_STORY_ROWS = f"""
makeStoryTables = function()
    makeTables()
    local dt = MAPS[1]
    dt.rows[#dt.rows + 1] = {{ name = "Waters", row = {{ ID = 3080, bgmList = Array({{
        {{ Condition = "{{progress:0}}<3040", CueName = "{LUKA}" }}, {{ Condition = "{{progress:0}}>=3040", CueName = "{CAVE}" }} }}) }} }}
    dt.rows[#dt.rows + 1] = {{ name = "OtherCave", row = {{ ID = 3081, bgmList = Array({{ {{ Condition = "", CueName = "{CAVE}" }} }}) }} }}
    leviathan = {{ ID = 9021, bgmCueName = "{SONG_LOOP}", isForceContinueBGM = true }}
    GROUPS.rows[#GROUPS.rows + 1] = {{ name = "Leviathan", row = leviathan }}
end
makeStoryTables()"""


def story_state(L):
    return cues(L)[-2:], L.eval("leviathan.bgmCueName"), L.eval("leviathan.isForceContinueBGM")


SHIPPED = ([f"{LUKA}+{CAVE}", CAVE], SONG_LOOP, True)
STORY = ([f"{LUKA}+{LUKA}", CAVE], SONG_LOOP, False)
L = runtime()
L.execute(ADD_STORY_ROWS)
others = cues(L)[:-2], group_cues(L)[:-1]
assert L.eval("M.Tick(false)") == 0 and story_state(L) == SHIPPED, "not the seed's save: the game's own"
L.execute("M.Tick(true) M.Tick(true)")
assert story_state(L) == STORY, story_state(L)
assert (cues(L)[:-2], group_cues(L)[:-1]) == others, "every other row keeps its music"
assert has(L, "map: story music written, 1 music values") and has(L, "battle: story music written, 1 music values")
assert L.eval("M.Tick(true)") == 0
L.execute("makeStoryTables() M.Tick(true) M.Tick(true)")
assert story_state(L) == STORY, "written again after a reload"
L.execute("M.SAFETY_TICKS = 3 passes = 0 G.Int = function(v) passes = passes + 1 return v end for _ = 1, 10 do M.Tick(true) end")
assert L.eval("passes") == 0, "no pass over the tables while nothing changed"
# the user compares the two cues of his song
assert L.eval('M.LeviathanCue("full")') == SONG and L.eval('M.LeviathanCue("other")') is None
L.execute("M.Tick(true)")
assert L.eval("leviathan.bgmCueName") == SONG
L.execute('M.LeviathanCue("loop") M.Tick(true)')
assert L.eval("leviathan.bgmCueName") == SONG_LOOP
L.execute("M.Tick(false) M.Tick(false)")
assert story_state(L) == SHIPPED, "another save gets the game's own back"
# the shuffle wins, and Leviathan's fight plays its shuffled track
L.execute(f'M.config("music", "{SEED}") M.Tick(true) M.Tick(true)')
remap = dict(L.eval(f'M.Remap({SEED}, "map", {lua_list(MAP_CUES + [LUKA, CAVE])})').items())
assert story_state(L)[0] == [f"{remap[LUKA]}+{remap[CAVE]}", remap[CAVE]], story_state(L)
assert L.eval("leviathan.isForceContinueBGM") is False
print("story music ok")

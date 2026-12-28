"""The Vision awakening probe (round 197, IDEAS.md idea 28): awakening.lua against a fake table and save.

The fakes follow the dump: DT_VisionAwakeningMasteryData rows (VISION_MASTERY_DATA) have ID, Level,
masteryPoint and eight detailData slots, each a parameterType number (None 0, ActiveSkill 1,
PassiveSkill 2) and a params array; the save's visionList entries have ID and awakeningPoint, and a
member's entry has equipVisionId.

A probe write changes one field in place and keeps the game's value; reset puts every value back;
a table the game loads again gets the probe's values again; the list command logs the save's
Visions, what each member wears, and the owned Visions' rows. Round 198: the reached awakenings are
check keys. Round 199: the gate clears the rows whose item has not arrived. Round 203: the star rows
on screen show the save's awakenings in gold and the received ones with a blue star. Round 205:
ffrap_mastery does the same over the Mastery Rank rows, and writes a member's MRP into the save. Round
206: the Mastery Rank gate, whose rows follow each Vision's user, and the reached ranks' check keys.
Round 207: the gate's +0 stats, the lines of the Mastery Bonuses list for a check and for a skill not
received (test_mastery_list.py draws them). Round 209: the check beside the stars of each awakening."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths  # noqa: E402

from lupa import lua54  # noqa: E402

SCRIPTS = str(paths.SCRIPTS).replace("\\", "/")
AMELIA, TRONN = 13017, 13024
RAPID_FIRE, FIRA, FIRE, MP_UP = 414200, 220020, 220010, 1275
RAIN, FINA = 1001, 1003

FAKES = r"""
function Array(items)
    local a = {}
    for i, v in ipairs(items) do a[i] = v end
    return setmetatable(a, { __index = { GetArrayNum = function(self) return #self end } })
end
function Slots(list)
    local out = {}
    for i = 1, 8 do
        local s = list[i]
        out[i] = s and { parameterType = s[1], params = Array({ s[2], -1 }) } or { parameterType = 0, params = Array({ -1, -1 }) }
    end
    return Array(out)
end
function makeTable()
    tableCount = (tableCount or 0) + 1
    local rows = {
        { name = "Amelia0", row = { ID = AMELIA, Level = 0, masteryPoint = 0, detailData = Slots({ { 1, FIRE }, { 2, MP_UP } }) } },
        { name = "Amelia1", row = { ID = AMELIA, Level = 1, masteryPoint = 1, detailData = Slots({ { 1, RAPID_FIRE }, { 1, FIRA } }) } },
        { name = "Tronn0", row = { ID = TRONN, Level = 0, masteryPoint = 0, detailData = Slots({ { 1, FIRE } }) } },
    }
    local dt = { rows = rows, addr = tableCount }
    function dt:GetAddress() return self.addr end
    function dt:IsValid() return true end
    function dt:ForEachRow(fn) for _, r in ipairs(self.rows) do fn(r.name, r.row) end end
    return dt
end
DT = makeTable()
function StaticFindObject(path)
    if path:find("DT_VisionAwakeningMasteryData", 1, true) then return DT end
    return nil
end
SAVE = {
    visionList = Array({ { ID = AMELIA, awakeningPoint = 0 } }),
    units = { [RAIN] = { UnitId = RAIN, equipVisionId = AMELIA }, [FINA] = { UnitId = FINA, equipVisionId = 0 } },
}
G = {
    TableFamily = function(root) return { root } end,
    Int = function(v) if type(v) == "number" then return v end return nil end,
    IsPassive = function(skill) return skill < 10000 end,
    SaveData = function() return SAVE end,
    UnitEntry = function(sd, unit) return sd.units[unit] end,
}
logged = {}
M = require("awakening")
M.setup({ G = G, log = function(t) logged[#logged + 1] = t end })
function row(name)
    for _, r in ipairs(DT.rows) do if r.name == name then return r.row end end
end
function slot(name, i)
    local d = row(name).detailData[i]
    return d.parameterType, d.params[1]
end
"""


def runtime():
    L = lua54.LuaRuntime(unpack_returned_tuples=True)
    L.execute(f'package.path = "{SCRIPTS}/?.lua;" .. package.path')
    L.execute(f"AMELIA, TRONN = {AMELIA}, {TRONN} FIRE, FIRA, RAPID_FIRE, MP_UP = {FIRE}, {FIRA}, {RAPID_FIRE}, {MP_UP}"
              f" RAIN, FINA = {RAIN}, {FINA}")
    L.execute(FAKES)
    return L


def logged(L):
    return list(L.eval("logged").values())


def has(L, text):
    return any(text in x for x in logged(L))


def command(L, line):
    words = "{" + ", ".join(f'"{w}"' for w in line.split()) + "}"
    return L.eval(f"M.Command({words})")


# ---- the list: owned Visions with their awakening, each member's Vision, and the owned rows
L = runtime()
assert command(L, "") == "awakening: 2 rows to the log"
assert has(L, f"owned (awakeningPoint): {AMELIA}=0")
assert has(L, f"equipped: {RAIN}:{AMELIA}, {FINA}:0")
assert has(L, f"{AMELIA} L1 mp1: A{RAPID_FIRE} A{FIRA} - - - - - -")
assert not has(L, f"{TRONN} L0"), "a Vision the save does not own is left out"
assert command(L, str(TRONN)) == "awakening: 1 rows to the log", "one Vision by id, owned or not"
print("list ok")

# ---- masteryPoint and Level: written in place, and put back by reset
L = runtime()
assert command(L, f"mastery {AMELIA} 1 0").endswith(": 1 rows")
assert L.eval('row("Amelia1").masteryPoint') == 0
assert L.eval('row("Amelia0").masteryPoint') == 0 and L.eval('row("Amelia1").Level') == 1
command(L, f"level {AMELIA} 1 3")
assert L.eval('row("Amelia1").Level') == 3
assert command(L, f"mastery {AMELIA} 1 4").endswith(": 0 rows"), "Level 1 is gone, so no row matches"
assert command(L, "reset") == "awakening: 2 values put back"
assert L.eval('row("Amelia1").masteryPoint') == 1 and L.eval('row("Amelia1").Level') == 1
assert L.eval("#M.writes") == 0
print("mastery ok")

# ---- a slot: the skill, and its kind when asked; an empty slot can take one
L = runtime()
command(L, f"skill {AMELIA} 1 1 {FIRE}")
assert tuple(L.eval('slot("Amelia1", 1)')) == (1, FIRE)
command(L, f"skill {AMELIA} 1 3 {MP_UP} passive")
assert tuple(L.eval('slot("Amelia1", 3)')) == (2, MP_UP), "an empty slot gets the passive"
assert L.eval('row("Amelia1").detailData[3].params[2]') == -1, "the second param is left alone"
assert command(L, f"skill {AMELIA} 1 2 {FIRE} magic").startswith("awakening: kind is")
command(L, "reset")
assert tuple(L.eval('slot("Amelia1", 1)')) == (1, RAPID_FIRE)
assert tuple(L.eval('slot("Amelia1", 3)')) == (0, -1), "the empty slot is empty again"
print("slot ok")

# ---- the save's awakeningPoint
L = runtime()
assert command(L, f"point {AMELIA} 2").endswith(": done")
assert L.eval("SAVE.visionList[1].awakeningPoint") == 2
assert command(L, f"point {TRONN} 2").endswith(": not owned")
print("point ok")

# ---- the tick: nothing without probe writes; the values again after the game loads the table again
L = runtime()
assert L.eval("M.Tick()") == 0
command(L, f"mastery {AMELIA} 1 0")
L.eval("M.Tick()")
assert L.eval("M.Tick()") == 0, "the same table: no writes between holds"
L.execute("DT = makeTable()")
assert L.eval('row("Amelia1").masteryPoint') == 1
assert L.eval("M.Tick()") == 1
assert L.eval('row("Amelia1").masteryPoint') == 0, "the reloaded table has the probe's value"
assert has(L, "table loaded again")
command(L, "reset")
assert L.eval('row("Amelia1").masteryPoint') == 1 and L.eval("M.Tick()") == 0
print("tick ok")

# ---- round 199, the gate: a level not held has its row's slots cleared but for slot 1, which holds
# the Vision's first unawakened active as a stand-in (round 200: an empty row is no awakening to the
# moogle), and a held one has the game's slots; round 202: a held row's masteryPoint is 0 (on with no
# stars) and the game's while the moogle's screen is open, a row not held keeps the game's, and round
# 198's 4 is put back; the unawakened kit is untouched; nil puts the game's values back once; a
# reloaded table is cleared again
L = runtime()
L.execute('DT.rows[#DT.rows + 1] = { name = "Amelia2", row = { ID = AMELIA, Level = 2, masteryPoint = 2, detailData = Slots({ { 2, MP_UP } }) } }')
L.execute('row("Amelia2").masteryPoint = 4')
assert L.eval("M.Gate(nil)") == 0, "nothing to put back before the seed's values"
assert L.eval(f"M.Gate({{ [{AMELIA}] = {{ [2] = true }} }})") > 0
assert tuple(L.eval('slot("Amelia1", 1)')) == (1, FIRE), "level 1 not held: the stand-in, Amelia's first unawakened active"
assert tuple(L.eval('slot("Amelia1", 2)'))[0] == 0, "level 1 not held: the rest cleared"
assert tuple(L.eval('slot("Amelia2", 1)')) == (2, MP_UP), "level 2 held: the game's slots"
assert L.eval('row("Amelia1").masteryPoint') == 1, "not held: the game's threshold"
assert L.eval('row("Amelia2").masteryPoint') == 0, "held: on with no stars"
assert tuple(L.eval('slot("Amelia0", 1)')) == (1, FIRE), "the unawakened kit is left alone"
assert L.eval(f"M.Gate({{ [{AMELIA}] = {{ [2] = true }} }})") == 0, "no write when nothing changed"
assert L.eval(f"M.Gate({{ [{AMELIA}] = {{ [2] = true }} }}, nil, true)") == 1, "the moogle's screen: one field"
assert L.eval('row("Amelia2").masteryPoint') == 2, "the moogle raises the stars to the game's threshold"
assert tuple(L.eval('slot("Amelia2", 1)')) == (2, MP_UP), "the slots stay while the screen is open"
L.eval(f"M.Gate({{ [{AMELIA}] = {{ [2] = true }} }})")
assert L.eval('row("Amelia2").masteryPoint') == 0, "the screen closed: on again"
L.eval(f"M.Gate({{ [{AMELIA}] = {{ [1] = true, [2] = true }} }})")
assert tuple(L.eval('slot("Amelia1", 1)')) == (1, RAPID_FIRE) and tuple(L.eval('slot("Amelia1", 2)')) == (1, FIRA), "its item arrived"
assert L.eval('row("Amelia1").masteryPoint') == 0
assert L.eval("M.Gate(nil)") > 0 and L.eval('row("Amelia1").masteryPoint') == 1 and L.eval('row("Amelia2").masteryPoint') == 2, "another save: the game's thresholds"
L.execute("DT = makeTable()")
assert L.eval("M.Gate({})") > 0 and tuple(L.eval('slot("Amelia1", 2)'))[0] == 0, "the reloaded table cleared again"
assert tuple(L.eval('slot("Amelia1", 1)')) == (1, FIRE)
assert L.eval("M.Gate(nil)") > 0 and tuple(L.eval('slot("Amelia1", 1)')) == (1, RAPID_FIRE), "the game's slots back"
assert L.eval("M.Gate(nil)") == 0 and not L.eval("M.gated")
# A row first read with every slot empty (cleared by an earlier load of the mod) is not kept as the game's.
L = runtime()
L.execute('for i = 1, 8 do row("Amelia1").detailData[i].parameterType = 0 end')
L.eval(f"M.Gate({{ [{AMELIA}] = {{ [1] = true }} }})")
assert L.eval('M.slots["Amelia1"]') is None
print("gate ok")

# ---- round 201, chaos: every row gets its dealt skills in its filled slots, the unawakened row too; an un-received row's stand-in is the first active of the dealt unawakened row;
# nil puts every row back, the unawakened ones included
DUAL_GUNS = 1443
L = runtime()
DEAL = f"{{ [{AMELIA}] = {{ {{ {FIRA}, {DUAL_GUNS} }}, {{ {FIRE}, {RAPID_FIRE} }}, {{}}, {{}} }} }}"
assert L.eval(f"M.Gate({{}}, {DEAL})") > 0
assert tuple(L.eval('slot("Amelia0", 1)')) == (1, FIRA) and tuple(L.eval('slot("Amelia0", 2)')) == (2, DUAL_GUNS), "the dealt kit"
assert tuple(L.eval('slot("Amelia1", 1)')) == (1, FIRA), "the stand-in is the dealt kit's first active"
assert tuple(L.eval('slot("Amelia1", 2)'))[0] == 0
assert tuple(L.eval('slot("Tronn0", 1)')) == (1, FIRE), "a Vision with no deal keeps the game's"
L.eval(f"M.Gate({{ [{AMELIA}] = {{ [1] = true }} }}, {DEAL})")
assert tuple(L.eval('slot("Amelia1", 1)')) == (1, FIRE) and tuple(L.eval('slot("Amelia1", 2)')) == (1, RAPID_FIRE), "its item: the dealt skills"
assert L.eval(f"M.Gate({{ [{AMELIA}] = {{ [1] = true }} }}, {DEAL})") == 0
assert L.eval(f"M.Gate(nil, {DEAL})") > 0, "another save: the deal is ignored"
assert tuple(L.eval('slot("Amelia0", 1)')) == (1, FIRE) and tuple(L.eval('slot("Amelia0", 2)')) == (2, MP_UP)
assert tuple(L.eval('slot("Amelia1", 1)')) == (1, RAPID_FIRE) and tuple(L.eval('slot("Amelia1", 2)')) == (1, FIRA)
# Round 212 (mixed chaos): a passive dealt to a slot that held an active, and the other way. The
# stand-in is still an active.
MIXED = f"{{ [{AMELIA}] = {{ {{ {DUAL_GUNS}, {FIRA} }}, {{ {MP_UP}, {RAPID_FIRE} }}, {{}}, {{}} }} }}"
L.eval(f"M.Gate({{}}, {MIXED})")
assert tuple(L.eval('slot("Amelia0", 1)')) == (2, DUAL_GUNS) and tuple(L.eval('slot("Amelia0", 2)')) == (1, FIRA)
assert tuple(L.eval('slot("Amelia1", 1)')) == (1, FIRA), "the stand-in passes over the passive"
L.eval(f"M.Gate({{ [{AMELIA}] = {{ [1] = true }} }}, {MIXED})")
assert tuple(L.eval('slot("Amelia1", 1)')) == (2, MP_UP) and tuple(L.eval('slot("Amelia1", 2)')) == (1, RAPID_FIRE)
# Round 227: a skill no Vision may teach (Libra, before its item) is left out with nothing shuffled too. The
# skills after it move up, as no row of the game's has a gap.
L = runtime()
assert L.eval("M.Gate(nil)") == 0
L.execute("M.blank = FIRE")
assert L.eval("M.Gate(nil)") > 0
assert tuple(L.eval('slot("Amelia0", 1)')) == (2, MP_UP) and tuple(L.eval('slot("Amelia0", 2)'))[0] == 0
assert tuple(L.eval('slot("Amelia1", 1)')) == (1, RAPID_FIRE) and L.eval('row("Amelia1").masteryPoint') == 1
assert L.eval("M.Gate(nil)") == 0, "once"
L.execute("DT = makeTable()")
assert L.eval("M.Gate(nil)") > 0 and tuple(L.eval('slot("Tronn0", 1)'))[0] == 0, "a table loaded again"
L.execute("M.blank = nil")
assert L.eval("M.Gate(nil)") > 0 and tuple(L.eval('slot("Amelia0", 1)')) == (1, FIRE) and tuple(L.eval('slot("Amelia0", 2)')) == (2, MP_UP)
assert L.eval("M.Gate(nil)") == 0
print("chaos ok")

# ---- round 198, the checks: each awakening the moogle gave, up to 3
L = runtime()
assert list(L.eval("M.Reached()").values()) == []
L.execute(f"SAVE.visionList[2] = {{ ID = {TRONN}, awakeningPoint = 2 }}")
command(L, f"point {AMELIA} 1")
assert list(L.eval("M.Reached()").values()) == [f"awaken:{AMELIA}:1", f"awaken:{TRONN}:1", f"awaken:{TRONN}:2"]
print("reached ok")

# ---- round 203, the stars: three entries a row, each an overlay with the game's gray star and its
# gold Image_Star, which the game hides or shows
WIDGETS = r"""
LIT, UNLIT, SHOWN = 4, 2, 3
local function fname(s) return { ToString = function() return s end } end
function Widget(cls, t)
    t = t or {}
    t.vis = t.vis or LIT
    t.kids = t.kids or {}
    function t:IsValid() return true end
    function t:GetClass() return { GetFName = function() return fname(cls) end } end
    function t:GetFName() return fname(t.name or cls) end
    function t:GetOuter() return t.outer end
    function t:GetVisibility() return t.vis end
    function t:SetVisibility(v) t.vis = v writes = writes + 1 end
    function t:GetRenderOpacity() return t.opacity or 1 end
    function t:SetRenderOpacity(v) t.opacity = v writes = writes + 1 end
    function t:RemoveFromParent()
        for i, kid in ipairs(t.parent.kids) do if kid == t then table.remove(t.parent.kids, i) end end
    end
    function t:GetChildrenCount() return #t.kids end
    function t:GetChildAt(i) return t.kids[i + 1] end
    function t:AddChildToOverlay(c)
        t.kids[#t.kids + 1] = c
        c.parent = t
        return { IsValid = function() return true end, SetHorizontalAlignment = function() end,
                 SetVerticalAlignment = function() end, SetPadding = function(_, p) c.padding = p end }
    end
    return t
end
-- A star row as the game leaves it: `lit` gold stars, for a Vision's view model or a list's level,
-- with the game's spacer between two stars.
function StarRow(lit, vision, level, list)
    local grid = Widget("GridPanel")
    for i = 1, 3 do
        local gold = Widget("Image", { name = "Image_Star", vis = i <= lit and LIT or UNLIT })
        local overlay = Widget("Overlay", { kids = { Widget("Image", { name = "Image_BG" }), gold } })
        if i > 1 then grid.kids[#grid.kids + 1] = Widget("Spacer") end
        grid.kids[#grid.kids + 1] = Widget("WBP_VisionAwakeningLevelEntry_C",
            { Image_Star = gold, WidgetTree = { RootWidget = overlay } })
    end
    -- In the skill list the row is in a heading widget, whose own overlay has room beside the stars.
    local heading = list and level and Widget("WBP_VisionStatus_AwakeningLevel_C",
        { outer = list, WidgetTree = { RootWidget = Widget("Overlay", { kids = { Widget("WBP_SubheadSlotPanel_C") } }) } })
    return Widget("WBP_VisionAwakeningLevel_C", {
        Level = level, outer = list and Widget("WidgetTree", { outer = heading or list }),
        CPP_VM_Vision = vision and { VisionId = vision, IsValid = function() return true end },
        WBP_DirectionGridPanel = { WidgetTree = { RootWidget = grid } },
    })
end
function SkillList(vision)
    return Widget("WBP_VisionAwakeningMasterList_C", { CPP_VM_VisionMasteryList = { VisionId = vision } })
end
-- A card in a Vision list: the game sets its star row's level, and only the card has the Vision.
function Card(lit, vision)
    local panel = Widget("WBP_VisionPanel_C", { CPP_VM_Vision = { VisionId = vision } })
    return StarRow(lit, nil, lit, panel)
end
writes, loads, helds, onScreen, costs = 0, 0, 0, {}, {}
function FindAllOf(cls)
    return cls == "WBP_VisionAwakeningLevel_C" and onScreen or cls == "WBP_VisionUpGradeCost_C" and costs or nil
end
G.Alive = function(o) return o ~= nil end
G.Shown = function(w) return not w.template end
G.LoadTexture = function(path) loads = loads + 1 if noFile then return nil, "could not load " .. path end return { path = path } end
G.NewImage = function(tex, tree, prefix) return Widget("Image", { name = prefix .. "_1", tex = tex }) end
G.IconLine = function(tree, prefix, tex, size, text) return Widget("HorizontalBox", { text = text, tex = tex }) end
G.ShrinkToFit = function(tree, name, content) return Widget("ScaleBox", { name = name, content = content }) end
M.setup({ G = G, log = function(t) logged[#logged + 1] = t end, mark = function() end,
          star = "Assets/star_received.png", logo = "Assets/archipelago_logo.png" })
scouts = {}
function Scout(key) return scouts[key] and { show = scouts[key], text = scouts[key], flags = 0 } end
-- The check lines beside a row's stars: the text with * for a logo, in brackets while dim.
function Checks(w)
    local out = {}
    for _, kid in ipairs(w:GetOuter():GetOuter().WidgetTree.RootWidget.kids) do
        if kid.content then
            local text = kid.content.text .. (kid.content.tex and "*" or "")
            out[#out + 1] = kid:GetRenderOpacity() == 1 and text or "(" .. text .. ")"
        end
    end
    return table.concat(out, " ")
end
-- Each star of a row: "g" for gold and "b" for a blue star, or "." for neither.
function Look(w)
    local out = {}
    for _, entry in ipairs(w.WBP_DirectionGridPanel.WidgetTree.RootWidget.kids) do
        if entry.Image_Star then
            local mark = entry.WidgetTree.RootWidget.kids[3]
            local text = (entry.Image_Star.vis == LIT and "g" or "") .. (mark and mark.vis == SHOWN and "b" or "")
            out[#out + 1] = text == "" and "." or text
        end
    end
    return table.concat(out, " ")
end
function Held(h) return function() helds = helds + 1 return h end end
"""


def stars(awakened):
    L = runtime()
    L.execute(WIDGETS)
    L.execute(f"SAVE.visionList[1].awakeningPoint = {awakened}")
    return L


RECEIVED_ONE = f"Held({{ [{AMELIA}] = {{ [1] = true }} }})"
# The game counts a received level as a star outside the moogle's screen: the save has none.
L = stars(awakened=0)
L.execute(f"card = StarRow(1, {AMELIA}) onScreen = {{ card }}")
assert L.eval(f"M.Stars({RECEIVED_ONE})") == 1
assert L.eval("Look(card)") == "b . .", "received, not awakened"
L.execute("writes = 0")
L.eval(f"M.Stars({RECEIVED_ONE})")
assert L.eval("writes") == 0 and L.eval("#card.WBP_DirectionGridPanel.WidgetTree.RootWidget.kids[1].WidgetTree.RootWidget.kids") == 3, "nothing to change"
# Two awakened and one received: one star with both, one gold alone. The list then shows another Vision there.
L = stars(awakened=2)
L.execute(f"card = StarRow(2, {AMELIA}) onScreen = {{ card }}")
L.eval(f"M.Stars({RECEIVED_ONE})")
assert L.eval("Look(card)") == "gb g ."
L.execute(f"card.CPP_VM_Vision.VisionId = {TRONN}")
L.eval(f"M.Stars({RECEIVED_ONE})")
assert L.eval("Look(card)") == ". . .", "a Vision with neither: no stars left from the last one"
# Round 204: two received show two blue stars, and a card's star row takes the card's Vision.
BOTH = f"Held({{ [{AMELIA}] = {{ [1] = true, [2] = true }} }})"
L = stars(awakened=0)
L.execute(f"row, card, other = StarRow(2, {AMELIA}), Card(2, {AMELIA}), Card(1, {TRONN}) onScreen = {{ row, card, other }}")
assert L.eval(f"M.Stars({BOTH})") == 3
assert [L.eval(f"Look({w})") for w in ("row", "card", "other")] == ["b b .", "b b .", ". . ."]
# The moogle's cards read their price again, but not a template with no Vision.
L.execute("synced = 0 local sync = function() synced = synced + 1 end "
          "costs = { { CPP_VM_Vision = {}, SyncUpGradeCost = sync }, { SyncUpGradeCost = sync } }")
assert L.eval("M.RefreshCosts()") == 1 and L.eval("synced") == 1
# The skill list: each level's row marks that many stars and leaves the rest gray.
L = stars(awakened=1)
L.execute(f"list = SkillList({AMELIA}) onScreen = {{}} "
          "for level = 0, 3 do onScreen[level + 1] = StarRow(level, nil, level, list) end")
assert L.eval(f"M.Stars(Held({{ [{AMELIA}] = {{ [2] = true }} }}), Scout)") == 4
assert [L.eval(f"Look(onScreen[{i}])") for i in range(1, 5)] == [". . .", "g . .", "g b .", "g b ."]
assert L.eval("loads") == 1, "one texture for every mark made in a pass"
# Round 209: each awakening's row shows what its check holds, lit once the save has that awakening. The
# unawakened row has none, and neither has a level with no scout.
L = stars(awakened=1)
L.execute(f'''list = SkillList({AMELIA}) onScreen = {{}}
for level = 0, 3 do onScreen[level + 1] = StarRow(level, nil, level, list) end
scouts = {{ ["awaken:{AMELIA}:0"] = "Never", ["awaken:{AMELIA}:1"] = "Hookshot", ["awaken:{AMELIA}:2"] = "Alice's Bow" }}''')
def check_lines(awakening=L):
    awakening.eval(f"M.Stars({RECEIVED_ONE}, Scout)")
    return [awakening.eval(f"Checks(onScreen[{i}])") for i in range(1, 5)]
assert check_lines() == ["", "Hookshot*", "(Alice's Bow*)", ""]
L.execute("writes, loads = 0, 0")
assert check_lines() == ["", "Hookshot*", "(Alice's Bow*)", ""] and L.eval("writes + loads") == 0, "nothing to change"
# The second star arrives, then the game uses the same rows for a Vision with no checks of its own.
L.execute("SAVE.visionList[1].awakeningPoint = 2")
assert check_lines() == ["", "Hookshot*", "Alice's Bow*", ""]
L.execute(f"list.CPP_VM_VisionMasteryList.VisionId = {TRONN}")
assert check_lines() == ["", "", "", ""]
# A line that cannot be made is tried once, and the stars are still drawn.
L.execute(f"list.CPP_VM_VisionMasteryList.VisionId = {AMELIA} tries = 0 "
          "G.ShrinkToFit = function() tries = tries + 1 error('no slot in the ScaleBox') end")
assert check_lines() == ["", "", "", ""] == check_lines() and L.eval("tries") == 1
assert L.eval("Look(onScreen[3])") == "gb g ." and sum("check line not drawn" in x for x in logged(L)) == 1
# Nothing on screen costs nothing more, and a Blueprint's template is left alone.
L = stars(awakened=1)
L.execute(f"card = StarRow(3, {AMELIA}) card.template = true onScreen = {{ card }}")
assert L.eval(f"M.Stars({RECEIVED_ONE})") == 0 and L.eval("helds") == 0 and L.eval("Look(card)") == "g g g"
# Only Scripts copied, no Assets: the gold stars still follow the save, and the log says why once.
L = stars(awakened=0)
L.execute(f"noFile = true card = StarRow(1, {AMELIA}) onScreen = {{ card }}")
L.eval(f"M.Stars({RECEIVED_ONE})")
L.eval(f"M.Stars({RECEIVED_ONE})")
assert L.eval("Look(card)") == ". . ." and L.eval("loads") == 1
assert sum("could not load Assets/star_received.png" in x for x in logged(L)) == 1
print("stars ok")

# ---- round 205, the Mastery Ranks: the same command over their own table, and a member's MRP. The
# save's synchroPoints is a map, read with ForEach and written with Add
RANKS = r"""
function Map(values)
    local m = {}
    function m:ForEach(fn)
        for k, v in pairs(values) do fn({ get = function() return k end }, { get = function() return v end }) end
    end
    function m:Add(k, v) values[k] = v end
    return m
end
SAVE.visionList[1].synchroPoints = Map({ [RAIN] = 40, [FINA] = 0 })
function makeRanks()
    tableCount = tableCount + 1
    local rows = {
        { name = "Rank0", row = { ID = AMELIA, Level = 0, masteryPoint = 0, detailData = Slots({}) } },
        { name = "Amelia1", row = { ID = AMELIA, Level = 1, masteryPoint = 10, detailData = Slots({ { 2, MP_UP } }) } },
    }
    return setmetatable({ rows = rows, addr = tableCount }, { __index = DT })
end
RANK_DT = makeRanks()
local find = StaticFindObject
function StaticFindObject(path)
    if path:find("DT_VisionSynchroMasteryData", 1, true) then return RANK_DT end
    return find(path)
end
function rank(i) local d = RANK_DT.rows[i].row.detailData[1] return d.parameterType, d.params[1] end
"""


def ranks(L, line):
    words = "{" + ", ".join(f'"{w}"' for w in line.split()) + "}"
    return L.eval(f"M.Command({words}, true)")


L = runtime()
L.execute(RANKS)
assert ranks(L, "") == "mastery: 2 rows to the log"
assert has(L, f"mastery: owned (MRP by member): {AMELIA}:{RAIN}=40"), "members with no MRP are left out"
assert has(L, f"mastery: {AMELIA} L1 mp10: P{MP_UP}")
assert ranks(L, f"point {AMELIA} {FINA} 95").endswith("= 95 MRP: done")
ranks(L, "")
assert has(L, f"{AMELIA}:{FINA}=95, {AMELIA}:{RAIN}=40") or has(L, f"{AMELIA}:{RAIN}=40, {AMELIA}:{FINA}=95")
assert ranks(L, f"point {TRONN} {FINA} 95").endswith(": not owned")

# Round 225 (idea 80): MRP for the Vision each member wears. Fina wears none, and a member with no MRP
# entry for their Vision yet gets one.
R = runtime()
R.execute(RANKS)
R.execute("SAVE.visionList[1].synchroPoints = Map({ [FINA] = 7 })")
assert ranks(R, "add 100") == "mastery: 100 MRP for 1 members"
assert has(R, f"mastery: {RAIN}: {AMELIA} 0 -> 100")
ranks(R, "add 50")
ranks(R, "")
assert has(R, f"{AMELIA}:{RAIN}=150") and has(R, f"{AMELIA}:{FINA}=7"), "a Vision not worn gets nothing"

command(L, f"mastery {AMELIA} 1 0")
ranks(L, f"skill {AMELIA} 1 1 -1 none")
ranks(L, f"skill {AMELIA} 0 1 {MP_UP} passive")
assert tuple(L.eval("rank(2)")) == (0, -1) and tuple(L.eval("rank(1)")) == (2, MP_UP)
assert tuple(L.eval('slot("Amelia1", 1)')) == (1, RAPID_FIRE), "the awakening row of the same name is left alone"
L.eval("M.Tick()")
L.execute("RANK_DT = makeRanks()")
assert L.eval("M.Tick()") == 3 and tuple(L.eval("rank(2)")) == (0, -1), "the reloaded ranks get the probe's values"
assert ranks(L, "reset") == "mastery: 2 values put back"
assert tuple(L.eval("rank(2)")) == (2, MP_UP) and tuple(L.eval("rank(1)")) == (0, -1)
assert L.eval("#M.writes") == 1 and L.eval('row("Amelia1").masteryPoint') == 0, "the awakening probe's write stays"
assert ranks(L, "what").startswith("Usage: ffrap_mastery")
print("mastery ranks ok")

# ---- round 206, the Mastery Rank gate: a received rank's skill sits in rank 0, its own row gives
# nothing up to the cutoff, and with each member's items their own the rows are for the Vision's user
BLADE_DANCE, HIT_AND_RUN, SPEED, SPIRIT = 400350, 1334, 9, 1301700
CUTOFF = 7
GATED = r"""
function makeRanks()
    tableCount = tableCount + 1
    local function Rank(level, mrp, slots)
        return { name = "Rank" .. level, row = { ID = AMELIA, Level = level, masteryPoint = mrp, detailData = Slots(slots) } }
    end
    local rows = { Rank(0, 0, {}), Rank(1, 10, { { 2, MP_UP } }), Rank(2, 35, { { 5, SPEED } }),
        Rank(5, 395, { { 1, BLADE_DANCE } }), Rank(9, 4195, { { 2, HIT_AND_RUN }, { 5, SPEED }, { 4, SPIRIT } }) }
    return setmetatable({ rows = rows, addr = tableCount }, { __index = DT })
end
RANK_DT = makeRanks()
local rain, fina = SAVE.units[RAIN], SAVE.units[FINA]
rain.equipSkillList, fina.equipSkillList = Array({ -1, -1 }), Array({ -1, -1 })
SAVE.unitParameterList = Array({ rain, fina })
-- Every filled slot, "rank.slot=kind:skill", or "rank.slot=+0" for a stat that gives nothing.
function Look()
    local out = {}
    for _, r in ipairs(RANK_DT.rows) do
        for i, d in ipairs(r.row.detailData) do
            local nothing = d.parameterType == 5 and d.params[1] == M.NOTHING and d.params[2] == 0
            if d.parameterType ~= 0 then
                out[#out + 1] = r.row.Level .. "." .. i .. "=" .. (nothing and "+0" or d.parameterType .. ":" .. d.params[1])
            end
        end
    end
    return table.concat(out, " ")
end
"""
STATS = f"2.1=5:{SPEED}"
RANK_9 = f"9.1=2:{HIT_AND_RUN} 9.2=5:{SPEED} 9.3=4:{SPIRIT}"
VANILLA = f"1.1=2:{MP_UP} {STATS} 5.1=1:{BLADE_DANCE} {RANK_9}"
CHECKS = f"1.1=+0 {STATS} 5.1=+0 {RANK_9}"          # up to the cutoff, a check's line for each skill
NONE = f"0.1=+0 0.3=+0 {CHECKS}"                    # no skill received
WITH_5 = f"0.1=+0 0.3=1:{BLADE_DANCE} {CHECKS}"
WITH_1 = f"0.1=2:{MP_UP} 0.3=+0 {CHECKS}"


def gated():
    L = runtime()
    for name, value in (("BLADE_DANCE", BLADE_DANCE), ("HIT_AND_RUN", HIT_AND_RUN), ("SPEED", SPEED), ("SPIRIT", SPIRIT)):
        L.globals()[name] = value
    L.execute(RANKS)
    L.execute(GATED)
    return L


L = gated()
assert L.eval("M.GateRanks(nil)") == 0 and L.eval("Look()") == VANILLA, "nothing gated: the game's rows"
assert L.eval(f"M.GateRanks({{}}, {CUTOFF})") > 0
assert L.eval("Look()") == NONE, "stat ranks, ranks past the cutoff and the Master Skill stay"
RANK_5 = f"{{ [0] = {{ [{AMELIA}] = {{ [5] = true }} }} }}"
L.eval(f"M.GateRanks({RANK_5}, {CUTOFF})")
assert L.eval("Look()") == WITH_5, "rank 5's own slot in rank 0"
assert L.eval("RANK_DT.rows[1].row.detailData[3].params[2]") == -1, "a skill has no amount"
assert L.eval(f"M.GateRanks({RANK_5}, {CUTOFF})") == 0, "nothing to change"
L.execute("RANK_DT = makeRanks()")
L.eval(f"M.GateRanks({RANK_5}, {CUTOFF})")
assert L.eval("Look()") == WITH_5, "the game loaded the table again"
assert L.eval("M.GateRanks(nil)") > 0 and L.eval("Look()") == VANILLA, "another save: the game's rows back"
assert L.eval("RANK_DT.rows[2].row.detailData[1].params[2]") == -1, "its params too"
L.eval("M.GateRanks({}, 9)")
assert L.eval("Look()") == f"0.1=+0 0.3=+0 0.5=+0 1.1=+0 {STATS} 5.1=+0 9.1=+0 9.2=5:{SPEED} 9.3=4:{SPIRIT}"

# Each member's own items. Rain has rank 5's and Fina rank 1's.
L = gated()
OWN = f"{{ [{RAIN}] = {{ [{AMELIA}] = {{ [5] = true }} }}, [{FINA}] = {{ [{AMELIA}] = {{ [1] = true }} }} }}"
RAINS, FINAS = WITH_5, WITH_1


def own(L):
    L.execute(f"users, seen = M.RankUsers() M.GateRanks({OWN}, {CUTOFF}, users)")
    return L.eval("Look()"), L.eval("seen")


assert own(L) == (RAINS, f"{RAIN}:{AMELIA}")
L.execute("SAVE.units[RAIN].equipVisionId = 0 SAVE.units[FINA].equipVisionId = AMELIA")
assert own(L) == (FINAS, f"{FINA}:{AMELIA}"), "Fina took it over"
L.execute("SAVE.units[RAIN].equipSkillList[2] = SPIRIT")
rows, seen = own(L)
assert rows == FINAS and seen == f"{RAIN}*{AMELIA} {FINA}:{AMELIA}", "the wearer goes before a Master Skill"
L.execute("SAVE.units[FINA].equipVisionId = 0")
assert own(L)[0] == RAINS, "nobody wears it: the member with its Master Skill"
L.execute("SAVE.units[RAIN].equipSkillList[2] = -1")
assert own(L)[0] == NONE, "nobody uses it"
# Round 210: the ability menu lists every Vision's rows, worn or not, for the member it is open on.


def menu(L, unit):
    L.execute(f"M.GateRanks({OWN}, {CUTOFF}, M.RankUsers(), {unit})")
    return L.eval("Look()")


assert (menu(L, RAIN), menu(L, FINA)) == (RAINS, FINAS), "nobody wears it: each member's own"
L.execute("SAVE.units[RAIN].equipVisionId = AMELIA")
assert menu(L, FINA) == FINAS, "Rain wears it: Fina's menu still has her own"
assert own(L)[0] == RAINS, "the menu closed: the wearer's, for battle"

# Round 211 (chaos): a received rank teaches the skill dealt to it, an active or a passive in any slot
L = gated()
DEAL = f"{{ [{AMELIA}] = {{ [1] = {BLADE_DANCE}, [5] = {MP_UP} }} }}"
L.eval(f"M.GateRanks({RANK_5}, {CUTOFF}, nil, nil, {DEAL})")
assert L.eval("Look()") == f"0.1=+0 0.3=2:{MP_UP} {CHECKS}"
assert L.eval(f"M.RankSkill({DEAL}, {AMELIA}, 9).skill") == HIT_AND_RUN, "past the cutoff: no deal"
CURE, CURE_DEALT = 210010, f"{{ [{AMELIA}] = {{ [5] = 210010 }} }}"
dealt = L.eval(f"M.RankSkill({CURE_DEALT}, {AMELIA}, 5)")
assert (dealt.kind, dealt.skill) == (1, CURE), "round 212: a skill no Vision has at any rank"
assert list(L.eval(f"M.RanksReached({CUTOFF}, false)").values()) == [f"rank:{AMELIA}:1"], "the rank's own MRP, not the dealt skill's"
assert L.eval("M.GateRanks(nil)") > 0 and L.eval("Look()") == VANILLA, "another save: the game's rows back"

# The checks: ranks with a skill, up to the cutoff, by the MRP the game asks for.
L = gated()
L.execute("M.GateRanks({}, 9) for k, v in pairs({ [RAIN] = 395, [FINA] = 94 }) do SAVE.visionList[1].synchroPoints:Add(k, v) end")
KEY = f"rank:{AMELIA}"
assert list(L.eval(f"M.RanksReached({CUTOFF}, false)").values()) == [f"{KEY}:1", f"{KEY}:5"], "once each, whoever reached it"
assert list(L.eval(f"M.RanksReached({CUTOFF}, true)").values()) == [f"{KEY}:1:{RAIN}", f"{KEY}:1:{FINA}", f"{KEY}:5:{RAIN}"]
L.execute("SAVE.visionList[1].synchroPoints:Add(RAIN, 4195)")
assert f"{KEY}:9" in L.eval("M.RanksReached(9, false)").values()
assert f"{KEY}:9" not in L.eval(f"M.RanksReached({CUTOFF}, false)").values()
assert len(L.eval(f"M.RanksReached(9, false, {AMELIA})")) == 3 and len(L.eval(f"M.RanksReached(9, false, {TRONN})")) == 0
print("mastery rank gate ok")

# ---- usage
L = runtime()
assert command(L, "what").startswith("Usage: ffrap_awake")
print("usage ok")

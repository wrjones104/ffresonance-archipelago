"""Checks in the skills menu (round 231, IDEAS.md idea 81): skill_checks.lua against fake widgets.

The fakes follow the dump. SetCommandIdList makes an entry per command id and picks the first, and
BP_OnFocused writes the picked id in the view model. The skills on the right change only when the new
command's differ from the last one's, and only then does SetActionIdList turn the switcher's page."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths  # noqa: E402

from lupa import lua54  # noqa: E402

SCRIPTS = str(paths.SCRIPTS).replace("\\", "/")
RAIN, FINA, LID = 1001, 1003, 1004
SKILLS, CLIVE, LIMIT, SUMMON, CHECKS = 1, 130, 10, 6, 914
FIRE = 220010
CUTOFF, RAIN_LEVEL = 40, 16
NO_SKILLS_PAGE, SKILLS_PAGE, CHECKS_PAGE = 0, 1, 2
PLAIN, DIM = 1, 0.45

FAKES = r"""
function Text(s) return { ToString = function() return s end } end
FText, FName = Text, function(s) return s end
objects, marks, logged, registered, made = {}, {}, {}, {}, 0
function Widget(name, t)
    t = t or {}
    made = made + 1
    t.name, t.path, t.opacity, t.children = name, name .. "#" .. made, 1, t.children or {}
    objects[t.path] = t
    function t:GetFName() return Text(self.name) end
    function t:SetRenderOpacity(v) self.opacity = v end
    function t:SetRenderScale(s) self.scale = s.X end
    function t:SetRenderTransformPivot() end
    function t:SetWidthOverride(w) self.width = w end
    function t:GetChildrenCount() return #self.children end
    function t:GetChildAt(i) return self.children[i + 1] end
    function t:ClearChildren() self.children = {} end
    function t:RemoveFromParent()
        for i, c in ipairs(self.parent.children) do if c == self then table.remove(self.parent.children, i) return end end
    end
    function t:AddChild(w)
        table.insert(self.children, w)
        w.parent = self
        return { SetPadding = function() end, SetVerticalAlignment = function() end }
    end
    t.AddChildToHorizontalBox, t.AddChildToVerticalBox = t.AddChild, t.AddChild
    return t
end
function StaticConstructObject(class, tree, name) assert(not G.inScriptHook and tree) return Widget(name) end
function RegisterHook(path, fn) registered[path:match(":(.+)$")] = fn end
function Entry()
    local base = Widget("Base", { CPP_WBP_GameplayTagBrush_57 = Widget("Brush"), Text_Name = Widget("Text_Name") })
    function base.Text_Name:SetText(t) self.text = t:ToString() end
    local button = Widget("Button", { WBP_ActionEntryBase = base, NamedSlot_Icon_55 = Widget("IconSlot"), WidgetTree = {} })
    return Widget("Entry", { button = button, GetPathButton = function(self) return self.button end })
end
function call(name, self, argument)
    if registered[name] then registered[name]({ get = function() return self end }, argument and { get = function() return argument end }) end
end
skillsOf = {}      -- the skills the picked command lists
function Menu(unit, commands)
    local vm = { UnitId = unit, CommandId = 0, CommandIdList = commands, ActionIdList = {} }
    local switcher = Widget("WidgetSwitcher_0", { active = 0, children = { Widget("NoItem"), Widget("PathMenu") } })
    function switcher:SetActiveWidgetIndex(i) self.active = i end
    function switcher:GetActiveWidgetIndex() return self.active end
    local list = Widget("CategoryList", { VM_UnitSkillPanel = vm, shown = true })
    local layout = { WBP_UnitSkillPanel_ActionList = Widget("ActionList", { WidgetSwitcher_0 = switcher, WidgetTree = {} }) }
    function list:GetOuter() return { GetOuter = function() return layout end } end
    function list:IsVisible() return self.shown end
    function list:SetCommandIdList(ids)
        while #self.children < #ids do self:AddChild(Entry()) end
        while #self.children > #ids do table.remove(self.children) end
        for i, id in ipairs(ids) do
            local button = self.children[i].button
            button.SkillId = id
            button.WBP_ActionEntryBase.Text_Name.text = commandRows[id] and commandRows[id].Name:ToString() or "command " .. id
        end
        self:Pick(1)
        call("SetCommandIdList", self, ids)
    end
    function list:Pick(i)
        local before, id = table.concat(vm.ActionIdList, ","), self.children[i].button.SkillId
        vm.CommandId, vm.ActionIdList = id, skillsOf[id] or {}
        if table.concat(vm.ActionIdList, ",") ~= before then switcher.active = #vm.ActionIdList > 0 and 1 or 0 end
        call("BP_OnFocused", self)
    end
    list.switcher = switcher
    return list
end
function row(id, name) return { ID = id, Name = Text(name), Description = Text("Description") } end
commandRows = { [1] = row(1, "Skills"), [914] = row(914, "[TEMP]Dummy") }
levels, slots, scouts = {}, {}, {}
G = {
    Alive = function(o) return o ~= nil end,
    Int = function(v) if type(v) == "number" then return v end return nil end,
    PathOf = function(o) return o.path end,
    LoadedObject = function(path) return objects[path] or path:find("^/") and { path = path } or nil end,
    LoadObject = function(path) assert(not G.inScriptHook) return { path = path } end,
    LoadTexture = function(path) assert(not G.inScriptHook) return { path = path } end,
    TableFamily = function(root)
        assert(root.path:find("DT_CommandSkillData"))
        return { { ForEachRow = function(_, fn) for _, r in pairs(commandRows) do fn("row", r) end end } }
    end,
    NewImage = function(texture, tree, name) assert(tree) return Widget(name, { texture = texture.path }) end,
    IconLine = function(tree, name, texture, size, text, span, look)
        return Widget(name, { icon = texture and texture.path, text = text, flags = span and span.flags, size = look.size })
    end,
    UnitLevel = function(unit) return levels[unit] end,
    LEVELUP = { slots = function(unit, cutoff) slotCutoff = cutoff return slots[unit] or {} end },
}
info = { cutoff = 40, scout = function(key) return scouts[key] end }
M = require("skill_checks")
M.setup({ G = G, log = function(t) logged[#logged + 1] = t end, mark = function(s) marks[#marks + 1] = s end,
          info = function() return info end, logo = "logo" })
-- What the left list shows: "name" or "name+icon", with "(no icon)" when the game's own is hidden.
function Entries(list)
    local out = {}
    for i, entry in ipairs(list.children) do
        local base, icon = entry.button.WBP_ActionEntryBase, entry.button.NamedSlot_Icon_55.children[1]
        out[i] = base.Text_Name.text .. (icon and "+" .. icon.texture or "") .. (base.CPP_WBP_GameplayTagBrush_57.opacity == 0 and " (no icon)" or "")
    end
    return out
end
function Rows(list)
    local out, page = {}, list.switcher.children[3]
    for i, r in ipairs(page.children) do
        local check = r.children[2]
        out[i] = { r.children[1].children[1].text, check.icon, check.text, check.flags or -1, r.opacity, check.size }
    end
    return out
end
"""


def runtime():
    L = lua54.LuaRuntime(unpack_returned_tuples=True)
    L.execute(f'package.path = "{SCRIPTS}/?.lua;" .. package.path')
    L.execute(FAKES)
    g = L.globals()
    g.levels[RAIN] = RAIN_LEVEL
    g.skillsOf[SKILLS] = L.table(FIRE)
    g.slots[RAIN] = L.table(*(L.table(key=f"skill:1001:{n}", s=L.table(level=level)) for n, level in ((1, 1), (2, 3), (3, 34))))
    g.scouts["skill:1001:1"] = L.table(show="Rat-4's Roll of Toilet Paper", text="Roll of Toilet Paper", flags=0)
    g.scouts["skill:1001:3"] = L.table(show="Sleep Trap", text="Sleep Trap", flags=4)
    assert list(g.M.Register().values()) == ["BP_OnFocused", "SetCommandIdList"]
    assert list(g.M.Register().values()) == [], "registered once"
    return L, g


def menu(L, g, unit, *commands):
    opened = g.Menu(unit, L.table(*commands))
    opened.SetCommandIdList(opened, L.table(*commands))
    return opened


def lua_list(table):
    return list(table.values())


NAMES = ["Skills", f"command {CLIVE}", f"command {LIMIT}"]

L, g = runtime()
rain = menu(L, g, RAIN, SKILLS, CLIVE, LIMIT)
assert lua_list(g.Entries(rain)) == NAMES, "the hook makes nothing itself"
assert g.M.Tick() == "1001: 3 checks, 2 reached, 2 scouted"
assert lua_list(g.Entries(rain)) == NAMES + ["Checks+logo (no icon)"]
assert g.commandRows[CHECKS].Description.ToString() == "See what each level's check holds."
assert g.commandRows[SKILLS].Name.ToString() == "Skills"
assert g.slotCutoff == CUTOFF
assert [lua_list(row) for row in lua_list(g.Rows(rain))] == [
    ["Lv.1", "logo", "Rat-4's Roll of Toilet Paper", 0, PLAIN, 24],
    ["Lv.3", "logo", "Not scouted yet", -1, PLAIN, 24],
    ["Lv.34", "logo", "Sleep Trap", 4, DIM, 24]]
assert g.M.Tick() is None and len(rain.children) == 4, "its own SetCommandIdList does not add another"
print("entry and page: ok")

rain.Pick(rain, 4)
assert rain.switcher.active == CHECKS_PAGE, "turned at once, before the next tick"
g.M.Tick()
assert rain.switcher.active == CHECKS_PAGE
rain.Pick(rain, 1)
assert rain.switcher.active == SKILLS_PAGE
rain.Pick(rain, 4)
rain.Pick(rain, 3)
assert rain.switcher.active == NO_SKILLS_PAGE, "no skills after no skills: the game does not turn the page"
print("turning the page: ok")

# The game turns the page after the hook: the next tick turns it back
rain.Pick(rain, 4)
rain.switcher.active = NO_SKILLS_PAGE
g.M.Tick()
assert rain.switcher.active == CHECKS_PAGE
rain.shown = False
g.M.Tick()
assert g.M.open is None, "the menu closed"
print("late page: ok")

# The same menu for Fina, with Summon where Checks was, then for Lid, who has no checks
rain.shown = True
g.slots[FINA] = L.table(*(L.table(key=f"skill:1003:{n}", s=L.table(level=n)) for n in range(1, 31)))
g.scouts["skill:1003:1"] = L.table(show="X" * 80, text="X" * 80, flags=1)
g.levels[FINA] = 99
FINA_COMMANDS = (SKILLS, CLIVE, LIMIT, SUMMON)
rain.VM_UnitSkillPanel.UnitId, rain.VM_UnitSkillPanel.CommandIdList = FINA, L.table(*FINA_COMMANDS)
rain.SetCommandIdList(rain, L.table(*FINA_COMMANDS))
assert g.M.Tick() == "1003: 30 checks, 30 reached, 1 scouted"
assert lua_list(g.Entries(rain)) == NAMES + [f"command {SUMMON}", "Checks+logo (no icon)"]
assert rain.switcher.GetChildrenCount(rain.switcher) == 3, "one page, the new member's"
assert g.Rows(rain)[1][6] == 12, "a long name is smaller"
assert rain.switcher.children[3].scale == 0.5, "more rows than fit"
rain.VM_UnitSkillPanel.UnitId, rain.VM_UnitSkillPanel.CommandIdList = LID, L.table(SKILLS, LIMIT, CLIVE, SUMMON, SUMMON)
rain.SetCommandIdList(rain, L.table(SKILLS, LIMIT, CLIVE, SUMMON, SUMMON))
assert g.M.Tick() is None
assert lua_list(g.Entries(rain))[4] == f"command {SUMMON}", "the entry is the game's again"
assert rain.switcher.GetChildrenCount(rain.switcher) == 2
print("another member: ok")

# Not the seed's save, or skills not shuffled: the menu is the game's
L, g = runtime()
g.info = None
plain = menu(L, g, RAIN, SKILLS, LIMIT)
assert g.M.Tick() is None and len(plain.children) == 2 and lua_list(g.logged) == []
print("off: ok")

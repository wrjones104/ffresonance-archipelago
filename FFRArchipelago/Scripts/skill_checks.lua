-- skill_checks.lua: a "Checks" entry in a member's skills menu (IDEAS.md idea 81, round 231).
--
-- With party skills shuffled, the only place that showed what a member's levels send was the battle
-- result's Level Up window. The skills menu (WBP_UnitSkillLayout) has two lists:
--   left   WBP_UnitSkillPanelCategoryList, an entry per command id: SetCommandIdList makes them, and
--          BP_OnFocused puts the picked one's id in the view model's CommandId
--   right  WBP_UnitSkillPanel_ActionList, a WidgetSwitcher with two pages, no skills and the skills.
--          SetActionIdList picks one of them, each time the command's skills change
-- The mod calls SetCommandIdList again with one more id, and adds a page of its own to the switcher.
-- The id is a command the game has and never uses, so no skill belongs to it.
--
-- A hook on a Blueprint function runs under UE4SS's Lua lock, so the hooks only note the list and turn
-- the page. The entry and the page are made on main.lua's fast tick.
--
-- main.lua gives the module (setup):
--   G          game.lua's table: G.Alive, G.Int, G.PathOf, G.LoadedObject, G.LoadObject, G.TableFamily,
--              G.IconLine, G.NewImage, G.LoadTexture, G.UnitLevel, G.LEVELUP.slots, G.inScriptHook
--   log(text), mark(step)   the log, and ap_trace.txt, which says where a crash was
--   info()     nil unless the save is the seed's and its party skills are shuffled, else
--              { cutoff =, scout = function(key) -> { show, text, flags } or nil }
--   logo       the path of the Archipelago logo's PNG

local M = {}

M.CLASS = "/Game/UI/Common/Info/Unit/Skill/Widget/WBP_UnitSkillPanelCategoryList.WBP_UnitSkillPanelCategoryList_C"
M.TABLE = "/Game/Datatable/Skill/DT_CommandSkillData.DT_CommandSkillData"
M.COMMAND = 914            -- "[TEMP]Dummy" in the game's table
M.NAME, M.HELP = "Checks", "See what each level's check holds."
M.PAGE = "FFRAP_Checks"
M.NO_SKILLS_PAGE, M.SKILLS_PAGE = 0, 1
M.LOOK = { size = 24, spacing = 4, shadow = 0.5, offset = { X = 2, Y = 1 }, justify = 0 }
M.ICON = 32
M.LEVEL_WIDTH = 90
M.GAP = 6
M.LONG = 40                -- characters that fit a row at full size; a longer name is drawn smaller
M.FITS = 15                -- rows that fit the window, which does not scroll
M.AHEAD_OPACITY = 0.45     -- a level not reached yet, as in the Level Up window
M.hooked = {}
M.pending = nil            -- the path of a left list the game just filled
M.open = nil               -- the path of the left list on Checks
M.logged = {}              -- a member's unit id -> the line last logged

local G, hooks = nil, nil
local made = 0

function M.setup(h)
    hooks = h
    G = h.G
end

local function New(class, tree, name)
    made = made + 1
    return StaticConstructObject(G.LoadedObject("/Script/UMG." .. class), tree, FName(name .. "_" .. made))
end

local function SkillsList(list)
    return list:GetOuter():GetOuter().WBP_UnitSkillPanel_ActionList
end

-- Our page of the switcher, and its index.
local function Page(switcher)
    for i = 0, switcher:GetChildrenCount() - 1 do
        local child = switcher:GetChildAt(i)
        if child:GetFName():ToString():find(M.PAGE, 1, true) == 1 then return child, i end
    end
end

-- Turns the switcher to our page when Checks is picked, and back when it is not: the game turns it
-- only when the picked command's skills differ from the last one's. Returns whether Checks is picked.
local function TurnPage(list)
    local switcher, panel = SkillsList(list).WidgetSwitcher_0, list.VM_UnitSkillPanel
    local page, index = Page(switcher)
    if not page then return false end
    local picked = G.Int(panel.CommandId) == M.COMMAND
    local shown = G.Int(switcher:GetActiveWidgetIndex()) == index
    if picked and not shown then
        switcher:SetActiveWidgetIndex(index)
    elseif shown and not picked then
        switcher:SetActiveWidgetIndex(#panel.ActionIdList > 0 and M.SKILLS_PAGE or M.NO_SKILLS_PAGE)
    end
    return picked
end

-- The entry's name, and the help shown while it is picked, come from the command's row.
local function WriteCommandRow()
    for _, commands in ipairs(G.TableFamily(G.LoadedObject(M.TABLE))) do
        commands:ForEachRow(function(_, row)
            if G.Int(row.ID) == M.COMMAND then
                row.Name = FText(M.NAME)
                row.Description = FText(M.HELP)
            end
        end)
    end
end

-- Our entry gets its name and the logo. The menu uses an entry again for another command, so the
-- others lose the logo.
local function DressEntries(list, logo)
    for i = 0, list:GetChildrenCount() - 1 do
        local entry = list:GetChildAt(i)
        local button = entry:GetPathButton()
        local base, slot = button.WBP_ActionEntryBase, button.NamedSlot_Icon_55
        local dressed = slot:GetChildrenCount() > 0
        if G.Int(button.SkillId) == M.COMMAND then
            base.Text_Name:SetText(FText(M.NAME))
            if logo and not dressed then
                slot:AddChild(G.NewImage(logo, button.WidgetTree, "FFRAP_ChecksIcon", M.ICON, M.ICON))
                base.CPP_WBP_GameplayTagBrush_57:SetRenderOpacity(0)
            end
        elseif dressed then
            slot:ClearChildren()
            base.CPP_WBP_GameplayTagBrush_57:SetRenderOpacity(1)
        end
    end
end

-- Makes the page anew: a row per check, dim until its level is reached. Returns how many are reached
-- and how many have a scout.
local function MakePage(skills, checks, level, info, logo)
    local tree, page = skills.WidgetTree, nil
    page = New("VerticalBox", tree, M.PAGE)
    local reached, scouted = 0, 0
    for _, check in ipairs(checks) do
        local span = info.scout(check.key)
        local text = span and span.show or "Not scouted yet"
        local look = {}
        for k, v in pairs(M.LOOK) do look[k] = v end
        local row, column = New("HorizontalBox", tree, "FFRAP_CheckRow"), New("SizeBox", tree, "FFRAP_CheckLevel")
        column:SetWidthOverride(M.LEVEL_WIDTH)
        column:AddChild(G.IconLine(tree, "FFRAP_CheckLevelText", nil, 0, "Lv." .. check.s.level, nil, look))
        row:AddChildToHorizontalBox(column):SetVerticalAlignment(2)
        if #text > M.LONG then look.size = math.floor(look.size * M.LONG / #text) end
        row:AddChildToHorizontalBox(G.IconLine(tree, "FFRAP_Check", logo, M.ICON, text, span, look)):SetVerticalAlignment(2)
        if check.s.level <= level then reached = reached + 1 else row:SetRenderOpacity(M.AHEAD_OPACITY) end
        if span then scouted = scouted + 1 end
        page:AddChildToVerticalBox(row):SetPadding({ Left = 0, Top = 0, Right = 0, Bottom = M.GAP })
    end
    local scale = math.min(1, M.FITS / #checks)
    page:SetRenderTransformPivot({ X = 0, Y = 0 })
    page:SetRenderScale({ X = scale, Y = scale })
    skills.WidgetSwitcher_0:AddChild(page)
    return reached, scouted
end

-- Adds Checks to a list the game just filled, for a member who has any. Returns a line for the log.
local function Fill(list)
    local info, panel = hooks.info(), list.VM_UnitSkillPanel
    local unit = G.Int(panel.UnitId)
    local checks = info and G.LEVELUP.slots(unit, info.cutoff) or {}
    local logo = #checks > 0 and G.LoadTexture(hooks.logo, list) or nil
    if #checks > 0 then
        local commands = {}
        for i = 1, #panel.CommandIdList do commands[i] = G.Int(panel.CommandIdList[i]) end
        commands[#commands + 1] = M.COMMAND
        hooks.mark("skill checks: command row")
        WriteCommandRow()
        hooks.mark("skill checks: SetCommandIdList")
        list:SetCommandIdList(commands)
    end
    hooks.mark("skill checks: entries")
    DressEntries(list, logo)
    hooks.mark("skill checks: page")
    local skills = SkillsList(list)
    local old = Page(skills.WidgetSwitcher_0)
    if old then old:RemoveFromParent() end
    if #checks == 0 then return nil end
    local reached, scouted = MakePage(skills, checks, G.UnitLevel(unit) or 0, info, logo)
    local line = string.format("%d: %d checks, %d reached, %d scouted", unit, #checks, reached, scouted)
    if M.logged[unit] == line then return nil end
    M.logged[unit] = line
    return line
end

-- On main.lua's fast tick. Returns a line for the log, or nil.
function M.Tick()
    local line
    if M.pending then
        local list = G.LoadedObject(M.pending)
        M.pending = nil
        if G.Alive(list) then line = Fill(list) end
    end
    if M.open then
        local path = M.open
        M.open = nil           -- a failed turn is not tried again each tick
        local list = G.LoadedObject(path)
        if G.Alive(list) and list:IsVisible() and TurnPage(list) then M.open = path end
    end
    return line
end

local function HasChecks(commands)
    for i = 1, #commands do
        if G.Int(commands[i]) == M.COMMAND then return true end
    end
    return false
end

M.HOOKS = {
    SetCommandIdList = function(list, commands)
        if hooks.info() and not HasChecks(commands:get()) then M.pending = G.PathOf(list) end
    end,
    BP_OnFocused = function(list)
        if TurnPage(list) then M.open = G.PathOf(list) end
    end,
}

-- Registers the hooks once each, loading the list's class. Run on a tick. Returns the names registered now.
function M.Register()
    local names = {}
    for name, run in pairs(M.HOOKS) do
        if not M.hooked[name] and G.LoadObject(M.CLASS) then
            M.hooked[name] = pcall(RegisterHook, M.CLASS .. ":" .. name, function(self, argument)
                hooks.mark("skill checks: " .. name)
                G.inScriptHook = true
                local ok, err = pcall(function() run(self:get(), argument) end)
                G.inScriptHook = false
                if not ok then hooks.log("skill checks: " .. name .. " failed: " .. tostring(err)) end
                hooks.mark("skill checks done")
            end)
            if M.hooked[name] then names[#names + 1] = name end
        end
    end
    table.sort(names)
    return names
end

return M

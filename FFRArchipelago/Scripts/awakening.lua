-- awakening.lua: Vision awakening for FFRArchipelago (IDEAS.md idea 28, step 3).
--
-- DT_VisionAwakeningMasteryData (row struct VISION_MASTERY_DATA) has four rows per Vision: Level 0
-- is the unawakened kit, Levels 1 to 3 are the awakenings bought at the moogle with Magicite. Each
-- row has `masteryPoint` (equal to Level in every shipped row) and eight `detailData` slots, each a
-- `parameterType` (eVisionMasteryParameterType: None 0, ActiveSkill 1, PassiveSkill 2) and a
-- `params` array whose first element is the skill. The save keeps each owned Vision's awakening as
-- `visionList[i].awakeningPoint`, and each member's Vision as `unitParameterList[i].equipVisionId`.
-- data/game/vision_awakening.tsv lists every row's skills.
--
-- Round 197 is the probe (`ffrap_awake`), off unless typed. It answers whether a row's skills
-- follow its `masteryPoint` (an item could then switch a level on by writing 0, or off by writing
-- 4), and whether a skill written into a slot works in battle (chaos mode). Writes go in place,
-- one field at a time (CLAUDE.md: never a Lua table over an array of structs), are kept with the
-- game's value, and are written again if the game loads the table again.
--
-- Round 198 (vanilla): `Reached` lists the awakenings the moogle gave, as check keys. Round 199:
-- with awakening shuffled, `Gate` clears the slots of each awakening row whose item has not arrived
-- (parameterType None) and puts the game's slots back once it has. `masteryPoint` stays the game's:
-- the moogle raises `awakeningPoint` to the next row's `masteryPoint`, and round 198's off value (4)
-- took a Vision from no stars to three with one Shard. So a level's skills need its item and the stars.
-- Round 200: a row with every slot empty is no awakening to the game. The moogle offered none past
-- it, and a Shard spent on it (the mod's IsVisionUpgrade answer keeps the screen open) saved no
-- star. So an un-received row keeps slot 1, holding a copy of the Vision's first unawakened active
-- skill (every Vision has one), and only the other slots are cleared.
-- Round 201 (chaos): `Gate` also takes the seed's deal and writes each row's dealt skills, the
-- unawakened row's too. Slot kinds stay, so an active always lands at level 0 for the stand-in.
-- Round 202 (the user): an item's skills sat locked until the moogle gave the stars too. A received
-- row now has `masteryPoint` 0, which switches it on with no stars (round 197). While the moogle's
-- screen is open every row has the game's `masteryPoint` again, so an awakening raises the stars
-- by one as in round 200: main.lua's fast tick watches the screen (M.SCREEN) and calls the gate.
-- Round 203 (the user): the stars on screen said different things in different menus. The game lights
-- the stars of every level whose `masteryPoint` is met, so a received level counted as awakened in
-- the menus and not at the moogle. `Stars` draws both facts on every star row instead: gold from the
-- save's `awakeningPoint`, and a small blue star on top for an awakening whose item has arrived.
-- Round 204: the star rows' grid holds a spacer between two stars, and the first one ended the loop, so
-- only star 1 was drawn. A card in a Vision list gives its star row a level and no Vision, so its Vision
-- is the card's. Every row now shows three stars, as the hidden ones read as a fault.
-- Round 205 is the probe for Mastery Ranks (`ffrap_mastery`), off unless typed. They sit in
-- DT_VisionSynchroMasteryData, with the same row struct: Level 0 to 9, five slots, and `masteryPoint`
-- is the MRP a rank needs. The save keeps MRP per Vision and member, in `visionList[i].synchroPoints`.
-- A Vision has one wearer at a time, so the shared rows could follow the wearer's items. Rank 0 has
-- no skills and five free slots, one for each rank with a skill (1, 3, 5, 7 and 9).
-- The probe (passed): a skill in rank 0 works with no MRP, a cleared rank is still reached, and a change
-- applies at once. Rank 9's Master Skill ("Spirit of Camille") reads the same rows with the Vision off.
-- Round 206: with Mastery Ranks shuffled, `GateRanks` clears the skill of every rank up to the seed's
-- cutoff and puts the received ones in rank 0, so an item works at any rank. With each member's items
-- their own, a Vision's rows follow its user (`RankUsers`). `RanksReached` gives the check keys.
-- Round 207: the Mastery Bonuses list shows each check and each skill not received yet, so each has a
-- slot of its own, a stat of +0 that gives nothing (NOTHING). mastery_list.lua draws those lines.
-- Round 209 (the user): in a Vision's skill list, the star row above each awakening's skills also shows
-- what that awakening's check holds, with the Archipelago logo, in the empty space beside the stars.
--
-- main.lua gives the module (setup):
--   G       game.lua's table: G.TableFamily, G.Int, G.SaveData, G.UnitEntry, G.Alive, G.Shown,
--           G.LoadTexture, G.NewImage, G.IconLine, G.ShrinkToFit
--   log(text), mark(step)   the log, and ap_trace.txt, which says where a crash was
--   star, logo              the paths of the blue star's and the Archipelago logo's PNG

local M = {}

M.TABLE = "/Game/Datatable/Item/Vision/DT_VisionAwakeningMasteryData.DT_VisionAwakeningMasteryData"
M.MASTERY = "/Game/Datatable/Item/Vision/DT_VisionSynchroMasteryData.DT_VisionSynchroMasteryData"
M.KINDS = { [0] = "-", [1] = "A", [2] = "P", [3] = "C", [4] = "M", [5] = "B" }
M.KIND_OF = { active = 1, passive = 2, master = 4, stat = 5, none = 0 }
M.NOTHING = 11                -- eUnitParameterType EquipCost: "AP+0", the stat of a +0 slot
M.HOLD_TICKS = 30             -- calls between writing the probe's values again with no reload seen
M.MEMBERS = { 1001, 1002, 1003, 1004, 1005, 1006, 1007, 1008 }
M.SCREEN = "WBP_VisionUpgradeLayout_C"   -- the moogle's awakening screen
M.moogle = false                         -- whether it was open at the last look
M.STARS = "WBP_VisionAwakeningLevel_C"   -- a row of three stars, the same widget in every menu
M.LIST = "WBP_VisionAwakeningMasterList_C"   -- a Vision's skills by awakening, a star row above each level
M.COST = "WBP_VisionUpGradeCost_C"       -- a card's price of the next awakening, at the moogle
M.MARK, M.MARK_SIZE = "FFRAP_Received", 40   -- our blue star's name, and the size the game draws a star
M.LIT, M.UNLIT, M.SHOWN = 4, 2, 3        -- ESlateVisibility: what the game gives a star on or off; ours
M.CHECK = "FFRAP_Awaken"                 -- our check line's name, with its Vision and level after it
M.CHECK_ICON, M.CHECK_DIM = 32, 0.5
M.CHECK_LOOK = { size = 20, spacing = 4, shadow = 0.5, offset = { X = 2, Y = 1 }, justify = 0 }
-- The row is 500 by 50: three stars take 130 on the left, and a thin line is drawn along the bottom.
M.CHECK_PADDING = { Left = 146, Top = 0, Right = 16, Bottom = 6 }

local G, hooks = nil, nil
-- Probe writes, in order: { table = path, row = name, vision =, level =, field = "masteryPoint"|"Level"|"slot",
-- slot =, kind =, value =, orig = (the game's value), origKind = }.
M.writes = {}
M.blank = nil                 -- a skill no Vision may teach (round 227: Libra, until its item is in), set by main.lua
M.gated = false               -- whether Gate wrote the seed's values, which another save must lose
M.slots = {}                  -- row name -> the game's slots, { { kind, skill }, ... }, read before Gate clears any
M.standIn = {}                -- vision -> the stand-in an un-received row keeps (the last Gate's)
M.ranksGated = false          -- as `gated`, for GateRanks
M.ranks = {}                  -- vision -> rank -> the game's { kind =, skill =, mrp = }, read before GateRanks clears any
M.noTexture = {}              -- the pictures that did not load: path -> true
M.masters = {}                -- Master Skill -> its Vision (Sephiroth's is not his id * 100, as the others are)
local calls, lastKey = 0, nil

local function log(text, label)
    if hooks and hooks.log then pcall(hooks.log, (label or "awakening") .. ": " .. text) end
end

function M.setup(h)
    hooks = h
    G = h and h.G
end

local function Tables(path)
    local ok, root = pcall(StaticFindObject, path or M.TABLE)
    if not (ok and root and root:IsValid()) then return {} end
    return G.TableFamily(root)
end

local function NameOf(name)
    if type(name) == "string" then return name end
    local ok, s = pcall(function() return name:ToString() end)
    return ok and s or tostring(name)
end

-- Calls fn(name, row) for each row of `dt` whose name is `rowName`, or whose ID and Level are
-- `vision` and `level` when no name is given.
local function EachRow(dt, vision, level, rowName, fn)
    pcall(function()
        dt:ForEachRow(function(name, row)
            local n = NameOf(name)
            if rowName and n == rowName or not rowName and G.Int(row.ID) == vision and G.Int(row.Level) == level then
                fn(n, row)
            end
        end)
    end)
end

local function SlotText(d)
    local kind, skill
    pcall(function() kind = G.Int(d.parameterType) end)
    pcall(function() skill = G.Int(d.params[1]) end)
    if kind == 0 or kind == nil then return "-" end
    return (M.KINDS[kind] or tostring(kind)) .. tostring(skill)
end

-- One row as text: "13017 L1 mp1: A414200 A220020 ... -".
function M.RowText(row)
    local parts = {}
    pcall(function()
        local list = row.detailData
        for i = 1, #list do parts[#parts + 1] = SlotText(list[i]) end
    end)
    return string.format("%s L%s mp%s: %s", tostring(G.Int(row.ID)), tostring(G.Int(row.Level)),
        tostring(G.Int(row.masteryPoint)), table.concat(parts, " "))
end

local function Owned(sd)
    local owned = {}
    pcall(function()
        local list = sd.visionList
        for i = 1, #list do owned[G.Int(list[i].ID)] = G.Int(list[i].awakeningPoint) end
    end)
    return owned
end

-- The save's owned Visions as { [id] = awakeningPoint }, and each member's Vision as
-- { [unit] = id }; nil with no save.
function M.SaveState()
    local sd = G.SaveData()
    if not sd then return nil end
    local owned, worn = Owned(sd), {}
    for _, unit in ipairs(M.MEMBERS) do
        local entry = G.UnitEntry(sd, unit)
        if entry then pcall(function() worn[unit] = G.Int(entry.equipVisionId) end) end
    end
    return owned, worn
end

-- Round 198: the awakenings the save's Visions have, as check keys ("awaken:13017:2").
function M.Reached()
    local sd = G.SaveData()
    if not sd then return {} end
    local keys = {}
    for id, point in pairs(Owned(sd)) do
        for level = 1, math.min(point or 0, 3) do keys[#keys + 1] = "awaken:" .. id .. ":" .. level end
    end
    table.sort(keys)
    return keys
end

-- Round 199: the gate. held = { [vision] = { [level] = true } }: each awakening row (Level 1 to 3)
-- of a level not held has its slots cleared, and a held one has the game's slots. With held nil,
-- every row gets the game's slots back, once, after the seed's. masteryPoint is put back to Level
-- (its value in every shipped row) in case round 198's build wrote it. Every row each call, as the
-- game can load the table again. Returns the slots and fields written.
local function GameSlots(name, row)
    if M.slots[name] then return M.slots[name] end
    local slots, any = {}, false
    for i = 1, #row.detailData do
        local d = row.detailData[i]
        slots[i] = { G.Int(d.parameterType) or 0, G.Int(d.params[1]) }
        any = any or slots[i][1] ~= 0
    end
    -- A row read with every slot empty was cleared before this was kept (a reloaded mod): wait for
    -- the game to load the table again rather than keep it empty.
    if any then M.slots[name] = slots end
    return M.slots[name]
end

local function KindOf(skill)
    return G.IsPassive(skill) and M.KIND_OF.passive or M.KIND_OF.active
end

-- Round 201 (chaos): the slots a row should have. The game's, or with a deal (deal[vision][level + 1],
-- the dealt skills in slot order) the dealt skill in each filled slot. Mixed chaos (round 212) deals an
-- active to a slot that held a passive, and the other way.
-- Round 227: M.blank leaves its slot and those after it move up, as the game's rows have no gap.
local function Wanted(game, dealt)
    if not dealt and not M.blank then return game end
    local slots, k = {}, 0
    for i, slot in ipairs(game) do
        slots[i] = slot
        if slot[1] ~= 0 and dealt and dealt[k + 1] then
            k = k + 1
            slots[i] = { KindOf(dealt[k]), dealt[k] }
        end
    end
    for i = #slots, 1, -1 do
        if slots[i][1] == M.KIND_OF.active and slots[i][2] == M.blank then
            table.remove(slots, i)
            slots[#slots + 1] = { M.KIND_OF.none }
        end
    end
    return slots
end

local function DealtRow(deal, vision, level)
    return deal and deal[vision] and deal[vision][level + 1]
end

-- Writes a slot's kind, and its skill unless it is cleared. Returns the fields written.
local function WriteSlot(d, kind, skill)
    local written = 0
    if G.Int(d.parameterType) ~= kind then
        d.parameterType = kind
        written = 1
    end
    if kind ~= 0 and G.Int(d.params[1]) ~= skill then
        d.params[1] = skill
        written = written + 1
    end
    return written
end

-- A Mastery Rank slot: a skill, whose second param is -1 in every shipped row, or a stat and its amount.
local function WriteRank(d, kind, value, amount)
    local written = WriteSlot(d, kind, value)
    if G.Int(d.params[2]) ~= amount then
        d.params[2] = amount
        written = written + 1
    end
    return written
end

-- held: see above. deal (chaos, round 201): { [vision] = { level 0 skills, level 1, 2, 3 } }; every
-- row, the unawakened one too, gets its dealt skills, and an un-received row's stand-in is the first
-- active of the Vision's dealt unawakened row. With held nil the deal is ignored. moogle (round 202):
-- the moogle's screen is open, so received rows keep the game's masteryPoint.
function M.Gate(held, deal, moogle)
    if not G or not held and not M.gated and not M.blank then return 0 end
    if not held then deal = nil end
    local written = 0
    for _, dt in ipairs(Tables()) do
        local standIn = {}
        pcall(function()
            dt:ForEachRow(function(name, row)
                local game = GameSlots(NameOf(name), row)
                if not game or G.Int(row.Level) ~= 0 then return end
                local vision = G.Int(row.ID)
                for _, slot in ipairs(Wanted(game, DealtRow(deal, vision, 0))) do
                    if slot[1] == M.KIND_OF.active then
                        standIn[vision] = slot[2]
                        return
                    end
                end
            end)
        end)
        M.standIn = standIn
        pcall(function()
            dt:ForEachRow(function(name, row)
                local level, vision = G.Int(row.Level), G.Int(row.ID)
                local game = GameSlots(NameOf(name), row)
                local received = held and (held[vision] or {})[level]
                local mastery = received and not moogle and 0 or level
                if level >= 1 and G.Int(row.masteryPoint) ~= mastery then
                    row.masteryPoint = mastery
                    written = written + 1
                end
                if not game then return end
                local on = level == 0 or not held or received
                for i, slot in ipairs(Wanted(game, DealtRow(deal, vision, level))) do
                    local kind, skill = slot[1], slot[2]
                    if not on then
                        kind, skill = 0, nil
                        if i == 1 and standIn[vision] then kind, skill = M.KIND_OF.active, standIn[vision] end
                    end
                    written = written + WriteSlot(row.detailData[i], kind, skill)
                end
            end)
        end)
    end
    M.gated = held ~= nil or M.blank ~= nil
    return written
end

-- Keeps what a Mastery Rank row gives in the game: its skill (slot 1) with the MRP it needs, and rank
-- 9's Master Skill. A skill already cleared (a reloaded mod) waits for the game to load the table again.
local function ReadRank(row)
    local vision, rank = G.Int(row.ID), G.Int(row.Level)
    local known = M.ranks[vision] or {}
    M.ranks[vision] = known
    if rank % 2 == 0 or known[rank] then return end
    for i = 1, #row.detailData do
        local kind, skill = G.Int(row.detailData[i].parameterType), G.Int(row.detailData[i].params[1])
        if i == 1 and (kind == M.KIND_OF.active or kind == M.KIND_OF.passive) then
            known[rank] = { kind = kind, skill = skill, mrp = G.Int(row.masteryPoint) }
        elseif kind == M.KIND_OF.master then
            M.masters[skill] = vision
        end
    end
end

-- What a Vision's rank item teaches, { kind =, skill = }: the skill dealt to the rank (chaos, round 211),
-- or with no deal the game's. deal = { [vision] = { [rank] = skill } }, ranks up to the cutoff.
function M.RankSkill(deal, vision, rank)
    local skill = deal and deal[vision] and deal[vision][rank]
    return skill and { kind = KindOf(skill), skill = skill } or M.ranks[vision][rank]
end

-- Round 206: who uses each Vision's ranks, { [vision] = unit }: its wearer, or with nobody wearing it
-- the first member with its Master Skill equipped. Returns nil with no save, and as a second value
-- what every member has on as text, which changes when a Vision or a Master Skill does.
function M.RankUsers()
    local sd = G.SaveData()
    if not sd then return nil end
    local worn, spirits, seen = {}, {}, {}
    pcall(function()
        local list = sd.unitParameterList
        for i = 1, #list do
            local unit, vision = G.Int(list[i].UnitId), G.Int(list[i].equipVisionId)
            if vision and vision > 0 then
                worn[vision] = unit
                seen[#seen + 1] = unit .. ":" .. vision
            end
            local equipped = list[i].equipSkillList
            for j = 1, #equipped do
                local of = M.masters[G.Int(equipped[j])]
                if of then
                    spirits[of] = spirits[of] or unit
                    seen[#seen + 1] = unit .. "*" .. of
                end
            end
        end
    end)
    for vision, unit in pairs(worn) do spirits[vision] = unit end
    return spirits, table.concat(seen, " ")
end

-- held = { [unit] = { [vision] = { [rank] = true } } }, unit 0 for items that work for anyone. users: nil
-- for those, else RankUsers' (each member's own items; a Vision nobody uses gives no skills). menu (round
-- 210): the member the ability menu is open on, whose items every Vision's rows have instead. The menu
-- lists what each owned Vision's rows give the member at their MRP, worn or not, and what they equip
-- stays in their own equipSkillList, which a battle reads without the rows. deal: see RankSkill. Each
-- rank up to the cutoff has a +0 stat in place of its skill, and a +0 stat in rank 0 until the skill is
-- there (mastery_list.lua draws both). With held nil, every row gets the game's skill back, once, after
-- the seed's. Ranks past the cutoff and the stat ranks are never written. Returns the fields written.
function M.GateRanks(held, cutoff, users, menu, deal)
    if not G or not held and not M.ranksGated then return 0 end
    local written = 0
    for _, dt in ipairs(Tables(M.MASTERY)) do
        pcall(function() dt:ForEachRow(function(_, row) ReadRank(row) end) end)
        pcall(function()
            dt:ForEachRow(function(_, row)
                local vision, rank = G.Int(row.ID), G.Int(row.Level)
                local known = M.ranks[vision] or {}
                if rank == 0 then
                    local unit = 0
                    if users then unit = menu or users[vision] end
                    local mine = held and unit and (held[unit] or {})[vision] or {}
                    for of in pairs(known) do
                        local d = row.detailData[(of + 1) // 2]
                        if not held or of > cutoff then
                            written = written + WriteRank(d, 0, nil, -1)
                        elseif mine[of] then
                            local taught = M.RankSkill(deal, vision, of)
                            written = written + WriteRank(d, taught.kind, taught.skill, -1)
                        else
                            written = written + WriteRank(d, M.KIND_OF.stat, M.NOTHING, 0)
                        end
                    end
                elseif known[rank] then
                    local own = known[rank]
                    if held and rank <= cutoff then
                        written = written + WriteRank(row.detailData[1], M.KIND_OF.stat, M.NOTHING, 0)
                    else
                        written = written + WriteRank(row.detailData[1], own.kind, own.skill, -1)
                    end
                end
            end)
        end)
    end
    M.ranksGated = held ~= nil
    return written
end

local function ClassOf(o)
    local ok, name = pcall(function() return o:GetClass():GetFName():ToString() end)
    return ok and name or nil
end

local function VisionIn(widget, field)
    local id
    pcall(function()
        local vm = widget[field]
        if G.Alive(vm) then id = G.Int(vm.VisionId) end
    end)
    return id and id > 0 and id or nil
end

-- The Vision a star row is for, and for a row above a level's skills that level. A row for the Vision
-- itself has the Vision's view model, or is in a widget that has it (a list's card). One in the skill
-- list has only the level the game set, and its Vision is the list's. Both are found through the widget
-- trees the row was made in.
local function StarRow(w)
    local vision = VisionIn(w, "CPP_VM_Vision")
    if vision then return vision, nil end
    local at = w
    for _ = 1, 16 do
        local ok, outer = pcall(function() return at:GetOuter() end)
        if not (ok and G.Alive(outer)) then return nil end
        at = outer
        vision = VisionIn(at, "CPP_VM_Vision")
        if ClassOf(at) == M.LIST then
            return VisionIn(at, "CPP_VM_VisionMasteryList") or vision, G.Int(w.Level) or 0
        elseif vision then
            return vision, nil
        end
    end
    return nil
end

local function SetVisible(widget, vis)
    if G.Int(widget:GetVisibility()) ~= vis then widget:SetVisibility(vis) end
end

-- Our blue star in a star's overlay, made when `texture` (a function) gives one; nil when it has none.
local function Mark(entry, texture)
    local tree = entry.WidgetTree
    local overlay = tree.RootWidget
    for i = 0, overlay:GetChildrenCount() - 1 do
        local child = overlay:GetChildAt(i)
        if NameOf(child:GetFName()):find(M.MARK, 1, true) == 1 then return child end
    end
    local tex = texture and texture()
    if not tex then return nil end
    local img = G.NewImage(tex, tree, M.MARK, M.MARK_SIZE, M.MARK_SIZE)
    local slot = img and overlay:AddChildToOverlay(img)
    if not slot then return nil end
    slot:SetHorizontalAlignment(2)
    slot:SetVerticalAlignment(2)
    return img
end

-- What a level's check holds, beside the stars of the row above its skills: lit once the Vision has that
-- awakening. `span` is nil for a level with no check. The line's name has its Vision and level, so a row
-- the game uses for another level gets a new one.
local function CheckLine(w, vision, level, span, lit, logo)
    local tree = w:GetOuter():GetOuter().WidgetTree
    local overlay = tree.RootWidget
    local name, line = string.format("%s_%d_%d_", M.CHECK, vision, level), nil
    for i = overlay:GetChildrenCount() - 1, 0, -1 do
        local child = overlay:GetChildAt(i)
        local childName = NameOf(child:GetFName())
        if span and childName:find(name, 1, true) == 1 then
            line = child
        elseif childName:find(M.CHECK, 1, true) == 1 then
            child:RemoveFromParent()
        end
    end
    if not span then return end
    if not line then
        hooks.mark("awakening: check line")
        M.linesMade = (M.linesMade or 0) + 1
        local row = G.IconLine(tree, M.CHECK .. "Row", logo(), M.CHECK_ICON, span.show, span, M.CHECK_LOOK)
        line = G.ShrinkToFit(tree, name .. M.linesMade, row)
        line:SetVisibility(M.SHOWN)
        local slot = overlay:AddChildToOverlay(line)
        if not (slot and slot:IsValid()) then error("no slot for the line") end
        slot:SetHorizontalAlignment(0)
        slot:SetVerticalAlignment(0)
        slot:SetPadding(M.CHECK_PADDING)
        hooks.mark("awakening: check line done")
    end
    local opacity = lit and 1 or M.CHECK_DIM
    if line:GetRenderOpacity() ~= opacity then line:SetRenderOpacity(opacity) end
end

-- Draws every star row on screen (round 203). heldNow: a function giving the received awakenings as
-- Gate takes them, called only when a row is on screen. scout(key) gives what a check holds, as
-- { show, text, flags }, or nil. The game sets its stars again as lists scroll and menus open, so this
-- runs on the fast tick and writes only what differs. A row above a level's skills marks that many
-- stars, leaves the rest gray, and has the level's check beside them. Returns the rows drawn.
function M.Stars(heldNow, scout)
    local ok, all = pcall(FindAllOf, M.STARS)
    if not ok or not all then return 0 end
    local held, owned, textures, drawn = nil, nil, {}, 0
    local function Texture(path, w)
        if M.noTexture[path] then return nil end
        if not textures[path] then
            local why
            textures[path], why = G.LoadTexture(path, w)
            if not textures[path] then
                M.noTexture[path] = true
                log("no picture: " .. tostring(why))
            end
        end
        return textures[path]
    end
    for _, w in ipairs(all) do
        local vision, level
        if G.Alive(w) and G.Shown(w) then vision, level = StarRow(w) end
        if vision then
            if not owned then
                owned = M.SaveState()
                if not owned then return 0 end
                held = heldNow()
            end
            local okRow, err = pcall(function()
                local grid = w.WBP_DirectionGridPanel.WidgetTree.RootWidget
                local star = 0
                for i = 0, grid:GetChildrenCount() - 1 do
                    local entry = grid:GetChildAt(i)
                    if G.Alive(entry.Image_Star) then   -- a spacer has none
                        star = star + 1
                        local inRow = not level or star <= level
                        local received = inRow and (held[vision] or {})[star] == true
                        SetVisible(entry.Image_Star, inRow and star <= (owned[vision] or 0) and M.LIT or M.UNLIT)
                        local mark = Mark(entry, received and function() return Texture(hooks.star, w) end)
                        if mark then SetVisible(mark, received and M.SHOWN or M.UNLIT) end
                    end
                end
            end)
            if okRow then
                drawn = drawn + 1
            elseif not M.rowFailed then
                M.rowFailed = true
                log("star row not drawn: " .. tostring(err))
            end
            if level and not M.lineFailed then
                local span = level >= 1 and scout("awaken:" .. vision .. ":" .. level) or nil
                local okLine, why = pcall(CheckLine, w, vision, level, span, level <= (owned[vision] or 0),
                    function() return Texture(hooks.logo, w) end)
                if not okLine then
                    M.lineFailed = true   -- a half-made line each 0.1 s would pile up
                    log("check line not drawn: " .. tostring(why))
                end
            end
        end
    end
    return drawn
end

-- The moogle's list is made before the fast tick puts the game's levels back, so its cards have the
-- price of an awakening past the received ones. The widget's own function reads it again (round 204).
function M.RefreshCosts()
    local ok, all = pcall(FindAllOf, M.COST)
    if not ok or not all then return 0 end
    local done = 0
    for _, w in ipairs(all) do
        if G.Alive(w) and G.Alive(w.CPP_VM_Vision) and pcall(function() w:SyncUpGradeCost() end) then done = done + 1 end
    end
    return done
end

-- Writes one probe value into a row; returns the game's value before it.
local function Apply(row, w)
    local before, beforeKind
    if w.field == "slot" then
        local d = row.detailData[w.slot]
        before, beforeKind = G.Int(d.params[1]), G.Int(d.parameterType)
        if w.kind and beforeKind ~= w.kind then d.parameterType = w.kind end
        if before ~= w.value then d.params[1] = w.value end
    else
        before = G.Int(row[w.field])
        if before ~= w.value then row[w.field] = w.value end
    end
    return before, beforeKind
end

-- Records and writes a probe value. Returns the rows written.
function M.Set(w)
    local written = 0
    for _, dt in ipairs(Tables(w.table)) do
        EachRow(dt, w.vision, w.level, nil, function(name, row)
            local ok, before, beforeKind = pcall(Apply, row, w)
            if not ok then
                log("write failed: " .. tostring(before))
                return
            end
            if not w.row then w.row, w.orig, w.origKind = name, before, beforeKind end
            written = written + 1
            log("now " .. M.RowText(row))
        end)
    end
    if w.row then table.insert(M.writes, w) end
    return written
end

-- Puts back every row the probe wrote in the table at `path`, last write first. Returns the values
-- put back.
function M.Reset(path)
    local back, kept = 0, {}
    for i = #M.writes, 1, -1 do
        local w = M.writes[i]
        if w.table == path then
            local undo = { field = w.field, slot = w.slot, value = w.orig, kind = w.origKind }
            for _, dt in ipairs(Tables(path)) do
                EachRow(dt, nil, nil, w.row, function(_, row)
                    if pcall(Apply, row, undo) then back = back + 1 end
                end)
            end
        else
            table.insert(kept, 1, w)
        end
    end
    M.writes = kept
    return back
end

-- Each tick: the probe's values again after the game loads the table again (a new address), or
-- every HOLD_TICKS calls.
function M.Tick()
    if not G or #M.writes == 0 then return 0 end
    calls = calls + 1
    local key = {}
    for _, path in ipairs({ M.TABLE, M.MASTERY }) do
        for _, dt in ipairs(Tables(path)) do
            local ok, addr = pcall(function() return dt:GetAddress() end)
            key[#key + 1] = ok and tostring(addr) or "?"
        end
    end
    key = table.concat(key, ",")
    if key == lastKey and calls % M.HOLD_TICKS ~= 0 then return 0 end
    if key ~= lastKey and lastKey ~= nil then log("table loaded again: writing the probe's values again") end
    lastKey = key
    local written = 0
    for _, w in ipairs(M.writes) do
        for _, dt in ipairs(Tables(w.table)) do
            EachRow(dt, nil, nil, w.row, function(_, row)
                if pcall(Apply, row, w) then written = written + 1 end
            end)
        end
    end
    return written
end

-- The MRP of each member with a Vision, as { [unit] = points }, from its `visionList` entry.
local function MasteryPoints(entry)
    local points = {}
    pcall(function()
        entry.synchroPoints:ForEach(function(unit, n) points[G.Int(unit:get())] = G.Int(n:get()) end)
    end)
    return points
end

-- Round 206: the ranks up to the cutoff the save's members have reached, as check keys: "rank:13033:5"
-- once any member has, or with `each` "rank:13033:5:1004" for each member who has. `only` is a Vision,
-- for its keys alone.
function M.RanksReached(cutoff, each, only)
    local sd = G.SaveData()
    if not sd then return {} end
    local keys, seen = {}, {}
    pcall(function()
        local list = sd.visionList
        for i = 1, #list do
            local vision = G.Int(list[i].ID)
            for unit, points in pairs((not only or only == vision) and MasteryPoints(list[i]) or {}) do
                for rank, own in pairs(M.ranks[vision] or {}) do
                    if rank <= cutoff and points >= own.mrp then
                        local key = "rank:" .. vision .. ":" .. rank .. (each and ":" .. unit or "")
                        if not seen[key] then keys[#keys + 1] = key end
                        seen[key] = true
                    end
                end
            end
        end
    end)
    table.sort(keys)
    return keys
end

-- Writes one member's MRP with a Vision into the save. Returns whether it reads back.
local function SetMasteryPoints(vision, unit, n)
    local done = false
    pcall(function()
        local list = G.SaveData().visionList
        for i = 1, #list do
            if G.Int(list[i].ID) == vision and MasteryPoints(list[i])[unit] then
                list[i].synchroPoints:Add(unit, n)
                done = MasteryPoints(list[i])[unit] == n
            end
        end
    end)
    return done
end

-- Round 225 (IDEAS.md idea 80), an MRP item: `n` MRP for each member with the Vision they
-- wear. Returns "1001: 13017 40 -> 140" for each, with "not written" for one that did not read back.
function M.AddMastery(n)
    local given = {}
    local _, worn = M.SaveState()
    for _, unit in ipairs(M.MEMBERS) do
        local vision = worn and worn[unit]
        if vision and vision > 0 then
            pcall(function()
                local list = G.SaveData().visionList
                for i = 1, #list do
                    if G.Int(list[i].ID) == vision then
                        local was = MasteryPoints(list[i])[unit] or 0
                        list[i].synchroPoints:Add(unit, was + n)
                        local now = MasteryPoints(list[i])[unit]
                        given[#given + 1] = string.format("%d: %d %d -> %s", unit, vision, was,
                            now == was + n and tostring(now) or "not written")
                    end
                end
            end)
        end
    end
    return given
end

-- `ffrap_awake` (round 197 probe), and `ffrap_mastery` (round 205) with `ranks` true, which takes the
-- same words for the Mastery Rank rows. Returns the line for the screen.
--   ffrap_awake [vision]                                 the save's Visions and the rows to the log
--   ffrap_awake mastery|level <vision> <level> <value>   a row's masteryPoint or Level
--   ffrap_awake skill <vision> <level> <slot> <skill> [active|passive|none]   one slot's skill
--   ffrap_awake point <vision> <n>                       the save's awakeningPoint for a Vision
--   ffrap_mastery point <vision> <unit> <n>              the save's MRP for a member with a Vision
--   ffrap_mastery add <n>                                n more MRP for each member with the Vision they wear
--   ffrap_awake reset                                    the game's rows back
function M.Command(p, ranks)
    local path, label = ranks and M.MASTERY or M.TABLE, ranks and "mastery" or "awakening"
    local what = p[1]
    local n = {}
    for i = 2, 6 do n[i] = tonumber(p[i]) end
    if (what == "mastery" or what == "level") and n[2] and n[3] and n[4] then
        local w = { table = path, vision = n[2], level = n[3], field = what == "mastery" and "masteryPoint" or "Level", value = n[4] }
        local rows = M.Set(w)
        return string.format("%s: %s of %d level %d = %d: %d rows", label, w.field, n[2], n[3], n[4], rows)
    elseif what == "skill" and n[2] and n[3] and n[4] and n[5] then
        local kind = p[6] and M.KIND_OF[p[6]] or nil
        if p[6] and not kind then return label .. ": kind is active, passive, master or none" end
        local w = { table = path, vision = n[2], level = n[3], field = "slot", slot = n[4], value = n[5], kind = kind }
        local rows = M.Set(w)
        return string.format("%s: %d level %d slot %d = %d: %d rows", label, n[2], n[3], n[4], n[5], rows)
    elseif what == "point" and ranks and n[2] and n[3] and n[4] then
        local done = SetMasteryPoints(n[2], n[3], n[4])
        return string.format("mastery: %d with %d = %d MRP: %s", n[3], n[2], n[4], done and "done" or "not owned")
    elseif what == "add" and ranks and n[2] then
        local given = M.AddMastery(n[2])
        for _, line in ipairs(given) do log(line, label) end
        return string.format("mastery: %d MRP for %d members", n[2], #given)
    elseif what == "point" and not ranks and n[2] and n[3] then
        local sd = G.SaveData()
        local done = false
        pcall(function()
            local list = sd.visionList
            for i = 1, #list do
                if G.Int(list[i].ID) == n[2] then
                    list[i].awakeningPoint = n[3]
                    done = G.Int(list[i].awakeningPoint) == n[3]
                end
            end
        end)
        return string.format("awakening: %d awakeningPoint = %d: %s", n[2], n[3], done and "done" or "not owned")
    elseif what == "reset" then
        return label .. ": " .. M.Reset(path) .. " values put back"
    elseif what ~= nil and not tonumber(what) then
        return "Usage: " .. (ranks and "ffrap_mastery" or "ffrap_awake")
            .. " [vision] | mastery|level <vision> <level> <value> | skill <vision> <level> <slot> <skill> [active|passive|master|none] | point <vision> "
            .. (ranks and "<unit> <n> | add <n>" or "<n>") .. " | reset"
    end
    local only = tonumber(what)
    local owned, worn = M.SaveState()
    if owned then
        local list = {}
        if ranks then
            local visions = G.SaveData().visionList
            for i = 1, #visions do
                for unit, n in pairs(MasteryPoints(visions[i])) do
                    if n and n > 0 then list[#list + 1] = G.Int(visions[i].ID) .. ":" .. unit .. "=" .. n end
                end
            end
        else
            for id, point in pairs(owned) do list[#list + 1] = id .. "=" .. tostring(point) end
        end
        table.sort(list)
        log("owned (" .. (ranks and "MRP by member" or "awakeningPoint") .. "): " .. table.concat(list, ", "), label)
        local members = {}
        for _, unit in ipairs(M.MEMBERS) do
            if worn[unit] then members[#members + 1] = unit .. ":" .. tostring(worn[unit]) end
        end
        log("equipped: " .. table.concat(members, ", "), label)
    else
        log("no save loaded", label)
    end
    local rows = 0
    local tables = Tables(path)
    if tables[1] then
        tables[1]:ForEachRow(function(_, row)
            local id = G.Int(row.ID)
            if only and id == only or not only and owned and owned[id] then
                log(M.RowText(row), label)
                rows = rows + 1
            end
        end)
    end
    log(#tables .. " tables, " .. #M.writes .. " probe writes held", label)
    return label .. ": " .. rows .. " rows to the log"
end

return M

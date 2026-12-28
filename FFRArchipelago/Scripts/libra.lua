-- libra.lua: Librasanity (IDEAS.md idea 30). Round 225 is its probe, ffrap_libra.
--
-- The save has one record per unit in `unitList` (558 of them): SaveId, which is the unit's ID for
-- every enemy of a random battle, IsAnalyzed (scanned with Libra), defeatNum and analyzedElments.
-- A scan check would be a read of IsAnalyzed. The probe asks:
--   - when the game writes IsAnalyzed: at the cast, at a win, or also after an escape or a lost
--     battle. FFR Bestiary's notes say a story fight that ends in a scene never reaches the save.
--   - what a pass over all the records costs.
--   - whether any member can use Libra once it is on their skill list.
--   - whether the game shows an enemy as scanned when the mod writes IsAnalyzed.
--
-- main.lua gives the module these hooks: G (game.lua), log(text).

local M = {}

M.LIBRA = 210220
M.MEMBERS = { 1001, 1002, 1003, 1004, 1005, 1006, 1007, 1008 }
M.LINES = 12                  -- changes logged in one tick; a loaded save can change hundreds
M.watching = false

local G, log
local last = {}               -- unit -> { scanned =, beaten = } at the last look
local names = {}              -- unit -> the name it had in a battle
local inBattle = false
local passes, passMs = 0, 0

function M.setup(hooks)
    G, log = hooks.G, function(text) hooks.log("libra: " .. text) end
end

-- Every unit's record, as unit -> { scanned =, beaten = }, and how many there are; nil with no save.
local function Records()
    local sd = G.SaveData()
    if not sd then return nil end
    local records, count = {}, 0
    local t0 = os.clock()
    local list = sd.unitList
    for i = 1, #list do
        local r = list[i]
        records[G.Int(r.SaveId)] = { scanned = r.IsAnalyzed == true, beaten = G.Int(r.defeatNum) }
        count = count + 1
    end
    passes, passMs = passes + 1, passMs + (os.clock() - t0) * 1000
    return records, count
end

-- The unit IDs of the battle's enemies, or nil off a battle.
local function BattleEnemies()
    local party, enemies = G.BattleSides()
    if not party then return nil end
    local ids = {}
    for _, e in ipairs(enemies or {}) do
        local ok, id = pcall(function() return G.Int(e.param:GetUnitId()) end)
        if ok and id then
            ids[#ids + 1] = id
            names[id] = e.name
        end
    end
    return ids
end

local function Describe(id, record)
    return string.format("%s (%d) scanned %s, beaten %s", names[id] or "unit", id,
        record and tostring(record.scanned) or "no record", record and tostring(record.beaten) or "-")
end

local function DescribeAll(ids, records)
    local parts, seen = {}, {}
    for _, id in ipairs(ids) do
        if not seen[id] then parts[#parts + 1] = Describe(id, records[id]) end
        seen[id] = true
    end
    return table.concat(parts, "; ")
end

-- While the watch is on, logs each battle's start and end and each record that changed.
function M.Tick()
    if not M.watching then return end
    local records = Records()
    if not records then return end
    local enemies = BattleEnemies()
    if enemies and #enemies > 0 and not inBattle then
        inBattle = true
        log("battle: " .. DescribeAll(enemies, records))
    elseif not enemies and inBattle then
        inBattle = false
        log("battle over")
    end
    local changed = 0
    for id, now in pairs(records) do
        local was = last[id]
        if was and (was.scanned ~= now.scanned or was.beaten ~= now.beaten) then
            changed = changed + 1
            if changed <= M.LINES then
                log(string.format("%s: was %s, %s%s", Describe(id, now), tostring(was.scanned), tostring(was.beaten),
                    enemies and " (in a battle)" or " (off a battle)"))
            end
        end
    end
    if changed > M.LINES then log((changed - M.LINES) .. " more changed") end
    last = records
end

-- Writes IsAnalyzed for one unit, or for every unit with `only` nil. Returns the records changed.
local function Mark(only, scanned)
    local sd, changed = G.SaveData(), 0
    if not sd then return 0 end
    local list = sd.unitList
    for i = 1, #list do
        local r = list[i]
        if (not only or G.Int(r.SaveId) == only) and (r.IsAnalyzed == true) ~= scanned then
            r.IsAnalyzed = scanned
            if (list[i].IsAnalyzed == true) == scanned then changed = changed + 1 end
        end
    end
    return changed
end

-- ffrap_libra. Returns the line for the screen.
--   ffrap_libra                      the save's counts, who has Libra, and in a battle its enemies' records
--   ffrap_libra watch [off]          log every battle and every record that changes
--   ffrap_libra give|take [unit]     Libra on or off a member's skill list, or everyone's
--   ffrap_libra mark|unmark <unit|all>   writes IsAnalyzed (use a save you do not need)
function M.Command(p)
    local what, unit = p[1], tonumber(p[2])
    if what == "watch" then
        M.watching = p[2] ~= "off"
        last, inBattle = {}, false
        return "libra: watch " .. (M.watching and "on" or "off")
    elseif what == "give" or what == "take" then
        local done = {}
        for _, member in ipairs(unit and { unit } or M.MEMBERS) do
            if G.SetUnitSkill(member, M.LIBRA, what == "give") then done[#done + 1] = tostring(member) end
        end
        return "libra: " .. what .. ": " .. (#done > 0 and table.concat(done, ", ") or "no change")
    elseif (what == "mark" or what == "unmark") and (unit or p[2] == "all") then
        return "libra: " .. what .. ": " .. Mark(unit, what == "mark") .. " records changed"
    elseif what then
        return "Usage: ffrap_libra [watch [off] | give|take [unit] | mark|unmark <unit|all>]"
    end
    local records, count = Records()
    if not records then return "libra: no save loaded" end
    local scanned, beaten = 0, 0
    for _, r in pairs(records) do
        if r.scanned then scanned = scanned + 1 end
        if r.beaten > 0 then beaten = beaten + 1 end
    end
    local line = string.format("libra: %d records, %d scanned, %d beaten", count, scanned, beaten)
    log(string.format("%d records, %d scanned, %d beaten; %.1f ms a pass over %d passes", count, scanned, beaten,
        passMs / passes, passes))
    for _, member in ipairs(M.MEMBERS) do
        local lists = G.SkillLists(member)
        if lists then log(member .. " has Libra: " .. tostring(lists:find(tostring(M.LIBRA), 1, true) ~= nil)) end
    end
    local enemies = BattleEnemies()
    if enemies then log("this battle: " .. DescribeAll(enemies, records)) end
    return line
end

return M

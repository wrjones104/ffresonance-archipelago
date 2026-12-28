-- libra.lua: Librasanity (IDEAS.md idea 30). An enemy's scan with Libra is a check, scan:<unit>.
--
-- The save has one record per unit in `unitList` (558 of them). SaveId is the unit's ID, IsAnalyzed
-- says it was scanned with Libra, and analyzedElments has the elements whose weakness or resistance
-- the player knows. Round 225 (the user's play):
--   - The game writes IsAnalyzed as the battle ends, on a win and on an escape. A lost battle keeps
--     nothing, and loading an older save takes a scan back.
--   - A pass over all the records costs 2 ms, now and then 20. So the mod looks as the field comes
--     back, never every tick.
--   - IsAnalyzed alone shows an enemy's HP and details. Its weaknesses still read "?".
--
-- scans.lua (tools/gen_apworld_data.py) lists the enemies that are locations.
-- main.lua gives the module these hooks: G (game.lua), log(text).

local M = {}

M.LIBRA = 210220
M.MEMBERS = { 1001, 1002, 1003, 1004, 1005, 1006, 1007, 1008 }
M.SCANS = require("scans")
M.ELEMENTS = 8                -- eElement: fire 1, ice, wind, earth, thunder, water, light, dark 8

local G, log

function M.setup(hooks)
    G, log = hooks.G, function(text) hooks.log("libra: " .. text) end
end

-- Calls fn(unit, record) for each unit's record. False with no save.
local function EachRecord(fn)
    local sd = G.SaveData()
    if not sd then return false end
    local list = sd.unitList
    for i = 1, #list do
        local r = list[i]
        fn(G.Int(r.SaveId), r)
    end
    return true
end

-- Party members (1001 to 1016), espers (10451 on) and Visions (13017 on) have records too.
local function IsEnemy(unit)
    return unit and unit > 0 and (unit < 1001 or unit >= 2000 and unit < 10000)
end

-- The checks of the enemies the save has as scanned.
function M.Reached()
    local keys = {}
    EachRecord(function(unit, r)
        if M.SCANS[unit] and r.IsAnalyzed == true then keys[#keys + 1] = "scan:" .. unit end
    end)
    table.sort(keys)
    return keys
end

-- Libra on every member's skill list, those who have not joined yet too. Returns who learned it.
function M.Teach()
    local taught = {}
    for _, member in ipairs(M.MEMBERS) do
        if G.SetUnitSkill(member, M.LIBRA, true) then taught[#taught + 1] = tostring(member) end
    end
    return taught
end

-- Round 227: Libra off every member's skill list, while the seed's Libra item is not in. Returns who lost it.
function M.TakeAway()
    local lost = {}
    for _, member in ipairs(M.MEMBERS) do
        if G.SetUnitSkill(member, M.LIBRA, false) then lost[#lost + 1] = tostring(member) end
    end
    return lost
end

local function Known(r, element)
    local known = false
    r.analyzedElments:ForEach(function(k, v)
        if G.Int(k:get()) == element then known = v:get() == true end
    end)
    return known
end

-- Writes one enemy as scanned or not, or every enemy with `only` nil. Returns the records changed.
function M.Mark(only, scanned)
    local changed = 0
    EachRecord(function(unit, r)
        if not IsEnemy(unit) or only and unit ~= only then return end
        local wrote = false
        if (r.IsAnalyzed == true) ~= scanned then
            r.IsAnalyzed = scanned
            wrote = true
        end
        for element = 1, M.ELEMENTS do
            if Known(r, element) ~= scanned then
                r.analyzedElments:Add(element, scanned)
                wrote = true
            end
        end
        if wrote then changed = changed + 1 end
    end)
    return changed
end

-- The scan locations the save does not have yet, by the place each enemy is most common.
local function Left()
    local scanned, places, order = {}, {}, {}
    if not EachRecord(function(unit, r) scanned[unit] = r.IsAnalyzed == true end) then return nil end
    local left = 0
    for unit, scan in pairs(M.SCANS) do
        if not scanned[unit] then
            left = left + 1
            if not places[scan.where] then places[scan.where], order[#order + 1] = {}, scan.where end
            table.insert(places[scan.where], scan.name)
        end
    end
    table.sort(order)
    return left, places, order
end

-- ffrap_libra. Returns the line for the screen.
--   ffrap_libra                      how many scans are left; which, and who has Libra, to the log
--   ffrap_libra give|take [unit]     Libra on or off a member's skill list, or everyone's
--   ffrap_libra mark|unmark <unit|all>   an enemy scanned or not (use a save you do not need)
function M.Command(p)
    local what, unit = p[1], tonumber(p[2])
    if what == "give" or what == "take" then
        local done = {}
        for _, member in ipairs(unit and { unit } or M.MEMBERS) do
            if G.SetUnitSkill(member, M.LIBRA, what == "give") then done[#done + 1] = tostring(member) end
        end
        return "libra: " .. what .. ": " .. (#done > 0 and table.concat(done, ", ") or "no change")
    elseif (what == "mark" or what == "unmark") and (unit or p[2] == "all") then
        log(what .. " " .. p[2] .. ": writing IsAnalyzed and analyzedElments")
        return "libra: " .. what .. ": " .. M.Mark(unit, what == "mark") .. " enemies changed"
    elseif what then
        return "Usage: ffrap_libra [give|take [unit] | mark|unmark <unit|all>]"
    end
    local left, places, order = Left()
    if not left then return "libra: no save loaded" end
    for _, where in ipairs(order) do
        table.sort(places[where])
        log(where .. ": " .. table.concat(places[where], ", "))
    end
    for _, member in ipairs(M.MEMBERS) do
        local lists = G.SkillLists(member)
        if lists then log(member .. " has Libra: " .. tostring(lists:find(tostring(M.LIBRA), 1, true) ~= nil)) end
    end
    return "libra: " .. left .. " enemies left to scan (listed in the log)"
end

return M

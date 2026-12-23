-- music.lua: the music shuffle for FFRArchipelago (IDEAS.md idea 9), and the story music an open
-- world seed would miss (idea 77, round 219). A contributor built the shuffle in rounds 193 to 195
-- (PR #2); round 196 cut it down to the two fields those rounds found.
--
-- Settings, from the seed through the client (ap_in.txt); the last line of each counts:
--   cfg music <seed>              0: off. Any other number turns the shuffle on and seeds it.
--   cfg music_mode <track|area>   track (per_track): one remap for the whole game. area (every_area,
--                                 round 195): a new remap each time the player enters an area, so
--                                 going back and forth gives new music.
--
-- Two pools, each shuffled among its own cues, so a town never gets a battle theme:
--   map     DT_MapData's tables (row struct MAP_DATA): bgmList[].CueName. A map lists one or more
--           cues, each with its own Condition, which stays. 56 cues, event cues among them.
--   battle  DT_BattleGroup (BATTLE_GROUP_DATA): bgmCueName. 29 cues.
-- Both fields are StrProperty. Rows with no music ("" or None) are left alone.
--
-- The game reads a map's row when the map loads, so a change shows from the next map on. The game
-- can load a table again (CLAUDE.md, rows do not stay): a table at a new address is written again.
-- With the seed's own save only: any other save, or the title, gets the shipped values back.
--
-- The story music (M.STORY) is what a seed's save gets with the shuffle off:
--   map 3080, the Cave of Waters: Luka's song. The game plays it only before story 3040, and an open
--     world save starts at 8000.
--   group 9021, Leviathan: his own song. His group is the only one with isForceContinueBGM: the
--     field's music plays on into the fight, as the story starts his song in the scene before it.
--     That scene is gone, so the flag is off for a seed's save, with the shuffle on too.
--
-- main.lua gives the module (setup):
--   G     game.lua's table: G.MapDataTables, G.TableFamily, G.BATTLE_GROUP_TABLE, G.Int, G.ObjText,
--         G.CurrentMap
--   log(text)

local M = {}

M.seed = 0
M.mode = "track"              -- track: one remap per seed; area: a new roll each time an area is entered
M.visits = 0                  -- areas entered this game (every_area mode)
M.rolled = {}                 -- pools whose shuffle was logged

-- Round 194: a full pass read and wrote about 1000 values in 90 to 100 ms; run every 5 s, it was a
-- stutter. A pass runs only when something changed: a table loaded again (its address), a new roll
-- (every_area, on entering an area), the save changing, or every SAFETY_TICKS as a check (the shuffle
-- only: the story music is two rows). One pool a
-- call, so a new roll costs two short passes (about 20 ms each, round 195).
M.SAFETY_TICKS = 120          -- calls between checks with nothing changed (about a minute)
M.CHECK_TICKS = 10            -- calls between looks at the tables' addresses

local hooks = nil
local G = nil
local orig, wrote = {}, {}    -- place key -> its shipped value, and the value last written
local remaps = {}             -- pool name -> { sig = , map = { [cue] = cue } }
local applied = false         -- our music is in the tables (so going off must put them back)
local lastMap = nil
local calls = 0
local passState = { key = {}, roll = {}, mode = {}, at = {} }   -- per pool: what its last pass wrote

M.LEVIATHAN = 9021
M.LEVIATHAN_CUES = {
    full = "BGM_PP_VS_LEVIATHAN",      -- what the story's scene starts, at its chorus
    loop = "BGM_PP_VS_LEVIATHAN_B",    -- what his battle group names
}
M.STORY = {                   -- pool -> row ID -> { [shipped cue] = the cue a seed's save gets }
    map = { [3080] = { BGM_PP_DUNGEON_CAVE1 = "BGM_PP_RURUKA_INORINOUTA" } },
    battle = { [M.LEVIATHAN] = {} },   -- M.LeviathanCue
}

local mapTracks = {}          -- map id -> its music lines, from the last map pass
local loggedMap = nil         -- the map whose music was last logged

local function log(text)
    if hooks and hooks.log then pcall(hooks.log, "music: " .. text) end
end

function M.setup(h)
    hooks = h
    G = h and h.G
end

-- One `cfg` line. Returns true if the key was the music shuffle's.
function M.config(key, value)
    if key == "music_mode" then
        local mode = value == "area" and "area" or "track"
        if mode ~= M.mode then log("mode " .. (mode == "area" and "every_area" or "per_track")) end
        M.mode = mode
        return true
    end
    if key ~= "music" then return false end
    local seed = math.floor(tonumber(value) or 0)
    if seed ~= M.seed then log(seed ~= 0 and ("shuffle on, seed " .. seed) or "shuffle off") end
    M.seed = seed
    return true
end

-- Which of Leviathan's cues his fight plays: "full" or "loop". Returns the cue, or nil for another word.
function M.LeviathanCue(which)
    local cue = M.LEVIATHAN_CUES[which]
    if not cue then return nil end
    M.STORY.battle[M.LEVIATHAN][M.LEVIATHAN_CUES.loop] = cue
    passState.at.battle = nil
    return cue
end

-- A new session: its own cfg line follows, or the shuffle is off.
function M.reset()
    M.seed, M.mode, M.visits = 0, "track", 0
    remaps, M.rolled = {}, {}
end

-- ------------------------------------------------------------------------------- the random order

-- Park-Miller, so a seed gives the same order on every machine (Lua's math.random does not).
function M.Rng(seed)
    local x = math.floor(seed) % 2147483647
    if x <= 0 then x = x + 2147483646 end
    return function(n)
        x = (x * 48271) % 2147483647
        return (x % n) + 1
    end
end

-- A pool's name as a number, so each pool shuffles in its own order.
function M.Hash(text)
    local h = 5381
    for i = 1, #text do h = (h * 33 + text:byte(i)) % 2147483647 end
    return h
end

-- The remap of one pool: each cue to another cue of the same set.
function M.Remap(seed, pool, cues)
    local sorted = {}
    for _, v in ipairs(cues) do sorted[#sorted + 1] = v end
    table.sort(sorted)
    local shuffled = {}
    for i, v in ipairs(sorted) do shuffled[i] = v end
    local rnd = M.Rng((seed + M.Hash(pool)) % 2147483647)
    for i = #shuffled, 2, -1 do
        local j = rnd(i)
        shuffled[i], shuffled[j] = shuffled[j], shuffled[i]
    end
    local map = {}
    for i, v in ipairs(sorted) do map[v] = shuffled[i] end
    return map
end

-- -------------------------------------------------------------------------------- the tables

local function Find(path)
    local ok, o = pcall(StaticFindObject, path)
    if ok and o and o:IsValid() then return o end
    return nil
end

-- Every place a row holds a cue: { key = , parent = , index = }. UE4SS's arrays count from 1.
local function MapSlots(row)
    local out = {}
    local list = row.bgmList
    local n = 0
    pcall(function() n = list:GetArrayNum() end)
    for j = 1, n do
        out[j] = { key = "bgmList[" .. j .. "].CueName", parent = list[j], index = "CueName" }
    end
    return out
end

local function BattleSlots(row)
    return { { key = "bgmCueName", parent = row, index = "bgmCueName" } }
end

M.POOLS = {
    { name = "map", slots = MapSlots, tables = function() return G.MapDataTables() end },
    { name = "battle", slots = BattleSlots, tables = function()
        local root = Find(G.BATTLE_GROUP_TABLE)
        return root and G.TableFamily(root) or {}
    end },
}

local function Silent(cue)
    return cue == nil or cue == "" or cue == "None"
end

-- The tables' identities: a table loaded again is a new object at a new address.
local function TablesKey(tables)
    local keys = {}
    for _, dt in ipairs(tables) do
        local name, addr = "?", nil
        pcall(function() name = dt:GetFullName() end)
        pcall(function() addr = dt:GetAddress() end)
        keys[#keys + 1] = name .. "@" .. tostring(addr)
    end
    return table.concat(keys, ",")
end

-- Calls fn(rowKey, row) for each row of the tables; a row that fails to read is skipped.
local function EachRow(tables, fn)
    for _, dt in ipairs(tables) do
        local path = "?"
        pcall(function() path = dt:GetFullName() end)
        pcall(function()
            dt:ForEachRow(function(rowName, row)
                pcall(fn, path .. "|" .. G.ObjText(rowName), row)
            end)
        end)
    end
end

-- The seed of the current roll: the seed itself, or in every_area mode one per area entered.
function M.RollSeed()
    if M.mode ~= "area" then return M.seed end
    return (M.seed + M.visits * 7919) % 2147483647
end

-- Reads and writes one pool's cues. `mode`: "shuffle", "story" (the shuffle is off) or "off" (not the
-- seed's save). `tracks` (map pool only) collects each map's lines for the log. Returns the places
-- written.
local function Pass(pool, tables, mode, rollSeed, tracks)
    local shuffle, story = mode == "shuffle", mode == "story" and M.STORY[pool.name] or {}
    -- First the shipped cue of every place: a value we did not write is the game's.
    local seen = {}
    EachRow(tables, function(rkey, row)
        for _, slot in ipairs(pool.slots(row)) do
            local key = rkey .. "|" .. slot.key
            local now = G.ObjText(slot.parent[slot.index])
            if wrote[key] ~= now then orig[key] = now end
            if not Silent(orig[key]) then seen[orig[key]] = true end
        end
    end)
    local cues = {}
    for cue in pairs(seen) do cues[#cues + 1] = cue end
    table.sort(cues)
    -- The remap is kept while the roll and the set of cues stay the same.
    local sig = rollSeed .. ":" .. table.concat(cues, ",")
    if not remaps[pool.name] or remaps[pool.name].sig ~= sig then
        remaps[pool.name] = { sig = sig, map = M.Remap(rollSeed, pool.name, cues) }
        if shuffle and not M.rolled[pool.name] then
            M.rolled[pool.name] = true
            log(string.format("%s: %d tracks shuffled", pool.name, #cues))
        end
    end
    local remap = remaps[pool.name].map
    -- Then the shuffle or the story music, or the shipped cue back.
    local changed = 0
    EachRow(tables, function(rkey, row)
        local id = G.Int(row.ID)
        if pool.name == "battle" and id == M.LEVIATHAN and row.isForceContinueBGM ~= (mode == "off") then
            row.isForceContinueBGM = mode == "off"
            changed = changed + 1
        end
        local storyCues = story[id] or {}
        for _, slot in ipairs(pool.slots(row)) do
            local key = rkey .. "|" .. slot.key
            local o = orig[key]
            if o ~= nil then
                local want = (shuffle and not Silent(o)) and (remap[o] or o) or storyCues[o] or o
                if G.ObjText(slot.parent[slot.index]) ~= want then
                    local ok, err = pcall(function() slot.parent[slot.index] = want end)
                    if ok then
                        changed = changed + 1
                    elseif not wrote[key .. "!"] then
                        wrote[key .. "!"] = true
                        log("write failed, " .. key .. ": " .. tostring(err))
                    end
                end
                wrote[key] = want
                if tracks and id then
                    tracks[id] = tracks[id] or {}
                    local line = string.format("%s %s -> %s", slot.key, o, want)
                    if not tracks[id][line] then
                        tracks[id][line] = true
                        tracks[id][#tracks[id] + 1] = line
                    end
                end
            end
        end
    end)
    return changed
end

M.DONE = { shuffle = "shuffled", story = "story music written,", off = "put back" }

local function LogMap(map)
    if map == loggedMap or not mapTracks[map] then return end
    loggedMap = map
    log(string.format("map %s: %s", tostring(map), table.concat(mapTracks[map], ", ")))
end

-- `on`: the seed's own save is loaded. Called every main tick. Returns the places written.
function M.Tick(on)
    if not G then return 0 end
    calls = calls + 1
    local shuffle = on and M.seed ~= 0
    local mode = shuffle and "shuffle" or on and "story" or "off"
    if mode == "off" and not applied then return 0 end
    local okMap, map = pcall(G.CurrentMap)
    if okMap and map and map ~= lastMap then
        -- What this area plays: the roll made before the player came in.
        if shuffle then LogMap(map) end
        if lastMap ~= nil and shuffle and M.mode == "area" then
            M.visits = M.visits + 1
            log(string.format("area %s entered: new roll %d", tostring(map), M.visits))
        end
        lastMap = map
    end
    local rollSeed = M.RollSeed()
    local changed = 0
    for _, pool in ipairs(M.POOLS) do
        local n = pool.name
        local tables = nil
        local stale = passState.roll[n] ~= rollSeed or passState.mode[n] ~= mode
            or passState.at[n] == nil or shuffle and calls - passState.at[n] >= M.SAFETY_TICKS
        if not stale and calls % M.CHECK_TICKS == 0 then
            tables = pool.tables()
            stale = TablesKey(tables) ~= passState.key[n]
        end
        if stale then
            tables = tables or pool.tables()
            local tracks = n == "map" and {} or nil
            changed = Pass(pool, tables, mode, rollSeed, tracks)
            passState.key[n], passState.roll[n], passState.mode[n], passState.at[n] =
                TablesKey(tables), rollSeed, mode, calls
            if tracks then mapTracks = tracks end
            if changed > 0 then
                log(string.format("%s: %s %d music values", n, M.DONE[mode], changed))
            end
            break
        end
    end
    if lastMap and shuffle then LogMap(lastMap) end
    applied = mode ~= "off"
    for _, pool in ipairs(M.POOLS) do
        if passState.mode[pool.name] ~= mode then applied = true end
    end
    return changed
end

return M

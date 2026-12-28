-- cards.lua: which Archipelago game each save slot holds, for a line on the Load and Save
-- screens' slot cards (IDEAS.md idea 11, round 128). A record is kept with the save's timestamp,
-- so a slot saved over by another game, with the mod or without it, shows no line.
--
--   ap_saves.txt   one line per slot: slot <tab> save ticks <tab> session <tab> server <tab> player
--                  session is the client's seed:team:slot; server and player may be empty (a
--                  client older than round 128 did not send them).
--
-- Round 224 (the user, who plays on two computers): ap_saves.txt stays on one computer, so the same
-- records are also kept beside the game's saves, where Steam Cloud carries them. It takes only
-- `GameSaveData*.sav` from that folder, so the copy has such a name. The game finds its saves by
-- slot number, so it should never open this one.

local C = { paths = {}, slots = {} }
C.CLOUD_NAME = "GameSaveDataFFRAP.sav"

-- The copy Steam Cloud carries, or nil when the game was not started by Steam: Steam gives the
-- game the user's ID, which names the save folder.
function C.cloudPath()
    local appData, steamId = os.getenv("LOCALAPPDATA"), os.getenv("STEAMID")
    if not (appData and steamId) then return nil end
    return appData .. "/FFRS/Steam/" .. steamId .. "/" .. C.CLOUD_NAME
end

-- Adds a file's records. The two copies differ after play on another computer, and the later save
-- of a slot is the one the slot holds.
local function read(path)
    local f = io.open(path, "r")
    if not f then return end
    for line in f:lines() do
        local slot, ticks, session, server, player = line:match("^(%d+)\t(%d+)\t([^\t]*)\t([^\t]*)\t([^\t\r]*)")
        slot = tonumber(slot)
        local known = slot and C.slots[slot]
        if slot and not (known and tonumber(known.ticks) >= tonumber(ticks)) then
            C.slots[slot] = { ticks = ticks, session = session, server = server, player = player }
        end
    end
    f:close()
end

function C.load(path, cloudPath)
    C.paths, C.slots = { path, cloudPath }, {}
    for _, p in ipairs(C.paths) do read(p) end
end

local function write()
    local slots, lines = {}, {}
    for slot in pairs(C.slots) do slots[#slots + 1] = slot end
    table.sort(slots)
    for _, slot in ipairs(slots) do
        local r = C.slots[slot]
        lines[#lines + 1] = table.concat({ slot, r.ticks, r.session, r.server, r.player }, "\t") .. "\n"
    end
    for _, path in ipairs(C.paths) do
        local f = io.open(path, "w")
        if f then
            f:write(table.concat(lines))
            f:close()
        end
    end
end

-- The save in `slot` (timestamp `ticks`) holds this session's game. A server or player not given
-- keeps the slot's old one when the session is the same. Returns true when the record changed.
function C.set(slot, ticks, session, server, player)
    local old = C.slots[slot]
    local same = old and old.session == session
    local r = { ticks = tostring(ticks), session = session or "",
                server = server or (same and old.server) or "", player = player or (same and old.player) or "" }
    if old and old.ticks == r.ticks and old.session == r.session and old.server == r.server and old.player == r.player then
        return false
    end
    C.slots[slot] = r
    write()
    return true
end

-- The save in `slot` is another game's. Returns true when there was a record.
function C.clear(slot)
    if not C.slots[slot] then return false end
    C.slots[slot] = nil
    write()
    return true
end

-- The card's line for the save with the timestamp `ticks`, or nil. Round 128 in game: a card
-- knows its save's timestamp, which is all a record needs to match.
function C.line(ticks)
    local r
    for _, rec in pairs(C.slots) do
        if rec.ticks == tostring(ticks) then r = rec end
    end
    if not r then return nil end
    if r.player ~= "" and r.server ~= "" then return "Archipelago: " .. r.player .. " on " .. r.server end
    if r.player ~= "" then return "Archipelago: " .. r.player end
    return "Archipelago"
end

return C

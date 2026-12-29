-- bridge.lua: the file link between this mod and the Archipelago client.
--
-- UE4SS Lua can read and write files but has no sockets, so the mod and the client talk
-- through two append-only tab-separated text files in the mod folder.
--
--   ap_in.txt   client -> game
--     item <index> <kind> <id> <count> <label> [<flags> <name>]    kind: item | gil | vision | unit | flag | esper |
--                                                 skill (unit * 1000000 + skill) | progskill (unit) | token (unused in game) |
--                                                 libra (Libra for every member) | mrp (id: the MRP for each worn Vision) |
--                                                 trap (id: the skill an enemy casts, round 230)
--                                                 flags: the item's Archipelago classification (1 progression,
--                                                 2 useful, 4 trap); name: the item's name as the label shows it
--     msg  <text>                                 shown on screen, not stored
--     client <world version> <build>              the client that wrote the file
--     server <host:port>                          the server the client is connected to, for the save cards
--     player <name>                               the slot's name, for the save cards
--     cfg blank <0|1>                             chest blanking
--     cfg openworld <0|1>                         the open world start and continent locks
--     cfg party <unit,unit,...>                   the starting party, leader first
--     cfg shinies <0|1>                           shinies are locations: blank their rewards
--     cfg crystals <0|1>                          sanctum crystals are locations
--     cfg shards <0|1>                            Tablet Shard shinies are locations
--     cfg bosses <0|1>                            boss fights are locations
--     cfg chocobo <0|1>                           1: the open world save gets the Chocobo; 0: it is an item
--     cfg airship <0|1>                           1: start in the airship; 0: on foot with airship as an item (flag 1431)
--     cfg continent <name>                        the starting continent when starting on foot
--     cfg radar <0|1>                             the radar's 13 treasures are locations
--     cfg quests <0|1>                            side quests are locations: blank their rewards
--     cfg chloe <0|1>                             Chloe's weapon event (quest:100) is in the seed; not before v1.1.5
--     cfg umbra <0|1>                             Umbra (boss:9049) is in the seed; not before v1.1.6
--     cfg forge <0|1>                             Aileen's forge is locations: forge:1 to forge:8
--     cfg adamantite <0|1>                        the Adamantite chests are locations: blank them too
--     cfg keyitems <0|1>                          the key items are in the pool: the game's own copies are taken out
--     cfg partymembers <0|1>                      the party members are shuffled (for the welcome window)
--     cfg visions <0|1>                           the Visions are shuffled (for the welcome window)
--     cfg shops <0|1>                             every open shop slot is a location (round 138)
--     cfg restock <0|1>                           a bought slot sells its own item again (round 163)
--     cfg shopprices <shop:item=gil,...>          each slot's price; a slot not listed keeps its own
--     cfg startgil <gil>                          the new game's gil (round 165); none keeps the game's 1000
--     cfg finalboss <have> <need> ...             the tower lock: characters, visions, Crystal Fragments
--     cfg goal <kind> <shards> <shards needed>    the goal (final_boss | tablet_shards), for the Archipelago page
--     cfg checks <done> <total>                   the slot's locations checked, for the Archipelago page
--     cfg deathlink <0|1>                         DeathLink on or off (the last line counts)
--     cfg skills <0|1|2>                          party skills are shuffled (round 189, idea 28); 2: chaos
--     cfg skillcutoff <level>                     skills learned past this level are not shuffled
--     cfg skillitems <0|1>                        1: progressive skill items
--     cfg skilldeal <unit:slot=skill,...>         chaos (cfg skills 2): the skill dealt to each slot
--     cfg rankdeal <vision=rank:skill.rank:skill,...>   chaos (cfg ranks 2): each Vision's dealt rank skills
--     cfg librasanity <0|1>                       each enemy's scan is a location, scan:<unit> (round 226, idea 30)
--     cfg libra <0|1|2>                           who has Libra then: 0 everyone, 1 everyone once its item is in, 2 as in the game
--     cfg scanned <0|1>                           start with every enemy scanned
--     cfg music <seed>                            the music shuffle's seed (music.lua, round 193); none or 0: off
--     cfg music_mode <track|area>                 per_track, or every_area: a new roll each area entered (round 195)
--     scout <base64>                              what a location holds: key, item, player, flags, own
--
--   ap_alive.txt  client -> game, rewritten every few seconds while the client is connected to its slot
--     <unix time> <session>                       the time it was written, and the seed:team:slot
--
--   ap_out.txt  game -> client
--     hello <mod version> <protocol>              the mod started; protocol 3 has DeathLink
--     check <location key>                        e.g. chest:2031:7, boss:9079 (a battle group)
--     story <counter>                             the story counter changed
--     won <battle group>                          a victory that counts toward the goal (9056: final battle)
--     applied <index>                             item <index> was handled
--     death <sequence> <unix time> <cause>        DeathLink: the party was wiped out in a battle
--     where <map> <x> <y> <z>                     the player's map and position (whole units), on each map
--                                                 change and after a move of WHERE.step; the client puts it in
--                                                 data storage so a tracker can show the player's map (idea 47)
--     stars <vision>=<n>,...                       each owned Vision's stars (awakeningPoint 0 to 3), when they
--                                                 change; `-` for none. The client puts them in data storage (idea 47)
--
--   ap_death_in.txt  client -> game, one line, rewritten for each DeathLink received
--     <session> <sequence> <unix time> <source> <cause>
--
-- The client may rewrite ap_in.txt from the start (for example after it reconnects and the
-- server resends every item). A file shorter than what was already read, or one with a new
-- first line (a new session), is read again from the top; items are kept by index, so reading
-- one twice grants nothing twice.

local B = {}

-- Round 74: the mod's version changes once per release, so its build (an FNV-1a hash of its
-- scripts) tells test installs apart. Carriage returns are skipped: a CRLF and an LF copy match.
-- tests/mod/test_main.py checks it against a Python copy of the same hash.
B.SCRIPTS = { "main.lua", "game.lua", "bridge.lua", "field_items.lua", "quests.lua", "gifts.lua", "cards.lua", "shops.lua", "deathlink.lua", "skill_checks.lua", "skills.lua", "music.lua", "awakening.lua", "mastery_list.lua", "libra.lua", "scans.lua", "traps.lua" }

function B.build(dir)
    if B.buildId then return B.buildId end
    local h = 2166136261
    for _, name in ipairs(B.SCRIPTS) do
        local f = io.open(dir .. "Scripts/" .. name, "rb")
        if f then
            local text = f:read("a")
            f:close()
            for i = 1, #text do
                local c = text:byte(i)
                if c ~= 13 then h = ((h ~ c) * 16777619) & 0xffffffff end
            end
        end
    end
    B.buildId = string.format("%08x", h)
    return B.buildId
end

function B.init(dir)
    B.inPath = dir .. "ap_in.txt"
    B.outPath = dir .. "ap_out.txt"
    B.alivePath = dir .. "ap_alive.txt"
    B.offset = 0
end

-- Round 115: ap_in.txt stays after the client closes, so the last seed looked connected and the
-- title entry started its start. The client's heartbeat says it is connected now.
B.ALIVE_SECONDS = 10

-- The live client's session, or nil and why. `now` is os.time().
function B.readAlive(now)
    local f = io.open(B.alivePath, "r")
    if not f then return nil, "no ap_alive.txt: the client is not connected" end
    local line = f:read("l") or ""
    f:close()
    local t, session = line:match("^(%d+)\t(%S+)")
    if not t then return nil, "ap_alive.txt is empty or old" end
    local age = now - tonumber(t)
    if age > B.ALIVE_SECONDS then return nil, "the client was last heard " .. age .. " s ago" end
    return session
end

local function split(line)
    local fields = {}
    for field in (line .. "\t"):gmatch("(.-)\t") do
        fields[#fields + 1] = field
    end
    return fields
end
B.split = split

local B64 = {}
for i = 1, 64 do
    B64[("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"):byte(i)] = i - 1
end

function B.decodeBase64(s)
    local out = {}
    local buf, bits = 0, 0
    for i = 1, #s do
        local v = B64[s:byte(i)]
        if v then
            buf = (buf << 6) | v
            bits = bits + 6
            if bits >= 8 then
                bits = bits - 8
                out[#out + 1] = string.char((buf >> bits) & 0xff)
                buf = buf & ((1 << bits) - 1)
            end
        end
    end
    return table.concat(out)
end

-- New complete lines in ap_in.txt, each as a list of fields. A line still being written (no
-- newline yet) waits for the next call.
function B.readNew()
    local f = io.open(B.inPath, "rb")
    if not f then return {} end
    local size = f:seek("end")
    if size < B.offset then B.offset = 0 end
    -- The client resets the file for a new session with a new first line (the seed). Because the
    -- new file can already be longer than the old read offset, a changed first line resets reading
    -- from the top. Only a complete line with a trailing newline counts.
    f:seek("set", 0)
    local first = f:read("L")
    if first and first:sub(-1) == "\n" then
        first = first:gsub("\r?\n$", "")
        if B.first ~= nil and first ~= B.first then B.offset = 0 end
        B.first = first
    end
    f:seek("set", B.offset)
    local data = f:read("a") or ""
    f:close()
    local lastNewline = data:match(".*()\n")
    if not lastNewline then return {} end
    B.offset = B.offset + lastNewline
    local out = {}
    for line in data:sub(1, lastNewline):gmatch("([^\n]*)\n") do
        line = line:gsub("\r$", "")
        if line ~= "" then out[#out + 1] = split(line) end
    end
    return out
end

-- Appends one line to ap_out.txt. Tabs and newlines in a field would break the format, so they
-- become spaces.
function B.write(...)
    local fields = { ... }
    for i, v in ipairs(fields) do
        fields[i] = tostring(v):gsub("[\t\r\n]", " ")
    end
    local f = io.open(B.outPath, "a")
    if not f then return false end
    f:write(table.concat(fields, "\t"), "\n")
    f:close()
    return true
end

-- Every line already in ap_out.txt, so a restarted game knows what it already reported.
function B.readOut()
    local f = io.open(B.outPath, "rb")
    if not f then return {} end
    local data = f:read("a") or ""
    f:close()
    local out = {}
    for line in data:gmatch("([^\n]*)\n") do
        line = line:gsub("\r$", "")
        if line ~= "" then out[#out + 1] = split(line) end
    end
    return out
end

return B

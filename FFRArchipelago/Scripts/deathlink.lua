-- deathlink.lua: DeathLink for FFRArchipelago (bridge protocol 3).
--
-- Settings, from the seed through the client (ap_in.txt):
--   cfg deathlink <0|1>                      on or off; the last line counts (/deathlink can flip it)
--
-- A received DeathLink loses the current battle: every party member's HP goes to 0, and the game
-- ends the battle at the end of the turn with its game over and retry screen. It does something
-- only during a battle; one that arrives anywhere else is ignored. An HP-loss effect was tried and
-- dropped: the game restores HP from a copy UE4SS cannot reach, so a lowered HP came back on the
-- next action. Losing the battle works because the end-of-turn check reads the copy that is written.
-- One is sent when the whole party is knocked out in a battle (a single knock-out does not count),
-- at most once per battle, and none from a battle a received DeathLink made the party lose.
--
-- Files:
--   ap_out.txt        game -> client: death <sequence> <unix time> <cause>
--   ap_death_in.txt   client -> game, one line, rewritten for each DeathLink received:
--                     <session> <sequence> <unix time> <source> <cause>
--
-- main.lua gives the module these hooks (game.lua holds the battle ones):
--   session()        the linked save's seed:team:slot, or nil (the mod is paused)
--   write_out(...)   bridge.write: one ap_out.txt line from its fields
--   message(text)    on screen
--   log(text)
--   in_battle()      true during a battle
--   party()          the battle's party, { { name = , hp = , max = }, ... } in a fixed order, or nil
--   set_hp(i, hp)    party member i's battle HP; true if done
--   lose_battle()    optional: lose the battle at once; without it every member's HP goes to 0

local D = {}

local IN_FILE = "ap_death_in.txt"
local STALE_SECONDS = 60      -- a line older than this, seen first after loading, is not applied

local hooks = nil
local warnedHooks = false
D.on = false

local outSeq = 0              -- death lines written to this ap_out.txt
local lastSeq = nil           -- the highest sequence of ap_death_in.txt handled, nil before the first read
local battle = nil            -- { sent, linked, wiped, seen } while in a battle

local function log(text)
    if hooks and hooks.log then pcall(hooks.log, "deathlink: " .. text) end
end

local function message(text)
    if hooks and hooks.message then pcall(hooks.message, text) end
end

local function call(name, ...)
    local fn = hooks and hooks[name]
    if fn == nil then return nil end
    local ok, a = pcall(fn, ...)
    if not ok then
        log(name .. " failed: " .. tostring(a))
        return nil
    end
    return a
end

local function ready()
    if hooks and hooks.in_battle ~= nil and hooks.party ~= nil and hooks.set_hp ~= nil then return true end
    if not warnedHooks then
        warnedHooks = true
        log("on, but the battle hooks are missing; DeathLink does nothing")
    end
    return false
end

function D.setup(h)
    hooks = h
end

-- One `cfg` line from ap_in.txt. Returns true if the key was DeathLink's.
function D.config(key, value)
    if key == "deathlink" then
        local on = value == "1"
        if on ~= D.on then log(on and "on" or "off") end
        D.on = on
    else
        return false
    end
    return true
end

-- A new session: a new ap_out.txt numbers its deaths from 1, and no old DeathLink applies.
function D.reset()
    outSeq, lastSeq, battle = 0, nil, nil
end

function D.status()
    return string.format("DeathLink %s: a received one loses the battle, one is sent on a party wipe; %s",
        D.on and "on" or "off", battle and "in a battle" or "not in a battle")
end

-- -- sending ------------------------------------------------------------------------------------

local function send(cause)
    battle.sent = true
    outSeq = outSeq + 1
    call("write_out", "death", outSeq, os.time(), cause)
    log("sent: " .. cause)
end

-- A wipe, from the change since the last tick. The first look at a battle only learns whether
-- the party is down already.
local function watchParty(party)
    local alive = 0
    for _, m in ipairs(party) do
        if (tonumber(m.hp) or 0) > 0 then alive = alive + 1 end
    end
    local wiped = #party > 0 and alive == 0
    if battle.seen and wiped and not battle.wiped and not battle.sent and not battle.linked then
        send("The party was wiped out")
    end
    battle.wiped, battle.seen = wiped, true
end

-- -- receiving ----------------------------------------------------------------------------------

local function readIn()
    if not hooks or not hooks.folder then return nil end
    local f = io.open(hooks.folder .. IN_FILE, "r")
    if not f then return nil end
    local line = f:read("l")
    f:close()
    if not line or line == "" then return nil end
    line = line:gsub("\r$", "")
    local fields = {}
    for field in (line .. "\t"):gmatch("(.-)\t") do fields[#fields + 1] = field end
    return fields
end

-- The newest DeathLink for this session that was not handled yet, or nil.
local function newDeath()
    local f = readIn()
    if not f or #f < 4 then return nil end
    local session = call("session")
    if not session or f[1] ~= session then return nil end
    local seq = tonumber(f[2])
    if not seq or (lastSeq and seq <= lastSeq) then return nil end
    local first = lastSeq == nil
    lastSeq = seq
    if first and os.time() - (tonumber(f[3]) or 0) > STALE_SECONDS then return nil end
    return { source = f[4], cause = f[5] or "" }
end

local function apply(death, party)
    local from = "DeathLink from " .. death.source
    if not battle or not party then
        log("from " .. death.source .. ": ignored, not in a battle")
        message(from .. ": no effect outside a battle")
        return
    end
    battle.linked = true          -- this battle's loss is not sent on
    local done = call("lose_battle")
    if not done then
        done = true
        for i in ipairs(party) do
            if not call("set_hp", i, 0) then done = false end
        end
    end
    log("from " .. death.source .. ": " .. (done and "the battle is lost" or "could not end the battle"))
    message(from .. ": the battle is lost")
end

-- `ffrap_deathlink test`: a DeathLink from `source`, applied now as one from the client would be.
function D.receive(source)
    local party = nil
    if call("in_battle") then
        battle = battle or { sent = false, linked = false, wiped = false, seen = false }
        party = call("party")
        if party and #party == 0 then party = nil end
    end
    local ok, err = pcall(apply, { source = source or "the console", cause = "" }, party)
    if not ok then log("test failed: " .. tostring(err)) end
end

-- -- tick ---------------------------------------------------------------------------------------

-- Once per main tick, on the game thread, only with a linked save loaded.
function D.tick()
    if not D.on then
        battle = nil
        newDeath()                -- consumed, so it does not fire when DeathLink is turned on
        return
    end
    if not ready() then return end
    local party = nil
    if call("in_battle") then
        battle = battle or { sent = false, linked = false, wiped = false, seen = false }
        party = call("party")
        if party and #party > 0 then watchParty(party) else party = nil end
    else
        battle = nil
    end
    local death = newDeath()
    if death then apply(death, party) end
end

return D

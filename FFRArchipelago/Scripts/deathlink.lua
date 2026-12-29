-- deathlink.lua: DeathLink for FFRArchipelago (bridge protocol 3).
--
-- Settings, from the seed through the client (ap_in.txt); the last line of each counts:
--   cfg deathlink <0|1>                      on or off (/deathlink can flip it)
--   cfg deathlink_mode <death|doom|hp>       what a received one does (round 182); death by default
--   cfg deathlink_hp <1..99>                 the hp mode's share of max HP, in percent; 30 by default
--
-- A received DeathLink has an enemy cast one of the game's skills on the party (round 180, IDEAS.md
-- idea 41; the modes from round 182):
--   death   Execution: the party falls, and the battle is lost.
--   doom    Doom: each member falls after three of their own actions, unless the battle is won first.
--   hp      Knockdown: each member loses that share of max HP, and one with less is knocked out.
--           It goes in as the next enemy's own action (round 187): cast by the mod, the battle
--           gave the damage back (rounds 182 to 184). A battle that ends before any enemy acts
--           passes it on to the next battle.
-- When the party is all down after the strike (death at once, doom for the rest of the battle, hp
-- within GIVE_UP_TICKS of the cast), Defend is decided for the dead member whose command menu
-- comes up, and the battle runs its defeat check ("The party has fallen"). One received in a battle
-- applies at once; one received anywhere else (field, town, menu, scene) is held and applies when
-- the next battle starts. Setting the party's HP to 0 on the field was dropped: the next battle's
-- Retry starts it down again, and only Load gets out (round 172). Every joined member is lost with
-- the battle, so a reserve member is no way out. The game over menu of a battle a DeathLink lost
-- has Retry greyed out (round 181): Load or Return to Title, so the DeathLink costs what was done
-- since the last save.
-- One is sent when the whole party is knocked out in a battle (a single knock-out does not count),
-- at most once per battle, and none from a battle a received DeathLink ended. A Retry starts the
-- battle again with the party up, and counts as a new battle.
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
--   party()          the battle's party, { { name = , hp = , dead = }, ... } in a fixed order, or nil
--                    off a battle
--   strike(mode, pct) an enemy casts the mode's skill on the party: true and the caster's name, or
--                    false and why. In the hp mode it only arms the next enemy's turn
--   cast()           the hp mode: the enemy that took Knockdown as its action since the strike, or nil
--   defend()         Defend for the dead member whose menu is up: "decided", "wait: ..." or "no: ..."
--   lease(grey)      renewed each tick while a strike lasts: Retry greyed out on the game over menu
--                    with `grey`, and the hp mode's skill row kept; main.lua puts both back once a
--                    tick passes without a renewal. Returns a line for the log when something changed

local D = {}

local IN_FILE = "ap_death_in.txt"
local STALE_SECONDS = 60      -- a line older than this, seen first after loading, is not applied
-- In main ticks (about 0.5 s each).
local START_TICKS = 4         -- a held DeathLink waits this long into a battle, past its opening. Not in
                              -- the hp mode: it only arms an enemy's turn, and the first turn can come
                              -- about 2 s in, before this wait was over (round 228)
local SETTLE_TICKS = 3        -- the party all down this long before the first Defend: the menu is up
local RETRY_TICKS = 2         -- between Defend tries while the battle is not there yet
local GIVE_UP_TICKS = 40      -- after Execution, how long to wait for the party to fall and a menu to come up

local hooks = nil
local warnedHooks = false
D.on = false
D.mode = "death"
D.hp = 30
local MODES = {
    death = { skill = "Execution" },
    doom = { skill = "Doom" },
    hp = { skill = "Knockdown" },
}

local outSeq = 0              -- death lines written to this ap_out.txt
local lastSeq = nil           -- the highest sequence of ap_death_in.txt handled, nil before the first read
local battle = nil            -- { sent, linked, wiped, seen, ticks, kill } while in a battle
local held = nil              -- { source, cause }: a DeathLink waiting for a battle

local function log(text)
    if hooks and hooks.log then pcall(hooks.log, "deathlink: " .. text) end
end

local function message(text)
    if hooks and hooks.message then pcall(hooks.message, text) end
end

local function call(name, ...)
    local fn = hooks and hooks[name]
    if fn == nil then return nil end
    local ok, a, b = pcall(fn, ...)
    if not ok then
        log(name .. " failed: " .. tostring(a))
        return nil
    end
    return a, b
end

local function ready()
    if hooks and hooks.party ~= nil and hooks.strike ~= nil and hooks.defend ~= nil then return true end
    if not warnedHooks then
        warnedHooks = true
        log("on, but the battle hooks are missing; DeathLink does nothing")
    end
    return false
end

function D.setup(h)
    hooks = h
end

-- One `cfg` line from ap_in.txt (or `ffrap_deathlink mode`). Returns true if the key was DeathLink's.
function D.config(key, value)
    if key == "deathlink" then
        local on = value == "1"
        if on ~= D.on then log(on and "on" or "off") end
        D.on = on
    elseif key == "deathlink_mode" then
        local mode = MODES[value] and value or "death"
        if mode ~= D.mode then log("mode " .. mode) end
        D.mode = mode
    elseif key == "deathlink_hp" then
        local pct = math.max(1, math.min(99, math.floor(tonumber(value) or 30)))
        if pct ~= D.hp then log("HP loss " .. pct .. "%") end
        D.hp = pct
    else
        return false
    end
    return true
end

-- A new session: a new ap_out.txt numbers its deaths from 1, and no old DeathLink applies.
function D.reset()
    outSeq, lastSeq, battle, held = 0, nil, nil, nil
end

function D.status()
    local where = battle and "in a battle" or "not in a battle"
    if held then where = where .. "; one from " .. held.source .. " waits for the next battle" end
    local does = D.mode == "hp" and string.format("Knockdown for %d%% of max HP", D.hp) or MODES[D.mode].skill
    return string.format("DeathLink %s (%s): one is sent on a party wipe; %s", D.on and "on" or "off", does, where)
end

local function newBattle()
    return { sent = false, linked = false, wiped = false, seen = false, ticks = 0, kill = nil }
end

-- -- sending ------------------------------------------------------------------------------------

local function send(cause)
    battle.sent = true
    outSeq = outSeq + 1
    call("write_out", "death", outSeq, os.time(), cause)
    log("sent: " .. cause)
end

local function allDown(party)
    for _, m in ipairs(party) do
        if not m.dead and (tonumber(m.hp) or 0) > 0 then return false end
    end
    return #party > 0
end

-- The Knockdown that never came, put back for the next battle (one that ended, or a Retry).
local function passOn(why)
    local k = battle and battle.kill
    if k and k.mode == "hp" and not k.castAt and not held then
        held = k.from
        log(why .. ": Knockdown waits for the next battle")
    end
end

-- A wipe, from the change since the last tick. The first look at a battle only learns whether
-- the party is down already. A party up again after a wipe is a Retry: a new battle.
local function watchParty(party)
    local wiped = allDown(party)
    if battle.wiped and not wiped then
        log("the party is up again (a Retry): a new battle")
        passOn("a Retry before an enemy acted")
        battle = newBattle()
    end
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

-- Round 223 (the user): nothing on screen, so the enemy's cast is a surprise.
local function receive(death, party)
    if battle and battle.linked then
        log("from " .. death.source .. ": this battle has one already")
        return
    end
    held = death
    if party then
        log("from " .. death.source .. ": in a battle, applying")
    else
        log("from " .. death.source .. ": held for the next battle")
    end
end

local function livingHp(party)
    local hp = {}
    for _, m in ipairs(party) do
        if not m.dead then hp[m.name] = tonumber(m.hp) end
    end
    return hp
end

-- Step 1, once the battle is past its opening: the mode's skill. A party already down only marks
-- the battle as this DeathLink's; with no living enemy (a won battle) the DeathLink waits for the
-- next.
local function startKill(party)
    if allDown(party) then
        log("from " .. held.source .. ": the party is down already")
        battle.linked, held = true, nil
        return
    end
    local skill = MODES[D.mode].skill
    local ok, why = call("strike", D.mode, D.hp)
    if not ok then
        if battle.killWhy ~= why then log(skill .. " not cast yet: " .. tostring(why)) end
        battle.killWhy = why
        return
    end
    log("from " .. held.source .. ": " .. tostring(why) .. " casts " .. skill ..
        (D.mode == "hp" and (" for " .. D.hp .. "% of max HP") or ""))
    -- Until an enemy takes Knockdown, the battle is still the player's: a wipe of their own is sent.
    battle.linked = D.mode ~= "hp"
    battle.kill = { castAt = D.mode ~= "hp" and battle.ticks or nil, mode = D.mode, from = held,
                    before = livingHp(party), hit = {}, rose = {} }
    held = nil
end

-- The hp mode, each tick until an enemy takes Knockdown as its action: each living member's HP
-- (the HP before the hit), and the enemy once it has. HP lost before that is logged once: an enemy
-- may have acted without the swap (round 228's battle where no enemy took it).
local function waitForCast(party)
    local k = battle.kill
    -- The enemy is read first: the hit can land before this tick, so `before` stays last tick's.
    local by = call("cast")
    if not by then
        for _, m in ipairs(party) do
            local before, hp = k.before[m.name], tonumber(m.hp) or 0
            if before and hp < before and not k.missed then
                k.missed = true
                log(m.name .. " lost HP (" .. before .. " -> " .. hp .. ") with Knockdown still waiting")
            end
        end
        k.before = livingHp(party)
        return
    end
    k.castAt, battle.linked = battle.ticks, true
    log(tostring(by) .. " uses Knockdown as its action")
end

-- The hp mode, each tick after the cast: each member's hit, and its HP rising past that again, are
-- logged once. Rounds 182 to 184 saw the battle give the damage back a few seconds after a hit the
-- mod forced in; round 186's hit on an enemy's own turn stayed. The rise is still logged.
local function watchHits(party)
    local k = battle.kill
    for _, m in ipairs(party) do
        local before, hp, hit = k.before[m.name], tonumber(m.hp) or 0, k.hit[m.name]
        if not hit and before and not m.dead and hp > 0 and hp < before then
            k.hit[m.name] = hp
            log("Knockdown hit " .. m.name .. ": HP " .. before .. " -> " .. hp)
        elseif hit and hp > hit and not k.rose[m.name] then
            k.rose[m.name] = true
            log(m.name .. "'s HP rose again after the hit: " .. hit .. " -> " .. hp)
        end
    end
end

-- Step 2: once the party has been down a moment (the dead member's menu is up), Defend for it.
-- Defend is sent once: a second one while the defeat screen is up was never tried. When it cannot
-- be sent, the player picks any command on the dead member's menu and the battle ends the same way.
-- Doom waits for the party for the rest of the battle. An hp strike the party lives through gives
-- the battle back to the player: a later wipe is theirs, sent, with Retry.
local function finishKill(party)
    local k = battle.kill
    if k.done then return end
    if not allDown(party) then
        if k.mode == "doom" or battle.ticks - k.castAt <= GIVE_UP_TICKS then return end
        if k.mode == "hp" then
            log("the party lived through Knockdown: the battle is the player's again")
            battle.linked, battle.kill = false, nil
        else
            k.done = true
            log("Execution did not take: the party is up")
        end
        return
    end
    k.downAt = k.downAt or battle.ticks
    if battle.ticks - k.downAt > GIVE_UP_TICKS then
        k.done = true
        log("no Defend could be sent")
        if k.last ~= "wait: no command menu" then message("DeathLink: pick any command to end the battle") end
        return
    end
    if battle.ticks < (k.nextTry or (k.downAt + SETTLE_TICKS)) then return end
    local r = call("defend") or "no: the hook failed"
    if r ~= k.last then log("Defend: " .. tostring(r)) end
    k.last = r
    if r == "decided" then
        k.done = true
    elseif r:sub(1, 3) == "no:" then
        k.done = true
        message("DeathLink: pick any command to end the battle")
    else
        k.nextTry = battle.ticks + RETRY_TICKS
    end
end

-- Whether a DeathLink waits for a battle, or has the one going on (traps.lua waits for it).
function D.Busy()
    return held ~= nil or battle ~= nil and (battle.linked or battle.kill ~= nil)
end

-- `ffrap_deathlink test`: a DeathLink from `source`, handled as one from the client would be.
function D.receive(source)
    local party = call("party")
    if party and #party == 0 then party = nil end
    receive({ source = source or "the console", cause = "" }, party)
end

-- -- tick ---------------------------------------------------------------------------------------

-- Once per main tick, on the game thread, only with a linked save loaded.
function D.tick()
    if not D.on then
        battle, held = nil, nil
        newDeath()                -- consumed, so it does not fire when DeathLink is turned on
        return
    end
    if not ready() then return end
    local party = call("party")
    if party and #party == 0 then party = nil end
    if party then
        battle = battle or newBattle()
        battle.ticks = battle.ticks + 1
        -- Before the wipe watch: a Knockdown hit that wipes the party is the DeathLink's, not sent.
        if battle.kill and not battle.kill.castAt then waitForCast(party) end
        watchParty(party)
    else
        passOn("the battle ended before an enemy acted")
        battle = nil
    end
    local death = newDeath()
    if death then receive(death, party) end
    if not battle then return end
    if held and not battle.kill and (D.mode == "hp" or battle.ticks >= START_TICKS) then startKill(party) end
    if battle.kill then
        -- Retry is greyed out from the cast for death and doom; for hp only once the hit wiped the party.
        local changed = call("lease", battle.kill.mode ~= "hp" or (battle.kill.castAt ~= nil and allDown(party)))
        if changed then log(changed) end
        if battle.kill.castAt then
            if battle.kill.mode == "hp" then watchHits(party) end
            finishKill(party)
        end
    end
end

return D

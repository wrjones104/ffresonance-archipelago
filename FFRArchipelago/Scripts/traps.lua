-- traps.lua: trap items (IDEAS.md idea 20). A trap has an enemy cast one of the game's own skills on
-- the party, as a DeathLink does (deathlink.lua).
--
-- A trap waits for a battle, one trap a battle, and the rest wait their turn. Boss battles count too
-- (the user). While a DeathLink has the battle, or is about to, the trap waits.
-- Round 228: the probe, ffrap_trap. No item gives a trap yet, and the queue is not saved.
--
-- main.lua gives the module these hooks:
--   log(text)
--   party()                 the battle's party, or nil off a battle
--   busy()                  whether a DeathLink has the battle, or waits for one
--   cast(skill, prefix)     an enemy casts `skill` on the party, with `prefix` before its name in the
--                           battle's banner: true and the caster's name, or false and why
--   uncast()                the battle is over: no banner of ours is to come
--   statuses()              a line for each party member's ailments and stat changes

local M = {}

M.TRAPS = {
    { key = "badbreath", name = "Bad Breath", skill = 505020 },    -- half the time: poison, blind, silence or confusion
    { key = "slow", name = "Slow", skill = 230160 },
    { key = "poison", name = "Poison", skill = 225180 },
    { key = "blind", name = "Blind", skill = 235010 },             -- half the time, as the next two and Confusion
    { key = "silence", name = "Silence", skill = 235020 },
    { key = "sleep", name = "Sleep", skill = 235000 },
    { key = "confusion", name = "Confusion", skill = 235070 },
    { key = "berserk", name = "Berserk", skill = 235080 },
    { key = "debrave", name = "Debrave", skill = 235050 },
    { key = "defaith", name = "Defaith", skill = 235060 },
    { key = "deprotect", name = "Deprotect", skill = 235030 },
    { key = "deshell", name = "Deshell", skill = 235040 },
}
local BY_KEY = {}
for _, trap in ipairs(M.TRAPS) do BY_KEY[trap.key] = trap end

local START_TICKS = 4       -- past the battle's opening, as a held DeathLink (deathlink.lua)

local hooks
local queue = {}            -- { trap, sender, now }, the oldest first
local battle = nil          -- { ticks, cast, why, seen } while in a battle

function M.setup(h) hooks = h end

function M.reset() queue, battle = {}, nil end

-- One trap for the queue, from `sender` (nil: the player's own world). `now` lets it follow another in
-- the same battle (the probe). Returns whether there is such a trap.
function M.Receive(key, sender, now)
    local trap = BY_KEY[key]
    if not trap then return false end
    queue[#queue + 1] = { trap = trap, sender = sender, now = now }
    return true
end

local function castNext()
    local entry = queue[1]
    local prefix = entry.sender and ("Trap from " .. entry.sender .. ": ") or "Trap: "
    local ok, who = hooks.cast(entry.trap.skill, prefix)
    if not ok then
        if battle.why ~= who then hooks.log(entry.trap.name .. " not cast yet: " .. tostring(who)) end
        battle.why = who
        return
    end
    table.remove(queue, 1)
    battle.cast, battle.why = true, nil
    hooks.log(who .. " casts " .. entry.trap.name .. ", " .. #queue .. " waiting")
end

-- Once per main tick with the seed's save loaded, after DeathLink's.
function M.Tick()
    if not hooks.party() then
        if battle and battle.cast then hooks.uncast() end
        battle = nil
        return
    end
    battle = battle or { ticks = 0 }
    battle.ticks = battle.ticks + 1
    if battle.cast then
        local seen = table.concat(hooks.statuses(), "; ")
        if seen ~= battle.seen then hooks.log("statuses: " .. seen) end
        battle.seen = seen
    end
    if #queue > 0 and battle.ticks >= START_TICKS and (queue[1].now or not battle.cast) and not hooks.busy() then
        castNext()
    end
end

-- ffrap_trap: the traps' names and how many wait. `<name> [sender]`: that trap, in this battle or the
-- next one. `all`: one of each, for the next battles. `clear`: none waiting. Returns the line for the screen.
function M.Command(p)
    local what = tostring(p[1] or ""):lower()
    if what == "clear" then
        queue = {}
    elseif what == "all" then
        for _, trap in ipairs(M.TRAPS) do M.Receive(trap.key) end
    elseif what ~= "" and not M.Receive(what, p[2], true) then
        return "No trap " .. what
    elseif what == "" then
        local keys = {}
        for i, trap in ipairs(M.TRAPS) do keys[i] = trap.key end
        hooks.log("ffrap_trap <name> [sender] | all | clear: " .. table.concat(keys, ", "))
    end
    return "Traps waiting: " .. #queue
end

return M

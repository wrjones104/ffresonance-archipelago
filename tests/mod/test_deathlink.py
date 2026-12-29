"""DeathLink (rounds 180 to 182, IDEAS.md idea 41): deathlink.lua against fake battle hooks, and
game.lua's battle side against fake battle units, AIs, tables and a fake command handler.

Round 182: three modes. death casts Execution, doom casts Doom (the party falls later, or never if
the battle is won), hp casts Knockdown for the seed's percent (a party that lives through it gets
the battle back: a later wipe is the player's). Retry is greyed out from the cast for death and
doom, and for hp only when the hit wiped the party.

Round 183: Retry's row also gets Type None, as the menu ran a greyed-out Retry anyway. In the hp
mode each member's hit is logged, and its HP rising again after it (round 184: writing the field HP
did not stop the battle giving the damage back, so it was dropped).
Round 187: the hp mode's strike only arms the next enemy's turn (the swap), and the hit lands when
an enemy takes it. A battle that ends, or a Retry, before then passes the DeathLink on.

deathlink.lua: a wipe in a battle sends one death line (none for one member down, none from a battle
a received DeathLink lost; a Retry is a new battle). A DeathLink received in a battle has an enemy
cast Execution, then Defend is decided once the party has been down a moment; one received off a
battle waits for the next one. One from another seed, an old one from before loading, and one
received while DeathLink is off are not applied.

game.lua: the party is the units whose AI is CPP_BtlUnitAIFriendlies, and the first living enemy
casts Execution on all of them. Defend is written into the handler's own value one field at a time
(a whole array write crashed UE4SS, round 178) when it has one target: Attack and Escape become
Defend's shape, a Skill or an Item becomes Defend under the Skills command (round 180). With no
value, or any other shape, a new value gets Defend's data, target and key added (round 181)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths  # noqa: E402

import tempfile  # noqa: E402
import time  # noqa: E402

from lupa import lua54  # noqa: E402

SCRIPTS = str(paths.SCRIPTS).replace("\\", "/")
EXECUTION, DEFEND, ESCAPE = 503140, 400010, 400020
SKILL_CATEGORY, ITEM_CATEGORY, ITEM_CMD, POTION = 1, 2, 7, 1
JAKE_UID, RAIN_UID, GOBLIN_UID = 0, 1, 2
START, SETTLE, GIVE_UP = 4, 3, 40     # deathlink.lua's START_TICKS, SETTLE_TICKS and GIVE_UP_TICKS
DOOM, KNOCKDOWN = 500710, 571040
SKILL_TABLE = "/Game/Datatable/Skill/DT_SkillData.DT_SkillData"
RETRY_TABLE = "/Game/UI/Battle/Gameover/DT_Btl_Gameover_Command.DT_Btl_Gameover_Command"
RETRY_ITEM = 99999       # G.RETRY_LOCK.item: no item has it


# ---------------------------------------------------------------------------------- deathlink.lua

def fresh():
    folder = tempfile.mkdtemp(prefix="ffrap_dl_") + "/"
    L = lua54.LuaRuntime(unpack_returned_tuples=True)
    L.execute(f'package.path = "{SCRIPTS}/?.lua;" .. package.path')
    D = L.eval('(require("deathlink"))')
    w = {"battle": False, "party": [[100, 200], [80, 300], [60, 150]], "out": [], "msgs": [], "folder": folder,
         "seq": 0, "session": "S:0:1", "kills": 0, "kill": (True, "Goblin"), "defends": 0, "defend": [],
         "retries": 0, "strikes": [], "leases": [], "log": [], "caster": None}

    def party():
        if not w["battle"]:
            return None
        return L.table_from([L.table_from({"name": f"M{i + 1}", "hp": hp, "max": mx, "dead": hp <= 0})
                             for i, (hp, mx) in enumerate(w["party"])])

    def strike(mode, pct):
        w["kills"] += 1
        w["strikes"].append((mode, pct))
        ok, why = w["kill"]
        if ok and mode == "death":
            for m in w["party"]:
                m[0] = 0
        elif ok and mode == "hp":
            w["pct"] = pct
        return ok, why

    def cast():
        return w["caster"]

    def defend():
        w["defends"] += 1
        return w["defend"].pop(0) if w["defend"] else "decided"

    def lease(grey):
        w["retries"] += 1
        w["leases"].append(grey)

    D.setup(L.table_from({"folder": folder, "session": lambda: w["session"],
                          "write_out": lambda *f: w["out"].append(list(f)), "message": lambda t: w["msgs"].append(t),
                          "log": lambda t: w["log"].append(t), "party": party, "strike": strike,
                          "defend": defend, "lease": lease, "cast": cast}))
    D.config("deathlink", "1")
    return D, w


def received(w, session="S:0:1", age=0):
    w["seq"] += 1
    with open(w["folder"] + "ap_death_in.txt", "w", encoding="utf-8", newline="\n") as f:
        f.write(f"{session}\t{int(time.time() * 1000) + w['seq']}\t{int(time.time()) - age}\tFriend\tFriend fell\n")


def ticks(D, n=1):
    for _ in range(n):
        D.tick()


def hps(w):
    return [hp for hp, _ in w["party"]]


def in_battle(D, w, n=START):
    w["battle"] = True
    ticks(D, n)


def enemy_acts(w, name="Goblin"):
    """An enemy takes the hp mode's Knockdown as its action, and the hit lands."""
    w["caster"] = name
    for m in w["party"]:
        m[0] = max(0, m[0] - m[1] * w["pct"] // 100)


# received in a battle: Execution at once, Defend once the party has been down a moment, nothing sent
D, w = fresh()
in_battle(D, w)
received(w)
ticks(D)
assert w["kills"] == 1 and hps(w) == [0, 0, 0], (w["kills"], hps(w))
assert w["msgs"] == [], "round 223: nothing on screen gives it away"
ticks(D, SETTLE - 1)
assert w["defends"] == 0, "the dead member's menu needs a moment"
ticks(D, 2)
assert w["defends"] == 1, w["defends"]
ticks(D, 20)
assert w["defends"] == 1 and w["kills"] == 1 and w["out"] == [], (w["defends"], w["kills"], w["out"])
print("ok  in a battle: Execution, then one Defend, and the loss is not sent back")

# Retry stays greyed out for every tick of that battle, and is no longer renewed once it is gone
assert w["retries"] == 1 + SETTLE + 1 + 20, w["retries"]
w["battle"] = False
ticks(D, 3)
assert w["retries"] == 1 + SETTLE + 1 + 20, "not renewed off the battle"
w["battle"], w["party"] = True, [[10, 10], [10, 10]]
ticks(D, 5)
assert w["retries"] == 1 + SETTLE + 1 + 20, "nor in the next battle"
print("ok  Retry is greyed out while a DeathLink's battle lasts, and only then")

# received off a battle: held, then applied a few ticks into the next battle
D, w = fresh()
received(w)
ticks(D, 3)
assert w["kills"] == 0 and w["msgs"] == [], (w["kills"], w["msgs"])
assert "waits for the next battle" in D.status(), D.status()
w["battle"] = True
ticks(D, START - 1)
assert w["kills"] == 0, "the battle's opening first"
ticks(D)
assert w["kills"] == 1 and hps(w) == [0, 0, 0], (w["kills"], hps(w))
ticks(D, SETTLE + 1)
assert w["defends"] == 1 and w["out"] == [], (w["defends"], w["out"])
print("ok  off a battle: held, then applied in the next battle")

# Defend waits for the menu, and stops at the first answer that is not a wait
D, w = fresh()
in_battle(D, w)
w["defend"] = ["wait: no command menu", "wait: the menu's member (uid 1) is alive", "decided"]
received(w)
ticks(D, SETTLE + 12)
assert w["defends"] == 3, w["defends"]
D, w = fresh()
in_battle(D, w)
w["defend"] = ["no: no class CPP_BtlCmdDecideDelegateVal"]
received(w)
ticks(D, SETTLE + 12)
assert w["defends"] == 1 and any("pick any command" in m for m in w["msgs"]), (w["defends"], w["msgs"])
print("ok  Defend: waits for the menu; when it cannot be sent, the player is told to pick a command")

# no living enemy: the DeathLink stays held for the next battle
D, w = fresh()
w["kill"] = (False, "no living enemy")
in_battle(D, w)
received(w)
ticks(D, 3)
assert w["kills"] >= 1 and hps(w) == [100, 80, 60], (w["kills"], hps(w))
w["battle"] = False
ticks(D)
w["kill"] = (True, "Goblin")
in_battle(D, w, START + 1)
assert hps(w) == [0, 0, 0], hps(w)
print("ok  no living enemy: held for the next battle")

# a second DeathLink in a battle already lost is not held for the next one
D, w = fresh()
in_battle(D, w)
received(w)
ticks(D, SETTLE + 2)
received(w)
ticks(D)
w["battle"] = False
ticks(D)
w["party"] = [[10, 10], [10, 10]]
in_battle(D, w, START + 2)
assert w["kills"] == 1 and hps(w) == [10, 10], (w["kills"], hps(w))
print("ok  a second DeathLink in a lost battle is dropped")

# a wipe sends once; one member down sends nothing
D, w = fresh()
in_battle(D, w, 1)
w["party"][0][0] = 0
ticks(D)
assert w["out"] == [], w["out"]
for m in w["party"]:
    m[0] = 0
ticks(D, 4)
assert len(w["out"]) == 1 and w["out"][0][0] == "death" and w["out"][0][3] == "The party was wiped out", w["out"]
assert w["retries"] == 0, "the player's own wipe keeps Retry"

# the next battle sends again, with the next sequence number
w["battle"] = False
ticks(D)
w["party"] = [[10, 10], [10, 10]]
in_battle(D, w, 1)
for m in w["party"]:
    m[0] = 0
ticks(D)
assert len(w["out"]) == 2 and w["out"][1][1] == 2, w["out"]
print("ok  a wipe sends one death line per battle")

# a Retry (the party up again after a wipe) is a new battle: a DeathLink loss there, then a wipe of
# the player's own after the Retry, sends
D, w = fresh()
in_battle(D, w)
received(w)
ticks(D, SETTLE + 2)
w["party"] = [[50, 50], [40, 40]]
ticks(D, 2)
for m in w["party"]:
    m[0] = 0
ticks(D)
assert len(w["out"]) == 1 and w["kills"] == 1, (w["out"], w["kills"])
print("ok  a Retry is a new battle")

# a party already down when the battle is first seen is not a new wipe
D, w = fresh()
w["party"] = [[0, 10], [0, 10]]
in_battle(D, w, 3)
assert w["out"] == [], w["out"]

# another seed's DeathLink, and an old one from before loading, are not applied
D, w = fresh()
in_battle(D, w)
received(w, session="OTHER:0:1")
ticks(D, 2)
assert w["kills"] == 0, w["kills"]
D, w = fresh()
in_battle(D, w)
received(w, age=600)
ticks(D, 2)
assert w["kills"] == 0, w["kills"]

# off: nothing sent, and a DeathLink received meanwhile is not applied once it is on again
D, w = fresh()
D.config("deathlink", "0")
in_battle(D, w, 1)
received(w)
ticks(D)
for m in w["party"]:
    m[0] = 0
ticks(D)
D.config("deathlink", "1")
w["party"] = [[100, 200]]
ticks(D, START + 2)
assert w["out"] == [] and w["kills"] == 0, (w["out"], w["kills"])
print("ok  not applied: another seed's, an old one, and one received while off")

# the console test: in a battle it loses it, off a battle it waits; unknown cfg keys are not DeathLink's
D, w = fresh()
in_battle(D, w)
D.receive("a test")
ticks(D)
assert w["kills"] == 1, w["kills"]
D, w = fresh()
D.receive("a test")
assert "waits for the next battle" in D.status(), D.status()
assert not D.config("dleffect", "x")
assert "DeathLink on (Execution)" in D.status(), D.status()
print("ok  the console test, and unknown cfg keys")

# the modes: an unknown one is death; the HP loss is a whole percent from 1 to 99
D, w = fresh()
D.config("deathlink_mode", "doom")
assert D.mode == "doom" and "(Doom)" in D.status(), D.status()
D.config("deathlink_mode", "banana")
assert D.mode == "death"
for given, want in (("45", 45), ("0", 1), ("150", 99), ("x", 30), ("12.7", 12)):
    D.config("deathlink_hp", given)
    assert D.hp == want, (given, D.hp)
D.config("deathlink_mode", "hp")
assert "Knockdown for 12% of max HP" in D.status(), D.status()
print("ok  modes: death by default, HP loss kept from 1 to 99")

# doom: Doom is cast and the party stays up; Retry is greyed out from the cast for the rest of the
# battle, a second DeathLink is dropped, and the party falling later ends the battle with Defend
D, w = fresh()
D.config("deathlink_mode", "doom")
received(w)
ticks(D)
assert w["msgs"] == [], w["msgs"]
in_battle(D, w, START + 1)
assert w["strikes"] == [("doom", 30)] and hps(w) == [100, 80, 60], (w["strikes"], hps(w))
ticks(D, GIVE_UP + 10)
assert w["defends"] == 0 and all(w["leases"]) and len(w["leases"]) == GIVE_UP + 12, (w["defends"], len(w["leases"]))
received(w)
ticks(D, 2)
assert w["kills"] == 1, "one Doom a battle"
for m in w["party"]:
    m[0] = 0
ticks(D, SETTLE + 2)
assert w["defends"] == 1 and w["out"] == [], (w["defends"], w["out"])
print("ok  doom: cast once, Retry greyed out from the cast, Defend once the party falls, nothing sent")

# doom: a battle won before the countdown ends stops the lease; the next battle is the player's
D, w = fresh()
D.config("deathlink_mode", "doom")
in_battle(D, w)
received(w)
ticks(D, 5)
n = len(w["leases"])
w["battle"] = False
ticks(D, 3)
assert len(w["leases"]) == n, "no lease off the battle"
in_battle(D, w, 1)
for m in w["party"]:
    m[0] = 0
ticks(D)
assert len(w["out"]) == 1 and w["kills"] == 1, (w["out"], w["kills"])
print("ok  doom: won in time, the next battle's wipe is the player's own")

# hp: Knockdown at the seed's percent; the party lives, so Retry stays, and once the hit is past
# the battle is the player's again: a later wipe is sent
D, w = fresh()
D.config("deathlink_mode", "hp")
D.config("deathlink_hp", "45")
received(w)
ticks(D)
assert w["msgs"] == [], w["msgs"]
in_battle(D, w, START + 1)
assert w["strikes"] == [("hp", 45)] and hps(w) == [100, 80, 60], "armed: no hit before an enemy acts"
ticks(D, 3)
assert not any(w["leases"]), "Retry stays while armed"
enemy_acts(w)
ticks(D)
assert hps(w) == [10, 0, 0] and "deathlink: Goblin uses Knockdown as its action" in w["log"], w["log"]
hits = [t for t in w["log"] if "Knockdown hit" in t]
assert hits == ["deathlink: Knockdown hit M1: HP 100 -> 10"], "only the member still up, once: " + str(hits)
w["party"][0][0] = 100
ticks(D, 2)
assert w["log"].count("deathlink: M1's HP rose again after the hit: 10 -> 100") == 1, w["log"]
w["party"][0][0] = 10
ticks(D, GIVE_UP + 2)
assert not any(w["leases"]) and w["defends"] == 0, (w["leases"], w["defends"])
n = len(w["leases"])
ticks(D, 3)
assert len(w["leases"]) == n, "the lease ends with the strike"
w["party"][0][0] = 0
ticks(D)
assert len(w["out"]) == 1, "a wipe after the hit is the player's own: sent"
print("ok  hp: Knockdown at the seed's percent; lived through, the battle is the player's again")

# hp: a hit that wipes the party greys out Retry and ends the battle with Defend, nothing sent
D, w = fresh()
D.config("deathlink_mode", "hp")
w["party"] = [[20, 200], [10, 300]]
in_battle(D, w)
received(w)
ticks(D)
enemy_acts(w)
ticks(D, SETTLE + 2)
assert hps(w) == [0, 0] and w["defends"] == 1 and w["out"] == [], (hps(w), w["defends"], w["out"])
assert not any("Knockdown hit" in t for t in w["log"]), "no hit logged for a member knocked out"
assert w["leases"][0] is False and all(w["leases"][1:]), "greyed out from the first tick the party is seen down"
ticks(D, GIVE_UP + 5)
assert all(w["leases"][1:]) and w["out"] == [], "still this DeathLink's battle"
print("ok  hp: a hit that wipes the party ends the battle with Defend and no Retry")

# hp: a battle won before any enemy acts passes the DeathLink on, and the next battle arms again
D, w = fresh()
D.config("deathlink_mode", "hp")
in_battle(D, w)
received(w)
ticks(D, 2)
assert w["strikes"] == [("hp", 30)]
w["battle"] = False
ticks(D)
assert "deathlink: the battle ended before an enemy acted: Knockdown waits for the next battle" in w["log"], w["log"]
in_battle(D, w, START + 1)
assert len(w["strikes"]) == 2, "armed again in the next battle"
enemy_acts(w)
ticks(D)
assert hps(w) == [40, 0, 15], hps(w)
print("ok  hp: a battle won before an enemy acts passes the DeathLink on to the next")

# hp: one held from the field is armed on the battle's first tick, before any enemy's turn (round 228:
# the first enemy acted about 2 s in, as the wait for the opening ended)
D, w = fresh()
D.config("deathlink_mode", "hp")
received(w)
ticks(D)
in_battle(D, w, 1)
assert w["strikes"] == [("hp", 30)], w["strikes"]
w["party"][0][0] = 90
ticks(D, 2)
w["party"][0][0] = 85
ticks(D)
missed = [t for t in w["log"] if "Knockdown still waiting" in t]
assert missed == ["deathlink: M1 lost HP (100 -> 90) with Knockdown still waiting"], missed
enemy_acts(w)
ticks(D)
assert "deathlink: Goblin uses Knockdown as its action" in w["log"], w["log"]
print("ok  hp: armed on the battle's first tick, and HP lost before the hit is logged once")

# hp: a wipe of the player's own before an enemy acts is sent, keeps Retry, and the Retry rearms
D, w = fresh()
D.config("deathlink_mode", "hp")
in_battle(D, w)
received(w)
ticks(D, 2)
for m in w["party"]:
    m[0] = 0
ticks(D)
assert len(w["out"]) == 1 and not any(w["leases"]), (w["out"], w["leases"])
for m in w["party"]:
    m[0] = m[1]
ticks(D, START + 1)
assert any("a Retry before an enemy acted" in t for t in w["log"]) and len(w["strikes"]) == 2, w["log"]
print("ok  hp: the player's own wipe before an enemy acts is theirs; the Retry arms again")
print("deathlink.lua: ok")


# ---------------------------------------------------------------------------------- game.lua

L = lua54.LuaRuntime(unpack_returned_tuples=True)
L.execute(f'package.path = "{SCRIPTS}/?.lua;" .. package.path')
L.execute(f'''
function fname(s) return {{ ToString = function() return s end }} end
function FName(s) return fname(s) end
function live(o, path)
  function o:IsValid() return true end
  function o:HasAnyInternalFlags() return false end
  function o:HasAnyFlags() return false end
  function o:GetFName() return fname(path) end
  function o:GetFullName() return "Object " .. path end
  return o
end
casts = {{}}
local function unit(name, aiClass, hp, max)
  local p = live({{ UnitName = fname(name) }}, "/Battle/Param_" .. name)
  function p:GetHitPoint() return hp end
  function p:GetMaxHitPoint() return max end
  function p:IsDead() return hp <= 0 end
  local ai = live({{}}, "/Battle/AI_" .. name)
  function ai:GetClass() return {{ GetFName = function() return fname(aiClass) end }} end
  function ai:ActivateSkill(id, targets, calcOrder, addHead)
    local names = {{}}
    for i, t in ipairs(targets) do names[i] = t.m_pUnitParameter.UnitName:ToString() end
    casts[#casts + 1] = name .. " " .. id .. " " .. table.concat(names, "+") .. " " .. tostring(calcOrder) .. " " .. tostring(addHead)
  end
  return live({{ m_pAI = ai, m_pUnitParameter = p }}, "/Battle/Unit_" .. name)
end
units = {{ unit("Rain", "CPP_BtlUnitAIFriendlies", 300, 300), unit("DeadGoblin", "BP_BtlUnitAI_005Goblin_C", 0, 90),
          unit("Jake", "CPP_BtlUnitAIFriendlies", 200, 250), unit("Goblin", "BP_BtlUnitAI_005Goblin_C", 90, 90) }}

-- A TArray: ForEach, index reads and writes of the elements already there, and Empty. With `grow`,
-- an element can be added at the end (round 180: from a Lua table, made into an element by `grow`).
function tarray(list, grow)
  return setmetatable({{ ForEach = function(self, f)
    for i, e in ipairs(list) do f(i, {{ get = function() return e end }}) end end,
    Empty = function() for i = #list, 1, -1 do list[i] = nil end end }}, {{
    __index = function(_, i) return list[i] end,
    __newindex = function(_, i, x)
      if list[i] == nil then
        assert(grow and i == #list + 1, "index out of range")
        x = grow(x)
      end
      list[i] = x
    end }})
end
local function same(x) return x end
local function newKey(x) return {{ Category = x.Category, ID = x.ID }} end
local function newData(x)
  for _, f in ipairs({{ "targetUnitUniqueIdList", "ParameterList", "ParentActionKey" }}) do
    assert(x[f] == nil, "a nested array or struct in an added element: " .. f)
  end
  return {{ actionId = x.actionId, actionUnitUniqueId = x.actionUnitUniqueId, isUseItem = x.isUseItem,
    IsAll = x.IsAll, targetUnitUniqueIdList = tarray({{}}, same), ParameterList = tarray({{}}, same),
    ParentActionKey = {{ Category = 0, ID = -1 }} }}
end
-- A decided command; writing a whole array field raises, as a stand-in for the round 178 crash.
function decideValue(cmd, action, actor, targets, keys, parent)
  local data = {{ actionId = action, actionUnitUniqueId = actor, targetUnitUniqueIdList = tarray(targets),
    ParameterList = tarray({{}}), isUseItem = cmd == {ITEM_CMD}, IsAll = false,
    ParentActionKey = {{ Category = parent[1], ID = parent[2] }} }}
  local keyList = {{}}
  for i, k in ipairs(keys) do keyList[i] = {{ Category = k[1], ID = k[2] }} end
  local raw = {{ CmdType = 0, isNotConsume = false, doCalcOrder = true, CommandId = cmd,
    m_Tag = {{ TagName = fname("Delegate.Battle.Cmd.Decide") }}, cmdDecideDataList = tarray({{ data }}),
    actionKeys = tarray(keyList) }}
  return live(setmetatable({{ raw = raw, data = data, keys = keyList }}, {{ __index = raw,
    __newindex = function(_, k, x)
      if k == "cmdDecideDataList" or k == "actionKeys" then error("whole array write") end
      raw[k] = x
    end }}), "/Engine/Transient.CPP_BtlCmdDecideDelegateVal_1")
end
-- A value the mod makes: empty arrays that can grow, and no tag yet, as the game's own new value.
made, noClass = {{}}, false
local valueClass = live({{}}, "/Script/mucha.CPP_BtlCmdDecideDelegateVal")
function StaticConstructObject(cls, outer, name)
  assert(cls == valueClass, "the value's class")
  local dataList, keyList = {{}}, {{}}
  local raw = {{ CmdType = 0, isNotConsume = false, doCalcOrder = true, CommandId = -1,
    m_Tag = {{ TagName = fname("None") }}, cmdDecideDataList = tarray(dataList, newData),
    actionKeys = tarray(keyList, newKey) }}
  local v = live(setmetatable({{ raw = raw, dataList = dataList, keyList = keyList, outer = outer,
    name = name:ToString() }}, {{ __index = raw, __newindex = function(_, k, x)
      if k == "cmdDecideDataList" or k == "actionKeys" then error("whole array write") end
      raw[k] = x
    end }}), "/Battle/CPP_BtlDelEventCmd_1." .. name:ToString())
  made[#made + 1] = v
  return v
end
decided = {{}}
handler = live({{}}, "/Battle/CPP_BtlDelEventCmd_1")
function handler:OnExecuteDecideCommand(v) decided[#decided + 1] = v end
menuUid, dead = {RAIN_UID}, {{ [{JAKE_UID}] = true, [{RAIN_UID}] = true }}
local battleLib = live({{}}, "/Script/mucha.Default__CPP_BFL_Battle")
function battleLib:GetUnitUniqueIdInCommandSselect() return menuUid end
function battleLib:IsUnitDead(uid) return dead[uid] == true end
function StaticFindObject(p)
  if p == "/Script/mucha.Default__CPP_BFL_Battle" then return battleLib end
  if p == "/Script/mucha.CPP_BtlCmdDecideDelegateVal" and not noClass then return valueClass end
end
function FindAllOf(c)
  if c == "CPP_BtlUnit" then return units end
  if c == "CPP_BtlDelEventCmd" then return {{ handler }} end
  return {{}}
end
G = require("game")
onField = false
G.OnField = function() return onField end
steps = {{}}
function say(s) steps[#steps + 1] = s end
''')
G = L.globals().G


def defend_value(cmd, action, actor, targets, keys, parent=(0, -1)):
    keys_lua = ", ".join(f"{{ {c}, {i} }}" for c, i in keys)
    L.execute(f"handler.m_pCmdValue = decideValue({cmd}, {action}, {actor}, {{ {', '.join(map(str, targets))} }}, "
              f"{{ {keys_lua} }}, {{ {parent[0]}, {parent[1]} }}); decided = {{}}; steps = {{}}; made = {{}}")


def value():
    v = L.eval("handler.m_pCmdValue")
    d = L.eval("handler.m_pCmdValue.data")
    return (v.raw.CmdType, v.raw.CommandId, d.actionId, d.actionUnitUniqueId,
            L.eval("handler.m_pCmdValue.data.targetUnitUniqueIdList[1]"),
            L.eval("handler.m_pCmdValue.keys[1].Category"), L.eval("handler.m_pCmdValue.keys[1].ID"))


# Round 223: the live stats for `ffrap_scale show`; a getter the build lacks reads as unreadable
L.execute("units[4].m_pUnitParameter.GetDivine = function() return 214 end")
stats = list(G.EnemyBattleStats().values())
assert len(stats) == 2 and any("in battle: Goblin: HP 90/90" in s and "Divine 214" in s and "Mind unreadable" in s for s in stats), stats
party = G.BattleParty()
names = [party[i].name for i in range(1, len(party) + 1)]
assert names == ["Jake", "Rain"], "only the party, in path order: " + str(names)
assert L.eval('G.DeathLinkStrike("death", 30, say)') == (True, "Goblin")
assert list(L.eval("casts").values()) == [f"Goblin {EXECUTION} Jake+Rain true true"], list(L.eval("casts").values())
L.execute("casts = {}")
assert L.eval('G.DeathLinkStrike("doom", 30, say)') == (True, "Goblin")
assert list(L.eval("casts").values()) == [f"Goblin {DOOM} Jake+Rain true true"], list(L.eval("casts").values())
L.execute("casts = {}")
assert L.eval('G.DeathLinkStrike("banana", 30, say)') == (False, "no mode banana") and len(L.eval("casts")) == 0
print("ok  the party is the friendly AIs' units, and the first living enemy casts Execution or Doom on them")

# Jake's Attack on the Goblin becomes Rain's Defend, field by field, and is sent
defend_value(-1, 406010, JAKE_UID, [GOBLIN_UID], [(SKILL_CATEGORY, 406010)])
assert L.eval("G.DeathLinkDefend(say)") == "decided", list(L.eval("steps").values())
assert value() == (0, -1, DEFEND, RAIN_UID, RAIN_UID, SKILL_CATEGORY, DEFEND), value()
assert L.eval("decided[1] == handler.m_pCmdValue")
writes = [s for s in L.eval("steps").values() if s.startswith("write")]
assert writes == ["write actionId 406010 -> 400010", "write actor 0 -> 1", "write target 1 2 -> 1",
                  "write key 1 id 406010 -> 400010"], writes
print("ok  Defend: another member's Attack rewritten in place for the menu's member, and sent")

# Escape and a Defend already right need little or nothing written
defend_value(-1, ESCAPE, RAIN_UID, [RAIN_UID], [(SKILL_CATEGORY, ESCAPE)])
assert L.eval("G.DeathLinkDefend(say)") == "decided"
assert value()[2] == DEFEND and value()[6] == DEFEND, value()
defend_value(-1, DEFEND, RAIN_UID, [RAIN_UID], [(SKILL_CATEGORY, DEFEND)])
assert L.eval("G.DeathLinkDefend(say)") == "decided"
assert not any(s.startswith("write") for s in L.eval("steps").values())

def sent():
    """The value sent, as (made by the mod, command, action, actor, targets, keys, parent, tag)."""
    c = L.eval("G.ReadDecide(decided[1])")
    d = c.data[1]
    targets = [d.targets[j] for j in range(1, len(d.targets) + 1)]
    keys = [(c["keys"][i].cat, c["keys"][i].id) for i in range(1, len(c["keys"]) + 1)]
    return (L.eval("decided[1] ~= handler.m_pCmdValue"), c.command, d.action, d.actor, targets, keys,
            (d.parent.cat, d.parent.id), c.tag, d.item, d.all)


DEFEND_SHAPE = (-1, DEFEND, RAIN_UID, [RAIN_UID], [(SKILL_CATEGORY, DEFEND)], (0, -1))
UNDER_SKILLS = (1, DEFEND, RAIN_UID, [RAIN_UID], [(SKILL_CATEGORY, 1), (SKILL_CATEGORY, DEFEND)], (1, 1))
FIRA = 102030

# a Potion and a Fira on one enemy (two action keys) become Defend under the Skills command, in place
defend_value(ITEM_CMD, POTION, RAIN_UID, [RAIN_UID], [(SKILL_CATEGORY, ITEM_CMD), (ITEM_CATEGORY, POTION)],
             parent=(SKILL_CATEGORY, ITEM_CMD))
assert L.eval("G.DeathLinkDefend(say)") == "decided", list(L.eval("steps").values())
got = sent()
assert got[0] is False and got[1:7] == UNDER_SKILLS and got[8] is False, got
defend_value(1, FIRA, JAKE_UID, [GOBLIN_UID], [(SKILL_CATEGORY, 1), (SKILL_CATEGORY, FIRA)], parent=(SKILL_CATEGORY, 1))
assert L.eval("G.DeathLinkDefend(say)") == "decided"
got = sent()
assert got[0] is False and got[1:7] == UNDER_SKILLS, got
writes = [x for x in L.eval("steps").values() if x.startswith("write")]
assert writes == ["write actionId 102030 -> 400010", "write actor 0 -> 1", "write target 1 2 -> 1",
                  "write key 2 id 102030 -> 400010"], writes
assert len(L.eval("made")) == 0
print("ok  Defend: an Item and a one-target Skill become Defend under the Skills command, in place")

# a Fira on all enemies (three targets) and a command with no action key get a new value of
# Defend's shape; the game's own value is left as it was
defend_value(1, FIRA, JAKE_UID, [GOBLIN_UID, 3, 4], [(SKILL_CATEGORY, 1), (SKILL_CATEGORY, FIRA)],
             parent=(SKILL_CATEGORY, 1))
L.execute("handler.m_pCmdValue.data.IsAll = true")
assert L.eval("G.DeathLinkDefend(say)") == "decided", list(L.eval("steps").values())
got = sent()
assert got[0] is True and got[1:7] == DEFEND_SHAPE and got[7] == "Delegate.Battle.Cmd.Decide", got
assert got[8] is False and got[9] is False, got
assert L.eval("handler.m_pCmdValue.data.actionId") == FIRA, "the game's value untouched"
assert L.eval("made[1].outer == handler") and L.eval("made[1].name").startswith("FFRAP_Defend_")
assert any(x.startswith("the last command has another shape") for x in L.eval("steps").values())
defend_value(-1, 403010, JAKE_UID, [3], [])
assert L.eval("G.DeathLinkDefend(say)") == "decided"
assert sent()[0] is True and sent()[1:7] == DEFEND_SHAPE, sent()
print("ok  Defend: a Skill on all and a command with no key get a new value of Defend's shape")

# no command decided in this battle yet (a held DeathLink always lands here): a new value
L.execute("handler.m_pCmdValue = nil; decided = {}; steps = {}; made = {}")
assert L.eval("G.DeathLinkDefend(say)") == "decided", list(L.eval("steps").values())
assert sent()[1:7] == DEFEND_SHAPE, sent()
assert list(L.eval("steps").values())[:4] == ["no command decided in this battle yet: a new value", "make a new value",
    "add the decide data, its target and the action key", "write the tag Delegate.Battle.Cmd.Decide"], \
    list(L.eval("steps").values())
# a second one gets its own name
L.execute("decided = {}")
assert L.eval("G.DeathLinkDefend(say)") == "decided"
assert L.eval("made[1].name") != L.eval("made[2].name")
# no class to make one from: nothing sent
L.execute("noClass = true; decided = {}")
assert L.eval("G.DeathLinkDefend(say)") == "no: no class CPP_BtlCmdDecideDelegateVal"
assert len(L.eval("decided")) == 0
L.execute("noClass = false")
print("ok  Defend: with no command decided yet, a new value; without its class, nothing is sent")

# not there yet: no menu, or the menu's member alive
L.execute("menuUid = -1")
assert L.eval("G.DeathLinkDefend(say)") == "wait: no command menu"
L.execute(f"menuUid = {RAIN_UID}; dead[{RAIN_UID}] = false")
assert L.eval("G.DeathLinkDefend(say)").startswith("wait: the menu's member")
L.execute(f"dead[{RAIN_UID}] = true")

# Retry's row (Type RestartBattle) gets an ItemId no item has and Type None while the lease is
# renewed with `grey`, and its own back a tick after the renewals stop; the other rows are left alone
L.execute(f"""
  gameoverRows = {{ Retry = {{ Type = 2, ItemId = -1 }}, Load = {{ Type = 4, ItemId = -1 }}, Title = {{ Type = 5, ItemId = -1 }} }}
  gameoverTable = live({{}}, "{RETRY_TABLE}")
  function gameoverTable:ForEachRow(f) for _, n in ipairs({{ "Retry", "Load", "Title" }}) do f(n, gameoverRows[n]) end end
  skillRows = {{ Knockdown = {{ ID = {KNOCKDOWN}, magnification = 20, accuracy = 100 }}, Doom = {{ ID = {DOOM}, magnification = 0, accuracy = 100 }} }}
  skillTable = live({{}}, "{SKILL_TABLE}")
  function skillTable:ForEachRow(f) for _, n in ipairs({{ "Doom", "Knockdown" }}) do f(n, skillRows[n]) end end
  G.LoadObject = function(p)
    if p == "{RETRY_TABLE}" then return gameoverTable end
    if p == "{SKILL_TABLE}" then return skillTable end
  end
""")
assert L.eval("G.DeathLinkLeaseTick()") is None, "nothing held, nothing to give back"
assert L.eval("G.DeathLinkLease(false)") is None, "not greyed: nothing written"
assert L.eval("G.DeathLinkLease(true)") == f"Retry greyed out and switched off (ItemId -1 -> {RETRY_ITEM}, Type 2 -> 0)"
assert (L.eval("gameoverRows.Retry.ItemId"), L.eval("gameoverRows.Retry.Type")) == (RETRY_ITEM, 0)
assert (L.eval("gameoverRows.Load.ItemId"), L.eval("gameoverRows.Load.Type")) == (-1, 4)
assert L.eval("G.DeathLinkLeaseTick()") is None, "renewed this tick: kept"
assert L.eval("G.DeathLinkLease(true)") is None, "already greyed out: nothing written"
L.execute("gameoverRows.Retry.ItemId = -1; gameoverRows.Retry.Type = 2")
assert L.eval("G.DeathLinkLease(true)") is not None, "the table loaded again: written again"
assert L.eval("G.DeathLinkLeaseTick()") is None
assert L.eval("G.DeathLinkLeaseTick()") == f"Retry given back (ItemId {RETRY_ITEM} -> -1, Type 0 -> 2)"
assert (L.eval("gameoverRows.Retry.ItemId"), L.eval("gameoverRows.Retry.Type")) == (-1, 2)
assert L.eval("G.DeathLinkLeaseTick()") is None
print("ok  Retry lock: greyed out while renewed, given back a tick after, other rows untouched")

L.execute("""
hooks, swapLog = {}, {}
function RegisterHook(path, fn) hooks[path] = fn end
local function param(v) return { get = function() return v end, set = function(self, x) v = x end, now = function() return v end } end
local function ai(name) return { get = function() return { GetClass = function() return { GetFName = function()
  return { ToString = function() return name end } end } end } end } end
function callHook(path, aiName, id)
  local p = param(id)
  hooks[path](ai(aiName), p)
  return p.now()
end
""")
SET_SKILL, TARGETS = "/Script/mucha.CPP_BtlUnitAI:SetSkill", "/Script/mucha.CPP_BtlUnitAI:SetTargetRandom"
FIRE_ELEMENTAL, FIRE = "BP_BtlUnitAI_009Elemental_C", 500510

# hp: Knockdown's row gets the percent and a sure hit, and the next enemy's own skill becomes
# Knockdown (round 187), with no cast by the mod; the row's own values come back when the lease ends,
# and a second strike in the lease keeps the row's own values, not ours
L.execute("casts = {}")
assert L.eval('G.DeathLinkStrike("hp", 45, say)') == (True, "the next enemy to act")
assert len(L.eval("casts")) == 0, "no ActivateSkill in the hp mode"
assert L.eval("G.SkillSwapCaster()") is None
assert L.eval(f'callHook("{SET_SKILL}", "{FIRE_ELEMENTAL}", {FIRE})') == KNOCKDOWN
assert L.eval(f'callHook("{TARGETS}", "{FIRE_ELEMENTAL}", {FIRE})') == KNOCKDOWN
assert L.eval("G.SkillSwapCaster()") == FIRE_ELEMENTAL
assert (L.eval("skillRows.Knockdown.magnification"), L.eval("skillRows.Knockdown.accuracy")) == (45, 500)
assert L.eval("skillRows.Doom.magnification") == 0, "only Knockdown's row"
L.eval('G.DeathLinkStrike("hp", 60, say)')
assert L.eval("G.DeathLinkLease(false)") is None
assert L.eval("G.DeathLinkLeaseTick()") is None, "renewed: the row stays ours"
assert L.eval("G.DeathLinkLeaseTick()") == (f"skill {KNOCKDOWN} back to magnification 20, accuracy 100; "
                                             f"the swap to skill {KNOCKDOWN} disarmed: no enemy took it")
assert L.eval(f'callHook("{SET_SKILL}", "{FIRE_ELEMENTAL}", {FIRE})') == FIRE, "disarmed with the lease"
assert (L.eval("skillRows.Knockdown.magnification"), L.eval("skillRows.Knockdown.accuracy")) == (20, 100)
L.execute("G.LoadObject = function() return nil end; casts = {}")
assert L.eval('G.DeathLinkStrike("hp", 45, say)') == (False, f"Knockdown's row: no table {SKILL_TABLE}")
assert len(L.eval("casts")) == 0, "no row written, no cast"
assert L.eval("G.DeathLinkLease(true)").startswith("no table"), "no table: said so, nothing held"
assert L.eval("G.DeathLinkLeaseTick()") is None
print("ok  hp: Knockdown's row at the percent for the cast, put back when the lease ends")

# on the field there is no battle, and no Execution
L.execute("onField = true; casts = {}")
assert G.BattleParty() is None
assert L.eval('G.DeathLinkStrike("death", 30, say)') == (False, "not in a battle") and len(L.eval("casts")) == 0
# Round 186: the swap rewrites the next enemy's own skill, and the targets it picks for that skill, once.
KNOCKDOWN, THIEF_STEAL = 571040, 100710
assert L.eval(f'G.SkillSwapArm({KNOCKDOWN}, function(t) swapLog[#swapLog + 1] = t end)') is None
set_skill, targets = SET_SKILL, TARGETS
assert L.eval(f'callHook("{set_skill}", "BP_BtlUnitAIFriendlies_C", 400010)') == 400010, "a party AI is left alone"
assert L.eval(f'callHook("{set_skill}", "BP_BtlUnitAI_007Thief_C", {THIEF_STEAL})') == KNOCKDOWN
assert L.eval(f'callHook("{targets}", "BP_BtlUnitAI_007Thief_C", {THIEF_STEAL})') == KNOCKDOWN
assert L.eval(f'callHook("{set_skill}", "BP_BtlUnitAI_007Thief_C", {THIEF_STEAL})') == THIEF_STEAL, "only once"
assert any("swap: BP_BtlUnitAI_007Thief_C's skill" in t for t in L.eval("swapLog").values())
print("ok  swap: the next enemy's own skill and its targets become the swapped skill, once")

# Round 188: the first banner with the DeathLink skill's name after a strike reads "DeathLink: <name>",
# with the name from ST_SkillName in the game's language; once per strike, and none after the lease
BANNER = "/Game/UI/Battle/SkillMessage/WBP_Btl_SkillMsg.WBP_Btl_SkillMsg_C:SetMsgData"
EXECUTION_NAME = "Execution"
L.execute("""
local oldFind = StaticFindObject
bannerLoaded, labelLog = false, {}
local ktl = live({}, "/Script/Engine.Default__KismetTextLibrary")
function ktl:TextFromStringTable(tableId, key)
  assert(tableId:ToString() == "/Game/Datatable/Strings/ST_Skill/ST_SkillName.ST_SkillName")
  local names = { SkillName571040 = "Knockdown", SkillName503140 = "Execution", SkillName230160 = "Slowga" }
  return fname(names[key] or "<MISSING STRING TABLE ENTRY>")
end
function StaticFindObject(p)
  if p == "/Script/Engine.Default__KismetTextLibrary" then return ktl end
  if p == "/Game/UI/Battle/SkillMessage/WBP_Btl_SkillMsg.WBP_Btl_SkillMsg_C" and bannerLoaded then return live({}, p) end
  return oldFind(p)
end
function FText(s) return fname(s) end
function labelSay(t) labelLog[#labelLog + 1] = t end
function banner(text)
  local shown = text
  local tb = live({}, "/Battle/BannerText")
  function tb:GetText() return fname(shown) end
  function tb:SetText(x) shown = x:ToString() end
  hooks["BANNER"]({ get = function() return { Text = tb } end })
  return shown
end
""".replace("BANNER", BANNER))
assert L.eval(f"G.SkillLabelArm('deathlink', {KNOCKDOWN}, 'DeathLink: ', labelSay)") == "the banner's class is not loaded"
L.execute("bannerLoaded = true")
assert L.eval("G.SkillLabelArm('deathlink', 999, 'DeathLink: ', labelSay)") == "no name for skill 999"
assert L.eval(f"G.SkillLabelArm('deathlink', {KNOCKDOWN}, 'DeathLink: ', labelSay)") is None
assert L.eval('banner("Fire")') == "Fire", "another skill's banner is left alone"
assert L.eval('banner("Knockdown")') == "DeathLink: Knockdown"
assert L.eval('banner("Knockdown")') == "Knockdown", "one banner per strike"
assert list(L.eval("labelLog").values()) == ["banner: DeathLink: Knockdown"]
L.execute("casts = {}")
L.execute("onField = false")
assert L.eval('G.DeathLinkStrike("death", 0, labelSay)') == (True, "Goblin")
assert L.eval(f'banner("{EXECUTION_NAME}")') == f"DeathLink: {EXECUTION_NAME}", "the strike arms the banner"
L.eval('G.DeathLinkStrike("death", 0, labelSay)')
L.eval("G.DeathLinkLeaseTick()")
assert L.eval(f'banner("{EXECUTION_NAME}")') == EXECUTION_NAME, "disarmed when the lease ends"
# Round 228: a trap's cast has a prefix of its own, and a DeathLink's lease leaves it alone. No living
# enemy: no cast. The party's ailments are read from the battle's own parameters.
SLOWGA = 230160
L.execute("casts = {}")
assert L.eval(f'G.CastOnParty("trap", {SLOWGA}, "Trap from Alice: ", labelSay)') == (True, "Goblin")
assert L.eval("casts[1]").startswith(f"Goblin {SLOWGA} ") and L.eval("casts[1]").endswith(" true true")
L.eval("G.DeathLinkLeaseTick()")
assert L.eval('banner("Slowga")') == "Trap from Alice: Slowga" and L.eval('banner("Slowga")') == "Slowga"
L.eval(f'G.CastOnParty("trap", {SLOWGA}, "Trap: ", labelSay)')
L.execute('G.SkillLabelDisarm("trap")')
assert L.eval('banner("Slowga")') == "Slowga", "the battle is over"
assert all("unreadable" in line for line in L.eval("G.PartyStatuses()").values()), "no such call: said so"
L.execute("for _, m in ipairs(G.BattleParty()) do m.param.HasStatusCondition = function(_, id) return id == 12 or id == 1 end end")
assert all(line.endswith(": Poison, Slow") for line in L.eval("G.PartyStatuses()").values())
print("ok  traps: the cast, its own banner, and the party's ailments")
print("ok  banner: a DeathLink's skill reads DeathLink: <name> once per strike")
print("game.lua battle side: ok")

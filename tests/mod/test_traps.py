"""Trap items (IDEAS.md idea 20): traps.lua against fake battle hooks.

A trap waits for a battle and is cast once past its opening, one a battle, the oldest first. It waits
while a DeathLink has the battle, and while no enemy can cast. The party's ailments are logged after it.
The trap items come from main.lua, which is told of each one cast."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths  # noqa: E402

from lupa import lua54  # noqa: E402

SCRIPTS = str(paths.SCRIPTS).replace("\\", "/")
START = 4       # traps.lua's START_TICKS
SLOW, SLEEP, POISON = 230160, 235000, 225180
TRAPS = 12


class Battle:
    def __init__(self):
        self.party, self.busy, self.caster = False, False, "Goblin"
        self.casts, self.log, self.uncasts, self.statuses = [], [], 0, "Rain: none"
        self.items = []     # the trap items not cast yet: (index, name, skill, sender)
        L = lua54.LuaRuntime(unpack_returned_tuples=True)
        L.execute(f'package.path = "{SCRIPTS}/?.lua;" .. package.path')
        self.M = L.eval('(require("traps"))')
        self.words = lambda *w: L.table(*w)

        def cast(skill, prefix):
            if not self.caster:
                return False, "no living enemy"
            self.casts.append((skill, prefix))
            return True, self.caster

        def uncast():
            self.uncasts += 1

        def received():
            return L.table_from([L.table(index=i, name=name, skill=skill, sender=sender)
                                 for i, name, skill, sender in self.items])

        def done(index):
            assert self.items.pop(0)[0] == index

        self.M.setup(L.table(log=self.log.append, received=received, done=done, party=lambda: L.table("Rain") if self.party else None,
                             busy=lambda: self.busy, cast=cast, uncast=uncast,
                             statuses=lambda: L.table(self.statuses)))

    def tick(self, n=1):
        for _ in range(n):
            self.M.Tick()

    def next_battle(self):
        self.party = False
        self.tick()
        self.party = True


b = Battle()
assert b.M.Receive("slow", "Alice") and b.M.Receive("sleep") and not b.M.Receive("frog")
b.tick(10)
assert b.casts == [], "no battle"
b.party = True
b.tick(START - 1)
assert b.casts == [], "past the battle's opening"
b.tick()
assert b.casts == [(SLOW, "Trap from Alice: ")]
b.tick(20)
assert len(b.casts) == 1, "one a battle"
b.next_battle()
assert b.uncasts == 1
b.tick(START)
assert b.casts[1:] == [(SLEEP, "Trap: ")], "the player's own: no sender"
b.next_battle()
b.tick(20)
assert len(b.casts) == 2 and b.uncasts == 2, "none left"
print("queue: ok")

b = Battle()
b.party = b.busy = True
b.M.Receive("poison")
b.tick(START + 5)
assert b.casts == [], "a DeathLink has the battle"
b.busy, b.caster = False, None
b.tick(3)
assert b.casts == [] and sum("no living enemy" in line for line in b.log) == 1, b.log
b.caster = "Lux"
b.tick()
assert b.casts == [(POISON, "Trap: ")] and "Lux casts Poison" in b.log[-1]
b.tick(3)
b.statuses = "Rain: Poison"
b.tick(3)
assert [line for line in b.log if "statuses" in line] == ["statuses: Rain: none", "statuses: Rain: Poison"], "only changes"
print("waiting and statuses: ok")

b = Battle()
b.party = True
b.M.Command(b.words("slow"))
b.tick(START)
assert b.M.Command(b.words("sleep", "Bob")) == "Traps waiting: 1"
b.tick()
assert b.casts == [(SLOW, "Trap: "), (SLEEP, "Trap from Bob: ")], "the console's follow each other in one battle"
assert b.M.Command(b.words("frog")) == "No trap frog"
assert b.M.Command(b.words("all")) == f"Traps waiting: {TRAPS}" and b.M.Command(b.words("clear")) == "Traps waiting: 0"
b.M.Command(b.words("all"))
b.M.reset()
assert b.M.Command(b.words()) == "Traps waiting: 0", "a new session"
print("command: ok")

b = Battle()
b.items = [(4, "Slow Trap", SLOW, "Alice"), (9, "Sleep Trap", SLEEP, None)]
b.party, b.caster = True, None
b.tick(START + 2)
assert len(b.items) == 2, "not cast: it still waits"
b.caster = "Goblin"
b.tick(10)
assert b.casts == [(SLOW, "Trap from Alice: ")] and "Goblin casts Slow Trap, 1 waiting" in b.log, b.log
assert b.M.Command(b.words("clear")) == "Traps waiting: 1", "the console takes no item back"
b.M.Command(b.words("poison"))
b.tick(2)
assert b.casts[1:] == [(POISON, "Trap: ")] and len(b.items) == 1, "the console's own, in the same battle"
b.next_battle()
b.tick(START)
assert b.casts[2:] == [(SLEEP, "Trap: ")] and b.items == []
print("trap items: ok")

rows = (paths.REPO / "dump/tables/FFRS/Content/Datatable/Skill/DT_SkillData.json")
if rows.exists():
    import json
    dumped = json.loads(rows.read_text(encoding="utf-8"))
    dumped = dumped[0]["Rows"] if isinstance(dumped, list) else dumped.get("Rows", dumped)
    target = {row["ID"]: row["TargetType"] for row in dumped.values()}
    for trap in b.M.TRAPS.values():
        assert target[trap.skill] == "eSkillTargetType::Group", trap.name
    print("skills hit the whole party: ok")

sys.path.insert(0, str(paths.WORLD))
from data import ITEMS  # noqa: E402
items = {info["name"]: info["game_id"] for info in ITEMS.values() if info["kind"] == "trap"}
assert items == {f"{trap.name} Trap": trap.skill for trap in b.M.TRAPS.values()}
print("the seed's traps are the mod's: ok")

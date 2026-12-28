"""Turns the game dump (dump/, from tools/dump_game) into tables in data/game/.

    dotnet run --project tools/dump_game -- all     # first, once per game version
    python tools/gen_from_dump.py                   # writes data/game/*.tsv
    python tools/gen_from_dump.py --check           # also compares them with data/*.tsv

The dump is the game's own data, read from its pak files, so these tables are the
reference, and tools/gen_apworld_data.py builds the world from them. data/chests.tsv
(ffrap_export) and data/shinies.tsv (shinies seen in game) are records from play;
--check lists where they differ from the dump.

Outputs (data/game/):
    items.tsv        every item in the six item tables: id, table, type, detail, name, prices
    units.tsv        every unit: playable characters, visions, summons ("Beast"), enemies, bosses
    maps.tsv         every map: id, key, English name, island, group, sameMapId
    chests.tsv       every treasure box row, in the columns of data/chests.tsv
    field_items.tsv  every field item placed on a map, in the columns of data/shinies.tsv
    transitions.tsv  every map exit: from map, to map and point, and its condition
    gimmicks.tsv     blockers, no-entry zones, doors, event triggers, airship landing points
    shops.tsv        every shop's stock, one row per item
    capabilities.tsv what each party member's skills (by level), Vision's (by awakening) and gear's
                     passives do in a boss fight: element attacks, heals, cleanses, resistances
    quests.tsv       the game's quest log: id, name, accept and completion tests, prize
    quest_steps.tsv  each talk row that moves a side-quest counter, with the map actor leading to it
    gifts.tsv        each one-time NPC gift (a talk row that gives items and sets a flag of 1400 to
                     1413), with the map actor leading to it
    board_quests.tsv the quest board's quests: board, quest, name, condition, target (a unit to
                     defeat or an item to deliver), count, the talk row run when it is done
    vision_mastery.tsv each Vision's Mastery Rank skills, with the MRP each rank needs
    encounters.tsv   each area's random battles: the area's table (04Dir_Wld_03), battle group,
                     ratio, and the units in the group
    encounter_boxes.tsv where each area's random battles start: map, box (or the whole map, a pile),
                     the area's table, its terrain, the box's condition, and the map's own rule
    land_capture.tsv each map picture (DA_MapLandCapture): map, area, its texture, the box it
                     covers (WorldLocation is its centre), its priority and capture camera height.
                     The PopTracker pins are placed with it (tools/place_poptracker_pins.py, idea 47)
    event_fights.tsv each fight a talk row starts, and each battle group with a Boss unit that is
                     not a random battle, once per way it starts: the fight's talk row, the map
                     actor leading to it, and what its win writes
"""

import argparse
import csv
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DUMP = os.path.join(ROOT, "dump")
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(DATA, "game")
TABLES = "tables/FFRS/Content/Datatable"

ITEM_TABLES = [
    ("consumable", "Item/DT_ConsumablesItemData"),
    ("seed", "Item/DT_SeedItemData"),
    ("equipment", "Item/DT_EquipmentItemData"),
    ("vision", "Item/Vision/DT_VisionItemData"),
    ("valuable", "Item/DT_ValuableItemData"),
    ("artifact", "Item/DT_ArtifactItemData"),
]

# Map actor classes that go into gimmicks.tsv (a regular expression on the class name).
GIMMICK_CLASSES = re.compile(
    r"BlockingBox|BlockingBase|NoEntry|Door|EventTrigger|InteractEventTrigger|AirShipLandingPoint|"
    r"GetOffPoint|Warp|Gate|Raft|Elevator|BlockingVolume|SavePoint")
FIELD_ITEM = re.compile(r"FieldItem")
TREASURE = re.compile(r"TreasureBox")
TRANSITION = re.compile(r"TransitionTrigger")
LAYER_SUFFIX = re.compile(r"_(GD|EV|BG|SD|LT|BG\d*)$")
MAP_PREFIX = re.compile(r"^(Town|Dng|Com|Event|Btl|Wld)_")


def load(rel):
    with open(os.path.join(DUMP, rel), encoding="utf-8") as f:
        return json.load(f)


def table_rows(rel):
    return load(f"{TABLES}/{rel}.json").get("Rows", {})


def text(value):
    """The English text of an FText, or the value itself."""
    if isinstance(value, dict):
        found = value.get("LocalizedString")
        if not found or found.startswith("<MISSING"):
            found = value.get("SourceString") or ""
        return found.strip()
    return "" if value is None else str(value).strip()


def enum(value):
    """eItemType::Valuable -> Valuable."""
    return str(value).split("::")[-1] if value is not None else ""


def clean(value):
    return str(value).replace("\t", " ").replace("\r", " ").replace("\n", " ").strip()


def write_tsv(name, header, rows):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(header)
        for r in rows:
            w.writerow([clean(v) for v in r])
    print(f"{name}: {len(rows)} rows")


def read_tsv(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


# ---------------------------------------------------------------- items, units, maps, shops

def items():
    rows = []
    for table, rel in ITEM_TABLES:
        for key, r in table_rows(rel).items():
            detail = enum(r.get("equipmentDetailType") or r.get("EquipmentType") or "")
            rows.append([r["ID"], table, enum(r.get("ItemType")), detail, text(r.get("Name")) or key,
                         r.get("buyingPrice", ""), r.get("sellingPrice", ""),
                         str(r.get("isAvailableSale", "")).lower(), key, text(r.get("Description"))])
    rows.sort(key=lambda r: r[0])
    # Round 138: the description, for the shop stand-ins' tooltips (shops.lua).
    write_tsv("items.tsv", ["id", "table", "type", "detail", "name", "buy", "sell", "sellable", "row", "description"], rows)
    return rows


# Round 56: Oblivion Palace (map 2031) opens its chests one by one as Tablet Shards are turned in.
# DT_TalkEvent_CollectMedal has one row per chest: the shards needed in all (Num), the side quest
# step it belongs to (progress 43) and the chest's ID in map 2031 (TreasureBoxItemId).
SHARD_CHEST_MAP = 2031


def shard_chests():
    rows = [[SHARD_CHEST_MAP, r["TreasureBoxItemId"], r["Num"], r["Condition"], text(r.get("Text")), key]
            for key, r in table_rows("Event/Data/CollectMedal/DT_TalkEvent_CollectMedal").items()]
    rows.sort(key=lambda r: r[1])
    write_tsv("shard_chests.tsv", ["map", "chest", "shards", "condition", "room", "row"], rows)


def units():
    rows = []
    for key, r in table_rows("Unit/DT_UnitParameter").items():
        rows.append([r["ID"], enum(r.get("Category")), enum(r.get("Race")), text(r.get("Name")) or key,
                     r.get("Level", ""), key])
    rows.sort(key=lambda r: r[0])
    write_tsv("units.tsv", ["id", "category", "race", "name", "level", "row"], rows)


def maps():
    rows, by_key = [], {}
    for path in sorted(glob.glob(os.path.join(DUMP, TABLES, "Map/MapData/DT_MapData_*.json"))):
        for key, r in load(os.path.relpath(path, DUMP))["Rows"].items():
            rows.append([r["ID"], key, text(r.get("Name")), enum(r.get("island")), r.get("GroupId", ""),
                         os.path.basename(path)[:-5], r.get("sameMapId", "")])
            by_key[key] = r["ID"]
    rows.sort(key=lambda r: r[0])
    write_tsv("maps.tsv", ["id", "key", "name", "island", "group", "table", "same"], rows)
    return by_key


def shops():
    rows = []
    for key, r in table_rows("Shop/DT_ShopList").items():
        for i in r.get("ItemList") or []:
            rows.append([r["ShopID"], key, i.get("ItemId"), i.get("Condition", ""), i.get("MaxOrderNum", ""),
                         i.get("PriceRatio", "")])
    write_tsv("shops.tsv", ["shop", "row", "item", "condition", "max", "price_ratio"], rows)


# ---------------------------------------------------------------- what skills and gear do (boss logic)

# Element numbers in skill effects' params, and the status numbers of AddStatusConditionRegist,
# read from the passives' names (Resist Fire is [1, 2], Nullify Paralysis is [5, 100]).
ELEMENTS = {1: "fire", 2: "ice", 3: "wind", 4: "earth", 5: "lightning", 6: "water", 7: "light", 8: "dark"}
SKILL_ELEMENTS = {"Fire": "fire", "Ice": "ice", "Wind": "wind", "Earth": "earth", "Thunder": "lightning",
                  "Water": "water", "Light": "light", "Dark": "dark"}
PLAYABLE_LEVEL_FILES = {"DT_UnitLevelParameterRain": 1001, "DT_UnitLevelParameterLasswell": 1002,
                        "DT_UnitLevelParameterFina": 1003, "DT_UnitLevelParameterLid": 1004,
                        "DT_UnitLevelParameterNichol": 1005, "DT_UnitLevelParameterDarkfina": 1006,
                        "DT_UnitLevelParameterJake": 1007, "DT_UnitLevelParameterSakura": 1008}
# Round 121 (idea 40): skills a story row gives for good, which the open start skips. The mod adds
# each when its owner reaches the level a player has at that point of the story (G.STORY_ABILITIES
# in game.lua): Lid's second Limit Burst after Lazarov (30, battle event 4400, row Lid_LB2_Get),
# Fina's Holy before Lux (40, C06_608_01), Rain's The Power Within before Gelidus (43, C06_626_01).
# (unit, skill) -> level.
STORY_SKILLS = {(1004, 404030): 30, (1003, 210190): 40, (1001, 401130): 43}
STATUSES = {1: "poison", 2: "blind", 3: "sleep", 4: "silence", 5: "paralysis", 6: "confuse", 7: "petrify",
            8: "charm", 10: "berserk", 11: "doom", 12: "slow", 13: "death"}


def skill_effects(row, effects):
    """(effect type, params without the -1s) for each effect a skill adds."""
    out = []
    for bundle in row.get("effectBundleList") or []:
        effect = effects.get(bundle["effectId"])
        if effect:
            out.append((enum(effect["EffectType"]), [p for p in effect["ParamList"] if p != -1]))
    return out


def skill_capabilities(row, effects, is_active):
    """What a skill lets a party do in a boss fight, as capability names (docs/boss_logic.md)."""
    caps = set()
    done = skill_effects(row, effects)
    if is_active:
        friendly = enum(row["defaultTargetRelation"]) == "Friendlies"
        group = enum(row["TargetType"]) in ("Group", "All")
        damage = enum(row["DamageType"])
        element = SKILL_ELEMENTS.get(enum(row["element"]))
        if friendly and enum(row["skillEffectType"]) == "DamageAndRecovery" and enum(row["damageCalcType"]) != "None":
            caps.add("aoe_heal" if group else "heal")
        if not friendly and element and damage in ("Physic", "Magic"):
            caps.add(f"{element}_{'physical' if damage == 'Physic' else 'magic'}")
    for kind, params in done:
        if kind == "Revival":
            caps.add("revive")
        elif kind == "CureStatusCondition" and params and params[0] == 1:
            caps.add("cleanse")
        elif kind == "CureStatusCondition" and len(params) > 2 and (params[1] == 1 or params[2] == 1):
            caps.add("dispel")
        elif kind == "Analyze":
            caps.add("libra")
        elif kind == "Reflect":
            caps.add("reflect")
        elif kind == "AddElementResistance" and params[0] in ELEMENTS:
            caps.add(f"resist_{ELEMENTS[params[0]]}")
        elif kind in ("AddElement", "AddElementWhenNoneElement") and params[0] in ELEMENTS:
            caps.add(f"{ELEMENTS[params[0]]}_physical")
        elif kind == "AddStatusConditionRegist" and params[0] in STATUSES:
            caps.add(f"immune_{STATUSES[params[0]]}")
    return caps


def capabilities():
    """Every party member's skills by level, every Vision's by awakening and by Mastery Rank, and every
    piece of gear's passives, with what each does in a boss fight. Gear rows list the party members who
    can wear it."""
    active = {r["ID"]: r for r in table_rows("Skill/DT_SkillData").values()}
    passive = {r["ID"]: r for r in table_rows("Skill/DT_PassiveSkillData").values()}
    effects = {r["ID"]: r for r in table_rows("Skill/DT_SkillEffectData").values()}

    def caps_of(skill_id):
        if skill_id in active:
            return text(active[skill_id].get("Name")), skill_capabilities(active[skill_id], effects, True)
        if skill_id in passive:
            return text(passive[skill_id].get("Name")), skill_capabilities(passive[skill_id], effects, False)
        return "", set()

    rows = []

    def add(source, owner, level, skill_id, who=""):
        name, caps = caps_of(skill_id)
        rows.extend([source, owner, level, skill_id, name, cap, who] for cap in sorted(caps))

    playable = {r["ID"]: r for r in table_rows("Unit/DT_PlayableUnitParameter").values()}
    unit_rows = {r["ID"]: r for r in table_rows("Unit/DT_UnitParameter").values()}
    for path in sorted(glob.glob(os.path.join(DUMP, TABLES, "Unit/LevelParameter/Playable/*.json"))):
        unit = PLAYABLE_LEVEL_FILES[os.path.basename(path)[:-5]]
        for r in load(os.path.relpath(path, DUMP))["Rows"].values():
            for skill_id in r["AddSkills"]:
                if skill_id != -1:
                    add("party", unit, r["Level"], skill_id)
    for (unit, skill_id), level in STORY_SKILLS.items():
        add("party", unit, level, skill_id)
    for r in table_rows("Item/Vision/DT_VisionAwakeningMasteryData").values():
        for d in r["detailData"]:
            if enum(d["parameterType"]) in ("ActiveSkill", "PassiveSkill"):
                add("vision", r["ID"], r["Level"], d["params"][0])
    for r in table_rows("Item/Vision/DT_VisionSynchroMasteryData").values():
        for d in r["detailData"]:
            if enum(d["parameterType"]) in ("ActiveSkill", "PassiveSkill"):
                add("mastery", r["ID"], r["Level"], d["params"][0])
    for r in table_rows("Item/DT_EquipmentItemData").values():
        kind, detail, sex = enum(r["EquipmentType"]), enum(r["equipmentDetailType"]), enum(r["equipmentLimitSex"])
        who = [unit for unit, p in playable.items()
               if (kind == "Accessory" or detail == enum(p["equipableWeaponType"])
                   or detail in [enum(t) for t in p["equipableArmorTypeList"]])
               and (sex == "None" or sex == enum(unit_rows[unit]["Sex"]))]
        for skill_id in r["passiveList"]:
            if skill_id != -1 and who:
                add("gear", r["ID"], 0, skill_id, ",".join(map(str, sorted(who))))
    write_tsv("capabilities.tsv", ["source", "id", "level", "skill", "name", "capability", "who"], rows)


def party_skills():
    """Every skill a party member learns by level (their level table's AddSkills), and the story's
    (STORY_SKILLS). A Limit Burst is in command 10; idea 28 never shuffles those."""
    active = {r["ID"]: r for r in table_rows("Skill/DT_SkillData").values()}
    rows = []

    def add(unit, level, skill_id, source):
        kind = "limit_burst" if 10 in active[skill_id]["belongCommandList"] else "skill"
        rows.append([unit, level, skill_id, text(active[skill_id].get("Name")), kind, source])

    for path in sorted(glob.glob(os.path.join(DUMP, TABLES, "Unit/LevelParameter/Playable/*.json"))):
        unit = PLAYABLE_LEVEL_FILES[os.path.basename(path)[:-5]]
        for r in load(os.path.relpath(path, DUMP))["Rows"].values():
            for skill_id in r["AddSkills"]:
                if skill_id != -1:
                    add(unit, r["Level"], skill_id, "level")
    for (unit, skill_id), level in STORY_SKILLS.items():
        add(unit, level, skill_id, "story")
    # Round 133 (the user): Lid's Mechabo skills from the Mechabo quests' rows go in the pool too.
    # They come at no level, so they are items with no location of their own (level 0).
    talk = load(os.path.join(TABLES, "Event/TalkEvent/SubEvent/DT_TalkEventData_SubEv_Chapter02.json"))["Rows"]
    for name, r in sorted(talk.items()):
        if name.startswith("C02_MechaboLvUp"):
            for setting in r["AbilitySettings"]["UnitSettings"]:
                for skill_id in setting["AddAbilities"]:
                    add(setting["UnitId"], 0, skill_id, "quest")
    rows.sort(key=lambda r: (r[0], r[1], r[2]))
    write_tsv("party_skills.tsv", ["unit", "level", "skill", "name", "kind", "source"], rows)


def vision_awakening():
    """Every Vision's skills by awakening level (DT_VisionAwakeningMasteryData, idea 28). Level 0 is
    the unawakened kit; levels 1 to 3 each cost one Magicite item. `slot` is the skill's place in
    its row's detailData (1-based, as Lua reads it), which the mod writes in place. `command` is the
    battle command the skill belongs to, -1 for a Vision's signature move: only the Vision's own command
    lists those (round 212), so a member who learned one could not use it."""
    active = {r["ID"]: r for r in table_rows("Skill/DT_SkillData").values()}
    passive = {r["ID"]: r for r in table_rows("Skill/DT_PassiveSkillData").values()}
    names = {r["ID"]: text(r.get("Name")) for r in table_rows("Item/Vision/DT_VisionItemData").values()}
    rows = []
    for r in table_rows("Item/Vision/DT_VisionAwakeningMasteryData").values():
        for slot, d in enumerate(r["detailData"], 1):
            kind = enum(d["parameterType"])
            if kind not in ("ActiveSkill", "PassiveSkill"):
                continue
            skill_id = d["params"][0]
            skill = (active if kind == "ActiveSkill" else passive).get(skill_id, {})
            command = skill["belongCommandList"][0] if kind == "ActiveSkill" else ""
            rows.append([r["ID"], names.get(r["ID"], ""), r["Level"], r["masteryPoint"], slot,
                         "active" if kind == "ActiveSkill" else "passive", skill_id, text(skill.get("Name")), command])
    rows.sort(key=lambda r: (r[0], r[2], r[4]))
    write_tsv("vision_awakening.tsv",
              ["vision", "vision_name", "level", "mastery", "slot", "kind", "skill", "name", "command"], rows)


def vision_mastery():
    """Every Vision's skills by Mastery Rank (DT_VisionSynchroMasteryData, idea 28), with the MRP each
    rank needs. Ranks 1, 3, 5, 7 and 9 have one each, in slot 1. Rank 9's Master Skill, which turns
    the Vision's other rank skills on with the Vision off, and the stat ranks are left out."""
    active = {r["ID"]: r for r in table_rows("Skill/DT_SkillData").values()}
    passive = {r["ID"]: r for r in table_rows("Skill/DT_PassiveSkillData").values()}
    names = {r["ID"]: text(r.get("Name")) for r in table_rows("Item/Vision/DT_VisionItemData").values()}
    rows = []
    for r in table_rows("Item/Vision/DT_VisionSynchroMasteryData").values():
        for slot, d in enumerate(r["detailData"], 1):
            kind = enum(d["parameterType"])
            if kind not in ("ActiveSkill", "PassiveSkill"):
                continue
            skill_id = d["params"][0]
            skill = (active if kind == "ActiveSkill" else passive).get(skill_id, {})
            rows.append([r["ID"], names.get(r["ID"], ""), r["Level"], r["masteryPoint"], slot,
                         "active" if kind == "ActiveSkill" else "passive", skill_id, text(skill.get("Name"))])
    rows.sort(key=lambda r: (r[0], r[2], r[4]))
    write_tsv("vision_mastery.tsv", ["vision", "vision_name", "rank", "mrp", "slot", "kind", "skill", "name"], rows)


# ---------------------------------------------------------------- chests

CHEST_COLUMNS = ["row", "mapId", "ID", "ItemId", "ItemNum", "Money", "IsTrap", "battleGroupId"]


def box_matches(row, box):
    """Whether a placed box (a treasure_actors row) is this chest table row's box.

    The box's m_Id is the row's ID, and either the box's level is the row's map, or the
    level's name starts with the row's table name. Both are needed: row 2001:0 is in level
    Town_01Gra_02_01 (map 2011), and row Town_01Gra_02_3 (map 2015) in level Town_01Gra_04_01.
    Round 3 confirmed both in game. A box with no m_Id (-1) is a story chest with no row.
    """
    if str(box[1]) != str(row[2]):
        return False
    table = row[0].rsplit("_", 1)[0]
    return str(box[0]) == str(row[1]) or box[5] == table or box[5].startswith(table + "_")


def chests(box_rows):
    """Every row of the treasure box tables, in CDT_MapGimmickTreasureBox's parent order,
    with the placed boxes that are its box (level:uid). A row with none is not a location."""
    composite = load(f"{TABLES}/Map/Gimmick/TreasureBox/CDT_MapGimmickTreasureBox.json")
    rows = []
    for parent in composite["Properties"]["ParentTables"]:
        if not parent:
            continue
        name = parent["ObjectPath"].split("/")[-1].split(".")[0]
        for key, r in table_rows(f"Map/Gimmick/TreasureBox/{name}").items():
            rows.append([key, r["mapId"], r["ID"], r["ItemId"], r["ItemNum"], r["Money"],
                         str(r["IsTrap"]).lower(), r["battleGroupId"]])
    for row in rows:
        row.append(" ".join(f"{b[5]}:{b[2]}" for b in box_rows if box_matches(row, b)))
    write_tsv("chests.tsv", CHEST_COLUMNS + ["boxes"], rows)
    return rows


# ---------------------------------------------------------------- map actors

class Classes:
    """Class defaults from dump/maps/classes.json, merged down the parent chain."""

    def __init__(self):
        self.raw = load("maps/classes.json")
        self.cache = {}

    def defaults(self, cls):
        if cls in self.cache:
            return self.cache[cls]
        entry = self.raw.get(cls) or {}
        merged = dict(self.defaults(entry["super"])) if entry.get("super") else {}
        if isinstance(entry.get("defaults"), dict):
            merged.update(entry["defaults"])
        self.cache[cls] = merged
        return merged


def map_id(path, by_key):
    """FFRS/Content/Map/Dng/01Gra/01Gra_40/GD/Dng_01Gra_40_GD.json -> 3000."""
    stem = LAYER_SUFFIX.sub("", os.path.basename(path)[:-5])
    if stem.startswith("Wld_"):
        return by_key.get("Wld", ""), stem
    key = MAP_PREFIX.sub("", stem)
    while key:
        if key in by_key:
            return by_key[key], stem
        if "_" not in key:
            break
        key = key.rsplit("_", 1)[0]
    return "", stem


def condition(props):
    for name in ("VisibleCondition", "m_FlagCondition", "m_Condition"):
        if props.get(name):
            return props[name]
    return ""


def events(props):
    out = []
    for name in ("m_EventList", "m_EventList2", "m_AfterTransitionEventList"):
        for e in props.get(name) or []:
            if isinstance(e, dict) and e.get("EventId") not in (None, "None", "FieldItem"):
                out.append(f"{e['EventId']}" + (f"[{e['Condition']}]" if e.get("Condition") else ""))
    return " ".join(out)


def event_entries(value, out, outer=""):
    """Every (condition, event) pair inside an actor's properties. An NPC keeps the condition on
    the entry that holds its event list, so an inner entry takes its parent's condition too."""
    if isinstance(value, dict):
        own = value.get("Condition") or value.get("FlagCondition") or ""
        own = own if isinstance(own, str) else ""
        cond = f"({outer})&({own})" if outer and own else (own or outer)
        event = value.get("EventId")
        if isinstance(event, str) and event not in ("None", "", "FieldItem"):
            out.append((cond, event))
        for v in value.values():
            event_entries(v, out, cond)
    elif isinstance(value, list):
        for v in value:
            event_entries(v, out, outer)


def location(actor):
    loc = actor.get("RootLocation") or {}
    if not isinstance(loc, dict):
        return ["", "", ""]
    return [round(loc.get(a, 0)) for a in "XYZ"]


def actors(by_key):
    classes = Classes()
    fields, transitions, gimmicks, boxes, starts, shop_npcs = [], [], [], [], [], []
    # Round 141: an NPC's ShopEntry above 10000 is a counter of several lists (DT_VariousShopsList).
    counters = {int(r["ID"]): [r[k] for k in ("ToolShopID", "WeaponShopID", "ArmorShopID", "AccessoryShopID") if r[k] >= 0]
                for r in table_rows("Shop/DT_VariousShopsList").values()}
    for entry in load("maps/index.json"):
        path = entry["path"]
        mid, stem = map_id(path, by_key)
        for a in load("maps/" + path):
            cls = a["Type"]
            props = dict(classes.defaults(cls))
            props.update(a.get("Properties") or {})
            uid = props.get("m_UniqueId", 0)   # zero values are not stored
            where = location(a)
            entries = []
            event_entries(props, entries)
            visible = props.get("m_VisiblFlagCondition") or condition(props)
            entry = (props.get("ShopEntry") or {}).get("ShopID")
            if entry is not None:
                for shop in counters.get(entry, [entry]):
                    shop_npcs.append([mid, stem, a.get("Name", ""), entry, shop, visible] + where)
            for cond, event in entries:
                starts.append({"map": mid, "level": stem, "actor": cls, "uid": uid, "visible": visible,
                               "condition": cond, "event": event, "where": where})
            if FIELD_ITEM.search(cls):
                item = props.get("m_ItemId", -1)
                kind = "shiny" if item not in (-1, None) else "spot"
                fields.append([kind, mid, uid, cls, item, props.get("m_ItemNum", 1), props.get("m_Money", -1),
                               condition(props), events(props), stem] + where)
            elif TREASURE.search(cls):
                # m_Id is the box's chest table row ID. A box that does not store one has the native
                # default, -1: round 3 saw those live (m_Id -1) as open story chests with no row.
                # m_TreasureBoxData is an editor copy and is often empty, so it is only reported.
                data = props.get("m_TreasureBoxData") or {}
                boxes.append([mid, props.get("m_Id", -1), uid, cls, condition(props), stem] + where
                             + [f"{data.get('mapId', 0)}:{data.get('ID', 0)}"])
            elif TRANSITION.search(cls):
                # Round 63: a sanctum's door on the world map keeps its real destinations in
                # mTransitionDataList, one per flag condition; m_MapId there is a leftover.
                destinations = "; ".join(
                    f"{d['mapId']}" + (f"[{d['FlagCondition']}]" if d.get("FlagCondition") else "")
                    for d in props.get("mTransitionDataList") or [] if isinstance(d, dict) and d.get("mapId") is not None)
                transitions.append([mid, stem, uid, props.get("m_MapId", ""), props.get("m_PointID", ""),
                                    str(props.get("m_IsAutoTransition", "")).lower(),
                                    enum(props.get("m_TransitionMovementType", "")),
                                    condition(props) if props.get("m_IsUseCondion") or props.get("m_Condition") else "",
                                    events(props)] + where + [destinations])
            elif GIMMICK_CLASSES.search(cls):
                gimmicks.append([mid, stem, uid, cls, props.get("m_Id", ""), props.get("m_Description", ""),
                                 condition(props), events(props)] + where)
    xyz = ["x", "y", "z"]
    sort = lambda r: (str(r[1]), str(r[2]), str(r[3]))
    write_tsv("field_items.tsv", ["kind", "map", "uid", "row", "item", "count", "money", "visible", "events", "level"] + xyz,
              sorted(fields, key=lambda r: (str(r[1]), int(r[2]) if str(r[2]).isdigit() else 0)))
    write_tsv("treasure_actors.tsv", ["map", "ID", "uid", "class", "visible", "level"] + xyz + ["editorData"],
              sorted(boxes, key=lambda r: (str(r[0]), r[1], r[5])))
    write_tsv("transitions.tsv", ["map", "level", "uid", "toMap", "toPoint", "auto", "movement", "condition", "events"] + xyz
              + ["destinations"],
              sorted(transitions, key=sort))
    write_tsv("gimmicks.tsv", ["map", "level", "uid", "class", "id", "description", "condition", "events"] + xyz,
              sorted(gimmicks, key=sort))
    # x, y, z: where the shopkeeper stands, for the PopTracker pins (2026-12-20).
    write_tsv("shop_npcs.tsv", ["map", "level", "actor", "entry", "shop", "visible", "x", "y", "z"],
              sorted(shop_npcs, key=lambda r: (str(r[1]), r[2], r[4])))
    return fields, boxes, starts


# ---------------------------------------------------------------- side quests (docs/side_quests.md)

TALK_TABLES = "Event/TalkEvent"
QUEST_LOG = "Request/DT_RequestData"
BATTLE_GROUPS = "Encount/DT_BattleGroup"
STORY_COUNTER = 0


def talk_rows():
    """Every talk row of the talk event tables (the composite CDT table only repeats them)."""
    rows = {}
    for path in sorted(glob.glob(os.path.join(DUMP, TABLES, TALK_TABLES, "**", "*.json"), recursive=True)):
        if os.path.basename(path).startswith("CDT_"):
            continue
        rows.update(load(os.path.relpath(path, DUMP)).get("Rows") or {})
    return rows


def gifts(row):
    """'25000:1 -1:500': an item id and count each, -1 for gil."""
    return " ".join(f"{g['ID']}:{g['Num']}" for g in row.get("ObtainItemList") or [])


def next_rows(row, finish):
    """(event, condition, fight) for each row this one can run next: continuations, choices, and
    a battle's win row (`finish`: battle group -> battleFinishEventId)."""
    for e in row.get("ContinuousEventList") or []:
        yield e.get("EventId"), e.get("Condition", ""), None
    for c in row.get("ChoicesBranchEventList") or []:
        for e in c.get("EventList") or []:
            yield e.get("EventId"), e.get("Condition", ""), None
    group = row.get("encountGroupId", -1)
    if group not in (-1, None) and finish.get(group) not in (None, "None"):
        yield finish[group], "", group


def walk(starts, rows, finish):
    """
    Each talk row reached from a map actor's event, once per actor entry: (start, event, row,
    fights, conditions, at). `fights` are the battle groups won on the way, `conditions` the
    entries' conditions on the way, and `at` the map the row runs on: the actor's, until a row on
    the way moves the player (its `TransitionLocation`).
    """
    for s in starts:
        stack = [(s["event"], (), (), s["map"])]
        seen = set()
        while stack:
            event, fights, conds, at = stack.pop()
            if event in seen or event not in rows:
                continue
            seen.add(event)
            row = rows[event]
            yield s, event, row, fights, conds, at
            moved = (row.get("TransitionLocation") or {}).get("mapId", -1)
            after = moved if moved not in (-1, 0, None) else at
            for nxt, cond, fight in next_rows(row, finish):
                stack.append((nxt, fights + ((fight,) if fight else ()), conds + ((cond,) if cond else ()), after))


def quests(starts):
    """
    quests.tsv: the game's quest log, one row per quest. quest_steps.tsv: each talk row that moves
    a side-quest counter ({progress:N}, N not 0), with the map actor that leads to it. A row is
    reached from an actor's event (`start`) through continuations, choices and battle wins;
    `fights` are the battle groups on the way. A row no actor leads to (a quest board's) has an empty map.
    `at` is the map the row runs on (`walk`). Round 88: The Call from Beyond starts on map 3121, and
    its reward row runs on 2100 after `ChrEv_0410_007_01` moves there.
    """
    log = []
    for key, q in table_rows(QUEST_LOG).items():
        prize = " ".join(f"{p['ID']}:{p['Num']}" for p in q.get("Prize") or [] if p.get("ID", 0) != 0)
        log.append([q["ID"], key, text(q.get("Name")), enum(q.get("Category")), q.get("AcceptCondition", ""),
                    q.get("CompletionCondition", ""), prize])
    log.sort(key=lambda r: r[0])
    write_tsv("quests.tsv", ["id", "key", "name", "category", "accept", "done", "prize"], log)

    rows = talk_rows()
    finish = {g["ID"]: g.get("battleFinishEventId") for g in table_rows(BATTLE_GROUPS).values()}

    def moves(row):
        return [(p["ID"], p["Value"]) for p in row.get("ProgressList") or [] if p["ID"] != STORY_COUNTER]

    steps, reached = {}, set()
    for s, event, row, fights, conds, at in walk(starts, rows, finish):
        for counter, value in moves(row):
            reached.add(event)
            key = (counter, value, event, s["map"], s["uid"], s["level"], s["event"])
            steps.setdefault(key, [counter, value, event, s["map"], s["level"], s["actor"], s["uid"]] + s["where"]
                             + [s["event"], s["visible"], s["condition"], " ".join(conds),
                                " ".join(str(f) for f in fights), gifts(row), at])
    no_actor = ["", "", "", "", "", "", "", "", "", "", "", ""]
    for event, row in rows.items():
        for counter, value in moves(row) if event not in reached else []:
            steps[(counter, value, event)] = [counter, value, event] + no_actor + [gifts(row), ""]
    out = sorted(steps.values(), key=lambda r: (r[0], r[1], r[2], str(r[3]), str(r[6]), r[10]))
    write_tsv("quest_steps.tsv", ["counter", "value", "row", "map", "level", "actor", "uid", "x", "y", "z",
                                  "start", "visible", "condition", "chain", "fights", "gifts", "at"], out)


BOARD_QUESTS = "Request/DT_Request_QuestData"
ENCOUNTERS = "Encount"


def board_quests():
    """
    Round 133: the Mechabo quests' steps are board quests to defeat a unit (round 95), and Rear
    Support's is one to deliver an item. The table does not say which: `target` is either.
    """
    rows = []
    for q in table_rows(BOARD_QUESTS).values():
        if q["QuestId"] < 0:
            continue
        targets = [c for c in q.get("ClearConditionList") or [] if c["ID"] >= 0]
        event = " ".join((q.get("RequestData") or {}).get("EventList") or [])
        for c in targets:
            rows.append([q["QuestBoardID"], q["QuestId"], text(q.get("QuestName")), q.get("Condition", ""),
                         c["ID"], c["DeliveryQuantity"], event])
    rows.sort(key=lambda r: (r[0], r[1], r[4]))
    write_tsv("board_quests.tsv", ["board", "quest", "name", "condition", "target", "count", "event"], rows)


def encounters():
    """The area tables in Encount/<continent>/ (DT_04Dir_Wld_03_Encount); rows with only a
    `thresholdList` are the area's step counts, not battles."""
    units_of = {g["ID"]: g.get("UnitIdList") or [] for g in table_rows(BATTLE_GROUPS).values()}
    rows = []
    for path in sorted(glob.glob(os.path.join(DUMP, TABLES, ENCOUNTERS, "*", "DT_*_Encount.json"))):
        area = os.path.basename(path)[len("DT_"):-len("_Encount.json")]
        for r in (load(os.path.relpath(path, DUMP)).get("Rows") or {}).values():
            if "battleGroupId" in r:
                group = r["battleGroupId"]
                rows.append([area, group, r["encountRatio"], " ".join(str(u) for u in units_of.get(group, []))])
    write_tsv("encounters.tsv", ["area", "group", "ratio", "units"], rows)
    return {r[1] for r in rows}


ENCOUNTER_BOX = re.compile(r"MapEncount(Box|Sphere|Pile)")


def encounter_boxes(by_key):
    """Every place that starts random battles (idea 30): a box or a sphere on a map, or a pile, which
    is the whole map's. A row for each area table it uses, with the terrain it is for. `battles` is the
    map's own rule from DT_MapData: "off", or a condition, or nothing."""
    rules = {}
    for path in glob.glob(os.path.join(DUMP, TABLES, "Map/MapData/DT_MapData_*.json")):
        for r in load(os.path.relpath(path, DUMP))["Rows"].values():
            rules[r["ID"]] = r.get("doEncountCondition", "") if r.get("doMovementEncount") else "off"
    area = lambda table: re.search(r"DT_(\w+)_Encount'", table["ObjectName"])[1] if table else None
    rows = []
    for entry in load("maps/index.json"):
        mid, stem = map_id(entry["path"], by_key)
        for a in load("maps/" + entry["path"]):
            found = ENCOUNTER_BOX.search(a["Type"])
            if not found:
                continue
            props = a.get("Properties") or {}
            tables = [("", area(props.get("m_pEncountDatatable")))]
            tables += [(enum(t["terrain"]), area(t.get("pEncountDatatable"))) for t in props.get("m_EncountDatatableList") or []]
            for terrain, table in tables:
                if table:
                    rows.append([mid, stem, found[1].lower(), props.get("m_Id", ""), props.get("m_Priority", ""), table,
                                 terrain, props.get("m_VisiblFlagCondition", ""), rules.get(mid, "")] + location(a))
    rows.sort(key=lambda r: (str(r[0]), r[1], str(r[3]), r[5], r[6], r[9:]))
    write_tsv("encounter_boxes.tsv", ["map", "level", "kind", "id", "priority", "area", "terrain", "visible", "battles",
                                      "x", "y", "z"], rows)


BOSS_CATEGORY = "Boss"


def event_fights(starts, random_groups):
    """
    Round 133 (v0.34.0 Stage B, docs/bosses.md section 4b): every battle group a talk row starts,
    and every group with a Boss unit that is not a random battle (`random_groups`), once per way it
    starts. Many story bosses are in the Enemy category (Wave Lopros, Slagworm, Dante), so the
    category alone misses them. A fight starts from a talk row's `encountGroupId`; `row` is that talk
    row (`party` its fixed party, if any)
    and map, actor and the rest name the map actor whose event chain reaches it (empty when
    no actor does: a story scene, a Blueprint or a battle event runs it). `win` is the group's
    battleFinishEventId; `win_flags`, `win_progress` ("counter=value") and `win_items` are what the
    win row and the rows after it (continuations and choices, not further fights) write.
    """
    rows = talk_rows()
    groups = {g["ID"]: g for g in table_rows(BATTLE_GROUPS).values()}
    finish = {gid: g.get("battleFinishEventId") for gid, g in groups.items()}
    unit_rows = {int(r["id"]): r for r in read_tsv(os.path.join(OUT, "units.tsv"))}

    def win_effects(event):
        flags, progress, items, seen, stack = [], [], [], set(), [event]
        while stack:
            e = stack.pop()
            if e in seen or e not in rows:
                continue
            seen.add(e)
            row = rows[e]
            flags += [str(f) for f in row.get("OnFlagList") or []]
            progress += [f"{p['ID']}={p['Value']}" for p in row.get("ProgressList") or []]
            items += [f"{i['ID']}:{i['Num']}" for i in row.get("ObtainItemList") or []]
            stack += [nxt for nxt, _, fight in next_rows(row, {}) if fight is None]
        return " ".join(flags), " ".join(progress), " ".join(items)

    def party(row):
        """The fight row's fixed party (OverwriteBattleParty): Lasswell's duel is Rain alone."""
        return " ".join(str(u) for u in row.get("OverwriteBattleParty") or [])

    talk_started = {row.get("encountGroupId") for row in rows.values()}
    bosses = {}
    for gid, g in groups.items():
        members = [unit_rows[u] for u in g.get("UnitIdList") or [] if u in unit_rows]
        has_boss = any(m["category"] == BOSS_CATEGORY for m in members)
        if members and (gid in talk_started or (has_boss and gid not in random_groups)):
            level = max(int(m["level"]) for m in members)
            win = g.get("battleFinishEventId") or "None"
            bosses[gid] = [gid, " / ".join(dict.fromkeys(m["name"] for m in members)), str(has_boss).lower(), level,
                           g.get("battleEventId", -1), win, g.get("battleFinishLoseEventId") or "None",
                           str(bool(g.get("CanEscape"))).lower(), *win_effects(win)]
    out, reached = {}, set()
    for s, event, row, fights, conds, at in walk(starts, rows, finish):
        gid = row.get("encountGroupId", -1)
        if gid in bosses:
            reached.add((gid, event))
            key = (gid, event, s["map"], s["uid"], s["level"], s["event"])
            out.setdefault(key, bosses[gid] + [event, party(row), s["map"], s["level"], s["actor"], s["uid"], s["event"],
                                               s["visible"], s["condition"], " ".join(conds), at] + s["where"])
    no_actor = ["", "", "", "", "", "", "", "", "", "", "", ""]
    for event, row in rows.items():
        gid = row.get("encountGroupId", -1)
        if gid in bosses and (gid, event) not in reached:
            out[(gid, event)] = bosses[gid] + [event, party(row)] + no_actor
    started = {k[0] for k in out}
    for gid, boss in bosses.items():
        if gid not in started:
            out[(gid,)] = boss + ["", ""] + no_actor
    write_tsv("event_fights.tsv", ["group", "units", "boss", "level", "battle_event", "win", "lose", "escape",
                                   "win_flags", "win_progress", "win_items", "row", "party", "map", "level_name", "actor", "uid",
                                   "start", "visible", "condition", "chain", "at", "x", "y", "z"],
              sorted(out.values(), key=lambda r: (r[0], r[11], str(r[13]), str(r[16]), r[17])))


# Round 97 (the user): the game's one-time NPC gifts (the old man in the Commercial District with
# the Lunar Sword and the Brigandine). Each gift row sets its own flag in this range.
GIFT_FLAGS = set(range(1400, 1414))


def npc_gifts(starts):
    """gifts.tsv: each talk row that gives items and sets a gift flag, with the actor leading to it."""
    rows = talk_rows()

    def next_rows(row):
        for e in row.get("ContinuousEventList") or []:
            yield e.get("EventId"), e.get("Condition", "")
        for c in row.get("ChoicesBranchEventList") or []:
            for e in c.get("EventList") or []:
                yield e.get("EventId"), e.get("Condition", "")

    out = {}
    for s in starts:
        stack, seen = [(s["event"], ())], set()
        while stack:
            event, conds = stack.pop()
            if event in seen or event not in rows:
                continue
            seen.add(event)
            row = rows[event]
            flags = sorted(set(row.get("OnFlagList") or []) & GIFT_FLAGS)
            if flags and row.get("ObtainItemList"):
                out.setdefault((flags[0], event), [flags[0], event, s["map"], s["level"], s["actor"], s["uid"]]
                               + s["where"][:2] + [s["visible"], s["condition"], " ".join(conds), gifts(row)])
            for nxt, cond in next_rows(row):
                stack.append((nxt, conds + ((cond,) if cond else ())))
    write_tsv("gifts.tsv", ["flag", "row", "map", "level", "actor", "uid", "x", "y", "visible", "condition", "chain", "gifts"],
              sorted(out.values()))


# ---------------------------------------------------------------- comparison with data/*.tsv

def check(item_rows, chest_rows, field_rows, box_rows):
    problems = 0
    unmapped = sorted({r[9] for r in field_rows if r[1] == ""} | {r[5] for r in box_rows if r[0] == ""})
    if unmapped:
        print(f"\nlevels with field items or chests but no map id: {' '.join(unmapped)}")

    # data/item_names.tsv (from FFR-Randomizer) was retired once the dump replaced it;
    # an old copy is still compared if one is there.
    names_path = os.path.join(DATA, "item_names.tsv")
    if os.path.exists(names_path):
        names = {int(r["id"]): r["name"] for r in read_tsv(names_path)}
        game = {int(r[0]): r[4] for r in item_rows}
        missing = sorted(set(game) - set(names))
        extra = sorted(set(names) - set(game))
        renamed = sorted(i for i in set(game) & set(names) if game[i] != names[i])
        print(f"\nitem_names.tsv: {len(names)} ids, game: {len(game)} ids")
        for i in missing:
            print(f"  missing from item_names.tsv: {i} {game[i]}")
        for i in extra:
            print(f"  not in the game tables: {i} {names[i]}")
        for i in renamed:
            print(f"  name differs: {i} item_names.tsv={names[i]!r} game={game[i]!r}")
        problems += len(missing) + len(extra) + len(renamed)

    ours = {(r["mapId"], r["ID"]): r for r in read_tsv(os.path.join(DATA, "chests.tsv"))}
    cols = CHEST_COLUMNS
    dumped = {(str(r[1]), str(r[2])): dict(zip(cols, map(str, r))) for r in chest_rows}
    print(f"\nchests.tsv: {len(ours)} rows, game: {len(dumped)} rows")
    for k in sorted(set(dumped) - set(ours)):
        print(f"  missing from chests.tsv: {dumped[k]['row']}")
    for k in sorted(set(ours) - set(dumped)):
        print(f"  not in the game tables: {ours[k]['row']}")
    for k in sorted(set(ours) & set(dumped)):
        diff = [c for c in cols if ours[k][c] != dumped[k][c]]
        if diff:
            print(f"  differs: {ours[k]['row']}: " + ", ".join(f"{c} {ours[k][c]} -> {dumped[k][c]}" for c in diff))
            problems += 1
    problems += len(set(dumped) ^ set(ours))

    # Placed boxes against table rows (box_matches). tools/gen_apworld_data.py reads the
    # boxes column: a row with no box is not a location.
    boxes_by_row = {r[0]: [b for b in box_rows if box_matches(r, b)] for r in chest_rows}
    matched = {id(b) for bs in boxes_by_row.values() for b in bs}
    print(f"\ntreasure box actors: {len(box_rows)}, table rows with a box: "
          f"{sum(1 for bs in boxes_by_row.values() if bs)} of {len(chest_rows)}")
    for r in chest_rows:
        if not boxes_by_row[r[0]]:
            print(f"  table row with no box on any map: {r[0]} (map {r[1]}, item {r[3]}, gil {r[5]})")
    for b in box_rows:
        if id(b) not in matched:
            print(f"  box with no table row: map {b[0]} ID {b[1]} uid {b[2]} on {b[5]} ({b[3]})")
    for row, bs in sorted(boxes_by_row.items()):
        if len(bs) > 1:
            print(f"  one row, {len(bs)} boxes: {row} on " + ", ".join(f"{b[5]} uid {b[2]}" for b in bs))

    seen = {(r["map"], r["uid"]): r for r in read_tsv(os.path.join(DATA, "shinies.tsv"))}
    placed = {(str(r[1]), str(r[2])): r for r in field_rows}
    print(f"\nshinies.tsv: {len(seen)} seen in game, dump: {len(placed)} placed field items "
          f"({sum(1 for r in field_rows if r[0] == 'shiny')} with an item)")
    for k in sorted(set(seen) - set(placed)):
        print(f"  seen in game but not placed on a map: map {k[0]} uid {k[1]} ({seen[k]['row']})")
        problems += 1
    for k in sorted(set(seen) & set(placed)):
        s, p = seen[k], placed[k]
        if s["item"] != str(p[4]) or s["row"] != p[3]:
            print(f"  differs: map {k[0]} uid {k[1]}: seen {s['row']} item {s['item']}, placed {p[3]} item {p[4]}")
            problems += 1
    print(f"  not seen in game yet: {len(set(placed) - set(seen))}")
    return problems


LAND_CAPTURE = "assets/FFRS/Content/Datatable/Map/Land/DA_MapLandCapture.json"


def texture_path(asset_path):
    """/Game/UI/Textures/MapCapture/Wld/Wld_1.Wld_1 -> UI/Textures/MapCapture/Wld/Wld_1"""
    return asset_path.split(".")[0][len("/Game/"):] if asset_path else ""


def land_capture():
    """Idea 47 (PR #3 review): the map pictures' places, so the pins can be built from the repo.
    `texture` is the shipping picture, or the Debug one where the map has only that."""
    if not os.path.exists(os.path.join(DUMP, LAND_CAPTURE)):
        print("land_capture.tsv: skipped, no dump/" + LAND_CAPTURE + " (dump_game all writes it)")
        return []
    rows = []
    for m in load(LAND_CAPTURE)[0]["Properties"]["MapLandCaptureDataMap"]:
        for a in m["Value"]["AreaLandCaptureDataMap"]:
            v = a["Value"]
            tex = {e["Key"].split("::")[-1]: e["Value"]["AssetPathName"] for e in v.get("LandTextureMap", [])}
            rows.append([int(m["Key"]), int(a["Key"]), texture_path(tex.get("Shipping") or tex.get("Development")),
                         v["WorldLocation"]["X"], v["WorldLocation"]["Y"], v["BoxSize"]["X"], v["BoxSize"]["Y"],
                         v["BasePriolity"], v["CaptureCameraHeight"]])
    rows.sort(key=lambda r: (r[0], r[1]))
    write_tsv("land_capture.tsv", ["map", "area", "texture", "world_x", "world_y", "box_x", "box_y",
                                   "priority", "camera_height"], rows)
    return rows


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="compare with data/*.tsv")
    args = parser.parse_args()
    if not os.path.exists(os.path.join(DUMP, "manifest.json")):
        sys.exit("No dump/ yet. Run: dotnet run --project tools/dump_game -- all")
    item_rows = items()
    units()
    shard_chests()
    by_key = maps()
    shops()
    capabilities()
    party_skills()
    vision_awakening()
    vision_mastery()
    field_rows, box_rows, starts = actors(by_key)
    chest_rows = chests(box_rows)
    quests(starts)
    npc_gifts(starts)
    board_quests()
    event_fights(starts, encounters())
    encounter_boxes(by_key)
    land_capture()
    if args.check:
        problems = check(item_rows, chest_rows, field_rows, box_rows)
        print(f"\n{problems} differences")


if __name__ == "__main__":
    main()

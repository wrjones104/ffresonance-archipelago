"""Generates apworld/ff_resonance/data.py from the tables in data/.

    python tools/gen_apworld_data.py

Inputs, from the game's own files (tools/dump_game, then tools/gen_from_dump.py):
    data/game/items.tsv            item id -> English name
    data/game/chests.tsv           every chest table row, with the placed boxes that are its box
    data/game/field_items.tsv      every field item (shiny) placed on a map
And from play:
    data/shinies.tsv               shinies seen in game (the mod's seen.tsv): marks a shiny "seen"
And by hand, from the dump (docs/bosses.md):
    data/bosses.tsv                boss fights that are locations: battle group, win flag, map, kind
    data/quests.tsv                side quests that are locations (docs/side_quests.md): counter,
                                   the reward row's value, reward rows, quests before it, the party
                                   size it needs; with data/game/quests.tsv
                                   and data/game/quest_steps.tsv from the dump
    data/merchant_ships.tsv        the merchant ships' one-time sales (round 136)
    data/pool_additions.tsv        items no location holds, added to the pool in place of filler
                                   (IDEAS.md, idea 48)

A chest table row is a location only when a box for it is placed on some map (the boxes
column; gen_from_dump.box_matches says how a box is matched to its row). The rounds agree:
map 3000 showed boxes 1-6 in round 1 and never row 0, which has no box. Rows with no box
(for example all of map 10050, a dungeon the game does not ship) go to NO_BOX and are not
locations.

Which items move: the same kinds FFR-Randomizer moves (consumables, equipment, seeds), plus
gil. Those are told apart by id range, read off the item tables: consumables and scrolls are
below 1000, equipment is 10000-12999, visions are 13000s, and valuables, key items and
artifacts are 20000 and up. A chest or shiny holding anything else keeps its vanilla content
and is not a location. The mod's chest blanking uses the same rule (SHUFFLE_ID_LIMIT).

Ids are derived from the game's own keys, so they never change between data refreshes:
    chest location  1_000_000_000 + row mapId * 1000 + row ID
    shiny location  2_000_000_000 + map * 1000 + uid
    item            item id * 1000 + count     (e.g. Potion x3 -> 1003)
    gil             900_000_000 + amount
    boss location   4_000_000_000 + battle group
    quest location  6_000_000_000 + the quest's id in the quest log
"""

import collections
import csv
import itertools
import math
import os
import pprint
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "apworld", "ff_resonance", "data.py")
FIELD_ITEMS_LUA = os.path.join(ROOT, "FFRArchipelago", "Scripts", "field_items.lua")

SHUFFLE_ID_LIMIT = 13000          # item ids at or above this never move (visions, key items)
# Round 97 (the user): key items whose own spots are locations, holding the item there: the
# Research Center Ruins' lab key cards (shinies 3220:32, 33 and 37). The pool has each once.
SHUFFLED_KEY_ITEMS = {20009, 20010, 20011}
MAGICITE_IDS = (25000, 25002)     # except these (the mod blanks them too)
CRYSTAL_LOCATION_BASE = 3_000_000_000    # + the sanctum's map id
TABLET_SHARD = 25004              # a shiny holding one is a location of its own kind (round 47)
# Round 133 (the user): Adamantite is in the pool (Aileen's forge), so the three chests and the radar
# treasure that hold one are locations and their copies go into the pool, as the key item's does.
ADAMANTITE = 20016
CONSUMABLE_LIMIT = 1000

# Round 59: a boss fight is a location (data/bosses.tsv). Round 97 (the user): every boss, story,
# cave master or optional, holds a shuffled item, and gives a Crystal Fragment too: a second
# location with the fragment locked on it, checked by the same win.
BOSS_LOCATION_BASE = 4_000_000_000       # + the battle group
FRAGMENT_LOCATION_BASE = 7_000_000_000   # + the battle group
# Round 97 (the user): the one-time NPC gifts (data/game/gifts.tsv) are locations, always on. One
# location per NPC: its first item is the location's vanilla, a second goes into the pool in place
# of a filler. The Magi-tenna's NPC, like the chests that hold a radar part, is a location with the
# radar treasures, and puts a Potion in the pool.
GIFT_LOCATION_BASE = 8_000_000_000       # + the gift's flag
# Gifts that need a place first: the Pharm cat's needs the Mysidia cat talked to (flag 1412).
GIFT_NEEDS_AREA = {1413: "Mysidia"}
# Round 98 (the user): not found at story 8000 after talking to every NPC there. The Ether NPC
# in the Commercial District (1407) and the Mist Potion NPC in Grandshelt Castle (1409, a map of
# the chapter 1 castle) may need an earlier story state. The Zoldaad Dungeon gift (1403) is also
# unreachable in an 8000 story save. Left out until one is found.
GIFTS_NOT_FOUND = {1403, 1407, 1409}
GIFTS_LUA = os.path.join(ROOT, "FFRArchipelago", "Scripts", "gifts.lua")
FRAGMENT_ITEM = 600_000_001
FRAGMENT_NAME = "Crystal Fragment"
# Round 67: the Chocobo, the game's Choboco Saddle (an artifact, 30002), which the game checks.
CHOCOBO_GAME_ID = 30002
CHOCOBO_ITEM = CHOCOBO_GAME_ID * 1000 + 1
# Round 72: the airship radar's 13 treasures (data/radar.tsv, IDEAS.md idea 32) are locations, and
# a Progressive Radar (the Magi-tenna, 27006, given again for each step) opens them by tier.
RADAR_LOCATION_BASE = 5_000_000_000      # + the treasure's number
RADAR_GAME_ID = 27006
RADAR_ITEM = RADAR_GAME_ID * 1000 + 2
RADAR_PARTS = [27006001, 27007001, 27008001]   # the three parts, which the Progressive Radar replaces
# Round 75: Mt. Reizan's chest holds the Resonance Stone. With the radar's treasures on it is a
# location, and the mod empties it; the pool gets a Potion in its place.
RADAR_PART_GAME_IDS = {ap_id // 1000 for ap_id in RADAR_PARTS}
POTION = 1
# Round 69: the airship as an item is an event flag the mod gives the airship's spawn condition.
# Its AP id is numbered like the continent unlocks, which are flags too.
AIRSHIP_FLAG = 1431

CHEST_LOCATION_BASE = 1_000_000_000
SHINY_LOCATION_BASE = 2_000_000_000
GIL_ITEM_BASE = 900_000_000

# Region codes in the chest table's row names (Dng_01Gra_40_0 = dungeon, region 01 "Gra").
REGION_NAMES = {
    "Gra": "Grandshelt",
    "Lan": "Lanzelt",           # the island column of DT_MapData (data/game/maps.tsv)
    "Kol": "Kolobos",
    "Dir": "Dirnado",
    "Old": "Olderion",
    "Zol": "Zoldaad",
    "Mys": "Mysidia",
    "Gro": "Gronoa",
    "Pha": "Pharm",
    "Cry": "Crystal Tower",
}
WORLD_MAP = 1000


def read_tsv(name):
    with open(os.path.join(DATA, name), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))




def item_kind(item_id: int, money: int) -> str | None:
    if item_id < 0:
        return "gil" if money > 0 else None
    # Round 45: chests with Magicite are shuffled. Round 74: shinies with Magicite too (two on the
    # world map held a Magicite Shard that a tester found not shuffled).
    if MAGICITE_IDS[0] <= item_id <= MAGICITE_IDS[1]:
        return "magicite"
    if item_id == TABLET_SHARD:
        return "shard"
    if item_id in (ADAMANTITE, GAIA_HAMMER):
        return "key"
    if item_id < CONSUMABLE_LIMIT:
        return "consumable"
    if 10000 <= item_id < SHUFFLE_ID_LIMIT:
        return "equipment"
    return None


def ascii_name(name: str) -> str:
    """The game writes apostrophes as U+2019; names players type in hints use the plain one."""
    return name.replace("’", "'")


def chest_region(row: str) -> str:
    """'Grandshelt' from 'Dng_01Gra_40_0'."""
    code = row.split("_")[1][2:]
    return REGION_NAMES.get(code, code)


def chest_place(row: str, map_id: int, maps: dict[int, dict]) -> str:
    """
    The English map name a chest row is on: its row's mapId in DT_MapData, else the map whose
    key matches the row's table (Town_01Gra_02 -> 01Gra_02), else the region and area code.
    A name the game uses in several regions ("Dungeon") gets its region in front.
    """
    table = row.rsplit("_", 1)[0]
    key = "_".join(table.split("_")[1:3])
    name = (maps.get(map_id) or {}).get("name") or next(
        (m["name"] for m in maps.values() if m["key"] == key and m["name"]), "")
    region = chest_region(row)
    if not name:
        kind = {"Dng": "Dungeon", "Town": "Town"}.get(table.split("_")[0], table.split("_")[0])
        return f"{region} {kind} {key.split('_', 1)[-1]}"
    if name in GENERIC_PLACE_NAMES:
        name = f"{region} {name}"
    return ascii_name(name)


GENERIC_PLACE_NAMES = {"Dungeon", "Shipyard", "Slums"}

# Progression items (world 0.3.0).
UNIT_ITEM_BASE = 800_000_000       # AP id of a party member: base + unit id
CONTINENT_ITEM_BASE = 700_000_000  # AP id of a continent's unlock: base + its event flag
# Round 143 (the user): with the espers on, each esper whose fight is a location is an item. Its
# game id is the summon ability its win row adds to both Finas (AbilitySettings in the talk tables).
# Part two: Carbuncle and Leviathan too, whose summons come at the end of a quest.
ESPER_ITEM_BASE = 950_000_000      # AP id of an esper: base + its summon ability
ESPERS = {430980: "Siren", 431010: "Ramuh", 431040: "Titan", 430990: "Ifrit", 431000: "Shiva", 431030: "Odin",
          431020: "Carbuncle", 431060: "Leviathan", 431050: "Bahamut"}
# Carbuncle's quest (counter 45: the Ruby Cave stele, three Ruby Fragments on Olderion's world map,
# the stele again) ends in Summon660_Carbuncle_05, which sets flag 91: a location with the espers on.
# Leviathan's is Nichol's Duty, a side quest location already.
SUMMON_LOCATION_BASE = 6_300_000_000     # + the summon's flag
# Maps with no route on the open world start (world 0.4.0, from data/game/transitions.tsv and the
# talk event table). Their chests held filler only, until play showed most of them open: the
# Earth Shrine's inner part (3000, round 44), Fina's Psyche (3211, 3212, behind Tellus, round 71)
# and the Imperial Residences (2113, by the Zoldaad streetcar, round 72). The burning Grandshelt
# Castle (3020) is the prologue's and cannot be entered at story 8000. Round 72: its chests are
# no locations at all, as a location no one can open only inflates the count (the user).
# Round 73: the attacked Old Town of Olderion (3090) is chapter 3's. Olderion's door to it opens
# only at story 3050 to 3085, and the user found no way in.
NO_ROUTE_MAPS = {3020, 3090}
# Round 72: single chests with no route at story 8000. Grandshelt Castle's chest row 1 (box uid 63,
# at (-30195, 8095) on map 2012) is in a room the user could not find after searching the castle:
# most likely one the story passes through and the castle closes later.
NO_ROUTE_CHESTS = {"chest:2012:1"}
# Places behind boss fights: their locations need what each of those bosses needs (the highest
# tier). Round 71 (the user): Fina's Psyche (maps 3210 to 3212) is reached past Tellus in the Tower
# of Mysidia. Round 72 (the user): Sanctissimus Shrine's chests and shards (3250) are past its first
# three fights, Archaeoaevis, Dad Bomb and Test Rider.
# Round 78 (the user): every chest in Dragon's Maw (3010) is past Intangir, airship or not. Its
# Tablet Shard and the Rogue Magitek Weapon are too.
# Round 158: the Battlefield (10042) is reached through Fina's Psyche (3210's door 18, then 10044).
# Wandering Lands (3270, 3272) lies past Tellus in the Forest Path (9048).
AFTER_BOSS = {3210: [9038], 3211: [9038], 3212: [9038], 10042: [9038], 10044: [9038], 3250: [9075, 9074, 9073],
              3010: [7042], 3270: [9048], 3272: [9048]}
# Round 158: a boss's place where its map's own name would mislead: the Battlefield is a memory
# inside Fina's Psyche.
BOSS_PLACES = {10042: "Fina's Psyche"}
# Single locations behind a boss fight, where the rest of their map is not. Round 73: the Crystal
# Tower's third section is past Behemoth (9051). Its door (transition 11, at story 8020) leads to
# the room at y -125400, and that room's other door to the section around (8000, -58000). These
# are the chests and shard there. The first two sections need only the way in (the user).
AFTER_BOSS_KEYS = {9051: {"chest:3280:2", "chest:3280:5", "chest:3280:6", "chest:3280:7", "chest:3280:8",
                          "shiny:3280:126"},
                   # Round 74, from positions. Tower of Mysidia Chest 3 is on the top floor (z 11247), past
                   # Tellus's trigger (z 10950); a tester found it in logic without Tellus.
                   9038: {"chest:3200:2"},
                   # Round 137 (the user): Mysidia, Ever Blooming moves on only once Byblos is beaten.
                   9035: {"quest:7"},
                   # Round 137 (the user): the islet ESE of Dragon's Maw is reached only through it,
                   # past both its bosses; the airship cannot land there.
                   7042: {"shiny:1000:149"}, 7057: {"shiny:1000:149"},
                   # Nameless Ruins Chest 4 is on the upper floor, up the stairs that Tellus's door is.
                   9031: {"chest:3180:3"},
                   # Round 77 (a pre-release player): the Nameless Ruins' south half is past both barriers,
                   # the blocking bases at y -11975 (flag 527, Iron Giant) and y -15996 (flag 526, Liquid
                   # Flame). Chest 2 and Shard 14 are at y -27000, and Tellus's door at y -25500. Chest 5,
                   # the safe by the entrance, opens from the statue puzzle, whose Abyss statue is past them.
                   **{group: {"chest:3180:1", "chest:3180:3", "chest:3180:4", "shiny:3180:14", "boss:9031"}
                      for group in (9088, 9089)},
                   # Earth Shrine Chests 4 to 6 (x 14900) are past Belmodar's triggers (x 11592 to 11767).
                   9004: {"chest:3000:4", "chest:3000:5", "chest:3000:6"},
                   # Forest Path's North Woods checks lie past Tellus (9048).
                   9048: {"chest:3271:1", "shiny:3271:1"}}
# Round 74: places past a boss fight on the world map. A tester found them in logic with a party
# the boss would beat. Each entry gives the world-map doors on the boss's far side and more maps:
# every location on those maps and on the maps their doors lead to is past the boss, and so are
# the location keys given. "airship" is whether the airship can fly past the boss instead.
FAR_SIDE = {
    # Lux on the Rugged Mountain Path (map 3230) stands before its upper door (world-map door 37).
    # Past her is Gronoa's south-west plateau at z 1275 to 1710: the Town of Duggle (door 38), Gronoa
    # Shrine (39), Sanctissimus Shrine (40), Necromonarch Cave (99) and World Map Shinies 161 to 166.
    # Gaberada's side is low, at z 610 to 880. The airship cannot land on the plateau (the tester).
    # Round 204 (the user): Odin's Shadow waits there too, at (16685, -17063), z 1329, and Bahamut's
    # trial (9914) needs him beaten.
    9039: {"doors": {38, 39, 40, 99}, "maps": set(),
           "keys": {f"shiny:1000:{uid}" for uid in range(161, 167)} | {"boss:9913", "boss:9914"}, "airship": False},
    # Ignis at the top of Mt. Reizan (map 3260, z 5082) stands by its upper door (world-map door 29);
    # all its chests are below him. Past him is Pharm's plateau at z 1110 to 1350: Lake Ryusei
    # (door 30), the Wandering Lands (64) and the Forest Path (65, 66). Not known whether the airship
    # lands there, so it does not count.
    9046: {"doors": {30, 64, 65, 66}, "maps": set(), "keys": set(), "airship": False},
    # Intangir's blocking box (flag 928) in Dragon's Maw is near its south door, the one most of Pharm
    # walks to. The tester went through Dragon's Maw after beating Intangir, to World Map Shiny 149
    # by the north door. The north side is reached from the air. Dragon's Maw itself needs Intangir
    # whichever way in (AFTER_BOSS, round 78).
    7042: {"doors": set(), "maps": set(), "keys": {"shiny:1000:149"}, "airship": True},
}
# Places that on foot lie past a boss, which the airship flies over. Round 73 (the user): from
# Dilmagia, where the Dirnado start and the ferry arrive, Liquid Thunder on Mt. Thunderclap's
# summit blocks the way to the rest of Dirnado. Only Dilmagia (maps 2060 and 2061), Mt.
# Thunderclap Shard 22 and the fight itself are this side of it.
PAST_BOSS_ON_FOOT = {9083: ("Dirnado", {2060, 2061}, {"shiny:3050:22", "boss:9083"})}
# Round 73: the gear shops open at story 8000, and the town map each is in (data/game/shops.tsv).
# The town names the shop in its location names. Left out: the burning Grandshelt's, Zoldaad's from
# before its chapter is cleared, the airship's of chapters 5 to 7, the Colosseum's (they open with
# its proofs) and Sanctissimus Shrine's. AIRSHIP_SHOP is the airship's own, from chapter 8.
# Round 141 (a tester): Olderion's "Armor and Accessory Shop" (8003) is a list no NPC opens; its
# counter opens the armor (4018) and accessory (6011) lists. Every 8000s list but the Colosseum's and
# Zoldaad's before its clear is unused like that, and the Slums' shops go when Zoldaad is freed. A
# slot is a location only if an NPC opens its shop at the open start (OPEN_SHOPS, from the maps).
AIRSHIP_SHOP = 0
SHOP_MAPS = {
    2001: 2000, 2002: 2010, 2004: 2030, 2005: 2060, 2006: 2050, 2007: 2040, 2008: 2070, 2009: 2090,
    2010: 2110, 2011: 2130, 2012: 2140, 2014: 2170, 2016: 2150, 2017: 2160, 2019: AIRSHIP_SHOP,
    2021: 2120,
    4001: 2000, 4002: 2010, 4005: 2040, 4006: 2060, 4007: 2050, 4009: 2120, 4012: AIRSHIP_SHOP,
    4013: 2150, 4014: 2160, 4017: 2030, 4018: 2070, 4019: 2090, 4020: 2110, 4021: 2130, 4022: 2140, 4023: 2170,
    6001: 2000, 6003: 2010, 6005: 2120, 6008: AIRSHIP_SHOP, 6010: 2030, 6011: 2070, 6012: 2090,
    6013: 2110, 6014: 2130, 6015: 2140, 6016: 2170,
}
AIRSHIP_AREA = "Airship"
# Shopsanity (v0.34.0 Stage C, the user 2026-12-01): every slot of a shop open at story 8000 is a
# location holding its own item, keyed by shop and item (the save's `shop` list keeps a purchase by
# both). The item shops by their names, as SHOP_MAPS: a town and the chapter. Left out: the chapter
# 5 to 7 airship's, the burning Grandshelt's, the Earth Shrine entrance's, Zoldaad's from before its
# chapter is cleared, Sian's from before chapter 6 is cleared, and Felicitas's "街" list (6), as its
# gear lists are all "町" (8). The Colosseum's shops open with its Proofs of Victory: each slot needs
# Arena rank 1 cleared, and a slot tested on a later proof that rank too.
ITEM_SHOP_MAPS = {25: AIRSHIP_SHOP, 1: 2000, 4: 2010, 7: 2030, 8: 2040, 9: 2060, 10: 2070, 11: 2090,
                  12: 2100, 13: 2110, 15: 2120, 17: 2130, 18: 2140, 20: 2150, 21: 2160, 22: 2170,
                  26: 2102, 27: 2050}
COLOSSEUM_SHOPS = {28: 2016, 2022: 2016, 4015: 2016, 6009: 2016}
# A Colosseum slot's proof test names the rank's first-clear flag (116 to 119); its rank's last fight.
PROOF_FLAG_RANK = {116: 9704, 117: 9709, 118: 9715, 119: 9720}
SHOP_LOCATION_BASE = 9_000_000_000   # + shop * 100_000 + item
# The story counter on the open world start. A shiny whose condition is false there is not out.
OPEN_START_STORY = 8000
# Idea 28 (round 189): shuffled party skills. A skill item's AP id is base + unit * 1,000,000 + the
# skill, and so is its location's; a progressive skill item's is base + unit.
SKILL_ITEM_BASE = 2_000_000_000
PROGRESSIVE_SKILL_BASE = 960_000_000
SKILL_LOCATION_BASE = 10_000_000_000
# Archwitch Fina's End Witching Hour only ends Witching Hour, which she learns at the same level:
# it comes with it.
SKILL_BUNDLES = {408150: 408090}
SKILLS_LUA = os.path.join(ROOT, "FFRArchipelago", "Scripts", "skills.lua")
# Idea 28 (round 198): Vision awakening. Each Vision's awakenings 1 to 3 are locations, sent as the
# moogle raises it, and its items switch that row's skills on (awakening.lua). A progressive item's
# AP id is base + vision * 10, one level's base + vision * 10 + level; the game id the mod gets is
# the same without the base. A location's id is its own base + vision * 10 + level.
AWAKEN_ITEM_BASE = 970_000_000
AWAKEN_LOCATION_BASE = 6_400_000_000
AWAKEN_LEVELS = (1, 2, 3)
# Idea 28 (round 206): the Mastery Ranks with a skill. A rank's item and location are its base + who *
# 1_000_000 + vision * 10 + rank, where who is the member's unit id less 1000, or 0 for one that any
# member earns or uses. The game id the mod gets is unit * 1_000_000 + vision * 10 + rank, unit 0 for any.
# Rank 0 is a progressive item (round 222): the Vision's next rank with a skill.
RANK_ITEM_BASE = 980_000_000
RANK_LOCATION_BASE = 6_500_000_000
# Idea 30 (round 226): Librasanity. An enemy's location is its base + the unit id, which is its record
# in the save too. LIBRA_ITEM teaches the whole party Libra; an MRP item's id is its base + the MRP.
SCAN_LOCATION_BASE = 11_000_000_000
LIBRA = 210220
LIBRA_ITEM = 990_000_001
MRP_ITEM_BASE = 991_000_000
MRP_SIZES = (50, 150, 400)
# Idea 20 (round 230): a trap item's id is its base + the skill an enemy casts on the whole party
# (DT_SkillData). The mod's traps.lua has the same twelve.
TRAP_ITEM_BASE = 992_000_000
TRAP_SKILLS = {"Bad Breath": 505020, "Slow": 230160, "Poison": 225180, "Blind": 235010, "Silence": 235020,
               "Sleep": 235000, "Confusion": 235070, "Berserk": 235080, "Debrave": 235050, "Defaith": 235060,
               "Deprotect": 235030, "Deshell": 235040}
# Gil amounts the filler has beside those the game's own chests hold.
FILLER_GIL = (1000, 5000)
SCANS_LUA = os.path.join(ROOT, "FFRArchipelago", "Scripts", "scans.lua")
# An enemy met in fewer than one battle in ten, even where it is most common, holds only filler.
RARE_SCAN = 0.1
# Maps whose battles do not count: the Crystal Tower's stairs (3281) are past the final boss lock,
# 5181 is an event's copy of the Wandering Lands, and Fina's Psyche leads to 10042 and 10044 only.
SCAN_SKIPPED_MAPS = {3281, 5181, 10040, 10041}
# Fina's Psyche is entered from the Tower of Mysidia (AFTER_BOSS has its boss).
SCAN_MAP_AREAS = {10042: "Mysidia", 10044: "Mysidia"}
# World-map boxes past a boss, by id: Gronoa's south-west plateau (FAR_SIDE's 9039) and Pharm's (9046).
SCAN_BOXES_PAST = {9039: {"8706", "8801", "8802", "8803"}, 9046: {"9501", "9502"}}
# The Crystal Tower's deeper battles. One of its three boxes may be before Behemoth; not known.
SCAN_AREAS_PAST = {"10Cry_Dng_02": 9051}
# Dirnado, this side of Liquid Thunder: the boxes around Dilmagia, and the way up Mt. Thunderclap.
SCAN_NEAR_BOXES, SCAN_NEAR_MAPS = {"3101", "3102"}, {3050}
# A world-map box over the others' (priority 500 and up) is a spot of its own, many of them islets. Not
# known which a walk reaches, so on foot they all count as the airship's.
SCAN_AIRSHIP_PRIORITY = 500
# Each member's level table, DT_UnitLevelParameter<name> (G.LEVEL_TABLE in game.lua).
LEVEL_TABLES = {1001: "Rain", 1002: "Lasswell", 1003: "Fina", 1004: "Lid", 1005: "Nichol", 1006: "Darkfina",
                1007: "Jake", 1008: "Sakura"}
FINAL_AREA = "Crystal Tower"
OPEN_AREA = "Open"
# The party members (data/game/units.tsv, category Playable). Archwitch Fina (1006) is a member
# of her own: the game can have both Finas at once, though the story swaps them in and out
# (round 30). The guests (1013, 1014, 1016) never stay.
PARTY_MEMBER_IDS = [1001, 1002, 1003, 1004, 1005, 1006, 1007, 1008]
# Valuables that are not key items of the US game, or not one-off items: DLC items
# (29500-29520), and the counted ones (Magicite 25000-25002, Tablet Shards 25004).
# Artifacts (DT_ArtifactItemData) are left out since round 55: the game has no screen to switch
# them, and the Bandit Cuff Links showed no effect when switched on (IDEAS.md, idea 26).
# Round 103 (the user): White Jade Stone, Black Jade Stone, Magic Tome and Tunnel Key
# (20005-20008) open nothing in an open world seed: no item test in the data uses them.
NOT_KEY_ITEMS = {25000, 25001, 25002, 25004, 29500, 29510, 29520, 20005, 20006, 20007, 20008}


def holds_at_open_start(condition: str) -> bool:
    """A map condition on the open world start: story 8000, every other counter 0, no flags."""
    if not condition:
        return True
    text = condition.replace("{progress:0}", str(OPEN_START_STORY))
    text = re.sub(r"\{progress:\d+\}", "0", text)
    text = re.sub(r"\{flag:\d+\}", "False", text)
    text = re.sub(r"\{item:\d+\}", "0", text)
    text = re.sub(r"!(?!=)", " not ", text).replace("&", " and ").replace("|", " or ")
    try:
        return bool(eval(text, {"__builtins__": {}}))     # the text is the game's own data
    except Exception:
        return True


def open_shops() -> set[int]:
    """The shop lists an NPC opens at the open world start (data/game/shop_npcs.tsv)."""
    return {int(r["shop"]) for r in read_tsv("game/shop_npcs.tsv") if holds_at_open_start(r["visible"])}


def read_continents() -> dict[str, dict]:
    """The hand-drawn continent rectangles (data/continents.tsv), which the mod holds as well."""
    out: dict[str, dict] = {}
    for r in read_tsv("continents.tsv"):
        c = out.setdefault(r["name"].capitalize(), {"flag": int(r["flag"]), "boxes": []})
        c["boxes"].append((int(r["x0"]), int(r["y0"]), int(r["x1"]), int(r["y1"])))
    return out


def continent_at(continents: dict[str, dict], x: float, y: float) -> str | None:
    for name, c in continents.items():
        if any(b[0] <= x <= b[2] and b[1] <= y <= b[3] for b in c["boxes"]):
            return name
    return None


def read_exits() -> tuple[dict[int, tuple[float, float, list[int]]], dict[int, set[int]]]:
    """The world map's doors (uid -> x, y, the maps it leads to) and the doors between other maps."""
    world_doors: dict[int, tuple[float, float, list[int]]] = {}
    edges: dict[int, set[int]] = collections.defaultdict(set)
    for r in read_tsv("game/transitions.tsv"):
        # Round 63: a door with a destination list goes to those maps, not to its toMap (the
        # sanctum doors on the world map all said 10200).
        targets = [int(m) for m in re.findall(r"(?:^|; )(\d+)", r.get("destinations") or "")]
        if not targets and r["toMap"]:
            targets = [int(r["toMap"])]
        source = int(r["map"])
        if source == WORLD_MAP and r["x"]:
            world_doors[int(r["uid"])] = (float(r["x"]), float(r["y"]), [t for t in targets if t != WORLD_MAP])
        elif source != WORLD_MAP:
            edges[source] |= {t for t in targets if t != WORLD_MAP}
    return world_doors, edges


def map_continents(continents: dict[str, dict]) -> dict[int, set[str]]:
    """The continents each map is entered from: world-map exits by position, then the exit graph."""
    reach: dict[int, set[str]] = collections.defaultdict(set)
    world_doors, edges = read_exits()
    frontier: list[int] = []
    for x, y, targets in world_doors.values():
        place = continent_at(continents, x, y)
        for target in targets if place else []:
            reach[target].add(place)
            frontier.append(target)
    while frontier:
        source = frontier.pop()
        for target in edges[source]:
            if not reach[source] <= reach[target]:
                reach[target] |= reach[source]
                frontier.append(target)
    return reach


def far_side_maps() -> dict[int, set[int]]:
    """Each FAR_SIDE boss's maps: those it lists and those its world-map doors lead to, with
    every map their doors lead to in turn."""
    world_doors, edges = read_exits()
    out: dict[int, set[int]] = {}
    for group, side in FAR_SIDE.items():
        found: set[int] = set()
        frontier = list(side["maps"]) + [t for uid in side["doors"] for t in world_doors[uid][2]]
        while frontier:
            source = frontier.pop()
            if source not in found:
                found.add(source)
                frontier += edges[source]
        out[group] = found
    return out


# Round 77: names a player can find (IDEAS.md idea 34). data/location_names.tsv lists every
# location: the old name, the generated one, and a `name` column for the user, which wins when it
# is filled in. The generator rewrites the file and keeps that column. Ids do not change.
NAMES_FILE = "location_names.tsv"
NAMES_COLUMNS = ["key", "old", "suggested", "name", "note"]
# A world-map spot is "near" a door within this many units, else a compass point from it.
NEAR_DOOR = 600
FAR_FROM_DOORS = 2500
COMPASS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def compass(dx: float, dy: float) -> str:
    """The world map's +X is north and +Y east (World Map Shiny 167 sits on Gronoa's NW peninsula)."""
    return COMPASS[int((math.degrees(math.atan2(dy, dx)) % 360 + 22.5) // 45) % 8]


def world_spot(x: float, y: float, doors: list[tuple[str, float, float]],
               continents: dict[str, dict]) -> tuple[str, str, float]:
    """The continent, a place by the nearest door ("NW of Rugged Mountain Path") and its distance."""
    land = continent_at(continents, x, y) or "Sea"
    dist, name, dx, dy = min((math.dist((x, y), (mx, my)), n, x - mx, y - my) for n, mx, my in doors)
    if name == "Sanctum of Light":
        name = f"{continent_at(continents, x - dx, y - dy) or 'Sea'} Sanctum"
    return land, (f"near {name}" if dist <= NEAR_DOOR else f"{compass(dx, dy)} of {name}"), dist


def readable_names(chests: list[dict], radar_part_chests: list[dict], shinies: list[dict],
                   tablet_shinies: list[dict], radar: list[dict], gifts: list[dict],
                   items: dict[int, dict], maps: dict[int, dict],
                   continents: dict[str, dict]) -> None:
    """Gives each chest, shiny, Tablet Shard, radar treasure and NPC gift its readable name, in place."""
    doors = []
    for x, y, targets in read_exits()[0].values():
        named = [ascii_name(maps[t]["name"]) for t in targets if t in maps and maps[t]["name"] not in ("", "Field")]
        if named:
            doors.append((named[0], x, y))
    spots = {f"shiny:{r['map']}:{r['uid']}": (float(r["x"]), float(r["y"]))
             for r in read_tsv("game/field_items.tsv") if r["kind"] == "shiny" and r["x"]}
    spots.update({f"radar:{r['n']}": (float(r["x"]), float(r["y"])) for r in read_tsv("radar.tsv")})

    suggested: dict[str, tuple[str, str]] = {}    # key -> (name, note)
    for entry in chests:
        place = entry["name"].rsplit(" Chest ", 1)[0]
        suggested[entry["key"]] = (f"{place} - {items[entry['vanilla']]['name']} Chest", "")
    places = {ascii_name(m["name"]) for m in maps.values()}
    for entry in radar_part_chests:
        # "Mt. Reizan Resonance Stone Chest": the longest map name it starts with is the place.
        words = entry["name"].removesuffix(" Chest")
        place = max((p for p in places if words.startswith(p + " ")), key=len)
        item = words[len(place) + 1:]
        suggested[entry["key"]] = (f"{place} - {item} Chest", "")
    for entry in shinies + radar:
        kind = "Shiny" if entry in shinies else "Radar Treasure"
        if entry.get("key_item"):
            name = f"{entry['area']} - {entry['region']} - {items[entry['vanilla']]['name']} Shiny"
            suggested[entry["key"]] = (name, "")
            continue
        land, where, dist = world_spot(*spots[entry["key"]], doors, continents)
        note = f"nearest door {dist:.0f} units away" if dist > FAR_FROM_DOORS else ""
        suggested[entry["key"]] = (f"{land} - {kind} {where}", note)
    by_place: dict[str, list[dict]] = collections.defaultdict(list)
    for entry in sorted(tablet_shinies, key=lambda e: e["id"]):
        by_place[entry["name"].rsplit(" Shard ", 1)[0]].append(entry)
    for place, entries in by_place.items():
        for n, entry in enumerate(entries, start=1):
            number = f" {n}" if len(entries) > 1 else ""
            suggested[entry["key"]] = (f"{place} - Tablet Shard{number}", "where in the place: needs a person")
    for entry in gifts:
        suggested[entry["key"]] = (entry["name"], "where in the place: needs a person")

    # Names that come out the same are numbered, in id order.
    everything = sorted(chests + radar_part_chests + shinies + tablet_shinies + radar + gifts, key=lambda e: e["id"])
    counts = collections.Counter(suggested[e["key"]][0] for e in everything)
    seen: collections.Counter = collections.Counter()
    for entry in everything:
        name, note = suggested[entry["key"]]
        if counts[name] > 1:
            seen[name] += 1
            suggested[entry["key"]] = (f"{name} {seen[name]}", (note + "; " if note else "") + "same place as another")

    path = os.path.join(DATA, NAMES_FILE)
    chosen = {r["key"]: r["name"].strip() for r in read_tsv(NAMES_FILE)} if os.path.exists(path) else {}
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(NAMES_COLUMNS) + "\n")
        for entry in everything:
            name, note = suggested[entry["key"]]
            own = chosen.get(entry["key"], "")
            f.write("\t".join([entry["key"], entry["name"], name, own, note]) + "\n")
            entry["name"] = own or name


# Round 78: side quests (docs/side_quests.md). data/quests.tsv, by hand, lists the quest-log
# quests that are locations: the quest's counter, the value its reward row writes (the check)
# and the reward rows the mod blanks. data/game/quest_steps.tsv gives each step's map.
QUEST_LOCATION_BASE = 6_000_000_000      # + the quest's id in the game's quest log
QUEST_SECOND_BASE = 6_100_000_000        # + the quest's id: its second reward (round 98)
QUESTS_LUA = os.path.join(ROOT, "FFRArchipelago", "Scripts", "quests.lua")
# Round 105: Aileen's forge on the airship deck (side_quests.md, section 7). It opens after Forger
# of Wills, and each of its eight weapons costs one Adamantite. Location n is the nth weapon forged.
FORGE_LOCATION_BASE = 6_200_000_000      # + n
FORGER_OF_WILLS = 23
FORGE_WEAPONS = 8
ADAMANTITE_ITEM = ADAMANTITE * 1000 + 1
AIRSHIP_MAPS = {20001, 20002}            # the airship's cabin and deck
# Round 133: the Mechabo quests' steps are quest board hunts (round 95: Ipooh kills counted once the
# board quest was ordered). A hunt needs one of the continents where its unit is met in random
# battles (data/game/encounters.tsv). Board quest 1000 (Rear Support) is a delivery of an item.
HUNT_BOARD_QUESTS = set(range(1001, 1008))
# Quest items the game never tests: each gift row moves the quest's counter, and the next step
# tests the counter (side_quests.md, section 2). They stay vanilla and out of the pool.
QUEST_ONLY_ITEMS = {20020, 20023, 20024, 20025, 20026, 20027, 20028, 20029, 20030, 20031, 20032}
# Round 108 (the key item audit): the Colosseum gives each Proof of Victory at its rank clear, at any
# story. A proof only opens stock in the Colosseum's shop, and no location needs one.
COLOSSEUM_PROOFS = {29000, 29001, 29002, 29003}
ARENA_FIRST_CLEAR = 115                  # rank N's first clear sets flag 115 + N
# Round 135: the Chamber of Arms' first awakenings a seed can hold the base weapon for: battle group
# -> base weapon. Round 136: the Tome's and the Cloak's, which the merchant ships sell. Round 137:
# the Greatsword and the Cuirass, from the Arena. 2026-12-21: the Bow (Dabih), from Chloe's event,
# a side quest location (docs/bosses.md, Chamber of Arms).
TWELVE_ARMS = {9932: 10298, 9929: 10497, 9927: 10798, 9922: 10898, 9945: 10697, 9934: 11098, 9940: 12098,
               9924: 10598, 9943: 11598, 9957: 10198, 9954: 11398, 9952: 10398}
# Round 137 (the user): each Arena battle's first-time reward is a location (data/arena_battles.tsv),
# with the ranks up to arena_ranks. The Greatsword and the Cuirass come from there.
ARENA_BATTLE_BASE = 8_600_000_000        # + the battle's ID (0 to 19)
COLOSSEUM = 2016
ARENA_RANK_GROUPS = {1: 9704, 2: 9709, 3: 9715, 4: 9720}
# Round 136 (the user, 2026-11-30): the Gaia Hammer is a key item in the pool with the espers on, as
# Titan's rock needs it. In the game only the Arena's rank 2 first clear gives it.
GAIA_HAMMER = 10499
TITAN = 9909
# Round 153: Bahamut's chain starts in the airship's cabin (00Com_01's startupEventList) once flags
# 91 to 97 are on: Carbuncle's quest, Ramuh, Leviathan (Nichol's Duty), Ifrit, Shiva, Titan and Odin.
BAHAMUT = 9914
BAHAMUT_ESPERS = [9908, 9909, 9910, 9911, 9913]
BAHAMUT_QUESTS = ["quest:4"]
CARBUNCLE_AREA = "Olderion"
# Round 136: the merchant ships' one-time sales (data/merchant_ships.tsv), behind their own option.
# Ship 5 sells a radar part and shows only once the radar quest reaches it: left out.
SHIP_LOCATION_BASE = 8_500_000_000       # + the sale's flag


def quest_name(name: str) -> str:
    return "Quest: " + ascii_name(name).replace("“", '"').replace("”", '"')


def quest_gifts(text: str) -> list[tuple[int, int]]:
    """'25000:1 -1:500' -> [(25000, 1), (-1, 500)]."""
    return [(int(i), int(n)) for i, n in (g.split(":") for g in text.split())]


def reward_start(steps: list[dict], counter: int) -> tuple[int, tuple[int, ...], tuple[int, ...]] | None:
    """
    The map the reward rows run on, the counter's values just before, and the flags that must be
    on then, when every reward step agrees. Round 79: Token Legacy's row sets its counter after
    its pop-ups, so the mod writes the pop-up while the counter still reads a value before.
    The values come from the chain's tests when it has them (Mog Tag's actors are visible at every
    tier, its chain picks the tier). A step runs at one value, or at several, as each Mog Tag tier
    does (0 or 10 for the first): then the flags every step needs on (Mog Tag's 545, the chase,
    which the same row clears) keep other pop-ups on that map from being taken for the quest's
    (round 88).
    """
    starts, flags = set(), None
    for s in steps:
        test = s["chain"] if "{progress:" + str(counter) + "}" in s["chain"] else s["condition"]
        found = tuple(sorted({int(v) for v in re.findall(r"\{progress:" + str(counter) + r"\}==(\d+)", test)}))
        at = s.get("at") or s["map"]
        if not found or not at:
            return None
        starts.add((int(at), found))
        needed = {int(f) for f in re.findall(r"(?<!!)\{flag:(\d+)\}", s["condition"] + " " + s["chain"])}
        flags = needed if flags is None else flags & needed
    if len(starts) != 1:
        return None
    at, found = starts.pop()
    return at, found, tuple(sorted(flags)) if len(found) > 1 else ()


def write_quests_lua(quests: list[dict], starts: dict[str, tuple[int, int] | None], items: dict[str, int],
                     seconds: dict[str, tuple[str, int]]) -> None:
    with open(QUESTS_LUA, "w", encoding="utf-8", newline="\n") as f:
        f.write("-- Generated by tools/gen_apworld_data.py from data/quests.tsv. Do not edit by hand.\n")
        f.write("-- Side quests that are locations: the check is the quest's counter at or past `value`;\n")
        f.write("-- `rows` are the reward rows the mod takes `item`, the location's vanilla item, out of.\n")
        f.write("-- `key2` and `item2`: the second reward's location and its game item (-1 for gil).\n")
        f.write("-- `map` and `before`: where the reward rows run, and the counter's value (or values) until\n")
        f.write("-- they end; `flags`, the flags that are on then too, where `before` has several values.\n")
        f.write("return {\n")
        for q in quests:
            if q["key"] not in items:
                continue
            rows = ", ".join(f'"{r}"' for r in q["rows"])
            start = starts[q["key"]]
            at = ""
            if start:
                before = str(start[1][0]) if len(start[1]) == 1 else "{ " + ", ".join(map(str, start[1])) + " }"
                at = f", map = {start[0]}, before = {before}"
                if start[2]:
                    at += ", flags = { " + ", ".join(map(str, start[2])) + " }"
            second = ""
            if q["key"] in seconds:
                second = f', key2 = "{seconds[q["key"]][0]}", item2 = {seconds[q["key"]][1]}'
            f.write(f'    {{ key = "{q["key"]}", counter = {q["counter"]}, value = {q["value"]}, item = {items[q["key"]]}{second}{at}, '
                    f'rows = {{ {rows} }} }},\n')
        f.write("}\n")


def is_japanese(name: str) -> bool:
    return any("぀" <= ch <= "ヿ" or "一" <= ch <= "鿿" for ch in name)


# Round 138 (the user): a slot sells a stand-in consumable in place of its own item, so the shop
# asks no "Equip now?" and compares no stats. Its price ratio keeps the slot's own price (the game
# charges the item's buy price times the ratio; a quarter over, so a float a hair short cannot drop
# a gil). Each shop gets consumables it does not sell, the ones no shop sells first, so no two slots
# of a shop share an item, and a bought slot back on its own item meets no stand-in of the same.
SHOP_STANDINS_FIRST = (9, 19, 28, 29, 30, 206, 600, 601, 602, 22, 23)


def write_shops_lua(shop_slots: list[dict], items: dict) -> None:
    """FFRArchipelago/Scripts/shops.lua: each shop slot's key, shop, item, the game's limit and price
    ratio, the name the shop list shows, and its stand-in with the ratio that keeps the price."""
    def quoted(text: str) -> str:
        return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'
    game = {int(r["id"]): r for r in read_tsv("game/items.tsv")}
    consumables = [i for i in SHOP_STANDINS_FIRST] + sorted(
        i for i, r in game.items() if r["table"] == "consumable" and int(r["buy"] or 0) > 0 and i not in SHOP_STANDINS_FIRST)
    sold = collections.defaultdict(set)
    for r in read_tsv("game/shops.tsv"):
        sold[int(r["shop"])].add(int(r["item"]))
    taken: dict[int, int] = collections.Counter()
    with open(os.path.join(ROOT, "FFRArchipelago", "Scripts", "shops.lua"), "w", encoding="utf-8", newline="\n") as f:
        f.write("-- Generated by tools/gen_apworld_data.py from data/game/shops.tsv: every slot of a shop open\n")
        f.write("-- at story 8000 (shopsanity, round 138). `max` and `ratio` are the game's own limit (-1: none)\n")
        f.write("-- and price ratio; `standin` is the consumable the slot sells while it is a location, at\n")
        f.write("-- `standinRatio`, which keeps the slot's own price; `standinPrice` is the stand-in's own price,\n")
        f.write("-- for a seed's price (round 163); `standinDesc` is its tooltip's text.\n")
        f.write("return {\n")
        for s in shop_slots:
            free = [i for i in consumables if i not in sold[s["shop"]]]
            standin = free[taken[s["shop"]]]
            taken[s["shop"]] += 1
            price = int(game[s["item"]]["buy"]) * s["ratio"]
            standin_ratio = (price + 0.25) / int(game[standin]["buy"])
            f.write(f'    {{ key = "{s["key"]}", shop = {s["shop"]}, item = {s["item"]}, max = {s["max"]}, '
                    f'ratio = {s["ratio"]!r}, name = {quoted(game[s["item"]]["name"])}, standin = {standin}, '
                    f'standinRatio = {standin_ratio!r}, standinPrice = {int(game[standin]["buy"])}, '
                    f'standinName = {quoted(game[standin]["name"])}, '
                    f'standinDesc = {quoted(game[standin]["description"])} }},\n')
        f.write("}\n")


def shop_kind(shop: int) -> str:
    """A shop's kind by its ID's range in DT_ShopList."""
    if shop < 2000:
        return "Item Shop"
    return {2: "Weapon Shop", 4: "Armor Shop", 6: "Accessory Shop"}[shop // 1000]


def write_gifts_lua(gifts: list[dict], ships: list[dict]) -> None:
    with open(GIFTS_LUA, "w", encoding="utf-8", newline="\n") as f:
        f.write("-- Generated by tools/gen_apworld_data.py from data/game/gifts.tsv and data/merchant_ships.tsv.\n")
        f.write("-- Do not edit by hand.\n")
        f.write("-- The NPC gifts that are locations: the check is `flag`; `row` is the talk row the mod gives\n")
        f.write("-- the stand-in; `map`, `x`, `y` where the NPC stands; `radar` marks the one that is a\n")
        f.write("-- location only with the radar treasures. A merchant ship's sale (`ship`, its actor on the\n")
        f.write("-- world map, which sails) is a location only with the seed's `cfg ships`; `offer` is its\n")
        f.write("-- offer's text row (DT_GimEv_MerchantShip) and `price` the gil it asks.\n")
        f.write("return {\n")
        for g in gifts:
            radar = ", radar = true" if g.get("radar_part") else ""
            f.write(f'    {{ key = "{g["key"]}", flag = {g["flag"]}, row = "{g["row"]}", map = {g["map"]}, '
                    f'x = {g["x"]}, y = {g["y"]}{radar} }},\n')
        for g in ships:
            f.write(f'    {{ key = "{g["key"]}", flag = {g["flag"]}, row = "{g["row"]}", map = {WORLD_MAP}, '
                    f'ship = "{g["actor"]}", price = {g["price"]}, offer = "{g["offer"]}" }},\n')
        f.write("}\n")


def read_party_skills(units: dict[int, dict]) -> list[dict]:
    """Idea 28: every party skill (data/game/party_skills.tsv), with what each does in a boss fight.
    Limit Bursts are never shuffled (the user, 2026-12-11) and have no item. A level or story skill
    is a location at its level; a Mechabo quest's is an item only. `order` is its place in its member's level order,
    which progressive skills follow."""
    caps: dict[tuple[int, int], set[str]] = collections.defaultdict(set)
    for r in read_tsv("game/capabilities.tsv"):
        if r["source"] == "party":
            caps[int(r["id"]), int(r["skill"])].add(r["capability"])
    # Round 152: boss logic's Mechamog Scan (boss_logic.MECHAMOG_SCAN), a Mechabo quest's skill.
    caps[1004, 404120].add("mechamog_scan")
    skills, order = [], collections.Counter()
    for r in read_tsv("game/party_skills.tsv"):
        unit, level, skill = int(r["unit"]), int(r["level"]), int(r["skill"])
        if skill in SKILL_BUNDLES:
            continue
        member = units[unit]["name"]
        entry = {"unit": unit, "skill": skill, "level": level, "name": ascii_name(r["name"]), "source": r["source"],
                 "also": sorted(k for k, v in SKILL_BUNDLES.items() if v == skill),
                 "caps": sorted(caps[unit, skill].union(*(caps[unit, k] for k, v in SKILL_BUNDLES.items() if v == skill)))}
        # A Limit Burst stays with its member: in the list for the logic, never an item.
        if r["kind"] == "limit_burst":
            skills.append({**entry, "limit_burst": True})
            continue
        entry["item"] = SKILL_ITEM_BASE + unit * 1_000_000 + skill
        if r["source"] != "quest":
            order[unit] += 1
            entry.update({"order": order[unit], "key": f"skill:{unit}:{skill}",
                          "location": f"{member} Level {level}",
                          "id": SKILL_LOCATION_BASE + unit * 1_000_000 + skill})
        skills.append(entry)
    # Round 190 (the user): a location is named for the level only ("Rain Level 3"), right in chaos
    # mode too. Lid learns two at level 1, numbered in level-table order.
    same_level = collections.Counter(s["location"] for s in skills if "location" in s)
    numbered = collections.Counter()
    for s in skills:
        if same_level[s.get("location")] > 1:
            numbered[s["location"]] += 1
            s["location"] += f" ({numbered[s['location']]})"
    return skills


def read_awakenings(items: dict[int, dict], vision_ids: list[int]) -> list[dict]:
    """Idea 28 (round 198): a location per Vision awakening 1 to 3, and each Vision's awakening items
    (a progressive one, and one per level). An item is progression when its rows hold something the
    boss logic counts (data/game/capabilities.tsv)."""
    counted: dict[int, set[int]] = collections.defaultdict(set)
    for r in read_tsv("game/capabilities.tsv"):
        if r["source"] == "vision":
            counted[int(r["id"])].add(int(r["level"]))
    awakenings = []
    for ap_id in vision_ids:
        vision, name = ap_id // 1000, items[ap_id]["name"]
        levels = counted[vision].intersection(AWAKEN_LEVELS)
        items[AWAKEN_ITEM_BASE + vision * 10] = {"name": f"Progressive {name} Awakening", "kind": "awaken",
                                                 "game_id": vision * 10, "count": 1,
                                                 "category": "awakening" if levels else "minor_awakening"}
        for level in AWAKEN_LEVELS:
            items[AWAKEN_ITEM_BASE + vision * 10 + level] = {
                "name": f"{name}: Awakening {level}", "kind": "awaken", "game_id": vision * 10 + level, "count": 1,
                "category": "awakening" if level in levels else "minor_awakening"}
            awakenings.append({"key": f"awaken:{vision}:{level}", "name": f"{name} Awakening {level}",
                               "id": AWAKEN_LOCATION_BASE + vision * 10 + level, "region": "Vision Awakening",
                               "area": OPEN_AREA, "open_world": True, "vanilla": None,
                               "awaken": {"vision": ap_id, "level": level}})
    return awakenings


def read_mastery_ranks(items: dict[int, dict], vision_ids: list[int], units: dict[int, dict],
                       members: list[int]) -> list[dict]:
    """Idea 28 (round 206): a location and an item per Vision and Mastery Rank with a skill
    (data/game/vision_mastery.tsv), and a progressive item per Vision (round 222), once for any member
    (unit None) and once for each of them. No boss logic counts a rank's skill."""
    ranks = []
    for r in read_tsv("game/vision_mastery.tsv"):
        vision, rank = int(r["vision"]), int(r["rank"])
        ap_id = vision * 1000 + 1
        if ap_id not in vision_ids:
            continue
        name = items[ap_id]["name"]
        for unit in [None, *members]:
            who = f" ({units[unit]['name']})" if unit else ""
            place = (unit - 1000 if unit else 0) * 1_000_000 + vision * 10 + rank
            items[RANK_ITEM_BASE + place] = {"name": f"{name}: Mastery Rank {rank}{who}", "kind": "rank",
                                             "game_id": (unit or 0) * 1_000_000 + vision * 10 + rank, "count": 1,
                                             "category": "mastery"}
            items[RANK_ITEM_BASE + place - rank] = {"name": f"Progressive {name} Mastery Rank{who}", "kind": "rank",
                                                    "game_id": (unit or 0) * 1_000_000 + vision * 10, "count": 1,
                                                    "category": "mastery"}
            ranks.append({"key": f"rank:{vision}:{rank}" + (f":{unit}" if unit else ""),
                          "name": f"{name} Mastery Rank {rank}{who}", "id": RANK_LOCATION_BASE + place,
                          "region": "Mastery Ranks", "area": OPEN_AREA, "open_world": True, "vanilla": None,
                          "rank": {"vision": ap_id, "rank": rank, "unit": unit, "item": RANK_ITEM_BASE + place}})
    return ranks


def read_rank_skills() -> dict[int, dict[int, int]]:
    """Idea 28 (round 211, chaos): each Vision's Mastery Ranks with a skill, rank -> skill."""
    ranks: dict[int, dict[int, int]] = collections.defaultdict(dict)
    for r in read_tsv("game/vision_mastery.tsv"):
        ranks[int(r["vision"])][int(r["rank"])] = int(r["skill"])
    return dict(ranks)


def read_vision_rows() -> dict[int, list[list[list[int]]]]:
    """Idea 28 (round 201, chaos): each Vision's four awakening rows as their filled slots in order,
    [kind, skill] (kind 1 active, 2 passive)."""
    rows: dict[int, list[list[list[int]]]] = {}
    for r in read_tsv("game/vision_awakening.tsv"):
        levels = rows.setdefault(int(r["vision"]), [[], [], [], []])
        levels[int(r["level"])].append([1 if r["kind"] == "active" else 2, int(r["skill"])])
    return rows


def read_vision_skills() -> tuple[dict[int, str], list[int]]:
    """Idea 28 (round 212, mixed chaos): the name of every skill the Visions teach, by awakening or by
    Mastery Rank, and their signature moves, which only a Vision's own battle command lists. Power
    Stagger is an active and a passive, so the passive's name says so."""
    names: dict[int, str] = {}
    awakening, ranks = read_tsv("game/vision_awakening.tsv"), read_tsv("game/vision_mastery.tsv")
    for r in sorted(awakening + ranks, key=lambda r: r["kind"]):
        skill, name = int(r["skill"]), ascii_name(r["name"])
        if any(name == other and skill != known for known, other in names.items()):
            name += " (Passive)"
        names.setdefault(skill, name)
    return names, sorted({int(r["skill"]) for r in awakening if r["command"] == "-1"})


def read_skill_caps(party_skills: list[dict]) -> dict[int, list[str]]:
    """What each skill does in a boss fight, on a member or on a Vision (data/game/capabilities.tsv)."""
    caps: dict[int, set[str]] = collections.defaultdict(set)
    for r in read_tsv("game/capabilities.tsv"):
        if r["source"] in ("vision", "mastery"):
            caps[int(r["skill"])].add(r["capability"])
    for s in party_skills:
        if "key" in s and s["caps"]:
            caps[s["skill"]].update(s["caps"])
    return {skill: sorted(c) for skill, c in sorted(caps.items())}


def read_scans(units: dict[int, dict], maps: dict[int, dict], continents: dict[str, dict], map_area) -> list[dict]:
    """Librasanity (idea 30): a location for each enemy a random battle has at the open start. `places` are
    where it is met, any one of them enough: an area, and what the place needs (after_boss, past_boss,
    airship). `where` is the place it is most common, and names the location."""
    in_area: dict[str, dict[int, float]] = {}
    for area, group in itertools.groupby(read_tsv("game/encounters.tsv"), key=lambda r: r["area"]):
        battles = [(float(r["ratio"]), {int(u) for u in r["units"].split()}) for r in group]
        total = sum(ratio for ratio, _ in battles)
        in_area[area] = {unit: sum(ratio for ratio, met in battles if unit in met) / total
                         for unit in set().union(*(met for _, met in battles))}
    far_side = far_side_maps()
    found: dict[int, dict[tuple, tuple[float, str]]] = collections.defaultdict(dict)
    for r in read_tsv("game/encounter_boxes.tsv"):
        map_id = int(r["map"])
        # A visible condition that is only a number is a flag, off at the start (a hunt's area).
        if (map_id in NO_ROUTE_MAPS | SCAN_SKIPPED_MAPS or r["battles"] == "off" or r["visible"].isdigit()
                or not holds_at_open_start(r["visible"]) or not holds_at_open_start(r["battles"])):
            continue
        after = set(AFTER_BOSS.get(map_id, []))
        if r["area"] in SCAN_AREAS_PAST:
            after.add(SCAN_AREAS_PAST[r["area"]])
        if map_id == WORLD_MAP:
            area = continent_at(continents, float(r["x"]), float(r["y"]))
            assert area, f"encounter_boxes.tsv: box {r['id']} is on no continent"
            after |= {boss for boss, boxes in SCAN_BOXES_PAST.items() if r["id"] in boxes}
            airship = not after and int(r["priority"] or 0) >= SCAN_AIRSHIP_PRIORITY
            where = f"{area} World Map"
        else:
            area = SCAN_MAP_AREAS.get(map_id) or map_area(map_id)
            after |= {boss for boss, side in FAR_SIDE.items() if map_id in far_side[boss] and not side["airship"]}
            airship = False
            where = ascii_name(maps[map_id]["name"])
        past = next((boss for boss, (boss_area, near_maps, _) in PAST_BOSS_ON_FOOT.items() if area == boss_area
                     and map_id not in near_maps | SCAN_NEAR_MAPS and r["id"] not in SCAN_NEAR_BOXES), None)
        for unit, chance in in_area[r["area"]].items():
            place = (area, tuple(sorted(after)), past, airship)
            found[unit][place] = max(found[unit].get(place, (0.0, "")), (chance, where))
    scans = []
    for unit, places in sorted(found.items()):
        chance, where = max(places.values())
        if not chance:
            continue
        entry = {"key": f"scan:{unit}", "name": f"Scan: {ascii_name(units[unit]['name'])} ({where})", "region": "Librasanity",
                 "area": OPEN_AREA, "open_world": True, "id": SCAN_LOCATION_BASE + unit, "vanilla": None,
                 "where": where, "places": []}
        if chance < RARE_SCAN:
            entry["rare"] = True
        for area, after, past, airship in sorted(places, key=str):
            place = {"area": area}
            if after:
                place["after_boss"] = list(after)
            if past:
                place["past_boss"] = past
            if airship:
                place["airship"] = True
            # The same continent with nothing more to ask is always the easier way.
            if len(place) == 1 or (area, (), None, False) not in places:
                entry["places"].append(place)
        scans.append(entry)
    return scans


def write_scans_lua(scans: list[dict], units: dict[int, dict]) -> None:
    lines = ["-- Generated by tools/gen_apworld_data.py from data/game/encounters.tsv and encounter_boxes.tsv.",
             "-- Do not edit by hand.",
             "-- Librasanity (idea 30): the enemies whose scan is a location, by unit id, and where each is",
             "-- most common.",
             "return {"]
    for scan in scans:
        unit = int(scan["key"].split(":")[1])
        lines.append(f'    [{unit}] = {{ name = "{ascii_name(units[unit]["name"])}", where = "{scan["where"]}" }},')
    with open(SCANS_LUA, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n}\n")


def write_skills_lua(skills: list[dict]) -> None:
    with open(SKILLS_LUA, "w", encoding="utf-8", newline="\n") as f:
        f.write("-- Generated by tools/gen_apworld_data.py from data/game/party_skills.tsv. Do not edit by hand.\n")
        f.write("-- Idea 28: the party skills a seed can shuffle, each member's in level order (`order`, which\n")
        f.write("-- progressive skills follow). `level` 0 is a Mechabo quest's, an item with no location. `story`\n")
        f.write("-- is one a story row gives (G.STORY_ABILITIES), not the level table. `also` are skills that come\n")
        f.write("-- with it. `levels` names the member's level table.\n")
        f.write("return {\n")
        by_unit: dict[int, list[dict]] = collections.defaultdict(list)
        for s in skills:
            by_unit[s["unit"]].append(s)
        for unit in sorted(by_unit):
            by_unit[unit] = [s for s in by_unit[unit] if "item" in s]
            f.write(f'    [{unit}] = {{ levels = "{LEVEL_TABLES[unit]}", skills = {{\n')
            for s in by_unit[unit]:
                also = f", also = {{ {', '.join(map(str, s['also']))} }}" if s["also"] else ""
                order = f", order = {s['order']}" if "order" in s else ""
                order += ", story = true" if s["source"] == "story" else ""
                name = s["name"].replace('"', '\\"')
                f.write(f'        {{ skill = {s["skill"]}, level = {s["level"]}{order}, name = "{name}"{also} }},\n')
            f.write("    } },\n")
        f.write("}\n")


def write_field_items_lua() -> None:
    """Round 72: every shiny's level id and place, for the mod. A live shiny can report another id
    (rounds 63 and 71), so the mod takes the id of the level's shiny that stands where it does."""
    by_map: dict[int, list[str]] = collections.defaultdict(list)
    for r in read_tsv("game/field_items.tsv"):
        if r["kind"] == "shiny" and r["map"] and r["x"]:
            by_map[int(r["map"])].append(f"{{ {int(r['uid'])}, {float(r['x']):.0f}, {float(r['y']):.0f} }}")
    with open(FIELD_ITEMS_LUA, "w", encoding="utf-8", newline="\n") as f:
        f.write("-- Generated by tools/gen_apworld_data.py from data/game/field_items.tsv. Do not edit by hand.\n")
        f.write("-- Each map's shinies as placed in the level: { uid, x, y }.\n")
        f.write("return {\n")
        for map_id in sorted(by_map):
            f.write(f"    [{map_id}] = {{ {', '.join(by_map[map_id])} }},\n")
        f.write("}\n")


def main() -> None:
    item_rows = read_tsv("game/items.tsv")
    names = {int(r["id"]): ascii_name(r["name"]) for r in item_rows}
    maps = {int(r["id"]): r for r in read_tsv("game/maps.tsv")}
    units = {int(r["id"]): r for r in read_tsv("game/units.tsv")}
    seen_shinies = {(r["map"], r["uid"]) for r in read_tsv("shinies.tsv")}
    items: dict[int, dict] = {}      # AP item id -> item info
    continents = read_continents()
    reach = map_continents(continents)

    def chest_area(map_id: int, row: str) -> str:
        """
        The continent a chest is on. Position decides where the exits say so: Dragon's Maw is in
        the Grandshelt table but opens on Pharm. A row's map id can be an alias with no exits
        (2001 for the capital), so the map named by the row counts too. Otherwise, its table.
        """
        region = chest_region(row)
        if region == FINAL_AREA:
            return region
        key = "_".join(row.rsplit("_", 1)[0].split("_")[1:3])
        for candidate in [map_id] + [i for i, m in maps.items() if m["key"] == key]:
            found = reach.get(candidate, set())
            if len(found) == 1:
                return next(iter(found))
        return region

    def item_for(item_id: int, count: int, money: int) -> int | None:
        kind = item_kind(item_id, money)
        if kind is None:
            return None
        if kind == "gil":
            ap_id = GIL_ITEM_BASE + money
            items.setdefault(ap_id, {"name": f"{money} Gil", "kind": "gil", "game_id": 0, "count": money,
                                     "category": "gil"})
            return ap_id
        count = max(count, 1)
        ap_id = item_id * 1000 + count
        base = names.get(item_id, f"Item {item_id}")
        items.setdefault(ap_id, {"name": base if count == 1 else f"{base} x{count}", "kind": "item",
                                 "game_id": item_id, "count": count, "category": kind})
        return ap_id

    shards_for = {(int(r["map"]), int(r["chest"])): int(r["shards"]) for r in read_tsv("game/shard_chests.tsv")}
    chests, kept_chests, radar_part_chests, no_box, no_route = [], [], [], [], []
    for r in read_tsv("game/chests.tsv"):
        map_id, chest_id = int(r["mapId"]), int(r["ID"])
        if not r["boxes"]:
            no_box.append(f"chest:{map_id}:{chest_id}")
            continue
        if map_id in NO_ROUTE_MAPS or f"chest:{map_id}:{chest_id}" in NO_ROUTE_CHESTS:
            no_route.append(f"chest:{map_id}:{chest_id}")
            continue
        item_id, count, money = int(r["ItemId"]), int(r["ItemNum"]), int(r["Money"])
        ap_item = item_for(item_id, count, money)
        entry = {"key": f"chest:{map_id}:{chest_id}", "place": chest_place(r["row"], map_id, maps),
                 "region": chest_region(r["row"]), "area": chest_area(map_id, r["row"]),
                 "open_world": True, "row": r["row"],
                 "id": CHEST_LOCATION_BASE + map_id * 1000 + chest_id, "vanilla": ap_item}
        if (map_id, chest_id) in shards_for:
            entry["shards"] = shards_for[(map_id, chest_id)]
        if item_id in RADAR_PART_GAME_IDS:
            entry["vanilla"] = item_for(POTION, 1, -1)
            entry["name"] = f"{entry.pop('place')} {ascii_name(names[item_id])} Chest"
            radar_part_chests.append(entry)
            continue
        (chests if ap_item is not None else kept_chests).append(entry)

    # Chests are numbered from 1 within each place name, in the order of their AP ids (map id,
    # then row ID). A place can span maps (the Earth Shrine is maps 3000 and 3001).
    numbered: dict[str, int] = {}
    for entry in sorted(chests, key=lambda e: e["id"]):
        numbered[entry["place"]] = numbered.get(entry["place"], 0) + 1
        entry["name"] = f"{entry['place']} Chest {numbered[entry['place']]}"
    for entry in chests + kept_chests:
        entry.pop("place")

    def map_area(map_id: int) -> str:
        """The continent a map is on: by its exits where they say so, else by its code (01Gra_02)."""
        found = reach.get(map_id, set())
        if len(found) == 1:
            return next(iter(found))
        key = (maps.get(map_id) or {}).get("key") or ""
        code = key.split("_")[0][2:]
        return REGION_NAMES.get(code, OPEN_AREA)

    shinies, kept_shinies, tablet_shinies = [], [], []
    for r in read_tsv("game/field_items.tsv"):
        if r["kind"] != "shiny" or not r["map"]:
            continue
        map_id, uid = int(r["map"]), int(r["uid"])
        ap_item = item_for(int(r["item"]), int(r["count"]), int(r["money"]))
        key_item = int(r["item"]) in SHUFFLED_KEY_ITEMS
        if key_item:
            ap_item = int(r["item"]) * 1000 + 1
        place = "World Map" if map_id == WORLD_MAP else f"Map {map_id}"
        area = OPEN_AREA
        if map_id == WORLD_MAP and r["x"]:
            area = continent_at(continents, float(r["x"]), float(r["y"])) or OPEN_AREA
        entry = {"key": f"shiny:{map_id}:{uid}", "name": f"{place} Shiny {uid}", "region": place, "area": area,
                 "open_world": holds_at_open_start(r.get("visible") or ""),
                 "id": SHINY_LOCATION_BASE + map_id * 1000 + uid, "vanilla": ap_item,
                 "condition": r.get("visible") or "", "seen": (r["map"], r["uid"]) in seen_shinies}
        if key_item:
            # The first shinies off the world map (round 97): their place is their map's.
            place = ascii_name((maps.get(map_id) or {}).get("name") or f"Map {map_id}")
            entry.update({"key_item": True, "name": f"{place} Shiny {uid}", "region": place, "area": map_area(map_id)})
        if ap_item is not None and int(r["item"]) == TABLET_SHARD:
            place = ascii_name((maps.get(map_id) or {}).get("name") or f"Map {map_id}")
            entry.update({"name": f"{place} Shard {uid}", "region": "Tablet Shards", "area": map_area(map_id),
                          "open_world": map_id not in NO_ROUTE_MAPS and holds_at_open_start(r.get("visible") or "")})
            tablet_shinies.append(entry)
            continue
        (shinies if ap_item is not None else kept_shinies).append(entry)

    # Progression items: party members, visions and key items, one of each.
    progression: dict[str, list[int]] = {"party": [], "vision": [], "key": []}
    for unit_id in PARTY_MEMBER_IDS:
        ap_id = UNIT_ITEM_BASE + unit_id
        items[ap_id] = {"name": units[unit_id]["name"], "kind": "unit", "game_id": unit_id, "count": 1,
                        "category": "party"}
        progression["party"].append(ap_id)
    esper_items = []
    for ability, name in ESPERS.items():
        ap_id = ESPER_ITEM_BASE + ability
        items[ap_id] = {"name": name, "kind": "esper", "game_id": ability, "count": 1, "category": "esper"}
        esper_items.append(ap_id)
    # Idea 28: a skill that helps in a boss fight is progression ("skill"), the rest useful.
    party_skills = read_party_skills(units)
    for s in (s for s in party_skills if "item" in s):
        items[s["item"]] = {"name": f"{units[s['unit']]['name']}: {s['name']}", "kind": "skill",
                            "game_id": s["unit"] * 1_000_000 + s["skill"], "count": 1,
                            "category": "skill" if s["caps"] else "minor_skill"}
    # Round 191 (idea 28, chaos): any member can be dealt any level or story skill, so each has an
    # item for each. Round 212 (mixed chaos): any Vision's skill too, but its signature moves.
    skill_caps = read_skill_caps(party_skills)
    vision_skill_names, signature_skills = read_vision_skills()
    dealable = {s["skill"]: s["name"] for s in party_skills if "key" in s}
    dealable.update({skill: name for skill, name in vision_skill_names.items() if skill not in signature_skills})
    for unit in PARTY_MEMBER_IDS:
        for skill, name in dealable.items():
            ap_id = SKILL_ITEM_BASE + unit * 1_000_000 + skill
            items.setdefault(ap_id, {"name": f"{units[unit]['name']}: {name}", "kind": "skill",
                                     "game_id": unit * 1_000_000 + skill, "count": 1,
                                     "category": "skill" if skill in skill_caps else "minor_skill"})
    for unit in PARTY_MEMBER_IDS:
        items[PROGRESSIVE_SKILL_BASE + unit] = {"name": f"Progressive {units[unit]['name']} Skill", "kind": "progskill",
                                                "game_id": unit, "count": 1, "category": "skill"}
    # The sanctum crystals (data/crystals.tsv): a location each, with no vanilla item of their own
    # to add, since their visions are already in the pool. The door into the sanctum decides the
    # continent. Round 63: the airship landing points did before, and their ids do not match the
    # sanctums (the Warrior of Light's and Cloud's are on Lanzelt, not Kolobos and Dirnado).
    landing = {r["id"]: r for r in read_tsv("game/gimmicks.tsv") if r["class"] == "BP_MapAirShipLandingPoint_C"}
    island_names = {"MagiNationMysidia": "Mysidia"}
    crystals = []
    for r in read_tsv("crystals.tsv"):
        map_id = int(r["map"])
        point = landing.get(r["map"])
        doors = reach.get(map_id, set())
        area = next(iter(doors)) if len(doors) == 1 else None
        if area is None and point:
            area = continent_at(continents, float(point["x"]), float(point["y"]))
        if area is None:
            island = maps[map_id]["island"]
            area = island_names.get(island, island)
        crystals.append({"key": f"crystal:{map_id}", "name": f"Sanctum of Light ({names[int(r['vision'])]})",
                         "region": "Sanctums", "area": area, "open_world": True,
                         "id": CRYSTAL_LOCATION_BASE + map_id, "vanilla": None,
                         "vision": int(r["vision"]) * 1000 + 1})
    crystals.sort(key=lambda e: e["id"])
    # Boss fights (data/bosses.tsv). A cave master's own reward (Magicite) goes into the pool.
    bosses, boss_maps = [], {}
    for r in read_tsv("bosses.tsv"):
        group, map_id = int(r["group"]), int(r["map"])
        boss_maps[f"boss:{group}"] = map_id
        # Round 69: a boss on the world map (the Antlion) names its place and continent itself.
        # Round 137 (the user): no continent in a name, so an esper on the world map is "World Map".
        if map_id in BOSS_PLACES:
            place = BOSS_PLACES[map_id]
        elif map_id != WORLD_MAP:
            place = ascii_name(maps[map_id]["name"])
        else:
            place = "World Map" if r["kind"] == "esper" else "Lanzelt Desert"
        name = place if r["kind"] == "cave" else f"{place}: {r['name']}"
        reward = int(r["reward"]) if r["reward"] else 0
        # Round 137 (the user): a Chamber of Arms fight holds its awakened weapon, which goes into the pool.
        vanilla = item_for(reward, 1, 0) if r["kind"] in ("cave", "arms") else None
        entry = {"key": f"boss:{group}", "name": name, "region": "Bosses", "area": r.get("area") or map_area(map_id),
                 "open_world": True, "id": BOSS_LOCATION_BASE + group, "vanilla": vanilla,
                 "kind": r["kind"], "tier": r["tier"], "level": int(r["level"])}
        if r["kind"] not in ("cave", "arms") and reward >= SHUFFLE_ID_LIMIT:
            entry["vision"] = reward * 1000 + 1
        # Round 135: an Arena rank is open once the rank before it is cleared, so it needs that
        # rank's fights too. Its first clear sets flag 115 + rank.
        if r["kind"] == "arms":
            entry["weapon"] = TWELVE_ARMS[group] * 1000 + 1
        if group == TITAN:
            entry["needs"] = [item_for(GAIA_HAMMER, 1, -1)]
        if r["kind"] == "arena":
            entry["arena"] = int(r["flag"]) - ARENA_FIRST_CLEAR
            entry["after_boss"] = [int(b["group"]) for b in read_tsv("bosses.tsv")
                                   if b["kind"] == "arena" and int(b["flag"]) < int(r["flag"])]
        bosses.append(entry)
    bosses.sort(key=lambda e: e["id"])
    gifts, gift_maps = [], {}
    for r in read_tsv("game/gifts.tsv"):
        flag, map_id = int(r["flag"]), int(r["map"])
        if flag in GIFTS_NOT_FOUND:
            continue
        given = quest_gifts(r["gifts"])
        first, *more = given
        place = ascii_name((maps.get(map_id) or {}).get("name") or f"Map {map_id}")
        area = map_area(map_id)
        labels = [f"{n} Gil" if i < 0 else ascii_name(names[i]) + (f" x{n}" if n > 1 else "") for i, n in given]
        key = f"gift:{flag}"
        gift_maps[key] = map_id
        entry = {"key": key, "name": f"{area} - {place} - {' and '.join(labels)} Gift", "region": "NPC Gifts",
                 "area": area, "open_world": holds_at_open_start(r["visible"]), "id": GIFT_LOCATION_BASE + flag,
                 "flag": flag, "row": r["row"], "map": map_id, "x": int(r["x"]), "y": int(r["y"])}
        if first[0] in RADAR_PART_GAME_IDS:
            entry.update({"vanilla": item_for(POTION, 1, -1), "radar_part": True})
        else:
            entry["vanilla"] = item_for(first[0], first[1], first[1] if first[0] < 0 else -1)
        extra = [item_for(i, n, n if i < 0 else -1) for i, n in more]
        if extra:
            entry["extra"] = extra
        if flag in GIFT_NEEDS_AREA:
            entry["needs_area"] = GIFT_NEEDS_AREA[flag]
        gifts.append(entry)
    gifts.sort(key=lambda e: e["id"])
    ships = []
    for r in read_tsv("merchant_ships.tsv"):
        vanilla = item_for(int(r["item"]), 1, -1)
        price = int(r["price"])
        ships.append({"key": f"ship:{r['flag']}", "region": "Merchant Ships", "area": OPEN_AREA,
                      "name": f"Merchant Ship {r['ship']} - {items[vanilla]['name']} ({price:,} Gil)",
                      "open_world": True, "id": SHIP_LOCATION_BASE + int(r["flag"]), "vanilla": vanilla,
                      "flag": int(r["flag"]), "row": r["row"], "actor": r["actor"], "price": price, "offer": r["offer"],
                      "airship": True})
    arena_battles = []
    for r in read_tsv("arena_battles.tsv"):
        battle, rank = int(r["battle"]), int(r["rank"])
        arena_battles.append({"key": f"arena:{battle}", "name": f"Colosseum: {r['name']}", "region": "Bosses",
                              "area": map_area(COLOSSEUM), "open_world": True, "id": ARENA_BATTLE_BASE + battle,
                              "vanilla": item_for(int(r["first_win"]), 1, -1), "arena": rank,
                              "after_boss": [ARENA_RANK_GROUPS[rank]]})
    shop_slots, shop_maps, opened = [], {}, open_shops()
    for r in read_tsv("game/shops.tsv"):
        shop, item = int(r["shop"]), int(r["item"])
        town = SHOP_MAPS.get(shop, ITEM_SHOP_MAPS.get(shop, COLOSSEUM_SHOPS.get(shop)))
        vanilla = item_for(item, 1, -1) if item > 0 else None
        if town is None or vanilla is None or shop not in opened:
            continue
        key = f"shop:{shop}:{item}"
        place = "Airship" if town == AIRSHIP_SHOP else ascii_name(maps[town]["name"])
        entry = {"key": key, "name": f"{place} {shop_kind(shop)} - {items[vanilla]['name']}", "region": "Shops",
                 "max": int(r["max"] or -1), "ratio": float(r["price_ratio"] or 1),
                 "area": OPEN_AREA if town == AIRSHIP_SHOP else map_area(town), "open_world": True,
                 "id": SHOP_LOCATION_BASE + shop * 100_000 + item, "vanilla": vanilla, "shop": shop, "item": item}
        if town == AIRSHIP_SHOP:
            entry["airship"] = True
        if shop in COLOSSEUM_SHOPS:
            proofs = [int(f) for f in re.findall(r"\|(\d+)", r["condition"])]
            entry["after_boss"] = sorted({PROOF_FLAG_RANK[116]} | {PROOF_FLAG_RANK[f] for f in proofs})
        shop_maps[key] = town
        shop_slots.append(entry)
    shop_slots.sort(key=lambda e: e["id"])
    # Two gifts with the same name (the two Mist Turbo Ethers in Pharm) are numbered, in id order.
    same = collections.Counter(g["name"] for g in gifts)
    numbered_gifts: collections.Counter = collections.Counter()
    for g in gifts:
        if same[g["name"]] > 1:
            numbered_gifts[g["name"]] += 1
            g["name"] = f"{g['name']} {numbered_gifts[g['name']]}"

    # Round 73: what each party member (by level), Vision (by awakening) and piece of shop gear
    # does in a boss fight (data/game/capabilities.tsv, docs/boss_logic.md). Gear counts only
    # where an open shop sells it, never from the item pool (the user's call), unless shopsanity's
    # shops do not restock (round 163, boss_logic.gear_from_pool).
    shop_areas: dict[int, set[str]] = collections.defaultdict(set)
    # Gear sold past a boss does not count: it could not help with that boss, and the rule would
    # need itself.
    far_side = far_side_maps()
    past_a_boss = set(AFTER_BOSS).union(*far_side.values())
    for r in read_tsv("game/shops.tsv"):
        town = SHOP_MAPS.get(int(r["shop"]))
        if town is not None and int(r["shop"]) in opened and town not in past_a_boss and int(r["item"]) > 0:
            shop_areas[int(r["item"])].add(AIRSHIP_AREA if town == AIRSHIP_SHOP else map_area(town))
    capabilities: dict[str, dict] = {}
    for r in read_tsv("game/capabilities.tsv"):
        cap = capabilities.setdefault(r["capability"], {"party": {}, "vision": {}, "gear": {}})
        owner, level = int(r["id"]), int(r["level"])
        if r["source"] == "party":
            cap["party"][owner] = min(level, cap["party"].get(owner, level))
        elif r["source"] == "vision":
            ap_id = owner * 1000 + 1
            cap["vision"][ap_id] = min(level, cap["vision"].get(ap_id, level))
        elif r["source"] == "gear" and owner in shop_areas:
            cap["gear"][owner] = {"who": [int(u) for u in r["who"].split(",")], "shops": sorted(shop_areas[owner])}
    items[FRAGMENT_ITEM] = {"name": FRAGMENT_NAME, "kind": "token", "game_id": 0, "count": 1, "category": "fragment"}
    items[CHOCOBO_ITEM] = {"name": "Chocobo", "kind": "item", "game_id": CHOCOBO_GAME_ID, "count": 1, "category": "vehicle"}
    items[CONTINENT_ITEM_BASE + AIRSHIP_FLAG] = {"name": "Airship", "kind": "flag", "game_id": AIRSHIP_FLAG, "count": 1,
                                                 "category": "vehicle"}
    items[RADAR_ITEM] = {"name": "Progressive Radar", "kind": "item", "game_id": RADAR_GAME_ID, "count": 1,
                         "category": "radar"}
    # Round 72: the radar's treasures lie at sea, dug from the airship. In the game each pinger
    # needs the one before it found ({progress:51}); round 75: the mod holds that count at the
    # top of the radar's tier, so a tier opens at once. Their rewards join the pool.
    radar = []
    for r in read_tsv("radar.tsv"):
        n = int(r["n"])
        radar.append({"key": f"radar:{n}", "name": f"Radar Treasure {n}", "region": "Radar Treasures",
                      "area": OPEN_AREA, "open_world": True, "id": RADAR_LOCATION_BASE + n,
                      "vanilla": item_for(int(r["reward"]), 1, 0), "radar_tier": int(r["tier"]),
                      "flag": int(r["found_flag"]), "row": r["row"], "airship": True})
    # Round 78: side quests. A quest needs, for each value its counter passes on the way to the
    # reward, one of the continents where a step writes that value. A world-map step's continent
    # comes from its position, an airship step needs the Airship. A quest that starts after
    # another needs that one's steps too.
    log = {int(r["id"]): r for r in read_tsv("game/quests.tsv")}
    quest_steps = read_tsv("game/quest_steps.tsv")
    vision_ids = {int(r["id"]) for r in item_rows if r["table"] == "vision"}

    def step_area(r: dict) -> str | None:
        if not r["map"]:
            return None          # no map actor leads to it (a quest board's delivery)
        map_id = int(r["map"])
        if map_id in AIRSHIP_MAPS:
            return AIRSHIP_AREA
        if map_id == WORLD_MAP:
            return continent_at(continents, float(r["x"]), float(r["y"])) if r["x"] else None
        return map_area(map_id)

    def step_past_boss(r: dict, area: str) -> int | None:
        for group, (boss_area, near_maps, _) in PAST_BOSS_ON_FOOT.items():
            if area == boss_area and int(r["map"]) not in near_maps:
                return group
        return None

    met_in: dict[int, set[str]] = collections.defaultdict(set)
    for r in read_tsv("game/encounters.tsv"):
        for unit in r["units"].split():
            # 04Dir_Wld_03 (a world map's area) or Dng_04Dir_41 (a dungeon's)
            met_in[int(unit)].add(REGION_NAMES[re.search(r"\d\d([A-Z][a-z]{2})", r["area"])[1]])
    hunts = []
    for r in read_tsv("game/board_quests.tsv"):
        if int(r["quest"]) in HUNT_BOARD_QUESTS:
            found = re.fullmatch(r"\{progress:(\d+)\}==(\d+)", r["condition"])
            assert found and met_in[int(r["target"])], f"board quest {r['quest']}: no counter or no area"
            hunts.append((int(found[1]), int(found[2]), f"hunt:{r['quest']}", met_in[int(r["target"])]))

    def quest_needs(counter: int, value: int) -> tuple[set[tuple[str, ...]], set[int]]:
        """
        Groups of places, one of each group needed, and the bosses a step lies past on foot.
        Where one event starts a step in several places (an inn's rest), any of them does. Where
        different events start it (Forger of Wills: three NPCs, each moving the counter on by one,
        in any order), all of them are needed. A hunt (shown at a counter value below the reward's)
        needs one of the continents where its unit is met.
        """
        by_value: dict[int | str, set[tuple[str, str, int | None]]] = collections.defaultdict(set)
        for r in quest_steps:
            if int(r["counter"]) == counter and 0 < int(r["value"]) <= value:
                area = step_area(r)
                if area is not None:
                    by_value[int(r["value"])].add((r["start"], area, step_past_boss(r, area)))
        for hunt_counter, shown_at, start, areas in hunts:
            if hunt_counter == counter and shown_at < value:
                by_value[start] = {(start, area, step_past_boss({"map": WORLD_MAP}, area)) for area in areas}
        groups: set[tuple[str, ...]] = set()
        past: set[int] = set()
        for found in by_value.values():
            areas = {area for _, area, _ in found}
            bosses = {boss for _, _, boss in found}
            if len({start for start, _, _ in found}) == 1:
                groups.add(tuple(sorted(areas)))
                if len(bosses) == 1 and None not in bosses:
                    past |= bosses
            else:
                groups |= {(area,) for area in areas}
                past |= bosses - {None}
        # A group with a place open from the start needs nothing.
        return {g for g in groups if OPEN_AREA not in g}, past

    side_quests, quest_rows, quest_starts, quest_items, quest_seconds = [], read_tsv("quests.tsv"), {}, {}, {}
    groups_of = {int(r["quest"]): quest_needs(int(r["counter"]), int(r["value"])) for r in quest_rows}
    for r in quest_rows:
        quest, counter, value = int(r["quest"]), int(r["counter"]), int(r["value"])
        rows = r["rows"].split(",")
        for row in rows:
            found = [s for s in quest_steps if s["row"] == row]
            assert found and all((int(s["counter"]), int(s["value"])) == (counter, value) for s in found), \
                f"quests.tsv: {row} does not write progress {counter} = {value}"
        quest_starts[f"quest:{quest}"] = reward_start([s for s in quest_steps if s["row"] in rows], counter)
        needs = [int(n) for n in r["needs"].split(",") if n]
        groups = set(groups_of[quest][0]).union(*(groups_of[n][0] for n in needs))
        # Round 97: Lyrical Riddles and Elven Maven end in the Dwarven Forge, past Liquid Thunder.
        past = set(groups_of[quest][1]).union(*(groups_of[n][1] for n in needs))
        assert len(past) <= 1, f"quests.tsv: quest {quest} is past two bosses on foot"
        gifts_of = next(s["gifts"] for s in quest_steps if s["row"] == rows[0])
        # 2026-12-21 (the user): Chloe's weapon event has no quest log entry. An id the log does not
        # have takes its name from the note, up to the colon, and has no Rewards on the Quests screen.
        title = log[quest]["name"] if quest in log else r["note"].split(":")[0]
        entry = {"key": f"quest:{quest}", "name": quest_name(title), "region": "Side Quests",
                 "area": OPEN_AREA, "open_world": True, "id": QUEST_LOCATION_BASE + quest, "vanilla": None,
                 "counter": counter, "value": value, "rows": rows, "steps": sorted(groups),
                 "after": [f"quest:{n}" for n in needs]}
        # Round 112: a quest that needs a party of this size (Beyond the Blue: 4, a tester).
        if r["party"]:
            entry["party"] = int(r["party"])
        if past:
            entry["past_boss"] = past.pop()
        # Round 98 (the user): a reward's second part (an item, a vision or gil) is a location of
        # its own. The stat bonuses are not items, so they stay with the quest.
        second = None
        for item_id, count in quest_gifts(gifts_of):
            if item_id >= 0 and item_id not in vision_ids and entry["vanilla"] is None:
                entry["vanilla"] = item_for(item_id, count, -1)
                quest_items[entry["key"]] = item_id
                continue
            assert second is None, f"quests.tsv: quest {quest} gives three rewards"
            second = {**entry, "key": f"quest2:{quest}", "name": f"{entry['name']} - Second Reward",
                      "id": QUEST_SECOND_BASE + quest, "vanilla": None}
            if item_id in vision_ids:
                second["vision"] = item_id * 1000 + 1
            else:
                second["vanilla"] = item_for(item_id, count, count if item_id < 0 else -1)
            quest_seconds[entry["key"]] = (second["key"], item_id)
        # The mod takes these items out of every reward row by their ids, so every row must hold them.
        for s in quest_steps:
            if s["row"] in rows:
                held = {i for i, _ in quest_gifts(s["gifts"])}
                assert quest_items.get(entry["key"]) in held, f"quests.tsv: {s['row']} does not give quest {quest}'s item"
                assert second is None or quest_seconds[entry["key"]][1] in held, \
                    f"quests.tsv: {s['row']} does not give quest {quest}'s second reward"
        assert entry["vanilla"] is not None, f"quests.tsv: quest {quest} gives no item that can move"
        side_quests.append(entry)
        if second:
            side_quests.append(second)
    side_quests.sort(key=lambda e: e["id"])
    by_group = {int(e["key"].split(":")[1]): e for e in bosses}
    quest_by_key = {e["key"]: e for e in side_quests}
    bahamut = by_group[BAHAMUT]
    steps = {(by_group[g]["area"],) for g in BAHAMUT_ESPERS} | {(CARBUNCLE_AREA,), (AIRSHIP_AREA,)}
    steps |= {tuple(s) for key in BAHAMUT_QUESTS for s in quest_by_key[key]["steps"]}
    bahamut.update({"area": OPEN_AREA, "steps": sorted(steps - {(OPEN_AREA,)}), "after_boss": list(BAHAMUT_ESPERS),
                    "needs": [item_for(GAIA_HAMMER, 1, -1)]})
    forger = next(e for e in side_quests if e["key"] == f"quest:{FORGER_OF_WILLS}")
    forge = [{"key": f"forge:{n}", "name": f"Aileen's Forge: Weapon {n}", "region": "Aileen's Forge",
              "area": OPEN_AREA, "open_world": True, "id": FORGE_LOCATION_BASE + n, "vanilla": None,
              "adamantite": n, "steps": sorted(set(forger["steps"]) | {(AIRSHIP_AREA,)}),
              **({"past_boss": forger["past_boss"]} if "past_boss" in forger else {})}
             for n in range(1, FORGE_WEAPONS + 1)]

    # A continent's unlock turns on its event flag; Ardra has no locations, so it has no unlock.
    # One name can cover two maps (the Earth Shrine), so a repeat gets its map id.
    counts = collections.Counter(e["name"] for e in tablet_shinies)
    for entry in tablet_shinies:
        if counts[entry["name"]] > 1:
            entry["name"] = f"{entry['name']} (Map {entry['key'].split(':')[1]})"
    tablet_shinies.sort(key=lambda e: e["id"])
    used_areas = {e["area"] for e in chests + radar_part_chests + shinies + crystals + tablet_shinies + bosses}
    unlocks: dict[str, int] = {}
    for name, continent in continents.items():
        if name in used_areas:
            ap_id = CONTINENT_ITEM_BASE + continent["flag"]
            items[ap_id] = {"name": f"{name} Unlock", "kind": "flag", "game_id": continent["flag"], "count": 1,
                            "category": "continent"}
            unlocks[name] = ap_id
    for r in item_rows:
        item_id, name = int(r["id"]), names[int(r["id"])]
        if r["table"] == "vision":
            category, kind = "vision", "vision"
        elif r["table"] == "valuable":
            if item_id in NOT_KEY_ITEMS or name.startswith("[TEMP]") or is_japanese(name):
                continue
            category, kind = "key", "item"
        else:
            continue
        ap_id = item_id * 1000 + 1
        items[ap_id] = {"name": name, "kind": kind, "game_id": item_id, "count": 1, "category": category}
        # Round 133: Adamantite opens no door, only the forge; its copies come from the places that hold it.
        if item_id not in QUEST_ONLY_ITEMS | COLOSSEUM_PROOFS | {ADAMANTITE}:
            progression[category].append(ap_id)

    # Round 104: gear no location holds (enemy drops and steals) goes into the pool in place of filler.
    pool_additions = []
    for r in read_tsv("pool_additions.tsv"):
        ap_id = item_for(int(r["item"]), 1, -1)
        assert ap_id is not None and items[ap_id]["category"] == "equipment", f"pool_additions.tsv: {r['item']} is not gear"
        assert names[int(r["item"])] == r["name"], f"pool_additions.tsv: {r['item']} is {names[int(r['item'])]}"
        pool_additions += [ap_id] * int(r["count"])
    magicite_items = [item_for(i, 1, -1) for i in range(MAGICITE_IDS[0], MAGICITE_IDS[1] + 1)]
    items[LIBRA_ITEM] = {"name": "Libra", "kind": "libra", "game_id": LIBRA, "count": 1, "category": "libra"}
    for points in MRP_SIZES:
        items[MRP_ITEM_BASE + points] = {"name": f"{points} MRP", "kind": "mrp", "game_id": points, "count": 1,
                                         "category": "mrp"}
    for trap, skill in TRAP_SKILLS.items():
        items[TRAP_ITEM_BASE + skill] = {"name": f"{trap} Trap", "kind": "trap", "game_id": skill, "count": 1,
                                         "category": "trap"}
    for gil in FILLER_GIL:
        item_for(-1, 0, gil)
    # What a filler item is worth, so the pool gives up the cheapest first: shop price times count.
    # The game's unsold items (Elixir, Megalixir) are priced 500000, so they go last.
    prices = {int(r["id"]): int(r["buy"] or 0) for r in item_rows}
    filler_value = {ap_id: (info["count"] if info["category"] == "gil" else prices[info["game_id"]] * info["count"])
                    for ap_id, info in items.items() if info["category"] in ("consumable", "gil")}
    # MRP has no price: about what a battle that pays it gives in gil and items.
    filler_value.update({MRP_ITEM_BASE + points: points * 20 for points in MRP_SIZES})

    # Item names must be unique: two ids with one English name get the id appended. A vision
    # that shares its name with another item (Charlotte, a unit) gets "(Vision)" after it; the
    # others are plain names (round 137, the user).
    other_names = {info["name"] for info in items.values() if info["category"] != "vision"}
    for ap_id, info in items.items():
        if info["category"] == "vision" and info["name"] in other_names:
            info["name"] = f"{info['name']} (Vision)"
    seen: dict[str, int] = {}
    for ap_id in sorted(items):
        name = items[ap_id]["name"]
        if name in seen:
            items[ap_id]["name"] = f"{name} ({items[ap_id]['game_id']})"
        seen[items[ap_id]["name"]] = ap_id

    chests.sort(key=lambda e: e["id"])
    shinies.sort(key=lambda e: e["id"])
    # Round 57: data/gates.tsv, by hand from play: the items a location needs (game item ids).
    # Round 134: a boss too (the Emperor, at the throne room's door); its fragment copies it below.
    by_key = {e["key"]: e for e in chests + radar_part_chests + shinies + tablet_shinies + side_quests + bosses}
    for r in read_tsv("gates.tsv"):
        assert r["location"] in by_key, f"gates.tsv: no location {r['location']}"
        by_key[r["location"]]["needs"] = [int(i) * 1000 + 1 for i in r["needs"].split(",")]
    # Round 112: a quest that starts after another needs that one's keys too (Errand's End after
    # Token Legacy, with the Throne Room Key).
    for entry in side_quests:
        keys = set(entry.get("needs", [])).union(*(by_key[k].get("needs", []) for k in entry["after"]))
        if keys:
            entry["needs"] = sorted(keys)
    # Round 71: data/airship_only.tsv, by hand from play: places only the airship can reach.
    by_key.update({e["key"]: e for e in crystals + bosses + gifts + shop_slots})
    for r in read_tsv("airship_only.tsv"):
        assert r["location"] in by_key, f"airship_only.tsv: no location {r['location']}"
        by_key[r["location"]]["airship"] = True
    def location_map(key: str) -> int:
        if key.startswith("shop:"):
            return shop_maps[key]
        if key.startswith("gift:"):
            return gift_maps[key]
        return boss_maps[key] if key.startswith("boss:") else int(key.split(":")[1])

    # A map's gate fights (Sanctissimus Shrine's first three) are not past each other.
    for key, entry in by_key.items():
        groups = AFTER_BOSS.get(location_map(key), [])
        if groups and key not in {f"boss:{g}" for g in groups}:
            entry["after_boss"] = list(groups)
    for group, keys in AFTER_BOSS_KEYS.items():
        for key in keys:
            assert key in by_key, f"AFTER_BOSS_KEYS: no location {key}"
            by_key[key].setdefault("after_boss", []).append(group)
    for group, side in FAR_SIDE.items():
        for key in side["keys"]:
            assert key in by_key, f"FAR_SIDE: no location {key}"
        for key, entry in by_key.items():
            if key == f"boss:{group}" or not (location_map(key) in far_side[group] or key in side["keys"]):
                continue
            if side["airship"]:
                assert "past_boss" not in entry, f"{key} is past two bosses on foot"
                entry["past_boss"] = group
            else:
                entry.setdefault("after_boss", []).append(group)
    for group, (area, near_maps, near_keys) in PAST_BOSS_ON_FOOT.items():
        for key, entry in by_key.items():
            kind, place = key.split(":")[:2]
            near = (key in near_keys or (kind in ("chest", "shiny") and int(place) in near_maps)
                    or (kind == "shop" and shop_maps[key] in near_maps))
            if entry["area"] == area and not near:
                entry["past_boss"] = group
    # Each boss's fragment: the fight's own place and logic marks, its own key, name and id.
    fragments = []
    for e in bosses:
        group = int(e["key"].split(":")[1])
        fragment = {k: v for k, v in e.items() if k not in ("vision", "kind")}
        fragment.update({"key": f"fragment:{group}", "name": f"{e['name']} - Crystal Fragment",
                         "region": "Crystal Fragments", "id": FRAGMENT_LOCATION_BASE + group, "vanilla": None,
                         "boss": group})
        fragments.append(fragment)
    readable_names(chests, radar_part_chests, shinies, tablet_shinies, radar, gifts, items, maps, continents)
    location_names = [e["name"] for e in chests + radar_part_chests + shinies + crystals + tablet_shinies + bosses
                      + fragments + gifts + radar + side_quests + ships + arena_battles + shop_slots]
    location_names += [s["location"] for s in party_skills if "location" in s]
    awakenings = read_awakenings(items, progression["vision"])
    vision_rows = read_vision_rows()
    mastery_ranks = read_mastery_ranks(items, progression["vision"], units, sorted(LEVEL_TABLES))
    scans = read_scans(units, maps, continents, map_area)
    location_names += [a["name"] for a in awakenings + mastery_ranks + scans]
    assert len(location_names) == len(set(location_names)), "duplicate location names"

    write_field_items_lua()
    write_gifts_lua(gifts, ships)
    write_shops_lua(shop_slots, items)
    write_quests_lua(side_quests, quest_starts, quest_items, quest_seconds)
    write_skills_lua(party_skills)
    write_scans_lua(scans, units)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write('"""Generated by tools/gen_apworld_data.py from data/*.tsv. Do not edit by hand."""\n\n')
        f.write(f"SHUFFLE_ID_LIMIT = {SHUFFLE_ID_LIMIT}\n\n")
        f.write("# AP item id -> name, kind (item | gil), game item id, count, category\n")
        f.write("ITEMS = " + pprint.pformat(items, width=110, sort_dicts=True) + "\n\n")
        f.write("# Chest locations: key (as the mod reports it), name, region, row, AP id, vanilla AP item\n")
        f.write("CHESTS = " + pprint.pformat(chests, width=110, sort_dicts=True) + "\n\n")
        f.write("# Shiny locations (data/game/field_items.tsv); condition is the spot's VisibleCondition,\n"
                "# seen is whether it was seen in game (data/shinies.tsv)\n")
        f.write("SHINIES = " + pprint.pformat(shinies, width=110, sort_dicts=True) + "\n\n")
        f.write("# Shinies holding a Tablet Shard (round 47)\n")
        f.write("TABLET_SHINIES = " + pprint.pformat(tablet_shinies, width=110, sort_dicts=True) + "\n\n")
        f.write("# The sanctum crystals; vanilla is None, as their visions are in the pool already\n")
        f.write("CRYSTALS = " + pprint.pformat(crystals, width=110, sort_dicts=True) + "\n\n")
        f.write("# Boss fights (data/bosses.tsv): kind is story, cave or optional; each holds a shuffled item\n")
        f.write("BOSSES = " + pprint.pformat(bosses, width=110, sort_dicts=True) + "\n\n")
        f.write("# Each boss's Crystal Fragment, locked on a location of its own; boss is its battle group\n")
        f.write("FRAGMENTS = " + pprint.pformat(fragments, width=110, sort_dicts=True) + "\n\n")
        f.write("# What helps in a boss fight (data/game/capabilities.tsv): party members by unit id and the\n"
                "# level they learn it, Visions by AP id and awakening, shop gear by item id with who can\n"
                "# wear it and the areas whose shops sell it\n")
        f.write("CAPABILITIES = " + pprint.pformat(capabilities, width=110, sort_dicts=True) + "\n\n")
        f.write(f"AIRSHIP_AREA = {AIRSHIP_AREA!r}\n\n")
        f.write(f"FRAGMENT_ITEM = {FRAGMENT_ITEM}\n\n")
        f.write(f"CHOCOBO_ITEM = {CHOCOBO_ITEM}\n\n")
        f.write("# The airship radar's treasures (data/radar.tsv): tier is how many Progressive Radars they need\n")
        f.write("RADAR = " + pprint.pformat(radar, width=110, sort_dicts=True) + "\n\n")
        f.write(f"RADAR_ITEM = {RADAR_ITEM}\n")
        f.write(f"RADAR_PARTS = {RADAR_PARTS}\n\n")
        f.write("# Chests holding a radar part: locations with the radar's treasures, a Potion in the pool\n")
        f.write("RADAR_PART_CHESTS = " + pprint.pformat(radar_part_chests, width=110, sort_dicts=True) + "\n\n")
        f.write(f"AIRSHIP_ITEM = {CONTINENT_ITEM_BASE + AIRSHIP_FLAG}\n\n")
        f.write("# Side quests (data/quests.tsv): the check is progress `counter` at or past `value`; steps are\n"
                "# the places it needs, one continent of each group; vision is a vision the reward gives\n")
        f.write("SIDE_QUESTS = " + pprint.pformat(side_quests, width=110, sort_dicts=True) + "\n\n")
        f.write("# Aileen's forge: the nth weapon forged, after Forger of Wills' steps and on the airship\n"
                "# deck, with n Adamantite\n")
        f.write("FORGE = " + pprint.pformat(forge, width=110, sort_dicts=True) + "\n\n")
        f.write(f"ADAMANTITE_ITEM = {ADAMANTITE_ITEM}\n\n")
        f.write("# The one-time NPC gifts (data/game/gifts.tsv): flag is the check; extra are the items a\n"
                "# second gift puts in the pool; needs_area a place the gift needs first\n")
        f.write("GIFTS = " + pprint.pformat(gifts, width=110, sort_dicts=True) + "\n\n")
        f.write("# The merchant ships' one-time sales (data/merchant_ships.tsv): flag is the check\n")
        f.write("SHIPS = " + pprint.pformat(ships, width=110, sort_dicts=True) + "\n\n")
        f.write("# The Arena's battles' first-time rewards (data/arena_battles.tsv), checked by each battle's\n"
                "# clear in the save; `arena` is the rank (round 137)\n")
        f.write("ARENA_BATTLES = " + pprint.pformat(arena_battles, width=110, sort_dicts=True) + "\n\n")
        f.write("# Shopsanity: every slot of a shop open at story 8000, keyed by shop and item (Stage C)\n")
        f.write("SHOPS = " + pprint.pformat(shop_slots, width=110, sort_dicts=True) + "\n\n")
        f.write(f"GAIA_HAMMER_ITEM = {GAIA_HAMMER * 1000 + 1}\n\n")
        f.write("# The espers that are items with shuffle_summons on (round 143, option round 155)\n")
        f.write(f"ESPER_ITEMS = {sorted(esper_items)!r}\n\n")
        f.write("# Summon quests that are locations with shuffle_summons on, by the flag their last row sets (round 143)\n")
        summons = [{"key": "summon:91", "name": "Ruby Cave: Carbuncle", "region": "Side Quests", "area": "Olderion",
                    "open_world": True, "id": SUMMON_LOCATION_BASE + 91, "vanilla": None, "flag": 91}]
        f.write("SUMMONS = " + pprint.pformat(summons, width=110, sort_dicts=True) + "\n\n")
        f.write("# Every party skill (idea 28, data/game/party_skills.tsv). A Limit Burst is never shuffled. Of\n"
                "# the rest, a level or story skill is a location (key, location, id) at its level; a Mechabo\n"
                "# quest's (level 0) is an item only. order is its place in its member's level order; caps what\n"
                "# it does in a boss fight; also the skills that come with it\n")
        f.write("PARTY_SKILLS = " + pprint.pformat(party_skills, width=110, sort_dicts=True) + "\n\n")
        f.write(f"PROGRESSIVE_SKILL_BASE = {PROGRESSIVE_SKILL_BASE}\n\n")
        f.write("# Vision awakening (idea 28, round 198): a location per Vision and awakening 1 to 3, sent as the\n"
                "# moogle raises it; awaken names the Vision's AP id and the level\n")
        f.write("AWAKENINGS = " + pprint.pformat(awakenings, width=110, sort_dicts=True) + "\n\n")
        f.write(f"AWAKEN_ITEM_BASE = {AWAKEN_ITEM_BASE}\n\n")
        f.write("# Mastery Ranks with a skill (idea 28, round 206): a location per Vision and rank for any member\n"
                "# (unit None), and one for each member; rank names the Vision's AP id and the rank's own item\n")
        f.write("MASTERY_RANKS = " + pprint.pformat(mastery_ranks, width=110, sort_dicts=True) + "\n\n")
        f.write("# Librasanity (idea 30): a location per enemy of a random battle, sent when the save says it was\n"
                "# scanned. places are where it is met, any one enough; a rare one holds only filler with exclude_rare_scans\n")
        f.write("SCANS = " + pprint.pformat(scans, width=110, sort_dicts=True) + "\n\n")
        f.write(f"LIBRA = {LIBRA}\nLIBRA_ITEM = {LIBRA_ITEM}\n\n")
        f.write("# Each Vision's Mastery Ranks with a skill, rank -> skill (data/game/vision_mastery.tsv); chaos\n"
                "# deals these (round 211)\n")
        f.write("RANK_SKILLS = " + pprint.pformat(read_rank_skills(), width=110, sort_dicts=True) + "\n\n")
        f.write("# Each Vision's awakening rows, levels 0 to 3, as their filled slots in order: [kind, skill],\n"
                "# kind 1 active, 2 passive (data/game/vision_awakening.tsv); chaos deals these (round 201)\n")
        f.write("VISION_ROWS = " + pprint.pformat(vision_rows, width=110, sort_dicts=True) + "\n\n")
        f.write("# What each skill does in a boss fight, on a member or a Vision (data/game/capabilities.tsv)\n")
        f.write("SKILL_CAPS = " + pprint.pformat(skill_caps, width=110, sort_dicts=True) + "\n\n")
        f.write("# Every skill the Visions teach, by awakening or Mastery Rank (round 212)\n")
        f.write("VISION_SKILL_NAMES = " + pprint.pformat(vision_skill_names, width=110, sort_dicts=True) + "\n\n")
        f.write("# The Visions' signature moves: only a Vision's own battle command lists them, so mixed chaos\n"
                "# deals them to awakening slots only (round 212)\n")
        f.write("SIGNATURE_SKILLS = " + pprint.pformat(signature_skills, width=110, compact=True) + "\n\n")
        f.write("# Chests and shinies that keep vanilla key items or valuables: not locations\n")
        f.write("KEPT_VANILLA = " + pprint.pformat(sorted(e["key"] for e in kept_chests + kept_shinies), width=110) + "\n\n")
        f.write("# Chest table rows with no box placed on any map: not locations\n")
        f.write("NO_BOX = " + pprint.pformat(sorted(no_box), width=110) + "\n\n")
        f.write("# Chest rows with no route at story 8000 (the burning castle, one castle room): not locations\n")
        f.write("NO_ROUTE = " + pprint.pformat(sorted(no_route), width=110) + "\n\n")
        f.write("# Progression items by group (AP ids): party members, visions, key items. One of each goes\n"
                "# in the pool when its option is on, except the party members a player starts with.\n")
        f.write("PROGRESSION = " + pprint.pformat(progression, width=110, sort_dicts=True) + "\n\n")
        f.write("# Items no location holds, added to the pool in place of filler (data/pool_additions.tsv)\n")
        f.write("POOL_ADDITIONS = " + pprint.pformat(pool_additions, width=110) + "\n\n")
        f.write("# Magicite Shard, Magicite, Magicite Cryst: the awakening tiers, lowest first\n")
        f.write(f"MAGICITE_ITEMS = {magicite_items!r}\n\n")
        f.write("# Filler item -> what it is worth (gil, or shop price times count): the cheapest go first\n")
        f.write("FILLER_VALUE = " + pprint.pformat(filler_value, width=110, sort_dicts=True) + "\n\n")
        f.write("# Continent name -> the AP id of its unlock item\n")
        f.write("CONTINENT_UNLOCKS = " + pprint.pformat(unlocks, width=110, sort_dicts=False) + "\n\n")
        f.write(f"UNIT_ITEM_BASE = {UNIT_ITEM_BASE}\n")
        f.write(f"FINAL_AREA = {FINAL_AREA!r}\n")
        f.write(f"OPEN_AREA = {OPEN_AREA!r}\n")
    print(f"{len(chests)} chest locations ({len(kept_chests)} kept vanilla, {len(no_box)} with no box), "
          f"{len(shinies)} shiny locations ({len(kept_shinies)} kept vanilla), {len(items)} items "
          f"({len(progression['party'])} party members, {len(progression['vision'])} visions, "
          f"{len(progression['key'])} key items) -> {OUT}")


if __name__ == "__main__":
    main()

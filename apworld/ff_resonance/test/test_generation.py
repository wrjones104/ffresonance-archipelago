import collections
import inspect
import json
import unittest
import re
from argparse import Namespace

from BaseClasses import CollectionState, ItemClassification, LocationProgressType, MultiWorld
from worlds import AutoWorld
from worlds.AutoWorld import call_all
from test.general import gen_steps

from ..data import ADAMANTITE_ITEM, AIRSHIP_ITEM, AWAKENINGS, FORGE, BOSSES, CHESTS, FILLER_VALUE, FRAGMENTS, GIFTS, CHOCOBO_ITEM, MAGICITE_ITEMS, MASTERY_RANKS, NO_ROUTE, POOL_ADDITIONS, RADAR, RADAR_ITEM, RADAR_PARTS, RADAR_PART_CHESTS, CONTINENT_UNLOCKS, CRYSTALS, FRAGMENT_ITEM, ITEMS, NO_BOX, PARTY_SKILLS, SIDE_QUESTS, TABLET_SHINIES, PROGRESSION, SHINIES, SHUFFLE_ID_LIMIT, UNIT_ITEM_BASE, SHIPS, ARENA_BATTLES, SHOPS, SUMMONS
from .. import boss_logic, locations
from ..boss_logic import BOSS_NEEDS, BOSS_TIER, ELEMENTS, MECHAMOG_SCAN, awakening, has_capability
from ..data import CAPABILITIES, LIBRA, LIBRA_ITEM, RANK_SKILLS, SCANS, SIGNATURE_SKILLS, SKILL_CAPS, VISION_ROWS, VISION_SKILL_NAMES
from ..items import CLASSIFICATIONS, FILLER_CATEGORIES, FILLER_ITEMS, FRAGMENT_NAME, HEALING_VISIONS, additions, item_name_groups
from ..locations import (GOAL_EVENT, LOCATION_KEY_TO_ID, PINNED_VISION_SKILLS, SEPHIROTH, VICTORY, chosen_bosses,
                         chosen_skills, seed_visions, skills_kept)
from ..options import ExcludedRegions, ExtraMagicite, FinalBossFragments, Goal, StartingContinent, TabletShardsRequired, TrapChance
from . import FFResonanceTestBase

# Round 77: location names are readable now; tests that pick a place by its number use the key.
NAME_OF_KEY = {loc["key"]: loc["name"] for loc in CHESTS + SHINIES + RADAR + TABLET_SHINIES + RADAR_PART_CHESTS}

ARTIFACT_IDS = (30000, 30018)    # DT_ArtifactItemData's rows
LAST_PALACE_CHEST = "chest:2031:24"   # Oblivion Palace's 4-Star Chamber: all 99 shards
PALACE_SHARDS = 99
MARAUDER, LIQUID_THUNDER, ANTLION = 9079, 9083, 9060   # battle groups: a cave master, a story boss, an optional boss
TARTAROSAURUS, BELMODAR, THE_HUNGER = 9112, 9004, 9012   # tier D, and two tier A with no needs
QUEST_LOCATIONS = 32    # the quest log's 33, less two boss quests (round 133: the Mechabo three are in), and Chloe's weapon event (2026-12-21)
QUEST_SECOND_REWARDS = 17   # round 98: 9 quests give a second item or a vision, 8 give gil
# Quest items the game never tests (docs/side_quests.md, section 2): out of the pool.
QUEST_ONLY_ITEMS = (20020, 20023, 20024, 20025, 20026, 20027, 20028, 20029, 20030, 20031, 20032)
CAVE_MASTERS, STORY_BOSSES, OPTIONAL_BOSSES = 15, 34, 4   # round 71: ten more; round 72: Behemoth out; round 121: Adrastea; round 134: seven more; round 152: Ignis; round 153: Leviathan, Lazarov; round 156: Evan out; round 158: Archwitch Fina; round 219: Umbra
ARENA_RANKS = 4   # round 135: one location per rank, behind arena_ranks
# Round 135: the Chamber of Arms pedestals whose base weapon a location holds; round 136: two more,
# whose weapons the merchant ships sell.
ARMS_FIGHTS = 12   # round 137: Alpherg and Sadalsuud, from the Arena's battles; 2026-12-21: Dabih, from Chloe's event
ESPERS = 6        # round 136: Ramuh, Titan, Ifrit, Shiva, Odin's Shadow; round 153: Bahamut
FRAGMENT_BOSSES = CAVE_MASTERS + STORY_BOSSES + OPTIONAL_BOSSES + ARENA_RANKS + ARMS_FIGHTS + ESPERS
ESPER_GROUPS = {int(b["key"].split(":")[1]) for b in BOSSES if b["kind"] == "esper"}
# The bosses TestBosses turns on: all but the Chamber of Arms (their own test).
BOSSES_ON = [b for b in BOSSES if "weapon" not in b]
FRAGMENTS_ON = [f for f in FRAGMENTS if "weapon" not in f]
TITAN, ODIN, GAIA_HAMMER = 9909, 9913, "Gaia Hammer"
ESPER_NAMES = ("Siren", "Ramuh", "Titan", "Ifrit", "Shiva", "Odin", "Carbuncle", "Leviathan", "Bahamut")
CARBUNCLE_QUEST = "Ruby Cave: Carbuncle"
ELNATH, SHAULA = 9924, 9943   # the Tome's and the Cloak's pedestals
DABIH = 9952                  # the Bow's
SHIP_SALES = 4   # ship 5's radar part is left out
TEGMINE, ANCIENT_HAMMER, SHERATAN = 9929, "Ancient Hammer", 9922   # a radar treasure's weapon, and a chest's
ARENA_RANK_1, ARENA_RANK_2, ARENA_RANK_3 = 9704, 9709, 9715   # each rank's last fight keys it
# Round 97: the NPC gifts are always locations, but the Magi-tenna's, which goes with the radar.
GIFTS_ON = [g for g in GIFTS if not g.get("radar_part")]
GIFT_EXTRAS = [i for g in GIFTS_ON for i in g.get("extra", [])]
BASE = CHESTS + GIFTS_ON
EARLY_LEVEL, FINA_GROUP_HEAL_LEVEL, MAX_LEVEL = 3, 25, 99   # boss levels: Fina has Cure at 3
RIBBON = 12065001
FORGE_WEAPONS = 8   # round 105: Aileen's forge, one Adamantite a weapon
RIBBONS = 2     # round 104: Ribbon is a rare steal and a story boss's drop, so no location holds one
COLOSSEUM_PROOFS = (29000, 29001, 29002, 29003)   # Fledgling, Brawler, Gladiator, Champion
HEALERS = {"Leah", "Ayaka", "Warrior of Light", "Cecil", "Tidus",
           "Y'shtola", "Lightning"}


def chest_location(test, key):
    name = next(c["name"] for c in CHESTS if c["key"] == key)
    return test.multiworld.get_location(name, test.player)


class TestDefault(FFResonanceTestBase):
    def test_chests_are_the_only_locations(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player) if loc.address is not None}
        self.assertEqual(names, {c["name"] for c in BASE})

    def test_pool_is_the_vanilla_contents_with_progression_in_place_of_filler(self) -> None:
        pool = [item.code for item in self.multiworld.itempool if item.player == self.player]
        starters = {UNIT_ITEM_BASE + 1001, UNIT_ITEM_BASE + 1002}
        unlocks = [ap_id for name, ap_id in CONTINENT_UNLOCKS.items() if name != "Grandshelt"]
        extra = [i for i in PROGRESSION["party"] if i not in starters] + PROGRESSION["vision"] + PROGRESSION["key"] + unlocks
        self.assertEqual(len(pool), len(BASE))
        for ap_id in extra:
            self.assertEqual(pool.count(ap_id), 1, ITEMS[ap_id]["name"])
        rest = list(pool)
        added = additions(self.world)
        for ap_id in extra + GIFT_EXTRAS + added:
            rest.remove(ap_id)
        vanilla = [c["vanilla"] for c in BASE]
        for ap_id in rest:
            vanilla.remove(ap_id)            # every other item is some location's vanilla content
        self.assertEqual(len(vanilla), len(extra) + len(GIFT_EXTRAS) + len(added))
        self.assertTrue(all(ITEMS[ap_id]["category"] in FILLER_CATEGORIES for ap_id in vanilla))

    def test_the_pool_has_the_gear_no_location_holds(self) -> None:
        """Round 104: two Ribbons and one of each enemy-only accessory (data/pool_additions.tsv)."""
        pool = [item.code for item in self.multiworld.itempool if item.player == self.player]
        self.assertEqual(pool.count(RIBBON), RIBBONS)
        for ap_id in set(POOL_ADDITIONS):
            self.assertFalse([c for c in CHESTS if c["vanilla"] == ap_id], ITEMS[ap_id]["name"])
            self.assertEqual(pool.count(ap_id), POOL_ADDITIONS.count(ap_id), ITEMS[ap_id]["name"])
            self.assertEqual(CLASSIFICATIONS[ITEMS[ap_id]["category"]], ItemClassification.useful)

    def test_additions_take_the_cheapest_filler(self) -> None:
        """Progression takes filler at random; the additions then take the cheapest left. So every
        filler item still in the pool is worth at least as much as each one the additions took."""
        pool = [item.code for item in self.multiworld.itempool if item.player == self.player]
        left = [ap_id for ap_id in pool if ap_id in FILLER_VALUE]
        gone = [c["vanilla"] for c in BASE if c["vanilla"] in FILLER_VALUE]
        for ap_id in left:
            gone.remove(ap_id)
        floor = min(FILLER_VALUE[ap_id] for ap_id in left)
        cheap = [ap_id for ap_id in gone if FILLER_VALUE[ap_id] <= floor]
        self.assertGreaterEqual(len(cheap), len(additions(self.world)))

    def test_a_healing_vision_is_placed_early(self) -> None:
        early = self.multiworld.local_early_items[self.player]
        self.assertEqual(len(early), 1)
        self.assertIn(next(iter(early)), HEALERS)
        self.assertEqual({ITEMS[ap_id]["name"] for ap_id in HEALING_VISIONS}, HEALERS)

    def test_progression_items_are_progression(self) -> None:
        for item in self.multiworld.itempool:
            if item.player == self.player and ITEMS[item.code]["category"] in ("party", "vision", "key", "continent", "magicite"):
                self.assertTrue(item.advancement, item.name)

    def test_goal_is_reachable(self) -> None:
        self.assertBeatable(False)
        self.collect_all_but(())
        self.assertBeatable(True)

    def test_the_start_is_one_continent(self) -> None:
        state = self.multiworld.state
        self.assertTrue(state.has("Grandshelt Unlock", self.player), "precollected")
        self.assertTrue(state.can_reach_region("Grandshelt", self.player))
        self.assertFalse(state.can_reach_region("Pharm", self.player))
        self.assertFalse(self.multiworld.get_location(GOAL_EVENT, self.player).can_reach(state))
        self.assertNotIn("Grandshelt Unlock", [i.name for i in self.multiworld.itempool if i.player == self.player])

    def test_each_unlock_opens_its_continent(self) -> None:
        self.collect_by_name(["Pharm Unlock"])
        self.assertTrue(self.multiworld.state.can_reach_region("Pharm", self.player))
        self.assertTrue(chest_location(self, "chest:3260:2").can_reach(self.multiworld.state), "Mt. Reizan, below Ignis")
        self.assertFalse(self.multiworld.state.can_reach_region("Gronoa", self.player))

    def test_places_with_no_route_are_not_locations(self) -> None:
        """Round 72: the burning Grandshelt Castle (3020) is the prologue's: its chests are not
        locations. The Imperial Residences (2113) are reached by the Zoldaad streetcar. Round 73:
        the attacked Old Town of Olderion (3090) is chapter 3's."""
        self.assertTrue(NO_ROUTE and all(key.startswith(("chest:3020:", "chest:3090:")) or key == "chest:2012:1"
                                         for key in NO_ROUTE))
        self.assertNotIn("chest:2012:1", LOCATION_KEY_TO_ID, "the castle room the user could not find (round 72)")
        for chest in range(3):
            self.assertNotIn(f"chest:3090:{chest}", LOCATION_KEY_TO_ID, "Old Town, Olderion (round 73)")
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertNotIn("Grandshelt Castle Chest 8", names)
        self.assertNotIn("Old Town, Olderion Chest 1", names)
        residences = self.multiworld.get_location("Residential District - West House Chest", self.player)
        self.assertEqual(residences.progress_type, LocationProgressType.DEFAULT)
        self.assertEqual(residences.parent_region.name, "Zoldaad")
        # Round 44 walked into the Earth Shrine's inner part and opened its chests.
        self.assertNotEqual(self.multiworld.get_location("Earth Shrine - Interior Central-East Alcove Chest", self.player).progress_type,
                            LocationProgressType.EXCLUDED)

    def test_fina_psyche_is_behind_tellus(self) -> None:
        """Round 71: Fina's Psyche is reached past Tellus (Tower of Mysidia, tier B): a third party
        member and two continents, on top of Mysidia. Round 73: and Wind, a healer, and a group heal
        or Earth resistance. Fina heals, Jake has Wind."""
        chest = self.multiworld.get_location("Fina's Psyche - West Camp Tent NE Corner Chest", self.player)
        self.assertNotEqual(chest.progress_type, LocationProgressType.EXCLUDED)
        # Round 74: Tower of Mysidia Chest 3, on the top floor, is past Tellus too (a tester's seed).
        top = chest_location(self, "chest:3200:2")
        self.collect_by_name(["Mysidia Unlock", "Fina"])
        self.collect_visions(4)
        self.assertTrue(chest_location(self, "chest:3200:0").can_reach(self.multiworld.state), "the tower's lower floors")
        self.assertFalse(chest.can_reach(self.multiworld.state), "no Wind")
        self.assertFalse(top.can_reach(self.multiworld.state), "no Wind")
        self.collect_by_name(["Jake"])
        self.assertTrue(chest.can_reach(self.multiworld.state))
        self.assertTrue(top.can_reach(self.multiworld.state))

    def test_gronoa_plateau_is_behind_lux(self) -> None:
        """Round 74 (a tester): Lux on the Rugged Mountain Path holds Gronoa's south-west plateau
        (Duggle, Gronoa Shrine, Sanctissimus Shrine), and the airship cannot land there. Lux is
        tier C: four party members, four continents, a group heal or a revive. She acts twice a
        turn, so one member more."""
        duggle = chest_location(self, "chest:2160:0")
        self.collect_by_name(["Gronoa Unlock"])
        self.collect_visions(5)
        self.assertTrue(chest_location(self, "chest:2150:0").can_reach(self.multiworld.state), "Gaberada's side")
        self.assertTrue(chest_location(self, "chest:3230:0").can_reach(self.multiworld.state), "the path before Lux")
        self.assertFalse(duggle.can_reach(self.multiworld.state), "the airship is no way past Lux")
        self.collect_by_name(["Pharm Unlock", "Mysidia Unlock", "Fina", "Nichol"])
        self.assertFalse(duggle.can_reach(self.multiworld.state), "four members")
        self.collect_by_name(["Jake"])
        self.assertTrue(duggle.can_reach(self.multiworld.state))

    def test_pharm_plateau_is_behind_ignis(self) -> None:
        """Round 74: Ignis at the top of Mt. Reizan (tier C) holds Lake Ryusei, the Forest Path and
        the Wandering Lands. The mountain's own chests are below him."""
        forest = chest_location(self, "chest:3271:0")
        self.collect_by_name(["Pharm Unlock"])
        self.collect_visions(4)
        self.assertTrue(chest_location(self, "chest:3260:2").can_reach(self.multiworld.state))
        self.assertFalse(forest.can_reach(self.multiworld.state))
        self.collect_by_name(["Gronoa Unlock", "Mysidia Unlock", "Fina", "Nichol"])
        self.assertTrue(forest.can_reach(self.multiworld.state))

    def test_sanctissimus_is_behind_its_first_three_bosses(self) -> None:
        """Round 72: Sanctissimus Shrine's chests are past Archaeoaevis, Dad Bomb and Test Rider
        (tier C): four party members and four continents, on top of Gronoa. Round 73: and a group
        heal or a revive, which Fina has from level 25. Round 74: Dad Bomb, Test Rider and Lux (on
        the way) act twice a turn, so five members."""
        chest = self.multiworld.get_location("Sanctissimus Shrine - Upper East Hall NW Corner Chest", self.player)
        self.collect_by_name(["Gronoa Unlock", "Pharm Unlock", "Mysidia Unlock"])
        self.collect_by_name(["Nichol", "Lid", "Jake"])
        self.collect_visions(5)
        self.assertFalse(chest.can_reach(self.multiworld.state), "no group heal or revive")
        self.remove_by_name(["Lid"])
        self.collect_by_name(["Fina"])
        self.assertTrue(chest.can_reach(self.multiworld.state))
        self.remove_by_name(["Nichol"])
        self.assertFalse(chest.can_reach(self.multiworld.state), "four members are not enough")

    def test_zoldaad_dungeon_needs_its_key(self) -> None:
        chest = self.multiworld.get_location("Zoldaad Dungeon - East Wing West Cell Chest", self.player)
        self.collect_by_name(["Zoldaad Unlock"])
        self.assertFalse(chest.can_reach(self.multiworld.state))
        self.collect_by_name(["Dungeon Key"])
        self.assertTrue(chest.can_reach(self.multiworld.state))

    def test_zoldaad_throne_room_needs_its_key(self) -> None:
        # Round 107 (the user): both chests are past the Throne Room Key's door.
        chests = [self.multiworld.get_location(name, self.player) for name in
                  ("Zoldaad Castle - Throne Room West Bushes Chest", "Zoldaad Castle - Upper Tower SW Alcove Chest")]
        self.collect_by_name(["Zoldaad Unlock"])
        for chest in chests:
            self.assertFalse(chest.can_reach(self.multiworld.state), chest.name)
        self.collect_by_name(["Throne Room Key"])
        for chest in chests:
            self.assertTrue(chest.can_reach(self.multiworld.state), chest.name)

    def test_abandoned_cabin_needs_its_key(self) -> None:
        # Round 106 (the user): the cabin's door says it is locked without the Cabin Key.
        chest = self.multiworld.get_location("Abandoned Cabin - NW Corner Chest", self.player)
        self.collect_by_name(["Pharm Unlock"])
        self.assertFalse(chest.can_reach(self.multiworld.state))
        self.collect_by_name(["Cabin Key"])
        self.assertTrue(chest.can_reach(self.multiworld.state))

    def test_slot_data(self) -> None:
        slot_data = self.world.fill_slot_data()
        self.assertEqual(slot_data["goal"], "final_boss")
        self.assertEqual(slot_data["mod_protocol"], 2)
        self.assertEqual(slot_data["world_build"], "dev", "round 74: a world run from its folder")
        self.assertEqual(slot_data["starting_party"], [1001, 1002])
        self.assertEqual(slot_data["starting_continent"], "Grandshelt")
        self.assertIs(slot_data["open_world"], True)
        self.assertEqual(slot_data["start_with_chocobo"], 1)
        self.assertEqual(slot_data["start_with_airship"], 1)
        self.assertIs(slot_data["death_link"], False, "DeathLink is off by default")
        self.assertEqual((slot_data["death_link_mode"], slot_data["death_link_hp_loss"]), ("death", 30))
        self.assertEqual((slot_data["music_shuffle"], slot_data["music_seed"]), ("off", 0),
                         "round 193: the music shuffle is off by default, with no seed")

    def test_the_chocobo_is_not_in_the_pool(self) -> None:
        self.assertNotIn(CHOCOBO_ITEM, [i.code for i in self.multiworld.itempool if i.player == self.player])

    def test_no_proof_of_victory_is_in_the_pool(self) -> None:
        # Round 108: the Colosseum gives each proof at its rank clear, and no location needs one.
        pool = {item.code for item in self.multiworld.itempool if item.player == self.player}
        self.assertFalse(pool & {game_id * 1000 + 1 for game_id in COLOSSEUM_PROOFS})


class TestPharmBehindTellus(FFResonanceTestBase):
    options = {"include_tablet_shards": True, "include_bosses": True, "start_with_airship": False,
               "final_boss_characters": 2, "final_boss_visions": 0, "final_boss_fragments": 3}

    def test_north_woods_and_wandering_lands_are_behind_tellus(self) -> None:
        south_chest = chest_location(self, "chest:3271:0")
        north_chest = chest_location(self, "chest:3271:1")
        north_shard = self.multiworld.get_location(NAME_OF_KEY["shiny:3271:1"], self.player)
        wandering_chest = chest_location(self, "chest:3272:0")
        wandering_shard = self.multiworld.get_location(NAME_OF_KEY["shiny:3272:0"], self.player)
        umbra = self.multiworld.get_location("Wandering Lands: Umbra", self.player)

        self.collect_by_name(["Airship", "Pharm Unlock", "Gronoa Unlock", "Mysidia Unlock", "Fina", "Nichol"])
        self.collect_visions(4)
        self.assertTrue(south_chest.can_reach(self.multiworld.state))
        for loc in (north_chest, north_shard, wandering_chest, wandering_shard, umbra):
            self.assertFalse(loc.can_reach(self.multiworld.state), loc.name)

        self.collect_by_name(["Jake"])
        self.collect_visions(5)
        for loc in (north_chest, north_shard, wandering_chest, wandering_shard):
            self.assertTrue(loc.can_reach(self.multiworld.state), loc.name)
        self.assertFalse(umbra.can_reach(self.multiworld.state), "Tier D needs 6 continents")

        self.collect_by_name(["Lanzelt Unlock", "Kolobos Unlock"])
        self.assertTrue(umbra.can_reach(self.multiworld.state))


class TestDeathLink(FFResonanceTestBase):
    """DeathLink on: the client reads it from the slot data; older mods still connect, without DeathLink."""
    options = {"death_link": True}

    def test_slot_data(self) -> None:
        slot_data = self.world.fill_slot_data()
        self.assertIs(slot_data["death_link"], True)
        self.assertEqual(slot_data["mod_protocol"], 2, "older mods still connect, without DeathLink")


class TestDeathLinkHpLoss(FFResonanceTestBase):
    """Round 182: the mode and the HP loss go to the client by name and number."""
    options = {"death_link": True, "death_link_mode": "hp_loss", "death_link_hp_loss": 45}

    def test_slot_data(self) -> None:
        slot_data = self.world.fill_slot_data()
        self.assertEqual((slot_data["death_link_mode"], slot_data["death_link_hp_loss"]), ("hp_loss", 45))


class TestMusicShuffle(FFResonanceTestBase):
    """Round 193 (idea 9): the music shuffle's seed goes to the client, which writes cfg music."""
    options = {"music_shuffle": "every_area"}

    def test_slot_data(self) -> None:
        slot_data = self.world.fill_slot_data()
        self.assertEqual(slot_data["music_shuffle"], "every_area", "round 195: the mode by name")
        self.assertTrue(1 <= slot_data["music_seed"] <= 2147483646)


class TestChocoboItem(FFResonanceTestBase):
    options = {"start_with_chocobo": False}

    def test_the_chocobo_takes_a_filler_place(self) -> None:
        pool = [i for i in self.multiworld.itempool if i.player == self.player]
        self.assertEqual(len(pool), len(BASE))
        chocobos = [i for i in pool if i.code == CHOCOBO_ITEM]
        self.assertEqual(len(chocobos), 1)
        self.assertTrue(chocobos[0].advancement)
        self.assertEqual(ITEMS[CHOCOBO_ITEM]["game_id"], 30002, "the game's Choboco Saddle")

    def test_slot_data(self) -> None:
        self.assertEqual(self.world.fill_slot_data()["start_with_chocobo"], 0)


class TestAirshipItem(FFResonanceTestBase):
    """Round 69: on foot from Grandshelt. The bridges and the ferry need only the far side's unlock."""
    options = {"start_with_airship": False, "include_crystals": True}

    def test_the_airship_is_a_progression_item(self) -> None:
        airships = [i for i in self.multiworld.itempool if i.player == self.player and i.code == AIRSHIP_ITEM]
        self.assertEqual(len(airships), 1)
        self.assertTrue(airships[0].advancement)
        self.assertEqual(self.world.fill_slot_data()["start_with_airship"], 0)

    def test_walk_and_sail_without_the_airship(self) -> None:
        state = self.multiworld.state
        self.collect_by_name(["Lanzelt Unlock", "Kolobos Unlock", "Dirnado Unlock", "Mysidia Unlock"])
        for continent in ("Grandshelt", "Lanzelt", "Kolobos", "Dirnado"):
            self.assertTrue(state.can_reach_region(continent, self.player), continent)
        self.assertFalse(state.can_reach_region("Mysidia", self.player), "Mysidia has no port and no bridge")
        self.assertFalse(state.can_reach_region("Olderion", self.player), "no Olderion Unlock")
        self.collect_by_name(["Airship"])
        self.assertTrue(state.can_reach_region("Mysidia", self.player))

    def test_a_bridge_needs_the_far_side(self) -> None:
        self.collect_by_name(["Kolobos Unlock"])
        self.assertFalse(self.multiworld.state.can_reach_region("Kolobos", self.player), "Lanzelt is between")

    def test_an_airship_only_place_needs_it(self) -> None:
        """Round 71: the Sanctum of Light (Clive) in Grandshelt is reached only from the air."""
        self.collect_by_name(["Grandshelt Unlock", "Lanzelt Unlock"])
        self.assertTrue(self.multiworld.state.can_reach_region("Grandshelt", self.player))
        sanctum = self.multiworld.get_location("Sanctum of Light (Clive)", self.player)
        self.assertFalse(sanctum.can_reach(self.multiworld.state))
        self.collect_by_name(["Airship"])
        self.assertTrue(sanctum.can_reach(self.multiworld.state))

    def test_the_tower_needs_the_airship(self) -> None:
        self.collect_all_but(["Airship"])
        self.assertFalse(self.multiworld.state.can_reach_region("Crystal Tower", self.player))
        self.assertFalse(self.multiworld.get_location(GOAL_EVENT, self.player).can_reach(self.multiworld.state))

    def test_the_tower_third_section_is_past_behemoth(self) -> None:
        """Round 73 (the user): the tower's first two sections need only the Airship. Chests 3 and 6
        to 9 are past Behemoth, which needs a tier C party (round 162) with Wind or Light."""
        self.collect_by_name(["Airship"])
        state = self.multiworld.state
        for n in (1, 2, 4, 5, 10, 11):
            self.assertTrue(self.multiworld.get_location(NAME_OF_KEY[f"chest:3280:{n - 1}"], self.player).can_reach(state), n)
        third = [self.multiworld.get_location(NAME_OF_KEY[f"chest:3280:{n - 1}"], self.player) for n in (3, 6, 7, 8, 9)]
        self.assertFalse(any(chest.can_reach(state) for chest in third))
        self.assertFalse(self.multiworld.get_location(GOAL_EVENT, self.player).can_reach(state))
        self.collect_all_but([])
        self.assertTrue(all(chest.can_reach(self.multiworld.state) for chest in third))


class TestAirshipOnlyShinies(FFResonanceTestBase):
    options = {"start_with_airship": False, "include_shinies": True}

    def test_olderion_landing_spots_need_the_airship(self) -> None:
        """Round 73 (the user): four world map shinies in Olderion are reached only from the air."""
        self.collect_by_name(["Lanzelt Unlock", "Olderion Unlock"])
        self.assertTrue(self.multiworld.state.can_reach_region("Olderion", self.player), "by the bridge and the ferry")
        shinies = [self.multiworld.get_location(NAME_OF_KEY[f"shiny:1000:{n}"], self.player) for n in (36, 39, 68, 145)]
        self.assertFalse(any(shiny.can_reach(self.multiworld.state) for shiny in shinies))
        self.collect_by_name(["Airship"])
        self.assertTrue(all(shiny.can_reach(self.multiworld.state) for shiny in shinies))

    def test_zoldaad_sw_peninsula_needs_the_airship(self) -> None:
        """Round 108 (a tester): two shinies on Zoldaad's south-west peninsula are reached only from the air."""
        self.collect_by_name(["Lanzelt Unlock", "Zoldaad Unlock"])
        self.assertTrue(self.multiworld.state.can_reach_region("Zoldaad", self.player), "by the ferry")
        shinies = [self.multiworld.get_location(NAME_OF_KEY[f"shiny:1000:{n}"], self.player) for n in (57, 58)]
        self.assertFalse(any(shiny.can_reach(self.multiworld.state) for shiny in shinies))
        self.collect_by_name(["Airship"])
        self.assertTrue(all(shiny.can_reach(self.multiworld.state) for shiny in shinies))

    def test_dirnado_far_sw_headland_needs_the_airship(self) -> None:
        """Round 112 (a tester): the shiny west of the Sanctum of Onion Knight is reached only from the air."""
        shiny = self.multiworld.get_location(NAME_OF_KEY["shiny:1000:4"], self.player)
        self.collect_all_but(["Airship"])
        self.assertFalse(shiny.can_reach(self.multiworld.state))
        self.collect_by_name(["Airship"])
        self.assertTrue(shiny.can_reach(self.multiworld.state))


class TestAirshipItemFromMysidia(FFResonanceTestBase):
    """Round 69: a start with no port and no bridge still generates: the Airship is found there."""
    options = {"start_with_airship": False, "starting_continent": "mysidia"}

    def test_only_mysidia_at_first(self) -> None:
        state = self.multiworld.state
        self.assertTrue(state.can_reach_region("Mysidia", self.player))
        self.collect_by_name(["Lanzelt Unlock"])
        self.assertFalse(state.can_reach_region("Lanzelt", self.player))


class TestGronoaOnFoot(FFResonanceTestBase):
    """Round 204 (the user's seed): on foot from Gronoa with four unlocks and no Airship, bosses past the
    party were in logic. An unlock counts once its continent can be reached, and Gronoa has no port."""
    options = {"start_with_airship": False, "starting_continent": "gronoa", "include_bosses": True,
               "shuffle_party_skills": "vanilla"}

    def test_only_continents_in_reach_count(self) -> None:
        lux = self.multiworld.get_location("Rugged Mountain Path: Lux", self.player)
        rain_level_12 = self.multiworld.get_location(RAIN_LEVEL_12, self.player)
        self.collect_all_but(["Airship"])
        self.assertTrue(self.multiworld.state.can_reach_region("Gronoa", self.player))
        self.assertFalse(lux.can_reach(self.multiworld.state), "every unlock, and one continent")
        self.assertFalse(rain_level_12.can_reach(self.multiworld.state))
        self.collect_by_name(["Airship"])
        self.assertTrue(lux.can_reach(self.multiworld.state))
        self.assertTrue(rain_level_12.can_reach(self.multiworld.state))


class TestAirshipItemRealDefaults(FFResonanceTestBase, real_defaults=True):
    """Round 69: the full pool (shinies, crystals, bosses) fills with the airship off, from Pharm."""
    options = {"start_with_airship": False, "starting_continent": "pharm"}

    def test_the_airship_is_in_the_pool(self) -> None:
        self.assertIn(AIRSHIP_ITEM, [i.code for i in self.multiworld.itempool if i.player == self.player])


# Round 166 (the user): a default seed starts on foot on a random continent, so each of the nine
# must fill and be beatable with the real defaults (WorldTestBase's own tests, one class each).
for _continent in StartingContinent.options:
    globals()[f"TestOnFootFrom{_continent.title()}"] = type(
        f"TestOnFootFrom{_continent.title()}", (FFResonanceTestBase,),
        {"options": {"start_with_airship": False, "starting_continent": _continent}}, real_defaults=True)
    # Round 167: tier B asks for three Visions, and with visions unshuffled the third is in a sanctum.
    globals()[f"TestOnFootUnshuffledFrom{_continent.title()}"] = type(
        f"TestOnFootUnshuffledFrom{_continent.title()}", (FFResonanceTestBase,),
        {"options": {"start_with_airship": False, "starting_continent": _continent, "shuffle_visions": False}},
        real_defaults=True)


class TestDirnadoOnFoot(FFResonanceTestBase, real_defaults=True):
    """Round 73: the user's seed. On foot from Dilmagia, Liquid Thunder (tier B) holds the rest of
    Dirnado: three party members and a second continent, or the Airship to fly over it."""
    options = {"start_with_airship": False, "starting_continent": "dirnado", "starting_roster": 2,
               "starting_character_1": "Lasswell", "starting_character_2": "Archwitch Fina", "shuffle_visions": True,
               "include_side_quests": True}
    # Round 97 (the user): both end in the Dwarven Forge, past Liquid Thunder, and were in logic at once.
    FORGE_QUESTS = ("Quest: Lyrical Riddles", "Quest: Elven Maven")

    def reachable(self, name: str) -> bool:
        return self.multiworld.get_location(name, self.player).can_reach(self.multiworld.state)

    def test_forge_quests_wait_for_liquid_thunder(self) -> None:
        self.collect_visions(2)
        for name in self.FORGE_QUESTS:
            self.assertFalse(self.reachable(name), name)
        self.collect_by_name(["Lid", "Lanzelt Unlock", "Leah"])
        for name in self.FORGE_QUESTS:
            self.assertTrue(self.reachable(name), name)

    def test_forge_quests_by_airship(self) -> None:
        self.collect_by_name(["Airship"])
        for name in self.FORGE_QUESTS:
            self.assertTrue(self.reachable(name), name)

    def test_only_dilmagia_at_first(self) -> None:
        self.assertTrue(self.reachable("Dilmagia - NE Branch Corridor Chest"))
        self.assertTrue(self.reachable("Dilmagia Shipyard - Upper East Dock Tip Chest"))
        self.assertTrue(self.reachable("Mt. Thunderclap - Far-East Loop Bend Tablet Shard"))
        for name in ("Mt. Thunderclap: Liquid Thunder", "Mt. Thunderclap - Lower-Central Alcove Chest", "Dwarven Forge - SE Corridor Alcove Chest",
                     "Dwarven Forge: Mom Bomb", "World Map Shiny - Dirnado - Rocky Cove SE of Sanctum of Onion Knight", "Sanctum of Light (Zidane)"):
            self.assertFalse(self.reachable(name), name)

    def test_liquid_thunder_opens_the_rest(self) -> None:
        """Round 73: it needs Earth and a healer too. Lid's Mechabo Kick is Earth from level 1."""
        self.collect_visions(2)
        self.collect_by_name(["Lid"])
        self.assertFalse(self.reachable("Mt. Thunderclap: Liquid Thunder"), "a second continent too")
        self.collect_by_name(["Lanzelt Unlock"])
        self.assertFalse(self.reachable("Mt. Thunderclap: Liquid Thunder"), "no healer")
        self.collect_by_name(["Leah"])
        for name in ("Mt. Thunderclap: Liquid Thunder", "Dwarven Forge - SE Corridor Alcove Chest", "Wind Shrine - Upper-West Corridor Chest",
                     "Sanctum of Light (Zidane)"):
            self.assertTrue(self.reachable(name), name)

    def test_the_airship_flies_over_it(self) -> None:
        self.collect_by_name(["Airship"])
        self.assertFalse(self.reachable("Mt. Thunderclap: Liquid Thunder"))
        self.assertTrue(self.reachable("Dwarven Forge - SE Corridor Alcove Chest"))
        self.assertTrue(self.reachable("Wind Shrine - Upper-West Corridor Chest"))


DRAGONS_MAW_CHESTS = [f"chest:3010:{n}" for n in range(7)]
DRAGONS_MAW_NORTH_SHINY = "shiny:1000:149"
BYBLOS, INTANGIR, ROGUE_MAGITEK, BEHEMOTH_GROUP = 9035, 7042, 7057, 9051
BATTLES_PER_RANK = 5
POTION, HI_POTION, MURAKUMO = 1, 2, 10296
COLOSSEUM_WEAPONS, COLOSSEUM_ITEMS, AIRSHIP_ITEMS, DILMAGIA_ITEMS = 2022, 28, 25, 9
ARENA_RANK_1, ARENA_RANK_3 = 9704, 9715


class TestDragonsMaw(FFResonanceTestBase):
    """Round 78 (the user): every chest in Dragon's Maw is past Intangir, airship or not. The seed
    started with the airship, which put all of Dragon's Maw in logic while Intangir was not."""
    options = {"start_with_airship": True, "starting_continent": "pharm", "include_shinies": True}

    def test_dragons_maw_needs_intangir(self) -> None:
        state = self.multiworld.state
        chests = [chest_location(self, key) for key in DRAGONS_MAW_CHESTS]
        north = self.multiworld.get_location(NAME_OF_KEY[DRAGONS_MAW_NORTH_SHINY], self.player)
        # Round 137 (the user): the islet ESE of Dragon's Maw needs both its bosses beaten
        self.assertFalse(north.can_reach(state), "the islet is reached only through Dragon's Maw")
        self.assertEqual([c.name for c in chests if c.can_reach(state)], [], "not before Intangir")
        self.collect_all_but([])
        self.assertTrue(all(c.can_reach(state) for c in chests) and north.can_reach(state))


class TestDragonsMawOnFoot(FFResonanceTestBase):
    """Round 74 (a tester): on foot, Intangir (tier D) holds the world map past Dragon's Maw's north
    door. Round 137 (the user): the islet ESE of it is reached only through Dragon's Maw, so the
    Airship alone does not put its shiny in logic."""
    options = {"start_with_airship": False, "starting_continent": "pharm", "include_shinies": True}

    def test_the_north_side_needs_the_airship(self) -> None:
        north = self.multiworld.get_location(NAME_OF_KEY[DRAGONS_MAW_NORTH_SHINY], self.player)
        self.assertFalse(north.can_reach(self.multiworld.state))
        self.collect_by_name(["Airship"])
        self.assertFalse(north.can_reach(self.multiworld.state), "Intangir and the Rogue Magitek Weapon")
        self.assertFalse(chest_location(self, "chest:3010:0").can_reach(self.multiworld.state), "Intangir")


class TestUnshuffledVisions(FFResonanceTestBase):
    """Round 71 (the user's change): with visions not shuffled, Tronn and Leah come at the start and
    each sanctum holds its own vision."""
    options = {"shuffle_visions": False}

    def test_starters_are_given(self) -> None:
        state = self.multiworld.state
        self.assertTrue(state.has("Tronn", self.player) and state.has("Leah", self.player))

    def test_each_sanctum_holds_its_own_vision(self) -> None:
        for crystal in CRYSTALS:
            location = self.multiworld.get_location(crystal["name"], self.player)
            self.assertEqual(location.item.code, crystal["vision"], crystal["name"])

    def test_no_vision_in_the_pool(self) -> None:
        pool = [i for i in self.multiworld.itempool if i.player == self.player]
        self.assertFalse([i.name for i in pool if ITEMS[i.code]["category"] == "vision"])

    def test_no_early_vision(self) -> None:
        self.assertFalse(self.multiworld.local_early_items[self.player])


class TestTrackerRebuild(FFResonanceTestBase):
    """Round 72: Universal Tracker builds the world again from the slot data alone. A seed that
    started on foot in Mysidia showed 0 locations in logic: the tracker had rolled its own start."""
    options = {"start_with_airship": False, "starting_continent": "mysidia", "starting_character_1": "jake",
               "starting_character_2": "nichol", "shuffle_key_items": False}

    def rebuilt(self):
        slot_data = self.world.interpret_slot_data(dict(self.world.fill_slot_data()))
        multiworld = MultiWorld(1)
        multiworld.game[1] = self.game
        multiworld.player_name = {1: "Tracker"}
        multiworld.set_seed(None)
        args = Namespace()
        for name, option in AutoWorld.AutoWorldRegister.world_types[self.game].options_dataclass.type_hints.items():
            setattr(args, name, {1: option.from_any(option.default)})     # a tracker with no yaml
        multiworld.set_options(args)
        multiworld.re_gen_passthrough = {self.game: slot_data}
        multiworld.state = CollectionState(multiworld)
        for step in gen_steps:
            if step in ("generate_output",):
                continue
            call_all(multiworld, step)
        return multiworld

    def test_the_rebuild_is_the_same_world(self) -> None:
        multiworld = self.rebuilt()
        world = multiworld.worlds[1]
        self.assertEqual(world.starting_continent, "Mysidia")
        self.assertEqual(world.starting_party, self.world.starting_party)
        self.assertFalse(world.options.start_with_airship)
        self.assertFalse(world.options.shuffle_key_items)
        state = CollectionState(multiworld)
        state.collect(world.create_item("Mysidia Unlock"), True)
        in_logic = [loc for loc in multiworld.get_locations(1) if loc.address and loc.can_reach(state)]
        self.assertTrue(in_logic, "the start's locations are in logic")
        self.assertTrue(all(loc.parent_region.name == "Mysidia" for loc in in_logic))


class TestRadarTreasures(FFResonanceTestBase):
    """Round 72: the airship radar's 13 treasures are locations, opened by three Progressive Radars
    (1 to 5, 6 to 9, 10 to 13) in place of the radar's three parts."""
    options = {"include_radar_treasures": True, "start_with_airship": False}

    def test_three_radars_in_place_of_the_parts(self) -> None:
        pool = [i.code for i in self.multiworld.itempool if i.player == self.player]
        self.assertEqual(pool.count(RADAR_ITEM), 3)
        self.assertFalse(set(RADAR_PARTS) & set(pool))
        self.assertEqual(len(RADAR), 13)

    def test_the_resonance_stone_chest_is_a_location(self) -> None:
        # Round 75: Mt. Reizan's chest kept its vanilla Resonance Stone, so a tester found the
        # radar part the Progressive Radars replace. The mod empties it; here it is a location.
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertIn("Mt. Reizan - South Base Corner Chest", names)
        self.assertEqual([c["key"] for c in RADAR_PART_CHESTS], ["chest:3260:3"])

    def test_tiers_and_the_airship(self) -> None:
        state = self.multiworld.state
        first, sixth, last = (self.multiworld.get_location(NAME_OF_KEY[f"radar:{n}"], self.player) for n in (1, 6, 13))
        radars = self.get_items_by_name("Progressive Radar")
        self.collect(radars[0])
        self.assertFalse(first.can_reach(state), "they lie at sea: the Airship first")
        self.collect_by_name(["Airship"])
        self.assertTrue(first.can_reach(state))
        self.assertFalse(sixth.can_reach(state))
        self.collect(radars[1])
        self.assertTrue(sixth.can_reach(state))
        self.assertFalse(last.can_reach(state))
        self.collect(radars[2])
        self.assertTrue(last.can_reach(state))

    def test_slot_data(self) -> None:
        self.assertEqual(self.world.fill_slot_data()["include_radar_treasures"], 1)


class TestSideQuests(FFResonanceTestBase):
    """Round 78: the rewards of 28 quests from the game's quest log are locations. A quest needs
    the continents its steps are on, and the Airship for steps aboard it when the player starts
    on foot (docs/side_quests.md)."""
    options = {"include_side_quests": True, "start_with_airship": False, "starting_continent": "grandshelt"}

    def quest(self, name):
        return self.multiworld.get_location(f"Quest: {name}", self.player)

    def test_quests_are_locations(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertEqual(len(SIDE_QUESTS), QUEST_LOCATIONS + QUEST_SECOND_REWARDS)
        self.assertTrue({q["name"] for q in SIDE_QUESTS} <= names)
        self.assertIn('Quest: "Reunion"', names)
        self.assertIn('Quest: "Reunion" - Second Reward', names)

    def test_second_rewards_go_to_the_pool(self) -> None:
        """Round 98 (the user): a quest's second reward is a location of its own, with the same
        logic as the quest. Its item or gil goes into the pool; a vision is there already."""
        by_key = {q["key"]: q for q in SIDE_QUESTS}
        secrets, riddles = by_key["quest2:16"], by_key["quest2:18"]
        self.assertEqual(ITEMS[secrets["vanilla"]]["name"], "Magicite Shard")
        self.assertEqual(ITEMS[riddles["vanilla"]]["name"], "800 Gil")
        self.assertIn(riddles["vanilla"], self.world.vanilla_items, "filler: a progression item may take its place")
        amelia = by_key["quest2:22"]
        self.assertIsNone(amelia["vanilla"])
        self.assertNotIn("vision", by_key["quest:22"], "the quest's own location holds the Magicite")
        for second in (q for q in SIDE_QUESTS if q["key"].startswith("quest2:")):
            first = by_key["quest:" + second["key"].split(":")[1]]
            self.assertEqual((second["steps"], second.get("past_boss"), second["after"]),
                             (first["steps"], first.get("past_boss"), first["after"]), second["name"])

    def test_forger_of_wills_needs_all_three_continents(self) -> None:
        # Three NPCs, in Dilmagia, the Rebel Hideout and the Village of Kol, each move the counter
        # on by one, in any order: all three are needed, not any one.
        state = self.multiworld.state
        self.collect_by_name(["Airship", "Dirnado Unlock", "Lanzelt Unlock"])
        self.assertFalse(self.quest("Forger of Wills").can_reach(state))
        self.collect_by_name(["Zoldaad Unlock"])
        self.assertTrue(self.quest("Forger of Wills").can_reach(state))

    def test_mechabo_hunts_need_their_continents(self) -> None:
        """Round 133: each Mechabo step is a quest board hunt of an enemy met on one continent
        (data/game/encounters.tsv): Ipooh in Dirnado; then Dhorme Chimera, Medusa, Destroyer and
        Sandworm in Lanzelt, Dirnado, Olderion and Zoldaad; then Mahadeva and Malbodoom in Mysidia
        and Gronoa, with Verun on the airship. Verun's forge is past Liquid Thunder on foot."""
        by_key = {q["key"]: q for q in SIDE_QUESTS}
        self.assertEqual(by_key["quest:17"]["steps"], [("Dirnado",)])
        self.assertEqual(by_key["quest:26"]["steps"], [("Dirnado",), ("Lanzelt",), ("Olderion",), ("Zoldaad",)])
        self.assertEqual(set(by_key["quest:27"]["steps"]) - set(by_key["quest:26"]["steps"]),
                         {("Airship",), ("Gronoa",), ("Mysidia",)})
        self.assertTrue(all(by_key[k]["past_boss"] == LIQUID_THUNDER for k in ("quest:17", "quest:26", "quest:27")))
        state = self.multiworld.state
        self.collect_by_name(["Airship", "Dirnado Unlock", "Lanzelt Unlock", "Olderion Unlock"])
        self.assertTrue(self.quest("Arise, Mechabo!").can_reach(state))
        self.assertFalse(self.quest("Mechabo Evolved").can_reach(state), "Sandworm is in Zoldaad")
        self.collect_by_name(["Zoldaad Unlock"])
        self.assertTrue(self.quest("Mechabo Evolved").can_reach(state))
        self.collect_by_name(["Mysidia Unlock"])
        self.assertFalse(self.quest("Mechabo Unleashed").can_reach(state), "Malbodoom is in Gronoa")
        self.collect_by_name(["Gronoa Unlock"])
        self.assertTrue(self.quest("Mechabo Unleashed").can_reach(state))

    def test_a_step_aboard_needs_the_airship(self) -> None:
        # Last Respite is in Grandshelt, the start, but its last step is on the airship's deck.
        state = self.multiworld.state
        self.assertFalse(self.quest("Last Respite").can_reach(state))
        self.collect_by_name(["Airship"])
        self.assertTrue(self.quest("Last Respite").can_reach(state))

    def test_a_later_quest_needs_the_one_before(self) -> None:
        errand = next(q for q in SIDE_QUESTS if q["key"] == "quest:22")
        token = next(q for q in SIDE_QUESTS if q["key"] == "quest:6")
        self.assertEqual(errand["after"], ["quest:6"])
        self.assertTrue(set(token["steps"]) <= set(errand["steps"]))

    def test_token_legacy_and_errands_end_need_the_throne_room_key(self) -> None:
        """Round 112 (a tester): Token Legacy ends at an NPC past the Throne Room Key's door, and
        Errand's End starts after it, with a step at the same NPC."""
        quests = [self.multiworld.get_location(name, self.player) for name in
                  ("Quest: Token Legacy", "Quest: Errand's End", "Quest: Errand's End - Second Reward")]
        self.collect_all_but(["Throne Room Key"])
        for quest in quests:
            self.assertFalse(quest.can_reach(self.multiworld.state), quest.name)
        self.collect_by_name(["Throne Room Key"])
        for quest in quests:
            self.assertTrue(quest.can_reach(self.multiworld.state), quest.name)

    def test_rewards_go_to_the_pool_and_quest_items_do_not(self) -> None:
        pool = [i.code for i in self.multiworld.itempool if i.player == self.player]
        mercy = next(q for q in SIDE_QUESTS if q["key"] == "quest:20")
        self.assertIn(mercy["vanilla"], pool, "Iwakirimaru")
        self.assertIn(20021001, pool, "the Throne Room Key: its door tests it")
        for game_id in QUEST_ONLY_ITEMS:
            self.assertNotIn(game_id * 1000 + 1, pool, ITEMS[game_id * 1000 + 1]["name"])
            self.assertNotIn(game_id * 1000 + 1, PROGRESSION["key"])

    def test_goal_is_reachable(self) -> None:
        self.collect_all_but(())
        self.assertBeatable(True)

    def test_slot_data(self) -> None:
        self.assertEqual(self.world.fill_slot_data()["include_side_quests"], 1)


class TestBeyondTheBlueParty(FFResonanceTestBase):
    """Round 112 (a tester): Beyond the Blue needs a party of 4. Two start; two more must come."""
    options = {"include_side_quests": True, "start_with_airship": True, "starting_continent": "dirnado",
               "starting_roster": 2, "starting_character_1": "rain", "starting_character_2": "lasswell",
               "shuffle_party_members": True}

    def test_two_more_members(self) -> None:
        quest = self.multiworld.get_location("Quest: Beyond the Blue", self.player)
        self.assertFalse(quest.can_reach(self.multiworld.state))
        self.collect_by_name(["Fina"])
        self.assertFalse(quest.can_reach(self.multiworld.state))
        self.collect_by_name(["Lid"])
        self.assertTrue(quest.can_reach(self.multiworld.state))


class TestBeyondTheBlueNoNewMembers(FFResonanceTestBase):
    """Round 112: with party members not shuffled, nobody joins a party of 2: filler only."""
    options = {"include_side_quests": True, "starting_roster": 2, "shuffle_party_members": False}

    def test_filler_only(self) -> None:
        quest = self.multiworld.get_location("Quest: Beyond the Blue", self.player)
        self.assertEqual(quest.progress_type, LocationProgressType.EXCLUDED)


class TestSideQuestsUnshuffledVisions(FFResonanceTestBase):
    """Round 78: with visions not shuffled, a vision quest holds its own vision, as a sanctum does."""
    options = {"include_side_quests": True, "shuffle_visions": False}

    def test_a_vision_quest_holds_its_vision(self) -> None:
        """Round 98: on its second reward's location; the quest's own holds a shuffled item."""
        visions = [q for q in SIDE_QUESTS if "vision" in q]
        self.assertTrue(visions and all(q["key"].startswith("quest2:") for q in visions))
        for quest in visions:
            self.assertEqual(self.multiworld.get_location(quest["name"], self.player).item.code, quest["vision"])

    def test_no_vision_in_the_pool(self) -> None:
        pool = [i for i in self.multiworld.itempool if i.player == self.player]
        self.assertFalse([i.name for i in pool if ITEMS[i.code]["category"] == "vision"])


class TestSideQuestsRealDefaults(FFResonanceTestBase, real_defaults=True):
    """Round 78: with every other default on (bosses, shinies, radar), the seed still fills."""
    options = {"include_side_quests": True, "start_with_airship": False}

    def test_every_quest_is_a_location(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertTrue({q["name"] for q in SIDE_QUESTS} <= names)


class TestNoSideQuests(FFResonanceTestBase):
    def test_no_quest_is_a_location(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertFalse({q["name"] for q in SIDE_QUESTS} & names)


class TestRadarPartChestWithoutTreasures(FFResonanceTestBase):

    def test_no_radar_no_chest(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertNotIn("Mt. Reizan - South Base Corner Chest", names)


class TestShinies(FFResonanceTestBase):
    options = {"include_shinies": True}

    def test_shinies_are_locations(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player) if loc.address is not None}
        self.assertEqual(names, {loc["name"] for loc in BASE + SHINIES})


class TestTabletShards(FFResonanceTestBase):
    options = {"include_tablet_shards": True}

    def test_shards_are_locations_and_items(self) -> None:
        self.assertEqual(len(TABLET_SHINIES), 99)
        names = {loc.name for loc in self.multiworld.get_locations(self.player) if loc.address is not None}
        self.assertEqual(names, {loc["name"] for loc in BASE + TABLET_SHINIES})
        shards = [i for i in self.multiworld.itempool if i.player == self.player and i.name == "Tablet Shard"]
        self.assertEqual(len(shards), len(TABLET_SHINIES))

    def test_the_palace_chests_need_their_shards(self) -> None:
        last = chest_location(self, LAST_PALACE_CHEST)
        shards = [i for i in self.multiworld.itempool if i.player == self.player and i.name == "Tablet Shard"]
        self.assertTrue(all(i.advancement for i in shards), "the last chest counts every shard")
        self.collect_all_but(["Tablet Shard"])
        self.assertFalse(last.can_reach(self.multiworld.state))
        self.collect(shards[:PALACE_SHARDS - 1])
        self.assertFalse(last.can_reach(self.multiworld.state))
        self.collect(shards[PALACE_SHARDS - 1:])
        self.assertTrue(last.can_reach(self.multiworld.state))
        first = chest_location(self, "chest:2031:0")
        self.assertEqual(first.progress_type, LocationProgressType.DEFAULT)

    def test_shards_made_like_the_tracker_makes_them_count(self) -> None:
        # Round 75: Universal Tracker makes each received item with create_item. Shards made that
        # way were "useful", so it counted none, and Oblivion Palace left its logic.
        last = chest_location(self, LAST_PALACE_CHEST)
        self.collect_all_but(["Tablet Shard"])
        for _ in range(PALACE_SHARDS):
            self.collect(self.world.create_item("Tablet Shard"))
        self.assertTrue(last.can_reach(self.multiworld.state))


class TestCrystals(FFResonanceTestBase):
    options = {"include_crystals": True}

    def test_crystals_are_locations(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player) if loc.address is not None}
        self.assertEqual(names, {loc["name"] for loc in BASE + CRYSTALS})

    def test_there_is_an_item_for_each(self) -> None:
        pool = [item for item in self.multiworld.itempool if item.player == self.player]
        self.assertEqual(len(pool), len(BASE) + len(CRYSTALS))

    def test_a_sanctum_is_on_the_continent_of_its_door(self) -> None:
        # Round 63: the Warrior of Light's and Cloud's doors are on Lanzelt, Terra's on Kolobos
        # (the airship landing points had said Kolobos, Dirnado and Lanzelt)
        area = {c["key"]: c["area"] for c in CRYSTALS}
        self.assertEqual((area["crystal:10203"], area["crystal:10208"], area["crystal:10201"]),
                         ("Lanzelt", "Lanzelt", "Kolobos"))


class TestBosses(FFResonanceTestBase):
    options = {"include_bosses": True, "final_boss_characters": 2, "final_boss_visions": 0, "final_boss_fragments": 3,
               "arena_ranks": ARENA_RANKS, "shuffle_summons": False, "priority_espers": False}

    def boss_location(self, group):
        name = next(b["name"] for b in BOSSES_ON if b["key"] == f"boss:{group}")
        return self.multiworld.get_location(name, self.player)

    def test_bosses_are_locations(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player) if loc.address is not None}
        # Round 137: with arena_ranks 4, every Arena battle's first-time reward too
        self.assertEqual(names, {loc["name"] for loc in BASE + BOSSES_ON + FRAGMENTS_ON + ARENA_BATTLES})

    def test_every_boss_holds_a_shuffled_item_and_gives_a_fragment(self) -> None:
        """Round 97 (the user): story bosses, cave masters and optional bosses alike."""
        for boss in BOSSES_ON:
            self.assertIsNone(self.multiworld.get_location(boss["name"], self.player).item, boss["name"])
        for fragment in FRAGMENTS_ON:
            item = self.multiworld.get_location(fragment["name"], self.player).item
            self.assertEqual((item.name, item.code, item.advancement), (FRAGMENT_NAME, FRAGMENT_ITEM, True), fragment["name"])
        pool = [item.code for item in self.multiworld.itempool if item.player == self.player]
        self.assertNotIn(FRAGMENT_ITEM, pool)
        self.assertEqual(len(pool), len(BASE) + len(BOSSES_ON) + len(ARENA_BATTLES))

    def test_a_fragment_needs_what_its_boss_needs(self) -> None:
        boss, fragment = self.boss_location(TARTAROSAURUS), self.multiworld.get_location(
            next(f["name"] for f in FRAGMENTS_ON if f["boss"] == TARTAROSAURUS), self.player)
        self.collect_visions(5)
        self.collect_by_name(["Pharm Unlock", "Lanzelt Unlock", "Kolobos Unlock", "Dirnado Unlock", "Olderion Unlock"])
        self.collect_by_name(["Fina", "Lid", "Nichol"])
        self.assertTrue(boss.can_reach(self.multiworld.state) and fragment.can_reach(self.multiworld.state))
        self.remove_by_name(["Nichol"])
        self.assertFalse(boss.can_reach(self.multiworld.state) or fragment.can_reach(self.multiworld.state))

    def test_a_cave_master_gives_its_magicite_to_the_pool(self) -> None:
        pool = [item.code for item in self.multiworld.itempool if item.player == self.player]
        for name in ("Magicite Shard", "Magicite", "Magicite Cryst"):
            ap_id = next(i for i, info in ITEMS.items() if info["name"] == name)
            from_chests = sum(1 for c in CHESTS if c["vanilla"] == ap_id)
            from_caves = sum(1 for b in BOSSES_ON if b["vanilla"] == ap_id)
            self.assertGreater(from_caves, 0, name)
            extra = additions(self.world).count(ap_id)
            from_arena = sum(1 for b in ARENA_BATTLES if b["vanilla"] == ap_id)   # round 137
            self.assertEqual(pool.count(ap_id), from_chests + from_caves + extra + from_arena, name)

    def test_the_goal_needs_the_fragments(self) -> None:
        goal = self.multiworld.get_location(GOAL_EVENT, self.player)
        fragments = [self.multiworld.get_location(f["name"], self.player).item for f in FRAGMENTS_ON]
        # No sweep: a sweep would take the fragments from the bosses it can reach.
        state = self.multiworld.state
        for item in self.multiworld.get_items():
            if item.name not in (VICTORY, FRAGMENT_NAME):
                state.collect(item, prevent_sweep=True)
        self.assertFalse(goal.can_reach(state))
        for fragment in fragments[:2]:
            state.collect(fragment, prevent_sweep=True)
        self.assertFalse(goal.can_reach(state))
        state.collect(fragments[2], prevent_sweep=True)
        self.assertTrue(goal.can_reach(state))

    def test_cave_masters_and_optional_bosses_are_priority_but_not_sephiroth(self) -> None:
        for boss in BOSSES_ON:
            plain = boss["kind"] in ("story", "arena", "esper") or boss["key"] == SEPHIROTH
            wanted = LocationProgressType.DEFAULT if plain else LocationProgressType.PRIORITY
            self.assertEqual(self.multiworld.get_location(boss["name"], self.player).progress_type, wanted, boss["name"])
        for fragment in FRAGMENTS_ON:
            self.assertEqual(self.multiworld.get_location(fragment["name"], self.player).progress_type,
                             LocationProgressType.DEFAULT, fragment["name"])

    def test_the_antlion_is_in_lanzelt(self) -> None:
        antlion = self.boss_location(ANTLION)
        self.assertEqual(antlion.parent_region.name, "Lanzelt")
        self.assertFalse(antlion.locked, "a shuffled item, not a Crystal Fragment")

    def test_a_late_boss_needs_a_party_and_continents(self) -> None:
        """Round 72: Tartarosaurus (level 50, tier D) needs five party members and six continents.
        Round 167: and five Visions, one per member."""
        boss = self.boss_location(TARTAROSAURUS)
        self.collect_by_name(["Pharm Unlock", "Lanzelt Unlock", "Kolobos Unlock", "Dirnado Unlock", "Olderion Unlock"])
        self.collect_by_name(["Fina", "Lid", "Nichol"])
        self.assertTrue(self.multiworld.state.can_reach_region("Pharm", self.player))
        self.collect_visions(4)
        self.assertFalse(boss.can_reach(self.multiworld.state), "four Visions are not enough")
        self.collect_visions(5)
        self.assertTrue(boss.can_reach(self.multiworld.state), "six continents, five members, five Visions")
        self.remove_by_name(["Nichol"])
        self.assertFalse(boss.can_reach(self.multiworld.state), "four members are not enough")

    def test_an_early_boss_needs_nothing_more(self) -> None:
        self.assertTrue(self.boss_location(BELMODAR).can_reach(self.multiworld.state))

    def test_a_boss_is_on_its_continent(self) -> None:
        boss = self.boss_location(THE_HUNGER)
        self.assertFalse(boss.can_reach(self.multiworld.state))
        self.collect_by_name(["Kolobos Unlock"])
        self.assertTrue(boss.can_reach(self.multiworld.state))

    def test_slot_data(self) -> None:
        slot_data = self.world.fill_slot_data()
        self.assertEqual((slot_data["include_bosses"], slot_data["final_boss_fragments"]), (1, 3))


class TestBossCapabilities(FFResonanceTestBase):
    """Round 73: what counts toward a boss's needs (data/game/capabilities.tsv). The party starts as
    Rain and Lasswell, on Grandshelt, with the Airship."""
    options = {"include_bosses": True, "shuffle_visions": True}

    def has(self, capability: str, level: int) -> bool:
        return has_capability(self.world, self.multiworld.state, capability, level)

    def test_a_skill_counts_from_its_level(self) -> None:
        """Fina learns her first group heal, Radiant Restoration, at level 25."""
        self.collect_by_name(["Fina"])
        self.assertTrue(self.has("heal", EARLY_LEVEL), "Cure at level 3")
        self.assertFalse(self.has("aoe_heal", FINA_GROUP_HEAL_LEVEL - 1))
        self.assertTrue(self.has("aoe_heal", FINA_GROUP_HEAL_LEVEL))

    def test_an_element_is_either_kind_of_attack(self) -> None:
        self.assertTrue(self.has("fire", EARLY_LEVEL), "Rain's Fire")
        self.assertFalse(self.has("earth", MAX_LEVEL))
        self.collect_by_name(["Lid"])
        self.assertTrue(self.has("earth", EARLY_LEVEL), "Mechabo Kick")

    def test_a_vision_awakens_with_magicite(self) -> None:
        """Leah's Esuna is at awakening 1. Round 74: awakening 1 needs two Magicite Shards (one
        for each of two Visions), not a second continent."""
        self.collect_by_name(["Leah", "Lanzelt Unlock", "Kolobos Unlock", "Dirnado Unlock"])
        self.assertTrue(self.has("heal", EARLY_LEVEL), "Cure at awakening 0")
        self.assertFalse(self.has("cleanse", MAX_LEVEL), "continents no longer stand in for Magicite")
        self.collect(self.world.create_item("Magicite Shard"))
        self.assertFalse(self.has("cleanse", MAX_LEVEL), "one Shard")
        self.collect(self.world.create_item("Magicite Shard"))
        self.assertTrue(self.has("cleanse", MAX_LEVEL))

    def test_awakening_goes_up_one_tier_at_a_time(self) -> None:
        """A Magicite Cryst is awakening 3, which needs awakenings 1 and 2 first."""
        for name in ("Magicite Cryst", "Magicite Cryst", "Magicite", "Magicite"):
            self.collect(self.world.create_item(name))
        self.assertEqual(awakening(self.world, self.multiworld.state), 0)
        for _ in range(2):
            self.collect(self.world.create_item("Magicite Shard"))
        self.assertEqual(awakening(self.world, self.multiworld.state), 3)

    def test_shop_gear_counts_where_its_shop_is_open(self) -> None:
        """Insulated Gloves are sold in Sian, in Pharm. Gear in the item pool never counts."""
        self.assertFalse(self.has("resist_lightning", MAX_LEVEL))
        self.collect_by_name(["Pharm Unlock"])
        self.assertTrue(self.has("resist_lightning", MAX_LEVEL))

    def test_liquid_thunder_needs_earth_and_a_healer(self) -> None:
        boss = self.multiworld.get_location("Mt. Thunderclap: Liquid Thunder", self.player)
        self.collect_by_name(["Dirnado Unlock", "Lanzelt Unlock", "Lid"])
        self.collect_visions(3)
        self.assertFalse(boss.can_reach(self.multiworld.state), "no healer")
        self.collect_by_name(["Fina"])
        self.assertTrue(boss.can_reach(self.multiworld.state))

    def test_a_tier_b_boss_needs_three_visions(self) -> None:
        """Round 167 (the user): a Vision per party member the boss asks for. Liquid Thunder is tier B:
        three members, so three Visions, with no starters as visions are shuffled."""
        boss = self.multiworld.get_location("Mt. Thunderclap: Liquid Thunder", self.player)
        self.collect_by_name(["Dirnado Unlock", "Lanzelt Unlock", "Lid", "Fina"])
        self.collect_visions(2)
        self.assertFalse(boss.can_reach(self.multiworld.state), "two Visions")
        self.collect_visions(3)
        self.assertTrue(boss.can_reach(self.multiworld.state))

    def test_adrastea_needs_a_healer_or_its_weakness(self) -> None:
        """Round 121: Adrastea (Mobliz Shipyard) is weak to lightning and water. Rain and Lasswell
        have neither, nor a heal."""
        boss = self.multiworld.get_location("Mobliz Shipyard: Adrastea", self.player)
        self.collect_by_name(["Dirnado Unlock", "Lanzelt Unlock"])
        self.assertFalse(boss.can_reach(self.multiworld.state))
        self.collect_by_name(["Fina"])
        self.assertTrue(boss.can_reach(self.multiworld.state))

    def test_dabih_needs_one_of_his_weaknesses(self) -> None:
        """Round 218: ice or light, from the dump."""
        for elements, beatable in (({"ice"}, True), ({"light"}, True), ({"fire", "lightning"}, False)):
            self.assertEqual(BOSS_NEEDS[DABIH](elements.__contains__), beatable, elements)

    def test_every_late_boss_has_needs_of_its_own(self) -> None:
        """Round 121: tiers C and D have per-boss rules from the dump, and each rule asks only for
        capabilities that data/game/capabilities.tsv has."""
        late = {group for group, tier in BOSS_TIER.items() if tier in ("C", "D")}
        self.assertEqual(late - set(BOSS_NEEDS), set())
        asked = set(re.findall(r'has\("(\w+)"\)', inspect.getsource(boss_logic)))
        self.assertEqual({c for c in asked if c not in CAPABILITIES and c not in ELEMENTS} - {MECHAMOG_SCAN}, set())

    def test_mechamog_scan_needs_lid_and_the_third_mechabo_quest(self) -> None:
        """Round 152: the scan comes from Mechabo Unleashed's reward row, which needs these six
        continents and the Airship (the party starts with it here)."""
        quest_places = ["Dirnado Unlock", "Gronoa Unlock", "Lanzelt Unlock", "Mysidia Unlock", "Olderion Unlock"]
        self.collect_by_name(quest_places)
        self.assertFalse(self.has(MECHAMOG_SCAN, MAX_LEVEL), "no Lid")
        self.collect_by_name(["Lid"])
        self.assertFalse(self.has(MECHAMOG_SCAN, MAX_LEVEL), "Zoldaad not open")
        self.collect_by_name(["Zoldaad Unlock"])
        self.assertTrue(self.has(MECHAMOG_SCAN, MAX_LEVEL))


class TestSephirothRule(unittest.TestCase):
    """Round 152 (the user, from six strategy guides): light for phase 3, a group heal and a
    revive, and Lid's Mechamog Scan or three of phase 2's four infusion weaknesses with magic."""
    rule = staticmethod(BOSS_NEEDS[9138])
    SUSTAIN = {"light", "light_magic", "aoe_heal", "revive"}

    def passes(self, held: set[str]) -> bool:
        return self.rule(lambda capability: capability in held or any(
            capability == element and f"{element}_{kind}" in held for element in ELEMENTS for kind in ("physical", "magic")))

    def test_light_alone_is_not_enough(self) -> None:
        self.assertFalse(self.passes({"light", "light_magic"}))

    def test_the_scan_stands_in_for_the_weaknesses(self) -> None:
        self.assertTrue(self.passes(self.SUSTAIN | {MECHAMOG_SCAN}))
        self.assertFalse(self.passes({"light", "light_magic", "aoe_heal", MECHAMOG_SCAN}), "no revive")

    def test_three_infusion_weaknesses_with_magic(self) -> None:
        self.assertFalse(self.passes(self.SUSTAIN | {"water_magic", "fire_physical"}), "two of four")
        self.assertTrue(self.passes(self.SUSTAIN | {"water_magic", "fire_physical", "earth_physical"}))
        self.assertFalse(self.passes({"light", "light_physical", "aoe_heal", "revive", "water_physical", "fire_physical",
                                      "earth_physical"}), "no magic for phase 1")


class TestSideQuestsByDefault(FFResonanceTestBase, real_defaults=True):
    """Round 121 (the roadmap, v0.33.0): a player's yaml with no say has the side quests in."""

    def test_quest_locations_are_in(self) -> None:
        self.assertEqual(self.world.fill_slot_data()["include_side_quests"], 1)
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertTrue({"Quest: Mog Tag", "Quest: More Mog Tag"} <= names)

    def test_behemoth_needs_six_continents(self) -> None:
        """Round 162 (a tester): Behemoth was tier B, in logic with two continents, and he could not
        be beaten at level 47. Round 167 (the user): testers still found him hard as tier C. As tier
        D he needs six continents."""
        others = [ITEMS[ap_id]["name"] for name, ap_id in CONTINENT_UNLOCKS.items() if name != self.world.starting_continent]
        self.collect_all_but(others)
        behemoth = self.multiworld.get_location("Crystal Tower: Behemoth", self.player)
        for held, name in enumerate(others[:5], start=2):
            self.collect_by_name([name])
            self.assertEqual(behemoth.can_reach(self.multiworld.state), held >= 6, held)

    def test_behemoth_needs_five_visions(self) -> None:
        """Round 167 (the user): a tester met Behemoth in logic with no Visions. Tier D asks for five
        party members, so five Visions."""
        visions = [i for i in self.multiworld.itempool if i.player == self.player and i.name in item_name_groups["Visions"]]
        self.collect_all_but([i.name for i in visions])
        behemoth = self.multiworld.get_location("Crystal Tower: Behemoth", self.player)
        self.collect(visions[:4])
        self.assertFalse(behemoth.can_reach(self.multiworld.state), "four Visions")
        self.collect(visions[4:5])
        self.assertTrue(behemoth.can_reach(self.multiworld.state))


class TestShopsWithoutRestock(FFResonanceTestBase):
    """Round 163: with restock_shop off, a shop never sells its gear again, so the gear counts once
    received from the pool, and is progression for that."""
    options = {"include_bosses": True, "shuffle_visions": True, "shopsanity": True, "restock_shop": False}

    def has(self, capability: str, level: int) -> bool:
        return has_capability(self.world, self.multiworld.state, capability, level)

    def test_shop_gear_counts_once_received(self) -> None:
        """Insulated Gloves are sold in Sian, in Pharm."""
        self.collect_by_name(["Pharm Unlock"])
        self.assertFalse(self.has("resist_lightning", MAX_LEVEL), "the shop is open, but it never sells them")
        self.collect_by_name(["Insulated Gloves"])
        self.assertTrue(self.has("resist_lightning", MAX_LEVEL))

    def test_the_gear_is_progression_in_the_pool(self) -> None:
        gloves = [item for item in self.multiworld.itempool if item.player == self.player and item.name == "Insulated Gloves"]
        self.assertTrue(gloves and all(item.advancement for item in gloves))
        self.assertFalse(self.world.create_item("Stout Armor").advancement, "gear no boss counts stays useful")
        self.assertEqual(self.world.fill_slot_data()["restock_shop"], 0)


class TestShopPrices(FFResonanceTestBase):
    """Round 163: each slot's price is picked in the yaml's range, rounded to 10 gil; a min above
    the max swaps them."""
    options = {"shopsanity": True, "shop_price_min": 3000, "shop_price_max": 500}

    def test_every_slot_has_a_price_in_the_range(self) -> None:
        prices = self.world.fill_slot_data()["shop_prices"]
        self.assertEqual(set(prices), {slot["key"] for slot in SHOPS})
        self.assertTrue(all(500 <= price <= 3000 and price % 10 == 0 for price in prices.values()))
        self.assertGreater(len(set(prices.values())), 1)

    def test_restock_is_the_default(self) -> None:
        self.assertEqual(self.world.fill_slot_data()["restock_shop"], 1)
        self.assertFalse(self.world.create_item("Insulated Gloves").advancement)

    def test_starting_gil_is_sent(self) -> None:
        """Round 165 (the user): the new game's gil, 5000 by default."""
        self.assertEqual(self.world.fill_slot_data()["starting_gil"], 5000)


class TestShopPriceDefaults(FFResonanceTestBase):
    """Rounds 164, 165, 168 and 215 (the user): 500 to 3,000 gil unless the yaml says otherwise."""
    options = {"shopsanity": True}

    def test_prices_in_the_default_range(self) -> None:
        prices = self.world.fill_slot_data()["shop_prices"].values()
        self.assertTrue(all(500 <= price <= 3000 for price in prices))


class TestBossesNotPriority(FFResonanceTestBase):
    options = {"include_bosses": True, "priority_bosses": False, "priority_espers": False}

    def test_no_boss_is_priority(self) -> None:
        priority = [loc.name for loc in self.multiworld.get_locations(self.player)
                    if loc.progress_type == LocationProgressType.PRIORITY]
        self.assertFalse(priority)


class TestLabKeyCards(FFResonanceTestBase):
    """Round 97 (the user): the Research Center Ruins' key card spots are locations."""
    options = {"include_shinies": True, "shuffle_key_items": True}

    def test_each_card_is_in_the_pool_once(self) -> None:
        pool = [item.name for item in self.multiworld.itempool if item.player == self.player]
        for n in (1, 2, 3):
            self.assertEqual(pool.count(f"Level {n} Lab Key Card"), 1, n)

    def test_the_second_card_is_behind_the_first_door(self) -> None:
        spot = self.multiworld.get_location("Research Center Ruins - Level 2 Lab Key Card Shiny", self.player)
        self.collect_by_name(["Gronoa Unlock"])
        self.assertFalse(spot.can_reach(self.multiworld.state))
        self.collect_by_name(["Level 1 Lab Key Card"])
        self.assertTrue(spot.can_reach(self.multiworld.state))


class TestLabKeyCardsNotShuffled(FFResonanceTestBase):
    options = {"include_shinies": True, "shuffle_key_items": False}

    def test_each_spot_keeps_its_card(self) -> None:
        for n in (1, 2, 3):
            spot = self.multiworld.get_location(f"Research Center Ruins - Level {n} Lab Key Card Shiny", self.player)
            self.assertEqual(spot.item.name, f"Level {n} Lab Key Card")


class TestGifts(FFResonanceTestBase):
    """Round 97 (the user): the one-time NPC gifts are locations, always on."""
    options = {"include_radar_treasures": False}
    LUNAR_SWORD_GIFT = "Colosseum - Upper East Terrace Gift"
    PHARM_CAT_GIFT = "Town of Sian - Central Terrace Cat Gift"

    def test_the_gifts_are_locations(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player) if loc.address is not None}
        self.assertTrue({g["name"] for g in GIFTS_ON} <= names)
        self.assertEqual(len(GIFTS), 7, "1403 (Zoldaad Dungeon), 1407 (Ether NPC), and 1409 (castle Mist Potion NPC) left out")
        self.assertFalse({g["flag"] for g in GIFTS} & {1403, 1407, 1409})
        self.assertNotIn("Gaberada - West Edge Upper Alcove Gift", names, "the radar's goes with it")

    def test_a_second_item_goes_into_the_pool(self) -> None:
        pool = [item.name for item in self.multiworld.itempool if item.player == self.player]
        self.assertIn("Lunar Sword", pool)
        self.assertIn("Brigandine", pool)

    def test_the_pharm_cat_needs_mysidia(self) -> None:
        cat = self.multiworld.get_location(self.PHARM_CAT_GIFT, self.player)
        self.collect_by_name(["Pharm Unlock"])
        self.assertFalse(cat.can_reach(self.multiworld.state))
        self.collect_by_name(["Mysidia Unlock"])
        self.assertTrue(cat.can_reach(self.multiworld.state))


class TestGiftsWithRadar(FFResonanceTestBase):
    options = {"include_radar_treasures": True}

    def test_the_magi_tenna_npc_is_a_location(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player) if loc.address is not None}
        self.assertIn("Gaberada - West Edge Upper Alcove Gift", names)
        pool = [item.name for item in self.multiworld.itempool if item.player == self.player]
        self.assertNotIn("Magi-tenna", pool, "the Progressive Radars take the parts' place")


class TestPriorityStoryBosses(FFResonanceTestBase):
    options = {"include_bosses": True, "priority_bosses": False, "priority_story_bosses": True,
               "priority_espers": False}

    def test_only_story_bosses_are_priority(self) -> None:
        priority = {loc.name for loc in self.multiworld.get_locations(self.player)
                    if loc.progress_type == LocationProgressType.PRIORITY}
        self.assertEqual(priority, {b["name"] for b in BOSSES if b["kind"] == "story"})


class TestPriorityEspers(FFResonanceTestBase):
    options = {"include_bosses": True, "priority_bosses": False, "priority_story_bosses": False,
               "priority_espers": True}

    def test_only_espers_are_priority(self) -> None:
        priority = {loc.name for loc in self.multiworld.get_locations(self.player)
                    if loc.progress_type == LocationProgressType.PRIORITY}
        self.assertEqual(priority, {b["name"] for b in BOSSES if b["kind"] == "esper"})


class TestDefaultAllPriorities(FFResonanceTestBase, real_defaults=True):
    options = {"priority_bosses": True, "priority_story_bosses": True, "priority_espers": True}

    def test_all_three_priority_sets_mark_expected_bosses(self) -> None:
        priority = {loc.name for loc in self.multiworld.get_locations(self.player)
                    if loc.progress_type == LocationProgressType.PRIORITY}
        expected = {b["name"] for b in BOSSES if b["kind"] in ("cave", "optional", "story", "esper")
                    and b["key"] != SEPHIROTH}
        self.assertEqual(priority, expected)


class TestPriorityBossInExcludedRegion(FFResonanceTestBase, real_defaults=True):
    options = {"excluded_regions": ["Bosses"]}

    def test_excluded_wins(self) -> None:
        boss = self.multiworld.get_location(next(b["name"] for b in BOSSES if b["kind"] == "cave"), self.player)
        self.assertEqual(boss.progress_type, LocationProgressType.EXCLUDED)


class TestFragmentsWithoutBosses(FFResonanceTestBase):
    options = {"include_bosses": False, "final_boss_fragments": 4}

    def test_no_boss_no_fragment(self) -> None:
        self.assertEqual(self.world.fill_slot_data()["final_boss_fragments"], 0)
        self.assertFalse([i for i in self.multiworld.get_items() if i.player == self.player and i.name == FRAGMENT_NAME])
        self.collect_all_but([VICTORY])
        self.assertTrue(self.multiworld.get_location(GOAL_EVENT, self.player).can_reach(self.multiworld.state))


class TestExcludedRegions(FFResonanceTestBase, real_defaults=True):
    options = {"excluded_regions": ["Crystal Tower"]}

    def test_excluded_region_locations_are_excluded(self) -> None:
        tower = [c["name"] for c in CHESTS if c["region"] == "Crystal Tower"]
        self.assertTrue(tower)
        for name in tower:
            location = self.multiworld.get_location(name, self.player)
            self.assertEqual(location.progress_type, LocationProgressType.EXCLUDED)


class TestGoalOldName(FFResonanceTestBase):
    options = {"goal": "story_checkpoint"}

    def test_the_old_name_is_the_final_boss(self) -> None:
        self.assertEqual(self.world.fill_slot_data()["goal"], "final_boss")
        self.assertNotIn("goal_story_checkpoint", self.world.fill_slot_data())


class TestTabletShardGoal(FFResonanceTestBase):
    options = {"goal": "tablet_shards", "tablet_shards_required": 10}

    def test_the_goal_brings_in_the_shards(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player) if loc.address is not None}
        self.assertEqual(names, {loc["name"] for loc in BASE + TABLET_SHINIES})
        self.assertEqual(self.world.fill_slot_data()["include_tablet_shards"], 1)

    def test_the_palace_makes_every_shard_progression(self) -> None:
        shards = [i for i in self.multiworld.itempool if i.player == self.player and i.name == "Tablet Shard"]
        self.assertEqual(len(shards), 99)
        self.assertEqual(sum(i.advancement for i in shards), PALACE_SHARDS)

    def test_the_goal_needs_the_shards(self) -> None:
        shards = [i for i in self.multiworld.itempool if i.player == self.player and i.name == "Tablet Shard" and i.advancement]
        self.collect(shards[:9])
        self.assertBeatable(False)
        self.collect(shards[9:])
        self.assertBeatable(True)

    def test_slot_data(self) -> None:
        slot_data = self.world.fill_slot_data()
        self.assertEqual(slot_data["goal"], "tablet_shards")
        self.assertEqual(slot_data["tablet_shards_required"], 10)


class TestPalaceWithoutShards(FFResonanceTestBase):
    def test_the_palace_chests_hold_filler_only(self) -> None:
        self.assertEqual(chest_location(self, LAST_PALACE_CHEST).progress_type, LocationProgressType.EXCLUDED)
        self.assertEqual(chest_location(self, "chest:2031:0").progress_type, LocationProgressType.EXCLUDED)


class TestFinalBossLock(FFResonanceTestBase):
    """Round 167: Behemoth, on the way to the top, is tier D (five members, five Visions), so the
    lock's counts are above his."""
    options = {"final_boss_characters": 6, "final_boss_visions": 7}

    def test_the_goal_needs_the_characters_and_visions(self) -> None:
        members = [i for i in self.multiworld.itempool if i.player == self.player and i.name in item_name_groups["Party Members"]]
        visions = [i for i in self.multiworld.itempool if i.player == self.player and i.name in item_name_groups["Visions"]]
        self.collect_all_but([VICTORY] + [i.name for i in members + visions])
        self.assertBeatable(False)
        self.collect(members[:4])            # the starting two and four more: six
        self.collect(visions[:6])
        self.assertBeatable(False)
        self.collect(visions[6:7])
        self.assertBeatable(True)

    def test_the_goal_needs_the_characters(self) -> None:
        members = [i for i in self.multiworld.itempool if i.player == self.player and i.name in item_name_groups["Party Members"]]
        visions = [i for i in self.multiworld.itempool if i.player == self.player and i.name in item_name_groups["Visions"]]
        self.collect_all_but([VICTORY] + [i.name for i in members + visions])
        self.collect(members[:3])
        self.collect(visions[:7])
        self.assertBeatable(False)
        self.collect(members[3:4])
        self.assertBeatable(True)

    def test_slot_data(self) -> None:
        slot_data = self.world.fill_slot_data()
        self.assertEqual((slot_data["final_boss_characters"], slot_data["final_boss_visions"]), (6, 7))


class TestFinalBossLockWithoutShuffles(FFResonanceTestBase):
    options = {"final_boss_characters": 8, "final_boss_visions": 26, "shuffle_party_members": False, "shuffle_visions": False}

    def test_the_counts_are_lowered_to_what_the_pool_holds(self) -> None:
        slot_data = self.world.fill_slot_data()
        self.assertEqual((slot_data["final_boss_characters"], slot_data["final_boss_visions"]), (2, 18))


class TestFinalBossLockNotForShards(FFResonanceTestBase):
    options = {"goal": "tablet_shards", "tablet_shards_required": 10}

    def test_the_shard_goal_has_no_lock(self) -> None:
        slot_data = self.world.fill_slot_data()
        self.assertEqual((slot_data["final_boss_characters"], slot_data["final_boss_visions"]), (0, 0))


class TestKeyCardDoors(FFResonanceTestBase):
    def test_the_lab_rooms_need_their_cards(self) -> None:
        level_1 = chest_location(self, "chest:3220:0")
        level_2 = chest_location(self, "chest:3220:2")
        self.collect_all_but(["Level 1 Lab Key Card", "Level 2 Lab Key Card"])
        self.assertFalse(level_1.can_reach(self.multiworld.state))
        self.collect_by_name(["Level 1 Lab Key Card"])
        self.assertTrue(level_1.can_reach(self.multiworld.state))
        self.assertFalse(level_2.can_reach(self.multiworld.state))
        self.collect_by_name(["Level 2 Lab Key Card"])
        self.assertTrue(level_2.can_reach(self.multiworld.state))


class TestLocationOptionsOnByDefault(FFResonanceTestBase, real_defaults=True):
    def test_shinies_crystals_and_shards_are_locations(self) -> None:
        slot_data = self.world.fill_slot_data()
        self.assertEqual((slot_data["include_shinies"], slot_data["include_crystals"], slot_data["include_tablet_shards"]),
                         (1, 1, 1))


class TestKeyDoorsWithoutKeyItems(FFResonanceTestBase):
    """Round 108: with the key items not shuffled, each door's key comes in the same place (the
    game's own copy, or the mod's Dungeon Key), so the rooms past it are in logic with the place."""
    options = {"shuffle_key_items": False}
    PAST_KEY_DOORS = {"Gronoa Unlock": ("chest:3220:2", "chest:3220:5"),
                      "Zoldaad Unlock": ("chest:3150:0", "chest:3160:2", "chest:3160:0"),
                      "Pharm Unlock": ("chest:2190:0",)}

    def test_the_rooms_past_key_doors_need_only_their_place(self) -> None:
        for unlock, keys in self.PAST_KEY_DOORS.items():
            chests = [chest_location(self, key) for key in keys]
            for chest in chests:
                self.assertEqual(chest.progress_type, LocationProgressType.DEFAULT, chest.name)
                self.assertFalse(chest.can_reach(self.multiworld.state), chest.name)
            self.collect_by_name([unlock])
            for chest in chests:
                self.assertTrue(chest.can_reach(self.multiworld.state), chest.name)

    def test_no_key_item_is_in_the_pool(self) -> None:
        pool = {item.code for item in self.multiworld.itempool if item.player == self.player}
        self.assertFalse(pool & set(PROGRESSION["key"]))


class TestNoArtifacts(FFResonanceTestBase):
    def test_no_artifact_is_in_the_pool_or_given_at_the_start(self) -> None:
        held = self.multiworld.itempool + self.multiworld.precollected_items[self.player]
        artifacts = [i.name for i in held if i.player == self.player and ARTIFACT_IDS[0] <= ITEMS[i.code]["game_id"] <= ARTIFACT_IDS[1]]
        self.assertEqual(artifacts, [])


class TestDefaultOptions(FFResonanceTestBase, real_defaults=True):
    def test_the_default_goal(self) -> None:
        self.assertEqual(Goal.default, Goal.option_final_boss)
        self.assertEqual(TabletShardsRequired.default, 50)

    def test_the_final_boss_needs_30_fragments_by_default(self) -> None:
        """Round 233 (the user; 25 since round 216): 30 Crystal Fragments, which a default seed's
        bosses all give, so the number is not lowered."""
        self.assertEqual(FinalBossFragments.default, 30)
        self.assertGreaterEqual(len(chosen_bosses(self.world)), 30)
        self.assertEqual(self.world.fill_slot_data()["final_boss_fragments"], 30)

    def test_a_few_traps_by_default(self) -> None:
        """Round 233 (the user; 0 since round 230): trap_chance is 5, so a default seed has some."""
        self.assertEqual(TrapChance.default, 5)
        self.assertTrue(any(item.trap for item in self.multiworld.itempool))

    def test_enemy_scaling_is_not_a_yaml_option(self) -> None:
        self.assertFalse([k for k in self.world.fill_slot_data() if k.startswith("enemy_")])


class TestCustomParty(FFResonanceTestBase):
    """A two-member start with neither of the usual two: they go in the pool, the starters do not."""
    options = {"starting_roster": 2, "starting_character_1": "Jake", "starting_character_2": "Archwitch Fina",
               "starting_continent": "kolobos"}

    def test_party_and_pool(self) -> None:
        self.assertEqual(self.world.fill_slot_data()["starting_party"], [1007, 1006])
        names = [i.name for i in self.multiworld.itempool if i.player == self.player]
        for name in ("Rain", "Lasswell", "Fina", "Lid", "Nichol", "Sakura"):
            self.assertEqual(names.count(name), 1, name)
        self.assertNotIn("Jake", names)
        self.assertNotIn("Archwitch Fina", names)
        self.assertNotIn("Kolobos Unlock", names)
        self.assertIn("Grandshelt Unlock", names)


class TestRosterSize(FFResonanceTestBase):
    options = {"starting_roster": 1, "starting_character_1": "Sakura"}

    def test_only_the_first_slots_count(self) -> None:
        self.assertEqual(self.world.fill_slot_data()["starting_party"], [1008])
        self.assertIn("Rain", [i.name for i in self.multiworld.itempool if i.player == self.player])


class TestRepeatedCharacter(FFResonanceTestBase):
    options = {"starting_roster": 3, "starting_character_1": "Rain", "starting_character_2": "Rain",
               "starting_character_3": "Rain"}

    def test_a_repeat_becomes_someone_else(self) -> None:
        party = self.world.fill_slot_data()["starting_party"]
        self.assertEqual(len(party), 3)
        self.assertEqual(len(set(party)), 3, party)
        self.assertEqual(party[0], 1001)
        self.assertEqual([self.world.options.starting_character_1.value,
                          self.world.options.starting_character_2.value,
                          self.world.options.starting_character_3.value], party)


class TestSmallestStart(FFResonanceTestBase):
    """The continent with the fewest chests still generates and can be finished."""
    options = {"starting_continent": "kolobos", "shuffle_party_members": True, "shuffle_visions": True,
               "shuffle_key_items": True}


class TestData(FFResonanceTestBase):
    run_default_tests = False

    def test_no_location_holds_a_key_item(self) -> None:
        # Chests and shinies with key items keep them (the mod blanks only ids below the limit).
        # Key items reach the pool as extra items instead (world 0.3.0). Round 97: but for the lab
        # key cards, whose spots are locations.
        for loc in CHESTS + SHINIES:
            info = ITEMS[loc["vanilla"]]
            # Round 133: the forge's Adamantite moves too.
            moves = loc.get("key_item") or loc["vanilla"] == ADAMANTITE_ITEM
            if info["kind"] == "item" and info["category"] != "magicite" and not moves:
                self.assertLess(info["game_id"], SHUFFLE_ID_LIMIT, loc)
        cards = sorted(ITEMS[s["vanilla"]]["name"] for s in SHINIES if s.get("key_item"))
        self.assertEqual(cards, [f"Level {n} Lab Key Card" for n in (1, 2, 3)])

    def test_chests_with_magicite_are_locations(self) -> None:
        keys = {c["key"]: ITEMS[c["vanilla"]] for c in CHESTS}
        self.assertEqual(keys["chest:3030:1"]["name"], "Magicite Shard")
        self.assertEqual(keys["chest:3010:0"]["category"], "magicite")
        self.assertEqual(keys["chest:2031:20"]["name"], "Adamantite", "round 133: an Adamantite chest is a location")

    def test_siren_is_not_an_item(self) -> None:
        # Round 46: she is an ability both Finas start with.
        self.assertNotIn("Siren (Esper)", {i["name"] for i in ITEMS.values()})

    def test_tablet_shards_have_an_area(self) -> None:
        self.assertTrue(all(ITEMS[s["vanilla"]]["name"] == "Tablet Shard" for s in TABLET_SHINIES))
        allowed = set(CONTINENT_UNLOCKS) | {"Crystal Tower", "Open"}
        self.assertTrue({s["area"] for s in TABLET_SHINIES} <= allowed, {s["area"] for s in TABLET_SHINIES})

    def test_the_emperor_needs_the_throne_room_key(self) -> None:
        """Round 134: his fight is at the throne room's door, and his fragment is where he is."""
        key = [ap_id for ap_id, info in ITEMS.items() if info["name"] == "Throne Room Key"]
        for loc in BOSSES + FRAGMENTS:
            if loc["key"] in ("boss:9027", "fragment:9027"):
                self.assertEqual(loc.get("needs"), key, loc["name"])

    def test_bosses(self) -> None:
        # Round 137: a Chamber of Arms fight holds its awakened weapon, as a cave master its Magicite
        self.assertEqual(sum(1 for b in BOSSES if b["vanilla"] is not None), CAVE_MASTERS + ARMS_FIGHTS)
        kinds = [b["kind"] for b in BOSSES]
        self.assertEqual((kinds.count("cave"), kinds.count("story"), kinds.count("optional"), kinds.count("arena"),
                          kinds.count("arms"), kinds.count("esper")),
                         (CAVE_MASTERS, STORY_BOSSES, OPTIONAL_BOSSES, ARENA_RANKS, ARMS_FIGHTS, ESPERS))
        self.assertEqual(len(FRAGMENTS), FRAGMENT_BOSSES)
        areas = {b["key"]: b["area"] for b in BOSSES}
        self.assertEqual((areas[f"boss:{MARAUDER}"], areas[f"boss:{LIQUID_THUNDER}"]), ("Lanzelt", "Dirnado"))
        self.assertFalse([b["name"] for b in BOSSES if b["kind"] == "story" and b["vanilla"] is not None])
        # Round 219: Umbra, on Pharm's plateau, past Ignis (Mt. Reizan) and Tellus (Forest Path).
        umbra = next(b for b in BOSSES if b["name"] == "Wandering Lands: Umbra")
        self.assertEqual((umbra["key"], umbra["area"], umbra["after_boss"], umbra["tier"]), ("boss:9049", "Pharm", [9048, 9046], "D"))
        # a fragment sits where its boss does, with the same fights before it
        bosses = {int(b["key"].split(":")[1]): b for b in BOSSES}
        for f in FRAGMENTS:
            boss = bosses[f["boss"]]
            self.assertEqual((f["area"], f.get("after_boss"), f.get("past_boss")),
                             (boss["area"], boss.get("after_boss"), boss.get("past_boss")), f["name"])

    def test_crystals(self) -> None:
        self.assertEqual(len(CRYSTALS), 16)
        areas = {c["key"]: c["area"] for c in CRYSTALS}
        self.assertEqual(areas["crystal:10200"], "Olderion")   # round 63: its door is in Wld_05Old
        self.assertEqual(areas["crystal:10214"], "Mysidia")
        self.assertTrue(set(areas.values()) <= set(CONTINENT_UNLOCKS), set(areas.values()))

    def test_rows_with_no_box_are_not_locations(self) -> None:
        # Map 10050 (Dng_02Lan_41) has no level and no map table row: the game does not ship it.
        self.assertIn("chest:10050:0", NO_BOX)
        self.assertIn("chest:3000:0", NO_BOX)      # never seen in game, while 3000:1-6 were
        keys = {loc["key"] for loc in CHESTS + SHINIES}
        self.assertFalse(keys & set(NO_BOX))
        self.assertNotIn("Item 5", {info["name"] for info in ITEMS.values()})

    def test_shinies_come_from_the_game_files(self) -> None:
        self.assertEqual(len(SHINIES), 97)     # round 74: two with a Magicite Shard; round 97: three key cards
        self.assertIn("shiny:1000:189", {s["key"] for s in SHINIES})
        self.assertTrue(all(s["region"] == "World Map" for s in SHINIES if not s.get("key_item")))
        cards = [s for s in SHINIES if s.get("key_item")]
        self.assertEqual({(s["region"], s["area"]) for s in cards}, {("Research Center Ruins", "Gronoa")})
        unseen = sorted(int(s["key"].split(":")[2]) for s in SHINIES if not s["seen"] and not s.get("key_item"))
        self.assertEqual(unseen, [70, 71, 84, 85, 86, 87, 88, 89, 91])

    def test_mod_keys_map_to_ids(self) -> None:
        self.assertEqual(LOCATION_KEY_TO_ID["chest:2012:5"], 1_000_000_000 + 2012 * 1000 + 5)
        self.assertEqual(LOCATION_KEY_TO_ID[f"boss:{MARAUDER}"], 4_000_000_000 + MARAUDER)
        self.assertEqual(LOCATION_KEY_TO_ID[f"fragment:{MARAUDER}"], 7_000_000_000 + MARAUDER)
        self.assertEqual(len(LOCATION_KEY_TO_ID), len(CHESTS) + len(SHINIES) + len(CRYSTALS) + len(TABLET_SHINIES)
                         + len(BOSSES) + len(FRAGMENTS) + len(GIFTS) + len(RADAR) + len(RADAR_PART_CHESTS)
                         + len(SIDE_QUESTS) + len(FORGE) + len(SHIPS) + len(ARENA_BATTLES) + len(SHOPS) + len(SUMMONS)
                         + sum("key" in s for s in PARTY_SKILLS) + len(AWAKENINGS) + len(MASTERY_RANKS)
                         + len(SCANS))
        self.assertEqual(LOCATION_KEY_TO_ID["rank:13017:5"], 6_500_000_000 + 13017 * 10 + 5)
        self.assertEqual(LOCATION_KEY_TO_ID["rank:13017:5:1004"], 6_500_000_000 + 4 * 1_000_000 + 13017 * 10 + 5)
        self.assertEqual(LOCATION_KEY_TO_ID["summon:91"], 6_300_000_000 + 91)
        self.assertEqual(LOCATION_KEY_TO_ID["awaken:13017:2"], 6_400_000_000 + 13017 * 10 + 2)
        self.assertEqual(LOCATION_KEY_TO_ID["skill:1003:210010"], 10_000_000_000 + 1003 * 1_000_000 + 210010)
        self.assertEqual(LOCATION_KEY_TO_ID["gift:1400"], 8_000_000_000 + 1400)
        self.assertEqual(LOCATION_KEY_TO_ID["ship:946"], 8_500_000_000 + 946)
        self.assertEqual(LOCATION_KEY_TO_ID["forge:8"], 6_200_000_000 + 8)
        self.assertEqual(LOCATION_KEY_TO_ID["quest:13"], 6_000_000_000 + 13)


class TestNoProgression(FFResonanceTestBase):
    options = {"shuffle_party_members": False, "shuffle_visions": False, "shuffle_key_items": False}

    def test_pool_is_the_vanilla_contents_and_the_unlocks(self) -> None:
        pool = [item.code for item in self.multiworld.itempool if item.player == self.player]
        self.assertEqual(len(pool), len(BASE))
        rest = [ap_id for ap_id in pool if ITEMS[ap_id]["category"] != "continent"]
        for ap_id in GIFT_EXTRAS + additions(self.world):
            rest.remove(ap_id)
        vanilla = [c["vanilla"] for c in BASE]
        for ap_id in rest:
            vanilla.remove(ap_id)
        self.assertEqual(len(pool) - len(rest) - len(GIFT_EXTRAS) - len(additions(self.world)),
                         len(CONTINENT_UNLOCKS) - 1)


class TestPoolRealDefaults(FFResonanceTestBase, real_defaults=True):
    def test_extra_magicite_is_split_over_the_tiers(self) -> None:
        pool = [item.code for item in self.multiworld.itempool if item.player == self.player]
        held = self.world.vanilla_items + self.world.extra_items
        per_tier = ExtraMagicite.default // len(MAGICITE_ITEMS)
        for ap_id in MAGICITE_ITEMS:
            self.assertEqual(pool.count(ap_id), held.count(ap_id) + per_tier, ITEMS[ap_id]["name"])

    def test_every_addition_fits(self) -> None:
        pool = [item.code for item in self.multiworld.itempool if item.player == self.player]
        self.assertEqual(pool.count(RIBBON), RIBBONS)
        held = self.world.vanilla_items + self.world.extra_items
        added = additions(self.world)
        for ap_id in set(added):
            self.assertEqual(pool.count(ap_id) - held.count(ap_id), added.count(ap_id), ITEMS[ap_id]["name"])


class TestNoExtraMagicite(FFResonanceTestBase, real_defaults=True):
    options = {"extra_magicite": 0, "early_healing_vision": False}

    def test_only_the_locations_magicite(self) -> None:
        pool = [item.code for item in self.multiworld.itempool if item.player == self.player]
        held = self.world.vanilla_items + self.world.extra_items
        for ap_id in MAGICITE_ITEMS:
            self.assertEqual(pool.count(ap_id), held.count(ap_id), ITEMS[ap_id]["name"])

    def test_no_early_vision(self) -> None:
        self.assertFalse(self.multiworld.local_early_items[self.player])


class TestUnevenExtraMagicite(FFResonanceTestBase):
    options = {"extra_magicite": 10}

    def test_the_lower_tiers_get_the_rest(self) -> None:
        self.assertEqual([additions(self.world).count(ap_id) for ap_id in MAGICITE_ITEMS], [4, 3, 3])


class TestAdditionsShortOfFiller(FFResonanceTestBase):
    """Chests only and the most Magicite: more additions than filler. The pool takes what fits and
    keeps one filler item for each excluded location (the Oblivion Palace's chests), so the fill
    still works (the test base's own fill test)."""
    options = {"extra_magicite": ExtraMagicite.range_end}

    def test_the_excluded_locations_keep_their_filler(self) -> None:
        pool = [item for item in self.multiworld.itempool if item.player == self.player]
        self.assertEqual(len(pool), len(BASE))
        excluded = [loc for loc in self.world.get_locations() if loc.progress_type == LocationProgressType.EXCLUDED]
        self.assertTrue(excluded)
        filler = [item for item in pool if ITEMS[item.code]["category"] in FILLER_CATEGORIES]
        self.assertEqual(len(filler), len(excluded))
        magicite = sum(1 for item in pool if item.code in MAGICITE_ITEMS)
        held = sum(1 for ap_id in self.world.vanilla_items + self.world.extra_items if ap_id in MAGICITE_ITEMS)
        self.assertLess(magicite - held, ExtraMagicite.range_end, "the test needs a pool short of filler")
        self.assertEqual(sum(1 for item in pool if item.code == RIBBON), RIBBONS, "gear comes before the extra Magicite")


class TestNames(FFResonanceTestBase):
    run_default_tests = False

    def test_locations_are_named_after_the_game_maps(self) -> None:
        names = {c["key"]: c["name"] for c in CHESTS}
        self.assertEqual(names["chest:2020:1"], "Village of Kol - NW House Chest")
        self.assertEqual(names["chest:3000:1"], "Earth Shrine - Interior Central-East Alcove Chest")   # row 0 has no box
        self.assertEqual(names["chest:3001:0"], "Earth Shrine - Entrance NE Alcove West Chest")   # one place over two maps
        self.assertEqual(names["chest:2001:0"], "Royal Capital - North Avenue NE Spur Chest")
        self.assertEqual(names["chest:3150:0"], "Zoldaad Dungeon - East Wing West Cell Chest")
        self.assertTrue(all(name.isascii() for name in names.values()))
        # Round 77: world-map spots by continent, compass point and nearest door
        shiny = {s["key"]: s["name"] for s in SHINIES}
        self.assertEqual(shiny["shiny:1000:167"], "World Map Shiny - Gronoa - Far-NW Coastal Terrace")
        self.assertEqual(NAME_OF_KEY["radar:2"], "World Map Radar Treasure - Gronoa - Central Bay Ridge NE of Town of Duggle")
        self.assertEqual(NAME_OF_KEY["chest:3260:3"], "Mt. Reizan - South Base Corner Chest")
        self.assertEqual(NAME_OF_KEY["shiny:3180:14"], "Nameless Ruins - Upper Chamber SW Alcove Tablet Shard")
        every = [loc["name"] for loc in CHESTS + SHINIES + RADAR + TABLET_SHINIES + RADAR_PART_CHESTS + BOSSES + CRYSTALS]
        self.assertEqual(len(every), len(set(every)))
        self.assertEqual({c["region"] for c in CHESTS if c["key"].startswith("chest:2020:")}, {"Lanzelt"})

    def test_progression_items(self) -> None:
        party = [ITEMS[i]["name"] for i in PROGRESSION["party"]]
        self.assertEqual(party, ["Rain", "Lasswell", "Fina", "Lid", "Nichol", "Archwitch Fina", "Jake", "Sakura"])
        self.assertEqual(ITEMS[UNIT_ITEM_BASE + 1004]["kind"], "unit")
        self.assertEqual(len(PROGRESSION["vision"]), 26)
        self.assertTrue(all(ITEMS[i]["kind"] == "vision" for i in PROGRESSION["vision"]))
        self.assertIn("Charlotte", {ITEMS[i]["name"] for i in PROGRESSION["vision"]})
        keys = {ITEMS[i]["name"] for i in PROGRESSION["key"]}
        self.assertIn("Cabin Key", keys)
        for left_out in ("Magicite", "Tablet Shard", "Magitek Armor Key", "White Jade Stone", "Black Jade Stone",
                         "Magic Tome", "Tunnel Key"):
            self.assertNotIn(left_out, keys)
        self.assertFalse([n for n in keys if n.startswith("[TEMP]") or not n.isascii()])
        self.assertEqual(set(CLASSIFICATIONS), {i["category"] for i in ITEMS.values()})


class TestAileensForge(FFResonanceTestBase):
    """Round 105: Aileen's forge is eight locations, the nth weapon forged. Each needs Forger of
    Wills' three continents, the airship's deck and n Adamantite, and the pool has eight."""
    options = {"include_aileens_forge": True, "start_with_airship": False, "starting_continent": "grandshelt"}

    def forge(self, n):
        return self.multiworld.get_location(f"Aileen's Forge: Weapon {n}", self.player)

    def test_the_forge_is_eight_locations(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        forge = {loc["name"] for loc in FORGE}
        self.assertEqual(len(forge), FORGE_WEAPONS)
        self.assertTrue(forge <= names)
        self.assertIn("Aileen's Forge", ExcludedRegions.valid_keys)

    def test_the_pool_has_an_adamantite_per_weapon(self) -> None:
        pool = [item.code for item in self.multiworld.itempool if item.player == self.player]
        self.assertEqual(pool.count(ADAMANTITE_ITEM), FORGE_WEAPONS)
        self.assertEqual(ITEMS[ADAMANTITE_ITEM]["name"], "Adamantite")

    def test_the_nth_weapon_needs_n_adamantite(self) -> None:
        state = self.multiworld.state
        self.collect_by_name(["Airship", "Dirnado Unlock", "Lanzelt Unlock", "Zoldaad Unlock"])
        self.assertFalse(self.forge(1).can_reach(state))
        for n, item in enumerate(self.get_items_by_name("Adamantite"), 1):
            self.collect(item)
            self.assertTrue(self.forge(n).can_reach(state), n)
            if n < FORGE_WEAPONS:
                self.assertFalse(self.forge(n + 1).can_reach(state), n + 1)

    def test_the_forge_is_on_the_deck(self) -> None:
        # Bridges and ferries reach the three continents on foot; the deck needs the Airship.
        state = self.multiworld.state
        self.collect_by_name(["Dirnado Unlock", "Lanzelt Unlock", "Zoldaad Unlock"])
        self.collect(self.get_items_by_name("Adamantite"))
        self.assertFalse(self.forge(1).can_reach(state))
        self.collect_by_name(["Airship"])
        self.assertTrue(self.forge(FORGE_WEAPONS).can_reach(state))


class TestAileensForgeKeyItemsKept(FFResonanceTestBase):
    """With the key items not shuffled, the forge still puts all eight Adamantite in the pool."""
    options = {"include_aileens_forge": True, "shuffle_key_items": False}

    def test_the_pool_has_an_adamantite_per_weapon(self) -> None:
        pool = [item.code for item in self.multiworld.itempool if item.player == self.player]
        self.assertEqual(pool.count(ADAMANTITE_ITEM), FORGE_WEAPONS)


class TestNoForge(FFResonanceTestBase, real_defaults=True):
    def test_the_forge_is_off_by_default(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertFalse({loc["name"] for loc in FORGE} & names)


class TestArena(FFResonanceTestBase):
    """Round 135: the Arena's ranks, from the first, as many as arena_ranks says."""
    options = {"include_bosses": True, "arena_ranks": 2, "final_boss_fragments": FRAGMENT_BOSSES}

    def rank(self, group, fragment=False):
        key = f"{'fragment' if fragment else 'boss'}:{group}"
        name = next(loc["name"] for loc in BOSSES + FRAGMENTS if loc["key"] == key)
        return self.multiworld.get_location(name, self.player)

    def test_only_the_chosen_ranks_are_locations(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        for loc in BOSSES + FRAGMENTS:
            if "arena" in loc:
                self.assertEqual(loc["name"] in names, loc["arena"] <= 2, loc["name"])
        self.assertEqual(self.world.fill_slot_data()["arena_ranks"], 2)

    def test_a_rank_needs_the_ranks_before_it(self) -> None:
        self.assertEqual(next(b for b in BOSSES if b["key"] == f"boss:{ARENA_RANK_3}")["after_boss"],
                         [ARENA_RANK_1, ARENA_RANK_2])
        self.collect_by_name(["Lanzelt Unlock", "Kolobos Unlock", "Dirnado Unlock", "Olderion Unlock"])
        self.collect_by_name(["Fina", "Lid"])
        self.collect_visions(4)
        rank_1, rank_2 = self.rank(ARENA_RANK_1), self.rank(ARENA_RANK_2, fragment=True)
        self.assertEqual(rank_2.parent_region.name, rank_1.parent_region.name)
        self.assertTrue(rank_1.can_reach(self.multiworld.state))
        # rank 2 is tier C: a party of four, with a group heal or a revive by level 48
        self.collect_by_name(["Nichol"])
        rank_1_rule, rank_2_rule = rank_1.access_rule, rank_2.access_rule
        self.assertTrue(rank_1_rule(self.multiworld.state))
        self.assertEqual(rank_2_rule(self.multiworld.state), rank_2.can_reach(self.multiworld.state))

    def test_the_fragments_needed_are_no_more_than_the_seed_has(self) -> None:
        self.assertEqual(self.world.final_boss_fragments,
                         FRAGMENT_BOSSES - ARENA_RANKS - ARMS_FIGHTS + 2)


class TestChamberOfArms(FFResonanceTestBase):
    """Round 135: the Chamber of Arms' first awakenings, each needing its base weapon."""
    options = {"include_bosses": True, "include_chamber_of_arms": True, "include_radar_treasures": False}

    def fight(self, group):
        name = next(b["name"] for b in BOSSES if b["key"] == f"boss:{group}")
        return self.multiworld.get_location(name, self.player)

    def test_a_pedestal_needs_its_base_weapon(self) -> None:
        sheratan = self.fight(SHERATAN)
        weapon = ITEMS[next(b["weapon"] for b in BOSSES if b["key"] == f"boss:{SHERATAN}")]["name"]
        self.collect_all_but([weapon])
        self.assertFalse(sheratan.can_reach(self.multiworld.state))
        self.collect_by_name([weapon])
        self.assertTrue(sheratan.can_reach(self.multiworld.state))

    def test_the_base_weapons_are_progression(self) -> None:
        weapons = {ITEMS[b["weapon"]]["name"] for b in BOSSES if "weapon" in b}
        for item in self.multiworld.itempool:
            if item.player == self.player and item.name in weapons:
                self.assertTrue(item.advancement, item.name)

    def test_a_radar_weapon_needs_the_radar_treasures(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        tegmine = next(b["name"] for b in BOSSES if b["key"] == f"boss:{TEGMINE}")
        self.assertNotIn(tegmine, names, "the Ancient Hammer is a radar treasure, which this seed leaves out")
        self.assertIn(self.fight(SHERATAN).name, names)
        self.assertEqual(self.world.fill_slot_data()["include_chamber_of_arms"], 1)


class TestChamberOfArmsBow(FFResonanceTestBase):
    """2026-12-21 (the user): Chloe's weapon event is a side quest location, and it gives the
    Ancient Bow, so the Bow's pedestal (Dabih) is a location with the side quests on."""
    options = {"include_bosses": True, "include_chamber_of_arms": True, "include_side_quests": True}

    def test_dabih_needs_the_ancient_bow(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertIn("Quest: Chloe's Weapon", names)
        self.assertIn("Chamber of Arms: Dabih", names)
        dabih = self.multiworld.get_location("Chamber of Arms: Dabih", self.player)
        self.collect_all_but(["Ancient Bow"])
        self.assertFalse(dabih.can_reach(self.multiworld.state))
        self.collect_by_name(["Ancient Bow"])
        self.assertTrue(dabih.can_reach(self.multiworld.state))


class TestChamberOfArmsBowNoQuests(FFResonanceTestBase):
    options = {"include_bosses": True, "include_chamber_of_arms": True, "include_side_quests": False}

    def test_no_bow_pedestal_without_chloe(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertNotIn("Chamber of Arms: Dabih", names)
        self.assertNotIn("Quest: Chloe's Weapon", names)


class TestChamberOfArmsOff(FFResonanceTestBase):
    options = {"include_bosses": True}

    def test_no_pedestal_and_the_weapons_stay_useful(self) -> None:
        self.assertFalse([b["name"] for b in BOSSES if "weapon" in b
                          if b["name"] in {loc.name for loc in self.multiworld.get_locations(self.player)}])
        hammer = self.world.create_item(ANCIENT_HAMMER)
        self.assertFalse(hammer.advancement)


class TestEspers(FFResonanceTestBase):
    """Espers are always included when bosses are on; Titan's rock needs the Gaia Hammer, and
    shuffle_summons puts all nine esper summons in the pool with Carbuncle's quest as a location."""
    options = {"include_bosses": True, "shuffle_summons": True}

    def fight(self, group):
        name = next(b["name"] for b in BOSSES if b["key"] == f"boss:{group}")
        return self.multiworld.get_location(name, self.player)

    def test_titan_needs_the_gaia_hammer(self) -> None:
        titan = self.fight(TITAN)
        self.collect_all_but([GAIA_HAMMER])
        self.assertFalse(titan.can_reach(self.multiworld.state))
        self.collect_by_name([GAIA_HAMMER])
        self.assertTrue(titan.can_reach(self.multiworld.state))

    def test_odin_is_past_lux(self) -> None:
        """Round 204 (the user): Odin's Shadow stands on Gronoa's plateau, past Lux. Four members are
        enough for him and not for her."""
        odin = self.fight(ODIN)
        fragment = self.multiworld.get_location(f"{odin.name} - Crystal Fragment", self.player)
        self.collect_all_but(["Jake", "Lid", "Sakura", "Archwitch Fina"])
        self.assertTrue(boss_logic.boss_rule(self.world, ODIN)(self.multiworld.state))
        self.assertFalse(odin.can_reach(self.multiworld.state))
        self.assertFalse(fragment.can_reach(self.multiworld.state))
        self.collect_by_name(["Jake"])
        self.assertTrue(odin.can_reach(self.multiworld.state))
        self.assertTrue(fragment.can_reach(self.multiworld.state))

    def test_the_hammer_is_one_progression_item(self) -> None:
        hammers = [i for i in self.multiworld.itempool if i.player == self.player and i.name == GAIA_HAMMER]
        self.assertEqual(len(hammers), 1)
        self.assertTrue(hammers[0].advancement)

    def test_every_esper_is_a_location(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        for group in ESPER_GROUPS:
            name = next(b["name"] for b in BOSSES if b["key"] == f"boss:{group}")
            self.assertIn(name, names)
            self.assertIn(f"{name} - Crystal Fragment", names)
        self.assertEqual(self.fight(ODIN).parent_region.name, "Gronoa")
        slot = self.world.fill_slot_data()
        self.assertTrue(slot["espers"])
        self.assertEqual(slot["shuffle_summons"], 1)

    def test_the_summons_are_items(self) -> None:
        """Round 143 (the user): all nine summons are in the pool, once each."""
        names = [i.name for i in self.multiworld.itempool if i.player == self.player]
        for esper in ESPER_NAMES:
            self.assertEqual(names.count(esper), 1, esper)
        self.assertTrue(self.world.fill_slot_data()["esper_items"])

    def test_carbuncle_quest_is_a_location_in_olderion(self) -> None:
        location = self.multiworld.get_location(CARBUNCLE_QUEST, self.player)
        self.assertEqual(location.parent_region.name, "Olderion")


class TestBahamut(FFResonanceTestBase):
    """Round 153: Bahamut's chain starts once flags 91 to 97 are on, so his fight needs the other
    esper fights, the Gaia Hammer for Titan, Carbuncle's and Leviathan's quests, and the Airship."""
    options = {"include_bosses": True, "start_with_airship": False}

    def test_bahamut_needs_titan_and_the_airship(self) -> None:
        bahamut = self.multiworld.get_location("Airship: Bahamut", self.player)
        self.collect_all_but([GAIA_HAMMER])
        self.assertFalse(bahamut.can_reach(self.multiworld.state), "Titan's rock needs the hammer")
        self.collect_by_name([GAIA_HAMMER])
        self.assertTrue(bahamut.can_reach(self.multiworld.state))
        self.remove_by_name(["Airship"])
        self.assertFalse(bahamut.can_reach(self.multiworld.state))


class TestShuffleSummonsOff(FFResonanceTestBase):
    """With shuffle_summons off, espers are still boss locations with the Gaia Hammer in the pool,
    while summons come vanilla from their fights and quests."""
    options = {"include_bosses": True, "shuffle_summons": False}

    def test_espers_stay_locations_and_summons_stay_vanilla(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        for group in ESPER_GROUPS:
            name = next(b["name"] for b in BOSSES if b["key"] == f"boss:{group}")
            self.assertIn(name, names)
            self.assertIn(f"{name} - Crystal Fragment", names)
        hammers = [i for i in self.multiworld.itempool if i.player == self.player and i.name == GAIA_HAMMER]
        self.assertEqual(len(hammers), 1)
        self.assertTrue(hammers[0].advancement)
        pool = {i.name for i in self.multiworld.itempool if i.player == self.player}
        self.assertFalse(pool & set(ESPER_NAMES), "the summons come from their fights and quests")
        self.assertNotIn(CARBUNCLE_QUEST, names)
        slot = self.world.fill_slot_data()
        self.assertTrue(slot["espers"])
        self.assertEqual(slot["shuffle_summons"], 0)
        self.assertFalse(slot["esper_items"])


class TestMerchantShips(FFResonanceTestBase):
    """Round 136: the merchant ships' sales are locations that need the Airship, and the Cloak and
    Tome they sell open two more Chamber of Arms pedestals."""
    options = {"include_merchant_ships": True, "include_bosses": True, "include_chamber_of_arms": True,
               "start_with_airship": False}

    def test_a_sale_needs_the_airship(self) -> None:
        sale = self.multiworld.get_location(next(s["name"] for s in SHIPS if s["key"] == "ship:946"), self.player)
        self.collect_all_but(["Airship"])
        self.assertFalse(sale.can_reach(self.multiworld.state))
        self.collect_by_name(["Airship"])
        self.assertTrue(sale.can_reach(self.multiworld.state))

    def test_the_sales_and_their_pedestals(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertEqual(len([s for s in SHIPS if s["name"] in names]), SHIP_SALES)
        for group in (ELNATH, SHAULA):
            self.assertIn(next(b["name"] for b in BOSSES if b["key"] == f"boss:{group}"), names)
        self.assertEqual(self.world.fill_slot_data()["include_merchant_ships"], 1)


class TestChamberOfArmsWithoutShips(FFResonanceTestBase):
    options = {"include_bosses": True, "include_chamber_of_arms": True}

    def test_no_tome_or_cloak_pedestal(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        for group in (ELNATH, SHAULA):
            self.assertNotIn(next(b["name"] for b in BOSSES if b["key"] == f"boss:{group}"), names)
        self.assertFalse([s for s in SHIPS if s["name"] in names])



class TestRound137Places(unittest.TestCase):
    """Round 137 (the user's leg 2 notes): places that need more than their continent."""

    def entry(self, key: str) -> dict:
        return next(e for e in BOSSES + SIDE_QUESTS + SHINIES if e["key"] == key)

    def test_ifrit_and_shiva_need_the_airship(self) -> None:
        for key in ("boss:9910", "boss:9911"):
            self.assertTrue(self.entry(key).get("airship"), key)

    def test_ever_blooming_waits_for_byblos(self) -> None:
        self.assertIn(BYBLOS, self.entry("quest:7")["after_boss"])

    def test_lazarov_is_standalone_behind_the_throne_room_key(self) -> None:
        """Round 156 (the user): Evan is left out; Lazarov stands alone on the castle balcony."""
        self.assertNotIn("boss:9028", {e["key"] for e in BOSSES})
        emperor, lazarov = self.entry("boss:9027"), self.entry("boss:9029")
        self.assertNotIn("after_boss", lazarov)
        self.assertEqual(lazarov["needs"], emperor["needs"])
        self.assertEqual(self.entry("boss:9025")["name"], "Weapons Factory: Ignis")

    def test_the_islet_past_dragons_maw_needs_both_its_bosses(self) -> None:
        self.assertLessEqual({INTANGIR, ROGUE_MAGITEK}, set(self.entry(DRAGONS_MAW_NORTH_SHINY)["after_boss"]))

    def test_behemoth_is_a_boss_and_lasswell_is_not(self) -> None:
        groups = {e["key"] for e in BOSSES}
        self.assertIn(f"boss:{BEHEMOTH_GROUP}", groups)
        self.assertNotIn("boss:9042", groups)

    def test_no_continent_in_a_place_name(self) -> None:
        self.assertEqual(self.entry("boss:9909")["name"], "World Map: Titan")
        self.assertEqual(self.entry(DRAGONS_MAW_NORTH_SHINY)["name"],
                         "World Map Shiny - Pharm - Small Islet ESE of Dragon's Maw")


class TestArenaBattles(FFResonanceTestBase):
    """Round 137 (the user): each Arena battle's first-time reward is a location, for the ranks up to
    arena_ranks, and the Chamber of Arms' fights hold their awakened weapons."""
    options = {"include_bosses": True, "arena_ranks": 1, "include_chamber_of_arms": True,
               "final_boss_fragments": 3}

    def test_rank_one_battles_are_locations(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        rank_one = [b["name"] for b in ARENA_BATTLES if b["arena"] == 1]
        self.assertEqual(len(rank_one), BATTLES_PER_RANK)
        self.assertTrue(set(rank_one) <= names)
        self.assertFalse({b["name"] for b in ARENA_BATTLES if b["arena"] == 2} & names)

    def test_one_gaia_hammer(self) -> None:
        """Fledgling Battle 5 holds the hammer in the game; with the espers on the pool's copy is the one."""
        pool = [item.name for item in self.multiworld.itempool if item.player == self.player]
        self.assertEqual(pool.count("Gaia Hammer"), 1)

    def test_the_greatswords_pedestal_is_a_location(self) -> None:
        """Alpherg's base weapon is Fledgling Battle 3's reward; Sadalsuud's is in rank 2, not chosen."""
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertIn("Chamber of Arms: Alpherg", names)
        self.assertNotIn("Chamber of Arms: Sadalsuud", names)
        pool = [item.name for item in self.multiworld.itempool if item.player == self.player]
        self.assertIn("Ragnarok", pool)


class TestShops(FFResonanceTestBase):
    """Stage C (the user, 2026-12-01): every slot of a shop open at story 8000 is a location holding
    its own item, which goes into the pool."""
    options = {"shopsanity": True}

    def test_every_slot_is_a_location(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertTrue({s["name"] for s in SHOPS} <= names)
        self.assertIn("Town of Mitra Item Shop - Potion", names)

    def test_their_gear_is_in_the_pool(self) -> None:
        """The cheapest filler makes room for progression items, so a Potion slot's Potion can be left
        out; the gear never is."""
        pool = collections.Counter(item.code for item in self.multiworld.itempool if item.player == self.player)
        gear = collections.Counter(s["vanilla"] for s in SHOPS if ITEMS[s["vanilla"]]["category"] == "equipment")
        self.assertEqual([ITEMS[i]["name"] for i, n in gear.items() if pool[i] < n], [])

    def test_the_colosseum_needs_its_ranks(self) -> None:
        by_key = {s["key"]: s for s in SHOPS}
        self.assertEqual(by_key[f"shop:{COLOSSEUM_WEAPONS}:{MURAKUMO}"]["after_boss"], [ARENA_RANK_1, ARENA_RANK_3])
        self.assertEqual(by_key[f"shop:{COLOSSEUM_ITEMS}:{HI_POTION}"]["after_boss"], [ARENA_RANK_1])

    def test_the_airship_shop_needs_the_airship(self) -> None:
        self.assertTrue(all(s.get("airship") for s in SHOPS if s["key"].startswith(f"shop:{AIRSHIP_ITEMS}:")))

    def test_dilmagia_is_this_side_of_liquid_thunder(self) -> None:
        by_key = {s["key"]: s for s in SHOPS}
        self.assertNotIn("past_boss", by_key[f"shop:{DILMAGIA_ITEMS}:{POTION}"])


class TestColosseumShopsPastTheRanks(FFResonanceTestBase):
    """Round 147 (the user): logic put a needed item in a Colosseum slot behind rank 3, with only
    ranks 1 and 2 as locations. A slot behind a rank past arena_ranks holds only filler."""
    options = {"shopsanity": True, "include_bosses": True, "arena_ranks": 2}

    def test_only_slots_within_the_ranks_hold_progression(self) -> None:
        def kind(key: str) -> LocationProgressType:
            name = next(s["name"] for s in SHOPS if s["key"] == key)
            return self.multiworld.get_location(name, self.player).progress_type
        self.assertEqual(kind(f"shop:{COLOSSEUM_WEAPONS}:{MURAKUMO}"), LocationProgressType.EXCLUDED)
        self.assertNotEqual(kind(f"shop:{COLOSSEUM_ITEMS}:{HI_POTION}"), LocationProgressType.EXCLUDED)


class TestShopsOff(FFResonanceTestBase):
    def test_no_shop_location(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertFalse({s["name"] for s in SHOPS} & names)


# Idea 28 (round 189): shuffled party skills. Fina learns Shining Arrow at 1 and Cure at 3; her
# Limit Burst Radiant Restoration (a group heal) at 25 is never shuffled.
SKILL_CUTOFF = 40
LIMIT_BURST_GROUP_HEAL_LEVEL = 25
FINA_CURE, FINA_CURE_ORDER = "Fina: Cure", 2
FINA_CURE_LOCATION = "Fina Level 3"
RAIN_LEVEL_26 = "Rain Level 26"   # round 190: the start's continent and two more
RAIN_LEVEL_9, RAIN_LEVEL_12 = "Rain Level 9", "Rain Level 12"   # the start only; one more
MECHABO_QUEST_SKILLS = 6
FINA_RAISE_LEVEL = 23
WITCHING_HOUR = "Archwitch Fina: Witching Hour"
HEALING_SKILLS = [s for s in PARTY_SKILLS if "item" in s and {"heal", "cleanse"} & set(s["caps"])]


def skill_locations(cutoff: int, members) -> set[str]:
    return {s["location"] for s in PARTY_SKILLS if "key" in s and s["level"] <= cutoff and s["unit"] in members}


class TestPartySkills(FFResonanceTestBase):
    """The party starts as Rain and Lasswell; every member can join."""
    options = {"shuffle_party_skills": "vanilla", "include_bosses": True, "shuffle_visions": True}

    def has(self, capability: str, level: int) -> bool:
        return has_capability(self.world, self.multiworld.state, capability, level)

    def test_each_skill_to_the_cutoff_is_a_location(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        expected = skill_locations(SKILL_CUTOFF, boss_logic.PARTY_MEMBERS)
        self.assertEqual({n for n in names if " Level " in n}, expected)
        self.assertEqual(len(expected), 105)
        self.assertFalse({s["location"] for s in PARTY_SKILLS if s.get("limit_burst") and "location" in s})

    def test_each_location_brings_its_skill_and_the_mechabo_skills_come_too(self) -> None:
        pool = [item.name for item in self.multiworld.itempool if item.player == self.player]
        skills = [name for name in pool if name in item_name_groups["Party Skills"]]
        self.assertEqual(len(skills), len(skill_locations(SKILL_CUTOFF, boss_logic.PARTY_MEMBERS)) + MECHABO_QUEST_SKILLS)
        self.assertEqual(len(set(skills)), len(skills))
        self.assertIn("Lid: Mechamog Scan", skills)
        self.assertIn(WITCHING_HOUR, skills)
        self.assertNotIn("Archwitch Fina: End Witching Hour", item_name_groups["Party Skills"])

    def test_a_skill_location_needs_its_member(self) -> None:
        cure = self.multiworld.get_location(FINA_CURE_LOCATION, self.player)
        self.assertFalse(cure.can_reach(self.multiworld.state))
        self.collect_by_name(["Fina"])
        self.assertTrue(cure.can_reach(self.multiworld.state))

    def test_a_later_level_needs_more_continents(self) -> None:
        level_9, level_12, level_26 = (self.multiworld.get_location(name, self.player)
                                       for name in (RAIN_LEVEL_9, RAIN_LEVEL_12, RAIN_LEVEL_26))
        self.assertTrue(level_9.can_reach(self.multiworld.state))
        self.assertFalse(level_12.can_reach(self.multiworld.state))
        self.collect_by_name(["Lanzelt Unlock"])
        self.assertTrue(level_12.can_reach(self.multiworld.state))
        self.assertFalse(level_26.can_reach(self.multiworld.state))
        self.collect_by_name(["Kolobos Unlock"])
        self.assertTrue(level_26.can_reach(self.multiworld.state))

    def test_a_shuffled_skill_counts_only_once_received(self) -> None:
        self.collect_by_name(["Fina"])
        self.assertFalse(self.has("heal", EARLY_LEVEL), "Cure not received")
        self.collect_by_name([FINA_CURE])
        self.assertTrue(self.has("heal", EARLY_LEVEL))

    def test_a_limit_burst_still_counts_by_level(self) -> None:
        self.collect_by_name(["Fina"])
        self.assertFalse(self.has("aoe_heal", LIMIT_BURST_GROUP_HEAL_LEVEL - 1))
        self.assertTrue(self.has("aoe_heal", LIMIT_BURST_GROUP_HEAL_LEVEL))

    def test_mechamog_scan_is_its_item(self) -> None:
        self.collect_by_name(["Lid"])
        self.assertFalse(self.has(MECHAMOG_SCAN, MAX_LEVEL))
        self.collect_by_name(["Lid: Mechamog Scan"])
        self.assertTrue(self.has(MECHAMOG_SCAN, MAX_LEVEL))

    def test_skills_the_logic_counts_are_progression(self) -> None:
        by_name = {item.name: item for item in self.multiworld.itempool if item.player == self.player}
        self.assertTrue(by_name[FINA_CURE].advancement)
        self.assertTrue(by_name["Lid: Mechamog Scan"].advancement)
        self.assertFalse(by_name["Rain: Provoke"].advancement)

    def test_the_early_healer_is_a_vision_or_a_starters_heal(self) -> None:
        early = self.multiworld.local_early_items[self.player]
        self.assertEqual(len(early), 1)
        starters_heals = {ITEMS[s["item"]]["name"] for s in HEALING_SKILLS if s["unit"] in (1001, 1002)}
        self.assertIn(next(iter(early)), HEALERS | starters_heals)

    def test_the_slot_data_has_the_options(self) -> None:
        slot = self.world.fill_slot_data()
        self.assertEqual((slot["shuffle_party_skills"], slot["party_skill_level_cutoff"], slot["party_skill_items"]),
                         (1, SKILL_CUTOFF, 0))


class TestPartySkillCutoff(FFResonanceTestBase):
    options = {"shuffle_party_skills": "vanilla", "party_skill_level_cutoff": 10}

    def test_only_skills_to_the_cutoff(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player) if " Level " in loc.name}
        self.assertEqual(names, skill_locations(10, boss_logic.PARTY_MEMBERS))

    def test_a_skill_past_the_cutoff_counts_by_level(self) -> None:
        """Fina learns Raise at 23, past this cutoff, so it counts with no item."""
        self.collect_by_name(["Fina"])
        self.assertTrue(has_capability(self.world, self.multiworld.state, "revive", FINA_RAISE_LEVEL))


class TestProgressivePartySkills(FFResonanceTestBase):
    options = {"shuffle_party_skills": "vanilla", "party_skill_items": "progressive"}

    def test_a_member_gets_a_copy_for_each_location(self) -> None:
        pool = [item.name for item in self.multiworld.itempool if item.player == self.player]
        fina = [s for s in PARTY_SKILLS if s["unit"] == 1003 and "key" in s and s["level"] <= SKILL_CUTOFF]
        self.assertEqual(pool.count("Progressive Fina Skill"), len(fina))
        self.assertNotIn(FINA_CURE, pool)
        singles = [name for name in pool if name in item_name_groups["Party Skills"] and not name.startswith("Progressive")]
        self.assertEqual(len(singles), MECHABO_QUEST_SKILLS)

    def test_a_skill_counts_with_as_many_copies_as_its_place(self) -> None:
        self.collect_by_name(["Fina"])
        for _ in range(FINA_CURE_ORDER - 1):
            self.collect(self.world.create_item("Progressive Fina Skill"))
        self.assertFalse(has_capability(self.world, self.multiworld.state, "heal", EARLY_LEVEL))
        self.collect(self.world.create_item("Progressive Fina Skill"))
        self.assertTrue(has_capability(self.world, self.multiworld.state, "heal", EARLY_LEVEL))


class TestPartySkillsUnshuffledMembers(FFResonanceTestBase):
    """With party members not shuffled, only the starting party (Rain and Lasswell) ever joins."""
    options = {"shuffle_party_skills": "vanilla", "shuffle_party_members": False}

    def test_only_the_starting_partys_skills(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player) if " Level " in loc.name}
        self.assertEqual(names, skill_locations(SKILL_CUTOFF, (1001, 1002)))
        pool = [item.name for item in self.multiworld.itempool if item.player == self.player]
        self.assertNotIn("Lid: Mechamog Scan", pool)


class TestPartySkillsHealerWithoutVisions(FFResonanceTestBase):
    """Fina starts: with visions not shuffled, early_healing_vision places one of her heals early."""
    options = {"shuffle_party_skills": "vanilla", "shuffle_visions": False, "starting_character_2": "fina"}

    def test_a_starting_members_heal_is_early(self) -> None:
        early = self.multiworld.local_early_items[self.player]
        heals = {ITEMS[s["item"]]["name"] for s in HEALING_SKILLS if s["unit"] == 1003 and s["level"] <= SKILL_CUTOFF}
        self.assertEqual(len(early), 1)
        self.assertIn(next(iter(early)), heals)


# Round 191 (idea 28, chaos): the skills are dealt out among the members.
ARCHWITCH, WITCHING_HOUR_SKILL = 1006, 408090


class TestChaosPartySkills(FFResonanceTestBase):
    options = {"shuffle_party_skills": "chaos", "include_bosses": True, "shuffle_visions": True}

    def test_every_slot_is_dealt_one_of_the_slots_skills(self) -> None:
        deal = self.world.skill_deal
        slots = [s for s in PARTY_SKILLS if "key" in s and s["level"] <= SKILL_CUTOFF]
        self.assertEqual(set(deal), {s["key"] for s in slots})
        self.assertEqual(sorted(deal.values()), sorted(s["skill"] for s in slots))
        self.assertTrue(any(deal[s["key"]] != s["skill"] for s in slots), "something moved")

    def test_no_member_is_dealt_a_skill_twice(self) -> None:
        for unit in boss_logic.PARTY_MEMBERS:
            dealt = [s["skill"] for s in self.world.dealt_skills.values() if s["unit"] == unit]
            self.assertEqual(len(dealt), len(set(dealt)), unit)

    def test_witching_hour_stays_with_archwitch_fina(self) -> None:
        self.assertEqual(self.world.skill_deal[f"skill:{ARCHWITCH}:{WITCHING_HOUR_SKILL}"], WITCHING_HOUR_SKILL)

    def test_the_pool_has_each_slots_dealt_skill_for_its_member(self) -> None:
        pool = [item.name for item in self.multiworld.itempool if item.player == self.player]
        for s in self.world.dealt_skills.values():
            self.assertIn(ITEMS[s["item"]]["name"], pool)
            self.assertEqual(ITEMS[s["item"]]["name"].split(": ")[0], ITEMS[UNIT_ITEM_BASE + s["unit"]]["name"])

    def test_a_dealt_heal_counts_for_its_new_member(self) -> None:
        heal = next(s for s in self.world.dealt_skills.values()
                    if "heal" in s["caps"] and s["skill"] not in {p["skill"] for p in PARTY_SKILLS
                                                                  if p["unit"] == s["unit"]})
        self.collect_by_name([ITEMS[UNIT_ITEM_BASE + heal["unit"]]["name"], ITEMS[heal["item"]]["name"]])
        self.assertTrue(has_capability(self.world, self.multiworld.state, "heal", heal["level"]))

    def test_the_slot_data_rebuilds_the_deal(self) -> None:
        sent = json.loads(json.dumps(self.world.fill_slot_data()["party_skill_deal"]))
        before = list(self.world.party_skills)
        locations.apply_skill_deal(self.world, {key: int(skill) for key, skill in sent.items()})
        self.assertEqual(self.world.party_skills, before)


class TestChaosProgressivePartySkills(FFResonanceTestBase):
    options = {"shuffle_party_skills": "chaos", "party_skill_items": "progressive"}

    def test_a_member_gets_a_copy_for_each_slot(self) -> None:
        pool = [item.name for item in self.multiworld.itempool if item.player == self.player]
        fina = [s for s in PARTY_SKILLS if s["unit"] == 1003 and "key" in s and s["level"] <= SKILL_CUTOFF]
        self.assertEqual(pool.count("Progressive Fina Skill"), len(fina))


class TestPartySkillsOffByDefault(FFResonanceTestBase, real_defaults=True):
    def test_no_skill_locations_or_items(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertFalse({s["location"] for s in PARTY_SKILLS if "location" in s} & names)
        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        self.assertFalse(pool & item_name_groups["Party Skills"])


# Round 198 (idea 28): Vision awakening, vanilla. Onion Knight's immunity to Slow comes only from his
# first awakening (data/game/capabilities.tsv).
VISIONS, AWAKEN_LEVELS = 26, 3
UNSHUFFLED_VISIONS = 18   # Tronn, Leah and the 16 sanctums; quests off, and Sephiroth is no location
ONION_KNIGHT, ONION_KNIGHT_SLOW = "Onion Knight", "immune_slow"
MAGICITE_NAMES = [ITEMS[ap_id]["name"] for ap_id in MAGICITE_ITEMS]
# Round 201 (chaos): slot kinds in VISION_ROWS, and Amelia's Dual Guns, a passive that stays hers.
ACTIVE, PASSIVE = 1, 2
AMELIA, DUAL_GUNS = 13017, 1443


def awakening_names(world) -> list[str]:
    return [loc.name for loc in world.multiworld.get_locations(world.player) if loc.name.endswith(
        tuple(f" Awakening {n}" for n in range(1, AWAKEN_LEVELS + 1)))]


# The extra Magicite needs filler to replace: these run with a player's default locations.
class TestVisionAwakening(FFResonanceTestBase, real_defaults=True):
    options = {"shuffle_vision_awakening": "vanilla", "shuffle_visions": True}

    def pool(self) -> list[str]:
        return [item.name for item in self.multiworld.itempool if item.player == self.player]

    def test_each_visions_awakenings_are_locations(self) -> None:
        self.assertEqual(len(awakening_names(self.world)), VISIONS * AWAKEN_LEVELS)
        self.assertEqual(sorted(self.world.awakening_order), sorted(PROGRESSION["vision"]))

    def test_each_vision_has_a_progressive_copy_per_awakening(self) -> None:
        pool = self.pool()
        self.assertEqual(pool.count(f"Progressive {ONION_KNIGHT} Awakening"), AWAKEN_LEVELS)
        self.assertNotIn(f"{ONION_KNIGHT}: Awakening 1", pool)
        self.assertEqual(len([n for n in pool if n in item_name_groups["Vision Awakenings"]]), VISIONS * AWAKEN_LEVELS)

    def test_the_pool_has_a_magicite_of_each_tier_per_vision(self) -> None:
        pool = self.pool()
        for name in MAGICITE_NAMES:
            self.assertGreaterEqual(pool.count(name), VISIONS, name)

    def test_an_awakening_needs_its_vision_and_magicite_by_its_place_in_the_order(self) -> None:
        first, last = self.world.awakening_order[0], self.world.awakening_order[-1]
        first_one = self.multiworld.get_location(f"{ITEMS[first]['name']} Awakening 1", self.player)
        first_three = self.multiworld.get_location(f"{ITEMS[first]['name']} Awakening 3", self.player)
        last_one = self.multiworld.get_location(f"{ITEMS[last]['name']} Awakening 1", self.player)
        self.collect_by_name([ITEMS[first]["name"], ITEMS[last]["name"]])
        self.collect(self.world.create_item(MAGICITE_NAMES[0]))
        self.assertTrue(first_one.can_reach(self.multiworld.state))
        self.assertFalse(first_three.can_reach(self.multiworld.state))
        self.assertFalse(last_one.can_reach(self.multiworld.state))
        for name in MAGICITE_NAMES[1:]:
            self.collect(self.world.create_item(name))
        self.assertTrue(first_three.can_reach(self.multiworld.state))
        for _ in range(VISIONS - 1):
            self.collect(self.world.create_item(MAGICITE_NAMES[0]))
        self.assertTrue(last_one.can_reach(self.multiworld.state))

    def test_an_awakenings_skills_need_only_its_item(self) -> None:
        """Round 202 (the user): the item switches a level on with no stars, so no Magicite."""
        self.collect_by_name([ONION_KNIGHT])
        self.collect(self.world.create_item(f"Progressive {ONION_KNIGHT} Awakening"))
        self.assertTrue(has_capability(self.world, self.multiworld.state, ONION_KNIGHT_SLOW, MAX_LEVEL), "no Magicite")
        self.remove(self.world.create_item(f"Progressive {ONION_KNIGHT} Awakening"))
        self.collect_by_name(MAGICITE_NAMES)
        self.assertFalse(has_capability(self.world, self.multiworld.state, ONION_KNIGHT_SLOW, MAX_LEVEL), "no item")

    def test_the_slot_data_has_the_options_and_the_order(self) -> None:
        slot = json.loads(json.dumps(self.world.fill_slot_data()))
        self.assertEqual((slot["shuffle_vision_awakening"], slot["vision_awakening_items"]), (1, 0))
        self.assertEqual(slot["awakening_order"], self.world.awakening_order)


class TestVisionAwakeningOnePerLevel(FFResonanceTestBase, real_defaults=True):
    options = {"shuffle_vision_awakening": "vanilla", "vision_awakening_items": "one_per_level",
               "shuffle_visions": True}

    def test_each_awakening_is_its_own_item(self) -> None:
        pool = [item.name for item in self.multiworld.itempool if item.player == self.player]
        for level in range(1, AWAKEN_LEVELS + 1):
            self.assertEqual(pool.count(f"{ONION_KNIGHT}: Awakening {level}"), 1)
        self.assertNotIn(f"Progressive {ONION_KNIGHT} Awakening", pool)

    def test_the_levels_own_item_switches_it_on(self) -> None:
        self.collect_by_name([ONION_KNIGHT, f"{ONION_KNIGHT}: Awakening 2"] + MAGICITE_NAMES)
        self.assertFalse(has_capability(self.world, self.multiworld.state, ONION_KNIGHT_SLOW, MAX_LEVEL))
        self.collect_by_name([f"{ONION_KNIGHT}: Awakening 1"])
        self.assertTrue(has_capability(self.world, self.multiworld.state, ONION_KNIGHT_SLOW, MAX_LEVEL))


class TestVisionAwakeningUnshuffledVisions(FFResonanceTestBase, real_defaults=True):
    options = {"shuffle_vision_awakening": "vanilla", "shuffle_visions": False, "include_side_quests": False}

    def test_only_the_visions_the_seed_gives(self) -> None:
        self.assertEqual(len(self.world.awakening_order), UNSHUFFLED_VISIONS)
        self.assertEqual(len(awakening_names(self.world)), UNSHUFFLED_VISIONS * AWAKEN_LEVELS)
        self.assertNotIn("Sephiroth Awakening 1", awakening_names(self.world))


class TestVisionAwakeningChaos(FFResonanceTestBase, real_defaults=True):
    """Round 201 (idea 28): chaos deals every Vision skill over every Vision's slots."""
    options = {"shuffle_vision_awakening": "chaos", "shuffle_visions": True}

    def dealt(self) -> dict[int, list[list[int]]]:
        return self.world.vision_deal

    def test_each_row_keeps_its_kinds_and_the_pool_is_the_games(self) -> None:
        deal = self.dealt()
        self.assertEqual(set(deal), set(VISION_ROWS))
        for kind in (ACTIVE, PASSIVE):
            game = sorted(skill for levels in VISION_ROWS.values() for row in levels for k, skill in row if k == kind)
            dealt = sorted(deal[vision][level][i] for vision, levels in VISION_ROWS.items()
                           for level, row in enumerate(levels) for i, (k, _) in enumerate(row) if k == kind)
            self.assertEqual(dealt, game)
        for vision, levels in VISION_ROWS.items():
            self.assertEqual([len(row) for row in deal[vision]], [len(row) for row in levels])

    def test_no_vision_gets_a_skill_twice_and_the_pinned_passives_stay(self) -> None:
        for vision, levels in self.dealt().items():
            skills = [skill for row in levels for skill in row]
            self.assertEqual(len(skills), len(set(skills)), vision)
            for level, row in enumerate(VISION_ROWS[vision]):
                for i, (_, skill) in enumerate(row):
                    if skill in locations.PINNED_VISION_SKILLS.get(vision, ()):
                        self.assertEqual(levels[level][i], skill)
        self.assertIn(DUAL_GUNS, self.dealt()[AMELIA][0])

    def test_the_deal_moves_skills(self) -> None:
        moved = sum(dealt != game for vision, levels in VISION_ROWS.items()
                    for level, row in enumerate(levels) for (_, game), dealt in zip(row, self.dealt()[vision][level]))
        self.assertGreater(moved, len(VISION_ROWS))

    def test_a_dealt_capability_counts_on_its_new_vision(self) -> None:
        # The start can already have some capabilities (the party, shop gear): take one it lacks.
        capability, ap_id = next((cap, ap_id) for cap, by_vision in sorted(self.world.vision_sources.items())
                                 for ap_id, level in sorted(by_vision.items()) if level == 0 and cap not in ELEMENTS
                                 and not has_capability(self.world, self.multiworld.state, cap, MAX_LEVEL))
        self.collect_by_name([ITEMS[ap_id]["name"]])
        self.assertTrue(has_capability(self.world, self.multiworld.state, capability, MAX_LEVEL))

    def test_an_awakening_item_is_progression_by_its_dealt_skills(self) -> None:
        for ap_id in PROGRESSION["vision"]:
            vision = ap_id // 1000
            counted = any(SKILL_CAPS.get(skill) for row in self.dealt()[vision][1:] for skill in row)
            item = self.world.create_item(f"Progressive {ITEMS[ap_id]['name']} Awakening")
            self.assertEqual(item.advancement, counted, ITEMS[ap_id]["name"])

    def test_early_healers_follow_the_deal(self) -> None:
        healers = {ap_id for ap_id in PROGRESSION["vision"]
                   if any({"heal", "cleanse"} & set(SKILL_CAPS.get(skill, ())) for skill in self.dealt()[ap_id // 1000][0])}
        self.assertEqual(set(boss_logic.healing_visions(self.world)), healers)

    def test_the_tracker_rebuilds_the_deal_from_slot_data(self) -> None:
        json.dumps(self.world.fill_slot_data())
        rebuilt = TestTrackerRebuild.rebuilt(self).worlds[1]
        self.assertEqual(rebuilt.vision_deal, self.dealt())
        self.assertEqual(rebuilt.vision_sources, self.world.vision_sources)


class TestVisionSources(unittest.TestCase):
    def test_a_passives_id_tells_it_from_an_active(self) -> None:
        for levels in VISION_ROWS.values():
            for kind, skill in (slot for row in levels for slot in row):
                self.assertEqual(locations.is_active(skill), kind == 1, skill)

    def test_the_games_rows_give_the_games_capabilities(self) -> None:
        rows = {vision: [[skill for _, skill in row] for row in levels] for vision, levels in VISION_ROWS.items()}
        self.assertEqual(boss_logic.vision_sources(rows),
                         {cap: by_vision for cap, by_vision in boss_logic.VISION_SOURCES.items() if by_vision})


# Round 206 (idea 28): Mastery Ranks 1, 3, 5, 7 and 9 of each Vision have a skill; the default cutoff is 7.
RANKS_TO_7, ALL_RANKS, MEMBERS = 4, 5, 8


class RankTestBase(FFResonanceTestBase, real_defaults=True):
    def ranks(self) -> list[str]:
        return [loc.name for loc in self.multiworld.get_locations(self.player) if " Mastery Rank " in loc.name]

    def rank_items(self) -> list[str]:
        return [item.name for item in self.multiworld.itempool
                if item.player == self.player and item.name in item_name_groups["Mastery Ranks"]]

    def reaches(self, location: str) -> bool:
        return self.multiworld.get_location(location, self.player).can_reach(self.multiworld.state)


class TestMasteryRanksAnyCharacter(RankTestBase):
    options = {"shuffle_mastery_ranks": "vanilla", "shuffle_visions": True, "starting_continent": "grandshelt"}

    def test_a_location_and_an_item_per_vision_and_rank_up_to_seven(self) -> None:
        self.assertEqual(len(self.ranks()), VISIONS * RANKS_TO_7)
        self.assertEqual(sorted(self.rank_items()), sorted(name.replace(" Mastery", ": Mastery") for name in self.ranks()))
        self.assertNotIn("Camille Mastery Rank 9", self.ranks())

    def test_a_rank_needs_its_vision_and_a_continent_more_each_time(self) -> None:
        self.assertFalse(self.reaches("Camille Mastery Rank 1"))
        self.collect_by_name(["Camille", "Airship"])
        self.assertTrue(self.reaches("Camille Mastery Rank 1"))
        self.assertFalse(self.reaches("Camille Mastery Rank 3"))
        self.collect_by_name(["Lanzelt Unlock"])
        self.assertTrue(self.reaches("Camille Mastery Rank 3"))
        self.assertFalse(self.reaches("Camille Mastery Rank 5"))

    def test_the_slot_data_has_the_options(self) -> None:
        slot = json.loads(json.dumps(self.world.fill_slot_data()))
        self.assertEqual((slot["shuffle_mastery_ranks"], slot["mastery_rank_checks"], slot["mastery_rank_cutoff"]), (1, 0, 7))


class TestMasteryRanksEachCharacter(RankTestBase):
    options = {"shuffle_mastery_ranks": "vanilla", "mastery_rank_checks": "each_character", "mastery_rank_cutoff": 9,
               "shuffle_visions": True, "shuffle_party_members": True, "starting_roster": 1,
               "starting_character_1": "rain"}

    def test_every_member_has_every_rank(self) -> None:
        self.assertEqual(len(self.ranks()), VISIONS * ALL_RANKS * MEMBERS)
        self.assertEqual(len(set(self.rank_items())), VISIONS * ALL_RANKS * MEMBERS)

    def test_a_members_rank_needs_that_member(self) -> None:
        self.collect_by_name(["Camille"])
        self.assertTrue(self.reaches("Camille Mastery Rank 1 (Rain)"))
        self.assertFalse(self.reaches("Camille Mastery Rank 1 (Lid)"))
        self.collect_by_name(["Lid"])
        self.assertTrue(self.reaches("Camille Mastery Rank 1 (Lid)"))


class TestMasteryRanksUnshuffledPartyAndVisions(RankTestBase):
    options = {"shuffle_mastery_ranks": "vanilla", "mastery_rank_checks": "each_character", "shuffle_visions": False,
               "shuffle_party_members": False, "starting_roster": 2, "starting_character_1": "rain",
               "starting_character_2": "lid", "include_side_quests": False}

    def test_only_the_starting_party_and_the_visions_the_seed_gives(self) -> None:
        self.assertEqual(len(self.ranks()), UNSHUFFLED_VISIONS * RANKS_TO_7 * 2)
        self.assertEqual({name.split("(")[1] for name in self.ranks()}, {"Rain)", "Lid)"})


class TestMasteryRanksProgressive(RankTestBase):
    """Round 222: a progressive item per Vision, one copy for each rank up to the cutoff."""
    options = {"shuffle_mastery_ranks": "vanilla", "mastery_rank_items": "progressive", "shuffle_visions": True}

    def test_a_copy_per_rank_and_no_item_for_one_rank(self) -> None:
        copies = collections.Counter(self.rank_items())
        self.assertEqual(len(copies), VISIONS)
        self.assertEqual(set(copies.values()), {RANKS_TO_7})
        self.assertEqual(copies["Progressive Camille Mastery Rank"], RANKS_TO_7)
        self.assertEqual(sum(copies.values()), len(self.ranks()))

    def test_the_mod_gets_rank_0(self) -> None:
        item = ITEMS[self.world.item_name_to_id["Progressive Camille Mastery Rank"]]
        self.assertEqual((item["kind"], item["game_id"] % 10), ("rank", 0))

    def test_the_slot_data_has_the_option(self) -> None:
        self.assertEqual(json.loads(json.dumps(self.world.fill_slot_data()))["mastery_rank_items"], 1)
        rebuilt = TestTrackerRebuild.rebuilt(self).worlds[1]
        self.assertEqual(rebuilt.options.mastery_rank_items.value, 1)


class TestMasteryRanksProgressiveEachCharacter(RankTestBase):
    options = {"shuffle_mastery_ranks": "chaos", "mastery_rank_items": "progressive", "mastery_rank_checks": "each_character",
               "mastery_rank_cutoff": 9, "shuffle_visions": True, "shuffle_party_members": True}

    def test_each_member_has_their_own_copies(self) -> None:
        copies = collections.Counter(self.rank_items())
        self.assertEqual(len(copies), VISIONS * MEMBERS)
        self.assertEqual(set(copies.values()), {ALL_RANKS})
        self.assertEqual(copies["Progressive Camille Mastery Rank (Lid)"], ALL_RANKS)


DUAL_SPELLBLADE, BARTZ = 1414, 13105


class TestMasteryRanksChaos(RankTestBase, real_defaults=True):
    """Round 211 (idea 28): chaos deals the rank skills up to the cutoff over the seed's Visions."""
    options = {"shuffle_mastery_ranks": "chaos", "shuffle_visions": True, "shuffle_vision_awakening": "chaos"}
    cutoff, visions = 7, VISIONS

    def test_the_games_skills_are_dealt_once_each_up_to_the_cutoff(self) -> None:
        deal = self.world.rank_deal
        self.assertEqual(len(deal), self.visions)
        game = {vision: {rank: skill for rank, skill in RANK_SKILLS[vision].items() if rank <= self.cutoff} for vision in deal}
        self.assertEqual({v: set(ranks) for v, ranks in deal.items()}, {v: set(ranks) for v, ranks in game.items()})
        self.assertEqual(sorted(s for ranks in deal.values() for s in ranks.values()),
                         sorted(s for ranks in game.values() for s in ranks.values()))
        self.assertGreater(sum(deal[v][rank] != game[v][rank] for v in deal for rank in deal[v]), len(deal))
        self.assertEqual({f"{ITEMS[v * 1000 + 1]['name']} Mastery Rank {rank}" for v in deal for rank in deal[v]},
                         set(self.ranks()), "a check and an item for each dealt skill")

    def test_no_vision_is_dealt_a_skill_it_has_awakened(self) -> None:
        for vision, ranks in self.world.rank_deal.items():
            rows = self.world.vision_deal.get(vision) or [[skill for _, skill in row] for row in VISION_ROWS[vision]]
            self.assertFalse(set(ranks.values()) & {skill for row in rows for skill in row}, vision)

    def test_the_tracker_rebuilds_the_deal_from_slot_data(self) -> None:
        self.assertEqual(json.loads(json.dumps(self.world.fill_slot_data()))["shuffle_mastery_ranks"], 2)
        self.assertEqual(TestTrackerRebuild.rebuilt(self).worlds[1].rank_deal, self.world.rank_deal)

    def test_bartz_keeps_dual_spellblade(self) -> None:
        self.assertEqual(self.world.rank_deal[BARTZ][7], DUAL_SPELLBLADE)


class TestMasteryRanksChaosUnshuffledVisions(TestMasteryRanksChaos, real_defaults=True):
    options = {"shuffle_mastery_ranks": "chaos", "mastery_rank_cutoff": 9, "shuffle_visions": False,
               "include_side_quests": False}
    cutoff, visions = 9, UNSHUFFLED_VISIONS

    def test_bartz_keeps_dual_spellblade(self) -> None:
        self.assertEqual(self.world.rank_deal.get(BARTZ, {7: DUAL_SPELLBLADE})[7], DUAL_SPELLBLADE)


PASSIVES = {skill for skill in VISION_SKILL_NAMES if skill < 10_000}


class TestMixedSkillChaos(RankTestBase, real_defaults=True):
    """Round 212 (idea 28, the user): party skills, awakening skills and rank skills from one pool."""
    options = {"mixed_skill_chaos": True, "shuffle_party_skills": "vanilla", "shuffle_vision_awakening": "off",
               "shuffle_mastery_ranks": "vanilla", "shuffle_visions": True, "shuffle_party_members": True}
    ranks_mixed = True

    def seed_rows(self) -> dict[int, list[list[int]]]:
        visions = {ap_id // 1000 for ap_id in seed_visions(self.world)}
        return {vision: rows for vision, rows in self.world.vision_deal.items() if vision in visions}

    def own_ranks(self, vision: int) -> dict[int, int]:
        """The Vision's rank skills in the seed: the game's, with the dealt ones in their place."""
        return RANK_SKILLS[vision] | self.world.rank_deal.get(vision, {})

    def test_one_option_sets_the_shuffles_to_chaos(self) -> None:
        slot = json.loads(json.dumps(self.world.fill_slot_data()))
        self.assertEqual((slot["shuffle_party_skills"], slot["shuffle_vision_awakening"], slot["shuffle_mastery_ranks"]),
                         (2, 2, 2 if self.ranks_mixed else 0))
        self.assertEqual(bool(self.ranks()), self.ranks_mixed, "the ranks are locations only when the player shuffles them")
        self.assertEqual(bool(self.world.rank_deal), self.ranks_mixed)

    def test_every_skill_is_dealt_as_often_as_the_game_has_it(self) -> None:
        rows, ranks = self.seed_rows(), self.world.rank_deal
        game = ([loc["skill"]["skill"] for loc in chosen_skills(self.world)]
                + [skill for vision in rows for row in VISION_ROWS[vision] for _, skill in row]
                + [RANK_SKILLS[vision][rank] for vision, dealt in ranks.items() for rank in dealt])
        dealt = (list(self.world.skill_deal.values()) + [skill for levels in rows.values() for row in levels for skill in row]
                 + [skill for of_vision in ranks.values() for skill in of_vision.values()])
        self.assertEqual(sorted(dealt), sorted(game))

    def test_members_learn_vision_skills_and_passives(self) -> None:
        party = {s["skill"] for s in PARTY_SKILLS}
        dealt = set(self.world.skill_deal.values())
        self.assertTrue(dealt - party)
        self.assertTrue(dealt & PASSIVES)
        names = {loc.item.name if loc.item else None for loc in self.multiworld.get_locations(self.player)}
        pool = {item.name for item in self.multiworld.itempool} | names
        for key, skill in self.world.skill_deal.items():
            self.assertIn(ITEMS[self.world.dealt_skills[key]["item"]]["name"], pool, skill)

    def test_visions_hold_party_skills(self) -> None:
        own = {skill for levels in VISION_ROWS.values() for row in levels for _, skill in row}
        self.assertTrue({skill for levels in self.seed_rows().values() for row in levels for skill in row} - own)

    def test_no_one_has_a_skill_twice(self) -> None:
        for vision, levels in self.seed_rows().items():
            held = [skill for row in levels for skill in row] + list(self.own_ranks(vision).values())
            self.assertEqual(len(held), len(set(held)), vision)
        for unit in boss_logic.PARTY_MEMBERS:
            held = [skill for key, skill in self.world.skill_deal.items() if key.startswith(f"skill:{unit}:")]
            held += skills_kept(self.world, unit)
            self.assertEqual(len(held), len(set(held)), unit)

    def test_a_signature_move_stays_on_an_awakening(self) -> None:
        signature = set(SIGNATURE_SKILLS)
        self.assertFalse(signature & set(self.world.skill_deal.values()))
        self.assertFalse(signature & {skill for dealt in self.world.rank_deal.values() for skill in dealt.values()})

    def test_every_vision_starts_with_an_active(self) -> None:
        for vision, levels in self.seed_rows().items():
            self.assertTrue(set(levels[0]) - PASSIVES, vision)

    def test_the_pinned_passives_stay(self) -> None:
        for vision, levels in self.seed_rows().items():
            held = {skill for row in levels for skill in row} | set(self.own_ranks(vision).values())
            self.assertLessEqual(PINNED_VISION_SKILLS.get(vision, set()), held, vision)

    def test_the_logic_can_find_whatever_the_skills_do(self) -> None:
        self.assertEqual({cap for cap, sources in self.world.vision_sources.items() if sources},
                         {cap for skills in SKILL_CAPS.values() for cap in skills})

    def test_the_tracker_rebuilds_the_deal_from_slot_data(self) -> None:
        rebuilt = TestTrackerRebuild.rebuilt(self).worlds[1]
        for deal in ("skill_deal", "vision_deal", "rank_deal", "vision_sources", "skills_by_capability"):
            self.assertEqual(getattr(rebuilt, deal), getattr(self.world, deal), deal)


class TestMixedSkillChaosWithoutRanks(TestMixedSkillChaos, real_defaults=True):
    """With the ranks not shuffled they keep the game's skills. Few members and Visions join this seed."""
    options = {"mixed_skill_chaos": True, "shuffle_visions": False, "include_side_quests": False,
               "shuffle_party_members": False, "starting_roster": 3, "party_skill_items": "progressive"}
    ranks_mixed = False

    def test_members_learn_vision_skills_and_passives(self) -> None:
        members = {int(key.split(":")[1]) for key in self.world.skill_deal}
        self.assertEqual(members, set(self.world.starting_party))
        self.assertTrue(PASSIVES.intersection(self.world.skill_deal.values()))

    def test_a_vision_the_seed_cannot_give_keeps_its_own(self) -> None:
        outside = set(VISION_ROWS) - set(self.seed_rows())
        self.assertTrue(outside)
        for vision in outside:
            self.assertEqual(self.world.vision_deal[vision], [[skill for _, skill in row] for row in VISION_ROWS[vision]])

    def test_the_logic_can_find_whatever_the_skills_do(self) -> None:
        dealt = [skill for levels in self.seed_rows().values() for row in levels for skill in row]
        in_members = {cap for skill in self.world.skill_deal.values() for cap in SKILL_CAPS.get(skill, ())}
        self.assertLessEqual(in_members, {cap for skill in dealt for cap in SKILL_CAPS.get(skill, ())})


class TestMasteryRanksOffByDefault(RankTestBase):
    def test_no_ranks(self) -> None:
        self.assertFalse(self.ranks() or self.rank_items() or self.world.rank_deal)


class TestVisionAwakeningOffByDefault(FFResonanceTestBase, real_defaults=True):
    def test_no_awakening_locations_or_items(self) -> None:
        self.assertFalse(awakening_names(self.world))
        pool = {item.name for item in self.multiworld.itempool if item.player == self.player}
        self.assertFalse(pool & item_name_groups["Vision Awakenings"])


def scan_places(*wanted: dict) -> str:
    """The first enemy met in exactly these places."""
    return next(s["name"] for s in SCANS if s["places"] == list(wanted) and not s.get("rare"))


class TestLibrasanity(FFResonanceTestBase):
    options = {"librasanity": True, "starting_continent": "grandshelt"}

    def test_every_scan_is_a_location_with_an_item(self) -> None:
        names = {loc.name for loc in self.multiworld.get_locations(self.player)}
        self.assertLessEqual({s["name"] for s in SCANS}, names)
        self.assertEqual(len(self.multiworld.itempool), len(self.multiworld.get_unfilled_locations(self.player)))

    def test_a_scan_needs_one_place_the_enemy_is_met(self) -> None:
        self.assertTrue(self.can_reach_location(scan_places({"area": "Grandshelt"})))
        pharm = scan_places({"area": "Pharm"})
        self.assertFalse(self.can_reach_location(pharm))
        either = scan_places({"area": "Crystal Tower"}, {"area": "Pharm"})
        self.assertTrue(self.can_reach_location(either), "the start has the airship")
        self.collect_by_name("Pharm Unlock")
        self.assertTrue(self.can_reach_location(pharm))

    def test_a_scan_past_a_boss_needs_the_boss(self) -> None:
        name = scan_places({"after_boss": [9046], "area": "Pharm"})
        self.collect_by_name("Pharm Unlock")
        self.assertFalse(self.can_reach_location(name))
        self.collect_all_but([])
        self.assertTrue(self.can_reach_location(name))

    def test_a_rare_enemy_holds_filler(self) -> None:
        rare = [s["name"] for s in SCANS if s.get("rare")]
        self.assertTrue(rare)
        for name in rare:
            self.assertEqual(self.multiworld.get_location(name, self.player).progress_type, LocationProgressType.EXCLUDED)

    def test_the_new_filler_has_mrp_and_no_magicite(self) -> None:
        """The user, round 225: no more Magicite than the seed and extra_magicite give."""
        pool = [item.name for item in self.multiworld.itempool]
        self.assertTrue(set(FILLER_ITEMS["mrp"]) & set(pool))
        vanilla = [ITEMS[loc["vanilla"]]["name"] for loc in BASE]
        magicite = {ITEMS[ap_id]["name"] for ap_id in MAGICITE_ITEMS}
        self.assertEqual(sum(name in magicite for name in pool),
                         sum(name in magicite for name in vanilla) + self.world.options.extra_magicite.value)

    def test_no_libra_item_when_everyone_has_it(self) -> None:
        self.assertNotIn(LIBRA_ITEM, [item.code for item in self.multiworld.itempool])

    def test_slot_data(self) -> None:
        slot_data = self.world.fill_slot_data()
        self.assertEqual((slot_data["librasanity"], slot_data["librasanity_libra"], slot_data["enemies_scanned"]), (1, 0, False))


class TestLibrasanityItem(FFResonanceTestBase):
    options = {"librasanity": True, "librasanity_libra": "item", "starting_continent": "grandshelt",
               "start_with_enemies_scanned": True}

    def test_scans_wait_for_libra(self) -> None:
        name = scan_places({"area": "Grandshelt"})
        self.assertEqual([item.code for item in self.multiworld.itempool].count(LIBRA_ITEM), 1)
        self.assertFalse(self.can_reach_location(name))
        self.collect_by_name("Libra")
        self.assertTrue(self.can_reach_location(name))

    def test_no_scan_holds_its_own_libra(self) -> None:
        libra = self.world.create_item("Libra")
        for scan in SCANS:
            self.assertFalse(self.multiworld.get_location(scan["name"], self.player).item_rule(libra), scan["name"])

    def test_enemies_do_not_start_scanned(self) -> None:
        """The game would count every scan as done."""
        self.assertFalse(self.world.fill_slot_data()["enemies_scanned"])


class LibraItemTestBase(FFResonanceTestBase):
    """Round 227 (the user): in item mode the Libra item is the seed's only Libra."""
    base = {"librasanity": True, "librasanity_libra": "item", "starting_continent": "grandshelt"}

    def assert_one_libra(self) -> None:
        pool = [item for item in self.multiworld.itempool if item.player == self.player]
        self.assertEqual([item.name for item in pool if "Libra" in item.name], ["Libra"])
        self.assertEqual(len(pool), len(self.multiworld.get_unfilled_locations(self.player)))
        dealt = list(self.world.skill_deal.values())
        dealt += [skill for vision in seed_visions(self.world) for row in self.world.vision_deal.get(vision // 1000, []) for skill in row]
        dealt += [skill for ranks in self.world.rank_deal.values() for skill in ranks.values()]
        self.assertNotIn(LIBRA, dealt)


class TestLibraItemWithSkills(LibraItemTestBase):
    options = LibraItemTestBase.base | {"shuffle_party_skills": "vanilla"}

    def test_it_takes_nichols_place(self) -> None:
        self.assert_one_libra()
        level_2 = next(s["location"] for s in PARTY_SKILLS if s["skill"] == LIBRA)
        self.assertIsNone(self.multiworld.get_location(level_2, self.player).item, "his level is still a check")


class TestLibraItemWithProgressiveSkills(LibraItemTestBase):
    options = LibraItemTestBase.base | {"shuffle_party_skills": "vanilla", "party_skill_items": "progressive"}

    def test_nichol_has_a_copy_for_each_skill_but_libra(self) -> None:
        self.assert_one_libra()
        nichol = [s for s in PARTY_SKILLS if s["unit"] == 1005 and "key" in s and s["level"] <= SKILL_CUTOFF]
        copies = [item.name for item in self.multiworld.itempool].count("Progressive Nichol Skill")
        self.assertEqual(copies, len(nichol) - 1)
        self.assertEqual(max(s["order"] for s in self.world.party_skills if s["unit"] == 1005 and s.get("order") and s["level"] <= SKILL_CUTOFF),
                         copies, "his last skill needs every copy and no more")

    def test_the_tracker_has_the_same_skills(self) -> None:
        rebuilt = TestTrackerRebuild.rebuilt(self).worlds[1]
        self.assertEqual(rebuilt.party_skills, self.world.party_skills)
        self.assertEqual(rebuilt.skills_by_capability, self.world.skills_by_capability)


class TestLibraItemWithChaos(LibraItemTestBase):
    options = LibraItemTestBase.base | {"shuffle_party_skills": "chaos", "shuffle_vision_awakening": "chaos",
                                        "shuffle_mastery_ranks": "chaos", "party_skill_items": "progressive"}

    def test_another_skill_is_dealt_for_each_libra(self) -> None:
        self.assert_one_libra()
        self.assertEqual(len(self.world.skill_deal), len(chosen_skills(self.world)), "no slot is left empty")
        for vision, levels in VISION_ROWS.items():
            self.assertEqual([len(row) for row in self.world.vision_deal[vision]], [len(row) for row in levels])

    def test_the_tracker_rebuilds_the_deal(self) -> None:
        rebuilt = TestTrackerRebuild.rebuilt(self).worlds[1]
        for deal in ("skill_deal", "vision_deal", "party_skills"):
            self.assertEqual(getattr(rebuilt, deal), getattr(self.world, deal), deal)


class TestLibraItemWithMixedChaos(LibraItemTestBase):
    options = LibraItemTestBase.base | {"mixed_skill_chaos": True, "shuffle_mastery_ranks": "vanilla"}

    def test_another_skill_is_dealt_for_each_libra(self) -> None:
        self.assert_one_libra()
        copies = collections.Counter(self.world.skill_deal.values())
        copies.update(skill for levels in self.world.vision_deal.values() for row in levels for skill in row)
        self.assertLessEqual(max(copies[skill] for skill in SIGNATURE_SKILLS), 1)


class TestLibraItemWithNicholAlone(LibraItemTestBase):
    """He can hold no skill twice, so the one in Libra's place is another member's."""
    options = LibraItemTestBase.base | {"shuffle_party_skills": "chaos", "shuffle_party_members": False,
                                        "starting_roster": 1, "starting_character_1": "nichol"}

    def test_he_learns_another_members_skill(self) -> None:
        self.assert_one_libra()
        own = {s["skill"] for s in PARTY_SKILLS if s["unit"] == 1005}
        self.assertEqual(len(set(self.world.skill_deal.values()) - own), 1)


class TestLibrasanityVanilla(FFResonanceTestBase):
    options = {"librasanity": True, "librasanity_libra": "vanilla", "starting_continent": "grandshelt",
               "starting_character_1": "rain", "starting_character_2": "lasswell"}

    def test_nichol_or_a_vision_has_libra(self) -> None:
        name = scan_places({"area": "Grandshelt"})
        for who in ("Nichol", "Leah", "Cloud"):
            state = CollectionState(self.multiworld)
            self.assertFalse(state.can_reach_location(name, self.player))
            state.collect(self.world.create_item(who), True)
            self.assertTrue(state.can_reach_location(name, self.player), who)


class TestLibrasanityVanillaShuffled(FFResonanceTestBase):
    options = {**TestLibrasanityVanilla.options, "shuffle_party_skills": "vanilla"}

    def test_nichol_needs_his_libra_item(self) -> None:
        name = scan_places({"area": "Grandshelt"})
        self.collect(self.world.create_item("Nichol"))
        self.assertFalse(self.can_reach_location(name))
        self.collect(self.world.create_item("Nichol: Libra"))
        self.assertTrue(self.can_reach_location(name))


class TestLibrasanityNobodyHasLibra(FFResonanceTestBase):
    """A deal can leave Libra to Visions the seed does not have; everyone starts with it then."""
    options = {"librasanity": True, "librasanity_libra": "vanilla", "shuffle_visions": False,
               "shuffle_party_members": False, "starting_character_1": "rain", "starting_character_2": "lasswell",
               "shuffle_vision_awakening": "chaos", "starting_continent": "grandshelt"}

    def test_scans_can_be_done(self) -> None:
        held = locations.seed_visions(self.world)
        everyone = self.world.options.librasanity_libra.value == 0
        self.assertEqual(everyone, not boss_logic.libra_sources(self.world, held))
        self.assertBeatable(True) if everyone else self.assertTrue(boss_logic.libra_sources(self.world, held))


class TestLibrasanityOnFoot(FFResonanceTestBase):
    options = {"librasanity": True, "start_with_airship": False, "starting_continent": "dirnado"}

    def test_dirnado_past_liquid_thunder(self) -> None:
        near = scan_places({"area": "Dirnado"})
        past = scan_places({"area": "Dirnado", "past_boss": LIQUID_THUNDER})
        self.assertTrue(self.can_reach_location(near))
        self.assertFalse(self.can_reach_location(past))
        self.collect_by_name("Airship")
        self.assertTrue(self.can_reach_location(past))


class TestLibrasanityRareScans(FFResonanceTestBase):
    options = {"librasanity": True, "exclude_rare_scans": False, "excluded_regions": ["Kolobos"]}

    def test_a_rare_enemy_can_hold_anything(self) -> None:
        """The user, round 229: some players like the hunt. An excluded region still holds only filler."""
        rare = [s for s in SCANS if s.get("rare")]
        for scan in rare:
            in_kolobos = {place["area"] for place in scan["places"]} == {"Kolobos"}
            want = LocationProgressType.EXCLUDED if in_kolobos else LocationProgressType.DEFAULT
            self.assertEqual(self.multiworld.get_location(scan["name"], self.player).progress_type, want, scan["name"])
        self.assertIn({"area": "Kolobos"}, [place for scan in rare for place in scan["places"]])


def pool_kinds(world_test) -> collections.Counter:
    return collections.Counter(item.classification for item in world_test.multiworld.itempool)


class TestTraps(FFResonanceTestBase):
    TRAP_CHANCE = 40
    options = {"librasanity": True, "trap_chance": TRAP_CHANCE,
               "trap_weights": {"Sleep Trap": 0, "Slow Trap": 90, "Poison Trap": 10}}

    def test_the_share_of_the_filler_is_traps(self) -> None:
        kinds = pool_kinds(self)
        traps, filler = kinds[ItemClassification.trap], kinds[ItemClassification.filler]
        self.assertEqual(traps, round((traps + filler) * self.TRAP_CHANCE / 100))
        self.assertEqual(len(self.multiworld.itempool), len(self.multiworld.get_unfilled_locations(self.player)))

    def test_the_weights_pick_the_traps(self) -> None:
        """A trap at 0, or not listed, is left out."""
        traps = collections.Counter(item.name for item in self.multiworld.itempool
                                    if item.classification == ItemClassification.trap)
        self.assertEqual(set(traps), {"Slow Trap", "Poison Trap"})
        self.assertGreater(traps["Slow Trap"], traps["Poison Trap"])


class TestTrapsEverywhere(FFResonanceTestBase):
    options = {"trap_chance": 100, "excluded_regions": ["Pharm"]}

    def test_no_filler_is_left_and_the_seed_fills(self) -> None:
        self.assertEqual(pool_kinds(self)[ItemClassification.filler], 0)


class TestNoTraps(FFResonanceTestBase):
    options = {"librasanity": True, "trap_chance": 0}

    def test_a_weight_for_each_trap(self) -> None:
        self.assertEqual(set(self.world.options.trap_weights.value), item_name_groups["Traps"])

    def test_zero_means_none(self) -> None:
        self.assertEqual(pool_kinds(self)[ItemClassification.trap], 0)


class TestTrapsAllAtZero(FFResonanceTestBase):
    options = {"trap_chance": 50, "trap_weights": {}}

    def test_no_traps_and_the_filler_stays(self) -> None:
        kinds = pool_kinds(self)
        self.assertEqual(kinds[ItemClassification.trap], 0)
        self.assertGreater(kinds[ItemClassification.filler], 0)


class TestLibrasanityExcludedRegion(FFResonanceTestBase):
    options = {"librasanity": True, "excluded_regions": ["Pharm"]}

    def test_only_an_enemy_met_nowhere_else_holds_filler(self) -> None:
        kind = lambda name: self.multiworld.get_location(name, self.player).progress_type
        self.assertEqual(kind(scan_places({"area": "Pharm"})), LocationProgressType.EXCLUDED)
        self.assertEqual(kind(scan_places({"area": "Crystal Tower"}, {"area": "Pharm"})), LocationProgressType.DEFAULT)

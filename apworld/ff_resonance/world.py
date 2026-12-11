from collections.abc import Mapping
from typing import Any, ClassVar

import settings
from BaseClasses import Tutorial
from worlds.AutoWorld import WebWorld, World

from . import items, locations
from . import options as ffr_options
from .version import world_build

# The bridge protocol between the client and the in-game mod. The client refuses a mod that
# reports an older one.
MOD_PROTOCOL = 2

# The mod protocol that reports party wipes and applies received DeathLinks (see docs/deathlink_bridge.md).
# A mod that reports an older protocol in its `hello` line gets a warning from the client when
# death_link is on; the rest of the bridge is unchanged.
DEATH_LINK_PROTOCOL = 3

ALL_PARTY_MEMBERS = [1001, 1002, 1003, 1004, 1005, 1006, 1007, 1008]

# The options the logic reads, sent in slot data so a tracker can build the same world again.
SLOT_OPTIONS = ("tablet_shards_required", "include_shinies", "include_crystals", "include_tablet_shards",
                "include_bosses", "start_with_chocobo", "start_with_airship", "shuffle_party_members",
                "shuffle_visions", "shuffle_key_items", "shuffle_summons", "include_radar_treasures",
                "include_side_quests", "hide_quest_rewards", "include_aileens_forge", "arena_ranks",
                "include_chamber_of_arms", "include_merchant_ships", "shopsanity", "restock_shop")


class FFResonanceSettings(settings.Group):
    class ModFolder(settings.UserFolderPath):
        """
        The FFRArchipelago mod's folder inside the game's UE4SS Mods folder. The client and the
        mod talk through text files in it.
        """
        description = "FFRArchipelago mod folder"

    mod_folder: ModFolder = ModFolder(
        "C:/Program Files (x86)/Steam/steamapps/common/FINAL FANTASY RESONANCE/FFRS/Binaries/Win64/ue4ss/Mods/FFRArchipelago"
    )


class FFResonanceWebWorld(WebWorld):
    theme = "ocean"
    tutorials = [
        Tutorial(
            "Multiworld Setup Guide",
            "Setting up Final Fantasy Resonance for Archipelago.",
            "English",
            "setup_en.md",
            "setup/en",
            ["wrjones104"],
        )
    ]
    option_groups = ffr_options.option_groups


class FFResonanceWorld(World):
    """
    Final Fantasy Resonance, played with a UE4SS mod that grants received items in game and
    reports opened chests and picked-up shinies. A seed starts in the open world with one
    continent to land on; Unlock items open the others. Chests that hold consumables, equipment
    or gil are shuffled, and party members, visions and key items can be added to the pool.
    """

    game = items.GAME
    web = FFResonanceWebWorld()
    options_dataclass = ffr_options.FFResonanceOptions
    options: ffr_options.FFResonanceOptions
    settings: ClassVar[FFResonanceSettings]
    settings_key = "ff_resonance_options"

    # Universal Tracker rebuilds the world from slot_data alone rather than the player yaml.
    ut_can_gen_without_yaml = True

    item_name_to_id = items.ITEM_NAME_TO_ID
    location_name_to_id = locations.LOCATION_NAME_TO_ID
    item_name_groups = items.item_name_groups
    location_name_groups = locations.location_name_groups

    def __init__(self, multiworld, player):
        super().__init__(multiworld, player)
        self.vanilla_items: list[int] = []
        self.extra_items: list[int] = []      # items a location adds to the pool beyond its own
        self.shop_prices: dict[str, int] = {}  # shop location key -> its price in gil (shopsanity)
        self.starting_party: list[int] = []
        self.starting_continent = ""
        self.final_boss_characters = 0
        self.final_boss_visions = 0
        self.final_boss_fragments = 0

    @staticmethod
    def interpret_slot_data(slot_data: dict[str, Any]) -> dict[str, Any]:
        return slot_data

    def generate_early(self) -> None:
        tracked = getattr(self.multiworld, "re_gen_passthrough", {}).get(self.game)
        if tracked:
            self.take_slot_data(tracked)
            return
        if self.options.goal.value == ffr_options.Goal.option_tablet_shards:
            self.options.include_tablet_shards.value = 1      # the goal's items must be in the pool
        if not self.options.shuffle_visions:
            self.options.include_crystals.value = 1           # the sanctums hold their own visions
        self.starting_continent = self.options.starting_continent.current_key.capitalize()
        picks = [self.options.starting_character_1, self.options.starting_character_2,
                 self.options.starting_character_3, self.options.starting_character_4]
        for pick in picks[:self.options.starting_roster.value]:
            unit = pick.value
            if unit in self.starting_party:      # a repeat becomes someone not chosen yet
                unit = self.random.choice([u for u in ALL_PARTY_MEMBERS if u not in self.starting_party and
                                           u not in [p.value for p in picks[:self.options.starting_roster.value]]])
                pick.value = unit
            self.starting_party.append(unit)
        # Crystal Tower final boss lock (story goal only; shard goal does not require the last fight).
        # Counts exceeding the available pool are clamped down to what exists.
        if self.options.goal.value == ffr_options.Goal.option_final_boss:
            most_characters = len(ALL_PARTY_MEMBERS) if self.options.shuffle_party_members else len(self.starting_party)
            most_visions = len(items.item_name_groups["Visions"]) if self.options.shuffle_visions else (
                len(items.STARTER_VISIONS) + (len(locations.CRYSTALS) if self.options.include_crystals else 0)
                + (len(locations.QUEST_VISIONS) if self.options.include_side_quests else 0))
            self.final_boss_characters = min(self.options.final_boss_characters.value, most_characters)
            self.final_boss_visions = min(self.options.final_boss_visions.value, most_visions)
            if self.options.include_bosses:
                fragments = len(locations.chosen_bosses(self))
                self.final_boss_fragments = min(self.options.final_boss_fragments.value, fragments)
        # Round 163 (the user's Discord group): a slot's price comes from the yaml's range, as a
        # later continent's 50,000 gil slots were out of reach at 400 gil a battle.
        if self.options.shopsanity:
            low, high = sorted((self.options.shop_price_min.value, self.options.shop_price_max.value))
            self.shop_prices = {slot["key"]: round(self.random.randint(low, high), -1) for slot in locations.SHOPS}

    def take_slot_data(self, slot_data: Mapping[str, Any]) -> None:
        """A tracker's rebuild: the seed's own rolls and options, from its slot data. A key an older
        seed does not send keeps the option's default."""
        for name in SLOT_OPTIONS:
            if name in slot_data:
                getattr(self.options, name).value = slot_data[name]
        self.options.goal.value = ffr_options.Goal.from_any(slot_data["goal"]).value
        self.starting_continent = slot_data["starting_continent"]
        self.starting_party = list(slot_data["starting_party"])
        self.final_boss_characters = slot_data["final_boss_characters"]
        self.final_boss_visions = slot_data["final_boss_visions"]
        self.final_boss_fragments = slot_data["final_boss_fragments"]

    def create_regions(self) -> None:
        locations.create_regions_and_locations(self)

    def create_items(self) -> None:
        items.create_all_items(self)

    def create_item(self, name: str) -> items.FFResonanceItem:
        return items.create_item(self, name)

    def get_filler_item_name(self) -> str:
        return items.get_filler_item_name(self)

    def fill_slot_data(self) -> Mapping[str, Any]:
        return {
            **self.options.as_dict(*SLOT_OPTIONS),
            "goal": self.options.goal.current_key,
            "espers": bool(self.options.include_bosses),
            # Round 143: tells the client that a seed's espers are items (older seeds' are not).
            "esper_items": bool(self.options.shuffle_summons),
            "mod_protocol": MOD_PROTOCOL,
            "death_link": bool(self.options.death_link),
            "death_link_protocol": DEATH_LINK_PROTOCOL,
            "world_build": world_build(),
            "open_world": True,
            "npc_gifts": True,       # round 97: the NPC gifts are locations, always
            "quest_second_rewards": True,   # round 98: a quest's second reward is a location of its own
            "adamantite_chests": True,      # round 133: the Adamantite chests are locations
            "starting_party": self.starting_party,
            "final_boss_characters": self.final_boss_characters,
            "final_boss_visions": self.final_boss_visions,
            "final_boss_fragments": self.final_boss_fragments,
            "starting_continent": self.starting_continent,
            "starting_gil": self.options.starting_gil.value,
            "shop_prices": self.shop_prices,
        }

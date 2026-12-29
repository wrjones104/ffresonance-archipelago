from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from BaseClasses import Item, ItemClassification, LocationProgressType
from Options import OptionError

from . import boss_logic
from .data import (ADAMANTITE_ITEM, AIRSHIP_ITEM, BOSSES, CAPABILITIES, CHOCOBO_ITEM, CONTINENT_UNLOCKS, ESPER_ITEMS,
                   FILLER_VALUE, FORGE, FRAGMENT_ITEM, GAIA_HAMMER_ITEM, ITEMS, LIBRA_ITEM, MAGICITE_ITEMS, PARTY_SKILLS, POOL_ADDITIONS,
                   PROGRESSION, RADAR_ITEM, RADAR_PARTS, SKILL_CAPS, UNIT_ITEM_BASE)

if TYPE_CHECKING:
    from .world import FFResonanceWorld

GAME = "Final Fantasy Resonance"
FRAGMENT_NAME = ITEMS[FRAGMENT_ITEM]["name"]

ITEM_NAME_TO_ID: dict[str, int] = {info["name"]: ap_id for ap_id, info in ITEMS.items()}

# Continent unlocks are what the logic reads. Party members, visions and key items are marked
# progression too so future logic changes do not alter item IDs or classes.
# Equipment is useful, so hints and fill treat it as worth something. Round 74: Magicite awakens
# Visions, and boss logic counts it (boss_logic.awakening). There are many copies, so it skips
# balancing. Tablet Shards too: Oblivion Palace's chests and the shard goal count them. Round 75:
# every shard is progression from create_item, as Universal Tracker makes its items that way and
# counted none of the shards when only the pool's copies were marked.
CLASSIFICATIONS = {
    "consumable": ItemClassification.filler,
    "equipment": ItemClassification.useful,
    "magicite": ItemClassification.progression_skip_balancing,
    "shard": ItemClassification.progression_skip_balancing,
    "gil": ItemClassification.filler,
    "party": ItemClassification.progression,
    "vision": ItemClassification.progression,
    "key": ItemClassification.progression,
    "continent": ItemClassification.progression,
    "fragment": ItemClassification.progression,
    "vehicle": ItemClassification.progression,
    "radar": ItemClassification.progression,
    # Round 143: no logic reads a summon yet.
    "esper": ItemClassification.useful,
    # Idea 28 (round 189): a skill the boss logic counts (and every progressive skill), and the rest.
    "skill": ItemClassification.progression,
    "minor_skill": ItemClassification.useful,
    # Round 198: an awakening whose rows hold something the boss logic counts, and the rest.
    "awakening": ItemClassification.progression,
    "minor_awakening": ItemClassification.useful,
    # Round 206: no logic reads a Mastery Rank's skill.
    "mastery": ItemClassification.useful,
    # Round 226 (idea 30): Libra for everyone, and MRP for each worn Vision.
    "libra": ItemClassification.progression,
    "mrp": ItemClassification.filler,
    # Round 230 (idea 20): an enemy casts it on the party in the next battle.
    "trap": ItemClassification.trap,
}

item_name_groups: dict[str, set[str]] = {
    "Consumables": {i["name"] for i in ITEMS.values() if i["category"] == "consumable"},
    "Equipment": {i["name"] for i in ITEMS.values() if i["category"] == "equipment"},
    "Gil": {i["name"] for i in ITEMS.values() if i["category"] == "gil"},
    "MRP": {i["name"] for i in ITEMS.values() if i["category"] == "mrp"},
    "Traps": {i["name"] for i in ITEMS.values() if i["category"] == "trap"},
    "Party Members": {i["name"] for i in ITEMS.values() if i["category"] == "party"},
    "Visions": {i["name"] for i in ITEMS.values() if i["category"] == "vision"},
    "Key Items": {i["name"] for i in ITEMS.values() if i["category"] == "key"},
    "Continent Unlocks": {i["name"] for i in ITEMS.values() if i["category"] == "continent"},
    "Esper Summons": {i["name"] for i in ITEMS.values() if i["category"] == "esper"},
    "Party Skills": {i["name"] for i in ITEMS.values() if i["category"] in ("skill", "minor_skill")},
    "Vision Awakenings": {i["name"] for i in ITEMS.values() if i["category"] in ("awakening", "minor_awakening")},
    "Mastery Ranks": {i["name"] for i in ITEMS.values() if i["category"] == "mastery"},
}

FILLER_CATEGORIES = {"consumable", "gil", "mrp"}
# Round 226 (the user): what made filler is, and how often. No Magicite: more of it would take away
# the choice of what to spend it on. Gil goes further with shopsanity.
FILLER_SHARES = {"gil": 40, "consumable": 40, "mrp": 20}
FILLER_SHARES_SHOPSANITY = {"gil": 50, "consumable": 30, "mrp": 20}
FILLER_ITEMS = {
    "gil": {"500 Gil": 1, "1000 Gil": 3, "1500 Gil": 3, "2500 Gil": 2, "5000 Gil": 1},
    "consumable": {"Hi-Potion x2": 4, "X-Potion": 3, "Mist Hi-Potion": 3, "Ether x2": 4, "Turbo Ether": 3, "Mist Ether": 2,
                   "Phoenix Down x3": 3, "Phoenix Pinion": 2, "Remedy": 3, "Tent x2": 3, "Smoke Bomb x5": 1,
                   "Healing Spring": 1, "Elixir": 1},
    "mrp": {"50 MRP": 5, "150 MRP": 3, "400 MRP": 1},
}
STARTER_VISIONS = (13024001, 13045001)      # Tronn and Leah (Mitra story C01_014_03)
# Round 104: the visions that cast Cure or Esuna unawakened (data/game/capabilities.tsv).
HEALING_VISIONS = sorted({ap_id for capability in ("heal", "cleanse")
                          for ap_id, needed in CAPABILITIES[capability]["vision"].items() if needed == 0})


class FFResonanceItem(Item):
    game = GAME


POOL_GEAR = set(boss_logic.GEAR_ITEMS.values())

# Round 135: a Chamber of Arms pedestal needs its base weapon, so with the option on that weapon is
# progression.
ARMS_WEAPONS = {b["weapon"] for b in BOSSES if "weapon" in b}


def create_item(world: FFResonanceWorld, name: str) -> FFResonanceItem:
    ap_id = ITEM_NAME_TO_ID[name]
    if ap_id in ARMS_WEAPONS and world.options.include_chamber_of_arms:
        return FFResonanceItem(name, ItemClassification.progression, ap_id, world.player)
    if name in POOL_GEAR and boss_logic.gear_from_pool(world):
        return FFResonanceItem(name, ItemClassification.progression, ap_id, world.player)
    if ITEMS[ap_id]["kind"] == "awaken" and world.vision_deal:
        # Round 201 (chaos): an awakening item is progression when the levels it switches on hold a
        # dealt skill the boss logic counts.
        vision, level = divmod(ITEMS[ap_id]["game_id"], 10)
        rows = world.vision_deal[vision]
        counted = any(SKILL_CAPS.get(skill) for row in (rows[1:] if level == 0 else rows[level:level + 1])
                      for skill in row)
        return FFResonanceItem(name, ItemClassification.progression if counted else ItemClassification.useful,
                               ap_id, world.player)
    return FFResonanceItem(name, CLASSIFICATIONS[ITEMS[ap_id]["category"]], ap_id, world.player)


def progression_ids(world: FFResonanceWorld) -> list[int]:
    """
    The progression items the options put in the pool, one of each: every continent's unlock but
    the starting continent's, every party member but those the player starts with, and the
    Chocobo and the Airship when the player does not start with them.
    """
    start = world.starting_continent
    chosen = [ap_id for name, ap_id in CONTINENT_UNLOCKS.items() if name != start]
    if world.options.shuffle_party_members:
        starters = {UNIT_ITEM_BASE + unit for unit in world.starting_party}
        chosen += [ap_id for ap_id in PROGRESSION["party"] if ap_id not in starters]
    if world.options.shuffle_visions:
        chosen += PROGRESSION["vision"]
    if world.options.shuffle_key_items:
        chosen += PROGRESSION["key"]
    if not world.options.start_with_chocobo:
        chosen.append(CHOCOBO_ITEM)
    if not world.options.start_with_airship:
        chosen.append(AIRSHIP_ITEM)
    # Round 136 (the user): Titan's rock needs the Gaia Hammer, which only the Arena gives in the game.
    if world.options.include_bosses:
        chosen.append(GAIA_HAMMER_ITEM)
    # Three Progressive Radars replace individual radar parts when radar treasures are included.
    if world.options.include_radar_treasures:
        chosen = [ap_id for ap_id in chosen if ap_id not in RADAR_PARTS] + [RADAR_ITEM] * 3
    return chosen


def additions(world: FFResonanceWorld) -> list[int]:
    """Items no location holds: the gear of data/pool_additions.tsv, then extra_magicite split
    evenly over the three tiers, lowest first. The pool drops them from the end when short."""
    count = world.options.extra_magicite.value
    tiers = len(MAGICITE_ITEMS)
    magicite = [ap_id for tier, ap_id in enumerate(MAGICITE_ITEMS)
                for _ in range(count // tiers + (tier < count % tiers))]
    return list(POOL_ADDITIONS) + magicite


def create_all_items(world: FFResonanceWorld) -> None:
    """
    One item per location. Each location's own vanilla content goes into the pool, then each
    progression item takes the place of one filler item (a consumable or gil), picked at random.
    Then each addition takes the place of the cheapest filler left.
    """
    pool_ids = list(world.vanilla_items)
    # Round 97: a progression item a chosen location holds (a lab key card on its own spot) is in
    # the pool already.
    held = set(pool_ids)
    extra = [ap_id for ap_id in progression_ids(world) if ap_id not in held] + list(world.extra_items)
    # Round 143 (the user): with shuffle_summons on, all nine summons are items.
    if world.options.shuffle_summons:
        extra += ESPER_ITEMS
    # Round 133 (the user): with party skills shuffled, Lid's Mechabo quest skills are items too.
    if boss_logic.skills_shuffled(world) and (world.options.shuffle_party_members or 1004 in world.starting_party):
        extra += [s["item"] for s in PARTY_SKILLS if s["source"] == "quest"]
    # With party skills shuffled in the vanilla way it is in place of Nichol's (locations.take_libra_out).
    if boss_logic.libra_is_item(world) and LIBRA_ITEM not in held:
        extra.append(LIBRA_ITEM)
    # Round 198: each Vision's awakenings take one Magicite of each tier, so with awakening shuffled
    # the pool has at least one of each tier per Vision (locations.awakening_rule).
    for ap_id in MAGICITE_ITEMS:
        extra += [ap_id] * max(0, len(world.awakening_order) - (pool_ids + extra).count(ap_id))
    filler_at = [i for i, ap_id in enumerate(pool_ids) if ITEMS[ap_id]["category"] in FILLER_CATEGORIES]
    if len(extra) > len(filler_at):
        raise OptionError(f"{world.player_name}: {len(extra)} items to add, but only {len(filler_at)} "
                          f"filler items to replace. Turn off a shuffle option.")
    taken = set(world.random.sample(filler_at, len(extra)))
    # Round 104: the random tiebreak keeps the same Potion from always going first.
    cheapest = sorted((i for i in filler_at if i not in taken),
                      key=lambda i: (FILLER_VALUE[pool_ids[i]], world.random.random()))
    # Excluded locations (the Oblivion Palace's, excluded_regions, the yaml's exclude_locations) take
    # filler only, so that much filler stays.
    excluded = {loc.name for loc in world.get_locations() if loc.progress_type == LocationProgressType.EXCLUDED}
    excluded |= world.options.exclude_locations.value & {loc.name for loc in world.get_locations()}
    room = max(0, len(cheapest) - len(excluded))
    added = additions(world)
    if len(added) > room:
        logging.warning(f"{world.player_name}: {len(added) - room} of {len(added)} added items left out: "
                        f"{len(cheapest)} filler items are left, and {len(excluded)} excluded locations need filler.")
        added = added[:room]
    taken.update(cheapest[:len(added)])
    pool_ids = [ap_id for i, ap_id in enumerate(pool_ids) if i not in taken]
    # Round 105: the forge's locations hold the Adamantite its weapons cost, one each, less the copies
    # in the pool already (the key item's). The rest of its locations get filler, below.
    forged = []
    if world.options.include_aileens_forge:
        forged = [ADAMANTITE_ITEM] * max(0, len(FORGE) - (pool_ids + extra).count(ADAMANTITE_ITEM))
    pool = [create_item(world, ITEMS[ap_id]["name"]) for ap_id in pool_ids + extra + added + forged]
    unfilled = len(world.multiworld.get_unfilled_locations(world.player))
    pool += [world.create_filler() for _ in range(unfilled - len(pool))]
    set_traps(world, pool)
    world.multiworld.itempool += pool
    # The starting continent's unlock is handed over at the start, through the normal item path.
    world.multiworld.push_precollected(create_item(world, ITEMS[CONTINENT_UNLOCKS[world.starting_continent]]["name"]))
    if not world.options.shuffle_visions:
        for ap_id in STARTER_VISIONS:
            world.multiworld.push_precollected(create_item(world, ITEMS[ap_id]["name"]))
    if world.options.early_healing_vision:
        healers = early_healers(world)
        if healers:
            name, copies = world.random.choice(healers)
            world.multiworld.local_early_items[world.player][name] = copies


def set_traps(world: FFResonanceWorld, pool: list[FFResonanceItem]) -> None:
    """trap_chance: that share of the pool's filler items become traps, dealt by trap_weights."""
    chance = world.options.trap_chance.value
    if not chance:
        return
    weights = world.options.trap_weights.value
    if not sum(weights.values()):
        logging.warning(f"{world.player_name}: trap_chance is {chance}, but every trap in trap_weights is 0. No traps.")
        return
    filler_at = [i for i, item in enumerate(pool) if item.classification == ItemClassification.filler]
    trapped = world.random.sample(filler_at, round(len(filler_at) * chance / 100))
    names = world.random.choices(list(weights), weights=weights.values(), k=len(trapped))
    for i, name in zip(trapped, names):
        pool[i] = create_item(world, name)


def early_healers(world: FFResonanceWorld) -> list[tuple[str, int]]:
    """What early_healing_vision may place early, and how many copies: a healing Vision with visions
    shuffled, and with party skills shuffled a starting member's healing skill (round 189, the user).
    A progressive skill needs as many copies as its place in the member's order, so only each starting
    member's first healing skill counts then."""
    healers = ([(ITEMS[ap_id]["name"], 1) for ap_id in boss_logic.healing_visions(world)]
               if world.options.shuffle_visions else [])
    first: set[int] = set()
    for skill in world.party_skills:
        if (skill["unit"] not in world.starting_party or not boss_logic.skill_shuffled(world, skill)
                or "item" not in skill or not {"heal", "cleanse"} & set(skill["caps"])):
            continue
        if not boss_logic.progressive_skills(world) or "order" not in skill:
            healers.append((ITEMS[skill["item"]]["name"], 1))
        elif skill["unit"] not in first:
            first.add(skill["unit"])
            healers.append((ITEMS[boss_logic.skill_item(world, skill)]["name"], skill["order"]))
    return healers


def get_filler_item_name(world: FFResonanceWorld) -> str:
    shares = FILLER_SHARES_SHOPSANITY if world.options.shopsanity else FILLER_SHARES
    kind = world.random.choices(list(shares), weights=shares.values())[0]
    return world.random.choices(list(FILLER_ITEMS[kind]), weights=FILLER_ITEMS[kind].values())[0]

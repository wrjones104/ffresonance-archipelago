from __future__ import annotations

from typing import TYPE_CHECKING, Iterable

from BaseClasses import ItemClassification, Location, LocationProgressType, Region
from Options import OptionError

from .data import (ADAMANTITE_ITEM, AIRSHIP_AREA, AIRSHIP_ITEM, AWAKENINGS, BOSSES, CHESTS, CONTINENT_UNLOCKS, FORGE, FRAGMENTS,
                   GAIA_HAMMER_ITEM, GIFTS, PARTY_SKILLS, RADAR, RADAR_ITEM, SHIPS, ARENA_BATTLES, SHOPS, SUMMONS,
                   RADAR_PART_CHESTS, CRYSTALS, FINAL_AREA, ITEMS, LIBRA, LIBRA_ITEM, MAGICITE_ITEMS, MASTERY_RANKS, OPEN_AREA,
                   PROGRESSION, RANK_SKILLS, SCANS, SHINIES, SIDE_QUESTS, SIGNATURE_SKILLS, SKILL_CAPS, TABLET_SHINIES,
                   UNIT_ITEM_BASE, VISION_ROWS, VISION_SKILL_NAMES)
from .boss_logic import (PARTY_MEMBERS, TIER_NEEDS, awakening_item, awakening_shuffled, boss_rule, has_airship,
                         can_scan, chaos_skills, libra_is_item, party_in_hand, ranks_shuffled, reaches_continents, skill_item, skill_shuffled, skills_by_capability,
                         skills_shuffled, vision_sources)

# Each Arena rank's location, by the fight it is keyed to: its rank.
ARENA_RANK = {int(b["key"].split(":")[1]): b["arena"] for b in BOSSES if b["kind"] == "arena"}
from .items import FRAGMENT_NAME, GAME, STARTER_VISIONS, FFResonanceItem, create_item, progression_ids

if TYPE_CHECKING:
    from .world import FFResonanceWorld

# Idea 28 (round 189): each skill a member learns by level, sent when the member reaches it.
SKILL_LOCATIONS = [{"key": s["key"], "name": s["location"], "id": s["id"], "region": "Party Skills",
                    "area": OPEN_AREA, "open_world": True, "vanilla": s["item"], "skill": s}
                   for s in PARTY_SKILLS if "key" in s]
ALL_LOCATIONS = (CHESTS + SHINIES + CRYSTALS + TABLET_SHINIES + BOSSES + FRAGMENTS + GIFTS + RADAR
                 + RADAR_PART_CHESTS + SIDE_QUESTS + FORGE + SHIPS + ARENA_BATTLES + SHOPS + SUMMONS + SKILL_LOCATIONS
                 + AWAKENINGS + MASTERY_RANKS + SCANS)
# The quests whose reward gives a vision: with visions not shuffled, the quest holds its own.
QUEST_VISIONS = [loc for loc in SIDE_QUESTS if "vision" in loc]
LOCATION_NAME_TO_ID: dict[str, int] = {loc["name"]: loc["id"] for loc in ALL_LOCATIONS}
LOCATION_KEY_TO_ID: dict[str, int] = {loc["key"]: loc["id"] for loc in ALL_LOCATIONS}

location_name_groups: dict[str, set[str]] = {}
for _loc in ALL_LOCATIONS:
    location_name_groups.setdefault(_loc["region"], set()).add(_loc["name"])
location_name_groups["Chests"] = {loc["name"] for loc in CHESTS}
location_name_groups["Shinies"] = {loc["name"] for loc in SHINIES}
location_name_groups["Crystals"] = {loc["name"] for loc in CRYSTALS}
location_name_groups["Tablet Shard Shinies"] = {loc["name"] for loc in TABLET_SHINIES}
location_name_groups["Radar Treasures"] = {loc["name"] for loc in RADAR}
location_name_groups["Side Quests"] = {loc["name"] for loc in SIDE_QUESTS}
location_name_groups["Story Bosses"] = {loc["name"] for loc in BOSSES if loc["kind"] == "story"}
location_name_groups["Cave Masters"] = {loc["name"] for loc in BOSSES if loc["kind"] == "cave"}
location_name_groups["Arena"] = {loc["name"] for loc in BOSSES if loc["kind"] == "arena"}
location_name_groups["Chamber of Arms"] = {loc["name"] for loc in BOSSES if loc["kind"] == "arms"}
location_name_groups["Espers"] = {loc["name"] for loc in BOSSES if loc["kind"] == "esper"}
for _unit in PARTY_MEMBERS:
    location_name_groups[f"{ITEMS[UNIT_ITEM_BASE + _unit]['name']} Skills"] = {
        loc["name"] for loc in SKILL_LOCATIONS if loc["skill"]["unit"] == _unit}

# Round 190 (the user): a skill's level needs one more continent each ten levels, so an item needed
# to go on is not put at a level the player has no reason to reach yet. The start's unlock counts:
# levels to 10 need only it, 11 to 20 one more, up to 41 to 49 with four more. Past 49, tier D's
# continents and the Airship. Round 189 used the boss tiers, which left levels 1 to 20 all in
# sphere 1. Round 204: the continents are ones the player can get to (reaches_continents).
SKILL_LEVEL_CONTINENTS = ((10, 1), (20, 2), (30, 3), (40, 4), (49, 5))
# Round 206 (idea 28): a Mastery Rank's MRP goes from 10 (rank 1) to about 5,000 (rank 9), so each
# rank with a skill asks for one more continent to fight on.
RANK_CONTINENTS = {1: 1, 3: 2, 5: 3, 7: 4, 9: 5}

# Sephiroth takes negligible damage at midgame levels even at minimum scaling, so priority_bosses
# avoids placing required items on him.
SEPHIROTH = "boss:9138"
# The Crystal Tower's Behemoth, before its third section and the way up.
BEHEMOTH = 9051

GOAL_EVENT = "Story Goal"
SHARD_GOAL_EVENT = "Tablet Shard Goal"
VICTORY = "Victory"

UNLOCK_NAMES = {continent: ITEMS[ap_id]["name"] for continent, ap_id in CONTINENT_UNLOCKS.items()}
AIRSHIP = ITEMS[AIRSHIP_ITEM]["name"]
RADAR_NAME = ITEMS[RADAR_ITEM]["name"]
ADAMANTITE = ITEMS[ADAMANTITE_ITEM]["name"]

# Walking routes between continents without the airship (open_world.md, section 4). No door
# or cave joins two continents; each crossing opens with the far continent's unlock, matching the mod's gates.
BRIDGES = [("Grandshelt", "Lanzelt"), ("Lanzelt", "Kolobos")]
FERRY_PORTS = ["Lanzelt", "Dirnado", "Olderion", "Zoldaad"]
# Round 108: with the key items not shuffled, each key of data/gates.tsv comes in the place its doors
# are: the Research Center's cards from its shinies, the Throne Room Key from Zoldaad Castle's squad
# leader, the Cabin Key from the man by Sian's inn, and the Dungeon Key from the mod in the dungeon.
GIVEN_IN_PLACE = {game_id * 1000 + 1 for game_id in (20009, 20010, 20011, 20019, 20021, 20033)}

class FFResonanceLocation(Location):
    game = GAME


def chosen_bosses(world: FFResonanceWorld) -> list[dict]:
    """The boss locations the options turn on: all story, cave master, optional and esper fights,
    the Arena's ranks up to arena_ranks, and the Chamber of Arms' fights whose base weapon a chosen
    location holds (round 135)."""
    ranks = world.options.arena_ranks.value
    weapons = {loc["vanilla"] for loc in CHESTS} | {b["vanilla"] for b in ARENA_BATTLES if b["arena"] <= ranks}
    if world.options.include_radar_treasures:
        weapons |= {loc["vanilla"] for loc in RADAR}
    if world.options.include_merchant_ships:
        weapons |= {loc["vanilla"] for loc in SHIPS}
    # 2026-12-21: Chloe's weapon event (a side quest) gives the Ancient Bow, Dabih's base weapon.
    if world.options.include_side_quests:
        weapons |= {loc["vanilla"] for loc in SIDE_QUESTS}
    arms = world.options.include_chamber_of_arms
    return [b for b in BOSSES if b.get("arena", 0) <= ranks
            and ("weapon" not in b or (arms and b["weapon"] in weapons))]


def chosen_skills(world: FFResonanceWorld) -> list[dict]:
    """The skill locations the options turn on: each shuffled skill of a member who can join (all of
    them with party members shuffled, else the starting party)."""
    if not skills_shuffled(world):
        return []
    members = PARTY_MEMBERS if world.options.shuffle_party_members else world.starting_party
    return [loc for loc in SKILL_LOCATIONS if loc["skill"]["unit"] in members and skill_shuffled(world, loc["skill"])]


def seed_visions(world: FFResonanceWorld) -> list[int]:
    """The Visions (AP ids) the seed can give: all of them with visions shuffled, else the two the
    player starts with, the sanctums' (always locations then) and the side quests' when those are on.
    Sephiroth is none of these."""
    if world.options.shuffle_visions:
        return list(PROGRESSION["vision"])
    visions = set(STARTER_VISIONS)
    visions |= {loc["vision"] for loc in CRYSTALS}
    if world.options.include_side_quests:
        visions |= {loc["vision"] for loc in SIDE_QUESTS if "vision" in loc}
    return sorted(visions)


def chosen_awakenings(world: FFResonanceWorld) -> list[dict]:
    """Idea 28 (round 198): with awakening shuffled, each awakening 1 to 3 of a Vision the seed gives."""
    visions = set(world.awakening_order)
    return [loc for loc in AWAKENINGS if loc["awaken"]["vision"] in visions]


def awakening_rule(world: FFResonanceWorld, vision: int, level: int):
    """The Vision, and the Magicite its awakenings up to `level` cost: one of each tier up to it. The
    moogle takes the Magicite, so the Vision k-th in the seed's order (world.awakening_order) asks for
    k of each tier: whichever Visions the player awakens first, k copies always cover k of them."""
    copies = world.awakening_order.index(vision) + 1
    names = [ITEMS[vision]["name"]] + [ITEMS[ap_id]["name"] for ap_id in MAGICITE_ITEMS[:level]]
    player = world.player
    return lambda state: state.has(names[0], player) and all(state.has(name, player, copies) for name in names[1:])


def chosen_ranks(world: FFResonanceWorld) -> list[dict]:
    """Idea 28 (round 206): with Mastery Ranks shuffled, the ranks up to the cutoff of each Vision the
    seed gives: one location each, or one for each member who can join."""
    if not ranks_shuffled(world):
        return []
    members = [None]
    if world.options.mastery_rank_checks.value == world.options.mastery_rank_checks.option_each_character:
        members = PARTY_MEMBERS if world.options.shuffle_party_members else world.starting_party
    visions, cutoff = seed_visions(world), world.options.mastery_rank_cutoff.value
    return [loc for loc in MASTERY_RANKS if loc["rank"]["unit"] in members
            and loc["rank"]["rank"] <= cutoff and loc["rank"]["vision"] in visions]


def rank_item(world: FFResonanceWorld, rank: dict) -> int:
    """The AP item for a rank's skill: its own, or with progressive ranks its Vision's (rank 0)."""
    progressive = world.options.mastery_rank_items.value == world.options.mastery_rank_items.option_progressive
    return rank["item"] - (rank["rank"] if progressive else 0)


def rank_rule(world: FFResonanceWorld, rank: dict):
    """The Vision, the member who must earn the rank (when it is one member's), and RANK_CONTINENTS."""
    names = [ITEMS[rank["vision"]]["name"]]
    if rank["unit"] is not None and rank["unit"] not in world.starting_party:
        names.append(ITEMS[UNIT_ITEM_BASE + rank["unit"]]["name"])
    continents = RANK_CONTINENTS[rank["rank"]]
    return lambda state: state.has_all(names, world.player) and reaches_continents(world, state, continents)


# Round 191 (idea 28, chaos): Witching Hour turns Archwitch Fina into another form, so it stays hers.
PINNED_SKILLS = {408090}
# A dealable skill's name and what comes with it: any member's entry, or a Vision's skill (mixed chaos).
SKILL_BY_ID: dict[int, dict] = ({skill: {"name": name, "also": []} for skill, name in VISION_SKILL_NAMES.items()}
                                | {s["skill"]: s for s in PARTY_SKILLS if "key" in s})
DEAL_TRIES = 1000


def swap_until_settled(world: FFResonanceWorld, skills: list[int], misplaced) -> bool:
    """Swaps each skill in the wrong place with one at random until none is. `misplaced` returns the
    places in `skills` to change. False when it gives up."""
    for _ in range(DEAL_TRIES):
        places = misplaced()
        if not places:
            return True
        for i in places:
            j = world.random.randrange(len(skills))
            skills[i], skills[j] = skills[j], skills[i]
    return not misplaced()


def skills_kept(world: FFResonanceWorld, unit: int) -> set[int]:
    """The skills a member learns whatever the deal: Limit Bursts, and those past the cutoff."""
    return {s["skill"] for s in PARTY_SKILLS if s["unit"] == unit and not skill_shuffled(world, s)}


def replace_libra(world: FFResonanceWorld, skills: list[int], spares: Iterable[int]) -> list[int]:
    """Round 227: with Libra an item of its own, a deal's Libras become other active skills, picked at
    random from `spares`. A Vision's signature move stays the one copy it is."""
    if not libra_is_item(world):
        return skills
    spares = sorted({skill for skill in spares if is_active(skill)} - {LIBRA, *PINNED_SKILLS, *SIGNATURE_SKILLS})
    return [world.random.choice(spares) if skill == LIBRA else skill for skill in skills]


def take_libra_out(world: FFResonanceWorld) -> None:
    """Round 227: with Libra an item of its own, Nichol's level slot teaches nothing. His progressive
    skills past it each need one copy less. A chaos deal has no Libra in it (replace_libra)."""
    if not libra_is_item(world) or chaos_skills(world):
        return
    libra = next(s for s in PARTY_SKILLS if s["skill"] == LIBRA)
    world.party_skills = [
        {**s, "order": s["order"] - 1} if s["unit"] == libra["unit"] and s.get("order", 0) > libra["order"] else s
        for s in PARTY_SKILLS if s is not libra]
    world.skills_by_capability = skills_by_capability(world.party_skills)


def deal_skills(world: FFResonanceWorld) -> dict[str, int]:
    """Chaos: the shuffled skills of the members who can join, dealt at random over their level slots
    (location key -> the skill it teaches). No member is dealt a skill twice (Meteor is in two tables),
    or one they learn anyway past the cutoff."""
    chosen = [loc["skill"] for loc in chosen_skills(world)]
    deal = {s["key"]: s["skill"] for s in chosen if s["skill"] in PINNED_SKILLS}
    slots = [s for s in chosen if s["skill"] not in PINNED_SKILLS]
    kept = {unit: skills_kept(world, unit) for unit in PARTY_MEMBERS}
    skills = [s["skill"] for s in slots]
    # A spare needs a member free to take it: with Nichol alone, no skill of his own will do.
    members = {s["unit"] for s in slots}
    skills = replace_libra(world, skills, [
        s["skill"] for s in PARTY_SKILLS if "key" in s and skill_shuffled(world, s)
        and skills.count(s["skill"]) < sum(s["skill"] not in kept[unit] for unit in members)])
    world.random.shuffle(skills)

    def clashes(i: int) -> bool:
        unit = slots[i]["unit"]
        return skills[i] in kept[unit] or any(
            j != i and slots[j]["unit"] == unit and skills[j] == skills[i] for j in range(len(slots)))

    if not swap_until_settled(world, skills, lambda: [i for i in range(len(slots)) if clashes(i)]):
        raise OptionError(f"{world.player_name}: the party skills could not be dealt with no member "
                          f"getting one twice. Try shuffle_party_skills: vanilla.")
    deal.update({s["key"]: skill for s, skill in zip(slots, skills)})
    return deal


def apply_skill_deal(world: FFResonanceWorld, deal: dict[str, int]) -> None:
    """The world's skills as dealt: a slot keeps its member, level and order, and teaches the skill
    dealt to it, through its member's item for that skill ("Sakura: Tackle")."""
    world.skill_deal = dict(deal)
    world.party_skills = []
    for s in PARTY_SKILLS:
        skill = deal.get(s.get("key", ""))
        if skill is None:
            world.party_skills.append(s)
            continue
        src = SKILL_BY_ID[skill]
        world.party_skills.append({**s, "skill": skill, "name": src["name"], "also": src["also"],
                                   "caps": SKILL_CAPS.get(skill, []), "item": s["item"] - s["skill"] + skill})
    world.dealt_skills = {s["key"]: s for s in world.party_skills if s.get("key") in deal}
    world.skills_by_capability = skills_by_capability(world.party_skills)


# Round 201 (idea 28, chaos; the user): passives that work only with their own Vision's skills or
# traits stay on it (dump/text, ST_PassiveSkillDescription): Amelia's Dual Guns ("When attacking with
# Amelia's skills ..."), Zidane's Steal passives, Noctis's Warp-Strike ones, and so on. Charlotte's
# Throw Down the Gauntlet works under her Knight of the Sacred Frost, and Sephiroth's One-Winged Angel
# raises his Jenova Cells, so those pairs stay together. Dual Spellblade is Bartz's Mastery Rank 7
# (round 211), the only rank passive tied to its Vision.
PINNED_VISION_SKILLS: dict[int, set[int]] = {
    13017: {1443, 1444},          # Amelia: Dual Guns, Trigger-Happy
    13024: {1406},                # Tronn: True Stagger
    13027: {1446},                # Victoria: Victori-ous Elixir
    13033: {1448},                # Camille: Alluvial Edge
    13060: {1450, 1451, 1463},    # Charlotte: Shield of Grandshelt, Throw Down the Gauntlet, Knight of the Sacred Frost
    13062: {1454},                # Wilhelm: Bastion
    13080: {1447},                # Aileen: Screwdriver
    13102: {1410, 1411, 1412},    # Onion Knight: Job Change, Late Bloomer, Chuck
    13103: {1413, 1457},          # Cecil: Paladin's Code, Dark Sword
    13105: {1414, 1415, 1416},    # Bartz: Dual Spellblade, Spellblade Wielder, Spellblade Mastery
    13108: {1417},                # Terra: Unlock Magic
    13110: {1420},                # Cloud: Broadsword Mastery
    13113: {1490, 1492},          # Sephiroth: Jenova Cells, One-Winged Angel
    13116: {1423},                # Squall: Lone Lion
    13118: {1056, 1387, 1426},    # Zidane: Discerning Eye, Treasure Hunter, Thievery
    13123: {1432, 1433},          # Shantotto: The Federation's Fiend, Play Rough
    13124: {1435, 1436},          # Vaan: One for the Road, Wings of Freedom
    13125: {1439},                # Lightning: Odin's Blessing
    13127: {1441},                # Y'shtola: Scion Sorceress
    13128: {1361, 1466},          # Noctis: Deft Warp, Warp Crit
    13130: {1442},                # Clive: Clive's Limit Break
}


def deal_vision_skills(world: FFResonanceWorld) -> dict[int, list[list[int]]]:
    """Chaos: every Vision's skills, levels 0 to 3, dealt at random over every Vision's slots (Vision ->
    the skill in each filled slot, by level). Actives go to active slots and passives to passive
    slots, so each row keeps its kinds and every Vision keeps an active at level 0 (the mod's stand-in).
    No Vision gets a skill twice; the pinned passives stay put."""
    deal = {vision: [[skill for _, skill in row] for row in levels] for vision, levels in VISION_ROWS.items()}
    for kind in (1, 2):
        spots = [(vision, level, i) for vision, levels in sorted(VISION_ROWS.items())
                 for level, row in enumerate(levels) for i, (k, skill) in enumerate(row)
                 if k == kind and skill not in PINNED_VISION_SKILLS.get(vision, ())]
        skills = [VISION_ROWS[vision][level][i][1] for vision, level, i in spots]
        skills = replace_libra(world, skills, skills)
        world.random.shuffle(skills)
        by_vision: dict[int, list[int]] = {}
        for n, (vision, _, _) in enumerate(spots):
            by_vision.setdefault(vision, []).append(n)

        def clashes(n: int) -> bool:
            vision = spots[n][0]
            return (skills[n] in PINNED_VISION_SKILLS.get(vision, ())
                    or sum(skills[m] == skills[n] for m in by_vision[vision]) > 1)

        if not swap_until_settled(world, skills, lambda: [n for n in range(len(spots)) if clashes(n)]):
            raise OptionError(f"{world.player_name}: the Vision skills could not be dealt with no Vision "
                              f"getting one twice. Try shuffle_vision_awakening: vanilla.")
        for (vision, level, i), skill in zip(spots, skills):
            deal[vision][level][i] = skill
    return deal


def apply_vision_deal(world: FFResonanceWorld, deal: dict[int, list[list[int]]]) -> None:
    world.vision_deal = deal
    world.vision_sources = vision_sources(deal)


def deal_rank_skills(world: FFResonanceWorld) -> dict[int, dict[int, int]]:
    """Chaos: the Mastery Rank skills up to the cutoff of the Visions the seed gives, dealt at random
    over the same ranks (Vision -> rank -> skill), actives and passives together: a received skill's
    slot takes either. The pinned passives stay put. Four of the skills are on awakening levels too,
    and no Vision is dealt one it already has there."""
    cutoff = world.options.mastery_rank_cutoff.value
    deal = {ap_id // 1000: {rank: skill for rank, skill in RANK_SKILLS[ap_id // 1000].items() if rank <= cutoff}
            for ap_id in seed_visions(world)}
    awakened = {vision: {skill for row in world.vision_deal.get(vision, []) for skill in row}
                or {skill for row in VISION_ROWS[vision] for _, skill in row} for vision in deal}
    spots = [(vision, rank) for vision, ranks in deal.items() for rank, skill in ranks.items()
             if skill not in PINNED_VISION_SKILLS.get(vision, ())]
    skills = [deal[vision][rank] for vision, rank in spots]
    world.random.shuffle(skills)
    while any(skill in awakened[vision] for (vision, _), skill in zip(spots, skills)):
        world.random.shuffle(skills)
    for (vision, rank), skill in zip(spots, skills):
        deal[vision][rank] = skill
    return deal


def is_active(skill: int) -> bool:
    """Passives' ids are 1000 to 1504, actives' 210010 and up (data/game)."""
    return skill >= 10_000


def deal_mixed_skills(world: FFResonanceWorld) -> tuple[dict[str, int], dict[int, list[list[int]]], dict[int, dict[int, int]]]:
    """Round 212 (idea 28, the user): one pool for the three deals above, returned as they return
    theirs. It holds the members' shuffled skills, the skills of the seed's Visions and, with Mastery
    Ranks shuffled, their rank skills. A slot takes an active or a passive, whichever it held.
    - No member or Vision has a skill twice, counting what they keep: the pinned skills, a member's past
      the cutoff, and a Vision's rank skills the seed does not shuffle.
    - A signature move stays on an awakening slot, where the Vision's battle command lists it.
    - Every Vision has an active before any awakening, the mod's stand-in for a level not received.
    - What the boss logic counts is on an awakening slot at least once, as it does not count the ranks."""
    party = {loc["skill"]["key"]: loc["skill"]["skill"] for loc in chosen_skills(world)}
    awakened = {vision: [[skill for _, skill in row] for row in levels] for vision, levels in VISION_ROWS.items()}
    visions = [ap_id // 1000 for ap_id in seed_visions(world)]
    cutoff = world.options.mastery_rank_cutoff.value if ranks_shuffled(world) else 0
    ranks = {vision: {rank: skill for rank, skill in RANK_SKILLS[vision].items() if rank <= cutoff}
             for vision in visions if cutoff}

    # A spot is who has the skill, and the place in the deals above that holds it.
    spots = [(int(key.split(":")[1]), party, key) for key, skill in party.items() if skill not in PINNED_SKILLS]
    awakening_from = len(spots)
    spots += [(vision, row, i) for vision in visions for row in awakened[vision] for i, skill in enumerate(row)
              if skill not in PINNED_VISION_SKILLS.get(vision, ())]
    awakening_to = len(spots)
    spots += [(vision, dealt, rank) for vision, dealt in ranks.items() for rank, skill in dealt.items()
              if skill not in PINNED_VISION_SKILLS.get(vision, ())]
    kept = {unit: skills_kept(world, unit) for unit in PARTY_MEMBERS}
    for vision in visions:
        kept[vision] = PINNED_VISION_SKILLS.get(vision, set()) | {
            skill for rank, skill in RANK_SKILLS[vision].items() if rank > cutoff}
    unawakened: dict[int, list[int]] = {}
    for n in range(awakening_from, awakening_to):
        vision, row, _ = spots[n]
        if row is awakened[vision][0]:
            unawakened.setdefault(vision, []).append(n)

    signature = set(SIGNATURE_SKILLS)
    skills = [place[at] for _, place, at in spots]
    skills = replace_libra(world, skills, skills)
    counted = {cap for skill in skills for cap in SKILL_CAPS.get(skill, ())}
    world.random.shuffle(skills)

    def misplaced() -> list[int]:
        has = {who: set(stays) for who, stays in kept.items()}
        bad = []
        for n, (who, _, _) in enumerate(spots):
            on_awakening = awakening_from <= n < awakening_to
            if skills[n] in has[who] or skills[n] in signature and not on_awakening:
                bad.append(n)
            has[who].add(skills[n])
        bad += [places[0] for places in unawakened.values() if not any(is_active(skills[n]) for n in places)]
        missing = counted.difference(*(SKILL_CAPS.get(skill, ()) for skill in skills[awakening_from:awakening_to]))
        return bad + [next(n for n, skill in enumerate(skills) if cap in SKILL_CAPS.get(skill, ())) for cap in sorted(missing)]

    if not swap_until_settled(world, skills, misplaced):
        raise OptionError(f"{world.player_name}: the mixed skills could not be dealt with no one getting one "
                          f"twice. Try mixed_skill_chaos: false.")
    for (_, place, at), skill in zip(spots, skills):
        place[at] = skill
    return party, awakened, ranks


def skill_level_rule(world: FFResonanceWorld, unit: int, level: int):
    """The member in the party, and the continents (SKILL_LEVEL_CONTINENTS) for that level."""
    _, continents, wants_airship = next(((0, count, False) for most, count in SKILL_LEVEL_CONTINENTS if level <= most),
                                        TIER_NEEDS["D"])
    return lambda state: (unit in party_in_hand(world, state)
                          and reaches_continents(world, state, continents)
                          and (not wants_airship or has_airship(world, state)))


def place_rules(world: FFResonanceWorld, place: dict) -> list:
    """What a place on a continent asks for past the continent itself: the bosses before it (after_boss),
    the Airship where only it lands (data/airship_only.tsv), and on foot the boss on the way (Dirnado
    past Liquid Thunder), whom the Airship flies over."""
    player = world.player
    rules = [boss_rule(world, group) for group in place.get("after_boss", [])]
    if world.options.start_with_airship:
        return rules
    if place.get("airship"):
        rules.append(lambda state: state.has(AIRSHIP, player))
    if "past_boss" in place:
        beat = boss_rule(world, place["past_boss"])
        rules.append(lambda state: state.has(AIRSHIP, player) or beat(state))
    return rules


def scan_rule(world: FFResonanceWorld, places: list[dict]):
    """Librasanity (idea 30): Libra, and any one place the enemy is met. Running after the scan counts,
    so nothing asks for a win."""
    ways = [(place["area"], place_rules(world, place)) for place in places]
    return lambda state: can_scan(world, state) and any(
        state.can_reach_region(area, world.player) and all(rule(state) for rule in rules) for area, rules in ways)


def create_regions_and_locations(world: FFResonanceWorld) -> None:
    """
    One region per continent, each behind its unlock item. Everything on a continent counts as
    reachable once it opens. The Crystal Tower needs only the Airship: its third section is past
    Behemoth (`after_boss`). The goal needs every unlock and Behemoth too.
    """
    player = world.player
    menu = Region("Menu", player, world.multiworld)
    world.multiworld.regions.append(menu)
    regions = {OPEN_AREA: menu}

    def add_region(name: str, rule) -> None:
        region = Region(name, player, world.multiworld)
        world.multiworld.regions.append(region)
        menu.connect(region, f"To {name}", rule)
        regions[name] = region

    # When Airship is an item, walk from the starting continent via bridges and ferries until unlocked.
    on_foot = not world.options.start_with_airship
    for continent, unlock in UNLOCK_NAMES.items():
        if on_foot and continent != world.starting_continent:
            add_region(continent, lambda state, unlock=unlock: state.has_all((unlock, AIRSHIP), player))
        else:
            add_region(continent, lambda state, unlock=unlock: state.has(unlock, player))
    every_unlock = list(UNLOCK_NAMES.values()) + ([AIRSHIP] if on_foot else [])
    add_region(FINAL_AREA, lambda state: not on_foot or state.has(AIRSHIP, player))
    if on_foot:
        ways = BRIDGES + [(a, b) for i, a in enumerate(FERRY_PORTS) for b in FERRY_PORTS[i + 1:]]
        for a, b in ways:
            for here, there in ((a, b), (b, a)):
                regions[here].connect(regions[there], f"{here} to {there} on foot",
                                      lambda state, unlock=UNLOCK_NAMES[there]: state.has(unlock, player))

    # The NPC gifts are always on (round 97); the Magi-tenna's goes with the radar treasures.
    chosen = list(CHESTS) + [g for g in GIFTS if world.options.include_radar_treasures or not g.get("radar_part")]
    if world.options.include_shinies:
        chosen += SHINIES
    if world.options.include_crystals:
        chosen += CRYSTALS
    if world.options.include_tablet_shards:
        chosen += TABLET_SHINIES
    if world.options.include_bosses:
        bosses = {b["key"].split(":")[1] for b in chosen_bosses(world)}
        chosen += [b for b in BOSSES + FRAGMENTS if b["key"].split(":")[1] in bosses]
    # Round 75: with the radar's treasures on, a chest that held a radar part is a location too.
    if world.options.include_radar_treasures:
        chosen += RADAR + RADAR_PART_CHESTS
    if world.options.include_side_quests:
        chosen += SIDE_QUESTS
    if world.options.include_aileens_forge:
        chosen += FORGE
    if world.options.include_merchant_ships:
        chosen += SHIPS
    if world.options.include_bosses:
        chosen += [b for b in ARENA_BATTLES if b["arena"] <= world.options.arena_ranks.value]
    if world.options.shopsanity:
        chosen += SHOPS
    # Round 143 (the user): with summons shuffled, Carbuncle's quest is a location.
    if world.options.shuffle_summons:
        chosen += SUMMONS
    chosen += chosen_skills(world)
    chosen += chosen_awakenings(world)
    chosen += chosen_ranks(world)
    if world.options.librasanity:
        chosen += SCANS
    excluded = world.options.excluded_regions.value
    in_pool = set(progression_ids(world))

    for loc in chosen:
        region = regions[loc["area"]]
        location = FFResonanceLocation(player, loc["name"], loc["id"], region)
        rules = []
        # A place with no route on the open world start may only hold filler.
        if loc["region"] in excluded or not loc["open_world"]:
            location.progress_type = LocationProgressType.EXCLUDED
        # Oblivion Palace's chests open as Tablet Shards are turned in (3 for the first, 99 for
        # the last). With the shards not in the pool, logic cannot count them: filler only.
        if "shards" in loc:
            if world.options.include_tablet_shards:
                rules.append(lambda state, n=loc["shards"]: state.has("Tablet Shard", player, n))
            else:
                location.progress_type = LocationProgressType.EXCLUDED
        # Doors that test a key item (data/gates.tsv). With the item not in the pool, the game's
        # own copy opens them, in the same place (GIVEN_IN_PLACE); any other key: filler only.
        if "needs" in loc:
            if in_pool.issuperset(loc["needs"]):
                names = [ITEMS[ap_id]["name"] for ap_id in loc["needs"]]
                rules.append(lambda state, names=names: state.has_all(names, player))
            elif not GIVEN_IN_PLACE.issuperset(loc["needs"]):
                location.progress_type = LocationProgressType.EXCLUDED
        # Bosses and post-boss regions (Fina's Psyche, Sanctissimus Shrine) require those bosses'
        # combat needs (boss_logic.py).
        rules += place_rules(world, loc)
        fights = []
        if loc["key"].startswith("boss:"):
            fights.append(int(loc["key"].split(":")[1]))
        if "boss" in loc:
            fights.append(loc["boss"])
        rules += [boss_rule(world, group) for group in fights]
        # Round 147 (the user): a Colosseum slot opens with a rank's Proof of Victory, and logic
        # put a needed item behind rank 3 on a seed with only ranks 1 and 2 as locations. A slot
        # behind a rank past arena_ranks holds only filler.
        if loc["key"].startswith("shop:") and any(ARENA_RANK.get(group, 0) > world.options.arena_ranks.value
                                                  for group in loc.get("after_boss", [])):
            location.progress_type = LocationProgressType.EXCLUDED
        if "places" in loc:
            rules.append(scan_rule(world, loc["places"]))
            # With minimal accessibility the fill could put Libra on a scan, where nothing could reach it.
            location.item_rule = lambda item: item.player != player or item.code != LIBRA_ITEM
            if (loc.get("rare") and world.options.exclude_rare_scans
                    or excluded.issuperset(place["area"] for place in loc["places"])):
                location.progress_type = LocationProgressType.EXCLUDED
        # A radar treasure requires as many Progressive Radars as its tier. The mod opens a whole tier at once.
        # A gift that needs a place first (the Pharm cat's: the Mysidia cat talked to).
        if "needs_area" in loc:
            rules.append(lambda state, area=loc["needs_area"]: state.can_reach_region(area, player))
        # A Chamber of Arms fight: its pedestal needs the base weapon in the bag.
        if "weapon" in loc:
            rules.append(lambda state, name=ITEMS[loc["weapon"]]["name"]: state.has(name, player))
        if "skill" in loc:
            rules.append(skill_level_rule(world, loc["skill"]["unit"], loc["skill"]["level"]))
        if "awaken" in loc:
            rules.append(awakening_rule(world, loc["awaken"]["vision"], loc["awaken"]["level"]))
        if "rank" in loc:
            rules.append(rank_rule(world, loc["rank"]))
        if "radar_tier" in loc:
            rules.append(lambda state, n=loc["radar_tier"]: state.has(RADAR_NAME, player, n))
        # A quest that needs a party of n (Beyond the Blue: 4, round 112). The starting party counts;
        # with party members not shuffled, nobody else ever joins.
        if "party" in loc:
            members = loc["party"] - len(world.starting_party)
            if members > 0 and world.options.shuffle_party_members:
                rules.append(lambda state, n=members: state.has_group("Party Members", player, n))
            elif members > 0:
                location.progress_type = LocationProgressType.EXCLUDED
        # The nth weapon forged costs n Adamantite in all.
        if "adamantite" in loc:
            rules.append(lambda state, n=loc["adamantite"]: state.has(ADAMANTITE, player, n))
        # A side quest's steps: one place of each group (side_quests.md, section 5). The airship's
        # own rooms need the Airship when the player starts on foot.
        for group in loc.get("steps", []):
            places = [area for area in group if area != AIRSHIP_AREA]
            if AIRSHIP_AREA in group and not on_foot:
                continue
            if AIRSHIP_AREA in group:
                rules.append(lambda state, places=places: state.has(AIRSHIP, player) or
                             any(state.can_reach_region(p, player) for p in places))
            else:
                rules.append(lambda state, places=places: any(state.can_reach_region(p, player) for p in places))
        if rules:
            location.access_rule = lambda state, rules=rules: all(rule(state) for rule in rules)
        kind = loc.get("kind")
        priority = ((world.options.priority_bosses and kind in ("cave", "optional") and loc["key"] != SEPHIROTH)
                    or (world.options.priority_story_bosses and kind == "story")
                    or (world.options.priority_espers and kind == "esper"))
        if priority and location.progress_type == LocationProgressType.DEFAULT:
            location.progress_type = LocationProgressType.PRIORITY
        region.locations.append(location)
        # Every boss awards its own Crystal Fragment, on a location of its own (round 97).
        if "boss" in loc:
            location.place_locked_item(create_item(world, FRAGMENT_NAME))
        elif "vision" in loc and not world.options.shuffle_visions:
            location.place_locked_item(create_item(world, ITEMS[loc["vision"]]["name"]))
        # A key item's own spot keeps it when key items are not shuffled (round 97).
        elif loc.get("key_item") and not world.options.shuffle_key_items:
            location.place_locked_item(create_item(world, ITEMS[loc["vanilla"]]["name"]))
        # A location that holds its own item adds nothing to the pool. With Titan in the seed, the
        # Gaia Hammer is in the pool already (progression_ids): Fledgling Battle 5's copy is left
        # out, as Titan's rock asks for exactly one (round 137).
        hammer_twice = loc["vanilla"] == GAIA_HAMMER_ITEM and world.options.include_bosses
        if "skill" in loc:
            skill = world.dealt_skills.get(loc["key"], loc["skill"])
            taken_out = skill["skill"] == LIBRA and libra_is_item(world)
            world.vanilla_items.append(LIBRA_ITEM if taken_out else skill_item(world, skill))
        elif "awaken" in loc:
            world.vanilla_items.append(awakening_item(world, loc["awaken"]["vision"], loc["awaken"]["level"]))
        elif "rank" in loc:
            world.vanilla_items.append(rank_item(world, loc["rank"]))
        # Round 226: a scan holds nothing in the game. Its filler is in the pool from the start, so the
        # items the options add have more to take the place of.
        elif "places" in loc:
            world.vanilla_items.append(world.item_name_to_id[world.get_filler_item_name()])
        elif loc["vanilla"] is not None and location.item is None and not hammer_twice:
            world.vanilla_items.append(loc["vanilla"])
        # A gift's second item goes into the pool in place of a filler.
        world.extra_items += loc.get("extra", [])

    if world.options.goal.value == world.options.goal.option_tablet_shards:
        goal_region = menu
        needed = world.options.tablet_shards_required.value
        goal = FFResonanceLocation(player, SHARD_GOAL_EVENT, None, goal_region)
        goal.access_rule = lambda state: state.has("Tablet Shard", player, needed)
    else:
        goal_region = regions[FINAL_AREA]
        goal = FFResonanceLocation(player, GOAL_EVENT, None, goal_region)
        # The final boss lock: the starting party counts, so only the members beyond it are items.
        members = max(0, world.final_boss_characters - len(world.starting_party))
        visions = world.final_boss_visions
        fragments = world.final_boss_fragments
        behemoth = boss_rule(world, BEHEMOTH)
        goal.access_rule = lambda state: (state.has_all(every_unlock, player) and behemoth(state) and
                                          state.has_group("Party Members", player, members) and
                                          state.has_group("Visions", player, visions) and
                                          state.has(FRAGMENT_NAME, player, fragments))
    goal.place_locked_item(FFResonanceItem(VICTORY, ItemClassification.progression, None, player))
    goal_region.locations.append(goal)
    world.multiworld.completion_condition[player] = lambda state: state.has(VICTORY, player)

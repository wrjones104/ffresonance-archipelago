"""What a boss fight needs (docs/boss_logic.md): its tier's party, continents and Airship, a
Vision for each party member it asks for, a baseline of healing, and what the boss itself asks
for (its weaknesses, a way through its worst attack). The party's skills count from the level they
are learned at, up to the boss's own level."""
from __future__ import annotations

from typing import TYPE_CHECKING, Callable

from .data import (AIRSHIP_AREA, AIRSHIP_ITEM, AWAKEN_ITEM_BASE, BOSSES, CAPABILITIES, CONTINENT_UNLOCKS, ITEMS,
                   LIBRA_ITEM, PARTY_SKILLS, PROGRESSION, PROGRESSIVE_SKILL_BASE, SIDE_QUESTS, SKILL_CAPS, UNIT_ITEM_BASE)

if TYPE_CHECKING:
    from BaseClasses import CollectionState

    from .world import FFResonanceWorld

AIRSHIP = ITEMS[AIRSHIP_ITEM]["name"]
ELEMENTS = ("fire", "ice", "wind", "earth", "lightning", "water", "light", "dark")
PARTY_MEMBERS = [ap_id - UNIT_ITEM_BASE for ap_id in PROGRESSION["party"]]

# Party size, continents the player can get to, and Airship requirement per tier (docs/boss_logic.md).
TIER_NEEDS = {"A": (0, 0, False), "B": (3, 2, False), "C": (4, 4, False), "D": (5, 6, True)}
# Round 73 (the user): Behemoth, level 52 in the game, is tier B once the Sworn Six's assist hits deal
# 1 damage (game.BehemothPatch). A location since round 137 (data/bosses.tsv). Round 162 (a tester):
# with two continents he was in logic and could not be beaten at level 47. He was tier C at 49 then.
# Round 167 (the user): testers still found him hard, and one met him in logic with no Visions. He
# is tier D now, at his own level, 52.
BOSS_TIER = {int(b["key"].split(":")[1]): b["tier"] for b in BOSSES}
BOSS_LEVEL = {int(b["key"].split(":")[1]): b["level"] for b in BOSSES}

# Round 74: awakening level N costs one item of tier N (DT_VisionUpgradeItemData): a Magicite
# Shard, a Magicite, a Magicite Cryst. A level counts once there are AWAKENING_COPIES of each tier
# up to it, since a fight's needs often come from two Visions (a heal and an element). Until round
# 73, unlocked continents stood in for it, and a tester met tier B bosses in logic with no Shard.
AWAKENING_ITEMS = ("Magicite Shard", "Magicite", "Magicite Cryst")
AWAKENING_COPIES = 2

# Round 74 (a tester): a boss that acts twice a turn kills a small party before it can act. These
# need one party member more than their tier, up to tier D's five (docs/boss_logic.md, section 1).
# Tier D's bosses are at five already, Behemoth among them since round 167.
# Tier B: Pyroviper, Tellus (Tower of Mysidia), Byblos.
# Tier C: Salome, Dad Bomb, Test Rider, Dragon, Gelidus, Lux, Elfdrit, Tellus (Wandering Lands),
# Archaeoaevis, Yakhanati. Tier D (capped at 5): Jotunn, Malboro Varietas, Umbra.
MULTI_ACTION = {9093, 9109, 9038, 9110, 9111, 9074, 9073, 9076, 9044, 9039, 9040, 9048, 9075, 9072, 9035, 9049}
MULTI_ACTION_MOST = TIER_NEEDS["D"][0]

# Round 152: Lid's Mechamog Scan (skill 404120) gives an enemy a weakness. The game adds it in the
# reward row of the third Mechabo quest (C02_MechaboLvUp_10, quest:27), not at a level, so it
# counts once Lid is in the party and that quest's places can be reached, whether or not the
# quest is a location.
MECHAMOG_SCAN = "mechamog_scan"
LID = 1004
MECHABO_UNLEASHED = next(quest for quest in SIDE_QUESTS if quest["key"] == "quest:27")

# Round 163: with shopsanity on and restock_shop off, a shop's gear is sold only through its slot's
# Archipelago item, never again by the shop. It counts once received from the pool (one copy for
# each slot that sold it), so these items are progression then (items.create_item).
GEAR_ITEMS = {info["game_id"]: info["name"] for info in ITEMS.values()
              if info["category"] == "equipment" and info["count"] == 1
              and any(info["game_id"] in sources["gear"] for sources in CAPABILITIES.values())}


# Idea 28 (round 189): with party skills shuffled, a capability counts from the skills that give it,
# each held once its item is in: data.PARTY_SKILLS, or with chaos the seed's deal (world.party_skills).
def skills_by_capability(skills: list[dict]) -> dict[str, list[dict]]:
    by_capability: dict[str, list[dict]] = {}
    for skill in skills:
        for capability in skill["caps"]:
            by_capability.setdefault(capability, []).append(skill)
    return by_capability


SKILLS_BY_CAPABILITY = skills_by_capability(PARTY_SKILLS)


def skills_shuffled(world: FFResonanceWorld) -> bool:
    return world.options.shuffle_party_skills.value != world.options.shuffle_party_skills.option_off


def skill_shuffled(world: FFResonanceWorld, skill: dict) -> bool:
    """A Mechabo quest's skill is shuffled with the option; a level skill only up to the cutoff."""
    return (skills_shuffled(world) and not skill.get("limit_burst")
            and skill["level"] <= world.options.party_skill_level_cutoff.value)


def chaos_skills(world: FFResonanceWorld) -> bool:
    return world.options.shuffle_party_skills.value == world.options.shuffle_party_skills.option_chaos


def progressive_skills(world: FFResonanceWorld) -> bool:
    return world.options.party_skill_items.value == world.options.party_skill_items.option_progressive


def skill_item(world: FFResonanceWorld, skill: dict) -> int:
    """The AP item that teaches `skill`: its own, or with progressive skills its member's."""
    if progressive_skills(world) and "order" in skill:
        return PROGRESSIVE_SKILL_BASE + skill["unit"]
    return skill["item"]


def skill_held(world: FFResonanceWorld, state: CollectionState, skill: dict) -> bool:
    if not skill_shuffled(world, skill):
        return True
    name = ITEMS[skill_item(world, skill)]["name"]
    return state.has(name, world.player, skill["order"] if progressive_skills(world) and "order" in skill else 1)


# Round 201 (idea 28, chaos): what the Visions give, capability -> {Vision AP id: the lowest level that
# gives it}: data.CAPABILITIES, or with chaos the seed's deal (world.vision_sources).
VISION_SOURCES = {capability: sources["vision"] for capability, sources in CAPABILITIES.items()}


def vision_sources(rows: dict[int, list[list[int]]]) -> dict[str, dict[int, int]]:
    """capability -> {Vision AP id: lowest level}, from each Vision's skills at levels 0 to 3."""
    sources: dict[str, dict[int, int]] = {}
    for vision, levels in rows.items():
        for level, skills in enumerate(levels):
            for skill in skills:
                for capability in SKILL_CAPS.get(skill, ()):
                    by_vision = sources.setdefault(capability, {})
                    ap_id = vision * 1000 + 1
                    by_vision[ap_id] = min(level, by_vision.get(ap_id, level))
    return sources


def healing_visions(world: FFResonanceWorld) -> list[int]:
    """Round 104: the Visions that heal or cleanse unawakened; round 201: as the seed deals them."""
    return sorted({ap_id for capability in ("heal", "cleanse")
                   for ap_id, needed in world.vision_sources.get(capability, {}).items() if needed == 0})


def awakening_shuffled(world: FFResonanceWorld) -> bool:
    return world.options.shuffle_vision_awakening.value != world.options.shuffle_vision_awakening.option_off


def chaos_awakening(world: FFResonanceWorld) -> bool:
    return world.options.shuffle_vision_awakening.value == world.options.shuffle_vision_awakening.option_chaos


def ranks_shuffled(world: FFResonanceWorld) -> bool:
    return world.options.shuffle_mastery_ranks.value != world.options.shuffle_mastery_ranks.option_off


def chaos_ranks(world: FFResonanceWorld) -> bool:
    return world.options.shuffle_mastery_ranks.value == world.options.shuffle_mastery_ranks.option_chaos


def progressive_awakening(world: FFResonanceWorld) -> bool:
    return world.options.vision_awakening_items.value == world.options.vision_awakening_items.option_progressive


def awakening_item(world: FFResonanceWorld, vision: int, level: int) -> int:
    """The AP item that switches on awakening `level` of the Vision whose AP id is `vision`."""
    return AWAKEN_ITEM_BASE + vision // 1000 * 10 + (0 if progressive_awakening(world) else level)


def awakening_held(world: FFResonanceWorld, state: CollectionState, vision: int, level: int) -> bool:
    """Idea 28 (round 198): with awakening shuffled, a level's item is in. Round 202: the item alone
    switches the level's skills on (the mod writes its row's masteryPoint 0), with no stars. The
    unawakened kit (level 0) needs no item, even when chaos deals it."""
    if level == 0:
        return True
    name = ITEMS[awakening_item(world, vision, level)]["name"]
    return state.has(name, world.player, level if progressive_awakening(world) else 1)


def gear_from_pool(world: FFResonanceWorld) -> bool:
    return bool(world.options.shopsanity) and not world.options.restock_shop


# Each tier's baseline: from tier B a healer, from tier C a group heal or a revive.
TIER_BASELINE: dict[str, Callable[[Callable[[str], bool]], bool]] = {
    "A": lambda has: True,
    "B": lambda has: has("heal"),
    "C": lambda has: has("aoe_heal") or has("revive"),
    "D": lambda has: has("aoe_heal") or has("revive"),
}



def any_magic(has: Callable[[str], bool]) -> bool:
    """Magic damage of any element, for bosses that shut out physical attacks for a while."""
    return any(has(f"{element}_magic") for element in ELEMENTS)


# Per-boss needs (docs/boss_logic.md, section 5), checked against the game dump: each boss unit's
# weaknesses, passives and traits in DT_UnitParameter (round 121 for tiers C and D).
# `has` takes a capability from data/game/capabilities.tsv, or an element for either attack type.
# Bosses not listed need their tier's baseline only.
BOSS_NEEDS: dict[int, Callable[[Callable[[str], bool]], bool]] = {
    9013: lambda has: has("heal") or has("lightning"),                                      # Siren
    9016: lambda has: has("heal") or has("lightning") or has("water"),                      # Adrastea
    9079: lambda has: has("heal") or has("wind"),                                           # Marauder
    9060: lambda has: has("heal") or has("water"),                                          # Antlion
    9014: lambda has: has("water") and (has("heal") or has("resist_fire")),                 # Mom Bomb
    9017: lambda has: (has("ice") or has("resist_wind")) and has("heal"),                   # Aether
    9083: lambda has: has("earth"),                                                         # Liquid Thunder
    # Physical attacks do nothing to it, and it poisons the party.
    9080: lambda has: (has("earth_magic") or has("water_magic")) and (has("cleanse") or has("immune_poison")),
    9084: lambda has: has("wind") and (has("dispel") or has("aoe_heal")),                   # Rukh
    9085: lambda has: has("earth") and (has("cleanse") or has("immune_paralysis")),         # Mindflayer
    9094: lambda has: has("wind") or has("light"),                                          # Gogmagog
    9093: lambda has: has("water") and (has("aoe_heal") or has("resist_fire")),             # Pyroviper
    9109: lambda has: has("wind") and (has("cleanse") or has("immune_charm")),              # Salome
    # Both counter physical attacks.
    9088: lambda has: has("ice_magic") or has("water_magic"),                               # Liquid Flame
    9089: lambda has: has("lightning_magic"),                                               # Iron Giant
    9031: lambda has: has("wind") and (has("aoe_heal") or has("resist_earth")),             # Tellus
    9038: lambda has: has("wind") and (has("aoe_heal") or has("resist_earth")),             # Tellus
    9051: lambda has: has("wind") or has("light"),                                          # Behemoth
    # Tier C. The baseline is a group heal or a revive.
    9110: lambda has: has("fire") or has("dark"),                                           # Jotunn
    # Several ailments in one breath.
    9111: lambda has: has("fire") and has("cleanse"),                                       # Malboro Varietas
    # Its weakness changes during the fight; wind is the first.
    9075: lambda has: has("wind"),                                                          # Archaeoaevis
    9074: lambda has: has("fire"),                                                          # Dad Bomb
    9073: lambda has: has("earth") or has("light"),                                         # Test Rider
    # It shifts between shutting out physical and magic attacks.
    9072: lambda has: (has("wind") or has("dark")) and any_magic(has),                      # Yakhanati
    9071: lambda has: has("wind") or has("light"),                                          # Arch Gargoyles
    9076: lambda has: has("lightning"),                                                     # Dragon
    # Deprotega on the party, then a strong physical attack.
    9044: lambda has: has("fire") and (has("resist_ice") or has("cleanse")),                # Gelidus
    9039: lambda has: has("dark") or has("resist_light"),                                   # Lux
    # Poison, Sleep and Paralysis.
    9040: lambda has: (has("fire") or has("light")) and (has("cleanse") or has("immune_poison")),  # Elfdrit
    9046: lambda has: has("water") and (has("resist_fire") or has("aoe_heal")),             # Ignis
    # Counters when its rules of engagement (physical or magic turns) are broken.
    9048: lambda has: has("wind") and any_magic(has),                                       # Tellus
    # Tier D. The baseline is a group heal or a revive.
    9112: lambda has: has("ice"),                                                           # Tartarosaurus
    # Instant Death attacks.
    9113: lambda has: (has("fire") or has("light")) and (has("immune_death") or has("revive")),  # Catacumba
    # Counters magic of its weakness, so its weakness hits must be physical.
    9114: lambda has: has("fire_physical") or has("light_physical"),                        # Necromonarch
    # Paralysis, Blind, Confuse and Berserk.
    9115: lambda has: has("wind") and has("cleanse"),                                       # Humbaba
    # Removes party members from battle; a revive is in the baseline.
    9116: lambda has: has("ice"),                                                           # Titanoraidos
    9117: lambda has: has("fire") and has("cleanse"),                                       # Malboro Menace
    # Counters physical attacks (passive 1082) and absorbs five elements.
    7042: lambda has: has("earth_magic") or has("light_magic") or has("dark_magic"),        # Intangir
    # Three actions a turn when enraged; Dark does nothing.
    7057: lambda has: has("lightning") or has("water"),                                     # Rogue Magitek Weapon
    # Phase 1 counters physical attacks and has Magic Defense +60%. Phase 2 acts three times a turn
    # and rotates four infusions, weak to water, fire, earth and ice; a hit of no element is
    # countered. Heartless Angel puts the party at 1 HP. Phase 3 (unit 2520) is weak to light,
    # absorbs dark and wipes the party when its countdown ends. Round 152 (the user, from six
    # strategy guides): light, a group heal and a revive, and Mechamog Scan or three of the four
    # infusion weaknesses with magic.
    9138: lambda has: has("light") and has("aoe_heal") and has("revive") and (               # Sephiroth
        has("mechamog_scan") or (any_magic(has) and sum(has(e) for e in ("water", "fire", "earth", "ice")) >= 3)),
    # Round 134 (Stage B, docs/bosses.md section 4b), from the dump's weaknesses.
    9018: lambda has: has("heal") or has("ice"),                                            # Wave Lopros
    # Round 154: his second fight (unit 413): halves fire, weak to water.
    9025: lambda has: has("water") or has("aoe_heal"),                                      # Ignis (Weapons Factory)
    # Round 153: halves water; the Orbs of Light with him are weak to fire.
    9021: lambda has: has("lightning") or has("heal"),                                      # Leviathan
    # Round 156: standalone on the castle balcony, weak to earth.
    9029: lambda has: has("earth") or has("heal"),                                            # Lazarov
    # Round 158: halves dark; Paradise Lost hits the whole party.
    9037: lambda has: has("water") or has("light") or has("aoe_heal"),                       # Archwitch Fina
    # Round 219: halves dark, weak to light. He counters light hits, but any other hit makes him
    # charge power, and his strongest skills are dark.
    9049: lambda has: has("light") or has("resist_dark"),                                    # Umbra
    # Water does nothing to it.
    9061: lambda has: has("lightning"),                                                     # Alluvion
    9027: lambda has: has("water"),                                                         # Emperor of Zoldaad
    9035: lambda has: has("fire") or has("dark"),                                           # Byblos
    9050: lambda has: has("earth") or has("light"),                                         # Dante
    9904: lambda has: has("lightning"),                                                     # Guardian
    # No weakness, and his first duel has 5000 HP: tier C's baseline is the rule.
    # Round 135: the Arena's ranks, five fights each, keyed by the last. Each rank mixes elements
    # and ailments, so these are broad: magic of some element (Flan Princess and the Elementals)
    # and a cure for ailments (Ochu, Hidon, Malboro Queen). Rank 4 ends with Omega at level 99.
    9709: lambda has: any_magic(has) and has("cleanse"),                                    # Arena Rank 2
    9715: lambda has: any_magic(has) and has("cleanse"),                                    # Arena Rank 3
    9720: lambda has: any_magic(has) and has("cleanse") and has("aoe_heal") and has("revive"),  # Arena Rank 4
    # Round 135: the Chamber of Arms' first awakenings, from the dump's weaknesses.
    9932: lambda has: has("lightning"),                                                     # Aldhafera
    # Absorbs water and light.
    9929: lambda has: has("dark"),                                                          # Tegmine
    9927: lambda has: has("water") or has("dark"),                                          # Alhena
    # Earth does nothing to it.
    9922: lambda has: has("fire"),                                                          # Sheratan
    # Absorbs ice.
    9945: lambda has: has("fire"),                                                          # Nunki
    # Light does nothing to it.
    9934: lambda has: has("dark"),                                                          # Vindemiatrix
    # Dark does nothing to it.
    9940: lambda has: has("light"),                                                         # Brachium
    9924: lambda has: has("lightning"),                                                     # Elnath
    # Earth does nothing to it.
    9943: lambda has: has("wind"),                                                          # Shaula
    9957: lambda has: has("ice") or has("wind"),                                            # Alpherg
    9954: lambda has: True,                                                                 # Sadalsuud: no weakness
    # Round 218, from the dump. His Cultist is weak to fire and his Warlock to lightning.
    9952: lambda has: has("ice") or has("light"),                                           # Dabih
    # Round 136: the espers, from the dump's weaknesses.
    # Lightning does nothing to it.
    9908: lambda has: has("earth"),                                                         # Ramuh
    # Earth does nothing to it.
    9909: lambda has: has("wind"),                                                          # Titan
    # Fire does nothing to it.
    9910: lambda has: has("water"),                                                         # Ifrit
    # Absorbs ice.
    9911: lambda has: has("fire"),                                                          # Shiva
    9913: lambda has: has("lightning"),                                                     # Odin's Shadow
    # Round 153: no weakness; Megaflare hits the whole party.
    9914: lambda has: has("aoe_heal") and has("revive"),                                    # Bahamut
}


def party_in_hand(world: FFResonanceWorld, state: CollectionState) -> set[int]:
    party = set(world.starting_party)
    if world.options.shuffle_party_members:
        party |= {unit for unit in PARTY_MEMBERS if state.has(ITEMS[UNIT_ITEM_BASE + unit]["name"], world.player)}
    return party


def has_airship(world: FFResonanceWorld, state: CollectionState) -> bool:
    return bool(world.options.start_with_airship) or state.has(AIRSHIP, world.player)


def reaches_continents(world: FFResonanceWorld, state: CollectionState, count: int) -> bool:
    """Round 204 (the user): an unlock counts once its continent can be reached. On foot from Gronoa,
    four unlocks and no Airship put tier C bosses in logic with one continent to level on. Only for
    location rules: an entrance's rule would need an indirect condition for each continent."""
    return sum(state.can_reach_region(continent, world.player) for continent in CONTINENT_UNLOCKS) >= count


def awakening(world: FFResonanceWorld, state: CollectionState) -> int:
    level = 0
    for name in AWAKENING_ITEMS:
        if not state.has(name, world.player, AWAKENING_COPIES):
            break
        level += 1
    return level


def mechamog_scan(world: FFResonanceWorld, state: CollectionState) -> bool:
    if LID not in party_in_hand(world, state):
        return False
    return all(any(has_airship(world, state) if area == AIRSHIP_AREA else state.can_reach_region(area, world.player)
                   for area in places) for places in MECHABO_UNLEASHED["steps"])


def has_capability(world: FFResonanceWorld, state: CollectionState, capability: str, level: int) -> bool:
    """Whether the party can do `capability` in a fight at `level`: a party member who has learned
    it by then, a Vision awake enough, or shop gear someone in the party can wear (bought, or
    received when the shops do not restock)."""
    if capability in ELEMENTS:
        return any(has_capability(world, state, f"{capability}_{kind}", level) for kind in ("physical", "magic"))
    party = party_in_hand(world, state)
    if skills_shuffled(world):
        if any(skill["unit"] in party and skill["level"] <= level and skill_held(world, state, skill)
               for skill in world.skills_by_capability.get(capability, ())):
            return True
    elif capability == MECHAMOG_SCAN:
        return mechamog_scan(world, state)
    elif any(unit in party and learned <= level for unit, learned in CAPABILITIES[capability]["party"].items()):
        return True
    if capability == MECHAMOG_SCAN:
        return False
    sources = CAPABILITIES[capability]
    awake = awakening(world, state)
    shuffled = awakening_shuffled(world)
    if any(state.has(ITEMS[ap_id]["name"], world.player)
           and (awakening_held(world, state, ap_id, needed) if shuffled else needed <= awake)
           for ap_id, needed in world.vision_sources.get(capability, {}).items()):
        return True
    if gear_from_pool(world):
        return any(party.intersection(gear["who"]) and state.has(GEAR_ITEMS[item], world.player)
                   for item, gear in sources["gear"].items())
    return any(party.intersection(gear["who"]) and any(
        has_airship(world, state) if area == AIRSHIP_AREA else state.can_reach_region(area, world.player)
        for area in gear["shops"]) for gear in sources["gear"].values())


# Round 226 (idea 30): the level a Librasanity scan counts Libra from. A deal can put it far up a
# member's level table; past this, only the Visions that hold it count.
LIBRA_LEVEL = 20


def libra_sources(world: FFResonanceWorld, visions: list[int]) -> bool:
    """Whether the seed gives Libra to a member by LIBRA_LEVEL, or to one of its `visions`."""
    members = PARTY_MEMBERS if world.options.shuffle_party_members else world.starting_party
    return (any(skill["unit"] in members and skill["level"] <= LIBRA_LEVEL
                for skill in world.skills_by_capability.get("libra", ()))
            or not world.vision_sources.get("libra", {}).keys().isdisjoint(visions))


def libra_is_item(world: FFResonanceWorld) -> bool:
    """Round 227 (the user): the Libra item is the seed's only Libra, so no one scans before it comes."""
    return bool(world.options.librasanity
                and world.options.librasanity_libra.value == world.options.librasanity_libra.option_item)


def can_scan(world: FFResonanceWorld, state: CollectionState) -> bool:
    mode = world.options.librasanity_libra
    if mode.value == mode.option_everyone:
        return True
    if mode.value == mode.option_item:
        return state.has(ITEMS[LIBRA_ITEM]["name"], world.player)
    return has_capability(world, state, "libra", LIBRA_LEVEL)


def boss_rule(world: FFResonanceWorld, group: int):
    """The rule for beating a boss. Party sizes above what the seed can give (party members not
    shuffled) count as the most it can. Round 167 (the user): the party asked for needs as many
    Visions, one each, as a tester met Behemoth in logic with none. A seed has at least 18."""
    tier, level = BOSS_TIER[group], BOSS_LEVEL[group]
    members, continents, wants_airship = TIER_NEEDS[tier]
    if group in MULTI_ACTION:
        members = min(members + 1, MULTI_ACTION_MOST)
    player = world.player
    most = len(PARTY_MEMBERS) if world.options.shuffle_party_members else len(world.starting_party)
    members = min(members, most)
    extra = max(0, members - len(world.starting_party))
    airship = wants_airship and not world.options.start_with_airship
    baseline, needs = TIER_BASELINE[tier], BOSS_NEEDS.get(group, lambda has: True)

    def beat(state: CollectionState) -> bool:
        if not (state.has_group("Party Members", player, extra)
                and state.has_group("Visions", player, members)
                and (not airship or state.has(AIRSHIP, player))
                and reaches_continents(world, state, continents)):
            return False
        has = lambda capability: has_capability(world, state, capability, level)
        return baseline(has) and needs(has)

    return beat

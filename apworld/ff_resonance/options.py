from dataclasses import dataclass

from Options import (Choice, DeathLink, DefaultOnToggle, OptionCounter, OptionGroup, OptionSet, PerGameCommonOptions, Range, Toggle,
                     Visibility)

from .data import BOSSES, CHESTS, CRYSTALS, FORGE, RADAR, SHINIES, SIDE_QUESTS, TABLET_SHINIES, SHOPS


class Goal(Choice):
    """
    Win condition.
    final_boss: beat the final boss atop Crystal Tower. You need the number of characters, visions
    and fragments set by the other options.
    tablet_shards: collect the required number of Tablet Shards.
    """
    display_name = "Goal"
    option_tablet_shards = 0
    option_final_boss = 1
    alias_story_checkpoint = 1
    default = 1


FRAGMENT_BOSSES = len(BOSSES)   # every boss gives one (round 97)


class TabletShardsRequired(Range):
    """Tablet Shards needed for the tablet_shards goal (out of 99)."""
    display_name = "Tablet Shards Required"
    range_start = 1
    range_end = 99
    default = 50


class FinalBossCharacters(Range):
    """
    Party members needed to unlock the top of Crystal Tower (including your starting party).
    """
    display_name = "Final Boss Characters"
    range_start = 0
    range_end = 8
    default = 6


class FinalBossVisions(Range):
    """Visions needed to unlock the top of Crystal Tower."""
    display_name = "Final Boss Visions"
    range_start = 0
    range_end = 26
    default = 14


class FinalBossFragments(Range):
    """
    Crystal Fragments needed to unlock the top of Crystal Tower. Awarded by story bosses, cave
    masters, optional bosses, espers, and enabled Arena/Chamber of Arms fights. If your options
    make it impossible to get enough fragments, the generator will cap the number at what's available.
    """
    display_name = "Final Boss Fragments"
    range_start = 0
    range_end = FRAGMENT_BOSSES
    default = 25


class StartingContinent(Choice):
    """
    Starting continent; others unlock via continent Unlock items.
    """
    display_name = "Starting Continent"
    option_grandshelt = 0
    option_lanzelt = 1
    option_kolobos = 2
    option_dirnado = 3
    option_olderion = 4
    option_zoldaad = 5
    option_mysidia = 6
    option_gronoa = 7
    option_pharm = 8
    default = "random"


class StartingRoster(Range):
    """
    Starting party size. Remaining members are items when shuffle_party_members is on.
    """
    display_name = "Starting Roster"
    range_start = 1
    range_end = 4
    default = 2


class StartingCharacter(Choice):
    """A party member at the start. Only the first starting_roster of these four count."""
    option_rain = 1001
    option_lasswell = 1002
    option_fina = 1003
    option_lid = 1004
    option_nichol = 1005
    option_archwitch_fina = 1006
    option_jake = 1007
    option_sakura = 1008

    @classmethod
    def from_text(cls, text: str) -> "StartingCharacter":
        # So a yaml can say "Archwitch Fina" as well as "archwitch_fina".
        return super().from_text(text.strip().replace(" ", "_"))


class StartingCharacter1(StartingCharacter):
    """Slot 1 member."""
    display_name = "Starting Character 1"
    default = "random"


class StartingCharacter2(StartingCharacter):
    """Slot 2 member (if starting_roster >= 2); duplicates handled automatically."""
    display_name = "Starting Character 2"
    default = "random"


class StartingCharacter3(StartingCharacter):
    """Slot 3 member (if starting_roster >= 3); duplicates handled automatically."""
    display_name = "Starting Character 3"
    default = "random"


class StartingCharacter4(StartingCharacter):
    """Slot 4 member (if starting_roster is 4); duplicates handled automatically."""
    display_name = "Starting Character 4"
    default = "random"


# The location options are always on for players; they stay settable for test seeds.
class IncludeShinies(DefaultOnToggle):
    """The shining spots on the world map are locations."""
    display_name = "Include Shinies"
    visibility = Visibility.none


class IncludeTabletShards(DefaultOnToggle):
    """The shinies that hold a Tablet Shard are locations, and the 99 shards are items."""
    display_name = "Include Tablet Shards"
    visibility = Visibility.none


class IncludeCrystals(DefaultOnToggle):
    """The crystals in the Sanctums of Light are locations."""
    display_name = "Include Crystals"
    visibility = Visibility.none


class IncludeBosses(DefaultOnToggle):
    """
    Boss fights are locations. Every story boss, cave master, optional boss and esper holds a
    shuffled item, and gives a Crystal Fragment too.
    """
    display_name = "Include Bosses"
    visibility = Visibility.none


class IncludeRadarTreasures(DefaultOnToggle):
    """
    Adds the 13 sea radar treasures as checks, and 3 Progressive Radars to the pool to find them.
    Requires Airship.
    """
    display_name = "Include Radar Treasures"


class IncludeSideQuests(DefaultOnToggle):
    """
    Adds 28 quest-log rewards (character, vision, town, and Mog Tag) as checks, plus bonus
    rewards as extra checks.
    """
    display_name = "Include Side Quests"


class ArenaRanks(Range):
    """
    Number of Colosseum Arena ranks (from rank 1) turned into checks (first-clear item + Fragment
    plus all 5 first-time battle rewards).
    """
    display_name = "Arena Ranks"
    range_start = 0
    range_end = 4
    default = 2


class IncludeChamberOfArms(Toggle):
    """
    Adds first-awakening checks + Crystal Fragments for pedestals whose base weapon is a check.
    Base weapons become progression items; awakened weapons are added to the pool.
    """
    display_name = "Include Chamber of Arms"


class IncludeMerchantShips(Toggle):
    """
    Adds the 4 one-time merchant ship purchases as checks. Requires Airship; costs 35k-60k gil
    (untracked by logic).
    """
    display_name = "Include Merchant Ships"


class Shopsanity(Toggle):
    """
    Turns ~430 reachable shop slots (towns, airship, Colosseum) into checks showing their AP item
    for shop_price_min..shop_price_max gil; original items move to the pool and restock afterward
    unless restock_shop is off. Logic ignores gil. Colosseum slots need Arena ranks cleared for
    Proofs of Victory; slots past arena_ranks are filler.
    """
    display_name = "Shopsanity"


class ShopPriceMin(Range):
    """
    Min price for shopsanity slots (rounded to 10 gil); swaps with max if higher.
    """
    display_name = "Shop Price Min"
    range_start = 0
    range_end = 250000
    default = 500


class ShopPriceMax(Range):
    """
    Max price for shopsanity slots. See shop_price_min.
    """
    display_name = "Shop Price Max"
    range_start = 0
    range_end = 250000
    default = 3000


class RestockShop(DefaultOnToggle):
    """
    If true, bought shopsanity slots restock their original item afterward. If false, slots stay
    gone and logic only counts shop gear once received.
    """
    display_name = "Restock Shop"


class Librasanity(Toggle):
    """
    Adds 246 checks: one for each enemy you can meet in random battles. Cast Libra on an enemy to
    scan it. The check is sent after the battle, whether you win or run. Bosses don't count.
    """
    display_name = "Librasanity"


class ExcludeRareScans(DefaultOnToggle):
    """
    Eight enemies show up in fewer than one battle in ten. True = their Librasanity checks only hold
    filler. False = they can hold anything, so you may have to hunt one down to finish.
    """
    display_name = "Exclude Rare Scans"


class LibrasanityLibra(Choice):
    """
    Who can cast Libra with librasanity on.
    everyone: every party member knows it from the start.
    item: nobody has Libra, Nichol and the Visions included, until the one Libra item in the pool
    arrives. It teaches every party member. No enemy can be scanned before it.
    vanilla: only those who have it in the game, Nichol and five Visions. If your skill or Vision
    options move it, it goes where they put it.
    """
    display_name = "Librasanity Libra"
    option_everyone = 0
    option_item = 1
    option_vanilla = 2
    default = 0


class StartWithEnemiesScanned(Toggle):
    """
    Start with every enemy scanned, bosses too, so you always see HP and weaknesses. Does nothing
    with librasanity on.
    """
    display_name = "Start With Enemies Scanned"


class IncludeAileensForge(Toggle):
    """
    Adds 8 checks on Aileen's airship forge.
    """
    display_name = "Include Aileen's Forge"


class HideQuestRewards(Toggle):
    """
    Masks quest rewards as ??? on the Quests screen instead of showing color-coded item names.
    Only applies when include_side_quests is on.
    """
    display_name = "Hide Quest Rewards"


class PriorityBosses(DefaultOnToggle):
    """
    Marks cave masters and optional bosses (Dragon's Maw x2, Antlion) as priority locations for
    progression items. Excludes Sephiroth.
    """
    display_name = "Priority Cave Masters"


class PriorityStoryBosses(DefaultOnToggle):
    """
    Marks story bosses as priority locations.
    """
    display_name = "Priority Story Bosses"


class PriorityEspers(DefaultOnToggle):
    """
    Marks the 6 esper fights (Ramuh, Titan, Ifrit, Shiva, Odin's Shadow, Bahamut) as priority
    locations.
    """
    display_name = "Priority Espers"


class ExcludedRegions(OptionSet):
    """
    Regions where you only find your own filler items, never anything another player needs. Use
    this for areas you do not want to play.
    """
    display_name = "Excluded Regions"
    valid_keys = sorted({loc["region"] for loc in CHESTS + SHINIES + CRYSTALS + TABLET_SHINIES + BOSSES + RADAR
                          + SIDE_QUESTS + FORGE + SHOPS})


class ShufflePartyMembers(DefaultOnToggle):
    """
    Non-starting party members become items and join at your party's average level. False = stuck
    with your starting crew.
    """
    display_name = "Shuffle Party Members"


class ShuffleVisions(DefaultOnToggle):
    """
    All 26 visions become items. False = start with Tronn and Leah; others stay in Sanctums/world.
    """
    display_name = "Shuffle Visions"


class ShuffleKeyItems(DefaultOnToggle):
    """
    Shuffles key items (keys, key cards, quest items, Colosseum proofs) into the pool.
    """
    display_name = "Shuffle Key Items"


class ShuffleSummons(DefaultOnToggle):
    """
    All 9 espers (Siren, Ramuh, Titan, Ifrit, Shiva, Odin, Carbuncle, Leviathan, Bahamut) become
    items, and Carbuncle's Ruby Fragments quest becomes a check. False = vanilla fights/quests.
    """
    display_name = "Shuffle Summons"


class StartWithChocobo(DefaultOnToggle):
    """
    Start with the Chocobo.
    """
    display_name = "Start With Chocobo"


class StartingGil(Range):
    """
    The amount of gil you start with.
    """
    display_name = "Starting Gil"
    range_start = 0
    range_end = 999999
    default = 5000


class StartWithAirship(Toggle):
    """
    Start with the Airship. If false, the Airship is an item, and until you find it you gotta use
    the ferries and bridges.
    """
    display_name = "Start With Airship"


class ExtraMagicite(Range):
    """
    Adds extra Magicite (even split of Shards, Magicite, Crysts) in place of cheap consumables.
    """
    display_name = "Extra Magicite"
    range_start = 0
    range_end = 30
    default = 9


class EarlyHealingVision(DefaultOnToggle):
    """
    Places something that heals early in your own world: a vision that can cast Cure or Esuna
    (with shuffle_visions on), or a healing skill for one of your starting characters (with
    shuffle_party_skills on). Does nothing with both of those off.
    """
    display_name = "Early Healing Vision"


class TrapChance(Range):
    """
    Percent of your filler items that become traps. When you receive a trap, an enemy casts it on your
    party in your next battle, bosses included. Each battle has one trap at most; the rest wait.
    0 = no traps.
    """
    display_name = "Trap Chance"
    range_start = 0
    range_end = 100
    default = 0


class TrapWeights(OptionCounter):
    """
    How often each trap turns up, compared with the others: 20 is twice as often as 10, and 0 leaves
    that trap out. Does nothing with trap_chance at 0.
    """
    display_name = "Trap Weights"
    min = 0
    max = 100
    default = {"Bad Breath Trap": 10, "Berserk Trap": 10, "Blind Trap": 10, "Confusion Trap": 10,
               "Debrave Trap": 10, "Defaith Trap": 10, "Deprotect Trap": 10, "Deshell Trap": 10,
               "Poison Trap": 10, "Silence Trap": 10, "Sleep Trap": 10, "Slow Trap": 10}
    valid_keys = list(default)


class ShufflePartySkills(Choice):
    """
    off: characters learn their skills by level, as in the base game.
    vanilla: each skill a character learns by level is a check. When the character reaches that
    level, the check is sent. They can only use the skill once its item arrives. Limit Bursts are
    never shuffled. The skills Lid gets from the Mechabo quests become items too.
    chaos: as vanilla, but the skills are dealt out among the characters first, so they learn each
    other's skills: "Sakura: Tackle" teaches Sakura Rain's Tackle. Everyone keeps as many
    skills as before, and no one gets the same skill twice. Limit Bursts, the Mechabo quest skills
    and Archwitch Fina's Witching Hour stay with their character.
    """
    display_name = "Shuffle Party Skills"
    option_off = 0
    option_vanilla = 1
    option_chaos = 2
    default = 0


class PartySkillLevelCutoff(Range):
    """
    With shuffle_party_skills on, skills learned past this level are not shuffled: characters
    learn them by level as usual. 61 shuffles every skill.
    """
    display_name = "Party Skill Level Cutoff"
    range_start = 1
    range_end = 61
    default = 40


class PartySkillItems(Choice):
    """
    one_per_skill: each skill is its own item, such as "Rain: Tackle".
    progressive: each character has a Progressive skill item. Each copy teaches that character's
    next skill, in the order they learn them by level.
    The six skills Lid gets from the Mechabo quests have no level, so each is always its own item,
    such as "Lid: Mechamog Scan".
    """
    display_name = "Party Skill Items"
    option_one_per_skill = 0
    option_progressive = 1
    default = 0


class ShuffleVisionAwakening(Choice):
    """
    off: Visions awaken at the moogle with Magicite, as in the base game.
    vanilla: each Vision's awakenings 1 to 3 are checks, sent when the moogle awakens it. An
    awakening's item switches its skills on, stars or not. Until the item arrives, that level holds
    only a copy of one of the Vision's own skills. The skills a Vision has before any awakening are
    never shuffled.
    chaos: as vanilla, but every Vision skill is dealt out among the Visions first, the skills they
    have before any awakening too. Actives go to active slots and passives to passive slots. A passive
    that only works with its own Vision's skills, such as Amelia's Dual Guns, stays on its Vision.
    """
    display_name = "Shuffle Vision Awakening"
    option_off = 0
    option_vanilla = 1
    option_chaos = 2
    default = 0


class VisionAwakeningItems(Choice):
    """
    progressive: each Vision has a Progressive awakening item. Each copy switches on its next
    awakening's skills, in order.
    one_per_level: each awakening is its own item, such as "Amelia: Awakening 2".
    """
    display_name = "Vision Awakening Items"
    option_progressive = 0
    option_one_per_level = 1
    default = 0


class ShuffleMasteryRanks(Choice):
    """
    off: characters earn a Vision's Mastery Rank skills with MRP, as in the base game.
    vanilla: each Mastery Rank that teaches a skill (1, 3, 5, 7 and 9) is a check, sent when a
    character reaches it. The skill comes with the rank's item and works at any rank. Until then,
    the rank teaches nothing. Ranks that raise stats don't change.
    chaos: as vanilla, but the skills of every rank up to the cutoff are dealt out among the Visions
    first. The deal is the same for every character. Bartz keeps Dual Spellblade, which only works
    with his own skills.
    """
    display_name = "Shuffle Mastery Ranks"
    option_off = 0
    option_vanilla = 1
    option_chaos = 2
    default = 0


class MasteryRankChecks(Choice):
    """
    any_character: the first character to reach a rank with a Vision sends its check. The rank's
    item, such as "Camille: Mastery Rank 5", works for everyone who equips that Vision.
    each_character: every character earns every rank on their own, and each has their own items,
    such as "Camille: Mastery Rank 5 (Lid)". This is for very long seeds. With every character and
    Vision in the seed, it adds 832 checks at the default cutoff.
    """
    display_name = "Mastery Rank Checks"
    option_any_character = 0
    option_each_character = 1
    default = 0


class MasteryRankItems(Choice):
    """
    one_per_rank: each rank is its own item, such as "Camille: Mastery Rank 5".
    progressive: each Vision has a Progressive Mastery Rank item. Each copy teaches the skill of its
    next rank, in order. With each_character, every character has their own, such as "Progressive
    Camille Mastery Rank (Lid)".
    """
    display_name = "Mastery Rank Items"
    option_one_per_rank = 0
    option_progressive = 1
    default = 0


class MasteryRankCutoff(Range):
    """
    With shuffle_mastery_ranks on, ranks past this one are not shuffled: characters earn their
    skills with MRP as usual. Rank 7 takes about 1,200 MRP with a Vision, and rank 9 about 5,000.
    """
    display_name = "Mastery Rank Cutoff"
    range_start = 1
    range_end = 9
    default = 7


class MixedSkillChaos(Toggle):
    """
    Deals the characters' skills and the Visions' skills out from one pool, so Rain might learn a
    Vision's Blade Dance, and Cloud might come with Fina's Arcane Guard. It sets shuffle_party_skills
    and shuffle_vision_awakening to chaos, whatever you chose for them. With shuffle_mastery_ranks on,
    the rank skills join the pool too.
    A character can learn passives this way. Those are always on and cost no AP. Signature moves, such as
    Cloud's Braver, always go to a Vision, since a character has no way to use them. Whatever chaos never
    moves, such as Limit Bursts and Amelia's Dual Guns, doesn't move here either.
    """
    display_name = "Mixed Skill Chaos"


class FFRDeathLink(DeathLink):
    """
    When your whole party falls in a battle, every other player with death_link on dies too. When
    one of them dies, an enemy hits your party in a battle, as death_link_mode sets. If you are in
    a battle, it happens at once. Anywhere else (the field, a town, a menu or a scene), it waits
    for your next battle. Your game sends at most one DeathLink per battle.
    """
    display_name = "Death Link"


class DeathLinkMode(Choice):
    """
    What a DeathLink from another player does to your party.
    death: an enemy casts Execution on your party, and you lose the battle.
    doom: an enemy casts Doom on your party. Each member falls after three of their own turns
    unless you win the battle first. Nullify Doom protects a member.
    hp_loss: the next enemy to act uses Knockdown, which takes death_link_hp_loss percent of each
    member's max HP. A member with less HP than that is knocked out.
    The skill's name shows as "DeathLink: <name>" in the battle. When a DeathLink costs you the battle, Retry is greyed out on the game over screen, so you load
    a save or go back to the title.
    """
    display_name = "Death Link Mode"
    option_death = 0
    option_doom = 1
    option_hp_loss = 2
    default = 0


class DeathLinkHpLoss(Range):
    """
    With death_link_mode hp_loss: how much of each party member's max HP a DeathLink takes, in
    percent.
    """
    display_name = "Death Link HP Loss"
    range_start = 1
    range_end = 99
    default = 30


class MusicShuffle(Choice):
    """
    Shuffles the game's music: map music among map music, and battle music among battle music.
    Only your Archipelago save is changed; your own saves keep the game's music.
    off: the game's own music.
    per_track: each track is swapped for another one, the same one wherever it plays, for the
    whole game. The seed picks the swaps.
    every_area: new music each time you enter an area, so going back and forth between two places
    plays something new each time. The battles in an area share one battle theme, and the next area
    rolls again.
    """
    display_name = "Music Shuffle"
    option_off = 0
    option_per_track = 1
    option_every_area = 2
    alias_false = 0
    alias_true = 1
    default = 0


@dataclass
class FFResonanceOptions(PerGameCommonOptions):
    goal: Goal
    tablet_shards_required: TabletShardsRequired
    final_boss_characters: FinalBossCharacters
    final_boss_visions: FinalBossVisions
    final_boss_fragments: FinalBossFragments
    starting_continent: StartingContinent
    starting_roster: StartingRoster
    starting_character_1: StartingCharacter1
    starting_character_2: StartingCharacter2
    starting_character_3: StartingCharacter3
    starting_character_4: StartingCharacter4
    start_with_chocobo: StartWithChocobo
    start_with_airship: StartWithAirship
    starting_gil: StartingGil
    include_shinies: IncludeShinies
    include_crystals: IncludeCrystals
    include_tablet_shards: IncludeTabletShards
    include_bosses: IncludeBosses
    include_radar_treasures: IncludeRadarTreasures
    include_side_quests: IncludeSideQuests
    hide_quest_rewards: HideQuestRewards
    include_aileens_forge: IncludeAileensForge
    arena_ranks: ArenaRanks
    include_chamber_of_arms: IncludeChamberOfArms
    include_merchant_ships: IncludeMerchantShips
    shopsanity: Shopsanity
    shop_price_min: ShopPriceMin
    shop_price_max: ShopPriceMax
    restock_shop: RestockShop
    librasanity: Librasanity
    exclude_rare_scans: ExcludeRareScans
    librasanity_libra: LibrasanityLibra
    start_with_enemies_scanned: StartWithEnemiesScanned
    priority_bosses: PriorityBosses
    priority_story_bosses: PriorityStoryBosses
    priority_espers: PriorityEspers
    excluded_regions: ExcludedRegions
    shuffle_party_members: ShufflePartyMembers
    shuffle_visions: ShuffleVisions
    shuffle_key_items: ShuffleKeyItems
    shuffle_summons: ShuffleSummons
    extra_magicite: ExtraMagicite
    early_healing_vision: EarlyHealingVision
    shuffle_party_skills: ShufflePartySkills
    party_skill_level_cutoff: PartySkillLevelCutoff
    party_skill_items: PartySkillItems
    shuffle_vision_awakening: ShuffleVisionAwakening
    vision_awakening_items: VisionAwakeningItems
    shuffle_mastery_ranks: ShuffleMasteryRanks
    mastery_rank_checks: MasteryRankChecks
    mastery_rank_items: MasteryRankItems
    mastery_rank_cutoff: MasteryRankCutoff
    mixed_skill_chaos: MixedSkillChaos
    trap_chance: TrapChance
    trap_weights: TrapWeights
    death_link: FFRDeathLink
    death_link_mode: DeathLinkMode
    death_link_hp_loss: DeathLinkHpLoss
    music_shuffle: MusicShuffle


option_groups = [
    OptionGroup("Goal", [Goal, TabletShardsRequired, FinalBossCharacters, FinalBossVisions, FinalBossFragments]),
    OptionGroup("Start", [StartingContinent, StartingRoster, StartingCharacter1, StartingCharacter2,
                          StartingCharacter3, StartingCharacter4, StartWithChocobo,
                          StartWithAirship, StartingGil, StartWithEnemiesScanned]),
    OptionGroup("Locations", [IncludeRadarTreasures, IncludeSideQuests, HideQuestRewards, IncludeAileensForge, ArenaRanks, IncludeChamberOfArms,
                              IncludeMerchantShips, PriorityBosses, PriorityStoryBosses, PriorityEspers,
                              ExcludedRegions]),
    OptionGroup("Sanities", [Shopsanity, ShopPriceMin, ShopPriceMax, RestockShop, Librasanity, ExcludeRareScans,
                             LibrasanityLibra]),
    OptionGroup("Items", [ShufflePartyMembers, ShuffleVisions, ShuffleKeyItems, ShuffleSummons, ExtraMagicite, EarlyHealingVision]),
    OptionGroup("Party Skills", [ShufflePartySkills, PartySkillLevelCutoff, PartySkillItems]),
    OptionGroup("Vision Awakening", [ShuffleVisionAwakening, VisionAwakeningItems]),
    OptionGroup("Mastery Ranks", [ShuffleMasteryRanks, MasteryRankChecks, MasteryRankItems, MasteryRankCutoff]),
    OptionGroup("Mixed Skills", [MixedSkillChaos]),
    OptionGroup("Traps", [TrapChance, TrapWeights]),
    OptionGroup("Death Link", [FFRDeathLink, DeathLinkMode, DeathLinkHpLoss]),
    OptionGroup("Cosmetics", [MusicShuffle]),
]

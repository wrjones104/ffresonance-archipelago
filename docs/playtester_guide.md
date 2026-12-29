# Playtester guide

Thanks for helping test the Final Fantasy Resonance Archipelago randomizer. This is an early playtest of the open-world mode. I'm after broad feedback: how a full run feels, where logic or progression breaks, and whether anything crashes.

## What's in this build

**New Game (Archipelago)** on the title screen skips the main story and starts you in the open world, on your starting continent with your starting party. A locked continent has no airship landings, its bridges are blocked and its ferry routes are closed until you receive its Unlock item.

This build needs the 2026-12-10 update, the game's first patch. Steam installs it for you.

The location pool has treasure chests, world-map shinies, Tablet Shard shinies, Sanctum crystals, story and cave bosses, airship radar treasures, and the rewards of 28 side quests from the quest log (on by default since v0.33.0). `include_aileens_forge` adds Aileen's forge on the airship deck. Depending on your YAML, party members, visions, key items, the Chocobo, the Airship and Progressive Radars can all be shuffled.

There are two goals:
- `final_boss`: collect enough party members, visions and Crystal Fragments (every boss gives one) to open the top of the Crystal Tower, then beat the final boss.
- `tablet_shards`: receive the required number of Tablet Shards.

Universal Tracker works if you want to see what's in logic while you play. There's also a PopTracker map tracker (beta) that puts every check on the game's maps and follows you as you move: see [docs/poptracker.md](poptracker.md).

Things to know, some still in progress:
- A few NPCs and pickup spots that hold key items or visions in the base game aren't shuffled yet. They still give their normal contents, so you might get a key item or vision you already received from the multiworld. A quest's own fetch items (Ruby Fragments and the like) also stay where they are.
- The espers (Ramuh, Titan, Ifrit, Shiva, Odin's Shadow and Bahamut) are always boss locations, along with the story bosses, cave masters and optional bosses. The Gaia Hammer is in the pool and the Arena doesn't give it anymore, so keep it in your bag for Titan's rock. Bahamut shows up on the airship once the other espers' fights and quests are done.
- With `shuffle_summons` on (the default), all nine esper summons are items in the pool and Carbuncle's quest (the Ruby Fragments) is a location. With it off, you get each summon by beating its esper or finishing its quest, as in the base game.
- `shuffle_party_skills` (off by default) makes each skill a character learns by level a location. Reaching the level sends the check, and the character can only use the skill once its item arrives. Limit Bursts aren't shuffled, and the skills Lid gets from the Mechabo quests become items too. Skills learned past `party_skill_level_cutoff` (40 by default) are learned as usual. With `party_skill_items: progressive`, each character has one Progressive skill item that teaches their skills in level order.
- `shuffle_party_skills: chaos` deals the skills out among the characters before they're shuffled, so "Sakura: Tackle" teaches Sakura Rain's Tackle. Everyone keeps as many skills as before, and nobody gets the same one twice. Limit Bursts, the Mechabo quest skills and Archwitch Fina's Witching Hour stay put.
- `shuffle_vision_awakening` (off by default) makes each Vision's awakenings 1 to 3 locations. Awakening a Vision at the moogle still costs Magicite and sends the check. The Vision gets that awakening's skills as soon as the item arrives, even before the moogle awakens it. Those levels show locked again while the moogle's awakening screen is open. Until the item arrives, that level only shows a copy of one of the Vision's own unawakened skills. On a Vision's stars, gold means you awakened it at the moogle and a small blue star in the middle means that awakening's item has arrived, so a gray star with a blue center has skills you can use but hasn't been awakened yet. In a Vision's Awakening Level tab, the item each check holds sits beside that level's stars, with the Archipelago logo, and lights up once you've awakened it. With `vision_awakening_items: progressive` (the default), each Vision has one Progressive awakening item that switches its awakenings on in order.
- `shuffle_vision_awakening: chaos` deals every Vision skill out among the Visions before they're shuffled, unawakened ones too. Actives only go to active slots and passives to passive slots, and no Vision gets the same skill twice. Passives that only work with their own Vision's skills stay put, like Amelia's Dual Guns or Zidane's Steal passives.
- `shuffle_mastery_ranks` (off by default) makes each Vision's Mastery Ranks 1, 3, 5, 7 and 9 locations. Earning the MRP for a rank sends the check, and the rank's skill comes with its item. The skill works at any rank. Ranks that raise stats don't change, and neither do the ranks past `mastery_rank_cutoff` (7 by default).
- `mastery_rank_checks` picks who earns those checks. With `any_character` (the default, 104 locations), the first character to reach a rank sends it, and the item works for everyone who equips the Vision. With `each_character` (832 locations with all the Visions and characters), everyone earns every rank on their own, and "Camille: Mastery Rank 5 (Lid)" only works for Lid. Once you have a skill, you can equip it in the abilities menu for its AP cost and use it without wearing the Vision.
- `shuffle_mastery_ranks: chaos` deals the rank skills up to the cutoff out among the Visions before they're shuffled, so Camille's rank 5 might teach Wilhelm's Guard. The deal is the same for every character. Bartz keeps Dual Spellblade, since it only works with his own skills.
- `mixed_skill_chaos` (off by default) deals the characters' skills and the Visions' skills out from one pool. It sets `shuffle_party_skills` and `shuffle_vision_awakening` to chaos, whatever you picked for them. The Mastery Rank skills join the pool only if `shuffle_mastery_ranks` is on, because that option adds so many checks. Any slot can hold an active or a passive. A passive a character learns is always on and costs no AP. Signature moves, such as Cloud's Braver, always go to a Vision, and every Vision still starts with at least one active skill. Whatever the other chaos options leave alone stays put here too.
- A Vision's Mastery Bonuses list shows both sides of the shuffle. The skills come first: lit once you have the item, dim with a lock until then. Each check sits at its rank with the Archipelago logo and the item it holds, and lights up once the rank is reached. With `each_character`, the list is for the character you opened it from.
- With skills shuffled, the Level Up window after a battle lists what each skill check holds, with the Archipelago logo, in place of the skill's name. The same list is under **Checks** in each character's skills menu, in **Equipment & Abilities**.
- Look at a locked chest in the Oblivion Palace to see which item it holds, as in the base game.
- The default yaml (since round 166) starts you on foot on a random continent with two random party members, and makes the Airship an item. The tower needs 14 visions, and story bosses are priority locations.
- `starting_gil` sets the gil a new Archipelago game starts with: 5,000 by default, where the game gives you 1,000.
- `shopsanity` turns every open shop slot into a location. Each slot's price is picked between `shop_price_min` and `shop_price_max` (500 to 3,000 gil by default). With `restock_shop` off, a slot you've bought from never sells its own item again.
- `librasanity` (off by default) adds 246 locations, one for each enemy you can meet in random battles. Cast Libra on it, then win or run. The check goes out when you're back on the field. If you lose the battle, you have to scan the enemy again. Bosses don't count.
- `exclude_rare_scans` (on by default) keeps filler on the eight enemies that show up in fewer than one battle in ten. Turn it off if you like the hunt: those scans can then hold anything, even an item you need to finish.
- `librasanity_libra` picks who can cast Libra: `everyone` from the start (the default), `item`, or `vanilla`, only Nichol and the five Visions that have it. With `item`, nobody has Libra until the Libra item arrives, not even Nichol or those Visions, so you can't scan anything before it. Then everyone learns it. The chaos options deal another skill in Libra's place. `ffrap_libra` in the console writes the enemies you have left to the log.
- Filler can be MRP now. Each party member gets it for the Vision they're wearing when it arrives. If nobody wears one, you get gil instead.
- `trap_chance` (5 by default) turns that percent of your filler into traps, and 0 means no traps. With the default options there are about 165 filler items, so 5 gives you around 8 traps and 20 around 33. With `librasanity` on, 5 is around 20. An enemy casts the trap on your party in your next battle, one trap a battle, bosses included. `trap_weights` has a line for each trap: Bad Breath, Berserk, Blind, Confusion, Debrave, Defaith, Deprotect, Deshell, Poison, Silence, Sleep and Slow. Set one to 0 to leave it out. Loading an older save doesn't bring back a trap that already went off.
- `start_with_enemies_scanned` (off by default) shows every enemy's HP and weaknesses from the start, bosses too. It does nothing with `librasanity` on.
- `arena_ranks` makes the Arena's ranks locations, `include_chamber_of_arms` adds up to twelve Chamber of Arms fights, and `include_merchant_ships` adds the merchant ships' sales. The first two Arena ranks are on by default (since round 166); the other two options are off. A ship's sale still costs its gil.

## Installing a release

Download the `FFRArchipelago` mod zip and `ff_resonance.apworld` from the same release on the [GitHub releases page](https://github.com/wrjones104/ffresonance-archipelago/releases). Tester builds are pre-releases, and GitHub's "Latest" link skips them, so take the newest one from the list. An old mod with a new apworld (or the other way around) breaks things in odd ways: an `[FFRAP]` line near the top of the log names the mod's version and build.

1. If you don't have it yet, install a UE 5.6 build of [UE4SS](https://github.com/UE4SS-RE/RE-UE4SS/releases) into `...\FINAL FANTASY RESONANCE\FFRS\Binaries\Win64\`. The [README](../README.md#1-install-ue4ss) has the details.
2. Extract the `FFRArchipelago` zip into `...\FINAL FANTASY RESONANCE\FFRS\Binaries\Win64\ue4ss\Mods\`, so `enabled.txt`, `Scripts/` and `Assets/` sit directly in `Mods\FFRArchipelago\`.
3. If you're updating in the middle of a seed, replace only `Scripts` and `Assets`. Before a new seed you can delete `ap_in.txt`, `ap_out.txt` and `ap_state.txt` from `Mods\FFRArchipelago\` (keep `seen.tsv` if you have one). A save records its seed and items, so it works on another PC without `/bind`.
4. Install `ff_resonance.apworld` by double-clicking it, or copy it into Archipelago's `custom_worlds` folder over any older copy.
5. Optional: for the map tracker, drop the release's `ffr_poptracker_maps_<version>.zip` into PopTracker's `packs` folder without unzipping it.

## Before you start

- Most other mods haven't been tested with this one, so use them at your own risk.
- If you have `FFRRandomizer`, disable it. If you use `FFRS_QoL` for map markers, leave its encounter rate at `1` and turn off its EXP, Gil, MRP and encounter overrides so they don't clash with `FFRArchipelago`.
- Known conflict: the `ModSettings` Lua mod (`Mods/ModSettings`) can crash the game a second or two after a map change. Turn off **Hint on map load** in its F10 panel, or set `ModSettings : 0` in `Mods/mods.txt`.
- Connect the **Final Fantasy Resonance Client** to the server before you start a new game, and start the run from **New Game (Archipelago)** on the title screen, not the regular **New Game**.
- You can change EXP, Gil, MRP, random encounters, the encounter rate, and enemy and boss scaling at any time, on the **Settings** tab of the **Archipelago** entry in the main menu. Enemies and bosses each have a switch and a strength (`Casual`, `Normal`, `Expert`), and both strengths stack with the game's own difficulty setting. **AP: Custom scaling** replaces the strengths with six sliders: level, HP and power, for enemies and for bosses. **AP: Scaling level cap** (25 to 99) sets the level where scaled enemies and bosses stop growing. Their HP, power and rewards stop there too, so your party keeps getting stronger against them. At 99 there is no cap. **AP: Instant scene skip** (on by default) skips a scene on one press of the skip button (1, or the pad's View button) instead of a hold.
- Scaling doesn't lock anything. With it on, enemies follow your party's level, so no area is out of reach; the **Seed** tab on the same page says whether it's on. What holds you back is continent unlocks, key items, and bosses that logic wants you to be able to beat. Bosses also wait on your progress, by tier:

  | Tier | Party members | Open continents | Visions | Other |
  |---|---|---|---|---|
  | B | 3 | 2 | 3 | |
  | C | 4 | 4 | 4 | |
  | D | 5 | 6 | 5 | the Airship |

  Your starting party counts. A boss that acts twice a turn asks for one more party member and one more Vision, up to 5. Behemoth and the top of the Crystal Tower are tier D.

Play with whatever YAML settings look fun. Different combinations help catch problems I haven't hit yet: `final_boss` or `tablet_shards`, starting with or without the Airship or Chocobo, different starting continents and party sizes, solo or multiworld.

## What to look out for and report

### 1. Enemy and boss scaling

By default, enemy levels and stats scale to your party level, and bosses scale higher than regular encounters. I want to know how combat feels across a whole run:
- Which **AP: Enemy strength** and **AP: Boss strength** (or Custom slider values) and in-game difficulty did you use? The log's `scale:` and `battle: won` lines name them.
- Since v0.31.0 the log has a `battle: won` line for each battle, with the time you spent off the field. Sending `UE4SS.log` shows me how long fights take.
- How did fights feel early on (levels 1 to 15 or so, with a small party and little gear), in the middle (levels 20 to 35 or so), and near the end?
- Did a boss or regular enemy feel unfair, too spongy, or trivial at the point where logic expected you to fight it?
- Since world 0.25.0, logic only puts a boss in reach when your party can hit its weakness and heal, and for some bosses get through their worst attack (cleanse a status, resist an element). A skill counts once a character would have learned it by the boss's own level. A Vision skill counts once you have the Magicite for that awakening: two of each tier up to it (since world 0.28.0; before that, opened continents stood in for Magicite). With `shuffle_vision_awakening` on, a Vision's awakened skills count once that awakening's item has arrived. No Magicite is needed. Places behind a boss wait for that boss. Gear only counts when a shop you can reach sells it, never from a chest. If a boss was in logic and you couldn't beat it, tell me your party (members and levels), your Visions, your Magicite and your gear.
- Since world 0.33.7, every boss from tier B up needs a Vision for each party member its tier asks for, and Behemoth is tier D. With `shuffle_visions` on you start with no Visions, so the first tier B bosses wait until you have three. Did the early bosses come at a fair pace?
- If you set **AP: Scaling level cap**, which level did you pick, and did fights feel right once you passed it?
- Did turning scaling off or changing the multipliers do what you expected?

### 2. Crashes, freezes and softlocks

Stability matters most. If the game crashes, freezes, or gets stuck somewhere you can't get out of:
- Write down what you were doing right before (changing maps, going in or out of a battle, opening a menu, boarding or landing the airship, talking to an NPC) and about how long the game had been running.
- Look in `%LOCALAPPDATA%\FFRS\Saved\Crashes\` for a crash folder with a matching time and send it with your report.
- Send your `UE4SS.log` from `...\FINAL FANTASY RESONANCE\FFRS\Binaries\Win64\ue4ss\UE4SS.log`, or at least the `[FFRAP]` lines near the end.

### 3. Logic and reachability

Tell me whenever the randomizer's idea of the world doesn't match the game:
- Did Universal Tracker or logic say a location was reachable when you couldn't get there in the game? For example, an area with no airship landing spot, a door or story blocker that stayed closed, a key item the logic didn't ask for, or a boss fight that wouldn't start.
- Did you reach a location or continent without the item that should lock it? For example, slipping past a bridge blocker, taking a ferry to a locked continent, or fast-traveling past a lock.
- Did a check fail to send when you opened, picked up or beat it, or send before you touched it?
- When you report a location problem, include the exact Archipelago location name and the map or continent you were on.

### 4. The run as a whole

Tell me how it felt from setup to goal:
- Was anything confusing in the install, the YAML setup or connecting the client?
- How did the item feed, the chest pop-ups and the **Archipelago** page in the main menu (its **Seed** and **Settings** tabs) feel to use?
- How was the pacing? Did progression feel too slow, too fast, or stuck anywhere?
- Did received items, party members, visions, vehicles and continent unlocks work when they arrived?
- What worked well, and what felt rough or frustrating?

## Where to find logs

If you hit a bug, a crash or a missed check, these files help me track it down:
- Game mod log: `...\FINAL FANTASY RESONANCE\FFRS\Binaries\Win64\ue4ss\UE4SS.log`
- Unreal crash reports: `%LOCALAPPDATA%\FFRS\Saved\Crashes\`
- Archipelago client log: the `logs\` folder in your Archipelago install

## Feedback template

Copy this and fill in whatever applies:

```text
Version (mod / apworld):
Seed type (solo / multiworld) and goal:
Notable YAML options (start_with_airship, start_with_chocobo, starting_roster, etc.):
Game difficulty + AP scaling strength:

1. Scaling feel (early / mid / late / bosses):
2. Crashes or freezes (and what happened right before):
3. Logic or reachability issues (exact location names if any):
4. Checks, items, or gates that behaved strangely:
5. General experience (setup, UI, pacing, fun factor, friction points):

Attached logs (if any): UE4SS.log / crash folder / client log
```

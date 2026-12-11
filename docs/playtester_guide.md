# Playtester guide

Thanks for helping test the Final Fantasy Resonance Archipelago randomizer. This is an early playtest of the open-world mode. I'm after broad feedback: how a full run feels, where logic or progression breaks, and whether anything crashes.

## What's in this build

**New Game (Archipelago)** on the title screen skips the main story and starts you in the open world, on your starting continent with your starting party. A locked continent has no airship landings, its bridges are blocked and its ferry routes are closed until you receive its Unlock item.

This build needs the 2026-12-10 update, the game's first patch. Steam installs it for you.

The location pool has treasure chests, world-map shinies, Tablet Shard shinies, Sanctum crystals, story and cave bosses, airship radar treasures, and the rewards of 28 side quests from the quest log (on by default since v0.33.0). `include_aileens_forge` adds Aileen's forge on the airship deck. Depending on your YAML, party members, visions, key items, the Chocobo, the Airship and Progressive Radars can all be shuffled.

There are two goals:
- `final_boss`: collect enough party members, visions and Crystal Fragments (every boss gives one) to open the top of the Crystal Tower, then beat the final boss.
- `tablet_shards`: receive the required number of Tablet Shards.

Universal Tracker works if you want to see what's in logic while you play.

Things to know, some still in progress:
- A few NPCs and pickup spots that hold key items or visions in the base game aren't shuffled yet. They still give their normal contents, so you might get a key item or vision you already received from the multiworld. A quest's own fetch items (Ruby Fragments and the like) also stay where they are.
- The espers (Ramuh, Titan, Ifrit, Shiva, Odin's Shadow and Bahamut) are always boss locations, along with the story bosses, cave masters and optional bosses. The Gaia Hammer is in the pool and the Arena doesn't give it anymore, so keep it in your bag for Titan's rock. Bahamut shows up on the airship once the other espers' fights and quests are done.
- With `shuffle_summons` on (the default), all nine esper summons are items in the pool and Carbuncle's quest (the Ruby Fragments) is a location. With it off, you get each summon by beating its esper or finishing its quest, as in the base game.
- The default yaml (since round 166) starts you on foot on a random continent with two random party members, and makes the Airship an item. The tower needs 14 visions, and story bosses are priority locations.
- `starting_gil` sets the gil a new Archipelago game starts with: 5,000 by default, where the game gives you 1,000.
- `shopsanity` turns every open shop slot into a location. Each slot's price is picked between `shop_price_min` and `shop_price_max` (500 to 5,000 gil by default). With `restock_shop` off, a slot you've bought from never sells its own item again.
- `arena_ranks` makes the Arena's ranks locations, `include_chamber_of_arms` adds up to eleven Chamber of Arms fights, and `include_merchant_ships` adds the merchant ships' sales. The first two Arena ranks are on by default (since round 166); the other two options are off. A ship's sale still costs its gil.

## Installing a release

Download the `FFRArchipelago` mod zip and `ff_resonance.apworld` from the [latest GitHub release](https://github.com/wrjones104/ffresonance-archipelago/releases/latest).

1. If you don't have it yet, install a UE 5.6 build of [UE4SS](https://github.com/UE4SS-RE/RE-UE4SS/releases) into `...\FINAL FANTASY RESONANCE\FFRS\Binaries\Win64\`. The [README](../README.md#1-install-ue4ss) has the details.
2. Extract the `FFRArchipelago` zip into `...\FINAL FANTASY RESONANCE\FFRS\Binaries\Win64\ue4ss\Mods\`, so `enabled.txt`, `Scripts/` and `Assets/` sit directly in `Mods\FFRArchipelago\`.
3. If you're updating in the middle of a seed, replace only `Scripts` and `Assets`. Before a new seed you can delete `ap_in.txt`, `ap_out.txt` and `ap_state.txt` from `Mods\FFRArchipelago\` (keep `seen.tsv` if you have one). Since mod 0.60.0 a save records its seed and items, so it works on another PC without `/bind`.
4. Install `ff_resonance.apworld` by double-clicking it, or copy it into Archipelago's `custom_worlds` folder over any older copy.

## Before you start

- Most other mods haven't been tested with this one, so use them at your own risk.
- If you have `FFRRandomizer`, disable it. If you use `FFRS_QoL` for map markers, leave its encounter rate at `1` and turn off its EXP, Gil, MRP and encounter overrides so they don't clash with `FFRArchipelago`.
- Known conflict: the `ModSettings` Lua mod (`Mods/ModSettings`) can crash the game a second or two after a map change. Turn off **Hint on map load** in its F10 panel, or set `ModSettings : 0` in `Mods/mods.txt`.
- Connect the **Final Fantasy Resonance Client** to the server before you start a new game, and start the run from **New Game (Archipelago)** on the title screen, not the regular **New Game**.
- You can change EXP, Gil, MRP, random encounters, the encounter rate, and enemy and boss scaling at any time, on the **Settings** tab of the **Archipelago** entry in the main menu. Enemies and bosses each have a switch and a strength (`Casual`, `Normal`, `Expert`), and both strengths stack with the game's own difficulty setting. **AP: Custom scaling** replaces the strengths with six sliders: level, HP and power, for enemies and for bosses. **AP: Instant scene skip** (on by default) skips a scene on one press of the skip button (1, or the pad's View button) instead of a hold.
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
- Since world 0.25.0, logic only puts a boss in reach when your party can hit its weakness and heal, and for some bosses get through their worst attack (cleanse a status, resist an element). A skill counts once a character would have learned it by the boss's own level. A Vision skill counts once you have the Magicite for that awakening: two of each tier up to it (since world 0.28.0; before that, opened continents stood in for Magicite). Places behind a boss wait for that boss. Gear only counts when a shop you can reach sells it, never from a chest. If a boss was in logic and you couldn't beat it, tell me your party (members and levels), your Visions, your Magicite and your gear.
- Since world 0.33.7, every boss from tier B up needs a Vision for each party member its tier asks for, and Behemoth is tier D. With `shuffle_visions` on you start with no Visions, so the first tier B bosses wait until you have three. Did the early bosses come at a fair pace?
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

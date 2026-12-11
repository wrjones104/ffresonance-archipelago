# Final Fantasy Resonance for Archipelago

An Archipelago multiworld randomizer for *Final Fantasy Resonance* (Steam, Windows). It consists of an in-game UE4SS Lua mod (`FFRArchipelago`) and an Archipelago world and client (`ff_resonance`).

This project is in active playtesting. If you are helping test a seed, see the [Playtester guide](docs/playtester_guide.md) for what to look out for and how to report feedback.

## What it does

- Choosing **New Game (Archipelago)** on the title screen skips the main story and drops you directly into an open world on your starting continent with your chosen starting party.
- Consumable, equipment, gil, and magicite chests, world-map shinies, Tablet Shard shinies, Sanctum crystals, every boss (story bosses, cave masters and optional bosses), the one-time NPC gifts, the Research Center Ruins' key card spots, and airship radar treasures are shuffled into the multiworld. Continent unlocks, the Airship, the Chocobo, party members, visions, key items, and Progressive Radars can all be placed in the item pool.
- Locked continents block airship landings, bridges, and ferry routes until you receive their Unlock item.
- Logic puts a boss in reach only when your party can handle it: its weakness, a heal, and for some its worst attack. It also waits for your progress by the boss's tier: party members, open continents, Visions (one per party member asked for) and, for the last tier, the Airship.
- Two goals are supported: `final_boss` (collect the required party members, visions, and Crystal Fragments (every boss gives one) to unseal the top of the Crystal Tower and defeat the final boss) and `tablet_shards` (receive the required number of Tablet Shards).
- With side quests on, the Quests screen's Rewards name the Archipelago item each quest holds.
- Item names show in Archipelago's colours, in bold: purple for progression, dark blue for useful, light blue for filler, red for traps. In the item feed, the chest and reward pop-ups and the Quests screen's Rewards.
- The main menu has an **Archipelago** entry above System. Its **Settings** tab holds the mod's settings, and its **Seed** tab shows your goal, the Crystal Tower's counts, checks done, items received, Tablet Shards collected, the Oblivion Palace chests ready to open, which continents are open, and the seed's settings. It sits beside other mods' entries, such as FFR Bestiary's.
- On the Load and Save screens, an Archipelago save's card has a gold line with your slot name and the server, so you can tell your seeds' saves apart.
- A new Archipelago game opens with a welcome window: your goal and what it needs, what your seed shuffles, and which optional checks are on. `ffrap_welcome` in the UE4SS console shows it again.
- Enemies and bosses scale to your party level by default. In the **Archipelago** entry, you can adjust EXP, Gil, and MRP multipliers, random encounters, encounter rate, and enemy and boss scaling: each can be on or off, with its own strength (`Casual`, `Normal`, `Expert`). **AP: Custom scaling** swaps the strengths for six sliders: level, HP and power (Attack and Intelligence) for enemies and for bosses. **AP: Instant scene skip** (on by default) makes the skip button skip a scene on a press, where the game wants it held. These settings are only there, not in **Options**.
- Each Archipelago session links to the save created by **New Game (Archipelago)** and any slot you save it to. Plain **New Game** and other vanilla saves stay untouched; while another save is loaded, the mod pauses, the Archipelago entry leaves the main menu, and the EXP, Gil, MRP and encounter settings go back to the game's own. `/bind` in the client links that save and brings them back.
- On an open-world seed, Fast Travel also works from inside dungeons, and receiving the Airship makes it a Fast Travel place.
- Universal Tracker is supported for tracking reachable locations and logic.

DeathLink is optional (`death_link` in the player options): a party wiped out in a battle kills the other DeathLink players, and their deaths make you lose the battle you are in.

## Requirements

- *Final Fantasy Resonance* (Steam, Windows), as updated on 2026-12-10 (the game's first patch)
- [UE4SS](https://github.com/UE4SS-RE/RE-UE4SS) (Unreal Engine 5.6 build), installed in `FINAL FANTASY RESONANCE\FFRS\Binaries\Win64\`
- [Archipelago](https://archipelago.gg/) 0.6.7 or later
- Optional: FFR Modding Tools' `ModSettings` Blueprint mod (`Content/Paks/LogicMods`) for fallback toast messages on the title screen. In-game notifications appear in the mod's own bottom-right HUD feed without `ModSettings`.

### Mod compatibility

Disable `FFRRandomizer` if you have it installed (delete or rename its `enabled.txt`, or disable it in `mods.txt`), because it overwrites the same chest and enemy tables.

If you have `FFRS_QoL` installed alongside `TreasureMinimap` for map markers, leave `FFRS_QoL`'s encounter rate at `1` and disable its EXP, Gil, MRP, and encounter overrides so it does not fight with `FFRArchipelago`.

Known conflict: the `ModSettings` UE4SS Lua mod (`Mods/ModSettings`, from FFR Modding Tools) can crash the game a second or two after a map change. The crash happens with or without `FFRArchipelago`, and this mod cannot prevent it. To avoid it, do one of these:
- Turn off **Hint on map load** in the ModSettings panel (F10). Without the hint strip, its Lua queues no timers at each map change.
- Set `ModSettings : 0` in `Mods/mods.txt`. This turns off only its Lua key binding. The `ModSettings` Blueprint mod and its title-screen toasts still work.

## Installation

Download the latest `FFRArchipelago` mod zip and `ff_resonance.apworld` from the [latest GitHub release](https://github.com/wrjones104/ffresonance-archipelago/releases/latest).

### 1. Install UE4SS

Skip this step if you already have a UE 5.6 build of UE4SS installed (for example, through FFR Modding Tools or another FFRS mod).

1. Download a UE4SS build that supports Unreal Engine 5.6 from [RE-UE4SS releases](https://github.com/UE4SS-RE/RE-UE4SS/releases). Take a `zDEV-UE4SS_v3.0.1-...` zip from the "Experimental Release Archive 2" release, such as `zDEV-UE4SS_v3.0.1-1212-gd4aebbf0.zip`, not the older non-beta `v3.0.1`. UE4SS `v4.0.0` works too.
2. Extract the archive into your game's `Win64` folder:
   `...\FINAL FANTASY RESONANCE\FFRS\Binaries\Win64\`
   When extracted correctly, `dwmapi.dll` and the `ue4ss` folder sit right next to `FFRS-Win64-Shipping.exe`.

### 2. Install the game mod

1. Extract the `FFRArchipelago` zip from the latest release into your game's UE4SS `Mods` directory so the `FFRArchipelago` folder (containing `enabled.txt`, `Scripts/`, and `Assets/`) sits at:
   `...\FINAL FANTASY RESONANCE\FFRS\Binaries\Win64\ue4ss\Mods\FFRArchipelago`
   Make sure there is no extra nested folder (such as `Mods\FFRArchipelago\FFRArchipelago\`).
2. Updating in the middle of a seed: replace `Scripts` and `Assets` and keep the rest of the folder. Starting a new seed: you can delete `ap_in.txt`, `ap_out.txt`, and `ap_state.txt` first, and keep `seen.tsv`. From mod 0.60.0, a save records its seed and the items it holds, so it also works on another PC without `/bind`.

### 3. Install the Archipelago world

1. Download `ff_resonance.apworld` from the latest release.
2. Double-click `ff_resonance.apworld` to install it through the Archipelago Launcher, or copy it directly into your Archipelago `custom_worlds` folder (replacing any older version).
   - If you are building from source instead, run `python tools/build_apworld.py` to generate `dist/ff_resonance.apworld`.

## Generating and playing a seed

1. Open the Archipelago Launcher and click **Generate Template Options** to create a YAML for *Final Fantasy Resonance*, or copy [apworld/Final Fantasy Resonance.yaml](apworld/Final%20Fantasy%20Resonance.yaml) into Archipelago's `Players` folder and customize your options.
2. Generate the seed and host it locally (`MultiServer.py`) or on archipelago.gg as usual.
3. Launch *Final Fantasy Resonance*. On the title screen, you should see `FFRArchipelago <version>` above the game's version and a **New Game (Archipelago)** option in the menu.
4. Open the Archipelago Launcher, start **Final Fantasy Resonance Client**, and connect to your server and slot.
   - By default, the client looks for the mod in `C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY RESONANCE\FFRS\Binaries\Win64\ue4ss\Mods\FFRArchipelago`. If the mod is not there, the client looks in your other Steam libraries. You can also set `ff_resonance_options.mod_folder` in Archipelago's `host.yaml` or run `/modfolder <path>` in the client. Either one takes the `FFRArchipelago` folder or the `Mods` folder that holds it.
   - Archipelago writes this line in double quotes. Do not paste a Windows path between those quotes as it is: YAML reads a backslash inside double quotes as an escape, so `"H:\SteamLibrary\..."` stops Archipelago from loading `host.yaml`, and then every seed fails to generate, with or without this game. Use forward slashes, or use single quotes: `mod_folder: "H:/SteamLibrary/steamapps/common/FINAL FANTASY RESONANCE/FFRS/Binaries/Win64/ue4ss/Mods/FFRArchipelago"`.
5. Select **New Game (Archipelago)** in game. The mod links your new save to the active session, skips the prologue, and starts you on your starting continent.
   - Connect the client first. Without it the entry reads **New Game (Archipelago: connect the client)**, and choosing it opens Load Game instead of starting a game.
   - To link an existing save manually instead, load it and run `/bind` in the client.
   - If you ever reconnect or suspect a missed check, run `/resync` in the client.

## More information

- [Playtester guide](docs/playtester_guide.md): what to test and how to report feedback.
- [Developer reference](docs/dev.md): repository layout, bridge protocol, data dump tools, and UE4SS console commands.
- [DISCLOSURE.md](DISCLOSURE.md): AI usage disclosure and third-party credits.

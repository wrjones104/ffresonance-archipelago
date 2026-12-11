# Final Fantasy Resonance for Archipelago

An Archipelago multiworld randomizer for *Final Fantasy Resonance* (Steam, Windows). It has two parts: a UE4SS Lua mod that runs in the game (`FFRArchipelago`), and an Archipelago world and client (`ff_resonance`).

The project is still in playtesting. If you're helping test a seed, the [Playtester guide](docs/playtester_guide.md) says what to look out for and how to send feedback.

## What it does

- **New Game (Archipelago)** on the title screen skips the main story. You start in an open world on your starting continent, with your starting party.
- These locations are shuffled into the multiworld: chests that hold consumables, equipment, gil or magicite, world-map shinies, Tablet Shard shinies, Sanctum crystals, every boss (story bosses, cave masters and optional bosses), the one-time NPC gifts, the Research Center Ruins' key card spots, and airship radar treasures. Continent unlocks, the Airship, the Chocobo, party members, visions, key items and Progressive Radars can all go in the item pool.
- A locked continent has no airship landings, bridges or ferry routes until you receive its Unlock item.
- Logic only puts a boss in reach when your party can handle it: you need its weakness, a heal, and for some bosses a way through their worst attack. Bosses also wait on your progress, by tier: party members, open continents, Visions (one per party member the tier asks for) and, for the last tier, the Airship.
- There are two goals. `final_boss` asks you to collect enough party members, visions and Crystal Fragments (every boss gives one) to unseal the top of the Crystal Tower, then beat the final boss. `tablet_shards` asks you to receive a set number of Tablet Shards.
- With side quests on, the Rewards on the Quests screen name the Archipelago item each quest holds.
- Item names show in bold, in Archipelago's colors: purple for progression, dark blue for useful, light blue for filler, red for traps. You'll see this in the item feed, the chest and reward pop-ups, and the Rewards on the Quests screen.
- The main menu gets an **Archipelago** entry above System, next to other mods' entries such as FFR Bestiary's. Its **Settings** tab holds the mod's settings. Its **Seed** tab shows your goal, the Crystal Tower's counts, checks done, items received, Tablet Shards collected, Oblivion Palace chests ready to open, which continents are open, and the seed's settings.
- On the Load and Save screens, an Archipelago save's card has a gold line with your slot name and the server, so you can tell your seeds' saves apart.
- A new Archipelago game opens with a welcome window that lists your goal and what it needs, what your seed shuffles, and which optional checks are on. Run `ffrap_welcome` in the UE4SS console to see it again.
- Enemies and bosses scale to your party level by default. In the **Archipelago** entry you can change the EXP, Gil and MRP multipliers, random encounters, the encounter rate, and enemy and boss scaling. Each of the scaling settings can be turned on or off and has its own strength (`Casual`, `Normal`, `Expert`). **AP: Custom scaling** replaces the strengths with six sliders: level, HP and power (Attack and Intelligence), for enemies and for bosses. **AP: Instant scene skip** (on by default) skips a scene on one press of the skip button, where the game wants you to hold it. These settings live only on that page, not in **Options**.
- Each Archipelago session is linked to the save made by **New Game (Archipelago)** and to any slot you save it to. Plain **New Game** and other vanilla saves are left alone. While one of those is loaded, the mod pauses, the Archipelago entry leaves the main menu, and the EXP, Gil, MRP and encounter settings go back to the game's own. Running `/bind` in the client links that save and turns them back on.
- On an open-world seed, Fast Travel works from inside dungeons too, and receiving the Airship adds it as a Fast Travel spot.
- Universal Tracker works with it, for tracking logic and reachable locations.

## Requirements

- *Final Fantasy Resonance* (Steam, Windows), with the 2026-12-10 update (the game's first patch)
- [UE4SS](https://github.com/UE4SS-RE/RE-UE4SS) (an Unreal Engine 5.6 build), installed in `FINAL FANTASY RESONANCE\FFRS\Binaries\Win64\`
- [Archipelago](https://archipelago.gg/) 0.6.7 or later
- Optional: the `ModSettings` Blueprint mod from FFR Modding Tools (`Content/Paks/LogicMods`), for fallback toast messages on the title screen. You don't need it for in-game notifications, which show in the mod's own item feed at the bottom right of the screen.

### Mod compatibility

If you have `FFRRandomizer` installed, disable it (delete or rename its `enabled.txt`, or turn it off in `mods.txt`). It overwrites the same chest and enemy tables.

If you use `FFRS_QoL` together with `TreasureMinimap` for map markers, leave `FFRS_QoL`'s encounter rate at `1` and turn off its EXP, Gil, MRP and encounter overrides so they don't fight with `FFRArchipelago`.

Known conflict: the `ModSettings` UE4SS Lua mod (`Mods/ModSettings`, from FFR Modding Tools) can crash the game a second or two after a map change. It happens with or without `FFRArchipelago`, and this mod can't stop it. To avoid it, do one of these:
- Turn off **Hint on map load** in the ModSettings panel (F10). With the hint strip off, its Lua doesn't queue timers on each map change.
- Set `ModSettings : 0` in `Mods/mods.txt`. That only turns off its Lua key binding. The `ModSettings` Blueprint mod and its title-screen toasts keep working.

## Installation

Download the `FFRArchipelago` mod zip and `ff_resonance.apworld` from the [latest GitHub release](https://github.com/wrjones104/ffresonance-archipelago/releases/latest).

### 1. Install UE4SS

Skip this step if you already have a UE 5.6 build of UE4SS, for example from FFR Modding Tools or another FFRS mod.

1. Download a UE4SS build for Unreal Engine 5.6 from [RE-UE4SS releases](https://github.com/UE4SS-RE/RE-UE4SS/releases). Take a `zDEV-UE4SS_v3.0.1-...` zip from the "Experimental Release Archive 2" release, such as `zDEV-UE4SS_v3.0.1-1212-gd4aebbf0.zip`. Don't use the older non-beta `v3.0.1`. UE4SS `v4.0.0` works too.
2. Extract the archive into your game's `Win64` folder:
   `...\FINAL FANTASY RESONANCE\FFRS\Binaries\Win64\`
   If it's in the right place, `dwmapi.dll` and the `ue4ss` folder sit next to `FFRS-Win64-Shipping.exe`.

### 2. Install the game mod

1. Extract the `FFRArchipelago` zip into your game's UE4SS `Mods` folder. The `FFRArchipelago` folder (with `enabled.txt`, `Scripts/` and `Assets/` in it) should end up at:
   `...\FINAL FANTASY RESONANCE\FFRS\Binaries\Win64\ue4ss\Mods\FFRArchipelago`
   Check that there's no extra folder level, such as `Mods\FFRArchipelago\FFRArchipelago\`.
2. If you're updating in the middle of a seed, replace `Scripts` and `Assets` and keep the rest of the folder. Before a new seed, you can delete `ap_in.txt`, `ap_out.txt` and `ap_state.txt` first; keep `seen.tsv`. Since mod 0.60.0 a save records its seed and the items it holds, so it also works on another PC without `/bind`.

### 3. Install the Archipelago world

1. Download `ff_resonance.apworld` from the latest release.
2. Double-click `ff_resonance.apworld` to install it through the Archipelago Launcher, or copy it into Archipelago's `custom_worlds` folder, replacing any older copy.
   - If you're building from source, run `python tools/build_apworld.py` to make `dist/ff_resonance.apworld`.

## Generating and playing a seed

1. In the Archipelago Launcher, click **Generate Template Options** to make a YAML for *Final Fantasy Resonance*. You can also copy [apworld/Final Fantasy Resonance.yaml](apworld/Final%20Fantasy%20Resonance.yaml) into Archipelago's `Players` folder. Then set your options.
2. Generate the seed and host it as usual, locally (`MultiServer.py`) or on archipelago.gg.
3. Start *Final Fantasy Resonance*. The title screen should show `FFRArchipelago <version>` above the game's version, and a **New Game (Archipelago)** entry in the menu.
4. In the Archipelago Launcher, start **Final Fantasy Resonance Client** and connect to your server and slot.
   - The client looks for the mod in `C:\Program Files (x86)\Steam\steamapps\common\FINAL FANTASY RESONANCE\FFRS\Binaries\Win64\ue4ss\Mods\FFRArchipelago` first, then in your other Steam libraries. You can also set `ff_resonance_options.mod_folder` in Archipelago's `host.yaml`, or run `/modfolder <path>` in the client. Both accept the `FFRArchipelago` folder or the `Mods` folder that holds it.
   - Archipelago writes the `mod_folder` line in double quotes, so don't paste a Windows path between them as it is. YAML reads a backslash inside double quotes as an escape: `"H:\SteamLibrary\..."` stops Archipelago from loading `host.yaml`, and then every seed fails to generate, for any game. Use forward slashes or single quotes instead: `mod_folder: "H:/SteamLibrary/steamapps/common/FINAL FANTASY RESONANCE/FFRS/Binaries/Win64/ue4ss/Mods/FFRArchipelago"`.
5. Pick **New Game (Archipelago)** in the game. The mod links the new save to your session, skips the prologue, and puts you on your starting continent.
   - Connect the client first. Until you do, the entry reads **New Game (Archipelago: connect the client)**, and picking it opens Load Game instead of starting a game.
   - To link an existing save instead, load it and run `/bind` in the client.
   - If you reconnect, or think a check was missed, run `/resync` in the client.

## More information

- [Playtester guide](docs/playtester_guide.md): what to test and how to report feedback.
- [Developer reference](docs/dev.md): the repository layout, the bridge format, the data dump tools, and the UE4SS console commands.
- [DISCLOSURE.md](DISCLOSURE.md): how AI was used, and credits.

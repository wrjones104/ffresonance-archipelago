# The PopTracker map tracker (beta)

A PopTracker pack for Final Fantasy Resonance Archipelago (idea 47). It shows every check on the
game's own maps, follows you from map to map, and tracks your party, Visions, bosses, armaments and
key items.

## What you need

- PopTracker 0.31 or newer (the gold Vision stars need 0.31; tested on 0.36.0).
- Mod and apworld from the same release as the pack. The map following and the save's Vision stars come from the
  mod and the client. With 1.1.3 the pack still tracks items and checks, but the map never switches.
- A seed made with that apworld.

## Install

1. Download `ffr_poptracker_maps_<version>.zip` from the release. Do not unzip it.
2. Put it in PopTracker's `packs` folder (on Windows `C:\Users\<you>\PopTracker\packs`, or the
   `packs` folder beside `PopTracker.exe`).
3. Take older FFR packs out of that folder. Every build has the same pack name, and PopTracker can
   open an old one by mistake.
4. Start PopTracker and load **Final Fantasy Resonance AP**. Pick a layout:
   - **Map Tracker (1440p and up)**: big pictures.
   - **Map Tracker, compact (1080p)**: smaller pictures for 1080p screens and laptops.
5. Click **AP** at the top, enter the server, your slot name and password, and connect.

The title bar shows the build, for example `Map Tracker, compact (1080p), v1.1.6 build b53dc141`.
Say which build you have when you report something.

## What it shows

- **Maps.** The world map is split by continent ("World Map - Grandshelt" and so on). Towns and
  dungeons have their own tabs, under their continent; a place with several floors or parts has a
  tab for each. A world map pin holds every check inside its place, its shops too. Side quests sit
  where you get the reward, a shop at its shopkeeper, a boss where the fight starts. A check that
  Archipelago has hinted is marked. The tab follows you as you move in the game.
- **Colors.** Green: in logic. Red: out of logic, for example past a boss the logic does not think
  you can beat yet. You can still take a red check if you get there; it counts as normal.
- **Check counters.** At the top of the Items tab: how many checks are in logic and not done, and
  how many are done of all. Once connected, "all" is your seed's checks; before that, every check
  the pack knows. They update about once a second.
- **Items tab.** The continent unlocks and progression items, the party, the Visions with their
  stars (0 to 3, from the save or from awakening items), key items, and the story and cave bosses.
  A boss lights up once its check is sent, and a lit boss counts as passed for the logic.
- **Armaments tab.** The Chamber of Arms and capability gear, each with its type's icon.

## Known limits

- Three radar treasures lie out at sea, off every world map picture. Their pins sit on the edge of the nearest picture, on the side the treasure lies.
- The three Mog Tag quests, Aileen's Forge, the merchant ships and the skill checks are in lists, with no pin on a map.
- Siren, Aether, Leviathan and Umbra show their face, not a full sprite: their sheets have no whole frame.
- The radar and Tablet Shard icons are stand-ins: the game has no icon for either.

## Building the pack

The pictures come from the game's files, so the pack is built on a PC with the game:

1. `dotnet run --project tools/dump_game -- textures FFRS/Content/UI/Textures` (see the README's
   "The game data dump"). The pins also need `data/game/land_capture.tsv`, which is in the repo
   (`tools/gen_from_dump.py` writes it from `DA_MapLandCapture`, which `dump_game all` dumps).
2. `python tools/gen_poptracker.py`
3. `python tools/place_poptracker_pins.py`
4. `python tools/crop_boss_sprites.py --textures dump/textures --out dist/poptracker`
5. `python tools/gen_poptracker.py --refresh-layouts`, then zip `dist/poptracker`.

The release zip carries the game's art (the user's decision, 2026-12-18). It is a release asset,
never committed to the repository.

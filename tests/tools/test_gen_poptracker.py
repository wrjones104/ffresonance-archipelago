"""Tests for tools/gen_poptracker.py: JSON validity, 100% AP ID coverage,
coordinate preservation, reference CSVs, and Lua logic parity via lupa.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths  # noqa: E402

sys.path.insert(0, str(paths.REPO / "tools"))
import gen_poptracker  # noqa: E402

try:
    from lupa import lua54
    HAS_LUPA = True
except ImportError:
    lua54 = None
    HAS_LUPA = False


def _load_ap_data():
    spec = importlib.util.spec_from_file_location("ap_data_pt", paths.REPO / "apworld" / "ff_resonance" / "data.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _all_location_dicts(ap_data) -> list[dict]:
    cats = (
        "CHESTS", "SHINIES", "CRYSTALS", "TABLET_SHINIES", "BOSSES", "FRAGMENTS",
        "GIFTS", "RADAR", "RADAR_PART_CHESTS", "SIDE_QUESTS", "FORGE", "SHIPS",
        "ARENA_BATTLES", "SHOPS", "SUMMONS", "AWAKENINGS", "MASTERY_RANKS",
    )
    out = [loc for c in cats for loc in getattr(ap_data, c)]
    out += [{"id": s["id"], "name": s["location"], "key": s["key"]}
            for s in ap_data.PARTY_SKILLS if "key" in s]
    return out


class TestGenPoptracker(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.work = Path(tempfile.mkdtemp(prefix="ffrap_pt_"))
        cls.out = cls.work / "pack"
        cls.ap_data = _load_ap_data()
        cls.stats = gen_poptracker.generate_pack(
            out_dir=cls.out, textures_dir=None, coords_path=None, copy_textures=False,
        )

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.work, ignore_errors=True)

    def test_moved_bosses_stand_where_the_mod_puts_them(self) -> None:
        """Round 219: Umbra's pin is at his spot in game.lua, not at his story door."""
        lua = (paths.SCRIPTS / "game.lua").read_text(encoding="utf-8")
        for group, (map_id, x, y, z) in gen_poptracker.MOVED_BOSSES.items():
            self.assertRegex(lua, rf"\[{map_id}\] = {{ group = {group}, [^\n]*\n\s+at = {{ X = {x}, Y = {y}, Z = {z} }}")

    def test_fight_takes_trigger_inside_a_picture(self) -> None:
        # Tellus has a trigger in the Wandering Lands (3270), far off that map's picture, and one on
        # the Forest Path (3271). The pin goes on the Forest Path (2026-12-21).
        spatial = gen_poptracker.load_spatial_lookup(self.ap_data)
        self.assertEqual(spatial["boss_coords"][9048], (3271, "-1215", "40122", "100"))

    def test_all_json_files_valid(self) -> None:
        json_files = list(self.out.rglob("*.json"))
        self.assertGreater(len(json_files), 15)
        for p in json_files:
            with self.subTest(file=str(p.relative_to(self.out))):
                json.loads(p.read_text(encoding="utf-8"))

    def test_100_percent_location_coverage(self) -> None:
        loc_map_text = (self.out / "scripts" / "autotracking" / "location_mapping.lua").read_text(encoding="utf-8")
        mapped = {
            int(m.group(1)): json.loads(m.group(2))
            for m in re.finditer(r'\[(\d+)\]\s*=\s*\{\s*("(?:[^"\\]|\\.)*")\s*\}', loc_map_text)
        }
        expected_locs = _all_location_dicts(self.ap_data)
        self.assertEqual(len(mapped), len(expected_locs))
        self.assertEqual(set(mapped.keys()), {loc["id"] for loc in expected_locs})

        defined_paths: set[str] = set()
        for p in (self.out / "locations").rglob("*.json"):
            for loc_entry in json.loads(p.read_text(encoding="utf-8")):
                loc_name = loc_entry["name"]
                self.assertNotIn("/", loc_name)
                for sec in loc_entry["sections"]:
                    sec_name = sec["name"]
                    self.assertNotIn("/", sec_name)
                    path = f"@{loc_name}/{sec_name}"
                    self.assertNotIn(path, defined_paths, f"Duplicate path {path}")
                    defined_paths.add(path)

        for ap_id, pt_path in mapped.items():
            self.assertIn(pt_path, defined_paths, f"Unresolved mapping {ap_id} -> {pt_path}")

    def test_item_mapping_and_core_progression(self) -> None:
        items_data = json.loads((self.out / "items" / "items.json").read_text(encoding="utf-8"))
        item_codes = {entry["codes"] for entry in items_data}

        item_map_text = (self.out / "scripts" / "autotracking" / "item_mapping.lua").read_text(encoding="utf-8")
        mapped_items = {
            int(m.group(1)): m.group(2)
            for m in re.finditer(r'\[(\d+)\]\s*=\s*\{\s*\{\s*"([^"]+)"', item_map_text)
        }
        for ap_id, code in mapped_items.items():
            self.assertIn(code, item_codes, f"Item {ap_id} maps to missing code {code}")

        required_ids = (
            list(self.ap_data.CONTINENT_UNLOCKS.values())
            + list(self.ap_data.PROGRESSION["party"])
            + list(self.ap_data.PROGRESSION["vision"])
            + list(self.ap_data.PROGRESSION["key"])
            + list(self.ap_data.MAGICITE_ITEMS)
            + list(self.ap_data.ESPER_ITEMS)
            + [
                self.ap_data.AIRSHIP_ITEM,
                self.ap_data.CHOCOBO_ITEM,
                self.ap_data.RADAR_ITEM,
                self.ap_data.ADAMANTITE_ITEM,
                self.ap_data.GAIA_HAMMER_ITEM,
                self.ap_data.FRAGMENT_ITEM,
                25004001,
            ]
            + [b["weapon"] for b in self.ap_data.BOSSES if "weapon" in b]
        )
        for ap_id in required_ids:
            self.assertIn(ap_id, mapped_items, f"Missing progression item ID {ap_id}")

    def test_bosses_on_first_items_tab(self) -> None:
        """The user (2026-12-18): story and cave bosses sit under the key items on the first tab."""
        layout = json.loads((self.out / "layouts" / "items.json").read_text(encoding="utf-8"))
        tabs = layout["shared_item_grid"]["tabs"]
        self.assertEqual([t["title"] for t in tabs], ["Items", "Armaments"])
        groups = {g.get("header"): sum(len(r) for r in g["content"]["rows"])
                  for g in tabs[0]["content"]["content"] if g.get("type") == "group"}
        self.assertEqual(list(groups)[-3:], ["Key Items", "Story Bosses", "Cave Bosses"])
        self.assertGreater(groups["Story Bosses"], 0)
        self.assertGreater(groups["Cave Bosses"], 0)

    def test_top_row_items_have_icons(self) -> None:
        """The user (2026-12-18): no blank pictures in the top row once the textures are in."""
        items, _, _ = gen_poptracker.build_item_catalog(self.ap_data, has_textures=True)
        by_code = {i["codes"]: i for i in items}
        for code in ("progressive_radar", "adamantite", "gaia_hammer", "tablet_shard",
                     "crystal_fragment", "magicite_shard", "magicite", "magicite_cryst"):
            self.assertTrue(by_code[code].get("img", "").startswith("images/icons/menu/"), code)

    def test_continent_unlocks_have_own_colours(self) -> None:
        """The user (2026-12-20): each continent unlock in its element's colour, not nine grey towns."""
        items, _, _ = gen_poptracker.build_item_catalog(self.ap_data, has_textures=True)
        by_code = {i["codes"]: i for i in items}
        imgs = [by_code[f"unlock_{c.lower()}"]["img"] for c in gen_poptracker.CONTINENT_ORDER]
        self.assertEqual(len(set(imgs)), 9)
        self.assertTrue(all(i.startswith("images/icons/tinted/town_") for i in imgs))
        colours = [rgb for _, rgb in gen_poptracker.CONTINENT_LOOKS.values()]
        self.assertEqual(len(set(colours)), 9)
        self.assertEqual(gen_poptracker.CONTINENT_LOOKS["Olderion"][1], (140, 195, 255))  # pastel blue
        # The short name is printed into the picture, so it shows without a connection (2026-12-20).
        self.assertEqual(gen_poptracker.TINT_LABELS["images/icons/tinted/town_olderion.png"], "OLD")
        for label, _ in gen_poptracker.CONTINENT_LOOKS.values():
            self.assertTrue(all(ch in gen_poptracker.PIXEL_FONT for ch in label), label)
        w = h = 64
        px = bytearray(w * h * 4)
        gen_poptracker.bake_label(w, h, px, "OLD")
        white = sum(1 for i in range(0, len(px), 4) if px[i:i + 4] == b"\xff\xff\xff\xff")
        self.assertGreater(white, 50)
        self.assertEqual(px[:4], b"\x00\x00\x00\x00", "the top stays as it was")

    def test_compact_variant(self) -> None:
        """The user (2026-12-18): a compact items panel for 1080p, picked as a pack variant."""
        manifest = json.loads((self.out / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(set(manifest["variants"]), {"standard", "compact"})
        # The build stamp is in every variant's name (the user, 2026-12-18: no version in PopTracker).
        for variant in manifest["variants"].values():
            self.assertIn(self.stats["pack_build"], variant["display_name"])
        self.assertRegex(self.stats["pack_build"], r"^v\d+\.\d+\.\d+ build [0-9a-f]{8}$")
        layout = json.loads((self.out / "layouts" / "items_compact.json").read_text(encoding="utf-8"))
        tabs = layout["shared_item_grid"]["tabs"]
        self.assertEqual([t["title"] for t in tabs], ["Items", "Armaments"])
        headers = [g.get("header") for g in tabs[0]["content"]["content"] if g.get("type") == "group"]
        self.assertEqual(headers[-2:], ["Story Bosses", "Cave Bosses"])
        init = (self.out / "scripts" / "init.lua").read_text(encoding="utf-8")
        self.assertIn('Tracker.ActiveVariantUID == "compact"', init)
        self.assertIn("layouts/items_compact.json", init)
        for rel in ("layouts/items.json", "layouts/items_compact.json"):
            items_tab = json.loads((self.out / rel).read_text(encoding="utf-8"))["shared_item_grid"]["tabs"][0]
            party = [g for g in items_tab["content"]["content"] if g.get("header") == "Party"][0]
            self.assertEqual([len(r) for r in party["content"]["rows"]], [8], rel)

    def test_reference_csvs(self) -> None:
        with (self.out / "reference" / "locations.csv").open(encoding="utf-8") as f:
            loc_rows = list(csv.DictReader(f))
        self.assertEqual(len(loc_rows), len(_all_location_dicts(self.ap_data)))

        with (self.out / "reference" / "maps_with_checks.csv").open(encoding="utf-8") as f:
            with_rows = list(csv.DictReader(f))
        with (self.out / "reference" / "maps_without_checks.csv").open(encoding="utf-8") as f:
            without_rows = list(csv.DictReader(f))

        self.assertGreater(len(with_rows), 50)
        for row in with_rows:
            self.assertGreater(int(row["total_checks"]), 0)
        with_ids = {row["map_id"] for row in with_rows}
        without_ids = {row["map_id"] for row in without_rows if row["map_id"]}
        self.assertEqual(with_ids & without_ids, set())
        self.assertIn("2000", with_ids)
        self.assertIn("2012", with_ids)

    def test_map_coords_preserved_across_regeneration(self) -> None:
        regen_dir = self.work / "regen"
        gen_poptracker.generate_pack(regen_dir, textures_dir=None, coords_path=None, copy_textures=False)
        coords_file = regen_dir / "map_coords.json"
        coords = json.loads(coords_file.read_text(encoding="utf-8"))
        pin = [{"map": "world", "x": 123, "y": 456}]
        coords["Town of Mitra"] = pin
        coords_file.write_text(json.dumps(coords, indent=2) + "\n", encoding="utf-8")

        gen_poptracker.generate_pack(regen_dir, textures_dir=None, coords_path=None, copy_textures=False)
        grandshelt = json.loads((regen_dir / "locations" / "continents" / "grandshelt.json").read_text(encoding="utf-8"))
        mitra = next(entry for entry in grandshelt if entry["name"] == "Town of Mitra")
        self.assertEqual(mitra["map_locations"], pin)

    @unittest.skipUnless(HAS_LUPA, "lupa is not installed in this Python interpreter")
    def test_lua_autotracking_and_boss_logic(self) -> None:
        L = lua54.LuaRuntime(unpack_returned_tuples=True)
        pack_lua = str(self.out).replace("\\", "/")
        L.execute(f'PACK_ROOT = "{pack_lua}"')
        L.execute('''
        PopVersion = "0.25.0"
        ITEMS_STATE = {}
        SECTIONS_STATE = {}
        HANDLERS = {}

        local function make_obj(code)
          if code:sub(1, 1) == "@" then
            if not SECTIONS_STATE[code] then
              SECTIONS_STATE[code] = { ChestCount = 1, AvailableChestCount = 1 }
            end
            return SECTIONS_STATE[code]
          end
          if not ITEMS_STATE[code] then
            ITEMS_STATE[code] = { Active = false, AcquiredCount = 0, CurrentStage = 0 }
          end
          return ITEMS_STATE[code]
        end

        -- Pre-seed items/settings objects so reset and ProviderCountForCode reflect real codes.
        ScriptHost = {
          LoadScript = function(_, rel)
            dofile(PACK_ROOT .. "/" .. rel)
          end
        }
        Tracker = {
          AddItems = function() end,
          AddLocations = function() end,
          AddMaps = function() end,
          AddLayouts = function() end,
          FindObjectForCode = function(_, code) return make_obj(code) end,
          ProviderCountForCode = function(_, code)
            local obj = ITEMS_STATE[code]
            if not obj then return 0 end
            if obj.Active then return math.max(1, obj.AcquiredCount) end
            return obj.AcquiredCount or 0
          end
        }
        Archipelago = {
          AddClearHandler = function(_, name, fn) HANDLERS.clear = fn end,
          AddItemHandler = function(_, name, fn) HANDLERS.item = fn end,
          AddLocationHandler = function(_, name, fn) HANDLERS.location = fn end,
        }
        ''')
        L.execute('ScriptHost:LoadScript("scripts/logic/logic_data.lua")')
        L.execute('ScriptHost:LoadScript("scripts/logic/logic.lua")')
        L.execute('ScriptHost:LoadScript("scripts/autotracking/archipelago.lua")')

        def clear(slot_overrides=None):
            slot = {
                "goal": "final_boss",
                "starting_continent": "Grandshelt",
                "starting_party": [1001, 1002],
                "final_boss_characters": 6,
                "final_boss_visions": 14,
                "final_boss_fragments": 25,
                "tablet_shards_required": 50,
                "start_with_airship": False,
                "start_with_chocobo": True,
                "shuffle_party_members": True,
                "shuffle_visions": True,
                "shuffle_key_items": True,
                "shuffle_summons": False,
                "include_shinies": True,
                "include_crystals": True,
                "include_tablet_shards": True,
                "include_bosses": True,
                "include_radar_treasures": True,
                "include_side_quests": False,
                "include_aileens_forge": False,
                "include_merchant_ships": False,
                "include_chamber_of_arms": False,
                "shopsanity": False,
                "restock_shop": False,
                "arena_ranks": 0,
                "shuffle_party_skills": 0,
                "shuffle_vision_awakening": 0,
                "shuffle_mastery_ranks": 0,
            }
            if slot_overrides:
                slot.update(slot_overrides)
            lua_slot = L.table_from({
                k: (L.table_from(v) if isinstance(v, (list, dict)) else v)
                for k, v in slot.items()
            })
            L.globals().onClear(lua_slot)

        item_idx = [0]

        def give(ap_id: int, times: int = 1):
            for _ in range(times):
                item_idx[0] += 1
                L.globals().onItem(item_idx[0], ap_id, "", 1)

        clear()
        fn = L.globals()
        # Round 218: every pedestal's weapon has a source, and Dabih's (the Bow) is a side quest.
        dabih = 9952
        self.assertEqual(L.eval("""(function() local out = {}
          for id, src in pairs(LOGIC_DATA.ARMS_SOURCES) do if src.kind == "never" then out[#out + 1] = id end end
          return table.concat(out, " ") end)()"""), "")
        for quests in (True, False):
            clear({"include_chamber_of_arms": True, "include_side_quests": quests})
            self.assertEqual(bool(fn.arms_boss_visible(dabih)), quests)
        clear()
        # The check counters (the user, 2026-12-20): in logic and not done, done of the seed's.
        L.execute('''
        AccessibilityLevel = { None = 0, Partial = 1, Normal = 6 }
        local ids = {}
        for id in pairs(LOCATION_MAPPING) do ids[#ids + 1] = id end
        table.sort(ids)
        Archipelago.CheckedLocations = { ids[1] }
        Archipelago.MissingLocations = { ids[2], ids[3], ids[4] }
        Tracker:FindObjectForCode(LOCATION_MAPPING[ids[2]][1]).AccessibilityLevel = 6
        Tracker:FindObjectForCode(LOCATION_MAPPING[ids[3]][1]).AccessibilityLevel = 0
        Tracker:FindObjectForCode(LOCATION_MAPPING[ids[4]][1]).AvailableChestCount = 0
        ''')
        self.assertEqual(tuple(fn.FFR_CountChecks()), (1, 2, 4))
        fn.FFR_DrawCounters()
        L.execute('''
        Archipelago.CheckedLocations, Archipelago.MissingLocations = {}, {}
        for _, paths in pairs(LOCATION_MAPPING) do
          Tracker:FindObjectForCode(paths[1]).AvailableChestCount = 1
          Tracker:FindObjectForCode(paths[1]).AccessibilityLevel = 0
        end
        ''')
        logic, done, total = fn.FFR_CountChecks()
        self.assertEqual((logic, done), (0, 0))
        n_all = L.eval("(function() local n = 0 for _ in pairs(LOCATION_MAPPING) do n = n + 1 end return n end)()")
        self.assertEqual(total, n_all, "before connecting, every location of the pack")
        self.assertTrue((self.out / "images/icons/counter.png").is_file())
        items = json.loads((self.out / "items/items.json").read_text(encoding="utf-8"))
        self.assertIn("ffr_count_logic", {i["codes"] for i in items})
        layout = (self.out / "layouts/items.json").read_text(encoding="utf-8")
        self.assertIn("ffr_count_done", layout)
        self.assertTrue(fn.can_reach("Grandshelt"))
        self.assertFalse(fn.can_reach("Lanzelt"))
        self.assertFalse(fn.can_reach("Dirnado"))
        self.assertFalse(fn.can_reach("Pharm"))

        # Dirnado requires Lanzelt's ferry on foot, not just Dirnado unlock.
        give(self.ap_data.CONTINENT_UNLOCKS["Dirnado"])
        self.assertFalse(fn.can_reach("Dirnado"))
        give(self.ap_data.CONTINENT_UNLOCKS["Lanzelt"])
        self.assertTrue(fn.can_reach("Lanzelt"))
        self.assertTrue(fn.can_reach("Dirnado"))

        # Pharm is airship-only.
        give(self.ap_data.CONTINENT_UNLOCKS["Pharm"])
        self.assertFalse(fn.can_reach("Pharm"))
        give(self.ap_data.AIRSHIP_ITEM)
        self.assertTrue(fn.can_reach("Pharm"))

        # Test location check auto-tracking.
        mitra_chest = 1002000000
        self.assertEqual(L.eval('Tracker:FindObjectForCode("@Town of Mitra/NW Alley Chest").AvailableChestCount'), 1)
        fn.onLocation(mitra_chest, "Town of Mitra - NW Alley Chest")
        self.assertEqual(L.eval('Tracker:FindObjectForCode("@Town of Mitra/NW Alley Chest").AvailableChestCount'), 0)

        # Boss logic: fresh on-foot Grandshelt start.
        clear()
        item_idx[0] = 0
        self.assertTrue(fn.can_beat_boss("9004"))     # Belmodar (Tier A, 0 members/visions)
        self.assertFalse(fn.can_beat_boss("9013"))    # Siren (Tier A, needs heal or lightning)
        give(13024001)                                # Tronn (unawakened Thunder -> lightning_magic)
        self.assertTrue(fn.can_beat_boss("9013"))

        # Mixed chaos (round 212): Rain's Tackle slot is dealt a healing skill only the Visions have.
        rain, tackle_slot = 1001, "skill:1001:401080"
        party = {s["skill"] for s in self.ap_data.PARTY_SKILLS}
        heal = next(skill for skill, caps in self.ap_data.SKILL_CAPS.items() if "heal" in caps and skill not in party)
        clear({"shuffle_party_skills": 2, "party_skill_items": 0, "party_skill_deal": {tackle_slot: heal}})
        item_idx[0] = 0
        self.assertFalse(fn.can_beat_boss("9013"))
        give(next(ap_id for ap_id, info in self.ap_data.ITEMS.items()
                  if info["kind"] == "skill" and info["game_id"] == rain * 1_000_000 + heal))
        self.assertTrue(fn.can_beat_boss("9013"))
        clear()
        item_idx[0] = 0
        give(13024001)

        # A boss lit in the panel counts as beaten (the user, 2026-12-18: the Forest Path past Ignis).
        self.assertFalse(fn.can_beat_boss("9046"))
        ignis = L.eval("LOGIC_DATA.BEATEN_BOSS_CODES[9046]")
        self.assertTrue(ignis)
        L.eval(f'Tracker:FindObjectForCode("{ignis}")').Active = True
        self.assertTrue(fn.can_beat_boss("9046"))
        L.eval(f'Tracker:FindObjectForCode("{ignis}")').Active = False

        # Liquid Flame (9088): Tier B (3 party, 3 visions, 2 continents, heal, ice_magic or water_magic).
        self.assertFalse(fn.can_beat_boss("9088"))
        give(self.ap_data.CONTINENT_UNLOCKS["Lanzelt"])
        give(800001003)                               # Fina (party=3, learns Cure at 5 <= lv 34)
        give(13027001)                                # Victoria (no light) (visions=2)
        give(13120001)                                # Tidus (visions=3, Water at level 0 -> water_magic)
        self.assertTrue(fn.can_beat_boss("9088"))

        # Behemoth (9051): Tier D (5 party, 5 visions, 6 continents, Airship, aoe_heal/revive, wind/light).
        self.assertFalse(fn.can_beat_boss("9051"))
        for c in ("Kolobos", "Dirnado", "Olderion", "Zoldaad"):
            give(self.ap_data.CONTINENT_UNLOCKS[c])
        give(self.ap_data.AIRSHIP_ITEM)
        give(800001004)                               # Lid (party=4)
        give(800001005)                               # Nichol (party=5)
        give(13051001)                                # Ayaka (visions=4, Curaga/Raise with Magicite)
        give(13108001)                                # Terra (visions=5, Raise at lvl 1)
        give(25000001, 2)                             # Magicite Shard x2 (awakening level 1)
        give(25001001, 2)                             # Magicite x2 (awakening level 2)
        self.assertTrue(fn.can_beat_boss("9051"))

        # Sephiroth (9138): Tier D + light + aoe_heal + revive + (mechamog_scan or 3/4 infusions).
        # With Rain, Lasswell, Lid, Nichol, Jake (no Fina/Sakura) and non-light Visions, light is missing.
        clear()
        item_idx[0] = 0
        for c in ("Lanzelt", "Kolobos", "Dirnado", "Olderion", "Zoldaad"):
            give(self.ap_data.CONTINENT_UNLOCKS[c])
        give(self.ap_data.AIRSHIP_ITEM)
        give(800001004)                               # Lid (mechamog_scan)
        give(800001005)                               # Nichol
        give(800001007)                               # Jake (party=5, no light)
        give(13051001)                                # Ayaka (aoe_heal)
        give(13108001)                                # Terra (revive at lvl 1)
        give(13027001)                                # Victoria (no light)
        give(13024001)                                # Tronn
        give(13062001)                                # Wilhelm (visions=5, no light)
        give(25000001, 2)                             # Magicite Shard x2
        give(25001001, 2)                             # Magicite x2
        self.assertFalse(fn.can_beat_boss("9138"))    # Missing light
        give(800001003)                               # Fina -> Banish (light_magic)
        self.assertTrue(fn.can_beat_boss("9138"))

        # Final boss goal check (needs all 9 continents, airship, Behemoth, 6 party, 14 visions, 34 fragments).
        self.assertFalse(fn.can_goal())
        for c in ("Mysidia", "Gronoa", "Pharm"):
            give(self.ap_data.CONTINENT_UNLOCKS[c])
        for v_ap in self.ap_data.PROGRESSION["vision"]:
            give(v_ap)
        give(self.ap_data.FRAGMENT_ITEM, 34)
        self.assertTrue(fn.can_goal())

        # Tablet Shards goal check.
        clear({"goal": "tablet_shards", "tablet_shards_required": 20})
        item_idx[0] = 0
        self.assertFalse(fn.can_goal())
        give(25004001, 19)
        self.assertFalse(fn.can_goal())
        give(25004001, 1)
        self.assertTrue(fn.can_goal())


if __name__ == "__main__":
    unittest.main()

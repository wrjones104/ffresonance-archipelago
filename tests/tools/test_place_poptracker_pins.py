"""Tests for tools/place_poptracker_pins.py and the map following in gen_poptracker.py (idea 47):
a pin's pixel from a capture area, the world map tabs named by continent, each pinned check made
its own child location with its AP id pointing at it, and archipelago.lua opening the tab the
player stands on and lighting a beaten boss (via lupa).
"""
from __future__ import annotations

import csv
import json
import shutil
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import paths  # noqa: E402

sys.path.insert(0, str(paths.REPO / "tools"))
import gen_poptracker  # noqa: E402
import place_poptracker_pins as pins  # noqa: E402

try:
    from lupa import lua54
    HAS_LUPA = True
except ImportError:
    lua54 = None
    HAS_LUPA = False

MC = "FFRS/Content/UI/Textures/MapCapture/"
# Real rows of DA_MapLandCapture (2026-12-17): Mitra's town picture, one of its houses, and the
# world map's Grandshelt picture.
AREAS = [
    dict(map_id=2000, area_id=1, png=MC + "Town_01Gra_20/Town_01Gra_20_1.png", png_w=512, png_h=512,
         world_x=3800, world_y=-575, box_x=5600, box_y=6450, base_priority=0, camera_height=3225),
    dict(map_id=2000, area_id=10, png=MC + "Town_01Gra_20/Town_01Gra_20_10.png", png_w=512, png_h=512,
         world_x=2340, world_y=-1810, box_x=1400, box_y=1570, base_priority=5, camera_height=785),
    dict(map_id=2012, area_id=6, png=MC + "Town_01Gra_21/Town_01Gra_21_6.png", png_w=512, png_h=512,
         world_x=-8780, world_y=13450, box_x=2000, box_y=3000, base_priority=4, camera_height=1500),
    # A castle part with no check, beside area 6 (the throne room had no tab, the user, 2026-12-20).
    dict(map_id=2012, area_id=1, png=MC + "Town_01Gra_21/Town_01Gra_21_1.png", png_w=512, png_h=512,
         world_x=-8780, world_y=16450, box_x=3000, box_y=3000, base_priority=4, camera_height=1500),
    # A small room on another floor of Mitra, inside the town's box, with no check: it gets a tab
    # so the tracker can follow into it (Waterfall Way, the user, 2026-12-20).
    dict(map_id=2000, area_id=11, png=MC + "Town_01Gra_20/Town_01Gra_20_11.png", png_w=512, png_h=512,
         world_x=3000, world_y=0, box_x=300, box_y=300, base_priority=5, camera_height=150),
    # Humbaba Cave (a cave master's cave) and a world map picture around its door (made up).
    dict(map_id=10064, area_id=0, png=MC + "Dng_08Gro_46/Dng_08Gro_46_0.png", png_w=256, png_h=256,
         world_x=0, world_y=-3030, box_x=3000, box_y=8000, base_priority=0, camera_height=4000),
    dict(map_id=1000, area_id=7, png=MC + "Wld/Wld_7.png", png_w=256, png_h=256,
         world_x=-5700, world_y=-21232, box_x=2000, box_y=2000, base_priority=18, camera_height=1000),
    # Two of the Airship's ring pictures: the same box, drawn alike (the user, 2026-12-21).
    dict(map_id=3281, area_id=0, png=MC + "Dng_10Cry_41/Dng_10Cry_41_0.png", png_w=128, png_h=128,
         world_x=-38190, world_y=-320, box_x=4000, box_y=4200, base_priority=785, camera_height=2100),
    dict(map_id=3281, area_id=1, png=MC + "Dng_10Cry_41/Dng_10Cry_41_1.png", png_w=128, png_h=128,
         world_x=400, world_y=-14100, box_x=6000, box_y=6000, base_priority=22, camera_height=3000),
    dict(map_id=3281, area_id=2, png=MC + "Dng_10Cry_41/Dng_10Cry_41_2.png", png_w=128, png_h=128,
         world_x=400, world_y=-14100, box_x=6000, box_y=6000, base_priority=71, camera_height=3000),
    # A world map picture around Ifrit's mountain (made up for the test).
    dict(map_id=1000, area_id=6, png=MC + "Wld/Wld_6.png", png_w=256, png_h=256,
         world_x=15843, world_y=11624, box_x=2000, box_y=2000, base_priority=18, camera_height=1000),
    dict(map_id=1000, area_id=1, png=MC + "Wld/Wld_1.png", png_w=1024, png_h=1024,
         world_x=20200, world_y=-15100, box_x=7000, box_y=9000, base_priority=18, camera_height=4500),
]


def png_header(w: int, h: int) -> bytes:
    """A PNG's signature and header chunk: all place_poptracker_pins reads for a picture's size."""
    body = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + struct.pack(">I", len(body)) + b"IHDR" + body
            + struct.pack(">I", zlib.crc32(b"IHDR" + body) & 0xffffffff))


def land_capture_tsv(path: Path) -> None:
    """AREAS as data/game/land_capture.tsv has them (tools/gen_from_dump.py, PR #3 review)."""
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["map", "area", "texture", "world_x", "world_y", "box_x", "box_y", "priority", "camera_height"])
        for a in AREAS:
            w.writerow([a["map_id"], a["area_id"], a["png"][len("FFRS/Content/"):-len(".png")], a["world_x"],
                        a["world_y"], a["box_x"], a["box_y"], a["base_priority"], a["camera_height"]])


class TestPlacePins(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.work = Path(tempfile.mkdtemp(prefix="ffrap_pins_"))
        cls.pack = cls.work / "pack"
        table = cls.work / "land_capture.tsv"
        textures = cls.work / "textures"
        land_capture_tsv(table)
        for a in AREAS:
            p = textures / a["png"]
            p.parent.mkdir(parents=True, exist_ok=True)
            # Solid pictures: Mitra's house lies on the town, so the two are not joined.
            pins.png_write(p, a["png_w"], a["png_h"], 4, bytearray(b"\x50\x60\x70\xff") * (a["png_w"] * a["png_h"]))
        gen_poptracker.generate_pack(out_dir=cls.pack, textures_dir=None, coords_path=None, copy_textures=False)
        pins.main(["--land-capture", str(table), "--pack", str(cls.pack), "--textures", str(textures)])
        cls.areas = pins.load_areas(table, textures)
        cls.stats = gen_poptracker.generate_pack(out_dir=cls.pack, textures_dir=None, coords_path=None,
                                                 copy_textures=False)
        cls.coords = json.loads((cls.pack / "map_coords.json").read_text(encoding="utf-8"))
        cls.maps = json.loads((cls.pack / "maps" / "maps.json").read_text(encoding="utf-8"))
        with open(cls.pack / "reference" / "locations.csv", encoding="utf-8") as f:
            cls.recs = list(csv.DictReader(f))

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.work, ignore_errors=True)

    def test_areas_from_the_table(self) -> None:
        """Each row's picture path and size come from the textures dump (PR #3 review)."""
        self.assertEqual(len(self.areas), len(AREAS))
        for got, want in zip(self.areas, AREAS):
            self.assertEqual({k: got[k] for k in want}, {k: type(got[k])(v) for k, v in want.items()})

    def test_pixel_from_capture(self) -> None:
        a = AREAS[0]
        # The centre of the box is the centre of the picture; the picture's side is the longer edge.
        self.assertEqual(pins.to_uv(a, -a["world_y"], a["world_x"]), (256.0, 256.0))
        u, v = pins.to_uv(a, -a["world_y"], a["world_x"] + 6450 / 2)
        self.assertEqual((u, v), (512.0, 256.0))

    def test_mitra_chest_pinned_on_its_picture(self) -> None:
        pinned = self.coords["Town of Mitra - NW Alley Chest"]
        # On its own picture's tab first, then on every tab whose whole picture shows that part.
        self.assertGreaterEqual(len(pinned), 1)
        self.assertTrue(all(p["map"].startswith("Town of Mitra ") for p in pinned))
        self.assertEqual(len({p["map"] for p in pinned}), len(pinned))

    def test_world_map_tab_named_by_continent(self) -> None:
        names = [m["name"] for m in self.maps]
        self.assertIn("World Map - Grandshelt", names)
        self.assertFalse(any(n.startswith("World Map 1") for n in names))

    def test_pinned_check_is_a_child_with_its_id(self) -> None:
        rec = next(r for r in self.recs if r["name"] == "Town of Mitra - NW Alley Chest")
        self.assertEqual(rec["poptracker_path"], "@Town of Mitra/NW Alley Chest/NW Alley Chest")
        mitra = json.loads((self.pack / "locations" / "continents" / "grandshelt.json").read_text(encoding="utf-8"))
        town = next(loc for loc in mitra if loc["name"] == "Town of Mitra")
        child = next(c for c in town["children"] if c["name"] == "NW Alley Chest")
        self.assertEqual(child["map_locations"], self.coords["Town of Mitra - NW Alley Chest"])
        # The town's world map pin refers to the child's section, so the pin is coloured by it
        # (Mt. Thunderclap's pins stayed grey with chests open, the user, 2026-12-20).
        self.assertIn({"name": "NW Alley Chest", "ref": "Town of Mitra/NW Alley Chest/NW Alley Chest"},
                      town["sections"])
        mapping = (self.pack / "scripts" / "autotracking" / "location_mapping.lua").read_text(encoding="utf-8")
        self.assertIn(f'[{rec["ap_id"]}] = {{ "@Town of Mitra/NW Alley Chest/NW Alley Chest" }}', mapping)

    def test_map_areas_written(self) -> None:
        text = (self.pack / "scripts" / "autotracking" / "map_areas.lua").read_text(encoding="utf-8")
        self.assertIn("[2000] = {", text)
        # The castle reports its sameMapId, 2002, which is not a map of its own (the user, 2026-12-20).
        self.assertIn("[2012] = {", text)
        self.assertIn("[2002] = {", text)
        # Every part of the castle's whole picture has a tab, so the part the player is in lights up.
        self.assertIn("grid = ", text, "the follow knows where each picture is drawn")
        mitra = text[text.index("[2000] = {"):]
        mitra = mitra[:mitra.index("\n  },")]
        self.assertIn("wx = 3000, wy = 0, bx = 300", mitra, "the small room has a tab")
        castle = text[text.index("[2012] = {"):]
        castle = castle[:castle.index("\n  },")]
        self.assertEqual(castle.count("wx = "), 2, castle)
        self.assertNotIn('tab = ""', castle)
        self.assertIn('group = "World Map"', text)
        arch = (self.pack / "scripts" / "autotracking" / "archipelago.lua").read_text(encoding="utf-8")
        self.assertIn('ScriptHost:LoadScript("scripts/autotracking/map_areas.lua")', arch)

    def test_whole_location_picture(self) -> None:
        """The user (2026-12-20): a tab showing one part of a place alone jumped "like a puzzle".
        Parts side by side are joined, the tab's own part bright; a floor on top is left out."""
        def part(aid, wx, wy, side, fill):
            return dict(map_id=3000, area_id=aid, png="", png_w=4, png_h=4, world_x=wx, world_y=wy,
                        box_x=side, box_y=side, base_priority=0, camera_height=side / 2, fill=fill)
        west, east, upstairs = part(1, 0, 0, 1000, 1), part(2, 1000, 0, 1000, 1), part(3, 0, 0, 1000, 1)
        pics = {id(a): (4, 4, 4, bytearray(bytes((200, 100, 50, 255)) * 16)) for a in (west, east, upstairs)}
        cache = lambda a: pics[id(a)]
        masks = {id(a): pins.area_mask(a, cache) for a in (west, east, upstairs)}
        members = pins.joined_members(west, [west, east, upstairs], masks)
        self.assertEqual([m["area_id"] for m in members], [1, 2], "the floor on top is left out")
        # A room far off in the level (a town's house) stays on its own tab.
        house = part(4, 30000, 0, 1000, 1)
        pics[id(house)] = pics[id(west)]
        masks[id(house)] = pins.area_mask(house, cache)
        self.assertEqual([m["area_id"] for m in pins.joined_members(west, [west, east, house], masks)], [1, 2])
        frame = pins.canvas_frame(members)
        x0, y0, k, cw, ch = frame
        self.assertEqual((cw, ch), (8, 4), "two pictures side by side")
        # A point in the east part lands in the right half.
        u, v = pins.frame_uv(frame, 0, 1000)
        self.assertEqual((u, v), (6.0, 2.0))
        w, h, out = pins.draw_joined(west, members, frame, cache)
        self.assertEqual(out[3], 255, "the tab's own part is bright")
        self.assertEqual(out[(0 * 8 + 7) * 4 + 3], int(255 * pins.DIM_ALPHA), "the other part is dimmed")

    def test_cave_master_keeps_its_world_pin(self) -> None:
        """A cave master's check is named like its cave, so its pin inside replaced the cave's
        world map pin (Humbaba Cave, the user, 2026-12-20). The cave has both now."""
        maps = [p["map"] for p in self.coords["Humbaba Cave"]]
        self.assertTrue(any(m.startswith("World Map") for m in maps), maps)
        self.assertIn("Humbaba Cave 0", maps)
        # Its Crystal Fragment shares the boss's pin (Pyroviper Cave, the user, 2026-12-21).
        self.assertEqual(self.coords["Humbaba Cave - Crystal Fragment"], [])
        cave = next(e for f in (self.pack / "locations").rglob("*.json")
                    for e in json.loads(f.read_text(encoding="utf-8")) if e["name"] == "Humbaba Cave")
        self.assertIn("Humbaba Cave - Crystal Fragment/Humbaba Cave - Crystal Fragment",
                      [s.get("ref") for s in cave["sections"]])

    def test_one_pin_per_door_and_side_quests_placed(self) -> None:
        """A town's shops share its door: one pin, the town's, lists their checks (2026-12-20)."""
        groups = self.coords["_door_groups"]
        self.assertIn("Town of Mitra Item Shop", groups["Town of Mitra"])
        self.assertNotIn("World Map - Grandshelt", [p["map"] for p in self.coords["Town of Mitra Item Shop"]])
        mitra = json.loads((self.pack / "locations" / "continents" / "grandshelt.json").read_text(encoding="utf-8"))
        town = next(loc for loc in mitra if loc["name"] == "Town of Mitra")
        self.assertIn({"name": "Potion", "ref": "Town of Mitra Item Shop/Potion"}, town["sections"])
        # Side quests are pinned at the person who hands out the reward, with no door pin.
        quest = next(r for r in self.recs if r["name"] == "Quest: Secrets Unearthed")
        self.assertEqual((quest["map_id"], quest["x"], quest["y"]), ("2040", "-1073", "3763"))
        self.assertEqual(self.coords.get("Side Quests"), [])

    def test_places_have_their_own_tab_row(self) -> None:
        """A continent's tabs hold a tab per place; a place with several pictures holds those."""
        layout = json.loads((self.pack / "layouts" / "tracker.json").read_text(encoding="utf-8"))
        tabs = layout["tracker_default"]["content"][1]["tabs"]
        gra = next(t for t in tabs if t["title"] == "Grandshelt")["content"]["tabs"]
        mitra = next(t for t in gra if t["title"] == "Town of Mitra")
        self.assertEqual([t["title"] for t in mitra["content"]["tabs"]],
                         ["Town of Mitra 1", "Town of Mitra 10", "Town of Mitra 11"])

    def test_world_map_boss_pinned_at_its_trigger(self) -> None:
        """Ifrit is fought on the world map, at a trigger on the mountain; he had no pin (the user,
        2026-12-20). His Crystal Fragment shares his pin: side by side they read as clutter
        (Pyroviper Cave, the user, 2026-12-21)."""
        # A dungeon boss is placed at the trigger in his dungeon too, for its map tab.
        belmodar = next(r for r in self.recs if r["name"] == "Earth Shrine: Belmodar")
        self.assertEqual(belmodar["map_id"], "3000")
        self.assertNotEqual(belmodar["x"], "")
        rec = next(r for r in self.recs if r["name"] == "World Map: Ifrit")
        self.assertEqual((rec["x"], rec["y"]), ("-11624", "15843"))
        boss = self.coords["World Map: Ifrit"]
        self.assertTrue(boss)
        self.assertEqual(self.coords["World Map: Ifrit - Crystal Fragment"], [])
        self.assertIn("World Map: Ifrit - Crystal Fragment", self.coords["_stacks"]["World Map: Ifrit"])
        # The pack's Ifrit pin holds both checks.
        found = []
        for f in (self.pack / "locations").glob("*.json"):
            for entry in json.loads(f.read_text(encoding="utf-8")):
                for child in entry.get("children", []):
                    if len(child["sections"]) > 1 and child.get("map_locations") == boss:
                        found.append([s["name"] for s in child["sections"]])
        self.assertTrue(found, "no pin holding Ifrit and his fragment")
        self.assertEqual(len(found[0]), 2)

    def test_map_audit_runs(self) -> None:
        """tools/audit_poptracker_maps.py lists each map's whole pictures (the user, 2026-12-20)."""
        import audit_poptracker_maps
        lines = audit_poptracker_maps.audit(self.areas, self.work / "textures")
        self.assertTrue(lines[0].startswith("| map |"))
        self.assertTrue(any(line.startswith("| 2000 |") for line in lines), lines)

    def test_no_pin_on_an_empty_part(self) -> None:
        """tools/check_poptracker_pins.py finds pins on empty parts of their picture (the Cave of
        Waters, the user, 2026-12-20); in the test pack every pin sits on a drawn part."""
        import check_poptracker_pins
        self.assertEqual(check_poptracker_pins.off_picture(self.pack), [])

    def test_check_goes_on_the_picture_with_land(self) -> None:
        """A Gronoa shiny sat in the black sea of Dirnado's picture, whose box held it too
        (the user, 2026-12-20). The picture that shows land at the point wins."""
        def area(aid, cam):
            return dict(map_id=1000, area_id=aid, png=f"test_land_{aid}.png", world_x=0, world_y=0,
                        box_x=100, box_y=100, camera_height=cam, base_priority=0)
        sea, land = area(4, 50), area(8, 90)
        pics = {4: (2, 2, 4, bytearray(b"\0\0\0\xff") * 4), 8: (2, 2, 4, bytearray(b"\x60\x80\x40\xff") * 4)}
        cache = lambda a: pics[a["area_id"]]
        self.assertIs(pins.pick_area([sea, land], 0, 0, 0), sea, "the lower camera without the test")
        got = pins.pick_area([sea, land], 0, 0, 0, land=lambda a, x, y: pins.shows_land(a, x, y, cache))
        self.assertIs(got, land)
        pics[8] = pics[4]
        pins._inside_cache.clear()
        got = pins.pick_area([sea, land], 0, 0, 0, land=lambda a, x, y: pins.shows_land(a, x, y, cache))
        self.assertIs(got, sea, "with no land anywhere, the old rule")

    def test_every_world_door_pinned(self) -> None:
        """Mt. Thunderclap (3050) has five doors on the world map; each gets a pin (the user,
        2026-12-20: the doors had no or grey pins)."""
        doors = pins.world_doors(pins.REPO / "data/game/transitions.tsv")
        self.assertEqual(len(doors[3050]), 5)

    def test_inside_an_outline_is_on_the_map(self) -> None:
        """Town interiors are wall outlines with a clear floor: a shopkeeper in a room is on the
        map, the empty space outside the walls is not (34 shops lost their pin, 2026-12-20)."""
        w = h = 128
        px = bytearray(w * h * 4)
        for y in range(32, 96):
            for x in range(32, 96):
                if y in (32, 95) or x in (32, 95):  # a square wall
                    px[(y * w + x) * 4:(y * w + x) * 4 + 4] = b"\x80\x80\x80\xff"
        room = dict(png="test_room.png", world_x=0.0, world_y=0.0, box_x=128.0, box_y=128.0)
        cache = lambda a: (w, h, 4, px)
        pins._inside_cache.pop("test_room.png", None)
        self.assertTrue(pins.on_map(room, 0.0, 0.0, cache), "the middle of the room")
        self.assertFalse(pins.on_map(room, -60.0, -60.0, cache), "outside the walls")

    def test_drawn_grid(self) -> None:
        """The follow skips a picture with nothing drawn under the player (Felicitas, 2026-12-20)."""
        w = h = 64
        px = bytearray(w * h * 4)
        for y in range(h):
            for x in range(w // 2):  # the left half is drawn
                px[(y * w + x) * 4:(y * w + x) * 4 + 4] = b"\x80\x80\x80\xff"
        pins._inside_cache.pop("test_half.png", None)
        grid = pins.drawn_grid({"png": "test_half.png"}, lambda a: (w, h, 4, px), n=8)
        bits = [(int(grid[i // 4], 16) >> (i % 4)) & 1 for i in range(64)]
        self.assertEqual(bits[0:8], [1, 1, 1, 1, 1, 0, 0, 0], "the left half and one cell more")

    def test_dungeon_rooms_moved_together(self) -> None:
        """The Water Shrine's rooms lie far apart in its level; its picture showed one room alone
        (the user, 2026-12-20). A dungeon joins them all and closes the space between them."""
        def room(aid, wx):
            return dict(map_id=3110, area_id=aid, world_x=wx, world_y=0.0, box_x=1000.0, box_y=1000.0)
        a, b = room(1, 0.0), room(2, 20000.0)
        masks = {id(a): {(0, 0)}, id(b): {(200, 0)}}
        self.assertEqual(len(pins.joined_members(a, [a, b], masks)), 1, "a town keeps only what touches")
        members = pins.joined_members(a, [a, b], masks, near_only=False)
        self.assertEqual(len(members), 2)
        plan = pins.compact(members)
        b2 = pins.moved(members, plan)[1]
        self.assertEqual(b2["world_x"], 1000.0 + pins.COMPACT_GAP)
        # A point in the far room moves with it (capture X is world y).
        self.assertEqual(pins.moved_xy(plan, 0.0, 20100.0), (0.0, 1100.0 + pins.COMPACT_GAP))

    def test_small_strip_on_a_path_joins_it(self) -> None:
        """Rugged Mountain Path's part 3 (82 cells) shares 10 cells (12%) with part 0 under it: it
        joins, so the tab is not cut in pieces (the user, 2026-12-20). A part sharing over 25%
        is another floor."""
        p0 = dict(map_id=3230, area_id=0, world_x=0000.0, world_y=0.0, box_x=900.0, box_y=900.0)
        p3 = dict(map_id=3230, area_id=3, world_x=3000.0, world_y=0.0, box_x=900.0, box_y=900.0)
        p4 = dict(map_id=3230, area_id=4, world_x=4000.0, world_y=0.0, box_x=900.0, box_y=900.0)
        path = {(i, 0) for i in range(1822)}
        strip = {(i, 0) for i in range(10)} | {(i, 1) for i in range(72)}
        floor = {(i, 0) for i in range(30)} | {(i, 2) for i in range(52)}
        masks = {id(p0): path, id(p3): strip, id(p4): floor}
        got = [x["area_id"] for x in pins.joined_members(p3, [p0, p3, p4], masks, near_only=False)]
        self.assertEqual(sorted(got), [0, 3])

    def test_town_holds_a_small_lit_part(self) -> None:
        """Felicitas's room 1 (127 cells) lies inside the town's box and 69% on the town's cells:
        its tab showed the room alone, the town left out (map check, 2026-12-20). The town holds
        it now. Two parts of a size that overlap stay apart (another floor)."""
        town = dict(map_id=2040, area_id=0, world_x=0.0, world_y=0.0, box_x=6000.0, box_y=6000.0)
        room = dict(map_id=2040, area_id=1, world_x=500.0, world_y=500.0, box_x=1200.0, box_y=1200.0)
        floor = dict(map_id=2040, area_id=2, world_x=0.0, world_y=0.0, box_x=6000.0, box_y=6000.0)
        town_m = {(i, j) for i in range(-25, 25) for j in range(-25, 25) if (i + j) % 2 == 0}
        room_m = {(i, j) for i in range(0, 11) for j in range(0, 11)}
        floor_m = set(list(town_m)[:900])
        masks = {id(town): town_m, id(room): room_m, id(floor): floor_m}
        got = [x["area_id"] for x in pins.joined_members(room, [town, room], masks, near_only=False)]
        self.assertEqual(sorted(got), [0, 1])
        got = [x["area_id"] for x in pins.joined_members(floor, [town, floor], masks, near_only=False)]
        self.assertEqual(got, [2], "a floor of a size with the town stays apart")

    def test_stacked_floors_stay_apart(self) -> None:
        """The Dwarven Forge's parts 1 and 2 share one box and 6.5% of their drawing: stacked
        floors, each on its own picture (map check, 2026-12-20). A small ledge in the same box
        still joins (Mt. Thunderclap)."""
        def part(aid):
            return dict(map_id=2050, area_id=aid, world_x=0.0, world_y=0.0, box_x=10000.0, box_y=10000.0)
        f1, f2, ledge = part(1), part(2), part(4)
        m1 = {(i, j) for i in range(-40, 0) for j in range(-40, 2)}
        m2 = {(i, j) for i in range(0, 40) for j in range(-12, 0)} | {(-1, 0)}
        m4 = {(i, 30) for i in range(20)}
        masks = {id(f1): m1, id(f2): m2, id(ledge): m4}
        got = [x["area_id"] for x in pins.joined_members(f2, [f1, f2, ledge], masks, near_only=False)]
        self.assertEqual(sorted(got), [2, 4])

    def test_pair_rules(self) -> None:
        """Pairs judged by eye: Mysidia's arch joins the lower town; the Weapons Factory's part 1
        stays off part 4 (map check, 2026-12-20)."""
        def part(mid, aid):
            return dict(map_id=mid, area_id=aid, world_x=0.0, world_y=0.0, box_x=9000.0, box_y=9000.0)
        town, arch = part(2130, 0), part(2130, 2)
        m_town = {(i, j) for i in range(60) for j in range(50)}
        m_arch = {(i, j) for i in range(0, 25) for j in range(0, 18)}
        self.assertTrue(pins.apart_ok(town, m_town, arch, m_arch, arch, 0.25))
        wf1, wf4 = part(3130, 1), part(3130, 4)
        self.assertFalse(pins.apart_ok(wf1, m_town, wf4, m_arch, wf4, 0.25))

    def test_shopkeeper_snaps_to_the_floor(self) -> None:
        """A shopkeeper behind the counter stood on the empty part of the room's picture, and the
        shop lost its pin (Duggle, the user, 2026-12-20). It moves to the nearest floor within
        SNAP_CELLS; farther off it stays off."""
        w = h = 128
        px = bytearray(w * h * 4)
        for yy in range(20, 61):
            for xx in range(20, 61):
                px[(yy * w + xx) * 4:(yy * w + xx) * 4 + 4] = b"\xff\xff\xff\xff"
        room = dict(map_id=2160, area_id=2, png="test_snap_room.png", world_x=0.0, world_y=0.0,
                    box_x=12800.0, box_y=12800.0)
        cache = lambda a: (w, h, 4, px)  # noqa: E731
        # Pixel (column 70, row 40): world y = (70 - 64) * 100, world x = -(40 - 64) * 100.
        x, y = 2400.0, 600.0
        self.assertFalse(pins.land_near(room, x, y, cache))
        sx, sy = pins.snap_to_map(room, x, y, cache, pins.SNAP_CELLS)
        self.assertTrue(pins.land_near(room, sx, sy, cache))
        self.assertLess(abs(sy - y), 1500)
        # It lands a cell inside the floor, not on its edge.
        col = round((0.5 + sy / 12800) * 128 - 0.5)
        self.assertLessEqual(col, 59)
        self.assertIsNone(pins.snap_to_map(room, 2400.0, 5000.0, cache, pins.SNAP_CELLS))

    def test_zoom_on_a_small_lit_part(self) -> None:
        """Waterfall Way's tall basin made the other parts specks (the user, 2026-12-20): a small
        lit part gets a window round it, and pins move with the crop."""
        cw = ch = 400
        out = bytearray(cw * ch * 4)
        for y in range(ch):
            for x in range(cw):
                out[(y * cw + x) * 4 + 3] = 100            # the dimmed parts
        for y in range(300, 320):
            for x in range(350, 370):
                out[(y * cw + x) * 4 + 3] = 255            # the lit part
        box = pins.zoom_crop(cw, ch, out)
        self.assertIsNotNone(box)
        x, y, w, h = box
        self.assertEqual((w, h), (pins.ZOOM_MIN_PX, pins.ZOOM_MIN_PX))
        self.assertTrue(x <= 350 and x + w >= 370 and y <= 300 and y + h >= 320)
        self.assertEqual(len(pins.crop(cw, out, box)), w * h * 4)
        frame = (0.0, 0.0, 1.0, cw, ch, list(range(cw)), list(range(ch)), box)
        self.assertEqual(pins.frame_uv(frame, -310, 360), (360 - x, 310 - y))
        self.assertFalse(pins.in_frame(frame, *pins.frame_uv(frame, -10, 10)))
        # A big lit part keeps the whole picture.
        for y in range(0, 200):
            for x in range(0, 200):
                out[(y * cw + x) * 4 + 3] = 255
        self.assertIsNone(pins.zoom_crop(cw, ch, out))

    def test_sea_treasure_on_nearest_picture_edge(self) -> None:
        """A radar treasure out at sea, off every world picture, goes on the edge of the nearest
        picture, on its side (three of them had no pin, 2026-12-21)."""
        world = [a for a in AREAS if a["map_id"] == 1000]
        wld6 = next(a for a in world if a["area_id"] == 6)
        # Far east of Wld_6 (capture X = world y grows east).
        a, x, y = pins.edge_of_nearest(world, -wld6["world_y"], wld6["world_x"] + 5000)
        self.assertIs(a, wld6)
        u, v = pins.to_uv(a, x, y)
        self.assertGreater(u, 0.9 * a["png_w"])
        self.assertLess(u, a["png_w"])
        self.assertAlmostEqual(v, a["png_h"] / 2)
        self.assertEqual(pins.edge_of_nearest([], 0, 0), (None, 0, 0))

    def test_door_moves_to_its_own_continent(self) -> None:
        """Humbaba Cave's door (21232, -5700) lies in Dirnado's and Gronoa's pictures; it was pinned
        on Dirnado's (the user, 2026-12-21). It moves to Gronoa's, which shows land there."""
        from collections import defaultdict

        def world(aid, wx, wy, side):
            return dict(map_id=1000, area_id=aid, world_x=wx, world_y=wy, box_x=side, box_y=side,
                        png_w=512, png_h=512)
        area_of = {(1000, 6): world(6, -760, -17500, 16500), (1000, 8): world(8, -13200, -15800, 21000)}
        names = {(1000, 6): "Dirnado", (1000, 8): "Gronoa"}
        door = (21232.0, -5700.0, 1535.0)
        placed = defaultdict(list)
        placed[("Humbaba Cave", (1000, 6))].append(pins.to_uv(area_of[(1000, 6)], door[0], door[1]))
        door_at = {("Humbaba Cave", (1000, 6)): [door]}
        n = pins.move_to_own_continent(placed, door_at, area_of, names.get, {"Humbaba Cave": "Gronoa"},
                                       lambda a, x, y: True)
        self.assertEqual(n, 1)
        self.assertNotIn(("Humbaba Cave", (1000, 6)), placed)
        self.assertEqual(len(placed[("Humbaba Cave", (1000, 8))]), 1)
        # Not where Gronoa's picture is empty.
        placed2 = defaultdict(list)
        placed2[("Humbaba Cave", (1000, 6))].append((1, 1))
        self.assertEqual(pins.move_to_own_continent(placed2, door_at, area_of, names.get,
                                                    {"Humbaba Cave": "Gronoa"}, lambda a, x, y: False), 0)

    def test_shops_side_by_side_are_one_pin(self) -> None:
        """The Airship's three shops stood as three squares in a row (the user, 2026-12-21)."""
        from collections import defaultdict
        new = {"Airship Armor Shop": [{"map": "Airship 0", "x": 100, "y": 50}],
               "Airship Item Shop": [{"map": "Airship 0", "x": 114, "y": 50}],
               "Airship Weapon Shop": [{"map": "Airship 0", "x": 128, "y": 50},
                                       {"map": "World Map - Pharm", "x": 5, "y": 5}],
               "Far Shop": [{"map": "Airship 0", "x": 400, "y": 50}]}
        groups = defaultdict(set)
        pins.join_shop_pins(new, set(new), groups)
        self.assertEqual(groups["Airship Armor Shop"], {"Airship Item Shop", "Airship Weapon Shop"})
        self.assertEqual(new["Airship Item Shop"], [])
        self.assertEqual(new["Airship Weapon Shop"], [{"map": "World Map - Pharm", "x": 5, "y": 5}])
        self.assertEqual(len(new["Far Shop"]), 1)

    def test_shops_join_on_every_tab(self) -> None:
        """Shops joined on their first tab stayed apart on the others (the final pass, 2026-12-22)."""
        from collections import defaultdict
        new = {"Mitra Armor Shop": [{"map": "Mitra 0", "x": 10, "y": 10}, {"map": "Mitra 3", "x": 200, "y": 90}],
               "Mitra Item Shop": [{"map": "Mitra 0", "x": 20, "y": 10}, {"map": "Mitra 3", "x": 205, "y": 95}]}
        groups = defaultdict(set)
        pins.join_shop_pins(new, set(new), groups)
        self.assertEqual(groups["Mitra Armor Shop"], {"Mitra Item Shop"})
        self.assertEqual(new["Mitra Item Shop"], [])
        self.assertEqual(len(new["Mitra Armor Shop"]), 2)

    def test_town_zooms_only_on_a_speck(self) -> None:
        """A town's lit part zooms only under a tenth of the picture (the final pass, 2026-12-22)."""
        def picture(lit):
            out = bytearray(1000 * 1000 * 4)
            for y in range(lit):
                for x in range(lit):
                    out[(y * 1000 + x) * 4 + 3] = 255
            return out
        self.assertIsNone(pins.zoom_crop(1000, 1000, picture(150), pins.ZOOM_TOWN_BELOW))
        self.assertIsNotNone(pins.zoom_crop(1000, 1000, picture(150)))
        self.assertIsNotNone(pins.zoom_crop(1000, 1000, picture(50), pins.ZOOM_TOWN_BELOW))

    def test_crystal_tower_invisible_path_pinned(self) -> None:
        """The invisible path's chests lie in no capture box and had no pin (the user, 2026-12-21):
        a panel picture over the path gives them one."""
        for name in ("Crystal Tower - Middle Reach - Invisible Path East Branch Chest",
                     "Crystal Tower - Middle Reach - Invisible Path South Ledge Chest",
                     "Crystal Tower - Middle Reach - Invisible Path West Fork Tablet Shard"):
            got = self.coords.get(name) or []
            self.assertTrue(got, name)
            self.assertTrue(all(p["map"].startswith("Crystal Tower") for p in got), got)

    def test_pictures_drawn_alike_share_a_tab(self) -> None:
        """Four Airship tabs showed one picture (the user, 2026-12-21): alike pictures are one tab,
        and the tracker follows into it from either part."""
        names = [m["name"] for m in self.maps if "(3281)" in m["name"] or m["name"].startswith("Crystal Tower")]
        ring = [n for n in names if n.endswith(" 1") or n.endswith(" 2")]
        self.assertEqual(len(ring), 1, names)
        lua = (self.pack / "scripts/autotracking/map_areas.lua").read_text(encoding="utf-8")
        self.assertEqual(lua.count(f'tab = "{ring[0]}"'), 2, "both parts follow to the one tab")

    def test_long_strip_wrapped_into_rows(self) -> None:
        """Eight rooms in a row came out as a thin strip (Cave of Waters, map audit 2026-12-20):
        they are wrapped into rows, and a point moves with its room."""
        rooms = [dict(map_id=3080, area_id=i, world_x=i * 5000.0, world_y=0.0, box_x=1000.0, box_y=1000.0,
                      png_w=64, png_h=64) for i in range(8)]
        plan = pins.compact(rooms)
        moved = pins.moved(rooms, plan)
        x0, y0, k, cw, ch = pins.canvas_frame(moved)
        self.assertLessEqual(max(cw, ch), pins.WRAP_ASPECT * min(cw, ch))
        last = moved[-1]
        self.assertGreater(last["world_y"], 0.0, "the last room moved to a lower row")
        x, y = pins.moved_xy(plan, 0.0, 35000.0, 7)
        self.assertEqual((-x, y), (last["world_y"], last["world_x"]))

    def test_castle_pinned_at_the_capital_door(self) -> None:
        """The user (2026-12-20): Grandshelt Castle (2012) had no pin; it is reached through the
        capital, so it takes the capital's world map door."""
        path = pins.REPO / "data/game/transitions.tsv"
        ent = pins.world_entrances(path)
        self.assertNotIn(2012, ent)
        hit = pins.nearest_entrance(2012, pins.map_links(path), ent)
        self.assertIsNotNone(hit)
        self.assertIn(hit, [ent[m] for m in (2010, 2011, 2013, 2014, 2017) if m in ent])

    def test_castle_followed_early_in_the_story(self) -> None:
        """Grandshelt Castle is map 2014 early on and 2012 later; the checks are on 2012."""
        def a(m, wx):
            return dict(map_id=m, area_id=1, world_x=wx, world_y=0.0, box_x=10.0, box_y=10.0)
        by_map = {2012: [a(2012, 0.0)], 2014: [a(2014, 0.0)], 2000: [a(2000, 5.0)]}
        names = {2012: "Grandshelt Castle", 2014: "Grandshelt Castle", 2000: "Town of Mitra"}
        self.assertEqual(pins.map_aliases(by_map, names, {2012}), {2014: 2012})
        by_map[2014] = [a(2014, 99.0)]
        self.assertEqual(pins.map_aliases(by_map, names, {2012}), {}, "different pictures")

    def test_squeeze_takes_out_empty_space(self) -> None:
        """The user (2026-12-20): the castle's floors sat far apart in a mostly black picture."""
        cw, ch = 100, 10
        out = bytearray(cw * ch * 4)
        for x in (0, 1, 98, 99):  # two parts at the far ends of a wide picture
            for y in range(ch):
                out[(y * cw + x) * 4:(y * cw + x) * 4 + 4] = b"\xff\xff\xff\xff"
        nw, nh, new, cols, rows = pins.squeeze(cw, ch, out, gap=4)
        self.assertEqual((nw, nh), (2 + 4 + 2, 10))
        self.assertEqual(cols[98], 6)
        self.assertEqual(new[(0 * nw + 6) * 4 + 3], 255)
        frame = (0.0, 0.0, 1.0, cw, ch, cols, rows)
        self.assertEqual(pins.frame_uv(frame, -5, 98.5), (6.5, 5.0))

    def test_sanctum_doors_by_destination(self) -> None:
        """The user (2026-12-20): the Warrior of Light's Crystal was pinned on Kolobos's sanctum
        door, red while they stood in it. A door's toMap can be a leftover; its destinations hold."""
        ent = pins.world_entrances(pins.REPO / "data/game/transitions.tsv")
        self.assertEqual(ent[10203][:2], (13650.0, 14398.0))  # Warrior of Light: Lanzelt's door
        self.assertEqual(ent[10201][:2], (2279.0, 10291.0))   # Terra: Kolobos's door
        self.assertEqual(ent[10208][:2], (13585.0, 10300.0))  # Cloud: had no pin before
        self.assertEqual(ent[10210][:2], (-3230.0, 16310.0))  # Shantotto: its door has no toMap
        self.assertEqual(pins.door_targets({"toMap": "10200", "destinations": "10220[{flag:1000}]; 10200[!{flag:1000}]; 10220"}),
                         [10220, 10200])
        self.assertEqual(pins.door_targets({"toMap": "2180", "destinations": ""}), [2180])
        self.assertEqual(pins.door_targets({"toMap": "10218", "destinations": "10218[x]; -1[y]"}), [10218])

    @unittest.skipUnless(HAS_LUPA, "lupa not installed")
    def test_lua_follows_player_and_lights_bosses(self) -> None:
        lua = lua54.LuaRuntime(unpack_returned_tuples=True)
        lua.execute("""
            HINTS, HANDLERS, OBJ = {}, {}, {}
            Tracker = {
              FindObjectForCode = function(self, code)
                OBJ[code] = OBJ[code] or { Active = false, AcquiredCount = 0, ChestCount = 1, AvailableChestCount = 1,
                                           SetOverlay = function(self, text) self.overlay = text end,
                                           SetOverlayColor = function(self, c) self.overlay_color = c end,
                                           SetOverlayAlign = function(self, a) self.overlay_align = a end }
                return OBJ[code]
              end,
              UiHint = function(self, name, value) HINTS[#HINTS + 1] = name .. ":" .. value end,
            }
            Archipelago = { PlayerNumber = 2, TeamNumber = 0, WATCHED = nil }
            function Archipelago:AddClearHandler(n, f) HANDLERS.clear = f end
            function Archipelago:AddItemHandler(n, f) end
            function Archipelago:AddLocationHandler(n, f) HANDLERS.location = f end
            function Archipelago:AddSetReplyHandler(n, f) HANDLERS.set = f end
            function Archipelago:AddRetrievedHandler(n, f) HANDLERS.get = f end
            function Archipelago:SetNotify(keys) self.WATCHED = keys[1] end
            function Archipelago:Get(keys) end
        """)
        root = str(self.pack).replace("\\", "/")
        lua.execute(f"""
            ScriptHost = {{ LoadScript = function(self, rel) dofile("{root}/" .. rel) end }}
            dofile("{root}/scripts/logic/logic_data.lua")
            dofile("{root}/scripts/logic/logic.lua")
            dofile("{root}/scripts/autotracking/archipelago.lua")
        """)
        lua.execute("HANDLERS.clear({})")
        self.assertEqual(lua.eval("Archipelago.WATCHED"), "ffr_where_0_2")
        # Standing in the middle of Mitra's town picture opens its tab, under its continent's group.
        lua.execute("HANDLERS.set('ffr_where_0_2', { map = 2000, x = 575, y = 3800, z = 100 }, nil)")
        self.assertEqual(lua.eval("HINTS[#HINTS]"), "ActivateTab:Town of Mitra 1")
        # Mitra has more than one picture, so its own row of tabs sits between (1080p, 2026-12-20).
        self.assertEqual(lua.eval("HINTS[#HINTS - 1]"), "ActivateTab:Town of Mitra")
        self.assertEqual(lua.eval("HINTS[#HINTS - 2]"), "ActivateTab:Grandshelt")
        n = lua.eval("#HINTS")
        lua.execute("HANDLERS.set('ffr_where_0_2', { map = 2000, x = 600, y = 3810, z = 100 }, nil)")
        self.assertEqual(lua.eval("#HINTS"), n, "the same picture is not opened again")
        lua.execute("HANDLERS.set('ffr_where_9_9', { map = 1000, x = 15100, y = 20200, z = 0 }, nil)")
        self.assertEqual(lua.eval("#HINTS"), n, "another slot's key is ignored")
        lua.execute("HANDLERS.set('ffr_where_0_2', { map = 1000, x = 15100, y = 20200, z = 0 }, nil)")
        self.assertEqual(lua.eval("HINTS[#HINTS]"), "ActivateTab:World Map - Grandshelt")
        # A story boss lights up when its location is checked, and goes dark on a new connection.
        boss = next(b for b in gen_poptracker._load_module("d", gen_poptracker.APWORLD_DIR / "data.py").BOSSES
                    if b["kind"] == "story")
        code = lua.eval(f"BOSS_LOCATION_CODES[{boss['id']}]")
        self.assertTrue(code)
        lua.execute(f"HANDLERS.location({boss['id']}, 'x')")
        self.assertTrue(lua.eval(f"OBJ['{code}'].Active"))
        lua.execute("HANDLERS.clear({})")
        self.assertFalse(lua.eval(f"OBJ['{code}'].Active"))
        # A Vision's stars: the save's (the mod's `stars` line) or its awakening items, the more.
        self.assertEqual(lua.eval("OBJ['vision_amelia'].overlay"), "")
        lua.execute("HANDLERS.set('ffr_stars_0_2', { ['13017'] = 2 }, nil)")
        self.assertEqual(lua.eval("OBJ['vision_amelia'].overlay"), "\u2605\u2605")
        self.assertEqual(lua.eval("OBJ['vision_amelia'].overlay_color"), "#ffd700")  # gold, the user 2026-12-18
        self.assertEqual(lua.eval("OBJ['vision_amelia'].overlay_align"), "center")
        lua.execute("OBJ['prog_awaken_13017'].AcquiredCount = 3; FFR_DrawStars()")
        self.assertEqual(lua.eval("OBJ['vision_amelia'].overlay"), "\u2605" * 3)
        # A hinted check of this slot is marked Priority, and back to None once found (2026-12-20).
        rec = next(r for r in self.recs if r["name"] == "Town of Mitra - NW Alley Chest")
        lua.execute("Highlight = { None = 0, Priority = 3 }")
        lua.execute(f"HANDLERS.set('_read_hints_0_2', {{ {{ finding_player = 2, location = {rec['ap_id']}, found = false }} }}, nil)")
        self.assertEqual(lua.eval(f"OBJ['{rec['poptracker_path']}'].Highlight"), 3)
        lua.execute(f"HANDLERS.set('_read_hints_0_2', {{ {{ finding_player = 2, location = {rec['ap_id']}, found = true }} }}, nil)")
        self.assertEqual(lua.eval(f"OBJ['{rec['poptracker_path']}'].Highlight"), 0)


if __name__ == "__main__":
    unittest.main()

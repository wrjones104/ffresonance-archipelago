"""Places PopTracker map pins from the game's own map capture data (idea 47).

Run from the repo root, after the textures dump and tools/gen_poptracker.py:
    python tools/place_poptracker_pins.py [--pack dist/poptracker] [--textures dump/textures]
    python tools/place_poptracker_pins.py --check-dir ../pin_check   (also draws check images)
Then run tools/gen_poptracker.py again, so the locations pick up the pins.

It reads:
- data/game/land_capture.tsv: DA_MapLandCapture, one row per area picture (map, area, texture,
  world_x, world_y, box_x, box_y, priority, camera_height), written by tools/gen_from_dump.py.
  Each picture's size in pixels is read from its PNG in dump/textures.
- dist/poptracker/reference/locations.csv: every check with its map and (x, y, z).
- data/game/maps.tsv (the `same` column) and data/game/transitions.tsv (world map entrances).
- dump/textures: the PNGs.

How a game position maps onto a capture picture (fitted on 452 of 459 chests and field items,
then checked by eye on Mitra, Research Center Ruins and the world map, 2026-12-17):
    capture X = actor y, capture Y = -actor x, centred on WorldLocation.
    The picture is a square capture whose side is max(BoxSize.X, BoxSize.Y) (= 2 * CaptureCameraHeight).
    u = (0.5 + (y - WorldLocation.X) / side) * png_w
    v = (0.5 + (-x - WorldLocation.Y) / side) * png_h      (v runs down the picture)

It writes, inside the pack:
- images/maps/<folder>/<file>.png: the pictures that get at least one pin.
- maps/maps.json: one PopTracker map per picture. A world map picture is named after the continent
  most of its pins belong to ("World Map - Grandshelt").
- map_coords.json: one pin per check, keyed by the check's name (gen_poptracker.py makes each such
  check a child location of its town or dungeon), and for each town or dungeon location only its
  world map entrance pin. Entries for names this script does not know are kept as they are.
- layouts/tracker.json: the items panel beside the maps, as tabs per continent.
- scripts/autotracking/map_areas.lua: every map id's pictures, so the pack opens the tab the player
  stands on (the mod's `where` line, put in data storage by the client).
The map images are the game's own art: never ship them in a shared pack.
Plain Python 3; no packages needed.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import shutil
import struct
import zlib
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
V_DOWN = True
WORLD_MAP = 1000


# ---------- PNG (8-bit RGB/RGBA, not interlaced), for the check images ----------

def png_read(path: Path) -> tuple[int, int, int, bytearray]:
    data = path.read_bytes()
    pos, idat = 8, b""
    w = h = ctype = 0
    while pos < len(data):
        ln, = struct.unpack(">I", data[pos:pos + 4])
        tag = data[pos + 4:pos + 8]
        body = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if tag == b"IHDR":
            w, h, depth, ctype, _, _, inter = struct.unpack(">IIBBBBB", body)
            if depth != 8 or ctype not in (2, 6) or inter:
                raise ValueError(f"{path.name}: unsupported PNG (depth {depth}, type {ctype})")
        elif tag == b"IDAT":
            idat += body
    bpp = 4 if ctype == 6 else 3
    raw = zlib.decompress(idat)
    stride = w * bpp
    out = bytearray(h * stride)
    prev = bytearray(stride)
    i = 0
    for row in range(h):
        f = raw[i]
        line = bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if f == 1:
                line[x] = (line[x] + a) & 255
            elif f == 2:
                line[x] = (line[x] + b) & 255
            elif f == 3:
                line[x] = (line[x] + ((a + b) >> 1)) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out[row * stride:(row + 1) * stride] = line
        prev = line
    return w, h, bpp, out


def png_write(path: Path, w: int, h: int, bpp: int, px: bytearray) -> None:
    stride = w * bpp
    raw = b"".join(b"\0" + bytes(px[r * stride:(r + 1) * stride]) for r in range(h))

    def chunk(tag, body):
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body) & 0xffffffff)

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"
                     + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6 if bpp == 4 else 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def draw_dot(w, h, bpp, px, cx, cy, r=6, rgb=(255, 0, 0)):
    for y in range(int(cy) - r, int(cy) + r + 1):
        for x in range(int(cx) - r, int(cx) + r + 1):
            if 0 <= x < w and 0 <= y < h and (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                o = (y * w + x) * bpp
                edge = (x - cx) ** 2 + (y - cy) ** 2 > (r - 2) ** 2
                px[o:o + 3] = bytes((255, 255, 255) if edge else rgb)
                if bpp == 4:
                    px[o + 3] = 255


# ---------- placement ----------

def to_uv(area, x, y, v_down=V_DOWN):
    # The capture is square: its side is the box's longer edge (CaptureCameraHeight is half of it),
    # centred on WorldLocation. Stretching the picture to BoxSize put pins off the floor.
    side = max(area["box_x"], area["box_y"])
    fu = 0.5 + (y - area["world_x"]) / side
    fv = 0.5 + (-x - area["world_y"]) / side
    if not v_down:
        fv = 1 - fv
    return fu * area["png_w"], fv * area["png_h"]


def inside(area, x, y, square=False):
    bx, by = area["box_x"], area["box_y"]
    if square:
        bx = by = max(bx, by)
    return abs(y - area["world_x"]) <= bx / 2 and abs(-x - area["world_y"]) <= by / 2


EDGE_MARGIN = 0.03  # share of the picture's side kept between an edge pin and the edge


def edge_of_nearest(cands, x, y):
    """The area whose square picture lies nearest to (x, y), and the point moved onto that picture,
    just inside its edge. For a point outside every picture of its map (radar treasures at sea)."""
    best = None
    for a in cands:
        half = max(a["box_x"], a["box_y"]) / 2
        inner = half * (1 - 2 * EDGE_MARGIN)
        # capture space: X = world y, Y = -world x
        cx = min(max(y, a["world_x"] - inner), a["world_x"] + inner)
        cy = min(max(-x, a["world_y"] - inner), a["world_y"] + inner)
        d = (cx - y) ** 2 + (cy + x) ** 2
        if best is None or d < best[0]:
            best = (d, a, -cy, cx)
    if best is None:
        return None, x, y
    return best[1], best[2], best[3]


def pick_area(cands, x, y, z, land=None):
    """The picture a point shows on: inside the area's box (or else its square picture), then the
    lowest camera above the point, then the higher BasePriolity. archipelago.lua does the same.
    With `land(a, x, y)`, a picture that is not empty at the point comes first: a Gronoa shiny
    sat in the black sea of Dirnado's picture, whose box also holds it (the user, 2026-12-20)."""
    hits = [a for a in cands if inside(a, x, y)]
    if not hits:  # the picture is square, so it can show a point just outside the area's box
        hits = [a for a in cands if inside(a, x, y, square=True)]
    if not hits:
        return None
    if land is not None:
        hits = [a for a in hits if land(a, x, y)] or hits
    above = [a for a in hits if a["camera_height"] > z]
    pool = above or hits
    return min(pool, key=lambda a: (a["camera_height"] if above else 0, -a["base_priority"]))


INSIDE_N = 128  # cells per side for the inside-the-map test
_inside_cache: dict = {}


def inside_cells(a, px_cache):
    """The cells of the area's square picture that are on the map: drawn, or closed in by what is
    drawn. Town interiors are drawn as wall outlines with a clear floor, so a shopkeeper in a room
    was "off the picture" by the drawn pixels alone (34 shops lost their pin, 2026-12-20). A cell
    the empty space from the picture's edge reaches is off the map; the drawn cells are widened
    by one first, so a door gap does not let the outside in. None when the picture is missing."""
    if a["png"] in _inside_cache:
        return _inside_cache[a["png"]]
    try:
        w, h, bpp, px = px_cache(a)
    except OSError:
        _inside_cache[a["png"]] = None
        return None
    n = INSIDE_N
    drawn = bytearray(n * n)
    step = max(1, min(w, h) // (n * 2))
    for py in range(0, h, step):
        cy = min(n - 1, py * n // h)
        row = py * w
        for qx in range(0, w, step):
            o = (row + qx) * bpp
            if (bpp == 4 and px[o + 3] <= 16) or px[o] + px[o + 1] + px[o + 2] < 24:
                continue
            drawn[cy * n + min(n - 1, qx * n // w)] = 1
    wall = bytearray(n * n)
    for i in range(n * n):
        if drawn[i]:
            y, x = divmod(i, n)
            for yy in range(max(0, y - 1), min(n, y + 2)):
                for xx in range(max(0, x - 1), min(n, x + 2)):
                    wall[yy * n + xx] = 1
    outside = bytearray(n * n)
    stack = [i for i in range(n * n) if (i < n or i >= n * (n - 1) or i % n in (0, n - 1)) and not wall[i]]
    for i in stack:
        outside[i] = 1
    while stack:
        i = stack.pop()
        y, x = divmod(i, n)
        for j in ((i - n) if y > 0 else -1, (i + n) if y < n - 1 else -1, (i - 1) if x > 0 else -1,
                  (i + 1) if x < n - 1 else -1):
            if j >= 0 and not wall[j] and not outside[j]:
                outside[j] = 1
                stack.append(j)
    cells = bytearray(0 if outside[i] else 1 for i in range(n * n))
    _inside_cache[a["png"]] = cells
    return cells


def on_map(a, x, y, px_cache, tol: int = 0) -> bool:
    """Whether world (x, y) is on the area's picture (inside_cells), within `tol` cells."""
    cells = inside_cells(a, px_cache)
    if cells is None:
        return True
    side = max(a["box_x"], a["box_y"])
    n = INSIDE_N
    cx = int((0.5 + (y - a["world_x"]) / side) * n)
    cy = int((0.5 + (-x - a["world_y"]) / side) * n)
    for yy in range(cy - tol, cy + tol + 1):
        for xx in range(cx - tol, cx + tol + 1):
            if 0 <= xx < n and 0 <= yy < n and cells[yy * n + xx]:
                return True
    return False


def shows_land(a, x, y, px_cache) -> bool:
    """Whether the area's picture shows the map at world (x, y): a Gronoa shiny sat in the empty
    sea of Dirnado's picture (2026-12-20)."""
    return on_map(a, x, y, px_cache)


def land_near(a, x, y, px_cache, radius: int = 2) -> bool:
    """Whether world (x, y) is on the area's picture, within `radius` cells (4 px at 512)."""
    return on_map(a, x, y, px_cache, tol=radius)


def snap_to_map(a, x, y, px_cache, radius: int):
    """The world point of the nearest cell on the area's picture within `radius` cells of world
    (x, y), or None."""
    cells = inside_cells(a, px_cache)
    if cells is None:
        return x, y
    side = max(a["box_x"], a["box_y"])
    n = INSIDE_N
    cx = int((0.5 + (y - a["world_x"]) / side) * n)
    cy = int((0.5 + (-x - a["world_y"]) / side) * n)
    def deep(xx, yy):
        # A cell with the map two cells all round it (the map is widened by one): the edge of a strip's soft glow counts as drawn, and
        # the Zoldaad capital's shops sat just off its market (v26 check, 2026-12-20).
        return all(0 <= xx + dx < n and 0 <= yy + dy < n and cells[(yy + dy) * n + xx + dx]
                   for dx in range(-2, 3) for dy in range(-2, 3))

    best = None
    for want_deep in (True, False):
        for yy in range(max(0, cy - radius), min(n, cy + radius + 1)):
            for xx in range(max(0, cx - radius), min(n, cx + radius + 1)):
                d = (xx - cx) ** 2 + (yy - cy) ** 2
                if (cells[yy * n + xx] and d <= radius * radius and (best is None or d < best[0])
                        and (not want_deep or deep(xx, yy))):
                    best = (d, xx, yy)
        if best is not None:
            break
    if best is None:
        return None
    _, xx, yy = best
    wy = a["world_x"] + ((xx + 0.5) / n - 0.5) * side
    wx = -(a["world_y"] + ((yy + 0.5) / n - 0.5) * side)
    return wx, wy


# A shopkeeper or the Arena's host stands behind a counter, on the empty part of a 512 px room
# picture (21 to 65 px from the floor, 36 shops and Arena ranks with no pin, the user in Duggle,
# 2026-12-20). Their pin moves to the nearest floor within this many cells (70 px at 512).
SNAP_CELLS = 18
SHOP_NEAR = 20  # pixels: shops' pins this close on one tab become one pin
STACK_NEAR = 8  # pixels: a check's pins this close to another's of its place become one pin
SNAPPED = ("SHOPS", "ARENA_BATTLES")


# Checks placed from where an event starts, not from an object in the level: a fight's trigger
# or an NPC can stand outside every picture (Kolobos Ruins' Hunger sat on the top edge of 9
# tabs, 2026-12-20). Off the picture, such a check keeps no pin of its own and stays listed on
# its place's pin.
EVENT_PLACED = ("BOSSES", "FRAGMENTS", "SIDE_QUESTS", "SHOPS", "ARENA_BATTLES")


GRID = 32  # cells per side of an area's drawn-cells grid in map_areas.lua


def drawn_grid(a, px_cache, n: int = GRID) -> str:
    """Which cells of the area's square picture are on the map (inside_cells), as hex (4 cells
    a digit, row by row), one cell around each included. The follow skips a picture whose cell
    under the player is off the map: in Felicitas a small part's box held the main street, and
    the tracker showed that part while the player stood in the street (the user, 2026-12-20)."""
    cells = inside_cells(a, px_cache)
    if cells is None:
        return ""
    m = INSIDE_N
    on = [[False] * n for _ in range(n)]
    for i, c in enumerate(cells):
        if c:
            y, x = divmod(i, m)
            on[y * n // m][x * n // m] = True
    grown = [[any(on[j][i] for j in range(max(0, y - 1), min(n, y + 2)) for i in range(max(0, x - 1), min(n, x + 2)))
              for x in range(n)] for y in range(n)]
    bits = [grown[y][x] for y in range(n) for x in range(n)]
    return "".join(f"{sum(1 << b for b in range(4) if bits[i + b]):x}" for i in range(0, len(bits), 4))


def spaced(name: str) -> str:
    """LandOfTheCrystals -> Land Of The Crystals."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)


def lua_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def build_map_areas_lua(by_map_tabs: dict[int, list[dict]]) -> str:
    """MAP_AREAS[map id] = the pictures with a tab that the player can stand in on that map."""
    lines = ["-- Written by tools/place_poptracker_pins.py. Do not edit by hand.",
             "-- MAP_AREAS[map id]: each picture's box (world centre wx, wy and size bx, by in capture",
             "-- axes), camera height, priority, tab and tab group, for following the player's map.",
             "MAP_AREAS = {"]
    for mid in sorted(by_map_tabs):
        lines.append(f"  [{mid}] = {{")
        for a in by_map_tabs[mid]:
            lines.append(
                f"    {{ wx = {a['world_x']:g}, wy = {a['world_y']:g}, bx = {a['box_x']:g}, by = {a['box_y']:g}, "
                f"cam = {a['camera_height']:g}, prio = {a['base_priority']}, "
                f"tab = {lua_str(a['tab'])}, group = {lua_str(a['group'])}"
                + (f", grid = {lua_str(a['grid'])}" if a.get("grid") else "")
                + (f", loc = {lua_str(a['loc'])}" if a.get("loc") else "") + " },")
        lines.append("  },")
    lines.append("}")
    return "\n".join(lines) + "\n"


def png_size(path: Path) -> tuple[int, int] | None:
    """A PNG's width and height, from its header."""
    try:
        with open(path, "rb") as f:
            head = f.read(24)
    except OSError:
        return None
    if len(head) < 24 or head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


def door_targets(t: dict[str, str]) -> list[int]:
    """The maps a door really leads to: each map in its `destinations` (one per flag condition,
    such as `10223[{flag:1003}]; 10203[!{flag:1003}]`), else its `toMap`.

    A door's `toMap` can be a leftover: every sanctum door on the world map says 10200, and the
    Lanzelt and Kolobos sanctum doors name each other's map. Pinned by `toMap`, the Warrior of
    Light's Crystal sat on the Kolobos door, red there, while that door is Terra's (the user,
    2026-12-20)."""
    out = []
    for part in (t.get("destinations") or "").split(";"):
        head = part.strip().split("[", 1)[0].strip()
        if head.lstrip("-").isdigit() and int(head) > 0 and int(head) not in out:
            out.append(int(head))
    if not out and t.get("toMap") not in (None, "", "-1"):
        out.append(int(t["toMap"]))
    return out


def world_entrances(path: Path) -> dict[int, tuple[float, float, float]]:
    """Map id -> where its door stands on the world map."""
    entrances: dict[int, tuple[float, float, float]] = {}
    with open(path, encoding="utf-8") as f:
        for t in csv.DictReader(f, delimiter="\t"):
            if t["map"] != str(WORLD_MAP):
                continue
            for m in door_targets(t):
                entrances.setdefault(m, (float(t["x"]), float(t["y"]), float(t["z"] or 0)))
    return entrances


def world_doors(path: Path, near: float = 600.0) -> dict[int, list[tuple[float, float, float]]]:
    """Map id -> every door it has on the world map, doors closer than `near` counted once.
    Mt. Thunderclap has four; only the first had a pin (the user, 2026-12-20)."""
    doors: dict[int, list[tuple[float, float, float]]] = defaultdict(list)
    with open(path, encoding="utf-8") as f:
        for t in csv.DictReader(f, delimiter="\t"):
            if t["map"] != str(WORLD_MAP):
                continue
            xyz = (float(t["x"]), float(t["y"]), float(t["z"] or 0))
            for m in door_targets(t):
                if all(math.hypot(xyz[0] - d[0], xyz[1] - d[1]) >= near for d in doors[m]):
                    doors[m].append(xyz)
    return dict(doors)


# ---------- whole-location pictures (the user, 2026-12-20) ----------
# The game keeps a town or dungeon as several pictures, one per part, and its own map draws them
# together. A tab showing one part alone jumped from piece to piece "like a puzzle". Each tab now
# shows the whole location: every part that does not lie on top of this one (another floor, or an
# overview of the whole), the tab's own part bright and the others dimmed.

MASK_CELL = 100.0      # world units per mask cell
MAX_CANVAS = 1600      # pixels, the longer side of a joined picture
DIM_ALPHA = 0.4        # the other parts' opacity


def square(a):
    """The capture square in capture space (X = world y, Y = -world x): x0, y0, side."""
    side = max(a["box_x"], a["box_y"])
    return a["world_x"] - side / 2, a["world_y"] - side / 2, side


def area_mask(a, px_cache) -> set:
    """The capture cells this part's picture covers (alpha over 16)."""
    w, h, bpp, px = px_cache(a)
    x0, y0, side = square(a)
    cells = set()
    step = max(1, w // 128)
    for py in range(0, h, step):
        row = py * w
        for qx in range(0, w, step):
            o = (row + qx) * bpp
            if bpp == 4 and px[o + 3] <= 16:
                continue
            if bpp == 3 and px[o] + px[o + 1] + px[o + 2] < 24:
                continue
            cx = x0 + (qx + 0.5) / w * side
            cy = y0 + (py + 0.5) / h * side
            cells.add((int(cx // MASK_CELL), int(cy // MASK_CELL)))
    return cells


def overlap(m1: set, m2: set) -> float:
    if not m1 or not m2:
        return 0.0
    return len(m1 & m2) / min(len(m1), len(m2))


HOLD_RATIO = 1.8   # a part this many times the anchor's drawn cells can hold it
HOLD_INSIDE = 0.85  # share of the anchor's drawn cells that must lie in the holder's box


def in_box(mask: set, b) -> float:
    """The share of a mask's cells whose centre lies in b's capture box."""
    if not mask:
        return 0.0
    x0, x1 = b["world_x"] - b["box_x"] / 2, b["world_x"] + b["box_x"] / 2
    y0, y1 = b["world_y"] - b["box_y"] / 2, b["world_y"] + b["box_y"] / 2
    n = sum(1 for (i, j) in mask
            if x0 <= (i + 0.5) * MASK_CELL <= x1 and y0 <= (j + 0.5) * MASK_CELL <= y1)
    return n / len(mask)


def holds(big, big_mask: set, small, small_mask: set) -> bool:
    """Whether `big` is the place around `small`: many times its size, with `small` inside its box."""
    return (len(big_mask) >= HOLD_RATIO * max(1, len(small_mask))
            and in_box(small_mask, big) >= HOLD_INSIDE)


STACK_BOX = 0.9     # parts sharing this much of their boxes...
STACK_CELLS = 300   # ...and both drawing at least this many cells are stacked floors


def box_share(a, b) -> float:
    """How much of the smaller of two capture boxes the other covers (0 to 1)."""
    def rect(r):
        return (r["world_x"] - r["box_x"] / 2, r["world_x"] + r["box_x"] / 2,
                r["world_y"] - r["box_y"] / 2, r["world_y"] + r["box_y"] / 2)
    ax0, ax1, ay0, ay1 = rect(a)
    bx0, bx1, by0, by1 = rect(b)
    w = max(0.0, min(ax1, bx1) - max(ax0, bx0))
    h = max(0.0, min(ay1, by1) - max(ay0, by0))
    small = min(a["box_x"] * a["box_y"], b["box_x"] * b["box_y"]) or 1.0
    return w * h / small


# Pairs no measure tells apart, judged by eye on the user's PC (map check, 2026-12-20):
# (map, part, part) -> True to draw them together, False to keep them apart. Mysidia's arch and
# Dragon's Maw's hook lie in a big part's box like Mt. Thunderclap's other floor, with the same
# overlap (12%), but belong to it; the Weapons Factory's part 1 runs through part 4.
PAIR_RULES: dict[tuple[int, int, int], bool] = {
    (2130, 0, 2): True,
    (3010, 1, 2): True,
    (3130, 1, 4): False,
}


def apart_ok(a, ma: set, c, mc: set, anchor, limit: float) -> bool:
    """Whether part `a` may be drawn with the chosen part `c`."""
    lo, hi = sorted((a.get("area_id"), c.get("area_id")))
    rule = PAIR_RULES.get((a.get("map_id"), lo, hi))
    if rule is not None:
        return rule
    if overlap(ma, mc) > limit:
        # Over a quarter of the smaller one's drawing is shared: another floor, unless `a` is
        # the place around a much smaller anchor.
        return c is anchor and holds(a, ma, c, mc)
    return not (box_share(a, c) >= STACK_BOX and min(len(ma), len(mc)) >= STACK_CELLS)


def joined_members(anchor, parts, masks, limit=0.25, near_only=True) -> list:
    """The parts drawn with `anchor`: those that cover little of what the parts already chosen
    cover. Another floor in the same place, or an overview of the whole, is left out."""
    chosen = [anchor]
    for a in sorted(parts, key=lambda a: (-len(masks[id(a)]), a["area_id"])):
        if a is anchor:
            continue
        # Another floor: over 25% of its drawn cells lie on a chosen part's. A 10% limit split
        # castles, the Dwarven Forge and Rugged Mountain Path (a strip sharing 12% with the path
        # under it, the user, 2026-12-20). A rule by boxes (a part mostly inside a chosen part's
        # box) split seven more maps, Mt. Thunderclap and Mt. Reizan among them: a small ledge or
        # bridge lies inside a big part's box. Measured on the real pictures, 2026-12-20.
        # A part that holds a much smaller anchor (a balcony, a ledge or a room over the town)
        # is the place around it, not another floor: Felicitas's small room, Dilmagia's and
        # Sian's bars and 14 more lit parts floated alone with the town left out (map check,
        # 2026-12-20). The overlap is counted on the smaller part, so it read as a floor.
        # Two big parts in nearly the same box whose drawings barely meet are stacked floors (the
        # Tower of Mysidia's round floors, the Dwarven Forge's levels, map check 2026-12-20).
        if all(apart_ok(a, masks[id(a)], c, masks[id(c)], anchor, limit) for c in chosen):
            chosen.append(a)
    # Only what is next to the parts already joined: the game keeps a town's houses far off in the
    # level, and joining them made Mitra a long strip with the town a speck at one end (v16).
    # A dungeon's rooms lie far apart too, but belong in one picture (the Water Shrine, 2026-12-20):
    # `compact` closes the space between them.
    if not near_only:
        return chosen
    near = [anchor]
    rest = [a for a in chosen if a is not anchor]
    grew = True
    while grew:
        grew = False
        for a in list(rest):
            if any(square_gap(a, b) <= 0.1 * min(square(a)[2], square(b)[2]) for b in near):
                near.append(a)
                rest.remove(a)
                grew = True
    return near


def square_gap(a, b) -> float:
    """The gap between two capture squares, 0 when they touch or overlap."""
    ax, ay, asd = square(a)
    bx, by, bsd = square(b)
    gx = max(0.0, max(ax, bx) - min(ax + asd, bx + bsd))
    gy = max(0.0, max(ay, by) - min(ay + asd, by + bsd))
    return max(gx, gy)


COMPACT_GAP = 300.0  # capture units left between a dungeon's rooms once moved together


WRAP_ASPECT = 3.0  # a whole picture longer than this many times its height is wrapped into rows


def compact(members, gap: float = COMPACT_GAP):
    """How to move each part so the empty space between parts is at most `gap` along each
    capture axis (the Water Shrine's rooms lie thousands of units apart in its level, so one
    picture of them was mostly empty), and then wrap a long strip into rows, or a tall one into
    columns (the Cave of Waters and the Dungeon came out 1300 x 260, their rooms tiny; map audit,
    2026-12-20). Returns {"xs", "ys": (start, end, shift) spans, "extra": {area id: (dx, dy)},
    "squares": the parts' squares with their area ids}."""
    def plan(spans):
        merged = []
        for lo, hi in sorted(spans):
            if merged and lo <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], hi)
            else:
                merged.append([lo, hi])
        out, d, prev = [], 0.0, None
        for lo, hi in merged:
            if prev is not None and lo - prev > gap:
                d += lo - prev - gap
            out.append((lo, hi, d))
            prev = hi
        return out
    sq = [square(a) for a in members]
    xs = plan([(q[0], q[0] + q[2]) for q in sq])
    ys = plan([(q[1], q[1] + q[2]) for q in sq])
    extra = {a["area_id"]: (0.0, 0.0) for a in members}
    if members:
        cx = [q[0] - shift_by(xs, q[0]) for q in sq]
        cy = [q[1] - shift_by(ys, q[1]) for q in sq]
        x0, x1 = min(cx), max(c + q[2] for c, q in zip(cx, sq))
        y0, y1 = min(cy), max(c + q[2] for c, q in zip(cy, sq))
        w, h = x1 - x0, y1 - y0
        if w > WRAP_ASPECT * h or h > WRAP_ASPECT * w:
            wide = w > h
            long_, short = (w, h) if wide else (h, w)
            k = max(2, round((long_ / (1.5 * short)) ** 0.5))
            band = long_ / k
            for a, c_x, c_y in zip(members, cx, cy):
                start = (c_x - x0) if wide else (c_y - y0)
                r = min(k - 1, int(start // band))
                if wide:
                    extra[a["area_id"]] = (-r * band, r * (short + gap))
                else:
                    extra[a["area_id"]] = (r * (short + gap), -r * band)
    return {"xs": xs, "ys": ys, "extra": extra,
            "squares": [(q[0], q[1], q[2], a["area_id"]) for q, a in zip(sq, members)]}


def shift_by(spans, v: float) -> float:
    """The shift of the last span that starts at or before v (0 before the first)."""
    d = 0.0
    for lo, _hi, s in spans:
        if lo <= v:
            d = s
    return d


def moved(members, plan):
    """Copies of the parts moved by `compact`'s plan."""
    if not plan:
        return list(members)
    out = []
    for a in members:
        x0, y0, _ = square(a)
        ex, ey = plan["extra"].get(a["area_id"], (0.0, 0.0))
        out.append(dict(a, world_x=a["world_x"] - shift_by(plan["xs"], x0) + ex,
                        world_y=a["world_y"] - shift_by(plan["ys"], y0) + ey))
    return out


def moved_xy(plan, x: float, y: float, area_id=None) -> tuple[float, float]:
    """A world point moved by `compact`'s plan (capture X is world y, capture Y is -world x),
    with the part it lies in."""
    if not plan:
        return x, y
    cx, cy = y, -x
    ex = ey = 0.0
    if area_id in plan["extra"]:
        ex, ey = plan["extra"][area_id]
    else:
        for qx, qy, side, aid in plan["squares"]:
            if qx <= cx <= qx + side and qy <= cy <= qy + side:
                ex, ey = plan["extra"].get(aid, (0.0, 0.0))
                break
    mx = cx - shift_by(plan["xs"], cx) + ex
    my = cy - shift_by(plan["ys"], cy) + ey
    return -my, mx


def canvas_frame(members):
    """The joined picture's frame: capture-space origin, pixels per unit, size."""
    sq = [square(a) for a in members]
    x0 = min(q[0] for q in sq)
    y0 = min(q[1] for q in sq)
    x1 = max(q[0] + q[2] for q in sq)
    y1 = max(q[1] + q[2] for q in sq)
    k = max(a["png_w"] / square(a)[2] for a in members)
    k = min(k, MAX_CANVAS / max(x1 - x0, y1 - y0))
    return x0, y0, k, max(1, round((x1 - x0) * k)), max(1, round((y1 - y0) * k))


def frame_uv(frame, x, y):
    x0, y0, k = frame[0], frame[1], frame[2]
    u, v = (y - x0) * k, (-x - y0) * k
    if len(frame) > 5:  # squeezed: move the point the way its row and column moved
        cols, rows = frame[5], frame[6]
        u = cols[min(len(cols) - 1, max(0, int(u)))] + (u - int(u))
        v = rows[min(len(rows) - 1, max(0, int(v)))] + (v - int(v))
    if len(frame) > 7 and frame[7]:  # zoomed in on the lit part: the crop's corner
        u, v = u - frame[7][0], v - frame[7][1]
    return u, v


def in_frame(frame, u, v) -> bool:
    """Whether a pixel lies on the (cropped) picture."""
    if len(frame) > 7 and frame[7]:
        return 0 <= u < frame[7][2] and 0 <= v < frame[7][3]
    return True


# A lit part smaller than this share of its whole picture's longer side is zoomed in on: the
# picture is cut to a window round it, the lit part about ZOOM_FILL of the window, the rest still
# seen around it. Waterfall Way's tall basin and Sanctissimus's big hall made the other parts
# specks, and the Water Shrine's rooms small islands (the user, 2026-12-20).
ZOOM_BELOW = 0.25
# A town zooms only on a speck: its houses keep the town round them, but Grandshelt Castle 8 and
# Mysidia's small pieces were a few pixels on the whole picture (the final pass, 2026-12-22).
ZOOM_TOWN_BELOW = 0.1
ZOOM_FILL = 0.4
# The window is at least this share of the picture's longer side and this many pixels: a lit
# part a few pixels wide gave a 28 px tab, blown up and blurred (v28 check, 2026-12-20).
ZOOM_MIN_SHARE = 0.3
ZOOM_MIN_PX = 250
LIT_ALPHA = 110  # the lit part is drawn at full alpha, the others at DIM_ALPHA (at most 102)


def zoom_crop(cw: int, ch: int, out: bytearray, below: float = ZOOM_BELOW):
    """The window (x, y, w, h) round the lit part, or None to keep the whole picture."""
    x0 = y0 = None
    x1 = y1 = -1
    for y in range(ch):
        row = out[y * cw * 4 + 3:(y + 1) * cw * 4:4]
        xs = [x for x, a in enumerate(row) if a > LIT_ALPHA]
        if xs:
            x0 = xs[0] if x0 is None else min(x0, xs[0])
            x1 = max(x1, xs[-1])
            y0 = y if y0 is None else y0
            y1 = y
    if x0 is None:
        return None
    lit = max(x1 - x0 + 1, y1 - y0 + 1)
    if lit >= below * max(cw, ch):
        return None
    side = max(lit / ZOOM_FILL, ZOOM_MIN_SHARE * max(cw, ch), ZOOM_MIN_PX)
    w, h = min(cw, round(side)), min(ch, round(side))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    wx = int(min(max(0, cx - w / 2), cw - w))
    wy = int(min(max(0, cy - h / 2), ch - h))
    return wx, wy, w, h


def crop(cw: int, out: bytearray, box) -> bytearray:
    x, y, w, h = box
    new = bytearray(w * h * 4)
    for r in range(h):
        new[r * w * 4:(r + 1) * w * 4] = out[((y + r) * cw + x) * 4:((y + r) * cw + x + w) * 4]
    return new


SQUEEZE_GAP = 24  # pixels left between parts once the empty space is taken out


def squeeze(cw: int, ch: int, out: bytearray, gap: int = SQUEEZE_GAP):
    """Take out empty rows and columns, leaving `gap` pixels between parts and at the edges.

    The game keeps the castle's floors far apart in its level, so the joined picture was mostly
    black, the floors small dots in it (the user, 2026-12-20). Returns the new size and picture,
    and where each old column and row went."""
    col_used = [False] * cw
    row_used = [False] * ch
    for y in range(ch):
        base = y * cw * 4
        alphas = out[base + 3:base + cw * 4:4]
        if any(alphas):
            row_used[y] = True
            for x, a in enumerate(alphas):
                if a:
                    col_used[x] = True

    def plan(used):
        keep, run = [], 0
        for i, u in enumerate(used):
            if u:
                keep.append(i)
                run = 0
            else:
                run += 1
                if run <= gap:
                    keep.append(i)
        # Trim the empty edges down to `gap` too.
        while len(keep) > 1 and keep[-1] >= len(used) - 1 and not used[keep[-1]] \
                and sum(1 for i in keep[-gap - 1:] if not used[i]) > gap:
            keep.pop()
        lead = 0
        while lead < len(used) and not used[lead]:
            lead += 1
        if lead > gap:
            keep = [i for i in keep if i >= lead - gap]
        mapping, j = [], 0
        kept = set(keep)
        for i in range(len(used)):
            mapping.append(j)
            if i in kept:
                j += 1
        return keep, mapping

    if not any(row_used):
        return cw, ch, out, list(range(cw)), list(range(ch))
    keep_c, col_map = plan(col_used)
    keep_r, row_map = plan(row_used)
    nw, nh = len(keep_c), len(keep_r)
    new = bytearray(nw * nh * 4)
    for ny, oy in enumerate(keep_r):
        src = out[oy * cw * 4:(oy + 1) * cw * 4]
        row = bytearray(nw * 4)
        for nx, ox in enumerate(keep_c):
            row[nx * 4:nx * 4 + 4] = src[ox * 4:ox * 4 + 4]
        new[ny * nw * 4:(ny + 1) * nw * 4] = row
    return nw, nh, new, col_map, row_map


def draw_joined(anchor, members, frame, px_cache) -> tuple[int, int, bytearray]:
    """Draw the parts onto one RGBA picture: the others dimmed first, the anchor on top."""
    fx0, fy0, k, cw, ch = frame
    out = bytearray(cw * ch * 4)
    order = [a for a in members if a is not anchor] + [anchor]
    for a in order:
        w, h, bpp, px = px_cache(a)
        x0, y0, side = square(a)
        dx0 = max(0, int((x0 - fx0) * k))
        dy0 = max(0, int((y0 - fy0) * k))
        dx1 = min(cw, int((x0 + side - fx0) * k + 0.999))
        dy1 = min(ch, int((y0 + side - fy0) * k + 0.999))
        if dx1 <= dx0 or dy1 <= dy0:
            continue
        cols = [min(w - 1, max(0, int(((fx0 + (dx + 0.5) / k) - x0) / side * w))) for dx in range(dx0, dx1)]
        dim = a is not anchor
        for dy in range(dy0, dy1):
            sy = min(h - 1, max(0, int(((fy0 + (dy + 0.5) / k) - y0) / side * h)))
            srow = sy * w
            drow = (dy * cw + dx0) * 4
            for n, sx in enumerate(cols):
                o = (srow + sx) * bpp
                alpha = px[o + 3] if bpp == 4 else 255
                if alpha <= 16:
                    continue
                if dim:
                    alpha = int(alpha * DIM_ALPHA)
                d = drow + n * 4
                out[d:d + 4] = bytes((px[o], px[o + 1], px[o + 2], alpha))
    return cw, ch, out


def join_shop_pins(new: dict, whole, door_groups) -> None:
    """Shops whose pins stand on one spot of a tab (the Airship's shopkeepers stand side by side)
    become one pin, the first shop's, listing the others (as `_door_groups`): three squares in a
    row read as clutter (the user, 2026-12-21)."""
    shop_pins = [(loc, pin) for loc in sorted(whole) for pin in new.get(loc, [])
                 if not pin["map"].startswith("World Map")]

    def near(p, q):
        return p["map"] == q["map"] and abs(q["x"] - p["x"]) <= SHOP_NEAR and abs(q["y"] - p["y"]) <= SHOP_NEAR

    # Joined per tab: a shop joined on its host's first tab stayed apart on the others (2026-12-22,
    # the final pass: the Airship's three shops on tabs 2 to 4, two shops in most towns).
    joined = set()                      # (shop, tab)
    for i, (loc, pin) in enumerate(shop_pins):
        if (loc, pin["map"]) in joined:
            continue
        # Grown a pin at a time, so a row of shopkeepers joins although its ends lie apart.
        spots, others, grew = [pin], set(), True
        while grew:
            grew = False
            for o, q in shop_pins[i + 1:]:
                if o != loc and (o, q["map"]) not in joined and not any(q is sp for sp in spots) \
                        and any(near(sp, q) for sp in spots):
                    others.add(o)
                    spots.append(q)
                    grew = True
        joined.update((o, pin["map"]) for o in others)
        if not others:
            continue
        door_groups[loc].update(others)
        for o in others:
            new[o] = [q for q in new[o] if not any(q is sp for sp in spots)]


def move_to_own_continent(placed, door_at, area_of, continent, continent_of_loc, land) -> int:
    """Move a world map door pin to its own continent's picture when that one shows the door too:
    Humbaba Cave's island lies on the edge of Dirnado's picture, and the cave was pinned there,
    not on Gronoa's (the user, 2026-12-21). Returns how many pins moved."""
    world_keys = sorted(k for k in area_of if k[0] == WORLD_MAP)
    moved_n = 0
    for (pt_loc, key), hits in sorted(door_at.items()):
        want = continent_of_loc.get(pt_loc)
        if not want or continent(key) == want:
            continue
        for hit in hits:
            other = next((k for k in world_keys if k != key and continent(k) == want
                          and inside(area_of[k], hit[0], hit[1], square=True)
                          and land(area_of[k], hit[0], hit[1])), None)
            if other is None:
                continue
            uv = to_uv(area_of[key], hit[0], hit[1])
            placed[(pt_loc, key)] = [p for p in placed[(pt_loc, key)] if p != uv]
            placed[(pt_loc, other)].append(to_uv(area_of[other], hit[0], hit[1]))
            moved_n += 1
        if not placed[(pt_loc, key)]:
            del placed[(pt_loc, key)]
    return moved_n


def map_links(path: Path) -> dict[int, set[int]]:
    """Map id -> the maps its doors lead to and the maps whose doors lead to it (not the world map)."""
    links: dict[int, set[int]] = defaultdict(set)
    with open(path, encoding="utf-8") as f:
        for t in csv.DictReader(f, delimiter="\t"):
            if not t["map"].isdigit() or int(t["map"]) == WORLD_MAP:
                continue
            for m in door_targets(t):
                if m != WORLD_MAP and m != int(t["map"]):
                    links[int(t["map"])].add(m)
                    links[m].add(int(t["map"]))
    return links


def nearest_entrance(mid: int, links: dict[int, set[int]], entrances: dict, depth: int = 3):
    """The world map door of the nearest map that has one, a few doors away at most.

    Grandshelt Castle has no door on the world map: it is reached through the capital, so it had
    no pin at all (the user, 2026-12-20). It now takes the capital's door."""
    seen, frontier = {mid}, [mid]
    for _ in range(depth):
        nxt = []
        for m in frontier:
            for n in sorted(links.get(m, ())):
                if n in seen:
                    continue
                if n in entrances:
                    return entrances[n]
                seen.add(n)
                nxt.append(n)
        frontier = nxt
    return None


def map_aliases(by_map: dict, names: dict, with_tabs: set) -> dict[int, int]:
    """Map id -> a map with tabs that has the same name and the same capture boxes."""
    def boxes(m):
        return sorted((a["world_x"], a["world_y"], a["box_x"], a["box_y"]) for a in by_map.get(m, []))

    out = {}
    for mid in sorted(by_map):
        if mid in with_tabs or mid == WORLD_MAP:
            continue
        for other in sorted(with_tabs):
            if other != WORLD_MAP and names.get(other) == names.get(mid) and names.get(mid) \
                    and boxes(other) and set(boxes(mid)) <= set(boxes(other)):
                out[mid] = other
                break
    return out


# Pictures the game does not have. The Crystal Tower's invisible path (Middle Reach) lies between
# two pictures, in no capture box, and the game's map shows nothing there either: its three chests
# and its tablet shard had no pin, and the tower's tab looked broken (the user, 2026-12-21). A
# faint panel over the path's box gives them a place, joined to the rooms on either side.
# (map, area, capture centre X and Y, box X and Y), the box from the checks with a margin,
# reaching the pictures above and below.
EXTRA_AREAS = [
    (3280, 90, -59965.0, -5335.0, 8710.0, 5110.0),
]
EXTRA_DIR = "_extra_pictures"


def extra_areas(pack: Path) -> list[dict]:
    """EXTRA_AREAS as land capture rows, with their panel pictures written under the pack."""
    out = []
    for mid, aid, wx, wy, bx, by in EXTRA_AREAS:
        n = 256
        side = max(bx, by)
        x0, x1 = round((0.5 - bx / side / 2) * n), round((0.5 + bx / side / 2) * n)
        y0, y1 = round((0.5 - by / side / 2) * n), round((0.5 + by / side / 2) * n)
        px = bytearray(n * n * 4)
        for y in range(y0, y1):
            for x in range(x0, x1):
                edge = min(x - x0, x1 - 1 - x, y - y0, y1 - 1 - y) < 2
                px[(y * n + x) * 4:(y * n + x) * 4 + 4] = bytes((170, 140, 230, 200) if edge else (120, 95, 180, 110))
        path = pack / EXTRA_DIR / f"Extra_{mid}_{aid}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        png_write(path, n, n, 4, px)
        out.append({"map_id": mid, "area_id": aid, "png": str(path.resolve()), "png_w": n, "png_h": n,
                    "world_x": wx, "world_y": wy, "box_x": bx, "box_y": by,
                    "base_priority": 10, "camera_height": max(bx, by) / 2})
    return out


def load_areas(table: Path, textures: Path) -> list[dict]:
    """The land capture rows whose picture is in the textures dump, with its path and size. A map
    with only a Debug picture has it as its texture; one whose shipping picture is missing from
    the dump falls back to the Debug copy."""
    areas = []
    with open(table, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if not r["texture"]:
                continue
            for rel in (r["texture"], "Debug/" + r["texture"]):
                png = f"FFRS/Content/{rel}.png"
                size = png_size(textures / png)
                if size:
                    break
            else:
                continue
            areas.append({
                "map_id": int(r["map"]), "area_id": int(r["area"]), "png": png,
                "png_w": size[0], "png_h": size[1],
                "world_x": float(r["world_x"]), "world_y": float(r["world_y"]),
                "box_x": float(r["box_x"]), "box_y": float(r["box_y"]),
                "base_priority": int(r["priority"]), "camera_height": float(r["camera_height"]),
            })
    return areas


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--land-capture", type=Path, default=REPO / "data" / "game" / "land_capture.tsv")
    ap.add_argument("--pack", type=Path, default=REPO / "dist" / "poptracker")
    ap.add_argument("--textures", type=Path, default=REPO / "dump" / "textures")
    ap.add_argument("--check-dir", type=Path, default=None, help="draw check images both ways")
    ap.add_argument("--check-maps", default="2000,1000", help="map ids for the check images")
    ap.add_argument("--verbose", action="store_true", help="name every check that got no pin")
    args = ap.parse_args(argv)

    areas = load_areas(args.land_capture, args.textures) + extra_areas(args.pack)
    by_map = defaultdict(list)
    for a in areas:
        by_map[a["map_id"]].append(a)
    same_of, names, island = {}, {}, {}
    with open(REPO / "data/game/maps.tsv", encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            same_of[int(r["id"])] = int(r["same"])
            names[int(r["id"])] = r["name"] or r["key"]
            island[int(r["id"])] = r["island"]
    group = defaultdict(set)  # map id -> itself plus maps that point at it with `same`
    for mid, s in same_of.items():
        group[mid].add(mid)
        if s != -1:
            group[s].add(mid)
            group[mid].add(s)

    cache = {}

    def px_cache(a):
        if a["png"] not in cache:
            cache[a["png"]] = png_read(args.textures / a["png"])
        return cache[a["png"]]

    with open(args.pack / "reference/locations.csv", encoding="utf-8") as f:
        recs = list(csv.DictReader(f))
    placed = defaultdict(list)          # (pt_loc, area key) -> [(u, v)]: world map entrances
    check_pins = {}                     # check name -> (area key, (u, v))
    check_xy = {}                       # check name -> world (x, y)
    area_of = {}
    skipped = defaultdict(list)
    loc_maps = defaultdict(set)         # pt_loc -> map ids of its checks
    continent_of_loc = {}
    # A shop and an Arena rank are one pin for the whole list, at the shopkeeper or the Arena's
    # host, not a pin per item (2026-12-20).
    whole = {r["poptracker_path"][1:].split("/", 1)[0] for r in recs
             if r["category"] in ("SHOPS", "ARENA_BATTLES")}
    loc_pin_of = {}                     # pt_loc -> the check whose place its own pin takes
    for r in recs:
        pt_loc = r["poptracker_path"][1:].split("/", 1)[0]
        if r["map_id"]:
            loc_maps[pt_loc].add(int(r["map_id"]))
        continent_of_loc.setdefault(pt_loc, r["continent"])
        if r["x"] == "":
            continue
        if pt_loc in whole:
            if pt_loc in loc_pin_of:
                continue
            loc_pin_of[pt_loc] = r["name"]
        mid, x, y, z = int(r["map_id"]), float(r["x"]), float(r["y"]), float(r["z"] or 0)
        cands = [a for m in sorted(group.get(mid, {mid})) for a in by_map.get(m, [])]
        if not cands:
            skipped["map has no capture picture"].append(r["name"])
            continue
        a = pick_area(cands, x, y, z, land=lambda b, px_, py_: shows_land(b, px_, py_, px_cache))
        if a is None and mid == WORLD_MAP:
            # Open sea: three radar treasures lie outside every world picture (2026-12-21). The pin
            # goes on the edge of the nearest one, on the side the treasure lies.
            a, x, y = edge_of_nearest(cands, x, y)
        if a is None:
            skipped["outside every capture box of its map"].append(r["name"])
            continue
        # By the place, not the row: an Arena rank's first row with a position is its BOSSES row.
        if (r["category"] in SNAPPED or pt_loc in whole) and mid != WORLD_MAP \
                and not land_near(a, x, y, px_cache):
            x, y = snap_to_map(a, x, y, px_cache, SNAP_CELLS) or (x, y)
        if r["category"] in EVENT_PLACED and mid != WORLD_MAP and not land_near(a, x, y, px_cache):
            skipped["event off its map's pictures"].append(r["name"])
            if loc_pin_of.get(pt_loc) == r["name"]:
                loc_pin_of[pt_loc] = None  # one shop or Arena rank is tried once
            continue
        key = (a["map_id"], a["area_id"])
        area_of[key] = a
        check_pins[r["name"]] = (key, to_uv(a, x, y))
        check_xy[r["name"]] = (x, y)

    # World map entrances: a door on map 1000 to map M pins every location with checks on M.
    entrances = world_entrances(REPO / "data/game/transitions.tsv")
    entrance_pins = 0
    door_at = defaultdict(list)         # (pt_loc, world area key) -> the doors' world points
    links = map_links(REPO / "data/game/transitions.tsv")
    doors = world_doors(REPO / "data/game/transitions.tsv")
    for pt_loc, mids in loc_maps.items():
        # Side quests are one list across the world, each pinned at its own place.
        if WORLD_MAP in mids or pt_loc == "Side Quests":
            continue
        for mid in sorted(mids):
            hits = next((doors[m] for m in sorted(group.get(mid, {mid})) if m in doors), None)
            if hits is None:
                hit = nearest_entrance(mid, links, entrances)
                hits = [hit] if hit is not None else []
            found = False
            for hit in hits:
                a = pick_area(by_map[WORLD_MAP], *hit,
                              land=lambda b, px_, py_: shows_land(b, px_, py_, px_cache))
                if a is None:
                    continue
                key = (a["map_id"], a["area_id"])
                area_of[key] = a
                placed[(pt_loc, key)].append(to_uv(a, hit[0], hit[1]))
                door_at[(pt_loc, key)].append(hit)
                entrance_pins += 1
                found = True
            if found:
                break

    # Whole-location pictures for every tab off the world map. Each part a whole picture shows gets
    # a tab of its own, so the part the player stands in can be lit: the castle's throne room has
    # no check, and the middle floor lit up while the player stood in it (the user, 2026-12-20).
    # Every other picture of a map with a tab gets one too: a small room on another floor, such as
    # one in Waterfall Way, is in no whole picture, and the tracker stayed on the basin while the
    # player stood in it (the user, 2026-12-20).
    for mid in sorted({k[0] for k in area_of if k[0] != WORLD_MAP}):
        for b in by_map.get(mid, []):
            if b["map_id"] == mid:
                area_of.setdefault((mid, b["area_id"]), b)
    frames, members_of, mask_cache, drawn_of, plan_of = {}, {}, {}, {}, {}
    todo = sorted(k for k in area_of if k[0] != WORLD_MAP)
    while todo:
        key = todo.pop(0)
        if key in members_of:
            continue
        parts = [b for m in sorted(group.get(key[0], {key[0]})) for b in by_map.get(m, [])
                 if b["map_id"] == key[0]]
        for b in parts:
            if id(b) not in mask_cache:
                mask_cache[id(b)] = area_mask(b, px_cache)
        masks = {id(b): mask_cache[id(b)] for b in parts}
        # Every map joins all its parts and moves them together, towns too: a Felicitas house
        # stood alone on its tab, apart from the town (the user, 2026-12-20). `compact` keeps a
        # town's far-off houses from making a long strip (Mitra, v16).
        members = joined_members(area_of[key], parts, masks, near_only=False)
        members_of[key] = members
        plan_of[key] = compact(members)
        drawn_of[key] = moved(members, plan_of[key])
        frames[key] = canvas_frame(drawn_of[key])
        for m in members:
            mk = (m["map_id"], m["area_id"])
            if mk not in area_of:
                area_of[mk] = m
                todo.append(mk)

    # Which continent each picture belongs to: the most common continent of its pins.
    loc_of_check = {r["name"]: r["poptracker_path"][1:].split("/", 1)[0] for r in recs}
    continent_of_check = {r["name"]: r["continent"] for r in recs}
    votes = defaultdict(Counter)
    for (pt_loc, key) in placed:
        votes[key][continent_of_loc.get(pt_loc) or "Other"] += 1
    for name, (key, _) in check_pins.items():
        votes[key][continent_of_check.get(name) or continent_of_loc.get(loc_of_check[name]) or "Other"] += 1

    def continent(key):
        a = area_of[key]
        if a["map_id"] != WORLD_MAP:
            c = island.get(a["map_id"])
            if c and c != "None":
                return c
        common = [c for c, _ in votes[key].most_common() if c and c != "None"]
        return common[0] if common else "Other"

    # A door that two continents' pictures both show goes on its own continent's: Humbaba Cave's
    # island lies on the edge of Dirnado's picture, and the cave was pinned there, not on
    # Gronoa's (the user, 2026-12-21).
    move_to_own_continent(placed, door_at, area_of, continent, continent_of_loc,
                          lambda b, x, y: shows_land(b, x, y, px_cache))

    # Map tabs. A world map picture takes its continent's name (the user, 2026-12-17).
    used_names = defaultdict(set)
    for k in area_of:
        used_names[names.get(k[0], str(k[0]))].add(k[0])
    world_names = Counter(spaced(continent(k)) for k in area_of if k[0] == WORLD_MAP)
    tab_names, loc_names = {}, {}
    for key in sorted(area_of):
        a = area_of[key]
        if a["map_id"] == WORLD_MAP:
            c = spaced(continent(key))
            tab_names[key] = f"World Map - {c}" + (f" {a['area_id']}" if world_names[c] > 1 else "")
            continue
        base = names.get(a["map_id"], str(a["map_id"]))
        if len(used_names.get(base, ())) > 1:  # two maps share a name (Fina's Psyche)
            base = f"{base} ({a['map_id']})"
        tab_names[key] = f"{base} {a['area_id']}"
        loc_names[key] = base

    def tab_name(key):
        return tab_names[key]

    def img_rel(a):
        p = Path(a["png"])
        return f"images/maps/{p.parent.name}/{p.name}"

    # A picture drawn the same as another of its map is that one's tab: the Airship's four ring
    # pictures came out alike, and four tabs showed one thing (the user, 2026-12-21).
    maps_json, tab_w, seen_pictures, same_tab = [], {}, {}, {}
    for key in sorted(area_of):
        a = area_of[key]
        dst = args.pack / img_rel(a)
        dst.parent.mkdir(parents=True, exist_ok=True)
        if key in frames:
            drawn = drawn_of[key]
            anchor = next(m for m in drawn if m["area_id"] == a["area_id"])
            cw, ch, out = draw_joined(anchor, drawn, frames[key], px_cache)
            cw, ch, out, cols, rows = squeeze(cw, ch, out)
            # A town only on a speck: a town's house shown without the town read as "the house is
            # single again" (the user, 2026-12-20).
            box = zoom_crop(cw, ch, out, ZOOM_BELOW if a["map_id"] >= 3000 else ZOOM_TOWN_BELOW)
            if box:
                out, cw, ch = crop(cw, out, box), box[2], box[3]
            frames[key] = frames[key][:5] + (cols, rows, box)
            digest = (key[0], cw, ch, zlib.crc32(out), len(out))
            if digest in seen_pictures:
                same_tab[key] = seen_pictures[digest]
                tab_names[key] = tab_names[seen_pictures[digest]]
                continue
            seen_pictures[digest] = key
            png_write(dst, cw, ch, 4, out)
            tab_w[tab_name(key)] = cw
        else:
            shutil.copy2(args.textures / a["png"], dst)
            tab_w[tab_name(key)] = a["png_w"]
        maps_json.append({"name": tab_name(key), "location_size": 16, "location_border_thickness": 2,
                          "img": img_rel(a)})
    (args.pack / "maps").mkdir(exist_ok=True)
    (args.pack / "maps/maps.json").write_text(json.dumps(maps_json, indent=2), encoding="utf-8")

    # Pins.
    coords_path = args.pack / "map_coords.json"
    coords = json.loads(coords_path.read_text(encoding="utf-8")) if coords_path.is_file() else {}
    # A town or dungeon keeps only its world map entrance pin; each check gets its own pin, keyed
    # by the check's name, which gen_poptracker.py turns into a child location.
    new = {loc: [] for loc in loc_maps}
    for (pt_loc, key), pts in sorted(placed.items()):
        for u, v in pts:
            new[pt_loc].append({"map": tab_name(key), "x": round(u), "y": round(v)})
    # A check named like its place (a cave master: "Humbaba Cave") is the place's own section,
    # so its pins join the place's world map pin instead of replacing it: the caves lost their
    # world map pin (the user, 2026-12-20).
    for name, (key, (u, v)) in sorted(check_pins.items()):
        keep = new.get(name, []) if name in loc_maps else []
        if key not in frames:
            new[name] = keep + [{"map": tab_name(key), "x": round(u), "y": round(v)}]
            continue
        # On every tab whose whole picture shows the check's part, its own tab first.
        x, y = check_xy[name]
        tabs_with = [key] + [t for t in sorted(frames) if t != key
                             and any((m["map_id"], m["area_id"]) == key for m in members_of[t])]
        pins_here = []
        for t in tabs_with:
            u2, v2 = frame_uv(frames[t], *moved_xy(plan_of[t], x, y, key[1]))
            if t != key and not in_frame(frames[t], u2, v2):
                continue  # cut off a tab zoomed in on another part
            pins_here.append({"map": tab_name(t), "x": round(u2), "y": round(v2)})
        new[name] = keep + pins_here
    # A whole shop's or Arena rank's pin goes on its own location, beside its world map door pin.
    for pt_loc, name in sorted(loc_pin_of.items()):
        if name in new and name in check_pins:
            new[pt_loc] = new.get(pt_loc, []) + new.pop(name)
            check_pins.pop(name)
    # One pin per door: places whose world map pins stand on the same door (a town and its
    # shops) become one pin, the town's, that lists their checks too (gen_poptracker.py adds
    # them as `ref` sections from "_door_groups"). Stacked, only the top one could be clicked.
    at_door = defaultdict(list)
    for (pt_loc, key), pts in sorted(placed.items()):
        for u, v in pts:
            at_door[(tab_name(key), round(u), round(v))].append(pt_loc)
    door_groups = defaultdict(set)
    for spot, locs in sorted(at_door.items()):
        locs = sorted(set(locs), key=lambda n: (len(n), n))
        if len(locs) < 2:
            continue
        host = locs[0]
        for other in locs[1:]:
            door_groups[host].add(other)
            new[other] = [pin for pin in new[other]
                          if (pin["map"], pin["x"], pin["y"]) != spot]
    join_shop_pins(new, whole, door_groups)
    new["_door_groups"] = {h: sorted(o) for h, o in sorted(door_groups.items())}
    # Two checks at one place (a world map boss and its Crystal Fragment) would hide each other:
    # the later one moves right until it is clear. Only check pins: a town's shops all have their
    # own pin on its door, and moved apart they showed as double and triple squares (the user,
    # 2026-12-20).
    # Tabs that share a picture (same_tab) gave a check the same pin twice.
    for name, pins_ in new.items():
        if isinstance(pins_, list):
            uniq = []
            for pin in pins_:
                if pin not in uniq:
                    uniq.append(pin)
            new[name] = uniq
    # Two checks on one spot (a cave master and its Crystal Fragment, a world map
    # boss and its fragment) are one pin, the first check's, listing the other (`_stacks`, which
    # gen_poptracker.py turns into a section of the first's location). Side by side, they read as
    # clutter (Pyroviper Cave, the user, 2026-12-21). Only when every pin of the second lies on
    # the first's; otherwise it moves right until it is clear, as before.
    def near(p, q):
        return p["map"] == q["map"] and abs(p["x"] - q["x"]) <= STACK_NEAR and abs(p["y"] - q["y"]) <= STACK_NEAR

    stacks = defaultdict(list)
    stacked = set()
    hosts = []
    for name in sorted(check_pins, key=lambda n: (len(n), n)):
        host = next((h for h in hosts
                     if new[name] and all(any(near(p, q) for q in new[h]) for p in new[name])), None)
        if host is None:
            hosts.append(name)
            continue
        stacks[host].append(name)
        stacked.add(name)
        new[name] = []
    taken = set()
    for name in sorted(check_pins):
        if name in stacked:
            continue
        for pin in new[name]:
            step = 14
            while (pin["map"], pin["x"], pin["y"]) in taken:
                # Leftwards at the picture's right edge (a fragment fell off a cropped tab, v28).
                if pin["x"] + step >= tab_w.get(pin["map"], 1 << 30):
                    step = -14
                pin["x"] += step
            taken.add((pin["map"], pin["x"], pin["y"]))
    new["_stacks"] = {h: sorted(o) for h, o in sorted(stacks.items())}
    coords.update(new)
    coords_path.write_text(json.dumps(coords, indent=2), encoding="utf-8")

    pinned_tabs = {pin["map"] for name, pins in new.items() if not name.startswith("_") for pin in pins}
    # Layout: the items panel on the left, maps as tabs grouped by continent.
    group_of = {key: ("World Map" if key[0] == WORLD_MAP else spaced(continent(key))) for key in area_of}
    groups = defaultdict(list)
    for key in sorted(area_of):
        groups[group_of[key]].append(key)
    order = ["World Map"] + sorted(g for g in groups if g != "World Map")
    tabs = []
    # A place with more than one picture gets its own row of tabs inside its continent's: one row
    # of every picture of a continent grew taller than a 1080p window and cut the map off at the
    # bottom (Weapons Factory, the user, 2026-12-20).
    loc_tab = {}
    for g in order:
        if g not in groups:
            continue
        per_loc = defaultdict(list)
        for k in groups[g]:
            if k not in same_tab:
                per_loc[loc_names.get(k)].append(k)
        # A place's pictures with no pin go to the end of its row: they are kept only so the
        # tracker can follow the player into them (2026-12-20).
        for ln in per_loc:
            per_loc[ln].sort(key=lambda k: (tab_name(k) not in pinned_tabs, k))
        inner = []
        for k in sorted((k for k in groups[g] if k not in same_tab),
                        key=lambda k: (loc_names.get(k) or tab_name(k), per_loc[loc_names.get(k)].index(k))):
            ln = loc_names.get(k)
            if ln is None or len(per_loc[ln]) == 1:
                inner.append({"title": tab_name(k), "content": {"type": "map", "maps": [tab_name(k)]}})
            elif per_loc[ln][0] == k:
                parts = [{"title": tab_name(m), "content": {"type": "map", "maps": [tab_name(m)]}}
                         for m in per_loc[ln]]
                inner.append({"title": ln, "content": {"type": "tabbed", "tabs": parts}})
                for m in per_loc[ln]:
                    loc_tab[m] = ln
        tabs.append({"title": g, "content": {"type": "tabbed", "tabs": inner}})
    for k, orig in same_tab.items():
        if orig in loc_tab:
            loc_tab[k] = loc_tab[orig]
    tracker = {"tracker_default": {"type": "dock", "dropshadow": True, "content": [
        {"type": "dock", "dock": "left", "v_alignment": "stretch",
         "content": {"type": "layout", "key": "shared_item_grid"}},
        {"type": "tabbed", "tabs": tabs},
    ]}}
    (args.pack / "layouts").mkdir(exist_ok=True)
    (args.pack / "layouts/tracker.json").write_text(json.dumps(tracker, indent=2), encoding="utf-8")

    # Following the player: every map id that has a picture with a tab, its own and its `same` maps'.
    by_map_tabs = defaultdict(list)
    # `group` also holds the sameMapIds, such as 2002 for the castle, which are not maps of their own
    # but are what the game reports there (GetSameMapId): the tracker never followed into the castle
    # or the capital (the user, 2026-12-20).
    for mid in sorted(set(same_of) | set(by_map) | set(group)):
        for m in sorted(group.get(mid, {mid})):
            for a in by_map.get(m, []):
                key = (a["map_id"], a["area_id"])
                if key in area_of:
                    if "grid" not in a:
                        a["grid"] = drawn_grid(a, px_cache)
                    by_map_tabs[mid].append(dict(a, tab=tab_name(key), group=group_of[key],
                                                   loc=loc_tab.get(key)))
    # A map with no tab of its own follows a map of the same name with the same pictures' boxes:
    # Grandshelt Castle is 2014 early in the story and 2012 later, and all its checks are on
    # 2012, so the tracker stayed put inside the castle (the user, 2026-12-20).
    for mid, alias in sorted(map_aliases(by_map, names, set(by_map_tabs)).items()):
        if mid not in by_map_tabs:
            by_map_tabs[mid] = list(by_map_tabs[alias])
    lua_path = args.pack / "scripts/autotracking/map_areas.lua"
    lua_path.parent.mkdir(parents=True, exist_ok=True)
    lua_path.write_text(build_map_areas_lua(by_map_tabs), encoding="utf-8")

    # Check images.
    if args.check_dir:
        args.check_dir.mkdir(parents=True, exist_ok=True)
        for mid_s in args.check_maps.split(","):
            mid = int(mid_s)
            for v_down in (True, False):
                per_area = defaultdict(list)
                for r in recs:
                    if r["x"] == "" or int(r["map_id"]) not in group.get(mid, {mid}):
                        continue
                    cands = [a for m in sorted(group.get(mid, {mid})) for a in by_map.get(m, [])]
                    a = pick_area(cands, float(r["x"]), float(r["y"]), float(r["z"] or 0))
                    if a:
                        per_area[(a["map_id"], a["area_id"])].append(
                            to_uv(a, float(r["x"]), float(r["y"]), v_down))
                for (am, aid), pts in sorted(per_area.items(), key=lambda kv: -len(kv[1]))[:2]:
                    a = next(x for x in areas if x["map_id"] == am and x["area_id"] == aid)
                    w, h, bpp, px = png_read(args.textures / a["png"])
                    for u, v in pts:
                        draw_dot(w, h, bpp, px, u, v)
                    png_write(args.check_dir / f"{am}_{aid}_{'vdown' if v_down else 'vup'}.png", w, h, bpp, px)

    total_checks = sum(1 for r in recs if r["x"] != "")
    n_skip = sum(len(v) for v in skipped.values())
    print(f"pins: {total_checks - n_skip} of {total_checks} checks with a position placed, "
          f"{len(check_pins)} check pins, {entrance_pins} world map entrance pins, "
          f"{len(maps_json)} map tabs in {len(tabs)} groups, {len(by_map_tabs)} map ids followed")
    for why, names_ in skipped.items():
        print(f"skipped ({why}): {len(names_)}" + (": " + "; ".join(names_) if args.verbose else ""))


if __name__ == "__main__":
    main()

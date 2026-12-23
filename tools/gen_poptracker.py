"""Generates a PopTracker pack scaffold, auto-tracking mappings, synced logic Lua,
and contributor reference tables from apworld/ff_resonance/data.py and data/*.tsv.

    python tools/gen_poptracker.py [--out dist/poptracker] [--textures dump/textures] [--coords path] [--no-textures]
"""
from __future__ import annotations

import argparse
import ast
import csv
import importlib.util
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
APWORLD_DIR = REPO_ROOT / "apworld" / "ff_resonance"
DEFAULT_OUT = REPO_ROOT / "dist" / "poptracker"
DEFAULT_TEXTURES = REPO_ROOT / "dump" / "textures"

ISLAND_TO_CONTINENT = {
    "Grandshelt": "Grandshelt",
    "Lanzelt": "Lanzelt",
    "Kolobos": "Kolobos",
    "Dirnado": "Dirnado",
    "Olderion": "Olderion",
    "Zoldaad": "Zoldaad",
    "MagiNationMysidia": "Mysidia",
    "Gronoa": "Gronoa",
    "Pharm": "Pharm",
    "LandOfTheCrystals": "Crystal Tower",
    "None": "World Map",
}

CONTINENT_ORDER = [
    "Grandshelt", "Lanzelt", "Kolobos", "Dirnado",
    "Olderion", "Zoldaad", "Mysidia", "Gronoa", "Pharm",
]

# Boss kinds shown in the items panel, and each boss's face picture (filled in from the dump).
BOSS_PANEL_KINDS = ("story", "cave")
# Boss -> DT_UnitParameter's FaceIconId, the number in Icon/Unit_Face_Timeline/ICON_UnitFace_mons<NNNN>
# (read from the dump on 2026-12-17). A story boss's face is its unit id; a cave master reuses
# another monster's face.
BOSS_FACE_IDS: dict[str, int] = {
    "Earth Shrine: Belmodar": 401, "Kolobos Ruins: The Hunger": 113, "Siren's Tower: Siren": 451,
    "Dwarven Forge: Mom Bomb": 447, "Mobliz Shipyard: Adrastea": 407, "Wind Shrine: Aether": 409,
    "Cave of Waters: Wave Lopros": 199, "Lake Dorr: Leviathan": 459, "Weapons Factory: Ignis": 413,
    "Zoldaad Castle: Emperor of Zoldaad": 426, "Zoldaad Castle: Lazarov": 415, "Nameless Ruins: Tellus": 421,
    "Arcane Library: Byblos": 428, "Fina's Psyche: Archwitch Fina": 416, "Tower of Mysidia: Tellus": 421,
    "Rugged Mountain Path: Lux": 417, "Gronoa Shrine: Elfdrit": 418, "Sanctissimus Shrine: Gelidus": 420,
    "Mt. Reizan: Ignis": 413, "Forest Path: Tellus": 421, "Wandering Lands: Umbra": 400,
    "Crystal Tower: Dante": 161,
    "Crystal Tower: Behemoth": 422, "Water Shrine: Alluvion": 411, "Sanctissimus Shrine: Arch Gargoyles": 248,
    "Sanctissimus Shrine: Yakhanati": 250, "Sanctissimus Shrine: Test Rider": 160,
    "Sanctissimus Shrine: Dad Bomb": 446, "Sanctissimus Shrine: Archaeoaevis": 448,
    "Sanctissimus Shrine: Dragon": 443, "Mt. Thunderclap: Liquid Thunder": 440,
    "Nameless Ruins: Liquid Flame": 439, "Nameless Ruins: Iron Giant": 445, "Mobliz Shipyard: Guardian": 406,
    "Marauder Cave": 70, "Shoggoth Cave": 150, "Rukh Cave": 136, "Mindflayer Cave": 274,
    "Pyroviper Cave": 206, "Gogmagog Cave": 185, "Salome Cave": 170, "Jotunn Cave": 181,
    "Malboro Varietas Cave": 256, "Tartarosaurus Cave": 201, "Catacumba Cave": 268,
    "Necromonarch Cave": 272, "Humbaba Cave": 130, "Titanoraidos Cave": 208, "Malboro Menace Cave": 404,
}
# Bosses that stand away from their story trigger, by battle group (G.STORY_BOSSES' `at` in game.lua).
# Umbra's own trigger is a door at the edge of the picture (round 219).
MOVED_BOSSES: dict[int, tuple[int, str, str, str]] = {9049: (3272, "16981", "1662", "302")}
BOSS_FACE_IMAGES: dict[str, str] = {
    name: f"images/icons/faces/ICON_UnitFace_mons{face:04d}.png" for name, face in BOSS_FACE_IDS.items()
}
# Icons recoloured when the pack is built: name -> (source in the pack, tinted copy, RGB).
# The chocobo in chocobo yellow (the user, 2026-12-18); the game's map icon is grey.
TINTED_ICONS: dict[str, tuple[str, str, tuple[int, int, int]]] = {
    "chocobo": ("images/icons/map/ICON_MAP_L_Chocobo.png", "images/icons/tinted/chocobo.png", (248, 200, 40)),
}
# Each continent unlock gets its own colour and a short name on the town icon, so the nine look
# different at a glance. The colours are the user's list of each continent's look (2026-12-20).
# Name -> (label, RGB).
CONTINENT_LOOKS: dict[str, tuple[str, tuple[int, int, int]]] = {
    "Grandshelt": ("GRA", (110, 205, 90)),   # green meadows
    "Lanzelt": ("LAN", (235, 195, 120)),     # desert sand
    "Kolobos": ("KOL", (60, 220, 205)),      # beaches: turquoise sea
    "Dirnado": ("DIR", (250, 225, 60)),      # mountains and lightning
    "Olderion": ("OLD", (140, 195, 255)),    # water, pastel blue
    "Zoldaad": ("ZOL", (240, 85, 30)),       # lava and fire
    "Mysidia": ("MYS", (230, 240, 255)),     # snow
    "Gronoa": ("GRO", (155, 90, 210)),       # decay and purple mist
    "Pharm": ("PHA", (245, 145, 195)),       # cherry blossom (Sian; the user agreed)
}
# Tinted copies that get a label printed on them: dest -> label.
TINT_LABELS: dict[str, str] = {}
for _name, (_label, _rgb) in CONTINENT_LOOKS.items():
    TINTED_ICONS[f"continent_{_name.lower()}"] = (
        "images/icons/map/ICON_MAP_L_Town.png", f"images/icons/tinted/town_{_name.lower()}.png", _rgb)
    TINT_LABELS[f"images/icons/tinted/town_{_name.lower()}.png"] = _label


# A 5x7 pixel font for the continent labels: one string of 7 rows of 5 bits per letter.
PIXEL_FONT: dict[str, tuple[int, ...]] = {
    "A": (0b01110, 0b10001, 0b10001, 0b11111, 0b10001, 0b10001, 0b10001),
    "D": (0b11110, 0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b11110),
    "G": (0b01110, 0b10001, 0b10000, 0b10111, 0b10001, 0b10001, 0b01111),
    "H": (0b10001, 0b10001, 0b10001, 0b11111, 0b10001, 0b10001, 0b10001),
    "I": (0b01110, 0b00100, 0b00100, 0b00100, 0b00100, 0b00100, 0b01110),
    "K": (0b10001, 0b10010, 0b10100, 0b11000, 0b10100, 0b10010, 0b10001),
    "L": (0b10000, 0b10000, 0b10000, 0b10000, 0b10000, 0b10000, 0b11111),
    "M": (0b10001, 0b11011, 0b10101, 0b10101, 0b10001, 0b10001, 0b10001),
    "N": (0b10001, 0b11001, 0b10101, 0b10011, 0b10001, 0b10001, 0b10001),
    "O": (0b01110, 0b10001, 0b10001, 0b10001, 0b10001, 0b10001, 0b01110),
    "P": (0b11110, 0b10001, 0b10001, 0b11110, 0b10000, 0b10000, 0b10000),
    "R": (0b11110, 0b10001, 0b10001, 0b11110, 0b10100, 0b10010, 0b10001),
    "S": (0b01111, 0b10000, 0b10000, 0b01110, 0b00001, 0b00001, 0b11110),
    "Y": (0b10001, 0b10001, 0b01010, 0b00100, 0b00100, 0b00100, 0b00100),
    "Z": (0b11111, 0b00001, 0b00010, 0b00100, 0b01000, 0b10000, 0b11111),
}


def bake_label(w: int, h: int, px: bytearray, label: str) -> None:
    """Draw a label in white on a dark strip across the bottom of an RGBA picture, in place.

    The continent names are part of the picture, so they show whether or not the pack is connected
    (the user, 2026-12-20: drawn by the script, they were missing until a connection)."""
    scale = max(1, min((w - 4) // (len(label) * 6), h // 24))
    text_w, text_h = len(label) * 6 * scale - scale, 7 * scale
    pad = max(1, scale)
    top = h - text_h - 2 * pad
    for y in range(top, h):
        for x in range(w):
            i = (y * w + x) * 4
            a = px[i + 3]
            # Darken what is there and make the strip itself solid.
            px[i:i + 4] = bytes((px[i] * 3 // 10, px[i + 1] * 3 // 10, px[i + 2] * 3 // 10, max(a, 200)))
    x0, y0 = (w - text_w) // 2, top + pad
    for n, ch in enumerate(label):
        rows = PIXEL_FONT.get(ch)
        if not rows:
            continue
        for ry, bits in enumerate(rows):
            for rx in range(5):
                if bits & (1 << (4 - rx)):
                    for dy in range(scale):
                        for dx in range(scale):
                            x, y = x0 + (n * 6 + rx) * scale + dx, y0 + ry * scale + dy
                            if 0 <= x < w and 0 <= y < h:
                                px[(y * w + x) * 4:(y * w + x) * 4 + 4] = b"\xff\xff\xff\xff"


# The check counters' background (the user, 2026-12-20: a count of checks in logic and of all
# checks). A dark bar the Lua writes its numbers on; made here, so it needs no game art.
COUNTER_IMAGE = "images/icons/counter.png"
# PopTracker draws an overlay at the item's bottom and has no vertical alignment, so the bar is as
# tall as the text: in a 32 px bar the numbers sat low (the user, 2026-12-21).
COUNTER_SIZE = (160, 25)
COUNTER_CODES = {"logic": "ffr_count_logic", "done": "ffr_count_done"}


def write_counter_image(out_dir: Path) -> None:
    from place_poptracker_pins import png_write

    w, h = COUNTER_SIZE
    px = bytearray(w * h * 4)
    for y in range(h):
        for x in range(w):
            edge = x in (0, w - 1) or y in (0, h - 1)
            px[(y * w + x) * 4:(y * w + x) * 4 + 4] = bytes((90, 90, 90, 255) if edge else (24, 24, 24, 230))
    png_write(out_dir / COUNTER_IMAGE, w, h, 4, px)


def tint_icons(out_dir: Path) -> int:
    """Write each TINTED_ICONS copy: the source's brightness times the colour, its alpha kept."""
    from place_poptracker_pins import png_read, png_write

    made = 0
    for src_rel, dest_rel, (r, g, b) in TINTED_ICONS.values():
        lift = 120 if "/town_" in dest_rel else 64
        src = out_dir / src_rel
        if not src.is_file():
            continue
        w, h, bpp, px = png_read(src)
        out = bytearray(w * h * 4)
        for i in range(w * h):
            pr, pg, pb = px[i * bpp], px[i * bpp + 1], px[i * bpp + 2]
            lum = (pr * 299 + pg * 587 + pb * 114) // 1000
            # Lift the darks so the bird stays yellow, not brown. The towns more, so the colours
            # read bright and soft (Olderion a pastel blue, the user 2026-12-20).
            lum = lift + lum * (255 - lift) // 255
            out[i * 4:i * 4 + 4] = bytes((r * lum // 255, g * lum // 255, b * lum // 255,
                                          px[i * bpp + 3] if bpp == 4 else 255))
        label = TINT_LABELS.get(dest_rel)
        if label:
            bake_label(w, h, out, label)
        png_write(out_dir / dest_rel, w, h, 4, out)
        made += 1
    return made


# Icons for the progression items in the top row (the user, 2026-12-18). The game gives every
# valuable the key icon (DT_ItemIcon has one icon per category), so these are picked by eye:
# the Material A/B/C icons for the three magicite sizes, the Vision-gear crystal for a Crystal
# Fragment, a stone for Adamantite, a crosshair for the radar. No tablet icon exists.
MENU_ICON = "images/icons/menu/"

# items.tsv `detail` (equipment type) -> its icon file in Icon/menu (checked by eye, 2026-12-17).
EQUIP_TYPE_ICONS: dict[str, str] = {
    "GreatSowrd": "ICON_Item_Brade.png", "Katana": "ICON_Item_Katana.png", "Hammer": "ICON_Item_Hummer.png",
    "Grimoire": "ICON_Item_Book.png", "Whip": "ICON_Item_Whip.png", "Gun": "ICON_Item_Gun.png",
    "Bow": "ICON_Item_Bow.png", "Rod": "ICON_Item_Rod.png", "Robe": "ICON_Item_Dress.png",
    "LightArmor": "ICON_Item_LightArmor.png", "HeavyArmor": "ICON_Item_HeavyArmor.png",
    "None": "ICON_Item_Ling.png",
}
KEY_ITEM_ICON = "ICON_Item_Key.png"
# The party's tall menu pictures (Picture/Char/Long, head to thigh); others keep their button strip.
PARTY_LONG_IDS = range(1001, 1009)

ESPER_IMAGE_IDS = {
    "Siren": 10451,
    "Ifrit": 10452,
    "Shiva": 10453,
    "Ramuh": 10454,
    "Carbuncle": 10455,
    "Odin": 10456,
    "Titan": 10457,
    "Bahamut": 10458,
    "Leviathan": 10459,
}

# Mirrors apworld/ff_resonance/locations.py (GIVEN_IN_PLACE, BRIDGES, FERRY_PORTS, SKILL_LEVEL_CONTINENTS, RANK_CONTINENTS).
GIVEN_IN_PLACE = {game_id * 1000 + 1 for game_id in (20009, 20010, 20011, 20019, 20021, 20033)}
BRIDGES = [("Grandshelt", "Lanzelt"), ("Lanzelt", "Kolobos")]
FERRY_PORTS = ["Lanzelt", "Dirnado", "Olderion", "Zoldaad"]
SKILL_LEVEL_CONTINENTS = ((10, 1), (20, 2), (30, 3), (40, 4), (49, 5))
RANK_CONTINENTS = {1: 1, 3: 2, 5: 3, 7: 4, 9: 5}


def _load_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", text.lower().replace("'", "").replace("\u2019", "")).strip("_")
    return s or "item"


def _clean_segment(text: str) -> str:
    return text.replace("/", "-")


def _read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _lua_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def _to_lua(val: Any, indent: int = 0) -> str:
    pad = "  " * indent
    if val is None:
        return "nil"
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, (int, float)):
        return repr(val)
    if isinstance(val, str):
        return _lua_str(val)
    if isinstance(val, (list, tuple)):
        if not val:
            return "{}"
        if all(isinstance(x, (int, float, str, bool)) for x in val) and len(val) <= 10:
            return "{ " + ", ".join(_to_lua(x) for x in val) + " }"
        inner = ",\n".join(f"{pad}  {_to_lua(x, indent + 1)}" for x in val)
        return "{\n" + inner + f"\n{pad}}}"
    if isinstance(val, dict):
        if not val:
            return "{}"
        lines = []
        for k, v in val.items():
            if isinstance(k, int):
                key_expr = f"[{k}]"
            elif isinstance(k, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", k):
                key_expr = k
            else:
                key_expr = f"[{_lua_str(str(k))}]"
            lines.append(f"{pad}  {key_expr} = {_to_lua(v, indent + 1)}")
        return "{\n" + ",\n".join(lines) + f"\n{pad}}}"
    raise TypeError(f"Unsupported Lua type: {type(val)}")


def _transpile_boss_expr(node: ast.AST) -> str:
    if isinstance(node, ast.Constant) and isinstance(node.value, bool):
        return "true" if node.value else "false"
    if isinstance(node, ast.BoolOp):
        op = " and " if isinstance(node.op, ast.And) else " or "
        return "(" + op.join(_transpile_boss_expr(v) for v in node.values) + ")"
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        fn = node.func.id
        if fn == "has" and len(node.args) == 1 and isinstance(node.args[0], ast.Constant):
            return f'has({_lua_str(str(node.args[0].value))})'
        if fn == "any_magic":
            return "any_magic(has)"
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], ast.GtE):
        left, right = node.left, node.comparators[0]
        if (isinstance(left, ast.Call) and isinstance(left.func, ast.Name) and left.func.id == "sum"
                and len(left.args) == 1 and isinstance(left.args[0], ast.GeneratorExp)
                and isinstance(right, ast.Constant) and isinstance(right.value, int)):
            gen = left.args[0]
            comp = gen.generators[0]
            if isinstance(comp.iter, ast.Tuple) and all(isinstance(e, ast.Constant) for e in comp.iter.elts):
                elems = ", ".join(_lua_str(str(e.value)) for e in comp.iter.elts)
                return f"count_elements(has, {{{elems}}}) >= {right.value}"
    raise ValueError(f"Unsupported AST in boss_logic.py: {ast.dump(node)}")


def parse_boss_logic_source(path: Path) -> dict[str, Any]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    env: dict[str, Any] = {}
    target_names = {"TIER_NEEDS", "MULTI_ACTION", "MULTI_ACTION_MOST", "AWAKENING_COPIES", "ELEMENTS"}
    for stmt in tree.body:
        name = None
        value = None
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            name, value = stmt.targets[0].id, stmt.value
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.value is not None:
            name, value = stmt.target.id, stmt.value
        if name in target_names and value is not None:
            env[name] = eval(compile(ast.Expression(value), str(path), "eval"), {}, env)
        elif name in {"TIER_BASELINE", "BOSS_NEEDS"} and isinstance(value, ast.Dict):
            preds: dict[Any, str] = {}
            for k_node, v_node in zip(value.keys, value.values):
                if k_node is None or not isinstance(v_node, ast.Lambda):
                    raise ValueError(f"Unexpected entry in {name}")
                k_val = ast.literal_eval(k_node)
                preds[k_val] = _transpile_boss_expr(v_node.body)
            env[name] = preds
    return env


def build_item_catalog(
    data: Any, has_textures: bool, boss_sprites: set[str] | None = None,
) -> tuple[list[dict[str, Any]], dict[int, tuple[str, str, int]], dict[str, Any]]:
    """Returns (items_json_entries, item_mapping, lookup_tables). `boss_sprites` names the bosses
    (by slug) with a whole-body picture in images/icons/bosses, cut by crop_boss_sprites.py."""
    boss_sprites = boss_sprites or set()
    items_json: list[dict[str, Any]] = []
    item_mapping: dict[int, tuple[str, str, int]] = {}
    used_codes: set[str] = set()

    def alloc_code(base: str) -> str:
        code = base
        idx = 2
        while code in used_codes:
            code = f"{base}_{idx}"
            idx += 1
        used_codes.add(code)
        return code

    def icon_path(rel: str) -> str:
        return rel if has_textures else ""

    def add_toggle(ap_id: int, name: str, code: str, img: str = "") -> str:
        code = alloc_code(code)
        entry: dict[str, Any] = {"name": name, "type": "toggle", "codes": code}
        if img:
            entry["img"] = img
        items_json.append(entry)
        item_mapping[ap_id] = (code, "toggle", 1)
        return code

    def add_consumable(ap_id: int, name: str, code: str, max_qty: int, img: str = "") -> str:
        code = alloc_code(code)
        entry: dict[str, Any] = {
            "name": name,
            "type": "consumable",
            "min_quantity": 0,
            "max_quantity": max_qty,
            "increment": 1,
            "decrement": 1,
            "codes": code,
        }
        if img:
            entry["img"] = img
        items_json.append(entry)
        item_mapping[ap_id] = (code, "consumable", 1)
        return code

    continent_codes: dict[str, str] = {}
    for continent in CONTINENT_ORDER:
        ap_id = data.CONTINENT_UNLOCKS[continent]
        continent_codes[continent] = add_toggle(
            ap_id, data.ITEMS[ap_id]["name"], f"unlock_{_slug(continent)}",
            icon_path(TINTED_ICONS[f"continent_{continent.lower()}"][1]),
        )

    add_toggle(data.CHOCOBO_ITEM, "Chocobo", "chocobo", icon_path(TINTED_ICONS["chocobo"][1]))
    add_toggle(data.AIRSHIP_ITEM, "Airship", "airship", icon_path("images/icons/map/ICON_MAP_L_AirShip.png"))
    add_toggle(data.GAIA_HAMMER_ITEM, "Gaia Hammer", "gaia_hammer", icon_path(MENU_ICON + "ICON_Item_Hummer.png"))
    add_consumable(data.RADAR_ITEM, "Progressive Radar", "progressive_radar", 3,
                   icon_path(MENU_ICON + "ICON_BST_Aim.png"))
    add_consumable(data.ADAMANTITE_ITEM, "Adamantite", "adamantite", 8,
                   icon_path(MENU_ICON + "ICON_BST_Stone.png"))

    unit_codes: dict[int, str] = {}
    for ap_id in data.PROGRESSION["party"]:
        unit_id = ap_id - data.UNIT_ITEM_BASE
        name = data.ITEMS[ap_id]["name"]
        unit_codes[unit_id] = add_toggle(
            ap_id, name, f"party_{_slug(name)}",
            icon_path(f"images/icons/party/Long/T_Chara_Menu_long_{unit_id}.png" if unit_id in PARTY_LONG_IDS
                      else f"images/icons/party/T_Chara_Button_{unit_id}.png"),
        )

    vision_codes: dict[int, str] = {}
    for ap_id in data.PROGRESSION["vision"]:
        vision_id = ap_id // 1000
        name = data.ITEMS[ap_id]["name"]
        vision_codes[ap_id] = add_toggle(
            ap_id, name, f"vision_{_slug(name)}",
            icon_path(f"images/icons/faces/ICON_UnitFace_summon{vision_id}.png"),
        )

    # Bosses shown in the items panel (the user, 2026-12-17): story and cave bosses, lit once the
    # boss's own location is checked. Not Archipelago items: archipelago.lua lights them from
    # BOSS_LOCATION_CODES. The face comes from Icon/Unit_Face_Timeline when the dump has it.
    boss_codes: dict[int, str] = {}
    boss_kinds: dict[str, str] = {}
    for boss in data.BOSSES:
        if boss.get("kind") not in BOSS_PANEL_KINDS:
            continue
        name = boss["name"]
        code = alloc_code(f"boss_{_slug(name)}")
        face = BOSS_FACE_IMAGES.get(name, "")
        if _slug(name) in boss_sprites:
            face = f"images/icons/bosses/{_slug(name)}.png"
        items_json.append({
            "name": name,
            "type": "toggle",
            "img": icon_path(face or "images/icons/map/ICON_MAP_L_Check.png"),
            "codes": code,
        })
        boss_codes[boss["id"]] = code
        boss_kinds[code] = boss["kind"]

    key_codes: dict[int, str] = {}
    for ap_id in data.PROGRESSION["key"]:
        name = data.ITEMS[ap_id]["name"]
        # The game has one icon for every key item (Icon/menu); its name shows on hover.
        key_codes[ap_id] = add_toggle(ap_id, name, f"key_{_slug(name)}",
                                      icon_path(f"images/icons/menu/{KEY_ITEM_ICON}") if KEY_ITEM_ICON else "")

    add_consumable(25004001, "Tablet Shard", "tablet_shard", 99, icon_path(MENU_ICON + "ICON_Item_Key.png"))
    add_consumable(data.FRAGMENT_ITEM, "Crystal Fragment", "crystal_fragment", len(data.BOSSES),
                   icon_path(MENU_ICON + "ICON_Item_Crystal.png"))
    add_consumable(25000001, "Magicite Shard", "magicite_shard", 99, icon_path(MENU_ICON + "ICON_Item_Material01.png"))
    add_consumable(25001001, "Magicite", "magicite", 99, icon_path(MENU_ICON + "ICON_Item_Material02.png"))
    add_consumable(25002001, "Magicite Cryst", "magicite_cryst", 99, icon_path(MENU_ICON + "ICON_Item_Material03.png"))

    arms_weapons = sorted({b["weapon"] for b in data.BOSSES if "weapon" in b})
    gear_game_ids = sorted({gid for src in data.CAPABILITIES.values() for gid in src["gear"]})
    gear_by_game_id: dict[int, int] = {}
    for ap_id, info in data.ITEMS.items():
        if info["category"] == "equipment" and info["count"] == 1 and info["game_id"] in gear_game_ids:
            gear_by_game_id[info["game_id"]] = ap_id

    tracked_equip_ap_ids = sorted(set(arms_weapons) | set(gear_by_game_id.values()))
    equip_codes: dict[int, str] = {}
    # Each piece shows its type's icon from Icon/menu (the user, 2026-12-17: an Armaments tab).
    equip_detail = {int(r["id"]): r["detail"] for r in _read_tsv(DATA_DIR / "game" / "items.tsv")}
    for ap_id in tracked_equip_ap_ids:
        name = data.ITEMS[ap_id]["name"]
        icon = EQUIP_TYPE_ICONS.get(equip_detail.get(data.ITEMS[ap_id]["game_id"], "None"), "")
        equip_codes[ap_id] = add_toggle(ap_id, name, f"gear_{_slug(name)}",
                                        icon_path(f"images/icons/menu/{icon}") if icon else "")

    for ap_id in data.ESPER_ITEMS:
        name = data.ITEMS[ap_id]["name"]
        img_id = ESPER_IMAGE_IDS.get(name)
        img = icon_path(f"images/icons/faces/ICON_UnitFace_summon{img_id}.png") if img_id else ""
        add_toggle(ap_id, name, f"esper_{_slug(name)}", img)

    prog_skill_codes: dict[int, str] = {}
    skill_counts_by_unit: dict[int, int] = {}
    for s in data.PARTY_SKILLS:
        if "order" in s:
            skill_counts_by_unit[s["unit"]] = max(skill_counts_by_unit.get(s["unit"], 0), s["order"])
    for unit_id in sorted(unit_codes):
        ap_id = data.PROGRESSIVE_SKILL_BASE + unit_id
        if ap_id in data.ITEMS:
            name = data.ITEMS[ap_id]["name"]
            prog_skill_codes[unit_id] = add_consumable(
                ap_id, name, f"prog_skill_{_slug(data.ITEMS[data.UNIT_ITEM_BASE + unit_id]['name'])}",
                skill_counts_by_unit.get(unit_id, 20),
            )

    skill_item_codes: dict[str, str] = {}
    for ap_id, info in sorted(data.ITEMS.items()):
        if info["kind"] != "skill":
            continue
        unit_id, skill_id = divmod(info["game_id"], 1_000_000)
        if skill_id not in data.SKILL_CAPS:
            continue
        code = add_toggle(ap_id, info["name"], f"skill_{unit_id}_{skill_id}")
        skill_item_codes[f"{unit_id}:{skill_id}"] = code

    prog_awaken_codes: dict[int, str] = {}
    awaken_codes: dict[str, str] = {}
    for vision_ap_id in data.PROGRESSION["vision"]:
        vision = vision_ap_id // 1000
        prog_ap = data.AWAKEN_ITEM_BASE + vision * 10
        if prog_ap in data.ITEMS:
            prog_awaken_codes[vision_ap_id] = add_consumable(
                prog_ap, data.ITEMS[prog_ap]["name"], f"prog_awaken_{vision}", 3,
            )
        for level in (1, 2, 3):
            lvl_ap = prog_ap + level
            if lvl_ap in data.ITEMS:
                awaken_codes[f"{vision_ap_id}:{level}"] = add_toggle(
                    lvl_ap, data.ITEMS[lvl_ap]["name"], f"awaken_{vision}_{level}",
                )

    lookups = {
        "continent_codes": continent_codes,
        "unit_codes": unit_codes,
        "vision_codes": vision_codes,
        "boss_codes": boss_codes,
        "boss_kinds": boss_kinds,
        "key_codes": key_codes,
        "equip_codes": equip_codes,
        "gear_codes": {gid: equip_codes[ap_id] for gid, ap_id in gear_by_game_id.items()},
        "prog_skill_codes": prog_skill_codes,
        "skill_item_codes": skill_item_codes,
        "prog_awaken_codes": prog_awaken_codes,
        "awaken_codes": awaken_codes,
    }
    # The check counters: not Archipelago items, archipelago.lua writes their numbers.
    for kind, name in (("logic", "Checks in logic"), ("done", "Checks done")):
        items_json.append({"name": name, "type": "static", "img": COUNTER_IMAGE,
                           "codes": COUNTER_CODES[kind]})
    return items_json, item_mapping, lookups


def build_settings_json() -> list[dict[str, Any]]:
    toggles = [
        ("opt_start_airship", "Start With Airship"),
        ("opt_include_shinies", "Include Shinies"),
        ("opt_include_crystals", "Include Crystals"),
        ("opt_include_tablet_shards", "Include Tablet Shards"),
        ("opt_include_bosses", "Include Bosses"),
        ("opt_include_radar_treasures", "Include Radar Treasures"),
        ("opt_include_side_quests", "Include Side Quests"),
        ("opt_include_aileens_forge", "Include Aileen's Forge"),
        ("opt_include_merchant_ships", "Include Merchant Ships"),
        ("opt_shopsanity", "Shopsanity"),
        ("opt_restock_shop", "Restock Shop"),
        ("opt_include_chamber_of_arms", "Include Chamber of Arms"),
        ("opt_shuffle_party_members", "Shuffle Party Members"),
        ("opt_shuffle_visions", "Shuffle Visions"),
        ("opt_shuffle_key_items", "Shuffle Key Items"),
        ("opt_shuffle_summons", "Shuffle Summons"),
    ]
    out: list[dict[str, Any]] = [
        {
            "name": "Goal",
            "type": "progressive",
            "allow_disabled": False,
            "loop": True,
            "stages": [
                {"name": "Final Boss", "codes": "opt_goal_final_boss", "inherit_codes": False},
                {"name": "Tablet Shards", "codes": "opt_goal_tablet_shards", "inherit_codes": False},
            ],
        },
        {
            "name": "Arena Ranks",
            "type": "consumable",
            "min_quantity": 0,
            "max_quantity": 4,
            "initial_quantity": 0,
            "increment": 1,
            "decrement": 1,
            "codes": "opt_arena_ranks",
        },
        {
            "name": "Shuffle Party Skills",
            "type": "consumable",
            "min_quantity": 0,
            "max_quantity": 2,
            "initial_quantity": 0,
            "increment": 1,
            "decrement": 1,
            "codes": "opt_shuffle_party_skills",
        },
        {
            "name": "Shuffle Vision Awakening",
            "type": "consumable",
            "min_quantity": 0,
            "max_quantity": 2,
            "initial_quantity": 0,
            "increment": 1,
            "decrement": 1,
            "codes": "opt_shuffle_vision_awakening",
        },
        {
            "name": "Shuffle Mastery Ranks",
            "type": "consumable",
            "min_quantity": 0,
            "max_quantity": 2,
            "initial_quantity": 0,
            "increment": 1,
            "decrement": 1,
            "codes": "opt_shuffle_mastery_ranks",
        },
    ]
    for code, label in toggles:
        out.append({"name": label, "type": "toggle", "codes": code})
    return out


def load_spatial_lookup(data: Any) -> dict[str, Any]:
    maps_rows = _read_tsv(DATA_DIR / "game" / "maps.tsv")
    maps_by_id: dict[int, dict[str, str]] = {}
    same_map_to_row: dict[int, dict[str, str]] = {}
    for row in maps_rows:
        mid = int(row["id"])
        maps_by_id[mid] = row
        same = int(row["same"])
        if same != -1 and same not in same_map_to_row:
            same_map_to_row[same] = row

    treasure_coords = {}
    for row in _read_tsv(DATA_DIR / "game" / "treasure_actors.tsv"):
        if int(row["ID"]) >= 0:
            mid = int(row["map"])
            val = (mid, row["x"], row["y"], row["z"])
            treasure_coords[f"chest:{mid}:{row['ID']}"] = val
            if mid in maps_by_id:
                same = int(maps_by_id[mid]["same"])
                if same != -1:
                    treasure_coords.setdefault(f"chest:{same}:{row['ID']}", (same, row["x"], row["y"], row["z"]))

    field_coords = {}
    for row in _read_tsv(DATA_DIR / "game" / "field_items.tsv"):
        key = f"shiny:{row['map']}:{row['uid']}"
        field_coords[key] = (int(row["map"]), row["x"], row["y"], row["z"])

    radar_coords = {}
    for row in _read_tsv(DATA_DIR / "radar.tsv"):
        radar_coords[f"radar:{row['n']}"] = (1000, row["x"], row["y"], "0")

    boss_maps = {}
    for row in _read_tsv(DATA_DIR / "bosses.tsv"):
        boss_maps[int(row["group"])] = int(row["map"])

    # A boss whose fight a trigger starts is pinned at the trigger: on the world map (Ifrit, Titan,
    # Shiva, Odin's Shadow, Antlion) they had no pin at all (the user, 2026-12-20: "Ifrit should be
    # located in the middle of the mountain"), and in a dungeon they now show on its map too.
    actor_xyz: dict[tuple[str, str, str], tuple[str, str, str]] = {}
    for row in _read_tsv(DATA_DIR / "game" / "quest_steps.tsv"):
        actor_xyz.setdefault((row["map"], row["actor"], row["uid"]), (row["x"], row["y"], row["z"]))
    for row in _read_tsv(DATA_DIR / "game" / "gimmicks.tsv"):
        actor_xyz.setdefault((row["map"], row["class"], row["uid"]), (row["x"], row["y"], row["z"]))
    for row in _read_tsv(DATA_DIR / "game" / "transitions.tsv"):
        actor_xyz.setdefault((row["map"], "BP_MapTransitionTrigger_C", row["uid"]), (row["x"], row["y"], row["z"]))
    # A fight with triggers on two maps takes one inside a picture of its map: Tellus's first
    # trigger (Wandering Lands, 3270) lies far off its map's only picture, his second on the
    # Forest Path's (3271), and he had no pin (2026-12-21).
    boxes: dict[int, list[tuple[float, float, float, float]]] = {}
    for row in _read_tsv(DATA_DIR / "game" / "land_capture.tsv"):
        boxes.setdefault(int(row["map"]), []).append(
            (float(row["world_x"]), float(row["world_y"]), float(row["box_x"]), float(row["box_y"])))

    def in_picture(mid: int, xyz) -> bool:
        x, y = float(xyz[0]), float(xyz[1])
        return any(abs(y - bx) <= sx / 2 and abs(-x - by) <= sy / 2 for bx, by, sx, sy in boxes.get(mid, []))

    boss_coords: dict[int, tuple[int, str, str, str]] = {}
    for row in _read_tsv(DATA_DIR / "game" / "event_fights.tsv"):
        group = int(row["group"])
        if not row["map"].isdigit():
            continue
        if group in boss_coords and in_picture(*boss_coords[group][:1], boss_coords[group][1:3]):
            continue
        # The table's own x, y, z (gen_from_dump, 2026-12-20) reach the NPCs too: the cave masters,
        # the Arena's host, Mom Bomb. Before them, only triggers other tables place were found.
        xyz = (row["x"], row["y"], row["z"]) if row.get("x") else actor_xyz.get((row["map"], row["actor"], row["uid"]))
        if xyz and xyz[0] != "" and (group not in boss_coords or in_picture(int(row["map"]), xyz)):
            boss_coords[group] = (int(row["map"]), *xyz)
    boss_coords.update(MOVED_BOSSES)

    # A side quest is pinned where its reward row is reached: the person who hands it out
    # (quest_steps.tsv; the user, 2026-12-20). A step with no place (0, 0) is left out.
    step_xyz: dict[str, tuple[int, str, str, str]] = {}
    for row in _read_tsv(DATA_DIR / "game" / "quest_steps.tsv"):
        if row["x"] and row["map"].isdigit() and (row["x"], row["y"]) != ("0", "0"):
            step_xyz.setdefault(row["row"], (int(row["map"]), row["x"], row["y"], row["z"]))
    quest_coords = {}
    for q in data.SIDE_QUESTS:
        hit = next((step_xyz[r] for r in q.get("rows") or [] if r in step_xyz), None)
        if hit:
            quest_coords[q["key"]] = hit

    # A shop is pinned at its shopkeeper (shop_npcs.tsv x, y, z, from gen_from_dump, 2026-12-20).
    shop_coords: dict[int, tuple[int, str, str, str]] = {}
    for row in _read_tsv(DATA_DIR / "game" / "shop_npcs.tsv"):
        if row.get("x") and int(row["shop"]) not in shop_coords:
            shop_coords[int(row["shop"])] = (int(row["map"]), row["x"], row["y"], row["z"])

    crystal_maps = {}
    for row in _read_tsv(DATA_DIR / "crystals.tsv"):
        crystal_maps[f"crystal:{row['map']}"] = int(row["map"])

    gift_coords = {}
    for row in _read_tsv(DATA_DIR / "game" / "gifts.tsv"):
        gift_coords[f"gift:{row['flag']}"] = (int(row["map"]), row["x"], row["y"], "0")

    shop_maps: dict[int, int] = {}
    for row in _read_tsv(DATA_DIR / "game" / "shop_npcs.tsv"):
        shop_id = int(row["shop"])
        if shop_id not in shop_maps:
            shop_maps[shop_id] = int(row["map"])

    return {
        "maps_rows": maps_rows,
        "maps_by_id": maps_by_id,
        "same_map_to_row": same_map_to_row,
        "treasure_coords": treasure_coords,
        "field_coords": field_coords,
        "radar_coords": radar_coords,
        "boss_maps": boss_maps,
        "boss_coords": boss_coords,
        "quest_coords": quest_coords,
        "shop_coords": shop_coords,
        "crystal_maps": crystal_maps,
        "gift_coords": gift_coords,
        "shop_maps": shop_maps,
    }


def resolve_map_info(spatial: dict[str, Any], map_id: int | None) -> tuple[str, str]:
    if map_id is None:
        return "", ""
    row = spatial["maps_by_id"].get(map_id) or spatial["same_map_to_row"].get(map_id)
    if not row:
        return str(map_id), ""
    return str(map_id), row["name"] or row["key"]


def location_access_rules(loc: dict[str, Any], lookups: dict[str, Any]) -> list[str]:
    rules: list[str] = []
    area = loc.get("area", "Open")
    if area == "Crystal Tower":
        rules.append("$has_airship")
    elif area != "Open":
        rules.append(f"$can_reach|{area}")

    if "shards" in loc:
        rules.append(f"tablet_shard:{loc['shards']}")
    for ap_id in loc.get("needs", ()):
        rules.append(f"$needs_key|{ap_id}")
    for group in loc.get("after_boss", ()):
        rules.append(f"$can_beat_boss|{group}")
    if loc["key"].startswith("boss:"):
        rules.append(f"$can_beat_boss|{int(loc['key'].split(':')[1])}")
    if "boss" in loc:
        rules.append(f"$can_beat_boss|{loc['boss']}")
    if loc.get("airship"):
        rules.append("$has_airship")
    if "past_boss" in loc:
        rules.append(f"$past_boss|{loc['past_boss']}")
    if "needs_area" in loc:
        rules.append(f"$can_reach|{loc['needs_area']}")
    if "weapon" in loc:
        rules.append(lookups["equip_codes"][loc["weapon"]])
    if "skill" in loc:
        s = loc["skill"]
        rules.append(f"$can_skill_level|{s['unit']}|{s['level']}")
    if "awaken" in loc:
        a = loc["awaken"]
        rules.append(f"$can_awaken|{a['vision']}|{a['level']}")
    if "rank" in loc:
        r = loc["rank"]
        unit = r["unit"] if r["unit"] is not None else 0
        rules.append(f"$can_rank|{r['vision']}|{unit}|{r['rank']}")
    if "radar_tier" in loc:
        rules.append(f"progressive_radar:{loc['radar_tier']}")
    if "party" in loc:
        rules.append(f"$has_party_min|{loc['party']}")
    if "adamantite" in loc:
        rules.append(f"adamantite:{loc['adamantite']}")
    for group in loc.get("steps", ()):
        rules.append("$can_reach_step|" + "+".join(group))
    return rules


def location_visibility_rules(loc: dict[str, Any], category: str) -> list[str]:
    if category in ("CHESTS", "GIFTS"):
        return ["opt_include_radar_treasures"] if loc.get("radar_part") else []
    if category == "SHINIES":
        return ["opt_include_shinies"]
    if category == "CRYSTALS":
        return ["opt_include_crystals"]
    if category == "TABLET_SHINIES":
        return ["opt_include_tablet_shards"]
    if category in ("RADAR", "RADAR_PART_CHESTS"):
        return ["opt_include_radar_treasures"]
    if category == "SIDE_QUESTS":
        return ["opt_include_side_quests"]
    if category == "FORGE":
        return ["opt_include_aileens_forge"]
    if category == "SHIPS":
        return ["opt_include_merchant_ships"]
    if category == "ARENA_BATTLES":
        return [f"opt_include_bosses,$arena_rank_enabled|{loc['arena']}"]
    if category == "SHOPS":
        return ["opt_shopsanity"]
    if category == "SUMMONS":
        return ["opt_shuffle_summons"]
    if category == "PARTY_SKILLS":
        s = loc["skill"]
        return [f"$skill_loc_visible|{s['unit']}|{s['level']}"]
    if category == "AWAKENINGS":
        return [f"$awaken_loc_visible|{loc['awaken']['vision']}"]
    if category == "MASTERY_RANKS":
        r = loc["rank"]
        unit = r["unit"] if r["unit"] is not None else 0
        return [f"$rank_loc_visible|{r['vision']}|{unit}|{r['rank']}"]
    if category in ("BOSSES", "FRAGMENTS"):
        if "arena" in loc and loc["arena"] > 0:
            return [f"opt_include_bosses,$arena_rank_enabled|{loc['arena']}"]
        if "weapon" in loc:
            return [f"$arms_boss_visible|{loc['key'].split(':')[1]}"]
        if "boss" in loc:
            return [f"$fragment_visible|{loc['boss']}"]
        return ["opt_include_bosses"]
    return []


def classify_location_group(loc: dict[str, Any], category: str) -> tuple[str, str, str]:
    """Returns (output_file_rel, poptracker_location_name, poptracker_section_name)."""
    name = _clean_segment(loc["name"])
    area = loc.get("area", "Open")
    continent_file = f"locations/continents/{_slug(area)}.json"

    if category == "SHINIES":
        parts = name.split(" - ", 2)
        continent = parts[1] if len(parts) >= 2 else area
        sec = parts[2] if len(parts) >= 3 else name
        return "locations/world_map.json", f"World Map Shinies ({continent})", sec

    if category == "RADAR":
        parts = name.split(" - ", 2)
        sec = f"{parts[1]} - {parts[2]}" if len(parts) >= 3 else name
        return "locations/world_map.json", "World Map Radar Treasures", sec

    if category == "SHIPS":
        return "locations/world_map.json", "Merchant Ships", name

    if category == "CRYSTALS":
        return continent_file, name, "Crystal"

    if category == "ARENA_BATTLES":
        return "locations/arena_and_arms.json", f"Colosseum Arena Rank {loc['arena']}", name.removeprefix("Colosseum: ")

    if category == "SHOPS":
        place, item_name = name.split(" - ", 1)
        return "locations/shops.json", place, item_name

    if category == "SIDE_QUESTS":
        return "locations/side_quests.json", "Side Quests", name

    if category == "FORGE":
        return "locations/side_quests.json", "Aileen's Forge", name.removeprefix("Aileen's Forge: ")

    if category == "PARTY_SKILLS":
        unit_name = name.split(" Level ", 1)[0]
        return "locations/skills.json", f"{unit_name} Skills", name

    if category == "AWAKENINGS":
        vision_name = name.rsplit(" Awakening ", 1)[0]
        return "locations/skills.json", f"{vision_name} Awakening", name

    if category == "MASTERY_RANKS":
        vision_name = name.split(" Mastery Rank ", 1)[0]
        return "locations/skills.json", f"{vision_name} Mastery Ranks", name

    if category == "SUMMONS":
        place, sec = name.split(": ", 1)
        return continent_file, place, sec

    if category in ("CHESTS", "TABLET_SHINIES", "GIFTS", "RADAR_PART_CHESTS"):
        place, sec = name.split(" - ", 1)
        target = "locations/crystal_tower.json" if area == "Crystal Tower" else continent_file
        return target, place, sec

    if category in ("BOSSES", "FRAGMENTS"):
        kind = loc.get("kind")
        if kind == "arena" or ("arena" in loc and loc["arena"] > 0):
            return "locations/arena_and_arms.json", f"Colosseum Arena Rank {loc['arena']}", name.removeprefix("Colosseum: ")
        if kind == "arms" or "weapon" in loc:
            return "locations/arena_and_arms.json", "Chamber of Arms", name.removeprefix("Chamber of Arms: ")
        if name.startswith("World Map: "):
            return "locations/world_map.json", "World Map Bosses", name.removeprefix("World Map: ")
        if name.startswith("Airship: "):
            return "locations/world_map.json", "Airship Bosses", name.removeprefix("Airship: ")
        if ": " in name:
            place, sec = name.split(": ", 1)
        else:
            place = name
            sec = name.removesuffix(" Cave")
        target = "locations/crystal_tower.json" if area == "Crystal Tower" else continent_file
        return target, place, sec

    raise ValueError(f"Unhandled category {category} for {loc['name']}")


def build_locations_and_records(
    data: Any,
    lookups: dict[str, Any],
    spatial: dict[str, Any],
    coords: dict[str, list[dict[str, Any]]],
    has_textures: bool,
) -> tuple[dict[str, list[dict[str, Any]]], dict[int, str], list[dict[str, Any]]]:
    """Builds grouped PopTracker location JSON files, AP ID mapping, and reference CSV rows."""
    categories = [
        ("CHESTS", data.CHESTS),
        ("SHINIES", data.SHINIES),
        ("CRYSTALS", data.CRYSTALS),
        ("TABLET_SHINIES", data.TABLET_SHINIES),
        ("BOSSES", data.BOSSES),
        ("FRAGMENTS", data.FRAGMENTS),
        ("GIFTS", data.GIFTS),
        ("RADAR", data.RADAR),
        ("RADAR_PART_CHESTS", data.RADAR_PART_CHESTS),
        ("SIDE_QUESTS", data.SIDE_QUESTS),
        ("FORGE", data.FORGE),
        ("SHIPS", data.SHIPS),
        ("ARENA_BATTLES", data.ARENA_BATTLES),
        ("SHOPS", data.SHOPS),
        ("SUMMONS", data.SUMMONS),
        ("AWAKENINGS", data.AWAKENINGS),
        ("MASTERY_RANKS", data.MASTERY_RANKS),
    ]
    skill_locs = [
        {
            "key": s["key"], "name": s["location"], "id": s["id"], "region": "Party Skills",
            "area": data.OPEN_AREA, "open_world": True, "vanilla": s["item"], "skill": s,
        }
        for s in data.PARTY_SKILLS if "key" in s
    ]
    categories.append(("PARTY_SKILLS", skill_locs))

    files: dict[str, dict[str, dict[str, Any]]] = {}
    location_mapping: dict[int, str] = {}
    records: list[dict[str, Any]] = []
    seen_paths: set[str] = set()
    def child_of(bucket_entry: dict[str, Any], name: str, pins: list) -> dict[str, Any]:
        for c in bucket_entry.setdefault("children", []):
            if c["name"] == name:
                if pins and not c.get("map_locations"):
                    c["map_locations"] = pins
                return c
        c = {"name": name, "sections": []}
        if pins:
            c["map_locations"] = pins
        bucket_entry["children"].append(c)
        return c

    for cat_name, loc_list in categories:
        for loc in loc_list:
            file_rel, pt_loc, pt_sec = classify_location_group(loc, cat_name)
            pt_path = f"@{pt_loc}/{pt_sec}"
            if pt_path in seen_paths:
                raise ValueError(f"Duplicate PopTracker path: {pt_path} (id={loc['id']})")
            seen_paths.add(pt_path)
            # A check with its own pin in map_coords.json (keyed by the check's name) becomes a child
            # location of its town or dungeon, with one section, so each chest gets its own pin.
            own_pins = coords.get(loc["name"]) if loc["name"] != pt_loc else None
            if own_pins:
                pt_path = f"@{pt_loc}/{pt_sec}/{pt_sec}"
            location_mapping[loc["id"]] = pt_path

            access = location_access_rules(loc, lookups)
            vis = location_visibility_rules(loc, cat_name)

            file_bucket = files.setdefault(file_rel, {})
            if pt_loc not in file_bucket:
                entry: dict[str, Any] = {"name": pt_loc, "sections": []}
                if pt_loc in coords and coords[pt_loc]:
                    entry["map_locations"] = coords[pt_loc]
                file_bucket[pt_loc] = entry

            sec_entry: dict[str, Any] = {"name": pt_sec}
            if access:
                sec_entry["access_rules"] = [",".join(access)]
            if vis:
                sec_entry["visibility_rules"] = vis
            if has_textures and cat_name in ("CHESTS", "TABLET_SHINIES", "RADAR_PART_CHESTS"):
                sec_entry["chest_unopened_img"] = "images/icons/map/ICON_MAP_L_TresureBox.png"
                sec_entry["chest_opened_img"] = "images/icons/map/ICON_MAP_L_Check.png"
            if own_pins:
                child_of(file_bucket[pt_loc], pt_sec, own_pins)["sections"].append(sec_entry)
                # The town's or dungeon's own pin on the world map shows the check too: PopTracker
                # colours a pin by its own sections only, so a dungeon whose chests are all
                # children stayed grey with chests still open (Mt. Thunderclap, the user, 2026-12-20).
                file_bucket[pt_loc]["sections"].append({"name": pt_sec, "ref": f"{pt_loc}/{pt_sec}/{pt_sec}"})
            else:
                file_bucket[pt_loc]["sections"].append(sec_entry)

            map_num, x, y, z = _locate_coords(loc, cat_name, spatial)
            map_id_str, map_name = resolve_map_info(spatial, map_num)
            vanilla_id = loc.get("vanilla")
            vanilla_name = data.ITEMS[vanilla_id]["name"] if vanilla_id in data.ITEMS else ""
            records.append({
                "ap_id": loc["id"],
                "key": loc["key"],
                "category": cat_name,
                "region": loc.get("region", ""),
                "continent": loc.get("area", ""),
                "map_id": map_id_str,
                "map_name": map_name,
                "name": loc["name"],
                "vanilla_item": vanilla_name,
                "x": x,
                "y": y,
                "z": z,
                "poptracker_path": pt_path,
                "requirements": "; ".join(access),
            })

    goal_entry: dict[str, Any] = {
        "name": "Goals",
        "sections": [
            {
                "name": "Story Goal",
                "access_rules": ["$can_goal"],
                "visibility_rules": ["$goal_visible|final_boss"],
            },
            {
                "name": "Tablet Shard Goal",
                "access_rules": ["$can_goal"],
                "visibility_rules": ["$goal_visible|tablet_shards"],
            },
        ],
    }
    if "Goals" in coords and coords["Goals"]:
        goal_entry["map_locations"] = coords["Goals"]

    # One pin per door (place_poptracker_pins.py's "_door_groups"): the host's pin lists the checks
    # of the places on the same door, a town's shops, as `ref` sections (2026-12-20).
    by_name = {name: entry for bucket in files.values() for name, entry in bucket.items()}
    for host, others in sorted((coords.get("_door_groups") or {}).items()):
        if host not in by_name:
            continue
        # A shop can be a town's and host its neighbour shops (2026-12-21): each check once.
        seen = {sec.get("ref") for sec in by_name[host]["sections"]}

        def add(sec: dict[str, Any]) -> None:
            if sec["ref"] not in seen:
                seen.add(sec["ref"])
                by_name[host]["sections"].append(sec)
        for other in others:
            o = by_name.get(other)
            if o is None:
                continue
            for sec in list(o["sections"]):
                add({"ref": sec["ref"]} if "ref" in sec else {"name": sec["name"], "ref": f"{other}/{sec['name']}"})
            for child in o.get("children", []):
                for sec in child["sections"]:
                    add({"name": sec["name"], "ref": f"{other}/{child['name']}/{sec['name']}"})

    # Checks on one spot share the first one's pin (place_poptracker_pins.py's "_stacks"): a cave
    # master and its Crystal Fragment side by side read as clutter (Pyroviper Cave, the user,
    # 2026-12-21). The first's pin lists the other's sections as `ref`s; the other has no pin.
    entry_at: dict[str, dict[str, Any]] = {}   # "Place" and "Place/Child" -> its entry
    for bucket in files.values():
        for name, entry in bucket.items():
            entry_at.setdefault(name, entry)
            for child in entry.get("children", []):
                entry_at.setdefault(f"{name}/{child['name']}", child)
    path_of = {r["name"]: r["poptracker_path"][1:] for r in records}
    for host, others in sorted((coords.get("_stacks") or {}).items()):
        if host not in path_of:
            continue
        # The host's own location: its child (a check with own pins) or its place (a cave master).
        parts = path_of[host].split("/")
        target = entry_at.get("/".join(parts[:2])) if len(parts) == 3 else entry_at.get(parts[0])
        if target is None:
            continue
        seen = {sec.get("ref") for sec in target["sections"]}
        for other in others:
            ref = path_of.get(other)
            if ref and ref not in seen:
                seen.add(ref)
                target["sections"].append({"name": ref.rsplit("/", 1)[1], "ref": ref})

    json_files = {rel: list(bucket.values()) for rel, bucket in files.items()}
    json_files.setdefault("locations/crystal_tower.json", []).append(goal_entry)
    return json_files, location_mapping, records


def _locate_coords(loc: dict[str, Any], category: str, spatial: dict[str, Any]) -> tuple[int | None, str, str, str]:
    key = loc["key"]
    if key in spatial["treasure_coords"]:
        return spatial["treasure_coords"][key]
    if key in spatial["field_coords"]:
        return spatial["field_coords"][key]
    if key in spatial["radar_coords"]:
        return spatial["radar_coords"][key]
    if key in spatial["gift_coords"]:
        return spatial["gift_coords"][key]
    if key in spatial["crystal_maps"]:
        return spatial["crystal_maps"][key], "", "", ""
    if category == "BOSSES":
        group = int(key.split(":")[1])
        if group in spatial["boss_coords"]:
            return spatial["boss_coords"][group]
        return spatial["boss_maps"].get(group), "", "", ""
    if category == "FRAGMENTS":
        if loc["boss"] in spatial["boss_coords"]:
            return spatial["boss_coords"][loc["boss"]]
        return spatial["boss_maps"].get(loc["boss"]), "", "", ""
    if category == "SHOPS":
        if loc["shop"] in spatial["shop_coords"]:
            return spatial["shop_coords"][loc["shop"]]
        return spatial["shop_maps"].get(loc["shop"]), "", "", ""
    if category == "SIDE_QUESTS" and key in spatial["quest_coords"]:
        return spatial["quest_coords"][key]
    if category == "SUMMONS":
        return 3111, "", "", ""
    if category == "ARENA_BATTLES":
        # The Arena's host, who starts every rank (Arena Rank 1's fight, group 9704).
        hit = spatial["boss_coords"].get(9704)
        if hit and hit[0] == 2016:
            return hit
        return 2016, "", "", ""
    if category in ("CHESTS", "SHINIES", "TABLET_SHINIES", "RADAR_PART_CHESTS"):
        return int(key.split(":")[1]), "", "", ""
    return None, "", "", ""


def build_logic_data_lua(data: Any, boss_ast: dict[str, Any], lookups: dict[str, Any]) -> str:
    # A boss lit in the panel (its location checked) counts as beaten in the tracker's logic, so
    # the places past it open (the user, 2026-12-18: the Forest Path stayed red after Ignis).
    beaten_codes = {int(b["key"].split(":")[1]): lookups["boss_codes"][b["id"]]
                    for b in data.BOSSES if b["id"] in lookups.get("boss_codes", {})}
    arms_weapons = {int(b["key"].split(":")[1]): b["weapon"] for b in data.BOSSES if "weapon" in b}
    weapon_sources: dict[int, dict[str, Any]] = {}
    chest_weapons = {loc["vanilla"] for loc in data.CHESTS}
    radar_weapons = {loc["vanilla"] for loc in data.RADAR}
    ship_weapons = {loc["vanilla"] for loc in data.SHIPS}
    arena_weapons = {b["vanilla"]: b["arena"] for b in data.ARENA_BATTLES}
    quest_weapons = {loc["vanilla"] for loc in data.SIDE_QUESTS}
    for boss_id, weap in arms_weapons.items():
        if weap in chest_weapons:
            weapon_sources[boss_id] = {"kind": "always"}
        elif weap in radar_weapons:
            weapon_sources[boss_id] = {"kind": "radar"}
        elif weap in ship_weapons:
            weapon_sources[boss_id] = {"kind": "ship"}
        elif weap in arena_weapons:
            weapon_sources[boss_id] = {"kind": "arena", "rank": arena_weapons[weap]}
        elif weap in quest_weapons:
            weapon_sources[boss_id] = {"kind": "quest"}
        else:
            weapon_sources[boss_id] = {"kind": "never"}

    boss_info = {
        int(b["key"].split(":")[1]): {
            "tier": b["tier"],
            "level": b["level"],
            "arena": b.get("arena", 0),
            "arms": "weapon" in b,
        }
        for b in data.BOSSES
    }
    caps_data = {
        cap: {
            "party": src["party"],
            "vision": src["vision"],
            "gear": {
                lookups["gear_codes"][gid]: list(g["shops"])
                for gid, g in src["gear"].items()
                if gid in lookups["gear_codes"]
            },
        }
        for cap, src in data.CAPABILITIES.items()
    }
    party_skills_data = [
        {
            "key": s.get("key", ""),
            "unit": s["unit"],
            "level": s["level"],
            "order": s.get("order", 0),
            "skill": s["skill"],
            "caps": list(s["caps"]),
            "limit_burst": bool(s.get("limit_burst")),
        }
        for s in data.PARTY_SKILLS
    ]
    mechabo = next(q for q in data.SIDE_QUESTS if q["key"] == "quest:27")
    quest_visions = sorted({loc["vision"] for loc in data.SIDE_QUESTS if "vision" in loc})
    crystal_visions = sorted({loc["vision"] for loc in data.CRYSTALS})
    starter_visions = [13024001, 13045001]

    blocks = [
        "-- Auto-generated by tools/gen_poptracker.py from apworld/ff_resonance. Do not edit by hand.",
        "LOGIC_DATA = {",
        f"  CONTINENTS = {_to_lua(CONTINENT_ORDER, 1)},",
        f"  CONTINENT_CODES = {_to_lua(lookups['continent_codes'], 1)},",
        f"  BRIDGES = {_to_lua(BRIDGES, 1)},",
        f"  FERRY_PORTS = {_to_lua(FERRY_PORTS, 1)},",
        f"  ELEMENTS = {_to_lua(list(boss_ast['ELEMENTS']), 1)},",
        f"  TIER_NEEDS = {_to_lua({k: list(v) for k, v in boss_ast['TIER_NEEDS'].items()}, 1)},",
        f"  MULTI_ACTION = {_to_lua({bid: True for bid in sorted(boss_ast['MULTI_ACTION'])}, 1)},",
        f"  MULTI_ACTION_MOST = {boss_ast['MULTI_ACTION_MOST']},",
        f"  AWAKENING_ITEMS = {_to_lua(['magicite_shard', 'magicite', 'magicite_cryst'], 1)},",
        f"  AWAKENING_COPIES = {boss_ast['AWAKENING_COPIES']},",
        f"  GIVEN_IN_PLACE = {_to_lua({ap_id: True for ap_id in sorted(GIVEN_IN_PLACE)}, 1)},",
        f"  SKILL_LEVEL_CONTINENTS = {_to_lua([list(x) for x in SKILL_LEVEL_CONTINENTS], 1)},",
        f"  RANK_CONTINENTS = {_to_lua(RANK_CONTINENTS, 1)},",
        f"  UNIT_CODES = {_to_lua(lookups['unit_codes'], 1)},",
        f"  VISION_CODES = {_to_lua(lookups['vision_codes'], 1)},",
        f"  KEY_CODES = {_to_lua(lookups['key_codes'], 1)},",
        f"  PROG_SKILL_CODES = {_to_lua(lookups['prog_skill_codes'], 1)},",
        f"  SKILL_ITEM_CODES = {_to_lua(lookups['skill_item_codes'], 1)},",
        f"  PROG_AWAKEN_CODES = {_to_lua(lookups['prog_awaken_codes'], 1)},",
        f"  AWAKEN_CODES = {_to_lua(lookups['awaken_codes'], 1)},",
        f"  BOSS_INFO = {_to_lua(boss_info, 1)},",
        f"  BEATEN_BOSS_CODES = {_to_lua(beaten_codes, 1)},",
        f"  ARMS_SOURCES = {_to_lua(weapon_sources, 1)},",
        f"  CAPABILITIES = {_to_lua(caps_data, 1)},",
        f"  PARTY_SKILLS = {_to_lua(party_skills_data, 1)},",
        f"  SKILL_CAPS = {_to_lua(data.SKILL_CAPS, 1)},",
        f"  MECHABO_STEPS = {_to_lua([list(step) for step in mechabo['steps']], 1)},",
        f"  STARTER_VISIONS = {_to_lua(starter_visions, 1)},",
        f"  CRYSTAL_VISIONS = {_to_lua(crystal_visions, 1)},",
        f"  QUEST_VISIONS = {_to_lua(quest_visions, 1)},",
        "}",
    ]
    return "\n".join(blocks) + "\n"


def build_logic_lua(boss_ast: dict[str, Any]) -> str:
    tier_lines = [
        f'  [{_lua_str(tier)}] = function(has) return {expr} end,'
        for tier, expr in boss_ast["TIER_BASELINE"].items()
    ]
    boss_lines = [
        f"  [{bid}] = function(has) return {expr} end,"
        for bid, expr in sorted(boss_ast["BOSS_NEEDS"].items())
    ]

    return f"""-- Auto-generated by tools/gen_poptracker.py from apworld/ff_resonance. Do not edit by hand.
SLOT_DATA = SLOT_DATA or {{
  goal = "final_boss",
  starting_continent = "Grandshelt",
  starting_party = {{ 1001, 1002 }},
  final_boss_characters = 6,
  final_boss_visions = 14,
  final_boss_fragments = 25,
  tablet_shards_required = 50,
  start_with_airship = false,
  start_with_chocobo = true,
  shuffle_party_members = true,
  shuffle_visions = true,
  shuffle_key_items = true,
  shuffle_summons = false,
  include_shinies = true,
  include_crystals = true,
  include_tablet_shards = true,
  include_bosses = true,
  include_radar_treasures = true,
  include_side_quests = false,
  include_aileens_forge = false,
  include_merchant_ships = false,
  include_chamber_of_arms = false,
  shopsanity = false,
  restock_shop = false,
  arena_ranks = 0,
  shuffle_party_skills = 0,
  party_skill_level_cutoff = 40,
  party_skill_items = 0,
  shuffle_vision_awakening = 0,
  vision_awakening_items = 0,
  shuffle_mastery_ranks = 0,
  mastery_rank_checks = 0,
  mastery_rank_cutoff = 7,
  awakening_order = {{}},
  awakening_index = {{}},
  party_skill_deal = {{}},
  vision_skill_deal = {{}},
  vision_sources = nil,
}}

local function count_code(code)
  if not code or code == "" then return 0 end
  return Tracker:ProviderCountForCode(code) or 0
end

function has_airship()
  return SLOT_DATA.start_with_airship or count_code("airship") > 0
end

local function continent_unlocked(continent)
  if continent == SLOT_DATA.starting_continent then
    return true
  end
  local code = LOGIC_DATA.CONTINENT_CODES[continent]
  return code ~= nil and count_code(code) > 0
end

local function reachable_continents_map()
  local start = SLOT_DATA.starting_continent
  local reached = {{}}
  if has_airship() then
    for _, c in ipairs(LOGIC_DATA.CONTINENTS) do
      if continent_unlocked(c) then
        reached[c] = true
      end
    end
    return reached
  end
  if not continent_unlocked(start) then
    return reached
  end
  local adj = {{}}
  for _, pair in ipairs(LOGIC_DATA.BRIDGES) do
    local a, b = pair[1], pair[2]
    adj[a] = adj[a] or {{}}
    adj[b] = adj[b] or {{}}
    adj[a][b] = true
    adj[b][a] = true
  end
  for i = 1, #LOGIC_DATA.FERRY_PORTS do
    for j = i + 1, #LOGIC_DATA.FERRY_PORTS do
      local a, b = LOGIC_DATA.FERRY_PORTS[i], LOGIC_DATA.FERRY_PORTS[j]
      adj[a] = adj[a] or {{}}
      adj[b] = adj[b] or {{}}
      adj[a][b] = true
      adj[b][a] = true
    end
  end
  reached[start] = true
  local queue = {{ start }}
  local head = 1
  while head <= #queue do
    local cur = queue[head]
    head = head + 1
    for nxt, _ in pairs(adj[cur] or {{}}) do
      if not reached[nxt] and continent_unlocked(nxt) then
        reached[nxt] = true
        table.insert(queue, nxt)
      end
    end
  end
  return reached
end

function can_reach(area)
  if area == "Open" then return true end
  if area == "Airship" or area == "Crystal Tower" then return has_airship() end
  return reachable_continents_map()[area] == true
end

function can_reach_step(arg)
  local places = {{}}
  local wants_airship = false
  for token in string.gmatch(tostring(arg or ""), "[^+]+") do
    if token == "Airship" then
      wants_airship = true
    else
      table.insert(places, token)
    end
  end
  if wants_airship and not SLOT_DATA.start_with_airship and #places == 0 then
    return has_airship()
  end
  if wants_airship and SLOT_DATA.start_with_airship then
    return true
  end
  if wants_airship and has_airship() then
    return true
  end
  for _, p in ipairs(places) do
    if can_reach(p) then return true end
  end
  return false
end

function reaches_continents(needed)
  needed = tonumber(needed) or 0
  local reached = reachable_continents_map()
  local count = 0
  for _, c in ipairs(LOGIC_DATA.CONTINENTS) do
    if reached[c] then count = count + 1 end
  end
  return count >= needed
end

local function party_in_hand()
  local party = {{}}
  for _, u in ipairs(SLOT_DATA.starting_party or {{}}) do
    party[u] = true
  end
  if SLOT_DATA.shuffle_party_members then
    for u, code in pairs(LOGIC_DATA.UNIT_CODES) do
      if count_code(code) > 0 then
        party[u] = true
      end
    end
  end
  return party
end

function party_count()
  local n = 0
  for _ in pairs(party_in_hand()) do n = n + 1 end
  return n
end

function has_party_min(needed)
  return party_count() >= (tonumber(needed) or 0)
end

function vision_count()
  local n = 0
  for _, code in pairs(LOGIC_DATA.VISION_CODES) do
    if count_code(code) > 0 then n = n + 1 end
  end
  return n
end

local function awakening_level()
  local lvl = 0
  for _, code in ipairs(LOGIC_DATA.AWAKENING_ITEMS) do
    if count_code(code) < LOGIC_DATA.AWAKENING_COPIES then break end
    lvl = lvl + 1
  end
  return lvl
end

function needs_key(ap_id)
  ap_id = tonumber(ap_id)
  if SLOT_DATA.shuffle_key_items or ap_id == 10499001 then
    local code = LOGIC_DATA.KEY_CODES[ap_id] or (ap_id == 10499001 and "gaia_hammer")
    return code ~= nil and count_code(code) > 0
  end
  return LOGIC_DATA.GIVEN_IN_PLACE[ap_id] == true
end

local function skill_shuffled(s)
  return (SLOT_DATA.shuffle_party_skills or 0) ~= 0
    and not s.limit_burst
    and s.level <= (SLOT_DATA.party_skill_level_cutoff or 40)
end

local function skill_held(s, party)
  if not party[s.unit] then return false end
  if not skill_shuffled(s) then return true end
  if (SLOT_DATA.party_skill_items or 0) == 1 and s.order > 0 then
    local code = LOGIC_DATA.PROG_SKILL_CODES[s.unit]
    return code ~= nil and count_code(code) >= s.order
  end
  local code = LOGIC_DATA.SKILL_ITEM_CODES[tostring(s.unit) .. ":" .. tostring(s.skill)]
  return code ~= nil and count_code(code) > 0
end

local function mechamog_scan()
  if not party_in_hand()[1004] then return false end
  for _, group in ipairs(LOGIC_DATA.MECHABO_STEPS) do
    local ok = false
    for _, area in ipairs(group) do
      if area == "Airship" then
        if has_airship() then ok = true; break end
      elseif can_reach(area) then
        ok = true; break
      end
    end
    if not ok then return false end
  end
  return true
end

local function active_vision_sources()
  if SLOT_DATA.vision_sources then
    return SLOT_DATA.vision_sources
  end
  local deal = SLOT_DATA.vision_skill_deal
  if deal and next(deal) ~= nil then
    local built = {{}}
    for vision_key, levels in pairs(deal) do
      local v_id = tonumber(vision_key)
      local ap_id = v_id * 1000 + 1
      for lvl_idx, row in ipairs(levels) do
        local lvl = lvl_idx - 1
        for _, skill_id in ipairs(row) do
          for _, cap in ipairs(LOGIC_DATA.SKILL_CAPS[skill_id] or {{}}) do
            built[cap] = built[cap] or {{}}
            local prev = built[cap][ap_id]
            if prev == nil or lvl < prev then
              built[cap][ap_id] = lvl
            end
          end
        end
      end
    end
    SLOT_DATA.vision_sources = built
    return built
  end
  local vanilla = {{}}
  for cap, src in pairs(LOGIC_DATA.CAPABILITIES) do
    vanilla[cap] = src.vision
  end
  SLOT_DATA.vision_sources = vanilla
  return vanilla
end

local function awakening_held(vision_ap_id, level)
  if level == 0 then return true end
  if (SLOT_DATA.vision_awakening_items or 0) == 0 then
    local code = LOGIC_DATA.PROG_AWAKEN_CODES[vision_ap_id]
    return code ~= nil and count_code(code) >= level
  end
  local code = LOGIC_DATA.AWAKEN_CODES[tostring(vision_ap_id) .. ":" .. tostring(level)]
  return code ~= nil and count_code(code) > 0
end

local function has_capability(cap, level)
  for _, elem in ipairs(LOGIC_DATA.ELEMENTS) do
    if cap == elem then
      return has_capability(elem .. "_physical", level) or has_capability(elem .. "_magic", level)
    end
  end
  local party = party_in_hand()
  if (SLOT_DATA.shuffle_party_skills or 0) ~= 0 then
    local deal = SLOT_DATA.party_skill_deal or {{}}
    for _, s in ipairs(LOGIC_DATA.PARTY_SKILLS) do
      local effective_skill = s.skill
      local effective_caps = s.caps
      if s.key ~= "" and deal[s.key] ~= nil then
        effective_skill = deal[s.key]
        effective_caps = LOGIC_DATA.SKILL_CAPS[effective_skill]
      end
      if s.level <= level then
        for _, c in ipairs(effective_caps or {{}}) do
          if c == cap then
            local check = {{ unit = s.unit, level = s.level, order = s.order, skill = effective_skill, limit_burst = s.limit_burst }}
            if skill_held(check, party) then return true end
          end
        end
      end
    end
  elseif cap == "mechamog_scan" then
    return mechamog_scan()
  else
    local src = LOGIC_DATA.CAPABILITIES[cap]
    if src then
      for unit, learned in pairs(src.party) do
        if party[unit] and learned <= level then return true end
      end
    end
  end
  if cap == "mechamog_scan" then return false end

  local v_sources = active_vision_sources()[cap] or {{}}
  local awake = awakening_level()
  local shuffled_aw = (SLOT_DATA.shuffle_vision_awakening or 0) ~= 0
  for ap_id, needed in pairs(v_sources) do
    local vcode = LOGIC_DATA.VISION_CODES[ap_id]
    if vcode and count_code(vcode) > 0 then
      if shuffled_aw then
        if awakening_held(ap_id, needed) then return true end
      else
        if needed <= awake then return true end
      end
    end
  end

  local src = LOGIC_DATA.CAPABILITIES[cap]
  if not src then return false end
  if SLOT_DATA.shopsanity and not SLOT_DATA.restock_shop then
    for gear_code, _ in pairs(src.gear) do
      if count_code(gear_code) > 0 then return true end
    end
    return false
  end
  for _, shops in pairs(src.gear) do
    for _, area in ipairs(shops) do
      if can_reach(area) then return true end
    end
  end
  return false
end

local function any_magic(has)
  for _, elem in ipairs(LOGIC_DATA.ELEMENTS) do
    if has(elem .. "_magic") then return true end
  end
  return false
end

local function count_elements(has, list)
  local n = 0
  for _, e in ipairs(list) do
    if has(e) then n = n + 1 end
  end
  return n
end

local TIER_BASELINE = {{
{chr(10).join(tier_lines)}
}}

local BOSS_NEEDS = {{
{chr(10).join(boss_lines)}
}}

function can_beat_boss(group_id)
  group_id = tonumber(group_id)
  -- Already beaten (its picture lit): the tracker counts it as passed, whatever the logic wants.
  local beaten = (LOGIC_DATA.BEATEN_BOSS_CODES or {{}})[group_id]
  if beaten and count_code(beaten) > 0 then return true end
  local info = LOGIC_DATA.BOSS_INFO[group_id]
  if not info then return false end
  local tier, level = info.tier, info.level
  local tn = LOGIC_DATA.TIER_NEEDS[tier]
  local members, continents, wants_airship = tn[1], tn[2], tn[3]
  if LOGIC_DATA.MULTI_ACTION[group_id] then
    members = math.min(members + 1, LOGIC_DATA.MULTI_ACTION_MOST)
  end
  local most = SLOT_DATA.shuffle_party_members and 8 or #(SLOT_DATA.starting_party or {{}})
  members = math.min(members, most)
  if party_count() < members or vision_count() < members then return false end
  if wants_airship and not has_airship() then return false end
  if not reaches_continents(continents) then return false end
  local function has(cap)
    return has_capability(cap, level)
  end
  local base_fn = TIER_BASELINE[tier]
  if base_fn and not base_fn(has) then return false end
  local need_fn = BOSS_NEEDS[group_id]
  if need_fn and not need_fn(has) then return false end
  return true
end

function past_boss(group_id)
  if SLOT_DATA.start_with_airship then return true end
  return has_airship() or can_beat_boss(group_id)
end

function can_skill_level(unit_id, level)
  unit_id = tonumber(unit_id)
  level = tonumber(level)
  if not party_in_hand()[unit_id] then return false end
  local continents = LOGIC_DATA.TIER_NEEDS["D"][2]
  local wants_airship = LOGIC_DATA.TIER_NEEDS["D"][3]
  for _, pair in ipairs(LOGIC_DATA.SKILL_LEVEL_CONTINENTS) do
    if level <= pair[1] then
      continents = pair[2]
      wants_airship = false
      break
    end
  end
  if not reaches_continents(continents) then return false end
  if wants_airship and not has_airship() then return false end
  return true
end

function can_awaken(vision_ap_id, level)
  vision_ap_id = tonumber(vision_ap_id)
  level = tonumber(level)
  local vcode = LOGIC_DATA.VISION_CODES[vision_ap_id]
  if not vcode or count_code(vcode) == 0 then return false end
  local copies = SLOT_DATA.awakening_index[vision_ap_id] or 1
  for i = 1, level do
    if count_code(LOGIC_DATA.AWAKENING_ITEMS[i]) < copies then return false end
  end
  return true
end

function can_rank(vision_ap_id, unit_id, rank)
  vision_ap_id = tonumber(vision_ap_id)
  unit_id = tonumber(unit_id)
  rank = tonumber(rank)
  local vcode = LOGIC_DATA.VISION_CODES[vision_ap_id]
  if not vcode or count_code(vcode) == 0 then return false end
  if unit_id ~= 0 and not party_in_hand()[unit_id] then return false end
  return reaches_continents(LOGIC_DATA.RANK_CONTINENTS[rank] or 1)
end

function can_goal()
  if SLOT_DATA.goal == "tablet_shards" then
    return count_code("tablet_shard") >= (SLOT_DATA.tablet_shards_required or 50)
  end
  if not has_airship() then return false end
  for _, c in ipairs(LOGIC_DATA.CONTINENTS) do
    if not continent_unlocked(c) then return false end
  end
  if not can_beat_boss(9051) then return false end
  if party_count() < (SLOT_DATA.final_boss_characters or 6) then return false end
  if vision_count() < (SLOT_DATA.final_boss_visions or 14) then return false end
  if count_code("crystal_fragment") < (SLOT_DATA.final_boss_fragments or 25) then return false end
  return true
end

function arena_rank_enabled(rank)
  return (SLOT_DATA.arena_ranks or 0) >= (tonumber(rank) or 1)
end

function arms_boss_visible(boss_id)
  if not SLOT_DATA.include_bosses or not SLOT_DATA.include_chamber_of_arms then
    return false
  end
  local src = LOGIC_DATA.ARMS_SOURCES[tonumber(boss_id)]
  if not src then return false end
  if src.kind == "always" then return true end
  if src.kind == "radar" then return SLOT_DATA.include_radar_treasures end
  if src.kind == "ship" then return SLOT_DATA.include_merchant_ships end
  if src.kind == "arena" then return arena_rank_enabled(src.rank) end
  if src.kind == "quest" then return SLOT_DATA.include_side_quests end
  return false
end

function fragment_visible(boss_id)
  boss_id = tonumber(boss_id)
  local info = LOGIC_DATA.BOSS_INFO[boss_id]
  if not info or not SLOT_DATA.include_bosses then return false end
  if info.arena > 0 then return arena_rank_enabled(info.arena) end
  if info.arms then return arms_boss_visible(boss_id) end
  return true
end

function skill_loc_visible(unit_id, level)
  if (SLOT_DATA.shuffle_party_skills or 0) == 0 then return false end
  if tonumber(level) > (SLOT_DATA.party_skill_level_cutoff or 40) then return false end
  if SLOT_DATA.shuffle_party_members then return true end
  for _, u in ipairs(SLOT_DATA.starting_party or {{}}) do
    if u == tonumber(unit_id) then return true end
  end
  return false
end

function awaken_loc_visible(vision_ap_id)
  if (SLOT_DATA.shuffle_vision_awakening or 0) == 0 then return false end
  return SLOT_DATA.awakening_index[tonumber(vision_ap_id)] ~= nil
end

local function seed_has_vision(vision_ap_id)
  if SLOT_DATA.shuffle_visions then return true end
  for _, v in ipairs(LOGIC_DATA.STARTER_VISIONS) do
    if v == vision_ap_id then return true end
  end
  for _, v in ipairs(LOGIC_DATA.CRYSTAL_VISIONS) do
    if v == vision_ap_id then return true end
  end
  if SLOT_DATA.include_side_quests then
    for _, v in ipairs(LOGIC_DATA.QUEST_VISIONS) do
      if v == vision_ap_id then return true end
    end
  end
  return false
end

function rank_loc_visible(vision_ap_id, unit_id, rank)
  if (SLOT_DATA.shuffle_mastery_ranks or 0) == 0 then return false end
  if tonumber(rank) > (SLOT_DATA.mastery_rank_cutoff or 7) then return false end
  if not seed_has_vision(tonumber(vision_ap_id)) then return false end
  local each = (SLOT_DATA.mastery_rank_checks or 0) == 1
  unit_id = tonumber(unit_id)
  if not each then return unit_id == 0 end
  if unit_id == 0 then return false end
  if SLOT_DATA.shuffle_party_members then return true end
  for _, u in ipairs(SLOT_DATA.starting_party or {{}}) do
    if u == unit_id then return true end
  end
  return false
end

function goal_visible(kind)
  return SLOT_DATA.goal == tostring(kind)
end
"""


def build_item_mapping_lua(item_mapping: dict[int, tuple[str, str, int]]) -> str:
    lines = [
        "-- Auto-generated by tools/gen_poptracker.py from apworld/ff_resonance/data.py. Do not edit by hand.",
        "ITEM_MAPPING = {",
    ]
    for ap_id, (code, kind, count) in sorted(item_mapping.items()):
        lines.append(f"  [{ap_id}] = {{ {{ {_lua_str(code)}, {_lua_str(kind)}, {count} }} }},")
    lines.append("}")
    return "\n".join(lines) + "\n"


def build_location_mapping_lua(location_mapping: dict[int, str]) -> str:
    lines = [
        "-- Auto-generated by tools/gen_poptracker.py from apworld/ff_resonance/data.py. Do not edit by hand.",
        "LOCATION_MAPPING = {",
    ]
    for ap_id, pt_path in sorted(location_mapping.items()):
        lines.append(f"  [{ap_id}] = {{ {_lua_str(pt_path)} }},")
    lines.append("}")
    return "\n".join(lines) + "\n"


def build_archipelago_lua(boss_codes: dict[int, str] | None = None, has_map_areas: bool = False,
                          lookups: dict[str, Any] | None = None) -> str:
    boss_lua = _to_lua(boss_codes or {}, 0)
    lookups = lookups or {}
    visions: dict[int, dict[str, Any]] = {}
    for ap_id, code in lookups.get("vision_codes", {}).items():
        entry: dict[str, Any] = {"code": code}
        if ap_id in lookups.get("prog_awaken_codes", {}):
            entry["prog"] = lookups["prog_awaken_codes"][ap_id]
        levels = [lookups.get("awaken_codes", {}).get(f"{ap_id}:{lv}") for lv in (1, 2, 3)]
        if any(levels):
            entry["levels"] = [c or "" for c in levels]
        visions[ap_id // 1000] = entry
    vision_lua = _to_lua(visions, 0)
    areas_line = ('ScriptHost:LoadScript("scripts/autotracking/map_areas.lua")' if has_map_areas
                  else "-- no map_areas.lua: run tools/place_poptracker_pins.py to follow the player's map")
    return """-- Auto-generated by tools/gen_poptracker.py. Do not edit by hand.
ScriptHost:LoadScript("scripts/autotracking/item_mapping.lua")
ScriptHost:LoadScript("scripts/autotracking/location_mapping.lua")

CUR_INDEX = -1

local function to_bool(val, default)
  if val == nil then return default end
  if type(val) == "boolean" then return val end
  if type(val) == "number" then return val ~= 0 end
  return default
end

local function set_toggle(code, active)
  local obj = Tracker:FindObjectForCode(code)
  if obj then
    obj.Active = active and true or false
  end
end

local function set_count(code, qty)
  local obj = Tracker:FindObjectForCode(code)
  if obj then
    obj.AcquiredCount = qty
  end
end

local function reset_items()
  for _, entries in pairs(ITEM_MAPPING) do
    for _, entry in ipairs(entries) do
      local code, kind = entry[1], entry[2]
      if kind == "toggle" then
        set_toggle(code, false)
      elseif kind == "consumable" then
        set_count(code, 0)
      end
    end
  end
end

local function reset_locations()
  for _, paths in pairs(LOCATION_MAPPING) do
    for _, path in ipairs(paths) do
      local obj = Tracker:FindObjectForCode(path)
      if obj then
        obj.AvailableChestCount = obj.ChestCount
      end
    end
  end
end

local function normalize_int_keys(tbl)
  local out = {}
  if type(tbl) ~= "table" then return out end
  for k, v in pairs(tbl) do
    out[tonumber(k) or k] = v
  end
  return out
end

function onClear(slot_data)
  CUR_INDEX = -1
  reset_items()
  reset_locations()
  slot_data = slot_data or {}

  SLOT_DATA.goal = slot_data.goal or "final_boss"
  SLOT_DATA.starting_continent = slot_data.starting_continent or "Grandshelt"
  SLOT_DATA.starting_party = slot_data.starting_party or { 1001, 1002 }
  SLOT_DATA.final_boss_characters = tonumber(slot_data.final_boss_characters) or 6
  SLOT_DATA.final_boss_visions = tonumber(slot_data.final_boss_visions) or 14
  SLOT_DATA.final_boss_fragments = tonumber(slot_data.final_boss_fragments) or 25
  SLOT_DATA.tablet_shards_required = tonumber(slot_data.tablet_shards_required) or 50

  local bool_keys = {
    "start_with_airship", "start_with_chocobo", "shuffle_party_members",
    "shuffle_visions", "shuffle_key_items", "shuffle_summons",
    "include_shinies", "include_crystals", "include_tablet_shards",
    "include_bosses", "include_radar_treasures", "include_side_quests",
    "include_aileens_forge", "include_merchant_ships", "include_chamber_of_arms",
    "shopsanity", "restock_shop",
  }
  for _, k in ipairs(bool_keys) do
    SLOT_DATA[k] = to_bool(slot_data[k], SLOT_DATA[k])
  end

  local int_keys = {
    "arena_ranks", "shuffle_party_skills", "party_skill_level_cutoff",
    "party_skill_items", "shuffle_vision_awakening", "vision_awakening_items",
    "shuffle_mastery_ranks", "mastery_rank_checks", "mastery_rank_cutoff",
  }
  for _, k in ipairs(int_keys) do
    if slot_data[k] ~= nil then
      SLOT_DATA[k] = tonumber(slot_data[k]) or SLOT_DATA[k]
    end
  end

  SLOT_DATA.awakening_order = slot_data.awakening_order or {}
  SLOT_DATA.awakening_index = {}
  for idx, v_ap_id in ipairs(SLOT_DATA.awakening_order) do
    SLOT_DATA.awakening_index[tonumber(v_ap_id)] = idx
  end
  SLOT_DATA.party_skill_deal = slot_data.party_skill_deal or {}
  SLOT_DATA.vision_skill_deal = normalize_int_keys(slot_data.vision_skill_deal)
  SLOT_DATA.vision_sources = nil

  local start_code = LOGIC_DATA.CONTINENT_CODES[SLOT_DATA.starting_continent]
  if start_code then set_toggle(start_code, true) end
  for _, unit_id in ipairs(SLOT_DATA.starting_party) do
    local ucode = LOGIC_DATA.UNIT_CODES[tonumber(unit_id)]
    if ucode then set_toggle(ucode, true) end
  end
  if SLOT_DATA.start_with_chocobo then set_toggle("chocobo", true) end
  if SLOT_DATA.start_with_airship then set_toggle("airship", true) end
  if not SLOT_DATA.shuffle_visions then
    for _, v_ap_id in ipairs(LOGIC_DATA.STARTER_VISIONS) do
      local vcode = LOGIC_DATA.VISION_CODES[v_ap_id]
      if vcode then set_toggle(vcode, true) end
    end
  end

  local goal_obj = Tracker:FindObjectForCode("opt_goal_final_boss")
  if goal_obj then
    goal_obj.CurrentStage = SLOT_DATA.goal == "tablet_shards" and 1 or 0
  end
  set_toggle("opt_start_airship", SLOT_DATA.start_with_airship)
  set_toggle("opt_include_shinies", SLOT_DATA.include_shinies)
  set_toggle("opt_include_crystals", SLOT_DATA.include_crystals)
  set_toggle("opt_include_tablet_shards", SLOT_DATA.include_tablet_shards)
  set_toggle("opt_include_bosses", SLOT_DATA.include_bosses)
  set_toggle("opt_include_radar_treasures", SLOT_DATA.include_radar_treasures)
  set_toggle("opt_include_side_quests", SLOT_DATA.include_side_quests)
  set_toggle("opt_include_aileens_forge", SLOT_DATA.include_aileens_forge)
  set_toggle("opt_include_merchant_ships", SLOT_DATA.include_merchant_ships)
  set_toggle("opt_shopsanity", SLOT_DATA.shopsanity)
  set_toggle("opt_restock_shop", SLOT_DATA.restock_shop)
  set_toggle("opt_include_chamber_of_arms", SLOT_DATA.include_chamber_of_arms)
  set_toggle("opt_shuffle_party_members", SLOT_DATA.shuffle_party_members)
  set_toggle("opt_shuffle_visions", SLOT_DATA.shuffle_visions)
  set_toggle("opt_shuffle_key_items", SLOT_DATA.shuffle_key_items)
  set_toggle("opt_shuffle_summons", SLOT_DATA.shuffle_summons)
  set_count("opt_arena_ranks", SLOT_DATA.arena_ranks)
  set_count("opt_shuffle_party_skills", SLOT_DATA.shuffle_party_skills)
  set_count("opt_shuffle_vision_awakening", SLOT_DATA.shuffle_vision_awakening)
  set_count("opt_shuffle_mastery_ranks", SLOT_DATA.shuffle_mastery_ranks)
end

function onItem(index, item_id, item_name, player_number)
  if index <= CUR_INDEX then return end
  CUR_INDEX = index
  local entries = ITEM_MAPPING[item_id]
  if not entries then return end
  for _, entry in ipairs(entries) do
    local code, kind, count = entry[1], entry[2], entry[3] or 1
    local obj = Tracker:FindObjectForCode(code)
    if obj then
      if kind == "toggle" then
        obj.Active = true
      elseif kind == "consumable" then
        obj.AcquiredCount = (obj.AcquiredCount or 0) + count
      end
    end
  end
end

function onLocation(location_id, location_name)
  local paths = LOCATION_MAPPING[location_id]
  if not paths then return end
  for _, path in ipairs(paths) do
    local obj = Tracker:FindObjectForCode(path)
    if obj and obj.AvailableChestCount and obj.AvailableChestCount > 0 then
      obj.AvailableChestCount = obj.AvailableChestCount - 1
    end
  end
end

Archipelago:AddClearHandler("ffr_clear", onClear)
Archipelago:AddItemHandler("ffr_item", onItem)
Archipelago:AddLocationHandler("ffr_location", onLocation)
""" + FOLLOW_LUA.replace("@BOSSES@", boss_lua).replace("@AREAS@", areas_line).replace("@VISIONS@", vision_lua).replace("@LOGIC_CODE@", COUNTER_CODES["logic"]).replace("@DONE_CODE@", COUNTER_CODES["done"])


# Bosses in the items panel, and following the player's map (idea 47, the user 2026-12-17). The mod
# writes `where <map> <x> <y> <z>`; the client puts it in data storage under ffr_where_<team>_<slot>;
# this opens the map tab the player stands on. MAP_AREAS comes from tools/place_poptracker_pins.py.
FOLLOW_LUA = """
-- Story and cave bosses light up once their location is checked.
BOSS_LOCATION_CODES = @BOSSES@

local function reset_bosses()
  for _, code in pairs(BOSS_LOCATION_CODES) do set_toggle(code, false) end
end

local function light_boss(location_id)
  local code = BOSS_LOCATION_CODES[location_id]
  if code then set_toggle(code, true) end
end

-- Each Vision's stars (the user, 2026-12-17): the more of the save's stars (the mod's `stars` line,
-- in data storage under ffr_stars_<team>_<slot>) and its awakening items received, drawn on the icon.
VISION_STARS = @VISIONS@
FFR_SAVE_STARS = {}

local function item_stars(v)
  local n = 0
  if v.prog then
    local obj = Tracker:FindObjectForCode(v.prog)
    if obj and obj.AcquiredCount then n = obj.AcquiredCount end
  end
  if v.levels then
    for lv, code in ipairs(v.levels) do
      local obj = code ~= "" and Tracker:FindObjectForCode(code)
      if obj and obj.Active and lv > n then n = lv end
    end
  end
  return n
end

function FFR_DrawStars()
  for id, v in pairs(VISION_STARS) do
    local n = math.max(FFR_SAVE_STARS[id] or 0, item_stars(v))
    local obj = Tracker:FindObjectForCode(v.code)
    if obj and obj.SetOverlay then
      obj:SetOverlay(n > 0 and string.rep("\\u{2605}", math.min(n, 3)) or "")
      -- Gold stars on a dark strip, bigger than the default: white on the silver Vision frame was
      -- hard to read (the user, 2026-12-18). Each in a pcall, for older PopTrackers.
      if n > 0 then
        -- Colours are (A)RGB. SetOverlayColor needs PopTracker 0.31; the font size 0.17.2.
        pcall(function() obj:SetOverlayColor("#ffd700") end)
        pcall(function() obj:SetOverlayBackground("#c0000000") end)
        pcall(function() obj:SetOverlayFontSize(14) end)
        pcall(function() obj:SetOverlayAlign("center") end)  -- PopTracker 0.25.9; default is right
      end
    end
  end
end

@AREAS@

FFR_WHERE = { key = nil, tab = nil, stars = nil }

-- The area picture the player stands in, picked the way the pins are placed: inside the area's box
-- (or its square picture), the lowest camera above the player, then the higher priority.
local function inside(a, x, y, square)
  local bx, by = a.bx, a.by
  if square then
    local m = math.max(bx, by)
    bx, by = m, m
  end
  return math.abs(y - a.wx) <= bx / 2 and math.abs(-x - a.wy) <= by / 2
end

-- Whether the picture has something drawn where the player stands (a.grid: 32 x 32 cells, hex,
-- 4 cells a digit). A small part's box can hold the main street (Felicitas, 2026-12-20).
local function drawn(a, x, y)
  if not a.grid or a.grid == "" then return true end
  local side = math.max(a.bx, a.by)
  local n = 32
  local cx = math.floor((0.5 + (y - a.wx) / side) * n)
  local cy = math.floor((0.5 + (-x - a.wy) / side) * n)
  if cx < 0 or cy < 0 or cx >= n or cy >= n then return false end
  local i = cy * n + cx
  local d = tonumber(a.grid:sub(i // 4 + 1, i // 4 + 1), 16) or 0
  return (d // (2 ^ (i % 4))) % 2 == 1
end

function FFR_PickArea(map_id, x, y, z)
  local cands = MAP_AREAS and MAP_AREAS[map_id]
  if not cands then return nil end
  local hits = {}
  for _, a in ipairs(cands) do if inside(a, x, y, false) then hits[#hits + 1] = a end end
  if #hits == 0 then
    for _, a in ipairs(cands) do if inside(a, x, y, true) then hits[#hits + 1] = a end end
  end
  local on_land = {}
  for _, a in ipairs(hits) do if drawn(a, x, y) then on_land[#on_land + 1] = a end end
  if #on_land > 0 then hits = on_land end
  if #hits == 0 then
    -- Not in any picture (between areas): stay on the map's first tab.
    return cands[1]
  end
  local best, above = nil, false
  for _, a in ipairs(hits) do if a.cam > z then above = true end end
  for _, a in ipairs(hits) do
    if (not above) or a.cam > z then
      if best == nil then
        best = a
      else
        local ka = above and a.cam or 0
        local kb = above and best.cam or 0
        if ka < kb or (ka == kb and a.prio > best.prio) then best = a end
      end
    end
  end
  return best
end

local function follow(value)
  if type(value) ~= "table" or value.map == nil then return end
  local a = FFR_PickArea(tonumber(value.map), tonumber(value.x) or 0, tonumber(value.y) or 0, tonumber(value.z) or 0)
  if not a or a.tab == FFR_WHERE.tab then return end
  FFR_WHERE.tab = a.tab
  if a.group then Tracker:UiHint("ActivateTab", a.group) end
  if a.loc then Tracker:UiHint("ActivateTab", a.loc) end
  Tracker:UiHint("ActivateTab", a.tab)
end

-- A hinted check of this slot is marked Priority on the map (the user, 2026-12-20), and back to
-- none once it is found. Highlight needs PopTracker 0.26 or newer.
local function mark_hints(value)
  if type(value) ~= "table" or not Highlight then return end
  for _, h in pairs(value) do
    if type(h) == "table" and h.finding_player == Archipelago.PlayerNumber then
      for _, path in ipairs(LOCATION_MAPPING[h.location] or {}) do
        local obj = Tracker:FindObjectForCode(path)
        if obj then obj.Highlight = h.found and Highlight.None or Highlight.Priority end
      end
    end
  end
end

local function onWhere(key, value, old_value)
  if key == FFR_WHERE.hints then
    mark_hints(value)
  elseif key == FFR_WHERE.key then
    follow(value)
  elseif key == FFR_WHERE.stars then
    FFR_SAVE_STARS = {}
    if type(value) == "table" then
      for id, n in pairs(value) do FFR_SAVE_STARS[tonumber(id)] = tonumber(n) or 0 end
    end
    FFR_DrawStars()
  end
end

local function watch_where()
  if not (Archipelago.SetNotify and Archipelago.PlayerNumber) then return end
  FFR_WHERE.key = string.format("ffr_where_%d_%d", Archipelago.TeamNumber or 0, Archipelago.PlayerNumber)
  FFR_WHERE.stars = string.format("ffr_stars_%d_%d", Archipelago.TeamNumber or 0, Archipelago.PlayerNumber)
  FFR_WHERE.hints = string.format("_read_hints_%d_%d", Archipelago.TeamNumber or 0, Archipelago.PlayerNumber)
  FFR_WHERE.tab = nil
  Archipelago:SetNotify({ FFR_WHERE.key, FFR_WHERE.stars, FFR_WHERE.hints })
  Archipelago:Get({ FFR_WHERE.key, FFR_WHERE.stars, FFR_WHERE.hints })
end

local base_onClear, base_onLocation, base_onItem = onClear, onLocation, onItem
function onClear(slot_data)
  base_onClear(slot_data)
  reset_bosses()
  FFR_SAVE_STARS = {}
  FFR_DrawStars()
  FFR_COUNT.sections, FFR_COUNT.text = {}, {}
  watch_where()
end

function onItem(index, item_id, item_name, player_number)
  base_onItem(index, item_id, item_name, player_number)
  FFR_DrawStars()
end

-- The check counters (the user, 2026-12-20): checks in logic and not done, and checks done of all.
-- Connected, "all" is the seed's own locations (Archipelago's checked and missing lists); before
-- that, every location of the pack. Counted again once a second, as logic changes with items.
FFR_COUNT = { wait = 0, sections = {}, text = {} }

local function count_section(id)
  local sec = FFR_COUNT.sections[id]
  if sec == nil then
    local paths = LOCATION_MAPPING[id]
    sec = paths and paths[1] and Tracker:FindObjectForCode(paths[1]) or false
    FFR_COUNT.sections[id] = sec
  end
  return sec or nil
end

function FFR_CountChecks()
  local done, total, logic = 0, 0, 0
  local function one(id, checked)
    total = total + 1
    local sec = count_section(id)
    if checked or (sec and sec.AvailableChestCount == 0) then
      done = done + 1
    elseif sec and sec.AccessibilityLevel == AccessibilityLevel.Normal then
      logic = logic + 1
    end
  end
  local checked_ids, missing_ids = Archipelago.CheckedLocations, Archipelago.MissingLocations
  if (checked_ids and #checked_ids > 0) or (missing_ids and #missing_ids > 0) then
    for _, id in ipairs(checked_ids or {}) do one(id, true) end
    for _, id in ipairs(missing_ids or {}) do one(id, false) end
  else
    for id in pairs(LOCATION_MAPPING) do one(id, false) end
  end
  return logic, done, total
end

local function set_counter(code, text)
  if FFR_COUNT.text[code] == text then return end
  local obj = Tracker:FindObjectForCode(code)
  if obj and obj.SetOverlay then
    obj:SetOverlay(text)
    pcall(function() obj:SetOverlayFontSize(Tracker.ActiveVariantUID == "compact" and 12 or 15) end)
    pcall(function() obj:SetOverlayAlign("center") end)
    pcall(function() obj:SetOverlayBackground("#00000000") end)
    FFR_COUNT.text[code] = text
  end
end

function FFR_DrawCounters()
  local logic, done, total = FFR_CountChecks()
  set_counter("@LOGIC_CODE@", "In logic: " .. logic)
  set_counter("@DONE_CODE@", "Done: " .. done .. " / " .. total)
end

if ScriptHost.AddOnFrameHandler then
  ScriptHost:AddOnFrameHandler("ffr_counters", function(elapsed)
    FFR_COUNT.wait = FFR_COUNT.wait - (elapsed or 0)
    if FFR_COUNT.wait > 0 then return end
    FFR_COUNT.wait = 1.0
    FFR_DrawCounters()
  end)
end

function onLocation(location_id, location_name)
  base_onLocation(location_id, location_name)
  light_boss(location_id)
end

Archipelago:AddClearHandler("ffr_clear", onClear)
Archipelago:AddItemHandler("ffr_item", onItem)
Archipelago:AddLocationHandler("ffr_location", onLocation)
if Archipelago.AddSetReplyHandler then
  Archipelago:AddSetReplyHandler("ffr_where", onWhere)
  Archipelago:AddRetrievedHandler("ffr_where", onWhere)
end
"""


def build_init_lua(location_files: list[str], has_maps_json: bool) -> str:
    loc_lines = "\n".join(f'Tracker:AddLocations("{rel}")' for rel in sorted(location_files))
    maps_line = 'Tracker:AddMaps("maps/maps.json")' if has_maps_json else '-- Tracker:AddMaps("maps/maps.json")'
    return f"""-- Auto-generated by tools/gen_poptracker.py.
Tracker:AddItems("items/items.json")
Tracker:AddItems("items/settings.json")

ScriptHost:LoadScript("scripts/logic/logic_data.lua")
ScriptHost:LoadScript("scripts/logic/logic.lua")

{maps_line}
{loc_lines}

-- The items panel for the variant the player picked (compact for 1080p, the user 2026-12-18).
if Tracker.ActiveVariantUID == "compact" then
  Tracker:AddLayouts("layouts/items_compact.json")
else
  Tracker:AddLayouts("layouts/items.json")
end
Tracker:AddLayouts("layouts/tracker.json")

if PopVersion and PopVersion >= "0.18.0" then
  ScriptHost:LoadScript("scripts/autotracking/archipelago.lua")
end
"""


def _rows(codes: list[str], width: int) -> list[list[str]]:
    return [codes[i:i + width] for i in range(0, len(codes), width)]


def _grid(rows: list[list[str]], size: int | str, margin: str = "3,3") -> dict[str, Any]:
    return {"type": "itemgrid", "item_margin": margin, "item_size": size, "h_alignment": "left", "rows": rows}


# Item sizes for each pack variant (the user, 2026-12-18). Standard fits a 1440p window, about
# 1,300 px tall; Compact fits 1080p with smaller pictures, the bosses on the first tab too
# (the user, 2026-12-18: room to spare at 1080p).
LAYOUT_SIZES: dict[str, dict[str, Any]] = {
    "standard": {"top": 40, "party": "56,112", "vision": 48, "vision_row": 7, "key": 40,
                 "boss": 64, "boss_row": 7, "gear": 48, "gear_row": 7, "boss_tab": False,
                 "counter": "160,25"},
    "compact": {"top": 32, "party": "36,72", "vision": 36, "vision_row": 9, "key": 32,
                "boss": 40, "boss_row": 8, "gear": 40, "gear_row": 8, "boss_tab": False,
                 "counter": "130,20"},
}
VARIANT_LAYOUT_FILES = {"standard": "layouts/items.json", "compact": "layouts/items_compact.json"}


def build_starter_layouts(
    lookups: dict[str, Any] | None = None, variant: str = "standard",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """The items panel (the user, 2026-12-17): unlocks and key items, the party and the Visions as
    big pictures that light up when received, the story and cave bosses lit when beaten, and the
    Chamber of Arms and capability gear on their own tab with each item type's icon. The bosses
    sit on the first tab under the key items (the user, 2026-12-18: room to spare at 1440p)."""
    lookups = lookups or {}
    vision_codes = list(lookups.get("vision_codes", {}).values())
    boss_codes = list(lookups.get("boss_codes", {}).values())
    boss_kinds = lookups.get("boss_kinds", {})
    story_bosses = [c for c in boss_codes if boss_kinds.get(c, "story") != "cave"]
    cave_bosses = [c for c in boss_codes if boss_kinds.get(c) == "cave"]
    gear_codes = list(dict.fromkeys(lookups.get("equip_codes", {}).values()))
    key_codes = list(lookups.get("key_codes", {}).values())
    sz = LAYOUT_SIZES[variant]
    boss_groups = [
        {"type": "group", "header": "Story Bosses", "content": _grid(_rows(story_bosses, sz["boss_row"]), sz["boss"])},
        {"type": "group", "header": "Cave Bosses", "content": _grid(_rows(cave_bosses, sz["boss_row"]), sz["boss"])},
    ]
    main_tab = {
        "type": "array",
        "orientation": "vertical",
        "margin": "5,5",
        "content": [
            _grid([[COUNTER_CODES["logic"], COUNTER_CODES["done"]]], sz["counter"], "4,4"),
            _grid([
                [
                    "unlock_grandshelt", "unlock_lanzelt", "unlock_kolobos",
                    "unlock_dirnado", "unlock_olderion", "unlock_zoldaad",
                    "unlock_mysidia", "unlock_gronoa", "unlock_pharm",
                ],
                [
                    "chocobo", "airship", "progressive_radar",
                    "adamantite", "gaia_hammer", "tablet_shard",
                    "crystal_fragment", "magicite_shard", "magicite", "magicite_cryst",
                ],
            ], sz["top"], "4,4"),
            {"type": "group", "header": "Party", "content": _grid([
                # One row of eight (the user, 2026-12-18).
                ["party_rain", "party_lasswell", "party_fina", "party_lid",
                 "party_nichol", "party_archwitch_fina", "party_jake", "party_sakura"],
            ], sz["party"], "4,4")},
            {"type": "group", "header": "Visions", "content": _grid(_rows(vision_codes, sz["vision_row"]), sz["vision"])},
            {"type": "group", "header": "Key Items", "content": _grid(_rows(key_codes, 9), sz["key"])},
        ] + ([] if sz["boss_tab"] else boss_groups),
    }
    arms_tab = {"type": "array", "orientation": "vertical", "margin": "5,5", "content": [
        {"type": "group", "header": "Armaments", "content": _grid(_rows(gear_codes, sz["gear_row"]), sz["gear"])},
    ]}
    tabs = [{"title": "Items", "content": main_tab}]
    if sz["boss_tab"]:
        tabs.append({"title": "Bosses", "content": {"type": "array", "orientation": "vertical",
                                                     "margin": "5,5", "content": boss_groups}})
    tabs.append({"title": "Armaments", "content": arms_tab})
    items_layout = {
        "shared_item_grid": {
            "type": "tabbed",
            "tabs": tabs,
        }
    }
    tracker_layout = {
        "tracker_default": {
            "type": "dock",
            "dropshadow": True,
            "content": {
                "type": "dock",
                "orientation": "vertical",
                "content": [
                    {
                        "type": "layout",
                        "key": "shared_item_grid",
                    }
                ],
            },
        }
    }
    return items_layout, tracker_layout


def _find_map_capture_files(spatial: dict[str, Any], textures_dir: Path | None) -> tuple[dict[str, list[str]], list[str]]:
    """Maps maps.tsv `key` -> list of PNG filenames relative to UI/Textures/MapCapture."""
    by_key: dict[str, list[str]] = {}
    all_dirs: list[str] = []
    if textures_dir and (textures_dir / "FFRS" / "Content" / "UI" / "Textures" / "MapCapture").is_dir():
        mc_root = textures_dir / "FFRS" / "Content" / "UI" / "Textures" / "MapCapture"
        for sub in sorted(mc_root.iterdir()):
            if sub.is_dir():
                all_dirs.append(sub.name)
                pngs = sorted(p.name for p in sub.glob("*.png"))
                parts = sub.name.split("_", 1)
                if len(parts) == 2:
                    by_key.setdefault(parts[1], []).extend(f"{sub.name}/{name}" for name in pngs)
        return by_key, all_dirs

    files_txt = REPO_ROOT / "dump" / "files.txt"
    if files_txt.is_file():
        prefix = "FFRS/Content/UI/Textures/MapCapture/"
        seen_dirs: set[str] = set()
        for line in files_txt.read_text(encoding="utf-8").splitlines():
            if not line.startswith(prefix) or not line.endswith(".uasset"):
                continue
            rel = line[len(prefix):-len(".uasset")] + ".png"
            folder = rel.split("/", 1)[0]
            seen_dirs.add(folder)
            parts = folder.split("_", 1)
            if len(parts) == 2:
                by_key.setdefault(parts[1], []).append(rel)
        all_dirs = sorted(seen_dirs)
    return by_key, all_dirs


def build_map_reports(
    records: list[dict[str, Any]],
    spatial: dict[str, Any],
    mc_by_key: dict[str, list[str]],
    all_mc_dirs: list[str],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[int, dict[str, Any]]]:
    counts: dict[int, dict[str, int]] = {}
    cat_cols = {
        "CHESTS": "chests",
        "RADAR_PART_CHESTS": "chests",
        "SHINIES": "shinies",
        "TABLET_SHINIES": "tablet_shards",
        "BOSSES": "bosses",
        "ARENA_BATTLES": "bosses",
        "CRYSTALS": "crystals",
        "GIFTS": "gifts",
        "SHOPS": "shops",
    }
    for rec in records:
        if not rec["map_id"]:
            continue
        mid = int(rec["map_id"])
        bucket = counts.setdefault(mid, {
            "total_checks": 0, "chests": 0, "shinies": 0, "tablet_shards": 0,
            "bosses": 0, "crystals": 0, "gifts": 0, "shops": 0,
        })
        bucket["total_checks"] += 1
        col = cat_cols.get(rec["category"])
        if col:
            bucket[col] += 1

    # Also find maps that share `same` with a checked map ID (e.g. 2011 -> same 2001).
    alias_keys: dict[int, list[str]] = {}
    for row in spatial["maps_rows"]:
        same = int(row["same"])
        if same != -1:
            alias_keys.setdefault(same, []).append(row["key"])

    with_checks: list[dict[str, Any]] = []
    without_checks: list[dict[str, Any]] = []
    used_mc_dirs: set[str] = set()
    checked_map_meta: dict[int, dict[str, Any]] = {}

    seen_ids: set[int] = set()
    for row in spatial["maps_rows"]:
        mid = int(row["id"])
        seen_ids.add(mid)
        c = counts.get(mid)
        keys_to_check = [row["key"]] + alias_keys.get(mid, [])
        files: list[str] = []
        for k in keys_to_check:
            files.extend(mc_by_key.get(k, []))
        continent = ISLAND_TO_CONTINENT.get(row["island"], row["island"])
        if c and c["total_checks"] > 0:
            for f in files:
                used_mc_dirs.add(f.split("/", 1)[0])
            entry = {
                "map_id": mid,
                "map_key": row["key"],
                "name": row["name"] or row["key"],
                "continent": continent,
                **c,
                "map_capture_files": "; ".join(files),
            }
            with_checks.append(entry)
            checked_map_meta[mid] = entry
        else:
            without_checks.append({
                "map_id": mid,
                "map_key": row["key"],
                "name": row["name"] or row["key"],
                "continent": continent,
                "map_capture_files": "; ".join(files),
            })

    # Include virtual `same` IDs (like 2001) that have checks directly.
    for mid, c in sorted(counts.items()):
        if mid in seen_ids:
            continue
        row = spatial["same_map_to_row"].get(mid)
        continent = ISLAND_TO_CONTINENT.get(row["island"], row["island"]) if row else ""
        keys_to_check = alias_keys.get(mid, [])
        files = [f for k in keys_to_check for f in mc_by_key.get(k, [])]
        for f in files:
            used_mc_dirs.add(f.split("/", 1)[0])
        entry = {
            "map_id": mid,
            "map_key": row["key"] if row else "",
            "name": row["name"] if row else f"Map {mid}",
            "continent": continent,
            **c,
            "map_capture_files": "; ".join(files),
        }
        with_checks.append(entry)
        checked_map_meta[mid] = entry

    for folder in all_mc_dirs:
        if folder not in used_mc_dirs and folder != "Wld":
            parts = folder.split("_", 1)
            mkey = parts[1] if len(parts) == 2 else folder
            if not any(r["map_key"] == mkey for r in with_checks + without_checks):
                without_checks.append({
                    "map_id": "",
                    "map_key": mkey,
                    "name": folder,
                    "continent": "",
                    "map_capture_files": folder,
                })

    with_checks.sort(key=lambda r: (str(r["continent"]), int(r["map_id"])))
    return with_checks, without_checks, checked_map_meta


def copy_filtered_textures(textures_dir: Path, out_dir: Path, with_checks: list[dict[str, Any]]) -> dict[str, int]:
    copied = {"map_pngs": 0, "world_pngs": 0, "icons": 0}
    mc_src = textures_dir / "FFRS" / "Content" / "UI" / "Textures" / "MapCapture"
    if mc_src.is_dir():
        for entry in with_checks:
            if not entry["map_capture_files"]:
                continue
            continent_slug = _slug(entry["continent"] or "world_map")
            map_slug = _slug(entry["name"])
            dest_dir = out_dir / "reference" / "maps" / continent_slug / f"{entry['map_id']}_{map_slug}"
            dest_dir.mkdir(parents=True, exist_ok=True)
            for rel in entry["map_capture_files"].split("; "):
                src_file = mc_src / rel
                if src_file.is_file():
                    shutil.copy2(src_file, dest_dir / src_file.name)
                    copied["map_pngs"] += 1

    wld_src = textures_dir / "FFRS" / "Content" / "Debug" / "UI" / "Textures" / "MapCapture" / "Wld"
    if wld_src.is_dir():
        wld_dest = out_dir / "reference" / "maps" / "WorldMap"
        wld_dest.mkdir(parents=True, exist_ok=True)
        for src_file in sorted(wld_src.glob("*.png")):
            shutil.copy2(src_file, wld_dest / src_file.name)
            copied["world_pngs"] += 1

    icon_groups = [
        (textures_dir / "FFRS" / "Content" / "UI" / "Textures" / "Icon" / "Map", out_dir / "images" / "icons" / "map"),
        (textures_dir / "FFRS" / "Content" / "UI" / "Textures" / "Icon" / "Vision_Face", out_dir / "images" / "icons" / "visions"),
        (textures_dir / "FFRS" / "Content" / "UI" / "Textures" / "Picture" / "Char", out_dir / "images" / "icons" / "party"),
        (textures_dir / "FFRS" / "Content" / "UI" / "Textures" / "Icon" / "menu", out_dir / "images" / "icons" / "menu"),
        (textures_dir / "FFRS" / "Content" / "UI" / "Textures" / "Icon" / "Unit_Face_Timeline",
         out_dir / "images" / "icons" / "faces"),
    ]
    for src_root, dest_root in icon_groups:
        if not src_root.is_dir():
            continue
        dest_root.mkdir(parents=True, exist_ok=True)
        for src_file in sorted(src_root.rglob("*.png")):
            rel = src_file.relative_to(src_root)
            dest = dest_root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_file, dest)
            copied["icons"] += 1
    copied["icons"] += tint_icons(out_dir)
    return copied


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build_author_readme(stats: dict[str, Any]) -> str:
    return f"""# Final Fantasy Resonance PopTracker Pack

This folder was generated from `apworld/ff_resonance/data.py` ({stats['total_locations']} locations, {stats['total_items']} tracked items).

## Files you own (safe to edit; never overwritten)

- `map_coords.json`: maps each PopTracker location name to its map pins (`[{{"map": "world", "x": 100, "y": 200}}]`). Re-running `tools/gen_poptracker.py` reads this file and preserves your pin coordinates.
- `maps/maps.json`: your PopTracker map tab definitions (e.g. `world`, per-continent, or per-dungeon tabs).
- `layouts/`: your tracker UI layouts (`items.json` and `tracker.json` are only created if missing).
- `images/`: map backgrounds and custom icons (extracted game icons are placed under `images/icons/`).

## Auto-generated files (re-sync by re-running `tools/gen_poptracker.py`)

- `manifest.json`
- `items/items.json`, `items/settings.json`
- `locations/*.json`
- `scripts/init.lua`
- `scripts/autotracking/item_mapping.lua`, `location_mapping.lua`, `archipelago.lua`
- `scripts/logic/logic_data.lua`, `logic.lua`

## Reference files for map building (`reference/`)

- `reference/maps_with_checks.csv`: only the {stats['maps_with_checks']} maps that actually contain checks (ignoring the {stats['maps_without_checks']} empty/cutscene maps).
- `reference/maps_without_checks.csv`: maps with zero checks.
- `reference/locations.csv`: every AP location with its ID, map, vanilla item, `(x, y, z)` game coordinates, and `@Location/Section` PopTracker path.
- `reference/maps/`: lossless transparent PNG floorplans extracted directly from the game paks, filtered down to maps that have checks.

## Suggested layout approach

PopTracker supports multiple map tabs (`maps/maps.json`), which works much cleaner than stitching 50+ dungeon floorplans onto one giant image:
- Put a World Map tab for World Map shinies, Radar Treasures, Sanctums, and town/dungeon pins.
- Add per-continent or per-dungeon tabs where pins get tight, or let a World Map pin list every check in that town/dungeon as sections.
- Non-spatial groups (`locations/shops.json`, `locations/skills.json`, `locations/side_quests.json`, `locations/arena_and_arms.json`) work cleanly in PopTracker's location list or dedicated list tabs.

## Re-extracting textures from your own game install

If a game patch updates maps or icons:

```powershell
dotnet run --project tools/dump_game -- textures FFRS/Content/UI/Textures/MapCapture
dotnet run --project tools/dump_game -- textures FFRS/Content/Debug/UI/Textures/MapCapture/Wld
python tools/gen_poptracker.py
```
"""


def pack_build_hash(out_dir: Path) -> str:
    """A short hash of what makes a pack differ: this generator, the pin placer, the boss crops,
    the apworld's data and the pack's own pins."""
    import hashlib

    h = hashlib.sha256()
    tools = Path(__file__).resolve().parent
    for path in (tools / "gen_poptracker.py", tools / "place_poptracker_pins.py",
                 tools / "boss_sprites.json", APWORLD_DIR / "data.py", APWORLD_DIR / "boss_logic.py",
                 out_dir / "map_coords.json", out_dir / "maps" / "maps.json"):
        if path.is_file():
            h.update(path.name.encode())
            h.update(path.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:8]


def generate_pack(
    out_dir: Path,
    textures_dir: Path | None,
    coords_path: Path | None,
    copy_textures: bool = True,
    refresh_layouts: bool = False,
) -> dict[str, Any]:
    data = _load_module("ffr_data", APWORLD_DIR / "data.py")
    boss_ast = parse_boss_logic_source(APWORLD_DIR / "boss_logic.py")
    ap_meta = json.loads((APWORLD_DIR / "archipelago.json").read_text(encoding="utf-8"))
    spatial = load_spatial_lookup(data)

    coords_source = coords_path or (out_dir / "map_coords.json")
    coords: dict[str, list[dict[str, Any]]] = {}
    if coords_source.is_file():
        coords = json.loads(coords_source.read_text(encoding="utf-8"))

    use_textures = bool(copy_textures and textures_dir and textures_dir.is_dir())
    sprite_dir = out_dir / "images" / "icons" / "bosses"
    boss_sprites = {p.stem for p in sprite_dir.glob("*.png")} if sprite_dir.is_dir() else set()
    items_json, item_mapping, lookups = build_item_catalog(
        data, has_textures=use_textures or bool(boss_sprites), boss_sprites=boss_sprites)
    settings_json = build_settings_json()
    location_files, location_mapping, records = build_locations_and_records(
        data, lookups, spatial, coords, has_textures=use_textures,
    )

    # PopTracker's title bar shows the pack and variant names, never the version: the stamp goes in
    # the variant's name so a player can tell builds apart (the user, 2026-12-18).
    stamp = f"v{ap_meta['world_version']} build {pack_build_hash(out_dir)}"
    manifest = {
        "name": "Final Fantasy Resonance AP",
        "game_name": "Final Fantasy Resonance",
        "package_uid": "ff_resonance_ap",
        "package_version": ap_meta["world_version"],
        "min_poptracker_version": "0.25.0",
        "platform": "pc",
        "variants": {
            "standard": {"display_name": f"Map Tracker (1440p and up), {stamp}", "flags": ["ap"]},
            "compact": {"display_name": f"Map Tracker, compact (1080p), {stamp}", "flags": ["ap"]},
        },
    }
    _write_json(out_dir / "manifest.json", manifest)
    _write_json(out_dir / "items" / "items.json", items_json)
    write_counter_image(out_dir)
    _write_json(out_dir / "items" / "settings.json", settings_json)

    for rel, payload in location_files.items():
        _write_json(out_dir / rel, payload)

    _write_text(out_dir / "scripts" / "autotracking" / "item_mapping.lua", build_item_mapping_lua(item_mapping))
    _write_text(out_dir / "scripts" / "autotracking" / "location_mapping.lua", build_location_mapping_lua(location_mapping))
    _write_text(out_dir / "scripts" / "autotracking" / "archipelago.lua",
                build_archipelago_lua(lookups["boss_codes"],
                                      (out_dir / "scripts" / "autotracking" / "map_areas.lua").is_file(),
                                      lookups))
    _write_text(out_dir / "scripts" / "logic" / "logic_data.lua", build_logic_data_lua(data, boss_ast, lookups))
    _write_text(out_dir / "scripts" / "logic" / "logic.lua", build_logic_lua(boss_ast))

    has_maps_json = (out_dir / "maps" / "maps.json").is_file()
    _write_text(out_dir / "scripts" / "init.lua", build_init_lua(list(location_files.keys()), has_maps_json))

    items_layout, tracker_layout = build_starter_layouts(lookups)
    for variant, rel in VARIANT_LAYOUT_FILES.items():
        if refresh_layouts or not (out_dir / rel).is_file():
            _write_json(out_dir / rel, build_starter_layouts(lookups, variant)[0])
    if not (out_dir / "layouts" / "tracker.json").is_file():
        _write_json(out_dir / "layouts" / "tracker.json", tracker_layout)

    # Preserve existing map_coords.json entries and seed missing spatial location keys as [].
    non_spatial_files = {"locations/shops.json", "locations/skills.json"}
    updated_coords = dict(coords)
    for rel, locs in sorted(location_files.items()):
        if rel in non_spatial_files:
            continue
        for entry in locs:
            updated_coords.setdefault(entry["name"], [])
    _write_json(out_dir / "map_coords.json", updated_coords)

    mc_by_key, all_mc_dirs = _find_map_capture_files(spatial, textures_dir if use_textures else None)
    with_checks, without_checks, _ = build_map_reports(records, spatial, mc_by_key, all_mc_dirs)

    write_csv(
        out_dir / "reference" / "maps_with_checks.csv",
        ["map_id", "map_key", "name", "continent", "total_checks", "chests", "shinies",
         "tablet_shards", "bosses", "crystals", "gifts", "shops", "map_capture_files"],
        with_checks,
    )
    write_csv(
        out_dir / "reference" / "maps_without_checks.csv",
        ["map_id", "map_key", "name", "continent", "map_capture_files"],
        without_checks,
    )
    write_csv(
        out_dir / "reference" / "locations.csv",
        ["ap_id", "key", "category", "region", "continent", "map_id", "map_name", "name",
         "vanilla_item", "x", "y", "z", "poptracker_path", "requirements"],
        records,
    )

    copied = {"map_pngs": 0, "world_pngs": 0, "icons": 0}
    if use_textures and textures_dir is not None:
        copied = copy_filtered_textures(textures_dir, out_dir, with_checks)

    stats = {
        "total_locations": len(location_mapping),
        "total_items": len(items_json),
        "pack_build": stamp,
        "mapped_item_ids": len(item_mapping),
        "maps_with_checks": len(with_checks),
        "maps_without_checks": len(without_checks),
        "copied": copied,
    }
    _write_text(out_dir / "README_FOR_PACK_AUTHOR.md", build_author_readme(stats))
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate PopTracker pack scaffold and reference tables.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output directory (default: dist/poptracker)")
    parser.add_argument("--textures", type=Path, default=DEFAULT_TEXTURES, help="Extracted PNG root (default: dump/textures)")
    parser.add_argument("--coords", type=Path, default=None, help="Optional map_coords.json path to preserve pin locations")
    parser.add_argument("--no-textures", action="store_true", help="Skip copying PNGs even if --textures exists")
    parser.add_argument("--refresh-layouts", action="store_true",
                        help="Write layouts/items.json again (the items panel) even if it exists")
    args = parser.parse_args(argv)

    stats = generate_pack(
        out_dir=args.out,
        textures_dir=None if args.no_textures else args.textures,
        coords_path=args.coords,
        copy_textures=not args.no_textures,
        refresh_layouts=args.refresh_layouts,
    )
    print(
        f"poptracker: {stats['total_locations']} locations, {stats['total_items']} items "
        f"({stats['mapped_item_ids']} AP item IDs), {stats['maps_with_checks']} maps with checks "
        f"({stats['maps_without_checks']} empty skipped), "
        f"copied PNGs: {stats['copied']['map_pngs']} maps + {stats['copied']['world_pngs']} world + {stats['copied']['icons']} icons"
    )
    print(f"pack {stats['pack_build']} (shown in PopTracker's title bar with the layout's name)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""List the map pins of a built PopTracker pack that sit on an empty part of their picture.

A pin on black or transparent pixels is in the wrong place, or its check is on the wrong floor
(the user, 2026-12-20: pins in the Cave of Waters were off the corridors). World map entrance
pins stand on a door and are checked too.

    python tools/check_poptracker_pins.py --pack dist/poptracker [--radius 4]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from place_poptracker_pins import png_read  # noqa: E402


def drawn(pic, x: int, y: int, radius: int) -> bool:
    """Whether any pixel within `radius` of (x, y) has something drawn on it."""
    w, h, bpp, px = pic
    for yy in range(max(0, y - radius), min(h, y + radius + 1)):
        for xx in range(max(0, x - radius), min(w, x + radius + 1)):
            o = (yy * w + xx) * bpp
            if bpp == 4 and px[o + 3] <= 16:
                continue
            if px[o] + px[o + 1] + px[o + 2] >= 24:
                return True
    return False


def off_picture(pack: Path, radius: int = 4) -> list[tuple[str, str, int, int]]:
    """(pin name, map, x, y) for every pin with nothing drawn under it."""
    maps = {m["name"]: m["img"] for m in json.loads((pack / "maps/maps.json").read_text(encoding="utf-8"))}
    coords = json.loads((pack / "map_coords.json").read_text(encoding="utf-8"))
    pics: dict[str, tuple] = {}
    bad = []
    for name, pins in sorted(coords.items()):
        if name.startswith("_"):  # "_door_groups" and other notes, not pins
            continue
        for p in pins or []:
            img = maps.get(p["map"])
            if img is None:
                bad.append((name, p["map"] + " (no such map)", p["x"], p["y"]))
                continue
            if img not in pics:
                pics[img] = png_read(pack / img)
            if not drawn(pics[img], int(p["x"]), int(p["y"]), radius):
                bad.append((name, p["map"], p["x"], p["y"]))
    return bad


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pack", type=Path, default=Path(__file__).resolve().parent.parent / "dist/poptracker")
    ap.add_argument("--radius", type=int, default=4)
    args = ap.parse_args(argv)
    bad = off_picture(args.pack, args.radius)
    for name, m, x, y in bad:
        print(f"{name}\t{m}\t{x}\t{y}")
    print(f"{len(bad)} pins on an empty part of their picture", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

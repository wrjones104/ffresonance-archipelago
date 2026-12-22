#!/usr/bin/env python3
"""Look through every map's pictures for the problems players have met in the PopTracker pack.

The user asked (2026-12-20) where else map pieces could go wrong, after the Cave of Waters,
Waterfall Way, the Water Shrine and Felicitas. For each map with more than one picture this
lists:

- the whole pictures (parts shown together); more than one means the map has floors or
  overviews that are drawn apart, and a tab shows only one of them;
- parts whose box takes a point another part draws, with a lower camera (the follow could pick
  them there; the drawn-cells grid in map_areas.lua should stop it);
- whole pictures that come out very long or tall after `compact` (a strip);
- parts with nothing drawn at all.

    python tools/audit_poptracker_maps.py [--textures dump/textures] [--out audit.md]
"""

from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import place_poptracker_pins as pins  # noqa: E402

WORLD_MAP = pins.WORLD_MAP


def audit(areas: list[dict], textures: Path) -> list[str]:
    cache: dict = {}

    def px_cache(a):
        if a["png"] not in cache:
            cache[a["png"]] = pins.png_read(textures / a["png"])
        return cache[a["png"]]

    by_map = defaultdict(list)
    for a in areas:
        if a["map_id"] != WORLD_MAP:
            by_map[a["map_id"]].append(a)
    out = ["| map | parts | whole pictures | box takes another's ground | long strip | empty parts |",
           "|---|---|---|---|---|---|"]
    for mid in sorted(by_map):
        parts = by_map[mid]
        if len(parts) < 2:
            continue
        masks = {id(b): pins.area_mask(b, px_cache) for b in parts}
        groups = []
        for a in parts:
            members = pins.joined_members(a, parts, masks, near_only=False)
            ids = frozenset(m["area_id"] for m in members)
            if ids not in groups:
                groups.append(ids)
        # A part whose box holds a cell another part draws, where it draws nothing itself.
        steal = set()
        for a in parts:
            for b in parts:
                if a is b or a["camera_height"] >= b["camera_height"]:
                    continue
                for cell in list(masks[id(b)])[::7]:
                    x = -(cell[1] + 0.5) * pins.MASK_CELL  # capture Y is -world x
                    y = (cell[0] + 0.5) * pins.MASK_CELL   # capture X is world y
                    if pins.inside(a, x, y) and not pins.on_map(a, x, y, px_cache):
                        steal.add(f"{a['area_id']}>{b['area_id']}")
                        break
        strips = []
        for ids in groups:
            members = [p for p in parts if p["area_id"] in ids]
            moved = pins.moved(members, pins.compact(members))
            x0, y0, k, cw, ch = pins.canvas_frame(moved)
            if max(cw, ch) > 4 * min(cw, ch):
                strips.append(f"{sorted(ids)} {cw}x{ch}")
        empty = [str(p["area_id"]) for p in parts if not masks[id(p)]]
        out.append(f"| {mid} | {len(parts)} | {len(groups)}: " + "; ".join(str(sorted(g)) for g in groups)
                   + f" | {', '.join(sorted(steal)) or '-'} | {'; '.join(strips) or '-'} | {', '.join(empty) or '-'} |")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--land-capture", type=Path, default=pins.REPO / "data" / "game" / "land_capture.tsv")
    ap.add_argument("--textures", type=Path, default=pins.REPO / "dump" / "textures")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args(argv)
    lines = audit(pins.load_areas(args.land_capture, args.textures), args.textures)
    text = "\n".join(lines) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Builds the self-contained interactive architecture explorer (docs/explorer.html).

Extracts live versions, scaling constants, data tables, continent bounds, boss logic,
and option schemas directly from the repository with Python standard library only.
"""
from __future__ import annotations

import argparse
import ast
import csv
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = REPO_ROOT / "docs" / "explorer.html"

SAMPLE_UNITS_BAKED: list[dict[str, Any]] = [
    {"id": 2, "name": "Steel Bat", "category": "Enemy", "arena": False, "Level": 1, "MaxHitPoint": 68, "MaxBreakPoint": 50, "Attack": 30, "Defence": 30, "Intelligence": 15, "Mind": 30, "Divine": 0, "Agility": 13, "Experience": 12, "Money": 20},
    {"id": 198, "name": "Wyvern", "category": "Enemy", "arena": False, "Level": 26, "MaxHitPoint": 4700, "MaxBreakPoint": 140, "Attack": 190, "Defence": 210, "Intelligence": 180, "Mind": 210, "Divine": 0, "Agility": 147, "Experience": 400, "Money": 500},
    {"id": 186, "name": "Thunder Gigas", "category": "Enemy", "arena": False, "Level": 45, "MaxHitPoint": 18400, "MaxBreakPoint": 270, "Attack": 475, "Defence": 370, "Intelligence": 415, "Mind": 370, "Divine": 0, "Agility": 180, "Experience": 3400, "Money": 1700},
    {"id": 401, "name": "Belmodar", "category": "Boss", "arena": False, "Level": 4, "MaxHitPoint": 2000, "MaxBreakPoint": 145, "Attack": 54, "Defence": 30, "Intelligence": 15, "Mind": 28, "Divine": 0, "Agility": 17, "Experience": 300, "Money": 750},
    {"id": 451, "name": "Siren", "category": "Boss", "arena": False, "Level": 11, "MaxHitPoint": 20000, "MaxBreakPoint": 550, "Attack": 165, "Defence": 70, "Intelligence": 165, "Mind": 70, "Divine": 0, "Agility": 50, "Experience": 700, "Money": 2100},
    {"id": 440, "name": "Liquid Thunder", "category": "Boss", "arena": False, "Level": 13, "MaxHitPoint": 10000, "MaxBreakPoint": 400, "Attack": 205, "Defence": 90, "Intelligence": 205, "Mind": 90, "Divine": 0, "Agility": 70, "Experience": 1350, "Money": 1500},
    {"id": 421, "name": "Tellus (Nameless Ruins)", "category": "Boss", "arena": False, "Level": 39, "MaxHitPoint": 135000, "MaxBreakPoint": 1050, "Attack": 430, "Defence": 300, "Intelligence": 290, "Mind": 300, "Divine": 0, "Agility": 175, "Experience": 15000, "Money": 19500},
    {"id": 422, "name": "Behemoth", "category": "Boss", "arena": False, "Level": 52, "MaxHitPoint": 320000, "MaxBreakPoint": 1400, "Attack": 600, "Defence": 410, "Intelligence": 600, "Mind": 410, "Divine": 0, "Agility": 300, "Experience": 150000, "Money": 75000},
    {"id": 2505, "name": "Sephiroth", "category": "Boss", "arena": False, "Level": 45, "MaxHitPoint": 250000, "MaxBreakPoint": 1350, "Attack": 560, "Defence": 546, "Intelligence": 560, "Mind": 546, "Divine": 0, "Agility": 300, "Experience": 14500, "Money": 12000},
    {"id": 4023, "name": "Omega (Arena Rank 4)", "category": "Boss", "arena": True, "Level": 99, "MaxHitPoint": 9999999, "MaxBreakPoint": 15000, "Attack": 2020, "Defence": 960, "Intelligence": 760, "Mind": 1210, "Divine": 0, "Agility": 720, "Experience": 0, "Money": 0},
]


def _require_match(pattern: str, text: str, label: str, flags: int = 0) -> re.Match[str]:
    m = re.search(pattern, text, flags)
    if not m:
        raise ValueError(f"Could not extract {label}")
    return m


def _extract_brace_block(text: str, marker: str) -> str:
    idx = text.find(marker)
    if idx < 0:
        raise ValueError(f"Marker not found: {marker}")
    start = text.find("{", idx)
    if start < 0:
        raise ValueError(f"Opening brace not found after: {marker}")
    depth = 0
    for pos in range(start, len(text)):
        ch = text[pos]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start : pos + 1]
    raise ValueError(f"Unclosed brace block for: {marker}")


def _lua_table_to_json(block: str) -> Any:
    """Converts simple Lua table literals (arrays, key=val maps, [n]=val) to Python objects."""
    cleaned = re.sub(r"--[^\n]*", "", block)
    cleaned = re.sub(r"\[(\d+)\]\s*=", r'"\1":', cleaned)
    cleaned = re.sub(r"([A-Za-z_][A-Za-z0-9_]*)\s*=", r'"\1":', cleaned)
    # Distinguish array-only braces vs object braces recursively from innermost out.
    out = list(cleaned)
    stack: list[tuple[int, bool]] = []
    i = 0
    in_str = False
    while i < len(out):
        ch = out[i]
        if ch == '"':
            in_str = not in_str
        elif not in_str:
            if ch == "{":
                stack.append((i, False))
            elif ch == ":" and stack:
                top_idx, _ = stack[-1]
                stack[-1] = (top_idx, True)
            elif ch == "}":
                open_idx, is_obj = stack.pop()
                if not is_obj:
                    out[open_idx] = "["
                    out[i] = "]"
        i += 1
    s = "".join(out)
    s = re.sub(r",(\s*[}\]])", r"\1", s)
    return json.loads(s)


def parse_lua_constants(repo_root: Path) -> dict[str, Any]:
    main_text = (repo_root / "FFRArchipelago" / "Scripts" / "main.lua").read_text(encoding="utf-8")
    game_text = (repo_root / "FFRArchipelago" / "Scripts" / "game.lua").read_text(encoding="utf-8")
    bridge_text = (repo_root / "FFRArchipelago" / "Scripts" / "bridge.lua").read_text(encoding="utf-8")

    def num(pattern: str, text: str, label: str, cast: type = int) -> Any:
        return cast(_require_match(pattern, text, label).group(1))

    mod_version = _require_match(r'local VERSION\s*=\s*"([^"]+)"', main_text, "VERSION").group(1)
    protocol = num(r"local PROTOCOL\s*=\s*(\d+)", main_text, "PROTOCOL")

    seed_scales = _lua_table_to_json(_extract_brace_block(main_text, "local SEED_SCALES ="))
    seed_ramp = _lua_table_to_json(_extract_brace_block(main_text, "local SEED_RAMP ="))
    slider_keys = _lua_table_to_json(_extract_brace_block(main_text, "state.SLIDER_KEYS ="))
    setting_defaults = _lua_table_to_json(_extract_brace_block(main_text, "local SETTING_DEFAULTS ="))
    setting_ranges = _lua_table_to_json(_extract_brace_block(main_text, "local SETTING_RANGES ="))

    enemy_curve = _lua_table_to_json(_extract_brace_block(game_text, "G.ENEMY_CURVE ="))
    boss_curve = _lua_table_to_json(_extract_brace_block(game_text, "G.BOSS_CURVE ="))
    arena_curve = _lua_table_to_json(_extract_brace_block(game_text, "G.ARENA_CURVE ="))

    boss_exp_match = _require_match(r"local BOSS_EXP_LEVEL,\s*BOSS_EXP\s*=\s*(\d+),\s*(\d+)", game_text, "BOSS_EXP")
    scripts = _lua_table_to_json(_extract_brace_block(bridge_text, "B.SCRIPTS ="))

    return {
        "mod_version": mod_version,
        "protocol": protocol,
        "ticks": {
            "tick_ms": num(r"local TICK_MS\s*=\s*(\d+)", main_text, "TICK_MS"),
            "fast_ms": num(r"local FAST_MS\s*=\s*(\d+)", main_text, "FAST_MS"),
            "settle_ticks": num(r"local SETTLE_TICKS\s*=\s*(\d+)", main_text, "SETTLE_TICKS"),
            "max_grants_per_tick": num(r"local MAX_GRANTS_PER_TICK\s*=\s*(\d+)", main_text, "MAX_GRANTS_PER_TICK"),
            "locks_every": num(r"local LOCKS_EVERY\s*=\s*(\d+)", main_text, "LOCKS_EVERY"),
            "status_every": num(r"local STATUS_EVERY\s*=\s*(\d+)", main_text, "STATUS_EVERY"),
            "chest_every": num(r"local CHEST_EVERY\s*=\s*(\d+)", main_text, "CHEST_EVERY"),
            "alive_seconds": num(r"B\.ALIVE_SECONDS\s*=\s*(\d+)", bridge_text, "ALIVE_SECONDS"),
        },
        "scripts": scripts,
        "scaling": {
            "seed_scales": seed_scales,
            "seed_ramp": seed_ramp,
            "slider_keys": slider_keys,
            "setting_defaults": setting_defaults,
            "setting_ranges": setting_ranges,
            "enemy_curve": enemy_curve,
            "boss_curve": boss_curve,
            "arena_curve": arena_curve,
            "curve_top": num(r"G\.CURVE_TOP\s*=\s*(\d+)", game_text, "G.CURVE_TOP"),
            "max_level": num(r"G\.MAX_LEVEL\s*=\s*(\d+)", game_text, "G.MAX_LEVEL"),
            "defence_growth": num(r"G\.DEFENCE_GROWTH\s*=\s*([0-9.]+)", game_text, "G.DEFENCE_GROWTH", float),
            "boss_exp_level": int(boss_exp_match.group(1)),
            "boss_exp": int(boss_exp_match.group(2)),
        },
    }


def parse_continents(repo_root: Path) -> list[dict[str, Any]]:
    path = repo_root / "data" / "continents.tsv"
    rects: list[dict[str, Any]] = []
    with path.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            rects.append({
                "name": row["name"],
                "flag": int(row["flag"]),
                "x0": int(row["x0"]),
                "y0": int(row["y0"]),
                "x1": int(row["x1"]),
                "y1": int(row["y1"]),
            })
    return rects


def _compile_boss_ast(node: ast.AST) -> tuple[dict[str, Any], str]:
    """Compiles a BOSS_NEEDS lambda body AST into a JSON rule tree and readable expression."""
    if isinstance(node, ast.Constant) and node.value is True:
        return {"op": "true"}, "Baseline only"
    if isinstance(node, ast.Call):
        if isinstance(node.func, ast.Name) and node.func.id == "has" and len(node.args) == 1:
            cap = ast.literal_eval(node.args[0])
            return {"op": "has", "cap": cap}, cap
        if isinstance(node.func, ast.Name) and node.func.id == "any_magic":
            return {"op": "any_magic"}, "any_magic"
        if isinstance(node.func, ast.Name) and node.func.id == "sum" and len(node.args) == 1:
            gen = node.args[0]
            if isinstance(gen, ast.GeneratorExp) and isinstance(gen.elt, ast.Call) and len(gen.generators) == 1:
                comp = gen.generators[0]
                caps = list(ast.literal_eval(comp.iter))
                return {"op": "sum_at_least_placeholder", "caps": caps}, f"sum({caps})"
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], ast.GtE):
        left_rule, _ = _compile_boss_ast(node.left)
        n = int(ast.literal_eval(node.comparators[0]))
        if left_rule.get("op") == "sum_at_least_placeholder":
            caps = left_rule["caps"]
            return {"op": "at_least", "n": n, "caps": caps}, f"{n} of [{', '.join(caps)}]"
    if isinstance(node, ast.BoolOp):
        op = "and" if isinstance(node.op, ast.And) else "or"
        joiner = " AND " if op == "and" else " OR "
        args: list[dict[str, Any]] = []
        exprs: list[str] = []
        for val in node.values:
            sub_rule, sub_expr = _compile_boss_ast(val)
            args.append(sub_rule)
            if isinstance(val, ast.BoolOp) and type(val.op) is not type(node.op):
                exprs.append(f"({sub_expr})")
            else:
                exprs.append(sub_expr)
        return {"op": op, "args": args}, joiner.join(exprs)
    raise ValueError(f"Unsupported AST node in BOSS_NEEDS: {ast.dump(node)}")


def parse_boss_logic(repo_root: Path) -> dict[str, Any]:
    src = (repo_root / "apworld" / "ff_resonance" / "boss_logic.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    assignments: dict[str, Any] = {}
    boss_needs: dict[str, dict[str, Any]] = {}

    for stmt in tree.body:
        target_name: str | None = None
        value_node: ast.AST | None = None
        if isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            target_name = stmt.targets[0].id
            value_node = stmt.value
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.value is not None:
            target_name = stmt.target.id
            value_node = stmt.value
        if not target_name or value_node is None:
            continue

        if target_name in ("TIER_NEEDS", "AWAKENING_ITEMS", "AWAKENING_COPIES", "MULTI_ACTION"):
            val = ast.literal_eval(value_node)
            assignments[target_name] = sorted(val) if isinstance(val, set) else val
        elif target_name == "BOSS_NEEDS" and isinstance(value_node, ast.Dict):
            for k_node, v_node in zip(value_node.keys, value_node.values):
                assert k_node is not None
                group_id = str(int(ast.literal_eval(k_node)))
                if not isinstance(v_node, ast.Lambda):
                    raise ValueError(f"Expected lambda for BOSS_NEEDS[{group_id}]")
                rule, expr = _compile_boss_ast(v_node.body)
                boss_needs[group_id] = {"rule": rule, "expr": expr}

    for key in ("TIER_NEEDS", "AWAKENING_ITEMS", "AWAKENING_COPIES", "MULTI_ACTION"):
        if key not in assignments:
            raise ValueError(f"Missing {key} in boss_logic.py")

    tier_needs = {
        tier: {"party": vals[0], "continents": vals[1], "airship": bool(vals[2])}
        for tier, vals in assignments["TIER_NEEDS"].items()
    }
    return {
        "tier_needs": tier_needs,
        "awakening_items": list(assignments["AWAKENING_ITEMS"]),
        "awakening_copies": int(assignments["AWAKENING_COPIES"]),
        "multi_action": assignments["MULTI_ACTION"],
        "multi_action_most": tier_needs["D"]["party"],
        "boss_needs": boss_needs,
    }


def _clean_doc(raw: str | None) -> str:
    if not raw:
        return ""
    lines = [" ".join(line.split()) for line in raw.strip().splitlines()]
    return " ".join(l for l in lines if l)


def _eval_option_val(node: ast.AST, env: dict[str, Any]) -> Any:
    if isinstance(node, ast.Name) and node.id in env:
        return env[node.id]
    return ast.literal_eval(node)


def parse_options(repo_root: Path, boss_count: int) -> dict[str, Any]:
    src = (repo_root / "apworld" / "ff_resonance" / "options.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    env: dict[str, Any] = {"FRAGMENT_BOSSES": boss_count}
    classes: dict[str, dict[str, Any]] = {}
    option_fields: list[dict[str, Any]] = []
    groups: list[dict[str, Any]] = []

    for stmt in tree.body:
        if isinstance(stmt, ast.ClassDef):
            bases = [b.id for b in stmt.bases if isinstance(b, ast.Name)]
            base = bases[0] if bases else ""
            if stmt.name == "FFResonanceOptions":
                for field in stmt.body:
                    if isinstance(field, ast.AnnAssign) and isinstance(field.target, ast.Name) and isinstance(field.annotation, ast.Name):
                        option_fields.append({"key": field.target.id, "cls": field.annotation.id})
                continue
            info: dict[str, Any] = {
                "cls": stmt.name,
                "base": base,
                "doc": _clean_doc(ast.get_docstring(stmt)),
                "choices": [],
                "visible": True,
            }
            if base == "DefaultOnToggle":
                info["default"] = True
            elif base == "Toggle":
                info["default"] = False
            elif base == "StartingCharacter" and "StartingCharacter" in classes:
                info["choices"] = list(classes["StartingCharacter"]["choices"])
                info["base"] = "Choice"

            for item in stmt.body:
                if isinstance(item, ast.Assign) and len(item.targets) == 1 and isinstance(item.targets[0], ast.Name):
                    attr = item.targets[0].id
                    if attr == "display_name":
                        info["display_name"] = ast.literal_eval(item.value)
                    elif attr == "default":
                        info["default"] = ast.literal_eval(item.value)
                    elif attr in ("range_start", "range_end"):
                        info[attr] = _eval_option_val(item.value, env)
                    elif attr.startswith("option_"):
                        info["choices"].append({"name": attr[len("option_"):], "value": ast.literal_eval(item.value)})
                    elif attr == "visibility" and isinstance(item.value, ast.Attribute) and item.value.attr == "none":
                        info["visible"] = False
            classes[stmt.name] = info
        elif isinstance(stmt, ast.Assign) and len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name) and stmt.targets[0].id == "option_groups":
            if isinstance(stmt.value, ast.List):
                for call in stmt.value.elts:
                    if isinstance(call, ast.Call) and len(call.args) >= 2 and isinstance(call.args[1], ast.List):
                        grp_name = ast.literal_eval(call.args[0])
                        cls_names = [e.id for e in call.args[1].elts if isinstance(e, ast.Name)]
                        groups.append({"name": grp_name, "classes": cls_names})

    cls_to_group = {c: g["name"] for g in groups for c in g["classes"]}
    items: list[dict[str, Any]] = []
    for f in option_fields:
        meta = dict(classes[f["cls"]])
        meta["key"] = f["key"]
        meta["group"] = cls_to_group.get(f["cls"], "Hidden" if not meta["visible"] else "Other")
        items.append(meta)
    return {"options": items, "groups": [g["name"] for g in groups]}


def load_apworld_data(repo_root: Path) -> dict[str, Any]:
    data_path = repo_root / "apworld" / "ff_resonance" / "data.py"
    spec = importlib.util.spec_from_file_location("ffr_explorer_data", data_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load {data_path}")
    d = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(d)

    game_id_to_name = {info["game_id"]: info["name"] for info in d.ITEMS.values()}
    items_by_category: dict[str, int] = {}
    for info in d.ITEMS.values():
        cat = info["category"]
        items_by_category[cat] = items_by_category.get(cat, 0) + 1

    party_members = [
        {"unit_id": ap_id - d.UNIT_ITEM_BASE, "ap_id": ap_id, "name": d.ITEMS[ap_id]["name"]}
        for ap_id in d.PROGRESSION["party"]
    ]
    visions = [
        {"ap_id": ap_id, "game_id": d.ITEMS[ap_id]["game_id"], "name": d.ITEMS[ap_id]["name"]}
        for ap_id in d.PROGRESSION["vision"]
    ]
    key_items = [
        {"ap_id": ap_id, "game_id": d.ITEMS[ap_id]["game_id"], "name": d.ITEMS[ap_id]["name"]}
        for ap_id in d.PROGRESSION["key"]
    ]

    capabilities: dict[str, Any] = {}
    for cap, sources in d.CAPABILITIES.items():
        capabilities[cap] = {
            "party": {str(uid): lvl for uid, lvl in sources["party"].items()},
            "vision": {str(ap_id): awk for ap_id, awk in sources["vision"].items()},
            "gear": {
                str(gid): {
                    "name": game_id_to_name.get(gid, f"Item {gid}"),
                    "shops": list(ginfo["shops"]),
                    "who": list(ginfo["who"]),
                }
                for gid, ginfo in sources["gear"].items()
            },
        }

    bosses: list[dict[str, Any]] = []
    for b in d.BOSSES:
        entry: dict[str, Any] = {
            "group": int(b["key"].split(":")[1]),
            "key": b["key"],
            "name": b["name"],
            "kind": b["kind"],
            "area": b["area"],
            "region": b["region"],
            "tier": b["tier"],
            "level": b["level"],
            "vanilla": b["vanilla"],
        }
        for opt in ("arena", "weapon", "after_boss", "past_boss", "needs", "airship", "steps"):
            if opt in b:
                entry[opt] = [list(s) for s in b[opt]] if opt == "steps" else b[opt]
        if "weapon" in b:
            entry["weapon_name"] = d.ITEMS[b["weapon"]]["name"]
        if "needs" in b:
            entry["needs_names"] = [d.ITEMS[ap_id]["name"] for ap_id in b["needs"]]
        bosses.append(entry)

    mechabo = next(q for q in d.SIDE_QUESTS if q["key"] == "quest:27")

    all_groups = {
        "Chests": d.CHESTS,
        "Shinies": d.SHINIES,
        "Tablet Shards": d.TABLET_SHINIES,
        "Sanctum Crystals": d.CRYSTALS,
        "NPC Gifts": d.GIFTS,
        "Bosses": d.BOSSES,
        "Crystal Fragments": d.FRAGMENTS,
        "Radar Treasures": d.RADAR,
        "Radar Part Chests": d.RADAR_PART_CHESTS,
        "Side Quests": d.SIDE_QUESTS,
        "Aileen's Forge": d.FORGE,
        "Merchant Ships": d.SHIPS,
        "Arena Battles": d.ARENA_BATTLES,
        "Shopsanity": d.SHOPS,
        "Summons (Carbuncle)": d.SUMMONS,
    }
    area_counts: dict[str, dict[str, int]] = {}
    for group_name, locs in all_groups.items():
        for loc in locs:
            area = loc["area"]
            area_counts.setdefault(area, {})
            area_counts[area][group_name] = area_counts[area].get(group_name, 0) + 1

    # Filler/pool breakdown per location group for the interactive Seed Pool Estimator.
    def group_stats(locs: list[dict[str, Any]]) -> dict[str, int]:
        vanilla_items = [loc["vanilla"] for loc in locs if loc.get("vanilla") is not None]
        filler = sum(1 for ap_id in vanilla_items if d.ITEMS[ap_id]["category"] in ("consumable", "gil"))
        return {"total": len(locs), "vanilla": len(vanilla_items), "filler": filler}

    healing_visions = sorted({
        d.ITEMS[ap_id]["name"]
        for cap in ("heal", "cleanse")
        for ap_id, needed in d.CAPABILITIES[cap]["vision"].items()
        if needed == 0
    })

    return {
        "counts": {
            "items_total": len(d.ITEMS),
            "items_by_category": items_by_category,
            "chests": len(d.CHESTS),
            "shinies": len(d.SHINIES),
            "tablet_shinies": len(d.TABLET_SHINIES),
            "crystals": len(d.CRYSTALS),
            "bosses": len(d.BOSSES),
            "fragments": len(d.FRAGMENTS),
            "gifts": len(d.GIFTS),
            "radar": len(d.RADAR),
            "radar_part_chests": len(d.RADAR_PART_CHESTS),
            "side_quests": len(d.SIDE_QUESTS),
            "forge": len(d.FORGE),
            "ships": len(d.SHIPS),
            "arena_battles": len(d.ARENA_BATTLES),
            "shops": len(d.SHOPS),
            "summons": len(d.SUMMONS),
            "no_box": len(d.NO_BOX),
            "no_route": len(d.NO_ROUTE),
            "pool_additions": len(d.POOL_ADDITIONS),
            "espers": len(d.ESPER_ITEMS),
            "total_possible_locations": sum(len(v) for v in all_groups.values()),
        },
        "continent_unlocks": {k: {"ap_id": v, "name": d.ITEMS[v]["name"]} for k, v in d.CONTINENT_UNLOCKS.items()},
        "party_members": party_members,
        "visions": visions,
        "key_items": key_items,
        "healing_visions": healing_visions,
        "capabilities": capabilities,
        "bosses": bosses,
        "mechabo_steps": [list(s) for s in mechabo["steps"]],
        "area_counts": area_counts,
        "pool_estimator": {
            "chests": group_stats(d.CHESTS),
            "gifts_base": group_stats([g for g in d.GIFTS if not g.get("radar_part")]),
            "gifts_radar": group_stats([g for g in d.GIFTS if g.get("radar_part")]),
            "shinies": group_stats(d.SHINIES),
            "crystals": group_stats(d.CRYSTALS),
            "tablet_shinies": group_stats(d.TABLET_SHINIES),
            "radar": group_stats(d.RADAR),
            "radar_part_chests": group_stats(d.RADAR_PART_CHESTS),
            "side_quests": group_stats(d.SIDE_QUESTS),
            "forge": group_stats(d.FORGE),
            "ships": group_stats(d.SHIPS),
            "shops": group_stats(d.SHOPS),
            "summons": group_stats(d.SUMMONS),
            "arena_battles_by_rank": {
                str(r): group_stats([b for b in d.ARENA_BATTLES if b["arena"] == r])
                for r in range(1, 5)
            },
            "bosses_summary": [
                {
                    "arena": b.get("arena", 0),
                    "has_weapon": "weapon" in b,
                    "weapon": b.get("weapon"),
                    "vanilla_cat": d.ITEMS[b["vanilla"]]["category"] if b.get("vanilla") else None,
                    "vanilla": b.get("vanilla"),
                }
                for b in d.BOSSES
            ],
            "chest_weapons": [loc["vanilla"] for loc in d.CHESTS if loc.get("vanilla") is not None],
            "radar_weapons": [loc["vanilla"] for loc in d.RADAR if loc.get("vanilla") is not None],
            "ship_weapons": [loc["vanilla"] for loc in d.SHIPS if loc.get("vanilla") is not None],
            "arena_weapons": [{"arena": b["arena"], "vanilla": b["vanilla"]} for b in d.ARENA_BATTLES if b.get("vanilla") is not None],
            "arms_weapons": sorted(b["weapon"] for b in d.BOSSES if "weapon" in b),
            "radar_parts": list(d.RADAR_PARTS),
            "progression_key_count": len(d.PROGRESSION["key"]),
            "pool_additions_count": len(d.POOL_ADDITIONS),
        },
    }


def load_sample_units(repo_root: Path) -> list[dict[str, Any]]:
    units = [dict(u) for u in SAMPLE_UNITS_BAKED]
    dt_path = repo_root / "dump" / "tables" / "FFRS" / "Content" / "Datatable" / "Unit" / "DT_UnitParameter.json"
    if not dt_path.exists():
        return units
    raw = json.loads(dt_path.read_text(encoding="utf-8"))
    rows = raw.get("Rows", raw)
    by_id = {v["ID"]: v for v in rows.values() if isinstance(v, dict) and "ID" in v}
    fields = ("Level", "MaxHitPoint", "MaxBreakPoint", "Attack", "Defence", "Intelligence", "Mind", "Divine", "Agility", "Experience", "Money")
    for unit in units:
        row = by_id.get(unit["id"])
        if row:
            for f in fields:
                if row.get(f) is not None:
                    unit[f] = int(row[f])
    return units


def collect_explorer_data(repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    ap_meta = json.loads((repo_root / "apworld" / "ff_resonance" / "archipelago.json").read_text(encoding="utf-8"))
    lua = parse_lua_constants(repo_root)
    ap_data = load_apworld_data(repo_root)
    return {
        "meta": {
            "world_version": ap_meta["world_version"],
            "minimum_ap_version": ap_meta["minimum_ap_version"],
            "mod_version": lua["mod_version"],
            "protocol": lua["protocol"],
            "ticks": lua["ticks"],
            "scripts": lua["scripts"],
        },
        "scaling": lua["scaling"],
        "sample_units": load_sample_units(repo_root),
        "continents": parse_continents(repo_root),
        "boss_logic": parse_boss_logic(repo_root),
        "options": parse_options(repo_root, ap_data["counts"]["bosses"]),
        "ap": ap_data,
    }


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Final Fantasy Resonance Archipelago: Architecture Explorer</title>
<style>
:root {
  --bg: #f6f7f5;
  --bg-surface: #ffffff;
  --bg-recess: #eceee9;
  --border: #d4d8cf;
  --border-strong: #8d968a;
  --ink: #181c1a;
  --muted: #4d5650;
  --accent: #1b5e8a;
  --brass: #946308;
  --ok: #2f6f3e;
  --bad: #b4322d;
  --warn: #9a5b0c;
  --ap-prog: #6a48b8;
  --ap-useful: #2d54b5;
  --ap-filler: #0f7488;
  --ap-trap: #b93a2e;
  --map-reach-fill: #d4e8d8;
  --map-reach-stroke: #2f6f3e;
  --map-unlock-fill: #f3e4c3;
  --map-unlock-stroke: #9a5b0c;
  --map-lock-fill: #e3e6e0;
  --map-lock-stroke: #8d968a;
  --map-ardra-fill: #eceee9;
  --map-ardra-stroke: #b5bcb1;
  --map-tower-fill: #e5dcf7;
  --map-tower-stroke: #6a48b8;
  --map-ferry: #6c8799;
  --map-label: #181c1a;
  --font-display: "Palatino Linotype", "Iowan Old Style", Palatino, Georgia, serif;
  --font-body: "Avenir Next", "Segoe UI", "Helvetica Neue", sans-serif;
  --font-mono: "Cascadia Mono", Consolas, Menlo, "Liberation Mono", monospace;
}
html[data-theme="dark"] {
  --bg: #191b1a;
  --bg-surface: #222523;
  --bg-recess: #131514;
  --border: #343936;
  --border-strong: #58615b;
  --ink: #ecefe9;
  --muted: #a3ada6;
  --accent: #6db6e2;
  --brass: #dfb256;
  --ok: #72be84;
  --bad: #e87a70;
  --warn: #e3a84f;
  --ap-prog: #af99ef;
  --ap-useful: #7898ed;
  --ap-filler: #55d4e2;
  --ap-trap: #fa8072;
  --map-reach-fill: #1f3c29;
  --map-reach-stroke: #72be84;
  --map-unlock-fill: #453214;
  --map-unlock-stroke: #e3a84f;
  --map-lock-fill: #252927;
  --map-lock-stroke: #58615b;
  --map-ardra-fill: #1d201e;
  --map-ardra-stroke: #404642;
  --map-tower-fill: #342654;
  --map-tower-stroke: #af99ef;
  --map-ferry: #5e7c91;
  --map-label: #ecefe9;
}
* { box-sizing: border-box; }
@media (prefers-reduced-motion: no-preference) {
  html { scroll-behavior: smooth; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    transition-duration: 0.01ms !important;
    animation-duration: 0.01ms !important;
  }
}
body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font-family: var(--font-body);
  font-size: 0.9375rem;
  line-height: 1.6;
  display: flex;
  min-height: 100vh;
}
:focus-visible {
  outline: 2px solid var(--accent);
  outline-offset: 2px;
}
code, pre, .mono {
  font-family: var(--font-mono);
  font-size: 0.84rem;
}
pre {
  background: var(--bg-recess);
  border: 1px solid var(--border);
  border-radius: 2px;
  padding: 12px 14px;
  overflow-x: auto;
  margin: 10px 0;
}
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }

.sidebar {
  width: 264px;
  flex-shrink: 0;
  position: sticky;
  top: 0;
  height: 100vh;
  overflow-y: auto;
  background: var(--bg-surface);
  border-right: 1px solid var(--border);
  padding: 20px 16px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.brand-title {
  font-family: var(--font-display);
  font-weight: 700;
  font-size: 1.08rem;
  line-height: 1.25;
  letter-spacing: -0.01em;
  color: var(--ink);
}
.brand-sub {
  display: block;
  font-family: var(--font-body);
  color: var(--muted);
  font-weight: 500;
  font-size: 0.8rem;
  margin-top: 3px;
}
.version-line {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 10px;
  font-size: 0.8rem;
  color: var(--muted);
  padding-bottom: 10px;
  border-bottom: 1px solid var(--border);
  font-variant-numeric: tabular-nums;
}
.version-line strong { color: var(--ink); font-weight: 600; }
.search-box {
  width: 100%;
  padding: 7px 10px;
  border-radius: 3px;
  border: 1px solid var(--border);
  background: var(--bg-recess);
  color: var(--ink);
  font-size: 0.86rem;
}
.nav-links { display: flex; flex-direction: column; gap: 2px; }
.nav-links a {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 7px 10px;
  border-radius: 2px;
  color: var(--muted);
  font-size: 0.88rem;
  font-weight: 500;
  transition: background-color 0.12s, color 0.12s;
}
.nav-links a > span:first-child::before {
  content: "◆";
  display: inline-block;
  width: 14px;
  font-size: 0.62rem;
  color: transparent;
  vertical-align: 1px;
}
.nav-links a:hover {
  background: var(--bg-recess);
  color: var(--ink);
  text-decoration: none;
}
.nav-links a.active {
  background: var(--bg-recess);
  color: var(--ink);
  font-weight: 600;
}
.nav-links a.active > span:first-child::before { color: var(--brass); }
.sidebar-footer {
  margin-top: auto;
  padding-top: 12px;
  border-top: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  gap: 8px;
  font-size: 0.8rem;
}
.row-between { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }

.main {
  flex: 1;
  min-width: 0;
  padding: 32px 44px 88px;
  max-width: 1220px;
}
.mobile-bar {
  display: none;
  position: sticky;
  top: 0;
  z-index: 30;
  background: var(--bg-surface);
  border-bottom: 1px solid var(--border);
  padding: 10px 14px;
  align-items: center;
  justify-content: space-between;
}
.masthead {
  display: grid;
  grid-template-columns: minmax(0, 1.45fr) minmax(260px, 1fr);
  gap: 28px;
  align-items: end;
  padding-bottom: 24px;
  margin-bottom: 48px;
  border-bottom: 3px double var(--border-strong);
}
.masthead h1 {
  font-family: var(--font-display);
  font-size: clamp(2rem, 3.1vw, 2.7rem);
  font-weight: 600;
  line-height: 1.12;
  letter-spacing: -0.015em;
  margin: 0 0 10px;
}
.jump-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
  font-size: 0.86rem;
  margin-top: 10px;
}
.jump-row span { color: var(--muted); }
.manifest-ledger {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  border-top: 1px solid var(--brass);
  border-bottom: 1px solid var(--border);
}
.manifest-cell {
  padding: 10px 12px;
  border-bottom: 1px solid var(--border);
  border-right: 1px solid var(--border);
}
.manifest-cell:nth-child(2n) { border-right: none; }
.manifest-cell:nth-last-child(-n+2) { border-bottom: none; }
.manifest-val {
  font-family: var(--font-display);
  font-size: 1.6rem;
  font-weight: 700;
  line-height: 1.15;
  font-variant-numeric: tabular-nums;
  color: var(--ink);
}
.manifest-lbl {
  font-size: 0.78rem;
  color: var(--muted);
  margin-top: 2px;
}

section {
  margin-bottom: 68px;
  scroll-margin-top: 24px;
}
h2 {
  font-family: var(--font-display);
  font-size: 1.6rem;
  font-weight: 600;
  line-height: 1.22;
  margin: 0 0 10px;
  padding-bottom: 10px;
  border-bottom: 3px double var(--border-strong);
}
h3 { font-size: 1.02rem; font-weight: 600; margin: 0 0 8px; color: var(--ink); }
h4 { font-size: 0.92rem; font-weight: 600; margin: 12px 0 6px; color: var(--ink); }
.lead { color: var(--muted); margin: 0 0 18px; max-width: 74ch; }

.grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 18px; }
.grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; }
.grid-4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.workbench {
  background: var(--bg-surface);
  border: 1px solid var(--border);
  border-top: 2px solid var(--border-strong);
  border-radius: 3px;
  padding: 20px 22px;
}
.inset-panel {
  background: var(--bg-recess);
  border: 1px solid var(--border);
  border-radius: 2px;
  padding: 14px 16px;
}
.ledger-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  border-top: 1px solid var(--border-strong);
  border-bottom: 1px solid var(--border-strong);
}
.ledger-entry {
  padding: 18px 20px 18px 0;
  border-bottom: 1px solid var(--border);
}
.ledger-entry:nth-child(even) {
  padding-left: 22px;
  padding-right: 0;
  border-left: 1px solid var(--border);
}
.ledger-entry:nth-last-child(-n+2) { border-bottom: none; }
.summary-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  border-top: 1px solid var(--border-strong);
  border-bottom: 1px solid var(--border);
  margin-top: 12px;
}
.summary-metric {
  padding: 10px 12px;
  border-right: 1px solid var(--border);
}
.summary-metric:last-child { border-right: none; }
.summary-val {
  font-family: var(--font-display);
  font-size: 1.4rem;
  font-weight: 700;
  line-height: 1.2;
  font-variant-numeric: tabular-nums;
  color: var(--ink);
}
.summary-lbl { font-size: 0.78rem; color: var(--muted); }

.tag {
  display: inline-block;
  padding: 2px 7px;
  border-radius: 2px;
  font-size: 0.78rem;
  font-weight: 500;
  font-family: var(--font-body);
  border: 1px solid transparent;
  font-variant-numeric: tabular-nums;
}
.tag-neutral { color: var(--muted); background: var(--bg-recess); border-color: var(--border); }
.tag-prog { color: var(--ap-prog); background: color-mix(in srgb, var(--ap-prog) 12%, transparent); border-color: color-mix(in srgb, var(--ap-prog) 35%, transparent); }
.tag-useful { color: var(--ap-useful); background: color-mix(in srgb, var(--ap-useful) 12%, transparent); border-color: color-mix(in srgb, var(--ap-useful) 35%, transparent); }
.tag-filler { color: var(--ap-filler); background: color-mix(in srgb, var(--ap-filler) 12%, transparent); border-color: color-mix(in srgb, var(--ap-filler) 35%, transparent); }
.tag-trap { color: var(--ap-trap); background: color-mix(in srgb, var(--ap-trap) 12%, transparent); border-color: color-mix(in srgb, var(--ap-trap) 35%, transparent); }
.tag-gold { color: var(--brass); background: color-mix(in srgb, var(--brass) 12%, transparent); border-color: color-mix(in srgb, var(--brass) 35%, transparent); }
.tag-ok { color: var(--ok); background: color-mix(in srgb, var(--ok) 12%, transparent); border-color: color-mix(in srgb, var(--ok) 35%, transparent); }
.tag-bad { color: var(--bad); background: color-mix(in srgb, var(--bad) 12%, transparent); border-color: color-mix(in srgb, var(--bad) 35%, transparent); }

button, select, input[type="text"], input[type="number"] {
  background: var(--bg-recess);
  color: var(--ink);
  border: 1px solid var(--border);
  border-radius: 3px;
  padding: 6px 10px;
  font-family: var(--font-body);
  font-size: 0.86rem;
  transition: border-color 0.12s, background-color 0.12s;
}
button { cursor: pointer; font-weight: 500; }
button:hover { border-color: var(--accent); background: var(--bg-surface); }
button:active { transform: translateY(1px); }
button:disabled { opacity: 0.5; cursor: not-allowed; }
button.btn-primary {
  background: var(--accent);
  border-color: var(--accent);
  color: #ffffff;
}
html[data-theme="dark"] button.btn-primary { color: #111518; font-weight: 600; }
button.btn-primary:hover { filter: brightness(1.08); }
button.btn-chip { padding: 4px 10px; font-size: 0.82rem; border-radius: 3px; }
button.btn-chip.active {
  background: var(--accent);
  border-color: var(--accent);
  color: #ffffff;
}
html[data-theme="dark"] button.btn-chip.active { color: #111518; font-weight: 600; }
input[type="range"] { width: 100%; accent-color: var(--accent); }
label.ctrl { display: flex; flex-direction: column; gap: 4px; font-size: 0.82rem; color: var(--muted); }
label.chk { display: inline-flex; align-items: center; gap: 6px; font-size: 0.84rem; cursor: pointer; }

details.hood {
  margin-top: 12px;
  border: 1px solid var(--border);
  border-radius: 2px;
  background: var(--bg-recess);
}
details.hood > summary {
  cursor: pointer;
  padding: 9px 14px;
  font-size: 0.86rem;
  font-weight: 600;
  color: var(--accent);
  list-style: none;
  display: flex;
  align-items: center;
  gap: 8px;
}
details.hood > summary::before { content: "▸"; transition: transform 0.15s; }
details.hood[open] > summary::before { transform: rotate(90deg); }
details.hood .hood-body { padding: 0 14px 14px; font-size: 0.88rem; }

table { width: 100%; border-collapse: collapse; font-size: 0.86rem; font-variant-numeric: tabular-nums; }
th, td { padding: 7px 10px; border-bottom: 1px solid var(--border); text-align: left; }
th { color: var(--muted); font-weight: 600; font-size: 0.8rem; border-bottom: 2px solid var(--border-strong); }
tr:hover td { background: color-mix(in srgb, var(--accent) 5%, transparent); }

.svg-wrap {
  background: var(--bg-recess);
  border: 1px solid var(--border);
  border-radius: 2px;
  padding: 12px;
  overflow-x: auto;
}
.node-rect { cursor: pointer; transition: stroke 0.15s, stroke-width 0.15s; }
.arch-node:hover .node-rect { stroke: var(--accent); }
.continent-poly { cursor: pointer; transition: opacity 0.15s; }
.continent-poly:hover { opacity: 0.9; }
.map-legend { display: flex; flex-wrap: wrap; gap: 6px 14px; font-size: 0.8rem; color: var(--muted); margin: 4px 0 8px; }
.map-swatch { display: inline-flex; align-items: center; gap: 5px; }
.map-swatch i { display: inline-block; width: 11px; height: 11px; border-radius: 2px; border: 1px solid currentColor; }

.tracer-stages {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 8px;
  margin: 12px 0;
}
.stage-box {
  background: var(--bg-recess);
  border: 1px solid var(--border);
  border-radius: 2px;
  padding: 10px;
  font-size: 0.82rem;
  transition: border-color 0.15s;
}
.stage-box.active {
  background: var(--bg-surface);
  border-color: var(--brass);
}
.stage-box.active strong::before {
  content: "◆ ";
  color: var(--brass);
  font-size: 0.72rem;
}
.wire-line {
  font-family: var(--font-mono);
  font-size: 0.82rem;
  padding: 6px 9px;
  border-radius: 2px;
  background: var(--bg-surface);
  border: 1px solid var(--border);
  margin-top: 6px;
  word-break: break-all;
}

.scroll-list { max-height: 440px; overflow-y: auto; border: 1px solid var(--border); border-radius: 2px; background: var(--bg-surface); }
.boss-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-bottom: 1px solid var(--border);
  cursor: pointer;
  font-size: 0.86rem;
}
.boss-row:hover { background: var(--bg-recess); }
.boss-row.selected { background: color-mix(in srgb, var(--accent) 12%, transparent); }

.quiz-opt {
  display: block;
  width: 100%;
  text-align: left;
  margin: 6px 0;
  padding: 9px 12px;
}
.quiz-opt.correct { border-color: var(--ok); background: color-mix(in srgb, var(--ok) 14%, transparent); }
.quiz-opt.wrong { border-color: var(--bad); background: color-mix(in srgb, var(--bad) 14%, transparent); }

.search-hidden { display: none !important; }
.muted { color: var(--muted); }
.small { font-size: 0.84rem; }
.mt-8 { margin-top: 8px; }
.mt-12 { margin-top: 12px; }
.mt-16 { margin-top: 16px; }
.flex-wrap { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }

@media (max-width: 980px) {
  body { flex-direction: column; }
  .mobile-bar { display: flex; }
  .sidebar {
    position: fixed;
    left: -290px;
    top: 46px;
    bottom: 0;
    height: auto;
    z-index: 40;
    transition: left 0.2s;
  }
  .sidebar.open { left: 0; }
  .main { padding: 20px 16px 64px; }
  .masthead, .grid-2, .grid-3, .grid-4, .ledger-grid, .summary-strip, .tracer-stages { grid-template-columns: 1fr; }
  .ledger-entry, .ledger-entry:nth-child(even) { padding: 14px 0; border-left: none; }
  .ledger-entry:nth-last-child(-n+2) { border-bottom: 1px solid var(--border); }
  .ledger-entry:last-child { border-bottom: none; }
  .summary-metric { border-right: none; border-bottom: 1px solid var(--border); }
  .summary-metric:last-child { border-bottom: none; }
}
</style>
</head>
<body>
<div class="mobile-bar">
  <strong>FFR Archipelago Explorer</strong>
  <button id="menu-toggle" type="button">Sections</button>
</div>

<aside class="sidebar" id="sidebar">
  <div>
    <div class="brand-title">FFR Archipelago Explorer<span class="brand-sub">Architecture &amp; Mechanics Almanac</span></div>
  </div>
  <div class="version-line" id="version-line"></div>
  <input class="search-box" id="topic-search" type="text" placeholder="Filter topics, options, bosses..." aria-label="Filter topics, options, and bosses">
  <nav class="nav-links" id="nav-links" aria-label="Section navigation">
    <a href="#sec-arch"><span>Overview and pipeline</span></a>
    <a href="#sec-lua"><span>UE4SS Lua mechanics</span></a>
    <a href="#sec-scale"><span>Scaling and math</span></a>
    <a href="#sec-bridge"><span>AP bridge and tracer</span></a>
    <a href="#sec-prog"><span>Progression and pool</span></a>
    <a href="#sec-logic"><span>World and boss logic</span></a>
    <a href="#sec-collab"><span>Collaborator toolkit</span></a>
    <a href="#sec-quiz"><span>Self-check quiz</span><span class="tag tag-neutral" id="quiz-nav-badge">0/18</span></a>
  </nav>
  <div class="sidebar-footer">
    <div class="row-between">
      <span class="muted">Theme</span>
      <button id="theme-toggle" type="button">Dark mode</button>
    </div>
    <span class="muted">Built from live repository tables by <code>tools/build_explorer.py</code></span>
  </div>
</aside>

<main class="main">
  <header class="masthead">
    <div>
      <h1>Final Fantasy Resonance Archipelago</h1>
      <p class="lead" style="margin-bottom:0;">
        Technical reference for the UE4SS Lua mod (<code>FFRArchipelago</code>), the Python Archipelago world and client (<code>ff_resonance</code>), and the offline pak extraction pipeline. Every count, curve, option, continent rectangle, and boss rule below is extracted from the repository.
      </p>
      <div class="jump-row">
        <span>Jump to:</span>
        <a href="#sec-scale">Scaling simulator</a>
        <a href="#sec-bridge">Bridge tracer</a>
        <a href="#sec-logic">World &amp; boss logic</a>
      </div>
    </div>
    <div class="manifest-ledger" id="hero-metrics"></div>
  </header>

  <section id="sec-arch" data-searchable="architecture pipeline dump cue4parse data.py field_items.lua client main.lua game.lua">
    <h2>System architecture and data pipeline</h2>
    <p class="lead">
      The project splits into three stages: offline game data extraction from Steam pak files, multiworld generation and bridge management in Python, and live UE 5.6 memory and DataTable patching in UE4SS Lua. Select any stage below to inspect its inputs, outputs, and owning files.
    </p>

    <div class="svg-wrap">
      <svg id="arch-svg" viewBox="0 0 980 230" width="100%" style="max-height:240px;" role="img" aria-label="Architecture pipeline diagram">
        <defs>
          <marker id="arrow-accent" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--accent)"/>
          </marker>
          <marker id="arrow-prog" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--ap-prog)"/>
          </marker>
          <marker id="arrow-ok" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="var(--ok)"/>
          </marker>
        </defs>
        <line x1="150" y1="75" x2="188" y2="75" stroke="var(--accent)" stroke-width="2" marker-end="url(#arrow-accent)"/>
        <line x1="338" y1="75" x2="376" y2="75" stroke="var(--accent)" stroke-width="2" marker-end="url(#arrow-accent)"/>
        <line x1="526" y1="75" x2="564" y2="75" stroke="var(--accent)" stroke-width="2" marker-end="url(#arrow-accent)"/>
        <line x1="526" y1="155" x2="564" y2="155" stroke="var(--ap-prog)" stroke-width="2" marker-end="url(#arrow-prog)"/>
        <line x1="451" y1="115" x2="451" y2="128" stroke="var(--ap-prog)" stroke-width="2"/>
        <line x1="714" y1="75" x2="752" y2="75" stroke="var(--ok)" stroke-width="2" marker-end="url(#arrow-ok)"/>
        <line x1="752" y1="155" x2="714" y2="155" stroke="var(--ok)" stroke-width="2" marker-end="url(#arrow-ok)"/>
        <line x1="827" y1="115" x2="827" y2="128" stroke="var(--ok)" stroke-width="2"/>
        <line x1="639" y1="115" x2="639" y2="128" stroke="var(--accent)" stroke-width="2"/>

        <g class="arch-node" data-node="paks" tabindex="0" role="button">
          <rect class="node-rect" x="10" y="35" width="140" height="80" rx="3" fill="var(--bg-surface)" stroke="var(--accent)" stroke-width="1.5"/>
          <text x="80" y="65" text-anchor="middle" fill="var(--ink)" font-size="13" font-weight="700">1. UE 5.6 Paks</text>
          <text x="80" y="85" text-anchor="middle" fill="var(--muted)" font-size="11">tools/dump_game</text>
          <text x="80" y="101" text-anchor="middle" fill="var(--muted)" font-size="11">CUE4Parse to dump/</text>
        </g>
        <g class="arch-node" data-node="tsv" tabindex="0" role="button">
          <rect class="node-rect" x="188" y="35" width="150" height="80" rx="3" fill="var(--bg-surface)" stroke="var(--accent)" stroke-width="1.5"/>
          <text x="263" y="65" text-anchor="middle" fill="var(--ink)" font-size="13" font-weight="700">2. TSV Tables</text>
          <text x="263" y="85" text-anchor="middle" fill="var(--muted)" font-size="11">gen_from_dump.py</text>
          <text x="263" y="101" text-anchor="middle" fill="var(--muted)" font-size="11">data/game/*.tsv</text>
        </g>
        <g class="arch-node" data-node="codegen" tabindex="0" role="button">
          <rect class="node-rect" x="376" y="35" width="150" height="80" rx="3" fill="var(--bg-surface)" stroke="var(--ap-prog)" stroke-width="1.5"/>
          <text x="451" y="65" text-anchor="middle" fill="var(--ink)" font-size="13" font-weight="700">3. Code Gen</text>
          <text x="451" y="85" text-anchor="middle" fill="var(--muted)" font-size="11">gen_apworld_data.py</text>
          <text x="451" y="101" text-anchor="middle" fill="var(--muted)" font-size="11">data.py + field_items</text>
        </g>
        <g class="arch-node" data-node="apworld" tabindex="0" role="button">
          <rect class="node-rect" x="564" y="35" width="150" height="80" rx="3" fill="var(--bg-surface)" stroke="var(--ap-prog)" stroke-width="1.5"/>
          <text x="639" y="65" text-anchor="middle" fill="var(--ink)" font-size="13" font-weight="700">4. APWorld</text>
          <text x="639" y="85" text-anchor="middle" fill="var(--muted)" font-size="11">world / logic / items</text>
          <text x="639" y="101" text-anchor="middle" fill="var(--muted)" font-size="11">Multiworld seed gen</text>
        </g>
        <g class="arch-node" data-node="client" tabindex="0" role="button">
          <rect class="node-rect" x="752" y="35" width="150" height="80" rx="3" fill="var(--bg-surface)" stroke="var(--ok)" stroke-width="1.5"/>
          <text x="827" y="65" text-anchor="middle" fill="var(--ink)" font-size="13" font-weight="700">5. AP Client</text>
          <text x="827" y="85" text-anchor="middle" fill="var(--muted)" font-size="11">client.py (0.5s poll)</text>
          <text x="827" y="101" text-anchor="middle" fill="var(--muted)" font-size="11">+ Universal Tracker</text>
        </g>
        <g class="arch-node" data-node="bridge" tabindex="0" role="button">
          <rect class="node-rect" x="752" y="128" width="150" height="72" rx="3" fill="var(--bg-surface)" stroke="var(--brass)" stroke-width="1.5"/>
          <text x="827" y="156" text-anchor="middle" fill="var(--ink)" font-size="13" font-weight="700">6. File Bridge</text>
          <text x="827" y="174" text-anchor="middle" fill="var(--muted)" font-size="11">ap_in / ap_out / alive</text>
        </g>
        <g class="arch-node" data-node="lua" tabindex="0" role="button">
          <rect class="node-rect" x="564" y="128" width="150" height="72" rx="3" fill="var(--bg-surface)" stroke="var(--ok)" stroke-width="1.5"/>
          <text x="639" y="156" text-anchor="middle" fill="var(--ink)" font-size="13" font-weight="700">7. UE4SS Mod</text>
          <text x="639" y="174" text-anchor="middle" fill="var(--muted)" font-size="11">main.lua / game.lua</text>
        </g>
        <g class="arch-node" data-node="ue5" tabindex="0" role="button">
          <rect class="node-rect" x="376" y="128" width="150" height="72" rx="3" fill="var(--bg-surface)" stroke="var(--accent)" stroke-width="1.5"/>
          <text x="451" y="156" text-anchor="middle" fill="var(--ink)" font-size="13" font-weight="700">8. /Script/mucha</text>
          <text x="451" y="174" text-anchor="middle" fill="var(--muted)" font-size="11">Live save &amp; tables</text>
        </g>
      </svg>
    </div>
    <div class="inset-panel mt-12" id="arch-detail"></div>

    <details class="hood">
      <summary>Under the hood: live repository counts and file boundaries</summary>
      <div class="hood-body">
        <div class="grid-2" id="arch-counts-tables"></div>
      </div>
    </details>
  </section>

  <section id="sec-lua" data-searchable="ue4ss lua main.lua game.lua fasttick tick thread crash handle staticfindobject hooks shops cards">
    <h2>UE4SS Lua mechanics and engine internals</h2>
    <p class="lead">
      UE4SS injects Lua directly into Unreal Engine 5.6's <code>/Script/mucha</code> runtime. Every engine interaction stays isolated in <code>game.lua</code>, while <code>main.lua</code> runs two game-thread timers that watch memory, bridge files, and widgets without storing stale <code>UObject</code> handles across ticks.
    </p>

    <div class="workbench">
      <div class="row-between">
        <h3>Two-loop execution cadence (game thread only)</h3>
        <div class="flex-wrap" id="lua-cadence-badges"></div>
      </div>
      <p class="small muted">Select a subsystem below to inspect which loop runs it, its period, and why it runs on that schedule.</p>
      <div class="flex-wrap mt-8" id="lua-loop-buttons"></div>
      <div class="inset-panel mt-12" id="lua-loop-detail"></div>
    </div>

    <div class="ledger-grid mt-16">
      <div class="ledger-entry">
        <h3>Thread safety and object lifetimes</h3>
        <p class="small">
          UE4SS's <code>LoopAsync</code> runs Lua on a background thread while UE runs on the game thread, causing random race crashes. Both timers use <code>LoopInGameThreadWithDelay</code> (falling back to <code>ExecuteInGameThread</code>).
        </p>
        <p class="small">
          Because map transitions and GC can free any <code>UObject</code> between ticks, and calling <code>IsValid()</code> on a freed pointer can access-violate, the mod stores object path strings via <code>G.PathOf(obj)</code> and re-resolves them with <code>StaticFindObject</code>.
        </p>
        <details class="hood">
          <summary>Under the hood: 7 ms lookup stalls and G.DropGoneRows</summary>
          <div class="hood-body">
            <p>Each missed <code>StaticFindObject</code> call costs ~7 ms. Browsing the Quests screen initially caused 500 ms ticks when checking dozens of saved row paths per tick. The fix (<code>G.DropGoneRows</code>) runs one <code>FindAllOf</code> of row owners and drops missing paths in bulk.</p>
            <p>Both <code>main.lua</code> and <code>game.lua</code> sit near Lua 5.4's 200-local-variable limit per chunk, so new state and helpers attach to the shared <code>state</code> or <code>G</code> tables instead of new top-level <code>local</code> declarations.</p>
          </div>
        </details>
      </div>

      <div class="ledger-entry">
        <h3>Save-lineage protection and save cards</h3>
        <p class="small">
          Connecting to a seed leaves vanilla saves untouched. A game started from <strong>New Game (Archipelago)</strong> (or linked via <code>/bind</code>) writes a lineage token into <code>ap_state.txt</code> and tracks every save slot timestamp in <code>ap_saves.txt</code> (<code>cards.lua</code>).
        </p>
        <p class="small">
          While an unlinked save is loaded, the mod stops granting items, stops emitting checks, hides the Archipelago menu entry, and restores vanilla EXP, Gil, MRP, and encounter rates.
        </p>
        <details class="hood">
          <summary>Under the hood: table patches and load/save card injection</summary>
          <div class="hood-body">
            <p><strong>Table patches persist in memory:</strong> chest blanking, quest rewrites, and shop edits modify shared DataTables that stay loaded until restart. Loading a vanilla save after playing an AP save triggers a restart warning.</p>
            <p><strong>Save card labeling:</strong> <code>cards.lua</code> matches each slot card's <code>SavedDateTime.Ticks</code> against <code>ap_saves.txt</code> and paints a gold line showing <code>slotName (server)</code>. If a vanilla save overwrites that slot, the ticks mismatch clears the record. A copy named <code>GameSaveDataFFRAP.sav</code> sits beside the game's saves, so Steam Cloud carries the line to another computer.</p>
          </div>
        </details>
      </div>

      <div class="ledger-entry">
        <h3>False-positive guards on chests and shinies</h3>
        <p class="small">
          Calling <code>IsOpenTreasureBox(mapId, uid)</code> alone causes false checks: the engine can fall back to another map's row when a map lacks its own save row, and distant or loading actors sometimes report open on arrival.
        </p>
        <p class="small">
          Every pickup requires the player to be within physical reach (<code>PLACE.reach</code>), and chests must either be seen closed first during the visit or match the map's own save array (<code>SaveOpenRows</code>).
        </p>
        <details class="hood">
          <summary>Under the hood: shiny ID mismatch and SameMapId</summary>
          <div class="hood-body">
            <p>Live field items (<code>BP_MapGimmick_FieldItem*</code>) sometimes report a different <code>m_UniqueId</code> than the save uses (for example, Felicitas Tablet Shards read 0/1 live vs 8/9 in save). Generated <code>Scripts/field_items.lua</code> resolves the true ID by matching map + world coordinates.</p>
            <p><code>CPP_MapManager:GetSameMapId()</code> returns a parent ID (such as 2001 for capital interior maps 2010/2011/2017). <code>G.PlacesOf</code> maps sub-maps accurately so fast-travel lock clearing never wipes the wrong map.</p>
          </div>
        </details>
      </div>

      <div class="ledger-entry">
        <h3>UI injection, pop-ups, quests, and shops</h3>
        <p class="small">
          Unreal DataTables and Blueprint widgets revert on map or screen reloads. The mod hooks native functions (<code>ExecuteEntry</code> on Title, <code>SetScene</code> on Main Menu, <code>ShiftRadioButtonIndex</code> on Options) and re-syncs custom rows on active ticks.
        </p>
        <p class="small">
          AP item names render in bold Archipelago colors across the bottom-right HUD feed, chest and gift pop-ups, Quest Rewards, and Shopsanity tooltips.
        </p>
        <details class="hood">
          <summary>Under the hood: RichText traps, stand-ins, and softlock guards</summary>
          <div class="hood-body">
            <p><strong>Colored pop-ups:</strong> The chest dialog's <code>CommonRichTextBlock</code> lacks markup style rows, so raw <code>&lt;text color=...&gt;</code> draws black. The mod constructs a <code>HorizontalBox</code> of new <code>TextBlock</code>s and writes <code>ColorAndOpacity.SpecifiedColor</code> before display.</p>
            <p><strong>Early pop-ups:</strong> Talk rows set <code>OnFlagList</code> before the pop-up but write <code>ProgressList</code> after, so quest and gift checks match the active talk event or nearest NPC before the dialog closes.</p>
            <p><strong>Shopsanity (<code>shops.lua</code>):</strong> Each unbought shop slot sells a cheap consumable stand-in matched to the original price ratio, restoring the real stock once purchased.</p>
            <p><strong>Lifts and rafts:</strong> Fast travel out of dungeons can strand saved lifts (such as Tower of Mysidia) or rafts (<code>lastRideRaftMap</code>); the mod resets affected gimmicks on arrival.</p>
          </div>
        </details>
      </div>
    </div>
  </section>

  <section id="sec-scale" data-searchable="scaling math formula curve ratio seed_scales seed_ramp expert difficulty mrplift taper level band">
    <h2>Scaling and math simulator</h2>
    <p class="lead">
      In Final Fantasy Resonance, enemies have no level curves (<code>LevelParamId = -1</code>); every enemy row in <code>DT_UnitParameter</code> is static. The mod rewrites those rows on the field using log-linear statistical fits plus a party-level ramp, late-game slowdown, HP taper, and empty-slot boss cut.
    </p>

    <div class="workbench">
      <div class="grid-3">
        <label class="ctrl">
          <span>Party average level: <strong id="sc-lv-val" class="mono">25</strong></span>
          <input id="sc-lv" type="range" min="1" max="99" value="25">
        </label>
        <label class="ctrl">
          <span>Active party size: <strong id="sc-size-val" class="mono">4</strong></span>
          <input id="sc-size" type="range" min="1" max="4" value="4">
        </label>
        <label class="ctrl">
          <span>Sample unit (DT_UnitParameter)</span>
          <select id="sc-unit"></select>
        </label>
        <label class="ctrl">
          <span>Enemy scaling preset</span>
          <select id="sc-enemy-preset">
            <option value="off">Off (vanilla stats)</option>
            <option value="0">Casual</option>
            <option value="1" selected>Normal (Default)</option>
            <option value="2">Expert</option>
          </select>
        </label>
        <label class="ctrl">
          <span>Boss scaling preset</span>
          <select id="sc-boss-preset">
            <option value="off">Off (vanilla stats)</option>
            <option value="0">Casual</option>
            <option value="1" selected>Normal (Default)</option>
            <option value="2">Expert</option>
          </select>
        </label>
        <label class="ctrl">
          <span>Game difficulty (DT_GameDifficultyParam)</span>
          <select id="sc-diff">
            <option value="normal" selected>Normal (x1.0)</option>
            <option value="expert">Expert (HP x1.6, Brk x1.6, AGI x1.4, Dmg x1.4/x0.8)</option>
          </select>
        </label>
        <label class="ctrl">
          <span>AP: Scaling level cap: <strong id="sc-cap-val" class="mono">99</strong></span>
          <input id="sc-cap" type="range" min="25" max="99" value="99">
        </label>
      </div>

      <div class="mt-12 row-between">
        <label class="chk">
          <input type="checkbox" id="sc-custom">
          <span><strong>AP: Custom scaling</strong> (6 sliders set the Lv 25+ cap while keeping the selected preset's Lv 5 to 25 ratio)</span>
        </label>
        <button id="sc-sync-sliders" type="button">Reset sliders to preset</button>
      </div>

      <div class="grid-3 inset-panel mt-12" id="sc-custom-panel" style="display:none;"></div>

      <div class="grid-2 mt-16">
        <div>
          <h3>Seven-step math pipeline (live values)</h3>
          <div id="sc-steps" class="small"></div>
          <h3 class="mt-16">Unit comparison</h3>
          <table>
            <thead>
              <tr><th>Stat</th><th>Vanilla</th><th>Mod table</th><th id="sc-eff-hdr">Effective</th><th>Factor</th></tr>
            </thead>
            <tbody id="sc-table"></tbody>
          </table>
        </div>
        <div>
          <h3>HP and Attack across party levels (1 to 80)</h3>
          <p class="small muted">Solid: mod scaled table | Dashed: vanilla stat | Dotted: effective with Game Difficulty</p>
          <div class="svg-wrap">
            <svg id="sc-chart" viewBox="0 0 460 280" width="100%" role="img" aria-label="Enemy and boss scaling chart"></svg>
          </div>
          <div id="sc-log-line" class="wire-line mt-8"></div>
        </div>
      </div>

      <details class="hood">
        <summary>Under the hood: curve coefficients, boss/arena curves, and MRP lift</summary>
        <div class="hood-body">
          <p><code>CurveRatio(stat, from, to) = (to / from)^b * exp(c * (to - from))</code>, with levels clamped to <code>[1, top]</code> (70 for normal and boss curves, 99 for Arena HP). When <code>Defence</code> grows (&gt; 1), it raises the ratio to <code>0.75</code> so physical skills stay competitive.</p>
          <p><strong>Boss HP and Arena HP:</strong> Bosses use <code>G.BOSS_CURVE</code> for HP instead of the steep enemy curve (which turned Lv 11 Siren into 2.43M HP at Lv 57). Arena rank units (Lv 55 to 99) take <code>min(BOSS_CURVE, ARENA_CURVE)</code> so high base levels scale down smoothly.</p>
          <p><strong>MRP lift:</strong> Because battle MRP comes from <code>DT_BattleGroup.ap</code> scaled by enemy levels, a level band below the party's level would lengthen the Vision grind. When enemies sit below the counted party level, <code>mrpLift</code> restores MRP to the counted party level.</p>
          <div id="sc-raw-curves" class="mt-8"></div>
        </div>
      </details>
    </div>
  </section>

  <section id="sec-bridge" data-searchable="bridge ap_in ap_out ap_alive protocol universal tracker resync bind build hash scout base64">
    <h2>Archipelago integration and bridge tracer</h2>
    <p class="lead">
      UE4SS Lua has file I/O but no sockets, so <code>client.py</code> and <code>bridge.lua</code> exchange records through three plain-text TSV files in the mod folder. Pick a multiworld scenario below and step through how data moves between the server and UE 5.6 memory.
    </p>

    <div class="workbench">
      <div class="row-between">
        <div class="flex-wrap" id="tr-scenarios"></div>
        <div class="flex-wrap">
          <button id="tr-prev" type="button">Previous</button>
          <button id="tr-next" type="button" class="btn-primary">Next step</button>
          <button id="tr-play" type="button">Auto-play</button>
          <button id="tr-reset" type="button">Reset</button>
        </div>
      </div>

      <div class="tracer-stages" id="tr-stages"></div>

      <div class="grid-2 mt-12">
        <div class="inset-panel">
          <div class="row-between">
            <strong id="tr-step-title"></strong>
            <span class="tag tag-neutral" id="tr-step-badge"></span>
          </div>
          <p class="small mt-8" id="tr-step-desc"></p>
        </div>
        <div class="inset-panel">
          <strong>Wire and memory snapshot</strong>
          <div id="tr-wire"></div>
        </div>
      </div>

      <details class="hood">
        <summary>Under the hood: wire protocol, build hashes, and Universal Tracker</summary>
        <div class="hood-body">
          <div class="grid-2">
            <div>
              <h4>Session and reconnect safety</h4>
              <p><code>ap_in.txt</code> starts with <code>seed &lt;seed&gt;:&lt;team&gt;:&lt;slot&gt;</code>. If the file shrinks or the first line changes, <code>bridge.readNew()</code> resets its byte offset to 0; items are deduplicated by AP <code>index</code> so reconnects never double-grant.</p>
              <p><code>ap_out.txt</code> is tracked by both size and its header through the first <code>seed</code> line (<code>out_file_head</code>), preventing skipped checks if a new session's file quickly outgrows the old offset.</p>
              <p><code>ap_alive.txt</code> is rewritten every 2 s by the client; the mod requires an age &le; 10 s before <strong>New Game (Archipelago)</strong> will launch.</p>
            </div>
            <div>
              <h4>Build hashes and Universal Tracker</h4>
              <p>Because versions bump only once per release, <code>bridge.build()</code> computes an FNV-1a hash (ignoring CR bytes) over all Lua scripts, and <code>tools/build_apworld.py</code> stamps a build hash onto the apworld. Client slot data logs warnings on mismatch and enforces <code>MOD_PROTOCOL</code>.</p>
              <p>Universal Tracker sets <code>ut_can_gen_without_yaml = True</code> and re-runs <code>FFResonanceWorld</code> using <code>fill_slot_data()</code> and <code>take_slot_data()</code>, reproducing rolled starting party members, starting continent, and clamped final-boss seal counts.</p>
            </div>
          </div>
        </div>
      </details>
    </div>
  </section>

  <section id="sec-prog" data-searchable="progression item placement open world story 8000 goals options pool estimator">
    <h2>Progression, goals, and item placement</h2>
    <p class="lead">
      <strong>New Game (Archipelago)</strong> skips the story to <code>story = 8000</code>, unlocks system menus via event flags, marks all 56 Active Time Chats played, and places you on your chosen starting continent. Toggle YAML options below to inspect how locations and items scale.
    </p>

    <div class="workbench">
      <h3>Interactive seed pool and location estimator</h3>
      <div class="grid-4 mt-8" id="pool-controls"></div>
      <div class="summary-strip" id="pool-summary"></div>
      <div class="grid-2 mt-16">
        <div>
          <h4>Active location breakdown</h4>
          <table>
            <thead><tr><th>Category</th><th>Locations</th><th>Default rule</th></tr></thead>
            <tbody id="pool-loc-table"></tbody>
          </table>
        </div>
        <div>
          <h4>How <code>create_all_items</code> builds the pool</h4>
          <ol class="small" style="padding-left:18px; margin:6px 0;" id="pool-steps"></ol>
          <div class="flex-wrap mt-8">
            <span class="tag tag-prog">Progression</span>
            <span class="tag tag-useful">Useful (Equipment / Espers)</span>
            <span class="tag tag-filler">Filler (Consumables / Gil)</span>
            <span class="tag tag-gold">Precollected</span>
          </div>
        </div>
      </div>

      <details class="hood">
        <summary>Under the hood: open-world flags and two goal paths</summary>
        <div class="hood-body">
          <p><strong>Required UI and mechanic flags:</strong> 14 Equipment, 16 World Map, 18 Recovery, 19 Party, 24 Visions, 25 Staggering, 26 Main Menu, 28 Summoning, 34 Fast Travel, plus tutorial-seen flags 1160 to 1199 and 1217 to 1229.</p>
          <p><strong>Goals:</strong> <code>final_boss</code> seals the top of the Crystal Tower until the party meets <code>final_boss_characters</code>, <code>final_boss_visions</code>, and <code>final_boss_fragments</code>, then triggers victory on beating Rain vs Sol (<code>won 9056</code>, or ending story <code>9000</code>). <code>tablet_shards</code> counts shards received from the AP server directly so spending them at Oblivion Palace never loses progress.</p>
        </div>
      </details>
    </div>

    <div class="workbench mt-16">
      <div class="row-between">
        <h3>Live options reference (from <code>options.py</code>)</h3>
        <div class="flex-wrap">
          <select id="opt-group-filter" aria-label="Filter option group"></select>
          <input id="opt-search" type="text" placeholder="Filter options..." aria-label="Filter options by name or description">
        </div>
      </div>
      <div class="scroll-list mt-12">
        <table>
          <thead><tr><th>Option</th><th>Group</th><th>Type</th><th>Default / range</th><th>Description</th></tr></thead>
          <tbody id="opt-table"></tbody>
        </table>
      </div>
    </div>
  </section>

  <section id="sec-logic" data-searchable="logic continents airship chocobo ferry bridge boss_logic capabilities awakening magicite">
    <h2>World and boss logic explorer</h2>
    <p class="lead">
      Continent Unlocks gate airship landings, ferry ports, and the two land bridges. Boss logic in <code>boss_logic.py</code> then checks party size, a Vision per party member, continents in reach, awakening level (2 copies per Magicite tier), and whether any party member, awake Vision, or open shop covers each boss's weaknesses and mechanics.
    </p>

    <div class="grid-2">
      <div class="workbench">
        <h3>Progression inventory and world state</h3>
        <div class="grid-2">
          <label class="ctrl">
            <span>Starting continent</span>
            <select id="lg-start-cont"></select>
          </label>
          <label class="ctrl">
            <span>Goal mode / final boss needs</span>
            <select id="lg-goal">
              <option value="final_boss">final_boss (default)</option>
              <option value="tablet_shards">tablet_shards</option>
            </select>
          </label>
        </div>
        <div class="flex-wrap mt-8">
          <label class="chk"><input type="checkbox" id="lg-start-air"><span>Start with Airship</span></label>
          <label class="chk"><input type="checkbox" id="lg-has-air"><span>Has Airship item</span></label>
          <label class="chk"><input type="checkbox" id="lg-has-chocobo" checked><span>Has Chocobo</span></label>
        </div>

        <h4>Continent unlocks</h4>
        <div class="flex-wrap" id="lg-continents"></div>

        <h4>Party members (<span id="lg-party-count" class="mono">0</span>/8)</h4>
        <div class="flex-wrap" id="lg-party"></div>

        <h4>Magicite and Vision awakening</h4>
        <div class="grid-3">
          <label class="ctrl"><span>Shards: <strong id="lg-m0-v">0</strong></span><input id="lg-m0" type="range" min="0" max="6" value="2"></label>
          <label class="ctrl"><span>Magicite: <strong id="lg-m1-v">0</strong></span><input id="lg-m1" type="range" min="0" max="6" value="2"></label>
          <label class="ctrl"><span>Crysts: <strong id="lg-m2-v">0</strong></span><input id="lg-m2" type="range" min="0" max="6" value="0"></label>
        </div>
        <div class="mt-8 small">Effective Awakening Level: <strong id="lg-awk-badge" class="tag tag-neutral">Awk 0</strong> (requires 2 copies of each tier up to N)</div>

        <div class="row-between mt-12">
          <h4 style="margin:0;">Visions (<span id="lg-vis-count" class="mono">0</span>/26)</h4>
          <div class="flex-wrap">
            <button type="button" class="btn-chip" id="lg-vis-none">None</button>
            <button type="button" class="btn-chip" id="lg-vis-starters">Starters</button>
            <button type="button" class="btn-chip" id="lg-vis-all">All 26</button>
          </div>
        </div>
        <div class="flex-wrap mt-8" id="lg-visions" style="max-height:135px; overflow-y:auto;"></div>

        <div class="grid-3 mt-12">
          <label class="ctrl"><span>Radars (0 to 3): <strong id="lg-radars-v">0</strong></span><input id="lg-radars" type="range" min="0" max="3" value="0"></label>
          <label class="ctrl"><span>Shards (0 to 99): <strong id="lg-shards-v">0</strong></span><input id="lg-shards" type="range" min="0" max="99" value="0"></label>
          <label class="ctrl"><span>Fragments (0 to 72): <strong id="lg-frags-v">0</strong></span><input id="lg-frags" type="range" min="0" max="72" value="0"></label>
        </div>
        <div class="flex-wrap mt-8" id="lg-keys"></div>
      </div>

      <div class="workbench">
        <div class="row-between">
          <h3>Interactive world map (<code>continents.tsv</code>)</h3>
          <span class="small muted" id="lg-reach-summary"></span>
        </div>
        <div class="map-legend">
          <span class="map-swatch"><i style="background:var(--map-reach-fill); border-color:var(--map-reach-stroke);"></i>Reachable</span>
          <span class="map-swatch"><i style="background:var(--map-unlock-fill); border-color:var(--map-unlock-stroke);"></i>Unlocked (route locked)</span>
          <span class="map-swatch"><i style="background:var(--map-lock-fill); border-color:var(--map-lock-stroke);"></i>Locked</span>
          <span>Select a continent to inspect locations.</span>
        </div>
        <div class="svg-wrap">
          <svg id="world-map-svg" viewBox="-25000 -24500 51000 50000" width="100%" style="max-height:320px;" role="img" aria-label="Interactive world continent map"></svg>
        </div>
        <div class="inset-panel mt-12" id="lg-continent-detail"></div>
        <div class="inset-panel mt-8" id="lg-goal-status"></div>
      </div>
    </div>

    <div class="workbench mt-16">
      <div class="row-between">
        <h3>Boss logic evaluator (<span id="lg-boss-summary" class="mono"></span>)</h3>
        <div class="flex-wrap">
          <select id="lg-boss-tier" aria-label="Filter boss tier">
            <option value="ALL">All Tiers</option>
            <option value="A">Tier A</option>
            <option value="B">Tier B</option>
            <option value="C">Tier C</option>
            <option value="D">Tier D</option>
          </select>
          <select id="lg-boss-status" aria-label="Filter boss logic status">
            <option value="ALL">All Status</option>
            <option value="OPEN">In Logic</option>
            <option value="LOCKED">Blocked</option>
          </select>
          <input id="lg-boss-search" type="text" placeholder="Filter boss or area..." aria-label="Filter boss or area">
        </div>
      </div>
      <div class="grid-2 mt-12">
        <div class="scroll-list" id="lg-boss-list"></div>
        <div class="inset-panel" id="lg-boss-detail"></div>
      </div>
    </div>
  </section>

  <section id="sec-collab" data-searchable="collaborator tests lupa fake_ap probe console crashstack ue4ss gotchas">
    <h2>Collaborator toolkit and UE4SS gotchas</h2>
    <p class="lead">
      Practical workflows for developing, testing, and debugging without corrupting live saves or triggering UE 5.6 crashes.
    </p>

    <div class="grid-2">
      <div class="workbench">
        <h3>Local dev and test workflow</h3>
        <pre><code># Run full suite (Lua via .venv-tests lupa, tools, C# dump build, AP client/world)
python tests/run_all.py

# Test the mod standalone without a full AP server
python tools/fake_ap.py

# Regenerate data.py + field_items.lua after TSV changes
python tools/gen_apworld_data.py

# Package release zip + .apworld + template YAML
python tools/package_release.py

# Decode a player's UEMinidump.dmp or CrashContext.runtime-xml
python tools/crashstack.py &lt;crash_folder_or_dmp&gt;</code></pre>
      </div>
      <div class="workbench">
        <h3>Essential in-game console probes</h3>
        <table>
          <thead><tr><th>Command</th><th>What it inspects</th></tr></thead>
          <tbody>
            <tr><td><code>ffrap_status</code></td><td>Live mod view: session, save link, applied items, locks</td></tr>
            <tr><td><code>ffrap_snapshot [name]</code></td><td>Dumps full save fields for <code>tools/snapdiff.py</code></td></tr>
            <tr><td><code>ffrap_inspect &lt;class|path&gt;</code></td><td>Logs all live UObject properties and UFunctions</td></tr>
            <tr><td><code>ffrap_layout &lt;text&gt;</code></td><td>Prints widget hierarchy around matching screen text</td></tr>
            <tr><td><code>ffrap_scale show &lt;id|name&gt;</code></td><td>Shows active rescale vs vanilla values per unit row</td></tr>
            <tr><td><code>ffrap_noland here|show</code></td><td>Inspects or draws outlines of airship no-landing boxes</td></tr>
            <tr><td><code>ffrap_perf</code></td><td>Reports per-tick and per-subsystem execution times</td></tr>
          </tbody>
        </table>
      </div>
    </div>

    <div class="workbench mt-16">
      <div class="row-between">
        <h3>UE4SS and engine field guide (lessons learned)</h3>
        <div class="flex-wrap" id="gotcha-filters"></div>
      </div>
      <div class="grid-2 mt-12" id="gotcha-list"></div>
    </div>
  </section>

  <section id="sec-quiz" data-searchable="quiz mastery self check test understanding">
    <h2>Self-check mastery quiz</h2>
    <p class="lead">
      Check your grasp of each subsystem before onboarding collaborators. Progress is stored locally in your browser.
    </p>
    <div class="workbench">
      <div class="row-between">
        <div class="flex-wrap" id="quiz-topic-filters"></div>
        <div class="flex-wrap">
          <span class="tag tag-ok" id="quiz-score-pill">Score: 0 / 18</span>
          <button id="quiz-reset" type="button">Reset progress</button>
        </div>
      </div>
      <div class="grid-2 mt-12" id="quiz-cards"></div>
    </div>
  </section>
</main>

<script id="explorer-data" type="application/json">__EXPLORER_DATA__</script>
<script>
(() => {
  const DATA = JSON.parse(document.getElementById("explorer-data").textContent);

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  const themeBtn = $("#theme-toggle");
  const savedTheme = localStorage.getItem("ffrap_theme") || "light";
  document.documentElement.setAttribute("data-theme", savedTheme);
  themeBtn.textContent = savedTheme === "dark" ? "Light mode" : "Dark mode";
  themeBtn.addEventListener("click", () => {
    const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("ffrap_theme", next);
    themeBtn.textContent = next === "dark" ? "Light mode" : "Dark mode";
  });
  $("#menu-toggle").addEventListener("click", () => $("#sidebar").classList.toggle("open"));
  $$("#nav-links a").forEach((a) => a.addEventListener("click", () => $("#sidebar").classList.remove("open")));

  $("#version-line").innerHTML = `<span>World <strong>v${esc(DATA.meta.world_version)}</strong></span><span>Mod <strong>v${esc(DATA.meta.mod_version)}</strong></span><span>Protocol <strong>${DATA.meta.protocol}</strong></span>`;
  const c = DATA.ap.counts;
  $("#hero-metrics").innerHTML = [
    [c.total_possible_locations, "Max shuffled locations"],
    [c.items_total, "Archipelago items"],
    [c.bosses, "Boss fights (+ fragments)"],
    [c.shops, "Shopsanity slots"],
  ].map(([v, l]) => `<div class="manifest-cell"><div class="manifest-val">${v}</div><div class="manifest-lbl">${esc(l)}</div></div>`).join("");

  const sections = $$("main section");
  const navLinks = $$("#nav-links a");
  const io = new IntersectionObserver((entries) => {
    entries.forEach((e) => {
      if (e.isIntersecting) {
        navLinks.forEach((a) => a.classList.toggle("active", a.getAttribute("href") === "#" + e.target.id));
      }
    });
  }, { rootMargin: "-20% 0px -65% 0px" });
  sections.forEach((s) => io.observe(s));

  $("#topic-search").addEventListener("input", (e) => {
    const q = e.target.value.trim().toLowerCase();
    sections.forEach((s) => {
      const hit = !q || s.textContent.toLowerCase().includes(q) || (s.dataset.searchable || "").toLowerCase().includes(q);
      s.classList.toggle("search-hidden", !hit);
    });
  });

  const ARCH_NODES = {
    paks: { title: "1. Base UE 5.6 Pak Files (tools/dump_game)", body: "C# extractor built on CUE4Parse reads unencrypted Steam pak files using Mappings.usmap and the Oodle DLL without launching the game. Writes ~110 MB of JSON tables, map actors, assets, and Blueprint bytecode into git-ignored dump/." },
    tsv: { title: "2. Normalized TSV Tables (tools/gen_from_dump.py)", body: "Turns raw Unreal JSON into clean, diffable tab-separated tables in data/game/*.tsv (items, units, maps, chests, field_items, transitions, gimmicks, shops, capabilities). Hand-curated data/*.tsv adds region tags, boss tiers, quests, and continent rectangles." },
    codegen: { title: "3. Code Generation (tools/gen_apworld_data.py)", body: "Reads data/*.tsv and data/game/*.tsv to emit apworld/ff_resonance/data.py (for Python) and FFRArchipelago/Scripts/field_items.lua, quests.lua, gifts.lua, shops.lua (for UE4SS Lua) so both halves share identical IDs and keys." },
    apworld: { title: "4. Archipelago World (apworld/ff_resonance/)", body: "Defines FFResonanceWorld, FFResonanceOptions, item classifications (items.py), continent/boss/quest rules (locations.py, boss_logic.py), and slot_data for Universal Tracker. Packaged into dist/ff_resonance.apworld." },
    client: { title: "5. Archipelago Client (apworld/ff_resonance/client.py)", body: "Connects to the AP server via WebSockets, embeds Universal Tracker when installed, polls the file bridge every 0.5 s, scouts all locations at connect without creating hints, and manages /bind, /resync, and goal completion." },
    bridge: { title: "6. File Bridge (ap_in.txt, ap_out.txt, ap_alive.txt)", body: "Append-only UTF-8 TSV logs in the mod directory. client.py writes items, config flags, and Base64 scout payloads to ap_in.txt plus a 2 s heartbeat to ap_alive.txt; the mod appends checks, story updates, and victory lines to ap_out.txt." },
    lua: { title: "7. UE4SS Mod (FFRArchipelago/Scripts/)", body: "main.lua drives the 500 ms tick and 100 ms fastTick loops, item queue, chest/shiny reach checks, UI injection, scaling, and save-lineage linking. bridge.lua handles file offsets and FNV-1a script build hashing." },
    ue5: { title: "8. Game Engine (game.lua and /Script/mucha)", body: "game.lua isolates every Unreal call, DataTable patch, Blueprint hook, and UObject path lookup. Updating the mod after a game patch means fixing only game.lua." },
  };
  const showArch = (key) => {
    const info = ARCH_NODES[key];
    $("#arch-detail").innerHTML = `<strong>${esc(info.title)}</strong><p class="small mt-8" style="margin-bottom:0;">${esc(info.body)}</p>`;
    $$(".arch-node rect").forEach((r) => r.setAttribute("stroke-width", r.parentElement.dataset.node === key ? "2.8" : "1.4"));
  };
  $$(".arch-node").forEach((g) => {
    g.addEventListener("click", () => showArch(g.dataset.node));
    g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); showArch(g.dataset.node); } });
  });
  showArch("lua");

  const catRows = Object.entries(c.items_by_category).sort((a, b) => b[1] - a[1]).map(([k, v]) => `<tr><td>${esc(k)}</td><td class="mono">${v}</td></tr>`).join("");
  const locRows = [
    ["Chests (placed)", c.chests], ["World-map shinies", c.shinies], ["Tablet Shard shinies", c.tablet_shinies],
    ["Sanctum crystals", c.crystals], ["Bosses", c.bosses], ["Crystal Fragments", c.fragments],
    ["Side quests (+2nd rewards)", c.side_quests], ["NPC gifts", c.gifts], ["Radar treasures (+1 part chest)", c.radar + c.radar_part_chests],
    ["Aileen's Forge", c.forge], ["Merchant ships", c.ships], ["Arena battles", c.arena_battles], ["Shopsanity slots", c.shops],
  ].map(([k, v]) => `<tr><td>${esc(k)}</td><td class="mono">${v}</td></tr>`).join("");
  $("#arch-counts-tables").innerHTML = `
    <div><h4>Items by category (${c.items_total} total)</h4><table><tbody>${catRows}</tbody></table></div>
    <div><h4>Location pools (${c.total_possible_locations} max)</h4><table><tbody>${locRows}</tbody></table></div>
  `;

  const tMeta = DATA.meta.ticks;
  $("#lua-cadence-badges").innerHTML = `
    <span class="tag tag-neutral">fastTick: ${tMeta.fast_ms} ms</span>
    <span class="tag tag-neutral">tick: ${tMeta.tick_ms} ms</span>
    <span class="tag tag-neutral">settle: ${tMeta.settle_ticks} ticks</span>
    <span class="tag tag-neutral">grants/tick: ${tMeta.max_grants_per_tick}</span>
  `;
  const LOOP_ITEMS = [
    { id: "fast_popup", label: "Popup & scout scan", loop: `fastTick (${tMeta.fast_ms} ms)`, why: "Detects newly opened chest/gift/quest dialog boxes within 0.1 s and renders bold AP-colored TextBlocks before the user dismisses the pop-up." },
    { id: "fast_shop", label: "Shopsanity UI", loop: `fastTick (${tMeta.fast_ms} ms)`, why: "Patches visible shop slot labels and tooltips on the open shop screen so stand-in consumables display the multiworld item name and player." },
    { id: "tick_inbox", label: "Bridge read & grant queue", loop: `tick (${tMeta.tick_ms} ms)`, why: `Reads newly appended ap_in.txt lines and grants up to ${tMeta.max_grants_per_tick} queued items per tick once the save settles (${tMeta.settle_ticks} ticks).` },
    { id: "tick_locks", label: "Locks & patches (alternating)", loop: `tick every ${tMeta.locks_every} (${tMeta.locks_every * tMeta.tick_ms} ms)`, why: "Alternating ticks (even vs odd) prevent frame stutters: even ticks sync continent no-landing boxes, ferry menus, and walking crossings; odd ticks apply DataTable patches and seed extras." },
    { id: "tick_scale", label: "Scaling & settings", loop: `tick every ${tMeta.status_every} (${tMeta.status_every * tMeta.tick_ms} ms)`, why: "Checks party average level and active party size on the field (never mid-battle) and rewrites DT_UnitParameter / DT_BattleGroup rows if levels or external mods changed them." },
  ];
  const renderLoopItem = (id) => {
    const it = LOOP_ITEMS.find((x) => x.id === id);
    $$("#lua-loop-buttons button").forEach((b) => b.classList.toggle("active", b.dataset.id === id));
    $("#lua-loop-detail").innerHTML = `<div class="row-between"><strong>${esc(it.label)}</strong><span class="tag tag-neutral">${esc(it.loop)}</span></div><p class="small mt-8" style="margin-bottom:0;">${esc(it.why)}</p>`;
  };
  $("#lua-loop-buttons").innerHTML = LOOP_ITEMS.map((x) => `<button type="button" class="btn-chip" data-id="${x.id}">${esc(x.label)}</button>`).join("");
  $$("#lua-loop-buttons button").forEach((b) => b.addEventListener("click", () => renderLoopItem(b.dataset.id)));
  renderLoopItem("fast_popup");

  // ---------------- SECTION 3: Scaling & Math Simulator ----------------
  const SC = DATA.scaling;
  const UNITS = DATA.sample_units;
  const DIFF_MULT = {
    normal: { hp: 1.0, brk: 1.0, agi: 1.0, dmgTaken: 1.0, dmgDealt: 1.0 },
    expert: { hp: 1.6, brk: 1.6, agi: 1.4, dmgTaken: 1.4, dmgDealt: 0.8 },
  };
  const SLIDER_META = [
    ["elevel", "Enemy Lv %"], ["ehp", "Enemy HP %"], ["eatk", "Enemy ATK/INT %"],
    ["blevel", "Boss Lv %"], ["bhp", "Boss HP %"], ["bpower", "Boss Power %"],
  ];

  $("#sc-unit").innerHTML = UNITS.map((u) => `<option value="${u.id}">${esc(u.name)} (${u.category}, Base Lv ${u.Level})</option>`).join("");
  $("#sc-custom-panel").innerHTML = SLIDER_META.map(([k, lbl]) => {
    const [mn, mx] = SC.setting_ranges[k];
    const def = SC.setting_defaults[k];
    return `<label class="ctrl"><span>${esc(lbl)}: <strong id="sc-sl-${k}-v" class="mono">${def}%</strong></span><input id="sc-sl-${k}" type="range" min="${mn}" max="${mx}" value="${def}"></label>`;
  }).join("");

  function curveRatio(stat, fromLv, toLv, curves) {
    const own = curves && curves[stat];
    const k = own || SC.enemy_curve[stat];
    if (!k) return 1;
    const top = (own && curves.top) ? curves.top : SC.curve_top;
    const f = Math.max(1, Math.min(fromLv, top));
    const t = Math.max(1, Math.min(toLv, top));
    let ratio = Math.pow(t / f, k[0]) * Math.exp(k[1] * (t - f));
    if (stat === "Defence" && ratio > 1) ratio = Math.pow(ratio, SC.defence_growth);
    return ratio;
  }

  function scaledLevel(ownLv, mode, a, b) {
    let lv = ownLv;
    if (mode === "fixed") lv = a;
    else if (mode === "clamp") lv = Math.min(Math.max(ownLv, a), b);
    return Math.max(1, Math.min(SC.max_level, Math.floor(lv)));
  }

  function levelBand(partyLv, range, at, above) {
    const c = Math.max(1, Math.floor(partyLv * (at || 100) / 100 + 0.5));
    return [c - range, c + (above !== undefined ? above : range), c];
  }

  function rampVal(pair, lv) {
    const R = SC.seed_ramp;
    const t = Math.min(1, Math.max(0, (lv - R.rampFrom) / (R.rampTo - R.rampFrom)));
    return Math.floor(pair[0] + (pair[1] - pair[0]) * t + 0.5);
  }

  function countedLevel(lv) {
    const R = SC.seed_ramp;
    return Math.min(lv, R.slowFrom + (lv - R.slowFrom) * R.slowRate);
  }

  // The party level a kind is scaled for: the first whose band centre is at the level cap.
  function heldLevel(at, lv, cap) {
    for (let n = 1; n <= lv; n++) {
      if (levelBand(countedLevel(n), 0, rampVal(at, n))[2] >= cap) return n;
    }
    return lv;
  }

  function scaledStats(orig, level, knobs, curves) {
    const order = ["MaxHitPoint", "MaxBreakPoint", "Attack", "Defence", "Intelligence", "Mind", "Agility", "Experience", "Money"];
    const knobMap = { MaxHitPoint: "hp", Attack: "attack", Intelligence: "magic" };
    const out = { Level: level };
    for (const k of order) {
      const v = orig[k] || 0;
      if (v > 0) {
        const knob = knobMap[k] ? (knobs[knobMap[k]] ?? 100) : 100;
        out[k] = Math.max(1, Math.floor(v * curveRatio(k, orig.Level, level, curves) * knob / 100 + 0.5));
      } else {
        out[k] = v;
      }
    }
    const divine = (orig.Divine || 0) * curveRatio("Mind", orig.Level, level, curves);
    out.Divine = Math.floor((out.Mind + divine) * (knobs.sanctity ?? 100) / 100 + 0.5) - out.Mind;
    return out;
  }

  function computeUnitScale(unit, cfg) {
    const R = SC.seed_ramp;
    const ePreset = SC.seed_scales[cfg.enemyPreset === "off" ? "1" : cfg.enemyPreset];
    const bPreset = SC.seed_scales[cfg.bossPreset === "off" ? "1" : cfg.bossPreset];
    const topPair = (pair, val) => [Math.min(Math.floor(val * pair[0] / pair[1] + 0.5), Math.max(pair[0], val)), val];
    const s = {
      at: cfg.custom ? topPair(ePreset.at, cfg.sliders.elevel) : ePreset.at,
      hp: cfg.custom ? topPair(ePreset.hp, cfg.sliders.ehp) : ePreset.hp,
      attack: cfg.custom ? topPair(ePreset.attack, cfg.sliders.eatk) : ePreset.attack,
      above: ePreset.above,
      bossAt: cfg.custom ? topPair(bPreset.bossAt, cfg.sliders.blevel) : bPreset.bossAt,
      bossHp: cfg.custom ? topPair(bPreset.bossHp, cfg.sliders.bhp) : bPreset.bossHp,
      bossPower: cfg.custom ? topPair(bPreset.bossPower, cfg.sliders.bpower) : bPreset.bossPower,
    };
    const lv = cfg.partyLv;
    const enemyLv = heldLevel(s.at, lv, cfg.levelCap), bossLv = heldLevel(s.bossAt, lv, cfg.levelCap);
    let at = rampVal(s.at, enemyLv), hp = rampVal(s.hp, enemyLv), attack = rampVal(s.attack, enemyLv);
    let bossAt = rampVal(s.bossAt, bossLv), bossHp = rampVal(s.bossHp, bossLv), bossPower = rampVal(s.bossPower, bossLv);
    const empty = Math.max(0, R.slots - cfg.partySize);
    const cut = (100 - R.emptySlotCut * empty) / 100;
    const enemyCut = (100 - R.enemyEmptySlotCut * empty) / 100;
    const counted = countedLevel(enemyLv), bossCounted = countedLevel(bossLv);
    const over = Math.max(0, counted - R.taperFrom), bossOver = Math.max(0, bossCounted - R.taperFrom);
    const enemyTaper = Math.max(R.hpFloor, Math.exp(-R.hpTaper * over));
    const enemyAttackTaper = Math.max(R.attackFloor, Math.exp(-R.attackTaper * over));
    const bossTaper = Math.max(R.bossHpFloor, Math.exp(-R.bossHpTaper * bossOver));
    const bossPowerTaper = Math.max(R.bossPowerFloor, Math.exp(-R.bossPowerTaper * bossOver));
    hp = Math.floor(hp * enemyCut * enemyTaper + 0.5);
    attack = Math.floor(attack * enemyCut * enemyAttackTaper + 0.5);
    bossHp = Math.floor(bossHp * cut * bossTaper + 0.5);
    bossPower = Math.floor(bossPower * cut * bossPowerTaper + 0.5);

    const capped = ([lo, hi, mid]) => [lo, hi, mid].map((v, i) => Math.min(v, cfg.levelCap - (i === 0 ? mid - lo : 0)));
    const [a, b, cCenter] = capped(levelBand(counted, R.below, at, Math.min(s.above, Math.floor(counted / R.abovePer))));
    const [ba, bb, bc] = capped(levelBand(bossCounted, R.bossRange, bossAt, Math.min(R.bossRange, Math.floor(bossCounted / R.abovePer))));
    const [, , even] = levelBand(counted, 0, 100);
    const [, , bossEven] = levelBand(bossCounted, 0, 100);
    const mrpLift = Math.max(0, even - cCenter);
    const bossMrpLift = Math.max(0, bossEven - bc);

    const isBoss = unit.category === "Boss";
    const isOff = isBoss ? cfg.bossPreset === "off" : cfg.enemyPreset === "off";
    const bandA = isBoss ? ba : a;
    const bandB = isBoss ? bb : b;
    const knobs = isBoss
      ? { hp: bossHp, attack: bossPower, magic: bossPower, sanctity: bossPower, mrpLift: bossMrpLift }
      : { hp, attack, magic: attack, mrpLift };

    let want = { ...unit };
    let targetLv = unit.Level;
    let mrpRatio = 1;
    if (!isOff) {
      const base = { ...unit };
      if (isBoss && !unit.arena && base.Experience === 0) {
        base.Experience = Math.floor(SC.boss_exp * curveRatio("Experience", SC.boss_exp_level, unit.Level) + 0.5);
      }
      targetLv = scaledLevel(unit.Level, "clamp", bandA, bandB);
      want = scaledStats(base, targetLv, knobs, isBoss ? SC.boss_curve : null);
      if (unit.arena) {
        const steep = scaledStats(base, targetLv, knobs, SC.arena_curve);
        want.MaxHitPoint = Math.min(want.MaxHitPoint, steep.MaxHitPoint);
      }
      const mrpLv = knobs.mrpLift > 0 ? scaledLevel(unit.Level, "clamp", bandA + knobs.mrpLift, bandB + knobs.mrpLift) : targetLv;
      mrpRatio = curveRatio("BattleMRP", unit.Level, mrpLv);
    }

    const dm = DIFF_MULT[cfg.diff];
    const eff = {
      ...want,
      MaxHitPoint: Math.floor(want.MaxHitPoint * dm.hp + 0.5),
      MaxBreakPoint: Math.floor(want.MaxBreakPoint * dm.brk + 0.5),
      Agility: Math.floor(want.Agility * dm.agi + 0.5),
    };
    return {
      want, eff, isBoss, isOff, counted: countedLevel(lv), heldLv: isBoss ? bossLv : enemyLv, over, enemyTaper, enemyAttackTaper, bossTaper, bossPowerTaper, cut, enemyCut, empty,
      a, b, cCenter, ba, bb, bc, even: isBoss ? bossEven : even, mrpLift, bossMrpLift, at, hp, attack, bossAt, bossHp, bossPower, mrpRatio,
      t: Math.min(1, Math.max(0, (lv - R.rampFrom) / (R.rampTo - R.rampFrom))),
    };
  }

  function currentScaleCfg() {
    const sliders = {};
    for (const [k] of SLIDER_META) sliders[k] = Number($("#sc-sl-" + k).value);
    return {
      partyLv: Number($("#sc-lv").value),
      partySize: Number($("#sc-size").value),
      enemyPreset: $("#sc-enemy-preset").value,
      bossPreset: $("#sc-boss-preset").value,
      diff: $("#sc-diff").value,
      levelCap: Number($("#sc-cap").value),
      custom: $("#sc-custom").checked,
      sliders,
    };
  }

  function renderScaling() {
    const cfg = currentScaleCfg();
    $("#sc-lv-val").textContent = cfg.partyLv;
    $("#sc-size-val").textContent = cfg.partySize;
    $("#sc-cap-val").textContent = cfg.levelCap;
    $("#sc-custom-panel").style.display = cfg.custom ? "grid" : "none";
    for (const [k] of SLIDER_META) $("#sc-sl-" + k + "-v").textContent = cfg.sliders[k] + "%";

    const unit = UNITS.find((u) => u.id === Number($("#sc-unit").value)) || UNITS[0];
    const r = computeUnitScale(unit, cfg);

    $("#sc-steps").innerHTML = [
      `1. Ramp <code>t</code> (Lv ${SC.seed_ramp.rampFrom}->${SC.seed_ramp.rampTo}): <strong class="mono">${r.t.toFixed(2)}</strong> -> enemy <code>${r.at}%</code> lv, boss <code>${r.bossAt}%</code> lv`,
      `2. Late slowdown (&gt; ${SC.seed_ramp.slowFrom} @ ${SC.seed_ramp.slowRate}): counted Lv = <strong class="mono">${r.counted.toFixed(2)}</strong> (MRP baseline Lv <strong class="mono">${r.even}</strong>)`,
      `3. Late taper (&gt; ${SC.seed_ramp.taperFrom}): enemy HP x<strong class="mono">${r.enemyTaper.toFixed(3)}</strong> / ATK x<strong class="mono">${r.enemyAttackTaper.toFixed(3)}</strong>, boss HP x<strong class="mono">${r.bossTaper.toFixed(3)}</strong> / PWR x<strong class="mono">${r.bossPowerTaper.toFixed(3)}</strong>`,
      `4. Empty-slot cut (${r.empty} empty): bosses x<strong class="mono">${r.cut.toFixed(2)}</strong> (${SC.seed_ramp.emptySlotCut}% each) -> HP <code>${r.bossHp}%</code>, ATK/INT <code>${r.bossPower}%</code>; enemies x<strong class="mono">${r.enemyCut.toFixed(2)}</strong> (${SC.seed_ramp.enemyEmptySlotCut}% each) -> HP <code>${r.hp}%</code>, ATK/INT <code>${r.attack}%</code>`,
      `5. Clamped band: enemies <strong class="mono">[${Math.max(1, r.a)}..${r.b}]</strong> (center ${r.cCenter}), bosses <strong class="mono">[${Math.max(1, r.ba)}..${r.bb}]</strong> (center ${r.bc})${r.heldLv < cfg.partyLv ? `, held at the level cap since party Lv <strong class="mono">${r.heldLv}</strong>` : ""}`,
      `6. Unit clamp: ${esc(unit.name)} Lv <strong class="mono">${unit.Level} -&gt; ${r.want.Level}</strong> (${r.isOff ? "scaling OFF" : unit.arena ? "min(BOSS_CURVE, ARENA_CURVE)" : r.isBoss ? "BOSS_CURVE HP" : "ENEMY_CURVE"})`,
      `7. Battle MRP multiplier: <strong class="mono">x${r.mrpRatio.toFixed(2)}</strong> (${r.isBoss ? `boss mrpLift +${r.bossMrpLift}` : `enemy mrpLift +${r.mrpLift}`})`,
    ].map((x) => `<div style="margin-bottom:5px;">${x}</div>`).join("");

    $("#sc-eff-hdr").textContent = cfg.diff === "expert" ? "In-Battle (Expert)" : "In-Battle (Normal)";
    const statRows = [
      ["Level", "Level"], ["MaxHitPoint", "HP"], ["MaxBreakPoint", "Break"], ["Attack", "Attack"],
      ["Defence", "Defence"], ["Intelligence", "Intelligence"], ["Mind", "Mind"], ["Sanctity", "Sanctity"], ["Agility", "Agility"],
      ["Experience", "EXP"], ["Money", "Gil"],
    ];
    const stat = (row, k) => k === "Sanctity" ? row.Mind + (row.Divine || 0) : row[k];
    $("#sc-table").innerHTML = statRows.map(([k, lbl]) => {
      const base = stat(unit, k), mod = stat(r.want, k), eff = stat(r.eff, k);
      const ratio = base > 0 ? (mod / base).toFixed(2) + "x" : "-";
      return `<tr><td>${lbl}</td><td class="mono">${base.toLocaleString()}</td><td class="mono"><strong>${mod.toLocaleString()}</strong></td><td class="mono">${eff.toLocaleString()}</td><td class="mono muted">${ratio}</td></tr>`;
    }).join("") + `<tr><td>Battle MRP</td><td class="mono">1.00x</td><td class="mono"><strong>${r.mrpRatio.toFixed(2)}x</strong></td><td class="mono">${(r.mrpRatio * (cfg.diff === "expert" ? 1.5 : 1)).toFixed(2)}x</td><td class="mono muted">DT_BattleGroup</td></tr>`;

    $("#sc-log-line").textContent = `scale: party level ${cfg.partyLv}, counted as ${r.counted}, enemies ${cfg.enemyPreset === "off" ? "off" : `${Math.max(1, r.a)}..${r.b} HP ${r.hp}% ATK ${r.attack}%`}; bosses ${cfg.bossPreset === "off" ? "off" : `${Math.max(1, r.ba)}..${r.bb} HP ${r.bossHp}% PWR ${r.bossPower}%`} (${cfg.partySize} in party)`;

    // SVG Chart across party levels 1..80
    const pts = [];
    for (let p = 1; p <= 80; p += 2) {
      const res = computeUnitScale(unit, { ...cfg, partyLv: p });
      pts.push({ p, hp: res.want.MaxHitPoint, effHp: res.eff.MaxHitPoint, atk: res.want.Attack });
    }
    const maxHp = Math.max(unit.MaxHitPoint, ...pts.map((x) => Math.max(x.hp, x.effHp)), 10);
    const maxAtk = Math.max(unit.Attack, ...pts.map((x) => x.atk), 10);
    const W = 460, H = 280, padL = 56, padR = 48, padT = 18, padB = 32;
    const xOf = (p) => padL + ((p - 1) / 79) * (W - padL - padR);
    const yHp = (v) => H - padB - (v / maxHp) * (H - padT - padB);
    const yAtk = (v) => H - padB - (v / maxAtk) * (H - padT - padB);
    const poly = (fn) => pts.map((pt, i) => `${i === 0 ? "M" : "L"}${xOf(pt.p).toFixed(1)},${fn(pt).toFixed(1)}`).join(" ");
    const curX = xOf(Math.min(80, cfg.partyLv)).toFixed(1);

    $("#sc-chart").innerHTML = `
      <line x1="${padL}" y1="${padT}" x2="${padL}" y2="${H - padB}" stroke="var(--border-strong)"/>
      <line x1="${padL}" y1="${H - padB}" x2="${W - padR}" y2="${H - padB}" stroke="var(--border-strong)"/>
      <line x1="${curX}" y1="${padT}" x2="${curX}" y2="${H - padB}" stroke="var(--brass)" stroke-width="1.5" stroke-dasharray="4 3"/>
      <line x1="${padL}" y1="${yHp(unit.MaxHitPoint).toFixed(1)}" x2="${W - padR}" y2="${yHp(unit.MaxHitPoint).toFixed(1)}" stroke="var(--accent)" stroke-opacity="0.45" stroke-dasharray="5 4"/>
      <path d="${poly((pt) => yHp(pt.hp))}" fill="none" stroke="var(--accent)" stroke-width="2.5"/>
      ${cfg.diff === "expert" ? `<path d="${poly((pt) => yHp(pt.effHp))}" fill="none" stroke="var(--bad)" stroke-width="2" stroke-dasharray="2 3"/>` : ""}
      <path d="${poly((pt) => yAtk(pt.atk))}" fill="none" stroke="var(--ap-prog)" stroke-width="2.2"/>
      <text x="${padL - 4}" y="${padT + 8}" text-anchor="end" fill="var(--accent)" font-size="10">${maxHp.toLocaleString()}</text>
      <text x="${padL - 4}" y="${H - padB}" text-anchor="end" fill="var(--muted)" font-size="10">0</text>
      <text x="${W - padR + 4}" y="${padT + 8}" fill="var(--ap-prog)" font-size="10">${maxAtk.toLocaleString()}</text>
      <text x="${(padL + W - padR) / 2}" y="${H - 6}" text-anchor="middle" fill="var(--muted)" font-size="10">Party Level (HP left axis | ATK right axis)</text>
      <text x="${padL + 6}" y="${padT + 10}" fill="var(--accent)" font-size="10">HP</text>
      <text x="${padL + 28}" y="${padT + 10}" fill="var(--ap-prog)" font-size="10">ATK</text>
    `;
  }

  ["#sc-lv", "#sc-size", "#sc-unit", "#sc-enemy-preset", "#sc-boss-preset", "#sc-diff", "#sc-cap", "#sc-custom"].forEach((s) => $(s).addEventListener("input", renderScaling));
  SLIDER_META.forEach(([k]) => $("#sc-sl-" + k).addEventListener("input", renderScaling));
  $("#sc-sync-sliders").addEventListener("click", () => {
    const e = SC.seed_scales[$("#sc-enemy-preset").value === "off" ? "1" : $("#sc-enemy-preset").value];
    const b = SC.seed_scales[$("#sc-boss-preset").value === "off" ? "1" : $("#sc-boss-preset").value];
    $("#sc-sl-elevel").value = e.at[1]; $("#sc-sl-ehp").value = e.hp[1]; $("#sc-sl-eatk").value = e.attack[1];
    $("#sc-sl-blevel").value = b.bossAt[1]; $("#sc-sl-bhp").value = b.bossHp[1]; $("#sc-sl-bpower").value = b.bossPower[1];
    renderScaling();
  });
  $("#sc-raw-curves").innerHTML = `<pre><code>ENEMY_CURVE: ${esc(JSON.stringify(SC.enemy_curve))}\nBOSS_CURVE: ${esc(JSON.stringify(SC.boss_curve))}\nARENA_CURVE: ${esc(JSON.stringify(SC.arena_curve))}</code></pre>`;
  renderScaling();

  // ---------------- SECTION 4: AP Bridge & Event Tracer ----------------
  const STAGES = ["AP Server", "client.py", "File Bridge", "main.lua / bridge.lua", "UE 5.6 Engine"];
  const SCENARIOS = [
    {
      id: "recv", label: "Receive Item",
      steps: [
        { stage: 0, badge: "WebSocket", title: "Server sends ReceivedItems packet", desc: "Another player opens a chest holding your Fina party member or Vision. The AP server appends it to your slot's item stream.", wire: ["ReceivedItems { index: 14, item: 800001003, player: 2, flags: 1 }"] },
        { stage: 1, badge: "client.py", title: "Client formats tab-separated item line", desc: "write_new_items() maps AP item ID 800001003 via data.py to kind=unit, game_id=1003, flags=1 (progression), and appends it to ap_in.txt.", wire: ["ap_in.txt  <-  item\t14\tunit\t1003\t1\tFina from Alice\t1\tFina"] },
        { stage: 2, badge: "File I/O", title: "bridge.lua detects new newline-terminated record", desc: "At the next 500 ms tick, bridge.readNew() compares file size and first seed line, seeks to B.offset, and reads complete lines only.", wire: ["B.offset += bytes_read", "parsed: [item, 14, unit, 1003, 1, 'Fina from Alice', 1, 'Fina']"] },
        { stage: 3, badge: "main.lua", title: "Save-lineage check & queued grant", desc: "Once state.inGameTicks > SETTLE_TICKS and sessionSave() confirms the loaded save belongs to this seed, main.lua grants up to 5 items/tick and records index 14.", wire: ["ap_state.txt  <-  applied=15", "ap_out.txt    <-  applied\t14"] },
        { stage: 4, badge: "/Script/mucha", title: "Engine call grants unit + HUD feed toast", desc: "game.lua calls CPP_VM_Party:AddUnit(1003) (or sets JoinStatus 0 if 4-slot party is full, scaled to party average level) and pushes bold purple text to the HUD feed.", wire: ["CPP_VM_Party:AddUnit(1003)", "HUD Feed: Received Fina from Alice"] },
      ],
    },
    {
      id: "chest", label: "Open Chest + Scout",
      steps: [
        { stage: 1, badge: "Connect", title: "Client pre-scouts all slot locations", desc: "On Connected, client.py sends LocationScouts (create_as_hint=0) and Base64-encodes every location's reward into ap_in.txt.", wire: ["ap_in.txt  <-  scout\t" + btoa("chest:2000:0\tAirship\tBob\t1\t0")] },
        { stage: 4, badge: "/Script/mucha", title: "Player opens chest within PLACE.reach", desc: "The mod previously blanked the chest table row to a Potion stand-in. fastTick (100 ms) sees WBP_DialogBox_C appear while the player stands within reach of chest:2000:0.", wire: ["SaveOpenRows[2000][0] == true", "distance(player, box) <= PLACE.reach"] },
        { stage: 3, badge: "main.lua", title: "Pop-up color rewrite + check emitted", desc: "bridge.decodeBase64 decodes the scout payload, writes bold purple TextBlocks for 'Airship for Bob' into the dialog box, and appends check to ap_out.txt.", wire: ["decoded: chest:2000:0 | Airship | Bob | flags=1 | own=0", "ap_out.txt <- check\tchest:2000:0"] },
        { stage: 2, badge: "File I/O", title: "0.5 s client poll reads ap_out.txt", desc: "read_new_output() verifies out_file_head matches this session's seed line so stale checks from another seed are ignored.", wire: ["out_scope == session_key -> LOCATION_KEY_TO_ID['chest:2000:0'] = 1002000000"] },
        { stage: 0, badge: "WebSocket", title: "Server receives LocationChecks", desc: "Client transmits LocationChecks([1002000000]); server forwards Airship to Bob's slot and updates checks counter.", wire: ["LocationChecks { locations: [1002000000] }"] },
      ],
    },
    {
      id: "newgame", label: "New Game (AP)",
      steps: [
        { stage: 1, badge: "Heartbeat", title: "Client writes ap_alive.txt every 2 s", desc: "While connected, client.py refreshes ap_alive.txt with unix timestamp + session key and writes all cfg lines (openworld, party, continent, goal).", wire: ["ap_alive.txt <- 1796750000\tSeedName:0:1", "ap_in.txt    <- cfg\topenworld\t1 / cfg\tcontinent\tgrandshelt"] },
        { stage: 3, badge: "main.lua", title: "Title entry validates live client", desc: "Title menu shows 'New Game (Archipelago)'. If ap_alive.txt is > 10 s old, the label warns 'connect the client' and refuses to start.", wire: ["bridge.readAlive(now) -> age <= 10s -> OK"] },
        { stage: 4, badge: "/Script/mucha", title: "ExecuteEntry pre-hook redirects New Game", desc: "RegisterHook('/Script/mucha.CPP_VM_Title:ExecuteEntry') sets DT_InitGameSaveData NewGame party/flags and GameStartSettings.TransitionMapId to Crystal Tower or foot start.", wire: ["Story = 8000, UI flags 14..34 = ON, 56 Active Time Chats = Played"] },
        { stage: 3, badge: "main.lua", title: "Auto-save links save lineage", desc: "New save is stamped into ap_state.txt and ap_saves.txt (cards.lua), scaling initializes, and the welcome window opens.", wire: ["ap_saves.txt <- slot\tticks\tSeedName:0:1\tarchipelago.gg:38281\tSlot1"] },
        { stage: 0, badge: "WebSocket", title: "Starting Continent precollected", desc: "Server immediately sends starting continent unlock item (and starter Visions if shuffle_visions=0) through the normal item queue.", wire: ["ReceivedItems[0]: Grandshelt Unlock (flag 1420)"] },
      ],
    },
    {
      id: "resync", label: "/resync & /bind",
      steps: [
        { stage: 1, badge: "Command", title: "User runs /bind or /resync in client", desc: "/bind links a manually loaded save to the current session; /resync asks the mod to re-audit every location the save already cleared.", wire: ["ap_in.txt <- bind  (or)  sync"] },
        { stage: 2, badge: "File I/O", title: "Client resets ap_out.txt read cursor on /resync", desc: "Client sets out_offset = 0 and out_scope = None so re-emitted checks are re-sent cleanly to the AP server.", wire: ["ctx.out_offset = 0; ctx.out_scope = None"] },
        { stage: 3, badge: "main.lua", title: "Mod audits save flags, chests, bosses & quests", desc: "On sync, main.lua scans SaveOpenRows, field items, boss flags, crystal flags, quest counters, and gift flags against known locations.", wire: ["ap_out.txt <- check\tchest:...\ncheck\tboss:...\ncheck\tcrystal:..."] },
        { stage: 1, badge: "client.py", title: "Client forwards missing checks", desc: "Any location not yet in server checked_locations is sent in bulk via check_locations().", wire: ["check_locations(recovered_ids)"] },
        { stage: 0, badge: "WebSocket", title: "Multiworld state catches up", desc: "Offline or crashed-session pickups are synced safely with zero duplicate grants.", wire: ["RoomUpdate { checked_locations: [...] }"] },
      ],
    },
    {
      id: "goal", label: "Goal Completion",
      steps: [
        { stage: 3, badge: "Seal Check", title: "Crystal Tower seal thresholds tracked", desc: "In final_boss mode, client.py pushes cfg finalboss <have> <need>... whenever party, Vision, or Fragment counts change. Tower stays sealed until all three pass.", wire: ["ap_in.txt <- cfg\tfinalboss\t6\t6\t12\t12\t34\t34"] },
        { stage: 4, badge: "/Script/mucha", title: "Final battle won (Rain vs Sol, 9056)", desc: "At the top of the Crystal Tower, winning group 9056 turns flag 40 off at story 8050 (or ending sets story 9000).", wire: ["Flag 40 -> false at Story 8050"] },
        { stage: 3, badge: "main.lua", title: "Mod writes victory line to ap_out.txt", desc: "main.lua detects the post-battle condition and emits won 9056 (plus story updates).", wire: ["ap_out.txt <- won\t9056"] },
        { stage: 1, badge: "client.py", title: "goal_reached() evaluates true", desc: "For final_boss: 9056 in battles_won or max_story >= 9000. For tablet_shards: shards_received() >= tablet_shards_required.", wire: ["ctx.goal_reached() -> True; ap_in.txt <- msg\tGoal complete!"] },
        { stage: 0, badge: "WebSocket", title: "StatusUpdate(CLIENT_GOAL)", desc: "Client notifies the AP server that your slot has goaled and unlocks multiworld release/collect permissions.", wire: ["StatusUpdate { status: CLIENT_GOAL }"] },
      ],
    },
  ];
  let trState = { id: "recv", step: 0, timer: null };
  function renderTracer() {
    const sc = SCENARIOS.find((x) => x.id === trState.id);
    const st = sc.steps[trState.step];
    $("#tr-scenarios").innerHTML = SCENARIOS.map((x) => `<button type="button" class="btn-chip ${x.id === trState.id ? "active" : ""}" data-sc="${x.id}">${esc(x.label)}</button>`).join("");
    $$("#tr-scenarios button").forEach((b) => b.addEventListener("click", () => {
      if (trState.timer) { clearInterval(trState.timer); trState.timer = null; $("#tr-play").textContent = "Auto-Play"; }
      trState.id = b.dataset.sc; trState.step = 0; renderTracer();
    }));
    $("#tr-stages").innerHTML = STAGES.map((name, idx) => `<div class="stage-box ${idx === st.stage ? "active" : ""}"><strong>${esc(name)}</strong><div class="muted small">${idx === st.stage ? "Active step" : ""}</div></div>`).join("");
    $("#tr-step-title").textContent = `Step ${trState.step + 1}/${sc.steps.length}: ${st.title}`;
    $("#tr-step-badge").textContent = st.badge;
    $("#tr-step-desc").textContent = st.desc;
    $("#tr-wire").innerHTML = st.wire.map((w) => `<div class="wire-line">${esc(w)}</div>`).join("");
  }
  $("#tr-prev").addEventListener("click", () => {
    const sc = SCENARIOS.find((x) => x.id === trState.id);
    trState.step = (trState.step - 1 + sc.steps.length) % sc.steps.length; renderTracer();
  });
  $("#tr-next").addEventListener("click", () => {
    const sc = SCENARIOS.find((x) => x.id === trState.id);
    trState.step = (trState.step + 1) % sc.steps.length; renderTracer();
  });
  $("#tr-reset").addEventListener("click", () => { trState.step = 0; renderTracer(); });
  $("#tr-play").addEventListener("click", () => {
    if (trState.timer) {
      clearInterval(trState.timer); trState.timer = null; $("#tr-play").textContent = "Auto-play";
    } else {
      $("#tr-play").textContent = "Pause";
      trState.timer = setInterval(() => {
        const sc = SCENARIOS.find((x) => x.id === trState.id);
        trState.step = (trState.step + 1) % sc.steps.length; renderTracer();
      }, 2200);
    }
  });
  renderTracer();

  // ---------------- SECTION 5: Progression, Seed Pool Estimator & Options ----------------
  const PE = DATA.ap.pool_estimator;
  const poolState = {
    include_radar_treasures: true, include_side_quests: true, include_aileens_forge: false,
    arena_ranks: 0, include_chamber_of_arms: false, include_merchant_ships: false, shopsanity: false,
    shuffle_party_members: true, shuffle_visions: true, shuffle_key_items: true, shuffle_summons: false,
    start_with_airship: true, start_with_chocobo: true, extra_magicite: 9,
  };
  const POOL_CTRLS = [
    ["include_radar_treasures", "Radar Treasures", "bool"],
    ["include_side_quests", "Side Quests", "bool"],
    ["include_aileens_forge", "Aileen's Forge", "bool"],
    ["include_chamber_of_arms", "Chamber of Arms", "bool"],
    ["include_merchant_ships", "Merchant Ships", "bool"],
    ["shopsanity", "Shopsanity", "bool"],
    ["shuffle_party_members", "Shuffle Party", "bool"],
    ["shuffle_visions", "Shuffle Visions", "bool"],
    ["shuffle_key_items", "Shuffle Keys", "bool"],
    ["shuffle_summons", "Shuffle Summons", "bool"],
    ["start_with_airship", "Start w/ Airship", "bool"],
    ["start_with_chocobo", "Start w/ Chocobo", "bool"],
  ];
  $("#pool-controls").innerHTML = POOL_CTRLS.map(([k, lbl]) => `<label class="chk"><input type="checkbox" data-pk="${k}" ${poolState[k] ? "checked" : ""}><span>${esc(lbl)}</span></label>`).join("")
    + `<label class="ctrl"><span>Arena Ranks: <strong id="pk-arena-v" class="mono">0</strong></span><input id="pk-arena" type="range" min="0" max="4" value="0"></label>`
    + `<label class="ctrl"><span>Extra Magicite: <strong id="pk-mag-v" class="mono">9</strong></span><input id="pk-mag" type="range" min="0" max="30" value="9"></label>`;

  function renderPool() {
    $("#pk-arena-v").textContent = poolState.arena_ranks;
    $("#pk-mag-v").textContent = poolState.extra_magicite;

    const weapons = new Set([...PE.chest_weapons]);
    for (const a of PE.arena_weapons) if (a.arena <= poolState.arena_ranks) weapons.add(a.vanilla);
    if (poolState.include_radar_treasures) PE.radar_weapons.forEach((w) => weapons.add(w));
    if (poolState.include_merchant_ships) PE.ship_weapons.forEach((w) => weapons.add(w));

    const chosenBosses = PE.bosses_summary.filter((b) => b.arena <= poolState.arena_ranks && (!b.has_weapon || (poolState.include_chamber_of_arms && weapons.has(b.weapon))));
    const arenaBattlesTotal = [1, 2, 3, 4].filter((r) => r <= poolState.arena_ranks).reduce((s, r) => s + PE.arena_battles_by_rank[r].total, 0);
    const arenaBattlesFiller = [1, 2, 3, 4].filter((r) => r <= poolState.arena_ranks).reduce((s, r) => s + PE.arena_battles_by_rank[r].filler, 0);

    const rows = [
      ["Chests", PE.chests.total, "Continent + gates"],
      ["NPC Gifts", PE.gifts_base.total + (poolState.include_radar_treasures ? PE.gifts_radar.total : 0), "Continent (+radar gift)"],
      ["World Shinies", PE.shinies.total, "Continent (+airship)"],
      ["Sanctum Crystals", PE.crystals.total, "Continent"],
      ["Tablet Shard Shinies", PE.tablet_shinies.total, "Continent"],
      ["Bosses (+ Fragments)", chosenBosses.length * 2, "Tier + boss_logic.py"],
    ];
    if (poolState.include_radar_treasures) rows.push(["Radar Treasures (+1 chest)", PE.radar.total + PE.radar_part_chests.total, "Airship + Progressive Radar"]);
    if (poolState.include_side_quests) rows.push(["Side Quests", PE.side_quests.total, "Quest step continents"]);
    if (poolState.include_aileens_forge) rows.push(["Aileen's Forge", PE.forge.total, "N Adamantite + Forger of Wills"]);
    if (poolState.arena_ranks > 0) rows.push([`Arena Battles (Ranks 1-${poolState.arena_ranks})`, arenaBattlesTotal, "Grandshelt + Boss tier"]);
    if (poolState.include_merchant_ships) rows.push(["Merchant Ships", PE.ships.total, "Airship"]);
    if (poolState.shopsanity) rows.push(["Shopsanity", PE.shops.total, "Town reachability"]);
    if (poolState.shuffle_summons) rows.push(["Summons (Carbuncle)", PE.summons.total, "Olderion"]);

    const totalLocs = rows.reduce((s, r) => s + r[1], 0);
    let fillerPool = PE.chests.filler + PE.gifts_base.filler + PE.shinies.filler + PE.crystals.filler + PE.tablet_shinies.filler;
    if (poolState.include_radar_treasures) fillerPool += PE.gifts_radar.filler + PE.radar.filler + PE.radar_part_chests.filler;
    if (poolState.include_side_quests) fillerPool += PE.side_quests.filler;
    if (poolState.include_merchant_ships) fillerPool += PE.ships.filler;
    if (poolState.shopsanity) fillerPool += PE.shops.filler;
    fillerPool += arenaBattlesFiller;

    let progItems = 8; // 8 non-starting continents
    if (poolState.shuffle_party_members) progItems += 6; // assuming 2 starters
    if (poolState.shuffle_visions) progItems += 26;
    if (poolState.shuffle_key_items) progItems += PE.progression_key_count;
    if (!poolState.start_with_chocobo) progItems += 1;
    if (!poolState.start_with_airship) progItems += 1;
    progItems += 1; // Gaia Hammer (bosses always on)
    if (poolState.include_radar_treasures) progItems = progItems - PE.radar_parts.length + 3; // Progressive Radars
    if (poolState.shuffle_summons) progItems += 9;

    const additionsCount = PE.pool_additions_count + poolState.extra_magicite;
    $("#pool-summary").innerHTML = [
      [totalLocs, "Active locations"],
      [progItems, "Added progression items"],
      [fillerPool, "Filler slots available"],
      [additionsCount, "Pool additions + Magicite"],
    ].map(([v, l]) => `<div class="summary-metric"><div class="summary-val">${v}</div><div class="summary-lbl">${esc(l)}</div></div>`).join("");

    $("#pool-loc-table").innerHTML = rows.map(([n, cnt, rule]) => `<tr><td>${esc(n)}</td><td class="mono">${cnt}</td><td class="small muted">${esc(rule)}</td></tr>`).join("");
    $("#pool-steps").innerHTML = [
      `Start with each non-locked location's vanilla item (<strong>${totalLocs - chosenBosses.length}</strong> unplaced + <strong>${chosenBosses.length}</strong> locked Crystal Fragments).`,
      `Replace <strong>${progItems}</strong> random filler items (consumables/gil) with progression items not already held by a location.`,
      `Swap the cheapest remaining filler items for <strong>${PE.pool_additions_count}</strong> pool additions + <strong>${poolState.extra_magicite}</strong> Extra Magicite (leaving room for Oblivion Palace &amp; excluded locations).`,
      poolState.include_aileens_forge ? `Add <strong>${Math.max(0, 8 - (poolState.shuffle_key_items ? 1 : 0))}</strong> extra Adamantite for Aileen's Forge.` : `Aileen's Forge off: no extra Adamantite added.`,
      `Precollect the starting continent's Unlock item${poolState.shuffle_visions ? " and place an early healing Vision (e.g., Leah/Ayaka/Y'shtola) locally." : " + starter Visions Tronn &amp; Leah."}`,
    ].map((x) => `<li>${x}</li>`).join("");
  }

  $$("#pool-controls input[type=checkbox]").forEach((cb) => cb.addEventListener("change", () => { poolState[cb.dataset.pk] = cb.checked; renderPool(); }));
  $("#pk-arena").addEventListener("input", (e) => { poolState.arena_ranks = Number(e.target.value); renderPool(); });
  $("#pk-mag").addEventListener("input", (e) => { poolState.extra_magicite = Number(e.target.value); renderPool(); });
  renderPool();

  // Options table
  const optGroups = ["All", ...DATA.options.groups, "Hidden"];
  $("#opt-group-filter").innerHTML = optGroups.map((g) => `<option value="${esc(g)}">${esc(g)}</option>`).join("");
  function renderOptionsTable() {
    const grp = $("#opt-group-filter").value;
    const q = $("#opt-search").value.trim().toLowerCase();
    const list = DATA.options.options.filter((o) => {
      if (grp !== "All" && o.group !== grp) return false;
      if (!q) return true;
      return (o.key + " " + (o.display_name || "") + " " + o.doc).toLowerCase().includes(q);
    });
    $("#opt-table").innerHTML = list.map((o) => {
      let defStr = o.base === "OptionCounter" ? Object.entries(o.default).map(([k, v]) => `${k}: ${v}`).join(", ") : String(o.default);
      if (o.base === "Range") defStr = `${o.default} (${o.range_start}..${o.range_end})`;
      else if (o.base === "Choice" && o.choices.length) {
        const hit = o.choices.find((ch) => ch.value === o.default);
        defStr = (hit ? hit.name : defStr) + ` [${o.choices.map((ch) => ch.name).join(", ")}]`;
      }
      return `<tr><td><code>${esc(o.key)}</code></td><td><span class="tag tag-neutral">${esc(o.group)}</span></td><td class="mono small">${esc(o.base)}</td><td class="small mono">${esc(defStr)}</td><td class="small">${esc(o.doc)}</td></tr>`;
    }).join("");
  }
  $("#opt-group-filter").addEventListener("change", renderOptionsTable);
  $("#opt-search").addEventListener("input", renderOptionsTable);
  renderOptionsTable();

  // ---------------- SECTION 6: World & Boss Logic Explorer ----------------
  const CONT_NAMES = Object.keys(DATA.ap.continent_unlocks);
  const CONT_LABELS = CONT_NAMES.map((n) => n.toLowerCase());
  const BRIDGES = [["Grandshelt", "Lanzelt"], ["Lanzelt", "Kolobos"]];
  const FERRY_PORTS = ["Lanzelt", "Dirnado", "Olderion", "Zoldaad"];
  const KEY_TRACKED = [
    ["Gaia Hammer", 10499001], ["Throne Room Key", 20021001], ["Dungeon Key", 20019001],
    ["Cabin Key", 20033001], ["Level 1 Lab Key Card", 20009001], ["Level 2 Lab Key Card", 20010001], ["Level 3 Lab Key Card", 20011001],
  ];

  const lg = {
    startCont: "Grandshelt", startAir: false, hasAir: false, hasChocobo: true,
    unlocks: new Set(["Grandshelt"]),
    party: new Set([1001, 1002]),
    visions: new Set([13024001, 13045001]),
    magicite: [2, 2, 0],
    radars: 0, shards: 0, frags: 0,
    keys: new Set(),
    selectedCont: "Grandshelt",
    selectedBoss: DATA.ap.bosses[0].group,
  };

  $("#lg-start-cont").innerHTML = CONT_NAMES.map((n) => `<option value="${n}">${n}</option>`).join("");
  $("#lg-continents").innerHTML = CONT_NAMES.map((n) => `<button type="button" class="btn-chip ${lg.unlocks.has(n) ? "active" : ""}" data-cont="${n}">${n}</button>`).join("");
  $("#lg-party").innerHTML = DATA.ap.party_members.map((m) => `<button type="button" class="btn-chip ${lg.party.has(m.unit_id) ? "active" : ""}" data-unit="${m.unit_id}">${esc(m.name)}</button>`).join("");
  $("#lg-visions").innerHTML = DATA.ap.visions.map((v) => `<button type="button" class="btn-chip ${lg.visions.has(v.ap_id) ? "active" : ""}" data-vis="${v.ap_id}">${esc(v.name)}</button>`).join("");
  $("#lg-keys").innerHTML = KEY_TRACKED.map(([nm, id]) => `<label class="chk"><input type="checkbox" data-kid="${id}"><span>${esc(nm)}</span></label>`).join("");

  function computeReachableContinents() {
    const airship = lg.startAir || lg.hasAir;
    const reachable = new Set();
    if (lg.unlocks.has(lg.startCont)) reachable.add(lg.startCont);
    if (airship) {
      for (const cName of CONT_NAMES) if (lg.unlocks.has(cName)) reachable.add(cName);
    } else {
      let changed = true;
      while (changed) {
        changed = false;
        for (const [a, b] of BRIDGES) {
          if (reachable.has(a) && lg.unlocks.has(b) && !reachable.has(b)) { reachable.add(b); changed = true; }
          if (reachable.has(b) && lg.unlocks.has(a) && !reachable.has(a)) { reachable.add(a); changed = true; }
        }
        for (const a of FERRY_PORTS) {
          if (!reachable.has(a)) continue;
          for (const b of FERRY_PORTS) {
            if (lg.unlocks.has(b) && !reachable.has(b)) { reachable.add(b); changed = true; }
          }
        }
      }
    }
    return { reachable, airship };
  }

  function awakeningLevel() {
    let lv = 0;
    for (let i = 0; i < 3; i++) {
      if (lg.magicite[i] < DATA.boss_logic.awakening_copies) break;
      lv++;
    }
    return lv;
  }

  function evalCapability(cap, fightLevel, reachable, airship, awk) {
    if (cap === "mechamog_scan") {
      if (!lg.party.has(1004)) return { ok: false, by: "Need Lid" };
      const stepsOk = DATA.ap.mechabo_steps.every((places) => places.some((p) => (p === "Airship" ? airship : reachable.has(p))));
      return { ok: stepsOk, by: stepsOk ? "Lid + Mechabo quest steps" : "Missing Mechabo quest regions" };
    }
    if (["fire", "ice", "wind", "earth", "lightning", "water", "light", "dark"].includes(cap)) {
      const p = evalCapability(cap + "_physical", fightLevel, reachable, airship, awk);
      if (p.ok) return p;
      return evalCapability(cap + "_magic", fightLevel, reachable, airship, awk);
    }
    const src = DATA.ap.capabilities[cap];
    if (!src) return { ok: false, by: "Unknown capability" };
    for (const [uidStr, reqLv] of Object.entries(src.party)) {
      const uid = Number(uidStr);
      if (lg.party.has(uid) && reqLv <= fightLevel) {
        const pm = DATA.ap.party_members.find((m) => m.unit_id === uid);
        return { ok: true, by: `${pm ? pm.name : uid} (Lv ${reqLv} <= ${fightLevel})` };
      }
    }
    for (const [apStr, reqAwk] of Object.entries(src.vision)) {
      const apId = Number(apStr);
      if (reqAwk <= awk && lg.visions.has(apId)) {
        const vis = DATA.ap.visions.find((v) => v.ap_id === apId);
        return { ok: true, by: `${vis ? vis.name : apId} (Awk ${reqAwk})` };
      }
    }
    for (const g of Object.values(src.gear)) {
      const wearable = g.who.some((uid) => lg.party.has(uid));
      const shopOpen = g.shops.some((area) => (area === "Airship" ? airship : reachable.has(area)));
      if (wearable && shopOpen) return { ok: true, by: `Shop gear: ${g.name} (${g.shops.join("/")})` };
    }
    return { ok: false, by: "No party skill, Vision, or reachable shop" };
  }

  function evalAstRule(rule, fightLevel, reachable, airship, awk) {
    if (rule.op === "true") return true;
    if (rule.op === "has") return evalCapability(rule.cap, fightLevel, reachable, airship, awk).ok;
    if (rule.op === "any_magic") {
      return ["fire", "ice", "wind", "earth", "lightning", "water", "light", "dark"].some((e) => evalCapability(e + "_magic", fightLevel, reachable, airship, awk).ok);
    }
    if (rule.op === "at_least") {
      const hits = rule.caps.filter((cName) => evalCapability(cName, fightLevel, reachable, airship, awk).ok).length;
      return hits >= rule.n;
    }
    if (rule.op === "and") return rule.args.every((a) => evalAstRule(a, fightLevel, reachable, airship, awk));
    if (rule.op === "or") return rule.args.some((a) => evalAstRule(a, fightLevel, reachable, airship, awk));
    return false;
  }

  function evalBoss(boss, reachable, airship, awk, visiting = new Set()) {
    if (visiting.has(boss.group)) return { ok: false, reasons: [{ ok: false, text: "Cycle" }] };
    visiting.add(boss.group);
    const BL = DATA.boss_logic;
    const tier = BL.tier_needs[boss.tier];
    const isMulti = BL.multi_action.includes(boss.group);
    const reqParty = isMulti ? Math.min(tier.party + 1, BL.multi_action_most) : tier.party;
    const checks = [];

    // Region reachability
    let areaOk = true;
    if (boss.area === "Crystal Tower") areaOk = airship;
    else if (boss.area !== "Open") areaOk = reachable.has(boss.area);
    checks.push({ ok: areaOk, text: boss.area === "Open" ? "Area: Open (steps checked below)" : `Reach ${boss.area}` });

    if (boss.airship) checks.push({ ok: airship, text: "Requires Airship" });
    if (boss.needs) {
      const hasKeys = boss.needs.every((id) => lg.keys.has(id));
      checks.push({ ok: hasKeys, text: `Key items: ${(boss.needs_names || boss.needs).join(", ")}` });
    }
    if (boss.steps) {
      const stOk = boss.steps.every((grp) => grp.some((p) => (p === "Airship" ? airship : reachable.has(p))));
      checks.push({ ok: stOk, text: "Quest/spawn steps reachable" });
    }
    if (boss.past_boss && !airship) {
      const pb = DATA.ap.bosses.find((x) => x.group === boss.past_boss);
      const pbRes = pb ? evalBoss(pb, reachable, airship, awk, new Set(visiting)) : { ok: true };
      checks.push({ ok: pbRes.ok, text: `On foot: beat ${pb ? pb.name : boss.past_boss} (or get Airship)` });
    }
    if (boss.after_boss) {
      for (const preId of boss.after_boss) {
        const pb = DATA.ap.bosses.find((x) => x.group === preId);
        const pbRes = pb ? evalBoss(pb, reachable, airship, awk, new Set(visiting)) : { ok: true };
        checks.push({ ok: pbRes.ok, text: `Prerequisite boss: ${pb ? pb.name : preId}` });
      }
    }

    checks.push({ ok: lg.party.size >= reqParty, text: `Party >= ${reqParty}${isMulti ? " (+1 Multi-Action)" : ""} (have ${lg.party.size})` });
    checks.push({ ok: lg.unlocks.size >= tier.continents, text: `Continents >= ${tier.continents} (have ${lg.unlocks.size})` });
    checks.push({ ok: lg.visions.size >= reqParty, text: `Visions >= ${reqParty}, one per party member (have ${lg.visions.size})` });
    if (tier.airship) checks.push({ ok: airship, text: "Tier D requires Airship" });

    if (boss.tier === "B") {
      const h = evalCapability("heal", boss.level, reachable, airship, awk);
      checks.push({ ok: h.ok, text: `Tier B heal: ${h.ok ? h.by : "Missing"}` });
    } else if (boss.tier === "C" || boss.tier === "D") {
      const aoe = evalCapability("aoe_heal", boss.level, reachable, airship, awk);
      const rev = evalCapability("revive", boss.level, reachable, airship, awk);
      const ok = aoe.ok || rev.ok;
      checks.push({ ok, text: `Tier ${boss.tier} aoe_heal OR revive: ${aoe.ok ? aoe.by : rev.ok ? rev.by : "Missing"}` });
    }

    const entry = BL.boss_needs[String(boss.group)];
    if (entry) {
      const capOk = evalAstRule(entry.rule, boss.level, reachable, airship, awk);
      checks.push({ ok: capOk, text: `Boss rule: ${entry.expr}` });
    }
    return { ok: checks.every((c) => c.ok), checks };
  }

  function renderWorldMap(reachable, airship) {
    const svg = $("#world-map-svg");
    const centers = {};
    const rectsByCont = {};
    for (const r of DATA.continents) {
      if (!rectsByCont[r.name]) rectsByCont[r.name] = [];
      rectsByCont[r.name].push(r);
    }
    for (const [nm, rs] of Object.entries(rectsByCont)) {
      let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
      rs.forEach((r) => { minX = Math.min(minX, r.x0); maxX = Math.max(maxX, r.x1); minY = Math.min(minY, r.y0); maxY = Math.max(maxY, r.y1); });
      centers[nm] = { x: (minX + maxX) / 2, y: (minY + maxY) / 2 };
    }

    const colorFor = (lower) => {
      if (lower === "ardra") return { fill: "var(--map-ardra-fill)", stroke: "var(--map-ardra-stroke)", status: "Ardra (no locations)" };
      const cap = lower.charAt(0).toUpperCase() + lower.slice(1);
      if (reachable.has(cap)) return { fill: "var(--map-reach-fill)", stroke: "var(--map-reach-stroke)", status: "Reachable" };
      if (lg.unlocks.has(cap)) return { fill: "var(--map-unlock-fill)", stroke: "var(--map-unlock-stroke)", status: "Unlocked (need Airship/bridge/ferry)" };
      return { fill: "var(--map-lock-fill)", stroke: "var(--map-lock-stroke)", status: "Locked" };
    };

    let markup = "";
    for (const [a, b] of BRIDGES) {
      const ca = centers[a.toLowerCase()], cb = centers[b.toLowerCase()];
      const open = reachable.has(a) && reachable.has(b);
      markup += `<line x1="${ca.x}" y1="${ca.y}" x2="${cb.x}" y2="${cb.y}" stroke="${open ? "var(--map-reach-stroke)" : "var(--map-unlock-stroke)"}" stroke-width="350" stroke-dasharray="600 400"/>`;
    }
    for (let i = 0; i < FERRY_PORTS.length; i++) {
      for (let j = i + 1; j < FERRY_PORTS.length; j++) {
        const a = FERRY_PORTS[i], b = FERRY_PORTS[j];
        const ca = centers[a.toLowerCase()], cb = centers[b.toLowerCase()];
        const open = reachable.has(a) && reachable.has(b);
        markup += `<line x1="${ca.x}" y1="${ca.y}" x2="${cb.x}" y2="${cb.y}" stroke="${open ? "var(--accent)" : "var(--map-ferry)"}" stroke-width="180" stroke-opacity="0.7" stroke-dasharray="350 450"/>`;
      }
    }
    for (const [nm, rs] of Object.entries(rectsByCont)) {
      const col = colorFor(nm);
      const cap = nm.charAt(0).toUpperCase() + nm.slice(1);
      const isSel = lg.selectedCont.toLowerCase() === nm;
      markup += `<g class="continent-poly" data-cont="${cap}" tabindex="0" role="button">`;
      for (const r of rs) {
        markup += `<rect x="${r.x0}" y="${r.y0}" width="${r.x1 - r.x0}" height="${r.y1 - r.y0}" fill="${col.fill}" fill-opacity="0.88" stroke="${isSel ? "var(--ink)" : col.stroke}" stroke-width="${isSel ? 520 : 250}" rx="200"/>`;
      }
      const cPt = centers[nm];
      markup += `<text x="${cPt.x}" y="${cPt.y}" text-anchor="middle" dominant-baseline="middle" fill="var(--map-label)" font-size="1450" font-weight="700">${cap}</text></g>`;
    }
    markup += `<g class="continent-poly" data-cont="Crystal Tower" tabindex="0" role="button"><circle cx="1500" cy="-12000" r="1600" fill="var(--map-tower-fill)" stroke="${airship ? "var(--map-tower-stroke)" : "var(--map-lock-stroke)"}" stroke-width="${lg.selectedCont === "Crystal Tower" ? 520 : 350}"/><text x="1500" y="-12000" text-anchor="middle" dominant-baseline="middle" fill="var(--map-label)" font-size="1050" font-weight="700">Tower</text></g>`;
    svg.innerHTML = markup;
    $$(".continent-poly", svg).forEach((g) => {
      g.addEventListener("click", () => { lg.selectedCont = g.dataset.cont; renderLogic(); });
      g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); lg.selectedCont = g.dataset.cont; renderLogic(); } });
    });
  }

  function renderLogic() {
    lg.startCont = $("#lg-start-cont").value;
    lg.startAir = $("#lg-start-air").checked;
    lg.hasAir = $("#lg-has-air").checked;
    lg.hasChocobo = $("#lg-has-chocobo").checked;
    lg.magicite = [Number($("#lg-m0").value), Number($("#lg-m1").value), Number($("#lg-m2").value)];
    lg.radars = Number($("#lg-radars").value);
    lg.shards = Number($("#lg-shards").value);
    lg.frags = Number($("#lg-frags").value);

    $("#lg-m0-v").textContent = lg.magicite[0];
    $("#lg-m1-v").textContent = lg.magicite[1];
    $("#lg-m2-v").textContent = lg.magicite[2];
    $("#lg-radars-v").textContent = lg.radars;
    $("#lg-shards-v").textContent = lg.shards;
    $("#lg-frags-v").textContent = lg.frags;
    $("#lg-party-count").textContent = lg.party.size;
    $("#lg-vis-count").textContent = lg.visions.size;

    const awk = awakeningLevel();
    $("#lg-awk-badge").textContent = "Awk " + awk;

    const { reachable, airship } = computeReachableContinents();
    $("#lg-reach-summary").textContent = `${reachable.size}/9 continents reachable | ${airship ? "Airship active" : "On foot"}`;
    renderWorldMap(reachable, airship);

    const counts = DATA.ap.area_counts[lg.selectedCont] || {};
    const rows = Object.entries(counts).map(([k, v]) => `<span class="tag tag-neutral">${esc(k)}: ${v}</span>`).join(" ");
    const contReach = lg.selectedCont === "Crystal Tower" ? airship : lg.selectedCont === "Ardra" ? false : reachable.has(lg.selectedCont);
    $("#lg-continent-detail").innerHTML = `<div class="row-between"><strong>${esc(lg.selectedCont)}</strong><span class="tag ${contReach ? "tag-ok" : "tag-bad"}">${contReach ? "Reachable" : "Not reachable"}</span></div><div class="flex-wrap mt-8">${rows || '<span class="muted small">No shuffled locations here.</span>'}</div>`;

    const goalMode = $("#lg-goal").value;
    if (goalMode === "tablet_shards") {
      const ok = lg.shards >= 50;
      $("#lg-goal-status").innerHTML = `<div class="row-between"><strong>Goal: tablet_shards (default 50)</strong><span class="tag ${ok ? "tag-ok" : "tag-bad"}">${lg.shards}/50 Shards</span></div>`;
    } else {
      const behemoth = DATA.ap.bosses.find((b) => b.group === 9051);
      const bRes = behemoth ? evalBoss(behemoth, reachable, airship, awk) : { ok: true };
      const goalOk = lg.unlocks.size === 9 && airship && bRes.ok && lg.party.size >= 6 && lg.visions.size >= 12 && lg.frags >= 25;
      $("#lg-goal-status").innerHTML = `
        <div class="row-between"><strong>Goal: final_boss (default seal)</strong><span class="tag ${goalOk ? "tag-ok" : "tag-bad"}">${goalOk ? "Tower unsealed" : "Sealed"}</span></div>
        <div class="flex-wrap mt-8 small">
          <span class="tag ${lg.unlocks.size === 9 ? "tag-ok" : "tag-bad"}">Continents ${lg.unlocks.size}/9</span>
          <span class="tag ${lg.party.size >= 6 ? "tag-ok" : "tag-bad"}">Party ${lg.party.size}/6</span>
          <span class="tag ${lg.visions.size >= 12 ? "tag-ok" : "tag-bad"}">Visions ${lg.visions.size}/12</span>
          <span class="tag ${lg.frags >= 25 ? "tag-ok" : "tag-bad"}">Fragments ${lg.frags}/25</span>
          <span class="tag ${bRes.ok ? "tag-ok" : "tag-bad"}">Behemoth: ${bRes.ok ? "OK" : "Blocked"}</span>
        </div>`;
    }

    const tierFilter = $("#lg-boss-tier").value;
    const statusFilter = $("#lg-boss-status").value;
    const q = $("#lg-boss-search").value.trim().toLowerCase();
    const evals = DATA.ap.bosses.map((b) => ({ boss: b, res: evalBoss(b, reachable, airship, awk) }));
    const inLogicTotal = evals.filter((e) => e.res.ok).length;
    $("#lg-boss-summary").textContent = `${inLogicTotal}/${evals.length} in logic`;

    const shown = evals.filter(({ boss, res }) => {
      if (tierFilter !== "ALL" && boss.tier !== tierFilter) return false;
      if (statusFilter === "OPEN" && !res.ok) return false;
      if (statusFilter === "LOCKED" && res.ok) return false;
      if (q && !(boss.name + " " + boss.area + " " + boss.group).toLowerCase().includes(q)) return false;
      return true;
    });
    $("#lg-boss-list").innerHTML = shown.map(({ boss, res }) => `
      <div class="boss-row ${boss.group === lg.selectedBoss ? "selected" : ""}" data-bg="${boss.group}" tabindex="0" role="button">
        <span><strong>${esc(boss.name)}</strong> <span class="muted small">(${esc(boss.area)}, Lv ${boss.level}, Tier ${boss.tier})</span></span>
        <span class="tag ${res.ok ? "tag-ok" : "tag-bad"}">${res.ok ? "In logic" : "Blocked"}</span>
      </div>`).join("");
    $$(".boss-row", $("#lg-boss-list")).forEach((row) => {
      row.addEventListener("click", () => { lg.selectedBoss = Number(row.dataset.bg); renderLogic(); });
      row.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); lg.selectedBoss = Number(row.dataset.bg); renderLogic(); } });
    });

    const picked = evals.find((e) => e.boss.group === lg.selectedBoss) || evals[0];
    if (picked) {
      $("#lg-boss-detail").innerHTML = `
        <div class="row-between"><strong>${esc(picked.boss.name)} <span class="mono muted">#${picked.boss.group}</span></strong><span class="tag ${picked.res.ok ? "tag-ok" : "tag-bad"}">${picked.res.ok ? "In logic" : "Blocked"}</span></div>
        <div class="small muted mt-8">Kind: ${esc(picked.boss.kind)} | Area: ${esc(picked.boss.area)} | Tier ${picked.boss.tier} | Base Lv ${picked.boss.level}</div>
        <ul class="small mt-12" style="padding-left:18px; margin-bottom:0;">
          ${picked.res.checks.map((ck) => `<li style="color:${ck.ok ? "var(--ok)" : "var(--bad)"};">${ck.ok ? "PASS" : "FAIL"}: ${esc(ck.text)}</li>`).join("")}
        </ul>`;
    }
  }

  $$("#lg-continents button").forEach((b) => b.addEventListener("click", () => {
    const nm = b.dataset.cont;
    if (lg.unlocks.has(nm)) lg.unlocks.delete(nm); else lg.unlocks.add(nm);
    b.classList.toggle("active", lg.unlocks.has(nm));
    renderLogic();
  }));
  $$("#lg-party button").forEach((b) => b.addEventListener("click", () => {
    const id = Number(b.dataset.unit);
    if (lg.party.has(id)) lg.party.delete(id); else lg.party.add(id);
    b.classList.toggle("active", lg.party.has(id));
    renderLogic();
  }));
  $$("#lg-visions button").forEach((b) => b.addEventListener("click", () => {
    const id = Number(b.dataset.vis);
    if (lg.visions.has(id)) lg.visions.delete(id); else lg.visions.add(id);
    b.classList.toggle("active", lg.visions.has(id));
    renderLogic();
  }));
  $("#lg-vis-none").addEventListener("click", () => { lg.visions.clear(); $$("#lg-visions button").forEach((b) => b.classList.remove("active")); renderLogic(); });
  $("#lg-vis-starters").addEventListener("click", () => {
    lg.visions = new Set([13024001, 13045001]);
    $$("#lg-visions button").forEach((b) => b.classList.toggle("active", lg.visions.has(Number(b.dataset.vis))));
    renderLogic();
  });
  $("#lg-vis-all").addEventListener("click", () => {
    lg.visions = new Set(DATA.ap.visions.map((v) => v.ap_id));
    $$("#lg-visions button").forEach((b) => b.classList.add("active"));
    renderLogic();
  });
  $$("#lg-keys input").forEach((cb) => cb.addEventListener("change", () => {
    const id = Number(cb.dataset.kid);
    if (cb.checked) lg.keys.add(id); else lg.keys.delete(id);
    renderLogic();
  }));
  ["#lg-start-cont", "#lg-goal", "#lg-start-air", "#lg-has-air", "#lg-has-chocobo", "#lg-m0", "#lg-m1", "#lg-m2", "#lg-radars", "#lg-shards", "#lg-frags", "#lg-boss-tier", "#lg-boss-status", "#lg-boss-search"]
    .forEach((s) => $(s).addEventListener("input", renderLogic));
  renderLogic();

  // ---------------- SECTION 7: Gotchas ----------------
  const GOTCHAS = [
    { cat: "Threads", title: "Never use LoopAsync / ExecuteAsync", body: "Async threads race against the UE game thread inside one Lua state, causing random crashes. Always use LoopInGameThreadWithDelay." },
    { cat: "Threads", title: "Never cache UObject handles across ticks", body: "Objects can be freed without a visible LoadMap. Store G.PathOf(obj) and re-find via StaticFindObject." },
    { cat: "Threads", title: "Always call IsValid() on returned UObjects", body: "Null UObject wrappers are truthy in Lua, and passing them to GetFullName() or UFunctions causes an access violation that pcall cannot catch." },
    { cat: "UI", title: "Write FSlateFontInfo / FSlateColor fields directly", body: "Passing newly built font or color structs into UE setters crashes the engine. Mutate existing fields or configure new TextBlocks before adding to screen." },
    { cat: "UI", title: "DataTable edits revert on reload", body: "Added Options rows and edited DataTable rows disappear when the title screen or map reloads tables. Re-verify and re-patch on active ticks." },
    { cat: "Hooks", title: "StaticFindObject misses cost ~7 ms", body: "Scanning hundreds of missing paths per tick freezes the UI (500 ms ticks). Take one FindAllOf snapshot of row owners and prune gone paths via G.DropGoneRows." },
    { cat: "Hooks", title: "Dump Blueprint bytecode before trusting hook order", body: "Reused widgets like WBP_DialogBox_C can fire OnUpdateMessage before SetDialogTag, undoing edits made in the first hook." },
    { cat: "Saves", title: "1-based Lua arrays vs 0-based snapshots", body: "Story progress index 0 is Progress.Progress[1] in Lua, and event flag i is element i + 1." },
    { cat: "Saves", title: "Always verify sessionSave() before mutating", body: "seedCfg loads from ap_in.txt at startup regardless of save slot. Never apply seed levels or table writes to a vanilla save." },
    { cat: "Tooling", title: "Watch Lua's 200-local chunk limit", body: "main.lua and game.lua sit near the 200 local variable ceiling. Store new state and helpers on existing tables (state or G)." },
  ];
  let activeGotchaCat = "All";
  const gotchaCats = ["All", "Threads", "UI", "Hooks", "Saves", "Tooling"];
  function renderGotchas() {
    $("#gotcha-filters").innerHTML = gotchaCats.map((cName) => `<button type="button" class="btn-chip ${cName === activeGotchaCat ? "active" : ""}" data-gc="${cName}">${cName}</button>`).join("");
    $$("#gotcha-filters button").forEach((b) => b.addEventListener("click", () => { activeGotchaCat = b.dataset.gc; renderGotchas(); }));
    $("#gotcha-list").innerHTML = GOTCHAS.filter((g) => activeGotchaCat === "All" || g.cat === activeGotchaCat).map((g) => `
      <article class="inset-panel">
        <div class="row-between"><strong>${esc(g.title)}</strong><span class="tag tag-neutral">${esc(g.cat)}</span></div>
        <p class="small mt-8" style="margin-bottom:0;">${esc(g.body)}</p>
      </article>`).join("");
  }
  renderGotchas();

  // ---------------- SECTION 8: Self-Check Mastery Quiz ----------------
  const QUIZ = [
    { topic: "Pipeline", sec: "#sec-arch", q: "If a game patch changes chest coordinates or unit stats, which file is the ONLY Lua script meant to track engine-specific calls?", opts: ["bridge.lua", "game.lua", "main.lua", "cards.lua"], ans: 1, exp: "game.lua isolates every Unreal Engine call, class path, and DataTable access so game patches touch one Lua boundary." },
    { topic: "Pipeline", sec: "#sec-arch", q: "How do Python and Lua stay synchronized on shiny coordinates and quest reward rows?", opts: ["Manual copy-pasting", "UE4SS reads data.py at runtime", "tools/gen_apworld_data.py generates both data.py and Lua tables from TSVs", "The AP server sends them over WebSockets"], ans: 2, exp: "gen_apworld_data.py consumes data/*.tsv and data/game/*.tsv to produce both Python data.py and Lua files like field_items.lua." },
    { topic: "Lua", sec: "#sec-lua", q: "Why did the mod switch from LoopAsync to LoopInGameThreadWithDelay?", opts: ["LoopAsync only runs on Linux", "LoopAsync runs Lua on a worker thread concurrently with the UE game thread, causing race crashes", "LoopAsync cannot read text files", "LoopAsync is capped at 10 seconds"], ans: 1, exp: "Running Lua simultaneously on an async worker thread and the game thread corrupted shared Lua state." },
    { topic: "Lua", sec: "#sec-lua", q: "Why does the mod store G.PathOf(obj) strings instead of keeping UObject pointers between ticks?", opts: ["UObject handles cannot be compared in Lua", "Freed objects can cause access violations even when calling IsValid()", "Strings use less disk space in ap_state.txt", "UE4SS forbids caching tables"], ans: 1, exp: "Objects can be freed without a LoadMap hook seeing it; StaticFindObject on a path string never dereferences freed memory." },
    { topic: "Lua", sec: "#sec-lua", q: "What prevents distant or glitched chests from firing false checks as the player walks past?", opts: ["Checking IsOpenTreasureBox alone", "Waiting 30 seconds after load", "Requiring physical reach (PLACE.reach) AND either seen-closed-first or the map's own SaveOpenRows", "Only checking chests in towns"], ans: 2, exp: "IsOpenTreasureBox can answer from another map's row when the current map lacks one; SaveOpenRows + reach eliminates false positives." },
    { topic: "Lua", sec: "#sec-lua", q: "Why can't the chest pop-up color item names using <text color=...> markup?", opts: ["UE 5.6 disables XML parsing", "The chest dialog's CommonRichTextBlock has no decorator/style rows, drawing markup black", "Archipelago forbids purple text", "RichTextBlock only renders numbers"], ans: 1, exp: "The mod builds a HorizontalBox of fresh TextBlocks and sets ColorAndOpacity.SpecifiedColor before adding them on screen." },
    { topic: "Scaling", sec: "#sec-scale", q: "Why does the mod rewrite DT_UnitParameter rows directly instead of applying a level multiplier?", opts: ["Enemies have static per-unit stats (LevelParamId = -1) with no native level curve", "The game ignores DT_UnitParameter in battle", "Lua cannot read enemy levels", "UE4SS blocks floating point math"], ans: 0, exp: "All 367 enemies have LevelParamId -1, so scaling must compute new stats from empirical log-linear curves and write the table rows." },
    { topic: "Scaling", sec: "#sec-scale", q: "What happens past party level 30 in SEED_RAMP?", opts: ["Scaling turns off completely", "Counted level grows at 0.75x per party level AND an exponential HP taper scales HP down toward a floor", "Enemies jump to level 99", "Bosses gain +12% power per level"], ans: 1, exp: "Enemy curves outpace player Attack growth late-game, so slowRate (0.75) + hpTaper/bossHpTaper keep high-level fights brisk." },
    { topic: "Scaling", sec: "#sec-scale", q: "How does boss scaling handle a 2-member party?", opts: ["Doubles boss HP", "Cuts boss HP and power by 12% per empty slot (76% for 2 members)", "Forces 2 extra guest units", "Disables boss scaling"], ans: 1, exp: "SEED_RAMP.emptySlotCut subtracts 12% per empty slot out of 4 so small early parties aren't wiped on turn 1." },
    { topic: "Scaling", sec: "#sec-scale", q: "Why does mrpLift exist when enemy bands sit below the party's level?", opts: ["To double Gil drops", "To pay battle MRP as if the band center were the counted party level so Vision grinding doesn't slow down", "To boost EXP on bosses", "To raise Break gauge"], ans: 1, exp: "Lowering enemy levels to speed up hallway fights would otherwise cut DT_BattleGroup.ap (BattleMRP) by 12–27%." },
    { topic: "Bridge", sec: "#sec-bridge", q: "Why does client.py rewrite ap_alive.txt every 2 seconds?", opts: ["To keep the WebSocket alive", "So the title menu knows the client is actually running right now before allowing New Game (Archipelago)", "To flush stdout logs", "To prevent Windows sleep"], ans: 1, exp: "Without ap_alive.txt, a leftover ap_in.txt from a closed client tricked the title entry into starting the previous seed." },
    { topic: "Bridge", sec: "#sec-bridge", q: "How does Universal Tracker rebuild your seed without needing your player YAML?", opts: ["It reads your Steam cloud saves", "FFResonanceWorld reads fill_slot_data() via take_slot_data() when ut_can_gen_without_yaml is True", "It parses ap_state.txt", "It asks the Lua mod over TCP"], ans: 1, exp: "World.take_slot_data restores options, starting_continent, starting_party, and clamped final-boss thresholds directly from slot_data." },
    { topic: "Bridge", sec: "#sec-bridge", q: "How do developers distinguish test builds that share the same release version number?", opts: ["By file timestamps", "By an FNV-1a hash of the Lua scripts (bridge.build) and the apworld build hash in slot_data", "By Steam AppID", "By player slot name"], ans: 1, exp: "Both mod and apworld log deterministic build hashes so mismatched test builds are spotted immediately in logs." },
    { topic: "Logic", sec: "#sec-logic", q: "How are continent locks enforced in the game world?", opts: ["Story progress is lowered to 1000", "Spawned ground-level non-landing boxes on the world map, ferry menu cancel rows, and world-map bridge blockers", "Deleting map files from disk", "Invisible boss fights"], ans: 1, exp: "All three travel methods (Airship landing, 4-port Ferry, and 2 stone/rope bridges) respect flags 1420–1428." },
    { topic: "Logic", sec: "#sec-logic", q: "When start_with_airship is false, which continents require the Airship even if you already hold their Unlock item (assuming you start in Grandshelt)?", opts: ["Lanzelt and Kolobos", "Mysidia, Gronoa, Pharm, and Crystal Tower", "Dirnado and Olderion", "None"], ans: 1, exp: "Grandshelt, Lanzelt, and Kolobos link by bridges, and Lanzelt links by ferry to Dirnado/Olderion/Zoldaad. Mysidia, Gronoa, Pharm, and the Crystal Tower have no foot or ferry access." },
    { topic: "Logic", sec: "#sec-logic", q: "How many Magicite items of each tier does boss_logic.py require to count Vision Awakening N?", opts: ["1 copy", "2 copies of each tier up to N", "5 copies", "Zero; continents unlock awakening"], ans: 1, exp: "AWAKENING_COPIES = 2 because fights often rely on two Visions (e.g., one healer and one attacker) at that tier." },
    { topic: "Logic", sec: "#sec-logic", q: "In boss_logic.py, which gear counts toward satisfying a boss capability?", opts: ["Any equipment in the multiworld pool", "Only gear sold in reachable open-world shops that a currently held party member can equip", "Only starting equipment", "Consumable scrolls"], ans: 1, exp: "Pool chest gear stays 'useful' (not progression); only reachable open-world shop gear wearable by your current party counts." },
    { topic: "Pool", sec: "#sec-prog", q: "Why do Tablet Shards and Magicite use ItemClassification.progression_skip_balancing?", opts: ["To hide them from hints", "Because there are many copies in the pool and progression balancing should not stall multiworld fill on them", "So they spawn only in Grandshelt", "Because they are traps"], ans: 1, exp: "High-count cumulative progression items use progression_skip_balancing to keep multiworld fill fast and fair." },
  ];

  const quizSaved = JSON.parse(localStorage.getItem("ffrap_quiz_v1") || "{}");
  let quizTopic = "All";
  const quizTopics = ["All", ...new Set(QUIZ.map((q) => q.topic))];

  function renderQuiz() {
    const solved = Object.entries(quizSaved).filter(([idx, pick]) => QUIZ[idx] && pick === QUIZ[idx].ans).length;
    $("#quiz-score-pill").textContent = `Score: ${solved} / ${QUIZ.length}`;
    $("#quiz-nav-badge").textContent = `${solved}/${QUIZ.length}`;
    $("#quiz-topic-filters").innerHTML = quizTopics.map((t) => `<button type="button" class="btn-chip ${t === quizTopic ? "active" : ""}" data-qt="${t}">${t}</button>`).join("");
    $$("#quiz-topic-filters button").forEach((b) => b.addEventListener("click", () => { quizTopic = b.dataset.qt; renderQuiz(); }));

    $("#quiz-cards").innerHTML = QUIZ.map((q, idx) => ({ q, idx })).filter(({ q }) => quizTopic === "All" || q.topic === quizTopic).map(({ q, idx }) => {
      const picked = quizSaved[idx];
      const answered = picked !== undefined;
      return `
        <article class="inset-panel">
          <div class="row-between"><span class="tag tag-neutral">${esc(q.topic)}</span><a class="small" href="${q.sec}">Review section</a></div>
          <p class="mt-8" style="font-weight:600; font-size:0.92rem;">${idx + 1}. ${esc(q.q)}</p>
          <div>
            ${q.opts.map((opt, oi) => {
              let cls = "quiz-opt";
              if (answered) {
                if (oi === q.ans) cls += " correct";
                else if (oi === picked) cls += " wrong";
              }
              return `<button type="button" class="${cls}" data-qi="${idx}" data-oi="${oi}">${esc(opt)}</button>`;
            }).join("")}
          </div>
          ${answered ? `<p class="small mt-8" style="margin-bottom:0; color:${picked === q.ans ? "var(--ok)" : "var(--warn)"};">${picked === q.ans ? "Correct: " : "Not quite: "}${esc(q.exp)}</p>` : ""}
        </article>`;
    }).join("");

    $$(".quiz-opt").forEach((b) => b.addEventListener("click", () => {
      quizSaved[Number(b.dataset.qi)] = Number(b.dataset.oi);
      localStorage.setItem("ffrap_quiz_v1", JSON.stringify(quizSaved));
      renderQuiz();
    }));
  }
  $("#quiz-reset").addEventListener("click", () => {
    Object.keys(quizSaved).forEach((k) => delete quizSaved[k]);
    localStorage.removeItem("ffrap_quiz_v1");
    renderQuiz();
  });
  renderQuiz();
})();
</script>
</body>
</html>
"""


def build_html(data: dict[str, Any]) -> str:
    payload = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    return HTML_TEMPLATE.replace("__EXPLORER_DATA__", payload)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build docs/explorer.html from live repository data.")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="Output HTML file path.")
    parser.add_argument("--check", action="store_true", help="Exit non-zero if target file differs from generated HTML.")
    args = parser.parse_args(argv)

    html = build_html(collect_explorer_data(REPO_ROOT))
    if args.check:
        if not args.out.exists() or args.out.read_text(encoding="utf-8") != html:
            sys.stderr.write(f"{args.out} is out of date. Run: python tools/build_explorer.py\n")
            return 1
        print(f"ok: {args.out} matches live repository data")
        return 0

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(html, encoding="utf-8", newline="\n")
    print(f"wrote {args.out} ({len(html)} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

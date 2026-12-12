#!/usr/bin/env python3
"""Clean-room extractor for Manic Miner (1983) from SkoolKit mm.skool disassembly.

Parses DEFB/DEFW/DEFM/DEFS directives from reference/manicminer-skoolkit/sources/mm.skool
into a 64KB RAM image and exports:
  - data/caverns.json (20 caverns with semantic tiles, Willy start, conveyors, items, portals, guardians)
  - data/audio_manifest.json (Blue Danube 33902 & Hall of the Mountain King 34188 note tables)
"""
from __future__ import annotations

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SKOOL_PATH = ROOT / "reference" / "manicminer-skoolkit" / "sources" / "mm.skool"
OUT_CAVERNS = ROOT / "data" / "caverns.json"
OUT_AUDIO = ROOT / "data" / "audio_manifest.json"

LINE_RE = re.compile(r"^[bcgtw*\s]?(\d{4,5})\s+(DEFB|DEFW|DEFM|DEFS)\s+(.*)$")

TILE_NAMES = [
    "empty",
    "floor",
    "crumbling",
    "wall",
    "conveyor",
    "nasty_1",
    "nasty_2",
    "extra",
]

# Thematic biome mapping across the 20 caverns for Blender HD art styling
CAVERN_BIOMES = {
    0: "mine",       # Central Cavern
    1: "ice",        # The Cold Room
    2: "alien",      # The Menagerie
    3: "industrial", # Abandoned Uranium Workings
    4: "crypt",      # Eugene's Lair
    5: "industrial", # Processing Plant
    6: "industrial", # The Vat
    7: "mine",       # Miner Willy meets the Kong Beast
    8: "alien",      # Wacky Amoebatrons
    9: "forest",     # The Endorian Forest
    10: "alien",     # Attack of the Mutant Telephones
    11: "mine",      # Return of the Alien Kong Beast
    12: "industrial",# Ore Refinery
    13: "alien",     # Skylab Landing Bay
    14: "crypt",     # The Bank
    15: "mine",      # The Sixteenth Cavern
    16: "industrial",# The Warehouse
    17: "alien",     # Amoebatrons' Revenge
    18: "reactor",   # Solar Power Generator
    19: "reactor",   # The Final Barrier
}


def strip_comment(text: str) -> str:
    in_str = False
    out = []
    for ch in text:
        if ch == '"':
            in_str = not in_str
            out.append(ch)
        elif ch == ";" and not in_str:
            break
        else:
            out.append(ch)
    return "".join(out).strip()


def parse_int_literal(tok: str) -> int:
    tok = tok.strip()
    if tok.startswith("$"):
        return int(tok[1:], 16)
    if tok.startswith("%"):
        return int(tok[1:], 2)
    return int(tok)


def parse_skool_memory(path: pathlib.Path) -> bytearray:
    mem = bytearray(65536)
    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        m = LINE_RE.match(raw_line)
        if not m:
            continue
        addr = int(m.group(1))
        op = m.group(2)
        arg_str = strip_comment(m.group(3))
        if op == "DEFB":
            for tok in arg_str.split(","):
                tok = tok.strip()
                if not tok:
                    continue
                val = parse_int_literal(tok)
                mem[addr] = val & 0xFF
                addr += 1
        elif op == "DEFW":
            for tok in arg_str.split(","):
                tok = tok.strip()
                if not tok:
                    continue
                val = parse_int_literal(tok)
                mem[addr] = val & 0xFF
                mem[addr + 1] = (val >> 8) & 0xFF
                addr += 2
        elif op == "DEFM":
            # Extract quoted string
            qm = re.search(r'"([^"]*)"', arg_str)
            if qm:
                for b in qm.group(1).encode("ascii", errors="replace"):
                    mem[addr] = b
                    addr += 1
        elif op == "DEFS":
            parts = [p.strip() for p in arg_str.split(",")]
            count = int(parts[0])
            fill = int(parts[1]) if len(parts) > 1 else 0
            for _ in range(count):
                mem[addr] = fill & 0xFF
                addr += 1
    return mem


def attr_ptr_to_xy(ptr: int) -> tuple[int, int]:
    """Convert Spectrum attribute buffer address (23552..24063) to (x_cell, y_cell)."""
    offset = ptr - 23552
    return offset % 32, offset // 32


def screen_ptr_to_xy(ptr: int) -> tuple[int, int]:
    """Convert 28672-based empty screen buffer address to (x_cell, y_cell)."""
    offset = ptr - 28672
    third = offset // 2048
    rem = offset % 2048
    row_in_third = (rem % 256) // 32
    col = rem % 32
    return col, third * 8 + row_in_third


def extract_cavern(mem: bytearray, room_idx: int) -> dict:
    base = 45056 + 1024 * room_idx
    block = mem[base : base + 1024]

    # 8 tile attributes at 544 + 9*i
    tile_attrs = {}
    attr_to_tile = {}
    for i, tname in enumerate(TILE_NAMES):
        attr = block[544 + 9 * i]
        tile_attrs[tname] = attr
        if tname != "extra" and attr not in attr_to_tile:
            attr_to_tile[attr] = tname

    # 16x32 grid
    grid: list[list[str]] = []
    for r in range(16):
        row_tiles = []
        for c in range(32):
            a = block[r * 32 + c]
            row_tiles.append(attr_to_tile.get(a, "empty"))
        grid.append(row_tiles)

    name = bytes(block[512:544]).decode("ascii", errors="replace").strip()

    # Willy start state (616..622)
    willy_y2x = block[616]
    willy_frame = block[617]
    willy_dir_flags = block[618]
    willy_airborne = block[619]
    willy_attr_ptr = block[620] | (block[621] << 8)
    willy_x_cell, willy_y_cell = attr_ptr_to_xy(willy_attr_ptr)
    willy_facing = "left" if (willy_dir_flags & 1) else "right"

    # Conveyor (623..626)
    conv_dir = block[623]
    conv_scr_ptr = block[624] | (block[625] << 8)
    conv_x, conv_y = screen_ptr_to_xy(conv_scr_ptr)
    conv_len = block[626]

    border_color = block[627] & 0x07

    # Items (629..654): up to 5 x 5 bytes
    items = []
    for i in range(5):
        off = 629 + i * 5
        attr = block[off]
        if attr == 255:
            break
        if attr == 0:
            continue
        item_ptr = block[off + 1] | (block[off + 2] << 8)
        ix, iy = attr_ptr_to_xy(item_ptr)
        items.append({"x": ix, "y": iy, "attr": attr})

    # Portal (655..691): byte 655=attr, 656..687=32-byte bitmap, 688..689=DEFW attr ptr
    portal_attr = block[655]
    portal_ptr = block[688] | (block[689] << 8)
    px, py = attr_ptr_to_xy(portal_ptr)

    air_supply = block[700]
    game_clock = block[701]

    # Horizontal guardians (702..730): up to 4 x 7 bytes
    h_guardians = []
    bidirectional = room_idx in {0, 1, 2, 3, 4, 5, 6, 9, 15}
    for i in range(4):
        off = 702 + i * 7
        attr = block[off]
        if attr == 255:
            break
        if attr == 0:
            continue
        g_ptr = block[off + 1] | (block[off + 2] << 8)
        gx, gy = attr_ptr_to_xy(g_ptr)
        frame = block[off + 3] & 0x03
        g_dir = block[off + 4]
        min_x = block[off + 5] & 0x1F
        max_x = block[off + 6] & 0x1F
        slow = bool(attr & 0x80)
        h_guardians.append({
            "x": gx,
            "y": gy,
            "min_x": min_x,
            "max_x": max_x,
            "dir": "left" if g_dir >= 4 else "right",
            "frame": frame,
            "slow": slow,
            "bidirectional": bidirectional,
            "attr": attr,
        })

    # Vertical guardians / Skylabs (733..761): up to 4 x 7 bytes
    v_guardians = []
    if block[733] != 255:
        for i in range(4):
            off = 733 + i * 7
            attr = block[off]
            if attr == 255:
                break
            if attr == 0:
                continue
            frame = block[off + 1] & 0x03
            y_px = block[off + 2]
            x_cell = block[off + 3] & 0x1F
            vel_raw = block[off + 4]
            vel = vel_raw - 256 if vel_raw >= 128 else vel_raw
            min_y_px = block[off + 5]
            max_y_px = block[off + 6]
            v_guardians.append({
                "x": x_cell,
                "y_px": y_px,
                "frame": frame,
                "vel": vel,
                "min_y_px": min_y_px,
                "max_y_px": max_y_px,
                "attr": attr,
            })

    special = "none"
    if room_idx == 4:
        special = "eugene"
    elif room_idx in (7, 11):
        special = "kong"
    elif room_idx == 13:
        special = "skylab"
    elif room_idx == 18:
        special = "solar_beam"
    elif room_idx == 19:
        special = "final_barrier"

    return {
        "index": room_idx,
        "name": name,
        "biome": CAVERN_BIOMES.get(room_idx, "mine"),
        "border_color": border_color,
        "air_supply": air_supply,
        "air_cells": max(1, air_supply - 36),
        "game_clock": game_clock,
        "willy_start": {
            "x_cell": willy_x_cell,
            "y_cell": willy_y_cell,
            "y_2x": willy_y2x,
            "frame": willy_frame,
            "facing": willy_facing,
            "airborne": willy_airborne,
        },
        "conveyor": {
            "dir": conv_dir,  # 0=left, 1=right
            "x": conv_x,
            "y": conv_y,
            "length": conv_len,
        },
        "portal": {
            "x": px,
            "y": py,
            "attr": portal_attr,
        },
        "items": items,
        "horizontal_guardians": h_guardians,
        "vertical_guardians": v_guardians,
        "special": special,
        "tile_attrs": tile_attrs,
        "grid": grid,
    }


def extract_music_tables(mem: bytearray) -> dict:
    # Blue Danube at 33902: 3-byte records until 255 terminator
    blue_danube = []
    addr = 33902
    while addr + 2 < 34188:
        dur = mem[addr]
        if dur == 255 or dur == 0:
            break
        p1 = mem[addr + 1]
        p2 = mem[addr + 2]
        blue_danube.append([dur, p1, p2])
        addr += 3

    # In the Hall of the Mountain King at 34188: 1-byte pitch table until 255
    mountain_king = []
    addr = 34188
    while addr < 34400:
        b = mem[addr]
        if b == 255 or b == 0:
            break
        mountain_king.append(b)
        addr += 1

    return {
        "blue_danube_33902": blue_danube,
        "mountain_king_34188": mountain_king,
    }


def main() -> int:
    if not SKOOL_PATH.exists():
        print(f"ERROR: Missing SkoolKit source at {SKOOL_PATH}", file=sys.stderr)
        return 1

    mem = parse_skool_memory(SKOOL_PATH)
    caverns = [extract_cavern(mem, r) for r in range(20)]

    OUT_CAVERNS.parent.mkdir(parents=True, exist_ok=True)
    OUT_CAVERNS.write_text(json.dumps({"version": 1, "caverns": caverns}, indent=2) + "\n", encoding="utf-8")

    audio_manifest = extract_music_tables(mem)
    OUT_AUDIO.write_text(json.dumps(audio_manifest, indent=2) + "\n", encoding="utf-8")

    print(f"Extracted {len(caverns)} caverns -> {OUT_CAVERNS}")
    print(f"Extracted music tables (Danube={len(audio_manifest['blue_danube_33902'])} recs, MountainKing={len(audio_manifest['mountain_king_34188'])} notes) -> {OUT_AUDIO}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

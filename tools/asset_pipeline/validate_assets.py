#!/usr/bin/env python3
"""Validate that all required 4x Blender sprites and normal maps exist and meet resolution requirements."""
from __future__ import annotations

from pathlib import Path
import sys
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SPRITES_DIR = ROOT / "assets" / "sprites"

REQUIRED_TILES = [
    "tile_mine_floor.png",
    "tile_mine_wall.png",
    "tile_crumbling_0.png",
    "tile_conveyor_0.png",
    "tile_nasty_1.png",
    "tile_nasty_2.png",
    "item_0.png",
]

REQUIRED_SPRITES = [
    "willy_idle.png",
    "willy_walk_0.png",
    "willy_jump.png",
    "willy_fall.png",
    "portal_closed.png",
    "portal_open_0.png",
    "guardian_robot_0.png",
    "guardian_penguin_0.png",
    "guardian_creature_0.png",
    "guardian_phone_0.png",
    "guardian_v_0.png",
    "guardian_reactor_0.png",
    "boss_eugene_0.png",
    "boss_kong_0.png",
    "boss_skylab_0.png",
    "ending_swordfish.png",
]


def main() -> int:
    if not SPRITES_DIR.exists():
        print(f"ERROR: Missing {SPRITES_DIR}", file=sys.stderr)
        return 1
    for name in REQUIRED_TILES:
        p = SPRITES_DIR / name
        n = SPRITES_DIR / f"{p.stem}_n.png"
        assert p.exists(), f"Missing tile: {p}"
        assert n.exists(), f"Missing normal map: {n}"
        img = Image.open(p)
        assert img.size == (192, 192), f"Expected 192x192 for {name}, got {img.size}"

    for name in REQUIRED_SPRITES:
        p = SPRITES_DIR / name
        n = SPRITES_DIR / f"{p.stem}_n.png"
        assert p.exists(), f"Missing sprite: {p}"
        assert n.exists(), f"Missing normal map: {n}"
        img = Image.open(p)
        assert img.size[0] >= 384 and img.size[1] >= 384, f"Expected >=384x384 for {name}, got {img.size}"

    print(f"Asset validation OK: {len(REQUIRED_TILES) + len(REQUIRED_SPRITES)} 4x sprites + normal maps verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

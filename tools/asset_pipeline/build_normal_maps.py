#!/usr/bin/env python3
"""Generate Sobel 2D normal maps (*_n.png) from Blender-rendered RGBA sprites."""
from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import sobel

ROOT = Path(__file__).resolve().parents[2]
SPRITES_DIR = ROOT / "assets" / "sprites"


def generate_normal_map(src_path: Path, strength: float = 2.5) -> Path:
    img = Image.open(src_path).convert("RGBA")
    arr = np.asarray(img, dtype=np.float32) / 255.0
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    alpha = arr[:, :, 3]
    height = lum * alpha

    dx = sobel(height, axis=1) * strength
    dy = sobel(height, axis=0) * strength
    nz = np.ones_like(height)

    norm = np.sqrt(dx * dx + dy * dy + nz * nz)
    nx = (-dx / norm) * 0.5 + 0.5
    ny = (-dy / norm) * 0.5 + 0.5
    nz_out = (nz / norm) * 0.5 + 0.5

    out = np.stack([nx, ny, nz_out, alpha], axis=-1)
    out_u8 = np.clip(out * 255.0, 0, 255).astype(np.uint8)
    dst_path = src_path.with_name(f"{src_path.stem}_n.png")
    Image.fromarray(out_u8, mode="RGBA").save(dst_path)
    return dst_path


def main() -> int:
    count = 0
    for png in sorted(SPRITES_DIR.glob("*.png")):
        if png.stem.endswith("_n"):
            continue
        generate_normal_map(png)
        count += 1
    print(f"Generated {count} Sobel normal maps in {SPRITES_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

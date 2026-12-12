#!/usr/bin/env python3
"""Validate all orchestral music and SFX WAV files."""
from __future__ import annotations

import pathlib
import sys
from scipy.io import wavfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
MUSIC_DIR = ROOT / "assets" / "audio" / "music"
SFX_DIR = ROOT / "assets" / "audio" / "sfx"

REQUIRED_MUSIC = [
    "blue_danube.wav",
    "mountain_king_var1.wav",
    "mountain_king_var2.wav",
    "mountain_king_var3.wav",
    "mountain_king_var4.wav",
    "mountain_king_climax.wav",
]

REQUIRED_SFX = [
    "jump.wav",
    "item_collect.wav",
    "crumble.wav",
    "portal_open.wav",
    "cavern_clear.wav",
    "death.wav",
    "extra_life.wav",
]


def main() -> int:
    for m in REQUIRED_MUSIC:
        p = MUSIC_DIR / m
        assert p.exists(), f"Missing music: {p}"
        sr, data = wavfile.read(p)
        assert sr == 44100 and len(data) > 44100, f"Invalid music WAV: {p}"

    for s in REQUIRED_SFX:
        p = SFX_DIR / s
        assert p.exists(), f"Missing SFX: {p}"
        sr, data = wavfile.read(p)
        assert sr == 44100 and len(data) > 1000, f"Invalid SFX WAV: {p}"

    print(f"Audio validation OK: {len(REQUIRED_MUSIC)} orchestral tracks + {len(REQUIRED_SFX)} SFX verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

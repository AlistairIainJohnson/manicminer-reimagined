#!/usr/bin/env python3
"""Validate extracted caverns.json against schema and known ZX Spectrum invariants."""
from __future__ import annotations

import json
import pathlib
import sys
import jsonschema

ROOT = pathlib.Path(__file__).resolve().parents[1]
CAVERNS_PATH = ROOT / "data" / "caverns.json"
SCHEMA_PATH = ROOT / "schemas" / "caverns.schema.json"


def main() -> int:
    data = json.loads(CAVERNS_PATH.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    jsonschema.validate(instance=data, schema=schema)

    caverns = data["caverns"]
    assert len(caverns) == 20, f"Expected 20 caverns, got {len(caverns)}"

    # Verify Room 0 (Central Cavern)
    r0 = caverns[0]
    assert r0["name"] == "Central Cavern", r0["name"]
    assert len(r0["items"]) == 5
    assert len(r0["horizontal_guardians"]) == 1
    assert r0["portal"]["x"] == 29 and r0["portal"]["y"] == 13, r0["portal"]

    for c in caverns:
        p = c["portal"]
        assert 0 <= p["x"] <= 30 and 0 <= p["y"] <= 14, f"Invalid portal in {c['name']}: {p}"

    # Verify Room 8 (Wacky Amoebatrons) per overview.md gate
    r8 = caverns[8]
    assert r8["name"] == "Wacky Amoebatrons", r8["name"]
    assert r8["willy_start"]["y_2x"] == 208, r8["willy_start"]
    assert r8["conveyor"]["dir"] == 1 and r8["conveyor"]["length"] == 8, r8["conveyor"]
    assert r8["air_supply"] == 63 and r8["game_clock"] == 128
    assert len(r8["items"]) == 1
    assert len(r8["horizontal_guardians"]) == 2
    assert len(r8["vertical_guardians"]) == 4

    print("Data validation OK: all 20 caverns verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

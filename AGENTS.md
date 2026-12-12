# AGENTS.md — Manic Miner Reimagined (Godot 4.7.2)

## Stack & Engine Invariants
- **Engine**: Godot 4.7.2 Standard (`Forward+` desktop, `gl_compatibility` Web).
- **Primary Runtime Language**: Strictly typed **GDScript 2.0**.
- **Offline Tooling**: Python 3.13+ managed with `uv` in `tools/`, plus headless **Blender** (`bpy`) for 3D-to-2D sprite rendering and **FluidSynth** for orchestral score synthesis.
- **Simulation Tick**: `physics/common/physics_ticks_per_second = 50` (20 ms fixed step matching ZX Spectrum 50 Hz `FRAMES`).
- **Logical Playfield**: `256×128` cavern (`32×16` cells of `8×8` px) inside a `256×192` logical frame. `game/` scales cleanly to `1920×1080` (`canvas_items` / `expand`).
- **Simulation / Presentation Decoupling**: `core/sim/` has zero `Node2D`/rendering/audio dependencies and communicates solely via typed signals and state snapshots.

## Web Platform & WebGL 2 Invariants
- `audio/general/default_playback_type.web = 0` (Stream mode) and `audio/driver/output_latency.web = 150` in `project.godot`.
- Web exports wrap `web/shell.html` with a user-gesture start gate for `AudioContext`.
- Never use `instance uniform` in shaders (WebGL 2 cap).

## Strict Godot 4 API Guardrails
- Use `Node2D`, `await`, `@export`, `@onready`, `create_tween()`, `Callable`.
- Commit all `*.uid` files alongside `.gd` and `.gdshader` files.
- `ThemeDB.get_project_theme()` mutated in-place (never `ThemeDB.set_project_theme()`).

## Verification Commands
```bash
./scripts/verify.sh --visual
```

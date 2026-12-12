# Manic Miner Reimagined (Godot 4.7.2)

A modern, non-commercial personal homage to Matthew Smith's 1983 ZX Spectrum classic ***Manic Miner***, built in **Godot 4.7.2 Standard** (`Forward+` desktop, `gl_compatibility` WebGL2).

## Features

- **Authentic 20-Cavern Core at 12.5 Hz**: Clean-room SkoolKit extraction of all 20 caverns (*Central Cavern* through *The Final Barrier*), exact 18-tick jump arc, crumbling floors, directional conveyors, items, escape portals, and guardians/bosses (Eugene, Kong Beast & switches, Skylabs, and Solar Light Beam) — stepped at the original ~12.5 Hz Spectrum cadence with smooth 60+ FPS visual interpolation.
- **Reimagined Playability Enhancements** (configurable in **Playability & Audio Options**):
  - **Infinite Lives** and **Cavern Checkpoints** (restart current cavern on 0 lives instead of losing progress).
  - **Named Room Warp** (`Tab` / Pause menu & Title Screen) to jump to any of the 20 caverns.
  - **Relaxed Air Supply**, **Mid-Air Fall Steering & Forgiving Hitboxes**, **Quick Reset (`R`)**, **Game Speed** (`12.5 Hz` / `16.7 Hz` / `25 Hz`), and **CRT Scanlines (`F3`)**.
- **4× Supersampled Blender 3D-to-2D Art**: Newly sculpted organic cartoon sprites (`192×192` tiles, `384×384` characters & creatures) with Sobel 2D normal maps (`*_n.png`) and real-time `PointLight2D` cave lighting.
- **Sweeping Orchestral Score**: Multi-track FluidSynth arrangements strictly derived from the original public-domain classical sources — Johann Strauss II's *The Blue Danube* (title waltz with piano-key visualizer homage) and 5 dynamic orchestral variations of Edvard Grieg's *In the Hall of the Mountain King* across cavern progression and low-air tension (plus an optional 1-bit beeper SFX toggle).

## Controls

| Action | Key(s) |
|---|---|
| Move | `A / D` or `Left / Right` |
| Jump | `Space` / `W` / `Up` |
| Quick Reset Cavern | `R` |
| Warp to Room / Pause & Options | `Tab` / `Esc` / `P` |
| Toggle CRT Scanlines | `F3` |

## Verification & Offline Tooling

Run the full 3-tier verification suite (GDScript static checks, JSON/asset/audio validation, GUT simulation tests, and Metal `1920×1080` visual captures):
```bash
./scripts/verify.sh --visual
```

Export for WebAssembly / WebGL2 locally:
```bash
./tools/export_web.sh
```
Pushing to `main` automatically builds and deploys the Web export via [deploy_web.yml](.github/workflows/deploy_web.yml).

Offline asset & audio regeneration:
```bash
uv run --directory tools python disassembly_pipeline/extract_manicminer_data.py
blender --background --python tools/asset_pipeline/render_3d_sprites.py
uv run --directory tools python asset_pipeline/build_normal_maps.py
uv run --directory tools python audio_pipeline/ensure_soundfont.py
uv run --directory tools python audio_pipeline/compose_score.py
```

## Attributions & Personal Homage Notice

***Manic Miner* (1983)** is © 1983 Matthew Smith / Bug-Byte Software Ltd (later Software Projects Ltd). This project is a non-commercial, personal educational homage; no original copyrighted ZX Spectrum binary data or pixel-art/audio recordings are redistributed. Classical music arrangements are derived from public-domain works by **Johann Strauss II** and **Edvard Grieg**. Full machine-readable attributions are maintained in [`attributions.json`](attributions.json).

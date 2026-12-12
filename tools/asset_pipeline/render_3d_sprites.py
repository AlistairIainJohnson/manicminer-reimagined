#!/usr/bin/env python3
"""Headless Blender 3D-to-2D 4x Supersampled Cartoon Sprite Renderer for Manic Miner Reimagined.

Uses Subdivision-Surface organic meshes, tapered bmesh limbs, and Fresnel cartoon-ink
rim shading to produce expressive, non-blocky cartoon characters, iconic Manic Miner
creatures (Tin-Toy Robot, Penguin, Ostrich, Walking Toilet, Mutant Telephone, Eugene,
Kong Beast, Amoebatron, Skylab), detailed platforms, and clear directional conveyors.

Usage:
    blender --background --python tools/asset_pipeline/render_3d_sprites.py
"""
from __future__ import annotations

import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "assets" / "sprites"

TILE_RES = 192
SPRITE_RES = 384

BIOME_PALETTES = {
    "mine":       {"floor": (0.42, 0.27, 0.16), "brick": (0.34, 0.21, 0.13), "top": (0.76, 0.54, 0.26), "wall": (0.32, 0.20, 0.12), "accent": (0.55, 0.38, 0.22)},
    "ice":        {"floor": (0.24, 0.50, 0.74), "brick": (0.18, 0.40, 0.64), "top": (0.78, 0.94, 1.00), "wall": (0.18, 0.36, 0.58), "accent": (0.50, 0.80, 0.98)},
    "industrial": {"floor": (0.28, 0.32, 0.36), "brick": (0.22, 0.25, 0.29), "top": (0.60, 0.65, 0.68), "wall": (0.20, 0.23, 0.27), "accent": (0.82, 0.64, 0.18)},
    "alien":      {"floor": (0.30, 0.16, 0.46), "brick": (0.24, 0.12, 0.38), "top": (0.68, 0.34, 0.84), "wall": (0.20, 0.10, 0.32), "accent": (0.35, 0.92, 0.75)},
    "crypt":      {"floor": (0.34, 0.30, 0.26), "brick": (0.26, 0.23, 0.20), "top": (0.62, 0.55, 0.44), "wall": (0.24, 0.20, 0.18), "accent": (0.78, 0.66, 0.32)},
    "reactor":    {"floor": (0.16, 0.38, 0.32), "brick": (0.12, 0.28, 0.24), "top": (0.32, 0.82, 0.60), "wall": (0.12, 0.24, 0.20), "accent": (0.92, 0.80, 0.22)},
    "forest":     {"floor": (0.24, 0.34, 0.18), "brick": (0.18, 0.26, 0.14), "top": (0.38, 0.74, 0.26), "wall": (0.28, 0.18, 0.10), "accent": (0.55, 0.84, 0.35)},
}


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def setup_render(res_x: int, res_y: int, ortho_scale: float) -> bpy.types.Object:
    scene = bpy.context.scene
    for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = engine
            break
        except Exception:
            continue

    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"

    def add_light(name: str, loc: tuple, rot: tuple, energy: float, color=(1, 1, 1)):
        ldata = bpy.data.lights.new(name=name, type="SUN")
        ldata.energy = energy
        ldata.color = color
        lobj = bpy.data.objects.new(name=name, object_data=ldata)
        lobj.location = loc
        lobj.rotation_euler = rot
        scene.collection.objects.link(lobj)

    add_light("KeyLight", (4, -6, 6), (math.radians(48), math.radians(-18), math.radians(26)), 3.8, (1.0, 0.98, 0.95))
    add_light("FillLight", (-5, -5, 2), (math.radians(70), math.radians(25), math.radians(-35)), 1.9, (0.74, 0.86, 1.0))
    add_light("RimLight", (0, 6, 4), (math.radians(120), 0, 0), 2.8, (0.90, 0.96, 1.0))

    cam_data = bpy.data.cameras.new("OrthoCam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = ortho_scale
    cam_obj = bpy.data.objects.new("OrthoCam", cam_data)
    cam_obj.location = (0.0, -8.0, 0.0)
    cam_obj.rotation_euler = (math.radians(90), 0.0, 0.0)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    return cam_obj


def make_mat(name: str, color: tuple, metallic: float = 0.08, roughness: float = 0.42,
             emission: tuple | None = None, emission_strength: float = 0.0, ink_rim: float = 0.55) -> bpy.types.Material:
    """Create a warm cartoon-shaded material with optional Fresnel dark-ink silhouette rim."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness

    if ink_rim > 0.0:
        lw = nt.nodes.new("ShaderNodeLayerWeight")
        lw.inputs["Blend"].default_value = 0.32
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.58
        ramp.color_ramp.elements[0].color = (*color, 1.0)
        ramp.color_ramp.elements[1].position = 0.78
        rim_col = (color[0] * (1.0 - ink_rim), color[1] * (1.0 - ink_rim), color[2] * (1.0 - ink_rim), 1.0)
        ramp.color_ramp.elements[1].color = rim_col
        nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    else:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)

    if emission is not None and emission_strength > 0.0:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def add_part(kind: str, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), mat=None,
             bevel: float = 0.0, subsurf: int = 0, segs: int = 28) -> bpy.types.Object:
    if kind == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=18, location=loc)
    elif kind == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=segs, location=loc)
    elif kind == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=segs, location=loc)
    elif kind == "torus":
        bpy.ops.mesh.primitive_torus_add(major_segments=segs, minor_segments=14, location=loc)
    else:
        bpy.ops.mesh.primitive_cube_add(location=loc)

    obj = bpy.context.active_object
    obj.scale = scale
    obj.rotation_euler = tuple(math.radians(a) for a in rot)
    bpy.ops.object.shade_smooth()
    if bevel > 0.0:
        mod = obj.modifiers.new(name="Bevel", type="BEVEL")
        mod.width = bevel
        mod.segments = 2
    if subsurf > 0:
        sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
        sub.levels = subsurf
        sub.render_levels = subsurf
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def add_organic_limb(points: list[tuple[float, float, float]], radii: list[float], mat=None, name: str = "Limb") -> bpy.types.Object:
    """Build a smooth, rounded, tapered organic tube along 3D control points using bmesh + Subsurf."""
    bm = bmesh.new()
    segs = 14
    rings = []
    for i, pt in enumerate(points):
        p = Vector(pt)
        if i == 0:
            tangent = (Vector(points[1]) - p).normalized()
        elif i == len(points) - 1:
            tangent = (p - Vector(points[-2])).normalized()
        else:
            tangent = (Vector(points[i + 1]) - Vector(points[i - 1])).normalized()

        up = Vector((0, 1, 0)) if abs(tangent.y) < 0.9 else Vector((1, 0, 0))
        side = tangent.cross(up).normalized()
        binorm = side.cross(tangent).normalized()
        r = radii[i]
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            v_pos = p + (side * math.cos(ang) + binorm * math.sin(ang)) * r
            ring.append(bm.verts.new(v_pos))
        rings.append(ring)

    for i in range(len(rings) - 1):
        for s in range(segs):
            s_next = (s + 1) % segs
            bm.faces.new((rings[i][s], rings[i][s_next], rings[i + 1][s_next], rings[i + 1][s]))

    # Rounded end caps
    v_start = bm.verts.new(Vector(points[0]) - (Vector(points[1]) - Vector(points[0])).normalized() * (radii[0] * 0.6))
    v_end = bm.verts.new(Vector(points[-1]) + (Vector(points[-1]) - Vector(points[-2])).normalized() * (radii[-1] * 0.6))
    for s in range(segs):
        s_next = (s + 1) % segs
        bm.faces.new((rings[0][s_next], rings[0][s], v_start))
        bm.faces.new((rings[-1][s], rings[-1][s_next], v_end))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    for poly in mesh.polygons:
        poly.use_smooth = True
    sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    sub.levels = 2
    sub.render_levels = 2
    if mat is not None:
        obj.data.materials.append(mat)
    return obj


def add_cartoon_eye(loc: tuple, r: float, pupil_mat, white_mat) -> None:
    add_part("sphere", loc, (r * 0.85, r * 0.55, r * 1.15), mat=white_mat)
    add_part("sphere", (loc[0] + r * 0.22, loc[1] - r * 0.35, loc[2]), (r * 0.45, r * 0.35, r * 0.55), mat=pupil_mat)


def render_to(filename: str) -> None:
    out_path = OUT_DIR / filename
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def render_willy() -> None:
    # Smooth human-cartoon poses: (filename, front_leg_stride, back_leg_stride, arm_swing, lean_deg)
    poses = [
        ("willy_idle.png",   0.00,  0.00,  0.00,  0.0),
        ("willy_walk_0.png", 0.30, -0.26, -0.28,  5.0),
        ("willy_walk_1.png", 0.14, -0.10, -0.12,  3.0),
        ("willy_walk_2.png", -0.26, 0.30,  0.28,  5.0),
        ("willy_walk_3.png", -0.10, 0.14,  0.12,  3.0),
        ("willy_jump.png",   0.26, -0.22, -0.45, -6.0),
        ("willy_fall.png",  -0.18,  0.18, -0.50,  8.0),
    ]
    for fname, fl, bl, arm, lean in poses:
        clear_scene()
        setup_render(SPRITE_RES, SPRITE_RES, 2.35)
        skin = make_mat("Skin", (0.97, 0.78, 0.62), 0.0, 0.45, ink_rim=0.35)
        cheek = make_mat("Cheek", (0.95, 0.52, 0.48), 0.0, 0.5, ink_rim=0.1)
        eye_w = make_mat("EyeW", (0.99, 0.99, 0.99), 0.0, 0.2, ink_rim=0.3)
        eye_b = make_mat("EyeB", (0.08, 0.10, 0.16), 0.1, 0.2, ink_rim=0.0)
        helmet = make_mat("Helmet", (0.98, 0.78, 0.12), 0.22, 0.26, ink_rim=0.5)
        brass = make_mat("Brass", (0.92, 0.70, 0.22), 0.80, 0.24, ink_rim=0.45)
        lamp = make_mat("Lamp", (0.48, 0.98, 1.0), 0.1, 0.1, (0.48, 0.98, 1.0), 4.0, ink_rim=0.0)
        shirt = make_mat("Shirt", (0.88, 0.18, 0.20), 0.04, 0.52, ink_rim=0.5)
        overalls = make_mat("Overalls", (0.18, 0.40, 0.84), 0.04, 0.55, ink_rim=0.5)
        boots = make_mat("Boots", (0.28, 0.18, 0.12), 0.18, 0.40, ink_rim=0.55)
        hair = make_mat("Hair", (0.36, 0.22, 0.12), 0.0, 0.55, ink_rim=0.5)
        wood = make_mat("Wood", (0.52, 0.32, 0.16), 0.0, 0.6, ink_rim=0.45)
        steel = make_mat("Steel", (0.74, 0.78, 0.85), 0.85, 0.22, ink_rim=0.45)

        # Organic rounded torso (pear-shaped miner's chest + denim overalls)
        add_part("sphere", (0.02, 0, 0.06), (0.30, 0.25, 0.30), (0, lean, 0), mat=shirt)
        add_part("sphere", (0.01, 0, -0.16), (0.31, 0.26, 0.24), (0, lean, 0), mat=overalls)
        # Overall straps & brass buttons
        add_organic_limb([(0.12, -0.20, 0.18), (0.14, -0.22, -0.05)], [0.045, 0.045], mat=overalls)
        add_part("sphere", (0.15, -0.24, -0.06), (0.042, 0.03, 0.042), mat=brass)

        # Pickaxe slung diagonally on back
        add_organic_limb([(-0.24, 0.20, -0.22), (-0.16, 0.20, 0.38)], [0.032, 0.032], mat=wood)
        add_organic_limb([(-0.34, 0.20, 0.34), (-0.16, 0.20, 0.38), (0.02, 0.20, 0.30)], [0.025, 0.05, 0.020], mat=steel)

        # Expressive cartoon human head
        add_part("sphere", (0.04, 0, 0.50), (0.28, 0.26, 0.28), mat=skin)
        add_part("sphere", (0.26, -0.16, 0.44), (0.065, 0.05, 0.055), mat=cheek)
        add_cartoon_eye((0.18, -0.21, 0.53), 0.072, eye_b, eye_w)
        add_part("sphere", (0.32, -0.06, 0.48), (0.065, 0.055, 0.055), mat=skin) # Cartoon nose
        add_organic_limb([(0.20, -0.16, 0.39), (0.28, -0.14, 0.41), (0.34, -0.12, 0.38)], [0.032, 0.040, 0.024], mat=hair) # Mustache

        # Curved Miner's Helmet + Headlamp
        add_part("sphere", (0.03, 0, 0.68), (0.34, 0.31, 0.20), (0, -6, 0), mat=helmet)
        add_part("torus", (0.04, 0, 0.62), (0.32, 0.30, 0.22), (0, -6, 0), mat=helmet)
        add_part("cylinder", (0.26, -0.04, 0.72), (0.10, 0.10, 0.10), (0, 90, 0), mat=brass)
        add_part("sphere", (0.34, -0.04, 0.72), (0.06, 0.08, 0.08), mat=lamp)

        # Smooth organic arms & gloved hands (swinging naturally)
        add_organic_limb([(0.06, -0.24, 0.18), (0.06 + arm * 0.45, -0.28, -0.02), (0.10 + arm * 0.9, -0.26, -0.18)], [0.085, 0.075, 0.068], mat=shirt, name="FrontArm")
        add_part("sphere", (0.11 + arm * 0.9, -0.26, -0.21), (0.082, 0.075, 0.075), mat=skin)
        add_organic_limb([(-0.02, 0.24, 0.18), (-0.02 - arm * 0.45, 0.28, -0.02), (0.02 - arm * 0.9, 0.26, -0.18)], [0.085, 0.075, 0.068], mat=shirt, name="BackArm")
        add_part("sphere", (0.03 - arm * 0.9, 0.26, -0.21), (0.082, 0.075, 0.075), mat=skin)

        # Smooth organic legs & rounded mining boots (NO crossed rectangles!)
        add_organic_limb([(0.04, -0.12, -0.28), (0.06 + fl * 0.55, -0.13, -0.52), (0.04 + fl, -0.13, -0.76)], [0.105, 0.09, 0.078], mat=overalls, name="FrontLeg")
        add_part("sphere", (0.10 + fl, -0.13, -0.82), (0.14, 0.095, 0.085), mat=boots)

        add_organic_limb([(-0.02, 0.12, -0.28), (0.00 + bl * 0.55, 0.13, -0.52), (-0.02 + bl, 0.13, -0.76)], [0.105, 0.09, 0.078], mat=overalls, name="BackLeg")
        add_part("sphere", (0.04 + bl, 0.13, -0.82), (0.14, 0.095, 0.085), mat=boots)

        render_to(fname)


def render_tiles() -> None:
    for biome, pal in BIOME_PALETTES.items():
        # Detailed multi-course Floor platform
        clear_scene()
        setup_render(TILE_RES, TILE_RES, 2.0)
        m_base = make_mat("FloorBase", pal["floor"], 0.12, 0.65, ink_rim=0.25)
        m_brick = make_mat("FloorBrick", pal["brick"], 0.15, 0.70, ink_rim=0.25)
        m_top = make_mat("FloorTop", pal["top"], 0.22, 0.42, ink_rim=0.25)
        m_acc = make_mat("FloorAcc", pal["accent"], 0.55, 0.35, ink_rim=0.2)

        add_part("cube", (0, 0, -0.18), (0.98, 0.92, 0.68), mat=m_brick, bevel=0.05)
        add_part("cube", (-0.48, -0.15, -0.15), (0.42, 0.82, 0.28), mat=m_base, bevel=0.04)
        add_part("cube", (0.48, -0.15, -0.15), (0.42, 0.82, 0.28), mat=m_base, bevel=0.04)
        add_part("cube", (0.0, -0.15, -0.55), (0.86, 0.82, 0.22), mat=m_base, bevel=0.04)
        add_part("cube", (0, 0, 0.68), (1.0, 0.98, 0.24), mat=m_top, bevel=0.06)
        add_part("sphere", (-0.65, -0.88, 0.68), (0.07, 0.05, 0.07), mat=m_acc)
        add_part("sphere", (0.65, -0.88, 0.68), (0.07, 0.05, 0.07), mat=m_acc)
        render_to(f"tile_{biome}_floor.png")

        # Detailed Wall block
        clear_scene()
        setup_render(TILE_RES, TILE_RES, 2.0)
        m_wall = make_mat("Wall", pal["wall"], 0.18, 0.55, ink_rim=0.25)
        m_base_w = make_mat("WallBase", pal["floor"], 0.15, 0.60, ink_rim=0.25)
        m_trim = make_mat("Trim", pal["top"], 0.25, 0.42, ink_rim=0.25)
        m_acc_w = make_mat("WallAcc", pal["accent"], 0.5, 0.35, ink_rim=0.2)
        add_part("cube", (0, 0, 0), (0.96, 0.92, 0.96), mat=m_wall, bevel=0.06)
        add_part("cube", (-0.46, -0.12, 0.46), (0.42, 0.82, 0.38), mat=m_base_w, bevel=0.04)
        add_part("cube", (0.46, -0.12, 0.46), (0.42, 0.82, 0.38), mat=m_base_w, bevel=0.04)
        add_part("cube", (0.0, -0.12, -0.46), (0.88, 0.82, 0.38), mat=m_base_w, bevel=0.04)
        add_part("cube", (0, -0.14, 0.0), (0.94, 0.84, 0.08), mat=m_trim, bevel=0.02)
        add_part("sphere", (-0.7, -0.92, 0.7), (0.06, 0.04, 0.06), mat=m_acc_w)
        add_part("sphere", (0.7, -0.92, 0.7), (0.06, 0.04, 0.06), mat=m_acc_w)
        render_to(f"tile_{biome}_wall.png")

    # Crumbling floor stages (0..3)
    for stage in range(4):
        clear_scene()
        setup_render(TILE_RES, TILE_RES, 2.0)
        m_crumble = make_mat("Crumble", (0.74 - stage * 0.08, 0.46 - stage * 0.06, 0.22), 0.05, 0.7, ink_rim=0.3)
        m_top_c = make_mat("CrumbleTop", (0.88 - stage * 0.08, 0.65 - stage * 0.06, 0.34), 0.05, 0.6, ink_rim=0.3)
        gap = 0.06 + stage * 0.16
        z_drop = -stage * 0.16
        add_part("cube", (-0.50 - gap * 0.25, 0, 0.35 + z_drop), (0.42 - stage * 0.04, 0.86, 0.36), (0, stage * 9, 0), mat=m_crumble, bevel=0.04)
        add_part("cube", (0.50 + gap * 0.25, 0, 0.35 + z_drop * 1.2), (0.42 - stage * 0.04, 0.86, 0.36), (0, -stage * 11, 0), mat=m_crumble, bevel=0.04)
        add_part("cube", (-0.50 - gap * 0.25, 0, 0.72 + z_drop), (0.44 - stage * 0.04, 0.88, 0.10), (0, stage * 9, 0), mat=m_top_c, bevel=0.02)
        add_part("cube", (0.50 + gap * 0.25, 0, 0.72 + z_drop * 1.2), (0.44 - stage * 0.04, 0.88, 0.10), (0, -stage * 11, 0), mat=m_top_c, bevel=0.02)
        render_to(f"tile_crumbling_{stage}.png")

    # High-contrast directional Conveyor frames (0..3)
    for f in range(4):
        clear_scene()
        setup_render(TILE_RES, TILE_RES, 2.0)
        m_rail = make_mat("Rail", (0.18, 0.22, 0.28), 0.75, 0.28, ink_rim=0.2)
        m_tread_a = make_mat("TreadA", (0.98, 0.82, 0.14), 0.1, 0.3, (0.98, 0.82, 0.14), 0.9, ink_rim=0.0)
        m_tread_b = make_mat("TreadB", (0.12, 0.78, 0.95), 0.1, 0.3, (0.12, 0.78, 0.95), 0.7, ink_rim=0.0)
        m_roller = make_mat("Roller", (0.52, 0.56, 0.64), 0.85, 0.22, ink_rim=0.2)

        add_part("cube", (0, 0, 0.20), (1.0, 0.90, 0.42), mat=m_rail, bevel=0.04)
        for idx in range(-3, 4):
            x_off = ((idx * 0.50) + f * 0.125) % 2.0 - 1.0
            mat_t = m_tread_a if (idx & 1) == 0 else m_tread_b
            add_part("cube", (x_off, -0.25, 0.66), (0.16, 0.68, 0.12), (0, 0, 25), mat=mat_t, bevel=0.02)
            add_part("cylinder", (x_off, -0.45, 0.20), (0.11, 0.11, 0.18), (90, 0, 0), mat=m_roller)
        render_to(f"tile_conveyor_{f}.png")

    # Nasty 1 (crystal stalagmites)
    clear_scene()
    setup_render(TILE_RES, TILE_RES, 2.0)
    m_base_s = make_mat("SpikeBase", (0.35, 0.14, 0.20), 0.3, 0.4, ink_rim=0.3)
    m_spike = make_mat("Spike", (0.98, 0.22, 0.34), 0.35, 0.18, (0.98, 0.18, 0.28), 1.1, ink_rim=0.3)
    add_part("cube", (0, 0, -0.78), (0.92, 0.85, 0.18), mat=m_base_s, bevel=0.03)
    for sx, h in ((-0.54, 0.68), (0.0, 0.88), (0.54, 0.68)):
        add_part("cone", (sx, 0, -0.1), (0.24, 0.24, h), mat=m_spike)
    render_to("tile_nasty_1.png")

    # Nasty 2 (high-voltage coil)
    clear_scene()
    setup_render(TILE_RES, TILE_RES, 2.0)
    m_coil = make_mat("Coil", (0.88, 0.24, 0.98), 0.45, 0.18, (0.88, 0.24, 0.98), 1.6, ink_rim=0.2)
    m_metal = make_mat("CoilMetal", (0.32, 0.36, 0.44), 0.85, 0.25, ink_rim=0.3)
    add_part("cylinder", (0, 0, -0.68), (0.55, 0.55, 0.20), mat=m_metal)
    add_part("torus", (0, 0, 0.15), (0.64, 0.64, 0.64), (90, 0, 0), mat=m_coil)
    add_part("sphere", (0, 0, 0.15), (0.32, 0.32, 0.32), mat=m_coil)
    render_to("tile_nasty_2.png")


def render_items_and_portal() -> None:
    for f in range(4):
        clear_scene()
        setup_render(TILE_RES, TILE_RES, 2.0)
        m_gem = make_mat("Gem", (0.22, 0.98, 0.88), 0.2, 0.08, (0.22, 0.98, 1.0), 2.2, ink_rim=0.2)
        m_gold = make_mat("Gold", (1.0, 0.82, 0.16), 0.85, 0.20, ink_rim=0.40)
        ang = math.radians(f * 20.0 - 30.0)
        ca, sa = math.cos(ang), math.sin(ang)

        def rot_z(x: float, z: float) -> tuple[float, float, float]:
            return (x * ca, -x * sa, z)

        # Ornate Golden Key: bow ring at top, straight vertical shaft, two clean teeth at bottom
        add_part("torus", (0, 0, 0.44), (0.36, 0.36, 0.36), (90, 0, math.degrees(ang)), mat=m_gold)
        add_part("sphere", (0, 0, 0.44), (0.18, 0.14, 0.18), mat=m_gem)
        add_part("cylinder", (0, 0, -0.18), (0.09, 0.09, 0.44), mat=m_gold)
        add_part("sphere", (0, 0, -0.64), (0.11, 0.11, 0.11), mat=m_gold)
        add_part("cube", rot_z(0.20, -0.44), (0.16, 0.07, 0.08), (0, 0, math.degrees(ang)), mat=m_gold, bevel=0.02)
        add_part("cube", rot_z(0.16, -0.26), (0.12, 0.07, 0.07), (0, 0, math.degrees(ang)), mat=m_gold, bevel=0.02)
        render_to(f"item_{f}.png")

    for fname, is_open, glow in [
        ("portal_closed.png", False, 0.6),
        ("portal_open_0.png", True, 2.8),
        ("portal_open_1.png", True, 4.4),
    ]:
        clear_scene()
        setup_render(SPRITE_RES, SPRITE_RES, 2.35)
        m_frame = make_mat("DoorFrame", (0.36, 0.40, 0.48), 0.82, 0.25, ink_rim=0.35)
        m_gold = make_mat("DoorTrim", (0.95, 0.78, 0.22), 0.85, 0.22, ink_rim=0.35)
        m_door = make_mat("LockedDoor", (0.20, 0.24, 0.30), 0.7, 0.35, ink_rim=0.35)
        m_ind = make_mat("Ind", (1.0, 0.18, 0.20) if not is_open else (0.20, 1.0, 0.50), 0.1, 0.1,
                         (1.0, 0.18, 0.20) if not is_open else (0.20, 1.0, 0.50), 2.5, ink_rim=0.0)
        m_portal = make_mat("PortalCore", (0.22, 0.96, 1.0), 0.1, 0.08, (0.22, 0.96, 1.0), glow, ink_rim=0.0)

        add_part("cube", (-0.75, 0, -0.05), (0.22, 0.35, 0.95), mat=m_frame, bevel=0.04)
        add_part("cube", (0.75, 0, -0.05), (0.22, 0.35, 0.95), mat=m_frame, bevel=0.04)
        add_part("cube", (0, 0, 0.86), (0.98, 0.38, 0.20), mat=m_gold, bevel=0.05)
        add_part("sphere", (0, -0.25, 0.86), (0.14, 0.14, 0.14), mat=m_ind)
        if not is_open:
            add_part("cube", (0, 0.05, -0.05), (0.58, 0.16, 0.82), mat=m_door, bevel=0.02)
            add_part("cube", (0, -0.12, 0.05), (0.56, 0.05, 0.06), mat=m_ind)
        else:
            add_part("cube", (0, 0.05, -0.05), (0.58, 0.12, 0.82), mat=m_portal, bevel=0.02)
            add_part("torus", (0, -0.12, -0.05), (0.42, 0.42, 0.42), (90, 0, 0), mat=m_gold)
        render_to(fname)


def render_guardians_and_bosses() -> None:
    # 1. Clockwork Tin-Toy Mining Robot (Central Cavern & Mine/Industrial rooms)
    for f in range(4):
        clear_scene()
        setup_render(SPRITE_RES, SPRITE_RES, 2.35)
        m_steel = make_mat("RobotSteel", (0.74, 0.78, 0.86), 0.80, 0.24, ink_rim=0.45)
        m_copper = make_mat("RobotCopper", (0.92, 0.48, 0.18), 0.75, 0.28, ink_rim=0.45)
        m_eye = make_mat("RobotEye", (1.0, 0.22, 0.22), 0.1, 0.1, (1.0, 0.22, 0.22), 3.0, ink_rim=0.0)
        m_eye_w = make_mat("RobotEyeW", (0.98, 0.98, 0.98), 0.0, 0.2, ink_rim=0.3)
        m_eye_b = make_mat("RobotEyeB", (0.08, 0.10, 0.16), 0.1, 0.2, ink_rim=0.0)
        bob = math.sin(f * math.pi * 0.5) * 0.05
        fl = [0.24, 0.10, -0.24, -0.10][f]
        bl = [-0.24, -0.10, 0.24, 0.10][f]

        # Domed retro robot head with glowing cyclops/eye + coiled antenna
        add_part("sphere", (0, 0, 0.54 + bob), (0.30, 0.28, 0.28), mat=m_steel)
        add_cartoon_eye((0.18, -0.22, 0.56 + bob), 0.085, m_eye_b, m_eye_w)
        add_organic_limb([(0, 0, 0.78 + bob), (0, 0, 0.98 + bob)], [0.025, 0.025], mat=m_copper)
        add_part("sphere", (0, 0, 1.02 + bob), (0.075, 0.075, 0.075), mat=m_eye)

        # Rounded barrel chest + wind-up key on back
        add_part("sphere", (0, 0, 0.08 + bob), (0.34, 0.30, 0.36), mat=m_copper)
        add_part("torus", (-0.38, 0, 0.12 + bob), (0.14, 0.08, 0.14), (90, 0, 0), mat=m_steel)
        # Organic articulated robot arms & legs
        add_organic_limb([(0.04, -0.28, 0.20 + bob), (0.04 - fl * 0.6, -0.32, -0.04 + bob)], [0.08, 0.07], mat=m_steel)
        add_organic_limb([(-0.04, 0.28, 0.20 + bob), (-0.04 + fl * 0.6, 0.32, -0.04 + bob)], [0.08, 0.07], mat=m_steel)
        add_organic_limb([(0.04, -0.13, -0.20), (0.04 + fl, -0.13, -0.74)], [0.095, 0.075], mat=m_steel)
        add_part("sphere", (0.10 + fl, -0.13, -0.80), (0.15, 0.10, 0.085), mat=m_copper)
        add_organic_limb([(-0.02, 0.13, -0.20), (-0.02 + bl, 0.13, -0.74)], [0.095, 0.075], mat=m_steel)
        add_part("sphere", (0.04 + bl, 0.13, -0.80), (0.15, 0.10, 0.085), mat=m_copper)
        render_to(f"guardian_robot_{f}.png")

    # 2. Cold Room Cartoon Penguin
    for f in range(4):
        clear_scene()
        setup_render(SPRITE_RES, SPRITE_RES, 2.35)
        m_black = make_mat("PBlack", (0.14, 0.16, 0.24), 0.08, 0.42, ink_rim=0.45)
        m_white = make_mat("PWhite", (0.96, 0.97, 1.00), 0.05, 0.45, ink_rim=0.25)
        m_orange = make_mat("POrange", (0.98, 0.58, 0.10), 0.1, 0.35, ink_rim=0.4)
        m_eye_b = make_mat("PEyeB", (0.06, 0.08, 0.12), 0.1, 0.2, ink_rim=0.0)
        waddle = math.sin(f * math.pi * 0.5) * 8.0
        fl = [0.18, 0.06, -0.18, -0.06][f]
        add_part("sphere", (0, 0, -0.04), (0.42, 0.36, 0.54), (0, waddle, 0), mat=m_black)
        add_part("sphere", (0.14, -0.14, -0.08), (0.28, 0.24, 0.42), (0, waddle, 0), mat=m_white)
        add_part("sphere", (0.06, 0, 0.54), (0.30, 0.28, 0.28), mat=m_black)
        add_cartoon_eye((0.20, -0.20, 0.58), 0.07, m_eye_b, m_white)
        add_part("cone", (0.38, -0.06, 0.50), (0.10, 0.09, 0.20), (0, 90, 0), mat=m_orange)
        add_organic_limb([(0.0, -0.34, 0.14), (-0.08, -0.44, -0.18)], [0.09, 0.05], mat=m_black)
        add_part("sphere", (0.12 + fl, -0.14, -0.74), (0.16, 0.10, 0.065), mat=m_orange)
        add_part("sphere", (0.12 - fl, 0.14, -0.74), (0.16, 0.10, 0.065), mat=m_orange)
        render_to(f"guardian_penguin_{f}.png")

    # 3. Menagerie Cartoon Ostrich
    for f in range(4):
        clear_scene()
        setup_render(SPRITE_RES, SPRITE_RES, 2.35)
        m_feath = make_mat("Feath", (0.24, 0.82, 0.48), 0.08, 0.42, ink_rim=0.45)
        m_beak = make_mat("Beak", (0.98, 0.78, 0.18), 0.15, 0.32, ink_rim=0.45)
        m_eye_w = make_mat("OEyeW", (0.98, 0.98, 0.98), 0.0, 0.2, ink_rim=0.3)
        m_eye_b = make_mat("OEyeB", (0.08, 0.10, 0.16), 0.1, 0.2, ink_rim=0.0)
        fl = [0.24, 0.08, -0.24, -0.08][f]
        add_part("sphere", (-0.08, 0, -0.04), (0.44, 0.32, 0.32), mat=m_feath)
        add_organic_limb([(0.16, 0, 0.10), (0.28, 0, 0.42), (0.30, 0, 0.70)], [0.10, 0.075, 0.08], mat=m_feath)
        add_part("sphere", (0.34, 0, 0.74), (0.20, 0.18, 0.18), mat=m_feath)
        add_cartoon_eye((0.40, -0.14, 0.78), 0.06, m_eye_b, m_eye_w)
        add_part("cone", (0.58, 0, 0.72), (0.08, 0.08, 0.18), (0, 90, 0), mat=m_beak)
        add_organic_limb([(-0.04, -0.12, -0.26), (-0.04 + fl, -0.12, -0.76)], [0.06, 0.045], mat=m_beak)
        add_organic_limb([(-0.04, 0.12, -0.26), (-0.04 - fl, 0.12, -0.76)], [0.06, 0.045], mat=m_beak)
        render_to(f"guardian_creature_{f}.png")

    # 4. Mutant Rotary Telephone (Surreal Manic Miner classic)
    for f in range(4):
        clear_scene()
        setup_render(SPRITE_RES, SPRITE_RES, 2.35)
        m_phone = make_mat("Phone", (0.92, 0.18, 0.24), 0.25, 0.25, ink_rim=0.45)
        m_dial = make_mat("Dial", (0.96, 0.96, 0.98), 0.15, 0.22, ink_rim=0.3)
        m_boots = make_mat("PBoots", (0.18, 0.14, 0.12), 0.2, 0.4, ink_rim=0.5)
        hop = abs(math.sin(f * math.pi * 0.5)) * 0.14
        fl = [0.20, 0.08, -0.20, -0.08][f]
        add_part("sphere", (0, 0, 0.02 + hop), (0.44, 0.38, 0.28), mat=m_phone)
        add_part("cylinder", (0, -0.28, 0.04 + hop), (0.20, 0.20, 0.08), (90, 0, 0), mat=m_dial)
        add_organic_limb([(0, -0.38, 0.34 + hop * 1.3), (0, 0, 0.52 + hop * 1.3), (0, 0.38, 0.34 + hop * 1.3)], [0.09, 0.08, 0.09], mat=m_phone)
        add_part("sphere", (0, -0.42, 0.32 + hop * 1.3), (0.15, 0.15, 0.15), mat=m_phone)
        add_part("sphere", (0, 0.42, 0.32 + hop * 1.3), (0.15, 0.15, 0.15), mat=m_phone)
        add_organic_limb([(0, -0.14, -0.16), (fl, -0.14, -0.72)], [0.07, 0.055], mat=m_boots)
        add_organic_limb([(0, 0.14, -0.16), (-fl, 0.14, -0.72)], [0.07, 0.055], mat=m_boots)
        render_to(f"guardian_phone_{f}.png")

    # 5. Vertical Amoebatron (glowing alien jellyfish)
    for f in range(4):
        clear_scene()
        setup_render(SPRITE_RES, SPRITE_RES, 2.35)
        m_alien = make_mat("Alien", (0.88, 0.26, 0.92), 0.2, 0.18, (0.88, 0.26, 0.92), 1.4, ink_rim=0.4)
        m_nuc = make_mat("Nucleus", (0.25, 0.98, 0.85), 0.1, 0.1, (0.25, 0.98, 0.85), 2.5, ink_rim=0.0)
        stretch = 1.0 + math.sin(f * math.pi * 0.5) * 0.14
        add_part("sphere", (0, 0, 0.22), (0.56 / stretch, 0.48 / stretch, 0.44 * stretch), mat=m_alien)
        add_part("sphere", (0, -0.25, 0.24), (0.20, 0.20, 0.20), mat=m_nuc)
        for idx, tx in enumerate((-0.34, -0.11, 0.11, 0.34)):
            wave = math.sin(f * math.pi * 0.5 + idx) * 0.12
            add_organic_limb([(tx, 0, -0.05), (tx + wave, 0, -0.36), (tx - wave, 0, -0.68)], [0.07, 0.05, 0.025], mat=m_alien)
        render_to(f"guardian_v_{f}.png")

    # 6. Reactor Drone
    for f in range(4):
        clear_scene()
        setup_render(SPRITE_RES, SPRITE_RES, 2.35)
        m_core = make_mat("RCore", (0.98, 0.72, 0.14), 0.3, 0.2, (0.98, 0.72, 0.14), 2.2, ink_rim=0.2)
        m_ring = make_mat("RRing", (0.24, 0.28, 0.34), 0.85, 0.25, ink_rim=0.4)
        add_part("sphere", (0, 0, 0), (0.38, 0.38, 0.38), mat=m_core)
        add_part("torus", (0, 0, 0), (0.68, 0.68, 0.68), (65, f * 45, 0), mat=m_ring)
        add_part("torus", (0, 0, 0), (0.68, 0.68, 0.68), (-65, -f * 45, 0), mat=m_ring)
        render_to(f"guardian_reactor_{f}.png")

    # Eugene (bespectacled floating cyber-head)
    for f in range(2):
        clear_scene()
        setup_render(SPRITE_RES, SPRITE_RES, 2.35)
        m_head = make_mat("Eugene", (0.86, 0.90, 0.96), 0.55, 0.22, ink_rim=0.45)
        m_eye = make_mat("Eye", (1.0, 0.18, 0.20), 0.1, 0.1, (1.0, 0.18, 0.20), 2.8 + f * 1.8, ink_rim=0.0)
        m_rim = make_mat("ERim", (0.16, 0.18, 0.24), 0.8, 0.25, ink_rim=0.3)
        add_part("sphere", (0, 0, 0.14), (0.54, 0.50, 0.62), mat=m_head)
        add_part("torus", (-0.20, -0.44, 0.22), (0.16, 0.16, 0.16), (90, 0, 0), mat=m_rim)
        add_part("torus", (0.20, -0.44, 0.22), (0.16, 0.16, 0.16), (90, 0, 0), mat=m_rim)
        add_part("sphere", (-0.20, -0.48, 0.22), (0.11, 0.11, 0.11), mat=m_eye)
        add_part("sphere", (0.20, -0.48, 0.22), (0.11, 0.11, 0.11), mat=m_eye)
        add_organic_limb([(-0.24, -0.40, -0.18), (0, -0.44, -0.24), (0.24, -0.40, -0.18)], [0.05, 0.05, 0.05], mat=m_eye)
        render_to(f"boss_eugene_{f}.png")

    # Kong Beast
    for f in range(4):
        clear_scene()
        setup_render(SPRITE_RES, SPRITE_RES, 2.4)
        m_fur = make_mat("Kong", (0.32, 0.18, 0.12), 0.05, 0.72, ink_rim=0.5)
        m_face = make_mat("Face", (0.86, 0.64, 0.48), 0.0, 0.5, ink_rim=0.35)
        m_eye = make_mat("KEye", (1.0, 0.85, 0.2), 0.1, 0.1, (1.0, 0.85, 0.2), 1.8, ink_rim=0.0)
        rot_z = 0 if f < 2 else (f - 1) * 40
        add_part("sphere", (0, 0, 0), (0.60, 0.48, 0.58), (0, 0, rot_z), mat=m_fur)
        add_part("sphere", (0, -0.36, 0.26), (0.34, 0.24, 0.30), (0, 0, rot_z), mat=m_face)
        add_part("sphere", (-0.12, -0.56, 0.32), (0.06, 0.06, 0.06), mat=m_eye)
        add_part("sphere", (0.12, -0.56, 0.32), (0.06, 0.06, 0.06), mat=m_eye)
        arm_z = 0.28 if f % 2 == 0 else -0.16
        add_organic_limb([(-0.46, 0, 0.18), (-0.72, 0, arm_z)], [0.16, 0.14], mat=m_fur)
        add_organic_limb([(0.46, 0, 0.18), (0.72, 0, arm_z)], [0.16, 0.14], mat=m_fur)
        render_to(f"boss_kong_{f}.png")

    # Skylab
    for f in range(4):
        clear_scene()
        setup_render(SPRITE_RES, SPRITE_RES, 2.4)
        m_sat = make_mat("Skylab", (0.78, 0.82, 0.88), 0.88, 0.18, ink_rim=0.35)
        m_panel = make_mat("Panel", (0.16, 0.42, 0.92), 0.5, 0.15, ink_rim=0.35)
        m_fire = make_mat("Fire", (1.0, 0.45, 0.1), 0.1, 0.1, (1.0, 0.45, 0.1), 2.5 if f > 0 else 0.0, ink_rim=0.0)
        spread = f * 0.24
        add_part("cylinder", (0, 0, 0), (0.28, 0.28, 0.56), (0, 0, f * 22), mat=m_sat if f == 0 else m_fire)
        add_part("cube", (-0.62 - spread, 0, 0), (0.36, 0.06, 0.26), mat=m_panel)
        add_part("cube", (0.62 + spread, 0, 0), (0.36, 0.06, 0.26), mat=m_panel)
        render_to(f"boss_skylab_{f}.png")

    # Swordfish ending emblem
    clear_scene()
    setup_render(SPRITE_RES * 2, SPRITE_RES, 2.8)
    m_silver = make_mat("Swordfish", (0.88, 0.92, 0.98), 0.92, 0.15, ink_rim=0.35)
    add_part("sphere", (0, 0, 0), (0.95, 0.25, 0.28), mat=m_silver)
    add_part("cone", (1.15, 0, 0.04), (0.08, 0.08, 0.55), (0, 90, 0), mat=m_silver)
    add_part("cone", (-0.1, 0, 0.38), (0.16, 0.06, 0.32), (0, -20, 0), mat=m_silver)
    render_to("ending_swordfish.png")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    render_willy()
    render_tiles()
    render_items_and_portal()
    render_guardians_and_bosses()
    print(f"Rendered organic cartoon 4x Blender HD sprites -> {OUT_DIR}")


if __name__ == "__main__":
    main()

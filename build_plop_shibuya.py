#!/usr/bin/env python3
"""
Headless Blender generator for a <480 KB minified ASCII STL GitHub README block.

Usage:
  blender -b -P build_plop_shibuya.py -- \
      --font ./UnifrakturMaguntia.ttf \
      --text "PLOP" \
      --out ./plop_shibuya.stl \
      --max-kb 475

Optional heightmap displacement on the street/facade base:
  blender -b -P build_plop_shibuya.py -- \
      --font ./FetteFraktur.ttf \
      --heightmap ./depth.png \
      --out ./plop_shibuya.stl
"""

import argparse
import math
import os
import sys
import bpy
import bmesh
from mathutils import Vector, Matrix


def parse_args():
    argv = sys.argv
    argv = argv[argv.index("--") + 1 :] if "--" in argv else []
    p = argparse.ArgumentParser(description="Headless Shibuya PLOP ASCII STL builder")
    p.add_argument("--font", type=str, default="", help="Path to Fraktur/Vyaz .ttf/.otf")
    p.add_argument("--text", type=str, default="PLOP", help="Signage text (e.g. PLOP or ПЛОП)")
    p.add_argument("--heightmap", type=str, default="", help="Optional grayscale depth map PNG/EXR")
    p.add_argument("--out", type=str, default="plop_shibuya.stl", help="Output ASCII STL path")
    p.add_argument("--max-kb", type=int, default=475, help="Hard ceiling in KiB (1024-byte blocks)")
    p.add_argument("--canyon-faces", type=int, default=2400, help="Target triangle count for architecture")
    p.add_argument("--sign-faces", type=int, default=2500, help="Target triangle count for neon sign")
    return p.parse_args(argv)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def new_mesh_obj(name: str, bm: bmesh.types.BMesh, collection=None) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    col = collection or bpy.context.scene.collection
    col.objects.link(obj)
    return obj


def add_bm_box(bm: bmesh.types.BMesh, center: tuple, size: tuple, yaw: float = 0.0):
    sx, sy, sz = size
    mat = (
        Matrix.Translation(Vector(center))
        @ Matrix.Rotation(yaw, 4, "Z")
        @ Matrix.Diagonal(Vector((sx, sy, sz, 1.0)))
    )
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def add_bm_frustum(bm: bmesh.types.BMesh, center: tuple, r1: float, r2: float, depth: float, segs: int = 6):
    mat = Matrix.Translation(Vector(center))
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=True,
        segments=segs,
        radius1=r1,
        radius2=r2,
        depth=depth,
        matrix=mat,
    )


def build_procedural_canyon(heightmap_path: str = "") -> bpy.types.Object:
    """Builds the Shibuya corner block, recessed mullions, scramble crossings, spinners, and rain."""
    bm = bmesh.new()

    # 1. Street bed + corner sidewalk apron
    if heightmap_path and os.path.isfile(heightmap_path):
        # Subdivided relief base if user supplies a depth map
        bmesh.ops.create_grid(
            bm, x_segments=96, y_segments=96, size=18.0,
            matrix=Matrix.Translation(Vector((0.0, 0.0, 0.0)))
        )
    else:
        add_bm_box(bm, (0.0, 0.0, -0.35), (36.0, 32.0, 0.7))

    add_bm_box(bm, (0.0, 5.8, 0.18), (22.0, 17.5, 0.36))

    # 2. Shibuya Scramble intersecting zebra bars (raised relief catches oblique camera light)
    for i in range(-5, 6):
        add_bm_box(bm, (i * 1.4, -7.8, 0.05), (0.78, 4.4, 0.09))
    for i in range(-4, 5):
        add_bm_box(bm, (-13.4, i * 1.4 - 1.2, 0.05), (4.2, 0.78, 0.09))
    for i in range(-5, 5):
        add_bm_box(bm, (i * 1.3 + 2.2, -i * 1.1 - 6.2, 0.06), (0.72, 3.6, 0.09), yaw=0.72)

    # 3. Hero Shibuya junction building with deep window bays & angled louvers behind the sign
    add_bm_box(bm, (0.0, 7.2, 4.6), (16.2, 11.2, 9.2))
    for fz in (1.8, 3.8, 5.8, 7.8):
        add_bm_box(bm, (0.0, 1.42, fz), (16.6, 0.55, 0.42))
    for cx in range(-7, 8, 2):
        add_bm_box(bm, (cx, 1.45, 4.6), (0.36, 0.48, 8.8))
    # Angled dark shadow louvers behind the rooftop neon frame for high normal contrast
    for lz in [9.4 + k * 0.65 for k in range(11)]:
        add_bm_box(bm, (0.0, 2.35, lz), (15.8, 0.55, 0.22))

    # 4. Stepped brutalist high-rise core behind hero corner
    add_bm_box(bm, (1.2, 11.8, 14.8), (11.6, 7.2, 29.6))
    for z in range(11, 29, 2):
        add_bm_box(bm, (1.2, 8.05, z), (11.0, 0.38, 0.36))

    # 5. Flanking street-canyon towers + projecting vertical blade signs
    for side in (-1, 1):
        add_bm_box(bm, (side * 15.6, 3.8, 11.2), (5.2, 19.0, 22.4))
        for idx, bz in enumerate((5.2, 9.8, 14.6, 18.8)):
            add_bm_box(bm, (side * 12.3, -2.5 + idx * 3.1, bz), (1.45, 0.34, 3.5))
            # Blade mounting brackets
            add_bm_box(bm, (side * 12.8, -2.5 + idx * 3.1, bz + 1.1), (0.8, 0.16, 0.16))
            add_bm_box(bm, (side * 12.8, -2.5 + idx * 3.1, bz - 1.1), (0.8, 0.16, 0.16))

    # 6. Open steel scaffold truss supporting the PLOP tubes
    sy = 1.45
    for gx in range(-7, 9, 2):
        add_bm_box(bm, (gx, sy + 0.45, 12.6), (0.16, 0.16, 7.4))
        add_bm_box(bm, (gx, sy + 1.15, 12.6), (0.14, 1.4, 0.14))
    for gz in (9.3, 11.0, 12.7, 14.4, 16.1):
        add_bm_box(bm, (0.0, sy + 0.45, gz), (15.6, 0.15, 0.15))

    # 7. Two banked spinners slicing through the canyon
    for sx, py, sz, yaw in ((-8.4, -3.6, 11.0, -0.38), (9.2, -2.2, 13.6, 2.68)):
        add_bm_box(bm, (sx, py, sz), (2.9, 1.35, 0.52), yaw=yaw)
        add_bm_box(bm, (sx, py, sz + 0.34), (1.45, 0.88, 0.34), yaw=yaw)
        add_bm_box(bm, (sx - 0.95 * math.cos(yaw), py - 0.95 * math.sin(yaw), sz - 0.08), (0.85, 1.75, 0.34), yaw=yaw)

    # 8. Umbrella pedestrians + hexagonal puddle ripples on the crossing
    peds = [(-6.2, -8.2), (-2.4, -6.6), (1.4, -9.4), (5.0, -7.1), (-9.8, -4.6), (7.6, -5.8)]
    for px, py in peds:
        add_bm_box(bm, (px, py, 0.85), (0.42, 0.32, 1.7))
        add_bm_frustum(bm, (px, py, 1.92), r1=0.98, r2=0.08, depth=0.38, segs=6)
        for seg in range(6):
            ang = seg * (math.pi / 3.0)
            add_bm_box(
                bm,
                (px + math.cos(ang) * 1.15, py + math.sin(ang) * 1.15, 0.02),
                (0.52, 0.09, 0.03),
                yaw=ang,
            )

    # 9. Slanted 3D rainfall shards (clearing the camera sightline right in front of PLOP)
    for i in range(110):
        rx = ((i * 37) % 300) / 10.0 - 15.0
        ry = ((i * 73) % 240) / 10.0 - 13.0
        rz = ((i * 53) % 195) / 10.0 + 1.8
        if -8.8 < rx < 8.8 and -1.2 < ry < 3.2 and 8.4 < rz < 16.8:
            continue
        add_bm_box(bm, (rx, ry, rz), (0.045, 0.045, 1.2), yaw=0.22)

    canyon_obj = new_mesh_obj("ShibuyaCanyon", bm)

    if heightmap_path and os.path.isfile(heightmap_path):
        tex = bpy.data.textures.new("DepthTex", type="IMAGE")
        tex.image = bpy.data.images.load(heightmap_path)
        disp = canyon_obj.modifiers.new("DepthDisplace", type="DISPLACE")
        disp.texture = tex
        disp.strength = 2.2
        disp.mid_level = 0.5

    return canyon_obj


def build_neon_sign(font_path: str, text: str, target_faces: int) -> bpy.types.Object:
    """
    Extrudes a dual-layered beveled neon tube sign from a TTF/OTF font:
      - Outer glass tube: wide round bevel profile sitting proud of the truss
      - Inner core filament: narrow forward-offset curve to create blackletter inline neon depth
    """
    vfont = None
    if font_path and os.path.isfile(font_path):
        vfont = bpy.data.fonts.load(font_path)
    else:
        print(
            "[WARN] No --font provided or file missing; using Blender built-in font. "
            "Pass --font /path/to/UnifrakturMaguntia.ttf or a Vyaz/Fraktur .ttf for authentic blackletter.",
            file=sys.stderr,
        )

    objs = []
    # Layer 0: Outer thick neon glass envelope | Layer 1: Proud inner filament tube
    specs = [
        ("NeonOuter", 0.14, 0.09, 2, 0.0),
        ("NeonFilament", 0.05, 0.035, 1, -0.16),
    ]

    for name, extrude, bevel_depth, bevel_res, y_offset in specs:
        curve = bpy.data.curves.new(name=name, type="FONT")
        curve.body = text
        if vfont:
            curve.font = vfont
        curve.align_x = "CENTER"
        curve.align_y = "BOTTOM"
        curve.size = 5.4
        curve.space_character = 1.06
        curve.extrude = extrude
        curve.bevel_depth = bevel_depth
        curve.bevel_resolution = bevel_res
        # Leave fill_mode = 'NONE' on the inner filament so ONLY the perimeter neon tube extrudes!
        if name == "NeonFilament":
            curve.fill_mode = "NONE"
            curve.extrude = 0.04
            curve.bevel_depth = 0.045
        else:
            curve.fill_mode = "BOTH"

        # Curve resolution controls spline segment density before beveling
        curve.resolution_u = 4

        obj = bpy.data.objects.new(name, curve)
        bpy.context.scene.collection.objects.link(obj)
        # Stand upright facing -Y (toward GitHub's default front-isometric camera)
        obj.rotation_euler = (math.radians(90.0), 0.0, 0.0)
        obj.location = (0.0, 1.15 + y_offset, 9.3)

        # Convert FONT curve -> Mesh
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.convert(target="MESH")
        obj.select_set(False)
        objs.append(obj)

    # Join outer + inner neon tubing into one sign mesh
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    sign_obj = objs[0]

    # Planar-dissolve flat coplanar caps first, then decimate gently to preserve glyph silhouettes
    planar = sign_obj.modifiers.new("PlanarClean", type="DECIMATE")
    planar.decimate_type = "DISSOLVE"
    planar.angle_limit = math.radians(4.0)

    tri_mod = sign_obj.modifiers.new("Triangulate", type="TRIANGULATE")
    tri_mod.quad_method = "BEAUTY"

    # Evaluate face count and apply collapse ratio only if font curves exceeded budget
    deps = bpy.context.evaluated_depsgraph_get()
    eval_mesh = sign_obj.evaluated_get(deps).to_mesh()
    current_tris = sum(len(p.vertices) - 2 for p in eval_mesh.polygons)
    sign_obj.evaluated_get(deps).to_mesh_clear()

    if current_tris > target_faces and current_tris > 0:
        collapse = sign_obj.modifiers.new("SignBudget", type="DECIMATE")
        collapse.decimate_type = "COLLAPSE"
        collapse.ratio = max(0.08, target_faces / float(current_tris))

    return sign_obj


def apply_canyon_decimation(canyon_obj: bpy.types.Object, target_faces: int):
    planar = canyon_obj.modifiers.new("PlanarWalls", type="DECIMATE")
    planar.decimate_type = "DISSOLVE"
    planar.angle_limit = math.radians(2.0)

    deps = bpy.context.evaluated_depsgraph_get()
    eval_mesh = canyon_obj.evaluated_get(deps).to_mesh()
    current_tris = sum(len(p.vertices) - 2 for p in eval_mesh.polygons)
    canyon_obj.evaluated_get(deps).to_mesh_clear()

    if current_tris > target_faces and current_tris > 0:
        collapse = canyon_obj.modifiers.new("CanyonBudget", type="DECIMATE")
        collapse.decimate_type = "COLLAPSE"
        collapse.ratio = max(0.05, target_faces / float(current_tris))


def fmt(val: float, decimals: int = 2) -> str:
    s = f"{val:.{decimals}f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def serialize_minified_ascii_stl(objects: list[bpy.types.Object], decimals: int = 2) -> tuple[str, int]:
    """
    Extracts evaluated world-space triangles from objects and formats the tightest
    valid ASCII STL representation accepted by GitHub's viewscreen Three.js loader.
    """
    deps = bpy.context.evaluated_depsgraph_get()
    lines = ["solid plop"]
    tri_count = 0

    for obj in objects:
        eval_obj = obj.evaluated_get(deps)
        mesh = eval_obj.to_mesh()
        mesh.calc_loop_triangles()
        mat = eval_obj.matrix_world
        verts = mesh.vertices

        for tri in mesh.loop_triangles:
            v0 = mat @ verts[tri.vertices[0]].co
            v1 = mat @ verts[tri.vertices[1]].co
            v2 = mat @ verts[tri.vertices[2]].co
            n = (v1 - v0).cross(v2 - v0)
            if n.length_squared < 1e-12:
                continue
            n.normalize()

            lines.append(f"facet normal {fmt(n.x, decimals)} {fmt(n.y, decimals)} {fmt(n.z, decimals)}")
            lines.append("outer loop")
            lines.append(f"vertex {fmt(v0.x, decimals)} {fmt(v0.y, decimals)} {fmt(v0.z, decimals)}")
            lines.append(f"vertex {fmt(v1.x, decimals)} {fmt(v1.y, decimals)} {fmt(v1.z, decimals)}")
            lines.append(f"vertex {fmt(v2.x, decimals)} {fmt(v2.y, decimals)} {fmt(v2.z, decimals)}")
            lines.append("endloop")
            lines.append("endfacet")
            tri_count += 1

        eval_obj.to_mesh_clear()

    lines.append("endsolid plop\n")
    return "\n".join(lines), tri_count


def main():
    args = parse_args()
    max_bytes = args.max_kb * 1024

    reset_scene()
    canyon = build_procedural_canyon(args.heightmap)
    apply_canyon_decimation(canyon, args.canyon_faces)
    sign = build_neon_sign(args.font, args.text, args.sign_faces)

    # Ratchet decimation down automatically if ASCII byte size exceeds --max-kb
    stl_text, tris = serialize_minified_ascii_stl([canyon, sign], decimals=2)
    attempt = 0
    while len(stl_text.encode("ascii")) > max_bytes and attempt < 6:
        attempt += 1
        over_ratio = max_bytes / float(len(stl_text.encode("ascii"))) * 0.94
        for obj in (canyon, sign):
            mod = obj.modifiers.get("Ratchet") or obj.modifiers.new("Ratchet", type="DECIMATE")
            mod.decimate_type = "COLLAPSE"
            mod.ratio = mod.ratio * over_ratio if attempt > 1 else over_ratio
        stl_text, tris = serialize_minified_ascii_stl([canyon, sign], decimals=2)

    out_abs = os.path.abspath(args.out)
    with open(out_abs, "w", encoding="ascii") as f:
        f.write(stl_text)

    kb = len(stl_text.encode("ascii")) / 1024.0
    print(f"[OK] Wrote {out_abs} | {tris} triangles | {kb:.1f} KiB (limit: {args.max_kb} KiB)")


if __name__ == "__main__":
    main()
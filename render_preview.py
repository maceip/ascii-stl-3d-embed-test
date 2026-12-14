"""
Headless preview of a generated STL from roughly the reference photo's
street-level camera, shaded like GitHub's viewer (one matte slate material,
light from the camera).

  /Applications/Blender.app/Contents/MacOS/Blender -b -P render_preview.py -- \
      plop_shibuya.stl preview.png [--up z|y] [--view github|street|sign|orbit]
"""
import math
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
stl_path, out_path = argv[0], argv[1]
up = argv[argv.index("--up") + 1] if "--up" in argv else "z"
view = argv[argv.index("--view") + 1] if "--view" in argv else "street"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.stl_import(filepath=stl_path, up_axis="Y" if up == "y" else "Z", forward_axis="NEGATIVE_Z" if up == "y" else "Y")
obj = bpy.context.selected_objects[0]

# Bounds in world space (generator writes 1/20-unit integers)
pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
size = hi - lo
scale = 20.0 if size.length > 300 else 1.0  # back to scene units for camera placement

scene = bpy.context.scene
cam_data = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
if view == "github":
    # Mirror GitHub's viewscreen STL viewer (3dMarkdown bundle): it re-seats the
    # geometry with x/y centred and min z = 0, places a fov-50 camera at
    # (0, -1/2, 1).normalised * 5 * bounding-sphere radius in THOSE coordinates
    # (not relative to the centre), and looks at the bounding-box centre.
    me = obj.data
    vs = [obj.matrix_world @ v.co for v in me.vertices]
    c = (lo + hi) / 2
    r = max((v - c).length for v in vs)
    seat = Vector((c.x, c.y, lo.z))
    cam_data.sensor_fit = "VERTICAL"
    cam_data.angle_y = math.radians(50)
    target = c
    cam.location = seat + Vector((0.0, -0.5, 1.0)).normalized() * 5 * r
    scene.render.resolution_x, scene.render.resolution_y = 582, 500
elif view == "street":
    cam_data.lens = 14
    cam.location = Vector((1.5, -30.0, 2.2)) * scale
    target = Vector((2.0, 10.0, 19.0)) * scale
elif view == "sign":
    cam_data.lens = 35
    cam.location = Vector((0.0, -22.0, 24.0)) * scale
    target = Vector((0.0, 6.0, 25.0)) * scale
else:
    cam_data.lens = 24
    cam.location = Vector((-55.0, -75.0, 45.0)) * scale
    target = Vector((0.0, 8.0, 14.0)) * scale
if view == "github":
    from mathutils import Matrix
    fwd = (target - cam.location).normalized()
    right = fwd.cross(Vector((0.0, 1.0, 0.0))).normalized()
    upv = right.cross(fwd)
    cam.matrix_world = Matrix((
        (right.x, upv.x, -fwd.x, cam.location.x),
        (right.y, upv.y, -fwd.y, cam.location.y),
        (right.z, upv.z, -fwd.z, cam.location.z),
        (0, 0, 0, 1)))
else:
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
cam_data.clip_end = 10000 * scale

if view == "github":
    # Light like the viewer: one white light at the camera + dim ambient,
    # Phong-ish blue (#4183C4) material, and its dark wireframe floor grid
    # (PlaneGeometry 10n x 10n units, n = min(ceil(2.2 r / 10) + 10, 100), at min z).
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = eng
            break
        except TypeError:
            pass
    mat = bpy.data.materials.new("gh")
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0x41 / 255, 0x83 / 255, 0xC4 / 255, 1)
    bsdf.inputs["Roughness"].default_value = 0.45
    obj.data.materials.append(mat)
    ld = bpy.data.lights.new("cam_light", "SUN")
    ld.energy = 3.0
    lo_ = bpy.data.objects.new("cam_light", ld)
    scene.collection.objects.link(lo_)
    lo_.matrix_world = cam.matrix_world
    n = min(math.ceil(1.1 * 2 * r / 10) + 10, 100)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=n, y_subdivisions=n, size=10 * n,
                                    location=(seat.x, seat.y, seat.z - 0.001))
    grid = bpy.context.active_object
    wf = grid.modifiers.new("wf", "WIREFRAME")
    wf.thickness = max(r / 900, 0.5)
    gm = bpy.data.materials.new("grid")
    gm.use_nodes = True
    gb = next(n_ for n_ in gm.node_tree.nodes if n_.type == "BSDF_PRINCIPLED")
    gb.inputs["Base Color"].default_value = (0.2, 0.2, 0.2, 1)
    grid.data.materials.append(gm)
    world = bpy.data.worlds.new("w")
    scene.world = world
    world.color = (1, 1, 1)
    world.use_nodes = True
    bg = next(n_ for n_ in world.node_tree.nodes if n_.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (1, 1, 1, 1)
    bg.inputs["Strength"].default_value = 0.25
    scene.view_settings.view_transform = "Standard"
else:
    scene.render.engine = "BLENDER_WORKBENCH"
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "SINGLE"
    shading.single_color = (0.36, 0.42, 0.52)
    shading.show_cavity = False
    world = bpy.data.worlds.new("w")
    scene.world = world
    world.color = (0.05, 0.05, 0.06)
if view != "github":
    scene.render.resolution_x = 1360
    scene.render.resolution_y = 765
scene.render.filepath = out_path
bpy.ops.render.render(write_still=True)
print(f"[preview] wrote {out_path}")

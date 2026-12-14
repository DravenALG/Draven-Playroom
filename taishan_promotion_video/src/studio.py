"""Original small studio. Volleyball macro. Runs in bpy 4.3."""

import math as m
import os
from math import pi
from pathlib import Path

import bpy as b
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
out = root / "build" / os.getenv("STUDIO_DIR", "studio")
out.mkdir(parents=True, exist_ok=True)
b.ops.wm.read_factory_settings(use_empty=True)
s = b.context.scene
s.render.engine = "CYCLES"
s.render.threads_mode = "FIXED"
s.render.threads = 10
s.cycles.samples = 5
s.cycles.max_bounces = 2
s.cycles.use_denoising = True
s.cycles.use_adaptive_sampling = True
s.render.use_persistent_data = True
s.render.resolution_x = 1920
s.render.resolution_y = 1080
s.render.resolution_percentage = int(os.getenv("STUDIO_SIZE", "100"))
s.render.image_settings.file_format = "PNG"
s.render.image_settings.color_mode = "RGB"
s.render.image_settings.compression = 12
s.render.fps = 30
s.view_settings.view_transform = "AgX"
s.view_settings.look = "AgX - Medium High Contrast"
s.world = b.data.worlds.new("Ink")
s.world.color = (0.004, 0.007, 0.01)
try:
    c = b.context.preferences.addons["cycles"].preferences
    c.compute_device_type = "CUDA"
    c.get_devices()
    if os.getenv("FORCE_CPU") != "1" and any(d.type == "CUDA" for d in c.devices):
        s.cycles.device = "GPU"
        for d in c.devices:
            d.use = d.type == "CUDA"
except Exception as e:
    print(e)
print("RENDER", s.cycles.device, flush=True)


def scene_obj(name, data=None, parent=None):
    o = b.data.objects.new(name, data)
    s.collection.objects.link(o)
    if parent:
        o.parent = parent
    return o


cam = scene_obj("Makro", b.data.cameras.new("70mm"))
s.camera = cam
cam.data.type = "ORTHO"


def look(o, at=(0, 0, 0)):
    o.rotation_euler = (Vector(at) - o.location).to_track_quat("-Z", "Y").to_euler()


def light(name, loc, col, en, size):
    lamp = b.data.lights.new(name, "AREA")
    lamp.color = col
    lamp.energy = en
    lamp.shape = "DISK"
    lamp.size = size
    o = scene_obj(name, lamp)
    o.location = loc
    look(o)
    return o


key = light("Softbox", (-3, -2.55, 3.5), (1, 0.84, 0.6), 400, 2.1)
rim = light("Edge", (0.7, 1.9, 2.2), (0.57, 0.79, 1), 650, 1.45)
fill = light("Bounce", (2.9, -2.8, 0.2), (0.35, 0.6, 1), 58, 3.5)


def material(name, color, scale, strength, rough, clay=False):
    mat = b.data.materials.new(name)
    mat.use_nodes = True
    n = mat.node_tree.nodes
    link = mat.node_tree.links.new
    bs = n.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (*color, 1)
    bs.inputs["Roughness"].default_value = rough
    coord = n.new("ShaderNodeTexCoord")
    coord.location = (-900, 0)
    tex = n.new("ShaderNodeTexNoise" if clay else "ShaderNodeTexVoronoi")
    tex.location = (-700, 0)
    link(coord.outputs["Object"], tex.inputs["Vector"])
    tex.inputs["Scale"].default_value = scale
    if not clay:
        tex.inputs["Randomness"].default_value = 0.78
    r = n.new("ShaderNodeValToRGB")
    r.location = (-480, 0)
    e0, e1 = r.color_ramp.elements
    e0.position = 0.24
    e1.position = 0.61
    e0.color = (1, 1, 1, 1)
    e1.color = (0, 0, 0, 1)
    link(tex.outputs[0], r.inputs["Fac"])
    bump = n.new("ShaderNodeBump")
    bump.location = (-120, 0)
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.005 if not clay else 0.002
    link(r.outputs[0], bump.inputs["Height"])
    link(bump.outputs["Normal"], bs.inputs["Normal"])
    return mat


def mesh(name, v, f, mat, parent):
    d = b.data.meshes.new(name)
    d.from_pydata(v, [], f)
    d.update()
    d.materials.append(mat)
    for p in d.polygons:
        p.use_smooth = True
    return scene_obj(name, d, parent)


mats = [
    material("Porcelain ivory", (0.68, 0.55, 0.39), 77, 0.53, 0.46),
    material("Deep indigo", (0.014, 0.047, 0.115), 77, 0.56, 0.43),
    material("Marigold", (0.95, 0.337, 0.015), 77, 0.48, 0.4),
]
ball = scene_obj("Volleyball")
b.ops.mesh.primitive_uv_sphere_add(segments=168, ring_count=86, radius=0.989)
core = b.context.object
core.parent = ball
core.data.materials.append(material("At seams", (0.025, 0.018, 0.01), 105, 0.34, 0.5))
for axis in range(3):
    for face in [-1, 1]:
        for band in range(3):
            v = []
            f = []
            n, mx = 38, 82
            for j in range(mx + 1):
                for i in range(n + 1):
                    a = (band + i / n) / 3
                    u = (a - 0.5) * pi * 0.5
                    w = (j / mx - 0.5) * pi * 0.5
                    q = [0, 0, 0]
                    q[axis] = face
                    q[(axis + 1) % 3] = m.tan(u)
                    q[(axis + 2) % 3] = m.tan(w)
                    d = min(i / n * 0.52, (n - i) / n * 0.52, j / mx * 1.57, (mx - j) / mx * 1.57)
                    p = Vector(q).normalized() * (1.0 - 0.011 * m.exp(-d * 125))
                    v.append(tuple(p))
                    if i * j:
                        h = len(v) - 1
                        faceids = (h - n - 2, h - n - 1, h, h - 1)
                        f.append(faceids if face == 1 else faceids[::-1])
            mesh(
                "Panel",
                v,
                f,
                mats[(axis + band) % 3],
                ball,
            )

# The camera always sees the upper crown of the ball. Every cut matches the radius of the coastal horizon.
s.frame_start = 1
s.frame_end = 60
cam.location = (0, -5, 0)
look(cam)
for k in range(60):
    u = k / 59
    scl = 0.81 - 0.18 * u
    cam.data.ortho_scale = scl
    ball.location = (0, 0, -1 - scl * 0.01125)
    ball.rotation_euler = (1.16 + u * 2.84, -0.36 + u * 1.32, 0.51 - 0.42 * u)
    key.location = (-3 + u * 2.7, -2.35, 1.7)
    look(key)
    rim.data.energy = 265
    for ob in (ball, key):
        for attr in ("location", "rotation_euler"):
            ob.keyframe_insert(data_path=attr, frame=k + 1)
    cam.data.keyframe_insert(data_path="ortho_scale", frame=k + 1)
s.frame_set(1)
s.render.filepath = "//studio/"
b.ops.wm.save_as_mainfile(filepath=str(out.parent / (out.name.capitalize() + ".blend")))
for k in [2, 33, 56] + list(range(60)):
    dest = out / f"{k:03}.png"
    if dest.exists():
        continue
    s.frame_set(k + 1)
    s.render.filepath = str(dest)
    b.ops.render.render(write_still=True)

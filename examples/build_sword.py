# SPDX-License-Identifier: GPL-3.0-or-later

import math
import os
import sys

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "examples/sword"
os.makedirs(OUT, exist_ok=True)

import bpy
import bmesh
from mathutils import Vector

BLADE_LEN = 0.75
BLADE_SEGS = 12
BLADE_W = 0.050
BLADE_W_TIP = 0.034
BLADE_T = 0.010
TIP_LEN = 0.035
GRIP_LEN = 0.22
GRIP_R = 0.021
GRIP_SEGS = 10
GUARD_W = 0.085
GUARD_H = 0.016
POMMEL_R = 0.028
C_STEEL = (198, 204, 212)
C_GOLD = (208, 172, 72)
C_LEATHER = (94, 62, 42)
C_BACK = (30, 30, 34)

def write_atlas(path):
    """256x256 atlas: TL=steel, TR=gold, BL=leather; rest dark. Pure bpy pixels."""
    size = 256
    img = bpy.data.images.new("sword_atlas", size, size)
    px = [0.0] * (size * size * 4)

    def put(px_x, px_y, rgb):
        i = ((size - 1 - px_y) * size + px_x) * 4
        px[i:i + 3] = [c / 255.0 for c in rgb]
        px[i + 3] = 1.0

    for y in range(size):
        for x in range(size):
            if x < 128 and y < 128:
                col = C_STEEL
            elif x >= 128 and y < 128:
                col = C_GOLD
            elif x < 128 and y >= 128:
                col = C_LEATHER
            else:
                col = C_BACK
            put(x, y, col)
    img.pixels = px
    img.filepath_raw = path
    img.file_format = "PNG"
    img.save()
    return img


REG_STEEL = (0.0, 0.5, 0.5, 1.0)
REG_GOLD = (0.5, 0.5, 1.0, 1.0)
REG_LEATHER = (0.0, 0.0, 0.5, 0.5)


def uv_faces(bm, faces, region):
    """Map every face's loops to the region's corner order (flat color per face)."""
    u0, v0, u1, v1 = region
    corners = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
    uv = bm.loops.layers.uv.verify()
    for f in faces:
        for i, loop in enumerate(f.loops):
            loop[uv].uv = corners[i % 4]


def ring(bm, z, w, t):
    """Diamond cross-section (blade profile) at height z."""
    return [bm.verts.new(p) for p in
            ((w, 0, z), (0, t, z), (-w, 0, z), (0, -t, z))]


def quad_strip(bm, lower, upper):
    faces = []
    n = len(lower)
    for i in range(n):
        faces.append(bm.faces.new((lower[i], lower[(i + 1) % n],
                                   upper[(i + 1) % n], upper[i])))
    return faces


def build_blade(bm, z0):
    """Extruded diamond profile with per-ring vertex tapering + collapsed tip."""
    faces_all = []
    prev = ring(bm, z0, BLADE_W, BLADE_T)
    for i in range(1, BLADE_SEGS + 1):
        f = i / BLADE_SEGS
        z = z0 + f * BLADE_LEN
        w = BLADE_W + (BLADE_W_TIP - BLADE_W) * f
        cur = ring(bm, z, w, BLADE_T)
        faces_all += quad_strip(bm, prev, cur)
        prev = cur
    tip = bm.verts.new((0, 0, z0 + BLADE_LEN + TIP_LEN))
    for i in range(4):
        faces_all.append(bm.faces.new((prev[i], prev[(i + 1) % 4], tip)))
    return faces_all


def build_guard_simple(bm, z0):
    """Simpler + exact: cube via 8 verts, bevel, return its faces by bbox."""
    mat_t = __import__("mathutils").Matrix.Translation((0, 0, z0))
    vs = [bm.verts.new(mat_t @ Vector((sx * GUARD_W, sy * GUARD_H, sz * GUARD_H)))
          for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
    f_idx = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 2, 6, 4), (1, 5, 7, 3), (0, 4, 5, 1), (2, 3, 7, 6)]
    faces = [bm.faces.new([vs[i] for i in idx]) for idx in f_idx]
    edges = set()
    for f in faces:
        edges.update(f.edges)
    bmesh.ops.bevel(bm, geom=list(edges) + list(faces), offset=0.003, segments=2, affect="EDGES")
    bm.faces.ensure_lookup_table()
    zmin, zmax = z0 - GUARD_H - 0.01, z0 + GUARD_H + 0.01
    return [f for f in bm.faces
            if zmin <= f.calc_center_median().z <= zmax
            and abs(f.calc_center_median().x) <= GUARD_W + 0.01
            and f.calc_center_median().y <= GUARD_H + 0.01]


def build_grip(bm):
    """Octagonal grip with slight waist: two cones + mid pinch via vertex edits."""
    ret = bmesh.ops.create_cone(bm, cap_ends=True, segments=GRIP_SEGS,
                                radius1=GRIP_R * 1.15, radius2=GRIP_R * 1.15,
                                depth=GRIP_LEN)
    verts = ret["verts"]
    bm.verts.ensure_lookup_table()
    seen, faces = set(), []
    for v in verts:
        for f in v.link_faces:
            if f not in seen:
                seen.add(f); faces.append(f)
    bmesh.ops.translate(bm, verts=verts, vec=(0, 0, 0))
    mid = [v for v in verts if abs(v.co.z) < GRIP_LEN * 0.05 and abs(abs(v.co.x) - GRIP_R) > 1e-6]
    bmesh.ops.scale(bm, vec=(0.85, 0.85, 1.0), verts=mid)
    return faces


def build_pommel(bm):
    ret = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=POMMEL_R)
    verts = ret["verts"]
    bmesh.ops.translate(bm, verts=verts, vec=(0, 0, -GRIP_LEN / 2 - POMMEL_R * 0.55))
    bm.verts.ensure_lookup_table()
    seen, faces = set(), []
    for v in verts:
        for f in v.link_faces:
            if f not in seen:
                seen.add(f); faces.append(f)
    return faces


def main():
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)

    bm = bmesh.new()
    blade_faces = build_blade(bm, GRIP_LEN / 2 + GUARD_H)
    guard_faces = build_guard_simple(bm, GRIP_LEN / 2 + GUARD_H * 0.4)
    grip_faces = build_grip(bm)
    pommel_faces = build_pommel(bm)

    uv_faces(bm, blade_faces, REG_STEEL)
    uv_faces(bm, guard_faces + pommel_faces, REG_GOLD)
    uv_faces(bm, grip_faces, REG_LEATHER)

    me = bpy.data.meshes.new("Sword")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("Sword", me)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    for p in me.polygons:
        p.use_smooth = True

    atlas = write_atlas(os.path.join(OUT, "sword_texture.png"))
    mat = bpy.data.materials.new("SwordMat")
    mat.use_nodes = True
    nt = mat.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = atlas
    nt.links.new(tex.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    me.materials.append(mat)

    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]; zs = [v.co.z for v in me.vertices]
    dims_cm = [round((max(xs) - min(xs)) * 100, 1), round((max(ys) - min(ys)) * 100, 1),
               round((max(zs) - min(zs)) * 100, 1)]
    assert 500 <= tris <= 2500, f"tri budget blown: {tris}"
    assert dims_cm[2] > 90, dims_cm

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "sword.blend"), compress=True)

    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "sword.fbx"),
                             axis_forward="-Z", axis_up="Y", apply_unit_scale=True,
                             use_selection=True, bake_space_transform=True)

    scene = bpy.context.scene
    scene.render.resolution_x = scene.render.resolution_y = 512
    scene.render.resolution_percentage = 100
    sun = bpy.data.objects.new("Key", bpy.data.lights.new("Key", "SUN"))
    scene.collection.objects.link(sun)
    sun.location, sun.rotation_euler, sun.data.energy = (1.5, -1.2, 1.6), (0.9, 0.25, 0.7), 3.0
    fill = bpy.data.objects.new("Fill", bpy.data.lights.new("Fill", "AREA"))
    scene.collection.objects.link(fill)
    fill.location, fill.data.energy, fill.data.size = (-1.2, -0.8, 0.9), 60, 1.5
    world = bpy.data.worlds.new("W"); scene.world = world; world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.05, 0.055, 0.065, 1)

    aim = bpy.data.objects.new("Aim", None)
    scene.collection.objects.link(aim)
    cam_data = bpy.data.cameras.new("Cam"); cam_data.lens = 55
    cam = bpy.data.objects.new("Cam", cam_data)
    scene.collection.objects.link(cam)
    cam.constraints.new("TRACK_TO").target = aim
    scene.camera = cam

    shots = {"iso": ((1.05, -1.05, 0.78), (0, 0, 0.38)),
             "guard": ((0.19, -0.19, 0.17), (0, 0, 0.125))}
    for name, (loc, look) in shots.items():
        cam.location = loc
        aim.location = look
        scene.render.filepath = os.path.join(OUT, "sword_%s.png" % name)
        bpy.ops.render.render(write_still=True)

    print("SWORD OK | tris=%d dims_cm=%s" % (tris, dims_cm))
    print("PARAMS: BLADE_LEN=%.2f BLADE_W=%.3f GRIP_LEN=%.2f GUARD_W=%.3f" %
          (BLADE_LEN, BLADE_W, GRIP_LEN, GUARD_W))


main()

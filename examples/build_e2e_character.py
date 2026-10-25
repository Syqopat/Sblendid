# E2E prototype: simple humanoid → IK leg rig → auto weights → 48-frame walk
# cycle → verified dump → MP4 preview. Proves the Sblendid vertical slice.
#
# Run (headless):
#   blender -b --python examples/build_e2e_character.py -- <out_dir>
#
# Produces in <out_dir>:
#   e2e_character.blend   the rigged+animated character
#   e2e_dump.json         scene_dump (rigging+animation+geometry+modifiers)
#   e2e_walk_preview.mp4  H.264 preview via anim_preview
#
# SPDX-License-Identifier: GPL-3.0-or-later

import math
import os
import sys

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "/tmp/sblendid_e2e"
os.makedirs(OUT, exist_ok=True)

import bpy  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "scripts"))


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def box(name, loc, scale, mat=None):
    bpy.ops.mesh.primitive_cube_add(location=loc, scale=scale)
    obj = bpy.context.active_object
    obj.name = name
    if mat:
        obj.data.materials.append(mat)
    return obj


def build_character():
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)

    mat = bpy.data.materials.new("CharMat")
    mat.use_nodes = True

    # --- meshes
    parts = {
        "pelvis": box("pelvis", (0, 0, 0.92), (0.16, 0.10, 0.08), mat),
        "torso": box("torso", (0, 0, 1.25), (0.14, 0.09, 0.25), mat),
        "head": None,
        "thigh.L": box("thigh.L", (0.12, 0, 0.65), (0.05, 0.05, 0.20), mat),
        "shin.L": box("shin.L", (0.12, 0, 0.265), (0.04, 0.04, 0.185), mat),
        "foot.L": box("foot.L", (0.12, 0.05, 0.045), (0.05, 0.08, 0.035), mat),
        "thigh.R": box("thigh.R", (-0.12, 0, 0.65), (0.05, 0.05, 0.20), mat),
        "shin.R": box("shin.R", (-0.12, 0, 0.265), (0.04, 0.04, 0.185), mat),
        "foot.R": box("foot.R", (-0.12, 0.05, 0.045), (0.05, 0.08, 0.035), mat),
        "upper_arm.L": box("upper_arm.L", (0.28, 0, 1.285), (0.035, 0.035, 0.165), mat),
        "fore_arm.L": box("fore_arm.L", (0.28, 0, 0.985), (0.03, 0.03, 0.135), mat),
        "upper_arm.R": box("upper_arm.R", (-0.28, 0, 1.285), (0.035, 0.035, 0.165), mat),
        "fore_arm.R": box("fore_arm.R", (-0.28, 0, 0.985), (0.03, 0.03, 0.135), mat),
    }
    bpy.ops.mesh.primitive_uv_sphere_add(location=(0, 0, 1.65), radius=0.12)
    head = bpy.context.active_object
    head.name = "head"
    head.data.materials.append(mat)
    parts["head"] = head

    # --- armature
    arm_data = bpy.data.armatures.new("WalkRig")
    arm = link(bpy.data.objects.new("WalkRig", arm_data))
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")

    def bone(name, head_p, tail_p, parent=None, deform=True):
        b = arm_data.edit_bones.new(name)
        b.head, b.tail = head_p, tail_p
        if parent:
            b.parent = arm_data.edit_bones[parent]
            b.use_connect = False
        b.use_deform = deform
        return b

    bone("root", (0, 0, 0.90), (0, 0, 1.00), deform=False)
    bone("spine", (0, 0, 1.00), (0, 0, 1.30), "root")
    bone("chest", (0, 0, 1.30), (0, 0, 1.50), "spine")
    bone("head_b", (0, 0, 1.50), (0, 0, 1.75), "chest", deform=False)
    for side in ("L", "R"):
        x = 0.12 if side == "L" else -0.12
        bone("thigh.%s" % side, (x, 0, 0.85), (x, 0, 0.45), "root")
        bone("shin.%s" % side, (x, 0, 0.45), (x, 0, 0.08), "thigh.%s" % side)
        bone("foot.%s" % side, (x, 0, 0.08), (x, 0.12, 0.02), "shin.%s" % side)
        xa = 0.28 if side == "L" else -0.28
        bone("upper_arm.%s" % side, (xa, 0, 1.45), (xa, 0, 1.12), "chest")
        bone("fore_arm.%s" % side, (xa, 0, 1.12), (xa, 0, 0.85), "upper_arm.%s" % side)
    bpy.ops.object.mode_set(mode="OBJECT")

    # IK targets (empties) at the ankles
    targets = {}
    for side in ("L", "R"):
        x = 0.12 if side == "L" else -0.12
        e = link(bpy.data.objects.new("ik.foot.%s" % side, None))
        e.location = (x, 0, 0.08)
        e.empty_display_size = 0.06
        pb = arm.pose.bones["shin.%s" % side]
        ik = pb.constraints.new("IK")
        ik.target = e
        ik.chain_count = 2
        targets[side] = e

    # auto weights (the "weight paint" step, API form)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in parts.values():
        obj.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")

    # head bone has no deform; bind head mesh to chest instead (auto did assign
    # via proximity; force the head mesh onto chest vertex group)
    vg = parts["head"].vertex_groups.get("chest")
    if vg is None:
        vg = parts["head"].vertex_groups.new(name="chest")
    for v in parts["head"].data.vertices:
        vg.add([v.index], 1.0, "REPLACE")

    return parts, arm, targets


def animate(arm, targets, frames=60, cycle=20):
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = frames
    scene.render.fps = 24

    for side in ("L", "R"):
        arm.pose.bones["thigh.%s" % side].rotation_mode = "XYZ"
        arm.pose.bones["shin.%s" % side].rotation_mode = "XYZ"
        arm.pose.bones["upper_arm.%s" % side].rotation_mode = "XYZ"
        arm.pose.bones["fore_arm.%s" % side].rotation_mode = "XYZ"
    arm.pose.bones["root"].rotation_mode = "XYZ"
    arm.pose.bones["chest"].rotation_mode = "XYZ"

    for f in range(1, frames + 1):
        t = ((f - 1) % cycle) / cycle * 2 * math.pi
        for side in ("L", "R"):
            ph = t if side == "L" else t + math.pi
            x0 = 0.12 if side == "L" else -0.12
            e = targets[side]
            # character faces +Y: stride swings along Y, not X
            e.location = (x0, 0.30 * math.sin(ph),
                          0.08 + 0.09 * max(0.0, math.cos(ph)))
            e.keyframe_insert("location", frame=f)
        pb = arm.pose.bones["root"]
        pb.location = (0, 0, 0.04 * abs(math.sin(t)))
        pb.rotation_euler = (0, 0, 0.05 * math.sin(t))
        pb.keyframe_insert("location", frame=f)
        pb.keyframe_insert("rotation_euler", frame=f)
        arm.pose.bones["chest"].rotation_euler = (0, 0, -0.06 * math.sin(t))
        arm.pose.bones["chest"].keyframe_insert("rotation_euler", frame=f)
        for side in ("L", "R"):
            sgn = 1.0 if side == "L" else -1.0
            arm.pose.bones["upper_arm.%s" % side].rotation_euler = (0.60 * sgn * math.sin(t), 0, 0)
            arm.pose.bones["upper_arm.%s" % side].keyframe_insert("rotation_euler", frame=f)
            arm.pose.bones["fore_arm.%s" % side].rotation_euler = (0.25 + 0.20 * sgn * math.sin(t), 0, 0)
            arm.pose.bones["fore_arm.%s" % side].keyframe_insert("rotation_euler", frame=f)

    # ground plane
    ground = box("ground", (0, 0, -0.02), (3.0, 3.0, 0.02))
    ground_mat = bpy.data.materials.new("GroundMat")
    ground_mat.use_nodes = True
    ground_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.35, 0.38, 0.42, 1.0)
    ground.data.materials.append(ground_mat)

    # camera frames the whole character, tracks an aim point
    aim = link(bpy.data.objects.new("CameraAim", None))
    aim.location = (0, 0, 0.95)
    bpy.ops.object.camera_add(location=(2.9, -3.4, 1.7))
    cam = bpy.context.active_object
    track = cam.constraints.new("TRACK_TO")
    track.target = aim
    scene.camera = cam
    # two suns: key + soft fill so the silhouette reads on both sides
    sun = link(bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")))
    sun.location = (3, -2, 4)
    sun.rotation_euler = (0.8, 0.2, 0.6)
    sun.data.energy = 4.0
    fill = link(bpy.data.objects.new("Fill", bpy.data.lights.new("Fill", "AREA")))
    fill.location = (-2.5, -2.5, 2.0)
    fill.rotation_euler = (1.0, 0, -0.8)
    fill.data.energy = 120
    fill.data.size = 2.0


def verify():
    from scene_dump import build_dump

    dump = build_dump(sections=("rigging", "animation", "geometry"))
    rig = dump["rigging"]["WalkRig"]
    assert rig["n_bones"] == 14, rig["n_bones"]
    shin_l = next(b for b in rig["bones"] if b["name"] == "shin.L")
    ik = [c for c in shin_l["constraints"] if c["type"] == "IK"]
    assert ik and ik[0]["props"]["chain_count"] == 2 and ik[0]["props"]["target"]["ref"] == "ik.foot.L"
    # weights landed
    geo = dump["geometry"]
    assert geo["thigh.L"]["vertex_groups"], "thigh.L has no vertex groups"
    assert any(vg["verts_assigned"] > 0 for vg in geo["thigh.L"]["vertex_groups"])
    # animation on pose bones + IK targets
    anim = dump["animation"]
    ik_fc = anim["ik.foot.L"]["action"]["fcurves"]
    assert any(fc["data_path"] == "location" for fc in ik_fc)
    rig_fc = anim["WalkRig"]["action"]["fcurves"]
    # thigh/shin are IK-driven (no keyframes on them); FK bones are keyed
    assert any('pose.bones["upper_arm.L"].rotation_euler' in fc["data_path"] for fc in rig_fc), \
        sorted({fc["data_path"] for fc in rig_fc})[:6]
    assert not any('pose.bones["thigh.L"].rotation_euler' in fc["data_path"] for fc in rig_fc), \
        "IK-driven bones should not carry keyframes"
    return dump


def main():
    parts, arm, targets = build_character()
    animate(arm, targets)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "e2e_character.blend"), compress=True)
    dump = verify()

    import json
    with open(os.path.join(OUT, "e2e_dump.json"), "w", encoding="utf-8") as fh:
        json.dump(dump, fh, indent=1)

    from anim_preview import anim_preview_render
    res = anim_preview_render({"out": os.path.join(OUT, "e2e_walk_preview.mp4"),
                               "start": 1, "res": 50})
    assert res["status"] == "ok", res
    print("E2E BUILD OK:", res["result"]["path"], res["result"].get("size"), "bytes")


main()

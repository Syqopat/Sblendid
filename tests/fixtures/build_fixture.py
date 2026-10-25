# Fixture: build a small deterministic test scene for scene_dump tests.
# Run: blender -b --python tests/fixtures/build_fixture.py -- save.blend
#
# Scene contents:
# - Cube w/ Subsurf modifier + Armature modifier, vertex groups, keyframed location
# - Armature: 3-bone chain (root->thigh->shin) with IK constraint on shin
# - Driver: cube scale X driven by root bone pose location
# - Missing image datablock (nonexistent path) for diagnostics
# - Camera + keyframed light

import bpy
import sys


def build():
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)

    # --- armature: 3-bone IK chain
    arm_data = bpy.data.armatures.new("Rig")
    arm_obj = bpy.data.objects.new("Rig", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    root = arm_data.edit_bones.new("root")
    root.head, root.tail = (0, 0, 0), (0, 0, 0.5)
    thigh = arm_data.edit_bones.new("thigh")
    thigh.head, thigh.tail = (0, 0, 0.5), (0.3, 0, 1.0)
    thigh.parent = root
    shin = arm_data.edit_bones.new("shin")
    shin.head, shin.tail = (0.3, 0, 1.0), (0.3, 0, 1.5)
    shin.parent = thigh
    bpy.ops.object.mode_set(mode="OBJECT")
    # bone collections (5.2 replaces bone groups); assign the runtime Bone, not a stale EditBone
    bc = arm_data.collections.new("Deform")
    bc.assign(arm_data.bones["shin"])

    # IK on shin pose bone
    shin_pb = arm_obj.pose.bones["shin"]
    ik = shin_pb.constraints.new("IK")
    ik.target = arm_obj
    ik.subtarget = "root"
    ik.chain_count = 2

    # --- cube
    bpy.ops.mesh.primitive_cube_add(location=(0.5, 0, 1.0))
    cube = bpy.context.view_layer.objects.active
    cube.name = "Block"
    cube.parent = arm_obj
    cube.parent_type = "BONE"
    cube.parent_bone = "thigh"
    sub = cube.modifiers.new("Subd", "SUBSURF")
    sub.levels = 1
    arm_mod = cube.modifiers.new("Arm", "ARMATURE")
    arm_mod.object = arm_obj
    # vertex groups
    vg = cube.vertex_groups.new(name="deform_group")
    vg.add(list(range(8)), 1.0, "REPLACE")
    # materials
    mat = bpy.data.materials.new("BlueMat")
    mat.use_nodes = True
    cube.data.materials.append(mat)
    # keyframed location
    cube.keyframe_insert("location", frame=1)
    cube.location = (1.0, 0, 1.0)
    cube.keyframe_insert("location", frame=30)

    # --- driver: cube scale.x follows root pose location
    fc_new = cube.driver_add("scale", 0)
    d = fc_new.driver
    d.type = "SCRIPTED"
    var = d.variables.new()
    var.name = "bone_loc"
    var.type = "TRANSFORMS"
    var.targets[0].id = arm_obj
    var.targets[0].bone_target = "root"
    var.targets[0].transform_type = "LOC_X"
    d.expression = "bone_loc * 0.1 + 1.0"

    # --- missing image (diagnostics): linked into the material so it is saved
    img = bpy.data.images.new("MissingTex", 4, 4)
    img.source = "FILE"
    img.filepath = "/nonexistent/path/missing.png"
    tex_node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    tex_node.image = img
    mat.node_tree.links.new(
        tex_node.outputs["Color"],
        mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
    mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.1, 0.3, 0.9, 1.0)

    # --- camera + light
    bpy.ops.object.camera_add(location=(6, -6, 4), rotation=(1.1, 0, 0.78))
    cam = bpy.context.view_layer.objects.active
    bpy.context.scene.camera = cam
    light_data = bpy.data.lights.new("Key", "POINT")
    light_data.energy = 500
    light_obj = bpy.data.objects.new("KeyLight", light_data)
    light_obj.location = (4, -4, 6)
    bpy.context.scene.collection.objects.link(light_obj)
    light_obj.keyframe_insert("location", frame=1)
    light_obj.location = (-4, 4, 6)
    light_obj.keyframe_insert("location", frame=24)

    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 48


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out = argv[0] if argv else "/tmp/sblendid_fixture.blend"
    build()
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
    print("FIXTURE SAVED:", out)


main()

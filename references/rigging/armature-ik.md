# Rigging recipes — armature, IK, weights (Blender 5.2)

Every recipe here ran against Blender 5.2.2 LTS in the E2E prototype
(`examples/build_e2e_character.py`, self-verifying via scene_dump).
Read `references/bpy-52-notes.md` first: `Bone.roll` is gone (use
`matrix_local`), bone collections replaced groups, slotted actions change
how keyframed rigs read back.

## R1. Armature with parented bone chain

```python
import bpy
arm_data = bpy.data.armatures.new("Rig")
arm = bpy.data.objects.new("Rig", arm_data)
bpy.context.scene.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="EDIT")

def bone(name, head, tail, parent=None, deform=True):
    b = arm_data.edit_bones.new(name)
    b.head, b.tail = head, tail
    if parent:
        b.parent = arm_data.edit_bones[parent]
        b.use_connect = False
    b.use_deform = deform
    return b

bone("root", (0, 0, 0.90), (0, 0, 1.00), deform=False)
bone("spine", (0, 0, 1.00), (0, 0, 1.30), "root")
bpy.ops.object.mode_set(mode="OBJECT")
```
verified: e2e prototype (14-bone rig built this way)

## R2. IK constraint with an empty target

```python
e = bpy.data.objects.new("ik.foot.L", None)       # empty target
bpy.context.scene.collection.objects.link(e)
e.location = (0.12, 0, 0.08)
e.empty_display_size = 0.06

pb = arm.pose.bones["shin.L"]
ik = pb.constraints.new("IK")
ik.target = e
ik.chain_count = 2        # thigh.L + shin.L follow the target
```
Animate the EMPTY's location, not the IK-driven bones — keyframes on
IK-driven bones fight the solver. verified: e2e prototype; dump confirms
fcurves exist on targets, none on thighs.

## R3. Auto weights (the "weight paint" step, API form)

```python
bpy.ops.object.select_all(action="DESELECT")
for obj in mesh_objects:
    obj.select_set(True)
arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
```
- Vertex groups land on the OBJECT (`obj.vertex_groups`); per-vertex weights
  read from `mesh.vertices[i].groups`.
- Pinning an extra mesh fully to one bone: create/get the group by bone name
  and add all vertex indices with weight 1.0.
verified: e2e prototype (all 14 meshes weighted; head pinned to `chest`)

## R4. Bone collections (5.2; replaces bone groups)

```python
bc = arm_data.collections.new("Deform")
bc.assign(arm_data.bones["shin"])     # runtime Bone, NOT a stale EditBone
```
Assigning an EditBone after leaving edit mode is a silent no-op.
verified: tests/test_scene_dump.py

## R5. Inspecting a rig

Use the skill's dump rather than hand-rolled loops:

```python
# via MCP: send scripts/scene_dump.py content, then:
result = build_dump(sections=["rigging"])
# → bones (head/tail/matrix_local/parent/children/collections), pose state,
#   every constraint with generic props (target, subtarget, chain_count, ...)
```
Broken IK/Copy targets land in the `diagnostics` section
(`broken_targets`). verified: tests/test_scene_dump.py

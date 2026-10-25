# Animation recipes — keyframing, walk cycles, slotted actions (Blender 5.2)

Verified against Blender 5.2.2 LTS (E2E walk prototype + test suite).
See `bpy-52-notes.md`: legacy `action.fcurves` and `anim_data.channelbag()`
are gone — the read path is `layers → strips → channelbags → fcurves`.

## A1. Pose-bone keyframing loop (the workhorse)

```python
scene = bpy.context.scene
scene.frame_start, scene.frame_end, scene.render.fps = 1, 60, 24

for pb in arm.pose.bones:
    pb.rotation_mode = "XYZ"        # default QUATERNION breaks rotation_euler keying

for f in range(1, 61):
    t = ((f - 1) % 20) / 20 * 2 * 3.14159   # 20-frame cycle
    pb = arm.pose.bones["root"]
    pb.location = (0, 0, 0.04 * abs(math.sin(t)))
    pb.rotation_euler = (0, 0, 0.05 * math.sin(t))
    pb.keyframe_insert("location", frame=f)
    pb.keyframe_insert("rotation_euler", frame=f)
```
Every-frame keying is the robust default for procedural cycles (no interpolation
surprises, trivially editable afterwards).
verified: e2e walk prototype (21 fcurves on the rig action)

## A2. IK-driven walk (targets stride, not bones)

```python
# character faces +Y; stride swings along the FACING axis
for f in range(1, 61):
    t = ((f - 1) % 20) / 20 * 2 * math.pi
    for side, phase in (("L", 0.0), ("R", math.pi)):
        x0 = 0.12 if side == "L" else -0.12
        e = bpy.data.objects["ik.foot." + side]
        e.location = (x0,
                      0.30 * math.sin(t + phase),                 # stride
                      0.08 + 0.09 * max(0.0, math.cos(t + phase)))  # lift on swing only
        e.keyframe_insert("location", frame=f)
```
- Lift only while the foot moves forward (`max(0, cos)`) — contact foot stays
  planted.
- WATCH THE AXIS: the first iteration swung along X and the character walked
  sideways. Dump assertions passed anyway — only the rendered MP4 exposed it.
  **Structural + visual verification are both mandatory.**
verified: e2e prototype + visual acceptance (f7/f19 stride stills)

## A3. Reading keyframes back (slotted actions)

```python
ad = obj.animation_data
slot = ad.action_slot                      # .identifier "OBWalkRig", .name_display
for layer in ad.action.layers:
    for strip in layer.strips:
        for chb in strip.channelbags:
            if chb.slot.identifier != slot.identifier:
                continue
            for fc in chb.fcurves:
                fc.data_path               # 'pose.bones["root"].location'
                fc.array_index
                len(fc.keyframe_points)
                fc.range()                 # (first, last) frame
```
Or just use the dump: `build_dump(sections=["animation"])` returns all of this
(+ drivers, NLA, extrapolation, fcurve modifiers).
verified: tests/test_scene_dump.py + tests/test_animation.py

## A4. Drivers

```python
fc = obj.driver_add("scale", 0)
d = fc.driver
d.type = "SCRIPTED"
var = d.variables.new(); var.name = "bone_loc"; var.type = "TRANSFORMS"
var.targets[0].id = arm
var.targets[0].bone_target = "root"
var.targets[0].transform_type = "LOC_X"
d.expression = "bone_loc * 0.1 + 1.0"
```
Drivers appear in the dump's `animation.drivers` with variables/targets.
verified: tests/test_scene_dump.py (fixture driver round-trips)

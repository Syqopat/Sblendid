# Computed skin weights and world-space posing

For creatures and props where bone-heat weighting fails or gives mush. Library:
`scripts/skinning.py`. Test: `tests/test_skinning.py`. Proven on a 48-bone
snail (body wave, look, idle) imported into Roblox.

## R1. Rig design for soft bodies

- A hub bone in the middle (`Body`) with chains going forward and backward,
  instead of one chain from the tail: front gestures do not swing the tail.
- Separate bones for parts that must stay put while the flesh moves (the sole:
  one left and one right foot bone per segment).
- Rigid parts (shell, armour) get one bone, blended into the body only in a
  narrow rim band.
- Build with `build_armature(name, {bone: (head, tail, parent)})`. It sets
  `use_connect = False` on every bone: connected bones ignore location keys,
  which silently breaks any pose that translates a bone.

## R2. Weights from geometry

```python
along = tent_weights(coords[:, 1], segment_centres)
distance, t = project_polyline(stalk_points, coords)
height = (z - floor) / (top_at(y) - floor)
foot = 1 - smoothstep((height - 0.06) / 0.3)
```
- `tent_weights` gives each vertex two neighbouring segments with linear
  blending: smooth bending without bone heat.
- `project_polyline` weights thin parts (antennae, tails) along their length.
- Height fractions split sole from upper flesh; anything within a few
  millimetres of the floor is forced to the sole.
- `cap_influences(matrix, 4)` keeps the four strongest and renormalises
  (Roblox and most engines allow four).
- `write_vertex_groups(obj, names, matrix)` then `bind(mesh, arm)`.

## R3. Pose in world space, key in bone space

`PoseWriter` takes, per bone, a rotation (degrees, armature axes, around the
bone's rest head), a translation and a mode:

- `"inherit"`: the delta is applied on top of the parent (forward kinematics).
- `"world"`: the delta is absolute; the bone ignores its parent's motion.

It solves `matrix_basis` for every bone without depsgraph updates and keys
location and quaternion. Use world mode for things that must stay planted (a
sole on the ground while the body above it waves) and inherit mode for chains
(raising a neck carries the head and antennae).

Armature axes are not bone axes: for a bone pointing along −Y, +X rotation
lowers it. Probe the sign once (rotate 20°, read the tail) instead of guessing.

## R4. Loops and actions

`bake_loop(arm, "Crawl", 60, pose_at)` keys every frame from a function of the
frame number. Use integer harmonics of the loop length so the last frame equals
the first. Several actions export together with `export_animation_mode =
"ACTIONS"`.

## R5. Measure, do not eyeball

```python
samples = sample_action(arm, mesh, action, range(1, 61))
ground_report(samples, rest)
wave_phase(samples, rest, rest[:, 1], bins)
```
- `ground_report` catches vertices pushed below the floor (the snail's thin
  tail tip went 2 cm into the ground before the sole rule).
- `wave_phase` gives amplitude and phase per body section: a travelling wave
  shows a monotonic phase along the body.
- Stills from the side at 6–8 frames of a loop show what numbers miss.

# Exporting to Roblox

Library: `scripts/export_tools.py`. Test: `tests/test_export.py`. Figures
measured with Studio's Import 3D in November 2026.

## X1. Facing

Roblox's forward is −Z. glTF maps Blender (x, y, z) to (x, z, −y), so Blender
+Y becomes −Z. Model the front facing −Y (Blender's front view), then:

```python
turn_to_gltf_forward(geometry, modelled_front="-Y")
```
It turns the root objects 180° around Z and bakes the rotation into the mesh
and armature data, so every exported node has no rotation. Boolean cutters,
mirror objects and array offsets used by the given objects' modifiers are
turned with them automatically; before this fix a turned oven lost a third of
its cuts. `sblendid export` runs all of this headless on a copy of the
`.blend`, so the live scene never turns.

## X2. Scale

Import 3D read 1 m as about 3.45 studs (a 1.99 m model became 6.875 studs).
Model in real metres. `roblox_report` prints each part's size in studs.

## X3. Limits

- 20,000 triangles per MeshPart. Split heavier meshes before upload.
- Four bone influences per vertex.
- One SurfaceAppearance per MeshPart: a part with several materials
  (`multi_material` in the report) needs an atlas texture or a split.
- Back faces are culled: meshes must be closed (`references/modeling/organic-cleanup.md`).

## X4. Parts for gameplay

- Every moving part is its own object with its origin on the pivot line (door
  on its hinge).
- Transparent parts (window glass) and emissive parts (displays) are separate
  objects so they get their own Transparency and material.
- Name parts `SM_<Asset>_<Part>`; Import 3D keeps the names.

## X5. Rigs and animations

- `export_gltf(path, objects, animations=True)` writes every action.
- Import 3D builds a Model with an `AnimationController`, an `AnimSaves`
  ObjectValue and `KeyframeSequence`s under `ServerStorage/RBX_ANIMSAVES`.
- In Studio, `KeyframeSequenceProvider:RegisterKeyframeSequence` turns a
  sequence into a temporary id that `Animator:LoadAnimation` can play. It works
  only in Studio; a live game needs published animation ids.
- `AnimationController` needs an `Animator` child before anything plays.

## X6. Import flow

1. Export the GLB.
2. Studio: Avatar → Import 3D (on Linux through Wine, type the path in the file
   name field if the dialog does not list the file, and keep the extension).
3. Check scale, facing and part names in the Explorer before scripting.

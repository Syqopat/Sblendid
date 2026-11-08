# Cleaning generated and organic meshes

For meshes from AI generators (Meshy and similar), scans and sculpt exports.
Library: `scripts/mesh_repair.py`. Test: `tests/test_mesh_repair.py`.

## O1. glTF splits vertices at UV seams

A glTF import duplicates every vertex on a UV seam, so a closed mesh reports
hundreds of "boundary" edges. Always merge by distance (1e-5) before counting
holes. `inspect(obj)` reports both numbers; a sphere with three real holes
showed 1,123 raw boundary edges and 7 after the merge.

## O2. Find and fill real holes

```python
report = inspect(obj)
result = repair(obj)
```
`repair` merges seams, recalculates normals (reporting how many faces were
flipped), fills holes with `holes_fill` (falling back to `contextual_create`),
triangulates with BEAUTY and repeats until no boundary is left. Each fill
triangle takes one UV from a boundary vertex, so it shows one flat colour from
the texture; interpolated UVs across two UV islands drew a visible streak.
Custom split normals are cleared and the mesh is smooth shaded.

## O3. Stray islands

`remove_small_islands(obj, max_vertices)` deletes loose pieces after merging
seams (without the merge every UV island counts as an island). Generated
models often carry tiny floating eyes or specks.

## O4. Segmenting a model into regions

To rig or recolour parts of one mesh, combine geometry with texture colour:

- Geometry first: a plane or polyline through the model (the snail's shell rim
  was the plane `z = -0.14 - 0.24 (y + 0.46)`), with a soft band.
- Texture hue as a check, not the rule: sample the base colour per loop and
  take the median per vertex. Hue alone was noisy near seams.

## O5. Recolouring

Brighten and saturate in the base colour texture (value gain, saturation gain,
gamma), keeping hue. Show two or three options side by side and let the user
pick.

## O6. Check the way the engine renders

Render with `show_backface_culling = True` and a bright background colour:
holes then show as background-coloured gaps, exactly as in Roblox.

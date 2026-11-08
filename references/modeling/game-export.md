# Game-ready export pipeline — atlas, UV, FBX, pivot, budget, report

Protocol adopted from the user's **/blend** skill (`~/.claude/skills/blend`),
verified on Blender 5.2.2 LTS via `tests/test_modeling.py` +
`examples/build_sword.py` (a complete working reference).

## G1. Parametric scripts

Every dimension, radius, segment count and color is a top-level variable:

```python
BLADE_LEN = 0.75
BLADE_SEGS = 12
C_STEEL = (198, 204, 212)
```
The report then names the revisable params so the user can request changes
without digging through the code.

## G2. Texture atlas — no PIL needed (bpy-native pixels)

```python
img = bpy.data.images.new("atlas", 256, 256)
px = [0.0] * (256 * 256 * 4)
def put(x, y, rgb):                 # y: 0 = TOP row
    i = ((256 - 1 - y) * 256 + x) * 4
    px[i:i+3] = [c / 255.0 for c in rgb]; px[i+3] = 1.0
img.pixels = px
img.filepath_raw = path; img.file_format = "PNG"; img.save()
```
⚠️ Keep regions SOLID. Decorative per-face patterns inside a region tile
across every face that maps the whole region (the "window frame" bug — caught
visually on the sword's blade). `verified: sword`

## G3. UV mapping to atlas regions (flat color per face)

```python
uv = bm.loops.layers.uv.verify()
corners = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
for f in faces:
    for i, loop in enumerate(f.loops):
        loop[uv].uv = corners[i % 4]
```
Collect the faces BEFORE freeing the bmesh; per part → per region
(steel/gold/leather in the sword). `verified: sword` (guard closeup renders
three distinct materials from one atlas)

## G4. Pivot conventions (game engines)

- Handheld items (weapons, tools): origin at the **grip center, Z=0** —
  build the grip around the origin.
- Environment/props: origin at the **base center**.
- Verify after save: reopen the .blend, assert bbox min/max around 0.
  `verified: tests/test_modeling.py` (zmin≈-0.15, zmax≈0.91)

## G5. FBX export

```python
bpy.ops.export_scene.fbx(filepath=..., axis_forward="-Z", axis_up="Y",
                         apply_unit_scale=True, use_selection=True,
                         bake_space_transform=True)
```
Verify: file exists, starts with `Kaydara FBX Binary`.
`verified: tests/test_modeling.py`

## G6. Tri budget + report

- Budget: 500–2500 triangles per item (12–16 segment cylinders for round
  parts, smooth shaded).
- Report line: `tris=564 dims_cm=[17.0, 5.6, 106.4]` + revisable params.
- Both asserted in tests. `verified: sword` (564 tris, ~1.06 m)

## G7. Preview protocol

Two 512×512 renders minimum: **3/4 iso full item** + **one closeup of the
most detailed region** (e.g. the guard). Always LOOK at them — the sword's
first pass had a tiled atlas pattern and a mis-framed camera that only the
renders revealed. Structural checks passed either way.

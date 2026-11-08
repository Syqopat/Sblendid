# Real polygon modeling — bmesh + edit-mode (Blender 5.2)

Every recipe ran against Blender 5.2.2 LTS (`tests/test_modeling.py`,
`examples/build_sword.py`). This is the **vertex/edge/face level** — build
geometry, don't just place scaled primitives.

## P1. bmesh from scratch — verts, faces, quad strips

```python
import bmesh
bm = bmesh.new()
v1 = bm.verts.new((0, 0, 0)); v2 = bm.verts.new((1, 0, 0))
v3 = bm.verts.new((1, 1, 0)); v4 = bm.verts.new((0, 1, 0))
face = bm.faces.new((v1, v2, v3, v4))
bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()  # BEFORE indexing!
```
⚠️ Indexing (`bm.verts[0]`) without `ensure_lookup_table()` raises
`BMElemSeq: outdated internal index table`. Call it after any topology change
if you access elements by index. `verified: probe + sword build`

## P2. Extrude + translate (the core shaping move)

```python
ret = bmesh.ops.extrude_face_region(bm, geom=[face])
new_verts = [e for e in ret["geom"] if isinstance(e, bmesh.types.BMVert)]
bmesh.ops.translate(bm, vec=(0, 0, 1), verts=new_verts)
```
For shaped parts (tapered blades, barrels), build a cross-section, then loop:
extrude ring by ring, editing each new ring's verts (scale/translate) before
the next extrude. `verified: examples/build_sword.py::build_blade` (diamond
profile, per-ring taper, collapsed tip)

## P3. bmesh primitives return different keys

- `bmesh.ops.create_cube(bm, size=1.0)` → `{"verts": [...]}`
- `create_cone` / `create_icosphere` → **no `"faces"` key**. Derive:
  ```python
  verts = ret["verts"]; bm.verts.ensure_lookup_table()
  seen, faces = set(), []
  for v in verts:
      for f in v.link_faces:
          if f not in seen: seen.add(f); faces.append(f)
  ```
  `verified: sword build` (KeyError caught in first run)

## P4. Bevel invalidates held references

`bmesh.ops.bevel(bm, geom=verts+edges+faces, offset=, segments=, affect="EDGES")`
REPLACES the faces you passed in. If you need those faces afterwards (UV
assignment!), collect them **after** the op — e.g. spatial filter on
`f.calc_center_median()`. `verified: sword build` (ReferenceError caught)

## P5. Edit-mode ops work headless

```python
bpy.context.view_layer.objects.active = obj
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.loopcut(number_cuts=1)      # needs selection context
bpy.ops.mesh.inset(thickness=0.05)
bpy.ops.mesh.bevel(offset=0.03, segments=1)
bpy.ops.object.mode_set(mode="OBJECT")
```
`verified: probe on 5.2.2` (all four ops ran in `blender -b`)

## P6. Direct vertex manipulation (object mode, no ops)

```python
me.vertices[0].co.x += 0.5                # simplest, exact
me.vertices.foreach_set("co", flat_list)  # bulk, fastest
```
Useful for symmetrical fixes after ops. `verified: probe`

## P7. Tri counting + mesh stats

```python
tris = sum(len(p.vertices) - 2 for p in me.polygons)
xs = [v.co.x for v in me.vertices]        # → bbox → dimensions in cm
```
`verified: tests/test_modeling.py` (budget asserted 500–2500)

## P8. Which API when

- **bmesh** (P1–P4): building shaped geometry from scratch — default for parts
  a primitive can't express.
- **edit-mode ops** (P5): classic modeling moves (loop cut, inset) on existing
  meshes; headless-safe.
- **primitive ops** (`primitive_cube_add`...): allowed ONLY for true boxes/
  cylinders (soles, plates). Placing scaled primitives for shaped parts is
  what produced the rejected mannequin — don't.
- ⚠️ `bpy.ops.mesh.primitive_capsule_add` exists (`hasattr` True) but fails
  at runtime "could not be found" in 5.2 — same poll-fail class as
  `view_perspective`. Use cylinder+sphere or bmesh. `verified: probe`

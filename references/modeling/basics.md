# Modeling, materials & lighting basics (Blender 5.2)

Verified against Blender 5.2.2 LTS in the E2E prototype and fixture tests.

## M1. Empty scene + primitives

```python
bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
# NOT wm.read_factory_settings — the MCP weak sandbox blocks it

bpy.ops.mesh.primitive_cube_add(location=(x, y, z), scale=(sx, sy, sz))
obj = bpy.context.active_object          # GUI/-P contexts
# via MCP/timers: bpy.context.view_layer.objects.active
```
Other starters: `primitive_uv_sphere_add(location=, radius=)`,
`object.camera_add(location=, rotation=)`.
verified: e2e prototype, tests/fixtures/build_fixture.py

## M2. One material for everything

```python
mat = bpy.data.materials.new("CharMat")
mat.use_nodes = True
obj.data.materials.append(mat)

# tweak Principled inputs:
bsdf = mat.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.35, 0.38, 0.42, 1.0)
```
verified: e2e prototype (character + distinct ground material)

## M3. Lights that read on camera

```python
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.location, sun.rotation_euler, sun.data.energy = (3, -2, 4), (0.8, 0.2, 0.6), 4.0

fill = bpy.data.objects.new("Fill", bpy.data.lights.new("Fill", "AREA"))
fill.data.energy, fill.data.size = 120, 2.0
```
A key sun + soft area fill from the opposite side keeps silhouettes legible
in EEVEE previews. verified: e2e prototype (revised after flat first render)

## M4. Zero-user trap

A created-but-unreferenced datablock (image, material...) is silently dropped
on save. Give it a user (link it into a node tree / slot) or set
`use_fake_user = True`. verified: tests/test_scene_dump.py (first run lost
the missing-texture image)

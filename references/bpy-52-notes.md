# Blender 5.2 API notes — verified gotchas & deltas

Every entry here was **observed against the installed build**, not recalled
from older Blender versions. Each has a `verified:` line naming the test or
probe that proved it. If an entry fails, flip its manifest status to `stale`.

Target build at last verification: **Blender 5.2.2 LTS** (`bpy.app.version_string`
= `5.2.2 LTS`, build 2026-09-15, Python 3.14.7).

## Animation — slotted actions (4.4+ system, breaking in 5.2)

- Legacy `action.fcurves` is **gone** in 5.2. `verified: tests/test_scene_dump.py`
- `anim_data.channelbag(slot)` is **gone** too (4.4-era accessor removed).
- The working read path in 5.2:
  ```python
  slot = obj.animation_data.action_slot          # ActionSlot
  slot.identifier                                # e.g. "OBCube"
  slot.name_display                              # e.g. "Cube"  (there is no .name)
  for layer in action.layers:
      for strip in layer.strips:
          for chb in strip.channelbags:          # ActionChannelbag
              if chb.slot.identifier == slot.identifier:
                  for fc in chb.fcurves: ...
  ```
  `verified: tests/test_scene_dump.py` (fixture keyframes read through this path)

## Bones

- `Bone.roll` is **removed**. Orientation only lives in `bone.matrix` /
  `bone.matrix_local` (4x4). `verified: tests/test_scene_dump.py`
- Bone **collections** replace bone groups: `arm.collections.new("name")`,
  `collection.assign(bone)` — assign the **runtime Bone** (`arm.bones["x"]`),
  not a stale EditBone; assigning an EditBone after leaving edit mode is a
  silent no-op. `verified: tests/test_scene_dump.py` (first run dropped it)

## Data model

- `ID.session_uid` exists on datablocks, stable across save/reload **within**
  a session; changes on Blender restart. Use it as primary key, keep `name`
  as a record. `verified: tests/test_scene_dump.py`
- **Zero-user datablocks are not saved**: a created-but-never-referenced
  datablock (e.g. an image) silently vanishes on `save_as_mainfile`. Give it
  a user (link it) or `use_fake_user = True`. `verified: tests/test_scene_dump.py`
- Vertex groups live on the **object** (`obj.vertex_groups`), not the mesh
  (`Mesh` has no `vertex_groups`). Per-vertex assignments are on
  `mesh.vertices[i].groups`. `verified: tests/test_scene_dump.py`

## Execution contexts

- Code run via `bpy.app.timers` (the MCP addon's execution path) sees a
  **restricted context**: `bpy.context.active_object` raises AttributeError.
  Use `bpy.context.view_layer.objects.active` and
  `getattr(bpy.context, "window", None)`. `verified: transport spike`
  (install.md §Runtime notes)
- The MCP addon's **weak sandbox** blocks four operators in LLM code with
  helpful errors: `wm.quit_blender`, `wm.read_factory_settings`,
  `wm.read_factory_userpref`, `wm.read_userpref`. Use
  `bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)` to get
  an empty scene. `verified: transport spike`

## Environment

- Add-ons' network access is **off by default** (4.2+ policy). In 5.2 the
  preference is `bpy.context.preferences.system.use_online_access` — it
  **moved from `filepaths`**; there is no online-access property on
  `filepaths` anymore. CLI: `blender --online-mode`.
  `verified: install.md` (server refused to start until set)
- `blender -b` (background) **skips add-on autostart** — the MCP bridge server
  only auto-starts in GUI mode. `verified: install.md`
- Cosmetic but loud: startup logs an OpenColorIO error (library 2.4.2 cannot
  load the shipped OCIO config v2.5). Harmless for scripting; color
  management falls back. `verified: every headless run`
- System Python == bundled Python (3.14.7) on this machine; `import bpy`
  outside Blender still fails (ModuleNotFoundError) — scripts must run inside
  Blender via `-P`, `--python-expr`, or the MCP exec path.

## Rendering

- Video output in 5.2: `image_settings.file_format` no longer contains
  `FFMPEG`. New flow:
  ```python
  r.image_settings.media_type = "VIDEO"    # IMAGE | MULTI_LAYER_IMAGE | VIDEO
  r.image_settings.file_format = "FFMPEG"  # enum only unlocked by media_type=VIDEO
  r.ffmpeg.format = "MPEG4"; r.ffmpeg.codec = "H264"
  ```
  `is_movie_format` flips only after `media_type = "VIDEO"`.
  `verified: tests/test_animation.py`
- EEVEE renders headless on this machine (EGL GPU context) — no X server
  needed. Cycles fallback wired in `scripts/anim_preview.py`.
  `verified: tests/test_animation.py`

## Viewport (GUI)

- `bpy.ops.view3d.view_perspective` exists but **fails poll** ("could not be
  found") in timer/exec context. Set `region_3d.view_perspective = "PERSP" |
  "CAMERA"` directly; `view_axis(type=...)` still works via temp_override.
  `verified: tests/test_screenshot.py`

## Mesh / bmesh

- `bpy.ops.mesh.primitive_capsule_add` passes `hasattr` but **fails poll**
  ("could not be found") at runtime in 5.2. Same class as `view_perspective`.
  Build capsules from cylinder+sphere or bmesh. `verified: probe`
- `bm.verts[N]` etc. raise `BMElemSeq: outdated internal index table` unless
  `bm.verts.ensure_lookup_table()` (and friends) are called after topology
  changes. `verified: probe`
- `bmesh.ops.create_cone` / `create_icosphere` return dicts **without a
  `"faces"` key** (only cube-style ops include it). Derive faces from
  `v.link_faces`. `verified: probe`
- `bmesh.ops.bevel` replaces the faces passed in `geom` — held references die
  (`ReferenceError: BMFace has been removed`). Re-collect by spatial filter
  after the op. `verified: examples/build_sword.py`
- `MeshPolygon` has `p.area` (property), not `p.calc_area()`.
  `MeshPolygon.calc_center_median()` DOES exist as a method. `verified: probe`

## Object / collection

- `Collection.objects.link(obj)` returns **None** (unlike what old snippets
  assume) — create the object first, then link, keep your own reference.
  `verified: examples/build_sword.py`

## Sockets / file layout

- Add-on extension installs to
  `~/.config/blender/5.2/extensions/user_default/mcp/`; module id
  `bl_ext.user_default.mcp`. `verified: install.md`
- Bridge protocol: null-byte-delimited JSON over localhost:9876,
  request `{"type": "execute", "code": ..., "strict_json": bool}`, response
  `{"status": "ok"|"error", "result": {...}, "stdout"?, "stderr"?}`. Executed
  code returns data through a `result` dict variable.
  `verified: transport spike`

## Production gotchas (hard-surface, repair, rigging)

- Connected bones (`use_connect = True`) **ignore location keys**: the head is
  locked to the parent's tail. Any pose that translates a bone silently fails
  and drags its children. Build rigs with every bone disconnected.
  `verified: tests/test_skinning.py`
- `matrix_parent_inverse = parent.matrix_world.inverted()` right after creating
  or moving the parent uses a stale matrix (identity) and throws the child
  away. Call `bpy.context.view_layer.update()` first, or use
  `hardsurface.parent_keep`. `verified: tests/test_hardsurface.py`
- Boolean modifier, EXACT solver: `material_mode = "TRANSFER"` gives faces
  created by the cutter the cutter's material. `verified: tests/test_export.py`
- `export_scene.gltf(export_apply=True)` applies booleans and bevels on export;
  the material count on the evaluated mesh is what the engine sees.
  `verified: tests/test_export.py`
- glTF import splits vertices at every UV seam; merge by distance before any
  boundary or island count. `verified: tests/test_mesh_repair.py`
- Principled BSDF inputs in 5.2: `"Emission Color"` and `"Emission Strength"`;
  transparency via `material.surface_render_method = "BLENDED"`.
  `verified: tests/test_hardsurface.py`
- `bpy.ops.screen.screenshot_area` needs `temp_override(window=..., area=...)`
  on the VIEW_3D area. In Material Preview the first capture after a material
  change can land mid shader compile and come out empty.
  `verified: tests/test_blender_client.py` (live session)
- Metallic materials look black in Solid shading with `color_type =
  "MATERIAL"`; inspect metal in Material Preview. `verified: probe`
- `bmesh.ops.extrude_face_region` leaves the original faces in place: a pocket
  extruded inward stays closed by a hidden face (z-fighting with the part in
  front, non-manifold). Delete the originals afterwards.
  `verified: tests/test_workflow.py`
- Adding a custom-data layer (`bm.faces.layers.int.new`) invalidates existing
  `BMFace` references ("BMesh data of type BMFace has been removed"). Create
  layers before selecting. `verified: tests/test_workflow.py`
- `bmesh.ops.inset_region` recreates the selected faces; find the inner faces
  through a marker layer, not the old references. `verified: tests/test_workflow.py`
- Replacing `obj.data` drops the materials with the old mesh; copy them across
  (`hardsurface.swap_mesh`). A cutter that lost its material makes
  `material_mode = "TRANSFER"` paint its cuts with the target's material.
  `verified: tests/test_workflow.py`
- Bevel `limit_method = "WEIGHT"` with `bevel_weight_edge` set on the base
  mesh bevels only the part's own edges; edges a boolean creates have no weight
  and stay sharp (`edge_finish(..., only_base_edges=True)`). `verified: probe`
  (oven fan cover, 2026-11-08)
- Transparent glass casts dithered shadows in EEVEE and makes surfaces behind it
  grainy; `obj.visible_shadow = False` on glass (`op shading cast_shadow=false`).
  `verified: probe` (oven door glass, 2026-11-08)
- `checkpoint.cp_save` counts only data with users; orphan meshes are never
  saved, and counting them reported false shortfalls. `verified: tests/test_checkpoint.py`
- Headless Blender builds may print an OpenColorIO config-version error; renders
  still work with the built-in fallback, but do not set view transforms such as
  `"AgX"` in that case. `verified: probe`

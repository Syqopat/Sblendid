# The observe → act → verify loop

Verified patterns from the Sblendid builds (transport spike, walking character,
sword, oven, snail rig).

## W1. Connect

Blender with its interface running; the Blender Lab MCP add-on listens on
`localhost:9876` about 4 s after start (background Blender never listens).
Two ways in, same protocol:

- **MCP tools** (`execute_blender_code` and friends) when the agent session has
  the server configured.
- **Direct socket**, no MCP configuration and no session restart:
  ```bash
  python3 scripts/blender_client.py --ping
  python3 scripts/blender_client.py scripts/hardsurface.py my_build.py -c "result = build()"
  ```
  Wire format: `{"type": "execute", "code": ..., "strict_json": false}` + NUL,
  reply JSON + NUL with `status`, `result`, `stdout`, `stderr`.
  `verified: tests/test_blender_client.py`

## W2. Observe before acting

```python
result = build_dump(sections=["summary"])
result = build_dump(sections=["rigging"])
result = build_dump(sections=["animation", "diagnostics"])
```
`summary` is always present; deep sections are opt-in. `session_uid` is the
stable key. `diagnostics` reports missing files, orphans and broken targets.

## W3. Checkpoint before destructive operations

```python
result = cp_save(slug="before-retopo")
result = cp_list()
result = cp_prune(keep=10)
```
No delete, clear or overwrite without a checkpoint whose status is `ok`.
Restore by opening the returned path in a fresh process.
`verified: tests/test_checkpoint.py`

## W4. Act, then verify both ways

1. **Structural:** re-dump or measure (triangles, bounds, weights, ground
   contact).
2. **Visual:** screenshots or renders, and look at them. The walking character
   passed every structural check while walking sideways; the oven door passed
   its numbers while swinging into the body. Only pictures caught both.

## W5. Exec conventions

- Return data through the `result` dict (JSON-serialisable; other values come
  back as `repr` strings when `strict_json` is false).
- Restricted context: `bpy.context.view_layer.objects.active`, not
  `bpy.context.active_object`; `getattr(bpy.context, "window", None)`.
- Send library files first, then the call line. Scripts guard their command-line
  block with `globals().get("__name__") == "__main__"`.
- The weak sandbox blocks `wm.read_factory_settings`; for an empty scene use
  `bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)`.

## W6. Viewport screenshots

```python
set_shading("MATERIAL", "city.exr")
screenshot("/tmp/front.png", view=(-32, 72, 1.75, (0, 0, 0.44)))
```
- `screenshot_area` under `temp_override(window, area)` captures the 3D view as
  the user sees it. `view = (yaw, pitch, distance, target)`; yaw −30° to −35°
  with pitch 70° to 75° is a classic 3/4 front view of a −Y-facing asset.
- Metallic materials render black in Solid mode; use Material Preview.
- Material Preview compiles shaders the first time: a screenshot taken during
  compilation is empty or half-shaded. `screenshot` returns
  `shaders_compiling`; wait and take it again when it is true.
- One redraw is one sample: glass, shadows and floors come out grainy.
  `screenshot(..., settle=64)` (the default, and what `sblendid shoot` uses)
  redraws 64 times so the viewport converges first.
- A jagged line along a seam in Material Preview can be EEVEE shadow aliasing,
  not geometry. Confirm with Solid shading and per-object colours before
  changing the model; `sblendid check --names overlap` finds real z-fighting.
- `interior.exr` tints everything brown; `city.exr` is neutral.
- `sblendid shoot` turns viewport overlays off for the shot (selection outlines,
  grid, relationship lines) and restores them; the user's selection is untouched.

## W7. Headless batch

```bash
python3 scripts/bg_run.py scene.blend scripts/scene_dump.py -- --out dump.json --sections all
blender -b --factory-startup --python examples/oven/build_oven.py -- /tmp/out
```
Everything except screenshots works headless; tests run this way.

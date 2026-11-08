# Hard-surface modelling with live cutters

Library: `scripts/hardsurface.py`. Worked example: `examples/oven/build_oven.py`
(test: `tests/test_hardsurface.py`). Every recipe below ran on Blender 5.2.2 LTS.

## H1. Build parts from exact bounds

```python
body = replace_object("SM_Oven_Body", box_mesh("SM_Oven_Body", (-0.30, -0.285, 0.03), (0.30, 0.30, 0.835)), geo)
```
`box_mesh(lo, hi, origin)` takes world bounds, so the spec sheet maps straight
to code. `rounded_prism(axis, center, size, radius, span)` makes rounded
rectangles (windows, cavities, displays) along X, Y or Z.
`cylinder_mesh(..., radius_end=)` makes tapered knobs and handles.

## H2. Live boolean cutters

```python
cutter = replace_object("CUT_Oven_DoorPocket", box_mesh(...), cutters)
assign(cutter, mats["Dark"])
cut(body, cutter)
```
- `cut` uses the EXACT solver with `material_mode = "TRANSFER"`: the faces a
  cutter creates take the cutter's material. The cavity cutter is enamel, so
  the inside of the oven is enamel without any face selection.
- Cutters live in a hidden collection and stay editable until export; glTF
  export applies them (`export_apply=True`).
- A cutter parented to a moving part (door window) moves with it.

## H3. Never overlap volumes, notch them

Two solids sharing space produce coplanar faces that z-fight (dotted seams in
the viewport). Cut a notch where one part sits in another
(`CUT_Oven_PanelNotch`) and let the parts meet face to face.

## H4. Edge finish, always last

```python
edge_finish(obj, width=0.0025, segments=2, angle=30)
```
Adds Bevel (angle limit, harden normals, clamp overlap) and WeightedNormal and
sets smooth shading. `cut` keeps these two modifiers at the bottom of the stack
so new cutters do not land after the bevel. Typical widths: 2–3 mm for
appliances, 1–1.5 mm for small trims, a single-segment 3 mm facet for glass.

## H5. Tilted sub-assemblies

Build a part flat around its own centre, then place it with a frame matrix:

```python
frame = tilted_frame((0, y, z), tilt_degrees=8)
mesh.transform(frame)
```
The oven's fascia, display and knobs share one frame, so they stay coplanar
with the 8° panel.

## H6. Pivots and children

- `set_origin(door, hinge_point)` moves the origin without moving geometry or
  children.
- `parent_keep(child, parent)` parents with the world matrix kept. Setting
  `matrix_parent_inverse` before a `view_layer.update()` uses a stale matrix
  and throws the child away from its place.
- Test the motion: rotate, read `world_bounds`, rotate back.

## H7. Budget and report

`evaluated_triangles(objects)` counts after modifiers. A detailed appliance at
this stage is 3–4k triangles; Roblox allows 20k per MeshPart.

## H8. Bevel only the part's own edges

A slotted panel (fan cover, grille) with an angle-limited bevel bevels every
slot rim too and multiplies the triangle count. When the design wants crisp
slots and soft outer edges:

```python
edge_finish(fan, width=0.0012, segments=2, only_base_edges=True)
```
It writes `bevel_weight_edge` on the base mesh's sharp edges and switches the
bevel to `limit_method = "WEIGHT"`; edges the boolean creates have no weight.
Op form: `sblendid op <Asset> finish object=FanCover only_base_edges=true`.
Whether slot rims should be soft is a detail-level decision, not a budget one.

## H9. Rods, wires and tube loops

`rod(bm, p0, p1, radius, segments)` builds a capped cylinder between two
points (rack wires, runners, handle bars). `tube_loop(bm, center, u, v, width,
height, corner, radius)` sweeps a round profile along a rounded rectangle
(door gaskets, rack frames). Op form: `primitive kind=rod points=[...]` and
`primitive kind=loop loop={...}`. Exempt them from edge finish with
`finish mode=none reason="round tube"`; bevel their cap edges only if the ends
are visible.

## H10. Glass

Window and inner door glass are separate parts with a transparent material and
no shadow casting (`op shading cast_shadow=false`); recess them 0.5 mm into a
pocket so they never share a plane with the frame.

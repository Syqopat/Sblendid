# Box modelling with Sblendid ops

A modeller does not type coordinates of finished parts. They drop a primitive,
scale it to size, then shape it face by face: inset a frame, push a pocket in,
add an edge loop, tilt a panel, bevel what catches light. Sblendid's ops are
those moves. Every op runs live, is logged, and reports the part's vertex,
face and triangle counts and world bounds, so you can verify each step.

Runtime: `scripts/boxmodel.py`, `scripts/printed.py`. Test:
`tests/test_workflow.py`.

## Ops

| Group | Ops |
| --- | --- |
| Start | `primitive` (cube, cylinder, cone, plane, sphere, rounded_panel, rod, loop; `role=cutter target=...`), `reference` |
| Shape | `inset`, `extrude`, `loop_cut`, `move`, `scale`, `rotate`, `bevel_edges`, `delete_faces`, `flip`, `tag` |
| Assemble | `cut`, `origin`, `parent`, `duplicate` (`mirror_x`), `transform`, `modifier`, `delete`, `motion` |
| Surface | `material`, `assign` (whole part or `faces=`), `finish`, `shading`, `print_texture` |
| Inspect | `faces`, `info` (change nothing, not logged) |
| Clean | `purge`: unused materials, images and meshes, plus this asset's unused texture files |

`sblendid ops <name>` prints one op's parameters. Ops that change the model are
refused on a `done` asset until it is reopened (`sblendid reopen`).

## Naming

Short names become `SM_<Asset>_<Name>` (cutters `CUT_<Asset>_<Name>`,
materials `MAT_<Asset>_<Name>`). Parts live in `COL_<Asset>_Geo`, cutters in
the hidden `COL_<Asset>_Cutters`.

## Face selectors

Terms joined by `and`, world space, metres:

| Term | Meaning |
| --- | --- |
| `all` | every face |
| `side:-y` | normal along −Y (dot > 0.9); `side:+z:0.7` sets the threshold |
| `extreme:-y` | the faces furthest along −Y |
| `x>0.1`, `z<=0.4`, `abs(x)<0.2` | face centre comparisons |
| `largest`, `smallest` | keep one face |
| `last` | faces the previous shaping op produced or touched (after `inset`: the inner faces; the rim is `tag:rim`) |
| `tag:name` | faces tagged with `tag` |
| `index:3,7` | indices from `faces` |

A selection that matches nothing is an error, never a silent no-op. Inspect
before acting: `sblendid op Oven faces object=Body "faces=side:-y"`.

## A modeller's sequence: oven body with a door frame

```bash
sblendid op Oven primitive name=Body kind=cube size=[0.6,0.6,0.805] location=[0,0,0.4325]
sblendid op Oven inset object=Body "faces=side:-y" thickness=0.018      # frame around the front
sblendid op Oven extrude object=Body faces=last distance=-0.045          # door pocket
sblendid op Oven loop_cut object=Body axis=z at=[0.16,0.722]             # rails for drawer and panel
sblendid op Oven primitive name=Cavity kind=rounded_panel axis=y size=[0.46,0.36] corner=0.03 depth=0.49 location=[0,-0.01,0.425] role=cutter target=Body
sblendid op Oven primitive name=Door kind=cube size=[0.558,0.044,0.542] location=[0,-0.267,0.434]
sblendid op Oven origin object=Door point=[0,-0.289,0.163]               # hinge on the front bottom edge
sblendid op Oven motion object=Door axis=x angle=90                      # door opens flat, check it clears
sblendid op Oven finish object=Body width=0.003 segments=4
```

## Printed graphics

Zones, scales, digits and icons are textures, not geometry. `print_texture`
paints them with anti-aliased vector shapes, saves
`Textures/T_<Asset>_<Name>.png` next to the `.blend`, creates
`MAT_<Asset>_<Name>` and projects UVs from a plane (`xy` for tops, `xz` for
fronts; `tilt` for tilted panels).

Shape types, in metres on the printed area (origin at its centre):

| type | fields |
| --- | --- |
| `line` | `a`, `b`, `width`, `color` |
| `ring` | `center`, `radius`, `width`, optional `dashes`, `duty`, `gap: [start_deg, end_deg]` (0° = up) |
| `dot` | `center`, `radius` |
| `box` | `center`, `size`, `radius`, `width` or `fill: true` |
| `ticks` | `center`, `count`, `start`, `end` (degrees, 0° = up), `inner`, `outer`, `width` |
| `text7` | `text` (digits, `:`, `-`), `center`, `height`, optional `thickness`, `shear`, `ghost` (unlit segments) |

```bash
sblendid op Oven print_texture --json '{"object": "Cooktop", "name": "Hob", "size": [0.6, 0.6], "center": [0, 0, 0.841], "plane": "xy", "px_per_m": 3400,
  "shapes": [{"type": "ring", "center": [-0.135, -0.11], "radius": 0.09, "width": 0.0016},
             {"type": "ring", "center": [-0.135, -0.11], "radius": 0.056, "width": 0.0012, "dashes": 40}], "roughness": 0.05}'
```

Displays use `emission_strength` so the graphics glow.

## Pitfalls the ops already handle

- `extrude` deletes the original faces; bmesh leaves them in place and closes
  the pocket with a hidden inner face (z-fighting, non-manifold).
- Face layers are created before selection; adding a layer later invalidates
  BMesh face references.
- `inset` recreates the selected faces; `last` is found through a marker layer.
- `primitive role=cutter` copies the target's first material onto the cutter so
  new faces get a material; give it its own (dark slot, enamel cavity) when the
  cut should look different.

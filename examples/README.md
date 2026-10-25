# examples/ — acceptance evidence

Every artifact here was produced by the toolchain this skill ships, on
Blender 5.2.2 LTS. The E2E prototype is the proof of the vertical slice:
**connect → build → rig (IK) → weight → animate → observe (dump/screenshots)
→ render (MP4) → verify**.

## The E2E prototype (`build_e2e_character.py`)

One headless command reproduces everything:

```bash
blender -b --python examples/build_e2e_character.py -- examples
```

What it does, in order — the same loop the skill teaches:

1. Builds a blocky humanoid from primitives (14 meshes incl. ground).
2. Builds `WalkRig`: 14-bone armature; legs get **IK** (targets
   `ik.foot.L/R`, chain_count=2), arms stay FK.
3. Auto-weights all meshes (`ARMATURE_AUTO`), pins the head mesh to `chest`.
4. Animates 60 frames @ 24 fps (20-frame walk cycle): IK targets stride along
   Y with swing-phase lift, root bobs + yaws, chest counters, arms swing.
5. Saves `e2e_character.blend`.
6. **Self-verifies** through `scripts/scene_dump.py`'s `build_dump`:
   14 bones, IK chain_count=2 with the right target, vertex groups populated,
   fcurves on FK pose bones (and NONE on IK-driven thighs), IK-target
   locations keyed. Writes `e2e_dump.json`.
7. Renders `e2e_walk_preview0001-0060.mp4` via `scripts/anim_preview.py`
   (5.2 `media_type=VIDEO` → FFMPEG H.264, EEVEE headless) and verifies the
   ftyp box.

## Files

| File | What it proves |
| --- | --- |
| `build_e2e_character.py` | the whole recipe, reproducible headless |
| `e2e_character.blend` | rigged + animated character (open it, press play) |
| `e2e_dump.json` | scene_dump rigging/animation/geometry sections on the real rig |
| `e2e_walk_preview0001-0060.mp4` | rendered walk cycle (watch it!) |
| `shots/render_f0007.png` / `shots/render_f0019.png` | extreme stride poses (half cycle apart) |
| `shots/walk_f*.png` | (removed — superseded by stills) |

## Verified facts (observed, not assumed)

- Walk motion is real: f7-vs-f19 stills differ in ~9.4% of raw pixel bytes;
  frames 1 and 13 look identical because half-cycle poses are mirror-symmetric
  from a symmetric camera — a good lesson in *why you sample different phases
  when verifying motion*.
- Early iteration walked **sideways**: the IK targets swung along X while the
  character faced +Y. Caught by visual inspection — dump assertions passed.
  Verification needs BOTH structural (dump) and visual (render) evidence.

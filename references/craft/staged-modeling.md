# Staged modelling with the user in the loop

Work the way a modeller works: one stage at a time, each ending with pictures
and a question. The user watches the live Blender; stop after every stage and
wait for approval or changes.

## S0. Scene setup

- Units metric, length unit centimetres, scale 1.0.
- Collections: `REF_*` (scale references), `COL_<Asset>_Geo`,
  `COL_<Asset>_Cutters` (hidden), `COL_<Asset>_Blockout` (hidden once replaced).
- Scale reference: a 1.75 m human (cylinder plus head) and the asset envelope as
  a wire box.
- Save to the project's working folder immediately, then after every stage.
- Pick the modelling front: Blender's front view looks along +Y, so model the
  front facing −Y and turn it at export time.

## Stages

| Stage | Deliverable | Show the user |
| --- | --- | --- |
| 1. Reference and scale | Spec sheet, human reference, envelope box | Envelope next to the human |
| 2. Blockout | One box per part, correct pivots, moving parts tested | 3/4 view, side view, moving part open |
| 3. Primary forms | Shell, frames, pockets, real thicknesses, live cutters | 3/4 view and close-up of the busiest area |
| 4. Secondary forms | Openings, handles, controls, glass, cavities | Same views plus the moving part open |
| 5. Details | Functional details from the spec sheet | Close-ups of each detail group |
| 6. Edge treatment | Bevel + WeightedNormal on every hard edge | Close-up in Material Preview |
| 7. Cleanup | Manifold check, no stray geometry, triangle budget | Numbers, not pictures |
| 8. UV and materials | Atlas or per-part materials, printed details as textures | Material Preview |
| 9. Engine prep | Facing, pivots, part split, export, report | The engine report |

## Rules for every stage

- Keep cutters live until export; never apply a boolean to "move on".
- After each stage: save, take screenshots (see
  `references/workflow/observe-act-verify.md`), look at them yourself, fix what
  is wrong, then present.
- Report honestly: what changed, what you fixed after looking, what still looks
  wrong to you.
- When the user rejects a stage, ask what reads wrong (proportion, structure,
  material) and go back to the stage where that was decided, usually the brief
  or the blockout.

## Moving parts

- Put the origin on the real pivot line (`set_origin` in `scripts/hardsurface.py`).
- Test the full range of motion in stage 2 and again after every stage that
  adds geometry to the moving part. Check it does not cut into neighbours.
- Children of a moving part (handle, trim, glass) are parented with their world
  matrix kept (`parent_keep`).

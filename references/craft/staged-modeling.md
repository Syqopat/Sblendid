# Staged modelling with the user in the loop

Work the way a modeller works: one stage at a time, each ending with pictures
and a question. Sblendid holds the stage, refuses to advance until its gates are
open, and logs every step in `.sblendid/assets/<Asset>/steps.jsonl`.

## Setup

- `sblendid init` once per game, in the folder that holds its models
  (gitignored in the game repo). Set the player camera:
  `project --set camera.eye_height=<m> camera.distance=<m>`.
- `sblendid new <Asset>` then `brief`, then `setup`: the `.blend` is created at
  `<project>/<Asset>/<Asset>.blend` (or `--blend`), units metric/centimetres,
  collections `COL_<Asset>_Geo` and the hidden `COL_<Asset>_Cutters`.
- Model the front facing −Y (Blender's front view); export turns it to −Z.

## Stages

| Stage | Deliverable | Show the user | Commands |
| --- | --- | --- | --- |
| brief | purpose, style, size, interaction, detail target | the brief and the target | `new`, `brief`, `ref add` |
| scale | `.blend` open, human and envelope | envelope next to the human | `setup`, `op reference` |
| blockout | one primitive per part at true size, pivots, motion tested | 3/4, side, moving part open | `op primitive`, `op origin`, `op motion` |
| primary | shell, frames, pockets, real thicknesses | 3/4 and the busiest area | `inset`, `extrude`, `loop_cut`, cutters |
| secondary | openings, handles, controls, glass | same views plus the moving part open | `scale`, `rotate`, `duplicate`, `parent` |
| details | functional details and printed graphics up to the target | close-ups and the `game` view | `print_texture`, `score` |
| edges | bevel and weighted normals everywhere, exemptions named | close-ups in Material Preview | `op finish`, `check` |
| cleanup | closed meshes, no loose parts, normals, engine limits | numbers, not pictures | `check` |
| materials | materials and UVs | Material Preview, `game` view | `material`, `assign`, `score` |
| export | GLB facing −Z, previews, engine report | the report and previews | `export` |

## Ending a stage

1. `shoot` the views the stage needs (`open:three_quarter` swings moving parts
   open for the shot) and look at every image yourself.
2. Fix what is wrong, shoot again.
3. `check`, `checkpoint`, and `score` where the stage asks for it.
4. Show the user: what changed, what you fixed after looking, what still looks
   wrong to you, and the score against the target.
5. Only after the user says yes: `approve --note "<their words>"`, then
   `advance`.

Any op after these steps makes them stale; `status` lists what to redo.

Use `close:<Part>` shots (`shoot Oven --views close:KnobLeft,close:Handle`) to
judge small parts instead of cropping screenshots.

## Changing a finished asset

A `done` asset refuses ops, custom code and `setup --fresh`. Reopen it at the
stage the change belongs to, with the user's words as the reason:

```bash
sblendid reopen Oven --stage details --reason "user: the handle is far too big"
```

The approvals of that stage and every later one are archived, so the change
passes their gates again before the next `export`.

## Rules

- Keep cutters live until export; never apply a boolean to move on.
- When the user rejects a stage, ask what reads wrong (proportion, structure,
  material, detail level) and go back to where that was decided.
- Moving parts: origin on the real pivot line (`op origin`), range tested with
  `op motion` at blockout and after every stage that adds to them; `check`
  reports parts that swing through the floor.
- Children of a moving part (handle, trim, glass) are parented with their world
  matrix kept (`op parent`).

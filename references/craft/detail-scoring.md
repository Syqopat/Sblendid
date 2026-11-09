# Detail scoring: keeping every asset at the game's level

A model can be excellent in Blender and still be wrong for the game. The line
between "fits the game" and "too much" or "too plain" cannot be written as a
rule; it is learned from the game's own assets. Sblendid makes that line
explicit with a detail score per asset and a target per game, both set by the
agent.

## The score

Four parts, each 1–10. The headline is their mean, rounded half up to 0.5.

| Part | Question | 1 | 5 | 9 |
| --- | --- | --- | --- | --- |
| form | How far are the main volumes shaped beyond simple blocks? | untouched primitives | real proportions, frames, thicknesses | every volume shaped like the product |
| secondary | How much construction is modelled? | implied by colour | openings and moving parts with pivots | full construction, inner parts |
| fine | How many small functional parts? | none | the controls a player uses | every small part, hidden ones too |
| surface | Edges, materials, printed graphics? | flat colour, hard edges | materials per surface, main bevels | photoreal materials, wear, micro bevels |

The score measures how much detail there is, not how good the model is. A
stylised game can target 3 and a realistic one 8; both are correct when the
assets agree.

## The target

The score is the agent's job alone. Never ask the user to score, to set the
target or to choose the camera. `sblendid status <Asset>` shows the target and
where it came from:

1. **Brief**: you set it with a reason (`brief --detail-target N --reason ...`)
   when the user's request asks for a different look than the references
   ("simpler", "more detailed") or when there are no other assets yet. You
   translate the wish into the number; the user never sees the scale.
2. **References**: otherwise, the median of the game's existing assets, scored
   by you.

Tolerance is ±1.0 (project setting `detail_tolerance`).

## Procedure

1. **Camera.** Read the player camera from the game itself: camera mode
   (first person, third person), character eye height, reach and typical
   distance. Write it once: `project --set camera.eye_height=1.4 camera.distance=1.5`.
2. **References.** For each existing asset of the game: look at it from the
   player's camera (preview renders or shots), then
   `sblendid ref add Chair --parts form=4,secondary=3,fine=2,surface=4 --images chair.png --notes "..."`.
3. **While modelling.** In details, edges and materials, run
   `sblendid shoot <Asset> --views three_quarter,game,...`, open the images,
   then `sblendid score <Asset>` for the sheet, then record
   `--parts ... --notes "one sentence per part"`.
4. **Off target.** `too detailed` or `too plain`: bring the model to the target
   and score again. Mention the score and target when presenting the stage.

## Translating the user's words

- "Simpler" / "sade" is a big step, not a nudge: go at least two points below
  the references, and drop whole categories of detail rather than thinning them.
  On a stylised horror game's oven, "simpler" set to 5 (references 6.5) still kept a clock
  and hob rings and was rejected as "almost the same as before".
- Printed text and graphics (clock digits, zone rings, scales, icons) are
  detail. At low targets leave them out entirely.
- After the user corrects the level, lower or raise the target with their words
  as the reason and remove or add whole features, then show them again.

## Judging like a player

- Start from the `game` shot: the player's eye height and distance from the
  project camera. A first-person human and a third-person creature see
  different games.
- Score what a player perceives. Detail no player sees does not raise the score
  and is wasted work.
- Put the asset next to the reference images in your head: would it look out
  of place?
- Never score by triangle count; the metrics in the sheet are supporting
  evidence only.
- Be honest about your own bias: models seen up close in Blender always look
  better than in the game.

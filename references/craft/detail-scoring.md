# Detail scoring: keeping every asset at the game's level

A model can be excellent in Blender and still be wrong for the game. The line
between "fits the game" and "too much" or "too plain" cannot be written as a
rule; it is learned from the game's own assets. Sblendid makes that line
explicit with a detail score per asset and a target per game.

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

`sblendid status <Asset>` shows the target and where it came from, in this
order:

1. **User**: the user named a level (`brief --detail-target N --target-by user`).
   Always wins.
2. **User references**: the median of references the user scored.
3. **AI references**: the median of references you scored.
4. **AI brief**: no other assets yet; you set it from the brief with a reason.

Tolerance is ±1.0 (project setting `detail_tolerance`).

## Procedure

1. **At `new`.** Tell the user, in their language, that Sblendid scores detail
   so all assets match. Ask whether they want to score existing assets
   themselves as references. If their request already says, follow it. Never
   push them to do it.
2. **References.** For each existing asset: take its game-camera picture (or
   use the user's), then
   `sblendid ref add Chair --parts form=4,secondary=3,fine=2,surface=4 --images chair.png --scorer user|ai --notes "..."`.
3. **While modelling.** In details, edges and materials, run
   `sblendid shoot <Asset> --views three_quarter,game,...`, open the images,
   then `sblendid score <Asset>` for the sheet, then record
   `--parts ... --notes "one sentence per part"`.
4. **Off target.** `too detailed` or `too plain`: show the user the shots, the
   reference images and the number, and ask. Their answer wins. If they keep
   it, note it in the approval.

## Judging like a player

- Start from the `game` shot: the player's eye height and distance from the
  project camera (`project --set camera.eye_height=...`). A snail's view and a
  standing human's view are different games.
- Score what a player perceives. Detail no player sees does not raise the score
  and is wasted work.
- Put the asset next to the reference images in your head: would it look out
  of place?
- Never score by triangle count; the metrics in the sheet are supporting
  evidence only.
- Be honest about your own bias: models seen up close in Blender always look
  better than in the game.

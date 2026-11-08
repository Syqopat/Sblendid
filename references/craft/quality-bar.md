# Quality bar: what makes a model look machine-made

Run this list on every screenshot before showing it. Each item is a mistake an
AI made in a real session and a user rejected.

## Structure

- [ ] Parts are not just stacked boxes: panels sit in frames with reveals.
- [ ] Every part has believable thickness, and parts do not overlap other parts
      (overlapping volumes z-fight; cut a notch instead).
- [ ] Proportions match the spec sheet within a few millimetres.
- [ ] Moving parts swing on their real pivot and clear their neighbours.

## Surface

- [ ] No hard 90° CG edges: every visible hard edge has a small bevel and the
      object has WeightedNormal.
- [ ] Glass, screens and metal are separate materials, not one colour.
- [ ] Printed details (zones, icons, digits) are textures, not geometry.

## Organic and generated models

- [ ] The mesh is closed: back-face culling engines show holes as see-through
      gaps. Run `scripts/mesh_repair.py:inspect` before export.
- [ ] No noise blobs, stray islands or painted-on features the user did not ask
      for (eyes, logos).
- [ ] Colours match the art direction; brighten or saturate in the texture,
      not with lights.

## Animation

- [ ] Contact points stay on the ground (`skinning.ground_report`).
- [ ] The motion reads as the creature's real motion (a snail's body wave, not
      a push-pull).
- [ ] Rigid parts (shells, armour) do not tear at their rim.

## Fit to the game

- [ ] The detail score is on the game's target, judged from the `game` shot
      (`references/craft/detail-scoring.md`). A model that is great in Blender
      but out of place next to the game's other assets is a rejection.
- [ ] Detail the player never sees was not added just because it is possible.

## Presentation

- [ ] Screenshots were taken after shaders finished compiling.
- [ ] Material Preview, not Solid, when metal is involved (metal is black in
      Solid).
- [ ] The view frames the asset; a close-up shows the busiest area.

# Design brief: think like the person who designed the real object

A model looks machine-made when it is built from the first shapes that come to
mind. It looks designed when every part answers "why is this here, and how is
the real thing made?". Write the brief before the first vertex.

## D1. Ask what only the user can decide

One short round of questions, each with a recommended option:

- **Type** (freestanding range or built-in oven, office chair or stool).
- **Style and finish** (black glass and stainless, matte black, white).
- **Interaction** (what opens, slides, turns or holds items).
- **Camera distance and budget** (hero interactable or background dressing).

Do not ask about things the brief can settle with research (dimensions, part
layout, hinge type).

## D2. Research the real product

Name the reference class (for example "60 cm freestanding electric range,
2020s, touch controls") and list what real products in that class share:

| Question | Oven answer |
| --- | --- |
| Overall size | 600 W × 600 D × 850 H mm |
| How the shell is built | Stainless U-shell, front face frame around door and drawer |
| Reveals and gaps | 3 mm around the door, 18 mm stiles, 10 mm rail between door and drawer |
| What the user touches | Bar handle on standoffs, two knobs, touch display |
| Functional details | Cooling slot under the panel, door window, cavity with runners, fan cover, lamp, gasket |
| Materials | Brushed steel, black ceramic glass, enamel cavity, dark plastic plinth |
| How it moves | Door hinges at its bottom front edge and drops forward 90° |

## D3. Write the spec sheet

A table the user can approve in one read:

- Every part, its size in millimetres, its material, and whether it is a
  separate object (moving parts, transparent parts and emissive parts always
  are).
- Pivot of every moving part (hinge line, slide axis, rotation centre).
- The engine target and its constraints (see `references/export/`).

## D4. Part logic beats detail count

Real products read through structure, not greebles:

- **Frames and reveals.** Panels sit inside frames with a visible gap. A door
  flush with nothing around it reads as a box.
- **Thickness.** Doors, glass and panels have real thickness and edge
  treatment. Nothing is paper-thin.
- **Material breaks.** A change of material happens at a physical seam.
- **Function first.** Every detail has a job: vents release heat, gaskets seal,
  standoffs let fingers wrap the handle.
- **Restraint.** Everyday objects get no sci-fi panel lines or random bolts.

## D5. Proportion check

Before detailing, compare the blockout against the reference numbers and a
1.75 m human reference. Most "wrong" models are wrong at this stage, not in the
details.

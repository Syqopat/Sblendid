# Sblendid

Sblendid lets an AI agent model game assets in **Blender 5.2** the way a
professional modeller does, and keeps the work managed: the agent shapes
primitives face by face in the user's live Blender, every step is logged, every
stage ends with checks, pictures and the user's approval, and every asset is
scored so it matches the detail level of its game.

It works with any agent that can run a command or talk to an MCP server:
Claude Code, Antigravity, ZCode, Codex and others.

## Why

Agents left alone write throwaway bpy scripts, build models out of stacked
boxes, and judge them up close in Blender instead of in the game. Sblendid
replaces that with:

- **A modeller's toolset.** 29 ops: primitives, inset, extrude, loop cuts, face
  scale/move/rotate, edge bevels, live boolean cutters, edge finish, printed
  textures, pivots and motion tests. Faces are chosen with readable selectors
  such as `side:-y and largest` or `extreme:+z`.
- **Management instead of improvisation.** Ten stages from brief to export.
  Each stage has gates (fresh screenshots, automatic checks, a checkpoint, a
  detail score, the user's approval) and Sblendid refuses to advance until they
  are open.
- **A detail score per game.** Four parts (form, secondary, fine, surface),
  1–10, judged by the agent from the player's camera against the game's
  reference assets. The user is never asked to score.
- **Automatic checks.** Naming, z-fighting between parts, edge finish, closed
  meshes, loose geometry, inside-out normals, engine triangle limits,
  materials, UVs, moving parts that swing through the floor.
- **An escape hatch with a paper trail.** Custom code is allowed when no op
  fits, but it is logged with its reason; repeated reasons become new ops.
- **Engine export.** Headless on a copy of the `.blend`: GLB with the front at
  −Z for Roblox, engine report and preview renders, named after the `.blend` so
  two versions in one folder never overwrite each other.

## Quick start

```bash
# 1. Blender 5.2 with the Blender Lab MCP add-on running (see install.md)
# 2. In the folder that holds a game's models:
sblendid init --name MyGame --eye-height 1.6 --distance 2.5
sblendid new Oven --kind furniture
sblendid brief Oven --set purpose="kitchen oven" style="realistic" size="60x60x85cm" interaction="door opens" \
    --detail-target 7 --reason "realistic first-person horror; no other assets yet"
sblendid approve Oven --note "user approved the brief"
sblendid advance Oven
sblendid setup Oven
sblendid op Oven primitive name=Body kind=cube size=[0.6,0.6,0.805] location=[0,0,0.4325]
sblendid op Oven inset object=Body "faces=side:-y" thickness=0.018
sblendid op Oven extrude object=Body faces=last distance=-0.045
sblendid shoot Oven --views three_quarter,game
sblendid status Oven
```

Every command prints JSON with the stage, its gates and what to do next.

## Commands

| Command | Purpose |
| --- | --- |
| `init`, `project --set` | Create a project for a game; player camera, engine limits |
| `new`, `brief` | Start an asset; record the brief and the detail target |
| `setup` | Open or create the asset's `.blend` in the live Blender |
| `ops`, `op` | List ops; run one op live |
| `shoot` | Settled viewport screenshots: `three_quarter`, `front`, `side`, `back`, `top`, `game`, `open:<view>`, `close:<Part>` |
| `check`, `checkpoint` | Automatic checks; verified checkpoint |
| `score`, `ref add/list/remove` | Detail score sheet and record; the game's references |
| `approve`, `advance`, `reopen`, `status`, `log` | Stage management; `reopen` takes a finished asset back to a stage |
| `custom`, `custom-report` | Logged escape hatch; tool gaps |
| `export` | GLB and previews, headless, named after the `.blend` file |

The MCP server (`sblendid-mcp`) exposes the same commands as `sblendid_*`
tools; `sblendid_shoot` returns the screenshots as images.

## Layout

```
SKILL.md                 Entry point the agent reads
install.md               Skill links, CLI, MCP and Blender connection
bin/                     sblendid and sblendid-mcp launchers
sblendid/                Manager: projects, stages, scoring, commands, CLI, MCP
scripts/                 Runtime that runs inside Blender (ops, checks, capture, export, libraries)
references/
├── craft/               Design brief, staged modelling, detail scoring, quality bar
├── modeling/            Box modelling, hard surface, bmesh editing, cleanup, game export
├── rigging/             IK armatures, procedural skinning and posing
├── animation/           Walk cycles and keyframe loops
├── rendering/           MP4 previews
├── export/              Roblox
└── workflow/            Observe, act, verify
examples/                Oven, sword, walking character
manifests/               Recipe verification record
tests/                   Headless and live test suite
```

## Installation

See [`install.md`](install.md). In short:

```bash
git clone https://github.com/Syqopat/Sblendid.git && cd Sblendid
ln -sfn "$PWD" ~/.claude/skills/sblendid        # or your agent's skills folder
ln -sfn "$PWD/bin/sblendid" ~/.local/bin/sblendid
claude mcp add sblendid --scope user -- "$PWD/bin/sblendid-mcp"
```

Or install the package: `pip install .` (provides `sblendid` and `sblendid-mcp`
with the Blender runtime). The skill itself is the repository folder.

Update with `git pull`; linked agents pick up the change in their next session.

## Tests

```bash
python3 tests/run_all.py          # headless suite, starts its own Blender
python3 tests/run_all.py --live   # plus read-only tests against a running Blender
```

`tests/test_workflow.py` drives the real CLI against a headless Blender that
speaks the add-on's protocol: a crate is box-modelled, cut, textured, checked,
scored and exported. Live tests never change the user's open scene.

## Requirements

- Blender 5.2 LTS
- Python 3.10 or newer
- Blender Lab MCP add-on for live work
- `jsonschema` for `tests/test_scene_dump.py` (`pip install jsonschema`)

## Status

Verified on Blender 5.2.2 LTS. Ops cover hard-surface and furniture modelling.
Rigging, mesh repair and animation have libraries and references but no ops yet.
Not yet covered: geometry nodes authoring, cloth and simulations, shape keys,
automatic UV unwrapping.

## License

Released under the [GNU General Public License v3.0 or later](LICENSE) (GPL-3.0-or-later).

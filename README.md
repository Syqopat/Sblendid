# Sblendid

An agent skill that lets an AI model, repair, rig, animate and export 3D assets
in **Blender 5.2** the way a professional modeller does: research the real
object, agree a spec, build it stage by stage in the user's live Blender, and
prove every stage with screenshots and measurements.

It works with any agent that can read a skill folder or run a shell command:
Claude Code, Antigravity, ZCode, Codex and others.

## What it gives an agent

- **A modeller's process.** Design brief, spec sheet, staged modelling with an
  approval stop after every stage, and a quality bar built from real
  rejections.
- **Live control of Blender.** Through the official Blender Lab MCP add-on,
  either as MCP tools or through a small socket client that needs no agent
  configuration.
- **Libraries that run inside Blender.**
  - Hard surface: bounds-based builders, live boolean cutters with material
    transfer, edge finishing, pivots.
  - Mesh repair: seam merge, hole filling, normals, islands.
  - Computed skin weights and world-space posing.
  - Engine export with a Roblox report.
- **Observation.** JSON scene dumps, viewport screenshots, MP4 animation
  previews and verified checkpoints before destructive steps.
- **A verified knowledge base.** Every recipe is tracked in
  `manifests/recipe-manifest.json` with the test or evidence that proves it on
  the installed Blender build.

## Layout

```
SKILL.md                 Entry point the agent reads
install.md               Skill linking and Blender connection
scripts/                 Libraries and tools (run inside Blender unless noted)
references/
├── bpy-52-notes.md      Blender 5.2 API changes and production gotchas
├── craft/               Design brief, staged modelling, quality bar
├── modeling/            Hard surface, bmesh editing, organic cleanup, game export
├── rigging/             IK armatures, procedural skinning and posing
├── animation/           Walk cycles and keyframe loops
├── rendering/           MP4 previews
├── export/              Roblox
└── workflow/            Observe, act, verify
examples/
├── oven/                Hard-surface appliance with a working door
├── build_sword.py       bmesh modelling, atlas texture, FBX
└── build_e2e_character.py  IK-rigged walking character
manifests/               Recipe verification record
schemas/                 Scene dump JSON schema
tests/                   Headless and live test suite
```

## Quick start

1. Link the skill into your agent (see [`install.md`](install.md)).
2. Start Blender with its interface and the Blender Lab MCP add-on enabled.
3. Check the connection:
   ```bash
   python3 scripts/blender_client.py --ping
   ```
4. Ask your agent for an asset. It will ask a few design questions, show a
   spec, and build the model stage by stage in your Blender.

Build the example oven headless:

```bash
blender -b --factory-startup --python examples/oven/build_oven.py -- /tmp/oven
```

## Tests

```bash
python3 tests/run_all.py          # headless suite
python3 tests/run_all.py --live   # plus tests against a running Blender
```

## Requirements

- Blender 5.2 LTS
- Python 3.10 or newer for the shell tools
- Blender Lab MCP add-on for live work

## Status

Verified on Blender 5.2.2 LTS. Not yet covered: geometry nodes authoring, cloth
and simulations, shape key workflows, multi-file linking and automatic UV
unwrapping.

## License

Released under the [GNU General Public License v3.0 or later](LICENSE) (GPL-3.0-or-later).

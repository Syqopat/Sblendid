# Sblendid

A ZCode skill that teaches AI agents Blender 5.2 — modeling, rigging, animation,
materials, geometry nodes, rendering — with full **observation**: JSON scene dumps,
multi-angle viewport screenshots, MP4 animation previews, and checkpointed
safety for every destructive step.

## Architecture (3 layers)

1. **Transport** — official [Blender Lab MCP server](https://www.blender.org/lab/mcp-server):
   an add-on inside a running Blender + MCP config in ZCode. All Sblendid
   scripts are plain Python that run inside Blender, so they work over any
   pipe (official MCP → community blender-mcp → custom bridge → `blender -b`).
2. **Knowledge** — `references/<domain>/` recipes, each verified against the
   installed Blender build and tracked in `manifests/recipe-manifest.json`
   (`verified` / `failed` / `untested` / `stale`).
3. **Observation** — `scripts/` + `schemas/`: the observe → act → verify loop.

## Install

See [`install.md`](install.md).

## Development

```bash
# headless test suite (no MCP needed)
python3 tests/test_scene_dump.py

# live transport tests (requires Blender + MCP running)
python3 tests/test_transport.py
```

## Roadmap

**Milestone 1 (vertical slice) — DONE (2026-10-25):** connect to Blender 5.2 →
create a scene → read it as JSON → screenshot → render animation to MP4 →
checkpoint save/restore → E2E walking character with IK rig, all test-verified
(`tests/run_all.py --live`: 6/6 PASS) and visually accepted (`examples/`).

Next candidates (add only with a test, see SKILL.md §6): geometry nodes
authoring, shape-key animation, cloth/sim, UV workflows, multi-file linking.

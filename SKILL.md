---
name: sblendid
description: Drive, inspect, rig, animate, and render in Blender 5.2 from ZCode. Use when the user wants anything Blender-related - modeling, rigging, animation, materials, lighting, geometry nodes, rendering, or observing/debugging a .blend scene - through verified bpy recipes, live scene dumps, viewport screenshots, and MP4 animation previews.
---

# Sblendid — Blender 5.2 skill for AI agents

Sblendid lets an AI agent work inside a real Blender 5.2 instance: build scenes,
rig characters, animate, render, and **observe the result** (JSON scene dumps,
multi-angle viewport screenshots, MP4 animation previews) in a tight
observe → act → verify loop.

> **Status: under construction.** Layers become "real" only after their tests
> pass. Until then this file describes the target, not guaranteed capability.
> Everything below the `## Verified capabilities` line is written ONLY from
> what tests have proven — hypothetical features are never listed.

## Layout

| Path | Purpose |
| --- | --- |
| `scripts/scene_dump.py` | Scene → JSON (modular sections, stable IDs) |
| `scripts/screenshot.py` | Multi-angle viewport captures |
| `scripts/anim_preview.py` | Frame range → MP4 preview |
| `scripts/checkpoint.py` | Verified save / restore checkpoints |
| `scripts/bg_run.py` | Headless batch runner (`blender -b`) |
| `schemas/scene_dump.schema.json` | Contract for scene_dump output |
| `references/<domain>/` | Verified bpy recipes per domain |
| `manifests/recipe-manifest.json` | Verification record per recipe |
| `tests/` | Live vs headless test suite |

## Workflow (target)

1. **Ensure transport** — connect to running Blender via MCP (see `install.md`).
2. **Observe** — `scene_dump.py` (summary first), `screenshot.py`.
3. **Act** — execute recipes from `references/` (check `status` in the manifest:
   only trust `verified`).
4. **Verify** — re-dump the changed section, screenshot, or render an MP4 and
   actually watch it.
5. **Checkpoint** — before destructive operations: save + integrity-check
   via `checkpoint.py`, THEN proceed. On failure: `restore-last`.

## Safety rules

- MCP server binds to localhost only. No external network exposure.
- Checkpoints protect scene data, NOT against arbitrary Python execution —
  never pipe untrusted code through the transport.
- Destructive ops (delete, clear, overwrite datablocks) may not start until
  the pre-op checkpoint has passed its integrity check.
- Retention: last 10 checkpoints by default, older ones pruned.

## Verified capabilities

_(Empty until the first vertical slice passes. Each entry names the test that
proves it, e.g. "transport exec roundtrip — tests/test_transport.py::test_exec".)_

## Blender environment

- Target: Blender 5.2 LTS (exact `bpy.app.version_string` + build hash recorded
  in `manifests/recipe-manifest.json` at verification time).
- Recipe statuses: `verified` / `failed` / `untested` / `stale`.
- `references/bpy-52-notes.md` collects 5.2 API gotchas and deltas from 4.x.

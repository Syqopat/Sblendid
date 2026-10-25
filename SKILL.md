---
name: sblendid
description: Drive, inspect, rig, animate, and render in Blender 5.2 from ZCode. Use when the user wants anything Blender-related - modeling, rigging, animation, materials, lighting, rendering, or observing/debugging a .blend scene - through verified bpy recipes, live scene dumps, viewport screenshots, checkpointed safety, and MP4 animation previews.
---

# Sblendid — Blender 5.2 skill for AI agents

Work inside a real Blender 5.2 instance in a tight **observe → act → verify**
loop. Everything listed here is proven by the test suite
(`tests/run_all.py --live`, all green) or the E2E prototype
(`examples/`) on **Blender 5.2.2 LTS**.

## 1. Connect

Blender GUI running → the MCP bridge autostarts on localhost:9876 (~4 s).
ZCode exposes 26 `mcp__blender__*` tools; the core one is
`execute_blender_code`. Setup + fallbacks: `install.md`.
No GUI needed? Use headless batch (`scripts/bg_run.py`) — but viewport
screenshot tools then return errors by design.

**Exec conventions** (matters for every code you send):
- Return data via the `result` dict variable (JSON-serializable).
- Restricted context: use `bpy.context.view_layer.objects.active`, never
  `bpy.context.active_object`; window via `getattr(bpy.context, "window", None)`.
- The weak sandbox blocks `wm.quit_blender` / `wm.read_factory_settings` /
  `wm.read_factory_userpref` / `wm.read_userpref`; empty scene =
  `bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)`.
- Standard pattern: send a whole `scripts/*.py` file, then a call line
  (`result = build_dump(sections=["summary"])`).

## 2. Decision tree

- "What's in this scene?" → **scene_dump** (summary first, deep sections on
  demand) + **screenshot** if a GUI session is up.
- "Build/modify something" → recipes in `references/<domain>/` (check
  `manifests/recipe-manifest.json`: trust only `verified`).
- Destructive op (delete, clear, overwrite datablocks) → **checkpoint first**
  (`cp_save`), proceed only on verified `status ok`.
- "Did my change work?" → re-dump the affected section **and** visual check
  (stills at extreme poses, MP4 preview, or screenshots). Both. Always.
- "Show me the animation" → **anim_preview** MP4 → watch it; verify_mp4.

## 3. Tools (this repo)

| Tool | Use | Verify |
| --- | --- | --- |
| `scripts/scene_dump.py` | scene → JSON; sections: objects, geometry, modifiers, rigging, animation, diagnostics, keys | `tests/test_scene_dump.py` |
| `scripts/checkpoint.py` | `cp_save`/`cp_list`/`cp_prune`/`cp_restore_last`; integrity-checked | `tests/test_checkpoint.py` |
| `scripts/screenshot.py` | multi-angle viewport PNGs (front/back/left/right/top/persp/camera), GUI only | `tests/test_screenshot.py` (LIVE) |
| `scripts/anim_preview.py` | frame range → H.264 MP4 (EEVEE headless; Cycles fallback) + `verify_mp4` | `tests/test_animation.py` |
| `scripts/bg_run.py` | headless batch wrapper, no MCP needed | used by whole suite |

Dump contract: `schemas/scene_dump.schema.json` (identity = `session_uid`;
summary always present; sections opt-in; diagnostics flags missing files,
orphans, broken constraint targets).

## 4. Knowledge base

- `references/bpy-52-notes.md` — **read first**: 5.2 breaking changes
  (slotted actions, Bone.roll removed, `media_type=VIDEO`, restricted exec
  context, zero-user save trap, online-access pref).
- `references/rigging/armature-ik.md` — armature, IK, auto weights, bone collections.
- `references/animation/walk-cycle.md` — keyframe loops, IK-driven walks, slotted-action readback, drivers.
- `references/modeling/basics.md` — primitives, materials, lights.
- `references/rendering/video-preview.md` — MP4 flow, verification, pose stills.
- `references/workflow/observe-act-verify.md` — the loop, checkpoint gating, exec conventions.
- `examples/` — E2E proof: IK-rigged walking character, reproducible + self-verifying.

Manifest statuses: `verified` / `failed` / `untested` / `stale` — checked by
`tests/test_manifest.py` (files exist, ids unique, verified entries complete,
test refs resolve).

## 5. Safety

- MCP executes arbitrary Python in Blender **without guards** — localhost only,
  never pipe untrusted code through it.
- Checkpoints protect scene data, not execution. Verified checkpoint BEFORE
  destructive ops; restore = open the returned path in a fresh process.
- Retention: last 10 checkpoints (`.sblendid/checkpoints/`).
- Never expose the bridge port beyond localhost.

## 6. Verified capabilities

Proven by named tests on Blender 5.2.2 LTS (2026-10-25):

- Transport exec roundtrip + reconnect, 26 MCP tools over stdio — `tests/test_transport.py`
- Scene dump: schema-valid modular JSON with stable `session_uid`, rigging/
  animation/diagnostics depth — `tests/test_scene_dump.py`
- Checkpoint: verified save, restore proof in fresh process, retention — `tests/test_checkpoint.py`
- Animation: keyframe→fcurve readback, headless EEVEE MP4 + ftyp verification — `tests/test_animation.py`
- Screenshots: multi-angle capture with real view rotation (LIVE) — `tests/test_screenshot.py`
- Manifest sync: 22 tracked recipes, references resolve — `tests/test_manifest.py`
- E2E: blocky humanoid, IK leg rig (chain 2), auto weights, 20-frame walk
  cycle, rendered MP4, visually accepted — `examples/build_e2e_character.py`

Not yet proven (don't claim): geometry nodes authoring, cloth/sim, shape-key
animation workflows, multi-file linking, UV workflows. Add only with a test.

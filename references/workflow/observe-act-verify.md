# Workflow recipes — the observe → act → verify loop (Blender 5.2 + MCP)

Verified patterns from the Sblendid build itself (transport spike → E2E).

## W1. Connect & sanity-check

Blender GUI must be running (the addon's MCP bridge autostarts on
localhost:9876 in ~4 s; background mode never autostarts). Then:

- ZCode MCP tools appear as `mcp__blender__*` (26 tools).
- Raw fallback: null-byte-delimited JSON on port 9876,
  `{"type": "execute", "code": ..., "strict_json": false}` →
  `{"status", "result", "stdout", "stderr"}` (see tests/test_transport.py).

## W2. Observe BEFORE acting

```python
# via mcp__blender__execute_blender_code, sending scripts/scene_dump.py first:
result = build_dump(sections=["summary"])              # cheap overview
result = build_dump(sections=["rigging"])              # before touching a rig
result = build_dump(sections=["animation", "diagnostics"])
```
- `summary` is always present; deep sections are opt-in.
- Primary key = `session_uid` (stable in-session). Names are records.
- `diagnostics` catches missing files, zero-user orphans, broken targets.

## W3. Checkpoint before destructive ops

```python
# send scripts/checkpoint.py content, then:
result = cp_save(slug="before-retopo")     # save + integrity check (libraries.load)
# status ok → proceed; status error → DO NOT run the destructive op
# restore: open the returned path in a fresh Blender process
result = cp_list()                          # newest first
result = cp_prune(keep=10)                  # retention
```
Hard rule from SKILL.md: no delete/clear/overwrite before a verified
checkpoint. verified: tests/test_checkpoint.py

## W4. Act, then verify BOTH ways

1. **Structural**: re-dump the affected section; assert the expected change
   (new modifier present, fcurve counts, constraint targets).
2. **Visual**: render stills at extreme poses / an MP4 preview and actually
   look at them; or `screenshot_angles` from a GUI session.
   
   The E2E build passed every structural check while walking sideways —
   only the rendered frames exposed it. Never skip step 2.

## W5. MCP exec code conventions

- Return data via the `result` dict variable (must stay JSON-serializable;
  non-serializable values become `repr` strings when `strict_json` is false).
- Context is restricted: `bpy.context.view_layer.objects.active`, not
  `bpy.context.active_object`; `getattr(bpy.context, "window", None)`.
- Sending a whole script file + a call line is the standard pattern:
  `<file content>` + `\nresult = build_dump(sections=["summary"])`.
- Scripts guard their CLI block with `globals().get("__name__") == "__main__"`
  (never default it to `"__main__"` — exec namespaces have no `__name__`).

## W6. Headless batch (no Blender GUI needed)

```bash
.venv/bin/python scripts/bg_run.py scene.blend scripts/scene_dump.py -- --out dump.json --sections all
blender -b scene.blend -P scripts/anim_preview.py -- --out preview.mp4 --res 50
```
verified: bg_run pattern used by the whole test suite

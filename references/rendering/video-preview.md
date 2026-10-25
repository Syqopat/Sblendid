# Rendering recipes — previews, MP4, verification (Blender 5.2)

Verified against Blender 5.2.2 LTS (tests/test_animation.py, E2E prototype).

## R1. MP4 preview — the 5.2 output flow

```python
scene = bpy.context.scene
scene.frame_start, scene.frame_end = 1, 60

r = scene.render
r.image_settings.media_type = "VIDEO"     # NEW in 5.2: unlocks the enum below
r.image_settings.file_format = "FFMPEG"   # absent from the enum before this
r.ffmpeg.format = "MPEG4"
r.ffmpeg.codec = "H264"
r.ffmpeg.constant_rate_factor = "MEDIUM"
r.filepath = "/abs/path/preview"          # blender appends 0001-0060.mp4
r.resolution_percentage = 50              # fast previews
bpy.ops.render.render(animation=True)
```
- Headless `blender -b` EEVEE works on this machine (EGL GPU context).
- Output filename gets the frame-range suffix — search the directory for the
  newest `.mp4` instead of trusting the exact path (anim_preview.py does this).
verified: tests/test_animation.py, e2e prototype

## R2. Always verify the file

```python
def verify_mp4(path):
    if not os.path.exists(path): return False, "missing"
    if os.path.getsize(path) < 4096: return False, "too small"
    with open(path, "rb") as fh: head = fh.read(12)
    return (head[4:8] == b"ftyp"), "ftyp ok"
```
The skill ships this as `anim_preview.verify_mp4` — use it; never trust a
render that returned "ok" without checking the artifact.
verified: tests/test_animation.py (accepts real mp4, rejects garbage)

## R3. Still frames for pose verification

```python
scene.render.image_settings.media_type = "IMAGE"
scene.render.image_settings.file_format = "PNG"
scene.frame_set(7)
scene.render.filepath = "/abs/path/pose_f0007"
bpy.ops.render.render(write_still=True)
```
Render the EXTREME poses (quarter-cycle apart), not frame 1 vs 13 of a
20-frame cycle — symmetric mirror poses look identical from symmetric cameras.
verified: e2e acceptance (f7 vs f19 differ ~9.4% of pixel bytes; f1 vs f13
looked identical despite real motion)

## R4. Choosing what to render

- Preview motion → MP4 at 25–50% res, EEVEE, then WATCH it.
- Verify a pose → 2–3 PNG stills at stride extremes.
- Inspect the viewport as the user sees it (GUI only) → screenshot tool.
- Thumbnail of the scene → the MCP addon's `render_thumbnail_to_path`.

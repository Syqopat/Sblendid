# Sblendid anim_preview — frame range → MP4 preview, headless-friendly.
#
# Renders the scene's animation to an H.264 MP4 using Blender's built-in
# FFMPEG. Works headless:  blender -b scene.blend -P anim_preview.py -- \
#   --out preview.mp4 [--start 1] [--end 48] [--step 1] [--res 50] [--samples 32]
# Via MCP exec: set the params then call anim_preview_render(params_dict).
#
# Output contract: on success result includes the path; the caller MUST verify
# the file (exists, size, mp4 magic bytes) — tests do this via file inspection.
#
# SPDX-License-Identifier: GPL-3.0-or-later

import json
import os

__all__ = ("anim_preview_render", "verify_mp4")


def verify_mp4(path):
    """Cheap structural verification: exists, >4KB, starts with ftyp box."""
    if not os.path.exists(path):
        return False, "file missing"
    size = os.path.getsize(path)
    if size < 4096:
        return False, "file too small (%d bytes)" % size
    with open(path, "rb") as fh:
        head = fh.read(12)
    if head[4:8] != b"ftyp":
        return False, "not an MP4 (no ftyp box)"
    return True, size


def anim_preview_render(params):
    """Render animation to MP4. `params` keys: out, start, end, step, res, samples, engine.

    Returns MCP-style {"status", "result"} with the verified output path.
    """
    import bpy

    result = {"status": "error", "result": {}}
    try:
        scene = bpy.context.scene
        out = params.get("out") or os.path.join(
            bpy.path.abspath("//") if bpy.data.filepath else os.getcwd(), "preview.mp4")
        out = bpy.path.abspath(out)
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)

        start = int(params.get("start", scene.frame_start))
        end = int(params.get("end", scene.frame_end))
        scene.frame_start = start
        scene.frame_end = end

        r = scene.render
        # 5.2 API: video output requires media_type=VIDEO first, which unlocks FFMPEG
        r.image_settings.media_type = "VIDEO"
        r.image_settings.file_format = "FFMPEG"
        r.ffmpeg.format = "MPEG4"
        r.ffmpeg.codec = "H264"
        r.ffmpeg.constant_rate_factor = "MEDIUM"
        r.ffmpeg.ffmpeg_preset = "GOOD"
        r.use_file_extension = True
        r.filepath = out[:-4] if out.lower().endswith(".mp4") else out

        saved_res = r.resolution_percentage
        if "res" in params:
            r.resolution_percentage = int(params["res"])

        engine = params.get("engine")
        if engine:
            r.engine = engine
        if r.engine == "CYCLES":
            saved_samples = scene.cycles.samples
            scene.cycles.samples = int(params.get("samples", 32))
            saved_use = scene.cycles.use_adaptive_sampling
            scene.cycles.use_adaptive_sampling = False

        bpy.ops.render.render(animation=True)

        r.resolution_percentage = saved_res
        if r.engine == "CYCLES" and "res" in params or r.engine == "CYCLES":
            scene.cycles.samples = saved_samples
            scene.cycles.use_adaptive_sampling = saved_use

        # Blender appends frame range to animation output: strip it back
        produced = None
        base = r.filepath
        candidates = [base + ".mp4", base + "0001-{:04d}.mp4".format(end),
                      base + "%04d-%04d.mp4" % (start, end)]
        for cand in candidates:
            if os.path.exists(cand):
                produced = cand
                break
        if produced is None:
            # search the output dir for the newest mp4
            d = os.path.dirname(base) or "."
            mp4s = [os.path.join(d, f) for f in os.listdir(d) if f.endswith(".mp4")]
            if mp4s:
                produced = max(mp4s, key=os.path.getmtime)

        if produced is None:
            return {"status": "error", "result": {"message": "render produced no mp4", "base": base}}
        ok, info = verify_mp4(produced)
        if not ok:
            return {"status": "error", "result": {"message": "output failed verification: %s" % info,
                                                  "path": produced}}
        return {"status": "ok", "result": {"path": os.path.abspath(produced),
                                           "size": info if isinstance(info, int) else None,
                                           "frames": [start, end, int(params.get("step", 1))]}}
    except Exception as ex:  # noqa: BLE001
        import traceback
        return {"status": "error", "result": {"error": str(ex), "traceback": traceback.format_exc()}}


if globals().get("__name__", "__main__") == "__main__":
    import sys

    _args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    _params = {}
    i = 0
    while i < len(_args):
        key = _args[i].lstrip("-")
        if i + 1 < len(_args) and not _args[i + 1].startswith("--"):
            _params[key] = _args[i + 1]
            i += 2
        else:
            _params[key] = True
            i += 1
    for _k in ("start", "end", "step", "res", "samples"):
        if _k in _params:
            _params[_k] = int(_params[_k])
    print(json.dumps(anim_preview_render(_params), indent=1))

# Sblendid screenshot — multi-angle viewport captures from a running GUI Blender.
#
# GUI-ONLY (needs a real window). Headless runs return status="error".
# Angles: front | back | left | right | top | persp | camera
# Writes PNGs: <out_dir>/angle_<name>_<frame>.png
#
# Usage via MCP exec:
#   result = screenshot_angles("/tmp/shots", angles=["front", "top", "camera"])
# Or CLI in GUI blender console:
#   import <this module>; screenshot_angles_main(["--out", "/tmp/shots"])
#
# SPDX-License-Identifier: GPL-3.0-or-later

import os

__all__ = ("screenshot_angles",)

_ANGLE_AXIS = {"front": "FRONT", "back": "BACK", "left": "LEFT",
               "right": "RIGHT", "top": "TOP", "bottom": "BOTTOM"}


def _find_v3d():
    from bpy import context

    for window in context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                return window, area, space, space.region_3d
    return None, None, None, None


def screenshot_angles(out_dir, angles=("front", "right", "top", "camera"),
                      frame_all_first=True):
    """Capture the largest 3D viewport from several angles. Returns MCP-style result."""
    import bpy
    from bpy import context

    result = {"status": "error", "result": {}}
    try:
        if bpy.app.background:
            return {"status": "error",
                    "result": {"message": "screenshots need a GUI Blender instance "
                                          "(viewport capture is unavailable in background mode)"}}
        window, area, space, region_3d = _find_v3d()
        if area is None:
            return {"status": "error", "result": {"message": "no VIEW_3D area found"}}

        os.makedirs(out_dir, exist_ok=True)
        scene = context.scene
        view_layer = context.view_layer
        saved_persp = region_3d.view_perspective
        saved_rotation = region_3d.view_rotation.copy()
        saved_location = region_3d.view_location.copy()
        saved_distance = region_3d.view_distance

        written = []
        with context.temp_override(window=window, area=area,
                                   region=next(r for r in area.regions if r.type == "WINDOW"),
                                   region_data=region_3d, scene=scene, view_layer=view_layer):
            if frame_all_first:
                bpy.ops.view3d.view_all(center=False)
            for angle in angles:
                if angle in _ANGLE_AXIS:
                    bpy.ops.view3d.view_axis(type=_ANGLE_AXIS[angle])
                elif angle == "persp":
                    # 5.2: view3d.view_perspective fails poll in exec context; set directly
                    region_3d.view_perspective = "PERSP"
                elif angle == "camera":
                    if scene.camera is None:
                        continue
                    region_3d.view_perspective = "CAMERA"
                else:
                    continue
                name = "angle_%s_%04d.png" % (angle, scene.frame_current)
                path = os.path.join(out_dir, name)
                bpy.ops.screen.screenshot_area(filepath=path)
                if os.path.exists(path):
                    written.append(path)

        # restore previous view state
        region_3d.view_perspective = saved_persp
        region_3d.view_rotation = saved_rotation
        region_3d.view_location = saved_location
        region_3d.view_distance = saved_distance

        if not written:
            return {"status": "error", "result": {"message": "no screenshots captured"}}
        return {"status": "ok", "result": {"shots": written, "dir": out_dir}}
    except Exception as ex:  # noqa: BLE001
        import traceback
        return {"status": "error", "result": {"error": str(ex), "traceback": traceback.format_exc()}}


def screenshot_angles_main(argv):
    import json

    out = "/tmp/sblendid_shots"
    angles = None
    i = 0
    while i < len(argv):
        if argv[i] == "--out":
            i += 1
            out = argv[i]
        elif argv[i] == "--angles":
            i += 1
            angles = [a for a in argv[i].split(",") if a]
        i += 1
    print(json.dumps(screenshot_angles(out, angles or ("front", "right", "top", "camera")), indent=1))


if globals().get("__name__", "__main__") == "__main__":
    import sys

    screenshot_angles_main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

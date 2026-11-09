import math
import os

import bpy
from mathutils import Vector


CLOSE_MARGIN = 1.15


def bounds(objects):
    points = [o.matrix_world @ Vector(c) for o in objects for c in o.bound_box]
    lo = Vector(tuple(min(p[i] for p in points) for i in range(3)))
    hi = Vector(tuple(max(p[i] for p in points) for i in range(3)))
    return lo, hi


def asset_bounds(asset):
    objects = []
    for name in ("COL_%s_Geo" % asset, "REF_%s" % asset):
        coll = bpy.data.collections.get(name)
        objects = [o for o in (coll.all_objects if coll else []) if o.type == "MESH"]
        if objects:
            break
    if not objects:
        return Vector((-0.5, -0.5, 0)), Vector((0.5, 0.5, 1))
    return bounds(objects)


def part_bounds(asset, part):
    obj = bpy.data.objects.get(part) or bpy.data.objects.get("SM_%s_%s" % (asset, part))
    if obj is None:
        raise ValueError("no part %r in asset %r" % (part, asset))
    objects = [o for o in [obj] + list(obj.children_recursive) if o.type == "MESH"]
    if not objects:
        raise ValueError("part %r has no mesh to frame" % obj.name)
    return bounds(objects)


def view_half_angle():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type != "VIEW_3D":
                continue
            region = next((r for r in area.regions if r.type == "WINDOW"), None)
            if region and region.width and region.height:
                aspect = min(region.width, region.height) / max(region.width, region.height)
                return math.atan(36.0 / area.spaces.active.lens * aspect)
    return math.atan(18.0 / 50.0 * 1000.0 / 1600.0)


def game_pitch(camera, center):
    camera = camera or {}
    drop = float(camera.get("eye_height", 1.6)) - center.z
    distance = float(camera.get("distance", 2.5))
    return 90.0 - math.degrees(math.atan2(drop, distance)), drop, distance


def close_view(asset, part, camera=None):
    lo, hi = part_bounds(asset, part)
    center = (lo + hi) / 2
    radius = max((hi - lo).length / 2, 0.005)
    pitch = game_pitch(camera, center)[0]
    yaw = float((camera or {}).get("yaw", -20.0))
    return (yaw, pitch, radius * CLOSE_MARGIN / math.sin(view_half_angle()), tuple(center))


def preset_view(asset, name, camera=None):
    if name.startswith("close:"):
        return close_view(asset, name.split(":", 1)[1], camera)
    lo, hi = asset_bounds(asset)
    center = (lo + hi) / 2
    size = max((hi - lo).length, 0.05)
    if name == "front":
        return (0.0, 88.0, size * 2.0, tuple(center))
    if name == "three_quarter":
        return (-32.0, 72.0, size * 2.0, tuple(center))
    if name == "back":
        return (180.0, 80.0, size * 2.0, tuple(center))
    if name == "side":
        return (-90.0, 85.0, size * 2.0, tuple(center))
    if name == "top":
        return (0.0, 25.0, size * 1.8, tuple(center))
    if name == "game":
        pitch, drop, distance = game_pitch(camera, center)
        return (float((camera or {}).get("yaw", -20.0)), pitch, math.hypot(drop, distance), tuple(center))
    raise ValueError("unknown view preset %r" % name)


def shoot(asset, path, view, camera=None, settle=64, shading="MATERIAL"):
    if bpy.app.background:
        raise RuntimeError("viewport screenshots need Blender with its interface")
    if isinstance(view, str):
        view = preset_view(asset, view, camera)
    set_shading(shading, "city.exr", 1.0)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return dict(screenshot(path, tuple(view), settle=settle), view=[round(v, 4) if isinstance(v, float) else v for v in view])


def hide_references(asset):
    geo = bpy.data.collections.get("COL_%s_Geo" % asset)
    ref = bpy.data.collections.get("REF_%s" % asset)
    if not geo or not ref or not any(o.type == "MESH" for o in geo.all_objects):
        return []
    hidden = [o for o in ref.all_objects if not o.hide_get()]
    for obj in hidden:
        obj.hide_set(True)
    return hidden


def overlay_spaces():
    return [a.spaces.active for w in bpy.context.window_manager.windows for a in w.screen.areas if a.type == "VIEW_3D"]


def shoot_many(asset, directory, views, camera=None, settle=64, moving=None, overlays=False):
    hidden = hide_references(asset)
    spaces = overlay_spaces()
    saved = [space.overlay.show_overlays for space in spaces]
    for space in spaces:
        space.overlay.show_overlays = overlays
    try:
        return _shoot_many(asset, directory, views, camera, settle, moving)
    finally:
        for space, value in zip(spaces, saved):
            space.overlay.show_overlays = value
        for obj in hidden:
            obj.hide_set(False)


def _shoot_many(asset, directory, views, camera=None, settle=64, moving=None):
    shots = []
    for item in views:
        name, view = (item, item) if isinstance(item, str) else (item["name"], item["view"])
        opened = None
        if isinstance(item, dict) and item.get("open") and moving:
            opened = []
            for obj_name in moving:
                obj = bpy.data.objects[obj_name]
                motion = obj.get("sb_motion")
                if motion:
                    axis = "xyz".index(str(motion["axis"]))
                    opened.append((obj, axis, obj.rotation_euler[axis]))
                    obj.rotation_euler[axis] += math.radians(float(motion["angle"]))
            bpy.context.view_layer.update()
        try:
            shots.append(dict(shoot(asset, os.path.join(directory, name + ".png"), view, camera, settle), name=name))
        finally:
            for obj, axis, value in opened or []:
                obj.rotation_euler[axis] = value
            bpy.context.view_layer.update()
    return {"shots": shots}


def moving_parts(asset):
    coll = bpy.data.collections.get("COL_%s_Geo" % asset)
    return [o.name for o in (coll.all_objects if coll else []) if o.get("sb_motion")]

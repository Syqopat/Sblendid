# Sblendid scene_dump — Blender scene → JSON dump (modular sections, stable IDs).
#
# Runs INSIDE Blender, two ways:
#
#   headless:  blender -b file.blend -P scene_dump.py -- --out dump.json --sections all
#   via MCP:   send this whole file as executed code, then call:
#              result = build_dump(sections=["summary", "rigging"])
#              (must be the last statement; `result` is the return channel)
#
# Sections: summary (always) | objects | geometry | modifiers | rigging |
#           animation | diagnostics | keys (full keyframe coordinates)
#
# Identity: `session_uid` is the primary key (unique per datablock in a live
# session; persists across save/reload within the session but changes on
# Blender restart). `name` is kept as a record, never as the sole key.
#
# SPDX-License-Identifier: GPL-3.0-or-later

import json
import math
import os
import sys
from datetime import datetime, timezone

__all__ = ("build_dump", "SECTIONS")

SECTIONS = ("objects", "geometry", "modifiers", "rigging", "animation", "diagnostics", "keys")

# Generic RNA dumping depth guard for nested property groups.
_MAX_PROP_DEPTH = 3


# ---------------------------------------------------------------------------
# helpers

def _uid(id_data):
    """Return session_uid of a datablock-like object, else None."""
    uid = getattr(id_data, "session_uid", None)
    return uid if isinstance(uid, int) else None


def _ref(id_data):
    """Compact datablock reference: stable uid + name record."""
    if id_data is None:
        return None
    return {"uid": _uid(id_data), "name": getattr(id_data, "name", None)}


def _vec(seq, nd=6):
    if seq is None:
        return None
    return [round(float(v), nd) for v in seq]


def _fcurve_info(fc, with_keys):
    info = {
        "data_path": fc.data_path,
        "array_index": fc.array_index,
        "keys": len(fc.keyframe_points),
        "extrapolation": fc.extrapolation,
        "modifiers": [m.type for m in fc.modifiers],
        "is_valid": fc.is_valid,
    }
    if with_keys:
        info["keyframe_points"] = [
            {
                "co": _vec((kp.co[0], kp.co[1]), 4),
                "handle_left": _vec(kp.handle_left, 4),
                "handle_right": _vec(kp.handle_right, 4),
                "interpolation": kp.interpolation,
                "easing": kp.easing,
                "select": bool(kp.select_control_point),
            }
            for kp in fc.keyframe_points
        ]
    else:
        info["range"] = _vec((fc.range()[0], fc.range()[1]), 4)
    return info


def _iter_fcurves(action, slot_identifier):
    """Yield fcurves for a slot across all channelbags (5.2 slotted actions)."""
    for layer in action.layers:
        for strip in layer.strips:
            channelbags = getattr(strip, "channelbags", None)
            if channelbags is None:
                continue
            for chb in channelbags:
                slot = getattr(chb, "slot", None)
                if slot is not None and slot_identifier is not None \
                        and slot.identifier != slot_identifier:
                    continue
                for fc in chb.fcurves:
                    yield fc


def _action_info(anim_data, with_keys):
    """Action summary for one animatable datablock (slotted-actions API)."""
    action = anim_data.action
    if action is None:
        return None
    slot = None
    try:
        slot = anim_data.action_slot
    except Exception:  # noqa: BLE001  # slot binding may be unset
        pass
    info = {
        "action": _ref(action),
        "slot_identifier": slot.identifier if slot is not None else None,
        "fcurves": [],
        "nla_tracks": [
            {
                "name": tr.name,
                "mute": tr.mute,
                "strips": [
                    {"name": s.name, "action": _ref(s.action) if hasattr(s, "action") else None,
                     "frame_start": float(s.frame_start), "frame_end": float(s.frame_end)}
                    for s in tr.strips
                ],
            }
            for tr in anim_data.nla_tracks
        ],
    }
    for fc in _iter_fcurves(action, slot.identifier if slot is not None else None):
        info["fcurves"].append(_fcurve_info(fc, with_keys))
    return info


def _drivers_info(anim_data):
    out = []
    for fc in anim_data.drivers:
        d = fc.driver
        out.append({
            "data_path": fc.data_path,
            "array_index": fc.array_index,
            "type": d.type,
            "expression": getattr(d, "expression", None),
            "use_self": getattr(d, "use_self", None),
            "variables": [
                {"name": v.name, "type": v.type,
                 "targets": [
                     {"id_name": t.id.name if t.id else None,
                      "data_path": t.data_path,
                      "bone_target": getattr(t, "bone_target", None),
                      "transform_type": getattr(t, "transform_type", None)}
                     for t in v.targets
                 ]}
                for v in d.variables
            ],
            "keys": len(fc.keyframe_points),
        })
    return out


def _rna_props_dump(rna_obj, depth=0):
    """Dump simple RNA properties of *rna_obj* generically.

    Pointers become `{"ref": name}`; collections become their length;
    enums their identifier. Unsafe properties are skipped silently.
    """
    out = {}
    if rna_obj is None or depth > _MAX_PROP_DEPTH:
        return out
    for prop in rna_obj.bl_rna.properties:
        if prop.identifier == "rna_type":
            continue
        try:
            if prop.is_readonly and prop.type == "POINTER":
                ptr = prop.get(rna_obj) if hasattr(prop, "get") else None
                ptr = getattr(rna_obj, prop.identifier, None)
                if ptr is None:
                    out[prop.identifier] = None
                elif hasattr(ptr, "name"):
                    out[prop.identifier] = {"ref": ptr.name}
                continue
            val = getattr(rna_obj, prop.identifier)
        except Exception:  # noqa: BLE001  # props can raise during undo etc.
            continue
        ptype = prop.type
        try:
            if ptype == "POINTER":
                out[prop.identifier] = {"ref": val.name} if val is not None and hasattr(val, "name") else None
            elif ptype == "COLLECTION":
                out[prop.identifier] = len(val) if hasattr(val, "__len__") else None
            elif ptype == "ENUM":
                out[prop.identifier] = val if isinstance(val, str) else [str(v) for v in val]
            elif ptype == "BOOLEAN" and getattr(prop, "is_array", False):
                out[prop.identifier] = [bool(v) for v in val]
            elif ptype == "INT" and getattr(prop, "is_array", False):
                out[prop.identifier] = [int(v) for v in val]
            elif ptype == "FLOAT" and getattr(prop, "is_array", False):
                out[prop.identifier] = _vec(val, 5)
            elif ptype in ("BOOLEAN", "INT"):
                out[prop.identifier] = val
            elif ptype == "FLOAT":
                out[prop.identifier] = round(float(val), 5)
            elif ptype == "STRING":
                out[prop.identifier] = val
            # else: skip (dynamic enums, timers, etc.)
        except Exception:  # noqa: BLE001
            continue
    return out


# ---------------------------------------------------------------------------
# sections

def _dump_objects(objects):
    out = {}
    for obj in sorted(objects, key=lambda o: o.name):
        entry = {
            "uid": _uid(obj),
            "name": obj.name,
            "type": obj.type,
            "library": obj.library.filepath if obj.library else None,
            "location": _vec(obj.location),
            "rotation_mode": obj.rotation_mode,
            "rotation_euler": _vec(obj.rotation_euler),
            "scale": _vec(obj.scale),
            "dimensions": _vec(obj.dimensions),
            "parent": _ref(obj.parent),
            "parent_type": obj.parent_type,
            "parent_bone": obj.parent_bone or None,
            "children": [_ref(c) for c in sorted(obj.children, key=lambda c: c.name)],
            "collections": [c.name for c in obj.users_collection],
            "hide_viewport": obj.hide_viewport,
            "hide_render": obj.hide_render,
            "data": _ref(obj.data) if obj.data else None,
            "n_modifiers": len(obj.modifiers),
            "n_constraints": len(obj.constraints) if hasattr(obj, "constraints") else 0,
            "n_materials": len(obj.material_slots) if hasattr(obj, "material_slots") else 0,
        }
        out[obj.name] = entry
    return out


def _dump_geometry(depsgraph, objects):
    out = {}
    for obj in sorted(objects, key=lambda o: o.name):
        data = obj.data
        if data is None:
            continue
        dtype = obj.type
        entry = {"uid": _uid(data), "name": data.name}
        if dtype == "MESH":
            entry.update({
                "verts": len(data.vertices),
                "edges": len(data.edges),
                "polygons": len(data.polygons),
                "uv_layers": [uv.name for uv in data.uv_layers],
                "vertex_colors": [vc.name for vc in data.color_attributes],
                "shape_keys": {
                    "count": max(len(data.shape_keys.key_blocks) - 1, 0) if data.shape_keys else 0,
                    "names": [kb.name for kb in data.shape_keys.key_blocks[1:]] if data.shape_keys else [],
                    "relative": bool(data.shape_keys.relative) if data.shape_keys else None,
                },
                "materials": [m.name if m else None for m in data.materials],
                "custom_split_normals": bool(data.has_custom_normals),
            })
            # evaluated (modifier-affected) counts
            try:
                obj_eval = obj.evaluated_get(depsgraph)
                mesh_eval = obj_eval.to_mesh()
                if mesh_eval is not None:
                    entry["evaluated"] = {
                        "verts": len(mesh_eval.vertices),
                        "edges": len(mesh_eval.edges),
                        "polygons": len(mesh_eval.polygons),
                    }
                    obj_eval.to_mesh_clear()
            except Exception:  # noqa: BLE001
                pass
            # vertex group stats (never dump raw weights); groups live on the object
            if obj.vertex_groups and data.vertices and data.vertices[0].groups:
                stats = []
                for vg in obj.vertex_groups:
                    n = 0
                    for v in data.vertices:
                        if any(g.group == vg.index for g in v.groups):
                            n += 1
                    stats.append({"name": vg.name, "index": vg.index, "verts_assigned": n})
                entry["vertex_groups"] = stats
        elif dtype in ("CURVE", "SURFACE"):
            entry.update({
                "splines": len(data.splines),
                "points": sum(len(s.bezier_points) + len(s.points) for s in data.splines),
                "materials": [m.name if m else None for m in data.materials],
            })
        elif dtype == "ARMATURE":
            entry.update({"bones": len(data.bones)})
        elif dtype == "CAMERA":
            entry.update({"lens": round(data.lens, 3), "sensor": round(data.sensor_width, 3),
                          "clip_start": data.clip_start, "clip_end": data.clip_end})
        elif dtype == "LIGHT":
            entry.update({"type": data.type, "energy": data.energy})
        out[obj.name] = entry
    return out


def _dump_modifiers(objects):
    out = {}
    for obj in sorted(objects, key=lambda o: o.name):
        if not obj.modifiers:
            continue
        out[obj.name] = [
            {
                "name": mod.name,
                "type": mod.type,
                "show_viewport": mod.show_viewport,
                "show_render": mod.show_render,
                "props": _rna_props_dump(mod),
            }
            for mod in obj.modifiers
        ]
    return out


def _dump_rigging(objects):
    out = {}
    for obj in sorted(objects, key=lambda o: o.name):
        if obj.type != "ARMATURE":
            continue
        arm = obj.data
        pose = obj.pose
        bone_infos = []
        for bone in sorted(arm.bones, key=lambda b: b.name):
            pb = pose.bones.get(bone.name)
            info = {
                "name": bone.name,
                "head": _vec(bone.head_local),
                "tail": _vec(bone.tail_local),
                # 5.2: Bone.roll was removed; orientation lives in the matrices
                "matrix_local": [round(float(v), 5) for row in bone.matrix_local for v in row],
                "parent": bone.parent.name if bone.parent else None,
                "children": [c.name for c in bone.children],
                "use_deform": bone.use_deform,
                "hide": bone.hide,
                "collections": [bc.name for bc in bone.collections],
                "constraints": [] if pb is None else [
                    {
                        "name": c.name,
                        "type": c.type,
                        "mute": c.mute,
                        "props": _rna_props_dump(c),
                    }
                    for c in pb.constraints
                ],
            }
            if pb is not None:
                info.update({
                    "pose_location": _vec(pb.location),
                    "pose_rotation_mode": pb.rotation_mode,
                    "pose_rotation": _vec(pb.rotation_euler),
                    "pose_scale": _vec(pb.scale),
                    "lock_ik": {
                        "ik_lin_x": pb.lock_ik_x, "ik_lin_y": pb.lock_ik_y, "ik_lin_z": pb.lock_ik_z,
                        "ik_rot_x": pb.use_ik_limit_x, "ik_rot_y": pb.use_ik_limit_y, "ik_rot_z": pb.use_ik_limit_z,
                    },
                    "bone_group": pb.bone_group.name if hasattr(pb, "bone_group") and pb.bone_group else None,
                })
            bone_infos.append(info)
        out[obj.name] = {
            "armature": _ref(arm),
            "bone_collections": [
                {"name": bc.name, "children": [c.name for c in bc.children]}
                for bc in arm.collections
            ],
            "bones": bone_infos,
            "n_bones": len(arm.bones),
        }
    return out


def _dump_animation(objects, with_keys):
    out = {}
    for obj in sorted(objects, key=lambda o: o.name):
        ad = obj.animation_data
        if ad is None:
            continue
        entry = {}
        action = _action_info(ad, with_keys)
        if action is not None:
            entry["action"] = action
        drivers = _drivers_info(ad)
        if drivers:
            entry["drivers"] = drivers
        if entry:
            out[obj.name] = entry
    # scene-level: shape key / node tree animation is skipped for now
    return out


def _dump_diagnostics(objects):
    import bpy

    diagnostics = {"missing_files": [], "zero_users": {}, "broken_targets": [], "linked_libraries": []}

    # missing external files
    for img in bpy.data.images:
        if img.source == "FILE" and img.filepath and not img.packed_file:
            if not os.path.exists(bpy.path.abspath(img.filepath)):
                diagnostics["missing_files"].append({"kind": "IMAGE", "name": img.name, "path": img.filepath})
    for lib in bpy.data.libraries:
        if not os.path.exists(bpy.path.abspath(lib.filepath)):
            diagnostics["missing_files"].append({"kind": "LIBRARY", "name": lib.name, "path": lib.filepath})
    for vf in bpy.data.fonts:
        if vf.filepath and vf.filepath != "<builtin>" and not os.path.exists(bpy.path.abspath(vf.filepath)):
            diagnostics["missing_files"].append({"kind": "FONT", "name": vf.name, "path": vf.filepath})

    # zero-user datablocks (orphaned data lingers and bloats files)
    for attr in ("objects", "meshes", "materials", "actions", "images", "armatures", "curves", "node_groups"):
        coll = getattr(bpy.data, attr, None)
        if coll is None:
            continue
        orphans = [d.name for d in coll if d.users == 0]
        if orphans:
            diagnostics["zero_users"][attr] = sorted(orphans)

    # constraints pointing at missing targets
    for obj in objects:
        for pb_con in getattr(obj, "constraints", []):
            if hasattr(pb_con, "target") and pb_con.target is None \
                    and pb_con.type not in ("CHILD_OF",):
                diagnostics["broken_targets"].append(
                    {"object": obj.name, "constraint": pb_con.name, "type": pb_con.type})
        if obj.type == "ARMATURE":
            for pb in obj.pose.bones:
                for c in pb.constraints:
                    if hasattr(c, "target") and c.target is None \
                            and c.type in ("IK", "COPY_LOCATION", "COPY_ROTATION", "COPY_TRANSFORMS", "TRACK_TO"):
                        diagnostics["broken_targets"].append(
                            {"object": f"{obj.name}/{pb.name}", "constraint": c.name, "type": c.type})

    diagnostics["linked_libraries"] = [
        {"name": lib.name, "filepath": lib.filepath, "relative": lib.filepath.startswith("//")}
        for lib in bpy.data.libraries
    ]
    return diagnostics


# ---------------------------------------------------------------------------
# entry points

def _jsonify(value):
    """Recursively normalize to JSON-safe types (bytes → str, odd objects → repr)."""
    if isinstance(value, dict):
        return {str(k): _jsonify(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonify(v) for v in value]
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return repr(value)


def build_dump(sections=None, with_keys=False):
    """Build the dump dict. `sections` None → summary only; "all" → everything."""
    import bpy

    if sections is None:
        sections = ()
    elif sections == "all":
        sections = SECTIONS
    else:
        bad = set(sections) - set(SECTIONS)
        if bad:
            raise ValueError("unknown sections: %s" % sorted(bad))
    with_keys = with_keys or "keys" in sections

    scene = bpy.context.scene
    objects = list(bpy.data.objects)
    depsgraph = bpy.context.evaluated_depsgraph_get()

    counts = {}
    for attr in ("objects", "meshes", "materials", "armatures", "actions", "images",
                 "collections", "lights", "cameras", "curves", "node_groups", "texts"):
        coll = getattr(bpy.data, attr, None)
        if coll is not None:
            counts[attr] = len(coll)

    window = getattr(bpy.context, "window", None)
    view_layer = bpy.context.view_layer
    active = view_layer.objects.active if view_layer is not None else None

    summary = {
        "blender": {
            "version": bpy.app.version_string,
            "version_tuple": list(bpy.app.version),
            "build_hash": bpy.app.build_hash,
        },
        "file": {
            "path": bpy.data.filepath,
            "is_dirty": bpy.data.is_dirty,
            "use_fake_user_note": "zero_users in diagnostics lists orphans",
        },
        "scene": {
            "name": scene.name,
            "engine": scene.render.engine,
            "frame_start": scene.frame_start,
            "frame_end": scene.frame_end,
            "frame_current": scene.frame_current,
            "fps": round(scene.render.fps / scene.render.fps_base, 4),
            "resolution": [scene.render.resolution_x, scene.render.resolution_y,
                           scene.render.resolution_percentage],
            "camera": _ref(scene.camera),
            "unit_system": scene.unit_settings.system,
        },
        "datablock_counts": counts,
        "mode": getattr(bpy.context, "mode", None),
        "active_object": _ref(active),
        "window_available": window is not None,
        "background": bpy.app.background,
        "objects_minimal": [
            {
                "uid": _uid(o), "name": o.name, "type": o.type,
                "parent": o.parent.name if o.parent else None,
                "visible": not o.hide_viewport,
            }
            for o in sorted(objects, key=lambda x: x.name)
        ],
    }

    dump = {
        "meta": {
            "tool": "sblendid scene_dump",
            "version": 1,
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "sections": [s for s in SECTIONS if s in sections],
        },
        "summary": summary,
    }
    if "objects" in sections:
        dump["objects"] = _dump_objects(objects)
    if "geometry" in sections:
        dump["geometry"] = _dump_geometry(depsgraph, objects)
    if "modifiers" in sections:
        dump["modifiers"] = _dump_modifiers(objects)
    if "rigging" in sections:
        dump["rigging"] = _dump_rigging(objects)
    if "animation" in sections:
        dump["animation"] = _dump_animation(objects, with_keys)
    if "diagnostics" in sections:
        dump["diagnostics"] = _dump_diagnostics(objects)
    return _jsonify(dump)


def _main(argv):
    """CLI mode: blender -b file.blend -P scene_dump.py -- --out dump.json [--sections all|csv]"""
    out = None
    sections = None
    with_keys = False
    it = iter(range(len(argv)))
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--out":
            i += 1
            out = argv[i]
        elif arg == "--sections":
            i += 1
            val = argv[i]
            sections = "all" if val == "all" else [s for s in val.split(",") if s]
        elif arg == "--keys":
            with_keys = True
        i += 1

    dump = build_dump(sections, with_keys)
    text = json.dumps(dump, indent=2, sort_keys=False, default=repr)
    if out:
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("scene_dump: wrote %s (%d bytes)" % (out, len(text)))
    else:
        print(text)


if globals().get("__name__") == "__main__":
    # `blender -b -P scene_dump.py -- <args>` → args after "--"
    _args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    _main(_args)

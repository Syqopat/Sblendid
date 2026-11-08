import math
import re

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

AXIS_VECTORS = {"x": Vector((1, 0, 0)), "y": Vector((0, 1, 0)), "z": Vector((0, 0, 1))}
LAST = "sb_last"
TAG_PREFIX = "sb_tag_"


class SelectionError(ValueError):
    pass


def signed_axis(text):
    text = text.strip().lower()
    sign = -1.0 if text.startswith("-") else 1.0
    return AXIS_VECTORS[text.lstrip("+-")] * sign


def asset_collections(asset):
    geo = collection("COL_%s_Geo" % asset)
    cutters = collection("COL_%s_Cutters" % asset, hidden=True)
    return geo, cutters


def full_name(asset, name, role="geo"):
    if re.match(r"^(SM|CUT|REF)_", name):
        return name
    prefix = {"geo": "SM", "cutter": "CUT", "reference": "REF"}[role]
    return "%s_%s_%s" % (prefix, asset, name)


def resolve(asset, name):
    for candidate in (name, full_name(asset, name, "geo"), full_name(asset, name, "cutter"), full_name(asset, name, "reference")):
        obj = bpy.data.objects.get(candidate)
        if obj is not None:
            return obj
    raise KeyError("no object named %r in asset %r" % (name, asset))


def to_world(obj):
    return obj.matrix_world.copy()


def world_normal(obj, normal):
    return (obj.matrix_world.to_3x3().inverted().transposed() @ normal).normalized()


def open_bmesh(obj, tags=()):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for name in (LAST, "sb_tmp", TAG_PREFIX + "rim") + tuple(TAG_PREFIX + t.lower() for t in tags):
        face_layer(bm, name)
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    return bm


def commit(obj, bm):
    bm.normal_update()
    bm.to_mesh(obj.data)
    obj.data.update()
    bm.free()


def face_layer(bm, name):
    return bm.faces.layers.int.get(name) or bm.faces.layers.int.new(name)


def mark_last(bm, faces):
    layer = face_layer(bm, LAST)
    for face in bm.faces:
        face[layer] = 0
    for face in faces:
        face[layer] = 1


COMPARE = re.compile(r"^(abs\()?([xyz])\)?\s*(<=|>=|<|>|=)\s*(-?[0-9.]+(?:e-?[0-9]+)?)$")


def _compare(value, op, target):
    tolerance = 1e-5
    return {"<": value < target - tolerance, ">": value > target + tolerance, "<=": value <= target + tolerance,
            ">=": value >= target - tolerance, "=": abs(value - target) <= 1e-4}[op]


def select_faces(obj, bm, spec):
    matrix = obj.matrix_world
    faces = list(bm.faces)
    terms = [t.strip() for t in re.split(r"\s+and\s+|&", spec.strip()) if t.strip()]
    if not terms:
        raise SelectionError("empty face selection")
    pick = None
    for term in terms:
        low = term.lower()
        if low == "all":
            continue
        if low == "last":
            layer = bm.faces.layers.int.get(LAST)
            faces = [f for f in faces if layer is not None and f[layer]]
            continue
        if low.startswith("tag:"):
            layer = bm.faces.layers.int.get(TAG_PREFIX + low[4:])
            faces = [f for f in faces if layer is not None and f[layer]]
            continue
        if low.startswith("side:"):
            parts = low[5:].split(":")
            axis = signed_axis(parts[0])
            threshold = float(parts[1]) if len(parts) > 1 else 0.9
            faces = [f for f in faces if world_normal(obj, f.normal).dot(axis) > threshold]
            continue
        if low.startswith("extreme:"):
            axis = signed_axis(low[8:])
            if faces:
                values = [(matrix @ f.calc_center_median()).dot(axis) for f in faces]
                best = max(values)
                faces = [f for f, v in zip(faces, values) if v >= best - 1e-4]
            continue
        if low.startswith("index:"):
            wanted = {int(i) for i in low[6:].split(",") if i.strip()}
            faces = [f for f in faces if f.index in wanted]
            continue
        if low in ("largest", "smallest"):
            pick = low
            continue
        match = COMPARE.match(low.replace(" ", ""))
        if match:
            use_abs, axis, op, target = match.group(1), match.group(2), match.group(3), float(match.group(4))
            index = "xyz".index(axis)
            kept = []
            for f in faces:
                value = (matrix @ f.calc_center_median())[index]
                if _compare(abs(value) if use_abs else value, op, target):
                    kept.append(f)
            faces = kept
            continue
        raise SelectionError("unknown selection term %r" % term)
    if pick and faces:
        faces = [max(faces, key=lambda f: f.calc_area()) if pick == "largest" else min(faces, key=lambda f: f.calc_area())]
    if not faces:
        raise SelectionError("selection %r matched no faces on %s" % (spec, obj.name))
    return faces


def region_edges(faces, mode="boundary"):
    chosen = set(faces)
    edges = set()
    for face in faces:
        for edge in face.edges:
            if mode == "all":
                edges.add(edge)
            elif sum(1 for f in edge.link_faces if f in chosen) == 1 or len(edge.link_faces) == 1:
                edges.add(edge)
    return list(edges)


def filter_edges(obj, edges, parallel=None, min_angle=None):
    kept = []
    for edge in edges:
        if parallel:
            direction = (obj.matrix_world.to_3x3() @ (edge.verts[1].co - edge.verts[0].co)).normalized()
            if abs(direction.dot(AXIS_VECTORS[parallel.lower()])) < 0.99:
                continue
        if min_angle is not None:
            if not edge.is_manifold or math.degrees(edge.calc_face_angle()) < min_angle:
                continue
        kept.append(edge)
    return kept


def face_verts(faces):
    seen = []
    ids = set()
    for face in faces:
        for vert in face.verts:
            if vert.index not in ids:
                ids.add(vert.index)
                seen.append(vert)
    return seen


def edit_world(obj, verts, fn):
    matrix = obj.matrix_world
    inverse = matrix.inverted()
    for vert in verts:
        vert.co = inverse @ fn(matrix @ vert.co)


def stats(obj):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    mesh.calc_loop_triangles()
    points = [obj.matrix_world @ v.co for v in mesh.vertices]
    tris = len(mesh.loop_triangles)
    evaluated.to_mesh_clear()
    lo = [round(min(p[i] for p in points), 5) for i in range(3)] if points else None
    hi = [round(max(p[i] for p in points), 5) for i in range(3)] if points else None
    return {"object": obj.name, "verts": len(obj.data.vertices), "faces": len(obj.data.polygons),
            "tris": tris, "bounds": [lo, hi], "modifiers": [m.name for m in obj.modifiers]}


def build_primitive_mesh(name, kind, size, segments, axis, radius, radius_end, depth, corner, points, loop):
    bm = bmesh.new()
    kind = kind.lower()
    if kind == "cube":
        bmesh.ops.create_cube(bm, size=1.0)
        for vert in bm.verts:
            vert.co = Vector((vert.co.x * size[0], vert.co.y * size[1], vert.co.z * size[2]))
    elif kind == "plane":
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
        for vert in bm.verts:
            vert.co = Vector((vert.co.x * 2 * size[0], vert.co.y * 2 * size[1], 0))
    elif kind in ("cylinder", "cone"):
        rotation = {"x": Matrix.Rotation(math.radians(90), 4, "Y"), "y": Matrix.Rotation(math.radians(-90), 4, "X"), "z": Matrix.Identity(4)}[axis.lower()]
        bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=radius,
                              radius2=radius if radius_end is None else radius_end, depth=depth, matrix=rotation)
    elif kind == "sphere":
        bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=max(8, segments // 2), radius=radius)
    elif kind == "rounded_panel":
        mesh = rounded_prism(name, axis.upper(), (0, 0), (size[0], size[1]), corner, (-depth / 2, depth / 2), segments=max(2, segments // 4))
        bm.from_mesh(mesh)
        bpy.data.meshes.remove(mesh)
    elif kind == "rod":
        rod(bm, points[0], points[1], radius, segments=segments)
    elif kind == "loop":
        tube_loop(bm, (0, 0, 0), loop.get("u", (1, 0, 0)), loop.get("v", (0, 0, 1)), loop["width"], loop["height"],
                  loop.get("corner", 0.0), radius, corner_segments=loop.get("corner_segments", 12), profile=segments)
    else:
        raise ValueError("unknown primitive kind %r" % kind)
    return bmesh_to_mesh(bm, name, smooth=kind in ("cylinder", "cone", "sphere", "rod", "loop"))


def op_primitive(asset, name, kind="cube", size=(1, 1, 1), location=(0, 0, 0), rotation=(0, 0, 0), segments=32,
                 axis="z", radius=0.05, radius_end=None, depth=0.1, corner=0.0, points=None, loop=None,
                 role="geo", target=None, operation="DIFFERENCE", material=None):
    geo, cutters = asset_collections(asset)
    obj_name = full_name(asset, name, role)
    if bpy.data.objects.get(obj_name):
        raise ValueError("%s already exists; pick another name or delete it first" % obj_name)
    mesh = build_primitive_mesh(obj_name, kind, list(size), segments, axis, radius, radius_end, depth, corner, points, loop or {})
    coll = cutters if role == "cutter" else geo
    obj = replace_object(obj_name, mesh, coll, location=location)
    obj.rotation_euler = Euler([math.radians(a) for a in rotation])
    bpy.context.view_layer.update()
    if material:
        assign(obj, bpy.data.materials[material])
    result = {"created": obj.name, "kind": kind}
    if role == "cutter":
        obj.display_type = "WIRE"
        obj.hide_render = True
        if target:
            host = resolve(asset, target)
            if not obj.data.materials and host.data.materials:
                obj.data.materials.append(host.data.materials[0])
            cut(host, obj, operation=operation)
            result["cuts"] = host.name
            result["target"] = stats(host)
    result.update(stats(obj))
    return result


def op_extrude(asset, object, faces, distance, direction=None):
    obj = resolve(asset, object)
    bm = open_bmesh(obj)
    selected = select_faces(obj, bm, faces)
    if direction:
        move = Vector(direction).normalized() * distance
    else:
        normal = Vector()
        for face in selected:
            normal += world_normal(obj, face.normal)
        move = normal.normalized() * distance
    out = bmesh.ops.extrude_face_region(bm, geom=selected)
    leftovers = [f for f in selected if f.is_valid]
    if leftovers:
        bmesh.ops.delete(bm, geom=leftovers, context="FACES_ONLY")
    verts = [g for g in out["geom"] if isinstance(g, bmesh.types.BMVert)]
    moved = set(verts)
    caps = [g for g in out["geom"] if isinstance(g, bmesh.types.BMFace) and all(v in moved for v in g.verts)]
    edit_world(obj, verts, lambda p: p + move)
    mark_last(bm, caps)
    commit(obj, bm)
    return dict(stats(obj), selected=len(selected), moved_by=[round(c, 5) for c in move])


def op_inset(asset, object, faces, thickness, depth=0.0, individual=False):
    obj = resolve(asset, object)
    bm = open_bmesh(obj)
    selected = select_faces(obj, bm, faces)
    marker = face_layer(bm, "sb_tmp")
    for face in bm.faces:
        face[marker] = 0
    for face in selected:
        face[marker] = 1
    count = len(selected)
    if individual:
        out = bmesh.ops.inset_individual(bm, faces=selected, thickness=thickness, depth=depth, use_even_offset=True)
    else:
        out = bmesh.ops.inset_region(bm, faces=selected, thickness=thickness, depth=depth, use_even_offset=True)
    rim = set(out["faces"])
    inner = [f for f in bm.faces if f[marker] and f not in rim]
    mark_last(bm, inner)
    rim_layer = face_layer(bm, TAG_PREFIX + "rim")
    for face in bm.faces:
        face[rim_layer] = 1 if face in rim else 0
    commit(obj, bm)
    return dict(stats(obj), selected=count, inner=len(inner), rim=len(rim))


def op_move(asset, object, faces, offset):
    obj = resolve(asset, object)
    bm = open_bmesh(obj)
    selected = select_faces(obj, bm, faces)
    shift = Vector(offset)
    edit_world(obj, face_verts(selected), lambda p: p + shift)
    mark_last(bm, selected)
    commit(obj, bm)
    return dict(stats(obj), selected=len(selected))


def _pivot(obj, verts, pivot):
    if isinstance(pivot, (list, tuple)):
        return Vector(pivot)
    if pivot == "origin":
        return obj.matrix_world.translation.copy()
    points = [obj.matrix_world @ v.co for v in verts]
    return sum(points, Vector()) / len(points)


def op_scale(asset, object, faces, factor, pivot="center"):
    obj = resolve(asset, object)
    bm = open_bmesh(obj)
    selected = select_faces(obj, bm, faces)
    verts = face_verts(selected)
    center = _pivot(obj, verts, pivot)
    f = Vector(factor if isinstance(factor, (list, tuple)) else (factor, factor, factor))
    edit_world(obj, verts, lambda p: center + Vector(((p - center).x * f.x, (p - center).y * f.y, (p - center).z * f.z)))
    mark_last(bm, selected)
    commit(obj, bm)
    return dict(stats(obj), selected=len(selected))


def op_rotate(asset, object, faces, angle, axis="x", pivot="center"):
    obj = resolve(asset, object)
    bm = open_bmesh(obj)
    selected = select_faces(obj, bm, faces)
    verts = face_verts(selected)
    center = _pivot(obj, verts, pivot)
    turn = Matrix.Rotation(math.radians(angle), 3, signed_axis(axis))
    edit_world(obj, verts, lambda p: center + turn @ (p - center))
    mark_last(bm, selected)
    commit(obj, bm)
    return dict(stats(obj), selected=len(selected))


def op_loop_cut(asset, object, axis, at):
    obj = resolve(asset, object)
    bm = open_bmesh(obj)
    inverse = obj.matrix_world.inverted()
    normal_local = (obj.matrix_world.to_3x3().transposed() @ AXIS_VECTORS[axis.lower()]).normalized()
    positions = at if isinstance(at, (list, tuple)) else [at]
    before = len(bm.verts)
    for value in positions:
        point = Vector((0, 0, 0))
        point["xyz".index(axis.lower())] = value
        local_point = inverse @ point
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=local_point, plane_no=normal_local, dist=1e-6)
    added = len(bm.verts) - before
    commit(obj, bm)
    if added == 0:
        raise SelectionError("loop cut at %s=%s crossed no geometry on %s" % (axis, positions, obj.name))
    return dict(stats(obj), new_verts=added)


def op_bevel_edges(asset, object, faces, width, segments=2, edges="boundary", parallel=None, min_angle=None, profile=0.5):
    obj = resolve(asset, object)
    bm = open_bmesh(obj)
    selected = select_faces(obj, bm, faces)
    chosen = filter_edges(obj, region_edges(selected, edges), parallel, min_angle)
    if not chosen:
        raise SelectionError("no edges left to bevel after filters on %s" % obj.name)
    bmesh.ops.bevel(bm, geom=chosen, offset=width, offset_type="OFFSET", segments=segments, profile=profile,
                    affect="EDGES", clamp_overlap=True)
    commit(obj, bm)
    return dict(stats(obj), edges=len(chosen))


def op_delete_faces(asset, object, faces):
    obj = resolve(asset, object)
    bm = open_bmesh(obj)
    selected = select_faces(obj, bm, faces)
    bmesh.ops.delete(bm, geom=selected, context="FACES")
    commit(obj, bm)
    return dict(stats(obj), deleted=len(selected))


def op_flip(asset, object, faces):
    obj = resolve(asset, object)
    bm = open_bmesh(obj)
    selected = select_faces(obj, bm, faces)
    bmesh.ops.reverse_faces(bm, faces=selected)
    commit(obj, bm)
    return dict(stats(obj), flipped=len(selected))


def op_tag(asset, object, faces, tag):
    obj = resolve(asset, object)
    bm = open_bmesh(obj, tags=(tag,))
    selected = select_faces(obj, bm, faces)
    layer = face_layer(bm, TAG_PREFIX + tag.lower())
    for face in selected:
        face[layer] = 1
    commit(obj, bm)
    return dict(stats(obj), tagged=len(selected), tag=tag)


def op_faces(asset, object, faces="all", limit=40):
    obj = resolve(asset, object)
    bm = open_bmesh(obj)
    selected = select_faces(obj, bm, faces)
    rows = []
    for face in selected[:limit]:
        center = obj.matrix_world @ face.calc_center_median()
        normal = world_normal(obj, face.normal)
        rows.append({"index": face.index, "center": [round(c, 4) for c in center], "normal": [round(c, 3) for c in normal],
                     "area": round(face.calc_area() * obj.matrix_world.to_scale().x ** 2, 6), "verts": len(face.verts)})
    count = len(selected)
    bm.free()
    return {"object": obj.name, "matched": count, "faces": rows}


def op_material(asset, name, color, metallic=0.0, roughness=0.5, alpha=1.0, emission=None, emission_strength=1.0):
    mat = material(full_material_name(asset, name), tuple(color), metallic=metallic, roughness=roughness, alpha=alpha,
                   emission=tuple(emission) if emission else None, emission_strength=emission_strength)
    return {"material": mat.name}


def full_material_name(asset, name):
    return name if name.startswith("MAT_") else "MAT_%s_%s" % (asset, name)


def op_assign(asset, object, material, faces=None):
    obj = resolve(asset, object)
    mat = bpy.data.materials[full_material_name(asset, material)]
    if faces is None:
        assign(obj, mat)
        return dict(stats(obj), material=mat.name)
    if mat.name not in [m.name for m in obj.data.materials if m]:
        obj.data.materials.append(mat)
    index = [m.name if m else None for m in obj.data.materials].index(mat.name)
    bm = open_bmesh(obj)
    selected = select_faces(obj, bm, faces)
    for face in selected:
        face.material_index = index
    commit(obj, bm)
    return dict(stats(obj), material=mat.name, faces=len(selected))


def op_cut(asset, object, cutter, operation="DIFFERENCE"):
    host = resolve(asset, object)
    tool = resolve(asset, cutter)
    name = "Cut_" + tool.name
    if name in host.modifiers:
        host.modifiers.remove(host.modifiers[name])
    cut(host, tool, operation=operation)
    return dict(stats(host), cutter=tool.name)


def op_finish(asset, object, width=0.002, segments=3, angle=30.0, only_base_edges=False, mode="bevel", reason=None):
    obj = resolve(asset, object)
    if mode == "none":
        for name in ("Bevel", "WeightedNormal"):
            if name in obj.modifiers:
                obj.modifiers.remove(obj.modifiers[name])
        obj["sb_finish"] = "none: " + (reason or "no reason given")
        for polygon in obj.data.polygons:
            polygon.use_smooth = True
        return dict(stats(obj), finish="none")
    edge_finish(obj, width, segments=segments, angle=angle, only_base_edges=only_base_edges)
    keep_finish_last(obj)
    if "sb_finish" in obj:
        del obj["sb_finish"]
    return dict(stats(obj), finish="bevel")


def op_modifier(asset, object, kind, settings=None):
    obj = resolve(asset, object)
    kind = kind.upper()
    mod = obj.modifiers.new(kind.title(), kind)
    for key, value in (settings or {}).items():
        if key.endswith("_object") or key == "object":
            value = resolve(asset, value)
        setattr(mod, key, value)
    keep_finish_last(obj)
    return dict(stats(obj), modifier=mod.name)


def op_transform(asset, object, location=None, rotation=None, scale=None, apply_scale=True):
    obj = resolve(asset, object)
    if location is not None:
        obj.location = location
    if rotation is not None:
        obj.rotation_euler = Euler([math.radians(a) for a in rotation])
    if scale is not None:
        obj.scale = scale
    bpy.context.view_layer.update()
    if scale is not None and apply_scale:
        factors = obj.scale.copy()
        obj.data.transform(Matrix.Diagonal((*factors, 1.0)))
        obj.scale = (1, 1, 1)
        bpy.context.view_layer.update()
    return stats(obj)


def op_origin(asset, object, point):
    obj = resolve(asset, object)
    set_origin(obj, point)
    return dict(stats(obj), origin=[round(c, 5) for c in obj.matrix_world.translation])


def op_parent(asset, object, parent):
    child = resolve(asset, object)
    host = resolve(asset, parent)
    parent_keep(child, host)
    return {"child": child.name, "parent": host.name}


def op_duplicate(asset, object, name, offset=(0, 0, 0), mirror_x=False):
    source = resolve(asset, object)
    role = "cutter" if source.name.startswith("CUT_") else "geo"
    obj_name = full_name(asset, name, role)
    if bpy.data.objects.get(obj_name):
        raise ValueError("%s already exists" % obj_name)
    copy = source.copy()
    copy.data = source.data.copy()
    copy.name = obj_name
    copy.data.name = obj_name
    for coll in source.users_collection:
        coll.objects.link(copy)
    copy.location = source.location + Vector(offset)
    bpy.context.view_layer.update()
    if mirror_x:
        copy.data.transform(Matrix.Diagonal((-1, 1, 1, 1)))
        copy.location.x = -copy.location.x
        bm = open_bmesh(copy)
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))
        commit(copy, bm)
    return stats(copy)


def op_delete(asset, object):
    obj = resolve(asset, object)
    name = obj.name
    for host in bpy.data.objects:
        for mod in list(getattr(host, "modifiers", [])):
            if getattr(mod, "object", None) == obj:
                host.modifiers.remove(mod)
    bpy.data.objects.remove(obj, do_unlink=True)
    return {"deleted": name}


def op_shading(asset, object, smooth=True, cast_shadow=True):
    obj = resolve(asset, object)
    for polygon in obj.data.polygons:
        polygon.use_smooth = smooth
    obj.visible_shadow = cast_shadow
    return dict(stats(obj), smooth=smooth, cast_shadow=cast_shadow)


def op_motion(asset, object, axis="x", angle=90.0):
    obj = resolve(asset, object)
    obj["sb_motion"] = {"axis": axis.lower(), "angle": angle}
    rest = obj.rotation_euler.copy()
    closed = stats(obj)["bounds"]
    index = "xyz".index(axis.lower())
    obj.rotation_euler[index] = rest[index] + math.radians(angle)
    bpy.context.view_layer.update()
    opened = {o.name: stats(o)["bounds"] for o in [obj] + list(obj.children_recursive) if o.type == "MESH" and not o.name.startswith("CUT_")}
    obj.rotation_euler = rest
    bpy.context.view_layer.update()
    lowest = min(b[0][2] for b in opened.values())
    return {"object": obj.name, "closed": closed, "open": opened, "lowest_open_z": lowest, "restored": stats(obj)["bounds"] == closed}


def op_info(asset, object=None):
    if object:
        return stats(resolve(asset, object))
    geo, cutters = asset_collections(asset)
    return {"geo": [stats(o) for o in geo.objects if o.type == "MESH"],
            "cutters": [o.name for o in cutters.objects],
            "materials": sorted(m.name for m in bpy.data.materials if m.name.startswith("MAT_%s_" % asset))}


def op_reference(asset, height=1.75, envelope=None):
    ref = collection("REF_%s" % asset)
    created = []
    body = build_primitive_mesh("REF_%s_HumanBody" % asset, "cylinder", (1, 1, 1), 24, "z", 0.2, None, height * 0.86, 0, None, {})
    human = replace_object("REF_%s_HumanBody" % asset, body, ref, location=(-0.9, 0, height * 0.43))
    head = build_primitive_mesh("REF_%s_HumanHead" % asset, "sphere", (1, 1, 1), 24, "z", height * 0.075, None, 0, 0, None, {})
    replace_object("REF_%s_HumanHead" % asset, head, ref, location=(-0.9, 0, height * 0.925))
    created += [human.name, "REF_%s_HumanHead" % asset]
    if envelope:
        box = build_primitive_mesh("REF_%s_Envelope" % asset, "cube", envelope, 0, "z", 0, None, 0, 0, None, {})
        env = replace_object("REF_%s_Envelope" % asset, box, ref, location=(0, 0, envelope[2] / 2))
        env.display_type = "WIRE"
        created.append(env.name)
    for name in created:
        bpy.data.objects[name].hide_render = True
    return {"created": created}


def op_setup(asset, blend_path, fresh=False):
    import os
    current = bpy.data.filepath
    if os.path.abspath(current or "") == os.path.abspath(blend_path):
        opened = "already open"
    elif os.path.exists(blend_path):
        if bpy.data.is_dirty and current:
            raise RuntimeError("the open scene %s has unsaved changes; save it before switching" % current)
        bpy.ops.wm.open_mainfile(filepath=blend_path)
        opened = "opened"
    else:
        if bpy.data.is_dirty and (current or len(bpy.data.objects) > 3) and not fresh:
            raise RuntimeError("the open scene has unsaved changes; save it or pass fresh=true to start an empty scene")
        bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
        os.makedirs(os.path.dirname(blend_path), exist_ok=True)
        opened = "created"
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.length_unit = "CENTIMETERS"
    scene.unit_settings.scale_length = 1.0
    asset_collections(asset)
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    return {"blend": bpy.data.filepath, "state": opened}


def op_purge(asset):
    import os
    before = {i.name: bpy.path.abspath(i.filepath) for i in bpy.data.images if i.filepath}
    materials = [m.name for m in bpy.data.materials if m.users == 0]
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=False, do_recursive=True)
    removed = [name for name in before if bpy.data.images.get(name) is None]
    deleted_files = []
    textures = os.path.join(os.path.dirname(bpy.data.filepath), "Textures")
    for name in removed:
        path = before[name]
        if name.startswith("T_%s_" % asset) and os.path.dirname(os.path.abspath(path)) == os.path.abspath(textures) and os.path.exists(path):
            os.remove(path)
            deleted_files.append(path)
    return {"materials": materials, "images": removed, "deleted_files": deleted_files}


def op_save(asset):
    bpy.ops.wm.save_mainfile()
    return {"saved": bpy.data.filepath}


def run_custom(code):
    scope = dict(globals())
    exec(compile(code, "sblendid_custom", "exec"), scope)
    return scope.get("result")


OPS = {name[3:]: fn for name, fn in list(globals().items()) if name.startswith("op_") and callable(fn)}


def run_op(name, args):
    if name not in OPS:
        raise KeyError("unknown op %r; known: %s" % (name, ", ".join(sorted(OPS))))
    result = OPS[name](**args)
    bpy.context.view_layer.update()
    return result

import math
import re
from collections import defaultdict

import bmesh
import bpy
from mathutils import Vector

DEFAULT_NAME = re.compile(r"^(Cube|Cylinder|Plane|Sphere|Cone|Torus|Mesh|Object)(\.\d+)?$")


def geo_objects(asset):
    coll = bpy.data.collections.get("COL_%s_Geo" % asset)
    if coll is None:
        return []
    return [o for o in coll.all_objects if o.type == "MESH"]


def evaluated_mesh(obj):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    return evaluated, evaluated.to_mesh()


def check_naming(asset):
    bad = []
    for obj in geo_objects(asset):
        if not obj.name.startswith("SM_") or DEFAULT_NAME.match(obj.name):
            bad.append(obj.name)
    cutters = bpy.data.collections.get("COL_%s_Cutters" % asset)
    for obj in (cutters.all_objects if cutters else []):
        if not obj.name.startswith("CUT_"):
            bad.append(obj.name)
    return {"ok": not bad, "bad_names": bad}


def _plane_key(normal, distance):
    return (round(normal.x, 3), round(normal.y, 3), round(normal.z, 3), round(distance, 4))


def _basis(normal):
    helper = Vector((1, 0, 0)) if abs(normal.x) < 0.9 else Vector((0, 1, 0))
    u = normal.cross(helper).normalized()
    return u, normal.cross(u).normalized()


def _inside(point, tri):
    (ax, ay), (bx, by), (cx, cy) = tri
    px, py = point
    d1 = (px - bx) * (ay - by) - (ax - bx) * (py - by)
    d2 = (px - cx) * (by - cy) - (bx - cx) * (py - cy)
    d3 = (px - ax) * (cy - ay) - (cx - ax) * (py - ay)
    negative = d1 < -1e-12 or d2 < -1e-12 or d3 < -1e-12
    positive = d1 > 1e-12 or d2 > 1e-12 or d3 > 1e-12
    return not (negative and positive)


def _samples(tri):
    cx = sum(p[0] for p in tri) / 3
    cy = sum(p[1] for p in tri) / 3
    return [(cx, cy)] + [(cx + (p[0] - cx) * 0.8, cy + (p[1] - cy) * 0.8) for p in tri]


def _area(tri):
    (ax, ay), (bx, by), (cx, cy) = tri
    return abs((bx - ax) * (cy - ay) - (cx - ax) * (by - ay)) / 2


def check_overlap(asset, min_area=1e-6):
    buckets = defaultdict(list)
    for obj in geo_objects(asset):
        evaluated, mesh = evaluated_mesh(obj)
        mesh.calc_loop_triangles()
        matrix = obj.matrix_world
        normal_matrix = matrix.to_3x3().inverted().transposed()
        for tri in mesh.loop_triangles:
            normal = (normal_matrix @ tri.normal).normalized()
            points = [matrix @ mesh.vertices[i].co for i in tri.vertices]
            center = sum(points, Vector()) / 3
            buckets[_plane_key(normal, normal.dot(center))].append((obj.name, normal, points))
        evaluated.to_mesh_clear()
    pairs = defaultdict(float)
    where = {}
    for key, tris in buckets.items():
        if len({t[0] for t in tris}) < 2:
            continue
        u, v = _basis(tris[0][1])
        flat = []
        for name, _, points in tris:
            tri2d = [(p.dot(u), p.dot(v)) for p in points]
            if _area(tri2d) <= 1e-12:
                continue
            xs = [p[0] for p in tri2d]
            ys = [p[1] for p in tri2d]
            flat.append((name, tri2d, (min(xs), max(xs), min(ys), max(ys))))
        for i in range(len(flat)):
            a_name, a_tri, a_box = flat[i]
            for j in range(i + 1, len(flat)):
                b_name, b_tri, b_box = flat[j]
                if a_name == b_name:
                    continue
                if min(a_box[1], b_box[1]) <= max(a_box[0], b_box[0]) or min(a_box[3], b_box[3]) <= max(a_box[2], b_box[2]):
                    continue
                if any(_inside(p, b_tri) for p in _samples(a_tri)) or any(_inside(p, a_tri) for p in _samples(b_tri)):
                    area = min(_area(a_tri), _area(b_tri))
                    if area <= min_area:
                        continue
                    pair = tuple(sorted((a_name, b_name)))
                    pairs[pair] += area
                    if pair not in where or area > where[pair]["area_m2"]:
                        where[pair] = {"normal": list(key[:3]), "plane_distance": key[3], "area_m2": round(area, 6)}
    found = [{"objects": list(k), "approx_area_m2": round(v, 6), "largest": where[k]} for k, v in sorted(pairs.items())]
    return {"ok": not found, "z_fighting": found}


def check_finish(asset):
    missing = []
    exempt = {}
    for obj in geo_objects(asset):
        if "sb_finish" in obj:
            exempt[obj.name] = str(obj["sb_finish"])
            continue
        names = [m.type for m in obj.modifiers]
        if len(names) < 2 or names[-2:] != ["BEVEL", "WEIGHTED_NORMAL"]:
            missing.append(obj.name)
    return {"ok": not missing, "missing_finish": missing, "exempt": exempt}


def check_manifold(asset):
    open_parts = {}
    for obj in geo_objects(asset):
        if obj.get("sb_open"):
            continue
        evaluated, mesh = evaluated_mesh(obj)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bad = sum(1 for e in bm.edges if not e.is_manifold)
        bm.free()
        evaluated.to_mesh_clear()
        if bad:
            open_parts[obj.name] = bad
    return {"ok": not open_parts, "non_manifold_edges": open_parts}


def check_loose(asset):
    loose = {}
    for obj in geo_objects(asset):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        verts = sum(1 for v in bm.verts if not v.link_edges)
        edges = sum(1 for e in bm.edges if not e.link_faces)
        bm.free()
        if verts or edges:
            loose[obj.name] = {"verts": verts, "edges": edges}
    return {"ok": not loose, "loose": loose}


def check_normals(asset):
    flipped = []
    for obj in geo_objects(asset):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        if all(e.is_manifold for e in bm.edges) and bm.faces:
            if bm.calc_volume(signed=True) < 0:
                flipped.append(obj.name)
        bm.free()
    return {"ok": not flipped, "inside_out": flipped}


def check_tri_limit(asset, limit=20000):
    over = {}
    for obj in geo_objects(asset):
        evaluated, mesh = evaluated_mesh(obj)
        mesh.calc_loop_triangles()
        count = len(mesh.loop_triangles)
        evaluated.to_mesh_clear()
        if count > limit:
            over[obj.name] = count
    return {"ok": not over, "over_limit": over, "limit": limit}


def _textured(mat):
    return bool(mat and mat.use_nodes and any(n.type == "TEX_IMAGE" and n.image for n in mat.node_tree.nodes))


def check_materials(asset):
    missing = []
    for obj in geo_objects(asset):
        slots = [m for m in obj.data.materials]
        if not slots or any(m is None for m in slots):
            missing.append(obj.name)
    return {"ok": not missing, "missing_material": missing}


def check_uv(asset):
    missing = []
    for obj in geo_objects(asset):
        if any(_textured(m) for m in obj.data.materials) and not obj.data.uv_layers:
            missing.append(obj.name)
    return {"ok": not missing, "textured_without_uv": missing}


def check_motion(asset):
    report = {}
    problems = []
    for obj in geo_objects(asset):
        motion = obj.get("sb_motion")
        if not motion:
            continue
        axis = "xyz".index(str(motion["axis"]))
        rest = obj.rotation_euler.copy()
        obj.rotation_euler[axis] = rest[axis] + math.radians(float(motion["angle"]))
        bpy.context.view_layer.update()
        lowest = None
        for part in [obj] + [c for c in obj.children_recursive if c.type == "MESH" and not c.name.startswith("CUT_")]:
            evaluated, mesh = evaluated_mesh(part)
            zs = [(part.matrix_world @ v.co).z for v in mesh.vertices]
            evaluated.to_mesh_clear()
            if zs:
                lowest = min(zs) if lowest is None else min(lowest, min(zs))
        obj.rotation_euler = rest
        bpy.context.view_layer.update()
        report[obj.name] = {"lowest_open_z": round(lowest, 4) if lowest is not None else None}
        if lowest is not None and lowest < -1e-4:
            problems.append(obj.name)
    return {"ok": not problems, "moving_parts": report, "below_floor": problems}


def metrics(asset):
    parts = geo_objects(asset)
    tris = 0
    area = 0.0
    textured = set()
    materials = set()
    finished = 0
    per_part = {}
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    for obj in parts:
        evaluated, mesh = evaluated_mesh(obj)
        mesh.calc_loop_triangles()
        count = len(mesh.loop_triangles)
        tris += count
        per_part[obj.name] = count
        matrix = obj.matrix_world
        for polygon in mesh.polygons:
            area += polygon.area * abs(matrix.to_3x3().determinant()) ** (2.0 / 3.0)
        for v in mesh.vertices:
            p = matrix @ v.co
            lo = Vector((min(lo.x, p.x), min(lo.y, p.y), min(lo.z, p.z)))
            hi = Vector((max(hi.x, p.x), max(hi.y, p.y), max(hi.z, p.z)))
        evaluated.to_mesh_clear()
        for mat in obj.data.materials:
            if mat:
                materials.add(mat.name)
                if _textured(mat):
                    textured.add(mat.name)
        if [m.type for m in obj.modifiers][-2:] == ["BEVEL", "WEIGHTED_NORMAL"]:
            finished += 1
    size = [round(hi[i] - lo[i], 4) for i in range(3)] if parts else [0, 0, 0]
    return {"parts": len(parts), "triangles": tris, "surface_m2": round(area, 4),
            "triangles_per_m2": round(tris / area) if area else 0, "materials": len(materials),
            "textured_materials": len(textured), "edge_finished_parts": finished, "size_m": size,
            "largest_part": max(per_part.items(), key=lambda kv: kv[1]) if per_part else None}


CHECKS = {"naming": check_naming, "overlap": check_overlap, "finish": check_finish, "manifold": check_manifold,
          "loose": check_loose, "normals": check_normals, "tri_limit": check_tri_limit,
          "materials": check_materials, "uv": check_uv, "motion": check_motion}


def run_checks(asset, names, tri_limit=20000):
    out = {}
    for name in names:
        fn = CHECKS[name]
        out[name] = fn(asset, tri_limit) if name == "tri_limit" else fn(asset)
    return {"checks": out, "metrics": metrics(asset)}

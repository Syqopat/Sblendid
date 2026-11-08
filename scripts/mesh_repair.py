import bmesh
import bpy


def boundary_loops(bm):
    bm.edges.index_update()
    seen = set()
    loops = []
    for edge in bm.edges:
        if not edge.is_boundary or edge.index in seen:
            continue
        stack = [edge]
        component = []
        while stack:
            current = stack.pop()
            if current.index in seen:
                continue
            seen.add(current.index)
            component.append(current)
            for vert in current.verts:
                for other in vert.link_edges:
                    if other.is_boundary and other.index not in seen:
                        stack.append(other)
        loops.append(component)
    return loops


def inspect(obj, merge_distance=1e-5):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    raw_boundary = sum(1 for e in bm.edges if e.is_boundary)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge_distance)
    loops = boundary_loops(bm)
    holes = []
    for component in loops:
        points = [v.co for e in component for v in e.verts]
        lo = [min(p[i] for p in points) for i in range(3)]
        hi = [max(p[i] for p in points) for i in range(3)]
        holes.append({"edges": len(component), "center": [round((lo[i] + hi[i]) / 2, 4) for i in range(3)],
                      "span": [round(hi[i] - lo[i], 4) for i in range(3)]})
    report = {"vertices": len(bm.verts), "faces": len(bm.faces), "raw_boundary_edges": raw_boundary,
              "boundary_edges_after_merge": sum(1 for e in bm.edges if e.is_boundary),
              "non_manifold_edges": sum(1 for e in bm.edges if not e.is_manifold and not e.is_boundary),
              "holes": sorted(holes, key=lambda h: -h["edges"])}
    bm.free()
    return report


def _fill_component(bm, component, uv):
    edge_uv = {}
    if uv is not None:
        for edge in component:
            for loop in edge.link_faces[0].loops:
                edge_uv.setdefault(loop.vert, loop[uv].uv.copy())
    faces = bmesh.ops.holes_fill(bm, edges=component, sides=0)["faces"]
    if not faces:
        faces = bmesh.ops.contextual_create(bm, geom=component)["faces"]
    faces = bmesh.ops.triangulate(bm, faces=faces, quad_method="BEAUTY", ngon_method="BEAUTY")["faces"]
    if uv is not None:
        for face in faces:
            known = [edge_uv[loop.vert] for loop in face.loops if loop.vert in edge_uv]
            if known:
                for loop in face.loops:
                    loop[uv].uv = known[0]
    return len(faces)


def repair(obj, merge_distance=1e-5, max_passes=4, clear_custom_normals=True, smooth=True):
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv = bm.loops.layers.uv.active
    before_vertices = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge_distance)
    normals_before = [f.normal.copy() for f in bm.faces]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    flipped = sum(1 for before, face in zip(normals_before, bm.faces) if before.dot(face.normal) < 0)
    holes = 0
    filled = 0
    for _ in range(max_passes):
        loops = boundary_loops(bm)
        if not loops:
            break
        holes += len(loops)
        for component in loops:
            filled += _fill_component(bm, component, uv)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    remaining = sum(1 for e in bm.edges if e.is_boundary)
    merged = before_vertices - len(bm.verts)
    bm.to_mesh(mesh)
    bm.free()
    if clear_custom_normals and mesh.has_custom_normals:
        with bpy.context.temp_override(object=obj, active_object=obj):
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
    if smooth:
        for polygon in mesh.polygons:
            polygon.use_smooth = True
    mesh.update()
    return {"merged_vertices": merged, "flipped_faces": flipped, "holes": holes,
            "filled_triangles": filled, "remaining_boundary_edges": remaining}


def remove_small_islands(obj, max_vertices, merge_distance=1e-5):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=merge_distance)
    bm.verts.index_update()
    seen = set()
    doomed = []
    for start in list(bm.verts):
        if start.index in seen:
            continue
        stack = [start]
        island = []
        while stack:
            vert = stack.pop()
            if vert.index in seen:
                continue
            seen.add(vert.index)
            island.append(vert)
            for edge in vert.link_edges:
                other = edge.other_vert(vert)
                if other.index not in seen:
                    stack.append(other)
        if len(island) <= max_vertices:
            doomed.extend(island)
    removed = len(doomed)
    if doomed:
        bmesh.ops.delete(bm, geom=doomed, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return {"removed_vertices": removed}

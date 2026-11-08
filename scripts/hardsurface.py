import math

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

AXES = {"X": (1, 2, 0), "Y": (0, 2, 1), "Z": (0, 1, 2)}


def find_layer_collection(layer_collection, name):
    if layer_collection.name == name:
        return layer_collection
    for child in layer_collection.children:
        found = find_layer_collection(child, name)
        if found:
            return found
    return None


def collection(name, parent=None, hidden=None):
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(coll)
    if hidden is not None:
        layer = find_layer_collection(bpy.context.view_layer.layer_collection, name)
        if layer:
            layer.hide_viewport = hidden
    return coll


def replace_object(name, mesh, coll, location=(0, 0, 0)):
    old = bpy.data.objects.get(name)
    if old:
        bpy.data.objects.remove(old, do_unlink=True)
    mesh.name = name
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    coll.objects.link(obj)
    return obj


def _finish(bm, name):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def box_mesh(name, lo, hi, origin=(0, 0, 0)):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        vert.co = Vector(tuple((lo[i] if vert.co[i] < 0 else hi[i]) - origin[i] for i in range(3)))
    return _finish(bm, name)


def rounded_rect_points(width, height, radius, segments=6):
    radius = max(0.0, min(radius, width / 2 - 1e-6, height / 2 - 1e-6))
    corners = ((width / 2 - radius, height / 2 - radius, 0), (-width / 2 + radius, height / 2 - radius, 90),
               (-width / 2 + radius, -height / 2 + radius, 180), (width / 2 - radius, -height / 2 + radius, 270))
    points = []
    for cu, cv, start in corners:
        for step in range(segments + 1):
            angle = math.radians(start + 90 * step / segments)
            points.append((cu + radius * math.cos(angle), cv + radius * math.sin(angle)))
    return points


def rounded_prism(name, axis, center, size, radius, span, segments=6, origin=(0, 0, 0)):
    u_index, v_index, w_index = AXES[axis]
    bm = bmesh.new()
    rings = []
    for w in span:
        ring = []
        for u, v in rounded_rect_points(size[0], size[1], radius, segments):
            co = [0.0, 0.0, 0.0]
            co[u_index] = center[0] + u - origin[u_index]
            co[v_index] = center[1] + v - origin[v_index]
            co[w_index] = w - origin[w_index]
            ring.append(bm.verts.new(co))
        rings.append(ring)
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[1])))
    count = len(rings[0])
    for i in range(count):
        j = (i + 1) % count
        bm.faces.new((rings[0][i], rings[1][i], rings[1][j], rings[0][j]))
    return _finish(bm, name)


def cylinder_mesh(name, radius, depth, axis, center, segments=24, radius_end=None, origin=(0, 0, 0)):
    bm = bmesh.new()
    rotation = {"X": Matrix.Rotation(math.radians(90), 4, "Y"), "Y": Matrix.Rotation(math.radians(-90), 4, "X"), "Z": Matrix.Identity(4)}[axis]
    placement = Matrix.Translation(Vector(center) - Vector(origin)) @ rotation
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=radius,
                          radius2=radius if radius_end is None else radius_end, depth=depth, matrix=placement)
    return _finish(bm, name)


def rod(bm, p0, p1, radius, segments=16):
    p0, p1 = Vector(p0), Vector(p1)
    axis = p1 - p0
    rotation = Vector((0, 0, 1)).rotation_difference(axis.normalized()).to_matrix().to_4x4()
    placement = Matrix.Translation((p0 + p1) / 2) @ rotation
    return bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=radius, radius2=radius,
                                 depth=axis.length, matrix=placement)["verts"]


def tube_loop(bm, center, u, v, width, height, corner, radius, corner_segments=12, profile=16):
    center, u, v = Vector(center), Vector(u), Vector(v)
    normal = u.cross(v)
    path = [center + u * a + v * b for a, b in rounded_rect_points(width, height, corner, corner_segments)]
    count = len(path)
    rings = []
    for i, point in enumerate(path):
        tangent = (path[(i + 1) % count] - path[i - 1]).normalized()
        out = tangent.cross(normal).normalized()
        rings.append([bm.verts.new(point + (out * math.cos(a) + normal * math.sin(a)) * radius)
                      for a in (2 * math.pi * k / profile for k in range(profile))])
    for i in range(count):
        ring, following = rings[i], rings[(i + 1) % count]
        for k in range(profile):
            bm.faces.new((ring[k], ring[(k + 1) % profile], following[(k + 1) % profile], following[k]))


def bmesh_to_mesh(bm, name, smooth=True):
    for face in bm.faces:
        face.smooth = smooth
    return _finish(bm, name)


def swap_mesh(obj, mesh, offset=None):
    old = obj.data
    materials = list(old.materials)
    if offset is not None:
        mesh.transform(Matrix.Translation(-Vector(offset)))
    obj.data = mesh
    mesh.materials.clear()
    for mat in materials:
        mesh.materials.append(mat)
    if old.users == 0:
        bpy.data.meshes.remove(old)
    mesh.name = obj.name
    return obj


def join_meshes(name, meshes):
    bm = bmesh.new()
    for mesh in meshes:
        bm.from_mesh(mesh)
        bpy.data.meshes.remove(mesh)
    return _finish(bm, name)


def material(name, color, metallic=0.0, roughness=0.5, alpha=1.0, emission=None, emission_strength=1.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*color, alpha)
    mat.metallic = metallic
    mat.roughness = roughness
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Alpha"].default_value = alpha
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    mat.surface_render_method = "BLENDED" if alpha < 1.0 else "DITHERED"
    return mat


def assign(obj, *materials):
    obj.data.materials.clear()
    for mat in materials:
        obj.data.materials.append(mat)


def cut(target, cutter, operation="DIFFERENCE", transfer_materials=True, hide=True):
    modifier = target.modifiers.new("Cut_" + cutter.name, "BOOLEAN")
    modifier.object = cutter
    modifier.operation = operation
    modifier.solver = "EXACT"
    if transfer_materials:
        modifier.material_mode = "TRANSFER"
    if hide:
        cutter.display_type = "WIRE"
        cutter.hide_render = True
    keep_finish_last(target)
    return modifier


def mark_bevel_edges(obj, angle=30.0):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    layer = bm.edges.layers.float.get("bevel_weight_edge") or bm.edges.layers.float.new("bevel_weight_edge")
    marked = 0
    for edge in bm.edges:
        sharp = edge.is_manifold and edge.calc_face_angle() > math.radians(angle)
        edge[layer] = 1.0 if sharp else 0.0
        marked += sharp
    bm.to_mesh(obj.data)
    bm.free()
    return marked


def edge_finish(obj, width, segments=2, angle=30.0, harden=True, only_base_edges=False):
    for name in ("Bevel", "WeightedNormal"):
        if name in obj.modifiers:
            obj.modifiers.remove(obj.modifiers[name])
    bevel = obj.modifiers.new("Bevel", "BEVEL")
    bevel.width = width
    bevel.segments = segments
    if only_base_edges:
        mark_bevel_edges(obj, angle)
        bevel.limit_method = "WEIGHT"
    else:
        bevel.limit_method = "ANGLE"
    bevel.angle_limit = math.radians(angle)
    bevel.harden_normals = harden
    bevel.use_clamp_overlap = True
    weighted = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    weighted.keep_sharp = True
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return bevel


def keep_finish_last(obj):
    order = [m.name for m in obj.modifiers]
    for name in ("Bevel", "WeightedNormal"):
        if name in order:
            with bpy.context.temp_override(object=obj):
                bpy.ops.object.modifier_move_to_index(modifier=name, index=len(obj.modifiers) - 1)


def set_origin(obj, point):
    bpy.context.view_layer.update()
    point = Vector(point)
    shift = obj.matrix_world.inverted() @ point
    obj.data.transform(Matrix.Translation(-shift))
    for child in obj.children:
        child.matrix_parent_inverse = Matrix.Translation(-shift) @ child.matrix_parent_inverse
    obj.matrix_world = obj.matrix_world @ Matrix.Translation(shift)
    bpy.context.view_layer.update()


def parent_keep(child, parent):
    bpy.context.view_layer.update()
    world = child.matrix_world.copy()
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    child.matrix_world = world
    bpy.context.view_layer.update()


def tilted_frame(position, tilt_degrees, axis="X"):
    return Matrix.Translation(Vector(position)) @ Matrix.Rotation(math.radians(tilt_degrees), 4, axis)


def evaluated_triangles(objects):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    total = 0
    for obj in objects:
        if obj.type != "MESH":
            continue
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        mesh.calc_loop_triangles()
        total += len(mesh.loop_triangles)
        evaluated.to_mesh_clear()
    return total


def world_bounds(obj, evaluated=True):
    if evaluated:
        depsgraph = bpy.context.evaluated_depsgraph_get()
        source = obj.evaluated_get(depsgraph)
        mesh = source.to_mesh()
    else:
        source = obj
        mesh = obj.data
    points = [obj.matrix_world @ v.co for v in mesh.vertices]
    if evaluated:
        source.to_mesh_clear()
    lo = Vector(tuple(min(p[i] for p in points) for i in range(3)))
    hi = Vector(tuple(max(p[i] for p in points) for i in range(3)))
    return lo, hi


def view_3d_area():
    window = bpy.context.window_manager.windows[0]
    area = next(a for a in window.screen.areas if a.type == "VIEW_3D")
    return window, area


def set_shading(mode="MATERIAL", studio_light="city.exr", intensity=1.0, cavity=True):
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type != "VIEW_3D":
                continue
            shading = area.spaces.active.shading
            shading.type = mode
            if mode == "MATERIAL":
                shading.use_scene_world = False
                shading.studio_light = studio_light
                shading.studiolight_intensity = intensity
            if mode == "SOLID":
                shading.color_type = "MATERIAL"
                shading.show_cavity = cavity


def set_view(yaw, pitch, distance, target):
    _, area = view_3d_area()
    region = area.spaces.active.region_3d
    region.view_perspective = "PERSP"
    region.view_location = Vector(target)
    region.view_rotation = Euler((math.radians(pitch), 0.0, math.radians(yaw)), "XYZ").to_quaternion()
    region.view_distance = distance


def shaders_compiling():
    try:
        return bpy.app.is_job_running("SHADER_COMPILATION")
    except (TypeError, ValueError):
        return False


def screenshot(path, view=None, settle=64):
    window, area = view_3d_area()
    if view:
        set_view(*view)
    area.tag_redraw()
    bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=max(1, settle))
    with bpy.context.temp_override(window=window, area=area):
        bpy.ops.screen.screenshot_area(filepath=path)
    return {"path": path, "shaders_compiling": shaders_compiling()}

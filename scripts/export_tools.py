import math

import bpy
from mathutils import Matrix

STUDS_PER_METRE = 3.45
ROBLOX_TRIANGLE_LIMIT = 20000
TURNS_TO_GLTF_FORWARD = {"+Y": 0.0, "-X": -90.0, "-Y": 180.0, "+X": 90.0}


def _parent_first(objects):
    chosen = set(objects)
    ordered = []

    def visit(obj):
        if obj in ordered:
            return
        if obj.parent in chosen:
            visit(obj.parent)
        ordered.append(obj)

    for obj in objects:
        visit(obj)
    return ordered


def bake_rotation(objects):
    ordered = _parent_first(objects)
    bpy.context.view_layer.update()
    worlds = {obj: obj.matrix_world.copy() for obj in ordered}
    for obj in ordered:
        world = worlds[obj]
        rotation = world.to_3x3().normalized().to_4x4()
        if obj.type in {"MESH", "ARMATURE"} and obj.data.users == 1:
            obj.data.transform(rotation)
        obj.matrix_world = Matrix.Translation(world.translation)
        bpy.context.view_layer.update()


def modifier_helpers(objects):
    found = []
    for obj in objects:
        for modifier in getattr(obj, "modifiers", []):
            for attr in ("object", "mirror_object", "offset_object"):
                helper = getattr(modifier, attr, None)
                if helper is not None and helper not in objects and helper not in found:
                    found.append(helper)
            if modifier.type == "BOOLEAN" and modifier.operand_type == "COLLECTION" and modifier.collection:
                for helper in modifier.collection.all_objects:
                    if helper not in objects and helper not in found:
                        found.append(helper)
    return found


def turn_to_gltf_forward(objects, modelled_front="-Y", bake=True):
    angle = TURNS_TO_GLTF_FORWARD[modelled_front]
    turn = Matrix.Rotation(math.radians(angle), 4, "Z")
    objects = list(objects)
    objects += modifier_helpers(objects)
    roots = [obj for obj in objects if obj.parent not in set(objects)]
    for obj in roots:
        obj.matrix_world = turn @ obj.matrix_world
    bpy.context.view_layer.update()
    if bake:
        bake_rotation(objects)
    return angle


def export_gltf(path, objects=None, animations=False):
    if objects is not None:
        bpy.ops.object.select_all(action="DESELECT")
        for obj in objects:
            obj.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        use_selection=objects is not None,
        export_apply=True,
        export_animations=animations,
        export_animation_mode="ACTIONS",
        export_force_sampling=animations,
        export_skins=True,
        export_influence_nb=4,
    )
    return path


def evaluated_stats(obj):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    mesh.calc_loop_triangles()
    count = len(mesh.loop_triangles)
    used = {mesh.materials[p.material_index].name for p in mesh.polygons
            if p.material_index < len(mesh.materials) and mesh.materials[p.material_index]}
    evaluated.to_mesh_clear()
    return count, sorted(used)


def roblox_report(objects):
    rows = []
    for obj in objects:
        if obj.type != "MESH":
            continue
        count, used = evaluated_stats(obj)
        size = [round(d * STUDS_PER_METRE, 3) for d in obj.dimensions]
        rows.append({"name": obj.name, "triangles": count, "studs": size, "materials": used,
                     "over_limit": count > ROBLOX_TRIANGLE_LIMIT, "multi_material": len(used) > 1})
    return {"parts": rows, "total_triangles": sum(r["triangles"] for r in rows),
            "problems": [r["name"] for r in rows if r["over_limit"]]}

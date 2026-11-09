import json
import math
import os
import sys

import bpy
from mathutils import Euler, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from export_tools import export_gltf, roblox_report, turn_to_gltf_forward

STUDIO_WORLD = os.path.join(os.path.dirname(bpy.app.binary_path), "..", "share", "blender",
                            "%d.%d" % bpy.app.version[:2], "datafiles", "studiolights", "world", "city.exr")


def find_world_image():
    candidates = [STUDIO_WORLD, "/usr/share/blender/%d.%d/datafiles/studiolights/world/city.exr" % bpy.app.version[:2]]
    for path in candidates:
        if os.path.exists(path):
            return os.path.abspath(path)
    for root in bpy.utils.resource_path("LOCAL"), bpy.utils.resource_path("SYSTEM"):
        path = os.path.join(root, "datafiles", "studiolights", "world", "city.exr")
        if os.path.exists(path):
            return path
    return None


def geometry(asset):
    return list(bpy.data.collections["COL_%s_Geo" % asset].all_objects)


def setup_render(width=1600, height=1000):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("SblendidPreview")
    world.use_nodes = True
    image_path = find_world_image()
    if image_path:
        env = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
        env.image = bpy.data.images.load(image_path)
        world.node_tree.links.new(env.outputs["Color"], world.node_tree.nodes["Background"].inputs["Color"])
    scene.world = world
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    data = bpy.data.cameras.new("SblendidPreviewCam")
    data.lens = 50
    cam = bpy.data.objects.new("SblendidPreviewCam", data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def render_previews(asset, out_dir, views, prefix=None):
    geo = geometry(asset)
    for obj in bpy.data.objects:
        obj.hide_render = obj not in geo
    cam = setup_render()
    written = []
    os.makedirs(out_dir, exist_ok=True)
    moving = [o for o in geo if o.get("sb_motion")]
    for item in views:
        name = item["name"]
        if "view" in item:
            yaw, pitch, distance, target = item["view"]
        else:
            yaw, pitch, distance, target = preset_view(asset, item["preset"], item.get("camera"))
        rests = []
        if item.get("open"):
            for obj in moving:
                axis = "xyz".index(str(obj["sb_motion"]["axis"]))
                rests.append((obj, axis, obj.rotation_euler[axis]))
                obj.rotation_euler[axis] += math.radians(float(obj["sb_motion"]["angle"]))
        rotation = Euler((math.radians(pitch), 0, math.radians(yaw)), "XYZ")
        cam.rotation_euler = rotation
        cam.location = Vector(target) + rotation.to_matrix() @ Vector((0, 0, distance))
        bpy.context.view_layer.update()
        path = os.path.join(out_dir, "%s_%s.png" % (prefix or asset, name))
        bpy.context.scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        written.append(path)
        for obj, axis, value in rests:
            obj.rotation_euler[axis] = value
        bpy.context.view_layer.update()
    return written


def export(asset, path, front="-Y"):
    geo = geometry(asset)
    before = roblox_report(geo)
    turn_to_gltf_forward(geo, front, bake=True)
    after = roblox_report(geo)
    export_gltf(path, geo)
    return {"glb": path, "report": after, "triangles_before_turn": before["total_triangles"]}


def main():
    args = json.loads(sys.argv[sys.argv.index("--") + 1])
    if args.get("capture"):
        exec(compile(open(args["capture"], encoding="utf-8").read(), args["capture"], "exec"), globals())
    out = {}
    if args.get("previews"):
        out["previews"] = render_previews(args["asset"], args["preview_dir"], args["previews"], args.get("prefix"))
    if args.get("glb"):
        out["export"] = export(args["asset"], args["glb"], args.get("front", "-Y"))
    print("SBLENDID_PACKAGE " + json.dumps(out, default=str))


if __name__ == "__main__":
    main()

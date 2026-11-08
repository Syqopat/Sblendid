import json
import os
import struct
import sys
import tempfile

import bpy

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "examples", "oven"))
import build_oven
from export_tools import export_gltf, roblox_report, turn_to_gltf_forward

bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
build_oven.build()
geometry = [o for o in bpy.data.collections["COL_Oven_Geo"].objects]
tris_before = roblox_report(geometry)["total_triangles"]
turn_to_gltf_forward(geometry, "-Y")
tris_after = roblox_report(geometry)["total_triangles"]
handle = bpy.data.objects["SM_Oven_Handle"]
door = bpy.data.objects["SM_Oven_Door"]
rotations_clean = all(abs(sum(abs(v) for v in o.rotation_euler)) < 1e-6 for o in geometry)
path = os.path.join(tempfile.mkdtemp(prefix="sblendid_export_"), "oven.glb")
export_gltf(path, geometry)
blob = open(path, "rb").read()
length = struct.unpack("<I", blob[12:16])[0]
gltf = json.loads(blob[20:20 + length])
nodes = gltf["nodes"]
parents = {child: index for index, node in enumerate(nodes) for child in node.get("children", [])}


def world_translation(index):
    total = [0.0, 0.0, 0.0]
    while index is not None:
        t = nodes[index].get("translation", [0, 0, 0])
        total = [total[i] + t[i] for i in range(3)]
        index = parents.get(index)
    return total


by_name = {node.get("name"): i for i, node in enumerate(nodes)}
handle_index = by_name["SM_Oven_Handle"]
mesh = gltf["meshes"][nodes[handle_index]["mesh"]]
accessor = gltf["accessors"][mesh["primitives"][0]["attributes"]["POSITION"]]
offset = world_translation(handle_index)
handle_z = [accessor["min"][2] + offset[2], accessor["max"][2] + offset[2]]
body_index = by_name["SM_Oven_Body"]
body_mesh = gltf["meshes"][nodes[body_index]["mesh"]]
body_accessor = gltf["accessors"][body_mesh["primitives"][0]["attributes"]["POSITION"]]
print("RESULT " + json.dumps({"rotations_clean": rotations_clean, "handle_gltf_z": handle_z,
                              "body_gltf_z": [body_accessor["min"][2], body_accessor["max"][2]],
                              "has_rotation": any("rotation" in n for n in nodes),
                              "report": roblox_report(geometry), "size": len(blob),
                              "tris_before": tris_before, "tris_after": tris_after}))

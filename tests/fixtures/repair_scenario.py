import json
import os
import sys
import tempfile

import bmesh
import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
from mesh_repair import inspect, remove_small_islands, repair

bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1.0)
sphere = bpy.context.view_layer.objects.active
bpy.ops.mesh.primitive_cube_add(size=0.05, location=(3, 0, 0))
speck = bpy.context.view_layer.objects.active
bpy.ops.object.select_all(action="SELECT")
bpy.context.view_layer.objects.active = sphere
bpy.ops.object.join()
path = os.path.join(tempfile.mkdtemp(prefix="sblendid_repair_"), "split.glb")
bpy.ops.export_scene.gltf(filepath=path, export_format="GLB")
bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
bpy.ops.import_scene.gltf(filepath=path)
obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
bm = bmesh.new()
bm.from_mesh(obj.data)
bm.faces.ensure_lookup_table()
holes = [bm.faces[i] for i in (40, 130, 220)]
flips = [bm.faces[i] for i in (300, 301)]
for face in flips:
    face.normal_flip()
bmesh.ops.delete(bm, geom=holes, context="FACES_ONLY")
bm.to_mesh(obj.data)
bm.free()
before = inspect(obj)
islands = remove_small_islands(obj, max_vertices=10)
report = repair(obj)
after = inspect(obj)
print("RESULT " + json.dumps({"before": {k: before[k] for k in ("raw_boundary_edges", "boundary_edges_after_merge")},
                              "holes_before": len(before["holes"]), "islands": islands, "repair": report,
                              "after_boundary": after["boundary_edges_after_merge"],
                              "uv_layers": len(obj.data.uv_layers)}))

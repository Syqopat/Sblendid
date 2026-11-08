import json
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
from skinning import (PoseWriter, bind, build_armature, cap_influences, evaluated_coords, ground_report,
                      mesh_coords, new_action, sample_action, tent_weights, write_vertex_groups)

bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
bpy.ops.mesh.primitive_cube_add(size=1.0)
bar = bpy.context.view_layer.objects.active
bar.name = "Bar"
bar.scale = (0.2, 2.0, 0.2)
bpy.ops.object.transform_apply(scale=True)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.subdivide(number_cuts=15)
bpy.ops.object.mode_set(mode="OBJECT")
bar.location.z = 0.1
bpy.ops.object.transform_apply(location=True)

bones = {
    "Root": ((0, 0, 0), (0, 0, 0.1), None),
    "Back": ((0, 0, 0.12), (0, 1.0, 0.12), "Root"),
    "Front": ((0, 0, 0.12), (0, -1.0, 0.12), "Root"),
    "FrontTip": ((0, -0.6, 0.12), (0, -1.0, 0.12), "Front"),
    "Sole": ((0, -0.6, 0.0), (0, -1.0, 0.0), "FrontTip"),
}
arm = build_armature("Rig", bones)
co = mesh_coords(bar)
names = ["Back", "Front", "FrontTip", "Sole"]
along = tent_weights(co[:, 1], [0.5, -0.3, -0.8])
low = (co[:, 2] < 0.02).astype(float)
matrix = np.zeros((len(co), 4))
matrix[:, 0] = along[:, 0]
matrix[:, 1] = along[:, 1]
matrix[:, 2] = along[:, 2] * (1 - low)
matrix[:, 3] = along[:, 2] * low
capped = cap_influences(matrix, limit=4)
write_vertex_groups(bar, names, capped)
synthetic = cap_influences(np.random.default_rng(1).random((50, 7)) + 0.05, limit=4)
bind(bar, arm)
connected = any(b.use_connect for b in arm.data.bones)

action = new_action(arm, "Lift", 2)
writer = PoseWriter(arm)
writer.key(1, {})
writer.key(2, {"FrontTip": ((0, 0, 0), (0, 0, 0.3), "world"), "Sole": ((0, 0, 0), (0, 0, 0), "world")})
writer.key(3, {"FrontTip": ((0, 0, 0), (0, 0, 0.3), "world")})
rest = evaluated_coords(bar)
samples = sample_action(arm, bar, action, [1, 2, 3])
tip_only = (capped[:, 2] > 0.999)
sole_only = (capped[:, 3] > 0.999)
report = {
    "connected_bones": connected,
    "max_influences": int((synthetic > 0).sum(axis=1).max()),
    "synthetic_sum": float(np.abs(synthetic.sum(axis=1) - 1).max()),
    "weights_sum": [float(capped.sum(axis=1).min()), float(capped.sum(axis=1).max())],
    "tip_lift_frame2": float((samples[1, tip_only, 2] - rest[tip_only, 2]).mean()) if tip_only.any() else None,
    "sole_lift_frame2": float(np.abs(samples[1, sole_only, 2] - rest[sole_only, 2]).max()) if sole_only.any() else None,
    "sole_lift_frame3": float((samples[2, sole_only, 2] - rest[sole_only, 2]).mean()) if sole_only.any() else None,
    "ground": ground_report(samples[:2], rest),
}
print("RESULT " + json.dumps(report))

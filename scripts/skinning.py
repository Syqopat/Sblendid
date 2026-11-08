import math

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector


def smoothstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def tent_weights(values, centers):
    values = np.asarray(values, dtype=float)
    centers = np.asarray(centers, dtype=float)
    order = np.argsort(centers)
    sorted_centers = centers[order]
    clipped = np.clip(values, sorted_centers[0], sorted_centers[-1])
    index = np.clip(np.searchsorted(sorted_centers, clipped) - 1, 0, len(sorted_centers) - 2)
    t = (clipped - sorted_centers[index]) / (sorted_centers[index + 1] - sorted_centers[index])
    weights = np.zeros((len(values), len(centers)))
    rows = np.arange(len(values))
    weights[rows, order[index]] += 1.0 - t
    weights[rows, order[index + 1]] += t
    return weights


def project_polyline(points, coords):
    points = [np.asarray(p, dtype=float) for p in points]
    coords = np.asarray(coords, dtype=float)
    lengths = np.array([np.linalg.norm(b - a) for a, b in zip(points[:-1], points[1:])])
    starts = np.concatenate([[0.0], np.cumsum(lengths)[:-1]])
    best_distance = np.full(len(coords), np.inf)
    best_param = np.zeros(len(coords))
    for a, b, length, start in zip(points[:-1], points[1:], lengths, starts):
        ab = b - a
        t = np.clip(((coords - a) @ ab) / (ab @ ab), 0.0, 1.0)
        distance = np.linalg.norm(coords - (a + t[:, None] * ab), axis=1)
        better = distance < best_distance
        best_distance[better] = distance[better]
        best_param[better] = (start + t[better] * length) / lengths.sum()
    return best_distance, best_param


def cap_influences(matrix, limit=4, floor=0.01):
    matrix = np.asarray(matrix, dtype=float)
    order = np.argsort(-matrix, axis=1)[:, :limit]
    rows = np.arange(len(matrix))[:, None]
    capped = np.zeros_like(matrix)
    capped[rows, order] = matrix[rows, order]
    capped[capped < floor] = 0.0
    totals = capped.sum(axis=1, keepdims=True)
    totals[totals == 0] = 1.0
    return capped / totals


def mesh_coords(obj):
    flat = np.empty(len(obj.data.vertices) * 3)
    obj.data.vertices.foreach_get("co", flat)
    return flat.reshape(-1, 3)


def write_vertex_groups(obj, names, matrix):
    for group in list(obj.vertex_groups):
        if group.name in names:
            obj.vertex_groups.remove(group)
    for column, name in enumerate(names):
        weights = matrix[:, column]
        used = np.nonzero(weights > 0)[0]
        if not len(used):
            continue
        group = obj.vertex_groups.new(name=name)
        for index in used:
            group.add([int(index)], float(weights[index]), "REPLACE")


def build_armature(name, bones, coll=None):
    data = bpy.data.armatures.new(name)
    arm = bpy.data.objects.new(name, data)
    (coll or bpy.context.scene.collection).objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for bone_name, (head, tail, _) in bones.items():
        bone = data.edit_bones.new(bone_name)
        bone.head = Vector(head)
        bone.tail = Vector(tail)
    for bone_name, (_, _, parent) in bones.items():
        if parent:
            bone = data.edit_bones[bone_name]
            bone.parent = data.edit_bones[parent]
            bone.use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def bind(mesh_obj, arm):
    mesh_obj.parent = arm
    for modifier in [m for m in mesh_obj.modifiers if m.type == "ARMATURE"]:
        mesh_obj.modifiers.remove(modifier)
    modifier = mesh_obj.modifiers.new("Armature", "ARMATURE")
    modifier.object = arm
    return modifier


class PoseWriter:
    def __init__(self, arm):
        self.arm = arm
        self.rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in arm.data.bones}
        self.order = []
        for bone in arm.data.bones:
            if bone.parent is None:
                self._visit(bone)

    def _visit(self, bone):
        self.order.append(bone.name)
        for child in bone.children:
            self._visit(child)

    def delta(self, name, rotation=(0, 0, 0), location=(0, 0, 0)):
        pivot = Matrix.Translation(self.rest[name].translation)
        turn = Euler([math.radians(a) for a in rotation], "XYZ").to_matrix().to_4x4()
        return Matrix.Translation(Vector(location)) @ pivot @ turn @ pivot.inverted()

    def solve(self, pose):
        world = {}
        for name in self.order:
            rotation, location, mode = pose.get(name, ((0, 0, 0), (0, 0, 0), "inherit"))
            local = self.delta(name, rotation, location)
            parent = self.parent[name]
            world[name] = world[parent] @ local if (mode == "inherit" and parent) else local
        basis = {}
        for name in self.order:
            posed = world[name] @ self.rest[name]
            parent = self.parent[name]
            if parent:
                parent_posed = world[parent] @ self.rest[parent]
                offset = self.rest[parent].inverted() @ self.rest[name]
                basis[name] = offset.inverted() @ parent_posed.inverted() @ posed
            else:
                basis[name] = self.rest[name].inverted() @ posed
        return basis

    def key(self, frame, pose):
        for name, matrix in self.solve(pose).items():
            bone = self.arm.pose.bones[name]
            bone.rotation_mode = "QUATERNION"
            bone.matrix_basis = matrix
            bone.keyframe_insert("location", frame=frame)
            bone.keyframe_insert("rotation_quaternion", frame=frame)

    def reset(self):
        for bone in self.arm.pose.bones:
            bone.rotation_mode = "QUATERNION"
            bone.matrix_basis = Matrix.Identity(4)


def new_action(arm, name, length, start=1):
    writer = PoseWriter(arm)
    writer.reset()
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    arm.animation_data_create()
    arm.animation_data.action = action
    action.frame_range = (start, start + length)
    return action


def bake_loop(arm, name, length, pose_at, start=1):
    action = new_action(arm, name, length, start)
    writer = PoseWriter(arm)
    for frame in range(start, start + length + 1):
        writer.key(frame, pose_at(frame))
    return action


def evaluated_coords(mesh_obj):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    evaluated = mesh_obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    flat = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", flat)
    evaluated.to_mesh_clear()
    return flat.reshape(-1, 3)


def sample_action(arm, mesh_obj, action, frames):
    arm.animation_data.action = action
    samples = []
    for frame in frames:
        bpy.context.scene.frame_set(frame)
        samples.append(evaluated_coords(mesh_obj))
    return np.stack(samples)


def ground_report(samples, rest, up_axis=2, tolerance=0.002):
    floor = rest[:, up_axis].min()
    lowest = samples[:, :, up_axis].min(axis=1)
    worst_frame = int(np.argmin(lowest))
    below = samples[worst_frame, :, up_axis] < floor - tolerance
    return {"floor": float(floor), "lowest": float(lowest.min()), "worst_frame_index": worst_frame,
            "vertices_below": int(below.sum()), "max_displacement": float(np.abs(samples - rest).max())}


def wave_phase(samples, rest, axis_values, bins, component=2, mask=None):
    count = samples.shape[0]
    basis = np.exp(-2j * np.pi * np.arange(count) / count)
    displacement = samples[:, :, component] - rest[:, component]
    result = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        select = (axis_values >= lo) & (axis_values < hi)
        if mask is not None:
            select &= mask
        if select.sum() < 3:
            continue
        signal = displacement[:, select].mean(axis=1)
        coefficient = (signal * basis).sum() * 2 / count
        result.append({"center": float((lo + hi) / 2), "amplitude": float(abs(coefficient)),
                       "phase_degrees": float(np.degrees(np.angle(coefficient)))})
    return result

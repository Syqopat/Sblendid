import math
import os

import bpy
import numpy as np
from mathutils import Vector

SEGMENTS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc",
            "7": "abc", "8": "abcdefg", "9": "abcfgd", "-": "g", " ": ""}


class Canvas:
    def __init__(self, width_m, height_m, px_per_m, base):
        self.w = int(round(width_m * px_per_m))
        self.h = int(round(height_m * px_per_m))
        xs = (np.arange(self.w) + 0.5) / px_per_m - width_m / 2
        ys = (np.arange(self.h) + 0.5) / px_per_m - height_m / 2
        self.X, self.Y = np.meshgrid(xs, ys)
        self.pixel = 1.0 / px_per_m
        self.img = np.empty((self.h, self.w, 3), dtype=np.float32)
        self.img[:] = base

    def paint(self, dist, half_width, color, mask=None):
        alpha = np.clip((half_width - dist) / self.pixel + 0.5, 0.0, 1.0)
        if mask is not None:
            alpha = alpha * mask
        alpha = alpha[..., None]
        self.img[:] = self.img * (1 - alpha) + np.asarray(color, dtype=np.float32) * alpha

    def segment(self, a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = dx * dx + dy * dy
        if length == 0:
            return np.hypot(self.X - a[0], self.Y - a[1])
        t = np.clip(((self.X - a[0]) * dx + (self.Y - a[1]) * dy) / length, 0.0, 1.0)
        return np.hypot(self.X - a[0] - t * dx, self.Y - a[1] - t * dy)

    def ring(self, center, radius):
        return np.abs(np.hypot(self.X - center[0], self.Y - center[1]) - radius)

    def round_box(self, center, size, radius):
        qx = np.abs(self.X - center[0]) - (size[0] / 2 - radius)
        qy = np.abs(self.Y - center[1]) - (size[1] / 2 - radius)
        return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - radius

    def angle_mask(self, center, gap):
        angle = np.degrees(np.arctan2(self.X - center[0], self.Y - center[1]))
        start, end = gap
        inside = (angle >= start) & (angle <= end) if start <= end else (angle >= start) | (angle <= end)
        return (~inside).astype(np.float32)

    def dash_mask(self, center, dashes, duty=0.55):
        angle = np.arctan2(self.Y - center[1], self.X - center[0])
        return ((angle / (2 * math.pi) * dashes) % 1.0 < duty).astype(np.float32)


def draw_text7(canvas, text, center, height, color, thickness=None, shear=0.08, ghost=0.0, spacing=None):
    width = height * 0.5
    thickness = thickness or height * 0.11
    spacing = spacing or height * 0.2
    advances = [(width * 0.45 if ch == ":" else width) for ch in text]
    total = sum(advances) + spacing * (len(text) - 1)
    x = center[0] - total / 2
    color = np.asarray(color, dtype=np.float32)
    for ch, advance in zip(text, advances):
        cx = x + advance / 2
        if ch == ":":
            for dy in (-height * 0.2, height * 0.2):
                canvas.paint(np.hypot(canvas.X - (cx + (dy + height / 2) * shear), canvas.Y - (center[1] + dy)), thickness * 0.5, color)
        else:
            lit = SEGMENTS.get(ch, "")
            e = thickness * 0.75
            w, h = width, height
            p = lambda u, v: (cx + u + (v + h / 2) * shear, center[1] + v)
            segs = {"a": ((-w / 2 + e, h / 2), (w / 2 - e, h / 2)), "d": ((-w / 2 + e, -h / 2), (w / 2 - e, -h / 2)),
                    "g": ((-w / 2 + e, 0), (w / 2 - e, 0)), "b": ((w / 2, h / 2 - e), (w / 2, e)),
                    "c": ((w / 2, -e), (w / 2, -h / 2 + e)), "f": ((-w / 2, h / 2 - e), (-w / 2, e)),
                    "e": ((-w / 2, -e), (-w / 2, -h / 2 + e))}
            for name, (a, b) in segs.items():
                if name in lit:
                    canvas.paint(canvas.segment(p(*a), p(*b)), thickness / 2, color)
                elif ghost:
                    canvas.paint(canvas.segment(p(*a), p(*b)), thickness / 2, color * ghost)
        x += advance + spacing


def draw(canvas, shape):
    kind = shape["type"]
    color = shape.get("color", (0.6, 0.6, 0.62))
    half = shape.get("width", 0.001) / 2
    if kind == "line":
        canvas.paint(canvas.segment(shape["a"], shape["b"]), half, color)
    elif kind == "ring":
        mask = None
        if shape.get("dashes"):
            mask = canvas.dash_mask(shape["center"], shape["dashes"], shape.get("duty", 0.55))
        if shape.get("gap"):
            gap = canvas.angle_mask(shape["center"], shape["gap"])
            mask = gap if mask is None else mask * gap
        canvas.paint(canvas.ring(shape["center"], shape["radius"]), half, color, mask)
    elif kind == "dot":
        canvas.paint(np.hypot(canvas.X - shape["center"][0], canvas.Y - shape["center"][1]), shape["radius"], color)
    elif kind == "box":
        sdf = canvas.round_box(shape["center"], shape["size"], shape.get("radius", 0.0))
        if shape.get("fill"):
            canvas.paint(sdf, 0.0, color)
        else:
            canvas.paint(np.abs(sdf), half, color)
    elif kind == "ticks":
        for k in range(shape["count"]):
            angle = math.radians(shape["start"] + (shape["end"] - shape["start"]) * k / max(1, shape["count"] - 1))
            r0, r1 = shape["inner"], shape["outer"]
            cx, cy = shape["center"]
            canvas.paint(canvas.segment((cx + r0 * math.sin(angle), cy + r0 * math.cos(angle)),
                                        (cx + r1 * math.sin(angle), cy + r1 * math.cos(angle))), half, color)
    elif kind == "text7":
        draw_text7(canvas, shape["text"], shape["center"], shape["height"], color, shape.get("thickness"),
                   shape.get("shear", 0.08), shape.get("ghost", 0.0))
    else:
        raise ValueError("unknown printed shape %r" % kind)


def save_image(name, img, directory):
    h, w, _ = img.shape
    old = bpy.data.images.get(name)
    if old:
        bpy.data.images.remove(old)
    image = bpy.data.images.new(name, w, h, alpha=False)
    pixels = np.ones((h, w, 4), dtype=np.float32)
    pixels[..., :3] = np.clip(img, 0, 1)
    image.pixels.foreach_set(pixels.ravel())
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, name + ".png")
    image.filepath_raw = path
    image.file_format = "PNG"
    image.save()
    image.source = "FILE"
    image.filepath = bpy.path.relpath(path) if bpy.data.filepath else path
    image.reload()
    return image


def textured_material(name, image, roughness=0.3, metallic=0.0, emission_strength=0.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    tex = next((n for n in nodes if n.type == "TEX_IMAGE"), None) or nodes.new("ShaderNodeTexImage")
    tex.image = image
    tex.location = (-400, 200)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission_strength:
        bsdf.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1.0)
        links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    else:
        links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    mat.surface_render_method = "DITHERED"
    return mat


PLANES = {"xy": ((1, 0, 0), (0, 1, 0)), "xz": ((1, 0, 0), (0, 0, 1)), "yz": ((0, 1, 0), (0, 0, 1)),
          "-yz": ((0, -1, 0), (0, 0, 1)), "-xz": ((-1, 0, 0), (0, 0, 1))}


def planar_uv(obj, origin, u, v, size):
    origin, u, v = Vector(origin), Vector(u).normalized(), Vector(v).normalized()
    mesh = obj.data
    layer = mesh.uv_layers.get("UVMap") or mesh.uv_layers.new(name="UVMap")
    for loop in mesh.loops:
        p = obj.matrix_world @ mesh.vertices[loop.vertex_index].co - origin
        layer.data[loop.index].uv = (p.dot(u) / size[0] + 0.5, p.dot(v) / size[1] + 0.5)


def op_print_texture(asset, object, name, size, center=(0, 0, 0), plane="xy", u=None, v=None, px_per_m=4000,
                     base=(0.03, 0.03, 0.035), shapes=(), roughness=0.3, metallic=0.0, emission_strength=0.0, tilt=0.0):
    obj = resolve(asset, object)
    if u is None or v is None:
        u, v = PLANES[plane]
    u, v = Vector(u), Vector(v)
    if tilt:
        from mathutils import Matrix
        turn = Matrix.Rotation(math.radians(tilt), 3, u)
        v = turn @ v
    canvas = Canvas(size[0], size[1], px_per_m, base)
    for shape in shapes:
        draw(canvas, shape)
    directory = os.path.join(os.path.dirname(bpy.data.filepath) or os.getcwd(), "Textures")
    image = save_image("T_%s_%s" % (asset, name), canvas.img, directory)
    mat = textured_material("MAT_%s_%s" % (asset, name), image, roughness, metallic, emission_strength)
    assign(obj, mat)
    planar_uv(obj, center, u, v, size)
    return {"object": obj.name, "image": image.filepath, "pixels": [canvas.w, canvas.h], "material": mat.name, "shapes": len(shapes)}


OPS["print_texture"] = op_print_texture

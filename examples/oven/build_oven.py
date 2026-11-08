import json
import math
import os
import sys

import bpy

if "box_mesh" not in globals():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "scripts"))
    from hardsurface import (assign, box_mesh, collection, cut, edge_finish, evaluated_triangles, material,
                             parent_keep, replace_object, rounded_prism, cylinder_mesh, join_meshes,
                             set_origin, tilted_frame, world_bounds)

WIDTH = 0.60
DEPTH = 0.585
HEIGHT = 0.835
COOKTOP_THICKNESS = 0.006
PLINTH_HEIGHT = 0.03
STILE = 0.018
REVEAL = 0.003
FRAME_FRONT = -0.285
DOOR_PROUD = 0.004
DOOR_THICKNESS = 0.044
DOOR_Z = (0.163, 0.705)
DOOR_POCKET_Z = (0.160, 0.722)
DRAWER_Z = (0.038, 0.147)
DRAWER_POCKET_Z = (0.035, 0.150)
PANEL_Z = (0.722, HEIGHT)
PANEL_TILT_DEGREES = 8.0
CAVITY = {"width": 0.46, "height": 0.36, "depth": 0.45, "center_z": 0.425, "radius": 0.025}
WINDOW = {"width": 0.40, "height": 0.265, "center_z": 0.415, "radius": 0.03}
TRIM_Z = (0.652, 0.705)
HANDLE = {"length": 0.50, "radius": 0.011, "standoff_radius": 0.0075, "standoff_x": 0.205, "reach": 0.045}
KNOB = {"radius": 0.019, "depth": 0.022, "x": 0.195}
DISPLAY = {"width": 0.15, "height": 0.036}

COLORS = {
    "Steel": dict(color=(0.72, 0.73, 0.75), metallic=1.0, roughness=0.35),
    "BlackGlass": dict(color=(0.02, 0.02, 0.025), roughness=0.05),
    "Enamel": dict(color=(0.10, 0.12, 0.17), roughness=0.4),
    "Dark": dict(color=(0.07, 0.07, 0.08), roughness=0.6),
    "Window": dict(color=(0.05, 0.06, 0.07), alpha=0.35, roughness=0.02),
    "Screen": dict(color=(0.02, 0.03, 0.05), roughness=0.1, emission=(0.3, 0.7, 1.0), emission_strength=0.6),
}


def build():
    geo = collection("COL_Oven_Geo")
    cutters = collection("COL_Oven_Cutters")
    mats = {key: material("MAT_Oven_" + key, **value) for key, value in COLORS.items()}
    half = WIDTH / 2
    back = FRAME_FRONT + DEPTH
    door_front = FRAME_FRONT - DOOR_PROUD
    inner = half - STILE

    body = replace_object("SM_Oven_Body", box_mesh("SM_Oven_Body", (-half, FRAME_FRONT, PLINTH_HEIGHT), (half, back, HEIGHT)), geo)
    assign(body, mats["Steel"])
    edge_finish(body, 0.0025)
    pockets = [
        ("CUT_Oven_DoorPocket", (-inner, FRAME_FRONT - 0.01, DOOR_POCKET_Z[0]), (inner, FRAME_FRONT + 0.045, DOOR_POCKET_Z[1]), "Dark"),
        ("CUT_Oven_DrawerPocket", (-inner, FRAME_FRONT - 0.01, DRAWER_POCKET_Z[0]), (inner, FRAME_FRONT + 0.035, DRAWER_POCKET_Z[1]), "Dark"),
        ("CUT_Oven_PanelNotch", (-half - 0.01, FRAME_FRONT - 0.015, PANEL_Z[0]), (half + 0.01, FRAME_FRONT + 0.03, HEIGHT + 0.015), "Steel"),
    ]
    for name, lo, hi, finish in pockets:
        cutter = replace_object(name, box_mesh(name, lo, hi), cutters)
        assign(cutter, mats[finish])
        cut(body, cutter)
    cavity = replace_object("CUT_Oven_Cavity", rounded_prism(
        "CUT_Oven_Cavity", "Y", (0.0, CAVITY["center_z"]), (CAVITY["width"], CAVITY["height"]), CAVITY["radius"],
        (FRAME_FRONT + 0.03, FRAME_FRONT + 0.03 + CAVITY["depth"]), segments=5), cutters)
    assign(cavity, mats["Enamel"])
    cut(body, cavity)

    plinth = replace_object("SM_Oven_Plinth", box_mesh("SM_Oven_Plinth", (-half + 0.01, FRAME_FRONT + 0.03, 0.0), (half - 0.01, back - 0.02, PLINTH_HEIGHT)), geo)
    assign(plinth, mats["Dark"])

    cooktop = replace_object("SM_Oven_Cooktop", box_mesh("SM_Oven_Cooktop", (-half, door_front, HEIGHT), (half, back, HEIGHT + COOKTOP_THICKNESS)), geo)
    assign(cooktop, mats["BlackGlass"])
    edge_finish(cooktop, 0.003, segments=1)

    tilt = math.radians(PANEL_TILT_DEGREES)
    panel = replace_object("SM_Oven_ControlPanel", box_mesh("SM_Oven_ControlPanel", (-half, door_front, PANEL_Z[0]), (half, FRAME_FRONT + 0.03, PANEL_Z[1])), geo)
    for vert in panel.data.vertices:
        if vert.co.y < FRAME_FRONT:
            vert.co.y += (vert.co.z - PANEL_Z[0]) * math.tan(tilt)
    assign(panel, mats["Steel"])
    edge_finish(panel, 0.002)

    panel_mid = (PANEL_Z[0] + PANEL_Z[1]) / 2
    frame = tilted_frame((0.0, door_front + (panel_mid - PANEL_Z[0]) * math.tan(tilt), panel_mid), PANEL_TILT_DEGREES)
    fascia_mesh = box_mesh("SM_Oven_Fascia", (-0.255, -0.002, -0.043), (0.255, 0.0005, 0.043))
    fascia_mesh.transform(frame)
    fascia = replace_object("SM_Oven_Fascia", fascia_mesh, geo)
    assign(fascia, mats["BlackGlass"])
    edge_finish(fascia, 0.001, segments=1)
    display_mesh = rounded_prism("SM_Oven_Display", "Y", (0.0, 0.0), (DISPLAY["width"], DISPLAY["height"]), 0.006, (-0.0028, -0.0015), segments=4)
    display_mesh.transform(frame)
    display = replace_object("SM_Oven_Display", display_mesh, geo)
    assign(display, mats["Screen"])
    for name, x in (("SM_Oven_KnobLeft", -KNOB["x"]), ("SM_Oven_KnobRight", KNOB["x"])):
        knob_mesh = cylinder_mesh(name, KNOB["radius"], KNOB["depth"], "Y", (x, -0.013, 0.0), segments=32, radius_end=KNOB["radius"] * 0.9)
        knob_mesh.transform(frame)
        knob = replace_object(name, knob_mesh, geo)
        assign(knob, mats["Steel"])
        edge_finish(knob, 0.0015, angle=40)

    hinge = (0.0, door_front, DOOR_Z[0])
    door_inner = inner - REVEAL
    door = replace_object("SM_Oven_Door", box_mesh("SM_Oven_Door", (-door_inner, door_front, DOOR_Z[0]), (door_inner, door_front + DOOR_THICKNESS, DOOR_Z[1])), geo)
    assign(door, mats["BlackGlass"])
    set_origin(door, hinge)
    window_cut = replace_object("CUT_Oven_DoorWindow", rounded_prism(
        "CUT_Oven_DoorWindow", "Y", (0.0, WINDOW["center_z"]), (WINDOW["width"], WINDOW["height"]), WINDOW["radius"],
        (door_front - 0.01, door_front + DOOR_THICKNESS + 0.01), segments=6), cutters)
    assign(window_cut, mats["Dark"])
    parent_keep(window_cut, door)
    cut(door, window_cut)
    edge_finish(door, 0.002)
    window = replace_object("SM_Oven_DoorWindow", rounded_prism(
        "SM_Oven_DoorWindow", "Y", (0.0, WINDOW["center_z"]), (WINDOW["width"] + 0.002, WINDOW["height"] + 0.002), WINDOW["radius"],
        (door_front + 0.006, door_front + 0.010), segments=6), geo)
    assign(window, mats["Window"])
    parent_keep(window, door)
    trim = replace_object("SM_Oven_DoorTrim", box_mesh("SM_Oven_DoorTrim", (-door_inner, door_front - 0.003, TRIM_Z[0]), (door_inner, door_front + 0.001, TRIM_Z[1])), geo)
    assign(trim, mats["Steel"])
    edge_finish(trim, 0.0015)
    parent_keep(trim, door)
    handle_z = (TRIM_Z[0] + TRIM_Z[1]) / 2
    bar_y = door_front - HANDLE["reach"]
    parts = [cylinder_mesh("bar", HANDLE["radius"], HANDLE["length"], "X", (0.0, bar_y, handle_z), segments=20)]
    for x in (-HANDLE["standoff_x"], HANDLE["standoff_x"]):
        parts.append(cylinder_mesh("leg", HANDLE["standoff_radius"], HANDLE["reach"], "Y", (x, (door_front - 0.003 + bar_y) / 2, handle_z), segments=16))
    handle = replace_object("SM_Oven_Handle", join_meshes("SM_Oven_Handle", parts), geo)
    assign(handle, mats["Steel"])
    edge_finish(handle, 0.0025, segments=3, angle=60)
    parent_keep(handle, door)

    drawer = replace_object("SM_Oven_Drawer", box_mesh("SM_Oven_Drawer", (-door_inner, door_front, DRAWER_Z[0]), (door_inner, FRAME_FRONT + 0.030, DRAWER_Z[1])), geo)
    assign(drawer, mats["Dark"])
    edge_finish(drawer, 0.002)
    grip = replace_object("CUT_Oven_DrawerGrip", box_mesh("CUT_Oven_DrawerGrip", (-0.24, door_front - 0.01, 0.128), (0.24, door_front + 0.014, 0.160)), cutters)
    assign(grip, mats["Steel"])
    cut(drawer, grip)
    return {"geo": geo, "door": door, "body": body}


def verify(parts):
    geo, door = parts["geo"], parts["door"]
    bpy.context.view_layer.update()
    tris = evaluated_triangles(list(geo.objects))
    lo, hi = None, None
    for obj in geo.objects:
        a, b = world_bounds(obj)
        lo = a if lo is None else type(a)(tuple(min(lo[i], a[i]) for i in range(3)))
        hi = b if hi is None else type(b)(tuple(max(hi[i], b[i]) for i in range(3)))
    door.rotation_euler.x = math.radians(90)
    bpy.context.view_layer.update()
    door_lo, door_hi = world_bounds(door)
    door.rotation_euler.x = 0.0
    bpy.context.view_layer.update()
    return {"tris": tris, "dims_cm": [round((hi[i] - lo[i]) * 100, 1) for i in range(3)],
            "door_open_z": [round(door_lo.z, 3), round(door_hi.z, 3)], "door_open_front_y": round(door_lo.y, 3),
            "objects": sorted(o.name for o in geo.objects)}


def main(out_dir=None):
    report = verify(build())
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out_dir, "oven.blend"))
    print("OVEN OK | " + json.dumps(report))
    return report


if globals().get("__name__") == "__main__":
    arguments = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)
    main(arguments[0] if arguments else None)

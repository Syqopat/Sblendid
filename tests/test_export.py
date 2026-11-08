#!/usr/bin/env python3
import os
import sys

from scenario import run_scenario

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    result = run_scenario(os.path.join(HERE, "fixtures", "export_scenario.py"))
    assert result["rotations_clean"], result
    assert not result["has_rotation"], "rotation was not baked into the meshes"
    handle_low, handle_high = result["handle_gltf_z"]
    body_low, body_high = result["body_gltf_z"]
    assert handle_high < body_low, "front must face -Z: handle %s vs body %s" % (result["handle_gltf_z"], result["body_gltf_z"])
    assert abs(result["tris_after"] - result["tris_before"]) <= 0.01 * result["tris_before"], "cutters did not turn with their targets: %s" % ((result["tris_before"], result["tris_after"]),)
    report = result["report"]
    assert not report["problems"], report["problems"]
    body = next(p for p in report["parts"] if p["name"] == "SM_Oven_Body")
    assert abs(body["studs"][0] - 0.6 * 3.45) < 0.05, body
    assert body["multi_material"], body
    print("PASS test_export: front baked to glTF -Z, no node rotations, %d triangles, body %s studs" % (report["total_triangles"], body["studs"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

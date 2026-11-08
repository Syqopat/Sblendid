#!/usr/bin/env python3
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "scripts"))
from blender_client import is_listening, load_sources, run

SCRIPTS = os.path.join(os.path.dirname(HERE), "scripts")


def main():
    if not is_listening():
        print("SKIP test_blender_client: no Blender listening on the MCP socket")
        return 0
    info = run("import bpy\nresult = {'version': bpy.app.version_string}")
    assert info["version"].startswith("5."), info
    code = load_sources([os.path.join(SCRIPTS, "hardsurface.py")])
    probe = run(code + "\nresult = {'points': len(rounded_rect_points(0.4, 0.2, 0.03, 6)), 'dirty_before': bpy.data.is_dirty}")
    assert probe["points"] == 28, probe
    print("PASS test_blender_client: live exec roundtrip on Blender %s, library loaded over the socket" % info["version"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

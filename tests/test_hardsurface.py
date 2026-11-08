#!/usr/bin/env python3
import os
import shutil
import sys
import tempfile

from scenario import run_scenario

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
BUILD = os.path.join(REPO, "examples", "oven", "build_oven.py")
REQUIRED = {"SM_Oven_Body", "SM_Oven_Door", "SM_Oven_DoorWindow", "SM_Oven_Handle", "SM_Oven_ControlPanel",
            "SM_Oven_Display", "SM_Oven_Cooktop", "SM_Oven_Drawer"}


def main():
    out = tempfile.mkdtemp(prefix="sblendid_oven_")
    try:
        report = run_scenario(BUILD, out, marker="OVEN OK | ")
        assert 2500 <= report["tris"] <= 6000, report["tris"]
        width, depth, height = report["dims_cm"]
        assert abs(width - 60.0) < 0.5 and abs(height - 84.1) < 0.5, report["dims_cm"]
        low, high = report["door_open_z"]
        assert 0.15 < low < 0.17 and high - low < 0.06, report["door_open_z"]
        assert report["door_open_front_y"] < -0.8, report["door_open_front_y"]
        missing = REQUIRED - set(report["objects"])
        assert not missing, missing
        assert os.path.getsize(os.path.join(out, "oven.blend")) > 4096
        print("PASS test_hardsurface: oven %d tris, %s cm, door opens flat to z %s" % (report["tris"], report["dims_cm"], report["door_open_z"]))
        return 0
    finally:
        shutil.rmtree(out, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())

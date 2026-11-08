#!/usr/bin/env python3
import os
import sys

from scenario import run_scenario

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    result = run_scenario(os.path.join(HERE, "fixtures", "repair_scenario.py"))
    assert result["before"]["raw_boundary_edges"] > 10 * result["before"]["boundary_edges_after_merge"], result["before"]
    assert result["holes_before"] == 3, result
    assert result["islands"]["removed_vertices"] == 8, result["islands"]
    assert result["repair"]["flipped_faces"] == 2, result["repair"]
    assert result["repair"]["holes"] == 3, result["repair"]
    assert result["repair"]["remaining_boundary_edges"] == 0, result["repair"]
    assert result["after_boundary"] == 0, result
    assert result["uv_layers"] == 1, result
    print("PASS test_mesh_repair: seam split detected, 3 holes filled, 2 flipped faces fixed, speck removed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

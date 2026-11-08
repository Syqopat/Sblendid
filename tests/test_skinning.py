#!/usr/bin/env python3
import os
import sys

from scenario import run_scenario

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    result = run_scenario(os.path.join(HERE, "fixtures", "skinning_scenario.py"))
    assert result["connected_bones"] is False, result
    assert result["max_influences"] == 4, result
    assert result["synthetic_sum"] < 1e-9, result
    low, high = result["weights_sum"]
    assert abs(low - 1) < 1e-6 and abs(high - 1) < 1e-6, result["weights_sum"]
    assert result["tip_lift_frame2"] is not None and abs(result["tip_lift_frame2"] - 0.3) < 1e-3, result
    assert result["sole_lift_frame2"] is not None and result["sole_lift_frame2"] < 1e-4, result
    assert abs(result["sole_lift_frame3"] - 0.3) < 1e-3, result
    assert result["ground"]["vertices_below"] == 0, result["ground"]
    print("PASS test_skinning: 4-influence cap, world-mode child stays grounded, inherit-mode child follows")
    return 0


if __name__ == "__main__":
    sys.exit(main())

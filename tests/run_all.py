#!/usr/bin/env python3
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable

HEADLESS = [
    "test_manifest.py",
    "test_scene_dump.py",
    "test_checkpoint.py",
    "test_animation.py",
    "test_modeling.py",
    "test_hardsurface.py",
    "test_mesh_repair.py",
    "test_skinning.py",
    "test_export.py",
    "test_ops_registry.py",
    "test_mcp.py",
    "test_workflow.py",
]
LIVE = ["test_transport.py", "test_screenshot.py", "test_blender_client.py"]


def main():
    live = "--live" in sys.argv
    modules = HEADLESS + (LIVE if live else [])
    failures = []
    skipped = 0
    for module in modules:
        started = time.time()
        proc = subprocess.run([PY, os.path.join(HERE, module)], capture_output=True, text=True, cwd=HERE)
        elapsed = time.time() - started
        lines = (proc.stdout or proc.stderr).strip().splitlines()
        status = "FAIL" if proc.returncode != 0 else ("SKIP" if lines and lines[-1].startswith("SKIP") else "PASS")
        print("%-6s %-26s %6.1fs  %s" % (status, module, elapsed, (lines[-1] if lines else "")[:90]))
        skipped += status == "SKIP"
        if proc.returncode != 0:
            failures.append((module, proc.stdout[-1200:], proc.stderr[-1200:]))
    if failures:
        print("\n%d FAILED:" % len(failures))
        for module, out, err in failures:
            print("=== %s ===\n%s\n%s" % (module, out, err))
        return 1
    print("\nALL PASS (%d modules, %d skipped%s)" % (len(modules), skipped, ", live included" if live else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

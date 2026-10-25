#!/usr/bin/env python3
# Sblendid test runner.
#   .venv/bin/python tests/run_all.py            # headless suite + manifest
#   .venv/bin/python tests/run_all.py --live     # + live tests (GUI Blender)
#
# Mode map:
#   HEADLESS: test_manifest, test_scene_dump, test_checkpoint, test_animation
#   LIVE:     test_transport, test_screenshot   (need GUI Blender / display)

import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PY = sys.executable

HEADLESS = ["test_manifest.py", "test_scene_dump.py", "test_checkpoint.py", "test_animation.py"]
LIVE = ["test_transport.py", "test_screenshot.py"]


def main():
    live = "--live" in sys.argv
    modules = HEADLESS + (LIVE if live else [])
    failures = []
    for mod in modules:
        path = os.path.join(HERE, mod)
        t0 = time.time()
        proc = subprocess.run([PY, path], capture_output=True, text=True)
        dt = time.time() - t0
        status = "PASS" if proc.returncode == 0 else "FAIL"
        tail = (proc.stdout or proc.stderr).strip().splitlines()
        tail = tail[-1] if tail else ""
        print("%-6s %-24s %6.1fs  %s" % (status, mod, dt, tail[:90]))
        if proc.returncode != 0:
            failures.append((mod, proc.stdout[-1200:], proc.stderr[-1200:]))
    if failures:
        print("\n%d FAILED:" % len(failures))
        for mod, out, err in failures:
            print("=== %s ===\n%s\n%s" % (mod, out, err))
        return 1
    print("\nALL PASS (%d modules%s)" % (len(modules), ", live included" if live else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

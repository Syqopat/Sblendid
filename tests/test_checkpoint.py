#!/usr/bin/env python3
# Headless test: checkpoint save → integrity → destructive change → restore proof → retention.
# Run: .venv/bin/python tests/test_checkpoint.py
#
# Mode: HEADLESS.

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
FIXTURE = os.path.join(HERE, "fixtures", "build_fixture.py")
CHECKPOINT = os.path.join(REPO, "scripts", "checkpoint.py")


def run(cmd, **kw):
    proc = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if proc.returncode != 0:
        print("CMD FAILED:", " ".join(map(str, cmd)))
        print("STDOUT:", proc.stdout[-2000:])
        print("STDERR:", proc.stderr[-2000:])
        raise SystemExit(1)
    return proc


def last_json(text):
    """Extract the last JSON object line printed by the checkpoint script."""
    for line in reversed(text.splitlines()):
        line = line.strip()
        if line.startswith('{"status"') or line.startswith('{"checkpoints"') or line.startswith('{"removed"'):
            return json.loads(line)
    raise ValueError("no JSON status line in output:\n" + text[-1500:])


def main():
    with tempfile.TemporaryDirectory() as tmp:
        blend = os.path.join(tmp, "fixture.blend")
        run(["blender", "-b", "--python", FIXTURE, "--", blend])

        # 1. save a verified checkpoint
        proc = run(["blender", "-b", blend, "-P", CHECKPOINT, "--", "save", "pre-destructive"])
        cp = last_json(proc.stdout)
        assert cp["status"] == "ok", cp
        path = cp["result"]["checkpoint"]
        assert os.path.exists(path) and os.path.basename(path).startswith("checkpoint_0001_")
        assert cp["result"]["verify"]["shortfalls"] == {} or not cp["result"]["verify"].get("shortfalls"), cp
        print("checkpoint saved + integrity verified:", os.path.basename(path))

        # 2. destructively wipe the scene and save over the main file
        wipe = ("import bpy\n"
                "for o in list(bpy.data.objects):\n"
                "    bpy.data.objects.remove(o)\n"
                "bpy.ops.wm.save_mainfile()\n")
        run(["blender", "-b", blend, "--python-expr", wipe])

        # 3. restore proof: open the checkpoint in a FRESH process → objects are back
        probe = ("import bpy\n"
                 "print({'objects': sorted(o.name for o in bpy.data.objects)})\n")
        proc = run(["blender", "-b", path, "--python-expr", probe])
        out = [l for l in proc.stdout.splitlines() if "'objects'" in l]
        assert out, proc.stdout[-1500:]
        import ast
        restored = ast.literal_eval(out[0].strip())
        assert {"Rig", "Block", "Camera", "KeyLight"} <= set(restored["objects"]), restored
        print("restore proof: checkpoint opens with full object set")

        # 4. retention: 12 checkpoints → only newest 10 remain
        for n in range(12):
            run(["blender", "-b", blend, "-P", CHECKPOINT, "--", "save", "ret-%d" % n])
        proc = run(["blender", "-b", blend, "-P", CHECKPOINT, "--", "list"])
        listing = last_json(proc.stdout)
        names = [c["slug"] for c in listing["result"]["checkpoints"]]
        assert len(names) == 10, names
        assert "ret-11" in names and "ret-0" not in names, names
        print("retention OK: newest 10 kept (12 created)")

        # 5. restore-last returns newest path
        proc = run(["blender", "-b", blend, "-P", CHECKPOINT, "--", "restore-last"])
        rl = last_json(proc.stdout)
        assert rl["status"] == "ok" and "ret-11" in rl["result"]["path"], rl
        print("restore-last OK:", os.path.basename(rl["result"]["path"]))

    print("PASS test_checkpoint")


if __name__ == "__main__":
    main()

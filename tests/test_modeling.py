#!/usr/bin/env python3
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
BUILD = os.path.join(REPO, "examples", "build_sword.py")


def png_size(path):
    with open(path, "rb") as fh:
        data = fh.read(33)
    w, h = struct.unpack(">II", data[16:24])
    return w, h


def main():
    tmp = tempfile.mkdtemp(prefix="sblendid_model_")
    try:
        proc = subprocess.run(["blender", "-b", "--python", BUILD, "--", tmp],
                              capture_output=True, text=True, timeout=300)
        out = proc.stdout
        if proc.returncode != 0:
            print("BUILD FAILED:", out[-1500:], proc.stderr[-1500:])
            return 1

        m = re.search(r"SWORD OK \| tris=(\d+) dims_cm=\[([\d.]+), ([\d.]+), ([\d.]+)\]", out)
        assert m, "no report line in output:\n" + out[-800:]
        tris = int(m.group(1))
        assert 500 <= tris <= 2500, "tri budget: %d" % tris
        assert float(m.group(4)) > 90, "sword should be ~1m long, got %s" % m.group(4)
        print("report OK: tris=%d dims_cm=[%s, %s, %s]" %
              (tris, m.group(2), m.group(3), m.group(4)))

        blend = os.path.join(tmp, "sword.blend")
        fbx = os.path.join(tmp, "sword.fbx")
        atlas = os.path.join(tmp, "sword_texture.png")
        assert os.path.exists(blend) and os.path.getsize(blend) > 4096
        assert os.path.exists(fbx) and os.path.getsize(fbx) > 4096
        assert os.path.exists(atlas) and os.path.getsize(atlas) > 400
        with open(fbx, "rb") as fh:
            magic = fh.read(20)
        assert b"Kaydara FBX Binary" in magic or magic.startswith(b"Kaydara"), magic
        assert png_size(atlas) == (256, 256), png_size(atlas)
        print("artifacts OK: blend + fbx (binary) + atlas 256x256")

        for name in ("sword_iso.png", "sword_guard.png"):
            p = os.path.join(tmp, name)
            assert os.path.exists(p) and os.path.getsize(p) > 10_000, p
        print("renders OK: iso + guard closeup")

        probe = ("import bpy\n"
                 "me = bpy.data.objects['Sword'].data\n"
                 "zs = [v.co.z for v in me.vertices]\n"
                 "print({'zmin': round(min(zs), 3), 'zmax': round(max(zs), 3)})\n")
        proc = subprocess.run(["blender", "-b", blend, "--python-expr", probe],
                              capture_output=True, text=True)
        line = [l for l in proc.stdout.splitlines() if l.startswith("{'zmin'")][0]
        import ast
        d = ast.literal_eval(line)
        assert abs(d["zmin"] + 0.15) < 0.05 and 0.85 < d["zmax"] < 0.98, d
        print("pivot OK: grip center at Z=0 (zmin=%.2f, zmax=%.2f)" % (d["zmin"], d["zmax"]))

        print("PASS test_modeling")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())

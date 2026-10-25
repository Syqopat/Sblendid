#!/usr/bin/env python3
# Headless test: animation render to MP4 + verification.
# Run: .venv/bin/python tests/test_animation.py
#
# Mode: HEADLESS (EEVEE headless via EGL; falls back to Cycles CPU if no GPU ctx).

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
FIXTURE = os.path.join(HERE, "fixtures", "build_fixture.py")
PREVIEW = os.path.join(REPO, "scripts", "anim_preview.py")
sys.path.insert(0, os.path.join(REPO, "scripts"))


def run(cmd, **kw):
    proc = subprocess.run(cmd, capture_output=True, text=True, **kw)
    return proc


def last_json(text):
    import re
    matches = re.findall(r"\{.*\}", text, re.S)
    if not matches:
        print("NO JSON IN:", text[-2000:])
        raise SystemExit(1)
    return json.loads(matches[-1])


def main():
    from anim_preview import verify_mp4

    with tempfile.TemporaryDirectory() as tmp:
        blend = os.path.join(tmp, "fixture.blend")
        out_mp4 = os.path.join(tmp, "preview.mp4")
        run(["blender", "-b", "--python", FIXTURE, "--", blend])
        assert os.path.exists(blend)

        # 1. try scene engine (EEVEE) headless; fall back to Cycles CPU
        proc = run(["blender", "-b", blend, "-P", PREVIEW, "--",
                    "--out", out_mp4, "--start", "1", "--end", "12", "--res", "25"])
        res = last_json(proc.stdout) if proc.stdout.strip() else {"status": "error", "result": {"message": "no output"}}
        if res["status"] != "ok":
            print("EEVEE headless failed (%s) — retrying with CYCLES" %
                  res["result"].get("message", "?")[:80])
            proc = run(["blender", "-b", blend, "-P", PREVIEW, "--",
                        "--out", out_mp4, "--start", "1", "--end", "12",
                        "--res", "25", "--engine", "CYCLES", "--samples", "8"])
            res = last_json(proc.stdout)
        assert res["status"] == "ok", res
        produced = res["result"]["path"]
        print("rendered:", os.path.basename(produced), res["result"].get("size"), "bytes")

        # 2. independent verification (not trusting the script's own check)
        ok, info = verify_mp4(produced)
        assert ok, info
        assert os.path.dirname(produced) == tmp or os.path.exists(produced)
        print("verify_mp4: ftyp magic + size OK (%s bytes)" % info)

        # 3. verify a broken file is rejected
        broken = os.path.join(tmp, "broken.mp4")
        with open(broken, "wb") as fh:
            fh.write(b"\x00\x00\x00 garbage not mp4")
        ok, why = verify_mp4(broken)
        assert not ok, "verify_mp4 accepted garbage"
        print("verify_mp4 rejects garbage OK")

        # 4. keyframe→fcurve readback via scene_dump (spot-check the animation section)
        dump_script = os.path.join(REPO, "scripts", "scene_dump.py")
        dump_json = os.path.join(tmp, "dump.json")
        run(["blender", "-b", blend, "-P", dump_script, "--",
             "--out", dump_json, "--sections", "animation"])
        with open(dump_json, encoding="utf-8") as fh:
            dump = json.load(fh)
        fc = [f for f in dump["animation"]["Block"]["action"]["fcurves"]
              if f["data_path"] == "location" and f["array_index"] == 0][0]
        assert fc["keys"] == 2 and fc["range"][1] == 30.0, fc
        print("fcurve readback OK: location X, 2 keys, range 1→30")

    print("PASS test_animation")


if __name__ == "__main__":
    main()

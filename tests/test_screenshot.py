#!/usr/bin/env python3
# LIVE test: multi-angle viewport screenshots from a real GUI Blender instance.
# Run: .venv/bin/python tests/test_screenshot.py
#
# Mode: LIVE (spawns a GUI Blender on this machine, talks to it over the
# addon's localhost:9876 protocol, then closes it). Requires a display.

import base64
import glob
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
FIXTURE = os.path.join(HERE, "fixtures", "build_fixture.py")
SCREENSHOT = os.path.join(REPO, "scripts", "screenshot.py")


def wait_port(port=9876, timeout=45):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("localhost", port), timeout=1):
                return True
        except OSError:
            time.sleep(1)
    return False


def exec_code(code, port=9876, timeout=60):
    with socket.create_connection(("localhost", port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        payload = json.dumps({"type": "execute", "code": code, "strict_json": False}) + "\x00"
        sock.sendall(payload.encode("utf-8"))
        buf = b""
        while b"\x00" not in buf:
            chunk = sock.recv(1 << 16)
            if not chunk:
                break
            buf += chunk
    return json.loads(buf.split(b"\x00")[0])


def main():
    tmp = tempfile.mkdtemp(prefix="sblendid_shot_")
    blend = os.path.join(tmp, "fixture.blend")
    shots_dir = os.path.join(tmp, "shots")

    proc = subprocess.run(["blender", "-b", "--python", FIXTURE, "--", blend],
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr[-1500:]

    gui = subprocess.Popen(["blender", blend],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        assert wait_port(), "Blender GUI did not open the MCP port in time"

        # load screenshot.py inside the GUI Blender and call it
        with open(SCREENSHOT, encoding="utf-8") as fh:
            src = fh.read()
        code = (
            src
            + "\nresult = screenshot_angles(%r, angles=['front', 'right', 'top', 'camera'])\n"
            % shots_dir
        )
        res = exec_code(code)
        # the executed code sets `result` to an MCP-style dict, so the addon
        # wraps it once more: res = {"status": "ok", "result": {"status", "result"}}
        inner = res.get("result", {})
        if "shots" not in inner and "status" in inner:
            assert inner["status"] == "ok", json.dumps(inner)[:1500]
            inner = inner["result"]
        else:
            assert res["status"] == "ok", json.dumps(res)[:1500]
        shots = inner["shots"]
        assert len(shots) == 4, shots
        for p in shots:
            assert os.path.exists(p) and os.path.getsize(p) > 5000, (p, os.path.getsize(p))

        # sanity: PNG magic + actual image content (not a black frame set)
        with open(shots[0], "rb") as fh:
            assert fh.read(8) == b"\x89PNG\r\n\x1a\n", "not a PNG"
        print("captured:", [os.path.basename(p) for p in shots])
        sizes = [os.path.getsize(p) for p in shots]
        assert len(set(sizes)) > 1, "all angles produced identical files — view did not rotate?"
        print("angle files differ (view rotation real):", sizes)

        print("PASS test_screenshot (LIVE)")
    finally:
        gui.terminate()
        try:
            gui.wait(timeout=10)
        except subprocess.TimeoutExpired:
            gui.kill()
        # keep artifacts for inspection? no — temp cleanup
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()

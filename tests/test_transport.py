#!/usr/bin/env python3
# LIVE test: transport roundtrip — raw socket + full MCP stdio chain.
# Run: .venv/bin/python tests/test_transport.py   (spawns GUI Blender if needed)
#
# Mode: LIVE (needs GUI Blender for the addon server; background mode skips
# addon autostart by design — see references/bpy-52-notes.md).

import json
import os
import socket
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
BLENDER_MCP = os.path.join(REPO, ".venv", "bin", "blender-mcp")


def wait_port(port=9876, timeout=45):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("localhost", port), timeout=1):
                return True
        except OSError:
            time.sleep(1)
    return False


def exec_code(code, port=9876, timeout=30):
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


def mcp_roundtrip(name, uid):
    import asyncio

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    async def inner():
        params = StdioServerParameters(command=BLENDER_MCP, args=["--transport", "stdio"])
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = await session.list_tools()
                assert len(tools.tools) >= 10, "expected the tool set, got %d" % len(tools.tools)
                res = await session.call_tool("execute_blender_code", {
                    "code": "import bpy\no = bpy.data.objects.get(%r)\n"
                            "result = {'found': o is not None, 'uid': o.session_uid if o else None}\n" % name
                })
                payload = json.loads(res.content[0].text)
                assert payload["status"] == "ok" and payload["result"]["found"], payload
                assert payload["result"]["uid"] == uid, payload
                return len(tools.tools)

    return asyncio.run(inner())


def main():
    gui = None
    try:
        with socket.create_connection(("localhost", 9876), timeout=2):
            print("using already-running Blender")
    except OSError:
        tmp = tempfile.mkdtemp(prefix="sblendid_tr_")
        gui = subprocess.Popen(["blender"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        assert wait_port(), "Blender GUI did not open the MCP port in time"

        # 1. exec roundtrip: create → read
        r1 = exec_code(
            "import bpy\n"
            "bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)\n"
            "bpy.ops.mesh.primitive_cube_add(location=(0, 0, 0))\n"
            "o = bpy.context.view_layer.objects.active\n"
            "o.name = 'TransportCube'\n"
            "result = {'name': o.name, 'uid': o.session_uid}\n")
        assert r1["status"] == "ok", r1
        name, uid = r1["result"]["name"], r1["result"]["uid"]

        # 2. disconnect/reconnect: state persists
        r2 = exec_code("import bpy\nresult = {'names': [o.name for o in bpy.data.objects]}\n")
        assert r2["status"] == "ok" and name in r2["result"]["names"], r2
        print("raw socket exec + reconnect OK (cube uid=%s)" % uid)

        # 3. full MCP stdio chain
        n_tools = mcp_roundtrip(name, uid)
        print("MCP stdio chain OK (%d tools listed)" % n_tools)
        print("PASS test_transport (LIVE)")
        return 0
    finally:
        if gui is not None:
            gui.terminate()
            try:
                gui.wait(timeout=10)
            except subprocess.TimeoutExpired:
                gui.kill()


if __name__ == "__main__":
    sys.exit(main())

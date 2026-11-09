#!/usr/bin/env python3
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SERVER = os.path.join(REPO, "bin", "sblendid-mcp")


def main():
    work = tempfile.mkdtemp(prefix="sblendid_mcp_")
    proc = subprocess.Popen([sys.executable, SERVER], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, env=dict(os.environ, SBLENDID_PORT="1"))
    counter = [0]

    def request(method, params=None):
        counter[0] += 1
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": counter[0], "method": method, "params": params or {}}) + "\n")
        proc.stdin.flush()
        reply = json.loads(proc.stdout.readline())
        assert reply["id"] == counter[0], reply
        return reply

    try:
        init = request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}})
        assert init["result"]["serverInfo"]["name"] == "sblendid", init
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
        proc.stdin.flush()
        tools = request("tools/list")["result"]["tools"]
        names = {t["name"] for t in tools}
        assert {"sblendid_status", "sblendid_op", "sblendid_score", "sblendid_shoot", "sblendid_advance", "sblendid_reopen"} <= names, names
        assert all(t["inputSchema"]["type"] == "object" for t in tools)

        def call(tool, **arguments):
            result = request("tools/call", {"name": tool, "arguments": arguments})["result"]
            return result, json.loads(result["content"][0]["text"])

        _, created = call("sblendid_init", path=work, name="McpGame")
        assert created["data"]["name"] == "McpGame", created
        result, new = call("sblendid_new", project=work, asset="Lamp")
        assert not result["isError"] and new["stage"] == "brief", new
        result, error = call("sblendid_advance", project=work, asset="Lamp")
        assert result["isError"] and "brief" in error["error"], error
        result, error = call("sblendid_setup", project=work, asset="Lamp")
        assert result["isError"] and "not listening" in error["error"], error
        _, listing = call("sblendid_ops", name="extrude")
        assert listing["required"] == ["object", "faces", "distance"], listing
        missing = request("nope")
        assert missing["error"]["code"] == -32601, missing
        print("PASS test_mcp: %d tools, init/new/advance gates/ops over stdio JSON-RPC" % len(tools))
        return 0
    finally:
        proc.stdin.close()
        proc.wait(timeout=10)
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())

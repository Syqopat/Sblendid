import json
import socket
import sys
import traceback

import bpy

port = int(sys.argv[sys.argv.index("--") + 1])
server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind(("127.0.0.1", port))
server.listen(4)
print("SBLENDID_TEST_SERVER_READY", flush=True)
running = True
while running:
    conn, _ = server.accept()
    with conn:
        data = b""
        while not data.endswith(b"\0"):
            chunk = conn.recv(65536)
            if not chunk:
                break
            data += chunk
        if not data:
            continue
        request = json.loads(data.rstrip(b"\0").decode("utf-8"))
        if request.get("type") == "quit":
            conn.sendall(b'{"status": "ok", "result": {}}\0')
            break
        scope = {"__name__": "sblendid_test"}
        try:
            exec(compile(request["code"], "<sblendid>", "exec"), scope)
            reply = {"status": "ok", "result": scope.get("result")}
        except Exception as error:
            reply = {"status": "error", "message": "%s: %s" % (type(error).__name__, error), "traceback": traceback.format_exc()[-2000:]}
        conn.sendall((json.dumps(reply, default=str) + "\0").encode("utf-8"))
server.close()

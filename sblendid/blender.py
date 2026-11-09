import json
import os
import socket

PACKAGE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(PACKAGE)
SCRIPTS = os.path.join(REPO, "scripts") if os.path.isdir(os.path.join(REPO, "scripts")) else os.path.join(PACKAGE, "runtime")
RUNTIME = ("hardsurface.py", "boxmodel.py", "printed.py", "checks.py", "capture.py")
_SOURCES = {}


class BlenderError(RuntimeError):
    pass


def host():
    return os.environ.get("SBLENDID_HOST", "127.0.0.1")


def port():
    return int(os.environ.get("SBLENDID_PORT", "9876"))


def is_listening():
    try:
        with socket.create_connection((host(), port()), timeout=1):
            return True
    except OSError:
        return False


def source(name):
    path = os.path.join(SCRIPTS, name)
    stamp = os.path.getmtime(path)
    cached = _SOURCES.get(name)
    if not cached or cached[0] != stamp:
        with open(path, encoding="utf-8") as handle:
            _SOURCES[name] = (stamp, handle.read())
    return _SOURCES[name][1]


def execute(code, timeout=900):
    payload = json.dumps({"type": "execute", "code": code, "strict_json": False}) + "\0"
    try:
        conn = socket.create_connection((host(), port()), timeout=timeout)
    except OSError as error:
        raise BlenderError("Blender is not listening on %s:%d (%s). Start Blender with the Blender Lab MCP add-on." % (host(), port(), error))
    with conn:
        conn.sendall(payload.encode("utf-8"))
        data = b""
        while not data.endswith(b"\0"):
            chunk = conn.recv(65536)
            if not chunk:
                break
            data += chunk
    if not data:
        raise BlenderError("Blender closed the connection without a reply")
    return json.loads(data.rstrip(b"\0").decode("utf-8"))


def call(expression, args=None, libs=RUNTIME, timeout=900):
    parts = ["__name__ = 'sblendid_runtime'"] + [source(name) for name in libs]
    parts.append("import json as _sb_json\n_sb_args = _sb_json.loads(%r)\nresult = {'value': %s}" % (json.dumps(args or {}), expression))
    reply = execute("\n\n".join(parts), timeout=timeout)
    if reply.get("status") != "ok":
        message = reply.get("message") or reply.get("error") or json.dumps(reply)[:2000]
        raise BlenderError(message)
    result = reply.get("result") or {}
    return result.get("value", result)

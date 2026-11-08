#!/usr/bin/env python3
import argparse
import json
import os
import socket
import sys

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = int(os.environ.get("SBLENDID_PORT", "9876"))


class BlenderError(RuntimeError):
    pass


def execute(code, host=DEFAULT_HOST, port=DEFAULT_PORT, timeout=600):
    payload = json.dumps({"type": "execute", "code": code, "strict_json": False}) + "\0"
    with socket.create_connection((host, port), timeout=timeout) as conn:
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


def run(code, **kwargs):
    reply = execute(code, **kwargs)
    if reply.get("status") != "ok":
        raise BlenderError(reply.get("message", "unknown error"))
    return reply.get("result", {})


def load_sources(paths):
    parts = []
    for path in paths:
        with open(path, encoding="utf-8") as handle:
            parts.append(handle.read())
    return "\n\n".join(parts)


def is_listening(host=DEFAULT_HOST, port=DEFAULT_PORT):
    try:
        with socket.create_connection((host, port), timeout=1):
            return True
    except OSError:
        return False


def main(argv):
    parser = argparse.ArgumentParser(description="Run Python inside a live Blender through the Blender Lab MCP add-on socket.")
    parser.add_argument("files", nargs="*", help="Python files sent first, in order (libraries, then your script).")
    parser.add_argument("-c", "--code", default="", help="Code appended after the files, usually a call line that sets result.")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--timeout", type=float, default=600)
    parser.add_argument("--ping", action="store_true", help="Only report whether the socket is listening.")
    args = parser.parse_args(argv)

    if args.ping:
        listening = is_listening(args.host, args.port)
        print(json.dumps({"listening": listening, "host": args.host, "port": args.port}))
        return 0 if listening else 1

    code = load_sources(args.files)
    if args.code:
        code = code + "\n" + args.code
    if not code.strip():
        code = sys.stdin.read()
    reply = execute(code, host=args.host, port=args.port, timeout=args.timeout)
    print(json.dumps(reply, indent=1, default=str))
    return 0 if reply.get("status") == "ok" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

import base64
import json
import os
import sys
import traceback

from . import __version__, commands
from .blender import BlenderError
from .store import CommandError

PROTOCOL = "2025-06-18"

S = {"type": "string"}
N = {"type": "number"}
B = {"type": "boolean"}
O = {"type": "object"}
PROJECT = {"type": "string", "description": "project folder; default searches upwards from the server's folder or SBLENDID_PROJECT"}


def schema(properties, required=()):
    props = dict(properties, project=PROJECT)
    return {"type": "object", "properties": props, "required": list(required)}


TOOLS = {
    "sblendid_status": ("Project overview, or one asset's stage, gates, detail target and next steps. Call this first and after every step.",
                        schema({"asset": S}), lambda a: commands.status(a.get("asset"), a.get("project"))),
    "sblendid_init": ("Create a Sblendid project for a game (player camera, engine limits).",
                      schema({"path": S, "name": S, "engine": S, "eye_height": N, "distance": N, "yaw": N}, ["name"]),
                      lambda a: commands.init(a.get("path") or a.get("project"), a["name"], a.get("engine", "roblox"), a.get("eye_height"), a.get("distance"), a.get("yaw"))),
    "sblendid_project": ("Change project settings with dotted keys, e.g. {\"camera.eye_height\": 0.1}.",
                         schema({"updates": O}, ["updates"]), lambda a: commands.project_set(a.get("project"), a["updates"])),
    "sblendid_new": ("Start a new asset at the brief stage. Follow the returned notice: you score references and set the target yourself.",
                     schema({"asset": S, "kind": S, "blend": S}, ["asset"]),
                     lambda a: commands.new(a["asset"], a.get("kind", "prop"), a.get("blend"), a.get("project"))),
    "sblendid_brief": ("Record brief answers (purpose, style, size, interaction) and, with a reason, the detail target.",
                       schema({"asset": S, "fields": O, "detail_target": N, "reason": S}, ["asset"]),
                       lambda a: commands.brief(a["asset"], a.get("fields"), a.get("detail_target"), a.get("reason"), a.get("project"))),
    "sblendid_setup": ("Open or create the asset's .blend in the user's live Blender.",
                       schema({"asset": S, "fresh": B}, ["asset"]), lambda a: commands.setup(a["asset"], a.get("fresh", False), a.get("project"))),
    "sblendid_ops": ("List modelling ops, or one op's parameters and the face selector language.",
                     schema({"name": S}), lambda a: commands.ops_list(a.get("name"))),
    "sblendid_op": ("Run one modelling op live in Blender (primitive, extrude, inset, loop_cut, scale, bevel_edges, cut, finish, print_texture, ...).",
                    schema({"asset": S, "name": S, "args": O}, ["asset", "name"]),
                    lambda a: commands.op(a["asset"], a["name"], a.get("args"), a.get("project"))),
    "sblendid_custom": ("Escape hatch: run custom bpy code when no op fits. Logged and flagged; give a real reason.",
                        schema({"asset": S, "reason": S, "code": S}, ["asset", "reason", "code"]),
                        lambda a: commands.custom(a["asset"], a["reason"], a["code"], a.get("project"))),
    "sblendid_custom_report": ("Why custom code was needed across the project (tool gaps).", schema({}), lambda a: commands.custom_report(a.get("project"))),
    "sblendid_shoot": ("Settled viewport screenshots. Presets: three_quarter, front, side, back, top, game (player camera), open:<preset>, close:<Part> (one part framed from the player's direction).",
                       schema({"asset": S, "views": {"type": "array", "items": {}}, "settle": N, "include_images": B}, ["asset"]),
                       lambda a: commands.shoot(a["asset"], a.get("views"), a.get("project"), int(a.get("settle", 64)))),
    "sblendid_check": ("Run the current stage's automatic checks (or named ones).",
                       schema({"asset": S, "names": {"type": "array", "items": S}}, ["asset"]),
                       lambda a: commands.check(a["asset"], a.get("names"), a.get("project"))),
    "sblendid_checkpoint": ("Save a verified checkpoint of the .blend.", schema({"asset": S, "slug": S}, ["asset"]),
                            lambda a: commands.checkpoint(a["asset"], a.get("slug"), a.get("project"))),
    "sblendid_score": ("Without parts: the score sheet, target, references and shots. With parts {form, secondary, fine, surface}: record a detail score.",
                       schema({"asset": S, "parts": O, "notes": S}, ["asset"]),
                       lambda a: commands.score(a["asset"], a.get("parts"), a.get("notes"), a.get("project"))),
    "sblendid_ref_add": ("Add or replace a detail reference for the game, scored by you.",
                         schema({"name": S, "parts": O, "headline": N, "images": {"type": "array", "items": S}, "notes": S, "asset": S}, ["name"]),
                         lambda a: commands.ref_add(a["name"], a.get("parts"), a.get("headline"), a.get("images"), a.get("notes"), a.get("asset"), a.get("project"))),
    "sblendid_ref_list": ("List the game's detail references.", schema({}), lambda a: commands.ref_list(a.get("project"))),
    "sblendid_ref_remove": ("Remove a detail reference.", schema({"name": S}, ["name"]), lambda a: commands.ref_remove(a["name"], a.get("project"))),
    "sblendid_approve": ("Record the user's approval of the current stage. Only after the user said yes in chat.",
                         schema({"asset": S, "note": S}, ["asset", "note"]), lambda a: commands.approve(a["asset"], a["note"], a.get("project"))),
    "sblendid_advance": ("Move to the next stage when every gate is open.", schema({"asset": S}, ["asset"]),
                         lambda a: commands.advance(a["asset"], a.get("project"))),
    "sblendid_reopen": ("Take an asset back to an earlier stage with a reason. Required before changing a done asset; that stage's gates and approval run again.",
                        schema({"asset": S, "stage": S, "reason": S}, ["asset", "stage", "reason"]),
                        lambda a: commands.reopen(a["asset"], a["stage"], a["reason"], a.get("project"))),
    "sblendid_export": ("Engine export (GLB, front -Z) and preview renders, headless on a copy. Files are named after the asset's .blend file.",
                        schema({"asset": S, "previews": B}, ["asset"]), lambda a: commands.export(a["asset"], a.get("previews", True), a.get("project"))),
    "sblendid_log": ("The asset's step log.", schema({"asset": S, "tail": N}, ["asset"]),
                     lambda a: commands.log(a["asset"], int(a.get("tail", 20)), a.get("project"))),
}


def tool_list():
    return [{"name": name, "description": desc, "inputSchema": spec} for name, (desc, spec, _) in TOOLS.items()]


def call_tool(name, arguments):
    if name not in TOOLS:
        return {"content": [{"type": "text", "text": "unknown tool %s" % name}], "isError": True}
    try:
        result = TOOLS[name][2](arguments or {})
    except (CommandError, BlenderError, KeyError, ValueError) as error:
        return {"content": [{"type": "text", "text": json.dumps({"error": str(error)}, ensure_ascii=False)}], "isError": True}
    content = [{"type": "text", "text": json.dumps(result, ensure_ascii=False, default=str)}]
    if name == "sblendid_shoot" and arguments.get("include_images", True):
        for shot in result.get("shots", []):
            path = shot.get("path")
            if path and os.path.exists(path):
                with open(path, "rb") as handle:
                    content.append({"type": "image", "data": base64.b64encode(handle.read()).decode("ascii"), "mimeType": "image/png"})
    return {"content": content, "isError": False}


def handle(message):
    method = message.get("method")
    params = message.get("params") or {}
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", PROTOCOL), "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "sblendid", "version": __version__},
                "instructions": "Sblendid manages Blender modelling stage by stage. Call sblendid_status first; follow its gates and 'next' hints. Model only through sblendid_op; use sblendid_custom only when no op fits."}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": tool_list()}
    if method == "tools/call":
        return call_tool(params.get("name"), params.get("arguments") or {})
    raise LookupError(method)


def serve(stdin=None, stdout=None):
    stdin = stdin or sys.stdin
    stdout = stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if "id" not in message:
            continue
        try:
            reply = {"jsonrpc": "2.0", "id": message["id"], "result": handle(message)}
        except LookupError as error:
            reply = {"jsonrpc": "2.0", "id": message["id"], "error": {"code": -32601, "message": "method not found: %s" % error}}
        except Exception as error:
            reply = {"jsonrpc": "2.0", "id": message["id"], "error": {"code": -32603, "message": str(error), "data": traceback.format_exc()[-1500:]}}
        stdout.write(json.dumps(reply, ensure_ascii=False, default=str) + "\n")
        stdout.flush()


def main():
    serve()
    return 0


if __name__ == "__main__":
    sys.exit(main())

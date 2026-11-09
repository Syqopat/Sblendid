import argparse
import json
import os
import sys

from . import __version__, commands
from .blender import BlenderError
from .store import CommandError


def parse_value(text):
    try:
        return json.loads(text)
    except ValueError:
        return text


def parse_pairs(pairs):
    out = {}
    for pair in pairs or []:
        key, sep, value = pair.partition("=")
        if not sep:
            raise CommandError("expected key=value, got %r" % pair)
        out[key.strip()] = parse_value(value)
    return out


def split_list(text):
    return [t.strip() for t in text.split(",") if t.strip()] if text else None


def build_parser():
    parser = argparse.ArgumentParser(prog="sblendid", description="Model game assets in Blender like a professional modeller, managed stage by stage.")
    parser.add_argument("--version", action="version", version="sblendid " + __version__)
    parser.add_argument("--project", help="project folder (default: search upwards from the current folder)")
    parser.add_argument("--port", type=int, help="Blender add-on port (default 9876 or SBLENDID_PORT)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="create a project for one game")
    p.add_argument("--name", required=True)
    p.add_argument("--dir", default=None)
    p.add_argument("--engine", default="roblox")
    p.add_argument("--eye-height", type=float)
    p.add_argument("--distance", type=float)
    p.add_argument("--yaw", type=float)
    p.add_argument("--tri-limit", type=int, default=20000)

    p = sub.add_parser("project", help="change project settings, e.g. --set camera.eye_height=0.1")
    p.add_argument("--set", nargs="+", default=[])

    p = sub.add_parser("status", help="project overview, or one asset's stage, gates and next steps")
    p.add_argument("asset", nargs="?")

    p = sub.add_parser("new", help="start a new asset at the brief stage")
    p.add_argument("asset")
    p.add_argument("--kind", default="prop")
    p.add_argument("--blend")

    p = sub.add_parser("brief", help="record brief answers and the detail target")
    p.add_argument("asset")
    p.add_argument("--set", nargs="+", default=[])
    p.add_argument("--detail-target", type=float)
    p.add_argument("--reason")

    p = sub.add_parser("setup", help="open or create the asset's .blend in the live Blender")
    p.add_argument("asset")
    p.add_argument("--fresh", action="store_true")

    p = sub.add_parser("op", help="run one modelling op live, e.g. op Oven extrude object=Body faces='side:-y and largest' distance=-0.02")
    p.add_argument("asset")
    p.add_argument("name")
    p.add_argument("pairs", nargs="*")
    p.add_argument("--json", help="arguments as one JSON object")

    p = sub.add_parser("ops", help="list ops, or show one op's parameters")
    p.add_argument("name", nargs="?")

    p = sub.add_parser("custom", help="escape hatch: run custom bpy code, logged and flagged")
    p.add_argument("asset")
    p.add_argument("--reason", required=True)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--file")
    group.add_argument("--code")

    sub.add_parser("custom-report", help="why custom code was needed, grouped (tool gaps)")

    p = sub.add_parser("shoot", help="settled viewport screenshots: presets three_quarter, front, side, back, top, game, open:<preset>, close:<Part>")
    p.add_argument("asset")
    p.add_argument("--views", default="three_quarter,game")
    p.add_argument("--view", action="append", default=[], help='custom view JSON {"name":..,"view":[yaw,pitch,distance,[x,y,z]]}')
    p.add_argument("--settle", type=int, default=64)

    p = sub.add_parser("check", help="run the current stage's automatic checks")
    p.add_argument("asset")
    p.add_argument("--names")

    p = sub.add_parser("checkpoint", help="save a verified checkpoint of the .blend")
    p.add_argument("asset")
    p.add_argument("--slug")

    p = sub.add_parser("score", help="without --parts: the score sheet; with --parts: record a detail score")
    p.add_argument("asset")
    p.add_argument("--parts")
    p.add_argument("--notes")

    ref = sub.add_parser("ref", help="detail references of the game").add_subparsers(dest="ref_command", required=True)
    p = ref.add_parser("add")
    p.add_argument("name")
    p.add_argument("--parts")
    p.add_argument("--headline", type=float)
    p.add_argument("--images")
    p.add_argument("--notes")
    p.add_argument("--asset")
    ref.add_parser("list")
    p = ref.add_parser("remove")
    p.add_argument("name")

    p = sub.add_parser("approve", help="record the user's approval of the current stage")
    p.add_argument("asset")
    p.add_argument("--note", required=True)

    p = sub.add_parser("advance", help="move to the next stage when every gate is open")
    p.add_argument("asset")

    p = sub.add_parser("reopen", help="take an asset back to an earlier stage, e.g. a done asset that needs changes")
    p.add_argument("asset")
    p.add_argument("--stage", required=True)
    p.add_argument("--reason", required=True)

    p = sub.add_parser("export", help="engine export and preview renders, headless on a copy; named after the .blend file")
    p.add_argument("asset")
    p.add_argument("--no-previews", action="store_true")

    p = sub.add_parser("log", help="the asset's step log")
    p.add_argument("asset")
    p.add_argument("--tail", type=int, default=20)
    return parser


def dispatch(args):
    project = args.project
    c = args.command
    if c == "init":
        return commands.init(args.dir or project, args.name, args.engine, args.eye_height, args.distance, args.yaw, args.tri_limit)
    if c == "project":
        return commands.project_set(project, parse_pairs(args.set))
    if c == "status":
        return commands.status(args.asset, project)
    if c == "new":
        return commands.new(args.asset, args.kind, args.blend, project)
    if c == "brief":
        return commands.brief(args.asset, parse_pairs(args.set), args.detail_target, args.reason, project)
    if c == "setup":
        return commands.setup(args.asset, args.fresh, project)
    if c == "op":
        values = json.loads(args.json) if args.json else {}
        values.update(parse_pairs(args.pairs))
        return commands.op(args.asset, args.name, values, project)
    if c == "ops":
        return commands.ops_list(args.name)
    if c == "custom":
        code = open(args.file, encoding="utf-8").read() if args.file else args.code
        return commands.custom(args.asset, args.reason, code, project)
    if c == "custom-report":
        return commands.custom_report(project)
    if c == "shoot":
        views = split_list(args.views) or []
        views += [json.loads(v) for v in args.view]
        return commands.shoot(args.asset, views, project, args.settle)
    if c == "check":
        return commands.check(args.asset, split_list(args.names), project)
    if c == "checkpoint":
        return commands.checkpoint(args.asset, args.slug, project)
    if c == "score":
        return commands.score(args.asset, args.parts, args.notes, project)
    if c == "ref":
        if args.ref_command == "add":
            return commands.ref_add(args.name, args.parts, args.headline, split_list(args.images), args.notes, args.asset, project)
        if args.ref_command == "list":
            return commands.ref_list(project)
        return commands.ref_remove(args.name, project)
    if c == "approve":
        return commands.approve(args.asset, args.note, project)
    if c == "advance":
        return commands.advance(args.asset, project)
    if c == "reopen":
        return commands.reopen(args.asset, args.stage, args.reason, project)
    if c == "export":
        return commands.export(args.asset, not args.no_previews, project)
    if c == "log":
        return commands.log(args.asset, args.tail, project)
    raise CommandError("unknown command %s" % c)


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.port:
        os.environ["SBLENDID_PORT"] = str(args.port)
    try:
        result = dispatch(args)
    except (CommandError, BlenderError) as error:
        print(json.dumps({"error": str(error)}, indent=2, ensure_ascii=False))
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())

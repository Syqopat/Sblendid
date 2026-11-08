import glob
import hashlib
import json
import os
import shutil
import statistics
import subprocess
import tempfile

from . import blender, ops, scoring, stages
from .store import Asset, CommandError, Project, now

REFERENCE_NOTICE = (
    "Sblendid gives every model a detail score (1-10 with four parts) so all assets of this game sit at the same level. "
    "Tell the user this, and ask whether they want to score existing assets themselves as references "
    "('sblendid ref add ... --scorer user'). If their request already says, follow it. "
    "If they do not want to, score the existing assets yourself ('--scorer ai'). "
    "If there are no other assets yet, set the target from the brief ('brief --detail-target N --target-by ai --reason ...'). "
    "Whatever the user explicitly asks for wins over any score."
)


def _project(path=None):
    return Project.find(path)


def _asset(name, path=None):
    project = _project(path)
    return project, project.asset(name)


def _stage_summary(project, asset):
    key = asset.data["stage"]
    if key == "done":
        return {"stage": "done"}
    info = stages.stage(key)
    gate_list = stages.gates(project, asset)
    return {"stage": key, "title": info["title"], "goal": info["goal"], "gates": gate_list,
            "ready": all(g["ok"] for g in gate_list), "todo": [g["gate"] for g in gate_list if not g["ok"]]}


def init(path, name, engine="roblox", eye_height=None, distance=None, yaw=None, tri_limit=20000):
    camera = {k: v for k, v in {"eye_height": eye_height, "distance": distance, "yaw": yaw}.items() if v is not None}
    project = Project.create(path or os.getcwd(), name, engine, camera, tri_limit)
    return {"project": project.root, "data": project.data,
            "next": "Set the player camera if the player is not a standing human ('project --set camera.eye_height=...'), then 'new <Asset>'."}


def project_set(path=None, updates=None):
    project = _project(path)
    for key, value in (updates or {}).items():
        target = project.data
        parts = key.split(".")
        for part in parts[:-1]:
            target = target.setdefault(part, {})
        target[parts[-1]] = value
    project.save()
    return {"project": project.root, "data": {k: v for k, v in project.data.items() if k != "references"}}


def status(asset=None, path=None):
    project = _project(path)
    out = {"project": project.data["name"], "root": project.root, "engine": project.data["engine"],
           "camera": project.data["camera"], "blender_listening": blender.is_listening()}
    if asset is None:
        out["assets"] = []
        for name in project.asset_names():
            item = project.asset(name)
            out["assets"].append({"name": name, "stage": item.data["stage"], "ops": item.data["ops"]})
        out["references"] = [{"name": r["name"], "headline": r["score"]["headline"], "scorer": r["scorer"]} for r in project.data["references"]]
        return out
    item = project.asset(asset)
    goal = scoring.target(project, item)
    out.update({"asset": item.name, "kind": item.data["kind"], "blend": item.data["blend"], "ops": item.data["ops"],
                "brief": item.data["brief"], "detail_target": goal, "custom_code_runs": len(item.customs())})
    out.update(_stage_summary(project, item))
    scores = [s for rec in item.data["stages"].values() for s in rec.get("scores", [])]
    if scores:
        out["last_score"] = scores[-1]
    if goal["value"] is None:
        out["notice"] = REFERENCE_NOTICE
    return out


def new(name, kind="prop", blend=None, path=None):
    project = _project(path)
    blend = blend or os.path.join(project.root, name, name + ".blend")
    item = Asset.create(project, name, kind, blend)
    refs = project.data["references"]
    return {"asset": item.name, "blend": item.data["blend"], "stage": "brief", "notice": REFERENCE_NOTICE,
            "references": [{"name": r["name"], "headline": r["score"]["headline"], "scorer": r["scorer"]} for r in refs],
            "brief_needs": list(stages.BRIEF_KEYS),
            "next": "Ask the user the brief questions (each with a recommended option), record them with 'brief', settle the detail target, show the brief and get approval."}


def brief(asset, fields=None, detail_target=None, target_by=None, reason=None, references_mode=None, path=None):
    project, item = _asset(asset, path)
    item.data["brief"].update(fields or {})
    detail = item.data["detail"]
    if detail_target is not None:
        if target_by not in ("user", "ai"):
            raise CommandError("--target-by must be 'user' (the user asked for it) or 'ai' (your judgement)")
        if not 1 <= float(detail_target) <= 10:
            raise CommandError("detail target is 1-10")
        if target_by == "ai" and not reason:
            raise CommandError("an ai target needs --reason")
        detail.update({"target": float(detail_target), "target_by": target_by, "target_reason": reason})
    if references_mode is not None:
        if references_mode not in ("user", "ai", "none"):
            raise CommandError("references mode is user, ai or none")
        detail["references_mode"] = references_mode
    item.save()
    return {"brief": item.data["brief"], "detail": detail, "target": scoring.target(project, item),
            **_stage_summary(project, item)}


def _bump(item, record):
    item.data["ops"] += 1
    record.update({"n": item.data["ops"], "stage": item.data["stage"], "at": now()})
    item.log_step(record)
    item.save()


def setup(asset, fresh=False, path=None):
    project, item = _asset(asset, path)
    result = blender.call("run_op('setup', _sb_args)", {"asset": item.name, "blend_path": item.data["blend"], "fresh": fresh})
    item.data["setup"] = True
    _bump(item, {"op": "setup", "args": {"fresh": fresh}, "result": result})
    return {"result": result, **_stage_summary(project, item)}


def op(asset, name, args=None, path=None):
    project, item = _asset(asset, path)
    if name not in ops.OPS:
        raise CommandError("unknown op %r; run 'sblendid ops' for the list" % name)
    args = dict(args or {})
    missing = [k for k in ops.OPS[name]["required"] if k not in args]
    if missing:
        raise CommandError("op %s needs %s" % (name, ", ".join(missing)))
    unknown = [k for k in args if k not in ops.OPS[name]["params"]]
    if unknown:
        raise CommandError("op %s does not take %s; it takes %s" % (name, ", ".join(unknown), ", ".join(ops.OPS[name]["params"])))
    if not item.data.get("setup"):
        raise CommandError("run 'setup %s' first so the asset's .blend is open" % item.name)
    args["asset"] = item.name
    result = blender.call("run_op(%r, _sb_args)" % name, args)
    if name not in ops.READ_ONLY:
        _bump(item, {"op": name, "args": {k: v for k, v in args.items() if k != "asset"}, "result": result})
    return {"op": name, "result": result, "ops": item.data["ops"]}


def ops_list(name=None):
    if name:
        if name not in ops.OPS:
            raise CommandError("unknown op %r" % name)
        return {"op": name, **ops.OPS[name], "selectors": ops.SELECTORS}
    return {"ops": {k: v["help"] for k, v in ops.OPS.items()}, "selectors": ops.SELECTORS,
            "detail": "'sblendid ops <name>' shows the parameters of one op"}


def custom(asset, reason, code, path=None):
    project, item = _asset(asset, path)
    if not reason or len(reason.strip()) < 10:
        raise CommandError("custom code needs a real --reason: which Sblendid op is missing and why")
    digest = hashlib.sha256(code.encode("utf-8")).hexdigest()[:12]
    result = blender.call("run_custom(_sb_args['code'])", {"code": code})
    item.log_custom({"at": now(), "stage": item.data["stage"], "reason": reason.strip(), "sha": digest, "code": code})
    _bump(item, {"op": "custom", "reason": reason.strip(), "sha": digest, "result": result})
    return {"result": result, "flagged": True,
            "notice": "Custom code is logged. If Sblendid lacks this tool, say so to the user; repeated reasons become new ops."}


def custom_report(path=None):
    project = _project(path)
    rows = project.custom_log()
    reasons = {}
    for row in rows:
        reasons.setdefault(row["reason"], []).append({"asset": row["asset"], "stage": row["stage"], "sha": row["sha"]})
    return {"runs": len(rows), "reasons": [{"reason": r, "count": len(v), "uses": v} for r, v in sorted(reasons.items(), key=lambda kv: -len(kv[1]))]}


def shoot(asset, views=None, path=None, settle=64):
    project, item = _asset(asset, path)
    views = views or ["three_quarter", "game"]
    parsed = []
    for view in views:
        if isinstance(view, dict):
            parsed.append(view)
        elif view.startswith("open:"):
            preset = view.split(":", 1)[1]
            parsed.append({"name": "open_" + preset, "view": preset, "open": True})
        else:
            parsed.append(view)
    directory = item.shots_dir()
    result = blender.call("shoot_many(_sb_args['asset'], _sb_args['dir'], _sb_args['views'], _sb_args['camera'], _sb_args['settle'], moving_parts(_sb_args['asset']))",
                          {"asset": item.name, "dir": directory, "views": parsed, "camera": project.data["camera"], "settle": settle})
    record = item.stage_record()
    for shot in result["shots"]:
        record["shots"].append({"name": shot["name"], "path": shot["path"], "view": shot["view"], "at_op": item.data["ops"], "at": now()})
    item.save()
    return {"shots": result["shots"], "look": "Open every image and judge it before showing the user.", **_stage_summary(project, item)}


def check(asset, names=None, path=None):
    project, item = _asset(asset, path)
    if not names:
        key = item.data["stage"]
        names = stages.stage(key)["needs"].get("checks") if key != "done" else None
        names = names or ["naming", "overlap", "finish", "manifold", "loose", "normals", "tri_limit", "materials", "uv", "motion"]
    result = blender.call("run_checks(_sb_args['asset'], _sb_args['names'], _sb_args['limit'])",
                          {"asset": item.name, "names": names, "limit": project.data["tri_limit"]})
    record = item.stage_record()
    record["checks"] = {"at_op": item.data["ops"], "at": now(), "results": result["checks"], "metrics": result["metrics"]}
    item.save()
    failing = [k for k, v in result["checks"].items() if not v["ok"]]
    return {"checks": result["checks"], "metrics": result["metrics"], "failing": failing, **_stage_summary(project, item)}


def checkpoint(asset, slug=None, path=None):
    project, item = _asset(asset, path)
    slug = slug or item.data["stage"]
    result = blender.call("cp_save(_sb_args['slug'])", {"slug": slug}, libs=("checkpoint.py",))
    if result.get("status") != "ok":
        raise CommandError("checkpoint failed: %s" % json.dumps(result.get("result"))[:800])
    record = item.stage_record()
    record["checkpoints"].append({"path": result["result"]["checkpoint"], "at_op": item.data["ops"], "at": now()})
    item.save()
    return {"checkpoint": result["result"]["checkpoint"], **_stage_summary(project, item)}


def _parse_parts(parts):
    if isinstance(parts, dict):
        return {k: float(v) for k, v in parts.items()}
    out = {}
    for chunk in str(parts).split(","):
        key, _, value = chunk.partition("=")
        out[key.strip()] = float(value)
    return out


def score(asset, parts=None, scorer="ai", notes=None, path=None):
    project, item = _asset(asset, path)
    goal = scoring.target(project, item)
    if parts is None:
        record = item.stage_record()
        latest = {}
        for shot in record["shots"]:
            if shot["at_op"] == item.data["ops"]:
                latest[shot["name"]] = shot["path"]
        metrics = None
        if blender.is_listening():
            metrics = blender.call("metrics(_sb_args['asset'])", {"asset": item.name})
        return {"sheet": scoring.sheet(), "target": goal, "shots": latest, "metrics": metrics,
                "references": project.data["references"],
                "next": "Look at the shots and the reference images, then record: score %s --parts form=..,secondary=..,fine=..,surface=.. --notes '...'" % item.name}
    values = _parse_parts(parts)
    try:
        headline = scoring.headline(values)
    except ValueError as error:
        raise CommandError(str(error))
    if not notes:
        raise CommandError("a score needs --notes: one sentence per part saying why")
    verdict = scoring.verdict(headline, goal["value"], project.data["detail_tolerance"])
    record = {"headline": headline, "parts": values, "scorer": scorer, "notes": notes, "target": goal["value"],
              "verdict": verdict, "at_op": item.data["ops"], "at": now()}
    item.stage_record()["scores"].append(record)
    item.save()
    return {"score": record, **_stage_summary(project, item)}


def ref_add(name, parts=None, headline=None, scorer="ai", images=None, notes=None, asset=None, path=None):
    project = _project(path)
    if scorer not in ("user", "ai"):
        raise CommandError("scorer is user or ai")
    if parts is not None:
        values = _parse_parts(parts)
        try:
            value = scoring.headline(values)
        except ValueError as error:
            raise CommandError(str(error))
    elif headline is not None:
        values, value = None, scoring.half_steps(headline)
    else:
        raise CommandError("a reference needs --parts (preferred) or --headline")
    missing = [p for p in (images or []) if not os.path.exists(p)]
    if missing:
        raise CommandError("image not found: %s" % ", ".join(missing))
    refs = [r for r in project.data["references"] if r["name"] != name]
    refs.append({"name": name, "asset": asset, "score": {"headline": value, "parts": values}, "scorer": scorer,
                 "images": [os.path.abspath(p) for p in (images or [])], "notes": notes, "at": now()})
    project.data["references"] = refs
    project.save()
    return {"references": refs, "median": statistics.median(r["score"]["headline"] for r in refs)}


def ref_list(path=None):
    return {"references": _project(path).data["references"]}


def ref_remove(name, path=None):
    project = _project(path)
    before = len(project.data["references"])
    project.data["references"] = [r for r in project.data["references"] if r["name"] != name]
    if len(project.data["references"]) == before:
        raise CommandError("no reference named %r" % name)
    project.save()
    return {"references": project.data["references"]}


def approve(asset, note, path=None):
    project, item = _asset(asset, path)
    if not note or len(note.strip()) < 3:
        raise CommandError("approval needs --note with what the user said")
    item.stage_record()["approval"] = {"note": note.strip(), "at_op": item.data["ops"], "at": now()}
    item.save()
    return _stage_summary(project, item)


def advance(asset, path=None):
    project, item = _asset(asset, path)
    summary = _stage_summary(project, item)
    if summary["stage"] == "done":
        raise CommandError("asset is done")
    if not summary["ready"]:
        raise CommandError("stage %s is not finished; open gates: %s" % (summary["stage"], json.dumps([g for g in summary["gates"] if not g["ok"]], default=str)))
    previous = item.data["stage"]
    item.data["stage"] = stages.next_key(previous)
    item.data["history"].append({"stage": item.data["stage"], "at": now(), "from": previous})
    item.save()
    return {"from": previous, **_stage_summary(project, item)}


def export(asset, previews=True, path=None, blender_binary=None):
    project, item = _asset(asset, path)
    if not item.data.get("setup"):
        raise CommandError("asset has no .blend yet")
    blender.call("run_op('save', _sb_args)", {"asset": item.name})
    source_blend = item.data["blend"]
    out_dir = os.path.dirname(source_blend)
    glb = os.path.join(out_dir, item.name + ".glb")
    work = tempfile.mkdtemp(prefix="sblendid_export_")
    try:
        copy = os.path.join(work, os.path.basename(source_blend))
        shutil.copy2(source_blend, copy)
        textures = os.path.join(out_dir, "Textures")
        if os.path.isdir(textures):
            shutil.copytree(textures, os.path.join(work, "Textures"))
        views = []
        if previews:
            camera = project.data["camera"]
            views = [{"name": "three_quarter", "preset": "three_quarter"}, {"name": "front", "preset": "front"},
                     {"name": "top", "preset": "top"}, {"name": "game", "preset": "game", "camera": camera},
                     {"name": "open", "preset": "three_quarter", "open": True}]
        job = {"asset": item.name, "glb": glb, "front": project.data.get("front", "-Y"), "preview_dir": os.path.join(out_dir, "Previews"),
               "previews": views, "capture": os.path.join(blender.SCRIPTS, "capture.py")}
        binary = blender_binary or os.environ.get("SBLENDID_BLENDER", "blender")
        proc = subprocess.run([binary, "-b", copy, "--python", os.path.join(blender.SCRIPTS, "package.py"), "--", json.dumps(job)],
                              capture_output=True, text=True, timeout=1800)
        line = next((l for l in proc.stdout.splitlines() if l.startswith("SBLENDID_PACKAGE ")), None)
        if line is None:
            raise CommandError("export failed:\n%s\n%s" % (proc.stdout[-1500:], proc.stderr[-1500:]))
        result = json.loads(line[len("SBLENDID_PACKAGE "):])
    finally:
        shutil.rmtree(work, ignore_errors=True)
    report = result["export"]["report"]
    record = {"glb": glb, "problems": report["problems"], "triangles": report["total_triangles"],
              "previews": result.get("previews", []), "at_op": item.data["ops"], "at": now()}
    item.data.setdefault("exports", []).append(record)
    item.save()
    return {"export": record, "report": report, **_stage_summary(project, item)}


def log(asset, tail=20, path=None):
    project, item = _asset(asset, path)
    steps = item.steps()
    return {"asset": item.name, "steps": len(steps), "tail": steps[-tail:] if tail else steps, "history": item.data["history"]}

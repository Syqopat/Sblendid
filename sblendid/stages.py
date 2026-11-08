from . import scoring

BRIEF_KEYS = ("purpose", "style", "size", "interaction")

STAGES = [
    {"key": "brief", "title": "Brief", "goal": "Agree what the asset is: purpose, style, size, interaction, and its detail target.",
     "needs": {"brief": True, "detail_target": True}},
    {"key": "scale", "title": "Scale reference", "goal": "Open the asset's .blend, add the human and envelope references.",
     "needs": {"setup": True, "shots": 1}},
    {"key": "blockout", "title": "Blockout", "goal": "One primitive per part at true size, pivots placed, moving parts tested.",
     "needs": {"checkpoint": True, "shots": 2, "checks": ["naming"]}},
    {"key": "primary", "title": "Primary forms", "goal": "Shell, frames, pockets and real thicknesses from the blockout primitives.",
     "needs": {"checkpoint": True, "shots": 2, "checks": ["naming", "overlap"]}},
    {"key": "secondary", "title": "Secondary forms", "goal": "Openings, handles, controls, glass and cavities.",
     "needs": {"checkpoint": True, "shots": 2, "checks": ["naming", "overlap", "motion"]}},
    {"key": "details", "title": "Details", "goal": "Functional details and printed graphics up to the detail target.",
     "needs": {"checkpoint": True, "shots": 3, "views": ["game"], "checks": ["naming", "overlap", "motion"], "score": True}},
    {"key": "edges", "title": "Edge treatment", "goal": "Bevel and weighted normals on every hard edge; exemptions named.",
     "needs": {"checkpoint": True, "shots": 2, "views": ["game"], "checks": ["finish", "overlap", "tri_limit"], "score": True}},
    {"key": "cleanup", "title": "Cleanup", "goal": "Closed meshes, no loose geometry, correct normals, engine limits.",
     "needs": {"checkpoint": True, "checks": ["naming", "manifold", "loose", "normals", "tri_limit"]}},
    {"key": "materials", "title": "UV and materials", "goal": "Every face has a material; textured parts have UVs.",
     "needs": {"checkpoint": True, "shots": 2, "views": ["game"], "checks": ["materials", "uv"], "score": True}},
    {"key": "export", "title": "Engine export", "goal": "Engine-facing export with a clean engine report and previews.",
     "needs": {"export": True}},
]

KEYS = [s["key"] for s in STAGES] + ["done"]


def stage(key):
    for item in STAGES:
        if item["key"] == key:
            return item
    raise KeyError(key)


def next_key(key):
    return KEYS[KEYS.index(key) + 1]


def gates(project, asset):
    key = asset.data["stage"]
    if key == "done":
        return []
    needs = stage(key)["needs"]
    record = asset.stage_record()
    ops = asset.data["ops"]
    out = []

    def gate(name, ok, detail):
        out.append({"gate": name, "ok": bool(ok), "detail": detail})

    if needs.get("brief"):
        missing = [k for k in BRIEF_KEYS if not asset.data["brief"].get(k)]
        gate("brief", not missing, "missing: %s" % ", ".join(missing) if missing else "complete")
    if needs.get("detail_target"):
        goal = scoring.target(project, asset)
        gate("detail_target", goal["value"] is not None,
             "target %s from %s" % (goal["value"], goal["source"]) if goal["value"] is not None else
             "no target: ask the user about references, or score references, or set one with 'brief --detail-target'")
    if needs.get("setup"):
        gate("setup", asset.data.get("setup"), "blend %s" % asset.data["blend"])
    if needs.get("checkpoint"):
        fresh = [c for c in record["checkpoints"] if c["at_op"] == ops]
        gate("checkpoint", fresh, "saved after the last op" if fresh else "run 'checkpoint' after your last op")
    if needs.get("shots"):
        fresh = [s for s in record["shots"] if s["at_op"] == ops]
        names = {s["name"] for s in fresh}
        gate("shots", len(fresh) >= needs["shots"], "%d fresh shots, need %d" % (len(fresh), needs["shots"]))
        for view in needs.get("views", []):
            gate("view:" + view, view in names, "the '%s' view must be among the fresh shots" % view)
    if needs.get("checks"):
        checks = record.get("checks")
        fresh = checks and checks["at_op"] == ops
        for name in needs["checks"]:
            result = (checks or {}).get("results", {}).get(name) if fresh else None
            gate("check:" + name, result and result.get("ok"),
                 "not run since the last op" if result is None else {k: v for k, v in result.items() if k != "ok"})
    if needs.get("score"):
        fresh = [s for s in record["scores"] if s["at_op"] == ops]
        gate("score", fresh, "headline %.1f (%s)" % (fresh[-1]["headline"], fresh[-1]["verdict"]["status"]) if fresh else
             "score the asset after the last op ('score')")
    if needs.get("export"):
        done = [e for e in asset.data.get("exports", []) if e["at_op"] == ops and not e["problems"]]
        gate("export", done, done[-1]["glb"] if done else "run 'export' after the last op")
    approval = record.get("approval")
    gate("approval", approval and approval["at_op"] == ops,
         "user approved: %s" % approval["note"] if approval and approval["at_op"] == ops else
         "show the user this stage and record their approval with 'approve' only after they say yes")
    return out

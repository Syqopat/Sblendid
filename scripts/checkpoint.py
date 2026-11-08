# SPDX-License-Identifier: GPL-3.0-or-later

import json
import os
import re
import time

__all__ = ("cp_save", "cp_list", "cp_prune", "cp_verify_file", "CHECKPOINT_DIR_NAME")

CHECKPOINT_DIR_NAME = ".sblendid/checkpoints"
_PREFIX_RE = re.compile(r"^checkpoint_(\d{4})_(\d{8}_\d{6})_(.+)\.blend$")


def _checkpoint_dir():
    import bpy

    base = bpy.path.abspath("//") if bpy.data.filepath else os.getcwd()
    return os.path.join(base, CHECKPOINT_DIR_NAME)


def _snapshot_counts():
    import bpy

    return {attr: sum(1 for block in getattr(bpy.data, attr) if block.users > 0 or block.use_fake_user)
            for attr in ("objects", "meshes", "materials", "armatures", "actions", "images")
            if getattr(bpy.data, attr) is not None}


def cp_verify_file(filepath, expected_counts):
    """Integrity check: open *filepath* read-only via libraries.load and compare counts.

    Does NOT switch the current file. Returns (ok, details).
    """
    import bpy

    if not os.path.exists(filepath):
        return False, {"error": "checkpoint file missing", "path": filepath}
    if os.path.getsize(filepath) < 1024:
        return False, {"error": "checkpoint file suspiciously small", "path": filepath}

    seen = {}
    try:
        with bpy.data.libraries.load(filepath, link=False, relative=False) as (src, _dst):
            for attr in ("objects", "meshes", "materials", "armatures", "actions", "images"):
                seen[attr] = len(getattr(src, attr) or [])
    except Exception as ex:
        return False, {"error": "checkpoint unreadable: %s" % ex, "path": filepath}

    diffs = {k: {"expected": expected_counts[k], "seen": seen.get(k, 0)}
             for k in expected_counts
             if expected_counts[k] > 0 and seen.get(k, 0) < expected_counts[k]}
    return (not diffs), {"path": filepath, "size": os.path.getsize(filepath), "shortfalls": diffs}


def cp_save(slug="manual", keep=10):
    """Save a numbered checkpoint and verify it. Returns result dict (MCP contract)."""
    import bpy

    try:
        d = _checkpoint_dir()
        os.makedirs(d, exist_ok=True)
        existing = [f for f in os.listdir(d) if _PREFIX_RE.match(f)]
        next_num = 1 + max([int(_PREFIX_RE.match(f).group(1)) for f in existing], default=0)
        slug = re.sub(r"[^A-Za-z0-9_-]+", "-", slug).strip("-") or "manual"
        name = "checkpoint_%04d_%s_%s.blend" % (next_num, time.strftime("%Y%m%d_%H%M%S"), slug)
        path = os.path.join(d, name)

        before = _snapshot_counts()
        bpy.ops.wm.save_as_mainfile(filepath=path, compress=True, copy=True)
        ok, details = cp_verify_file(path, before)
        pruned = cp_prune(keep=keep)
        if ok:
            return {"status": "ok", "result": {"checkpoint": path, "verify": details,
                                               "pruned": pruned.get("result", {}).get("removed", [])}}
        return {"status": "error", "result": {"checkpoint": path, "verify": details}}
    except Exception as ex:
        import traceback
        return {"status": "error", "result": {"error": str(ex), "traceback": traceback.format_exc()}}


def cp_list():
    """List checkpoints, newest first, with sizes."""
    d = _checkpoint_dir()
    items = []
    if os.path.isdir(d):
        for f in os.listdir(d):
            m = _PREFIX_RE.match(f)
            if m:
                p = os.path.join(d, f)
                items.append({"num": int(m.group(1)), "stamp": m.group(2), "slug": m.group(3),
                              "path": p, "size": os.path.getsize(p)})
    items.sort(key=lambda x: x["num"], reverse=True)
    return {"status": "ok", "result": {"checkpoints": items, "dir": d}}


def cp_prune(keep=10):
    """Keep the newest *keep* checkpoints, delete older files."""
    listing = cp_list()
    if listing["status"] != "ok":
        return listing
    removed = []
    for item in listing["result"]["checkpoints"][keep:]:
        try:
            os.remove(item["path"])
            removed.append(item["path"])
        except OSError:
            pass
    return {"status": "ok", "result": {"removed": removed, "kept": keep}}


def cp_restore_last():
    listing = cp_list()
    cps = listing.get("result", {}).get("checkpoints", [])
    if not cps:
        return {"status": "error", "result": {"message": "no checkpoints exist"}}
    return {"status": "ok",
            "result": {"path": cps[0]["path"],
                       "note": "open this file in a fresh Blender process; "
                               "in-process wm.open_mainfile resets undo/context"}}


if globals().get("__name__") == "__main__":
    import sys

    _args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    _cmd = _args[0] if _args else "save"
    _slug = _args[1] if len(_args) > 1 else "cli"
    if _cmd == "save":
        print(json.dumps(cp_save(_slug)))
    elif _cmd == "list":
        print(json.dumps(cp_list()))
    elif _cmd == "prune":
        print(json.dumps(cp_prune(int(_slug) if _slug.isdigit() else 10)))
    elif _cmd == "restore-last":
        print(json.dumps(cp_restore_last()))
    else:
        print(json.dumps({"status": "error", "result": {"message": "unknown command"}}))

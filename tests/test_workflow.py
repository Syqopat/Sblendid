#!/usr/bin/env python3
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CLI = os.path.join(REPO, "bin", "sblendid")
SERVER = os.path.join(HERE, "fixtures", "socket_server.py")


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


class Session:
    def __init__(self, project, port):
        self.project = project
        self.env = dict(os.environ, SBLENDID_PORT=str(port))

    def run(self, *args, ok=True):
        proc = subprocess.run([sys.executable, CLI, "--project", self.project, *map(str, args)], capture_output=True, text=True, env=self.env, timeout=900)
        try:
            data = json.loads(proc.stdout)
        except ValueError:
            raise AssertionError("not JSON from %s:\n%s\n%s" % (args, proc.stdout[-1500:], proc.stderr[-1500:]))
        if ok and proc.returncode != 0:
            raise AssertionError("%s failed: %s" % (args, data))
        if not ok and proc.returncode == 0:
            raise AssertionError("%s should have failed: %s" % (args, data))
        return data

    def op(self, op_name, **kwargs):
        return self.run("op", "Crate", op_name, "--json", json.dumps(kwargs))["result"]


def start_blender(port):
    proc = subprocess.Popen(["blender", "-b", "--factory-startup", "--python", SERVER, "--", str(port)],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    deadline = time.time() + 120
    for line in proc.stdout:
        if "SBLENDID_TEST_SERVER_READY" in line:
            return proc
        if time.time() > deadline:
            break
    proc.kill()
    raise AssertionError("headless Blender test server did not start")


def stop_blender(proc, port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=5) as conn:
            conn.sendall(b'{"type": "quit"}\0')
            conn.recv(100)
    except OSError:
        pass
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()


def main():
    port = free_port()
    work = tempfile.mkdtemp(prefix="sblendid_workflow_")
    blender = start_blender(port)
    try:
        sb = Session(work, port)
        sb.run("init", "--name", "TestGame", "--eye-height", "0.3", "--distance", "1.2")
        created = sb.run("new", "Crate", "--kind", "furniture")
        assert "never ask the user to score" in created["notice"], created
        assert sb.run("status", "Crate")["notice"]
        blocked = sb.run("advance", "Crate", ok=False)
        assert "brief" in blocked["error"] and "detail_target" in blocked["error"], blocked
        sb.run("brief", "Crate", "--set", "purpose=storage crate", "style=stylised low detail", "size=60x40x80cm", "interaction=door opens",
               "--detail-target", "4", "--reason", "stylised test game")
        sb.run("approve", "Crate", "--note", "user: brief ok")
        assert sb.run("advance", "Crate")["stage"] == "scale"
        assert sb.run("op", "Crate", "info", ok=False)["error"].startswith("run 'setup")
        sb.run("setup", "Crate")
        assert os.path.exists(os.path.join(work, "Crate", "Crate.blend"))
        sb.op("reference", envelope=[0.6, 0.4, 0.8])
        gates = {g["gate"]: g["ok"] for g in sb.run("status", "Crate")["gates"]}
        assert gates["setup"] and not gates["shots"] and not gates["approval"], gates

        body = sb.op("primitive", name="Body", kind="cube", size=[0.6, 0.4, 0.8], location=[0, 0, 0.4])
        assert body["created"] == "SM_Crate_Body" and body["faces"] == 6, body
        front = sb.run("op", "Crate", "faces", "object=Body", "faces=side:-y and largest")["result"]
        assert front["matched"] == 1 and abs(front["faces"][0]["center"][1] + 0.2) < 1e-4, front
        frame = sb.op("inset", object="Body", faces="side:-y", thickness=0.03)
        assert frame["faces"] == 10, frame
        pocket = sb.op("extrude", object="Body", faces="last", distance=-0.35)
        assert pocket["bounds"] == [[-0.3, -0.2, 0.0], [0.3, 0.2, 0.8]], pocket
        assert abs(pocket["moved_by"][1] - 0.35) < 1e-6, pocket
        cut = sb.op("loop_cut", object="Body", axis="z", at=[0.7])
        assert cut["new_verts"] > 0, cut
        sb.op("scale", object="Body", faces="extreme:+z", factor=[0.95, 0.95, 1])
        top = sb.run("op", "Crate", "faces", "object=Body", "faces=extreme:+z")["result"]
        assert top["matched"] == 1, top
        bevelled = sb.op("bevel_edges", object="Body", faces="extreme:+z", width=0.01, segments=2)
        assert bevelled["edges"] == 4, bevelled
        bad = sb.run("op", "Crate", "extrude", "object=Body", "faces=side:+y and z>5", "distance=0.1", ok=False)
        assert "matched no faces" in bad["error"], bad

        sb.op("primitive", name="Door", kind="cube", size=[0.54, 0.02, 0.74], location=[0, -0.21, 0.4])
        sb.op("origin", object="Door", point=[0, -0.22, 0.03])
        motion = sb.op("motion", object="Door", axis="x", angle=90)
        assert motion["restored"] and motion["lowest_open_z"] > -1e-4, motion
        sb.op("primitive", name="Handle", kind="rod", points=[[-0.15, -0.25, 0.7], [0.15, -0.25, 0.7]], radius=0.008, segments=16)
        sb.op("parent", object="Handle", parent="Door")
        slot = sb.op("primitive", name="Slot", kind="cube", size=[0.3, 0.1, 0.02], location=[0, 0, 0.8], role="cutter", target="Body")
        assert slot["created"] == "CUT_Crate_Slot" and slot["cuts"] == "SM_Crate_Body", slot
        sb.op("material", name="Wood", color=[0.5, 0.3, 0.15], roughness=0.7)
        sb.op("assign", object="Body", material="Wood")
        sb.op("assign", object="Door", material="Wood")
        sb.op("material", name="Steel", color=[0.7, 0.7, 0.72], metallic=1, roughness=0.3)
        sb.op("assign", object="Handle", material="Steel")
        printed = sb.op("print_texture", object="Door", name="Label", size=[0.4, 0.3], center=[0, -0.23, 0.45], plane="xz",
                        px_per_m=1000, shapes=[{"type": "ring", "center": [0, 0], "radius": 0.08, "width": 0.004, "dashes": 24},
                                               {"type": "text7", "text": "12:30", "center": [0, 0], "height": 0.05},
                                               {"type": "ticks", "center": [0, 0], "count": 7, "start": -135, "end": 135, "inner": 0.1, "outer": 0.12, "width": 0.003}])
        assert printed["pixels"] == [400, 300] and printed["material"] == "MAT_Crate_Label", printed
        for part in ("Body", "Door"):
            sb.op("finish", object=part, width=0.003, segments=3)
        sb.op("finish", object="Handle", mode="none", reason="round rod, no hard edges")

        sb.op("primitive", name="Patch", kind="cube", size=[0.01, 0.2, 0.2], location=[0.295, 0, 0.3])
        overlap = sb.run("check", "Crate", "--names", "overlap,naming")
        assert not overlap["checks"]["overlap"]["ok"], overlap["checks"]["overlap"]
        pairs = [p["objects"] for p in overlap["checks"]["overlap"]["z_fighting"]]
        assert ["SM_Crate_Body", "SM_Crate_Patch"] in pairs, overlap["checks"]["overlap"]
        assert ["SM_Crate_Body", "SM_Crate_Door"] not in pairs, overlap["checks"]["overlap"]
        sb.op("delete", object="Patch")
        sb.op("primitive", name="Inlay", kind="cube", size=[0.02, 0.1, 0.1], location=[0.3, 0, 0.3], role="cutter", target="Body")
        sb.op("primitive", name="Plate", kind="cube", size=[0.01, 0.09, 0.09], location=[0.295, 0, 0.3])
        flush = sb.run("check", "Crate", "--names", "overlap")
        assert flush["checks"]["overlap"]["ok"], flush["checks"]["overlap"]
        sb.op("delete", object="Plate")
        sb.op("delete", object="Inlay")
        report = sb.run("check", "Crate", "--names", "naming,overlap,finish,manifold,loose,normals,tri_limit,materials,uv,motion")
        assert report["failing"] == ["motion"], report["checks"]
        assert report["checks"]["motion"]["below_floor"] == ["SM_Crate_Door"], report["checks"]["motion"]
        assert report["metrics"]["parts"] == 3 and report["metrics"]["textured_materials"] == 1, report["metrics"]

        custom = sb.run("custom", "Crate", "--reason", "test of the logged escape hatch", "--code", "result = {'objects': len(bpy.data.objects)}")
        assert custom["flagged"] and custom["result"]["objects"] >= 5, custom
        assert sb.run("custom-report")["runs"] == 1

        sheet = sb.run("score", "Crate")
        assert set(sheet["sheet"]["parts"]) == {"form", "secondary", "fine", "surface"} and sheet["target"]["value"] == 4.0, sheet
        scored = sb.run("score", "Crate", "--parts", "form=5,secondary=5,fine=4,surface=5", "--notes", "test scoring")
        assert scored["score"]["headline"] == 5.0 and scored["score"]["verdict"]["status"] == "on target", scored
        too_much = sb.run("score", "Crate", "--parts", "form=8,secondary=8,fine=7,surface=8", "--notes", "test")
        assert too_much["score"]["verdict"]["status"] == "too detailed", too_much
        sb.run("ref", "add", "OldCrate", "--parts", "form=6,secondary=7,fine=5,surface=6", "--notes", "reference")
        status = sb.run("status", "Crate")
        assert status["detail_target"]["value"] == 4.0 and status["detail_target"]["references_median"] == 6.0, status["detail_target"]

        point = sb.run("checkpoint", "Crate")
        assert os.path.exists(point["checkpoint"]), point
        exported = sb.run("export", "Crate")
        assert os.path.exists(exported["export"]["glb"]) and not exported["export"]["problems"], exported["export"]
        assert len(exported["export"]["previews"]) == 5 and all(os.path.exists(p) for p in exported["export"]["previews"]), exported["export"]
        sb.op("assign", object="Door", material="Wood")
        purged = sb.op("purge")
        assert "T_Crate_Label" in purged["images"] and "MAT_Crate_Label" in purged["materials"], purged
        assert purged["deleted_files"] and not any(os.path.exists(p) for p in purged["deleted_files"]), purged
        close = sb.run("custom", "Crate", "--reason", "test of the close view framing without a viewport",
                       "--code", "result = preset_view('Crate', 'close:Handle', {'eye_height': 0.3, 'distance': 1.2})")["result"]
        whole = sb.run("custom", "Crate", "--reason", "test of the whole asset view for comparison",
                       "--code", "result = preset_view('Crate', 'game', {'eye_height': 0.3, 'distance': 1.2})")["result"]
        assert abs(close[3][0]) < 1e-4 and abs(close[3][2] - 0.7) < 1e-4 and 0 < close[2] < whole[2] / 2, (close, whole)
        missing = sb.run("custom", "Crate", "--reason", "test of the close view with a missing part",
                         "--code", "result = preset_view('Crate', 'close:Nothing', None)", ok=False)
        assert "no part" in missing["error"], missing
        assert os.path.basename(exported["export"]["glb"]) == "Crate.glb" and exported["export"]["blend"].endswith("Crate.blend"), exported["export"]
        assert all(os.path.basename(p).startswith("Crate_") for p in exported["export"]["previews"]), exported["export"]

        state = os.path.join(work, ".sblendid", "assets", "Crate", "asset.json")
        with open(state, encoding="utf-8") as handle:
            data = json.load(handle)
        data["stage"] = "done"
        with open(state, "w", encoding="utf-8") as handle:
            json.dump(data, handle)
        assert "reopen" in sb.run("status", "Crate")["next"]
        refused = sb.run("op", "Crate", "move", "object=Handle", "faces=all", "offset=[0,0,0.01]", ok=False)
        assert "is done" in refused["error"] and "reopen" in refused["error"], refused
        assert "is done" in sb.run("custom", "Crate", "--reason", "should be refused on a done asset", "--code", "result = 1", ok=False)["error"]
        assert sb.run("op", "Crate", "info", "object=Handle")["result"]
        assert "real --reason" in sb.run("reopen", "Crate", "--stage", "details", "--reason", "short", ok=False)["error"]
        assert "unknown stage" in sb.run("reopen", "Crate", "--stage", "done", "--reason", "user: the handle is too big", ok=False)["error"]
        reopened = sb.run("reopen", "Crate", "--stage", "details", "--reason", "user: the handle is too big")
        assert reopened["stage"] == "details" and reopened["from"] == "done", reopened
        assert not {g["gate"]: g["ok"] for g in reopened["gates"]}["approval"], reopened["gates"]
        assert "earlier stage" in sb.run("reopen", "Crate", "--stage", "export", "--reason", "user: the handle is too big", ok=False)["error"]
        sb.op("move", object="Handle", faces="all", offset=[0, 0, 0.01])
        steps = sb.run("log", "Crate", "--tail", "0")
        assert steps["steps"] >= 29, steps["steps"]
        print("PASS test_workflow: %d logged steps, box-modelled crate, checks, scoring, custom log, export with %d tris" % (steps["steps"], exported["export"]["triangles"]))
        return 0
    finally:
        stop_blender(blender, port)
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())

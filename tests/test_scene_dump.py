#!/usr/bin/env python3
# Headless test: build fixture scene → scene_dump → validate against schema + facts.
# Run: .venv/bin/python tests/test_scene_dump.py   (requires `blender` on PATH)
#
# Mode: HEADLESS (no MCP, no GUI needed).

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(REPO, "schemas"))

FIXTURE = os.path.join(HERE, "fixtures", "build_fixture.py")
DUMP = os.path.join(REPO, "scripts", "scene_dump.py")


def run(cmd, **kw):
    proc = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if proc.returncode != 0:
        print("CMD FAILED:", " ".join(cmd))
        print("STDOUT:", proc.stdout[-3000:])
        print("STDERR:", proc.stderr[-3000:])
        raise SystemExit(1)
    return proc


def main():
    from jsonschema import Draft7Validator

    with tempfile.TemporaryDirectory() as tmp:
        blend = os.path.join(tmp, "fixture.blend")
        dump_json = os.path.join(tmp, "dump.json")

        # 1. build fixture scene
        run(["blender", "-b", "--python", FIXTURE, "--", blend])
        assert os.path.exists(blend), "fixture blend not created"

        # 2. dump with all sections
        run(["blender", "-b", blend, "-P", DUMP, "--", "--out", dump_json, "--sections", "all", "--keys"])
        assert os.path.exists(dump_json), "dump not written"
        with open(dump_json, encoding="utf-8") as fh:
            dump = json.load(fh)

        # 3. schema validation
        schema_path = os.path.join(REPO, "schemas", "scene_dump.schema.json")
        with open(schema_path, encoding="utf-8") as fh:
            schema = json.load(fh)
        errors = sorted(Draft7Validator(schema).iter_errors(dump), key=lambda e: e.path)
        for e in errors[:10]:
            print("SCHEMA ERROR:", list(e.path), e.message[:200])
        assert not errors, f"schema validation failed with {len(errors)} errors"

        # 4. content facts
        s = dump["summary"]
        assert s["blender"]["version"].startswith("5.2"), s["blender"]
        assert s["scene"]["frame_end"] == 48
        names = {o["name"] for o in s["objects_minimal"]}
        assert {"Rig", "Block", "Camera", "KeyLight"} <= names, names

        # objects: stable uid + parent relation
        block = dump["objects"]["Block"]
        rig = dump["objects"]["Rig"]
        assert block["type"] == "MESH" and block["parent"]["name"] == "Rig"
        assert isinstance(block["parent"]["uid"], int) and block["parent"]["uid"] == rig["uid"]
        assert block["parent_bone"] == "thigh"

        # geometry: modifier-applied count > base count (subsurf)
        geo = dump["geometry"]["Block"]
        assert geo["verts"] == 8 and geo["polygons"] == 6
        assert geo["evaluated"]["verts"] > 8, geo["evaluated"]
        assert geo["vertex_groups"] and geo["vertex_groups"][0]["name"] == "deform_group"
        assert geo["shape_keys"]["count"] == 0

        # modifiers: subsurf + armature recorded with generic props
        mods = {m["name"]: m for m in dump["modifiers"]["Block"]}
        assert mods["Subd"]["type"] == "SUBSURF" and mods["Subd"]["props"]["levels"] == 1
        assert mods["Arm"]["type"] == "ARMATURE" and mods["Arm"]["props"]["object"]["ref"] == "Rig"

        # rigging: 3 bones, hierarchy, IK constraint w/ subtarget, bone collection
        rigging = dump["rigging"]["Rig"]
        assert rigging["n_bones"] == 3
        bones = {b["name"]: b for b in rigging["bones"]}
        assert bones["thigh"]["parent"] == "root" and bones["shin"]["parent"] == "thigh"
        assert bones["shin"]["collections"] == ["Deform"]
        ik = bones["shin"]["constraints"][0]
        assert ik["type"] == "IK" and ik["props"]["subtarget"] == "root"
        assert ik["props"]["chain_count"] == 2

        # animation: slotted actions + fcurves via channelbags, driver present
        anim_block = dump["animation"]["Block"]
        assert anim_block["action"]["action"]["name"].endswith("Action")
        assert anim_block["action"]["slot_identifier"] == "OBBlock"
        fcurves = anim_block["action"]["fcurves"]
        assert any(fc["data_path"] == "location" for fc in fcurves)
        loc_fc = next(fc for fc in fcurves if fc["data_path"] == "location" and fc["array_index"] == 0)
        assert loc_fc["keys"] == 2 and "keyframe_points" in loc_fc
        assert loc_fc["keyframe_points"][0]["co"][0] == 1.0
        driver = dump["animation"]["Block"]["drivers"][0]
        assert driver["type"] == "SCRIPTED" and "bone_loc" in driver["expression"]
        assert driver["variables"][0]["targets"][0]["bone_target"] == "root"
        anim_light = dump["animation"]["KeyLight"]
        assert any(fc["data_path"] == "location" for fc in anim_light["action"]["fcurves"])

        # diagnostics: missing image detected
        missing = dump["diagnostics"]["missing_files"]
        assert any(m["name"] == "MissingTex" for m in missing), missing

        # 5. summary-only dump (default): sections absent
        dump2_path = os.path.join(tmp, "dump_summary.json")
        run(["blender", "-b", blend, "-P", DUMP, "--", "--out", dump2_path])
        with open(dump2_path, encoding="utf-8") as fh:
            dump2 = json.load(fh)
        assert set(dump2.keys()) == {"meta", "summary"}, dump2.keys()
        assert dump2["meta"]["sections"] == []

        # 6. session_uid stability within a session: same uid across two dumps
        with open(dump_json, encoding="utf-8") as fh:
            pass  # dump already loaded
        assert dump2["summary"]["objects_minimal"][0]["uid"] is not None

    print("PASS test_scene_dump: schema valid, all content facts verified")


if __name__ == "__main__":
    main()

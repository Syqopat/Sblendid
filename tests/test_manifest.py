#!/usr/bin/env python3
# Manifest sync test — the recipe record cannot silently rot.
# Run: .venv/bin/python tests/test_manifest.py
#
# Checks (per approved plan):
#  1. every manifest `file` exists
#  2. recipe ids are unique
#  3. `verified` entries have complete verification info
#  4. referenced tests exist as files (or are explicit `probe` entries with notes)
#  5. no entries pointing at deleted/moved files
#
# Mode: HEADLESS (no Blender needed).

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
MANIFEST = os.path.join(REPO, "manifests", "recipe-manifest.json")

REQUIRED_FOR_VERIFIED = ("id", "domain", "file", "blender_version", "status", "verified_at", "test")
VALID_STATUS = ("verified", "failed", "untested", "stale")


def main():
    with open(MANIFEST, encoding="utf-8") as fh:
        m = json.load(fh)

    recipes = m.get("recipes", [])
    problems = []

    # 2. unique ids
    seen = {}
    for r in recipes:
        rid = r.get("id", "<missing>")
        if rid in seen:
            problems.append("duplicate id: %s" % rid)
        seen[rid] = r

    for r in recipes:
        rid = r.get("id", "<missing>")

        # 1+5. file exists
        path = os.path.join(REPO, r.get("file", ""))
        if not r.get("file"):
            problems.append("%s: missing 'file' field" % rid)
        elif not os.path.exists(path):
            problems.append("%s: file does not exist: %s" % (rid, r["file"]))

        # status is a known value
        status = r.get("status")
        if status not in VALID_STATUS:
            problems.append("%s: bad status %r" % (rid, status))

        # 3. verified entries need complete info
        if status == "verified":
            for field in REQUIRED_FOR_VERIFIED:
                if not r.get(field):
                    problems.append("%s: verified entry missing %r" % (rid, field))

        # 4. test reference resolvable
        test = r.get("test", "")
        if test:
            first = test.split()[0]
            first = first.split("::")[0]  # allow path::function references
            if first.startswith(("tests/", "examples/")):
                if not os.path.exists(os.path.join(REPO, first)):
                    problems.append("%s: test file does not exist: %s" % (rid, first))
            elif first == "probe" or first == "install.md":
                if not r.get("notes"):
                    problems.append("%s: probe/manual test must carry evidence in 'notes'" % rid)
            else:
                problems.append("%s: test must start with 'tests/', 'examples/', 'probe' or 'install.md': %s" % (rid, test))

    if problems:
        print("FAIL test_manifest: %d problems" % len(problems))
        for p in problems:
            print("  -", p)
        return 1
    print("PASS test_manifest: %d recipes, all references resolve" % len(recipes))
    return 0


if __name__ == "__main__":
    sys.exit(main())

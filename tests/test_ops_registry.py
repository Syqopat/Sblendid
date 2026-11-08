#!/usr/bin/env python3
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)
from sblendid import ops, stages
from sblendid.commands import _parse_parts
from sblendid.scoring import RUBRIC, headline

RUNTIME = [os.path.join(REPO, "scripts", name) for name in ("boxmodel.py", "printed.py")]
INTERNAL = {"setup"}


def runtime_ops():
    found = {}
    for path in RUNTIME:
        tree = ast.parse(open(path, encoding="utf-8").read())
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name.startswith("op_"):
                found[node.name[3:]] = [a.arg for a in node.args.args]
    return found


def main():
    runtime = runtime_ops()
    problems = []
    for name in set(runtime) - INTERNAL - set(ops.OPS):
        problems.append("runtime op %s is missing from sblendid/ops.py" % name)
    for name, spec in ops.OPS.items():
        if name not in runtime:
            problems.append("registry op %s has no op_%s in scripts/" % (name, name))
            continue
        params = [p for p in runtime[name] if p != "asset"]
        for key in spec["params"]:
            if key not in params:
                problems.append("%s: registry param %s is not a function parameter" % (name, key))
        for key in params:
            if key not in spec["params"]:
                problems.append("%s: function parameter %s is undocumented" % (name, key))
        for key in spec["required"]:
            if key not in spec["params"]:
                problems.append("%s: required %s is not documented" % (name, key))
    assert not problems, "\n".join(problems)
    assert headline({"form": 6, "secondary": 5, "fine": 4, "surface": 6}) == 5.5
    assert _parse_parts("form=6, secondary=5,fine=4,surface=6") == {"form": 6.0, "secondary": 5.0, "fine": 4.0, "surface": 6.0}
    assert set(RUBRIC) == {"form", "secondary", "fine", "surface"}
    assert stages.KEYS[0] == "brief" and stages.KEYS[-1] == "done"
    print("PASS test_ops_registry: %d ops match their runtime signatures, rubric and stages consistent" % len(ops.OPS))
    return 0


if __name__ == "__main__":
    sys.exit(main())

import json
import os
import re
import time

STATE_DIR = ".sblendid"
SCHEMA = 1
ASSET_NAME = re.compile(r"^[A-Z][A-Za-z0-9]*$")


class CommandError(RuntimeError):
    pass


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def read_json(path):
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    temp = path + ".tmp"
    with open(temp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    os.replace(temp, path)


def append_jsonl(path, record):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_jsonl(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


DEFAULT_CAMERA = {"eye_height": 1.6, "distance": 2.5, "yaw": -20.0}


class Project:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.path = os.path.join(self.root, STATE_DIR, "project.json")
        self.data = read_json(self.path)

    @classmethod
    def find(cls, start=None):
        start = os.path.abspath(start or os.environ.get("SBLENDID_PROJECT") or os.getcwd())
        current = start
        while True:
            if os.path.exists(os.path.join(current, STATE_DIR, "project.json")):
                return cls(current)
            parent = os.path.dirname(current)
            if parent == current:
                raise CommandError("no Sblendid project found from %s upwards; run 'sblendid init --name <Game>' in the game's models folder" % start)
            current = parent

    @classmethod
    def create(cls, root, name, engine="roblox", camera=None, tri_limit=20000):
        root = os.path.abspath(root)
        path = os.path.join(root, STATE_DIR, "project.json")
        if os.path.exists(path):
            raise CommandError("a Sblendid project already exists in %s" % root)
        data = {"schema": SCHEMA, "name": name, "engine": engine, "created": now(),
                "camera": dict(DEFAULT_CAMERA, **(camera or {})), "tri_limit": tri_limit, "front": "-Y",
                "detail_tolerance": 1.0, "references": []}
        write_json(path, data)
        return cls(root)

    def save(self):
        write_json(self.path, self.data)

    def asset_dir(self, name):
        return os.path.join(self.root, STATE_DIR, "assets", name)

    def asset(self, name):
        path = os.path.join(self.asset_dir(name), "asset.json")
        if not os.path.exists(path):
            known = ", ".join(self.asset_names()) or "none"
            raise CommandError("unknown asset %r (assets: %s)" % (name, known))
        return Asset(self, name)

    def asset_names(self):
        base = os.path.join(self.root, STATE_DIR, "assets")
        if not os.path.isdir(base):
            return []
        return sorted(n for n in os.listdir(base) if os.path.exists(os.path.join(base, n, "asset.json")))

    def custom_log(self):
        rows = []
        for name in self.asset_names():
            rows += [dict(r, asset=name) for r in read_jsonl(os.path.join(self.asset_dir(name), "custom.jsonl"))]
        return rows


class Asset:
    def __init__(self, project, name):
        self.project = project
        self.name = name
        self.dir = project.asset_dir(name)
        self.path = os.path.join(self.dir, "asset.json")
        self.data = read_json(self.path)

    @classmethod
    def create(cls, project, name, kind, blend):
        if not ASSET_NAME.match(name):
            raise CommandError("asset names are PascalCase letters and digits, like Oven or KitchenChair: %r" % name)
        path = os.path.join(project.asset_dir(name), "asset.json")
        if os.path.exists(path):
            raise CommandError("asset %r already exists" % name)
        data = {"schema": SCHEMA, "name": name, "kind": kind, "blend": os.path.abspath(blend), "created": now(),
                "stage": "brief", "ops": 0, "setup": False, "brief": {},
                "detail": {"target": None, "target_by": None, "target_reason": None, "references_mode": None},
                "stages": {}, "history": [{"stage": "brief", "at": now()}], "exports": []}
        write_json(path, data)
        return cls(project, name)

    def save(self):
        write_json(self.path, self.data)

    def stage_record(self, key=None):
        key = key or self.data["stage"]
        return self.data["stages"].setdefault(key, {"checkpoints": [], "shots": [], "checks": None, "scores": [], "approval": None})

    def log_step(self, record):
        append_jsonl(os.path.join(self.dir, "steps.jsonl"), record)

    def steps(self):
        return read_jsonl(os.path.join(self.dir, "steps.jsonl"))

    def log_custom(self, record):
        append_jsonl(os.path.join(self.dir, "custom.jsonl"), record)

    def customs(self):
        return read_jsonl(os.path.join(self.dir, "custom.jsonl"))

    def shots_dir(self, stage=None):
        return os.path.join(self.dir, "shots", stage or self.data["stage"])

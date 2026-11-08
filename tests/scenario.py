import json
import subprocess

TIMEOUT = 300


def run_scenario(path, *args, marker="RESULT "):
    command = ["blender", "-b", "--factory-startup", "--python-exit-code", "1", "--python", path]
    if args:
        command += ["--", *args]
    proc = subprocess.run(command, capture_output=True, text=True, timeout=TIMEOUT)
    for line in proc.stdout.splitlines():
        if line.startswith(marker):
            return json.loads(line[len(marker):])
    raise AssertionError("no %r line (exit %d):\n%s\n%s" % (marker.strip(), proc.returncode, proc.stdout[-1500:], proc.stderr[-1500:]))

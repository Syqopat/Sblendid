#!/usr/bin/env python3
# Sblendid bg_run — headless batch wrapper: blender -b <file> -P <script> -- <args>.
#
# Runs from the agent's shell WITHOUT any MCP transport:
#   .venv/bin/python scripts/bg_run.py scene.blend scripts/scene_dump.py -- --out dump.json --sections all
# Prints combined stdout; exits non-zero if blender exits non-zero or timeout hits.
#
# SPDX-License-Identifier: GPL-3.0-or-later

import os
import subprocess
import sys

DEFAULT_TIMEOUT = 600


def bg_run(blend, script, args, timeout=DEFAULT_TIMEOUT, extra=()):
    cmd = ["blender", "-b"]
    if blend and blend != "-":
        cmd.append(blend)
    if script:
        cmd += ["-P", script]
    if args:
        cmd += ["--", *args]
    cmd += list(extra)
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return proc


def main(argv):
    if len(argv) < 2:
        print("usage: bg_run.py <blend|-> <script> [-- script args...]", file=sys.stderr)
        return 2
    blend, script = argv[0], argv[1]
    if "--" in argv:
        sep = argv.index("--")
        args = argv[sep + 1:]
    else:
        args = []
    try:
        proc = bg_run(blend, script, args)
    except subprocess.TimeoutExpired:
        print("bg_run: TIMEOUT after %ss" % DEFAULT_TIMEOUT, file=sys.stderr)
        return 3
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

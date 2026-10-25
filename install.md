# Sblendid — Installation

Two parts: (A) the skill itself, (B) the Blender transport.

## A. Skill (global, live-linked)

The source of truth is this repo. A symlink exposes it to every ZCode session:

```bash
mkdir -p ~/.zcode/skills
ln -sfn "<this-repo-path>" ~/.zcode/skills/sblendid
```

Restart ZCode (or start a new session) and the `sblendid` skill is active.

## B. Transport — official Blender MCP server

> ⚠️ **Security**: bind everything to localhost only. The MCP transport
> executes Python in Blender without guards. Never expose it to a network.
> Checkpoints protect scene data; they are NOT an execution sandbox.

Target setup (Blender 5.2 LTS, official blender-mcp from Blender Lab):

1. Get the official blender-mcp add-on (repo: blender/blender-mcp) and install
   it in Blender (`Edit → Preferences → Add-ons → Install`).
2. Enable the add-on; it runs an MCP endpoint inside the running Blender.
3. Run the MCP server component and register it in ZCode's MCP config
   (user-level `mcp` settings) pointing at localhost.
4. Verify: `python3 tests/test_transport.py` — creates a cube via MCP,
   reads the result, closes and reopens the connection.

### Fallback chain

If the official add-on misbehaves on 5.2, in order:

1. Community [ahujasid/blender-mcp](https://github.com/ahujasid/blender-mcp)
   (socket add-on, port 9876 + `uvx blender-mcp`).
2. Custom minimal socket bridge (~200 lines, this repo, `scripts/`).
3. Headless batch only: `blender -b file.blend -P script.py` via
   `scripts/bg_run.py`.

---
**Verified on**: _(filled in by the transport spike — exact
`bpy.app.version_string`, build hash, add-on version, date)._

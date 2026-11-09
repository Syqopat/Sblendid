# Sblendid — Installation

Three parts: (A) make the skill visible to your agent, (B) put the `sblendid`
command and MCP server where the agent can run them, (C) connect Blender.

Get the repository first; `<repo>` below is this folder:

```bash
git clone https://github.com/Syqopat/Sblendid.git
```

Update later with `git pull` in that folder. Every linked agent uses the new
version from its next session; a `pip install` needs `pip install --upgrade "<repo>"`.

## A. The skill

The repository is the skill: `SKILL.md` at the root, everything it references
next to it. Link it instead of copying, so updates reach every agent.

| Agent | Command |
| --- | --- |
| Claude Code | `ln -sfn "<repo>" ~/.claude/skills/sblendid` (also gives the `/sblendid` command) |
| ZCode | `ln -sfn "<repo>" ~/.zcode/skills/sblendid` |
| Antigravity (IDE, CLI) | `ln -sfn "<repo>" ~/.gemini/config/skills/sblendid` |
| Codex and other agents that read skill folders | link the repository into the agent's skills directory |
| Agents without skill support | point the agent at `SKILL.md` as its instructions |

Start a new agent session afterwards.

## B. Command and MCP server

The command needs only Python 3.10+, no packages.

```bash
ln -sfn "<repo>/bin/sblendid" ~/.local/bin/sblendid      # or: pip install "<repo>"
sblendid --version
```

The MCP server speaks stdio JSON-RPC and exposes every command as a
`sblendid_*` tool:

- Claude Code: `claude mcp add sblendid --scope user -- "<repo>/bin/sblendid-mcp"`
- Antigravity (`~/.gemini/config/mcp_config.json`):
  ```json
  {"mcpServers": {"sblendid": {"command": "<repo>/bin/sblendid-mcp", "args": []}}}
  ```
- ZCode (`~/.zcode/cli/config.json`):
  ```json
  {"mcp": {"servers": {"sblendid": {"command": "<repo>/bin/sblendid-mcp", "args": []}}}}
  ```

Tools take an optional `project` argument; otherwise the server searches
upwards from its working folder or uses `SBLENDID_PROJECT`.

## C. Blender connection

> **Security:** keep everything on localhost. The add-on executes Python inside
> Blender without guards. Never expose its port to a network.

Verified with Blender 5.2 LTS and the official Blender Lab MCP add-on.

1. **Add-on.** Source: `https://projects.blender.org/lab/blender_mcp`. Zip
   `addon/blender_mcp_addon/` and install it as an extension:
   ```bash
   blender --background --command extension install-file -r user_default mcp-addon.zip
   ```
2. **Enable and autostart** (module id `bl_ext.user_default.mcp`):
   ```bash
   blender -b --python-expr "
   import bpy, addon_utils
   addon_utils.enable('bl_ext.user_default.mcp', default_set=True)
   bpy.context.preferences.addons['bl_ext.user_default.mcp'].preferences.use_autostart = True
   bpy.ops.wm.save_userpref()"
   ```
3. **Online access** (Blender blocks add-on networking by default; in 5.2 the
   preference is `preferences.system.use_online_access`):
   ```bash
   blender -b --python-expr "
   import bpy
   bpy.context.preferences.system.use_online_access = True
   bpy.ops.wm.save_userpref()"
   ```
4. **Check:** start Blender with its interface; within about 4 s:
   ```bash
   python3 scripts/blender_client.py --ping
   ```

### Option 1: direct socket (no agent configuration)

`scripts/blender_client.py` speaks the add-on's protocol from any shell. It
works in a running agent session without restarting it, and with any agent
that can run commands. Port override: `SBLENDID_PORT`.

### Option 2: Blender Lab MCP server

Install the add-on's MCP server (`mcp/` in the same repository) into a virtual
environment and register it with your agent:

```bash
python3 -m venv .venv
.venv/bin/pip install <cloned-repo>/mcp
```

- Claude Code: `claude mcp add blender --scope user -- <repo>/.venv/bin/blender-mcp --transport stdio`
- ZCode (`~/.zcode/cli/config.json`):
  ```json
  {"mcp": {"servers": {"blender": {"command": "<repo>/.venv/bin/blender-mcp", "args": ["--transport", "stdio"]}}}}
  ```

The tools appear after a new session (`execute_blender_code`, screenshots,
renders, documentation search). Check with `python3 tests/test_transport.py`.

### Runtime notes

- The add-on does not listen in background mode (`blender -b`); headless work
  runs scripts directly (`scripts/bg_run.py`).
- Executed code runs from a main-thread timer with a restricted context:
  `bpy.context.active_object` raises; use `bpy.context.view_layer.objects.active`.
- The add-on's weak sandbox blocks `wm.quit_blender`, `wm.read_factory_settings`,
  `wm.read_factory_userpref` and `wm.read_userpref`; for an empty scene use
  `bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)`.
- Two socket add-ons on one port collide: if another Blender MCP add-on is
  installed, give it a different port.

### Fallbacks

1. Community add-on [ahujasid/blender-mcp](https://github.com/ahujasid/blender-mcp)
   (`uvx mcp-for-blender`); its socket uses a different protocol than
   `blender_client.py`.
2. Headless only: `blender -b file.blend -P script.py` through `scripts/bg_run.py`.

## D. Tests

```bash
python3 tests/run_all.py          # headless suite, about 4 minutes
python3 tests/run_all.py --live   # plus live tests against a running Blender
```

---
**Verified on:** Blender 5.2.2 LTS (build 2026-09-15), blender_mcp 1.0.2
(server) and 1.0.0 (add-on), Python 3.14.7, Fedora-based Linux.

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

Verified setup (Blender 5.2 LTS, official blender-mcp from Blender Lab):

1. **MCP server** (stdlib bridge): source at
   `https://projects.blender.org/lab/blender_mcp` (repo: `mcp/` subdirectory).
   ```bash
   python3 -m venv .venv
   .venv/bin/pip install <cloned-repo>/mcp
   # provides: .venv/bin/blender-mcp
   ```
2. **Blender add-on**: zip `addon/blender_mcp_addon/` and install:
   ```bash
   zip -qr mcp-addon.zip blender_mcp_addon   # from addon/ dir
   blender --background --command extension install-file -r user_default mcp-addon.zip
   ```
3. **Enable + autostart** (extension module id: `bl_ext.user_default.mcp`):
   ```bash
   blender -b --python-expr "
   import bpy, addon_utils
   addon_utils.enable('bl_ext.user_default.mcp', default_set=True)
   bpy.context.preferences.addons['bl_ext.user_default.mcp'].preferences.use_autostart = True
   bpy.ops.wm.save_userpref()"
   ```
4. **Online access** (Blender 4.2+ blocks add-on networking by default —
   in 5.2 the pref lives in `preferences.system.use_online_access`, NOT
   `filepaths`):
   ```bash
   blender -b --python-expr "
   import bpy
   bpy.context.preferences.system.use_online_access = True
   bpy.ops.wm.save_userpref()"
   ```
   (CLI equivalent: `blender --online-mode`.)
5. **ZCode MCP config** (`~/.zcode/cli/config.json`, user scope):
   ```json
   {"mcp": {"servers": {"blender": {
       "command": "<repo>/.venv/bin/blender-mcp",
       "args": ["--transport", "stdio"]}}}}
   ```
   Restart ZCode; tools appear as `mcp__blender__*` (26 tools incl.
   `execute_blender_code`, screenshots, renders, doc search).
6. **Verify**: launch Blender GUI (autostart opens localhost:9876 within
   ~4 s), then run `python3 tests/test_transport.py`.

### Runtime notes (verified 2026-10-25)

- Addon autostart is intentionally skipped in `blender -b` (background) —
  the server only auto-starts in GUI mode. Headless use = `blender -b` + `-P`.
- Executed code runs via a main-thread timer → **restricted context**:
  `bpy.context.active_object` raises AttributeError; use
  `bpy.context.view_layer.objects.active` and `getattr(context, "window", None)`.
- The addon's `weak_sandbox` blocks `wm.quit_blender`, `wm.read_factory_settings`,
  `wm.read_factory_userpref`, `wm.read_userpref` with helpful messages;
  use `bpy.ops.wm.read_homefile(use_empty=True, use_factory_startup=True)` instead.
- Return data through the `result` dict variable (JSON-serializable).

### Fallback chain

If the official add-on misbehaves, in order:

1. Community [ahujasid/mcp-for-blender](https://github.com/ahujasid/mcp-for-blender)
   (socket add-on, port 9876 + `uvx blender-mcp`).
2. Custom minimal socket bridge (~200 lines, this repo, `scripts/`).
3. Headless batch only: `blender -b file.blend -P script.py` via
   `scripts/bg_run.py`.

---
**Verified on**: Blender 5.2.2 LTS (`/usr/bin/blender`, build 2026-09-15),
blender_mcp v1.0.2 (server) / v1.0.0 (add-on), Python 3.14.7, Fedora-based
Linux (Nobara). Spike passed 2026-10-25: 26 MCP tools listed, cube created and
read back over stdio→addon→Blender, reconnect preserved scene state
(`session_uid` stable).

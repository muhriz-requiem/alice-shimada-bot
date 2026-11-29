# MCP setup for this project

> **Read `RESEARCH.md` first.** Driving Claude Desktop with windows-mcp is
> prohibited by Anthropic's Consumer ToS (3.7: no automated access except via an
> API key or where permitted) and the Store/MSIX build has known local-MCP bugs.
> The sanctioned route is `claude -p` headless with an API key. The two links
> below are still useful, but the first one is desktop automation in general —
> not a way to drive Claude.

Two separate MCP links, on purpose. Do not merge them.

| link | who drives | what it is for |
|---|---|---|
| OpenCode → `windows-mcp` | this agent | controls the Windows desktop (screenshot, click, type, focus windows) so it can operate Claude Desktop |
| Claude Desktop → `mcp-for-blender` | Claude | runs Python inside the live Blender, so Claude can model |

One agent should not own both: if Claude also had desktop control, two agents
would fight over the same mouse.

## 1. OpenCode → windows-mcp (desktop control)

Config: `C:\Users\muhri\.config\opencode\opencode.jsonc` (backup:
`opencode.jsonc.bak-windowsmcp`)

```jsonc
"windows-mcp": {
  "type": "local",
  "command": ["C:\\Users\\muhri\\.local\\bin\\uvx.exe", "windows-mcp", "serve"],
  "environment": {
    "ANONYMIZED_TELEMETRY": "false",
    "WINDOWS_MCP_SCREENSHOT_SCALE": "0.5",
    "WINDOWS_MCP_MAX_IMAGE_SIZE": "1280x720"
  }
}
```

- Screenshots are capped at 1280x720 / 50 % so tool results stay inside the
  context limit; a 4K PNG per call would flood it.
- Tools only appear after OpenCode reloads its MCP servers (restart the session).
- Verified: `uvx windows-mcp --help` works (83 packages cached), config parses.
- `windows-mcp` needs Python 3.14; `uvx` fetches it, the system 3.12 is untouched.

First desktop action raises a consent prompt ("Allow now", 10 s countdown);
an unanswered countdown still hands over, so unattended runs continue. Taking
the mouse back, or `Ctrl+Alt+Shift+Backspace`, returns control to the user.

## 2. Claude Desktop → mcp-for-blender (Claude drives Blender)

Claude Desktop here is the **MSIX/Store build**, so:

- config: `%LOCALAPPDATA%\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude\claude_desktop_config.json`
  (not `%APPDATA%\Claude\`)
- the sandbox does **not** inherit PATH, so the config uses the full path to
  `uvx.exe`; a bare `"uvx"` fails with `spawn uvx ENOENT`

Addon installed to
`%APPDATA%\Blender Foundation\Blender\5.2\scripts\addons\blender_mcp.py`
and enabled in Blender's preferences (saved, so it survives restarts).

Verified: launching Blender opens the socket — `127.0.0.1:9876` listening.

Note: `uvx mcp-for-blender install-addon` exits 1 on this machine after copying
the addon, because it tries to print an arrow (`→`) to a cp1252 console. The
copy itself succeeds; set `PYTHONIOENCODING=utf-8` if the message matters.

## Order of operations when handing work to Claude

1. Blender open (the addon starts the socket itself).
2. Claude Desktop restarted after a config change (quit from the tray, not just
   the window).
3. Give Claude `desktop/convert/printable/CLAUDE_BRIEF.md` first — it is written
   for a session with no prior context, so it also covers account switches.
4. Keep exactly one Blender MCP server running; two clients on port 9876
   conflict.

## Account switching

The brief is the context that survives a switch: it carries the mission, the
reference paths, the measured traps and the acceptance tests. What does **not**
survive is the desktop-control consent state and the Blender addon socket, so
after switching accounts: restart Claude Desktop, reopen Blender, then hand over
the brief again.

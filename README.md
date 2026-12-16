# SFX Library MCP Server

A local Model Context Protocol (MCP) server that indexes the sound library in this folder (`kenney_interface-sounds/Audio/` and any other `.ogg`, `.wav`, `.mp3`, `.flac` files) so any MCP-compatible agent can search, inspect, audition, convert, and copy sound effects into projects.

## Available Tools

- `list_categories` — List all sound categories with counts, tags, descriptions, and sample IDs.
- `search_sounds` — Search by keyword (`query`), `category`, and duration range (`min_duration_ms`, `max_duration_ms`).
- `get_sound_info` — Get full metadata, `file_path`, `file_uri`, license, and attribution for a sound ID.
- `copy_sound_to` — Copy a sound to a target path, optionally converting format (`ogg`, `wav`, `mp3`, `flac`) or adjusting gain (`volume_db`).
- `get_sound_base64` — Return base64-encoded audio bytes (with optional format conversion).
- `preview_sound` — Audition a sound locally (Windows).
- `reload_library` — Rescan the folder for newly added audio files.

## Resources

- `sfx://catalog` — Full JSON catalog of categories and sounds.
- `sfx://license` — License text from `kenney_interface-sounds/License.txt` (CC0 1.0).

## Setup for Any Agent

Add the following to your MCP client configuration (for Antigravity: `~/.gemini/config/mcp_config.json`; also works in Claude Desktop, Cursor, Windsurf, etc.):

```json
{
  "mcpServers": {
    "sfx-library": {
      "command": "python",
      "args": [
        "d:/project/appoint/saas video/SFX/server.py"
      ]
    }
  }
}
```

### Dependencies

Already installed in the current Python environment; if running elsewhere:

```bash
pip install -r requirements.txt
```

Format conversion (`wav`/`mp3`/`flac`) uses `pydub` + `ffmpeg` (already available on `PATH`).

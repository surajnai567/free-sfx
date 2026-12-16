"""MCP server exposing the local sound effects library to any MCP-compatible agent."""

from __future__ import annotations

import base64
import io
import json
import platform
import tempfile
from pathlib import Path
from typing import Any

from mcp.server.mcpserver import MCPServer

from library import EXPORT_FORMATS, SoundLibrary

lib = SoundLibrary()

mcp = MCPServer(
    "sfx-library",
    instructions=(
        "Local Sound Effects (SFX) Library MCP Server. "
        "Use list_categories and search_sounds to discover UI/UX sound effects, "
        "get_sound_info for file paths and metadata, copy_sound_to to copy or convert "
        "sounds (ogg/wav/mp3/flac) into a project, and get_sound_base64 when direct "
        "file access is unavailable."
    ),
)


@mcp.tool()
def list_categories() -> list[dict[str, Any]]:
    """List all sound categories in the library with counts, descriptions, tags, and sample IDs."""
    return lib.list_categories()


@mcp.tool()
def search_sounds(
    query: str = "",
    category: str = "",
    min_duration_ms: float | None = None,
    max_duration_ms: float | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Search the sound library by keyword, category, and duration range.

    Args:
        query: Space-separated keywords matching sound ID, category, tags, or description
               (e.g. 'success chime', 'button click', 'modal open', 'error').
        category: Optional exact category filter (e.g. 'click', 'confirmation', 'error').
        min_duration_ms: Minimum duration in milliseconds.
        max_duration_ms: Maximum duration in milliseconds.
        limit: Maximum number of results to return (1-100, default 20).
    """
    return lib.search(
        query=query,
        category=category,
        min_duration_ms=min_duration_ms,
        max_duration_ms=max_duration_ms,
        limit=limit,
    )


@mcp.tool()
def get_sound_info(sound_id: str) -> dict[str, Any]:
    """Get full metadata and file path for a specific sound.

    Args:
        sound_id: Sound ID (e.g. 'click_001') or filename (e.g. 'click_001.ogg').
    """
    asset = lib.get(sound_id)
    data = asset.to_dict()
    data["file_uri"] = Path(asset.file_path).as_uri()
    return data


@mcp.tool()
def copy_sound_to(
    sound_id: str,
    destination_path: str,
    output_format: str | None = None,
    volume_db: float = 0.0,
) -> dict[str, Any]:
    """Copy a sound into a target path, optionally converting format or adjusting volume.

    Args:
        sound_id: Sound ID (e.g. 'confirmation_001') or filename.
        destination_path: Destination file path (parent directories are created automatically).
        output_format: Optional format ('ogg', 'wav', 'mp3', 'flac'). Defaults to destination extension or source format.
        volume_db: Optional gain adjustment in decibels (e.g. -6.0 for quieter, +3.0 for louder).
    """
    return lib.export_sound(
        sound_id=sound_id,
        destination_path=destination_path,
        output_format=output_format,
        volume_db=volume_db,
    )


@mcp.tool()
def get_sound_base64(sound_id: str, output_format: str | None = None) -> dict[str, Any]:
    """Return a sound's audio bytes as base64, optionally converted to another format.

    Args:
        sound_id: Sound ID (e.g. 'click_001') or filename.
        output_format: Optional format ('ogg', 'wav', 'mp3', 'flac'). Defaults to source format.
    """
    asset = lib.get(sound_id)
    target_fmt = (output_format or asset.format).lower()
    if target_fmt not in EXPORT_FORMATS:
        raise ValueError(f"Unsupported output_format '{target_fmt}'. Supported: {sorted(EXPORT_FORMATS)}")

    src = Path(asset.file_path)
    if target_fmt == asset.format:
        raw_bytes = src.read_bytes()
    else:
        from pydub import AudioSegment

        buf = io.BytesIO()
        AudioSegment.from_file(str(src)).export(buf, format=target_fmt)
        raw_bytes = buf.getvalue()

    mime_map = {
        "ogg": "audio/ogg",
        "wav": "audio/wav",
        "mp3": "audio/mpeg",
        "flac": "audio/flac",
    }
    return {
        "sound_id": asset.id,
        "format": target_fmt,
        "mime_type": mime_map[target_fmt],
        "size_bytes": len(raw_bytes),
        "base64": base64.b64encode(raw_bytes).decode("ascii"),
    }


@mcp.tool()
def preview_sound(sound_id: str) -> dict[str, Any]:
    """Play a sound locally on the host machine for quick auditioning.

    Args:
        sound_id: Sound ID (e.g. 'click_001') or filename.
    """
    asset = lib.get(sound_id)
    if platform.system() != "Windows":
        return {
            "played": False,
            "sound_id": asset.id,
            "message": f"Local playback is only implemented on Windows; file is at {asset.file_path}",
        }

    import winsound
    from pydub import AudioSegment

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = Path(tmp.name)

    try:
        AudioSegment.from_file(asset.file_path).export(str(tmp_path), format="wav")
        winsound.PlaySound(str(tmp_path), winsound.SND_FILENAME)
    finally:
        tmp_path.unlink(missing_ok=True)

    return {"played": True, "sound_id": asset.id, "duration_ms": asset.duration_ms}


@mcp.tool()
def reload_library() -> dict[str, Any]:
    """Rescan the sound library folder to pick up newly added audio files."""
    count = lib.reload()
    return {"root_dir": str(lib.root_dir), "total_sounds": count}


@mcp.resource("sfx://catalog")
def get_catalog_resource() -> str:
    """Full JSON catalog of categories and indexed sounds."""
    return json.dumps(
        {
            "root_dir": str(lib.root_dir),
            "total_sounds": len(lib.sounds),
            "categories": lib.list_categories(),
            "sounds": [asset.to_dict() for asset in lib.sounds.values()],
        },
        indent=2,
    )


@mcp.resource("sfx://license")
def get_license_resource() -> str:
    """License text for the bundled sound library."""
    return lib.license_text or "No License.txt found."


if __name__ == "__main__":
    mcp.run()

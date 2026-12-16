"""Sound library indexing, search, and audio export utilities."""

from __future__ import annotations

import os
import re
import shutil
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import soundfile as sf

SUPPORTED_EXTENSIONS = {".ogg", ".wav", ".mp3", ".flac"}
EXPORT_FORMATS = {"ogg", "wav", "mp3", "flac"}

# Semantic enrichment for Kenney Interface Sounds and common UI/UX SFX prefixes.
CATEGORY_METADATA: dict[str, dict[str, Any]] = {
    "back": {
        "description": "Navigation back, cancel, or step-backward UI sounds.",
        "tags": ["ui", "navigation", "back", "cancel", "return", "menu"],
    },
    "bong": {
        "description": "Resonant bell or chime tone for notifications or emphasis.",
        "tags": ["ui", "notification", "bell", "chime", "alert", "tone"],
    },
    "click": {
        "description": "Crisp button clicks and tactile tap sounds.",
        "tags": ["ui", "button", "click", "tap", "press", "mouse", "select"],
    },
    "close": {
        "description": "Window, modal, drawer, or menu closing sounds.",
        "tags": ["ui", "window", "modal", "close", "dismiss", "hide", "transition"],
    },
    "confirmation": {
        "description": "Positive confirmation chimes for success or completed actions.",
        "tags": ["ui", "success", "confirm", "positive", "complete", "done", "chime"],
    },
    "drop": {
        "description": "Drag-and-drop placement or item release sounds.",
        "tags": ["ui", "drag", "drop", "place", "release", "move"],
    },
    "error": {
        "description": "Negative feedback tones for errors, invalid input, or warnings.",
        "tags": ["ui", "error", "fail", "invalid", "warning", "alert", "negative"],
    },
    "glass": {
        "description": "Crystalline glass tap and shimmer UI sounds.",
        "tags": ["ui", "glass", "crystal", "tap", "shimmer", "chime"],
    },
    "glitch": {
        "description": "Digital glitch and static distortion effects.",
        "tags": ["sfx", "glitch", "digital", "static", "cyber", "distortion", "error"],
    },
    "maximize": {
        "description": "Rising transition sounds for expanding or maximizing UI elements.",
        "tags": ["ui", "window", "maximize", "expand", "open", "grow", "transition"],
    },
    "minimize": {
        "description": "Falling transition sounds for collapsing or minimizing UI elements.",
        "tags": ["ui", "window", "minimize", "collapse", "shrink", "transition"],
    },
    "open": {
        "description": "Window, modal, drawer, or menu opening sounds.",
        "tags": ["ui", "window", "modal", "open", "show", "appear", "transition"],
    },
    "pluck": {
        "description": "Short melodic pluck sounds for subtle UI interactions.",
        "tags": ["ui", "pluck", "melodic", "soft", "subtle", "pop"],
    },
    "question": {
        "description": "Inquisitive rising tones for prompts, tooltips, or help dialogs.",
        "tags": ["ui", "question", "prompt", "help", "tooltip", "info", "dialog"],
    },
    "scratch": {
        "description": "Short textured scratch and swipe sound effects.",
        "tags": ["sfx", "scratch", "swipe", "texture", "transition"],
    },
    "scroll": {
        "description": "Subtle ticks and swooshes for scrolling or list movement.",
        "tags": ["ui", "scroll", "list", "wheel", "tick", "move"],
    },
    "select": {
        "description": "Selection and focus-change sounds for menus and controls.",
        "tags": ["ui", "select", "focus", "highlight", "menu", "option"],
    },
    "switch": {
        "description": "Mechanical switch and state-change clicks.",
        "tags": ["ui", "switch", "change", "mode", "tab", "click"],
    },
    "tick": {
        "description": "Micro-ticks for timers, counters, sliders, and hover states.",
        "tags": ["ui", "tick", "timer", "countdown", "slider", "hover", "subtle"],
    },
    "toggle": {
        "description": "Two-state toggle sounds for checkboxes and switches.",
        "tags": ["ui", "toggle", "checkbox", "switch", "on", "off"],
    },
}


@dataclass(frozen=True)
class SoundAsset:
    """Metadata for a single sound file in the library."""

    id: str
    name: str
    category: str
    description: str
    tags: list[str]
    format: str
    duration_ms: float
    sample_rate: int
    channels: int
    size_bytes: int
    file_path: str
    relative_path: str
    license: str
    attribution: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _infer_category(stem: str, rel_path: Path) -> str:
    match = re.match(r"^([a-zA-Z0-9-]+?)_\d+$", stem)
    if match:
        return match.group(1).lower()
    if len(rel_path.parts) > 1:
        parent = rel_path.parts[-2].lower()
        if parent not in {"audio", "sounds", "sfx"}:
            return parent
    return stem.lower()


def _read_audio_metadata(path: Path) -> tuple[float, int, int]:
    try:
        info = sf.info(str(path))
        duration_ms = round(float(info.duration) * 1000.0, 2)
        return duration_ms, int(info.samplerate), int(info.channels)
    except Exception:
        return 0.0, 0, 0


class SoundLibrary:
    """Indexes and serves sounds from the local SFX workspace."""

    def __init__(self, root_dir: Path | None = None) -> None:
        env_dir = os.environ.get("SFX_LIBRARY_DIR")
        self.root_dir = Path(env_dir).resolve() if env_dir else (root_dir or Path(__file__).resolve().parent)
        self.sounds: dict[str, SoundAsset] = {}
        self.license_text: str = ""
        self.reload()

    def reload(self) -> int:
        """Scan root_dir for supported audio files and rebuild the in-memory index."""
        self.sounds.clear()
        license_path = self.root_dir / "kenney_interface-sounds" / "License.txt"
        if license_path.is_file():
            self.license_text = license_path.read_text(encoding="utf-8", errors="replace").strip()

        audio_files = sorted(
            p
            for p in self.root_dir.rglob("*")
            if p.is_file()
            and p.suffix.lower() in SUPPORTED_EXTENSIONS
            and ".venv" not in p.parts
            and "__pycache__" not in p.parts
        )

        for path in audio_files:
            rel_path = path.relative_to(self.root_dir)
            stem = path.stem
            sound_id = stem if stem not in self.sounds else rel_path.with_suffix("").as_posix().replace("/", "__")
            category = _infer_category(stem, rel_path)
            cat_meta = CATEGORY_METADATA.get(category, {})
            description = cat_meta.get(
                "description",
                f"{category.replace('_', ' ').title()} sound effect ({path.name}).",
            )
            tags = list(dict.fromkeys([category, *cat_meta.get("tags", ["sfx"])]))
            duration_ms, sample_rate, channels = _read_audio_metadata(path)

            is_kenney = "kenney_interface-sounds" in path.parts
            self.sounds[sound_id] = SoundAsset(
                id=sound_id,
                name=path.name,
                category=category,
                description=description,
                tags=tags,
                format=path.suffix.lstrip(".").lower(),
                duration_ms=duration_ms,
                sample_rate=sample_rate,
                channels=channels,
                size_bytes=path.stat().st_size,
                file_path=str(path.resolve()),
                relative_path=rel_path.as_posix(),
                license="CC0 1.0 Universal (Public Domain)" if is_kenney else "Local Library Asset",
                attribution="Kenney (www.kenney.nl) - optional" if is_kenney else "",
            )

        return len(self.sounds)

    def list_categories(self) -> list[dict[str, Any]]:
        """Return all categories with sound counts, tags, and descriptions."""
        grouped: dict[str, list[SoundAsset]] = {}
        for asset in self.sounds.values():
            grouped.setdefault(asset.category, []).append(asset)

        result = []
        for category in sorted(grouped):
            items = grouped[category]
            cat_meta = CATEGORY_METADATA.get(category, {})
            result.append(
                {
                    "category": category,
                    "count": len(items),
                    "description": cat_meta.get("description", items[0].description),
                    "tags": cat_meta.get("tags", items[0].tags),
                    "sample_ids": [item.id for item in items[:3]],
                }
            )
        return result

    def search(
        self,
        query: str = "",
        category: str = "",
        min_duration_ms: float | None = None,
        max_duration_ms: float | None = None,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        """Search sounds by keyword, category, and duration."""
        terms = [t for t in re.split(r"[\s,]+", query.strip().lower()) if t]
        cat_filter = category.strip().lower()
        scored: list[tuple[int, SoundAsset]] = []

        for asset in self.sounds.values():
            if cat_filter and asset.category.lower() != cat_filter:
                continue
            if min_duration_ms is not None and asset.duration_ms < min_duration_ms:
                continue
            if max_duration_ms is not None and asset.duration_ms > max_duration_ms:
                continue

            if not terms:
                scored.append((0, asset))
                continue

            score = 0
            haystack_id = asset.id.lower()
            haystack_cat = asset.category.lower()
            haystack_tags = " ".join(asset.tags).lower()
            haystack_desc = asset.description.lower()

            matched_all = True
            for term in terms:
                if term == haystack_id:
                    score += 100
                elif term in haystack_id:
                    score += 40
                elif term == haystack_cat:
                    score += 35
                elif term in haystack_tags:
                    score += 20
                elif term in haystack_desc:
                    score += 10
                else:
                    matched_all = False
                    break

            if matched_all:
                scored.append((score, asset))

        scored.sort(key=lambda pair: (-pair[0], pair[1].id))
        clamped_limit = max(1, min(limit, 100))
        return [asset.to_dict() for _, asset in scored[:clamped_limit]]

    def get(self, sound_id: str) -> SoundAsset:
        """Resolve a sound by ID or filename."""
        key = sound_id.strip()
        if key in self.sounds:
            return self.sounds[key]
        stem = Path(key).stem
        if stem in self.sounds:
            return self.sounds[stem]
        raise KeyError(f"Sound '{sound_id}' not found. Use search_sounds() to discover valid IDs.")

    def export_sound(
        self,
        sound_id: str,
        destination_path: str,
        output_format: str | None = None,
        volume_db: float = 0.0,
    ) -> dict[str, Any]:
        """Copy or convert a sound to destination_path, optionally adjusting gain."""
        asset = self.get(sound_id)
        src = Path(asset.file_path)
        dest = Path(destination_path).expanduser().resolve()
        dest.parent.mkdir(parents=True, exist_ok=True)

        target_fmt = (output_format or dest.suffix.lstrip(".") or asset.format).lower()
        if target_fmt not in EXPORT_FORMATS:
            raise ValueError(f"Unsupported output_format '{target_fmt}'. Supported: {sorted(EXPORT_FORMATS)}")

        if target_fmt == asset.format and abs(volume_db) < 1e-6:
            shutil.copy2(src, dest)
        else:
            from pydub import AudioSegment

            segment = AudioSegment.from_file(str(src))
            if abs(volume_db) >= 1e-6:
                segment = segment.apply_gain(volume_db)
            segment.export(str(dest), format=target_fmt)

        return {
            "sound_id": asset.id,
            "source_path": str(src),
            "destination_path": str(dest),
            "format": target_fmt,
            "volume_db": volume_db,
            "size_bytes": dest.stat().st_size,
        }

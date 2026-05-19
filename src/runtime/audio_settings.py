from __future__ import annotations

import json
from pathlib import Path


DEFAULT_AUDIO_SETTINGS = {"volume": 50}


def _audio_settings_path(root: Path) -> Path:
    return root / "runtime" / "audio_settings.json"


def read_audio_settings(root: Path) -> dict:
    path = _audio_settings_path(root)
    if not path.exists():
        return dict(DEFAULT_AUDIO_SETTINGS)

    data = json.loads(path.read_text(encoding="utf-8"))
    settings = dict(DEFAULT_AUDIO_SETTINGS)
    settings.update(data)
    return settings


def write_audio_settings(root: Path, settings: dict) -> Path:
    path = _audio_settings_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    merged = dict(DEFAULT_AUDIO_SETTINGS)
    merged.update(settings)
    path.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    return path

"""Lightweight settings loader.

Reads ``config/settings.yaml`` (a copy of ``settings.example.yaml``) layered over built-in
defaults, and resolves runtime paths. Kept deliberately small; later tasks extend it as new
sections are actually used. Relative paths in the file are resolved from the project root.
"""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

# .../src/social_scheduler/core/config.py -> parents[3] == project root
PROJECT_ROOT = Path(__file__).resolve().parents[3]

DB_FILENAME = "poster.sqlite"
JOBSTORE_FILENAME = "jobstore.sqlite"

# Minimal defaults; mirrors the relevant slice of config/settings.example.yaml.
_DEFAULTS: dict[str, Any] = {
    "paths": {
        "media_dir": "media",
        "data_dir": "data",
        "credentials_dir": "credentials",
    },
}


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            base[key] = _deep_merge(base[key], value)
        else:
            base[key] = value
    return base


def load_settings(path: str | Path | None = None) -> dict[str, Any]:
    """Load settings, layering ``settings.yaml`` (if present) over :data:`_DEFAULTS`."""
    if path is None:
        path = PROJECT_ROOT / "config" / "settings.yaml"
    path = Path(path)
    settings = copy.deepcopy(_DEFAULTS)
    if path.exists():
        loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        settings = _deep_merge(settings, loaded)
    return settings


def resolve_path(value: str | Path, *, root: Path = PROJECT_ROOT) -> Path:
    """Resolve a possibly-relative config path against the project root."""
    p = Path(value)
    return p if p.is_absolute() else root / p


def get_data_dir(settings: dict[str, Any], *, root: Path = PROJECT_ROOT) -> Path:
    """Directory holding the SQLite db, jobstore, and logs."""
    raw = settings.get("paths", {}).get("data_dir", "data")
    return resolve_path(raw, root=root)


def get_db_path(settings: dict[str, Any], *, root: Path = PROJECT_ROOT) -> Path:
    """Absolute path to the post-queue SQLite database."""
    return get_data_dir(settings, root=root) / DB_FILENAME


def get_jobstore_path(settings: dict[str, Any], *, root: Path = PROJECT_ROOT) -> Path:
    """Absolute path to APScheduler's persistent SQLite jobstore (separate from the post queue)."""
    return get_data_dir(settings, root=root) / JOBSTORE_FILENAME

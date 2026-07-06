"""Tests for the settings loader — no network, no browser."""

from __future__ import annotations

from pathlib import Path

from social_scheduler import config


def test_defaults_when_no_settings_file(tmp_path: Path) -> None:
    settings = config.load_settings(tmp_path / "does-not-exist.yaml")
    assert settings["browser"]["cdp_url"] == "http://localhost:9222"
    assert settings["defaults"]["timezone"] == "Asia/Kolkata"
    assert settings["paths"]["data_dir"] == "data"


def test_settings_file_overrides_defaults_deeply(tmp_path: Path) -> None:
    settings_file = tmp_path / "settings.yaml"
    settings_file.write_text(
        "browser:\n  cdp_url: http://localhost:9333\npaths:\n  data_dir: elsewhere\n",
        encoding="utf-8",
    )
    settings = config.load_settings(settings_file)
    assert settings["browser"]["cdp_url"] == "http://localhost:9333"
    # untouched sibling keys survive the merge
    assert settings["browser"]["user_data_dir"] == ""
    assert settings["paths"]["data_dir"] == "elsewhere"
    assert settings["paths"]["media_dir"] == "media"


def test_resolve_path_relative_and_absolute(tmp_path: Path) -> None:
    assert config.resolve_path("data", root=tmp_path) == tmp_path / "data"
    absolute = tmp_path / "abs"
    assert config.resolve_path(absolute, root=Path("ignored")) == absolute


def test_ledger_path_under_data_dir(tmp_path: Path) -> None:
    settings = {"paths": {"data_dir": "runtime"}}
    assert (
        config.get_ledger_path(settings, root=tmp_path)
        == tmp_path / "runtime" / config.LEDGER_FILENAME
    )

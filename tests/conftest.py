"""Shared pytest fixtures isolating temporary SQLite databases and export directories."""

from __future__ import annotations

from pathlib import Path

import pytest

from eco_arch_agent.config import reset_settings_cache
from eco_arch_agent.tools import standards_tools


@pytest.fixture(autouse=True)
def isolated_runtime_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Redirect SQLite databases and brief exports to per-test temporary folders."""
    db_path = tmp_path / "memory_and_vectors.db"
    session_db = tmp_path / "sessions.db"
    export_dir = tmp_path / "exports"

    monkeypatch.setenv("ECO_ARCH_MEMORY_DB_PATH", str(db_path))
    monkeypatch.setenv("ECO_ARCH_SESSION_DB_URL", f"sqlite+aiosqlite:///{session_db}")
    monkeypatch.setenv("ECO_ARCH_EXPORT_DIR", str(export_dir))

    reset_settings_cache()
    standards_tools._STORE_SINGLETON = None
    yield tmp_path
    reset_settings_cache()
    standards_tools._STORE_SINGLETON = None

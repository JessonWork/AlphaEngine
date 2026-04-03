"""DB path resolution: stable across cwd."""
from pathlib import Path

import pytest

from core.foundation.config import resolve_db_path


def test_resolve_db_absolute_unchanged(tmp_path):
    p = tmp_path / "abs.db"
    assert resolve_db_path(str(p)) == str(p.resolve())


def test_resolve_db_relative_to_project():
    """Relative path resolves against repo root (directory with pyproject.toml)."""
    resolved = resolve_db_path("./data/alphaengine.db")
    assert Path(resolved).name == "alphaengine.db"
    assert Path(resolved).parent.name == "data"
    assert (Path(resolved).parent.parent / "pyproject.toml").is_file()


def test_resolve_db_custom_relative():
    r = resolve_db_path("var/foo.db")
    assert r.endswith("foo.db")
    assert "var" in r

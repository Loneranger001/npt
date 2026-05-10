"""Pytest fixtures: route every test through a temporary SQLite file."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

# Repo root on sys.path so `import app` works without `pip install -e .`
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture(autouse=True)
def _isolated_db(tmp_path, monkeypatch):
    db_file = tmp_path / "trades.sqlite"
    monkeypatch.setenv("NPT_DB_PATH", str(db_file))
    # If app.db was already imported elsewhere, force a fresh schema in this DB.
    from app import db
    db.init_schema()
    yield

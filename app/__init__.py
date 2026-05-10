"""Flask app factory."""
from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv
from flask import Flask

REPO_ROOT = Path(__file__).resolve().parent.parent


def create_app() -> Flask:
    load_dotenv(REPO_ROOT / ".env")

    from app import db, routes

    db.init_schema()

    app = Flask(__name__)
    app.register_blueprint(routes.bp)
    return app


app = create_app()

"""Dog Size & Clothing Estimator application package."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from flask import Flask, flash, redirect, render_template, url_for

from .gemini_client import DEFAULT_MODEL
from .imaging import MAX_IMAGE_BYTES

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:  # pragma: no cover - optional dependency
        return
    load_dotenv(ROOT / ".env")


def create_app(test_config: dict | None = None) -> Flask:
    """Application factory used by ``app.py``, tests and WSGI servers."""
    _load_dotenv()
    app = Flask(
        __name__,
        template_folder=str(ROOT / "templates"),
        static_folder=str(ROOT / "static"),
    )
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        MAX_CONTENT_LENGTH=MAX_IMAGE_BYTES + 512 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        GEMINI_API_KEY=(os.environ.get("GEMINI_API_KEY") or "").strip(),
        GEMINI_MODEL=(os.environ.get("GEMINI_MODEL") or DEFAULT_MODEL).strip(),
    )
    if test_config:
        app.config.update(test_config)

    from .routes import bp

    app.register_blueprint(bp)

    @app.errorhandler(404)
    def not_found(_error):
        return render_template("404.html"), 404

    @app.errorhandler(413)
    def too_large(_error):
        flash(
            "That file is too large. Please upload an image smaller than "
            f"{MAX_IMAGE_BYTES // (1024 * 1024)} MB.",
            "error",
        )
        return redirect(url_for("main.upload"))

    @app.errorhandler(500)
    def server_error(_error):
        return render_template("500.html"), 500

    return app

"""Flask blueprint and route handlers."""

from __future__ import annotations

import base64
import re
from datetime import datetime
from pathlib import Path

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from .breed_info import get_dog_info
from .estimator import analyze_dog
from .gemini_client import get_api_key, get_model_name, mask_key, sdk_status
from .imaging import MAX_IMAGE_BYTES, ImageValidationError, process_upload
from .sizing import size_chart_for_display

bp = Blueprint("main", __name__)

SLIDESHOW_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg"}


def _dog_images_dir() -> Path:
    return Path(current_app.static_folder or "") / "dog_images"


def _natural_key(name: str) -> list[object]:
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", name)]


def list_slideshow_images() -> list[str]:
    """Return image file names from ``static/dog_images`` in natural order."""
    directory = _dog_images_dir()
    if not directory.is_dir():
        return []
    names = [
        entry.name
        for entry in directory.iterdir()
        if entry.is_file() and entry.suffix.lower() in SLIDESHOW_EXTENSIONS
    ]
    return sorted(names, key=_natural_key)


@bp.context_processor
def inject_globals() -> dict[str, object]:
    return {
        "current_year": datetime.now().year,
        "slideshow_images": list_slideshow_images(),
    }


@bp.route("/")
def index():
    return render_template("index.html")


@bp.route("/upload", methods=["GET", "POST"])
def upload():
    if request.method == "GET":
        return render_template("upload.html")

    file = request.files.get("image_file")
    if file is None or not file.filename:
        flash("Please choose a photo of your dog first.", "error")
        return redirect(url_for("main.upload"))

    try:
        data = file.read(MAX_IMAGE_BYTES + 1)
        image = process_upload(data)
    except ImageValidationError as exc:
        flash(str(exc), "error")
        return redirect(url_for("main.upload"))

    jpeg_bytes = image.to_jpeg_bytes()
    results = analyze_dog(
        jpeg_bytes,
        "image/jpeg",
        api_key=current_app.config.get("GEMINI_API_KEY"),
        model=current_app.config.get("GEMINI_MODEL"),
    )
    image_b64 = base64.b64encode(jpeg_bytes).decode("ascii")
    return render_template(
        "recommend.html",
        results=results,
        image_b64=image_b64,
        size_chart_for_display=size_chart_for_display(),
    )


@bp.route("/dog-details/<breed>", defaults={"age": "Unknown"})
@bp.route("/dog-details/<breed>/<age>")
def dog_details_page(breed: str, age: str):
    breed = (breed or "").strip()
    age = (age or "Unknown").strip()
    if len(breed) > 80 or len(age) > 40:
        return render_template("404.html"), 404

    info = get_dog_info(
        breed,
        age,
        api_key=current_app.config.get("GEMINI_API_KEY"),
        model=current_app.config.get("GEMINI_MODEL"),
    )
    if info is None:
        flash(
            "We could not identify a specific breed from that photo, so there "
            "are no breed details to show yet.",
            "warning",
        )
        return redirect(url_for("main.upload"))
    return render_template("dog_details.html", dog_info=info)


@bp.route("/api/test")
def api_test():
    key = get_api_key(current_app.config.get("GEMINI_API_KEY"))
    result = {
        "api_key_configured": "Yes" if key else "No",
        "api_key_prefix": mask_key(key) or "(not set)",
        "gemini_model_name": get_model_name(current_app.config.get("GEMINI_MODEL")),
        "gemini_sdk_status": sdk_status(),
    }
    return render_template("api_test.html", result=result)

"""Upload validation and normalisation for dog photos."""

from __future__ import annotations

import base64
import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_FORMATS: dict[str, str] = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}
MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_DIMENSION = 1280
JPEG_QUALITY = 85


class ImageValidationError(ValueError):
    """Raised when an uploaded file cannot be used as a dog photo."""


@dataclass(frozen=True)
class ProcessedImage:
    image: Image.Image
    mime_type: str = "image/jpeg"

    @property
    def width(self) -> int:
        return self.image.width

    @property
    def height(self) -> int:
        return self.image.height

    def to_jpeg_bytes(self) -> bytes:
        buffer = io.BytesIO()
        self.image.save(buffer, format="JPEG", quality=JPEG_QUALITY, optimize=True)
        return buffer.getvalue()

    def to_base64(self) -> str:
        return base64.b64encode(self.to_jpeg_bytes()).decode("ascii")

    def to_data_uri(self) -> str:
        return f"data:{self.mime_type};base64,{self.to_base64()}"


def process_upload(data: bytes) -> ProcessedImage:
    """Validate raw upload bytes and return a normalised RGB image.

    The image is re-encoded without metadata (EXIF/GPS is dropped) and resized
    so the longest edge is at most ``MAX_DIMENSION`` pixels.
    """
    if not data:
        raise ImageValidationError("The uploaded file is empty.")
    if len(data) > MAX_IMAGE_BYTES:
        raise ImageValidationError(
            f"The image is too large. Please upload a file smaller than "
            f"{MAX_IMAGE_BYTES // (1024 * 1024)} MB."
        )

    try:
        with Image.open(io.BytesIO(data)) as probe:
            image_format = (probe.format or "").upper()
            if image_format not in ALLOWED_FORMATS:
                raise ImageValidationError(
                    "Unsupported image format. Please upload a JPG, PNG or WEBP photo."
                )
            probe.verify()
    except ImageValidationError:
        raise
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise ImageValidationError(
            "The file does not look like a valid image. Please try another photo."
        ) from exc

    try:
        with Image.open(io.BytesIO(data)) as image:
            image = ImageOps.exif_transpose(image)
            image.load()
            if image.mode in ("RGBA", "LA", "P"):
                # Flatten transparency onto white so JPEG output looks right.
                rgba = image.convert("RGBA")
                background = Image.new("RGB", rgba.size, (255, 255, 255))
                background.paste(rgba, mask=rgba.getchannel("A"))
                image = background
            else:
                image = image.convert("RGB")
            image.thumbnail((MAX_DIMENSION, MAX_DIMENSION), Image.Resampling.LANCZOS)
            return ProcessedImage(image=image.copy())
    except (OSError, SyntaxError, ValueError) as exc:
        raise ImageValidationError(
            "The image could not be read. Please try another photo."
        ) from exc

import io

import pytest
from PIL import Image, features

from dogsize import imaging
from dogsize.imaging import (
    MAX_DIMENSION,
    ImageValidationError,
    process_upload,
)


def test_process_png_returns_rgb_jpeg_result(png_bytes):
    processed = process_upload(png_bytes)
    assert processed.image.mode == "RGB"
    assert processed.mime_type == "image/jpeg"
    data = processed.to_jpeg_bytes()
    reopened = Image.open(io.BytesIO(data))
    assert reopened.format == "JPEG"
    assert processed.to_data_uri().startswith("data:image/jpeg;base64,")


def test_large_image_is_resized(jpeg_bytes):
    processed = process_upload(jpeg_bytes)
    assert max(processed.width, processed.height) <= MAX_DIMENSION


def test_transparent_png_is_flattened():
    buffer = io.BytesIO()
    Image.new("RGBA", (32, 32), (255, 0, 0, 0)).save(buffer, format="PNG")
    processed = process_upload(buffer.getvalue())
    assert processed.image.mode == "RGB"
    assert processed.image.getpixel((0, 0)) == (255, 255, 255)


def test_empty_upload_is_rejected():
    with pytest.raises(ImageValidationError, match="empty"):
        process_upload(b"")


def test_non_image_is_rejected():
    with pytest.raises(ImageValidationError, match="valid image"):
        process_upload(b"definitely not an image")


def test_gif_is_not_accepted():
    buffer = io.BytesIO()
    Image.new("RGB", (16, 16), (1, 2, 3)).save(buffer, format="GIF")
    with pytest.raises(ImageValidationError, match="Unsupported image format"):
        process_upload(buffer.getvalue())


def test_oversized_upload_is_rejected(png_bytes, monkeypatch):
    monkeypatch.setattr(imaging, "MAX_IMAGE_BYTES", 10)
    with pytest.raises(ImageValidationError, match="too large"):
        process_upload(png_bytes)


@pytest.mark.skipif(not features.check("webp"), reason="Pillow lacks WebP support")
def test_webp_is_accepted():
    buffer = io.BytesIO()
    Image.new("RGB", (24, 24), (10, 20, 30)).save(buffer, format="WEBP")
    processed = process_upload(buffer.getvalue())
    assert processed.width == 24

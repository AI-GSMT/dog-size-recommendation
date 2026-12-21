import io

import pytest
from PIL import Image

from dogsize import create_app


@pytest.fixture
def app():
    application = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "GEMINI_API_KEY": "",
            "GEMINI_MODEL": "gemini-test-model",
        }
    )
    return application


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def png_bytes():
    buffer = io.BytesIO()
    Image.new("RGB", (64, 48), (200, 120, 60)).save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture
def jpeg_bytes():
    buffer = io.BytesIO()
    Image.new("RGB", (320, 240), (90, 60, 30)).save(buffer, format="JPEG")
    return buffer.getvalue()

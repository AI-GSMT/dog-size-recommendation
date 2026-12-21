import io

from PIL import Image


def _upload(client, data, filename="dog.png"):
    return client.post(
        "/upload",
        data={"image_file": (io.BytesIO(data), filename)},
        content_type="multipart/form-data",
    )


def test_index_page(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"Find the Perfect Fit for Your Dog" in response.data
    assert b"data-slideshow" in response.data
    assert b"/static/css/style.css" in response.data


def test_upload_page(client):
    response = client.get("/upload")
    assert response.status_code == 200
    assert b"Upload Your Dog" in response.data
    assert b'enctype="multipart/form-data"' in response.data


def test_upload_results_demo_mode(client, png_bytes):
    response = _upload(client, png_bytes)
    assert response.status_code == 200
    assert b"Estimation Results" in response.data
    assert b"Demo mode" in response.data
    assert b"Recommended Size" in response.data
    assert b"Reference Clothing Chart" in response.data
    assert b'class="highlight"' in response.data


def test_upload_without_file_redirects(client):
    response = client.post("/upload", data={}, content_type="multipart/form-data")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/upload")
    follow = client.get(response.headers["Location"])
    assert b"Please choose a photo" in follow.data


def test_upload_invalid_file_shows_error(client):
    response = _upload(client, b"not an image", filename="dog.png")
    assert response.status_code == 302
    follow = client.get(response.headers["Location"])
    assert b"valid image" in follow.data


def test_dog_details_page(client):
    response = client.get("/dog-details/Golden_Retriever/Adult")
    assert response.status_code == 200
    assert b"Golden Retriever" in response.data
    assert b"Breed Overview" in response.data


def test_dog_details_unknown_redirects(client):
    response = client.get("/dog-details/Unknown/Adult")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/upload")


def test_dog_details_rejects_overlong_breed(client):
    response = client.get("/dog-details/" + "a" * 100 + "/Adult")
    assert response.status_code == 404


def test_api_test_without_key(client):
    response = client.get("/api/test")
    assert response.status_code == 200
    assert b"API Key Configured:</strong> No" in response.data
    assert b"github.com" not in response.data
    assert b"gemini-test-model" in response.data


def test_api_test_masks_key(app, client):
    app.config["GEMINI_API_KEY"] = "secret-test-key-123456"
    response = client.get("/api/test")
    assert response.status_code == 200
    assert b"secret-test-key-123456" not in response.data
    assert b"secr...(" in response.data


def test_not_found_page(client):
    response = client.get("/does-not-exist")
    assert response.status_code == 404
    assert b"404 - Page Not Found" in response.data


def test_static_dog_images_render(client):
    response = client.get("/")
    assert b"dog1.svg" in response.data


def test_upload_with_none_image_payload(client):
    buffer = io.BytesIO()
    Image.new("RGB", (16, 16), (0, 0, 0)).save(buffer, format="PNG")
    response = _upload(client, buffer.getvalue(), filename="photo.png")
    assert response.status_code == 200
    assert b"data:image/jpeg;base64," in response.data

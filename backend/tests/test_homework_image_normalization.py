import io

from PIL import Image

from services.data.homework_review.main import normalize_homework_image_bytes


def test_normalize_homework_image_bytes_downscales_large_images():
    image = Image.new("RGB", (3200, 2400), color=(255, 255, 255))
    raw = io.BytesIO()
    image.save(raw, format="JPEG", quality=96)

    normalized_bytes, mime = normalize_homework_image_bytes(raw.getvalue())

    normalized = Image.open(io.BytesIO(normalized_bytes))
    assert mime == "image/jpeg"
    assert max(normalized.size) <= 1280


def test_normalize_homework_image_bytes_keeps_small_images_readable():
    image = Image.new("RGB", (800, 600), color=(255, 255, 255))
    raw = io.BytesIO()
    image.save(raw, format="PNG")

    normalized_bytes, mime = normalize_homework_image_bytes(raw.getvalue())

    normalized = Image.open(io.BytesIO(normalized_bytes))
    assert mime in {"image/jpeg", "image/png"}
    assert normalized.size[0] <= 800
    assert normalized.size[1] <= 600

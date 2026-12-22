# SPDX-License-Identifier: AGPL-3.0-or-later
from io import BytesIO

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.core import files
from apps.core.files import validate_image


def test_a_small_file_with_too_many_pixels_is_refused(monkeypatch):
    out = BytesIO()
    Image.new("1", (300, 300)).save(out, "PNG")
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 10_000)
    with pytest.raises(ValidationError, match="too many pixels"):
        validate_image(SimpleUploadedFile("a.png", out.getvalue()))


def _photo(fmt, size=(64, 48), **options):
    out = BytesIO()
    Image.new("RGB", size, "red").save(out, fmt, **options)
    return SimpleUploadedFile("photo.jpg", out.getvalue())


def test_photos_over_the_pixel_limit_are_refused():
    side = int(files.MAX_IMAGE_PIXELS ** 0.5) + 10
    out = BytesIO()
    Image.new("1", (side, side)).save(out, "PNG")
    assert len(out.getvalue()) < 1_000_000  # small as a file
    with pytest.raises(ValidationError, match="too many pixels"):
        validate_image(SimpleUploadedFile("a.png", out.getvalue()))


@pytest.mark.parametrize("fmt", ["TIFF", "GIF", "BMP", "EPS"])
def test_only_jpeg_and_png_are_accepted(fmt):
    with pytest.raises(ValidationError, match="JPEG or PNG"):
        validate_image(_photo(fmt))
    validate_image(_photo("JPEG"))
    validate_image(_photo("PNG"))


def test_photos_are_scaled_down_and_turned_the_right_way_up():
    exif = Image.Exif()
    exif[0x0112] = 6  # taken with the camera on its side
    exif[0x010F] = "Camera maker"
    with Image.open(files.process_image(_photo("JPEG", (3000, 1500), exif=exif))) as img:
        assert img.size == (1000, 2000) and not img.getexif()

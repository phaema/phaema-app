# SPDX-License-Identifier: AGPL-3.0-or-later
from io import BytesIO

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from apps.core.files import validate_image


def test_a_small_file_with_too_many_pixels_is_refused(monkeypatch):
    out = BytesIO()
    Image.new("1", (300, 300)).save(out, "PNG")
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 10_000)
    with pytest.raises(ValidationError, match="too many pixels"):
        validate_image(SimpleUploadedFile("a.png", out.getvalue()))

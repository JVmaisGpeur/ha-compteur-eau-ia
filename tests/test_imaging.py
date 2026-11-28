"""Tests du traitement d'image : cadre, recadrage, netteté, reflets."""
from __future__ import annotations

import importlib.util
import io
import pathlib
import sys

import pytest

PIL = pytest.importorskip("PIL")
from PIL import Image, ImageDraw, ImageFilter  # noqa: E402

_P = pathlib.Path(__file__).resolve().parent.parent / "custom_components" / "compteur_eau_ia" / "imaging.py"
_spec = importlib.util.spec_from_file_location("imaging", _P)
imaging = importlib.util.module_from_spec(_spec)
sys.modules["imaging"] = imaging  # nécessaire aux dataclasses
_spec.loader.exec_module(imaging)


def _jpeg(img: Image.Image) -> bytes:
    out = io.BytesIO()
    img.save(out, "JPEG", quality=95)
    return out.getvalue()


def _meter(blur: float = 0, flash: bool = False) -> bytes:
    img = Image.new("RGB", (800, 600), (90, 90, 90))
    d = ImageDraw.Draw(img)
    d.rectangle((200, 250, 600, 350), fill=(240, 240, 240))
    for i in range(8):
        d.rectangle((215 + i * 48, 265, 245 + i * 48, 335), outline=(10, 10, 10), width=4)
    if flash:
        d.ellipse((380, 270, 440, 330), fill=(255, 255, 255))
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    return _jpeg(img)


def test_crop_box_bounds():
    assert imaging.crop_box(800, 600, 0, 0, 100, 100) == (0, 0, 800, 600)
    assert imaging.crop_box(800, 600, 25, 40, 50, 20) == (200, 240, 600, 360)
    x0, y0, x1, y1 = imaging.crop_box(800, 600, 99, 99, 100, 100)  # cadre hors image : ramené dedans
    assert x1 <= 800 and y1 <= 600 and x1 > x0 and y1 > y0


def test_full_frame_keeps_original():
    data = _meter()
    res = imaging.process(data, 0, 0, 100, 100)
    assert res.cropped == data
    assert res.preview.startswith(b"\xff\xd8")


def test_crop_size():
    res = imaging.process(_meter(), 25, 40, 50, 20)
    assert Image.open(io.BytesIO(res.cropped)).size == (400, 120)


def test_sharpness_and_glare():
    sharp = imaging.process(_meter(), 25, 40, 50, 20)
    blurred = imaging.process(_meter(blur=4), 25, 40, 50, 20)
    assert sharp.sharpness > blurred.sharpness * 3
    lit = imaging.process(_meter(flash=True), 25, 40, 50, 20)
    assert lit.glare > sharp.glare
    assert 0 <= sharp.brightness <= 100


def test_bad_image_passthrough():
    res = imaging.process(b"pas une image", 10, 10, 50, 50)
    assert res.cropped == b"pas une image" and res.sharpness is None

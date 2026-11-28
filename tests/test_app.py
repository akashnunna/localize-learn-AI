"""Comprehensive unit and integration test suite for Localize Learn AI."""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np
import pytest
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
SAMPLE_DIR = PROJECT_ROOT / "sample_images"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app import create_app  # noqa: E402
from config import Config  # noqa: E402
from services.image_processing import build_text_mask  # noqa: E402
from services.inpainting_service import InpaintingError, InpaintingService  # noqa: E402
from services.text_render_service import TextRenderService  # noqa: E402
from services.translation_service import TranslationError, TranslationService  # noqa: E402


@pytest.fixture()
def client():
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as test_client:
        yield test_client


def _make_png_bytes(width: int = 320, height: int = 200) -> bytes:
    img = Image.new("RGB", (width, height), (255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_health_and_root_endpoints(client):
    res_root = client.get("/")
    assert res_root.status_code == 200
    assert res_root.get_json()["status"] == "running"

    res_health = client.get("/api/health")
    assert res_health.status_code == 200
    data = res_health.get_json()
    assert data["status"] == "healthy"
    assert "png" in data["supported_formats"]

    res_langs = client.get("/api/languages")
    assert res_langs.status_code == 200
    langs = res_langs.get_json()
    assert any(l["code"] == "hi" for l in langs["target_languages"])
    assert any(l["code"] == "te" for l in langs["target_languages"])


def test_upload_validation_rejects_invalid_missing_corrupt_and_same_lang(client):
    # 1. Missing file
    res_missing = client.post(
        "/api/localize", data={"source_lang": "en", "target_lang": "hi"}
    )
    assert res_missing.status_code == 400

    # 2. Unsupported extension (.txt)
    res_txt = client.post(
        "/api/localize",
        data={
            "image": (io.BytesIO(b"not an image"), "notes.txt"),
            "source_lang": "en",
            "target_lang": "hi",
        },
        content_type="multipart/form-data",
    )
    assert res_txt.status_code == 400

    # 3. Corrupted bytes disguised as .png
    res_corrupt = client.post(
        "/api/localize",
        data={
            "image": (io.BytesIO(b"corrupted png bytes"), "fake.png"),
            "source_lang": "en",
            "target_lang": "hi",
        },
        content_type="multipart/form-data",
    )
    assert res_corrupt.status_code == 400

    # 4. Same source and target language
    res_same = client.post(
        "/api/localize",
        data={
            "image": (io.BytesIO(_make_png_bytes()), "diagram.png"),
            "source_lang": "en",
            "target_lang": "en",
        },
        content_type="multipart/form-data",
    )
    assert res_same.status_code == 400


def test_oversized_upload_rejected_413(client):
    app = client.application
    original_max = app.config["MAX_CONTENT_LENGTH"]
    app.config["MAX_CONTENT_LENGTH"] = 512  # 512 bytes for fast test
    try:
        res = client.post(
            "/api/localize",
            data={
                "image": (io.BytesIO(_make_png_bytes(400, 400)), "big.png"),
                "source_lang": "en",
                "target_lang": "hi",
            },
            content_type="multipart/form-data",
        )
        assert res.status_code == 413
    finally:
        app.config["MAX_CONTENT_LENGTH"] = original_max


def test_smart_mask_preserves_nearby_diagram_lines():
    # Draw white canvas with a black text block and a distinct blue arrow line outside it
    canvas = np.full((200, 320, 3), 255, dtype=np.uint8)
    cv2.putText(canvas, "Nucleus", (60, 85), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (15, 15, 15), 2)
    # Diagram arrow well outside text polygon
    cv2.line(canvas, (20, 150), (280, 150), (200, 50, 20), 3)

    detections = [
        {
            "bbox": [55, 58, 195, 94],
            "polygon": [[55, 58], [195, 58], [195, 94], [55, 94]],
        }
    ]
    mask = build_text_mask(canvas, detections)
    assert np.any(mask[62:88, 60:190] > 0), "Text pixels should be masked"
    assert np.all(mask[145:155, :] == 0), "Nearby diagram line must remain unmasked"


def test_translation_failure_and_real_indian_languages():
    svc = TranslationService()

    with pytest.raises(TranslationError):
        svc.translate_labels(["Nucleus"], "en", "en")

    with pytest.raises(TranslationError):
        svc.translate_labels(["Nucleus"], "en", "invalid_lang")

    # Verify live scientific terminology translation (requires internet)
    for target in ("hi", "te", "ta"):
        res = svc.translate_labels(["Evaporation", "Condensation", "Chloroplast"], "en", target)
        assert len(res["translations"]) == 3
        assert all(isinstance(t, str) and len(t.strip()) > 0 for t in res["translations"])
        # Ensure translated output differs from English input
        assert res["translations"] != ["Evaporation", "Condensation", "Chloroplast"]


def test_error_handling_for_ocr_translation_inpainting_failures(client):
    png = _make_png_bytes()

    with patch("services.ocr_service.OCRService.detect_text", side_effect=RuntimeError("OCR boom")):
        res = client.post(
            "/api/localize",
            data={"image": (io.BytesIO(png), "d.png"), "source_lang": "en", "target_lang": "hi"},
            content_type="multipart/form-data",
        )
        assert res.status_code == 500

    # Test InpaintingError validation directly
    inp = InpaintingService()
    with pytest.raises(InpaintingError):
        inp.inpaint(np.zeros((50, 50, 3), dtype=np.uint8), np.zeros((10, 10), dtype=np.uint8))


def test_multilingual_unicode_rendering():
    renderer = TextRenderService()
    base = np.full((320, 600, 3), 255, dtype=np.uint8)
    samples = [
        ("hi", "प्रकाश संश्लेषण", [40, 20, 340, 65]),
        ("te", "కిరణజన్య సంయోగక్రియ", [40, 80, 360, 125]),
        ("ta", "ஒளிச்சேர்க்கை", [40, 140, 340, 185]),
        ("kn", "ದ್ಯುತಿಸಂಶ್ಲೇಷಣೆ", [40, 200, 340, 245]),
        ("ml", "പ്രകാശസംശ്ലേഷണം", [40, 260, 360, 305]),
    ]
    for lang, text, bbox in samples:
        out = renderer.render_labels(
            base,
            [
                {
                    "bbox": bbox,
                    "translated_text": text,
                    "text_color": [20, 30, 50],
                    "bg_color": [255, 255, 255],
                    "has_uniform_bg": True,
                }
            ],
            target_lang=lang,
        )
        roi = out[bbox[1] : bbox[3], bbox[0] : bbox[2]]
        assert roi.min() < 200, f"Expected visible rendered text for language '{lang}'"


def test_full_end_to_end_localization_regenerate_and_download(client):
    sample_path = SAMPLE_DIR / "water_cycle.png"
    assert sample_path.exists(), "Sample water_cycle.png must exist"

    with sample_path.open("rb") as f:
        res = client.post(
            "/api/localize",
            data={
                "image": (f, "water_cycle.png"),
                "source_lang": "en",
                "target_lang": "hi",
            },
            content_type="multipart/form-data",
        )

    assert res.status_code == 200, res.get_json()
    payload = res.get_json()
    assert payload["success"] is True
    assert payload["processing_details"]["labels_count"] >= 3
    assert len(payload["detected_text"]) == len(payload["translated_text"])

    # Verify generated files exist and download endpoint works
    dl_res = client.get(payload["download_url"])
    assert dl_res.status_code == 200
    assert len(dl_res.data) > 5000

    # Verify non-destructive manual correction + regeneration
    first_region = payload["regions"][0]
    regen_res = client.post(
        "/api/regenerate",
        json={
            "job_id": payload["job_id"],
            "target_lang": "hi",
            "regions": [{"id": first_region["id"], "translated_text": "वाष्पीकरण"}],
        },
    )
    assert regen_res.status_code == 200
    regen_data = regen_res.get_json()
    assert regen_data["success"] is True
    assert regen_data["regions"][0]["translated_text"] == "वाष्पीकरण"

    # Verify downloaded regenerated file is valid image matching original dimensions
    dl_regen = client.get(regen_data["download_url"])
    assert dl_regen.status_code == 200
    with Image.open(io.BytesIO(dl_regen.data)) as out_img:
        assert out_img.size == (1200, 800)

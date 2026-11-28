"""OCR text detection and bounding-box extraction service using EasyOCR."""

from __future__ import annotations

import threading
from typing import Any

import cv2
import easyocr
import numpy as np
import torch

from config import Config
from services.image_processing import estimate_region_colors


class OCRError(RuntimeError):
    """Raised when OCR initialization or inference fails."""


class OCRService:
    """Thread-safe lazy-loading EasyOCR wrapper tuned for textbook diagrams."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._readers: dict[tuple[str, ...], easyocr.Reader] = {}
        self._gpu_available = self._resolve_gpu()

    @staticmethod
    def _resolve_gpu() -> bool:
        pref = Config.OCR_USE_GPU
        if pref == "true":
            return True
        if pref == "false":
            return False
        return bool(torch.cuda.is_available())

    def _get_reader(self, lang_codes: list[str]) -> easyocr.Reader:
        key = tuple(sorted(set(lang_codes)))
        with self._lock:
            if key not in self._readers:
                try:
                    Config.MODELS_FOLDER.mkdir(parents=True, exist_ok=True)
                    user_net_dir = Config.MODELS_FOLDER / "user_network"
                    user_net_dir.mkdir(parents=True, exist_ok=True)
                    self._readers[key] = easyocr.Reader(
                        list(key),
                        gpu=self._gpu_available,
                        model_storage_directory=str(Config.MODELS_FOLDER),
                        user_network_directory=str(user_net_dir),
                        verbose=False,
                    )
                except Exception as exc:
                    raise OCRError(
                        f"Failed to initialize EasyOCR for languages {list(key)}: {exc}"
                    ) from exc
            return self._readers[key]

    @staticmethod
    def _resolve_easyocr_langs(source_lang: str) -> tuple[list[str], str | None]:
        """Map application source_lang code to EasyOCR language list and optional warning."""
        if source_lang == "auto" or source_lang == "en":
            return ["en"], None

        meta = Config.LANGUAGES.get(source_lang)
        if not meta:
            return ["en"], f"Unknown source language '{source_lang}', defaulting to English OCR."

        ocr_code = meta["easyocr"]
        warning = None
        if source_lang in ("ml", "gu") and ocr_code == "en":
            warning = (
                f"EasyOCR does not ship a dedicated '{meta['name']}' recognition model; "
                "using English/Latin script detection."
            )
        langs = ["en"] if ocr_code == "en" else [ocr_code, "en"]
        return langs, warning

    def detect_text(
        self,
        image_bgr: np.ndarray,
        source_lang: str = "auto",
    ) -> dict[str, Any]:
        """Detect diagram text labels, bounding boxes, and color properties.

        Upscales small images for sharper OCR on small diagram callouts and maps
        coordinates back to original image dimensions.
        """
        h, w = image_bgr.shape[:2]
        langs, warning = self._resolve_easyocr_langs(source_lang)
        reader = self._get_reader(langs)

        # Upscale smaller diagrams so tiny labels are accurately detected
        min_dim = min(h, w)
        scale = 1.0
        ocr_img = image_bgr
        if min_dim < 900:
            scale = min(2.0, 1100.0 / max(1, min_dim))
            new_w = int(round(w * scale))
            new_h = int(round(h * scale))
            ocr_img = cv2.resize(image_bgr, (new_w, new_h), interpolation=cv2.INTER_CUBIC)

        ocr_rgb = cv2.cvtColor(ocr_img, cv2.COLOR_BGR2RGB)

        try:
            raw_results = reader.readtext(
                ocr_rgb,
                detail=1,
                paragraph=False,
                width_ths=0.45,
                ycenter_ths=0.5,
                text_threshold=0.55,
                low_text=0.35,
                link_threshold=0.35,
                mag_ratio=1.25,
            )
        except Exception as exc:
            raise OCRError(f"OCR detection failed: {exc}") from exc

        detections: list[dict[str, Any]] = []
        for item in raw_results:
            if len(item) < 3:
                continue
            raw_poly, text, conf = item[0], str(item[1]).strip(), float(item[2])
            if not text or conf < 0.15:
                continue
            # Filter isolated stray single-symbol noise (keep digits & single-letter axis labels like X/Y/N)
            if len(text) == 1 and not text.isalnum():
                continue

            poly = [
                [
                    int(max(0, min(w, round(pt[0] / scale)))),
                    int(max(0, min(h, round(pt[1] / scale)))),
                ]
                for pt in raw_poly
            ]
            xs = [p[0] for p in poly]
            ys = [p[1] for p in poly]
            x1, y1, x2, y2 = min(xs), min(ys), max(xs), max(ys)

            if (x2 - x1) < 6 or (y2 - y1) < 6:
                continue

            color_info = estimate_region_colors(image_bgr, [x1, y1, x2, y2], poly)
            detections.append(
                {
                    "text": text,
                    "confidence": round(conf, 4),
                    "bbox": [x1, y1, x2, y2],
                    "normalized_bbox": [
                        round(y1 / h, 5),
                        round(x1 / w, 5),
                        round(y2 / h, 5),
                        round(x2 / w, 5),
                    ],
                    "polygon": poly,
                    **color_info,
                }
            )

        # Sort top-to-bottom, left-to-right for predictable label ordering
        detections.sort(key=lambda d: (d["bbox"][1] // 20, d["bbox"][0]))
        for idx, det in enumerate(detections, start=1):
            det["id"] = f"LBL-{idx:02d}"

        return {
            "detections": detections,
            "engine": f"easyocr ({'+'.join(langs)})",
            "gpu_used": self._gpu_available,
            "warning": warning,
        }
